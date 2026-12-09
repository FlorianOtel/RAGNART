"""
Tests for utils/rag_sync_nfs.py --resubmit-older-only (the pipeline-version migration tick).

What is covered here:
  - the tick runs no scan, and sends exactly the rows its reconcile rule (c) re-queued (not other pending rows);
  - a cap of 0 sends nothing; a negative cap is refused;
  - the flag's usage rules (no --dry-run, no --user, and --batch-size only with --resubmit-older-only);
  - the tick takes the NAS-ingestion lock, as the normal run does, and never the index lock.

Nothing live is touched: the registry is a MagicMock RegistryClient, the state and store are tmp files, and the items
are tmp files. The lock, the config and the registry clients are replaced in the entry-point test.
"""

from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from conftest import TEST_REGISTRY_NAME, copy_test_catalogue

from ragnart.endpoint_client import RegistryClient
from ragnart.schema import (
    CURRENT_PIPELINE_VERSION,
    SOURCE_ID_CLAUDE_LINUX_SHARED_NFS,
    SOURCE_ID_NAS,
    SOURCE_ID_OPENCODE_K11,
)
from ragnart.state import StateDB
from ragnart.store import StoreDB

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCES = (SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_OPENCODE_K11)


@pytest.fixture
def sync_module():
    spec = importlib.util.spec_from_file_location("rag_sync_nfs", REPO_ROOT / "utils" / "rag_sync_nfs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def state_db(tmp_path):
    db = StateDB(str(tmp_path / "state" / "rag_state.db"))
    yield db
    db.close()


@pytest.fixture
def store_db(tmp_path):
    db = StoreDB(str(tmp_path / "store" / "store.db"))
    yield db
    db.close()


def _registry(pipeline_version: str = CURRENT_PIPELINE_VERSION, items: list[dict] | None = None) -> MagicMock:
    client = MagicMock(spec=RegistryClient)
    client.info.return_value = {"pipeline_version": pipeline_version}
    client.items.return_value = items or []
    client.upsert_bytes.return_value = {"request_id": "req-1", "status": "received"}
    client.upsert_text.return_value = {"request_id": "req-1", "status": "received"}
    return client


def _clients(registry: MagicMock) -> dict:
    return {source: registry for source in SOURCES}


def _config(batch: int = 200, lock: str | None = None) -> dict:
    block = {"registry_url": "http://registry.invalid:8101", "secrets": {}, "resubmit_batch_size": batch}
    if lock is not None:
        block["lock"] = lock
    return {
        "registry": {"name": TEST_REGISTRY_NAME},
        "sources": copy_test_catalogue(),
        "rag": {"scanner": {"include_extensions": [".md"]}, "sync": {"max_delete_fraction": 0.10}, "nas_ingest": block},
        "users": {},
    }


def _args(**overrides) -> argparse.Namespace:
    values = {
        "user": None, "allow_mass_delete": False, "dry_run": False, "rebuild_from_registry": False,
        "resubmit_older_only": True, "batch_size": None, "state_db": None,
    }
    values.update(overrides)
    return argparse.Namespace(**values)


def _file(tmp_path: Path, name: str) -> str:
    path = tmp_path / name
    path.write_text("content", encoding="utf-8")
    return str(path)


def _item(key: str, pipeline_version: str = "p1", file_type: str = "pdf") -> dict:
    return {
        "key": key, "chunk_count": 2, "content_hash": "h", "pipeline_version": pipeline_version,
        "owner": "owner-a", "project_id": "global", "source_type": "file", "file_type": file_type, "inconsistent": [],
    }


def _completed(state_db: StateDB, key: str) -> None:
    state_db.discover_or_update(key, "owner-a", 1_700_000_000.0, origin_path=key, source_type="file",
                                file_type="md", source_id=SOURCE_ID_NAS)
    state_db.mark_completed(key, chunk_count=2, pipeline_version="p1", content_hash="h", project_id="global")


def _statuses(state_db: StateDB) -> dict[str, str]:
    return {row["file_path"]: row["status"] for row in state_db.rows_for_reconcile()}


def _no_scan(monkeypatch, sync_module):
    for name in ("scan_nfs_roots", "scan_claude_chats", "scan_opencode_sessions"):
        monkeypatch.setattr(sync_module, name, lambda *a, **k: pytest.fail("the migration tick must not scan"))


def test_the_tick_scans_nothing_and_sends_exactly_the_rows_it_requeued(sync_module, state_db, store_db, tmp_path, monkeypatch):
    _no_scan(monkeypatch, sync_module)
    first, second = _file(tmp_path, "a-older.md"), _file(tmp_path, "b-older.md")
    for key in (first, second):
        _completed(state_db, key)
    # A new file the normal scan queued and that no tick has requeued: it stays pending for the normal run.
    unrelated = _file(tmp_path, "c-new.md")
    state_db.discover_or_update(unrelated, "owner-a", 1_700_000_000.0, origin_path=unrelated, source_type="file",
                                file_type="md", source_id=SOURCE_ID_NAS)
    registry = _registry(items=[_item(first), _item(second)])

    exit_code = sync_module.run_resubmit_older_only(_config(), state_db, store_db, _clients(registry), _args(batch_size=1))

    assert exit_code == 0
    sent = [call.args[1] for call in registry.upsert_bytes.call_args_list]
    assert sent == [first], "exactly the one row the cap allowed is sent"
    statuses = _statuses(state_db)
    assert statuses[first] == "processing"
    assert statuses[second] == "completed"
    assert statuses[unrelated] == "pending"
    registry.delete.assert_not_called()
    registry.change_metadata.assert_not_called()


def test_a_cap_of_zero_sends_nothing_and_leaves_every_row_as_it_was(sync_module, state_db, store_db, tmp_path, monkeypatch):
    _no_scan(monkeypatch, sync_module)
    key = _file(tmp_path, "older.md")
    _completed(state_db, key)
    registry = _registry(items=[_item(key)])

    sync_module.run_resubmit_older_only(_config(), state_db, store_db, _clients(registry), _args(batch_size=0))

    registry.upsert_bytes.assert_not_called()
    registry.upsert_text.assert_not_called()
    assert _statuses(state_db)[key] == "completed"


def test_a_negative_batch_size_is_a_usage_error_and_nothing_runs(sync_module, monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv", ["rag_sync_nfs.py", "--resubmit-older-only", "--batch-size", "-1"],
    )
    monkeypatch.setattr(sync_module, "acquire_or_exit", lambda path: pytest.fail("no lock for a usage error"))

    with pytest.raises(SystemExit) as info:
        sync_module.main()

    assert info.value.code == 2


@pytest.mark.parametrize("extra", [["--dry-run"], ["--user", "owner-a"], ["--allow-mass-delete"], ["--rebuild-from-registry"]])
def test_the_tick_refuses_the_options_that_mean_a_scan_or_a_write_elsewhere(sync_module, monkeypatch, extra):
    monkeypatch.setattr("sys.argv", ["rag_sync_nfs.py", "--resubmit-older-only", *extra])

    with pytest.raises(SystemExit) as info:
        sync_module.main()

    assert info.value.code == 2


def test_batch_size_is_refused_without_the_tick_flag(sync_module, monkeypatch):
    monkeypatch.setattr("sys.argv", ["rag_sync_nfs.py", "--batch-size", "5"])

    with pytest.raises(SystemExit) as info:
        sync_module.main()

    assert info.value.code == 2


def test_the_tick_takes_the_nas_ingestion_lock_and_not_the_index_lock(sync_module, monkeypatch, tmp_path):
    config = _config(lock=str(tmp_path / "rag-nas-ingest.lock"))
    taken: list[str] = []
    seen: list[argparse.Namespace] = []
    monkeypatch.setattr(sync_module, "load_config", lambda _path=None: config)
    monkeypatch.setattr(sync_module, "acquire_or_exit", lambda path: taken.append(path))
    monkeypatch.setattr(sync_module, "build_clients", lambda cfg: _clients(_registry()))
    monkeypatch.setattr(sync_module, "state_db_path", lambda cfg: str(tmp_path / "rag_state.db"))
    monkeypatch.setattr(sync_module, "store_db_path", lambda cfg: str(tmp_path / "store.db"))
    monkeypatch.setattr(sync_module, "_run_against_registry",
                        lambda cfg, db, store, clients, args: seen.append(args) or 0)
    monkeypatch.setattr("sys.argv", ["rag_sync_nfs.py", "--resubmit-older-only", "--batch-size", "7"])

    with pytest.raises(SystemExit) as info:
        sync_module.main()

    assert info.value.code == 0
    assert taken == [str(tmp_path / "rag-nas-ingest.lock")]
    assert seen[0].resubmit_older_only is True and seen[0].batch_size == 7


def test_the_normal_run_config_accepts_a_batch_size_of_zero_and_refuses_a_negative_one(sync_module):
    assert sync_module.resubmit_batch_size(_config(batch=0)) == 0
    with pytest.raises(ValueError, match="resubmit_batch_size"):
        sync_module.resubmit_batch_size(_config(batch=-1))
