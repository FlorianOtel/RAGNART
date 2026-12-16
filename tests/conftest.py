"""
Pytest configuration shared by every test module.

The tests import the `ragnart` package and the `utils/` scripts directly from the
repository checkout. The repository root is not installed into the shared venv
(an editable install is a separate, operator-approved step), so we put the root
on sys.path here. This mirrors the `sys.path.insert(...)` pattern used at the top
of the `utils/rag_*.py` scripts.
"""

import hashlib
import sys
from pathlib import Path

import pytest
import yaml

# tests/conftest.py -> parent is tests/, parent.parent is the repo root.
REPO_ROOT = Path(__file__).resolve().parent.parent

# Insert at the front so the checkout's `ragnart` package wins over any installed copy.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Imported after the path insert above, so the checkout's package is the one loaded.
from ragnart.schema import (  # noqa: E402
    SOURCE_ID_CLAUDE_LINUX_SHARED_NFS,
    SOURCE_ID_NAS,
    SOURCE_ID_OPENCODE_K11,
)
from ragnart import config as config_module  # noqa: E402

# The source catalogue every test configuration uses: one source of each connector type, under the labels
# the tests already use (SOURCE_ID_* in ragnart/schema.py). Only the filesystem source holds projects.
# complete_test_config() copies it, so a test that changes its configuration does not change this table.
TEST_CATALOGUE: dict[str, dict] = {
    SOURCE_ID_NAS: {"connector": "filesystem", "projects": True, "owner_binding": "test crawl roots"},
    SOURCE_ID_CLAUDE_LINUX_SHARED_NFS: {
        "connector": "claude_code", "projects": False, "owner_binding": "test claude roots",
    },
    SOURCE_ID_OPENCODE_K11: {"connector": "opencode", "projects": False, "owner_binding": "test opencode owner"},
}


# The placeholder vocabulary of every test fixture. No fixture names a real person, host, path or address:
# a test that needs an owner, a crawl root or an endpoint root uses these values (or the same shapes, written
# out), and tests/test_no_instance_values.py refuses the real shapes. The SOURCE_ID_* labels of
# ragnart/schema.py are the one exception: they are frozen migration content (store migrations 1 and 2).
OWNER_A = "owner-a"
OWNER_B = "owner-b"
OWNER_C = "owner-c"
SHARED_OWNER = "shared"                            # the shared.owner of a test registry
NAS_ROOT = "/srv/nas"                              # a registry-side crawl tree: /srv/nas/<owner>/...
NAS_ROOT_OWNER_A = "/srv/nas/owner-a"
ENDPOINT_ROOT_A = "/Users/owner-a/src-a"           # an endpoint (client-side) source root
LINUX_HOME_A = "/home/owner-a"                     # a Linux home folder
PHYSICAL_COLLECTION_1 = "physical-1"               # a Qdrant physical collection behind an alias


# The shipped template of the global ignore file (rag.global_ragignore). Tests that need global rules name it.
EXAMPLE_GLOBAL_RAGIGNORE = str(REPO_ROOT / "config" / "ragignore.global.example")


# The registry name every test configuration uses. It is a placeholder that names no real deployment,
# and it sets the alias the tests' fake Qdrant clients answer for: 'testregistry--documents'.
TEST_REGISTRY_NAME = "testregistry"

# The physical collection the test configuration names (rag.qdrant_collection).
TEST_PHYSICAL_COLLECTION = "testregistry-physical"

# The alias the test registry reads and writes through: <registry>--documents.
TEST_ALIAS = f"{TEST_REGISTRY_NAME}--documents"

# The embedding settings a test passes in a rag_cfg dict, since search and ingest read them without defaults.
TEST_RAG_MODEL = {"embedding_model": "bge-m3", "ollama_url": "http://127.0.0.1:9/api/embeddings"}


def complete_test_config(db_base: Path) -> dict:
    """
    Return a complete, valid configuration dict with placeholder values only.

    It carries every key ragnart/config.py requires (_REQUIRED_KEYS) and a minimal `sources:` mapping.
    No host, address, path or identity of any real deployment appears here. The databases live under
    db_base, which the caller points at a tmp_path.
    """
    return {
        "registry": {"name": TEST_REGISTRY_NAME},
        "db_base_path": str(db_base),
        "rag": {
            # A closed local port: a client built from it fails fast, and tests never reach a real Qdrant.
            "qdrant_url": "http://127.0.0.1:9",
            "qdrant_collection": TEST_PHYSICAL_COLLECTION,
            "embedding_model": "bge-m3",
            "ollama_url": "http://127.0.0.1:9/api/embeddings",
            "opencode_api_url": "http://127.0.0.1:9",
            "ingest_lock": str(db_base / "rag-ingest.lock"),
            "rerank": {"server_url": "http://127.0.0.1:9/v1/rerank"},
            # The registry's intake policy (required by load_config). A placeholder list; a test names its own.
            "scanner": {"include_extensions": [".md", ".txt", ".pdf"]},
            "nas_ingest": {
                "lock": str(db_base / "rag-nas-ingest.lock"),
                "registry_url": "http://127.0.0.1:9",
            },
        },
        "auth": {"mode": "shared-secret"},
        "image_description": {"server_url": "http://127.0.0.1:9/v1/chat/completions"},
        "sources": copy_test_catalogue(),
    }


def copy_test_catalogue() -> dict:
    """Return a fresh copy of TEST_CATALOGUE, for a test that builds its own configuration dict."""
    return {source_id: dict(entry) for source_id, entry in TEST_CATALOGUE.items()}


@pytest.fixture(autouse=True)
def ragnart_config(tmp_path, monkeypatch) -> Path:
    """
    Point RAGNART_CONFIG at a complete test configuration written under tmp_path, for every test.

    Every test therefore runs against a fixture configuration, never a live or identifying one, and
    the configuration loader is never left without a path. A test that needs different values edits
    the file this fixture returns (see write_test_config) or sets RAGNART_CONFIG itself.
    """
    db_base = tmp_path / "databases"
    db_base.mkdir(parents=True, exist_ok=True)
    config_path = tmp_path / "ragnart-test.yaml"
    config_path.write_text(yaml.safe_dump(complete_test_config(db_base)))
    monkeypatch.setenv("RAGNART_CONFIG", str(config_path))
    return config_path


@pytest.fixture(autouse=True)
def isolated_session_state(tmp_path, monkeypatch) -> Path:
    """
    Keep every test out of the operator's live session state.

    ragnart/session_stage.py writes ${XDG_STATE_HOME:-$HOME/.local/state}/ragnart/sessions/<session id>.env whenever
    `ragnart add` or `ragnart commit` finishes with CLAUDE_CODE_SESSION_ID or OPENCODE_SESSION_ID set. A test that
    drives the CLI in-process inherits both from the shell that runs pytest, so without this fixture it writes into
    the real state of the live session. Here the state home is a folder under tmp_path (created by the code under
    test, not by this fixture) and both session variables are unset. A test that needs a session sets its own id
    with monkeypatch.setenv, which overrides this fixture.
    """
    state_home = tmp_path / "xdg-state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state_home))
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)
    return state_home


@pytest.fixture(autouse=True)
def isolated_config_pointer(tmp_path, monkeypatch) -> Path:
    """
    Keep every test independent of the operator's pointer file (~/.ragnart/config-path).

    ragnart/config.py reads the pointer when neither --config nor RAGNART_CONFIG names a configuration. On a host
    where the deployment wrote the pointer, a test that expects that refusal would otherwise pick up the real file.
    Here the pointer is an absolute path under tmp_path that does not exist, so the refusal is what a test sees
    unless it sets its own pointer. HOME is not changed here: other tests depend on it (the client card). A test
    that exercises the pointer patches CONFIG_POINTER_PATH itself, as tests/test_config.py does.
    """
    pointer = tmp_path / "no-pointer" / "config-path"
    monkeypatch.setattr(config_module, "CONFIG_POINTER_PATH", str(pointer))
    return pointer


def answer_alias(client):
    """
    Make a mocked Qdrant client answer get_aliases() as a healthy registry does: the test alias exists
    and points at the test physical collection. Use it wherever a mocked client passes through a start-up check.
    """
    from types import SimpleNamespace

    # Assigned as a function, not a return_value, so it works on a plain fake class as well as on a MagicMock.
    client.get_aliases = lambda *args, **kwargs: SimpleNamespace(
        aliases=[SimpleNamespace(alias_name=TEST_ALIAS, collection_name=TEST_PHYSICAL_COLLECTION)]
    )
    return client


# The search API client every service test registers (service_store_db) and presents (authed_client).
# The secret is a fixed placeholder; it names no real deployment.
TEST_CLIENT_ID = "test-client"
TEST_CLIENT_SECRET = "test-client-secret-placeholder"


def authed_client(app):
    """
    Return a TestClient for the app that presents the test client's secret on every request.

    The service tests use it wherever they used TestClient(service.app). The client is registered by the
    service_store_db fixture, so a test that calls it must request that fixture.
    """
    from fastapi.testclient import TestClient

    return TestClient(app, headers={"Authorization": f"Bearer {TEST_CLIENT_SECRET}"})


def _deep_merge(base: dict, changes: dict) -> dict:
    """Return base with `changes` merged in: nested mappings merge key by key, other values are replaced."""
    merged = dict(base)
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def write_test_config(config_path: Path, changes: dict) -> None:
    """
    Merge `changes` into the configuration file at config_path, keeping every required key.

    Nested mappings merge key by key, so {"rag": {"admission": {...}}} adds the admission block and keeps
    rag.qdrant_url and the other required keys. Use it to give one test its own values.
    """
    data = yaml.safe_load(config_path.read_text())
    config_path.write_text(yaml.safe_dump(_deep_merge(data, changes)))


@pytest.fixture
def service_state_db(tmp_path, monkeypatch):
    """
    Give the search service a real, tmp queue database.

    The service's lifespan opens the queue read-only through
    ragnart.service.open_queue_read_only. This fixture seeds a writable StateDB
    at tmp_path (schema and migrations applied, the global row present), and
    replaces the opener so the lifespan opens that same file read-only.

    Returns the writable StateDB so a test can seed projects and items through
    the public StateDB methods.
    """
    # Imported here, not at module level, so that loading conftest does not import the service.
    import ragnart.service as service
    from ragnart.state import StateDB

    db_path = str(tmp_path / "rag_state.db")
    writable = StateDB(db_path)
    # A writer stores the registry identity on first use, so the read-only open the service makes passes.
    writable.check_or_set_identity(TEST_REGISTRY_NAME)
    monkeypatch.setattr(
        service,
        "open_queue_read_only",
        lambda config, registry_name: StateDB(db_path, read_only=True),
    )
    yield writable
    writable.close()


@pytest.fixture
def service_store_db(tmp_path, monkeypatch):
    """
    Give the search service a real, tmp store.

    The service's lifespan opens the store read-only through
    ragnart.service.open_store_read_only. This fixture creates a writable StoreDB
    at tmp_path (migrations applied: the three sources and the global row present, and the test client
    of TEST_CLIENT_ID registered), and
    replaces the opener so the lifespan opens that same file read-only.

    Returns the writable StoreDB so a test can seed projects and tags through the
    public StoreDB methods, before it enters the TestClient.
    """
    # Imported here, not at module level, so that loading conftest does not import the service.
    import ragnart.service as service
    from ragnart.store import StoreDB

    db_path = str(tmp_path / "store.db")
    writable = StoreDB(db_path)
    writable.check_or_set_identity(TEST_REGISTRY_NAME)
    # One search API client, so the authenticated requests of the service tests are accepted (ragnart/auth.py).
    writable.register_client(TEST_CLIENT_ID, hashlib.sha256(TEST_CLIENT_SECRET.encode("utf-8")).hexdigest())
    monkeypatch.setattr(
        service,
        "open_store_read_only",
        lambda config, registry_name: StoreDB(db_path, read_only=True),
    )
    yield writable
    writable.close()
