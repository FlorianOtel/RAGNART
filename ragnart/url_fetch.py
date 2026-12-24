"""
Fetch the target of a .url file (a Windows internet shortcut) for the url parser in ragnart/ingest.py, and fetch the
items of the connectors the configuration declares.

A .url file is an ordinary crawled file. Its parser reads the target from the URL= key of the [InternetShortcut]
section, and fetches it through the connector that claims the target. A fetcher is a callable
(uri, dest_dir) -> FetchedItem: it writes the parts it chose into dest_dir and returns them with the item's canonical
URI. The parser then parses each part by its file type, and the item's URI is its identity (the origin of a .url item,
and the key of a registry-level add). The fetchers are the only part that differs between instances:

  - the built-in http_fetcher gets public http and https items through ragnart/capture.py (fetch_item). It claims the
    http and https hosts that the top-level web_connector key lists (ragnart/connector_decl.py web_hosts), less the
    hosts its exclude_hosts list names (web_excluded_hosts), and every host when the key is absent;
  - an instance declares its own connectors in the configuration, as the top-level connectors list
    (ragnart/connector_decl.py):
        connectors:
          - type: examplestore
            hosts: ["*.example.com"]
            fetcher: "/path/to/fetchers/example.py:fetch"
    A relative file path resolves against the folder of the configuration file.

The choice of fetcher happens before any fetch (select_fetcher, fetcher_for_uri). A declared connector is tried first:
by host glob for an http or https URI, and by scheme for any other URI. Then the web connector claims an http or https
URI by its hosts. A URI that nothing claims is refused as an unsupported item type, and it is never fetched. A bare file:// URI is the
built-in file connector's (file_fetcher): after the declared connectors and the web connector, it copies the local file.

Connector contract (core, shared with connectors): item_caps(rag_cfg) returns (max_parts_per_item, fetch_max_total_bytes),
the two caps core enforces on every fetch of a connector item: at most that many parts, and at most that many bytes in
their files together. A connector that must refuse an item before downloading it (for example a folder listing) reads the
same values through item_caps, so it refuses exactly what core would ignore. Such a connector raises ItemTooLarge
(a listing that shows an item over those caps) before it downloads anything: core then ignores the item with the
exception's text as its reason, as it does for its own caps, and records it as ignored rather than failed. rag_cfg is the registry's rag mapping
(config["rag"]), the mapping ingest_content receives. Defaults: 50 parts, 200 MB. A key that is not a number above 0
raises ValueError naming it.

The item's URI (FetchedItem.uri) is its canonical identity: <system>://<collection>/<native id> (D72) for a declared
connector, whatever scheme the request came in by. For the built-in web connector it is the URL that was requested, not
the URL after redirects: the key stays the same across redirects, so a re-add lands on the same item. A declared
connector whose items have no URI of its own may return the requested URI. The URI must be non-empty; a registry-level
add keys the item by it, and only a scheme a submitted connector owns can be keyed (ragnart/cli.py).

A fetcher raises FetchTransientError for a failure that may pass on its own (a network error, an expired sign-in, HTTP
429 or 5xx). Any other exception is permanent. The caller records both as ordinary parse failures.

A fetcher may raise ItemGone when the target no longer exists (HTTP 404 or 410, a host name that does not exist), and
ItemAccessDenied when the target refuses access (HTTP 401 or 403). Both are permanent, and core records the item as
ignored rather than failed: ItemGone with the exception's text as its reason, ItemAccessDenied with "access denied: "
and the text. The item stays ignored until its .url file changes. A fetcher raises ValueError for a link form it does
not support, and core ignores that item too.
"""

from __future__ import annotations

import codecs
import configparser
import fnmatch
import hashlib
import importlib
import importlib.util
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlsplit

from . import capture
from .catalogue import CONNECTOR_FILE, CONNECTOR_WEB
from .connector_decl import (
    DEFAULT_WEB_HOSTS,
    DeclaredConnector,
    declared_connectors,
    owned_schemes,
    web_excluded_hosts,
    web_hosts,
)

# The section and key of a Windows internet shortcut.
_SHORTCUT_SECTION = "InternetShortcut"
_SHORTCUT_KEY = "URL"
_SHORTCUT_SCHEMES = ("http", "https")
_FILE_SCHEME = "file"
_FILE_HOSTS = ("", "localhost")

# The loaded callables, by their "<path>:<name>" spec. A spec is loaded once per process.
_LOADED: dict[str, "Fetcher"] = {}


class FetchTransientError(Exception):
    """A fetch that failed for a reason that may pass on its own: a network error, or an expired sign-in."""


class ItemGone(Exception):
    """
    A target that no longer exists: HTTP 404 or 410, or a host name that does not exist. Permanent. Core records the
    item ignored, with the exception's text as its reason, final until the item's file changes. A connector may raise
    it.
    """


class ItemAccessDenied(Exception):
    """
    A target that refuses access: HTTP 401 or 403. Permanent. Core records the item ignored, with "access denied: " and
    the exception's text as its reason, final until the item's file changes. A connector may raise it.
    """


class ItemTooLarge(Exception):
    """
    An item that a connector sees, from its listing, to be over the caps of item_caps, raised before anything is
    downloaded. Core ignores the item with the exception's text as its reason, the same outcome as its own caps: the
    item is recorded as ignored, not failed, and is not transient.
    """


@dataclass(frozen=True)
class Part:
    """
    One part of a fetched item, as a fetcher wrote it: path is the file in the fetch's dest_dir, file_type the suffix
    the parser reads it by (e.g. 'pdf' or 'md'), and part_uri the identity the connector gives the part. The part URI
    is opaque to core and non-empty. title is the part's title when the source gives one.
    """

    path: str
    file_type: str
    part_uri: str
    title: str | None = None


@dataclass(frozen=True)
class FetchedItem:
    """
    One fetched item: uri is the item's canonical identity (see the connector contract above), parts its parts in fetch
    order, each written into the fetch's dest_dir. modified_at (a UTC ISO-8601 string) and version (an ETag or change
    tag) are the target's own time and version as its source reports them, None when the source reports none; the
    registry compares them with what it stored for the item (D92).
    """

    uri: str
    parts: list[Part]
    modified_at: str | None = None
    version: str | None = None


# A fetcher: fetch(uri, dest_dir) -> the item fetched, its parts written into dest_dir.
Fetcher = Callable[[str, str], FetchedItem]


DEFAULT_MAX_PARTS_PER_ITEM = 50
DEFAULT_FETCH_MAX_TOTAL_BYTES = 200_000_000


def _positive_cap(section: dict, name: str, default: int, dotted: str) -> int:
    value = section.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
        raise ValueError(f"{dotted} must be a number above 0, not {value!r}")
    return int(value)


def item_caps(rag_cfg: dict) -> tuple[int, int]:
    """
    Return (max_parts_per_item, fetch_max_total_bytes) from a registry's rag mapping: rag.admission.max_parts_per_item
    and rag.conversion.fetch_max_total_bytes. Code defaults apply when a key is absent.

    This is the one definition of the caps: ragnart/ingest.py enforces them after a fetch, and a connector reads them
    here to refuse an item before it downloads it.
    """
    admission_cfg = rag_cfg.get("admission") or {}
    conversion_cfg = rag_cfg.get("conversion") or {}
    max_parts = _positive_cap(admission_cfg, "max_parts_per_item", DEFAULT_MAX_PARTS_PER_ITEM,
                              "rag.admission.max_parts_per_item")
    max_total_bytes = _positive_cap(conversion_cfg, "fetch_max_total_bytes", DEFAULT_FETCH_MAX_TOTAL_BYTES,
                                    "rag.conversion.fetch_max_total_bytes")
    return max_parts, max_total_bytes


def _unclaimed(uri: str) -> ValueError:
    """The refusal of a URI that no connector claims."""
    return ValueError(f"unsupported item type: no connector claims {uri}")


def _decode_shortcut(raw: bytes) -> str:
    """The text of a shortcut file: UTF-8 (a BOM is dropped), else latin-1, which never fails."""
    if raw.startswith(codecs.BOM_UTF8):
        return raw[len(codecs.BOM_UTF8):].decode("utf-8", errors="replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def is_shortcut_target(url: str) -> bool:
    """True when the URL is an http or https URL with a host: the only kind a .url shortcut may name."""
    parts = urlsplit(url)
    return parts.scheme.lower() in _SHORTCUT_SCHEMES and bool(parts.hostname)


def read_url_shortcut(path: str | Path) -> str:
    """
    Return the target URL of a .url file: the URL key of its [InternetShortcut] section.

    Raises ValueError when the file has no such key, is not a readable INI file, or names a target that is not an
    http or https URL with a host. interpolation is off, so a '%' in a URL is kept as it is.
    """
    text = _decode_shortcut(Path(path).read_bytes())
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        raise ValueError(f"{Path(path).name} is not a readable internet shortcut: {exc}") from exc
    url = parser.get(_SHORTCUT_SECTION, _SHORTCUT_KEY, fallback="").strip()
    if not url:
        raise ValueError(f"{Path(path).name} has no [{_SHORTCUT_SECTION}] {_SHORTCUT_KEY} entry")
    if not is_shortcut_target(url):
        raise ValueError(f"{Path(path).name} names {url!r}, which is not an http or https URL with a host")
    return url


def load_callable(spec: str) -> Fetcher:
    """
    Return the callable a spec names, loaded once per process.

    A '<file.py>:<name>' spec is loaded from that file under a name derived from its path, so two files with the same
    name do not collide. A '<module>:<name>' spec is imported. ValueError when the file, module or callable is missing
    or the name is not callable.
    """
    cached = _LOADED.get(spec)
    if cached is not None:
        return cached
    module_part, separator, name = spec.rpartition(":")
    if not separator:
        raise ValueError(f"fetcher spec {spec!r} has no ':<callable>'")
    if module_part.endswith(".py"):
        path = Path(module_part)
        if not path.is_file():
            raise ValueError(f"fetcher file {path} does not exist")
        digest = hashlib.sha256(str(path).encode("utf-8")).hexdigest()[:12]
        module_spec = importlib.util.spec_from_file_location(f"ragnart_url_fetcher_{digest}", path)
        if module_spec is None or module_spec.loader is None:
            raise ValueError(f"fetcher file {path} cannot be loaded as a module")
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
    else:
        module = importlib.import_module(module_part)
    func = getattr(module, name, None)
    if not callable(func):
        raise ValueError(f"fetcher {spec!r} does not name a callable")
    _LOADED[spec] = func
    return func


def select_fetcher(
    url: str, connectors: list[DeclaredConnector], web_host_globs: tuple[str, ...] = DEFAULT_WEB_HOSTS,
    exclude_host_globs: tuple[str, ...] = (),
) -> Fetcher:
    """
    Return the fetcher for an http or https URL: the first declared connector whose host glob matches the URL's host
    (lowercased), else http_fetcher when one of web_host_globs matches it and none of exclude_host_globs does. Only the
    chosen fetcher is loaded. An excluded host is never claimed by the web connector, but a declared connector whose
    host glob matches it still claims it.

    Raises ValueError ("unsupported item type: no connector claims ...") when neither claims the host, or the URL has
    none.
    """
    host = (urlsplit(url).hostname or "").lower()
    if not host:
        raise _unclaimed(url)
    for connector in connectors:
        if any(fnmatch.fnmatchcase(host, pattern) for pattern in connector.hosts):
            return load_callable(connector.spec)
    if any(fnmatch.fnmatchcase(host, pattern) for pattern in exclude_host_globs):
        raise _unclaimed(url)
    if any(fnmatch.fnmatchcase(host, pattern) for pattern in web_host_globs):
        return http_fetcher
    raise _unclaimed(url)


def _claimant(uri: str, connectors: list[DeclaredConnector]) -> DeclaredConnector | None:
    """The first declared connector that claims the URI: by host glob for http or https, else by scheme. None if none."""
    scheme = urlsplit(uri).scheme.lower()
    if scheme in _SHORTCUT_SCHEMES:
        host = (urlsplit(uri).hostname or "").lower()
        if not host:
            return None
        for connector in connectors:
            if any(fnmatch.fnmatchcase(host, pattern) for pattern in connector.hosts):
                return connector
        return None
    for connector in connectors:
        if scheme in owned_schemes(connector):
            return connector
    return None


def declared_connector_for_uri(uri: str, cfg: dict, base_dir: Path | None = None) -> DeclaredConnector | None:
    """
    Return the declared connector that fetcher_for_uri would choose for the URI, or None when the built-in web connector
    (or no connector) claims it. Nothing is loaded or fetched. It is the rule fetcher_for_uri applies, so a caller can name
    the connector that fetches an item before it fetches.
    """
    return _claimant(uri, declared_connectors(cfg, base_dir, allow_capabilities=True))


def claimant_among(uri: str, connectors: list[DeclaredConnector]) -> DeclaredConnector | None:
    """
    The declared connector that claims the URI among the given ones: by host glob for http or https, else by scheme.
    None when none of them claims it (the built-in web connector is not among them; see web_claims).
    """
    return _claimant(uri, list(connectors))


def web_claims(uri: str, web_host_globs: tuple[str, ...], exclude_host_globs: tuple[str, ...]) -> bool:
    """
    True when the built-in web connector claims the URI: an http or https URI whose host matches one of web_host_globs
    and none of exclude_host_globs (an excluded host is never claimed by it).
    """
    if urlsplit(uri).scheme.lower() not in _SHORTCUT_SCHEMES:
        return False
    host = (urlsplit(uri).hostname or "").lower()
    if not host:
        return False
    if any(fnmatch.fnmatchcase(host, pattern) for pattern in exclude_host_globs):
        return False
    return any(fnmatch.fnmatchcase(host, pattern) for pattern in web_host_globs)


def file_claims(uri: str) -> bool:
    """True when the built-in file connector claims the URI: a bare file:// URI with no host (or localhost)."""
    parts = urlsplit(uri)
    return parts.scheme.lower() == _FILE_SCHEME and parts.netloc.lower() in _FILE_HOSTS


def claim_connector_type(uri: str, cfg: dict, base_dir: Path | None = None) -> str | None:
    """
    Return the type of the connector that fetcher_for_uri would choose for the URI, or None when no connector claims it.
    It follows the same claim order: a declared connector by host glob (http or https) or by scheme, then the built-in
    web connector for an http or https host it claims (web_hosts, less web_excluded_hosts). Nothing is imported,
    loaded or fetched, so it works for a connector whose fetcher is not on this host.
    """
    claimant = claimant_among(uri, declared_connectors(cfg, base_dir, allow_capabilities=True))
    if claimant is not None:
        return claimant.type
    if web_claims(uri, web_hosts(cfg), web_excluded_hosts(cfg)):
        return CONNECTOR_WEB
    if file_claims(uri):
        return CONNECTOR_FILE
    return None


def fetcher_for_uri(uri: str, cfg: dict, base_dir: Path | None = None) -> Fetcher:
    """
    Return the fetcher for an item's URI. An http or https URI gets the fetcher select_fetcher chooses by its host, from
    the declared connectors and then the web connector's hosts (web_hosts of the configuration, less the
    web_excluded_hosts). Any other URI gets the
    fetcher of the declared connector that owns its scheme.

    Raises ValueError ("unsupported item type: no connector claims ...") when no connector claims the URI. Nothing is
    fetched by this function.
    """
    scheme = urlsplit(uri).scheme.lower()
    connectors = declared_connectors(cfg, base_dir, allow_capabilities=True)
    if scheme in _SHORTCUT_SCHEMES:
        return select_fetcher(uri, connectors, web_hosts(cfg), web_excluded_hosts(cfg))
    for connector in connectors:
        if scheme in owned_schemes(connector):
            return load_callable(connector.spec)
    if file_claims(uri):
        return file_fetcher
    raise _unclaimed(uri)


def last_path_segment(url: str) -> str | None:
    """The last non-empty segment of the URL's path, decoded: the title of a part that gives none, and the default
    file name of a link written by add --url."""
    segments = [segment for segment in urlsplit(url).path.split("/") if segment]
    return unquote(segments[-1]) if segments else None


def http_fetcher(url: str, dest_dir: str, *, transport=None) -> FetchedItem:
    """
    Fetch a public http or https item through ragnart/capture.py (fetch_item), and write its raw bytes into dest_dir as
    target.<file type>. The file type is the server's media type, or the URL's extension when that is missing or generic
    (capture.file_type_for). The one part's part URI is the URL. Its title is the HTML <title> of an html item, else the
    last segment of the URL's path.

    The item's URI is the URL that was requested, not capture's final URL after redirects: the key a registry holds the
    item under must not change when a page redirects, so a re-add lands on the same item. The final URL is not stored.

    capture.UnsupportedTypeError ("unsupported item type: <media type> (<url>)") is raised before anything is written,
    and is permanent. Raises FetchTransientError for a transport error, a timeout, HTTP 429 or a 5xx answer, ItemGone
    for HTTP 404 or 410 and for a host name that does not exist, ItemAccessDenied for HTTP 401 or 403, and CaptureError
    (permanent) for every other refusal or failure.

    transport is an httpx transport passed to capture.fetch_item (tests use httpx.MockTransport); None sends real requests.
    """
    kwargs = {} if transport is None else {"transport": transport}
    try:
        item = capture.fetch_item(url, **kwargs)
    except capture.CaptureError as exc:
        if exc.transient:
            raise FetchTransientError(str(exc)) from exc
        if exc.status in (404, 410) or capture.is_nxdomain(exc):
            raise ItemGone(str(exc)) from exc
        if exc.status in (401, 403):
            raise ItemAccessDenied(str(exc)) from exc
        raise
    file_type = item["file_type"]
    path = Path(dest_dir) / f"target.{file_type}"
    path.write_bytes(item["content"])
    title = item["title"] or last_path_segment(url)
    return FetchedItem(
        uri=url, parts=[Part(path=str(path), file_type=file_type, part_uri=url, title=title)],
        modified_at=item["modified_at"], version=item["version"],
    )


def _file_path(uri: str) -> Path:
    """The local path a bare file:// URI names. ValueError for a URI the file connector does not claim."""
    if not file_claims(uri):
        raise _unclaimed(uri)
    return Path(unquote(urlsplit(uri).path))


def file_fetcher(uri: str, dest_dir: str) -> FetchedItem:
    """
    Copy the local file a bare file:// URI names into dest_dir as target.<suffix>: the built-in file connector's fetch.
    The file's bytes are its one part, whose part URI is the URI and whose title is the file name. modified_at is the
    file's modification time in UTC. The item's URI is the URI that was requested.

    ItemGone when there is no file at the path (a missing file or a broken link), ItemAccessDenied when the file cannot
    be read, ItemTooLarge when it is over DEFAULT_FETCH_MAX_TOTAL_BYTES (checked before it is read). ValueError for a
    folder, a file with no suffix (its type is unknown), or a URI with a host.
    """
    path = _file_path(uri)
    if not path.exists():
        raise ItemGone(f"no file at {path}")
    if path.is_dir():
        raise ValueError(f"{path} is a folder, not a file; a folder is not an origin")
    file_type = path.suffix[1:].lower()
    if not file_type:
        raise ValueError(f"{path.name} has no file suffix, so its file type is unknown")
    try:
        stat = path.stat()
        if stat.st_size > DEFAULT_FETCH_MAX_TOTAL_BYTES:
            raise ItemTooLarge(f"{path.name} is {stat.st_size} bytes, over the {DEFAULT_FETCH_MAX_TOTAL_BYTES} byte limit")
        target = Path(dest_dir) / f"target.{file_type}"
        shutil.copyfile(path, target)
    except PermissionError as exc:
        raise ItemAccessDenied(f"cannot read {path}") from exc
    except FileNotFoundError as exc:
        raise ItemGone(f"no file at {path}") from exc
    modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
    return FetchedItem(
        uri=uri, parts=[Part(path=str(target), file_type=file_type, part_uri=uri, title=path.name)],
        modified_at=modified,
    )


def check_fetched(result: object, uri: str) -> FetchedItem:
    """
    Return a fetcher's result as a FetchedItem, or raise ValueError naming the URI: the result must be a FetchedItem
    whose uri is a non-empty string. A fetcher that returns anything else breaks the connector contract, and the item is
    refused rather than keyed by a guess.
    """
    if not isinstance(result, FetchedItem):
        raise ValueError(f"the fetcher of {uri} did not return a FetchedItem (returned {type(result).__name__})")
    if not isinstance(result.uri, str) or not result.uri:
        raise ValueError(f"the fetcher of {uri} returned an item without a URI")
    for name in ("modified_at", "version"):
        value = getattr(result, name)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"the fetcher of {uri} returned a {name} that is not a string")
    return result


def fetch_url(url: str, cfg: dict, dest_dir: str, base_dir: Path | None = None) -> FetchedItem:
    """Fetch a URI with the fetcher that fetcher_for_uri chooses for it, writing the parts into dest_dir."""
    return check_fetched(fetcher_for_uri(url, cfg, base_dir)(url, dest_dir), url)
