"""
The per-registry source catalogue (v0.4b, S1, Group D).

A registry's ragnart.yaml names its sources in one top-level mapping, `sources`. Each key is a source
id, and each value says three things about that source:

  connector:      which connector type reads it: filesystem | claude_code | opencode. A source of a submitted
                  connector (the web connector, or one declared in the configuration) is not listed here: it is
                  registered in the store as an endpoint source (utils/rag_source_register.py)
  projects:       true when the source can hold ragnart projects (project support is built for the
                  filesystem connector only, so only a filesystem source may say true)
  owner_binding:  free text saying where the source's owner mapping is configured, for people

Two optional keys carry the admission policy of a source (design §2.4.2): deny_real_paths, a list of real
paths the source never admits, and symlinks_outside_roots, "follow" or "refuse" for a symbolic link that leads
outside the real roots. Both are absent by default, which means the home behaviour: no denied path, and links are
followed. The enforcement itself is in ragnart/scanner.py.

The roots and owners themselves stay in their existing blocks (users and shared, claude_chats.roots,
opencode.owner). The catalogue names the sources; it does not repeat their roots.

Nothing in the code names a source id. Every id is read from the catalogue of the loaded configuration,
so two registries can use different ids, and the public code holds none of them.

Limitation (stated on purpose): a key carries no source id, so the key-prefix rule in
source_id_for_key() needs exactly one source per connector type. A registry with two filesystem
sources, for example, cannot yet route a plain path to either of them, and source_id_for_key() refuses.
"""

from __future__ import annotations

import os

from .schema import CLAUDE_KEY_PREFIX, OPENCODE_KEY_PREFIX, validate_source_id

# The connector types a catalogue entry may name. A connector is a type of source, not an instance.
# These constants are kept here, not imported from ragnart/connectors.py, because connectors.py imports
# scanner.py, which imports this module. tests/test_connectors.py keeps them equal to connectors.BY_CONNECTOR_TYPE.
CONNECTOR_FILESYSTEM = "filesystem"
CONNECTOR_CLAUDE_CODE = "claude_code"
CONNECTOR_OPENCODE = "opencode"
CONNECTOR_WEB = "web"
CONNECTOR_FILE = "file"
CONNECTOR_TYPES = frozenset({
    CONNECTOR_FILESYSTEM, CONNECTOR_CLAUDE_CODE, CONNECTOR_OPENCODE, CONNECTOR_WEB, CONNECTOR_FILE,
})

# The built-in connector types that fetch a multi-part origin (several fragments). Empty: no built-in connector returns
# several parts. Kept equal to connectors.BY_CONNECTOR_TYPE's multi_part flags by tests/test_connectors.py.
MULTI_PART_CONNECTOR_TYPES = frozenset()

# The connector types the endpoint supports (ragnart/endpoint.py, the B1 subset). A named subset of
# CONNECTOR_TYPES, kept here and not in connectors.py: the endpoint is a separate process, and importing
# connectors.py would load the ingestion code. tests/test_connectors.py keeps it a subset of CONNECTOR_TYPES.
ENDPOINT_CONNECTORS = (CONNECTOR_FILESYSTEM, CONNECTOR_CLAUDE_CODE)

# The connector types whose items the registry's sync crawls from a source (lifecycle crawled, ragnart/connectors.py).
CRAWLED_CONNECTOR_TYPES = frozenset({CONNECTOR_FILESYSTEM, CONNECTOR_CLAUDE_CODE, CONNECTOR_OPENCODE})

# The three keys every catalogue entry must have.
REQUIRED_ENTRY_KEYS = frozenset({"connector", "projects", "owner_binding"})
# The two keys an entry may add. An absent optional key is never a problem.
OPTIONAL_ENTRY_KEYS = frozenset({"deny_real_paths", "symlinks_outside_roots"})

# The values symlinks_outside_roots may take. "follow" is the default, and it is the home behaviour.
ADMISSION_SYMLINK_POLICIES = frozenset({"follow", "refuse"})


class CatalogueError(ValueError):
    """The sources catalogue is invalid, or a key cannot be mapped to exactly one source. The message names the cause."""


def validate_catalogue(catalogue: object) -> None:
    """
    Refuse a `sources` catalogue that is not a valid mapping. Every bad entry is named, not just the first.

    Checked: the catalogue is a non-empty mapping; each id is a string that passes schema.validate_source_id
    and is not a case-variant of another id; each entry is a mapping with the keys in REQUIRED_ENTRY_KEYS and
    optionally the keys in OPTIONAL_ENTRY_KEYS, and no others; connector is one of CRAWLED_CONNECTOR_TYPES;
    projects is a bool, and true only for a filesystem connector; owner_binding is a non-empty
    string; deny_real_paths, when present, is a list of absolute path strings; symlinks_outside_roots, when
    present, is one of ADMISSION_SYMLINK_POLICIES.

    A source of a submitted connector (the web connector, or one the configuration declares) is refused here: such a
    source is registered in the store as an endpoint source (utils/rag_source_register.py), and is never listed in
    `sources`, which names only the sources the registry crawls.

    Raises:
        CatalogueError: one message naming every problem found.
    """
    if not isinstance(catalogue, dict) or not catalogue:
        raise CatalogueError("the 'sources' catalogue must be a non-empty mapping of source id to entry")

    allowed_connectors = CRAWLED_CONNECTOR_TYPES
    problems: list[str] = []
    # Casefolded ids seen so far, so that 'MBP' and 'mbp' are refused as one duplicate.
    seen_folded: set[str] = set()

    for source_id, entry in catalogue.items():
        # The label names the entry the way the operator wrote it, so the message points at the right line.
        label = f"source {source_id!r}"

        if not isinstance(source_id, str):
            problems.append(f"{label}: the id must be a string such as my-files, not a number")
            continue
        try:
            validate_source_id(source_id)
        except ValueError as exc:
            problems.append(f"{label}: {exc}")
        else:
            if source_id.casefold() in seen_folded:
                problems.append(f"{label}: duplicates another source id, ignoring case")
            seen_folded.add(source_id.casefold())

        if not isinstance(entry, dict):
            problems.append(f"{label}: the entry must be a mapping with connector, projects and owner_binding")
            continue

        unknown = set(entry) - REQUIRED_ENTRY_KEYS - OPTIONAL_ENTRY_KEYS
        if unknown:
            problems.append(f"{label}: unknown key(s) {sorted(str(k) for k in unknown)}")
        missing = REQUIRED_ENTRY_KEYS - set(entry)
        if missing:
            problems.append(f"{label}: missing key(s) {sorted(missing)}")

        connector = entry.get("connector")
        if connector not in allowed_connectors:
            problems.append(
                f"{label}: connector {connector!r} must be one of {sorted(allowed_connectors)}. A source of a submitted "
                "connector (the web connector, or one the configuration declares) is registered in the store as an "
                "endpoint source (utils/rag_source_register.py), not listed in 'sources'"
            )

        projects = entry.get("projects")
        if not isinstance(projects, bool):
            problems.append(f"{label}: projects must be true or false, not {projects!r}")
        elif projects and connector != CONNECTOR_FILESYSTEM:
            # Project support is built for the filesystem connector only (design §4.5).
            problems.append(f"{label}: projects: true needs connector {CONNECTOR_FILESYSTEM!r}")

        owner_binding = entry.get("owner_binding")
        if not isinstance(owner_binding, str) or not owner_binding.strip():
            problems.append(f"{label}: owner_binding must be a non-empty text saying where the owner mapping is")

        if "deny_real_paths" in entry:
            deny = entry["deny_real_paths"]
            if not isinstance(deny, list) or not all(isinstance(p, str) and p.strip() for p in deny):
                problems.append(
                    f"{label}: deny_real_paths must be a list of non-empty path strings, not {deny!r}"
                )
            else:
                # A denied path is compared with real paths, so it must say where it is from the root of the disk.
                relative = [p for p in deny if not os.path.isabs(p)]
                if relative:
                    problems.append(
                        f"{label}: deny_real_paths must hold absolute paths, not the relative {relative!r}"
                    )

        if "symlinks_outside_roots" in entry:
            policy = entry["symlinks_outside_roots"]
            if not isinstance(policy, str) or policy not in ADMISSION_SYMLINK_POLICIES:
                problems.append(
                    f"{label}: symlinks_outside_roots {policy!r} must be one of {sorted(ADMISSION_SYMLINK_POLICIES)}"
                )

    if problems:
        raise CatalogueError("invalid 'sources' catalogue:\n  - " + "\n  - ".join(problems))


def is_submitted_connector(connector: str | None) -> bool:
    """
    True when the items of this connector type are submitted to the registry, not crawled from a source.

    A submitted item is keyed by its URI, is written by its source's authenticated requests, and is removed only
    by an explicit delete. Every connector type that is not crawled is submitted: the web connector, and each
    connector the configuration declares (ragnart/connector_decl.py). This name rule is the one the code uses
    where the configuration is not at hand (ragnart/ingest.py). The registry's intake and its ingestion API read the
    connector of a store source, which a registration names from the built-in and declared connectors.
    """
    return bool(connector) and connector not in CRAWLED_CONNECTOR_TYPES


def source_ids(catalogue: dict) -> list[str]:
    """Return every source id in the catalogue, in the order the file lists them."""
    return list(catalogue)


def _entry_of(catalogue: dict, source_id: str) -> dict | None:
    """Return the entry of source_id, compared case-insensitively, or None when the catalogue has no such source."""
    folded = source_id.casefold()
    for stored_id, entry in catalogue.items():
        if stored_id.casefold() == folded:
            return entry
    return None


def connector_of(catalogue: dict, source_id: str) -> str | None:
    """Return the connector type of source_id, or None when the catalogue has no such source."""
    entry = _entry_of(catalogue, source_id)
    return None if entry is None else entry["connector"]


def has_projects(catalogue: dict, source_id: str) -> bool:
    """True when the catalogue says source_id can hold ragnart projects. An unknown source has none."""
    entry = _entry_of(catalogue, source_id)
    return entry is not None and entry["projects"]


def project_capable_ids(catalogue: dict) -> list[str]:
    """Return the ids of every source whose entry says projects: true, in the order the file lists them."""
    return [source_id for source_id, entry in catalogue.items() if entry["projects"]]


def ids_for_connector(catalogue: dict, connector: str) -> list[str]:
    """Return the ids of every source built on the given connector type, in the order the file lists them."""
    return [source_id for source_id, entry in catalogue.items() if entry["connector"] == connector]


def admission_for_connector(catalogue: dict, connector: str) -> tuple[list[str], str]:
    """
    Return (deny_real_paths, symlinks_outside_roots) of the one source built on connector.

    An entry that lacks the optional keys gets the home defaults: no denied path, and links are followed.

    Raises:
        CatalogueError: zero sources, or several, use this connector type (see single_source_id).
    """
    entry = catalogue[single_source_id(catalogue, connector)]
    return list(entry.get("deny_real_paths") or []), entry.get("symlinks_outside_roots") or "follow"


def single_source_id(catalogue: dict, connector: str) -> str:
    """
    Return the id of the one source built on connector, and refuse when there is not exactly one.

    Raises:
        CatalogueError: zero sources, or several, use this connector type. The message names them.
    """
    ids = ids_for_connector(catalogue, connector)
    if len(ids) != 1:
        raise CatalogueError(
            f"expected exactly one source with connector {connector!r}, found {len(ids)}: {ids}"
        )
    return ids[0]


def source_id_for_key(key: str, catalogue: dict) -> str:
    """
    Return the source id of a queue key, using the catalogue to name the source.

    The one rule that maps a key to its source is written here. A key starting with 'claude-session://'
    belongs to the claude_code source, one starting with 'opencode://' to the opencode source, and any
    other key is a filesystem path (or a ragnart:// managed file) that belongs to the filesystem source.

    It is for queue keys only (the NAS side's rag_state.db and the registry's rows). An endpoint item's source id
    comes from the authenticated request, never from its key.

    Args:
        key:       The queue key (file_path column).
        catalogue: The validated `sources` mapping of the loaded configuration.

    Raises:
        CatalogueError: the catalogue has zero or several sources of the connector the key needs.
    """
    if key.startswith(CLAUDE_KEY_PREFIX):
        return single_source_id(catalogue, CONNECTOR_CLAUDE_CODE)
    if key.startswith(OPENCODE_KEY_PREFIX):
        return single_source_id(catalogue, CONNECTOR_OPENCODE)
    return single_source_id(catalogue, CONNECTOR_FILESYSTEM)
