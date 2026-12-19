"""
Tests for the origin state on the surfaces that read it (D100, step 10): the project view rows and the count line of
`ragnart status` and `ragnart ls-files`, the `cache` and `refresh_uri` fields of `ls-files --links --json`, and fsck check 8.

A cached page is added with its URL as refresh origin and committed; a refresh whose fetch fails then sets fetch_state
(missing or stale), which these surfaces show. The origin fetch is replaced by notebook_fakes.stub_origin_fetch (no
network). Output that carries no origin state is unchanged: the count line names no missing or stale count at zero.
"""

from __future__ import annotations

import json

import pytest

from notebook_fakes import make_notebook, stub_origin_fetch, write_text
from ragnart import cli, notebook
from ragnart.notebook import add, commit, fsck, ls_links, project_status, read_index, write_index
from ragnart.origin_fetch import STATE_MISSING, STATE_STALE, OriginFetchError
from ragnart.search_client import ProjectLookup

PAGE = "https://example.test/reports/q2"
FIRST = b"<html><body>first</body></html>\n"
# The stored reason is the fetch's reason with the state's prefix (commit adds it to the stub's text).
REASON_GONE = "origin gone: HTTP 404 for " + PAGE
REASON_UNREACHABLE = "origin not fetched: HTTP 503 for " + PAGE
FIX = "ragnart commit --refresh retries it; ragnart rm resources/q2.html stops indexing it"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    monkeypatch.setattr(notebook, "_temp_roots", lambda: ())
    return make_notebook(tmp_path, monkeypatch)


def _cached_page(nb) -> str:
    """Add a cached page with its URL as refresh origin, commit it, and return its resources/ path."""
    source = write_text(nb.downloads / "q2.html", "")
    source.write_bytes(FIRST)
    add([str(source)], nb.root, nb.registry, nb.config, page_url=PAGE, fetched_at="2026-12-01T10:00:00+00:00")
    commit(nb.root, nb.registry, nb.config)
    return "resources/q2.html"


def _missing(nb, monkeypatch) -> None:
    """Refresh the committed page; its origin is gone, so the item takes fetch_state missing."""
    stub_origin_fetch(monkeypatch, {PAGE: OriginFetchError(STATE_MISSING, "HTTP 404 for " + PAGE)})
    commit(nb.root, nb.registry, nb.config, refresh=True)


def _stale(nb, monkeypatch) -> None:
    stub_origin_fetch(monkeypatch, {PAGE: OriginFetchError(STATE_STALE, "HTTP 503 for " + PAGE)})
    commit(nb.root, nb.registry, nb.config, refresh=True)


def _row(nb, rel: str) -> dict:
    return next(row for row in project_status(nb.root)["files"] if row["path"] == rel)


def _counts_row(outcome: str) -> dict:
    return {"path": "p", "label": None, "outcome": outcome, "reason": None}


# -- project view rows ---------------------------------------------------------------------------------------------

def test_a_row_of_a_missing_origin_shows_missing_and_its_reason(nb, monkeypatch):
    rel = _cached_page(nb)
    _missing(nb, monkeypatch)

    row = _row(nb, rel)

    assert row["outcome"] == STATE_MISSING
    assert row["reason"] == REASON_GONE


def test_a_row_of_a_stale_origin_shows_stale_and_its_reason(nb, monkeypatch):
    rel = _cached_page(nb)
    _stale(nb, monkeypatch)

    row = _row(nb, rel)

    assert row["outcome"] == STATE_STALE
    assert row["reason"] == REASON_UNREACHABLE


def test_a_row_without_fetch_state_is_unchanged(nb):
    rel = _cached_page(nb)

    row = _row(nb, rel)

    assert row["outcome"] == "indexed"
    assert row["reason"] is None


# -- the count line ------------------------------------------------------------------------------------------------

def test_the_count_line_is_unchanged_when_no_origin_is_missing_or_stale():
    rows = [_counts_row("indexed")]

    assert notebook_line("ACME-Q2", rows) == (
        "status ACME-Q2: indexed 1, refused 0, failed 0, pending 0, not committed 0, draft 0, removed pending commit 0"
    )


def test_the_count_line_appends_missing_then_stale_only_when_non_zero():
    rows = [_counts_row("missing"), _counts_row("stale"), _counts_row("stale")]

    line = notebook_line("ACME-Q2", rows)

    assert line.endswith(", removed pending commit 0, missing 1, stale 2")


def test_the_count_line_names_only_the_non_zero_origin_state():
    line = notebook_line("ACME-Q2", [_counts_row("stale")])

    assert line.endswith(", removed pending commit 0, stale 1")
    assert "missing" not in line


def notebook_line(name: str, rows: list[dict]) -> str:
    return cli._status_counts_line(name, rows)


def test_status_prints_the_missing_row_and_the_count_line(nb, monkeypatch, capsys):
    rel = _cached_page(nb)
    _missing(nb, monkeypatch)

    cli._print_project_view(nb.root, header=True)

    lines = capsys.readouterr().out.splitlines()
    label = _row(nb, rel)["label"]
    assert f"{label}  missing  {rel}  [{REASON_GONE}]" in lines
    assert lines[-1].endswith(", removed pending commit 0, missing 1")


def test_ls_files_prints_the_missing_row_with_its_reason(nb, monkeypatch, capsys):
    rel = _cached_page(nb)
    _missing(nb, monkeypatch)

    cli._print_project_view(nb.root, header=False)

    assert any(f"  missing  {rel}  [{REASON_GONE}]" in line for line in capsys.readouterr().out.splitlines())


# -- ls-files --links --json: cache and refresh_uri ----------------------------------------------------------------

def test_ls_links_json_rows_carry_the_mode_and_the_refresh_uri_of_a_cached_resource(nb):
    rel = _cached_page(nb)

    rows = ls_links(nb.root, as_json=True)

    assert rows[0]["path"] == rel
    assert rows[0]["cache"] == "cached"
    assert rows[0]["refresh_uri"] == PAGE


def test_ls_links_json_gives_null_for_a_legacy_item_with_no_cache_field(nb):
    rel = _cached_page(nb)
    index = read_index(nb.root)
    for item in index["items"]:
        if item["path"] == rel:
            item.pop("cache", None)
            item.pop("refresh_uri", None)
    write_index(nb.root, index)

    rows = ls_links(nb.root, as_json=True)

    assert rows[0]["cache"] is None
    assert rows[0]["refresh_uri"] is None


def test_ls_links_text_rows_carry_no_cache_fields(nb):
    _cached_page(nb)

    rows = ls_links(nb.root)

    assert set(rows[0]) == {"label", "path", "url"}


def test_ls_files_links_json_prints_the_new_fields(nb, monkeypatch, capsys):
    rel = _cached_page(nb)
    monkeypatch.setattr(cli, "_notebook_here", lambda: nb.root)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(nb.root))
    monkeypatch.setattr(cli, "load_config", lambda *args: (_ for _ in ()).throw(AssertionError("config loaded")))

    code = cli.main(["ls-files", "--links", "--json"])

    assert code == cli.EXIT_OK
    row = json.loads(capsys.readouterr().out.splitlines()[0])
    assert row["path"] == rel
    assert row["cache"] == "cached"
    assert row["refresh_uri"] == PAGE


# -- fsck check 8 -------------------------------------------------------------------------------------------------

def _fsck_check_8(nb) -> list[dict]:
    row = {"id": next(iter(nb.registry.projects)), "name": "ACME-Q2", "path": str(nb.root), "source_id": "nas",
           "item_count": 1}
    result = fsck(nb.root, lambda name: ProjectLookup("ok", None, row), nb.config)
    return [finding for finding in result["findings"] if " origin " in finding["text"]]


def test_fsck_reports_a_missing_origin_with_its_reason_and_the_fix(nb, monkeypatch):
    rel = _cached_page(nb)
    label = _row(nb, rel)["label"]
    _missing(nb, monkeypatch)

    findings = _fsck_check_8(nb)

    assert findings == [{"text": f"{label} {rel}: origin missing: {REASON_GONE}", "fix": FIX}]


def test_fsck_reports_a_stale_origin_with_its_reason_and_the_fix(nb, monkeypatch):
    rel = _cached_page(nb)
    label = _row(nb, rel)["label"]
    _stale(nb, monkeypatch)

    findings = _fsck_check_8(nb)

    assert findings == [{"text": f"{label} {rel}: origin stale: {REASON_UNREACHABLE}", "fix": FIX}]


def test_fsck_reports_nothing_for_an_item_without_fetch_state(nb):
    _cached_page(nb)

    assert _fsck_check_8(nb) == []


def test_fsck_exits_1_with_the_origin_finding(nb, monkeypatch, capsys):
    rel = _cached_page(nb)
    label = _row(nb, rel)["label"]
    _missing(nb, monkeypatch)
    located = {"status": "ok", "reason": None, "registry_name": "home", "url": "https://registry.invalid",
               "local": None,
               "project": {"id": next(iter(nb.registry.projects)), "name": "ACME-Q2", "path": str(nb.root),
                           "source_id": "nas", "item_count": 1}}
    monkeypatch.setattr(cli, "_locate_notebook", lambda name, at_registry: located)
    monkeypatch.setattr(cli, "load_config", lambda *args: nb.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: nb.registry)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(nb.root))

    code = cli.main(["fsck"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert f"{label} {rel}: origin missing: {REASON_GONE}; fix: {FIX}\n" in out
