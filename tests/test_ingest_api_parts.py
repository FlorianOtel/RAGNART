"""
Tests for POST /v1/upsert/parts (D91): a multi-part item of a submitted connector, sent as several files under one key.

The API tests check the route's authentication, key, metadata and type rules, its caps, and what it spools (one folder
per request with part files and a manifest, no client file name used as a path). The end-to-end tests submit through the
API, run the intake worker over the row, and check the one item the registry writes: its chunks named by their part, and
the part the registry skips. The client test sends through the real RegistryClient to the API. Everything runs against
tmp files and a mocked Qdrant client; the embedder is a stub. No live service is reached.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

import ragnart.ingest_api as ingest_api
from conftest import TEST_ALIAS, TEST_RAG_MODEL, answer_alias, write_test_config
from ragnart import ingest, intake_worker
from ragnart.config import load_config, store_db_path
from ragnart.endpoint_client import RegistryClient
from ragnart.schema import FIELD_PART_INDEX, FIELD_PART_TITLE, FIELD_PART_URI, FIELD_SKIPPED_PARTS
from ragnart.store import StoreDB


DECLARED_SECRET = "declared-secret-for-tests"
MBP_SECRET = "mbp-secret-for-tests"
CLAUDE_SECRET = "claude-secret-for-tests"
WEB_SECRET = "web-secret-for-tests"
WRONG = "not-a-secret-the-registry-knows"

CONFIGURED_OWNER = "owner-a"
DECLARED_TYPE = "examplestore"
DECLARED_SCHEME = "examplestore"
DECLARED_SOURCE = "examplestore-src"
MBP_SOURCE = "MBP"
WEB_SOURCE = "web-MBP"
DECLARED_KEY = "examplestore://collection-a/item-1"
PART_A = "examplestore://collection-a/item-1/attachment/a"
PART_B = "examplestore://collection-a/item-1/attachment/b"
PART_C = "examplestore://collection-a/item-1/attachment/c"

# Pipeline-side settings for the worker. The embedder is stubbed, so the URL is never reached.
RAG_CFG = {
    "embedding_model": TEST_RAG_MODEL["embedding_model"],
    "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {"max_text_file_size_bytes": 5_000_000, "fffd_ratio_threshold": 0.005, "max_chunks_per_item": 5000},
}

MD_ALPHA = b"# Alpha\n\nThe first part says alpha, in a short note.\n"
CSV_BETA = b"name,value\nbeta,2\n"
JSONL_GAMMA = b'{"unsupported": true}\n'


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _auth(secret: str) -> dict:
    return {"Authorization": f"Bearer {secret}"}


@pytest.fixture
def config(ragnart_config) -> dict:
    """Owners, admission and conversion caps (3 parts, 1000 bytes in all, 1000 bytes per text-like part), two connectors."""
    cfg = {
        "rag": {
            "admission": {
                "max_text_file_size_bytes": 1000,
                "max_chunks_per_item": 5000,
                "fffd_ratio_threshold": 0.005,
                "max_parts_per_item": 3,
            },
            "conversion": {"fetch_max_total_bytes": 1000},
            # jsonl is a type the registry accepts but no part parser reads: a part of it is skipped.
            "scanner": {"include_extensions": [".md", ".csv", ".pdf", ".jsonl"]},
        },
        "users": {"example-user": {"owner": CONFIGURED_OWNER, "nfs_roots": ["/srv/nas/owner-a"]}},
        "shared": {"owner": "shared", "nfs_roots": ["/srv/nas/shared"]},
        "connectors": [
            {"type": DECLARED_TYPE, "schemes": [DECLARED_SCHEME], "fetcher": "fetchers/examplestore.py:fetch"},
        ],
    }
    write_test_config(ragnart_config, cfg)
    return load_config()


@pytest.fixture
def seeded(config):
    """A filesystem source, a web source and a declared-connector source, each with its own secret."""
    store = StoreDB(store_db_path(config))
    store.register_source(MBP_SOURCE, "filesystem", "endpoint", CONFIGURED_OWNER, _sha256(MBP_SECRET))
    store.register_source(WEB_SOURCE, "web", "endpoint", CONFIGURED_OWNER, _sha256(WEB_SECRET))
    store.register_source(DECLARED_SOURCE, DECLARED_TYPE, "endpoint", CONFIGURED_OWNER, _sha256(DECLARED_SECRET))
    store.close()
    return config


@pytest.fixture
def qdrant(monkeypatch) -> MagicMock:
    client = answer_alias(MagicMock(name="qdrant_client"))
    monkeypatch.setattr(ingest_api, "get_client", lambda url, timeout=60: client)
    return client


@pytest.fixture
def api(seeded, qdrant):
    """A TestClient whose lifespan has run: the store is open and the spool directory exists."""
    with TestClient(ingest_api.app) as client:
        yield client


@pytest.fixture
def embedder(monkeypatch):
    """No sparse vectors and a stub embedder, so the worker needs no Qdrant index and no model."""
    monkeypatch.setattr(ingest, "_is_sparse_ready", lambda _client, _name: False)
    embed = AsyncMock(side_effect=lambda texts, **_kwargs: [[0.1, 0.2, 0.3, 0.4] for _ in texts])
    monkeypatch.setattr(ingest, "embed_batch", embed)
    return embed


def _intake_rows(config, source_id: str) -> list[dict]:
    store = StoreDB(store_db_path(config), read_only=True)
    try:
        return store.intake_for_source(source_id)
    finally:
        store.close()


def _spool_folders(config) -> list:
    spool = Path(config["db_base_path"]) / "spool"
    return sorted(spool.iterdir()) if spool.exists() else []


def _submit(api, secret: str, parts: list[tuple[str, bytes]], *, key: str = DECLARED_KEY,
            entries=None, **fields):
    """
    POST /v1/upsert/parts with one file per (name, bytes) pair. entries is the parts_metadata list (or a raw string, sent
    as it is); by default each part's type is its name's extension, its URI is key plus its index, and it has no title.
    """
    if entries is None:
        entries = [
            {"file_type": name.rsplit(".", 1)[-1], "part_uri": f"{key}/attachment/{index}", "title": None}
            for index, (name, _data) in enumerate(parts)
        ]
    raw = entries if isinstance(entries, str) else json.dumps(entries)
    data = {"key": key, "parts_metadata": raw, **fields}
    files = [("files", (name, data_bytes, "application/octet-stream")) for name, data_bytes in parts]
    return api.post("/v1/upsert/parts", headers=_auth(secret), files=files, data=data)


# ---------------------------------------------------------------------------
# Authentication and the source
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("header", [
    {},
    {"Authorization": f"Bearer {WRONG}"},
    {"Authorization": "Basic Zm9vOmJhcg=="},
])
def test_missing_or_wrong_token_is_401_and_nothing_is_spooled(api, config, header):
    files = [("files", ("a.md", MD_ALPHA, "application/octet-stream"))]
    data = {"key": DECLARED_KEY, "parts_metadata": json.dumps([{"file_type": "md", "part_uri": PART_A}])}
    response = api.post("/v1/upsert/parts", headers=header, files=files, data=data)

    assert response.status_code == 401
    assert _intake_rows(config, DECLARED_SOURCE) == []
    assert _spool_folders(config) == []


def test_a_filesystem_source_may_not_send_parts(api, config):
    response = _submit(api, MBP_SECRET, [("a.md", MD_ALPHA)], key="/srv/nas/owner-a/notes.md")

    assert response.status_code == 422
    assert "only a submitted-connector source" in response.json()["detail"]
    assert _spool_folders(config) == []


@pytest.mark.parametrize(("secret", "key"), [
    (DECLARED_SECRET, "https://www.example.test/docs/guide"),   # a scheme the declared connector does not own
    (WEB_SECRET, DECLARED_KEY),                                 # a scheme the web connector does not own
    (DECLARED_SECRET, "/srv/nas/owner-a/notes.md"),             # an absolute path is not a submitted key
])
def test_a_key_outside_the_connectors_schemes_is_422_and_nothing_is_spooled(api, config, secret, key):
    response = _submit(api, secret, [("a.md", MD_ALPHA)], key=key)

    assert response.status_code == 422
    assert "outside" in response.json()["detail"]
    assert _spool_folders(config) == []


def test_origin_uri_other_than_the_key_is_422(api, config):
    response = _submit(api, DECLARED_SECRET, [("a.md", MD_ALPHA)],
                       metadata=json.dumps({"origin_uri": PART_A}))

    assert response.status_code == 422
    assert "must equal the key" in response.json()["detail"]
    assert _spool_folders(config) == []


def test_a_metadata_field_outside_the_origin_fields_is_422(api, config):
    response = _submit(api, DECLARED_SECRET, [("a.md", MD_ALPHA)],
                       metadata=json.dumps({"source_id": "other"}))

    assert response.status_code == 422
    assert _spool_folders(config) == []


def test_a_fixed_owner_source_may_not_name_an_owner(api, config):
    response = _submit(api, DECLARED_SECRET, [("a.md", MD_ALPHA)], owner="example-user")

    assert response.status_code == 422
    assert _spool_folders(config) == []


def test_no_files_is_422(api, config):
    data = {"key": DECLARED_KEY, "parts_metadata": "[]"}
    response = api.post("/v1/upsert/parts", headers=_auth(DECLARED_SECRET), data=data)

    assert response.status_code == 422
    assert _spool_folders(config) == []


# ---------------------------------------------------------------------------
# parts_metadata: alignment and each entry's checks
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("entries", [
    [{"file_type": "md", "part_uri": PART_A}],                                         # one entry for two files
    [{"file_type": "md", "part_uri": PART_A}] * 3,                                     # three entries for two files
    "not json",
    '{"file_type": "md", "part_uri": "x"}',                                            # an object, not an array
    ["md", "csv"],                                                                     # entries that are not objects
    [{"file_type": "md", "part_uri": PART_A, "name": "a.md"}, {"file_type": "csv", "part_uri": PART_B}],
    [{"part_uri": PART_A}, {"file_type": "csv", "part_uri": PART_B}],                  # no file_type
    [{"file_type": "md", "part_uri": "  "}, {"file_type": "csv", "part_uri": PART_B}],  # an empty part URI
    [{"file_type": "md", "part_uri": PART_A, "title": 3}, {"file_type": "csv", "part_uri": PART_B}],
    [{"file_type": "exe", "part_uri": PART_A}, {"file_type": "csv", "part_uri": PART_B}],  # not an accepted type
    [{"file_type": "../md", "part_uri": PART_A}, {"file_type": "csv", "part_uri": PART_B}],
])
def test_a_misaligned_or_malformed_parts_metadata_is_422_and_nothing_is_spooled(api, config, entries):
    response = _submit(api, DECLARED_SECRET, [("a.md", MD_ALPHA), ("b.csv", CSV_BETA)], entries=entries)

    assert response.status_code == 422
    assert _intake_rows(config, DECLARED_SOURCE) == []
    assert _spool_folders(config) == []


# ---------------------------------------------------------------------------
# Caps: refused before anything is spooled where the sizes are known
# ---------------------------------------------------------------------------

def test_more_parts_than_the_cap_is_413_and_nothing_is_spooled(api, config):
    parts = [(f"p{index}.md", MD_ALPHA) for index in range(4)]
    response = _submit(api, DECLARED_SECRET, parts)

    assert response.status_code == 413
    assert "3-part cap" in response.json()["detail"]
    assert _spool_folders(config) == []


def test_parts_totalling_more_than_the_byte_cap_are_413_and_nothing_is_spooled(api, config):
    big = b"# Big\n" + b"x" * 600
    response = _submit(api, DECLARED_SECRET, [("a.pdf", big), ("b.pdf", big)])

    assert response.status_code == 413
    assert "fetch_max_total_bytes" in response.json()["detail"]
    assert _spool_folders(config) == []


def test_a_text_like_part_over_the_per_file_cap_is_413_and_nothing_is_spooled(api, config):
    response = _submit(api, DECLARED_SECRET, [("a.md", b"# Big\n" + b"x" * 1500), ("b.csv", CSV_BETA)])

    assert response.status_code == 413
    assert _spool_folders(config) == []


# ---------------------------------------------------------------------------
# What is spooled: one folder per request, server-chosen names, a manifest, one intake row
# ---------------------------------------------------------------------------

def test_parts_upsert_is_accepted_and_spooled_as_one_folder_with_a_manifest(api, config):
    entries = [
        {"file_type": "md", "part_uri": PART_A, "title": "Alpha"},
        {"file_type": "csv", "part_uri": PART_B, "title": None},
    ]
    response = _submit(api, DECLARED_SECRET, [("alpha.md", MD_ALPHA), ("beta.csv", CSV_BETA)], entries=entries,
                       metadata=json.dumps({"origin_title": "Item one"}))

    assert response.status_code == 202
    assert response.json()["status"] == "received"
    rows = _intake_rows(config, DECLARED_SOURCE)
    assert [(row["kind"], row["key"], row["file_type"]) for row in rows] == [("upsert", DECLARED_KEY, None)]
    folder = Path(rows[0]["spool_path"])
    assert folder.is_dir() and folder.parent == _spool_folders(config)[0].parent
    assert sorted(path.name for path in folder.iterdir()) == ["manifest.json", "part-0", "part-1"]
    assert (folder / "part-0").read_bytes() == MD_ALPHA
    assert (folder / "part-1").read_bytes() == CSV_BETA
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert manifest == {"parts": [
        {"file": "part-0", "file_type": "md", "part_uri": PART_A, "title": "Alpha"},
        {"file": "part-1", "file_type": "csv", "part_uri": PART_B, "title": None},
    ]}
    assert rows[0]["metadata"] == {"origin_title": "Item one"}


def test_client_file_names_are_never_used_as_paths(api, config, tmp_path):
    escape = tmp_path / "escape.md"
    names = ["../../escape.md", "/tmp/absolute.md"]
    response = _submit(api, DECLARED_SECRET, [(names[0], MD_ALPHA), (names[1], CSV_BETA)],
                       entries=[{"file_type": "md", "part_uri": PART_A}, {"file_type": "csv", "part_uri": PART_B}])

    assert response.status_code == 202
    [folder] = _spool_folders(config)
    assert sorted(path.name for path in folder.iterdir()) == ["manifest.json", "part-0", "part-1"]
    assert not escape.exists()


def test_a_multi_part_upload_leaves_no_folder_when_the_store_refuses(api, config, monkeypatch):
    def refuse(*args, **kwargs):
        raise RuntimeError("store is down")

    monkeypatch.setattr(ingest_api.app.state.store, "insert_intake", refuse)
    with pytest.raises(RuntimeError):
        _submit(api, DECLARED_SECRET, [("a.md", MD_ALPHA), ("b.csv", CSV_BETA)])

    assert _spool_folders(config) == []


# ---------------------------------------------------------------------------
# End to end: the API, then the intake worker, for one submitted multi-part item
# ---------------------------------------------------------------------------

def _three_parts(api):
    """Two supported parts and one unsupported part, under the declared connector's key."""
    entries = [
        {"file_type": "md", "part_uri": PART_A, "title": "Alpha"},
        {"file_type": "csv", "part_uri": PART_B, "title": None},
        {"file_type": "jsonl", "part_uri": PART_C, "title": "Gamma"},
    ]
    return _submit(api, DECLARED_SECRET, [("a.md", MD_ALPHA), ("b.csv", CSV_BETA), ("c.jsonl", JSONL_GAMMA)],
                   entries=entries)


def _drain(config, qdrant, rag_cfg=None):
    store = StoreDB(store_db_path(config))
    try:
        return asyncio.run(intake_worker.drain_intake(store, rag_cfg or RAG_CFG, qdrant, TEST_ALIAS))
    finally:
        store.close()


def _upserted_payloads(qdrant) -> list[dict]:
    return [point.payload for call in qdrant.upsert.call_args_list for point in call.kwargs["points"]]


def test_a_submitted_multi_part_item_is_one_item_with_part_tagged_chunks(api, config, qdrant, embedder):
    response = _three_parts(api)
    assert response.status_code == 202

    _drain(config, qdrant)

    [row] = _intake_rows(config, DECLARED_SOURCE)
    assert row["status"] == "completed"
    assert row["chunk_count"] > 0
    payloads = _upserted_payloads(qdrant)
    assert payloads and all(payload["source_path"] == DECLARED_KEY for payload in payloads)
    assert all(payload["file_type"] == "url" and payload["source_type"] == "external" for payload in payloads)
    assert {payload[FIELD_PART_URI] for payload in payloads} == {PART_A, PART_B}
    assert {payload[FIELD_PART_INDEX] for payload in payloads} == {0, 1}
    titles = {payload[FIELD_PART_URI]: payload[FIELD_PART_TITLE] for payload in payloads}
    assert titles == {PART_A: "Alpha", PART_B: ""}
    skipped = json.loads(payloads[0][FIELD_SKIPPED_PARTS])
    assert skipped == [{"part_uri": PART_C, "file_type": "jsonl", "reason": "unsupported item type: jsonl"}]
    assert all(json.loads(payload[FIELD_SKIPPED_PARTS]) == skipped for payload in payloads)
    assert _spool_folders(config) == []


def test_the_worker_removes_the_folder_once_the_item_is_completed(api, config, qdrant, embedder):
    _three_parts(api)
    [folder] = _spool_folders(config)

    _drain(config, qdrant)

    assert not folder.exists()


def test_a_malformed_manifest_fails_the_request_and_keeps_its_folder(api, config, qdrant, embedder):
    _three_parts(api)
    [folder] = _spool_folders(config)
    (folder / "manifest.json").write_text(json.dumps({"parts": [{"file": "../escape", "file_type": "md",
                                                                  "part_uri": PART_A}]}), encoding="utf-8")

    _drain(config, qdrant)

    [row] = _intake_rows(config, DECLARED_SOURCE)
    assert row["status"] == "failed"
    assert "part name" in row["error"]
    assert folder.is_dir()
    assert qdrant.upsert.call_count == 0


# ---------------------------------------------------------------------------
# The client: RegistryClient.upsert_parts through the real API
# ---------------------------------------------------------------------------

def test_the_endpoint_client_sends_parts_that_the_api_accepts(api, config, tmp_path):
    secret_file = tmp_path / "declared.secret"
    secret_file.write_text(DECLARED_SECRET + "\n", encoding="utf-8")
    alpha = tmp_path / "alpha.md"
    alpha.write_bytes(MD_ALPHA)
    client = RegistryClient("http://testserver", str(secret_file), http_client=api)

    result = client.upsert_parts(
        DECLARED_KEY,
        [(str(alpha), "md", PART_A, "Alpha"), (CSV_BETA, "csv", PART_B, None)],
        metadata={"origin_title": "Item one"},
    )

    assert result["status"] == "received"
    [row] = _intake_rows(config, DECLARED_SOURCE)
    folder = Path(row["spool_path"])
    assert (folder / "part-0").read_bytes() == MD_ALPHA
    assert (folder / "part-1").read_bytes() == CSV_BETA
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    assert [entry["part_uri"] for entry in manifest["parts"]] == [PART_A, PART_B]
    assert row["metadata"] == {"origin_title": "Item one"}
