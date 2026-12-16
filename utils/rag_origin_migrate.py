#!/usr/bin/env python3
"""
Registry side of the origin migration (LF-8, D97): the origin URIs the registry holds move to the `<connector>+<url>` form.

The map is the TSV file the notebook side reads (ragnart/migrate_origins.py): one `old<TAB>new` pair per line. For each pair
this script rewrites, in the Qdrant collection of this registry (the alias), with set_payload and no re-embedding:

  - FIELD_ORIGIN_URI on every point whose origin_uri is the old URI, in any source;
  - for a submitted item, whose key equals its URI (the points' FIELD_SOURCE_PATH is the old URI in the item's source),
    FIELD_SOURCE_PATH and FIELD_FILE_NAME (the key's last part, as _apply_change_key does), and the intake rows of that
    source whose key or new_key is the old URI, in the store (one transaction).

Collisions are checked first, per source: if that source already holds points under the new key while it still holds
points under the old key, the pair is reported and skipped for the whole run (nothing is merged). Two map pairs with one
new URI, and a chain, are refused or skipped the same way (see ragnart/migrate_origins.py). A re-run is safe: a source whose
points already moved has no points under the old key, so only its store rows are checked again.

Modes (dry-run is the default):

    --dry-run (default)   Prints the plan per pair: the sources, their point counts under the old and the new key, the origin
                          points and the store rows. Writes nothing, takes no lock; the store is opened read-only.
    --apply               Under the ingestion lock (the same one as the other registry tools). For each pair: the Qdrant
                          key rewrite per source, the origin rewrite, then the store transaction. wait=True on every write.

Usage (run from project root):
    python utils/rag_origin_migrate.py --map FILE            # dry-run (default)
    python utils/rag_origin_migrate.py --map FILE --apply

Exit codes: 0 when every pair was planned or applied with no collision and no error. 1 when a pair collided, a pair could
not be applied, the map is refused, or the store is absent. 75 when --apply finds the ingestion lock held (acquire_or_exit).
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qdrant_client.models import FieldCondition, Filter, MatchValue  # noqa: E402

from ragnart.collection import alias_name, check_alias, get_client  # noqa: E402
from ragnart.config import load_config, store_db_path  # noqa: E402
from ragnart.ingest import item_filter  # noqa: E402
from ragnart.lock import acquire_or_exit, lock_path_from_config  # noqa: E402
from ragnart.migrate_origins import MigrateError, read_origin_map, shared_targets  # noqa: E402
from ragnart.schema import FIELD_FILE_NAME, FIELD_ORIGIN_URI, FIELD_SOURCE_ID, FIELD_SOURCE_PATH  # noqa: E402
from ragnart.store import StoreDB, StoreOutdatedError  # noqa: E402

logger = logging.getLogger(__name__)

# Points per scroll page when the source ids of a key are read.
SCROLL_PAGE_SIZE = 500


# ---------------------------------------------------------------------------
# Reading the keys and the origins
# ---------------------------------------------------------------------------

def _count(client: Any, alias: str, flt: Filter) -> int:
    """The exact number of points that match `flt`."""
    return client.count(collection_name=alias, count_filter=flt, exact=True).count


def key_source_ids(client: Any, alias: str, key: str) -> list[str]:
    """The distinct source ids of the points whose source_path is `key`, read page by page from Qdrant, sorted."""
    flt = Filter(must=[FieldCondition(key=FIELD_SOURCE_PATH, match=MatchValue(value=key))])
    found: set[str] = set()
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=alias,
            scroll_filter=flt,
            with_payload=[FIELD_SOURCE_ID],
            with_vectors=False,
            limit=SCROLL_PAGE_SIZE,
            offset=offset,
        )
        found.update(point.payload[FIELD_SOURCE_ID] for point in points if FIELD_SOURCE_ID in point.payload)
        if offset is None:
            break
    return sorted(found)


def store_source_ids(store: StoreDB, key: str) -> list[str]:
    """The distinct source ids of the intake rows whose key or new_key is `key`, sorted."""
    rows = store._conn.execute(
        "SELECT DISTINCT source_id FROM intake WHERE key = ? OR new_key = ? ORDER BY source_id", (key, key),
    ).fetchall()
    return [row[0] for row in rows]


def plan_pair(client: Any, alias: str, store: StoreDB, old: str, new: str) -> dict[str, Any]:
    """
    What the pair would change, writing nothing: per source of the old key, its point counts under the old and the new
    key; the origin points; and whether it is a collision (a source with points under both keys).
    """
    sources = sorted(set(key_source_ids(client, alias, old)) | set(store_source_ids(store, old)))
    per_source = []
    for source_id in sources:
        old_points = _count(client, alias, item_filter(source_id, old))
        new_points = _count(client, alias, item_filter(source_id, new))
        per_source.append({"source_id": source_id, "old_points": old_points, "new_points": new_points})
    origin_points = _count(client, alias, Filter(must=[
        FieldCondition(key=FIELD_ORIGIN_URI, match=MatchValue(value=old)),
    ]))
    collision = any(item["old_points"] and item["new_points"] for item in per_source)
    return {"old": old, "new": new, "sources": per_source, "origin_points": origin_points, "collision": collision}


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------

def _rewrite_store_keys(store: StoreDB, source_ids: list[str], old: str, new: str) -> int:
    """
    Rewrite the intake rows of the given sources whose key or new_key is `old`, in one transaction. Returns the rows changed.
    """
    conn = store._conn
    if conn.in_transaction:
        conn.commit()
    changed = 0
    conn.execute("BEGIN IMMEDIATE")
    try:
        for source_id in source_ids:
            changed += conn.execute(
                "UPDATE intake SET key = ? WHERE source_id = ? AND key = ?", (new, source_id, old),
            ).rowcount
            changed += conn.execute(
                "UPDATE intake SET new_key = ? WHERE source_id = ? AND new_key = ?", (new, source_id, old),
            ).rowcount
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return changed


def apply_pair(client: Any, alias: str, store: StoreDB, plan: dict[str, Any]) -> dict[str, int]:
    """
    Apply one planned pair (never a collision): the key rewrite per source with points under the old key, the origin rewrite,
    then the store rows. A source with no points under the old key (already moved) is only checked in the store.
    Returns the counts: points moved (key), origin points rewritten, store rows changed.
    """
    old, new = plan["old"], plan["new"]
    moved = 0
    for item in plan["sources"]:
        if not item["old_points"]:
            continue
        client.set_payload(
            collection_name=alias,
            payload={FIELD_SOURCE_PATH: new, FIELD_FILE_NAME: new.rsplit("/", 1)[-1]},
            points=item_filter(item["source_id"], old),
            wait=True,
        )
        moved += item["old_points"]
    origin_points = plan["origin_points"]
    if origin_points:
        client.set_payload(
            collection_name=alias,
            payload={FIELD_ORIGIN_URI: new},
            points=Filter(must=[FieldCondition(key=FIELD_ORIGIN_URI, match=MatchValue(value=old))]),
            wait=True,
        )
    store_rows = _rewrite_store_keys(store, [item["source_id"] for item in plan["sources"]], old, new)
    return {"points_moved": moved, "origin_points": origin_points, "store_rows": store_rows}


# ---------------------------------------------------------------------------
# Reporting and the two modes
# ---------------------------------------------------------------------------

def _line(plan: dict[str, Any], apply: bool) -> str:
    """One line for a planned pair: its verdict and the counts."""
    if plan["collision"]:
        return f"collision: {plan['old']} -> {plan['new']}: a source holds points under both keys; skipped"
    points = sum(item["old_points"] for item in plan["sources"])
    sources = len(plan["sources"])
    if not points and not plan["origin_points"] and not sources:
        return f"unchanged: {plan['old']}: no points, origins or store rows"
    verb = "changed" if apply else "would change"
    return (
        f"{verb}: {plan['old']} -> {plan['new']}: key points {points} (sources {sources}), "
        f"origin points {plan['origin_points']}"
    )


def _shared_new_uris(pairs: list[tuple[str, str]]) -> set[str]:
    """The new URIs that more than one pair of the map gives. Their pairs are collisions and are skipped by both modes."""
    return set(shared_targets(pairs))


def run(client: Any, alias: str, store: StoreDB, pairs: list[tuple[str, str]], apply: bool) -> int:
    """Plan (and with apply, write) every pair that is not a collision. Returns the exit code."""
    shared = _shared_new_uris(pairs)
    collisions = 0
    counts = {"points_moved": 0, "origin_points": 0, "store_rows": 0}
    for old, new in pairs:
        if new in shared:
            print(f"collision: {old} -> {new}: other map pairs share this new URI; skipped")
            collisions += 1
            continue
        plan = plan_pair(client, alias, store, old, new)
        print(_line(plan, apply))
        if plan["collision"]:
            collisions += 1
            continue
        if apply:
            done = apply_pair(client, alias, store, plan)
            for key in counts:
                counts[key] += done[key]
    print(
        f"pairs: {len(pairs)}, collisions: {collisions}, "
        f"{'applied' if apply else 'to apply'}: key points {counts['points_moved']}, "
        f"origin points {counts['origin_points']}, store rows {counts['store_rows']}"
    )
    if not apply:
        print("(dry-run: nothing written. Re-run with --apply under the ingestion lock.)")
    return 1 if collisions else 0


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code (see the module docstring)."""
    parser = argparse.ArgumentParser(
        description="Rewrite origin_uri, and the keys of submitted items, in this registry's Qdrant payloads and store "
                    "rows to the <connector>+<url> form. Dry-run by default; no re-embedding."
    )
    parser.add_argument("--map", required=True, metavar="FILE", help="the TSV map: old<TAB>new per line")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print the plan and write nothing (the default).")
    mode.add_argument("--apply", action="store_true", help="rewrite the payloads and store rows under the lock.")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print("=== rag_origin_migrate (APPLY) ===" if args.apply else "=== rag_origin_migrate (DRY-RUN) ===")

    try:
        pairs = read_origin_map(args.map)
    except MigrateError as exc:
        print(f"REFUSED: {exc}. Nothing was read or written.")
        return 1

    config = load_config(args.config)
    registry_name = config["registry"]["name"]
    alias = alias_name(registry_name)
    store_path = store_db_path(config)
    client = get_client(config["rag"]["qdrant_url"])
    check_alias(client, alias, config["rag"]["qdrant_collection"])

    if not Path(store_path).exists():
        print(f"REFUSED: the store {store_path} is absent. Nothing was read or written.")
        return 1

    if not args.apply:
        try:
            store = StoreDB(store_path, read_only=True)
        except StoreOutdatedError as exc:
            print(f"REFUSED: {exc}")
            return 1
        try:
            return run(client, alias, store, pairs, apply=False)
        finally:
            store.close()

    acquire_or_exit(lock_path_from_config(config))
    store = StoreDB(store_path)
    try:
        store.check_or_set_identity(registry_name)
        return run(client, alias, store, pairs, apply=True)
    finally:
        store.close()


if __name__ == "__main__":
    sys.exit(main())
