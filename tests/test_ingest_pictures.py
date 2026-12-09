"""
Picture tests for ragnart/ingest.py (pipeline p2, multimodal-RAG S1).

No live service and no model is loaded. The docling picture classifier is replaced by a fake that labels every
picture with a chosen class (its weights are not on this host and are not fetched). Picture OCR is replaced by a fixed
text, and the vision model's HTTP call by a fake response. Qdrant is a MagicMock and the embedder an AsyncMock.

DOCX and PPTX go through real docling conversions of fixtures written into tmp_path: their SimplePipeline loads no
model, so the markdown identity with p1 and the slide numbers of pictures are checked on the real output. The PDF
identity check runs only when docling's layout weights are already in the local Hugging Face cache; the suite never
downloads them.
"""

from __future__ import annotations

import asyncio
import logging
import os
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from PIL import Image

from conftest import TEST_ALIAS, TEST_RAG_MODEL

from ragnart import config as config_module
from ragnart import endpoint, ingest
from ragnart.ingest import ParsedDocument, PictureRecord, ingest_content
from ragnart.schema import (
    CHUNK_KIND_PICTURE,
    CHUNK_KIND_TEXT,
    CURRENT_PIPELINE_VERSION,
    FIELD_CHUNK_KIND,
    FIELD_DESCRIPTION_MODEL,
    FIELD_GENERATED,
    FIELD_PAGE,
    FIELD_PIPELINE_VERSION,
    PICTURE_DESCRIPTION_MAX_TOKENS,
    PICTURE_DESCRIPTION_MODEL,
    PICTURE_DESCRIPTION_PROMPT,
    PICTURE_DESCRIPTION_SEED,
    PICTURE_DESCRIPTION_TEMPERATURE,
)

RAG_CFG = {
    "embedding_model": "bge-m3", "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {"max_text_file_size_bytes": 5_000_000, "fffd_ratio_threshold": 0.005, "max_chunks_per_item": 5000},
}
IMAGE_URL = "http://models.example.invalid:11434/v1/chat/completions"
DESCRIPTION = "A bar chart of sales by region, with the largest bar in the north."
OCR_TEXT = "PHOTO CAPTION"


# ---------------------------------------------------------------------------
# Fixtures: pictures, documents, and the replaced models
# ---------------------------------------------------------------------------

def _write_png(path: Path, size: tuple[int, int]) -> Path:
    img = Image.new("RGB", size, "white")
    img.paste((30, 90, 200), (10, 10, size[0] - 10, size[1] - 10))
    img.save(path, format="PNG")
    return path


@pytest.fixture
def picture(tmp_path) -> Path:
    """A picture of 320 x 200 pixels: above the minimum size."""
    return _write_png(tmp_path / "picture.png", (320, 200))


@pytest.fixture
def docx_with_picture(tmp_path, picture) -> Path:
    from docx import Document
    from docx.shared import Inches

    doc = Document()
    doc.add_paragraph("Quarterly report body text about the northern region.")
    doc.add_picture(str(picture), width=Inches(2))
    path = tmp_path / "report.docx"
    doc.save(path)
    return path


@pytest.fixture
def pptx_with_picture_on_slide_two(tmp_path, picture) -> Path:
    from pptx import Presentation
    from pptx.util import Inches

    prs = Presentation()
    first = prs.slides.add_slide(prs.slide_layouts[5])
    first.shapes.title.text = "Slide one title"
    second = prs.slides.add_slide(prs.slide_layouts[5])
    second.shapes.title.text = "Slide two title"
    second.shapes.add_picture(str(picture), Inches(1), Inches(2), width=Inches(3))
    path = tmp_path / "deck.pptx"
    prs.save(path)
    return path


@pytest.fixture(autouse=True)
def fresh_thread_converters(monkeypatch):
    """Each test builds its own converters, so no pipeline from an earlier test is reused."""
    monkeypatch.setattr(ingest, "_thread_local", threading.local())


@pytest.fixture
def classifier(monkeypatch) -> dict:
    """
    Replace docling's picture classifier. Every picture gets the class in state['label'] (None: no classification).
    The replacement does not load weights: its initialiser builds no engine.
    """
    from docling.models.stages.picture_classifier import document_picture_classifier as module
    from docling_core.types.doc.document import PictureClassificationMetaField, PictureClassificationPrediction, PictureMeta

    state = {"label": "photograph"}

    def init(self, enabled, artifacts_path, options, accelerator_options, enable_remote_services=False):
        self.enabled = enabled
        self.options = options
        self.engine = None
        self._classes = {}

    def call(self, doc, element_batch):
        for element in element_batch:
            if state["label"] is not None:
                prediction = PictureClassificationPrediction(
                    class_name=state["label"], confidence=0.9, created_by="fake-classifier",
                )
                element.item.meta = PictureMeta(classification=PictureClassificationMetaField(predictions=[prediction]))
            yield element.item

    monkeypatch.setattr(module.DocumentPictureClassifier, "__init__", init)
    monkeypatch.setattr(module.DocumentPictureClassifier, "__call__", call)
    # A standalone image is classified by ingest._classify_image (the classifier's engine, run directly). The same label answers.
    monkeypatch.setattr(ingest, "_classify_image", lambda pil: state["label"])
    return state


@pytest.fixture
def events() -> list[str]:
    """The order of the model calls within a test: 'ocr', 'vlm' and 'embed' entries."""
    return []


@pytest.fixture
def ocr(monkeypatch, events):
    calls: list[int] = []

    def fake_ocr(pil):
        calls.append(pil.size[0])
        events.append("ocr")
        return OCR_TEXT

    monkeypatch.setattr(ingest, "_ocr_picture", fake_ocr)
    return calls


@pytest.fixture
def vlm(monkeypatch, events):
    """The vision model's HTTP call. `vlm.payloads` records each request; `vlm.response` (or `vlm.error`) answers it."""

    class Fake:
        payloads: list[dict] = []
        response: httpx.Response | None = None
        error: Exception | None = None

        def __call__(self, url, payload):
            self.payloads.append({"url": url, **payload})
            events.append("vlm")
            if self.error is not None:
                raise self.error
            if self.response is not None:
                return self.response
            return httpx.Response(
                200, json={"choices": [{"message": {"content": DESCRIPTION}, "finish_reason": "stop"}]},
                request=httpx.Request("POST", url),
            )

    fake = Fake()
    fake.payloads = []
    monkeypatch.setattr(ingest, "_vlm_post", fake)
    return fake


@pytest.fixture(autouse=True)
def embedder(monkeypatch, events):
    embed = AsyncMock(side_effect=lambda texts, **_kwargs: events.append("embed") or [[0.1, 0.2, 0.3, 0.4] for _ in texts])
    monkeypatch.setattr(ingest, "embed_batch", embed)
    monkeypatch.setattr(ingest, "_is_sparse_ready", lambda _client, _name: False)
    return embed


def _ingest_spool(path: Path, key: str, file_type: str, image_url: str | None = IMAGE_URL):
    """Run ingest_content() on a spool copy of `path`, declared as `file_type`. Returns (result, mock Qdrant client)."""
    client = MagicMock()
    result = asyncio.run(ingest_content(
        source_id="nas", key=key, owner="owner-a", rag_cfg=RAG_CFG, qdrant_client=client,
        collection_name=TEST_ALIAS, spool_path=str(path), file_type=file_type,
        image_description_url=image_url,
    ))
    return result, client


def _points(client: MagicMock) -> list:
    return [point for call in client.upsert.call_args_list for point in call.kwargs["points"]]


def _picture_points(client: MagicMock) -> list:
    return [point for point in _points(client) if point.payload[FIELD_CHUNK_KIND] == CHUNK_KIND_PICTURE]


# ---------------------------------------------------------------------------
# Text is unchanged: one conversion, the p1 markdown, the p1 text chunks
# ---------------------------------------------------------------------------

def _p1_markdown(path: Path, file_type: str) -> str:
    """The markdown of the p1 converter (no picture options), for the same file."""
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import ConvertPipelineOptions
    from docling.document_converter import DocumentConverter, PowerpointFormatOption, WordFormatOption

    cpu = AcceleratorOptions(device=AcceleratorDevice.CPU)
    if file_type == "docx":
        options = {InputFormat.DOCX: WordFormatOption(pipeline_options=ConvertPipelineOptions(accelerator_options=cpu))}
    else:
        options = {InputFormat.PPTX: PowerpointFormatOption(pipeline_options=ConvertPipelineOptions(accelerator_options=cpu))}
    return DocumentConverter(format_options=options).convert(source=str(path)).document.export_to_markdown()


@pytest.mark.parametrize("fixture_name, file_type", [
    ("docx_with_picture", "docx"),
    ("pptx_with_picture_on_slide_two", "pptx"),
])
def test_markdown_with_picture_options_is_byte_identical_to_p1(request, fixture_name, file_type, classifier):
    path = request.getfixturevalue(fixture_name)

    markdown, doc = ingest._docling_markdown(str(path), file_type)

    assert doc is not None and len(doc.pictures) == 1
    assert markdown.encode("utf-8") == _p1_markdown(path, file_type).encode("utf-8")


def _hf_hub_dir() -> Path:
    """The Hugging Face hub cache: $HF_HOME/hub when HF_HOME is set, else ~/.cache/huggingface/hub."""
    home = os.environ.get("HF_HOME")
    return (Path(home) if home else Path.home() / ".cache" / "huggingface") / "hub"


@pytest.mark.skipif(
    not (any(_hf_hub_dir().glob("models--docling-project--docling-layout*"))
         and any(_hf_hub_dir().glob("models--docling-project--DocumentFigureClassifier*"))),
    reason="docling's layout and picture classifier weights are not in the local Hugging Face cache; "
           "the suite does not download them (set HF_HOME to a cache that has them to run this test)",
)
def test_pdf_markdown_with_picture_options_is_byte_identical_to_p1(tmp_path, picture):
    # No classifier fake: the real DocumentFigureClassifier runs, so the p2 converter is the one in production.
    pdf = tmp_path / "page.pdf"
    Image.open(picture).convert("RGB").save(pdf, "PDF", resolution=100.0)
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import RapidOcrOptions, ThreadedPdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    cpu = AcceleratorOptions(device=AcceleratorDevice.CPU)
    p1_options = ThreadedPdfPipelineOptions(
        accelerator_options=cpu, do_ocr=True,
        ocr_options=RapidOcrOptions(lang=["chinese"], backend="onnxruntime", bitmap_area_threshold=0.05,
                                    force_full_page_ocr=False),
    )
    p1 = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=p1_options)})
    p1_markdown = p1.convert(source=str(pdf)).document.export_to_markdown()

    markdown, _doc = ingest._docling_markdown(str(pdf), "pdf")

    assert markdown.encode("utf-8") == p1_markdown.encode("utf-8")


def test_one_docling_conversion_per_item_with_pictures(monkeypatch, docx_with_picture, classifier, ocr, vlm):
    real = ingest._build_converter()
    conversions: list[str] = []

    class CountingConverter:
        def convert(self, source):
            conversions.append(str(source))
            return real.convert(source=source)

    monkeypatch.setattr(ingest, "_get_converter", lambda: CountingConverter())

    parsed = ingest._parse_document(str(docx_with_picture), "docx", IMAGE_URL, "report.docx")

    assert len(conversions) == 1
    assert [record.generated for record in parsed.pictures] == [True]


def test_text_chunks_are_the_p1_chunks_of_the_p1_markdown(docx_with_picture, classifier, ocr, vlm):
    result, client = _ingest_spool(docx_with_picture, "/srv/nas/report.docx", "docx")

    assert result.status == "completed"
    text_points = [point for point in _points(client) if point.payload[FIELD_CHUNK_KIND] == CHUNK_KIND_TEXT]
    expected_pairs, _strategy = ingest._select_chunks(_p1_markdown(docx_with_picture, "docx"), "docx")
    assert [(p.payload["text"], p.payload["parent_text"], p.payload["chunk_index"]) for p in text_points] == [
        (child, parent, index) for index, (child, parent) in enumerate(expected_pairs)
    ]
    assert all(p.payload[FIELD_PAGE] == 0 for p in text_points)
    assert all(p.payload[FIELD_PIPELINE_VERSION] == CURRENT_PIPELINE_VERSION for p in _points(client))


# ---------------------------------------------------------------------------
# Picture chunks: page or slide, the description, the OCR join, the flags
# ---------------------------------------------------------------------------

def test_pptx_picture_carries_its_slide_number(pptx_with_picture_on_slide_two, classifier, ocr, vlm):
    parsed = ingest._parse_document(str(pptx_with_picture_on_slide_two), "pptx", IMAGE_URL, "deck.pptx")

    assert [record.page for record in parsed.pictures] == [2]


def test_docx_picture_has_page_zero_because_docling_gives_no_page(docx_with_picture, classifier, ocr, vlm):
    parsed = ingest._parse_document(str(docx_with_picture), "docx", IMAGE_URL, "report.docx")

    assert [record.page for record in parsed.pictures] == [0]


def test_picture_chunk_has_kind_page_description_and_model(pptx_with_picture_on_slide_two, classifier, ocr, vlm):
    result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    pictures = _picture_points(client)
    assert result.status == "completed" and len(pictures) == 1
    payload = pictures[0].payload
    assert payload[FIELD_PAGE] == 2
    assert payload[FIELD_GENERATED] is True
    assert payload[FIELD_DESCRIPTION_MODEL] == PICTURE_DESCRIPTION_MODEL == "granite-vision-5.0:4b-q4km"
    assert payload["text"] == f"{DESCRIPTION}\n\n{OCR_TEXT}"
    assert payload["text"] == payload["parent_text"]
    assert payload[FIELD_PIPELINE_VERSION] == CURRENT_PIPELINE_VERSION


def test_picture_chunks_follow_the_text_chunks_and_every_p2_point_has_a_kind(
    pptx_with_picture_on_slide_two, classifier, ocr, vlm,
):
    _result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    points = _points(client)
    kinds = [point.payload[FIELD_CHUNK_KIND] for point in points]
    assert kinds == sorted(kinds, key=lambda kind: kind == CHUNK_KIND_PICTURE)
    assert set(kinds) == {CHUNK_KIND_TEXT, CHUNK_KIND_PICTURE}
    assert [point.payload["chunk_index"] for point in points] == list(range(len(points)))


def test_every_description_happens_before_the_item_is_embedded(pptx_with_picture_on_slide_two, classifier, ocr, vlm, events):
    _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    assert events.index("embed") > max(index for index, event in enumerate(events) if event in ("ocr", "vlm"))


def test_request_has_the_pinned_model_settings_and_the_e0_prompt(pptx_with_picture_on_slide_two, classifier, ocr, vlm):
    _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    assert len(vlm.payloads) == 1
    payload = vlm.payloads[0]
    assert payload["url"] == IMAGE_URL
    assert payload["model"] == "granite-vision-5.0:4b-q4km"
    assert (payload["seed"], payload["temperature"], payload["max_tokens"]) == (
        PICTURE_DESCRIPTION_SEED, PICTURE_DESCRIPTION_TEMPERATURE, PICTURE_DESCRIPTION_MAX_TOKENS,
    ) == (0, 0, 1000)
    content = payload["messages"][0]["content"]
    assert content[0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert content[1] == {"type": "text", "text": PICTURE_DESCRIPTION_PROMPT}
    assert PICTURE_DESCRIPTION_PROMPT.startswith("Describe what this image shows, factually and without speculation.")


def test_text_only_item_makes_no_description_request(tmp_path, vlm):
    from docx import Document

    doc = Document()
    doc.add_paragraph("Only text, no picture.")
    path = tmp_path / "plain.docx"
    doc.save(path)

    result, client = _ingest_spool(path, "/srv/nas/plain.docx", "docx")

    assert result.status == "completed"
    assert vlm.payloads == []
    assert all(point.payload[FIELD_CHUNK_KIND] == CHUNK_KIND_TEXT for point in _points(client))


# ---------------------------------------------------------------------------
# The filter: a small or decorative picture has no chunk and no request
# ---------------------------------------------------------------------------

def test_tiny_picture_is_not_described_and_has_no_chunk(tmp_path, monkeypatch, classifier, ocr, vlm):
    from docx import Document
    from docx.shared import Inches

    tiny = _write_png(tmp_path / "bullet.png", (40, 40))
    doc = Document()
    doc.add_paragraph("Text around a small bullet picture.")
    doc.add_picture(str(tiny), width=Inches(0.3))
    path = tmp_path / "bullets.docx"
    doc.save(path)

    result, client = _ingest_spool(path, "/srv/nas/bullets.docx", "docx")

    assert result.status == "completed"
    assert vlm.payloads == [] and ocr == []
    assert _picture_points(client) == []


@pytest.mark.parametrize("label", sorted(ingest.PICTURE_SKIP_CLASSES))
def test_decorative_class_is_not_described_and_has_no_chunk(label, pptx_with_picture_on_slide_two, classifier, ocr, vlm):
    classifier["label"] = label

    _result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    assert vlm.payloads == [] and ocr == []
    assert _picture_points(client) == []


def test_content_class_is_described(pptx_with_picture_on_slide_two, classifier, ocr, vlm):
    classifier["label"] = "bar_chart"

    _result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    assert len(vlm.payloads) == 1
    assert len(_picture_points(client)) == 1


def test_picture_text_is_flat_chunked(pptx_with_picture_on_slide_two, classifier, ocr, vlm, monkeypatch):
    long_description = "word " * 1200
    vlm.response = httpx.Response(
        200, json={"choices": [{"message": {"content": long_description}, "finish_reason": "stop"}]},
        request=httpx.Request("POST", IMAGE_URL),
    )

    _result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    pictures = _picture_points(client)
    assert len(pictures) > 1
    assert all(point.payload[FIELD_PAGE] == 2 for point in pictures)


# ---------------------------------------------------------------------------
# Failures: the item is still indexed, OCR-only, and the failure is logged on the stable line
# ---------------------------------------------------------------------------

def test_request_error_gives_an_ocr_only_chunk_and_the_stable_warning(
    pptx_with_picture_on_slide_two, classifier, ocr, vlm, caplog,
):
    vlm.error = httpx.ConnectError("connection refused")

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    assert result.status == "completed"
    pictures = _picture_points(client)
    assert len(pictures) == 1
    assert pictures[0].payload[FIELD_GENERATED] is False
    assert pictures[0].payload[FIELD_DESCRIPTION_MODEL] is None
    assert pictures[0].payload["text"] == OCR_TEXT
    lines = [record.getMessage() for record in caplog.records if record.getMessage().startswith("picture description failed: ")]
    assert len(lines) == 1 and "request failed" in lines[0]


@pytest.mark.parametrize("response, reason", [
    (httpx.Response(500, text="model not loaded", request=httpx.Request("POST", IMAGE_URL)), "HTTP 500"),
    (httpx.Response(200, json={"choices": [{"message": {"content": "   "}}]}, request=httpx.Request("POST", IMAGE_URL)),
     "empty description"),
    (httpx.Response(200, text="<html>", request=httpx.Request("POST", IMAGE_URL)), "unparsable response"),
])
def test_bad_answers_are_failures_with_the_same_line(
    response, reason, pptx_with_picture_on_slide_two, classifier, ocr, vlm, caplog,
):
    vlm.response = response

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    assert result.status == "completed"
    assert _picture_points(client)[0].payload[FIELD_GENERATED] is False
    lines = [record.getMessage() for record in caplog.records if record.getMessage().startswith("picture description failed: ")]
    assert len(lines) == 1 and reason in lines[0]


def test_missing_server_url_is_a_counted_failure_not_a_refusal(pptx_with_picture_on_slide_two, classifier, ocr, vlm, caplog):
    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx", image_url=None)

    assert result.status == "completed"
    assert vlm.payloads == []
    assert _picture_points(client)[0].payload[FIELD_GENERATED] is False
    assert any("picture description failed: no image_description.server_url configured" in r.getMessage()
               for r in caplog.records)


def test_ocr_failure_leaves_the_description_standing(pptx_with_picture_on_slide_two, classifier, vlm, monkeypatch):
    def broken_ocr(pil):
        raise RuntimeError("ocr engine missing")

    monkeypatch.setattr(ingest, "_ocr_picture", broken_ocr)

    _result, client = _ingest_spool(pptx_with_picture_on_slide_two, "/srv/nas/deck.pptx", "pptx")

    pictures = _picture_points(client)
    assert pictures[0].payload[FIELD_GENERATED] is True
    assert pictures[0].payload["text"] == DESCRIPTION


# ---------------------------------------------------------------------------
# Standalone image files: one picture, page 0, and their admission types
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("file_type", ["png", "jpg", "jpeg"])
def test_image_types_are_not_text_like(file_type):
    assert ingest._is_text_like_type(file_type) is False


def test_standalone_image_is_one_picture_on_page_zero(picture, classifier, ocr, vlm):
    result, client = _ingest_spool(picture, "/srv/nas/photo.png", "png")

    assert result.status == "completed"
    points = _points(client)
    assert len(points) == 1
    payload = points[0].payload
    assert payload[FIELD_CHUNK_KIND] == CHUNK_KIND_PICTURE
    assert payload[FIELD_PAGE] == 0
    assert payload["file_type"] == "png"
    assert payload[FIELD_GENERATED] is True


def test_standalone_image_below_the_minimum_size_is_empty(tmp_path, classifier, ocr, vlm):
    tiny = _write_png(tmp_path / "dot.png", (20, 20))

    result, client = _ingest_spool(tiny, "/srv/nas/dot.png", "png")

    assert result.status == "completed" and result.chunk_count == 0
    client.upsert.assert_not_called()
    assert vlm.payloads == []


def test_a_standalone_image_of_a_skipped_class_yields_no_picture_and_completes_with_zero_chunks(
    tmp_path, classifier, ocr, vlm,
):
    """An app icon: its class is in PICTURE_SKIP_CLASSES, so it is not described. The item has no text and no picture,
    so it completes with zero chunks (the same outcome as an empty document), not as a failure."""
    classifier["label"] = "icon"
    icon = _write_png(tmp_path / "app-icon.png", (300, 300))

    result, client = _ingest_spool(icon, "/srv/nas/app-icon.png", "png")

    assert result.status == "completed" and result.chunk_count == 0
    client.upsert.assert_not_called()
    assert vlm.payloads == []


def test_a_standalone_image_below_the_minimum_size_is_not_classified(tmp_path, classifier, ocr, vlm, monkeypatch):
    def must_not_run(pil):
        raise AssertionError("the size filter comes first: a tiny image is not classified")

    monkeypatch.setattr(ingest, "_classify_image", must_not_run)
    tiny = _write_png(tmp_path / "dot.png", (20, 20))

    result, client = _ingest_spool(tiny, "/srv/nas/dot.png", "png")

    assert result.status == "completed" and result.chunk_count == 0


def test_a_standalone_image_is_labelled_by_the_top_class_of_the_classifier_engine(monkeypatch):
    """_classify_image runs the classifier's engine on the whole image and returns the class with the highest score."""
    seen = {}

    class Engine:
        def predict_batch(self, batch):
            seen["count"] = len(batch)
            seen["mode"] = batch[0].image.mode
            return [SimpleNamespace(label_ids=[3, 1], scores=[0.2, 0.7])]

        def get_label_mapping(self):
            return {1: "logo", 3: "photograph"}

    monkeypatch.setattr(ingest, "_get_picture_classifier", lambda: SimpleNamespace(engine=Engine()))

    from PIL import Image

    label = ingest._classify_image(Image.new("L", (120, 120)))

    assert label == "logo"
    assert seen == {"count": 1, "mode": "RGB"}


def test_a_standalone_image_with_no_prediction_is_kept_as_unclassified(monkeypatch):
    class Engine:
        def predict_batch(self, batch):
            return [SimpleNamespace(label_ids=[], scores=[])]

        def get_label_mapping(self):
            return {}

    monkeypatch.setattr(ingest, "_get_picture_classifier", lambda: SimpleNamespace(engine=Engine()))

    from PIL import Image

    assert ingest._classify_image(Image.new("RGB", (120, 120))) is None


# ---------------------------------------------------------------------------
# BA5: the registry loader requires image_description.server_url; the endpoint loader does not
# ---------------------------------------------------------------------------

def test_image_description_is_required_by_the_registry_loader_only():
    # The registry loader (ragnart.config.load_config) requires the key. The endpoint has its own loader, which does
    # not use it, so an endpoint.yaml without image_description still loads (tests/test_endpoint_filesystem.py).
    assert "image_description.server_url" in config_module._REQUIRED_KEYS
    assert endpoint.load_config is not config_module.load_config


# ---------------------------------------------------------------------------
# Circuit breaker: a connection-level failure stops the item's remaining description requests
# ---------------------------------------------------------------------------

@pytest.fixture
def docx_with_three_pictures(tmp_path, picture) -> Path:
    from docx import Document
    from docx.shared import Inches

    doc = Document()
    doc.add_paragraph("Three pictures in one report.")
    for _ in range(3):
        doc.add_picture(str(picture), width=Inches(2))
    path = tmp_path / "three.docx"
    doc.save(path)
    return path


def _ok_answer() -> httpx.Response:
    return httpx.Response(
        200, json={"choices": [{"message": {"content": DESCRIPTION}, "finish_reason": "stop"}]},
        request=httpx.Request("POST", IMAGE_URL),
    )


def _scripted_vlm(monkeypatch, outcomes: list) -> list[dict]:
    """
    Replace the HTTP call with one answer per request, in order: an exception is raised, a response is returned. Once
    the list is used up, its last entry answers again, so a test that expects fewer calls fails on the count.
    Returns the list of payloads received.
    """
    payloads: list[dict] = []

    def fake(url, payload):
        payloads.append(payload)
        outcome = outcomes[min(len(payloads), len(outcomes)) - 1]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(ingest, "_vlm_post", fake)
    return payloads


def _failure_lines(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.getMessage().startswith("picture description failed: ")]


@pytest.mark.parametrize("error", [
    httpx.ConnectError("connection refused"),
    httpx.ReadTimeout("the model did not answer in time"),
    httpx.ConnectTimeout("no connection in time"),
])
def test_connection_failure_on_the_first_picture_skips_the_rest_of_the_item(
    error, docx_with_three_pictures, classifier, ocr, monkeypatch, caplog,
):
    payloads = _scripted_vlm(monkeypatch, [error])

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        result, client = _ingest_spool(docx_with_three_pictures, "/srv/nas/three.docx", "docx")

    assert result.status == "completed"
    assert len(payloads) == 1, "only the first picture makes a request"
    assert len(ocr) == 3, "every picture is still OCR'd"
    pictures = _picture_points(client)
    assert len(pictures) == 3
    assert all(point.payload[FIELD_GENERATED] is False for point in pictures)
    assert all(point.payload["text"] == OCR_TEXT for point in pictures)
    lines = _failure_lines(caplog)
    assert len(lines) == 1
    assert "skipping description for the remaining 2 picture(s) of this item" in lines[0]


def test_connection_failure_on_the_last_picture_logs_no_skip_clause(
    docx_with_three_pictures, classifier, ocr, monkeypatch, caplog,
):
    payloads = _scripted_vlm(monkeypatch, [_ok_answer(), _ok_answer(), httpx.ConnectError("connection refused")])

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        _result, client = _ingest_spool(docx_with_three_pictures, "/srv/nas/three.docx", "docx")

    assert len(payloads) == 3
    assert [point.payload[FIELD_GENERATED] for point in _picture_points(client)] == [True, True, False]
    lines = _failure_lines(caplog)
    assert len(lines) == 1 and "request failed" in lines[0]
    assert "skipping" not in lines[0]


def test_an_http_error_does_not_trip_the_breaker(docx_with_three_pictures, classifier, ocr, monkeypatch, caplog):
    error_answer = httpx.Response(500, text="model not loaded", request=httpx.Request("POST", IMAGE_URL))
    payloads = _scripted_vlm(monkeypatch, [error_answer, _ok_answer()])

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        _result, client = _ingest_spool(docx_with_three_pictures, "/srv/nas/three.docx", "docx")

    assert len(payloads) == 3, "the pictures after a 500 are still described"
    assert [point.payload[FIELD_GENERATED] for point in _picture_points(client)] == [False, True, True]
    lines = _failure_lines(caplog)
    assert len(lines) == 1 and "HTTP 500" in lines[0]
    assert "skipping" not in lines[0]


def test_an_unparsable_answer_does_not_trip_the_breaker(docx_with_three_pictures, classifier, ocr, monkeypatch, caplog):
    bad_answer = httpx.Response(200, text="<html>", request=httpx.Request("POST", IMAGE_URL))
    payloads = _scripted_vlm(monkeypatch, [bad_answer, _ok_answer()])

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        _ingest_spool(docx_with_three_pictures, "/srv/nas/three.docx", "docx")

    assert len(payloads) == 3
    assert len(_failure_lines(caplog)) == 1


def test_the_breaker_is_per_item(docx_with_three_pictures, classifier, ocr, monkeypatch, caplog):
    """A tripped item does not stop the next item: its first picture is requested again."""
    payloads = _scripted_vlm(monkeypatch, [httpx.ConnectError("connection refused")])

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        _ingest_spool(docx_with_three_pictures, "/srv/nas/one.docx", "docx")
        _ingest_spool(docx_with_three_pictures, "/srv/nas/two.docx", "docx")

    assert len(payloads) == 2
    assert len(_failure_lines(caplog)) == 2


def test_a_standalone_image_with_a_connection_failure_logs_the_plain_line(picture, classifier, ocr, monkeypatch, caplog):
    payloads = _scripted_vlm(monkeypatch, [httpx.ConnectError("connection refused")])

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        result, client = _ingest_spool(picture, "/srv/nas/photo.png", "png")

    assert result.status == "completed"
    assert len(payloads) == 1
    lines = _failure_lines(caplog)
    assert len(lines) == 1 and "skipping" not in lines[0]
    assert _picture_points(client)[0].payload[FIELD_GENERATED] is False
