"""
Tests for the client side of the copy guard (ragnart/notebook.py _publish_record_for_commit and _resolve_copy_refusal):
a commit, add or promote run from a copy of a notebook folder is refused with the registered path named, and nothing
is submitted; a notebook that really moved, or whose original marker now holds another id, is republished at its new
path with move=True and commits.

The registry is a FakeRegistry: it keeps the registered path of each project (`projects`) and refuses a publish at
another path unless move is set, as the ingestion API does. No live registry is contacted. Placeholders only: the
notebook is ACME-Q2, the copy and the moved folder are ACME-Q2-copy and ACME-Q2-moved.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart.notebook import NotebookError, commit, promote
from ragnart.notebook import add as add_resources
from ragnart.projects import parse_project_toml

DRAFT = "# Launch notes\n\nTides per the tables.\n"
DRAFT_PATH = "drafts/launch-notes.md"


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.add_resource("a.md", "alpha\n")
    return notebook


def _project_id(root: Path) -> str:
    return parse_project_toml(str(root / ".ragnart" / "project.toml"))["id"]


def _copy_of(nb: Notebook, name: str) -> Path:
    """A plain copy of the notebook folder, as `cp -r` makes it: the same marker, index and files, at another path."""
    copy_root = nb.root.parent / name
    shutil.copytree(nb.root, copy_root)
    return copy_root


def test_commit_in_a_copy_of_the_notebook_is_refused_and_nothing_is_submitted(nb):
    copy_root = _copy_of(nb, "ACME-Q2-copy")
    uploads_before = list(nb.registry.upserts)

    with pytest.raises(NotebookError) as refused:
        commit(copy_root, nb.registry, nb.config)

    message = str(refused.value)
    assert f"{copy_root} is a copy of the notebook registered at {nb.root}" in message
    assert "nothing was committed" in message
    assert "ragnart init" in message
    assert nb.registry.upserts == uploads_before
    assert nb.registry.projects[_project_id(nb.root)] == str(nb.root)


def test_add_via_commit_in_a_copy_is_also_refused(nb):
    copy_root = _copy_of(nb, "ACME-Q2-copy")
    source = write_text(nb.downloads / "notes.md", "hello\n")
    uploads_before = list(nb.registry.upserts)

    with pytest.raises(NotebookError, match="is a copy of the notebook registered at"):
        add_resources([str(source)], copy_root, nb.registry, nb.config)

    assert nb.registry.upserts == uploads_before


def test_promote_in_a_copy_is_refused(nb):
    copy_root = _copy_of(nb, "ACME-Q2-copy")
    write_text(copy_root / DRAFT_PATH, DRAFT)
    uploads_before = list(nb.registry.upserts)

    with pytest.raises(NotebookError, match="is a copy of the notebook registered at"):
        promote(copy_root, str(copy_root / DRAFT_PATH), nb.registry, nb.config)

    assert nb.registry.upserts == uploads_before
    assert not (copy_root / "collateral" / "launch-notes.md").exists()


def test_commit_after_the_original_folder_is_moved_republishes_at_the_new_path(nb):
    original = nb.root
    moved_root = original.parent / "ACME-Q2-moved"
    shutil.move(str(original), str(moved_root))

    result = commit(moved_root, nb.registry, nb.config)

    assert not result.get("refused")
    assert nb.registry.projects[_project_id(moved_root)] == str(moved_root)


def test_commit_after_the_original_marker_now_holds_another_id_republishes_at_the_new_path(nb):
    copy_root = _copy_of(nb, "ACME-Q2-copy")
    project_id = _project_id(nb.root)
    original_marker = nb.root / ".ragnart" / "project.toml"
    original_marker.write_text(
        original_marker.read_text(encoding="utf-8").replace(f'id = "{project_id}"', 'id = "zorblax-2"'),
        encoding="utf-8",
    )

    result = commit(copy_root, nb.registry, nb.config)

    assert not result.get("refused")
    assert nb.registry.projects[project_id] == str(copy_root)


def test_commit_through_a_symlink_to_the_registered_folder_is_not_refused(nb):
    """The same folder under another spelling (a symlink) is the notebook itself: the commit goes through and the record takes the symlink's spelling."""
    link_root = nb.root.parent / "ACME-Q2-link"
    link_root.symlink_to(nb.root, target_is_directory=True)

    result = commit(link_root, nb.registry, nb.config)

    assert not result.get("refused")
    assert nb.registry.projects[_project_id(nb.root)] == str(link_root)
