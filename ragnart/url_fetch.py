"""
Fetch the target of a .url file (a Windows internet shortcut) for the url parser in ragnart/ingest.py, and fetch the
items of the connectors the configuration declares.

A .url file is an ordinary crawled file. Its parser reads the target from the URL= key of the [InternetShortcut]
section, and fetches it through the connector that claims the target. A fetcher is a callable
(uri, dest_dir) -> list[Part]: it writes the parts it chose into dest_dir and returns them. The parser then parses each
part by its file type. The fetchers are the only part that differs between instances:

  - the built-in http_fetcher gets public http and https items through ragnart/capture.py (fetch_item). It claims the
    http and https hosts that the top-level web_connector key lists (ragnart/connector_decl.py web_hosts), and every
    host when the key is absent;
  - an instance declares its own connectors in the configuration, as the top-level connectors list
    (ragnart/connector_decl.py):
        connectors:
          - type: examplestore
            hosts: ["*.example.com"]
            fetcher: "/path/to/fetchers/example.py:fetch"
    A relative file path resolves against the folder of the configuration file.

The choice of fetcher happens before any fetch (select_fetcher, fetcher_for_uri). A declared connector is tried first:
by host glob for an http or https URI, and by scheme for any other URI. Then the web connector claims an http or https
URI by its hosts. A URI that nothing claims is refused as an unsupported item type, and it is never fetched.

Connector contract (core, shared with connectors): item_caps(rag_cfg) returns (max_parts_per_item, fetch_max_total_bytes),
the two caps core enforces on every fetch of a connector item: at most that many parts, and at most that many bytes in
their files together. A connector that must refuse an item before downloading it (for example a folder listing) reads the
same values through item_caps, so it refuses exactly what core would ignore. rag_cfg is the registry's rag mapping
(config["rag"]), the mapping ingest_content receives. Defaults: 50 parts, 200 MB. A key that is not a number above 0
raises ValueError naming it.

A fetcher raises FetchTransientError for a failure that may pass on its own (a network error, an expired sign-in, HTTP
429 or 5xx). Any other exception is permanent. The caller records both as ordinary parse failures.
"""

from __future__ import annotations

import codecs
import configparser
import fnmatch
import hashlib
import importlib
import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import unquote, urlsplit

from . import capture
from .connector_decl import DEFAULT_WEB_HOSTS, DeclaredConnector, declared_connectors, web_hosts

# The section and key of a Windows internet shortcut.
_SHORTCUT_SECTION = "InternetShortcut"
_SHORTCUT_KEY = "URL"
_SHORTCUT_SCHEMES = ("http", "https")

# The loaded callables, by their "<path>:<name>" spec. A spec is loaded once per process.
_LOADED: dict[str, "Fetcher"] = {}


class FetchTransientError(Exception):
    """A fetch that failed for a reason that may pass on its own: a network error, or an expired sign-in."""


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


# A fetcher: fetch(uri, dest_dir) -> the parts of the item, each written into dest_dir.
Fetcher = Callable[[str, str], list[Part]]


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
    parts = urlsplit(url)
    if parts.scheme.lower() not in _SHORTCUT_SCHEMES or not parts.hostname:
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
) -> Fetcher:
    """
    Return the fetcher for an http or https URL: the first declared connector whose host glob matches the URL's host
    (lowercased), else http_fetcher when one of web_host_globs matches it. Only the chosen fetcher is loaded.

    Raises ValueError ("unsupported item type: no connector claims ...") when neither claims the host, or the URL has
    none.
    """
    host = (urlsplit(url).hostname or "").lower()
    if not host:
        raise _unclaimed(url)
    for connector in connectors:
        if any(fnmatch.fnmatchcase(host, pattern) for pattern in connector.hosts):
            return load_callable(connector.spec)
    if any(fnmatch.fnmatchcase(host, pattern) for pattern in web_host_globs):
        return http_fetcher
    raise _unclaimed(url)


def fetcher_for_uri(uri: str, cfg: dict, base_dir: Path | None = None) -> Fetcher:
    """
    Return the fetcher for an item's URI. An http or https URI gets the fetcher select_fetcher chooses by its host, from
    the declared connectors and then the web connector's hosts (web_hosts of the configuration). Any other URI gets the
    fetcher of the declared connector that owns its scheme.

    Raises ValueError ("unsupported item type: no connector claims ...") when no connector claims the URI. Nothing is
    fetched by this function.
    """
    scheme = urlsplit(uri).scheme.lower()
    connectors = declared_connectors(cfg, base_dir)
    if scheme in _SHORTCUT_SCHEMES:
        return select_fetcher(uri, connectors, web_hosts(cfg))
    for connector in connectors:
        if scheme in connector.schemes:
            return load_callable(connector.spec)
    raise _unclaimed(uri)


def _last_segment(url: str) -> str | None:
    """The last non-empty segment of the URL's path, decoded: the title of a part that gives none."""
    segments = [segment for segment in urlsplit(url).path.split("/") if segment]
    return unquote(segments[-1]) if segments else None


def http_fetcher(url: str, dest_dir: str) -> list[Part]:
    """
    Fetch a public http or https item through ragnart/capture.py (fetch_item), and write its raw bytes into dest_dir as
    target.<file type>. The file type is the server's media type, or the URL's extension when that is missing or generic
    (capture.file_type_for). The one part's part URI is the URL. Its title is the HTML <title> of an html item, else the
    last segment of the URL's path.

    capture.UnsupportedTypeError ("unsupported item type: <media type> (<url>)") is raised before anything is written,
    and is permanent. Raises FetchTransientError for a transport error, a timeout, HTTP 429 or a 5xx answer, and
    CaptureError (permanent) for every other refusal or failure.
    """
    try:
        item = capture.fetch_item(url)
    except capture.CaptureError as exc:
        if exc.transient:
            raise FetchTransientError(str(exc)) from exc
        raise
    file_type = item["file_type"]
    path = Path(dest_dir) / f"target.{file_type}"
    path.write_bytes(item["content"])
    title = item["title"] or _last_segment(url)
    return [Part(path=str(path), file_type=file_type, part_uri=url, title=title)]


def fetch_url(url: str, cfg: dict, dest_dir: str, base_dir: Path | None = None) -> list[Part]:
    """Fetch a URI with the fetcher that fetcher_for_uri chooses for it, writing the parts into dest_dir."""
    return fetcher_for_uri(url, cfg, base_dir)(url, dest_dir)
