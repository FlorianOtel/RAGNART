"""
Fetch one origin of a notebook resource through the connector that claims its URI, on the host that runs the fetch
(D100 point 1). This is the one fetch path that capture, the non-cached add and commit (first fetch and --refresh) share.

An origin is named by a URI in the D97 form, [<connector>+]<http | https | file URL>. A pointer file (POINTER_SUFFIX,
".ptr") holds that URI on one line: the non-cached resource of ragnart/notebook.py. The claim follows
ragnart/url_fetch.py (claim_connector_type, fetcher_for_uri): a declared connector first, then the built-in web connector
for an http or https host it claims, then the built-in file connector for a bare file:// URI.

fetch_origin returns the one fragment the connector wrote into dest_dir, or raises OriginFetchError with a state:
  - "missing": the origin no longer exists (ItemGone: HTTP 404 or 410, a host that does not exist, a file that is gone);
  - "stale": every other failure, which may pass on its own or needs the operator (a transient fetch error, access
    denied, an unsupported type or claim, a path the filesystem source does not admit, a fragment over the caps, a
    multi-part origin, which is not built yet).

This module does not import ragnart/notebook.py; notebook.py imports it.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import capture, url_fetch
from .catalogue import CONNECTOR_FILE, MULTI_PART_CONNECTOR_TYPES, CatalogueError
from .config import ConfigError, resolve_config_path
from .scanner import filesystem_path_refusal

# The suffix of a pointer file: a non-cached resource holds the origin's URI on one line (D100, decision A).
POINTER_SUFFIX = ".ptr"

STATE_MISSING = "missing"
STATE_STALE = "stale"


class OriginFetchError(Exception):
    """
    A fetch of an origin that did not yield a fragment. state is STATE_MISSING (the origin is gone) or STATE_STALE (any
    other failure); reason is the text to show the operator.
    """

    def __init__(self, state: str, reason: str) -> None:
        super().__init__(reason)
        self.state = state
        self.reason = reason


@dataclass(frozen=True)
class FetchedOrigin:
    """
    The one fragment of a fetched origin: path is the file the connector wrote into dest_dir, file_type the suffix it is
    parsed by, title the fragment's title when the source gives one, modified_at and version the origin's own time and
    version (None when the source reports none).
    """

    path: str
    file_type: str
    title: str | None
    modified_at: str | None
    version: str | None


def pointer_text(uri: str) -> str:
    """The text of a pointer file for the URI: the URI on one line, with a newline at its end. ValueError for a URI that
    spans lines."""
    if not uri or "\n" in uri or "\r" in uri:
        raise ValueError(f"an origin URI is one non-empty line, not {uri!r}")
    return f"{uri}\n"


def read_pointer(path: str | Path) -> str:
    """
    Return the origin URI a pointer file holds. Blank lines and lines starting with '#' are ignored. ValueError when the
    file cannot be read or does not hold exactly one URI line. Whether a connector claims the URI is not checked here:
    fetch_origin refuses an unclaimed URI as stale.
    """
    name = Path(path).name
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ValueError(f"cannot read pointer {name}: {exc}") from exc
    lines = [line.strip() for line in text.splitlines()]
    uris = [line for line in lines if line and not line.startswith("#")]
    if len(uris) != 1:
        raise ValueError(f"pointer {name} must hold exactly one origin URI, found {len(uris)}")
    return uris[0]


def connector_base_dir(config_dir: Path | None) -> Path | None:
    """The folder declared connector paths are relative to: config_dir, else the folder of the configuration file
    (resolve_config_path), else None when no configuration path can be named."""
    if config_dir is not None:
        return Path(config_dir)
    try:
        return resolve_config_path(None).parent
    except ConfigError:
        return None


def _file_refusal(uri: str, config: dict) -> str | None:
    """Why the filesystem source does not admit the file a file:// URI names (its policy only), or None when it does."""
    path = unquote(urlsplit(uri).path)
    try:
        return filesystem_path_refusal(path, config, under_crawl_root=False)
    except CatalogueError as exc:
        return str(exc)


def fetch_origin(
    uri: str,
    config: dict,
    dest_dir: str | Path,
    *,
    config_dir: str | Path | None = None,
    transport=None,
) -> FetchedOrigin:
    """
    Fetch the origin URI through the connector that claims it, writing its fragment into dest_dir, and return the
    fragment. config is the loaded configuration; config_dir is the folder declared connector paths resolve against
    (None: the folder of the configuration file, if one can be named). transport, an httpx transport, is passed to the
    built-in web connector only (tests use httpx.MockTransport).

    Raises OriginFetchError (state "missing" or "stale"), as the module docstring sets out. A connector that returns more
    than one fragment is refused: a single-part connector is an error, and a multi-part connector's origin is not built
    yet.
    """
    base_dir = connector_base_dir(config_dir)
    claimant = url_fetch.declared_connector_for_uri(uri, config, base_dir)
    if claimant is not None:
        connector_type, multi_part = claimant.type, claimant.multi_part
    else:
        connector_type = url_fetch.claim_connector_type(uri, config, base_dir)
        if connector_type is None:
            raise OriginFetchError(STATE_STALE, f"unsupported item type: no connector claims {uri}")
        multi_part = connector_type in MULTI_PART_CONNECTOR_TYPES

    if connector_type == CONNECTOR_FILE:
        refusal = _file_refusal(uri, config)
        if refusal:
            raise OriginFetchError(STATE_STALE, refusal)

    try:
        fetcher = url_fetch.fetcher_for_uri(uri, config, base_dir)
    except ValueError as exc:
        raise OriginFetchError(STATE_STALE, str(exc)) from exc
    if transport is not None and fetcher is url_fetch.http_fetcher:
        fetcher = functools.partial(url_fetch.http_fetcher, transport=transport)

    try:
        item = url_fetch.check_fetched(fetcher(uri, str(dest_dir)), uri)
    except url_fetch.ItemGone as exc:
        raise OriginFetchError(STATE_MISSING, str(exc)) from exc
    except url_fetch.ItemAccessDenied as exc:
        raise OriginFetchError(STATE_STALE, f"access denied: {exc}") from exc
    except (url_fetch.FetchTransientError, url_fetch.ItemTooLarge, capture.CaptureError, ValueError, OSError) as exc:
        raise OriginFetchError(STATE_STALE, str(exc)) from exc

    if not item.parts:
        raise OriginFetchError(STATE_STALE, f"no fragment was fetched for {uri}")
    if len(item.parts) > 1:
        count = len(item.parts)
        if multi_part:
            raise OriginFetchError(
                STATE_STALE, f"multi-part origins are not built yet: {uri} returned {count} fragments",
            )
        raise OriginFetchError(
            STATE_STALE, f"the {connector_type} connector is single-part but returned {count} parts for {uri}",
        )
    part = item.parts[0]
    return FetchedOrigin(
        path=str(part.path), file_type=part.file_type, title=part.title,
        modified_at=item.modified_at, version=item.version,
    )
