"""
The endpoint host's own state database (v0.3 session B1).

Each ingestion host (the operator's Mac, in B1) keeps its own state database. It holds one row per
item that the host has submitted to the registry, per endpoint source: what was sent, the request id the registry
returned, and the outcome the host last saw. It is NOT the registry's store, its queue or its StateDB:
the registry never reads this file, and this module shares no code with ragnart/state.py.

The file is a plain SQLite database, opened with the stdlib sqlite3 module only. This module loads no
docling, qdrant_client or embedder (tests/test_ingestion_side_imports.py enforces that).

Opened read-only (a dry run), the file is never created or written. A missing file reads as an empty
state. Every write method refuses to run on a read-only instance, so a dry run cannot change the state
even by mistake.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from ragnart.message_owner import HolderFacts, changed_owners, choose_owner
from ragnart.turn_time import normalize_turn_timestamp

# The statuses an item row may hold. The CHECK constraint in the schema enforces the same list.
STATUSES = ("pending", "completed", "ignored", "failed")

# Schema migrations, applied in order. A database at version N has every migration with number <= N.
# Version 1 is the items table. Version 2 is the Claude Code message-id tables (design §4.2, D11), which an
# existing version 1 database gains in place. Each migration is a list of single statements.
_ITEMS_TABLE = """
CREATE TABLE IF NOT EXISTS items (
    source_id     TEXT NOT NULL,
    key           TEXT NOT NULL,
    size          INTEGER,
    mtime         REAL,
    content_hash  TEXT,
    status        TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'ignored', 'failed')),
    request_id    TEXT,
    reason        TEXT,
    chunk_count   INTEGER,
    missing_since TEXT,
    updated_at    TEXT NOT NULL,
    PRIMARY KEY (source_id, key)
)
"""

_MIGRATIONS: list[tuple[int, list[str]]] = [
    (1, [_ITEMS_TABLE]),
    (2, [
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

# The schema version this code reads and writes: the newest migration. Stored in PRAGMA user_version.
SCHEMA_VERSION = _MIGRATIONS[-1][0]

# The version that introduced the message-id tables. Below it, a read-only instance has no such tables.
_MESSAGE_TABLES_VERSION = 2


def _apply_migrations(conn: sqlite3.Connection, current: int) -> None:
    """Run every migration above `current` in order, each with its user_version write, in one transaction each."""
    for number, statements in _MIGRATIONS:
        if number <= current:
            continue
        with conn:
            for statement in statements:
                conn.execute(statement)
        conn.execute(f"PRAGMA user_version = {int(number)}")


def _now() -> str:
    """The current time as an ISO-8601 UTC string, to the second. Used for updated_at."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class EndpointState:
    """
    The endpoint's item rows, one connection per process.

    Args:
        path:      The database file. Its directory is created for a writable instance.
        read_only: Open for reading only. A missing file then reads as an empty state, and nothing is
                   created. Every write method raises RuntimeError on a read-only instance.
    """

    def __init__(self, path: str, read_only: bool = False) -> None:
        self.path = path
        self.read_only = read_only
        # False only for a read-only instance on a version 1 file, which has no message-id tables.
        self._has_message_tables = True
        if read_only and os.path.exists(path):
            # 'mode=ro' makes SQLite refuse any write at the driver level, as a second guard.
            uri = Path(path).resolve().as_uri() + "?mode=ro"
            self._conn = sqlite3.connect(uri, uri=True)
            self._conn.row_factory = sqlite3.Row
            self._check_version()
            self._has_message_tables = self._version() >= _MESSAGE_TABLES_VERSION
        elif read_only:
            # Nothing exists yet, so there is nothing to read. An in-memory database with the
            # schema answers every read with "no rows", and the file is never created.
            self._conn = sqlite3.connect(":memory:")
            self._conn.row_factory = sqlite3.Row
            _apply_migrations(self._conn, 0)
        else:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            self._conn = sqlite3.connect(path)
            self._conn.row_factory = sqlite3.Row
            # WAL lets a reader (a status check in another shell) run beside the writer.
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._initialise_schema()

    def close(self) -> None:
        """Close the connection."""
        self._conn.close()

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def _version(self) -> int:
        """The schema version stored in the file (PRAGMA user_version)."""
        return self._conn.execute("PRAGMA user_version").fetchone()[0]

    def _initialise_schema(self) -> None:
        """
        Create a new file, upgrade an older one in place, or refuse a newer one.

        A version newer than SCHEMA_VERSION is refused before anything is written, so the file is left as it was.
        """
        version = self._version()
        if version > SCHEMA_VERSION:
            self._check_version()
        _apply_migrations(self._conn, version)

    def _check_version(self) -> None:
        """Refuse a database whose version this code does not read: below 1, or above SCHEMA_VERSION."""
        version = self._version()
        if not 1 <= version <= SCHEMA_VERSION:
            raise RuntimeError(
                f"endpoint state {self.path} has schema version {version}; this code reads 1 to {SCHEMA_VERSION}"
            )

    def _refuse_if_read_only(self) -> None:
        """Raise before any write on a read-only instance."""
        if self.read_only:
            raise RuntimeError(f"endpoint state {self.path} is open read-only; nothing may be written")

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    def rows(self, source_id: str) -> dict[str, dict]:
        """Return every item row of one source, keyed by item key, as plain dicts."""
        cursor = self._conn.execute("SELECT * FROM items WHERE source_id = ?", (source_id,))
        return {row["key"]: dict(row) for row in cursor.fetchall()}

    def count_rows(self) -> int:
        """The number of item rows across every source. A rebuild from the registry is allowed only when this is 0."""
        return self._conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------

    def put(
        self,
        source_id: str,
        key: str,
        *,
        size: int,
        mtime: float,
        content_hash: str,
        status: str,
        request_id: str | None = None,
        reason: str | None = None,
        chunk_count: int | None = None,
        missing_since: str | None = None,
    ) -> None:
        """
        Insert or fully replace the row of one item.

        Used when the host has just submitted an item (status 'pending' with the request id), or
        when the registry refused it at the door (status 'ignored' with the reason).
        """
        self._refuse_if_read_only()
        if status not in STATUSES:
            raise ValueError(f"unknown status {status!r}")
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO items (source_id, key, size, mtime, content_hash, status, "
                "request_id, reason, chunk_count, missing_since, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (source_id, key, size, mtime, content_hash, status,
                 request_id, reason, chunk_count, missing_since, _now()),
            )

    def observe(self, source_id: str, key: str, size: int, mtime: float) -> None:
        """
        Store the size and mtime of an item that was seen on disk again.

        A reappearance also clears missing_since, so an item that came back within the grace period
        is not deleted.
        """
        self._refuse_if_read_only()
        with self._conn:
            self._conn.execute(
                "UPDATE items SET size = ?, mtime = ?, missing_since = NULL, updated_at = ? "
                "WHERE source_id = ? AND key = ?",
                (size, mtime, _now(), source_id, key),
            )

    def set_missing(self, source_id: str, key: str, since: str) -> None:
        """Record that an item was not found on disk, first seen missing at `since` (ISO-8601 UTC)."""
        self._refuse_if_read_only()
        with self._conn:
            self._conn.execute(
                "UPDATE items SET missing_since = ?, updated_at = ? WHERE source_id = ? AND key = ?",
                (since, _now(), source_id, key),
            )

    def set_outcome(
        self, source_id: str, key: str, status: str, reason: str | None, chunk_count: int | None
    ) -> None:
        """Record the outcome of an item's request, as the registry's status poll reported it."""
        self._refuse_if_read_only()
        if status not in STATUSES:
            raise ValueError(f"unknown status {status!r}")
        with self._conn:
            self._conn.execute(
                "UPDATE items SET status = ?, reason = ?, chunk_count = ?, updated_at = ? "
                "WHERE source_id = ? AND key = ?",
                (status, reason, chunk_count, _now(), source_id, key),
            )

    def delete(self, source_id: str, key: str) -> None:
        """Remove the row of one item. Removing a row that does not exist is a no-op."""
        self._refuse_if_read_only()
        with self._conn:
            self._conn.execute("DELETE FROM items WHERE source_id = ? AND key = ?", (source_id, key))

    def clear_content_hash(self, source_id: str, key: str) -> None:
        """
        Forget the content hash of one item, so the next scan finds it changed and submits it again.

        This is the force primitive for a session whose rendered text changed because its ownership changed
        (design §4.2, D11). The row keeps its status and chunk count. A row that does not exist is left alone.
        """
        self._refuse_if_read_only()
        with self._conn:
            self._conn.execute(
                "UPDATE items SET content_hash = NULL, updated_at = ? WHERE source_id = ? AND key = ?",
                (_now(), source_id, key),
            )

    # ------------------------------------------------------------------
    # Claude Code message ownership (design §4.2, D11). Same rule as ragnart/state.py, on this database.
    # ------------------------------------------------------------------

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
        self._refuse_if_read_only()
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
        if not self._has_message_tables:
            return set(message_ids)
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
        self._refuse_if_read_only()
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
