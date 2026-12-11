"""
Tests for capture (NB-B7, design §7.3): ragnart/capture.py fetches and converts, and notebook.capture puts the result in
inbox/ with its sidecar. No network is used: every fetch goes through an httpx.MockTransport. The HTML conversion is
replaced by a fake in most tests; one test runs real docling on a tiny HTML string (skipped when docling is
missing).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx
import pytest

from notebook_fakes import make_notebook
from ragnart import capture, inbox, notebook
from ragnart.notebook import NotebookError, page_origin, provenance_path, read_index

URL = "https://example.test/reports/q2"
FETCHED = "2026-12-01T10:00:00+00:00"
HTML = b"<html><head><title>Quarterly report</title></head><body><h1>Q2</h1><p>Sales rose.</p></body></html>"
# The real converter, kept before any test replaces it, for the one test that runs docling.
REAL_CONVERT_HTML = capture.convert_html


@pytest.fixture
def nb(tmp_path, monkeypatch):
    notebook_obj = make_notebook(tmp_path, monkeypatch)
    monkeypatch.setattr(capture, "convert_html", lambda body: "# Q2\n\nSales rose.\n")
    monkeypatch.setattr(notebook, "convert_html", lambda body: "# Q2\n\nSales rose.\n")
    return notebook_obj


def _inbox_names(root) -> list[str]:
    folder = root / "inbox"
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def _transport(status: int = 200, content_type: str = "text/html", body: bytes = HTML, **headers):
    """A transport answering every request with `body`, the given status and Content-Type."""
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers={"content-type": content_type, **headers}, content=body)
    return httpx.MockTransport(handler)


def _clock(monkeypatch, *stamps: str) -> None:
    """Make the notebook's clock return these ISO times in order (the last one repeats)."""
    queue = list(stamps)

    def now() -> str:
        return queue.pop(0) if len(queue) > 1 else queue[0]

    monkeypatch.setattr(notebook, "_utc_now", now)


def _sidecar(root, name: str) -> dict:
    return json.loads(inbox.inbox_sidecar_path(root, name).read_text(encoding="utf-8"))


def test_html_becomes_markdown_with_front_matter_and_sidecar(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    before = read_index(nb.root)
    result = notebook.capture(nb.root, URL, nb.config, transport=_transport())
    assert result["name"] == "example-test-reports-q2.md"
    assert result["path"] == "inbox/example-test-reports-q2.md"
    assert result["kind"] == "markdown"
    assert result["title"] == "Quarterly report"
    assert result["already_resource"] is None
    text = (nb.root / "inbox" / result["name"]).read_text(encoding="utf-8")
    assert text.startswith("---\ntitle: \"Quarterly report\"\nurl: \"https://example.test/reports/q2\"\n")
    assert f'fetched_at: "{FETCHED}"\n---\n\n# Q2\n' in text
    sidecar = _sidecar(nb.root, result["name"])
    assert sidecar == {
        "format": 1,
        "path": "inbox/example-test-reports-q2.md",
        "origin": page_origin(URL, FETCHED),
        "title": "Quarterly report",
        "captured_at": FETCHED,
    }
    # No label is reserved, no index item is made, and no provenance is written.
    assert read_index(nb.root) == before
    assert not provenance_path(nb.root, "Resource-1").exists()


def test_title_falls_back_to_first_heading(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    body = b"<html><body><h2>Only a heading</h2><p>text</p></body></html>"
    result = notebook.capture(nb.root, URL, nb.config, transport=_transport(body=body))
    assert result["title"] == "Only a heading"


def test_html_title_is_decoded_and_falls_back_to_heading_or_none():
    assert capture.html_title(b"<title>Plain &amp; simple  </title><h1>Other</h1>") == "Plain & simple"
    assert capture.html_title(b"<h3>Only</h3><h1>Later</h1>") == "Only"
    assert capture.html_title(b"<p>no title here</p>") is None


def test_real_docling_converts_a_tiny_html_page(nb, monkeypatch):
    pytest.importorskip("docling")
    monkeypatch.setattr(capture, "convert_html", REAL_CONVERT_HTML)
    monkeypatch.setattr(notebook, "convert_html", REAL_CONVERT_HTML)
    _clock(monkeypatch, FETCHED)
    result = notebook.capture(nb.root, URL, nb.config, transport=_transport())
    text = (nb.root / "inbox" / result["name"]).read_text(encoding="utf-8")
    assert "Sales rose" in text
    assert result["title"] == "Quarterly report"


def test_pdf_is_stored_as_fetched(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    pdf = b"%PDF-1.7\n%binary\x00\x01 bytes"
    result = notebook.capture(
        nb.root, "https://example.test/files/spec", nb.config,
        transport=_transport(content_type="application/pdf", body=pdf),
    )
    assert result["kind"] == "pdf"
    assert result["name"] == "example-test-files-spec.pdf"
    assert (nb.root / "inbox" / result["name"]).read_bytes() == pdf


def test_pdf_url_with_other_type_needs_pdf_magic(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    url = "https://example.test/files/a.pdf"
    ok = notebook.capture(
        nb.root, url, nb.config, transport=_transport(content_type="application/octet-stream", body=b"%PDF-1.4 x"),
    )
    assert ok["kind"] == "pdf"
    with pytest.raises(NotebookError, match="not a PDF"):
        notebook.capture(
            nb.root, url, nb.config, transport=_transport(content_type="application/octet-stream", body=b"<html>"),
        )


def test_text_plain_is_stored_as_markdown_with_front_matter(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    result = notebook.capture(
        nb.root, "https://example.test/notes.txt", nb.config,
        transport=_transport(content_type="text/plain; charset=utf-8", body=b"plain words\n"),
    )
    assert result["kind"] == "markdown"
    assert result["name"] == "example-test-notes-txt.md"
    text = (nb.root / "inbox" / result["name"]).read_text(encoding="utf-8")
    assert text.endswith("---\n\nplain words\n")


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.test/a", "javascript:alert(1)", "example.test/a"])
def test_disallowed_scheme_is_refused_before_any_request(nb, url):
    def handler(request):
        raise AssertionError(f"no request may be sent, got {request.url}")

    with pytest.raises(NotebookError, match="only http and https"):
        notebook.capture(nb.root, url, nb.config, transport=httpx.MockTransport(handler))
    assert _inbox_names(nb.root) == []


def test_redirect_to_a_non_http_scheme_is_refused(nb):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.scheme == "https":
            return httpx.Response(302, headers={"location": "file:///etc/passwd"})
        raise AssertionError("the redirect target must not be fetched")

    with pytest.raises(NotebookError, match="only http and https"):
        notebook.capture(nb.root, URL, nb.config, transport=httpx.MockTransport(handler))
    assert _inbox_names(nb.root) == []


def test_redirect_chain_is_capped(nb):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://example.test/next"})

    with pytest.raises(NotebookError, match="could not fetch"):
        notebook.capture(nb.root, URL, nb.config, transport=httpx.MockTransport(handler))


def test_final_url_is_recorded_when_a_redirect_moved_the_page(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/reports/q2":
            return httpx.Response(301, headers={"location": "https://example.test/reports/q2-final"})
        return httpx.Response(200, headers={"content-type": "text/html"}, content=HTML)

    result = notebook.capture(nb.root, URL, nb.config, transport=httpx.MockTransport(handler))
    sidecar = _sidecar(nb.root, result["name"])
    assert sidecar["final_url"] == "https://example.test/reports/q2-final"
    assert sidecar["origin"] == page_origin(URL, FETCHED)


def test_oversized_stream_is_refused_before_all_of_it_is_read(nb):
    chunks_read = []

    def body():
        for _ in range(1000):
            chunks_read.append(1)
            yield b"x" * (1024 * 1024)

    def handler(request):
        return httpx.Response(200, headers={"content-type": "text/plain"}, content=body())

    with pytest.raises(capture.CaptureError, match="over the 3145728-byte limit"):
        capture.fetch_item(URL, max_bytes=3 * 1024 * 1024, transport=httpx.MockTransport(handler))
    assert len(chunks_read) <= 4


def test_declared_length_over_the_cap_is_refused_without_reading(nb):
    def handler(request):
        return httpx.Response(
            200, headers={"content-type": "text/plain", "content-length": "99999999"}, content=b"small",
        )

    with pytest.raises(capture.CaptureError, match="over the 1000-byte limit"):
        capture.fetch_item(URL, max_bytes=1000, transport=httpx.MockTransport(handler))


def test_non_2xx_is_refused_naming_the_status(nb):
    with pytest.raises(NotebookError, match="HTTP 404"):
        notebook.capture(nb.root, URL, nb.config, transport=_transport(status=404, body=b"gone"))
    assert not inbox.inbox_sidecar_path(nb.root, "example-test-reports-q2.md").exists()


def test_unknown_type_is_refused_naming_the_type_before_the_body_is_read(nb):
    read = []

    def body():
        read.append(1)
        yield b"PK\x03\x04"

    def handler(request):
        return httpx.Response(200, headers={"content-type": "application/zip"}, content=body())

    with pytest.raises(NotebookError, match="unsupported item type: application/zip"):
        notebook.capture(nb.root, "https://example.test/pack", nb.config, transport=httpx.MockTransport(handler))
    assert read == []


def test_a_parseable_image_is_kept_as_fetched_under_its_suffix(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    data = b"\x89PNG\r\n\x1a\n raw picture"
    result = notebook.capture(
        nb.root, "https://example.test/pictures/chart", nb.config,
        transport=_transport(content_type="image/png", body=data),
    )
    assert result["kind"] == "png"
    assert result["name"] == "example-test-pictures-chart.png"
    assert (nb.root / "inbox" / result["name"]).read_bytes() == data
    assert result["title"] is None


@pytest.mark.parametrize(("content_type", "kind"), [
    ("text/csv", "csv"),
    ("application/json", "json"),
    ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
])
def test_other_parseable_types_are_kept_as_fetched(nb, monkeypatch, content_type, kind):
    _clock(monkeypatch, FETCHED)
    data = b"raw bytes of a " + kind.encode()
    result = notebook.capture(
        nb.root, "https://example.test/files/item", nb.config,
        transport=_transport(content_type=content_type, body=data),
    )
    assert result["kind"] == kind
    assert result["name"] == f"example-test-files-item.{kind}"
    assert (nb.root / "inbox" / result["name"]).read_bytes() == data
    assert _sidecar(nb.root, result["name"])["title"] is None


def test_a_generic_type_takes_the_extension_of_the_url_in_the_notebook(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    result = notebook.capture(
        nb.root, "https://example.test/files/deck.pptx", nb.config,
        transport=_transport(content_type="application/octet-stream", body=b"PK raw deck"),
    )
    assert result["kind"] == "pptx"
    assert result["name"].endswith(".pptx")


def test_html_is_still_converted_to_markdown_not_kept_as_html(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    result = notebook.capture(nb.root, URL, nb.config, transport=_transport(content_type="application/xhtml+xml"))
    assert result["kind"] == "markdown"
    assert result["name"] == "example-test-reports-q2.md"


def test_repeat_capture_replaces_the_file_and_restarts_captured_at(nb, monkeypatch):
    _clock(monkeypatch, FETCHED, "2026-12-05T08:00:00+00:00")
    first = notebook.capture(nb.root, URL, nb.config, transport=_transport())
    second = notebook.capture(
        nb.root, URL, nb.config, transport=_transport(body=b"<html><title>New</title><p>v2</p></html>"),
    )
    assert first["name"] == second["name"]
    assert second["replaced"] is True
    assert sorted(p.name for p in (nb.root / "inbox").iterdir()) == [second["name"]]
    assert _sidecar(nb.root, second["name"])["captured_at"] == "2026-12-05T08:00:00+00:00"
    assert "Sales rose" in (nb.root / "inbox" / second["name"]).read_text(encoding="utf-8")


def test_name_clash_with_another_url_gets_a_suffix(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    first = notebook.capture(nb.root, "https://example.test/a/b", nb.config, transport=_transport())
    second = notebook.capture(nb.root, "https://example.test/a-b", nb.config, transport=_transport())
    assert first["name"] == "example-test-a-b.md"
    assert second["name"] == "example-test-a-b-2.md"
    third = notebook.capture(nb.root, "https://example.test/a_b", nb.config, transport=_transport())
    assert third["name"] == "example-test-a-b-3.md"


def test_capture_of_a_url_already_a_resource_still_lands_in_the_inbox(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    nb.add_resource("q2.md", "# Q2\n", page_url=URL)
    result = notebook.capture(nb.root, URL, nb.config, transport=_transport())
    assert result["already_resource"] == "Resource-1"
    assert (nb.root / "inbox" / result["name"]).is_file()
    assert read_index(nb.root)["items"][0]["label"] == "Resource-1"


def test_capture_matches_a_resource_whose_http_host_differs_only_in_case(nb, monkeypatch):
    _clock(monkeypatch, FETCHED)
    nb.add_resource("q2.md", "# Q2\n", page_url="HTTPS://EXAMPLE.test/reports/q2")
    result = notebook.capture(nb.root, URL, nb.config, transport=_transport())
    assert result["already_resource"] == "Resource-1"
    assert (nb.root / "inbox" / result["name"]).is_file()


def test_capture_outside_a_notebook_is_refused(tmp_path):
    with pytest.raises(NotebookError, match="no readable .ragnart/project.toml"):
        notebook.capture(tmp_path, URL, {}, transport=_transport())


def test_refused_url_never_reaches_conversion(monkeypatch):
    monkeypatch.setattr(capture, "convert_html", lambda body: pytest.fail("no conversion for a refused URL"))
    with pytest.raises(capture.CaptureError):
        capture.fetch_item("file:///etc/hosts", transport=_transport())


def test_slug_is_lowercase_and_capped():
    slug = capture.slug_for_url("https://Example.TEST/" + "A" * 200 + "/x")
    assert slug.startswith("example-test-a")
    assert len(slug) <= capture.SLUG_MAX
    assert slug == slug.lower()
    assert capture.slug_for_url("https://example.test/") == "example-test"


def test_front_matter_escapes_values():
    text = capture.markdown_front_matter('He said "hi": ok\n', "https://example.test/?a=1&b=2", FETCHED)
    assert text.splitlines()[1] == 'title: "He said \\"hi\\": ok\\n"'
    assert capture.markdown_front_matter(None, URL, FETCHED).startswith("---\ntitle: null\n")


def test_captured_at_is_a_utc_time_by_default(nb):
    result = notebook.capture(nb.root, URL, nb.config, transport=_transport())
    stamp = _sidecar(nb.root, result["name"])["captured_at"]
    assert datetime.fromisoformat(stamp).astimezone(timezone.utc).tzinfo is not None
