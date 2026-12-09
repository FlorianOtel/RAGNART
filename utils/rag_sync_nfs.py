#!/usr/bin/env python3
"""
NAS ingestion run: scan the NAS-side sources and submit their changes to the ingestion API.

The NAS-side sources (nas, claude-linux-shared-nfs, opencode-k11) run on the registry's host. Since v0.3 session B2 they
write nothing to Qdrant. Every change goes to the registry as an ingestion API request (ragnart/sync_submit.py), through
one RegistryClient per source with that source's own secret. This script keeps the NAS side's own state DB (rag_state.db)
as the record of what it has submitted.

Phases, in this order, for every normal run:

  0. Startup. Take the NAS-ingestion lock (rag.nas_ingest.lock). Read the secret files, then check the registry: one
     authenticated GET per source. A failure here stops the run before anything is written (exit 2).
  1. Poll (ragnart/sync_poll.py). Record the registry's outcome for each row that an earlier run submitted.
  2. Scan. Every NFS root, the Claude Code transcripts and the OpenCode sessions. New and modified files are queued.
  3. Plan (ragnart/sync_plan_core.py build_sync_plan). Moves, tombstones, purges, projects and attachment.
  4. Reconcile (ragnart/sync_reconcile.py), once per source, after the scan. It compares the registry's listing with the
     local rows. Its resends are set pending here, so the submit below sends them in the same run.
  5. Submit (ragnart/sync_submit.py submit_plan). Projects, moves, purges, attachments, then every pending upsert.

The lock is rag.nas_ingest.lock, not rag.ingest_lock (the index lock of the intake worker and registry maintenance).
This script never resets 'processing' rows: each one means the registry has the request and has not reported yet.

--dry-run reads the live registry and writes nothing. It takes no lock. The scan, the poll and the reconcile run on private
copies of rag_state.db and store.db, and the only registry requests are GETs (status, listing, info). It prints the
plan, and for each source the poll, reconcile and submit counts and the listing time. It sends no POST, DELETE or PATCH.

--rebuild-from-registry repopulates an EMPTY rag_state.db from the registry's listings (ragnart/sync_reconcile.py
rebuild_from_registry), then stops. It sends nothing to the registry. The next normal run scans against the rebuilt rows.
--state-db <path> points the rebuild at another rag_state.db (a scratch copy to diff against the live one). It is
accepted only together with --rebuild-from-registry; any other use is a usage error (exit 2). A rebuild opens no store.

Refusals. The deletion phase is refused, and the run exits 1, when:
  - A source root could not be scanned this run (missing, or empty while the queue still holds rows under it).
    Nothing is moved or tombstoned.
  - The vanished completed rows would exceed rag.sync.max_delete_fraction of all completed rows. Pass
    --allow-mass-delete to proceed anyway.
  The reconcile orphan guard is separate. It refuses on the same fraction, but of one source's own completed rows,
  and it does not change the exit code. It is reported in the counts and the log.

Exit codes:
  0    success. A dry run exits 0 too, unless the registry could not list a source (then 2).
  1    deletion refused (skipped root or mass-delete guard). The scan's queue changes still stand.
  2    the registry could not be reached, or did not accept a source's secret, at startup. Nothing was written. Also a
       dry run whose listing or info failed, and a rebuild whose listing failed (a rebuild reads before it writes).
  3    refused before any unsafe write: an unusable rag.nas_ingest config or secret file, a NAS-side source with a
       fixed owner, a rebuild refused (rag_state.db not empty, or a crawl root not readable), or a plan step that
       found a state it cannot record.
  75   another writer holds rag.nas_ingest.lock (sysexits EX_TEMPFAIL, ragnart/lock.py EXIT_LOCK_HELD).

Usage (run from project root):
    python utils/rag_sync_nfs.py
    python utils/rag_sync_nfs.py --dry-run
    python utils/rag_sync_nfs.py --user <owner>
    python utils/rag_sync_nfs.py --allow-mass-delete
    python utils/rag_sync_nfs.py --rebuild-from-registry
    python utils/rag_sync_nfs.py --resubmit-older-only [--batch-size N]

--resubmit-older-only is the pipeline-version migration tick: it moves items on an older pipeline version to the
current one (ragnart/sync_reconcile.py resubmit_older_only). It runs reconcile rule (c) for each source and submits only the rows that rule re-queued: no scan, no poll, no other rule. Its cap is
--batch-size, else rag.nas_ingest.resubmit_batch_size. A cap of 0 sends nothing. Its lines are prefixed [migrate].
The wrapper scripts/ragnart-ingest-run.sh --resubmit-older-only takes the NAS lock for it and skips a busy lock.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

# Project root is one directory up from utils/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ragnart.config import ConfigError, load_config, store_db_path, state_db_path  # noqa: E402
from ragnart.endpoint_client import RegistryClient  # noqa: E402
from ragnart.lock import acquire_or_exit, nas_ingest_lock_path_from_config  # noqa: E402
from ragnart.catalogue import CONNECTOR_FILESYSTEM, single_source_id, source_id_for_key, source_ids  # noqa: E402
from ragnart.store import StoreDB  # noqa: E402
from ragnart.scanner import scan_claude_chats, scan_nfs_roots, scan_opencode_sessions  # noqa: E402
from ragnart.schema import DEFAULT_RESUBMIT_BATCH_SIZE  # noqa: E402
from ragnart.state import StateDB  # noqa: E402
from ragnart.sync_plan_core import SyncPlan, build_sync_plan, format_plan  # noqa: E402
from ragnart.sync_poll import poll_outstanding  # noqa: E402
from ragnart.sync_reconcile import present_keys, rebuild_from_registry, reconcile_source, resubmit_older_only  # noqa: E402
from ragnart.sync_submit import (  # noqa: E402
    REGISTRY_ERRORS,
    check_nas_sources_have_no_fixed_owner,
    submit_plan,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

# Exit codes. See the module docstring for their meaning. EXIT_LOCK_HELD (75) is imported from ragnart/lock.py.
EXIT_OK = 0
EXIT_DELETION_REFUSED = 1
EXIT_REGISTRY_UNAVAILABLE = 2
EXIT_REFUSED = 3

# The reconcile counts a dry run reports, always shown even when zero. They are the four rules (orphan, missing,
# version, drift) and the inconsistent-items count. The names are the dry-run ("would") keys of sync_reconcile.py,
# except missing_zero_chunks_skipped: it has no "would" form, because a dry run and a real run count it the same way.
# It counts completed rows with zero chunks that the registry cannot list, which are left alone and not resubmitted.
DRY_RUN_RECONCILE_KEYS = (
    "orphan_would_delete",
    "orphan_guard_tripped",
    "orphan_skipped_no_completed_rows",
    "missing_would_resubmit",
    "missing_zero_chunks_skipped",
    "version_would_resubmit",
    "version_deferred",
    "drift_would_fix",
    "inconsistent_items",
)


# ---------------------------------------------------------------------------
# Configuration and registry clients
# ---------------------------------------------------------------------------

def _nas_ingest_block(config: dict) -> dict:
    """The rag.nas_ingest block of ragnart.yaml. Raises ValueError when it is missing or not a mapping."""
    block = (config.get("rag") or {}).get("nas_ingest")
    if not isinstance(block, dict):
        raise ValueError("ragnart.yaml is missing the 'rag.nas_ingest' block.")
    return block


def build_clients(config: dict) -> dict[str, RegistryClient]:
    """
    Make one RegistryClient per NAS-side source, from rag.nas_ingest.

    Each client reads its source's secret file once, here. The secret is never logged or printed. A missing or empty
    secret file raises, and its message names the file, never its content.

    Raises:
        ValueError: registry_url is missing or empty, or a source has no secret path.
        OSError:    a secret file cannot be read.
    """
    block = _nas_ingest_block(config)
    registry_url = block.get("registry_url")
    if not isinstance(registry_url, str) or not registry_url:
        raise ValueError("ragnart.yaml rag.nas_ingest.registry_url must be a non-empty URL string.")
    secrets = block.get("secrets") or {}
    clients: dict[str, RegistryClient] = {}
    # One client per source of the catalogue: every source of config["sources"] is submitted for.
    for source_id in source_ids(config["sources"]):
        secret_path = secrets.get(source_id)
        if not secret_path:
            raise ValueError(f"ragnart.yaml rag.nas_ingest.secrets has no path for source '{source_id}'.")
        clients[source_id] = RegistryClient(registry_url, secret_path, source_id=source_id, agent="ragnart-nas-ingest")
    return clients


def resubmit_batch_size(config: dict) -> int:
    """
    rag.nas_ingest.resubmit_batch_size, default DEFAULT_RESUBMIT_BATCH_SIZE. 0 turns version re-submission off.
    Raises ValueError below 0.
    """
    value = _nas_ingest_block(config).get("resubmit_batch_size", DEFAULT_RESUBMIT_BATCH_SIZE)
    # bool is a subclass of int, so it is refused explicitly.
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(
            f"ragnart.yaml rag.nas_ingest.resubmit_batch_size must be an integer of at least 0 (0 turns version "
            f"re-submission off); got {value!r}"
        )
    return value


def registry_startup_failures(clients: dict[str, RegistryClient]) -> dict[str, str]:
    """
    Ask each source's registry once, before anything is written. Returns {source_id: reason} for each source that failed.

    GET /v1/info is authenticated (every route is), so a passing answer shows two things: the registry is reachable,
    and the source's secret is accepted. An empty dict means every source passed. The reason is the error text,
    which never contains a secret (ragnart/endpoint_client.py).
    """
    failures: dict[str, str] = {}
    # clients already holds one entry per catalogue source (see build_clients), so every source is asked.
    for source_id, client in clients.items():
        try:
            client.info()
        except REGISTRY_ERRORS as exc:
            failures[source_id] = str(exc)
    return failures


# ---------------------------------------------------------------------------
# Small helpers for the printed report
# ---------------------------------------------------------------------------

def _counter_text(counts: Counter, keys: tuple[str, ...] = ()) -> str:
    """
    One line of counts. With `keys`, every key is shown (zero when absent). Without, only the non-zero counts.
    """
    if keys:
        return " ".join(f"{key}={counts.get(key, 0)}" for key in keys)
    shown = [f"{key}={value}" for key, value in sorted(counts.items()) if value]
    return " ".join(shown) if shown else "none"


def _nas_registered_projects(store_db: StoreDB, filesystem_id: str) -> dict[str, tuple[str, str]]:
    """
    The projects homed on the filesystem source, from the store, as {project id: (registered path, owner)}.

    The NAS scan reads each of these markers directly (ragnart/scanner.py scan_nfs_roots), so a project outside
    the crawl roots is not seen as removed. home_source_id is compared case-insensitively, as the store compares
    source ids (ragnart/scope.py). A project with no recorded path is left out, because there is nothing to read.
    The reserved 'global' row has no path and no home, so it never enters the map.
    """
    registered: dict[str, tuple[str, str]] = {}
    for project in store_db.list_projects():
        if (project["home_source_id"] or "").casefold() != filesystem_id.casefold():
            continue
        if not project["path"]:
            continue
        registered[project["id"]] = (project["path"], project["owner"])
    return registered


def _would_submit(plan: SyncPlan, state_db: StateDB, catalogue: dict) -> dict[str, Counter]:
    """
    How many requests the submit would send for each source, counted from the plan and the pending rows.

    This runs before reconcile's resends are added, because a dry run does not set rows pending. The reconcile
    would_resubmit counts are reported beside it, and a real run sends both.
    """
    per_source: dict[str, Counter] = {source: Counter() for source in source_ids(catalogue)}
    # Projects are published and removed through the filesystem source only: project support is built for it only,
    # and only its catalogue entry says projects: true.
    filesystem_id = single_source_id(catalogue, CONNECTOR_FILESYSTEM)
    per_source[filesystem_id]["projects_publish"] += len(plan.project_upserts)
    per_source[filesystem_id]["projects_mark_missing"] += len(plan.project_newly_missing)
    per_source[filesystem_id]["projects_remove"] += len(plan.project_removals)
    for old_path in plan.moves:
        per_source[source_id_for_key(old_path, catalogue)]["moves"] += 1
    for path in plan.purge_ready:
        per_source[source_id_for_key(path, catalogue)]["purges"] += 1
    for path in plan.attachment_changes:
        per_source[source_id_for_key(path, catalogue)]["attachments"] += 1
    for row in state_db.pending_rows():
        per_source[source_id_for_key(row["file_path"], catalogue)]["upserts"] += 1
    return per_source


# ---------------------------------------------------------------------------
# Phases
# ---------------------------------------------------------------------------

def _reconcile_all(
    state_db: StateDB,
    clients: dict[str, RegistryClient],
    config: dict,
    scan_result: dict,
    dry_run: bool,
) -> tuple[dict[str, Counter], dict[str, tuple[float, int]]]:
    """
    Phase 4. Reconcile each source against its registry listing. Returns (counts per source, listing per source).

    The listing is fetched here, not inside reconcile_source, so that its time can be reported. A source whose
    listing or info cannot be read is decided by nothing this run: no deletes and no resends for it. Its counts are
    marked listing_failed or info_failed, and the next run tries again. The other sources still reconcile.

    The listing per source is (seconds, item count). It is absent for a source whose listing failed.
    """
    present = present_keys(scan_result)
    max_fraction = config["rag"]["sync"]["max_delete_fraction"]
    batch = resubmit_batch_size(config)

    counts_by_source: dict[str, Counter] = {}
    listing_by_source: dict[str, tuple[float, int]] = {}
    for source_id in source_ids(config["sources"]):
        client = clients[source_id]
        started = time.monotonic()
        try:
            listing = client.items()
        except REGISTRY_ERRORS as exc:
            counts_by_source[source_id] = Counter({"listing_failed": 1})
            logger.error("%s: the registry listing could not be read; reconcile skipped this run: %s", source_id, exc)
            continue
        listing_by_source[source_id] = (time.monotonic() - started, len(listing))

        try:
            counts_by_source[source_id] = reconcile_source(
                state_db, client, source_id, present, max_fraction,
                catalogue=config["sources"], resubmit_batch_size=batch, dry_run=dry_run, registry_items=listing,
            )
        except REGISTRY_ERRORS as exc:
            counts_by_source[source_id] = Counter({"info_failed": 1})
            logger.error("%s: the registry did not answer the reconcile info call; reconcile skipped: %s", source_id, exc)
    return counts_by_source, listing_by_source


def _dry_run_report(
    plan: SyncPlan,
    state_db: StateDB,
    poll_counts: Counter,
    reconcile_counts: dict[str, Counter],
    listing: dict[str, tuple[float, int]],
    catalogue: dict,
) -> str:
    """The text a dry run prints after the plan: poll, reconcile and submit counts for each source, and the listing times."""
    lines = [
        "",
        "Dry run: nothing was written and no request was sent. The registry was only read (GET).",
        "Poll (status reads, on a copy of rag_state.db): " + _counter_text(poll_counts),
        "Per source (reconcile counts are what would happen; nothing was sent):",
    ]
    submit = _would_submit(plan, state_db, catalogue)
    for source_id in source_ids(catalogue):
        seconds_and_items = listing.get(source_id)
        listing_text = (
            f"listing {seconds_and_items[0]:.2f} s for {seconds_and_items[1]} item(s)"
            if seconds_and_items is not None else "listing NOT read"
        )
        lines.append(f"  {source_id}: {listing_text}")
        lines.append("    reconcile: " + _counter_text(reconcile_counts[source_id], DRY_RUN_RECONCILE_KEYS))
        lines.append("    submit (pending rows before reconcile, plus plan actions): " + _counter_text(submit[source_id]))
    return "\n".join(lines)


def sync(
    config: dict,
    state_db: StateDB,
    store_db: StoreDB,
    clients: dict[str, RegistryClient],
    args: argparse.Namespace,
) -> int:
    """
    One normal run: poll, scan, plan, reconcile, submit. With args.dry_run it stops after the reconcile and prints.

    Args:
        config:      Full ragnart.yaml dict.
        state_db:    Open StateDB. The caller owns it and closes it. Poll, scan, reconcile and submit write to it.
        store_db: Open StoreDB (the store copy the plan reads). The caller owns it and closes it.
                     Submit reads it; nothing writes to it here.
        clients:     One RegistryClient per source of config["sources"] (the catalogue).
        args:        Parsed arguments. Reads args.user (str or None), args.allow_mass_delete (bool) and
                     args.dry_run (bool). With dry_run, state_db and store_db must be private copies.

    Returns:
        EXIT_OK, EXIT_DELETION_REFUSED, or (dry run only) EXIT_REGISTRY_UNAVAILABLE when a source's listing or info failed.

    Raises:
        RuntimeError: a NAS-side source has a fixed owner (before any write), or a move target has no pending row.
        ValueError:   rag.nas_ingest.resubmit_batch_size is not usable (before any write).
    """
    # Refuse first: a fixed owner on a NAS-side source would make every upload fail, so nothing is written.
    catalogue = config["sources"]
    check_nas_sources_have_no_fixed_owner(store_db, catalogue)
    resubmit_batch_size(config)

    now_iso = datetime.now(timezone.utc).isoformat()

    # Phase 1. Poll the rows that earlier runs submitted, before the scan changes the queue.
    poll_counts = poll_outstanding(state_db, clients, catalogue)

    # Phase 2. Scan. The NAS crawl also reads each registered filesystem project's marker directly, from the store's
    # path (see _nas_registered_projects), so a project outside the crawl roots is not seen as removed.
    filesystem_id = single_source_id(catalogue, CONNECTOR_FILESYSTEM)
    result_nfs = scan_nfs_roots(
        state_db, config, user_filter=args.user,
        registered_projects=_nas_registered_projects(store_db, filesystem_id),
    )
    result_chats = scan_claude_chats(state_db, config, user_filter=args.user)
    result_opencode = scan_opencode_sessions(state_db, config, user_filter=args.user)
    scan_result = {"nfs": result_nfs, "chats": result_chats, "opencode": result_opencode}

    # Phase 3. Plan. Unchanged from the pre-B2 sync. --user limits the plan to one owner's rows and projects.
    owners = [args.user] if args.user else None
    plan = build_sync_plan(
        state_db,
        store_db,
        scan_result,
        config,
        now_iso,
        owners=owners,
        allow_mass_delete=args.allow_mass_delete,
    )

    # Phase 4. Reconcile, per source, before the submit. Its resends are set pending here, so they go in this run.
    reconcile_counts, listing = _reconcile_all(state_db, clients, config, scan_result, args.dry_run)

    if args.dry_run:
        print(format_plan(plan))
        print(_dry_run_report(plan, state_db, poll_counts, reconcile_counts, listing, config["sources"]))
        registry_unread = any("listing_failed" in c or "info_failed" in c for c in reconcile_counts.values())
        return EXIT_REGISTRY_UNAVAILABLE if registry_unread else EXIT_OK

    # The plan is logged before it is submitted, so the sync log shows what was intended.
    logger.info("%s", format_plan(plan))

    # Phase 5. Submit. Every change goes to the registry as a request. Local state changes only after the registry accepts.
    submit_counts = submit_plan(plan, state_db, store_db, clients, config, now_iso)

    skipped_roots = result_nfs["skipped_roots"] + result_chats.get("skipped_roots", [])
    counts = state_db.get_counts()
    print()
    print("Scan complete:")
    print(f"  NFS files discovered  : {result_nfs['scanned']}")
    print(f"  Chat sessions found   : {result_chats['scanned']}")
    if result_opencode["existing_paths"] is not None:
        print(f"  Opencode sessions found : {result_opencode['scanned']}")
    else:
        print("  Opencode API unreachable — preserved existing opencode points")
    if skipped_roots:
        print(f"  Roots skipped         : {len(skipped_roots)} (no moves or tombstones this run)")
    print()
    print("Poll (requests submitted by earlier runs): " + _counter_text(poll_counts))
    print("Plan: " + _counter_text(Counter({
        "moves": len(plan.moves),
        "newly_missing": len(plan.newly_missing),
        "reappeared": len(plan.reappeared),
        "purge_ready": len(plan.purge_ready),
        "attachment_changes": len(plan.attachment_changes),
        "project_upserts": len(plan.project_upserts),
        "project_newly_missing": len(plan.project_newly_missing),
        "project_removals": len(plan.project_removals),
        "stale_rows": len(plan.stale_rows),
    })))
    if plan.guard_tripped:
        print("  Mass-delete guard     : tripped, tombstones refused (re-run with --allow-mass-delete)")
    print("Reconcile:")
    for source_id in source_ids(config["sources"]):
        print(f"  {source_id}: " + _counter_text(reconcile_counts[source_id]))
    print("Submit:")
    print("  " + _counter_text(submit_counts))
    print()
    print("Queue status:")
    print(f"  pending    : {counts['pending']}")
    print(f"  processing : {counts['processing']}")
    print(f"  completed  : {counts['completed']}")
    print(f"  failed     : {counts['failed']}")
    print(f"  ignored    : {counts['ignored']}")
    print(f"  total      : {counts['total']}")

    refused = plan.skipped or plan.guard_tripped
    return EXIT_DELETION_REFUSED if refused else EXIT_OK


def run_rebuild(config: dict, state_db: StateDB, clients: dict[str, RegistryClient], args: argparse.Namespace) -> int:
    """
    --rebuild-from-registry: repopulate an empty rag_state.db from the registry's listings, then stop. Sends nothing to the registry.

    rebuild_from_registry() refuses (RuntimeError, exit 3) when the state holds rows or a crawl root is unreadable. It
    reads every listing before it writes, so a registry failure here (exit 2) leaves the state empty.
    """
    try:
        counts = rebuild_from_registry(state_db, clients, config, user_filter=args.user)
    except REGISTRY_ERRORS as exc:
        logger.error("rebuild stopped, the registry listing could not be read; nothing was written: %s", exc)
        return EXIT_REGISTRY_UNAVAILABLE
    print("Rebuild from registry: " + _counter_text(counts))
    return EXIT_OK


def run_resubmit_older_only(
    config: dict,
    state_db: StateDB,
    store_db: StoreDB,
    clients: dict[str, RegistryClient],
    args: argparse.Namespace,
) -> int:
    """
    --resubmit-older-only: one migration tick. Reconcile rule (c) per source, then submit exactly the rows it re-queued.

    No scan, no poll, and none of the other reconcile rules. The cap is --batch-size when given, else
    rag.nas_ingest.resubmit_batch_size. A cap of 0 sends nothing. Lines are prefixed [migrate]. Exit 2 when a source's
    registry listing or info could not be read (the other sources still run), else 0.
    """
    catalogue = config["sources"]
    check_nas_sources_have_no_fixed_owner(store_db, catalogue)
    cap = args.batch_size if args.batch_size is not None else resubmit_batch_size(config)
    now_iso = datetime.now(timezone.utc).isoformat()

    queued: set[str] = set()
    unread: list[str] = []
    for source_id in source_ids(catalogue):
        try:
            queued.update(resubmit_older_only(state_db, clients[source_id], source_id, catalogue, cap))
        except REGISTRY_ERRORS as exc:
            unread.append(source_id)
            logger.error("[migrate] %s: the registry could not be read; nothing sent for it this tick: %s", source_id, exc)

    # Only the rows this tick re-queued are sent. Other pending rows wait for the normal run.
    counts = submit_plan(SyncPlan(), state_db, store_db, clients, config, now_iso, upsert_keys=frozenset(queued))
    logger.info("[migrate] submit: %s", _counter_text(counts))
    return EXIT_REGISTRY_UNAVAILABLE if unread else EXIT_OK


def _copy_database(src_path: str, dst_path: str) -> None:
    """
    Copy a SQLite database with SQLite's backup API, reading the source read-only.

    The source is opened with mode=ro, so the copy cannot write to the live database.
    The backup API copies a consistent snapshot, including WAL content.
    """
    src = sqlite3.connect(f"file:{src_path}?mode=ro", uri=True)
    try:
        dst = sqlite3.connect(dst_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()


def run_dry_run(
    config: dict,
    db_path: str,
    store_path: str,
    clients: dict[str, RegistryClient],
    args: argparse.Namespace,
) -> int:
    """
    Run the sync as a dry run: on private copies of both databases, with the registry read but never written.

    The live rag_state.db and store.db are only read (copied with the backup API). The copies live in a
    scratch directory, which is removed afterwards. The store copy is taken from the live store when that
    exists. Otherwise StoreDB creates an empty one in the scratch directory, so the dry run never creates the
    live file. No lock is taken, because nothing is written to the live state.

    Returns:
        The exit code from sync().
    """
    scratch_dir = tempfile.mkdtemp(prefix="ragnart-dry-run-")
    try:
        copy_path = os.path.join(scratch_dir, "rag_state.db")
        _copy_database(db_path, copy_path)
        store_copy_path = os.path.join(scratch_dir, "store.db")
        if os.path.exists(store_path):
            _copy_database(store_path, store_copy_path)
        state_db = StateDB(copy_path)
        store_db = StoreDB(store_copy_path)
        try:
            return sync(config, state_db, store_db, clients, args)
        finally:
            store_db.close()
            state_db.close()
    finally:
        shutil.rmtree(scratch_dir, ignore_errors=True)


def _run_against_registry(config: dict, db_path: str, store_path: str, clients: dict[str, RegistryClient], args: argparse.Namespace) -> int:
    """
    Startup check, then the requested mode. Nothing is written before the startup check passes.

    The check runs before the databases are opened (a live run) or copied (a dry run), so a registry that is down or
    refuses a secret leaves the state exactly as it was.
    """
    failures = registry_startup_failures(clients)
    if failures:
        for source_id, reason in failures.items():
            logger.error("%s: the ingestion API did not pass the startup check: %s", source_id, reason)
        logger.error("nothing was written.")
        return EXIT_REGISTRY_UNAVAILABLE

    if args.dry_run:
        return run_dry_run(config, db_path, store_path, clients, args)

    state_db = StateDB(db_path)
    try:
        # Refuse a queue database that belongs to another registry, before anything is written.
        state_db.check_or_set_identity(config["registry"]["name"])
        # A rebuild needs no store: it reads the registry listings and writes rag_state.db only. It does not open
        # the live store.db, so a rebuild into a scratch --state-db never touches the live store.
        if args.rebuild_from_registry:
            return run_rebuild(config, state_db, clients, args)
        store_db = StoreDB(store_path)
        try:
            # Refuse a store that belongs to another registry, the same as the queue database.
            store_db.check_or_set_identity(config["registry"]["name"])
            if getattr(args, "resubmit_older_only", False):
                return run_resubmit_older_only(config, state_db, store_db, clients, args)
            return sync(config, state_db, store_db, clients, args)
        finally:
            store_db.close()
    finally:
        state_db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan the NAS-side sources and submit their changes to the ingestion API")
    parser.add_argument("--user", metavar="OWNER", help="Scan only this owner's roots (e.g. <owner>)")
    parser.add_argument(
        "--allow-mass-delete",
        action="store_true",
        help="Proceed with tombstoning even when more than rag.sync.max_delete_fraction "
             "of the completed rows would be missing at once",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the plan and the poll, reconcile and submit counts. Reads the registry, writes nothing, sends no write request.",
    )
    parser.add_argument(
        "--rebuild-from-registry",
        action="store_true",
        help="Repopulate an empty rag_state.db from the registry's listings, then stop. Refused when the state is not empty.",
    )
    parser.add_argument(
        "--state-db",
        metavar="PATH",
        help="Use this rag_state.db instead of the live one. Only with --rebuild-from-registry, so a rebuild can be "
             "checked against a scratch file. Usage error without --rebuild-from-registry.",
    )
    parser.add_argument(
        "--resubmit-older-only",
        action="store_true",
        help="Migration tick: reconcile rule (c) only (items on an older pipeline version), then submit those rows. "
             "No scan. Cap: --batch-size, else rag.nas_ingest.resubmit_batch_size.",
    )
    parser.add_argument(
        "--batch-size",
        metavar="N",
        type=int,
        default=None,
        help="With --resubmit-older-only: the most items re-submitted in this run (0 sends none). "
             "Default: rag.nas_ingest.resubmit_batch_size.",
    )
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args()
    if args.dry_run and args.rebuild_from_registry:
        parser.error("--rebuild-from-registry writes rag_state.db, so it has no dry run. Run it without --dry-run.")
    if args.state_db is not None and not args.rebuild_from_registry:
        # Only a rebuild may point at another file. A normal run or dry run on a stray path would sync against a
        # state that is not the live one, so the flag is refused instead of being quietly honoured.
        parser.error("--state-db is accepted only together with --rebuild-from-registry.")
    if args.resubmit_older_only and (
        args.dry_run or args.rebuild_from_registry or args.state_db is not None or args.user or args.allow_mass_delete
    ):
        parser.error("--resubmit-older-only runs no scan and no deletion: it takes no --dry-run, --rebuild-from-registry, "
                     "--state-db, --user or --allow-mass-delete.")
    if args.batch_size is not None and not args.resubmit_older_only:
        parser.error("--batch-size is accepted only together with --resubmit-older-only.")
    if args.batch_size is not None and args.batch_size < 0:
        parser.error("--batch-size must be 0 or more.")

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        logger.error("refused, the configuration is unusable: %s", exc)
        sys.exit(EXIT_REFUSED)

    # The queue and the store sit side by side in sqlite_dir (ragnart.yaml, D62; default db_base_path/sqlite),
    # and ragnart/config.py builds both paths.
    db_path = args.state_db or state_db_path(config)
    store_path = store_db_path(config)

    # Take the NAS-ingestion lock before anything is written or any secret is read. Contention exits at once with
    # EXIT_LOCK_HELD (75) and names the holder; the run does not wait. A dry run takes no lock.
    # When a run script already holds this lock (ragnart/lock.py `run`), acquire_or_exit returns None and this
    # process continues under that lock.
    if not args.dry_run:
        acquire_or_exit(nas_ingest_lock_path_from_config(config))

    try:
        clients = build_clients(config)
    except (OSError, ValueError) as exc:
        logger.error("refused, the rag.nas_ingest configuration is unusable: %s", exc)
        sys.exit(EXIT_REFUSED)

    try:
        exit_code = _run_against_registry(config, db_path, store_path, clients, args)
    except (RuntimeError, ValueError) as exc:
        logger.error("refused, nothing further done: %s", exc)
        exit_code = EXIT_REFUSED
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
