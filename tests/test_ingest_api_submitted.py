"""
Tests for the submitted connectors in ragnart/ingest_api.py: a source of the built-in web connector, or of a connector
the configuration declares, submits items by their URI (POST /v1/upsert/bytes), and removes them by the delete route.

The configuration declares one connector with schemes and one with hosts only. The store holds one endpoint source per
connector, each with its own Bearer secret. Everything runs against tmp files and a mocked Qdrant client, as in
tests/test_ingest_api.py. No live database, no Qdrant server and no service is touched.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

import ragnart.ingest_api as ingest_api
from conftest import answer_alias, write_test_config
from ragnart.config import load_config, store_db_path
from ragnart.store import StoreDB

# The secrets of the seeded endpoint sources. The store stores only their hashes.
MBP_SECRET = "mbp-secret-for-tests"
CLAUDE_SECRET = "claude-secret-for-tests"
WEB_SECRET = "web-secret-for-tests"
DECLARED_SECRET = "declared-secret-for-tests"
HOSTS_SECRET = "hosts-secret-for-tests"
# A secret the registry does not know. It must be refused with 401.
WRONG = "not-a-secret-the-registry-knows"

# The owner of every seeded source: configured in the tmp ragnart.yaml, and fixed on each source.
CONFIGURED_OWNER = "owner-a"

# The connectors the tmp configuration declares. The type names are placeholders; no instance names appear here.
DECLARED_TYPE = "examplestore"
DECLARED_SCHEME = "examplestore"
HOSTS_ONLY_TYPE = "examplehosts"

# Seeded source ids. A submitted source is keyed by its URI, so no key here is a filesystem path.
WEB_SOURCE = "web-MBP"
DECLARED_SOURCE = "examplestore-src"
HOSTS_SOURCE = "examplehosts-src"

# A web page's URI and a declared item's URI, for the tests that need one.
WEB_KEY = "https://www.example.test/docs/guide"
DECLARED_KEY = "examplestore://collection-a/item-1"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _auth(secret: str) -> dict:
    return {"Authorization": f"Bearer {secret}"}


@pytest.fixture
def config(ragnart_config) -> dict:
    """The tmp configuration: owners, admission caps, and the two declared connectors."""
    cfg = {
        "rag": {
            "admission": {
                "max_text_file_size_bytes": 1000,
                "max_chunks_per_item": 5000,
                "fffd_ratio_threshold": 0.005,
            },
            "scanner": {"include_extensions": [".md", ".pdf", ".html"]},
        },
        "users": {
            "example-user": {"owner": CONFIGURED_OWNER, "nfs_roots": ["/srv/nas/owner-a"]},
        },
        "shared": {"owner": "shared", "nfs_roots": ["/srv/nas/shared"]},
        "connectors": [
            {"type": DECLARED_TYPE, "schemes": [DECLARED_SCHEME], "fetcher": "fetchers/examplestore.py:fetch"},
            {"type": HOSTS_ONLY_TYPE, "hosts": ["*.example.test"], "fetcher": "fetchers/examplehosts.py:fetch"},
        ],
    }
    write_test_config(ragnart_config, cfg)
    return load_config()


@pytest.fixture
def seeded(config):
    """Five endpoint sources: a filesystem one, a claude_code one, the web one, the declared one, the hosts-only one."""
    store = StoreDB(store_db_path(config))
    store.register_source("MBP", "filesystem", "endpoint", CONFIGURED_OWNER, _sha256(MBP_SECRET))
    store.register_source("claude-MBP", "claude_code", "endpoint", CONFIGURED_OWNER, _sha256(CLAUDE_SECRET))
    store.register_source(WEB_SOURCE, "web", "endpoint", CONFIGURED_OWNER, _sha256(WEB_SECRET))
    store.register_source(DECLARED_SOURCE, DECLARED_TYPE, "endpoint", CONFIGURED_OWNER, _sha256(DECLARED_SECRET))
    store.register_source(HOSTS_SOURCE, HOSTS_ONLY_TYPE, "endpoint", CONFIGURED_OWNER, _sha256(HOSTS_SECRET))
    store.close()
    return config


@pytest.fixture
def qdrant(monkeypatch) -> MagicMock:
    """A mocked Qdrant client, so no server is reached."""
    client = answer_alias(MagicMock(name="qdrant_client"))
    monkeypatch.setattr(ingest_api, "get_client", lambda url, timeout=60: client)
    return client


@pytest.fixture
def api(seeded, qdrant):
    """A TestClient whose lifespan has run: the store is open and the spool directory exists."""
    with TestClient(ingest_api.app) as client:
        yield client


def _intake_rows(config, source_id: str) -> list[dict]:
    """Every intake row of one source. A refused request leaves none."""
    store = StoreDB(store_db_path(config), read_only=True)
    try:
        return store.intake_for_source(source_id)
    finally:
        store.close()


def _spool_files(config) -> list:
    spool = Path(config["db_base_path"]) / "spool"
    return sorted(spool.iterdir()) if spool.exists() else []


def _upload(api, secret: str, key: str, file_type: str = "md", metadata: str | None = None):
    """POST /v1/upsert/bytes with a small file, as a host sends it."""
    data = {"key": key, "file_type": file_type}
    if metadata is not None:
        data["metadata"] = metadata
    return api.post(
        "/v1/upsert/bytes",
        headers=_auth(secret),
        files={"file": ("item", b"# Notes\n", "application/octet-stream")},
        data=data,
    )


# ---------------------------------------------------------------------------
# Bytes upserts under a URI key
# ---------------------------------------------------------------------------

def test_a_declared_source_submits_bytes_under_its_uri(api, config):
    """A declared connector's source is accepted with its URI as the key, and the bytes are spooled."""
    response = _upload(api, DECLARED_SECRET, DECLARED_KEY)

    assert response.status_code == 202
    rows = _intake_rows(config, DECLARED_SOURCE)
    assert [(row["kind"], row["key"], row["file_type"]) for row in rows] == [("upsert", DECLARED_KEY, "md")]
    assert len(_spool_files(config)) == 1


def test_the_web_source_submits_an_https_key(api, config):
    """The web connector's source is accepted with an https URL as the key, with its declared file type."""
    response = _upload(api, WEB_SECRET, WEB_KEY, file_type="html")

    assert response.status_code == 202
    rows = _intake_rows(config, WEB_SOURCE)
    assert [(row["key"], row["file_type"]) for row in rows] == [(WEB_KEY, "html")]


@pytest.mark.parametrize(("secret", "key"), [
    (DECLARED_SECRET, "https://www.example.test/docs/guide"),   # a scheme the declared connector does not own
    (WEB_SECRET, DECLARED_KEY),                                 # a scheme the web connector does not own
    (DECLARED_SECRET, "/srv/nas/owner-a/notes.md"),             # an absolute path is not a submitted key
    (DECLARED_SECRET, "ragnart://proj-1/notes.md"),             # a managed-file key belongs to a filesystem source
    (WEB_SECRET, "claude-session://abc"),                       # a session key belongs to a claude_code source
])
def test_a_key_outside_the_connectors_schemes_is_422_and_nothing_is_spooled(api, config, secret, key):
    """A key whose scheme the source's connector does not own is refused with 422, and records nothing."""
    response = _upload(api, secret, key)

    assert response.status_code == 422
    assert "outside" in response.json()["detail"]
    assert _spool_files(config) == []
    assert _intake_rows(config, DECLARED_SOURCE) == []
    assert _intake_rows(config, WEB_SOURCE) == []


@pytest.mark.parametrize(("secret", "key"), [
    (DECLARED_SECRET, "examplestore://"),        # no rest after '://'
    (DECLARED_SECRET, "examplestore:/collection-a/item-1"),  # no '://'
    (DECLARED_SECRET, "examplestore:collection-a/item-1"),
    (WEB_SECRET, "https://"),
])
def test_a_malformed_uri_key_is_422(api, config, secret, key):
    """A key is an absolute URI: a scheme, '://', and a non-empty rest (D72). Anything else is refused."""
    response = _upload(api, secret, key)

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_a_source_whose_connector_declares_hosts_only_takes_its_derived_composites_and_no_plain_url(api, config):
    """
    A declared connector with hosts and no schemes owns its derived composites (D102), not a plain https key: a plain
    https key is refused, and the message names the composite schemes the source takes.
    """
    response = _upload(api, HOSTS_SECRET, "https://www.example.test/docs/guide")

    assert response.status_code == 422
    assert "examplehosts+https://" in response.json()["detail"]
    assert _spool_files(config) == []


# ---------------------------------------------------------------------------
# Origin metadata
# ---------------------------------------------------------------------------

def test_an_origin_uri_other_than_the_key_is_422_and_nothing_is_spooled(api, config):
    """For a submitted key the key is the identity, so an origin_uri naming another URI is refused."""
    metadata = '{"origin_uri": "https://elsewhere.example.test/other"}'
    response = _upload(api, DECLARED_SECRET, DECLARED_KEY, metadata=metadata)

    assert response.status_code == 422
    assert "must equal the key" in response.json()["detail"]
    assert _spool_files(config) == []


def test_an_origin_uri_equal_to_the_key_and_the_origin_fields_are_stored(api, config):
    """The origin fields of a submitted item travel in the intake row's metadata, with origin_uri equal to the key."""
    metadata = (f'{{"origin_uri": "{DECLARED_KEY}", "origin_title": "Item one", '
                '"origin_at": "2026-12-01T10:00:00+00:00"}')
    response = _upload(api, DECLARED_SECRET, DECLARED_KEY, metadata=metadata)

    assert response.status_code == 202
    row = _intake_rows(config, DECLARED_SOURCE)[0]
    assert row["metadata"] == {
        "origin_uri": DECLARED_KEY, "origin_title": "Item one", "origin_at": "2026-12-01T10:00:00+00:00",
    }


def test_origin_title_alone_is_accepted_without_an_origin_uri(api, config):
    """origin_uri may be omitted: the registry sets it to the key when the item is ingested."""
    response = _upload(api, WEB_SECRET, WEB_KEY, file_type="html", metadata='{"origin_title": "Guide"}')

    assert response.status_code == 202
    assert _intake_rows(config, WEB_SOURCE)[0]["metadata"] == {"origin_title": "Guide"}


def test_a_label_is_refused_for_a_submitted_key(api, config):
    """A label is a notebook reference (D47). A submitted item has none, so a label is refused."""
    response = _upload(api, DECLARED_SECRET, DECLARED_KEY, metadata='{"label": "Resource-1"}')

    assert response.status_code == 422
    assert _spool_files(config) == []


def test_a_text_upsert_from_a_submitted_source_is_422(api, config):
    """A submitted source sends bytes. Its text route is refused, as a filesystem source's is."""
    response = api.post(
        "/v1/upsert/text", headers=_auth(DECLARED_SECRET),
        json={"key": DECLARED_KEY, "text": "some text"},
    )

    assert response.status_code == 422
    assert _intake_rows(config, DECLARED_SOURCE) == []


# ---------------------------------------------------------------------------
# Delete, change, and the existing source kinds
# ---------------------------------------------------------------------------

def test_delete_removes_a_submitted_item_by_its_uri(api, config):
    """The delete route accepts a submitted key of its own source and records a delete row for it."""
    response = api.post("/v1/delete", headers=_auth(WEB_SECRET), json={"key": WEB_KEY})

    assert response.status_code == 202
    rows = _intake_rows(config, WEB_SOURCE)
    assert [(row["kind"], row["key"]) for row in rows] == [("delete", WEB_KEY)]


def test_delete_of_a_key_outside_the_connectors_schemes_is_422(api, config):
    """The delete route applies the same key rule as an upsert: another scheme is refused."""
    response = api.post("/v1/delete", headers=_auth(WEB_SECRET), json={"key": DECLARED_KEY})

    assert response.status_code == 422
    assert _intake_rows(config, WEB_SOURCE) == []


def test_a_submitted_item_never_changes_its_key(api, config):
    """A submitted item is keyed by its URI, which is also its origin, so a change of key is refused."""
    response = api.post(
        "/v1/change-key", headers=_auth(DECLARED_SECRET),
        json={"key": DECLARED_KEY, "new_key": "examplestore://collection-a/item-2"},
    )

    assert response.status_code == 422
    assert _intake_rows(config, DECLARED_SOURCE) == []


def test_a_filesystem_source_still_takes_only_absolute_paths(api, config):
    """The filesystem source keeps its namespace: a URI key is refused, an absolute path is accepted."""
    refused = _upload(api, MBP_SECRET, DECLARED_KEY)
    accepted = _upload(api, MBP_SECRET, "/srv/nas/owner-a/notes.md")

    assert refused.status_code == 422
    assert "outside the MBP namespace" in refused.json()["detail"]
    assert accepted.status_code == 202


def test_a_claude_code_source_still_takes_only_session_keys(api, config):
    """The claude_code source keeps its namespace: a submitted URI is refused as outside it."""
    response = api.post(
        "/v1/upsert/text", headers=_auth(CLAUDE_SECRET),
        json={"key": DECLARED_KEY, "text": "some text"},
    )

    assert response.status_code == 422
    assert "outside the claude-MBP namespace" in response.json()["detail"]


def test_a_source_whose_connector_is_no_longer_declared_takes_no_bytes(seeded, api, config):
    """A source of a connector that the configuration does not declare (any more) cannot submit bytes."""
    store = StoreDB(store_db_path(config))
    store.register_source("retired-src", "retired-type", "endpoint", CONFIGURED_OWNER, _sha256("retired-secret"))
    store.close()

    response = _upload(api, "retired-secret", "examplestore://collection-a/item-3")

    assert response.status_code == 422
    assert _spool_files(config) == []


@pytest.mark.parametrize("headers", [{}, {"Authorization": f"Bearer {WRONG}"}])
def test_a_submitted_source_without_its_secret_is_401(api, config, headers):
    """Authentication is unchanged: a missing or wrong secret is 401 for a submitted source as for any other."""
    response = api.post(
        "/v1/upsert/bytes", headers=headers,
        files={"file": ("item", b"# Notes\n", "application/octet-stream")},
        data={"key": DECLARED_KEY, "file_type": "md"},
    )

    assert response.status_code == 401
    assert _spool_files(config) == []
