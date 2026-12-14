"""
Tests of ingest_content(parts=...) (D91): a multi-part upsert of a submitted connector runs the same per-part code as a
fetched .url item (ingest._parse_parts). The Qdrant client is a MagicMock and the embedder a stub, as in
tests/test_ingest_parts.py. The part files are written by the test, so no connector and no service is reached.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from conftest import TEST_ALIAS, TEST_RAG_MODEL
from ragnart import ingest
from ragnart.ingest import PartSpool, ingest_content
from ragnart.schema import FIELD_PART_URI, FIELD_SKIPPED_PARTS

KEY = "examplestore://drive-1/item-7"
SHORT_MD = b"# Short\n\nA short note.\n"

RAG_CFG = {
    "embedding_model": TEST_RAG_MODEL["embedding_model"], "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {"max_text_file_size_bytes": 5_000_000, "fffd_ratio_threshold": 0.005, "max_chunks_per_item": 5000},
}


@pytest.fixture(autouse=True)
def _no_live_services(monkeypatch):
    monkeypatch.setattr(ingest, "_is_sparse_ready", lambda _client, _name: False)
    monkeypatch.setattr(
        ingest, "embed_batch",
        AsyncMock(side_effect=lambda texts, **_kwargs: [[0.1, 0.2, 0.3, 0.4] for _ in texts]),
    )
    monkeypatch.setattr(ingest, "is_submitted_connector", lambda connector: connector == "examplestore-type")


def _write(folder: Path, name: str, data: bytes) -> str:
    path = folder / name
    path.write_bytes(data)
    return str(path)


def _run(*, parts=None, parts_dir=None, connector="examplestore-type", key=KEY, **extra):
    client = MagicMock()
    result = asyncio.run(ingest_content(
        source_id="registry-a", key=key, owner="owner-a", rag_cfg=RAG_CFG, qdrant_client=client,
        collection_name=TEST_ALIAS, connector=connector, parts=parts, parts_dir=parts_dir, **extra,
    ))
    return result, client


def _payloads(client: MagicMock) -> list[dict]:
    points = [point for call in client.upsert.call_args_list for point in call.kwargs["points"]]
    return [point.payload for point in points]


def test_a_part_outside_the_folder_is_skipped_and_the_others_are_chunked(tmp_path):
    folder = tmp_path / "parts"
    folder.mkdir()
    outside = _write(tmp_path, "outside.md", SHORT_MD)
    parts = [
        PartSpool(_write(folder, "part-0", SHORT_MD), "md", KEY + "/a", "A"),
        PartSpool(outside, "md", KEY + "/b", None),
    ]

    result, client = _run(parts=parts, parts_dir=str(folder))

    assert result.status == "completed"
    payloads = _payloads(client)
    assert {payload[FIELD_PART_URI] for payload in payloads} == {KEY + "/a"}
    assert json.loads(payloads[0][FIELD_SKIPPED_PARTS]) == [
        {"part_uri": KEY + "/b", "file_type": "md", "reason": "the part's path is outside the fetch folder"},
    ]
    # A submitted item's origin is its key (the request's origin_uri), as for any submitted item. Its type is 'url'.
    assert {payload["origin_uri"] for payload in payloads} == {KEY}
    assert {payload["file_type"] for payload in payloads} == {"url"}


def test_every_part_refused_fails_the_item_with_no_part_could_be_parsed(tmp_path):
    folder = tmp_path / "parts"
    folder.mkdir()
    parts = [PartSpool(_write(folder, "part-0", SHORT_MD), "tar.gz", KEY + "/a", None)]

    with pytest.raises(ValueError, match="no part could be parsed: unsupported item type: tar.gz"):
        _run(parts=parts, parts_dir=str(folder))


def test_parts_without_their_folder_are_refused(tmp_path):
    folder = tmp_path / "parts"
    folder.mkdir()
    parts = [PartSpool(_write(folder, "part-0", SHORT_MD), "md", KEY + "/a", None)]

    with pytest.raises(ValueError, match="needs parts_dir"):
        _run(parts=parts)


def test_parts_with_a_spool_path_or_text_are_refused(tmp_path):
    folder = tmp_path / "parts"
    folder.mkdir()
    parts = [PartSpool(_write(folder, "part-0", SHORT_MD), "md", KEY + "/a", None)]

    with pytest.raises(ValueError, match="takes parts alone"):
        _run(parts=parts, parts_dir=str(folder), text="hello")


def test_an_empty_parts_list_is_refused(tmp_path):
    with pytest.raises(ValueError, match="at least one part"):
        _run(parts=[], parts_dir=str(tmp_path))


def test_parts_of_a_filesystem_source_are_refused(tmp_path):
    folder = tmp_path / "parts"
    folder.mkdir()
    parts = [PartSpool(_write(folder, "part-0", SHORT_MD), "md", KEY + "/a", None)]

    with pytest.raises(ValueError, match="uploaded as bytes"):
        _run(parts=parts, parts_dir=str(folder), connector="filesystem", key="/mnt/share/a.md")


def test_a_multi_part_upload_reports_changed_true_with_no_target_fields(tmp_path):
    """A multi-part upload is never fetched, so it reports changed=True and no target time or version (D92)."""
    folder = tmp_path / "parts"
    folder.mkdir()
    parts = [PartSpool(_write(folder, "part-0", SHORT_MD), "md", KEY + "/a", "A")]
    result, _client = _run(parts=parts, parts_dir=str(folder))
    assert result.status == "completed"
    assert result.changed is True
    assert result.target_modified_at is None
    assert result.target_version is None
