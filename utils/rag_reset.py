#!/usr/bin/env python3
"""
Reset the RAG pipeline — drop Qdrant collection and reset the ingestion queue.

Full reset (no --user): drops the entire Qdrant 'documents' collection and
resets all SQLite rows back to 'pending'.

Partial reset (--user <owner>): deletes only that owner's Qdrant points and
resets only that owner's SQLite rows to 'pending'. Other users are untouched.

Alias refusal: if 'documents' resolves to a Qdrant alias (not a real
collection), a FULL reset refuses with
a non-zero exit and drops nothing. The manual procedure is in
docs/RAG-strategy.md §9.3.

Dry run (--dry-run, either mode): prints the counts of what would be deleted
and reset. It makes no Qdrant delete calls and no SQLite writes; the SQLite
file is opened read-only.

Usage (run from project root):
    python utils/rag_reset.py --dry-run                # counts only, full reset
    python utils/rag_reset.py --user <owner> --dry-run # counts only, partial reset
    python utils/rag_reset.py                          # full reset (prompts for confirmation)
    python utils/rag_reset.py --user <owner>           # partial reset for one user
    python utils/rag_reset.py --yes                    # skip confirmation prompt
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qdrant_client import QdrantClient  # noqa: E402
from qdrant_client.models import FieldCondition, Filter, FilterSelector, MatchValue  # noqa: E402

from ragnart.collection import (  # noqa: E402
    AliasError,
    alias_name,
    check_alias,
    collection_exists,
    collection_is_alias,
    get_client,
)
from ragnart.config import load_config, state_db_path  # noqa: E402
from ragnart.identity import RegistryIdentityError  # noqa: E402
from ragnart.lock import (  # noqa: E402
    acquire_or_exit,
    lock_path_from_config,
    nas_ingest_lock_path_from_config,
)
from ragnart.schema import FIELD_OWNER, PipelineModelError, check_pipeline_model  # noqa: E402
from ragnart.state import StateDB  # noqa: E402

# Reference printed in the alias-refusal message.
_ALIAS_RUNBOOK = "docs/RAG-strategy.md §9.3"

# SQL fragment that resets queue rows to 'pending'. Shared by both reset modes.
_RESET_ASSIGNMENTS = (
    "status = 'pending', retry_count = 0, error_msg = NULL, "
    "started_at = NULL, completed_at = NULL, progress_detail = NULL"
)


class AliasResetRefused(Exception):
    """A full reset was requested but the configured physical collection is a Qdrant alias."""


def _owner_filter(owner: str) -> Filter:
    """Qdrant filter matching only points whose owner payload equals `owner`."""
    return Filter(must=[FieldCondition(key=FIELD_OWNER, match=MatchValue(value=owner))])


def _refuse_if_alias(qdrant: QdrantClient, physical: str) -> None:
    """Raise AliasResetRefused if the configured physical collection (rag.qdrant_collection) is an alias.

    A full reset drops the collection by its real name. If the name is an alias,
    that drop would be wrong, and a mass delete through the alias is not
    implemented here. So we stop before touching anything.
    """
    if collection_is_alias(qdrant, physical):
        raise AliasResetRefused(
            f"'{physical}' is a Qdrant alias, not a real collection. "
            "A full reset refuses to act on an alias. Nothing was deleted. "
            f"See {_ALIAS_RUNBOOK} for the manual procedure."
        )


def partial_reset(qdrant: QdrantClient, conn: sqlite3.Connection, owner: str, dry_run: bool, alias: str) -> None:
    """Delete one owner's Qdrant points and reset that owner's queue rows.

    With dry_run=True this only counts. It issues no Qdrant delete and no SQLite
    UPDATE. `conn` should be read-only in that case (see main()).
    """
    # Only query Qdrant if the collection exists. Otherwise there is nothing to count.
    # The points are read and deleted through the registry's alias.
    has_collection = collection_exists(qdrant, alias)
    points = 0
    if has_collection:
        points = qdrant.count(
            alias, count_filter=_owner_filter(owner), exact=True
        ).count
    rows = conn.execute(
        "SELECT COUNT(*) FROM ingestion_queue WHERE owner = ?", (owner,)
    ).fetchone()[0]

    if dry_run:
        print(f"[dry-run] would delete {points} Qdrant point(s) for owner={owner}")
        print(f"[dry-run] would reset {rows} SQLite row(s) to 'pending' for owner={owner}")
        return

    if has_collection:
        qdrant.delete(
            collection_name=alias,
            points_selector=FilterSelector(filter=_owner_filter(owner)),
        )
        print(f"Deleted Qdrant points for owner={owner}")

    rows_reset = conn.execute(
        f"UPDATE ingestion_queue SET {_RESET_ASSIGNMENTS} WHERE owner = ?", (owner,)
    ).rowcount
    conn.commit()
    print(f"Reset {rows_reset} SQLite row(s) to 'pending' for owner={owner}")


def full_reset(qdrant: QdrantClient, conn: sqlite3.Connection, dry_run: bool, physical: str) -> None:
    """Drop the whole physical collection, reset all queue rows. Re-creation is left to the setup tool.

    Refuses (raises AliasResetRefused) when the name is an alias. In that case
    no delete_collection call and no SQLite write happen.
    With dry_run=True this only counts. It issues no delete and no SQLite UPDATE.

    The collection is NOT re-created here: only utils/rag_registry_setup.py creates a collection and
    its alias. The operator runs it after this reset, before any service starts.
    """
    _refuse_if_alias(qdrant, physical)

    # The alias case was excluded above, so a hit here means a real collection.
    has_collection = collection_exists(qdrant, physical)
    points = 0
    if has_collection:
        points = qdrant.count(physical, exact=True).count
    rows = conn.execute("SELECT COUNT(*) FROM ingestion_queue").fetchone()[0]

    if dry_run:
        print(f"[dry-run] would drop Qdrant collection '{physical}' ({points} point(s))")
        print(f"[dry-run] would reset {rows} SQLite row(s) to 'pending'")
        return

    if has_collection:
        qdrant.delete_collection(physical)
        print(f"Dropped Qdrant collection '{physical}'")
    print(
        "Next: run utils/rag_registry_setup.py to re-create the collection and its alias "
        "before any service or writer starts."
    )

    rows_reset = conn.execute(f"UPDATE ingestion_queue SET {_RESET_ASSIGNMENTS}").rowcount
    conn.commit()
    print(f"Reset {rows_reset} SQLite row(s) to 'pending'")


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset the RAG pipeline")
    parser.add_argument("--user", metavar="OWNER",
                        help="Partial reset: only this owner's data (e.g. <owner>)")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompt")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print counts of what would change; change nothing")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args()

    config = load_config(args.config)
    # Refuse a configuration naming another embedding pipeline before any reset.
    try:
        check_pipeline_model(config)
    except PipelineModelError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    rag_cfg = config["rag"]
    db_path = state_db_path(config)
    qdrant = get_client(rag_cfg["qdrant_url"])
    # The alias the points are read and deleted through, and the physical collection a full reset drops.
    alias = alias_name(config["registry"]["name"])
    physical = rag_cfg["qdrant_collection"]

    # Refuse a full reset on an alias before asking for confirmation, so the
    # operator is never prompted for an action that will be refused.
    if not args.user:
        try:
            _refuse_if_alias(qdrant, physical)
        except AliasResetRefused as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)

    # A writing run needs the alias in place. A dry run only counts, so it does not require it.
    if not args.dry_run:
        try:
            check_alias(qdrant, alias, physical)
        except AliasError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)

    scope = f"owner={args.user}" if args.user else "ALL USERS"
    action = (
        f"Delete Qdrant points for {scope} and reset SQLite rows to 'pending'."
        if args.user else
        f"DROP the entire Qdrant collection '{physical}' and reset all SQLite rows."
    )

    print(f"\n{action}")
    if args.dry_run:
        print("[dry-run] no changes will be made")
    elif not args.yes:
        confirm = input("Confirm? [y/N] ").strip().lower()
        if confirm != "y":
            print("Aborted.")
            sys.exit(0)

    if args.dry_run:
        # StateDB() runs schema DDL and an UPDATE migration on open, which would
        # write to the database. A dry run must not write, so open read-only.
        state_db = None
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    else:
        # This is the non-dry-run branch, reached only after the confirmation gate above
        # has passed (either --yes, or an explicit "y" at the prompt). Both ingestion locks
        # are taken here, before StateDB opens the queue and before any Qdrant delete or
        # collection drop: first the index lock, then the NAS-ingestion lock. The NAS lock
        # is needed because this tool writes rag_state.db, which the NAS run owns.
        # The same order everywhere means no two writers can wait on each other.
        #
        # On contention, acquire_or_exit() prints the current holder to stderr and exits
        # with EXIT_LOCK_HELD (75). It does not wait. Nothing is reset in that case.
        # The locks are held until this process exits.
        acquire_or_exit(lock_path_from_config(config))
        acquire_or_exit(nas_ingest_lock_path_from_config(config))

        state_db = StateDB(db_path)
        # Refuse a queue database that belongs to another registry, before anything is deleted or reset.
        try:
            state_db.check_or_set_identity(config["registry"]["name"])
        except RegistryIdentityError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            sys.exit(1)
        conn = state_db._conn

    try:
        if args.user:
            partial_reset(qdrant, conn, args.user, dry_run=args.dry_run, alias=alias)
        else:
            try:
                full_reset(qdrant, conn, dry_run=args.dry_run, physical=physical)
            except AliasResetRefused as exc:
                print(f"ERROR: {exc}", file=sys.stderr)
                sys.exit(1)
    finally:
        if state_db is None:
            conn.close()

    if state_db is not None:
        counts = state_db.get_counts()
        print(f"\nQueue: {counts['pending']} pending, {counts['completed']} completed, {counts['failed']} failed")
        state_db.close()


if __name__ == "__main__":
    main()
