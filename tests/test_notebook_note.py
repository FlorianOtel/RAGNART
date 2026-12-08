"""
Tests for `notebook.note` (NB-B7, design §7.3): the operator's own note saved into resources/ with origin kind "note",
named from its first heading or a timestamp, matched first against the resources (CF-8), then committed. The notebook
and its fake registry come from notebook_fakes; no live registry is contacted.
"""

from __future__ import annotations

import json
import re

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import notebook
from ragnart.notebook import (
    NotebookError,
    ORIGIN_KINDS,
    _item_origin,
    commit,
    note,
    provenance_path,
    read_index,
)


@pytest.fixture
def nb(tmp_path, monkeypatch):
    notebook_obj = make_notebook(tmp_path, monkeypatch)
    write_text(notebook_obj.root / "resources" / "notes.md", "notes\n")
    commit(notebook_obj.root, notebook_obj.registry, notebook_obj.config)
    return notebook_obj


def _note(nb, text: str) -> dict:
    return note(nb.root, text, nb.registry, nb.config)


def _labels(nb) -> dict[str, str]:
    return {item["path"]: item["label"] for item in read_index(nb.root)["items"]}


def test_heading_names_the_note_and_the_commit_indexes_it(nb):
    result = _note(nb, "# Choke point review\n\nThe operator's own words.\n")
    assert result["copies"][0]["path"] == "resources/choke-point-review.md"
    assert result["copies"][0]["label"] == "Resource-2"
    assert result["commit"] is not None
    assert (nb.root / "resources" / "choke-point-review.md").read_text(encoding="utf-8").endswith("own words.\n")
    assert "resources/choke-point-review.md" in _labels(nb)
    assert any(key.endswith("/resources/choke-point-review.md") for key in nb.registry.held)


def test_provenance_is_the_note_origin_with_created_at(nb):
    _note(nb, "# Dated\n\nwords\n")
    data = json.loads(provenance_path(nb.root, "Resource-2").read_text(encoding="utf-8"))
    origin = data["origin"]
    assert origin["kind"] == "note"
    assert set(origin) == {"kind", "created_at"}
    assert data["origins"] == [origin]
    assert data["path"] == "resources/dated.md"


def test_note_origin_is_a_known_kind_with_no_citation_uri(nb):
    assert "note" in ORIGIN_KINDS
    _note(nb, "# Cited?\n\nwords\n")
    assert _item_origin(nb.root, "Resource-2") is None


def test_no_heading_gets_a_timestamp_name(nb, monkeypatch):
    result = _note(nb, "Just words, no heading at all.\n")
    name = result["copies"][0]["path"].split("/", 1)[1]
    assert re.fullmatch(r"note-\d{8}T\d{6}Z\.md", name), name


def test_heading_slug_that_is_empty_falls_back_to_timestamp(nb):
    result = _note(nb, "# !!!\n\nwords\n")
    assert re.fullmatch(r"resources/note-\d{8}T\d{6}Z\.md", result["copies"][0]["path"])


def test_name_in_use_gets_a_suffix(nb):
    _note(nb, "# Same title\n\nfirst words\n")
    second = _note(nb, "# Same title\n\nsecond words\n")
    assert second["copies"][0]["path"] == "resources/same-title-2.md"
    assert (nb.root / "resources" / "same-title.md").read_text(encoding="utf-8").endswith("first words\n")


def test_same_text_as_a_resource_is_already_present_and_nothing_is_written(nb):
    before_files = sorted(p.name for p in (nb.root / "resources").iterdir())
    before_upserts = len(nb.registry.upserts)
    result = _note(nb, "notes\n")
    row = result["copies"][0]
    assert row["outcome"] == "already present"
    assert row["label"] == "Resource-1"
    assert result["commit"] is None
    assert sorted(p.name for p in (nb.root / "resources").iterdir()) == before_files
    assert len(nb.registry.upserts) == before_upserts


def test_normalised_text_match_counts_as_already_present(nb):
    result = _note(nb, "notes   \r\n\r\n")
    assert result["copies"][0]["outcome"] == "already present"
    assert result["commit"] is None


def test_empty_note_is_refused(nb):
    with pytest.raises(NotebookError, match="empty"):
        _note(nb, "   \n")


def test_note_over_the_limit_is_refused(nb):
    with pytest.raises(NotebookError, match="over the 1048576-byte limit"):
        _note(nb, "# big\n" + "x" * notebook.NOTE_MAX_BYTES)


def test_note_outside_a_notebook_is_refused(tmp_path, nb):
    with pytest.raises(NotebookError, match="note needs a notebook"):
        note(tmp_path, "# Hi\n", nb.registry, nb.config)
