"""
Capability resolution (D93): what the operations on one item are, on this host.

`resolve(path_or_uri, submission)` takes a local path (a file, or a .url shortcut whose target is then used) or a URI,
and reports, for each operation in OPERATIONS, whether it is available and why. The table is built from three sources:

- the native tools of the harness: a Markdown or text item (schema.URL_TARGET_TEXT_TYPES) and a local file with no
  extension need no connector; read and edit are available on them, the same model as a declared connector enabling
  an operation. live_edit and render do not apply to them;
- the connector that claims the item: fetch is available for a URI that a connector claims, from that connector's own
  fetcher (D91), and never comes from a capability entry;
- the client card's capability entries (connector_decl.Capability) for the claiming connector and the item type, each
  checked against its provider on this host: cli on PATH, skill folder present, mcp never checked. observe is also
  available for any URI, as ragnart observe, harness-reported, unless the card gives its own observe provider.

Nothing here imports a connector, fetches an item or reads a secret. The provider checks are read-only.
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from . import url_fetch
from .catalogue import CONNECTOR_FILESYSTEM
from .client_card import ClientSubmission
from .connector_decl import Capability
from .schema import URL_TARGET_TEXT_TYPES

OPERATIONS = ("read", "edit", "live_edit", "render", "fetch", "observe")

# The item type of a URI with no extension in its path: a web page, which the http fetcher stores as HTML.
_URI_DEFAULT_TYPE = "html"
_EXTENSION_PATTERN = re.compile(r"[a-z0-9]+")
_URI_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://")
_SHORTCUT_SUFFIX = ".url"
_SKILL_DIRS = (Path(".claude") / "skills", Path(".config") / "opencode" / "skills")

_NATIVE_DETAIL = "native"
_NATIVE_NOT_APPLICABLE = "does not apply to a Markdown or text item; the harness's native tools cover it"


class CapabilityResolveError(ValueError):
    """An input that resolves to no item: no such local file and not a URI, or a URI no connector claims."""


@dataclass(frozen=True)
class Availability:
    """Whether one operation is available on this host, and the detail that says why or by what."""

    available: bool
    detail: str


@dataclass(frozen=True)
class Resolution:
    """
    The resolved item: target (the URI, or the local path), connector_type (the connector that claims it), item_type
    (the lower-case extension, None when there is none), native (True for a type the harness's native tools cover), and
    operations: {operation: Availability} for every name in OPERATIONS, in that order.
    """

    target: str
    connector_type: str
    item_type: str | None
    native: bool
    operations: dict[str, Availability] = field(default_factory=dict)


def _is_uri(text: str) -> bool:
    return _URI_PATTERN.match(text) is not None


def _uri_item_type(uri: str) -> str:
    """The item type of a URI: the extension of the last segment of its path, else HTML."""
    name = urlsplit(uri).path.rstrip("/").rsplit("/", 1)[-1]
    if "." in name:
        extension = name.rsplit(".", 1)[1].lower()
        if _EXTENSION_PATTERN.fullmatch(extension):
            return extension
    return _URI_DEFAULT_TYPE


def _local_item_type(path: Path) -> str | None:
    suffix = path.suffix.lower().lstrip(".")
    return suffix or None


def _skill_installed(name: str) -> bool:
    """A skill is installed when its folder exists in one of the two fixed skill locations (existence only)."""
    home = Path.home()
    return any((home / folder / name).exists() for folder in _SKILL_DIRS)


def _provider_name(provider: dict[str, str]) -> str:
    if "mcp" in provider:
        tool = f" tool {provider['tool']}" if "tool" in provider else ""
        return f"mcp {provider['mcp']}{tool}"
    if "skill" in provider:
        return f"skill {provider['skill']}"
    return f"cli {provider['cli']}"


def _provider_availability(connector_type: str, capability: Capability) -> Availability:
    """Check a capability's provider on this host and say what it enables."""
    provider = capability.provider
    named = f"the {connector_type} connector's {_provider_name(provider)}"
    if "mcp" in provider:
        detail = f"{named}; MCP registration is this session's to see"
        return Availability(True, detail)
    if "skill" in provider:
        if _skill_installed(provider["skill"]):
            return Availability(True, named)
        return Availability(False, f"{named} is not installed on this host")
    words = provider["cli"].split()
    if words and shutil.which(words[0]) is not None:
        return Availability(True, named)
    return Availability(False, f"{named} is not on PATH")


def _with_notes(availability: Availability, capability: Capability) -> Availability:
    if capability.notes:
        return Availability(availability.available, f"{availability.detail}; {capability.notes}")
    return availability


def _declared(submission: ClientSubmission, connector_type: str, operation: str, item_type: str | None) -> Capability | None:
    """The card's capability for this connector, operation and item type, or None."""
    if item_type is None:
        return None
    for capability in submission.capabilities.get(connector_type, ()):
        if capability.operation == operation and item_type in capability.types:
            return capability
    return None


def _operation(
    operation: str,
    *,
    submission: ClientSubmission,
    connector_type: str,
    item_type: str | None,
    native: bool,
    is_uri: bool,
) -> Availability:
    if operation == "fetch":
        if is_uri:
            return Availability(True, f"the {connector_type} connector's fetcher")
        return Availability(False, "a local file is read in place; fetch applies to a URI")
    if native and operation in ("read", "edit"):
        return Availability(True, _NATIVE_DETAIL)
    if native and operation in ("live_edit", "render"):
        return Availability(False, _NATIVE_NOT_APPLICABLE)
    capability = _declared(submission, connector_type, operation, item_type)
    if capability is not None:
        return _with_notes(_provider_availability(connector_type, capability), capability)
    if operation == "observe" and is_uri:
        return Availability(True, "ragnart observe, harness-reported")
    return Availability(False, f"no connector on this host enables {operation} for {item_type or 'this item'}")


def _resolved(
    target: str, connector_type: str, item_type: str | None, submission: ClientSubmission, is_uri: bool
) -> Resolution:
    native = item_type is None or item_type in URL_TARGET_TEXT_TYPES
    operations = {
        name: _operation(
            name,
            submission=submission,
            connector_type=connector_type,
            item_type=item_type,
            native=native,
            is_uri=is_uri,
        )
        for name in OPERATIONS
    }
    return Resolution(
        target=target,
        connector_type=connector_type,
        item_type=item_type,
        native=native,
        operations=operations,
    )


def _resolve_uri(uri: str, submission: ClientSubmission) -> Resolution:
    connector_type = url_fetch.claim_connector_type(uri, submission.connectors, submission.card_dir)
    if connector_type is None:
        raise CapabilityResolveError(f"unsupported item type: no connector claims {uri}")
    return _resolved(uri, connector_type, _uri_item_type(uri), submission, is_uri=True)


def resolve(path_or_uri: str, submission: ClientSubmission) -> Resolution:
    """
    Resolve one input to its item and the availability of each operation on this host.

    An existing local .url file is read, and its target URI is resolved as a URI. Any other existing local file is the
    filesystem connector's item, typed by its extension. Anything else must be a URI (scheme://...) that a connector
    claims.

    Raises CapabilityResolveError naming the input when it is neither an existing file nor a URI, when a .url file
    cannot be read, or when no connector claims the URI.
    """
    local = Path(os.path.expanduser(path_or_uri))
    if local.is_file():
        if local.suffix.lower() == _SHORTCUT_SUFFIX:
            try:
                target = url_fetch.read_url_shortcut(local)
            except ValueError as exc:
                raise CapabilityResolveError(str(exc)) from exc
            return _resolve_uri(target, submission)
        return _resolved(str(local), CONNECTOR_FILESYSTEM, _local_item_type(local), submission, is_uri=False)
    if _is_uri(path_or_uri):
        return _resolve_uri(path_or_uri, submission)
    raise CapabilityResolveError(f"{path_or_uri}: not an existing file and not a URI (scheme://...)")
