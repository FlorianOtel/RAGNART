#!/usr/bin/env python3
"""
One-time setup of a registrar's Qdrant alias (v0.4b, session S1).

Creates the alias <registrar>--documents, which points at the registrar's physical collection
(rag.qdrant_collection). This is the ONLY place that creates the alias. A normal start (search
service, ingest API, intake worker, writing tools) never creates it: it refuses to start when the
alias is missing or points elsewhere (ragnart/collection.py check_alias).

Behaviour, by what already exists in Qdrant:
  - the alias already points at the configured collection: nothing is changed ("already in place");
  - the alias name is a real collection, or the alias points at another collection: refused;
  - the physical collection is missing: it is created with the documents schema, then the alias;
  - the physical collection exists: only the alias is created. Its payload indexes are not touched.

It then writes the registrar's name into the meta table of the queue database and of the registry
(ragnart/identity.py). A store already carrying another name is refused, and nothing is overwritten.

Then it reconciles the registry's source rows with the configured catalogue (the `sources` mapping):
  - registers every catalogue source that is not yet in the registry, as a kind='registrar' row, and
    prints one line per source registered;
  - prunes each registrar seed row that the catalogue no longer names and that is unused, and prints
    one line per source pruned. A seed row is pruned only when ALL of these hold: it is not in the
    catalogue (compared case-insensitively); it holds no secret hash; it has no intake rows; no project
    names it as home source; and no ingestion_queue row carries its id. Endpoint rows are never pruned.

Running it again after success changes nothing, so it is safe to repeat.

Usage (run from the repo root; the configuration comes from RAGNART_CONFIG or --config):
    python utils/rag_registrar_setup.py [--config PATH]
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from qdrant_client.models import CreateAlias, CreateAliasOperation

from ragnart.collection import alias_name, create_physical_collection, ensure_payload_indexes, get_client
from ragnart.config import ConfigError, load_config, registry_db_path, state_db_path
from ragnart.identity import RegistrarIdentityError
from ragnart.registry import RegistryDB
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


def register_catalogue_sources(registry: RegistryDB, sources: dict) -> list[str]:
    """
    Register every catalogue source the registry does not hold yet, as a kind='registrar' row.

    An id already present, in any kind and any letter case, is left untouched, so a second run registers
    nothing. Prints one line per source registered and returns the ids registered, in catalogue order.
    """
    registered: list[str] = []
    for source_id, entry in sources.items():
        if registry.source_by_id(source_id) is not None:
            continue
        registry.register_source(
            source_id,
            entry["connector"],
            kind="registrar",
            owner=None,
            secret_hash=None,
            owner_binding=entry["owner_binding"],
        )
        print(f"registered catalogue source {source_id} as kind=registrar")
        registered.append(source_id)
    return registered


def prune_unused_seed_sources(registry: RegistryDB, state: StateDB, sources: dict) -> list[str]:
    """
    Remove each registrar source row that the catalogue does not name and that no data refers to.

    A row is removed only when every check below passes; otherwise it is kept, and nothing is printed for it:
      - kind is 'registrar' (an endpoint row is never touched here);
      - its id is not in the catalogue, compared case-insensitively (the ids just registered by
        register_catalogue_sources() count as wanted);
      - it holds no secret hash (defence in depth: the registry's own guard refuses that too);
      - it has no intake rows (registry.intake_for_source), i.e. no endpoint-style request;
      - no project names it as home source (registry.project_count_for_home_source);
      - no ingestion_queue row carries its id (state.count_rows_for_source).

    Qdrant points are not queried, and that is sound here. Every point this registrar writes to Qdrant
    comes from a completed ingestion_queue row (ragnart/ingest.py's upsert path) or, for an endpoint
    source, from a completed intake row. Both are checked above (zero queue rows, zero intake rows), so
    zero of each proves zero points carrying this source_id. No other path writes such a point, so a
    separate Qdrant query would add nothing.

    Prints one line per source pruned and returns the ids pruned.
    """
    wanted = {source_id.casefold() for source_id in sources}
    pruned: list[str] = []
    for row in registry.sources_full():
        source_id = row["id"]
        if row["kind"] != "registrar":
            continue
        if source_id.casefold() in wanted:
            continue
        if row["secret_hash"] is not None:
            continue
        if len(registry.intake_for_source(source_id)) > 0:
            continue
        if registry.project_count_for_home_source(source_id) > 0:
            continue
        if state.count_rows_for_source(source_id) > 0:
            continue
        if registry.remove_registrar_source(source_id):
            print(f"pruned unused seed source {source_id}")
            pruned.append(source_id)
    return pruned


def reconcile_sources(config: dict) -> None:
    """
    Register the catalogue's sources and prune the unused seed rows, in the registry and the queue database.

    Both stores are opened writable, as in stamp_identity(), which runs first and has already checked the
    registrar's name. Registration runs before pruning, so a catalogue source is never pruned.
    """
    registry = RegistryDB(registry_db_path(config))
    state = StateDB(state_db_path(config))
    try:
        register_catalogue_sources(registry, config["sources"])
        prune_unused_seed_sources(registry, state, config["sources"])
    finally:
        state.close()
        registry.close()


def stamp_identity(config: dict) -> None:
    """
    Write the registrar's name into the meta table of both local stores, the queue and the registry.

    This is the one-time setup's share of the identity (ragnart/identity.py): after it, every start
    finds the name it expects. A store that already carries a different name raises
    RegistrarIdentityError, and nothing is overwritten. Both stores are opened writable here, which
    also applies their pending migrations, so this tool is run before the first service start.
    """
    registrar_name = config["registrar"]["name"]
    state = StateDB(state_db_path(config))
    try:
        state.check_or_set_identity(registrar_name)
    finally:
        state.close()
    registry = RegistryDB(registry_db_path(config))
    try:
        registry.check_or_set_identity(registrar_name)
    finally:
        registry.close()


def main(argv: list[str] | None = None) -> int:
    """Read the configuration, set up the alias on the configured Qdrant, stamp the identity, and return the exit code."""
    parser = argparse.ArgumentParser(description="Create the registrar's Qdrant alias and store its identity (one-time setup).")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG)")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        config = load_config(args.config)
        alias = alias_name(config["registrar"]["name"])
        physical = config["rag"]["qdrant_collection"]
        client = get_client(config["rag"]["qdrant_url"])
        outcome = setup_alias(client, alias, physical)
        stamp_identity(config)
        reconcile_sources(config)
    except (ConfigError, SetupError, RegistrarIdentityError, ValueError) as exc:
        print(f"rag_registrar_setup: {exc}", file=sys.stderr)
        return 1
    print(f"{alias} -> {physical}: {outcome}; identity stored in the queue and the registry")
    return 0


if __name__ == "__main__":
    sys.exit(main())
