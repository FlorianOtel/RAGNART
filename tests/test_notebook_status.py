"""
Tests for ragnart/notebook.py where and project_status (C.8): the notebook a directory lies in, and the per-file
rows of the project view (label, outcome, reason) built from index.json and the folders on disk.

Every notebook is made under pytest's tmp_path with init and a fake registry that only accepts the publish. Nothing here
contacts a registry, and the view only reads.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import ragnart.notebook as notebook_module
from ragnart.notebook import NotebookError, init, project_status, read_index, where, write_index

from conftest import copy_test_catalogue


class FakeRegistry:
    """Accepts the publish that init makes, and nothing else is needed by the view."""

    def publish_project(self, project_id, name, path=None, *, owner=None, tags=None):
        return {"published": True}


@pytest.fixture
def config(tmp_path) -> dict:
    """A ragnart.yaml dict with one crawl root (and so one owner), which init uses to place the notebook."""
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    return {"registry": {"name": "home"}, "shared": {"owner": "owner-a", "nfs_roots": [str(crawl)]}, "sources": copy_test_catalogue()}


@pytest.fixture
def root(tmp_path, config) -> Path:
    """A freshly initialised notebook ACME-Q2 under the crawl root, with an empty index."""
    crawl = Path(config["shared"]["nfs_roots"][0])
    init("ACME-Q2", crawl, FakeRegistry(), config)
    return crawl / "ACME-Q2"


def _write(path: Path, text: str = "x\n") -> Path:
    """Write a file, making its folder first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _item(path: str, label: str, outcome: str, reason: str | None = None) -> dict:
    """An index item as commit writes it, with only the fields the view reads."""
    return {
        "path": path, "label": label, "registry": "home", "key": None, "content_hash": None,
        "outcome": outcome, "reason": reason,
    }


def _rows(root: Path) -> list[tuple]:
    """The project view's rows as (path, label, outcome, reason) tuples, which is what the tests compare."""
    return [(r["path"], r["label"], r["outcome"], r["reason"]) for r in project_status(root)["files"]]


# ---------------------------------------------------------------------------
# where
# ---------------------------------------------------------------------------

def test_where_names_the_notebook_from_its_folder_and_from_below_it(root):
    assert where(root) == {"name": "ACME-Q2", "path": str(root), "registry": "home", "scope": ["name:ACME-Q2"]}
    assert where(root / "resources") == {
        "name": "ACME-Q2", "path": str(root), "registry": "home", "scope": ["name:ACME-Q2"],
    }


def test_where_outside_any_notebook_is_none(tmp_path):
    assert where(tmp_path) is None


def test_where_with_an_invalid_marker_is_refused(root):
    (root / ".ragnart" / "project.toml").write_text("name = 'no id here'\n", encoding="utf-8")

    with pytest.raises(NotebookError, match="not a valid project marker"):
        where(root)


# ---------------------------------------------------------------------------
# project_status
# ---------------------------------------------------------------------------

def test_an_indexed_file_shows_its_label_and_outcome(root):
    _write(root / "resources" / "notes.md")
    write_index(root, {
        "format": 2,
        "registry": "home",
        "next": {"Resource": 2, "Collateral": 1},
        "items": [_item("resources/notes.md", "Resource-1", "indexed")],
    })

    assert _rows(root) == [("resources/notes.md", "Resource-1", "indexed", None)]


def test_a_refused_file_shows_the_reason_the_last_commit_recorded(root):
    _write(root / "resources" / "huge.pdf")
    write_index(root, {
        "format": 2,
        "registry": "home",
        "next": {"Resource": 2, "Collateral": 1},
        "items": [_item("resources/huge.pdf", "Resource-1", "refused", "file is too large")],
    })

    assert _rows(root) == [("resources/huge.pdf", "Resource-1", "refused", "file is too large")]


def test_a_hand_placed_file_is_shown_as_not_indexed(root):
    _write(root / "collateral" / "brochure.md")

    assert _rows(root) == [("collateral/brochure.md", None, "not indexed (not committed)", None)]


def test_an_item_whose_file_is_gone_is_shown_as_removed_pending_commit(root):
    write_index(root, {
        "format": 2,
        "registry": "home",
        "next": {"Resource": 2, "Collateral": 1},
        "items": [_item("resources/gone.md", "Resource-1", "indexed")],
    })

    assert _rows(root) == [("resources/gone.md", "Resource-1", "removed, pending commit", None)]


def test_a_dot_file_is_still_listed_and_a_builtin_transient_file_is_not(root):
    # Dot-files are members of a notebook (design D35). Office lock files are built-in transient files (D95): never listed.
    _write(root / "resources" / "~$test.md")
    _write(root / "resources" / ".hidden.md")

    assert [row["path"] for row in project_status(root)["files"]] == [
        "resources/.hidden.md",
    ]


def test_inbox_files_and_in_progress_copies_are_not_listed(root):
    _write(root / "inbox" / "working.md")
    _write(root / "resources" / ".ragnart-tmp-abc123")

    assert project_status(root)["files"] == []


def test_rows_are_sorted_by_path_and_each_file_appears_once(root):
    _write(root / "resources" / "b.md")
    _write(root / "resources" / "a.md")
    _write(root / "collateral" / "c.md")
    write_index(root, {
        "format": 2,
        "registry": "home",
        "next": {"Resource": 3, "Collateral": 2},
        "items": [
            _item("resources/b.md", "Resource-2", "indexed"),
            _item("collateral/c.md", "Collateral-1", "pending"),
        ],
    })

    assert _rows(root) == [
        ("collateral/c.md", "Collateral-1", "pending", None),
        ("resources/a.md", None, "not indexed (not committed)", None),
        ("resources/b.md", "Resource-2", "indexed", None),
    ]


def test_a_missing_managed_folder_is_reported_as_an_error(root):
    (root / "collateral").rmdir()

    result = project_status(root)

    assert result["errors"] == ["collateral/ is missing or is not a folder"]


def test_project_status_reports_the_name_and_path(root):
    result = project_status(root)

    assert result["name"] == "ACME-Q2"
    assert result["path"] == str(root)


def test_project_status_refuses_an_index_of_another_format(root):
    index = read_index(root)
    index["format"] = 99
    (root / ".ragnart" / "index.json").write_text(json.dumps(index), encoding="utf-8")

    with pytest.raises(NotebookError, match="format"):
        project_status(root)


def test_a_draft_is_listed_as_not_indexed_draft(root):
    _write(root / "drafts" / "launch-notes.md")
    _write(root / "resources" / "notes.md")

    assert _rows(root) == [
        ("drafts/launch-notes.md", None, "not indexed (draft)", None),
        ("resources/notes.md", None, "not indexed (not committed)", None),
    ]


def test_a_notebook_without_a_drafts_folder_lists_no_drafts_and_no_error(root):
    (root / "drafts").rmdir()

    view = project_status(root)

    assert view["files"] == []
    assert view["errors"] == []


def test_an_in_progress_copy_under_drafts_is_not_listed(root):
    _write(root / "drafts" / ".ragnart-tmp-abc123")

    assert project_status(root)["files"] == []


def test_the_plain_view_prints_a_draft_as_not_indexed_draft(root, capsys):
    from ragnart.cli import _print_project_view

    _write(root / "drafts" / "launch-notes.md")

    assert _print_project_view(root, header=False) == 0
    assert capsys.readouterr().out == "-  not indexed (draft)  drafts/launch-notes.md\n"


# ---------------------------------------------------------------------------
# provenance left with no file (the orphan report)
# ---------------------------------------------------------------------------

_PATH_ORIGIN = {"kind": "path", "path": "/downloads/x.md"}
_ADDED_AT = "2026-12-01T10:00:00+00:00"


def test_provenance_with_no_item_and_no_file_is_reported(root):
    notebook_module.write_provenance(root, "Resource-1", "resources/gone.md", _PATH_ORIGIN, _ADDED_AT)
    notebook_module.write_provenance(root, "Resource-2", "resources/also-gone.md", _PATH_ORIGIN, _ADDED_AT)

    assert project_status(root)["orphan_provenance"] == ["Resource-1", "Resource-2"]


def test_delete_then_add_under_a_new_label_reports_the_old_label(root):
    # Resource-1 named resources/a.md; the file was deleted and added again, and the index now holds it as Resource-10.
    # The file is on disk, so the old entry's file check alone would miss it: the entry is an orphan all the same.
    notebook_module.write_provenance(root, "Resource-1", "resources/a.md", _PATH_ORIGIN, _ADDED_AT)
    notebook_module.write_provenance(root, "Resource-10", "resources/a.md", _PATH_ORIGIN, _ADDED_AT)
    write_index(root, {**read_index(root), "items": [_item("resources/a.md", "Resource-10", "indexed")]})
    _write(root / "resources" / "a.md")

    assert project_status(root)["orphan_provenance"] == ["Resource-1"]


def test_a_file_on_disk_with_no_item_and_a_provenance_entry_is_not_reported(root):
    # A copy awaiting its first commit: its provenance names the file, the file is on disk, no item holds the path.
    notebook_module.write_provenance(root, "Resource-1", "resources/new.md", _PATH_ORIGIN, _ADDED_AT)
    _write(root / "resources" / "new.md")

    assert project_status(root)["orphan_provenance"] == []


def test_orphan_provenance_is_sorted_by_kind_then_number(root):
    for label, rel in (("Resource-10", "resources/a.md"), ("Resource-2", "resources/b.md"), ("Collateral-1", "collateral/c.md")):
        notebook_module.write_provenance(root, label, rel, _PATH_ORIGIN, _ADDED_AT)

    assert project_status(root)["orphan_provenance"] == ["Collateral-1", "Resource-2", "Resource-10"]


def test_orphan_provenance_is_reported_and_nothing_is_deleted(root):
    notebook_module.write_provenance(root, "Resource-1", "resources/gone.md", _PATH_ORIGIN, _ADDED_AT)
    _write(root / "resources" / "kept.md")

    def files() -> list[str]:
        return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())

    before = files()
    view = project_status(root)

    assert view["orphan_provenance"] == ["Resource-1"]
    assert files() == before
    assert (root / ".ragnart" / "provenance" / "Resource-1.json").is_file()


def test_provenance_that_has_an_item_or_a_file_is_not_reported(root):
    # Committed, with an item for the label: the file being gone is the commit's to report, not this view's.
    notebook_module.write_provenance(root, "Resource-1", "resources/gone.md", _PATH_ORIGIN, _ADDED_AT)
    write_index(root, {**read_index(root), "items": [_item("resources/gone.md", "Resource-1", "indexed")]})
    # An add with --no-commit: the file is on disk and has no item yet.
    notebook_module.write_provenance(root, "Resource-2", "resources/new.md", _PATH_ORIGIN, _ADDED_AT)
    _write(root / "resources" / "new.md")

    assert project_status(root)["orphan_provenance"] == []


def test_no_provenance_means_no_orphan_report(root):
    assert project_status(root)["orphan_provenance"] == []


def test_an_unreadable_or_other_format_provenance_file_is_skipped(root):
    _write(root / ".ragnart" / "provenance" / "Resource-1.json", "not json")
    other = {"format": 99, "label": "Resource-2", "path": "resources/x.md"}
    _write(root / ".ragnart" / "provenance" / "Resource-2.json", json.dumps(other))

    assert project_status(root)["orphan_provenance"] == []


def test_orphan_provenance_detail_names_the_uri_to_re_add_from(root):
    origin = {"kind": "external", "uri": "mail://mailbox/AAMkADkyZ-1", "parent": None, "title": None,
              "accessed_at": _ADDED_AT}
    notebook_module.write_provenance(root, "Resource-1", "resources/gone.md", origin, _ADDED_AT)

    view = project_status(root)

    assert view["orphan_provenance"] == ["Resource-1"]
    assert view["orphan_provenance_detail"] == [
        {"label": "Resource-1", "hint": "re-add from mail://mailbox/AAMkADkyZ-1 to restore"},
    ]


def test_orphan_provenance_detail_names_the_url_of_a_page_origin(root):
    origin = {"kind": "page", "url": "https://example.test/report", "fetched_at": _ADDED_AT}
    notebook_module.write_provenance(root, "Resource-1", "resources/gone.md", origin, _ADDED_AT)

    assert project_status(root)["orphan_provenance_detail"] == [
        {"label": "Resource-1", "hint": "re-add from https://example.test/report to restore"},
    ]


def test_orphan_provenance_detail_without_a_uri_says_the_entry_can_be_removed_by_hand(root):
    notebook_module.write_provenance(root, "Resource-1", "resources/gone.md", _PATH_ORIGIN, _ADDED_AT)

    assert project_status(root)["orphan_provenance_detail"] == [
        {"label": "Resource-1", "hint": "the provenance entry can be removed by hand"},
    ]


def test_orphan_provenance_detail_has_the_same_labels_as_the_label_list(root):
    notebook_module.write_provenance(root, "Resource-2", "resources/a.md", _PATH_ORIGIN, _ADDED_AT)
    notebook_module.write_provenance(root, "Resource-10", "resources/b.md", _PATH_ORIGIN, _ADDED_AT)

    view = project_status(root)

    assert [entry["label"] for entry in view["orphan_provenance_detail"]] == view["orphan_provenance"]
    assert view["orphan_provenance"] == ["Resource-2", "Resource-10"]


def test_builtin_matched_drafts_are_never_listed(root):
    _write(root / "drafts" / "._stray.md")
    _write(root / "drafts" / "~$lock.docx")
    _write(root / "drafts" / "desktop.ini")
    _write(root / "drafts" / "launch-notes.md")

    assert _rows(root) == [("drafts/launch-notes.md", None, "not indexed (draft)", None)]


def test_builtin_matched_resources_and_collateral_are_never_listed(root):
    _write(root / "resources" / ".DS_Store")
    _write(root / "resources" / "Thumbs.db")
    _write(root / "collateral" / "~$summary.md")
    _write(root / "resources" / "notes.md")

    assert _rows(root) == [("resources/notes.md", None, "not indexed (not committed)", None)]
