"""
Tests for GET /v1/projects (ragnart/service.py).

No live Qdrant or NAS database is used:
  - get_client() and ensure_collection() are replaced, as in test_service_health.py.
    The Qdrant client is a MagicMock whose facet() answers from a stub (see _facet_answers).
  - The store is a real StoreDB in tmp_path (service_store_db fixture in
    tests/conftest.py). The projects and tags come from it.
  - The queue database is a real StateDB in tmp_path (service_state_db fixture). It gives
    the global item count only. Notebook counts come from the Qdrant facet stub, never from
    the queue rows.
"""

from __future__ import annotations

import logging
from unittest.mock import MagicMock

import httpx
import pytest
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse
from qdrant_client.models import FacetResponse, FacetValueHit

import ragnart.service as service
from ragnart.cli import FatalError
from conftest import TEST_ALIAS, answer_alias, authed_client, write_test_config
from ragnart.schema import FIELD_PROJECT_ID, FIELD_SOURCE_PATH, GLOBAL_PROJECT_ID, SOURCE_ID_NAS

OWNER_A_RAGNART = "/srv/nas/owner-a/work/projects/RAGNART"
OWNER_A_OTHER = "/srv/nas/owner-a/work/projects/Other"
OWNER_B_PROJECT = "/srv/nas/owner-b/projects/Notes"
SHARED_PROJECT = "/srv/nas/shared/Shared"

# What the Qdrant facet answers for each project_id: (source_path value, point count) pairs.
# The zero-count value is a leftover of deleted points and must not be counted, so proj-ragnart
# has two items, not three. proj-owner-b has two items, while its rag_state row shows one.
NOTEBOOK_HITS = {
    "proj-ragnart": [
        ("ragnart://proj-ragnart/notes.md", 4),
        ("ragnart://proj-ragnart/resources/spec.pdf", 2),
        ("ragnart://proj-ragnart/old.md", 0),
    ],
    "proj-owner-b": [
        ("/srv/nas/owner-b/projects/Notes/c.md", 1),
        ("/srv/nas/owner-b/projects/Notes/d.md", 5),
    ],
}


def _facet_answers(hits_by_project):
    """
    Return a stub for the Qdrant client's facet() that answers as the real call does.

    It reads the project_id from the facet filter and returns that project's pairs. A project
    with no entry gets an empty facet. The keyword-only signature makes the service pass every
    argument by name, which the tests check.
    """
    def facet(*, collection_name, key, facet_filter, limit, exact, timeout):
        project_id = facet_filter.must[0].match.value
        pairs = hits_by_project.get(project_id, [])
        return FacetResponse(hits=[FacetValueHit(value=value, count=count) for value, count in pairs])

    return facet


@pytest.fixture
def served(monkeypatch):
    """Stub the Qdrant client and the collection check; the facet answers from NOTEBOOK_HITS."""
    client = answer_alias(MagicMock(name="qdrant_client"))
    client.facet.side_effect = _facet_answers(NOTEBOOK_HITS)
    monkeypatch.setattr(service, "get_client", lambda url, timeout=60: client)
    return client


def _seed_completed(db, file_path: str, owner: str, project_id: str) -> None:
    """Queue one file in a project and mark it completed, as the worker would."""
    db.discover_or_update(file_path, owner, 1000.0, origin_path=file_path)
    db.mark_completed(
        file_path,
        chunk_count=1,
        completed_at="2026-01-01T00:00:00+00:00",
        project_id=project_id,
    )


@pytest.fixture
def seeded(service_state_db, service_store_db):
    """Projects owned by owner-a, owner-b and shared, with completed rag_state rows in some of them."""
    store = service_store_db
    store.upsert_project("proj-ragnart", OWNER_A_RAGNART, "RAGNART", "owner-a", SOURCE_ID_NAS)
    store.replace_project_tags("proj-ragnart", {"kind": "code", "lang": "python"})
    store.upsert_project("proj-other", OWNER_A_OTHER, "Other", "owner-a", SOURCE_ID_NAS)
    store.upsert_project("proj-owner-b", OWNER_B_PROJECT, "Notes", "owner-b", SOURCE_ID_NAS)
    store.upsert_project("proj-shared", SHARED_PROJECT, "Shared", "shared", SOURCE_ID_NAS)

    # rag_state rows for the notebooks differ from the Qdrant facet on purpose: the notebook
    # counts must come from the facet, so these rows show as 1 and 1 but the counts are 2 and 2.
    # The pending file must not count anywhere. The global row is the only count from rag_state.
    db = service_state_db
    _seed_completed(db, "/srv/nas/owner-a/work/projects/RAGNART/a.md", "owner-a", "proj-ragnart")
    _seed_completed(db, "/srv/nas/owner-b/projects/Notes/c.md", "owner-b", "proj-owner-b")
    _seed_completed(db, "/srv/nas/owner-a/work/projects/global.md", "owner-a", GLOBAL_PROJECT_ID)
    db.discover_or_update("/srv/nas/owner-a/work/projects/RAGNART/pending.md", "owner-a", 1000.0)
    return store


def test_projects_endpoint_lists_global_and_discovered_projects(seeded, served):
    with authed_client(service.app) as client:
        response = client.get("/v1/projects")

    assert response.status_code == 200
    projects = response.json()["projects"]

    # Every row is listed: the global row plus all four ragnart projects, then by path.
    assert [p["id"] for p in projects] == [
        GLOBAL_PROJECT_ID,
        "proj-other",
        "proj-ragnart",
        "proj-owner-b",
        "proj-shared",
    ]

    by_id = {p["id"]: p for p in projects}
    # The global row has no path, no owner and no home source. Its count is the queue's: one row.
    assert by_id[GLOBAL_PROJECT_ID] == {
        "id": GLOBAL_PROJECT_ID,
        "path": None,
        "name": "Global",
        "owner": None,
        "source_id": None,
        "tags": {},
        "item_count": 1,
    }
    # A discovered project carries the v0.3 fields, with its tags. No parent, no mode.
    # Its item_count comes from the Qdrant facet (2), not from its rag_state row.
    assert by_id["proj-ragnart"] == {
        "id": "proj-ragnart",
        "path": OWNER_A_RAGNART,
        "name": "RAGNART",
        "owner": "owner-a",
        "source_id": SOURCE_ID_NAS,
        "tags": {"kind": "code", "lang": "python"},
        "item_count": 2,
    }


@pytest.fixture
def shared_owner_configured(ragnart_config):
    """Name shared as the registry's shared owner (shared.owner), as a registry with a shared block does."""
    write_test_config(ragnart_config, {"shared": {"owner": "shared", "nfs_roots": []}})


def test_projects_endpoint_filters_by_user(seeded, served, shared_owner_configured):
    with authed_client(service.app) as client:
        response = client.get("/v1/projects", params={"user": "owner-a"})

    ids = [p["id"] for p in response.json()["projects"]]
    # owner-a's own projects and shared are listed; owner-b's is not. Global is always listed.
    assert ids == [GLOBAL_PROJECT_ID, "proj-other", "proj-ragnart", "proj-shared"]


def test_projects_endpoint_global_is_listed_for_a_user_with_no_projects(seeded, served, shared_owner_configured):
    with authed_client(service.app) as client:
        response = client.get("/v1/projects", params={"user": "nobody"})

    # Only the global row and shared projects are visible to an unknown user.
    ids = [p["id"] for p in response.json()["projects"]]
    assert ids == [GLOBAL_PROJECT_ID, "proj-shared"]


def test_projects_endpoint_without_a_shared_owner_lists_the_users_own_projects_only(seeded, served):
    # The test configuration has no shared block: no owner is visible to every user.
    with authed_client(service.app) as client:
        response = client.get("/v1/projects", params={"user": "owner-a"})

    ids = [p["id"] for p in response.json()["projects"]]
    assert ids == [GLOBAL_PROJECT_ID, "proj-other", "proj-ragnart"]


def test_projects_endpoint_includes_item_count(seeded, served):
    with authed_client(service.app) as client:
        projects = client.get("/v1/projects").json()["projects"]

    counts = {p["id"]: p["item_count"] for p in projects}
    # Notebooks: distinct source_path values with a point count above zero, from Qdrant.
    #   proj-ragnart: 2 (the zero-count old.md is not counted; the rag_state row says 1).
    #   proj-owner-b: 2 (the rag_state row says 1).
    # Global: the one completed rag_state row. The pending file is not counted.
    assert counts == {
        GLOBAL_PROJECT_ID: 1,
        "proj-owner-b": 2,
        "proj-other": 0,
        "proj-ragnart": 2,
        "proj-shared": 0,
    }


def test_notebook_facet_is_scoped_to_project_and_source_path(seeded, served):
    with authed_client(service.app) as client:
        client.get("/v1/projects")

    # Every notebook gets one facet call; the global row never asks Qdrant.
    calls = served.facet.call_args_list
    asked_for = {c.kwargs["facet_filter"].must[0].match.value for c in calls}
    assert asked_for == {"proj-owner-b", "proj-other", "proj-ragnart", "proj-shared"}

    for call in calls:
        # The collection the search uses, the item key field, and a project_id filter.
        assert call.kwargs["collection_name"] == TEST_ALIAS
        assert call.kwargs["key"] == FIELD_SOURCE_PATH
        assert call.kwargs["facet_filter"].must[0].key == FIELD_PROJECT_ID
        assert call.kwargs["exact"] is True
        assert call.kwargs["limit"] == service._ITEM_COUNT_FACET_LIMIT
        assert call.kwargs["timeout"] == service._ITEM_COUNT_TIMEOUT_S


def test_global_count_comes_from_the_queue_even_when_qdrant_holds_global_points(seeded, served):
    # Even if Qdrant had points under project_id 'global', the global row keeps the queue count.
    served.facet.side_effect = _facet_answers({**NOTEBOOK_HITS, GLOBAL_PROJECT_ID: [("/x.md", 9)]})
    with authed_client(service.app) as client:
        projects = client.get("/v1/projects").json()["projects"]

    by_id = {p["id"]: p for p in projects}
    assert by_id[GLOBAL_PROJECT_ID]["item_count"] == 1


@pytest.mark.parametrize(
    "error",
    [
        # Transport failure or timeout: qdrant_client wraps both in this class.
        ResponseHandlingException(OSError("connection refused")),
        # Qdrant answered with an HTTP error.
        UnexpectedResponse(
            status_code=503,
            reason_phrase="Service Unavailable",
            content=b"",
            headers=httpx.Headers(),
        ),
    ],
    ids=["transport-or-timeout", "http-error"],
)
def test_qdrant_facet_failure_gives_null_notebook_counts_and_200(seeded, served, caplog, error):
    served.facet.side_effect = error
    with caplog.at_level(logging.WARNING, logger="ragnart"):
        with authed_client(service.app) as client:
            response = client.get("/v1/projects")

    # The listing still answers 200. Notebook counts are unknown, the global count is unchanged.
    assert response.status_code == 200
    by_id = {p["id"]: p for p in response.json()["projects"]}
    assert by_id["proj-ragnart"]["item_count"] is None
    assert by_id["proj-owner-b"]["item_count"] is None
    assert by_id["proj-other"]["item_count"] is None
    assert by_id["proj-shared"]["item_count"] is None
    assert by_id[GLOBAL_PROJECT_ID]["item_count"] == 1
    assert any("item_count is null" in record.getMessage() for record in caplog.records)


def test_projects_endpoint_filters_by_user_with_counts(seeded, served, shared_owner_configured):
    # The owner filter still decides which notebooks are listed, and those listed get facet counts.
    with authed_client(service.app) as client:
        projects = client.get("/v1/projects", params={"user": "owner-b"}).json()["projects"]

    counts = {p["id"]: p["item_count"] for p in projects}
    assert counts == {GLOBAL_PROJECT_ID: 1, "proj-owner-b": 2, "proj-shared": 0}


def test_projects_endpoint_returns_503_when_store_is_missing(seeded, served, monkeypatch):
    def unavailable(config, registry_name):
        raise FatalError("cannot open store read-only")

    monkeypatch.setattr(service, "open_store_read_only", unavailable)
    with authed_client(service.app) as client:
        response = client.get("/v1/projects")

    assert response.status_code == 503
    assert response.json() == {"detail": "Store unavailable"}


def test_projects_endpoint_returns_503_when_queue_is_missing(seeded, served, monkeypatch):
    # The global count comes from the queue, so a missing queue still answers 503.
    def unavailable(config, registry_name):
        raise FatalError("cannot open queue database read-only")

    monkeypatch.setattr(service, "open_queue_read_only", unavailable)
    with authed_client(service.app) as client:
        response = client.get("/v1/projects")

    assert response.status_code == 503
    assert response.json() == {"detail": "Queue database unavailable"}
