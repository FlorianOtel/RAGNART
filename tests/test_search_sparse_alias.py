"""
The hybrid search path reads the registrar's alias for both the sparse check and the query.

Regression for the S1 change: search.py called collection_has_sparse(qdrant_client) with one argument, but
collection_has_sparse(client, collection_name) takes the alias too, so every hybrid search failed with a
TypeError. This test drives the real search_rag() with hybrid enabled, against a fake Qdrant client that
records the collection name it is asked for. Only the embedders are replaced; no service is reached.

The async call is driven with asyncio.run().
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import ragnart.search as search
from conftest import TEST_ALIAS, TEST_RAG_MODEL
from ragnart.collection import SPARSE_VECTOR_NAME
from ragnart.schema import FIELD_CONTENT_HASH, FIELD_PARENT_TEXT, FIELD_SOURCE_PATH, FIELD_TEXT


class RecordingQdrant:
    """Fake Qdrant client: get_collection() reports a sparse_text space; query_points() returns one hit."""

    def __init__(self) -> None:
        self.get_collection_names: list[str] = []
        self.query_collection_names: list[str] = []

    def get_collection(self, collection_name: str):
        self.get_collection_names.append(collection_name)
        params = SimpleNamespace(sparse_vectors={SPARSE_VECTOR_NAME: object()})
        return SimpleNamespace(config=SimpleNamespace(params=params))

    def query_points(self, **kwargs):
        self.query_collection_names.append(kwargs["collection_name"])
        payload = {
            FIELD_SOURCE_PATH: "/data/doc.md",
            FIELD_PARENT_TEXT: "parent text",
            FIELD_CONTENT_HASH: "hash-1",
            FIELD_TEXT: "child text",
        }
        return SimpleNamespace(points=[SimpleNamespace(payload=payload, score=1.0)])


def test_hybrid_search_checks_and_queries_the_registrar_alias(monkeypatch):
    async def fake_embed_text(text, model, ollama_url):
        return [0.1, 0.2]

    monkeypatch.setattr(search, "embed_text", fake_embed_text)
    monkeypatch.setattr(search, "embed_sparse", lambda text: ([1], [1.0]))

    client = RecordingQdrant()
    rag_cfg = dict(TEST_RAG_MODEL, hybrid={"enabled": True})

    results, _reranked, _good_hits = asyncio.run(
        search.search_rag(
            query="q",
            user_id=None,
            limit=5,
            qdrant_client=client,
            rag_cfg=rag_cfg,
            collection_name=TEST_ALIAS,
        )
    )

    assert client.get_collection_names == [TEST_ALIAS]
    assert client.query_collection_names == [TEST_ALIAS]
    assert len(results) == 1
