"""
Tests for `ragnart capture <url>`: the printed line, the exit codes (0, 1 on a refusal or fetch error, 75 when another
commit holds the lock). The fetch is replaced by a fake, so no network is used; the notebook and its fake registry come
from notebook_fakes, and the CLI is wired to them.
"""

from __future__ import annotations

import multiprocessing
import time

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import capture, cli, lock, notebook
from ragnart.capture import CaptureError
from ragnart.notebook import commit_lock_path

URL = "https://example.test/reports/q2"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    notebook_obj = make_notebook(tmp_path, monkeypatch)
    write_text(notebook_obj.root / "resources" / "notes.md", "notes\n")
    notebook.commit(notebook_obj.root, notebook_obj.registry, notebook_obj.config)
    monkeypatch.setattr(cli, "load_config", lambda *args: notebook_obj.config)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(notebook_obj.root))
    return notebook_obj


HTML = b"<html><head><title>Q2</title></head><body><p>Sales rose.</p></body></html>"


def _fake_fetch(monkeypatch, result=None, error: Exception | None = None):
    """Make the web connector's fetch (capture.fetch_item, under http_fetcher) return `result` (or raise `error`)."""
    def fetch(url, **kwargs):
        if error is not None:
            raise error
        return {
            "file_type": "html", "media_type": "text/html", "content": HTML, "title": "Q2",
            "final_url": url, "modified_at": None, "version": None, **(result or {}),
        }

    monkeypatch.setattr(capture, "fetch_item", fetch)


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _holder_child(lock_path: str, ready) -> None:
    lock.acquire_or_exit(lock_path)
    ready.set()
    time.sleep(30)


def test_capture_prints_the_line_and_exits_0(nb, monkeypatch, capsys):
    _fake_fetch(monkeypatch)
    code, out, err = _run(capsys, "capture", URL)
    assert code == 0
    size = (nb.root / "inbox" / "example-test-reports-q2.html").stat().st_size
    assert out == f"captured {URL} -> inbox/example-test-reports-q2.html (html, {size} bytes)\n"
    assert err == ""


def test_capture_names_the_resource_that_already_holds_the_url(nb, monkeypatch, capsys):
    nb.add_resource("q2.md", "# Q2\n", page_url=URL)
    _fake_fetch(monkeypatch)
    code, out, _err = _run(capsys, "capture", URL)
    assert code == 0
    assert out.rstrip().endswith("; already a resource: Resource-2")


def test_capture_of_a_refused_scheme_exits_1_with_the_message(nb, monkeypatch, capsys):
    _fake_fetch(monkeypatch, error=AssertionError("no fetch may run for a refused scheme"))
    code, out, err = _run(capsys, "capture", "file:///etc/passwd")
    assert code == 1
    assert out == ""
    assert err.startswith("ragnart: refused: only http and https")


def test_capture_fetch_error_exits_1_with_the_message(nb, monkeypatch, capsys):
    _fake_fetch(monkeypatch, error=CaptureError(f"{URL} answered HTTP 503; nothing was captured"))
    code, _out, err = _run(capsys, "capture", URL)
    assert code == 1
    assert "ragnart: refused: " in err and "HTTP 503" in err


def test_capture_outside_a_notebook_exits_1(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(tmp_path))
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    code, _out, err = _run(capsys, "capture", URL)
    assert code == 1
    assert "ragnart: refused:" in err


def test_capture_exits_75_when_another_commit_holds_the_lock(nb, monkeypatch):
    _fake_fetch(monkeypatch)
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    child = ctx.Process(target=_holder_child, args=(commit_lock_path(nb.root), ready))
    child.start()
    try:
        assert ready.wait(timeout=10)
        with pytest.raises(SystemExit) as refused:
            cli.main(["capture", URL])
        assert refused.value.code == 75
    finally:
        child.terminate()
        child.join(timeout=10)
    assert not (nb.root / "inbox" / "example-test-reports-q2.html").exists()
