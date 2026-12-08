"""
Tests for project-marker discovery in scan_nfs_roots (ragnart/scanner.py).

A directory holding `.ragnart/project.toml` is a ragnart project. These tests run the
real scanner over a small NFS-shaped tree in tmp_path, with a real StateDB on a
temporary SQLite file. No live NFS, Qdrant or OpenCode is contacted: the config has no
opencode or claude_chats section.
"""

from __future__ import annotations

import logging
import os

import pytest

from conftest import copy_test_catalogue
from ragnart.scanner import scan_nfs_roots
from ragnart.state import StateDB

INCLUDE = [".md", ".txt"]
OWNER = "tester"

VALID_MARKER = 'name = "Acme"\nid = "acme-uuid"\nkind = "customer"\n'
MALFORMED_MARKER = 'name = "Broken"\nid = \n'  # not valid TOML


def _write(path, text: str = "") -> None:
    """Create a file, and its parent directories, with the given text."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _config(root) -> dict:
    """A config with one user root, the way ragnart.yaml lays it out."""
    return {
        "sources": copy_test_catalogue(),
        "rag": {"scanner": {"include_extensions": list(INCLUDE)}},
        "users": {"tester@example.com": {"owner": OWNER, "nfs_roots": [str(root)]}},
    }


def _scan(tmp_path, root):
    """Run the real scanner over root. Return (result, admitted absolute paths)."""
    state_db = StateDB(str(tmp_path / "state" / "rag_state.db"))
    try:
        result = scan_nfs_roots(state_db, _config(root), user_filter=OWNER)
        admitted = {row["file_path"] for row in state_db._conn.execute("SELECT file_path FROM ingestion_queue")}
    finally:
        state_db.close()
    return result, admitted


def _scan_with(tmp_path, root, *, seed=None, registered=None):
    """
    Run the real scanner over root, after an optional seed(state_db) and with the given
    registered projects. Return (result, admitted absolute paths).
    """
    state_db = StateDB(str(tmp_path / "state" / "rag_state.db"))
    try:
        if seed is not None:
            seed(state_db)
        result = scan_nfs_roots(
            state_db, _config(root), user_filter=OWNER, registered_projects=registered,
        )
        admitted = {row["file_path"] for row in state_db._conn.execute("SELECT file_path FROM ingestion_queue")}
    finally:
        state_db.close()
    return result, admitted


# ----------------------------------------------------------------------------
# Discovery
# ----------------------------------------------------------------------------


def test_valid_marker_is_returned_with_its_fields(tmp_path) -> None:
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), VALID_MARKER)

    result, _admitted = _scan(tmp_path, root)

    assert result["project_markers"] == [
        {
            "path": str(project),
            "owner": OWNER,
            "name": "Acme",
            "id": "acme-uuid",
            "inherit_access": True,
            "mode": None,
            # The init fields are absent from this marker, so the parser returns None for each.
            "format": None,
            "grounding": None,
            "capture": None,
            "scope": None,
            "inbox_expiry_days": None,
            "tags": {"kind": "customer"},
        }
    ]


def test_files_directly_in_a_taken_project_folder_are_not_scanned(tmp_path) -> None:
    # A taken project folder is not crawled (docs/RAGNART-design.md §1.2 D): nothing in it becomes
    # a global item, its direct files included. The folder is still reported as a project.
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(project / "notes.md"), "the project notes")

    result, admitted = _scan(tmp_path, root)

    assert str(project / "notes.md") not in admitted
    assert [marker["path"] for marker in result["project_markers"]] == [str(project)]


def test_subfolders_of_a_taken_project_folder_are_not_walked(tmp_path) -> None:
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(project / "resources" / "report.md"), "managed material")

    _result, admitted = _scan(tmp_path, root)

    assert str(project / "resources" / "report.md") not in admitted


def test_ragnart_directory_is_never_walked_as_content(tmp_path) -> None:
    # notes.md inside .ragnart has an included extension, so it would be admitted if the
    # walk entered the marker directory. It must not be.
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(project / ".ragnart" / "notes.md"), "configuration, not content")

    _result, admitted = _scan(tmp_path, root)

    assert str(project / ".ragnart" / "notes.md") not in admitted


def test_root_directory_can_itself_be_a_marked_project(tmp_path) -> None:
    root = tmp_path / "nas"
    _write(str(root / ".ragnart" / "project.toml"), VALID_MARKER)

    result, _admitted = _scan(tmp_path, root)

    assert [marker["path"] for marker in result["project_markers"]] == [str(root)]


def test_unregistered_marker_below_a_taken_project_is_not_walked(tmp_path) -> None:
    # The outer folder is taken, so the walk never enters it, and an unregistered inner marker is not
    # found. A registered inner project is found by the direct check (see the registered-project tests).
    root = tmp_path / "nas"
    _write(str(root / "outer" / ".ragnart" / "project.toml"), 'name = "Outer"\nid = "outer-id"\n')
    _write(str(root / "outer" / "inner" / ".ragnart" / "project.toml"), 'name = "Inner"\nid = "inner-id"\n')

    result, _admitted = _scan(tmp_path, root)

    assert [marker["path"] for marker in result["project_markers"]] == [str(root / "outer")]


def test_directory_without_a_marker_yields_no_marker(tmp_path) -> None:
    root = tmp_path / "nas"
    _write(str(root / "plain" / "doc.md"), "no marker here")

    result, _admitted = _scan(tmp_path, root)

    assert result["project_markers"] == []


# ----------------------------------------------------------------------------
# Failure handling
# ----------------------------------------------------------------------------


def test_malformed_marker_is_logged_and_excluded_but_files_are_still_scanned(tmp_path, caplog) -> None:
    root = tmp_path / "nas"
    broken = root / "broken"
    _write(str(broken / ".ragnart" / "project.toml"), MALFORMED_MARKER)
    _write(str(broken / "doc.md"), "ordinary document")

    with caplog.at_level(logging.ERROR, logger="ragnart.projects"):
        result, admitted = _scan(tmp_path, root)

    assert result["project_markers"] == []
    assert any(
        record.levelno == logging.ERROR and str(broken / ".ragnart" / "project.toml") in record.getMessage()
        for record in caplog.records
    )
    # A bad marker keeps the directory outside the project model, but not outside the crawl.
    assert str(broken / "doc.md") in admitted


def test_marker_in_directory_excluded_by_ragignore_is_skipped(tmp_path) -> None:
    root = tmp_path / "nas"
    _write(str(root / ".ragignore"), "skipme/\n")
    _write(str(root / "skipme" / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(root / "kept" / ".ragnart" / "project.toml"), 'name = "Kept"\nid = "kept-id"\n')

    result, _admitted = _scan(tmp_path, root)

    paths = [marker["path"] for marker in result["project_markers"]]
    assert paths == [str(root / "kept")]


def test_marker_below_an_excluded_parent_is_not_found(tmp_path) -> None:
    # An excluded parent is never entered, so no marker below it can be found, even
    # when the marker directory is not itself named by a rule.
    root = tmp_path / "nas"
    _write(str(root / ".ragignore"), "archive/\n")
    _write(str(root / "archive" / "old" / ".ragnart" / "project.toml"), 'name = "Old"\nid = "old-id"\n')

    result, _admitted = _scan(tmp_path, root)

    assert result["project_markers"] == []


# ----------------------------------------------------------------------------
# Unknown marker over indexed global items (design §4.5, D41)
# ----------------------------------------------------------------------------


def test_unknown_marker_over_indexed_global_items_is_refused_and_walked(tmp_path, caplog) -> None:
    root = tmp_path / "nas"
    folder = root / "archive"
    _write(str(folder / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(folder / "old.md"), "indexed before the marker appeared")
    _write(str(folder / "sub" / "deep.md"), "walked as ordinary content")
    indexed = str(folder / "old.md")

    def seed(state_db: StateDB) -> None:
        # The file was indexed as a global item before the marker appeared.
        state_db.discover_or_update(indexed, OWNER, os.path.getmtime(indexed), origin_path=indexed)
        state_db.mark_completed(indexed, chunk_count=1)

    with caplog.at_level(logging.ERROR, logger="ragnart.scanner"):
        result, admitted = _scan_with(tmp_path, root, seed=seed)

    # Refused: no marker, and the folder is walked as if the marker were absent.
    assert result["project_markers"] == []
    assert indexed in admitted
    assert str(folder / "sub" / "deep.md") in admitted
    assert any(
        record.levelno == logging.ERROR
        and str(folder / ".ragnart" / "project.toml") in record.getMessage()
        and "acme-uuid" in record.getMessage()
        for record in caplog.records
    )


def test_unknown_marker_in_a_folder_without_indexed_items_is_a_new_project(tmp_path) -> None:
    # The same folder with nothing indexed under it: the marker is taken as a new project.
    root = tmp_path / "nas"
    folder = root / "archive"
    _write(str(folder / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(folder / "old.md"), "not indexed")

    result, admitted = _scan_with(tmp_path, root)

    assert [marker["id"] for marker in result["project_markers"]] == ["acme-uuid"]
    assert str(folder / "old.md") not in admitted


def test_registered_marker_over_indexed_global_items_is_still_taken(tmp_path) -> None:
    # The refusal applies to unknown ids only: a registered project is taken whatever is indexed under it.
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(project / "old.md"), "indexed before registration")
    indexed = str(project / "old.md")

    def seed(state_db: StateDB) -> None:
        state_db.discover_or_update(indexed, OWNER, os.path.getmtime(indexed), origin_path=indexed)
        state_db.mark_completed(indexed, chunk_count=1)

    result, _admitted = _scan_with(
        tmp_path, root, seed=seed, registered={"acme-uuid": (str(project), OWNER)},
    )

    assert [marker["id"] for marker in result["project_markers"]] == ["acme-uuid"]


# ----------------------------------------------------------------------------
# Registered projects (the store, passed in by the caller)
# ----------------------------------------------------------------------------


def test_registered_project_is_taken_and_its_folder_is_not_crawled(tmp_path) -> None:
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(project / "resources" / "report.md"), "managed material")

    result, admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(project), OWNER)})

    assert [marker["id"] for marker in result["project_markers"]] == ["acme-uuid"]
    assert str(project / "resources" / "report.md") not in admitted


def test_registered_project_outside_the_crawl_roots_is_found_by_direct_check(tmp_path) -> None:
    # The registered folder is not under the crawl root, so the walk never reaches its marker.
    root = tmp_path / "nas"
    _write(str(root / "inside.md"), "a crawled file")
    outside = tmp_path / "elsewhere" / "acme"
    _write(str(outside / ".ragnart" / "project.toml"), VALID_MARKER)

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(outside), OWNER)})

    assert [(m["id"], m["path"], m["owner"]) for m in result["project_markers"]] == [
        ("acme-uuid", str(outside), OWNER),
    ]


def test_registered_project_found_by_the_walk_is_not_added_twice(tmp_path) -> None:
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), VALID_MARKER)

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(project), OWNER)})

    assert len(result["project_markers"]) == 1


def test_registered_project_whose_marker_is_gone_is_not_returned(tmp_path) -> None:
    # No marker at the registered path: nothing is returned, so the planner sees the project as removed.
    root = tmp_path / "nas"
    _write(str(root / "inside.md"), "a crawled file")
    gone = tmp_path / "elsewhere" / "acme"
    os.makedirs(gone)

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(gone), OWNER)})

    assert result["project_markers"] == []


def test_registered_path_carrying_another_id_is_not_returned(tmp_path) -> None:
    # The registered id is not in the marker found there, so that marker is not this project.
    root = tmp_path / "nas"
    _write(str(root / "inside.md"), "a crawled file")
    outside = tmp_path / "elsewhere" / "acme"
    _write(str(outside / ".ragnart" / "project.toml"), 'name = "Other"\nid = "other-uuid"\n')

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(outside), OWNER)})

    assert result["project_markers"] == []


def test_registered_nested_project_below_a_taken_project_is_found_by_direct_check(tmp_path) -> None:
    # The outer project is taken and not entered by the walk. The registered inner project is read directly.
    root = tmp_path / "nas"
    _write(str(root / "outer" / ".ragnart" / "project.toml"), 'name = "Outer"\nid = "outer-id"\n')
    _write(str(root / "outer" / "inner" / ".ragnart" / "project.toml"), 'name = "Inner"\nid = "inner-id"\n')

    result, _admitted = _scan_with(
        tmp_path, root, registered={"inner-id": (str(root / "outer" / "inner"), OWNER)},
    )

    paths = {marker["path"] for marker in result["project_markers"]}
    assert paths == {str(root / "outer"), str(root / "outer" / "inner")}


# ----------------------------------------------------------------------------
# Copies and moves of a registered project (docs/RAGNART-design.md §4.5, "Copies")
# ----------------------------------------------------------------------------


def test_copy_of_a_registered_project_is_logged_not_published_and_pruned(tmp_path, caplog) -> None:
    # The registered folder still carries the id, so the folder beside it is a copy.
    root = tmp_path / "nas"
    original = root / "acme"
    copy = root / "acme-copy"
    _write(str(original / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(copy / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(copy / "notes.md"), "a copied file")

    with caplog.at_level(logging.ERROR, logger="ragnart.scanner"):
        result, admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(original), OWNER)})

    # Only the registered project is published: the copy is not.
    assert [(marker["id"], marker["path"]) for marker in result["project_markers"]] == [
        ("acme-uuid", str(original)),
    ]
    # The copy is pruned: its file does not enter the index as a global item.
    assert str(copy / "notes.md") not in admitted
    # One ERROR names the copy's marker, the registered path and the id.
    errors = [record.getMessage() for record in caplog.records if record.levelno == logging.ERROR]
    copy_errors = [
        message for message in errors
        if str(copy / ".ragnart" / "project.toml") in message
        and str(original / ".ragnart" / "project.toml") in message
        and "acme-uuid" in message
    ]
    assert len(copy_errors) == 1


def test_copy_outside_the_crawl_roots_leaves_the_registered_project_found_by_direct_check(tmp_path) -> None:
    # The registered folder is outside the crawl roots, so only the direct check can find it.
    # The copy is inside the root and must not be published, nor stand in for the registered project.
    root = tmp_path / "nas"
    copy = root / "acme-copy"
    original = tmp_path / "elsewhere" / "acme"
    _write(str(original / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(copy / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(copy / "notes.md"), "a copied file")

    result, admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(original), OWNER)})

    assert [(marker["id"], marker["path"]) for marker in result["project_markers"]] == [
        ("acme-uuid", str(original)),
    ]
    assert str(copy / "notes.md") not in admitted


def test_move_of_a_registered_project_is_taken_at_the_new_path(tmp_path) -> None:
    # The registered path no longer carries the marker, so the project moved here.
    root = tmp_path / "nas"
    moved = root / "acme-moved"
    old = tmp_path / "elsewhere" / "acme"
    _write(str(moved / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(moved / "notes.md"), "managed material after the move")

    result, admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(old), OWNER)})

    # The marker is published with the new path, once, and the folder is not crawled.
    assert [(marker["id"], marker["path"]) for marker in result["project_markers"]] == [
        ("acme-uuid", str(moved)),
    ]
    assert str(moved / "notes.md") not in admitted


def test_move_is_taken_when_the_old_path_carries_another_id(tmp_path) -> None:
    # A marker with another id at the registered path is not this project, so the move is taken.
    root = tmp_path / "nas"
    moved = root / "acme-moved"
    old = tmp_path / "elsewhere" / "acme"
    _write(str(moved / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(old / ".ragnart" / "project.toml"), 'name = "Other"\nid = "other-uuid"\n')

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(old), OWNER)})

    # The moved project is taken at its new path. The other id at the old path is neither registered
    # nor inside the crawl roots, so it is not published.
    assert [(marker["id"], marker["path"]) for marker in result["project_markers"]] == [
        ("acme-uuid", str(moved)),
    ]


def test_registered_project_at_its_registered_path_is_unchanged_and_logs_no_error(tmp_path, caplog) -> None:
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), VALID_MARKER)

    with caplog.at_level(logging.ERROR, logger="ragnart.scanner"):
        result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(project), OWNER)})

    assert [(marker["id"], marker["path"]) for marker in result["project_markers"]] == [
        ("acme-uuid", str(project)),
    ]
    assert not [record for record in caplog.records if record.levelno == logging.ERROR]


# ----------------------------------------------------------------------------
# Marker guards: malformed or unreadable versus missing (docs/RAGNART-design.md §4.5, "Marker guards")
# ----------------------------------------------------------------------------


def test_registered_project_with_a_malformed_marker_is_reported_malformed_not_missing(tmp_path) -> None:
    # Outside the crawl roots, so only the direct check reads it. Malformed: kept, not returned.
    root = tmp_path / "nas"
    _write(str(root / "inside.md"), "a crawled file")
    outside = tmp_path / "elsewhere" / "acme"
    _write(str(outside / ".ragnart" / "project.toml"), MALFORMED_MARKER)

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(outside), OWNER)})

    assert result["project_markers"] == []
    assert result["malformed_registered_ids"] == {"acme-uuid"}


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root reads a mode-0 file anyway")
def test_registered_project_with_an_unreadable_marker_is_reported_malformed(tmp_path, caplog) -> None:
    root = tmp_path / "nas"
    _write(str(root / "inside.md"), "a crawled file")
    outside = tmp_path / "elsewhere" / "acme"
    marker = outside / ".ragnart" / "project.toml"
    _write(str(marker), VALID_MARKER)
    os.chmod(str(marker), 0)
    try:
        with caplog.at_level(logging.ERROR, logger="ragnart.scanner"):
            result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(outside), OWNER)})
    finally:
        os.chmod(str(marker), 0o644)

    assert result["project_markers"] == []
    assert result["malformed_registered_ids"] == {"acme-uuid"}
    assert "cannot be read" in caplog.text


def test_registered_project_whose_marker_is_missing_is_not_malformed(tmp_path) -> None:
    # No marker file at all: missing (the planner tombstones it), not malformed (the planner keeps nothing new).
    root = tmp_path / "nas"
    _write(str(root / "inside.md"), "a crawled file")
    gone = tmp_path / "elsewhere" / "acme"
    os.makedirs(gone)

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(gone), OWNER)})

    assert result["project_markers"] == []
    assert result["malformed_registered_ids"] == set()


def test_registered_path_carrying_another_id_is_missing_not_malformed(tmp_path) -> None:
    root = tmp_path / "nas"
    _write(str(root / "inside.md"), "a crawled file")
    outside = tmp_path / "elsewhere" / "acme"
    _write(str(outside / ".ragnart" / "project.toml"), 'name = "Other"\nid = "other-uuid"\n')

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(outside), OWNER)})

    assert result["malformed_registered_ids"] == set()


def test_malformed_marker_of_an_unregistered_folder_is_ignored_and_not_reported(tmp_path) -> None:
    root = tmp_path / "nas"
    _write(str(root / "broken" / ".ragnart" / "project.toml"), MALFORMED_MARKER)
    _write(str(root / "broken" / "notes.md"), "ordinary content")

    result, admitted = _scan_with(tmp_path, root)

    assert result["malformed_registered_ids"] == set()
    assert str(root / "broken" / "notes.md") in admitted


def test_registered_folder_with_a_malformed_marker_inside_the_crawl_is_not_crawled(tmp_path) -> None:
    # The registered folder is walked, its marker is malformed: its files must not become global items.
    root = tmp_path / "nas"
    project = root / "acme"
    _write(str(project / ".ragnart" / "project.toml"), MALFORMED_MARKER)
    _write(str(project / "notes.md"), "managed material")
    _write(str(project / "sub" / "deep.md"), "managed material")

    result, admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(project), OWNER)})

    assert result["project_markers"] == []
    assert result["malformed_registered_ids"] == {"acme-uuid"}
    assert str(project / "notes.md") not in admitted
    assert str(project / "sub" / "deep.md") not in admitted


@pytest.mark.parametrize("registered_name, copy_name", [("alpha", "zeta"), ("zeta", "alpha")])
def test_registered_path_wins_a_duplicated_id_whatever_the_walk_order(tmp_path, registered_name, copy_name) -> None:
    # The copy sorts before or after the registered folder; the registered path keeps the id both ways.
    root = tmp_path / "nas"
    registered_path = root / registered_name
    copy = root / copy_name
    _write(str(registered_path / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(copy / ".ragnart" / "project.toml"), VALID_MARKER)

    result, _admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(registered_path), OWNER)})

    assert [(m["id"], m["path"]) for m in result["project_markers"]] == [("acme-uuid", str(registered_path))]
    assert result["malformed_registered_ids"] == set()


def test_copy_is_not_taken_as_a_move_while_the_registered_marker_is_unreadable(tmp_path, caplog) -> None:
    # The registered marker is malformed, so it cannot show the project has moved: the copy is not taken.
    root = tmp_path / "nas"
    registered_path = root / "acme"
    copy = root / "acme-moved"
    _write(str(registered_path / ".ragnart" / "project.toml"), MALFORMED_MARKER)
    _write(str(copy / ".ragnart" / "project.toml"), VALID_MARKER)
    _write(str(copy / "notes.md"), "managed material")

    with caplog.at_level(logging.ERROR, logger="ragnart.scanner"):
        result, admitted = _scan_with(tmp_path, root, registered={"acme-uuid": (str(registered_path), OWNER)})

    assert result["project_markers"] == []
    assert result["malformed_registered_ids"] == {"acme-uuid"}
    assert str(copy / "notes.md") not in admitted
    assert "cannot be read" in caplog.text
