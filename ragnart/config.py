"""
The configuration loader: the one place that finds and validates a registry's ragnart.yaml (v0.4b, S1).

A deployment has no default configuration path. Every entry point names its configuration in one of
two ways:
  - the `--config PATH` option, where the command offers one;
  - the `RAGNART_CONFIG` environment variable (a per-host shell variable, or a unit's Environment=); or
  - the pointer file `~/.ragnart/config-path` (one line: the absolute path of ragnart.yaml).

With none of them, resolve_config_path() refuses. Nothing falls back to a built-in host or address.

Run as `python -m ragnart.config get <dotted.key> [--config PATH]` to print one value, for the
generic shell scripts under scripts/, which read every deployment value through this command.
`get sqlite_dir` prints the effective folder, the configured value or the default.

Optional key (v0.4b S3b, D62). sqlite_dir is not in _REQUIRED_KEYS. When it is set, it is the folder that
holds the two SQLite databases, rag_state.db and store.db, in place of {db_base_path}/sqlite. No other file
moves: spool, logs, locks and DR snapshots stay under db_base_path. A configuration without the key is unchanged.

Required-key audit (v0.4b S2). Every key in _REQUIRED_KEYS is registry-level infrastructure that a
registry needs whichever connectors its catalogue uses: registry.name, db_base_path, the rag.qdrant_*
and rag.embedding_model and rag.ollama_url keys, rag.rerank.server_url, rag.ingest_lock,
rag.nas_ingest.lock and rag.nas_ingest.registry_url, auth.mode (v0.4b S3: the search API's
authentication mode, with no default, D54), and sources. rag.opencode_api_url is the one
connector-specific key, so load_config() requires it only when the catalogue has an opencode source.
claude_chats.roots and the users/shared blocks are not in _REQUIRED_KEYS: scan_claude_chats degrades
gracefully when they are absent. That asymmetry predates v0.4b and is left as it is.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any

import yaml

from .catalogue import CONNECTOR_OPENCODE, CatalogueError, ids_for_connector, validate_catalogue
from .connector_decl import DeclarationError, declared_connectors, declared_schemes, web_excluded_hosts, web_hosts
from .schema import validate_registry_name

# The environment variable that names the configuration file when --config is not given.
RAGNART_CONFIG_ENV = "RAGNART_CONFIG"

# The per-user pointer file, read when neither --config nor RAGNART_CONFIG names the configuration. It holds
# one line: the absolute path of ragnart.yaml. It is expanded at each call, so a test can redirect HOME.
CONFIG_POINTER_PATH = "~/.ragnart/config-path"

# The keys every configuration must contain, as dotted paths. These are host and identity values
# only: a tuning knob (top_k, a rerank weight, a threshold) keeps its default in the code and is
# never listed here. rag.nas_ingest.registry_url is the URL of the registry's ingestion API, which
# the NAS-side scripts and the notebook commands call; it replaces the former rag.nas_ingest.registrar_url key
# (and, before that, rag.nas_ingest.hub_url).
# A connector-specific key is NOT listed here: rag.opencode_api_url is required only when the catalogue
# holds an opencode source (see load_config). The audit of the other keys is in the module docstring.
_REQUIRED_KEYS: tuple[str, ...] = (
    "registry.name",
    "db_base_path",
    "rag.qdrant_url",
    "rag.qdrant_collection",
    "rag.embedding_model",
    "rag.ollama_url",
    "rag.rerank.server_url",
    # The picture-description server (multimodal-RAG S1, p2). Required in every registry configuration: the
    # model itself is pinned in code (ragnart/schema.py PICTURE_DESCRIPTION_MODEL). Client and endpoint configurations
    # are read by other loaders (client.yaml, endpoint.yaml) and do not require it.
    "image_description.server_url",
    "rag.ingest_lock",
    "rag.nas_ingest.lock",
    "rag.nas_ingest.registry_url",
    # The registry's intake policy: the file types it ingests (ragnart/scanner.py, ragnart/ingest_api.py). A
    # configuration without it is refused here, with the key named, rather than failing later with a KeyError. The
    # core's capability is the table in ragnart/schema.py (`ragnart types`); this list is only the policy.
    "rag.scanner.include_extensions",
    # The search API's authentication mode. There is no default: a configuration must name it (D54).
    # ragnart/auth.py accepts only 'shared-secret' and refuses any other value when the service starts.
    "auth.mode",
    "sources",
)


class ConfigError(Exception):
    """A configuration is missing, unreadable, or lacks a required key. The message names the cause."""


# The optional key that names the URI schemes this registry accepts as external origins on `add --origin` (D74):
# external_origins: {schemes: [...]}. Absent, null, or an empty list means no scheme is accepted. The mechanism is
# core; each instance supplies its own list. Schemes are compared lowercased, as RFC 3986 schemes are.
_EXTERNAL_ORIGINS_KEY = "external_origins"
_SCHEME_PATTERN = re.compile(r"[a-z][a-z0-9+.-]*")


def _external_schemes(data: dict, where: str) -> frozenset[str]:
    """
    Return the lowercased schemes of the external_origins.schemes list in `data`, validated.

    `where` names the configuration in each refusal. A non-mapping external_origins, a schemes value that is not a
    list, an entry that is not a string, and an entry that is not a scheme after lowercasing, are each a ConfigError
    that names the entry.
    """
    block = data.get(_EXTERNAL_ORIGINS_KEY)
    if block is None:
        return frozenset()
    if not isinstance(block, dict):
        raise ConfigError(f"configuration {where}: the key '{_EXTERNAL_ORIGINS_KEY}' must be a mapping with a 'schemes' list")
    schemes = block.get("schemes")
    if schemes is None:
        return frozenset()
    if not isinstance(schemes, list):
        raise ConfigError(f"configuration {where}: the key '{_EXTERNAL_ORIGINS_KEY}.schemes' must be a list of URI schemes")
    allowed: set[str] = set()
    for entry in schemes:
        if not isinstance(entry, str):
            raise ConfigError(
                f"configuration {where}: the entry {entry!r} of '{_EXTERNAL_ORIGINS_KEY}.schemes' is not a string"
            )
        folded = entry.lower()
        if not _SCHEME_PATTERN.fullmatch(folded):
            raise ConfigError(
                f"configuration {where}: the entry {entry!r} of '{_EXTERNAL_ORIGINS_KEY}.schemes' is not a URI scheme "
                "(a letter, then letters, digits, '+', '-' or '.')"
            )
        allowed.add(folded)
    return frozenset(allowed)


def external_origin_schemes(config: dict) -> frozenset[str]:
    """
    Return the URI schemes this registry accepts on `add --origin`, lowercased (D74): the external_origins.schemes
    list, united with the schemes of the declared connectors (ragnart/connector_decl.py). The empty set accepts none.

    The same validation as load_config() applies, so a malformed block is a ConfigError here too.
    """
    legacy = _external_schemes(config, "(in memory)")
    try:
        declared = declared_schemes(config)
    except DeclarationError as exc:
        raise ConfigError(f"configuration (in memory): {exc}") from exc
    return legacy | declared


def resolve_config_path(explicit: str | None = None) -> Path:
    """
    Return the configuration path, in this order:
      1. the explicit `--config` value, if given;
      2. the RAGNART_CONFIG environment variable, if set;
      3. the pointer file CONFIG_POINTER_PATH, if it exists.

    The pointer file holds one line: the absolute path of the registry's ragnart.yaml. Surrounding whitespace
    is stripped and a leading `~` is expanded. A relative value, or a value naming a missing file, is refused
    with a ConfigError that names the pointer and the value (or the target).

    With none of the three, ConfigError says how to name one. There is no default path.
    The configuration file itself is not opened here; load_config() does that.
    """
    # An explicit value wins over the environment, so one command can point elsewhere.
    if explicit:
        return Path(explicit)
    from_env = os.environ.get(RAGNART_CONFIG_ENV)
    if from_env:
        return Path(from_env)
    pointer = Path(CONFIG_POINTER_PATH).expanduser()
    if pointer.exists():
        return _read_pointer(pointer)
    raise ConfigError(
        f"no configuration given: pass --config PATH, set {RAGNART_CONFIG_ENV}, "
        f"or write the configuration path into {CONFIG_POINTER_PATH}"
    )


def _read_pointer(pointer: Path) -> Path:
    """
    Return the configuration path named by the pointer file. Refuses an unreadable, empty, relative or missing target.

    Every refusal names the pointer file, and names the value or the target, so the operator sees what to fix.
    """
    try:
        value = pointer.read_text().strip()
    except OSError as exc:
        raise ConfigError(f"cannot read configuration pointer {CONFIG_POINTER_PATH}: {exc}") from exc
    if not value:
        raise ConfigError(f"configuration pointer {CONFIG_POINTER_PATH} is empty; write the absolute path of ragnart.yaml into it")
    target = Path(value).expanduser()
    if not target.is_absolute():
        raise ConfigError(
            f"configuration pointer {CONFIG_POINTER_PATH} must hold an absolute path, not '{value}'"
        )
    if not target.exists():
        raise ConfigError(
            f"configuration pointer {CONFIG_POINTER_PATH} names {target}, which does not exist"
        )
    return target


def _checked_include_extensions(data: dict, where: str) -> list[str]:
    """
    Return rag.scanner.include_extensions, checked for shape: a non-empty list whose every entry is a non-empty string
    starting with a dot followed by an extension (".pdf"; a bare "." names no extension and is refused). A malformed
    entry refuses the start, and the message names it. The list is only checked, never changed: it is the registry's
    intake policy, not the core's capability (ragnart types).
    """
    entries = _lookup(data, "rag.scanner.include_extensions")
    if not isinstance(entries, list):
        raise ConfigError(f"configuration {where}: the key 'rag.scanner.include_extensions' must be a list of extensions")
    for entry in entries:
        if not isinstance(entry, str) or entry in ("", ".") or not entry.startswith("."):
            raise ConfigError(
                f"configuration {where}: the entry {entry!r} in 'rag.scanner.include_extensions' must be a non-empty "
                "string starting with a dot, such as \".pdf\""
            )
    return entries


def _lookup(data: dict, dotted: str) -> Any:
    """
    Return the value at a dotted key such as 'rag.nas_ingest.lock'.

    Raises ConfigError naming the full key when any level is missing or is not a mapping.
    """
    node: Any = data
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            raise ConfigError(f"configuration is missing the required key '{dotted}'")
        node = node[part]
    return node


def load_config(path: str | None = None) -> dict:
    """
    Load and validate a configuration file, and return it as a dict.

    The path comes from resolve_config_path(path). Every key in _REQUIRED_KEYS must be present and
    not empty. The `sources` catalogue, for example, must not be an empty list or mapping.
    """
    config_path = resolve_config_path(path)
    try:
        with open(config_path) as f:
            data = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read configuration {config_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"configuration {config_path} is not a YAML mapping")
    # The keys were called rag.nas_ingest.hub_url, then rag.nas_ingest.registrar_url, and the registrar block
    # registrar:, before the renames. Refuse each one by name, so the operator is told exactly what to rename,
    # rather than getting a generic missing-key message.
    rag_block = data.get("rag")
    nas_ingest = rag_block.get("nas_ingest") if isinstance(rag_block, dict) else None
    if isinstance(nas_ingest, dict) and "hub_url" in nas_ingest:
        raise ConfigError(
            f"configuration {config_path}: the key 'rag.nas_ingest.hub_url' was renamed to "
            f"'rag.nas_ingest.registry_url'; rename it in {config_path}"
        )
    if isinstance(nas_ingest, dict) and "registrar_url" in nas_ingest:
        raise ConfigError(
            f"configuration {config_path}: the key 'rag.nas_ingest.registrar_url' was renamed to "
            f"'rag.nas_ingest.registry_url'; rename it in {config_path}"
        )
    if "registrar" in data:
        raise ConfigError(
            f"configuration {config_path}: the key 'registrar' was renamed to 'registry'; rename it in {config_path}"
        )
    for dotted in _REQUIRED_KEYS:
        value = _lookup(data, dotted)
        # None, an empty string, an empty list or an empty mapping all count as not set.
        if value in (None, "", [], {}):
            raise ConfigError(f"configuration key '{dotted}' must not be empty")
    # The registry name has its own rule (v0.4b S3, ragnart/schema.py): lowercase letters, digits and hyphens,
    # and not a reserved word. A name that fails it is refused here, with the key and the reason named.
    try:
        validate_registry_name(data["registry"]["name"])
    except ValueError as exc:
        raise ConfigError(f"configuration {config_path}: the key 'registry.name' is refused: {exc}") from exc
    # The source catalogue has its own rules (connector, projects, owner_binding, ids). A bad catalogue
    # refuses the start, and the message names every bad entry. CatalogueError is re-raised as ConfigError
    # so that every caller handles one exception type for a bad configuration.
    # The declared connectors (ragnart/connector_decl.py) are checked by shape here, and their fetchers are not
    # imported. A configuration that still has rag.url_fetchers is refused here, by name. A declared connector is
    # not a catalogue connector: its sources are endpoint sources in the store, so the catalogue does not name it.
    try:
        declared_connectors(data, base_dir=config_path.parent)
        web_hosts(data)
        web_excluded_hosts(data)
    except DeclarationError as exc:
        raise ConfigError(f"configuration {config_path}: {exc}") from exc
    try:
        validate_catalogue(data["sources"])
    except CatalogueError as exc:
        raise ConfigError(f"configuration {config_path}: {exc}") from exc
    # rag.opencode_api_url is needed only when a catalogue source is read through the opencode connector.
    # A registry without one (the aws registry, for example) may omit the key. When an opencode source
    # is present, the key must be set: a missing or empty value is refused, and the message names the key
    # and the source ids. data["rag"] is a mapping here, because the required-key loop above read rag.*.
    opencode_ids = ids_for_connector(data["sources"], CONNECTOR_OPENCODE)
    if opencode_ids and data["rag"].get("opencode_api_url") in (None, "", [], {}):
        raise ConfigError(
            "configuration key 'rag.opencode_api_url' must be set and not empty: the catalogue has an "
            f"opencode source ({', '.join(opencode_ids)})"
        )
    # The external-origin schemes (D74) are optional; a malformed block refuses the start, naming the entry.
    _external_schemes(data, str(config_path))
    _checked_include_extensions(data, str(config_path))
    return data


def shared_owner(config: dict) -> str | None:
    """
    Return the owner whose content every user's search also includes: the optional shared.owner key.

    None when the key (or the shared block) is absent or empty: a search is then filtered on the
    requesting user's owner only.
    """
    shared = config.get("shared")
    if not isinstance(shared, dict):
        return None
    owner = shared.get("owner")
    return str(owner) if owner else None


def sqlite_dir(config: dict) -> str:
    """
    Return the folder of the two SQLite databases: the sqlite_dir key when it is set, else {db_base_path}/sqlite.

    Only rag_state.db and store.db live here. The rest of db_base_path stays where it is, so a registry can
    keep its databases on local disk (SQLite in WAL mode is unsafe on NFS, D62) without moving anything else.
    """
    configured = config.get("sqlite_dir")
    if configured:
        return str(configured)
    return f"{config['db_base_path']}/sqlite"


def state_db_path(config: dict) -> str:
    """Return the ingestion-queue database path: {sqlite_dir}/rag_state.db (default {db_base_path}/sqlite)."""
    return f"{sqlite_dir(config)}/rag_state.db"


def store_db_path(config: dict) -> str:
    """
    Return the store database path: {sqlite_dir}/store.db (default {db_base_path}/sqlite).

    Every caller goes through this function, so the checks against the old file names live here too.
    A deployment that still holds sqlite/registry.db (the name before the store rename) or
    sqlite/hub_registry.db (the file name used before v0.4b) must be renamed by hand first.
    The checks look in the same folder as the store (the configured sqlite_dir, if set).
    Refusing here stops any caller from creating an empty store.db beside the old file, which would
    silently start a store with no sources.
    """
    folder = sqlite_dir(config)
    path = f"{folder}/store.db"
    legacy_path = f"{folder}/registry.db"
    hub_path = f"{folder}/hub_registry.db"
    if not os.path.exists(path) and os.path.exists(legacy_path):
        raise ConfigError(
            f"found {legacy_path} but no {path}: the store file was renamed in v0.4b. "
            "Rename sqlite/registry.db to sqlite/store.db (and remove/rename its -wal and -shm files), then start again."
        )
    if not os.path.exists(path) and not os.path.exists(legacy_path) and os.path.exists(hub_path):
        raise ConfigError(
            f"found {hub_path} but no {path}: the store was renamed in v0.4b. "
            "Rename sqlite/hub_registry.db to sqlite/store.db (and remove its -wal and -shm files), then start again."
        )
    return path


def _print_value(value: Any) -> None:
    """Print a scalar config value on its own line. A mapping or list is refused: scripts need scalars."""
    if isinstance(value, (dict, list)):
        raise ConfigError("the key names a mapping or list, not a single value")
    print(value)


def main(argv: list[str] | None = None) -> int:
    """
    Command-line entry point: `get <dotted.key> [--config PATH]` prints one configuration value.

    Returns the process exit code: 0 on success, 1 when the configuration or the key is refused.
    """
    parser = argparse.ArgumentParser(prog="python -m ragnart.config")
    subparsers = parser.add_subparsers(dest="command", required=True)
    get_parser = subparsers.add_parser("get", help="print one configuration value")
    get_parser.add_argument("key", help="dotted key, e.g. rag.qdrant_url")
    get_parser.add_argument(
        "--config", default=None, help=f"configuration file (default: ${RAGNART_CONFIG_ENV}, then ~/.ragnart/config-path)",
    )
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
        if args.key == "sqlite_dir":
            # The one key with a default: print the folder that is in use, configured or not.
            _print_value(sqlite_dir(config))
        else:
            _print_value(_lookup(config, args.key))
    except ConfigError as exc:
        print(f"ragnart.config: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
