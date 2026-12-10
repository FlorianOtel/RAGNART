"""
Re-submission of older pipeline versions is scoped to the file types that the version changed (design D86).

Covered: reconcile rule (c) in a normal run (ragnart/sync_reconcile.py reconcile_source) and in the migration tick
(resubmit_older_only), with its [migrate] line; and the endpoint's selection of stale items (ragnart/endpoint.py
stale_registry_keys and plan_actions). The registry is a MagicMock RegistryClient; the state is a real StateDB in a tmp
file; items are real files under tmp_path, because presence is checked on disk.

The change under test is p1 to p2, whose changed types are pdf, docx, pptx, png, jpg and jpeg. A markdown file, a YAML
file and a Claude transcript (jsonl) are older p1 items that p2 did not change: they must be left alone.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from conftest import TEST_CATALOGUE

from ragnart.endpoint import FoundFile, plan_actions, stale_registry_keys
from ragnart.endpoint_client import RegistryClient
from ragnart.schema import CURRENT_PIPELINE_VERSION, SOURCE_ID_NAS
from ragnart.state import StateDB
from ragnart.sync_reconcile import reconcile_source, resubmit_older_only

AFFECTED = {"report.pdf": "pdf", "deck.pptx": "pptx", "photo.png": "png", "scan.jpg": "jpg"}
UNAFFECTED = {"notes.md": "md", "config.yaml": "yaml", "session.jsonl": "jsonl"}


@pytest.fixture
def state(tmp_path) -> StateDB:
    db = StateDB(str(tmp_path / "rag_state.db"))
    yield db
    db.close()


@pytest.fixture
def files(tmp_path) -> dict[str, str]:
    """Every file of the two lists, on disk. Maps each file name to its absolute path (the key)."""
    paths = {}
    for name in {**AFFECTED, **UNAFFECTED}:
        path = tmp_path / name
        path.write_text("content", encoding="utf-8")
        paths[name] = str(path)
    return paths


def _completed(state: StateDB, key: str, file_type: str) -> None:
    state.discover_or_update(
        key, "owner-a", 1_700_000_000.0, origin_path=key, source_type="file", file_type=file_type, source_id=SOURCE_ID_NAS,
    )
    state.mark_completed(key, chunk_count=2, pipeline_version="p1", content_hash="h", project_id="global")


def _item(key: str, file_type: str, pipeline_version: str = "p1") -> dict:
    return {
        "key": key, "chunk_count": 2, "content_hash": "h", "pipeline_version": pipeline_version,
        "owner": "owner-a", "project_id": "global", "source_type": "file", "file_type": file_type, "inconsistent": [],
    }


def _seed(state: StateDB, files: dict[str, str]) -> list[dict]:
    """Complete every file on p1 locally, and return the registry listing that holds them all on p1."""
    listing = []
    for name, file_type in {**AFFECTED, **UNAFFECTED}.items():
        _completed(state, files[name], file_type)
        listing.append(_item(files[name], file_type))
    return listing


def _statuses(state: StateDB) -> dict[str, str]:
    return {row["file_path"]: row["status"] for row in state.rows_for_reconcile()}


@pytest.fixture
def registry() -> MagicMock:
    client = MagicMock(spec=RegistryClient)
    client.info.return_value = {"pipeline_version": CURRENT_PIPELINE_VERSION}
    return client


def test_the_migration_tick_resubmits_only_the_changed_types(state, registry, files, caplog):
    registry.items.return_value = _seed(state, files)

    with caplog.at_level(logging.INFO):
        resubmitted = resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=200)

    assert sorted(resubmitted) == sorted(files[name] for name in AFFECTED)
    statuses = _statuses(state)
    assert all(statuses[files[name]] == "pending" for name in AFFECTED)
    assert all(statuses[files[name]] == "completed" for name in UNAFFECTED)
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("[migrate]"))
    assert "4 item(s) still on an older pipeline version" in line
    assert "4 resubmitted this tick, 0 remaining" in line
    assert "3 unaffected by the change" in line


def test_the_migration_tick_counts_the_affected_items_against_the_batch(state, registry, files, caplog):
    registry.items.return_value = _seed(state, files)

    with caplog.at_level(logging.INFO):
        resubmitted = resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=2)

    assert len(resubmitted) == 2
    assert set(resubmitted) <= {files[name] for name in AFFECTED}
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("[migrate]"))
    assert "4 item(s) still on an older pipeline version; 2 resubmitted this tick, 2 remaining" in line
    assert "3 unaffected by the change" in line


def test_a_migration_with_only_unaffected_items_resubmits_nothing(state, registry, files, caplog):
    listing = []
    for name, file_type in UNAFFECTED.items():
        _completed(state, files[name], file_type)
        listing.append(_item(files[name], file_type))
    registry.items.return_value = listing

    with caplog.at_level(logging.INFO):
        assert resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=200) == []

    assert set(_statuses(state).values()) == {"completed"}
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("[migrate]"))
    assert "0 item(s) still on an older pipeline version" in line
    assert "3 unaffected by the change" in line


def test_a_normal_run_applies_rule_c_by_file_type(state, registry, files):
    registry.items.return_value = _seed(state, files)

    counts = reconcile_source(
        state, registry, SOURCE_ID_NAS, set(files.values()), 1.0,
        catalogue=TEST_CATALOGUE, resubmit_batch_size=200, registry_items=registry.items.return_value,
    )

    assert counts["version_resubmitted"] == 4
    assert counts["version_deferred"] == 0
    statuses = _statuses(state)
    assert all(statuses[files[name]] == "pending" for name in AFFECTED)
    assert all(statuses[files[name]] == "completed" for name in UNAFFECTED)


def test_a_normal_run_dry_run_counts_only_the_changed_types(state, registry, files):
    registry.items.return_value = _seed(state, files)

    counts = reconcile_source(
        state, registry, SOURCE_ID_NAS, set(files.values()), 1.0,
        catalogue=TEST_CATALOGUE, resubmit_batch_size=200, dry_run=True, registry_items=registry.items.return_value,
    )

    assert counts["version_would_resubmit"] == 4
    assert set(_statuses(state).values()) == {"completed"}


def test_an_item_without_a_file_type_on_the_listing_uses_its_key_suffix(state, registry, files):
    listing = _seed(state, files)
    for item in listing:
        item["file_type"] = None

    counts = reconcile_source(
        state, registry, SOURCE_ID_NAS, set(files.values()), 1.0,
        catalogue=TEST_CATALOGUE, resubmit_batch_size=200, registry_items=listing,
    )

    assert counts["version_resubmitted"] == 4
    statuses = _statuses(state)
    assert all(statuses[files[name]] == "completed" for name in UNAFFECTED)


# ---------------------------------------------------------------------------
# The endpoint's selection (ragnart/endpoint.py)
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)


def _found(key: str, file_type: str) -> FoundFile:
    return FoundFile(key=key, file_type=file_type, size=1, mtime=0.0, content_hash="h", path=key)


def _row(key: str) -> dict:
    """The local row plan_actions compares with the scan: the same hash, size and mtime as _found, and no missing mark."""
    return {
        "file_path": key, "status": "completed", "chunk_count": 2, "origin_path": key,
        "content_hash": "h", "size": 1, "mtime": 0.0, "missing_since": None,
    }


def test_the_endpoint_selects_only_the_changed_types_as_stale():
    listing = [
        _item("/srv/nas/report.pdf", "pdf"),
        _item("/srv/nas/notes.md", "md"),
        _item("claude-session://uuid", "claude_chat"),
        _item("/srv/nas/photo.png", "png", pipeline_version="p2"),
    ]

    # The p2 png is already on p2, the version before the current one, and no p2->p3 change covers png: not stale.
    assert stale_registry_keys(listing, CURRENT_PIPELINE_VERSION) == frozenset({"/srv/nas/report.pdf"})


def test_the_endpoint_plan_submits_stale_affected_items_and_skips_the_unaffected_ones():
    keys = {
        "/srv/nas/report.pdf": "pdf", "/srv/nas/photo.png": "png",
        "/srv/nas/notes.md": "md", "/srv/nas/session.jsonl": "jsonl",
    }
    found = {key: _found(key, file_type) for key, file_type in keys.items()}
    rows = {key: _row(key) for key in keys}
    listing = [_item(key, file_type) for key, file_type in keys.items()]
    stale = stale_registry_keys(listing, CURRENT_PIPELINE_VERSION)

    actions = plan_actions(
        found, rows, True, NOW, timedelta(hours=1), set(keys), allow_moves=True,
        stale_keys=stale, resubmit_limit=200,
    )

    upserted = sorted(action.key for action in actions if action.kind == "upsert")
    assert upserted == ["/srv/nas/photo.png", "/srv/nas/report.pdf"]


def test_the_endpoint_plan_respects_the_resubmit_limit_over_the_affected_items_only():
    keys = {"/srv/nas/a.pdf": "pdf", "/srv/nas/b.pdf": "pdf", "/srv/nas/c.md": "md"}
    found = {key: _found(key, file_type) for key, file_type in keys.items()}
    rows = {key: _row(key) for key in keys}
    stale = stale_registry_keys([_item(key, file_type) for key, file_type in keys.items()], CURRENT_PIPELINE_VERSION)

    actions = plan_actions(
        found, rows, True, NOW, timedelta(hours=1), set(keys), allow_moves=True,
        stale_keys=stale, resubmit_limit=1,
    )

    assert [action.key for action in actions if action.kind == "upsert"] == ["/srv/nas/a.pdf"]


# ---------------------------------------------------------------------------
# D88: a failed row whose registry reason is unprocessable is final until the file's content changes.
# ---------------------------------------------------------------------------

UNPROCESSABLE_KEY = "/srv/nas/big.pdf"
UNPROCESSABLE_REASON = "unprocessable: the windows reached the floor of 10 pages"


def _failed_row(reason: str, key: str = UNPROCESSABLE_KEY) -> dict:
    """A failed local row, as the endpoint records it after the registry's answer (reason from the registry's error)."""
    return {**_row(key), "status": "failed", "chunk_count": None, "reason": reason}


def _plan_failed(row: dict, scanned_hash: str) -> list:
    """plan_actions for one file on disk with `scanned_hash`, and its failed row."""
    found = {UNPROCESSABLE_KEY: FoundFile(key=UNPROCESSABLE_KEY, file_type="pdf", size=1, mtime=0.0,
                                          content_hash=scanned_hash, path=UNPROCESSABLE_KEY)}
    return plan_actions(found, {UNPROCESSABLE_KEY: row}, True, NOW, timedelta(hours=1),
                        {UNPROCESSABLE_KEY}, allow_moves=True)


def test_an_unprocessable_failed_row_with_the_same_hash_is_not_sent_again():
    actions = _plan_failed(_failed_row(UNPROCESSABLE_REASON), scanned_hash="h")

    assert [action.kind for action in actions] == []


def test_an_unprocessable_failed_row_is_sent_again_when_the_hash_changed():
    actions = _plan_failed(_failed_row(UNPROCESSABLE_REASON), scanned_hash="h-new")

    assert [(action.kind, action.key) for action in actions] == [("upsert", UNPROCESSABLE_KEY)]


def test_an_ordinary_failed_row_with_the_same_hash_is_still_sent_again():
    actions = _plan_failed(_failed_row("embedding timed out"), scanned_hash="h")

    assert [(action.kind, action.key) for action in actions] == [("upsert", UNPROCESSABLE_KEY)]
