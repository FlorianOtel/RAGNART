"""
The notebook inbox (design §7.3): captured items waiting in inbox/, the dropped items under .ragnart/dropped/, and
their sidecars.

An inbox item `inbox/<name>` has a sidecar `.ragnart/inbox/<name>.json`:
    {"format": 1, "path": "inbox/<name>", "origin": <page or external origin>, "title": ..., "captured_at": ISO}
A dropped item `.ragnart/dropped/<name>` has a sidecar `.ragnart/dropped/<name>.json`:
    {"format": 1, "path": <the path it had, relative to the notebook>, "origins": [...], "label": <former, or null>,
     "dropped_at": ISO}
A dropped item's name never ends in `.json`, so every `.json` file in .ragnart/dropped/ is a sidecar.

This module holds the paths, the sidecar reading and writing, and the expiry arithmetic. It imports nothing from
ragnart/notebook.py: notebook.py uses it for keep, restore, drop, gc and the listing. Nothing here takes the commit
lock; the callers do.
"""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .ragignore import builtin_verdict

INBOX_DIRNAME = "inbox"
DROPPED_DIRNAME = "dropped"
RAGNART_DIRNAME = ".ragnart"
SIDECAR_SUFFIX = ".json"
SIDECAR_FORMAT = 1
# A dropped item stays this long after it was dropped, so `add .ragnart/dropped/<item>` can restore it (design §7.3).
DROPPED_GRACE_DAYS = 7
DEFAULT_INBOX_EXPIRY_DAYS = 30


def inbox_dir(root: Path) -> Path:
    """The notebook's inbox folder: `<root>/inbox`."""
    return Path(root) / INBOX_DIRNAME


def inbox_sidecar_dir(root: Path) -> Path:
    """Where the inbox items' sidecars are kept: `<root>/.ragnart/inbox`."""
    return Path(root) / RAGNART_DIRNAME / INBOX_DIRNAME


def dropped_dir(root: Path) -> Path:
    """The dropped items' folder: `<root>/.ragnart/dropped`."""
    return Path(root) / RAGNART_DIRNAME / DROPPED_DIRNAME


def inbox_sidecar_path(root: Path, name: str) -> Path:
    """The sidecar of the inbox item `name`: `<root>/.ragnart/inbox/<name>.json`."""
    return inbox_sidecar_dir(root) / f"{name}{SIDECAR_SUFFIX}"


def dropped_sidecar_path(root: Path, name: str) -> Path:
    """The sidecar of the dropped item `name`: `<root>/.ragnart/dropped/<name>.json`."""
    return dropped_dir(root) / f"{name}{SIDECAR_SUFFIX}"


def keep_kind(root: Path, original: Path) -> str | None:
    """
    Return "inbox" when `original` is an inbox item (`<root>/inbox/<name>`), "dropped" when it is a dropped item
    (`<root>/.ragnart/dropped/<name>`), and None for any other path. Only the item's own path counts: a folder, or a
    deeper path, is None. The check is lexical on the absolute paths the caller gives.
    """
    try:
        parts = Path(original).relative_to(Path(root)).parts
    except ValueError:
        return None
    if len(parts) == 2 and parts[0] == INBOX_DIRNAME:
        return "inbox"
    if len(parts) == 3 and parts[:2] == (RAGNART_DIRNAME, DROPPED_DIRNAME) and not parts[2].endswith(SIDECAR_SUFFIX):
        return "dropped"
    return None


def write_sidecar(path: Path, data: dict) -> None:
    """Write a sidecar as JSON atomically (a reader sees the old file or the new one), creating its folder first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temp_name)
        raise


def read_sidecar(path: Path) -> dict | None:
    """
    Return the sidecar at `path` as a dict, or None when it is missing, unreadable, not a JSON object, or of another
    format. A missing or unreadable sidecar is not an error: the item then has no recorded origin or time.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("format") != SIDECAR_FORMAT:
        return None
    return data


def sidecar_origins(sidecar: dict | None) -> list[dict]:
    """
    The origins a sidecar records, primary first: its `origins` list, or else its single `origin`, or else none.

    An inbox sidecar has `origin`; a dropped sidecar has `origins` (written from the resource's provenance).
    """
    if sidecar is None:
        return []
    origins = sidecar.get("origins")
    if isinstance(origins, list) and origins:
        return [origin for origin in origins if isinstance(origin, dict)]
    single = sidecar.get("origin")
    return [single] if isinstance(single, dict) else []


def parse_stamp(text: object) -> datetime | None:
    """Parse an ISO-8601 time written by the notebook (timezone-aware); None for anything else. A naive time is UTC."""
    if not isinstance(text, str) or not text:
        return None
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        return None
    return when if when.tzinfo is not None else when.replace(tzinfo=timezone.utc)


def mtime_of(path: Path) -> datetime:
    """The modification time of `path` as a UTC datetime."""
    return datetime.fromtimestamp(os.stat(path).st_mtime, tz=timezone.utc)


def stamp_or_mtime(sidecar: dict | None, key: str, path: Path) -> datetime:
    """The time under `key` in the sidecar when it has a valid one, else the file's modification time."""
    stamp = parse_stamp(sidecar.get(key)) if sidecar is not None else None
    return stamp if stamp is not None else mtime_of(path)


def expired(since: datetime, now: datetime, days: int) -> bool:
    """True when more than `days` days have passed from `since` to `now` (the boundary itself is not expired)."""
    return now - since > timedelta(days=days)


def expiry_date(since: datetime, days: int) -> str:
    """The date (YYYY-MM-DD, UTC) an item from `since` expires: `days` days later."""
    return (since + timedelta(days=days)).astimezone(timezone.utc).date().isoformat()


def inbox_item_names(root: Path) -> list[str]:
    """
    The names of the files directly in inbox/, sorted. A folder in inbox/ is not an item and is not listed, and neither
    is a file the built-in transient-file patterns match (a `._*` or `~$*` file is never an item).
    """
    folder = inbox_dir(root)
    if not folder.is_dir():
        return []
    return sorted(
        entry.name
        for entry in os.scandir(folder)
        if entry.is_file(follow_symlinks=False) and not builtin_verdict(entry.name).ignored
    )


def new_inbox_sidecar(rel: str, origin: dict, title: str | None, captured_at: str) -> dict:
    """The sidecar an inbox item is written with (step 5 capture writes it; keep and tests use it)."""
    return {"format": SIDECAR_FORMAT, "path": rel, "origin": origin, "title": title, "captured_at": captured_at}


def new_dropped_sidecar(
    rel: str, origins: list[dict], label: str | None, dropped_at: str, *, captured_at: str | None = None,
    title: str | None = None,
) -> dict:
    """The sidecar a dropped item is written with: its former path, origins, label and the time it was dropped."""
    data = {"format": SIDECAR_FORMAT, "path": rel, "origins": origins, "label": label, "dropped_at": dropped_at}
    if captured_at is not None:
        data["captured_at"] = captured_at
    if title is not None:
        data["title"] = title
    return data
