"""
Tests for the add-time mode and refresh origin of a resource (D100, decisions B, E and F): the index fields `cache` and
`refresh_uri` that add records for a new copy, the fork that carries them over, the legacy items that have neither,
and the rename of a non-cached pointer keyed by its pointer_hash.

No network is used: the page and origin claims are config checks (url_fetch.claim_connector_type), and the capture of
the inbox test goes through an httpx.MockTransport. The registry is notebook_fakes.FakeRegistry. pytest's tmp_path lies
under the system temporary folder, so the temporary-folder rule is tested with notebook._temp_roots monkeypatched.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import httpx
import pytest

from notebook_fakes import make_notebook, stub_origin_fetch, write_text
from ragnart import notebook
from ragnart.hashing import hash_file
from ragnart.notebook import (
    CACHE_CACHED,
    CACHE_NON_CACHED,
    _detect_renames,
    _fork_plan,
    _refresh_uri_for,
    _tracked_hash,
    add,
    commit,
    external_origin,
    page_origin,
    read_index,
    write_index,
)

PAGE = "https://example.test/reports/q2"
FETCHED = "2026-12-01T10:00:00+00:00"
HTML = b"<html><head><title>Quarterly report</title></head><body><p>Sales rose.</p></body></html>"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    return make_notebook(tmp_path, monkeypatch)


def _item(root, rel: str) -> dict:
    return next(item for item in read_index(root)["items"] if item["path"] == rel)


def _keep_temp_roots_outside_the_test(monkeypatch, *, roots: tuple[str, ...] = ()) -> None:
    """Make the temporary-folder rule see only `roots` (default: none), so tmp_path is an ordinary folder."""
    monkeypatch.setattr(notebook, "_temp_roots", lambda: roots)


def _transport():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, content=HTML)
    return httpx.MockTransport(handler)


# -- a new copy's fields ---------------------------------------------------------------------------------------------

def test_a_plain_add_of_a_file_is_cached_with_its_file_uri_as_refresh_origin(nb, monkeypatch):
    _keep_temp_roots_outside_the_test(monkeypatch)
    source = write_text(nb.downloads / "plan.md", "the plan\n")

    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

    item = _item(nb.root, "resources/plan.md")
    assert item["cache"] == CACHE_CACHED
    assert item["refresh_uri"] == Path(os.path.abspath(source)).as_uri()
    assert item["outcome"] == "pending"


def test_a_file_in_a_temporary_folder_is_cached_but_never_re_fetched(nb, monkeypatch):
    _keep_temp_roots_outside_the_test(monkeypatch, roots=(str(nb.downloads.resolve()),))
    source = write_text(nb.downloads / "scratch.md", "scratch\n")

    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

    item = _item(nb.root, "resources/scratch.md")
    assert item["cache"] == CACHE_CACHED
    assert "refresh_uri" not in item


def test_the_system_temporary_folder_is_a_temporary_root_by_default(nb):
    assert os.path.realpath(tempfile.gettempdir()) in notebook._temp_roots()
    # A path under /tmp is never re-fetched, whatever the environment (/tmp is a temporary root on every platform).
    assert _refresh_uri_for({"kind": "path", "path": "/tmp/plan.md"}, nb.root, nb.config, None) is None


def test_a_page_added_with_page_url_is_refreshed_from_its_url(nb):
    source = write_text(nb.downloads / "q2.html", "<p>page</p>\n")
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True, page_url=PAGE, fetched_at=FETCHED)

    item = _item(nb.root, "resources/q2.html")
    assert item["cache"] == CACHE_CACHED
    assert item["refresh_uri"] == PAGE


def test_a_page_no_connector_claims_gets_no_refresh_origin(nb):
    nb.config["web_connector"] = {"hosts": [], "exclude_hosts": []}
    source = write_text(nb.downloads / "q2.html", "<p>page</p>\n")
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True, page_url=PAGE, fetched_at=FETCHED)

    item = _item(nb.root, "resources/q2.html")
    assert item["cache"] == CACHE_CACHED
    assert "refresh_uri" not in item


def test_an_external_origin_a_connector_claims_is_its_refresh_uri(nb):
    nb.config["external_origins"] = {"schemes": ["https"]}
    source = write_text(nb.downloads / "doc.pdf", "%PDF\n")
    add(
        [str(source)], nb.root, nb.registry, nb.config, no_commit=True,
        origin="https://example.test/doc-1", parent=None, title=None, accessed_at=FETCHED,
    )

    item = _item(nb.root, "resources/doc.pdf")
    assert item["cache"] == CACHE_CACHED
    assert item["refresh_uri"] == "https://example.test/doc-1"


def test_a_legacy_item_gets_no_mode_field(nb, monkeypatch):
    # A file placed by hand and committed has no `cache` field: it is a legacy item, cached and never refreshed (E).
    _keep_temp_roots_outside_the_test(monkeypatch)
    write_text(nb.root / "resources" / "hand.md", "hand placed\n")
    notebook.commit(nb.root, nb.registry, nb.config)

    item = _item(nb.root, "resources/hand.md")
    assert item["outcome"] == "indexed"
    assert "cache" not in item
    assert "refresh_uri" not in item


def test_a_url_resource_gets_no_mode_field(nb):
    # A .url resource is re-checked by the registry's own .url path (D92): it is not a cached resource of this kind.
    shortcut = write_text(nb.downloads / "page.url", "[InternetShortcut]\nURL=https://example.test/x\n")
    add(
        [str(shortcut)], nb.root, nb.registry, nb.config, no_commit=True,
        url="https://example.test/x", accessed_at=FETCHED,
    )

    item = _item(nb.root, "resources/page.url")
    assert "cache" not in item
    assert "refresh_uri" not in item


# -- a kept inbox item -----------------------------------------------------------------------------------------------

def test_a_kept_inbox_page_is_refreshed_from_its_url(nb, monkeypatch):
    # A captured page lives in the inbox with a page origin: its URL is the refresh origin once it is kept (F).
    _keep_temp_roots_outside_the_test(monkeypatch)
    captured = notebook.capture(nb.root, PAGE, nb.config, transport=_transport())

    add([str(nb.root / captured["path"])], nb.root, nb.registry, nb.config, no_commit=True)

    item = _item(nb.root, f"resources/{captured['name']}")
    assert item["cache"] == CACHE_CACHED
    assert item["refresh_uri"] == PAGE


# -- the refresh-origin rule (_refresh_uri_for) ----------------------------------------------------------------------

def test_a_path_origin_inside_the_inbox_or_dropped_folder_is_not_refreshed(nb, monkeypatch):
    _keep_temp_roots_outside_the_test(monkeypatch)
    inbox_file = nb.root / "inbox" / "kept.pdf"
    dropped_file = nb.root / ".ragnart" / "dropped" / "gone.pdf"
    for path in (inbox_file, dropped_file):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF")
    for path in (inbox_file, dropped_file):
        origin = {"kind": "path", "path": str(path)}
        assert _refresh_uri_for(origin, nb.root, nb.config, None) is None


def test_an_indexed_item_draft_or_missing_origin_has_no_refresh_uri(nb):
    assert _refresh_uri_for(None, nb.root, nb.config, None) is None
    assert _refresh_uri_for({"kind": "item", "source_id": "s", "key": "k"}, nb.root, nb.config, None) is None
    assert _refresh_uri_for({"kind": "draft", "path": "drafts/x.md", "hash": "h", "promoted_at": "t"},
                            nb.root, nb.config, None) is None


def test_a_relative_path_origin_has_no_refresh_uri(nb, monkeypatch):
    _keep_temp_roots_outside_the_test(monkeypatch)
    assert _refresh_uri_for({"kind": "path", "path": "notes/a.md"}, nb.root, nb.config, None) is None


def test_a_page_origin_for_an_unclaimed_host_has_no_refresh_uri(nb):
    nb.config["web_connector"] = {"hosts": ["*.public.example"], "exclude_hosts": []}
    assert _refresh_uri_for(page_origin(PAGE, FETCHED), nb.root, nb.config, None) is None


def test_an_external_origin_no_connector_claims_has_no_refresh_uri(nb):
    origin = external_origin("sharepoint://site/doc-1", None, None, FETCHED)
    assert _refresh_uri_for(origin, nb.root, nb.config, None) is None


# -- the fork carries the fields -------------------------------------------------------------------------------------

def test_a_fork_carries_the_mode_and_refresh_origin_of_each_resource(nb, monkeypatch):
    _keep_temp_roots_outside_the_test(monkeypatch)
    source = write_text(nb.downloads / "plan.md", "the plan\n")
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)
    write_text(nb.root / "resources" / "hand.md", "hand placed\n")
    commit(nb.root, nb.registry, nb.config)

    items = {item["path"]: item for item in _fork_plan(nb.root, "home", False, False)["index"]["items"]}

    assert items["resources/plan.md"]["cache"] == CACHE_CACHED
    assert items["resources/plan.md"]["refresh_uri"] == Path(os.path.abspath(source)).as_uri()
    assert "cache" not in items["resources/hand.md"]
    assert "refresh_uri" not in items["resources/hand.md"]


# -- the rename of a non-cached pointer (_tracked_hash) --------------------------------------------------------------

def test_a_non_cached_item_is_tracked_by_its_pointer_hash():
    item = {"cache": CACHE_NON_CACHED, "pointer_hash": "ptr-digest", "content_hash": None}
    assert _tracked_hash(item) == "ptr-digest"
    assert _tracked_hash({"cache": CACHE_CACHED, "content_hash": "content"}) == "content"
    assert _tracked_hash({"content_hash": "legacy"}) == "legacy"


def test_a_renamed_pointer_pairs_with_its_vanished_item_by_pointer_hash(nb):
    write_text(nb.root / "resources" / "renamed.ptr", "https://example.test/a\n")
    digest = hash_file(str(nb.root / "resources" / "renamed.ptr"))[1]
    index = read_index(nb.root)
    item = notebook._new_item(index, "resources/old.ptr")
    notebook._set_fields(
        item, key=None, content_hash=None, outcome="indexed", cache=CACHE_NON_CACHED, pointer_hash=digest,
    )
    write_index(nb.root, index)

    files = {"resources/renamed.ptr": nb.root / "resources" / "renamed.ptr"}
    assert _detect_renames(files, read_index(nb.root)) == {"resources/renamed.ptr": item["label"]}


def test_a_renamed_pointer_keeps_its_label_through_commit(nb, monkeypatch):
    _keep_temp_roots_outside_the_test(monkeypatch)
    stub_origin_fetch(monkeypatch, {"https://example.test/a": b"fetched body\n"})
    old = write_text(nb.root / "resources" / "old.ptr", "https://example.test/a\n")
    commit(nb.root, nb.registry, nb.config)
    label = _item(nb.root, "resources/old.ptr")["label"]
    index = read_index(nb.root)
    item = next(entry for entry in index["items"] if entry["path"] == "resources/old.ptr")
    item["cache"] = CACHE_NON_CACHED
    write_index(nb.root, index)

    old.rename(nb.root / "resources" / "new.ptr")
    commit(nb.root, nb.registry, nb.config)

    moved = _item(nb.root, "resources/new.ptr")
    assert moved["label"] == label
    assert moved["cache"] == CACHE_NON_CACHED
