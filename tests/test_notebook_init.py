"""
Tests for ragnart/notebook.py init (C.2): the folder layout, the marker, the registry publication order and the refusals.

The registry is a FakeRegistry that records publish_project calls. No live registry is contacted, and every folder is made under
pytest's tmp_path with a config whose only crawl root is a folder under tmp_path.
"""

from __future__ import annotations

import os
import stat
import uuid
from pathlib import Path

import httpx
import pytest

from ragnart.endpoint_client import RegistryError
from ragnart.notebook import NotebookError, init, read_index
from ragnart.projects import parse_project_toml


class FakeRegistry:
    """
    Stands in for RegistryClient.publish_project.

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
        """Records the removal of the registry record (follow-up 1: a rollback after a failed folder creation)."""
        self.removed.append(project_id)
        return {"removed": True}


@pytest.fixture
def crawl_root(tmp_path) -> Path:
    """The crawl root of the test config: a folder under tmp_path, owned by the test owner."""
    root = tmp_path / "crawl"
    root.mkdir()
    return root


@pytest.fixture
def config(crawl_root) -> dict:
    """A ragnart.yaml dict with one shared crawl root (the shape nfs_roots_from_config reads)."""
    return {"registry": {"name": "home"}, "shared": {"owner": "owner-a", "nfs_roots": [str(crawl_root)]}}


def test_init_creates_the_folder_layout_and_the_marker(crawl_root, config):
    registry = FakeRegistry()

    result = init("ACME-Q2", crawl_root, registry, config)

    folder = crawl_root / "ACME-Q2"
    for sub in ("resources", "collateral", "inbox", "drafts", ".ragnart/provenance"):
        assert (folder / sub).is_dir(), sub
    marker = parse_project_toml(str(folder / ".ragnart" / "project.toml"))
    assert marker["name"] == "ACME-Q2"
    assert marker["id"] == result["id"]
    assert marker["format"] == 1
    assert marker["grounding"] == "strict"
    assert marker["capture"] is True
    assert uuid.UUID(result["id"]).version == 4
    assert result["path"] == str(folder)
    assert result["owner"] == "owner-a"
    assert result["published"] is True


def test_init_writes_the_empty_index_for_its_registry_and_indexes_nothing(crawl_root, config):
    init("ACME-Q2", crawl_root, FakeRegistry(), config)

    assert read_index(crawl_root / "ACME-Q2") == {
        "format": 2,
        "registry": "home",
        "next": {"Resource": 1, "Collateral": 1},
        "items": [],
    }
    assert list((crawl_root / "ACME-Q2" / "resources").iterdir()) == []


def test_index_json_gets_the_umask_mode_not_0600(crawl_root, config):
    previous = os.umask(0o027)
    try:
        init("ACME-Q2", crawl_root, FakeRegistry(), config)
    finally:
        os.umask(previous)

    index_file = crawl_root / "ACME-Q2" / ".ragnart" / "index.json"
    assert stat.S_IMODE(os.stat(index_file).st_mode) == 0o640


def test_init_publishes_the_planned_path_with_the_id_name_and_owner(crawl_root, config):
    registry = FakeRegistry()

    result = init("ACME-Q2", crawl_root, registry, config)

    assert registry.calls == [
        {
            "id": result["id"],
            "name": "ACME-Q2",
            "path": str(crawl_root / "ACME-Q2"),
            "owner": "owner-a",
            "tags": {},
        }
    ]


def test_init_refuses_an_existing_folder_and_publishes_nothing(crawl_root, config):
    (crawl_root / "ACME-Q2").mkdir()
    registry = FakeRegistry()

    with pytest.raises(NotebookError, match="already exists"):
        init("ACME-Q2", crawl_root, registry, config)
    assert registry.calls == []


@pytest.mark.parametrize("name", ["a/b", "a:b", "", "   "])
def test_init_refuses_a_bad_name_and_publishes_nothing(crawl_root, config, name):
    registry = FakeRegistry()

    with pytest.raises(NotebookError):
        init(name, crawl_root, registry, config)
    assert registry.calls == []
    assert list(crawl_root.iterdir()) == []


def test_init_outside_every_crawl_root_succeeds_with_the_one_user(tmp_path, crawl_root):
    # F1 stopgap (operator decision 1): no crawl root holds the folder, so the sole users entry owns it. 'shared' is ignored.
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    config = {
        "registry": {"name": "aws"},
        "users": {"a@example.test": {"owner": "owner-a", "nfs_roots": [str(crawl_root)]}},
        "shared": {"owner": "owner-b", "nfs_roots": [str(crawl_root)]},
    }
    registry = FakeRegistry()

    result = init("ACME-Q2", elsewhere, registry, config)

    assert result["owner"] == "owner-a"
    assert registry.calls[0]["owner"] == "owner-a"
    assert registry.calls[0]["path"] == str(elsewhere / "ACME-Q2")
    assert (elsewhere / "ACME-Q2" / "resources").is_dir()
    assert read_index(elsewhere / "ACME-Q2")["registry"] == "aws"


def test_init_outside_every_crawl_root_is_refused_with_two_users_and_names_the_ambiguity(tmp_path, crawl_root):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    config = {
        "registry": {"name": "home"},
        "users": {
            "a@example.test": {"owner": "owner-a", "nfs_roots": [str(crawl_root)]},
            "b@example.test": {"owner": "owner-b", "nfs_roots": [str(crawl_root / "other")]},
        },
    }
    registry = FakeRegistry()

    with pytest.raises(NotebookError, match="ambiguous") as refused:
        init("ACME-Q2", elsewhere, registry, config)
    assert "owner-b" in str(refused.value) and "owner-a" in str(refused.value)
    assert registry.calls == []
    assert not (elsewhere / "ACME-Q2").exists()


def test_init_outside_every_crawl_root_with_no_user_is_refused_and_publishes_nothing(tmp_path, config):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    registry = FakeRegistry()

    with pytest.raises(NotebookError, match="crawl root"):
        init("ACME-Q2", elsewhere, registry, config)
    assert registry.calls == []
    assert not (elsewhere / "ACME-Q2").exists()


def test_init_refuses_a_config_without_a_registry_name_and_creates_nothing(crawl_root, config):
    registry = FakeRegistry()
    config = {key: value for key, value in config.items() if key != "registry"}

    with pytest.raises(NotebookError, match="registry.name"):
        init("ACME-Q2", crawl_root, registry, config)
    assert registry.calls == []
    assert not (crawl_root / "ACME-Q2").exists()


def test_init_takes_the_owner_of_the_innermost_crawl_root(tmp_path):
    # Two nested roots with different owners: the deeper root's mapping decides the owner.
    outer = tmp_path / "outer"
    inner = outer / "inner"
    inner.mkdir(parents=True)
    config = {
        "registry": {"name": "home"},
        "users": {"a@example.test": {"owner": "owner-a", "nfs_roots": [str(outer)]}},
        "shared": {"owner": "family", "nfs_roots": [str(inner)]},
    }
    registry = FakeRegistry()

    result = init("ACME-Q2", inner, registry, config)

    assert result["owner"] == "family"
    assert registry.calls[0]["owner"] == "family"


def test_init_with_an_unreachable_registry_creates_the_folder_and_reports_unpublished(crawl_root, config):
    registry = FakeRegistry(error=httpx.ConnectError("connection refused"))

    result = init("ACME-Q2", crawl_root, registry, config)

    assert (crawl_root / "ACME-Q2" / "resources").is_dir()
    assert result["published"] is False
    assert "not published" in result["message"]
    assert "the next commit publishes it" in result["message"]


def test_init_with_a_registry_server_error_creates_the_folder_and_reports_unpublished(crawl_root, config):
    registry = FakeRegistry(error=RegistryError(503, "try later"))

    result = init("ACME-Q2", crawl_root, registry, config)

    assert (crawl_root / "ACME-Q2").is_dir()
    assert result["published"] is False


def test_init_refused_by_the_registry_name_taken_creates_nothing(crawl_root, config):
    registry = FakeRegistry(answer={"refused": True, "reason": "the name is held by another project"})

    with pytest.raises(NotebookError, match="the name is held by another project"):
        init("ACME-Q2", crawl_root, registry, config)
    assert not (crawl_root / "ACME-Q2").exists()


def test_a_failed_folder_creation_after_a_publish_removes_the_registry_record(crawl_root, config, monkeypatch):
    # Follow-up 1 of session 2: the record went up, so when the folder cannot be made the record is removed again.
    def disk_full(folder, name, project_id):
        raise OSError("disk full")

    monkeypatch.setattr("ragnart.notebook._write_project_toml", disk_full)
    registry = FakeRegistry()

    with pytest.raises(OSError, match="disk full"):
        init("ACME-Q2", crawl_root, registry, config)
    assert registry.removed == [registry.calls[0]["id"]]


def test_a_failed_folder_creation_when_the_registry_is_unreachable_removes_nothing(crawl_root, config, monkeypatch):
    # No record was published, so there is nothing for the rollback to remove.
    def disk_full(folder, name, project_id):
        raise OSError("disk full")

    monkeypatch.setattr("ragnart.notebook._write_project_toml", disk_full)
    registry = FakeRegistry(error=httpx.ConnectError("connection refused"))

    with pytest.raises(OSError, match="disk full"):
        init("ACME-Q2", crawl_root, registry, config)
    assert registry.removed == []


def test_init_with_a_client_error_from_the_registry_raises_and_creates_nothing(crawl_root, config):
    registry = FakeRegistry(error=RegistryError(401, "bad secret"))

    with pytest.raises(RegistryError):
        init("ACME-Q2", crawl_root, registry, config)
    assert not (crawl_root / "ACME-Q2").exists()


def test_a_name_with_quotes_and_backslashes_reads_back_exactly(crawl_root, config):
    name = 'ACME "Q2" \\ strategy'

    init(name, crawl_root, FakeRegistry(), config)

    marker = parse_project_toml(str(crawl_root / name / ".ragnart" / "project.toml"))
    assert marker["name"] == name
