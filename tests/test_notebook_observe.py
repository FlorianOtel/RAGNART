"""
notebook.observe (`ragnart observe`, D92(b), (c), (e)): the target time of a resource or a draft is recorded in the
index under the commit lock; a refusal writes nothing. The notebook comes from notebook_fakes, with no network.
"""

from __future__ import annotations

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import notebook
from ragnart.notebook import NotebookError, read_index

MODIFIED = "2026-12-13T08:30:00+00:00"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    return make_notebook(tmp_path, monkeypatch)


def _external_resource(nb, name: str = "memo.md") -> str:
    """Add a file with an external (mail) origin as a resource; return its relative path."""
    nb.config["external_origins"] = {"schemes": ["mail"]}
    source = write_text(nb.downloads / name, f"{name}\n")
    notebook.add(
        [str(source)], nb.root, nb.registry, nb.config,
        origin="mail://box/msg-1", title="Memo", accessed_at="2026-12-10T09:00:00+00:00",
    )
    return f"resources/{name}"


def _plain_resource(nb, name: str = "plain.md") -> str:
    nb.add_resource(name, "plain\n")
    return f"resources/{name}"


def _item(nb, rel: str) -> dict:
    return next(item for item in read_index(nb.root)["items"] if item["path"] == rel)


def test_observing_a_resource_with_an_external_origin_records_its_target_time(nb):
    rel = _external_resource(nb)
    result = notebook.observe(nb.root, rel, MODIFIED, '"v7"')
    item = _item(nb, rel)
    assert item["target_modified_at"] == MODIFIED
    assert item["target_version"] == '"v7"'
    assert item["observed_at"]
    assert result == {
        "kind": "resource", "path": rel, "label": item["label"],
        "target_modified_at": MODIFIED, "target_version": '"v7"',
    }


def test_the_observation_persists_and_leaves_the_resource_change_time_alone(nb):
    rel = _external_resource(nb)
    before = read_index(nb.root).get("resources_changed_at")
    notebook.observe(nb.root, rel, MODIFIED)
    index = read_index(nb.root)
    assert index["resources_changed_at"] == before
    assert _item(nb, rel)["target_modified_at"] == MODIFIED
    assert _item(nb, rel)["target_version"] is None


def test_a_later_observation_replaces_the_earlier_one(nb):
    rel = _external_resource(nb)
    notebook.observe(nb.root, rel, MODIFIED, "v1")
    notebook.observe(nb.root, rel, "2026-12-14T10:00:00+00:00", None)
    assert _item(nb, rel)["target_modified_at"] == "2026-12-14T10:00:00+00:00"
    assert _item(nb, rel)["target_version"] is None


def test_a_resource_with_no_external_origin_and_no_url_is_refused_and_nothing_is_written(nb):
    rel = _plain_resource(nb)
    before = read_index(nb.root)
    with pytest.raises(NotebookError, match="no external or page origin"):
        notebook.observe(nb.root, rel, MODIFIED)
    assert read_index(nb.root) == before


def test_a_url_resource_is_observed_without_an_external_origin(nb):
    rel = "resources/link.url"
    write_text(nb.root / rel, "[InternetShortcut]\nURL=https://public.example/page\n")
    notebook.commit(nb.root, nb.registry, nb.config)
    notebook.observe(nb.root, rel, MODIFIED, '"etag-1"')
    assert _item(nb, rel)["target_modified_at"] == MODIFIED
    assert _item(nb, rel)["target_version"] == '"etag-1"'


def test_a_remote_url_draft_is_recorded_under_drafts_and_no_item_is_created(nb):
    rel = "drafts/remote.url"
    write_text(nb.root / rel, "[InternetShortcut]\nURL=https://public.example/doc\n")
    result = notebook.observe(nb.root, rel, MODIFIED, "cTag-9")
    index = read_index(nb.root)
    assert index["drafts"][rel]["target_modified_at"] == MODIFIED
    assert index["drafts"][rel]["target_version"] == "cTag-9"
    assert index["drafts"][rel]["observed_at"]
    assert all(item["path"] != rel for item in index["items"])
    assert result["kind"] == "draft" and result["label"] is None


def test_a_local_draft_that_is_not_a_url_is_refused(nb):
    write_text(nb.root / "drafts" / "notes.md", "draft\n")
    with pytest.raises(NotebookError, match="local draft"):
        notebook.observe(nb.root, "drafts/notes.md", MODIFIED)
    assert read_index(nb.root)["drafts"] == {}


def test_a_draft_that_is_not_a_file_is_refused(nb):
    with pytest.raises(NotebookError, match="not a file"):
        notebook.observe(nb.root, "drafts/gone.url", MODIFIED)
    assert read_index(nb.root)["drafts"] == {}


def test_a_path_that_is_neither_a_resource_nor_a_draft_is_refused(nb):
    write_text(nb.root / "inbox" / "item.md", "x\n")
    with pytest.raises(NotebookError, match="neither a resource nor a draft"):
        notebook.observe(nb.root, "inbox/item.md", MODIFIED)


def test_a_resource_path_that_the_index_does_not_hold_is_refused(nb):
    with pytest.raises(NotebookError, match="not an indexed resource"):
        notebook.observe(nb.root, "resources/never-added.md", MODIFIED)


def test_draft_target_reads_the_recorded_draft_and_none_for_an_index_without_the_drafts_key(nb):
    rel = "drafts/remote.url"
    write_text(nb.root / rel, "[InternetShortcut]\nURL=https://public.example/doc\n")
    notebook.observe(nb.root, rel, MODIFIED)
    index = read_index(nb.root)
    assert notebook._draft_target(index, rel)["target_modified_at"] == MODIFIED
    assert notebook._draft_target(index, "drafts/other.url") is None
    del index["drafts"]
    assert notebook._draft_target(index, rel) is None
