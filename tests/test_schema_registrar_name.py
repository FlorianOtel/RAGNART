"""
Tests for the registrar-name and client-id rules in ragnart/schema.py (v0.4b, S3).

Pure functions only: no database, no filesystem. The registrar name is a namespace of its own: it is
refused when reserved or malformed, and the names every existing configuration uses stay valid.
"""

from __future__ import annotations

import pytest

from ragnart.schema import RESERVED_REGISTRAR_NAMES, validate_client_id, validate_registrar_name


# The names the deployments and the test fixtures already use. They must all stay valid.
EXISTING_NAMES = ["home", "aws", "testregistrar", "example", "other", "a", "7", "aws-2", "k11-home"]


@pytest.mark.parametrize("name", EXISTING_NAMES)
def test_existing_registrar_names_are_valid(name):
    validate_registrar_name(name)


@pytest.mark.parametrize("name", sorted(RESERVED_REGISTRAR_NAMES))
def test_reserved_registrar_names_are_refused(name):
    with pytest.raises(ValueError, match="is reserved"):
        validate_registrar_name(name)


def test_the_reserved_set_is_exactly_the_documented_words():
    assert RESERVED_REGISTRAR_NAMES == frozenset({"all", "any", "none", "default", "local"})


@pytest.mark.parametrize("name", ["Home", "AWS", "home_1", "has space", "a:b", "a/b", "-home", "", "ho.me", "hé"])
def test_malformed_registrar_names_are_refused(name):
    with pytest.raises(ValueError, match="invalid registrar name"):
        validate_registrar_name(name)


def test_a_trailing_newline_is_refused():
    with pytest.raises(ValueError, match="invalid registrar name"):
        validate_registrar_name("home\n")


@pytest.mark.parametrize("value", [None, 123, ["home"]])
def test_a_non_string_registrar_name_is_refused(value):
    with pytest.raises(ValueError, match="must be a string"):
        validate_registrar_name(value)


@pytest.mark.parametrize("client_id", ["aws-mba", "MBP", "mbp", "k11", "a", "7"])
def test_valid_client_ids(client_id):
    validate_client_id(client_id)


@pytest.mark.parametrize("client_id", ["a_b", "has space", "-x", "a:b", "", "x\n"])
def test_malformed_client_ids_are_refused(client_id):
    with pytest.raises(ValueError, match="invalid client id"):
        validate_client_id(client_id)


@pytest.mark.parametrize("client_id", ["all", "tag", "Global", "none"])
def test_client_ids_do_not_share_the_source_reserved_words(client_id):
    # A client id is its own namespace: the source reserved list does not apply to it.
    validate_client_id(client_id)
