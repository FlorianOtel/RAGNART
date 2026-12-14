"""
Tests for the store schema in ragnart/store.py: migration 1, the seeds and the open modes.

Covers:
  - a fresh store reaching the latest user_version with the seven tables;
  - the three seeded sources (secret_hash NULL, kind 'registry' once migrations 6 and 8 have run) and the
    reserved 'global' project row;
  - migration 2 on a store at version 1: the rename, the new columns, the registry kinds, the
    case-insensitive unique index, and the same schema as a fresh store;
  - migration 4: a unique index on projects.name, case-insensitive, and its refusal on existing duplicates;
  - the project_references kind CHECK;
  - re-opening a migrated store (idempotent);
  - read-only opens: a missing file is never created, and a write raises.

Every test runs on a temporary file under tmp_path. The production store is never opened.
"""

from __future__ import annotations

import sqlite3

import pytest

from ragnart import store as store_module
from ragnart.store import StoreDB
from ragnart.schema import SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_NAS, SOURCE_ID_OPENCODE_K11

# The schema version that the newest store migration produces (migration 11: intake target fields and changed, D92).
LATEST_VERSION = 11

# The eight tables: five from migration 1, intake from migration 2, meta from migration 5, and clients from migration 7.
TABLES = {"sources", "projects", "project_tags", "project_references", "grants", "intake", "meta", "clients"}

# The three registry sources that migration 1 seeds.
REGISTRY_SOURCE_IDS = {SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_OPENCODE_K11}


def _user_tables(db: StoreDB) -> set[str]:
    """Names of the tables in the database, leaving out SQLite's own sqlite_* tables."""
    rows = db._conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    return {row["name"] for row in rows}


def _user_version(db: StoreDB) -> int:
    return db._conn.execute("PRAGMA user_version").fetchone()[0]


def _table_columns(db: StoreDB, table: str) -> list[tuple]:
    """The columns of one table as PRAGMA table_info rows: (cid, name, type, notnull, default, pk)."""
    return [tuple(row) for row in db._conn.execute(f"PRAGMA table_info({table})").fetchall()]


def _index_names(db: StoreDB, table: str) -> set[str]:
    """The names of the indexes on one table, including SQLite's automatic primary-key index."""
    return {row["name"] for row in db._conn.execute(f"PRAGMA index_list({table})").fetchall()}


def test_fresh_store_reaches_latest_version_with_all_tables(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "sqlite" / "store.db"))
    try:
        assert _user_version(db) == LATEST_VERSION
        assert _user_tables(db) == TABLES
    finally:
        db.close()


def test_fresh_open_creates_the_parent_directory(tmp_path) -> None:
    path = tmp_path / "nested" / "sqlite" / "store.db"
    db = StoreDB(str(path))
    db.close()
    assert path.exists()


def test_three_sources_are_seeded_with_no_secret_hash(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        sources = {row["id"]: row for row in db.list_sources()}
        assert set(sources) == REGISTRY_SOURCE_IDS
        assert sources[SOURCE_ID_NAS]["connector"] == "filesystem"
        assert sources[SOURCE_ID_CLAUDE_LINUX_SHARED_NFS]["connector"] == "claude_code"
        assert sources[SOURCE_ID_OPENCODE_K11]["connector"] == "opencode"
        assert sources[SOURCE_ID_OPENCODE_K11]["owner_binding"] == "opencode.owner in ragnart.yaml"

        # The seeded sources have no secret: they are not submitted to through the API.
        hashes = db._conn.execute("SELECT secret_hash FROM sources").fetchall()
        assert [row["secret_hash"] for row in hashes] == [None, None, None]
    finally:
        db.close()


def test_secret_column_is_renamed_to_secret_hash(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        names = {column[1] for column in _table_columns(db, "sources")}
        assert "secret_hash" in names
        assert "secret" not in names
    finally:
        db.close()


def test_seeded_sources_are_registry_kind(tmp_path) -> None:
    # Migration 1 seeds them as 'hub'; migration 6 renames that kind to 'registrar', and migration 8 to 'registry'.
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        kinds = {row["id"]: row["kind"] for row in db._conn.execute("SELECT id, kind FROM sources")}
        assert kinds == {source_id: "registry" for source_id in REGISTRY_SOURCE_IDS}
    finally:
        db.close()


def _open_at_version_one(path: str, monkeypatch) -> None:
    """
    Create a store at user_version 1: open it with migration 1 only, then close it.

    store_module reads _MIGRATIONS when a StoreDB is opened, so the patch is in force only
    for that open. The patch is undone when the with-block ends.
    """
    with monkeypatch.context() as patch:
        patch.setattr(store_module, "_MIGRATIONS", store_module._MIGRATIONS[:1])
        StoreDB(path).close()


def test_version_one_store_upgrades_to_the_same_schema_as_a_fresh_one(tmp_path, monkeypatch) -> None:
    old_path = str(tmp_path / "old" / "store.db")
    _open_at_version_one(old_path, monkeypatch)

    # Confirm the starting point really is version 1 with the old secret column.
    raw = sqlite3.connect(old_path)
    try:
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 1
        assert "secret" in {column[1] for column in raw.execute("PRAGMA table_info(sources)")}
    finally:
        raw.close()

    upgraded = StoreDB(old_path)
    fresh = StoreDB(str(tmp_path / "fresh" / "store.db"))
    try:
        assert _user_version(upgraded) == LATEST_VERSION
        assert _user_tables(upgraded) == TABLES
        assert _table_columns(upgraded, "sources") == _table_columns(fresh, "sources")
        assert _table_columns(upgraded, "intake") == _table_columns(fresh, "intake")
        assert _index_names(upgraded, "sources") == _index_names(fresh, "sources")
        assert _index_names(upgraded, "intake") == _index_names(fresh, "intake")
    finally:
        upgraded.close()
        fresh.close()


def test_migration_two_adds_owner_and_kind_and_the_case_insensitive_index(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        names = {column[1] for column in _table_columns(db, "sources")}
        assert {"kind", "owner", "secret_hash"} <= names
        assert "idx_sources_id_nocase" in _index_names(db, "sources")
    finally:
        db.close()


def test_sources_kind_is_checked_to_registry_or_endpoint(tmp_path) -> None:
    """A kind other than 'registry' or 'endpoint' is refused by the table itself, not only by register_source."""
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        # 'endpoint' is an allowed value, so the CHECK must accept it.
        db._conn.execute(
            "INSERT INTO sources (id, connector, kind, owner) VALUES ('ok-endpoint', 'filesystem', 'endpoint', 'tester')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            db._conn.execute(
                "INSERT INTO sources (id, connector, kind) VALUES ('bad-kind', 'filesystem', 'x')"
            )
    finally:
        db.close()


def test_global_project_row_is_seeded_as_the_state_db_seeds_it(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        assert db.list_projects() == [
            {
                "id": "global", "path": None, "name": "Global", "owner": None, "home_source_id": None,
                "missing_since": None,
            },
        ]
    finally:
        db.close()


def _open_at_version_three(path: str, monkeypatch) -> None:
    """
    Create a store at user_version 3: open it with migrations 1 to 3 only, then close it.

    As _open_at_version_one, the patch is in force only for that open.
    """
    with monkeypatch.context() as patch:
        patch.setattr(store_module, "_MIGRATIONS", store_module._MIGRATIONS[:3])
        StoreDB(path).close()


def test_migration_four_makes_project_names_unique_case_insensitively(tmp_path) -> None:
    """Migration 4 adds a unique index on projects(name COLLATE NOCASE): a case-only duplicate name is refused."""
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        index_rows = db._conn.execute("PRAGMA index_list(projects)").fetchall()
        unique = {row["name"]: row["unique"] for row in index_rows}
        assert unique["idx_projects_name_nocase"] == 1

        db.upsert_project("pid-a", "/nas/a", "ACME", "tester", SOURCE_ID_NAS)
        with pytest.raises(sqlite3.IntegrityError):
            db.upsert_project("pid-b", "/nas/b", "acme", "tester", SOURCE_ID_NAS)
    finally:
        db.close()


def test_migration_four_does_not_compare_null_names(tmp_path) -> None:
    """Two projects with no name do not clash: SQLite treats NULLs as distinct in a unique index."""
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        db.upsert_project("pid-a", "/nas/a", None, "tester", SOURCE_ID_NAS)
        db.upsert_project("pid-b", "/nas/b", None, "tester", SOURCE_ID_NAS)
        assert {"pid-a", "pid-b"} <= {p["id"] for p in db.list_projects()}
    finally:
        db.close()


def test_migration_four_on_duplicate_names_refuses_to_open_and_stays_at_version_three(tmp_path, monkeypatch) -> None:
    """
    A version-3 store that already holds two projects whose names differ only in case cannot take migration 4.

    The CREATE UNIQUE INDEX raises sqlite3.IntegrityError, which the migration loop does not swallow, so opening
    the store raises. user_version stays at 3 and no index is made. Nothing is changed silently: the operator
    must rename one of the two projects before the store opens again. This is the documented behaviour.
    """
    path = str(tmp_path / "old" / "store.db")
    _open_at_version_three(path, monkeypatch)
    raw = sqlite3.connect(path)
    try:
        raw.execute("INSERT INTO projects (id, path, name, owner, home_source_id) VALUES ('pid-a', '/nas/a', 'ACME', 'o', 'nas')")
        raw.execute("INSERT INTO projects (id, path, name, owner, home_source_id) VALUES ('pid-b', '/nas/b', 'acme', 'o', 'nas')")
        raw.commit()
    finally:
        raw.close()

    with pytest.raises(sqlite3.IntegrityError):
        StoreDB(path)

    check = sqlite3.connect(path)
    try:
        assert check.execute("PRAGMA user_version").fetchone()[0] == 3
        indexes = {row[1] for row in check.execute("PRAGMA index_list(projects)")}
        assert "idx_projects_name_nocase" not in indexes
    finally:
        check.close()


def test_project_references_kind_is_checked(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        db._conn.execute(
            "INSERT INTO project_references (project_id, kind, target_id) VALUES ('p', 'session', 's')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            db._conn.execute(
                "INSERT INTO project_references (project_id, kind, target_id) VALUES ('p', 'folder', 'x')"
            )
    finally:
        db.close()


def test_reopening_a_migrated_store_changes_nothing(tmp_path) -> None:
    path = str(tmp_path / "store.db")
    first = StoreDB(path)
    first.upsert_project("pid-a", "/nas/a", "A", "tester", SOURCE_ID_NAS)
    first.close()

    second = StoreDB(path)
    try:
        assert _user_version(second) == LATEST_VERSION
        assert len(second.list_sources()) == 3
        ids = [p["id"] for p in second.list_projects()]
        assert ids == ["global", "pid-a"]
    finally:
        second.close()


def test_read_only_open_of_a_missing_file_raises_and_creates_nothing(tmp_path) -> None:
    path = tmp_path / "missing" / "store.db"
    with pytest.raises(sqlite3.OperationalError):
        StoreDB(str(path), read_only=True)
    assert not path.exists()
    assert not path.parent.exists()


def test_read_only_open_reads_and_refuses_writes(tmp_path) -> None:
    path = str(tmp_path / "store.db")
    StoreDB(path).close()

    reader = StoreDB(path, read_only=True)
    try:
        assert [s["id"] for s in reader.list_sources()] == sorted(
            [SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_OPENCODE_K11]
        )
        with pytest.raises(sqlite3.OperationalError):
            reader.upsert_project("pid-x", "/nas/x", "X", "tester", SOURCE_ID_NAS)
    finally:
        reader.close()


def _set_user_version(path: str, version: int) -> None:
    """Set PRAGMA user_version of a store file directly, to simulate another schema version."""
    conn = sqlite3.connect(path)
    try:
        conn.execute(f"PRAGMA user_version = {int(version)}")
        conn.commit()
    finally:
        conn.close()


def test_read_only_open_of_a_v6_store_refuses_with_the_fix_named(tmp_path) -> None:
    path = str(tmp_path / "store.db")
    StoreDB(path).close()
    _set_user_version(path, 6)

    with pytest.raises(store_module.StoreOutdatedError) as info:
        StoreDB(path, read_only=True)

    message = str(info.value)
    assert "schema version 6" in message
    assert f"needs version {LATEST_VERSION}" in message
    assert "utils/rag_registry_setup.py" in message
    assert "restart the ingest API" in message
    # The refusal never migrates: the file is still at version 6.
    conn = sqlite3.connect(path)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 6
    finally:
        conn.close()


def test_read_only_open_of_a_newer_store_refuses(tmp_path) -> None:
    path = str(tmp_path / "store.db")
    StoreDB(path).close()
    _set_user_version(path, LATEST_VERSION + 1)

    with pytest.raises(store_module.StoreOutdatedError, match=f"schema version {LATEST_VERSION + 1}"):
        StoreDB(path, read_only=True)


def test_writable_open_of_a_newer_store_refuses_and_leaves_user_version(tmp_path) -> None:
    path = str(tmp_path / "store.db")
    StoreDB(path).close()
    _set_user_version(path, LATEST_VERSION + 1)

    with pytest.raises(store_module.StoreOutdatedError) as info:
        StoreDB(path)

    assert f"schema version {LATEST_VERSION + 1}" in str(info.value)
    assert f"newer than the {LATEST_VERSION} this code knows" in str(info.value)
    # The refusal runs before any migration or WAL change: the file is still at LATEST_VERSION + 1.
    conn = sqlite3.connect(path)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == LATEST_VERSION + 1
    finally:
        conn.close()


def test_writable_open_migrates_a_v6_store_that_read_only_refuses(tmp_path) -> None:
    # The refusal's advice is true: a writable open brings the store to the current version,
    # after which the read-only open is accepted.
    path = str(tmp_path / "store.db")
    StoreDB(path).close()
    _set_user_version(path, 6)

    StoreDB(path).close()
    reader = StoreDB(path, read_only=True)
    try:
        assert _user_version(reader) == LATEST_VERSION
        assert len(reader.list_sources()) == 3
    finally:
        reader.close()


# ---------------------------------------------------------------------------
# Migration 3: owner, tag and project_id on intake
# ---------------------------------------------------------------------------

INTAKE_B2_COLUMNS = ("owner", "tag", "project_id")


def test_fresh_intake_has_the_three_nullable_b2_columns(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        columns = {column[1]: column for column in _table_columns(db, "intake")}
        for name in INTAKE_B2_COLUMNS:
            assert name in columns
            # PRAGMA table_info: index 3 is notnull. Every new column is nullable.
            assert columns[name][3] == 0
    finally:
        db.close()


def test_migration_three_adds_the_columns_and_keeps_existing_rows(tmp_path, monkeypatch) -> None:
    """A version-2 store with an intake row upgrades in place: the row survives and the new columns are NULL."""
    old_path = str(tmp_path / "old" / "store.db")
    with monkeypatch.context() as patch:
        # Open with migrations 1 and 2 only, so the store is at version 2.
        patch.setattr(store_module, "_MIGRATIONS", store_module._MIGRATIONS[:2])
        old = StoreDB(old_path)
        # The version-2 table has no owner, tag or project_id, so the row is written with the old columns.
        old._conn.execute(
            "INSERT INTO intake (id, source_id, kind, key, status, created_at, updated_at) "
            "VALUES ('row-1', 'MBP', 'delete', '/Users/owner-a/src-a/a.md', 'received', "
            "'2026-11-19T00:00:00', '2026-11-19T00:00:00')"
        )
        old._conn.commit()
        old.close()

    upgraded = StoreDB(old_path)
    try:
        assert _user_version(upgraded) == LATEST_VERSION
        names = {column[1] for column in _table_columns(upgraded, "intake")}
        assert set(INTAKE_B2_COLUMNS) <= names
        row = upgraded.intake_by_id("row-1")
        assert row["key"] == "/Users/owner-a/src-a/a.md"
        assert [row[name] for name in INTAKE_B2_COLUMNS] == [None, None, None]
    finally:
        upgraded.close()


# ---------------------------------------------------------------------------
# Migration 8 (v0.4b, pass 2 of the rename): sources.kind 'registrar' becomes 'registry', and the meta key
# 'registrar_name' becomes 'registry_name'. Both happen in one transaction (StoreDB._migrate_v8_registry_rename).
# ---------------------------------------------------------------------------

def _open_at_version(path: str, version: int, monkeypatch) -> StoreDB:
    """
    Open a store that stops at `version`: only the migrations up to that version run.

    store_module reads _MIGRATIONS when a StoreDB is opened, so the patch is in force only for this open.
    The returned StoreDB stays open for the caller.
    """
    with monkeypatch.context() as patch:
        upto = [m for m in store_module._MIGRATIONS if m[0] <= version]
        patch.setattr(store_module, "_MIGRATIONS", upto)
        return StoreDB(path)


def _raw_kinds(path: str) -> dict[str, str]:
    raw = sqlite3.connect(path)
    try:
        return {row[0]: row[1] for row in raw.execute("SELECT id, kind FROM sources")}
    finally:
        raw.close()


def _raw_meta(path: str) -> dict[str, str]:
    raw = sqlite3.connect(path)
    try:
        return {row[0]: row[1] for row in raw.execute("SELECT key, value FROM meta")}
    finally:
        raw.close()


def test_v7_store_with_registry_and_endpoint_rows_and_name_ends_at_v8(tmp_path, monkeypatch) -> None:
    path = str(tmp_path / "store.db")
    seed = _open_at_version(path, 7, monkeypatch)
    seed._conn.execute(
        "INSERT INTO sources (id, connector, owner_binding, secret_hash, kind, owner) "
        "VALUES ('old-registry', 'filesystem', NULL, 'hash-r', 'registrar', NULL)"
    )
    seed._conn.execute(
        "INSERT INTO sources (id, connector, owner_binding, secret_hash, kind, owner) "
        "VALUES ('MBP', 'filesystem', NULL, 'hash-m', 'endpoint', 'owner-a')"
    )
    seed._conn.execute("INSERT INTO meta (key, value) VALUES ('registrar_name', 'X')")
    seed._conn.commit()
    seed.close()
    assert _user_version_of_path(path) == 7

    upgraded = StoreDB(path)
    try:
        assert _user_version(upgraded) == LATEST_VERSION
    finally:
        upgraded.close()

    kinds = _raw_kinds(path)
    assert kinds["old-registry"] == "registry"
    assert kinds["MBP"] == "endpoint"
    assert all(kinds[source_id] == "registry" for source_id in REGISTRY_SOURCE_IDS)
    assert _raw_meta(path) == {"registry_name": "X"}

    # Re-opening changes nothing.
    StoreDB(path).close()
    assert _raw_kinds(path) == kinds
    assert _raw_meta(path) == {"registry_name": "X"}
    assert _user_version_of_path(path) == LATEST_VERSION

    # The CHECK refuses the old kind after the migration.
    refusing = sqlite3.connect(path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            refusing.execute(
                "INSERT INTO sources (id, connector, kind) VALUES ('late-registry', 'filesystem', 'registrar')"
            )
    finally:
        refusing.close()


@pytest.mark.parametrize("version", [5, 6, 7])
def test_older_store_with_a_registry_name_reaches_v8(tmp_path, monkeypatch, version) -> None:
    path = str(tmp_path / "store.db")
    seed = _open_at_version(path, version, monkeypatch)
    # Version 5 knows the kind 'hub'; versions 6 and 7 know 'registrar'.
    old_kind = "hub" if version == 5 else "registrar"
    seed._conn.execute(
        "INSERT INTO sources (id, connector, owner_binding, secret_hash, kind, owner) "
        "VALUES ('legacy-src', 'filesystem', NULL, 'hash-h', ?, NULL)",
        (old_kind,),
    )
    seed._conn.execute("INSERT INTO meta (key, value) VALUES ('registrar_name', 'X')")
    seed._conn.commit()
    seed.close()

    StoreDB(path).close()

    assert _user_version_of_path(path) == LATEST_VERSION
    assert _raw_kinds(path)["legacy-src"] == "registry"
    assert _raw_meta(path) == {"registry_name": "X"}


def test_migration_eight_is_all_or_nothing_when_the_meta_rename_fails(tmp_path, monkeypatch) -> None:
    # A failure in the meta rename rolls back the sources rebuild too: the store stays at version 7 with
    # its old kinds and its old meta key.
    path = str(tmp_path / "store.db")
    seed = _open_at_version(path, 7, monkeypatch)
    seed._conn.execute("INSERT INTO meta (key, value) VALUES ('registrar_name', 'X')")
    seed._conn.commit()
    seed.close()

    failing = _open_at_version(path, 7, monkeypatch)
    real_connection = failing._conn
    failing._conn = _FailingOnMetaUpdate(real_connection)
    try:
        with pytest.raises(sqlite3.OperationalError, match="forced failure"):
            failing._migrate_v8_registry_rename()
    finally:
        real_connection.close()

    assert _user_version_of_path(path) == 7
    assert _raw_meta(path) == {"registrar_name": "X"}
    assert all(kind == "registrar" for source_id, kind in _raw_kinds(path).items() if source_id in REGISTRY_SOURCE_IDS)


class _FailingOnMetaUpdate:
    """Wraps a connection and fails the meta key UPDATE, after the sources rebuild has run."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def execute(self, sql, *args):
        if sql.startswith("UPDATE meta"):
            raise sqlite3.OperationalError("forced failure")
        return self._conn.execute(sql, *args)

    def commit(self):
        return self._conn.commit()

    def rollback(self):
        return self._conn.rollback()


def _user_version_of_path(path: str) -> int:
    raw = sqlite3.connect(path)
    try:
        return raw.execute("PRAGMA user_version").fetchone()[0]
    finally:
        raw.close()


# ---------------------------------------------------------------------------
# Migration 10 (D88): intake.interrupted_count, and reset_processing_intake's two outcomes.
# ---------------------------------------------------------------------------

def _interrupted_count(db: StoreDB, request_id: str) -> int:
    return db._conn.execute("SELECT interrupted_count FROM intake WHERE id = ?", (request_id,)).fetchone()[0]


def test_reset_once_interrupted_returns_the_request_to_received(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        request_id = db.insert_intake(SOURCE_ID_NAS, "delete", "/a.md", request_id="req-once")
        db.update_intake(request_id, status="processing")

        assert db.reset_processing_intake() == (1, 0)

        row = db.intake_by_id(request_id)
        assert row["status"] == "received"
        assert row["error"] is None
        assert _interrupted_count(db, request_id) == 1
    finally:
        db.close()


def test_reset_interrupted_twice_fails_the_request_as_unprocessable(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        request_id = db.insert_intake(SOURCE_ID_NAS, "delete", "/b.md", request_id="req-twice")
        db.update_intake(request_id, status="processing")
        assert db.reset_processing_intake() == (1, 0)

        # The second run claims the request again, and is interrupted again.
        db.update_intake(request_id, status="processing")
        assert db.reset_processing_intake() == (0, 1)

        row = db.intake_by_id(request_id)
        assert row["status"] == "failed"
        assert row["error"] == "unprocessable: interrupted twice"
        assert _interrupted_count(db, request_id) == 2
        assert db.reset_processing_intake() == (0, 0)
    finally:
        db.close()


def test_reset_counts_each_row_on_its_own_history(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        twice = db.insert_intake(SOURCE_ID_NAS, "delete", "/c.md", request_id="req-mixed-twice")
        once = db.insert_intake(SOURCE_ID_NAS, "delete", "/d.md", request_id="req-mixed-once")
        db.update_intake(twice, status="processing")
        db.reset_processing_intake()
        db.update_intake(twice, status="processing")
        db.update_intake(once, status="processing")

        assert db.reset_processing_intake() == (1, 1)

        assert db.intake_by_id(twice)["status"] == "failed"
        assert db.intake_by_id(once)["status"] == "received"
        assert _interrupted_count(db, once) == 1
    finally:
        db.close()


def test_version_nine_store_migrates_with_interrupted_count_zero(tmp_path, monkeypatch) -> None:
    path = str(tmp_path / "store.db")
    seed = _open_at_version(path, 9, monkeypatch)
    seed._conn.execute(
        "INSERT INTO intake (id, source_id, kind, key, status, created_at, updated_at) "
        "VALUES ('row-v9', ?, 'delete', '/Users/owner-a/src-a/a.md', 'completed', "
        "'2026-12-01T00:00:00', '2026-12-01T00:00:00')",
        (SOURCE_ID_NAS,),
    )
    seed._conn.commit()
    seed.close()

    upgraded = StoreDB(path)
    try:
        assert _user_version(upgraded) == LATEST_VERSION
        assert _interrupted_count(upgraded, "row-v9") == 0
        assert upgraded.intake_by_id("row-v9")["status"] == "completed"
    finally:
        upgraded.close()


# ---------------------------------------------------------------------------
# Migration 11 (D92): intake.target_modified_at, target_version and changed.
# ---------------------------------------------------------------------------

D92_INTAKE_COLUMNS = ("target_modified_at", "target_version", "changed")


def test_fresh_intake_has_the_d92_nullable_columns(tmp_path) -> None:
    db = StoreDB(str(tmp_path / "store.db"))
    try:
        assert _user_version(db) == LATEST_VERSION == 11
        columns = {column[1]: column for column in _table_columns(db, "intake")}
        for name in D92_INTAKE_COLUMNS:
            assert name in columns
            # PRAGMA table_info: index 3 is notnull. Every new column is nullable.
            assert columns[name][3] == 0
    finally:
        db.close()


def test_version_ten_store_migrates_with_the_target_columns_null(tmp_path, monkeypatch) -> None:
    path = str(tmp_path / "store.db")
    seed = _open_at_version(path, 10, monkeypatch)
    seed._conn.execute(
        "INSERT INTO intake (id, source_id, kind, key, status, created_at, updated_at) "
        "VALUES ('row-v10', ?, 'delete', '/Users/owner-a/src-a/a.md', 'completed', "
        "'2026-12-01T00:00:00', '2026-12-01T00:00:00')",
        (SOURCE_ID_NAS,),
    )
    seed._conn.commit()
    seed.close()

    upgraded = StoreDB(path)
    try:
        assert _user_version(upgraded) == LATEST_VERSION == 11
        row = upgraded.intake_by_id("row-v10")
        assert row["status"] == "completed"
        assert row["changed"] is None
        assert row["target_modified_at"] is None
        assert row["target_version"] is None
        upgraded.update_intake("row-v10", changed=0, target_version='"v-7"')
        assert upgraded.intake_by_id("row-v10")["changed"] == 0
        assert upgraded.intake_by_id("row-v10")["target_version"] == '"v-7"'
    finally:
        upgraded.close()
