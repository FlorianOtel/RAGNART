"""
Tests for how a failed conversion is described and classed (D88 follow-up): the root cause behind docling's wrapper
error, a wrapped memory error, docling's "Pipeline ... failed" retried once in a fresh child and then an ordinary failure (never split for), a
compile cache per child, and, in the intake, an empty error message and a transient error that requeues the request once.

Child-slot tests run real spawn children with the fake runners in tests/conversion_fakes.py; no docling model loads.
"""

from __future__ import annotations

import conversion_fakes
import httpx
import pytest

from ragnart import conversion, intake_worker
from ragnart.conversion import (
    ChildSlot,
    ConversionJob,
    ConversionResult,
    ResourceFailure,
    convert_item,
    describe_failure,
    is_pipeline_failure,
)

RUNNER = f"{conversion_fakes.__name__}:run_job"
TIMEOUT_S = 60.0


def _wrapped(outer: BaseException, inner: BaseException) -> BaseException:
    try:
        try:
            raise inner
        except BaseException as exc:
            raise outer from exc
    except BaseException as caught:
        return caught


# --- describe_failure ----------------------------------------------------------------------------------------------

def test_a_plain_error_keeps_its_type_and_message():
    assert describe_failure(ValueError("boom")) == ("ValueError", "boom", False)


def test_an_empty_message_is_replaced_by_the_type_name():
    assert describe_failure(TimeoutError()) == ("TimeoutError", "TimeoutError", False)


def test_docling_wrapper_carries_its_root_cause():
    exc = _wrapped(RuntimeError("Pipeline StandardPdfPipeline failed"), ValueError("stage boom"))
    type_name, message, is_memory = describe_failure(exc)
    assert type_name == "RuntimeError"
    assert message == "Pipeline StandardPdfPipeline failed; cause: ValueError: stage boom"
    assert is_memory is False


def test_a_wrapped_memory_error_is_a_memory_failure():
    exc = _wrapped(RuntimeError("Pipeline StandardPdfPipeline failed"), MemoryError())
    assert describe_failure(exc)[2] is True


def test_an_allocator_message_is_a_memory_failure():
    exc = RuntimeError("[enforce fail at alloc_cpu.cpp:118] DefaultCPUAllocator: can't allocate memory: you tried ...")
    assert describe_failure(exc)[2] is True


def test_is_pipeline_failure_matches_only_docling_wrapper():
    assert is_pipeline_failure("RuntimeError", "Pipeline StandardPdfPipeline failed")
    assert is_pipeline_failure("RuntimeError", "Pipeline SimplePipeline failed; cause: KeyError: 'x'")
    assert not is_pipeline_failure("ValueError", "Pipeline StandardPdfPipeline failed")
    assert not is_pipeline_failure("RuntimeError", "something else failed")


# --- the child slot ------------------------------------------------------------------------------------------------

def _job(command: str, page_range: tuple[int, int] | None = None) -> ConversionJob:
    return ConversionJob(
        file_path=command, file_type="pdf", image_description_url=None, where="test", page_range=page_range,
    )


@pytest.fixture
def slot():
    created = ChildSlot(0, RUNNER)
    yield created
    created.close()
    created.kill("budget")


def test_docling_pipeline_failure_is_a_resource_failure_and_replaces_the_child(slot):
    slot.run_job(_job("ok"), TIMEOUT_S)
    pid = slot.pid
    with pytest.raises(ResourceFailure) as info:
        slot.run_job(_job("pipeline"), TIMEOUT_S)
    assert info.value.kind == "pipeline"
    assert slot.pid is None
    slot.run_job(_job("ok"), TIMEOUT_S)
    assert slot.pid is not None and slot.pid != pid


def test_a_memory_error_wrapped_by_docling_is_a_memory_failure(slot):
    with pytest.raises(ResourceFailure) as info:
        slot.run_job(_job("wrapped_memerr"), TIMEOUT_S)
    assert info.value.kind == "memory"


# --- convert_item --------------------------------------------------------------------------------------------------

class _ScriptedSupervisor:
    def __init__(self, script) -> None:
        self.script = script
        self.ranges: list = []

    def run_job(self, slot_index, job, timeout_s=None):
        self.ranges.append(job.page_range)
        return self.script(job)


def _window_result() -> ConversionResult:
    return ConversionResult(
        text=None, doc_json="doc", pictures=(), picture_count=0, breaker_tripped=False, peak_rss_bytes=1,
    )


def _item(supervisor):
    return convert_item(
        supervisor, 0, file_path="f.pdf", file_type="pdf", key="k", size_bytes=1,
        image_description_url=None, where="k", split_min_pages=2,
    )


def test_a_pipeline_failure_is_retried_once_and_a_success_is_kept(monkeypatch):
    calls = []

    def script(job):
        calls.append(job.page_range)
        if len(calls) == 1:
            raise ResourceFailure("pipeline", detail="Pipeline StandardPdfPipeline failed; cause: ImportError: x")
        return ConversionResult(
            text="whole", doc_json=None, pictures=(), picture_count=0, breaker_tripped=False, peak_rss_bytes=1,
        )

    parsed = _item(_ScriptedSupervisor(script))
    assert parsed.text == "whole"
    assert calls == [None, None]


def test_a_pipeline_failure_twice_fails_the_item_with_its_cause_and_does_not_split(monkeypatch):
    monkeypatch.setattr(conversion, "page_count", lambda path, file_type: 40)

    def script(job):
        raise ResourceFailure("pipeline", detail="Pipeline StandardPdfPipeline failed; cause: ImportError: x.so")

    supervisor = _ScriptedSupervisor(script)
    with pytest.raises(conversion.ConversionError) as info:
        _item(supervisor)
    assert "docling pipeline failed twice" in str(info.value)
    assert "ImportError: x.so" in str(info.value)
    assert supervisor.ranges == [None, None]


def test_a_pipeline_failure_twice_on_a_window_fails_the_item_and_keeps_the_window(monkeypatch):
    monkeypatch.setattr(conversion, "page_count", lambda path, file_type: 40)

    def script(job):
        if job.page_range is None:
            raise ResourceFailure("budget")
        if job.page_range == (21, 40):
            raise ResourceFailure("pipeline", detail="Pipeline StandardPdfPipeline failed")
        return _window_result()

    supervisor = _ScriptedSupervisor(script)
    with pytest.raises(conversion.ConversionError):
        _item(supervisor)
    assert supervisor.ranges == [None, (1, 20), (21, 40), (21, 40)]


def test_each_child_gets_its_own_compile_cache_removed_on_retire(slot):
    import os

    with pytest.raises(conversion.ConversionError) as first:
        slot.run_job(_job("cache_env"), TIMEOUT_S)
    cache = str(first.value)
    assert "ragnart-compile-cache-0-" in cache
    assert os.path.isdir(os.path.dirname(cache))
    slot.run_job(_job("ok", page_range=(1, 2)), TIMEOUT_S)  # a window job retires the child afterwards
    assert not os.path.exists(os.path.dirname(cache))
    with pytest.raises(conversion.ConversionError) as second:
        slot.run_job(_job("cache_env"), TIMEOUT_S)
    assert os.path.dirname(str(second.value)) != os.path.dirname(cache)


# --- the intake ----------------------------------------------------------------------------------------------------

def test_error_text_names_the_type_when_the_message_is_empty():
    assert intake_worker._error_text(httpx.ReadTimeout("")) == "ReadTimeout"
    assert intake_worker._error_text(ValueError("bad")) == "bad"


def test_timeouts_and_dropped_connections_are_transient():
    assert intake_worker._is_transient(httpx.ReadTimeout(""))
    assert intake_worker._is_transient(httpx.ConnectError("refused"))
    assert intake_worker._is_transient(_wrapped(RuntimeError("embedding failed"), httpx.ReadTimeout("")))
    assert intake_worker._is_transient(RuntimeError("Unexpected Response: 408 (Request Timeout)"))
    assert not intake_worker._is_transient(ValueError("bad pdf"))


def test_requeue_puts_the_row_back_and_counts_it(tmp_path):
    from ragnart.store import StoreDB

    store = StoreDB(str(tmp_path / "store.db"))
    conn = store._conn
    conn.execute(
        "INSERT INTO intake (id, source_id, kind, key, status, created_at, updated_at) "
        "VALUES ('r1', 'nas', 'upsert', '/a.pdf', 'processing', '2026-01-01', '2026-01-01')"
    )
    conn.commit()
    store.requeue_intake("r1", error="requeued after a transient error: ReadTimeout")
    status, count, error = conn.execute(
        "SELECT status, interrupted_count, error FROM intake WHERE id = 'r1'"
    ).fetchone()
    assert (status, count) == ("received", 1)
    assert error.startswith("requeued after a transient error")
