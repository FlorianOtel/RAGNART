"""
CLI-level tests of `ragnart add --origin` (CF6, and the CF6 fix for a file already present).

Each refusal is printed exactly once, as `ragnart: refused: <text>` on stderr, with exit EXIT_NOTEBOOK_REFUSED. The
texts are the ones docs/RAGNART-workflows.md §2.6 and skills/ragnart/SKILL.md quote. The outcome lines of an origin
recorded on a file already present, and of the same origin added again, are printed on stdout with exit 0. The
notebook is a FakeRegistry notebook (notebook_fakes) and the configuration is a dict, so no ragnart.yaml and no live
registry are read. Placeholders only.
"""

from __future__ import annotations

import json

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart import cli
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import provenance_path

URI = "mail://mailbox/AAMkADkyZ-1"
OTHER_URI = "mail://mailbox/AAMkADkyZ-2"
TEXT = "same bytes\n"


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.config["external_origins"] = {"schemes": ["mail"]}
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: notebook.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: notebook.registry)
    monkeypatch.chdir(notebook.root)
    return notebook


def _add(path, *extra: str) -> int:
    return cli.main(["add", str(path), "--no-commit", *extra])


def test_a_disallowed_scheme_is_printed_once_with_the_refused_prefix_and_exits_refused(nb, capsys):
    report = write_text(nb.downloads / "report.md", "report\n")

    code = _add(report, "--origin", "sharepoint://site/doc-1")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    captured = capsys.readouterr()
    assert captured.err == (
        "ragnart: refused: origin scheme 'sharepoint' is not in this registry's external_origins.schemes "
        "(allowed: mail)\n"
    )
    assert captured.out == ""
    assert not (nb.root / "resources" / "report.md").exists()


def test_a_malformed_origin_is_printed_once_with_the_refused_prefix(nb, capsys):
    report = write_text(nb.downloads / "report.md", "report\n")

    code = _add(report, "--origin", "mail:/box/1")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err == (
        "ragnart: refused: --origin 'mail:/box/1' is not a URI of the form <scheme>://...\n"
    )


def test_an_origin_on_a_file_already_present_prints_the_origin_recorded_line(nb, capsys):
    write_text(nb.downloads / "notes.md", TEXT)
    assert _add(nb.downloads / "notes.md") == cli.EXIT_OK
    capsys.readouterr()
    again = write_text(nb.downloads / "again" / "notes.md", TEXT)

    code = _add(again, "--origin", URI)

    assert code == cli.EXIT_OK
    captured = capsys.readouterr()
    assert captured.out == "Resource-1  origin recorded  resources/notes.md\n"
    assert captured.err == ""
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origin"]["kind"] == "external"
    assert record["origin"]["uri"] == URI


def test_the_same_origin_again_prints_the_already_present_line_and_exits_zero(nb, capsys):
    write_text(nb.downloads / "notes.md", TEXT)
    _add(nb.downloads / "notes.md", "--origin", URI)
    capsys.readouterr()
    again = write_text(nb.downloads / "again" / "notes.md", TEXT)

    code = _add(again, "--origin", URI)

    assert code == cli.EXIT_OK
    captured = capsys.readouterr()
    assert captured.out == "Resource-1  already present  resources/notes.md\n"
    assert captured.err == ""


def test_a_different_origin_already_recorded_is_printed_once_with_the_refused_prefix(nb, capsys):
    write_text(nb.downloads / "notes.md", TEXT)
    _add(nb.downloads / "notes.md", "--origin", URI)
    capsys.readouterr()
    again = write_text(nb.downloads / "again" / "notes.md", TEXT)

    code = _add(again, "--origin", OTHER_URI)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    captured = capsys.readouterr()
    assert captured.err == f"ragnart: refused: already present with origin {URI}; not changed\n"
    assert captured.out == ""
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origin"]["uri"] == URI
