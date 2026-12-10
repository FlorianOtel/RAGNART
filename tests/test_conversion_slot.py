"""
Tests for ChildSlot in ragnart/conversion.py (pipeline p3, D88 step 4).

Real spawn children run the fake runners in tests/conversion_fakes.py; no docling model is loaded.
"""

from __future__ import annotations

import os
import threading

import conversion_fakes
import pytest

from ragnart.conversion import ChildSlot, ConversionError, ConversionJob, ResourceFailure

RUNNER = f"{conversion_fakes.__name__}:run_job"
MIB = 1024 * 1024
TIMEOUT_S = 60.0


def _job(command: str, page_range: tuple[int, int] | None = None) -> ConversionJob:
    return ConversionJob(
        file_path=command, file_type="pdf", image_description_url=None, where="test", page_range=page_range,
    )


@pytest.fixture
def make_slot():
    slots: list[ChildSlot] = []

    def factory(budget_bytes: int | None = None) -> ChildSlot:
        slot = ChildSlot(0, RUNNER, budget_bytes=budget_bytes)
        slots.append(slot)
        return slot

    yield factory
    for slot in slots:
        slot.close()
        slot.kill("budget")  # no-op when the child is already gone; guarantees no child outlives the test


def test_a_slot_does_not_start_a_child_until_a_job_needs_one(make_slot):
    slot = make_slot()
    assert slot.pid is None
    assert slot.rss_bytes() == 0
    assert slot._ctx.get_start_method() == "spawn"


def test_ok_round_trip_runs_in_a_child_and_reuses_it(make_slot):
    slot = make_slot()
    result = slot.run_job(_job("ok"), TIMEOUT_S)
    assert result.text == "ok"
    assert result.doc_json is None
    first_pid = slot.pid
    assert first_pid is not None and first_pid != os.getpid()

    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid == first_pid


def test_ordinary_exception_becomes_conversion_error_and_keeps_the_child(make_slot):
    slot = make_slot()
    slot.run_job(_job("ok"), TIMEOUT_S)
    pid = slot.pid

    with pytest.raises(ConversionError) as info:
        slot.run_job(_job("raise"), TIMEOUT_S)
    assert info.value.type_name == "ValueError"
    assert str(info.value) == "boom"
    assert slot.pid == pid


def test_memory_error_is_a_memory_failure_and_replaces_the_child(make_slot):
    slot = make_slot()
    slot.run_job(_job("ok"), TIMEOUT_S)
    pid = slot.pid

    with pytest.raises(ResourceFailure) as info:
        slot.run_job(_job("memerr"), TIMEOUT_S)
    assert info.value.kind == "memory"
    assert slot.pid is None

    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is not None and slot.pid != pid


def test_timeout_kills_the_child_and_the_next_job_gets_a_new_one(make_slot):
    slot = make_slot()
    slot.run_job(_job("ok"), TIMEOUT_S)
    pid = slot.pid

    with pytest.raises(ResourceFailure) as info:
        slot.run_job(_job("sleep:30"), timeout_s=1.0)
    assert info.value.kind == "timeout"
    assert slot.pid is None

    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is not None and slot.pid != pid


def test_external_budget_kill_from_another_thread_is_a_budget_failure(make_slot):
    slot = make_slot()
    slot.run_job(_job("ok"), TIMEOUT_S)
    pid = slot.pid

    killer = threading.Timer(0.5, slot.kill, args=("budget",))
    killer.start()
    try:
        with pytest.raises(ResourceFailure) as info:
            slot.run_job(_job("sleep:30"), TIMEOUT_S)
    finally:
        killer.join()
    assert info.value.kind == "budget"
    assert slot.pid is None

    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is not None and slot.pid != pid


def test_budget_kill_between_child_lookup_and_reset_is_still_a_budget_failure(make_slot):
    # Deterministic version of the gap: the kill runs right after run_job obtained its child, before run_job clears
    # the recorded kill state. The reason belongs to that child, so the death must be reported as "budget".
    slot = make_slot()
    slot.run_job(_job("ok"), TIMEOUT_S)
    original = slot._current_child

    def kill_right_after_lookup():
        child = original()
        slot.kill("budget")
        return child

    slot._current_child = kill_right_after_lookup
    with pytest.raises(ResourceFailure) as info:
        slot.run_job(_job("ok"), TIMEOUT_S)
    assert info.value.kind == "budget"
    assert slot.pid is None

    slot._current_child = original
    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is not None


def test_window_job_replaces_the_child_afterwards(make_slot):
    slot = make_slot()
    result = slot.run_job(_job("ok", page_range=(1, 2)), TIMEOUT_S)
    assert result.text == "ok"
    assert slot.pid is None

    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is not None


def test_growth_past_twice_the_warm_size_recycles_the_child(make_slot):
    slot = make_slot()
    slot.run_job(_job("ok"), TIMEOUT_S)
    pid = slot.pid
    warm = slot.rss_bytes()
    assert warm > 0

    slot.run_job(_job("alloc:300"), TIMEOUT_S)
    assert slot.pid is None
    assert warm < 300 * MIB  # the growth is what triggers the recycle, not the warm size

    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is not None and slot.pid != pid


def test_small_jobs_keep_a_warm_child_when_the_budget_is_large(make_slot):
    slot = make_slot(budget_bytes=100 * 1024 * MIB)
    slot.run_job(_job("ok"), TIMEOUT_S)
    pid = slot.pid
    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid == pid


def test_a_tiny_budget_recycles_through_the_quarter_budget_part(make_slot):
    slot = make_slot(budget_bytes=1 * MIB)  # 25% of 1 MiB is far below any child's resident size
    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is None

    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is None
