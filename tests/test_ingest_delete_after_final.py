"""
Tests for delete-after-final in ingest.ingest_content() (D88 Phase C), and for the conversion wiring.

An item's old points are deleted only on a final outcome: after the new points are upserted (completed, with chunks),
on an ignored result, on an unprocessable item, or when the item has no chunks. Any other exception deletes nothing.
The conversion context routes every docling type through ragnart.conversion.convert_item; text-like types stay in
process.

No live services are used: the Qdrant client is a MagicMock, the embedder is an AsyncMock, sparse vectors are off, and
convert_item is a stub (the real conversion child needs docling and is tested in tests/test_conversion_*.py).
"""

import asyncio
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from conftest import TEST_ALIAS, TEST_RAG_MODEL

from ragnart import conversion, ingest
from ragnart.conversion import ConversionContext, ConversionError, UnprocessableError
from ragnart.ingest import IngestResult, ParsedDocument, ingest_content
from ragnart.schema import CURRENT_PIPELINE_VERSION, FIELD_SOURCE_ID, FIELD_SOURCE_PATH

from qdrant_client.models import HasIdCondition

RAG_CFG = {
    "embedding_model": "bge-m3", "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {
        "max_text_file_size_bytes": 5_000_000,
        "fffd_ratio_threshold": 0.005,
        "max_chunks_per_item": 5000,
    },
}
SOURCE = "MBP"
KEY = "/Users/owner-a/src-a/doc.pdf"


@pytest.fixture
def embed(monkeypatch):
    """Sparse readiness off; the embedder returns one small vector per child text. Returns the embedder mock."""
    monkeypatch.setattr(ingest, "_is_sparse_ready", lambda _client, _name: False)
    mock = AsyncMock(side_effect=lambda texts, **_kwargs: [[0.1, 0.2, 0.3, 0.4] for _ in texts])
    monkeypatch.setattr(ingest, "embed_batch", mock)
    return mock


@pytest.fixture
def context():
    """A ConversionContext with a dummy supervisor: convert_item is always stubbed where it is used."""
    return ConversionContext(supervisor=MagicMock(), slot_index=0, split_min_pages=10)


def _spool(tmp_path: Path, data: bytes) -> str:
    spool_dir = tmp_path / "spool"
    spool_dir.mkdir(exist_ok=True)
    path = spool_dir / f"req-{uuid.uuid4().hex}"
    path.write_bytes(data)
    return str(path)


def _ingest(client, **kwargs) -> IngestResult:
    return asyncio.run(
        ingest_content(
            qdrant_client=client,
            collection_name=TEST_ALIAS,
            rag_cfg=RAG_CFG,
            source_id=kwargs.pop("source_id", SOURCE),
            key=kwargs.pop("key", KEY),
            owner="owner-a",
            **kwargs,
        )
    )


def _points(client: MagicMock) -> list:
    return [point for call in client.upsert.call_args_list for point in call.kwargs["points"]]


def _names(client: MagicMock) -> list[str]:
    return [name for name, _args, _kwargs in client.mock_calls]


def _ids_kept_by_last_delete(client: MagicMock) -> list[str] | None:
    """The has_id list of the must_not condition of the delete filter, or None when the delete has no must_not."""
    flt = client.delete.call_args.kwargs["points_selector"].filter
    if not flt.must_not:
        return None
    (condition,) = flt.must_not
    assert isinstance(condition, HasIdCondition)
    return list(condition.has_id)


def _must_values(client: MagicMock) -> dict:
    flt = client.delete.call_args.kwargs["points_selector"].filter
    return {condition.key: condition.match.value for condition in flt.must}


def _stub_convert(monkeypatch, *, returns=None, raises=None) -> list[dict]:
    """Replace conversion.convert_item. Returns the list of its recorded calls (keyword arguments, plus the slot)."""
    calls: list[dict] = []

    def fake(supervisor, slot_index, **kwargs):
        calls.append({"supervisor": supervisor, "slot_index": slot_index, **kwargs})
        if raises is not None:
            raise raises
        return returns

    monkeypatch.setattr(conversion, "convert_item", fake)
    return calls


# ---------------------------------------------------------------------------
# Outcomes: the delete comes last, and only on a final outcome
# ---------------------------------------------------------------------------

class TestDeleteAfterFinal:
    def test_success_upserts_then_deletes_everything_but_the_new_ids(self, embed):
        client = MagicMock()
        result = _ingest(client, connector="claude_code", key="claude-session://abc", text="some planning text " * 60)

        assert result.status == "completed"
        new_ids = [point.id for point in _points(client)]
        assert new_ids, "the item must have chunks for this test"
        # Upserts first, then exactly one delete: the item's other points, the new ids excluded.
        names = _names(client)
        assert names.index("upsert") < names.index("delete")
        assert names.count("delete") == 1
        assert sorted(_ids_kept_by_last_delete(client)) == sorted(new_ids)
        assert _must_values(client) == {FIELD_SOURCE_ID: SOURCE, FIELD_SOURCE_PATH: "claude-session://abc"}
        assert client.delete.call_args.kwargs["wait"] is True

    def test_success_with_several_batches_keeps_every_new_id(self, embed, monkeypatch):
        monkeypatch.setattr(ingest, "_UPSERT_BATCH_SIZE", 2)
        client = MagicMock()
        _ingest(client, connector="claude_code", key="claude-session://many", text="word " * 900)

        assert client.upsert.call_count > 1
        assert sorted(_ids_kept_by_last_delete(client)) == sorted(point.id for point in _points(client))
        assert client.delete.call_count == 1

    def test_ignored_deletes_once_and_upserts_nothing(self, tmp_path, embed):
        client = MagicMock()
        spool = _spool(tmp_path, b"looks like text\x00but is not")

        result = _ingest(client, spool_path=spool, file_type="txt", key="/Users/owner-a/src-a/bin.txt")

        assert result.status == "ignored"
        client.upsert.assert_not_called()
        client.delete.assert_called_once()
        assert _ids_kept_by_last_delete(client) is None
        assert _must_values(client) == {FIELD_SOURCE_ID: SOURCE, FIELD_SOURCE_PATH: "/Users/owner-a/src-a/bin.txt"}

    def test_completed_with_no_chunks_deletes_without_keep_ids(self, tmp_path, embed):
        client = MagicMock()
        spool = _spool(tmp_path, b"")

        result = _ingest(client, spool_path=spool, file_type="md", key="/Users/owner-a/src-a/empty.md")

        assert result == IngestResult("completed", None, 0, None, CURRENT_PIPELINE_VERSION)
        client.upsert.assert_not_called()
        client.delete.assert_called_once()
        assert _ids_kept_by_last_delete(client) is None


# ---------------------------------------------------------------------------
# Unprocessable and failures
# ---------------------------------------------------------------------------

class TestFailures:
    def test_unprocessable_deletes_once_then_propagates_unchanged(self, tmp_path, embed, context, monkeypatch):
        error = UnprocessableError(
            reason="out-of-memory on the whole document; too few pages to split",
            key=KEY, file_type="pdf", size_bytes=10, page_count=5, attempts=[],
        )
        _stub_convert(monkeypatch, raises=error)
        client = MagicMock()
        spool = _spool(tmp_path, b"%PDF-1.4 stub")

        with pytest.raises(UnprocessableError) as caught:
            _ingest(client, spool_path=spool, file_type="pdf", conversion=context)

        assert caught.value is error
        assert str(caught.value).startswith("unprocessable: ")
        client.upsert.assert_not_called()
        client.delete.assert_called_once()
        assert _ids_kept_by_last_delete(client) is None
        embed.assert_not_called()

    def test_conversion_error_propagates_with_child_message_and_deletes_nothing(self, tmp_path, embed, context, monkeypatch):
        _stub_convert(monkeypatch, raises=ConversionError("RuntimeError", "docling failed: broken pdf"))
        client = MagicMock()
        spool = _spool(tmp_path, b"%PDF-1.4 stub")

        with pytest.raises(ConversionError) as caught:
            _ingest(client, spool_path=spool, file_type="pdf", conversion=context)

        assert str(caught.value) == "docling failed: broken pdf"
        client.delete.assert_not_called()
        client.upsert.assert_not_called()

    def test_in_process_runtime_error_deletes_nothing(self, tmp_path, embed, monkeypatch):
        def broken(*_args, **_kwargs):
            raise RuntimeError("docling failed: broken pdf")

        monkeypatch.setattr(ingest, "_parse_document", broken)
        client = MagicMock()
        spool = _spool(tmp_path, b"%PDF-1.4 stub")

        with pytest.raises(RuntimeError, match="docling failed: broken pdf"):
            _ingest(client, spool_path=spool, file_type="pdf")

        client.delete.assert_not_called()
        client.upsert.assert_not_called()

    def test_embedding_failure_deletes_nothing(self, tmp_path, monkeypatch):
        monkeypatch.setattr(ingest, "_is_sparse_ready", lambda _client, _name: False)
        monkeypatch.setattr(ingest, "embed_batch", AsyncMock(side_effect=RuntimeError("ollama unreachable")))
        client = MagicMock()

        with pytest.raises(RuntimeError, match="ollama unreachable"):
            _ingest(client, connector="claude_code", key="claude-session://e", text="some text " * 40)

        client.delete.assert_not_called()
        client.upsert.assert_not_called()

    def test_qdrant_upsert_failure_deletes_nothing(self, embed):
        client = MagicMock()
        client.upsert.side_effect = RuntimeError("qdrant down")

        with pytest.raises(RuntimeError, match="qdrant down"):
            _ingest(client, connector="claude_code", key="claude-session://q", text="some text " * 40)

        client.delete.assert_not_called()


# ---------------------------------------------------------------------------
# The delete helper
# ---------------------------------------------------------------------------

class TestDeleteItemPointsHelper:
    def test_five_thousand_keep_ids_build_one_filter(self):
        client = MagicMock()
        keep = [str(uuid.uuid4()) for _ in range(5000)]

        ingest._delete_item_points(client, TEST_ALIAS, SOURCE, KEY, keep_ids=keep)

        client.delete.assert_called_once()
        assert sorted(_ids_kept_by_last_delete(client)) == sorted(keep)
        assert _must_values(client) == {FIELD_SOURCE_ID: SOURCE, FIELD_SOURCE_PATH: KEY}

    def test_no_keep_ids_is_a_plain_delete(self):
        client = MagicMock()

        ingest._delete_item_points(client, TEST_ALIAS, SOURCE, KEY)

        assert _ids_kept_by_last_delete(client) is None
        assert _must_values(client) == {FIELD_SOURCE_ID: SOURCE, FIELD_SOURCE_PATH: KEY}

    def test_empty_keep_ids_is_a_plain_delete(self):
        client = MagicMock()

        ingest._delete_item_points(client, TEST_ALIAS, SOURCE, KEY, keep_ids=[])

        assert _ids_kept_by_last_delete(client) is None


# ---------------------------------------------------------------------------
# The conversion wiring
# ---------------------------------------------------------------------------

class TestConversionWiring:
    @pytest.mark.parametrize("file_type", ["pdf", "docx", "pptx", "png", "jpg", "html"])
    def test_docling_type_goes_through_convert_item(self, tmp_path, embed, context, monkeypatch, file_type):
        calls = _stub_convert(monkeypatch, returns=ParsedDocument("converted text " * 30, []))
        client = MagicMock()
        data = b"stub bytes for " + file_type.encode()
        spool = _spool(tmp_path, data)

        result = _ingest(client, spool_path=spool, file_type=file_type, conversion=context)

        assert result.status == "completed"
        assert len(calls) == 1
        call = calls[0]
        assert call["supervisor"] is context.supervisor
        assert call["slot_index"] == 0
        assert call["file_type"] == file_type
        assert call["key"] == KEY
        assert call["where"] == KEY
        assert call["size_bytes"] == len(data)
        assert call["split_min_pages"] == 10
        assert call["image_description_url"] is None
        assert call["file_path"].endswith(f"document.{file_type}")
        assert _points(client), "the converted text must be chunked and upserted"

    @pytest.mark.parametrize("file_type", ["md", "txt", "csv"])
    def test_text_type_stays_in_process(self, tmp_path, embed, context, monkeypatch, file_type):
        calls = _stub_convert(monkeypatch, returns=ParsedDocument("should not be used", []))
        client = MagicMock()
        spool = _spool(tmp_path, b"plain text in a file " * 40)

        result = _ingest(client, spool_path=spool, file_type=file_type, conversion=context)

        assert result.status == "completed"
        assert calls == []
        assert _points(client)

    def test_no_context_parses_docling_types_in_process(self, tmp_path, embed, monkeypatch):
        calls = _stub_convert(monkeypatch, returns=ParsedDocument("should not be used", []))
        in_process = MagicMock(return_value=ParsedDocument("in process text " * 30, []))
        monkeypatch.setattr(ingest, "_parse_document", in_process)
        client = MagicMock()
        spool = _spool(tmp_path, b"%PDF stub")

        _ingest(client, spool_path=spool, file_type="pdf")

        assert calls == []
        in_process.assert_called_once()
