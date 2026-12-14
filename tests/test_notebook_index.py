"""
Tests for ragnart/notebook.py index.json (C.3): the round trip, the atomic write and the label counters.

Each test works on a notebook folder under pytest's tmp_path. No registry and no live path is touched.
"""

from __future__ import annotations

import json

import pytest

from ragnart import notebook
from ragnart.notebook import NotebookError, next_label, read_index, write_index


@pytest.fixture
def notebook_root(tmp_path):
    """A notebook folder with an empty .ragnart/ directory, the state `init` leaves behind."""
    root = tmp_path / "ACME-Q2"
    (root / ".ragnart").mkdir(parents=True)
    return root


def _skeleton() -> dict:
    """The index `init` writes, built by hand so the test does not depend on the code under test."""
    return {"format": 2, "registry": "home", "next": {"Resource": 1, "Collateral": 1}, "items": []}


def test_write_then_read_round_trips_the_index(notebook_root):
    data = _skeleton()
    data["items"].append({"label": "Resource-1", "path": "resources/x.md", "outcome": "pending"})
    data["next"]["Resource"] = 2

    write_index(notebook_root, data)

    assert read_index(notebook_root) == data


def test_write_leaves_only_index_json_in_the_marker_folder(notebook_root):
    write_index(notebook_root, _skeleton())
    write_index(notebook_root, _skeleton())

    assert sorted(p.name for p in (notebook_root / ".ragnart").iterdir()) == ["index.json"]


def test_a_failed_write_keeps_the_old_index_and_removes_its_temporary_file(notebook_root, monkeypatch):
    original = _skeleton()
    write_index(notebook_root, original)

    def refuse_replace(_src, _dst):
        raise OSError("simulated failure before the rename")

    monkeypatch.setattr(notebook.os, "replace", refuse_replace)
    changed = _skeleton()
    changed["items"].append({"label": "Resource-1"})

    with pytest.raises(OSError, match="simulated failure"):
        write_index(notebook_root, changed)

    assert read_index(notebook_root) == original
    assert sorted(p.name for p in (notebook_root / ".ragnart").iterdir()) == ["index.json"]


def test_read_refuses_an_index_of_another_format(notebook_root):
    (notebook_root / ".ragnart" / "index.json").write_text(json.dumps({"format": 3, "next": {}, "items": []}))

    with pytest.raises(NotebookError, match="format 3"):
        read_index(notebook_root)


def test_read_refuses_a_format_1_index_and_names_the_migration(notebook_root):
    # A v0.4a index: no registry, format 1. It is refused cleanly, not misread, and the message says what to run.
    v04a = {"format": 1, "next": {"Resource": 1, "Collateral": 1}, "items": []}
    (notebook_root / ".ragnart" / "index.json").write_text(json.dumps(v04a))

    with pytest.raises(NotebookError, match="format 1") as refused:
        read_index(notebook_root)
    assert "F1 index migration" in str(refused.value)


def test_read_refuses_a_format_1_index_with_items_and_no_registry(notebook_root):
    v04a = {
        "format": 1,
        "next": {"Resource": 2, "Collateral": 1},
        "items": [{"label": "Resource-1", "path": "resources/x.md", "outcome": "indexed"}],
    }
    (notebook_root / ".ragnart" / "index.json").write_text(json.dumps(v04a))

    with pytest.raises(NotebookError, match="format 1"):
        read_index(notebook_root)


def test_next_label_counts_each_kind_from_one(notebook_root):
    index = _skeleton()

    assert next_label(index, "Resource") == "Resource-1"
    assert next_label(index, "Resource") == "Resource-2"
    assert next_label(index, "Collateral") == "Collateral-1"
    assert index["next"] == {"Resource": 3, "Collateral": 2}


def test_next_label_never_repeats_after_items_are_removed_from_the_index(notebook_root):
    index = _skeleton()
    labels = [next_label(index, "Resource") for _ in range(3)]
    write_index(notebook_root, index)

    # The file is deleted and its item leaves the items list: its label is retired, not reused.
    index = read_index(notebook_root)
    index["items"] = []
    write_index(notebook_root, index)
    index = read_index(notebook_root)

    following = [next_label(index, "Resource") for _ in range(2)]
    assert labels == ["Resource-1", "Resource-2", "Resource-3"]
    assert following == ["Resource-4", "Resource-5"]


def test_next_label_counter_survives_a_write_and_read(notebook_root):
    index = _skeleton()
    next_label(index, "Collateral")
    write_index(notebook_root, index)

    reread = read_index(notebook_root)

    assert next_label(reread, "Collateral") == "Collateral-2"


def test_next_label_refuses_an_unknown_kind():
    with pytest.raises(ValueError, match="unknown label kind"):
        next_label(_skeleton(), "Inbox")


def test_a_fresh_index_has_an_empty_drafts_map():
    assert notebook._empty_index("home")["drafts"] == {}


def test_a_format_2_index_without_drafts_reads_back_with_no_drafts(notebook_root):
    index = _skeleton()
    write_index(notebook_root, index)
    read_back = read_index(notebook_root)
    assert read_back.get("drafts", {}) == {}
    assert notebook._draft_target(read_back, "drafts/x.url") is None
