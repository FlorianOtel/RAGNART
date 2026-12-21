"""
Pictures whose vision server was unavailable (LF-31): ragnart/ingest.py and ragnart/intake_worker.py.

A picture whose description fails at connection level (the vision server unreachable or timed out) is marked
`unavailable`. While the intake request may still be requeued, ingest_content raises DescriptionUnavailableError before
anything is written or deleted, and the intake worker treats it as transient. On the last attempt the item is indexed
as D86 says, with one warning line that counts the pictures left undescribed and those without OCR text.

The fixtures (fake classifier, OCR, vision call and embedder; real docling conversion of a small pptx) are the ones of
tests/test_ingest_pictures.py, imported from it.
"""

from __future__ import annotations

import asyncio
import logging
from unittest.mock import MagicMock

import httpx
import pytest

from conftest import TEST_ALIAS

from ragnart import ingest, intake_worker
from ragnart.ingest import DescriptionUnavailableError, PictureRecord, ingest_content

# The fixtures of the p2 picture tests, used here by name.
from test_ingest_pictures import (  # noqa: F401 - pytest fixtures are used by name
    IMAGE_URL,
    OCR_TEXT,
    RAG_CFG,
    _picture_points,
    classifier,
    embedder,
    events,
    fresh_thread_converters,
    ocr,
    picture,
    pptx_with_picture_on_slide_two,
    vlm,
)


def _ingest(path, *, retry: bool):
    """Run ingest_content() on a pptx spool, with or without retry_unavailable_descriptions. Returns (result, client)."""
    client = MagicMock()
    result = asyncio.run(ingest_content(
        source_id="nas", key="/srv/nas/deck.pptx", owner="owner-a", rag_cfg=RAG_CFG, qdrant_client=client,
        collection_name=TEST_ALIAS, spool_path=str(path), file_type="pptx",
        image_description_url=IMAGE_URL, retry_unavailable_descriptions=retry,
    ))
    return result, client


# ---------------------------------------------------------------------------
# The picture record says whether the server was unavailable
# ---------------------------------------------------------------------------

def test_a_timed_out_description_marks_the_picture_unavailable(monkeypatch, ocr):
    monkeypatch.setattr(ingest, "_vlm_post", MagicMock(side_effect=httpx.ReadTimeout("timed out")))
    from PIL import Image

    record = ingest._picture_record(
        Image.new("RGB", (200, 200)), 3, IMAGE_URL, "item picture 0", ingest._DescriptionBreaker(), 0,
    )

    assert record == PictureRecord(page=3, text=OCR_TEXT, generated=False, unavailable=True)


def test_a_picture_skipped_after_the_breaker_tripped_is_unavailable(ocr):
    from PIL import Image

    breaker = ingest._DescriptionBreaker()
    breaker.tripped = True

    record = ingest._picture_record(Image.new("RGB", (200, 200)), 0, IMAGE_URL, "item picture 1", breaker, 0)

    assert record.unavailable is True and record.generated is False


def test_a_bad_answer_is_not_unavailable(monkeypatch, ocr):
    response = httpx.Response(500, text="model not loaded", request=httpx.Request("POST", IMAGE_URL))
    monkeypatch.setattr(ingest, "_vlm_post", MagicMock(return_value=response))
    from PIL import Image

    record = ingest._picture_record(
        Image.new("RGB", (200, 200)), 0, IMAGE_URL, "item picture 0", ingest._DescriptionBreaker(), 0,
    )

    assert record.unavailable is False and record.generated is False


# ---------------------------------------------------------------------------
# ingest_content: raise before writing while a retry is allowed; index with a warning on the last attempt
# ---------------------------------------------------------------------------

def test_unavailable_server_raises_before_anything_is_written_when_a_retry_is_allowed(
    pptx_with_picture_on_slide_two, classifier, ocr, vlm,
):
    vlm.error = httpx.ReadTimeout("timed out")

    with pytest.raises(DescriptionUnavailableError, match="1 of 1 picture"):
        _ingest(pptx_with_picture_on_slide_two, retry=True)


def test_the_requeued_item_keeps_its_old_points(pptx_with_picture_on_slide_two, classifier, ocr, vlm):
    vlm.error = httpx.ConnectError("connection refused")
    client = MagicMock()

    with pytest.raises(DescriptionUnavailableError):
        asyncio.run(ingest_content(
            source_id="nas", key="/srv/nas/deck.pptx", owner="owner-a", rag_cfg=RAG_CFG, qdrant_client=client,
            collection_name=TEST_ALIAS, spool_path=str(pptx_with_picture_on_slide_two), file_type="pptx",
            image_description_url=IMAGE_URL, retry_unavailable_descriptions=True,
        ))

    client.upsert.assert_not_called()
    client.delete.assert_not_called()


def test_last_attempt_indexes_an_ocr_only_chunk_and_warns(pptx_with_picture_on_slide_two, classifier, ocr, vlm, caplog):
    vlm.error = httpx.ReadTimeout("timed out")

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        result, client = _ingest(pptx_with_picture_on_slide_two, retry=False)

    assert result.status == "completed"
    pictures = _picture_points(client)
    assert len(pictures) == 1 and pictures[0].payload["text"] == OCR_TEXT
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("picture descriptions unavailable")]
    assert len(lines) == 1
    assert "1 of 1 picture(s) not described" in lines[0] and "0 of them have no OCR text" in lines[0]


def test_last_attempt_counts_a_picture_without_ocr_text_that_gets_no_chunk(
    pptx_with_picture_on_slide_two, classifier, vlm, monkeypatch, caplog,
):
    # The case seen on the aws registry: the description timed out and the picture had no OCR text, so it was
    # dropped with no count of it. It is still not indexed (it has no text to embed), but the warning now counts it.
    monkeypatch.setattr(ingest, "_ocr_picture", lambda pil: "")
    vlm.error = httpx.ReadTimeout("timed out")

    with caplog.at_level(logging.WARNING, logger="ragnart.ingest"):
        result, client = _ingest(pptx_with_picture_on_slide_two, retry=False)

    assert result.status == "completed"
    assert _picture_points(client) == []
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("picture descriptions unavailable")]
    assert len(lines) == 1 and "1 of them have no OCR text" in lines[0]


def test_a_bad_answer_is_indexed_ocr_only_even_when_a_retry_is_allowed(
    pptx_with_picture_on_slide_two, classifier, ocr, vlm,
):
    # The server answered, so a retry would get the same answer (seed 0, temperature 0): D86's OCR-only chunk stands.
    vlm.response = httpx.Response(500, text="model not loaded", request=httpx.Request("POST", IMAGE_URL))

    result, client = _ingest(pptx_with_picture_on_slide_two, retry=True)

    assert result.status == "completed"
    assert len(_picture_points(client)) == 1


def test_described_pictures_are_indexed_when_a_retry_is_allowed(pptx_with_picture_on_slide_two, classifier, ocr, vlm):
    result, client = _ingest(pptx_with_picture_on_slide_two, retry=True)

    assert result.status == "completed"
    assert _picture_points(client)[0].payload["generated"] is True


# ---------------------------------------------------------------------------
# The intake worker: transient, and the retry flag follows the requeue count
# ---------------------------------------------------------------------------

def test_description_unavailable_is_transient():
    assert intake_worker._is_transient(DescriptionUnavailableError("1 of 1 picture(s) not described"))


@pytest.mark.parametrize("interrupted_count, expected", [(0, True), (None, True), (1, False), (2, False)])
def test_the_worker_allows_a_retry_only_while_the_request_may_be_requeued(monkeypatch, interrupted_count, expected):
    seen: dict = {}

    async def fake_ingest_content(**kwargs):
        seen.update(kwargs)
        return ingest.IngestResult("completed", None, 1, None, "p3")

    monkeypatch.setattr(intake_worker, "ingest_content", fake_ingest_content)
    row = {
        "key": "/srv/nas/deck.pptx", "owner": None, "tag": None, "project_id": None, "metadata": None,
        "modified_at": None, "spool_path": None, "file_type": None, "text": "some text",
        "interrupted_count": interrupted_count,
    }
    source = {"id": "nas", "owner": "owner-a", "connector": "claude_code"}

    asyncio.run(intake_worker._apply_upsert(row, source, RAG_CFG, MagicMock(), TEST_ALIAS))

    assert seen["retry_unavailable_descriptions"] is expected
