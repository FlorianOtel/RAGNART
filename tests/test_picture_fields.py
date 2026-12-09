"""
The picture fields of a search hit (multimodal-RAG S1, A6) and the picture marker of the search CLI (A7).

search_rag() gets canned Qdrant points (the same stub as tests/test_search_collapse.py). A point written before p2
carries no chunk_kind, so it is a text hit with page 0 and no generated flag. The CLI helper is loaded from
utils/rag_search_cli.py without touching sys.path, as tests/test_rag_mm_bench.py loads its harness.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import TEST_ALIAS, TEST_RAG_MODEL
from unittest.mock import MagicMock

from ragnart import search
from ragnart.schema import (
    FIELD_CHUNK_KIND,
    FIELD_CONTENT_HASH,
    FIELD_DESCRIPTION_MODEL,
    FIELD_GENERATED,
    FIELD_PAGE,
    FIELD_PARENT_TEXT,
    FIELD_SOURCE_PATH,
)

UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"


def _load_utils(name: str):
    spec = importlib.util.spec_from_file_location(name, UTILS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def stub_embed(monkeypatch):
    async def fake_embed_text(text, model, ollama_url):
        return [0.0]

    monkeypatch.setattr(search, "embed_text", fake_embed_text)


def _run(points: list) -> list[dict]:
    qdrant_client = MagicMock(name="qdrant_client")
    qdrant_client.query_points.return_value = SimpleNamespace(points=points)
    import asyncio

    results, _reranked, _good = asyncio.run(search.search_rag(
        query="q", qdrant_client=qdrant_client, collection_name=TEST_ALIAS,
        rag_cfg=dict(TEST_RAG_MODEL), user_id=None, limit=10,
    ))
    return results


def test_picture_hit_carries_page_kind_generated_and_model(stub_embed):
    picture = SimpleNamespace(score=1.0, payload={
        FIELD_SOURCE_PATH: "/srv/nas/deck.pptx", FIELD_PARENT_TEXT: "a bar chart", FIELD_CONTENT_HASH: "h1",
        FIELD_PAGE: 2, FIELD_CHUNK_KIND: "picture", FIELD_GENERATED: True,
        FIELD_DESCRIPTION_MODEL: "granite-vision-5.0:4b-q4km",
    })

    (hit,) = _run([picture])

    assert hit["page"] == 2
    assert hit["chunk_kind"] == "picture"
    assert hit["generated"] is True
    assert hit["description_model"] == "granite-vision-5.0:4b-q4km"


def test_text_hit_and_a_pre_p2_point_are_text_with_page_zero(stub_embed):
    text = SimpleNamespace(score=1.0, payload={
        FIELD_SOURCE_PATH: "/srv/nas/notes.md", FIELD_PARENT_TEXT: "some words", FIELD_CONTENT_HASH: "h2",
        FIELD_PAGE: 0, FIELD_CHUNK_KIND: "text",
    })
    pre_p2 = SimpleNamespace(score=0.9, payload={
        FIELD_SOURCE_PATH: "/srv/nas/old.pdf", FIELD_PARENT_TEXT: "older words", FIELD_CONTENT_HASH: "h3",
    })

    results = _run([text, pre_p2])

    assert [(r["chunk_kind"], r["page"], r["generated"], r["description_model"]) for r in results] == [
        ("text", 0, None, None),
        ("text", 0, None, None),
    ]


@pytest.mark.parametrize("hit, expected", [
    ({"file_name": "deck.pptx", "file_type": "pptx", "chunk_kind": "picture", "page": 2}, "deck.pptx [picture p2]"),
    ({"file_name": "photo.png", "file_type": "png", "chunk_kind": "picture", "page": 0}, "photo.png [picture p0]"),
    ({"file_name": "notes.md", "file_type": "md", "chunk_kind": "text", "page": 0}, "notes.md"),
    ({"file_name": "old.pdf", "file_type": "pdf"}, "old.pdf"),
])
def test_cli_marks_picture_hits_with_their_page(hit, expected):
    cli = _load_utils("rag_search_cli")

    assert cli._display_name(hit) == expected


def test_cli_marker_keeps_the_column_width():
    cli = _load_utils("rag_search_cli")
    long_name = "a-very-long-file-name-that-would-overflow-the-column-of-the-search-table.pptx"

    display = cli._display_name({"file_name": long_name, "file_type": "pptx", "chunk_kind": "picture", "page": 12})

    assert len(display) <= 38
    assert display.endswith(" [picture p12]")
