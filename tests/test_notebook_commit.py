"""
Tests for ragnart/notebook.py commit (C.6): the managed files submitted to the registry, the outcome of each, the
deletions, and the guards (R1, R2, R13, R14, the publish refusal and the commit lock).

The registry is a FakeRegistry that implements the RegistryClient methods commit uses. It keeps what the registry would list (`held`),
answers each request with a verdict the test chooses, and never waits for real. No live registry is contacted.
"""

from __future__ import annotations

import copy
import multiprocessing
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

import ragnart.notebook as notebook_module
from conftest import copy_test_catalogue
from ragnart.endpoint_client import RegistryError
from ragnart.hashing import hash_file
from ragnart.lock import ENV_HOLDERS, EXIT_LOCK_HELD
from ragnart.notebook import (
    NotebookError,
    acquire_commit_lock,
    collateral_show,
    commit,
    commit_lock_path,
    external_origin,
    init,
    page_origin,
    path_origin,
    read_index,
    write_provenance,
)
from ragnart.projects import parse_project_toml

PROJECT_NAME = "ACME-Q2"


class FakeRegistry:
    """
    Stands in for RegistryClient. The registry 'holds' an item once its request completes, and lists only held items.

    verdicts maps a key to what its next request(s) answer: 'completed' (the default), 'ignored' (refused at
    admission), 'failed', or 'timeout' (the wait raises TimeoutError). during_wait, when set, is called at the start
    of every wait(), so a test can change the folder while a commit is running.
    """

    def __init__(self) -> None:
        self.publish_answer: dict = {"published": True}
        self.publishes: list[dict] = []
        self.upserts: list[dict] = []
        self.deletes: list[str] = []
        self.held: dict[str, str] = {}
        self.verdicts: dict[str, str] = {}
        self.upload_error: Exception | None = None
        self.delete_error: Exception | None = None
        self.status_error: Exception | None = None
        self.during_wait = None
        self._requests: dict[str, tuple[str, str]] = {}

    def publish_project(self, project_id, name, path=None, *, owner=None, tags=None):
        self.publishes.append({"id": project_id, "name": name, "path": path, "owner": owner, "tags": tags})
        return self.publish_answer

    def upsert_bytes(
        self, path, key, file_type, modified_at=None, *, owner=None, tag=None, project_id=None, metadata=None,
    ):
        if self.upload_error is not None:
            raise self.upload_error
        _size, digest = hash_file(path)
        self.upserts.append({
            "key": key,
            "file_type": file_type,
            "modified_at": modified_at,
            "owner": owner,
            "project_id": project_id,
            "metadata": metadata,
            "content_hash": digest,
        })
        request_id = f"req-{len(self._requests) + 1}"
        self._requests[request_id] = (key, digest)
        return {"request_id": request_id, "status": "received"}

    def wait(self, request_id, timeout_seconds=90, poll_interval_seconds=2.0):
        if self.during_wait is not None:
            self.during_wait()
        key, digest = self._requests[request_id]
        verdict = self.verdicts.get(key, "completed")
        if verdict == "timeout":
            raise TimeoutError(f"request {request_id} is still received after {timeout_seconds:g} s")
        return self._terminal(key, digest, verdict)

    def status(self, request_id):
        """
        One status read. A request whose verdict is 'timeout' is still processing until the test changes the verdict of its
        key; an unknown request id is a 404, as the registry answers it.
        """
        if self.status_error is not None:
            raise self.status_error
        if request_id not in self._requests:
            raise RegistryError(404, f"no request {request_id}")
        key, digest = self._requests[request_id]
        verdict = self.verdicts.get(key, "completed")
        if verdict == "timeout":
            return {"status": "received", "content_hash": None, "admission_reason": None, "error": None}
        return self._terminal(key, digest, verdict)

    def _terminal(self, key, digest, verdict):
        if verdict == "completed":
            self.held[key] = digest
            return {"status": "completed", "content_hash": digest, "admission_reason": None, "error": None}
        self.held.pop(key, None)
        if verdict == "ignored":
            return {"status": "ignored", "content_hash": None, "admission_reason": "file is too large", "error": None}
        return {"status": "failed", "content_hash": None, "admission_reason": None, "error": "the chunker crashed"}

    def items(self, project_id=None):
        prefix = f"ragnart://{project_id}/"
        return [
            {"key": key, "content_hash": digest, "chunk_count": 1}
            for key, digest in self.held.items()
            if key.startswith(prefix)
        ]

    def delete(self, key):
        if self.delete_error is not None:
            raise self.delete_error
        self.deletes.append(key)
        self.held.pop(key, None)
        return {"request_id": "req-delete", "status": "received"}


@dataclass
class Notebook:
    """A freshly initialised notebook, the config that commit reads, and the fake registry it talks to."""

    root: Path
    config: dict
    registry: FakeRegistry


def _config(crawl: Path, secret: Path) -> dict:
    """A ragnart.yaml dict: one shared crawl root owned by the test owner, and the secret file of this host's filesystem source."""
    return {
        "sources": copy_test_catalogue(),
        "registry": {"name": "home"},
        "shared": {"owner": "owner-a", "nfs_roots": [str(crawl)]},
        "rag": {"nas_ingest": {"secrets": {"nas": str(secret)}}},
    }


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    """An initialised notebook on the ingestion host, with no ragnart run wrapper in the environment."""
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    secret = tmp_path / "nas.secret"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    config = _config(crawl, secret)
    registry = FakeRegistry()
    init(PROJECT_NAME, crawl, registry, config)
    registry.publishes.clear()
    return Notebook(root=crawl / PROJECT_NAME, config=config, registry=registry)


def write(path: Path, text: str) -> None:
    """Write a text file, making its folder first."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def project_id(root: Path) -> str:
    """The id of the notebook, read from its marker."""
    return parse_project_toml(str(root / ".ragnart" / "project.toml"))["id"]


def key_of(root: Path, rel: str) -> str:
    """The registry key of a managed file: ragnart://<id>/<rel>."""
    return f"ragnart://{project_id(root)}/{rel}"


def items_by_path(root: Path) -> dict[str, dict]:
    """The index items of the notebook, keyed by relative path."""
    return {item["path"]: item for item in read_index(root)["items"]}


def _holder_child(project_root: str, ready) -> None:
    """Child process body: take the notebook's commit lock, announce it, and keep holding it until terminated."""
    acquire_commit_lock(project_root)
    ready.set()
    time.sleep(60)


# ---------------------------------------------------------------------------
# New, unchanged and changed files
# ---------------------------------------------------------------------------

def test_a_row_committed_from_a_hand_placed_file_carries_the_index_registry(nb):
    write(nb.root / "resources" / "notes.md", "hello")

    commit(nb.root, nb.registry, nb.config)

    [item] = read_index(nb.root)["items"]
    assert item["registry"] == "home"
    assert read_index(nb.root)["registry"] == "home"


def test_a_new_resource_is_indexed_with_a_fresh_label_key_and_metadata(nb):
    write(nb.root / "resources" / "notes.md", "hello")

    result = commit(nb.root, nb.registry, nb.config)

    assert len(nb.registry.upserts) == 1
    upsert = nb.registry.upserts[0]
    assert upsert["key"] == key_of(nb.root, "resources/notes.md")
    assert upsert["file_type"] == "md"
    assert upsert["owner"] == "owner-a"
    assert upsert["project_id"] == project_id(nb.root)
    assert upsert["metadata"] == {"label": "Resource-1"}
    assert upsert["modified_at"].endswith("+00:00")
    item = items_by_path(nb.root)["resources/notes.md"]
    assert item["label"] == "Resource-1"
    assert item["outcome"] == "indexed"
    assert item["key"] == upsert["key"]
    assert result["counts"]["indexed"] == 1


def test_a_collateral_file_gets_a_collateral_label(nb):
    write(nb.root / "collateral" / "brief.md", "brief")

    commit(nb.root, nb.registry, nb.config)

    assert nb.registry.upserts[0]["metadata"] == {"label": "Collateral-1"}
    assert items_by_path(nb.root)["collateral/brief.md"]["label"] == "Collateral-1"


PAGE_URL = "https://example.org/zorblax/zorblax-tide-tables"
EXTERNAL_URI = "https://ext.example.invalid/doc/7"
FETCHED_AT = "2026-12-01T10:00:00+00:00"
ACCESSED_AT = "2026-12-02T09:00:00+00:00"


def test_origin_fields_reach_the_metadata_of_a_page_and_an_external_copy_and_are_absent_otherwise(nb):
    # CF-7: a page copy sends its URL and fetched_at, an external copy its URI, title and accessed_at (as origin_at),
    # and a copy with a path origin sends the label alone. Each copy is recommitted under its own label after its
    # provenance is written, so the second submission carries the origin.
    paths = ["resources/page.md", "resources/ext.md", "resources/plain.md"]
    for rel in paths:
        write(nb.root / rel, "first " + rel)
    commit(nb.root, nb.registry, nb.config)
    labels = {rel: items_by_path(nb.root)[rel]["label"] for rel in paths}
    write_provenance(nb.root, labels["resources/page.md"], "resources/page.md",
                     page_origin(PAGE_URL, FETCHED_AT), "2026-12-01T10:00:00+00:00", overwrite=True)
    write_provenance(nb.root, labels["resources/ext.md"], "resources/ext.md",
                     external_origin(EXTERNAL_URI, None, "Doc 7", ACCESSED_AT), "2026-12-02T09:00:00+00:00",
                     overwrite=True)
    write_provenance(nb.root, labels["resources/plain.md"], "resources/plain.md",
                     path_origin("/srv/nas/owner-a/plain.md"), "2026-12-03T09:00:00+00:00", overwrite=True)
    for rel in paths:
        write(nb.root / rel, "second " + rel)
    nb.registry.upserts.clear()

    commit(nb.root, nb.registry, nb.config)

    by_key = {upsert["key"]: upsert["metadata"] for upsert in nb.registry.upserts}
    assert by_key[key_of(nb.root, "resources/page.md")] == {
        "label": labels["resources/page.md"],
        "origin_uri": PAGE_URL,
        "origin_at": FETCHED_AT,
    }
    assert by_key[key_of(nb.root, "resources/ext.md")] == {
        "label": labels["resources/ext.md"],
        "origin_uri": EXTERNAL_URI,
        "origin_title": "Doc 7",
        "origin_at": ACCESSED_AT,
    }
    assert by_key[key_of(nb.root, "resources/plain.md")] == {"label": labels["resources/plain.md"]}


def test_an_external_copy_without_a_title_sends_no_origin_title(nb):
    write(nb.root / "resources" / "ext.md", "first")
    commit(nb.root, nb.registry, nb.config)
    label = items_by_path(nb.root)["resources/ext.md"]["label"]
    write_provenance(nb.root, label, "resources/ext.md",
                     external_origin(EXTERNAL_URI, None, None, ACCESSED_AT), ACCESSED_AT, overwrite=True)
    write(nb.root / "resources" / "ext.md", "second")
    nb.registry.upserts.clear()

    commit(nb.root, nb.registry, nb.config)

    assert nb.registry.upserts[0]["metadata"] == {
        "label": label, "origin_uri": EXTERNAL_URI, "origin_at": ACCESSED_AT,
    }


def test_an_unchanged_file_is_not_submitted_again(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    commit(nb.root, nb.registry, nb.config)

    result = commit(nb.root, nb.registry, nb.config)

    assert len(nb.registry.upserts) == 1
    assert result["unchanged"] == 1
    assert result["files"] == []


def test_a_changed_file_is_resubmitted_under_its_existing_label(nb):
    path = nb.root / "resources" / "notes.md"
    write(path, "hello")
    commit(nb.root, nb.registry, nb.config)
    first_hash = items_by_path(nb.root)["resources/notes.md"]["content_hash"]

    write(path, "hello, changed")
    commit(nb.root, nb.registry, nb.config)

    assert len(nb.registry.upserts) == 2
    assert nb.registry.upserts[1]["metadata"] == {"label": "Resource-1"}
    item = items_by_path(nb.root)["resources/notes.md"]
    assert item["label"] == "Resource-1"
    assert item["outcome"] == "indexed"
    assert item["content_hash"] != first_hash


def test_all_uploads_are_submitted_before_the_first_wait(nb):
    # Submit all, then wait on each (so the registry works on the files in parallel): both uploads exist at each wait.
    write(nb.root / "resources" / "a.md", "a")
    write(nb.root / "resources" / "b.md", "b")
    uploads_seen_by_each_wait: list[int] = []
    nb.registry.during_wait = lambda: uploads_seen_by_each_wait.append(len(nb.registry.upserts))

    commit(nb.root, nb.registry, nb.config)

    assert uploads_seen_by_each_wait == [2, 2]


def test_the_index_and_the_registry_agree_on_the_key_and_the_hash(nb):
    write(nb.root / "resources" / "notes.md", "hello")

    commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert item["content_hash"] == nb.registry.upserts[0]["content_hash"]
    assert nb.registry.held[item["key"]] == item["content_hash"]


# ---------------------------------------------------------------------------
# Outcomes (C3)
# ---------------------------------------------------------------------------

def test_a_refused_file_is_recorded_with_its_reason_and_not_resubmitted_while_unchanged(nb):
    path = nb.root / "resources" / "big.md"
    write(path, "too big")
    nb.registry.verdicts[key_of(nb.root, "resources/big.md")] = "ignored"
    commit(nb.root, nb.registry, nb.config)

    result = commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/big.md"]
    assert item["outcome"] == "refused"
    assert item["reason"] == "file is too large"
    assert len(nb.registry.upserts) == 1
    assert result["unchanged"] == 1


def test_a_refused_file_is_resubmitted_once_its_content_changes(nb):
    path = nb.root / "resources" / "big.md"
    write(path, "too big")
    nb.registry.verdicts[key_of(nb.root, "resources/big.md")] = "ignored"
    commit(nb.root, nb.registry, nb.config)

    write(path, "smaller now")
    result = commit(nb.root, nb.registry, nb.config)

    assert len(nb.registry.upserts) == 2
    assert result["counts"]["refused"] == 1
    assert items_by_path(nb.root)["resources/big.md"]["label"] == "Resource-1"


def test_a_failed_request_is_recorded_with_its_error_and_retried_next_run(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    nb.registry.verdicts[key_of(nb.root, "resources/notes.md")] = "failed"

    first = commit(nb.root, nb.registry, nb.config)
    item = items_by_path(nb.root)["resources/notes.md"]
    assert item["outcome"] == "failed"
    assert item["reason"] == "the chunker crashed"
    assert first["counts"]["failed"] == 1

    nb.registry.verdicts.clear()
    commit(nb.root, nb.registry, nb.config)

    assert len(nb.registry.upserts) == 2
    assert items_by_path(nb.root)["resources/notes.md"]["outcome"] == "indexed"


def test_an_upload_the_registry_refuses_as_a_request_is_recorded_as_failed(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    nb.registry.upload_error = RegistryError(422, "file type not accepted")

    result = commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert item["outcome"] == "failed"
    assert "file type not accepted" in item["reason"]
    assert result["counts"]["failed"] == 1


def test_a_wait_that_times_out_leaves_the_item_pending(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    nb.registry.verdicts[key_of(nb.root, "resources/notes.md")] = "timeout"

    result = commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert item["outcome"] == "pending"
    assert "still received" in item["reason"]
    assert result["counts"]["pending"] == 1


def _time_out_first_commit(nb, rel="resources/notes.md", text="hello"):
    """Commit one file whose request the registry does not finish within the wait; return the pending item."""
    write(nb.root / rel, text)
    nb.registry.verdicts[key_of(nb.root, rel)] = "timeout"
    commit(nb.root, nb.registry, nb.config)
    return items_by_path(nb.root)[rel]


def test_a_timed_out_request_is_recorded_on_its_pending_item(nb):
    item = _time_out_first_commit(nb)

    assert item["outcome"] == "pending"
    assert item["request_id"] in nb.registry._requests
    assert nb.registry._requests[item["request_id"]][0] == key_of(nb.root, "resources/notes.md")


def test_a_pending_item_whose_request_is_still_processing_is_polled_not_resubmitted(nb):
    first = _time_out_first_commit(nb)
    submissions_before = len(nb.registry.upserts)

    result = commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert len(nb.registry.upserts) == submissions_before
    assert item["outcome"] == "pending"
    assert item["request_id"] == first["request_id"]
    assert "still received at the registry" in item["reason"]
    assert result["counts"]["pending"] == 1
    assert result["counts"]["unchanged"] == 0
    assert [row["path"] for row in result["files"]] == ["resources/notes.md"]


def test_a_pending_item_whose_request_has_completed_is_indexed_without_resubmission(nb):
    first = _time_out_first_commit(nb)
    nb.registry.verdicts[key_of(nb.root, "resources/notes.md")] = "completed"
    submissions_before = len(nb.registry.upserts)

    result = commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert len(nb.registry.upserts) == submissions_before
    assert item["outcome"] == "indexed"
    assert "request_id" not in item
    assert item["label"] == first["label"]
    assert nb.registry.held[key_of(nb.root, "resources/notes.md")] == item["content_hash"]
    assert result["counts"]["indexed"] == 1


def test_a_pending_item_whose_request_completed_as_refused_is_recorded_as_refused(nb):
    _time_out_first_commit(nb)
    nb.registry.verdicts[key_of(nb.root, "resources/notes.md")] = "ignored"
    submissions_before = len(nb.registry.upserts)

    commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert len(nb.registry.upserts) == submissions_before
    assert item["outcome"] == "refused"
    assert "request_id" not in item


def test_a_pending_item_whose_request_the_registry_does_not_know_is_resubmitted(nb):
    _time_out_first_commit(nb)
    nb.registry._requests.clear()
    nb.registry.verdicts[key_of(nb.root, "resources/notes.md")] = "completed"
    submissions_before = len(nb.registry.upserts)

    commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert len(nb.registry.upserts) == submissions_before + 1
    assert item["outcome"] == "indexed"
    assert "request_id" not in item


def test_a_pending_item_whose_content_changed_is_resubmitted_not_polled(nb):
    _time_out_first_commit(nb, text="hello")
    nb.registry.verdicts[key_of(nb.root, "resources/notes.md")] = "completed"
    write(nb.root / "resources" / "notes.md", "hello, changed")
    submissions_before = len(nb.registry.upserts)

    commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert len(nb.registry.upserts) == submissions_before + 1
    assert item["outcome"] == "indexed"
    assert item["content_hash"] == hash_file(nb.root / "resources" / "notes.md")[1]


def test_a_pending_item_whose_status_read_fails_with_a_server_error_stays_pending_and_is_not_resubmitted(nb):
    first = _time_out_first_commit(nb)
    nb.registry.status_error = RegistryError(503, "registry busy")
    submissions_before = len(nb.registry.upserts)

    result = commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["resources/notes.md"]
    assert item["outcome"] == "pending"
    assert "registry busy" in item["reason"]
    assert "could not be read" in item["reason"]
    assert item["request_id"] == first["request_id"]
    assert len(nb.registry.upserts) == submissions_before
    assert result["counts"]["pending"] == 1


def test_a_pending_item_holding_a_request_id_that_is_renamed_drops_it_and_is_resubmitted_under_the_new_key(nb):
    first = _time_out_first_commit(nb)
    nb.registry.verdicts.clear()
    old_path = nb.root / "resources" / "notes.md"
    new_path = nb.root / "resources" / "renamed.md"
    old_path.rename(new_path)
    submissions_before = len(nb.registry.upserts)
    status_reads: list[str] = []
    real_status = nb.registry.status
    nb.registry.status = lambda request_id: (status_reads.append(request_id), real_status(request_id))[1]

    commit(nb.root, nb.registry, nb.config)

    assert status_reads == []
    assert len(nb.registry.upserts) == submissions_before + 1
    assert nb.registry.upserts[-1]["key"] == key_of(nb.root, "resources/renamed.md")
    item = items_by_path(nb.root)["resources/renamed.md"]
    assert item["label"] == first["label"]
    assert item["outcome"] == "indexed"
    assert "request_id" not in item
    assert "resources/notes.md" not in items_by_path(nb.root)
    assert nb.registry.held[key_of(nb.root, "resources/renamed.md")] == item["content_hash"]


# ---------------------------------------------------------------------------
# The registry's copy (a file the index says is indexed but the registry lacks)
# ---------------------------------------------------------------------------

def test_a_file_the_registry_lacks_is_resubmitted_under_its_label(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    commit(nb.root, nb.registry, nb.config)
    del nb.registry.held[key_of(nb.root, "resources/notes.md")]

    commit(nb.root, nb.registry, nb.config)

    assert len(nb.registry.upserts) == 2
    assert nb.registry.upserts[1]["metadata"] == {"label": "Resource-1"}
    assert key_of(nb.root, "resources/notes.md") in nb.registry.held


# ---------------------------------------------------------------------------
# Deletions (R13 and the removal rule)
# ---------------------------------------------------------------------------

def test_a_deleted_file_has_its_item_deleted_and_its_index_item_removed(nb):
    path = nb.root / "resources" / "notes.md"
    write(path, "hello")
    commit(nb.root, nb.registry, nb.config)
    path.unlink()

    result = commit(nb.root, nb.registry, nb.config)

    assert nb.registry.deletes == [key_of(nb.root, "resources/notes.md")]
    assert "resources/notes.md" not in items_by_path(nb.root)
    assert result["deleted"] == ["resources/notes.md"]


def test_a_label_of_a_deleted_file_is_never_given_to_a_later_file(nb):
    gone = nb.root / "resources" / "gone.md"
    write(gone, "gone")
    commit(nb.root, nb.registry, nb.config)
    gone.unlink()
    commit(nb.root, nb.registry, nb.config)

    write(nb.root / "resources" / "new.md", "new")
    commit(nb.root, nb.registry, nb.config)

    assert items_by_path(nb.root)["resources/new.md"]["label"] == "Resource-2"


def test_a_managed_registry_key_with_no_file_is_deleted_too(nb):
    # An item the index never recorded (a copy the registry holds from an earlier, lost index) is still removed.
    nb.registry.held[key_of(nb.root, "resources/ghost.md")] = "abc"

    result = commit(nb.root, nb.registry, nb.config)

    assert nb.registry.deletes == [key_of(nb.root, "resources/ghost.md")]
    assert result["deleted"] == ["resources/ghost.md"]


def test_a_failed_delete_keeps_the_index_item_for_the_next_run(nb):
    path = nb.root / "resources" / "notes.md"
    write(path, "hello")
    commit(nb.root, nb.registry, nb.config)
    path.unlink()
    nb.registry.delete_error = RegistryError(503, "busy")

    result = commit(nb.root, nb.registry, nb.config)

    assert result["delete_failed"] and result["delete_failed"][0]["path"] == "resources/notes.md"
    assert "resources/notes.md" in items_by_path(nb.root)


def test_a_marker_that_names_another_id_during_the_commit_skips_the_deletions(nb):
    keep = nb.root / "resources" / "keep.md"
    gone = nb.root / "resources" / "gone.md"
    write(keep, "keep")
    write(gone, "gone")
    commit(nb.root, nb.registry, nb.config)
    gone.unlink()
    write(keep, "keep, changed")  # a submission, so the registry's wait runs while the folder is being changed

    original_id = project_id(nb.root)

    def replace_marker():
        marker = nb.root / ".ragnart" / "project.toml"
        marker.write_text(marker.read_text(encoding="utf-8").replace(original_id, "other-id"), encoding="utf-8")

    nb.registry.during_wait = replace_marker

    result = commit(nb.root, nb.registry, nb.config)

    assert nb.registry.deletes == []
    assert "now names id other-id" in result["deletion_skipped"]
    assert "resources/gone.md" in items_by_path(nb.root)


def test_a_missing_managed_folder_skips_the_deletions(nb):
    write(nb.root / "collateral" / "brief.md", "brief")
    commit(nb.root, nb.registry, nb.config)
    shutil.rmtree(nb.root / "collateral")

    result = commit(nb.root, nb.registry, nb.config)

    assert nb.registry.deletes == []
    assert "collateral/ is missing" in result["deletion_skipped"]
    assert "collateral/brief.md" in items_by_path(nb.root)


# ---------------------------------------------------------------------------
# R1, the folder contents, and the publish and host guards
# ---------------------------------------------------------------------------

def test_a_file_that_changes_while_it_is_hashed_is_skipped(nb, monkeypatch):
    path = nb.root / "resources" / "notes.md"
    write(path, "first")
    real_hash_file = notebook_module.hash_file

    edits = []

    def hash_then_edit(file_path):
        answer = real_hash_file(file_path)
        # Every edit makes the file longer, so its size moves on each call. The check compares size and mtime, and two
        # writes made a few microseconds apart can share one mtime tick (Linux stamps files with a coarse clock, so
        # the mtime alone does not always move), which would hide the second edit. The size always does.
        edits.append(1)
        Path(file_path).write_text("second, and longer" + "!" * len(edits), encoding="utf-8")
        return answer

    monkeypatch.setattr(notebook_module, "hash_file", hash_then_edit)

    result = commit(nb.root, nb.registry, nb.config)

    assert result["skipped"] == ["resources/notes.md"]
    assert nb.registry.upserts == []
    assert items_by_path(nb.root) == {}


def test_a_temporary_copy_of_an_add_is_not_indexed(nb):
    write(nb.root / "resources" / ".ragnart-tmp-9f2c", "half copied")
    write(nb.root / "resources" / "real.md", "real")

    commit(nb.root, nb.registry, nb.config)

    assert [upsert["key"] for upsert in nb.registry.upserts] == [key_of(nb.root, "resources/real.md")]
    assert list(items_by_path(nb.root)) == ["resources/real.md"]


def test_a_dot_file_is_still_a_member_and_a_builtin_transient_file_is_not(nb):
    # A dot-file is a member of a notebook (D35). An Office lock file is a built-in transient file (D95): never indexed.
    write(nb.root / "resources" / "~$test.md", "office lock file name")
    write(nb.root / "resources" / ".hidden.md", "dot file")

    commit(nb.root, nb.registry, nb.config)

    items = items_by_path(nb.root)
    assert items["resources/.hidden.md"]["outcome"] == "indexed"
    assert "resources/~$test.md" not in items
    assert [upsert["key"].rsplit("/", 1)[-1] for upsert in nb.registry.upserts] == [".hidden.md"]


def test_builtin_transient_files_in_every_notebook_folder_are_never_submitted(nb):
    write(nb.root / "resources" / "._stray.pdf", "appledouble")
    write(nb.root / "resources" / "Thumbs.db", "thumb")
    write(nb.root / "collateral" / ".DS_Store", "finder")
    write(nb.root / "drafts" / "~$lock.docx", "lock")
    write(nb.root / "inbox" / "desktop.ini", "ini")

    commit(nb.root, nb.registry, nb.config)

    assert nb.registry.upserts == []
    assert items_by_path(nb.root) == {}


def test_inbox_files_are_never_submitted(nb):
    write(nb.root / "inbox" / "draft.md", "draft")
    write(nb.root / "notes-at-the-top.md", "top level")

    commit(nb.root, nb.registry, nb.config)

    assert nb.registry.upserts == []


def test_a_publish_refused_for_the_name_aborts_before_any_submission(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    nb.registry.publish_answer = {"refused": True, "reason": "the name is held by another project"}

    with pytest.raises(NotebookError, match="the name is held by another project"):
        commit(nb.root, nb.registry, nb.config)

    assert len(nb.registry.publishes) == 1
    assert nb.registry.upserts == []


def test_every_commit_publishes_the_project_record(nb):
    write(nb.root / "resources" / "notes.md", "hello")

    commit(nb.root, nb.registry, nb.config)

    assert nb.registry.publishes == [{
        "id": project_id(nb.root),
        "name": PROJECT_NAME,
        "path": str(nb.root),
        "owner": "owner-a",
        "tags": {},
    }]


def test_a_host_without_the_nas_secret_refuses_the_commit(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    config = copy.deepcopy(nb.config)
    config["rag"]["nas_ingest"]["secrets"]["nas"] = str(nb.root / "no-such-secret")

    with pytest.raises(NotebookError, match="not the ingestion host"):
        commit(nb.root, nb.registry, config)

    assert nb.registry.publishes == []
    assert nb.registry.upserts == []
    assert not Path(commit_lock_path(nb.root)).exists()


def _aws_config(nb: Notebook) -> dict:
    """The config of a host whose filesystem source is 'aws' (not 'nas'), with its secret keyed by that id."""
    config = copy.deepcopy(nb.config)
    config["sources"] = {"aws": {"connector": "filesystem", "projects": True, "owner_binding": "test crawl roots"}}
    config["rag"]["nas_ingest"]["secrets"] = {"aws": nb.config["rag"]["nas_ingest"]["secrets"]["nas"]}
    return config


def test_commit_succeeds_when_the_filesystem_source_is_not_named_nas(nb):
    # Regression for the smoke-test failure: the secret lookup used the literal key 'nas' and refused on aws.
    write(nb.root / "resources" / "notes.md", "hello")

    result = commit(nb.root, nb.registry, _aws_config(nb))

    assert result["counts"]["indexed"] == 1
    assert len(nb.registry.upserts) == 1


def test_a_host_without_the_secret_of_its_filesystem_source_refuses_and_names_the_source(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    config = _aws_config(nb)
    config["rag"]["nas_ingest"]["secrets"]["aws"] = str(nb.root / "no-such-secret")

    with pytest.raises(NotebookError, match="source 'aws'.*rag.nas_ingest.secrets.aws"):
        commit(nb.root, nb.registry, config)

    assert nb.registry.upserts == []


def test_commit_is_refused_when_the_index_belongs_to_another_registry(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    config = copy.deepcopy(nb.config)
    config["registry"]["name"] = "aws"

    with pytest.raises(NotebookError, match="'home'.*'aws'"):
        commit(nb.root, nb.registry, config)

    assert nb.registry.publishes == []
    assert nb.registry.upserts == []


def test_a_commit_that_finds_the_lock_held_exits_75_before_anything_is_sent(nb, capsys):
    write(nb.root / "resources" / "notes.md", "hello")
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    holder = ctx.Process(target=_holder_child, args=(str(nb.root), ready))
    holder.start()
    try:
        assert ready.wait(timeout=10), "holder child did not take the commit lock in time"

        with pytest.raises(SystemExit) as refused:
            commit(nb.root, nb.registry, nb.config)

        assert refused.value.code == EXIT_LOCK_HELD
        assert f"pid {holder.pid} on " in capsys.readouterr().err
        assert nb.registry.publishes == []
        assert nb.registry.upserts == []
    finally:
        holder.terminate()
        holder.join(timeout=10)


# ---------------------------------------------------------------------------
# D67: resources_changed_at, validated_at, resources_removed
# ---------------------------------------------------------------------------

def _index_field(root: Path, name: str):
    """The top-level index field `name`, or None when the index does not hold it yet."""
    return read_index(root).get(name)


def test_a_new_resource_bumps_resources_changed_at(nb):
    write(nb.root / "resources" / "a.md", "alpha")
    assert _index_field(nb.root, "resources_changed_at") is None

    commit(nb.root, nb.registry, nb.config)

    assert _index_field(nb.root, "resources_changed_at") is not None


def test_a_changed_resource_bumps_resources_changed_at_again(nb):
    path = nb.root / "resources" / "a.md"
    write(path, "alpha")
    commit(nb.root, nb.registry, nb.config)
    before = _index_field(nb.root, "resources_changed_at")
    time.sleep(0.01)

    write(path, "alpha, revised")
    commit(nb.root, nb.registry, nb.config)

    assert _index_field(nb.root, "resources_changed_at") != before


def test_an_unchanged_resource_does_not_bump_resources_changed_at(nb):
    write(nb.root / "resources" / "a.md", "alpha")
    commit(nb.root, nb.registry, nb.config)
    before = _index_field(nb.root, "resources_changed_at")
    time.sleep(0.01)

    result = commit(nb.root, nb.registry, nb.config)

    assert result["counts"]["unchanged"] == 1
    assert _index_field(nb.root, "resources_changed_at") == before


def test_a_collateral_only_commit_does_not_touch_resources_changed_at(nb):
    write(nb.root / "resources" / "a.md", "alpha")
    commit(nb.root, nb.registry, nb.config)
    before = _index_field(nb.root, "resources_changed_at")
    time.sleep(0.01)

    write(nb.root / "collateral" / "summary.md", "Summary [Resource-1].\n")
    commit(nb.root, nb.registry, nb.config)

    assert _index_field(nb.root, "resources_changed_at") == before


def test_a_deleted_resource_bumps_resources_changed_at_and_is_named_as_removed(nb):
    path = nb.root / "resources" / "a.md"
    write(path, "alpha")
    commit(nb.root, nb.registry, nb.config)
    before = _index_field(nb.root, "resources_changed_at")
    time.sleep(0.01)

    path.unlink()
    commit(nb.root, nb.registry, nb.config)

    index = read_index(nb.root)
    assert index["resources_changed_at"] != before
    assert index["resources_removed"] == [{"label": "Resource-1", "removed_at": index["resources_changed_at"]}]


def test_a_deleted_collateral_does_not_bump_resources_changed_at(nb):
    write(nb.root / "resources" / "a.md", "alpha")
    write(nb.root / "collateral" / "summary.md", "Summary.\n")
    commit(nb.root, nb.registry, nb.config)
    before = _index_field(nb.root, "resources_changed_at")
    time.sleep(0.01)

    (nb.root / "collateral" / "summary.md").unlink()
    commit(nb.root, nb.registry, nb.config)

    assert _index_field(nb.root, "resources_changed_at") == before
    assert not _index_field(nb.root, "resources_removed")


def test_a_collateral_committed_with_changed_bytes_sets_validated_at_to_its_commit_time(nb):
    path = nb.root / "collateral" / "summary.md"
    write(path, "one\n")
    commit(nb.root, nb.registry, nb.config)
    first = items_by_path(nb.root)["collateral/summary.md"]["validated_at"]
    time.sleep(0.01)

    write(path, "two\n")
    commit(nb.root, nb.registry, nb.config)

    item = items_by_path(nb.root)["collateral/summary.md"]
    assert item["validated_at"] == item["updated_at"]
    assert item["validated_at"] != first


def test_an_unchanged_collateral_commit_does_not_change_validated_at(nb):
    write(nb.root / "collateral" / "summary.md", "one\n")
    commit(nb.root, nb.registry, nb.config)
    before = items_by_path(nb.root)["collateral/summary.md"]["validated_at"]
    time.sleep(0.01)

    result = commit(nb.root, nb.registry, nb.config)

    assert result["counts"]["unchanged"] == 1
    assert items_by_path(nb.root)["collateral/summary.md"]["validated_at"] == before


def test_a_collateral_citing_a_resource_that_failed_in_its_commit_is_stale_and_names_it(nb):
    # Resource-1 is indexed, and Collateral-1 cites it. In one commit Resource-1 changes and its request fails, and the
    # collateral changes and is indexed. The collateral keeps its own settle time, so the failed change is newer than it.
    write(nb.root / "resources" / "a.md", "alpha\n")
    commit(nb.root, nb.registry, nb.config)
    write(nb.root / "collateral" / "summary.md", "Alpha [Resource-1](../resources/a.md).\n")
    commit(nb.root, nb.registry, nb.config)

    write(nb.root / "resources" / "a.md", "alpha, revised\n")
    write(nb.root / "collateral" / "summary.md", "Alpha [Resource-1](../resources/a.md). Revised.\n")
    nb.registry.verdicts[key_of(nb.root, "resources/a.md")] = "failed"
    commit(nb.root, nb.registry, nb.config)

    assert items_by_path(nb.root)["resources/a.md"]["outcome"] == "failed"
    assert items_by_path(nb.root)["collateral/summary.md"]["outcome"] == "indexed"
    [item] = collateral_show(nb.root)["items"]
    assert item["committed"] is True
    assert item["stale"] is True
    assert [change["label"] for change in item["changed"]] == ["Resource-1"]


def test_a_failed_resource_the_collateral_does_not_cite_leaves_the_collateral_fresh(nb):
    write(nb.root / "resources" / "a.md", "alpha\n")
    write(nb.root / "resources" / "b.md", "beta\n")
    commit(nb.root, nb.registry, nb.config)
    write(nb.root / "collateral" / "summary.md", "Alpha [Resource-1](../resources/a.md).\n")
    commit(nb.root, nb.registry, nb.config)

    write(nb.root / "resources" / "b.md", "beta, revised\n")
    write(nb.root / "collateral" / "summary.md", "Alpha [Resource-1](../resources/a.md). Revised.\n")
    nb.registry.verdicts[key_of(nb.root, "resources/b.md")] = "failed"
    commit(nb.root, nb.registry, nb.config)

    assert items_by_path(nb.root)["resources/b.md"]["outcome"] == "failed"
    [item] = collateral_show(nb.root)["items"]
    assert item["committed"] is True
    assert item["stale"] is False
    assert item["changed"] == []


def test_resources_removed_entries_older_than_every_collateral_validation_are_pruned(nb):
    a = nb.root / "resources" / "a.md"
    b = nb.root / "resources" / "b.md"
    write(a, "alpha")
    write(b, "beta")
    commit(nb.root, nb.registry, nb.config)
    a.unlink()
    commit(nb.root, nb.registry, nb.config)
    assert [e["label"] for e in read_index(nb.root)["resources_removed"]] == ["Resource-1"]

    # A collateral validated now is later than Resource-1's removal, so that entry can no longer make anything stale.
    write(nb.root / "collateral" / "summary.md", "Summary [Resource-2](../resources/b.md).\n")
    commit(nb.root, nb.registry, nb.config)
    assert read_index(nb.root)["resources_removed"] == []

    b.unlink()
    commit(nb.root, nb.registry, nb.config)
    assert [e["label"] for e in read_index(nb.root)["resources_removed"]] == ["Resource-2"]

    # A commit that deletes nothing still prunes: the collateral's new validation is later than Resource-2's removal.
    time.sleep(0.01)
    write(nb.root / "collateral" / "summary.md", "Summary, revised.\n")
    commit(nb.root, nb.registry, nb.config)
    assert read_index(nb.root)["resources_removed"] == []


def test_resources_removed_is_capped_at_the_cap_keeping_the_newest_even_without_collateral(nb):
    for batch in (range(1, 61), range(61, 111)):
        for number in batch:
            write(nb.root / "resources" / f"r{number:03d}.md", f"resource {number}")
        commit(nb.root, nb.registry, nb.config)
        for number in batch:
            (nb.root / "resources" / f"r{number:03d}.md").unlink()
        commit(nb.root, nb.registry, nb.config)

    removed = read_index(nb.root)["resources_removed"]

    assert len(removed) == notebook_module.RESOURCES_REMOVED_CAP == 100
    assert [e["label"] for e in removed] == [f"Resource-{n}" for n in range(11, 111)]


# ---------------------------------------------------------------------------
# Single-path commit (D69, `commit(only=...)`) and the drafts/ folder
# ---------------------------------------------------------------------------

COMMIT_RESULT_KEYS = {
    "name", "id", "path", "files", "unchanged", "skipped", "deleted", "delete_failed", "format_refused",
    "deletion_skipped", "counts",
}
COMMIT_COUNT_KEYS = {
    "indexed", "refused", "failed", "pending", "unchanged", "skipped", "deleted", "delete_failed", "format_refused",
}


def test_a_single_path_commit_submits_only_that_file_and_leaves_the_rest_pending(nb):
    write(nb.root / "resources" / "a.md", "resource a")
    write(nb.root / "resources" / "b.md", "resource b")
    write(nb.root / "collateral" / "x.md", "collateral x")

    result = commit(nb.root, nb.registry, nb.config, only={"collateral/x.md"})

    assert [upsert["key"] for upsert in nb.registry.upserts] == [key_of(nb.root, "collateral/x.md")]
    assert [row["path"] for row in result["files"]] == ["collateral/x.md"]
    assert result["files"][0]["outcome"] == "indexed"
    assert result["unchanged"] == 0
    assert result["deleted"] == []
    assert result["deletion_skipped"] is None
    assert set(items_by_path(nb.root)) == {"collateral/x.md"}


def test_an_ordinary_commit_after_a_single_path_commit_sweeps_everything_else(nb):
    write(nb.root / "resources" / "a.md", "resource a")
    write(nb.root / "resources" / "b.md", "resource b")
    write(nb.root / "collateral" / "x.md", "collateral x")
    commit(nb.root, nb.registry, nb.config, only={"collateral/x.md"})

    result = commit(nb.root, nb.registry, nb.config)

    assert sorted(row["path"] for row in result["files"]) == ["resources/a.md", "resources/b.md"]
    assert result["unchanged"] == 1
    assert result["counts"]["indexed"] == 2
    assert set(items_by_path(nb.root)) == {"resources/a.md", "resources/b.md", "collateral/x.md"}


def test_a_single_path_commit_does_not_delete_what_a_sweep_would(nb):
    gone = nb.root / "resources" / "gone.md"
    write(gone, "gone soon")
    write(nb.root / "collateral" / "x.md", "collateral x")
    commit(nb.root, nb.registry, nb.config)
    gone.unlink()
    write(nb.root / "collateral" / "x.md", "collateral x, revised")

    result = commit(nb.root, nb.registry, nb.config, only={"collateral/x.md"})

    assert nb.registry.deletes == []
    assert result["deleted"] == []
    assert result["deletion_skipped"] is None
    assert "resources/gone.md" in items_by_path(nb.root)
    assert [row["path"] for row in result["files"]] == ["collateral/x.md"]


def test_a_single_path_commit_of_a_path_not_on_disk_submits_nothing(nb):
    write(nb.root / "resources" / "a.md", "resource a")

    result = commit(nb.root, nb.registry, nb.config, only={"collateral/missing.md"})

    assert nb.registry.upserts == []
    assert result["files"] == []
    assert result["deletion_skipped"] is None
    assert result["counts"]["indexed"] == 0


def test_a_commit_without_only_has_the_same_result_shape_as_before(nb):
    write(nb.root / "resources" / "a.md", "resource a")

    result = commit(nb.root, nb.registry, nb.config)

    assert set(result) == COMMIT_RESULT_KEYS
    assert set(result["counts"]) == COMMIT_COUNT_KEYS
    assert result["deletion_skipped"] is None
    assert result["skipped"] == [] and result["deleted"] == [] and result["delete_failed"] == []
    assert result["unchanged"] == 0


def test_a_single_path_commit_has_the_same_result_shape(nb):
    write(nb.root / "collateral" / "x.md", "collateral x")

    result = commit(nb.root, nb.registry, nb.config, only={"collateral/x.md"})

    assert set(result) == COMMIT_RESULT_KEYS
    assert set(result["counts"]) == COMMIT_COUNT_KEYS


def test_a_draft_is_never_submitted_by_a_sweep(nb):
    write(nb.root / "drafts" / "launch-notes.md", "draft text")
    write(nb.root / "resources" / "a.md", "resource a")

    result = commit(nb.root, nb.registry, nb.config)

    assert [upsert["key"] for upsert in nb.registry.upserts] == [key_of(nb.root, "resources/a.md")]
    assert "drafts/launch-notes.md" not in items_by_path(nb.root)
    assert result["deleted"] == []


def test_a_draft_named_in_a_single_path_commit_is_not_submitted(nb):
    write(nb.root / "drafts" / "launch-notes.md", "draft text")

    result = commit(nb.root, nb.registry, nb.config, only={"drafts/launch-notes.md"})

    assert nb.registry.upserts == []
    assert result["files"] == []
    assert items_by_path(nb.root) == {}


def test_commit_drops_the_target_time_record_of_a_url_draft_whose_file_is_gone(nb):
    # A draft is not indexed, so its target-time record (index["drafts"]) is pruned by the commit that finds its file gone.
    draft = nb.root / "drafts" / "remote.url"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text("[InternetShortcut]\nURL=https://public.example/doc\n", encoding="utf-8")
    notebook_module.observe(nb.root, "drafts/remote.url", "2026-12-13T08:30:00+00:00", "cTag-9")
    assert "drafts/remote.url" in read_index(nb.root)["drafts"]

    draft.unlink()
    commit(nb.root, nb.registry, nb.config)

    assert read_index(nb.root)["drafts"] == {}


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads a file whatever its mode")
def test_an_unreadable_drafts_rules_file_keeps_every_draft_target_time_record(nb):
    # The drafts/ listing has an error, so no record is pruned: a file missing from an incomplete listing is not known
    # to be gone (D92(b)). The rules file is read only when an entry is checked, so a draft file stays in drafts/.
    draft = nb.root / "drafts" / "remote.url"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text("[InternetShortcut]\nURL=https://public.example/doc\n", encoding="utf-8")
    notebook_module.observe(nb.root, "drafts/remote.url", "2026-12-13T08:30:00+00:00", "cTag-9")
    index = read_index(nb.root)
    index["drafts"]["drafts/gone.url"] = {"target_modified_at": "2026-12-13T09:30:00+00:00"}
    notebook_module.write_index(nb.root, index)
    before = read_index(nb.root)["drafts"]
    rules = nb.root / "drafts" / ".ragignore"
    rules.write_text("*.tmp\n", encoding="utf-8")
    rules.chmod(0)
    try:
        commit(nb.root, nb.registry, nb.config)
    finally:
        rules.chmod(0o644)

    assert read_index(nb.root)["drafts"] == before
    assert set(before) == {"drafts/remote.url", "drafts/gone.url"}
