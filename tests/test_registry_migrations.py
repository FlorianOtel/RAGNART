"""
Tests for the registry schema in ragnart/registry.py: migration 1, the seeds and the open modes.

Covers:
  - a fresh registry reaching the latest user_version with the seven tables;
  - the three seeded sources (secret_hash NULL, kind 'registrar' once migration 6 has run) and the
    reserved 'global' project row;
  - migration 2 on a registry at version 1: the rename, the new columns, the registrar kinds, the
    case-insensitive unique index, and the same schema as a fresh registry;
  - migration 4: a unique index on projects.name, case-insensitive, and its refusal on existing duplicates;
  - the project_references kind CHECK;
  - re-opening a migrated registry (idempotent);
  - read-only opens: a missing file is never created, and a write raises.

Every test runs on a temporary file under tmp_path. The production registry is never opened.
"""

from __future__ import annotations

import sqlite3

import pytest

from ragnart import registry as registry_module
from ragnart.registry import RegistryDB
from ragnart.schema import SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_NAS, SOURCE_ID_OPENCODE_K11

# The schema version that the newest registry migration produces (migration 7: the clients table, v0.4b S3).
LATEST_VERSION = 7

# The eight tables: five from migration 1, intake from migration 2, meta from migration 5, and clients from migration 7.
TABLES = {"sources", "projects", "project_tags", "project_references", "grants", "intake", "meta", "clients"}

# The three registrar sources that migration 1 seeds.
REGISTRAR_SOURCE_IDS = {SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_OPENCODE_K11}


def _user_tables(db: RegistryDB) -> set[str]:
    """Names of the tables in the database, leaving out SQLite's own sqlite_* tables."""
    rows = db._conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    return {row["name"] for row in rows}


def _user_version(db: RegistryDB) -> int:
    return db._conn.execute("PRAGMA user_version").fetchone()[0]


def _table_columns(db: RegistryDB, table: str) -> list[tuple]:
    """The columns of one table as PRAGMA table_info rows: (cid, name, type, notnull, default, pk)."""
    return [tuple(row) for row in db._conn.execute(f"PRAGMA table_info({table})").fetchall()]


def _index_names(db: RegistryDB, table: str) -> set[str]:
    """The names of the indexes on one table, including SQLite's automatic primary-key index."""
    return {row["name"] for row in db._conn.execute(f"PRAGMA index_list({table})").fetchall()}


def test_fresh_registry_reaches_latest_version_with_all_tables(tmp_path) -> None:
    db = RegistryDB(str(tmp_path / "sqlite" / "registry.db"))
    try:
        assert _user_version(db) == LATEST_VERSION
        assert _user_tables(db) == TABLES
    finally:
        db.close()


def test_fresh_open_creates_the_parent_directory(tmp_path) -> None:
    path = tmp_path / "nested" / "sqlite" / "registry.db"
    db = RegistryDB(str(path))
    db.close()
    assert path.exists()


def test_three_sources_are_seeded_with_no_secret_hash(tmp_path) -> None:
    db = RegistryDB(str(tmp_path / "registry.db"))
    try:
        sources = {row["id"]: row for row in db.list_sources()}
        assert set(sources) == REGISTRAR_SOURCE_IDS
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
    db = RegistryDB(str(tmp_path / "registry.db"))
    try:
        names = {column[1] for column in _table_columns(db, "sources")}
        assert "secret_hash" in names
        assert "secret" not in names
    finally:
        db.close()


def test_seeded_sources_are_registrar_kind(tmp_path) -> None:
    # Migration 1 seeds them as 'hub'; migration 6 renames that kind to 'registrar'.
    db = RegistryDB(str(tmp_path / "registry.db"))
    try:
        kinds = {row["id"]: row["kind"] for row in db._conn.execute("SELECT id, kind FROM sources")}
        assert kinds == {source_id: "registrar" for source_id in REGISTRAR_SOURCE_IDS}
    finally:
        db.close()


def _open_at_version_one(path: str, monkeypatch) -> None:
    """
    Create a registry at user_version 1: open it with migration 1 only, then close it.

    registry_module reads _MIGRATIONS when a RegistryDB is opened, so the patch is in force only
    for that open. The patch is undone when the with-block ends.
    """
    with monkeypatch.context() as patch:
        patch.setattr(registry_module, "_MIGRATIONS", registry_module._MIGRATIONS[:1])
        RegistryDB(path).close()


def test_version_one_registry_upgrades_to_the_same_schema_as_a_fresh_one(tmp_path, monkeypatch) -> None:
    old_path = str(tmp_path / "old" / "registry.db")
    _open_at_version_one(old_path, monkeypatch)

    # Confirm the starting point really is version 1 with the old secret column.
    raw = sqlite3.connect(old_path)
    try:
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 1
        assert "secret" in {column[1] for column in raw.execute("PRAGMA table_info(sources)")}
    finally:
        raw.close()

    upgraded = RegistryDB(old_path)
    fresh = RegistryDB(str(tmp_path / "fresh" / "registry.db"))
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
    db = RegistryDB(str(tmp_path / "registry.db"))
    try:
        names = {column[1] for column in _table_columns(db, "sources")}
        assert {"kind", "owner", "secret_hash"} <= names
        assert "idx_sources_id_nocase" in _index_names(db, "sources")
    finally:
        db.close()


def test_sources_kind_is_checked_to_registrar_or_endpoint(tmp_path) -> None:
    """A kind other than 'registrar' or 'endpoint' is refused by the table itself, not only by register_source."""
    db = RegistryDB(str(tmp_path / "registry.db"))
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
    db = RegistryDB(str(tmp_path / "registry.db"))
    try:
        assert db.list_projects() == [
            {"id": "global", "path": None, "name": "Global", "owner": None, "home_source_id": None},
        ]
    finally:
        db.close()


def _open_at_version_three(path: str, monkeypatch) -> None:
    """
    Create a registry at user_version 3: open it with migrations 1 to 3 only, then close it.

    As _open_at_version_one, the patch is in force only for that open.
    """
    with monkeypatch.context() as patch:
        patch.setattr(registry_module, "_MIGRATIONS", registry_module._MIGRATIONS[:3])
        RegistryDB(path).close()


def test_migration_four_makes_project_names_unique_case_insensitively(tmp_path) -> None:
    """Migration 4 adds a unique index on projects(name COLLATE NOCASE): a case-only duplicate name is refused."""
    db = RegistryDB(str(tmp_path / "registry.db"))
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
    db = RegistryDB(str(tmp_path / "registry.db"))
    try:
        db.upsert_project("pid-a", "/nas/a", None, "tester", SOURCE_ID_NAS)
        db.upsert_project("pid-b", "/nas/b", None, "tester", SOURCE_ID_NAS)
        assert {"pid-a", "pid-b"} <= {p["id"] for p in db.list_projects()}
    finally:
        db.close()


def test_migration_four_on_duplicate_names_refuses_to_open_and_stays_at_version_three(tmp_path, monkeypatch) -> None:
    """
    A version-3 registry that already holds two projects whose names differ only in case cannot take migration 4.

    The CREATE UNIQUE INDEX raises sqlite3.IntegrityError, which the migration loop does not swallow, so opening
    the registry raises. user_version stays at 3 and no index is made. Nothing is changed silently: the operator
    must rename one of the two projects before the registry opens again. This is the documented behaviour.
    """
    path = str(tmp_path / "old" / "registry.db")
    _open_at_version_three(path, monkeypatch)
    raw = sqlite3.connect(path)
    try:
        raw.execute("INSERT INTO projects (id, path, name, owner, home_source_id) VALUES ('pid-a', '/nas/a', 'ACME', 'o', 'nas')")
        raw.execute("INSERT INTO projects (id, path, name, owner, home_source_id) VALUES ('pid-b', '/nas/b', 'acme', 'o', 'nas')")
        raw.commit()
    finally:
        raw.close()

    with pytest.raises(sqlite3.IntegrityError):
        RegistryDB(path)

    check = sqlite3.connect(path)
    try:
        assert check.execute("PRAGMA user_version").fetchone()[0] == 3
        indexes = {row[1] for row in check.execute("PRAGMA index_list(projects)")}
        assert "idx_projects_name_nocase" not in indexes
    finally:
        check.close()


def test_project_references_kind_is_checked(tmp_path) -> None:
    db = RegistryDB(str(tmp_path / "registry.db"))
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


def test_reopening_a_migrated_registry_changes_nothing(tmp_path) -> None:
    path = str(tmp_path / "registry.db")
    first = RegistryDB(path)
    first.upsert_project("pid-a", "/nas/a", "A", "tester", SOURCE_ID_NAS)
    first.close()

    second = RegistryDB(path)
    try:
        assert _user_version(second) == LATEST_VERSION
        assert len(second.list_sources()) == 3
        ids = [p["id"] for p in second.list_projects()]
        assert ids == ["global", "pid-a"]
    finally:
        second.close()


def test_read_only_open_of_a_missing_file_raises_and_creates_nothing(tmp_path) -> None:
    path = tmp_path / "missing" / "registry.db"
    with pytest.raises(sqlite3.OperationalError):
        RegistryDB(str(path), read_only=True)
    assert not path.exists()
    assert not path.parent.exists()


def test_read_only_open_reads_and_refuses_writes(tmp_path) -> None:
    path = str(tmp_path / "registry.db")
    RegistryDB(path).close()

    reader = RegistryDB(path, read_only=True)
    try:
        assert [s["id"] for s in reader.list_sources()] == sorted(
            [SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_OPENCODE_K11]
        )
        with pytest.raises(sqlite3.OperationalError):
            reader.upsert_project("pid-x", "/nas/x", "X", "tester", SOURCE_ID_NAS)
    finally:
        reader.close()


def _set_user_version(path: str, version: int) -> None:
    """Set PRAGMA user_version of a registry file directly, to simulate another schema version."""
    conn = sqlite3.connect(path)
    try:
        conn.execute(f"PRAGMA user_version = {int(version)}")
        conn.commit()
    finally:
        conn.close()


def test_read_only_open_of_a_v6_registry_refuses_with_the_fix_named(tmp_path) -> None:
    path = str(tmp_path / "registry.db")
    RegistryDB(path).close()
    _set_user_version(path, 6)

    with pytest.raises(registry_module.RegistryOutdatedError) as info:
        RegistryDB(path, read_only=True)

    message = str(info.value)
    assert "schema version 6" in message
    assert f"needs version {LATEST_VERSION}" in message
    assert "utils/rag_registrar_setup.py" in message
    assert "restart the ingest API" in message
    # The refusal never migrates: the file is still at version 6.
    conn = sqlite3.connect(path)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 6
    finally:
        conn.close()


def test_read_only_open_of_a_newer_registry_refuses(tmp_path) -> None:
    path = str(tmp_path / "registry.db")
    RegistryDB(path).close()
    _set_user_version(path, LATEST_VERSION + 1)

    with pytest.raises(registry_module.RegistryOutdatedError, match=f"schema version {LATEST_VERSION + 1}"):
        RegistryDB(path, read_only=True)


def test_writable_open_of_a_newer_registry_refuses_and_leaves_user_version(tmp_path) -> None:
    path = str(tmp_path / "registry.db")
    RegistryDB(path).close()
    _set_user_version(path, LATEST_VERSION + 1)

    with pytest.raises(registry_module.RegistryOutdatedError) as info:
        RegistryDB(path)

    assert f"schema version {LATEST_VERSION + 1}" in str(info.value)
    assert f"newer than the {LATEST_VERSION} this code knows" in str(info.value)
    # The refusal runs before any migration or WAL change: the file is still at LATEST_VERSION + 1.
    conn = sqlite3.connect(path)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == LATEST_VERSION + 1
    finally:
        conn.close()


def test_writable_open_migrates_a_v6_registry_that_read_only_refuses(tmp_path) -> None:
    # The refusal's advice is true: a writable open brings the registry to the current version,
    # after which the read-only open is accepted.
    path = str(tmp_path / "registry.db")
    RegistryDB(path).close()
    _set_user_version(path, 6)

    RegistryDB(path).close()
    reader = RegistryDB(path, read_only=True)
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
    db = RegistryDB(str(tmp_path / "registry.db"))
    try:
        columns = {column[1]: column for column in _table_columns(db, "intake")}
        for name in INTAKE_B2_COLUMNS:
            assert name in columns
            # PRAGMA table_info: index 3 is notnull. Every new column is nullable.
            assert columns[name][3] == 0
    finally:
        db.close()


def test_migration_three_adds_the_columns_and_keeps_existing_rows(tmp_path, monkeypatch) -> None:
    """A version-2 registry with an intake row upgrades in place: the row survives and the new columns are NULL."""
    old_path = str(tmp_path / "old" / "registry.db")
    with monkeypatch.context() as patch:
        # Open with migrations 1 and 2 only, so the registry is at version 2.
        patch.setattr(registry_module, "_MIGRATIONS", registry_module._MIGRATIONS[:2])
        old = RegistryDB(old_path)
        # The version-2 table has no owner, tag or project_id, so the row is written with the old columns.
        old._conn.execute(
            "INSERT INTO intake (id, source_id, kind, key, status, created_at, updated_at) "
            "VALUES ('row-1', 'MBP', 'delete', '/Users/fotel/MBP/a.md', 'received', "
            "'2026-11-19T00:00:00', '2026-11-19T00:00:00')"
        )
        old._conn.commit()
        old.close()

    upgraded = RegistryDB(old_path)
    try:
        assert _user_version(upgraded) == LATEST_VERSION
        names = {column[1] for column in _table_columns(upgraded, "intake")}
        assert set(INTAKE_B2_COLUMNS) <= names
        row = upgraded.intake_by_id("row-1")
        assert row["key"] == "/Users/fotel/MBP/a.md"
        assert [row[name] for name in INTAKE_B2_COLUMNS] == [None, None, None]
    finally:
        upgraded.close()
