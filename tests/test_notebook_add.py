"""
Tests for ragnart/notebook.py add (C.7): the copies into resources/, the non-replacing link (R3), the labels, the
provenance of each copy, the --no-commit path, and the refusals.

The registrar is a small FakeRegistrar with the RegistrarClient methods add and commit use. No live registrar is contacted. Every notebook is
made under pytest's tmp_path, and the queue database for the item-origin test is a scratch file, never the live one.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import pytest

from conftest import copy_test_catalogue
from ragnart.hashing import hash_file
from ragnart.notebook import TEMP_PREFIX, NotebookError, add, commit, init, provenance_path, read_index
from ragnart.lock import ENV_HOLDERS

PROJECT_NAME = "ACME-Q2"


class FakeRegistrar:
    """
    Stands in for RegistrarClient. An upload is held once its wait() reports it completed, which every wait does here.

    `upserts` records each upload, with the metadata the notebook sent (the label).
    """

    def __init__(self) -> None:
        self.publishes: list[dict] = []
        self.upserts: list[dict] = []
        self.deletes: list[str] = []
        self.held: dict[str, str] = {}
        self._requests: dict[str, tuple[str, str]] = {}

    def publish_project(self, project_id, name, path=None, *, owner=None, tags=None):
        self.publishes.append({"id": project_id, "name": name})
        return {"published": True}

    def upsert_bytes(
        self, path, key, file_type, modified_at=None, *, owner=None, tag=None, project_id=None, metadata=None,
    ):
        _size, digest = hash_file(path)
        self.upserts.append({"key": key, "metadata": metadata, "content_hash": digest})
        request_id = f"req-{len(self._requests) + 1}"
        self._requests[request_id] = (key, digest)
        return {"request_id": request_id, "status": "received"}

    def wait(self, request_id, timeout_seconds=90, poll_interval_seconds=2.0):
        key, digest = self._requests[request_id]
        self.held[key] = digest
        return {"status": "completed", "content_hash": digest, "admission_reason": None, "error": None}

    def items(self, project_id=None):
        prefix = f"ragnart://{project_id}/"
        return [
            {"key": key, "content_hash": digest, "chunk_count": 1}
            for key, digest in self.held.items()
            if key.startswith(prefix)
        ]

    def delete(self, key):
        self.deletes.append(key)
        self.held.pop(key, None)
        return {"request_id": "req-delete", "status": "received"}


@dataclass
class Notebook:
    """A freshly initialised notebook, the config add reads, its folder, and the fake registrar."""

    root: Path
    config: dict
    registrar: FakeRegistrar
    downloads: Path


def _config(crawl: Path, secret: Path, db_base: Path) -> dict:
    """A ragnart.yaml dict: one nas crawl root owned by 'florian', this host's secret file, and a queue database folder."""
    return {
        "db_base_path": str(db_base),
        "sources": copy_test_catalogue(),
        "shared": {"owner": "florian", "nfs_roots": [str(crawl)]},
        "rag": {"nas_ingest": {"secrets": {"nas": str(secret)}}},
    }


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    """An initialised notebook on the ingestion host, with a separate folder of source files outside it."""
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    secret = tmp_path / "nas.secret"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    config = _config(crawl, secret, tmp_path / "db")
    registrar = FakeRegistrar()
    init(PROJECT_NAME, crawl, registrar, config)
    registrar.publishes.clear()
    return Notebook(root=crawl / PROJECT_NAME, config=config, registrar=registrar, downloads=downloads)


def _write(path: Path, text: str) -> Path:
    """Write a text file, making its folder first, and return the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _temp_files(root: Path) -> list[str]:
    """The names of every in-progress copy left under the notebook's content folders."""
    return [p.name for p in root.rglob(f"{TEMP_PREFIX}*")]


def test_add_copies_a_file_with_a_pending_label_and_no_commit(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")

    result = add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)

    assert result["commit"] is None
    assert result["copies"] == [{"path": "resources/notes.md", "label": "Resource-1", "outcome": "pending", "reason": None}]
    assert (nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == "hello\n"
    index = read_index(nb.root)
    assert index["next"]["Resource"] == 2
    [item] = index["items"]
    assert item["path"] == "resources/notes.md"
    assert item["label"] == "Resource-1"
    assert item["outcome"] == "pending"
    assert item["key"] == f"ragnart://{_project_id(nb.root)}/resources/notes.md"
    assert item["content_hash"] == hash_file(str(source))[1]
    # --no-commit submits nothing to the registrar.
    assert nb.registrar.upserts == []


def test_add_with_commit_submits_the_copy_and_indexes_it(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")

    result = add([str(source)], nb.root, nb.registrar, nb.config)

    assert result["commit"]["counts"]["indexed"] == 1
    [submitted] = nb.registrar.upserts
    assert submitted["metadata"] == {"label": "Resource-1"}
    [item] = read_index(nb.root)["items"]
    assert item["outcome"] == "indexed"


def test_same_content_added_again_is_already_present_and_adds_no_item(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")
    add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)

    result = add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)

    assert result["copies"] == [
        {"path": "resources/notes.md", "label": "Resource-1", "outcome": "already present", "reason": None}
    ]
    index = read_index(nb.root)
    assert len(index["items"]) == 1
    assert index["next"]["Resource"] == 2


def test_different_content_added_again_is_refused_and_nothing_is_replaced(nb):
    source = _write(nb.downloads / "notes.md", "first\n")
    add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)
    _write(source, "second\n")

    result = add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)

    [row] = result["copies"]
    assert row["outcome"] == "refused"
    assert row["path"] == "resources/notes.md"
    assert "different content" in row["reason"]
    # The copy already in place is untouched, and the index has no second item.
    assert (nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == "first\n"
    assert len(read_index(nb.root)["items"]) == 1


def test_a_folder_copies_its_files_keeping_the_layout_under_its_name(nb):
    folder = nb.downloads / "docs"
    _write(folder / "a.md", "a\n")
    _write(folder / "sub" / "b.md", "b\n")

    result = add([str(folder)], nb.root, nb.registrar, nb.config, no_commit=True)

    paths = [row["path"] for row in result["copies"]]
    assert paths == ["resources/docs/a.md", "resources/docs/sub/b.md"]
    assert (nb.root / "resources" / "docs" / "sub" / "b.md").read_text(encoding="utf-8") == "b\n"
    assert [row["label"] for row in result["copies"]] == ["Resource-1", "Resource-2"]


def test_a_page_records_its_url_and_fetch_time(nb):
    page = _write(nb.downloads / "report.md", "page text\n")

    result = add(
        [str(page)], nb.root, nb.registrar, nb.config, no_commit=True,
        page_url="https://example.test/report", fetched_at="2026-11-21T09:59:00+00:00",
    )

    label = result["copies"][0]["label"]
    record = json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))
    assert record["origin"] == {
        "kind": "page",
        "url": "https://example.test/report",
        "fetched_at": "2026-11-21T09:59:00+00:00",
    }
    assert record["path"] == "resources/report.md"


def test_a_page_needs_exactly_one_file_and_both_its_url_and_time(nb):
    first = _write(nb.downloads / "a.md", "a\n")
    second = _write(nb.downloads / "b.md", "b\n")

    with pytest.raises(NotebookError, match="one saved file"):
        add([str(first), str(second)], nb.root, nb.registrar, nb.config, no_commit=True,
            page_url="https://example.test/", fetched_at="2026-11-21T09:59:00+00:00")
    with pytest.raises(NotebookError, match="go together"):
        add([str(first)], nb.root, nb.registrar, nb.config, no_commit=True, page_url="https://example.test/")
    with pytest.raises(NotebookError, match="go together"):
        add([str(first)], nb.root, nb.registrar, nb.config, no_commit=True, fetched_at="2026-11-21T09:59:00+00:00")
    assert read_index(nb.root)["items"] == []


def test_a_file_from_the_queue_records_the_item_it_came_from(nb):
    # The queue holds a completed row for the original file: its key is the NAS path it was indexed under.
    original = _write(nb.downloads / "plan.md", "plan\n")
    key = "/mnt/nfs/Florian/Notes/plan.md"
    db = Path(nb.config["db_base_path"]) / "sqlite" / "rag_state.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE ingestion_queue (file_path TEXT PRIMARY KEY, status TEXT, origin_path TEXT)")
    conn.execute("INSERT INTO ingestion_queue VALUES (?, 'completed', ?)", (key, str(original)))
    conn.commit()
    conn.close()

    result = add([str(original)], nb.root, nb.registrar, nb.config, no_commit=True)

    label = result["copies"][0]["label"]
    record = json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))
    assert record["origin"] == {"kind": "item", "source_id": "nas", "key": key}


def test_a_file_not_in_the_queue_records_its_path(nb):
    original = _write(nb.downloads / "plan.md", "plan\n")

    result = add([str(original)], nb.root, nb.registrar, nb.config, no_commit=True)

    label = result["copies"][0]["label"]
    record = json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))
    assert record["origin"] == {"kind": "path", "path": str(original)}


def test_temporary_copies_are_removed_on_every_outcome(nb):
    source = _write(nb.downloads / "notes.md", "first\n")
    add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)
    add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)
    _write(source, "second\n")
    add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)

    assert _temp_files(nb.root) == []


def test_a_label_is_never_reused_after_its_file_is_removed(nb):
    first = _write(nb.downloads / "a.md", "a\n")
    second = _write(nb.downloads / "b.md", "b\n")
    add([str(first)], nb.root, nb.registrar, nb.config)
    add([str(second)], nb.root, nb.registrar, nb.config)
    # The operator deletes a.md; the next commit removes its item from the index.
    (nb.root / "resources" / "a.md").unlink()
    commit(nb.root, nb.registrar, nb.config)
    assert [item["label"] for item in read_index(nb.root)["items"]] == ["Resource-2"]

    third = _write(nb.downloads / "c.md", "c\n")
    result = add([str(third)], nb.root, nb.registrar, nb.config, no_commit=True)

    assert result["copies"][0]["label"] == "Resource-3"


def test_a_path_inside_the_notebook_is_refused(nb):
    inside = _write(nb.root / "resources" / "x.md", "x\n")

    with pytest.raises(NotebookError, match="overlaps"):
        add([str(inside)], nb.root, nb.registrar, nb.config, no_commit=True)
    with pytest.raises(NotebookError, match="overlaps"):
        add([str(nb.root)], nb.root, nb.registrar, nb.config, no_commit=True)


def test_a_folder_holding_the_notebook_is_refused(nb):
    # Copying the folder above the notebook would copy the notebook into itself.
    with pytest.raises(NotebookError, match="overlaps"):
        add([str(nb.root.parent)], nb.root, nb.registrar, nb.config, no_commit=True)


def test_a_missing_path_is_refused_before_anything_is_copied(nb):
    with pytest.raises(NotebookError, match="does not exist"):
        add([str(nb.downloads / "missing.md")], nb.root, nb.registrar, nb.config, no_commit=True)
    assert read_index(nb.root)["items"] == []


def test_add_on_a_host_without_the_ingestion_secret_is_refused(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")
    nb.config["rag"]["nas_ingest"]["secrets"]["nas"] = str(nb.downloads / "absent.secret")

    with pytest.raises(NotebookError, match="not the ingestion host"):
        add([str(source)], nb.root, nb.registrar, nb.config, no_commit=True)
    assert not (nb.root / "resources" / "notes.md").exists()


def _project_id(root: Path) -> str:
    """The id a notebook's project.toml carries, read back from the file the test notebook wrote."""
    from ragnart.projects import parse_project_toml

    return parse_project_toml(str(root / ".ragnart" / "project.toml"))["id"]
