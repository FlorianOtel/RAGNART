"""
Tests for .html in the ingestion pipeline (p3): docling converts an HTML file to Markdown through the same converter
builder capture uses (ragnart/capture.py build_html_converter), and the file stays text-like for admission.

Offline: the real docling HTML converter runs (the HTML pipeline loads no model weights), and no registry, Qdrant or
network is reached. The HTML file's image points at a host that is never fetched.
"""

from __future__ import annotations

import pytest

from ragnart import ingest

HTML_PAGE = """<!doctype html>
<html>
<head>
<title>Quarterly results</title>
<style>.marker { color: red; } /* STYLE_MARKER_7431 */</style>
<script>var secret = "SCRIPT_MARKER_9182";</script>
</head>
<body>
<h1>Quarterly results</h1>
<p>Revenue grew in the second quarter.</p>
<table>
<tr><th>Region</th><th>Revenue</th></tr>
<tr><td>North</td><td>42</td></tr>
</table>
<img src="https://example.invalid/x.png" alt="chart">
</body>
</html>
"""


class _ConverterThatRaises:
    """A stand-in converter: convert() fails the way docling does on a broken input."""

    def convert(self, source):
        raise ValueError("unsupported structure")


@pytest.fixture
def html_file(tmp_path):
    path = tmp_path / "page.html"
    path.write_text(HTML_PAGE, encoding="utf-8")
    return path


def test_html_becomes_markdown_with_heading_and_table_and_no_script_or_style(html_file):
    parsed = ingest._parse_document(str(html_file), "html")

    assert "Quarterly results" in parsed.text
    assert "Revenue grew in the second quarter." in parsed.text
    assert "Region" in parsed.text and "North" in parsed.text and "42" in parsed.text
    assert "SCRIPT_MARKER_9182" not in parsed.text
    assert "STYLE_MARKER_7431" not in parsed.text


def test_html_has_no_pictures_even_with_an_image_in_the_page(html_file):
    parsed = ingest._parse_document(str(html_file), "html")

    assert parsed.pictures == []


def test_parse_to_text_returns_the_same_markdown_as_parse_document(html_file):
    assert ingest._parse_to_text(str(html_file), "html") == ingest._parse_document(str(html_file), "html").text


def test_a_docling_failure_on_html_is_a_runtime_error_with_no_fallback(html_file, monkeypatch):
    monkeypatch.setattr(ingest, "_get_html_converter", lambda: _ConverterThatRaises())

    with pytest.raises(RuntimeError, match="docling failed: unsupported structure"):
        ingest._parse_document(str(html_file), "html")
    with pytest.raises(RuntimeError, match="docling failed"):
        ingest._parse_to_text(str(html_file), "html")


@pytest.mark.parametrize("suffix", ["md", "txt"])
def test_markdown_and_text_files_are_read_directly_and_never_converted(tmp_path, monkeypatch, suffix):
    body = "# Notes\n\nPlain text, kept verbatim.\n"
    path = tmp_path / f"notes.{suffix}"
    path.write_text(body, encoding="utf-8")

    def never_called():
        raise AssertionError("the HTML converter must not run for a .md or .txt file")

    monkeypatch.setattr(ingest, "_get_html_converter", never_called)

    assert ingest._parse_document(str(path), suffix).text == body
    assert ingest._parse_to_text(str(path), suffix) == body


def test_html_is_not_a_docling_type_and_stays_text_like_for_admission():
    assert ingest._DOCLING_TYPES == {"pdf", "docx", "pptx", "xlsx"}
    assert ingest.is_text_like_path("x.html") is True
