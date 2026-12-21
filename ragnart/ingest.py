"""
Document parsing, chunking, and Qdrant upsert for the RAG pipeline.

Entry point: ingest_content(), which the intake worker (ragnart/intake_worker.py) calls once for
each request the ingestion API accepted. For one item it deletes the item's old points, runs the
admission rules, parses, chunks, embeds and upserts the new points. Nothing here reads a queue or
a state database: the caller owns the item's state.

Chunking strategy (RAG-strategy.md §3.1):
  - Parent-child (PDF, DOCX, IPYNB, long MD): child ~250 tok embedded;
    parent ~1000 tok stored as context returned to the LLM.
  - Flat 512-tok (PPTX, YAML, CSV, short docs): parent == child.

Parsing:
  - Structured formats (PDF, DOCX, PPTX): docling → markdown export, in one conversion that also yields
    the pictures (p2): each is filtered, OCR'd and described, and indexed as picture chunks.
    Standalone image files (PNG, JPG): one picture on page 0.
  - HTML (p3): docling → markdown export, through the HTML converter capture uses (build_html_converter).
    HTML pictures are pixel-less placeholders, so an HTML item has no pictures: none is extracted or described.
  - PPTX fallback: OLE2 detection → LibreOffice conversion → python-pptx when docling fails.
  - IPYNB: dedicated cell extractor (JSON parse → markdown + code cells).
  - Text formats (TXT, MD, YAML, CSV): direct UTF-8 read.
  - docling failures: PPTX falls back to python-pptx; PDF and DOCX raise.
    There is no raw-byte fallback for docling types.
  - Admission (text-like files and all chunked items): size cap, NUL sniff,
    replacement-character ratio and chunk cap. Caps come from rag_cfg["admission"].
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import httpx
import tiktoken
from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import (
    ConvertPipelineOptions,
    RapidOcrOptions,
    ThreadedPdfPipelineOptions,
)
from docling.document_converter import (
    DocumentConverter,
    ExcelFormatOption,
    ImageFormatOption,
    PdfFormatOption,
    PowerpointFormatOption,
    WordFormatOption,
)
from qdrant_client import QdrantClient
from qdrant_client.models import (
    FieldCondition,
    Filter,
    FilterSelector,
    HasIdCondition,
    MatchValue,
    PointStruct,
    SparseVector,
)

from .capture import build_html_converter
from .collection import collection_has_sparse
from .embeddings import embed_batch, embed_sparse
from .hashing import hash_file, hash_text
from .catalogue import CONNECTOR_CLAUDE_CODE, CONNECTOR_FILESYSTEM, CONNECTOR_OPENCODE, is_submitted_connector
from .chat_render import _parse_claude_chat
from .schema import (
    DOCLING_TYPES as _DOCLING_TYPES,
    IMAGE_TYPES as _IMAGE_TYPES,
    URL_TARGET_TYPES as _URL_TARGET_TYPES,
    flat_chunked_types as _flat_chunked_types,
    is_text_like_type as _is_text_like_file_type,
    CHUNK_KIND_PICTURE,
    CHUNK_KIND_TEXT,
    CURRENT_PIPELINE_VERSION,
    FIELD_CHUNK_INDEX,
    FIELD_CHUNK_KIND,
    FIELD_CONTENT_HASH,
    FIELD_DESCRIPTION_MODEL,
    FIELD_FILE_NAME,
    FIELD_FILE_TYPE,
    FIELD_GENERATED,
    FIELD_INGESTED_AT,
    FIELD_MODIFIED_AT,
    FIELD_ORIGIN_AT,
    FIELD_ORIGIN_TITLE,
    FIELD_ORIGIN_URI,
    FIELD_OWNER,
    FIELD_PAGE,
    FIELD_PARENT_TEXT,
    FIELD_PART_INDEX,
    FIELD_PART_TITLE,
    FIELD_PART_URI,
    FIELD_PIPELINE_VERSION,
    FIELD_PROJECT_ID,
    FIELD_SESSION_TITLE,
    FIELD_SKIPPED_PARTS,
    FIELD_SOURCE_ID,
    FIELD_SOURCE_PATH,
    FIELD_SOURCE_TYPE,
    FIELD_TAG,
    FIELD_TARGET_HASH,
    FIELD_TARGET_MODIFIED_AT,
    FIELD_TARGET_VERSION,
    FIELD_TEXT,
    GLOBAL_PROJECT_ID,
    PICTURE_DESCRIPTION_MODEL,
    PICTURE_DESCRIPTION_MAX_TOKENS,
    PICTURE_DESCRIPTION_PROMPT,
    PICTURE_DESCRIPTION_SEED,
    PICTURE_DESCRIPTION_TEMPERATURE,
    PICTURE_DESCRIPTION_TIMEOUT_S,
    PICTURE_MIN_DIMENSION_PX,
    PICTURE_SKIP_CLASSES,
    RAGNART_KEY_PREFIX,
    SPARSE_VECTOR_NAME,
)
from .textquality import GATE_THRESHOLD, printable_ratio, sniff_binary_text

if TYPE_CHECKING:
    # ragnart.conversion imports psutil, a registry-only dependency: the ingestion side imports it lazily, only when
    # a ConversionContext is given (see _parse_spool and ingest_content).
    from .conversion import ConversionContext

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Sparse vector readiness cache
# ---------------------------------------------------------------------------

# Module-level cache: stores whether the Qdrant collection has sparse_text configured.
# Lazily initialized on first call to _is_sparse_ready() and cached for the lifetime
# of the worker process (across multiple file ingestions).
_sparse_ready: bool | None = None


def _is_sparse_ready(qdrant_client: QdrantClient, collection_name: str) -> bool:
    """
    Check if the Qdrant collection has sparse vector support enabled.

    Lazy-initializes the _sparse_ready cache on first call. Returns True if the
    collection has the SPARSE_VECTOR_NAME (sparse_text) vector space configured;
    False when the collection has no sparse_text vector space yet, or if it is absent.

    Args:
        qdrant_client: Qdrant client instance.
        collection_name: The alias the points are written through (the registry's alias).

    Returns:
        True if sparse vectors are supported, False otherwise.
    """
    global _sparse_ready
    if _sparse_ready is None:
        _sparse_ready = collection_has_sparse(qdrant_client, collection_name)
        logger.debug("Sparse vector readiness: %s", _sparse_ready)
    return _sparse_ready


# ---------------------------------------------------------------------------
# Chunking parameters (RAG-strategy.md §3.1)
# ---------------------------------------------------------------------------

_PARENT_CHUNK_SIZE    = 1000   # tokens — midpoint of 800–1200 range
_PARENT_CHUNK_OVERLAP = 100
_CHILD_CHUNK_SIZE     = 250    # tokens — midpoint of 200–300 range; safe under bge-m3's 8192-token context
_CHILD_CHUNK_OVERLAP  = 20
_FLAT_CHUNK_SIZE      = 512
_FLAT_CHUNK_OVERLAP   = 50

# Qdrant rejects upsert requests whose JSON payload exceeds its HTTP body limit.
# Large files (textbooks, big CSVs) can produce thousands of points whose combined
# parent_text fields push well past that limit. Splitting into smaller batches keeps
# each request well under the threshold while preserving all-or-nothing semantics
# at the file level (the item's old points are deleted only once its outcome is final, D88).
_UPSERT_BATCH_SIZE = 256   # points per qdrant_client.upsert() call

# If total token count is below this threshold, use flat even for PDF/IPYNB/MD
_SHORT_DOC_TOKENS = 600

# Structured formats that go through docling; everything else is direct text read.
# "html" is docling-parsed too (_html_markdown) but is deliberately NOT in this set: admission keys on this set, and an
# .html file must stay text-like for admission (size cap, NUL sniff, U+FFFD check).
# _DOCLING_TYPES (ipynb handled by _parse_ipynb(); html by _html_markdown()) is ragnart/schema.py DOCLING_TYPES.

# The docling meta fields the markdown export leaves out. The picture classification is one of them: it is used by
# the picture filter and is not written into the text. Shared by _docling_markdown and the big-file join (conversion.py).
DOCLING_MARKDOWN_BLOCKED_META = frozenset({"classification"})

# tiktoken cl100k_base — consistent encoding across ingest and search
_enc = tiktoken.get_encoding("cl100k_base")

# tiktoken's BPE is quadratic in the length of one pre-token, and a run of letters or of punctuation with no whitespace
# is one pre-token. Measured on cl100k_base: 65,536 letters encode in 0.8 s and 262,144 in 13 s. Base64 is fast (its
# digits and symbols cut the runs short), but a long run of letters is not. A run longer than _MAX_RUN_CHARS is cut into
# pieces of that length before encoding. 1,000 characters costs about 0.2 ms per piece, and the cut touches only text
# that is not a word: a long URL, a token dump, an unbroken string.
_MAX_RUN_CHARS = 1000
_LONG_RUN = re.compile(r"\S{%d,}" % (_MAX_RUN_CHARS + 1))


def _encode(text: str) -> list[int]:
    """
    Encode text to cl100k_base tokens. Every encode call of this module goes through here (chunking and the short check).

    Text with no run of non-whitespace longer than _MAX_RUN_CHARS encodes exactly as _enc.encode(text). In a longer run,
    each piece of _MAX_RUN_CHARS characters is encoded on its own and the tokens are joined. Decoding the tokens gives the
    text back unchanged: the only difference from one encode is the token boundaries at the cuts. Deterministic.
    """
    if _LONG_RUN.search(text) is None:
        return _enc.encode(text)
    tokens: list[int] = []
    position = 0
    for match in _LONG_RUN.finditer(text):
        tokens.extend(_enc.encode(text[position:match.start()]))
        run = match.group()
        for start in range(0, len(run), _MAX_RUN_CHARS):
            tokens.extend(_enc.encode(run[start:start + _MAX_RUN_CHARS]))
        position = match.end()
    tokens.extend(_enc.encode(text[position:]))
    return tokens


# A data URI (RFC 2397) with a base64 payload, for example "data:image/png;base64,iVBORw0KGgo...". The payload is base64
# characters, and a mail or a page may wrap it over lines. It ends at the first character outside that, so the text
# after it is kept. Base64 has no searchable words, so its payload is dropped from the text to chunk.
_DATA_URI = re.compile(
    r"data:(?P<mime>[\w.+-]+/[\w.+-]+)?(?P<params>(?:;[\w.=+-]+)*);base64,"
    r"(?P<payload>[A-Za-z0-9+/_-]+=*(?:\r?\n[A-Za-z0-9+/_-]+=*)*)",
    re.IGNORECASE,
)


def _drop_data_uris(text: str) -> str:
    """
    Replace each base64 data URI of text with "[data URI: <mime>, N bytes]". N is the decoded size, computed from the
    payload length without decoding it. A data URI with no media type is taken as text/plain (RFC 2397's default).
    """
    def placeholder(match: re.Match[str]) -> str:
        payload = re.sub(r"\s", "", match.group("payload")).rstrip("=")
        mime = match.group("mime") or "text/plain"
        return f"[data URI: {mime}, {len(payload) * 3 // 4} bytes]"

    return _DATA_URI.sub(placeholder, text)

# Thread-local DocumentConverter — one instance per OS thread so concurrent
# asyncio.to_thread() calls don't share docling's internal conversion state.
_thread_local = threading.local()


def _build_converter() -> DocumentConverter:
    """
    Build a DocumentConverter with an explicit CPU accelerator for every docling type we use.

    Docling picks its inference device automatically when none is given (DOCLING_DEVICE or
    "auto", which uses CUDA wherever it is visible). The CPU is a choice, made in code rather
    than inherited from the environment, and it holds on a host with a GPU too: a registry's
    GPU is shared with Ollama, the reranker and any chat model, and a converter per worker on
    that GPU once ran it out of memory. Every registry also parses with the same device, so
    the same file gives the same text everywhere. A configurable device is a planned
    improvement (docs/Implementation-plan.md, "Configurable docling device").

    Where the accelerator is actually used:
      - PDF: StandardPdfPipeline runs layout, table, OCR and picture-classification models
        on the accelerator.
      - DOCX and PPTX: SimplePipeline builds the document from the declarative backend; its
        only model is docling's picture classifier.

    Host memory, not the device, bounds a conversion. Conversions run in supervised child processes under a memory
    budget, and a large PDF or deck that does not fit is split into page windows (D88; see ragnart/conversion.py).

    Thread count is left at docling's default. Only the device is pinned here.

    OCR engine is pinned to RapidOCR (onnxruntime) on every registry. Docling's default is
    OcrAutoOptions, which picks whatever engine the host has: ocrmac on macOS, RapidOCR on Linux.
    The same PDF then gave different text on each registry. RapidOcrOptions below is exactly what
    docling's OcrAutoModel builds when it picks RapidOCR on Linux (docling 2.89.0,
    docling/models/stages/ocr/auto_ocr_model.py: RapidOcrOptions(backend="onnxruntime",
    bitmap_area_threshold=..., force_full_page_ocr=...), with lang at RapidOcrOptions' default
    ["chinese"], which is written out below), so Linux output is unchanged. The models ship inside
    the rapidocr wheel (rapidocr/models/ in site-packages).
    Changing the engine here changes it for every registry at once.
    Only the PDF pipeline runs OCR. DOCX and PPTX get no OCR options.
    """
    cpu_accelerator = AcceleratorOptions(device=AcceleratorDevice.CPU)

    pdf_ocr = RapidOcrOptions(
        lang=["chinese"],
        backend="onnxruntime",
        bitmap_area_threshold=0.05,
        force_full_page_ocr=False,
    )
    # Pictures (p2): the page crop of each picture is generated at 2x, and docling's classifier labels it. Docling
    # never describes a picture: the description is made by _describe_picture, so the enrichment that would
    # call docling's own vision model is off on every format.
    pdf_options = ThreadedPdfPipelineOptions(
        accelerator_options=cpu_accelerator,
        do_ocr=True,
        ocr_options=pdf_ocr,
        generate_picture_images=True,
        images_scale=2,
        do_picture_classification=True,
        do_picture_description=False,
    )
    docx_options = ConvertPipelineOptions(
        accelerator_options=cpu_accelerator,
        do_picture_classification=True,
        do_picture_description=False,
    )
    pptx_options = ConvertPipelineOptions(
        accelerator_options=cpu_accelerator,
        do_picture_classification=True,
        do_picture_description=False,
    )

    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options),
            InputFormat.DOCX: WordFormatOption(pipeline_options=docx_options),
            InputFormat.PPTX: PowerpointFormatOption(pipeline_options=pptx_options),
            # Spreadsheets: docling's table backend, no models, so there is no accelerator to pin.
            InputFormat.XLSX: ExcelFormatOption(),
        }
    )


def _get_converter() -> DocumentConverter:
    if not hasattr(_thread_local, "converter"):
        _thread_local.converter = _build_converter()
    return _thread_local.converter


def _build_image_converter() -> DocumentConverter:
    """
    The converter for one picture, or one standalone image file: RapidOCR over the full page, through docling's
    image pipeline. It is the same OCR engine and settings as the PDF pipeline. Neither classification nor
    description runs here: a document's pictures are classified by the document conversion, a standalone image by
    _classify_image, and every picture is described by _describe_picture.
    """
    cpu_accelerator = AcceleratorOptions(device=AcceleratorDevice.CPU)
    image_options = ThreadedPdfPipelineOptions(
        accelerator_options=cpu_accelerator,
        do_ocr=True,
        ocr_options=RapidOcrOptions(
            lang=["chinese"],
            backend="onnxruntime",
            bitmap_area_threshold=0.05,
            force_full_page_ocr=True,
        ),
        generate_picture_images=False,
        do_picture_classification=False,
        do_picture_description=False,
    )
    return DocumentConverter(
        format_options={InputFormat.IMAGE: ImageFormatOption(pipeline_options=image_options)}
    )


def _get_image_converter() -> DocumentConverter:
    if not hasattr(_thread_local, "image_converter"):
        _thread_local.image_converter = _build_image_converter()
    return _thread_local.image_converter


def _get_html_converter() -> DocumentConverter:
    """The HTML converter, one per OS thread: build_html_converter (shared with ragnart/capture.py), cached as above."""
    if not hasattr(_thread_local, "html_converter"):
        _thread_local.html_converter = build_html_converter()
    return _thread_local.html_converter


def _build_picture_classifier() -> Any:
    """
    docling's picture classifier (document_figure_classifier_v2), the same model and options the document pipelines use,
    built on its own so that a standalone image is classified without a second document conversion.
    """
    from docling.datamodel.picture_classification_options import DocumentPictureClassifierOptions
    from docling.models.stages.picture_classifier.document_picture_classifier import DocumentPictureClassifier

    return DocumentPictureClassifier(
        enabled=True,
        artifacts_path=None,
        options=DocumentPictureClassifierOptions.from_preset("document_figure_classifier_v2"),
        accelerator_options=AcceleratorOptions(device=AcceleratorDevice.CPU),
    )


def _get_picture_classifier() -> Any:
    if not hasattr(_thread_local, "picture_classifier"):
        _thread_local.picture_classifier = _build_picture_classifier()
    return _thread_local.picture_classifier


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


def _parse_ipynb(path: Path) -> str:
    """
    Extract clean text from a Jupyter notebook.

    Concatenates markdown and code cells in order, separated by blank lines.
    Skips raw cells and empty cells. Cell outputs are ignored — source only.
    Falls back to raw UTF-8 read if the file is not valid JSON.
    """
    try:
        nb = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")

    parts: list[str] = []
    for cell in nb.get("cells", []):
        cell_type = cell.get("cell_type", "")
        source = cell.get("source", [])
        text = "".join(source).strip() if isinstance(source, list) else str(source).strip()
        if not text:
            continue
        if cell_type == "markdown":
            parts.append(text)
        elif cell_type == "code":
            parts.append(f"```python\n{text}\n```")
    return "\n\n".join(parts)


# OLE2 magic bytes — Composite Document File V2 (binary .ppt format)
_OLE2_MAGIC = b"\xD0\xCF\x11\xE0"


def _parse_pptx(path: Path) -> str:
    """
    Extract text from a PowerPoint file using python-pptx.

    Used as fallback when docling fails to detect the PPTX format. Handles
    two cases:

    1. OLE2 binary .ppt disguised as .pptx (Composite Document File V2,
       detected by magic bytes): convert to real .pptx via LibreOffice
       headless, then parse with python-pptx.
    2. Genuine OpenXML .pptx that docling rejected: parse directly with
       python-pptx.

    Each slide is prefixed with "Slide N" so chunk boundaries remain
    interpretable during retrieval. Temp files are always cleaned up.
    """
    from pptx import Presentation  # docling dep — always present in this venv

    # Detect OLE2 binary .ppt by magic bytes
    with open(path, "rb") as fh:
        magic = fh.read(4)

    tmp_dir: str | None = None
    pptx_path = path
    if magic == _OLE2_MAGIC:
        logger.info(
            "OLE2 binary .ppt detected for %s — attempting LibreOffice conversion", path.name
        )
        tmp_dir = tempfile.mkdtemp()
        try:
            result = subprocess.run(
                [
                    "libreoffice", "--headless",
                    "--convert-to", "pptx",
                    "--outdir", tmp_dir,
                    str(path),
                ],
                check=False,
                timeout=120,
                capture_output=True,
            )
            pptx_path = Path(tmp_dir) / f"{path.stem}.pptx"
            if result.returncode != 0 or not pptx_path.exists():
                stderr = result.stderr.decode(errors="replace").strip()
                raise ValueError(
                    f"LibreOffice could not convert OLE2 .ppt '{path.name}' "
                    f"(file may be IRM/DRM-encrypted or corrupted): "
                    f"{stderr or 'no stderr'}"
                )
        except Exception:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise

    try:
        prs = Presentation(str(pptx_path))
        parts: list[str] = []
        for slide_num, slide in enumerate(prs.slides, start=1):
            slide_lines: list[str] = []
            for shape in slide.shapes:
                if not shape.has_text_frame:
                    continue
                for para in shape.text_frame.paragraphs:
                    text = "".join(run.text for run in para.runs).strip()
                    if text:
                        slide_lines.append(text)
            if slide_lines:
                parts.append(f"Slide {slide_num}\n" + "\n".join(slide_lines))
        return "\n\n".join(parts)
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def _docling_markdown(file_path: str, file_type: str) -> tuple[str, Any]:
    """
    Convert a docling type (pdf, docx, pptx) once: return (markdown, docling document).

    The markdown is exactly the p1 export. The document is None when the PPTX python-pptx fallback ran,
    because there is then no docling document, and so no pictures.
    Raises RuntimeError for a PDF or DOCX that docling cannot convert.
    """
    path = Path(file_path)
    try:
        result = _get_converter().convert(source=str(path))
        # With docling's picture classification on, the markdown export prints each picture's predicted class as a
        # line of text. Blocking that one meta field keeps the export byte-identical to p1 (checked by
        # tests/test_ingest_pictures.py). The class is used by the picture filter, not written into the text.
        return result.document.export_to_markdown(blocked_meta_names=set(DOCLING_MARKDOWN_BLOCKED_META)), result.document
    except Exception as exc:
        if file_type == "pptx":
            logger.warning(
                "docling failed for %s (%s) — trying python-pptx fallback: %s",
                path.name, file_type, exc,
            )
            # No raw-read fallback for binary PPTX: if _parse_pptx raises, let it
            # propagate, so the caller records the item as failed rather than embedding garbage.
            return _parse_pptx(path), None
        # No raw-read fallback for PDF or DOCX. A raw UTF-8 read of a binary file
        # produces garbage text that then gets embedded. Raise instead: the caller records the
        # item as failed, and the retry path then ends it as ignored.
        raise RuntimeError(f"docling failed: {exc}") from exc


def _html_markdown(file_path: str) -> str:
    """
    Convert an .html file to Markdown with docling (p3). Raises RuntimeError when it cannot convert.

    docling drops <script> and <style>; its images are placeholders without pixels, and no picture is taken from an
    HTML file. There is no raw-read fallback: an HTML file that docling cannot convert is a failed item.
    """
    try:
        result = _get_html_converter().convert(source=str(file_path))
        return _drop_data_uris(result.document.export_to_markdown(blocked_meta_names={"classification"}))
    except Exception as exc:
        raise RuntimeError(f"docling failed: {exc}") from exc


def _parse_to_text(file_path: str, file_type: str) -> str:
    """
    Extract full text from a document.

    Structured formats (pdf, docx, pptx) go through docling → Markdown.
    HTML goes through docling → Markdown too (_html_markdown), with no picture.
    PPTX fallback: python-pptx when docling format detection fails.
    IPYNB: dedicated cell extractor (avoids docling which doesn't support it).
    Text formats (txt, md, yaml, csv): direct UTF-8 read.
    A standalone image has no text: its picture is described by _parse_document.

    Text only, no pictures. The ingest path calls _parse_document, which returns the same text.
    Synchronous and potentially slow for large PDFs; callers use asyncio.to_thread().
    """
    path = Path(file_path)
    if file_type == "ipynb":
        return _parse_ipynb(path)
    if file_type == "jsonl":
        text, _, _ = _parse_claude_chat(path)
        return text
    if file_type in _IMAGE_TYPES:
        return ""
    if file_type == "html":
        return _html_markdown(file_path)
    if file_type == "url":
        # A .url file is never read as text: its target is fetched by its connector (see _parse_connector_item).
        raise ValueError("a .url item is fetched by its connector, not read as a file")
    if file_type not in _DOCLING_TYPES:
        return path.read_text(encoding="utf-8", errors="replace")
    return _docling_markdown(file_path, file_type)[0]


# ---------------------------------------------------------------------------
# Pictures (p2)
#
# One docling conversion gives the document's markdown (the text chunks, unchanged from p1) and its pictures.
# A picture is classified by docling (top label of document_figure_classifier_v2), filtered, OCR'd (RapidOCR over
# the full picture), described by the pinned vision model, and joined into one text. That text is chunked flat and
# indexed as picture chunks. Every description of an item runs before the item is embedded, so the vision model
# and the embedder are not swapped per picture.
#
# Ported from the E0 harness (utils/rag_mm_bench.py): the same request shape, OCR and join. The harness is not
# imported. The pinned values are in ragnart/schema.py.
# ---------------------------------------------------------------------------

# Standalone image files. A registry admits them through include_extensions; each is one picture, on page 0.
# _IMAGE_TYPES is ragnart/schema.py IMAGE_TYPES.


@dataclass(frozen=True)
class PictureRecord:
    """
    One picture of an item that qualified (passed the filter), before chunking.

    page:      the page (PDF) or slide (PPTX) the picture sits on; 0 when docling gives none (DOCX, standalone image).
    text:      the indexable text: the description, a blank line, then the OCR text, empty parts dropped.
    generated: True when the vision model described the picture; False when the text is the OCR text alone.
    unavailable: True when the picture got no description because the vision server could not be reached or did not
               answer in time (a connection-level failure, which trips the item's breaker, or a picture skipped after
               it tripped). Such a picture can be described on a later attempt; ingest_content uses this to requeue the
               item once (DescriptionUnavailableError) instead of indexing it without its descriptions.
    """

    page: int
    text: str
    generated: bool
    unavailable: bool = False


class DescriptionUnavailableError(Exception):
    """
    The vision server could not be reached or did not answer in time for at least one picture of the item.

    Raised by ingest_content before anything is written, when the caller asks for it (retry_unavailable_descriptions).
    The intake worker treats it as a transient error (its class name is in intake_worker._TRANSIENT_ERROR_NAMES): the
    request is requeued once and the item's old points stay. On the last attempt the item is indexed as D86 says, a
    picture with OCR text as an OCR-only chunk, a picture without OCR text not at all.
    """


@dataclass(frozen=True)
class DocumentPart:
    """
    One parsed part of a connector item (a .url item whose target the connector returned as parts).

    text and pictures are the part's own, as _parse_document gives them. part_uri is the identity the connector gave
    the part, and part_title its title (None when the source gives none). part_index is the part's position among the
    parts the fetch returned, so a skipped part leaves a gap. file_type is the part's type: it chooses the part's
    chunking strategy.
    """

    text: str
    pictures: list[PictureRecord]
    part_uri: str
    part_title: str | None
    part_index: int
    file_type: str


@dataclass(frozen=True)
class ParsedDocument:
    """
    What one item parses to: its markdown text (empty for a standalone image) and its qualifying pictures.

    origin_uri, origin_title and origin_at are set only for a .url item, whose text came from a fetched target: the
    target's canonical identity, its title (None when the source gives none) and the UTC ISO time of the fetch. They
    go into the point payload (ingest_content).

    parts and skipped_parts are set only for a connector item (a .url item fetched by its connector, see
    _parse_connector_item). parts holds the parsed parts in fetch order; each part carries its own pictures, so pictures
    is empty and text is the parts' texts joined. skipped_parts records each refused part as {part_uri, file_type,
    reason}. Both are None for every other item.
    """

    text: str
    pictures: list[PictureRecord]
    origin_uri: str | None = None
    origin_title: str | None = None
    origin_at: str | None = None
    parts: list[DocumentPart] | None = None
    skipped_parts: list[dict] | None = None
    target_modified_at: str | None = None
    target_version: str | None = None
    target_hash: str | None = None


def _picture_pil(doc: Any, pic: Any) -> Any | None:
    """The picture as RGB PIL: the page crop for a PDF picture, the embedded image for DOCX and PPTX. None if neither."""
    img = None
    try:
        img = pic.get_image(doc)
    except Exception:  # noqa: BLE001 - a picture without a page image falls through to the embedded image
        img = None
    if img is None and getattr(pic, "image", None) is not None:
        try:
            img = pic.image.pil_image
        except Exception:  # noqa: BLE001
            img = None
    return img.convert("RGB") if img is not None else None


def _picture_label(pic: Any) -> str | None:
    """The docling classifier's top label for a picture, or None when the picture carries no classification."""
    meta = getattr(pic, "meta", None)
    classification = getattr(meta, "classification", None) if meta is not None else None
    predictions = getattr(classification, "predictions", None) or []
    if not predictions:
        return None
    return max(predictions, key=lambda prediction: prediction.confidence).class_name


def _qualifies_picture(pil: Any, label: str | None) -> bool:
    """
    The picture filter (p2): False for a picture below PICTURE_MIN_DIMENSION_PX on its shorter side, and for a picture
    whose top classification is one of PICTURE_SKIP_CLASSES (logos, icons, signatures, codes, stamps).
    """
    width, height = pil.size
    if min(width, height) < PICTURE_MIN_DIMENSION_PX:
        return False
    return label not in PICTURE_SKIP_CLASSES


def _ocr_document_text(doc: Any) -> str:
    """The text of a converted image: text items and tables in reading order, pictures excluded."""
    from docling_core.types.doc import TableItem, TextItem

    parts: list[str] = []
    for item, _level in doc.iterate_items():
        if isinstance(item, TableItem):
            md = item.export_to_markdown(doc=doc)
            if md and md.strip():
                parts.append(md)
        elif isinstance(item, TextItem):
            if item.text and item.text.strip():
                parts.append(item.text)
    return "\n\n".join(parts)


def _ocr_picture(pil: Any) -> str:
    """OCR one picture through docling's image pipeline (RapidOCR, full page). Raises on failure; the caller decides."""
    from docling.datamodel.base_models import DocumentStream

    buf = io.BytesIO()
    pil.save(buf, format="PNG")
    buf.seek(0)
    result = _get_image_converter().convert(DocumentStream(name="picture.png", stream=buf))
    return _ocr_document_text(result.document)


# Errors that mean the vision server cannot be reached or did not answer in time. The first one within an item trips
# the item's breaker; an HTTP error status or a bad answer does not.
_VLM_CONNECTION_ERRORS = (httpx.NetworkError, httpx.TimeoutException)


class _DescriptionBreaker:
    """Per-item circuit breaker for the vision model. Tripped by the first connection-level failure of the item."""

    def __init__(self) -> None:
        self.tripped = False


def _vlm_describe(url: str, pil: Any) -> tuple[str, str | None, bool]:
    """
    One OpenAI-compatible chat request for one picture: the prompt and the picture as an RGBA PNG data URI, with the
    pinned model and sampling settings. Returns (content, error, connection_level); error is None when the server
    answered, and connection_level is True when the server was unreachable or timed out.
    Never raises for a request or response problem.
    """
    buf = io.BytesIO()
    pil.convert("RGBA").save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    payload = {
        "model": PICTURE_DESCRIPTION_MODEL,
        "seed": PICTURE_DESCRIPTION_SEED,
        "temperature": PICTURE_DESCRIPTION_TEMPERATURE,
        "max_tokens": PICTURE_DESCRIPTION_MAX_TOKENS,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                {"type": "text", "text": PICTURE_DESCRIPTION_PROMPT},
            ],
        }],
    }
    try:
        response = _vlm_post(url, payload)
    except _VLM_CONNECTION_ERRORS as exc:
        return "", f"request failed: {exc}", True
    except httpx.HTTPError as exc:
        return "", f"request failed: {exc}", False
    if not response.is_success:
        return "", f"HTTP {response.status_code}: {response.text[:300]}", False
    try:
        message = response.json()["choices"][0].get("message") or {}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
        return "", f"unparsable response: {exc}", False
    return (message.get("content") or "").strip(), None, False


def _vlm_post(url: str, payload: dict) -> httpx.Response:
    """The HTTP call of _vlm_describe, on its own so that a test can replace the server."""
    return httpx.post(url, json=payload, timeout=PICTURE_DESCRIPTION_TIMEOUT_S)


def _describe_picture(
    url: str | None, pil: Any, where: str, breaker: _DescriptionBreaker, remaining: int,
) -> str | None:
    """
    The vision model's description of one picture, or None when it failed or was skipped. Never raises.

    A failure (no server configured, a request or HTTP error, an unparsable or empty answer) writes one warning line
    that begins 'picture description failed:', which the watchdog counts. The item is still indexed, with the
    picture's OCR text alone. `where` names the item and the picture in that line.

    Circuit breaker: a connection-level failure (server unreachable, refused, timed out) trips `breaker`. The line
    for that failure also says how many pictures of the item are left undescribed; once tripped, later pictures of
    the item get no request and no line (`remaining` is the count still to come, after this picture).
    """
    if breaker.tripped:
        logger.debug("picture description skipped (%s): the vision server failed earlier in this item", where)
        return None
    content, error, connection_level = "", None, False
    if not url:
        error = "no image_description.server_url configured"
    else:
        try:
            content, error, connection_level = _vlm_describe(url, pil)
        except Exception as exc:  # noqa: BLE001 - one picture must not stop the item
            error = f"unexpected error: {exc}"
    if error is None and not content:
        error = "empty description"
    if error is not None:
        if connection_level:
            breaker.tripped = True
            if remaining > 0:
                logger.warning(
                    "picture description failed: %s (%s); skipping description for the remaining %d picture(s) "
                    "of this item", error, where, remaining,
                )
            else:
                logger.warning("picture description failed: %s (%s)", error, where)
        else:
            logger.warning("picture description failed: %s (%s)", error, where)
        return None
    return content


def _join_picture_text(description: str | None, ocr_text: str) -> str:
    """The picture's text: description, a blank line, OCR text. Empty parts are dropped."""
    parts = [part.strip() for part in (description or "", ocr_text or "") if part and part.strip()]
    return "\n\n".join(parts)


def _picture_record(
    pil: Any, page: int, image_url: str | None, where: str, breaker: _DescriptionBreaker, remaining: int,
) -> PictureRecord:
    """
    OCR and describe one picture that has already passed the filter (_qualifies_picture).

    An OCR failure is logged and leaves the description to stand alone. A description failure is logged by
    _describe_picture and leaves the OCR text alone, so the item is still indexed.
    """
    try:
        ocr_text = _ocr_picture(pil)
    except Exception as exc:  # noqa: BLE001 - OCR failure is logged, the picture is still described
        logger.warning("picture OCR failed: %s (%s)", exc, where)
        ocr_text = ""
    description = _describe_picture(image_url, pil, where, breaker, remaining)
    # The breaker trips only on a connection-level failure (unreachable server, timeout), and once tripped every later
    # picture of the item is skipped. So a missing description with a tripped breaker means the server was unavailable,
    # not that it answered badly for this picture.
    unavailable = description is None and breaker.tripped
    return PictureRecord(
        page=page,
        text=_join_picture_text(description, ocr_text),
        generated=description is not None,
        unavailable=unavailable,
    )


def _document_pictures(
    doc: Any,
    image_url: str | None,
    where: str,
    *,
    breaker: _DescriptionBreaker | None = None,
    picture_offset: int = 0,
) -> list[PictureRecord]:
    """
    The qualifying pictures of a converted document, in document order. Page from the picture's provenance.

    `breaker` is the item's circuit breaker; None makes a new one. `picture_offset` numbers the pictures of a document
    window after the pictures of the windows before it, so that the lines and `where` text name the item's own picture
    numbers. The defaults give the whole-item behaviour.
    """
    candidates: list[tuple[Any, int, str]] = []
    for n, pic in enumerate(doc.pictures):
        number = n + picture_offset
        pil = _picture_pil(doc, pic)
        if pil is None:
            logger.info("picture without an image skipped (%s picture %d)", where, number)
            continue
        label = _picture_label(pic)
        if not _qualifies_picture(pil, label):
            logger.info(
                "picture not indexed (%s picture %d): size %sx%s, class %s", where, number, pil.size[0], pil.size[1], label,
            )
            continue
        page = pic.prov[0].page_no if pic.prov else 0
        candidates.append((pil, page, f"{where} picture {number}"))
    if breaker is None:
        breaker = _DescriptionBreaker()
    return [
        _picture_record(pil, page, image_url, pic_where, breaker, len(candidates) - i - 1)
        for i, (pil, page, pic_where) in enumerate(candidates)
    ]


def _classify_image(pil: Any) -> str | None:
    """
    docling's top label for a whole image: the class with the highest confidence, as _picture_label reads it for a
    picture of a document. None when the classifier returns no prediction. Raises on a classifier failure.
    """
    from docling.models.inference_engines.image_classification import ImageClassificationEngineInput

    classifier = _get_picture_classifier()
    output = classifier.engine.predict_batch([ImageClassificationEngineInput(image=pil.convert("RGB"))])[0]
    if not output.label_ids:
        return None
    labels = classifier.engine.get_label_mapping()
    best_id, _score = max(zip(output.label_ids, output.scores), key=lambda pair: pair[1])
    return labels[best_id]


def _image_file_pictures(file_path: str, image_url: str | None, where: str) -> list[PictureRecord]:
    """
    A standalone image file is one picture, on page 0. It passes the same filter as a picture of a document: the size
    check, then docling's top classification against PICTURE_SKIP_CLASSES. A skipped image yields no picture, and the
    item then has no text and no picture, which ingest_content records as a completed item with zero chunks.
    """
    from PIL import Image

    with Image.open(file_path) as img:
        pil = img.convert("RGB")
    if min(pil.size) < PICTURE_MIN_DIMENSION_PX:
        logger.info("picture not indexed (%s): size %sx%s", where, pil.size[0], pil.size[1])
        return []
    label = _classify_image(pil)
    if not _qualifies_picture(pil, label):
        logger.info("picture not indexed (%s): size %sx%s, class %s", where, pil.size[0], pil.size[1], label)
        return []
    return [_picture_record(pil, 0, image_url, where, _DescriptionBreaker(), 0)]


def _docling_window(
    file_path: str,
    file_type: str,
    page_range: tuple[int, int],
    image_url: str | None,
    where: str,
    breaker: _DescriptionBreaker,
    picture_offset: int,
) -> tuple[Any, list[PictureRecord]]:
    """
    Convert one page window of a pdf or pptx with docling: return (docling document, its qualifying pictures).

    Used by big-file intake (D88): a window is one child job, and its document is joined with the other windows by the
    caller (ragnart.conversion.join_windows, DoclingDocument.concatenate, exported once with the same blocked_meta_names
    as _docling_markdown). The pictures are taken here, with `breaker` and `picture_offset` passed through to
    _document_pictures, and then the page and picture images are dropped from the document, so the document can be
    serialised without them. No python-pptx fallback: a conversion failure raises for the caller to classify.
    Raises ValueError for any other file type.
    """
    if file_type not in ("pdf", "pptx"):
        raise ValueError(f"page windows are for pdf and pptx, not {file_type!r}")
    result = _get_converter().convert(source=str(Path(file_path)), page_range=page_range)
    doc = result.document
    pictures = _document_pictures(doc, image_url, where, breaker=breaker, picture_offset=picture_offset)
    for pic in doc.pictures:
        pic.image = None
    for page in doc.pages.values():
        page.image = None
    return doc, pictures


def _parse_document(
    file_path: str, file_type: str, image_description_url: str | None = None, where: str = "item",
) -> ParsedDocument:
    """
    Parse one item into its text and its qualifying pictures. Synchronous; callers use asyncio.to_thread().

    A docling type takes ONE conversion for both: the markdown is the p1 export, unchanged, and the pictures come
    from the same document. A standalone image is one picture. Every other type is text only.
    `where` names the item in the warning lines.
    """
    if file_type == "url":
        raise ValueError("a .url item is fetched by its connector, not parsed as a file")
    if file_type in _IMAGE_TYPES:
        return ParsedDocument("", _image_file_pictures(file_path, image_description_url, where))
    if file_type == "html":
        # Pixel-less placeholders only (amendment A2): no picture is extracted, classified or described.
        return ParsedDocument(_html_markdown(file_path), [])
    if file_type in _DOCLING_TYPES:
        markdown, doc = _docling_markdown(file_path, file_type)
        pictures = _document_pictures(doc, image_description_url, where) if doc is not None else []
        return ParsedDocument(markdown, pictures)
    return ParsedDocument(_parse_to_text(file_path, file_type), [])


def _is_text_like_type(raw_file_type: str) -> bool:
    """
    True when a file of this declared type is read directly as UTF-8 text.

    The rule by type alone, schema.is_text_like_type: docling types, image types, the ipynb and jsonl parsers and the
    url parser are not text-like; any other type is. html is docling-parsed but stays text-like here (its parser kind
    is html, see schema.FILE_TYPES). is_text_like_path() adds the key-prefix rules on top of this, and ingest_content()
    uses it directly, because an endpoint upload's type comes from its request, not from a file name.
    """
    return _is_text_like_file_type(raw_file_type)


# The types a .url part may be, once fetched (_parse_connector_item). The docling and image types, html and ipynb, and the
# text types. A fetched 'url' part is refused (no chains of shortcuts), and so is any other type not listed here.
# _URL_TARGET_TEXT_TYPES and _URL_TARGET_TYPES are ragnart/schema.py URL_TARGET_TEXT_TYPES and URL_TARGET_TYPES.


class _IgnoredItem(Exception):
    """
    A fetched item that an admission cap refuses (rag.admission.max_parts_per_item, rag.conversion.fetch_max_total_bytes).
    _admit_and_parse_spool returns its reason, and ingest_content records the item as ignored with that reason.
    """

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _positive_setting(section: dict, name: str, default: float, dotted: str) -> float:
    value = section.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
        raise ValueError(f"{dotted} must be a number above 0, not {value!r}")
    return value


def _connector_limits(rag_cfg: dict) -> tuple[float, int, int]:
    """
    Return (fetch_timeout_s, max_parts, max_total_bytes) for a connector item. The two caps come from url_fetch.item_caps,
    the definition a connector reads too. fetch_timeout_s is rag.conversion.fetch_timeout_s (default 300). A key that is
    not a number above 0 raises ValueError naming it.
    """
    from . import url_fetch

    conversion_cfg = rag_cfg.get("conversion") or {}
    timeout_s = _positive_setting(conversion_cfg, "fetch_timeout_s", 300.0, "rag.conversion.fetch_timeout_s")
    max_parts, max_total_bytes = url_fetch.item_caps(rag_cfg)
    return timeout_s, max_parts, max_total_bytes


def _path_in_folder(path: str, folder: str) -> Path | None:
    """The resolved path (symbolic links followed) when it lies inside folder, else None. A path that cannot be resolved is None."""
    try:
        resolved = Path(path).resolve()
        return resolved if resolved.is_relative_to(Path(folder).resolve()) else None
    except (OSError, ValueError):
        return None


def _part_failure_reason(exc: Exception, conversion: "ConversionContext | None") -> str:
    """The reason a part is skipped for a permanent parse error: the unprocessable reason, else the error's message."""
    if conversion is not None:
        # Imported here: ragnart.conversion needs psutil, and an unprocessable item only comes from a conversion.
        from .conversion import UnprocessableError

        if isinstance(exc, UnprocessableError):
            return f"unprocessable: {exc.reason}"
    return str(exc) or type(exc).__name__


def _is_transient_error(exc: BaseException) -> bool:
    """True for a timeout or a dropped connection, and for a fetch that may pass on its own (intake_worker._is_transient)."""
    # Imported here: the intake worker imports this module.
    from .intake_worker import _is_transient

    return _is_transient(exc)


@dataclass(frozen=True)
class PartSpool:
    """
    One part of a multi-part item, already on disk (D91). spool_path is the part's file, inside the folder the parts
    were written to. file_type is the part's declared type, part_uri the identity its connector or sender gave it, and
    title its title, None when there is none. The same record serves a fetched .url item and a multi-part upsert.
    """

    spool_path: str
    file_type: str
    part_uri: str
    title: str | None = None


def _check_part_caps(parts: list[PartSpool], folder: str, *, max_parts: int, max_total_bytes: int) -> None:
    """
    The item caps of a multi-part item: more than max_parts parts, or more than max_total_bytes in the part files, raise
    _IgnoredItem with the reason. Checked before any part is hashed or parsed (_parse_connector_item, _parse_parts).
    """
    if len(parts) > max_parts:
        raise _IgnoredItem(f"too many parts: {len(parts)} > {max_parts} part cap")
    total_bytes = 0
    for part in parts:
        resolved = _path_in_folder(str(part.spool_path), folder)
        if resolved is not None and resolved.is_file():
            total_bytes += resolved.stat().st_size
    if total_bytes > max_total_bytes:
        raise _IgnoredItem(f"too large: {total_bytes} bytes fetched > {max_total_bytes} byte cap")


async def _parse_parts(
    parts: list[PartSpool],
    folder: str,
    image_description_url: str | None,
    where: str,
    *,
    max_parts: int,
    max_total_bytes: int,
    conversion: "ConversionContext | None",
    rag_cfg: dict,
) -> tuple[list[DocumentPart], list[dict]]:
    """
    Admit and parse the parts of one multi-part item, each on its own. This is the one per-part code path, shared by a
    fetched .url item (_parse_connector_item) and a multi-part upsert (ingest_content with parts).

    Caps first: more than max_parts parts, or more than max_total_bytes in the part files, raise _IgnoredItem with the
    reason. Then each part on its own: a part with no part URI, or whose path lies outside folder once links are resolved,
    is refused; a part whose type is not a parseable target type is skipped with "unsupported item type: <type>"; a part
    that fails the admission checks, or whose parse fails permanently, is skipped with its reason. A part whose conversion
    is unprocessable is skipped with "unprocessable: <reason>", and the other parts still count. A transient error
    propagates, so the item is requeued.

    Returns the parsed parts in order, each with part_index its position in parts (so a skipped part leaves a gap), and the
    skipped entries {part_uri, file_type, reason}. When no part parses, raises ValueError("no part could be parsed: ...").
    """
    _check_part_caps(parts, folder, max_parts=max_parts, max_total_bytes=max_total_bytes)

    max_text_bytes, fffd_threshold, _max_chunks = _admission_limits(rag_cfg)
    parsed_parts: list[DocumentPart] = []
    skipped: list[dict] = []
    for index, part in enumerate(parts):
        part_uri = part.part_uri if isinstance(part.part_uri, str) else ""
        file_type = str(part.file_type).lstrip(".").lower()
        resolved = _path_in_folder(str(part.spool_path), folder)
        parsed = None
        if not part_uri.strip():
            reason = "the part has no part URI"
        elif file_type not in _URL_TARGET_TYPES:
            reason = f"unsupported item type: {file_type}"
        elif resolved is None:
            reason = "the part's path is outside the fetch folder"
        elif not resolved.is_file():
            reason = "the part's file is missing"
        else:
            reason = None
            try:
                parsed, reason = await _admit_and_parse_spool(
                    str(resolved), file_type, max_text_bytes, fffd_threshold,
                    image_description_url, where, conversion=conversion, rag_cfg=rag_cfg,
                )
            except Exception as exc:  # noqa: BLE001 - classified below: transient propagates, the rest skips the part
                if _is_transient_error(exc):
                    raise
                reason = _part_failure_reason(exc, conversion)
        if reason is not None:
            skipped.append({"part_uri": part_uri, "file_type": file_type, "reason": reason})
            logger.warning("Skipping part %s of %s — %s", part_uri or index, where, reason)
            continue
        parsed_parts.append(DocumentPart(
            text=parsed.text,
            pictures=parsed.pictures,
            part_uri=part_uri,
            part_title=part.title,
            part_index=index,
            file_type=file_type,
        ))

    if not parsed_parts:
        raise ValueError("no part could be parsed: " + "; ".join(entry["reason"] for entry in skipped))
    return parsed_parts, skipped


async def _parse_submitted_parts(
    parts: list[PartSpool],
    folder: str,
    where: str,
    image_description_url: str | None,
    conversion: "ConversionContext | None",
    rag_cfg: dict,
) -> tuple[ParsedDocument | None, str | None]:
    """
    Parse a multi-part upsert's parts (ingest_content with parts). Returns (parsed, None), or (None, reason) when a cap
    ignores the item. The origin fields are not set here: a submitted item's origin is its key, which ingest_content
    writes from the request.
    """
    from . import url_fetch

    max_parts, max_total_bytes = url_fetch.item_caps(rag_cfg)
    try:
        document_parts, skipped = await _parse_parts(
            parts, folder, image_description_url, where,
            max_parts=max_parts, max_total_bytes=max_total_bytes, conversion=conversion, rag_cfg=rag_cfg,
        )
    except _IgnoredItem as exc:
        return None, exc.reason
    return ParsedDocument(
        "\n\n".join(part.text for part in document_parts),
        [],
        parts=document_parts,
        skipped_parts=skipped,
    ), None


async def _parse_connector_item(
    file_path: str,
    image_description_url: str | None,
    where: str,
    *,
    conversion: "ConversionContext | None" = None,
    rag_cfg: dict | None = None,
    prior_payload: dict | None = None,
) -> ParsedDocument:
    """
    Parse a .url item: read its target, fetch it through the connector that claims the target, and parse each part.

    The connector is chosen from the target's URI before anything is fetched (url_fetch.fetcher_for_uri). A shortcut
    that cannot be read, and a URI that no connector claims ("unsupported item type: no connector claims ..."), ignore
    the item with that reason (_IgnoredItem). The fetch runs in a thread of this process under
    rag.conversion.fetch_timeout_s, and writes its parts into a temporary folder that is removed on every path. A
    timeout raises TimeoutError, and a FetchTransientError is raised as it is; both are transient. A url_fetch.ItemGone
    or url_fetch.ItemAccessDenied, a capture.UnsupportedTypeError, or a ValueError from the fetcher (an unsupported link
    form, for example) ignores the item with the exception's text as the reason ("access denied: " is prefixed to an
    ItemAccessDenied). Any other fetch error is permanent and propagates. The result of the fetch is checked by
    url_fetch.check_fetched outside that handling, so a fetcher that breaks the connector contract still fails.

    Caps, checked right after the fetch: more than rag.admission.max_parts_per_item parts, or more than
    rag.conversion.fetch_max_total_bytes in part files, ignores the item with the reason (_IgnoredItem). A fetcher that
    raises url_fetch.ItemTooLarge from its listing, before any download, ignores the item the same way, with the
    exception's text as the reason.

    Each part is then handled on its own. A part whose path lies outside the folder, once links are resolved, is refused.
    A part whose type is not a parseable target type is skipped with "unsupported item type: <type>". A part that fails
    the admission checks, or whose parse fails permanently, is skipped with its reason. A part whose conversion is
    unprocessable is skipped with "unprocessable: <reason>", and the other parts still count. A transient error
    propagates, so the item is requeued. Every skipped part is recorded in skipped_parts with its part URI, its type
    and its reason. When no part parses, the item fails with ValueError("no part could be parsed: <reasons>").

    The origin fields carry the item's URI (FetchedItem.uri: the target URL for the web connector, the connector's canonical
    URI otherwise), the first parsed part's title, and the UTC ISO time of the fetch. The item stays keyed by the .url file.

    prior_payload is the stored point of this item (None when it has none). After the fetch, when the target matches it
    (_target_unchanged, D92), the parse stops with _Unchanged before any part is parsed. The target fields carry the
    fetched item's modified_at, version and the hash of its parts, for the points and the result.
    """
    from . import capture, url_fetch
    from .config import load_config, resolve_config_path

    rag = rag_cfg or {}
    timeout_s, max_parts, max_total_bytes = _connector_limits(rag)
    config_path = resolve_config_path()
    config = load_config(str(config_path))
    try:
        url = url_fetch.read_url_shortcut(file_path)
        fetcher = url_fetch.fetcher_for_uri(url, config, base_dir=config_path.parent)
    except ValueError as exc:
        # An unreadable shortcut, or a target that no connector claims: ignored with the reason.
        raise _IgnoredItem(str(exc)) from exc
    with tempfile.TemporaryDirectory(prefix="ragnart-url-", ignore_cleanup_errors=True) as fetch_dir:
        try:
            raw_item = await asyncio.wait_for(asyncio.to_thread(fetcher, url, fetch_dir), timeout=timeout_s)
        except url_fetch.ItemTooLarge as exc:
            # A connector's listing showed the item over a cap: ignored with the reason, as core's own caps are.
            raise _IgnoredItem(str(exc)) from exc
        except TimeoutError as exc:
            raise TimeoutError(f"the fetch of {url} did not finish within {timeout_s:g} s") from exc
        except url_fetch.ItemAccessDenied as exc:
            raise _IgnoredItem(f"access denied: {exc}") from exc
        except (url_fetch.ItemGone, capture.UnsupportedTypeError, ValueError) as exc:
            # A target that is gone, an unsupported media type, or a link form the fetcher does not support.
            raise _IgnoredItem(str(exc)) from exc
        # Outside the handling above: a fetcher that breaks the connector contract is a failure, not an ignored item.
        item = url_fetch.check_fetched(raw_item, url)
        fetched_at = datetime.now(timezone.utc).isoformat()
        if not item.parts:
            raise ValueError(f"no part was fetched ({url})")
        parts = [
            PartSpool(str(part.path), part.file_type, part.part_uri if isinstance(part.part_uri, str) else "", part.title)
            for part in item.parts
        ]
        # The caps come before the hash, so an over-cap fetch is ignored without being read in full (_parse_parts checks again).
        _check_part_caps(parts, fetch_dir, max_parts=max_parts, max_total_bytes=max_total_bytes)
        target_hash = await asyncio.to_thread(_target_hash, item.parts)
        if _target_unchanged(prior_payload, item.uri, target_hash):
            raise _Unchanged(item.modified_at, item.version)
        parsed_parts, skipped = await _parse_parts(
            parts, fetch_dir, image_description_url, where,
            max_parts=max_parts, max_total_bytes=max_total_bytes, conversion=conversion, rag_cfg=rag,
        )
    # The URL's text: a data URI in any part (HTML or not) is dropped before the text is chunked (_drop_data_uris).
    parsed_parts = [replace(part, text=_drop_data_uris(part.text)) for part in parsed_parts]
    return ParsedDocument(
        "\n\n".join(part.text for part in parsed_parts),
        [],
        origin_uri=item.uri,
        origin_title=parsed_parts[0].part_title,
        origin_at=fetched_at,
        parts=parsed_parts,
        skipped_parts=skipped,
        target_modified_at=item.modified_at,
        target_version=item.version,
        target_hash=target_hash,
    )


def is_text_like_path(file_path: str) -> bool:
    """
    True when ingest reads the file directly as UTF-8 text.

    Text-like files are not docling, ipynb, jsonl, opencode or claude-session sources.
    Only these get the size cap, the NUL sniff and the replacement-character check.
    Shared with utils/rag_purge_rescan.py so both tools apply one definition.
    """
    raw_file_type = Path(file_path).suffix.lstrip(".").lower()
    return (
        not file_path.startswith("opencode://")
        # A claude-session key has no file suffix, so without this it would look text-like.
        and not file_path.startswith("claude-session://")
        and _is_text_like_type(raw_file_type)
    )


def fffd_ratio(text: str) -> float:
    """
    Fraction of U+FFFD (replacement) characters in the decoded text.

    The UTF-8 decoder emits U+FFFD for undecodable bytes, so a high ratio means binary.
    Shared with utils/rag_purge_rescan.py so both tools apply one definition.
    """
    return text.count("\ufffd") / max(len(text), 1)


# ---------------------------------------------------------------------------
# Token-based chunking
# ---------------------------------------------------------------------------

def _split_tokens(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text into token-bounded chunks with overlap. Preserves order."""
    tokens = _encode(text)
    if not tokens:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))
        chunks.append(_enc.decode(tokens[start:end]))
        if end == len(tokens):
            break
        start += chunk_size - overlap
    return chunks


def _chunk_parent_child(text: str) -> list[tuple[str, str]]:
    """
    Split text using the parent-child strategy.

    Each parent (~1000 tok) is split into smaller children (~250 tok).
    The child is what gets embedded (precise similarity); the parent is
    stored in the Qdrant payload and returned to the LLM for richer context.

    Returns: list of (child_text, parent_text) pairs.
    """
    pairs: list[tuple[str, str]] = []
    for parent in _split_tokens(text, _PARENT_CHUNK_SIZE, _PARENT_CHUNK_OVERLAP):
        for child in _split_tokens(parent, _CHILD_CHUNK_SIZE, _CHILD_CHUNK_OVERLAP):
            pairs.append((child, parent))
    return pairs


def _chunk_flat(text: str) -> list[tuple[str, str]]:
    """
    Flat chunking for compact files (PPTX, short TXT, YAML, CSV).

    Returns (chunk, chunk) pairs — parent == child (no extra context layer).
    """
    return [(c, c) for c in _split_tokens(text, _FLAT_CHUNK_SIZE, _FLAT_CHUNK_OVERLAP)]


def _chunk_entries(
    text: str,
    file_type: str,
    pictures: list[PictureRecord],
    part: DocumentPart | None,
) -> tuple[list[tuple[str, str, PictureRecord | None, DocumentPart | None]], str]:
    """
    Chunk one text, then its picture texts, into entries (child, parent, picture or None, part or None).

    The text is chunked by _select_chunks with file_type. Returns the entries and the strategy label.
    """
    pairs, strategy = _select_chunks(text, file_type)
    entries: list[tuple[str, str, PictureRecord | None, DocumentPart | None]] = [
        (child, parent, None, part) for child, parent in pairs
    ]
    for record in pictures:
        if record.text.strip():
            entries.extend((child, parent, record, part) for child, parent in _chunk_flat(record.text))
    return entries, strategy


def _select_chunks(text: str, file_type: str) -> tuple[list[tuple[str, str]], str]:
    """
    Choose chunking strategy and return (pairs, strategy_label).

    Flat when:
      - file_type is always flat (schema.flat_chunked_types(): pptx, csv, yaml, yml), OR
      - document is short (< _SHORT_DOC_TOKENS tokens).
    Parent-child for everything else.
    """
    if file_type in _flat_chunked_types():
        return _chunk_flat(text), "flat"
    if len(_encode(text)) < _SHORT_DOC_TOKENS:
        return _chunk_flat(text), "flat(short)"
    return _chunk_parent_child(text), "parent-child"


# ---------------------------------------------------------------------------
# Admission rules, used by ingest_content for every item it receives.
#
# Each helper returns the reason an item is ignored, or None when the item passes. The reason
# text is what the queue (mark_ignored) or the intake row (admission_reason) records, so both
# paths write the same wording for the same rule.
# ---------------------------------------------------------------------------

def _admission_limits(rag_cfg: dict) -> tuple[int, float, int]:
    """
    Return (max_text_bytes, fffd_threshold, max_chunks) from rag_cfg["admission"].

    Code defaults apply when a key is absent.
    """
    admission_cfg = rag_cfg.get("admission", {})
    max_text_bytes = admission_cfg.get("max_text_file_size_bytes", 5_000_000)
    fffd_threshold = admission_cfg.get("fffd_ratio_threshold", 0.005)
    max_chunks = admission_cfg.get("max_chunks_per_item", 5000)
    return max_text_bytes, fffd_threshold, max_chunks


def _size_cap_reason(size_bytes: int, max_text_bytes: int) -> str | None:
    """Size cap for a text-like file, checked from its size before it is read at all."""
    if size_bytes > max_text_bytes:
        return f"too large: {size_bytes} bytes > {max_text_bytes} byte cap"
    return None


def _replacement_reason(text: str, fffd_threshold: float) -> str | None:
    """Replacement-character check for a text-like file, on the decoded text. A high ratio means binary."""
    replacement_ratio = fffd_ratio(text)
    if replacement_ratio > fffd_threshold:
        return f"binary: {replacement_ratio:.1%} replacement chars"
    return None


def _printable_reason(text: str) -> str | None:
    """
    Printable-ratio gate for parsed text, applied to every item type.

    Documents below GATE_THRESHOLD are binary or corrupt. The rule lives in textquality.py so
    that ingest and the purge tool cannot drift apart.
    """
    printable = printable_ratio(text)
    if printable < GATE_THRESHOLD:
        return f"binary content: {printable:.0%} printable chars"
    return None


def _chunk_cap_reason(chunk_count: int, max_chunks: int) -> str | None:
    """Chunk cap, applied to every item type before any embedding happens."""
    if chunk_count > max_chunks:
        return f"too large: {chunk_count} chunks > {max_chunks} chunk cap"
    return None


def item_filter(source_id: str, key: str) -> Filter:
    """
    Return the Qdrant filter that selects the points of one item: one source, one key.

    Both conditions are required. A key alone is not enough to name an item, because another
    source could hold the same key string. The source_id is matched exactly, as stored.
    """
    return Filter(
        must=[
            FieldCondition(key=FIELD_SOURCE_ID, match=MatchValue(value=source_id)),
            FieldCondition(key=FIELD_SOURCE_PATH, match=MatchValue(value=key)),
        ]
    )


# ---------------------------------------------------------------------------
# Content-based ingestion for endpoint items (v0.3 session B1)
#
# An endpoint item is identified by the source it was submitted to and by its key. The key is an
# opaque string here: it is never opened as a file, and its prefix never decides the source. The
# caller passes the source id, taken from the authenticated request. Admission, parsing, chunking,
# embedding and the point payload are described on ingest_content. There is no StateDB: the intake
# worker records the result on the intake row.
# ---------------------------------------------------------------------------

# A declared file type becomes the suffix of a temporary link during parsing, so it must be a
# plain word. A dot or a slash could name a path outside the parse directory.
_FILE_TYPE_PATTERN = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class IngestResult:
    """
    What ingest_content did with one endpoint item.

    status:           'completed' (points written, or nothing to write) or 'ignored' (an admission
                      rule refused the item; reason says which). 'failed' is never returned here:
                      when ingest_content raises, the intake worker records the request as failed.
    reason:           the admission reason when ignored, else None.
    chunk_count:      points written (0 when ignored or empty).
    content_hash:     MD5 of the uploaded bytes, or of the text as UTF-8. None when no hash was
                      taken (ignored items and items with no chunks).
    pipeline_version: the pipeline version the points carry.
    changed:          for a .url item fetched by its connector, and for a multi-part upload (D92): True when the
                      item was reindexed, False when its target was unchanged (nothing re-chunked or re-embedded).
                      None for every other item and for an ignored one.
    target_modified_at, target_version: the fetched target's time and version as its connector reported them
                      (the fresh fetch, on an unchanged item too); None when there is no fetch or none was reported.
    """

    status: Literal["completed", "ignored", "failed"]
    reason: str | None
    chunk_count: int
    content_hash: str | None
    pipeline_version: str
    changed: bool | None = None
    target_modified_at: str | None = None
    target_version: str | None = None


class _Unchanged(Exception):
    """
    Raised inside a .url parse when the fetched target matches what the registry stored for the item (D92).

    Not an error: ingest_content catches it and returns an unchanged result, so no part is parsed or embedded and no
    point is written. It carries the fresh fetch's time and version, which the result reports.
    """

    def __init__(self, modified_at: str | None, version: str | None):
        super().__init__("target unchanged")
        self.modified_at = modified_at
        self.version = version


# The stored point fields read to decide whether a .url target is unchanged (D92).
_STORED_TARGET_FIELDS = [FIELD_ORIGIN_URI, FIELD_PIPELINE_VERSION, FIELD_TARGET_HASH, FIELD_CONTENT_HASH]


def _stored_item_payload(qdrant_client: QdrantClient, collection_name: str, source_id: str, key: str) -> dict | None:
    """
    The payload of one stored point of the item (item_filter), or None when the item has no points.

    Every point of an item carries the same origin, pipeline version and target hash, so one point is enough.
    """
    points, _next_offset = qdrant_client.scroll(
        collection_name=collection_name,
        scroll_filter=item_filter(source_id, key),
        with_payload=_STORED_TARGET_FIELDS,
        with_vectors=False,
        limit=1,
    )
    return points[0].payload if points else None


def _target_hash(parts: list) -> str:
    """
    MD5 over a fetched item's parts, in fetch order: each part's identity (its part URI and file type) and its bytes.

    Each piece is length-prefixed, so no two different sequences of parts hash alike. The part's title and the file name
    in the fetch folder are left out: neither is content of the target. Used only to tell whether a target changed (D92).
    """
    digest = hashlib.md5()
    for part in parts:
        identity = json.dumps([part.part_uri, part.file_type], ensure_ascii=False).encode("utf-8")
        digest.update(len(identity).to_bytes(8, "big") + identity)
        size = os.path.getsize(part.path)
        digest.update(size.to_bytes(8, "big"))
        with open(part.path, "rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
    return digest.hexdigest()


def _target_unchanged(prior: dict | None, uri: str, target_hash: str) -> bool:
    """
    True only when every condition of D92 holds: a stored point exists, its origin is this canonical URI, it was written
    by the current pipeline, and its target hash equals the fresh one. Anything else is a change (the safe direction).
    A stored point without a target hash (written before migration 11's payload fields) is always a change.
    """
    return (
        prior is not None
        and prior.get(FIELD_ORIGIN_URI) == uri
        and prior.get(FIELD_PIPELINE_VERSION) == CURRENT_PIPELINE_VERSION
        and prior.get(FIELD_TARGET_HASH) is not None
        and prior.get(FIELD_TARGET_HASH) == target_hash
    )


def _declared_file_type(file_type: str) -> str:
    """
    Return a declared file type in canonical form: lowercase, no leading dot, a plain word.

    Raises ValueError for anything else. The declared type is used as a file suffix when the spool
    file is parsed, so an unchecked value could name a path outside the parse directory.
    """
    raw_file_type = file_type.lstrip(".").lower()
    if not _FILE_TYPE_PATTERN.fullmatch(raw_file_type):
        raise ValueError(f"invalid file type {file_type!r}: use letters and digits only")
    return raw_file_type


def _is_supervised_type(raw_file_type: str) -> bool:
    """
    True when the parse of this declared type uses docling (or the picture pipeline of an image), so that a caller
    with a ConversionContext runs it in a supervised child (D88): pdf, docx, pptx, xlsx, the image types and html. Every
    other type is parsed in process. A .url item is not a supervised type: its fetch runs in the parent, and each of its
    parts is parsed by its own type (_parse_connector_item).
    """
    return (
        raw_file_type in _DOCLING_TYPES
        or raw_file_type in _IMAGE_TYPES
        or raw_file_type == "html"
    )


def _delete_item_points(
    qdrant_client: QdrantClient,
    collection_name: str,
    source_id: str,
    key: str,
    keep_ids: list[str] | None = None,
) -> None:
    """
    Delete the points of one item (item_filter), except those whose ids are in keep_ids.

    With keep_ids None or empty, every point of the item goes. With keep_ids, the filter adds a must_not HasId
    condition, so the points just written survive. Called only on a final outcome (D88): an ignored or unprocessable
    item, a completed item (after its upsert, with the ids it wrote, or with no ids when it has no chunks). Any other
    failure deletes nothing, so the item keeps its old points. Search can briefly see old and new points together
    during the swap, between the upserts and this delete.
    """
    item = item_filter(source_id, key)
    flt = Filter(must=item.must, must_not=[HasIdCondition(has_id=list(keep_ids))]) if keep_ids else item
    qdrant_client.delete(
        collection_name=collection_name,
        points_selector=FilterSelector(filter=flt),
        wait=True,
    )


async def _parse_one(
    file_path: str,
    file_type: str,
    image_description_url: str | None = None,
    where: str = "item",
    *,
    conversion: "ConversionContext | None" = None,
) -> ParsedDocument:
    """
    Parse one file by its file type. file_path must be named by that type (its suffix is the type), because docling
    chooses a format from the file name. _parse_spool makes that link for a spool file, and a connector item's parts
    are parsed through it too.

    With conversion None, every type is parsed in process by _parse_document (the tests and the tools). With a
    ConversionContext (D88), a type that uses docling (_is_supervised_type) is converted by
    ragnart.conversion.convert_item in a supervised child, and every other type is still parsed in process. The
    child's ordinary errors propagate as ConversionError with the child's message, and convert_item raises
    UnprocessableError when the item cannot be converted within the budget.
    """
    if conversion is None or not _is_supervised_type(file_type):
        return await asyncio.to_thread(_parse_document, file_path, file_type, image_description_url, where)
    # Imported here: ragnart.conversion needs psutil, which the ingestion side does not install.
    from . import conversion as conversion_module

    return await asyncio.to_thread(
        conversion_module.convert_item,
        conversion.supervisor,
        conversion.slot_index,
        file_path=file_path,
        file_type=file_type,
        key=where,
        size_bytes=Path(file_path).stat().st_size,
        image_description_url=image_description_url,
        where=where,
        split_min_pages=conversion.split_min_pages,
    )


async def _parse_spool(
    spool_path: str,
    raw_file_type: str,
    image_description_url: str | None = None,
    where: str = "item",
    *,
    conversion: "ConversionContext | None" = None,
    rag_cfg: dict | None = None,
    prior_payload: dict | None = None,
) -> ParsedDocument:
    """
    Parse a spool file by its declared file type, not by a file name.

    A .url spool file is a connector item: its target is fetched and each part parsed (_parse_connector_item). Any other
    type: the spool file is linked, inside a temporary directory, to a name whose suffix is the declared type, and
    _parse_one parses that link. The spool file itself is not moved or renamed. The temporary directory is removed when
    the parse ends, whether or not it succeeded.
    """
    if raw_file_type == "url":
        return await _parse_connector_item(
            spool_path, image_description_url, where, conversion=conversion, rag_cfg=rag_cfg,
            prior_payload=prior_payload,
        )
    # A symlink target is resolved from the link's own directory when it is relative, so the target
    # is made absolute first.
    target = Path(spool_path).absolute()
    with tempfile.TemporaryDirectory(prefix="ragnart-parse-") as link_dir:
        link_path = Path(link_dir) / f"document.{raw_file_type}"
        os.symlink(target, link_path)
        return await _parse_one(
            str(link_path), raw_file_type, image_description_url, where, conversion=conversion,
        )


async def _admit_and_parse_spool(
    spool_path: str,
    raw_file_type: str,
    max_text_bytes: int,
    fffd_threshold: float,
    image_description_url: str | None = None,
    where: str = "item",
    *,
    conversion: "ConversionContext | None" = None,
    rag_cfg: dict | None = None,
    prior_payload: dict | None = None,
) -> tuple[ParsedDocument | None, str | None]:
    """
    Run the bytes admission checks, and parse the spool file.

    Order: size cap, NUL sniff (text-like files only, before any parse), parse, then the
    replacement-character check (text-like files only). Returns (parsed, None) when the item
    passes, or (None, reason) when it is ignored: by these checks, or by a cap on a connector item's fetch
    (_IgnoredItem). conversion and rag_cfg are passed to _parse_spool.
    """
    text_like = _is_text_like_type(raw_file_type)
    if text_like:
        size_reason = _size_cap_reason(Path(spool_path).stat().st_size, max_text_bytes)
        if size_reason is not None:
            return None, size_reason
        nul_reason = sniff_binary_text(Path(spool_path))
        if nul_reason is not None:
            return None, nul_reason

    try:
        parsed = await _parse_spool(
            spool_path, raw_file_type, image_description_url, where, conversion=conversion, rag_cfg=rag_cfg,
            prior_payload=prior_payload,
        )
    except _IgnoredItem as exc:
        return None, exc.reason

    if text_like:
        replacement_reason = _replacement_reason(parsed.text, fffd_threshold)
        if replacement_reason is not None:
            return None, replacement_reason
    return parsed, None


def _uri_file_name(uri: str) -> str:
    """
    The name shown on a hit for an item keyed by a URI: the last non-empty segment of its path.

    The path is what follows the authority (the part after 'scheme://host'). A URI with no path names its authority.
    """
    rest = uri.partition("://")[2]
    segments = [segment for segment in rest.split("/")[1:] if segment]
    if segments:
        return segments[-1]
    authority = [segment for segment in rest.split("/") if segment]
    return authority[0] if authority else uri


def _filesystem_source_type(key: str) -> str:
    """
    The source_type of a filesystem item: 'collateral' for a managed piece of collateral, otherwise 'file'.

    A managed key is 'ragnart://<project id>/<relative path>' (docs/RAGNART-design.md §7.3). When the path after
    the project id starts with 'collateral/', the item is collateral. Every other key, including a managed file
    under resources/ and every plain NAS path, is an ordinary 'file'.
    """
    if key.startswith(RAGNART_KEY_PREFIX):
        # Split once: the project id, then the path inside the project.
        parts = key[len(RAGNART_KEY_PREFIX):].split("/", 1)
        if len(parts) == 2 and parts[1].startswith("collateral/"):
            return "collateral"
    return "file"


async def _unchanged_result(
    *,
    qdrant_client: QdrantClient,
    collection_name: str,
    source_id: str,
    key: str,
    connector: str,
    spool_path: str,
    prior_payload: dict,
    unchanged: _Unchanged,
) -> IngestResult:
    """
    The result of a .url item whose target is unchanged (D92): no point is written or deleted, except the content hash.

    The item's pointer is the uploaded bytes. When they differ from the stored content hash (the pointer changed, the
    target did not), the hash on the item's points is set to the new one by a payload-only update, and nothing else is
    touched. A submitted bytes item has no pointer hash (its result carries none), so it is never updated here.
    The chunk count is the stored one. The target time and version are the fresh fetch's, not written to the points.
    """
    # Accepted: only a filesystem-connector pointer refreshes its stored hash (notebook and NAS .url uploads use it).
    content_hash = None
    if connector == CONNECTOR_FILESYSTEM:
        _size_bytes, content_hash = await asyncio.to_thread(hash_file, spool_path)
        if content_hash != prior_payload.get(FIELD_CONTENT_HASH):
            qdrant_client.set_payload(
                collection_name=collection_name,
                payload={FIELD_CONTENT_HASH: content_hash},
                points=item_filter(source_id, key),
                wait=True,
            )
    chunk_count = qdrant_client.count(
        collection_name=collection_name, count_filter=item_filter(source_id, key), exact=True,
    ).count
    return IngestResult(
        "completed", None, chunk_count, content_hash, CURRENT_PIPELINE_VERSION,
        changed=False,
        target_modified_at=unchanged.modified_at,
        target_version=unchanged.version,
    )


async def ingest_content(
    *,
    source_id: str,
    key: str,
    owner: str,
    rag_cfg: dict,
    qdrant_client: QdrantClient,
    collection_name: str,
    connector: str = CONNECTOR_FILESYSTEM,
    spool_path: str | None = None,
    file_type: str | None = None,
    text: str | None = None,
    parts: list[PartSpool] | None = None,
    parts_dir: str | None = None,
    chat_meta: dict | None = None,
    embed_concurrency: int = 5,
    modified_at: str | None = None,
    tag: str = "",
    project_id: str = GLOBAL_PROJECT_ID,
    image_description_url: str | None = None,
    conversion: ConversionContext | None = None,
    retry_unavailable_descriptions: bool = False,
) -> IngestResult:
    """
    Parse, chunk, embed and upsert one endpoint item, replacing its earlier points.

    Old points are removed only on a final outcome (D88), so a failure never takes an item out of search:
      completed, with chunks: the new points are upserted, then the item's other points are deleted.
      completed, with no chunks, or ignored: the item's points are deleted.
      unprocessable (UnprocessableError): the item's points are deleted, and the error propagates unchanged.
      any other exception (a parse, embedding or Qdrant error): nothing is deleted.
    Search can briefly see old and new points together, between the upserts and the delete that removes the old ones.

    Pictures (p2): a document's pictures are classified, filtered, OCR'd and described before the item is embedded,
    and indexed as picture chunks after its text chunks. image_description_url is the picture-description server
    (image_description.server_url of the registry configuration). None means no server is configured, so every
    picture is indexed from its OCR text alone and each one logs a picture-description failure.

    Vision server unavailable: when a picture got no description because the server could not be reached or timed
    out (PictureRecord.unavailable), and retry_unavailable_descriptions is True, DescriptionUnavailableError is raised
    after the parse and before anything is written or deleted, so the intake worker can requeue the item with its old
    points intact. With retry_unavailable_descriptions False (the last attempt, the tests and the tools), the item is
    indexed: a picture with OCR text becomes an OCR-only chunk, a picture without OCR text gets no chunk, and one
    warning line counts both.

    Conversion (D88): with conversion None, every type is parsed in process (the tests and the tools). With a
    ConversionContext, every type that uses docling (pdf, docx, pptx, the image types, html) is converted in a
    supervised child process under the memory budget, by ragnart.conversion.convert_item, and the text-like types
    are still parsed in process. A child's ordinary error propagates with the child's message. A docling process
    does not give its memory back between documents, so the parent holds no docling memory: a child is recycled after
    a job above a threshold, and always after a split window or a resource failure, and the budget measures the
    children.

    The connector of the source says what the item is, and which content form it takes:
      filesystem  spool_path + file_type: uploaded bytes. The file type is the one the request
                  declared. The item is stored with source_type 'file' and that file_type, or with
                  source_type 'collateral' when its key is a managed collateral key (_filesystem_source_type).
                  Its content hash is the MD5 of the bytes, the same hash the NAS side computes for a file.
      claude_code text: a Claude Code session rendered by the sender. Not parsed. Stored with
                  source_type 'claude_session' and file_type 'claude_chat'. Its content hash is the
                  MD5 of the text as UTF-8 (B1 behaviour, unchanged).
      opencode    text: an OpenCode session rendered by the sender. Not parsed. Stored with
                  source_type 'opencode_session' and file_type 'opencode'. No content hash, as
                  No hash is stored for OpenCode content (it lives only in OpenCode's DB).
      a submitted connector (the web connector, or one the configuration declares) spool_path + file_type: uploaded
                  bytes, as the filesystem sends them.
                  The item is stored with source_type 'external' and its declared file_type. Its key is its URI,
                  and the origin_uri of the item is that key unless the request names one (it then equals the
                  key). The file name is the origin_title when the request gave one, else the last segment of the URI.

    Args:
        source_id:   The source the item belongs to, in its stored case. Taken from the
                     authenticated request by the intake worker, never from the key.
        key:         The item's key within the source. Matched as a string; never opened.
        owner:       The owner written to every point: the item's own owner, or the source's.
        rag_cfg:     config["rag"]: embedding model, Ollama URL and rag.admission caps.
        qdrant_client: Qdrant client for the documents collection.
        connector:   The source's connector: 'filesystem', 'claude_code', 'opencode', or a submitted connector (see above).
                     Default 'filesystem', so a caller that sends bytes need not name it.
        spool_path:  Path of the uploaded bytes (see above). Read, not removed: the caller removes it.
        file_type:   The declared type of the uploaded bytes, e.g. 'pdf', 'md'.
        text:        The rendered text (see above).
        parts:       A multi-part item of a submitted connector (D91): each PartSpool is one part, parsed and chunked by its own
                     type (_parse_parts). Its points carry the part fields, and the item's file_type is 'url'. Needs parts_dir,
                     the folder every part lies in; a part outside it is refused. Exclusive with spool_path and text.
        parts_dir:   The folder holding the parts. Required with parts, ignored otherwise.
        chat_meta:   Optional fields spread into every point: session_id, project, session_title
                     for chat text. The identity and freshness fields are written after it, so
                     they always win.
        embed_concurrency: Max parallel embedding requests for this item.
        modified_at: The item's modification time as an ISO-8601 UTC string, written unchanged to
                     every point. The API produces it as datetime.isoformat() of a UTC datetime.
                     None when the caller does not know it.
        tag:         The item's tag, written to every point. '' when the item has none.
        project_id:  The ragnart project the item attaches to, written to every point. 'global' when
                     the item attaches to none. The caller resolves it (the API checks it exists).
        retry_unavailable_descriptions: Raise DescriptionUnavailableError instead of indexing when the vision server
                     was unavailable for a picture (see above). The intake worker sets it while the request may still be
                     requeued.

    Returns:
        An IngestResult. Admission refusals come back as status 'ignored' with the reason, the
        same wording the NAS side records. Exceptions (a parse failure, an embedding failure, a
        Qdrant error) propagate to the caller.

    Raises:
        ValueError: when the connector is unknown; when the content form does not match the connector
                    (bytes for a session connector, text for filesystem); when neither or both content
                    forms are given; when a spool is given with no file_type, or when file_type is not
                    a plain word.
    """
    if parts is not None:
        if spool_path is not None or text is not None:
            raise ValueError("ingest_content takes parts alone, not with spool_path or text")
        if parts_dir is None:
            raise ValueError("ingest_content needs parts_dir with parts")
        if not parts:
            raise ValueError("ingest_content needs at least one part")
    elif (spool_path is None) == (text is None):
        raise ValueError("ingest_content needs exactly one of spool_path (bytes), text or parts")
    if spool_path is not None and file_type is None:
        raise ValueError("ingest_content needs file_type with spool_path")

    # The connector decides the content form and the item's type. A mismatch is refused, not guessed.
    submitted = is_submitted_connector(connector)
    if connector == CONNECTOR_FILESYSTEM:
        if spool_path is None:
            raise ValueError("a filesystem item is uploaded as bytes (spool_path), not as text")
    elif connector in (CONNECTOR_CLAUDE_CODE, CONNECTOR_OPENCODE):
        if text is None:
            raise ValueError(f"a {connector} item is sent as text, not as bytes (spool_path)")
    elif submitted:
        if spool_path is None and parts is None:
            raise ValueError(f"a {connector} item is submitted as bytes (spool_path) or parts, not as text")
    else:
        raise ValueError(f"unknown connector {connector!r}: use 'filesystem', 'claude_code' or 'opencode'")

    # The embedding model and the Ollama URL are required configuration keys (ragnart/config.py): read them
    # directly, with no Server-2 default substituted when one is missing.
    model      = rag_cfg["embedding_model"]
    ollama_url = rag_cfg["ollama_url"]
    max_text_bytes, fffd_threshold, max_chunks = _admission_limits(rag_cfg)
    chat_fields = dict(chat_meta or {})
    if submitted and chat_fields.get(FIELD_ORIGIN_URI) is None:
        # A submitted item's key is its URI, so the key is its origin unless the request names it (and then it equals the key).
        chat_fields[FIELD_ORIGIN_URI] = key

    # The type stored on the points. Bytes keep their declared type. The session connectors store
    # their kind: claude_session/claude_chat, or opencode_session/opencode. A submitted item stores its
    # declared type, with source_type 'external'.
    if connector == CONNECTOR_FILESYSTEM:
        raw_file_type = _declared_file_type(file_type)
        stored_file_type = raw_file_type
        source_type = _filesystem_source_type(key)
    elif connector == CONNECTOR_OPENCODE:
        raw_file_type = None
        stored_file_type = "opencode"
        source_type = "opencode_session"
    elif parts is not None:
        # A multi-part item has no file type of its own: its parts have. It is stored as a .url item is (type 'url').
        raw_file_type = None
        stored_file_type = "url"
        source_type = "external"
    elif submitted:
        raw_file_type = _declared_file_type(file_type)
        stored_file_type = raw_file_type
        source_type = "external"
    else:
        raw_file_type = None
        stored_file_type = "claude_chat"
        source_type = "claude_session"

    # The collection is not created here: its alias is checked at writer start (see ragnart/collection.py).
    # The old points of the item are not touched until the outcome is final (see the docstring): nothing is deleted
    # before the parse, so a failing parse keeps them.

    # ------------------------------------------------------------------
    # Admission and parse
    # ------------------------------------------------------------------
    # A .url item's stored point, read before the fetch, for the target check (D92). Between this read and the upsert
    # a second request for the same key in the same drain could interleave; that is an accepted risk, not guarded.
    prior_payload = None
    if spool_path is not None and raw_file_type == "url":
        prior_payload = await asyncio.to_thread(
            _stored_item_payload, qdrant_client, collection_name, source_id, key,
        )
    if parts is not None or spool_path is not None:
        try:
            if parts is not None:
                parsed, reason = await _parse_submitted_parts(
                    parts, parts_dir, key, image_description_url, conversion, rag_cfg,
                )
            else:
                parsed, reason = await _admit_and_parse_spool(
                    spool_path, raw_file_type, max_text_bytes, fffd_threshold,
                    image_description_url=image_description_url, where=key, conversion=conversion, rag_cfg=rag_cfg,
                    prior_payload=prior_payload,
                )
        except _Unchanged as unchanged:
            return await _unchanged_result(
                qdrant_client=qdrant_client, collection_name=collection_name, source_id=source_id, key=key,
                connector=connector, spool_path=spool_path, prior_payload=prior_payload, unchanged=unchanged,
            )
        except Exception as exc:
            if conversion is not None:
                # Imported here: ragnart.conversion needs psutil, which the ingestion side does not install.
                from .conversion import UnprocessableError

                if isinstance(exc, UnprocessableError):
                    _delete_item_points(qdrant_client, collection_name, source_id, key)
            raise
    else:
        # Rendered text is not parsed and has no size cap, NUL sniff or replacement check. It has no pictures.
        parsed, reason = ParsedDocument(text, []), None
    if reason is not None:
        _delete_item_points(qdrant_client, collection_name, source_id, key)
        logger.warning("Skipping %s — %s", key, reason)
        return IngestResult("ignored", reason, 0, None, CURRENT_PIPELINE_VERSION)

    # Pictures whose description the vision server could not make (unreachable or timed out). Checked before anything
    # is written or deleted, so a requeued item keeps its old points.
    all_pictures = list(parsed.pictures) + [picture for part in parsed.parts or [] for picture in part.pictures]
    unavailable = [picture for picture in all_pictures if picture.unavailable]
    if unavailable:
        without_text = sum(1 for picture in unavailable if not picture.text.strip())
        summary = (
            f"{len(unavailable)} of {len(all_pictures)} picture(s) not described, the vision server could not be "
            f"reached or timed out; {without_text} of them have no OCR text"
        )
        if retry_unavailable_descriptions:
            raise DescriptionUnavailableError(summary)
        logger.warning(
            "picture descriptions unavailable, indexed without them: %s; those without OCR text are not indexed (%s)",
            summary, key,
        )

    item_text = parsed.text
    # The file name shown on hits: the last part of the key, or the session title for chats.
    # The key is split as a string. It is not a path.
    file_name = key.rsplit("/", 1)[-1]
    if chat_fields.get(FIELD_SESSION_TITLE):
        file_name = chat_fields[FIELD_SESSION_TITLE]
    if submitted:
        # A submitted item is named by its origin title when the request gave one, else by the last segment of its URI.
        file_name = chat_fields.get(FIELD_ORIGIN_TITLE) or _uri_file_name(key)

    # A standalone image has no text, but its picture is content: the item is empty only when it has neither.
    has_pictures = bool(parsed.pictures) or any(part.pictures for part in parsed.parts or [])
    # A reindexed .url item, and a multi-part upload (which is never fetched), report changed=True even when they end with
    # no points: their old points are deleted below, so the item did change (D92).
    reindexed = parts is not None or parsed.origin_uri is not None
    reindexed_fields = dict(
        changed=True if reindexed else None,
        target_modified_at=parsed.target_modified_at,
        target_version=parsed.target_version,
    )
    if not item_text.strip() and not has_pictures:
        _delete_item_points(qdrant_client, collection_name, source_id, key)
        logger.warning("Empty document, skipping: %s", key)
        return IngestResult("completed", None, 0, None, CURRENT_PIPELINE_VERSION, **reindexed_fields)

    if item_text.strip():
        reason = _printable_reason(item_text)
        if reason is not None:
            _delete_item_points(qdrant_client, collection_name, source_id, key)
            logger.warning("Skipping %s — %s (binary/corrupt content)", key, reason)
            return IngestResult("ignored", reason, 0, None, CURRENT_PIPELINE_VERSION)

    # ------------------------------------------------------------------
    # Chunk: the text chunks (p1, unchanged), then the picture chunks of the item's qualifying pictures.
    # Each entry is (child text, parent text, the picture it came from or None for a text chunk, the part it came from
    # or None for an item with no parts). A connector item chunks each part by the part's own type.
    # ------------------------------------------------------------------
    if parsed.parts is None:
        entries, strategy = _chunk_entries(item_text, stored_file_type, parsed.pictures, None)
        strategies = [strategy]
    else:
        entries, strategies = [], []
        for part in parsed.parts:
            part_entries, strategy = _chunk_entries(part.text, part.file_type, part.pictures, part)
            entries.extend(part_entries)
            strategies.append(strategy)
    n = len(entries)
    reason = _chunk_cap_reason(n, max_chunks)
    if reason is not None:
        _delete_item_points(qdrant_client, collection_name, source_id, key)
        logger.warning("Skipping %s — %s", file_name, reason)
        return IngestResult("ignored", reason, 0, None, CURRENT_PIPELINE_VERSION)
    text_count = sum(1 for _child, _parent, record, _part in entries if record is None)
    logger.info(
        "Chunked %s → %d chunks (%d picture)  strategy=%s  file_type=%s",
        file_name, n, n - text_count, ",".join(dict.fromkeys(strategies)), stored_file_type,
    )
    if not entries:
        _delete_item_points(qdrant_client, collection_name, source_id, key)
        logger.warning("No chunks produced, skipping: %s", key)
        return IngestResult("completed", None, 0, None, CURRENT_PIPELINE_VERSION, **reindexed_fields)

    # ------------------------------------------------------------------
    # Hash, taken before embedding and before the points are built:
    #   filesystem: MD5 of the uploaded bytes (the NAS side computes the same hash for a file).
    #   claude_code: MD5 of the rendered text as UTF-8 (B1 behaviour; see the docstring).
    #   opencode:   no hash. None is stored for OpenCode content, so none is stored here.
    # ------------------------------------------------------------------
    if connector == CONNECTOR_FILESYSTEM:
        _size_bytes, content_hash = await asyncio.to_thread(hash_file, spool_path)
    elif connector == CONNECTOR_CLAUDE_CODE:
        content_hash = hash_text(item_text)
    else:
        content_hash = None

    # ------------------------------------------------------------------
    # Embed the child texts
    # ------------------------------------------------------------------
    child_texts = [child for child, _parent, _record, _part in entries]
    vectors = await embed_batch(
        child_texts, model=model, ollama_url=ollama_url, concurrency=embed_concurrency,
    )

    # ------------------------------------------------------------------
    # Build the points. The payload carries the item's identity fields.
    # ------------------------------------------------------------------
    now_iso = datetime.now(timezone.utc).isoformat()
    sparse_ready = _is_sparse_ready(qdrant_client, collection_name)
    points = []
    for chunk_idx, ((child_text, parent_text, record, part), vector) in enumerate(zip(entries, vectors)):
        if sparse_ready:
            sparse_indices, sparse_values = embed_sparse(child_text)
            point_vector = {
                "": vector,  # "" is the Qdrant key for the unnamed dense vector
                SPARSE_VECTOR_NAME: SparseVector(indices=sparse_indices, values=sparse_values),
            }
        else:
            point_vector = vector  # dense-only until migration is complete

        payload = {
            # The chat fields come first, so the identity and freshness fields written
            # after them always win. source_id is the one passed in, never one from the key.
            **chat_fields,
            FIELD_TEXT:        child_text,
            FIELD_PARENT_TEXT: parent_text,
            FIELD_OWNER:       owner,
            FIELD_SOURCE_PATH: key,
            FIELD_FILE_NAME:   file_name,
            FIELD_FILE_TYPE:   stored_file_type,
            FIELD_PAGE:        0 if record is None else record.page,   # a text chunk keeps p1's 0
            FIELD_CHUNK_INDEX: chunk_idx,
            FIELD_TAG:         tag,
            FIELD_SOURCE_ID:   source_id,
            FIELD_PIPELINE_VERSION: CURRENT_PIPELINE_VERSION,
            FIELD_CHUNK_KIND:  CHUNK_KIND_TEXT if record is None else CHUNK_KIND_PICTURE,
            FIELD_PROJECT_ID:  project_id,
            FIELD_SOURCE_TYPE: source_type,
            FIELD_MODIFIED_AT: modified_at,
            FIELD_INGESTED_AT: now_iso,
            FIELD_CONTENT_HASH: content_hash,
        }
        if record is not None:
            # Picture chunks only: whether the vision model described the picture, and with which model.
            payload[FIELD_GENERATED] = record.generated
            payload[FIELD_DESCRIPTION_MODEL] = PICTURE_DESCRIPTION_MODEL if record.generated else None
        if parsed.origin_uri is not None:
            # A .url item: the fetched target's identity, title and fetch time (D89). The item stays keyed by the .url.
            payload[FIELD_ORIGIN_URI] = parsed.origin_uri
            payload[FIELD_ORIGIN_TITLE] = parsed.origin_title
            payload[FIELD_ORIGIN_AT] = parsed.origin_at
            # The target's time, version and parts hash, the state the next upsert compares with (D92).
            payload[FIELD_TARGET_MODIFIED_AT] = parsed.target_modified_at
            payload[FIELD_TARGET_VERSION] = parsed.target_version
            payload[FIELD_TARGET_HASH] = parsed.target_hash
        if part is not None:
            # A part of a connector item: its URI, its title ('' when the source gives none) and its index among the
            # fetched parts. Every chunk of such an item carries them, and no other item does.
            payload[FIELD_PART_URI] = part.part_uri
            payload[FIELD_PART_TITLE] = part.part_title or ""
            payload[FIELD_PART_INDEX] = part.part_index
        if parsed.skipped_parts:
            # The parts the item refused, as a JSON list, on every chunk of the item.
            payload[FIELD_SKIPPED_PARTS] = json.dumps(parsed.skipped_parts, ensure_ascii=False, sort_keys=True)
        points.append(
            PointStruct(
                id=str(uuid.uuid4()),
                vector=point_vector,
                payload=payload,
            )
        )

    # ------------------------------------------------------------------
    # Upsert in batches (see _UPSERT_BATCH_SIZE for why)
    # ------------------------------------------------------------------
    for batch_start in range(0, len(points), _UPSERT_BATCH_SIZE):
        qdrant_client.upsert(
            collection_name=collection_name,
            points=points[batch_start : batch_start + _UPSERT_BATCH_SIZE],
        )

    # ------------------------------------------------------------------
    # The outcome is final: the item's old points go, the points just written stay.
    # ------------------------------------------------------------------
    _delete_item_points(
        qdrant_client, collection_name, source_id, key, keep_ids=[point.id for point in points],
    )

    logger.info(
        "Ingested %s: %d points  source=%s owner=%s", file_name, len(points), source_id, owner,
    )
    return IngestResult(
        "completed", None, len(points), content_hash, CURRENT_PIPELINE_VERSION, **reindexed_fields,
    )
