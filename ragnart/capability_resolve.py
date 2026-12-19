"""
Capability resolution (D93): what the operations on one item are, on this host.

`resolve(path_or_uri, submission, config, config_dir)` takes a local path (a file, or a .url shortcut whose target is then
used) or a URI, and reports, for each operation in OPERATIONS, whether it is available and why. The table is built from:

- the connectors this host declares: the configuration's connectors (ragnart.yaml, when one resolves) merged with the
  client card's connectors. A type both files declare takes the configuration's claim fields (schemes, hosts, fetcher,
  item_type); the card's entry keeps its capabilities. web_connector hosts come from the configuration when it has the
  key, else from the card (declarations());
- the native tools of the harness: a Markdown or text item (schema.URL_TARGET_TEXT_TYPES) and a local file with no
  extension need no connector; read and edit are available on them, the same model as a declared connector enabling
  an operation. live_edit and render do not apply to them;
- the connector that claims the item: fetch is available for a URI that a connector claims, from that connector's own
  fetcher (D91), and never comes from a capability entry. Its type comes from its item_type hook when it has one and the
  hook gives a value, else from the extension of the URI's last path segment, else html for the web connector; for any
  other connector the type is unknown and every typed operation is not available, with the reason in its detail;
- the client card's capability entries (connector_decl.Capability) for the claiming connector and the item type, each
  checked against its provider on this host: cli on PATH, skill folder with a SKILL.md found in this host's skill
  folders (_SKILL_ROOTS), mcp never checked. observe is also
  available for any URI, as ragnart observe, harness-reported, unless the card gives its own observe provider. A local
  resource of a notebook (under resources/) whose index records an external or page origin gets the same observe
  availability, for the connector and type of that origin.

Nothing here imports a connector module at claim time, fetches an item or reads a secret. An item_type hook is loaded
only when a type is needed, and it is called once per resolution. The provider checks are read-only.
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from . import notebook, url_fetch
from .catalogue import CONNECTOR_FILE, CONNECTOR_FILESYSTEM, CONNECTOR_WEB, MULTI_PART_CONNECTOR_TYPES
from .client_card import ClientSubmission
from .connector_decl import (
    WEB_CONNECTOR_KEY,
    Capability,
    DeclaredConnector,
    DeclarationError,
    declared_connectors,
    web_excluded_hosts,
    web_hosts,
)
from .schema import URL_TARGET_TEXT_TYPES

OPERATIONS = ("read", "edit", "live_edit", "render", "fetch", "observe")

# The item type of a web URI with no extension in its path: a web page, which the http fetcher stores as HTML.
_URI_DEFAULT_TYPE = "html"
_EXTENSION_PATTERN = re.compile(r"[a-z0-9]+")
_URI_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://")
_SHORTCUT_SUFFIX = ".url"
# The skill folders of this host, each under the home folder: (folder, deepest level a skill folder may sit at below it,
# the name its parent must have or None). A level is a folder's depth below the folder: ~/.claude/skills/<name> is level
# 1, a synced skill ~/.claude/skills/synced/<id>/<name> is level 3. A plugin's skill is ~/.claude/plugins/**/skills/<name>,
# within six levels. The walk does not follow symbolic links, and stops at the first hit.
_SKILL_ROOTS: tuple[tuple[Path, int, str | None], ...] = (
    (Path(".claude") / "skills", 3, None),
    (Path(".config") / "opencode" / "skills", 3, None),
    (Path(".claude") / "plugins", 6, "skills"),
)

_NATIVE_DETAIL = "native"
_NATIVE_NOT_APPLICABLE = "does not apply to a Markdown or text item; the harness's native tools cover it"
_HARNESS_OBSERVE = "ragnart observe, harness-reported"


class CapabilityResolveError(ValueError):
    """An input that resolves to no item: no such local file and not a URI, or a URI no connector claims."""


@dataclass(frozen=True)
class Availability:
    """Whether one operation is available on this host, and the detail that says why or by what."""

    available: bool
    detail: str


@dataclass(frozen=True)
class Declarations:
    """
    The connectors this host declares, for the claim of an item (D93, F1): connectors is the configuration's and the
    card's declared connectors, merged; web_hosts and web_excluded are the built-in web connector's host globs.
    """

    connectors: tuple[DeclaredConnector, ...]
    web_hosts: tuple[str, ...]
    web_excluded: tuple[str, ...]


@dataclass(frozen=True)
class Resolution:
    """
    The resolved item: target (the URI, or the local path), connector_type (the connector that claims it), item_type
    (the lower-case extension, None when there is none or it is unknown), native (True for a type the harness's native
    tools cover), operations: {operation: Availability} for every name in OPERATIONS, in that order, type_detail (why the
    type is unknown, None when it is known), origin (the recorded external or page origin of a notebook resource,
    None when there is none) and multi_part (the claiming connector's flag: several fragments per origin, D100).
    """

    target: str
    connector_type: str
    item_type: str | None
    native: bool
    operations: dict[str, Availability] = field(default_factory=dict)
    type_detail: str | None = None
    origin: str | None = None
    multi_part: bool = False

    @property
    def type_known(self) -> bool:
        return self.type_detail is None


@dataclass(frozen=True)
class _ItemType:
    """An item's type: value is the lower-case extension (None for none), known is False when it cannot be told."""

    value: str | None
    known: bool
    detail: str | None = None


def is_uri(text: str) -> bool:
    return _URI_PATTERN.match(text) is not None


def _last_segment_extension(uri: str) -> str | None:
    """The lower-case extension of the last segment of the URI's path, or None when it has none."""
    name = urlsplit(uri).path.rstrip("/").rsplit("/", 1)[-1]
    if "." in name:
        extension = name.rsplit(".", 1)[1].lower()
        if _EXTENSION_PATTERN.fullmatch(extension):
            return extension
    return None


def _describe(exc: BaseException) -> str:
    text = str(exc)
    return f"{type(exc).__name__}: {text}" if text else type(exc).__name__


def _uri_item_type(uri: str, claimant: DeclaredConnector | None, connector_type: str) -> _ItemType:
    """
    The item type of a URI a connector claims. The claimant's item_type hook is called first, when it has one: a
    value is the type; None falls through to the extension of the last path segment, then to html for the web connector.
    A hook that fails, or returns a value that is not a lower-case extension, makes the type unknown, with the reason.
    """
    if claimant is not None and claimant.item_spec is not None:
        try:
            hook = url_fetch.load_callable(claimant.item_spec)
            value = hook(uri)
        except Exception as exc:  # the hook is the connector's code: any failure is reported, never raised
            return _ItemType(None, False, f"the {connector_type} connector's item_type hook failed: {_describe(exc)}")
        if value is not None:
            folded = value.lower() if isinstance(value, str) else None
            if folded is None or _EXTENSION_PATTERN.fullmatch(folded) is None:
                return _ItemType(
                    None, False,
                    f"the {connector_type} connector's item_type hook returned {value!r}, not a lower-case extension",
                )
            return _ItemType(folded, True)
    extension = _last_segment_extension(uri)
    if extension is not None:
        return _ItemType(extension, True)
    if connector_type == CONNECTOR_WEB:
        return _ItemType(_URI_DEFAULT_TYPE, True)
    return _ItemType(
        None, False, f"the path has no extension and the {connector_type} connector's item_type hook gives none",
    )


def _local_item_type(path: Path) -> _ItemType:
    suffix = path.suffix.lower().lstrip(".")
    return _ItemType(suffix or None, True)


def _skill_folder_under(root: Path, name: str, max_depth: int, parent_name: str | None) -> bool:
    """
    True when a folder named name, holding a SKILL.md, sits under root at most max_depth levels down. With parent_name,
    the folder's own parent must have that name. A bounded walk: a folder at the deepest level is not descended into.
    """
    if not root.is_dir():
        return False
    root_depth = len(root.parts)
    for dirpath, dirnames, _filenames in os.walk(root):
        here = Path(dirpath)
        level = len(here.parts) - root_depth
        if level >= max_depth:
            dirnames[:] = []
            continue
        if parent_name is not None and here.name != parent_name:
            continue
        if name in dirnames and (here / name / "SKILL.md").is_file():
            return True
    return False


def _skill_found(name: str) -> bool:
    """A skill is found when its folder with a SKILL.md is in one of this host's skill folders (_SKILL_ROOTS)."""
    home = Path.home()
    return any(_skill_folder_under(home / folder, name, depth, parent) for folder, depth, parent in _SKILL_ROOTS)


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
        if _skill_found(provider["skill"]):
            return Availability(True, named)
        return Availability(False, f"{named} is not found in this host's skill folders")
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
    typed: _ItemType,
    native: bool,
    is_uri: bool,
) -> Availability:
    if operation == "fetch":
        if is_uri:
            return Availability(True, f"the {connector_type} connector's fetcher")
        return Availability(False, "a local file is read in place; fetch applies to a URI")
    if not typed.known and operation != "observe":
        return Availability(False, f"the item type is unknown: {typed.detail}")
    if native and operation in ("read", "edit"):
        return Availability(True, _NATIVE_DETAIL)
    if native and operation in ("live_edit", "render"):
        return Availability(False, _NATIVE_NOT_APPLICABLE)
    capability = _declared(submission, connector_type, operation, typed.value)
    if capability is not None:
        return _with_notes(_provider_availability(connector_type, capability), capability)
    if operation == "observe" and is_uri:
        return Availability(True, _HARNESS_OBSERVE)
    return Availability(False, f"no connector on this host enables {operation} for {typed.value or 'this item'}")


def _resolved(
    target: str,
    connector_type: str,
    typed: _ItemType,
    submission: ClientSubmission,
    *,
    is_uri: bool,
    observe: Availability | None = None,
    origin: str | None = None,
    multi_part: bool = False,
) -> Resolution:
    native = typed.known and (typed.value is None or typed.value in URL_TARGET_TEXT_TYPES)
    operations: dict[str, Availability] = {}
    for name in OPERATIONS:
        if name == "observe" and observe is not None:
            operations[name] = observe
            continue
        operations[name] = _operation(
            name,
            submission=submission,
            connector_type=connector_type,
            typed=typed,
            native=native,
            is_uri=is_uri,
        )
    return Resolution(
        target=target,
        connector_type=connector_type,
        item_type=typed.value,
        native=native,
        operations=operations,
        type_detail=None if typed.known else typed.detail,
        origin=origin,
        multi_part=multi_part,
    )


def resolve_for_type(file_type: str, connector_type: str, submission: ClientSubmission) -> Resolution:
    """
    The resolution of a local item of a known type (no file, no URI) for one connector, for `ragnart types`: the
    same availability rules as resolve() give an item of that type on this host. The target is the type itself
    (`<type>`), the connector is the one named (the filesystem connector when the type has none), and `native` is the
    rule for a Markdown or text type. The type is taken as given, lower-cased by the caller.
    """
    return _resolved(
        f"<{file_type}>",
        connector_type,
        _ItemType(file_type, True),
        submission,
        is_uri=False,
    )


def declarations(
    submission: ClientSubmission, config: dict | None = None, config_dir: Path | None = None,
) -> Declarations:
    """
    The declared connectors for the claim (F1). Without a configuration, the card's alone, as before. With one, the
    configuration's declared connectors, then each card connector whose type the configuration does not declare. A
    scheme owned by two different types is refused (DeclarationError). config_dir is the configuration's folder, for a
    relative fetcher or item_type path of the configuration; the card's paths are resolved against the card's folder.
    """
    card = tuple(declared_connectors(submission.connectors, submission.card_dir, allow_capabilities=True))
    card_web = web_hosts(submission.connectors)
    card_excluded = web_excluded_hosts(submission.connectors)
    if config is None:
        return Declarations(card, card_web, card_excluded)
    configured = tuple(declared_connectors(config, config_dir, allow_capabilities=False))
    configured_types = {connector.type for connector in configured}
    merged = configured + tuple(connector for connector in card if connector.type not in configured_types)
    owner: dict[str, str] = {}
    for connector in merged:
        for scheme in connector.schemes:
            if owner.get(scheme, connector.type) != connector.type:
                raise DeclarationError(
                    f"scheme {scheme!r} is claimed by connector {owner[scheme]!r} and by connector {connector.type!r}"
                )
            owner[scheme] = connector.type
    if config.get(WEB_CONNECTOR_KEY) is not None:
        return Declarations(merged, web_hosts(config), web_excluded_hosts(config))
    return Declarations(merged, card_web, card_excluded)


def _claim(uri: str, decl: Declarations) -> tuple[str | None, DeclaredConnector | None]:
    """
    The connector type that claims the URI, and its declared connector (None for a built-in connector). The order is the
    one of url_fetch.claim_connector_type: a declared connector, then the web connector, then the file connector.
    """
    claimant = url_fetch.claimant_among(uri, list(decl.connectors))
    if claimant is not None:
        return claimant.type, claimant
    if url_fetch.web_claims(uri, decl.web_hosts, decl.web_excluded):
        return CONNECTOR_WEB, None
    if url_fetch.file_claims(uri):
        return CONNECTOR_FILE, None
    return None, None


def _multi_part(connector_type: str, claimant: DeclaredConnector | None) -> bool:
    """The multi_part flag of the connector that claims an item (D100): declared, or the built-in one."""
    if claimant is not None:
        return claimant.multi_part
    return connector_type in MULTI_PART_CONNECTOR_TYPES


def _resolve_uri(uri: str, submission: ClientSubmission, decl: Declarations) -> Resolution:
    connector_type, claimant = _claim(uri, decl)
    if connector_type is None:
        raise CapabilityResolveError(f"unsupported item type: no connector claims {uri}")
    typed = _uri_item_type(uri, claimant, connector_type)
    return _resolved(
        uri, connector_type, typed, submission, is_uri=True, multi_part=_multi_part(connector_type, claimant),
    )


def _origin_observe(origin: str, submission: ClientSubmission, decl: Declarations) -> Availability:
    """
    observe for a notebook resource whose recorded origin is `origin` (F3): the connector and type of that origin decide
    a card's observe provider; without one, observe is harness-reported, as ragnart observe accepts the resource.
    """
    connector_type, claimant = _claim(origin, decl)
    if connector_type is not None:
        typed = _uri_item_type(origin, claimant, connector_type)
        capability = _declared(submission, connector_type, "observe", typed.value)
        if capability is not None:
            return _with_notes(_provider_availability(connector_type, capability), capability)
    return Availability(True, _HARNESS_OBSERVE)


def _notebook_origin(path: Path) -> str | None:
    """The recorded external or page origin of a local file that is a resource of a notebook, or None."""
    absolute = Path(os.path.abspath(path))
    root = notebook.find_project_root(absolute.parent)
    if root is None:
        return None
    return notebook.observable_resource_origin(root, os.path.relpath(absolute, root))


def _resolve_local(local: Path, submission: ClientSubmission, decl: Declarations) -> Resolution:
    origin = _notebook_origin(local)
    observe = _origin_observe(origin, submission, decl) if origin is not None else None
    return _resolved(
        str(local), CONNECTOR_FILESYSTEM, _local_item_type(local), submission,
        is_uri=False, observe=observe, origin=origin,
    )


def resolve(
    path_or_uri: str,
    submission: ClientSubmission,
    config: dict | None = None,
    config_dir: Path | None = None,
) -> Resolution:
    """
    Resolve one input to its item and the availability of each operation on this host.

    `config` is the configuration of the registry when one resolves (the loaded ragnart.yaml), and config_dir its folder;
    without it only the client card's connectors are declared (see declarations()). An existing local .url file is read,
    and its target URI is resolved as a URI. Any other existing local file is the filesystem connector's item, typed by
    its extension, and when it is a resource of a notebook with a recorded external or page origin, observable as that
    origin (F3). Anything else must be a URI (scheme://...) that a connector claims.

    Raises CapabilityResolveError naming the input when it is neither an existing file nor a URI, when a .url file
    cannot be read, or when no connector claims the URI.
    """
    decl = declarations(submission, config, config_dir)
    local = Path(os.path.expanduser(path_or_uri))
    if local.is_file():
        if local.suffix.lower() == _SHORTCUT_SUFFIX:
            try:
                target = url_fetch.read_url_shortcut(local)
            except ValueError as exc:
                raise CapabilityResolveError(str(exc)) from exc
            return _resolve_uri(target, submission, decl)
        return _resolve_local(local, submission, decl)
    if is_uri(path_or_uri):
        return _resolve_uri(path_or_uri, submission, decl)
    raise CapabilityResolveError(f"{path_or_uri}: not an existing file and not a URI (scheme://...)")
