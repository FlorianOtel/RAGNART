"""
Tests for `ragnart origin <label>` (D97): the flags it takes (usage errors exit 2), the refusals it prints (exit 1), and
the one line it prints for a change. Placeholders only: example.invalid.
"""

from __future__ import annotations

import json

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import cli
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import add, commit, provenance_path

THREAD = "slack+https://team.example.invalid/archives/C1/p1"
WIKI = "https://wiki.example.invalid/page/9"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.config["external_origins"] = {"schemes": ["https", "slack+https"]}
    source = write_text(notebook.downloads / "thread.md", "thread\n")
    add([str(source)], notebook.root, notebook.registry, notebook.config, origin=THREAD, title="Thread",
        accessed_at="2026-12-02T09:00:00+00:00")
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: notebook.config)
    monkeypatch.chdir(notebook.root)
    return notebook


def _origins(nb) -> list[str]:
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    return [origin["uri"] for origin in record["origins"]]


def test_add_prints_the_outcome_and_records_the_origin(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", WIKI])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == f"origin added: Resource-1 {WIKI}\n"
    assert _origins(nb) == [THREAD, WIKI]


def test_add_with_a_bare_primary_makes_the_added_origin_first(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", WIKI, "--primary"])

    assert code == cli.EXIT_OK
    assert _origins(nb) == [WIKI, THREAD]


def test_add_takes_a_title_and_an_accessed_at(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", WIKI, "--title", "Wiki page",
                     "--accessed-at", "2026-12-03T08:00:00+00:00"])

    assert code == cli.EXIT_OK
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origins"][1]["title"] == "Wiki page"
    assert record["origins"][1]["accessed_at"] == "2026-12-03T08:00:00+00:00"


def test_remove_prints_the_outcome_and_drops_the_origin(nb, capsys):
    cli.main(["origin", "Resource-1", "--add", WIKI])
    capsys.readouterr()

    code = cli.main(["origin", "Resource-1", "--remove", WIKI])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == f"origin removed: Resource-1 {WIKI}\n"
    assert _origins(nb) == [THREAD]


def test_a_bare_primary_uri_moves_the_origin_to_the_front(nb, capsys):
    cli.main(["origin", "Resource-1", "--add", WIKI])
    capsys.readouterr()

    code = cli.main(["origin", "Resource-1", "--primary", WIKI])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == f"now the primary origin: Resource-1 {WIKI}\n"
    assert _origins(nb) == [WIKI, THREAD]


def test_no_flag_is_a_usage_error_with_exit_two(nb, capsys):
    code = cli.main(["origin", "Resource-1"])

    assert code == 2
    assert "give exactly one of --add URI, --remove URI, --primary URI or --update URI" in capsys.readouterr().err


def test_two_flags_are_a_usage_error_with_exit_two(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", WIKI, "--remove", THREAD])

    assert code == 2
    assert _origins(nb) == [THREAD]


def test_a_bare_primary_without_add_is_a_usage_error(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--primary"])

    assert code == 2
    assert "--primary with no URI goes with --add" in capsys.readouterr().err


def test_title_without_add_is_a_usage_error(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--remove", THREAD, "--title", "x"])

    assert code == 2
    assert "--title, --parent and --accessed-at go only with --add or --update" in capsys.readouterr().err


def test_a_malformed_accessed_at_is_a_usage_error(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", WIKI, "--accessed-at", "yesterday"])

    assert code == 2
    assert "is not an ISO-8601 time with a UTC offset" in capsys.readouterr().err


def test_removing_the_last_origin_is_refused_with_exit_one(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--remove", THREAD])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    captured = capsys.readouterr()
    assert captured.err.startswith("ragnart: refused: ")
    assert "is the last origin of Resource-1" in captured.err
    assert captured.out == ""
    assert _origins(nb) == [THREAD]


def test_an_add_outside_the_allowed_schemes_is_refused_with_exit_one(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", "sharepoint://site/doc-1"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "is not in this registry's external_origins.schemes" in capsys.readouterr().err
    assert _origins(nb) == [THREAD]


def test_outside_a_notebook_the_verb_is_refused_with_exit_one(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)

    code = cli.main(["origin", "Resource-1", "--add", WIKI])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert capsys.readouterr().err.startswith("ragnart: refused: not inside a ragnart project")


def test_origin_add_on_a_hand_placed_resource_with_no_provenance_prints_the_outcome(nb, capsys):
    # LF-16: a file placed by hand and committed has no provenance file; the origin verb records its first origin.
    write_text(nb.root / "resources" / "hand.md", "hand\n")
    commit(nb.root, nb.registry, nb.config)
    assert cli.main(["origin", "Resource-2", "--add", WIKI]) == cli.EXIT_OK
    assert capsys.readouterr().out == f"origin added: Resource-2 {WIKI}\n"
    record = json.loads(provenance_path(nb.root, "Resource-2").read_text(encoding="utf-8"))
    assert [origin["uri"] for origin in record["origins"]] == [WIKI]
    assert record["path"] == "resources/hand.md"


def test_add_with_a_parent_prints_the_outcome_and_records_the_parent(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", WIKI, "--parent", "slack+https://team.example.invalid/archives/C1"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == f"origin added: Resource-1 {WIKI}\n"
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    added = next(origin for origin in record["origins"] if origin["uri"] == WIKI)
    assert added["parent"] == "slack+https://team.example.invalid/archives/C1"


def test_a_malformed_parent_is_refused_with_exit_one_and_nothing_changes(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", WIKI, "--parent", "not a uri"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "--parent 'not a uri' is not a URI" in capsys.readouterr().err
    assert _origins(nb) == [THREAD]


def test_update_prints_the_outcome_and_sets_the_title(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--update", THREAD, "--title", "Renamed"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == f"origin updated: Resource-1 {THREAD}\n"
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origins"][0]["title"] == "Renamed"
    assert _origins(nb) == [THREAD]


def test_update_with_no_field_is_refused_with_exit_one(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--update", THREAD])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "update needs a field to set" in capsys.readouterr().err


def test_update_of_a_uri_that_is_not_recorded_is_refused_with_exit_one(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--update", WIKI, "--title", "x"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert f"{WIKI} is not an origin of Resource-1" in capsys.readouterr().err


def test_update_with_add_is_a_usage_error_with_exit_two(nb, capsys):
    code = cli.main(["origin", "Resource-1", "--add", WIKI, "--update", THREAD, "--title", "x"])

    assert code == 2
