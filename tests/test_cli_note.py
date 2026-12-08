"""
Tests for `ragnart note <file|->`: the input (a Markdown or plain text file, or standard input), its limits, the printed
rows (as add prints them) and the exit codes. The notebook and its fake registry come from notebook_fakes.
"""

from __future__ import annotations

import io
from types import SimpleNamespace

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import cli, notebook


@pytest.fixture
def nb(tmp_path, monkeypatch):
    notebook_obj = make_notebook(tmp_path, monkeypatch)
    write_text(notebook_obj.root / "resources" / "notes.md", "notes\n")
    notebook.commit(notebook_obj.root, notebook_obj.registry, notebook_obj.config)
    monkeypatch.setattr(cli, "load_config", lambda *args: notebook_obj.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: notebook_obj.registry)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(notebook_obj.root))
    return notebook_obj


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _stdin(monkeypatch, data: bytes) -> None:
    monkeypatch.setattr("sys.stdin", SimpleNamespace(buffer=io.BytesIO(data)))


def test_note_from_standard_input_prints_the_commit_rows(nb, monkeypatch, capsys):
    _stdin(monkeypatch, b"# Decision on scope\n\nMy words.\n")
    code, out, err = _run(capsys, "note", "-")
    assert code == 0, err
    assert "Resource-2" in out
    assert "resources/decision-on-scope.md" in out
    assert (nb.root / "resources" / "decision-on-scope.md").is_file()


def test_note_from_a_markdown_file(nb, capsys):
    source = write_text(nb.downloads / "from-me.md", "# From a file\n\nwords\n")
    code, out, err = _run(capsys, "note", str(source))
    assert code == 0, err
    assert "resources/from-a-file.md" in out
    assert (nb.root / "resources" / "from-a-file.md").is_file()


def test_note_from_a_file_with_another_suffix_is_refused(nb, capsys):
    source = write_text(nb.downloads / "scan.pdf", "%PDF-1.4\n")
    code, out, err = _run(capsys, "note", str(source))
    assert code == 1
    assert out == ""
    assert "ragnart: refused: " in err and "is not Markdown or plain text" in err


def test_note_over_one_mebibyte_is_refused(nb, monkeypatch, capsys):
    _stdin(monkeypatch, b"# big\n" + b"x" * (1024 * 1024))
    code, out, err = _run(capsys, "note", "-")
    assert code == 1
    assert "over the 1048576-byte limit" in err
    assert not any(p.name.startswith("big") for p in (nb.root / "resources").iterdir())


def test_note_that_is_not_utf8_is_refused(nb, monkeypatch, capsys):
    _stdin(monkeypatch, b"# bad\n\xff\xfe\n")
    code, _out, err = _run(capsys, "note", "-")
    assert code == 1
    assert "not UTF-8" in err


def test_note_already_held_prints_already_present_and_exits_0(nb, monkeypatch, capsys):
    _stdin(monkeypatch, b"notes\n")
    code, out, _err = _run(capsys, "note", "-")
    assert code == 0
    assert "already present" in out
    assert "Resource-1" in out


def test_empty_note_exits_1(nb, monkeypatch, capsys):
    _stdin(monkeypatch, b"  \n")
    code, _out, err = _run(capsys, "note", "-")
    assert code == 1
    assert "the note is empty" in err
