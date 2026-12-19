"""
Tests for commit's first fetch and change fetch of a non-cached pointer (D100, step 8): a resources/ .ptr holds an
origin's URI, and commit fetches the origin through its connector, uploads the fetched bytes under the pointer's key
with the fetched file type, and records the pointer hash and the fetched content hash on the index item.

The origin fetch is replaced by notebook_fakes.stub_origin_fetch (no network). The registry is FakeRegistry, with its
upload wrapped so the test can read the bytes and the file type the registry was given. pytest's tmp_path lies under the
system temporary folder, so the temporary-folder rule is switched off by monkeypatching notebook._temp_roots.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from notebook_fakes import make_notebook, stub_origin_fetch, write_text
from ragnart import notebook
from ragnart.notebook import CACHE_NON_CACHED, add_non_cached, commit, read_index
from ragnart.origin_fetch import STATE_MISSING, STATE_STALE, OriginFetchError

URI = "https://example.test/a"
OTHER_URI = "https://example.test/b"
FETCHED = b"<html><body>fetched page</body></html>\n"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    monkeypatch.setattr(notebook, "_temp_roots", lambda: ())
    return make_notebook(tmp_path, monkeypatch)


def _item(root: Path, rel: str) -> dict:
    return next(item for item in read_index(root)["items"] if item["path"] == rel)


def _record_uploads(nb, monkeypatch) -> list[tuple[str, str, bytes]]:
    """Wrap the fake registry's upload so each (key, file type, bytes) it is given is recorded."""
    uploads: list[tuple[str, str, bytes]] = []
    original = nb.registry.upsert_bytes

    def recording(path, key, file_type, **kwargs):
        uploads.append((key, file_type, Path(path).read_bytes()))
        return original(path, key, file_type, **kwargs)

    monkeypatch.setattr(nb.registry, "upsert_bytes", recording)
    return uploads


def _pointer(nb, uri: str = URI, name: str = "a.ptr") -> Path:
    return write_text(nb.root / "resources" / name, f"{uri}\n")


# -- the first fetch -------------------------------------------------------------------------------------------------

def test_the_first_fetch_uploads_the_fetched_bytes_under_the_pointer_key_with_its_file_type(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {URI: (FETCHED, "html")})
    uploads = _record_uploads(nb, monkeypatch)
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)

    result = commit(nb.root, nb.registry, nb.config)

    assert fetches == [URI]
    item = _item(nb.root, "resources/example-test-a.ptr")
    assert uploads == [(item["key"], "html", FETCHED)]
    assert item["key"].endswith("/resources/example-test-a.ptr")
    assert item["outcome"] == "indexed"
    assert item["cache"] == CACHE_NON_CACHED
    assert item["content_hash"] is not None
    assert item["pointer_hash"] is not None and item["pointer_hash"] != item["content_hash"]
    assert result["counts"]["indexed"] == 1


def test_a_hand_placed_pointer_with_no_index_item_is_fetched_not_uploaded_as_its_bytes(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {URI: FETCHED})
    uploads = _record_uploads(nb, monkeypatch)
    _pointer(nb)

    commit(nb.root, nb.registry, nb.config)

    assert fetches == [URI]
    assert [file_type for _key, file_type, _data in uploads] == ["md"]
    assert [data for _key, _file_type, data in uploads] == [FETCHED]
    item = _item(nb.root, "resources/a.ptr")
    assert item["cache"] == CACHE_NON_CACHED
    assert item["outcome"] == "indexed"


# -- plain commits and changes ---------------------------------------------------------------------------------------

def test_an_unchanged_pointer_is_not_fetched_by_a_plain_commit(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {URI: FETCHED})
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)
    commit(nb.root, nb.registry, nb.config)

    result = commit(nb.root, nb.registry, nb.config)

    assert fetches == [URI]
    assert result["unchanged"] >= 1
    assert result["files"] == []


def test_an_unchanged_pointer_is_fetched_again_by_commit_refresh(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {URI: FETCHED})
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)
    commit(nb.root, nb.registry, nb.config)

    commit(nb.root, nb.registry, nb.config, refresh=True)

    assert fetches == [URI, URI]


def test_an_edited_pointer_is_fetched_and_uploaded_again_under_its_label(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {URI: FETCHED, OTHER_URI: b"other page\n"})
    uploads = _record_uploads(nb, monkeypatch)
    pointer = _pointer(nb)
    commit(nb.root, nb.registry, nb.config)
    label = _item(nb.root, "resources/a.ptr")["label"]

    pointer.write_text(f"{OTHER_URI}\n", encoding="utf-8")
    commit(nb.root, nb.registry, nb.config)

    assert fetches == [URI, OTHER_URI]
    assert uploads[-1][2] == b"other page\n"
    item = _item(nb.root, "resources/a.ptr")
    assert item["label"] == label
    assert item["outcome"] == "indexed"


def test_a_pointer_whose_fetch_gives_the_same_bytes_is_not_uploaded_again(nb, monkeypatch):
    stub_origin_fetch(monkeypatch, {URI: FETCHED, OTHER_URI: FETCHED})
    uploads = _record_uploads(nb, monkeypatch)
    pointer = _pointer(nb)
    commit(nb.root, nb.registry, nb.config)
    pointer.write_text(f"{OTHER_URI}\n", encoding="utf-8")

    commit(nb.root, nb.registry, nb.config)

    assert len(uploads) == 1
    assert _item(nb.root, "resources/a.ptr")["pointer_hash"] is not None


# -- a failed first fetch --------------------------------------------------------------------------------------------

def test_a_failed_first_fetch_fails_the_resource_with_its_reason_and_is_retried_by_the_next_commit(nb, monkeypatch):
    gone = OriginFetchError(STATE_MISSING, "HTTP 404 for https://example.test/a")
    fetches = stub_origin_fetch(monkeypatch, {URI: gone})
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)

    result = commit(nb.root, nb.registry, nb.config)

    assert result["counts"]["failed"] == 1
    row = next(row for row in result["files"] if row["path"] == "resources/example-test-a.ptr")
    assert row["outcome"] == "failed"
    assert row["reason"] == "origin gone: HTTP 404 for https://example.test/a"
    assert _item(nb.root, "resources/example-test-a.ptr")["content_hash"] is None
    assert nb.registry.upserts == []

    commit(nb.root, nb.registry, nb.config)
    assert fetches == [URI, URI]


def test_a_stale_first_fetch_is_reported_as_origin_not_fetched(nb, monkeypatch):
    stub_origin_fetch(monkeypatch, {URI: OriginFetchError(STATE_STALE, "HTTP 503 for https://example.test/a")})
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)

    result = commit(nb.root, nb.registry, nb.config)

    row = next(row for row in result["files"] if row["path"] == "resources/example-test-a.ptr")
    assert row["outcome"] == "failed"
    assert row["reason"].startswith("origin not fetched: ")
    assert "origin not reachable" not in row["reason"]


def test_a_pointer_no_connector_claims_fails_without_a_fetch_or_an_upload(nb, monkeypatch):
    nb.config["web_connector"] = {"hosts": [], "exclude_hosts": []}
    fetches = stub_origin_fetch(monkeypatch, {})
    _pointer(nb)

    result = commit(nb.root, nb.registry, nb.config)

    assert fetches == []
    assert nb.registry.upserts == []
    row = next(row for row in result["files"] if row["path"] == "resources/a.ptr")
    assert row["outcome"] == "failed"
    assert row["reason"] == f"unsupported item type: no connector claims {URI}"


def test_a_pointer_that_is_not_one_uri_line_fails_without_a_fetch(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {})
    write_text(nb.root / "resources" / "empty.ptr", "# only a comment\n")

    result = commit(nb.root, nb.registry, nb.config)

    assert fetches == []
    assert nb.registry.upserts == []
    row = next(row for row in result["files"] if row["path"] == "resources/empty.ptr")
    assert row["outcome"] == "failed"
    assert "must hold exactly one origin URI" in row["reason"]


def test_a_pointer_renamed_to_another_suffix_in_resources_is_refused_and_not_uploaded(nb, monkeypatch):
    stub_origin_fetch(monkeypatch, {URI: FETCHED})
    uploads = _record_uploads(nb, monkeypatch)
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)
    commit(nb.root, nb.registry, nb.config)
    uploads.clear()
    (nb.root / "resources" / "example-test-a.ptr").rename(nb.root / "resources" / "example-test-a.md")

    result = commit(nb.root, nb.registry, nb.config)

    item = _item(nb.root, "resources/example-test-a.md")
    assert item["outcome"] == "refused"
    assert item["reason"] == "a pointer is kept only as resources/<name>.ptr; rename it back or remove it"
    row = next(row for row in result["files"] if row["path"] == "resources/example-test-a.md")
    assert row["outcome"] == "refused"
    assert result["counts"]["refused"] == 1
    assert uploads == []


def test_a_pointer_renamed_away_and_back_to_ptr_is_fetched_by_a_plain_commit_once_it_is_back(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {URI: FETCHED})
    uploads = _record_uploads(nb, monkeypatch)
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)
    commit(nb.root, nb.registry, nb.config)
    pointer = nb.root / "resources" / "example-test-a.ptr"
    pointer.rename(nb.root / "resources" / "example-test-a.md")
    commit(nb.root, nb.registry, nb.config)
    assert _item(nb.root, "resources/example-test-a.md")["reason"] == (
        "a pointer is kept only as resources/<name>.ptr; rename it back or remove it"
    )
    fetches.clear()
    uploads.clear()
    (nb.root / "resources" / "example-test-a.md").rename(pointer)

    result = commit(nb.root, nb.registry, nb.config)

    assert fetches == [URI]
    assert uploads == [(_item(nb.root, "resources/example-test-a.ptr")["key"], "md", FETCHED)]
    item = _item(nb.root, "resources/example-test-a.ptr")
    assert item["outcome"] == "indexed"
    assert item["reason"] is None
    assert result["counts"]["indexed"] == 1


def test_a_pointer_under_collateral_is_refused_and_its_text_is_never_uploaded(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {})
    uploads = _record_uploads(nb, monkeypatch)
    write_text(nb.root / "collateral" / "stray.ptr", f"{URI}\n")

    result = commit(nb.root, nb.registry, nb.config)

    assert fetches == []
    assert uploads == []
    row = next(row for row in result["files"] if row["path"] == "collateral/stray.ptr")
    assert row["outcome"] == "refused"
    assert row["reason"] == "a pointer is kept only as resources/<name>.ptr; rename it back or remove it"
    assert result["counts"]["refused"] == 1


def test_a_partial_commit_fetches_a_pointer_named_in_only_when_it_is_needed_and_never_refreshes(nb, monkeypatch):
    fetches = stub_origin_fetch(monkeypatch, {URI: FETCHED})
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)
    commit(nb.root, nb.registry, nb.config, only={"resources/example-test-a.ptr"})
    assert fetches == [URI]

    commit(nb.root, nb.registry, nb.config, only={"resources/example-test-a.ptr"}, refresh=True)
    assert fetches == [URI]


# -- a later failure keeps the copy ----------------------------------------------------------------------------------

def test_a_later_failure_keeps_the_indexed_copy_and_reports_the_origin_missing(nb, monkeypatch):
    stub_origin_fetch(monkeypatch, {URI: FETCHED})
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)
    commit(nb.root, nb.registry, nb.config)
    before = _item(nb.root, "resources/example-test-a.ptr")

    stub_origin_fetch(monkeypatch, {URI: OriginFetchError(STATE_MISSING, "HTTP 410 for https://example.test/a")})
    result = commit(nb.root, nb.registry, nb.config, refresh=True)

    item = _item(nb.root, "resources/example-test-a.ptr")
    assert item["outcome"] == "indexed"
    assert item["content_hash"] == before["content_hash"]
    assert item["pointer_hash"] == before["pointer_hash"]
    assert item["fetch_state"] == STATE_MISSING
    assert item["fetch_reason"] == "origin gone: HTTP 410 for https://example.test/a"
    assert "fetch_checked_at" in item
    row = next(row for row in result["files"] if row["path"] == "resources/example-test-a.ptr")
    assert row["outcome"] == STATE_MISSING
    assert result["counts"]["failed"] == 0
    assert nb.registry.held[item["key"]] == before["content_hash"]


def test_a_later_stale_failure_is_a_stale_row_and_a_later_fetch_clears_it(nb, monkeypatch):
    stub_origin_fetch(monkeypatch, {URI: FETCHED})
    add_non_cached([URI], nb.root, nb.registry, nb.config, no_commit=True)
    commit(nb.root, nb.registry, nb.config)

    stub_origin_fetch(monkeypatch, {URI: OriginFetchError(STATE_STALE, "HTTP 503 for https://example.test/a")})
    result = commit(nb.root, nb.registry, nb.config, refresh=True)
    row = next(row for row in result["files"] if row["path"] == "resources/example-test-a.ptr")
    assert row["outcome"] == STATE_STALE
    assert _item(nb.root, "resources/example-test-a.ptr")["fetch_state"] == STATE_STALE

    stub_origin_fetch(monkeypatch, {URI: FETCHED})
    commit(nb.root, nb.registry, nb.config, refresh=True)
    item = _item(nb.root, "resources/example-test-a.ptr")
    assert "fetch_state" not in item
    assert "fetch_reason" not in item


def test_a_changed_pointer_whose_fetch_fails_is_fetched_again_by_the_next_plain_commit(nb, monkeypatch):
    stub_origin_fetch(monkeypatch, {URI: FETCHED})
    pointer = _pointer(nb)
    commit(nb.root, nb.registry, nb.config)

    pointer.write_text(f"{OTHER_URI}\n", encoding="utf-8")
    stub_origin_fetch(monkeypatch, {OTHER_URI: OriginFetchError(STATE_STALE, "HTTP 503")})
    commit(nb.root, nb.registry, nb.config)
    assert _item(nb.root, "resources/a.ptr")["fetch_state"] == STATE_STALE

    fetches = stub_origin_fetch(monkeypatch, {OTHER_URI: b"other page\n"})
    commit(nb.root, nb.registry, nb.config)
    assert fetches == [OTHER_URI]
    assert "fetch_state" not in _item(nb.root, "resources/a.ptr")
