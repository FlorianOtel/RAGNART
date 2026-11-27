"""
Tests for ragnart/notebook.py init (C.2): the folder layout, the marker, the registrar publication order and the refusals.

The registrar is a FakeRegistrar that records publish_project calls. No live registrar is contacted, and every folder is made under
pytest's tmp_path with a config whose only nas crawl root is a folder under tmp_path.
"""

from __future__ import annotations

import uuid
from pathlib import Path

import httpx
import pytest

from ragnart.endpoint_client import RegistrarError
from ragnart.notebook import NotebookError, init, read_index
from ragnart.projects import parse_project_toml


class FakeRegistrar:
    """
    Stands in for RegistrarClient.publish_project.

    It records each call. It answers with `answer` (default: accepted), or raises `error` when one is given.
    """

    def __init__(self, answer: dict | None = None, error: Exception | None = None) -> None:
        self.calls: list[dict] = []
        self.removed: list[str] = []
        self._answer = answer if answer is not None else {"published": True}
        self._error = error

    def publish_project(self, project_id, name, path=None, *, owner=None, tags=None):
        self.calls.append({"id": project_id, "name": name, "path": path, "owner": owner, "tags": tags})
        if self._error is not None:
            raise self._error
        return self._answer

    def remove_project(self, project_id):
        """Records the removal of the registrar record (follow-up 1: a rollback after a failed folder creation)."""
        self.removed.append(project_id)
        return {"removed": True}


@pytest.fixture
def crawl_root(tmp_path) -> Path:
    """The nas crawl root of the test config: a folder under tmp_path, owned by 'florian'."""
    root = tmp_path / "crawl"
    root.mkdir()
    return root


@pytest.fixture
def config(crawl_root) -> dict:
    """A ragnart.yaml dict with one shared nas crawl root (the shape nfs_roots_from_config reads)."""
    return {"shared": {"owner": "florian", "nfs_roots": [str(crawl_root)]}}


def test_init_creates_the_folder_layout_and_the_marker(crawl_root, config):
    registrar = FakeRegistrar()

    result = init("ACME-Q2", crawl_root, registrar, config)

    folder = crawl_root / "ACME-Q2"
    for sub in ("resources", "collateral", "inbox", ".ragnart/provenance"):
        assert (folder / sub).is_dir(), sub
    marker = parse_project_toml(str(folder / ".ragnart" / "project.toml"))
    assert marker["name"] == "ACME-Q2"
    assert marker["id"] == result["id"]
    assert marker["format"] == 1
    assert marker["grounding"] == "strict"
    assert marker["capture"] is True
    assert uuid.UUID(result["id"]).version == 4
    assert result["path"] == str(folder)
    assert result["owner"] == "florian"
    assert result["published"] is True


def test_init_writes_the_empty_index_and_indexes_nothing(crawl_root, config):
    init("ACME-Q2", crawl_root, FakeRegistrar(), config)

    assert read_index(crawl_root / "ACME-Q2") == {
        "format": 1,
        "next": {"Resource": 1, "Collateral": 1},
        "items": [],
    }
    assert list((crawl_root / "ACME-Q2" / "resources").iterdir()) == []


def test_init_publishes_the_planned_path_with_the_id_name_and_owner(crawl_root, config):
    registrar = FakeRegistrar()

    result = init("ACME-Q2", crawl_root, registrar, config)

    assert registrar.calls == [
        {
            "id": result["id"],
            "name": "ACME-Q2",
            "path": str(crawl_root / "ACME-Q2"),
            "owner": "florian",
            "tags": {},
        }
    ]


def test_init_refuses_an_existing_folder_and_publishes_nothing(crawl_root, config):
    (crawl_root / "ACME-Q2").mkdir()
    registrar = FakeRegistrar()

    with pytest.raises(NotebookError, match="already exists"):
        init("ACME-Q2", crawl_root, registrar, config)
    assert registrar.calls == []


@pytest.mark.parametrize("name", ["a/b", "a:b", "", "   "])
def test_init_refuses_a_bad_name_and_publishes_nothing(crawl_root, config, name):
    registrar = FakeRegistrar()

    with pytest.raises(NotebookError):
        init(name, crawl_root, registrar, config)
    assert registrar.calls == []
    assert list(crawl_root.iterdir()) == []


def test_init_refuses_a_folder_outside_the_nas_crawl_roots(tmp_path, config):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    registrar = FakeRegistrar()

    with pytest.raises(NotebookError, match="crawl root"):
        init("ACME-Q2", elsewhere, registrar, config)
    assert registrar.calls == []
    assert not (elsewhere / "ACME-Q2").exists()


def test_init_takes_the_owner_of_the_innermost_crawl_root(tmp_path):
    # Two nested roots with different owners: the deeper root's mapping decides the owner.
    outer = tmp_path / "outer"
    inner = outer / "inner"
    inner.mkdir(parents=True)
    config = {
        "users": {"a@example.test": {"owner": "florian", "nfs_roots": [str(outer)]}},
        "shared": {"owner": "family", "nfs_roots": [str(inner)]},
    }
    registrar = FakeRegistrar()

    result = init("ACME-Q2", inner, registrar, config)

    assert result["owner"] == "family"
    assert registrar.calls[0]["owner"] == "family"


def test_init_with_an_unreachable_registrar_creates_the_folder_and_reports_unpublished(crawl_root, config):
    registrar = FakeRegistrar(error=httpx.ConnectError("connection refused"))

    result = init("ACME-Q2", crawl_root, registrar, config)

    assert (crawl_root / "ACME-Q2" / "resources").is_dir()
    assert result["published"] is False
    assert "not published" in result["message"]
    assert "the next commit publishes it" in result["message"]


def test_init_with_a_registrar_server_error_creates_the_folder_and_reports_unpublished(crawl_root, config):
    registrar = FakeRegistrar(error=RegistrarError(503, "try later"))

    result = init("ACME-Q2", crawl_root, registrar, config)

    assert (crawl_root / "ACME-Q2").is_dir()
    assert result["published"] is False


def test_init_refused_by_the_registrar_name_taken_creates_nothing(crawl_root, config):
    registrar = FakeRegistrar(answer={"refused": True, "reason": "the name is held by another project"})

    with pytest.raises(NotebookError, match="the name is held by another project"):
        init("ACME-Q2", crawl_root, registrar, config)
    assert not (crawl_root / "ACME-Q2").exists()


def test_a_failed_folder_creation_after_a_publish_removes_the_registrar_record(crawl_root, config, monkeypatch):
    # Follow-up 1 of session 2: the record went up, so when the folder cannot be made the record is removed again.
    def disk_full(folder, name, project_id):
        raise OSError("disk full")

    monkeypatch.setattr("ragnart.notebook._write_project_toml", disk_full)
    registrar = FakeRegistrar()

    with pytest.raises(OSError, match="disk full"):
        init("ACME-Q2", crawl_root, registrar, config)
    assert registrar.removed == [registrar.calls[0]["id"]]


def test_a_failed_folder_creation_when_the_registrar_is_unreachable_removes_nothing(crawl_root, config, monkeypatch):
    # No record was published, so there is nothing for the rollback to remove.
    def disk_full(folder, name, project_id):
        raise OSError("disk full")

    monkeypatch.setattr("ragnart.notebook._write_project_toml", disk_full)
    registrar = FakeRegistrar(error=httpx.ConnectError("connection refused"))

    with pytest.raises(OSError, match="disk full"):
        init("ACME-Q2", crawl_root, registrar, config)
    assert registrar.removed == []


def test_init_with_a_client_error_from_the_registrar_raises_and_creates_nothing(crawl_root, config):
    registrar = FakeRegistrar(error=RegistrarError(401, "bad secret"))

    with pytest.raises(RegistrarError):
        init("ACME-Q2", crawl_root, registrar, config)
    assert not (crawl_root / "ACME-Q2").exists()


def test_a_name_with_quotes_and_backslashes_reads_back_exactly(crawl_root, config):
    name = 'ACME "Q2" \\ strategy'

    init(name, crawl_root, FakeRegistrar(), config)

    marker = parse_project_toml(str(crawl_root / name / ".ragnart" / "project.toml"))
    assert marker["name"] == name
