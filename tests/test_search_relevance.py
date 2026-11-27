"""
Unit tests for the relevance verdict of search_rag(): the per-hit id, and the reranked and good_hits fields.

No live Qdrant, Ollama or reranker is used, the same way as tests/test_search_collapse.py:
  - embed_text() and ensure_collection() are replaced in the search module.
  - The Qdrant client is a MagicMock whose query_points() returns canned hits.
  - Where a specific rerank outcome is needed, search._rerank_candidates is replaced directly, so the
    real HTTP call is never made.

The async tests are driven with asyncio.run().
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from conftest import TEST_ALIAS, TEST_PHYSICAL_COLLECTION, TEST_RAG_MODEL

import ragnart.search as search
from ragnart.schema import FIELD_CONTENT_HASH, FIELD_PARENT_TEXT, FIELD_SOURCE_PATH, FIELD_TEXT


def _hit(source_path: str, content_hash: str, score: float = 1.0) -> SimpleNamespace:
    """A fake Qdrant ScoredPoint. Each call uses a distinct source and hash, so no hit collapses into another."""
    return SimpleNamespace(
        payload={
            FIELD_SOURCE_PATH: source_path,
            FIELD_PARENT_TEXT: f"text from {source_path}",
            FIELD_CONTENT_HASH: content_hash,
            FIELD_TEXT: f"child text from {source_path}",
        },
        score=score,
    )


@pytest.fixture
def stub_search(monkeypatch):
    """Stub the embedder and the collection check so search_rag() needs no services."""

    async def fake_embed_text(text, model, ollama_url):
        return [0.0]

    monkeypatch.setattr(search, "embed_text", fake_embed_text)


def _run(points: list, rag_cfg: dict, **kwargs) -> tuple[list[dict], bool, int, MagicMock]:
    """Run search_rag() over canned points. Returns (results, reranked, good_hits, the mock Qdrant client)."""
    qdrant_client = MagicMock(name="qdrant_client")
    qdrant_client.query_points.return_value = SimpleNamespace(points=points)
    results, reranked, good_hits = asyncio.run(
        search.search_rag(
            query="q",
            user_id=None,
            limit=10,
            qdrant_client=qdrant_client,
            collection_name=TEST_ALIAS,
            rag_cfg={**TEST_RAG_MODEL, **rag_cfg},
            **kwargs,
        )
    )
    return results, reranked, good_hits, qdrant_client


def _stub_rerank(monkeypatch, outcome) -> list:
    """
    Replace search._rerank_candidates with a coroutine that returns `outcome` (a (candidates, success) pair,
    or a callable that builds one from the candidates). Returns the list each call is recorded in.
    """
    calls: list = []

    async def fake_rerank(query, candidates, rerank_cfg):
        calls.append((query, candidates, rerank_cfg))
        return outcome(candidates) if callable(outcome) else outcome

    monkeypatch.setattr(search, "_rerank_candidates", fake_rerank)
    return calls


RERANK_ON = {"rerank": {"enabled": True, "min_relevance": 2.0}}


# ---------------------------------------------------------------------------
# Rerank off
# ---------------------------------------------------------------------------

def test_rerank_off_numbers_every_hit_and_reports_no_rerank(stub_search):
    """With reranking off, every returned hit gets a sequential id, reranked is False and good_hits is 0."""
    points = [_hit("A", "h1", 0.9), _hit("B", "h2", 0.8), _hit("C", "h3", 0.7)]

    results, reranked, good_hits, _ = _run(points, rag_cfg={})

    assert [r["id"] for r in results] == [1, 2, 3]
    assert [r["source_path"] for r in results] == ["A", "B", "C"]
    assert reranked is False
    assert good_hits == 0


# ---------------------------------------------------------------------------
# Rerank on, empty pool
# ---------------------------------------------------------------------------

def test_rerank_on_with_no_qdrant_hits_is_a_vacuous_success(stub_search, monkeypatch):
    """No hits to rerank cannot fail: reranked is True, good_hits is 0, and the reranker is not called."""
    calls = _stub_rerank(monkeypatch, outcome=([], False))

    results, reranked, good_hits, _ = _run([], rag_cfg=RERANK_ON)

    assert results == []
    assert reranked is True
    assert good_hits == 0
    assert calls == []


# ---------------------------------------------------------------------------
# Rerank on, reranker succeeded
# ---------------------------------------------------------------------------

def test_rerank_success_counts_the_hits_at_or_above_the_threshold(stub_search, monkeypatch):
    """
    With the reranker's scores 3.5, 2.0 and 1.0 and min_relevance 2.0, two hits are good: the boundary value
    2.0 counts. Every returned hit still carries id 1..N in order.
    """
    scores = [3.5, 2.0, 1.0]

    def scored_in_rank_order(candidates):
        for cand, score in zip(candidates, scores):
            cand["rerank_score"] = score
        return candidates, True

    _stub_rerank(monkeypatch, outcome=scored_in_rank_order)
    points = [_hit("A", "h1"), _hit("B", "h2"), _hit("C", "h3")]

    results, reranked, good_hits, _ = _run(points, rag_cfg=RERANK_ON)

    assert reranked is True
    assert good_hits == 2
    assert [r["id"] for r in results] == [1, 2, 3]
    assert [r["rerank_score"] for r in results] == scores


def test_rerank_success_without_a_configured_threshold_uses_the_default_and_counts_nothing(stub_search, monkeypatch):
    """
    With no min_relevance in the config, DEFAULT_MIN_RELEVANCE (infinity) applies, so no hit is good, even
    a hit with a very high rerank_score.
    """
    def very_high_scores(candidates):
        for cand in candidates:
            cand["rerank_score"] = 1000.0
        return candidates, True

    _stub_rerank(monkeypatch, outcome=very_high_scores)
    points = [_hit("A", "h1"), _hit("B", "h2")]

    results, reranked, good_hits, _ = _run(points, rag_cfg={"rerank": {"enabled": True}})

    assert reranked is True
    assert good_hits == 0
    assert search.DEFAULT_MIN_RELEVANCE == float("inf")
    assert [r["id"] for r in results] == [1, 2]


# ---------------------------------------------------------------------------
# Rerank on, reranker failed
# ---------------------------------------------------------------------------

def test_rerank_failure_reports_not_reranked_even_with_a_stray_score(stub_search, monkeypatch):
    """
    When the reranker fails it returns the candidates unchanged and success False. Here one hit carries a
    rerank_score, but the verdict still says not reranked, so good_hits is 0.
    """
    def unchanged_with_stray_score(candidates):
        candidates[0]["rerank_score"] = 9.0
        return candidates, False

    _stub_rerank(monkeypatch, outcome=unchanged_with_stray_score)
    points = [_hit("A", "h1"), _hit("B", "h2")]

    results, reranked, good_hits, _ = _run(points, rag_cfg=RERANK_ON)

    assert reranked is False
    assert good_hits == 0
    assert [r["id"] for r in results] == [1, 2]
