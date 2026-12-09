"""
Registry intake worker (v0.3 session B1): applies the requests that endpoint sources sent to the ingestion API.

The ingestion API (ragnart/ingest_api.py) only records a request: one row in the intake table of the
store, with status 'received', and for bytes a spool file. This worker does the work later.

Run:
    python -m ragnart.intake_worker

Exit status:
    0    the intake queue is empty (every request processed, or none waiting).
    75   EXIT_LOCK_HELD: another writer holds the ingestion lock. Nothing is read or changed.

Per request, oldest first, one at a time:
    upsert           bytes:  ingest_content(spool_path)  ->  completed | ignored | failed
                     text:   ingest_content(text)        ->  completed | ignored | failed
    delete           remove the points of (source_id, key)                        ->  completed
    change_key       rewrite source_path and file_name on the points of
                     (source_id, old key). Nothing is re-embedded. A new key that
                     already has points is refused, nothing changes.              ->  completed | failed
    change_metadata  set the owner or project_id on the points of (source_id, key) ->  completed

A pool of DEFAULT_WORKERS workers drains the queue (drain_intake). Each worker claims a request with
StoreDB.next_intake(), which never hands out a request while an earlier request of the same item
(same source, same key or new_key) is still received or processing. So requests for one item run
strictly in order, and requests for different items run in parallel.

The workers are asyncio tasks on ONE event-loop thread, not threads. Every store call (claim,
status update, source lookup) therefore runs on that thread, and the single SQLite connection of
StoreDB is never shared across threads. Only the parse and hash steps run in worker threads
(asyncio.to_thread), and they never touch the store. No lock is needed between the workers.

A request that raises is recorded as failed with its error, and the worker moves on to the next one.
A request is never run twice by this worker: each one is claimed (status 'processing') before it runs.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import FilterSelector

from ragnart.cli import open_store
from ragnart.collection import alias_name, check_alias, get_client
from ragnart.config import load_config
from ragnart.ingest import ingest_content, item_filter
from ragnart.lock import acquire_or_exit, lock_path_from_config
from ragnart.schema import check_pipeline_model
from ragnart.store import StoreDB
from ragnart.schema import (
    FIELD_FILE_NAME,
    FIELD_OWNER,
    FIELD_PROJECT_ID,
    FIELD_SOURCE_PATH,
    GLOBAL_PROJECT_ID,
)

logger = logging.getLogger(__name__)

# The longest error text kept on a failed request. The column is for diagnosis, not a log.
MAX_ERROR_CHARS = 500

# How many requests the queue drains at once. main() takes --workers to change it.
DEFAULT_WORKERS = 3

# The fields a change_metadata request may set. This must match the check in ragnart/ingest_api.py,
# which is the one that refuses other names at the door. The worker checks again, because it runs
# the change, and a row written by other code must not change more than the API allows.
CHANGEABLE_FIELDS = frozenset({FIELD_OWNER, FIELD_PROJECT_ID})


# ---------------------------------------------------------------------------
# One kind of request each
# ---------------------------------------------------------------------------

async def _apply_upsert(
    row: dict, source: dict, rag_cfg: dict, qdrant_client: QdrantClient, collection_name: str,
    image_description_url: str | None = None,
) -> dict:
    """
    Ingest one upsert request. Returns the intake fields to record.

    A bytes request names a spool file, and a text request carries its text in the row. The
    chat metadata, if any, travels in the row's metadata. The item's modification time, if the
    endpoint sent one, travels in the row's modified_at.

    Each per-item field falls back to the source's own setting when the request did not send it:
      owner       the row's owner (sent by a source with no fixed owner), else the source's owner;
      tag         the row's tag, else '' (no tag);
      project_id  the row's project_id, else 'global'.
    The connector is the source's, so ingest_content knows whether the item is a file or a session.
    """
    common = dict(
        source_id=source["id"],
        key=row["key"],
        owner=row["owner"] or source["owner"],
        rag_cfg=rag_cfg,
        qdrant_client=qdrant_client,
        collection_name=collection_name,
        connector=source["connector"],
        tag=row["tag"] or "",
        project_id=row["project_id"] or GLOBAL_PROJECT_ID,
        chat_meta=row["metadata"],
        modified_at=row["modified_at"],
        image_description_url=image_description_url,
    )
    if row["spool_path"] is not None:
        result = await ingest_content(
            **common,
            spool_path=row["spool_path"],
            file_type=row["file_type"],
        )
    else:
        result = await ingest_content(**common, text=row["text"])

    fields = {
        "status": result.status,
        "chunk_count": result.chunk_count,
        "content_hash": result.content_hash,
        "pipeline_version": result.pipeline_version,
    }
    if result.status == "ignored":
        fields["admission_reason"] = result.reason
    return fields


def _apply_delete(row: dict, source: dict, qdrant_client: QdrantClient, collection_name: str) -> dict:
    """Delete the points of one item of this source. Points of other sources with the same key are not touched."""
    qdrant_client.delete(
        collection_name=collection_name,
        points_selector=FilterSelector(filter=item_filter(source["id"], row["key"])),
        wait=True,
    )
    return {"status": "completed"}


def _apply_change_key(row: dict, source: dict, qdrant_client: QdrantClient, collection_name: str) -> dict:
    """
    Move one item to its new key by rewriting its points' key fields. The vectors are kept, so nothing
    is re-embedded and the point ids do not change.

    file_name follows the key, because the key's last part is the name shown on hits.

    A move onto a key that already has points of this source would merge two items into one, so it is
    refused before anything is changed. The count is exact, so a single point is enough to refuse.
    """
    new_key = row["new_key"]
    if not new_key:
        raise ValueError("change_key request has no new_key")
    existing = qdrant_client.count(
        collection_name=collection_name,
        count_filter=item_filter(source["id"], new_key),
        exact=True,
    ).count
    if existing > 0:
        raise ValueError("target key already has points")
    qdrant_client.set_payload(
        collection_name=collection_name,
        payload={
            FIELD_SOURCE_PATH: new_key,
            FIELD_FILE_NAME: new_key.rsplit("/", 1)[-1],
        },
        points=item_filter(source["id"], row["key"]),
        wait=True,
    )
    return {"status": "completed"}


def _apply_change_metadata(row: dict, source: dict, qdrant_client: QdrantClient, collection_name: str) -> dict:
    """Set the given metadata fields (owner, project_id; see CHANGEABLE_FIELDS) on the points of one item of this source."""
    metadata = row["metadata"] or {}
    if not metadata:
        raise ValueError("change_metadata request has no metadata")
    unknown = set(metadata) - CHANGEABLE_FIELDS
    if unknown:
        raise ValueError(f"metadata field(s) not changeable in this version: {sorted(unknown)}")
    if FIELD_OWNER in metadata and not isinstance(metadata[FIELD_OWNER], str):
        raise ValueError("owner must be a string")
    qdrant_client.set_payload(
        collection_name=collection_name,
        payload=metadata,
        points=item_filter(source["id"], row["key"]),
        wait=True,
    )
    return {"status": "completed"}


# ---------------------------------------------------------------------------
# The loop
# ---------------------------------------------------------------------------

def _outcome_text(fields: dict) -> str:
    """One short phrase for the log line, from the fields recorded for a request."""
    status = fields["status"]
    if status == "completed" and "chunk_count" in fields:
        return f"completed chunks={fields['chunk_count']}"
    if status == "ignored":
        return f"ignored: {fields['admission_reason']}"
    return status


async def _process_row(
    row: dict, store: StoreDB, rag_cfg: dict, qdrant_client: QdrantClient, collection_name: str,
    image_description_url: str | None = None,
) -> str:
    """
    Apply one claimed request and record its outcome. Returns the outcome text for the log.

    A request whose source is not registered fails at once. A failure keeps the spool file, so the
    bytes can be inspected. A completed or ignored upload has its spool file removed, because the
    intake row is then the only record the registry needs.
    """
    request_id = row["id"]
    source = store.source_by_id(row["source_id"])
    if source is None:
        store.update_intake(request_id, status="failed", error="unknown source")
        logger.error("intake request=%s source=%s unknown: failed", request_id, row["source_id"])
        return "failed: unknown source"

    kind = row["kind"]
    try:
        if kind == "upsert":
            fields = await _apply_upsert(row, source, rag_cfg, qdrant_client, collection_name, image_description_url)
        elif kind == "delete":
            fields = _apply_delete(row, source, qdrant_client, collection_name)
        elif kind == "change_key":
            fields = _apply_change_key(row, source, qdrant_client, collection_name)
        elif kind == "change_metadata":
            fields = _apply_change_metadata(row, source, qdrant_client, collection_name)
        else:
            raise ValueError(f"unknown request kind {kind!r}")
    except Exception as exc:
        # The request failed. Its error is recorded and the loop carries on with the next request.
        error_text = str(exc)[:MAX_ERROR_CHARS]
        store.update_intake(request_id, status="failed", error=error_text)
        logger.error(
            "intake request=%s source=%s kind=%s key=%s failed: %s",
            request_id, source["id"], kind, row["key"], error_text,
        )
        return f"failed: {error_text}"

    store.update_intake(request_id, **fields)

    # Only a terminal success or refusal removes the spool file. A failed upload keeps it for diagnosis.
    if row["spool_path"] is not None and fields["status"] in ("completed", "ignored"):
        Path(row["spool_path"]).unlink(missing_ok=True)

    outcome = _outcome_text(fields)
    logger.info(
        "intake request=%s source=%s kind=%s key=%s outcome=%s",
        request_id, source["id"], kind, row["key"], outcome,
    )
    return outcome


async def _drain_worker(
    store: StoreDB, rag_cfg: dict, qdrant_client: QdrantClient, collection_name: str,
    image_description_url: str | None = None,
) -> int:
    """
    One worker of the pool: claim and apply requests until next_intake() finds none. Returns its count.

    Why a worker may stop at the first None: next_intake() skips only requests held back by an EARLIER
    request that is still received or processing. The last worker to stop sees no 'processing' row
    (each worker finishes its own request before it claims again), and the oldest 'received' row is
    never held back. So if that last claim finds nothing, nothing is waiting. No worker needs to poll.
    """
    processed = 0
    while (row := store.next_intake()) is not None:
        await _process_row(row, store, rag_cfg, qdrant_client, collection_name, image_description_url)
        processed += 1
    return processed


async def drain_intake(
    store: StoreDB,
    rag_cfg: dict,
    qdrant_client: QdrantClient,
    collection_name: str,
    workers: int = DEFAULT_WORKERS,
    image_description_url: str | None = None,
) -> int:
    """
    Process every waiting request with a pool of `workers` workers. Returns how many were processed.

    The workers are asyncio tasks in one TaskGroup. If one of them raises (a store error, say), the
    group cancels the others, and the error propagates. A request a cancelled worker had claimed stays
    'processing' until the next run resets it (main() does, under the lock).

    The lock is taken by main(), not here, so this function can be run on a store and a client
    that a test supplies. Requests are claimed one at a time by next_intake(), so a request is
    recorded before it runs.
    """
    if workers < 1:
        raise ValueError(f"the worker pool needs at least one worker, not {workers}")
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(_drain_worker(store, rag_cfg, qdrant_client, collection_name, image_description_url))
            for _ in range(workers)
        ]
    return sum(task.result() for task in tasks)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Read the command line: --workers, the size of the drain pool (default DEFAULT_WORKERS)."""
    parser = argparse.ArgumentParser(description="Apply the waiting ingestion-API requests to the index.")
    parser.add_argument(
        "--workers", type=int, default=DEFAULT_WORKERS,
        help=f"how many requests are applied at once (default {DEFAULT_WORKERS}); requests for one item stay in order",
    )
    # The configuration file. Without it, the RAGNART_CONFIG environment variable names it (see ragnart/config.py).
    parser.add_argument("--config", metavar="PATH", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    # An argument list of None means "no flags". The command-line entry point passes sys.argv[1:]
    # explicitly, so a caller that imports main() (a test, say) never parses its own process arguments.
    return parser.parse_args([] if argv is None else argv)


def main(argv: list[str] | None = None) -> int:
    """
    Take the ingestion lock, then apply the waiting intake requests. Returns the process exit status.

    The lock is taken before the store or Qdrant is opened, so a refused run touches nothing. On
    contention acquire_or_exit exits the process with EXIT_LOCK_HELD (75) and names the holder.
    """
    args = _parse_args(argv)
    config = load_config(args.config)
    # Refuse a configuration naming another embedding pipeline, before anything is locked or written.
    check_pipeline_model(config)

    # The returned fd is kept in a named variable so the lock stays for the whole process lifetime.
    _lock_fd = acquire_or_exit(lock_path_from_config(config))  # noqa: F841

    rag_cfg = config["rag"]
    registry_name = config["registry"]["name"]
    # The alias every write goes through: <registry>--documents, pointing at rag.qdrant_collection.
    collection_name = alias_name(registry_name)
    store = open_store(config)
    try:
        # Refuse a store that belongs to another registry; the first writer stores this name.
        store.check_or_set_identity(registry_name)

        # Crash recovery. A run that died mid-request left its row 'processing', and no later run would
        # claim it again. The lock is held, so no other worker is running and every such row is an orphan.
        reset_count = store.reset_processing_intake()
        if reset_count > 0:
            logger.warning("intake: %d request(s) left processing by an interrupted run set back to received",
                           reset_count)

        qdrant_client = get_client(rag_cfg["qdrant_url"])
        # Refuse a reachable Qdrant that lacks this registry's alias. Nothing creates it here.
        check_alias(qdrant_client, collection_name, rag_cfg["qdrant_collection"])
        processed = asyncio.run(
            drain_intake(
                store, rag_cfg, qdrant_client, collection_name, workers=args.workers,
                image_description_url=(config.get("image_description") or {}).get("server_url"),
            )
        )
    finally:
        store.close()

    logger.info("intake queue empty: %d request(s) processed", processed)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    sys.exit(main(sys.argv[1:]))
