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
A request whose item cannot be converted within the memory budget (UnprocessableError, D88) is recorded as
failed with an 'unprocessable:' error, counted apart from other failures, and logged at ERROR with its attempts.
A request is never run twice by this worker at the same time: each one is claimed (status 'processing') before it
runs. A request that fails on a transient error (a timeout or a dropped connection to Ollama or Qdrant) is put back to
'received' once instead of failed, with interrupted_count up by one; its old points are untouched. A failure with an
empty message is recorded by its exception type.

main() owns the conversion supervisor (ragnart/conversion.py, D88): it starts the conversion children only after
the lock is taken, and stops them on every exit path of the drain. Each drain worker has its own child slot.
At the end of a run main() logs the outcome counts (completed, ignored, failed, unprocessable, requeued).
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import FilterSelector

from ragnart.cli import open_store
from ragnart.collection import alias_name, check_alias, get_client
from ragnart.config import load_config
from ragnart.conversion import (
    DEFAULT_SPLIT_MIN_PAGES,
    ConversionContext,
    ConversionSupervisor,
    UnprocessableError,
    conversion_settings,
)
from ragnart.ingest import PartSpool, ingest_content, item_filter
from ragnart.lock import acquire_or_exit, lock_path_from_config
from ragnart.parts_spool import read_manifest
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

# The one-MiB unit used in log lines about the memory budget.
_MIB = 1024 * 1024


@dataclass(frozen=True)
class _Outcome:
    """
    How one claimed request ended: its status ('completed', 'ignored', 'failed' or 'requeued'), and whether it was
    unprocessable.
    """

    status: str
    unprocessable: bool = False


@dataclass
class RunCounts:
    """
    What a run did. Each request is counted once, in one of four buckets: completed, ignored, failed, or
    unprocessable (a failure of an item that cannot be converted within the budget; it is not in failed).
    unprocessable_items names (source_id, key) of each unprocessable request, in the order they ended.
    """

    completed: int = 0
    ignored: int = 0
    failed: int = 0
    requeued: int = 0
    unprocessable_items: list[tuple[str, str]] = field(default_factory=list)

    @property
    def unprocessable(self) -> int:
        return len(self.unprocessable_items)

    @property
    def processed(self) -> int:
        return self.completed + self.ignored + self.failed + self.unprocessable + self.requeued

    def record(self, source_id: str, key: str, outcome: _Outcome) -> None:
        if outcome.unprocessable:
            self.unprocessable_items.append((source_id, key))
        elif outcome.status == "completed":
            self.completed += 1
        elif outcome.status == "ignored":
            self.ignored += 1
        elif outcome.status == "requeued":
            self.requeued += 1
        else:
            self.failed += 1

    def add(self, other: "RunCounts") -> None:
        self.completed += other.completed
        self.ignored += other.ignored
        self.failed += other.failed
        self.requeued += other.requeued
        self.unprocessable_items.extend(other.unprocessable_items)


# ---------------------------------------------------------------------------
# One kind of request each
# ---------------------------------------------------------------------------

async def _apply_upsert(
    row: dict, source: dict, rag_cfg: dict, qdrant_client: QdrantClient, collection_name: str,
    image_description_url: str | None = None, conversion: ConversionContext | None = None,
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
        # While the request may still be requeued, a picture the vision server could not describe (unreachable or
        # timed out) requeues the item instead of indexing it without that description. The same count and limit as
        # every transient error (_apply_request).
        retry_unavailable_descriptions=(row.get("interrupted_count") or 0) < MAX_TRANSIENT_REQUEUES,
    )
    if row["spool_path"] is not None and Path(row["spool_path"]).is_dir():
        # A multi-part upsert (D91): its spool is a folder, with the parts and a manifest that names each part's type and URI.
        parts = [
            PartSpool(
                spool_path=str(Path(row["spool_path"]) / entry["file"]),
                file_type=entry["file_type"],
                part_uri=entry["part_uri"],
                title=entry.get("title"),
            )
            for entry in read_manifest(row["spool_path"])
        ]
        result = await ingest_content(
            **common,
            parts=parts,
            parts_dir=row["spool_path"],
            conversion=conversion,
        )
    elif row["spool_path"] is not None:
        result = await ingest_content(
            **common,
            spool_path=row["spool_path"],
            file_type=row["file_type"],
            conversion=conversion,
        )
    else:
        # Text needs no conversion; the context is passed anyway, and ingest_content does not use it for text.
        result = await ingest_content(**common, text=row["text"], conversion=conversion)

    fields = {
        "status": result.status,
        "chunk_count": result.chunk_count,
        "content_hash": result.content_hash,
        "pipeline_version": result.pipeline_version,
        # The .url target check (D92): None for every item the check does not apply to.
        "target_modified_at": result.target_modified_at,
        "target_version": result.target_version,
        "changed": None if result.changed is None else int(result.changed),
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


def _error_text(error: Exception) -> str:
    """The recorded text of an error: its message, prefixed by its type when the message is empty or says nothing."""
    message = str(error)
    return (message if message else type(error).__name__)[:MAX_ERROR_CHARS]


def _fail_request(store: StoreDB, request_id: str, error: Exception) -> str:
    """Record a request as failed with its error, cut to MAX_ERROR_CHARS. Returns the recorded text."""
    error_text = _error_text(error)
    store.update_intake(request_id, status="failed", error=error_text)
    return error_text


# A request that hits one of these is requeued once instead of failed: they are service hiccups (a busy Ollama, a busy
# Qdrant), not faults of the item. Matched by class name in the exception's MRO, so neither httpx nor qdrant_client has
# to be imported here.
_TRANSIENT_ERROR_NAMES = frozenset({
    "TimeoutException", "ReadTimeout", "WriteTimeout", "ConnectTimeout", "PoolTimeout",
    "ConnectError", "RemoteProtocolError", "TimeoutError",
    # A .url target's fetch failed for a reason that may pass (ragnart/url_fetch.py), raised here or in a conversion child.
    "FetchTransientError",
    # The vision server could not be reached or timed out for a picture of the item (ragnart/ingest.py); raised by
    # ingest_content only while the request may still be requeued, so the last attempt indexes the item as D86 says.
    "DescriptionUnavailableError",
})
# Qdrant's client wraps an HTTP 408 or 503 in UnexpectedResponse / ResponseHandlingException; the status is in its text.
_TRANSIENT_STATUS_MARKERS = ("408 (Request Timeout)", "503 (Service Unavailable)")
# How often a request may be requeued for a transient error before it fails.
MAX_TRANSIENT_REQUEUES = 1


def _is_transient(error: BaseException) -> bool:
    """
    True when the error, or one it was raised from, is a timeout or a dropped connection to a service.

    A ConversionError (D88) carries the child's exception class name in type_name, so a transient error raised inside a
    conversion child is matched by that name as well.
    """
    seen: list[BaseException] = []
    current: BaseException | None = error
    while current is not None and all(current is not item for item in seen):
        seen.append(current)
        if any(cls.__name__ in _TRANSIENT_ERROR_NAMES for cls in type(current).__mro__):
            return True
        if getattr(current, "type_name", None) in _TRANSIENT_ERROR_NAMES:
            return True
        if any(marker in str(current) for marker in _TRANSIENT_STATUS_MARKERS):
            return True
        current = current.__cause__ if current.__cause__ is not None else current.__context__
    return False


def _remove_spool(spool: Path) -> None:
    """Remove a request's spool: one file, or for a multi-part upsert (D91) the folder of its parts and manifest."""
    if spool.is_dir():
        shutil.rmtree(spool, ignore_errors=True)
    else:
        spool.unlink(missing_ok=True)


async def _process_row(
    row: dict, store: StoreDB, rag_cfg: dict, qdrant_client: QdrantClient, collection_name: str,
    image_description_url: str | None = None, conversion: ConversionContext | None = None,
) -> _Outcome:
    """
    Apply one claimed request, record its outcome, and return that outcome.

    A request whose source is not registered fails at once. A failure keeps the spool file, so the
    bytes can be inspected. A completed or ignored upload has its spool file removed, because the
    intake row is then the only record the registry needs.

    An UnprocessableError (D88) is logged at ERROR with its attempts, and recorded as failed through the same
    tail as any other failure. The outcome says it was unprocessable, so the run summary counts it apart.
    """
    request_id = row["id"]
    source = store.source_by_id(row["source_id"])
    if source is None:
        _fail_request(store, request_id, ValueError("unknown source"))
        logger.error("intake request=%s source=%s unknown: failed", request_id, row["source_id"])
        return _Outcome("failed")

    kind = row["kind"]
    try:
        if kind == "upsert":
            fields = await _apply_upsert(
                row, source, rag_cfg, qdrant_client, collection_name, image_description_url, conversion,
            )
        elif kind == "delete":
            fields = _apply_delete(row, source, qdrant_client, collection_name)
        elif kind == "change_key":
            fields = _apply_change_key(row, source, qdrant_client, collection_name)
        elif kind == "change_metadata":
            fields = _apply_change_metadata(row, source, qdrant_client, collection_name)
        else:
            raise ValueError(f"unknown request kind {kind!r}")
    except UnprocessableError as exc:
        logger.error("intake UNPROCESSABLE request=%s source=%s %s", request_id, source["id"], exc.log_line())
        _fail_request(store, request_id, exc)
        return _Outcome("failed", unprocessable=True)
    except Exception as exc:
        requeues = row.get("interrupted_count") or 0
        if _is_transient(exc) and requeues < MAX_TRANSIENT_REQUEUES:
            # A service hiccup: the request goes back to the queue, its old points untouched (they are replaced only
            # on success). The count lives in interrupted_count, so a request requeued and then interrupted still
            # reaches the interrupted-twice limit.
            error_text = _error_text(exc)
            store.requeue_intake(request_id, error=f"requeued after a transient error: {error_text}")
            logger.warning(
                "intake request=%s source=%s kind=%s key=%s requeued after a transient error: %s",
                request_id, source["id"], kind, row["key"], error_text,
            )
            return _Outcome("requeued")
        # The request failed. Its error is recorded and the loop carries on with the next request.
        error_text = _fail_request(store, request_id, exc)
        logger.error(
            "intake request=%s source=%s kind=%s key=%s failed: %s",
            request_id, source["id"], kind, row["key"], error_text,
        )
        return _Outcome("failed")

    store.update_intake(request_id, **fields)

    # Only a terminal success or refusal removes the spool file. A failed upload keeps it for diagnosis.
    if row["spool_path"] is not None and fields["status"] in ("completed", "ignored"):
        _remove_spool(Path(row["spool_path"]))

    outcome = _outcome_text(fields)
    logger.info(
        "intake request=%s source=%s kind=%s key=%s outcome=%s",
        request_id, source["id"], kind, row["key"], outcome,
    )
    return _Outcome(fields["status"])


async def _drain_worker(
    store: StoreDB, rag_cfg: dict, qdrant_client: QdrantClient, collection_name: str,
    image_description_url: str | None = None, conversion: ConversionContext | None = None,
) -> RunCounts:
    """
    One worker of the pool: claim and apply requests until next_intake() finds none. Returns its counts.

    Why a worker may stop at the first None: next_intake() skips only requests held back by an EARLIER
    request that is still received or processing. The last worker to stop sees no 'processing' row
    (each worker finishes its own request before it claims again), and the oldest 'received' row is
    never held back. So if that last claim finds nothing, nothing is waiting. No worker needs to poll.
    """
    counts = RunCounts()
    while (row := store.next_intake()) is not None:
        outcome = await _process_row(
            row, store, rag_cfg, qdrant_client, collection_name, image_description_url, conversion,
        )
        counts.record(row["source_id"], row["key"], outcome)
    return counts


async def drain_intake(
    store: StoreDB,
    rag_cfg: dict,
    qdrant_client: QdrantClient,
    collection_name: str,
    workers: int = DEFAULT_WORKERS,
    image_description_url: str | None = None,
    conversion_supervisor: ConversionSupervisor | None = None,
    split_min_pages: int = DEFAULT_SPLIT_MIN_PAGES,
) -> RunCounts:
    """
    Process every waiting request with a pool of `workers` workers. Returns the counts of what they did.

    With a conversion_supervisor, worker i converts in child slot i (ConversionContext, D88), with split_min_pages as
    the window floor. Without one, every type is parsed in process (the tests and the tools).

    The workers are asyncio tasks in one TaskGroup. If one of them raises (a store error, say), the
    group cancels the others, and the error propagates. A request a cancelled worker had claimed stays
    'processing' until the next run resets it (main() does, under the lock).

    The lock is taken by main(), not here, so this function can be run on a store and a client
    that a test supplies. Requests are claimed one at a time by next_intake(), so a request is
    recorded before it runs.
    """
    if workers < 1:
        raise ValueError(f"the worker pool needs at least one worker, not {workers}")

    def conversion_for(slot_index: int) -> ConversionContext | None:
        if conversion_supervisor is None:
            return None
        return ConversionContext(conversion_supervisor, slot_index, split_min_pages)

    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(
                _drain_worker(
                    store, rag_cfg, qdrant_client, collection_name, image_description_url, conversion_for(slot_index),
                )
            )
            for slot_index in range(workers)
        ]
    total = RunCounts()
    for task in tasks:
        total.add(task.result())
    return total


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

    The conversion supervisor is built and started only after the lock, the store and Qdrant are open, so a
    refused run starts no conversion child. It is stopped on every exit path of the drain.
    """
    args = _parse_args(argv)
    config = load_config(args.config)
    # Refuse a configuration naming another embedding pipeline, before anything is locked or written.
    check_pipeline_model(config)
    # Refuse a bad rag.conversion value before anything is locked or written, as for the pipeline check.
    memory_fraction, timeout_s, split_min_pages = conversion_settings(config["rag"])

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
        reset_count, unprocessable_count = store.reset_processing_intake()
        if reset_count > 0:
            logger.warning("intake: %d request(s) left processing by an interrupted run set back to received",
                           reset_count)
        if unprocessable_count > 0:
            logger.error("intake: %d request(s) interrupted twice were set to failed as unprocessable",
                         unprocessable_count)

        qdrant_client = get_client(rag_cfg["qdrant_url"])
        # Refuse a reachable Qdrant that lacks this registry's alias. Nothing creates it here.
        check_alias(qdrant_client, collection_name, rag_cfg["qdrant_collection"])

        supervisor = ConversionSupervisor(
            workers=args.workers, memory_fraction=memory_fraction, timeout_s=timeout_s,
        )
        logger.info(
            "conversion budget %.0f MB (%.2f of host memory), %d worker(s), timeout %.0f s, split windows of at least %d pages",
            supervisor.budget_bytes / _MIB, memory_fraction, args.workers, timeout_s, split_min_pages,
        )
        supervisor.start()
        try:
            counts = asyncio.run(
                drain_intake(
                    store, rag_cfg, qdrant_client, collection_name, workers=args.workers,
                    image_description_url=(config.get("image_description") or {}).get("server_url"),
                    conversion_supervisor=supervisor, split_min_pages=split_min_pages,
                )
            )
        finally:
            supervisor.stop()
    finally:
        store.close()

    logger.info("intake queue empty: %d request(s) processed", counts.processed)
    logger.info(
        "intake run summary: completed=%d ignored=%d failed=%d unprocessable=%d requeued=%d",
        counts.completed, counts.ignored, counts.failed, counts.unprocessable, counts.requeued,
    )
    for source_id, key in counts.unprocessable_items:
        logger.info("intake run summary: unprocessable %s %s", source_id, key)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
    sys.exit(main(sys.argv[1:]))
