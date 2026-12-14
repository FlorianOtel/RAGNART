"""
Tests for ragnart/intake_worker.py, the registry's intake worker (v0.3 B1).

The store is a real StoreDB in a temporary directory, so the intake rows, the spool files and
the status transitions are the real ones. Qdrant is a MagicMock, and the embedder is an AsyncMock:
no live service is used and the production lock file is never taken (acquire_or_exit is stubbed in
the lock test).
"""

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from conftest import TEST_ALIAS, TEST_PHYSICAL_COLLECTION, TEST_RAG_MODEL, answer_alias, write_test_config

from ragnart import ingest, ingest_api, intake_worker, store as store_module
from ragnart.config import load_config, store_db_path
from ragnart.conversion import ConversionAttempt, UnprocessableError
from ragnart.ingest import IngestResult
from ragnart.lock import EXIT_LOCK_HELD
from ragnart.store import StoreDB
from ragnart.schema import CURRENT_PIPELINE_VERSION, FIELD_FILE_NAME, FIELD_SOURCE_PATH

# A complete configuration for main(): the registry name, the lock and the Qdrant the writer checks.
_INTAKE_TEST_CONFIG = {
    "registry": {"name": "testregistry"},
    "db_base_path": "/unused",
    "rag": {
        "ingest_lock": "/unused",
        "qdrant_url": "u",
        "qdrant_collection": "testregistry-physical",
        "embedding_model": "bge-m3",
        "ollama_url": TEST_RAG_MODEL["ollama_url"],
    },
}

RAG_CFG = {
    "embedding_model": "bge-m3",
    "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {
        "max_text_file_size_bytes": 5_000_000,
        "fffd_ratio_threshold": 0.005,
        "max_chunks_per_item": 5000,
    },
}


@pytest.fixture(autouse=True)
def _no_live_services(monkeypatch):
    """Replace the collection check, the embedder and sparse readiness. Returns the embedder mock."""
    monkeypatch.setattr(ingest, "_is_sparse_ready", lambda _client, _name: False)
    embed = AsyncMock(side_effect=lambda texts, **_kwargs: [[0.1, 0.2, 0.3, 0.4] for _ in texts])
    monkeypatch.setattr(ingest, "embed_batch", embed)
    return embed


@pytest.fixture
def store(tmp_path):
    """A writable store with two endpoint sources, MBP (filesystem) and claude-MBP (claude_code)."""
    db = StoreDB(str(tmp_path / "store.db"))
    db.register_source("MBP", "filesystem", "endpoint", "owner-a", hashlib.sha256(b"s1").hexdigest())
    db.register_source("claude-MBP", "claude_code", "endpoint", "owner-a", hashlib.sha256(b"s2").hexdigest())
    yield db
    db.close()


@pytest.fixture
def qdrant():
    """A mocked Qdrant client. Its count is 0 by default: the target key of a move is free."""
    client = MagicMock()
    client.count.return_value = SimpleNamespace(count=0)
    return client


def _spool(tmp_path: Path, request_id: str, data: bytes) -> str:
    """Write uploaded bytes to a spool file named after the request, as the ingestion API does."""
    spool_dir = tmp_path / "spool"
    spool_dir.mkdir(exist_ok=True)
    path = spool_dir / request_id
    path.write_bytes(data)
    return str(path)


def _drain(store, qdrant, rag_cfg=None) -> int:
    """Run the worker over the queue, once. Returns how many requests it processed."""
    return asyncio.run(intake_worker.drain_intake(store, rag_cfg or RAG_CFG, qdrant, TEST_ALIAS)).processed


def _delete_filter_values(qdrant: MagicMock) -> dict:
    """The {key: value} of the must-conditions of the last delete's filter."""
    selector = qdrant.delete.call_args.kwargs["points_selector"]
    return {condition.key: condition.match.value for condition in selector.filter.must}


def _set_payload_filter_values(qdrant: MagicMock) -> dict:
    """The {key: value} of the must-conditions of the last set_payload's filter."""
    return {condition.key: condition.match.value for condition in qdrant.set_payload.call_args.kwargs["points"].must}


# ---------------------------------------------------------------------------
# Upserts
# ---------------------------------------------------------------------------

def _upserted_payloads(qdrant: MagicMock) -> list[dict]:
    """The payload of every point the worker upserted, across all batches."""
    return [point.payload for call in qdrant.upsert.call_args_list for point in call.kwargs["points"]]


class TestSubmittedThroughTheApi:
    """
    A submitted item goes through the real routes and the real worker. POST /v1/upsert/bytes writes the intake row,
    the worker applies it, and POST /v1/delete removes it by its URI. Qdrant is the mock of this file, so "removed" is
    the delete filter the worker sent.
    """

    @pytest.fixture
    def registry(self, ragnart_config, qdrant, monkeypatch):
        """A configuration that declares one connector, a store with a declared and a web source, and the API running."""
        write_test_config(ragnart_config, {
            "rag": {
                "admission": {"max_text_file_size_bytes": 5_000_000, "max_chunks_per_item": 5000,
                              "fffd_ratio_threshold": 0.005},
                "scanner": {"include_extensions": [".md"]},
            },
            "connectors": [{"type": "examplestore", "schemes": ["examplestore"],
                            "fetcher": "fetchers/examplestore.py:fetch"}],
        })
        config = load_config()
        db = StoreDB(store_db_path(config))
        db.register_source("examplestore-src", "examplestore", "endpoint", "owner-a",
                           hashlib.sha256(b"examplestore-secret").hexdigest())
        db.register_source("web-MBP", "web", "endpoint", "owner-a", hashlib.sha256(b"web-secret").hexdigest())
        db.close()
        answer_alias(qdrant)
        monkeypatch.setattr(ingest_api, "get_client", lambda url, timeout=60: qdrant)
        with TestClient(ingest_api.app) as client:
            yield client, config

    @staticmethod
    def _post_bytes(client, secret: str, key: str, metadata: dict | None = None):
        data = {"key": key, "file_type": "md"}
        if metadata is not None:
            data["metadata"] = json.dumps(metadata)
        return client.post(
            "/v1/upsert/bytes",
            headers={"Authorization": f"Bearer {secret}"},
            files={"file": ("item.md", b"# Notes\n\nA submitted note, long enough to index.\n", "text/markdown")},
            data=data,
        )

    @staticmethod
    def _work_one_request(config, qdrant) -> None:
        """Run the worker once over the queue: exactly one request is waiting."""
        store = StoreDB(store_db_path(config))
        try:
            assert _drain(store, qdrant) == 1
        finally:
            store.close()

    @staticmethod
    def _status(config, request_id: str) -> str:
        store = StoreDB(store_db_path(config), read_only=True)
        try:
            return store.intake_by_id(request_id)["status"]
        finally:
            store.close()

    def test_a_declared_item_is_indexed_with_its_origin_and_removed_by_its_uri(self, registry, qdrant):
        client, config = registry
        key = "examplestore://collection-a/item-1"

        response = self._post_bytes(client, "examplestore-secret", key, {"origin_title": "Item one"})
        assert response.status_code == 202
        self._work_one_request(config, qdrant)
        assert self._status(config, response.json()["request_id"]) == "completed"

        payloads = _upserted_payloads(qdrant)
        assert payloads
        for payload in payloads:
            assert payload["source_id"] == "examplestore-src"
            assert payload["source_type"] == "external"
            assert payload["origin_uri"] == key
            assert payload[FIELD_SOURCE_PATH] == key
            assert payload[FIELD_FILE_NAME] == "Item one"

        deletes_before = qdrant.delete.call_count
        response = client.post("/v1/delete", headers={"Authorization": "Bearer examplestore-secret"}, json={"key": key})
        assert response.status_code == 202
        self._work_one_request(config, qdrant)
        assert self._status(config, response.json()["request_id"]) == "completed"
        assert qdrant.delete.call_count == deletes_before + 1
        assert _delete_filter_values(qdrant) == {"source_id": "examplestore-src", FIELD_SOURCE_PATH: key}

    def test_a_web_item_is_named_by_the_last_segment_of_its_https_key(self, registry, qdrant):
        client, config = registry
        key = "https://www.example.test/docs/guide"

        response = self._post_bytes(client, "web-secret", key)
        assert response.status_code == 202
        self._work_one_request(config, qdrant)
        assert self._status(config, response.json()["request_id"]) == "completed"

        payloads = _upserted_payloads(qdrant)
        assert payloads
        for payload in payloads:
            assert payload["source_id"] == "web-MBP"
            assert payload["source_type"] == "external"
            assert payload["origin_uri"] == key
            assert payload[FIELD_FILE_NAME] == "guide"

        deletes_before = qdrant.delete.call_count
        response = client.post("/v1/delete", headers={"Authorization": "Bearer web-secret"}, json={"key": key})
        assert response.status_code == 202
        self._work_one_request(config, qdrant)
        assert self._status(config, response.json()["request_id"]) == "completed"
        assert qdrant.delete.call_count == deletes_before + 1
        assert _delete_filter_values(qdrant) == {"source_id": "web-MBP", FIELD_SOURCE_PATH: key}


class TestUpsert:
    def test_bytes_upsert_completes_with_chunk_count_and_removes_spool(self, store, qdrant, tmp_path):
        body = b"# Notes\n\nA plain markdown note from the Mac, long enough to chunk.\n"
        request_id = "req-bytes-1"
        spool = _spool(tmp_path, request_id, body)
        store.insert_intake(
            "MBP", "upsert", "/Users/owner-a/src-a/notes.md",
            file_type="md", spool_path=spool, request_id=request_id,
        )

        assert _drain(store, qdrant) == 1

        row = store.intake_by_id(request_id)
        assert row["status"] == "completed"
        assert row["chunk_count"] > 0
        assert row["content_hash"] == hashlib.md5(body).hexdigest()
        assert row["pipeline_version"] == CURRENT_PIPELINE_VERSION
        assert row["admission_reason"] is None
        assert not Path(spool).exists()

        # The points carry the source's stored id and the source's registered owner.
        points = [p for call in qdrant.upsert.call_args_list for p in call.kwargs["points"]]
        assert len(points) == row["chunk_count"]
        assert points[0].payload["source_id"] == "MBP"
        assert points[0].payload["owner"] == "owner-a"

    def test_modified_at_from_the_row_is_written_to_every_point(self, store, qdrant, tmp_path):
        # F1: the endpoint's modification time reaches the points unchanged, for bytes and for text.
        stamp = "2023-11-14T22:13:20+00:00"
        bytes_id = "req-mod-bytes"
        store.insert_intake(
            "MBP", "upsert", "/Users/owner-a/src-a/dated.md", file_type="md",
            spool_path=_spool(tmp_path, bytes_id, b"# Dated\n\nA note with a known modification time.\n"),
            modified_at=stamp, request_id=bytes_id,
        )
        text_id = "req-mod-text"
        store.insert_intake(
            "claude-MBP", "upsert", "claude-session://dated",
            text="a session with a known modification time. " * 20,
            modified_at=stamp, request_id=text_id,
        )

        _drain(store, qdrant)

        assert store.intake_by_id(bytes_id)["status"] == "completed"
        assert store.intake_by_id(text_id)["status"] == "completed"
        for call in qdrant.upsert.call_args_list:
            for point in call.kwargs["points"]:
                assert point.payload["modified_at"] == stamp

    def test_text_upsert_completes_for_claude_source(self, store, qdrant):
        request_id = "req-text-1"
        store.insert_intake(
            "claude-MBP", "upsert", "claude-session://abc",
            text="a rendered session about planning. " * 30,
            metadata={"session_id": "abc", "session_title": "Planning"},
            request_id=request_id,
        )

        _drain(store, qdrant)

        row = store.intake_by_id(request_id)
        assert row["status"] == "completed"
        assert row["chunk_count"] > 0
        points = [p for call in qdrant.upsert.call_args_list for p in call.kwargs["points"]]
        assert points[0].payload["source_type"] == "claude_session"
        assert points[0].payload["file_name"] == "Planning"

    def test_ignored_upload_sets_admission_reason_and_removes_spool(self, store, qdrant, tmp_path):
        request_id = "req-bin-1"
        spool = _spool(tmp_path, request_id, b"text-ish\x00but binary")
        store.insert_intake(
            "MBP", "upsert", "/Users/owner-a/src-a/bin.txt",
            file_type="txt", spool_path=spool, request_id=request_id,
        )

        _drain(store, qdrant)

        row = store.intake_by_id(request_id)
        assert row["status"] == "ignored"
        assert row["admission_reason"] == "binary: NUL byte in first 8KB"
        assert row["chunk_count"] == 0
        assert not Path(spool).exists()
        qdrant.upsert.assert_not_called()


# ---------------------------------------------------------------------------
# Failures
# ---------------------------------------------------------------------------

class TestFailures:
    def test_failed_upload_records_error_keeps_spool_and_next_request_still_runs(
        self, store, qdrant, tmp_path, monkeypatch,
    ):
        # The embedding of the failing upload fails; every other embedding succeeds. The failure is
        # keyed on the upload's text, not on call order: with a worker pool the requests interleave.
        async def flaky_embed(texts, **_kwargs):
            if any("failing upload" in text for text in texts):
                raise RuntimeError("embedder down")
            return [[0.1, 0.2, 0.3, 0.4] for _ in texts]

        monkeypatch.setattr(ingest, "embed_batch", flaky_embed)
        failing_id = "req-fail-1"
        spool = _spool(tmp_path, failing_id, b"plain text body for the failing upload " * 5)
        store.insert_intake(
            "MBP", "upsert", "/Users/owner-a/src-a/fails.txt",
            file_type="txt", spool_path=spool, request_id=failing_id,
        )
        next_id = "req-after-1"
        store.insert_intake(
            "claude-MBP", "upsert", "claude-session://after",
            text="a later session that must still be processed. " * 20, request_id=next_id,
        )

        assert _drain(store, qdrant) == 2

        failed = store.intake_by_id(failing_id)
        assert failed["status"] == "failed"
        assert failed["error"] == "embedder down"
        assert Path(spool).exists()  # kept for diagnosis
        assert store.intake_by_id(next_id)["status"] == "completed"

    def test_error_text_is_cut_to_500_characters(self, store, qdrant):
        request_id = "req-long-error"
        store.insert_intake("MBP", "delete", "/a.md", request_id=request_id)
        qdrant.delete.side_effect = RuntimeError("e" * 900)

        _drain(store, qdrant)

        row = store.intake_by_id(request_id)
        assert row["status"] == "failed"
        assert len(row["error"]) == 500

    def test_unknown_source_fails_the_request(self, store, qdrant):
        request_id = "req-ghost"
        store.insert_intake("ghost", "delete", "/a.md", request_id=request_id)

        _drain(store, qdrant)

        row = store.intake_by_id(request_id)
        assert row["status"] == "failed"
        assert row["error"] == "unknown source"
        qdrant.delete.assert_not_called()


# ---------------------------------------------------------------------------
# Key and metadata changes (no re-embedding)
# ---------------------------------------------------------------------------

class TestDeleteAndChanges:
    def test_delete_filters_by_source_and_key(self, store, qdrant):
        request_id = "req-del-1"
        store.insert_intake("MBP", "delete", "/Users/owner-a/src-a/a.md", request_id=request_id)

        _drain(store, qdrant)

        assert store.intake_by_id(request_id)["status"] == "completed"
        qdrant.delete.assert_called_once()
        assert qdrant.delete.call_args.kwargs["wait"] is True
        # Exactly the two conditions. A sibling source holding the same key is not matched.
        assert _delete_filter_values(qdrant) == {"source_id": "MBP", FIELD_SOURCE_PATH: "/Users/owner-a/src-a/a.md"}

    def test_change_key_rewrites_key_fields_without_embedding(self, store, qdrant, _no_live_services):
        request_id = "req-move-1"
        store.insert_intake(
            "MBP", "change_key", "/Users/owner-a/src-a/a.md",
            new_key="/Users/owner-a/src-a/sub/b.md", request_id=request_id,
        )

        _drain(store, qdrant)

        assert store.intake_by_id(request_id)["status"] == "completed"
        qdrant.set_payload.assert_called_once()
        call = qdrant.set_payload.call_args
        assert call.kwargs["payload"] == {
            FIELD_SOURCE_PATH: "/Users/owner-a/src-a/sub/b.md",
            FIELD_FILE_NAME: "b.md",
        }
        assert _set_payload_filter_values(qdrant) == {"source_id": "MBP", FIELD_SOURCE_PATH: "/Users/owner-a/src-a/a.md"}
        assert call.kwargs["wait"] is True
        # The vectors are kept: nothing is embedded, nothing is re-inserted.
        _no_live_services.assert_not_called()
        qdrant.upsert.assert_not_called()
        qdrant.delete.assert_not_called()

    def test_change_key_onto_a_key_with_points_fails_and_changes_nothing(self, store, qdrant):
        # F3: the count of the target key is exact; any point there refuses the move before set_payload.
        qdrant.count.return_value = SimpleNamespace(count=1)
        request_id = "req-collide-1"
        store.insert_intake(
            "MBP", "change_key", "/Users/owner-a/src-a/a.md",
            new_key="/Users/owner-a/src-a/taken.md", request_id=request_id,
        )

        _drain(store, qdrant)

        row = store.intake_by_id(request_id)
        assert row["status"] == "failed"
        assert row["error"] == "target key already has points"
        qdrant.set_payload.assert_not_called()
        # The count looks at the target key of this source only, with exact=True.
        assert qdrant.count.call_args.kwargs["exact"] is True
        count_filter = qdrant.count.call_args.kwargs["count_filter"]
        assert {c.key: c.match.value for c in count_filter.must} == {
            "source_id": "MBP", FIELD_SOURCE_PATH: "/Users/owner-a/src-a/taken.md",
        }

    def test_change_metadata_sets_owner_on_the_items_points(self, store, qdrant):
        request_id = "req-owner-1"
        store.insert_intake(
            "MBP", "change_metadata", "/Users/owner-a/src-a/a.md",
            metadata={"owner": "owner-b"}, request_id=request_id,
        )

        _drain(store, qdrant)

        assert store.intake_by_id(request_id)["status"] == "completed"
        assert qdrant.set_payload.call_args.kwargs["payload"] == {"owner": "owner-b"}
        assert _set_payload_filter_values(qdrant) == {"source_id": "MBP", FIELD_SOURCE_PATH: "/Users/owner-a/src-a/a.md"}

    def test_change_metadata_refuses_fields_other_than_owner(self, store, qdrant):
        # A source_id change in a row would move points to another source. The worker refuses it.
        request_id = "req-bad-meta"
        store.insert_intake(
            "MBP", "change_metadata", "/Users/owner-a/src-a/a.md",
            metadata={"source_id": "nas"}, request_id=request_id,
        )

        _drain(store, qdrant)

        row = store.intake_by_id(request_id)
        assert row["status"] == "failed"
        assert "not changeable" in row["error"]
        qdrant.set_payload.assert_not_called()


# ---------------------------------------------------------------------------
# Order and the lock
# ---------------------------------------------------------------------------

class TestOrderAndLock:
    def test_requests_are_processed_oldest_created_at_first(self, store, qdrant, monkeypatch):
        # Insert in the order k1, k2, k3, but give them created_at times that put k2 first, then k3, then k1.
        times = iter([
            "2026-11-19T00:00:03.000000+00:00",  # k1 is the newest
            "2026-11-19T00:00:01.000000+00:00",  # k2 is the oldest
            "2026-11-19T00:00:02.000000+00:00",  # k3 is in between
        ])
        real_now = store_module._now
        monkeypatch.setattr(store_module, "_now", lambda: next(times))
        for key in ("k1", "k2", "k3"):
            store.insert_intake("MBP", "delete", key, request_id=f"req-{key}")
        # Put back the real clock before the worker runs, so its own status updates use it.
        monkeypatch.setattr(store_module, "_now", real_now)

        _drain(store, qdrant)

        deleted_keys = [call.kwargs["points_selector"].filter.must[1].match.value
                        for call in qdrant.delete.call_args_list]
        assert deleted_keys == ["k2", "k3", "k1"]

    def test_lock_held_exits_75_and_no_request_is_touched(self, store, monkeypatch):
        # The lock is refused, as the real acquire_or_exit does on contention.
        def refuse_lock(lock_path: str) -> None:
            sys.exit(EXIT_LOCK_HELD)

        request_id = "req-untouched"
        store.insert_intake("MBP", "delete", "/a.md", request_id=request_id)
        monkeypatch.setattr(intake_worker, "load_config", lambda *args: _INTAKE_TEST_CONFIG)
        monkeypatch.setattr(intake_worker, "acquire_or_exit", refuse_lock)
        opened = MagicMock(return_value=store)
        monkeypatch.setattr(intake_worker, "open_store", opened)

        with pytest.raises(SystemExit) as exc_info:
            intake_worker.main()

        assert exc_info.value.code == EXIT_LOCK_HELD
        opened.assert_not_called()
        assert store.intake_by_id(request_id)["status"] == "received"

    def test_orphaned_processing_rows_are_requeued_and_processed_under_the_lock(self, store, qdrant, monkeypatch, caplog):
        # F5: a row left 'processing' by a crashed run is set back to 'received' by main(), then processed.
        request_id = "req-orphan-1"
        store.insert_intake("MBP", "delete", "/Users/owner-a/src-a/orphan.md", request_id=request_id)
        store.update_intake(request_id, status="processing")
        monkeypatch.setattr(intake_worker, "load_config", lambda *args: _INTAKE_TEST_CONFIG)
        monkeypatch.setattr(intake_worker, "acquire_or_exit", lambda _path: None)
        monkeypatch.setattr(intake_worker, "open_store", lambda _config: store)
        monkeypatch.setattr(intake_worker, "get_client", lambda _url: answer_alias(qdrant))
        # main() closes the store when it ends; keep it open so the test can read the row.
        monkeypatch.setattr(store, "close", lambda: None)

        with caplog.at_level("WARNING", logger="ragnart.intake_worker"):
            assert intake_worker.main() == 0

        assert store.intake_by_id(request_id)["status"] == "completed"
        assert any("1 request(s) left processing" in r.getMessage() for r in caplog.records)

    def test_reset_processing_intake_counts_and_refreshes_only_processing_rows(self, store):
        orphan_id, waiting_id = "req-reset-a", "req-reset-b"
        store.insert_intake("MBP", "delete", "/a.md", request_id=orphan_id)
        store.insert_intake("MBP", "delete", "/b.md", request_id=waiting_id)
        store.update_intake(orphan_id, status="processing")
        before = store.intake_by_id(orphan_id)["updated_at"]

        assert store.reset_processing_intake() == (1, 0)

        orphan = store.intake_by_id(orphan_id)
        assert orphan["status"] == "received"
        assert orphan["updated_at"] > before
        assert store.intake_by_id(waiting_id)["status"] == "received"
        assert store.reset_processing_intake() == (0, 0)

    def test_empty_queue_exits_zero(self, store, monkeypatch):
        monkeypatch.setattr(intake_worker, "load_config", lambda *args: _INTAKE_TEST_CONFIG)
        monkeypatch.setattr(intake_worker, "acquire_or_exit", lambda _path: None)
        monkeypatch.setattr(intake_worker, "open_store", lambda _config: store)
        monkeypatch.setattr(intake_worker, "get_client", lambda _url: answer_alias(MagicMock()))

        assert intake_worker.main() == 0


# ---------------------------------------------------------------------------
# Per-item fields: owner, tag and project_id reach ingest_content (session B2, A.4)
# ---------------------------------------------------------------------------

class TestPerItemFields:
    def test_bytes_upsert_on_a_no_fixed_owner_source_writes_the_rows_owner_tag_and_project(
        self, store, qdrant, tmp_path,
    ):
        # nas has no fixed owner: the row names the item's owner, and carries its tag and project.
        store.upsert_project("proj-1", "/srv/nas/owner-a/proj", "My Project", "owner-a", "nas")
        request_id = "req-nas-fields"
        spool = _spool(tmp_path, request_id, b"# Certificate\n\nA note about a certificate course.\n")
        store.insert_intake(
            "nas", "upsert", "/srv/nas/owner-a/proj/cert.md",
            file_type="md", spool_path=spool, request_id=request_id,
            owner="owner-a", tag="certifications", project_id="proj-1",
        )

        assert _drain(store, qdrant) == 1

        assert store.intake_by_id(request_id)["status"] == "completed"
        points = [p for call in qdrant.upsert.call_args_list for p in call.kwargs["points"]]
        assert points
        for point in points:
            assert point.payload["owner"] == "owner-a"
            assert point.payload["tag"] == "certifications"
            assert point.payload["project_id"] == "proj-1"
            assert point.payload["source_id"] == "nas"

    def test_missing_row_fields_fall_back_to_the_source_owner_no_tag_and_global(self, store, qdrant):
        # A fixed-owner source (MBP) sends no owner, tag or project: the points get the source's owner,
        # an empty tag and the global project, as B1 wrote them.
        request_id = "req-fallback"
        store.insert_intake(
            "claude-MBP", "upsert", "claude-session://fallback",
            text="a session that names no owner, tag or project. " * 20, request_id=request_id,
        )

        _drain(store, qdrant)

        assert store.intake_by_id(request_id)["status"] == "completed"
        points = [p for call in qdrant.upsert.call_args_list for p in call.kwargs["points"]]
        assert points[0].payload["owner"] == "owner-a"
        assert points[0].payload["tag"] == ""
        assert points[0].payload["project_id"] == "global"

    def test_opencode_text_upsert_is_stored_as_an_opencode_session_without_a_hash(self, store, qdrant):
        # The connector of the source (opencode) reaches ingest_content: the opencode type, no hash.
        request_id = "req-oc-1"
        store.insert_intake(
            "opencode-k11", "upsert", "opencode://ses_abc",
            text="an opencode session rendered by the sender. " * 20,
            metadata={"session_id": "ses_abc", "session_title": "Planning"},
            owner="owner-a", request_id=request_id,
        )

        _drain(store, qdrant)

        row = store.intake_by_id(request_id)
        assert row["status"] == "completed"
        assert row["content_hash"] is None
        points = [p for call in qdrant.upsert.call_args_list for p in call.kwargs["points"]]
        assert points[0].payload["source_type"] == "opencode_session"
        assert points[0].payload["file_type"] == "opencode"
        assert points[0].payload["file_name"] == "Planning"
        assert points[0].payload["content_hash"] is None

    def test_change_metadata_project_id_is_set_on_the_items_points(self, store, qdrant):
        store.upsert_project("proj-1", "/Users/owner-a/src-a/proj", "My Project", "owner-a", "MBP")
        request_id = "req-proj-1"
        store.insert_intake(
            "MBP", "change_metadata", "/Users/owner-a/src-a/a.md",
            metadata={"project_id": "proj-1"}, request_id=request_id,
        )

        _drain(store, qdrant)

        assert store.intake_by_id(request_id)["status"] == "completed"
        assert qdrant.set_payload.call_args.kwargs["payload"] == {"project_id": "proj-1"}
        assert _set_payload_filter_values(qdrant) == {"source_id": "MBP", FIELD_SOURCE_PATH: "/Users/owner-a/src-a/a.md"}


# ---------------------------------------------------------------------------
# The worker pool (session B2, A.4b)
# ---------------------------------------------------------------------------

def _fake_result() -> IngestResult:
    """An ingest_content result for a request the fake applied."""
    return IngestResult("completed", None, 1, None, "p1")


class TestWorkerPool:
    def test_requests_for_the_same_key_never_overlap_and_keep_their_order(self, store, qdrant, monkeypatch):
        # Three upserts of one item, with the work held open for a moment so that a second worker would
        # overlap the first if it were allowed to. The recorded events must be strictly start/end pairs.
        events: list[tuple[str, str]] = []

        async def slow_ingest(**kwargs):
            events.append(("start", kwargs["text"]))
            await asyncio.sleep(0.02)
            events.append(("end", kwargs["text"]))
            return _fake_result()

        monkeypatch.setattr(intake_worker, "ingest_content", slow_ingest)
        for text in ("first", "second", "third"):
            store.insert_intake(
                "claude-MBP", "upsert", "claude-session://same-item", text=text,
            )

        # The timeout keeps a regression from hanging the suite.
        asyncio.run(asyncio.wait_for(intake_worker.drain_intake(store, RAG_CFG, qdrant, TEST_ALIAS, workers=3), timeout=20))

        assert events == [
            ("start", "first"), ("end", "first"),
            ("start", "second"), ("end", "second"),
            ("start", "third"), ("end", "third"),
        ]

    def test_requests_for_different_keys_run_in_parallel(self, store, qdrant, monkeypatch):
        # Two different items: each ingest waits at a barrier that only opens when both are in flight.
        # Run one after the other, the first would wait out its timeout and fail the request.
        async def run() -> None:
            barrier = asyncio.Barrier(2)

            async def meet_at_barrier(**_kwargs):
                await asyncio.wait_for(barrier.wait(), timeout=5)
                return _fake_result()

            monkeypatch.setattr(intake_worker, "ingest_content", meet_at_barrier)
            first = store.insert_intake("claude-MBP", "upsert", "claude-session://item-a", text="a " * 30)
            second = store.insert_intake("claude-MBP", "upsert", "claude-session://item-b", text="b " * 30)
            processed = await asyncio.wait_for(
                intake_worker.drain_intake(store, RAG_CFG, qdrant, TEST_ALIAS, workers=2), timeout=20,
            )
            assert processed.processed == 2
            assert store.intake_by_id(first)["status"] == "completed"
            assert store.intake_by_id(second)["status"] == "completed"

        asyncio.run(run())

    def test_every_request_is_applied_exactly_once_across_the_pool(self, store, qdrant, monkeypatch):
        # Twenty requests, one per item, through four workers: each item is ingested once, and none is skipped.
        # This is the pool property the daemon's pool test checked for files.
        applied: list[str] = []

        async def record(**kwargs):
            applied.append(kwargs["key"])
            await asyncio.sleep(0.001)
            return _fake_result()

        monkeypatch.setattr(intake_worker, "ingest_content", record)
        keys = [f"claude-session://item-{index:02d}" for index in range(20)]
        for key in keys:
            store.insert_intake("claude-MBP", "upsert", key, text="a " * 30)

        processed = asyncio.run(
            asyncio.wait_for(intake_worker.drain_intake(store, RAG_CFG, qdrant, TEST_ALIAS, workers=4), timeout=20),
        )

        assert processed.processed == 20
        assert sorted(applied) == sorted(keys)
        assert len(applied) == len(set(applied))

    def test_a_change_key_to_b_is_applied_before_a_later_upsert_of_b(self, store, qdrant, tmp_path):
        # The change_key moves A to B. The later upsert of B is held back until the move is done, so the
        # move's set_payload is recorded before the upsert's points are written.
        store.insert_intake(
            "MBP", "change_key", "/Users/owner-a/src-a/a.md", new_key="/Users/owner-a/src-a/b.md", request_id="req-cb-move",
        )
        spool = _spool(tmp_path, "req-cb-upsert", b"# B\n\nThe note that lands on key B after the move.\n")
        store.insert_intake(
            "MBP", "upsert", "/Users/owner-a/src-a/b.md", file_type="md",
            spool_path=spool, request_id="req-cb-upsert",
        )

        assert _drain(store, qdrant) == 2

        assert store.intake_by_id("req-cb-move")["status"] == "completed"
        assert store.intake_by_id("req-cb-upsert")["status"] == "completed"
        names = [name for name, _args, _kwargs in qdrant.mock_calls]
        assert names.index("set_payload") < names.index("upsert")

    def test_a_worker_pool_must_have_at_least_one_worker(self, store, qdrant):
        with pytest.raises(ValueError, match="at least one worker"):
            asyncio.run(intake_worker.drain_intake(store, RAG_CFG, qdrant, TEST_ALIAS, workers=0))

    def test_workers_flag_defaults_to_three_and_can_be_set(self):
        assert intake_worker._parse_args([]).workers == 3
        assert intake_worker._parse_args(["--workers", "5"]).workers == 5


# ---------------------------------------------------------------------------
# The claim rule on its own: next_intake() holds back a request behind an earlier one (session B2, A.4b)
# ---------------------------------------------------------------------------

class TestClaimHoldsBackLaterRequests:
    def test_a_later_request_for_the_same_key_is_not_claimable_while_an_earlier_one_is_processing(self, store):
        store.insert_intake("MBP", "delete", "/a.md", request_id="req-h1")
        store.insert_intake("MBP", "delete", "/a.md", request_id="req-h2")

        assert store.next_intake()["id"] == "req-h1"
        # req-h2 has the same key and an earlier request is still processing: nothing is claimable.
        assert store.next_intake() is None
        assert store.intake_by_id("req-h2")["status"] == "received"

        store.update_intake("req-h1", status="completed")
        assert store.next_intake()["id"] == "req-h2"

    def test_the_earlier_of_two_same_key_requests_is_claimed_first_even_when_both_are_received(self, store):
        store.insert_intake("MBP", "delete", "/a.md", request_id="req-e1")
        store.insert_intake("MBP", "upsert", "/a.md", request_id="req-e2", text="later")

        assert store.next_intake()["id"] == "req-e1"

    def test_a_change_key_holds_back_a_later_request_for_its_new_key(self, store):
        # r1 moves A to B and is processing. r2 upserts B: held. r3 deletes A: also held (A is r1's key).
        store.insert_intake("MBP", "change_key", "/a.md", new_key="/b.md", request_id="req-n1")
        store.insert_intake("MBP", "delete", "/b.md", request_id="req-n2")
        store.insert_intake("MBP", "delete", "/a.md", request_id="req-n3")

        assert store.next_intake()["id"] == "req-n1"
        assert store.next_intake() is None

        store.update_intake("req-n1", status="completed")
        # Once the move is done, r2 (key B) is claimable. r3 (key A) is free too, since r1 no longer holds A.
        assert store.next_intake()["id"] == "req-n2"
        assert store.next_intake()["id"] == "req-n3"

    def test_a_request_for_a_key_held_by_a_change_key_source_is_held_by_its_new_key_too(self, store):
        # The other direction: an earlier upsert of B holds back a later change_key from A to B.
        store.insert_intake("MBP", "delete", "/b.md", request_id="req-x1")
        store.insert_intake("MBP", "change_key", "/a.md", new_key="/b.md", request_id="req-x2")

        assert store.next_intake()["id"] == "req-x1"
        assert store.next_intake() is None

    def test_keys_are_compared_case_sensitively(self, store):
        store.insert_intake("MBP", "delete", "/a/B.md", request_id="req-c1")
        store.insert_intake("MBP", "delete", "/a/b.md", request_id="req-c2")

        assert store.next_intake()["id"] == "req-c1"
        assert store.next_intake()["id"] == "req-c2"

    def test_source_ids_are_compared_case_insensitively(self, store):
        store.insert_intake("MBP", "delete", "/a.md", request_id="req-s1")
        store.insert_intake("mbp", "delete", "/a.md", request_id="req-s2")

        assert store.next_intake()["id"] == "req-s1"
        assert store.next_intake() is None

    def test_other_sources_do_not_hold_back_a_request(self, store):
        store.insert_intake("MBP", "delete", "/a.md", request_id="req-o1")
        store.insert_intake("nas", "delete", "/a.md", request_id="req-o2")

        assert store.next_intake()["id"] == "req-o1"
        assert store.next_intake()["id"] == "req-o2"

    def test_a_later_request_for_a_key_with_no_earlier_request_is_claimed(self, store):
        # The rule holds requests back only behind an earlier request of the same item.
        store.insert_intake("MBP", "delete", "/a.md", request_id="req-f1")
        store.insert_intake("MBP", "delete", "/b.md", request_id="req-f2")

        assert store.next_intake()["id"] == "req-f1"
        assert store.next_intake()["id"] == "req-f2"


# ---------------------------------------------------------------------------
# D88 Phases D-E: the conversion supervisor's lifecycle, the unprocessable outcome, the run summary and the
# crash-recovery counts.
# ---------------------------------------------------------------------------

class _FakeSupervisor:
    """Stands in for ConversionSupervisor: records its construction, start and stop. Starts no process."""

    created: list = []

    def __init__(self, workers: int, memory_fraction: float, timeout_s: float, **_kwargs) -> None:
        self.workers = workers
        self.memory_fraction = memory_fraction
        self.timeout_s = timeout_s
        self.budget_bytes = 8 * 1024 ** 3
        self.started = False
        self.stopped = False
        _FakeSupervisor.created.append(self)

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True


@pytest.fixture
def fake_supervisor(monkeypatch):
    """Replaces ConversionSupervisor in intake_worker. Returns the list of supervisors built during the test."""
    _FakeSupervisor.created = []
    monkeypatch.setattr(intake_worker, "ConversionSupervisor", _FakeSupervisor)
    return _FakeSupervisor.created


def _run_main(monkeypatch, store, qdrant, config=None, argv=None) -> int:
    """Run main() with the store and the mocked Qdrant, the lock free, and the store left open for the test."""
    monkeypatch.setattr(intake_worker, "load_config", lambda *args: config or _INTAKE_TEST_CONFIG)
    monkeypatch.setattr(intake_worker, "acquire_or_exit", lambda _path: None)
    monkeypatch.setattr(intake_worker, "open_store", lambda _config: store)
    monkeypatch.setattr(intake_worker, "get_client", lambda _url: answer_alias(qdrant))
    monkeypatch.setattr(store, "close", lambda: None)
    return intake_worker.main(argv or [])


def _stub_ingest_by_key(monkeypatch, seen: list | None = None) -> None:
    """
    A stand-in for ingest_content that decides the outcome by the item's key:
      ...unprocessable.md  raises UnprocessableError, as a conversion that cannot fit the budget does
      ...ignored.md        is refused by admission
      ...broken.md         raises an ordinary error
      anything else        completes
    seen, when given, collects each call's keyword arguments.
    """
    async def stub(**kwargs):
        if seen is not None:
            seen.append(kwargs)
        key = kwargs["key"]
        if key.endswith("unprocessable.md"):
            raise UnprocessableError(
                reason="budget on the whole document; no splitter for docx",
                key=key, file_type="docx", size_bytes=10, page_count=None,
                attempts=[ConversionAttempt(None, "budget", 900.0)],
            )
        if key.endswith("ignored.md"):
            return IngestResult("ignored", "too large", 0, None, "p1")
        if key.endswith("broken.md"):
            raise RuntimeError("parser exploded")
        return _fake_result()

    monkeypatch.setattr(intake_worker, "ingest_content", stub)


class TestUnprocessableOutcome:
    def test_unprocessable_is_logged_at_error_with_its_fields_and_recorded_as_failed(
        self, store, qdrant, monkeypatch, caplog,
    ):
        _stub_ingest_by_key(monkeypatch)
        key = "claude-session://big/unprocessable.md"
        request_id = store.insert_intake("claude-MBP", "upsert", key, text="a " * 30, request_id="req-unp")

        with caplog.at_level("ERROR", logger="ragnart.intake_worker"):
            counts = asyncio.run(intake_worker.drain_intake(store, RAG_CFG, qdrant, TEST_ALIAS))

        messages = [r.getMessage() for r in caplog.records if r.levelname == "ERROR"]
        assert len(messages) == 1
        line = messages[0]
        assert line.startswith("intake UNPROCESSABLE request=req-unp source=claude-MBP ")
        assert f"key={key}" in line
        assert "type=docx" in line and "size=10" in line and "pages=unknown" in line
        assert "reason=budget on the whole document; no splitter for docx" in line
        assert "attempts: range=whole budget peak=900MB" in line

        row = store.intake_by_id(request_id)
        assert row["status"] == "failed"
        assert row["error"] == "unprocessable: budget on the whole document; no splitter for docx"

        assert counts.unprocessable == 1
        assert counts.failed == 0
        assert counts.unprocessable_items == [("claude-MBP", key)]

    def test_a_mixed_run_counts_each_request_in_one_bucket(self, store, qdrant, monkeypatch):
        _stub_ingest_by_key(monkeypatch)
        keys = {
            "ok": "claude-session://mix/ok.md",
            "ignored": "claude-session://mix/ignored.md",
            "broken": "claude-session://mix/broken.md",
            "unprocessable": "claude-session://mix/unprocessable.md",
        }
        for key in keys.values():
            store.insert_intake("claude-MBP", "upsert", key, text="a " * 30)

        counts = asyncio.run(intake_worker.drain_intake(store, RAG_CFG, qdrant, TEST_ALIAS, workers=2))

        assert (counts.completed, counts.ignored, counts.failed, counts.unprocessable) == (1, 1, 1, 1)
        assert counts.processed == 4
        assert counts.unprocessable_items == [("claude-MBP", keys["unprocessable"])]

    def test_main_logs_the_run_summary_and_one_line_per_unprocessable_item(
        self, store, qdrant, monkeypatch, caplog, fake_supervisor,
    ):
        _stub_ingest_by_key(monkeypatch)
        key = "claude-session://run/unprocessable.md"
        store.insert_intake("claude-MBP", "upsert", "claude-session://run/ok.md", text="a " * 30)
        store.insert_intake("claude-MBP", "upsert", "claude-session://run/broken.md", text="a " * 30)
        store.insert_intake("claude-MBP", "upsert", key, text="a " * 30)

        with caplog.at_level("INFO", logger="ragnart.intake_worker"):
            assert _run_main(monkeypatch, store, qdrant) == 0

        messages = [r.getMessage() for r in caplog.records]
        assert "intake queue empty: 3 request(s) processed" in messages
        assert "intake run summary: completed=1 ignored=0 failed=1 unprocessable=1 requeued=0" in messages
        assert f"intake run summary: unprocessable claude-MBP {key}" in messages


class TestConversionLifecycle:
    def test_the_supervisor_is_started_and_stopped_around_a_run_and_each_worker_gets_its_slot(
        self, store, qdrant, monkeypatch, fake_supervisor,
    ):
        seen: list[dict] = []
        _stub_ingest_by_key(monkeypatch, seen)
        for index in range(3):
            store.insert_intake("claude-MBP", "upsert", f"claude-session://slots/{index}.md", text="a " * 30)
        config = {**_INTAKE_TEST_CONFIG, "rag": {**_INTAKE_TEST_CONFIG["rag"], "conversion": {"split_min_pages": 7}}}

        assert _run_main(monkeypatch, store, qdrant, config=config, argv=["--workers", "2"]) == 0

        (supervisor,) = fake_supervisor
        assert supervisor.workers == 2
        assert supervisor.memory_fraction == 0.8
        assert supervisor.timeout_s == 3600
        assert supervisor.started and supervisor.stopped
        contexts = [kwargs["conversion"] for kwargs in seen]
        assert len(contexts) == 3
        for context in contexts:
            assert context.supervisor is supervisor
            assert context.slot_index in (0, 1)
            assert context.split_min_pages == 7

    def test_the_supervisor_is_stopped_when_the_drain_raises(self, store, qdrant, monkeypatch, fake_supervisor):
        def failing_drain(*_args, **_kwargs):
            raise RuntimeError("store went away")

        monkeypatch.setattr(intake_worker, "drain_intake", failing_drain)
        with pytest.raises(RuntimeError, match="store went away"):
            _run_main(monkeypatch, store, qdrant)

        (supervisor,) = fake_supervisor
        assert supervisor.started and supervisor.stopped

    def test_a_held_lock_starts_no_supervisor(self, store, monkeypatch, fake_supervisor):
        def refuse_lock(lock_path: str) -> None:
            sys.exit(EXIT_LOCK_HELD)

        monkeypatch.setattr(intake_worker, "load_config", lambda *args: _INTAKE_TEST_CONFIG)
        monkeypatch.setattr(intake_worker, "acquire_or_exit", refuse_lock)

        with pytest.raises(SystemExit) as exc_info:
            intake_worker.main([])

        assert exc_info.value.code == EXIT_LOCK_HELD
        assert fake_supervisor == []

    def test_a_bad_conversion_setting_refuses_the_run_before_the_lock(self, monkeypatch, fake_supervisor):
        lock_taken = []
        monkeypatch.setattr(intake_worker, "load_config", lambda *args: {
            **_INTAKE_TEST_CONFIG, "rag": {**_INTAKE_TEST_CONFIG["rag"], "conversion": {"timeout_s": 0}},
        })
        monkeypatch.setattr(intake_worker, "acquire_or_exit", lambda _path: lock_taken.append(True))

        with pytest.raises(ValueError, match="rag.conversion.timeout_s"):
            intake_worker.main([])

        assert lock_taken == []
        assert fake_supervisor == []

    def test_crash_recovery_logs_the_reset_and_the_unprocessable_counts_separately(
        self, store, qdrant, monkeypatch, caplog, fake_supervisor,
    ):
        _stub_ingest_by_key(monkeypatch)
        once = store.insert_intake("claude-MBP", "upsert", "claude-session://crash/once.md", text="a " * 30)
        twice = store.insert_intake("claude-MBP", "upsert", "claude-session://crash/twice.md", text="a " * 30)
        store.update_intake(once, status="processing")
        store.update_intake(twice, status="processing")
        store._conn.execute("UPDATE intake SET interrupted_count = 1 WHERE id = ?", (twice,))
        store._conn.commit()

        with caplog.at_level("INFO", logger="ragnart.intake_worker"):
            assert _run_main(monkeypatch, store, qdrant) == 0

        messages = [r.getMessage() for r in caplog.records]
        assert any(m.startswith("intake: 1 request(s) left processing by an interrupted run") for m in messages)
        assert any(m.startswith("intake: 1 request(s) interrupted twice") for m in messages)
        assert store.intake_by_id(twice)["status"] == "failed"
        assert store.intake_by_id(twice)["error"] == "unprocessable: interrupted twice"
        assert store.intake_by_id(once)["status"] == "completed"


def test_apply_upsert_records_the_target_fields_and_changed_as_an_integer(monkeypatch):
    """D92: the registry's answer for a .url upsert is recorded on the intake row: changed as 1, 0 or None."""
    async def fake_ingest(**_kwargs):
        return IngestResult("completed", None, 3, "abc", CURRENT_PIPELINE_VERSION,
                            changed=False, target_modified_at="2026-12-10T08:00:00+00:00", target_version='"v-7"')

    monkeypatch.setattr(intake_worker, "ingest_content", fake_ingest)
    row = {"key": "/mnt/share/a.url", "owner": None, "tag": None, "project_id": None, "metadata": None,
           "modified_at": None, "spool_path": None, "text": "x", "file_type": None}
    source = {"id": "registry-a", "owner": "owner-a", "connector": "filesystem"}

    fields = asyncio.run(intake_worker._apply_upsert(row, source, {}, None, TEST_ALIAS))

    assert fields["changed"] == 0
    assert fields["target_modified_at"] == "2026-12-10T08:00:00+00:00"
    assert fields["target_version"] == '"v-7"'

    async def changed_none(**_kwargs):
        return IngestResult("ignored", "too large", 0, None, CURRENT_PIPELINE_VERSION)

    monkeypatch.setattr(intake_worker, "ingest_content", changed_none)
    fields = asyncio.run(intake_worker._apply_upsert(row, source, {}, None, TEST_ALIAS))
    assert fields["changed"] is None
