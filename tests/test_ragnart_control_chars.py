"""
Regression tests for the control-character fix (review of the status line): no control byte (0x00-0x1F, 0x7F) reaches
the status line or the SessionStart context block, whichever writer or reader it came through.

Covered: the bash writer (skills/ragnart/bin/ragnart-stage) and the Python writer (ragnart/session_stage.py) store a
control byte as a space; the bash and Python writers agree byte for byte; the Python reader strips on read; the renderer
(skills/ragnart/statusline/ragnart-statusline.sh) cleans the notebook name, path, registry, collateral labels, and the
state-file values it prints, in --format plain, ansi and json; the SessionStart hook's stdout is clean.

Placeholders only: the notebook is ACME-Q2. No registry, network or ragnart CLI is involved.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from ragnart import session_stage

REPO_ROOT = Path(__file__).resolve().parent.parent
STAGE = REPO_ROOT / "skills" / "ragnart" / "bin" / "ragnart-stage"
RENDERER = REPO_ROOT / "skills" / "ragnart" / "statusline" / "ragnart-statusline.sh"
HOOK = REPO_ROOT / "skills" / "ragnart" / "hooks" / "session-start.sh"
SESSION = "ctl123"

# Every byte 0x00-0x1F and 0x7F, as a character of the text.
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
# The only ESC sequences the renderer emits (ansi format): the reset, its four colours (1;38;5;108 the heading,
# 38;5;142 ok, 38;5;214 act, 38;5;208 warn) and C_DIM (38;5;245), the neutral grey of the advisory stale collateral
# clause (D69). C_DIM is deliberately not C_WARN: a stale collateral item is advisory, not a warning.
SGR_RE = re.compile(r"\x1b\[(?:0|1;38;5;108|38;5;(?:142|214|208|245))m")
# The control bytes the tests inject: ESC, BEL, BS, DEL, with an OSC-0 title sequence around them.
INJECTED = "\x1b]0;PWNED\x07\x08\x7f"
# The same text after the rule (each control byte a space).
INJECTED_CLEAN = " ]0;PWNED   "


def assert_no_controls(text: str) -> None:
    """No control byte in `text` except the newlines that end the lines."""
    assert CONTROL_RE.search(text.replace("\n", "")) is None, repr(text)


def assert_only_renderer_escapes(text: str) -> None:
    """Every ESC starts one of the renderer's own SGR sequences; no OSC, no BEL, no other control byte but newlines."""
    assert "\x07" not in text, repr(text)
    assert "\x1b]" not in text, repr(text)
    for match in re.finditer(r"\x1b", text):
        assert SGR_RE.match(text, match.start()), repr(text[match.start():match.start() + 16])
    assert_no_controls(SGR_RE.sub("", text))


def stage_env(state: Path, home: Path) -> dict:
    return {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "XDG_STATE_HOME": str(state),
        "CLAUDE_CODE_SESSION_ID": SESSION,
    }


def run_stage(args: list[str], state: Path, home: Path) -> subprocess.CompletedProcess:
    return subprocess.run([str(STAGE), *args], env=stage_env(state, home), capture_output=True, text=True, timeout=60)


def state_file(state: Path, sid: str = SESSION) -> Path:
    return state / "ragnart" / "sessions" / f"{sid}.env"


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    state = tmp_path / "state"
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)
    monkeypatch.setenv("HOME", str(home))
    return home, state


# ---------------------------------------------------------------------------
# Writers: the bash helper and the Python writer store controls as spaces
# ---------------------------------------------------------------------------

def test_bash_writer_scope_done_summary_and_registry_result_carry_no_control_bytes(sandbox):
    home, state = sandbox
    assert run_stage(["enter-registry", "aws,home", "Evil\x1b]0;X\x07term\x7f"], state, home).returncode == 0
    assert run_stage(["done", "ask", "good\x1b]0;Y\x07hits\x08 2"], state, home).returncode == 0
    assert run_stage(["registry-result", "aws", "ok\x1b[31m\x07red\x7f"], state, home).returncode == 0
    text = state_file(state).read_text(encoding="utf-8")
    assert_no_controls(text)
    lines = text.splitlines()
    assert 'SCOPE="Evil ]0;X term "' in lines
    assert 'LAST_SUMMARY="good ]0;Y hits  2"' in lines
    assert 'LAST_REG_aws="ok [31m red "' in lines


def test_bash_writer_notebook_name_and_path_carry_no_control_bytes(sandbox):
    home, state = sandbox
    path = "/work/ACME-Q2" + INJECTED
    assert run_stage(["enter-notebook", "Evil" + INJECTED, path, "home"], state, home).returncode == 0
    text = state_file(state).read_text(encoding="utf-8")
    assert_no_controls(text)
    lines = text.splitlines()
    assert f'NOTEBOOK_NAME="Evil{INJECTED_CLEAN}"' in lines
    assert f'NOTEBOOK_PATH="/work/ACME-Q2{INJECTED_CLEAN}"' in lines


def test_python_writer_summary_carries_no_control_bytes(sandbox, monkeypatch):
    home, state = sandbox
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SESSION)
    session_stage.write_stage_after("commit", "ok\x1b]0;X\x07 done\x7f")
    text = state_file(state).read_text(encoding="utf-8")
    assert_no_controls(text)
    assert 'LAST_SUMMARY="ok ]0;X  done "' in text.splitlines()


def test_bash_and_python_writers_agree_on_a_value_with_controls_quotes_and_backslashes(sandbox, monkeypatch):
    home, state = sandbox
    value = 'a "b" \\c\x1b]0;d\x07\x08e\x7f\rf\ng'
    assert run_stage(["registry-result", "aws", value], state, home).returncode == 0
    bash_line = state_file(state).read_text(encoding="utf-8").splitlines()
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    session_stage.set_state(SESSION, [("LAST_REG_aws", value)])
    assert state_file(state).read_text(encoding="utf-8").splitlines() == bash_line
    assert_no_controls(state_file(state).read_text(encoding="utf-8"))


def test_python_reader_strips_controls_a_hand_written_file_carries(sandbox):
    _, state = sandbox
    path = state_file(state)
    path.parent.mkdir(parents=True)
    path.write_text('LAST_SUMMARY="raw\x1b]0;Z\x07end"\n', encoding="utf-8")
    assert session_stage.read_state(path)["LAST_SUMMARY"] == "raw ]0;Z end"


# ---------------------------------------------------------------------------
# Renderer: every displayed value is cleaned, in every format
# ---------------------------------------------------------------------------

def make_notebook(root: Path, *, raw_name: str, registry: str = "home", items: list | None = None) -> Path:
    """A notebook whose project.toml name is `raw_name` written as it is (raw bytes, or TOML escapes), and whose index
    holds the given items."""
    (root / ".ragnart").mkdir(parents=True)
    (root / "resources").mkdir(exist_ok=True)
    (root / "collateral").mkdir(exist_ok=True)
    (root / ".ragnart" / "project.toml").write_text(
        f'format = 1\nname = "{raw_name}"\nid = "ACME-Q2-id"\ngrounding = "strict"\ncapture = true\n', encoding="utf-8"
    )
    index = {"format": 2, "registry": registry, "next": {"Resource": 1, "Collateral": 1}, "items": items or []}
    (root / ".ragnart" / "index.json").write_text(json.dumps(index), encoding="utf-8")
    return root


def render(home: Path, state: Path, *, cwd: Path | None = None, sid: str | None = SESSION, fmt: str = "plain",
           stdin: str = "") -> subprocess.CompletedProcess:
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_STATE_HOME": str(state)}
    args = [str(RENDERER), "--format", fmt]
    if cwd is not None:
        args += ["--cwd", str(cwd)]
    if sid is not None:
        args += ["--session", sid]
    return subprocess.run(args, input=stdin, capture_output=True, text=True, env=env, timeout=60)


def write_session(state: Path, sid: str, body: str) -> None:
    """A state file written verbatim (raw bytes allowed), as if a writer that did not clean had produced it."""
    path = state_file(state, sid)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def test_notebook_name_from_project_toml_with_raw_controls_is_clean_in_every_format(sandbox):
    home, state = sandbox
    root = make_notebook(home / "work" / "ACME-Q2", raw_name="Evil\x1b]0;PWNED\x07\x08\x7fNotebook")
    plain = render(home, state, cwd=root, fmt="plain")
    assert plain.returncode == 0, plain.stderr
    assert_no_controls(plain.stdout)
    assert "Notebook Evil ]0;PWNED   Notebook (" in plain.stdout
    ansi = render(home, state, cwd=root, fmt="ansi")
    assert ansi.returncode == 0, ansi.stderr
    assert_only_renderer_escapes(ansi.stdout)
    assert "Evil ]0;PWNED   Notebook" in SGR_RE.sub("", ansi.stdout)


def test_notebook_name_with_toml_escaped_controls_is_clean(sandbox):
    home, state = sandbox
    root = make_notebook(home / "work" / "ACME-Q2", raw_name=r"Evil\u001b]0;PWNED\u0007\nNotebook")
    plain = render(home, state, cwd=root, fmt="plain")
    assert plain.returncode == 0, plain.stderr
    assert_no_controls(plain.stdout)
    # ESC, BEL and the escaped newline are three bytes: ESC is the space before "]0", BEL and LF make the two after.
    assert "Notebook Evil ]0;PWNED  Notebook (" in plain.stdout


def test_registry_from_index_json_with_controls_is_clean(sandbox):
    home, state = sandbox
    root = make_notebook(home / "work" / "ACME-Q2", raw_name="ACME-Q2", registry="ho\x1b]0;R\x07me")
    plain = render(home, state, cwd=root, fmt="plain")
    assert_no_controls(plain.stdout)
    assert "@ho ]0;R me" in plain.stdout
    ansi = render(home, state, cwd=root, fmt="ansi")
    assert_only_renderer_escapes(ansi.stdout)


def test_collateral_name_from_index_json_with_controls_is_clean(sandbox):
    # The row shows the file's name (the basename of the index path), so the controls are in the name and in the label.
    home, state = sandbox
    root = home / "work" / "ACME-Q2"
    text = "summary\n"
    name = "summary\x1b[31m\x07.md"
    make_notebook(root, raw_name="ACME-Q2", items=[{
        "path": f"collateral/{name}",
        "label": "Collateral-1\x1b[31m\x07",
        "registry": "home",
        "key": f"ragnart://ACME-Q2-id/collateral/{name}",
        "content_hash": hashlib.md5(text.encode("utf-8")).hexdigest(),
        "outcome": "indexed",
        "reason": None,
        "updated_at": "2026-12-01T10:00:00.000000+00:00",
        "validated_at": "2026-12-01T10:00:00.000000+00:00",
    }])
    (root / "collateral" / name).write_text(text, encoding="utf-8")
    plain = render(home, state, cwd=root, fmt="plain")
    assert plain.returncode == 0, plain.stderr
    assert_no_controls(plain.stdout)
    # The controls are cleaned to spaces: the name is "summary [31m .md" (the state word follows the cleaned name).
    assert "summary [31m .md: " in plain.stdout
    assert "Collateral-1" not in plain.stdout
    ansi = render(home, state, cwd=root, fmt="ansi")
    assert_only_renderer_escapes(ansi.stdout)


def test_stale_collateral_advisory_in_ansi_is_clean_and_uses_the_neutral_colour(sandbox):
    home, state = sandbox
    root = home / "work" / "ACME-Q2"
    text = "summary\n"
    make_notebook(root, raw_name="ACME-Q2", items=[
        {
            "path": "resources/notes.md",
            "label": "Resource-1",
            "registry": "home",
            "key": "ragnart://ACME-Q2-id/resources/notes.md",
            "content_hash": hashlib.md5(b"notes\n").hexdigest(),
            "outcome": "indexed",
            "reason": None,
            "updated_at": "2026-12-02T10:00:00.000000+00:00",
        },
        {
            "path": "collateral/summary.md",
            "label": "Collateral-1",
            "registry": "home",
            "key": "ragnart://ACME-Q2-id/collateral/summary.md",
            "content_hash": hashlib.md5(text.encode("utf-8")).hexdigest(),
            "outcome": "indexed",
            "reason": None,
            "updated_at": "2026-12-01T10:00:00.000000+00:00",
            "validated_at": "2026-12-01T10:00:00.000000+00:00",
        },
    ])
    (root / "resources" / "notes.md").write_text("notes\n", encoding="utf-8")
    (root / "collateral" / "summary.md").write_text(text, encoding="utf-8")
    ansi = render(home, state, cwd=root, fmt="ansi")
    assert ansi.returncode == 0, ansi.stderr
    assert_only_renderer_escapes(ansi.stdout)
    assert "\x1b[38;5;245mstale, advisory" in ansi.stdout
    assert "stale, advisory" in SGR_RE.sub("", ansi.stdout)
    assert "\x1b[38;5;214m" not in ansi.stdout  # never the warning colour for an advisory clause


def test_notebook_path_folder_with_controls_is_clean_or_skipped(sandbox):
    home, state = sandbox
    folder = "ACME-Q2" + INJECTED
    root = home / "work" / folder
    try:
        make_notebook(root, raw_name="ACME-Q2")
    except OSError as exc:
        pytest.skip(f"the filesystem refuses a folder name with control bytes: {exc}")
    plain = render(home, state, cwd=root, fmt="plain")
    assert plain.returncode == 0, plain.stderr
    assert_no_controls(plain.stdout)
    assert "ACME-Q2 ]0;PWNED   )" in plain.stdout
    ansi = render(home, state, cwd=root, fmt="ansi")
    assert_only_renderer_escapes(ansi.stdout)


def test_state_values_printed_by_the_renderer_are_clean_in_notebook_and_registry_modes(sandbox):
    home, state = sandbox
    root = make_notebook(home / "work" / "ACME-Q2", raw_name="ACME-Q2")
    write_session(state, SESSION, (
        'MODE="notebook"\n'
        f'NOTEBOOK_PATH="{root}"\n'
        'LAST_WORKFLOW="ask"\n'
        'LAST_SUMMARY="good\x1b]0;S\x07hits 2"\n'
        'STAGE="done"\n'
    ))
    plain = render(home, state, cwd=root, fmt="plain")
    assert_no_controls(plain.stdout)
    assert "ask ✓ · good ]0;S hits 2" in plain.stdout
    write_session(state, SESSION, (
        'MODE="registry"\n'
        'REGISTRIES="aws,home"\n'
        'SCOPE="Evil\x1b]0;X\x07term"\n'
        'LAST_REG_aws="ok\x1b[31m\x07"\n'
        'GROUNDING="strict"\n'
    ))
    plain = render(home, state, cwd=root, fmt="plain")
    assert plain.returncode == 0, plain.stderr
    assert_no_controls(plain.stdout)
    assert "searching: Evil ]0;X term" in plain.stdout
    ansi = render(home, state, cwd=root, fmt="ansi")
    assert_only_renderer_escapes(ansi.stdout)


def test_json_format_values_carry_no_control_characters(sandbox):
    home, state = sandbox
    root = make_notebook(home / "work" / "ACME-Q2", raw_name="Evil\x1b]0;PWNED\x07\x08\x7f")
    proc = render(home, state, cwd=root, fmt="json")
    assert proc.returncode == 0, proc.stderr
    assert_no_controls(proc.stdout)
    payload = json.loads(proc.stdout)
    for line in payload["lines"]:
        assert CONTROL_RE.search(line) is None, repr(line)
    assert "Evil ]0;PWNED   " in payload["lines"][0]


# ---------------------------------------------------------------------------
# SessionStart hook: the context block carries no control byte
# ---------------------------------------------------------------------------

def test_session_start_block_has_no_control_bytes_but_its_newlines(sandbox):
    home, state = sandbox
    root = make_notebook(home / "work" / "ACME-Q2", raw_name="Evil\x1b]0;PWNED\x07\x08\x7fNotebook",
                         registry="ho\x1b]0;R\x07me")
    stdin = json.dumps({"cwd": str(root), "session_id": SESSION, "source": "startup"})
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_STATE_HOME": str(state)}
    proc = subprocess.run(["/bin/bash", str(HOOK)], input=stdin, capture_output=True, text=True, env=env,
                          cwd=str(root), timeout=60)
    assert proc.returncode == 0
    assert_no_controls(proc.stdout)
    assert proc.stdout.startswith("RAGNART notebook: Evil ]0;PWNED   Notebook (")
    assert "registry ho ]0;R me, grounding strict." in proc.stdout
    assert_no_controls(state_file(state).read_text(encoding="utf-8"))
