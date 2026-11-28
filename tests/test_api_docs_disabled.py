"""
The search service and the ingestion API publish no interactive docs and no OpenAPI schema.

Both apps are built with docs_url, redoc_url and openapi_url set to None (ragnart/service.py, ragnart/ingest_api.py).
No lifespan runs here: TestClient is used without a with-block, so no configuration or store is needed.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import ragnart.ingest_api as ingest_api
import ragnart.service as service


@pytest.mark.parametrize("app", [service.app, ingest_api.app], ids=["search-service", "ingest-api"])
@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_docs_and_schema_routes_are_not_served(app, path) -> None:
    response = TestClient(app).get(path)

    assert response.status_code == 404
