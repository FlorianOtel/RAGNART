"""
Tests for ragnart/url_fetch.py (D89): the .url shortcut reader, the declared connectors' fetchers, the callable loader,
the host and scheme selection with the web connector's hosts, the built-in http fetcher and the transient classification
of a fetch failure. The declaration itself is tested in tests/test_connector_decl.py.

The http fetcher is tested through httpx.MockTransport: ragnart.capture.fetch_item is wrapped so that its client
uses the mock transport, and no host is reached.
"""

from __future__ import annotations

import socket

import httpx
import pytest

from ragnart import capture, intake_worker, url_fetch
from ragnart.connector_decl import DEFAULT_WEB_HOSTS, DeclaredConnector, declared_connectors
from ragnart.conversion import ConversionError
from ragnart.url_fetch import (
    FetchedItem,
    FetchTransientError,
    ItemAccessDenied,
    ItemGone,
    Part,
    claim_connector_type,
    declared_connector_for_uri,
    fetch_url,
    file_fetcher,
    fetcher_for_uri,
    http_fetcher,
    ItemTooLarge,
    load_callable,
    is_shortcut_target,
    last_path_segment,
    read_url_shortcut,
    select_fetcher,
)


def _shortcut(tmp_path, content: bytes, name: str = "link.url"):
    path = tmp_path / name
    path.write_bytes(content)
    return path


def _unclaimed(uri: str) -> str:
    return f"unsupported item type: no connector claims {uri}"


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


@pytest.mark.parametrize("url", ["https://x.test/a", "HTTP://x.test/a", "http://x.test"])
def test_is_shortcut_target_accepts_http_and_https_with_a_host(url):
    assert is_shortcut_target(url) is True


@pytest.mark.parametrize("url", ["ftp://x.test/a", "file:///etc/passwd", "https:///a", "notaurl", ""])
def test_is_shortcut_target_refuses_other_schemes_and_a_missing_host(url):
    assert is_shortcut_target(url) is False


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://x.test/docs/report%20one.pdf", "report one.pdf"),
        ("https://x.test/a/b/", "b"),
        ("https://x.test/", None),
        ("https://x.test", None),
    ],
)
def test_last_path_segment_is_the_decoded_last_segment_of_the_path(url, expected):
    assert last_path_segment(url) == expected


# ---------------------------------------------------------------------------
# load_callable and select_fetcher
# ---------------------------------------------------------------------------

_FAKE_FETCHER = '''
import os

from ragnart.url_fetch import FetchedItem, Part

def fetch(url, dest_dir):
    path = os.path.join(dest_dir, "target.md")
    with open(path, "wb") as handle:
        handle.write(b"# Fake\\n")
    return FetchedItem(uri="fake://" + url, parts=[Part(path=path, file_type="md", part_uri="fake://" + url)])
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
    parts = fetch("https://x.test/a", str(tmp_path)).parts
    assert [part.part_uri for part in parts] == ["fake://https://x.test/a"]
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


def test_a_declared_connector_wins_by_host_over_the_web_connector(tmp_path):
    path = _fetcher_file(tmp_path)
    entries = [DeclaredConnector(type="fake-store", schemes=(), hosts=("*.docs.example",), spec=f"{path}:fetch")]
    assert select_fetcher("https://a.docs.example/x", entries, ("*",)) is load_callable(f"{path}:fetch")


def test_by_default_the_web_connector_claims_every_host():
    entries = [DeclaredConnector(type="fake-store", schemes=(), hosts=("*.docs.example.test",), spec="json:dumps")]
    assert select_fetcher("https://public.example/page", entries) is http_fetcher
    assert select_fetcher("https://public.example/page", []) is http_fetcher


def test_a_narrowed_web_host_list_leaves_other_hosts_unsupported():
    assert select_fetcher("https://a.public.example/page", [], ("*.public.example",)) is http_fetcher
    with pytest.raises(ValueError) as excinfo:
        select_fetcher("https://other.example/page", [], ("*.public.example",))
    assert str(excinfo.value) == _unclaimed("https://other.example/page")


def test_an_empty_web_host_list_claims_no_http_host():
    with pytest.raises(ValueError) as excinfo:
        select_fetcher("https://public.example/page", [], ())
    assert str(excinfo.value) == _unclaimed("https://public.example/page")


def test_a_host_less_https_uri_is_unsupported():
    with pytest.raises(ValueError, match="unsupported item type"):
        select_fetcher("https:///page", [], ("*",))


def test_fetch_url_runs_the_selected_fetcher(tmp_path):
    path = _fetcher_file(tmp_path)
    cfg = {"connectors": [{"type": "fake-store", "hosts": ["*.test"], "fetcher": f"{path}:fetch"}]}
    item = fetch_url("https://a.test/x", cfg, str(tmp_path))
    assert item.uri == "fake://https://a.test/x"
    [part] = item.parts
    assert part.part_uri == "fake://https://a.test/x"
    assert part.file_type == "md"


def test_select_fetcher_ignores_a_scheme_only_connector_for_a_host(tmp_path):
    entries = declared_connectors({"connectors": [
        {"type": "fake-store", "schemes": ["fakestore"], "fetcher": "json:dumps"},
    ]})
    assert select_fetcher("https://a.test/x", entries) is http_fetcher


def test_fetcher_for_uri_picks_the_connector_that_owns_the_scheme(tmp_path):
    path = _fetcher_file(tmp_path)
    cfg = {"connectors": [{"type": "fake-store", "schemes": ["FakeStore"], "fetcher": f"{path}:fetch"}]}
    assert fetcher_for_uri("fakestore://drive/item", cfg) is load_callable(f"{path}:fetch")


def test_a_scheme_no_connector_owns_is_unsupported():
    cfg = {"connectors": [{"type": "fake-store", "schemes": ["fakestore"], "fetcher": "json:dumps"}]}
    with pytest.raises(ValueError) as excinfo:
        fetcher_for_uri("ftp://x/y", cfg)
    assert str(excinfo.value) == _unclaimed("ftp://x/y")
    with pytest.raises(ValueError) as excinfo:
        fetcher_for_uri("fakestore://x/y", {})
    assert str(excinfo.value) == _unclaimed("fakestore://x/y")


def test_a_derived_composite_is_claimed_by_its_connector_type_without_a_listed_scheme(tmp_path):
    # D102: a connector owns <type>+http, <type>+https and <type>+file from its type, so a connector that lists no
    # scheme still claims them.
    path = _fetcher_file(tmp_path)
    cfg = {"connectors": [{"type": "examplemail", "fetcher": f"{path}:fetch"}]}
    assert fetcher_for_uri("examplemail+https://mail.example.test/item", cfg) is load_callable(f"{path}:fetch")
    assert claim_connector_type("examplemail+file:///store/item.eml", cfg) == "examplemail"
    assert declared_connector_for_uri("examplemail+https://mail.example.test/item", cfg).type == "examplemail"
    # Another connector's composite is not claimed by it: the connector part names the owner.
    with pytest.raises(ValueError) as excinfo:
        fetcher_for_uri("other-mail+https://mail.example.test/item", cfg)
    assert str(excinfo.value) == _unclaimed("other-mail+https://mail.example.test/item")


def test_fetcher_for_uri_gives_http_urls_the_host_selection(tmp_path):
    path = _fetcher_file(tmp_path)
    cfg = {"connectors": [{"type": "fake-store", "hosts": ["*.docs.test"], "fetcher": f"{path}:fetch"}]}
    assert fetcher_for_uri("https://a.docs.test/x", cfg) is load_callable(f"{path}:fetch")
    assert fetcher_for_uri("https://public.example/x", cfg) is http_fetcher


def test_fetcher_for_uri_reads_the_web_hosts_of_the_configuration():
    cfg = {"web_connector": {"hosts": ["*.public.example"]}}
    assert fetcher_for_uri("https://a.public.example/x", cfg) is http_fetcher
    with pytest.raises(ValueError) as excinfo:
        fetcher_for_uri("https://other.example/x", cfg)
    assert str(excinfo.value) == _unclaimed("https://other.example/x")


def test_an_empty_web_hosts_list_leaves_every_http_host_unsupported():
    cfg = {"web_connector": {"hosts": []}}
    with pytest.raises(ValueError) as excinfo:
        fetcher_for_uri("https://public.example/x", cfg)
    assert str(excinfo.value) == _unclaimed("https://public.example/x")


def test_a_declared_connector_still_claims_its_host_when_the_web_hosts_are_empty(tmp_path):
    path = _fetcher_file(tmp_path)
    cfg = {
        "connectors": [{"type": "fake-store", "hosts": ["*.docs.test"], "fetcher": f"{path}:fetch"}],
        "web_connector": {"hosts": []},
    }
    assert fetcher_for_uri("https://a.docs.test/x", cfg) is load_callable(f"{path}:fetch")


def test_an_excluded_host_is_unsupported_under_the_default_hosts():
    with pytest.raises(ValueError) as excinfo:
        select_fetcher("https://video.example.test/x", [], DEFAULT_WEB_HOSTS, ("video.example.test",))
    assert str(excinfo.value) == _unclaimed("https://video.example.test/x")


def test_an_excluded_host_is_unsupported_under_an_explicit_glob_that_matches_it():
    with pytest.raises(ValueError) as excinfo:
        select_fetcher("https://a.public.example.test/x", [], ("*.public.example.test",), ("*.public.example.test",))
    assert str(excinfo.value) == _unclaimed("https://a.public.example.test/x")


def test_a_non_excluded_host_still_goes_to_the_http_fetcher():
    assert select_fetcher("https://b.public.example.test/x", [], ("*",), ("a.public.example.test",)) is http_fetcher


def test_a_declared_connector_still_claims_an_excluded_host(tmp_path):
    path = _fetcher_file(tmp_path)
    entries = [DeclaredConnector(type="fake-store", schemes=(), hosts=("*.video.example.test",), spec=f"{path}:fetch")]
    assert select_fetcher("https://www.video.example.test/x", entries, ("*",), ("*.video.example.test",)) is (
        load_callable(f"{path}:fetch")
    )


def test_fetcher_for_uri_honours_the_excluded_hosts_of_the_configuration():
    cfg = {"web_connector": {"exclude_hosts": ["video.example.test"]}}
    assert fetcher_for_uri("https://ok.example.test/x", cfg) is http_fetcher
    with pytest.raises(ValueError) as excinfo:
        fetcher_for_uri("https://video.example.test/x", cfg)
    assert str(excinfo.value) == _unclaimed("https://video.example.test/x")


# ---------------------------------------------------------------------------
# http_fetcher, through httpx.MockTransport
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_http(monkeypatch):
    """Route capture.fetch_item through an httpx.MockTransport that answers with handler(request)."""
    real = capture.fetch_item

    def install(handler):
        transport = httpx.MockTransport(handler)
        monkeypatch.setattr(
            capture, "fetch_item",
            lambda url, **kwargs: real(url, transport=transport, **kwargs),
        )

    return install


def test_http_fetcher_asks_only_for_the_encodings_the_stdlib_decodes(mock_http, tmp_path):
    seen = {}

    def handler(request):
        seen["accept-encoding"] = request.headers["accept-encoding"]
        return httpx.Response(200, headers={"content-type": "text/markdown"}, content=b"# Plan\n")

    mock_http(handler)
    http_fetcher("https://public.example/plan.md", str(tmp_path))
    assert seen["accept-encoding"] == "gzip, deflate"


def test_http_fetcher_writes_text_as_one_markdown_part(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "text/markdown"}, content=b"# Plan\n\nbody\n",
    ))
    parts = http_fetcher("https://public.example/plan.md", str(tmp_path)).parts
    assert parts == [Part(
        path=str(tmp_path / "target.md"), file_type="md", part_uri="https://public.example/plan.md", title="plan.md",
    )]
    assert (tmp_path / "target.md").read_bytes() == b"# Plan\n\nbody\n"


def test_http_fetcher_writes_a_pdf_as_a_pdf_part(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "application/pdf"}, content=b"%PDF-1.4 body",
    ))
    [part] = http_fetcher("https://public.example/report.pdf", str(tmp_path)).parts
    assert part.file_type == "pdf"
    assert part.path == str(tmp_path / "target.pdf")
    assert (tmp_path / "target.pdf").read_bytes() == b"%PDF-1.4 body"
    assert part.part_uri == "https://public.example/report.pdf"


def test_the_content_type_decides_the_type_and_the_pdf_suffix_is_only_a_fallback(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "application/pdf"}, content=b"%PDF-1.4 body",
    ))
    [part] = http_fetcher("https://public.example/report.md", str(tmp_path)).parts
    assert part.file_type == "pdf"


def test_a_pdf_suffix_with_a_generic_type_is_a_pdf_when_the_body_is_one(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "application/octet-stream"}, content=b"%PDF-1.7 body",
    ))
    [part] = http_fetcher("https://public.example/download.pdf", str(tmp_path)).parts
    assert part.file_type == "pdf"


def test_a_pdf_suffix_with_a_generic_type_and_no_pdf_body_is_permanently_refused(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "application/octet-stream"}, content=b"<html>sign in</html>",
    ))
    with pytest.raises(capture.CaptureError, match="is not a PDF") as excinfo:
        http_fetcher("https://public.example/download.pdf", str(tmp_path))
    assert not isinstance(excinfo.value, FetchTransientError)


def test_a_missing_content_type_without_a_pdf_suffix_is_an_unsupported_item_type(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(200, content=b"# Plan\n"))
    with pytest.raises(capture.UnsupportedTypeError) as excinfo:
        http_fetcher("https://public.example/plan", str(tmp_path))
    assert str(excinfo.value) == "unsupported item type: none (https://public.example/plan)"


@pytest.mark.parametrize("status", [429, 500, 502, 503])
def test_http_fetcher_classes_throttling_and_server_errors_as_transient(mock_http, tmp_path, status):
    mock_http(lambda request: httpx.Response(status, content=b"busy"))
    with pytest.raises(FetchTransientError):
        http_fetcher("https://public.example/x.md", str(tmp_path))


def test_http_fetcher_classes_another_client_error_as_permanent_capture_error(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(400, content=b"bad request"))
    with pytest.raises(capture.CaptureError) as excinfo:
        http_fetcher("https://public.example/x.md", str(tmp_path))
    assert excinfo.value.status == 400
    assert not isinstance(excinfo.value, FetchTransientError)
    assert not isinstance(excinfo.value, (ItemGone, ItemAccessDenied))


@pytest.mark.parametrize("status", [404, 410])
def test_http_fetcher_classes_a_gone_target_as_item_gone(mock_http, tmp_path, status):
    mock_http(lambda request: httpx.Response(status, content=b"gone"))
    with pytest.raises(ItemGone, match=f"answered HTTP {status}"):
        http_fetcher("https://public.example/x.md", str(tmp_path))


@pytest.mark.parametrize("status", [401, 403])
def test_http_fetcher_classes_a_refused_target_as_item_access_denied(mock_http, tmp_path, status):
    mock_http(lambda request: httpx.Response(status, content=b"no"))
    with pytest.raises(ItemAccessDenied, match=f"answered HTTP {status}"):
        http_fetcher("https://public.example/x.md", str(tmp_path))


def test_http_fetcher_classes_a_host_that_does_not_exist_as_item_gone(mock_http, tmp_path):
    def handler(request):
        cause = socket.gaierror(socket.EAI_NONAME, "no such host")
        raise httpx.ConnectError("no such host", request=request) from cause

    mock_http(handler)
    with pytest.raises(ItemGone, match="could not fetch"):
        http_fetcher("https://public.example/x.md", str(tmp_path))


def test_http_fetcher_classes_a_temporary_resolver_failure_as_transient(mock_http, tmp_path):
    def handler(request):
        raise httpx.ConnectError("try again", request=request) from socket.gaierror(socket.EAI_AGAIN, "try again")

    mock_http(handler)
    with pytest.raises(FetchTransientError):
        http_fetcher("https://public.example/x.md", str(tmp_path))


def test_http_fetcher_classes_a_dropped_connection_as_transient(mock_http, tmp_path):
    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    mock_http(handler)
    with pytest.raises(FetchTransientError):
        http_fetcher("https://public.example/x.md", str(tmp_path))


def test_is_nxdomain_is_true_for_a_no_such_host_anywhere_in_the_cause_chain():
    cause = socket.gaierror(socket.EAI_NONAME, "x")
    outer = httpx.ConnectError("no such host")
    outer.__cause__ = cause
    assert capture.is_nxdomain(outer)
    assert capture.is_nxdomain(cause)


def test_is_nxdomain_follows_the_context_chain_too():
    outer = RuntimeError("wrapped")
    outer.__context__ = socket.gaierror(socket.EAI_NONAME, "x")
    assert capture.is_nxdomain(outer)


def test_is_nxdomain_is_false_for_a_temporary_resolver_failure():
    outer = httpx.ConnectError("try again")
    outer.__cause__ = socket.gaierror(socket.EAI_AGAIN, "x")
    assert not capture.is_nxdomain(outer)


def test_is_nxdomain_is_false_for_a_refused_connection_and_for_no_cause():
    assert not capture.is_nxdomain(httpx.ConnectError("refused", request=None))
    assert not capture.is_nxdomain(ConnectionRefusedError("refused"))


def test_is_nxdomain_terminates_on_a_cycle_in_the_chain():
    first = RuntimeError("a")
    second = RuntimeError("b")
    first.__cause__ = second
    second.__cause__ = first
    assert not capture.is_nxdomain(first)


@pytest.mark.parametrize(("content_type", "url"), [
    ("image/gif", "https://public.example/x.gif"),
    ("text/x-python", "https://public.example/x.py"),
    ("application/zip", "https://public.example/archive.zip"),
    ("application/octet-stream", "https://public.example/program.exe"),
])
def test_an_unlisted_type_is_refused_by_name_permanently_and_nothing_is_written(
    mock_http, tmp_path, content_type, url,
):
    mock_http(lambda request: httpx.Response(200, headers={"content-type": content_type}, content=b"bytes"))
    with pytest.raises(capture.UnsupportedTypeError) as excinfo:
        http_fetcher(url, str(tmp_path))
    assert str(excinfo.value) == f"unsupported item type: {content_type} ({url})"
    assert not isinstance(excinfo.value, FetchTransientError)
    assert not any(path.name.startswith("target.") for path in tmp_path.iterdir())


@pytest.mark.parametrize(("media_type", "file_type"), [
    ("application/pdf", "pdf"),
    ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
    ("application/vnd.openxmlformats-officedocument.presentationml.presentation", "pptx"),
    ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    ("image/png", "png"),
    ("image/jpeg", "jpg"),
    ("text/html", "html"),
    ("application/xhtml+xml", "html"),
    ("text/plain", "txt"),
    ("text/markdown", "md"),
    ("text/csv", "csv"),
    ("application/json", "json"),
    ("application/yaml", "yaml"),
    ("text/xml", "xml"),
    ("application/x-ipynb+json", "ipynb"),
])
def test_the_server_media_type_gives_the_file_type_and_the_bytes_are_kept(mock_http, tmp_path, media_type, file_type):
    body = b"%PDF-1.4 body" if file_type == "pdf" else b"<p>raw bytes</p>"
    mock_http(lambda request: httpx.Response(200, headers={"content-type": media_type}, content=body))
    [part] = http_fetcher("https://public.example/item", str(tmp_path)).parts
    assert part.file_type == file_type
    assert part.path == str(tmp_path / f"target.{file_type}")
    assert (tmp_path / f"target.{file_type}").read_bytes() == body


def test_the_media_type_parameters_are_ignored(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(200, headers={"content-type": "Text/CSV; charset=utf-8"}, content=b"a\n"))
    [part] = http_fetcher("https://public.example/table", str(tmp_path)).parts
    assert part.file_type == "csv"


def test_html_stays_html_and_its_title_is_the_html_title(mock_http, tmp_path):
    page = b"<html><head><title>Quarterly plan</title></head><body><p>text</p></body></html>"
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "text/html; charset=utf-8"}, content=page,
    ))
    [part] = http_fetcher("https://public.example/page", str(tmp_path)).parts
    assert part.file_type == "html"
    assert part.title == "Quarterly plan"
    assert (tmp_path / "target.html").read_bytes() == page


def test_a_part_without_a_title_takes_the_last_url_segment_decoded(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(200, headers={"content-type": "text/csv"}, content=b"a\n"))
    [part] = http_fetcher("https://public.example/reports/Q3%20sales.csv", str(tmp_path)).parts
    assert part.title == "Q3 sales.csv"


def test_a_url_with_no_path_segment_has_no_title(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(200, headers={"content-type": "text/csv"}, content=b"a\n"))
    [part] = http_fetcher("https://public.example/", str(tmp_path)).parts
    assert part.title is None


@pytest.mark.parametrize(("content_type", "url", "file_type"), [
    ("application/octet-stream", "https://public.example/deck.pptx", "pptx"),
    ("binary/octet-stream", "https://public.example/data.CSV", "csv"),
    (None, "https://public.example/picture.png", "png"),
    ("application/octet-stream", "https://public.example/notes.yml", "yml"),
])
def test_a_missing_or_generic_media_type_falls_back_to_the_extension(
    mock_http, tmp_path, content_type, url, file_type,
):
    headers = {} if content_type is None else {"content-type": content_type}
    mock_http(lambda request: httpx.Response(200, headers=headers, content=b"bytes"))
    [part] = http_fetcher(url, str(tmp_path)).parts
    assert part.file_type == file_type


def test_a_declared_media_type_beats_the_extension(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(200, headers={"content-type": "text/html"}, content=b"<html></html>"))
    [part] = http_fetcher("https://public.example/report.pdf", str(tmp_path)).parts
    assert part.file_type == "html"


def test_a_declared_pdf_whose_body_is_not_a_pdf_is_permanently_refused(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"<html>"))
    with pytest.raises(capture.CaptureError, match="is not a PDF") as excinfo:
        http_fetcher("https://public.example/report", str(tmp_path))
    assert not isinstance(excinfo.value, FetchTransientError)


def test_fetch_item_returns_the_raw_bytes_and_the_media_type_without_parameters(mock_http):
    mock_http(lambda request: httpx.Response(
        200, headers={"content-type": "Text/HTML; charset=utf-8"}, content=b"<title>T</title><p>x</p>",
    ))
    assert capture.fetch_item("https://public.example/page") == {
        "file_type": "html",
        "media_type": "text/html",
        "content": b"<title>T</title><p>x</p>",
        "title": "T",
        "final_url": "https://public.example/page",
        "modified_at": None,
        "version": None,
    }


def test_fetch_item_refuses_an_unlisted_type_by_name():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, headers={"content-type": "image/gif"}, content=b"GIF89a"),
    )
    with pytest.raises(capture.UnsupportedTypeError) as excinfo:
        capture.fetch_item("https://public.example/x.gif", transport=transport)
    assert str(excinfo.value) == "unsupported item type: image/gif (https://public.example/x.gif)"


def test_the_type_table_covers_exactly_the_types_the_url_parser_takes():
    from ragnart import ingest

    media = set(capture.MEDIA_TYPE_FILE_TYPES.values())
    extension = set(capture.EXTENSION_FILE_TYPES.values())
    assert media <= ingest._URL_TARGET_TYPES
    assert extension <= ingest._URL_TARGET_TYPES
    assert media | extension == ingest._URL_TARGET_TYPES


def test_the_table_keys_are_lowercase_media_types_and_extensions_without_a_parameter():
    assert all(key == key.lower() and ";" not in key for key in capture.MEDIA_TYPE_FILE_TYPES)
    assert all(key == key.lower() and "." not in key for key in capture.EXTENSION_FILE_TYPES)
    assert capture.GENERIC_MEDIA_TYPES.isdisjoint(capture.MEDIA_TYPE_FILE_TYPES)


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


def test_the_web_item_is_keyed_by_the_requested_url_not_by_a_redirect_target(mock_http, tmp_path):
    """The item's URI is the URL asked for: a redirect does not move the key a registry holds the item under."""

    def handler(request):
        if request.url.path == "/old":
            return httpx.Response(301, headers={"location": "https://public.example/new"})
        return httpx.Response(200, headers={"content-type": "text/markdown"}, content=b"# Moved\n")

    mock_http(handler)
    item = http_fetcher("https://public.example/old", str(tmp_path))
    assert isinstance(item, FetchedItem)
    assert item.uri == "https://public.example/old"
    assert [part.part_uri for part in item.parts] == ["https://public.example/old"]


def test_a_fetcher_result_that_is_not_a_fetched_item_breaks_the_contract():
    with pytest.raises(ValueError, match="did not return a FetchedItem"):
        url_fetch.check_fetched([], "fake://x")


def test_a_fetched_item_without_a_uri_is_refused():
    with pytest.raises(ValueError, match="without a URI"):
        url_fetch.check_fetched(FetchedItem(uri="", parts=[]), "fake://x")


def test_the_declared_claimant_is_the_connector_fetcher_for_uri_would_choose():
    cfg = {"connectors": [
        {"type": "hosts-only", "hosts": ["*.test"], "fetcher": "json:dumps"},
        {"type": "fake-store", "schemes": ["fakestore"], "fetcher": "json:dumps"},
    ]}
    assert url_fetch.declared_connector_for_uri("https://a.test/x", cfg).type == "hosts-only"
    assert url_fetch.declared_connector_for_uri("fakestore://a/1", cfg).type == "fake-store"
    assert url_fetch.declared_connector_for_uri("https://public.example/x", cfg) is None


def test_http_fetcher_passes_the_target_time_and_version_on_the_item(mock_http, tmp_path):
    mock_http(lambda request: httpx.Response(
        200, headers={
            "content-type": "text/markdown",
            "last-modified": "Wed, 21 Oct 2015 07:28:00 GMT",
            "etag": '"v7"',
        }, content=b"# Plan\n",
    ))
    item = http_fetcher("https://public.example/plan.md", str(tmp_path))
    assert item.modified_at == "2015-10-21T07:28:00+00:00"
    assert item.version == '"v7"'


def test_a_fetched_item_without_a_target_time_or_version_has_none():
    item = FetchedItem(uri="x://a", parts=[])
    assert item.modified_at is None
    assert item.version is None


def test_check_fetched_refuses_a_target_time_or_version_that_is_not_a_string(tmp_path):
    with pytest.raises(ValueError, match="modified_at"):
        url_fetch.check_fetched(FetchedItem(uri="x://a", parts=[], modified_at=1700000000), "x://a")
    with pytest.raises(ValueError, match="version"):
        url_fetch.check_fetched(FetchedItem(uri="x://a", parts=[], version=3), "x://a")


def test_check_fetched_accepts_a_target_time_and_version_as_strings():
    item = FetchedItem(uri="x://a", parts=[], modified_at="2026-01-01T00:00:00+00:00", version="v1")
    assert url_fetch.check_fetched(item, "x://a") is item


# ---------------------------------------------------------------------------
# D93: claim_connector_type names the connector without loading it; capabilities do not break the fetcher lookups.
# ---------------------------------------------------------------------------


def test_claim_connector_type_names_a_declared_connector_by_host_without_loading_it():
    cfg = {"connectors": [{"type": "fake-store", "hosts": ["*.docs.example.test"], "fetcher": "/no/such/file.py:fetch"}]}
    assert claim_connector_type("https://a.docs.example.test/x", cfg) == "fake-store"


def test_claim_connector_type_names_a_declared_connector_by_scheme():
    cfg = {"connectors": [{"type": "fake-store", "schemes": ["fakestore"], "fetcher": "/no/such/file.py:fetch"}]}
    assert claim_connector_type("fakestore://drive/item", cfg) == "fake-store"


def test_claim_connector_type_is_web_by_default_for_an_http_host():
    assert claim_connector_type("https://public.example.test/page", {}) == "web"
    assert claim_connector_type("http://public.example.test/page", {}) == "web"


def test_claim_connector_type_respects_web_hosts_and_exclusions():
    cfg = {"web_connector": {"hosts": ["*.example.test"], "exclude_hosts": ["video.example.test"]}}
    assert claim_connector_type("https://a.example.test/page", cfg) == "web"
    assert claim_connector_type("https://video.example.test/page", cfg) is None
    assert claim_connector_type("https://public.example.org/page", cfg) is None


def test_claim_connector_type_gives_none_for_an_unclaimed_scheme_or_hostless_uri():
    assert claim_connector_type("ftp://x/y", {}) is None
    assert claim_connector_type("fakestore://x/y", {}) is None
    assert claim_connector_type("https:///path", {}) is None


def test_claim_connector_type_prefers_a_declared_connector_over_the_web():
    cfg = {"connectors": [{"type": "fake-store", "hosts": ["*.docs.example.test"], "fetcher": "/no/such/file.py:fetch"}]}
    assert claim_connector_type("https://a.docs.example.test/x", cfg) == "fake-store"


def test_a_declared_connector_with_capabilities_does_not_break_the_fetcher_lookups(tmp_path):
    path = _fetcher_file(tmp_path)
    cfg = {
        "connectors": [
            {
                "type": "fake-store",
                "schemes": ["fakestore"],
                "fetcher": f"{path}:fetch",
                "capabilities": [
                    {"operation": "read", "types": ["pdf"], "provider": {"cli": "example-tool"}},
                ],
            }
        ]
    }
    assert fetcher_for_uri("fakestore://drive/item", cfg) is load_callable(f"{path}:fetch")
    assert declared_connector_for_uri("fakestore://drive/item", cfg).capabilities[0].operation == "read"
    assert claim_connector_type("fakestore://drive/item", cfg) == "fake-store"


# ---------------------------------------------------------------------------
# The built-in file connector (D100): a bare file:// URI, copied as bytes.
# ---------------------------------------------------------------------------


def _file_uri(path) -> str:
    return path.as_uri()


def test_file_fetcher_copies_the_file_bytes_as_one_part(tmp_path):
    source = tmp_path / "notes" / "a report.pdf"
    source.parent.mkdir()
    source.write_bytes(b"%PDF-1.4 body")
    dest = tmp_path / "dest"
    dest.mkdir()
    item = file_fetcher(_file_uri(source), str(dest))
    assert item.uri == _file_uri(source)
    assert len(item.parts) == 1
    part = item.parts[0]
    assert part.file_type == "pdf"
    assert part.part_uri == _file_uri(source)
    assert part.title == "a report.pdf"
    assert (dest / "target.pdf").read_bytes() == b"%PDF-1.4 body"
    assert item.modified_at is not None and item.modified_at.endswith("+00:00")
    assert item.version is None


def test_file_fetcher_says_a_missing_or_broken_file_is_gone(tmp_path):
    with pytest.raises(ItemGone):
        file_fetcher(_file_uri(tmp_path / "absent.pdf"), str(tmp_path))
    link = tmp_path / "link.pdf"
    link.symlink_to(tmp_path / "target-gone.pdf")
    with pytest.raises(ItemGone):
        file_fetcher(_file_uri(link), str(tmp_path))


def test_file_fetcher_says_an_unreadable_file_is_access_denied(tmp_path, monkeypatch):
    source = tmp_path / "locked.txt"
    source.write_text("x")

    def refuse(self, *args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr(url_fetch.shutil, "copyfile", refuse)
    with pytest.raises(ItemAccessDenied):
        file_fetcher(_file_uri(source), str(tmp_path))


def test_file_fetcher_refuses_a_folder_a_suffixless_file_and_a_host(tmp_path):
    folder = tmp_path / "folder.d"
    folder.mkdir()
    with pytest.raises(ValueError, match="folder"):
        file_fetcher(_file_uri(folder), str(tmp_path))
    bare = tmp_path / "README"
    bare.write_text("x")
    with pytest.raises(ValueError, match="suffix"):
        file_fetcher(_file_uri(bare), str(tmp_path))
    with pytest.raises(ValueError, match="no connector claims"):
        file_fetcher(f"file://host{tmp_path}/a.pdf", str(tmp_path))


def test_file_fetcher_refuses_a_file_over_the_fetch_byte_cap_before_reading_it(tmp_path, monkeypatch):
    source = tmp_path / "big.pdf"
    source.write_bytes(b"0123456789")
    monkeypatch.setattr(url_fetch, "DEFAULT_FETCH_MAX_TOTAL_BYTES", 4)
    with pytest.raises(ItemTooLarge):
        file_fetcher(_file_uri(source), str(tmp_path))


def test_the_file_connector_claims_only_bare_file_uris(tmp_path):
    assert claim_connector_type("file:///abs/a.pdf", {}) == "file"
    assert claim_connector_type("file://localhost/abs/a.pdf", {}) == "file"
    assert claim_connector_type("file://host/abs/a.pdf", {}) is None
    assert fetcher_for_uri("file:///abs/a.pdf", {}) is file_fetcher
    with pytest.raises(ValueError, match="no connector claims"):
        fetcher_for_uri("file://host/abs/a.pdf", {})


def test_a_declared_connector_may_not_claim_the_file_scheme():
    from ragnart.connector_decl import DeclarationError

    cfg = {"connectors": [{"type": "fake-store", "schemes": ["file"], "fetcher": "/no/such/file.py:fetch"}]}
    with pytest.raises(DeclarationError, match="built-in file connector"):
        declared_connectors(cfg)
