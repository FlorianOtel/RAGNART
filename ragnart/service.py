"""
RAGNART — search service (one registry's search endpoint)

Stateless FastAPI service exposing RAG retrieval over Qdrant.
Moved out of SoHoAI's main.py (`/v1/rag/search`) on 2026-11-13 — see
docs/v0--Implementation-log.md, v0.1 -- Spin-off.

Run (systemd: a registry's units live in its own private instance repository, named RAGNART-<role>-<name>;
see example/registry/ for the unit template):
    uvicorn ragnart.service:app --host 0.0.0.0 --port 8100
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse
from qdrant_client.models import FieldCondition, Filter, MatchValue

from ragnart.auth import AuthenticationFailed, Caller, authorize, bearer_token, build_authenticator
from ragnart.cli import FatalError, open_queue_read_only, open_store_read_only
from ragnart.collection import alias_name, check_alias, get_client
from ragnart.config import load_config, shared_owner
from ragnart.schema import (
    FIELD_PROJECT_ID,
    FIELD_SOURCE_PATH,
    GLOBAL_PROJECT_ID,
    CURRENT_PIPELINE_VERSION,
    RETRIEVAL_VERSION_R1,
)
from ragnart.scope import ScopeError, resolve_scope
from ragnart.search import resolve_max_hits_per_source, search_rag
from ragnart.state import StateDB
from ragnart.store import StoreDB

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)
logger = logging.getLogger("ragnart")

# The configuration is NOT read at import time. The lifespan reads it when the service starts, from
# RAGNART_CONFIG (the unit's Environment=). Importing this module (for example in a test) therefore
# never needs a configuration file. _config holds the loaded dict once the lifespan has run.
_config: dict | None = None

# /health probes Qdrant's plain /healthz endpoint with this short timeout, so a
# dead Qdrant makes /health answer quickly instead of hanging for the 60 s
# client timeout used by the qdrant_client calls.
_HEALTH_TIMEOUT_S = 2.0

# A notebook's item count is one exact facet over its project_id. Qdrant returns at most this many
# distinct values per facet, so a notebook with more distinct items than this is undercounted.
# 100 000 is far above the items one notebook holds.
_ITEM_COUNT_FACET_LIMIT = 100_000

# Timeout of that facet request, in seconds. It equals the client default set in get_client()
# (ragnart/collection.py), so the count waits as long as a search does.
_ITEM_COUNT_TIMEOUT_S = 60

def _open_state_db() -> StateDB | None:
    """
    Open the queue database read-only for scope resolution and /v1/projects.

    A missing or unreadable database is logged loudly and returns None, so the
    service still starts (the same tolerance as Qdrant). The scope-dependent
    endpoints then answer 503 instead of guessing a scope.

    A database that belongs to another registry is NOT tolerated: open_queue_read_only runs the identity
    check (ragnart/identity.py) and lets RegistryIdentityError through, which is not caught here, so the
    start is refused.
    """
    try:
        state_db = open_queue_read_only(_config, _config["registry"]["name"])
    except FatalError as exc:
        logger.warning("Queue database unavailable at startup — scope endpoints will answer 503: %s", exc)
        return None
    return state_db


def _require_state_db() -> StateDB:
    """Return the startup-opened StateDB, or answer 503 when it could not be opened."""
    state_db = app.state.state_db
    if state_db is None:
        raise HTTPException(status_code=503, detail="Queue database unavailable")
    return state_db


def _open_store_db() -> StoreDB | None:
    """
    Open the store read-only for scope resolution and /v1/projects.

    A missing or unreadable store is logged loudly and returns None, the same
    tolerance as the queue database. The endpoints that need it then answer 503. An identity
    mismatch is refused inside open_store_read_only, as for the queue database.
    """
    try:
        store_db = open_store_read_only(_config, _config["registry"]["name"])
    except FatalError as exc:
        logger.warning("Store unavailable at startup — scope endpoints will answer 503: %s", exc)
        return None
    return store_db


def _require_store_db() -> StoreDB:
    """Return the startup-opened StoreDB, or answer 503 when it could not be opened."""
    store_db = app.state.store_db
    if store_db is None:
        raise HTTPException(status_code=503, detail="Store unavailable")
    return store_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _config
    logger.info("Starting RAGNART search service...")

    # Read the configuration here, at start, from RAGNART_CONFIG. A missing or invalid file refuses the start.
    _config = load_config()
    registry_name = _config["registry"]["name"]

    # The authenticator, from auth.mode (ragnart/auth.py). An unknown mode refuses the start, before any store is opened.
    app.state.authenticator = build_authenticator(_config)

    # The source catalogue, used to resolve scope path terms (which sources exist, and which hold projects).
    app.state.catalogue = _config["sources"]
    app.state.rag_cfg = _config["rag"]
    # The owner whose content every user's search and projects list also include (shared.owner), or None.
    app.state.shared_owner = shared_owner(_config)
    _oc_cfg = _config.get("opencode", {})
    app.state.rag_cfg["opencode_api_url"] = _oc_cfg.get("api_url", "http://localhost:4096")
    app.state.rag_cfg["opencode_password_env_file"] = _oc_cfg.get("password_env_file")

    # The registry's alias: every search reads through it, so it is the only collection name used here.
    app.state.collection_name = alias_name(registry_name)

    # Client construction does not contact Qdrant, so the client is always
    # created. Search and /health can then use it even if Qdrant is down now.
    app.state.qdrant_client = get_client(app.state.rag_cfg["qdrant_url"])

    # Refuse a Qdrant that answers without this registry's alias, or with the alias aimed at another
    # collection (AliasError propagates, so the start is refused). An unreachable Qdrant is tolerated
    # inside check_alias: it logs a warning and the service starts, answering 503 until Qdrant is back.
    check_alias(app.state.qdrant_client, app.state.collection_name, app.state.rag_cfg["qdrant_collection"])

    # One read-only StateDB for the whole process, opened here with the same
    # lifecycle as qdrant_client. Reads are cheap local SQLite queries, so no
    # per-request connection is made. Every handler runs on the event loop
    # thread, which is why check_same_thread=False is safe. The connection is
    # read-only and holds no write lock. In WAL mode each read statement sees
    # the latest committed data, so changes the sync process commits show up
    # on the next request.
    app.state.state_db = _open_state_db()
    # The store (projects, tags, sources) is opened with the same lifecycle.
    app.state.store_db = _open_store_db()

    yield

    if app.state.state_db is not None:
        app.state.state_db.close()
    if app.state.store_db is not None:
        app.state.store_db.close()
    logger.info("RAGNART search service shut down cleanly.")


app = FastAPI(
    title="RAGNART",
    description="RAG retrieval service — Archive tier search (v0.1)",
    version="0.1.0",
    lifespan=lifespan,
    # No interactive docs and no schema: the API is not published to browsers.
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


# ---------------------------------------------------------------------------
# Auth: the Bearer client secret (v0.4b S3, ragnart/auth.py)
# ---------------------------------------------------------------------------

def _unauthorized() -> HTTPException:
    """The one 401 answer. It does not say whether the secret was absent, malformed or wrong."""
    return HTTPException(
        status_code=401,
        detail="missing or invalid client secret",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def authenticated_caller(
    request: Request,
    authorization: str | None = Header(default=None),
) -> Caller:
    """
    FastAPI dependency for /v1/search, /v1/projects and /v1/info: return the Caller the Bearer secret belongs to.

    A request with no Bearer token is answered 401 before the store is touched. The clients table is then
    read from the store opened at start (503 when that store is unavailable).
    """
    token = bearer_token(authorization)
    if token is None:
        raise _unauthorized()
    store_db = _require_store_db()
    try:
        return request.app.state.authenticator.authenticate(token, store_db)
    except AuthenticationFailed as exc:
        raise _unauthorized() from exc


@app.get("/v1/search")
async def search(
    q: str,
    # Required on purpose: there is no server-side default. A missing scope is
    # answered with HTTP 422 by FastAPI before this handler runs. Repeated values
    # are unioned (see ragnart/scope.py).
    scope: list[str] = Query(...,
                             description=(
                                 "Required. 'all', '<source>:<path>', '<source>:<path>/', "
                                 "or 'tag:<key>=<value>'; repeatable"
                             )),
    user: str | None = Query(None),
    top_k: int = Query(5, ge=1, le=100),
    file_types: list[str] | None = Query(None),
    score_threshold: float = Query(0.0, ge=0.0, le=1.0,
                                   description="Minimum cosine score; 0=no filter"),
    rerank: bool | None = Query(None,
                                description="Enable cross-encoder reranking; None=config default"),
    max_hits_per_source: int | None = Query(None, ge=1,
                                            description="Per-source cap on this search's results; None=config default"),
    caller: Caller = Depends(authenticated_caller),
):
    """Retrieve RAG document hits without invoking any LLM. Moved from
    SoHoAI's /v1/rag/search (main.py) on 2026-11-13; same params and
    response shape, minus the multi-query variant (dropped — see
    docs/Implementation-plan.md §2)."""
    # Resolve the cap here, not only inside search_rag(), so the value echoed in the
    # response is exactly the value that was applied.
    effective_cap = resolve_max_hits_per_source(max_hits_per_source, app.state.rag_cfg)

    # Resolve the scope before any embedding or Qdrant call, so a bad scope fails
    # fast. The echo says exactly which projects were searched. The principal is the
    # authenticated caller's (design D46): under shared-secret it is None, because a client
    # is not a principal (D48). The request's `user` parameter does not feed the scope.
    # authorize() is the v0.4b seam between authenticate and resolve_scope; it enforces nothing yet.
    authorize(caller)
    try:
        project_filter, scope_echo = resolve_scope(scope, _require_store_db(), app.state.catalogue, caller.principal)
    except ScopeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        # reranked and good_hits are the relevance verdict of search_rag(). They are echoed here as they
        # were returned, not recomputed.
        results, reranked, good_hits = await search_rag(
            query=q,
            user_id=user,
            limit=top_k,
            qdrant_client=app.state.qdrant_client,
            rag_cfg=app.state.rag_cfg,
            collection_name=app.state.collection_name,
            file_types=file_types,
            score_threshold=score_threshold,
            rerank=rerank,
            max_hits_per_source=effective_cap,
            project_filter=project_filter,
            shared_owner=getattr(app.state, "shared_owner", None),
        )
    except ResponseHandlingException as exc:
        # qdrant_client wraps every transport failure raised by its HTTP layer
        # (connection refused, DNS, timeout) in this class. Only Qdrant calls go
        # through that layer, so a failure in the embedder or reranker, which use
        # plain httpx, is not mistaken for a Qdrant outage here.
        logger.warning("Qdrant unreachable during search: %s", exc)
        raise HTTPException(status_code=503, detail="Qdrant unavailable") from exc
    except UnexpectedResponse as exc:
        # Qdrant answered with a 5xx: it is up but unable to serve the request.
        # A 4xx is a request problem, so it is not mapped to 503.
        if exc.status_code is not None and exc.status_code >= 500:
            logger.warning("Qdrant answered HTTP %s during search: %s", exc.status_code, exc)
            raise HTTPException(status_code=503, detail="Qdrant unavailable") from exc
        raise

    logger.info(
        "RAG search: q=%r user=%s top_k=%d score_threshold=%.2f rerank=%s → %d result(s)",
        q, user, top_k, score_threshold, rerank, len(results),
    )
    return {
        "query": q,
        "user": user,
        "scope": scope_echo,
        "max_hits_per_source": effective_cap,
        "reranked": reranked,
        "good_hits": good_hits,
        "results": results,
    }


def _count_notebook_items(qdrant_client, collection_name: str, project_id: str) -> int | None:
    """
    Return the number of items of one project, counted in Qdrant.

    An item is one distinct source_path value whose points carry this project_id. A notebook's
    managed files are 'ragnart://<project id>/...' keys and exist only in Qdrant, so the queue
    database cannot count them. The exact facet returns each distinct value with its point count.
    A value with count 0 is left over from deleted points, so it is not an item.

    Returns None when Qdrant cannot answer. The caller then reports the count as unknown.
    Runs in a worker thread (asyncio.to_thread), because the Qdrant client is synchronous.
    """
    try:
        response = qdrant_client.facet(
            collection_name=collection_name,
            key=FIELD_SOURCE_PATH,
            facet_filter=Filter(
                must=[FieldCondition(key=FIELD_PROJECT_ID, match=MatchValue(value=project_id))]
            ),
            limit=_ITEM_COUNT_FACET_LIMIT,
            exact=True,
            timeout=_ITEM_COUNT_TIMEOUT_S,
        )
    except (ResponseHandlingException, UnexpectedResponse) as exc:
        # ResponseHandlingException covers transport failures, including timeouts. UnexpectedResponse
        # covers any HTTP error. Either way the listing still answers 200, with the count unknown.
        logger.warning("Qdrant could not count the items of project %s; item_count is null: %s", project_id, exc)
        return None
    return sum(1 for hit in response.hits if hit.count > 0)


@app.get("/v1/projects")
async def projects(caller: Caller = Depends(authenticated_caller), user: str | None = Query(None)):
    """
    List the RAGNART projects plus the reserved `global` row.

    Each entry has id, path, name, owner, source_id (the project's home source), tags
    and item_count. The projects and tags come from the store. Both the registry
    store and the queue database must be open, or the endpoint answers 503.

    item_count of `global` is the number of completed items in the queue database
    (rag_state.db). item_count of every other project is the number of distinct items
    in Qdrant whose project_id is that project. A notebook's managed files live only in
    Qdrant, so the queue database cannot count them. It is null when Qdrant cannot
    answer; the endpoint still answers 200.

    `global` has no path and is always listed. Other projects are listed only
    when their owner is `user` or the shared owner (shared.owner, when it is set); with no `user`, every project is
    listed. Order: `global` first, then by path.

    Plain `async def` on purpose: the Qdrant calls are blocking, so each one runs in a
    worker thread via asyncio.to_thread. The SQLite reads stay on the event loop thread.
    """
    store_db = _require_store_db()
    state_db = _require_state_db()
    # Since v0.4a every rag_state row is `global`, so this is the global count only.
    global_item_count = state_db.item_counts_by_project().get(GLOBAL_PROJECT_ID, 0)

    shared = getattr(app.state, "shared_owner", None)
    visible_owners = {user, shared} if shared else {user}
    visible = [
        p for p in store_db.list_projects()
        if user is None
        or p["id"] == GLOBAL_PROJECT_ID
        or p["owner"] in visible_owners
    ]
    visible.sort(key=lambda p: (p["id"] != GLOBAL_PROJECT_ID, p["path"] or ""))

    entries = []
    for p in visible:
        if p["id"] == GLOBAL_PROJECT_ID:
            item_count = global_item_count
        else:
            item_count = await asyncio.to_thread(
                _count_notebook_items, app.state.qdrant_client, app.state.collection_name, p["id"]
            )
        entries.append({
            "id": p["id"],
            "path": p["path"],
            "name": p["name"],
            "owner": p["owner"],
            "source_id": p["home_source_id"],
            "tags": store_db.project_tags(p["id"]),
            "item_count": item_count,
        })
    return {"projects": entries}


@app.get("/v1/info")
async def info(caller: Caller = Depends(authenticated_caller)):
    """
    Describe this registry: its name, its pipeline and models, its retrieval version, its relevance threshold
    and its source catalogue. `min_relevance` is null when rag.rerank.min_relevance is not configured (the
    search then counts no hit as good). `sources` lists each catalogue source with its connector and whether it
    can hold projects, which is what a client needs to build a valid `source:` or path scope.
    """
    rerank_cfg = app.state.rag_cfg.get("rerank", {})
    return {
        "registry": _config["registry"]["name"],
        "pipeline_version": CURRENT_PIPELINE_VERSION,
        "embedding_model": app.state.rag_cfg["embedding_model"],
        "reranker_model": rerank_cfg.get("model"),
        "retrieval_version": RETRIEVAL_VERSION_R1,
        "min_relevance": rerank_cfg.get("min_relevance"),
        "sources": [
            {"id": source_id, "connector": entry["connector"], "projects": entry["projects"]}
            for source_id, entry in app.state.catalogue.items()
        ],
    }


def _qdrant_healthy(qdrant_url: str) -> bool:
    """Return True only if Qdrant's /healthz answers HTTP 200 within the timeout.

    Any exception (connection refused, timeout, DNS failure) counts as unhealthy.
    """
    try:
        response = httpx.get(f"{qdrant_url.rstrip('/')}/healthz", timeout=_HEALTH_TIMEOUT_S)
    except Exception:
        return False
    return response.status_code == 200


# Plain `def` on purpose: FastAPI runs it in a worker thread, so the blocking
# httpx call (bounded by _HEALTH_TIMEOUT_S) does not stall the event loop.
@app.get("/health")
def health():
    """Liveness probe; reports whether Qdrant's /healthz answers within 2 s."""
    qdrant_ok = _qdrant_healthy(app.state.rag_cfg["qdrant_url"])
    return {"status": "ok" if qdrant_ok else "degraded", "qdrant": qdrant_ok}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8100)
