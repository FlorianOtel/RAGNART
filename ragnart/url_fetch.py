"""
Fetch the target of a .url file (a Windows internet shortcut) for the url parser in ragnart/ingest.py, and fetch the
items of the connectors the configuration declares.

A .url file is an ordinary crawled file. Its parser reads the target from the URL= key of the [InternetShortcut]
section, picks a fetcher by the target's host, and parses the bytes the fetcher returns with the parser for their type.
The fetchers are the only part that differs between instances:

  - the built-in http_fetcher gets public http and https pages through ragnart/capture.py (fetch_and_convert);
  - an instance declares its own connectors in the configuration, as the top-level connectors list
    (ragnart/connector_decl.py):
        connectors:
          - type: examplestore
            hosts: ["*.example.com"]
            fetcher: "/path/to/fetchers/example.py:fetch"
    The first connector whose host glob matches wins; a host that matches none gets http_fetcher. A fetcher is a
    callable (url) -> FetchResult, named as "<file.py>:<callable>" or "<package.module>:<callable>". A relative file
    path resolves against the folder of the configuration file.

A declared connector that owns a URI scheme is the fetcher of the items whose URI has that scheme (fetcher_for_uri).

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
from urllib.parse import urlsplit

from . import capture
from .connector_decl import DeclaredConnector, declared_connectors

# The section and key of a Windows internet shortcut.
_SHORTCUT_SECTION = "InternetShortcut"
_SHORTCUT_KEY = "URL"
_SHORTCUT_SCHEMES = ("http", "https")

# The loaded callables, by their "<path>:<name>" spec. A spec is loaded once per process.
_LOADED: dict[str, Callable[[str], "FetchResult"]] = {}


class FetchTransientError(Exception):
    """A fetch that failed for a reason that may pass on its own: a network error, or an expired sign-in."""


@dataclass(frozen=True)
class FetchResult:
    """
    What a fetcher returns: the target's bytes, their file type (the suffix the parser reads them by, e.g. 'pdf' or
    'md'), the canonical identity of the target (origin_uri), and its title when the source gives one.
    """

    data: bytes
    file_type: str
    origin_uri: str
    title: str | None = None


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


def load_callable(spec: str) -> Callable[[str], FetchResult]:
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


def select_fetcher(url: str, connectors: list[DeclaredConnector]) -> Callable[[str], FetchResult]:
    """
    Return the fetcher for a URL: the first declared connector whose host glob matches the URL's host (lowercased),
    else http_fetcher. Only the matching connector's fetcher is loaded.
    """
    host = (urlsplit(url).hostname or "").lower()
    for connector in connectors:
        if any(fnmatch.fnmatchcase(host, pattern) for pattern in connector.hosts):
            return load_callable(connector.spec)
    return http_fetcher


def fetcher_for_uri(uri: str, cfg: dict, base_dir: Path | None = None) -> Callable[[str], FetchResult]:
    """
    Return the fetcher for an item's URI. An http or https URI gets the fetcher select_fetcher chooses by its host. Any
    other URI gets the fetcher of the declared connector that owns its scheme.

    Raises ValueError ("no connector owns scheme ...") when no declared connector owns the scheme.
    """
    scheme = urlsplit(uri).scheme.lower()
    connectors = declared_connectors(cfg, base_dir)
    if scheme in _SHORTCUT_SCHEMES:
        return select_fetcher(uri, connectors)
    for connector in connectors:
        if scheme in connector.schemes:
            return load_callable(connector.spec)
    raise ValueError(f"no connector owns scheme {scheme}")


def http_fetcher(url: str) -> FetchResult:
    """
    Fetch a public http or https page or document through ragnart/capture.py, and return its bytes as the parser needs
    them: a PDF as PDF, a page or text as Markdown ('md'). origin_uri is the URL, and the title is the one capture found.

    Raises FetchTransientError for a transport error, a timeout, HTTP 429 or a 5xx answer; CaptureError (permanent)
    for every other refusal or failure.
    """
    try:
        captured = capture.fetch_and_convert(url)
    except capture.CaptureError as exc:
        if exc.transient:
            raise FetchTransientError(str(exc)) from exc
        raise
    file_type = "pdf" if captured["kind"] == "pdf" else "md"
    return FetchResult(
        data=captured["content"],
        file_type=file_type,
        origin_uri=url,
        title=captured["title"],
    )


def fetch_url(url: str, cfg: dict, base_dir: Path | None = None) -> FetchResult:
    """Fetch a URL with the fetcher that the declared connectors select for its host (http_fetcher by default)."""
    return select_fetcher(url, declared_connectors(cfg, base_dir))(url)
