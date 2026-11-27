"""
Tests for registry migrations 5 and 6 (v0.4b, session S1) in ragnart/registry.py.

  - Migration 5 adds the meta table that holds the registrar's name.
  - Migration 6 renames sources.kind 'hub' to 'registrar' by rebuilding the sources table, in one
    transaction (RegistryDB._migrate_v6_sources_kind_rename). The tests check:
      * a registry at version 4 with 'hub' and 'endpoint' rows ends at version 6, with every row,
        column, default, CHECK and the unique NOCASE index preserved;
      * a failure part-way through the rebuild rolls back, so the original table is left intact.

Every test runs on a temporary file under tmp_path. The production registry is never opened.
"""

from __future__ import annotations

import sqlite3

import pytest

from ragnart import registry as registry_module
from ragnart.registry import RegistryDB
from ragnart.schema import SOURCE_ID_NAS


def _open_at_version(path: str, version: int, monkeypatch) -> RegistryDB:
    """
    Open a registry that stops at `version`: only the migrations up to that version run.

    registry_module reads _MIGRATIONS when a RegistryDB is opened, so the patch is in force only for
    this open. Versions are contiguous from 1, so a prefix of the list is exactly the migrations up
    to that version. The returned RegistryDB stays open for the caller.
    """
    with monkeypatch.context() as patch:
        upto = [m for m in registry_module._MIGRATIONS if m[0] <= version]
        patch.setattr(registry_module, "_MIGRATIONS", upto)
        return RegistryDB(path)


def _user_version(path: str) -> int:
    raw = sqlite3.connect(path)
    try:
        return raw.execute("PRAGMA user_version").fetchone()[0]
    finally:
        raw.close()


def _table_columns(conn: sqlite3.Connection, table: str) -> list[tuple]:
    """The columns of one table as PRAGMA table_info rows: (cid, name, type, notnull, default, pk)."""
    return [tuple(row) for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]


def _kind_of(path: str) -> dict[str, str]:
    """Every source id mapped to its kind, read with a fresh connection."""
    raw = sqlite3.connect(path)
    try:
        return {row[0]: row[1] for row in raw.execute("SELECT id, kind FROM sources")}
    finally:
        raw.close()


class _FailingRename:
    """
    Stands in for the registry's connection, and fails the RENAME step of the rebuild.

    The RENAME comes after the DROP of the old sources table, so this forces a failure with the
    original table already dropped: the case the rollback must undo. Every other statement goes to
    the real connection unchanged.
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def execute(self, sql, *params):
        if "RENAME TO" in sql:
            raise sqlite3.OperationalError("forced failure during the rebuild")
        return self._conn.execute(sql, *params)

    def __getattr__(self, name):
        # commit(), rollback(), close() and the rest go straight to the real connection.
        return getattr(self._conn, name)


# ---------------------------------------------------------------------------
# Migration 5: the meta table
# ---------------------------------------------------------------------------

def _table_names(path: str) -> set[str]:
    """The names of the tables in the database, read with a fresh connection that is closed again."""
    raw = sqlite3.connect(path)
    try:
        return {r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        raw.close()


def test_migration_five_adds_the_meta_table(tmp_path, monkeypatch) -> None:
    path = str(tmp_path / "registry.db")
    _open_at_version(path, 4, monkeypatch).close()
    assert "meta" not in _table_names(path)

    RegistryDB(path).close()
    assert "meta" in _table_names(path)


# ---------------------------------------------------------------------------
# Migration 6: the kind rename
# ---------------------------------------------------------------------------

def test_version_four_registry_with_registrar_and_endpoint_rows_ends_at_version_six(tmp_path, monkeypatch) -> None:
    path = str(tmp_path / "registry.db")
    seed = _open_at_version(path, 4, monkeypatch)
    # One old 'hub' source, one 'endpoint' source with an owner and a secret hash.
    seed._conn.execute(
        "INSERT INTO sources (id, connector, owner_binding, secret_hash, kind, owner) "
        "VALUES ('legacy-src', 'filesystem', 'old binding', 'hash-h', 'hub', NULL)"
    )
    seed._conn.execute(
        "INSERT INTO sources (id, connector, owner_binding, secret_hash, kind, owner) "
        "VALUES ('MBP', 'filesystem', NULL, 'hash-m', 'endpoint', 'florian')"
    )
    seed._conn.commit()
    seed.close()
    assert _user_version(path) == 4

    upgraded = RegistryDB(path)
    fresh = RegistryDB(str(tmp_path / "fresh" / "registry.db"))
    try:
        assert _user_version(path) == 6

        # Every row survives. The old 'hub' kind became 'registrar'; the endpoint kind is unchanged.
        kinds = _kind_of(path)
        assert kinds["legacy-src"] == "registrar"
        assert kinds["MBP"] == "endpoint"
        assert kinds[SOURCE_ID_NAS] == "registrar"  # a seeded row, renamed like any other 'hub' row

        row = upgraded._conn.execute(
            "SELECT connector, owner_binding, secret_hash, owner FROM sources WHERE id = 'legacy-src'"
        ).fetchone()
        assert tuple(row) == ("filesystem", "old binding", "hash-h", None)

        # The columns match a fresh registry exactly, including order, types and the NOT NULL rules.
        assert _table_columns(upgraded._conn, "sources") == _table_columns(fresh._conn, "sources")
        kind_column = next(c for c in _table_columns(upgraded._conn, "sources") if c[1] == "kind")
        assert kind_column[3] == 1                  # NOT NULL
        assert kind_column[4] == "'registrar'"      # the new default

        # The CHECK allows the new kinds and refuses the old one.
        upgraded._conn.execute(
            "INSERT INTO sources (id, connector, kind) VALUES ('new-registrar', 'filesystem', 'registrar')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            upgraded._conn.execute(
                "INSERT INTO sources (id, connector, kind) VALUES ('old-registrar', 'filesystem', 'hub')"
            )

        # A row inserted without a kind takes the new default.
        upgraded._conn.execute("INSERT INTO sources (id, connector) VALUES ('defaulted', 'filesystem')")
        defaulted_kind = upgraded._conn.execute("SELECT kind FROM sources WHERE id = 'defaulted'").fetchone()[0]
        assert defaulted_kind == "registrar"

        # The unique NOCASE index on id is back, so 'mbp' cannot be added beside 'MBP'.
        index_names = {r[1] for r in upgraded._conn.execute("PRAGMA index_list(sources)").fetchall()}
        assert "idx_sources_id_nocase" in index_names
        with pytest.raises(sqlite3.IntegrityError):
            upgraded._conn.execute("INSERT INTO sources (id, connector, kind) VALUES ('mbp', 'filesystem', 'endpoint')")
        upgraded._conn.commit()
    finally:
        upgraded.close()
        fresh.close()


def test_a_failure_part_way_through_the_rebuild_rolls_back(tmp_path, monkeypatch) -> None:
    path = str(tmp_path / "registry.db")
    registry = _open_at_version(path, 5, monkeypatch)
    registry._conn.execute(
        "INSERT INTO sources (id, connector, owner_binding, secret_hash, kind, owner) "
        "VALUES ('legacy-src', 'filesystem', 'old binding', 'hash-h', 'hub', NULL)"
    )
    registry._conn.commit()
    assert _user_version(path) == 5

    # Swap in the failing connection, then run the rebuild directly. The failure comes after the DROP.
    real_connection = registry._conn
    registry._conn = _FailingRename(real_connection)
    try:
        with pytest.raises(sqlite3.OperationalError, match="forced failure"):
            registry._migrate_v6_sources_kind_rename()
    finally:
        real_connection.close()

    # Nothing changed: the original table is back, with its 'hub' row, its old CHECK and its index.
    raw = sqlite3.connect(path)
    try:
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 5
        assert raw.execute("SELECT kind FROM sources WHERE id = 'legacy-src'").fetchone()[0] == "hub"
        tables = {r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert "sources" in tables
        assert "sources_new" not in tables
        indexes = {r[1] for r in raw.execute("PRAGMA index_list(sources)").fetchall()}
        assert "idx_sources_id_nocase" in indexes
        # The old CHECK still applies: 'hub' is accepted, 'registrar' is not yet a valid kind.
        raw.execute("INSERT INTO sources (id, connector, kind) VALUES ('still-registrar', 'filesystem', 'hub')")
        with pytest.raises(sqlite3.IntegrityError):
            raw.execute("INSERT INTO sources (id, connector, kind) VALUES ('no-yet', 'filesystem', 'registrar')")
    finally:
        raw.close()


def test_a_rebuilt_registry_reopens_without_changes(tmp_path, monkeypatch) -> None:
    # Re-running the migration on a finished registry is harmless: the version is 6, so nothing runs.
    path = str(tmp_path / "registry.db")
    _open_at_version(path, 4, monkeypatch).close()
    RegistryDB(path).close()
    before = _kind_of(path)

    RegistryDB(path).close()

    assert _user_version(path) == 6
    assert _kind_of(path) == before
