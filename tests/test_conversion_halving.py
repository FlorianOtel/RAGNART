"""
Tests for page_count, convert_item (sequential halving) and UnprocessableError in ragnart/conversion.py (pipeline p3,
D88 step 6). A fake supervisor scripts the outcome of each job, so no child process and no docling model runs; join_windows
is replaced by a recorder unless a test says otherwise.
"""

from __future__ import annotations

import dataclasses

import pytest

from ragnart import conversion, ingest
from ragnart.conversion import (
    ConversionAttempt,
    ConversionError,
    ConversionJob,
    ConversionResult,
    ResourceFailure,
    UnprocessableError,
    convert_item,
    page_count,
)
from ragnart.ingest import ParsedDocument

FLOOR = 2


class FakeSupervisor:
    """Records each run_job call and answers it from script(job); script returns a result or raises."""

    def __init__(self, script) -> None:
        self.script = script
        self.jobs: list = []

    def run_job(self, slot_index, job, timeout_s=None):
        self.jobs.append(job)
        return self.script(job)

    @property
    def ranges(self) -> list:
        return [job.page_range for job in self.jobs]


def _result(picture_count: int = 0, breaker_tripped: bool = False, doc: str = "doc") -> ConversionResult:
    return ConversionResult(
        text=None,
        doc_json=doc,
        pictures=tuple(f"pic{i}" for i in range(picture_count)),
        picture_count=picture_count,
        breaker_tripped=breaker_tripped,
        peak_rss_bytes=512 * 1024 * 1024,
    )


def _whole_result() -> ConversionResult:
    return ConversionResult(
        text="whole text",
        doc_json=None,
        pictures=("p1",),
        picture_count=0,
        breaker_tripped=False,
        peak_rss_bytes=512 * 1024 * 1024,
    )


def _budget() -> ResourceFailure:
    return ResourceFailure("budget", peak_mb=3000.0)


@pytest.fixture
def joined(monkeypatch):
    """Replace join_windows with a recorder that returns a readable string."""
    calls: list[list[str]] = []

    def fake_join(doc_jsons):
        calls.append(list(doc_jsons))
        return "JOINED(" + "|".join(doc_jsons) + ")"

    monkeypatch.setattr(conversion, "join_windows", fake_join)
    return calls


def _pages(monkeypatch, count):
    monkeypatch.setattr(conversion, "page_count", lambda path, file_type: count)


def _convert(supervisor, file_type="pdf", split_min_pages=FLOOR):
    return convert_item(
        supervisor,
        0,
        file_path="/nonexistent/item." + file_type,
        file_type=file_type,
        key="item-key",
        size_bytes=1000,
        image_description_url=None,
        where="test",
        split_min_pages=split_min_pages,
    )


def test_whole_ok_is_one_call_and_no_split(monkeypatch, joined):
    _pages(monkeypatch, 8)
    supervisor = FakeSupervisor(lambda job: _whole_result())

    parsed = _convert(supervisor)

    assert isinstance(parsed, ParsedDocument)
    assert parsed.text == "whole text"
    assert parsed.pictures == ["p1"]
    assert supervisor.ranges == [None]
    assert joined == []


def test_whole_fails_then_halves_join_in_order_with_carried_state(monkeypatch, joined):
    _pages(monkeypatch, 8)

    def script(job):
        if job.page_range is None:
            raise _budget()
        if job.page_range == (1, 4):
            return _result(picture_count=2, breaker_tripped=True, doc="A")
        return _result(picture_count=1, doc="B")

    supervisor = FakeSupervisor(script)

    parsed = _convert(supervisor)

    assert supervisor.ranges == [None, (1, 4), (5, 8)]
    first, second = supervisor.jobs[1], supervisor.jobs[2]
    assert first.breaker_tripped is False
    assert first.picture_offset == 0
    assert second.breaker_tripped is True
    assert second.picture_offset == 2
    assert joined == [["A", "B"]]
    assert parsed.text == "JOINED(A|B)"
    assert parsed.pictures == ["pic0", "pic1", "pic0"]


def test_fails_until_the_floor_is_unprocessable_with_attempt_log(monkeypatch, joined):
    _pages(monkeypatch, 8)
    supervisor = FakeSupervisor(lambda job: (_ for _ in ()).throw(_budget()))

    with pytest.raises(UnprocessableError) as excinfo:
        _convert(supervisor)

    error = excinfo.value
    assert str(error).startswith("unprocessable:")
    assert "floor 2" in error.reason
    assert [attempt.page_range for attempt in error.attempts] == [None, (1, 4), (1, 2)]
    assert [attempt.outcome for attempt in error.attempts] == ["budget", "budget", "budget"]
    assert error.attempts[0].peak_mb == 3000.0
    assert error.key == "item-key"
    assert error.file_type == "pdf"
    assert error.page_count == 8
    assert supervisor.ranges == [None, (1, 4), (1, 2)]
    assert joined == []
    line = error.log_line()
    assert "key=item-key" in line
    assert "type=pdf" in line
    assert "pages=8" in line
    assert "range=whole budget peak=3000MB" in line
    assert "range=1-4 budget peak=3000MB" in line


def test_docx_resource_failure_is_unprocessable_after_one_attempt(monkeypatch, joined):
    supervisor = FakeSupervisor(lambda job: (_ for _ in ()).throw(_budget()))

    with pytest.raises(UnprocessableError) as excinfo:
        _convert(supervisor, file_type="docx")

    error = excinfo.value
    assert "no splitter for docx" in error.reason
    assert len(error.attempts) == 1
    assert error.attempts[0].page_range is None
    assert supervisor.ranges == [None]


def test_ordinary_conversion_error_on_whole_is_reraised_unchanged(monkeypatch, joined):
    _pages(monkeypatch, 8)
    original = ConversionError("ValueError", "bad page")

    def script(job):
        raise original

    supervisor = FakeSupervisor(script)

    with pytest.raises(ConversionError) as excinfo:
        _convert(supervisor)

    assert excinfo.value is original
    assert not isinstance(excinfo.value, UnprocessableError)
    assert supervisor.ranges == [None]


def test_window_never_grows_back_after_a_halving(monkeypatch, joined):
    _pages(monkeypatch, 12)
    failing = {None, (1, 6)}

    def script(job):
        if job.page_range in failing:
            raise _budget()
        return _result(picture_count=1, doc=f"d{job.page_range[0]}")

    supervisor = FakeSupervisor(script)

    parsed = _convert(supervisor)

    assert supervisor.ranges == [None, (1, 6), (1, 3), (4, 6), (7, 9), (10, 12)]
    assert joined == [["d1", "d4", "d7", "d10"]]
    assert parsed.text == "JOINED(d1|d4|d7|d10)"
    assert [job.picture_offset for job in supervisor.jobs[2:]] == [0, 1, 2, 3]


def test_unknown_page_count_for_pdf_is_unprocessable(monkeypatch, joined):
    _pages(monkeypatch, None)
    supervisor = FakeSupervisor(lambda job: (_ for _ in ()).throw(_budget()))

    with pytest.raises(UnprocessableError) as excinfo:
        _convert(supervisor)

    assert "no splitter for pdf" in excinfo.value.reason
    assert excinfo.value.page_count is None
    assert supervisor.ranges == [None]


def test_too_few_pages_is_unprocessable_without_a_window(monkeypatch, joined):
    _pages(monkeypatch, FLOOR)
    supervisor = FakeSupervisor(lambda job: (_ for _ in ()).throw(_budget()))

    with pytest.raises(UnprocessableError) as excinfo:
        _convert(supervisor)

    assert "too few pages to split" in excinfo.value.reason
    assert supervisor.ranges == [None]


def test_page_count_pdf_and_pptx_from_real_files(tmp_path):
    import pptx
    import pypdfium2

    pdf_path = tmp_path / "two.pdf"
    pdf = pypdfium2.PdfDocument.new()
    pdf.new_page(612, 792)
    pdf.new_page(612, 792)
    pdf.save(str(pdf_path))
    pdf.close()

    pptx_path = tmp_path / "two.pptx"
    deck = pptx.Presentation()
    deck.slides.add_slide(deck.slide_layouts[0])
    deck.slides.add_slide(deck.slide_layouts[0])
    deck.save(str(pptx_path))

    assert page_count(str(pdf_path), "pdf") == 2
    assert page_count(str(pptx_path), "pptx") == 2


def test_page_count_none_for_docx_and_for_unreadable_file(tmp_path):
    docx_path = tmp_path / "anything.docx"
    docx_path.write_bytes(b"not really a docx")

    assert page_count(str(docx_path), "docx") is None
    assert page_count(str(tmp_path / "missing.pdf"), "pdf") is None
    assert page_count(str(tmp_path / "missing.pptx"), "pptx") is None


def test_unprocessable_attempt_record_is_a_plain_dataclass():
    attempt = ConversionAttempt(page_range=None, outcome="memory", peak_mb=None)
    assert attempt.page_range is None
    error = UnprocessableError(
        reason="x", key="k", file_type="pdf", size_bytes=1, page_count=None, attempts=[attempt],
    )
    assert "range=whole memory peak=unknown" in error.log_line()
    assert "pages=unknown" in error.log_line()


# ---------------------------------------------------------------------------
# A .url item (D89): the origin fields cross the child boundary, and a fetch failure keeps its class name
# ---------------------------------------------------------------------------

def test_whole_document_origin_is_carried_to_the_parent(monkeypatch, joined):
    result = dataclasses.replace(
        _whole_result(), origin_uri="https://files.example.test/plan", origin_title="Plan",
        origin_at="2026-12-11T10:00:00+00:00",
    )
    parsed = _convert(FakeSupervisor(lambda job: result), file_type="url")

    assert parsed.text == "whole text"
    assert (parsed.origin_uri, parsed.origin_title, parsed.origin_at) == (
        "https://files.example.test/plan", "Plan", "2026-12-11T10:00:00+00:00",
    )


def test_child_job_sets_the_origin_of_a_url_parse(monkeypatch, tmp_path):
    def fake_parse(file_path, file_type, image_description_url=None, where="item"):
        return ParsedDocument(
            "md text", [], origin_uri="fake://plan", origin_title="Plan", origin_at="2026-12-11T10:00:00+00:00",
        )

    monkeypatch.setattr(ingest, "_parse_document", fake_parse)
    job = ConversionJob(
        file_path=str(tmp_path / "x.url"), file_type="url", image_description_url=None, where="item",
    )
    result = conversion.run_conversion_job(job)

    assert result.text == "md text"
    assert (result.origin_uri, result.origin_title, result.origin_at) == (
        "fake://plan", "Plan", "2026-12-11T10:00:00+00:00",
    )


def test_fetch_transient_error_from_the_child_is_reraised_with_its_class_name_and_not_split(monkeypatch, joined):
    _pages(monkeypatch, 8)
    original = ConversionError("FetchTransientError", "sign-in expired")

    def script(job):
        raise original

    supervisor = FakeSupervisor(script)

    with pytest.raises(ConversionError) as excinfo:
        _convert(supervisor, file_type="url")

    assert excinfo.value is original
    assert excinfo.value.type_name == "FetchTransientError"
    assert supervisor.ranges == [None]
