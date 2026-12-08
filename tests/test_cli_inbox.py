"""
Tests for the inbox commands:`ragnart drop`, `ragnart gc`, `ragnart ls-files --others` inside a notebook, and the
inbox line of `ragnart status`. The notebook and its fake registry come from notebook_fakes; the CLI is wired to them.
"""

from __future__ import annotations

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import cli, inbox
from ragnart.notebook import commit, page_origin


@pytest.fixture
def nb(tmp_path, monkeypatch):
    """A committed notebook with one resource, the CLI wired to its fake registry and run from its folder."""
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    commit(notebook.root, notebook.registry, notebook.config)
    monkeypatch.setattr(cli, "load_config", lambda *args: notebook.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: notebook.registry)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(notebook.root))
    return notebook


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _inbox_item(nb, name: str, text: str = "captured\n", *, origin=None, captured_at: str | None = None) -> None:
    write_text(nb.root / "inbox" / name, text)
    if origin is not None or captured_at is not None:
        inbox.write_sidecar(
            inbox.inbox_sidecar_path(nb.root, name),
            inbox.new_inbox_sidecar(f"inbox/{name}", origin, None, captured_at or "2026-12-01T10:00:00+00:00"),
        )


def test_drop_an_inbox_item_prints_the_move_and_exits_0(nb, capsys):
    _inbox_item(nb, "x.md")

    code, out, err = _run(capsys, "drop", "inbox/x.md")

    assert code == 0
    assert out == "dropped inbox/x.md -> .ragnart/dropped/x.md\n"
    assert err == ""
    assert (nb.root / ".ragnart" / "dropped" / "x.md").exists()


def test_drop_a_resource_prints_its_label_and_the_commit_lines_and_exits_0(nb, capsys):
    code, out, _err = _run(capsys, "drop", "resources/notes.md")

    lines = out.splitlines()
    assert code == 0
    assert lines[0] == "dropped resources/notes.md -> .ragnart/dropped/notes.md (Resource-1)"
    assert "-  removed  resources/notes.md" in lines
    assert lines[-1].startswith("commit ACME-Q2: indexed 0")


def test_drop_of_a_missing_item_is_refused_with_exit_1(nb, capsys):
    code, out, err = _run(capsys, "drop", "inbox/none.md")

    assert code == 1
    assert out == ""
    assert err.startswith("ragnart: refused: ")


def test_gc_prints_the_counts_and_exits_0(nb, capsys):
    _inbox_item(nb, "ancient.md", captured_at="2000-01-01T00:00:00+00:00")

    code, out, err = _run(capsys, "gc")

    assert code == 0
    assert out == "gc: removed 1 inbox item(s) and 0 dropped item(s)\n"
    assert err == ""
    assert not (nb.root / "inbox" / "ancient.md").exists()


def test_ls_files_others_inside_a_notebook_lists_the_inbox_with_origin_and_expiry(nb, capsys):
    url = "https://example.test/report"
    _inbox_item(nb, "report.md", origin=page_origin(url, "2026-12-01T10:00:00+00:00"),
                captured_at="2026-12-01T10:00:00+00:00")
    _inbox_item(nb, "bare.md", captured_at="2026-12-02T10:00:00+00:00")

    code, out, _err = _run(capsys, "ls-files", "--others")

    assert code == 0
    assert out == f"bare.md\t\t2027-01-01\nreport.md\t{url}\t2026-12-31\n"


def test_ls_files_others_inside_a_notebook_with_an_empty_inbox_prints_nothing(nb, capsys):
    code, out, _err = _run(capsys, "ls-files", "--others")

    assert code == 0
    assert out == ""


def test_status_shows_the_inbox_count_when_there_are_items(nb, capsys):
    _inbox_item(nb, "one.md")
    _inbox_item(nb, "two.md")

    code, out, _err = _run(capsys, "status")

    assert code == 0
    assert "inbox: 2 item(s)" in out.splitlines()
