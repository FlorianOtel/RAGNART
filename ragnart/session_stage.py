"""
The session state the RAGNART status line reads, written by the CLI after `ragnart add` and `ragnart commit`.

The file is the one skills/ragnart/bin/ragnart-stage writes: ${XDG_STATE_HOME:-$HOME/.local/state}/ragnart/sessions/
<session id>.env, one KEY="value" line per key. A value has every control byte (0x00-0x1F and 0x7F) replaced by a space,
then each backslash and each double quote is doubled or backslash-escaped. Values are scrubbed again when read, so no
control byte reaches the status line. Both writers merge in the same way: a written key replaces its existing line in
place, other lines are kept, and new keys are appended in the order they were set.

Nothing here writes to standard output or raises: a session that is not in a Claude Code or OpenCode session, or a
state file that cannot be written, leaves the command's own output and exit code unchanged. Standard library only, so
the CLI pays no import cost for it.
"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

SESSION_ENV_VARS = ("CLAUDE_CODE_SESSION_ID", "OPENCODE_SESSION_ID")
STALE_AFTER_SECONDS = 7 * 24 * 3600

_SESSION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
_KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def scrub(value: str) -> str:
    """The value with every control byte (0x00-0x1F and 0x7F) replaced by a space. Same rule as the bash helper."""
    return _CONTROL_RE.sub(" ", value)


def state_dir() -> Path:
    """The directory of the session state files, as the bash helper and the renderer compute it."""
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return Path(base) / "ragnart" / "sessions"


def session_id() -> str | None:
    """
    The session id from the environment, or None when it is unset or unusable.

    Under OpenCode (OPENCODE=1 with a non-empty OPENCODE_SESSION_ID) the OpenCode id wins: OpenCode sets both variables
    on every shell it starts, while CLAUDE_CODE_SESSION_ID can be inherited from the shell that launched the OpenCode
    server. Otherwise Claude Code's id comes first, then OpenCode's. Same rule as ragnart-stage and the status line.
    """
    if os.environ.get("OPENCODE") == "1" and os.environ.get("OPENCODE_SESSION_ID"):
        sid = os.environ["OPENCODE_SESSION_ID"]
    else:
        sid = os.environ.get(SESSION_ENV_VARS[0]) or os.environ.get(SESSION_ENV_VARS[1]) or ""
    return sid if _SESSION_RE.fullmatch(sid) else None


def escape_value(value: str) -> str:
    """The text written between the quotes of a value: controls scrubbed to spaces, then backslash and quote escaped."""
    value = scrub(value)
    return value.replace("\\", "\\\\").replace('"', '\\"')


def unescape_value(raw: str) -> str:
    """The value of the text between the quotes: a backslash makes the character after it literal."""
    out: list[str] = []
    i = 0
    while i < len(raw):
        if raw[i] == "\\" and i + 1 < len(raw):
            i += 1
        out.append(raw[i])
        i += 1
    return "".join(out)


def parse_line(line: str) -> tuple[str, str] | None:
    """The (key, value) of one state line, or None for a line that is not KEY="value"."""
    key, sep, rest = line.partition("=")
    if not sep or not _KEY_RE.fullmatch(key):
        return None
    if len(rest) < 2 or rest[0] != '"' or rest[-1] != '"':
        return None
    return key, unescape_value(rest[1:-1])


def read_state(path: Path) -> dict[str, str]:
    """The values of a state file, scrubbed of control bytes. A missing or unreadable file gives an empty dict."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}
    values: dict[str, str] = {}
    for line in text.split("\n"):
        parsed = parse_line(line)
        if parsed is not None:
            values[parsed[0]] = scrub(parsed[1])
    return values


def merge_lines(existing: str, puts: dict[str, str]) -> list[str]:
    """The lines of the merged file. `puts` holds the escaped values to write, keyed by key, in set order."""
    lines = existing.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out: list[str] = []
    seen: set[str] = set()
    for line in lines:
        key, sep, _rest = line.partition("=")
        if sep and key in puts:
            out.append(f'{key}="{puts[key]}"')
            seen.add(key)
        else:
            out.append(line)
    for key, value in puts.items():
        if key not in seen:
            out.append(f'{key}="{value}"')
    return out


def _reap(directory: Path) -> None:
    """Delete the state files not written for more than STALE_AFTER_SECONDS. Never raises."""
    cutoff = time.time() - STALE_AFTER_SECONDS
    try:
        entries = list(os.scandir(directory))
    except OSError:
        return
    for entry in entries:
        try:
            if entry.name.endswith(".env") and entry.is_file(follow_symlinks=False):
                if entry.stat(follow_symlinks=False).st_mtime < cutoff:
                    os.unlink(entry.path)
        except OSError:
            continue


def set_state(sid: str, values: list[tuple[str, str]]) -> Path:
    """
    Write `values` (raw, unescaped) into the state file of session `sid`, atomically, and return the file's path.

    Accepted race (D68): there is no lock around this read-merge-write, so two concurrent writers to one session's
    file can lose a key; the next write restores it. Cosmetic only.

    Raises OSError when the directory or the file cannot be written; write_stage_after is the one that swallows it.
    """
    directory = state_dir()
    directory.mkdir(parents=True, exist_ok=True)
    _reap(directory)
    path = directory / f"{sid}.env"
    puts: dict[str, str] = {}
    for key, value in values:
        puts[key] = escape_value(value)
    try:
        existing = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        existing = ""
    lines = merge_lines(existing, puts)
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    body = "".join(f"{line}\n" for line in lines)
    tmp.write_text(body, encoding="utf-8")
    os.replace(tmp, path)
    return path


def write_stage_after(workflow: str, summary: str) -> None:
    """
    Record that a CLI workflow ('add' or 'commit') has just finished: its idle summary, and the stage collapsed to done.

    With no usable session id this does nothing. Never raises and never prints.
    """
    try:
        sid = session_id()
        if sid is None:
            return
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        set_state(
            sid,
            [
                ("LAST_WORKFLOW", workflow),
                ("LAST_SUMMARY", summary),
                ("LAST_AT", now),
                ("STAGE", "done"),
            ],
        )
    except Exception:  # noqa: BLE001 - the CLI's own output and exit code must not depend on this
        return


def notebook_path_from_state() -> str | None:
    """
    The NOTEBOOK_PATH the session's state file records while its MODE is notebook, or None.

    None when there is no usable session id, when the state file is missing, when MODE is not notebook, or when
    NOTEBOOK_PATH is empty. Never raises and never prints.
    """
    try:
        sid = session_id()
        if sid is None:
            return None
        values = read_state(state_dir() / f"{sid}.env")
        if values.get("MODE") != "notebook":
            return None
        return values.get("NOTEBOOK_PATH") or None
    except Exception:  # noqa: BLE001 - a status check must never change the command's own output
        return None
