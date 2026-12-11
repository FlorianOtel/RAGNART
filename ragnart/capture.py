"""
Fetch a web page or document for a notebook's inbox (design §7.3, NB-B7): `ragnart capture <url>` and the Claude Code
capture hook, which runs it when WebFetch reads a page.

fetch_and_convert fetches one URL and returns its content as a Markdown or PDF file, ready for the inbox:
  - http and https only. Every request of a redirect chain is checked, and so is the final URL; the chain is capped.
  - the body is streamed and the fetch is abandoned as soon as it passes max_bytes, so an oversized page is never
    held in memory whole. A Content-Length above the cap is refused before any byte is read.
  - a non-2xx answer is refused, naming the status.
  - application/pdf (or a .pdf URL whose body starts with %PDF) is kept as the bytes fetched.
  - text/html and application/xhtml+xml are converted to Markdown by docling (convert_html). The docling converter is
    built by build_html_converter, which ragnart/ingest.py shares for the .html files it parses; it is pinned to the
    CPU, so the output is the same on the Linux and macOS registries. The HTML goes to docling as an in-memory
    stream; nothing is written to disk.
  - text/plain and text/markdown are kept as the text fetched (kind "markdown").
  - any other type is refused by name, before its body is read.
The title is the HTML <title>, else the first heading (parsed with html.parser, never by regular expression).

The fetched content is untrusted data. It is never executed, never passed to a shell, and it is only written by the
caller (ragnart/notebook.py capture), atomically. This module writes nothing.

The HTTP client is built with httpx and takes an optional transport, so tests stub the network with
httpx.MockTransport and never reach a host.
"""

from __future__ import annotations

import io
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

import httpx

from .endpoint_client import _package_version

DEFAULT_TIMEOUT_S = 20.0
DEFAULT_MAX_BYTES = 20 * 1024 * 1024
MAX_REDIRECTS = 5
ALLOWED_SCHEMES = ("http", "https")
PDF_TYPE = "application/pdf"
HTML_TYPES = ("text/html", "application/xhtml+xml")
TEXT_TYPES = ("text/plain", "text/markdown")
PDF_MAGIC = b"%PDF"
# The slug of a captured page's file name is capped here, before its .md or .pdf suffix.
SLUG_MAX = 80


class CaptureError(Exception):
    """
    A capture that was refused or could not be fetched or converted. The message says why, for the operator.

    transient is True for a failure that may pass on its own: a transport error or timeout, HTTP 429, or a 5xx answer.
    ragnart/url_fetch.py turns it into FetchTransientError; every other caller ignores it.
    """

    def __init__(self, message: str, *, transient: bool = False) -> None:
        super().__init__(message)
        self.transient = transient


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


def _kind_for(ctype: str, path: str) -> str | None:
    """
    The kind a response of this media type is captured as, decided before its body is read: "pdf", "html", "text",
    or None (refused). A .pdf URL is accepted on the strength of its body (checked after the read).
    """
    if ctype == PDF_TYPE:
        return "pdf"
    if ctype in HTML_TYPES:
        return "html"
    if ctype in TEXT_TYPES:
        return "text"
    if path.lower().endswith(".pdf"):
        return "pdf-by-url"
    return None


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


def fetch_and_convert(
    url: str,
    *,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    max_bytes: int = DEFAULT_MAX_BYTES,
    transport: httpx.BaseTransport | None = None,
) -> dict:
    """
    Fetch `url` and return what to store: {"kind": "markdown" | "pdf", "content": bytes, "title": str | None,
    "final_url": str}. See the module docstring for the rules.

    Raises:
        CaptureError: the scheme or a redirect's scheme is not http or https, the host is missing, the answer is not
            2xx, the type is not supported, the body is over max_bytes, the fetch failed, or the HTML could not be
            converted.
    """
    _check_url(url)
    client = httpx.Client(
        transport=transport,
        follow_redirects=True,
        max_redirects=MAX_REDIRECTS,
        timeout=timeout_s,
        headers={"User-Agent": user_agent()},
        event_hooks={"request": [_check_request]},
    )
    try:
        with client, client.stream("GET", url) as response:
            final_url = str(response.url)
            _check_url(final_url)
            if not 200 <= response.status_code < 300:
                status = response.status_code
                transient = status == 429 or 500 <= status < 600
                raise CaptureError(f"{url} answered HTTP {status}; nothing was captured", transient=transient)
            ctype = _content_type(response)
            kind = _kind_for(ctype, urlsplit(final_url).path)
            if kind is None:
                shown = ctype or "no Content-Type"
                raise CaptureError(f"a page of type {shown} cannot be captured; nothing was captured")
            body = _read_body(response, max_bytes)
    except CaptureError:
        raise
    except httpx.HTTPError as exc:
        # A transport error or a timeout (httpx.TransportError, httpx.TimeoutException) may pass on its own.
        transient = isinstance(exc, httpx.TransportError)
        raise CaptureError(f"could not fetch {url}: {exc}", transient=transient) from exc

    if kind == "pdf-by-url":
        if not body.startswith(PDF_MAGIC):
            raise CaptureError(f"{url} is not a PDF (its body does not start with %PDF); nothing was captured")
        return {"kind": "pdf", "content": body, "title": None, "final_url": final_url}
    if kind == "pdf":
        return {"kind": "pdf", "content": body, "title": None, "final_url": final_url}
    if kind == "html":
        markdown = convert_html(body)
        return {
            "kind": "markdown",
            "content": markdown.encode("utf-8"),
            "title": html_title(body),
            "final_url": final_url,
        }
    text = body.decode("utf-8", errors="replace")
    return {
        "kind": "markdown",
        "content": body,
        "title": markdown_title(text),
        "final_url": final_url,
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
