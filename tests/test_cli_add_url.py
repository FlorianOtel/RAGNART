"""
CLI-level tests of `ragnart add --url <link>` (D94): the link written as a .url resource inside a notebook.

The notebook is a FakeRegistry notebook (notebook_fakes) and the configuration is a dict. resolve_config_path is pointed
at a path under tmp_path, so the claim check reads only that dict and no pointer file or RAGNART_CONFIG variable. Each
refusal is printed once, as `ragnart: refused: <text>` on stderr with exit EXIT_NOTEBOOK_REFUSED; a usage error exits 2.
Placeholders only: example.invalid hosts.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook
from ragnart import cli
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import provenance_path, read_index

LINK = "https://example.invalid/reports/q2"


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    notebook = make_notebook(tmp_path, monkeypatch)
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: notebook.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: notebook.registry)
    monkeypatch.setattr(cli, "resolve_config_path", lambda *args, **kwargs: tmp_path / "ragnart.yaml")
    monkeypatch.chdir(notebook.root)
    return notebook


def _url(*extra: str) -> int:
    return cli.main(["add", "--url", *extra, "--no-commit"])


def test_outside_a_notebook_url_is_a_usage_error_naming_add_origin(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    code = cli.main(["add", "--url", LINK, "--no-commit"])

    assert code == 2
    assert capsys.readouterr().err == (
        "ragnart: error: --url goes only inside a notebook; add --origin <uri> works outside one\n"
    )


def test_url_with_origin_outside_a_notebook_is_refused_naming_the_conflict(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    code = cli.main(["add", "--url", LINK, "--origin", "mail://mailbox/1", "--no-commit"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err == (
        "ragnart: refused: --url is its own route for a file: give it alone, not with --origin\n"
    )


def test_a_link_that_is_not_http_or_https_is_refused_naming_it(nb, capsys):
    code = _url("ftp://example.invalid/q2")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err == (
        "ragnart: refused: --url 'ftp://example.invalid/q2' is not an http or https URL with a host\n"
    )


def test_a_link_no_connector_claims_is_refused_as_an_unsupported_item_type(nb, capsys):
    nb.config["web_connector"] = {"hosts": []}

    code = _url(LINK)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err == f"ragnart: refused: unsupported item type: no connector claims {LINK}\n"
    assert read_index(nb.root)["items"] == []


def test_the_default_name_comes_from_the_links_last_segment(nb, capsys):
    code = _url(LINK)

    assert code == cli.EXIT_OK
    assert "resources/q2.url" in capsys.readouterr().out
    assert (nb.root / "resources" / "q2.url").read_text(encoding="utf-8") == f"[InternetShortcut]\nURL={LINK}\n"


def test_the_default_name_comes_from_the_title_when_given(nb, capsys):
    code = cli.main(["add", "--url", LINK, "--title", "Q2 reports", "--no-commit"])

    assert code == cli.EXIT_OK
    assert "resources/Q2-reports.url" in capsys.readouterr().out


def test_name_without_a_url_suffix_is_refused(nb, capsys):
    code = cli.main(["add", "--url", LINK, "--name", "q2.txt", "--no-commit"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err == (
        "ragnart: refused: --name must be a plain file name ending in .url, with no path separator\n"
    )


def test_name_with_a_path_separator_is_refused(nb, capsys):
    code = cli.main(["add", "--url", LINK, "--name", "sub/q2.url", "--no-commit"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "no path separator" in capsys.readouterr().err


def test_a_name_clash_with_different_content_is_refused_naming_the_existing_label(nb, capsys):
    assert _url(LINK) == cli.EXIT_OK
    capsys.readouterr()

    code = cli.main(["add", "--url", "https://example.invalid/other", "--name", "q2.url", "--no-commit"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().out == (
        "Resource-1  refused  resources/q2.url  [resources/q2.url (Resource-1) already holds different content; "
        "nothing was replaced]\n"
    )
    assert (nb.root / "resources" / "q2.url").read_text(encoding="utf-8") == f"[InternetShortcut]\nURL={LINK}\n"


def test_the_same_link_again_is_already_present(nb, capsys):
    assert _url(LINK) == cli.EXIT_OK
    capsys.readouterr()

    code = cli.main(["add", "--url", LINK, "--name", "again.url", "--no-commit"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        "Resource-1  already present  resources/again.url  [same URI and bytes as Resource-1 (resources/q2.url)]\n"
    )


def test_no_commit_writes_the_file_and_its_provenance_with_no_registry_call(nb):
    assert _url(LINK) == cli.EXIT_OK

    assert nb.registry.upserts == []
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origins"][0]["kind"] == "external"
    assert record["origins"][0]["uri"] == LINK
    assert record["path"] == "resources/q2.url"


@pytest.mark.parametrize(
    "extra, flag",
    [
        (["--origin", "mail://mailbox/1"], "--origin"),
        (["--page-url", "https://example.invalid/", "--fetched-at", "2026-12-15T10:00:00+00:00"], "--page-url"),
        (["--parent", "mail://mailbox/thread-9"], "--parent"),
        (["--primary"], "--primary"),
        (["--origin", "mail://mailbox/1", "--primary"], "--origin"),
    ],
)
def test_url_with_a_conflicting_flag_is_refused_naming_it(nb, capsys, extra, flag):
    code = cli.main(["add", "--url", LINK, *extra, "--no-commit"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err == (
        f"ragnart: refused: --url is its own route for a file: give it alone, not with {flag}\n"
    )


def test_url_with_a_path_is_refused_and_nothing_is_copied(nb, capsys):
    source = nb.downloads / "report.md"
    source.write_text("report\n", encoding="utf-8")

    code = cli.main(["add", str(source), "--url", LINK, "--no-commit"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err == "ragnart: refused: --url writes the .url file itself: give no <path> with --url\n"
    assert not (nb.root / "resources" / "report.md").exists()


@pytest.mark.parametrize(
    "link, name, expected",
    [
        ("https://example.invalid/docs/report%20one.pdf", None, "report-one.pdf.url"),
        ("https://example.invalid/", None, "example.invalid.url"),
        ("https://example.invalid", None, "example.invalid.url"),
        ("https://example.invalid/q2.URL", None, "q2.URL"),
        ("https://example.invalid/x", "Team plan.url", "Team plan.url"),
    ],
)
def test_the_resource_name_is_derived_or_given_safely(link, name, expected):
    assert cli._url_resource_name(name, None, link) == expected


def test_a_title_that_folds_to_nothing_falls_back_to_link(tmp_path):
    assert cli._url_resource_name(None, "!!! ...", "https://example.invalid/") == "link.url"
