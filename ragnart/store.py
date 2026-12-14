"""
Store: the ragnart project tables, kept apart from the ingestion queue (v0.3, session A).

The store is one SQLite file, sqlite/store.db, beside rag_state.db. It holds:
  - sources:            the sources RAGNART ingests from: registry sources (ingested by the registry) and
                        endpoint sources (submitted to by a host through the ingestion API);
  - intake:             requests received from endpoint sources, waiting for the registry's intake
                        worker, and their results;
  - projects:           the ragnart projects, with their home source;
  - project_tags:       the tags of each project;
  - project_references: links from a project to sessions or other projects (v0.4 writes them);
  - grants:             who may use a project.

The ingestion queue (ingestion_queue) stays in rag_state.db (ragnart/state.py). The two
files are separate, so each has its own schema version (PRAGMA user_version). The
store's schema version is 10; its migrations are in _MIGRATIONS below. Migration 3 added the
intake owner, tag and project_id columns, and migration 4 (v0.4a) the unique index on project names.
Migration 5 adds the meta table (the registry's name), and migration 6 renames sources.kind 'hub'
to 'registrar' by rebuilding the sources table. Migration 7 (v0.4b, S3) adds the clients table: the
clients that may call the search API, each with the SHA-256 hash of its shared secret (ragnart/auth.py).
Migration 8 (v0.4b, pass 2 of the rename) renames sources.kind 'registrar' to 'registry' by rebuilding the
sources table, and the meta key 'registrar_name' to 'registry_name'. Migration 9 (v0.4b, NB-1) adds
projects.missing_since: the time a registered project's marker was first not found (NULL when it is seen).

Source ids are case-preserving for storage and display, and every comparison of them is
case-insensitive. A unique index on sources(id COLLATE NOCASE) makes 'MBP' and 'mbp' the
same source, so only one of them can be registered. Project names get the same rule from
migration 4: a unique index on projects(name COLLATE NOCASE), so 'ACME' and 'acme' cannot both
name a project (design §14 D45).

Opening a StoreDB with read_only=False creates the file if needed and applies any
pending migration. Opening it with read_only=True never writes.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import identity
from .identity import META_TABLE_SQL
from .schema import (
    SOURCE_ID_CLAUDE_LINUX_SHARED_NFS,
    SOURCE_ID_NAS,
    SOURCE_ID_OPENCODE_K11,
    UNPROCESSABLE_PREFIX,
    validate_source_id,
)

logger = logging.getLogger(__name__)

# Schema migrations, applied in __init__. The same rules as ragnart/state.py _MIGRATIONS:
# the version lives in PRAGMA user_version, migrations run in ascending order, and each
# statement runs on its own with any sqlite3.OperationalError ignored, so a migration that
# crashed part-way can be re-run.
_MIGRATIONS: list[tuple[int, list[str]]] = [
    (1, [
        # The sources. secret stays NULL until session B stores a source secret.
        """
        CREATE TABLE IF NOT EXISTS sources (
            id             TEXT PRIMARY KEY,
            connector      TEXT NOT NULL,
            owner_binding  TEXT,
            secret         TEXT
        )
        """,
        # The ragnart projects. home_source_id names the source the project's marker was found in.
        """
        CREATE TABLE IF NOT EXISTS projects (
            id              TEXT PRIMARY KEY,
            path            TEXT,
            name            TEXT,
            owner           TEXT,
            home_source_id  TEXT
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS project_tags (
            project_id  TEXT NOT NULL,
            key         TEXT NOT NULL,
            value       TEXT NOT NULL,
            PRIMARY KEY (project_id, key)
        )
        """,
        # Links from a project to a session or another project. kind is checked by the
        # database. working is the v0.4 working flag; v0.3 writes the default only.
        """
        CREATE TABLE IF NOT EXISTS project_references (
            project_id  TEXT NOT NULL,
            kind        TEXT NOT NULL CHECK (kind IN ('session', 'project')),
            target_id   TEXT NOT NULL,
            working     INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (project_id, kind, target_id)
        )
        """,
        # Same columns as the grants table in ragnart/state.py migration 2.
        """
        CREATE TABLE IF NOT EXISTS grants (
            project_id  TEXT NOT NULL,
            principal   TEXT NOT NULL,
            role        TEXT NOT NULL,
            granted_by  TEXT,
            granted_at  TEXT,
            PRIMARY KEY (project_id, principal)
        )
        """,
        # The three sources built in v0.3. The values are the SOURCE_ID_* constants and fixed
        # text, not input. owner_binding says where the source's owner mapping is configured.
        # Instance-value exemption: these are the home registry's source ids, seeded into every new store.
        # This is frozen migration content (an applied migration never changes), kept as it is on purpose;
        # it is tracked as an open item (seeded source rows of store migrations 1 and 2).
        f"INSERT OR IGNORE INTO sources (id, connector, owner_binding) "
        f"VALUES ('{SOURCE_ID_NAS}', 'filesystem', 'crawl roots mapping in ragnart.yaml')",
        f"INSERT OR IGNORE INTO sources (id, connector, owner_binding) "
        f"VALUES ('{SOURCE_ID_CLAUDE_LINUX_SHARED_NFS}', 'claude_code', 'claude_chats roots mapping in ragnart.yaml')",
        f"INSERT OR IGNORE INTO sources (id, connector, owner_binding) "
        f"VALUES ('{SOURCE_ID_OPENCODE_K11}', 'opencode', 'opencode.owner in ragnart.yaml')",
        # The reserved 'global' project: no path, no owner, no home source. The same values
        # as the seed in ragnart/state.py migration 2, without the columns this store drops.
        "INSERT OR IGNORE INTO projects (id, path, name, owner, home_source_id) "
        "VALUES ('global', NULL, 'Global', NULL, NULL)",
    ]),
    (2, [
        # secret is renamed, not replaced: migration 1 left it empty, so nothing is lost. The
        # column now holds only the SHA-256 hex digest of a source's secret, never the secret.
        "ALTER TABLE sources RENAME COLUMN secret TO secret_hash",
        # kind is 'hub' for a source the registry ingests itself, 'endpoint' for a source that a host
        # submits to through the ingestion API. The default makes every existing row a registry source.
        # The CHECK refuses any other value, so a bad kind cannot be written even by direct SQL.
        "ALTER TABLE sources ADD COLUMN kind TEXT NOT NULL DEFAULT 'hub' "
        "CHECK (kind IN ('hub', 'endpoint'))",
        # owner is the fixed owner of an endpoint source. Registry sources keep owner_binding instead.
        "ALTER TABLE sources ADD COLUMN owner TEXT",
        # Source ids are unique case-insensitively, so 'MBP' and 'mbp' cannot both be registered.
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_sources_id_nocase ON sources(id COLLATE NOCASE)",
        # The three sources built in v0.3 are registry sources. Set explicitly, although the default
        # already gives them 'hub'. The values are the SOURCE_ID_* constants, not input.
        # Frozen migration content, like the seed of migration 1; tracked as an open item.
        "UPDATE sources SET kind = 'hub' "
        f"WHERE id IN ('{SOURCE_ID_NAS}', '{SOURCE_ID_CLAUDE_LINUX_SHARED_NFS}', '{SOURCE_ID_OPENCODE_K11}')",
        # One row per request from an endpoint source. kind says what to do, status says how far
        # the registry's intake worker has got. Payload columns are filled as the kind needs them:
        # text for an upsert sent as text, spool_path for an upsert sent as bytes, new_key for a
        # change_key. metadata holds a JSON object. modified_at is the item's modification time as
        # an ISO-8601 UTC string, when the endpoint sent one. The result columns are set by the worker.
        """
        CREATE TABLE IF NOT EXISTS intake (
            id                TEXT PRIMARY KEY,
            source_id         TEXT NOT NULL,
            kind              TEXT NOT NULL CHECK (kind IN ('upsert', 'delete', 'change_key', 'change_metadata')),
            key               TEXT NOT NULL,
            new_key           TEXT,
            file_type         TEXT,
            text              TEXT,
            metadata          TEXT,
            modified_at       TEXT,
            spool_path        TEXT,
            status            TEXT NOT NULL DEFAULT 'received'
                              CHECK (status IN ('received', 'processing', 'completed', 'ignored', 'failed')),
            admission_reason  TEXT,
            error             TEXT,
            chunk_count       INTEGER,
            content_hash      TEXT,
            pipeline_version  TEXT,
            created_at        TEXT NOT NULL,
            updated_at        TEXT NOT NULL
        )
        """,
        # The intake worker takes the oldest 'received' rows, so this index serves that query.
        "CREATE INDEX IF NOT EXISTS idx_intake_status_created ON intake (status, created_at)",
    ]),
    (3, [
        # Per-request fields that an upsert may carry (session B2). Each is nullable: NULL means the
        # request did not send it, and the intake worker falls back to the source's own setting.
        # owner is the item's owner, sent only by a source whose store owner is NULL (multi-owner
        # sources such as nas). tag is the item's tag. project_id is the ragnart project the item
        # belongs to, or 'global'.
        "ALTER TABLE intake ADD COLUMN owner TEXT",
        "ALTER TABLE intake ADD COLUMN tag TEXT",
        "ALTER TABLE intake ADD COLUMN project_id TEXT",
    ]),
    (4, [
        # Project names are unique case-insensitively (design §14 D45): a name is what a scope term
        # (name:<name>) resolves, so two projects must never share one. NULL names are not compared,
        # because SQLite treats NULLs as distinct in a unique index.
        # Two existing projects with names that differ only in case make this statement raise
        # sqlite3.IntegrityError. That is not an OperationalError, so the loop below does not swallow it:
        # StoreDB() raises, and the store stays at version 3 until the duplicate name is resolved.
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_projects_name_nocase ON projects(name COLLATE NOCASE)",
    ]),
    # Migration 5 (v0.4b, session S1): the meta table, which holds the registry's name (ragnart/identity.py).
    (5, [
        META_TABLE_SQL,
    ]),
    # Migration 6 (v0.4b, session S1): sources.kind 'hub' becomes 'registrar'. SQLite cannot change a
    # CHECK constraint in place, so the table is rebuilt. This entry carries no statements: the rebuild
    # runs in _migrate_v6_sources_kind_rename(), as one transaction, not through the per-statement loop.
    (6, []),
    # Migration 7 (v0.4b, session S3): the clients of the search API. A client is a caller that presents a shared
    # secret (ragnart/auth.py). Only the SHA-256 hex digest of its secret is stored, never the secret. The id is
    # unique case-insensitively, as the source ids are (migration 3 / sources). principal stays NULL under the
    # shared-secret mode: a client is not a principal (design D48).
    (7, [
        """
        CREATE TABLE IF NOT EXISTS clients (
            id          TEXT PRIMARY KEY,
            secret_hash TEXT NOT NULL,
            principal   TEXT,
            created_at  TEXT NOT NULL
        )
        """,
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_clients_id_nocase ON clients(id COLLATE NOCASE)",
    ]),
    # Migration 8 (v0.4b, pass 2 of the rename): sources.kind 'registrar' becomes 'registry', and the meta key
    # 'registrar_name' becomes 'registry_name'. The sources table is rebuilt, so this entry carries no statements:
    # the rebuild and the key rename run in _migrate_v8_registry_rename(), as one transaction.
    (8, []),
    # Migration 9 (v0.4b, NB-1): projects.missing_since, the time a registered project's marker was first not found.
    # NULL means the marker was seen. It is additive: an older reader that names its columns is not affected.
    (9, [
        "ALTER TABLE projects ADD COLUMN missing_since TEXT",
    ]),
    (10, [
        # How many times a run was interrupted while this request was processing (D88). A second interruption makes
        # the request unprocessable (StoreDB.reset_processing_intake). Existing rows start at 0.
        "ALTER TABLE intake ADD COLUMN interrupted_count INTEGER NOT NULL DEFAULT 0",
    ]),
    (11, [
        # The registry's answer for a .url upsert (D92): the target's modified time and version as its connector
        # reported them, and whether the item changed (1), was unchanged (0), or the request has no such answer (NULL).
        "ALTER TABLE intake ADD COLUMN target_modified_at TEXT",
        "ALTER TABLE intake ADD COLUMN target_version TEXT",
        "ALTER TABLE intake ADD COLUMN changed INTEGER",
    ]),
]

# The result columns of an intake row that the registry's intake worker may set. The request's own
# fields (source, kind, key, text, metadata, ...) are fixed at insert time and never listed here.
_UPDATABLE_INTAKE_FIELDS = frozenset({
    "status",
    "spool_path",
    "admission_reason",
    "error",
    "chunk_count",
    "content_hash",
    "pipeline_version",
    "target_modified_at",
    "target_version",
    "changed",
})


def _now() -> str:
    """
    Return the current UTC time as an ISO-8601 string with a fixed six-digit microsecond field.

    The fixed width keeps string order equal to time order, which the intake queue relies on.
    """
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _intake_row_to_dict(row: sqlite3.Row) -> dict:
    """Return an intake row as a dict, with its metadata JSON decoded back into a dict."""
    data = dict(row)
    if data["metadata"] is not None:
        data["metadata"] = json.loads(data["metadata"])
    return data


class StoreOutdatedError(RuntimeError):
    """
    A store whose schema version is not the one this code expects, opened read-only.

    A read-only open never migrates, so a store below the newest migration would fail later on a
    missing table. A store above it was written by newer code. Both are refused at open.
    """


def latest_store_version() -> int:
    """Return the newest schema version in _MIGRATIONS, the version this code expects."""
    return _MIGRATIONS[-1][0]


def _outdated_message(db_path: str, found: int, latest: int) -> str:
    """Return the refusal text for a read-only open of a store at the wrong schema version."""
    if found < latest:
        return (
            f"store {db_path} is at schema version {found}, but this code needs version {latest}: "
            "open it writable once (run utils/rag_registry_setup.py, or restart the ingest API), "
            "then start this again"
        )
    return (
        f"store {db_path} is at schema version {found}, newer than the {latest} this code knows: "
        "run the newer RAGNART code that wrote it, or restore an older store"
    )


class StoreDB:
    """The store: sources, ragnart projects, their tags, references and grants."""

    def __init__(self, db_path: str, read_only: bool = False) -> None:
        """
        Open the store.

        With ``read_only=True`` the file is opened through a ``mode=ro`` URI and nothing is
        written: no directory is created, WAL mode is not set and the migrations do not run.
        A write on a read-only StoreDB raises sqlite3.OperationalError. A missing file
        raises sqlite3.OperationalError too; it is never created.
        A read-only open also refuses, with StoreOutdatedError, any store whose
        PRAGMA user_version is not the latest migration version: below it, the schema is
        missing tables this code reads; above it, the store was written by newer code.
        Only a writable open (which migrates) brings an older store up to date. A writable open
        refuses, with StoreOutdatedError and no change to the file, a store above the latest version.
        """
        self._db_path = db_path
        if read_only:
            # as_uri() percent-encodes characters that are special in a URI.
            uri = Path(db_path).absolute().as_uri() + "?mode=ro"
            self._conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            try:
                found = self._conn.execute("PRAGMA user_version").fetchone()[0]
            except sqlite3.Error:
                # Not a readable SQLite file: do not leak the connection, let the caller see the error.
                self._conn.close()
                raise
            latest = latest_store_version()
            if found != latest:
                self._conn.close()
                raise StoreOutdatedError(_outdated_message(db_path, found, latest))
            return
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        # A writable open refuses a store newer than this code: migrating would not undo what
        # the newer code wrote, and the older code must not run against it. Checked before WAL and
        # the migrations, so a refused open leaves the file as it was.
        found = self._conn.execute("PRAGMA user_version").fetchone()[0]
        latest = latest_store_version()
        if found > latest:
            self._conn.close()
            raise StoreOutdatedError(_outdated_message(db_path, found, latest))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._apply_migrations()

    def _apply_migrations(self) -> None:
        """
        Bring the store up to the newest version in _MIGRATIONS.

        Reads PRAGMA user_version, runs every migration above it in order and records each
        applied version. A store already at the newest version runs nothing.
        """
        current = self._conn.execute("PRAGMA user_version").fetchone()[0]
        for version, statements in _MIGRATIONS:
            if version <= current:
                continue
            if version == 6:
                # The table rebuild must be all-or-nothing, so it is not run through the loop below:
                # that loop swallows sqlite3.OperationalError, which would hide a half-done rebuild.
                self._migrate_v6_sources_kind_rename()
            elif version == 8:
                # Same reason as migration 6: the rebuild and the meta key rename are one transaction.
                self._migrate_v8_registry_rename()
            else:
                for statement in statements:
                    try:
                        self._conn.execute(statement)
                    except sqlite3.OperationalError:
                        pass  # The work is already in the database (e.g. a table that exists).
            # user_version is set last, so a crash before this line re-runs the whole version.
            self._conn.execute(f"PRAGMA user_version = {int(version)}")
            self._conn.commit()
            logger.info("Applied store schema migration %d", version)

    def _migrate_v6_sources_kind_rename(self) -> None:
        """
        Migration 6: rename the sources kind 'hub' to 'registrar', by rebuilding the sources table.

        The new table is named sources_new and has the same columns, in the same order, with the
        same types and NOT NULL rules as the table migrations 1 to 5 leave behind. The only changes
        are the kind default ('registrar') and the kind CHECK, which now allows ('registrar', 'endpoint').
        Every row is copied, and a kind of 'hub' is translated to 'registrar'. Any other kind is kept.
        The unique NOCASE index on id is recreated, because dropping the table drops its indexes.

        The whole rebuild runs in ONE transaction: BEGIN, the rebuild statements, COMMIT. Any failure
        rolls the transaction back, so the original sources table is left exactly as it was, and the
        error is raised. A crash before COMMIT loses the whole rebuild, and the migration runs again
        from the start on the next open. Running it again on a finished rebuild is harmless: no row is 'hub'.

        The explicit BEGIN is used on purpose. Python's sqlite3 module opens a transaction on its own
        only before DML (INSERT, UPDATE, DELETE), and never before DDL. The explicit BEGIN therefore
        covers the DROP and the RENAME too, so a failure after the DROP still rolls back.
        """
        # No transaction is open at this point: every earlier migration ends with a commit.
        self._conn.execute("BEGIN")
        try:
            # The new table. Its columns match migrations 1 to 5 exactly, including the column order.
            self._conn.execute(
                """
                CREATE TABLE sources_new (
                    id             TEXT PRIMARY KEY,
                    connector      TEXT NOT NULL,
                    owner_binding  TEXT,
                    secret_hash    TEXT,
                    kind           TEXT NOT NULL DEFAULT 'registrar'
                                   CHECK (kind IN ('registrar', 'endpoint')),
                    owner          TEXT
                )
                """
            )
            # Copy every row. The column list is explicit, so the copy does not depend on column order.
            # The CASE translates the old kind 'hub' to 'registrar'; any other value is copied unchanged.
            self._conn.execute(
                "INSERT INTO sources_new (id, connector, owner_binding, secret_hash, kind, owner) "
                "SELECT id, connector, owner_binding, secret_hash, "
                "CASE kind WHEN 'hub' THEN 'registrar' ELSE kind END, owner "
                "FROM sources"
            )
            # Replace the old table with the new one, and restore the case-insensitive id index.
            self._conn.execute("DROP TABLE sources")
            self._conn.execute("ALTER TABLE sources_new RENAME TO sources")
            self._conn.execute(
                "CREATE UNIQUE INDEX idx_sources_id_nocase ON sources(id COLLATE NOCASE)"
            )
            self._conn.commit()
        except BaseException:
            # Undo everything since BEGIN, including the DROP, so the original table survives.
            self._conn.rollback()
            raise

    def _migrate_v8_registry_rename(self) -> None:
        """
        Migration 8: rename the sources kind 'registrar' to 'registry', and the meta key 'registrar_name'
        to 'registry_name', in ONE transaction.

        The sources table is rebuilt the same way as in migration 6: a new table sources_new with the same
        columns, in the same order, with the same types and NOT NULL rules. The only changes are the kind
        default ('registry') and the kind CHECK, which now allows ('registry', 'endpoint'). Every row is copied,
        and a kind of 'registrar' is translated to 'registry'; any other kind is kept. The unique NOCASE index
        on id is recreated, because dropping the table drops its indexes.

        The meta key is then renamed, so the identity guard (ragnart/identity.py) reads the same name it wrote.
        The meta table exists here, because migration 5 creates it before this one. On a store with no
        registrar_name row (a fresh store) the UPDATE changes nothing.

        The explicit BEGIN and the rollback on any failure follow migration 6: a failure anywhere, including
        the meta rename, leaves the sources table and the meta key exactly as they were. A crash before COMMIT
        re-runs the whole migration on the next writable open.
        """
        # No transaction is open at this point: every earlier migration ends with a commit.
        self._conn.execute("BEGIN")
        try:
            self._conn.execute(
                """
                CREATE TABLE sources_new (
                    id             TEXT PRIMARY KEY,
                    connector      TEXT NOT NULL,
                    owner_binding  TEXT,
                    secret_hash    TEXT,
                    kind           TEXT NOT NULL DEFAULT 'registry'
                                   CHECK (kind IN ('registry', 'endpoint')),
                    owner          TEXT
                )
                """
            )
            # The CASE translates the old kind 'registrar' to 'registry'; any other value is copied unchanged.
            self._conn.execute(
                "INSERT INTO sources_new (id, connector, owner_binding, secret_hash, kind, owner) "
                "SELECT id, connector, owner_binding, secret_hash, "
                "CASE kind WHEN 'registrar' THEN 'registry' ELSE kind END, owner "
                "FROM sources"
            )
            self._conn.execute("DROP TABLE sources")
            self._conn.execute("ALTER TABLE sources_new RENAME TO sources")
            self._conn.execute(
                "CREATE UNIQUE INDEX idx_sources_id_nocase ON sources(id COLLATE NOCASE)"
            )
            self._conn.execute(
                "UPDATE meta SET key = 'registry_name' WHERE key = 'registrar_name'"
            )
            self._conn.commit()
        except BaseException:
            # Undo everything since BEGIN, including the DROP and the meta rename.
            self._conn.rollback()
            raise

    # ------------------------------------------------------------------
    # Registry identity (ragnart/identity.py)

    def check_or_set_identity(self, registry_name: str) -> None:
        """
        Writer check: store the registry name on first use, refuse a store that belongs to another name.

        Called by every writable entry point after its configuration is loaded. Raises
        RegistryIdentityError on a mismatch.
        """
        identity.check_or_set_identity(self._conn, registry_name)

    def check_identity_read_only(self, registry_name: str) -> None:
        """
        Reader check: refuse a store whose stored registry name differs, or that has no name yet.

        Never writes. Raises RegistryIdentityError on a mismatch or when no name is stored.
        """
        identity.check_identity_read_only(self._conn, registry_name)

    # ------------------------------------------------------------------
    # Sources

    def list_sources(self) -> list[dict]:
        """
        Return every registered source as {id, connector, owner_binding}, sorted by id.

        The secret_hash column is never returned, so a caller cannot read a secret hash through
        this method. source_by_id() returns the hash, for the one caller that must check it.
        """
        cur = self._conn.execute(
            "SELECT id, connector, owner_binding FROM sources ORDER BY id"
        )
        return [dict(row) for row in cur.fetchall()]

    def register_source(
        self,
        source_id: str,
        connector: str,
        kind: str,
        owner: str | None,
        secret_hash: str | None,
        owner_binding: str | None = None,
    ) -> None:
        """
        Register a new source. Only the SHA-256 hex digest of its secret is stored, never the secret.

        The id is checked with validate_source_id() first, then stored as given (case preserved).
        An id that matches an existing one case-insensitively is refused: the unique index on
        sources(id COLLATE NOCASE) rejects it, and that rejection is raised here as ValueError.

        Args:
            source_id:     The id to register, e.g. 'MBP'.
            connector:     The connector type, e.g. 'filesystem' or 'claude_code'.
            kind:          'registry' (ingested by the registry itself) or 'endpoint' (submitted to by a host).
            owner:         The fixed owner of an endpoint source; None for a registry source.
            secret_hash:   The SHA-256 hex digest of the source's secret; None for a source that holds no secret
                           (a catalogue registry source, which a host never submits to).
            owner_binding: Free text saying where a registry source's owner mapping is configured; None
                           when the caller does not record one (endpoint sources, and earlier callers).

        Raises:
            ValueError: the id is invalid or reserved, the kind is unknown, or the id is already
                        registered in any letter case.
        """
        validate_source_id(source_id)
        if kind not in ("registry", "endpoint"):
            raise ValueError(f"unknown source kind {kind!r}: use 'registry' or 'endpoint'")
        try:
            self._conn.execute(
                "INSERT INTO sources (id, connector, kind, owner, secret_hash, owner_binding) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (source_id, connector, kind, owner, secret_hash, owner_binding),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                f"source id {source_id!r} is already registered (ids are compared case-insensitively)"
            ) from exc
        self._conn.commit()

    def sources_full(self) -> list[dict]:
        """
        Return every source with its bookkeeping columns, sorted by id, as dicts.

        Each dict has id, connector, kind, owner, owner_binding and secret_hash. This is a superset of
        list_sources(), which keeps its narrower contract for its existing callers. The secret_hash is
        returned for the caller's own check (the prune of unused seed sources refuses a source that holds
        one); the plaintext secret is never stored, so it cannot be returned.
        """
        cur = self._conn.execute(
            "SELECT id, connector, kind, owner, owner_binding, secret_hash FROM sources ORDER BY id"
        )
        return [dict(row) for row in cur.fetchall()]

    def remove_registry_source(self, source_id: str) -> bool:
        """
        Delete one registry source row, compared case-insensitively, and return True if a row was deleted.

        This is the database-layer guard, independent of any caller's own checks. It refuses, with
        ValueError, a row whose kind is not 'registry' (an endpoint source is removed only by its own
        tool) and a row that holds a secret hash (a source a host may submit to). Returns False when no
        source has that id. It does not check intake rows, projects or queue rows: the caller decides
        whether a source is unused (see utils/rag_registry_setup.py).
        """
        row = self.source_by_id(source_id)
        if row is None:
            return False
        if row["kind"] != "registry":
            raise ValueError(f"refusing to remove source {row['id']!r}: kind is {row['kind']!r}, not 'registry'")
        if row["secret_hash"] is not None:
            raise ValueError(f"refusing to remove source {row['id']!r}: it holds a secret hash")
        cur = self._conn.execute(
            "DELETE FROM sources WHERE id = ? COLLATE NOCASE", (row["id"],)
        )
        self._conn.commit()
        return cur.rowcount > 0

    def source_by_id(self, source_id: str) -> dict | None:
        """
        Return the source whose id equals source_id, compared case-insensitively, or None.

        The dict has id (the stored id, in its stored case), connector, kind, owner and
        secret_hash. The request gate uses secret_hash to check a presented secret. The
        plaintext secret is never stored, so it cannot be returned.
        """
        row = self._conn.execute(
            "SELECT id, connector, kind, owner, secret_hash FROM sources WHERE id = ? COLLATE NOCASE",
            (source_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def sources_with_secret(self) -> list[dict]:
        """
        Return every source that holds a secret, of any kind, as {id, connector, owner, secret_hash}.

        This is the set the ingestion API's auth gate compares a presented secret against. The kind
        no longer decides who may submit: a source with a secret hash may submit, and a source
        without one may not (its secret_hash is NULL). The hash is returned for the comparison only.
        """
        cur = self._conn.execute(
            "SELECT id, connector, owner, secret_hash FROM sources "
            "WHERE secret_hash IS NOT NULL ORDER BY id"
        )
        return [dict(row) for row in cur.fetchall()]

    def register_client(self, client_id: str, secret_hash: str, principal: str | None = None) -> None:
        """
        Register a client of the search API. Only the SHA-256 hex digest of its secret is stored.

        The id is stored as given (case preserved) and must be unique case-insensitively: a second
        registration whose id differs only in case is refused here as ValueError, as for the sources.

        Args:
            client_id:   The client's id, e.g. 'aws-mba'. Must not be empty.
            secret_hash: The SHA-256 hex digest of the client's shared secret.
            principal:   Reserved for a later mode. None under shared-secret (design D48).

        Raises:
            ValueError: the id is empty, or it is already registered in any letter case.
        """
        if not client_id or not client_id.strip():
            raise ValueError("a client id must not be empty")
        try:
            self._conn.execute(
                "INSERT INTO clients (id, secret_hash, principal, created_at) VALUES (?, ?, ?, ?)",
                (client_id, secret_hash, principal, _now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                f"client id {client_id!r} is already registered (ids are compared case-insensitively)"
            ) from exc
        self._conn.commit()

    def client_by_id(self, client_id: str) -> dict | None:
        """
        Return the client whose id equals client_id, compared case-insensitively, or None.

        The dict has id (the stored id, in its stored case), principal and created_at. The hash is not
        returned: the client-registration tool needs only the id, to refuse a duplicate or to rotate.
        """
        row = self._conn.execute(
            "SELECT id, principal, created_at FROM clients WHERE id = ? COLLATE NOCASE",
            (client_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def list_clients(self) -> list[dict]:
        """
        Return every registered client as {id, created_at}, sorted by id. Never includes a secret hash.

        Used by the --list mode of utils/rag_client_register.py.
        """
        cur = self._conn.execute("SELECT id, created_at FROM clients ORDER BY id")
        return [dict(row) for row in cur.fetchall()]

    def set_client_secret_hash(self, client_id: str, secret_hash: str) -> bool:
        """
        Replace the stored secret hash of one client, compared case-insensitively, and return True if a row changed.

        Used by the secret-rotation mode of utils/rag_client_register.py. Only the SHA-256 hex digest is passed
        in and stored, never the plaintext secret. Returns False when no client has that id.
        """
        cur = self._conn.execute(
            "UPDATE clients SET secret_hash = ? WHERE id = ? COLLATE NOCASE",
            (secret_hash, client_id),
        )
        self._conn.commit()
        return cur.rowcount > 0

    def clients_with_secret(self) -> list[dict]:
        """
        Return every registered client as {id, secret_hash, principal}.

        This is the set the search API's authenticator compares a presented secret against. The hash is
        returned for the comparison only; the search API never returns it to a caller.
        """
        cur = self._conn.execute(
            "SELECT id, secret_hash, principal FROM clients ORDER BY id"
        )
        return [dict(row) for row in cur.fetchall()]

    def set_secret_hash(self, source_id: str, secret_hash: str) -> bool:
        """
        Replace the stored secret hash of one source, compared case-insensitively, and return True if a row changed.

        Used by the secret-rotation mode of utils/rag_source_register.py. Only the SHA-256 hex digest
        is passed in and stored, never the plaintext secret. Returns False when no source has that id.
        """
        cur = self._conn.execute(
            "UPDATE sources SET secret_hash = ? WHERE id = ? COLLATE NOCASE",
            (secret_hash, source_id),
        )
        self._conn.commit()
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Intake: requests from endpoint sources

    def insert_intake(
        self,
        source_id: str,
        kind: str,
        key: str,
        *,
        new_key: str | None = None,
        file_type: str | None = None,
        text: str | None = None,
        metadata: dict | None = None,
        modified_at: str | None = None,
        spool_path: str | None = None,
        request_id: str | None = None,
        owner: str | None = None,
        tag: str | None = None,
        project_id: str | None = None,
    ) -> str:
        """
        Record one request from an endpoint source with status 'received', and return its request id.

        The request id is a uuid4 hex string unless the caller passes one. The API passes its own,
        so the spool file can be named after the request before the row exists: the row is then
        inserted with spool_path already set, and the intake worker never sees a bytes upsert
        without its file. The table checks kind (upsert, delete, change_key or change_metadata).
        metadata is a dict, stored as JSON and returned as a dict. modified_at is stored as given;
        the API has already checked it is an ISO-8601 UTC string. owner, tag and project_id are the
        upsert's dedicated fields (migration 3). They are stored as given, and None when absent.
        """
        if request_id is None:
            request_id = uuid.uuid4().hex
        now = _now()
        self._conn.execute(
            "INSERT INTO intake (id, source_id, kind, key, new_key, file_type, text, metadata, "
            "modified_at, spool_path, owner, tag, project_id, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'received', ?, ?)",
            (
                request_id, source_id, kind, key, new_key, file_type, text,
                None if metadata is None else json.dumps(metadata),
                modified_at, spool_path, owner, tag, project_id, now, now,
            ),
        )
        self._conn.commit()
        return request_id

    def intake_by_id(self, request_id: str) -> dict | None:
        """Return the intake row with this request id as a dict (metadata decoded), or None."""
        row = self._conn.execute("SELECT * FROM intake WHERE id = ?", (request_id,)).fetchone()
        return _intake_row_to_dict(row) if row is not None else None

    def next_intake(self) -> dict | None:
        """
        Claim the oldest claimable 'received' request and mark it 'processing', in one statement.

        A request is claimable only when no EARLIER request of the same source still holds one of
        the item's keys. The claim is refused while an earlier request is 'received' or 'processing'
        and shares a key with it:
          - 'earlier' means an older created_at, with rowid breaking ties (insertion order);
          - the source is compared case-insensitively, as everywhere in this store (COLLATE NOCASE);
          - the keys are compared exactly as stored (case-sensitive, the default BINARY collation);
          - a request's key is matched against the other request's key AND new_key, and its new_key
            against the other's key AND new_key, so a change_key from A to B holds back a later
            upsert of B, and an earlier upsert of A holds back a later change_key from A.
        So requests for one item are applied strictly in order, even with several workers.

        The UPDATE ... RETURNING is a single SQLite statement, so the choice and the claim happen
        together: two claimants cannot take the same row. Returns the claimed row, or None when no
        request is claimable (none waiting, or every waiting one is held back by an earlier one).
        """
        rows = self._conn.execute(
            "UPDATE intake SET status = 'processing', updated_at = ? "
            "WHERE id = ("
            "  SELECT r.id FROM intake r "
            "  WHERE r.status = 'received' "
            "    AND NOT EXISTS ("
            "      SELECT 1 FROM intake o "
            "      WHERE o.source_id COLLATE NOCASE = r.source_id COLLATE NOCASE "
            "        AND o.status IN ('received', 'processing') "
            "        AND (o.created_at < r.created_at "
            "             OR (o.created_at = r.created_at AND o.rowid < r.rowid)) "
            "        AND (o.key = r.key OR o.key = r.new_key "
            "             OR o.new_key = r.key OR o.new_key = r.new_key)"
            "    ) "
            "  ORDER BY r.created_at, r.rowid LIMIT 1"
            ") "
            "RETURNING *",
            (_now(),),
        ).fetchall()
        self._conn.commit()
        return _intake_row_to_dict(rows[0]) if rows else None

    def reset_processing_intake(self) -> tuple[int, int]:
        """
        Recover the requests left 'processing' by an interrupted run, in one transaction (D88).

        A worker that died mid-request leaves its row 'processing', and next_intake() never claims such a row
        again. The intake worker calls this right after it takes the ingestion lock. The lock means no other
        worker is running, so every 'processing' row is an orphan of an earlier run. Each orphan's
        interrupted_count goes up by one. An orphan now at 2 or more was interrupted twice and becomes 'failed'
        with the error 'unprocessable: interrupted twice'. Every other orphan goes back to 'received'.
        updated_at is refreshed on every row that changes.

        Returns (reset_count, unprocessable_count): how many rows were set back to 'received', and how many
        were failed as unprocessable.
        """
        now = _now()
        try:
            self._conn.execute(
                "UPDATE intake SET interrupted_count = interrupted_count + 1, updated_at = ? "
                "WHERE status = 'processing'",
                (now,),
            )
            unprocessable = self._conn.execute(
                "UPDATE intake SET status = 'failed', error = ?, updated_at = ? "
                "WHERE status = 'processing' AND interrupted_count >= 2",
                (f"{UNPROCESSABLE_PREFIX} interrupted twice", now),
            ).rowcount
            reset = self._conn.execute(
                "UPDATE intake SET status = 'received', updated_at = ? WHERE status = 'processing'",
                (now,),
            ).rowcount
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise
        return reset, unprocessable

    def requeue_intake(self, request_id: str, error: str) -> None:
        """
        Put one claimed intake row back to 'received' after a transient error, with the error recorded and
        interrupted_count up by one, so a request requeued and then interrupted still reaches the interrupted-twice
        limit of reset_processing_intake.
        """
        self._conn.execute(
            "UPDATE intake SET status = 'received', error = ?, interrupted_count = interrupted_count + 1, "
            "updated_at = ? WHERE id = ?",
            (error, _now(), request_id),
        )
        self._conn.commit()

    def update_intake(self, request_id: str, **fields) -> None:
        """
        Set result columns of one intake row, and bump its updated_at.

        Only the names in _UPDATABLE_INTAKE_FIELDS may be set (status, spool_path,
        admission_reason, error, chunk_count, content_hash, pipeline_version). Any other name
        raises ValueError before the SQL is built, so a column name never comes from outside.
        """
        unknown = set(fields) - _UPDATABLE_INTAKE_FIELDS
        if unknown:
            raise ValueError(f"cannot update intake field(s): {sorted(unknown)}")
        assignments = [f"{name} = ?" for name in fields] + ["updated_at = ?"]
        self._conn.execute(
            f"UPDATE intake SET {', '.join(assignments)} WHERE id = ?",
            (*fields.values(), _now(), request_id),
        )
        self._conn.commit()

    def intake_for_source(self, source_id: str) -> list[dict]:
        """
        Return every intake row of one source, compared case-insensitively, as dicts.

        Used by the per-source removal tool: its dry-run counts the rows, and its apply reads their
        spool paths before the rows are deleted.
        """
        rows = self._conn.execute(
            "SELECT * FROM intake WHERE source_id = ? COLLATE NOCASE", (source_id,)
        ).fetchall()
        return [_intake_row_to_dict(row) for row in rows]

    def delete_intake_for_source(self, source_id: str) -> int:
        """
        Delete every intake row of one source, compared case-insensitively, and return the count.

        Used by the per-source removal tool. The rows are the source's request history and any
        work still waiting, so removing the source removes them too.
        """
        cur = self._conn.execute(
            "DELETE FROM intake WHERE source_id = ? COLLATE NOCASE", (source_id,)
        )
        self._conn.commit()
        return cur.rowcount

    # ------------------------------------------------------------------
    # Projects

    def project_count_for_home_source(self, source_id: str) -> int:
        """
        Return how many projects name source_id as their home source, compared case-insensitively.

        A project's home source is the source its marker was found in. A registry source with a
        project homed in it is still in use, so the unused-seed prune keeps it.
        """
        row = self._conn.execute(
            "SELECT COUNT(*) FROM projects WHERE home_source_id = ? COLLATE NOCASE", (source_id,)
        ).fetchone()
        return int(row[0])

    def upsert_project(
        self,
        project_id: str,
        path: str | None,
        name: str | None,
        owner: str | None,
        home_source_id: str | None,
    ) -> None:
        """
        Insert a ragnart project, or update the existing row with the same id.

        Idempotent: running the same copy twice leaves one row. Works over the seeded 'global'
        row too, but the sync never calls it for 'global', because 'global' is not a marker project.
        """
        self._conn.execute(
            "INSERT INTO projects (id, path, name, owner, home_source_id) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET "
            "    path = excluded.path, name = excluded.name, owner = excluded.owner, "
            "    home_source_id = excluded.home_source_id, missing_since = NULL",
            (project_id, path, name, owner, home_source_id),
        )
        self._conn.commit()

    def set_project_missing_since(self, project_id: str, when: str) -> None:
        """
        Mark a registered project as not found by its marker, from `when` (ISO-8601 UTC).

        Only a row whose missing_since is NULL is set, so the first sighting of the missing marker keeps its
        time and the grace period is measured from it. A row that is already set, or an unknown id, is left as
        it is. A later upsert of the project (the marker found again) clears it.
        """
        self._conn.execute(
            "UPDATE projects SET missing_since = ? WHERE id = ? AND missing_since IS NULL",
            (when, project_id),
        )
        self._conn.commit()

    def list_projects(self) -> list[dict]:
        """
        Return every row of the projects table, including the reserved 'global' row.

        Each dict has id, path, name, owner, home_source_id and missing_since.
        """
        cur = self._conn.execute(
            "SELECT id, path, name, owner, home_source_id, missing_since FROM projects ORDER BY id"
        )
        return [dict(row) for row in cur.fetchall()]

    def project_by_name(self, name: str) -> dict | None:
        """
        Return the project whose name equals name, compared case-insensitively, or None.

        The dict has the same keys as list_projects(). Migration 4 makes names unique case-insensitively,
        so at most one row matches. The ingestion API uses this to refuse a publish under a taken name (409).
        """
        row = self._conn.execute(
            "SELECT id, path, name, owner, home_source_id, missing_since FROM projects WHERE name = ? COLLATE NOCASE",
            (name,),
        ).fetchone()
        return dict(row) if row is not None else None

    def remove_project(self, project_id: str) -> None:
        """
        Delete a project row and every row keyed on it: tags, references and grants.

        A reference is keyed on the project in two ways: as the referring project (project_id),
        or as a project-kind target (kind 'project', target_id). Both are removed. Items attached
        to the project are not touched here; the sync planner re-attaches them in the same run.
        Never call this for the reserved 'global' id.
        """
        self._conn.execute("DELETE FROM project_tags WHERE project_id = ?", (project_id,))
        self._conn.execute(
            "DELETE FROM project_references "
            "WHERE project_id = ? OR (kind = 'project' AND target_id = ?)",
            (project_id, project_id),
        )
        self._conn.execute("DELETE FROM grants WHERE project_id = ?", (project_id,))
        self._conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        self._conn.commit()

    # ------------------------------------------------------------------
    # Tags

    def replace_project_tags(self, project_id: str, tags: dict[str, str]) -> None:
        """
        Replace the whole tag set of one project with `tags`, in one transaction.

        A tag removed from the marker file therefore disappears here too.
        """
        self._conn.execute("DELETE FROM project_tags WHERE project_id = ?", (project_id,))
        self._conn.executemany(
            "INSERT INTO project_tags (project_id, key, value) VALUES (?, ?, ?)",
            [(project_id, key, value) for key, value in tags.items()],
        )
        self._conn.commit()

    def project_tags(self, project_id: str) -> dict[str, str]:
        """Return the tag set of one project as a {key: value} dict. Empty dict if it has none."""
        cur = self._conn.execute(
            "SELECT key, value FROM project_tags WHERE project_id = ? ORDER BY key",
            (project_id,),
        )
        return {row["key"]: row["value"] for row in cur.fetchall()}

    def project_ids_by_tag(self, key: str, value: str) -> list[str]:
        """
        Return the ids of every ragnart project whose tag `key` equals `value`.

        The result is sorted and empty when no project carries that exact tag.
        Used by scope resolution for `tag:<key>=<value>` terms.
        """
        cur = self._conn.execute(
            "SELECT project_id FROM project_tags WHERE key = ? AND value = ? ORDER BY project_id",
            (key, value),
        )
        return [row["project_id"] for row in cur.fetchall()]

    # ------------------------------------------------------------------
    # Grants

    def upsert_grant(
        self,
        project_id: str,
        principal: str,
        role: str,
        granted_by: str | None,
        granted_at: str | None,
    ) -> None:
        """
        Insert a grant, or replace the grant that already exists for the same project and principal.

        Idempotent: copying the same grant twice leaves one row. Used by the one-off legacy
        migration (utils/rag_store_migrate.py), which copies grants verbatim.
        """
        self._conn.execute(
            "INSERT OR REPLACE INTO grants (project_id, principal, role, granted_by, granted_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (project_id, principal, role, granted_by, granted_at),
        )
        self._conn.commit()

    def list_grants(self) -> list[tuple]:
        """Return every grant as a (project_id, principal, role, granted_by, granted_at) tuple."""
        cur = self._conn.execute(
            "SELECT project_id, principal, role, granted_by, granted_at FROM grants "
            "ORDER BY project_id, principal"
        )
        return [tuple(row) for row in cur.fetchall()]

    # ------------------------------------------------------------------
    # Tags, every project at once

    def list_all_tags(self) -> list[tuple]:
        """Return every tag row as a (project_id, key, value) tuple, across all projects."""
        cur = self._conn.execute(
            "SELECT project_id, key, value FROM project_tags ORDER BY project_id, key"
        )
        return [tuple(row) for row in cur.fetchall()]

    def close(self) -> None:
        self._conn.close()
