"""
Tests for the --token-file option of utils/rag_smoke_test.py and utils/rag_compare_endpoints.py (v0.4b, S3, A9).

With --token-file PATH, the file's content, stripped, is sent as `Authorization: Bearer <content>`. Without it, the
requests are the same as before: a plain URL, no Authorization header. The compare tool sends the header to
RAGNART's /v1/search URLs only, never to the legacy endpoint. No test uses the network: urlopen is replaced by a
recorder, and the secret is a placeholder that no message may contain.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest

UTILS_DIR = Path(__file__).resolve().parent.parent / "utils"
SECRET = "placeholder-token-0123456789abcdef"


def _load(name: str):
    """Import utils/<name>.py as a module without touching sys.path."""
    spec = importlib.util.spec_from_file_location(name, UTILS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, *exc_info) -> bool:
        return False

    def read(self) -> bytes:
        return self._body


class Recorder:
    """Stands in for urlopen: records the URL and the Authorization header of each call, and answers with no results."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None]] = []
        self.fail = False

    def __call__(self, request, timeout=None):
        if isinstance(request, urllib.request.Request):
            url, auth = request.full_url, request.get_header("Authorization")
        else:
            url, auth = request, None
        self.calls.append((url, auth))
        if self.fail:
            raise OSError("connection refused")
        return _FakeResponse(json.dumps({"results": []}).encode())


@pytest.fixture
def recorder(monkeypatch) -> Recorder:
    rec = Recorder()
    monkeypatch.setattr(urllib.request, "urlopen", rec)
    return rec


def _token_file(tmp_path: Path, content: str) -> str:
    path = tmp_path / "token"
    path.write_text(content, encoding="utf-8")
    return str(path)


def _smoke_args(**overrides):
    args = dict(query="hello", user=None, no_filter=False, top_k=5, file_type=None,
                server="http://search.invalid:8100", timeout=5, expect=None, token_file=None)
    args.update(overrides)
    return SimpleNamespace(**args)


# ---------------------------------------------------------------------------
# utils/rag_smoke_test.py
# ---------------------------------------------------------------------------

def test_smoke_without_a_token_file_sends_a_plain_url(recorder):
    smoke = _load("rag_smoke_test")

    assert smoke.phase1_retrieval(_smoke_args()) is True

    assert len(recorder.calls) == 1
    url, auth = recorder.calls[0]
    assert url.startswith("http://search.invalid:8100/v1/search?")
    assert auth is None


def test_smoke_with_a_token_file_sends_the_bearer_header_stripped(recorder, tmp_path):
    smoke = _load("rag_smoke_test")

    assert smoke.phase1_retrieval(_smoke_args(token_file=_token_file(tmp_path, SECRET + "\n"))) is True

    assert recorder.calls[0][1] == f"Bearer {SECRET}"


def test_smoke_sends_the_header_on_the_file_types_request_too(recorder, tmp_path):
    smoke = _load("rag_smoke_test")

    smoke.phase1_retrieval(_smoke_args(file_type=["claude_chat"], token_file=_token_file(tmp_path, SECRET)))

    url, auth = recorder.calls[0]
    assert "file_types=claude_chat" in url
    assert auth == f"Bearer {SECRET}"


def test_smoke_refuses_an_empty_token_file_without_a_request(recorder, tmp_path, capsys):
    smoke = _load("rag_smoke_test")

    assert smoke.phase1_retrieval(_smoke_args(token_file=_token_file(tmp_path, " \n"))) is False

    assert recorder.calls == []
    assert "the token file" in capsys.readouterr().out


def test_smoke_reports_a_missing_token_file_without_a_request(recorder, tmp_path, capsys):
    smoke = _load("rag_smoke_test")

    assert smoke.phase1_retrieval(_smoke_args(token_file=str(tmp_path / "absent"))) is False

    assert recorder.calls == []
    assert "cannot use the token file" in capsys.readouterr().out


def test_smoke_never_prints_the_token(recorder, tmp_path, capsys):
    smoke = _load("rag_smoke_test")
    path = _token_file(tmp_path, SECRET)
    recorder.fail = True

    assert smoke.phase1_retrieval(_smoke_args(token_file=path)) is False

    out = capsys.readouterr().out
    assert SECRET not in out
    assert "HTTP error" in out


def test_smoke_main_accepts_the_token_file_flag(recorder, tmp_path, monkeypatch, capsys):
    smoke = _load("rag_smoke_test")
    path = _token_file(tmp_path, SECRET)
    monkeypatch.setattr(sys, "argv", ["rag_smoke_test", "--query", "hello", "--server",
                                      "http://search.invalid:8100", "--token-file", path])

    assert smoke.main() == 0

    assert recorder.calls[0][1] == f"Bearer {SECRET}"
    assert SECRET not in capsys.readouterr().out


# ---------------------------------------------------------------------------
# utils/rag_compare_endpoints.py
# ---------------------------------------------------------------------------

OLD = "http://legacy.invalid:8000/v1/rag/search"
NEW = "http://ragnart.invalid:8100/v1/search"


def test_compare_without_a_token_sends_no_authorization_header(recorder):
    compare = _load("rag_compare_endpoints")

    row = compare.run_query(1, "hello", OLD, NEW, "owner-a", 5)

    assert row.hard_ok is True
    assert len(recorder.calls) == 6
    assert all(auth is None for _, auth in recorder.calls)


def test_compare_sends_the_token_to_ragnart_and_not_to_the_legacy_endpoint(recorder, tmp_path):
    compare = _load("rag_compare_endpoints")
    token = compare.read_token(_token_file(tmp_path, SECRET + "\n"))

    row = compare.run_query(1, "hello", OLD, NEW, "owner-a", 5, token=token)

    assert row.hard_ok is True
    for url, auth in recorder.calls:
        if url.startswith(NEW):
            assert auth == f"Bearer {SECRET}", url
        else:
            assert url.startswith(OLD)
            assert auth is None, url


def test_compare_sends_the_token_to_both_sides_when_both_are_ragnart(recorder, tmp_path):
    compare = _load("rag_compare_endpoints")
    token = compare.read_token(_token_file(tmp_path, SECRET))

    compare.run_query(1, "hello", NEW, NEW, "owner-a", 5, token=token)

    assert len(recorder.calls) == 6
    assert all(auth == f"Bearer {SECRET}" for _, auth in recorder.calls)


def test_compare_request_error_is_a_fail_and_leaks_no_token(recorder, tmp_path):
    compare = _load("rag_compare_endpoints")
    token = compare.read_token(_token_file(tmp_path, SECRET))
    recorder.fail = True

    row = compare.run_query(1, "hello", OLD, NEW, "owner-a", 5, token=token)

    assert row.hard_ok is False
    assert SECRET not in row.hard_detail


def test_compare_main_refuses_an_empty_token_file_before_any_request(recorder, tmp_path, monkeypatch, capsys):
    compare = _load("rag_compare_endpoints")
    path = _token_file(tmp_path, "\n")
    monkeypatch.setattr(sys, "argv", ["rag_compare_endpoints", "--old-url", OLD, "--new-url", NEW,
                                      "--user", "owner-a", "--queries", str(tmp_path / "queries.txt"),
                                      "--token-file", path])

    assert compare.main() == 1

    assert recorder.calls == []
    assert "the token file" in capsys.readouterr().err


def test_read_token_returns_none_without_a_path():
    compare = _load("rag_compare_endpoints")
    smoke = _load("rag_smoke_test")

    assert compare.read_token(None) is None
    assert smoke.read_token(None) is None
