"""
Tests for ConversionSupervisor in ragnart/conversion.py (pipeline p3, D88 step 5).

Real spawn children run the fake runners in tests/conversion_fakes.py; no docling model is loaded. An idle fake child
holds about 120 MB resident, so the budgets below leave room for two idle children.
"""

from __future__ import annotations

import logging
import threading
import time

import conversion_fakes
import psutil
import pytest

from ragnart.conversion import ConversionError, ConversionJob, ConversionSupervisor, ResourceFailure

RUNNER = f"{conversion_fakes.__name__}:run_job"
MIB = 1024 * 1024
GIB = 1024 * MIB
TIMEOUT_S = 60.0
SAMPLE_S = 0.05


def _job(command: str) -> ConversionJob:
    return ConversionJob(file_path=command, file_type="pdf", image_description_url=None, where="test")


def _is_live(pid: int) -> bool:
    try:
        process = psutil.Process(pid)
        return process.is_running() and process.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False


def _wait_until(predicate, timeout_s: float = 30.0) -> None:
    deadline = time.monotonic() + timeout_s
    while not predicate():
        if time.monotonic() >= deadline:
            raise AssertionError("condition not reached in time")
        time.sleep(0.02)


@pytest.fixture
def supervisors():
    created: list[ConversionSupervisor] = []

    def factory(*args, **kwargs) -> ConversionSupervisor:
        supervisor = ConversionSupervisor(*args, **kwargs)
        created.append(supervisor)
        return supervisor

    yield factory
    for supervisor in created:
        supervisor.stop()
        for slot in supervisor.slots:
            slot.kill("budget")  # no-op when the child is gone; guarantees no child outlives the test


def test_budget_kill_takes_the_over_budget_slot_and_leaves_the_others_running(supervisors):
    supervisor = supervisors(2, 0.5, TIMEOUT_S, runner_path=RUNNER, sample_interval_s=SAMPLE_S,
                             total_memory_bytes=800 * MIB)
    assert supervisor.budget_bytes == 400 * MIB
    supervisor.start()

    outcome: dict[str, object] = {}

    def hog() -> None:
        try:
            supervisor.run_job(0, _job("alloc_hold:600:30"))
        except ResourceFailure as failure:
            outcome["hog"] = failure

    thread = threading.Thread(target=hog)
    thread.start()
    small = supervisor.run_job(1, _job("ok"), timeout_s=TIMEOUT_S)  # concurrent job on the other slot
    thread.join(TIMEOUT_S)

    assert small.text == "ok"
    failure = outcome.get("hog")
    assert isinstance(failure, ResourceFailure) and failure.kind == "budget"


def test_the_largest_growing_slot_is_the_one_killed(supervisors):
    supervisor = supervisors(2, 0.5, TIMEOUT_S, runner_path=RUNNER, sample_interval_s=SAMPLE_S,
                             total_memory_bytes=800 * MIB)
    supervisor.start()
    outcome: dict[str, object] = {}

    def run(slot_index: int, command: str) -> None:
        try:
            supervisor.run_job(slot_index, _job(command))
            outcome[slot_index] = "ok"
        except ResourceFailure as failure:
            outcome[slot_index] = failure.kind

    # Slot 0 grows first to about 160 MB resident, below budget with the idle slot 1 child (~120 MB).
    first = threading.Thread(target=run, args=(0, "alloc_hold:40:4"))
    first.start()
    _wait_until(lambda: supervisor.slots[0].rss_bytes() >= 150 * MIB)
    # Slot 1 then grows to about 420 MB: the total passes the budget while slot 1 is the largest.
    second = threading.Thread(target=run, args=(1, "alloc_hold:300:30"))
    second.start()
    second.join(TIMEOUT_S)
    assert outcome.get(1) == "budget"
    assert supervisor.slots[1].pid is None

    first.join(TIMEOUT_S)
    assert outcome.get(0) == "ok"


def test_no_kill_under_budget(supervisors, caplog):
    supervisor = supervisors(2, 0.5, TIMEOUT_S, runner_path=RUNNER, sample_interval_s=SAMPLE_S,
                             total_memory_bytes=8 * GIB)
    supervisor.start()
    supervisor.run_job(0, _job("ok"))
    pid = supervisor.slots[0].pid
    caplog.set_level(logging.WARNING, logger="ragnart.conversion")
    supervisor.run_job(0, _job("alloc:50"))
    time.sleep(0.5)  # about ten sampler ticks with the child at its peak
    assert supervisor.slots[0].pid == pid
    assert not [record for record in caplog.records if record.levelno >= logging.WARNING]


def test_stop_leaves_no_child_process_and_is_idempotent(supervisors):
    supervisor = supervisors(2, 0.5, TIMEOUT_S, runner_path=RUNNER, sample_interval_s=SAMPLE_S,
                             total_memory_bytes=8 * GIB)
    with supervisor:
        supervisor.run_job(0, _job("ok"))
        supervisor.run_job(1, _job("ok"))
        slot_pids = [slot.pid for slot in supervisor.slots]
        assert all(pid is not None for pid in slot_pids)
    # multiprocessing's resource tracker is a child too, by design, so the check is on the slots' own children.
    assert not [pid for pid in slot_pids if _is_live(pid)]
    supervisor.stop()
    assert not [pid for pid in slot_pids if _is_live(pid)]


def test_a_sampler_tick_exception_is_logged_and_the_thread_keeps_running(supervisors, caplog):
    supervisor = supervisors(1, 0.5, TIMEOUT_S, runner_path=RUNNER, sample_interval_s=SAMPLE_S,
                             total_memory_bytes=8 * GIB)
    slot = supervisor.slots[0]
    original = slot.rss_bytes
    calls = {"count": 0}

    def flaky_rss() -> int:
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("sampler probe failed")
        return original()

    slot.rss_bytes = flaky_rss  # type: ignore[method-assign]
    caplog.set_level(logging.ERROR, logger="ragnart.conversion")
    supervisor.start()
    _wait_until(lambda: calls["count"] >= 4)
    assert supervisor._thread is not None and supervisor._thread.is_alive()
    assert any(record.levelno == logging.ERROR and record.exc_info for record in caplog.records)


def test_a_conversion_error_passes_through_run_job_unchanged(supervisors):
    supervisor = supervisors(1, 0.5, TIMEOUT_S, runner_path=RUNNER, sample_interval_s=SAMPLE_S,
                             total_memory_bytes=8 * GIB)
    with pytest.raises(ConversionError) as raised:
        supervisor.run_job(0, _job("raise"))
    assert not isinstance(raised.value, ResourceFailure)
    assert raised.value.type_name == "ValueError"
    assert raised.value.message == "boom"
    assert str(raised.value) == "boom"
