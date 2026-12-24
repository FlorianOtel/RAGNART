"""
Connectors declared in the registry configuration: the top-level `connectors` list of ragnart.yaml.

An instance adds its own connectors here, beyond the built-in ones. Each entry names a connector type, the URI schemes
whose items the connector owns, the http or https host globs it resolves, and the fetcher that reads an item:

  connectors:
    - type: examplestore
      schemes: ["examplestore"]
      hosts: ["*.example.com"]
      fetcher: "/path/to/fetchers/examplestore.py:fetch"

  type:     a name of lowercase letters, digits or '-', starting with a letter. It is not a built-in type
            (filesystem, claude_code, opencode, web, file) and it is unique among the declared connectors.
  schemes:  optional, a list of bare URI schemes (not composite), compared lowercased. http and https are the built-in
            web connector's; file is the built-in file connector's. A composite scheme such as slack+https is refused:
            the connector owns its composite schemes from its type (D102, owned_schemes).
  hosts:    optional, a list of host globs, matched case-insensitively. The first entry whose glob matches a
            http or https URL's host is the one that fetches it.
  fetcher:  "<file.py>:<callable>" or "<package.module>:<callable>". A relative file path resolves against the folder
            of the configuration file. The callable is loaded when it is first needed (ragnart/url_fetch.py
            load_callable), not when the configuration is read.
  multi_part: optional, yes or no (default no): whether one fetch of an origin returns several fragments. Recorded and
            shown, not built yet: a multi-part fetch is refused (ragnart/origin_fetch.py).
  item_type: optional, the same reference form as fetcher. The callable is item_type(uri) -> str | None: a lower-case
            extension ("docx") of an item this connector claims, or None when it does not know. It is loaded only when
            a capability check needs the item's type (ragnart/capability_resolve.py). Without it, or when it returns
            None, the type is the extension of the URI's last path segment.

An entry needs neither schemes nor hosts: a connector whose items are keyed only by its derived composite schemes
declares neither. A declared connector's items are submitted, and their payload is bytes.

Origins must be openable (D97, LF-10, D102): every origin of every item names a location the operator can open. A
connector that keys its items by an external URI gives their origin as `<type>+<url>`, the connector's type, '+', then
an absolute http, https or file URL (ragnart/connector_scheme.py split_connector_scheme, opened_url). The connector
owns `<type>+http`, `<type>+https` and `<type>+file` from its type alone (owned_schemes): they are not listed in
schemes, and a composite scheme listed there is refused at load. The prefix names the system that owns the item, never
the item's kind: a mail and a calendar event of one system share one connector, and the kind is in the URL path. fsck
check 7 reports an origin that is not openable.

The built-in web connector's hosts. The optional top-level `web_connector` key names the http or https host globs the
web connector claims when a fetch names an item, and the host globs it never claims:

  web_connector:
    hosts: ["*.example.com"]
    exclude_hosts: ["video.example.com"]

Without `hosts` the web connector claims every host ("*"). `hosts: []` claims none. Without `exclude_hosts` nothing is
excluded. An excluded host is never claimed by the web connector, even when `hosts` or the default matches it; a
declared connector whose host glob matches it still claims it. web_hosts() reads `hosts`, and web_excluded_hosts()
reads `exclude_hosts`.

Submitted connectors. A declared connector's items are submitted (ragnart/catalogue.py is_submitted_connector), and so
are the items of the built-in web connector. submitted_connectors() maps each of them to the URI schemes it owns
(owned_schemes: its bare schemes and its derived composites), and submitted_connector_for_key() answers which one owns a
key. The ingestion API and the intake use these; neither
reads a fetcher.

This module imports only the standard library, ragnart.catalogue and ragnart.schema, so the configuration loader and
the ingestion API can read it without loading any fetcher or the ingestion code.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .catalogue import CONNECTOR_TYPES, CONNECTOR_WEB
from .connector_scheme import OPENABLE_INNER_SCHEMES, split_connector_scheme
from .schema import (
    CAPABILITY_TYPES,
    CLAUDE_KEY_PREFIX,
    OPENCODE_KEY_PREFIX,
    RAGNART_KEY_PREFIX,
    URL_TARGET_TEXT_TYPES,
)

# The top-level key that declares the connectors.
CONNECTORS_KEY = "connectors"

# The key that held the fetchers before the declaration (ragnart/url_fetch.py, D89). Refused by name at load.
LEGACY_URL_FETCHERS_KEY = "url_fetchers"

# The top-level key that names the hosts the built-in web connector claims, and the hosts it claims without the key.
WEB_CONNECTOR_KEY = "web_connector"
DEFAULT_WEB_HOSTS: tuple[str, ...] = ("*",)

# The keys of the web_connector block.
_WEB_CONNECTOR_KEYS = frozenset({"hosts", "exclude_hosts"})

# The keys of one declared connector entry. item_type is optional (the item type hook, D93); multi_part is optional and
# defaults to no (D100).
_ENTRY_KEYS = frozenset({"type", "schemes", "hosts", "fetcher", "item_type", "multi_part"})
_REQUIRED_ENTRY_KEYS = frozenset({"type", "fetcher"})

# The key of a connector's capabilities (D93). Accepted only in the client card (allow_capabilities below); a
# registry configuration refuses it as an unknown key.
CAPABILITIES_KEY = "capabilities"

# The operations a capability may name (D93). fetch is never declared: it is derived from the connector's own fetcher
# (D91). cite is reserved for a later capability.
CAPABILITY_OPERATIONS = frozenset({"read", "edit", "live_edit", "render", "observe"})

# The keys of one capability entry, and those it must have.
_CAPABILITY_ENTRY_KEYS = frozenset({"operation", "types", "provider", "notes"})
_REQUIRED_CAPABILITY_KEYS = frozenset({"operation", "types", "provider"})

# The provider forms of a capability entry (D93): an MCP server, optionally with a tool name, a skill, or a CLI.
_PROVIDER_FORMS = (frozenset({"mcp"}), frozenset({"mcp", "tool"}), frozenset({"skill"}), frozenset({"cli"}))

# The keys of a capability-only entry (D93): its type and its capabilities, and no declaration key. Such an entry,
# for a built-in type or for a connector declared in the configuration or elsewhere on the card, enables operations on
# this host; it never declares a connector.
_CAPABILITY_ONLY_KEYS = frozenset({"type", CAPABILITIES_KEY})
_CONNECTOR_ONLY_KEYS = ("schemes", "hosts", "fetcher", "item_type", "multi_part")

_TYPE_PATTERN = re.compile(r"[a-z][a-z0-9-]*")
_SCHEME_PATTERN = re.compile(r"[a-z][a-z0-9+.-]*")

# The schemes of the built-in web connector. A declared connector may not claim them.
_WEB_SCHEMES = frozenset({"http", "https"})
# The scheme of the built-in file connector (bare file:// URIs). A declared connector may not claim it either.
_FILE_SCHEMES = frozenset({"file"})

# The schemes of the key namespaces the registry already has (ragnart://, claude-session://, opencode://). A declared
# connector may not claim them, so no key is owned by two connectors.
_RESERVED_SCHEMES = frozenset(
    prefix[: -len("://")] for prefix in (RAGNART_KEY_PREFIX, CLAUDE_KEY_PREFIX, OPENCODE_KEY_PREFIX)
)


class DeclarationError(ValueError):
    """A `connectors` declaration, or a legacy url_fetchers key, is malformed. The message names the entry."""


@dataclass(frozen=True)
class DeclaredConnector:
    """
    One declared connector: its type, the lowercased bare schemes and host globs it lists, and its fetcher spec.
    owned_schemes adds the composite schemes its type gives it (D102).

    spec is the '<path>:<callable>' or '<module>:<callable>' string, with a relative file path made absolute against
    the configuration's folder when declared_connectors() is given that folder. item_spec is the same form of the
    optional item_type hook (None when the entry has none).
    """

    type: str
    schemes: tuple[str, ...]
    hosts: tuple[str, ...]
    spec: str
    capabilities: tuple[Capability, ...] = ()
    item_spec: str | None = None
    multi_part: bool = False


@dataclass(frozen=True)
class Capability:
    """
    One capability a connector enables on this host (D93): an operation, for the item types it enables it on, performed
    by a named provider. provider is {"mcp": name} (with an optional "tool"), {"skill": name} or {"cli": command}.
    """

    operation: str
    types: frozenset[str]
    provider: dict[str, str]
    notes: str | None


def owned_schemes(connector: DeclaredConnector) -> frozenset[str]:
    """
    The URI schemes a declared connector owns (D102): the bare schemes it lists, and its composite schemes
    `<type>+http`, `<type>+https` and `<type>+file`, derived from its type. Every check of ownership reads this set.
    """
    return frozenset(connector.schemes) | frozenset(f"{connector.type}+{inner}" for inner in OPENABLE_INNER_SCHEMES)


def _capability(entry: object, label: str) -> Capability:
    """Validate one capability entry of a client card's connector (D93) and return it."""
    if not isinstance(entry, dict):
        raise DeclarationError(f"{label} must be a mapping with an operation, types, and a provider")
    unknown = set(entry) - _CAPABILITY_ENTRY_KEYS
    if unknown:
        raise DeclarationError(f"{label}: unknown key(s) {sorted(str(key) for key in unknown)}")
    missing = _REQUIRED_CAPABILITY_KEYS - set(entry)
    if missing:
        raise DeclarationError(f"{label}: missing key(s) {sorted(missing)}")

    operation = entry["operation"]
    if operation == "fetch":
        raise DeclarationError(
            f"{label}: operation 'fetch' is not declared: a connector's fetch is derived from its own fetcher (D91)"
        )
    if operation == "cite":
        raise DeclarationError(f"{label}: operation 'cite' is reserved for a later capability; not yet accepted")
    if not isinstance(operation, str) or operation not in CAPABILITY_OPERATIONS:
        raise DeclarationError(
            f"{label}: operation {operation!r} is not one of {', '.join(sorted(CAPABILITY_OPERATIONS))}"
        )

    types = entry["types"]
    if not isinstance(types, list) or not types:
        raise DeclarationError(f"{label}: types must be a non-empty list of item types")
    listed: list[str] = []
    for item_type in types:
        if not isinstance(item_type, str):
            raise DeclarationError(f"{label}: type {item_type!r} is not a string")
        folded = item_type.strip().lower()
        if folded in URL_TARGET_TEXT_TYPES:
            raise DeclarationError(
                f"{label}: type {folded!r} is Markdown/text: the harness's native tools already enable {operation} "
                "on it; omit it from types"
            )
        if folded not in CAPABILITY_TYPES:
            raise DeclarationError(
                f"{label}: type {folded!r} is not a capability type (one of {', '.join(sorted(CAPABILITY_TYPES))})"
            )
        if folded in listed:
            raise DeclarationError(f"{label}: type {folded!r} is listed twice")
        listed.append(folded)

    provider = entry["provider"]
    if not isinstance(provider, dict) or frozenset(provider) not in _PROVIDER_FORMS:
        raise DeclarationError(
            f"{label}: provider must be one of {{mcp: <name>}} (with an optional tool: <name>), {{skill: <name>}}, "
            "or {cli: <command>}"
        )
    for key, value in provider.items():
        if not isinstance(value, str) or not value.strip():
            raise DeclarationError(f"{label}: provider {key} must be a non-empty string")
    notes = entry.get("notes")
    if notes is not None and (not isinstance(notes, str) or not notes.strip()):
        raise DeclarationError(f"{label}: notes must be a non-empty string when present")

    return Capability(
        operation=operation,
        types=frozenset(listed),
        provider={key: value.strip() for key, value in provider.items()},
        notes=notes.strip() if notes is not None else None,
    )


def connector_capabilities(value: object, label: str) -> tuple[Capability, ...]:
    """
    Validate the capabilities list of one connector entry (D93) and return it. The list is non-empty; each entry is
    checked by _capability, and a (operation, type) pair may appear once.
    """
    if not isinstance(value, list) or not value:
        raise DeclarationError(f"{label}: {CAPABILITIES_KEY} must be a non-empty list of capability entries")
    capabilities: list[Capability] = []
    pairs: set[tuple[str, str]] = set()
    for index, entry in enumerate(value, start=1):
        capability = _capability(entry, f"{label} {CAPABILITIES_KEY} entry {index}")
        for item_type in sorted(capability.types):
            pair = (capability.operation, item_type)
            if pair in pairs:
                raise DeclarationError(
                    f"{label}: {CAPABILITIES_KEY} names the operation {capability.operation!r} for type {item_type!r} twice"
                )
            pairs.add(pair)
        capabilities.append(capability)
    return tuple(capabilities)


def _schemes(value: object, label: str) -> tuple[str, ...]:
    """Return the lowercased schemes of an entry's schemes list (absent gives none), validated."""
    if value is None:
        return ()
    if not isinstance(value, list):
        raise DeclarationError(f"{label}: schemes must be a list of URI schemes")
    schemes: list[str] = []
    for scheme in value:
        if not isinstance(scheme, str):
            raise DeclarationError(f"{label}: scheme {scheme!r} is not a string")
        folded = scheme.lower()
        if not _SCHEME_PATTERN.fullmatch(folded):
            raise DeclarationError(
                f"{label}: scheme {scheme!r} is not a URI scheme (a letter, then letters, digits, '+', '-' or '.')"
            )
        if split_connector_scheme(folded) is not None:
            raise DeclarationError(
                f"{label}: scheme {folded!r} is composite ('<connector>+<url scheme>'); a connector owns its composite "
                "schemes automatically from its type (D102); schemes holds bare schemes only"
            )
        if folded in _WEB_SCHEMES:
            raise DeclarationError(f"{label}: scheme {folded!r} belongs to the built-in web connector")
        if folded in _FILE_SCHEMES:
            raise DeclarationError(f"{label}: scheme {folded!r} belongs to the built-in file connector")
        if folded in _RESERVED_SCHEMES:
            raise DeclarationError(f"{label}: scheme {folded!r} is a key namespace of the registry, not a declarable scheme")
        if folded in schemes:
            raise DeclarationError(f"{label}: scheme {folded!r} is listed twice")
        schemes.append(folded)
    return tuple(schemes)


def _hosts(value: object, label: str, field: str = "hosts") -> tuple[str, ...]:
    """Return the lowercased host globs of a hosts list (absent gives none), validated. field names the key in the message."""
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(host, str) and host.strip() for host in value):
        raise DeclarationError(f"{label}: {field} must be a list of host globs")
    return tuple(host.strip().lower() for host in value)


def _multi_part(value: object, label: str) -> bool:
    """Return an entry's multi_part flag (D100): absent is no, and the value must be a real yes or no (a YAML bool)."""
    if value is None:
        return False
    if not isinstance(value, bool):
        raise DeclarationError(f"{label}: multi_part must be yes or no")
    return value


def _check_spec(spec: object, label: str, field: str = "fetcher") -> str:
    """Check the shape of a callable spec: a string with a ':' and a Python identifier after the last one."""
    if not isinstance(spec, str):
        raise DeclarationError(f"{label}: {field} must be a '<file.py>:<callable>' string")
    module, separator, name = spec.rpartition(":")
    if not separator or not module or not name.isidentifier():
        raise DeclarationError(f"{label}: {field} {spec!r} must be '<file.py>:<callable>' or '<module>:<callable>'")
    return spec


def _resolve(spec: str, base_dir: Path | None, label: str, field: str = "fetcher") -> str:
    """Make a relative file path of a spec absolute against base_dir. Without base_dir it is refused."""
    module, _, name = spec.rpartition(":")
    if not module.endswith(".py"):
        return spec
    path = Path(module).expanduser()
    if path.is_absolute():
        return spec
    if base_dir is None:
        raise DeclarationError(f"{label}: {field} {spec!r} has a relative file path, which needs the configuration's folder")
    return f"{base_dir / path}:{name}"


def _parse(
    cfg: object, base_dir: Path | None, resolve: bool, *, allow_capabilities: bool = False
) -> list[DeclaredConnector]:
    """
    Validate the declaration of a configuration; resolve the fetcher paths only when asked. allow_capabilities accepts
    an optional capabilities key on each non-built-in entry (D93, client card only); without it the key is refused.
    """
    if not isinstance(cfg, dict):
        return []
    rag = cfg.get("rag")
    if isinstance(rag, dict) and LEGACY_URL_FETCHERS_KEY in rag:
        raise DeclarationError(
            f"the key 'rag.{LEGACY_URL_FETCHERS_KEY}' was replaced by the top-level '{CONNECTORS_KEY}' list; "
            f"move each of its entries into '{CONNECTORS_KEY}' as a connector with a type, schemes or hosts, and a fetcher"
        )
    block = cfg.get(CONNECTORS_KEY)
    if block is None:
        return []
    if not isinstance(block, list):
        raise DeclarationError(f"'{CONNECTORS_KEY}' must be a list of declared connector entries")

    declared: list[DeclaredConnector] = []
    seen_types: set[str] = set()
    scheme_owner: dict[str, str] = {}
    for index, entry in enumerate(block, start=1):
        label = f"'{CONNECTORS_KEY}' entry {index}"
        if not isinstance(entry, dict):
            raise DeclarationError(f"{label} must be a mapping with a type and a fetcher")
        allowed_keys = _ENTRY_KEYS | {CAPABILITIES_KEY} if allow_capabilities else _ENTRY_KEYS
        unknown = set(entry) - allowed_keys
        if unknown:
            raise DeclarationError(f"{label}: unknown key(s) {sorted(str(key) for key in unknown)}")
        missing = _REQUIRED_ENTRY_KEYS - set(entry)
        if missing:
            raise DeclarationError(f"{label}: missing key(s) {sorted(missing)}")

        name = entry["type"]
        if isinstance(name, str) and name in CONNECTOR_TYPES:
            raise DeclarationError(f"{label}: type {name!r} is the name of a built-in connector")
        if not isinstance(name, str) or not _TYPE_PATTERN.fullmatch(name):
            raise DeclarationError(
                f"{label}: type {name!r} must be lowercase letters, digits or '-', starting with a letter"
            )
        if name in seen_types:
            raise DeclarationError(f"{label}: type {name!r} is declared twice")
        seen_types.add(name)

        schemes = _schemes(entry.get("schemes"), label)
        hosts = _hosts(entry.get("hosts"), label)
        for scheme in schemes:
            if scheme in scheme_owner:
                raise DeclarationError(
                    f"{label}: scheme {scheme!r} is already owned by connector {scheme_owner[scheme]!r}"
                )
            scheme_owner[scheme] = name

        spec = _check_spec(entry["fetcher"], label)
        item_spec = _check_spec(entry["item_type"], label, "item_type") if entry.get("item_type") is not None else None
        if resolve:
            spec = _resolve(spec, base_dir, label)
            if item_spec is not None:
                item_spec = _resolve(item_spec, base_dir, label, "item_type")
        multi_part = _multi_part(entry.get("multi_part"), label)
        capabilities: tuple[Capability, ...] = ()
        if allow_capabilities and CAPABILITIES_KEY in entry:
            capabilities = connector_capabilities(entry[CAPABILITIES_KEY], label)
        declared.append(
            DeclaredConnector(
                type=name, schemes=schemes, hosts=hosts, spec=spec, capabilities=capabilities, item_spec=item_spec,
                multi_part=multi_part,
            )
        )
    return declared


def declared_connectors(
    cfg: dict, base_dir: Path | None = None, *, allow_capabilities: bool = False
) -> list[DeclaredConnector]:
    """
    Return the declared connectors of a configuration, in the order the file lists them. An absent or empty list gives none.

    Each entry is checked: its shape, its type (a built-in name or a duplicate is refused), its schemes and hosts, and
    its fetcher's shape. The fetcher is not imported here. base_dir is the folder of the configuration file, for a
    relative fetcher path; without it a relative path is refused. allow_capabilities (D93, client card only) accepts a
    capabilities key on an entry; without it the key is refused as unknown.

    Raises DeclarationError, naming the entry, when a declaration is malformed. A configuration that still has
    rag.url_fetchers is refused, with a message that names 'connectors'.
    """
    return _parse(cfg, base_dir, resolve=True, allow_capabilities=allow_capabilities)


def _is_capability_only(entry: object) -> bool:
    """
    True for a client-card entry that only enables capabilities (D93): its type is a built-in type, or its keys are
    exactly type and capabilities. A built-in type with more keys counts too, so capability_only_entries() refuses it by
    name. A non-mapping entry, or one without a string type, is not capability-only.
    """
    if not isinstance(entry, dict) or not isinstance(entry.get("type"), str):
        return False
    return entry["type"] in CONNECTOR_TYPES or set(entry) == _CAPABILITY_ONLY_KEYS


def capability_only_entries(cfg: object) -> dict[str, tuple[Capability, ...]]:
    """
    Return {connector type: its capabilities} for the capability-only entries of a client card's connectors list (D93).
    Such an entry has exactly the keys type and capabilities, for any connector type: a built-in type (filesystem,
    claude_code, opencode, web, file), or a connector declared in the configuration or on the card. It declares no schemes,
    hosts, or fetcher, so it never claims an item and is never submitted; the declaration keeps the connector's own.

    Refused: a built-in type with a connector-only key (schemes, hosts, fetcher, item_type); a missing or empty
    capabilities list; a non-built-in type that is not a declarable name; a type listed twice as capability-only; a type
    that is both a full declared entry and a capability-only entry in the same list (the capabilities go on the full
    entry). A capability-only entry for a type that no source declares is kept here and ignored by resolution.
    A connectors value that is not a list is left to declared_connectors() to refuse, and gives {}.
    """
    if not isinstance(cfg, dict):
        return {}
    block = cfg.get(CONNECTORS_KEY)
    if not isinstance(block, list):
        return {}
    full_types = {
        entry["type"]
        for entry in block
        if isinstance(entry, dict) and isinstance(entry.get("type"), str) and not _is_capability_only(entry)
    }
    found: dict[str, tuple[Capability, ...]] = {}
    for index, entry in enumerate(block, start=1):
        if not _is_capability_only(entry):
            continue
        name = entry["type"]
        if name in CONNECTOR_TYPES:
            label = f"'{CONNECTORS_KEY}' entry {index} (built-in connector {name!r})"
        else:
            label = f"'{CONNECTORS_KEY}' entry {index} (capability-only entry for type {name!r})"
        present = [key for key in _CONNECTOR_ONLY_KEYS if key in entry]
        if present:
            where = 'for a built-in connector' if name in CONNECTOR_TYPES else 'on a capability-only entry'
            raise DeclarationError(
                f"{label}: {', '.join(present)} cannot be declared {where}; "
                f"it takes only {CAPABILITIES_KEY}, and a declared connector's claim fields go on its full entry"
            )
        unknown = set(entry) - _CAPABILITY_ONLY_KEYS
        if unknown:
            raise DeclarationError(f"{label}: unknown key(s) {sorted(str(key) for key in unknown)}")
        if CAPABILITIES_KEY not in entry:
            raise DeclarationError(f"{label}: missing key(s) ['{CAPABILITIES_KEY}']")
        if name not in CONNECTOR_TYPES and not _TYPE_PATTERN.fullmatch(name):
            raise DeclarationError(
                f"{label}: type {name!r} must be lowercase letters, digits or '-', starting with a letter"
            )
        if name in full_types:
            raise DeclarationError(
                f"{label}: type {name!r} is also declared as a full connector entry on this card; "
                f"put its {CAPABILITIES_KEY} on that full entry and remove this capability-only entry"
            )
        if name in found:
            raise DeclarationError(f"{label}: {name!r} is declared twice as capability-only")
        found[name] = connector_capabilities(entry[CAPABILITIES_KEY], label)
    return found


def strip_capability_only_entries(cfg: dict) -> dict:
    """
    Return a shallow copy of a client card's configuration whose connectors list has no capability-only entry (the ones
    capability_only_entries reads); the key is dropped when no entry remains. Any other value passes through unchanged,
    so a malformed list is still refused by declared_connectors().
    """
    if not isinstance(cfg, dict) or not isinstance(cfg.get(CONNECTORS_KEY), list):
        return cfg
    kept = [entry for entry in cfg[CONNECTORS_KEY] if not _is_capability_only(entry)]
    stripped = {key: value for key, value in cfg.items() if key != CONNECTORS_KEY}
    if kept:
        stripped[CONNECTORS_KEY] = kept
    return stripped


def _web_connector_block(cfg: dict) -> dict | None:
    """
    Return the web_connector block of a configuration, or None when the key is absent or null.

    Raises DeclarationError when the block is not a mapping, has a key other than hosts and exclude_hosts, or has
    neither of them present and non-null.
    """
    block = cfg.get(WEB_CONNECTOR_KEY) if isinstance(cfg, dict) else None
    if block is None:
        return None
    label = f"'{WEB_CONNECTOR_KEY}'"
    if not isinstance(block, dict):
        raise DeclarationError(f"{label} must be a mapping with a 'hosts' list, an 'exclude_hosts' list, or both")
    unknown = set(block) - _WEB_CONNECTOR_KEYS
    if unknown:
        raise DeclarationError(f"{label}: unknown key(s) {sorted(str(key) for key in unknown)}")
    if block.get("hosts") is None and block.get("exclude_hosts") is None:
        raise DeclarationError(
            f"{label} needs a 'hosts' list, an 'exclude_hosts' list, or both (an empty hosts list claims no host)"
        )
    return block


def web_hosts(cfg: dict) -> tuple[str, ...]:
    """
    Return the host globs the built-in web connector claims: the hosts of the web_connector key, lowercased, or
    DEFAULT_WEB_HOSTS when the block is absent or has no hosts list. An empty list claims no host.

    Raises DeclarationError when the block is malformed (see _web_connector_block).
    """
    block = _web_connector_block(cfg)
    if block is None or block.get("hosts") is None:
        return DEFAULT_WEB_HOSTS
    return _hosts(block["hosts"], f"'{WEB_CONNECTOR_KEY}'")


def web_excluded_hosts(cfg: dict) -> tuple[str, ...]:
    """
    Return the host globs the built-in web connector never claims: the exclude_hosts list of the web_connector key,
    lowercased. Empty when the block is absent or has no exclude_hosts list.

    Raises DeclarationError when the block is malformed (see _web_connector_block).
    """
    block = _web_connector_block(cfg)
    if block is None or block.get("exclude_hosts") is None:
        return ()
    return _hosts(block["exclude_hosts"], f"'{WEB_CONNECTOR_KEY}'", field="exclude_hosts")


def declared_connector_types(cfg: dict) -> frozenset[str]:
    """Return the type names of the declared connectors. The configuration's fetcher paths are not resolved."""
    return frozenset(connector.type for connector in _parse(cfg, None, resolve=False))


def declared_schemes(cfg: dict) -> frozenset[str]:
    """
    Return the URI schemes owned by the declared connectors: their bare schemes and their derived composites
    (owned_schemes). The configuration's fetcher paths are not resolved.
    """
    return frozenset(scheme for connector in _parse(cfg, None, resolve=False) for scheme in owned_schemes(connector))


def submitted_connectors(cfg: dict, *, allow_capabilities: bool = False) -> dict[str, frozenset[str]]:
    """
    Return {connector type: the URI schemes it owns} for every submitted connector: the built-in web connector
    (http and https), then each declared connector in the order the file lists them, with owned_schemes (its bare
    schemes and its derived composites). A declared connector that lists no scheme still owns its composites, so its
    value is not empty. The configuration's fetcher paths are not resolved. allow_capabilities as in
    declared_connectors().
    """
    owned: dict[str, frozenset[str]] = {CONNECTOR_WEB: _WEB_SCHEMES}
    for connector in _parse(cfg, None, resolve=False, allow_capabilities=allow_capabilities):
        owned[connector.type] = owned_schemes(connector)
    return owned


def submitted_connector_for_key(key: str, submitted: Mapping[str, frozenset[str]]) -> str | None:
    """
    Return the submitted connector type that owns key by its scheme, or None when no submitted connector owns it.

    A key is owned only as an absolute URI: a scheme, then '://', then a non-empty rest (D72). The scheme is compared
    exactly, because a declared scheme is stored lowercase (_schemes). submitted is the mapping from
    submitted_connectors().
    """
    scheme, separator, rest = key.partition("://")
    if not separator or not rest:
        return None
    for connector_type, schemes in submitted.items():
        if scheme in schemes:
            return connector_type
    return None
