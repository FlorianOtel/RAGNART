"""
Tests for the fields of an external origin on the origin verb (LF-16, D97(f)): `--parent` goes with `--add`, and
`--update <uri>` sets `--title`, `--parent` and/or `--accessed-at` on a recorded external origin, changing nothing else.
Placeholders only: example.invalid.
"""

from __future__ import annotations

import json

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart.notebook import NotebookError, add, change_origin, commit, provenance_path, read_index, write_index

SCHEMES = frozenset({"https", "slack+https"})
THREAD = "slack+https://team.example.invalid/archives/C1/p1"
WIKI = "https://wiki.example.invalid/page/9"
CHANNEL = "slack+https://team.example.invalid/archives/C1"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.config["external_origins"] = {"schemes": sorted(SCHEMES)}
    source = write_text(notebook.downloads / "thread.md", "thread\n")
    add([str(source)], notebook.root, notebook.registry, notebook.config, origin=THREAD, title="Thread",
        accessed_at="2026-12-02T09:00:00+00:00")
    return notebook


def _record(nb) -> dict:
    return json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))


def _by_uri(nb, uri: str) -> dict:
    return next(origin for origin in _record(nb)["origins"] if origin.get("uri") == uri)


def test_add_with_a_parent_records_it_on_the_origin(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, parent=CHANNEL, title="Page 9", allowed_schemes=SCHEMES)

    origin = _by_uri(nb, WIKI)
    assert origin["kind"] == "external"
    assert origin["parent"] == CHANNEL
    assert origin["title"] == "Page 9"


def test_add_with_a_malformed_parent_is_refused_and_nothing_changes(nb):
    before = _record(nb)

    with pytest.raises(NotebookError, match="--parent 'not a uri' is not a URI"):
        change_origin(nb.root, "Resource-1", add=WIKI, parent="not a uri", allowed_schemes=SCHEMES)

    assert _record(nb) == before


def test_add_with_a_composite_parent_without_an_absolute_url_is_refused(nb):
    with pytest.raises(NotebookError, match="--parent 'slack\\+x://no-url'"):
        change_origin(nb.root, "Resource-1", add=WIKI, parent="slack+x://no-url", allowed_schemes=SCHEMES)
    assert [origin["uri"] for origin in _record(nb)["origins"]] == [THREAD]


def test_update_sets_the_title_and_changes_nothing_else(nb):
    before = _record(nb)

    result = change_origin(nb.root, "Resource-1", update=THREAD, title="Renamed thread", allowed_schemes=SCHEMES)

    assert result == {
        "label": "Resource-1", "outcome": "origin updated", "uri": THREAD, "origins": [THREAD], "primary": THREAD,
    }
    after = _record(nb)
    assert after["origins"][0] == {**before["origins"][0], "title": "Renamed thread"}
    assert after["origin"] == after["origins"][0]
    assert after["path"] == before["path"]
    assert after["added_at"] == before["added_at"]


def test_update_sets_the_parent_and_the_accessed_at_together(nb):
    change_origin(nb.root, "Resource-1", update=THREAD, parent=CHANNEL,
                  accessed_at="2026-12-05T10:00:00+00:00", allowed_schemes=SCHEMES)

    origin = _by_uri(nb, THREAD)
    assert origin["parent"] == CHANNEL
    assert origin["accessed_at"] == "2026-12-05T10:00:00+00:00"
    assert origin["title"] == "Thread"


def test_update_leaves_the_other_origins_and_their_order_as_they_are(nb):
    change_origin(nb.root, "Resource-1", add=WIKI, allowed_schemes=SCHEMES)
    before_wiki = _by_uri(nb, WIKI)

    change_origin(nb.root, "Resource-1", update=THREAD, title="Renamed", allowed_schemes=SCHEMES)

    assert [origin["uri"] for origin in _record(nb)["origins"]] == [THREAD, WIKI]
    assert _by_uri(nb, WIKI) == before_wiki


def test_update_with_a_malformed_parent_is_refused_and_nothing_changes(nb):
    before = _record(nb)

    with pytest.raises(NotebookError, match="--parent 'bad' is not a URI"):
        change_origin(nb.root, "Resource-1", update=THREAD, parent="bad", allowed_schemes=SCHEMES)

    assert _record(nb) == before


def test_update_with_no_field_is_refused(nb):
    with pytest.raises(NotebookError, match="update needs a field to set"):
        change_origin(nb.root, "Resource-1", update=THREAD, allowed_schemes=SCHEMES)


def test_update_of_a_uri_that_is_not_recorded_is_refused(nb):
    before = _record(nb)

    with pytest.raises(NotebookError, match="is not an origin of Resource-1; nothing was changed"):
        change_origin(nb.root, "Resource-1", update=WIKI, title="Nope", allowed_schemes=SCHEMES)

    assert _record(nb) == before


def test_update_of_a_page_origin_is_refused(nb):
    # A web page origin has a url, not a title, parent or accessed_at: only an external origin takes an update.
    nb.add_resource("page.md", "page\n", page_url="https://example.invalid/page/3")
    before = read_index(nb.root)

    with pytest.raises(NotebookError, match="is not an external origin"):
        change_origin(nb.root, "Resource-2", update="https://example.invalid/page/3", title="x",
                      allowed_schemes=SCHEMES)
    assert read_index(nb.root) == before


def test_update_works_on_an_orphan_provenance_entry_without_restoring_it(nb):
    # The copy's index item is gone and its file is gone: the provenance entry is an orphan (C5).
    (nb.root / "resources" / "thread.md").unlink()
    index = read_index(nb.root)
    index["items"] = [item for item in index["items"] if item["label"] != "Resource-1"]
    write_index(nb.root, index)

    change_origin(nb.root, "Resource-1", update=THREAD, title="Orphan thread", allowed_schemes=SCHEMES)

    assert _by_uri(nb, THREAD)["title"] == "Orphan thread"
    assert not (nb.root / "resources" / "thread.md").exists()
    assert [item["label"] for item in read_index(nb.root)["items"]] == []


def test_update_needs_exactly_one_mode(nb):
    with pytest.raises(NotebookError, match="exactly one of add, remove, primary or update"):
        change_origin(nb.root, "Resource-1", update=THREAD, remove=THREAD, title="x", allowed_schemes=SCHEMES)


def test_parent_goes_only_with_add_or_update(nb):
    with pytest.raises(NotebookError, match="go only with add or update"):
        change_origin(nb.root, "Resource-1", remove=THREAD, parent=CHANNEL, allowed_schemes=SCHEMES)


def test_an_update_does_not_change_the_index(nb):
    commit(nb.root, nb.registry, nb.config)
    before = read_index(nb.root)

    change_origin(nb.root, "Resource-1", update=THREAD, title="Renamed", allowed_schemes=SCHEMES)

    assert read_index(nb.root) == before
