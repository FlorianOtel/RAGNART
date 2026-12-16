"""
CLI tests for `ragnart mv`, `ragnart rm` and `ragnart fsck` (D81): the output lines, the exit codes (0, 1 refusal, 3 an
unanswered registry, 75 a held commit lock) and the project-memory hand step. The configuration, the registry and the
registry lookup are replaced here; no live registry is contacted.
"""

from __future__ import annotations

import multiprocessing
import time

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import cli
from ragnart import notebook as notebook_module
from ragnart.lock import EXIT_LOCK_HELD
from ragnart.notebook import acquire_commit_lock, change_origin, commit


@pytest.fixture
def nb(tmp_path, monkeypatch):
    """A committed notebook (one resource, one draft), with the CLI wired to its fake registry, run from its folder."""
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    write_text(notebook.root / "drafts" / "wip.md", "draft\n")
    commit(notebook.root, notebook.registry, notebook.config)
    # The resource records an openable origin (LF-16: a resource with no origin is reported by fsck check 7).
    change_origin(notebook.root, "Resource-1", add="https://example.org/notes", allowed_schemes=frozenset({"https"}))
    monkeypatch.setattr(cli, "load_config", lambda *args: notebook.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: notebook.registry)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(notebook.root))
    return notebook


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _holder_child(project_root: str, ready) -> None:
    acquire_commit_lock(project_root)
    ready.set()
    time.sleep(60)


# ---------------------------------------------------------------------------
# mv
# ---------------------------------------------------------------------------

def test_mv_of_a_file_prints_the_move_then_the_commit_and_exits_0(nb, capsys):
    root = nb.root

    code, out, err = _run(capsys, "mv", str(root / "resources" / "notes.md"), str(root / "resources" / "renamed.md"))

    assert code == cli.EXIT_OK
    lines = out.splitlines()
    assert lines[0] == "moved resources/notes.md -> resources/renamed.md (Resource-1)"
    assert "Resource-1  indexed  resources/renamed.md" in lines
    assert lines[-1].startswith("commit ACME-Q2: indexed 1, refused 0")
    assert err == ""


def test_mv_of_a_file_across_content_folders_is_refused_with_exit_1(nb, capsys):
    root = nb.root

    code, out, err = _run(capsys, "mv", str(root / "resources" / "notes.md"), str(root / "collateral" / "notes.md"))

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "a move between resources/ and collateral/ is not supported" in err
    assert (root / "resources" / "notes.md").is_file()


def test_mv_of_a_file_outside_any_notebook_is_refused_with_exit_1(nb, capsys, tmp_path):
    stray = write_text(tmp_path / "stray.md", "stray\n")

    code, out, err = _run(capsys, "mv", str(stray), str(tmp_path / "moved.md"))

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "not inside a ragnart project" in err
    assert stray.is_file()


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A temporary HOME, so the project-memory check reads only what the test makes (never the operator's ~/.claude)."""
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    return fake_home


def _memory_folder(home, folder) -> None:
    (home / ".claude" / "projects" / notebook_module._claude_project_name(str(folder)) / "memory").mkdir(parents=True)


def test_mv_of_the_notebook_folder_prints_the_move_the_commit_and_the_hand_step(nb, capsys, home):
    root = nb.root
    new_root = root.parent / "ACME-Q2-moved"
    _memory_folder(home, root)

    code, out, err = _run(capsys, "mv", str(root), str(new_root))

    assert code == cli.EXIT_OK
    lines = out.splitlines()
    assert lines[0] == f"moved {root} -> {new_root}"
    assert lines[-1].startswith("  ~/.claude/projects/")
    assert lines[-1].endswith("/memory")
    assert lines[-2] == "project memory: move it by hand (ragnart does not touch ~/.claude):"
    assert any(line.startswith("commit ACME-Q2:") for line in lines)
    assert (new_root / "resources" / "notes.md").is_file()


def test_mv_of_the_notebook_folder_says_when_no_project_memory_was_found(nb, capsys, home):
    root = nb.root
    new_root = root.parent / "ACME-Q2-moved"

    code, out, err = _run(capsys, "mv", str(root), str(new_root))

    assert code == cli.EXIT_OK
    assert out.splitlines()[-1] == f"no project memory found for {root}"


def test_mv_with_name_renames_the_notebook_in_place_and_prints_the_scope_term(nb, capsys, home):
    root = nb.root

    code, out, err = _run(capsys, "mv", str(root), "--name", "ACME-Q3")

    assert code == cli.EXIT_OK
    lines = out.splitlines()
    assert lines[0] == "renamed ACME-Q2 to ACME-Q3"
    assert lines[1] == "scope term: name:ACME-Q3"
    assert any(line.startswith("commit ACME-Q3:") for line in lines)
    assert not any(line.startswith("moved ") for line in lines)
    assert err == ""


def test_mv_with_name_and_a_destination_moves_and_renames_and_prints_the_hand_step(nb, capsys, home):
    root = nb.root
    new_root = root.parent / "ACME-Q3-moved"
    _memory_folder(home, root)

    code, out, err = _run(capsys, "mv", str(root), str(new_root), "--name", "ACME-Q3")

    assert code == cli.EXIT_OK
    lines = out.splitlines()
    assert lines[0] == f"moved {root} -> {new_root}"
    assert lines[1] == "renamed ACME-Q2 to ACME-Q3"
    assert lines[2] == "scope term: name:ACME-Q3"
    assert lines[-2] == "project memory: move it by hand (ragnart does not touch ~/.claude):"
    assert 'name = "ACME-Q3"' in (new_root / ".ragnart" / "project.toml").read_text(encoding="utf-8")


def test_mv_without_a_destination_or_a_name_is_refused_with_exit_1(nb, capsys):
    code, out, err = _run(capsys, "mv", str(nb.root))

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "mv needs <dst>, or --name" in err
    assert nb.root.is_dir()


def test_mv_name_on_a_file_is_refused_with_exit_1_and_moves_nothing(nb, capsys):
    code, out, err = _run(capsys, "mv", str(nb.root / "resources" / "notes.md"), "--name", "ACME-Q3")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "--name is only valid when the source is the notebook folder" in err
    assert (nb.root / "resources" / "notes.md").is_file()


def test_mv_when_the_commit_lock_is_held_exits_75_and_moves_nothing(nb, capsys):
    root = nb.root
    new_root = root.parent / "moved"
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    holder = ctx.Process(target=_holder_child, args=(str(root), ready))
    holder.start()
    try:
        assert ready.wait(timeout=10), "holder child did not take the commit lock in time"

        with pytest.raises(SystemExit) as refused:
            cli.main(["mv", str(root), str(new_root)])

        assert refused.value.code == EXIT_LOCK_HELD
        assert root.is_dir()
        assert not new_root.exists()
    finally:
        holder.terminate()
        holder.join(timeout=10)


# ---------------------------------------------------------------------------
# rm
# ---------------------------------------------------------------------------

def test_rm_of_an_unindexed_file_says_it_was_not_indexed(nb, capsys):
    write_text(nb.root / "resources" / "new.md", "new\n")

    code, out, err = _run(capsys, "rm", "resources/new.md")

    assert code == cli.EXIT_OK
    assert out == "ignored resources/new.md (pattern /new.md in resources/.ragignore); it was not indexed\n"
    assert (nb.root / "resources" / "new.md").is_file()


def test_rm_of_an_indexed_file_names_the_commit_that_removes_it(nb, capsys):
    code, out, err = _run(capsys, "rm", "resources/notes.md")

    assert code == cli.EXIT_OK
    assert out == (
        "ignored resources/notes.md (pattern /notes.md in resources/.ragignore); "
        "run `ragnart commit` to remove it from the index\n"
    )


def test_rm_again_says_the_path_is_already_ignored(nb, capsys):
    _run(capsys, "rm", "resources/notes.md")

    code, out, err = _run(capsys, "rm", "resources/notes.md")

    assert code == cli.EXIT_OK
    assert out == "resources/notes.md is already ignored\n"


def test_rm_outside_the_content_folders_is_refused_with_exit_1(nb, capsys):
    code, out, err = _run(capsys, "rm", "drafts/wip.md")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "is not inside resources/ or collateral/" in err
    assert not (nb.root / "drafts" / ".ragignore").exists()


# ---------------------------------------------------------------------------
# fsck
# ---------------------------------------------------------------------------

def _answer_with(monkeypatch, nb, status: str, reason: str | None = None, count: int | None = 1) -> None:
    project = None
    if status == "ok":
        project = {"id": next(iter(nb.registry.projects)), "name": "ACME-Q2", "path": str(nb.root),
                   "source_id": "nas", "item_count": count}
    located = {"status": status, "reason": reason, "project": project, "registry_name": "home",
               "url": "https://registry.invalid", "local": None}
    monkeypatch.setattr(cli, "_locate_notebook", lambda name, at_registry: located)


def test_fsck_of_a_clean_notebook_prints_the_count_and_exits_0(nb, capsys, monkeypatch):
    _answer_with(monkeypatch, nb, "ok", count=1)

    code, out, err = _run(capsys, "fsck")

    assert code == cli.EXIT_OK
    assert out == "fsck ACME-Q2: 0 finding(s)\n"


def test_fsck_prints_one_line_per_finding_with_its_fix_and_exits_1(nb, capsys, monkeypatch):
    write_text(nb.root / "resources" / "new.md", "new\n")
    _answer_with(monkeypatch, nb, "ok", count=1)

    code, out, err = _run(capsys, "fsck")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == (
        "resources/new.md has no index item (not committed); fix: ragnart commit\n"
        "fsck ACME-Q2: 1 finding(s)\n"
    )


def test_fsck_with_an_unanswered_registry_exits_3(nb, capsys, monkeypatch):
    _answer_with(monkeypatch, nb, "unreachable", reason="connection refused")

    code, out, err = _run(capsys, "fsck")

    assert code == cli.EXIT_SOME_UNANSWERED
    assert out == (
        "registry unreachable: checks 5 and 6 skipped (connection refused); fix: run fsck again\n"
        "fsck ACME-Q2: 1 finding(s)\n"
    )


def test_fsck_outside_a_notebook_is_refused_with_exit_1(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(tmp_path))

    code, out, err = _run(capsys, "fsck")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "not inside a ragnart project" in err


def test_mv_of_a_draft_prints_the_draft_move_with_no_commit_and_exits_0(nb, capsys):
    root = nb.root

    code, out, err = _run(capsys, "mv", str(root / "drafts" / "wip.md"), str(root / "drafts" / "wip-2.md"))

    assert code == cli.EXIT_OK
    assert out == "moved drafts/wip.md -> drafts/wip-2.md (draft)\n"
    assert err == ""
    assert (root / "drafts" / "wip-2.md").is_file()


def test_mv_of_a_draft_into_a_content_folder_is_refused_with_exit_1(nb, capsys):
    root = nb.root

    code, out, err = _run(capsys, "mv", str(root / "drafts" / "wip.md"), str(root / "resources" / "wip.md"))

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "a move between drafts/ and a content folder is not supported" in err
    assert (root / "drafts" / "wip.md").is_file()


# ---------------------------------------------------------------------------
# mv with pending changes outside the move (LF-13, D98)
# ---------------------------------------------------------------------------

def test_mv_refused_for_a_pending_change_prints_the_list_and_exits_1_moving_nothing(nb, capsys):
    root = nb.root
    write_text(root / "resources" / "hand.md", "hand placed\n")

    code, out, err = _run(capsys, "mv", str(root / "resources" / "notes.md"), str(root / "resources" / "renamed.md"))

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert err == (
        "ragnart: refused: 1 uncommitted change(s) outside this move: resources/hand.md; run `ragnart commit` first, "
        "or pass --commit-all; nothing was moved\n"
    )
    assert (root / "resources" / "notes.md").is_file()
    assert not (root / "resources" / "renamed.md").exists()


def test_mv_commit_all_proceeds_and_commits_the_pending_file_with_exit_0(nb, capsys):
    root = nb.root
    write_text(root / "resources" / "hand.md", "hand placed\n")

    code, out, err = _run(
        capsys, "mv", str(root / "resources" / "notes.md"), str(root / "resources" / "renamed.md"), "--commit-all",
    )

    assert code == cli.EXIT_OK
    assert err == ""
    assert "indexed  resources/hand.md" in out
    assert out.splitlines()[0] == "moved resources/notes.md -> resources/renamed.md (Resource-1)"


def test_mv_of_a_folder_refused_for_a_pending_change_exits_1_and_names_the_change(nb, capsys):
    root = nb.root
    (root / "resources" / "notes.md").unlink()

    code, out, err = _run(capsys, "mv", str(root), str(root.parent / "moved"))

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "1 uncommitted change(s) outside this move: resources/notes.md; run `ragnart commit` first" in err
    assert root.is_dir()
    assert not (root.parent / "moved").exists()
