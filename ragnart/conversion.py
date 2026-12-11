"""
The conversion job that runs inside a big-file child process (pipeline p3, D88).

What runs where: a conversion job is one unit of work for the ingest pipeline. A small item is one whole-document job
and its result is the Markdown text and the pictures, exactly as ingest._parse_document gives them. A big pdf or pptx
is split into page windows; each window is one job, and its result is an image-free DoclingDocument serialised as
JSON, with its pictures. The windows are joined in the parent by join_windows, which exports the joined document to
Markdown once. This module holds the job, the result, the join and the child slot that runs jobs in a spawned child process
(ChildSlot). A conversion never runs in the parent: docling keeps its memory after a document, so the parent holds no
docling memory and a child is recycled after a job above a threshold, and always after a split window or a resource
failure. The slot does not decide which items are big: the supervisor and the wiring into ingest_content come in later
steps of D88. The child that runs these jobs must be able to import ragnart.ingest, and ragnart.ingest imports this
module only from its own functions (lazily), so that neither import is circular.

Both the job and the result are plain frozen dataclasses so that they can cross a process boundary.
"""

from __future__ import annotations

import importlib
import logging
import multiprocessing
import os
import re
import resource
import shutil
import sys
import tempfile
import threading
import time
import traceback
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import psutil
from docling_core.types.doc import DoclingDocument

from .schema import UNPROCESSABLE_PREFIX

if TYPE_CHECKING:
    from .ingest import PictureRecord

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ConversionJob:
    """
    One conversion request. page_range None is a whole-document job (any type _parse_document handles); a (first, last)
    page range makes a window job (pdf or pptx only).

    breaker_tripped: the item's vision-model breaker state going into this window (window jobs only).
    picture_offset: the number of pictures in the earlier windows of the item, so that this window numbers its pictures
    from there (window jobs only).
    """

    file_path: str
    file_type: str
    image_description_url: str | None
    where: str
    page_range: tuple[int, int] | None = None
    breaker_tripped: bool = False
    picture_offset: int = 0


@dataclass(frozen=True)
class ConversionResult:
    """
    What a job returns. Whole-document jobs set text; window jobs set doc_json (an image-free DoclingDocument) and
    picture_count, the number of pictures the window's document holds, which is the next window's picture_offset base.
    peak_rss_bytes is the peak resident set size of the process that ran the job.
    origin_uri, origin_title and origin_at are set by a whole-document job of a .url item (ParsedDocument, D89).
    """

    text: str | None
    doc_json: str | None
    pictures: tuple[PictureRecord, ...]
    picture_count: int
    breaker_tripped: bool
    peak_rss_bytes: int
    origin_uri: str | None = None
    origin_title: str | None = None
    origin_at: str | None = None


def peak_rss_bytes() -> int:
    """The peak resident set size of this process in bytes. ru_maxrss is in bytes on macOS and in KiB elsewhere."""
    maxrss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return maxrss if sys.platform == "darwin" else maxrss * 1024


def run_conversion_job(job: ConversionJob) -> ConversionResult:
    """
    Run one conversion job in this process. Synchronous and CPU-bound. Exceptions propagate unchanged for the caller
    to classify.
    """
    from . import ingest

    if job.page_range is None:
        parsed = ingest._parse_document(job.file_path, job.file_type, job.image_description_url, job.where)
        return ConversionResult(
            text=parsed.text,
            doc_json=None,
            pictures=tuple(parsed.pictures),
            picture_count=0,
            breaker_tripped=False,
            peak_rss_bytes=peak_rss_bytes(),
            origin_uri=parsed.origin_uri,
            origin_title=parsed.origin_title,
            origin_at=parsed.origin_at,
        )

    breaker = ingest._DescriptionBreaker()
    breaker.tripped = job.breaker_tripped
    doc, pictures = ingest._docling_window(
        job.file_path,
        job.file_type,
        job.page_range,
        job.image_description_url,
        job.where,
        breaker,
        job.picture_offset,
    )
    return ConversionResult(
        text=None,
        doc_json=doc.model_dump_json(),
        pictures=tuple(pictures),
        picture_count=len(doc.pictures),
        breaker_tripped=breaker.tripped,
        peak_rss_bytes=peak_rss_bytes(),
    )


def join_windows(doc_jsons: list[str]) -> str:
    """
    Join the window documents of one item, in page order, and export the result to Markdown. The export is the same
    call as ingest._docling_markdown, with the same blocked meta fields.
    """
    from .ingest import DOCLING_MARKDOWN_BLOCKED_META

    docs = [DoclingDocument.model_validate_json(doc_json) for doc_json in doc_jsons]
    joined = DoclingDocument.concatenate(docs)
    return joined.export_to_markdown(blocked_meta_names=set(DOCLING_MARKDOWN_BLOCKED_META))


class ResourceFailure(Exception):
    """
    A conversion child was stopped or lost before it returned an ordinary result. kind is "budget" (the supervisor
    killed it for the memory budget), "timeout" (the attempt ran past its deadline), "memory" (the job raised
    MemoryError, also when wrapped by another exception), "crashed" (the process died without a reply) or "pipeline"
    (docling's own wrapper error, RuntimeError("Pipeline <name> failed"), which docling raises for any exception in
    its document build, assembly or enrichment; convert_item retries such a job once in a fresh child, then fails the
    item with the cause, and never splits for it). peak_mb is the child's peak resident memory in MiB when the child
    reported it, else None. detail is the child's error message, with its root cause, for a "pipeline" failure.
    """

    def __init__(self, kind: str, peak_mb: float | None = None, detail: str | None = None) -> None:
        super().__init__(f"conversion child failed: {kind}" + (f": {detail}" if detail else ""))
        self.kind = kind
        self.peak_mb = peak_mb
        self.detail = detail

    def __reduce__(self):
        return (ResourceFailure, (self.kind, self.peak_mb, self.detail))


class ConversionError(Exception):
    """
    An ordinary exception raised inside the child. str(error) is the child's original str(exc); type_name is the
    child's exception class name.
    """

    def __init__(self, type_name: str, message: str) -> None:
        super().__init__(message)
        self.type_name = type_name
        self.message = message

    def __reduce__(self):
        return (ConversionError, (self.type_name, self.message))


DEFAULT_RUNNER = "ragnart.conversion:run_conversion_job"
_KILL_REASONS = ("budget", "timeout")
_CHILD_JOIN_S = 5.0
_MIB = 1024 * 1024


def _load_runner(runner_path: str):
    """Import the runner from a 'module:function' path."""
    module_name, separator, function_name = runner_path.partition(":")
    if not separator or not module_name or not function_name:
        raise ValueError(f"runner path must be 'module:function', got {runner_path!r}")
    return getattr(importlib.import_module(module_name), function_name)


# Messages of a non-MemoryError exception that report a failed allocation (torch's CPU allocator raises RuntimeError).
_ALLOCATION_FAILURE_MARKERS = ("can't allocate memory", "cannot allocate memory", "defaultcpuallocator", "out of memory")

# docling's wrapper for any exception in a pipeline's build, assembly or enrichment (docling/pipeline/base_pipeline.py).
_PIPELINE_FAILURE = re.compile(r"^Pipeline \w+ failed\b")


def _cause_chain(exc: BaseException) -> list[BaseException]:
    """exc, then each __cause__ (or, without one, __context__) below it, without cycles."""
    chain: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and all(current is not seen for seen in chain):
        chain.append(current)
        current = current.__cause__ if current.__cause__ is not None else current.__context__
    return chain


def describe_failure(exc: BaseException) -> tuple[str, str, bool]:
    """
    Return (type_name, message, is_memory) for an exception raised by a conversion job.

    type_name is the outer exception's class name. message is its str(), or the class name when that is empty; when the
    exception wraps another (docling's "Pipeline ... failed" does), the root cause is appended as
    "; cause: <type>: <message>". is_memory is True when any exception in the chain is a MemoryError, or reports a
    failed allocation in its message.
    """
    chain = _cause_chain(exc)
    message = str(exc) or type(exc).__name__
    if len(chain) > 1:
        root = chain[-1]
        message = f"{message}; cause: {type(root).__name__}: {str(root) or type(root).__name__}"
    is_memory = any(
        isinstance(item, MemoryError)
        or any(marker in str(item).lower() for marker in _ALLOCATION_FAILURE_MARKERS)
        for item in chain
    )
    return type(exc).__name__, message, is_memory


def is_pipeline_failure(type_name: str, message: str) -> bool:
    """True for docling's wrapper error, RuntimeError("Pipeline <name> failed"), with or without an appended cause."""
    return type_name == "RuntimeError" and _PIPELINE_FAILURE.match(message) is not None


# The environment variables that place torch's compile caches (inductor and triton) under one directory.
_COMPILE_CACHE_ENV = ("TORCHINDUCTOR_CACHE_DIR", "TRITON_CACHE_DIR")


def _child_main(conn, runner_path: str, cache_dir: str | None = None) -> None:
    """
    The child's loop: receive a job, run it, reply. None means exit. A reply is ("ok", result, peak), or
    ("error", type_name, message, is_memory_error, peak); the exception object itself is never sent. An error's
    message carries its root cause (describe_failure), and its traceback is written to the child's stderr, which
    goes to the service log. cache_dir, when given, is this child's own torch compile cache: it is set in the
    environment before the runner (and with it torch) is imported.
    """
    if cache_dir is not None:
        for name in _COMPILE_CACHE_ENV:
            os.environ[name] = os.path.join(cache_dir, name.lower())
    runner = _load_runner(runner_path)
    while True:
        try:
            job = conn.recv()
        except EOFError:
            return
        if job is None:
            return
        try:
            result = runner(job)
        except Exception as exc:  # MemoryError included: describe_failure classes it
            type_name, message, is_memory = describe_failure(exc)
            sys.stderr.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-4000:])
            sys.stderr.flush()
            conn.send(("error", type_name, message, is_memory, peak_rss_bytes()))
        else:
            conn.send(("ok", result, peak_rss_bytes()))


def _tree_rss_bytes(pid: int | None) -> int:
    """The resident set size of the process and its descendants, 0 when it is not running."""
    if pid is None:
        return 0
    try:
        root = psutil.Process(pid)
        processes = [root, *root.children(recursive=True)]
    except psutil.Error:
        return 0
    total = 0
    for process in processes:
        try:
            total += process.memory_info().rss
        except psutil.Error:
            continue
    return total


def _kill_tree(proc) -> None:
    """SIGKILL a child process and its descendants, then join it briefly."""
    if proc.pid is None or not proc.is_alive():
        return
    try:
        descendants = psutil.Process(proc.pid).children(recursive=True)
    except psutil.Error:
        descendants = []
    for descendant in descendants:
        try:
            descendant.kill()
        except psutil.Error:
            continue
    proc.kill()
    proc.join(_CHILD_JOIN_S)


def _close_quietly(child: _Child) -> None:
    try:
        child.conn.close()
    except OSError:
        pass


def _mib(nbytes: int | None) -> float | None:
    return None if nbytes is None else nbytes / _MIB


@dataclass
class _Child:
    proc: Any
    conn: Any
    cache_dir: str | None = None


def _child_rss(child: _Child) -> int:
    if not child.proc.is_alive():
        return 0
    return _tree_rss_bytes(child.proc.pid)


class ChildSlot:
    """
    One long-lived conversion child for one worker, started lazily in a spawn context and replaced when it is killed,
    crashes or is recycled. run_job blocks; an async caller runs it with asyncio.to_thread. kill may be called from
    any thread (the budget sampler).

    Recycle rule, applied after every job: the child is replaced when the job is a window job (page_range set), after
    any ResourceFailure, or when its resident memory exceeds min(2 x warm_bytes, 25% of budget_bytes). warm_bytes is
    the child's resident memory after its first completed job. budget_bytes None leaves only the 2 x warm part.
    """

    def __init__(
        self,
        index: int,
        runner_path: str = DEFAULT_RUNNER,
        poll_interval_s: float = 0.2,
        budget_bytes: int | None = None,
    ) -> None:
        self.index = index
        self._runner_path = runner_path
        self._poll_interval_s = poll_interval_s
        self._budget_bytes = budget_bytes
        self._ctx = multiprocessing.get_context("spawn")
        self._lock = threading.Lock()  # guards the state below; never held across a blocking wait
        self._job_lock = threading.Lock()  # one run_job at a time
        self._child: _Child | None = None
        # (child, reason) of the last kill. The reason belongs to the child that was killed; None child means no child.
        self._kill: tuple[_Child | None, str] | None = None
        self._warm_bytes: int | None = None

    @property
    def pid(self) -> int | None:
        with self._lock:
            child = self._child
        if child is None or not child.proc.is_alive():
            return None
        return child.proc.pid

    def rss_bytes(self) -> int:
        with self._lock:
            child = self._child
        return 0 if child is None else _child_rss(child)

    def ensure_started(self) -> None:
        self._current_child()

    def kill(self, reason: str) -> None:
        """Record the reason and SIGKILL the child; the next ensure_started spawns a fresh one. Thread-safe."""
        if reason not in _KILL_REASONS:
            raise ValueError(f"kill reason must be one of {_KILL_REASONS}, got {reason!r}")
        with self._lock:
            child = self._child
            self._kill = (child, reason)
            self._child = None
            self._warm_bytes = None
        if child is not None:
            _kill_tree(child.proc)

    def run_job(self, job: ConversionJob, timeout_s: float) -> ConversionResult:
        """
        Run one job in the child and return its result. Raises ResourceFailure for a timeout, a budget kill, a crash, a
        MemoryError (also wrapped) or docling's pipeline wrapper error, and ConversionError for any other exception
        inside the child.
        """
        with self._job_lock:
            child = self._current_child()
            with self._lock:
                # A kill recorded for any other child (or for no child) is stale. A kill of this child, landing
                # between _current_child() and here, is kept so that _death reports it.
                if self._kill is not None and self._kill[0] is not child:
                    self._kill = None
            window = job.page_range is not None
            try:
                reply = self._await_reply(child, job, timeout_s)
            except ResourceFailure as failure:
                self._retire(child, reason=failure.kind, graceful=False)
                raise
            if reply[0] == "ok":
                self._after_job(child, completed=True, window=window, failed=False)
                return reply[1]
            _, type_name, message, is_memory, peak = reply
            if is_memory:
                self._after_job(child, completed=False, window=window, failed=True)
                raise ResourceFailure("memory", peak_mb=_mib(peak))
            if is_pipeline_failure(type_name, message):
                logger.warning("conversion slot: docling pipeline failure, classed as a resource failure: %s", message)
                self._after_job(child, completed=False, window=window, failed=True)
                raise ResourceFailure("pipeline", peak_mb=_mib(peak), detail=message)
            self._after_job(child, completed=True, window=window, failed=False)
            raise ConversionError(type_name, message)

    def close(self) -> None:
        with self._lock:
            child = self._child
        if child is not None:
            self._retire(child, reason="close", graceful=True)

    def _current_child(self) -> _Child:
        with self._lock:
            child = self._child
            if child is not None and child.proc.is_alive():
                return child
            if child is not None:
                self._child = None
                _close_quietly(child)
            child = self._spawn()
            self._child = child
            self._warm_bytes = None
            return child

    def _spawn(self) -> _Child:
        parent_conn, child_conn = self._ctx.Pipe()
        # Each child compiles into its own torch cache, removed when the child is retired: a child stopped while it
        # compiles leaves a truncated kernel behind, and a cache shared by all children would then fail every later
        # conversion that loads that kernel.
        cache_dir = tempfile.mkdtemp(prefix=f"ragnart-compile-cache-{self.index}-")
        proc = self._ctx.Process(
            target=_child_main,
            args=(child_conn, self._runner_path, cache_dir),
            daemon=True,
            name=f"conversion-child-{self.index}",
        )
        proc.start()
        child_conn.close()  # the child holds its own copy now
        return _Child(proc=proc, conn=parent_conn, cache_dir=cache_dir)

    def _await_reply(self, child: _Child, job: ConversionJob, timeout_s: float) -> tuple:
        try:
            child.conn.send(job)
        except (OSError, EOFError):
            raise self._death(child)
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                if child.conn.poll(self._poll_interval_s):
                    return child.conn.recv()
            except (EOFError, OSError):
                raise self._death(child)
            if not child.proc.is_alive():
                try:
                    if child.conn.poll(0):
                        return child.conn.recv()
                except (EOFError, OSError):
                    pass
                raise self._death(child)
            if time.monotonic() >= deadline:
                self.kill("timeout")
                raise ResourceFailure("timeout")

    def _death(self, child: _Child) -> ResourceFailure:
        """The child is gone without a reply: budget or timeout if it was killed for that, else crashed."""
        with self._lock:
            kill = self._kill
        if kill is not None and kill[0] is child:
            return ResourceFailure(kill[1])
        return ResourceFailure("crashed")

    def _after_job(self, child: _Child, *, completed: bool, window: bool, failed: bool) -> None:
        rss = _child_rss(child)
        with self._lock:
            if self._child is not child:
                return  # already replaced by kill()
            if completed and self._warm_bytes is None:
                self._warm_bytes = rss
            warm = self._warm_bytes
        if failed:
            reason = "resource failure"
        elif window:
            reason = "window job"
        elif warm is not None and rss > self._recycle_limit(warm):
            reason = "resident memory above threshold"
        else:
            return
        self._retire(child, reason=reason, graceful=True, rss=rss)

    def _recycle_limit(self, warm: int) -> float:
        limit = 2 * warm
        if self._budget_bytes is not None:
            limit = min(limit, 0.25 * self._budget_bytes)
        return limit

    def _retire(self, child: _Child, *, reason: str, graceful: bool, rss: int | None = None) -> None:
        """Take a child out of service. graceful asks it to exit first; either way it ends killed or joined."""
        if rss is None:
            rss = _child_rss(child)
        logger.info(
            "conversion slot %d: recycling child (rss %.0f MB, reason: %s)", self.index, rss / _MIB, reason,
        )
        with self._lock:
            if self._child is child:
                self._child = None
                self._warm_bytes = None
        if graceful and child.proc.is_alive():
            try:
                child.conn.send(None)
            except (OSError, EOFError):
                pass
            child.proc.join(_CHILD_JOIN_S)
        _kill_tree(child.proc)
        _close_quietly(child)
        if child.cache_dir is not None:
            shutil.rmtree(child.cache_dir, ignore_errors=True)


class ConversionSupervisor:
    """
    The memory budget for the conversion children (D88). One ChildSlot per worker, and a sampler thread that every
    sample_interval_s adds up the resident memory of every child and its descendants. Above budget_bytes it kills the
    largest child (ties: the lowest index), once per tick, with reason "budget"; the next job on that slot gets a fresh
    child. The budget is memory_fraction of the host's memory unless total_memory_bytes is given.

    The sampler is a plain daemon thread, not an asyncio task: docling and Qdrant calls block the event loop, so a
    loop-based sampler would stall with them. run_job blocks on the child's pipe; an async caller runs it with
    asyncio.to_thread. Use as a context manager (start on enter, stop on exit) or call start() and stop().
    """

    def __init__(
        self,
        workers: int,
        memory_fraction: float,
        timeout_s: float,
        runner_path: str = DEFAULT_RUNNER,
        sample_interval_s: float = 1.0,
        total_memory_bytes: int | None = None,
    ) -> None:
        total = psutil.virtual_memory().total if total_memory_bytes is None else total_memory_bytes
        self._budget_bytes = int(memory_fraction * total)
        self.timeout_s = timeout_s
        self._sample_interval_s = sample_interval_s
        self.slots: list[ChildSlot] = [
            ChildSlot(index, runner_path, budget_bytes=self._budget_bytes) for index in range(workers)
        ]
        self._lifecycle_lock = threading.Lock()
        self._stop_event: threading.Event | None = None
        self._thread: threading.Thread | None = None

    @property
    def budget_bytes(self) -> int:
        return self._budget_bytes

    def start(self) -> None:
        """Start the sampler thread. Idempotent while it runs."""
        with self._lifecycle_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            stop_event = threading.Event()
            thread = threading.Thread(
                target=self._sample_loop, args=(stop_event,), name="conversion-budget-sampler", daemon=True,
            )
            self._stop_event = stop_event
            self._thread = thread
            thread.start()

    def stop(self) -> None:
        """Stop the sampler thread and close every slot, so that no child process is left. Idempotent."""
        with self._lifecycle_lock:
            stop_event, thread = self._stop_event, self._thread
            self._stop_event = None
            self._thread = None
        if stop_event is not None:
            stop_event.set()
        if thread is not None and thread is not threading.current_thread():
            thread.join()
        for slot in self.slots:
            slot.close()

    def __enter__(self) -> ConversionSupervisor:
        self.start()
        return self

    def __exit__(self, *exc_info) -> None:
        self.stop()

    def run_job(self, slot_index: int, job: ConversionJob, timeout_s: float | None = None) -> ConversionResult:
        """
        Run one job on slots[slot_index] and return its result. Blocks until the job ends. ResourceFailure and
        ConversionError propagate unchanged. timeout_s None means self.timeout_s.
        """
        effective_timeout = self.timeout_s if timeout_s is None else timeout_s
        return self.slots[slot_index].run_job(job, effective_timeout)

    def _sample_loop(self, stop_event: threading.Event) -> None:
        while not stop_event.wait(self._sample_interval_s):
            try:
                self._tick()
            except Exception:
                logger.exception("conversion budget sampler tick failed; sampling continues")

    def _tick(self) -> None:
        rss = [slot.rss_bytes() for slot in self.slots]
        total = sum(rss)
        if total <= self._budget_bytes:
            return
        index = max(range(len(rss)), key=lambda i: (rss[i], -i))
        logger.warning(
            "conversion budget exceeded: killing slot %d (rss %.0f MB); total %.0f MB, budget %.0f MB",
            index, rss[index] / _MIB, total / _MIB, self._budget_bytes / _MIB,
        )
        self.slots[index].kill("budget")


SPLITTABLE_TYPES = frozenset({"pdf", "pptx"})


def page_count(file_path: str, file_type: str) -> int | None:
    """
    The number of pages (pdf) or slides (pptx) of a file, counted in the parent without docling. None for a type with no
    splitter, and for any file that cannot be counted (the item is then treated as having no splitter).
    """
    if file_type not in SPLITTABLE_TYPES:
        return None
    try:
        if file_type == "pdf":
            import pypdfium2

            document = pypdfium2.PdfDocument(file_path)
            try:
                return len(document)
            finally:
                document.close()
        from pptx import Presentation

        return len(Presentation(file_path).slides)
    except Exception:
        return None


@dataclass(frozen=True)
class ConversionAttempt:
    """
    One attempt at an item: a whole-document attempt has page_range None. outcome is "ok" or a ResourceFailure kind;
    peak_mb is the child's peak resident memory in MiB when it was reported, else None.
    """

    page_range: tuple[int, int] | None
    outcome: str
    peak_mb: float | None


def _attempt_text(attempt: ConversionAttempt) -> str:
    where = "whole" if attempt.page_range is None else f"{attempt.page_range[0]}-{attempt.page_range[1]}"
    peak = "unknown" if attempt.peak_mb is None else f"{attempt.peak_mb:.0f}MB"
    return f"range={where} {attempt.outcome} peak={peak}"


class UnprocessableError(Exception):
    """
    An item that cannot be converted within the budget: the whole attempt and every window attempt failed on resources,
    or the type has no splitter, or the windows reached the floor. The attempts list records every try, in order.
    """

    def __init__(
        self,
        reason: str,
        key: str,
        file_type: str,
        size_bytes: int,
        page_count: int | None,
        attempts: list[ConversionAttempt],
    ) -> None:
        super().__init__(reason)
        self.reason = reason
        self.key = key
        self.file_type = file_type
        self.size_bytes = size_bytes
        self.page_count = page_count
        self.attempts = list(attempts)

    def __str__(self) -> str:
        return f"{UNPROCESSABLE_PREFIX} {self.reason}"

    def log_line(self) -> str:
        pages = "unknown" if self.page_count is None else str(self.page_count)
        attempts = "; ".join(_attempt_text(attempt) for attempt in self.attempts)
        return (
            f"key={self.key} type={self.file_type} size={self.size_bytes} pages={pages} reason={self.reason} "
            f"attempts: {attempts}"
        )


def _run_retrying_pipeline(supervisor: "ConversionSupervisor", slot_index: int, job: ConversionJob) -> ConversionResult:
    """
    Run one job. A docling pipeline failure is retried once in a fresh child (the slot replaced its child); a second
    one raises ConversionError with the cause, so the item fails as an ordinary failure and is not split: halving
    helps only a job that is too big, and a pipeline failure says nothing about size.
    """
    try:
        return supervisor.run_job(slot_index, job)
    except ResourceFailure as failure:
        if failure.kind != "pipeline":
            raise
        logger.warning("conversion: docling pipeline failure, retrying once in a fresh child: %s", failure.detail)
    try:
        return supervisor.run_job(slot_index, job)
    except ResourceFailure as failure:
        if failure.kind != "pipeline":
            raise
        raise ConversionError("RuntimeError", f"docling pipeline failed twice: {failure.detail}") from failure


def convert_item(
    supervisor: ConversionSupervisor,
    slot_index: int,
    *,
    file_path: str,
    file_type: str,
    key: str,
    size_bytes: int,
    image_description_url: str | None,
    where: str,
    split_min_pages: int,
):
    """
    Convert one item under the budget (D88). The whole document is tried first. A resource failure on the whole
    document is retried, for a pdf or pptx only, by sequential halving of page windows: the window size starts at half
    the page count, halves on each resource failure, never grows back, and the item is unprocessable below
    split_min_pages. An ordinary ConversionError propagates unchanged and is not split; a docling pipeline failure is
    retried once in a fresh child and then fails the item the same way (_run_retrying_pipeline).

    Breaker state and the picture numbering carry from window to window of the item. Returns a ParsedDocument.
    """
    from .ingest import ParsedDocument

    attempts: list[ConversionAttempt] = []
    whole = ConversionJob(
        file_path=file_path, file_type=file_type, image_description_url=image_description_url, where=where,
    )
    try:
        result = _run_retrying_pipeline(supervisor, slot_index, whole)
    except ResourceFailure as failure:
        attempts.append(ConversionAttempt(None, failure.kind, failure.peak_mb))
    else:
        return ParsedDocument(
            result.text,
            list(result.pictures),
            origin_uri=result.origin_uri,
            origin_title=result.origin_title,
            origin_at=result.origin_at,
        )

    kind = attempts[0].outcome
    count = page_count(file_path, file_type)
    if file_type not in SPLITTABLE_TYPES:
        raise UnprocessableError(
            reason=f"{kind} on the whole document; no splitter for {file_type}",
            key=key, file_type=file_type, size_bytes=size_bytes, page_count=count, attempts=attempts,
        )
    if count is None:
        raise UnprocessableError(
            reason=f"{kind} on the whole document; no splitter for {file_type} (page count unavailable)",
            key=key, file_type=file_type, size_bytes=size_bytes, page_count=count, attempts=attempts,
        )
    if count <= split_min_pages:
        raise UnprocessableError(
            reason=f"{kind} on the whole document; too few pages to split",
            key=key, file_type=file_type, size_bytes=size_bytes, page_count=count, attempts=attempts,
        )

    total = count
    window = total // 2
    pos = 1
    breaker_tripped = False
    offset = 0
    windows: list[ConversionResult] = []
    while pos <= total:
        if window < split_min_pages:
            raise UnprocessableError(
                reason=f"no window fits under the conversion budget (floor {split_min_pages} pages)",
                key=key, file_type=file_type, size_bytes=size_bytes, page_count=count, attempts=attempts,
            )
        end = min(pos + window - 1, total)
        job = ConversionJob(
            file_path=file_path,
            file_type=file_type,
            image_description_url=image_description_url,
            where=where,
            page_range=(pos, end),
            breaker_tripped=breaker_tripped,
            picture_offset=offset,
        )
        try:
            result = _run_retrying_pipeline(supervisor, slot_index, job)
        except ResourceFailure as failure:
            attempts.append(ConversionAttempt((pos, end), failure.kind, failure.peak_mb))
            window //= 2
            logger.info("split %s: pages %d-%d %s; window now %d pages", key, pos, end, failure.kind, window)
            continue
        peak_mb = _mib(result.peak_rss_bytes)
        attempts.append(ConversionAttempt((pos, end), "ok", peak_mb))
        windows.append(result)
        breaker_tripped = result.breaker_tripped
        offset += result.picture_count
        logger.info("split %s: pages %d-%d ok (peak %.0f MB)", key, pos, end, peak_mb)
        pos = end + 1

    text = join_windows([window_result.doc_json for window_result in windows])
    pictures = [picture for window_result in windows for picture in window_result.pictures]
    logger.info("split %s: %d windows, %d attempts", key, len(windows), len(attempts))
    return ParsedDocument(text, pictures)


@dataclass(frozen=True)
class ConversionContext:
    """
    The conversion wiring that ingest_content takes (D88). supervisor runs the conversion children under the memory
    budget; slot_index is the child slot this worker uses (one worker, one slot); split_min_pages is the floor of a page
    window below which a pdf or pptx is unprocessable. ingest_content converts every docling type through convert_item
    with this context, and parses text-like types in process.
    """

    supervisor: ConversionSupervisor
    slot_index: int
    split_min_pages: int


# ---------------------------------------------------------------------------
# Configuration (rag.conversion, D88)
# ---------------------------------------------------------------------------

# The code defaults of rag.conversion. A key left out of the configuration takes its default; no key is required.
DEFAULT_MEMORY_FRACTION = 0.8
DEFAULT_TIMEOUT_S = 3600.0
DEFAULT_SPLIT_MIN_PAGES = 10


def _number_setting(section: dict, name: str, default: float) -> float:
    value = section.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"rag.conversion.{name} must be a number, not {value!r}")
    return float(value)


def conversion_settings(rag_cfg: dict) -> tuple[float, float, int]:
    """
    Return (memory_fraction, timeout_s, split_min_pages) from rag_cfg["conversion"] (rag.conversion, D88).

    memory_fraction is the share of the host's memory the conversion children may use together (0 < x <= 1);
    timeout_s is the limit of one attempt in seconds (> 0); split_min_pages is the smallest page window a pdf or
    pptx is split into (an integer >= 1). A missing key takes its default. A bad value raises ValueError naming the key.
    """
    section = rag_cfg.get("conversion") or {}
    if not isinstance(section, dict):
        raise ValueError(f"rag.conversion must be a mapping, not {section!r}")

    memory_fraction = _number_setting(section, "memory_fraction", DEFAULT_MEMORY_FRACTION)
    if not 0 < memory_fraction <= 1:
        raise ValueError(f"rag.conversion.memory_fraction must be above 0 and at most 1, not {memory_fraction}")

    timeout_s = _number_setting(section, "timeout_s", DEFAULT_TIMEOUT_S)
    if not timeout_s > 0:
        raise ValueError(f"rag.conversion.timeout_s must be above 0, not {timeout_s}")

    split_min_pages = section.get("split_min_pages", DEFAULT_SPLIT_MIN_PAGES)
    if isinstance(split_min_pages, bool) or not isinstance(split_min_pages, int):
        raise ValueError(f"rag.conversion.split_min_pages must be an integer, not {split_min_pages!r}")
    if split_min_pages < 1:
        raise ValueError(f"rag.conversion.split_min_pages must be at least 1, not {split_min_pages}")

    return memory_fraction, timeout_s, split_min_pages
