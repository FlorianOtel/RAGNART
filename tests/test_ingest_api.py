"""
Tests for ragnart/ingest_api.py: the auth gate, the writes (intake rows and spool files), the
key and connector rules, the status and items reads, info, and the refused project publish.

Everything runs against tmp files and a mocked Qdrant client. The store is a real
StoreDB in tmp_path; the configuration is a tmp file that RAGNART_CONFIG names (see tests/conftest.py).
No live database, no Qdrant server and no service is touched.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import yaml
from fastapi.testclient import TestClient
from qdrant_client.models import FieldCondition

import ragnart.ingest_api as ingest_api
from conftest import answer_alias, write_test_config
from ragnart.config import load_config, store_db_path
from ragnart.store import StoreDB
from ragnart.schema import (
    CURRENT_PIPELINE_VERSION,
    FILE_TYPES,
    SOURCE_ID_NAS,
    SOURCE_ID_OPENCODE_K11,
    URL_TARGET_TYPES,
)

# Secrets used by the seeded sources. The store stores only their hashes.
MBP_SECRET = "mbp-secret-for-tests"
CLAUDE_SECRET = "claude-secret-for-tests"
REGISTRY_SECRET = "registry-secret-for-tests"
NAS_SECRET = "nas-secret-for-tests"
OPENCODE_SECRET = "opencode-secret-for-tests"
# A secret the registry does not know. It must be refused with 401.
WRONG = "not-a-secret-the-registry-knows"

# The owners configured in the tmp ragnart.yaml: one per-user owner and the shared owner.
CONFIGURED_OWNER = "owner-a"
SHARED_OWNER = "shared"

# A project that exists in the seeded store.
PROJECT_ID = "proj-1"

# A text-like size cap small enough to exceed in a test.
TEXT_CAP_BYTES = 1000


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _auth(secret: str) -> dict:
    return {"Authorization": f"Bearer {secret}"}


@pytest.fixture
def config(ragnart_config) -> dict:
    """Give the tmp fixture configuration the owners and admission caps the API reads. Returns those values."""
    cfg = {
        "rag": {
            "admission": {
                "max_text_file_size_bytes": TEXT_CAP_BYTES,
                "max_chunks_per_item": 5000,
                "fffd_ratio_threshold": 0.005,
            },
            "scanner": {"include_extensions": [".md", ".pdf"]},
        },
        # A placeholder user key. The test config names no real account.
        "users": {
            "example-user": {"owner": CONFIGURED_OWNER, "nfs_roots": ["/srv/nas/owner-a"]},
        },
        "shared": {"owner": SHARED_OWNER, "nfs_roots": ["/srv/nas/shared"]},
    }
    write_test_config(ragnart_config, cfg)
    # Return the whole configuration as the API will load it, so db_base_path and the required keys are there too.
    return load_config()


@pytest.fixture
def seeded(config):
    """
    A store with the sources and the project the tests submit against.

    MBP is a filesystem source with a fixed owner, claude-MBP a claude_code source with a fixed owner.
    'legacy-src' is a registry-kind source that holds a secret hash: the kind no longer decides who may submit,
    so it authenticates like any other source that holds a secret.
    nas (filesystem, no fixed owner) and opencode-k11 (opencode, no fixed owner) are the seeded registry
    sources, given a secret hash the way a rotation would give it one.
    proj-1 is a project in the store, so an upsert may attach to it.
    """
    store = StoreDB(store_db_path(config))
    store.register_source("MBP", "filesystem", "endpoint", "owner-a", _sha256(MBP_SECRET))
    store.register_source("claude-MBP", "claude_code", "endpoint", "owner-a", _sha256(CLAUDE_SECRET))
    store.register_source("legacy-src", "filesystem", "registry", None, _sha256(REGISTRY_SECRET))
    store.set_secret_hash(SOURCE_ID_NAS, _sha256(NAS_SECRET))
    store.set_secret_hash(SOURCE_ID_OPENCODE_K11, _sha256(OPENCODE_SECRET))
    store.upsert_project(PROJECT_ID, "/srv/nas/owner-a/proj", "My Project", "owner-a", SOURCE_ID_NAS)
    store.close()
    return config


@pytest.fixture
def qdrant(monkeypatch) -> MagicMock:
    """A mocked Qdrant client. get_client() in the API returns it, so no server is reached."""
    client = answer_alias(MagicMock(name="qdrant_client"))
    monkeypatch.setattr(ingest_api, "get_client", lambda url, timeout=60: client)
    return client


@pytest.fixture
def api(seeded, qdrant):
    """A TestClient whose lifespan has run: the store is open and the spool directory exists."""
    with TestClient(ingest_api.app) as client:
        yield client


def _store(config) -> StoreDB:
    """Open the same store file read-only, to inspect what a request wrote."""
    return StoreDB(store_db_path(config), read_only=True)


def _spool_dir(config) -> Path:
    """The spool directory, as the API lays it out under db_base_path."""
    return Path(config["db_base_path"]) / "spool"


def _spool_files(config) -> list:
    spool = _spool_dir(config)
    return sorted(spool.iterdir()) if spool.exists() else []


def _change_metadata_rows(config, source_id: str) -> list[dict]:
    """The change_metadata intake rows of one source. A refused request leaves none."""
    store = _store(config)
    try:
        return [row for row in store.intake_for_source(source_id) if row["kind"] == "change_metadata"]
    finally:
        store.close()


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------

def test_bytes_upsert_is_accepted_and_spooled(api, config):
    """A valid bytes upsert returns 202, records a received row and spools the bytes."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"hello world", "text/markdown")},
        data={"key": "/Users/owner-a/src-a/a.md", "file_type": "md"},
    )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "received"
    request_id = body["request_id"]

    spool_file = _spool_dir(config) / request_id
    assert spool_file.read_bytes() == b"hello world"

    store = _store(config)
    try:
        row = store.intake_by_id(request_id)
    finally:
        store.close()
    assert row["status"] == "received"
    assert row["kind"] == "upsert"
    assert row["source_id"] == "MBP"
    assert row["key"] == "/Users/owner-a/src-a/a.md"
    assert row["file_type"] == "md"
    assert row["spool_path"] == str(spool_file)


def test_bytes_upsert_metadata_is_stored_when_allowed(api, config):
    """Upsert metadata with an allowed chat field is stored on the intake row."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/Users/owner-a/src-a/a.md", "file_type": "md", "metadata": json.dumps({"project": "p"})},
    )

    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["metadata"] == {"project": "p"}


def test_text_upsert_is_stored_inline_with_metadata(api, config):
    """A claude_code text upsert stores the text and its metadata on the row. No spool file is made."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(CLAUDE_SECRET),
        json={
            "key": "claude-session://abc-123",
            "text": "the session text",
            "metadata": {"session_id": "abc-123", "project": "demo"},
        },
    )

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["source_id"] == "claude-MBP"
    assert row["kind"] == "upsert"
    assert row["text"] == "the session text"
    assert row["metadata"] == {"session_id": "abc-123", "project": "demo"}
    assert row["spool_path"] is None
    assert _spool_files(config) == []


def test_delete_change_key_and_change_metadata_return_202(api, config):
    """The three other writes each record one row of their kind and return 202."""
    delete = api.post("/v1/delete", headers=_auth(MBP_SECRET), json={"key": "/Users/owner-a/src-a/a.md"})
    rename = api.post(
        "/v1/change-key",
        headers=_auth(MBP_SECRET),
        json={"key": "/Users/owner-a/src-a/a.md", "new_key": "/Users/owner-a/src-a/b.md"},
    )
    # nas has no fixed owner, so it is the source that may name an owner in a change_metadata.
    owner = api.post(
        "/v1/change-metadata",
        headers=_auth(NAS_SECRET),
        json={"key": "/srv/nas/owner-a/b.md", "metadata": {"owner": CONFIGURED_OWNER}},
    )

    assert [delete.status_code, rename.status_code, owner.status_code] == [202, 202, 202]
    store = _store(config)
    try:
        kinds = [store.intake_by_id(r.json()["request_id"])["kind"] for r in (delete, rename, owner)]
    finally:
        store.close()
    assert kinds == ["delete", "change_key", "change_metadata"]


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("header", [None, {"Authorization": "Bearer wrong-secret"},
                                    {"Authorization": "Basic bWJwOnNlY3JldA=="},
                                    {"Authorization": "Bearer "}])
def test_wrong_or_absent_token_is_401(api, header):
    """A missing, wrong or malformed token is refused with 401 on every route."""
    headers = header or {}
    assert api.get("/v1/info", headers=headers).status_code == 401
    assert api.post("/v1/delete", headers=headers, json={"key": "/a"}).status_code == 401


def test_401_names_the_bearer_scheme(api):
    """The 401 carries WWW-Authenticate: Bearer, as HTTP asks."""
    response = api.get("/v1/info")
    assert response.headers["www-authenticate"] == "Bearer"


def test_a_source_with_a_secret_authenticates_whatever_its_kind(api):
    """A registry-kind source that holds a secret hash authenticates: the kind no longer gates the auth gate."""
    assert api.get("/v1/info", headers=_auth(REGISTRY_SECRET)).status_code == 200


def test_the_seeded_registry_sources_authenticate_once_they_hold_a_secret(api):
    """nas and opencode-k11 were given a secret hash, so their secrets authenticate; the wrong one does not."""
    assert api.get("/v1/info", headers=_auth(NAS_SECRET)).status_code == 200
    assert api.get("/v1/info", headers=_auth(OPENCODE_SECRET)).status_code == 200
    assert api.get("/v1/info", headers=_auth(MBP_SECRET + "x")).status_code == 401


def test_body_cannot_name_a_source(api, config):
    """A source id in the body is ignored: the request is recorded under the authenticated source."""
    response = api.post(
        "/v1/delete",
        headers=_auth(MBP_SECRET),
        json={"key": "/Users/owner-a/src-a/a.md", "source_id": "claude-MBP"},
    )
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["source_id"] == "MBP"


# ---------------------------------------------------------------------------
# Admission pre-check, connector and key rules
# ---------------------------------------------------------------------------

def test_oversize_text_like_upload_is_413_and_not_spooled(api, config):
    """A text-like upload above the cap is refused with 413, and no spool file is left."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("big.md", b"a" * (TEXT_CAP_BYTES + 1), "text/markdown")},
        data={"key": "/Users/owner-a/src-a/big.md", "file_type": "md"},
    )

    assert response.status_code == 413
    assert _spool_files(config) == []


def test_oversize_docling_upload_is_not_capped_here(api, config):
    """A PDF above the text cap is not text-like, so it is spooled: the worker checks it, not the API."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("big.pdf", b"%PDF" + b"a" * TEXT_CAP_BYTES, "application/pdf")},
        data={"key": "/Users/owner-a/src-a/big.pdf", "file_type": "pdf"},
    )
    assert response.status_code == 202
    assert len(_spool_files(config)) == 1


@pytest.mark.parametrize("file_type, stored", [("md", "md"), (".MD", "md"), ("PDF", "pdf")])
def test_file_type_is_canonicalised_and_stored(api, config, file_type, stored):
    """F2: a type in the include list is accepted in any case, with or without a dot, and stored canonically."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.x", b"x", "application/octet-stream")},
        data={"key": "/Users/owner-a/src-a/a.x", "file_type": file_type},
    )

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["file_type"] == stored


@pytest.mark.parametrize("file_type", ["exe", "txt", "", "md/../../x", "."])
def test_file_type_outside_include_extensions_is_422_and_not_spooled(api, config, file_type):
    """F2: a type the registry does not ingest is refused with 422 before anything is spooled."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.x", b"x", "application/octet-stream")},
        data={"key": "/Users/owner-a/src-a/a.x", "file_type": file_type},
    )

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_bytes_upsert_stores_modified_at_in_utc(api, config):
    """F1: a bytes upsert's modified_at is stored as an ISO-8601 UTC string, converted from its own offset."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/Users/owner-a/src-a/a.md", "file_type": "md", "modified_at": "2023-11-14T23:13:20+01:00"},
    )

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["modified_at"] == "2023-11-14T22:13:20+00:00"


def test_text_upsert_stores_modified_at(api, config):
    """F1: a text upsert carries modified_at in its JSON body, stored the same way."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(CLAUDE_SECRET),
        json={"key": "claude-session://abc-123", "text": "t", "modified_at": "2023-11-14T22:13:20Z"},
    )

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["modified_at"] == "2023-11-14T22:13:20+00:00"


# An empty multipart form field is read as absent by Starlette, so "" is not listed for the bytes route.
@pytest.mark.parametrize("value", ["yesterday", "2023-11-14T22:13:20", "2023-13-45T00:00:00+00:00"])
def test_malformed_or_naive_modified_at_is_422_and_not_spooled(api, config, value):
    """F1: modified_at must be ISO-8601 with a UTC offset. Anything else is refused with 422, nothing spooled."""
    bytes_response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/Users/owner-a/src-a/a.md", "file_type": "md", "modified_at": value},
    )
    text_response = api.post(
        "/v1/upsert/text",
        headers=_auth(CLAUDE_SECRET),
        json={"key": "claude-session://abc-123", "text": "t", "modified_at": value},
    )

    assert bytes_response.status_code == 422
    assert text_response.status_code == 422
    assert _spool_files(config) == []


def test_change_key_from_claude_source_is_422_and_records_nothing(api, config):
    """F4: sessions are keyed by id and never move, so a claude_code change_key is refused."""
    response = api.post(
        "/v1/change-key",
        headers=_auth(CLAUDE_SECRET),
        json={"key": "claude-session://abc", "new_key": "claude-session://def"},
    )

    assert response.status_code == 422
    assert "never move" in response.json()["detail"]
    store = _store(config)
    try:
        count = store._conn.execute("SELECT COUNT(*) FROM intake").fetchone()[0]
    finally:
        store.close()
    assert count == 0


def test_text_upsert_from_filesystem_source_is_422(api):
    """A filesystem source sends bytes, so a text upsert from it is a connector mismatch."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(MBP_SECRET),
        json={"key": "/Users/owner-a/src-a/a.md", "text": "x"},
    )
    assert response.status_code == 422


def test_bytes_upsert_from_claude_source_is_422(api):
    """A claude_code source sends sessions as text, so a bytes upsert from it is a connector mismatch."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(CLAUDE_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "claude-session://abc", "file_type": "md"},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("path, secret, body", [
    # A filesystem key must be absolute.
    ("/v1/delete", MBP_SECRET, {"key": "relative/a.md"}),
    # A claude_code key must carry the session prefix.
    ("/v1/upsert/text", CLAUDE_SECRET, {"key": "/abs/path.md", "text": "x"}),
    # change-key checks the new key as well as the old one.
    ("/v1/change-key", MBP_SECRET, {"key": "/Users/owner-a/src-a/a.md", "new_key": "claude-session://x"}),
    # change-metadata checks its key too.
    ("/v1/change-metadata", MBP_SECRET, {"key": "x", "metadata": {"owner": "owner-b"}}),
])
def test_key_outside_source_namespace_is_422(api, path, secret, body):
    """A key outside the source's namespace is refused with 422."""
    assert api.post(path, headers=_auth(secret), json=body).status_code == 422


def test_bytes_upsert_with_relative_key_is_422(api, config):
    """A bytes upsert from a filesystem source needs an absolute key; nothing is spooled."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "a.md", "file_type": "md"},
    )
    assert response.status_code == 422
    assert _spool_files(config) == []


def test_change_metadata_with_non_owner_field_is_422(api):
    """Only owner and project_id may change. Any other field, alone or beside owner, is refused."""
    url = "/v1/change-metadata"
    key = "/srv/nas/owner-a/a.md"
    assert api.post(url, headers=_auth(NAS_SECRET),
                    json={"key": key, "metadata": {"owner": CONFIGURED_OWNER}}).status_code == 202
    assert api.post(url, headers=_auth(NAS_SECRET),
                    json={"key": key, "metadata": {"owner": CONFIGURED_OWNER, "tag": "x"}}).status_code == 422
    key = "/Users/owner-a/src-a/a.md"
    assert api.post(url, headers=_auth(MBP_SECRET),
                    json={"key": key, "metadata": {"tag": "x"}}).status_code == 422


def test_upsert_metadata_outside_chat_fields_is_422(api):
    """Upsert metadata cannot set a field the registry owns, such as source_id, because the worker spreads it into points."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(CLAUDE_SECRET),
        json={"key": "claude-session://abc", "text": "x", "metadata": {"source_id": "nas"}},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------

def test_status_of_own_request_is_200_and_another_sources_is_404(api):
    """A source reads its own request's status. Another source's request, or an unknown id, is 404."""
    posted = api.post("/v1/delete", headers=_auth(MBP_SECRET), json={"key": "/Users/owner-a/src-a/a.md"})
    request_id = posted.json()["request_id"]

    own = api.get(f"/v1/status/{request_id}", headers=_auth(MBP_SECRET))
    assert own.status_code == 200
    assert set(own.json()) == set(ingest_api.STATUS_FIELDS)
    assert own.json()["status"] == "received"
    assert own.json()["kind"] == "delete"

    assert api.get(f"/v1/status/{request_id}", headers=_auth(CLAUDE_SECRET)).status_code == 404
    assert api.get("/v1/status/does-not-exist", headers=_auth(MBP_SECRET)).status_code == 404


# ---------------------------------------------------------------------------
# Items: derived live from Qdrant
# ---------------------------------------------------------------------------

def _point(source_path: str, content_hash: str, pipeline_version: str = "p1", **fields) -> SimpleNamespace:
    """
    A Qdrant point as scroll() returns it, with only the payload this endpoint reads.

    The item fields (owner, project_id, source_type, file_type) are optional keyword arguments, so a point
    can be given them or left without them, as an older point is.
    """
    payload = {
        "source_path": source_path,
        "content_hash": content_hash,
        "pipeline_version": pipeline_version,
    }
    payload.update(fields)
    return SimpleNamespace(payload=payload)


def test_items_groups_only_this_sources_points(api, qdrant):
    """Points are grouped by source_path, and the scroll filter carries the authenticated source id."""
    fields = {"owner": "owner-a", "project_id": "global", "source_type": "file", "file_type": "md"}
    qdrant.scroll.side_effect = [
        ([_point("/Users/owner-a/src-a/a.md", "h1", **fields), _point("/Users/owner-a/src-a/a.md", "h1", **fields)], "page-2"),
        ([_point("/Users/owner-a/src-a/b.md", "h2", **fields)], None),
    ]

    response = api.get("/v1/items", headers=_auth(MBP_SECRET))

    assert response.status_code == 200
    assert response.json() == {"items": [
        {"key": "/Users/owner-a/src-a/a.md", "chunk_count": 2, "content_hash": "h1", "pipeline_version": "p1",
         "owner": "owner-a", "project_id": "global", "source_type": "file", "file_type": "md", "inconsistent": []},
        {"key": "/Users/owner-a/src-a/b.md", "chunk_count": 1, "content_hash": "h2", "pipeline_version": "p1",
         "owner": "owner-a", "project_id": "global", "source_type": "file", "file_type": "md", "inconsistent": []},
    ]}

    # Every page is filtered on this source's id, and no vectors are read.
    assert qdrant.scroll.call_count == 2
    for call in qdrant.scroll.call_args_list:
        scroll_filter = call.kwargs["scroll_filter"]
        (condition,) = scroll_filter.must
        assert isinstance(condition, FieldCondition)
        assert condition.key == "source_id"
        assert condition.match.value == "MBP"
        assert call.kwargs["with_vectors"] is False


def test_items_read_the_item_fields_and_no_others(api, qdrant):
    """The scroll selects the item fields (owner, project, types) beside the three it always read, and no vectors."""
    qdrant.scroll.return_value = ([], None)

    api.get("/v1/items", headers=_auth(MBP_SECRET))

    selected = qdrant.scroll.call_args.kwargs["with_payload"]
    assert set(selected) == {
        "source_path", "content_hash", "pipeline_version", "owner", "project_id", "source_type", "file_type",
    }


def test_items_points_that_disagree_keep_the_first_value_and_name_the_field(api, qdrant):
    """When a later point of an item carries another owner, the first point's owner stays and 'owner' is flagged."""
    qdrant.scroll.return_value = ([
        _point("/Users/owner-a/src-a/a.md", "h1", owner="owner-a", project_id="global"),
        _point("/Users/owner-a/src-a/a.md", "h1", owner="owner-b", project_id="global"),
    ], None)

    items = api.get("/v1/items", headers=_auth(MBP_SECRET)).json()["items"]

    assert items == [{
        "key": "/Users/owner-a/src-a/a.md", "chunk_count": 2, "content_hash": "h1", "pipeline_version": "p1",
        "owner": "owner-a", "project_id": "global", "source_type": None, "file_type": None,
        "inconsistent": ["owner"],
    }]


# ---------------------------------------------------------------------------
# Info and projects
# ---------------------------------------------------------------------------

def test_info_echoes_config(api):
    """Info reports the pipeline version, the include list and the admission limits from ragnart.yaml."""
    response = api.get("/v1/info", headers=_auth(MBP_SECRET))

    assert response.status_code == 200
    assert response.json() == {
        "pipeline_version": CURRENT_PIPELINE_VERSION,
        "accepted_file_types": [".md", ".pdf"],
        "capability_file_types": sorted(FILE_TYPES),
        "capability_text_open_ended": True,
        "admission": {
            "max_text_file_size_bytes": TEXT_CAP_BYTES,
            "max_chunks_per_item": 5000,
            "fffd_ratio_threshold": 0.005,
        },
    }


def test_info_reports_capability_file_types_distinct_from_accepted(api):
    """
    /v1/info reports the registry's intake policy (accepted_file_types, from the configuration) and, as a separate field,
    the capability: every type the core parses, incl. jsonl and url, and that any other extension is read as text.
    The fixture's policy is narrower than the capability, so the two lists differ.
    """
    body = api.get("/v1/info", headers=_auth(MBP_SECRET)).json()

    assert body["accepted_file_types"] == [".md", ".pdf"]
    assert body["capability_file_types"] == sorted(FILE_TYPES)
    assert {"jsonl", "url"} <= set(body["capability_file_types"])
    assert "url" not in URL_TARGET_TYPES
    assert set(body["accepted_file_types"]) <= {"." + t for t in body["capability_file_types"]}
    assert body["capability_text_open_ended"] is True


def test_project_publish_is_refused_and_logged(api, caplog):
    """A project publish from a non-nas source is 409 with a reason, and logged at WARNING with the source and the project."""
    with caplog.at_level("WARNING", logger="ragnart.ingest_api"):
        response = api.post(
            "/v1/projects",
            headers=_auth(MBP_SECRET),
            json={"id": "fresh-proj", "name": "My Project", "path": "/Users/owner-a/src-a/proj"},
        )

    assert response.status_code == 409
    body = response.json()
    assert body["refused"] is True
    assert body["reason"] == (
        "project records from MBP are not supported yet: "
        "project support is built for the NAS ingestion only (v0.4)"
    )
    warnings = [r for r in caplog.records if r.levelname == "WARNING"]
    assert any("MBP" in r.getMessage() and "fresh-proj" in r.getMessage() and "My Project" in r.getMessage()
               for r in warnings)


# ---------------------------------------------------------------------------
# Projects (session B2): publish and remove write the store synchronously
# ---------------------------------------------------------------------------

def _seed_project(config, project_id: str, home: str | None, owner: str | None = CONFIGURED_OWNER) -> None:
    """Write one project row into the tmp store, homed on `home`, with one tag."""
    store = StoreDB(store_db_path(config))
    try:
        store.upsert_project(project_id, f"/srv/nas/owner-a/{project_id}", project_id, owner, home)
        store.replace_project_tags(project_id, {"kind": "seed"})
    finally:
        store.close()


def _publish_body(**overrides) -> dict:
    """A nas project publish, as the NAS side sends it: the marker's fields, its owner and its tags."""
    body = {
        "id": "marker-proj",
        "name": "Marker Project",
        "path": "/srv/nas/owner-a/marker-proj",
        "owner": CONFIGURED_OWNER,
        "tags": {"kind": "repo", "area": "home"},
    }
    body.update(overrides)
    return body


def test_nas_publish_writes_the_project_row_and_its_tags(api, config):
    """A publish from nas writes the row (home nas, the checked owner, path, name) and replaces the tags."""
    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body())

    assert response.status_code == 200
    assert response.json() == {"published": True, "id": "marker-proj"}
    store = _store(config)
    try:
        project = next(p for p in store.list_projects() if p["id"] == "marker-proj")
        assert project == {
            "id": "marker-proj",
            "path": "/srv/nas/owner-a/marker-proj",
            "name": "Marker Project",
            "owner": CONFIGURED_OWNER,
            "home_source_id": SOURCE_ID_NAS,
            "missing_since": None,
        }
        assert store.project_tags("marker-proj") == {"kind": "repo", "area": "home"}
    finally:
        store.close()


def test_nas_republish_updates_the_row_and_replaces_the_tags(api, config):
    """Publishing the same project again updates it: a tag that is no longer sent is removed."""
    api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body())

    response = api.post(
        "/v1/projects", headers=_auth(NAS_SECRET),
        json=_publish_body(name="Renamed", tags={"kind": "docs"}),
    )

    assert response.status_code == 200
    store = _store(config)
    try:
        project = next(p for p in store.list_projects() if p["id"] == "marker-proj")
        assert project["name"] == "Renamed"
        assert store.project_tags("marker-proj") == {"kind": "docs"}
    finally:
        store.close()


def test_nas_publish_without_an_owner_is_refused_with_422(api, config):
    """nas has no fixed owner, so a publish must name one. Without it, 422 and nothing is written."""
    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body(owner=None))

    assert response.status_code == 422
    store = _store(config)
    try:
        assert all(p["id"] != "marker-proj" for p in store.list_projects())
    finally:
        store.close()


def test_nas_publish_with_an_unconfigured_owner_is_refused_with_422(api, config):
    """The project owner must be a name ragnart.yaml configures, as for an item."""
    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body(owner="mallory"))

    assert response.status_code == 422
    assert "not configured" in response.json()["detail"]


def test_publish_of_the_reserved_global_id_is_refused_with_422(api, config):
    """'global' is the reserved project; no source may publish it."""
    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body(id="global"))

    assert response.status_code == 422
    store = _store(config)
    try:
        assert store.project_tags("global") == {}
    finally:
        store.close()


def test_publish_with_a_non_string_tag_is_refused_with_422(api):
    """Tags are a map of string to string; a number is refused by the request check."""
    response = api.post(
        "/v1/projects", headers=_auth(NAS_SECRET),
        json=_publish_body(tags={"priority": 3}),
    )

    assert response.status_code == 422


def test_publish_of_a_project_homed_on_another_source_is_refused_with_409(api, config):
    """D21: a project id homed on MBP cannot be taken over by nas. The row and its tags are unchanged."""
    _seed_project(config, "mbp-proj", home="MBP", owner=CONFIGURED_OWNER)

    response = api.post(
        "/v1/projects", headers=_auth(NAS_SECRET),
        json=_publish_body(id="mbp-proj", name="Hijack", tags={"kind": "stolen"}),
    )

    assert response.status_code == 409
    body = response.json()
    assert body["refused"] is True
    assert body["reason"] == "project mbp-proj (mbp-proj) is homed on MBP; a project has one home (D21)"
    store = _store(config)
    try:
        project = next(p for p in store.list_projects() if p["id"] == "mbp-proj")
        assert project["name"] == "mbp-proj"
        assert project["home_source_id"] == "MBP"
        assert store.project_tags("mbp-proj") == {"kind": "seed"}
    finally:
        store.close()


def test_home_comparison_is_case_insensitive(api, config):
    """A project homed as 'NAS' is the nas source's own: the D21 compare ignores case, so the republish is accepted."""
    _seed_project(config, "upper-proj", home="NAS", owner=CONFIGURED_OWNER)

    response = api.post(
        "/v1/projects", headers=_auth(NAS_SECRET),
        json=_publish_body(id="upper-proj", name="Same Source", path="/srv/nas/owner-a/upper-proj"),
    )

    assert response.status_code == 200


def test_a_copied_marker_homed_on_nas_published_by_mbp_gets_the_d21_reason(api, config):
    """D21 is checked before project support: MBP publishing nas's project id is refused as homed elsewhere."""
    response = api.post(
        "/v1/projects", headers=_auth(MBP_SECRET),
        json=_publish_body(id=PROJECT_ID, owner=None),
    )

    assert response.status_code == 409
    reason = response.json()["reason"]
    assert "is homed on nas; a project has one home (D21)" in reason
    assert "not supported yet" not in reason


def test_a_new_project_id_from_mbp_gets_the_not_supported_yet_reason(api):
    """A project id no one homes, published by MBP, is refused for want of project support, not by D21."""
    response = api.post("/v1/projects", headers=_auth(MBP_SECRET), json=_publish_body(id="brand-new", owner=None))

    assert response.status_code == 409
    reason = response.json()["reason"]
    assert reason.startswith("project records from MBP are not supported yet")
    assert "D21" not in reason


def test_a_source_without_project_support_writes_nothing_to_the_store(api, config):
    """MBP has no project support built: its publish is refused with 409 and the store gets no row."""
    api.post("/v1/projects", headers=_auth(MBP_SECRET), json=_publish_body(id="from-mbp", owner=None))

    store = _store(config)
    try:
        assert all(p["id"] != "from-mbp" for p in store.list_projects())
    finally:
        store.close()


def test_fixed_owner_supported_source_refuses_an_owner_in_the_publish(api, config):
    """A source with project support and a fixed owner may not name one: the same rule as an upsert (_checked_owner)."""
    # nas is made to have a fixed owner for this test only: the owner rule reads the store row.
    raw = sqlite3.connect(store_db_path(config))
    raw.execute("UPDATE sources SET owner = ? WHERE id = ?", (CONFIGURED_OWNER, SOURCE_ID_NAS))
    raw.commit()
    raw.close()

    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body())

    assert response.status_code == 422
    assert "fixed owner" in response.json()["detail"]


def test_nas_removes_a_project_it_homes(api, config):
    """remove deletes the project row and its tags, for a project homed on the calling source."""
    response = api.post("/v1/projects/remove", headers=_auth(NAS_SECRET), json={"id": PROJECT_ID})

    assert response.status_code == 200
    assert response.json() == {"removed": True, "id": PROJECT_ID}
    store = _store(config)
    try:
        assert all(p["id"] != PROJECT_ID for p in store.list_projects())
    finally:
        store.close()


def test_remove_of_an_unknown_project_is_404(api):
    """A project the store does not hold answers 404."""
    response = api.post("/v1/projects/remove", headers=_auth(NAS_SECRET), json={"id": "no-such-project"})

    assert response.status_code == 404


def test_remove_of_a_project_homed_elsewhere_is_409_and_keeps_it(api, config):
    """Only the homing source may remove a project. Another source's request is refused and nothing is deleted."""
    _seed_project(config, "mbp-proj", home="MBP")

    response = api.post("/v1/projects/remove", headers=_auth(NAS_SECRET), json={"id": "mbp-proj"})

    assert response.status_code == 409
    assert response.json()["refused"] is True
    store = _store(config)
    try:
        assert any(p["id"] == "mbp-proj" for p in store.list_projects())
    finally:
        store.close()


def test_remove_from_a_source_without_project_support_is_409(api, config):
    """MBP has no project support built, so its remove is refused (here by D21: the project is nas's)."""
    response = api.post("/v1/projects/remove", headers=_auth(MBP_SECRET), json={"id": PROJECT_ID})

    assert response.status_code == 409
    store = _store(config)
    try:
        assert any(p["id"] == PROJECT_ID for p in store.list_projects())
    finally:
        store.close()


def test_remove_of_the_global_project_is_409(api, config):
    """'global' has no home source, so no source can remove it."""
    response = api.post("/v1/projects/remove", headers=_auth(NAS_SECRET), json={"id": "global"})

    assert response.status_code == 409
    store = _store(config)
    try:
        assert any(p["id"] == "global" for p in store.list_projects())
    finally:
        store.close()


def test_project_routes_refuse_a_wrong_secret(api):
    """The project routes sit behind the same auth gate as every other write."""
    assert api.post("/v1/projects", headers=_auth(WRONG), json=_publish_body()).status_code == 401
    assert api.post("/v1/projects/remove", headers=_auth(WRONG), json={"id": PROJECT_ID}).status_code == 401
    assert api.post("/v1/projects/missing", headers=_auth(WRONG), json={"id": PROJECT_ID}).status_code == 401


def _missing_since(config, project_id: str):
    store = _store(config)
    try:
        return {p["id"]: p for p in store.list_projects()}[project_id]["missing_since"]
    finally:
        store.close()


def test_nas_marks_a_project_missing_once_and_keeps_the_first_time(api, config):
    """missing marks the homed project: missing_since is set to a UTC time, and a second mark keeps the first."""
    response = api.post("/v1/projects/missing", headers=_auth(NAS_SECRET), json={"id": PROJECT_ID})

    assert response.status_code == 200
    assert response.json() == {"missing": True, "id": PROJECT_ID}
    first = _missing_since(config, PROJECT_ID)
    assert first is not None
    assert datetime.fromisoformat(first).tzinfo is not None

    again = api.post("/v1/projects/missing", headers=_auth(NAS_SECRET), json={"id": PROJECT_ID})

    assert again.status_code == 200
    assert _missing_since(config, PROJECT_ID) == first


def test_publish_after_a_missing_mark_clears_it(api, config):
    """A marker found again: the publish that follows clears missing_since (the store upsert)."""
    published = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body())
    assert published.status_code == 200
    marker_id = _publish_body()["id"]
    api.post("/v1/projects/missing", headers=_auth(NAS_SECRET), json={"id": marker_id})
    assert _missing_since(config, marker_id) is not None

    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body())

    assert response.status_code == 200
    assert _missing_since(config, marker_id) is None


def test_missing_mark_of_an_unknown_project_is_404(api):
    response = api.post("/v1/projects/missing", headers=_auth(NAS_SECRET), json={"id": "no-such-project"})

    assert response.status_code == 404


def test_missing_mark_of_a_project_homed_elsewhere_is_409_and_unmarked(api, config):
    """Only the homing source may mark a project missing (D21). The other source's request changes nothing."""
    _seed_project(config, "mbp-proj", home="MBP")

    response = api.post("/v1/projects/missing", headers=_auth(NAS_SECRET), json={"id": "mbp-proj"})

    assert response.status_code == 409
    assert response.json()["refused"] is True
    assert _missing_since(config, "mbp-proj") is None


def test_missing_mark_from_a_source_without_project_support_is_409(api, config):
    response = api.post("/v1/projects/missing", headers=_auth(MBP_SECRET), json={"id": PROJECT_ID})

    assert response.status_code == 409
    assert _missing_since(config, PROJECT_ID) is None


def test_missing_mark_of_the_global_project_is_409(api, config):
    response = api.post("/v1/projects/missing", headers=_auth(NAS_SECRET), json={"id": "global"})

    assert response.status_code == 409
    assert _missing_since(config, "global") is None


# ---------------------------------------------------------------------------
# Text-like notion parity with the ingest pipeline
# ---------------------------------------------------------------------------

def test_text_like_rule_agrees_with_ingest():
    """
    The API's text-like rule matches ragnart/ingest.py is_text_like_path(), which the API cannot import.

    Importing ingest needs docling, which the test environment has. If the sets drift in ingest.py,
    this test fails until ingest_api.py is updated to match.
    """
    import ragnart.ingest as ingest

    # The duplicate sets are gone: the one table (schema.FILE_TYPES) is the only source (D96).
    assert not hasattr(ingest_api, "_DOCLING_FILE_TYPES")
    assert not hasattr(ingest_api, "_NON_TEXT_FILE_TYPES")
    assert ingest._DOCLING_TYPES == {"pdf", "docx", "pptx", "xlsx"}
    for file_type in ["pdf", "docx", "pptx", "xlsx", "ipynb", "jsonl", "url", "md", "txt", "yaml", "py", "sh", "html"]:
        assert ingest_api.is_text_like_file_type(file_type) == ingest.is_text_like_path(f"x.{file_type}"), file_type


# ---------------------------------------------------------------------------
# Connectors: opencode sessions, the route each connector may use
# ---------------------------------------------------------------------------

def test_opencode_text_upsert_is_accepted_under_the_opencode_namespace(api, config):
    """An opencode source sends its sessions as text, keyed 'opencode://...'. The row is recorded under it."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(OPENCODE_SECRET),
        json={"key": "opencode://ses_abc", "text": "the opencode session", "owner": CONFIGURED_OWNER},
    )

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["source_id"] == SOURCE_ID_OPENCODE_K11
    assert row["kind"] == "upsert"
    assert row["key"] == "opencode://ses_abc"
    assert row["text"] == "the opencode session"
    assert row["owner"] == CONFIGURED_OWNER


def test_opencode_key_outside_its_namespace_is_422(api):
    """An opencode source's key must start with 'opencode://'; a claude-session key is refused."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(OPENCODE_SECRET),
        json={"key": "claude-session://abc", "text": "x", "owner": CONFIGURED_OWNER},
    )
    assert response.status_code == 422


def test_opencode_source_cannot_send_bytes(api, config):
    """An opencode source sends text only: a bytes upsert from it is refused and nothing is spooled."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(OPENCODE_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "opencode://ses_abc", "file_type": "md"},
    )
    assert response.status_code == 422
    assert _spool_files(config) == []


def test_filesystem_source_cannot_send_text(api):
    """A filesystem source sends bytes only: a text upsert from NAS is refused."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(NAS_SECRET),
        json={"key": "/srv/nas/owner-a/a.md", "text": "x", "owner": CONFIGURED_OWNER},
    )
    assert response.status_code == 422


def test_opencode_session_cannot_change_key(api, config):
    """An opencode session is keyed by its id and never moves: a change_key from it is refused, nothing recorded."""
    response = api.post(
        "/v1/change-key",
        headers=_auth(OPENCODE_SECRET),
        json={"key": "opencode://ses_a", "new_key": "opencode://ses_b"},
    )

    assert response.status_code == 422
    assert "never move" in response.json()["detail"]
    store = _store(config)
    try:
        count = store._conn.execute("SELECT COUNT(*) FROM intake").fetchone()[0]
    finally:
        store.close()
    assert count == 0


# ---------------------------------------------------------------------------
# Owner: fixed for a source that has one, named per item for one that has none
# ---------------------------------------------------------------------------

def test_no_fixed_owner_source_stores_the_configured_owner_it_names(api, config):
    """nas has no fixed owner: an upsert names the item's owner, and the name is stored on the row."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(NAS_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/srv/nas/owner-a/a.md", "file_type": "md", "owner": CONFIGURED_OWNER},
    )

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["owner"] == CONFIGURED_OWNER
    assert row["source_id"] == SOURCE_ID_NAS


def test_no_fixed_owner_source_may_name_the_shared_owner(api):
    """The shared owner in ragnart.yaml is a configured name, so nas may name it too."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(NAS_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/srv/nas/shared/a.md", "file_type": "md", "owner": SHARED_OWNER},
    )
    assert response.status_code == 202


def test_no_fixed_owner_source_without_an_owner_is_422_and_not_spooled(api, config):
    """A source with no fixed owner must name the owner: without one the points would have none."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(NAS_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/srv/nas/owner-a/a.md", "file_type": "md"},
    )
    assert response.status_code == 422
    assert _spool_files(config) == []


def test_owner_outside_the_configured_names_is_422_and_not_spooled(api, config):
    """An owner that ragnart.yaml does not configure is refused with 422, and nothing is spooled."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(NAS_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/srv/nas/owner-a/a.md", "file_type": "md", "owner": "mallory"},
    )
    assert response.status_code == 422
    assert _spool_files(config) == []


def test_owner_on_a_text_upsert_is_checked_the_same_way(api):
    """The text route applies the same owner rule: an unconfigured name is 422 for opencode-k11."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(OPENCODE_SECRET),
        json={"key": "opencode://ses_abc", "text": "x", "owner": "mallory"},
    )
    assert response.status_code == 422


def test_fixed_owner_source_refuses_an_owner_in_the_request(api, config):
    """MBP has the fixed owner owner-a: naming any owner in an upsert is 422, nothing recorded."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/Users/owner-a/src-a/a.md", "file_type": "md", "owner": CONFIGURED_OWNER},
    )
    assert response.status_code == 422
    assert _spool_files(config) == []


def test_fixed_owner_source_text_upsert_refuses_an_owner(api):
    """claude-MBP has a fixed owner too: a text upsert that names one is 422."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(CLAUDE_SECRET),
        json={"key": "claude-session://abc", "text": "x", "owner": CONFIGURED_OWNER},
    )
    assert response.status_code == 422


def test_fixed_owner_source_stores_no_owner_on_the_row(api, config):
    """With no owner in the request, a fixed-owner source's row has a NULL owner: the worker uses the source's."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/Users/owner-a/src-a/a.md", "file_type": "md"},
    )
    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["owner"] is None


# ---------------------------------------------------------------------------
# Tag and project_id on an upsert
# ---------------------------------------------------------------------------

def test_bytes_upsert_stores_tag_and_project_id(api, config):
    """tag and project_id are dedicated upsert fields: they reach the row, not the metadata."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/Users/owner-a/src-a/a.md", "file_type": "md", "tag": "cisco", "project_id": PROJECT_ID},
    )

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert (row["tag"], row["project_id"]) == ("cisco", PROJECT_ID)
    assert row["metadata"] is None


def test_text_upsert_stores_tag_and_project_id(api, config):
    """The text route stores the same two fields."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(CLAUDE_SECRET),
        json={"key": "claude-session://abc", "text": "x", "tag": "demo", "project_id": "global"},
    )

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert (row["tag"], row["project_id"]) == ("demo", "global")


def test_upsert_with_unknown_project_is_422_and_not_spooled(api, config):
    """A project_id that is not in the store is refused with 422 before anything is spooled."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": "/Users/owner-a/src-a/a.md", "file_type": "md", "project_id": "no-such-project"},
    )
    assert response.status_code == 422
    assert _spool_files(config) == []


def test_text_upsert_with_unknown_project_is_422(api):
    """The text route refuses an unknown project_id the same way."""
    response = api.post(
        "/v1/upsert/text",
        headers=_auth(CLAUDE_SECRET),
        json={"key": "claude-session://abc", "text": "x", "project_id": "no-such-project"},
    )
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# change-metadata: project_id
# ---------------------------------------------------------------------------

def test_change_metadata_project_id_must_name_a_store_project(api):
    """project_id is changeable; an existing project and 'global' are accepted, an unknown one is 422."""
    url = "/v1/change-metadata"
    key = "/Users/owner-a/src-a/a.md"
    assert api.post(url, headers=_auth(MBP_SECRET),
                    json={"key": key, "metadata": {"project_id": PROJECT_ID}}).status_code == 202
    assert api.post(url, headers=_auth(MBP_SECRET),
                    json={"key": key, "metadata": {"project_id": "global"}}).status_code == 202
    assert api.post(url, headers=_auth(MBP_SECRET),
                    json={"key": key, "metadata": {"project_id": "no-such-project"}}).status_code == 422


def test_change_metadata_project_id_must_be_a_string(api):
    """A non-string project_id, null included, is refused with 422."""
    url = "/v1/change-metadata"
    key = "/Users/owner-a/src-a/a.md"
    for value in (None, 7, ["proj-1"]):
        response = api.post(url, headers=_auth(MBP_SECRET), json={"key": key, "metadata": {"project_id": value}})
        assert response.status_code == 422, value


def test_change_metadata_project_id_and_owner_together_are_both_accepted(api, config):
    """The two changeable fields may be sent in one request, on a source with no fixed owner."""
    response = api.post(
        "/v1/change-metadata",
        headers=_auth(NAS_SECRET),
        json={"key": "/srv/nas/owner-a/a.md", "metadata": {"project_id": PROJECT_ID, "owner": CONFIGURED_OWNER}},
    )
    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    # The stored metadata carries the checked owner and the project id, both as sent.
    assert row["metadata"] == {"project_id": PROJECT_ID, "owner": CONFIGURED_OWNER}


def test_change_metadata_owner_on_a_fixed_owner_source_is_422_and_records_nothing(api, config):
    """MBP has the fixed owner owner-a: a change_metadata that names an owner is refused, as an upsert is."""
    response = api.post(
        "/v1/change-metadata",
        headers=_auth(MBP_SECRET),
        json={"key": "/Users/owner-a/src-a/a.md", "metadata": {"owner": CONFIGURED_OWNER}},
    )
    assert response.status_code == 422
    assert _change_metadata_rows(config, "MBP") == []


def test_change_metadata_unconfigured_owner_on_a_no_fixed_owner_source_is_422(api, config):
    """nas has no fixed owner: a change_metadata naming an owner ragnart.yaml does not configure is refused."""
    response = api.post(
        "/v1/change-metadata",
        headers=_auth(NAS_SECRET),
        json={"key": "/srv/nas/owner-a/a.md", "metadata": {"owner": "mallory"}},
    )
    assert response.status_code == 422
    assert _change_metadata_rows(config, SOURCE_ID_NAS) == []


def test_accepted_write_logs_route_source_user_agent_and_request_id(api, caplog):
    """One INFO line per accepted write: route, source id, User-Agent (cut to 200 chars) and request id."""
    headers = {**_auth(MBP_SECRET), "User-Agent": "ragnart-endpoint/9.9 (source MBP)" + "x" * 300}
    with caplog.at_level("INFO", logger="ragnart.ingest_api"):
        response = api.post("/v1/delete", headers=headers, json={"key": "/Users/owner-a/src-a/a.md"})

    assert response.status_code == 202
    request_id = response.json()["request_id"]
    lines = [r.getMessage() for r in caplog.records if r.levelname == "INFO" and "-> request" in r.getMessage()]
    assert len(lines) == 1
    ua = ("ragnart-endpoint/9.9 (source MBP)" + "x" * 300)[:200]
    assert lines[0] == f"/v1/delete from MBP ({ua}) -> request {request_id}"
    # The secret is never in the log line.
    assert MBP_SECRET not in lines[0]


# ---------------------------------------------------------------------------
# Managed files (v0.4a): ragnart://<project id>/... keys, the label, the project filter of GET /v1/items
#
# A managed file is a file of a notebook project. Only a source with project support (nas today) may
# send one, and only for the project the key names (design §10.6 R15, §14 D47). Its label is the one
# metadata field a managed file adds to the chat fields.
# ---------------------------------------------------------------------------

MANAGED_KEY = f"ragnart://{PROJECT_ID}/resources/Resource-1.md"


def _post_nas_bytes(api, key: str, *, project_id: str | None = None, metadata: dict | None = None,
                    secret: str = NAS_SECRET):
    """A bytes upsert from nas, the owner configured in the tmp ragnart.yaml, with the optional project and metadata."""
    data = {"key": key, "file_type": "md", "owner": CONFIGURED_OWNER}
    if project_id is not None:
        data["project_id"] = project_id
    if metadata is not None:
        data["metadata"] = json.dumps(metadata)
    return api.post(
        "/v1/upsert/bytes",
        headers=_auth(secret),
        files={"file": ("Resource-1.md", b"managed text", "text/markdown")},
        data=data,
    )


def test_managed_key_with_its_own_registered_project_is_accepted_from_nas(api, config):
    """A ragnart:// key from nas, whose project_id is the id in the key and is registered, is spooled and recorded."""
    response = _post_nas_bytes(api, MANAGED_KEY, project_id=PROJECT_ID)

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["key"] == MANAGED_KEY
    assert row["project_id"] == PROJECT_ID


def test_managed_key_naming_another_project_is_422_and_not_spooled(api, config):
    """The key names project 'other', but the request names proj-1: refused before anything is spooled."""
    response = _post_nas_bytes(api, "ragnart://other/resources/Resource-1.md", project_id=PROJECT_ID)

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_managed_key_without_a_project_id_is_422(api, config):
    """A managed key must name its project in project_id as well: a request without one is refused."""
    response = _post_nas_bytes(api, MANAGED_KEY)

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_managed_key_of_an_unregistered_project_is_422(api, config):
    """The key names a project the store does not hold: refused with 422, not stored."""
    response = _post_nas_bytes(api, "ragnart://ghost/resources/Resource-1.md", project_id="ghost")

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_managed_key_of_the_global_project_is_422(api, config):
    """'global' is a store row, but a managed file always belongs to a notebook: refused with 422."""
    response = _post_nas_bytes(api, "ragnart://global/resources/Resource-1.md", project_id="global")

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_managed_key_from_a_source_without_project_support_is_422(api, config):
    """MBP has no project support, so it may not send a managed file, even for a project that exists."""
    response = api.post(
        "/v1/upsert/bytes",
        headers=_auth(MBP_SECRET),
        files={"file": ("a.md", b"x", "text/markdown")},
        data={"key": MANAGED_KEY, "file_type": "md", "project_id": PROJECT_ID},
    )

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_label_is_accepted_on_a_managed_key(api, config):
    """The label metadata is allowed on a ragnart:// key, and it is stored on the row."""
    response = _post_nas_bytes(api, MANAGED_KEY, project_id=PROJECT_ID, metadata={"label": "Resource-1"})

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["metadata"] == {"label": "Resource-1"}


def test_label_is_refused_on_a_plain_path_key(api, config):
    """A plain NAS path may not carry a label: only a managed file has one."""
    response = _post_nas_bytes(api, "/srv/nas/owner-a/a.md", metadata={"label": "Resource-1"})

    assert response.status_code == 422
    assert _spool_files(config) == []


ORIGIN_METADATA = {
    "label": "Resource-1",
    "origin_uri": "https://example.invalid/page",
    "origin_title": "A page",
    "origin_at": "2026-12-01T10:00:00Z",
}


def test_origin_fields_are_accepted_on_a_managed_key(api, config):
    """The origin fields (CF-7) are allowed on a ragnart:// key next to the label, and stored on the row."""
    response = _post_nas_bytes(api, MANAGED_KEY, project_id=PROJECT_ID, metadata=ORIGIN_METADATA)

    assert response.status_code == 202
    store = _store(config)
    try:
        row = store.intake_by_id(response.json()["request_id"])
    finally:
        store.close()
    assert row["metadata"] == ORIGIN_METADATA


def test_origin_fields_are_refused_on_a_plain_path_key(api, config):
    """A plain NAS path may not carry origin fields: only a managed file has an origin."""
    response = _post_nas_bytes(api, "/srv/nas/owner-a/a.md", metadata={"origin_uri": "https://example.invalid/page"})

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_items_with_a_project_id_adds_the_project_condition_to_the_filter(api, qdrant):
    """GET /v1/items?project_id=... keeps the source condition and adds the project condition, on every page."""
    qdrant.scroll.return_value = ([], None)

    response = api.get(f"/v1/items?project_id={PROJECT_ID}", headers=_auth(NAS_SECRET))

    assert response.status_code == 200
    scroll_filter = qdrant.scroll.call_args.kwargs["scroll_filter"]
    conditions = {(c.key, c.match.value) for c in scroll_filter.must}
    assert conditions == {("source_id", SOURCE_ID_NAS), ("project_id", PROJECT_ID)}


def test_items_without_a_project_id_has_only_the_source_condition(api, qdrant):
    """Without project_id the listing is the source's own, exactly as before."""
    qdrant.scroll.return_value = ([], None)

    api.get("/v1/items", headers=_auth(NAS_SECRET))

    (condition,) = qdrant.scroll.call_args.kwargs["scroll_filter"].must
    assert (condition.key, condition.match.value) == ("source_id", SOURCE_ID_NAS)


def _store_project_ids(config) -> set[str]:
    """The ids of every store project row, read through a read-only store."""
    store = _store(config)
    try:
        return {project["id"] for project in store.list_projects()}
    finally:
        store.close()


def test_publish_with_a_colon_in_the_name_is_422(api, config):
    """A project name may not carry ':' (design §14 D45): refused with 422, and no row is written."""
    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body(name="Q2: Plan"))

    assert response.status_code == 422
    assert _store_project_ids(config) == {PROJECT_ID, "global"}


def test_publish_with_a_slash_in_the_name_is_422(api, config):
    """A project name may not carry '/' (design §14 D45): refused with 422, and no row is written."""
    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body(name="Q2/Plan"))

    assert response.status_code == 422
    assert _store_project_ids(config) == {PROJECT_ID, "global"}


def test_publish_under_a_name_another_project_holds_is_409_in_any_case(api, config):
    """'my project' is 'My Project' held by proj-1 in another letter case: refused 409, and the new id is not written."""
    response = api.post("/v1/projects", headers=_auth(NAS_SECRET), json=_publish_body(name="my project"))

    assert response.status_code == 409
    assert response.json()["refused"] is True
    assert PROJECT_ID in response.json()["reason"]
    assert "marker-proj" not in _store_project_ids(config)


def test_republishing_a_project_under_its_own_name_is_not_a_clash(api, config):
    """The holder of the name is the same id: a re-publish under the same name is accepted."""
    response = api.post(
        "/v1/projects", headers=_auth(NAS_SECRET),
        json=_publish_body(id=PROJECT_ID, name="My Project", path="/srv/nas/owner-a/proj", owner=CONFIGURED_OWNER),
    )

    assert response.status_code == 200


# ---------------------------------------------------------------------------
# The copy guard: a project registered at one path is refused at another unless the request says move
# ---------------------------------------------------------------------------

def test_publish_at_a_different_path_without_move_is_refused_with_the_registered_path(api, config):
    """PROJECT_ID is registered at /srv/nas/owner-a/proj: a publish at another path is 409 and names that path; the row is unchanged."""
    response = api.post(
        "/v1/projects", headers=_auth(NAS_SECRET),
        json=_publish_body(id=PROJECT_ID, name="My Project", path="/srv/nas/owner-a/copy-of-proj"),
    )

    assert response.status_code == 409
    assert response.json()["refused"] is True
    assert response.json()["registered_path"] == "/srv/nas/owner-a/proj"
    assert "/srv/nas/owner-a/proj" in response.json()["reason"]
    store = _store(config)
    try:
        project = next(p for p in store.list_projects() if p["id"] == PROJECT_ID)
        assert project["path"] == "/srv/nas/owner-a/proj"
    finally:
        store.close()


def test_publish_at_a_different_path_with_move_updates_the_row(api, config):
    """With move: true the same publish is accepted and the registered path becomes the new one."""
    response = api.post(
        "/v1/projects", headers=_auth(NAS_SECRET),
        json=_publish_body(id=PROJECT_ID, name="My Project", path="/srv/nas/owner-a/moved-proj", move=True),
    )

    assert response.status_code == 200
    assert response.json() == {"published": True, "id": PROJECT_ID}
    store = _store(config)
    try:
        project = next(p for p in store.list_projects() if p["id"] == PROJECT_ID)
        assert project["path"] == "/srv/nas/owner-a/moved-proj"
    finally:
        store.close()


def test_publish_at_the_same_path_is_unaffected_by_the_guard(api, config):
    """A re-publish at the registered path is accepted without move, as before the guard."""
    response = api.post(
        "/v1/projects", headers=_auth(NAS_SECRET),
        json=_publish_body(id=PROJECT_ID, name="My Project", path="/srv/nas/owner-a/proj"),
    )

    assert response.status_code == 200
    assert response.json() == {"published": True, "id": PROJECT_ID}


def test_status_carries_the_target_fields_and_changed_as_a_bool(api):
    """D92: a .url upsert's target time, version and changed flag come back on GET /v1/status; changed is a bool or None."""
    posted = api.post("/v1/delete", headers=_auth(MBP_SECRET), json={"key": "/Users/owner-a/src-a/a.md"})
    request_id = posted.json()["request_id"]
    store = ingest_api.app.state.store
    store.update_intake(
        request_id, status="completed", changed=0,
        target_modified_at="2026-12-10T08:00:00+00:00", target_version='"v-7"',
    )
    unchanged = api.get(f"/v1/status/{request_id}", headers=_auth(MBP_SECRET)).json()
    assert unchanged["changed"] is False
    assert unchanged["target_modified_at"] == "2026-12-10T08:00:00+00:00"
    assert unchanged["target_version"] == '"v-7"'
    assert unchanged["status"] == "completed"

    store.update_intake(request_id, changed=1)
    assert api.get(f"/v1/status/{request_id}", headers=_auth(MBP_SECRET)).json()["changed"] is True

    store.update_intake(request_id, changed=None)
    assert api.get(f"/v1/status/{request_id}", headers=_auth(MBP_SECRET)).json()["changed"] is None
