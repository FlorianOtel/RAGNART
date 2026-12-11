"""
Tests for ragnart/url_fetch.py (D89): the .url shortcut reader, the declared connectors' fetchers, the callable loader,
the host and scheme selection, the built-in http fetcher and the transient classification of a fetch failure.
The declaration itself is tested in tests/test_connector_decl.py.

The http fetcher is tested through httpx.MockTransport: ragnart.capture.fetch_and_convert is wrapped so that its client
uses the mock transport, and no host is reached.
"""

from __future__ import annotations

import httpx
import pytest

from ragnart import capture, intake_worker, url_fetch
from ragnart.connector_decl import DeclaredConnector, declared_connectors
from ragnart.conversion import ConversionError
from ragnart.url_fetch import (
    FetchResult,
    FetchTransientError,
    fetch_url,
    fetcher_for_uri,
    http_fetcher,
    load_callable,
    read_url_shortcut,
    select_fetcher,
)


def _shortcut(tmp_path, content: bytes, name: str = "link.url"):
    path = tmp_path / name
    path.write_bytes(content)
    return path


# ---------------------------------------------------------------------------
# read_url_shortcut
# ---------------------------------------------------------------------------

def test_reads_the_url_key_of_the_internet_shortcut_section(tmp_path):
    path = _shortcut(tmp_path, b"[InternetShortcut]\nURL=https://example.test/doc.pdf\n")
    assert read_url_shortcut(path) == "https://example.test/doc.pdf"


def test_reads_a_crlf_file_as_windows_writes_it(tmp_path):
    path = _shortcut(tmp_path, b"[InternetShortcut]\r\nURL=https://example.test/a?b=c\r\nIconIndex=0\r\n")
    assert read_url_shortcut(path) == "https://example.test/a?b=c"


def test_drops_a_utf8_byte_order_mark(tmp_path):
    path = _shortcut(tmp_path, b"\xef\xbb\xbf[InternetShortcut]\r\nURL=https://example.test/x\r\n")
    assert read_url_shortcut(path) == "https://example.test/x"


def test_reads_a_latin1_file(tmp_path):
    path = _shortcut(tmp_path, "[InternetShortcut]\nURL=https://example.test/caf\xe9\n".encode("latin-1"))
    assert read_url_shortcut(path) == "https://example.test/café"


def test_keeps_a_percent_sign_in_the_url(tmp_path):
    path = _shortcut(tmp_path, b"[InternetShortcut]\nURL=https://example.test/a%20b\n")
    assert read_url_shortcut(path) == "https://example.test/a%20b"


def test_missing_url_key_is_refused(tmp_path):
    path = _shortcut(tmp_path, b"[InternetShortcut]\nIconIndex=0\n")
    with pytest.raises(ValueError, match="has no"):
        read_url_shortcut(path)


def test_missing_section_is_refused(tmp_path):
    path = _shortcut(tmp_path, b"URL=https://example.test/x\n")
    with pytest.raises(ValueError):
        read_url_shortcut(path)


@pytest.mark.parametrize("target", ["ftp://example.test/x", "file:///etc/passwd", "https://", "notaurl"])
def test_non_http_targets_are_refused(tmp_path, target):
    path = _shortcut(tmp_path, f"[InternetShortcut]\nURL={target}\n".encode())
    with pytest.raises(ValueError, match="not an http or https URL"):
        read_url_shortcut(path)


# ---------------------------------------------------------------------------
# load_callable and select_fetcher
# ---------------------------------------------------------------------------

_FAKE_FETCHER = '''
from ragnart.url_fetch import FetchResult

def fetch(url):
    return FetchResult(data=b"# Fake\\n", file_type="md", origin_uri="fake://" + url)
'''


def _fetcher_file(tmp_path, name: str = "fake_fetcher.py", source: str = _FAKE_FETCHER):
    folder = tmp_path / "fetchers"
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_text(source)
    return path


def test_load_callable_from_a_file_path(tmp_path):
    path = _fetcher_file(tmp_path)
    fetch = load_callable(f"{path}:fetch")
    assert fetch("https://x.test/a").origin_uri == "fake://https://x.test/a"
    assert load_callable(f"{path}:fetch") is fetch  # cached


def test_load_callable_from_a_module(tmp_path):
    assert load_callable("json:dumps") is __import__("json").dumps


def test_load_callable_refuses_a_missing_file_or_name(tmp_path):
    with pytest.raises(ValueError, match="does not exist"):
        load_callable(f"{tmp_path}/nowhere.py:fetch")
    path = _fetcher_file(tmp_path, name="no_name.py", source="fetch = 3\n")
    with pytest.raises(ValueError, match="does not name a callable"):
        load_callable(f"{path}:fetch")
    with pytest.raises(ValueError, match="does not name a callable"):
        load_callable(f"{path}:missing")


def test_select_fetcher_uses_the_first_matching_glob(tmp_path):
    path = _fetcher_file(tmp_path)
    entries = [
        DeclaredConnector(type="fake-store", schemes=(), hosts=("*.docs.example.test",), spec=f"{path}:fetch"),
        DeclaredConnector(type="fake-store", schemes=(), hosts=("*.test",), spec="json:dumps"),
    ]
    assert select_fetcher("https://Tenant.Docs.example.test/x", entries) is load_callable(f"{path}:fetch")
    assert select_fetcher("https://other.test/x", entries) is __import__("json").dumps


def test_select_fetcher_defaults_to_the_http_fetcher():
    entries = [DeclaredConnector(type="fake-store", schemes=(), hosts=("*.docs.example.test",), spec="json:dumps")]
    assert select_fetcher("https://public.example/page", entries) is http_fetcher
    assert select_fetcher("https://public.example/page", []) is http_fetcher


def test_fetch_url_runs_the_selected_fetcher(tmp_path):
    path = _fetcher_file(tmp_path)
    cfg = {"connectors": [{"type": "fake-store", "hosts": ["*.test"], "fetcher": f"{path}:fetch"}]}
    result = fetch_url("https://a.test/x", cfg)
    assert result.origin_uri == "fake://https://a.test/x"
    assert result.file_type == "md"


def test_select_fetcher_ignores_a_scheme_only_connector_for_a_host(tmp_path):
    entries = declared_connectors({"connectors": [
        {"type": "fake-store", "schemes": ["fakestore"], "fetcher": "json:dumps"},
    ]})
    assert select_fetcher("https://a.test/x", entries) is http_fetcher


def test_fetcher_for_uri_picks_the_connector_that_owns_the_scheme(tmp_path):
    path = _fetcher_file(tmp_path)
    cfg = {"connectors": [{"type": "fake-store", "schemes": ["FakeStore"], "fetcher": f"{path}:fetch"}]}
    assert fetcher_for_uri("fakestore://drive/item", cfg) is load_callable(f"{path}:fetch")


def test_fetcher_for_uri_refuses_a_scheme_no_connector_owns():
    cfg = {"connectors": [{"type": "fake-store", "schemes": ["fakestore"], "fetcher": "json:dumps"}]}
    with pytest.raises(ValueError, match="no connector owns scheme ftp"):
        fetcher_for_uri("ftp://x/y", cfg)
    with pytest.raises(ValueError, match="no connector owns scheme fakestore"):
        fetcher_for_uri("fakestore://x/y", {})


def test_fetcher_for_uri_gives_http_urls_the_host_selection(tmp_path):
    path = _fetcher_file(tmp_path)
    cfg = {"connectors": [{"type": "fake-store", "hosts": ["*.docs.test"], "fetcher": f"{path}:fetch"}]}
    assert fetcher_for_uri("https://a.docs.test/x", cfg) is load_callable(f"{path}:fetch")
    assert fetcher_for_uri("https://public.example/x", cfg) is http_fetcher


# ---------------------------------------------------------------------------
# http_fetcher, through httpx.MockTransport
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_http(monkeypatch):
    """Route capture.fetch_and_convert through an httpx.MockTransport that answers with handler(request)."""
    real = capture.fetch_and_convert

    def install(handler):
        transport = httpx.MockTransport(handler)
        monkeypatch.setattr(
            capture, "fetch_and_convert",
            lambda url, **kwargs: real(url, transport=transport, **kwargs),
        )

    return install


def test_http_fetcher_returns_text_as_markdown(mock_http):
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "text/markdown"}, content=b"# Plan\n\nbody\n",
    ))
    result = http_fetcher("https://public.example/plan.md")
    assert result == FetchResult(
        data=b"# Plan\n\nbody\n", file_type="md", origin_uri="https://public.example/plan.md", title="Plan",
    )


def test_http_fetcher_returns_a_pdf_as_pdf(mock_http):
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "application/pdf"}, content=b"%PDF-1.4 body",
    ))
    result = http_fetcher("https://public.example/report.pdf")
    assert result.file_type == "pdf"
    assert result.data == b"%PDF-1.4 body"
    assert result.origin_uri == "https://public.example/report.pdf"


@pytest.mark.parametrize("status", [429, 500, 502, 503])
def test_http_fetcher_classes_throttling_and_server_errors_as_transient(mock_http, status):
    mock_http(lambda request: httpx.Response(status, content=b"busy"))
    with pytest.raises(FetchTransientError):
        http_fetcher("https://public.example/x.md")


def test_http_fetcher_classes_a_client_error_as_permanent(mock_http):
    mock_http(lambda request: httpx.Response(404, content=b"gone"))
    with pytest.raises(capture.CaptureError) as excinfo:
        http_fetcher("https://public.example/x.md")
    assert not isinstance(excinfo.value, FetchTransientError)


def test_http_fetcher_classes_a_dropped_connection_as_transient(mock_http):
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    mock_http(handler)
    with pytest.raises(FetchTransientError):
        http_fetcher("https://public.example/x.md")


def test_http_fetcher_refuses_an_unsupported_type_permanently(mock_http):
    mock_http(lambda request: httpx.Response(200, headers={"content-type": "image/png"}, content=b"\x89PNG"))
    with pytest.raises(capture.CaptureError) as excinfo:
        http_fetcher("https://public.example/x.png")
    assert not isinstance(excinfo.value, FetchTransientError)


# ---------------------------------------------------------------------------
# Transient classification (intake_worker._is_transient)
# ---------------------------------------------------------------------------

def test_fetch_transient_error_is_classified_transient_by_the_intake_worker():
    assert intake_worker._is_transient(FetchTransientError("sign-in expired"))


def test_fetch_transient_error_raised_in_a_conversion_child_is_transient():
    # A child's exception reaches the parent as ConversionError with the child's class name (D88).
    assert intake_worker._is_transient(ConversionError("FetchTransientError", "sign-in expired"))


def test_an_ordinary_fetch_failure_is_not_transient():
    assert not intake_worker._is_transient(ValueError("no parser for target type exe"))
    assert not intake_worker._is_transient(ConversionError("ValueError", "bad shortcut"))
    assert not intake_worker._is_transient(capture.CaptureError("answered HTTP 404"))
