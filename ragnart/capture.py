"""
Fetch a web page or document for a notebook's inbox (design §7.3, NB-B7): `ragnart capture <url>` and the Claude Code
capture hook, which runs it when WebFetch reads a page.

fetch_item fetches one URL as one item of a type the registry parses. The .url connector (ragnart/url_fetch.py) and the
notebook capture (ragnart/notebook.py) both use it:
  - http and https only. Every request of a redirect chain is checked, and so is the final URL; the chain is capped.
  - the body is streamed and the fetch is abandoned as soon as it passes max_bytes, so an oversized page is never
    held in memory whole. A Content-Length above the cap is refused before any byte is read.
  - a non-2xx answer is refused, naming the status.
  - the file type is the server's media type (MEDIA_TYPE_FILE_TYPES, its parameters ignored). Only a missing or generic
    media type (GENERIC_MEDIA_TYPES) falls back to the URL path's extension (EXTENSION_FILE_TYPES). A type that
    nothing parses is refused by name (UnsupportedTypeError), before its body is read.
  - a pdf must start with %PDF. The bytes are returned as fetched; nothing is converted here.
The notebook capture keeps an html page as Markdown: docling converts it (convert_html, the CPU-pinned converter that
ragnart/ingest.py shares for the .html files it parses), so the output is the same on the Linux and macOS registries. It
keeps text/plain and text/markdown as Markdown with front matter, a pdf as fetched, and every other type as fetched.
The title of an html page is the HTML <title>, else the first heading (parsed with html.parser, never by regular
expression).

The fetched content is untrusted data. It is never executed, never passed to a shell, and it is only written by the
caller (ragnart/notebook.py capture, ragnart/url_fetch.py), atomically. This module writes nothing.

The HTTP client is built with httpx and takes an optional transport, so tests stub the network with
httpx.MockTransport and never reach a host.
"""

from __future__ import annotations

import io
import json
import re
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urlsplit

import httpx

from .endpoint_client import _package_version

DEFAULT_TIMEOUT_S = 20.0
DEFAULT_MAX_BYTES = 20 * 1024 * 1024
MAX_REDIRECTS = 5
ALLOWED_SCHEMES = ("http", "https")
PDF_MAGIC = b"%PDF"

# The file type of a fetched item, by the media type the server declares (parameters removed, lowercased). Every type
# that the .url parser takes (ragnart/ingest.py _URL_TARGET_TYPES) is here. A media type not listed is unsupported.
MEDIA_TYPE_FILE_TYPES: dict[str, str] = {
    "application/pdf": "pdf",
    "application/x-pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "image/png": "png",
    "image/jpeg": "jpg",
    "text/html": "html",
    "application/xhtml+xml": "html",
    "text/plain": "txt",
    "text/markdown": "md",
    "text/csv": "csv",
    "application/json": "json",
    "application/yaml": "yaml",
    "application/x-yaml": "yaml",
    "text/yaml": "yaml",
    "text/x-yaml": "yaml",
    "application/xml": "xml",
    "text/xml": "xml",
    "application/x-ipynb+json": "ipynb",
}

# The file type of a URL path's extension (lowercased, without the dot). It decides only when the server's media type
# is missing or generic (GENERIC_MEDIA_TYPES), and then only for a type in this table.
EXTENSION_FILE_TYPES: dict[str, str] = {
    "pdf": "pdf",
    "docx": "docx",
    "pptx": "pptx",
    "xlsx": "xlsx",
    "png": "png",
    "jpg": "jpg",
    "jpeg": "jpeg",
    "html": "html",
    "htm": "html",
    "txt": "txt",
    "md": "md",
    "csv": "csv",
    "json": "json",
    "yaml": "yaml",
    "yml": "yml",
    "xml": "xml",
    "ipynb": "ipynb",
}

# The media types that say nothing about the content, so the URL's extension decides.
GENERIC_MEDIA_TYPES = frozenset({"application/octet-stream", "binary/octet-stream"})
# The slug of a captured page's file name is capped here, before its .md or .pdf suffix.
SLUG_MAX = 80


class CaptureError(Exception):
    """
    A capture that was refused or could not be fetched or converted. The message says why, for the operator.

    transient is True for a failure that may pass on its own: a transport error or timeout, HTTP 429, or a 5xx answer.
    A DNS no-such-host is not transient: the name does not exist, and retrying will not make it exist.
    status is the HTTP status of a non-2xx answer, and None when no answer was received.
    ragnart/url_fetch.py turns it into FetchTransientError or a permanent error; every other caller ignores it.
    """

    def __init__(self, message: str, *, transient: bool = False, status: int | None = None) -> None:
        super().__init__(message)
        self.transient = transient
        self.status = status


def is_nxdomain(exc: BaseException) -> bool:
    """
    True when the exception chain (__cause__, then __context__) ends in a DNS no-such-host: a socket.gaierror whose
    errno is EAI_NONAME, or EAI_NODATA where the platform defines it. A temporary resolver failure (EAI_AGAIN) is not.
    """
    no_such_host = {socket.EAI_NONAME}
    nodata = getattr(socket, "EAI_NODATA", None)
    if nodata is not None:
        no_such_host.add(nodata)
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, socket.gaierror) and current.errno in no_such_host:
            return True
        current = current.__cause__ or current.__context__
    return False


def user_agent() -> str:
    """The User-Agent a capture sends: 'ragnart-capture/<package version>' (the RAGNART User-Agent rule)."""
    return f"ragnart-capture/{_package_version()}"


def _check_url(url: str) -> None:
    """Raise CaptureError unless `url` is an http or https URL with a host."""
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        shown = scheme or "no scheme"
        raise CaptureError(f"only http and https pages can be captured; {url} has {shown}")
    if not parts.hostname:
        raise CaptureError(f"{url} names no host")


def _check_request(request: httpx.Request) -> None:
    """The request hook: every request of a redirect chain passes here before it is sent."""
    _check_url(str(request.url))


def _content_type(response: httpx.Response) -> str:
    """The media type of a response, lowercased, without its parameters ('' when it has none)."""
    return response.headers.get("content-type", "").split(";", 1)[0].strip().lower()


class UnsupportedTypeError(CaptureError):
    """An item whose type nothing parses. The message names the media type and the URL; it is permanent."""


def file_type_for(media_type: str, path: str) -> str | None:
    """
    Return the file type of a fetched item, or None when nothing parses it.

    A listed media type (MEDIA_TYPE_FILE_TYPES; media_type has no parameters and is lowercased) decides the type. Only a
    missing or generic media type ('' or GENERIC_MEDIA_TYPES) falls back to the extension of path
    (EXTENSION_FILE_TYPES).
    """
    if media_type in MEDIA_TYPE_FILE_TYPES:
        return MEDIA_TYPE_FILE_TYPES[media_type]
    if media_type and media_type not in GENERIC_MEDIA_TYPES:
        return None
    return EXTENSION_FILE_TYPES.get(PurePosixPath(path).suffix.lstrip(".").lower())


def _read_body(response: httpx.Response, max_bytes: int) -> bytes:
    """Stream the body, and stop as soon as it passes max_bytes (CaptureError), without holding more than that."""
    declared = response.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > max_bytes:
        raise CaptureError(f"the page is {int(declared)} bytes, over the {max_bytes}-byte limit; nothing was captured")
    chunks: list[bytes] = []
    total = 0
    for chunk in response.iter_bytes():
        total += len(chunk)
        if total > max_bytes:
            raise CaptureError(f"the page is over the {max_bytes}-byte limit; nothing was captured")
        chunks.append(chunk)
    return b"".join(chunks)


class _HeadingParser(HTMLParser):
    """Reads the text of the first <title> and, failing that, of the first <h1> to <h6> (html.parser, no regex)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: str | None = None
        self.heading: str | None = None
        self._open: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        wanted = tag == "title" and self.title is None
        wanted = wanted or (tag in _HEADING_TAGS and self.heading is None)
        if self._open is None and wanted:
            self._open = tag
            self._text = []

    def handle_endtag(self, tag: str) -> None:
        if tag != self._open:
            return
        text = " ".join("".join(self._text).split())
        if tag == "title":
            self.title = text or None
        else:
            self.heading = text or None
        self._open = None

    def handle_data(self, data: str) -> None:
        if self._open is not None:
            self._text.append(data)


_HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")


def html_title(body: bytes) -> str | None:
    """The HTML title of `body`: its <title>, else its first heading; None when it has neither."""
    parser = _HeadingParser()
    parser.feed(body.decode("utf-8", errors="replace"))
    parser.close()
    return parser.title or parser.heading


def markdown_title(text: str) -> str | None:
    """The first ATX heading of a Markdown text ('# Title'), or None."""
    for line in text.splitlines():
        match = re.match(r"^#{1,6}[ \t]+(.*?)[ \t#]*$", line)
        if match:
            return match.group(1).strip() or None
    return None


_CONVERTER = None


def build_html_converter():
    """
    A new docling converter for HTML, pinned to the CPU accelerator. Shared by capture (convert_html, through a cache
    here) and ragnart/ingest.py (the .html files it parses, through its own thread-local cache). Pure: it builds a
    converter and caches nothing.
    """
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import ConvertPipelineOptions
    from docling.document_converter import DocumentConverter, HTMLFormatOption

    cpu_accelerator = AcceleratorOptions(device=AcceleratorDevice.CPU)
    html_options = ConvertPipelineOptions(accelerator_options=cpu_accelerator)
    return DocumentConverter(format_options={InputFormat.HTML: HTMLFormatOption(pipeline_options=html_options)})


def _html_converter():
    """The docling converter for HTML, built once per process by build_html_converter."""
    global _CONVERTER
    if _CONVERTER is None:
        _CONVERTER = build_html_converter()
    return _CONVERTER


def convert_html(body: bytes) -> str:
    """Convert HTML bytes to Markdown with docling, from an in-memory stream. CaptureError when it cannot convert."""
    from docling_core.types.io import DocumentStream

    try:
        result = _html_converter().convert(DocumentStream(name="page.html", stream=io.BytesIO(body)))
        return result.document.export_to_markdown()
    except Exception as exc:  # docling raises several types; the operator needs one message
        raise CaptureError(f"the page could not be converted to Markdown: {exc}") from exc


@contextmanager
def _stream(
    url: str, *, timeout_s: float, transport: httpx.BaseTransport | None,
) -> Iterator[tuple[httpx.Response, str]]:
    """
    Open a streamed GET of `url` with the capture client, and yield (response, final_url) for a 2xx answer.

    Every request of the redirect chain and the final URL must be http or https. A non-2xx answer is refused, and a
    transport error or timeout raised inside the block is refused: CaptureError, transient for a transport error,
    HTTP 429 and 5xx.
    """
    _check_url(url)
    client = httpx.Client(
        transport=transport,
        follow_redirects=True,
        max_redirects=MAX_REDIRECTS,
        timeout=timeout_s,
        headers={
            "User-Agent": user_agent(),
            # Asked for the encodings the stdlib decodes, so the result is identical whether or not a brotli package is
            # installed (an installed brotli would otherwise be advertised by httpx and break on some hosts).
            "Accept-Encoding": "gzip, deflate",
        },
        event_hooks={"request": [_check_request]},
    )
    try:
        with client, client.stream("GET", url) as response:
            final_url = str(response.url)
            _check_url(final_url)
            if not 200 <= response.status_code < 300:
                status = response.status_code
                transient = status == 429 or 500 <= status < 600
                raise CaptureError(
                    f"{url} answered HTTP {status}; nothing was captured", transient=transient, status=status,
                )
            yield response, final_url
    except CaptureError:
        raise
    except httpx.HTTPError as exc:
        # A transport error or a timeout (httpx.TransportError, httpx.TimeoutException) may pass on its own, except a
        # DNS no-such-host, which does not.
        transient = isinstance(exc, httpx.TransportError) and not is_nxdomain(exc)
        raise CaptureError(f"could not fetch {url}: {exc}", transient=transient) from exc


def _last_modified_iso(value: str | None) -> str | None:
    """
    The Last-Modified header as a UTC ISO-8601 string, or None when the header is absent or is not an HTTP date. A bad
    header never fails the fetch: the item is then simply unobserved for its target time.
    """
    if not value:
        return None
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if moment is None or moment.tzinfo is None:
        return None
    return moment.astimezone(timezone.utc).isoformat()


def fetch_item(
    url: str,
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    max_bytes: int = DEFAULT_MAX_BYTES,
    transport: httpx.BaseTransport | None = None,
) -> dict:
    """
    Fetch `url` as one item and return {"file_type": str, "media_type": str, "content": bytes, "title": str | None,
    "final_url": str, "modified_at": str | None, "version": str | None}. media_type is the server's media type without
    its parameters ('' when there is none). title is the HTML title of an html item, else None. modified_at is the
    Last-Modified header as a UTC ISO-8601 string and version the ETag header as sent, each None when absent. See the
    module docstring for the rules.

    The type is decided after the response headers and before the body is read. Raises:
        UnsupportedTypeError: no file type fits the media type or, when it is missing or generic, the URL's extension.
        CaptureError: the scheme or a redirect's scheme is not http or https, the host is missing, the answer is not
            2xx, the body is over max_bytes, the fetch failed, or a pdf does not start with %PDF.
    """
    with _stream(url, timeout_s=timeout_s, transport=transport) as (response, final_url):
        media_type = _content_type(response)
        file_type = file_type_for(media_type, urlsplit(final_url).path)
        if file_type is None:
            raise UnsupportedTypeError(f"unsupported item type: {media_type or 'none'} ({url})")
        content = _read_body(response, max_bytes)
        modified_at = _last_modified_iso(response.headers.get("last-modified"))
        version = response.headers.get("etag") or None
    if file_type == "pdf" and not content.startswith(PDF_MAGIC):
        raise CaptureError(f"{url} is not a PDF (its body does not start with %PDF); nothing was captured")
    return {
        "file_type": file_type,
        "media_type": media_type,
        "content": content,
        "title": html_title(content) if file_type == "html" else None,
        "final_url": final_url,
        "modified_at": modified_at,
        "version": version,
    }


def slug_of(text: str) -> str:
    """
    A file-name stem from `text`: lowercased, every run of characters outside [a-z0-9] made one hyphen, cut to SLUG_MAX
    characters. '' when nothing is left.
    """
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:SLUG_MAX].rstrip("-")


def slug_for_url(url: str) -> str:
    """The file-name stem of a captured URL: slug_of its host and path, or 'capture' when that is empty."""
    parts = urlsplit(url)
    return slug_of(f"{parts.hostname or ''}{parts.path}") or "capture"


def _yaml_value(value: str | None) -> str:
    """A YAML scalar for a front matter value: null for None, else a double-quoted string (JSON escapes are YAML)."""
    if value is None:
        return "null"
    return json.dumps(value, ensure_ascii=False)


def markdown_front_matter(title: str | None, url: str, fetched_at: str) -> str:
    """The front matter of a captured Markdown file: title, url and fetched_at, each YAML-escaped."""
    return (
        "---\n"
        f"title: {_yaml_value(title)}\n"
        f"url: {_yaml_value(url)}\n"
        f"fetched_at: {_yaml_value(fetched_at)}\n"
        "---\n\n"
    )
