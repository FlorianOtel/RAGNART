"""
Tests for the source-id labels in ragnart/schema.py, and for the key-to-source rule of ragnart/catalogue.py.

Pure functions only: no database, no Qdrant, no filesystem. The key rule takes the catalogue as an argument,
so these tests pass the test catalogue from conftest.py (one source per connector type, under the SOURCE_ID_*
labels) rather than any configured source.
"""

from __future__ import annotations

import pytest

from conftest import TEST_CATALOGUE
from ragnart.catalogue import CatalogueError, source_id_for_key
from ragnart.schema import (
    FIELD_PIPELINE_VERSION,
    FIELD_SOURCE_ID,
    PIPELINE_VERSION_P1,
    SOURCE_ID_CLAUDE_LINUX_SHARED_NFS,
    SOURCE_ID_NAS,
    SOURCE_ID_OPENCODE_K11,
)


def test_field_names_and_constants_have_the_documented_values():
    assert FIELD_SOURCE_ID == "source_id"
    assert FIELD_PIPELINE_VERSION == "pipeline_version"
    assert SOURCE_ID_NAS == "nas"
    assert SOURCE_ID_CLAUDE_LINUX_SHARED_NFS == "claude-linux-shared-nfs"
    assert SOURCE_ID_OPENCODE_K11 == "opencode-k11"
    assert PIPELINE_VERSION_P1 == "p1"


def test_nas_path_maps_to_the_filesystem_source():
    key = "/mnt/nfs/Florian/Gin-AI/projects/RAGNART/docs/notes.md"

    assert source_id_for_key(key, TEST_CATALOGUE) == SOURCE_ID_NAS


def test_claude_session_key_maps_to_the_claude_code_source():
    key = "claude-session://0f3c2a1e-1111-2222-3333-444455556666"

    assert source_id_for_key(key, TEST_CATALOGUE) == SOURCE_ID_CLAUDE_LINUX_SHARED_NFS


def test_claude_subagent_key_maps_to_the_claude_code_source():
    # A subagent transcript is keyed under its parent session: the prefix alone decides.
    key = "claude-session://0f3c2a1e-1111-2222-3333-444455556666/agent-x"

    assert source_id_for_key(key, TEST_CATALOGUE) == SOURCE_ID_CLAUDE_LINUX_SHARED_NFS


def test_opencode_key_maps_to_the_opencode_source():
    key = "opencode://ses_abc123"

    assert source_id_for_key(key, TEST_CATALOGUE) == SOURCE_ID_OPENCODE_K11


def test_the_id_comes_from_the_catalogue_not_from_a_constant():
    # Renamed ids in a catalogue are the ids the keys map to: nothing here is hard-coded.
    renamed = {
        "my-files": {"connector": "filesystem", "projects": True, "owner_binding": "x"},
        "my-chats": {"connector": "claude_code", "projects": False, "owner_binding": "x"},
    }

    assert source_id_for_key("/some/path.md", renamed) == "my-files"
    assert source_id_for_key("claude-session://abc", renamed) == "my-chats"


def test_a_key_needing_an_absent_connector_is_refused():
    # A catalogue with no opencode source cannot place an opencode key: the rule refuses rather than guess.
    no_opencode = {sid: e for sid, e in TEST_CATALOGUE.items() if e["connector"] != "opencode"}

    with pytest.raises(CatalogueError, match="exactly one source with connector 'opencode', found 0"):
        source_id_for_key("opencode://ses_abc123", no_opencode)


def test_a_key_with_two_sources_of_one_connector_is_refused():
    # Two filesystem sources: a plain path names neither, so the rule refuses and names both.
    two_filesystem = dict(TEST_CATALOGUE)
    two_filesystem["second-files"] = {"connector": "filesystem", "projects": False, "owner_binding": "x"}

    with pytest.raises(CatalogueError, match="found 2"):
        source_id_for_key("/some/path.md", two_filesystem)
