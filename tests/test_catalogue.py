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
    admission_for_connector,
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


def test_a_submitted_connector_is_refused_as_a_catalogue_source_and_the_store_is_named():
    """The web connector is a submitted connector: its sources are endpoint sources in the store, so 'sources' refuses it."""
    with pytest.raises(CatalogueError, match="registered in the store as an endpoint source"):
        validate_catalogue({"web-source": _entry(connector="web")})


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


# ---------------------------------------------------------------------------
# Admission keys (design §2.4.2): optional, validated when present, defaults when absent
# ---------------------------------------------------------------------------

def test_an_entry_with_both_admission_keys_is_accepted():
    entry = {**_entry(connector=CONNECTOR_FILESYSTEM), "deny_real_paths": ["/denied-root"],
             "symlinks_outside_roots": "refuse"}
    validate_catalogue({"my-files": entry})
    assert admission_for_connector({"my-files": entry}, CONNECTOR_FILESYSTEM) == (["/denied-root"], "refuse")


def test_an_entry_without_admission_keys_gets_the_home_defaults():
    catalogue = {"my-files": _entry(connector=CONNECTOR_FILESYSTEM)}
    validate_catalogue(catalogue)
    assert admission_for_connector(catalogue, CONNECTOR_FILESYSTEM) == ([], "follow")


def test_the_admission_keys_are_never_required():
    validate_catalogue({"my-files": {"connector": "filesystem", "projects": False, "owner_binding": "x",
                                     "symlinks_outside_roots": "follow"}})


def test_deny_real_paths_must_be_a_list_of_non_empty_strings():
    for bad in ("denied-root", ["denied-root", ""], ["  "], ["ok", 7], None):
        catalogue = {"my-files": {**_entry(), "deny_real_paths": bad}}
        with pytest.raises(CatalogueError) as caught:
            validate_catalogue(catalogue)
        assert "source 'my-files'" in str(caught.value)
        assert "deny_real_paths must be a list of non-empty path strings" in str(caught.value)


def test_deny_real_paths_must_be_absolute_and_the_error_names_source_and_key():
    catalogue = {"my-files": {**_entry(), "deny_real_paths": ["relative/dir", "/abs/dir"]}}
    with pytest.raises(CatalogueError) as caught:
        validate_catalogue(catalogue)
    message = str(caught.value)
    assert "source 'my-files'" in message
    assert "deny_real_paths" in message
    assert "relative/dir" in message
    assert "/abs/dir" not in message.split("not the relative", 1)[1]

    validate_catalogue({"my-files": {**_entry(), "deny_real_paths": ["/abs/dir", "/Volumes/Other"]}})


def test_symlinks_outside_roots_must_be_follow_or_refuse():
    for bad in ("ignore", "", True, None):
        catalogue = {"my-files": {**_entry(), "symlinks_outside_roots": bad}}
        with pytest.raises(CatalogueError) as caught:
            validate_catalogue(catalogue)
        assert "source 'my-files'" in str(caught.value)
        assert "symlinks_outside_roots" in str(caught.value)
        assert "must be one of ['follow', 'refuse']" in str(caught.value)


def test_a_misspelt_admission_key_is_still_an_unknown_key():
    with pytest.raises(CatalogueError, match=r"unknown key\(s\) \['deny_paths'\]"):
        validate_catalogue({"my-files": {**_entry(), "deny_paths": ["denied-root"]}})


def test_a_missing_required_key_is_reported_even_with_admission_keys_present():
    entry = {"connector": "filesystem", "projects": False, "deny_real_paths": []}
    with pytest.raises(CatalogueError, match=r"missing key\(s\) \['owner_binding'\]"):
        validate_catalogue({"my-files": entry})


def test_admission_for_connector_refuses_zero_or_several_sources():
    with pytest.raises(CatalogueError, match="found 0"):
        admission_for_connector({"my-files": _entry()}, CONNECTOR_CLAUDE_CODE)
    doubled = {"a-chats": _entry(connector=CONNECTOR_CLAUDE_CODE), "b-chats": _entry(connector=CONNECTOR_CLAUDE_CODE)}
    with pytest.raises(CatalogueError, match="found 2"):
        admission_for_connector(doubled, CONNECTOR_CLAUDE_CODE)
