"""
Qdrant collection configuration — single source of truth.

All code that opens or queries a registrar's points imports constants and helpers from here. No vector
dimensions or distance metrics are hardcoded anywhere else. Collection names are never hardcoded: the
registrar's alias (alias_name()) comes from the configuration and is passed in by the caller, and the
physical collection name comes from rag.qdrant_collection.
"""

from __future__ import annotations

import logging

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, Modifier, PayloadSchemaType, SparseVectorParams, VectorParams

from .schema import (
    FIELD_CONTENT_HASH,
    FIELD_FILE_TYPE,
    FIELD_INGESTED_AT,
    FIELD_MODIFIED_AT,
    FIELD_OWNER,
    FIELD_PIPELINE_VERSION,
    FIELD_PROJECT_ID,
    FIELD_SOURCE_ID,
    FIELD_SOURCE_PATH,
    FIELD_SOURCE_TYPE,
    SPARSE_VECTOR_NAME,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Collection constants
# ---------------------------------------------------------------------------

VECTOR_SIZE = 1024         # bge-m3 output dimension (same as mxbai-embed-large)
DISTANCE = Distance.COSINE

# Payload fields that get a KEYWORD index (exact-match filters).
_KEYWORD_INDEX_FIELDS = (
    FIELD_SOURCE_PATH,
    FIELD_PROJECT_ID,
    FIELD_OWNER,
    FIELD_SOURCE_TYPE,
    FIELD_FILE_TYPE,
    FIELD_CONTENT_HASH,
    # v0.3: every point carries its source and the pipeline version that wrote it.
    FIELD_SOURCE_ID,
    FIELD_PIPELINE_VERSION,
)

# Payload fields that get a DATETIME index (range filters).
_DATETIME_INDEX_FIELDS = (
    FIELD_MODIFIED_AT,
    FIELD_INGESTED_AT,
)

# Per-process cache of payload indexes already confirmed, as (collection name, field) pairs. Tracked
# per field (not one bool) so a collection that is only partly indexed still gets the missing indexes
# created on the next call. Keyed by collection too, because ensure_payload_indexes() can be pointed at
# any collection. Mirrors the _sparse_ready cache pattern in ingest.py.
_payload_indexes_ready: set[tuple[str, str]] = set()


# ---------------------------------------------------------------------------
# Client factory
# ---------------------------------------------------------------------------

def get_client(url: str, timeout: int = 60) -> QdrantClient:
    """Connect to a running Qdrant server.

    Default timeout is 60 seconds to handle index optimization on large batches.
    During heavy ingestion (e.g., 70K+ points), Qdrant may take >5 seconds to
    respond to delete/upsert requests while it optimizes indexes. Default httpx
    timeout (~5s) is too short; 60s covers normal operations. Pass a higher
    value for bulk-delete operations that may trigger longer re-indexing passes.
    """
    return QdrantClient(url=url, timeout=timeout)


# ---------------------------------------------------------------------------
# Collection lifecycle
# ---------------------------------------------------------------------------

def collection_exists(client: QdrantClient, name: str) -> bool:
    """Return True if `name` resolves to a real collection OR to a Qdrant alias.

    Qdrant aliases do not appear in get_collections(), so checking only that
    list reports False for a working alias. The registrar's alias is created by
    the one-time setup step (utils/rag_registrar_setup.py), which is why this check looks at both.
    """
    real_collections = {c.name for c in client.get_collections().collections}
    aliases = {a.alias_name for a in client.get_aliases().aliases}
    return name in real_collections or name in aliases


def collection_is_alias(client: QdrantClient, name: str) -> bool:
    """Return True if `name` is an alias and NOT itself a real collection.

    Used by destructive operations that must not act on an alias (for example,
    delete_collection() on an alias name would fail or hit the wrong target).
    """
    real_collections = {c.name for c in client.get_collections().collections}
    aliases = {a.alias_name for a in client.get_aliases().aliases}
    return name in aliases and name not in real_collections


def ensure_payload_indexes(client: QdrantClient, collection_name: str) -> None:
    """
    Ensure every field in _KEYWORD_INDEX_FIELDS and _DATETIME_INDEX_FIELDS has a payload index.

    `collection_name` is the physical collection to index: the setup tool passes the configured
    rag.qdrant_collection. Only utils/rag_registrar_setup.py calls this; a normal start never creates indexes.

    Why: ingestion and sync delete points via
    `Filter(must=[FieldCondition(key="source_path", match=MatchValue(...))])`,
    and the new metadata fields are used for exact-match and range filters.
    Without a payload index, Qdrant must linearly scan every point's payload
    to satisfy such a filter. At the corpus sizes this collection reaches
    (millions of points), that scan routinely exceeds the QdrantClient
    timeout (60s — see get_client()) and ingestion fails with
    "ResponseHandlingException: timed out" — see `docs/RAG-troubleshoot.md`
    §2.8 (Qdrant timeouts during ingestion or sync).

    Keyword fields are indexed with PayloadSchemaType.KEYWORD; datetime fields
    with PayloadSchemaType.DATETIME.

    Idempotent and cheap after the first call in a process: fields already in
    the module-level cache are skipped with no Qdrant round-trip. Otherwise the
    collection's live payload_schema is checked and only the missing fields
    are registered. Building an index over an existing large collection happens
    in the background on the Qdrant server; this call returns as soon as each
    index is registered.
    """
    # Work out which (field, schema) pairs are not yet confirmed in this process.
    wanted = [(field, PayloadSchemaType.KEYWORD) for field in _KEYWORD_INDEX_FIELDS]
    wanted += [(field, PayloadSchemaType.DATETIME) for field in _DATETIME_INDEX_FIELDS]
    missing = [
        (field, schema) for field, schema in wanted
        if (collection_name, field) not in _payload_indexes_ready
    ]
    if not missing:
        return

    try:
        info = client.get_collection(collection_name)
        existing = info.payload_schema or {}
    except Exception:
        return  # collection not created yet; nothing to index

    for field, field_schema in missing:
        if field in existing:
            # Already indexed on the server (possibly by an earlier process).
            _payload_indexes_ready.add((collection_name, field))
            continue
        logger.info(
            "Creating payload index on '%s' in '%s' (one-time; Qdrant builds it in the background)",
            field,
            collection_name,
        )
        client.create_payload_index(
            collection_name=collection_name,
            field_name=field,
            field_schema=field_schema,
        )
        _payload_indexes_ready.add((collection_name, field))


# ---------------------------------------------------------------------------
# Registrar alias (v0.4b, session S1)
# ---------------------------------------------------------------------------
# Every registrar reads and writes its points through an alias named after the registrar,
# <registrar>--documents, which points at the registrar's physical collection. The alias guards a
# writer against a qdrant_url that points at another registrar's Qdrant: the alias would not exist
# there, so the check refuses. The alias is created only by utils/rag_registrar_setup.py, never by a
# normal start.

# The suffix that turns a registrar name into its alias name.
_ALIAS_SUFFIX = "--documents"


class AliasError(RuntimeError):
    """The registrar's alias is missing, or it points at a collection other than the configured one."""


def alias_name(registrar_name: str) -> str:
    """Return the alias for a registrar: its name followed by '--documents', e.g. 'home--documents'."""
    return f"{registrar_name}{_ALIAS_SUFFIX}"


def check_alias(client: QdrantClient, alias: str, expected_physical: str) -> None:
    """
    Refuse a reachable Qdrant whose `alias` is missing or does not point at `expected_physical`.

    An unreachable Qdrant is tolerated: the check returns quietly and logs a warning, so the caller
    keeps its usual behaviour (the search service answers 503 until Qdrant is back). Only a Qdrant
    that answers, with the alias absent or aimed elsewhere, raises AliasError. This never creates
    the alias; creating it is the job of utils/rag_registrar_setup.py alone.
    """
    try:
        aliases = client.get_aliases().aliases
    except Exception as exc:
        # Qdrant did not answer. Not a configuration fault, so the start is not refused here.
        logger.warning("Qdrant not reachable; alias %s not checked: %s", alias, exc)
        return
    targets = {a.alias_name: a.collection_name for a in aliases}
    if alias not in targets:
        raise AliasError(
            f"alias {alias!r} does not exist in Qdrant: create it once with utils/rag_registrar_setup.py"
        )
    if targets[alias] != expected_physical:
        raise AliasError(
            f"alias {alias!r} points at collection {targets[alias]!r}, "
            f"but the configuration names {expected_physical!r} (rag.qdrant_collection)"
        )


def create_physical_collection(client: QdrantClient, collection_name: str) -> None:
    """
    Create an empty collection with the documents schema: dense 1024-dim plus the sparse vector space.

    Used only by utils/rag_registrar_setup.py, for a registrar whose physical collection does not
    exist yet.
    """
    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=DISTANCE),
        sparse_vectors_config={
            SPARSE_VECTOR_NAME: SparseVectorParams(modifier=Modifier.IDF)
        },
    )


def collection_has_sparse(client: QdrantClient, collection_name: str) -> bool:
    """Return True if the named collection (or alias) has the sparse_text vector space.

    Used by ingest.py and search.py to decide whether to compute and include sparse vectors.
    False while the collection has no sparse_text vector space; True once it has one.
    `collection_name` is the registrar's alias, passed in from the configuration.
    """
    try:
        info = client.get_collection(collection_name)
        sparse = getattr(info.config.params, "sparse_vectors", None)  # qdrant-client uses "sparse_vectors", not "sparse_vectors_config"
        return sparse is not None and SPARSE_VECTOR_NAME in sparse
    except Exception:
        return False
