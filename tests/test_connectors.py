"""
Tests for ragnart/connectors.py: ids, the trait table, function identity,
the one-directional import rule, and the connector names every other module uses.

No database, Qdrant or OpenCode is contacted. The import-rule test runs in a
subprocess so that modules already imported by other tests cannot hide a cycle.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

import ragnart.ingest
import ragnart.scanner
from ragnart import catalogue, endpoint, ingest_api
from ragnart.catalogue import CONNECTOR_FILESYSTEM
from ragnart.connectors import (
    BY_CONNECTOR_TYPE,
    TRAIT_RAGNART_PROJECTS,
    CLAUDE_CODE,
    CONNECTOR_TYPE_NAMES,
    FILE,
    FILESYSTEM,
    OPENCODE,
    WEB,
    connectors_with_payload,
    schemes_of,
)
from ragnart.url_fetch import file_fetcher, http_fetcher
from ragnart.schema import CLAUDE_KEY_PREFIX, OPENCODE_KEY_PREFIX

REPO_ROOT = Path(__file__).resolve().parent.parent


def _load_script(relative: str):
    # The utils scripts are not a package, so each one is loaded from its file.
    path = REPO_ROOT / relative
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
        "web": WEB,
        "file": FILE,
    }


def test_file_connector_fields_are_the_bare_file_scheme_submitted_connector():
    assert FILE.connector_type == "file"
    assert FILE.schemes == frozenset({"file"})
    assert FILE.payload == "bytes"
    assert FILE.lifecycle == "submitted"
    assert FILE.fetch_by_uri is file_fetcher
    assert FILE.enumerate is None
    assert FILE.fetch is None
    assert FILE.traits == frozenset()


def test_every_connector_carries_a_multi_part_flag_and_no_built_in_one_is_multi_part():
    # Built-in connectors return one part per origin (D100); the flag is declared on each and read by capability_resolve.
    assert {connector.connector_type: connector.multi_part for connector in BY_CONNECTOR_TYPE.values()} == {
        "filesystem": False,
        "claude_code": False,
        "opencode": False,
        "web": False,
        "file": False,
    }


def test_web_connector_fields_are_the_http_and_https_submitted_connector():
    assert WEB.connector_type == "web"
    assert WEB.schemes == frozenset({"http", "https"})
    assert WEB.payload == "bytes"
    assert WEB.lifecycle == "submitted"
    assert WEB.fetch_by_uri is http_fetcher
    # The web connector is never enumerated: its items come by URI, not from a crawl.
    assert WEB.enumerate is None
    assert WEB.completeness_signal is None
    assert WEB.fetch is None
    assert WEB.traits == frozenset()


def test_web_connector_owns_no_scheme_of_a_filesystem_or_session_key():
    assert schemes_of("web") == frozenset({"http", "https"})
    assert schemes_of("filesystem") == frozenset()
    assert not (schemes_of("web") & (schemes_of("claude_code") | schemes_of("opencode")))


def test_trait_table_only_the_filesystem_connector_holds_projects():
    assert FILESYSTEM.traits == frozenset({"exclusion", "ragnart_projects", "location"})
    assert CLAUDE_CODE.traits == frozenset()
    assert OPENCODE.traits == frozenset()


def test_ragnart_projects_trait_constant_matches_its_name():
    assert TRAIT_RAGNART_PROJECTS == "ragnart_projects"
    assert TRAIT_RAGNART_PROJECTS in FILESYSTEM.traits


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


def test_only_the_filesystem_connector_has_the_projects_trait():
    # The catalogue validator accepts `projects: true` only for the filesystem connector (ragnart/catalogue.py).
    # The connector table's trait must agree with that rule, or the two would drift apart.
    holders = {
        connector.connector_type
        for connector in BY_CONNECTOR_TYPE.values()
        if TRAIT_RAGNART_PROJECTS in connector.traits
    }
    assert holders == {CONNECTOR_FILESYSTEM}


def test_connector_fields_carry_the_schemes_payload_and_lifecycle_of_each_connector():
    assert FILESYSTEM.schemes == frozenset()
    assert CLAUDE_CODE.schemes == frozenset({"claude-session"})
    assert OPENCODE.schemes == frozenset({"opencode"})
    assert FILESYSTEM.payload == "bytes"
    assert CLAUDE_CODE.payload == "text"
    assert OPENCODE.payload == "text"
    assert {connector.lifecycle for connector in BY_CONNECTOR_TYPE.values()} == {"crawled", "submitted"}
    assert {connector.connector_type for connector in BY_CONNECTOR_TYPE.values() if connector.lifecycle == "crawled"} \
        == {"filesystem", "claude_code", "opencode"}


def test_schemes_of_matches_the_key_prefixes_of_the_schema():
    assert schemes_of("claude_code") == frozenset({CLAUDE_KEY_PREFIX.removesuffix("://")})
    assert schemes_of("opencode") == frozenset({OPENCODE_KEY_PREFIX.removesuffix("://")})
    assert schemes_of("filesystem") == frozenset()


def test_payload_helper_partitions_the_connector_types():
    assert connectors_with_payload("bytes") == frozenset({"filesystem", "web", "file"})
    assert connectors_with_payload("text") == frozenset({"claude_code", "opencode"})
    assert connectors_with_payload("bytes") | connectors_with_payload("text") == CONNECTOR_TYPE_NAMES


def test_catalogue_connector_constants_equal_the_registry():
    # catalogue.py keeps its own copies of the names, because it cannot import this module.
    assert catalogue.CONNECTOR_FILESYSTEM == FILESYSTEM.connector_type
    assert catalogue.CONNECTOR_CLAUDE_CODE == CLAUDE_CODE.connector_type
    assert catalogue.CONNECTOR_OPENCODE == OPENCODE.connector_type
    assert catalogue.CONNECTOR_FILE == FILE.connector_type
    assert catalogue.CONNECTOR_TYPES == CONNECTOR_TYPE_NAMES


def test_catalogue_multi_part_connectors_agree_with_the_connector_flags():
    # catalogue.py keeps the names of the connectors that return several parts; they must be the flagged ones.
    flagged = {connector.connector_type for connector in BY_CONNECTOR_TYPE.values() if connector.multi_part}
    assert catalogue.MULTI_PART_CONNECTOR_TYPES == frozenset(flagged)


def test_endpoint_connectors_are_the_named_subset_the_endpoint_supports():
    # The endpoint supports filesystem and claude_code only (B1). Its list is a subset, not a widening.
    assert set(catalogue.ENDPOINT_CONNECTORS) <= CONNECTOR_TYPE_NAMES
    assert set(catalogue.ENDPOINT_CONNECTORS) == {FILESYSTEM.connector_type, CLAUDE_CODE.connector_type}
    assert endpoint.CONNECTORS == catalogue.ENDPOINT_CONNECTORS
    assert endpoint.CONNECTOR_FILESYSTEM == FILESYSTEM.connector_type
    assert endpoint.CONNECTOR_CLAUDE_CODE == CLAUDE_CODE.connector_type


def test_endpoint_source_register_script_connectors_are_the_endpoint_subset():
    module = _load_script("utils/rag_source_register.py")
    assert module.CONNECTORS == catalogue.ENDPOINT_CONNECTORS


def test_ingest_api_connector_names_and_session_set_come_from_the_registry():
    assert ingest_api.CONNECTOR_FILESYSTEM == FILESYSTEM.connector_type
    assert ingest_api.CONNECTOR_CLAUDE_CODE == CLAUDE_CODE.connector_type
    assert ingest_api.CONNECTOR_OPENCODE == OPENCODE.connector_type
    assert ingest_api.SESSION_CONNECTORS == connectors_with_payload("text")
    assert ingest_api.CLAUDE_KEY_PREFIX == CLAUDE_KEY_PREFIX


def test_ingest_connector_names_come_from_the_registry():
    assert ragnart.ingest.CONNECTOR_FILESYSTEM == FILESYSTEM.connector_type
    assert ragnart.ingest.CONNECTOR_CLAUDE_CODE == CLAUDE_CODE.connector_type
    assert ragnart.ingest.CONNECTOR_OPENCODE == OPENCODE.connector_type


def test_backfill_script_connector_values_are_registry_names():
    module = _load_script("utils/rag_source_backfill.py")
    assert set(module.SOURCE_TYPE_TO_CONNECTOR.values()) <= CONNECTOR_TYPE_NAMES
    assert module.SOURCE_TYPE_TO_CONNECTOR == {
        "file": FILESYSTEM.connector_type,
        "claude_session": CLAUDE_CODE.connector_type,
        "opencode_session": OPENCODE.connector_type,
    }


def test_importing_catalogue_does_not_import_connectors():
    # catalogue.py is imported by scanner.py, which connectors.py imports, so the reverse import would cycle.
    code = (
        "import sys\n"
        "import ragnart.catalogue\n"
        "assert 'ragnart.connectors' not in sys.modules, 'catalogue imported connectors'\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr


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
