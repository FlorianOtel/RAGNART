"""
Tests for a connector item with several parts (ragnart/ingest.py, _parse_connector_item): a .url item whose target a
connector fetches as parts. Each part is parsed and chunked by its own type, the parts it refuses are recorded in
skipped_parts, and the caps of the fetch give 'ignored'.

The connector is a fake: connector() replaces url_fetch.fetcher_for_uri with a function of (uri, dest_dir), so no host
is reached. The PDF of the large-document test is converted by a scripted supervisor, so no docling model runs.
The Qdrant client is a MagicMock and the embedder an AsyncMock, as in tests/test_ingest_url.py.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from conftest import TEST_ALIAS, TEST_RAG_MODEL

from ragnart import conversion, ingest, intake_worker, url_fetch
from ragnart.conversion import ConversionContext, ConversionResult, ResourceFailure
from ragnart.ingest import ingest_content
from ragnart.schema import FIELD_PART_INDEX, FIELD_PART_TITLE, FIELD_PART_URI, FIELD_SKIPPED_PARTS
from ragnart.url_fetch import Part

URL = "https://files.example.test/mixed"

RAG_CFG = {
    "embedding_model": "bge-m3", "ollama_url": TEST_RAG_MODEL["ollama_url"],
    "admission": {"max_text_file_size_bytes": 5_000_000, "fffd_ratio_threshold": 0.005, "max_chunks_per_item": 5000},
}

# Long enough for the parent-child strategy (ingest._SHORT_DOC_TOKENS), so its chunks differ from its parents.
LONG_MD = ("# Long\n\n" + "A sentence that adds tokens to the long document. " * 200).encode("utf-8")
SHORT_MD = b"# Short\n\nA short note.\n"
CSV = b"name,value\nalpha,1\nbeta,2\n"


def _rag(admission: dict | None = None, conversion_section: dict | None = None) -> dict:
    rag = {**RAG_CFG, "admission": {**RAG_CFG["admission"], **(admission or {})}}
    if conversion_section is not None:
        rag["conversion"] = conversion_section
    return rag


def _write(folder, name: str, data: bytes) -> str:
    path = Path(folder) / name
    path.write_bytes(data)
    return str(path)


def _shortcut(tmp_path: Path, url: str, name: str = "mixed.url") -> str:
    path = tmp_path / name
    path.write_bytes(f"[InternetShortcut]\r\nURL={url}\r\n".encode("utf-8"))
    return str(path)


@pytest.fixture(autouse=True)
def _no_live_services(monkeypatch):
    monkeypatch.setattr(ingest, "_is_sparse_ready", lambda _client, _name: False)
    monkeypatch.setattr(
        ingest, "embed_batch",
        AsyncMock(side_effect=lambda texts, **_kwargs: [[0.1, 0.2, 0.3, 0.4] for _ in texts]),
    )


@pytest.fixture
def connector(monkeypatch, tmp_path):
    """
    Install a fake connector: the returned function takes fetch(uri, dest_dir) and makes it the fetcher of every URI.

    These fakes are written to return the list of their parts, which tests the part handling; the installed fetcher
    wraps that list as the FetchedItem of the connector contract, keyed by the requested URI. The contract itself is
    tested in tests/test_url_fetch.py and tests/test_ingest_url.py.
    """
    def install(fetch):
        def fetcher(uri, dest_dir):
            parts = fetch(uri, dest_dir)
            return parts if isinstance(parts, url_fetch.FetchedItem) else url_fetch.FetchedItem(uri=uri, parts=parts)

        monkeypatch.setattr("ragnart.config.resolve_config_path", lambda explicit=None: tmp_path / "ragnart.yaml")
        monkeypatch.setattr("ragnart.config.load_config", lambda path=None: {})
        monkeypatch.setattr(url_fetch, "fetcher_for_uri", lambda uri, _cfg, base_dir=None: fetcher)
    return install


def _ingest(tmp_path: Path, url: str = URL, *, client=None, rag=None, conversion_context=None, name="mixed.url"):
    """Run ingest_content() on a .url spool file. Returns (result, client)."""
    client = client if client is not None else _qdrant_without_points()
    result = asyncio.run(ingest_content(
        source_id="registry-a", key="/mnt/share/mixed.url", owner="owner-a",
        rag_cfg=rag if rag is not None else _rag(), qdrant_client=client, collection_name=TEST_ALIAS,
        spool_path=_shortcut(tmp_path, url, name=name), file_type="url", conversion=conversion_context,
    ))
    return result, client


def _qdrant_without_points() -> MagicMock:
    """A Qdrant client mock that reports no stored points for any item, so every .url target reads as new (D92)."""
    client = MagicMock()
    client.scroll.return_value = ([], None)
    return client


def _payloads(client: MagicMock) -> list[dict]:
    points = [point for call in client.upsert.call_args_list for point in call.kwargs["points"]]
    return [point.payload for point in points]


# ---------------------------------------------------------------------------
# Several parts, each chunked by its own type
# ---------------------------------------------------------------------------

def test_good_parts_are_chunked_by_their_own_type_and_the_unsupported_part_is_recorded(tmp_path, connector):
    def fetch(url, dest_dir):
        return [
            Part(path=_write(dest_dir, "one.md", LONG_MD), file_type="md", part_uri="fake://one", title="One"),
            Part(path=_write(dest_dir, "two.csv", CSV), file_type="csv", part_uri="fake://two", title=None),
            Part(path=_write(dest_dir, "three.tar.gz", b"\x1f\x8b\x08"), file_type="tar.gz", part_uri="fake://three"),
        ]

    connector(fetch)
    result, client = _ingest(tmp_path)

    assert result.status == "completed"
    payloads = _payloads(client)
    assert result.chunk_count == len(payloads)
    one = [p for p in payloads if p[FIELD_PART_URI] == "fake://one"]
    two = [p for p in payloads if p[FIELD_PART_URI] == "fake://two"]
    assert {p[FIELD_PART_URI] for p in payloads} == {"fake://one", "fake://two"}
    assert one and two and len(one) + len(two) == len(payloads)

    # The md part is parent-child (children are smaller than their parent); the csv part is flat (child == parent).
    assert any(p["parent_text"] != p["text"] for p in one)
    assert all(p["text"] == p["parent_text"] for p in two)

    assert {p[FIELD_PART_INDEX] for p in one} == {0}
    assert {p[FIELD_PART_INDEX] for p in two} == {1}
    assert {p[FIELD_PART_TITLE] for p in one} == {"One"}
    assert {p[FIELD_PART_TITLE] for p in two} == {""}

    # chunk_index is global over the item, in the order the parts were chunked.
    assert [p["chunk_index"] for p in payloads] == list(range(len(payloads)))

    skipped = [{"part_uri": "fake://three", "file_type": "tar.gz", "reason": "unsupported item type: tar.gz"}]
    assert all(json.loads(p[FIELD_SKIPPED_PARTS]) == skipped for p in payloads)
    assert all(p["origin_uri"] == URL for p in payloads)
    assert all(p["source_path"] == "/mnt/share/mixed.url" for p in payloads)


def test_every_part_unsupported_fails_the_item_and_writes_nothing(tmp_path, connector):
    def fetch(url, dest_dir):
        return [
            Part(path=_write(dest_dir, "a.tar.gz", b"x"), file_type="tar.gz", part_uri="fake://a"),
            Part(path=_write(dest_dir, "b.zip", b"y"), file_type="zip", part_uri="fake://b"),
        ]

    connector(fetch)
    client = _qdrant_without_points()
    with pytest.raises(ValueError) as excinfo:
        _ingest(tmp_path, client=client)
    assert str(excinfo.value) == (
        "no part could be parsed: unsupported item type: tar.gz; unsupported item type: zip"
    )
    client.upsert.assert_not_called()
    client.delete.assert_not_called()


def test_a_part_that_fails_the_admission_checks_is_skipped_with_its_reason(tmp_path, connector):
    def fetch(url, dest_dir):
        return [
            Part(path=_write(dest_dir, "good.md", SHORT_MD), file_type="md", part_uri="fake://good"),
            Part(path=_write(dest_dir, "bad.md", b"\x00\x01" * 64), file_type="md", part_uri="fake://bad"),
        ]

    connector(fetch)
    result, client = _ingest(tmp_path)

    assert result.status == "completed"
    skipped = json.loads(_payloads(client)[0][FIELD_SKIPPED_PARTS])
    assert [entry["part_uri"] for entry in skipped] == ["fake://bad"]
    assert skipped[0]["file_type"] == "md" and skipped[0]["reason"]


def test_a_part_whose_conversion_is_unprocessable_is_skipped_and_the_other_parts_count(tmp_path, connector, monkeypatch):
    monkeypatch.setattr(conversion, "page_count", lambda path, file_type: 2)

    class Supervisor:
        def run_job(self, slot_index, job, timeout_s=None):
            if job.file_type == "pdf":
                raise ResourceFailure("budget", peak_mb=3000.0)
            raise AssertionError("only the pdf part is converted")

    def fetch(url, dest_dir):
        return [
            Part(path=_write(dest_dir, "small.pdf", b"%PDF-1.4"), file_type="pdf", part_uri="fake://pdf"),
            Part(path=_write(dest_dir, "good.md", SHORT_MD), file_type="md", part_uri="fake://md"),
        ]

    connector(fetch)
    result, client = _ingest(
        tmp_path, conversion_context=ConversionContext(Supervisor(), 0, 10),
    )

    assert result.status == "completed"
    payloads = _payloads(client)
    assert {p[FIELD_PART_URI] for p in payloads} == {"fake://md"}
    skipped = json.loads(payloads[0][FIELD_SKIPPED_PARTS])
    assert [entry["part_uri"] for entry in skipped] == ["fake://pdf"]
    assert skipped[0]["reason"].startswith("unprocessable: ")
    assert "too few pages" in skipped[0]["reason"]


def test_a_large_pdf_part_is_converted_in_page_windows(tmp_path, connector, monkeypatch):
    monkeypatch.setattr(conversion, "page_count", lambda path, file_type: 8)
    monkeypatch.setattr(conversion, "join_windows", lambda doc_jsons: "JOINED(" + "|".join(doc_jsons) + ")")

    class Supervisor:
        def __init__(self) -> None:
            self.jobs: list = []

        def run_job(self, slot_index, job, timeout_s=None):
            self.jobs.append(job)
            if job.page_range is None:
                raise ResourceFailure("budget", peak_mb=3000.0)
            return ConversionResult(
                text=None, doc_json=f"w{job.page_range[0]}", pictures=(), picture_count=0,
                breaker_tripped=False, peak_rss_bytes=1,
            )

    def fetch(url, dest_dir):
        return [
            Part(path=_write(dest_dir, "big.pdf", b"%PDF-1.4"), file_type="pdf", part_uri="fake://big"),
            Part(path=_write(dest_dir, "note.md", SHORT_MD), file_type="md", part_uri="fake://note"),
        ]

    connector(fetch)
    supervisor = Supervisor()
    result, client = _ingest(tmp_path, conversion_context=ConversionContext(supervisor, 0, 2))

    assert result.status == "completed"
    assert supervisor.jobs[0].page_range is None
    windows = [job.page_range for job in supervisor.jobs[1:]]
    assert windows and all(window is not None for window in windows)
    covered = [page for first, last in windows for page in range(first, last + 1)]
    assert covered == list(range(1, 9))
    big = [p for p in _payloads(client) if p[FIELD_PART_URI] == "fake://big"]
    assert big and "JOINED(" in big[0]["text"] and big[0]["file_type"] == "url"


# ---------------------------------------------------------------------------
# Paths, caps and bounds of the fetch
# ---------------------------------------------------------------------------

def test_a_part_path_outside_the_fetch_folder_is_refused(tmp_path, connector):
    outside = _write(tmp_path, "outside.md", LONG_MD)

    def fetch(url, dest_dir):
        link = Path(dest_dir) / "link.md"
        os.symlink(outside, link)
        return [
            Part(path=outside, file_type="md", part_uri="fake://outside"),
            Part(path=str(link), file_type="md", part_uri="fake://link"),
            Part(path=_write(dest_dir, "ok.md", SHORT_MD), file_type="md", part_uri="fake://ok"),
        ]

    connector(fetch)
    result, client = _ingest(tmp_path)

    assert result.status == "completed"
    skipped = json.loads(_payloads(client)[0][FIELD_SKIPPED_PARTS])
    assert {entry["part_uri"]: entry["reason"] for entry in skipped} == {
        "fake://outside": "the part's path is outside the fetch folder",
        "fake://link": "the part's path is outside the fetch folder",
    }
    assert {p[FIELD_PART_URI] for p in _payloads(client)} == {"fake://ok"}


def test_a_single_part_outside_the_fetch_folder_fails_the_item(tmp_path, connector):
    outside = _write(tmp_path, "outside.md", SHORT_MD)
    connector(lambda url, dest_dir: [Part(path=outside, file_type="md", part_uri="fake://outside")])
    with pytest.raises(ValueError, match="no part could be parsed: the part's path is outside the fetch folder"):
        _ingest(tmp_path)


def test_more_parts_than_the_cap_ignores_the_item(tmp_path, connector):
    def fetch(url, dest_dir):
        return [Part(path=_write(dest_dir, f"p{i}.md", SHORT_MD), file_type="md", part_uri=f"fake://{i}") for i in range(3)]

    connector(fetch)
    client = _qdrant_without_points()
    result, _ = _ingest(tmp_path, client=client, rag=_rag(admission={"max_parts_per_item": 2}))

    assert result.status == "ignored"
    assert result.reason == "too many parts: 3 > 2 part cap"
    client.upsert.assert_not_called()
    client.delete.assert_called()


def test_a_listing_over_the_caps_raises_item_too_large_and_the_item_is_ignored_not_failed(tmp_path, connector):
    """A connector that sees an item over the caps in its listing refuses it before any download: ignored, with its text."""
    def fetch(url, dest_dir):
        raise url_fetch.ItemTooLarge("too many parts listed: 60 > 50 part cap")

    connector(fetch)
    result, client = _ingest(tmp_path)

    assert result.status == "ignored"
    assert result.reason == "too many parts listed: 60 > 50 part cap"
    client.upsert.assert_not_called()


def test_a_listing_over_the_caps_is_not_a_transient_or_a_permanent_failure(tmp_path, connector):
    """ItemTooLarge is neither: it is not a FetchTransientError, and it never reaches the caller as an exception."""
    assert not issubclass(url_fetch.ItemTooLarge, url_fetch.FetchTransientError)

    def fetch(url, dest_dir):
        raise url_fetch.ItemTooLarge("too large: 300 MB listed > 200 MB cap")

    connector(fetch)
    result, _client = _ingest(tmp_path)
    assert result.status == "ignored"
    assert result.reason == "too large: 300 MB listed > 200 MB cap"


def test_more_bytes_than_the_cap_ignores_the_item(tmp_path, connector):
    def fetch(url, dest_dir):
        return [
            Part(path=_write(dest_dir, "p0.md", SHORT_MD), file_type="md", part_uri="fake://0"),
            Part(path=_write(dest_dir, "p1.md", LONG_MD), file_type="md", part_uri="fake://1"),
        ]

    connector(fetch)
    client = _qdrant_without_points()
    size = len(SHORT_MD) + len(LONG_MD)
    result, _ = _ingest(tmp_path, client=client, rag=_rag(conversion_section={"fetch_max_total_bytes": 100}))

    assert result.status == "ignored"
    assert result.reason == f"too large: {size} bytes fetched > 100 byte cap"
    client.upsert.assert_not_called()
    client.delete.assert_called()


def test_a_fetch_that_outlives_its_timeout_is_a_transient_timeout(tmp_path, connector):
    def fetch(url, dest_dir):
        time.sleep(0.5)
        return [Part(path=_write(dest_dir, "late.md", SHORT_MD), file_type="md", part_uri="fake://late")]

    connector(fetch)
    with pytest.raises(TimeoutError, match="did not finish within 0.05 s") as excinfo:
        _ingest(tmp_path, rag=_rag(conversion_section={"fetch_timeout_s": 0.05}))
    assert intake_worker._is_transient(excinfo.value)


def test_the_fetch_folder_is_removed_on_success_failure_and_timeout(tmp_path, connector):
    seen: list[str] = []

    def ok(url, dest_dir):
        seen.append(dest_dir)
        return [Part(path=_write(dest_dir, "a.md", SHORT_MD), file_type="md", part_uri="fake://a")]

    def failing(url, dest_dir):
        seen.append(dest_dir)
        _write(dest_dir, "partial.md", SHORT_MD)
        raise RuntimeError("the source refused the request")

    def slow(url, dest_dir):
        seen.append(dest_dir)
        time.sleep(0.5)
        return []

    connector(ok)
    _ingest(tmp_path, name="ok.url")

    connector(failing)
    with pytest.raises(RuntimeError, match="refused"):
        _ingest(tmp_path, name="failing.url")

    connector(slow)
    with pytest.raises(TimeoutError):
        _ingest(tmp_path, rag=_rag(conversion_section={"fetch_timeout_s": 0.05}), name="slow.url")

    assert len(seen) == 3
    assert not any(Path(folder).exists() for folder in seen)


def test_a_url_no_connector_claims_is_unsupported_and_is_not_fetched(tmp_path, monkeypatch):
    monkeypatch.setattr("ragnart.config.resolve_config_path", lambda explicit=None: tmp_path / "ragnart.yaml")
    monkeypatch.setattr(
        "ragnart.config.load_config", lambda path=None: {"web_connector": {"hosts": ["*.example.test"]}},
    )
    fetched: list[str] = []
    monkeypatch.setattr(url_fetch, "http_fetcher", lambda url, dest_dir: fetched.append(url) or [])

    result, client = _ingest(tmp_path, "https://other.example/x")

    assert result.status == "ignored"
    assert result.reason == "unsupported item type: no connector claims https://other.example/x"
    assert fetched == []
    client.upsert.assert_not_called()


def test_a_connector_reporting_a_gone_target_ignores_the_item_and_deletes_its_old_points(tmp_path, connector):
    def fetch(url, dest_dir):
        raise url_fetch.ItemGone("https://files.example.test/mixed answered HTTP 410; nothing was captured")

    connector(fetch)
    result, client = _ingest(tmp_path)

    assert result.status == "ignored"
    assert result.reason == "https://files.example.test/mixed answered HTTP 410; nothing was captured"
    client.upsert.assert_not_called()
    client.delete.assert_called()


def test_a_connector_reporting_an_access_denied_target_ignores_the_item_with_the_reason(tmp_path, connector):
    def fetch(url, dest_dir):
        raise url_fetch.ItemAccessDenied("https://files.example.test/mixed answered HTTP 401; nothing was captured")

    connector(fetch)
    result, client = _ingest(tmp_path)

    assert result.status == "ignored"
    assert result.reason == (
        "access denied: https://files.example.test/mixed answered HTTP 401; nothing was captured"
    )
    client.upsert.assert_not_called()
    client.delete.assert_called()


def test_the_chunk_log_names_a_single_part_strategy_whole(tmp_path, connector, caplog):
    """A single-part item logs its strategy by name, not as the letters of the name joined by commas."""
    def fetch(url, dest_dir):
        return [Part(path=_write(dest_dir, "long.md", LONG_MD), file_type="md", part_uri="fake://long")]

    connector(fetch)
    with caplog.at_level("INFO", logger="ragnart.ingest"):
        result, _ = _ingest(tmp_path)

    assert result.status == "completed"
    assert "strategy=parent-child  file_type=url" in caplog.text
    assert "p,a,r" not in caplog.text
