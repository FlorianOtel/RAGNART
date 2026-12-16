"""
The one file-type table (ragnart/schema.py FILE_TYPES, D96): the sets derived from it keep the values they had before the
table, and the helpers that ingestion, the API and the capture use give the same answers as the rules they replaced.
"""

from __future__ import annotations

import ragnart.capture as capture
from ragnart import ingest
from ragnart.schema import (
    CAPABILITY_TYPES,
    DOCLING_TYPES,
    FILE_TYPES,
    IMAGE_TYPES,
    PIPELINE_CHANGED_TYPES,
    URL_TARGET_TEXT_TYPES,
    URL_TARGET_TYPES,
    extension_fallback_map,
    flat_chunked_types,
    is_text_like_type,
    media_type_map,
)

# The sets as they were written before the table, kept here as the expected values.
PRE_TABLE_DOCLING = frozenset({"pdf", "docx", "pptx", "xlsx"})
PRE_TABLE_IMAGE = frozenset({"png", "jpg", "jpeg"})
PRE_TABLE_TEXT = frozenset({"txt", "md", "csv", "json", "yaml", "yml", "xml"})


def _pre_table_text_like(file_type: str) -> bool:
    """The text-like rule as it was before the table (ingest._is_text_like_type)."""
    return file_type not in PRE_TABLE_DOCLING and file_type not in PRE_TABLE_IMAGE and file_type not in {
        "ipynb",
        "jsonl",
        "url",
    }


def test_derived_sets_keep_their_values():
    assert DOCLING_TYPES == PRE_TABLE_DOCLING
    assert IMAGE_TYPES == PRE_TABLE_IMAGE
    assert URL_TARGET_TEXT_TYPES == PRE_TABLE_TEXT
    assert URL_TARGET_TYPES == PRE_TABLE_DOCLING | PRE_TABLE_IMAGE | PRE_TABLE_TEXT | {"html", "ipynb"}
    assert CAPABILITY_TYPES == PRE_TABLE_DOCLING | PRE_TABLE_IMAGE | {"html", "ipynb"}


def test_url_target_types_is_the_table_identity():
    """A fetched item may be a type whose parser is docling, image, text, html or ipynb: never url or jsonl."""
    assert URL_TARGET_TYPES == frozenset(
        t for t, spec in FILE_TYPES.items() if spec.parser in ("docling", "image", "text", "html", "ipynb")
    )
    assert "url" not in URL_TARGET_TYPES and "jsonl" not in URL_TARGET_TYPES
    assert ingest._URL_TARGET_TYPES is URL_TARGET_TYPES


def test_text_like_rule_matches_the_rule_it_replaced_for_every_type_and_for_an_unknown_one():
    for file_type in [*FILE_TYPES, "foo", "py", "sh", "log"]:
        assert is_text_like_type(file_type) == _pre_table_text_like(file_type), file_type
    assert is_text_like_type("html") is True
    assert is_text_like_type("url") is False
    assert is_text_like_type("jsonl") is False


def test_ingest_text_like_rule_is_the_table_rule():
    for file_type in [*FILE_TYPES, "foo"]:
        assert ingest._is_text_like_type(file_type) == is_text_like_type(file_type), file_type


def test_flat_chunked_types_are_the_four_always_flat_types():
    assert flat_chunked_types() == frozenset({"pptx", "yaml", "yml", "csv"})


def test_media_type_map_maps_pdf_and_every_declared_media_type():
    mapping = media_type_map()
    assert mapping["application/pdf"] == "pdf"
    assert mapping["application/x-ipynb+json"] == "ipynb"
    assert mapping["application/xhtml+xml"] == "html"
    assert set(mapping.values()) <= URL_TARGET_TYPES


def test_extension_fallback_map_is_identity_per_fetched_type_plus_htm():
    mapping = extension_fallback_map()
    assert mapping["htm"] == "html"
    for file_type in URL_TARGET_TYPES:
        assert mapping[file_type] == file_type
    assert "url" not in mapping and "jsonl" not in mapping


def test_capture_maps_are_derived_from_the_table():
    assert capture.MEDIA_TYPE_FILE_TYPES == media_type_map()
    assert capture.EXTENSION_FILE_TYPES == extension_fallback_map()


def test_pipeline_changed_types_are_untouched():
    assert PIPELINE_CHANGED_TYPES["p2"] == frozenset({"pdf", "docx", "pptx", "png", "jpg", "jpeg"})
    assert PIPELINE_CHANGED_TYPES["p3"] == frozenset({"html"})
