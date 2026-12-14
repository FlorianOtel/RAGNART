"""
Tests for ragnart/notebook.py collateral_confirm (D67): confirming one committed collateral item fresh after the
resources it was written against changed. The confirmed item's validated_at moves to now, so the next collateral_show
reports it fresh; the result names what had changed. Refused when the file is not committed with its current content,
when its outcome is not indexed, for an unknown label or path, with no collateral, and while the commit lock is held.

Every notebook is made under pytest's tmp_path with init, add and commit against a FakeRegistry; no live registry is
contacted. The fixtures mirror tests/test_notebook_collateral_show.py.
"""

from __future__ import annotations

import multiprocessing
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pytest

from conftest import copy_test_catalogue
from notebook_fakes import link_citations
from ragnart.hashing import hash_file
from ragnart.lock import ENV_HOLDERS, EXIT_LOCK_HELD
from ragnart.notebook import (
    NotebookError,
    acquire_commit_lock,
    add,
    collateral_confirm,
    collateral_show,
    commit,
    init,
    read_index,
    write_index,
)

PROJECT_NAME = "ACME-Q2"
REGISTRY = "home"


class FakeRegistry:
    """Stands in for RegistryClient: every upload completes at once, and its hash is held as the registry's."""

    def __init__(self) -> None:
        self.held: dict[str, str] = {}
        self._requests: dict[str, tuple[str, str]] = {}

    def publish_project(self, project_id, name, path=None, *, owner=None, tags=None):
        return {"published": True}

    def upsert_bytes(
        self, path, key, file_type, modified_at=None, *, owner=None, tag=None, project_id=None, metadata=None,
    ):
        _size, digest = hash_file(path)
        request_id = f"req-{len(self._requests) + 1}"
        self._requests[request_id] = (key, digest)
        return {"request_id": request_id, "status": "received"}

    def wait(self, request_id, timeout_seconds=90, poll_interval_seconds=2.0):
        key, digest = self._requests[request_id]
        self.held[key] = digest
        return {"status": "completed", "content_hash": digest, "admission_reason": None, "error": None}

    def items(self, project_id=None):
        prefix = f"ragnart://{project_id}/"
        return [{"key": k, "content_hash": d, "chunk_count": 1} for k, d in self.held.items() if k.startswith(prefix)]

    def delete(self, key):
        self.held.pop(key, None)
        return {"request_id": "req-delete", "status": "received"}


@dataclass
class Notebook:
    """An initialised notebook, the config add and commit read, the fake registry, and a folder of source files."""

    root: Path
    config: dict
    registry: FakeRegistry
    downloads: Path

    def add_resource(self, name: str, text: str) -> None:
        source = _write(self.downloads / name, text)
        add([str(source)], self.root, self.registry, self.config)

    def write_collateral(self, name: str, text: str) -> Path:
        path = _write(self.root / "collateral" / name, link_citations(self.root, text))
        commit(self.root, self.registry, self.config)
        return path


def _write(path: Path, text: str) -> Path:
    """Write a text file, making its folder first, and return the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _holder_child(project_root: str, ready) -> None:
    """Child process body: take the notebook's commit lock, announce it, and keep holding it until terminated."""
    acquire_commit_lock(project_root)
    ready.set()
    time.sleep(60)


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    """An initialised notebook on the ingestion host, with a separate admitted folder of source files outside it."""
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    secret = tmp_path / "nas.secret"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    config = {
        "db_base_path": str(tmp_path / "db"),
        "sources": copy_test_catalogue(),
        "registry": {"name": REGISTRY},
        "shared": {"owner": "test-owner", "nfs_roots": [str(crawl), str(downloads)]},
        "rag": {"nas_ingest": {"secrets": {"nas": str(secret)}}},
    }
    registry = FakeRegistry()
    init(PROJECT_NAME, crawl, registry, config)
    return Notebook(root=crawl / PROJECT_NAME, config=config, registry=registry, downloads=downloads)


def _item(root: Path, label: str) -> dict:
    """The index item with this label."""
    return next(i for i in read_index(root)["items"] if i["label"] == label)


def _shown(root: Path, label: str = "Collateral-1") -> dict:
    """The collateral_show view of one item, by label."""
    return next(i for i in collateral_show(root)["items"] if i["label"] == label)


# ---------------------------------------------------------------------------
# Confirming a committed item
# ---------------------------------------------------------------------------

def test_confirming_a_fresh_item_names_nothing_and_keeps_it_fresh(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    old = _item(nb.root, "Collateral-1")["validated_at"]
    time.sleep(0.01)

    result = collateral_confirm(nb.root, "Collateral-1")

    assert result == {
        "label": "Collateral-1",
        "path": "collateral/summary.md",
        "changed": [],
        "old_validated_at": old,
    }
    assert datetime.fromisoformat(_item(nb.root, "Collateral-1")["validated_at"]) > datetime.fromisoformat(old)
    assert _shown(nb.root)["stale"] is False


def test_confirming_a_stale_item_resets_it_and_returns_what_had_changed(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1]. Beta [Resource-2].\n")
    _write(nb.root / "resources" / "b.md", "beta launch, revised\n")
    commit(nb.root, nb.registry, nb.config)
    before = _shown(nb.root)
    assert before["stale"] is True

    result = collateral_confirm(nb.root, "Collateral-1")

    assert result["changed"] == [{"label": "Resource-2", "removed": False}]
    assert result["changed"] == before["changed"]
    assert result["old_validated_at"] == before["stale_since"]
    after = _shown(nb.root)
    assert after["stale"] is False
    assert after["changed"] == []


def test_confirming_after_a_removal_returns_the_removed_resource(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1]. Beta [Resource-2].\n")
    (nb.root / "resources" / "a.md").unlink()
    commit(nb.root, nb.registry, nb.config)

    result = collateral_confirm(nb.root, "Collateral-1")

    assert result["changed"] == [{"label": "Resource-1", "removed": True}]
    assert _shown(nb.root)["stale"] is False


def test_confirming_by_path_is_the_same_as_by_label(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.add_resource("b.md", "beta launch\n")

    result = collateral_confirm(nb.root, "collateral/summary.md")

    assert result["label"] == "Collateral-1"
    assert _shown(nb.root)["stale"] is False


def test_confirming_one_item_leaves_another_item_stale(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    _write(nb.root / "resources" / "b.md", "beta launch, revised\n")
    commit(nb.root, nb.registry, nb.config)

    collateral_confirm(nb.root, "Collateral-1")

    assert _shown(nb.root, "Collateral-1")["stale"] is False
    assert _shown(nb.root, "Collateral-2")["stale"] is True
    assert _shown(nb.root, "Collateral-2")["changed"] == [{"label": "Resource-2", "removed": False}]


# ---------------------------------------------------------------------------
# Refusals
# ---------------------------------------------------------------------------

def test_confirming_an_edited_file_is_refused_and_the_index_is_unchanged(nb):
    nb.write_collateral("summary.md", "one\n")
    before = read_index(nb.root)
    _write(nb.root / "collateral" / "summary.md", "one, edited\n")

    with pytest.raises(NotebookError, match="commit it instead"):
        collateral_confirm(nb.root, "Collateral-1")

    assert read_index(nb.root) == before


@pytest.mark.parametrize("outcome", ["pending", "refused", "failed"])
def test_confirming_an_item_whose_outcome_is_not_indexed_is_refused(nb, outcome):
    nb.write_collateral("summary.md", "one\n")
    index = read_index(nb.root)
    for item in index["items"]:
        if item["label"] == "Collateral-1":
            item["outcome"] = outcome
    write_index(nb.root, index)

    with pytest.raises(NotebookError, match="commit it instead"):
        collateral_confirm(nb.root, "Collateral-1")


def test_confirming_an_unknown_label_or_path_is_refused(nb):
    nb.write_collateral("summary.md", "one\n")

    with pytest.raises(NotebookError, match="is not a collateral item of this notebook"):
        collateral_confirm(nb.root, "Collateral-9")
    with pytest.raises(NotebookError, match="is not a collateral item of this notebook"):
        collateral_confirm(nb.root, "collateral/none.md")


def test_confirming_in_a_notebook_without_collateral_is_refused(nb):
    nb.add_resource("a.md", "alpha launch\n")

    with pytest.raises(NotebookError, match="no committed collateral"):
        collateral_confirm(nb.root, "Collateral-1")


def test_confirming_while_the_commit_lock_is_held_exits_75(nb):
    nb.write_collateral("summary.md", "one\n")
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    holder = ctx.Process(target=_holder_child, args=(str(nb.root), ready))
    holder.start()
    try:
        assert ready.wait(timeout=10), "holder child did not take the commit lock in time"

        with pytest.raises(SystemExit) as refused:
            collateral_confirm(nb.root, "Collateral-1")

        assert refused.value.code == EXIT_LOCK_HELD
    finally:
        holder.terminate()
        holder.join(timeout=10)


def test_confirming_a_non_markdown_collateral_is_refused_because_staleness_is_not_tracked(nb):
    nb.write_collateral("brief.pdf", "%PDF-1.4 Alpha Resource-1\n")
    before = read_index(nb.root)

    with pytest.raises(NotebookError, match="staleness is not tracked for this file; nothing to confirm"):
        collateral_confirm(nb.root, "collateral/brief.pdf")

    assert read_index(nb.root) == before
