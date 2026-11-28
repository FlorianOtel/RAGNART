"""
Start-up refusals (v0.4b, session S1).

  - The search service refuses a queue database or a registry that belongs to another registrar
    (ragnart/identity.py), and refuses a Qdrant whose registrar alias is missing or aimed elsewhere
    (ragnart/collection.py check_alias). An unreachable Qdrant is tolerated, as before.
  - The writers refuse a configuration that names another embedding model (ragnart/schema.py
    check_pipeline_model), before they write anything.

No live Qdrant, Ollama or service is used: get_client() is replaced, and the two stores are tmp files that the
configuration named by RAGNART_CONFIG points at (tests/conftest.py).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

import ragnart.ingest_api as ingest_api
import ragnart.intake_worker as intake_worker
import ragnart.service as service
from conftest import TEST_ALIAS, answer_alias, authed_client, write_test_config
from ragnart.auth import AuthError
from ragnart.collection import AliasError
from ragnart.config import ConfigError, load_config, registry_db_path, state_db_path
from ragnart.identity import RegistrarIdentityError
from ragnart.registry import RegistryDB, RegistryOutdatedError
from ragnart.schema import PipelineModelError
from ragnart.state import StateDB


def _sqlite_folder(config: dict) -> Path:
    """Create the sqlite folder under db_base_path, where the two stores live, and return it."""
    folder = Path(config["db_base_path"]) / "sqlite"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@pytest.fixture
def qdrant(monkeypatch):
    """A fake Qdrant client that answers the registrar alias, for every module that opens one."""
    client = answer_alias(MagicMock(name="qdrant_client"))
    monkeypatch.setattr(service, "get_client", lambda url, timeout=60: client)
    monkeypatch.setattr(ingest_api, "get_client", lambda url, timeout=60: client)
    return client


# ---------------------------------------------------------------------------
# The search service: identity of the two stores
# ---------------------------------------------------------------------------

def test_service_refuses_a_queue_database_of_another_registrar(qdrant):
    config = load_config()
    _sqlite_folder(config)
    other = StateDB(state_db_path(config))
    other.check_or_set_identity("some-other-registrar")
    other.close()

    with pytest.raises(RegistrarIdentityError, match="some-other-registrar"):
        with authed_client(service.app):
            pass


def test_service_refuses_a_registry_of_another_registrar(qdrant):
    config = load_config()
    _sqlite_folder(config)
    other = RegistryDB(registry_db_path(config))
    other.check_or_set_identity("some-other-registrar")
    other.close()

    with pytest.raises(RegistrarIdentityError, match="some-other-registrar"):
        with authed_client(service.app):
            pass


def test_service_refuses_a_registry_at_an_older_schema_version_at_start(qdrant):
    # The search service opens the registry read-only and never migrates it. A registry at an older
    # version is refused when the service starts, not at the first authenticated request.
    config = load_config()
    _sqlite_folder(config)
    old = RegistryDB(registry_db_path(config))
    old.check_or_set_identity(config["registrar"]["name"])
    old.close()
    conn = sqlite3.connect(registry_db_path(config))
    try:
        conn.execute("PRAGMA user_version = 6")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(RegistryOutdatedError) as info:
        with authed_client(service.app):
            pass

    assert "schema version 6" in str(info.value)
    assert "utils/rag_registrar_setup.py" in str(info.value)


# ---------------------------------------------------------------------------
# The search service: the registrar alias
# ---------------------------------------------------------------------------

def test_service_refuses_when_the_alias_is_missing(monkeypatch):
    client = MagicMock(name="qdrant_client")
    client.get_aliases = lambda *args, **kwargs: SimpleNamespace(aliases=[])
    monkeypatch.setattr(service, "get_client", lambda url, timeout=60: client)

    with pytest.raises(AliasError, match=TEST_ALIAS):
        with authed_client(service.app):
            pass


def test_service_refuses_when_the_alias_points_at_another_collection(monkeypatch):
    client = MagicMock(name="qdrant_client")
    client.get_aliases = lambda *args, **kwargs: SimpleNamespace(
        aliases=[SimpleNamespace(alias_name=TEST_ALIAS, collection_name="some-other-collection")]
    )
    monkeypatch.setattr(service, "get_client", lambda url, timeout=60: client)

    with pytest.raises(AliasError, match="some-other-collection"):
        with authed_client(service.app):
            pass


# ---------------------------------------------------------------------------
# The writers: the embedding model
# ---------------------------------------------------------------------------

def test_ingestion_api_refuses_a_configuration_naming_another_model(ragnart_config, qdrant):
    write_test_config(ragnart_config, {"rag": {"embedding_model": "some-other-model"}})

    with pytest.raises(PipelineModelError, match="some-other-model"):
        with TestClient(ingest_api.app):
            pass


def test_intake_worker_refuses_before_taking_the_lock(ragnart_config, monkeypatch):
    write_test_config(ragnart_config, {"rag": {"embedding_model": "some-other-model"}})
    monkeypatch.setattr(intake_worker, "acquire_or_exit", lambda path: pytest.fail("the lock was taken"))

    with pytest.raises(PipelineModelError, match="some-other-model"):
        intake_worker.main([])


# ---------------------------------------------------------------------------
# The search service: the Bearer client secret (v0.4b S3, ragnart/auth.py)
# ---------------------------------------------------------------------------

# The three routes that need the secret, each with the parameters a valid request carries.
AUTHED_ROUTES = [
    ("/v1/search", {"q": "hello", "scope": "all"}),
    ("/v1/projects", {}),
    ("/v1/info", {}),
]


@pytest.mark.parametrize("path, params", AUTHED_ROUTES)
def test_a_request_with_no_authorization_header_is_refused_with_401(service_state_db, service_registry_db, qdrant,
                                                                   path, params):
    with TestClient(service.app) as client:
        response = client.get(path, params=params)

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("path, params", AUTHED_ROUTES)
@pytest.mark.parametrize("header", ["Bearer wrong-secret", "Basic dGVzdDp0ZXN0", "Bearer"])
def test_a_wrong_or_malformed_secret_is_refused_with_401(service_state_db, service_registry_db, qdrant,
                                                        path, params, header):
    with TestClient(service.app) as client:
        response = client.get(path, params=params, headers={"Authorization": header})

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("path, params", AUTHED_ROUTES)
def test_the_unauthenticated_answer_is_401_even_when_the_registry_is_unavailable(qdrant, path, params):
    # No registry file exists here, so the registry is unavailable (503 for an authenticated request).
    # A request with no secret is still refused as 401: the registry is not read for it.
    with TestClient(service.app) as client:
        response = client.get(path, params=params)

    assert response.status_code == 401


def test_health_stays_open_without_any_header(service_state_db, service_registry_db, qdrant):
    with TestClient(service.app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert set(response.json()) == {"status", "qdrant"}


def test_an_unknown_auth_mode_refuses_the_start(ragnart_config, qdrant):
    write_test_config(ragnart_config, {"auth": {"mode": "oidc"}})

    with pytest.raises(AuthError, match="'oidc'"):
        with TestClient(service.app):
            pass


def test_a_missing_auth_mode_refuses_the_start(ragnart_config, qdrant):
    import yaml

    data = yaml.safe_load(ragnart_config.read_text())
    del data["auth"]
    ragnart_config.write_text(yaml.safe_dump(data))

    with pytest.raises(ConfigError, match="'auth.mode'"):
        with TestClient(service.app):
            pass

