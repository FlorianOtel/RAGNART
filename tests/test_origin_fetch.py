"""
Tests for ragnart/origin_fetch.py: the one origin fetch that capture, the non-cached add and commit share. Each claimed
origin is fetched through its connector and its failures are sorted into "missing" (gone) and "stale" (anything else).
No network is used: the web connector is driven by an httpx.MockTransport, and declared connectors by fetcher files
written under tmp_path.
"""

from __future__ import annotations

import socket
from pathlib import Path

import httpx
import pytest

from conftest import SOURCE_ID_NAS, copy_test_catalogue
from ragnart import origin_fetch, url_fetch
from ragnart.origin_fetch import OriginFetchError, fetch_origin, pointer_text, read_pointer

HTML = b"<html><head><title>Plan</title></head><body><p>Sales rose.</p></body></html>"
WEB = "https://public.example/plan"


def _transport(status: int = 200, body: bytes = HTML, content_type: str = "text/html"):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status, headers={"content-type": content_type}, content=body)

    return httpx.MockTransport(handler)


def _raising(exc: Exception):
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc

    return httpx.MockTransport(handler)


def _fetch(uri, dest, config=None, **kwargs):
    return fetch_origin(uri, {} if config is None else config, dest, **kwargs)


# A declared connector whose fetcher writes the number of fragments the test names, from the URI's fragment count
# query: "fakestore://drive/item?parts=2" writes two parts; no query writes one.
_MULTI_FETCHER = '''
import pathlib
from ragnart.url_fetch import FetchedItem, Part

def fetch(uri, dest_dir):
    count = int(uri.rpartition("parts=")[2] or 1) if "parts=" in uri else 1
    parts = []
    for index in range(count):
        path = pathlib.Path(dest_dir) / f"part{index}.md"
        path.write_text(f"part {index}\\n")
        parts.append(Part(path=str(path), file_type="md", part_uri=f"{uri}#{index}"))
    return FetchedItem(uri=uri, parts=parts)
'''


def _declared(tmp_path, multi_part: bool | None) -> dict:
    folder = tmp_path / "fetchers"
    folder.mkdir(exist_ok=True)
    fetcher = folder / "fetch_parts.py"
    fetcher.write_text(_MULTI_FETCHER)
    entry = {"type": "fake-store", "schemes": ["fakestore"], "fetcher": f"{fetcher}:fetch"}
    if multi_part is not None:
        entry["multi_part"] = multi_part
    return {"connectors": [entry]}


# ---------------------------------------------------------------------------
# The web connector
# ---------------------------------------------------------------------------

def test_web_origin_is_fetched_raw_through_the_transport(tmp_path):
    origin = _fetch(WEB, tmp_path, transport=_transport())
    assert origin.file_type == "html"
    assert origin.title == "Plan"
    assert Path(origin.path).read_bytes() == HTML
    assert Path(origin.path).parent == tmp_path


@pytest.mark.parametrize("status", [404, 410])
def test_a_gone_web_page_is_missing(tmp_path, status):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(WEB, tmp_path, transport=_transport(status=status, body=b"gone"))
    assert excinfo.value.state == "missing"
    assert f"HTTP {status}" in excinfo.value.reason


def test_a_host_that_does_not_exist_is_missing(tmp_path):
    def handler(request):
        raise httpx.ConnectError("no such host", request=request) from socket.gaierror(
            socket.EAI_NONAME, "no such host",
        )

    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(WEB, tmp_path, transport=httpx.MockTransport(handler))
    assert excinfo.value.state == "missing"
    assert "could not fetch" in excinfo.value.reason


@pytest.mark.parametrize("status", [401, 403])
def test_a_refused_web_page_is_stale_with_access_denied(tmp_path, status):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(WEB, tmp_path, transport=_transport(status=status, body=b"no"))
    assert excinfo.value.state == "stale"
    assert excinfo.value.reason.startswith("access denied: ")


def test_a_server_error_is_stale(tmp_path):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(WEB, tmp_path, transport=_transport(status=503, body=b"busy"))
    assert excinfo.value.state == "stale"
    assert "HTTP 503" in excinfo.value.reason


def test_a_timeout_is_stale(tmp_path):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(WEB, tmp_path, transport=_raising(httpx.ReadTimeout("too slow")))
    assert excinfo.value.state == "stale"


def test_an_unsupported_media_type_is_stale_and_named(tmp_path):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(WEB, tmp_path, transport=_transport(content_type="application/zip", body=b"PK"))
    assert excinfo.value.state == "stale"
    assert "unsupported item type: application/zip" in excinfo.value.reason


def test_a_host_the_web_connector_excludes_is_unclaimed_and_stale(tmp_path):
    config = {"web_connector": {"exclude_hosts": ["public.example"]}}
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(WEB, tmp_path, config, transport=_transport())
    assert excinfo.value.state == "stale"
    assert excinfo.value.reason == f"unsupported item type: no connector claims {WEB}"


def test_a_uri_nothing_claims_is_stale(tmp_path):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch("ftp://x.test/y", tmp_path)
    assert excinfo.value.state == "stale"
    assert excinfo.value.reason == "unsupported item type: no connector claims ftp://x.test/y"


# ---------------------------------------------------------------------------
# The built-in file connector
# ---------------------------------------------------------------------------

def _file_config() -> dict:
    return {"sources": copy_test_catalogue()}


def test_a_local_file_is_copied_through_the_file_connector(tmp_path):
    source = tmp_path / "plan.md"
    source.write_text("# Plan\n")
    dest = tmp_path / "dest"
    dest.mkdir()
    origin = _fetch(source.as_uri(), dest, _file_config())
    assert origin.file_type == "md"
    assert origin.title == "plan.md"
    assert Path(origin.path).read_text() == "# Plan\n"
    assert origin.modified_at is not None


def test_a_gone_local_file_is_missing(tmp_path):
    dest = tmp_path / "dest"
    dest.mkdir()
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch((tmp_path / "gone.pdf").as_uri(), dest, _file_config())
    assert excinfo.value.state == "missing"


def test_an_unreadable_local_file_is_stale(tmp_path, monkeypatch):
    source = tmp_path / "locked.pdf"
    source.write_bytes(b"%PDF-1.4")

    def denied(src, dst, **kwargs):
        raise PermissionError("no access")

    monkeypatch.setattr(url_fetch.shutil, "copyfile", denied)
    dest = tmp_path / "dest"
    dest.mkdir()
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(source.as_uri(), dest, _file_config())
    assert excinfo.value.state == "stale"
    assert excinfo.value.reason.startswith("access denied: ")


def test_a_folder_is_stale(tmp_path):
    folder = tmp_path / "docs.d"
    folder.mkdir()
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(folder.as_uri(), tmp_path, _file_config())
    assert excinfo.value.state == "stale"
    assert "is a folder" in excinfo.value.reason


def test_a_file_the_filesystem_source_denies_is_refused_before_it_is_read(tmp_path):
    secret = tmp_path / "secret"
    secret.mkdir()
    target = secret / "plan.md"
    target.write_text("# private\n")
    catalogue = copy_test_catalogue()
    catalogue[SOURCE_ID_NAS]["deny_real_paths"] = [str(secret)]
    dest = tmp_path / "dest"
    dest.mkdir()
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch(target.as_uri(), dest, {"sources": catalogue})
    assert excinfo.value.state == "stale"
    assert "denied real path" in excinfo.value.reason
    assert not any(dest.iterdir())


def test_a_file_uri_with_a_host_is_unclaimed(tmp_path):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch("file://elsewhere/plan.md", tmp_path, _file_config())
    assert excinfo.value.state == "stale"
    assert excinfo.value.reason == "unsupported item type: no connector claims file://elsewhere/plan.md"


# ---------------------------------------------------------------------------
# Declared connectors and the multi_part flag
# ---------------------------------------------------------------------------

def test_a_declared_single_part_connector_fetches_one_fragment(tmp_path):
    origin = _fetch("fakestore://drive/item", tmp_path, _declared(tmp_path, None), config_dir=tmp_path)
    assert origin.file_type == "md"
    assert Path(origin.path).read_text() == "part 0\n"


def test_a_single_part_connector_returning_two_parts_is_stale(tmp_path):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch("fakestore://drive/item?parts=2", tmp_path, _declared(tmp_path, False), config_dir=tmp_path)
    assert excinfo.value.state == "stale"
    assert excinfo.value.reason == (
        "the fake-store connector is single-part but returned 2 parts for fakestore://drive/item?parts=2"
    )


def test_a_multi_part_connector_returning_two_fragments_is_refused_cleanly(tmp_path):
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch("fakestore://drive/item?parts=2", tmp_path, _declared(tmp_path, True), config_dir=tmp_path)
    assert excinfo.value.state == "stale"
    assert excinfo.value.reason == (
        "multi-part origins are not built yet: fakestore://drive/item?parts=2 returned 2 fragments"
    )


def test_a_multi_part_connector_returning_one_fragment_is_fine(tmp_path):
    origin = _fetch("fakestore://drive/item", tmp_path, _declared(tmp_path, True), config_dir=tmp_path)
    assert origin.file_type == "md"


def test_a_connector_returning_no_fragment_is_stale(tmp_path, monkeypatch):
    def nothing(uri, dest_dir):
        return url_fetch.FetchedItem(uri=uri, parts=[])

    monkeypatch.setattr(origin_fetch.url_fetch, "fetcher_for_uri", lambda uri, cfg, base_dir=None: nothing)
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch("fakestore://drive/item", tmp_path, _declared(tmp_path, None), config_dir=tmp_path)
    assert excinfo.value.state == "stale"
    assert excinfo.value.reason == "no fragment was fetched for fakestore://drive/item"


def test_a_fetcher_that_is_not_on_this_host_is_stale(tmp_path):
    config = {"connectors": [{"type": "fake-store", "schemes": ["fakestore"], "fetcher": "/no/such/file.py:fetch"}]}
    with pytest.raises(OriginFetchError) as excinfo:
        _fetch("fakestore://drive/item", tmp_path, config)
    assert excinfo.value.state == "stale"
    assert "does not exist" in excinfo.value.reason


# ---------------------------------------------------------------------------
# Pointer files
# ---------------------------------------------------------------------------

def test_pointer_text_is_the_uri_on_one_line():
    assert pointer_text(WEB) == f"{WEB}\n"
    with pytest.raises(ValueError):
        pointer_text(f"{WEB}\nextra")
    with pytest.raises(ValueError):
        pointer_text("")


def test_read_pointer_ignores_blank_and_comment_lines(tmp_path):
    pointer = tmp_path / "plan.ptr"
    pointer.write_text(f"# saved by hand\n\n  {WEB}  \n\n", encoding="utf-8")
    assert read_pointer(pointer) == WEB


def test_read_pointer_refuses_a_missing_file_or_not_exactly_one_uri(tmp_path):
    with pytest.raises(ValueError, match="cannot read pointer"):
        read_pointer(tmp_path / "missing.ptr")
    empty = tmp_path / "empty.ptr"
    empty.write_text("# nothing\n")
    with pytest.raises(ValueError, match="exactly one origin URI, found 0"):
        read_pointer(empty)
    two = tmp_path / "two.ptr"
    two.write_text(f"{WEB}\n{WEB}/b\n")
    with pytest.raises(ValueError, match="exactly one origin URI, found 2"):
        read_pointer(two)


def test_a_pointer_round_trips_to_its_uri(tmp_path):
    pointer = tmp_path / "plan.ptr"
    pointer.write_text(pointer_text(WEB), encoding="utf-8")
    assert read_pointer(pointer) == WEB
