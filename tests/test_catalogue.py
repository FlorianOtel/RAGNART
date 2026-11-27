"""
Tests for ragnart/catalogue.py: the validator, the lookups, and the refusal of a bad catalogue at load time.

No database, Qdrant or network is used. The configuration file of the load-time test is written into tmp_path.
"""

from __future__ import annotations

import copy

import pytest
import yaml

from conftest import TEST_CATALOGUE, complete_test_config
from ragnart.catalogue import (
    CONNECTOR_CLAUDE_CODE,
    CONNECTOR_FILESYSTEM,
    CONNECTOR_OPENCODE,
    CatalogueError,
    connector_of,
    has_projects,
    ids_for_connector,
    project_capable_ids,
    single_source_id,
    source_ids,
    validate_catalogue,
)
from ragnart.config import ConfigError, load_config


def _entry(connector="filesystem", projects=False, owner_binding="some owner text") -> dict:
    """One catalogue entry with the three keys, for building bad catalogues from."""
    return {"connector": connector, "projects": projects, "owner_binding": owner_binding}


# ---------------------------------------------------------------------------
# The validator
# ---------------------------------------------------------------------------

def test_the_test_catalogue_is_valid():
    validate_catalogue(TEST_CATALOGUE)


def test_a_catalogue_must_be_a_non_empty_mapping():
    for bad in ({}, [], "nas", None):
        with pytest.raises(CatalogueError, match="non-empty mapping"):
            validate_catalogue(bad)


def test_every_bad_entry_is_named_in_one_error():
    bad = {
        "bad id": _entry(),                                  # a space is not allowed in an id
        "my-nfs": _entry(connector="nfs"),                   # connector not one of the three types
        "my-chats": _entry(connector="claude_code", projects=True),  # projects needs filesystem
        "my-files": {"connector": "filesystem", "projects": "yes", "owner_binding": "x"},  # not a bool
        "my-opencode": {"connector": "opencode", "projects": False},  # owner_binding missing
        "my-extra": {**_entry(), "root": "/x"},              # unknown key
        "my-blank": _entry(owner_binding="   "),             # blank owner_binding
    }

    with pytest.raises(CatalogueError) as caught:
        validate_catalogue(bad)

    message = str(caught.value)
    assert "'bad id'" in message
    assert "connector 'nfs'" in message
    assert "projects: true needs connector 'filesystem'" in message
    assert "projects must be true or false" in message
    assert "missing key(s) ['owner_binding']" in message
    assert "unknown key(s) ['root']" in message
    assert "owner_binding must be a non-empty text" in message


def test_a_reserved_word_is_refused_as_an_id():
    with pytest.raises(CatalogueError, match="reserved"):
        validate_catalogue({"global": _entry()})


def test_ids_differing_only_in_case_are_one_duplicate():
    with pytest.raises(CatalogueError, match="duplicates another source id"):
        validate_catalogue({"MBP": _entry(), "mbp": _entry(connector="filesystem")})


def test_an_entry_must_be_a_mapping():
    with pytest.raises(CatalogueError, match="the entry must be a mapping"):
        validate_catalogue({"my-files": "filesystem"})


def test_a_numeric_id_is_refused():
    with pytest.raises(CatalogueError, match="must be a string"):
        validate_catalogue({7: _entry()})


def test_projects_true_is_accepted_for_the_filesystem_connector_only():
    validate_catalogue({"my-files": _entry(connector=CONNECTOR_FILESYSTEM, projects=True)})
    with pytest.raises(CatalogueError, match="projects: true needs connector 'filesystem'"):
        validate_catalogue({"my-opencode": _entry(connector=CONNECTOR_OPENCODE, projects=True)})


# ---------------------------------------------------------------------------
# Load time: a bad catalogue refuses the start
# ---------------------------------------------------------------------------

def test_load_config_refuses_a_bad_catalogue_and_names_it(tmp_path):
    config = complete_test_config(tmp_path)
    config["sources"] = {"my-chats": _entry(connector="claude_code", projects=True)}
    path = tmp_path / "ragnart.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")

    with pytest.raises(ConfigError, match="projects: true needs connector 'filesystem'"):
        load_config(str(path))


def test_load_config_accepts_the_valid_test_catalogue(tmp_path):
    config = complete_test_config(tmp_path)
    path = tmp_path / "ragnart.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")

    assert load_config(str(path))["sources"] == TEST_CATALOGUE


# ---------------------------------------------------------------------------
# Lookups
# ---------------------------------------------------------------------------

def test_source_ids_lists_the_ids_in_file_order():
    assert source_ids(TEST_CATALOGUE) == list(TEST_CATALOGUE)


def test_connector_of_and_has_projects_compare_ids_case_insensitively():
    catalogue = {"My-Files": _entry(connector=CONNECTOR_FILESYSTEM, projects=True)}

    assert connector_of(catalogue, "my-files") == CONNECTOR_FILESYSTEM
    assert has_projects(catalogue, "MY-FILES") is True
    assert connector_of(catalogue, "unknown") is None
    assert has_projects(catalogue, "unknown") is False


def test_project_capable_ids_lists_only_the_sources_that_hold_projects():
    assert project_capable_ids(TEST_CATALOGUE) == [
        sid for sid, entry in TEST_CATALOGUE.items() if entry["projects"]
    ]


def test_ids_for_connector_and_single_source_id():
    assert ids_for_connector(TEST_CATALOGUE, CONNECTOR_CLAUDE_CODE) == [
        sid for sid, entry in TEST_CATALOGUE.items() if entry["connector"] == CONNECTOR_CLAUDE_CODE
    ]
    assert single_source_id(TEST_CATALOGUE, CONNECTOR_FILESYSTEM) == "nas"


def test_single_source_id_refuses_zero_or_several_sources():
    with pytest.raises(CatalogueError, match="found 0"):
        single_source_id({"my-files": _entry()}, CONNECTOR_OPENCODE)

    doubled = copy.deepcopy(TEST_CATALOGUE)
    doubled["other-files"] = _entry(connector=CONNECTOR_FILESYSTEM)
    with pytest.raises(CatalogueError, match="found 2"):
        single_source_id(doubled, CONNECTOR_FILESYSTEM)
