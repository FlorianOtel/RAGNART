"""
Tests for ragnart/conversion.py and the window conversion in ragnart/ingest.py (pipeline p3, D88 step 3).

No docling model is loaded. The whole-document job replaces ingest._parse_document; the window job replaces
ingest._get_converter with a fake whose convert() returns a small DoclingDocument built here, with the absolute page
numbers a real page window has. The vision model, OCR and the classifier are never reached.
"""

from __future__ import annotations

import pickle
from types import SimpleNamespace

import pytest
from PIL import Image
from docling_core.types.doc import (
    BoundingBox,
    DocItemLabel,
    DoclingDocument,
    ImageRef,
    ProvenanceItem,
    Size,
)

from ragnart import conversion, ingest
from ragnart.conversion import ConversionJob, join_windows, peak_rss_bytes, run_conversion_job
from ragnart.ingest import ParsedDocument, PictureRecord


def _window_doc(pages: list[int], with_picture: bool = False) -> DoclingDocument:
    """A document with the given absolute page numbers, one text item per page and, optionally, one picture."""
    doc = DoclingDocument(name="window")
    box = BoundingBox(l=0, t=0, r=10, b=10)
    for page_no in pages:
        doc.add_page(page_no=page_no, size=Size(width=100, height=100))
        doc.pages[page_no].image = ImageRef.from_pil(Image.new("RGB", (10, 10)), dpi=72)
        doc.add_text(
            label=DocItemLabel.TEXT,
            text=f"text on page {page_no}",
            prov=ProvenanceItem(page_no=page_no, bbox=box, charspan=(0, 1)),
        )
    if with_picture:
        doc.add_picture(
            prov=ProvenanceItem(page_no=pages[0], bbox=box, charspan=(0, 0)),
            image=ImageRef.from_pil(Image.new("RGB", (10, 10)), dpi=72),
        )
    return doc


class _FakeConverter:
    """Stands in for docling's DocumentConverter: returns the document registered for each page range."""

    def __init__(self, documents: dict[tuple[int, int], DoclingDocument]) -> None:
        self.documents = documents
        self.calls: list[tuple[str, tuple[int, int]]] = []

    def convert(self, source: str, page_range: tuple[int, int]):
        self.calls.append((source, page_range))
        return SimpleNamespace(document=self.documents[page_range])


def _install_converter(monkeypatch, documents: dict[tuple[int, int], DoclingDocument]) -> _FakeConverter:
    fake = _FakeConverter(documents)
    monkeypatch.setattr(ingest, "_get_converter", lambda: fake)
    return fake


def test_whole_job_returns_text_and_no_doc_json(monkeypatch):
    picture = PictureRecord(page=2, text="a chart", generated=True)
    calls = []

    def fake_parse(file_path, file_type, image_description_url, where):
        calls.append((file_path, file_type, image_description_url, where))
        return ParsedDocument("# Title\n\nbody", [picture])

    monkeypatch.setattr(ingest, "_parse_document", fake_parse)
    job = ConversionJob(
        file_path="/tmp/x.pdf", file_type="pdf", image_description_url="http://vlm", where="item 7",
    )
    result = run_conversion_job(job)

    assert calls == [("/tmp/x.pdf", "pdf", "http://vlm", "item 7")]
    assert result.text == "# Title\n\nbody"
    assert result.doc_json is None
    assert result.pictures == (picture,)
    assert result.picture_count == 0
    assert result.breaker_tripped is False
    assert result.peak_rss_bytes > 0


def test_window_job_returns_image_free_document_and_its_pictures(monkeypatch):
    doc = _window_doc([1, 2], with_picture=True)
    fake = _install_converter(monkeypatch, {(1, 2): doc})
    # The picture filter and the vision model are not reached: the picture is described by a fake.
    monkeypatch.setattr(
        ingest, "_document_pictures",
        lambda doc, url, where, **kw: [PictureRecord(page=1, text=f"{where}|{len(doc.pictures)}", generated=False)],
    )
    job = ConversionJob(
        file_path="/tmp/big.pdf", file_type="pdf", image_description_url=None, where="big item",
        page_range=(1, 2),
    )
    result = run_conversion_job(job)

    assert fake.calls == [("/tmp/big.pdf", (1, 2))]
    assert result.text is None
    assert result.pictures == (PictureRecord(page=1, text="big item|1", generated=False),)
    assert result.picture_count == 1
    assert result.breaker_tripped is False
    restored = DoclingDocument.model_validate_json(result.doc_json)
    assert sorted(restored.pages.keys()) == [1, 2]
    assert all(page.image is None for page in restored.pages.values())
    assert all(pic.image is None for pic in restored.pictures)
    assert all(pic.image is None for pic in doc.pictures)  # the live document in the child is image-free too
    assert all(page.image is None for page in doc.pages.values())


def test_window_job_passes_breaker_state_in_and_out(monkeypatch):
    seen = {}

    def fake_document_pictures(doc, url, where, *, breaker=None, picture_offset=0):
        seen["breaker"] = breaker
        seen["picture_offset"] = picture_offset
        seen["tripped_on_entry"] = breaker.tripped
        breaker.tripped = True  # a connection failure inside this window
        return []

    _install_converter(monkeypatch, {(3, 4): _window_doc([3, 4])})
    monkeypatch.setattr(ingest, "_document_pictures", fake_document_pictures)

    job = ConversionJob(
        file_path="/tmp/big.pptx", file_type="pptx", image_description_url="http://vlm", where="deck",
        page_range=(3, 4), breaker_tripped=False, picture_offset=5,
    )
    result = run_conversion_job(job)
    assert seen["tripped_on_entry"] is False
    assert seen["picture_offset"] == 5
    assert result.breaker_tripped is True
    assert result.picture_count == 0

    seen.clear()
    tripped_job = ConversionJob(
        file_path="/tmp/big.pptx", file_type="pptx", image_description_url="http://vlm", where="deck",
        page_range=(3, 4), breaker_tripped=True, picture_offset=0,
    )
    tripped_result = run_conversion_job(tripped_job)
    assert seen["tripped_on_entry"] is True
    assert tripped_result.breaker_tripped is True


def test_picture_offset_numbers_the_window_pictures(monkeypatch):
    _install_converter(monkeypatch, {(1, 2): _window_doc([1, 2], with_picture=True)})
    labels = []

    def fake_picture_record(pil, page, image_url, where, breaker, remaining):
        labels.append(where)
        return PictureRecord(page=page, text="t", generated=False)

    monkeypatch.setattr(ingest, "_picture_pil", lambda doc, pic: Image.new("RGB", (400, 400)))
    monkeypatch.setattr(ingest, "_qualifies_picture", lambda pil, label: True)
    monkeypatch.setattr(ingest, "_picture_record", fake_picture_record)
    job = ConversionJob(
        file_path="/tmp/big.pdf", file_type="pdf", image_description_url=None, where="item",
        page_range=(1, 2), picture_offset=4,
    )
    result = run_conversion_job(job)

    assert labels == ["item picture 4"]
    assert result.picture_count == 1


def test_window_job_rejects_types_other_than_pdf_and_pptx(monkeypatch):
    _install_converter(monkeypatch, {(1, 1): _window_doc([1])})
    job = ConversionJob(
        file_path="/tmp/x.docx", file_type="docx", image_description_url=None, where="item", page_range=(1, 1),
    )
    with pytest.raises(ValueError):
        run_conversion_job(job)


def test_join_windows_keeps_both_windows_in_order_with_absolute_pages():
    first = _window_doc([1, 2]).model_dump_json()
    second = _window_doc([3, 4]).model_dump_json()
    markdown = join_windows([first, second])

    assert markdown == "text on page 1\n\ntext on page 2\n\ntext on page 3\n\ntext on page 4"
    joined = DoclingDocument.model_validate_json(first)
    assert sorted(joined.pages.keys()) == [1, 2]


def test_join_windows_of_one_window_is_its_own_markdown():
    doc = _window_doc([5])
    assert join_windows([doc.model_dump_json()]) == "text on page 5"


def test_join_windows_drops_the_classification_field_like_the_p1_export(monkeypatch):
    seen = {}
    real_export = DoclingDocument.export_to_markdown

    def spy_export(self, *args, **kwargs):
        seen.update(kwargs)
        return real_export(self, *args, **kwargs)

    monkeypatch.setattr(DoclingDocument, "export_to_markdown", spy_export)
    join_windows([_window_doc([1]).model_dump_json()])
    assert seen["blocked_meta_names"] == {"classification"}


def test_peak_rss_is_positive():
    assert peak_rss_bytes() > 0


def test_peak_rss_is_in_bytes_on_macos_and_in_kib_elsewhere(monkeypatch):
    import resource

    class _Usage:
        ru_maxrss = 2048

    monkeypatch.setattr(resource, "getrusage", lambda who: _Usage())
    monkeypatch.setattr(conversion.sys, "platform", "darwin")
    assert peak_rss_bytes() == 2048
    monkeypatch.setattr(conversion.sys, "platform", "linux")
    assert peak_rss_bytes() == 2048 * 1024


def test_picture_record_and_jobs_are_picklable_for_a_process_boundary():
    record = PictureRecord(page=3, text="x", generated=True)
    job = ConversionJob(file_path="/tmp/a.pdf", file_type="pdf", image_description_url=None, where="w", page_range=(1, 2))
    assert pickle.loads(pickle.dumps(record)) == record
    assert pickle.loads(pickle.dumps(job)) == job


def test_document_pictures_defaults_are_unchanged_for_a_document_without_pictures():
    doc = _window_doc([1, 2])
    assert ingest._document_pictures(doc, None, "item") == []


def test_document_pictures_accepts_the_new_keywords_and_uses_the_given_breaker():
    doc = _window_doc([1])
    breaker = ingest._DescriptionBreaker()
    breaker.tripped = True
    assert ingest._document_pictures(doc, None, "item", breaker=breaker, picture_offset=9) == []
    assert breaker.tripped is True


def test_docling_window_drops_page_and_picture_images_after_taking_the_pictures(monkeypatch):
    doc = _window_doc([1, 2], with_picture=True)
    _install_converter(monkeypatch, {(1, 2): doc})
    seen = {}

    def fake_document_pictures(doc_arg, url, where, *, breaker=None, picture_offset=0):
        seen["picture_image_present"] = doc_arg.pictures[0].image is not None
        return []

    monkeypatch.setattr(ingest, "_document_pictures", fake_document_pictures)
    breaker = ingest._DescriptionBreaker()
    out_doc, pictures = ingest._docling_window("/tmp/a.pdf", "pdf", (1, 2), None, "item", breaker, 0)

    assert seen["picture_image_present"] is True
    assert pictures == []
    assert out_doc is doc
    assert all(page.image is None for page in out_doc.pages.values())
    assert all(pic.image is None for pic in out_doc.pictures)


def test_docling_window_rejects_docx_without_converting(monkeypatch):
    fake = _install_converter(monkeypatch, {})
    with pytest.raises(ValueError):
        ingest._docling_window("/tmp/a.docx", "docx", (1, 1), None, "item", ingest._DescriptionBreaker(), 0)
    assert fake.calls == []
