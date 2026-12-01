"""
Tests for utils/rag_notebook_index_migrate.py, the one-time F1 move of each notebook's index.json from format 1 to 2.

Every notebook is a folder under pytest's tmp_path with a hand-built format 1 index (the v0.4a shape, no registry).
The store is a real, writable tmp store.db seeded with the notebook's project row; the tool opens it read-only. The
configuration is the autouse fixture's (conftest.py), so no live registry or path is touched.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from conftest import TEST_REGISTRY_NAME
from ragnart.catalogue import CONNECTOR_FILESYSTEM, single_source_id
from ragnart.config import load_config, store_db_path
from ragnart.notebook import INDEX_FORMAT_VERSION, index_path, read_index
from ragnart.store import StoreDB

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_NAME = "index.json.bak-pre-f1"


@pytest.fixture
def migrate(monkeypatch):
    """utils/rag_notebook_index_migrate.py, loaded the way the other utils tests load their script."""
    name = "rag_notebook_index_migrate"
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "utils" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def filesystem_id() -> str:
    """The id of the test catalogue's one filesystem source: the source the notebooks are homed on."""
    return single_source_id(load_config()["sources"], CONNECTOR_FILESYSTEM)


@pytest.fixture
def store():
    """A writable tmp store, identified as the test registry, closed after the test."""
    path = Path(store_db_path(load_config()))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = StoreDB(str(path))
    db.check_or_set_identity(TEST_REGISTRY_NAME)
    yield db
    db.close()


def _item(label: str, name: str) -> dict:
    """A format 1 item row: the fields v0.4a wrote, and no registry."""
    return {
        "path": f"resources/{name}",
        "label": label,
        "key": f"ACME-Q2/resources/{name}",
        "content_hash": "9f2c0a1e",
        "outcome": "submitted",
        "reason": None,
        "updated_at": "2026-11-20T10:00:00+00:00",
    }


def make_notebook(root: Path) -> bytes:
    """Write a format 1 index.json (two items, one with a non-ASCII name) under root/.ragnart; return its bytes."""
    (root / ".ragnart").mkdir(parents=True, exist_ok=True)
    document = {
        "format": 1,
        "next": {"Resource": 3, "Collateral": 1},
        "items": [_item("Resource-1", "plan.txt"), _item("Resource-2", "Ångström notes.txt")],
    }
    raw = (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    index_path(root).write_bytes(raw)
    return raw


def seed_project(store: StoreDB, project_id: str, root: Path, home: str) -> None:
    """Register a notebook in the store, homed on the given source."""
    store.upsert_project(project_id, str(root), project_id, "owner-a", home)


def _backup(root: Path) -> Path:
    return root / ".ragnart" / BACKUP_NAME


def test_dry_run_changes_nothing(migrate, store, filesystem_id, tmp_path, capsys):
    root = tmp_path / "ACME-Q2"
    raw = make_notebook(root)
    seed_project(store, "ACME-Q2", root, filesystem_id)

    assert migrate.main([]) == 0

    assert index_path(root).read_bytes() == raw
    assert not _backup(root).exists()
    out = capsys.readouterr().out
    assert "would migrate" in out
    assert "migrated" not in out.replace("would migrate", "")


def test_apply_rewrites_format_1_with_the_registry_everywhere_and_keeps_a_byte_identical_backup(
    migrate, store, filesystem_id, tmp_path, capsys
):
    root = tmp_path / "ACME-Q2"
    raw = make_notebook(root)
    seed_project(store, "ACME-Q2", root, filesystem_id)

    assert migrate.main(["--apply"]) == 0

    assert _backup(root).read_bytes() == raw
    document = json.loads(index_path(root).read_text(encoding="utf-8"))
    assert document["format"] == INDEX_FORMAT_VERSION == 2
    assert list(document)[:2] == ["format", "registry"]
    assert document["registry"] == TEST_REGISTRY_NAME
    assert [row["registry"] for row in document["items"]] == [TEST_REGISTRY_NAME, TEST_REGISTRY_NAME]
    assert document["next"] == {"Resource": 3, "Collateral": 1}
    assert document["items"][1]["path"] == "resources/Ångström notes.txt"
    assert read_index(root) == document
    assert "migrated" in capsys.readouterr().out


def test_second_apply_is_a_no_op_and_makes_no_second_backup(migrate, store, filesystem_id, tmp_path, capsys):
    root = tmp_path / "ACME-Q2"
    raw = make_notebook(root)
    seed_project(store, "ACME-Q2", root, filesystem_id)
    assert migrate.main(["--apply"]) == 0
    migrated_bytes = index_path(root).read_bytes()
    capsys.readouterr()

    assert migrate.main(["--apply"]) == 0

    assert index_path(root).read_bytes() == migrated_bytes
    assert _backup(root).read_bytes() == raw
    # commit.lock is the notebook's lock file, taken for the check and left in place by any writer: it is not a backup.
    assert sorted(p.name for p in (root / ".ragnart").iterdir() if p.name.startswith("index.json")) == [
        "index.json",
        BACKUP_NAME,
    ]
    assert "already format 2" in capsys.readouterr().out


def test_a_different_existing_backup_is_refused_and_nothing_is_written(migrate, store, filesystem_id, tmp_path):
    root = tmp_path / "ACME-Q2"
    raw = make_notebook(root)
    seed_project(store, "ACME-Q2", root, filesystem_id)
    _backup(root).write_bytes(b"an older backup\n")

    assert migrate.main(["--apply"]) == 1

    assert index_path(root).read_bytes() == raw
    assert _backup(root).read_bytes() == b"an older backup\n"


def test_an_identical_backup_left_by_an_interrupted_run_is_reused(migrate, store, filesystem_id, tmp_path):
    root = tmp_path / "ACME-Q2"
    raw = make_notebook(root)
    seed_project(store, "ACME-Q2", root, filesystem_id)
    _backup(root).write_bytes(raw)

    assert migrate.main(["--apply"]) == 0

    assert json.loads(index_path(root).read_text(encoding="utf-8"))["format"] == 2
    assert _backup(root).read_bytes() == raw


def test_a_missing_folder_is_reported_and_the_run_goes_on(migrate, store, filesystem_id, tmp_path, capsys):
    gone = tmp_path / "gone"
    root = tmp_path / "ACME-Q2"
    raw = make_notebook(root)
    seed_project(store, "gone", gone, filesystem_id)
    seed_project(store, "ACME-Q2", root, filesystem_id)

    assert migrate.main(["--apply"]) == 0

    out = capsys.readouterr().out
    assert "missing" in out and "gone" in out
    assert _backup(root).read_bytes() == raw
    assert read_index(root)["registry"] == TEST_REGISTRY_NAME


def test_a_notebook_homed_on_another_source_is_not_touched(migrate, store, filesystem_id, tmp_path, capsys):
    root = tmp_path / "ACME-Q2"
    raw = make_notebook(root)
    seed_project(store, "ACME-Q2", root, "some-other-source")

    assert migrate.main(["--apply"]) == 0

    assert index_path(root).read_bytes() == raw
    assert not _backup(root).exists()
    assert "total 0" in capsys.readouterr().out


def test_a_held_commit_lock_fails_that_notebook_and_the_exit_is_nonzero(migrate, store, filesystem_id, tmp_path, monkeypatch):
    root = tmp_path / "ACME-Q2"
    raw = make_notebook(root)
    seed_project(store, "ACME-Q2", root, filesystem_id)

    def held(project_root):
        raise SystemExit(75)

    monkeypatch.setattr(migrate, "acquire_commit_lock", held)

    assert migrate.main(["--apply"]) == 1

    assert index_path(root).read_bytes() == raw
    assert not _backup(root).exists()


def test_an_unknown_format_is_skipped_and_left_alone(migrate, store, filesystem_id, tmp_path, capsys):
    root = tmp_path / "ACME-Q2"
    (root / ".ragnart").mkdir(parents=True)
    raw = b'{"format": 3, "items": []}\n'
    index_path(root).write_bytes(raw)
    seed_project(store, "ACME-Q2", root, filesystem_id)

    assert migrate.main(["--apply"]) == 0

    assert index_path(root).read_bytes() == raw
    assert "skipped" in capsys.readouterr().out
