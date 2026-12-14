"""
Tests for the .url item in ragnart/ingest.py (D89): a .url file is read, its target is fetched by the connector that claims
it, and each part the connector returns is parsed by its own type. The fetcher here is a fake file named in the
configuration, so no host is reached and no docling model runs (the targets are Markdown and text).

The Qdrant client is a MagicMock and the embedder an AsyncMock, as in tests/test_ingest_content_core.py.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from qdrant_client.models import FieldCondition, HasIdCondition

from conftest import TEST_ALIAS, TEST_RAG_MODEL

from ragnart import ingest, url_fetch
from ragnart.ingest import ParsedDocument, ingest_content
from ragnart.schema import (
    CURRENT_PIPELINE_VERSION,
    FIELD_CONTENT_HASH,
    FIELD_ORIGIN_AT,
    FIELD_ORIGIN_TITLE,
    FIELD_ORIGIN_URI,
    FIELD_PART_INDEX,
    FIELD_PART_TITLE,
    FIELD_PART_URI,
    FIELD_PIPELINE_VERSION,
    FIELD_SKIPPED_PARTS,
    FIELD_TARGET_HASH,
    FIELD_TARGET_MODIFIED_AT,
    FIELD_TARGET_VERSION,
)

RAG_CFG = {
    "embedding_model": "bge-m3", "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {"max_text_file_size_bytes": 5_000_000, "fffd_ratio_threshold": 0.005, "max_chunks_per_item": 5000},
}

# A fake fetcher, named by its file in the configuration. Its behaviour is chosen by the URL's path.
FAKE_FETCHER = '''
import os

from ragnart.url_fetch import FetchedItem, FetchTransientError, ItemAccessDenied, ItemGone, Part

BODY =b"# Plan\\n\\nThe shared plan text. " * 20
REVISED =b"# Plan\\n\\nThe revised plan text, edited upstream. " * 20

def _write(dest_dir, name, data):
    path = os.path.join(dest_dir, name)
    with open(path, "wb") as handle:
        handle.write(data)
    return path

def fetch(url, dest_dir):
    if url.endswith("/transient"):
        raise FetchTransientError("sign-in expired")
    if url.endswith("/gone"):
        raise ItemGone("https://files.example.test/gone answered HTTP 404; nothing was captured")
    if url.endswith("/denied"):
        raise ItemAccessDenied("https://files.example.test/denied answered HTTP 403; nothing was captured")
    if url.endswith("/link"):
        raise ValueError("unsupported link form: a share link without a file")
    if url.endswith("/broken"):
        raise RuntimeError("the source refused the request")
    if url.endswith("/empty"):
        return FetchedItem(uri=url, parts=[])
    if url.endswith("/multi"):
        return FetchedItem(uri=url, parts=[
            Part(path=_write(dest_dir, "one.md", BODY), file_type="md", part_uri="fake://one"),
            Part(path=_write(dest_dir, "two.md", BODY), file_type="md", part_uri="fake://two"),
        ])
    if url.endswith("/binary"):
        return FetchedItem(uri=url, parts=[
            Part(path=_write(dest_dir, "target.exe", b"\\x00\\x01"), file_type="exe", part_uri=url),
        ])
    if url.endswith("/nested"):
        data = b"[InternetShortcut]\\nURL=https://x.test/\\n"
        return FetchedItem(uri=url, parts=[Part(path=_write(dest_dir, "target.url", data), file_type="url", part_uri=url)])
    if url.endswith("/revised"):
        path = _write(dest_dir, "target.md", REVISED)
        return FetchedItem(uri="fake://plan", parts=[Part(path=path, file_type="md", part_uri="fake://plan", title="The plan")])
    if url.endswith("/blank"):
        path = _write(dest_dir, "target.md", b" \\n\\n")
        return FetchedItem(uri=url, parts=[Part(path=path, file_type="md", part_uri="fake://blank")])
    if url.endswith("/stamped"):
        path = _write(dest_dir, "target.md", BODY)
        return FetchedItem(uri="fake://plan", parts=[Part(path=path, file_type="md", part_uri="fake://plan", title="The plan")],
                           modified_at="2026-12-10T08:00:00+00:00", version='"v-7"')
    if url.endswith("/canonical"):
        path = _write(dest_dir, "target.md", BODY)
        return FetchedItem(uri="fake://item-7", parts=[Part(path=path, file_type="md", part_uri="fake://part-7")])
    path = _write(dest_dir, "target.md", BODY)
    return FetchedItem(uri="fake://plan", parts=[Part(path=path, file_type="md", part_uri="fake://plan", title="The plan")])
'''


@pytest.fixture
def fetcher_config(tmp_path, monkeypatch):
    """Point the url parser at a fake fetcher for *.example.test. Returns the path of the fetcher file."""
    fetcher = tmp_path / "fetchers" / "fake.py"
    fetcher.parent.mkdir()
    fetcher.write_text(FAKE_FETCHER)
    cfg = {"connectors": [{"type": "fake-store", "hosts": ["*.example.test"], "fetcher": f"{fetcher}:fetch"}]}
    monkeypatch.setattr("ragnart.config.resolve_config_path", lambda explicit=None: tmp_path / "ragnart.yaml")
    monkeypatch.setattr("ragnart.config.load_config", lambda path=None: cfg)
    return fetcher


def _shortcut(tmp_path: Path, url: str, name: str = "plan.url") -> str:
    path = tmp_path / name
    path.write_bytes(f"[InternetShortcut]\r\nURL={url}\r\n".encode("utf-8"))
    return str(path)


@pytest.fixture(autouse=True)
def _no_live_services(monkeypatch):
    monkeypatch.setattr(ingest, "_is_sparse_ready", lambda _client, _name: False)
    monkeypatch.setattr(
        ingest, "embed_batch",
        AsyncMock(side_effect=lambda texts, **_kwargs: [[0.1, 0.2, 0.3, 0.4] for _ in texts]),
    )


def _parse_shortcut(tmp_path: Path, url: str, name: str = "parse.url"):
    """Run the connector item parse on a .url file. Returns the ParsedDocument."""
    return asyncio.run(ingest._parse_connector_item(
        _shortcut(tmp_path, url, name=name), None, "item", rag_cfg=RAG_CFG,
    ))


def _ingest_url(tmp_path: Path, url: str, key: str = "/mnt/share/plan.url"):
    """Run ingest_content() on a .url spool file. Returns (result, mock Qdrant client)."""
    client = _qdrant_without_points()
    result = asyncio.run(ingest_content(
        source_id="registry-a", key=key, owner="owner-a", rag_cfg=RAG_CFG, qdrant_client=client,
        collection_name=TEST_ALIAS, spool_path=_shortcut(tmp_path, url, name="req-1"), file_type="url",
    ))
    return result, client


def _points(client: MagicMock) -> list:
    return [point for call in client.upsert.call_args_list for point in call.kwargs["points"]]


def _qdrant_without_points() -> MagicMock:
    """A Qdrant client mock that reports no stored points for any item, so every .url target reads as new (D92)."""
    client = MagicMock()
    client.scroll.return_value = ([], None)
    return client


# ---------------------------------------------------------------------------
# _parse_connector_item
# ---------------------------------------------------------------------------

def test_the_fetched_target_is_parsed_and_the_origin_is_set(tmp_path, fetcher_config):
    parsed = _parse_shortcut(tmp_path, "https://files.example.test/plan")
    assert "The shared plan text." in parsed.text
    assert parsed.pictures == []
    assert parsed.origin_uri == "fake://plan"
    assert parsed.origin_title == "The plan"
    datetime.fromisoformat(parsed.origin_at)  # a UTC ISO timestamp of the fetch
    assert [(part.part_uri, part.part_title, part.part_index, part.file_type) for part in parsed.parts] == [
        ("fake://plan", "The plan", 0, "md"),
    ]
    assert parsed.skipped_parts == []


def test_the_part_is_parsed_from_a_temporary_file_named_by_its_type(tmp_path, fetcher_config, monkeypatch):
    seen = {}
    real_parse = ingest._parse_document

    def spy(file_path, file_type, *args, **kwargs):
        seen["name"] = Path(file_path).name
        seen["exists"] = Path(file_path).exists()
        return real_parse(file_path, file_type, *args, **kwargs)

    monkeypatch.setattr(ingest, "_parse_document", spy)
    _parse_shortcut(tmp_path, "https://files.example.test/plan")
    assert seen == {"name": "document.md", "exists": True}


def test_a_fetcher_error_propagates_unchanged(tmp_path, fetcher_config):
    with pytest.raises(RuntimeError, match="refused the request"):
        _parse_shortcut(tmp_path, "https://files.example.test/broken")


def test_a_transient_fetcher_error_propagates_as_transient(tmp_path, fetcher_config):
    with pytest.raises(url_fetch.FetchTransientError, match="sign-in expired"):
        _parse_shortcut(tmp_path, "https://files.example.test/transient")


def test_a_single_part_of_an_unsupported_type_fails_the_item(tmp_path, fetcher_config):
    with pytest.raises(ValueError, match="no part could be parsed: unsupported item type: exe"):
        _parse_shortcut(tmp_path, "https://files.example.test/binary")


def test_a_fetched_shortcut_is_refused_so_no_chain_is_followed(tmp_path, fetcher_config):
    with pytest.raises(ValueError, match="no part could be parsed: unsupported item type: url"):
        _parse_shortcut(tmp_path, "https://files.example.test/nested")


def test_a_host_without_a_configured_fetcher_gets_the_http_fetcher(tmp_path, fetcher_config, monkeypatch):
    calls = []

    def public(url, dest_dir):
        calls.append(url)
        path = Path(dest_dir) / "target.md"
        path.write_bytes(b"# Public\n")
        return url_fetch.FetchedItem(uri=url, parts=[url_fetch.Part(path=str(path), file_type="md", part_uri=url)])

    monkeypatch.setattr(url_fetch, "http_fetcher", public)
    parsed = _parse_shortcut(tmp_path, "https://public.example/page")
    assert calls == ["https://public.example/page"]
    assert parsed.origin_uri == "https://public.example/page"
    assert parsed.origin_title is None
    assert parsed.parts[0].part_title is None


def test_the_origin_is_the_items_canonical_uri_not_its_part_uri(tmp_path, fetcher_config):
    """The origin of a .url item is the item's URI as the connector names it; a part's own URI does not replace it."""
    parsed = _parse_shortcut(tmp_path, "https://files.example.test/canonical")
    assert parsed.origin_uri == "fake://item-7"
    assert [part.part_uri for part in parsed.parts] == ["fake://part-7"]


def test_a_fetcher_that_returns_a_bare_list_is_refused(tmp_path, monkeypatch):
    """The connector contract is a FetchedItem; a list is refused by name, never parsed as an item."""
    path = tmp_path / "listing.py"
    path.write_text("def fetch(url, dest_dir):\n    return []\n")
    cfg = {"connectors": [{"type": "fake-store", "hosts": ["*.example.test"], "fetcher": f"{path}:fetch"}]}
    monkeypatch.setattr("ragnart.config.resolve_config_path", lambda explicit=None: tmp_path / "ragnart.yaml")
    monkeypatch.setattr("ragnart.config.load_config", lambda path=None: cfg)
    with pytest.raises(ValueError, match="did not return a FetchedItem"):
        _parse_shortcut(tmp_path, "https://files.example.test/plan")


def test_a_target_that_gives_no_part_is_a_permanent_error(tmp_path, fetcher_config):
    with pytest.raises(ValueError, match="no part was fetched"):
        _parse_shortcut(tmp_path, "https://files.example.test/empty")


def test_a_shortcut_naming_no_http_target_is_refused(tmp_path, fetcher_config):
    with pytest.raises(ingest._IgnoredItem, match="not an http or https URL") as excinfo:
        _parse_shortcut(tmp_path, "ftp://files.example.test/plan")
    assert "not an http or https URL with a host" in excinfo.value.reason


def test_a_gone_target_is_ignored_with_the_fetchers_reason(tmp_path, fetcher_config):
    with pytest.raises(ingest._IgnoredItem) as excinfo:
        _parse_shortcut(tmp_path, "https://files.example.test/gone")
    assert excinfo.value.reason == (
        "https://files.example.test/gone answered HTTP 404; nothing was captured"
    )


def test_a_denied_target_is_ignored_with_access_denied_and_the_message(tmp_path, fetcher_config):
    with pytest.raises(ingest._IgnoredItem) as excinfo:
        _parse_shortcut(tmp_path, "https://files.example.test/denied")
    assert excinfo.value.reason == (
        "access denied: https://files.example.test/denied answered HTTP 403; nothing was captured"
    )


def test_a_fetcher_value_error_is_ignored_with_its_message(tmp_path, fetcher_config):
    with pytest.raises(ingest._IgnoredItem) as excinfo:
        _parse_shortcut(tmp_path, "https://files.example.test/link")
    assert excinfo.value.reason == "unsupported link form: a share link without a file"


def test_an_unreadable_shortcut_is_ignored_with_its_reason(tmp_path, fetcher_config):
    path = tmp_path / "bare.url"
    path.write_bytes(b"[InternetShortcut]\r\nIconIndex=0\r\n")
    with pytest.raises(ingest._IgnoredItem, match="has no \\[InternetShortcut\\] URL entry"):
        asyncio.run(ingest._parse_connector_item(str(path), None, "item", rag_cfg=RAG_CFG))


def test_a_url_is_never_read_as_a_file(tmp_path, fetcher_config):
    path = _shortcut(tmp_path, "https://files.example.test/plan")
    with pytest.raises(ValueError, match="fetched by its connector"):
        ingest._parse_to_text(path, "url")
    with pytest.raises(ValueError, match="fetched by its connector"):
        ingest._parse_document(path, "url")


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def test_a_url_item_is_not_text_like_and_is_not_supervised():
    assert not ingest._is_text_like_type("url")
    assert not ingest.is_text_like_path("/mnt/share/plan.url")
    # The fetch runs in the parent; each part is parsed by its own type, and that type decides the supervision.
    assert not ingest._is_supervised_type("url")
    assert ingest._is_supervised_type("pdf")


def test_xlsx_is_a_docling_type():
    assert "xlsx" in ingest._DOCLING_TYPES
    assert not ingest._is_text_like_type("xlsx")
    assert ingest._is_supervised_type("xlsx")


# ---------------------------------------------------------------------------
# ingest_content: the origin and part fields reach the payload
# ---------------------------------------------------------------------------

def test_a_url_item_payload_carries_the_origin_and_part_fields(tmp_path, fetcher_config):
    result, client = _ingest_url(tmp_path, "https://files.example.test/plan")

    assert result.status == "completed"
    payloads = [point.payload for point in _points(client)]
    assert payloads and all(p[FIELD_ORIGIN_URI] == "fake://plan" for p in payloads)
    assert all(p[FIELD_ORIGIN_TITLE] == "The plan" for p in payloads)
    assert all(p[FIELD_ORIGIN_AT] for p in payloads)
    assert all(p[FIELD_PART_URI] == "fake://plan" for p in payloads)
    assert all(p[FIELD_PART_TITLE] == "The plan" for p in payloads)
    assert all(p[FIELD_PART_INDEX] == 0 for p in payloads)
    assert all(FIELD_SKIPPED_PARTS not in p for p in payloads)
    # The item stays keyed by the .url file.
    assert all(p["source_path"] == "/mnt/share/plan.url" for p in payloads)


def test_a_transient_fetch_failure_fails_the_item_and_writes_nothing(tmp_path, fetcher_config):
    client = _qdrant_without_points()
    with pytest.raises(url_fetch.FetchTransientError):
        asyncio.run(ingest_content(
            source_id="registry-a", key="/mnt/share/plan.url", owner="owner-a", rag_cfg=RAG_CFG,
            qdrant_client=client, collection_name=TEST_ALIAS,
            spool_path=_shortcut(tmp_path, "https://files.example.test/transient", name="req-2"), file_type="url",
        ))
    client.upsert.assert_not_called()
    client.delete.assert_not_called()


def test_parsed_document_origin_defaults_to_none():
    parsed = ParsedDocument("text", [])
    assert (parsed.origin_uri, parsed.origin_title, parsed.origin_at) == (None, None, None)
    assert (parsed.parts, parsed.skipped_parts) == (None, None)


# ---------------------------------------------------------------------------
# The target check (D92): an unchanged .url target is not re-chunked, re-embedded or rewritten.
# ---------------------------------------------------------------------------

class FakeQdrant:
    """
    An in-memory stand-in for the Qdrant calls ingest_content makes on one collection. Filters are read the way
    item_filter and _delete_item_points build them: must conditions match a payload value, must_not HasId excludes ids.
    """

    def __init__(self):
        self.points: dict[str, SimpleNamespace] = {}
        self.upsert_calls = 0

    def upsert(self, collection_name, points, **_kwargs):
        self.upsert_calls += 1
        for point in points:
            self.points[point.id] = SimpleNamespace(id=point.id, payload=dict(point.payload))

    def _matching(self, flt):
        return [point for point in self.points.values() if _fake_matches(point, flt)]

    def scroll(self, collection_name, scroll_filter, limit=10, **_kwargs):
        return self._matching(scroll_filter)[:limit], None

    def count(self, collection_name, count_filter, **_kwargs):
        return SimpleNamespace(count=len(self._matching(count_filter)))

    def set_payload(self, collection_name, payload, points, **_kwargs):
        for point in self._matching(points):
            point.payload.update(payload)

    def delete(self, collection_name, points_selector, **_kwargs):
        for point in self._matching(points_selector.filter):
            del self.points[point.id]

    def snapshot(self) -> dict:
        """Every point's id and payload, for a byte-level comparison before and after an upsert."""
        return {point_id: dict(point.payload) for point_id, point in self.points.items()}


def _fake_matches(point, flt) -> bool:
    for condition in flt.must or []:
        if not isinstance(condition, FieldCondition):
            return False
        if point.payload.get(condition.key) != condition.match.value:
            return False
    for condition in flt.must_not or []:
        if isinstance(condition, HasIdCondition) and point.id in condition.has_id:
            return False
    return True


def _ingest_bytes(store: FakeQdrant, spool_file: Path, *, key: str = "/mnt/share/plan.url"):
    return asyncio.run(ingest_content(
        source_id="registry-a", key=key, owner="owner-a", rag_cfg=RAG_CFG, qdrant_client=store,
        collection_name=TEST_ALIAS, spool_path=str(spool_file), file_type="url",
    ))


def _pointer(tmp_path: Path, url: str, name: str = "req.url", extra: bytes = b"") -> Path:
    path = tmp_path / name
    path.write_bytes(f"[InternetShortcut]\r\nURL={url}\r\n".encode("utf-8") + extra)
    return path


def _stored(store: FakeQdrant) -> list[dict]:
    return [dict(point.payload) for point in store.points.values()]


def test_an_unchanged_target_is_completed_unchanged_and_writes_nothing(tmp_path, fetcher_config):
    store = FakeQdrant()
    first = _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/plan"))
    before = store.snapshot()
    embeds_before = ingest.embed_batch.await_count
    upserts_before = store.upsert_calls

    second = _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/plan", name="req.url"))

    assert second.status == "completed"
    assert second.changed is False
    assert second.chunk_count == first.chunk_count > 0
    assert second.content_hash == first.content_hash
    assert second.pipeline_version == CURRENT_PIPELINE_VERSION
    assert ingest.embed_batch.await_count == embeds_before
    assert store.upsert_calls == upserts_before
    assert store.snapshot() == before


def test_a_changed_target_is_reindexed_and_its_points_carry_the_target_fields(tmp_path, fetcher_config):
    store = FakeQdrant()
    _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/plan"))
    old_ids = set(store.points)
    old_target_hash = _stored(store)[0][FIELD_TARGET_HASH]
    embeds_before = ingest.embed_batch.await_count

    second = _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/revised"))

    assert second.status == "completed"
    assert second.changed is True
    assert ingest.embed_batch.await_count == embeds_before + 1
    assert set(store.points).isdisjoint(old_ids)
    assert len(store.points) == second.chunk_count
    for payload in _stored(store):
        assert payload[FIELD_ORIGIN_URI] == "fake://plan"
        assert payload[FIELD_TARGET_HASH] is not None
        assert payload[FIELD_TARGET_HASH] not in (None, old_target_hash)
        assert FIELD_TARGET_MODIFIED_AT in payload
        assert FIELD_TARGET_VERSION in payload
    assert second.target_modified_at is None and second.target_version is None


def test_the_result_and_points_carry_the_fresh_target_time_and_version(tmp_path, fetcher_config):
    store = FakeQdrant()
    first = _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/stamped"))
    assert first.changed is True
    assert first.target_modified_at == "2026-12-10T08:00:00+00:00"
    assert first.target_version == '"v-7"'
    for payload in _stored(store):
        assert payload[FIELD_TARGET_MODIFIED_AT] == "2026-12-10T08:00:00+00:00"
        assert payload[FIELD_TARGET_VERSION] == '"v-7"'

    second = _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/stamped", name="again.url"))
    assert second.changed is False
    assert second.target_modified_at == "2026-12-10T08:00:00+00:00"
    assert second.target_version == '"v-7"'


def test_a_pointer_only_change_updates_the_content_hash_and_nothing_else(tmp_path, fetcher_config):
    store = FakeQdrant()
    _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/plan"))
    before = store.snapshot()
    old_hash = _stored(store)[0][FIELD_CONTENT_HASH]
    embeds_before = ingest.embed_batch.await_count

    # Same target, same URL, different pointer bytes (a trailing comment line in the shortcut).
    edited = _pointer(tmp_path, "https://files.example.test/plan", name="edited.url", extra=b"; edited note\r\n")
    second = _ingest_bytes(store, edited)

    assert second.changed is False
    assert second.content_hash != old_hash
    assert ingest.embed_batch.await_count == embeds_before
    after = store.snapshot()
    assert set(after) == set(before)
    for point_id, payload in after.items():
        expected = dict(before[point_id])
        expected[FIELD_CONTENT_HASH] = second.content_hash
        assert payload == expected


@pytest.mark.parametrize("mismatch", ["origin", "pipeline", "no-target-hash"])
def test_stored_state_that_does_not_match_reads_as_changed(tmp_path, fetcher_config, mismatch):
    store = FakeQdrant()
    _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/plan"))
    for point in store.points.values():
        if mismatch == "origin":
            point.payload[FIELD_ORIGIN_URI] = "fake://some-other-item"
        elif mismatch == "pipeline":
            point.payload[FIELD_PIPELINE_VERSION] = "older-pipeline"
        else:
            point.payload.pop(FIELD_TARGET_HASH)
    embeds_before = ingest.embed_batch.await_count

    result = _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/plan", name="again.url"))

    assert result.status == "completed"
    assert result.changed is True
    assert ingest.embed_batch.await_count == embeds_before + 1


def test_a_plain_upload_reports_no_change_state(tmp_path):
    """Only a .url item and a multi-part upload carry changed; an ordinary upload reports None (D92)."""
    spool = tmp_path / "note.md"
    spool.write_bytes(b"# Note\n\nSome text.\n")
    result = asyncio.run(ingest_content(
        source_id="registry-a", key="/mnt/share/note.md", owner="owner-a", rag_cfg=RAG_CFG,
        qdrant_client=FakeQdrant(), collection_name=TEST_ALIAS, spool_path=str(spool), file_type="md",
    ))
    assert result.status == "completed"
    assert result.changed is None
    assert result.target_modified_at is None and result.target_version is None


def test_a_changed_target_that_ends_empty_reports_changed_and_its_old_points_are_gone(tmp_path, fetcher_config):
    """A reindexed .url with no text ends with no points, but its old points were deleted, so it still reports changed=True (D92)."""
    store = FakeQdrant()
    _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/plan"))
    assert store.points

    result = _ingest_bytes(store, _pointer(tmp_path, "https://files.example.test/blank", name="blank.url"))

    assert result.status == "completed"
    assert result.chunk_count == 0
    assert result.changed is True
    assert store.points == {}
