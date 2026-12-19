"""
Tests for the commit generation and the coalescing of an add with the commit after it (design §10.6 R4, R5): the
generation in index.json, the lock wait of lock.acquire_or_wait, and _commit_or_wait's three outcomes (run, covered,
exit 75).

Contention is tested with a forked child that holds the commit lock, because POSIX record locks belong to a process.
The registry is the FakeRegistry of notebook_fakes; no live registry is contacted.
"""

from __future__ import annotations

import json
import multiprocessing
import os
import time

import pytest

from notebook_fakes import PROJECT_NAME, make_notebook, write_text
from ragnart import lock, notebook
from ragnart.lock import EXIT_LOCK_HELD
from ragnart.notebook import (
    _read_marker_or_none,
    acquire_commit_lock,
    add,
    commit,
    commit_lock_path,
    generation_of,
    read_index,
)


def _holder_child(lock_path: str, hold_s: float, ready) -> None:
    """Child process body: take the lock, announce it, hold it for hold_s seconds (or until terminated) and exit."""
    lock.acquire_or_exit(lock_path)
    ready.set()
    time.sleep(hold_s)


def _hold_lock(root, hold_s: float):
    """Start a child that holds the notebook's commit lock for hold_s seconds; return it once it holds the lock."""
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    child = ctx.Process(target=_holder_child, args=(commit_lock_path(root), hold_s, ready))
    child.start()
    assert ready.wait(timeout=10), "holder child did not take the commit lock in time"
    return child


def _generation_on_disk(root) -> int:
    return json.loads((root / ".ragnart" / "index.json").read_text(encoding="utf-8")).get("generation", 0)


@pytest.fixture
def nb(tmp_path, monkeypatch):
    return make_notebook(tmp_path, monkeypatch)


def _place(nb, name: str = "a.md", text: str = "alpha\n") -> None:
    """Place a new file as an add does, without a commit: the file is pending in the index, generation unchanged."""
    source = write_text(nb.downloads / name, text)
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)


# ---------------------------------------------------------------------------
# The generation (R4)
# ---------------------------------------------------------------------------

def test_an_index_without_a_generation_reads_as_zero(nb):
    index = read_index(nb.root)

    assert "generation" not in index
    assert generation_of(index) == 0


def test_a_commit_bumps_and_persists_the_generation(nb):
    _place(nb)
    assert _generation_on_disk(nb.root) == 0

    commit(nb.root, nb.registry, nb.config)
    assert _generation_on_disk(nb.root) == 1
    assert generation_of(read_index(nb.root)) == 1

    commit(nb.root, nb.registry, nb.config)
    assert _generation_on_disk(nb.root) == 2


def test_an_add_without_a_commit_leaves_the_generation_alone(nb):
    _place(nb)
    _place(nb, "b.md", "beta\n")

    assert _generation_on_disk(nb.root) == 0


def test_an_add_records_the_generation_it_placed_under_and_passes_it_on(nb, monkeypatch):
    seen = []
    original = notebook._commit_or_wait

    def spy(root, registry_client, config, marker, since_generation, placed, timeout_s=None, config_dir=None):
        seen.append((since_generation, list(placed)))
        return original(root, registry_client, config, marker, since_generation, placed, timeout_s)

    monkeypatch.setattr(notebook, "_commit_or_wait", spy)
    source = write_text(nb.downloads / "a.md", "alpha\n")

    add([str(source)], nb.root, nb.registry, nb.config)

    assert seen == [(0, ["Resource-1"])]
    assert _generation_on_disk(nb.root) == 1


# ---------------------------------------------------------------------------
# A newer generation covers the add: no second commit (R4)
# ---------------------------------------------------------------------------

def test_an_add_covered_by_a_newer_generation_runs_no_second_commit(nb, monkeypatch):
    _place(nb)
    commit(nb.root, nb.registry, nb.config)  # the commit that started after the placement
    commit_calls = []
    original_locked = notebook._commit_locked

    def spy(*args, **kwargs):
        commit_calls.append(args)
        return original_locked(*args, **kwargs)

    monkeypatch.setattr(notebook, "_commit_locked", spy)
    marker = _read_marker_or_none(nb.root)

    result = notebook._commit_or_wait(nb.root, nb.registry, nb.config, marker, 0, ["Resource-1"])

    assert commit_calls == []
    assert _generation_on_disk(nb.root) == 1
    assert [(row["label"], row["outcome"]) for row in result["files"]] == [("Resource-1", "indexed")]
    assert result["counts"]["indexed"] == 1
    assert result["name"] == PROJECT_NAME


def test_a_covered_add_reports_the_final_row_of_each_placed_label(nb):
    _place(nb, "a.md", "alpha\n")
    _place(nb, "b.md", "beta\n")
    commit(nb.root, nb.registry, nb.config)
    marker = _read_marker_or_none(nb.root)

    result = notebook._commit_or_wait(nb.root, nb.registry, nb.config, marker, 0, ["Resource-2", "Resource-1"])

    assert [row["label"] for row in result["files"]] == ["Resource-1", "Resource-2"]
    assert all(row["outcome"] == "indexed" for row in result["files"])


def test_a_covered_add_waits_for_the_covering_commit_to_release_the_lock(nb):
    _place(nb)
    commit(nb.root, nb.registry, nb.config)
    child = _hold_lock(nb.root, hold_s=0.8)
    marker = _read_marker_or_none(nb.root)
    started = time.monotonic()
    try:
        result = notebook._commit_or_wait(nb.root, nb.registry, nb.config, marker, 0, ["Resource-1"], timeout_s=10)
    finally:
        child.join(timeout=10)

    assert time.monotonic() - started >= 0.5
    assert result["files"][0]["outcome"] == "indexed"


# ---------------------------------------------------------------------------
# No newer generation: run the commit, or exit 75 naming the holder (R5)
# ---------------------------------------------------------------------------

def test_an_add_waits_for_a_released_lock_and_then_commits(nb):
    _place(nb)
    child = _hold_lock(nb.root, hold_s=0.6)
    marker = _read_marker_or_none(nb.root)
    try:
        result = notebook._commit_or_wait(nb.root, nb.registry, nb.config, marker, 0, ["Resource-1"], timeout_s=10)
    finally:
        child.join(timeout=10)

    assert _generation_on_disk(nb.root) == 1
    assert result["files"][0]["outcome"] == "indexed"
    assert len(nb.registry.upserts) == 1


def test_a_stuck_commit_lock_past_the_timeout_exits_75_naming_the_holder(nb, monkeypatch, capsys):
    _place(nb)
    monkeypatch.setattr(notebook, "COALESCE_TIMEOUT_S", 0.3)
    child = _hold_lock(nb.root, hold_s=30)
    marker = _read_marker_or_none(nb.root)
    started = time.monotonic()
    try:
        with pytest.raises(SystemExit) as refused:
            notebook._commit_or_wait(nb.root, nb.registry, nb.config, marker, 0, ["Resource-1"])
    finally:
        child.terminate()
        child.join(timeout=10)

    assert refused.value.code == EXIT_LOCK_HELD
    assert time.monotonic() - started < 10
    err = capsys.readouterr().err
    assert "another writer holds the ingestion lock" in err
    assert f"pid {child.pid} on " in err
    assert _generation_on_disk(nb.root) == 0
    assert nb.registry.upserts == []


def test_a_covered_add_whose_covering_lock_stays_held_exits_75(nb, monkeypatch, capsys):
    _place(nb)
    commit(nb.root, nb.registry, nb.config)
    child = _hold_lock(nb.root, hold_s=30)
    marker = _read_marker_or_none(nb.root)
    try:
        with pytest.raises(SystemExit) as refused:
            notebook._commit_or_wait(nb.root, nb.registry, nb.config, marker, 0, ["Resource-1"], timeout_s=0.3)
    finally:
        child.terminate()
        child.join(timeout=10)

    assert refused.value.code == EXIT_LOCK_HELD
    assert f"pid {child.pid} on " in capsys.readouterr().err


def test_the_commit_command_still_exits_75_at_once_when_the_lock_is_held(nb):
    _place(nb)
    child = _hold_lock(nb.root, hold_s=30)
    try:
        with pytest.raises(SystemExit) as refused:
            commit(nb.root, nb.registry, nb.config)
    finally:
        child.terminate()
        child.join(timeout=10)

    assert refused.value.code == EXIT_LOCK_HELD


# ---------------------------------------------------------------------------
# lock.acquire_or_wait (R4)
# ---------------------------------------------------------------------------

def test_acquire_or_wait_takes_a_free_lock_and_writes_the_holder_line(tmp_path, monkeypatch):
    monkeypatch.delenv(lock.ENV_HOLDERS, raising=False)
    path = str(tmp_path / "free.lock")

    fd = lock.acquire_or_wait(path, timeout_s=0.1)

    assert isinstance(fd, int)
    assert (tmp_path / "free.lock").read_text(encoding="utf-8").startswith(f"pid {os.getpid()} on ")
    os.close(fd)


def test_acquire_or_wait_gives_none_after_its_timeout_when_the_lock_is_held(tmp_path, monkeypatch):
    monkeypatch.delenv(lock.ENV_HOLDERS, raising=False)
    path = tmp_path / "held.lock"
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()

    def hold(lock_path, ready_event):
        lock.acquire_or_exit(lock_path)
        ready_event.set()
        time.sleep(30)

    child = ctx.Process(target=hold, args=(str(path), ready))
    child.start()
    try:
        assert ready.wait(timeout=10)
        started = time.monotonic()

        assert lock.acquire_or_wait(str(path), timeout_s=0.3, poll_s=0.1) is None
        assert time.monotonic() - started < 5
        assert lock.held_by_ancestor(str(path)) is False
    finally:
        child.terminate()
        child.join(timeout=10)


def test_acquire_commit_lock_is_still_fail_fast(tmp_path, monkeypatch):
    # The existing contract: acquire_commit_lock (acquire_or_exit) never waits.
    monkeypatch.delenv(lock.ENV_HOLDERS, raising=False)
    root = tmp_path / "ACME-Q2"
    (root / ".ragnart").mkdir(parents=True)
    assert isinstance(acquire_commit_lock(root), int)
