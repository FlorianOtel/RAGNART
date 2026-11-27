"""
Embedding helpers — shared by ingestion (ingest.py) and search (search.py).

Callers pass model and ollama_url explicitly from config["rag"] — no global
state here. Both functions are async; ingestion calls embed_batch() from an
asyncio context; search calls embed_text() for a single query.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

import httpx

logger = logging.getLogger(__name__)

# Lazy-loaded sparse embedding model (BM25).
_sparse_model = None

_BATCH_CONCURRENCY = 5      # max parallel Ollama requests (no native batch endpoint)
_PROGRESS_INTERVAL = 50     # call progress_cb every this many completed embeddings


async def embed_text(
    text: str,
    model: str,
    ollama_url: str,
) -> list[float]:
    """
    Generate an embedding for a single text string via Ollama.

    model and ollama_url have no defaults: a caller must pass the configured values (rag.embedding_model,
    rag.ollama_url), so no host or model name is ever assumed here.
    """
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            ollama_url,
            json={"model": model, "prompt": text},
        )
        response.raise_for_status()
        return response.json()["embedding"]


async def embed_batch(
    texts: list[str],
    model: str,
    ollama_url: str,
    progress_cb: Callable[[int, int], None] | None = None,
    concurrency: int = _BATCH_CONCURRENCY,
) -> list[list[float]]:
    """
    Generate embeddings for a list of texts.

    Runs up to `concurrency` requests concurrently — Ollama has no native
    batch endpoint. Order is preserved (asyncio.gather guarantee).

    Args:
        texts:       Texts to embed.
        model:       Ollama model name.
        ollama_url:  Ollama embeddings API URL.
        progress_cb: Optional callback invoked every _PROGRESS_INTERVAL completions
                     and on the final chunk. Signature: (done: int, total: int).
                     asyncio is single-threaded so the callback is safe to call
                     without locks.
        concurrency: Max parallel Ollama requests. Lower values reduce Ollama
                     queue depth and prevent httpx.ReadTimeout under heavy load.
                     The caller sets it: ingest_content passes its embed_concurrency (default 5).
    """
    sem = asyncio.Semaphore(concurrency)
    total = len(texts)
    _done = [0]  # mutable counter; no lock needed in asyncio single-thread model

    async def _one(t: str) -> list[float]:
        async with sem:
            result = await embed_text(t, model=model, ollama_url=ollama_url)
        _done[0] += 1
        d = _done[0]
        if progress_cb is not None and (d % _PROGRESS_INTERVAL == 0 or d == total):
            progress_cb(d, total)
        return result

    return list(await asyncio.gather(*[_one(t) for t in texts]))


# ---------------------------------------------------------------------------
# Sparse embeddings (BM25)
# ---------------------------------------------------------------------------

def _get_sparse_model():
    """Lazy-load the BM25 sparse embedding model on first call."""
    global _sparse_model
    if _sparse_model is None:
        from fastembed import SparseTextEmbedding
        _sparse_model = SparseTextEmbedding(model_name="Qdrant/bm25")
    return _sparse_model


def embed_sparse(text: str) -> tuple[list[int], list[float]]:
    """
    Generate a BM25 sparse vector for the given text.

    Returns:
        Tuple of (indices: list[int], values: list[float]).
        Indices are token IDs; values are BM25 weights.
    """
    result = next(iter(_get_sparse_model().embed([text])))
    return result.indices.tolist(), result.values.tolist()
