"""
Tests for url_fetch.item_caps, the one definition of the caps of a connector item (max_parts_per_item and
fetch_max_total_bytes). Core enforces them in ragnart/ingest.py, and a connector reads them through the same helper.
The connector is a fake, so no host is reached.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from conftest import TEST_ALIAS, TEST_RAG_MODEL

from ragnart import url_fetch
from ragnart.ingest import ingest_content
from ragnart.url_fetch import Part

RAG_CFG = {
    "embedding_model": "bge-m3", "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {"max_text_file_size_bytes": 5_000_000, "fffd_ratio_threshold": 0.005, "max_chunks_per_item": 5000},
}


def test_the_defaults_are_fifty_parts_and_two_hundred_megabytes():
    assert url_fetch.item_caps({}) == (50, 200_000_000)
    assert url_fetch.item_caps(RAG_CFG) == (50, 200_000_000)


def test_the_configured_values_are_read_from_their_sections():
    rag = {"admission": {"max_parts_per_item": 7}, "conversion": {"fetch_max_total_bytes": 123}}
    assert url_fetch.item_caps(rag) == (7, 123)


@pytest.mark.parametrize("rag, dotted", [
    ({"admission": {"max_parts_per_item": 0}}, "rag.admission.max_parts_per_item"),
    ({"admission": {"max_parts_per_item": True}}, "rag.admission.max_parts_per_item"),
    ({"conversion": {"fetch_max_total_bytes": "big"}}, "rag.conversion.fetch_max_total_bytes"),
    ({"conversion": {"fetch_max_total_bytes": -5}}, "rag.conversion.fetch_max_total_bytes"),
])
def test_a_value_that_is_not_a_positive_number_names_its_key(rag, dotted):
    with pytest.raises(ValueError, match=dotted):
        url_fetch.item_caps(rag)


def test_enforcement_uses_the_helper_and_reports_its_values(tmp_path, monkeypatch):
    """The part cap core enforces is the one item_caps returns: the helper's value is the one in the ignore reason."""
    rag = {**RAG_CFG, "admission": {**RAG_CFG["admission"], "max_parts_per_item": 2}}
    max_parts, _ = url_fetch.item_caps(rag)
    assert max_parts == 2

    def fetch(url, dest_dir):
        paths = []
        for index in range(3):
            path = Path(dest_dir) / f"p{index}.md"
            path.write_bytes(b"# Part\n\nText.\n")
            paths.append(Part(path=str(path), file_type="md", part_uri=f"fake://{index}"))
        return url_fetch.FetchedItem(uri="fake://many", parts=paths)

    monkeypatch.setattr("ragnart.config.resolve_config_path", lambda explicit=None: tmp_path / "ragnart.yaml")
    monkeypatch.setattr("ragnart.config.load_config", lambda path=None: {})
    monkeypatch.setattr(url_fetch, "fetcher_for_uri", lambda uri, _cfg, base_dir=None: fetch)
    shortcut = tmp_path / "many.url"
    shortcut.write_bytes(b"[InternetShortcut]\r\nURL=https://files.example.test/many\r\n")

    client = MagicMock()
    client.scroll.return_value = ([], None)
    result = asyncio.run(ingest_content(
        source_id="registry-a", key="/mnt/share/many.url", owner="owner-a", rag_cfg=rag, qdrant_client=client,
        collection_name=TEST_ALIAS, spool_path=str(shortcut), file_type="url",
    ))

    assert result.status == "ignored"
    assert result.reason == f"too many parts: 3 > {max_parts} part cap"
    client.upsert.assert_not_called()
