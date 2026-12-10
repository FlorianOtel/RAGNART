"""
Tests for the registry-name rename of the identity key (v0.4b, pass 2 of the rename).

  - State migration 7 (ragnart/state.py) renames the meta key 'registrar_name' to 'registry_name' in rag_state.db.
  - Store migration 8 (ragnart/store.py) does the same rename in store.db, together with the sources kind rebuild.
  - The identity guard (ragnart/identity.py) reads the key under its new name, and still refuses a wrong name
    after the migration, on a scratch pre-migration pair (queue at version 6, store at version 7, both named 'home').
  - A read-only open of an older store refuses with the StoreOutdatedError message, which names the one-time setup
    tool (utils/rag_registry_setup.py), before any identity read. A read-only queue open has no version refusal (the
    source backfill dry-run reads an unmigrated queue on purpose); its identity check refuses an unnamed queue.

Every test runs on scratch files under tmp_path. The production databases are never opened.
"""

from __future__ import annotations

import sqlite3

import pytest

from ragnart import store as store_module
from ragnart.identity import RegistryIdentityError
from ragnart.state import StateDB
from ragnart.store import StoreDB, StoreOutdatedError

SETUP_TOOL = "utils/rag_registry_setup.py"


def _user_version(path: str) -> int:
    raw = sqlite3.connect(path)
    try:
        return raw.execute("PRAGMA user_version").fetchone()[0]
    finally:
        raw.close()


def _meta(path: str) -> dict[str, str]:
    raw = sqlite3.connect(path)
    try:
        return {row[0]: row[1] for row in raw.execute("SELECT key, value FROM meta")}
    finally:
        raw.close()


def _set_meta_key_and_version(path: str, key: str, version: int) -> None:
    """Turn a freshly built database into its pre-migration shape: the old meta key and an older user_version."""
    raw = sqlite3.connect(path)
    try:
        raw.execute("UPDATE meta SET key = ? WHERE key = 'registry_name'", (key,))
        raw.execute(f"PRAGMA user_version = {int(version)}")
        raw.commit()
    finally:
        raw.close()


def _open_store_at_version(path: str, version: int, monkeypatch) -> StoreDB:
    """Open a store that stops at `version`: only the migrations up to that version run."""
    with monkeypatch.context() as patch:
        upto = [m for m in store_module._MIGRATIONS if m[0] <= version]
        patch.setattr(store_module, "_MIGRATIONS", upto)
        return StoreDB(path)


def _pre_migration_pair(tmp_path, monkeypatch) -> tuple[str, str]:
    """
    A scratch queue at version 6 and a scratch store at version 7, both holding registrar_name='home'.

    This is the shape the live databases have before the pass-2 deploy.
    """
    state_path = str(tmp_path / "rag_state.db")
    store_path = str(tmp_path / "sqlite" / "store.db")
    state = StateDB(state_path)
    state._conn.execute("INSERT INTO meta (key, value) VALUES ('registry_name', 'home')")
    state._conn.commit()
    state.close()
    _set_meta_key_and_version(state_path, "registrar_name", 6)
    store = _open_store_at_version(store_path, 7, monkeypatch)
    store._conn.execute("INSERT INTO meta (key, value) VALUES ('registrar_name', 'home')")
    store._conn.execute(
        "INSERT INTO sources (id, connector, owner_binding, secret_hash, kind, owner) "
        "VALUES ('old-registry', 'filesystem', NULL, 'hash-r', 'registrar', NULL)"
    )
    store._conn.commit()
    store.close()
    return state_path, store_path


# ---------------------------------------------------------------------------
# State migration 7
# ---------------------------------------------------------------------------

def test_state_v6_queue_with_registry_name_ends_at_v7_with_registry_name(tmp_path) -> None:
    path = str(tmp_path / "rag_state.db")
    StateDB(path).close()
    _set_meta_key_and_version(path, "registrar_name", 6)
    raw = sqlite3.connect(path)
    raw.execute("INSERT INTO meta (key, value) VALUES ('registrar_name', 'X')")
    raw.commit()
    raw.close()
    assert _meta(path) == {"registrar_name": "X"}

    StateDB(path).close()

    assert _user_version(path) == 8
    assert _meta(path) == {"registry_name": "X"}


def test_state_migration_seven_leaves_a_queue_without_a_name_unchanged(tmp_path) -> None:
    path = str(tmp_path / "rag_state.db")
    StateDB(path).close()
    _set_meta_key_and_version(path, "registrar_name", 6)
    raw = sqlite3.connect(path)
    raw.execute("DELETE FROM meta")
    raw.commit()
    raw.close()

    StateDB(path).close()

    assert _user_version(path) == 8
    assert _meta(path) == {}


# ---------------------------------------------------------------------------
# Identity guard on the scratch pre-migration pair
# ---------------------------------------------------------------------------

def test_writable_open_with_the_same_name_succeeds_and_migrates_both(tmp_path, monkeypatch) -> None:
    state_path, store_path = _pre_migration_pair(tmp_path, monkeypatch)

    state = StateDB(state_path)
    try:
        state.check_or_set_identity("home")
    finally:
        state.close()
    store = StoreDB(store_path)
    try:
        store.check_or_set_identity("home")
    finally:
        store.close()

    assert _user_version(state_path) == 8
    assert _user_version(store_path) == store_module.latest_store_version() == 10
    assert _meta(state_path) == {"registry_name": "home"}
    assert _meta(store_path) == {"registry_name": "home"}
    assert _meta(store_path).get("registrar_name") is None


def test_writable_open_with_a_wrong_name_is_refused_and_nothing_is_overwritten(tmp_path, monkeypatch) -> None:
    state_path, store_path = _pre_migration_pair(tmp_path, monkeypatch)

    state = StateDB(state_path)
    try:
        with pytest.raises(RegistryIdentityError):
            state.check_or_set_identity("other")
    finally:
        state.close()
    store = StoreDB(store_path)
    try:
        with pytest.raises(RegistryIdentityError):
            store.check_or_set_identity("other")
    finally:
        store.close()

    assert _meta(state_path) == {"registry_name": "home"}
    assert _meta(store_path) == {"registry_name": "home"}


def test_read_only_identity_check_passes_for_the_right_name_after_migration(tmp_path, monkeypatch) -> None:
    state_path, store_path = _pre_migration_pair(tmp_path, monkeypatch)
    StateDB(state_path).close()
    StoreDB(store_path).close()

    reader = StoreDB(store_path, read_only=True)
    try:
        reader.check_identity_read_only("home")
        with pytest.raises(RegistryIdentityError):
            reader.check_identity_read_only("other")
    finally:
        reader.close()


def test_read_only_open_of_an_unmigrated_store_refuses_with_the_setup_tool_named(tmp_path, monkeypatch) -> None:
    _state_path, store_path = _pre_migration_pair(tmp_path, monkeypatch)

    with pytest.raises(StoreOutdatedError) as info:
        StoreDB(store_path, read_only=True)

    message = str(info.value)
    assert "schema version 7" in message
    assert SETUP_TOOL in message
    # The refusal happens before any identity read, and never migrates: the store is still at version 7.
    assert _user_version(store_path) == 7
    assert _meta(store_path) == {"registrar_name": "home"}


def test_read_only_identity_check_refuses_an_unmigrated_queue(tmp_path) -> None:
    # The queue has no version refusal on a read-only open (the source backfill dry-run reads it on purpose),
    # so the refusal comes from the identity check: a v6 queue holds registrar_name, not registry_name.
    path = str(tmp_path / "rag_state.db")
    StateDB(path).close()
    _set_meta_key_and_version(path, "registrar_name", 6)
    raw = sqlite3.connect(path)
    raw.execute("INSERT INTO meta (key, value) VALUES ('registrar_name', 'home')")
    raw.commit()
    raw.close()

    reader = StateDB(path, read_only=True)
    try:
        with pytest.raises(RegistryIdentityError):
            reader.check_identity_read_only("home")
    finally:
        reader.close()
    assert _meta(path) == {"registrar_name": "home"}
