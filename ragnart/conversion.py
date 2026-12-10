"""
The conversion job that runs inside a big-file child process (pipeline p3, D88).

What runs where: a conversion job is one unit of work for the ingest pipeline. A small item is one whole-document job
and its result is the Markdown text and the pictures, exactly as ingest._parse_document gives them. A big pdf or pptx
is split into page windows; each window is one job, and its result is an image-free DoclingDocument serialised as
JSON, with its pictures. The windows are joined in the parent by join_windows, which exports the joined document to
Markdown once. This module holds the job, the result and the join. It does not start processes and does not decide
which items are big: the supervisor and the wiring into ingest_content come in later steps of D88. The child that runs
these jobs must be able to import ragnart.ingest, and ragnart.ingest imports this module only from its own functions
(lazily), so that neither import is circular.

Both the job and the result are plain frozen dataclasses so that they can cross a process boundary.
"""

from __future__ import annotations

import resource
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

from docling_core.types.doc import DoclingDocument

if TYPE_CHECKING:
    from .ingest import PictureRecord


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
    """

    text: str | None
    doc_json: str | None
    pictures: tuple[PictureRecord, ...]
    picture_count: int
    breaker_tripped: bool
    peak_rss_bytes: int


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
