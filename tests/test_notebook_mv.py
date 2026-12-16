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

import httpx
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


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A temporary HOME, so the project-memory check reads a folder the test made, never the operator's ~/.claude."""
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    return fake_home


def _memory_folder(home: Path, folder) -> Path:
    """Make the Claude Code project-memory folder of `folder` under the temporary HOME, and return it."""
    memory = home / ".claude" / "projects" / notebook_module._claude_project_name(str(folder)) / "memory"
    memory.mkdir(parents=True)
    return memory


def _claude_memory_display(folder) -> str:
    return f"~/.claude/projects/{notebook_module._claude_project_name(str(folder))}/memory"


def _refuse_name(notebook, taken: str):
    """Make the fake registry refuse the record when its name is `taken` (the 409 a name another project holds gives)."""
    original = notebook.registry.publish_project

    def publish(project_id, name, path=None, **kwargs):
        if name == taken:
            return {"refused": True, "reason": f"the name {taken!r} is held by another project"}
        return original(project_id, name, path=path, **kwargs)

    notebook.registry.publish_project = publish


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


def test_project_memory_hand_step_names_both_folders_with_every_slash_and_underscore_as_dash(home):
    _memory_folder(home, "/srv/_team/Notes")

    lines = project_memory_hand_step("/srv/_team/Notes", "/srv/Disks/Notes")

    assert lines == [
        "project memory: move it by hand (ragnart does not touch ~/.claude):",
        "  ~/.claude/projects/-srv--team-Notes/memory  ->  ~/.claude/projects/-srv-Disks-Notes/memory",
    ]


def test_project_memory_hand_step_says_none_was_found_when_the_old_memory_folder_is_missing(home):
    assert project_memory_hand_step("/srv/_team/Notes", "/srv/Disks/Notes") == [
        "no project memory found for /srv/_team/Notes",
    ]


def test_the_hand_step_of_a_move_names_the_memory_folder_when_it_exists(home, tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    _memory_folder(home, root)
    new_root = root.parent / "ACME-Q2-moved"

    result = mv(root, notebook.registry, notebook.config, str(root), str(new_root))

    assert result["hand_step"] == [
        "project memory: move it by hand (ragnart does not touch ~/.claude):",
        f"  {_claude_memory_display(root)}  ->  {_claude_memory_display(new_root)}",
    ]


def test_the_hand_step_of_a_move_reports_a_missing_memory_folder(home, tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root

    result = mv(root, notebook.registry, notebook.config, str(root), str(root.parent / "ACME-Q2-moved"))

    assert result["hand_step"] == [f"no project memory found for {root}"]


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


@pytest.mark.parametrize("which", ["exists", "no_parent", "outside_every_crawl_root"])
def test_a_folder_move_refusal_moves_nothing(tmp_path, monkeypatch, which):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    dst = {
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


# ---------------------------------------------------------------------------
# LF-7: rename with --name, and a move into a child of its own path
# ---------------------------------------------------------------------------

def _project_toml(root: Path) -> str:
    return (root / ".ragnart" / "project.toml").read_text(encoding="utf-8")


def test_a_rename_in_place_rewrites_only_the_name_key_and_republishes_the_record(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    project_id = next(iter(notebook.registry.projects))
    before = _project_toml(root)

    result = mv(root, notebook.registry, notebook.config, str(root), str(root), name="ACME-Q3")

    assert result["kind"] == "folder"
    assert result["old"] == result["new"] == str(root)
    assert result["name"] == {"old": "ACME-Q2", "new": "ACME-Q3"}
    assert result["scope_term"] == "name:ACME-Q3"
    assert result["hand_step"] == []
    assert result["commit"]["name"] == "ACME-Q3"
    after = _project_toml(root)
    assert after.replace('name = "ACME-Q3"', 'name = "ACME-Q2"') == before
    assert notebook.registry.projects[project_id] == str(root)


def test_a_rename_with_a_move_changes_the_folder_and_the_name_in_one_commit(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    commit(root, notebook.registry, notebook.config)
    keys_before = set(notebook.registry.held)
    new_root = root.parent / "ACME-Q3-folder"

    result = mv(root, notebook.registry, notebook.config, str(root), str(new_root), name="ACME-Q3")

    assert result["new"] == str(new_root)
    assert result["name"] == {"old": "ACME-Q2", "new": "ACME-Q3"}
    assert not root.exists()
    assert 'name = "ACME-Q3"' in _project_toml(new_root)
    assert set(notebook.registry.held) == keys_before
    assert result["commit"]["name"] == "ACME-Q3"


def test_the_name_is_never_taken_from_the_destination_basename(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    new_root = root.parent / "Renamed-by-folder"

    result = mv(root, notebook.registry, notebook.config, str(root), str(new_root))

    assert result["name"] is None
    assert 'name = "ACME-Q2"' in _project_toml(new_root)


@pytest.mark.parametrize("bad", ["ACME/Q3", "ACME:Q3", "  "])
def test_a_rename_to_an_invalid_name_is_refused_before_anything_moves(tmp_path, monkeypatch, bad):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    new_root = root.parent / "moved"
    before = _project_toml(root)

    with pytest.raises(NotebookError):
        mv(root, notebook.registry, notebook.config, str(root), str(new_root), name=bad)

    assert root.is_dir()
    assert not new_root.exists()
    assert _project_toml(root) == before


def test_name_on_a_file_move_is_refused_and_nothing_moves(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    commit(root, notebook.registry, notebook.config)

    with pytest.raises(NotebookError, match="--name is only valid when the source is the notebook folder"):
        mv(root, notebook.registry, notebook.config, str(root / "resources/notes.md"),
           str(root / "resources/renamed.md"), name="ACME-Q3")

    assert (root / "resources" / "notes.md").is_file()
    assert 'name = "ACME-Q2"' in _project_toml(root)


def test_name_on_a_draft_move_is_refused_and_nothing_moves(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "drafts" / "wip.md", "draft\n")

    with pytest.raises(NotebookError, match="--name is only valid"):
        mv(root, _NoRegistry(), notebook.config, str(root / "drafts/wip.md"),
           str(root / "drafts/other.md"), name="ACME-Q3")

    assert (root / "drafts" / "wip.md").is_file()


def test_a_rename_the_registry_refuses_with_409_restores_the_name_in_place(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    project_id = next(iter(notebook.registry.projects))
    before = _project_toml(root)
    _refuse_name(notebook, "Taken")

    with pytest.raises(NotebookError, match="held by another project"):
        mv(root, notebook.registry, notebook.config, str(root), str(root), name="Taken")

    assert root.is_dir()
    assert _project_toml(root) == before
    assert notebook.registry.projects[project_id] == str(root)


def test_a_rename_with_a_move_the_registry_refuses_undoes_the_move_and_the_name(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    project_id = next(iter(notebook.registry.projects))
    write_text(root / "resources" / "notes.md", "notes\n")
    commit(root, notebook.registry, notebook.config)
    before = _project_toml(root)
    new_root = root.parent / "ACME-Q2-taken"
    _refuse_name(notebook, "Taken")

    with pytest.raises(NotebookError, match="held by another project"):
        mv(root, notebook.registry, notebook.config, str(root), str(new_root), name="Taken")

    assert root.is_dir()
    assert not new_root.exists()
    assert (root / "resources" / "notes.md").is_file()
    assert _project_toml(root) == before
    assert notebook.registry.projects[project_id] == str(root)


def test_a_move_into_a_child_of_its_own_path_is_one_commit_with_the_final_layout(home, tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    commit(root, notebook.registry, notebook.config)
    keys_before = set(notebook.registry.held)
    project_id = next(iter(notebook.registry.projects))
    dst = root / "archive" / "2026" / "ACME-Q2"
    calls = []
    real_commit_locked = notebook_module._commit_locked

    def counting(*args, **kwargs):
        calls.append(1)
        return real_commit_locked(*args, **kwargs)

    monkeypatch.setattr(notebook_module, "_commit_locked", counting)

    result = mv(root, notebook.registry, notebook.config, str(root), str(dst))

    assert len(calls) == 1
    assert result["old"] == str(root)
    assert result["new"] == str(dst)
    assert result["hand_step"] == [f"no project memory found for {root}"]
    assert (dst / "resources" / "notes.md").read_text(encoding="utf-8") == "notes\n"
    assert (dst / ".ragnart" / "project.toml").is_file()
    assert (root / "archive" / "2026").is_dir()
    assert not (root / "resources").exists()
    assert not (root / ".ragnart").exists()
    assert set(notebook.registry.held) == keys_before
    assert notebook.registry.projects[project_id] == str(dst)
    assert [item["path"] for item in read_index(dst)["items"]] == ["resources/notes.md"]
    assert not [p for p in root.parent.iterdir() if p.name.startswith(".ragnart-tmp-")]


def test_a_nested_move_whose_registry_publish_fails_puts_the_folder_back(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    commit(root, notebook.registry, notebook.config)
    before = _project_toml(root)
    dst = root / "archive" / "ACME-Q2"

    def unreachable(*args, **kwargs):
        raise httpx.ConnectError("registry unreachable")

    monkeypatch.setattr(notebook.registry, "publish_project", unreachable)

    with pytest.raises(NotebookError, match="nothing was changed"):
        mv(root, notebook.registry, notebook.config, str(root), str(dst))

    assert (root / "resources" / "notes.md").is_file()
    assert _project_toml(root) == before
    assert not (root / "archive").exists()
    assert not dst.exists()
    assert not [p for p in root.parent.iterdir() if p.name.startswith(".ragnart-tmp-")]


@pytest.mark.parametrize("which", ["file_in_the_way", "exists"])
def test_a_nested_move_refused_before_anything_moves(tmp_path, monkeypatch, which):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    commit(root, notebook.registry, notebook.config)
    if which == "file_in_the_way":
        write_text(root / "archive", "a file\n")
        dst = root / "archive" / "ACME-Q2"
        message = "is not a folder"
    else:
        dst = root / "resources"
        message = "already exists"

    with pytest.raises(NotebookError, match=message):
        mv(root, notebook.registry, notebook.config, str(root), str(dst))

    assert (root / "resources" / "notes.md").is_file()
    assert root.is_dir()


def test_a_move_onto_the_notebook_folder_itself_without_a_name_is_refused(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root

    with pytest.raises(NotebookError, match="is the notebook's own folder"):
        mv(root, notebook.registry, notebook.config, str(root), str(root))

    assert root.is_dir()


def test_a_nested_move_with_a_name_whose_rewrite_fails_after_the_folder_rename_puts_everything_back(
    home, tmp_path, monkeypatch,
):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    commit(root, notebook.registry, notebook.config)
    before = _project_toml(root)
    keys_before = set(notebook.registry.held)
    project_id = next(iter(notebook.registry.projects))
    dst = root / "archive" / "2026" / "ACME-Q3"

    def failing_rewrite(folder, name):
        raise OSError(errno.EIO, "input/output error", str(folder))

    monkeypatch.setattr(notebook_module, "_rewrite_project_name", failing_rewrite)

    with pytest.raises(NotebookError, match="nothing was changed"):
        mv(root, notebook.registry, notebook.config, str(root), str(dst), name="ACME-Q3")

    assert root.is_dir()
    assert (root / "resources" / "notes.md").is_file()
    assert _project_toml(root) == before
    assert 'name = "ACME-Q2"' in _project_toml(root)
    assert not (root / "archive").exists()
    assert not dst.exists()
    assert not [p for p in root.parent.iterdir() if p.name.startswith(".ragnart-tmp-")]
    assert notebook.registry.projects[project_id] == str(root)
    assert set(notebook.registry.held) == keys_before


def test_a_nested_move_whose_parent_creation_fails_partway_puts_the_folder_back(home, tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "notes\n")
    commit(root, notebook.registry, notebook.config)
    before = _project_toml(root)
    keys_before = set(notebook.registry.held)
    dst = root / "a" / "b" / "c" / "ACME-Q2"
    fail_at = root / "a" / "b"
    real_mkdir = os.mkdir

    def mkdir(path, *args, **kwargs):
        if Path(path) == fail_at:
            raise OSError(errno.EACCES, "permission denied", str(path))
        return real_mkdir(path, *args, **kwargs)

    monkeypatch.setattr(notebook_module.os, "mkdir", mkdir)

    with pytest.raises(NotebookError, match="nothing was changed"):
        mv(root, notebook.registry, notebook.config, str(root), str(dst))

    monkeypatch.setattr(notebook_module.os, "mkdir", real_mkdir)
    assert root.is_dir()
    assert (root / "resources" / "notes.md").is_file()
    assert _project_toml(root) == before
    assert not (root / "a").exists()
    assert not dst.exists()
    assert not [p for p in root.parent.iterdir() if p.name.startswith(".ragnart-tmp-")]
    assert set(notebook.registry.held) == keys_before


# ---------------------------------------------------------------------------
# Pending changes outside the move (LF-13, D98)
# ---------------------------------------------------------------------------

def _notebook_with_two_resources(tmp_path, monkeypatch):
    """A committed notebook with resources/notes.md (the move's file) and resources/other.md (the pending one)."""
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    write_text(notebook.root / "resources" / "other.md", "other\n")
    commit(notebook.root, notebook.registry, notebook.config)
    return notebook


def _make_pending(root: Path, kind: str) -> str:
    """Leave one change outside the move (a new, changed or vanished file under resources/); return its path."""
    if kind == "new":
        write_text(root / "resources" / "hand.md", "hand placed\n")
        return "resources/hand.md"
    if kind == "changed":
        write_text(root / "resources" / "other.md", "edited by hand\n")
        return "resources/other.md"
    (root / "resources" / "other.md").unlink()
    return "resources/other.md"


def _move_with(kind: str, notebook, commit_all: bool = False) -> dict:
    """Run the move of `kind` (file, folder or name) on the notebook."""
    root = notebook.root
    if kind == "file":
        return mv(root, notebook.registry, notebook.config, str(root / "resources/notes.md"),
                  str(root / "resources/renamed.md"), commit_all=commit_all)
    if kind == "folder":
        return mv(root, notebook.registry, notebook.config, str(root), str(root.parent / "ACME-Q2-moved"),
                  commit_all=commit_all)
    return mv(root, notebook.registry, notebook.config, str(root), str(root), name="ACME-Q3", commit_all=commit_all)


def _forbid_commits(monkeypatch):
    """Make any commit of this process fail the test, so a refused move is shown to run none."""
    def no_commit(*args, **kwargs):
        raise AssertionError("a commit ran in a refused move")

    monkeypatch.setattr(notebook_module, "commit", no_commit)
    monkeypatch.setattr(notebook_module, "_commit_locked", no_commit)


@pytest.mark.parametrize("kind", ["file", "folder", "name"])
@pytest.mark.parametrize("change", ["new", "changed", "vanished"])
def test_a_move_refuses_while_another_change_is_pending_and_moves_nothing(tmp_path, monkeypatch, kind, change):
    notebook = _notebook_with_two_resources(tmp_path, monkeypatch)
    root = notebook.root
    pending = _make_pending(root, change)
    index_before = read_index(root)
    uploads_before = list(notebook.registry.upserts)
    publishes = []
    original_publish = notebook.registry.publish_project

    def spy_publish(*args, **kwargs):
        publishes.append(args)
        return original_publish(*args, **kwargs)

    notebook.registry.publish_project = spy_publish
    _forbid_commits(monkeypatch)
    project_path_before = dict(notebook.registry.projects)

    with pytest.raises(NotebookError) as refused:
        _move_with(kind, notebook)

    assert str(refused.value) == (
        f"1 uncommitted change(s) outside this move: {pending}; run `ragnart commit` first, "
        "or pass --commit-all; nothing was moved"
    )
    assert (root / "resources" / "notes.md").is_file()
    assert not (root / "resources" / "renamed.md").exists()
    assert root.is_dir()
    assert not (root.parent / "ACME-Q2-moved").exists()
    assert read_index(root) == index_before
    assert notebook.registry.upserts == uploads_before
    assert publishes == []
    assert notebook.registry.projects == project_path_before


def test_the_refusal_lists_every_pending_path_in_order(tmp_path, monkeypatch):
    notebook = _notebook_with_two_resources(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "zeta.md", "z\n")
    write_text(root / "collateral" / "alpha.md", "a\n")
    (root / "resources" / "other.md").unlink()

    with pytest.raises(NotebookError, match=r"^3 uncommitted change\(s\) outside this move: "
                       r"collateral/alpha\.md, resources/other\.md, resources/zeta\.md; "):
        mv(root, notebook.registry, notebook.config, str(root / "resources/notes.md"),
           str(root / "resources/renamed.md"))

    assert (root / "resources" / "notes.md").is_file()


def test_the_move_own_source_and_destination_are_not_pending(tmp_path, monkeypatch):
    notebook = _notebook_with_two_resources(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "edited before the move\n")
    index = read_index(root)

    assert notebook_module._pending_changes(root, index, {"resources/notes.md", "resources/renamed.md"}) == []
    assert notebook_module._pending_changes(root, index, {"resources/renamed.md"}) == ["resources/notes.md"]


def test_a_file_move_of_a_changed_file_proceeds_because_only_its_own_paths_differ(tmp_path, monkeypatch):
    notebook = _notebook_with_two_resources(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "edited before the move\n")

    result = mv(root, notebook.registry, notebook.config, str(root / "resources/notes.md"),
                str(root / "resources/renamed.md"))

    assert result["new"] == "resources/renamed.md"
    assert (root / "resources" / "renamed.md").read_text(encoding="utf-8") == "edited before the move\n"


@pytest.mark.parametrize("kind", ["file", "folder"])
def test_commit_all_lets_the_move_proceed_and_indexes_the_pending_file(tmp_path, monkeypatch, kind):
    notebook = _notebook_with_two_resources(tmp_path, monkeypatch)
    root = notebook.root
    _make_pending(root, "new")

    result = _move_with(kind, notebook, commit_all=True)

    new_root = Path(result["new"]) if kind == "folder" else root
    assert _labels_by_path(new_root)["resources/hand.md"]
    assert _key(notebook, "resources/hand.md") in notebook.registry.held


def test_a_folder_move_with_no_pending_change_commits_publish_only(tmp_path, monkeypatch):
    notebook = _notebook_with_two_resources(tmp_path, monkeypatch)
    uploads_before = list(notebook.registry.upserts)
    onlys = []
    original_commit_locked = notebook_module._commit_locked

    def spy(*args, only=None, **kwargs):
        onlys.append(only)
        return original_commit_locked(*args, only=only, **kwargs)

    monkeypatch.setattr(notebook_module, "_commit_locked", spy)

    result = _move_with("folder", notebook)

    assert onlys == [set()]
    assert notebook.registry.upserts == uploads_before
    assert result["commit"]["files"] == []
    assert result["commit"]["deleted"] == []


def test_a_folder_move_with_commit_all_keeps_the_full_sweep(tmp_path, monkeypatch):
    notebook = _notebook_with_two_resources(tmp_path, monkeypatch)
    onlys = []
    original_commit_locked = notebook_module._commit_locked

    def spy(*args, only=None, **kwargs):
        onlys.append(only)
        return original_commit_locked(*args, only=only, **kwargs)

    monkeypatch.setattr(notebook_module, "_commit_locked", spy)

    _move_with("folder", notebook, commit_all=True)

    assert onlys == [None]


def test_a_rename_in_place_with_no_pending_change_makes_no_submissions(tmp_path, monkeypatch):
    notebook = _notebook_with_two_resources(tmp_path, monkeypatch)
    uploads_before = list(notebook.registry.upserts)

    result = _move_with("name", notebook)

    assert notebook.registry.upserts == uploads_before
    assert result["commit"]["files"] == []
