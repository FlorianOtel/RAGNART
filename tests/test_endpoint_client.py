"""
Tests for ragnart/endpoint_client.py: the RegistryClient that an endpoint host uses to talk to the ingestion API.

The client is driven against the real ragnart.ingest_api app, through starlette's TestClient, which is
an httpx.Client. So each call goes through the API's auth gate, its validation and its store writes.
A request hook on that client records every request as it is sent, so the method, path, Authorization
header and body of each call are asserted on the wire, not inferred.

Everything runs against tmp files and a mocked Qdrant client. No live registry, Qdrant or service is touched.
"""

from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient

import ragnart.endpoint_client as endpoint_client
import ragnart.ingest_api as ingest_api
from conftest import answer_alias, write_test_config
from ragnart.config import load_config, store_db_path
from ragnart.endpoint_client import RegistryClient, RegistryError
from ragnart.schema import CURRENT_PIPELINE_VERSION
from ragnart.store import StoreDB

# The secrets of the seeded endpoint sources. The store stores only their SHA-256 hashes.
MBP_SECRET = "mbp-secret-for-client-tests"
CLAUDE_SECRET = "claude-secret-for-client-tests"
NAS_SECRET = "nas-secret-for-client-tests"
WRONG_SECRET = "not-a-secret-the-registry-knows"

BASE_URL = "http://registry.test:8101"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.fixture
def config(ragnart_config) -> dict:
    """The fixture configuration with the include list and admission caps the API reads. Returns the loaded config."""
    cfg = {
        "rag": {
            "admission": {
                "max_text_file_size_bytes": 1000,
                "max_chunks_per_item": 5000,
                "fffd_ratio_threshold": 0.005,
            },
            "scanner": {"include_extensions": [".md", ".pdf"]},
        },
        # The owner names an upsert or change_metadata may carry for a source with no fixed owner (nas).
        # A placeholder user key: the test configuration names no real account.
        "users": {"example-user": {"owner": "owner-a", "nfs_roots": ["/srv/nas/owner-a"]}},
    }
    write_test_config(ragnart_config, cfg)
    return load_config()


@pytest.fixture
def seeded(config):
    """
    A store with the sources the tests submit as: MBP and claude-MBP (fixed owners), and nas, which
    has no fixed owner (its migration row has a NULL owner), so it may name the owner of each item.
    """
    store = StoreDB(store_db_path(config))
    store.register_source("MBP", "filesystem", "endpoint", "owner-a", _sha256(MBP_SECRET))
    store.register_source("claude-MBP", "claude_code", "endpoint", "owner-a", _sha256(CLAUDE_SECRET))
    store.set_secret_hash("nas", _sha256(NAS_SECRET))
    store.close()
    return config


@pytest.fixture
def qdrant(monkeypatch) -> MagicMock:
    """A mocked Qdrant client. The API's get_client() returns it, so no server is reached."""
    client = answer_alias(MagicMock(name="qdrant_client"))
    monkeypatch.setattr(ingest_api, "get_client", lambda url, timeout=60: client)
    return client


@pytest.fixture
def registry(seeded, qdrant):
    """The ingestion API as an httpx client: the app's lifespan has run, and every request goes through it."""
    with TestClient(ingest_api.app) as client:
        yield client


@pytest.fixture
def sent(registry) -> list:
    """Every request the registry client sends, in order, recorded by an httpx request hook."""
    requests: list[httpx.Request] = []
    registry.event_hooks["request"].append(requests.append)
    return requests


def _secret_file(tmp_path: Path, name: str, secret: str) -> str:
    """Write a secret file as an operator would: the secret and a trailing newline."""
    path = tmp_path / name
    path.write_text(secret + "\n", encoding="utf-8")
    return str(path)


@pytest.fixture
def mbp(registry, tmp_path) -> RegistryClient:
    """The client of the MBP (filesystem) source."""
    return RegistryClient(BASE_URL, _secret_file(tmp_path, "mbp.secret", MBP_SECRET), http_client=registry)


@pytest.fixture
def claude(registry, tmp_path) -> RegistryClient:
    """The client of the claude-MBP (claude_code) source."""
    return RegistryClient(BASE_URL, _secret_file(tmp_path, "claude.secret", CLAUDE_SECRET), http_client=registry)


def _row(config: dict, request_id: str) -> dict:
    """The intake row of one request, read from the store file the API wrote."""
    store = StoreDB(store_db_path(config), read_only=True)
    try:
        return store.intake_by_id(request_id)
    finally:
        store.close()


def _body(request: httpx.Request) -> dict:
    """The JSON body of a request that was sent as JSON."""
    return json.loads(request.content)


# ---------------------------------------------------------------------------
# One method per endpoint: method, path, auth header and body, as sent
# ---------------------------------------------------------------------------

def test_upsert_bytes_streams_the_file_with_the_bearer_secret(mbp, sent, config, tmp_path):
    """upsert_bytes posts multipart to /v1/upsert/bytes: the file's bytes, key, type and modified_at."""
    local = tmp_path / "notes.md"
    local.write_bytes(b"# Notes\n\nstreamed from the local disk\n")

    answer = mbp.upsert_bytes(str(local), "/Users/owner-a/src-a/notes.md", "md", modified_at="2023-11-14T22:13:20+00:00")

    request = sent[-1]
    assert request.method == "POST"
    assert request.url.path == "/v1/upsert/bytes"
    assert request.headers["Authorization"] == f"Bearer {MBP_SECRET}"
    assert request.headers["content-type"].startswith("multipart/form-data")

    # The multipart body is streamed, so its fields are checked on what the registry recorded.
    assert answer["status"] == "received"
    row = _row(config, answer["request_id"])
    assert row["source_id"] == "MBP"
    assert row["kind"] == "upsert"
    assert row["key"] == "/Users/owner-a/src-a/notes.md"
    assert row["file_type"] == "md"
    assert row["modified_at"] == "2023-11-14T22:13:20+00:00"
    assert Path(row["spool_path"]).read_bytes() == b"# Notes\n\nstreamed from the local disk\n"


def test_upsert_bytes_without_modified_at_stores_none(mbp, config, tmp_path):
    """Without modified_at the request is still accepted, and the row stores none."""
    local = tmp_path / "plain.md"
    local.write_bytes(b"plain")

    answer = mbp.upsert_bytes(str(local), "/Users/owner-a/src-a/plain.md", "md")

    assert _row(config, answer["request_id"])["modified_at"] is None


def test_upsert_text_posts_key_text_metadata_and_modified_at(claude, sent, config):
    """upsert_text posts JSON to /v1/upsert/text; the chat metadata and modified_at land on the row."""
    answer = claude.upsert_text(
        "claude-session://abc-123", "the rendered session",
        metadata={"session_id": "abc-123", "project": "demo"},
        modified_at="2023-11-14T22:13:20+00:00",
    )

    request = sent[-1]
    assert request.method == "POST"
    assert request.url.path == "/v1/upsert/text"
    assert request.headers["Authorization"] == f"Bearer {CLAUDE_SECRET}"
    assert _body(request) == {
        "key": "claude-session://abc-123",
        "text": "the rendered session",
        "metadata": {"session_id": "abc-123", "project": "demo"},
        "modified_at": "2023-11-14T22:13:20+00:00",
    }
    row = _row(config, answer["request_id"])
    assert row["source_id"] == "claude-MBP"
    assert row["text"] == "the rendered session"
    assert row["metadata"] == {"session_id": "abc-123", "project": "demo"}
    assert row["modified_at"] == "2023-11-14T22:13:20+00:00"


def test_delete_posts_the_key(mbp, sent, config):
    """delete posts {key} to /v1/delete, and the row is a delete of that item."""
    answer = mbp.delete("/Users/owner-a/src-a/gone.md")

    request = sent[-1]
    assert (request.method, request.url.path) == ("POST", "/v1/delete")
    assert request.headers["Authorization"] == f"Bearer {MBP_SECRET}"
    assert _body(request) == {"key": "/Users/owner-a/src-a/gone.md"}
    row = _row(config, answer["request_id"])
    assert (row["kind"], row["key"]) == ("delete", "/Users/owner-a/src-a/gone.md")


def test_change_key_posts_both_keys(mbp, sent, config):
    """change_key posts {key, new_key} to /v1/change-key."""
    answer = mbp.change_key("/Users/owner-a/src-a/a.md", "/Users/owner-a/src-a/sub/a.md")

    request = sent[-1]
    assert (request.method, request.url.path) == ("POST", "/v1/change-key")
    assert _body(request) == {"key": "/Users/owner-a/src-a/a.md", "new_key": "/Users/owner-a/src-a/sub/a.md"}
    row = _row(config, answer["request_id"])
    assert (row["kind"], row["new_key"]) == ("change_key", "/Users/owner-a/src-a/sub/a.md")


def test_change_metadata_posts_the_owner_inside_metadata(registry, sent, config, tmp_path):
    """change_metadata posts {key, metadata: {owner}} to /v1/change-metadata; nas has no fixed owner, so it may name one."""
    nas = RegistryClient(BASE_URL, _secret_file(tmp_path, "nas.secret", NAS_SECRET), http_client=registry)

    answer = nas.change_metadata("/srv/nas/owner-a/a.md", "owner-a")

    request = sent[-1]
    assert (request.method, request.url.path) == ("POST", "/v1/change-metadata")
    assert _body(request) == {"key": "/srv/nas/owner-a/a.md", "metadata": {"owner": "owner-a"}}
    assert _row(config, answer["request_id"])["metadata"] == {"owner": "owner-a"}


def test_change_metadata_owner_on_a_fixed_owner_source_is_refused(mbp):
    """MBP has the fixed owner owner-a: the registry answers 422 to a change_metadata that names an owner."""
    with pytest.raises(RegistryError) as exc_info:
        mbp.change_metadata("/Users/owner-a/src-a/a.md", "owner-a")

    assert exc_info.value.status_code == 422


def test_status_gets_the_request_and_refuses_another_sources_request(mbp, claude, sent):
    """status gets /v1/status/<id>; the owning source reads it, another source gets RegistryError 404."""
    request_id = mbp.delete("/Users/owner-a/src-a/a.md")["request_id"]

    status = mbp.status(request_id)

    request = sent[-1]
    assert (request.method, request.url.path) == ("GET", f"/v1/status/{request_id}")
    assert request.headers["Authorization"] == f"Bearer {MBP_SECRET}"
    assert status["status"] == "received"
    assert status["kind"] == "delete"

    with pytest.raises(RegistryError) as exc_info:
        claude.status(request_id)
    assert exc_info.value.status_code == 404


def test_items_gets_the_list_and_returns_only_the_items(mbp, sent, qdrant):
    """items gets /v1/items and returns the list under 'items', derived from this source's points."""
    point = SimpleNamespace(payload={
        "source_path": "/Users/owner-a/src-a/a.md", "content_hash": "h1", "pipeline_version": "p1",
    })
    qdrant.scroll.return_value = ([point], None)

    items = mbp.items()

    assert (sent[-1].method, sent[-1].url.path) == ("GET", "/v1/items")
    assert items == [{
        "key": "/Users/owner-a/src-a/a.md", "chunk_count": 1, "content_hash": "h1", "pipeline_version": "p1",
        "owner": None, "project_id": None, "source_type": None, "file_type": None, "inconsistent": [],
    }]


def test_items_with_a_project_id_sends_it_as_a_query_parameter(mbp, sent, qdrant):
    """items(project_id=...) sends GET /v1/items?project_id=<id>; the registry narrows its listing to that project."""
    qdrant.scroll.return_value = ([], None)

    mbp.items(project_id="proj-a")

    assert (sent[-1].method, sent[-1].url.path) == ("GET", "/v1/items")
    assert sent[-1].url.params["project_id"] == "proj-a"


def test_items_without_a_project_id_sends_no_query_parameter(mbp, sent, qdrant):
    """items() with no project_id sends the plain GET /v1/items, exactly as before."""
    qdrant.scroll.return_value = ([], None)

    mbp.items()

    assert "project_id" not in sent[-1].url.params


def test_info_gets_the_pipeline_and_limits(mbp, sent):
    """info gets /v1/info and returns the pipeline version, the include list and the admission limits."""
    info = mbp.info()

    assert (sent[-1].method, sent[-1].url.path) == ("GET", "/v1/info")
    assert info["pipeline_version"] == CURRENT_PIPELINE_VERSION
    assert info["accepted_file_types"] == [".md", ".pdf"]
    assert info["admission"]["max_text_file_size_bytes"] == 1000


def test_publish_project_returns_the_409_refusal_body(mbp, sent):
    """publish_project posts to /v1/projects; the registry's 409 refusal comes back as a dict, not as an error."""
    refusal = mbp.publish_project("proj-1", "My Project", path="/Users/owner-a/src-a/proj")

    assert (sent[-1].method, sent[-1].url.path) == ("POST", "/v1/projects")
    assert _body(sent[-1]) == {"id": "proj-1", "name": "My Project", "path": "/Users/owner-a/src-a/proj"}
    assert refusal["refused"] is True
    assert refusal["reason"].startswith("project records from MBP are not supported yet")


# ---------------------------------------------------------------------------
# Session B2: the per-item fields, the project publish with owner and tags, and project remove
# ---------------------------------------------------------------------------

@pytest.fixture
def nas(registry, tmp_path) -> RegistryClient:
    """The client of the nas (filesystem, no fixed owner) source: the one that holds projects."""
    return RegistryClient(BASE_URL, _secret_file(tmp_path, "nas.secret", NAS_SECRET), http_client=registry)


def _seed_project(config: dict, project_id: str, home: str) -> None:
    """Write one project row into the tmp store, homed on `home`."""
    store = StoreDB(store_db_path(config))
    try:
        store.upsert_project(project_id, "/srv/nas/owner-a/proj", "My Project", "owner-a", home)
        store.replace_project_tags(project_id, {"kind": "repo"})
    finally:
        store.close()


def test_upsert_bytes_sends_owner_tag_and_project_id_when_given(nas, sent, config, tmp_path):
    """The per-item fields travel as form fields and land on the intake row."""
    _seed_project(config, "proj-1", home="nas")
    local = tmp_path / "item.md"
    local.write_bytes(b"# item\n")

    answer = nas.upsert_bytes(
        str(local), "/srv/nas/owner-a/item.md", "md",
        owner="owner-a", tag="certifications", project_id="proj-1",
    )

    assert sent[-1].url.path == "/v1/upsert/bytes"
    row = _row(config, answer["request_id"])
    assert (row["owner"], row["tag"], row["project_id"]) == ("owner-a", "certifications", "proj-1")


def test_upsert_bytes_without_the_per_item_fields_stores_none(mbp, config, tmp_path):
    """A call that names no owner, tag or project sends none of them: the row keeps None and the registry applies its defaults.

    MBP is used because it has a fixed owner. nas has none and must name the owner of each item, so an
    upsert from it without one is refused (see test_upsert_bytes_sends_owner_tag_and_project_id_when_given).
    """
    local = tmp_path / "plain.md"
    local.write_bytes(b"plain")

    answer = mbp.upsert_bytes(str(local), "/Users/owner-a/src-a/plain.md", "md")

    row = _row(config, answer["request_id"])
    assert (row["owner"], row["tag"], row["project_id"]) == (None, None, None)


def test_upsert_text_sends_tag_and_project_id_when_given(claude, sent, config):
    """A text upsert carries the tag and project_id it was given, and they reach the row.

    claude-MBP has a fixed owner, so the owner is not sent here (the API refuses one from a fixed-owner source).
    """
    _seed_project(config, "proj-1", home="nas")

    answer = claude.upsert_text(
        "claude-session://abc", "session text", metadata={"session_id": "abc"},
        tag="work", project_id="proj-1",
    )

    body = _body(sent[-1])
    assert "owner" not in body
    assert (body["tag"], body["project_id"]) == ("work", "proj-1")
    row = _row(config, answer["request_id"])
    assert (row["owner"], row["tag"], row["project_id"]) == (None, "work", "proj-1")


def test_publish_project_from_nas_sends_owner_and_tags(nas, sent, config):
    """A publish from nas sends the owner and the tag set, and the store row and tags follow."""
    answer = nas.publish_project(
        "marker-proj", "Marker Project", path="/srv/nas/owner-a/marker-proj",
        owner="owner-a", tags={"kind": "repo"},
    )

    assert (sent[-1].method, sent[-1].url.path) == ("POST", "/v1/projects")
    assert _body(sent[-1]) == {
        "id": "marker-proj", "name": "Marker Project", "path": "/srv/nas/owner-a/marker-proj",
        "owner": "owner-a", "tags": {"kind": "repo"},
    }
    assert answer == {"published": True, "id": "marker-proj"}
    store = StoreDB(store_db_path(config), read_only=True)
    try:
        assert store.project_tags("marker-proj") == {"kind": "repo"}
    finally:
        store.close()


def test_publish_project_with_move_sends_the_move_flag(nas, sent):
    """move=True adds move: true to the body; a publish without it never carries the key (checked above)."""
    answer = nas.publish_project(
        "marker-proj", "Marker Project", path="/srv/nas/owner-a/moved-proj",
        owner="owner-a", tags={"kind": "repo"}, move=True,
    )

    assert (sent[-1].method, sent[-1].url.path) == ("POST", "/v1/projects")
    assert _body(sent[-1])["move"] is True
    assert answer == {"published": True, "id": "marker-proj"}


def test_publish_project_from_nas_refused_for_a_project_homed_elsewhere(nas, config):
    """A 409 from a publish is returned as the refusal body, not raised, as for the Mac."""
    _seed_project(config, "mbp-proj", home="MBP")

    refusal = nas.publish_project("mbp-proj", "Hijack", path="/x", owner="owner-a", tags={})

    assert refusal["refused"] is True
    assert "is homed on MBP; a project has one home (D21)" in refusal["reason"]


def test_remove_project_posts_the_id_and_removes_the_row(nas, sent, config):
    """remove_project posts {id} to /v1/projects/remove and the project is gone from the store."""
    _seed_project(config, "proj-1", home="nas")

    answer = nas.remove_project("proj-1")

    assert (sent[-1].method, sent[-1].url.path) == ("POST", "/v1/projects/remove")
    assert _body(sent[-1]) == {"id": "proj-1"}
    assert answer == {"removed": True, "id": "proj-1"}
    store = StoreDB(store_db_path(config), read_only=True)
    try:
        assert all(p["id"] != "proj-1" for p in store.list_projects())
    finally:
        store.close()


def test_remove_project_raises_registry_error_for_404_and_409(nas, config):
    """Unlike publish, a remove refusal is raised: the caller decides what an unknown or foreign project means."""
    with pytest.raises(RegistryError) as missing:
        nas.remove_project("no-such-project")
    assert missing.value.status_code == 404

    _seed_project(config, "mbp-proj", home="MBP")
    with pytest.raises(RegistryError) as foreign:
        nas.remove_project("mbp-proj")
    assert foreign.value.status_code == 409


def test_mark_project_missing_posts_the_id_and_sets_missing_since(nas, sent, config):
    """mark_project_missing posts {id} to /v1/projects/missing; the row keeps a missing_since and is not removed."""
    _seed_project(config, "proj-1", home="nas")

    answer = nas.mark_project_missing("proj-1")

    assert (sent[-1].method, sent[-1].url.path) == ("POST", "/v1/projects/missing")
    assert _body(sent[-1]) == {"id": "proj-1"}
    assert answer == {"missing": True, "id": "proj-1"}
    store = StoreDB(store_db_path(config), read_only=True)
    try:
        row = {p["id"]: p for p in store.list_projects()}["proj-1"]
        assert row["missing_since"] is not None
    finally:
        store.close()


def test_mark_project_missing_raises_registry_error_for_404_and_409(nas, config):
    """As remove_project, a refusal is raised for the caller to decide on."""
    with pytest.raises(RegistryError) as missing:
        nas.mark_project_missing("no-such-project")
    assert missing.value.status_code == 404

    _seed_project(config, "mbp-proj", home="MBP")
    with pytest.raises(RegistryError) as foreign:
        nas.mark_project_missing("mbp-proj")
    assert foreign.value.status_code == 409


# ---------------------------------------------------------------------------
# Failures: RegistryError carries the status and the registry's detail
# ---------------------------------------------------------------------------

def test_wrong_secret_raises_registry_error_401(registry, tmp_path):
    """A client holding a secret the registry does not know is refused with 401."""
    client = RegistryClient(BASE_URL, _secret_file(tmp_path, "wrong.secret", WRONG_SECRET), http_client=registry)

    with pytest.raises(RegistryError) as exc_info:
        client.info()

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "missing or invalid source secret"


def test_other_non_2xx_raises_registry_error_with_the_registry_detail(mbp, tmp_path):
    """A 422 from the registry (a file type it does not ingest) raises RegistryError carrying the registry's detail."""
    local = tmp_path / "a.exe"
    local.write_bytes(b"x")

    with pytest.raises(RegistryError) as exc_info:
        mbp.upsert_bytes(str(local), "/Users/owner-a/src-a/a.exe", "exe")

    assert exc_info.value.status_code == 422
    assert "not accepted" in exc_info.value.detail


# ---------------------------------------------------------------------------
# The secret: read once, stripped, never logged, never in repr or an error
# ---------------------------------------------------------------------------

def test_secret_is_read_once_from_the_file(registry, tmp_path):
    """The secret is read when the client is made. Deleting the file afterwards does not stop the client."""
    secret_path = Path(_secret_file(tmp_path, "once.secret", MBP_SECRET))
    client = RegistryClient(BASE_URL, secret_path, http_client=registry)

    secret_path.unlink()

    assert client.info()["pipeline_version"] == CURRENT_PIPELINE_VERSION


def test_empty_secret_file_is_refused_without_naming_a_secret(registry, tmp_path):
    """An empty secret file is a ValueError at construction; the message names the file only."""
    empty = tmp_path / "empty.secret"
    empty.write_text("  \n", encoding="utf-8")

    with pytest.raises(ValueError, match="is empty"):
        RegistryClient(BASE_URL, empty, http_client=registry)


def test_secret_never_appears_in_repr_errors_or_logs(mbp, tmp_path, caplog):
    """The secret is absent from repr(client), from a RegistryError's text and repr, and from every log record."""
    caplog.set_level(logging.DEBUG)
    local = tmp_path / "a.exe"
    local.write_bytes(b"x")

    with pytest.raises(RegistryError) as exc_info:
        mbp.upsert_bytes(str(local), "/Users/owner-a/src-a/a.exe", "exe")
    mbp.info()

    error = exc_info.value
    for text in (repr(mbp), str(error), repr(error), caplog.text):
        assert MBP_SECRET not in text


# ---------------------------------------------------------------------------
# User-Agent: every request names the program and the source that sent it
# ---------------------------------------------------------------------------

def _user_agent_of_one_request(tmp_path, **client_kwargs) -> str:
    """Make a RegistryClient over a MockTransport, send one request, and return the User-Agent it carried."""
    secret_file = tmp_path / "secret"
    secret_file.write_text("s3cret", encoding="utf-8")
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["user-agent"])
        return httpx.Response(200, json={"items": []})

    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    RegistryClient(BASE_URL, secret_file, http_client=http, **client_kwargs).items()
    return seen[0]


def test_user_agent_names_agent_version_and_source(tmp_path):
    """The header is '<agent>/<package version> (source <id>)', and the version is the package's own."""
    from importlib.metadata import PackageNotFoundError, version
    try:
        version("ragnart")
    except PackageNotFoundError:
        pytest.skip("ragnart is not installed as a distribution in this venv: no package version to compare")
    agent = _user_agent_of_one_request(tmp_path, agent="ragnart-endpoint", source_id="MBP")
    assert agent == f"ragnart-endpoint/{version('ragnart')} (source MBP)"


def test_user_agent_default_when_no_agent_or_source_is_given(tmp_path):
    """A client made without agent and source_id still sends a User-Agent, with the default names."""
    assert _user_agent_of_one_request(tmp_path).startswith("ragnart-client/")
    assert _user_agent_of_one_request(tmp_path).endswith(" (source unknown)")


# ---------------------------------------------------------------------------
# Session C (H.14): upsert_bytes metadata, and wait() on a request's status
# ---------------------------------------------------------------------------

def test_upsert_bytes_sends_metadata_as_a_json_form_field(nas, sent, config, tmp_path):
    """metadata travels as the JSON-encoded 'metadata' form field and lands on the row; a ragnart:// key takes its label."""
    _seed_project(config, "proj-1", home="nas")
    local = tmp_path / "q2.md"
    local.write_bytes(b"# Q2\n")

    answer = nas.upsert_bytes(
        str(local), "ragnart://proj-1/resources/q2.md", "md",
        owner="owner-a", project_id="proj-1", metadata={"label": "Resource-3"},
    )

    assert (sent[-1].method, sent[-1].url.path) == ("POST", "/v1/upsert/bytes")
    assert _row(config, answer["request_id"])["metadata"] == {"label": "Resource-3"}


class _FakeClock:
    """
    Stands in for the time module inside ragnart/endpoint_client.py.

    Time moves only when the client sleeps, so wait() can be run through its whole budget with no real delay.
    """

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def fake_clock(monkeypatch) -> _FakeClock:
    """Replace the client's clock and sleep with a fake one for the duration of one test."""
    clock = _FakeClock()
    monkeypatch.setattr(endpoint_client, "time", clock)
    return clock


def _scripted_status_client(tmp_path, statuses: list[str]) -> tuple[RegistryClient, list[str]]:
    """
    A RegistryClient whose status reads answer `statuses` in order, the last one repeating.

    Returns the client and the list of request paths it sends, so a test can count its reads.
    """
    secret_file = tmp_path / "scripted.secret"
    secret_file.write_text("s3cret", encoding="utf-8")
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        status = statuses[min(len(paths), len(statuses)) - 1]
        return httpx.Response(200, json={"request_id": "req-1", "status": status})

    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    return RegistryClient(BASE_URL, secret_file, http_client=http), paths


def test_wait_returns_the_first_terminal_status_and_polls_until_then(tmp_path, fake_clock):
    """Two non-terminal reads, then 'completed': wait returns that answer and sleeps only between reads."""
    client, paths = _scripted_status_client(tmp_path, ["received", "processing", "completed"])

    answer = client.wait("req-1")

    assert answer["status"] == "completed"
    assert paths == ["/v1/status/req-1"] * 3
    assert fake_clock.sleeps == [2.0, 2.0]


@pytest.mark.parametrize("terminal", ["ignored", "failed"])
def test_wait_returns_a_refusal_or_a_failure_as_a_terminal_status(tmp_path, fake_clock, terminal):
    """'ignored' (refused at admission) and 'failed' end the wait just as 'completed' does."""
    client, paths = _scripted_status_client(tmp_path, ["received", terminal])

    assert client.wait("req-1")["status"] == terminal
    assert len(paths) == 2


def test_wait_returns_at_once_when_the_request_is_already_terminal(tmp_path, fake_clock):
    """A request already terminal at the first read costs one read and no sleep."""
    client, paths = _scripted_status_client(tmp_path, ["completed"])

    client.wait("req-1")

    assert len(paths) == 1
    assert fake_clock.sleeps == []


def test_wait_raises_timeout_naming_the_request_and_its_last_status(tmp_path, fake_clock):
    """
    A request that never turns terminal raises TimeoutError after 90 s by default.

    Reads happen at 0 s, 2 s, ... 90 s: 46 reads and 45 sleeps of 2 s, all on the fake clock.
    """
    client, paths = _scripted_status_client(tmp_path, ["received"])

    with pytest.raises(TimeoutError, match="request req-1 is still received after 90 s"):
        client.wait("req-1")

    assert len(paths) == 46
    assert fake_clock.sleeps == [2.0] * 45
    assert fake_clock.now == 90.0


def test_wait_honours_a_custom_timeout_and_poll_interval(tmp_path, fake_clock):
    """The budget and the poll interval are the caller's to set."""
    client, _ = _scripted_status_client(tmp_path, ["processing"])

    with pytest.raises(TimeoutError, match="still processing after 5 s"):
        client.wait("req-1", timeout_seconds=5, poll_interval_seconds=1.0)

    assert fake_clock.sleeps == [1.0] * 5
