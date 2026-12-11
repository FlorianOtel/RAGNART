"""
Tests for the url parser in ragnart/ingest.py (D89): a .url file is read, its target is fetched by the configured
fetcher, and the fetched bytes are parsed by the target's own type. The fetcher here is a fake file named in the
configuration, so no host is reached and no docling model runs (the targets are Markdown and text).

The Qdrant client is a MagicMock and the embedder an AsyncMock, as in tests/test_ingest_content_core.py.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from conftest import TEST_ALIAS, TEST_RAG_MODEL

from ragnart import ingest, url_fetch
from ragnart.ingest import ParsedDocument, ingest_content
from ragnart.schema import FIELD_ORIGIN_AT, FIELD_ORIGIN_TITLE, FIELD_ORIGIN_URI

RAG_CFG = {
    "embedding_model": "bge-m3", "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {"max_text_file_size_bytes": 5_000_000, "fffd_ratio_threshold": 0.005, "max_chunks_per_item": 5000},
}

# A fake fetcher, named by its file in the configuration. Its behaviour is chosen by the URL's path.
FAKE_FETCHER = '''
import os

from ragnart.url_fetch import FetchTransientError, Part

BODY = b"# Plan\\n\\nThe shared plan text. " * 20

def _write(dest_dir, name, data):
    path = os.path.join(dest_dir, name)
    with open(path, "wb") as handle:
        handle.write(data)
    return path

def fetch(url, dest_dir):
    if url.endswith("/transient"):
        raise FetchTransientError("sign-in expired")
    if url.endswith("/broken"):
        raise RuntimeError("the source refused the request")
    if url.endswith("/empty"):
        return []
    if url.endswith("/multi"):
        return [
            Part(path=_write(dest_dir, "one.md", BODY), file_type="md", part_uri="fake://one"),
            Part(path=_write(dest_dir, "two.md", BODY), file_type="md", part_uri="fake://two"),
        ]
    if url.endswith("/binary"):
        return [Part(path=_write(dest_dir, "target.exe", b"\\x00\\x01"), file_type="exe", part_uri=url)]
    if url.endswith("/nested"):
        data = b"[InternetShortcut]\\nURL=https://x.test/\\n"
        return [Part(path=_write(dest_dir, "target.url", data), file_type="url", part_uri=url)]
    path = _write(dest_dir, "target.md", BODY)
    return [Part(path=path, file_type="md", part_uri="fake://plan", title="The plan")]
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


def _ingest_url(tmp_path: Path, url: str, key: str = "/mnt/share/plan.url"):
    """Run ingest_content() on a .url spool file. Returns (result, mock Qdrant client)."""
    client = MagicMock()
    result = asyncio.run(ingest_content(
        source_id="registry-a", key=key, owner="owner-a", rag_cfg=RAG_CFG, qdrant_client=client,
        collection_name=TEST_ALIAS, spool_path=_shortcut(tmp_path, url, name="req-1"), file_type="url",
    ))
    return result, client


def _points(client: MagicMock) -> list:
    return [point for call in client.upsert.call_args_list for point in call.kwargs["points"]]


# ---------------------------------------------------------------------------
# _parse_document / _parse_url
# ---------------------------------------------------------------------------

def test_the_fetched_target_is_parsed_and_the_origin_is_set(tmp_path, fetcher_config):
    parsed = ingest._parse_document(_shortcut(tmp_path, "https://files.example.test/plan"), "url")
    assert "The shared plan text." in parsed.text
    assert parsed.pictures == []
    assert parsed.origin_uri == "fake://plan"
    assert parsed.origin_title == "The plan"
    datetime.fromisoformat(parsed.origin_at)  # a UTC ISO timestamp of the fetch


def test_the_parse_reads_a_temporary_file_named_by_the_target_type(tmp_path, fetcher_config, monkeypatch):
    seen = {}
    real_parse = ingest._parse_document

    def spy(file_path, file_type, *args, **kwargs):
        seen["name"] = Path(file_path).name
        seen["exists"] = Path(file_path).exists()
        return real_parse(file_path, file_type, *args, **kwargs)

    monkeypatch.setattr(ingest, "_parse_document", spy)
    ingest._parse_url(_shortcut(tmp_path, "https://files.example.test/plan"), None, "item")
    assert seen == {"name": "target.md", "exists": True}


def test_a_fetcher_error_propagates_unchanged(tmp_path, fetcher_config):
    with pytest.raises(RuntimeError, match="refused the request"):
        ingest._parse_document(_shortcut(tmp_path, "https://files.example.test/broken"), "url")


def test_a_transient_fetcher_error_propagates_as_transient(tmp_path, fetcher_config):
    with pytest.raises(url_fetch.FetchTransientError, match="sign-in expired"):
        ingest._parse_document(_shortcut(tmp_path, "https://files.example.test/transient"), "url")


def test_an_unparsable_target_type_is_a_permanent_error(tmp_path, fetcher_config):
    with pytest.raises(ValueError, match="no parser for target type exe"):
        ingest._parse_document(_shortcut(tmp_path, "https://files.example.test/binary"), "url")


def test_a_fetched_shortcut_is_refused_so_no_chain_is_followed(tmp_path, fetcher_config):
    with pytest.raises(ValueError, match="no parser for target type url"):
        ingest._parse_document(_shortcut(tmp_path, "https://files.example.test/nested"), "url")


def test_a_host_without_a_configured_fetcher_gets_the_http_fetcher(tmp_path, fetcher_config, monkeypatch):
    calls = []

    def public(url, dest_dir):
        calls.append(url)
        path = Path(dest_dir) / "target.md"
        path.write_bytes(b"# Public\n")
        return [url_fetch.Part(path=str(path), file_type="md", part_uri=url)]

    monkeypatch.setattr(url_fetch, "http_fetcher", public)
    parsed = ingest._parse_document(_shortcut(tmp_path, "https://public.example/page"), "url")
    assert calls == ["https://public.example/page"]
    assert parsed.origin_uri == "https://public.example/page"
    assert parsed.origin_title is None


def test_a_multi_part_target_is_refused_until_the_multi_part_step(tmp_path, fetcher_config):
    with pytest.raises(ValueError, match="multi-part items are parsed in a later step"):
        ingest._parse_document(_shortcut(tmp_path, "https://files.example.test/multi"), "url")


def test_a_target_that_gives_no_part_is_a_permanent_error(tmp_path, fetcher_config):
    with pytest.raises(ValueError, match="no part was fetched"):
        ingest._parse_document(_shortcut(tmp_path, "https://files.example.test/empty"), "url")


def test_text_of_a_url_item_is_routed_through_the_url_parser(tmp_path, fetcher_config):
    assert "The shared plan text." in ingest._parse_to_text(_shortcut(tmp_path, "https://files.example.test/plan"), "url")


def test_a_shortcut_naming_no_http_target_is_refused(tmp_path, fetcher_config):
    with pytest.raises(ValueError, match="not an http or https URL"):
        ingest._parse_document(_shortcut(tmp_path, "ftp://files.example.test/plan"), "url")


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

def test_a_url_item_is_not_text_like_and_is_supervised():
    assert not ingest._is_text_like_type("url")
    assert not ingest.is_text_like_path("/mnt/share/plan.url")
    assert ingest._is_supervised_type("url")


def test_xlsx_is_a_docling_type():
    assert "xlsx" in ingest._DOCLING_TYPES
    assert not ingest._is_text_like_type("xlsx")
    assert ingest._is_supervised_type("xlsx")


# ---------------------------------------------------------------------------
# ingest_content: the origin fields reach the payload
# ---------------------------------------------------------------------------

def test_a_url_item_payload_carries_the_origin_fields(tmp_path, fetcher_config):
    result, client = _ingest_url(tmp_path, "https://files.example.test/plan")

    assert result.status == "completed"
    payloads = [point.payload for point in _points(client)]
    assert payloads and all(p[FIELD_ORIGIN_URI] == "fake://plan" for p in payloads)
    assert all(p[FIELD_ORIGIN_TITLE] == "The plan" for p in payloads)
    assert all(p[FIELD_ORIGIN_AT] for p in payloads)
    # The item stays keyed by the .url file.
    assert all(p["source_path"] == "/mnt/share/plan.url" for p in payloads)


def test_a_transient_fetch_failure_fails_the_item_and_writes_nothing(tmp_path, fetcher_config):
    client = MagicMock()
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
