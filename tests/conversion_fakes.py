"""
Runner functions for the conversion child tests (tests/test_conversion_slot.py). Each takes a ConversionJob and reads
job.file_path as a command:

    ok              returns a small ConversionResult
    sleep:<s>       sleeps s seconds, then returns
    alloc:<mb>      allocates and touches mb MiB, keeps it alive in the child, then returns
    alloc_hold:<mb>:<s>  allocates and touches mb MiB, sleeps s seconds, then returns
    raise           raises ValueError("boom")
    memerr          raises MemoryError

This module must not import ragnart.ingest or docling: the spawned children import it on start-up.
"""

from __future__ import annotations

import time

from ragnart.conversion import ConversionJob, ConversionResult, peak_rss_bytes

_HELD: list[bytearray] = []


def _result() -> ConversionResult:
    return ConversionResult(
        text="ok",
        doc_json=None,
        pictures=(),
        picture_count=0,
        breaker_tripped=False,
        peak_rss_bytes=peak_rss_bytes(),
    )


def run_job(job: ConversionJob) -> ConversionResult:
    command = job.file_path
    if command == "ok":
        return _result()
    if command.startswith("sleep:"):
        time.sleep(float(command.split(":", 1)[1]))
        return _result()
    if command.startswith("alloc:"):
        megabytes = int(command.split(":", 1)[1])
        block = bytearray(b"\x01") * (megabytes * 1024 * 1024)  # writes every byte, so the pages are resident
        _HELD.append(block)
        return _result()
    if command.startswith("alloc_hold:"):
        _, megabytes, seconds = command.split(":")
        _HELD.append(bytearray(b"\x01") * (int(megabytes) * 1024 * 1024))
        time.sleep(float(seconds))
        return _result()
    if command == "raise":
        raise ValueError("boom")
    if command == "memerr":
        raise MemoryError()
    if command == "cache_env":
        import os
        raise ValueError(os.environ.get("TORCHINDUCTOR_CACHE_DIR", "unset"))
    if command == "pipeline":
        try:
            raise ValueError("stage boom")
        except ValueError as exc:
            raise RuntimeError("Pipeline StandardPdfPipeline failed") from exc
    if command == "wrapped_memerr":
        try:
            raise MemoryError()
        except MemoryError as exc:
            raise RuntimeError("Pipeline StandardPdfPipeline failed") from exc
    raise AssertionError(f"unknown fake command {command!r}")
