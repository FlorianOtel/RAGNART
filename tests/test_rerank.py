"""
Tests for ragnart/rerank.py: the rerank() contract, (candidates, success).

success is False exactly when the fallback (unchanged candidates, Qdrant order) was taken. Each test
runs rerank() with asyncio.run(), the same style as the other async tests in tests/.

The HTTP call is answered by an httpx.MockTransport, so no reranker server is contacted. The transport is
injected by replacing httpx.AsyncClient for the test only (monkeypatch restores it afterwards).
"""

from __future__ import annotations

import asyncio

import httpx

import ragnart.rerank as rerank_module
from ragnart.rerank import rerank
from ragnart.schema import FIELD_TEXT

RERANK_CFG = {
    "server_url": "http://rerank.test/v1/rerank",
    "model": "bge-reranker-v2-m3",
    "timeout_seconds": 5,
}


def _candidates(*texts: str) -> list[dict]:
    """Candidates as the search hands them over: child text, the Qdrant score and a passed-through field."""
    return [
        {FIELD_TEXT: text, "score": 0.5, "source_path": f"/nas/{index}.md"}
        for index, text in enumerate(texts)
    ]


def _use_transport(monkeypatch, handler) -> list[httpx.Request]:
    """
    Answer every rerank HTTP call with `handler`. Returns the list the requests are recorded in.

    The real AsyncClient class is captured before the patch, so the replacement can build the real client
    with the mock transport and not recurse into itself.
    """
    seen: list[httpx.Request] = []
    real_client = httpx.AsyncClient

    def recording_handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    def client_with_mock_transport(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(recording_handler)
        return real_client(*args, **kwargs)

    monkeypatch.setattr(rerank_module.httpx, "AsyncClient", client_with_mock_transport)
    return seen


def test_missing_text_skips_the_reranker_and_returns_the_input_unchanged(monkeypatch):
    """A candidate without FIELD_TEXT skips the reranker entirely: no request is sent, and success is False."""
    seen = _use_transport(monkeypatch, lambda request: httpx.Response(200, json={"results": []}))
    candidates = [{"score": 0.9, "source_path": "/nas/a.md"}, {FIELD_TEXT: "b", "score": 0.4}]

    result, success = asyncio.run(rerank("q", candidates, RERANK_CFG))

    assert result is candidates
    assert result == [{"score": 0.9, "source_path": "/nas/a.md"}, {FIELD_TEXT: "b", "score": 0.4}]
    assert success is False
    assert seen == []


def test_http_failure_returns_the_input_unchanged_with_success_false(monkeypatch):
    """A transport failure (here a refused connection) falls back to Qdrant order and reports success False."""
    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("reranker down", request=request)

    _use_transport(monkeypatch, refused)
    candidates = _candidates("first", "second")

    result, success = asyncio.run(rerank("q", candidates, RERANK_CFG))

    assert result is candidates
    assert "rerank_score" not in result[0]
    assert success is False


def test_a_server_error_status_returns_the_input_unchanged_with_success_false(monkeypatch):
    """An HTTP error status is raised by raise_for_status and falls back the same way as a transport failure."""
    _use_transport(monkeypatch, lambda request: httpx.Response(500, json={"detail": "model not loaded"}))
    candidates = _candidates("first", "second")

    result, success = asyncio.run(rerank("q", candidates, RERANK_CFG))

    assert result is candidates
    assert success is False


def test_malformed_response_returns_the_input_unchanged_with_success_false(monkeypatch):
    """A response whose results are not objects cannot be parsed: the fallback is taken and success is False."""
    _use_transport(monkeypatch, lambda request: httpx.Response(200, json={"results": [42]}))
    candidates = _candidates("first", "second")

    result, success = asyncio.run(rerank("q", candidates, RERANK_CFG))

    assert result is candidates
    assert "rerank_score" not in result[0]
    assert success is False


def test_success_returns_candidates_sorted_by_rerank_score_with_success_true(monkeypatch):
    """
    The reranker's scores are remapped by index, every candidate gains rerank_score, and the list is sorted
    descending. Each candidate keeps its own Qdrant score and its other fields.
    """
    scores = {0: 1.0, 1: 5.0, 2: 3.0}
    body = {"results": [{"index": index, "relevance_score": score} for index, score in scores.items()]}
    seen = _use_transport(monkeypatch, lambda request: httpx.Response(200, json=body))
    candidates = _candidates("alpha", "bravo", "charlie")

    result, success = asyncio.run(rerank("q", candidates, RERANK_CFG))

    assert success is True
    assert [cand[FIELD_TEXT] for cand in result] == ["bravo", "charlie", "alpha"]
    assert [cand["rerank_score"] for cand in result] == [5.0, 3.0, 1.0]
    assert all(cand["score"] == 0.5 for cand in result)
    assert [cand["source_path"] for cand in result] == ["/nas/1.md", "/nas/2.md", "/nas/0.md"]
    assert len(seen) == 1


def test_empty_input_returns_an_empty_list_with_success_true_and_sends_nothing(monkeypatch):
    """Nothing to rerank cannot fail, so the result is the empty list with success True. No request is sent."""
    seen = _use_transport(monkeypatch, lambda request: httpx.Response(200, json={"results": []}))

    result, success = asyncio.run(rerank("q", [], RERANK_CFG))

    assert result == []
    assert success is True
    assert seen == []
