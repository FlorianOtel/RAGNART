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


def test_a_composite_origin_with_a_bad_inner_url_is_printed_once_and_refused(nb, capsys):
    report = write_text(nb.downloads / "report.md", "report\n")
    nb.config["external_origins"] = {"schemes": ["mail", "slack+https"]}

    code = _add(report, "--origin", "slack+https:///archives/C1/p1")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    captured = capsys.readouterr()
    assert captured.err.startswith(
        "ragnart: refused: --origin 'slack+https:///archives/C1/p1' is not <connector>+<absolute URL>"
    )
    assert captured.out == ""
    assert not (nb.root / "resources" / "report.md").exists()


def test_outside_a_notebook_a_composite_origin_with_a_bad_inner_url_is_refused_before_the_card_is_read(
    tmp_path, monkeypatch, capsys,
):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "load_client_submission", lambda: pytest.fail("the card must not be read"))

    code = cli.main(["add", "--origin", "aya+file://host.example.invalid/meeting.md"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    captured = capsys.readouterr()
    assert captured.err.startswith(
        "ragnart: refused: --origin 'aya+file://host.example.invalid/meeting.md' is not <connector>+<absolute URL>"
    )
    assert captured.out == ""


def test_an_origin_on_a_file_already_present_prints_the_origin_added_line(nb, capsys):
    write_text(nb.downloads / "notes.md", TEXT)
    assert _add(nb.downloads / "notes.md") == cli.EXIT_OK
    capsys.readouterr()
    again = write_text(nb.downloads / "again" / "notes.md", TEXT)

    code = _add(again, "--origin", URI)

    assert code == cli.EXIT_OK
    captured = capsys.readouterr()
    assert captured.out == "Resource-1  origin added  resources/notes.md\n"
    assert captured.err == ""
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert [origin["kind"] for origin in record["origins"]] == ["external", "path"]
    assert record["origins"][0]["uri"] == URI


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


def test_a_different_origin_on_the_same_bytes_is_added_after_the_first(nb, capsys):
    write_text(nb.downloads / "notes.md", TEXT)
    _add(nb.downloads / "notes.md", "--origin", URI)
    capsys.readouterr()
    again = write_text(nb.downloads / "again" / "notes.md", TEXT)

    code = _add(again, "--origin", OTHER_URI)

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == "Resource-1  origin added  resources/notes.md\n"
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origin"]["uri"] == URI
    assert [origin["uri"] for origin in record["origins"]] == [URI, OTHER_URI]


def test_primary_without_origin_is_refused_and_nothing_is_copied(nb, capsys):
    report = write_text(nb.downloads / "report.md", "report\n")

    code = _add(report, "--primary")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err == "ragnart: refused: --primary goes only with --origin\n"
    assert not (nb.root / "resources" / "report.md").exists()


def test_primary_makes_the_new_origin_the_primary_one_and_prints_already_present(nb, capsys):
    write_text(nb.downloads / "notes.md", TEXT)
    _add(nb.downloads / "notes.md", "--origin", URI)
    again = write_text(nb.downloads / "again" / "notes.md", TEXT)
    capsys.readouterr()

    code = _add(again, "--origin", OTHER_URI, "--primary")

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == "Resource-1  origin added  resources/notes.md\n"
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert [origin["uri"] for origin in record["origins"]] == [OTHER_URI, URI]
    assert record["origin"]["uri"] == OTHER_URI


def test_primary_on_an_origin_already_held_moves_it_and_says_so(nb, capsys):
    write_text(nb.downloads / "notes.md", TEXT)
    _add(nb.downloads / "notes.md", "--origin", URI)
    _add(nb.downloads / "notes.md", "--origin", OTHER_URI)
    capsys.readouterr()
    again = write_text(nb.downloads / "again" / "notes.md", TEXT)

    code = _add(again, "--origin", OTHER_URI, "--primary")

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        f"Resource-1  already present  resources/notes.md  [now the primary origin of Resource-1]\n"
    )
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert [origin["uri"] for origin in record["origins"]] == [OTHER_URI, URI]


def test_a_uri_held_by_a_resource_with_new_bytes_prints_the_updated_line(nb, capsys):
    write_text(nb.downloads / "notes.md", TEXT)
    _add(nb.downloads / "notes.md", "--origin", URI)
    capsys.readouterr()
    changed = write_text(nb.downloads / "again" / "notes.md", "new bytes\n")

    code = _add(changed, "--origin", URI)

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == "Resource-1  updated  resources/notes.md\n"
    assert (nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == "new bytes\n"
