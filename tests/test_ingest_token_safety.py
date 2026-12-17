"""
Tests for the tokenizer guard and the data-URI drop in ragnart/ingest.py (LF-21).

tiktoken's BPE is quadratic in the length of one pre-token, and a run of letters with no whitespace is one pre-token:
a multi-megabyte run made the intake worker spin for minutes. _encode cuts such a run into pieces before encoding, and
_drop_data_uris replaces a base64 data URI with a placeholder before the text is chunked.

Offline: the real tiktoken encoding and the real docling HTML converter run; no registry, Qdrant or network is reached.
The time bounds are generous for CI (measured on macOS: encode of 2 MB about 0.4 s, chunking of 2 MB about 1.3 s).
"""

from __future__ import annotations

import base64
import random
import time

import pytest

from ragnart import ingest

TWO_MB = 2_000_000
# Generous for a loaded CI host; the measured times are well below these.
ENCODE_BOUND_S = 5.0
CHUNK_BOUND_S = 5.0

NORMAL_PARAGRAPH = (
    "The quarterly review covered revenue (up 12%), churn, and the 2027 plan: hiring 40 people in Q3.\n"
    "See https://example.com/report?id=7 and item #42 -- 'quoted' text; numbers 1234567890.\n"
) * 20


def _base64_text(size: int, seed: int) -> str:
    """A base64 string of about size characters, deterministic for a seed."""
    return base64.b64encode(random.Random(seed).randbytes(size)).decode()[:size]


def test_normal_paragraph_encodes_to_the_same_tokens_as_plain_encode():
    assert ingest._encode(NORMAL_PARAGRAPH) == ingest._enc.encode(NORMAL_PARAGRAPH)


def test_a_run_of_exactly_the_cap_is_not_cut():
    text = "word " + "a" * ingest._MAX_RUN_CHARS + " tail"

    assert ingest._encode(text) == ingest._enc.encode(text)


def test_a_long_run_round_trips_and_encodes_the_same_way_twice():
    text = NORMAL_PARAGRAPH + "x" * 5_000 + " " + NORMAL_PARAGRAPH + "!" * 3_000

    tokens = ingest._encode(text)

    assert ingest._enc.decode(tokens) == text
    assert ingest._encode(text) == tokens


def test_two_mb_base64_string_encodes_in_time():
    text = _base64_text(TWO_MB, seed=1)

    started = time.perf_counter()
    tokens = ingest._encode(text)
    elapsed = time.perf_counter() - started

    assert elapsed < ENCODE_BOUND_S
    assert ingest._enc.decode(tokens) == text


def test_two_mb_letter_run_chunks_in_time():
    text = "a" * TWO_MB

    started = time.perf_counter()
    pairs, strategy = ingest._select_chunks(text, "txt")
    elapsed = time.perf_counter() - started

    assert elapsed < CHUNK_BOUND_S
    assert strategy == "parent-child"
    assert pairs


def test_html_body_with_a_large_data_uri_image_chunks_in_time(tmp_path):
    payload = _base64_text(1_500_000, seed=3)
    html = (
        "<!doctype html><html><head><title>Status</title></head><body>"
        "<h1>Status</h1><p>The weekly status is green and the team is on plan.</p>"
        f'<img src="data:image/png;base64,{payload}" alt="chart">'
        "<p>Closing paragraph after the image.</p></body></html>"
    )
    path = tmp_path / "mail.html"
    path.write_text(html, encoding="utf-8")

    started = time.perf_counter()
    parsed = ingest._parse_document(str(path), "html")
    pairs, _strategy = ingest._select_chunks(parsed.text, "html")
    elapsed = time.perf_counter() - started

    assert elapsed < CHUNK_BOUND_S
    assert "Closing paragraph after the image." in parsed.text
    assert not any(payload[:64] in child for child, _parent in pairs)


def test_data_uri_becomes_a_placeholder_with_the_media_type_and_decoded_size():
    text = "before data:image/png;base64,QUJDREVGRw== after"

    assert ingest._drop_data_uris(text) == "before [data URI: image/png, 7 bytes] after"


def test_data_uri_without_a_media_type_is_text_plain_and_wrapped_payload_is_dropped():
    text = "a data:;base64,QUJD\nRA== b"

    assert ingest._drop_data_uris(text) == "a [data URI: text/plain, 4 bytes] b"


def test_text_without_a_data_uri_is_unchanged():
    assert ingest._drop_data_uris(NORMAL_PARAGRAPH) == NORMAL_PARAGRAPH


class _ConverterWithADataUri:
    """A stand-in converter whose Markdown keeps a data URI, as a page with a link to one could."""

    def __init__(self, markdown: str):
        self._markdown = markdown

    def convert(self, source):
        markdown = self._markdown

        class _Document:
            def export_to_markdown(self, blocked_meta_names=None):
                return markdown

        class _Result:
            document = _Document()

        return _Result()


def test_html_markdown_drops_a_data_uri_from_the_converted_text(tmp_path, monkeypatch):
    path = tmp_path / "page.html"
    path.write_text("<p>x</p>", encoding="utf-8")
    markdown = "Intro.\n\n[attachment](data:text/html;base64,PHA+aGk8L3A+)\n\nEnd."
    monkeypatch.setattr(ingest, "_get_html_converter", lambda: _ConverterWithADataUri(markdown))

    text = ingest._html_markdown(str(path))

    assert "PHA+aGk8L3A+" not in text
    assert "[data URI: text/html, 9 bytes]" in text
    assert text.startswith("Intro.") and text.endswith("End.")
