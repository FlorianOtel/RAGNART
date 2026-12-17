"""
Tests for the `scope` parameter of GET /v1/search (ragnart/service.py, ragnart/scope.py).

No live Qdrant, Ollama or NAS database is used:
  - get_client() and ensure_collection() are replaced, as in test_service_health.py.
  - search_rag() is replaced by a recorder, so each test can see the Qdrant filter
    and the other arguments the handler passed.
  - The store is a real StoreDB in tmp_path (service_store_db fixture in
    tests/conftest.py), seeded through the public StoreDB methods. The queue
    database is opened too, because the lifespan opens it (service_state_db fixture).
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from conftest import TEST_ALIAS, answer_alias, authed_client
import ragnart.service as service
from ragnart.cli import FatalError
from ragnart.schema import FIELD_LABEL, FIELD_PROJECT_ID, FIELD_SOURCE_ID, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_NAS

RAGNART_PATH = "/srv/nas/owner-a/work/projects/RAGNART"
OTHER_PATH = "/srv/nas/owner-a/work/projects/Other"


@pytest.fixture(autouse=True)
def _dbs(service_state_db, service_store_db):
    """Every test here starts the service, whose lifespan opens the queue and the store; use tmp ones."""
    return service_store_db


@pytest.fixture
def served(monkeypatch):
    """Stub the Qdrant client, the collection check and search_rag; record each search call."""
    client = answer_alias(MagicMock(name="qdrant_client"))
    monkeypatch.setattr(service, "get_client", lambda url, timeout=60: client)

    recorder = SimpleNamespace(calls=[])

    async def fake_search_rag(**kwargs):
        recorder.calls.append(kwargs)
        # (results, reranked, good_hits), as search_rag() returns them.
        return [], False, 0

    monkeypatch.setattr(service, "search_rag", fake_search_rag)
    return recorder


@pytest.fixture
def seeded(service_store_db):
    """Two ragnart projects owned by owner-a, both homed in nas; RAGNART carries the tag kind=code."""
    service_store_db.upsert_project("proj-ragnart", RAGNART_PATH, "RAGNART", "owner-a", SOURCE_ID_NAS)
    service_store_db.replace_project_tags("proj-ragnart", {"kind": "code"})
    service_store_db.upsert_project("proj-other", OTHER_PATH, "Other", "owner-a", SOURCE_ID_NAS)
    return service_store_db


def _filter_project_ids(call: dict) -> list[str] | None:
    """Return the project_id values a recorded search_rag call restricts to, or None if unrestricted."""
    project_filter = call["project_filter"]
    if project_filter is None:
        return None
    (condition,) = project_filter.must
    assert condition.key == FIELD_PROJECT_ID
    return sorted(condition.match.any)


def _nas(path: str) -> str:
    """Return a path term qualified by the nas source."""
    return f"{SOURCE_ID_NAS}:{path}"


def test_search_without_scope_returns_422(seeded, served):
    # scope has no default, so FastAPI rejects the request before the handler runs.
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello"})

    assert response.status_code == 422
    assert served.calls == []


def test_search_scope_all_returns_200_and_echoes_global(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": "all"})

    assert response.status_code == 200
    body = response.json()
    assert body["scope"] == {
        "all": True,
        "global": True,
        "sources": [],
        "projects": [
            {"id": "proj-other", "path": OTHER_PATH, "name": "Other", "source_id": SOURCE_ID_NAS},
            {"id": "proj-ragnart", "path": RAGNART_PATH, "name": "RAGNART", "source_id": SOURCE_ID_NAS},
        ],
    }
    # `all` means no project restriction at all, so the filter passed is None.
    assert len(served.calls) == 1
    assert served.calls[0]["project_filter"] is None


def test_bare_path_scope_returns_422_with_message(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": RAGNART_PATH})

    assert response.status_code == 422
    assert response.json() == {
        "detail": f"{RAGNART_PATH}: a path term must name its source, as <source>:<path>, e.g. nas:<path>",
    }
    # A bad scope must fail before any embedding or Qdrant call.
    assert served.calls == []


def test_unknown_source_scope_returns_422(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": f"nsa:{RAGNART_PATH}"})

    assert response.status_code == 422
    assert "unknown source 'nsa'" in response.json()["detail"]
    assert served.calls == []


def test_source_that_cannot_hold_projects_returns_422(seeded, served):
    with authed_client(service.app) as client:
        response = client.get(
            "/v1/search",
            params={"q": "hello", "scope": f"{SOURCE_ID_CLAUDE_LINUX_SHARED_NFS}:{RAGNART_PATH}"},
        )

    assert response.status_code == 422
    assert "has no project support yet" in response.json()["detail"]
    assert served.calls == []


def test_name_scope_resolves_to_the_named_project(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": "name:ragnart"})

    assert response.status_code == 200
    assert response.json()["scope"]["projects"] == [
        {"id": "proj-ragnart", "path": RAGNART_PATH, "name": "RAGNART", "source_id": SOURCE_ID_NAS},
    ]
    assert _filter_project_ids(served.calls[0]) == ["proj-ragnart"]


def test_unknown_name_scope_returns_422(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": "name:NoSuchProject"})

    assert response.status_code == 422
    assert response.json() == {"detail": "name:NoSuchProject: no ragnart project has this name"}
    assert served.calls == []


def test_search_passes_the_caller_principal_not_the_user_parameter(seeded, served, monkeypatch):
    """
    The handler hands the authenticated caller's principal to resolve_scope (design D46), not the `user`
    query parameter. Under shared-secret the principal is None (D48), whatever `user` says. The real
    resolve_scope still runs, so the search itself is unchanged; only the argument is recorded.
    """
    principals: list = []
    real_resolve_scope = service.resolve_scope

    def recording_resolve_scope(scope_terms, store_db, catalogue, principal=None):
        principals.append(principal)
        return real_resolve_scope(scope_terms, store_db, catalogue, principal)

    monkeypatch.setattr(service, "resolve_scope", recording_resolve_scope)
    with authed_client(service.app) as client:
        with_user = client.get("/v1/search", params={"q": "hello", "scope": "all", "user": "owner-a"})
        without_user = client.get("/v1/search", params={"q": "hello", "scope": "all"})

    assert with_user.status_code == 200
    assert without_user.status_code == 200
    assert principals == [None, None]


def test_search_echoes_resolved_projects(seeded, served):
    with authed_client(service.app) as client:
        exact = client.get(
            "/v1/search", params={"q": "hello", "scope": _nas(RAGNART_PATH)}
        ).json()
        tagged = client.get(
            "/v1/search", params={"q": "hello", "scope": "tag:kind=code"}
        ).json()
        repeated = client.get(
            "/v1/search",
            params=[("q", "hello"), ("scope", _nas(RAGNART_PATH)), ("scope", _nas(OTHER_PATH))],
        ).json()

    # An exact path selects only that project; the echo lists it with its source and no global.
    assert exact["scope"] == {
        "all": False,
        "global": False,
        "sources": [],
        "projects": [
            {"id": "proj-ragnart", "path": RAGNART_PATH, "name": "RAGNART", "source_id": SOURCE_ID_NAS},
        ],
    }
    assert tagged["scope"]["projects"] == [
        {"id": "proj-ragnart", "path": RAGNART_PATH, "name": "RAGNART", "source_id": SOURCE_ID_NAS},
    ]
    # Repeated terms are unioned.
    assert [p["id"] for p in repeated["scope"]["projects"]] == ["proj-other", "proj-ragnart"]

    # The restriction handed to search_rag matches the echo.
    assert [_filter_project_ids(c) for c in served.calls] == [
        ["proj-ragnart"],
        ["proj-ragnart"],
        ["proj-other", "proj-ragnart"],
    ]


def test_subtree_scope_selects_projects_below_path(seeded, served):
    with authed_client(service.app) as client:
        body = client.get(
            "/v1/search",
            params={"q": "hello", "scope": _nas("/srv/nas/owner-a/work/projects/")},
        ).json()

    assert [p["id"] for p in body["scope"]["projects"]] == ["proj-other", "proj-ragnart"]
    assert _filter_project_ids(served.calls[0]) == ["proj-other", "proj-ragnart"]


def test_search_returns_503_when_store_could_not_be_opened(seeded, served, monkeypatch):
    # A missing store must not guess a scope. Every scope needs it, `all` included,
    # because the echo of `all` lists every project.
    def unavailable(config, registry_name):
        raise FatalError("cannot open store read-only")

    monkeypatch.setattr(service, "open_store_read_only", unavailable)
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": "all"})

    assert response.status_code == 503
    assert response.json() == {"detail": "Store unavailable"}
    assert served.calls == []


def test_path_scope_also_returns_503_when_store_is_missing(seeded, served, monkeypatch):
    def unavailable(config, registry_name):
        raise FatalError("cannot open store read-only")

    monkeypatch.setattr(service, "open_store_read_only", unavailable)
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": _nas(RAGNART_PATH)})

    assert response.status_code == 503
    assert served.calls == []


def test_search_echoes_the_relevance_verdict_and_results_exactly_as_returned(seeded, served, monkeypatch):
    """
    The handler passes reranked and good_hits through as search_rag() returned them, and the results list
    unchanged. Nothing is recomputed here: the verdict is decided in ragnart/search.py.
    """
    returned = [
        {"id": 1, "source_path": "/nas/a.md", "rerank_score": 3.1},
        {"id": 2, "source_path": "/nas/b.md", "rerank_score": 2.5},
    ]

    async def fake_search_rag(**kwargs):
        return returned, True, 2

    monkeypatch.setattr(service, "search_rag", fake_search_rag)
    with authed_client(service.app) as client:
        body = client.get("/v1/search", params={"q": "hello", "scope": "all"}).json()

    assert body["reranked"] is True
    assert body["good_hits"] == 2
    assert body["results"] == returned


def test_search_source_term_filters_on_source_id_and_echoes_the_source(seeded, served):
    with authed_client(service.app) as client:
        response = client.get(
            "/v1/search",
            params={"q": "hello", "scope": f"source:{SOURCE_ID_CLAUDE_LINUX_SHARED_NFS.upper()}"},
        )

    assert response.status_code == 200
    assert response.json()["scope"] == {
        "all": False,
        "global": False,
        "projects": [],
        "sources": [SOURCE_ID_CLAUDE_LINUX_SHARED_NFS],
    }
    (condition,) = served.calls[0]["project_filter"].must
    assert condition.key == FIELD_SOURCE_ID
    assert condition.match.any == [SOURCE_ID_CLAUDE_LINUX_SHARED_NFS]


def test_search_unknown_source_term_returns_422(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": "source:nope"})

    assert response.status_code == 422
    assert response.json() == {"detail": "source:nope: unknown source 'nope'"}
    assert served.calls == []



def test_search_passes_the_configured_shared_owner(ragnart_config, seeded, served):
    from conftest import write_test_config

    write_test_config(ragnart_config, {"shared": {"owner": "shared", "nfs_roots": []}})
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": "all", "user": "owner-a"})

    assert response.status_code == 200
    assert served.calls[-1]["shared_owner"] == "shared"


def test_search_passes_no_shared_owner_without_the_key(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": "all", "user": "owner-a"})

    assert response.status_code == 200
    assert served.calls[-1]["shared_owner"] is None


def test_search_label_term_with_a_name_term_filters_on_label_and_project(seeded, served):
    with authed_client(service.app) as client:
        response = client.get(
            "/v1/search",
            params={"q": "hello", "scope": ["name:ragnart", "label:Resource-18"]},
        )

    assert response.status_code == 200
    assert response.json()["scope"]["projects"] == [
        {"id": "proj-ragnart", "path": RAGNART_PATH, "name": "RAGNART", "source_id": SOURCE_ID_NAS},
    ]
    query_filter = served.calls[0]["project_filter"]
    (project_condition,) = [c for c in query_filter.must if c.key == FIELD_PROJECT_ID]
    assert project_condition.match.any == ["proj-ragnart"]
    (label_condition,) = [c for c in query_filter.must if c.key == FIELD_LABEL]
    assert label_condition.match.any == ["Resource-18"]


def test_search_bare_label_term_returns_422(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/search", params={"q": "hello", "scope": "label:Resource-18"})

    assert response.status_code == 422
    assert "needs a project term" in response.json()["detail"]
    assert served.calls == []
