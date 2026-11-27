"""
Tests for the registration and prune steps of utils/rag_registrar_setup.py (v0.4b S2, step A3).

The setup tool registers each catalogue source the registry lacks, as a kind='registrar' row, and prunes
a registrar seed row only when nothing refers to it: not in the catalogue, no secret, no intake rows, no
project homed in it, and no ingestion_queue row. These tests check each refusal, the registration, the
idempotent re-run, and the home-shaped catalogue, which must change nothing.

The tool is loaded by file path, as tests/test_registrar_setup.py does. Every test runs on a registry and
a queue database in tmp_path, with placeholder source ids. No Qdrant server is contacted.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from ragnart.config import registry_db_path, state_db_path
from ragnart.registry import RegistryDB
from ragnart.schema import SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_NAS, SOURCE_ID_OPENCODE_K11
from ragnart.state import StateDB

REPO_ROOT = Path(__file__).resolve().parent.parent

# The catalogue of a fresh registrar: none of the three home seed ids is named.
EXAMPLE_CATALOGUE = {
    "example-a": {"connector": "filesystem", "projects": False, "owner_binding": "example crawl roots"},
}

# The home registrar's catalogue: exactly the three seed ids, as the home ragnart.yaml names them.
HOME_CATALOGUE = {
    SOURCE_ID_NAS: {"connector": "filesystem", "projects": True, "owner_binding": "crawl roots mapping"},
    SOURCE_ID_CLAUDE_LINUX_SHARED_NFS: {"connector": "claude_code", "projects": False, "owner_binding": "claude roots"},
    SOURCE_ID_OPENCODE_K11: {"connector": "opencode", "projects": False, "owner_binding": "opencode owner"},
}


@pytest.fixture
def setup_tool():
    spec = importlib.util.spec_from_file_location(
        "rag_registrar_setup", REPO_ROOT / "utils" / "rag_registrar_setup.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def config(tmp_path) -> dict:
    """A configuration whose databases live under tmp_path. Only the fields the prune step reads are set."""
    (tmp_path / "sqlite").mkdir()
    return {"registrar": {"name": "example"}, "db_base_path": str(tmp_path), "sources": EXAMPLE_CATALOGUE}


@pytest.fixture
def stores(config):
    """Open the registry and the queue database, as the setup tool does, and close them after the test."""
    registry = RegistryDB(registry_db_path(config))
    state = StateDB(state_db_path(config))
    yield registry, state
    state.close()
    registry.close()


def _ids(registry: RegistryDB) -> set[str]:
    return {row["id"] for row in registry.sources_full()}


def test_fresh_registry_holds_the_three_seed_rows(stores):
    # Migration 1 seeds the three home rows; the prune tests below start from that state.
    registry, _ = stores
    assert {SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_OPENCODE_K11} <= _ids(registry)


def test_unused_seed_row_is_pruned_and_the_catalogue_source_registered(setup_tool, stores, config, capsys):
    registry, state = stores

    registered = setup_tool.register_catalogue_sources(registry, config["sources"])
    pruned = setup_tool.prune_unused_seed_sources(registry, state, config["sources"])

    assert registered == ["example-a"]
    assert set(pruned) == {SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_OPENCODE_K11}
    assert _ids(registry) == {"example-a"}
    row = registry.source_by_id("example-a")
    assert row["kind"] == "registrar"
    assert row["secret_hash"] is None
    out = capsys.readouterr().out.splitlines()
    assert "registered catalogue source example-a as kind=registrar" in out
    assert f"pruned unused seed source {SOURCE_ID_NAS}" in out


def test_registered_source_keeps_its_owner_binding(setup_tool, stores, config):
    registry, _ = stores

    setup_tool.register_catalogue_sources(registry, config["sources"])

    rows = {row["id"]: row for row in registry.sources_full()}
    assert rows["example-a"]["owner_binding"] == "example crawl roots"
    assert rows["example-a"]["connector"] == "filesystem"


def test_seed_row_with_an_intake_row_is_kept(setup_tool, stores, config):
    registry, state = stores
    registry.insert_intake(SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, "upsert", "/example/session-1.jsonl")

    setup_tool.prune_unused_seed_sources(registry, state, config["sources"])

    assert SOURCE_ID_CLAUDE_LINUX_SHARED_NFS in _ids(registry)
    assert SOURCE_ID_NAS not in _ids(registry)


def test_seed_row_homing_a_project_is_kept(setup_tool, stores, config):
    registry, state = stores
    registry.upsert_project("pid-example", "/example/project", "Example", "tester", SOURCE_ID_OPENCODE_K11)

    setup_tool.prune_unused_seed_sources(registry, state, config["sources"])

    assert SOURCE_ID_OPENCODE_K11 in _ids(registry)


def test_seed_row_with_a_queue_row_is_kept(setup_tool, stores, config):
    registry, state = stores
    state.discover_or_update("/example/file.txt", "tester", 1000.0, source_id=SOURCE_ID_NAS)

    setup_tool.prune_unused_seed_sources(registry, state, config["sources"])

    assert SOURCE_ID_NAS in _ids(registry)


def test_registrar_row_holding_a_secret_hash_is_never_pruned(setup_tool, stores, config):
    registry, state = stores
    registry.register_source("example-hashed", "filesystem", "registrar", None, "h" * 64)

    setup_tool.prune_unused_seed_sources(registry, state, config["sources"])

    assert registry.source_by_id("example-hashed")["secret_hash"] == "h" * 64


def test_endpoint_row_is_never_pruned(setup_tool, stores, config):
    registry, state = stores
    registry.register_source("example-endpoint", "filesystem", "endpoint", "tester", "e" * 64)

    setup_tool.prune_unused_seed_sources(registry, state, config["sources"])

    assert registry.source_by_id("example-endpoint") is not None


def test_catalogue_id_differing_only_in_case_keeps_the_seed_and_registers_nothing(setup_tool, stores, capsys):
    registry, state = stores
    sources = {"NAS": {"connector": "filesystem", "projects": False, "owner_binding": "crawl roots"}}

    registered = setup_tool.register_catalogue_sources(registry, sources)
    pruned = setup_tool.prune_unused_seed_sources(registry, state, sources)

    assert registered == []
    assert SOURCE_ID_NAS not in pruned
    assert registry.source_by_id("nas") is not None
    assert f"pruned unused seed source {SOURCE_ID_NAS}" not in capsys.readouterr().out


def test_running_the_steps_again_is_a_no_op(setup_tool, stores, config, capsys):
    registry, state = stores
    setup_tool.register_catalogue_sources(registry, config["sources"])
    setup_tool.prune_unused_seed_sources(registry, state, config["sources"])
    after_first = registry.sources_full()
    capsys.readouterr()

    registered = setup_tool.register_catalogue_sources(registry, config["sources"])
    pruned = setup_tool.prune_unused_seed_sources(registry, state, config["sources"])

    assert registered == []
    assert pruned == []
    assert registry.sources_full() == after_first
    assert capsys.readouterr().out == ""


def test_reconcile_sources_is_idempotent_end_to_end(setup_tool, config, capsys):
    setup_tool.reconcile_sources(config)
    capsys.readouterr()

    setup_tool.reconcile_sources(config)

    assert capsys.readouterr().out == ""
    registry = RegistryDB(registry_db_path(config), read_only=True)
    try:
        assert _ids(registry) == {"example-a"}
    finally:
        registry.close()


def test_home_shaped_catalogue_changes_nothing(setup_tool, config, capsys):
    # On the home registry the catalogue names all three seed rows, so neither step may touch a row.
    config = {**config, "sources": HOME_CATALOGUE}
    registry = RegistryDB(registry_db_path(config))
    before = registry.sources_full()
    registry.close()

    setup_tool.reconcile_sources(config)

    registry = RegistryDB(registry_db_path(config), read_only=True)
    try:
        assert registry.sources_full() == before
    finally:
        registry.close()
    assert capsys.readouterr().out == ""
