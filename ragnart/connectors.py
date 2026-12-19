"""
Connectors: the one-directional interface over the three built source types (v0.3, session A).

A connector is a type: the code that knows one kind of source. A source is one
configured instance of a connector (docs/RAGNART-design.md §4.7). This module
describes the contract elements of §4.7 for each built connector, and
points at the existing scanner and parser functions by reference. No logic
moves here, and nothing is rewired through it yet: the scanner and ingestion
code still call their own functions directly.

The fields connector_type, schemes, payload and lifecycle are the source of truth for connector
names, key schemes, payload and lifecycle. ragnart/catalogue.py keeps its own copies of the
connector names, because it cannot import this module (this module imports scanner.py, which imports
catalogue.py); the test suite asserts that the copies agree with connector_type.

Dependency direction. This module imports ragnart.scanner, ragnart.chat_render and ragnart.ingest.
Neither of those may import this module. Doing so would create an import cycle
and let the connector table drive code it was only meant to describe.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .chat_render import _parse_claude_chat, _parse_opencode_session
from .ingest import _parse_to_text
from .scanner import scan_claude_chats, scan_nfs_roots, scan_opencode_sessions
from .url_fetch import FetchedItem, file_fetcher, http_fetcher

# Trait name for a connector that can hold ragnart projects: it needs a tree
# and write access (design §4.5). Only the filesystem connector has it in v0.3.
# Whether a configured source may hold projects is decided by its catalogue entry's `projects`
# flag (ragnart/catalogue.py has_projects), not by this name; this name documents the trait.
TRAIT_RAGNART_PROJECTS = "ragnart_projects"


@dataclass(frozen=True)
class Connector:
    """
    The contract elements of docs/RAGNART-design.md §4.7, for one connector.

    The string fields describe the contract for people and for the design; they are
    not parsed by code, except connector_type, schemes, payload and lifecycle, which are
    (see the module docstring). The callable fields are the existing functions, stored by
    reference. Their signatures differ per connector, because each keeps its own
    locator (see each field below).

    A connector is a type, not a source. It carries no source id: the sources built on it
    are named in the registry's `sources` catalogue (ragnart/catalogue.py).
    """

    # The connector's type name. It is the key of BY_CONNECTOR_TYPE and the value a catalogue entry names.
    connector_type: str  # "filesystem" | "claude_code" | "opencode"

    # The key schemes this connector owns: the text before "://" in each key it keys its items by.
    # Empty for a connector whose keys are absolute paths. ragnart:// is a sub-namespace of the
    # filesystem connector, so it is not a scheme of any connector.
    schemes: frozenset[str]
    # What the registry receives for each item: "bytes" (a file the registry parses by its type)
    # or "text" (a rendered text the connector produced).
    payload: str  # "bytes" | "text"
    # How the items reach the registry: "crawled" (the sync reads the source) or "submitted".
    lifecycle: str  # "crawled" | "submitted"

    # Element 1: the key, the identity of an item within one source.
    key_format: str
    # Element 2: the locator, what is needed to read an item's content. Opaque outside the connector.
    locator_format: str
    # Element 3: the display label for people. No guarantee.
    display_format: str

    # Element 6: optional traits, as names from this module or from the design.
    traits: frozenset[str]

    # Element 7: the connector's own rule for several copies of one item. Text only.
    duplicate_rule: str

    # Element 4: enumeration of the source's items, with a change token per item,
    # and the completeness signal that says whether the enumeration saw everything.
    # Signature: enumerate(state_db, config, user_filter=None) -> dict.
    enumerate: Callable[..., dict] | None = None
    completeness_signal: str | None = None

    # Element 5: the content of one item. The signature depends on the connector:
    # filesystem fetch(file_path, file_type); claude_code fetch(path: Path);
    # opencode fetch(path, oc_api_url, password_env_file).
    fetch: Callable[..., Any] | None = None
    # The item from its key alone, for a connector that reads by key: fetch(uri, dest_dir) -> FetchedItem, its canonical
    # URI and its parts, each written into dest_dir (ragnart/url_fetch.py). The web connector has one; a connector
    # declared in the configuration takes its fetcher from there (ragnart/connector_decl.py).
    fetch_by_uri: Callable[[str, str], FetchedItem] | None = None
    # Whether one fetch of an origin returns several fragments (a mail with its attachments, a Slack message with its
    # files). Declared by each connector; a multi-part fetch is refused until the fragments are built (D100).
    multi_part: bool = False


# The filesystem connector: the files under the NAS crawl roots.
FILESYSTEM = Connector(
    connector_type="filesystem",
    # Keys are absolute paths, so the connector owns no key scheme.
    schemes=frozenset(),
    payload="bytes",
    lifecycle="crawled",
    key_format="The full path of the file",
    locator_format="The same path",
    display_format="The file name",
    enumerate=scan_nfs_roots,
    completeness_signal=(
        "Incomplete when a crawl root is not a directory, or yields no file while "
        "queue rows exist under it"
    ),
    # Submits bytes: the registry parses them by file type (_parse_to_text).
    fetch=_parse_to_text,
    traits=frozenset({
        "exclusion",                    # .ragignore files (design §1.2)
        TRAIT_RAGNART_PROJECTS,    # can hold ragnart projects (design §4.5)
        "location",                     # resolves a location to its ragnart project (design §7.4)
    }),
    duplicate_rule=(
        "A file reached through several links is queued once (design §1.2, deviation C)"
    ),
)

# The Claude Code connector: transcripts under the NFS-shared ~/.claude/projects tree.
CLAUDE_CODE = Connector(
    connector_type="claude_code",
    schemes=frozenset({"claude-session"}),
    payload="text",
    lifecycle="crawled",
    key_format="claude-session://<uuid>[/agent-<id>]",
    locator_format="The transcript's path",
    display_format="Session title",
    enumerate=scan_claude_chats,
    completeness_signal=(
        "Incomplete when a transcript root is not a directory, or yields no file while "
        "queue rows exist under it"
    ),
    # Submits text: the connector renders user and assistant turns (_parse_claude_chat).
    fetch=_parse_claude_chat,
    traits=frozenset(),
    duplicate_rule="One session uuid is one item; the newest copy wins (design §4.2)",
)

# The built-in web connector: public http and https pages and documents, read through ragnart/capture.py.
# Its items are submitted by URI: the URL is the identity, and the fetch is by key alone, as one part (http_fetcher).
# It claims the hosts the configuration's web_connector key lists (ragnart/connector_decl.py web_hosts), less the hosts
# its exclude_hosts list names, and every host when the key is absent. A host it does not claim is refused as an
# unsupported item type, and is not fetched.
WEB = Connector(
    connector_type="web",
    schemes=frozenset({"http", "https"}),
    payload="bytes",
    lifecycle="submitted",
    key_format="The http or https URL of the page or document",
    locator_format="The same URL",
    display_format="The page title, or the URL when the page gives none",
    fetch_by_uri=http_fetcher,
    traits=frozenset(),
    duplicate_rule="One URL is one item; the URL is its identity",
)

# The built-in file connector: a bare file:// URI naming one local file, read in place and copied as bytes (file_fetcher).
# Its items are submitted by URI, like the web connector's. A file is one part, and a file that is gone is missing.
FILE = Connector(
    connector_type="file",
    schemes=frozenset({"file"}),
    payload="bytes",
    lifecycle="submitted",
    key_format="The file:// URL of the local file",
    locator_format="The same URL, with its path",
    display_format="The file name",
    fetch_by_uri=file_fetcher,
    traits=frozenset(),
    duplicate_rule="One file:// URL is one item; the URL is its identity",
    multi_part=False,
)

# The OpenCode connector: sessions read from the OpenCode server's HTTP API.
OPENCODE = Connector(
    connector_type="opencode",
    schemes=frozenset({"opencode"}),
    payload="text",
    lifecycle="crawled",
    key_format="opencode://<id>",
    # No locator: the session is read by its id through the OpenCode API.
    locator_format="None: the session is read by its id through the OpenCode API",
    display_format="Session title",
    enumerate=scan_opencode_sessions,
    completeness_signal="Incomplete when the OpenCode API cannot be read",
    # Submits text: the connector reads user and assistant turns from the API (_parse_opencode_session).
    fetch=_parse_opencode_session,
    traits=frozenset(),
    duplicate_rule="None",
)

# Every built connector, keyed by its connector type. A catalogue entry's `connector` value selects one of these.
BY_CONNECTOR_TYPE: dict[str, Connector] = {
    FILESYSTEM.connector_type: FILESYSTEM,
    CLAUDE_CODE.connector_type: CLAUDE_CODE,
    OPENCODE.connector_type: OPENCODE,
    WEB.connector_type: WEB,
    FILE.connector_type: FILE,
}

# The names of every built connector type.
CONNECTOR_TYPE_NAMES: frozenset[str] = frozenset(BY_CONNECTOR_TYPE)


def schemes_of(connector_type: str) -> frozenset[str]:
    """Return the key schemes the connector of this type owns, for example {"claude-session"}."""
    return BY_CONNECTOR_TYPE[connector_type].schemes


def connectors_with_payload(payload: str) -> frozenset[str]:
    """Return the names of the connector types whose items are sent with this payload ("bytes" or "text")."""
    return frozenset(
        connector.connector_type for connector in BY_CONNECTOR_TYPE.values() if connector.payload == payload
    )
