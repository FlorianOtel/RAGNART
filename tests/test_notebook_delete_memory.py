"""
Tests for ragnart/notebook.py's memory of the deletes a commit has sent (index.json's optional `deletes_requested`).

The registry applies a delete asynchronously: the delete request is accepted at once, but the key stays in the
registry's listing until the worker applies it. AsyncRegistry models that: delete() records the key as pending, and
apply_deletes() is what the worker does later. Without the memory, a commit made before the worker applies the deletes
sends them again and reports them as removed again.

The fixtures and the synchronous FakeRegistry are those of test_notebook_commit.py.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ragnart.endpoint_client import RegistryError
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import commit, init, read_index
from test_notebook_commit import FakeRegistry, Notebook, PROJECT_NAME, _config, key_of, write

FILE_COUNT = 9


class AsyncRegistry(FakeRegistry):
    """A FakeRegistry whose deletes take effect only when apply_deletes runs, as the registry worker does."""

    def __init__(self) -> None:
        super().__init__()
        self.pending: list[str] = []

    def delete(self, key):
        if self.delete_error is not None:
            raise self.delete_error
        self.deletes.append(key)
        self.pending.append(key)
        return {"request_id": "req-delete", "status": "received"}

    def apply_deletes(self) -> None:
        for key in self.pending:
            self.held.pop(key, None)
        self.pending = []


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    """An initialised notebook on the ingestion host, whose registry applies deletes only when told to."""
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    secret = tmp_path / "nas.secret"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    config = _config(crawl, secret)
    registry = AsyncRegistry()
    init(PROJECT_NAME, crawl, registry, config)
    registry.publishes.clear()
    return Notebook(root=crawl / PROJECT_NAME, config=config, registry=registry)


def _write_files(root: Path, count: int) -> list[Path]:
    paths = [root / "resources" / f"file-{n}.md" for n in range(count)]
    for path in paths:
        write(path, f"text of {path.name}")
    return paths


def _remembered(root: Path) -> list[str]:
    return [entry["key"] for entry in read_index(root).get("deletes_requested", [])]


def test_a_commit_before_the_registry_applies_the_deletes_sends_and_reports_nothing_again(nb):
    paths = _write_files(nb.root, FILE_COUNT)
    commit(nb.root, nb.registry, nb.config)
    for path in paths:
        path.unlink()

    first = commit(nb.root, nb.registry, nb.config)
    assert len(first["deleted"]) == FILE_COUNT
    assert len(nb.registry.deletes) == FILE_COUNT
    assert sorted(_remembered(nb.root)) == sorted(key_of(nb.root, f"resources/file-{n}.md") for n in range(FILE_COUNT))

    second = commit(nb.root, nb.registry, nb.config)

    assert second["deleted"] == []
    assert second["delete_failed"] == []
    assert second["counts"]["deleted"] == 0
    assert len(nb.registry.deletes) == FILE_COUNT


def test_once_the_registry_applies_the_deletes_the_next_commit_forgets_them(nb):
    paths = _write_files(nb.root, FILE_COUNT)
    commit(nb.root, nb.registry, nb.config)
    for path in paths:
        path.unlink()
    commit(nb.root, nb.registry, nb.config)
    commit(nb.root, nb.registry, nb.config)

    nb.registry.apply_deletes()
    third = commit(nb.root, nb.registry, nb.config)

    assert third["deleted"] == []
    assert _remembered(nb.root) == []
    assert "deletes_requested" in read_index(nb.root)
    assert len(nb.registry.deletes) == FILE_COUNT


def test_a_remembered_key_that_reappears_with_a_file_is_forgotten_and_its_file_is_indexed(nb):
    path = nb.root / "resources" / "notes.md"
    write(path, "hello")
    commit(nb.root, nb.registry, nb.config)
    path.unlink()
    commit(nb.root, nb.registry, nb.config)
    assert _remembered(nb.root) == [key_of(nb.root, "resources/notes.md")]

    write(path, "hello again")
    again = commit(nb.root, nb.registry, nb.config)

    assert _remembered(nb.root) == []
    assert again["deleted"] == []
    assert [row["path"] for row in again["files"]] == ["resources/notes.md"]
    assert nb.registry.deletes == [key_of(nb.root, "resources/notes.md")]
    item = next(i for i in read_index(nb.root)["items"] if i["path"] == "resources/notes.md")
    assert item["outcome"] == "indexed"


def test_a_failed_delete_is_not_remembered_and_the_next_commit_retries_it(nb):
    path = nb.root / "resources" / "notes.md"
    write(path, "hello")
    commit(nb.root, nb.registry, nb.config)
    path.unlink()
    nb.registry.delete_error = RegistryError(503, "busy")

    failed = commit(nb.root, nb.registry, nb.config)

    assert failed["delete_failed"] and failed["delete_failed"][0]["path"] == "resources/notes.md"
    assert _remembered(nb.root) == []

    nb.registry.delete_error = None
    retried = commit(nb.root, nb.registry, nb.config)

    assert retried["deleted"] == ["resources/notes.md"]
    assert nb.registry.deletes == [key_of(nb.root, "resources/notes.md")]
    assert _remembered(nb.root) == [key_of(nb.root, "resources/notes.md")]


def test_an_index_without_the_field_loads_and_a_commit_without_a_delete_does_not_add_it(nb):
    write(nb.root / "resources" / "notes.md", "hello")
    commit(nb.root, nb.registry, nb.config)

    index = read_index(nb.root)
    assert "deletes_requested" not in index

    commit(nb.root, nb.registry, nb.config)
    assert "deletes_requested" not in read_index(nb.root)


def test_a_delete_adds_the_field_to_an_index_that_had_none(nb):
    path = nb.root / "resources" / "notes.md"
    write(path, "hello")
    commit(nb.root, nb.registry, nb.config)
    path.unlink()

    result = commit(nb.root, nb.registry, nb.config)

    assert result["deleted"] == ["resources/notes.md"]
    assert _remembered(nb.root) == [key_of(nb.root, "resources/notes.md")]
