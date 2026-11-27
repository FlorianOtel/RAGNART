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
    except (ConfigError, SetupError, RegistrarIdentityError) as exc:
        print(f"rag_registrar_setup: {exc}", file=sys.stderr)
        return 1
    print(f"{alias} -> {physical}: {outcome}; identity stored in the queue and the registry")
    return 0


if __name__ == "__main__":
    sys.exit(main())
