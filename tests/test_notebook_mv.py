"""
Tests for `ragnart mv` (ragnart/notebook.py mv, D81).

A file moves inside its content folder and keeps its label through the commit (the registry gets it under its new key,
the old key is deleted). The notebook folder moves on the same filesystem and is committed at its new place: the record
is republished there with move=True, the keys are unchanged, and .claude/ travels with it. A cross-filesystem move
(EXDEV) is refused, and a commit lock held by another process is refused before anything moves (exit 75). The registry
is notebook_fakes.FakeRegistry; no live registry is contacted.
"""

from __future__ import annotations

import errno
import multiprocessing
import os
import time
from pathlib import Path

import pytest

import ragnart.notebook as notebook_module
from notebook_fakes import make_notebook, write_text
from ragnart.lock import EXIT_LOCK_HELD
from ragnart.notebook import (
    NotebookError,
    acquire_commit_lock,
    commit,
    mv,
    project_memory_hand_step,
    read_index,
)


def _key(notebook, rel: str) -> str:
    project_id = next(iter(notebook.registry.projects))
    return f"ragnart://{project_id}/{rel}"


def _labels_by_path(root: Path) -> dict[str, str]:
    return {item["path"]: item["label"] for item in read_index(root)["items"]}


def _holder_child(project_root: str, ready) -> None:
    """Child process body: take the notebook's commit lock, announce it, and keep holding it until terminated."""
    acquire_commit_lock(project_root)
    ready.set()
    time.sleep(60)


def test_a_file_move_keeps_its_label_through_the_commit(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "the same bytes\n")
    commit(root, notebook.registry, notebook.config)
    counter_before = read_index(root)["next"]["Resource"]

    result = mv(root, notebook.registry, notebook.config, str(root / "resources/notes.md"),
                str(root / "resources/renamed.md"))

    assert result["kind"] == "file"
    assert result["old"] == "resources/notes.md"
    assert result["new"] == "resources/renamed.md"
    assert result["label"] == "Resource-1"
    assert _labels_by_path(root) == {"resources/renamed.md": "Resource-1"}
    assert read_index(root)["next"]["Resource"] == counter_before
    assert _key(notebook, "resources/renamed.md") in notebook.registry.held
    assert _key(notebook, "resources/notes.md") not in notebook.registry.held
    assert [(row["label"], row["path"]) for row in result["commit"]["files"]] == [
        ("Resource-1", "resources/renamed.md"),
    ]


def test_a_file_moved_into_an_existing_folder_keeps_its_name(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    write_text(root / "resources" / "sub" / "other.md", "other\n")
    commit(root, notebook.registry, notebook.config)

    result = mv(root, notebook.registry, notebook.config, str(root / "resources/notes.md"),
                str(root / "resources/sub"))

    assert result["new"] == "resources/sub/notes.md"
    assert _labels_by_path(root)["resources/sub/notes.md"] == "Resource-1"


@pytest.mark.parametrize(
    "src_rel, dst_rel, message",
    [
        ("resources/notes.md", "resources/other.md", "already exists"),
        ("resources/notes.md", "collateral/notes.md", "a move between resources/ and collateral/ is not supported"),
        ("resources/sub", "resources/sub2", "is not a file"),
        ("resources/notes.md", "resources/missing/notes.md", "does not exist"),
        ("resources/notes.md", "drafts/notes.md", "is not inside resources/"),
    ],
)
def test_a_file_move_refusal_moves_nothing(tmp_path, monkeypatch, src_rel, dst_rel, message):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    write_text(root / "resources" / "other.md", "other\n")
    write_text(root / "resources" / "sub" / "a.md", "a\n")
    write_text(root / "drafts" / "wip.md", "draft\n")
    commit(root, notebook.registry, notebook.config)
    uploads_before = list(notebook.registry.upserts)
    index_before = read_index(root)

    with pytest.raises(NotebookError, match=message):
        mv(root, notebook.registry, notebook.config, str(root / src_rel), str(root / dst_rel))

    assert (root / src_rel).exists()
    assert read_index(root) == index_before
    assert notebook.registry.upserts == uploads_before


def test_a_folder_move_republishes_the_record_at_the_new_path_with_the_same_keys(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    write_text(root / ".claude" / "settings.local.json", "{}\n")
    commit(root, notebook.registry, notebook.config)
    keys_before = set(notebook.registry.held)
    new_root = root.parent / "ACME-Q2-moved"

    result = mv(root, notebook.registry, notebook.config, str(root), str(new_root))

    assert result["kind"] == "folder"
    assert result["old"] == str(root)
    assert result["new"] == str(new_root)
    assert not root.exists()
    assert (new_root / "resources" / "notes.md").read_text(encoding="utf-8") == "notes\n"
    assert (new_root / ".claude" / "settings.local.json").is_file()
    assert notebook.registry.projects[next(iter(notebook.registry.projects))] == str(new_root)
    assert set(notebook.registry.held) == keys_before
    assert result["commit"]["deleted"] == []
    assert [item["path"] for item in read_index(new_root)["items"]] == ["resources/notes.md"]


def test_the_folder_move_result_carries_the_project_memory_hand_step(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    new_root = root.parent / "moved"

    result = mv(root, notebook.registry, notebook.config, str(root), str(new_root))

    assert result["hand_step"] == project_memory_hand_step(str(root), str(new_root))


def test_project_memory_hand_step_names_both_folders_with_every_slash_and_underscore_as_dash():
    lines = project_memory_hand_step("/srv/_team/Notes", "/srv/Disks/Notes")

    assert lines == [
        "project memory: if this notebook has Claude Code project memory, move it by hand "
        "(ragnart does not touch ~/.claude):",
        "  ~/.claude/projects/-srv--team-Notes/memory  ->  ~/.claude/projects/-srv-Disks-Notes/memory",
    ]


def test_a_folder_move_across_filesystems_is_refused_and_nothing_moves(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    new_root = root.parent / "elsewhere"
    real_rename = os.rename

    def cross_device(src, dst, *args, **kwargs):
        if str(src) == str(root):
            raise OSError(errno.EXDEV, "Cross-device link", str(src))
        return real_rename(src, dst, *args, **kwargs)

    monkeypatch.setattr(notebook_module.os, "rename", cross_device)

    with pytest.raises(NotebookError, match="cross-filesystem moves are not supported \\(NB-13\\)"):
        mv(root, notebook.registry, notebook.config, str(root), str(new_root))

    assert root.is_dir()
    assert not new_root.exists()


@pytest.mark.parametrize("which", ["into_itself", "exists", "no_parent", "outside_every_crawl_root"])
def test_a_folder_move_refusal_moves_nothing(tmp_path, monkeypatch, which):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    dst = {
        "into_itself": root / "inside",
        "exists": root.parent / "taken",
        "no_parent": root.parent / "missing" / "new",
        "outside_every_crawl_root": tmp_path / "elsewhere" / "ACME-Q2",
    }[which]
    if which == "exists":
        dst.mkdir()
    if which == "outside_every_crawl_root":
        dst.parent.mkdir()

    with pytest.raises(NotebookError):
        mv(root, notebook.registry, notebook.config, str(root), str(dst))

    assert root.is_dir()
    assert (root / ".ragnart" / "project.toml").is_file()


def test_a_folder_move_that_finds_the_commit_lock_held_exits_75_before_anything_moves(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    new_root = root.parent / "moved"
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    holder = ctx.Process(target=_holder_child, args=(str(root), ready))
    holder.start()
    try:
        assert ready.wait(timeout=10), "holder child did not take the commit lock in time"

        with pytest.raises(SystemExit) as refused:
            mv(root, notebook.registry, notebook.config, str(root), str(new_root))

        assert refused.value.code == EXIT_LOCK_HELD
        assert root.is_dir()
        assert not new_root.exists()
    finally:
        holder.terminate()
        holder.join(timeout=10)


class _NoRegistry:
    """Stands in for the registry client of a move that must make no registry call: any use of it fails the test."""

    def __getattr__(self, name):
        raise AssertionError(f"a draft move called the registry ({name})")


DRAFT_MODIFIED = "2026-12-13T08:30:00+00:00"


def test_a_local_draft_is_renamed_within_drafts_with_no_registry_call_and_no_commit(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "drafts" / "notes.md", "draft\n")

    def no_commit(*args, **kwargs):
        raise AssertionError("a draft move committed")

    monkeypatch.setattr(notebook_module, "commit", no_commit)
    result = mv(root, _NoRegistry(), notebook.config, str(root / "drafts/notes.md"), str(root / "drafts/renamed.md"))

    assert result == {"kind": "draft", "old": "drafts/notes.md", "new": "drafts/renamed.md"}
    assert not (root / "drafts" / "notes.md").exists()
    assert (root / "drafts" / "renamed.md").read_text(encoding="utf-8") == "draft\n"
    assert read_index(root)["drafts"] == {}


def test_a_url_draft_rename_rekeys_its_target_time_record_with_its_fields(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "drafts" / "remote.url", "[InternetShortcut]\nURL=https://public.example/doc\n")
    notebook_module.observe(root, "drafts/remote.url", DRAFT_MODIFIED, "cTag-9")
    before = read_index(root)["drafts"]["drafts/remote.url"]

    result = mv(root, _NoRegistry(), notebook.config, str(root / "drafts/remote.url"),
                str(root / "drafts/remote-renamed.url"))

    assert result["kind"] == "draft"
    index = read_index(root)
    assert "drafts/remote.url" not in index["drafts"]
    assert index["drafts"]["drafts/remote-renamed.url"] == before
    assert (root / "drafts" / "remote-renamed.url").is_file()


def test_a_draft_move_into_a_content_folder_is_refused_and_nothing_moves(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "drafts" / "notes.md", "draft\n")

    with pytest.raises(NotebookError, match="a move between drafts/ and a content folder is not supported"):
        mv(root, _NoRegistry(), notebook.config, str(root / "drafts/notes.md"), str(root / "resources/notes.md"))
    assert (root / "drafts" / "notes.md").is_file()
    assert not (root / "resources" / "notes.md").exists()


def test_a_draft_move_onto_an_existing_path_is_refused(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "drafts" / "a.md", "a\n")
    write_text(root / "drafts" / "b.md", "b\n")

    with pytest.raises(NotebookError, match="already exists"):
        mv(root, _NoRegistry(), notebook.config, str(root / "drafts/a.md"), str(root / "drafts/b.md"))
    assert (root / "drafts" / "a.md").read_text(encoding="utf-8") == "a\n"
