"""
Tests for the migration tick of ragnart/sync_reconcile.py: resubmit_older_only() (reconcile rule (c) alone).

The tick reads the registry (info and items) and sets at most `batch_size` completed, present rows on an older pipeline
version back to pending. It must do nothing else: no orphan delete, no missing-row resubmission, no drift correction, and
no scan. The registry is a MagicMock RegistryClient; the state is a real StateDB in a tmp file. Items are real files
under tmp_path, because presence is checked on disk for this tick.
"""

from __future__ import annotations

import logging
from pathlib import Path
from unittest.mock import MagicMock

import httpx
import pytest
from conftest import TEST_CATALOGUE

from ragnart.endpoint_client import RegistryClient
from ragnart.schema import CURRENT_PIPELINE_VERSION, SOURCE_ID_NAS, SOURCE_ID_OPENCODE_K11
from ragnart.state import StateDB
from ragnart.sync_reconcile import resubmit_older_only

OPENCODE_KEY = "opencode://ses_abc"


@pytest.fixture
def state(tmp_path) -> StateDB:
    db = StateDB(str(tmp_path / "rag_state.db"))
    yield db
    db.close()


@pytest.fixture
def registry() -> MagicMock:
    client = MagicMock(spec=RegistryClient)
    client.info.return_value = {"pipeline_version": CURRENT_PIPELINE_VERSION}
    client.items.return_value = []
    return client


def _file(tmp_path: Path, name: str) -> str:
    path = tmp_path / name
    path.write_text("content", encoding="utf-8")
    return str(path)


def _item(key: str, *, owner="owner-a", pipeline_version="p1", file_type="pdf") -> dict:
    return {
        "key": key, "chunk_count": 2, "content_hash": "h", "pipeline_version": pipeline_version,
        "owner": owner, "project_id": "global", "source_type": "file", "file_type": file_type, "inconsistent": [],
    }


def _completed(state: StateDB, key: str, *, source_id=SOURCE_ID_NAS, origin_path: str | None = None) -> None:
    state.discover_or_update(
        key, "owner-a", 1_700_000_000.0, origin_path=origin_path or key,
        source_type="file", file_type="md", source_id=source_id,
    )
    state.mark_completed(key, chunk_count=2, pipeline_version="p1", content_hash="h", project_id="global")


def _statuses(state: StateDB) -> dict[str, str]:
    return {row["file_path"]: row["status"] for row in state.rows_for_reconcile()}


def test_only_rule_c_runs_and_the_other_rules_are_left_alone(state, registry, tmp_path):
    older = _file(tmp_path, "older.md")
    missing_locally = _file(tmp_path, "gone-from-registry.md")
    drifted = _file(tmp_path, "drifted.md")
    orphan_on_registry = str(tmp_path / "orphan-no-row.md")
    for key in (older, drifted, missing_locally):
        _completed(state, key)
    registry.items.return_value = [
        _item(older, pipeline_version="p1"),
        _item(drifted, owner="someone-else", pipeline_version=CURRENT_PIPELINE_VERSION),
        _item(orphan_on_registry, pipeline_version="p1"),
    ]

    resubmitted = resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=10)

    assert resubmitted == [older]
    statuses = _statuses(state)
    assert statuses[older] == "pending"
    assert statuses[missing_locally] == "completed", "rule (b) is not run"
    assert statuses[drifted] == "completed"
    registry.delete.assert_not_called()
    registry.change_metadata.assert_not_called()
    registry.upsert_bytes.assert_not_called()


def test_the_cap_limits_the_keys_and_the_log_gives_the_counts(state, registry, tmp_path, caplog):
    keys = [_file(tmp_path, f"v-{index}.md") for index in range(5)]
    for key in keys:
        _completed(state, key)
    registry.items.return_value = [_item(key) for key in keys]

    with caplog.at_level(logging.INFO, logger="ragnart.sync_reconcile"):
        resubmitted = resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=2)

    assert resubmitted == keys[:2]
    statuses = _statuses(state)
    assert [statuses[key] for key in keys] == ["pending", "pending", "completed", "completed", "completed"]
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("[migrate] ")]
    assert f"[migrate] {SOURCE_ID_NAS}: 5 item(s) still on an older pipeline version; 2 resubmitted this tick, 3 remaining; 0 unaffected by the change" in lines


def test_a_cap_of_zero_reads_nothing_and_resubmits_nothing(state, registry, tmp_path, caplog):
    key = _file(tmp_path, "one.md")
    _completed(state, key)
    registry.items.return_value = [_item(key)]

    with caplog.at_level(logging.INFO, logger="ragnart.sync_reconcile"):
        resubmitted = resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=0)

    assert resubmitted == []
    registry.info.assert_not_called()
    registry.items.assert_not_called()
    assert _statuses(state)[key] == "completed"
    assert any("cap 0" in r.getMessage() for r in caplog.records)


def test_a_negative_cap_is_refused_before_anything_is_read(state, registry):
    with pytest.raises(ValueError):
        resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=-1)
    registry.items.assert_not_called()


def test_a_row_whose_file_is_gone_is_not_resubmitted(state, registry, tmp_path):
    gone = str(tmp_path / "deleted-since-the-scan.md")
    _completed(state, gone)
    registry.items.return_value = [_item(gone)]

    resubmitted = resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=10)

    assert resubmitted == []
    assert _statuses(state)[gone] == "completed"


def test_a_pending_or_processing_row_is_not_queued_again(state, registry, tmp_path):
    key = _file(tmp_path, "in-flight.md")
    _completed(state, key)
    state.reset_to_pending(key)
    registry.items.return_value = [_item(key)]

    resubmitted = resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=10)

    assert resubmitted == []
    assert _statuses(state)[key] == "pending"


def test_an_opencode_session_counts_as_present(state, registry):
    """Its presence is not on disk. The submit path reads it from the OpenCode API and leaves it pending if that fails."""
    _completed(state, OPENCODE_KEY, source_id=SOURCE_ID_OPENCODE_K11)
    registry.items.return_value = [_item(OPENCODE_KEY)]

    resubmitted = resubmit_older_only(state, registry, SOURCE_ID_OPENCODE_K11, TEST_CATALOGUE, batch_size=10)

    assert resubmitted == [OPENCODE_KEY]


def test_a_registry_that_cannot_be_read_propagates_and_writes_nothing(state, registry, tmp_path):
    key = _file(tmp_path, "unread.md")
    _completed(state, key)
    registry.items.side_effect = httpx.ConnectError("registry down")

    with pytest.raises(httpx.ConnectError):
        resubmit_older_only(state, registry, SOURCE_ID_NAS, TEST_CATALOGUE, batch_size=10)

    assert _statuses(state)[key] == "completed"
