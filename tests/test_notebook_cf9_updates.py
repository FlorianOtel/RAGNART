"""
Tests for CF-9 C1 and the time of a re-read: an `updated` row whose file has another extension is written under its own
name with the old file removed (the label, origins and provenance kept, one upload), and every `updated` refreshes the
matched origin's time of this read (accessed_at, or fetched_at for a page) while added_at stays (A2 of CF-9).

Each notebook is made under pytest's tmp_path with the FakeRegistry of notebook_fakes; no live registry is contacted and
no ragnart.yaml is read. Placeholders only: the URIs are mailbox placeholders and the pages are example.test.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook
from ragnart.notebook import add, commit, project_status, provenance_path, read_index

URI = "mail://mailbox/AAMkADkyZ-1"
PAGE = "https://example.test/report"
FETCHED = "2026-12-01T10:00:00+00:00"


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.config["external_origins"] = {"schemes": ["mail"]}
    return notebook


def _file(nb: Notebook, folder: str, name: str, text: str) -> Path:
    """A source file under the downloads folder (outside the notebook), with the given text."""
    path = nb.downloads / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")
    return path


def _add(nb: Notebook, path: Path, *, origin: str | None = None, page: bool = False, commit_now: bool = False) -> dict:
    """Add one file with an optional external origin or page URL, and return its row (the one copy)."""
    kwargs: dict = {"no_commit": not commit_now}
    if origin is not None:
        kwargs["origin"] = origin
    if page:
        kwargs.update(page_url=PAGE, fetched_at=FETCHED)
    [row] = add([str(path)], nb.root, nb.registry, nb.config, **kwargs)["copies"]
    return row


def _provenance(nb: Notebook, label: str) -> dict:
    return json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))


def _item(nb: Notebook, label: str) -> dict:
    return next(item for item in read_index(nb.root)["items"] if item["label"] == label)


def _when(value: str) -> datetime:
    return datetime.fromisoformat(value)


# --- C1: a same-URI update whose file has another extension ------------------------------------------------------

def test_a_known_uri_with_a_different_extension_is_written_under_its_own_name(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)

    row = _add(nb, _file(nb, "two", "notes.txt", "alpha, revised\n"), origin=URI)

    assert row == {
        "path": "resources/notes.txt", "label": "Resource-1", "outcome": "updated",
        "reason": "same URI as Resource-1 (resources/notes.md)",
    }
    assert not (nb.root / "resources" / "notes.md").exists()
    assert (nb.root / "resources" / "notes.txt").read_text(encoding="utf-8") == "alpha, revised\n"
    items = read_index(nb.root)["items"]
    assert [(item["label"], item["path"]) for item in items] == [("Resource-1", "resources/notes.txt")]
    assert items[0]["outcome"] == "pending"
    assert items[0]["key"].endswith("resources/notes.txt")
    assert _provenance(nb, "Resource-1")["path"] == "resources/notes.txt"
    assert read_index(nb.root)["next"]["Resource"] == 2


def test_the_commit_after_a_type_change_update_uploads_once_and_deletes_the_old_key(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)
    old_key = _item(nb, "Resource-1")["key"]
    uploads = len(nb.registry.upserts)
    _add(nb, _file(nb, "two", "notes.txt", "alpha, revised\n"), origin=URI)

    result = commit(nb.root, nb.registry, nb.config)

    assert result is not None
    assert len(nb.registry.upserts) == uploads + 1
    assert old_key not in nb.registry.held
    new_key = _item(nb, "Resource-1")["key"]
    assert nb.registry.held[new_key] == _item(nb, "Resource-1")["content_hash"]
    assert _item(nb, "Resource-1")["outcome"] == "indexed"


def test_a_type_change_update_refreshes_the_matched_origin_time_and_keeps_added_at(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)
    first = _provenance(nb, "Resource-1")
    first_origin = first["origin"]

    _add(nb, _file(nb, "two", "notes.txt", "alpha, revised\n"), origin=URI)

    later = _provenance(nb, "Resource-1")
    assert later["added_at"] == first["added_at"]
    assert later["path"] == "resources/notes.txt"
    assert _when(later["origin"]["accessed_at"]) > _when(first_origin["accessed_at"])
    assert later["origins"] == [later["origin"]]


def test_a_same_type_update_refreshes_the_matched_origin_time_and_keeps_added_at(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)
    first = _provenance(nb, "Resource-1")

    _add(nb, _file(nb, "two", "notes-2.md", "alpha, revised\n"), origin=URI)

    later = _provenance(nb, "Resource-1")
    assert later["added_at"] == first["added_at"]
    assert later["path"] == "resources/notes.md"
    assert _when(later["origin"]["accessed_at"]) > _when(first["origin"]["accessed_at"])


def test_a_page_update_refreshes_the_fetched_time_of_the_page_origin_and_keeps_added_at(nb):
    _add(nb, _file(nb, "one", "report.md", "alpha\n"), page=True, commit_now=True)
    first = _provenance(nb, "Resource-1")

    _add(nb, _file(nb, "two", "report.txt", "alpha, revised\n"), page=True)

    later = _provenance(nb, "Resource-1")
    assert later["added_at"] == first["added_at"]
    assert later["origin"]["kind"] == "page"
    assert later["origin"]["fetched_at"] != FETCHED
    assert "accessed_at" not in later["origin"]
    assert later["path"] == "resources/report.txt"


def test_a_type_change_update_that_collides_with_another_resource_is_refused(nb):
    _add(nb, _file(nb, "one", "a.md", "alpha\n"), origin=URI, commit_now=True)
    _add(nb, _file(nb, "two", "a.txt", "unrelated\n"), commit_now=True)
    before = read_index(nb.root)["items"]
    before_provenance = _provenance(nb, "Resource-1")

    row = _add(nb, _file(nb, "three", "a.txt", "alpha, revised\n"), origin=URI)

    assert row == {
        "path": "resources/a.txt", "label": "Resource-2", "outcome": "refused",
        "reason": "resources/a.txt (Resource-2) already holds that path; nothing was changed",
    }
    assert (nb.root / "resources" / "a.md").read_text(encoding="utf-8") == "alpha\n"
    assert (nb.root / "resources" / "a.txt").read_text(encoding="utf-8") == "unrelated\n"
    assert read_index(nb.root)["items"] == before
    assert _provenance(nb, "Resource-1") == before_provenance


# --- C5: an orphan provenance entry is restored by an add of its origin ----------------------------------------------

def _orphan_resource_one(nb: Notebook) -> None:
    """Resource-1 at resources/a.md with URI, then its file deleted and committed: its provenance is an orphan now."""
    _add(nb, _file(nb, "one", "a.md", "alpha\n"), origin=URI, commit_now=True)
    (nb.root / "resources" / "a.md").unlink()
    commit(nb.root, nb.registry, nb.config)


def test_re_adding_from_an_orphans_origin_restores_its_label(nb):
    _orphan_resource_one(nb)
    assert read_index(nb.root)["items"] == []
    assert project_status(nb.root)["orphan_provenance"] == ["Resource-1"]

    row = _add(nb, _file(nb, "two", "a.md", "alpha\n"), origin=URI)

    assert row == {
        "path": "resources/a.md", "label": "Resource-1", "outcome": "updated",
        "reason": "restored Resource-1 from its provenance; its file was missing at resources/a.md",
    }
    items = read_index(nb.root)["items"]
    assert [(item["label"], item["path"], item["outcome"]) for item in items] == [
        ("Resource-1", "resources/a.md", "pending"),
    ]
    assert read_index(nb.root)["next"]["Resource"] == 2
    assert project_status(nb.root)["orphan_provenance"] == []
    assert _provenance(nb, "Resource-1")["origins"][0]["uri"] == URI
    commit(nb.root, nb.registry, nb.config)
    assert _item(nb, "Resource-1")["outcome"] == "indexed"


def test_a_restored_orphan_takes_the_path_and_bytes_it_is_added_with(nb):
    _orphan_resource_one(nb)

    row = _add(nb, _file(nb, "two", "b.md", "alpha, again\n"), origin=URI)

    assert row == {
        "path": "resources/b.md", "label": "Resource-1", "outcome": "updated",
        "reason": "restored Resource-1 from its provenance; its file was missing at resources/a.md",
    }
    assert (nb.root / "resources" / "b.md").read_text(encoding="utf-8") == "alpha, again\n"
    assert not (nb.root / "resources" / "a.md").exists()
    assert _provenance(nb, "Resource-1")["path"] == "resources/b.md"
    assert _item(nb, "Resource-1")["path"] == "resources/b.md"


def test_an_orphan_whose_recorded_path_another_label_now_holds_is_not_restored(nb):
    _orphan_resource_one(nb)
    _add(nb, _file(nb, "two", "a.md", "beta\n"), commit_now=True)
    assert project_status(nb.root)["orphan_provenance"] == ["Resource-1"]
    old_provenance = _provenance(nb, "Resource-1")

    row = _add(nb, _file(nb, "three", "b.md", "alpha, again\n"), origin=URI)

    # Not restored: the URI matches only the orphan, so the file is added as a new resource under the next label.
    assert row == {"path": "resources/b.md", "label": "Resource-3", "outcome": "pending", "reason": None}
    items = read_index(nb.root)["items"]
    assert [(item["label"], item["path"]) for item in items] == [
        ("Resource-2", "resources/a.md"), ("Resource-3", "resources/b.md"),
    ]
    assert _provenance(nb, "Resource-1") == old_provenance
    assert project_status(nb.root)["orphan_provenance_detail"] == [
        {"label": "Resource-1", "hint": f"re-add from {URI} to restore"},
    ]
