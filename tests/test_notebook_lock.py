"""
Tests for ragnart/notebook.py acquire_commit_lock (C.4): the notebook's commit lock, fail-fast with exit 75.

The lock file lives under pytest's tmp_path. Contention is tested with a forked child that holds the lock, because
POSIX record locks belong to a process: a second acquire in the same process would succeed. No registrar is contacted.
"""

from __future__ import annotations

import multiprocessing
import os
import time

import pytest

from ragnart.lock import ENV_HOLDERS, EXIT_LOCK_HELD
from ragnart.notebook import acquire_commit_lock, commit_lock_path


def _holder_child(project_root: str, ready) -> None:
    """Child process body: take the notebook's commit lock, announce it, and keep holding it until terminated."""
    acquire_commit_lock(project_root)
    ready.set()
    time.sleep(60)


@pytest.fixture
def notebook_root(tmp_path, monkeypatch):
    """A notebook folder with .ragnart/, and no ragnart run wrapper in the environment."""
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    root = tmp_path / "ACME-Q2"
    (root / ".ragnart").mkdir(parents=True)
    return root


def test_the_commit_lock_file_is_in_the_marker_folder(notebook_root):
    assert commit_lock_path(notebook_root) == str(notebook_root / ".ragnart" / "commit.lock")


def test_an_uncontended_commit_lock_is_taken_and_names_this_process(notebook_root):
    fd = acquire_commit_lock(notebook_root)

    assert isinstance(fd, int)
    holder = (notebook_root / ".ragnart" / "commit.lock").read_text(encoding="utf-8")
    assert holder.startswith(f"pid {os.getpid()} on ")


def test_a_second_holder_exits_75_and_names_the_first(notebook_root, capsys):
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    child = ctx.Process(target=_holder_child, args=(str(notebook_root), ready))
    child.start()
    try:
        assert ready.wait(timeout=10), "holder child did not take the commit lock in time"

        with pytest.raises(SystemExit) as refused:
            acquire_commit_lock(notebook_root)

        assert refused.value.code == EXIT_LOCK_HELD
        err = capsys.readouterr().err
        assert "another writer holds the ingestion lock" in err
        assert f"pid {child.pid} on " in err
    finally:
        child.terminate()
        child.join(timeout=10)


def test_the_commit_lock_is_released_when_the_holder_exits(notebook_root):
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    child = ctx.Process(target=_holder_child, args=(str(notebook_root), ready))
    child.start()
    assert ready.wait(timeout=10), "holder child did not take the commit lock in time"
    child.terminate()
    child.join(timeout=10)

    # The kernel releases a dead process's record locks, so a later commit gets the lock at once.
    assert isinstance(acquire_commit_lock(notebook_root), int)
