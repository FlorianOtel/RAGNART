"""
Tests for LF-17: a completed item the registry indexed with zero chunks (a page with no extractable text, such as a
JavaScript-rendered .url) is recorded with its chunk_count, so fsck check 6 does not report a false mismatch, and
`ragnart status` shows it as empty. An item with no chunk_count (an index before LF-17, or a registry that reports
none) behaves as before.

Every notebook is made under pytest's tmp_path with a FakeRegistry; nothing contacts a live registry.
"""

from __future__ import annotations

from pathlib import Path

import ragnart.notebook as notebook_module
from notebook_fakes import make_notebook, write_text
from ragnart.cli import _print_project_view
from ragnart.notebook import change_origin, commit, fsck, project_status, read_index
from ragnart.search_client import ProjectLookup


def _lookup(notebook, count: int | None) -> ProjectLookup:
    row = {
        "id": next(iter(notebook.registry.projects)),
        "name": "ACME-Q2",
        "path": str(notebook.root),
        "source_id": "nas",
        "item_count": count,
    }
    return ProjectLookup("ok", None, row)


def _fsck_texts(notebook, count: int | None) -> list[str]:
    result = fsck(notebook.root, lambda name: _lookup(notebook, count), notebook.config)
    return [finding["text"] for finding in result["findings"]]


def _item(notebook, rel: str) -> dict:
    return next(item for item in read_index(notebook.root)["items"] if item["path"] == rel)


def _committed_with_origin(tmp_path, monkeypatch, chunk_count: int | None):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    notebook.registry.chunk_count = chunk_count
    commit(notebook.root, notebook.registry, notebook.config)
    change_origin(notebook.root, "Resource-1", add="https://example.org/notes", allowed_schemes=frozenset({"https"}))
    return notebook


def test_a_zero_chunk_completion_is_recorded_on_the_index_item(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=0)

    item = _item(notebook, "resources/notes.md")

    assert item["outcome"] == "indexed"
    assert item["chunk_count"] == 0


def test_a_completion_with_chunks_records_the_count(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=4)

    assert _item(notebook, "resources/notes.md")["chunk_count"] == 4


def test_a_legacy_completion_without_chunk_count_records_no_count(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=None)

    item = _item(notebook, "resources/notes.md")

    assert item["outcome"] == "indexed"
    assert "chunk_count" not in item


def test_a_completion_without_a_count_drops_a_stale_count_from_an_earlier_completion(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=0)
    index = read_index(notebook.root)
    item = _item(notebook, "resources/notes.md")

    notebook_module._record_status(item, {"status": "completed", "content_hash": item["content_hash"]}, index)

    assert item["outcome"] == "indexed"
    assert "chunk_count" not in item


def test_fsck_does_not_count_a_zero_chunk_item_against_the_registry(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=0)

    # The registry's facet leaves out an item with no points, so its item_count is 0 for this notebook.
    assert _fsck_texts(notebook, 0) == []


def test_fsck_counts_a_zero_chunk_item_out_next_to_a_normal_one(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=0)
    write_text(notebook.root / "resources" / "more.md", "more\n")
    notebook.registry.chunk_count = 2
    commit(notebook.root, notebook.registry, notebook.config)
    change_origin(notebook.root, "Resource-2", add="https://example.org/more", allowed_schemes=frozenset({"https"}))

    assert _item(notebook, "resources/notes.md")["chunk_count"] == 0
    assert _item(notebook, "resources/more.md")["chunk_count"] == 2
    assert _fsck_texts(notebook, 1) == []
    assert _fsck_texts(notebook, 2) == [
        "the registry holds 2 items of this notebook, the index has 1 indexed",
    ]


def test_fsck_counts_a_legacy_item_without_chunk_count_as_before(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=None)

    assert _fsck_texts(notebook, 1) == []
    assert _fsck_texts(notebook, 0) == [
        "the registry holds 0 items of this notebook, the index has 1 indexed",
    ]


def test_status_marks_a_zero_chunk_item_as_empty(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=0)

    rows = project_status(notebook.root)["files"]

    assert [(row["path"], row["outcome"], row.get("empty")) for row in rows] == [
        ("resources/notes.md", "indexed", True),
    ]


def test_status_prints_a_zero_chunk_item_and_counts_it_as_indexed(tmp_path, monkeypatch, capsys):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=0)

    assert _print_project_view(notebook.root, header=True) == 0
    out = capsys.readouterr().out.splitlines()

    assert out[1] == "Resource-1  indexed (empty: no text was extracted)  resources/notes.md"
    assert out[-1].startswith("status ACME-Q2: indexed 1, refused 0")


def test_status_keeps_a_normal_indexed_item_out_of_the_header(tmp_path, monkeypatch, capsys):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=3)

    assert _print_project_view(notebook.root, header=True) == 0
    out = capsys.readouterr().out.splitlines()

    assert len(out) == 2
    assert out[1].startswith("status ACME-Q2: indexed 1")


def test_the_plain_view_prints_a_zero_chunk_item_with_its_empty_outcome(tmp_path, monkeypatch, capsys):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=0)

    assert _print_project_view(notebook.root, header=False) == 0
    assert capsys.readouterr().out == (
        "Resource-1  indexed (empty: no text was extracted)  resources/notes.md\n"
    )


def test_a_legacy_indexed_item_is_not_marked_empty(tmp_path, monkeypatch):
    notebook = _committed_with_origin(tmp_path, monkeypatch, chunk_count=None)

    rows = project_status(Path(notebook.root))["files"]

    assert "empty" not in rows[0]
