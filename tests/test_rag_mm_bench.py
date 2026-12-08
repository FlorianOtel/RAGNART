"""
Pure-function tests of utils/rag_mm_bench.py: catalogue validation, the metrics, the exclusion helper and the
file-level dedupe. No network, no model, no Qdrant server; the module's heavy imports are lazy.
"""

from __future__ import annotations

import copy
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

UTILS_DIR = Path(__file__).resolve().parent.parent / "utils"


def _load(name: str):
    """Import utils/<name>.py as a module without touching sys.path."""
    spec = importlib.util.spec_from_file_location(name, UTILS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module   # dataclasses look the module up by name while the class is built
    spec.loader.exec_module(module)
    return module


mm = _load("rag_mm_bench")

ROOT = "/abs/corpus/root"


def _catalogue() -> dict:
    return {
        "corpus": "test-corpus",
        "root": ROOT,
        "files": [
            {"path": "a/chart.png", "kind": "image"},
            {"path": "b/deck.docx", "kind": "docx", "note": "two pictures"},
            {"path": "c/guide.pdf", "kind": "pdf"},
            {"path": "d/data.xlsx", "kind": "xlsx"},
            {"path": "e/notes.md", "kind": "md"},
        ],
        "queries": [
            {"id": "q1", "query": "bar chart of sales", "type": "image-content",
             "expected": [{"file": "a/chart.png"}]},
            {"id": "q2", "query": "pricing section", "type": "text-control",
             "expected": [{"file": "c/guide.pdf", "page": 12}]},
        ],
    }


# ---------------------------------------------------------------------------
# Catalogue parsing and validation
# ---------------------------------------------------------------------------

def test_valid_catalogue_parses():
    cat = mm.parse_catalogue(_catalogue())
    assert cat.corpus == "test-corpus"
    assert cat.root == ROOT
    assert [f.kind for f in cat.files] == ["image", "docx", "pdf", "xlsx", "md"]
    assert cat.queries[1].expected[0].page == 12
    assert cat.queries[0].expected[0].page is None
    assert cat.file_paths() == {f.path for f in cat.files}


def test_catalogue_with_description_parses():
    data = _catalogue()
    data["description"] = "Private inventory of a test folder."
    cat = mm.parse_catalogue(data)
    assert cat.description == "Private inventory of a test folder."
    assert cat.corpus == "test-corpus"
    assert mm.parse_catalogue(_catalogue()).description == ""


def test_root_override_replaces_catalogue_root():
    cat = mm.parse_catalogue(_catalogue(), root_override="/other/root")
    assert cat.root == "/other/root"


def test_relative_root_override_rejected():
    with pytest.raises(mm.CatalogueError, match="absolute"):
        mm.parse_catalogue(_catalogue(), root_override="relative/root")


def test_expected_file_must_exist_in_files():
    data = _catalogue()
    data["queries"][0]["expected"] = [{"file": "missing/file.png"}]
    with pytest.raises(mm.CatalogueError, match="must name a file listed under files"):
        mm.parse_catalogue(data)


@pytest.mark.parametrize("kind", ["jpg", "pptx", "", None])
def test_bad_file_kind_rejected(kind):
    data = _catalogue()
    data["files"][0]["kind"] = kind
    with pytest.raises(mm.CatalogueError, match="kind"):
        mm.parse_catalogue(data)


@pytest.mark.parametrize("qtype", ["image", "text", None])
def test_bad_query_type_rejected(qtype):
    data = _catalogue()
    data["queries"][0]["type"] = qtype
    with pytest.raises(mm.CatalogueError, match="type"):
        mm.parse_catalogue(data)


@pytest.mark.parametrize("page", [0, -1, "3", 2.5, True])
def test_page_must_be_positive_int(page):
    data = _catalogue()
    data["queries"][0]["expected"] = [{"file": "a/chart.png", "page": page}]
    with pytest.raises(mm.CatalogueError, match="page"):
        mm.parse_catalogue(data)


def test_absolute_or_parent_file_path_rejected():
    for bad in ("/etc/passwd", "../outside.png"):
        data = _catalogue()
        data["files"][0]["path"] = bad
        with pytest.raises(mm.CatalogueError, match="relative"):
            mm.parse_catalogue(data)


def test_excluded_noise_path_rejected():
    data = _catalogue()
    data["files"].append({"path": "x/@eaDir/thumb.png", "kind": "image"})
    with pytest.raises(mm.CatalogueError, match="excluded"):
        mm.parse_catalogue(data)


def test_duplicate_file_and_query_ids_rejected():
    data = _catalogue()
    data["files"].append({"path": "a/chart.png", "kind": "image"})
    with pytest.raises(mm.CatalogueError, match="duplicate file"):
        mm.parse_catalogue(data)
    data = _catalogue()
    data["queries"][1]["id"] = "q1"
    with pytest.raises(mm.CatalogueError, match="duplicate id"):
        mm.parse_catalogue(data)


def test_unknown_key_rejected():
    data = copy.deepcopy(_catalogue())
    data["files"][0]["kind_typo"] = "image"
    with pytest.raises(mm.CatalogueError, match="unknown key"):
        mm.parse_catalogue(data)


def test_empty_expected_rejected():
    data = _catalogue()
    data["queries"][0]["expected"] = []
    with pytest.raises(mm.CatalogueError, match="expected"):
        mm.parse_catalogue(data)


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------

def test_recall_at_k_counts_any_expected_in_top_k():
    ranked = [["a", "b", "c"], ["x", "y", "z"], ["m", "n"]]
    expected = [{"b"}, {"z"}, {"q"}]
    assert mm.recall_at_k(ranked, expected, 2) == pytest.approx(1 / 3)   # only query 1 has b in top 2
    assert mm.recall_at_k(ranked, expected, 3) == pytest.approx(2 / 3)   # z now in top 3
    assert mm.recall_at_k(ranked, expected, 10) == pytest.approx(2 / 3)


def test_recall_at_k_empty_is_zero():
    assert mm.recall_at_k([], [], 5) == 0.0


def test_mrr_uses_first_expected_rank():
    ranked = [["a", "b", "c"], ["x", "y"], ["m"]]
    expected = [{"b", "c"}, {"nope"}, {"m"}]
    # 1/2 for query 1 (first hit at rank 2), 0 for query 2, 1 for query 3
    assert mm.mrr(ranked, expected) == pytest.approx((0.5 + 0.0 + 1.0) / 3)


def test_mrr_empty_is_zero():
    assert mm.mrr([], []) == 0.0


def test_summarise_splits_by_type_and_reports_page_hit():
    rows = [
        {"type": "image-content", "top_files": ["a"], "expected_files": ["a"], "page_hit": None},
        {"type": "image-content", "top_files": ["b", "a"], "expected_files": ["a"], "page_hit": True},
        {"type": "text-control", "top_files": ["z"], "expected_files": ["a"], "page_hit": False},
    ]
    out = mm.summarise(rows, 1)
    assert out["overall"]["n"] == 3
    assert out["overall"]["recall_at_1"] == pytest.approx(1 / 3)
    assert out["image-content"]["n"] == 2
    assert out["image-content"]["recall_at_1"] == pytest.approx(0.5)
    assert out["overall"]["page_hit_at_1"] == pytest.approx(0.5)
    assert out["overall"]["page_n"] == 2


@pytest.mark.parametrize(
    ("path", "excluded"),
    [
        ("a/b/@eaDir/thumb.png", True),
        ("@eaDir/x.png", True),
        ("a/photo.png@SynoEAStream", True),
        ("a/._photo.png", True),
        ("a/photo.png", False),
        ("a/eaDir/photo.png", False),
        ("a/notes@SynoEAStream.txt", False),
        ("a/.hidden.png", False),
        ("a/b.png._x", False),
    ],
)
def test_is_excluded(path, excluded):
    assert mm.is_excluded(path) is excluded


def test_dedupe_to_files_keeps_first_chunk_and_its_page():
    chunks = [
        {"file": "a", "page": 3, "score": 0.9},
        {"file": "b", "page": None, "score": 0.8},
        {"file": "a", "page": 7, "score": 0.7},
        {"file": "c", "page": 1, "score": 0.6},
    ]
    files = mm.dedupe_to_files(chunks)
    assert [f["file"] for f in files] == ["a", "b", "c"]
    assert files[0]["page"] == 3


def test_page_hit_needs_expected_page_in_top_file_candidates():
    chunks = [{"file": "a", "page": 1}, {"file": "a", "page": 4}, {"file": "b", "page": 2}]
    expected = [mm.Expected(file="a", page=4)]
    assert mm.page_hit(chunks, ["a", "b"], expected) is True
    assert mm.page_hit(chunks, ["b"], expected) is False          # a is outside the top files
    assert mm.page_hit(chunks, ["a"], [mm.Expected(file="a")]) is None  # no page expected


def test_build_image_text_joins_description_and_ocr():
    text, source = mm.build_image_text("A bar chart.", "Sales 2020")
    assert text == "A bar chart.\n\nSales 2020"
    assert source == "desc+ocr"


def test_build_image_text_ocr_only_and_empty():
    assert mm.build_image_text(None, "Sales") == ("Sales", "ocr")
    assert mm.build_image_text("   ", "") == ("", "ocr")


def test_peak_rss_units_by_platform():
    mib = 2
    assert mm.peak_rss_mb(mib * 1024, "linux") == pytest.approx(2.0)          # Linux: KB
    assert mm.peak_rss_mb(mib * 1024 * 1024, "darwin") == pytest.approx(2.0)  # macOS: bytes


def test_prompt_hash_is_stable_and_sensitive():
    assert mm.prompt_hash("abc") == mm.prompt_hash("abc")
    assert mm.prompt_hash("abc") != mm.prompt_hash("abd")
    assert len(mm.prompt_hash(mm.DEFAULT_PROMPT)) == 64


def test_variant_names_and_vlm_models():
    assert mm.VARIANTS == ("ocr", "desc-qwen3vl4b", "desc-granite2b", "imgvec-qwen3vlemb2b")
    assert mm.VARIANT_VLM_MODEL["desc-qwen3vl4b"] == "qwen3-vl:4b"
    assert mm.VARIANT_VLM_MODEL["desc-granite2b"] == "granite3.2-vision:2b"


def test_help_runs():
    result = subprocess.run(
        [sys.executable, str(UTILS_DIR / "rag_mm_bench.py"), "--help"],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "--catalogue" in result.stdout
    assert "--variant" in result.stdout
