"""
Tests for ragnart/notebook.py add (C.7): the copies into resources/, the non-replacing link (R3), the labels, the
provenance of each copy, the --no-commit path, and the refusals.

The registry is a small FakeRegistry with the RegistryClient methods add and commit use. No live registry is contacted. Every notebook is
made under pytest's tmp_path, and the queue database for the item-origin test is a scratch file, never the live one.
"""

from __future__ import annotations

import copy
import json
import os
import sqlite3
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pytest

from conftest import copy_test_catalogue
from ragnart import cli
from ragnart.config import state_db_path
from ragnart.hashing import hash_file
from ragnart.notebook import TEMP_PREFIX, NotebookError, add, commit, init, provenance_path, read_index
from ragnart.lock import ENV_HOLDERS

PROJECT_NAME = "ACME-Q2"


class FakeRegistry:
    """
    Stands in for RegistryClient. An upload is held once its wait() reports it completed, which every wait does here.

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
    """A freshly initialised notebook, the config add reads, its folder, and the fake registry."""

    root: Path
    config: dict
    registry: FakeRegistry
    downloads: Path


def _config(crawl: Path, secret: Path, db_base: Path, admitted: Path) -> dict:
    """
    A ragnart.yaml dict: two crawl roots owned by the test owner (the notebook's, and the folder the tests take files
    from, so the filesystem source admits them), this host's secret file under the source id 'nas', and a queue database
    folder.
    """
    return {
        "db_base_path": str(db_base),
        "sources": copy_test_catalogue(),
        "registry": {"name": "home"},
        "shared": {"owner": "test-owner", "nfs_roots": [str(crawl), str(admitted)]},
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
    config = _config(crawl, secret, tmp_path / "db", downloads)
    registry = FakeRegistry()
    init(PROJECT_NAME, crawl, registry, config)
    registry.publishes.clear()
    return Notebook(root=crawl / PROJECT_NAME, config=config, registry=registry, downloads=downloads)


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

    result = add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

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
    assert item["content_hash"] == hash_file(str(nb.root / "resources" / "notes.md"))[1]
    # --no-commit submits nothing to the registry.
    assert nb.registry.upserts == []


def test_provenance_file_gets_the_umask_mode_not_0600(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")
    previous = os.umask(0o027)
    try:
        add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)
    finally:
        os.umask(previous)

    assert stat.S_IMODE(os.stat(provenance_path(nb.root, "Resource-1")).st_mode) == 0o640


def test_add_with_commit_submits_the_copy_and_indexes_it(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")

    result = add([str(source)], nb.root, nb.registry, nb.config)

    assert result["commit"]["counts"]["indexed"] == 1
    [submitted] = nb.registry.upserts
    assert submitted["metadata"] == {"label": "Resource-1"}
    [item] = read_index(nb.root)["items"]
    assert item["outcome"] == "indexed"


def test_an_added_row_carries_the_index_registry(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")

    add([str(source)], nb.root, nb.registry, nb.config)

    index = read_index(nb.root)
    assert index["registry"] == "home"
    [item] = index["items"]
    assert item["registry"] == "home"


def test_same_content_added_again_is_already_present_and_adds_no_item(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

    result = add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

    assert result["copies"] == [
        {"path": "resources/notes.md", "label": "Resource-1", "outcome": "already present", "reason": None}
    ]
    index = read_index(nb.root)
    assert len(index["items"]) == 1
    assert index["next"]["Resource"] == 2


def test_different_content_added_again_is_refused_and_nothing_is_replaced(nb):
    source = _write(nb.downloads / "notes.md", "first\n")
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)
    _write(source, "second\n")

    result = add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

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

    result = add([str(folder)], nb.root, nb.registry, nb.config, no_commit=True)

    paths = [row["path"] for row in result["copies"]]
    assert paths == ["resources/docs/a.md", "resources/docs/sub/b.md"]
    assert (nb.root / "resources" / "docs" / "sub" / "b.md").read_text(encoding="utf-8") == "b\n"
    assert [row["label"] for row in result["copies"]] == ["Resource-1", "Resource-2"]


def test_a_page_records_its_url_and_fetch_time(nb):
    page = _write(nb.downloads / "report.md", "page text\n")

    result = add(
        [str(page)], nb.root, nb.registry, nb.config, no_commit=True,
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


def test_a_page_saved_outside_every_crawl_root_is_admitted(nb):
    # The skill saves a fetched page to a temporary file (D28: a page belongs to no registry).
    page = _write(nb.downloads.parent / "tmp" / "page.md", "page text\n")

    result = add(
        [str(page)], nb.root, nb.registry, nb.config, no_commit=True,
        page_url="https://example.test/page", fetched_at="2026-12-01T16:39:33+00:00",
    )

    [row] = result["copies"]
    assert row["outcome"] == "pending"
    assert (nb.root / "resources" / "page.md").read_text(encoding="utf-8") == "page text\n"
    record = json.loads(provenance_path(nb.root, row["label"]).read_text(encoding="utf-8"))
    assert record["origin"]["kind"] == "page"
    assert record["origin"]["url"] == "https://example.test/page"


def test_a_page_under_a_denied_real_path_is_refused(nb):
    denied = nb.downloads.parent / "denied"
    page = _write(denied / "page.md", "page text\n")
    config = copy.deepcopy(nb.config)
    for entry in config["sources"].values():
        if entry["connector"] == "filesystem":
            entry["deny_real_paths"] = [str(denied)]

    result = add(
        [str(page)], nb.root, nb.registry, config, no_commit=True,
        page_url="https://example.test/page", fetched_at="2026-12-01T16:39:33+00:00",
    )

    [row] = result["copies"]
    assert row["outcome"] == "refused"
    assert "denied real path" in row["reason"]
    assert not (nb.root / "resources" / "page.md").exists()
    assert read_index(nb.root)["items"] == []


def test_a_page_needs_exactly_one_file_and_both_its_url_and_time(nb):
    first = _write(nb.downloads / "a.md", "a\n")
    second = _write(nb.downloads / "b.md", "b\n")

    with pytest.raises(NotebookError, match="one saved file"):
        add([str(first), str(second)], nb.root, nb.registry, nb.config, no_commit=True,
            page_url="https://example.test/", fetched_at="2026-11-21T09:59:00+00:00")
    with pytest.raises(NotebookError, match="go together"):
        add([str(first)], nb.root, nb.registry, nb.config, no_commit=True, page_url="https://example.test/")
    with pytest.raises(NotebookError, match="go together"):
        add([str(first)], nb.root, nb.registry, nb.config, no_commit=True, fetched_at="2026-11-21T09:59:00+00:00")
    assert read_index(nb.root)["items"] == []


def test_a_file_from_the_queue_records_the_item_it_came_from(nb):
    # The queue holds a completed row for the original file: its key is the NAS path it was indexed under.
    original = _write(nb.downloads / "plan.md", "plan\n")
    key = "/srv/nas/owner-a/Notes/plan.md"
    db = Path(state_db_path(nb.config))
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE ingestion_queue (file_path TEXT PRIMARY KEY, status TEXT, origin_path TEXT)")
    conn.execute("INSERT INTO ingestion_queue VALUES (?, 'completed', ?)", (key, str(original)))
    conn.commit()
    conn.close()

    result = add([str(original)], nb.root, nb.registry, nb.config, no_commit=True)

    label = result["copies"][0]["label"]
    record = json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))
    assert record["origin"] == {"kind": "item", "source_id": "nas", "key": key}


def test_a_file_not_in_the_queue_records_its_path(nb):
    original = _write(nb.downloads / "plan.md", "plan\n")

    result = add([str(original)], nb.root, nb.registry, nb.config, no_commit=True)

    label = result["copies"][0]["label"]
    record = json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))
    assert record["origin"] == {"kind": "path", "path": str(original)}


def test_temporary_copies_are_removed_on_every_outcome(nb):
    source = _write(nb.downloads / "notes.md", "first\n")
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)
    _write(source, "second\n")
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

    assert _temp_files(nb.root) == []


def test_a_label_is_never_reused_after_its_file_is_removed(nb):
    first = _write(nb.downloads / "a.md", "a\n")
    second = _write(nb.downloads / "b.md", "b\n")
    add([str(first)], nb.root, nb.registry, nb.config)
    add([str(second)], nb.root, nb.registry, nb.config)
    # The operator deletes a.md; the next commit removes its item from the index.
    (nb.root / "resources" / "a.md").unlink()
    commit(nb.root, nb.registry, nb.config)
    assert [item["label"] for item in read_index(nb.root)["items"]] == ["Resource-2"]

    third = _write(nb.downloads / "c.md", "c\n")
    result = add([str(third)], nb.root, nb.registry, nb.config, no_commit=True)

    assert result["copies"][0]["label"] == "Resource-3"


def test_a_path_inside_the_notebook_is_refused(nb):
    inside = _write(nb.root / "resources" / "x.md", "x\n")

    with pytest.raises(NotebookError, match="overlaps"):
        add([str(inside)], nb.root, nb.registry, nb.config, no_commit=True)
    with pytest.raises(NotebookError, match="overlaps"):
        add([str(nb.root)], nb.root, nb.registry, nb.config, no_commit=True)


def test_a_folder_holding_the_notebook_is_refused(nb):
    # Copying the folder above the notebook would copy the notebook into itself.
    with pytest.raises(NotebookError, match="overlaps"):
        add([str(nb.root.parent)], nb.root, nb.registry, nb.config, no_commit=True)


def test_a_missing_path_is_refused_before_anything_is_copied(nb):
    with pytest.raises(NotebookError, match="does not exist"):
        add([str(nb.downloads / "missing.md")], nb.root, nb.registry, nb.config, no_commit=True)
    assert read_index(nb.root)["items"] == []


def test_add_on_a_host_without_the_ingestion_secret_is_refused(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")
    nb.config["rag"]["nas_ingest"]["secrets"]["nas"] = str(nb.downloads / "absent.secret")

    with pytest.raises(NotebookError, match="not the ingestion host"):
        add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)
    assert not (nb.root / "resources" / "notes.md").exists()


def test_a_file_outside_the_registry_admission_is_refused_and_nothing_is_copied(nb):
    outside = _write(nb.downloads.parent / "elsewhere" / "secret.md", "not admitted\n")

    result = add([str(outside)], nb.root, nb.registry, nb.config, no_commit=True)

    [row] = result["copies"]
    assert row["outcome"] == "refused"
    assert row["path"] == str(outside)
    assert "cannot be added to this notebook" in row["reason"]
    assert not (nb.root / "resources" / "secret.md").exists()
    assert read_index(nb.root)["items"] == []
    assert nb.registry.upserts == []


def test_a_refused_file_does_not_stop_the_admitted_files_of_the_same_add(nb):
    admitted = _write(nb.downloads / "ok.md", "ok\n")
    outside = _write(nb.downloads.parent / "elsewhere" / "no.md", "no\n")

    result = add([str(outside), str(admitted)], nb.root, nb.registry, nb.config, no_commit=True)

    by_path = {row["path"]: row for row in result["copies"]}
    assert by_path[str(outside)]["outcome"] == "refused"
    assert "cannot be added to this notebook" in by_path[str(outside)]["reason"]
    assert by_path["resources/ok.md"]["outcome"] == "pending"
    assert (nb.root / "resources" / "ok.md").read_text(encoding="utf-8") == "ok\n"
    assert not (nb.root / "resources" / "no.md").exists()
    assert [item["path"] for item in read_index(nb.root)["items"]] == ["resources/ok.md"]


def test_add_is_refused_when_the_ragnart_yaml_registry_is_not_the_index_registry(nb):
    source = _write(nb.downloads / "notes.md", "hello\n")
    config = copy.deepcopy(nb.config)
    config["registry"]["name"] = "aws"

    with pytest.raises(NotebookError, match="'home'.*'aws'"):
        add([str(source)], nb.root, nb.registry, config, no_commit=True)

    assert not (nb.root / "resources" / "notes.md").exists()
    assert read_index(nb.root)["items"] == []


def _project_id(root: Path) -> str:
    """The id a notebook's project.toml carries, read back from the file the test notebook wrote."""
    from ragnart.projects import parse_project_toml

    return parse_project_toml(str(root / ".ragnart" / "project.toml"))["id"]


def test_add_without_commit_bumps_resources_changed_at_at_add_time(nb):
    # A new resource changes the notebook when it is added, not only when a later commit submits it (D67).
    source = _write(nb.downloads / "notes.md", "hello\n")

    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

    index = read_index(nb.root)
    [item] = index["items"]
    assert item["outcome"] == "pending"
    assert index["resources_changed_at"] is not None
    assert datetime.fromisoformat(index["resources_changed_at"]) <= datetime.fromisoformat(item["updated_at"])
    assert nb.registry.upserts == []


# ---------------------------------------------------------------------------
# add --origin (CF6, D72 to D74): external material, admitted outside the crawl roots
# ---------------------------------------------------------------------------

EXTERNAL_URI = "mail://mailbox/AAMkADkyZ-1"
EXTERNAL_PARENT = "mail://mailbox/thread-9"


def _external_config(nb, schemes=("mail",)) -> dict:
    """The notebook's configuration with an external_origins allowlist of these schemes (D74)."""
    config = copy.deepcopy(nb.config)
    config["external_origins"] = {"schemes": list(schemes)}
    return config


COMPOSITE_URI = "slack+https://team.example.invalid/archives/C1/p1"


@pytest.mark.parametrize("origin", [
    "slack+https:///archives/C1/p1",
    "slack++https://team.example.invalid/x",
    "slack+ftp://team.example.invalid/x",
    "aya+file://host.example.invalid/meeting.md",
    "slack+https+https://team.example.invalid/x",
])
def test_a_composite_origin_with_a_bad_inner_url_is_refused_before_anything_is_copied(nb, origin):
    report = _write(nb.downloads / "report.md", "report\n")

    with pytest.raises(NotebookError, match=r"is not <connector>\+<absolute URL>"):
        add([str(report)], nb.root, nb.registry, _external_config(nb, ("slack+https", "slack+ftp", "aya+file")),
            no_commit=True, origin=origin)

    assert not (nb.root / "resources" / "report.md").exists()


def test_a_composite_origin_with_an_openable_url_is_added_under_its_full_uri(nb):
    report = _write(nb.downloads / "report.md", "report\n")

    add([str(report)], nb.root, nb.registry, _external_config(nb, ("slack+https",)), no_commit=True,
        origin=COMPOSITE_URI, title="Thread", accessed_at="2026-12-02T09:00:00+00:00")

    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origins"][0]["uri"] == COMPOSITE_URI
    assert record["origins"][0]["kind"] == "external"


def test_a_composite_parent_with_a_bad_inner_url_is_refused(nb):
    report = _write(nb.downloads / "report.md", "report\n")

    with pytest.raises(NotebookError, match=r"--parent 'slack\+https:///thread/1' is not <connector>\+<absolute URL>"):
        add([str(report)], nb.root, nb.registry, _external_config(nb, ("mail",)), no_commit=True,
            origin=EXTERNAL_URI, parent="slack+https:///thread/1")

    assert not (nb.root / "resources" / "report.md").exists()


def test_a_composite_parent_with_an_openable_url_is_accepted(nb):
    report = _write(nb.downloads / "report.md", "report\n")

    add([str(report)], nb.root, nb.registry, _external_config(nb, ("mail", "slack+https")), no_commit=True,
        origin=EXTERNAL_URI, parent="slack+https://team.example.invalid/thread/1")

    assert (nb.root / "resources" / "report.md").is_file()


def _outside_every_crawl_root(nb, name: str, text: str = "material\n") -> Path:
    """A file in a folder that is neither a crawl root nor under one (the downloads folder is admitted, so not that)."""
    return _write(nb.downloads.parent / "mail-export" / name, text)


def test_an_external_file_outside_every_crawl_root_is_added_with_its_origin(nb):
    report = _outside_every_crawl_root(nb, "report.md", "quarterly figures\n")

    result = add(
        [str(report)], nb.root, nb.registry, _external_config(nb), no_commit=True,
        origin=EXTERNAL_URI, parent=EXTERNAL_PARENT, title="Q2 report", accessed_at="2026-12-05T10:00:00+00:00",
    )

    [row] = result["copies"]
    assert row["outcome"] == "pending"
    assert (nb.root / "resources" / "report.md").read_text(encoding="utf-8") == "quarterly figures\n"
    record = json.loads(provenance_path(nb.root, row["label"]).read_text(encoding="utf-8"))
    assert record["origin"] == {
        "kind": "external",
        "uri": EXTERNAL_URI,
        "parent": EXTERNAL_PARENT,
        "title": "Q2 report",
        "accessed_at": "2026-12-05T10:00:00+00:00",
    }
    assert record["path"] == "resources/report.md"


def test_accessed_at_defaults_to_the_time_of_the_add_and_parent_and_title_are_none(nb):
    report = _outside_every_crawl_root(nb, "note.md")

    result = add([str(report)], nb.root, nb.registry, _external_config(nb), no_commit=True, origin=EXTERNAL_URI)

    record = json.loads(provenance_path(nb.root, result["copies"][0]["label"]).read_text(encoding="utf-8"))
    assert record["origin"]["kind"] == "external"
    assert record["origin"]["parent"] is None and record["origin"]["title"] is None
    accessed = datetime.fromisoformat(record["origin"]["accessed_at"])
    assert accessed.tzinfo is not None
    assert accessed == datetime.fromisoformat(record["added_at"])


def test_an_external_file_inside_a_crawl_root_is_accepted_too(nb):
    # Origin and admission are separate questions (D73): a file under a crawl root may carry an origin.
    inside = _write(nb.root.parent / "loose-note.md", "in the crawl root\n")

    result = add([str(inside)], nb.root, nb.registry, _external_config(nb), no_commit=True, origin=EXTERNAL_URI)

    [row] = result["copies"]
    assert row["outcome"] == "pending"
    record = json.loads(provenance_path(nb.root, row["label"]).read_text(encoding="utf-8"))
    assert record["origin"]["uri"] == EXTERNAL_URI


def test_a_binary_external_file_is_copied_byte_for_byte_and_committed(nb):
    blob = nb.downloads.parent / "mail-export" / "attachment.bin"
    blob.parent.mkdir(parents=True, exist_ok=True)
    payload = b"\x00\xff\x10PK\x03\x04 binary \x00 attachment"
    blob.write_bytes(payload)

    result = add(
        [str(blob)], nb.root, nb.registry, _external_config(nb), no_commit=False, origin=EXTERNAL_URI,
    )

    [row] = result["copies"]
    assert (nb.root / "resources" / "attachment.bin").read_bytes() == payload
    assert row["outcome"] in ("pending", "indexed")
    assert len(nb.registry.upserts) == 1
    assert nb.registry.upserts[0]["content_hash"] == hash_file(str(blob))[1]
    record = json.loads(provenance_path(nb.root, row["label"]).read_text(encoding="utf-8"))
    assert record["origin"]["kind"] == "external"


def test_a_disallowed_scheme_is_refused_naming_the_scheme_and_the_allowed_list(nb):
    report = _outside_every_crawl_root(nb, "report.md")

    with pytest.raises(NotebookError) as info:
        add([str(report)], nb.root, nb.registry, _external_config(nb, ("mail", "chat")), no_commit=True,
            origin="sharepoint://site/doc-1")

    assert str(info.value) == (
        "origin scheme 'sharepoint' is not in this registry's external_origins.schemes "
        "(allowed: chat, mail)"
    )
    assert not (nb.root / "resources" / "report.md").exists()
    assert read_index(nb.root)["items"] == []


def test_an_empty_allowlist_names_none_as_allowed(nb):
    report = _outside_every_crawl_root(nb, "report.md")

    with pytest.raises(NotebookError) as info:
        add([str(report)], nb.root, nb.registry, _external_config(nb, ()), no_commit=True, origin=EXTERNAL_URI)
    assert str(info.value) == (
        "origin scheme 'mail' is not in this registry's external_origins.schemes (allowed: none)"
    )

    with pytest.raises(NotebookError, match="allowed: none"):
        add([str(report)], nb.root, nb.registry, nb.config, no_commit=True, origin=EXTERNAL_URI)


def test_https_gets_no_exemption_on_origin(nb):
    report = _outside_every_crawl_root(nb, "page.md")

    with pytest.raises(NotebookError) as info:
        add([str(report)], nb.root, nb.registry, _external_config(nb), no_commit=True,
            origin="https://example.test/report")
    assert str(info.value) == (
        "origin scheme 'https' is not in this registry's external_origins.schemes (allowed: mail)"
    )

    result = add([str(report)], nb.root, nb.registry, _external_config(nb, ("mail", "https")), no_commit=True,
                 origin="https://example.test/report")
    assert result["copies"][0]["outcome"] == "pending"


def test_the_scheme_is_compared_lowercased_and_shown_as_typed_when_refused(nb):
    report = _outside_every_crawl_root(nb, "report.md")

    result = add([str(report)], nb.root, nb.registry, _external_config(nb, ("MAIL",)), no_commit=True,
                 origin="Mail://mailbox/1")
    assert result["copies"][0]["outcome"] == "pending"

    with pytest.raises(NotebookError) as info:
        add([str(report)], nb.root, nb.registry, _external_config(nb), no_commit=True, origin="Chat://room/1")
    assert str(info.value).startswith("origin scheme 'Chat' is not in")


@pytest.mark.parametrize("origin", ["mail:/box/1", "mail://", "no-scheme-here", "mail://has space", "://nothing"])
def test_a_malformed_origin_is_refused_as_not_a_uri(nb, origin):
    report = _outside_every_crawl_root(nb, "report.md")

    with pytest.raises(NotebookError) as info:
        add([str(report)], nb.root, nb.registry, _external_config(nb), no_commit=True, origin=origin)

    assert str(info.value) == f"--origin '{origin}' is not a URI of the form <scheme>://..."


def test_a_malformed_parent_is_refused_and_nothing_is_copied(nb):
    report = _outside_every_crawl_root(nb, "report.md")

    with pytest.raises(NotebookError) as info:
        add([str(report)], nb.root, nb.registry, _external_config(nb), no_commit=True,
            origin=EXTERNAL_URI, parent="thread 9")

    assert str(info.value) == "--parent 'thread 9' is not a URI of the form <scheme>://..."
    assert not (nb.root / "resources" / "report.md").exists()


def test_origin_and_page_url_together_are_refused(nb):
    report = _outside_every_crawl_root(nb, "report.md")

    with pytest.raises(NotebookError, match="two routes for a file"):
        add([str(report)], nb.root, nb.registry, _external_config(nb), no_commit=True,
            origin=EXTERNAL_URI, page_url="https://example.test/", fetched_at="2026-12-05T10:00:00+00:00")


@pytest.mark.parametrize("extra", [
    {"parent": EXTERNAL_PARENT},
    {"title": "Q2 report"},
    {"accessed_at": "2026-12-05T10:00:00+00:00"},
])
def test_parent_title_and_accessed_at_go_only_with_origin(nb, extra):
    report = _outside_every_crawl_root(nb, "report.md")

    with pytest.raises(NotebookError, match="only with --origin"):
        add([str(report)], nb.root, nb.registry, _external_config(nb), no_commit=True, **extra)
    assert read_index(nb.root)["items"] == []


def test_an_external_add_takes_exactly_one_file(nb):
    first = _outside_every_crawl_root(nb, "a.md")
    second = _outside_every_crawl_root(nb, "b.md")
    folder = first.parent

    with pytest.raises(NotebookError, match="one file at a time"):
        add([str(first), str(second)], nb.root, nb.registry, _external_config(nb), no_commit=True,
            origin=EXTERNAL_URI)
    with pytest.raises(NotebookError, match="is not a file"):
        add([str(folder)], nb.root, nb.registry, _external_config(nb), no_commit=True, origin=EXTERNAL_URI)
    assert read_index(nb.root)["items"] == []


def test_a_denied_path_is_still_refused_for_an_external_file(nb):
    denied = nb.downloads.parent / "denied"
    report = _write(denied / "report.md", "not admitted\n")
    config = _external_config(nb)
    for entry in config["sources"].values():
        if entry["connector"] == "filesystem":
            entry["deny_real_paths"] = [str(denied)]

    result = add([str(report)], nb.root, nb.registry, config, no_commit=True, origin=EXTERNAL_URI)

    [row] = result["copies"]
    assert row["outcome"] == "refused"
    assert "denied real path" in row["reason"]
    assert not (nb.root / "resources" / "report.md").exists()
    assert read_index(nb.root)["items"] == []


# ---------------------------------------------------------------------------
# CF6 fix: an --origin given for a file already present (operator decision)
# ---------------------------------------------------------------------------

PRESENT_TEXT = "same bytes already in resources\n"


def _first_copy(nb, text: str = PRESENT_TEXT) -> dict:
    """Add notes.md from the downloads folder (a path origin) without a commit and return the copy row."""
    source = _write(nb.downloads / "notes.md", text)
    [row] = add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)["copies"]
    return row


def _again_external(nb, uri: str = EXTERNAL_URI, text: str = PRESENT_TEXT, **kwargs) -> dict:
    """Add the same bytes again from outside every crawl root, with an external --origin, and return the result."""
    again = _outside_every_crawl_root(nb, "notes.md", text)
    return add([str(again)], nb.root, nb.registry, _external_config(nb), origin=uri, **kwargs)


def test_an_origin_on_a_path_origin_resource_already_present_records_it_and_keeps_the_label(nb, capsys):
    first = _first_copy(nb)
    before = json.loads(provenance_path(nb.root, first["label"]).read_text(encoding="utf-8"))
    assert before["origin"]["kind"] == "path"

    result = _again_external(
        nb, no_commit=True, parent=EXTERNAL_PARENT, title="Q2 notes", accessed_at="2026-12-05T10:00:00+00:00",
    )

    assert result["copies"] == [
        {"path": "resources/notes.md", "label": "Resource-1", "outcome": "origin added", "reason": None}
    ]
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    external = {
        "kind": "external",
        "uri": EXTERNAL_URI,
        "parent": EXTERNAL_PARENT,
        "title": "Q2 notes",
        "accessed_at": "2026-12-05T10:00:00+00:00",
    }
    assert record == {
        "format": 1,
        "label": "Resource-1",
        "path": "resources/notes.md",
        "origins": [external, before["origin"]],
        "origin": external,
        "added_at": before["added_at"],
    }
    assert (nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == PRESENT_TEXT
    assert len(read_index(nb.root)["items"]) == 1
    cli._print_add_result(result)
    assert capsys.readouterr().out == "Resource-1  origin added  resources/notes.md\n"


def test_an_origin_on_a_page_origin_resource_is_added_after_the_page_origin(nb):
    source = _write(nb.downloads / "page.html", "<p>page</p>\n")
    add(
        [str(source)], nb.root, nb.registry, nb.config, no_commit=True,
        page_url="https://example.test/page", fetched_at="2026-12-01T00:00:00+00:00",
    )
    again = _outside_every_crawl_root(nb, "page.html", "<p>page</p>\n")

    result = add([str(again)], nb.root, nb.registry, _external_config(nb), no_commit=True, origin=EXTERNAL_URI)

    assert result["copies"][0]["outcome"] == "origin added"
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origin"]["kind"] == "page"
    assert [o["kind"] for o in record["origins"]] == ["page", "external"]
    assert record["origins"][1]["uri"] == EXTERNAL_URI


def test_an_origin_on_a_resource_with_no_provenance_file_writes_one(nb, capsys):
    first = _first_copy(nb)
    provenance_path(nb.root, first["label"]).unlink()

    result = _again_external(nb, no_commit=True)

    assert result["copies"][0]["outcome"] == "origin added"
    assert result["copies"][0]["label"] == "Resource-1"
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert record["origin"]["kind"] == "external"
    assert record["origin"]["uri"] == EXTERNAL_URI
    assert record["origin"]["accessed_at"] == record["added_at"]
    assert record["origins"] == [record["origin"]]
    assert record["path"] == "resources/notes.md"
    cli._print_add_result(result)
    assert capsys.readouterr().out == "Resource-1  origin added  resources/notes.md\n"


def test_a_different_external_origin_is_added_after_the_one_already_recorded(nb):
    _again_external(nb, no_commit=True)
    provenance = provenance_path(nb.root, "Resource-1")
    first = json.loads(provenance.read_text(encoding="utf-8"))["origin"]

    result = _again_external(nb, uri="mail://mailbox/other-message", no_commit=True)

    assert result["copies"][0]["outcome"] == "origin added"
    assert result["copies"][0]["reason"] is None
    record = json.loads(provenance.read_text(encoding="utf-8"))
    assert record["origin"] == first
    assert [o.get("uri") for o in record["origins"]] == [EXTERNAL_URI, "mail://mailbox/other-message"]
    assert _temp_files(nb.root) == []
    assert read_index(nb.root)["next"]["Resource"] == 2


def test_an_item_origin_is_kept_and_an_external_origin_is_added_after_it(nb):
    first = _first_copy(nb)
    provenance = provenance_path(nb.root, first["label"])
    record = json.loads(provenance.read_text(encoding="utf-8"))
    record["origin"] = {"kind": "item", "source_id": "nas", "key": "ragnart://nas/report-7"}
    record["origins"] = [record["origin"]]
    provenance.write_text(json.dumps(record), encoding="utf-8")

    result = _again_external(nb, no_commit=True)

    assert result["copies"][0]["outcome"] == "origin added"
    record = json.loads(provenance.read_text(encoding="utf-8"))
    assert record["origin"] == {"kind": "item", "source_id": "nas", "key": "ragnart://nas/report-7"}
    assert [o["kind"] for o in record["origins"]] == ["item", "external"]


def test_the_same_external_origin_again_is_idempotent_and_prints_already_present(nb, capsys):
    _again_external(nb, no_commit=True, title="first title")
    provenance = provenance_path(nb.root, "Resource-1")
    before = provenance.read_bytes()

    result = _again_external(nb, no_commit=True, title="second title")

    assert result["copies"] == [
        {"path": "resources/notes.md", "label": "Resource-1", "outcome": "already present", "reason": None}
    ]
    assert provenance.read_bytes() == before
    cli._print_add_result(result)
    assert capsys.readouterr().out == "Resource-1  already present  resources/notes.md\n"


def test_without_an_origin_a_file_already_present_keeps_its_origin(nb):
    first = _first_copy(nb)
    provenance = provenance_path(nb.root, first["label"])
    before = provenance.read_bytes()

    result = add([str(nb.downloads / "notes.md")], nb.root, nb.registry, nb.config, no_commit=True)

    assert result["copies"] == [
        {"path": "resources/notes.md", "label": "Resource-1", "outcome": "already present", "reason": None}
    ]
    assert provenance.read_bytes() == before


def test_an_origin_on_a_committed_file_already_present_is_not_submitted_again(nb):
    source = _write(nb.downloads / "notes.md", PRESENT_TEXT)
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=False)
    assert len(nb.registry.upserts) == 1

    result = _again_external(nb, no_commit=False)

    assert result["copies"][0]["outcome"] == "origin added"
    assert result["commit"] is not None
    assert len(nb.registry.upserts) == 1
    record = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert [o["kind"] for o in record["origins"]] == ["external", "path"]


def test_an_origin_on_a_pending_file_already_present_is_submitted_by_the_add_commit(nb):
    _first_copy(nb)
    assert nb.registry.upserts == []

    result = _again_external(nb, no_commit=False)

    assert result["copies"][0]["outcome"] == "origin added"
    [submitted] = nb.registry.upserts
    assert submitted["content_hash"] == hash_file(str(nb.root / "resources" / "notes.md"))[1]
    assert submitted["metadata"]["label"] == "Resource-1"


def test_an_origin_on_a_file_already_present_that_is_not_indexed_is_refused(nb):
    _write(nb.root / "resources" / "notes.md", PRESENT_TEXT)

    with pytest.raises(NotebookError, match="is already present but is not indexed"):
        _again_external(nb, no_commit=True)

    assert not provenance_path(nb.root, "Resource-1").exists()
    assert read_index(nb.root)["items"] == []


def test_an_unreadable_provenance_file_is_refused_and_not_overwritten(nb):
    first = _first_copy(nb)
    provenance = provenance_path(nb.root, first["label"])
    provenance.write_text("{not json", encoding="utf-8")

    with pytest.raises(NotebookError, match="^the provenance of Resource-1 at .* cannot be read"):
        _again_external(nb, no_commit=True)

    assert provenance.read_text(encoding="utf-8") == "{not json"


# --url (D94): the .url shortcut the caller wrote is added with its external origin and no crawl-root admission.

URL_LINK = "https://example.invalid/reports/q2"


def _shortcut_file(tmp_path, link: str = URL_LINK, name: str = "q2.url") -> Path:
    """A .url shortcut outside every crawl root, as the CLI writes it."""
    folder = tmp_path / "shortcuts"
    folder.mkdir(parents=True, exist_ok=True)
    return _write(folder / name, f"[InternetShortcut]\nURL={link}\n")


def test_url_with_origin_or_page_url_is_refused(nb, tmp_path):
    shortcut = _shortcut_file(tmp_path)

    with pytest.raises(NotebookError, match="is its own route"):
        add([str(shortcut)], nb.root, nb.registry, nb.config, no_commit=True, url=URL_LINK, origin=EXTERNAL_URI)
    with pytest.raises(NotebookError, match="is its own route"):
        add([str(shortcut)], nb.root, nb.registry, nb.config, no_commit=True, url=URL_LINK,
            page_url="https://example.invalid/", fetched_at="2026-12-05T10:00:00+00:00")
    assert read_index(nb.root)["items"] == []


def test_url_with_parent_is_refused(nb, tmp_path):
    shortcut = _shortcut_file(tmp_path)

    with pytest.raises(NotebookError, match="--parent goes only with --origin"):
        add([str(shortcut)], nb.root, nb.registry, nb.config, no_commit=True, url=URL_LINK, parent=EXTERNAL_PARENT)
    assert read_index(nb.root)["items"] == []


def test_url_takes_title_and_accessed_at(nb, tmp_path):
    shortcut = _shortcut_file(tmp_path)

    result = add(
        [str(shortcut)], nb.root, nb.registry, nb.config, no_commit=True,
        url=URL_LINK, title="Q2 reports", accessed_at="2026-12-05T10:00:00+00:00",
    )

    assert result["copies"][0]["outcome"] == "pending"


def test_url_needs_exactly_one_file_that_is_a_file(nb, tmp_path):
    first = _shortcut_file(tmp_path, name="a.url")
    second = _shortcut_file(tmp_path, name="b.url")

    with pytest.raises(NotebookError, match="one file at a time: give exactly one path with --url"):
        add([str(first), str(second)], nb.root, nb.registry, nb.config, no_commit=True, url=URL_LINK)
    with pytest.raises(NotebookError, match="is not a file: a .url resource is the shortcut file --url writes"):
        add([str(tmp_path / "shortcuts")], nb.root, nb.registry, nb.config, no_commit=True, url=URL_LINK)


def test_a_url_add_records_the_link_as_its_external_origin(nb, tmp_path):
    shortcut = _shortcut_file(tmp_path)

    result = add(
        [str(shortcut)], nb.root, nb.registry, nb.config, no_commit=True,
        url=URL_LINK, title="Q2 reports", accessed_at="2026-12-05T10:00:00+00:00",
    )

    [row] = result["copies"]
    assert (nb.root / "resources" / "q2.url").read_text(encoding="utf-8") == f"[InternetShortcut]\nURL={URL_LINK}\n"
    record = json.loads(provenance_path(nb.root, row["label"]).read_text(encoding="utf-8"))
    assert record["origins"][0]["kind"] == "external"
    assert record["origins"][0]["uri"] == URL_LINK
    assert record["origins"][0]["title"] == "Q2 reports"
    assert record["origins"][0]["accessed_at"] == "2026-12-05T10:00:00+00:00"


def test_the_same_link_added_again_is_already_present(nb, tmp_path):
    first = _shortcut_file(tmp_path)
    add([str(first)], nb.root, nb.registry, nb.config, no_commit=True, url=URL_LINK)
    again = _shortcut_file(tmp_path / "again", name="q2.url")

    result = add([str(again)], nb.root, nb.registry, nb.config, no_commit=True, url=URL_LINK)

    assert result["copies"][0]["outcome"] == "already present"
    assert len(read_index(nb.root)["items"]) == 1


def test_a_different_link_under_the_same_name_is_refused_and_nothing_is_replaced(nb, tmp_path):
    first = _shortcut_file(tmp_path)
    add([str(first)], nb.root, nb.registry, nb.config, no_commit=True, url=URL_LINK)
    other = _shortcut_file(tmp_path / "other", link="https://example.invalid/other", name="q2.url")

    result = add([str(other)], nb.root, nb.registry, nb.config, no_commit=True, url="https://example.invalid/other")

    [row] = result["copies"]
    assert row["outcome"] == "refused"
    assert "Resource-1" in row["reason"]
    assert (nb.root / "resources" / "q2.url").read_text(encoding="utf-8") == f"[InternetShortcut]\nURL={URL_LINK}\n"


# ---------------------------------------------------------------------------
# The built-in transient-file patterns (LF-4): a folder add skips them, a single-file add refuses them
# ---------------------------------------------------------------------------

def test_a_folder_add_skips_builtin_matched_files_and_prunes_matched_folders(nb):
    folder = nb.downloads / "docs"
    _write(folder / "a.md", "a\n")
    _write(folder / "~$x.docx", "lock\n")
    _write(folder / "._x.pdf", "appledouble\n")
    _write(folder / ".DS_Store", "finder\n")
    _write(folder / "._dir" / "inner.md", "inside a matched folder\n")
    _write(folder / "sub" / "Thumbs.db", "thumb\n")
    _write(folder / "sub" / "b.md", "b\n")

    result = add([str(folder)], nb.root, nb.registry, nb.config, no_commit=True)

    paths = [row["path"] for row in result["copies"]]
    assert paths == ["resources/docs/a.md", "resources/docs/sub/b.md"]
    assert not (nb.root / "resources" / "docs" / "._dir").exists()


def test_a_single_file_add_of_a_builtin_matched_file_is_refused_and_nothing_is_added(nb):
    lock = _write(nb.downloads / "~$report.docx", "lock\n")

    with pytest.raises(NotebookError, match=r"matches the built-in ignore pattern '~\$\*'; nothing was added"):
        add([str(lock)], nb.root, nb.registry, nb.config, no_commit=True)

    assert not any((nb.root / "resources").iterdir())


def test_a_single_file_add_refuses_a_matched_file_even_when_another_path_is_fine(nb):
    good = _write(nb.downloads / "good.md", "good\n")
    lock = _write(nb.downloads / "Thumbs.db", "thumb\n")

    with pytest.raises(NotebookError, match="built-in ignore pattern 'Thumbs.db'; nothing was added"):
        add([str(good), str(lock)], nb.root, nb.registry, nb.config, no_commit=True)

    assert list((nb.root / "resources").rglob("good.md")) == []


def test_a_folder_add_copies_a_ragignore_file_as_before(nb):
    # The add of a folder applies the built-in layer only: a .ragignore in the folder is copied as before.
    folder = nb.downloads / "docs"
    _write(folder / "a.md", "a\n")
    _write(folder / ".ragignore", "a.md\n")

    result = add([str(folder)], nb.root, nb.registry, nb.config, no_commit=True)

    paths = sorted(row["path"] for row in result["copies"])
    assert paths == ["resources/docs/.ragignore", "resources/docs/a.md"]


@pytest.mark.parametrize("folder", ["inbox", ".ragnart/dropped"], ids=["inbox", "dropped"])
def test_keep_of_an_inbox_or_dropped_file_a_builtin_pattern_matches_is_refused(nb, folder):
    # The keep branch (an inbox or dropped item) refuses a built-in match the way the single-file add does.
    item = _write(nb.root / folder / "Thumbs.db", "thumbnail cache\n")

    with pytest.raises(NotebookError, match="matches the built-in ignore pattern 'Thumbs.db'; nothing was added"):
        add([str(item)], nb.root, nb.registry, nb.config, no_commit=True)
    assert item.exists()
    assert not (nb.root / "resources" / "Thumbs.db").exists()
    assert nb.registry.upserts == []
