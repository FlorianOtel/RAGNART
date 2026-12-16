"""
Tests for the notebook side of the origin migration (LF-8, D97): the map reader, the origin rewrite of one copy
(notebook._rewrite_origin), the run over notebooks (ragnart/migrate_origins.py), and the `ragnart migrate-origins` verb.
Only provenance files change. Placeholders only: example.invalid.
"""

from __future__ import annotations

import json
import multiprocessing
import time
from types import SimpleNamespace

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import cli, migrate_origins, notebook, search_client
from ragnart.client_card import ClientCardError
from ragnart.lock import ENV_HOLDERS
from ragnart.migrate_origins import MigrateError, read_origin_map
from ragnart.notebook import NotebookError, add, change_origin, init, provenance_path, read_index

OLD = "slack://team.example.invalid/C1/p1"
NEW = "slack+https://team.example.invalid/archives/C1/p1"
OLD_TWO = "slack://team.example.invalid/C1/p2"
NEW_TWO = "slack+https://team.example.invalid/archives/C1/p2"
WIKI = "https://wiki.example.invalid/page/9"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    notebook_ = make_notebook(tmp_path, monkeypatch)
    notebook_.config["external_origins"] = {"schemes": ["https", "slack+https", "slack"]}
    source = write_text(notebook_.downloads / "thread.md", "thread\n")
    add([str(source)], notebook_.root, notebook_.registry, notebook_.config, origin=OLD, title="Thread",
        accessed_at="2026-12-02T09:00:00+00:00")
    return notebook_


def _record(nb_, label="Resource-1") -> dict:
    return json.loads(provenance_path(nb_.root, label).read_text(encoding="utf-8"))


def _uris(nb_, label="Resource-1") -> list[str]:
    return [origin.get("uri") or origin.get("url") for origin in _record(nb_, label)["origins"]]


def _write_map(tmp_path, text: str) -> str:
    path = tmp_path / "origins.tsv"
    path.write_text(text, encoding="utf-8")
    return str(path)


# ---------------------------------------------------------------------------
# The map reader
# ---------------------------------------------------------------------------

def test_the_map_reads_pairs_in_file_order_and_skips_blanks_and_comments(tmp_path):
    path = _write_map(tmp_path, f"# the map\n\n{OLD}\t{NEW}\n{OLD_TWO}\t{NEW_TWO}\n")

    assert read_origin_map(path) == [(OLD, NEW), (OLD_TWO, NEW_TWO)]


def test_a_line_that_is_not_two_fields_is_refused_with_its_line_number(tmp_path):
    path = _write_map(tmp_path, f"{OLD}\t{NEW}\nonly-one-field\n")

    with pytest.raises(MigrateError, match=r":2: a map line is old<TAB>new"):
        read_origin_map(path)


@pytest.mark.parametrize("new", [
    "https://wiki.example.invalid/page/9",   # a bare web URL is not a composite origin
    "slack+notaurl",                          # no absolute URL after the connector
    "slack+ftp://team.example.invalid/x",     # the inner scheme is not http, https or file
])
def test_a_new_origin_that_is_not_a_connector_plus_url_is_refused(tmp_path, new):
    path = _write_map(tmp_path, f"{OLD}\t{new}\n")

    with pytest.raises(MigrateError, match="new origin"):
        read_origin_map(path)


def test_an_old_origin_that_is_not_a_uri_is_refused(tmp_path):
    path = _write_map(tmp_path, f"not a uri\t{NEW}\n")

    with pytest.raises(MigrateError, match="old origin"):
        read_origin_map(path)


def test_an_old_origin_mapped_twice_is_refused(tmp_path):
    path = _write_map(tmp_path, f"{OLD}\t{NEW}\n{OLD}\t{NEW_TWO}\n")

    with pytest.raises(MigrateError, match="mapped twice"):
        read_origin_map(path)


def test_a_duplicate_line_with_the_same_target_is_read_as_one_pair(tmp_path):
    path = _write_map(tmp_path, f"{OLD}\t{NEW}\n{OLD}\t{NEW}\n{OLD_TWO}\t{NEW_TWO}\n")

    assert read_origin_map(path) == [(OLD, NEW), (OLD_TWO, NEW_TWO)]


def test_an_old_origin_mapped_to_two_different_targets_is_refused_whatever_the_order(tmp_path):
    path = _write_map(tmp_path, f"{OLD}\t{NEW}\n{OLD}\t{NEW_TWO}\n")

    with pytest.raises(MigrateError, match="mapped twice, to"):
        read_origin_map(path)


def test_a_chained_pair_is_refused(tmp_path):
    path = _write_map(tmp_path, f"{OLD}\t{OLD_TWO}\n{OLD_TWO}\t{NEW_TWO}\n")

    with pytest.raises(MigrateError, match="chain"):
        read_origin_map(path)


# ---------------------------------------------------------------------------
# The rewrite of one copy (notebook._rewrite_origin)
# ---------------------------------------------------------------------------

def test_the_rewrite_changes_only_the_matching_origin_and_keeps_its_title_and_time(nb):
    index_before = provenance_path(nb.root, "Resource-1").read_bytes()
    before = _record(nb)["origins"][0]

    outcome = notebook._rewrite_origin(nb.root, "Resource-1", OLD, NEW)

    after = _record(nb)["origins"][0]
    assert outcome == "changed"
    assert after["uri"] == NEW
    assert {key: value for key, value in after.items() if key != "uri"} == {
        key: value for key, value in before.items() if key != "uri"
    }
    assert _record(nb)["origin"] == after
    assert provenance_path(nb.root, "Resource-1").read_bytes() != index_before


def test_the_rewrite_matches_a_composite_old_uri_with_its_host_casefolded(nb):
    notebook._rewrite_origin(nb.root, "Resource-1", OLD, NEW)
    upper = "slack+https://TEAM.example.invalid/archives/C1/p1"

    assert notebook._rewrite_origin(nb.root, "Resource-1", upper, NEW_TWO) == "changed"
    assert _uris(nb) == [NEW_TWO]


def test_an_opaque_old_uri_keeps_its_case_so_a_differently_cased_one_is_not_found(nb):
    upper = "slack://TEAM.example.invalid/C1/p1"

    assert notebook._rewrite_origin(nb.root, "Resource-1", upper, NEW) == "not_found"
    assert _uris(nb) == [OLD]


def test_a_rewrite_that_would_merge_into_an_existing_origin_is_a_collision(nb):
    change_origin(nb.root, "Resource-1", add=NEW, allowed_schemes=frozenset({"slack+https"}))
    before = _uris(nb)

    outcome = notebook._rewrite_origin(nb.root, "Resource-1", OLD, NEW)

    assert outcome == "collision"
    assert _uris(nb) == before


def test_an_origin_the_copy_does_not_hold_is_not_found(nb):
    assert notebook._rewrite_origin(nb.root, "Resource-1", OLD_TWO, NEW_TWO) == "not_found"


def test_a_copy_with_no_provenance_file_is_not_found(nb):
    assert notebook._rewrite_origin(nb.root, "Resource-9", OLD, NEW) == "not_found"


def test_a_dry_run_reports_the_change_and_writes_nothing(nb):
    before = provenance_path(nb.root, "Resource-1").read_bytes()

    outcome = notebook._rewrite_origin(nb.root, "Resource-1", OLD, NEW, write=False)

    assert outcome == "changed"
    assert provenance_path(nb.root, "Resource-1").read_bytes() == before


def test_a_new_uri_that_is_not_composite_is_refused_and_nothing_changes(nb):
    before = provenance_path(nb.root, "Resource-1").read_bytes()

    with pytest.raises(NotebookError, match="not a <connector>\\+<url> URI"):
        notebook._rewrite_origin(nb.root, "Resource-1", OLD, WIKI)
    assert provenance_path(nb.root, "Resource-1").read_bytes() == before


def test_an_orphan_provenance_entry_is_rewritten_without_restoring_the_resource(nb):
    copy = nb.root / read_index(nb.root)["items"][0]["path"]
    copy.unlink()
    index_before = read_index(nb.root)

    outcome = notebook._rewrite_origin(nb.root, "Resource-1", OLD, NEW)

    assert outcome == "changed"
    assert _uris(nb) == [NEW]
    assert not copy.exists()
    assert read_index(nb.root) == index_before


# ---------------------------------------------------------------------------
# The run over notebooks (migrate)
# ---------------------------------------------------------------------------

def test_a_dry_run_lists_the_change_and_writes_nothing(nb):
    before = provenance_path(nb.root, "Resource-1").read_bytes()

    summary = migrate_origins.migrate([nb.root], [(OLD, NEW)], apply=False)

    assert summary["apply"] is False
    assert [(r["label"], r["old"], r["new"]) for r in summary["changed"]] == [("Resource-1", OLD, NEW)]
    assert summary["collisions"] == [] and summary["errors"] == []
    assert provenance_path(nb.root, "Resource-1").read_bytes() == before


def test_apply_rewrites_the_origin_and_a_second_run_finds_nothing_to_do(nb):
    first = migrate_origins.migrate([nb.root], [(OLD, NEW)], apply=True)
    second = migrate_origins.migrate([nb.root], [(OLD, NEW)], apply=True)

    assert len(first["changed"]) == 1
    assert _uris(nb) == [NEW]
    assert second["changed"] == [] and second["collisions"] == []


def test_a_collision_is_reported_and_skipped_and_nothing_is_merged(nb):
    change_origin(nb.root, "Resource-1", add=NEW, allowed_schemes=frozenset({"slack+https"}))

    summary = migrate_origins.migrate([nb.root], [(OLD, NEW)], apply=True)

    assert [(record["label"], record["old"], record["new"]) for record in summary["collisions"]] == [
        ("Resource-1", OLD, NEW),
    ]
    assert summary["changed"] == []
    assert _uris(nb) == [OLD, NEW]


def _hold_both_old_forms(nb_):
    """The copy holds OLD (first) and OLD_TWO: two old forms of one item, which the shared target NEW gives."""
    change_origin(nb_.root, "Resource-1", add=OLD_TWO, allowed_schemes=frozenset({"slack"}))


def test_a_copy_holding_both_old_forms_of_a_shared_target_is_merged_into_one_origin(nb):
    _hold_both_old_forms(nb)
    first = _record(nb)["origins"][0]

    summary = migrate_origins.migrate([nb.root], [(OLD, NEW), (OLD_TWO, NEW)], apply=True)

    assert summary["changed"] == [] and summary["collisions"] == [] and summary["errors"] == []
    assert [(r["label"], r["old"], r["new"]) for r in summary["merged"]] == [
        ("Resource-1", f"{OLD}, {OLD_TWO}", NEW),
    ]
    assert _uris(nb) == [NEW]
    after = _record(nb)["origins"]
    assert len(after) == 1
    assert _record(nb)["origin"] == after[0]
    assert {key: value for key, value in after[0].items() if key != "uri"} == {
        key: value for key, value in first.items() if key != "uri"
    }


def test_a_merge_keeps_the_origin_that_came_first_in_the_copy_whatever_the_map_order(nb):
    _hold_both_old_forms(nb)

    migrate_origins.migrate([nb.root], [(OLD_TWO, NEW), (OLD, NEW)], apply=True)

    assert _uris(nb) == [NEW]
    assert _record(nb)["origins"][0]["title"] == "Thread"


def test_a_merge_dry_run_reports_it_and_writes_nothing(nb):
    _hold_both_old_forms(nb)
    before = provenance_path(nb.root, "Resource-1").read_bytes()

    summary = migrate_origins.migrate([nb.root], [(OLD, NEW), (OLD_TWO, NEW)], apply=False)

    assert [(r["label"], r["old"], r["new"]) for r in summary["merged"]] == [
        ("Resource-1", f"{OLD}, {OLD_TWO}", NEW),
    ]
    assert summary["changed"] == [] and summary["collisions"] == []
    assert provenance_path(nb.root, "Resource-1").read_bytes() == before


def test_the_run_report_names_a_merge_and_counts_it_apart_from_the_changes(capsys):
    summary = {
        "apply": True, "notebooks": 1, "changed": [], "collisions": [], "errors": [], "locked": [],
        "merged": [{"notebook": "/notes/<notebook>", "label": "Resource-1", "old": f"{OLD}, {OLD_TWO}", "new": NEW}],
    }

    cli._print_migration(summary)

    out = capsys.readouterr().out
    assert f"merged: /notes/<notebook> Resource-1  {OLD}, {OLD_TWO} -> {NEW}" in out
    assert "changed: 0, merged: 1, collisions: 0" in out


def test_a_copy_holding_one_old_form_of_a_shared_target_is_changed_not_merged(nb):
    summary = migrate_origins.migrate([nb.root], [(OLD, NEW), (OLD_TWO, NEW)], apply=True)

    assert [(r["label"], r["old"], r["new"]) for r in summary["changed"]] == [("Resource-1", OLD, NEW)]
    assert summary["merged"] == [] and summary["collisions"] == []
    assert _uris(nb) == [NEW]


def test_a_shared_target_already_held_by_the_copy_is_still_a_collision_and_nothing_is_merged(nb):
    _hold_both_old_forms(nb)
    change_origin(nb.root, "Resource-1", add=NEW, allowed_schemes=frozenset({"slack+https"}))
    before = _uris(nb)

    summary = migrate_origins.migrate([nb.root], [(OLD, NEW), (OLD_TWO, NEW)], apply=True)

    assert summary["merged"] == [] and summary["changed"] == []
    assert len(summary["collisions"]) == 1
    assert _uris(nb) == before


def test_a_provenance_file_that_cannot_be_read_is_an_error_and_the_run_goes_on(nb):
    broken = provenance_path(nb.root, "Resource-7")
    broken.write_text("{not json", encoding="utf-8")

    summary = migrate_origins.migrate([nb.root], [(OLD, NEW)], apply=True)

    assert any("Resource-7" in error for error in summary["errors"])
    assert _uris(nb) == [NEW]


# ---------------------------------------------------------------------------
# Which notebooks
# ---------------------------------------------------------------------------

def test_the_crawl_finds_the_notebook_under_a_crawl_root(nb):
    assert nb.root in [path.resolve() for path in migrate_origins.crawled_notebooks(nb.config)]


def test_the_registry_listing_gives_the_notebooks_on_this_host_and_a_note_for_a_registry_that_did_not_answer(
    nb, monkeypatch,
):
    async def fake(entries, path, *args, **kwargs):
        assert path == "/v1/projects"
        return [
            search_client.Reply(name="alpha", url="u", status=search_client.STATUS_OK, body={"projects": [
                {"id": "global", "path": None, "name": "global"},
                {"id": "p1", "path": str(nb.root), "name": "Notebook"},
                {"id": "p2", "path": "/nowhere/on/this/host", "name": "Elsewhere"},
            ]}),
            search_client.Reply(name="beta", url="u", status=search_client.STATUS_UNREACHABLE, reason="down"),
        ]

    monkeypatch.setattr(search_client, "fan_out", fake)

    paths, notes = migrate_origins.registry_notebooks({"alpha": {"url": "u"}, "beta": {"url": "v"}})

    assert paths == [nb.root]
    assert len(notes) == 1 and "beta" in notes[0]


def test_host_notebooks_lists_each_notebook_once(nb, monkeypatch):
    async def fake(entries, path, *args, **kwargs):
        return [search_client.Reply(name="alpha", url="u", status=search_client.STATUS_OK, body={"projects": [
            {"id": "p1", "path": str(nb.root), "name": "Notebook"},
        ]})]

    monkeypatch.setattr(search_client, "fan_out", fake)

    found, notes = migrate_origins.host_notebooks(nb.config, {"alpha": {"url": "u"}})

    assert [path.resolve() for path in found] == [nb.root.resolve()]
    assert notes == []


# ---------------------------------------------------------------------------
# The verb (ragnart migrate-origins)
# ---------------------------------------------------------------------------

@pytest.fixture
def cli_env(nb, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: nb.config)

    def no_card(*args, **kwargs):
        raise ClientCardError("no client card on this test host")

    monkeypatch.setattr(cli, "load_client_card", no_card)
    return nb


def test_the_verb_dry_runs_by_default_and_prints_the_plan(cli_env, tmp_path, capsys):
    map_path = _write_map(tmp_path, f"{OLD}\t{NEW}\n")

    code = cli.main(["migrate-origins", "--map", map_path])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    assert f"would change: {cli_env.root} Resource-1  {OLD} -> {NEW}" in out
    assert "(dry-run: nothing written" in out
    assert _uris(cli_env) == [OLD]


def test_the_verb_with_apply_writes_and_names_the_missing_card_as_a_note(cli_env, tmp_path, capsys):
    map_path = _write_map(tmp_path, f"{OLD}\t{NEW}\n")

    code = cli.main(["migrate-origins", "--map", map_path, "--apply"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    assert "note: no client card" in out
    assert _uris(cli_env) == [NEW]


def test_the_verb_exits_non_zero_on_a_collision(cli_env, tmp_path, capsys):
    change_origin(cli_env.root, "Resource-1", add=NEW, allowed_schemes=frozenset({"slack+https"}))
    map_path = _write_map(tmp_path, f"{OLD}\t{NEW}\n")

    code = cli.main(["migrate-origins", "--map", map_path, "--apply"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "collision:" in capsys.readouterr().out


def test_the_verb_refuses_a_bad_map_with_a_fatal_error(cli_env, tmp_path, capsys):
    map_path = _write_map(tmp_path, f"{OLD}\t{WIKI}\n")

    code = cli.main(["migrate-origins", "--map", map_path])

    assert code == cli.EXIT_FATAL
    assert "the new origin" in capsys.readouterr().err
    assert _uris(cli_env) == [OLD]


# ---------------------------------------------------------------------------
# A notebook whose commit lock is held
# ---------------------------------------------------------------------------

def _commit_lock_holder(root, ready) -> None:
    """Child process body: take the notebook's commit lock, announce it, and keep holding it until terminated."""
    notebook.acquire_commit_lock(root)
    ready.set()
    time.sleep(60)


def _hold_commit_lock(root):
    """Start a child that holds the commit lock of the notebook at root; return it once it holds the lock."""
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    child = ctx.Process(target=_commit_lock_holder, args=(root, ready))
    child.start()
    assert ready.wait(timeout=10), "holder child did not take the commit lock in time"
    return child


def _second_notebook(nb_, name: str = "ACME-Q3"):
    """A second notebook beside nb_'s, with one copy carrying OLD as its origin. Returns an object with its root."""
    init(name, nb_.root.parent, nb_.registry, nb_.config)
    root = nb_.root.parent / name
    source = write_text(nb_.downloads / f"{name}.md", "second\n")
    add([str(source)], root, nb_.registry, nb_.config, origin=OLD, title="Second",
        accessed_at="2026-12-02T09:00:00+00:00")
    return SimpleNamespace(root=root)


def test_a_notebook_whose_commit_lock_is_held_is_reported_locked_and_the_run_goes_on(nb):
    other = _second_notebook(nb)
    child = _hold_commit_lock(nb.root)
    try:
        summary = migrate_origins.migrate([nb.root, other.root], [(OLD, NEW)], apply=True)
    finally:
        child.terminate()
        child.join(timeout=10)

    assert summary["locked"] == [str(nb.root)]
    assert summary["errors"] == []
    assert [record["notebook"] for record in summary["changed"]] == [str(other.root)]
    assert _uris(nb) == [OLD]
    assert _uris(other) == [NEW]


def test_the_verb_reports_a_locked_notebook_and_exits_1(cli_env, tmp_path, capsys):
    other = _second_notebook(cli_env)
    map_path = _write_map(tmp_path, f"{OLD}\t{NEW}\n")
    child = _hold_commit_lock(cli_env.root)
    try:
        code = cli.main(["migrate-origins", "--map", map_path, "--apply"])
    finally:
        child.terminate()
        child.join(timeout=10)

    out = capsys.readouterr().out
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert f"locked: {cli_env.root} is being committed; skipped" in out
    assert f"changed: {other.root} Resource-1  {OLD} -> {NEW}" in out
    assert _uris(cli_env) == [OLD]
    assert _uris(other) == [NEW]
