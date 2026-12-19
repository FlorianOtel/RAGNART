"""
Tests for commit --refresh of cached resources, and the missing and stale origin outcomes of a commit (D100, step 9).

A cached resource with a refresh URI is fetched again by a whole-folder commit with refresh: a changed origin replaces its
copy under the same label; an unchanged one is not uploaded; a gone origin keeps the copy and is reported missing (exit 1);
a transient failure, or a type change, is reported stale (exit 0). A non-cached pointer a registry refused is fetched
again only by refresh or when its pointer changes. A broken symbolic link is a missing origin, not a file that changed.

The origin fetch is replaced by notebook_fakes.stub_origin_fetch (no network). The registry is FakeRegistry. pytest's
tmp_path lies under the system temporary folder, so notebook._temp_roots is monkeypatched where it matters.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from notebook_fakes import PROJECT_NAME, make_notebook, stub_origin_fetch, write_text
from ragnart import cli, notebook
from ragnart.notebook import CACHE_CACHED, add, commit, read_index, write_index
from ragnart.origin_fetch import STATE_MISSING, STATE_STALE, OriginFetchError

PAGE = "https://example.test/reports/q2"
POINTER_URI = "https://example.test/a"
FIRST = b"<html><body>first</body></html>\n"
SECOND = b"<html><body>second</body></html>\n"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    monkeypatch.setattr(notebook, "_temp_roots", lambda: ())
    return make_notebook(tmp_path, monkeypatch)


def _item(root: Path, rel: str) -> dict:
    return next(item for item in read_index(root)["items"] if item["path"] == rel)


def _md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def _cached_page(nb, monkeypatch, name: str = "q2.html", data: bytes = FIRST) -> str:
    """Add a page cached with its URL as refresh origin, commit it, and return its resources/ path."""
    source = write_text(nb.downloads / name, "")
    source.write_bytes(data)
    add([str(source)], nb.root, nb.registry, nb.config, page_url=PAGE, fetched_at="2026-12-01T10:00:00+00:00")
    rel = f"resources/{name}"
    assert _item(nb.root, rel)["cache"] == CACHE_CACHED
    assert _item(nb.root, rel)["refresh_uri"] == PAGE
    return rel


def _row(result: dict, rel: str) -> dict:
    return next(row for row in result["files"] if row["path"] == rel)


def _uploads(nb, monkeypatch) -> list[str]:
    keys: list[str] = []
    original = nb.registry.upsert_bytes

    def recording(path, key, file_type, **kwargs):
        keys.append(key)
        return original(path, key, file_type, **kwargs)

    monkeypatch.setattr(nb.registry, "upsert_bytes", recording)
    return keys


# -- a changed origin replaces the copy ------------------------------------------------------------------------------

def test_a_changed_origin_replaces_the_copy_under_the_same_label_and_is_indexed_again(nb, monkeypatch):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    label = _item(nb.root, rel)["label"]
    fetches = stub_origin_fetch(monkeypatch, {PAGE: (SECOND, "html")})

    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    assert fetches == [PAGE]
    assert (nb.root / rel).read_bytes() == SECOND
    item = _item(nb.root, rel)
    assert item["label"] == label
    assert item["content_hash"] == _md5(SECOND)
    assert item["outcome"] == "indexed"
    assert "fetch_state" not in item
    assert "fetched_at" in item
    assert nb.registry.held[item["key"]] == _md5(SECOND)
    assert _row(result, rel)["outcome"] == "indexed"


def test_an_unchanged_origin_is_fetched_but_not_uploaded_again(nb, monkeypatch):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    uploads = _uploads(nb, monkeypatch)
    fetches = stub_origin_fetch(monkeypatch, {PAGE: (FIRST, "html")})

    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    assert fetches == [PAGE]
    assert uploads == []
    assert _item(nb.root, rel)["content_hash"] == _md5(FIRST)
    assert "fetched_at" in _item(nb.root, rel)
    assert not any(row["path"] == rel for row in result["files"])


def test_a_plain_commit_does_not_fetch_a_cached_origin(nb, monkeypatch):
    _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    fetches = stub_origin_fetch(monkeypatch, {})

    commit(nb.root, nb.registry, nb.config)

    assert fetches == []


# -- a failed fetch keeps the copy --------------------------------------------------------------------------------

def test_a_gone_origin_keeps_the_copy_and_is_missing_and_unclean(nb, monkeypatch, capsys):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    before = _item(nb.root, rel)
    stub_origin_fetch(monkeypatch, {PAGE: OriginFetchError(STATE_MISSING, "HTTP 404 for " + PAGE)})

    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    assert (nb.root / rel).read_bytes() == FIRST
    item = _item(nb.root, rel)
    assert item["outcome"] == "indexed"
    assert item["content_hash"] == before["content_hash"]
    assert item["fetch_state"] == STATE_MISSING
    assert item["fetch_reason"] == "origin gone: HTTP 404 for " + PAGE
    assert "fetch_checked_at" in item
    assert _row(result, rel)["outcome"] == STATE_MISSING
    assert result["counts"][STATE_MISSING] == 1
    assert result["counts"]["failed"] == 0
    assert cli._print_commit_result(result) is True
    assert "missing 1" in capsys.readouterr().out


def test_a_lost_registry_key_refreshed_into_a_stale_origin_stays_stale_after_the_commit(nb, monkeypatch):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    key = _item(nb.root, rel)["key"]
    nb.registry.held.pop(key)
    stub_origin_fetch(monkeypatch, {PAGE: OriginFetchError(STATE_STALE, "HTTP 503 for " + PAGE)})

    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    assert STATE_STALE in [row["outcome"] for row in result["files"] if row["path"] == rel]
    assert result["counts"][STATE_STALE] == 1
    item = _item(nb.root, rel)
    assert item["outcome"] == "indexed"
    assert item["fetch_state"] == STATE_STALE
    assert item["fetch_reason"] == "origin not fetched: HTTP 503 for " + PAGE


def test_a_transient_failure_is_stale_and_clean_and_a_later_fetch_clears_it(nb, monkeypatch, capsys):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    stub_origin_fetch(monkeypatch, {PAGE: OriginFetchError(STATE_STALE, "HTTP 503 for " + PAGE)})

    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    assert _item(nb.root, rel)["fetch_state"] == STATE_STALE
    assert _row(result, rel)["outcome"] == STATE_STALE
    assert result["counts"][STATE_STALE] == 1
    assert cli._print_commit_result(result) is False
    assert "stale 1" in capsys.readouterr().out

    stub_origin_fetch(monkeypatch, {PAGE: (FIRST, "html")})
    commit(nb.root, nb.registry, nb.config, refresh=True)
    assert "fetch_state" not in _item(nb.root, rel)


def test_a_multi_part_origin_refused_by_the_fetch_is_stale(nb, monkeypatch):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    reason = f"multi-part origins are not built yet: {PAGE} returned 2 fragments"
    stub_origin_fetch(monkeypatch, {PAGE: OriginFetchError(STATE_STALE, reason)})

    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    item = _item(nb.root, rel)
    assert item["fetch_state"] == STATE_STALE
    assert item["fetch_reason"] == "origin not fetched: " + reason
    assert (nb.root / rel).read_bytes() == FIRST
    assert result["counts"]["failed"] == 0


def test_a_type_change_keeps_the_copy_and_is_stale_with_the_reason_naming_both_types(nb, monkeypatch):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    stub_origin_fetch(monkeypatch, {PAGE: (b"plain now\n", "md")})

    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    item = _item(nb.root, rel)
    assert (nb.root / rel).read_bytes() == FIRST
    assert item["content_hash"] == _md5(FIRST)
    assert item["fetch_state"] == STATE_STALE
    assert item["fetch_reason"] == (
        "the origin now delivers a md file but the copy is html; re-add it to replace it"
    )
    assert _row(result, rel)["outcome"] == STATE_STALE


# -- what is never fetched -------------------------------------------------------------------------------------------

def test_a_copy_from_a_temporary_folder_is_never_fetched(nb, monkeypatch):
    monkeypatch.setattr(notebook, "_temp_roots", lambda: (str(nb.downloads.resolve()),))
    source = write_text(nb.downloads / "scratch.md", "scratch\n")
    add([str(source)], nb.root, nb.registry, nb.config)
    fetches = stub_origin_fetch(monkeypatch, {})

    commit(nb.root, nb.registry, nb.config, refresh=True)

    assert fetches == []
    assert "refresh_uri" not in _item(nb.root, "resources/scratch.md")


def test_a_legacy_item_with_no_cache_field_is_never_refreshed(nb, monkeypatch):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    index = read_index(nb.root)
    item = next(item for item in index["items"] if item["path"] == rel)
    item.pop("cache")
    item.pop("refresh_uri")
    write_index(nb.root, index)
    fetches = stub_origin_fetch(monkeypatch, {})

    commit(nb.root, nb.registry, nb.config, refresh=True)

    assert fetches == []


def test_a_partial_commit_never_refreshes(nb, monkeypatch):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    fetches = stub_origin_fetch(monkeypatch, {})

    commit(nb.root, nb.registry, nb.config, only={rel}, refresh=True)

    assert fetches == []


def test_a_pointer_the_registry_refused_is_not_fetched_by_a_plain_commit(nb, monkeypatch):
    write_text(nb.root / "resources" / "a.ptr", f"{POINTER_URI}\n")
    stub_origin_fetch(monkeypatch, {POINTER_URI: FIRST})
    commit(nb.root, nb.registry, nb.config)
    index = read_index(nb.root)
    item = next(item for item in index["items"] if item["path"] == "resources/a.ptr")
    item["outcome"] = "refused"
    item["reason"] = "not admitted"
    write_index(nb.root, index)

    fetches = stub_origin_fetch(monkeypatch, {POINTER_URI: FIRST})
    commit(nb.root, nb.registry, nb.config)
    assert fetches == []

    commit(nb.root, nb.registry, nb.config, refresh=True)
    assert fetches == [POINTER_URI]


# -- a broken symbolic link ----------------------------------------------------------------------------------------

def test_a_link_whose_target_is_gone_is_missing_and_its_copy_is_kept(nb, monkeypatch):
    target = write_text(nb.downloads / "target.md", "linked text\n")
    link = nb.root / "resources" / "link.md"
    os.symlink(target, link)
    commit(nb.root, nb.registry, nb.config)
    indexed = _item(nb.root, "resources/link.md")
    assert indexed["outcome"] == "indexed"
    target.unlink()

    result = commit(nb.root, nb.registry, nb.config)

    assert result["skipped"] == []
    row = _row(result, "resources/link.md")
    assert row["outcome"] == STATE_MISSING
    assert row["reason"] == "the link's target is gone; the last indexed copy is kept"
    item = _item(nb.root, "resources/link.md")
    assert item["fetch_state"] == STATE_MISSING
    assert item["content_hash"] == indexed["content_hash"]
    assert nb.registry.held[item["key"]] == indexed["content_hash"]


def test_a_restored_link_with_the_same_bytes_clears_its_missing_state(nb, monkeypatch):
    target = write_text(nb.downloads / "target.md", "linked text\n")
    link = nb.root / "resources" / "link.md"
    os.symlink(target, link)
    commit(nb.root, nb.registry, nb.config)
    indexed = _item(nb.root, "resources/link.md")
    target.unlink()
    commit(nb.root, nb.registry, nb.config)
    assert _item(nb.root, "resources/link.md")["fetch_state"] == STATE_MISSING

    target.write_text("linked text\n", encoding="utf-8")
    result = commit(nb.root, nb.registry, nb.config)

    assert not any(row["path"] == "resources/link.md" for row in result["files"])
    item = _item(nb.root, "resources/link.md")
    assert "fetch_state" not in item
    assert "fetch_reason" not in item
    assert item["outcome"] == "indexed"
    assert item["content_hash"] == indexed["content_hash"]


def test_a_restored_link_with_changed_bytes_is_indexed_again_and_its_missing_state_cleared(nb, monkeypatch):
    target = write_text(nb.downloads / "target.md", "linked text\n")
    link = nb.root / "resources" / "link.md"
    os.symlink(target, link)
    commit(nb.root, nb.registry, nb.config)
    target.unlink()
    commit(nb.root, nb.registry, nb.config)
    assert _item(nb.root, "resources/link.md")["fetch_state"] == STATE_MISSING

    target.write_text("changed text\n", encoding="utf-8")
    commit(nb.root, nb.registry, nb.config)

    item = _item(nb.root, "resources/link.md")
    assert "fetch_state" not in item
    assert item["outcome"] == "indexed"
    assert item["content_hash"] == _md5(b"changed text\n")
    assert nb.registry.held[item["key"]] == _md5(b"changed text\n")


def test_a_file_that_changed_while_it_was_read_is_still_skipped(nb, monkeypatch):
    write_text(nb.root / "resources" / "moving.md", "text\n")
    monkeypatch.setattr(notebook, "_hash_if_unchanged", lambda path: None)

    result = commit(nb.root, nb.registry, nb.config)

    assert result["skipped"] == ["resources/moving.md"]
    assert not any(row["path"] == "resources/moving.md" for row in result["files"])


# -- the printed result --------------------------------------------------------------------------------------------

def test_the_summary_names_no_origin_count_when_there_is_none(nb, capsys):
    write_text(nb.root / "resources" / "plain.md", "plain\n")
    result = commit(nb.root, nb.registry, nb.config)

    assert cli._print_commit_result(result) is False
    out = capsys.readouterr().out
    assert out.rstrip().splitlines()[-1] == (
        f"commit {PROJECT_NAME}: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0"
    )


def test_the_summary_names_the_origin_counts_only_when_non_zero(nb, monkeypatch, capsys):
    rel = _cached_page(nb, monkeypatch)
    commit(nb.root, nb.registry, nb.config)
    stub_origin_fetch(monkeypatch, {PAGE: OriginFetchError(STATE_STALE, "HTTP 503")})
    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    cli._print_commit_result(result)
    out = capsys.readouterr().out
    assert f"{_item(nb.root, rel)['label']}  stale  {rel}" in out
    assert out.rstrip().splitlines()[-1].endswith(", stale 1")
    assert "missing" not in out.rstrip().splitlines()[-1]

