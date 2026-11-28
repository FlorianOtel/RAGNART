"""
Tests for GET /v1/info on the search service (v0.4b S3, ragnart/service.py).

The route answers the registrar's identity, pipeline and models, the retrieval version, the relevance
threshold and the source catalogue. It needs the Bearer secret like /v1/search and /v1/projects.

No live Qdrant is used: get_client() is replaced, as in test_service_refusals.py. The registry is a real
RegistryDB in tmp_path (service_registry_db fixture), where the test client is registered.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from conftest import TEST_REGISTRAR_NAME, answer_alias, authed_client, write_test_config
import ragnart.service as service
from ragnart.schema import (
    PIPELINE_VERSION_P1,
    RETRIEVAL_VERSION_R1,
    SOURCE_ID_CLAUDE_LINUX_SHARED_NFS,
    SOURCE_ID_NAS,
    SOURCE_ID_OPENCODE_K11,
)

EXPECTED_SOURCES = sorted(
    [
        {"id": SOURCE_ID_NAS, "connector": "filesystem", "projects": True},
        {"id": SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, "connector": "claude_code", "projects": False},
        {"id": SOURCE_ID_OPENCODE_K11, "connector": "opencode", "projects": False},
    ],
    key=lambda source: source["id"],
)


@pytest.fixture
def served(service_state_db, service_registry_db, monkeypatch):
    """Stub the Qdrant client and the alias check, so the lifespan starts without a live Qdrant."""
    client = answer_alias(MagicMock(name="qdrant_client"))
    monkeypatch.setattr(service, "get_client", lambda url, timeout=60: client)
    return client


def test_info_answers_the_registrar_pipeline_and_retrieval_fields(served):
    with authed_client(service.app) as client:
        response = client.get("/v1/info")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "registrar", "pipeline_version", "embedding_model", "reranker_model",
        "retrieval_version", "min_relevance", "sources",
    }
    assert body["registrar"] == TEST_REGISTRAR_NAME
    assert body["pipeline_version"] == PIPELINE_VERSION_P1
    assert body["embedding_model"] == "bge-m3"
    assert body["retrieval_version"] == RETRIEVAL_VERSION_R1 == "r1"


def test_info_reports_no_reranker_or_threshold_when_none_is_configured(served):
    # The test configuration names only rag.rerank.server_url, so both are null.
    with authed_client(service.app) as client:
        body = client.get("/v1/info").json()

    assert body["reranker_model"] is None
    assert body["min_relevance"] is None


def test_info_reports_the_configured_reranker_model_and_threshold(ragnart_config, served):
    write_test_config(ragnart_config, {"rag": {"rerank": {"model": "bge-reranker-v2-m3", "min_relevance": 0.5}}})

    with authed_client(service.app) as client:
        body = client.get("/v1/info").json()

    assert body["reranker_model"] == "bge-reranker-v2-m3"
    assert body["min_relevance"] == 0.5


def test_info_lists_each_catalogue_source_with_its_connector_and_projects_flag(served):
    with authed_client(service.app) as client:
        body = client.get("/v1/info").json()

    assert sorted(body["sources"], key=lambda source: source["id"]) == EXPECTED_SOURCES
    # The list carries no secret or hash of any kind.
    assert all(set(source) == {"id", "connector", "projects"} for source in body["sources"])
