"""
`ragnart observe <path> --modified-at T [--version V]`: the printed line, the refusals (exit 1, `ragnart: refused:`), and
exit 75 when another commit holds the lock. The notebook comes from notebook_fakes; no network is used.
"""

from __future__ import annotations

import multiprocessing
import time

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import cli, lock, notebook
from ragnart.notebook import commit_lock_path, read_index


@pytest.fixture
def nb(tmp_path, monkeypatch):
    notebook_obj = make_notebook(tmp_path, monkeypatch)
    notebook_obj.config["external_origins"] = {"schemes": ["mail"]}
    source = write_text(notebook_obj.downloads / "memo.md", "memo\n")
    notebook.add(
        [str(source)], notebook_obj.root, notebook_obj.registry, notebook_obj.config,
        origin="mail://box/msg-1", title="Memo", accessed_at="2026-12-10T09:00:00+00:00",
    )
    write_text(notebook_obj.root / "drafts" / "remote.url", "[InternetShortcut]\nURL=https://public.example/doc\n")
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: notebook_obj.config)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(notebook_obj.root))
    return notebook_obj


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _holder_child(lock_path: str, ready) -> None:
    lock.acquire_or_exit(lock_path)
    ready.set()
    time.sleep(30)


def test_observe_prints_the_resource_line_and_exits_0(nb, capsys):
    code, out, err = _run(
        capsys, "observe", "resources/memo.md", "--modified-at", "2026-12-13T09:30:00+01:00", "--version", '"v3"',
    )
    assert code == 0
    assert out == "observed resources/memo.md (Resource-1): target modified 2026-12-13T08:30:00+00:00\n"
    assert err == ""
    item = next(i for i in read_index(nb.root)["items"] if i["path"] == "resources/memo.md")
    assert item["target_version"] == '"v3"'


def test_observe_of_a_remote_draft_prints_the_draft_line_and_records_it(nb, capsys):
    code, out, _err = _run(capsys, "observe", "drafts/remote.url", "--modified-at", "2026-12-13T08:30:00+00:00")
    assert code == 0
    assert out == "observed drafts/remote.url (draft): target modified 2026-12-13T08:30:00+00:00\n"
    assert read_index(nb.root)["drafts"]["drafts/remote.url"]["target_version"] is None


def test_a_time_without_a_utc_offset_is_refused_and_nothing_is_written(nb, capsys):
    before = read_index(nb.root)
    code, out, err = _run(capsys, "observe", "resources/memo.md", "--modified-at", "2026-12-13T08:30:00")
    assert code == 1
    assert out == ""
    assert err.startswith(
        "ragnart: refused: --modified-at '2026-12-13T08:30:00' is not an ISO-8601 time with a UTC offset"
    )
    assert read_index(nb.root) == before


def test_a_local_draft_is_refused_with_the_refused_prefix(nb, capsys):
    write_text(nb.root / "drafts" / "notes.md", "draft\n")
    code, _out, err = _run(capsys, "observe", "drafts/notes.md", "--modified-at", "2026-12-13T08:30:00+00:00")
    assert code == 1
    assert err.startswith("ragnart: refused: drafts/notes.md is a local draft")


def test_a_path_that_is_neither_a_resource_nor_a_draft_is_refused(nb, capsys):
    code, _out, err = _run(capsys, "observe", "inbox/nothing.md", "--modified-at", "2026-12-13T08:30:00+00:00")
    assert code == 1
    assert err.startswith("ragnart: refused: ")


def test_observe_exits_75_when_another_commit_holds_the_lock(nb, capsys):
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    child = ctx.Process(target=_holder_child, args=(commit_lock_path(nb.root), ready))
    child.start()
    try:
        assert ready.wait(timeout=10)
        with pytest.raises(SystemExit) as refused:
            cli.main(["observe", "resources/memo.md", "--modified-at", "2026-12-13T08:30:00+00:00"])
        assert refused.value.code == 75
    finally:
        child.terminate()
        child.join(timeout=10)
