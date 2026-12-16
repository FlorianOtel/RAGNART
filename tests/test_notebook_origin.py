"""
Tests for the origin verb (D97, notebook.change_origin): one origin of a resource is added, removed or made primary in
its provenance file, under the commit lock. Nothing else changes: not the index, not the resource's file, not the other
origins. Placeholders only: example.invalid.
"""

from __future__ import annotations

import json

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart.notebook import NotebookError, add, change_origin, provenance_path, read_index

SCHEMES = frozenset({"https", "slack+https", "aya+file", "mail"})
THREAD = "slack+https://team.example.invalid/archives/C1/p1"
WIKI = "https://wiki.example.invalid/page/9"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.config["external_origins"] = {"schemes": sorted(SCHEMES)}
    source = write_text(notebook.downloads / "thread.md", "thread\n")
    add([str(source)], notebook.root, notebook.registry, notebook.config, origin=THREAD, title="Thread",
        accessed_at="2026-12-02T09:00:00+00:00")
    return notebook


def _record(nb, label="Resource-1") -> dict:
    return json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))


def _uris(nb, label="Resource-1") -> list[str]:
    return [origin["uri"] for origin in _record(nb, label)["origins"]]


def test_add_appends_the_origin_and_the_primary_stays_first(nb):
    index_before = read_index(nb.root)

    result = change_origin(nb.root, "Resource-1", add=WIKI, allowed_schemes=SCHEMES)

    assert result == {
        "label": "Resource-1",
        "outcome": "origin added",
        "uri": WIKI,
        "origins": [THREAD, WIKI],
        "primary": THREAD,
    }
    record = _record(nb)
    assert record["origin"] == record["origins"][0]
    assert record["origins"][1]["kind"] == "external"
    assert record["origins"][1]["uri"] == WIKI
    assert record["origins"][1]["accessed_at"]
    assert read_index(nb.root) == index_before


def test_add_as_primary_puts_the_new_origin_first(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, add_as_primary=True, allowed_schemes=SCHEMES)

    assert _uris(nb) == [WIKI, THREAD]
    assert _record(nb)["origin"]["uri"] == WIKI


def test_add_takes_the_given_title_and_accessed_at(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, title="Wiki page", accessed_at="2026-12-03T08:00:00+00:00",
                  allowed_schemes=SCHEMES)

    added = _record(nb)["origins"][1]
    assert added["title"] == "Wiki page"
    assert added["accessed_at"] == "2026-12-03T08:00:00+00:00"


def test_add_of_an_origin_already_recorded_is_refused_and_nothing_changes(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, allowed_schemes=SCHEMES)
    before = _record(nb)

    with pytest.raises(NotebookError, match="is already an origin of Resource-1"):
        change_origin(nb.root, "Resource-1", add="HTTPS://Wiki.Example.invalid/page/9", allowed_schemes=SCHEMES)

    assert _record(nb) == before


def test_add_with_a_scheme_not_allowed_is_refused(nb):
    with pytest.raises(NotebookError, match="is not in this registry's external_origins.schemes"):
        change_origin(nb.root, "Resource-1", add="sharepoint://site/doc-1", allowed_schemes=SCHEMES)

    assert _uris(nb) == [THREAD]


def test_add_of_a_composite_origin_with_a_bad_inner_url_is_refused(nb):
    with pytest.raises(NotebookError, match=r"is not <connector>\+<absolute URL>"):
        change_origin(nb.root, "Resource-1", add="slack+https:///archives/C1/p2", allowed_schemes=SCHEMES)

    assert _uris(nb) == [THREAD]


def test_title_and_accessed_at_go_only_with_add(nb):
    with pytest.raises(NotebookError, match="title, parent and accessed_at go only with add or update"):
        change_origin(nb.root, "Resource-1", remove=THREAD, title="x", allowed_schemes=SCHEMES)


def test_add_as_primary_goes_only_with_add(nb):
    with pytest.raises(NotebookError, match="add_as_primary goes only with add"):
        change_origin(nb.root, "Resource-1", primary=THREAD, add_as_primary=True, allowed_schemes=SCHEMES)


@pytest.mark.parametrize("given", [
    {},
    {"add": WIKI, "remove": THREAD},
    {"remove": THREAD, "primary": THREAD},
])
def test_exactly_one_of_add_remove_or_primary_is_required(nb, given):
    with pytest.raises(NotebookError, match="give exactly one of add, remove, primary or update"):
        change_origin(nb.root, "Resource-1", allowed_schemes=SCHEMES, **given)

    assert _uris(nb) == [THREAD]


def test_remove_drops_a_recorded_origin_and_keeps_the_others_in_order(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, allowed_schemes=SCHEMES)
    change_origin(nb.root, "Resource-1", add="mail://mailbox/AAMkADkyZ-1", allowed_schemes=SCHEMES)

    result = change_origin(nb.root, "Resource-1", remove=WIKI, allowed_schemes=SCHEMES)

    assert result["outcome"] == "origin removed"
    assert _uris(nb) == [THREAD, "mail://mailbox/AAMkADkyZ-1"]


def test_remove_matches_the_origin_as_identity_does(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, allowed_schemes=SCHEMES)

    result = change_origin(nb.root, "Resource-1", remove="HTTPS://WIKI.example.invalid/page/9", allowed_schemes=SCHEMES)

    assert result["outcome"] == "origin removed"
    assert _uris(nb) == [THREAD]


def test_remove_of_the_primary_makes_the_next_origin_primary(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, allowed_schemes=SCHEMES)

    change_origin(nb.root, "Resource-1", remove=THREAD, allowed_schemes=SCHEMES)

    assert _record(nb)["origin"]["uri"] == WIKI


def test_remove_of_the_last_origin_is_refused_and_nothing_changes(nb):
    with pytest.raises(NotebookError, match="is the last origin of Resource-1"):
        change_origin(nb.root, "Resource-1", remove=THREAD, allowed_schemes=SCHEMES)

    assert _uris(nb) == [THREAD]


def test_remove_of_an_origin_not_recorded_is_refused(nb):
    with pytest.raises(NotebookError, match="is not an origin of Resource-1; nothing was changed"):
        change_origin(nb.root, "Resource-1", remove=WIKI, allowed_schemes=SCHEMES)


def test_primary_moves_the_given_origin_to_the_front(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, allowed_schemes=SCHEMES)

    result = change_origin(nb.root, "Resource-1", primary=WIKI, allowed_schemes=SCHEMES)

    assert result["outcome"] == "now the primary origin"
    assert result["primary"] == WIKI
    assert _uris(nb) == [WIKI, THREAD]
    assert _record(nb)["origin"]["uri"] == WIKI


def test_a_copy_with_no_provenance_file_is_refused(nb):
    with pytest.raises(NotebookError, match="Resource-9 has no provenance file"):
        change_origin(nb.root, "Resource-9", add=WIKI, allowed_schemes=SCHEMES)


def test_an_orphan_provenance_entry_is_changed_without_restoring_its_file(nb):
    (nb.root / "resources" / "thread.md").unlink()

    change_origin(nb.root, "Resource-1", add=WIKI, allowed_schemes=SCHEMES)

    assert _uris(nb) == [THREAD, WIKI]
    assert not (nb.root / "resources" / "thread.md").exists()
