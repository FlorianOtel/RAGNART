"""
Tests for the project-name validator and the v0.4a key and label constants in ragnart/schema.py.

Pure functions only: no database, no Qdrant, no filesystem.
"""

from __future__ import annotations

from ragnart.schema import (
    FIELD_LABEL,
    RAGNART_KEY_PREFIX,
    project_name_is_valid,
)


def test_v04a_constants_have_the_documented_values():
    assert FIELD_LABEL == "label"
    assert RAGNART_KEY_PREFIX == "ragnart://"


def test_plain_name_is_accepted():
    assert project_name_is_valid("ACME-Q2") is True


def test_name_with_spaces_and_mixed_case_is_accepted():
    # Only '/' and ':' are refused; case and spaces are kept as typed.
    assert project_name_is_valid("Acme Quarterly Notes") is True


def test_name_with_slash_is_refused():
    assert project_name_is_valid("acme/q2") is False


def test_name_with_colon_is_refused():
    assert project_name_is_valid("name:acme") is False
