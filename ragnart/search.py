"""
RAG search — query → embed → Qdrant query_points → parent_text + provenance.

search_rag() is the single function exported by ragnart/__init__.py.
Ownership filtering is applied internally; the caller only provides
query, user_id, and limit.
"""

from __future__ import annotations

import logging

from qdrant_client import QdrantClient
from qdrant_client.models import (
    FieldCondition,
    Filter,
    Fusion,
    FusionQuery,
    MatchAny,
    Prefetch,
    SparseVector,
)

from .collection import collection_has_sparse
from .embeddings import embed_sparse, embed_text
from .moves import EMPTY_FILE_MD5
from .rerank import rerank as _rerank_candidates
from .schema import (
    CHUNK_KIND_TEXT,
    FIELD_CHUNK_KIND,
    FIELD_CONTENT_HASH,
    FIELD_DESCRIPTION_MODEL,
    FIELD_FILE_NAME,
    FIELD_FILE_TYPE,
    FIELD_GENERATED,
    FIELD_LABEL,
    FIELD_OWNER,
    FIELD_ORIGIN_AT,
    FIELD_ORIGIN_TITLE,
    FIELD_ORIGIN_URI,
    FIELD_PAGE,
    FIELD_PARENT_TEXT,
    FIELD_PART_INDEX,
    FIELD_PART_TITLE,
    FIELD_PART_URI,
    FIELD_SKIPPED_PARTS,
    FIELD_SESSION_TITLE,
    FIELD_SOURCE_ID,
    FIELD_SOURCE_PATH,
    FIELD_TEXT,
    SPARSE_VECTOR_NAME,
)

logger = logging.getLogger(__name__)

# Fallback per-source cap, used only when ragnart.yaml omits rag.search.max_hits_per_source.
# resolve_max_hits_per_source() is the single place that applies it.
DEFAULT_MAX_HITS_PER_SOURCE = 3

# Fallback relevance threshold, used only when rag.rerank.min_relevance is not set in ragnart.yaml.
# float("inf") means no hit is ever counted as good_hits until a real threshold is calibrated and
# configured. This is deliberate: a default that counts hits as relevant would claim a confidence
# nothing has earned yet.
DEFAULT_MIN_RELEVANCE = float("inf")


def resolve_max_hits_per_source(value: int | None, rag_cfg: dict) -> int:
    """
    Return the effective per-source cap for one search.

    A per-request value wins; otherwise the config value; otherwise the module default.

    This is the single source of truth for the default. search_rag(),
    ragnart/service.py and utils/rag_search_cli.py all call it, so the value echoed
    in the HTTP response is always the value that was actually applied.

    Args:
        value:   Per-request override, or None to use the config default.
        rag_cfg: config["rag"] dict; read rag_cfg["search"]["max_hits_per_source"].

    Returns:
        The cap as an int (>= 1 when the caller validates input).
    """
    if value is not None:
        return value
    return rag_cfg.get("search", {}).get("max_hits_per_source", DEFAULT_MAX_HITS_PER_SOURCE)


def _collapse_by_content_hash(results: list[dict]) -> list[dict]:
    """
    Collapse identical copies of a document into one hit that lists every location.

    Walks the list once, in input (rank) order. Every hit gets a "locations" list.

      - A hit with no content_hash (None or "") or with the empty-file MD5 never
        collapses: it is kept with locations = [its own source_path]. Empty files are
        all identical, so grouping them would be meaningless.
      - The first hit with a given content_hash represents its group and is kept.
      - A later hit with the same hash from a different source_path is an identical
        copy: it is dropped, and its source_path is appended to the representative's
        locations (once).
      - A later hit with the same hash from the SAME source_path is another chunk of
        the same file, not a copy: it is kept as its own hit. content_hash is per
        file, so every chunk of one file carries the same hash.

    Input dicts are not mutated; kept hits are shallow copies.
    """
    kept: list[dict] = []
    # content_hash -> the kept hit that represents that group of identical copies.
    representatives: dict[str, dict] = {}
    for hit in results:
        content_hash = hit.get("content_hash")
        source = hit["source_path"]

        # Empty-file hash and NULL hash never collapse.
        if not content_hash or content_hash == EMPTY_FILE_MD5:
            kept.append({**hit, "locations": [source]})
            continue

        representative = representatives.get(content_hash)
        if representative is None:
            # First hit with this hash: it represents the group.
            representative = {**hit, "locations": [source]}
            representatives[content_hash] = representative
            kept.append(representative)
        elif source == representative["source_path"]:
            # Another chunk of the representative's own file: not a copy, keep it.
            kept.append({**hit, "locations": [source]})
        elif source not in representative["locations"]:
            # An identical copy from a new location: list it, drop the hit.
            representative["locations"].append(source)
        # else: this copy's location is already listed; drop the hit.
    return kept


def _cap_hits_per_source(results: list[dict], max_hits_per_source: int) -> list[dict]:
    """
    Keep at most max_hits_per_source hits for each source_path, in input order.

    Walks the list once. A hit is kept only while its source's running count is
    still within the cap. Hits are never added back from outside the list, so a
    short candidate pool returns fewer results rather than triggering a re-query.
    """
    kept: list[dict] = []
    counts: dict[str, int] = {}
    for hit in results:
        source = hit["source_path"]
        counts[source] = counts.get(source, 0) + 1
        if counts[source] <= max_hits_per_source:
            kept.append(hit)
    return kept


async def search_rag(
    query: str,
    user_id: str | None,
    limit: int,
    qdrant_client: QdrantClient,
    rag_cfg: dict,
    collection_name: str,
    file_types: list[str] | None = None,
    score_threshold: float = 0.0,
    rerank: bool | None = None,
    rerank_cfg: dict | None = None,
    hybrid: bool | None = None,
    max_hits_per_source: int | None = None,
    project_filter: Filter | None = None,
    shared_owner: str | None = None,
) -> tuple[list[dict], bool, int]:
    """
    Semantic search over the user's documents + the shared owner's content (shared.owner).

    Steps:
      1. Embed the query via Ollama (bge-m3); optionally compute sparse vectors (BM25).
      2. Build a Qdrant filter scoped to user_id (+ shared_owner when set), ANDed with the
         optional project_filter and file_types conditions.
      3. query_points() → ranked ScoredPoint list (hybrid RRF or dense-only).
      4. Optionally rerank via cross-encoder. Records whether the rerank succeeded.
      5. Collapse identical copies by content_hash (each kept hit lists every location).
      6. Apply the per-source cap, then the limit slice.
      7. Number the returned hits (id) and count the good ones (good_hits).
      8. Return parent_text (richer context for the LLM) + provenance metadata.

    If user_id is None (pre-auth / dev mode), no ownership filter is applied
    and all documents are searched.

    Args:
        query:           User's question or search string.
        user_id:         Owner string (e.g. "<owner>") from the authenticated session,
                         or None to search without an ownership filter.
        limit:           Max number of results to return.
        qdrant_client:   Shared Qdrant client (created once at app startup).
        rag_cfg:         config["rag"] dict — embedding_model, ollama_url, rerank, hybrid.
        collection_name: The Qdrant name the points are read from: the registry's alias
                         (ragnart/collection.py alias_name), passed in from the configuration.
        file_types:      Optional list of file types to filter by.
        score_threshold: Minimum cosine score; 0.0 = no filter (only for dense-only path).
        rerank:          Enable cross-encoder reranking; None = read from rag_cfg default.
        rerank_cfg:      Rerank config dict; None = read from rag_cfg default.
        hybrid:          Enable hybrid dense+sparse search; None = read from rag_cfg default.
        max_hits_per_source: Per-source cap applied after collapse and before the limit
                         slice; None = read from rag_cfg default (see resolve_max_hits_per_source).
        project_filter:  Optional Qdrant Filter for project scoping. Only its `must`
                         conditions are read; they are ANDed with the owner and file_types
                         conditions. None = no project scoping.
        shared_owner:    The owner whose content every user's search also includes: the
                         registry's shared.owner key (ragnart/config.py shared_owner()).
                         None = filter on user_id only.

    Returns:
        A tuple (results, reranked, good_hits):

        results: list of dicts with keys:
          id              — 1-based position of the hit in this response. Valid within one
                            response only; it is not a stable identifier across searches.
          content         — parent_text injected into the LLM prompt
          source_path     — full NFS path returned to the user as provenance
          source_id       — the source the point came from (e.g. 'nas'); None on a point
                            the source backfill has not reached yet
          score           — cosine similarity (0–1, higher = more relevant) or RRF rank
          rerank_score    — (optional) cross-encoder relevance score
          file_name       — filename for display
          file_type       — pdf | md | ipynb | etc.
          label           — the reference label of a managed notebook file (e.g. 'Resource-3',
                            'Collateral-1'); '' when the point carries none (every file that is
                            not a notebook item)
          origin_uri      — the copy's page URL (a page origin) or external-system URI (an
                            external origin); '' when the point carries none
          origin_title    — the external origin's title, when the external system gives one;
                            '' otherwise (a page origin, or no title)
          origin_at       — the page's fetched_at or the external accessed_at, as stored;
                            '' when the point carries none
          content_hash    — MD5 of the source content, or None when the point has none
          locations       — every source_path this hit stands for: [source_path] alone for
                            a unique hit; the kept hit's own path followed by the paths of
                            the identical copies it absorbed

        reranked: True when the cross-encoder reranked the order. False when reranking was
                  off, or when the reranker failed and the Qdrant order was kept. True for an
                  empty candidate pool with reranking on (nothing to fail at).
        good_hits: how many returned hits have rerank_score at or above min_relevance
                  (rag.rerank.min_relevance, else DEFAULT_MIN_RELEVANCE). Always 0 when
                  reranked is False, because a Qdrant cosine score cannot be judged against
                  the threshold.
    """
    # The embedding model and the Ollama URL are required configuration keys (ragnart/config.py),
    # so they are read directly: no Server-2 default is substituted when one is missing.
    model      = rag_cfg["embedding_model"]
    ollama_url = rag_cfg["ollama_url"]

    # -- 0b. Resolve effective rerank settings ----
    _rerank_section = rag_cfg.get("rerank", {})
    effective_rerank = rerank if rerank is not None else _rerank_section.get("enabled", False)
    effective_rerank_cfg = rerank_cfg or _rerank_section

    # -- 0c. Resolve effective hybrid settings ----
    _hybrid_section = rag_cfg.get("hybrid", {})
    effective_hybrid = hybrid if hybrid is not None else _hybrid_section.get("enabled", False)

    # -- 0d. Resolve effective per-source cap ----
    effective_max_hits_per_source = resolve_max_hits_per_source(max_hits_per_source, rag_cfg)

    # -- 1. Embed the query ------------------------------------------------
    vector = await embed_text(query, model=model, ollama_url=ollama_url)

    # -- 2. Build filter (ownership + optional file_types + optional project) ----
    must: list = []
    if user_id:
        # The shared owner's content is visible to every user, when the registry names one.
        owners = [user_id] if not shared_owner or shared_owner == user_id else [user_id, shared_owner]
        must.append(
            FieldCondition(
                key=FIELD_OWNER,
                match=MatchAny(any=owners),
            )
        )
    if file_types:
        must.append(
            FieldCondition(
                key=FIELD_FILE_TYPE,
                match=MatchAny(any=file_types),
            )
        )
    # Project scoping is ANDed in: every project condition must hold as well.
    if project_filter is not None and project_filter.must:
        must.extend(project_filter.must)
    query_filter: Filter | None = Filter(must=must) if must else None

    # -- 3. Search ---------------------------------------------------------
    # The collection is not created here. Its alias is checked once at service start (ragnart/service.py),
    # and creating it is the job of utils/rag_registry_setup.py alone.

    # Determine fetch limit based on reranking
    if effective_rerank:
        fetch_multiplier = effective_rerank_cfg.get("fetch_multiplier", 6)
        fetch_cap = effective_rerank_cfg.get("fetch_cap", 30)
        _fetch_limit = min(limit * fetch_multiplier, fetch_cap)
    else:
        _fetch_limit = min(limit * 3, 50)

    # Hybrid or dense-only query
    if effective_hybrid:
        # Check if collection supports sparse vectors; fall back to dense if not
        if not collection_has_sparse(qdrant_client, collection_name):
            logger.info(
                "hybrid query requested but collection lacks sparse_text; using dense-only"
            )
            result = qdrant_client.query_points(
                collection_name=collection_name,
                query=vector,
                filter=query_filter,
                limit=_fetch_limit,
                score_threshold=score_threshold if score_threshold > 0.0 else None,
                with_payload=True,
            )
        else:
            # Compute sparse vectors for the query
            sparse_indices, sparse_values = embed_sparse(query)

            # Read hybrid config parameters
            dense_fetch = _hybrid_section.get("dense_fetch", 30)
            sparse_fetch = _hybrid_section.get("sparse_fetch", 30)

            # Compute outer limit for RRF fusion
            if effective_rerank:
                fetch_cap = effective_rerank_cfg.get("fetch_cap", 30)
                outer_limit = min(dense_fetch + sparse_fetch, fetch_cap)
            else:
                outer_limit = min(dense_fetch + sparse_fetch, 50)

            # Execute hybrid query with RRF fusion
            result = qdrant_client.query_points(
                collection_name=collection_name,
                prefetch=[
                    Prefetch(
                        query=vector,
                        using="",
                        limit=dense_fetch,
                        filter=query_filter,
                    ),
                    Prefetch(
                        query=SparseVector(indices=sparse_indices, values=sparse_values),
                        using=SPARSE_VECTOR_NAME,
                        limit=sparse_fetch,
                        filter=query_filter,
                    ),
                ],
                query=FusionQuery(fusion=Fusion.RRF),
                limit=outer_limit,
                with_payload=True,
            )
    else:
        # Dense-only query (existing behavior)
        result = qdrant_client.query_points(
            collection_name=collection_name,
            query=vector,
            filter=query_filter,
            limit=_fetch_limit,
            score_threshold=score_threshold if score_threshold > 0.0 else None,
            with_payload=True,
        )

    # -- 4. Unpack hits and build full results (with FIELD_TEXT for reranker) ----
    # source_id is None for a point that the source backfill has not reached yet.
    results_full = [
        {
            "content":       (hit.payload or {}).get(FIELD_PARENT_TEXT, ""),
            "source_path":   (hit.payload or {}).get(FIELD_SOURCE_PATH, ""),
            "source_id":     (hit.payload or {}).get(FIELD_SOURCE_ID),
            "score":         hit.score,
            "file_name":     (hit.payload or {}).get(FIELD_FILE_NAME, ""),
            "file_type":     (hit.payload or {}).get(FIELD_FILE_TYPE, ""),
            "session_title": (hit.payload or {}).get(FIELD_SESSION_TITLE, ""),
            "label":         (hit.payload or {}).get(FIELD_LABEL, ""),
            "origin_uri":    (hit.payload or {}).get(FIELD_ORIGIN_URI, ""),
            "origin_title":  (hit.payload or {}).get(FIELD_ORIGIN_TITLE, ""),
            "origin_at":     (hit.payload or {}).get(FIELD_ORIGIN_AT, ""),
            # The part fields of a connector item (ragnart/schema.py); "" and 0 for an item that has no parts.
            "part_uri":      (hit.payload or {}).get(FIELD_PART_URI, ""),
            "part_title":    (hit.payload or {}).get(FIELD_PART_TITLE, ""),
            "part_index":    (hit.payload or {}).get(FIELD_PART_INDEX, 0),
            "skipped_parts": (hit.payload or {}).get(FIELD_SKIPPED_PARTS, ""),
            "content_hash":  (hit.payload or {}).get(FIELD_CONTENT_HASH),
            # Picture fields (p2). page is the PDF page or PPTX slide of a picture chunk, 0 when unknown. chunk_kind is
            # 'text' or 'picture'; points written before p2 have no chunk_kind and are text. generated and
            # description_model are set on picture chunks only, so they are None for text.
            "page":          (hit.payload or {}).get(FIELD_PAGE, 0),
            "chunk_kind":    (hit.payload or {}).get(FIELD_CHUNK_KIND, CHUNK_KIND_TEXT),
            "generated":     (hit.payload or {}).get(FIELD_GENERATED),
            "description_model": (hit.payload or {}).get(FIELD_DESCRIPTION_MODEL),
            FIELD_TEXT:      (hit.payload or {}).get(FIELD_TEXT, ""),
        }
        for hit in result.points
    ]

    # -- 5. Optionally rerank ----
    # reranked records whether the order below was actually reranked. It stays False when reranking
    # is off, and becomes False too when the reranker failed (rerank() then keeps the Qdrant order).
    reranked = False
    if effective_rerank:
        if results_full:
            results_full, reranked = await _rerank_candidates(query, results_full, effective_rerank_cfg)
        else:
            # An empty pool has nothing that could fail, so the rerank counts as a success.
            reranked = True

    # -- 6. Collapse identical copies (after rerank, before the per-source cap) ----
    # Fixed shaping order (docs/RAGNART-design.md §9.1): rerank, collapse, cap, top_k.
    results_full = _collapse_by_content_hash(results_full)

    # -- 7. Apply per-source cap (after collapse, before the limit slice) ----
    # Runs on the full reranked pool so that the top_k cut is taken from the capped list.
    results_full = _cap_hits_per_source(results_full, effective_max_hits_per_source)

    # -- 8. Slice to limit ----
    results = results_full[:limit]

    # -- 9. Number the hits. id is the 1-based position in this response only. ----
    for position, hit in enumerate(results, start=1):
        hit["id"] = position

    # -- 10. Count the good hits. ----
    # A hit is good when its rerank_score reaches the threshold. Without a reranked order there is no
    # rerank_score to judge, so good_hits is 0 (the same rule the caller sees as reranked=false).
    if not reranked:
        good_hits = 0
    else:
        min_relevance = effective_rerank_cfg.get("min_relevance", DEFAULT_MIN_RELEVANCE)
        good_hits = sum(
            1 for hit in results if hit.get("rerank_score", float("-inf")) >= min_relevance
        )

    logger.debug(
        "search_rag: user_id=%s  query=%r  hybrid=%s  rerank=%s reranked=%s → %d result(s), %d good",
        user_id, query[:60], effective_hybrid, effective_rerank, reranked, len(results), good_hits,
    )
    return results, reranked, good_hits
