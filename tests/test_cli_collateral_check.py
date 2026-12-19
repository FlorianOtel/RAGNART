"""
Tests for the D69 command-line surface: `ragnart collateral check` (clean prints nothing and exits 0; findings print one
row per file with indented findings and exit 1; an unknown argument is refused), the commit refusal rows and the
`format refused` summary, and `ragnart ls-files --links` (label, path and origin, tab separated; notebook-only and
config-free).

The notebook is ACME-Q2 on a FakeRegistry (notebook_fakes); RAGNART_CONFIG is unset, and load_config is replaced where a
command would read it, so a test fails if a config-free command loads one. Placeholders only.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart import cli
from ragnart.notebook import NotebookError, add


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    return make_notebook(tmp_path, monkeypatch)


def _in(monkeypatch, folder) -> None:
    monkeypatch.chdir(folder)


def _no_config(monkeypatch) -> None:
    """A config-free command must never read a configuration: any call to load_config fails the test."""
    def loaded(*args, **kwargs):
        raise AssertionError("a config-free command loaded the configuration")
    monkeypatch.setattr(cli, "load_config", loaded)


# ---------------------------------------------------------------------------
# collateral check
# ---------------------------------------------------------------------------

def test_collateral_check_of_clean_collateral_prints_nothing_and_exits_zero(nb, monkeypatch, capsys):
    nb.add_resource("a.md", "alpha\n", page_url="https://example.org/zorblax/zorblax-tide-tables")
    nb.write_collateral("summary.md", "[Resource-1](../resources/a.md)\n")
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["collateral", "check"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    assert captured.out == ""
    assert captured.err == ""


def test_collateral_check_with_findings_prints_a_row_and_indented_findings_and_exits_one(nb, monkeypatch, capsys):
    nb.add_resource("a.md", "alpha\n", page_url="https://example.org/zorblax/zorblax-tide-tables")
    nb.write_collateral("briefing.md", "Line one.\n")
    # Edited after its commit, so it is indexed as Collateral-1 but no longer checks clean.
    write_text(nb.root / "collateral" / "briefing.md",
               "Line one.\nTides, per Resource-1 and [Resource-1](https://wrong).\n")
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["collateral", "check"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().out == (
        "Collateral-1  format refused  collateral/briefing.md\n"
        "  line 2: Resource-1 → [Resource-1](../resources/a.md) "
        "(bare label: every label is a link)\n"
        "  line 2: [Resource-1](https://wrong) → [Resource-1](../resources/a.md) "
        "(target does not match provenance)\n"
    )


def test_collateral_check_names_a_file_by_label_or_by_path(nb, monkeypatch, capsys):
    nb.add_resource("a.md", "alpha\n")
    nb.write_collateral("summary.md", "clean\n")
    _in(monkeypatch, nb.root)

    assert cli.main(["collateral", "check", "Collateral-1"]) == cli.EXIT_OK
    assert cli.main(["collateral", "check", "collateral/summary.md"]) == cli.EXIT_OK
    assert capsys.readouterr().out == ""


def test_collateral_check_of_an_unknown_argument_is_refused_with_exit_one(nb, monkeypatch, capsys):
    nb.add_resource("a.md", "alpha\n")
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["collateral", "check", "NoSuchLabel"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err == (
        "ragnart: refused: 'NoSuchLabel' is not a collateral label or a file under collateral/ of this notebook\n"
    )


def test_collateral_check_outside_a_notebook_is_refused(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    _in(monkeypatch, tmp_path)

    code = cli.main(["collateral", "check"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "not inside a ragnart project" in capsys.readouterr().err


def test_collateral_check_reports_a_file_that_has_no_index_item_with_a_dash(nb, monkeypatch, capsys):
    write_text(nb.root / "collateral" / "new.md", "Resource-1 bare.\n")
    _in(monkeypatch, nb.root)

    code = cli.main(["collateral", "check"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().out.startswith("-  format refused  collateral/new.md\n")


# ---------------------------------------------------------------------------
# commit: refusal rows, the format refused summary, and the exit code
# ---------------------------------------------------------------------------

def _run_commit(nb, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: nb.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: nb.registry)
    _in(monkeypatch, nb.root)
    code = cli.main(["commit"])
    return code, capsys.readouterr().out


def test_commit_refuses_a_broken_collateral_file_on_its_own_row_and_exits_one(nb, monkeypatch, capsys):
    nb.add_resource("a.md", "alpha\n", page_url="https://example.org/zorblax/zorblax-tide-tables")
    write_text(nb.root / "collateral" / "summary.md", "Tides, per Resource-1.\n")
    write_text(nb.root / "resources" / "b.md", "beta\n")

    code, out = _run_commit(nb, monkeypatch, capsys)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == (
        "Resource-2  indexed  resources/b.md\n"
        "-  format refused  collateral/summary.md\n"
        "  line 1: Resource-1 → [Resource-1](../resources/a.md) "
        "(bare label: every label is a link)\n"
        "commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 1, deleted 0, format refused 1\n"
    )


def test_commit_with_a_clean_collateral_file_exits_zero_with_the_summary_count(nb, monkeypatch, capsys):
    nb.add_resource("a.md", "alpha\n", page_url="https://example.org/zorblax/zorblax-tide-tables")
    write_text(nb.root / "collateral" / "summary.md", "[Resource-1](../resources/a.md)\n")

    code, out = _run_commit(nb, monkeypatch, capsys)

    assert code == cli.EXIT_OK
    assert out == (
        "Collateral-1  indexed  collateral/summary.md\n"
        "commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 1, deleted 0, format refused 0\n"
    )


# ---------------------------------------------------------------------------
# ls-files --links
# ---------------------------------------------------------------------------

def test_ls_files_links_prints_label_path_and_origin_with_an_empty_column_when_none(nb, monkeypatch, capsys):
    nb.add_resource("a.md", "alpha\n", page_url="https://example.org/zorblax/zorblax-tide-tables")
    nb.add_resource("b.md", "beta\n")
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["ls-files", "--links"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    # A file added from this host has its path origin: its openable URL is the file URI of its path (LF-16).
    b_uri = Path(os.path.abspath(nb.downloads / "b.md")).as_uri()
    assert captured.out == (
        "Resource-1\tresources/a.md\thttps://example.org/zorblax/zorblax-tide-tables\n"
        f"Resource-2\tresources/b.md\t{b_uri}\n"
    )


def test_ls_files_links_prints_an_external_uri_as_the_origin(nb, monkeypatch, capsys):
    source = write_text(nb.downloads / "ext.md", "external text\n")
    nb.config["external_origins"] = {"schemes": ["https"]}
    add([str(source)], nb.root, nb.registry, nb.config, origin="https://ext.example.invalid/doc/7",
        title="Doc 7", accessed_at="2026-12-02T09:00:00+00:00")
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["ls-files", "--links"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == "Resource-1\tresources/ext.md\thttps://ext.example.invalid/doc/7\n"


def test_ls_files_links_prints_the_openable_url_of_a_composite_origin(nb, monkeypatch, capsys):
    source = write_text(nb.downloads / "thread.md", "thread text\n")
    nb.config["external_origins"] = {"schemes": ["slack+https"]}
    add([str(source)], nb.root, nb.registry, nb.config, origin="slack+https://team.example.invalid/archives/C1/p1",
        title="Thread", accessed_at="2026-12-02T09:00:00+00:00")
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["ls-files", "--links"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        "Resource-1\tresources/thread.md\thttps://team.example.invalid/archives/C1/p1\n"
    )


def test_ls_files_links_json_prints_one_object_per_line_with_uri_url_and_origins(nb, monkeypatch, capsys):
    nb.add_resource("a.md", "alpha\n", page_url="https://example.org/zorblax/zorblax-tide-tables")
    nb.add_resource("b.md", "beta\n")
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["ls-files", "--links", "--json"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    lines = [json.loads(line) for line in captured.out.splitlines()]
    b_uri = Path(os.path.abspath(nb.downloads / "b.md")).as_uri()
    assert lines == [
        {
            "label": "Resource-1", "path": "resources/a.md",
            "uri": "https://example.org/zorblax/zorblax-tide-tables",
            "url": "https://example.org/zorblax/zorblax-tide-tables",
            "origins": [{"uri": "https://example.org/zorblax/zorblax-tide-tables",
                         "url": "https://example.org/zorblax/zorblax-tide-tables"}],
            "cache": "cached", "refresh_uri": "https://example.org/zorblax/zorblax-tide-tables",
        },
        {"label": "Resource-2", "path": "resources/b.md", "uri": b_uri, "url": b_uri,
         "origins": [{"uri": b_uri, "url": b_uri}], "cache": "cached", "refresh_uri": None},
    ]


def test_ls_files_json_without_links_is_fatal(nb, monkeypatch, capsys):
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["ls-files", "--json"])

    assert code == cli.EXIT_FATAL
    assert "--json goes only with --links" in capsys.readouterr().err


def test_ls_files_links_outside_a_notebook_is_refused_with_exit_one(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    _in(monkeypatch, tmp_path)

    code = cli.main(["ls-files", "--links"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err.startswith("ragnart: refused: not inside a ragnart project")


def test_ls_files_links_takes_no_path(nb, monkeypatch, capsys):
    _in(monkeypatch, nb.root)
    _no_config(monkeypatch)

    code = cli.main(["ls-files", "--links", "resources"])

    assert code == cli.EXIT_FATAL
    assert "--links lists the notebook's resources and takes no path" in capsys.readouterr().err


def test_ls_files_links_is_exclusive_with_the_other_modes(nb, monkeypatch, capsys):
    _in(monkeypatch, nb.root)
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["ls-files", "--links", "--stage"])
    assert exc.value.code == 2


def test_notebook_error_message_for_links_outside_matches_the_standard_refusal(tmp_path, monkeypatch):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    _in(monkeypatch, tmp_path)
    with pytest.raises(NotebookError, match="not inside a ragnart project"):
        cli._notebook_here()
