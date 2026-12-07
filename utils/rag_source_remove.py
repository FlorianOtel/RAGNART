#!/usr/bin/env python3
"""
Remove one source's items from the registry: its Qdrant points and its intake rows.

An endpoint source (for example MBP or claude-MBP, registered with utils/rag_source_register.py)
submits items through the ingestion API. This tool deletes everything the registry holds for one such
source, so the source can be re-ingested from scratch or retired. It touches nothing else.

What is removed, and what is kept:
  - Removed: every Qdrant point whose source_id is the source's stored id, the source's intake rows
    in the store, and the spool files those rows reference.
  - Kept: the source's store row and its secret hash. The source stays registered, so its
    secret still authenticates and the endpoint can submit again. Unregistering a source is a
    separate decision and this tool never does it.

The source is looked up case-insensitively (StoreDB.source_by_id), and every filter uses the
stored id. A source that is the home of at least one project in the store (StoreDB.list_projects,
home_source_id, case-insensitive) is refused unless --allow-projects-source is given, so its
projects' points cannot be removed by accident. The source kind is not part of this rule: a source
of any kind that homes no project is removable.

Modes (the dry-run is the default):

    --dry-run (default)   Lists the source's items from Qdrant (grouped by source_path, with their
                          chunk counts), the totals, and the number of its intake rows. Writes
                          nothing and takes no lock.

    --apply               Under the ingestion lock. Deletes the points (filter source_id == the
                          stored id, wait=True), then the intake rows, then the spool files those
                          rows reference. Prints the counts.

Usage (run from project root):
    python utils/rag_source_remove.py --source MBP                  # dry-run (default)
    python utils/rag_source_remove.py --source MBP --apply
    python utils/rag_source_remove.py --source nas --allow-projects-source

Exit codes: 0 when the dry-run listed, or the apply removed. 1 when refused: the source is not
registered, the store file is absent, or a source homing projects was named without
--allow-projects-source.
75 when --apply finds the ingestion lock held (taken by acquire_or_exit, which exits).
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qdrant_client.models import FieldCondition, Filter, FilterSelector, MatchValue  # noqa: E402

from ragnart.collection import alias_name, check_alias, get_client  # noqa: E402
from ragnart.config import load_config, store_db_path  # noqa: E402
from ragnart.ingest_api import _scroll_source_points, group_points_by_key  # noqa: E402
from ragnart.lock import acquire_or_exit, lock_path_from_config  # noqa: E402
from ragnart.store import StoreDB, StoreOutdatedError  # noqa: E402
from ragnart.schema import FIELD_SOURCE_ID  # noqa: E402

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Reading the source and its items
# ---------------------------------------------------------------------------


def refusal_for(
    store: StoreDB, source: dict | None, source_name: str, allow_projects: bool
) -> str | None:
    """
    The reason the removal must stop, or None. Used by both the dry-run and the apply.

    A source that is the home of at least one project in the store has project content among
    its points. It is refused unless allow_projects is set. Home ids compare case-insensitively.
    The source kind and the set of sources with project support do not decide this.
    """
    if source is None:
        return f"no source is registered as {source_name!r}. Nothing was read or removed."
    homed = [
        project["id"] for project in store.list_projects()
        if (project["home_source_id"] or "").casefold() == source["id"].casefold()
    ]
    if homed and not allow_projects:
        return (
            f"{source['id']!r} is the home of {len(homed)} ragnart project(s) in the store. "
            "Its points include project content. Pass --allow-projects-source to remove it anyway. "
            "Nothing was read or removed."
        )
    return None


def list_items(client, collection_name: str, source_id: str) -> list[dict]:
    """
    The items of one source, read live from Qdrant: one dict per source_path (key), with its chunk
    count, sorted by key. The filter is source_id == source_id, the stored id, never the typed one.
    """
    return group_points_by_key(_scroll_source_points(client, collection_name, source_id))


def plan_removal(client, collection_name: str, store: StoreDB, source: dict) -> dict:
    """
    Read what would be removed: the items, their total point count, and the intake rows. Writes nothing.
    """
    items = list_items(client, collection_name, source["id"])
    return {
        "items": items,
        "points": sum(item["chunk_count"] for item in items),
        "intake_rows": store.intake_for_source(source["id"]),
    }


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def _print_source(source: dict) -> None:
    """The source's identity. The secret hash is never printed."""
    print(f"source: id={source['id']} kind={source['kind']} connector={source['connector']} owner={source['owner']}")


def _print_items(plan: dict) -> None:
    """One line per item of the source: its key and chunk count, then the totals."""
    for item in plan["items"]:
        print(f"  {item['chunk_count']:>6} chunk(s)  {item['key']}")
    print(f"items: {len(plan['items'])}, points: {plan['points']}, intake rows: {len(plan['intake_rows'])}")


# ---------------------------------------------------------------------------
# Dry-run and apply
# ---------------------------------------------------------------------------

def run_dry_run(client, collection_name: str, store_path: str, source_name: str, allow_projects: bool) -> int:
    """List what --apply would remove. Writes nothing and takes no lock. Returns the exit code."""
    print("=== rag_source_remove (DRY-RUN) ===")
    if not Path(store_path).exists():
        print(f"REFUSED: the store {store_path} is absent. Nothing was read or removed.")
        return 1
    # Read-only, so a dry-run cannot write to the store.
    store = StoreDB(store_path, read_only=True)
    try:
        source = store.source_by_id(source_name)
        reason = refusal_for(store, source, source_name, allow_projects)
        if reason:
            print(f"REFUSED: {reason}")
            return 1
        plan = plan_removal(client, collection_name, store, source)
    finally:
        store.close()
    _print_source(source)
    _print_items(plan)
    print("(dry-run: nothing written. Re-run with --apply to delete these points and intake rows. "
          "The source stays registered.)")
    return 0


def run_apply(
    client, store_path: str, source_name: str, allow_projects: bool, collection_name: str, registry_name: str,
) -> int:
    """
    Delete one source's points, intake rows and spool files. The caller already holds the lock.

    Order: points first, then the intake rows, then the spool files the rows named. A failure before
    the rows are deleted leaves them in place, so the run can be repeated.
    """
    print("=== rag_source_remove (APPLY) ===")
    if not Path(store_path).exists():
        print(f"REFUSED: the store {store_path} is absent. Nothing was removed.")
        return 1
    store = StoreDB(store_path)
    # Refuse a store that belongs to another registry, before anything is removed.
    store.check_or_set_identity(registry_name)
    try:
        source = store.source_by_id(source_name)
        reason = refusal_for(store, source, source_name, allow_projects)
        if reason:
            print(f"REFUSED: {reason}")
            return 1
        _print_source(source)

        plan = plan_removal(client, collection_name, store, source)
        # The filter names the stored id, so case in the typed id cannot widen or narrow the delete.
        client.delete(
            collection_name=collection_name,
            points_selector=FilterSelector(filter=Filter(must=[
                FieldCondition(key=FIELD_SOURCE_ID, match=MatchValue(value=source["id"])),
            ])),
            wait=True,
        )
        rows_deleted = store.delete_intake_for_source(source["id"])
    finally:
        store.close()

    spool_removed = 0
    for row in plan["intake_rows"]:
        spool_path = row["spool_path"]
        # A bytes request has a spool file. It is removed after its row is gone; a missing file is not an error.
        if spool_path and os.path.exists(spool_path):
            os.remove(spool_path)
            spool_removed += 1

    print(f"removed: points {plan['points']} (items {len(plan['items'])}), "
          f"intake rows {rows_deleted}, spool files {spool_removed}")
    print(f"the source {source['id']!r} stays registered; its secret still works.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code (see the module docstring)."""
    parser = argparse.ArgumentParser(
        description="Remove one source's Qdrant points and intake rows from the registry. "
                    "The source stays registered: its store row and secret are kept."
    )
    parser.add_argument("--source", required=True, help="The source id, e.g. MBP. Case is ignored for the lookup.")
    parser.add_argument(
        "--allow-projects-source",
        action="store_true",
        help="Permit removing a source that is the home of at least one ragnart project in the registry "
             "store. Without it, such a source is refused.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="List what would be removed (the default).")
    mode.add_argument("--apply", action="store_true", help="Delete the points, intake rows and spool files.")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    config = load_config(args.config)
    registry_name = config["registry"]["name"]
    alias = alias_name(registry_name)
    store_path = store_db_path(config)
    client = get_client(config["rag"]["qdrant_url"])
    # Refuse a reachable Qdrant that lacks this registry's alias (read and delete both go through it).
    check_alias(client, alias, config["rag"]["qdrant_collection"])

    if not args.apply:
        # The dry-run takes no lock and writes nothing: the store is opened read-only.
        try:
            return run_dry_run(client, alias, store_path, args.source, args.allow_projects_source)
        except StoreOutdatedError as exc:
            print(f"REFUSED: {exc}")
            return 1

    # Apply: take the single-writer ingestion lock before the store or Qdrant is written.
    acquire_or_exit(lock_path_from_config(config))
    return run_apply(client, store_path, args.source, args.allow_projects_source, alias, registry_name)


if __name__ == "__main__":
    sys.exit(main())
