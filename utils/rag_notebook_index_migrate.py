#!/usr/bin/env python3
"""
One-time F1 migration: rewrites each notebook's .ragnart/index.json from format 1 (v0.4a) to format 2.

Format 2 adds a top-level "registry" (the index registry the notebook belongs to) and a "registry" on every item row.
The tool finds the notebooks through the store, read-only: every project homed on this registry's filesystem source
with a recorded path. For each one it reads the index with a raw json.load (read_index refuses format 1 by design):

    format 2 already     nothing is written; reported as "already format 2".
    format 1             the original bytes are kept in index.json.bak-pre-f1 (never overwritten: an existing backup
                         that differs from the file is refused, an identical one is reused), then the index is
                         rewritten atomically with format 2, registry = config registry.name, and registry on every
                         item row. The commit lock of the notebook is held for the backup and the rewrite, so no
                         concurrent add or commit can race it.
    folder or index missing   reported as "missing" and the run goes on.
    anything else        reported as "skipped" (an unknown format) or "failed" (an unreadable or malformed index, a
                         refused backup, or a commit lock held by another writer). A failed notebook makes the exit
                         status 1.

No vectors, no project.toml and no provenance are touched. The store is opened read-only, so the tool never writes
to it. It is a one-time tool: after the migration every index is read by read_index, which refuses format 1.

Usage (run from the repo root; the configuration comes from RAGNART_CONFIG or --config):
    python utils/rag_notebook_index_migrate.py                 # dry-run (default): reports what --apply would do
    python utils/rag_notebook_index_migrate.py --apply         # writes the backups and the format 2 indexes

Exit status: 0 when no notebook failed, 1 when any notebook failed, 2 when the configuration or the store could not
be used (nothing was changed).
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ragnart.catalogue import CONNECTOR_FILESYSTEM, CatalogueError, single_source_id  # noqa: E402
from ragnart.config import ConfigError, load_config, store_db_path  # noqa: E402
from ragnart.identity import RegistryIdentityError  # noqa: E402
from ragnart.lock import EXIT_LOCK_HELD  # noqa: E402
from ragnart.notebook import (  # noqa: E402
    INDEX_FORMAT_VERSION,
    acquire_commit_lock,
    index_path,
    write_index,
)
from ragnart.store import StoreDB, StoreOutdatedError  # noqa: E402

BACKUP_NAME = "index.json.bak-pre-f1"
FROM_FORMAT = 1

MIGRATED = "migrated"
WOULD_MIGRATE = "would migrate"
ALREADY = "already format 2"
MISSING = "missing"
SKIPPED = "skipped"
FAILED = "failed"

EXIT_OK = 0
EXIT_NOTEBOOK_FAILED = 1
EXIT_SETUP = 2


@dataclass(frozen=True)
class Outcome:
    """What the tool did, or would do, for one notebook."""

    status: str
    detail: str = ""


def backup_path(project_root: Path) -> Path:
    """The backup of a format 1 index: `<project_root>/.ragnart/index.json.bak-pre-f1`."""
    return index_path(project_root).with_name(BACKUP_NAME)


def registered_notebook_folders(store: StoreDB, filesystem_id: str) -> list[tuple[str, str]]:
    """
    The projects homed on the filesystem source with a recorded path, as [(project id, path)], sorted by id.

    This is the same selection as utils/rag_sync_nfs.py _nas_registered_projects: source ids compare case-insensitively,
    and a project with no path is left out.
    """
    folders = [
        (project["id"], project["path"])
        for project in store.list_projects()
        if (project["home_source_id"] or "").casefold() == filesystem_id.casefold() and project["path"]
    ]
    return sorted(folders)


def _migrated_index(data: dict, registry: str) -> dict:
    """Return the format 2 form of a format 1 index: format and registry at the top, registry on every item row."""
    items = data.get("items")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError("the items of the index are not a list of objects")
    migrated: dict = {"format": INDEX_FORMAT_VERSION, "registry": registry}
    for key, value in data.items():
        if key not in ("format", "registry"):
            migrated[key] = value
    for item in items:
        item["registry"] = registry
    return migrated


def _backup_once(project_root: Path, raw: bytes) -> str:
    """
    Keep the original bytes of the index in the backup file, once.

    Returns "created" when the backup was written now, or "reused" when an identical backup is already there (a run that
    stopped after the backup and before the rewrite). Raises ValueError when a different backup exists: it is never
    overwritten.
    """
    backup = backup_path(project_root)
    if backup.exists():
        if backup.read_bytes() != raw:
            raise ValueError(f"{backup} exists and differs from the index; it was not overwritten")
        return "reused"
    with open(backup, "xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return "created"


def migrate_notebook(project_root: Path, registry: str, apply: bool) -> Outcome:
    """
    Migrate one notebook's index from format 1 to format 2, or report what that would do (apply=False).

    The check and the rewrite run under the notebook's commit lock, and the index is read again after the lock is
    taken, so a commit that finished meanwhile is what gets migrated.
    """
    index_file = index_path(project_root)
    if not project_root.is_dir() or not index_file.is_file():
        return Outcome(MISSING, "no .ragnart/index.json in the folder")
    if not apply:
        return _plan_one(index_file, backup_path(project_root), registry)

    try:
        lock_fd = acquire_commit_lock(project_root)
    except SystemExit:
        return Outcome(FAILED, f"commit lock held by another writer (exit {EXIT_LOCK_HELD}); rerun when it is free")
    try:
        return _apply_one(project_root, registry)
    except (OSError, ValueError) as exc:
        return Outcome(FAILED, str(exc))
    finally:
        if lock_fd is not None:
            os.close(lock_fd)


def _read_index_raw(index_file: Path) -> tuple[bytes, dict | None]:
    """Return the raw bytes of the index and its parsed object, or None when it is not a JSON object."""
    raw = index_file.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{index_file} is not valid JSON: {exc}") from exc
    return raw, (data if isinstance(data, dict) else None)


def _plan_one(index_file: Path, backup: Path, registry: str) -> Outcome:
    """The dry-run verdict for one notebook: the same checks as the apply run, nothing written, no lock taken."""
    try:
        raw, data = _read_index_raw(index_file)
    except (OSError, ValueError) as exc:
        return Outcome(FAILED, str(exc))
    if data is None:
        return Outcome(FAILED, f"{index_file} is not a JSON object")
    found = data.get("format")
    if found == INDEX_FORMAT_VERSION:
        return Outcome(ALREADY)
    if found != FROM_FORMAT:
        return Outcome(SKIPPED, f"format {found!r}; only format {FROM_FORMAT} is migrated")
    try:
        _migrated_index(data, registry)
    except ValueError as exc:
        return Outcome(FAILED, str(exc))
    if backup.exists() and backup.read_bytes() != raw:
        return Outcome(FAILED, f"{backup} exists and differs from the index; it would not be overwritten")
    return Outcome(WOULD_MIGRATE, f"{len(data.get('items') or [])} items")


def _apply_one(project_root: Path, registry: str) -> Outcome:
    """The apply run for one notebook, under its commit lock. The index is read again here, after the lock."""
    index_file = index_path(project_root)
    if not index_file.is_file():
        return Outcome(MISSING, "no .ragnart/index.json in the folder")
    raw, data = _read_index_raw(index_file)
    if data is None:
        raise ValueError(f"{index_file} is not a JSON object")
    found = data.get("format")
    if found == INDEX_FORMAT_VERSION:
        return Outcome(ALREADY)
    if found != FROM_FORMAT:
        return Outcome(SKIPPED, f"format {found!r}; only format {FROM_FORMAT} is migrated")
    migrated = _migrated_index(data, registry)
    backup_state = _backup_once(project_root, raw)
    write_index(project_root, migrated)
    return Outcome(MIGRATED, f"{len(migrated['items'])} items; backup {backup_state}")


def print_line(status: str, project_id: str, folder: str, outcome: Outcome) -> None:
    """One line per notebook: status, project id, folder, and the detail when there is one."""
    detail = f"  ({outcome.detail})" if outcome.detail else ""
    print(f"{status:<16} {project_id}  {folder}{detail}")


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code (see the module docstring)."""
    parser = argparse.ArgumentParser(description="One-time F1 migration of notebook index.json files to format 2.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Report what would change, write nothing (the default).")
    mode.add_argument("--apply", action="store_true", help="Write the backups and the format 2 indexes.")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args(argv)
    apply = bool(args.apply)

    try:
        config = load_config(args.config)
        registry = config["registry"]["name"]
        filesystem_id = single_source_id(config["sources"], CONNECTOR_FILESYSTEM)
        store_path = store_db_path(config)
        store = StoreDB(store_path, read_only=True)
        try:
            store.check_identity_read_only(registry)
            folders = registered_notebook_folders(store, filesystem_id)
        finally:
            store.close()
    except (ConfigError, CatalogueError, RegistryIdentityError, StoreOutdatedError, sqlite3.Error, OSError, KeyError) as exc:
        print(f"ragnart: cannot read the configuration or the store, nothing changed: {exc}", file=sys.stderr)
        return EXIT_SETUP

    print(f"registry {registry}, filesystem source {filesystem_id}: {len(folders)} registered notebook(s)")
    counts: dict[str, int] = {}
    for project_id, folder in folders:
        outcome = migrate_notebook(Path(folder), registry, apply)
        counts[outcome.status] = counts.get(outcome.status, 0) + 1
        print_line(outcome.status, project_id, folder, outcome)

    summary = ", ".join(f"{status} {count}" for status, count in sorted(counts.items())) or "nothing registered"
    print(f"total {len(folders)}: {summary}")
    if not apply:
        print("(dry-run: nothing written. Re-run with --apply to migrate.)")
    return EXIT_NOTEBOOK_FAILED if counts.get(FAILED) else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
