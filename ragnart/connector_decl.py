"""
Connectors declared in the registry configuration: the top-level `connectors` list of ragnart.yaml.

An instance adds its own connectors here, beyond the built-in ones. Each entry names a connector type, the URI schemes
whose items the connector owns, the http or https host globs it resolves, and the fetcher that reads an item:

  connectors:
    - type: examplestore
      schemes: ["examplestore"]
      hosts: ["*.example.com"]
      fetcher: "/path/to/fetchers/examplestore.py:fetch"

  type:     a name of lowercase letters, digits, '-' or '_', starting with a letter. It is not a built-in type
            (filesystem, claude_code, opencode, web) and it is unique among the declared connectors.
  schemes:  optional, a list of URI schemes, compared lowercased. http and https are the built-in web connector's.
  hosts:    optional, a list of host globs, matched case-insensitively. The first entry whose glob matches a
            http or https URL's host is the one that fetches it.
  fetcher:  "<file.py>:<callable>" or "<package.module>:<callable>". A relative file path resolves against the folder
            of the configuration file. The callable is loaded when it is first needed (ragnart/url_fetch.py
            load_callable), not when the configuration is read.

An entry has at least one of schemes and hosts. A declared connector's items are submitted, and their payload is
bytes.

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
are the items of the built-in web connector. submitted_connectors() maps each of them to the URI schemes it owns, and
submitted_connector_for_key() answers which one owns a key. The ingestion API and the intake use these; neither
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
from .schema import CLAUDE_KEY_PREFIX, OPENCODE_KEY_PREFIX, RAGNART_KEY_PREFIX

# The top-level key that declares the connectors.
CONNECTORS_KEY = "connectors"

# The key that held the fetchers before the declaration (ragnart/url_fetch.py, D89). Refused by name at load.
LEGACY_URL_FETCHERS_KEY = "url_fetchers"

# The top-level key that names the hosts the built-in web connector claims, and the hosts it claims without the key.
WEB_CONNECTOR_KEY = "web_connector"
DEFAULT_WEB_HOSTS: tuple[str, ...] = ("*",)

# The keys of the web_connector block.
_WEB_CONNECTOR_KEYS = frozenset({"hosts", "exclude_hosts"})

# The keys of one declared connector entry.
_ENTRY_KEYS = frozenset({"type", "schemes", "hosts", "fetcher"})
_REQUIRED_ENTRY_KEYS = frozenset({"type", "fetcher"})

_TYPE_PATTERN = re.compile(r"[a-z][a-z0-9_-]*")
_SCHEME_PATTERN = re.compile(r"[a-z][a-z0-9+.-]*")

# The schemes of the built-in web connector. A declared connector may not claim them.
_WEB_SCHEMES = frozenset({"http", "https"})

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
    One declared connector: its type, the lowercased schemes and host globs it owns, and its fetcher spec.

    spec is the '<path>:<callable>' or '<module>:<callable>' string, with a relative file path made absolute against
    the configuration's folder when declared_connectors() is given that folder.
    """

    type: str
    schemes: tuple[str, ...]
    hosts: tuple[str, ...]
    spec: str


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
        if folded in _WEB_SCHEMES:
            raise DeclarationError(f"{label}: scheme {folded!r} belongs to the built-in web connector")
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


def _check_spec(spec: object, label: str) -> str:
    """Check the shape of a fetcher spec: a string with a ':' and a Python identifier after the last one."""
    if not isinstance(spec, str):
        raise DeclarationError(f"{label}: fetcher must be a '<file.py>:<callable>' string")
    module, separator, name = spec.rpartition(":")
    if not separator or not module or not name.isidentifier():
        raise DeclarationError(f"{label}: fetcher {spec!r} must be '<file.py>:<callable>' or '<module>:<callable>'")
    return spec


def _resolve(spec: str, base_dir: Path | None, label: str) -> str:
    """Make a relative file path of a spec absolute against base_dir. Without base_dir it is refused."""
    module, _, name = spec.rpartition(":")
    if not module.endswith(".py"):
        return spec
    path = Path(module).expanduser()
    if path.is_absolute():
        return spec
    if base_dir is None:
        raise DeclarationError(f"{label}: fetcher {spec!r} has a relative file path, which needs the configuration's folder")
    return f"{base_dir / path}:{name}"


def _parse(cfg: object, base_dir: Path | None, resolve: bool) -> list[DeclaredConnector]:
    """Validate the declaration of a configuration; resolve the fetcher paths only when asked."""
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
            raise DeclarationError(f"{label} must be a mapping with a type, a fetcher, and schemes or hosts")
        unknown = set(entry) - _ENTRY_KEYS
        if unknown:
            raise DeclarationError(f"{label}: unknown key(s) {sorted(str(key) for key in unknown)}")
        missing = _REQUIRED_ENTRY_KEYS - set(entry)
        if missing:
            raise DeclarationError(f"{label}: missing key(s) {sorted(missing)}")

        name = entry["type"]
        if not isinstance(name, str) or not _TYPE_PATTERN.fullmatch(name):
            raise DeclarationError(
                f"{label}: type {name!r} must be lowercase letters, digits, '-' or '_', starting with a letter"
            )
        if name in CONNECTOR_TYPES:
            raise DeclarationError(f"{label}: type {name!r} is the name of a built-in connector")
        if name in seen_types:
            raise DeclarationError(f"{label}: type {name!r} is declared twice")
        seen_types.add(name)

        schemes = _schemes(entry.get("schemes"), label)
        hosts = _hosts(entry.get("hosts"), label)
        if not schemes and not hosts:
            raise DeclarationError(f"{label}: needs schemes, hosts, or both")
        for scheme in schemes:
            if scheme in scheme_owner:
                raise DeclarationError(
                    f"{label}: scheme {scheme!r} is already owned by connector {scheme_owner[scheme]!r}"
                )
            scheme_owner[scheme] = name

        spec = _check_spec(entry["fetcher"], label)
        if resolve:
            spec = _resolve(spec, base_dir, label)
        declared.append(DeclaredConnector(type=name, schemes=schemes, hosts=hosts, spec=spec))
    return declared


def declared_connectors(cfg: dict, base_dir: Path | None = None) -> list[DeclaredConnector]:
    """
    Return the declared connectors of a configuration, in the order the file lists them. An absent or empty list gives none.

    Each entry is checked: its shape, its type (a built-in name or a duplicate is refused), its schemes and hosts, and
    its fetcher's shape. The fetcher is not imported here. base_dir is the folder of the configuration file, for a
    relative fetcher path; without it a relative path is refused.

    Raises DeclarationError, naming the entry, when a declaration is malformed. A configuration that still has
    rag.url_fetchers is refused, with a message that names 'connectors'.
    """
    return _parse(cfg, base_dir, resolve=True)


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
    """Return the URI schemes owned by the declared connectors. The configuration's fetcher paths are not resolved."""
    return frozenset(scheme for connector in _parse(cfg, None, resolve=False) for scheme in connector.schemes)


def submitted_connectors(cfg: dict) -> dict[str, frozenset[str]]:
    """
    Return {connector type: the URI schemes it owns} for every submitted connector: the built-in web connector
    (http and https), then each declared connector in the order the file lists them.

    A declared connector with hosts only owns no scheme, so its value is an empty set: it takes no keys by scheme.
    The configuration's fetcher paths are not resolved.
    """
    owned: dict[str, frozenset[str]] = {CONNECTOR_WEB: _WEB_SCHEMES}
    for connector in _parse(cfg, None, resolve=False):
        owned[connector.type] = frozenset(connector.schemes)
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
