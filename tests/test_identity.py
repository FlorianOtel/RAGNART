"""
Tests for the registrar identity (ragnart/identity.py) as the queue (StateDB) and the registry
(RegistryDB) expose it: the meta table, the writer check that stores the name on first use, and the
reader check that refuses a mismatch or a store with no name, and never writes.

Every test runs on files under tmp_path. The live databases are never opened.
"""

from __future__ import annotations

import sqlite3

import pytest

from ragnart.identity import REGISTRAR_NAME_KEY, RegistrarIdentityError
from ragnart.registry import RegistryDB
from ragnart.state import StateDB


def _stored_rows(path: str) -> list[tuple]:
    """Every meta row, read with a fresh connection so the test sees what is on disk."""
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT key, value FROM meta").fetchall()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# The queue (StateDB)
# ---------------------------------------------------------------------------

def test_first_writer_stores_the_name_in_the_queue(tmp_path):
    path = str(tmp_path / "sqlite" / "rag_state.db")
    state = StateDB(path)
    try:
        state.check_or_set_identity("home")
    finally:
        state.close()
    assert _stored_rows(path) == [(REGISTRAR_NAME_KEY, "home")]


def test_writer_with_the_same_name_passes_again(tmp_path):
    path = str(tmp_path / "rag_state.db")
    first = StateDB(path)
    first.check_or_set_identity("home")
    first.close()

    second = StateDB(path)
    try:
        second.check_or_set_identity("home")  # no error, and no second row
    finally:
        second.close()
    assert _stored_rows(path) == [(REGISTRAR_NAME_KEY, "home")]


def test_writer_with_another_name_is_refused(tmp_path):
    path = str(tmp_path / "rag_state.db")
    first = StateDB(path)
    first.check_or_set_identity("home")
    first.close()

    other = StateDB(path)
    try:
        with pytest.raises(RegistrarIdentityError, match="'home'.*'elsewhere'"):
            other.check_or_set_identity("elsewhere")
    finally:
        other.close()


def test_read_only_reader_with_the_stored_name_passes(tmp_path):
    path = str(tmp_path / "rag_state.db")
    writer = StateDB(path)
    writer.check_or_set_identity("home")
    writer.close()

    reader = StateDB(path, read_only=True)
    try:
        reader.check_identity_read_only("home")
    finally:
        reader.close()


def test_read_only_reader_with_another_name_is_refused(tmp_path):
    path = str(tmp_path / "rag_state.db")
    writer = StateDB(path)
    writer.check_or_set_identity("home")
    writer.close()

    reader = StateDB(path, read_only=True)
    try:
        with pytest.raises(RegistrarIdentityError, match="'home'"):
            reader.check_identity_read_only("elsewhere")
    finally:
        reader.close()


def test_read_only_reader_refuses_a_store_with_no_name_and_never_writes(tmp_path):
    # The meta table exists (migration 6 created it) but holds no name yet.
    path = str(tmp_path / "rag_state.db")
    StateDB(path).close()

    reader = StateDB(path, read_only=True)
    try:
        with pytest.raises(RegistrarIdentityError, match="start a writer first"):
            reader.check_identity_read_only("home")
    finally:
        reader.close()
    assert _stored_rows(path) == []  # the reader wrote nothing


def test_read_only_reader_refuses_a_store_with_no_meta_table(tmp_path):
    # A file that never went through the migrations: no meta table at all.
    path = str(tmp_path / "bare.db")
    raw = sqlite3.connect(path)
    raw.execute("CREATE TABLE unrelated (x INTEGER)")
    raw.commit()
    raw.close()

    reader = StateDB(path, read_only=True)
    try:
        with pytest.raises(RegistrarIdentityError, match="no meta table"):
            reader.check_identity_read_only("home")
    finally:
        reader.close()


# ---------------------------------------------------------------------------
# The registry (RegistryDB)
# ---------------------------------------------------------------------------

def test_registry_writer_stores_then_refuses_another_name(tmp_path):
    path = str(tmp_path / "sqlite" / "registry.db")
    registry = RegistryDB(path)
    try:
        registry.check_or_set_identity("home")
        registry.check_or_set_identity("home")  # the same name passes again
    finally:
        registry.close()
    assert _stored_rows(path) == [(REGISTRAR_NAME_KEY, "home")]

    other = RegistryDB(path)
    try:
        with pytest.raises(RegistrarIdentityError):
            other.check_or_set_identity("elsewhere")
    finally:
        other.close()


def test_registry_read_only_reader_refuses_a_store_with_no_name(tmp_path):
    path = str(tmp_path / "registry.db")
    RegistryDB(path).close()

    reader = RegistryDB(path, read_only=True)
    try:
        with pytest.raises(RegistrarIdentityError, match="start a writer first"):
            reader.check_identity_read_only("home")
    finally:
        reader.close()
    assert _stored_rows(path) == []
