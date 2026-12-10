"""
SQLite-backed ingestion queue for the RAG pipeline.

Tracks every NFS file through its ingestion lifecycle:
  pending → processing → completed
                       → pending  (auto-retry; retry_count < max_retries)
                       → ignored  (exhausted max_retries; skip_reason = last error)

'failed' is not used by the automatic path. It only appears if set manually via SQL.
discover_or_update() resets any 'failed' row to 'pending' as a safety net.

Uses a dedicated rag_state.db so chat_store.db stays unaffected.
All methods are synchronous, matching the ChatStore pattern in chat_store.py.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from . import identity
from .identity import META_TABLE_SQL
from .message_owner import HolderFacts, changed_owners, choose_owner
from .turn_time import normalize_turn_timestamp
from .schema import GLOBAL_PROJECT_ID

logger = logging.getLogger(__name__)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS ingestion_queue (
    file_path       TEXT PRIMARY KEY,
    owner           TEXT NOT NULL,
    last_modified   REAL NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending',
    error_msg       TEXT,
    retry_count     INTEGER NOT NULL DEFAULT 0,
    max_retries     INTEGER NOT NULL DEFAULT 5,
    started_at      TEXT,
    completed_at    TEXT,
    progress_detail TEXT,
    skip_reason     TEXT
);
"""

# Schema migrations, applied in __init__ after CREATE TABLE IF NOT EXISTS.
#
# The schema version lives in SQLite's own `PRAGMA user_version`. A database at
# version N has every migration with version <= N applied. Migrations run in
# ascending version order; each one is a list of SQL statements.
#
# Each statement runs on its own and any sqlite3.OperationalError is ignored.
# A statement whose work is already in the database (an ADD COLUMN for a column
# that exists, for example) is skipped, so a migration can be re-run safely after
# a crash part-way through. The live DB has user_version 0 but already has
# skip_reason, so version 1 must tolerate that.
_MIGRATIONS: list[tuple[int, list[str]]] = [
    (1, [
        # Add skip_reason column introduced with the 'ignored' status.
        "ALTER TABLE ingestion_queue ADD COLUMN skip_reason TEXT",
        # Raise max_retries from 3 to 5 for all existing rows that still have the old default.
        "UPDATE ingestion_queue SET max_retries = 5 WHERE max_retries < 5",
    ]),
    (2, [
        # Per-item columns. project_id is always set: 'global' means the item is
        # outside every ragnart project (design D2).
        "ALTER TABLE ingestion_queue ADD COLUMN project_id TEXT NOT NULL DEFAULT 'global'",
        "ALTER TABLE ingestion_queue ADD COLUMN source_type TEXT",
        "ALTER TABLE ingestion_queue ADD COLUMN file_type TEXT",
        # Where the item's bytes are read (design D7). NULL for OpenCode rows, which are read via the API.
        "ALTER TABLE ingestion_queue ADD COLUMN origin_path TEXT",
        "ALTER TABLE ingestion_queue ADD COLUMN size_bytes INTEGER",
        "ALTER TABLE ingestion_queue ADD COLUMN content_hash TEXT",
        "ALTER TABLE ingestion_queue ADD COLUMN hashed_at TEXT",
        "ALTER TABLE ingestion_queue ADD COLUMN first_seen_at TEXT",
        "ALTER TABLE ingestion_queue ADD COLUMN pipeline_version TEXT",
        "ALTER TABLE ingestion_queue ADD COLUMN chunk_count INTEGER",
        "ALTER TABLE ingestion_queue ADD COLUMN missing_since TEXT",
        # Session launch directory, recorded verbatim (design D4). NULL for files.
        "ALTER TABLE ingestion_queue ADD COLUMN launch_dir TEXT",
        # Rows that already completed take their first-seen time from completion time.
        "UPDATE ingestion_queue SET first_seen_at = completed_at "
        "WHERE first_seen_at IS NULL AND completed_at IS NOT NULL",
        # Project tables. Empty until ragnart projects exist.
        """
        CREATE TABLE IF NOT EXISTS projects (
            id              TEXT PRIMARY KEY,
            path            TEXT,
            name            TEXT,
            parent          TEXT,
            owner           TEXT,
            inherit_access  INTEGER NOT NULL DEFAULT 1,
            mode            TEXT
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
        """
        CREATE TABLE IF NOT EXISTS project_links (
            project_id         TEXT NOT NULL,
            linked_project_id  TEXT NOT NULL,
            PRIMARY KEY (project_id, linked_project_id)
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS source_links (
            project_id   TEXT NOT NULL,
            source_path  TEXT NOT NULL,
            PRIMARY KEY (project_id, source_path)
        )
        """,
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
        # The reserved 'global' project (design D2): no path, no parent, never a parent.
        "INSERT OR IGNORE INTO projects (id, path, name, parent, owner, inherit_access, mode) "
        "VALUES ('global', NULL, 'Global', NULL, NULL, 0, NULL)",
    ]),
    (3, [
        # v0.3: the source each row came from, e.g. 'nas'. Additive only; rows that
        # predate this column stay NULL until the source backfill sets them (design §4.7).
        "ALTER TABLE ingestion_queue ADD COLUMN source_id TEXT",
    ]),
    # Version 4 = the ragnart project tables (projects, project_tags, project_links,
    # source_links, grants) were moved to the store and dropped from rag_state.db.
    # The drop is NOT done here: a migration runs automatically on open, and the drop must
    # follow a verified copy. It is done by utils/rag_store_migrate.py --apply
    # --drop-legacy-tables, which also sets user_version 4. This entry carries no statements;
    # it is the reserved slot for that drop.
    (4, []),
    # Version 5 (session B2): the registry request a row is waiting on. A row in 'processing' has
    # been submitted to the ingestion API, and request_id names that request. The status poll
    # (ragnart/sync_poll.py) asks the registry about it. NULL for every row that has no request.
    (5, [
        "ALTER TABLE ingestion_queue ADD COLUMN request_id TEXT",
    ]),
    # Version 6 (session S1): the meta table, which holds the registry's name (ragnart/identity.py).
    # The name is written by the first writable open and checked on every start after that.
    (6, [
        META_TABLE_SQL,
    ]),
    # Version 7 (v0.4b, pass 2 of the rename): the meta key 'registrar_name' becomes 'registry_name', so the
    # identity guard (ragnart/identity.py) reads the name it wrote. A single statement, so it is atomic with the
    # user_version write that follows it. On a queue with no name stored yet, the UPDATE changes nothing.
    (7, [
        "UPDATE meta SET key = 'registry_name' WHERE key = 'registrar_name'",
    ]),
    # Version 8 (N6, design §4.2, D11): one turn, one place. Every message id (the uuid of a transcript line)
    # that a Claude Code session carries, the session that names the copy (origin_session), each session's first
    # turn time, and every session uuid the session's turns name. The owner of a shared message id is decided by
    # ragnart/message_owner.py. Additive: three tables and an index.
    (8, [
        "CREATE TABLE IF NOT EXISTS claude_message_sessions ("
        "    source_id       TEXT NOT NULL,"
        "    message_id      TEXT NOT NULL,"
        "    session_key     TEXT NOT NULL,"
        "    origin_session  TEXT NOT NULL DEFAULT '',"
        "    PRIMARY KEY (source_id, message_id, session_key))",
        "CREATE TABLE IF NOT EXISTS claude_session_first_turn ("
        "    source_id     TEXT NOT NULL,"
        "    session_key   TEXT NOT NULL,"
        "    first_turn_at TEXT NOT NULL,"
        "    PRIMARY KEY (source_id, session_key))",
        "CREATE TABLE IF NOT EXISTS claude_session_names ("
        "    source_id    TEXT NOT NULL,"
        "    session_key  TEXT NOT NULL,"
        "    named_uuid   TEXT NOT NULL,"
        "    PRIMARY KEY (source_id, session_key, named_uuid))",
        "CREATE INDEX IF NOT EXISTS claude_message_sessions_by_message "
        "ON claude_message_sessions (source_id, message_id)",
    ]),
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class StateOutdatedError(RuntimeError):
    """
    A queue database whose schema version is newer than the migrations in _MIGRATIONS, opened writable.

    A writable open of an older queue migrates it. A newer one was written by newer code; migrating
    it with this code would not undo that, so the open is refused and the file is left as it was.
    """


def latest_state_version() -> int:
    """Return the newest schema version in _MIGRATIONS, the version this code expects."""
    return _MIGRATIONS[-1][0]


class StateDB:
    """Ingestion queue CRUD for the RAG pipeline."""

    def __init__(self, db_path: str, read_only: bool = False) -> None:
        """
        Open the queue database.

        With ``read_only=True`` the file is opened through a ``mode=ro`` URI and
        nothing is written: no directory is created, WAL mode is not set, and the
        schema and migrations do not run. The read-only CLI uses this. A write on
        a read-only StateDB raises sqlite3.OperationalError. A missing file raises
        sqlite3.OperationalError too; it is never created.
        """
        self._db_path = db_path
        if read_only:
            # as_uri() percent-encodes characters that are special in a URI.
            uri = Path(db_path).absolute().as_uri() + "?mode=ro"
            self._conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            return
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        # A queue newer than this code is refused before WAL, the schema and the migrations run,
        # so a refused open leaves the file as it was.
        found = self._conn.execute("PRAGMA user_version").fetchone()[0]
        latest = latest_state_version()
        if found > latest:
            self._conn.close()
            raise StateOutdatedError(
                f"ingestion queue {db_path} is at schema version {found}, newer than the {latest} this code "
                "knows: run the newer RAGNART code that wrote it, or restore an older queue"
            )
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(_SCHEMA)
        self._apply_migrations()

    def _apply_migrations(self) -> None:
        """
        Bring the database up to the newest version in _MIGRATIONS.

        Reads PRAGMA user_version, runs every migration above it in order, and
        records each applied version. A database already at the newest version
        runs nothing.
        """
        current = self._conn.execute("PRAGMA user_version").fetchone()[0]
        for version, statements in _MIGRATIONS:
            if version <= current:
                continue
            for statement in statements:
                try:
                    self._conn.execute(statement)
                except sqlite3.OperationalError:
                    pass  # ALTER TABLE fails if column already exists — safe to ignore
            # user_version is set last, so a crash before this line re-runs the whole version.
            self._conn.execute(f"PRAGMA user_version = {int(version)}")
            self._conn.commit()
            logger.info("Applied ingestion-queue schema migration %d", version)

    # ------------------------------------------------------------------
    # Registry identity (ragnart/identity.py)

    def check_or_set_identity(self, registry_name: str) -> None:
        """
        Writer check: store the registry name on first use, refuse a queue that belongs to another name.

        Called by every writable entry point after its configuration is loaded. Raises
        RegistryIdentityError on a mismatch.
        """
        identity.check_or_set_identity(self._conn, registry_name)

    def check_identity_read_only(self, registry_name: str) -> None:
        """
        Reader check: refuse a queue whose stored registry name differs, or that has no name yet.

        Never writes. Raises RegistryIdentityError on a mismatch or when no name is stored.
        """
        identity.check_identity_read_only(self._conn, registry_name)

    # ------------------------------------------------------------------
    # Discovery

    def discover_or_update(
        self,
        file_path: str,
        owner: str,
        last_modified: float,
        origin_path: str | None = None,
        source_type: str | None = None,
        file_type: str | None = None,
        size_bytes: int | None = None,
        content_hash: str | None = None,
        hashed_at: str | None = None,
        source_id: str | None = None,
    ) -> None:
        """
        Register a newly discovered file or re-queue it for ingestion.

        The identity fields (origin_path, source_type, file_type, source_id), the optional
        size_bytes/content_hash/hashed_at, and first_seen_at are written only on
        insert: they are set once, at discovery. The update branches below leave
        them alone. The hash is computed by the scanner for new rows only, so a
        later call with different hash values never changes the stored ones.

        - New file:    inserted as 'pending' with the identity fields, hash fields and first_seen_at = now.
        - Winner moved: a given origin_path that differs from the stored one (a different
                       copy of the same claude-session key now wins the scan) → origin_path
                       is updated and the row reset to 'pending', with last_modified set to
                       the given mtime. A stored NULL origin_path is not a change, and a
                       None origin_path is never a change.
        - Modified:    disk mtime > stored mtime → reset to 'pending' (any status,
                       including 'ignored' — the file was replaced on disk).
        - Failed:      status = 'failed' (mtime unchanged) → reset to 'pending'
                       with retry_count = 0, so it gets a fresh set of retries. Under D88 a registry deletes an
                       item's old points only on a final outcome, so a failed item may still have its previous
                       points, which stay searchable until the item reaches a final outcome. Resetting the row to
                       pending needs no Qdrant cleanup on the sender side.
        - Ignored:     status = 'ignored' (mtime unchanged) → no-op. The file is
                       permanently skipped until it changes on disk.
        - Everything else (pending / processing / completed, mtime unchanged): no-op.
        """
        cur = self._conn.execute(
            "SELECT last_modified, status, origin_path FROM ingestion_queue WHERE file_path = ?",
            (file_path,),
        )
        row = cur.fetchone()
        # The winning copy of a key changed when a non-NULL origin differs from the stored
        # non-NULL origin. A NULL on either side is not a change (a pre-backfill NAS row
        # has NULL origin_path, and must not be re-queued just for having it filled in).
        origin_changed = (
            row is not None
            and origin_path is not None
            and row["origin_path"] is not None
            and row["origin_path"] != origin_path
        )
        if row is None:
            self._conn.execute(
                "INSERT INTO ingestion_queue "
                "(file_path, owner, last_modified, status, origin_path, source_type, file_type, "
                " size_bytes, content_hash, hashed_at, first_seen_at, source_id) "
                "VALUES (?, ?, ?, 'pending', ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    file_path, owner, last_modified, origin_path, source_type, file_type,
                    size_bytes, content_hash, hashed_at, _now(), source_id,
                ),
            )
        elif origin_changed:
            # A different copy of the same key now wins. Its own mtime is stored, and the row
            # is re-queued so the winning file is ingested.
            self._conn.execute(
                "UPDATE ingestion_queue "
                "SET status = 'pending', origin_path = ?, last_modified = ?, "
                "    error_msg = NULL, retry_count = 0, skip_reason = NULL, "
                "    started_at = NULL, completed_at = NULL, progress_detail = NULL "
                "WHERE file_path = ?",
                (origin_path, last_modified, file_path),
            )
        elif last_modified > row["last_modified"]:
            # File changed on disk — re-queue regardless of current status (including ignored).
            self._conn.execute(
                "UPDATE ingestion_queue "
                "SET status = 'pending', last_modified = ?, "
                "    error_msg = NULL, retry_count = 0, skip_reason = NULL, "
                "    started_at = NULL, completed_at = NULL, progress_detail = NULL "
                "WHERE file_path = ?",
                (last_modified, file_path),
            )
        elif row["status"] == "failed":
            # Permanently failed but file unchanged — give it a fresh set of retries.
            self._conn.execute(
                "UPDATE ingestion_queue "
                "SET status = 'pending', last_modified = ?, "
                "    error_msg = NULL, retry_count = 0, "
                "    started_at = NULL, completed_at = NULL, progress_detail = NULL "
                "WHERE file_path = ?",
                (last_modified, file_path),
            )
        # ignored (mtime unchanged), pending, processing, completed → no-op
        self._conn.commit()

    def find_deleted(
        self,
        existing_paths: set[str],
        owners: list[str] | None = None,
    ) -> tuple[list[str], list[str]]:
        """
        Identify files no longer present in the scan without modifying SQLite.

        Args:
            existing_paths: every path the scan saw.
            owners: if given, only rows owned by one of these owners are considered.
                    A sync run for one user must not treat another user's rows as
                    deleted. None considers every row.

        Returns:
            (completed_gone, all_gone):
              - completed_gone: status='completed' paths that are gone; these have
                Qdrant points and must be cleaned up before purge_deleted() is called.
              - all_gone: ALL gone paths (any status) that should be removed from SQLite.

        Call purge_deleted(all_gone) after Qdrant cleanup so that a crash/kill between
        the two calls leaves SQLite intact — the next sync retries automatically.
        """
        if owners is None:
            cur = self._conn.execute(
                "SELECT file_path, status FROM ingestion_queue"
            )
        elif not owners:
            # No owners means no rows are in scope, so nothing can be gone.
            return [], []
        else:
            # One placeholder per owner keeps the values parameterised.
            placeholders = ",".join("?" * len(owners))
            cur = self._conn.execute(
                f"SELECT file_path, status FROM ingestion_queue WHERE owner IN ({placeholders})",
                tuple(owners),
            )
        all_rows = [(row["file_path"], row["status"]) for row in cur.fetchall()]
        gone = [(p, s) for p, s in all_rows if p not in existing_paths]
        if not gone:
            return [], []
        all_gone = [p for p, _ in gone]
        completed_gone = [p for p, s in gone if s == "completed"]
        return completed_gone, all_gone

    def paths_with_prefix(self, prefix: str) -> set[str]:
        """
        Return every queued file_path that starts with prefix (any status).

        Used by rag_sync_nfs.py to keep a source's rows out of find_deleted()
        when that source could not be scanned (e.g. opencode:// when the
        OpenCode API is unreachable), so its Qdrant points are preserved.
        """
        cur = self._conn.execute(
            "SELECT file_path FROM ingestion_queue WHERE substr(file_path, 1, ?) = ?",
            (len(prefix), prefix),
        )
        return {row["file_path"] for row in cur.fetchall()}

    def count_with_prefix(self, prefix: str) -> int:
        """
        Return how many queued rows have a file_path starting with prefix (any status).

        Read-only. The scanner uses it with "<root>/" to tell whether the queue still
        holds rows under an NFS root that now yields no files.
        """
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM ingestion_queue WHERE substr(file_path, 1, ?) = ?",
            (len(prefix), prefix),
        ).fetchone()
        return int(row["n"])

    def count_global_completed_with_prefix(self, prefix: str) -> int:
        """
        Return how many completed 'global' rows have a file_path starting with prefix.

        Read-only. The scanner (ragnart/scanner.py scan_nfs_roots) uses it with "<folder>/" to decide
        whether an unknown project marker may be published: a folder holding indexed global items is
        refused, not published (docs/RAGNART-design.md §4.5, D41). Only completed rows count, because
        only those have Qdrant points. Rows of other projects, and rows not yet completed, do not count.
        """
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM ingestion_queue "
            "WHERE status = 'completed' AND project_id = ? AND substr(file_path, 1, ?) = ?",
            (GLOBAL_PROJECT_ID, len(prefix), prefix),
        ).fetchone()
        return int(row["n"])

    def count_origin_with_prefix(self, prefix: str) -> int:
        """
        Return how many queued rows have an origin_path starting with prefix (any status).

        Read-only. The scanner uses it with "<root>/" for claude_chats roots: a claude-session
        key is not a path, so its real location is only in origin_path.
        """
        row = self._conn.execute(
            "SELECT COUNT(*) AS n FROM ingestion_queue WHERE substr(origin_path, 1, ?) = ?",
            (len(prefix), prefix),
        ).fetchone()
        return int(row["n"])

    def purge_deleted(self, paths: list[str]) -> None:
        """
        Remove the given paths from SQLite. Call only after Qdrant cleanup is complete.

        Separating this from find_deleted() ensures that a kill/crash during Qdrant
        deletion leaves the SQLite rows intact; the next scan retries automatically.
        """
        if not paths:
            return
        self._conn.executemany(
            "DELETE FROM ingestion_queue WHERE file_path = ?",
            [(p,) for p in paths],
        )
        self._conn.commit()
        logger.info("Removed %d deleted file(s) from queue", len(paths))

    def handle_deleted(self, existing_paths: set[str]) -> list[str]:
        """
        Remove rows for files that are no longer present in the scan.

        Deletes ALL rows (any status) whose file_path is absent from
        existing_paths. Returns only the paths that were 'completed' so
        the caller can delete the corresponding Qdrant points.

        Deprecated: prefer find_deleted() + purge_deleted() so Qdrant cleanup
        happens between the two calls (crash-safe ordering).
        """
        completed_gone, all_gone = self.find_deleted(existing_paths)
        self.purge_deleted(all_gone)
        return completed_gone

    # ------------------------------------------------------------------
    # Sync support: existence checks, projects, attachment, moves, tombstones.
    #
    # These methods are called by the sync planner (ragnart/sync_plan_core.py). They
    # only read or write SQLite. Qdrant work stays in the caller.

    def row_exists(self, file_path: str) -> bool:
        """Return True if a queue row exists for file_path (any status). Cheap primary-key lookup."""
        row = self._conn.execute(
            "SELECT 1 FROM ingestion_queue WHERE file_path = ? LIMIT 1",
            (file_path,),
        ).fetchone()
        return row is not None

    def item_counts_by_project(self) -> dict[str, int]:
        """
        Return the number of completed queue items per project_id.

        Only status='completed' rows are counted, because only those have Qdrant
        points. A project with no completed items is absent from the dict; callers
        should treat a missing key as 0.
        """
        cur = self._conn.execute(
            "SELECT project_id, COUNT(*) AS item_count FROM ingestion_queue "
            "WHERE status = 'completed' GROUP BY project_id"
        )
        return {row["project_id"]: row["item_count"] for row in cur.fetchall()}

    def set_project_id(self, file_path: str, project_id: str) -> None:
        """Set the project_id of one queue row. Called after the matching Qdrant payload is updated."""
        self._conn.execute(
            "UPDATE ingestion_queue SET project_id = ? WHERE file_path = ?",
            (project_id, file_path),
        )
        self._conn.commit()

    def rows_for_attachment(self) -> list[dict]:
        """
        Return the fields the planner needs to re-evaluate project attachment.

        Only status='completed' rows are returned: a pending row has no Qdrant
        points yet, so there is nothing to re-attach. Each dict has file_path,
        project_id, source_type and launch_dir (NULL for files).
        """
        cur = self._conn.execute(
            "SELECT file_path, project_id, source_type, launch_dir "
            "FROM ingestion_queue WHERE status = 'completed' ORDER BY file_path"
        )
        return [dict(row) for row in cur.fetchall()]

    def mark_missing(self, file_path: str, when: str) -> None:
        """
        Tombstone a vanished row by setting missing_since to `when`.

        Only rows with no missing_since yet are updated. A row that is still
        missing on a later sync keeps its first timestamp, so the 24h grace is
        measured from the first time the file was seen missing.
        """
        self._conn.execute(
            "UPDATE ingestion_queue SET missing_since = ? "
            "WHERE file_path = ? AND missing_since IS NULL",
            (when, file_path),
        )
        self._conn.commit()

    def clear_missing(self, file_path: str) -> None:
        """Clear the tombstone of a row that has reappeared on disk."""
        self._conn.execute(
            "UPDATE ingestion_queue SET missing_since = NULL "
            "WHERE file_path = ? AND missing_since IS NOT NULL",
            (file_path,),
        )
        self._conn.commit()

    def rows_missing_since_before(self, cutoff_iso: str) -> list[str]:
        """
        Return the paths of tombstoned rows whose missing_since is strictly before cutoff_iso.

        Both sides are ISO-8601 strings written with the same format, so the string
        comparison orders them in time.
        Invariant: all timestamps are datetime.now(timezone.utc).isoformat(), so string order is time order.
        """
        cur = self._conn.execute(
            "SELECT file_path FROM ingestion_queue "
            "WHERE missing_since IS NOT NULL AND missing_since < ? ORDER BY file_path",
            (cutoff_iso,),
        )
        return [row["file_path"] for row in cur.fetchall()]

    def rename_key(
        self,
        old_path: str,
        new_path: str,
        last_modified: float,
        origin_path: str | None,
    ) -> None:
        """
        Rewrite a queue row's key after a move, keeping its status and chunk_count.

        The caller must already have removed any row at new_path (the scan's pending
        row). Otherwise the primary-key UPDATE fails. Nothing is re-embedded: the
        content is unchanged, only the path moved.
        """
        self._conn.execute(
            "UPDATE ingestion_queue SET file_path = ?, origin_path = ?, last_modified = ? "
            "WHERE file_path = ?",
            (new_path, origin_path, last_modified, old_path),
        )
        self._conn.commit()

    def completed_rows_with_content_hash(self) -> dict[str, str]:
        """
        Return {file_path: content_hash} for completed rows that have a usable hash.

        NULL and empty hashes are excluded: they cannot identify content, so they
        must never match a moved file. This is a full read of the queue and is only
        run once per sync.
        """
        cur = self._conn.execute(
            "SELECT file_path, content_hash FROM ingestion_queue "
            "WHERE status = 'completed' AND content_hash IS NOT NULL AND content_hash != ''"
        )
        return {row["file_path"]: row["content_hash"] for row in cur.fetchall()}

    def delete_pending_row(self, file_path: str) -> float | None:
        """
        Delete the pending row at file_path and return its last_modified.

        Used by a move: the scan queued the new path as a pending row, and the moved
        item's completed row takes its place. Returns None, and deletes nothing, when
        there is no pending row at file_path.
        """
        row = self._conn.execute(
            "SELECT last_modified FROM ingestion_queue WHERE file_path = ? AND status = 'pending'",
            (file_path,),
        ).fetchone()
        if row is None:
            return None
        self._conn.execute(
            "DELETE FROM ingestion_queue WHERE file_path = ? AND status = 'pending'",
            (file_path,),
        )
        self._conn.commit()
        return float(row["last_modified"])

    def tombstoned_rows(self) -> dict[str, dict]:
        """
        Return every tombstoned row (missing_since set) as {file_path: details}.

        Each details dict has owner, missing_since and chunk_count. The sync planner reads
        it for the purge log line and to tell already-tombstoned rows from newly vanished ones.
        """
        cur = self._conn.execute(
            "SELECT file_path, owner, missing_since, chunk_count FROM ingestion_queue "
            "WHERE missing_since IS NOT NULL"
        )
        return {
            row["file_path"]: {
                "owner": row["owner"],
                "missing_since": row["missing_since"],
                "chunk_count": row["chunk_count"],
            }
            for row in cur.fetchall()
        }

    # ------------------------------------------------------------------
    # Worker state transitions

    def fetch_pending(self, limit: int = 10, owner: str | None = None) -> list[str]:
        """Return up to `limit` pending file paths, oldest first. Optionally filter by owner."""
        if owner:
            cur = self._conn.execute(
                "SELECT file_path FROM ingestion_queue "
                "WHERE status = 'pending' AND owner = ? ORDER BY rowid LIMIT ?",
                (owner, limit),
            )
        else:
            cur = self._conn.execute(
                "SELECT file_path FROM ingestion_queue "
                "WHERE status = 'pending' ORDER BY rowid LIMIT ?",
                (limit,),
            )
        return [row["file_path"] for row in cur.fetchall()]

    def mark_processing(self, file_path: str, request_id: str | None = None) -> None:
        """
        Transition pending → processing; record start timestamp.

        request_id (session B2) is the ingestion API request the row now waits on. It is
        stored as given, so the default None clears it: a processing row with no request
        id has no outstanding request. The sync poll (ragnart/sync_poll.py) reads it back.
        """
        self._conn.execute(
            "UPDATE ingestion_queue "
            "SET status = 'processing', started_at = ?, progress_detail = 'starting', request_id = ? "
            "WHERE file_path = ?",
            (_now(), request_id, file_path),
        )
        self._conn.commit()

    def processing_rows_with_request_id(self) -> list[dict]:
        """
        Return {file_path, request_id, source_id} for every processing row that names a request.

        These are the rows whose outcome the registry has not yet reported. A processing row with
        no request id is left out: it has nothing to ask the registry about.
        """
        cur = self._conn.execute(
            "SELECT file_path, request_id, source_id FROM ingestion_queue "
            "WHERE status = 'processing' AND request_id IS NOT NULL ORDER BY rowid"
        )
        return [dict(row) for row in cur.fetchall()]

    def count_rows_for_source(self, source_id: str) -> int:
        """
        Return how many ingestion_queue rows belong to source_id, compared case-insensitively, whatever their status.

        The unused-seed prune reads it: a source with any queue row still owns items, so it is kept.
        """
        row = self._conn.execute(
            "SELECT COUNT(*) FROM ingestion_queue WHERE source_id = ? COLLATE NOCASE", (source_id,)
        ).fetchone()
        return int(row[0])

    def pending_rows(self) -> list[dict]:
        """
        Return the pending rows the sync will submit, oldest first, with the fields a submission needs.

        Each dict has file_path, owner, origin_path, last_modified, file_type and source_id.
        origin_path is the file the bytes are read from (a claude-session key is not a path).
        """
        cur = self._conn.execute(
            "SELECT file_path, owner, origin_path, last_modified, file_type, source_id "
            "FROM ingestion_queue WHERE status = 'pending' ORDER BY rowid"
        )
        return [dict(row) for row in cur.fetchall()]

    def set_launch_dir(self, file_path: str, launch_dir: str | None) -> None:
        """
        Record the launch directory of a session row before its registry outcome is known.

        Attachment (rows_for_attachment) reads launch_dir from completed rows. A session is
        submitted while pending, so its launch_dir is stored at submission, not only at
        completion. A NULL launch_dir (a file, or a session with no cwd) is stored as NULL.
        """
        self._conn.execute(
            "UPDATE ingestion_queue SET launch_dir = ? WHERE file_path = ?",
            (launch_dir, file_path),
        )
        self._conn.commit()

    def set_fingerprint(self, file_path: str, size_bytes: int, content_hash: str, hashed_at: str) -> None:
        """
        Record the size, MD5 and hash time of the bytes a submission sent (session B2).

        ragnart/sync_submit.py calls this when the registry accepts an upload, with the values of the
        exact file it hashed for that upload. The scanner does not use these columns to decide
        whether a file changed: discover_or_update() compares mtime only. They feed move detection
        (ragnart/sync_plan_core.py) and must describe the content the registry holds for this row.
        """
        self._conn.execute(
            "UPDATE ingestion_queue SET size_bytes = ?, content_hash = ?, hashed_at = ? WHERE file_path = ?",
            (size_bytes, content_hash, hashed_at, file_path),
        )
        self._conn.commit()

    def set_progress(self, file_path: str, detail: str) -> None:
        """Update progress_detail while a file is being processed (mid-flight)."""
        self._conn.execute(
            "UPDATE ingestion_queue SET progress_detail = ? WHERE file_path = ?",
            (detail, file_path),
        )
        self._conn.commit()

    def mark_completed(
        self,
        file_path: str,
        chunk_count: int | None = None,
        source_type: str | None = None,
        file_type: str | None = None,
        pipeline_version: str | None = None,
        size_bytes: int | None = None,
        content_hash: str | None = None,
        hashed_at: str | None = None,
        completed_at: str | None = None,
        launch_dir: str | None = None,
        project_id: str | None = None,
    ) -> None:
        """
        Transition processing → completed; record completion timestamp.

        Every extra argument is optional. An argument that is None leaves its column
        unchanged, so mark_completed(file_path) alone only sets the status, as before.
        completed_at, when given, is stored as-is. Pass the same ISO string that went
        into the Qdrant payload's ingested_at, so the two agree exactly.
        """
        # Columns to write when the caller supplied a value. The names are fixed
        # literals here, never caller input, so building the SQL from them is safe.
        optional_columns = {
            "chunk_count": chunk_count,
            "source_type": source_type,
            "file_type": file_type,
            "pipeline_version": pipeline_version,
            "size_bytes": size_bytes,
            "content_hash": content_hash,
            "hashed_at": hashed_at,
            "launch_dir": launch_dir,
            "project_id": project_id,
        }
        set_clauses = [
            "status = 'completed'",
            "completed_at = ?",
            "progress_detail = NULL",
            "error_msg = NULL",
        ]
        params: list = [completed_at or _now()]
        for column, value in optional_columns.items():
            if value is not None:
                set_clauses.append(f"{column} = ?")
                params.append(value)
        params.append(file_path)
        self._conn.execute(
            f"UPDATE ingestion_queue SET {', '.join(set_clauses)} WHERE file_path = ?",
            params,
        )
        self._conn.commit()

    def insert_completed_rows(self, rows: list[dict]) -> None:
        """
        Insert every row as 'completed', in one transaction: all of them are written, or none is.

        Used by the NAS rebuild (ragnart/sync_reconcile.py rebuild_from_registry), which must not leave a
        half-written state behind: a database that holds some rows would refuse the retried rebuild.

        Each dict holds the columns of ingestion_queue to set (file_path and owner are required). A
        key whose value is None is left out, so the column keeps its default, as mark_completed() does.
        status, first_seen_at and completed_at are set here: every row is completed at insert time.

        Any error (for example a duplicate file_path) rolls the whole batch back, and the error is
        raised again to the caller. Nothing is committed in that case.
        """
        # One timestamp for the batch, so every restored row carries the same first-seen time.
        now = _now()
        # The transaction is opened by hand. Every other method here commits after each statement,
        # which would end a surrounding transaction, so this method is the one place that holds it.
        self._conn.execute("BEGIN")
        try:
            for row in rows:
                columns = {column: value for column, value in row.items() if value is not None}
                columns.update(status="completed", first_seen_at=now, completed_at=now)
                # The column names are fixed literals from the rebuild's code, never caller input, so
                # building the SQL from them is safe. The values are bound as parameters.
                names = ", ".join(columns)
                placeholders = ", ".join("?" for _ in columns)
                self._conn.execute(
                    f"INSERT INTO ingestion_queue ({names}) VALUES ({placeholders})",
                    list(columns.values()),
                )
        except BaseException:
            # Undo every row of the batch, then let the error reach the caller unchanged.
            self._conn.rollback()
            raise
        self._conn.commit()

    def mark_failed(self, file_path: str, error: str) -> None:
        """
        Record a failure and decide whether to auto-retry.

        - retry_count < max_retries  → status = 'pending'   (will be retried)
        - retry_count >= max_retries → status = 'ignored'   (skip_reason = last error)

        'ignored' files are never re-queued by discover_or_update() unless the file
        changes on disk. Use rag_status.py --ignored to review them.
        """
        cur = self._conn.execute(
            "SELECT retry_count, max_retries FROM ingestion_queue WHERE file_path = ?",
            (file_path,),
        )
        row = cur.fetchone()
        if row is None:
            logger.error("mark_failed called for unknown file: %s", file_path)
            return

        new_count = row["retry_count"] + 1
        if new_count < row["max_retries"]:
            self._conn.execute(
                "UPDATE ingestion_queue "
                "SET status = 'pending', retry_count = ?, error_msg = ?, progress_detail = NULL "
                "WHERE file_path = ?",
                (new_count, error[:2000], file_path),
            )
            logger.warning(
                "Retry %d/%d queued: %s — %s",
                new_count, row["max_retries"], file_path, error[:120],
            )
        else:
            self._conn.execute(
                "UPDATE ingestion_queue "
                "SET status = 'ignored', retry_count = ?, skip_reason = ?, "
                "    error_msg = NULL, progress_detail = NULL "
                "WHERE file_path = ?",
                (new_count, error[:2000], file_path),
            )
            logger.error(
                "Ignored after %d retries: %s — %s",
                new_count, file_path, error[:200],
            )
        self._conn.commit()

    def mark_ignored(self, file_path: str, reason: str) -> None:
        """
        Permanently skip a file — never re-queued by discover_or_update() unless
        the file is replaced on disk (mtime change).

        Use for files that fundamentally cannot be parsed regardless of retries:
        IRM/DRM-encrypted, corrupted, unsupported proprietary format.

        The file must have no Qdrant points at the time of this call (i.e. it
        should currently be 'failed' or 'pending', not 'completed'). mark_ignored()
        does not touch Qdrant — the caller is responsible for any cleanup.
        """
        self._conn.execute(
            "UPDATE ingestion_queue "
            "SET status = 'ignored', skip_reason = ?, "
            "    error_msg = NULL, progress_detail = NULL "
            "WHERE file_path = ?",
            (reason[:2000], file_path),
        )
        self._conn.commit()
        logger.info("Marked as ignored: %s — %s", file_path, reason)

    def reset_to_pending(self, file_path: str) -> None:
        """
        Requeue one row for a fresh ingestion attempt.

        Sets status to 'pending' with retry_count 0, and clears the error, skip reason
        and timing fields, as discover_or_update() does when a file changes on disk.
        Used by utils/rag_purge_rescan.py. The caller removes the row's Qdrant points
        first, so no stale points survive the requeue.
        """
        self._conn.execute(
            "UPDATE ingestion_queue "
            "SET status = 'pending', retry_count = 0, skip_reason = NULL, error_msg = NULL, "
            "    started_at = NULL, completed_at = NULL, progress_detail = NULL "
            "WHERE file_path = ?",
            (file_path,),
        )
        self._conn.commit()
        logger.info("Requeued for re-parse: %s", file_path)

    # ------------------------------------------------------------------
    # Reporting

    def get_counts(self) -> dict[str, int]:
        """Return row counts grouped by status."""
        cur = self._conn.execute(
            "SELECT status, COUNT(*) AS n FROM ingestion_queue GROUP BY status"
        )
        counts = {row["status"]: row["n"] for row in cur.fetchall()}
        return {
            "pending":    counts.get("pending", 0),
            "processing": counts.get("processing", 0),
            "completed":  counts.get("completed", 0),
            "failed":     counts.get("failed", 0),
            "ignored":    counts.get("ignored", 0),
            "total":      sum(counts.values()),
        }

    def get_failed(self, owner: str | None = None) -> list[dict]:
        """Return all permanently failed files with their error messages."""
        if owner:
            cur = self._conn.execute(
                "SELECT file_path, owner, retry_count, error_msg "
                "FROM ingestion_queue WHERE status = 'failed' AND owner = ? "
                "ORDER BY file_path",
                (owner,),
            )
        else:
            cur = self._conn.execute(
                "SELECT file_path, owner, retry_count, error_msg "
                "FROM ingestion_queue WHERE status = 'failed' ORDER BY file_path"
            )
        return [dict(row) for row in cur.fetchall()]

    def list_rows(self, status: str | None = None) -> list[dict]:
        """
        Return file_path and status for every queue row, sorted by file_path.

        With ``status`` set, only rows in that status are returned.
        """
        if status:
            cur = self._conn.execute(
                "SELECT file_path, status FROM ingestion_queue "
                "WHERE status = ? ORDER BY file_path",
                (status,),
            )
        else:
            cur = self._conn.execute(
                "SELECT file_path, status FROM ingestion_queue ORDER BY file_path"
            )
        return [dict(row) for row in cur.fetchall()]

    def rows_for_reconcile(self) -> list[dict]:
        """
        Return the fields the NAS reconcile compares with the registry listing, for every queue row.

        Each dict has file_path, status, owner, project_id, chunk_count and origin_path. Read by ragnart/sync_reconcile.py
        (session B2, step A.10); the reconcile filters the rows by source itself. chunk_count is needed to tell
        a zero-chunk completion (no points, never listed by the registry) from a row whose count is unrecorded (NULL).
        origin_path is the file the bytes or the transcript are read from (the migration tick checks it is still there).
        """
        cur = self._conn.execute(
            "SELECT file_path, status, owner, project_id, chunk_count, origin_path FROM ingestion_queue ORDER BY file_path"
        )
        return [dict(row) for row in cur.fetchall()]

    def get_ignored(self, owner: str | None = None) -> list[dict]:
        """Return all ignored files with their retry count and skip reason (last error)."""
        if owner:
            cur = self._conn.execute(
                "SELECT file_path, owner, retry_count, skip_reason "
                "FROM ingestion_queue WHERE status = 'ignored' AND owner = ? "
                "ORDER BY file_path",
                (owner,),
            )
        else:
            cur = self._conn.execute(
                "SELECT file_path, owner, retry_count, skip_reason "
                "FROM ingestion_queue WHERE status = 'ignored' ORDER BY file_path"
            )
        return [dict(row) for row in cur.fetchall()]

    # ------------------------------------------------------------------
    # Claude Code message ownership (design §4.2, D11)
    #
    # A message id shared by several sessions of one source belongs to the session with the smallest
    # (first_turn_at, session_key). The other sessions drop those turns (chat_render.render_claude_text).
    # The methods below keep the message-id table; they never render. A caller that takes or loses
    # ownership forces the affected sessions' rows pending (force_pending), so they are sent again.

    def _holder_facts(self, source_id: str, message_id: str) -> dict[str, HolderFacts]:
        """The facts of every session that holds a message id, for the owner rule (ragnart/message_owner.py). Read only."""
        rows = self._conn.execute(
            "SELECT m.session_key, m.origin_session, f.first_turn_at "
            "FROM claude_message_sessions m "
            "JOIN claude_session_first_turn f "
            "  ON f.source_id = m.source_id AND f.session_key = m.session_key "
            "WHERE m.source_id = ? AND m.message_id = ? ORDER BY m.session_key",
            (source_id, message_id),
        ).fetchall()
        if not rows:
            return {}
        keys = [row["session_key"] for row in rows]
        named: dict[str, set[str]] = {key: set() for key in keys}
        for row in self._conn.execute(
            "SELECT session_key, named_uuid FROM claude_session_names "
            f"WHERE source_id = ? AND session_key IN ({','.join('?' * len(keys))})",
            (source_id, *keys),
        ).fetchall():
            named[row["session_key"]].add(row["named_uuid"])
        return {
            row["session_key"]: HolderFacts(
                first_turn_at=row["first_turn_at"],
                copy_origin=row["origin_session"],
                named=frozenset(named[row["session_key"]]),
            )
            for row in rows
        }

    def _owner_of(self, source_id: str, message_id: str, exclude: str | None = None) -> str | None:
        """The session key that owns a message id, or None when no session holds it (ragnart/message_owner.py). Read only."""
        facts = self._holder_facts(source_id, message_id)
        if exclude is not None:
            facts.pop(exclude, None)
        return choose_owner(facts)

    def _owners(self, source_id: str, message_ids: Iterable[str]) -> dict[str, str | None]:
        """The owner of each message id, as _owner_of gives it. Read only."""
        return {message_id: self._owner_of(source_id, message_id) for message_id in message_ids}

    def record_session_turns(
        self,
        source_id: str,
        session_key: str,
        first_turn_at: str,
        origins: Mapping[str, str],
        named_sessions: Iterable[str],
    ) -> set[str]:
        """
        Record a session's turns, and return the other sessions whose owned turns change (design §4.2, D11).

        origins maps each message id of the session to the origin session its copy names ("" when none).
        named_sessions is every session uuid its turns name, its own included. first_turn_at is stored on the
        session's first call and kept after that. The returned keys gained or lost a message id through this
        recording; the caller forces them, so they are sent again.
        """
        first_turn_at = normalize_turn_timestamp(first_turn_at)
        with self._conn:
            before = self._owners(source_id, origins)
            existing = self._conn.execute(
                "SELECT 1 FROM claude_session_first_turn WHERE source_id = ? AND session_key = ?",
                (source_id, session_key),
            ).fetchone()
            if existing is None:
                self._conn.execute(
                    "INSERT INTO claude_session_first_turn (source_id, session_key, first_turn_at) VALUES (?, ?, ?)",
                    (source_id, session_key, first_turn_at),
                )
            for named in named_sessions:
                if named:
                    self._conn.execute(
                        "INSERT OR IGNORE INTO claude_session_names (source_id, session_key, named_uuid) "
                        "VALUES (?, ?, ?)",
                        (source_id, session_key, named),
                    )
            for message_id, origin in origins.items():
                self._conn.execute(
                    "INSERT OR REPLACE INTO claude_message_sessions "
                    "(source_id, message_id, session_key, origin_session) VALUES (?, ?, ?, ?)",
                    (source_id, message_id, session_key, origin),
                )
            after = self._owners(source_id, origins)
        return changed_owners(before, after, session_key)

    def has_first_turn(self, source_id: str, session_key: str) -> bool:
        """True when the session has been recorded in the message table (read only)."""
        return self._conn.execute(
            "SELECT 1 FROM claude_session_first_turn WHERE source_id = ? AND session_key = ?",
            (source_id, session_key),
        ).fetchone() is not None

    def owned_message_ids(self, source_id: str, session_key: str, message_ids: tuple[str, ...]) -> set[str]:
        """
        The subset of message_ids this session owns. An id no session has recorded is owned by the caller.

        Read only. Sessions record their turns first (record_session_turns), so the answer covers every
        session the table knows.
        """
        owned: set[str] = set()
        for message_id in message_ids:
            owner = self._owner_of(source_id, message_id)
            if owner is None or owner == session_key:
                owned.add(message_id)
        return owned

    def forget_session(self, source_id: str, session_key: str) -> set[str]:
        """
        Drop a removed session from the message table. Returns the other sessions whose owned turns change (design §4.2, D11).

        A message id the session owned can pass to another holder, and the session's names go with it. The caller
        forces the returned sessions, so they are sent again with the turns they gain or lose.
        """
        with self._conn:
            message_ids = [
                row["message_id"] for row in self._conn.execute(
                    "SELECT message_id FROM claude_message_sessions WHERE source_id = ? AND session_key = ?",
                    (source_id, session_key),
                ).fetchall()
            ]
            before = self._owners(source_id, message_ids)
            for table in ("claude_message_sessions", "claude_session_names", "claude_session_first_turn"):
                self._conn.execute(
                    f"DELETE FROM {table} WHERE source_id = ? AND session_key = ?",
                    (source_id, session_key),
                )
            after = self._owners(source_id, message_ids)
        return changed_owners(before, after, session_key)

    def claude_session_rows(self) -> list[dict]:
        """The queue rows of claude sessions that have an origin_path, as file_path and origin_path (read only)."""
        cur = self._conn.execute(
            "SELECT file_path, origin_path FROM ingestion_queue "
            "WHERE file_path LIKE 'claude-session://%' AND origin_path IS NOT NULL ORDER BY rowid"
        )
        return [dict(row) for row in cur.fetchall()]

    def force_pending(self, file_path: str) -> None:
        """
        Set a row to pending with no retries used, whatever its mtime or status, so it is submitted again.

        Used when a session's rendered text changes because its ownership changed (design §4.2, D11).
        A row that does not exist is left alone.
        """
        with self._conn:
            self._conn.execute(
                "UPDATE ingestion_queue SET status = 'pending', retry_count = 0 WHERE file_path = ?",
                (file_path,),
            )

    def close(self) -> None:
        self._conn.close()
