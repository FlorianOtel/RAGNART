"""
The registrar's identity, stored once in a `meta` table and checked on every start (v0.4b, session S1).

A registrar is one independent RAGNART deployment (design D48). Its name comes from
`registrar.name` in its configuration. The name is written into both SQLite files the
registrar owns (the ingestion queue and the store) the first time a writer opens them.
After that, every start, writer or reader, compares the configured name with the stored one,
and refuses to run on a mismatch. A database that was built by one registrar is then never read
or written by another one whose configuration was pointed at it by mistake.

The same `meta` table holds the identity in both files, so the two helpers below serve both
ragnart/state.py (StateDB) and ragnart/store.py (StoreDB).
"""

from __future__ import annotations

import sqlite3

# The table that holds the identity, created by migrations in ragnart/state.py and
# ragnart/store.py. A key/value table, so later identity facts can share it.
META_TABLE_SQL = "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"

# The key under which the registrar's name is stored in the meta table.
REGISTRAR_NAME_KEY = "registrar_name"


class RegistrarIdentityError(RuntimeError):
    """A database does not belong to the configured registrar, or its identity cannot be read."""


def _stored_name(conn: sqlite3.Connection) -> str | None:
    """
    Return the registrar name stored in the meta table, or None if no name is stored yet.

    A database that has no meta table at all raises sqlite3.OperationalError. The caller decides
    what that means, because a writer creates the table and a read-only reader cannot.
    """
    row = conn.execute(
        "SELECT value FROM meta WHERE key = ?", (REGISTRAR_NAME_KEY,)
    ).fetchone()
    return row[0] if row is not None else None


def _refuse_if_other(stored: str, registrar_name: str) -> None:
    """Raise RegistrarIdentityError when the stored name is not the configured one."""
    if stored != registrar_name:
        raise RegistrarIdentityError(
            f"this database belongs to registrar {stored!r}, but the configuration names "
            f"{registrar_name!r}: check registrar.name and the database path"
        )


def check_or_set_identity(conn: sqlite3.Connection, registrar_name: str) -> None:
    """
    Writer check: store the registrar name on first use, and refuse a database that belongs to another name.

    The first writable open of a database that has no name stored yet writes the configured name.
    Every later open must find the same name, or RegistrarIdentityError is raised.
    The caller has already run the migrations, so the meta table exists.
    """
    stored = _stored_name(conn)
    if stored is None:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?)", (REGISTRAR_NAME_KEY, registrar_name)
        )
        conn.commit()
        return
    _refuse_if_other(stored, registrar_name)


def check_identity_read_only(conn: sqlite3.Connection, registrar_name: str) -> None:
    """
    Reader check: compare the configured name with the stored one, and never write.

    Unlike the writer check, a database with no name stored yet is refused here: a reader cannot
    verify that it belongs to the configured registrar. The message says a writer must start
    first. A database with no meta table at all is refused in the same way.
    """
    try:
        stored = _stored_name(conn)
    except sqlite3.OperationalError as exc:
        raise RegistrarIdentityError(
            "the database has no registrar identity yet (no meta table): start a writer first"
        ) from exc
    if stored is None:
        raise RegistrarIdentityError(
            "the database has no registrar identity yet: start a writer first"
        )
    _refuse_if_other(stored, registrar_name)
