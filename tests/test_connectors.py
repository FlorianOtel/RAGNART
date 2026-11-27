"""
Tests for ragnart/connectors.py: ids, the capability table, function identity,
and the one-directional import rule.

No database, Qdrant or OpenCode is contacted. The import-rule test runs in a
subprocess so that modules already imported by other tests cannot hide a cycle.
"""

from __future__ import annotations

import dataclasses
import subprocess
import sys
from pathlib import Path

import pytest

import ragnart.ingest
import ragnart.scanner
from ragnart.catalogue import CONNECTOR_FILESYSTEM
from ragnart.connectors import (
    BY_CONNECTOR_TYPE,
    CAPABILITY_RAGNART_PROJECTS,
    CLAUDE_CODE,
    FILESYSTEM,
    OPENCODE,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_each_connector_carries_its_connector_type():
    # A connector is a type. It carries no source id: the sources are named in the catalogue.
    assert FILESYSTEM.connector_type == "filesystem"
    assert CLAUDE_CODE.connector_type == "claude_code"
    assert OPENCODE.connector_type == "opencode"


def test_by_connector_type_maps_each_type_to_its_connector():
    assert BY_CONNECTOR_TYPE == {
        "filesystem": FILESYSTEM,
        "claude_code": CLAUDE_CODE,
        "opencode": OPENCODE,
    }


def test_capability_table_only_the_filesystem_connector_holds_projects():
    assert FILESYSTEM.capabilities == frozenset({"exclusion", "ragnart_projects", "location"})
    assert CLAUDE_CODE.capabilities == frozenset()
    assert OPENCODE.capabilities == frozenset()


def test_ragnart_projects_capability_constant_matches_its_name():
    assert CAPABILITY_RAGNART_PROJECTS == "ragnart_projects"
    assert CAPABILITY_RAGNART_PROJECTS in FILESYSTEM.capabilities


def test_connector_enumerate_and_fetch_are_the_existing_functions_by_reference():
    # The connectors wrap existing code; they do not copy it.
    assert FILESYSTEM.enumerate is ragnart.scanner.scan_nfs_roots
    assert CLAUDE_CODE.enumerate is ragnart.scanner.scan_claude_chats
    assert OPENCODE.enumerate is ragnart.scanner.scan_opencode_sessions

    assert FILESYSTEM.fetch is ragnart.ingest._parse_to_text
    assert CLAUDE_CODE.fetch is ragnart.ingest._parse_claude_chat
    assert OPENCODE.fetch is ragnart.chat_render._parse_opencode_session


def test_every_contract_element_is_present_and_non_empty():
    # The seven elements of design §4.7 are all set for every connector.
    for connector in (FILESYSTEM, CLAUDE_CODE, OPENCODE):
        assert connector.key_format
        assert connector.locator_format
        assert connector.display_format
        assert connector.completeness_signal
        assert connector.duplicate_rule
        assert callable(connector.enumerate)
        assert callable(connector.fetch)


def test_connector_is_frozen():
    # A connector is a fixed description; nothing may reassign its fields at run time.
    with pytest.raises(dataclasses.FrozenInstanceError):
        FILESYSTEM.connector_type = "other"


def test_importing_scanner_or_ingest_does_not_import_connectors():
    # The one-directional rule: only connectors.py imports scanner and ingest.
    # A fresh interpreter, so that modules imported by other tests cannot hide a cycle.
    code = (
        "import sys\n"
        "import ragnart.scanner\n"
        "import ragnart.ingest\n"
        "assert 'ragnart.connectors' not in sys.modules, 'scanner/ingest imported connectors'\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr


def test_only_the_filesystem_connector_has_the_projects_capability():
    # The catalogue validator accepts `projects: true` only for the filesystem connector (ragnart/catalogue.py).
    # The connector table's capability must agree with that rule, or the two would drift apart.
    holders = {
        connector.connector_type
        for connector in BY_CONNECTOR_TYPE.values()
        if CAPABILITY_RAGNART_PROJECTS in connector.capabilities
    }
    assert holders == {CONNECTOR_FILESYSTEM}


def test_importing_the_search_service_loads_neither_ingest_nor_docling():
    # The search service must not load the ingestion code (docling, the parsers).
    # A fresh interpreter, so that modules imported by other tests cannot hide a leak.
    code = (
        "import sys\n"
        "import ragnart.service\n"
        "assert 'ragnart.ingest' not in sys.modules, 'service imported ragnart.ingest'\n"
        "assert 'ragnart.connectors' not in sys.modules, 'service imported ragnart.connectors'\n"
        "assert 'docling' not in sys.modules, 'service loaded docling'\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr
