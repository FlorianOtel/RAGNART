"""
Tests for ragnart/notebook.py provenance (C.5): the three origin kinds, the read-only item lookup and the file layout.

Each test builds its own notebook folder and, where needed, a small rag_state.db under pytest's tmp_path. The
database has only the columns the lookup reads, and it is never the live one.
"""

from __future__ import annotations

import json
import sqlite3

import pytest

from conftest import TEST_CATALOGUE
from ragnart.notebook import (
    NotebookError,
    page_origin,
    path_origin,
    provenance_path,
    write_provenance,
)
from ragnart.notebook import file_origin as _file_origin
from ragnart.notebook import item_origin_for_path as _item_origin_for_path
from ragnart.schema import SOURCE_ID_NAS

ADDED_AT = "2026-11-21T10:00:00+00:00"


def item_origin_for_path(original, state_db_path):
    """The item origin with the test catalogue, which names the source of the row's key."""
    return _item_origin_for_path(original, state_db_path, TEST_CATALOGUE)


def file_origin(original, state_db_path):
    """The file origin with the test catalogue, which names the source of an indexed row's key."""
    return _file_origin(original, state_db_path, TEST_CATALOGUE)


@pytest.fixture
def notebook_root(tmp_path):
    """A notebook folder with .ragnart/provenance/, the state `init` leaves behind."""
    root = tmp_path / "ACME-Q2"
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    return root


def _state_db(tmp_path, rows: list[tuple[str, str, str | None]]):
    """
    Create a rag_state.db with the ingestion_queue columns the lookup reads, and insert (file_path, status, origin_path).

    Returns the database path.
    """
    db = tmp_path / "rag_state.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE ingestion_queue (file_path TEXT PRIMARY KEY, status TEXT, origin_path TEXT)")
    conn.executemany("INSERT INTO ingestion_queue VALUES (?, ?, ?)", rows)
    conn.commit()
    conn.close()
    return db


def test_provenance_lives_at_the_label_under_dot_ragnart(notebook_root):
    assert provenance_path(notebook_root, "Resource-3") == notebook_root / ".ragnart" / "provenance" / "Resource-3.json"


def test_a_page_origin_is_written_with_its_url_and_fetch_time(notebook_root):
    origin = page_origin("https://example.test/report", "2026-11-21T09:59:00+00:00")

    path = write_provenance(notebook_root, "Resource-1", "resources/report.md", origin, ADDED_AT)

    assert json.loads(path.read_text(encoding="utf-8")) == {
        "format": 1,
        "label": "Resource-1",
        "path": "resources/report.md",
        "origin": {
            "kind": "page",
            "url": "https://example.test/report",
            "fetched_at": "2026-11-21T09:59:00+00:00",
        },
        "added_at": ADDED_AT,
    }


def test_a_path_origin_records_the_original_path(notebook_root, tmp_path):
    original = tmp_path / "Downloads" / "notes.md"

    origin = path_origin(original)

    assert origin == {"kind": "path", "path": str(original)}
    path = write_provenance(notebook_root, "Resource-2", "resources/notes.md", origin, ADDED_AT)
    assert json.loads(path.read_text(encoding="utf-8"))["origin"] == {"kind": "path", "path": str(original)}


def test_an_item_origin_is_written_with_its_source_and_key(notebook_root):
    origin = {"kind": "item", "source_id": SOURCE_ID_NAS, "key": "/mnt/nfs/Florian/notes.md"}

    path = write_provenance(notebook_root, "Resource-4", "resources/notes.md", origin, ADDED_AT)

    assert json.loads(path.read_text(encoding="utf-8"))["origin"] == origin


def test_the_item_lookup_finds_a_completed_row_by_its_path(tmp_path):
    original = tmp_path / "notes.md"
    db = _state_db(tmp_path, [(str(original), "completed", str(original))])

    assert item_origin_for_path(original, db) == {
        "kind": "item",
        "source_id": SOURCE_ID_NAS,
        "key": str(original),
    }


def test_the_item_lookup_finds_a_completed_row_by_its_origin_path(tmp_path):
    original = tmp_path / "notes.md"
    key = "/mnt/nfs/elsewhere/notes.md"
    db = _state_db(tmp_path, [(key, "completed", str(original))])

    assert item_origin_for_path(original, db)["key"] == key


def test_the_item_lookup_ignores_rows_that_are_not_completed(tmp_path):
    original = tmp_path / "notes.md"
    db = _state_db(tmp_path, [(str(original), "pending", str(original))])

    assert item_origin_for_path(original, db) is None


def test_the_item_lookup_finds_no_row_for_an_unknown_path(tmp_path):
    db = _state_db(tmp_path, [(str(tmp_path / "other.md"), "completed", None)])

    assert item_origin_for_path(tmp_path / "notes.md", db) is None


def test_the_item_lookup_gives_none_when_there_is_no_database(tmp_path):
    assert item_origin_for_path(tmp_path / "notes.md", tmp_path / "missing.db") is None


def test_the_item_lookup_does_not_create_the_database(tmp_path):
    missing = tmp_path / "missing.db"

    item_origin_for_path(tmp_path / "notes.md", missing)

    assert not missing.exists()


def test_file_origin_prefers_the_item_and_falls_back_to_the_path(tmp_path):
    indexed = tmp_path / "indexed.md"
    bare = tmp_path / "bare.md"
    db = _state_db(tmp_path, [(str(indexed), "completed", str(indexed))])

    assert file_origin(indexed, db)["kind"] == "item"
    assert file_origin(bare, db) == {"kind": "path", "path": str(bare)}


def test_a_label_never_gets_a_second_provenance_file(notebook_root):
    origin = page_origin("https://example.test/a", ADDED_AT)
    write_provenance(notebook_root, "Resource-1", "resources/a.md", origin, ADDED_AT)

    with pytest.raises(NotebookError, match="already exists"):
        write_provenance(notebook_root, "Resource-1", "resources/b.md", origin, ADDED_AT)


def test_an_unknown_origin_kind_is_refused(notebook_root):
    with pytest.raises(ValueError, match="unknown origin kind"):
        write_provenance(notebook_root, "Resource-1", "resources/a.md", {"kind": "hand"}, ADDED_AT)
    assert not provenance_path(notebook_root, "Resource-1").exists()
