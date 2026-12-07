#!/usr/bin/env python3
"""
One-time setup of a registry's Qdrant alias (v0.4b, session S1).

Creates the alias <registry>--documents, which points at the registry's physical collection
(rag.qdrant_collection). This is the ONLY place that creates the alias. A normal start (search
service, ingest API, intake worker, writing tools) never creates it: it refuses to start when the
alias is missing or points elsewhere (ragnart/collection.py check_alias).

Behaviour, by what already exists in Qdrant:
  - the alias already points at the configured collection: nothing is changed ("already in place");
  - the alias name is a real collection, or the alias points at another collection: refused;
  - the physical collection is missing: it is created with the documents schema, then the alias;
  - the physical collection exists: only the alias is created. Its payload indexes are not touched.

Order of steps:
  1. Identity pre-check, before any Qdrant call: each of the store and the queue database that EXISTS is
     read with a read-only plain SQL read of its meta table. Nothing is written, migrated or created. A
     database carrying a registry_name other than the configured one is refused; so is a database that
     still carries only the legacy key registrar_name with a different value. A database with no name
     yet passes.
  2. Alias: created or validated in Qdrant (setup_alias), as described above.
  3. Stamp: the registry's name is written into the meta table of the queue database and of the store
     (ragnart/identity.py, check_or_set_identity). A database already carrying another name is refused,
     and nothing is overwritten.
  4. Reconcile: the store's source rows are reconciled with the configured catalogue, as below.

Step 1 exists so that a configuration naming the wrong registry is refused before it can create or
change anything in the production index.

Then it reconciles the store's source rows with the configured catalogue (the `sources` mapping):
  - registers every catalogue source that is not yet in the store, as a kind='registry' row, and
    prints one line per source registered;
  - prunes each registry seed row that the catalogue no longer names and that is unused, and prints
    one line per source pruned. A seed row is pruned only when ALL of these hold: it is not in the
    catalogue (compared case-insensitively); it holds no secret hash; it has no intake rows; no project
    names it as home source; and no ingestion_queue row carries its id. Endpoint rows are never pruned.

Running it again after success changes nothing, so it is safe to repeat.

Usage (run from the repo root; the configuration comes from RAGNART_CONFIG or --config):
    python utils/rag_registry_setup.py [--config PATH]
"""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qdrant_client.models import CreateAlias, CreateAliasOperation

from ragnart.collection import alias_name, create_physical_collection, ensure_payload_indexes, get_client
from ragnart.config import ConfigError, load_config, store_db_path, state_db_path
from ragnart.identity import RegistryIdentityError
from ragnart.store import StoreDB
from ragnart.state import StateDB

logger = logging.getLogger(__name__)


class SetupError(Exception):
    """The alias cannot be set up safely: the name is a real collection, or it already points elsewhere."""


def setup_alias(client, alias: str, physical: str) -> str:
    """
    Make `alias` point at `physical`, creating what is missing, and say what was done.

    Returns one of three messages: 'already in place', 'created alias', or
    'created collection and alias'. Raises SetupError when the alias name is a real collection or
    already points at a different collection, or when the physical name is itself an alias (Qdrant
    keeps aliases and collections in one namespace). Nothing is changed in any refusal case.
    """
    real_collections = {c.name for c in client.get_collections().collections}
    targets = {a.alias_name: a.collection_name for a in client.get_aliases().aliases}

    # Checked first, before anything is created: a physical name that is an existing alias would
    # make the collection creation below fail, or shadow the alias that serves the live data.
    if physical in targets:
        raise SetupError(
            f"{physical!r} is itself an alias (to {targets[physical]!r}), not a physical collection; "
            f"set rag.qdrant_collection to the real collection name ({targets[physical]!r})"
        )
    if alias in real_collections:
        raise SetupError(f"{alias!r} is a real collection, not an alias; refusing to touch it")
    if alias in targets:
        if targets[alias] == physical:
            return "already in place"
        raise SetupError(
            f"alias {alias!r} already points at {targets[alias]!r}, not {physical!r}; refusing to move it"
        )

    created_collection = physical not in real_collections
    if created_collection:
        logger.info("Creating collection %s", physical)
        create_physical_collection(client, physical)
        # A new collection has no payload indexes yet; the search and ingest paths filter on them.
        ensure_payload_indexes(client, collection_name=physical)

    logger.info("Creating alias %s -> %s", alias, physical)
    client.update_collection_aliases(
        change_aliases_operations=[
            CreateAliasOperation(
                create_alias=CreateAlias(collection_name=physical, alias_name=alias)
            )
        ]
    )
    return "created collection and alias" if created_collection else "created alias"


def register_catalogue_sources(store: StoreDB, sources: dict) -> list[str]:
    """
    Register every catalogue source the store does not hold yet, as a kind='registry' row.

    An id already present, in any kind and any letter case, is left untouched, so a second run registers
    nothing. Prints one line per source registered and returns the ids registered, in catalogue order.
    """
    registered: list[str] = []
    for source_id, entry in sources.items():
        if store.source_by_id(source_id) is not None:
            continue
        store.register_source(
            source_id,
            entry["connector"],
            kind="registry",
            owner=None,
            secret_hash=None,
            owner_binding=entry["owner_binding"],
        )
        print(f"registered catalogue source {source_id} as kind=registry")
        registered.append(source_id)
    return registered


def prune_unused_seed_sources(store: StoreDB, state: StateDB, sources: dict) -> list[str]:
    """
    Remove each registry source row that the catalogue does not name and that no data refers to.

    A row is removed only when every check below passes; otherwise it is kept, and nothing is printed for it:
      - kind is 'registry' (an endpoint row is never touched here);
      - its id is not in the catalogue, compared case-insensitively (the ids just registered by
        register_catalogue_sources() count as wanted);
      - it holds no secret hash (defence in depth: the store's own guard refuses that too);
      - it has no intake rows (store.intake_for_source), i.e. no endpoint-style request;
      - no project names it as home source (store.project_count_for_home_source);
      - no ingestion_queue row carries its id (state.count_rows_for_source).

    Qdrant points are not queried, and that is sound here. Every point this registry writes to Qdrant
    comes from a completed ingestion_queue row (ragnart/ingest.py's upsert path) or, for an endpoint
    source, from a completed intake row. Both are checked above (zero queue rows, zero intake rows), so
    zero of each proves zero points carrying this source_id. No other path writes such a point, so a
    separate Qdrant query would add nothing.

    Prints one line per source pruned and returns the ids pruned.
    """
    wanted = {source_id.casefold() for source_id in sources}
    pruned: list[str] = []
    for row in store.sources_full():
        source_id = row["id"]
        if row["kind"] != "registry":
            continue
        if source_id.casefold() in wanted:
            continue
        if row["secret_hash"] is not None:
            continue
        if len(store.intake_for_source(source_id)) > 0:
            continue
        if store.project_count_for_home_source(source_id) > 0:
            continue
        if state.count_rows_for_source(source_id) > 0:
            continue
        if store.remove_registry_source(source_id):
            print(f"pruned unused seed source {source_id}")
            pruned.append(source_id)
    return pruned


def reconcile_sources(config: dict) -> None:
    """
    Register the catalogue's sources and prune the unused seed rows, in the store and the queue database.

    Both databases are opened writable, as in stamp_identity(), which runs first and has already checked the
    registry's name. Registration runs before pruning, so a catalogue source is never pruned.
    """
    store = StoreDB(store_db_path(config))
    state = StateDB(state_db_path(config))
    try:
        register_catalogue_sources(store, config["sources"])
        prune_unused_seed_sources(store, state, config["sources"])
    finally:
        state.close()
        store.close()


def _read_identity_names(path: str) -> tuple[str | None, str | None]:
    """
    Return (registry_name, legacy registrar_name) from the meta table of an existing database, read-only.

    Opened through a mode=ro URI: no migration runs, no file is created, nothing is written. A database
    with no meta table yet returns (None, None). Any other failure to read it is refused.
    """
    uri = Path(path).absolute().as_uri() + "?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.OperationalError as exc:
        raise RegistryIdentityError(f"cannot read the registry identity of {path}: {exc}") from exc
    try:
        rows = dict(
            conn.execute(
                "SELECT key, value FROM meta WHERE key IN ('registry_name', 'registrar_name')"
            ).fetchall()
        )
    except sqlite3.OperationalError as exc:
        if "no such table" in str(exc):
            return None, None
        raise RegistryIdentityError(f"cannot read the registry identity of {path}: {exc}") from exc
    finally:
        conn.close()
    return rows.get("registry_name"), rows.get("registrar_name")


def check_identity_before_qdrant(config: dict) -> None:
    """
    Refuse, before any Qdrant call, a local database that belongs to another registry.

    Checks each of store.db and rag_state.db that exists (a missing file is skipped, never created). A
    registry_name other than the configured one is refused. A database with no registry_name, but still
    carrying the legacy key registrar_name with a different value, is refused too. A database with no
    name yet passes; stamp_identity() stamps it later.
    """
    registry_name = config["registry"]["name"]
    for path in (store_db_path(config), state_db_path(config)):
        if not Path(path).exists():
            continue
        current, legacy = _read_identity_names(path)
        if current is not None and current != registry_name:
            raise RegistryIdentityError(
                f"this database belongs to registry {current!r}, but the configuration names "
                f"{registry_name!r}: check registry.name and the database path"
            )
        if current is None and legacy is not None and legacy != registry_name:
            raise RegistryIdentityError(
                f"this database still carries the legacy identity key 'registrar_name' ({legacy!r}), but the "
                f"configuration names {registry_name!r}: check registry.name and the database path"
            )


def stamp_identity(config: dict) -> None:
    """
    Write the registry's name into the meta table of both local databases, the queue and the store.

    This is the one-time setup's share of the identity (ragnart/identity.py): after it, every start
    finds the name it expects. A database that already carries a different name raises
    RegistryIdentityError, and nothing is overwritten. Both databases are opened writable here, which
    also applies their pending migrations, so this tool is run before the first service start.
    """
    registry_name = config["registry"]["name"]
    state = StateDB(state_db_path(config))
    try:
        state.check_or_set_identity(registry_name)
    finally:
        state.close()
    store = StoreDB(store_db_path(config))
    try:
        store.check_or_set_identity(registry_name)
    finally:
        store.close()


def main(argv: list[str] | None = None) -> int:
    """Read the configuration, pre-check the identity, set up the alias on the configured Qdrant, stamp the identity, and return the exit code."""
    parser = argparse.ArgumentParser(description="Create the registry's Qdrant alias and store its identity (one-time setup).")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        config = load_config(args.config)
        alias = alias_name(config["registry"]["name"])
        physical = config["rag"]["qdrant_collection"]
        check_identity_before_qdrant(config)
        client = get_client(config["rag"]["qdrant_url"])
        outcome = setup_alias(client, alias, physical)
        stamp_identity(config)
        reconcile_sources(config)
    except (ConfigError, SetupError, RegistryIdentityError, ValueError) as exc:
        print(f"rag_registry_setup: {exc}", file=sys.stderr)
        return 1
    print(f"{alias} -> {physical}: {outcome}; identity stored in the queue and the store")
    return 0


if __name__ == "__main__":
    sys.exit(main())
