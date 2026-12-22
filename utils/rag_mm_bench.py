#!/usr/bin/env python3
"""
Multimodal retrieval evaluation harness (E0 of docs/multimodal-RAG--Implementation-plan.md).

Measures whether non-text material (slide screenshots, charts, diagrams, pictures inside PDF and DOCX
files, and standalone images) becomes findable by what it shows, under several indexing variants, on one
labelled catalogue. PPTX is out of scope for E0. The Qdrant collection is an in-memory qdrant-client instance per run: no live collection,
alias or server is touched. Text is embedded through ragnart.embeddings (bge-m3 via Ollama, BM25 via
fastembed) and fused with ragnart.search's RRF shape; reranking goes through ragnart.rerank.

Variants:
  ocr                    text chunks + image chunks whose text is the RapidOCR text of each picture.
  desc-qwen3vl4b         as ocr, image chunk text = VLM description + "\\n\\n" + OCR text.
  desc-granite2b         as desc-qwen3vl4b with granite3.2-vision:2b.
  desc-granite5-4b       as desc-qwen3vl4b with granite-vision-5.0:4b-q4km (vendor GGUF imported into Ollama).
  desc-palmyra7b         as desc-qwen3vl4b with Writer/palmyra-vision (the Molmo-7B-D architecture and weights), served
                         by vLLM with FP8 quantization on load, behind an OpenAI-compatible URL given with --vlm-url.
  imgvec-qwen3vlemb2b    as ocr, plus each image embedded by Qwen3-VL-Embedding-2B and stored as the
                         named dense vector "image"; retrieval = RRF of bge-m3 dense, BM25 sparse, image.

Order of work: every picture is OCRed and described (the VLM is called once per picture) while the catalogue is
indexed; only after the last picture is bge-m3 called (document chunks, then queries). The VLM and bge-m3 are
therefore never interleaved per image, which keeps Ollama from swapping models per picture.

Description calls go through _describe_vlm for every picture (PDF, DOCX, standalone image): one request per picture
with docling's request body and prompt, recording the content, the reasoning length when the server returns a
separate reasoning field, the finish reason and any error. Empty and failed descriptions are counted in the summary.

Usage (run from the repository root):
  ~/.python-3.12/bin/python utils/rag_mm_bench.py --help
  ~/.python-3.12/bin/python utils/rag_mm_bench.py --catalogue PATH/catalogue.yaml --variant ocr
  ~/.python-3.12/bin/python utils/rag_mm_bench.py --catalogue PATH/catalogue.yaml --variant desc-qwen3vl4b \\
        --config PATH/ragnart.yaml --vlm-url http://127.0.0.1:11434/v1/chat/completions --seed 0 --max-tokens 1000
  ~/.python-3.12/bin/python utils/rag_mm_bench.py --catalogue PATH/catalogue.yaml --variant imgvec-qwen3vlemb2b \\
        --root /abs/corpus/root --limit-files 5 --no-rerank

Catalogue (YAML): corpus (str); description? (str, free prose, carried but not used in scoring); root (absolute
path); files: [{path (relative to root), kind: image|docx|pdf|xlsx|md,
note?}]; queries: [{id, query, type: image-content|text-control, expected: [{file, page?}]}]. Catalogues name
instance paths and corpus content, so they live in the operator's private instance repository, never here.

Variant 4 needs a scratch venv (the model is not a dependency of the repository):
  python3.12 -m venv /tmp/multimodal-RAG/venv-qwen3vlemb
  /tmp/multimodal-RAG/venv-qwen3vlemb/bin/pip install torch transformers sentence-transformers qwen-vl-utils pillow
  /tmp/multimodal-RAG/venv-qwen3vlemb/bin/python utils/rag_mm_bench.py --variant imgvec-qwen3vlemb2b ...
  (the script imports ragnart and docling, so the scratch venv also needs the repository's dependencies:
   pip install -e . from the repository root, or run with ~/.python-3.12/bin/python plus the packages above.)

Metrics: recall@k (a query is a hit when any expected file is in the top k files), MRR over file-level ranks,
page_hit@k for queries with an expected page (the expected page's chunk is among the candidates of the top k
files), per query type. Timing: seconds per image for OCR and for description; peak RSS of the process.
Output: <out-dir>/<corpus>-<variant>-<UTC timestamp>.json.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.metadata as md
import io
import json
import resource
import sys
import time
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ragnart.config import ConfigError, load_config  # noqa: E402

VARIANTS = ("ocr", "desc-qwen3vl4b", "desc-granite2b", "desc-granite5-4b", "desc-palmyra7b", "imgvec-qwen3vlemb2b")
VARIANT_VLM_MODEL = {
    "desc-qwen3vl4b": "qwen3-vl:4b",
    "desc-granite2b": "granite3.2-vision:2b",
    "desc-granite5-4b": "granite-vision-5.0:4b-q4km",
    # The served model name of the vLLM server (its --served-model-name); the server is not Ollama, so --vlm-url names it.
    "desc-palmyra7b": "palmyra-vision-7b",
}
DEFAULT_MAX_TOKENS = 1000   # qwen3-vl emits a separate reasoning field that counts against this budget
KINDS = ("image", "docx", "pdf", "xlsx", "md")
QUERY_TYPES = ("image-content", "text-control")
DEFAULT_VLM_URL = "http://127.0.0.1:11434/v1/chat/completions"
DEFAULT_PROMPT = (
    "Describe what this image shows, factually and without speculation. For a chart or diagram, give the chart "
    "type, the axes and their labels, the series or categories, the trends, the largest and the smallest values, "
    "all visible labels, and the relations between boxes, arrows or shapes. Do not guess anything that is not "
    "visible. Use at most 150 words."
)
QWEN_EMBED_MODEL = "Qwen/Qwen3-VL-Embedding-2B"
QWEN_EMBED_DIM = 1024          # MRL cut from the model's 2048 native dimensions
IMAGE_VECTOR_NAME = "image"
SCRATCH_VENV = "/tmp/multimodal-RAG/venv-qwen3vlemb/"
WORK_ROOT = Path("/tmp/multimodal-RAG/work")
DEFAULT_OUT_DIR = Path("/tmp/multimodal-RAG/results")


class CatalogueError(ValueError):
    """A catalogue that does not satisfy the schema."""


# ---------------------------------------------------------------------------
# Pure helpers (no network, no models): covered by tests/test_rag_mm_bench.py
# ---------------------------------------------------------------------------

def is_excluded(path: str) -> bool:
    """True for Synology and AppleDouble noise: @eaDir components, *@SynoEAStream names, ._* names."""
    parts = PurePosixPath(path).parts
    for part in parts:
        if part == "@eaDir":
            return True
    name = parts[-1] if parts else ""
    return name.endswith("@SynoEAStream") or name.startswith("._")


@dataclass(frozen=True)
class FileEntry:
    path: str
    kind: str
    note: str | None = None


@dataclass(frozen=True)
class Expected:
    file: str
    page: int | None = None


@dataclass(frozen=True)
class Query:
    id: str
    query: str
    type: str
    expected: tuple[Expected, ...]


@dataclass(frozen=True)
class Catalogue:
    corpus: str
    root: str
    files: tuple[FileEntry, ...]
    queries: tuple[Query, ...]
    source: str = ""
    description: str = ""

    def file_paths(self) -> set[str]:
        return {f.path for f in self.files}


def _check_keys(item: Any, allowed: set[str], where: str) -> dict:
    if not isinstance(item, dict):
        raise CatalogueError(f"{where}: expected a mapping, got {type(item).__name__}")
    unknown = set(item) - allowed
    if unknown:
        raise CatalogueError(f"{where}: unknown key(s) {sorted(unknown)}")
    return item


def parse_catalogue(data: Any, root_override: str | None = None, source: str = "") -> Catalogue:
    """Validate a loaded catalogue mapping (pure). Raises CatalogueError with the offending location."""
    if not isinstance(data, dict):
        raise CatalogueError("catalogue must be a YAML mapping")
    unknown_top = set(data) - {"corpus", "description", "root", "files", "queries"}
    if unknown_top:
        raise CatalogueError(f"catalogue: unknown key(s) {sorted(unknown_top)}")

    corpus = data.get("corpus")
    if not isinstance(corpus, str) or not corpus.strip():
        raise CatalogueError("corpus: a non-empty string is required")
    description = data.get("description", "")
    if description is None:
        description = ""
    if not isinstance(description, str):
        raise CatalogueError("description: must be a string when given")

    root = root_override if root_override is not None else data.get("root")
    if not isinstance(root, str) or not root:
        raise CatalogueError("root: an absolute path is required (or pass --root)")
    if not Path(root).is_absolute():
        raise CatalogueError(f"root: must be an absolute path, got {root!r}")

    raw_files = data.get("files")
    if not isinstance(raw_files, list) or not raw_files:
        raise CatalogueError("files: a non-empty list is required")
    files: list[FileEntry] = []
    seen: set[str] = set()
    for i, item in enumerate(raw_files):
        where = f"files[{i}]"
        _check_keys(item, {"path", "kind", "note"}, where)
        path = item.get("path")
        if not isinstance(path, str) or not path:
            raise CatalogueError(f"{where}.path: a non-empty string is required")
        if PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts:
            raise CatalogueError(f"{where}.path: must be relative to root with no '..': {path!r}")
        if is_excluded(path):
            raise CatalogueError(f"{where}.path: excluded noise path (@eaDir, @SynoEAStream, ._*): {path!r}")
        if path in seen:
            raise CatalogueError(f"{where}.path: duplicate file {path!r}")
        seen.add(path)
        kind = item.get("kind")
        if kind not in KINDS:
            raise CatalogueError(f"{where}.kind: must be one of {KINDS}, got {kind!r}")
        note = item.get("note")
        if note is not None and not isinstance(note, str):
            raise CatalogueError(f"{where}.note: must be a string")
        files.append(FileEntry(path=path, kind=kind, note=note))

    raw_queries = data.get("queries")
    if not isinstance(raw_queries, list) or not raw_queries:
        raise CatalogueError("queries: a non-empty list is required")
    queries: list[Query] = []
    ids: set[str] = set()
    for i, item in enumerate(raw_queries):
        where = f"queries[{i}]"
        _check_keys(item, {"id", "query", "type", "expected"}, where)
        qid = item.get("id")
        if not isinstance(qid, str) or not qid:
            raise CatalogueError(f"{where}.id: a non-empty string is required")
        if qid in ids:
            raise CatalogueError(f"{where}.id: duplicate id {qid!r}")
        ids.add(qid)
        text = item.get("query")
        if not isinstance(text, str) or not text.strip():
            raise CatalogueError(f"{where}.query: a non-empty string is required")
        qtype = item.get("type")
        if qtype not in QUERY_TYPES:
            raise CatalogueError(f"{where}.type: must be one of {QUERY_TYPES}, got {qtype!r}")
        raw_expected = item.get("expected")
        if not isinstance(raw_expected, list) or not raw_expected:
            raise CatalogueError(f"{where}.expected: a non-empty list is required")
        expected: list[Expected] = []
        for j, exp in enumerate(raw_expected):
            ewhere = f"{where}.expected[{j}]"
            _check_keys(exp, {"file", "page"}, ewhere)
            efile = exp.get("file")
            if not isinstance(efile, str) or efile not in seen:
                raise CatalogueError(f"{ewhere}.file: must name a file listed under files: {efile!r}")
            page = exp.get("page")
            if page is not None and (not isinstance(page, int) or isinstance(page, bool) or page < 1):
                raise CatalogueError(f"{ewhere}.page: must be an integer >= 1 when given")
            expected.append(Expected(file=efile, page=page))
        queries.append(Query(id=qid, query=text, type=qtype, expected=tuple(expected)))

    return Catalogue(
        corpus=corpus, root=root, files=tuple(files), queries=tuple(queries), source=source, description=description
    )


def load_catalogue(path: str, root_override: str | None = None) -> Catalogue:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return parse_catalogue(data, root_override=root_override, source=str(path))


def recall_at_k(ranked: Sequence[Sequence[str]], expected: Sequence[Collection[str]], k: int) -> float:
    """Fraction of queries whose top-k ranked files contain at least one expected file."""
    if not ranked:
        return 0.0
    hits = sum(1 for r, e in zip(ranked, expected) if any(f in e for f in r[:k]))
    return hits / len(ranked)


def mrr(ranked: Sequence[Sequence[str]], expected: Sequence[Collection[str]]) -> float:
    """Mean reciprocal rank of the first expected file (0 when none is ranked)."""
    if not ranked:
        return 0.0
    total = 0.0
    for r, e in zip(ranked, expected):
        for i, f in enumerate(r):
            if f in e:
                total += 1.0 / (i + 1)
                break
    return total / len(ranked)


def dedupe_to_files(chunks: Sequence[dict], key: str = "file") -> list[dict]:
    """Keep the first (best-ranked) chunk of each file, in rank order. The page of that chunk is kept."""
    seen: set[str] = set()
    out: list[dict] = []
    for c in chunks:
        f = c[key]
        if f in seen:
            continue
        seen.add(f)
        out.append(c)
    return out


def page_hit(chunks: Sequence[dict], top_files: Sequence[str], expected: Sequence[Expected]) -> bool | None:
    """
    Page-level hit: None when no expected entry carries a page; otherwise True when a candidate chunk of one
    of the top-k files has the expected (file, page). Chunks are the rank-ordered candidate list.
    """
    wanted = {(e.file, e.page) for e in expected if e.page is not None}
    if not wanted:
        return None
    top = set(top_files)
    for c in chunks:
        if c.get("file") in top and (c.get("file"), c.get("page")) in wanted:
            return True
    return False


def build_image_text(description: str | None, ocr_text: str) -> tuple[str, str]:
    """Return (text, source) for an image chunk: description + OCR text, or OCR text alone."""
    parts = [p.strip() for p in (description or "", ocr_text or "") if p and p.strip()]
    source = "desc+ocr" if description and description.strip() else "ocr"
    return "\n\n".join(parts), source


def prompt_hash(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def peak_rss_mb(ru_maxrss: int, platform: str) -> float:
    """ru_maxrss is bytes on macOS and kilobytes on Linux; return MiB either way."""
    if platform == "darwin":
        return ru_maxrss / (1024 * 1024)
    return ru_maxrss / 1024


def summarise(per_query: Sequence[dict], k: int) -> dict:
    """Overall and per query-type recall@k, MRR, page_hit@k (page_hit over queries that have an expected page)."""

    def block(rows: Sequence[dict]) -> dict:
        ranked = [r["top_files"] for r in rows]
        expected = [set(r["expected_files"]) for r in rows]
        pages = [r["page_hit"] for r in rows if r["page_hit"] is not None]
        return {
            "n": len(rows),
            f"recall_at_{k}": recall_at_k(ranked, expected, k),
            "mrr": mrr(ranked, expected),
            f"page_hit_at_{k}": (sum(1 for p in pages if p) / len(pages)) if pages else None,
            "page_n": len(pages),
        }

    out = {"overall": block(per_query)}
    for qtype in QUERY_TYPES:
        rows = [r for r in per_query if r["type"] == qtype]
        out[qtype] = block(rows) if rows else None
    return out


# ---------------------------------------------------------------------------
# Docling helpers (lazy imports: --help and the tests do not load docling)
# ---------------------------------------------------------------------------

def _docling_converter():
    """
    Build the document converter and the standalone-image converter.

    PDF: RapidOCR (lang, backend, bitmap threshold as ragnart.ingest._build_converter pins them), picture images
    generated at 2x scale. Picture description is not run by docling: docling's enrichment path drops the
    reasoning field and turns request errors into empty text, so every description goes through _describe_vlm.
    DOCX: pictures come from the backend; the DOCX SimplePipeline runs no OCR or enrichment.
    Image: full-page RapidOCR through docling's image input (InputFormat.IMAGE).
    """
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        ConvertPipelineOptions,
        RapidOcrOptions,
        ThreadedPdfPipelineOptions,
    )
    from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption, WordFormatOption

    cpu = AcceleratorOptions(device=AcceleratorDevice.CPU)

    pdf_ocr = RapidOcrOptions(lang=["chinese"], backend="onnxruntime",
                              bitmap_area_threshold=0.05, force_full_page_ocr=False)
    pdf_options = ThreadedPdfPipelineOptions(
        accelerator_options=cpu,
        do_ocr=True,
        ocr_options=pdf_ocr,
        generate_picture_images=True,
        images_scale=2,
        do_picture_description=False,
    )
    docx_options = ConvertPipelineOptions(accelerator_options=cpu)
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options),
            InputFormat.DOCX: WordFormatOption(pipeline_options=docx_options),
        }
    )
    image_options = ThreadedPdfPipelineOptions(
        accelerator_options=cpu,
        do_ocr=True,
        ocr_options=RapidOcrOptions(lang=["chinese"], backend="onnxruntime",
                                    bitmap_area_threshold=0.05, force_full_page_ocr=True),
        generate_picture_images=False,
    )
    image_converter = DocumentConverter(
        format_options={InputFormat.IMAGE: ImageFormatOption(pipeline_options=image_options)}
    )
    return converter, image_converter


@dataclass(frozen=True)
class VlmConfig:
    """The one description configuration: endpoint, model, and the parameters pinned for every picture."""
    url: str
    model: str
    seed: int
    max_tokens: int
    prompt: str
    timeout: float = 120.0

    def params(self) -> dict:
        return {"model": self.model, "seed": self.seed, "max_tokens": self.max_tokens, "temperature": 0}


def _doc_text(doc: Any) -> str:
    """Document text for the text chunks: text items and tables in reading order, pictures excluded.

    Picture descriptions are kept out on purpose, so the text chunks are identical in every variant (the text
    controls compare like with like).
    """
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


def _ocr_pil(image_converter: Any, pil_image: Any) -> str:
    """OCR one image with the docling image pipeline (RapidOCR, full page)."""
    from docling.datamodel.base_models import DocumentStream

    buf = io.BytesIO()
    pil_image.save(buf, format="PNG")
    buf.seek(0)
    result = image_converter.convert(DocumentStream(name="picture.png", stream=buf))
    return _doc_text(result.document)


@dataclass
class VlmResult:
    content: str                  # the description: message.content only, stripped ("" when empty)
    reasoning_chars: int | None   # length of the separate reasoning field when the server returns one
    finish_reason: str | None
    error: str | None
    seconds: float


def _describe_vlm(cfg: VlmConfig, pil_rgb: Any) -> VlmResult:
    """
    One OpenAI-compatible chat completion per picture, with docling's request shape: the prompt and the image as
    a data URI of an RGBA PNG (as docling's api_image_request sends it), plus the pinned parameters. Errors are
    returned, not raised, so every picture is counted.
    """
    import base64
    import io

    import requests

    t0 = time.perf_counter()
    buf = io.BytesIO()
    pil_rgb.convert("RGBA").save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    payload = {
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                {"type": "text", "text": cfg.prompt},
            ],
        }],
        **cfg.params(),
    }
    try:
        r = requests.post(cfg.url, json=payload, timeout=cfg.timeout)
    except requests.RequestException as exc:
        return VlmResult("", None, None, f"request failed: {exc}", time.perf_counter() - t0)
    if not r.ok:
        return VlmResult("", None, None, f"HTTP {r.status_code}: {r.text[:300]}", time.perf_counter() - t0)
    try:
        choice = r.json()["choices"][0]
        message = choice.get("message") or {}
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        return VlmResult("", None, None, f"unparsable response: {exc}", time.perf_counter() - t0)
    content = (message.get("content") or "").strip()
    reasoning = message.get("reasoning")
    reasoning_chars = len(reasoning) if isinstance(reasoning, str) else None
    return VlmResult(content, reasoning_chars, choice.get("finish_reason"), None, time.perf_counter() - t0)


def _picture_pil(doc: Any, pic: Any) -> Any | None:
    """The picture as RGB PIL: the page crop for PDF pictures, the embedded image for DOCX."""
    img = None
    try:
        img = pic.get_image(doc)
    except Exception:  # noqa: BLE001 - a picture without a page image is handled below
        img = None
    if img is None and getattr(pic, "image", None) is not None:
        try:
            img = pic.image.pil_image
        except Exception:  # noqa: BLE001
            img = None
    return img.convert("RGB") if img is not None else None


# ---------------------------------------------------------------------------
# Qwen3-VL-Embedding-2B (variant 4 only)
# ---------------------------------------------------------------------------

_qwen_cache: dict[str, Any] = {}


def _load_qwen_embedder():
    """
    Load Qwen3-VL-Embedding-2B through sentence-transformers, fp32 on CPU.

    Usage follows the model card (https://huggingface.co/Qwen/Qwen3-VL-Embedding-2B, README "Sentence Transformers"):
    SentenceTransformer(name).encode(inputs), where a query is a plain string and an image input is a dict
    {"image": <PIL image>} (PIL, not a file:// URI, because the sentence-transformers path passes image strings
    straight to the processor). Output is cut to QWEN_EMBED_DIM (MRL) and normalised by the caller.
    """
    if "model" in _qwen_cache:
        return _qwen_cache["model"]
    try:
        import torch  # noqa: F401
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise SystemExit(
            f"variant imgvec-qwen3vlemb2b needs the scratch venv {SCRATCH_VENV} with torch, transformers, "
            "sentence-transformers and qwen-vl-utils (see the module docstring). Missing: "
            f"{exc.name or exc}"
        ) from exc
    model = SentenceTransformer(QWEN_EMBED_MODEL, device="cpu", model_kwargs={"dtype": "float32"})
    _qwen_cache["model"] = model
    return model


def _normalise_cut(vectors: Any) -> list[list[float]]:
    import numpy as np

    arr = np.asarray(vectors, dtype=np.float32)[:, :QWEN_EMBED_DIM]
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    arr = arr / np.maximum(norms, 1e-12)
    return arr.tolist()


def _embed_images_qwen(paths: Sequence[Path]) -> list[list[float]]:
    # The sentence-transformers path hands image strings to the processor unchanged (a file:// URI is rejected by
    # transformers' load_image), so each file is opened here and passed as a PIL image.
    from PIL import Image

    model = _load_qwen_embedder()
    inputs = []
    for p in paths:
        with Image.open(p) as im:
            inputs.append({"image": im.convert("RGB")})
    return _normalise_cut(model.encode(inputs, convert_to_numpy=True))


def _embed_queries_qwen(texts: Sequence[str]) -> list[list[float]]:
    model = _load_qwen_embedder()
    return _normalise_cut(model.encode(list(texts), convert_to_numpy=True))


# ---------------------------------------------------------------------------
# Indexing
# ---------------------------------------------------------------------------

@dataclass
class ImageRecord:
    file: str
    page: int | None
    image_path: Path | None
    ocr_text: str
    description: str | None       # message.content, None when empty or failed
    ocr_seconds: float
    desc_seconds: float | None
    desc_error: str | None = None
    desc_finish: str | None = None
    reasoning_chars: int | None = None
    error: str | None = None      # OCR error


@dataclass
class Index:
    points: list[dict] = field(default_factory=list)       # {file, page, kind, source, text, description, image_path}
    images: list[ImageRecord] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)       # {file, reason}


def _flat_chunks(text: str) -> list[str]:
    """ragnart's own flat chunker (ingest._chunk_flat, 512 tokens with overlap)."""
    from ragnart.ingest import _chunk_flat

    return [chunk for chunk, _parent in _chunk_flat(text)]


def _index_catalogue(cat: Catalogue, variant: str, args: argparse.Namespace, prompt: str,
                     work_dir: Path, limit_files: int | None) -> Index:
    converter, image_converter = _docling_converter()
    describe = variant.startswith("desc-")
    cfg = VlmConfig(url=args.vlm_url, model=args.vlm_model or VARIANT_VLM_MODEL.get(variant, ""),
                    seed=args.seed, max_tokens=args.max_tokens, prompt=prompt) if describe else None
    index = Index()
    root = Path(cat.root)
    files = list(cat.files)[:limit_files] if limit_files else list(cat.files)

    for entry in files:
        full = root / entry.path
        if entry.kind == "xlsx":
            index.skipped.append({"file": entry.path, "reason": "xlsx: no text extraction in this harness"})
            continue
        if not full.exists():
            index.skipped.append({"file": entry.path, "reason": "missing on disk"})
            continue

        if entry.kind == "md":
            text = full.read_text(encoding="utf-8", errors="replace")
            for chunk in _flat_chunks(text):
                index.points.append({"file": entry.path, "page": None, "kind": "text", "source": "text",
                                     "text": chunk, "description": None, "image_path": None})
            continue

        if entry.kind == "image":
            index.images.append(_index_standalone_image(entry, full, image_converter, cfg, work_dir, index))
            continue

        # pdf / docx: one conversion gives text and pictures.
        try:
            result = converter.convert(full)
        except Exception as exc:  # noqa: BLE001 - recorded, the run continues
            index.skipped.append({"file": entry.path, "reason": f"conversion failed: {exc}"})
            continue
        doc = result.document
        for chunk in _flat_chunks(_doc_text(doc)):
            index.points.append({"file": entry.path, "page": None, "kind": "text", "source": "text",
                                 "text": chunk, "description": None, "image_path": None})
        for n, pic in enumerate(doc.pictures):
            pil = _picture_pil(doc, pic)
            page = pic.prov[0].page_no if pic.prov else None
            if pil is None:
                index.skipped.append({"file": entry.path, "reason": f"picture {n} has no image"})
                continue
            index.images.append(_index_picture(entry, n, page, pil, pic, cfg, image_converter, work_dir, index))
    return index


def _image_points(file: str, page: int | None, text: str, source: str, description: str | None,
                  image_path: str) -> list[dict]:
    """
    Index points for one picture. The description + OCR text is split with the same flat chunker as the text
    chunks, so no point exceeds the embedder's batch (a single long OCR text overflowed bge-m3's 2048-token batch
    in the first home run). Every chunk carries the picture's file, page, description and image path.
    """
    chunks = _flat_chunks(text) if text.strip() else [""]
    return [{"file": file, "page": page, "kind": "image", "source": source, "text": chunk,
             "description": description, "image_path": image_path} for chunk in chunks]


def _describe_record(cfg: VlmConfig | None, pil: Any) -> tuple[str | None, float | None, dict]:
    """Describe one picture when the variant describes: (description or None, seconds or None, detail)."""
    if cfg is None:
        return None, None, {}
    res = _describe_vlm(cfg, pil)
    detail = {"desc_error": res.error, "desc_finish": res.finish_reason, "reasoning_chars": res.reasoning_chars}
    return (res.content or None), res.seconds, detail


def _index_standalone_image(entry: FileEntry, full: Path, image_converter: Any, cfg: VlmConfig | None,
                            work_dir: Path, index: Index) -> ImageRecord:
    from PIL import Image

    pil = Image.open(full).convert("RGB")
    t0 = time.perf_counter()
    try:
        ocr_text = _ocr_pil(image_converter, pil)
        error = None
    except Exception as exc:  # noqa: BLE001
        ocr_text, error = "", f"ocr failed: {exc}"
    ocr_seconds = time.perf_counter() - t0
    description, desc_seconds, detail = _describe_record(cfg, pil)
    text, source = build_image_text(description, ocr_text)
    index.points.extend(_image_points(entry.path, None, text, source, description, str(full)))
    return ImageRecord(file=entry.path, page=None, image_path=full, ocr_text=ocr_text,
                       description=description, ocr_seconds=ocr_seconds, desc_seconds=desc_seconds,
                       error=error, **detail)


def _index_picture(entry: FileEntry, n: int, page: int | None, pil: Any, pic: Any, cfg: VlmConfig | None,
                   image_converter: Any, work_dir: Path, index: Index) -> ImageRecord:
    stem = f"{hashlib.sha1(entry.path.encode('utf-8')).hexdigest()[:10]}-{n:03d}"
    image_path = work_dir / "images" / f"{stem}.png"
    image_path.parent.mkdir(parents=True, exist_ok=True)
    pil.save(image_path, format="PNG")

    t0 = time.perf_counter()
    try:
        ocr_text = _ocr_pil(image_converter, pil)
        error = None
    except Exception as exc:  # noqa: BLE001
        ocr_text, error = "", f"ocr failed: {exc}"
    ocr_seconds = time.perf_counter() - t0

    description, desc_seconds, detail = _describe_record(cfg, pil)
    text, source = build_image_text(description, ocr_text)
    index.points.extend(_image_points(entry.path, page, text, source, description, str(image_path)))
    return ImageRecord(file=entry.path, page=page, image_path=image_path, ocr_text=ocr_text,
                       description=description, ocr_seconds=ocr_seconds, desc_seconds=desc_seconds,
                       error=error, **detail)


# ---------------------------------------------------------------------------
# Embedding, collection, retrieval
# ---------------------------------------------------------------------------

async def _embed_points(points: list[dict], rag: dict) -> list[list[float]]:
    from ragnart.embeddings import embed_batch

    texts = [p["text"] if p["text"].strip() else PurePosixPath(p["file"]).stem for p in points]
    return await embed_batch(texts, model=rag["embedding_model"], ollama_url=rag["ollama_url"],
                             concurrency=int(rag.get("embed_concurrency", 5)))


def _sparse(text: str) -> tuple[list[int], list[float]]:
    from ragnart.embeddings import embed_sparse

    if not text.strip():
        return [], []
    return embed_sparse(text)


def _build_collection(client: Any, with_image: bool) -> None:
    from qdrant_client.models import Distance, Modifier, SparseVectorParams, VectorParams

    from ragnart.schema import SPARSE_VECTOR_NAME

    vectors = {"": VectorParams(size=1024, distance=Distance.COSINE)}
    if with_image:
        vectors[IMAGE_VECTOR_NAME] = VectorParams(size=QWEN_EMBED_DIM, distance=Distance.COSINE)
    client.create_collection(
        collection_name="mm_bench",
        vectors_config=vectors,
        sparse_vectors_config={SPARSE_VECTOR_NAME: SparseVectorParams(modifier=Modifier.IDF)},
    )


async def _retrieve_all(client: Any, cat: Catalogue, rag: dict, args: argparse.Namespace, with_image: bool,
                        query_ids: set[str]) -> list[dict]:
    from qdrant_client.models import Fusion, FusionQuery, Prefetch, SparseVector

    from ragnart.embeddings import embed_text
    from ragnart.rerank import rerank
    from ragnart.schema import FIELD_TEXT, SPARSE_VECTOR_NAME

    hybrid = rag.get("hybrid", {}) or {}
    dense_fetch = int(hybrid.get("dense_fetch", 30))
    sparse_fetch = int(hybrid.get("sparse_fetch", 30))
    rerank_cfg = rag.get("rerank", {}) or {}
    use_rerank = not args.no_rerank
    if use_rerank:
        outer = int(rerank_cfg.get("fetch_cap", 30))
    else:
        outer = min(dense_fetch + sparse_fetch, 50)

    rows: list[dict] = []
    queries = [q for q in cat.queries if q.id in query_ids]
    if with_image:
        q_image = _embed_queries_qwen([q.query for q in queries]) if queries else []
    for qi, q in enumerate(queries):
        q_dense = await embed_text(q.query, model=rag["embedding_model"], ollama_url=rag["ollama_url"])
        s_idx, s_val = _sparse(q.query)
        prefetch = [Prefetch(query=q_dense, using="", limit=dense_fetch)]
        if s_idx:
            prefetch.append(Prefetch(query=SparseVector(indices=s_idx, values=s_val),
                                     using=SPARSE_VECTOR_NAME, limit=sparse_fetch))
        if with_image:
            prefetch.append(Prefetch(query=q_image[qi], using=IMAGE_VECTOR_NAME, limit=dense_fetch))
        res = client.query_points(
            collection_name="mm_bench",
            prefetch=prefetch,
            query=FusionQuery(fusion=Fusion.RRF),
            limit=outer,
            with_payload=True,
        )
        candidates = [
            {FIELD_TEXT: p.payload.get("text", ""), "file": p.payload["file"], "page": p.payload.get("page"),
             "kind": p.payload.get("kind"), "source": p.payload.get("source"), "score": p.score,
             "point_id": p.id}
            for p in res.points
        ]
        rerank_ok = None
        if use_rerank and candidates:
            candidates, rerank_ok = await rerank(q.query, candidates, rerank_cfg)
        files = dedupe_to_files(candidates)
        top_files = [c["file"] for c in files[: args.k]]
        rows.append({
            "id": q.id,
            "query": q.query,
            "type": q.type,
            "expected": [{"file": e.file, "page": e.page} for e in q.expected],
            "expected_files": [e.file for e in q.expected],
            "top_files": [c["file"] for c in files],
            "ranking": [{"file": c["file"], "page": c["page"], "kind": c["kind"], "source": c["source"],
                         "score": c["score"], "rerank_score": c.get("rerank_score")} for c in files],
            "rerank_ok": rerank_ok,
            "hit": any(f in {e.file for e in q.expected} for f in top_files),
            "rank": next((i + 1 for i, c in enumerate(files)
                          if c["file"] in {e.file for e in q.expected}), None),
            "page_hit": page_hit(candidates, top_files, q.expected),
        })
    return rows


def _run(args: argparse.Namespace) -> int:
    from qdrant_client import QdrantClient

    cat = load_catalogue(args.catalogue, root_override=args.root)
    config = load_config(args.config)
    rag = config["rag"]
    prompt = Path(args.prompt_file).read_text(encoding="utf-8") if args.prompt_file else DEFAULT_PROMPT
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    work_dir = WORK_ROOT / f"{cat.corpus}-{args.variant}-{ts}"
    work_dir.mkdir(parents=True, exist_ok=True)
    with_image = args.variant == "imgvec-qwen3vlemb2b"

    t_start = time.perf_counter()
    index = _index_catalogue(cat, args.variant, args, prompt, work_dir, args.limit_files)
    # A query runs only when every file it expects was indexed (--limit-files and skipped files shrink the set).
    indexed_files = {p["file"] for p in index.points}
    query_ids = {q.id for q in cat.queries if all(e.file in indexed_files for e in q.expected)}

    texts = [p["text"] for p in index.points]
    vectors = asyncio.run(_embed_points(index.points, rag)) if index.points else []

    image_vectors: dict[int, list[float]] = {}
    if with_image:
        img_points = [i for i, p in enumerate(index.points) if p["kind"] == "image" and p["image_path"]]
        if img_points:
            t0 = time.perf_counter()
            vecs = _embed_images_qwen([Path(index.points[i]["image_path"]) for i in img_points])
            image_embed_seconds = time.perf_counter() - t0
            image_vectors = dict(zip(img_points, vecs))
        else:
            image_embed_seconds = 0.0
    else:
        image_embed_seconds = None

    client = QdrantClient(location=":memory:")
    _build_collection(client, with_image)
    from qdrant_client.models import PointStruct, SparseVector

    from ragnart.schema import SPARSE_VECTOR_NAME

    batch = []
    for i, (p, v) in enumerate(zip(index.points, vectors)):
        s_idx, s_val = _sparse(p["text"])
        named: dict[str, Any] = {"": v}
        if s_idx:
            named[SPARSE_VECTOR_NAME] = SparseVector(indices=s_idx, values=s_val)
        if i in image_vectors:
            named[IMAGE_VECTOR_NAME] = image_vectors[i]
        batch.append(PointStruct(id=i, vector=named, payload={
            "file": p["file"], "page": p["page"], "kind": p["kind"], "source": p["source"],
            "text": p["text"], "description": p["description"], "image_path": p["image_path"],
        }))
    if batch:
        client.upsert(collection_name="mm_bench", points=batch)

    rows = asyncio.run(_retrieve_all(client, cat, rag, args, with_image, query_ids))
    k = args.k
    summary = summarise(rows, k)
    skipped_queries = sorted(q.id for q in cat.queries if q.id not in query_ids)

    image_records = [
        {"file": r.file, "page": r.page, "image_path": str(r.image_path) if r.image_path else None,
         "ocr_seconds": round(r.ocr_seconds, 3), "desc_seconds": (round(r.desc_seconds, 3)
                                                                  if r.desc_seconds is not None else None),
         "ocr_chars": len(r.ocr_text), "ocr_text": r.ocr_text, "description": r.description,
         "desc_chars": len(r.description) if r.description else 0,
         "desc_finish": r.desc_finish, "reasoning_chars": r.reasoning_chars,
         "desc_error": r.desc_error, "error": r.error}
        for r in index.images
    ]
    ocr_times = [r.ocr_seconds for r in index.images]
    desc_times = [r.desc_seconds for r in index.images if r.desc_seconds is not None]
    reasoning = [r.reasoning_chars for r in index.images if r.reasoning_chars is not None]
    described = [r for r in index.images if r.desc_seconds is not None]
    desc_summary = None
    if described:
        desc_summary = {
            "pictures": len(described),
            "empty": sum(1 for r in described if not r.description and not r.desc_error),
            "errors": sum(1 for r in described if r.desc_error),
            "finish_length": sum(1 for r in described if r.desc_finish == "length"),
            "reasoning_chars_mean": (sum(reasoning) / len(reasoning)) if reasoning else None,
            "reasoning_returned": len(reasoning),
        }
    timing = {
        "images": len(index.images),
        "ocr_seconds_per_image": (sum(ocr_times) / len(ocr_times)) if ocr_times else None,
        "desc_seconds_per_image": (sum(desc_times) / len(desc_times)) if desc_times else None,
        "image_embed_seconds_total": image_embed_seconds,
        "index_seconds_total": round(time.perf_counter() - t_start, 2),
    }
    out = {
        "run": {"ts_utc": ts, "corpus": cat.corpus, "variant": args.variant,
                "catalogue": cat.source, "root_used": cat.root, "k": k,
                "rerank": not args.no_rerank, "limit_files": args.limit_files},
        "config": {
            "embedding_model": rag["embedding_model"],
            "sparse": "fastembed Qdrant/bm25 (SPARSE_VECTOR_NAME, IDF)",
            "rerank_model": (rag.get("rerank") or {}).get("model") if not args.no_rerank else None,
            "vlm_model": None if not args.variant.startswith("desc-") else
            (args.vlm_model or VARIANT_VLM_MODEL[args.variant]),
            "vlm_url_kind": "OpenAI-compatible chat completions (local)" if args.variant.startswith("desc-") else None,
            "image_embed_model": QWEN_EMBED_MODEL if with_image else None,
            "image_embed_dim": QWEN_EMBED_DIM if with_image else None,
            "seed": args.seed, "temperature": 0, "max_tokens": args.max_tokens,
            "prompt_sha256": prompt_hash(prompt), "prompt": prompt,
            "docling_version": md.version("docling"), "docling_core_version": md.version("docling-core"),
            "qdrant_client_version": md.version("qdrant-client"),
            "python": sys.version.split()[0],
        },
        "summary": summary,
        "descriptions": desc_summary,
        "timing": timing,
        "peak_rss_mib": round(peak_rss_mb(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, sys.platform), 1),
        "skipped_files": index.skipped,
        "queries_not_run": skipped_queries,
        "queries": rows,
        "images": image_records,
        "text_chunks": sum(1 for p in index.points if p["kind"] == "text"),
        "image_chunks": sum(1 for p in index.points if p["kind"] == "image"),
    }
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path = args.out_dir / f"{cat.corpus}-{args.variant}-{ts}.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"written": str(out_path), "summary": summary, "descriptions": desc_summary,
                      "timing": timing, "peak_rss_mib": out["peak_rss_mib"],
                      "skipped_files": len(index.skipped)}, indent=2))
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="E0 multimodal retrieval evaluation (see module docstring).")
    p.add_argument("--catalogue", required=True, help="catalogue YAML (instance file, not in this repository)")
    p.add_argument("--variant", required=True, choices=VARIANTS)
    p.add_argument("--root", default=None, help="absolute corpus root; replaces the catalogue root")
    p.add_argument("--config", default=None, help="ragnart.yaml (embedding, sparse, reranker settings)")
    p.add_argument("--vlm-url", default=DEFAULT_VLM_URL, help="OpenAI-compatible chat completions URL")
    p.add_argument("--vlm-model", default=None, help="override the variant's VLM model name")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    p.add_argument("--prompt-file", default=None, help="prompt text; default is the constant in this file")
    p.add_argument("--k", type=int, default=5)
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    p.add_argument("--no-rerank", action="store_true")
    p.add_argument("--limit-files", type=int, default=None, help="debug: index only the first N files")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.k < 1 or args.max_tokens < 1:
        print("error: --k and --max-tokens must be >= 1", file=sys.stderr)
        return 2
    try:
        return _run(args)
    except (CatalogueError, ConfigError, OSError, yaml.YAMLError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
