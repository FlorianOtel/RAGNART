"""
Tests for utils/rag_registrar_setup.py, the one-time tool that creates a registrar's Qdrant alias.

The tool is loaded from utils/ by file path (utils/ is not a package), as tests/test_collection_exists.py
does for rag_reset.py. Qdrant is replaced by a small in-memory fake that records what the tool asks
for and applies alias operations to its own state, so idempotence can be checked across two runs.
No Qdrant server is contacted.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from ragnart import collection

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def setup_tool():
    spec = importlib.util.spec_from_file_location(
        "rag_registrar_setup", REPO_ROOT / "utils" / "rag_registrar_setup.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeQdrant:
    """
    An in-memory stand-in for the parts of QdrantClient the setup tool uses.

    `collections` holds real collection names; `aliases` maps alias name to collection name.
    Every create_collection call is recorded in `created`, and every alias operation in `alias_ops`.

    Qdrant keeps aliases and collections in ONE namespace: creating a collection whose name is an
    existing alias fails, and creating an alias whose name is an existing collection fails. The fake
    models that rule, so a tool that breaks it cannot pass the suite.
    """

    def __init__(self, collections=(), aliases=None):
        self.collections = set(collections)
        self.aliases = dict(aliases or {})
        self.created: list[str] = []
        self.alias_ops: list[tuple[str, str]] = []

    def get_collections(self):
        return SimpleNamespace(collections=[SimpleNamespace(name=n) for n in sorted(self.collections)])

    def get_aliases(self):
        return SimpleNamespace(
            aliases=[SimpleNamespace(alias_name=a, collection_name=c) for a, c in self.aliases.items()]
        )

    def create_collection(self, collection_name, **kwargs):
        # Shared namespace: a collection cannot take the name of an existing alias.
        if collection_name in self.aliases:
            raise RuntimeError(f"name {collection_name!r} is already used by an alias")
        self.collections.add(collection_name)
        self.created.append(collection_name)

    def update_collection_aliases(self, change_aliases_operations):
        # Apply each CreateAliasOperation to the fake's own alias table, as Qdrant would.
        for op in change_aliases_operations:
            alias = op.create_alias.alias_name
            # Shared namespace: an alias cannot take the name of an existing collection.
            if alias in self.collections:
                raise RuntimeError(f"name {alias!r} is already used by a collection")
            self.aliases[alias] = op.create_alias.collection_name
            self.alias_ops.append((alias, op.create_alias.collection_name))

    def get_collection(self, name):
        return SimpleNamespace(payload_schema={})

    def create_payload_index(self, **kwargs):
        pass


@pytest.fixture(autouse=True)
def _clear_payload_index_cache():
    collection._payload_indexes_ready.clear()
    yield
    collection._payload_indexes_ready.clear()


def test_creates_collection_and_alias_when_neither_exists(setup_tool):
    qdrant = _FakeQdrant()
    outcome = setup_tool.setup_alias(qdrant, "home--documents", "documents")

    assert outcome == "created collection and alias"
    assert qdrant.created == ["documents"]
    assert qdrant.aliases == {"home--documents": "documents"}


def test_is_idempotent_second_run_changes_nothing(setup_tool):
    qdrant = _FakeQdrant()
    setup_tool.setup_alias(qdrant, "home--documents", "documents")

    second = setup_tool.setup_alias(qdrant, "home--documents", "documents")

    assert second == "already in place"
    assert qdrant.created == ["documents"]  # still one collection created, in total
    assert len(qdrant.alias_ops) == 1       # still one alias operation, in total


def test_creates_only_the_alias_when_the_collection_exists(setup_tool):
    qdrant = _FakeQdrant(collections=["documents"])
    outcome = setup_tool.setup_alias(qdrant, "home--documents", "documents")

    assert outcome == "created alias"
    assert qdrant.created == []  # the existing collection is not recreated
    assert qdrant.aliases == {"home--documents": "documents"}


def test_refuses_when_the_alias_points_elsewhere_and_changes_nothing(setup_tool):
    qdrant = _FakeQdrant(collections=["documents", "documents_new"],
                         aliases={"home--documents": "documents_new"})

    with pytest.raises(setup_tool.SetupError, match="'documents_new'.*'documents'"):
        setup_tool.setup_alias(qdrant, "home--documents", "documents")

    assert qdrant.aliases == {"home--documents": "documents_new"}
    assert qdrant.alias_ops == []


def test_refuses_when_the_alias_name_is_a_real_collection(setup_tool):
    qdrant = _FakeQdrant(collections=["home--documents"])

    with pytest.raises(setup_tool.SetupError, match="real collection"):
        setup_tool.setup_alias(qdrant, "home--documents", "documents")

    assert qdrant.alias_ops == []


def test_refuses_when_the_physical_name_is_an_alias_and_creates_nothing(setup_tool):
    # The configured physical name is the legacy alias `documents`, not a real collection. Refused
    # before anything is created, so no collection named `documents` is attempted.
    qdrant = _FakeQdrant(collections=["documents_new"], aliases={"documents": "documents_new"})

    with pytest.raises(setup_tool.SetupError, match="'documents'.*'documents_new'.*rag.qdrant_collection"):
        setup_tool.setup_alias(qdrant, "home--documents", "documents")

    assert qdrant.created == []
    assert qdrant.alias_ops == []
    assert qdrant.aliases == {"documents": "documents_new"}


def test_home_shaped_case_adds_only_the_registrar_alias_and_leaves_the_legacy_alias(setup_tool):
    # Home's live Qdrant: one real collection `documents_new`, legacy alias `documents` -> `documents_new`.
    # With the physical name set to `documents_new`, only `home--documents` is created.
    qdrant = _FakeQdrant(collections=["documents_new"], aliases={"documents": "documents_new"})

    outcome = setup_tool.setup_alias(qdrant, "home--documents", "documents_new")

    assert outcome == "created alias"
    assert qdrant.created == []
    assert qdrant.alias_ops == [("home--documents", "documents_new")]
    assert qdrant.aliases == {"documents": "documents_new", "home--documents": "documents_new"}

    # Running it again changes nothing.
    again = setup_tool.setup_alias(qdrant, "home--documents", "documents_new")

    assert again == "already in place"
    assert len(qdrant.alias_ops) == 1


def test_main_runs_the_setup_against_the_configured_qdrant(setup_tool, monkeypatch, tmp_path, capsys):
    # main() reads the configuration, builds the client from qdrant_url, and prints the outcome.
    config = {
        "registrar": {"name": "home"},
        "db_base_path": str(tmp_path),
        "rag": {
            "qdrant_url": "http://qdrant.example.invalid:6333",
            "qdrant_collection": "documents",
            "embedding_model": "bge-m3",
            "ollama_url": "http://models.example.invalid:11434/api/embeddings",
            "opencode_api_url": "http://opencode.example.invalid:4096",
            "ingest_lock": str(tmp_path / "rag-ingest.lock"),
            "rerank": {"server_url": "http://models.example.invalid:8000/v1/rerank"},
            "nas_ingest": {
                "lock": str(tmp_path / "rag-nas-ingest.lock"),
                "registrar_url": "http://registrar.example.invalid:8101",
            },
        },
        "auth": {"mode": "shared-secret"},
        "sources": {"example-source": {"connector": "filesystem", "projects": False, "owner_binding": "example owner text"}},
    }
    config_path = tmp_path / "ragnart.yaml"
    config_path.write_text(yaml.safe_dump(config))

    fake = _FakeQdrant()
    urls_seen = []

    def fake_get_client(url):
        urls_seen.append(url)
        return fake

    monkeypatch.setattr(setup_tool, "get_client", fake_get_client)

    assert setup_tool.main(["--config", str(config_path)]) == 0
    assert urls_seen == ["http://qdrant.example.invalid:6333"]
    assert fake.aliases == {"home--documents": "documents"}
    assert "home--documents -> documents: created collection and alias" in capsys.readouterr().out


def test_setup_stamps_the_identity_into_both_stores(setup_tool, tmp_path):
    # The one-time setup writes the registrar name into the meta table of the queue and of the registry,
    # so every later start finds the name it expects.
    from ragnart.config import registry_db_path, state_db_path
    from ragnart.identity import RegistrarIdentityError
    from ragnart.registry import RegistryDB
    from ragnart.state import StateDB

    config = {"registrar": {"name": "home"}, "db_base_path": str(tmp_path)}
    (tmp_path / "sqlite").mkdir()

    setup_tool.stamp_identity(config)

    state = StateDB(state_db_path(config), read_only=True)
    try:
        state.check_identity_read_only("home")
    finally:
        state.close()
    registry = RegistryDB(registry_db_path(config), read_only=True)
    try:
        registry.check_identity_read_only("home")
    finally:
        registry.close()

    # A second registrar pointed at the same stores is refused, and nothing is overwritten.
    with pytest.raises(RegistrarIdentityError, match="home"):
        setup_tool.stamp_identity({**config, "registrar": {"name": "other"}})
