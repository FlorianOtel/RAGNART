"""
Tests for utils/rag_origin_migrate.py (LF-8, D97): the registry-side rewrite of origin_uri and of submitted items' keys.

Qdrant is a real in-memory client (qdrant_client's local mode) and the store is a real StoreDB on a temporary file, so
the payload filters, set_payload and the store transaction run as they do in production. Placeholders only: example.invalid.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from conftest import TEST_ALIAS, answer_alias
from ragnart.config import load_config, store_db_path
from ragnart.lock import EXIT_LOCK_HELD
from ragnart.schema import FIELD_FILE_NAME, FIELD_ORIGIN_URI, FIELD_SOURCE_ID, FIELD_SOURCE_PATH
from ragnart.store import StoreDB

REPO_ROOT = Path(__file__).resolve().parent.parent
COLLECTION = "test-documents"
SOURCE = "src-a"
OTHER = "src-b"
OLD = "slack://team.example.invalid/C1/p1"
NEW = "slack+https://team.example.invalid/archives/C1/p1"
OTHER_OLD = "slack://team.example.invalid/C1/p2"
OTHER_NEW = "slack+https://team.example.invalid/archives/C1/p2"
NAS_PATH = "/mnt/nas/owner/notes.md"
TIMESTAMP = "2026-12-01T00:00:00+00:00"


@pytest.fixture
def migrate(monkeypatch):
    """Load utils/rag_origin_migrate.py as a module. It is a script, not a package."""
    name = "rag_origin_migrate"
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "utils" / "rag_origin_migrate.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def client():
    qdrant = QdrantClient(":memory:")
    qdrant.create_collection(COLLECTION, vectors_config=VectorParams(size=2, distance=Distance.COSINE))
    yield qdrant
    qdrant.close()


@pytest.fixture
def store(tmp_path):
    db = StoreDB(str(tmp_path / "store.db"))
    yield db
    db.close()


_next_id = iter(range(1, 10_000))


def add_point(client, source_id: str, source_path: str, origin_uri: str | None = None) -> None:
    """One point of an item: the payload the registry writes for a chunk."""
    payload = {
        FIELD_SOURCE_ID: source_id,
        FIELD_SOURCE_PATH: source_path,
        FIELD_FILE_NAME: source_path.rsplit("/", 1)[-1],
    }
    if origin_uri is not None:
        payload[FIELD_ORIGIN_URI] = origin_uri
    client.upsert(COLLECTION, points=[PointStruct(id=next(_next_id), vector=[0.1, 0.2], payload=payload)], wait=True)


def add_intake(store, request_id: str, source_id: str, key: str, new_key: str | None = None) -> None:
    """One intake row, as the intake queue keeps it: the request's source and key."""
    store._conn.execute(
        "INSERT INTO intake (id, source_id, kind, key, new_key, status, created_at, updated_at) "
        "VALUES (?, ?, 'upsert', ?, ?, 'completed', ?, ?)",
        (request_id, source_id, key, new_key, TIMESTAMP, TIMESTAMP),
    )
    store._conn.commit()


def points(client, source_path: str | None = None, origin_uri: str | None = None) -> list[dict]:
    """The payloads of the points matching a source_path and/or an origin_uri."""
    from qdrant_client.models import FieldCondition, Filter, MatchValue

    must = []
    if source_path is not None:
        must.append(FieldCondition(key=FIELD_SOURCE_PATH, match=MatchValue(value=source_path)))
    if origin_uri is not None:
        must.append(FieldCondition(key=FIELD_ORIGIN_URI, match=MatchValue(value=origin_uri)))
    found, _offset = client.scroll(COLLECTION, scroll_filter=Filter(must=must), with_payload=True, limit=1000)
    return [point.payload for point in found]


def intake_keys(store) -> list[tuple[str, str | None]]:
    rows = store._conn.execute("SELECT key, new_key FROM intake ORDER BY id").fetchall()
    return [(row[0], row[1]) for row in rows]


def submitted_item(client, store) -> None:
    """A submitted item whose key is its origin URI: two points under OLD, the intake row, and its origin."""
    add_point(client, SOURCE, OLD, OLD)
    add_point(client, SOURCE, OLD, OLD)
    add_intake(store, "req-1", SOURCE, OLD)


# ---------------------------------------------------------------------------
# The plan
# ---------------------------------------------------------------------------

def test_the_plan_of_a_submitted_item_counts_its_points_origins_and_store_rows(migrate, client, store):
    submitted_item(client, store)

    plan = migrate.plan_pair(client, COLLECTION, store, OLD, NEW)

    assert plan["collision"] is False
    assert plan["sources"] == [{"source_id": SOURCE, "old_points": 2, "new_points": 0}]
    assert plan["origin_points"] == 2


def test_a_dry_run_writes_nothing(migrate, client, store):
    submitted_item(client, store)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW)], apply=False)

    assert code == 0
    assert len(points(client, source_path=OLD)) == 2
    assert intake_keys(store) == [(OLD, None)]


def test_a_source_with_points_under_both_keys_is_a_collision(migrate, client, store):
    submitted_item(client, store)
    add_point(client, SOURCE, NEW, NEW)

    plan = migrate.plan_pair(client, COLLECTION, store, OLD, NEW)

    assert plan["collision"] is True


# ---------------------------------------------------------------------------
# The apply
# ---------------------------------------------------------------------------

def test_apply_moves_the_key_and_the_origin_and_the_store_rows(migrate, client, store):
    submitted_item(client, store)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW)], apply=True)

    assert code == 0
    moved = points(client, source_path=NEW)
    assert len(moved) == 2
    assert all(payload[FIELD_FILE_NAME] == "p1" for payload in moved)
    assert all(payload[FIELD_ORIGIN_URI] == NEW for payload in moved)
    assert points(client, source_path=OLD) == []
    assert points(client, origin_uri=OLD) == []
    assert intake_keys(store) == [(NEW, None)]


def test_apply_rewrites_the_origin_of_a_point_whose_item_has_another_key(migrate, client, store):
    add_point(client, OTHER, NAS_PATH, OLD)
    add_point(client, OTHER, NAS_PATH, None)

    migrate.run(client, COLLECTION, store, [(OLD, NEW)], apply=True)

    origins = [payload.get(FIELD_ORIGIN_URI) for payload in points(client, source_path=NAS_PATH)]
    assert sorted(origins, key=str) == [None, NEW]
    assert points(client, source_path=NEW) == []


def test_a_second_apply_finds_nothing_to_do(migrate, client, store):
    submitted_item(client, store)
    migrate.run(client, COLLECTION, store, [(OLD, NEW)], apply=True)

    plan = migrate.plan_pair(client, COLLECTION, store, OLD, NEW)

    assert plan["sources"] == [] and plan["origin_points"] == 0
    assert migrate.run(client, COLLECTION, store, [(OLD, NEW)], apply=True) == 0
    assert intake_keys(store) == [(NEW, None)]


def test_a_rerun_after_the_points_moved_but_before_the_store_rows_fixes_the_store(migrate, client, store):
    add_point(client, SOURCE, NEW, NEW)
    add_point(client, SOURCE, NEW, NEW)
    add_intake(store, "req-1", SOURCE, OLD)

    plan = migrate.plan_pair(client, COLLECTION, store, OLD, NEW)
    assert plan["collision"] is False
    migrate.apply_pair(client, COLLECTION, store, plan)

    assert intake_keys(store) == [(NEW, None)]
    assert len(points(client, source_path=NEW)) == 2


def test_a_new_key_of_a_change_key_row_is_rewritten_too(migrate, client, store):
    add_point(client, SOURCE, OLD, OLD)
    add_intake(store, "req-1", SOURCE, "some-earlier-key", OLD)

    migrate.run(client, COLLECTION, store, [(OLD, NEW)], apply=True)

    assert intake_keys(store) == [("some-earlier-key", NEW)]


def test_a_collision_in_one_source_skips_the_pair_for_every_source(migrate, client, store):
    submitted_item(client, store)
    add_point(client, OTHER, OLD, OLD)
    add_point(client, OTHER, NEW, NEW)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW)], apply=True)

    assert code == 1
    assert len(points(client, source_path=OLD)) == 3
    assert intake_keys(store) == [(OLD, None)]


def test_an_origin_only_pair_may_share_a_new_uri_with_a_key_pair(migrate, client, store):
    submitted_item(client, store)
    add_point(client, OTHER, NAS_PATH, OTHER_OLD)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW), (OTHER_OLD, NEW)], apply=True)

    assert code == 0
    assert len(points(client, source_path=NEW)) == 2
    assert len(points(client, origin_uri=NEW)) == 3
    assert points(client, origin_uri=OTHER_OLD) == []
    assert intake_keys(store) == [(NEW, None)]


def test_a_shared_new_uri_whose_two_old_uris_are_keys_in_one_source_is_a_collision(migrate, client, store):
    submitted_item(client, store)
    add_point(client, SOURCE, OTHER_OLD, OTHER_OLD)
    add_intake(store, "req-2", SOURCE, OTHER_OLD)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW), (OTHER_OLD, NEW)], apply=True)

    assert code == 1
    assert len(points(client, source_path=OLD)) == 2
    assert len(points(client, source_path=OTHER_OLD)) == 1
    assert intake_keys(store) == [(OLD, None), (OTHER_OLD, None)]


def test_a_shared_new_uri_whose_old_uris_are_keys_in_two_sources_is_applied(migrate, client, store):
    submitted_item(client, store)
    add_point(client, OTHER, OTHER_OLD, OTHER_OLD)
    add_intake(store, "req-2", OTHER, OTHER_OLD)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW), (OTHER_OLD, NEW)], apply=True)

    assert code == 0
    assert len(points(client, source_path=NEW)) == 3
    assert intake_keys(store) == [(NEW, None), (NEW, None)]


def test_a_dry_run_totals_the_planned_counts_as_to_apply(migrate, client, store, capsys):
    submitted_item(client, store)
    add_point(client, OTHER, NAS_PATH, OTHER_OLD)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW), (OTHER_OLD, OTHER_NEW)], apply=False)

    out = capsys.readouterr().out
    assert code == 0
    assert "pairs: 2, collisions: 0, to apply: key points 2, origin points 3, store rows 1" in out
    assert "would change: " + OLD in out


def test_a_dry_run_skips_a_collision_in_the_totals(migrate, client, store, capsys):
    submitted_item(client, store)
    add_point(client, SOURCE, NEW, NEW)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW)], apply=False)

    out = capsys.readouterr().out
    assert code == 1
    assert "pairs: 1, collisions: 1, to apply: key points 0, origin points 0, store rows 0" in out


def test_two_unrelated_pairs_are_both_applied(migrate, client, store):
    submitted_item(client, store)
    add_point(client, OTHER, OTHER_OLD, OTHER_OLD)
    add_intake(store, "req-2", OTHER, OTHER_OLD)

    code = migrate.run(client, COLLECTION, store, [(OLD, NEW), (OTHER_OLD, OTHER_NEW)], apply=True)

    assert code == 0
    assert intake_keys(store) == [(NEW, None), (OTHER_NEW, None)]


# ---------------------------------------------------------------------------
# The command line (main): the registry's alias, the store and the ingestion lock
# ---------------------------------------------------------------------------

def _add_alias_point(client, source_path: str, origin_uri: str) -> None:
    """One point of a submitted item in the collection the alias names (main reads through the alias)."""
    payload = {FIELD_SOURCE_ID: SOURCE, FIELD_SOURCE_PATH: source_path, FIELD_FILE_NAME: "p1", FIELD_ORIGIN_URI: origin_uri}
    client.upsert(TEST_ALIAS, points=[PointStruct(id=next(_next_id), vector=[0.1, 0.2], payload=payload)], wait=True)


def _alias_points(client) -> list[dict]:
    found, _offset = client.scroll(TEST_ALIAS, with_payload=True, limit=1000)
    return sorted((point.payload for point in found), key=lambda payload: payload[FIELD_SOURCE_PATH])


@pytest.fixture
def main_env(migrate, ragnart_config, monkeypatch, tmp_path):
    """
    The fixture configuration, a registry collection under the alias (answer_alias makes check_alias pass), a store with
    one submitted item (two points and its intake row) under OLD, a one-pair map, and a recorder in place of the lock.
    """
    client = answer_alias(QdrantClient(":memory:"))
    client.create_collection(TEST_ALIAS, vectors_config=VectorParams(size=2, distance=Distance.COSINE))
    monkeypatch.setattr(migrate, "get_client", lambda url: client)
    lock_calls: list[str] = []
    monkeypatch.setattr(migrate, "acquire_or_exit", lambda path: lock_calls.append(path))

    cfg = load_config()
    store_path = store_db_path(cfg)
    store = StoreDB(store_path)
    add_intake(store, "req-1", SOURCE, OLD)
    store.close()
    _add_alias_point(client, OLD, OLD)
    _add_alias_point(client, OLD, OLD)

    map_path = tmp_path / "origins.tsv"
    map_path.write_text(f"{OLD}\t{NEW}\n", encoding="utf-8")
    return SimpleNamespace(client=client, store_path=store_path, lock_calls=lock_calls, map_path=str(map_path))


def test_apply_through_main_rewrites_under_the_lock_and_exits_0(migrate, main_env):
    code = migrate.main(["--map", main_env.map_path, "--apply"])

    assert code == 0
    assert len(main_env.lock_calls) == 1
    assert [payload[FIELD_ORIGIN_URI] for payload in _alias_points(main_env.client)] == [NEW, NEW]
    assert all(payload[FIELD_SOURCE_PATH] == NEW for payload in _alias_points(main_env.client))
    store = StoreDB(main_env.store_path)
    try:
        assert intake_keys(store) == [(NEW, None)]
    finally:
        store.close()


def test_apply_with_the_ingestion_lock_held_exits_75_and_writes_nothing(migrate, main_env, monkeypatch):
    def refuse_lock(lock_path: str) -> None:
        sys.exit(EXIT_LOCK_HELD)

    monkeypatch.setattr(migrate, "acquire_or_exit", refuse_lock)
    points_before = _alias_points(main_env.client)

    with pytest.raises(SystemExit) as exc_info:
        migrate.main(["--map", main_env.map_path, "--apply"])

    assert exc_info.value.code == EXIT_LOCK_HELD
    assert _alias_points(main_env.client) == points_before
    store = StoreDB(main_env.store_path)
    try:
        assert intake_keys(store) == [(OLD, None)]
    finally:
        store.close()
