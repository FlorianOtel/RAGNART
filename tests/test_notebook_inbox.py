"""
Tests for the notebook inbox (NB-B7, design §7.3): keep and restore through `add`, `drop`, `gc` (also at commit), the
inbox listing and the status count. Hand-made inbox items stand in for captures (capture arrives in a later step), and
their sidecars are written with ragnart/inbox.py.

The notebook is made by notebook_fakes.make_notebook under pytest's tmp_path, with the FakeRegistry of that module. No
live registry is contacted and no real queue database is read.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone

import pytest

from conftest import copy_test_catalogue
from notebook_fakes import FakeRegistry, Notebook, make_notebook, write_text
from ragnart import inbox, notebook
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import (
    NotebookError,
    add,
    commit,
    drop,
    external_origin,
    gc,
    inbox_rows,
    init,
    note,
    page_origin,
    project_status,
    provenance_path,
    read_index,
    write_provenance,
)

URL = "https://example.test/report"
FETCHED = "2026-12-01T10:00:00+00:00"
NOW = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def nb(tmp_path, monkeypatch):
    return make_notebook(tmp_path, monkeypatch)


def _inbox_item(nb, name: str, text: str = "captured\n", origin: dict | None = None,
                captured_at: str | None = None) -> None:
    """
    Write an inbox item, and its sidecar when an origin or a capture time is given (a capture writes the sidecar, step 5
    does this for real). Without either, the item has no sidecar.
    """
    write_text(nb.root / "inbox" / name, text)
    if origin is not None or captured_at is not None:
        inbox.write_sidecar(
            inbox.inbox_sidecar_path(nb.root, name),
            inbox.new_inbox_sidecar(f"inbox/{name}", origin, None, captured_at or FETCHED),
        )


def _keep(nb, name: str, *, from_dropped: bool = False, no_commit: bool = True) -> dict:
    folder = nb.root / ".ragnart" / "dropped" if from_dropped else nb.root / "inbox"
    return add([str(folder / name)], nb.root, nb.registry, nb.config, no_commit=no_commit)


def _record(nb, label: str) -> dict:
    return json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))


def _held(nb, rel: str) -> bool:
    """True when the fake registry holds a key for the notebook file `rel` (the key carries the project id)."""
    return any(key.endswith("/" + rel) for key in nb.registry.held)


def _real_age(days: float) -> str:
    """A capture time `days` days before now, for the tests that do not pass a fixed clock to gc."""
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def _age(days: float, seconds: float = 0) -> str:
    return (NOW - timedelta(days=days, seconds=seconds)).isoformat()


def _set_dropped_at(nb, name: str, stamp: str) -> None:
    path = inbox.dropped_sidecar_path(nb.root, name)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["dropped_at"] = stamp
    path.write_text(json.dumps(data), encoding="utf-8")


# ---------------------------------------------------------------------------
# keep: add inbox/<item>
# ---------------------------------------------------------------------------

def test_keep_without_a_sidecar_moves_the_item_with_its_path_origin(nb):
    _inbox_item(nb, "notes.md", "notes\n")

    result = _keep(nb, "notes.md")

    assert result["copies"] == [
        {"path": "resources/notes.md", "label": "Resource-1", "outcome": "pending", "reason": None}
    ]
    assert (nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == "notes\n"
    assert not (nb.root / "inbox" / "notes.md").exists()
    origin = _record(nb, "Resource-1")["origin"]
    assert origin["kind"] == "path"
    assert origin["path"].endswith(os.path.join("inbox", "notes.md"))


def test_keep_with_a_page_sidecar_writes_the_page_origin_and_removes_the_sidecar(nb):
    _inbox_item(nb, "report.md", "report\n", origin=page_origin(URL, FETCHED))

    _keep(nb, "report.md")

    record = _record(nb, "Resource-1")
    assert record["origins"] == [page_origin(URL, FETCHED)]
    assert record["origin"] == page_origin(URL, FETCHED)
    assert not inbox.inbox_sidecar_path(nb.root, "report.md").exists()
    assert not (nb.root / "inbox" / "report.md").exists()


def test_keep_then_commit_submits_the_kept_resource_under_its_label(nb):
    _inbox_item(nb, "report.md", "report\n", origin=page_origin(URL, FETCHED))

    result = _keep(nb, "report.md", no_commit=False)

    assert result["commit"]["files"] == [
        {"path": "resources/report.md", "label": "Resource-1", "outcome": "indexed", "reason": None}
    ]
    assert _held(nb, "resources/report.md")


def test_keep_of_a_uri_already_held_is_already_present_and_removes_the_item(nb):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    _inbox_item(nb, "again.md", "alpha\n", origin=page_origin(URL, FETCHED))

    result = _keep(nb, "again.md")

    assert result["copies"][0]["outcome"] == "already present"
    assert result["copies"][0]["label"] == "Resource-1"
    assert not (nb.root / "inbox" / "again.md").exists()
    assert not inbox.inbox_sidecar_path(nb.root, "again.md").exists()
    assert not (nb.root / "resources" / "again.md").exists()


def test_keep_of_a_uri_held_with_new_bytes_is_updated_in_place_under_its_label(nb):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    _inbox_item(nb, "newer.md", "alpha, revised\n", origin=page_origin(URL, FETCHED))

    result = _keep(nb, "newer.md")

    assert result["copies"][0]["outcome"] == "updated"
    assert result["copies"][0]["label"] == "Resource-1"
    assert (nb.root / "resources" / "a.md").read_text(encoding="utf-8") == "alpha, revised\n"
    assert not (nb.root / "inbox" / "newer.md").exists()


def test_keep_of_bytes_already_held_adds_the_origin_to_that_resource(nb):
    nb.add_resource("a.md", "alpha\n")
    external = external_origin("mail://mailbox/m-1", None, "Thread", FETCHED)
    _inbox_item(nb, "copy.md", "alpha\n", origin=external)

    result = _keep(nb, "copy.md")

    assert result["copies"][0]["outcome"] == "origin added"
    assert result["copies"][0]["label"] == "Resource-1"
    # The copy's only origin was a path, so the external origin takes the primary place (CF-8, no --primary needed).
    origins = _record(nb, "Resource-1")["origins"]
    assert [origin["kind"] for origin in origins] == ["external", "path"]
    assert not inbox.inbox_sidecar_path(nb.root, "copy.md").exists()
    assert not (nb.root / "inbox" / "copy.md").exists()


def test_keep_with_a_name_collision_and_different_bytes_is_refused_and_keeps_the_item(nb):
    nb.add_resource("a.md", "alpha\n")
    _inbox_item(nb, "a.md", "something else\n")

    result = _keep(nb, "a.md")

    assert result["copies"][0]["outcome"] == "refused"
    assert (nb.root / "inbox" / "a.md").read_text(encoding="utf-8") == "something else\n"


def test_keep_takes_the_next_label_and_labels_are_never_reused(nb):
    nb.add_resource("a.md", "alpha\n")
    _inbox_item(nb, "b.md", "beta\n")

    result = _keep(nb, "b.md")

    assert result["copies"][0]["label"] == "Resource-2"
    assert read_index(nb.root)["next"]["Resource"] == 3


def test_keep_refuses_an_origin_flag_because_the_item_keeps_its_own_origin(nb):
    nb.config["external_origins"] = {"schemes": ["mail"]}
    _inbox_item(nb, "c.md", "c\n")

    with pytest.raises(NotebookError, match="keeps the origin"):
        add(
            [str(nb.root / "inbox" / "c.md")], nb.root, nb.registry, nb.config, no_commit=True,
            origin="mail://mailbox/m-2",
        )
    assert (nb.root / "inbox" / "c.md").exists()


def test_keep_refuses_a_folder_in_the_inbox(nb):
    (nb.root / "inbox" / "folder").mkdir(parents=True)

    with pytest.raises(NotebookError, match="not a file"):
        add([str(nb.root / "inbox" / "folder")], nb.root, nb.registry, nb.config, no_commit=True)


@pytest.mark.parametrize("from_dropped", [False, True], ids=["inbox", "dropped"])
def test_keep_refuses_a_symbolic_link_and_leaves_its_target_alone(nb, from_dropped):
    target = nb.root.parent / "outside-target.md"
    write_text(target, "outside\n")
    folder = nb.root / ".ragnart" / "dropped" if from_dropped else nb.root / "inbox"
    folder.mkdir(parents=True, exist_ok=True)
    link = folder / "linked.md"
    link.symlink_to(target)
    where = ".ragnart/dropped" if from_dropped else "inbox"

    result = _keep(nb, "linked.md", from_dropped=from_dropped)

    assert result["copies"][0]["outcome"] == "refused"
    assert result["copies"][0]["reason"] == f"{where}/linked.md is a symbolic link; it cannot be kept"
    assert link.is_symlink()
    assert target.read_text(encoding="utf-8") == "outside\n"
    assert not (nb.root / "resources" / "linked.md").exists()


def test_keep_refuses_a_dangling_symbolic_link_as_a_link_not_as_gone(nb):
    link = nb.root / "inbox" / "dangling.md"
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(nb.root.parent / "no-such-target.md")

    result = _keep(nb, "dangling.md")

    assert result["copies"][0]["outcome"] == "refused"
    assert result["copies"][0]["reason"] == "inbox/dangling.md is a symbolic link; it cannot be kept"
    assert link.is_symlink()


def test_r8_a_keep_whose_item_gc_removed_first_fails_cleanly(nb, monkeypatch):
    # gc takes the same lock. When it runs first, the item is gone by the time add holds the lock.
    _inbox_item(nb, "race.md", "race\n", origin=page_origin(URL, FETCHED))
    real_acquire = notebook.acquire_commit_lock

    def gc_first(project_root):
        fd = real_acquire(project_root)
        os.unlink(nb.root / "inbox" / "race.md")
        os.unlink(inbox.inbox_sidecar_path(nb.root, "race.md"))
        return fd

    monkeypatch.setattr(notebook, "acquire_commit_lock", gc_first)

    result = _keep(nb, "race.md")

    assert result["copies"][0]["outcome"] == "refused"
    assert "no longer in inbox/" in result["copies"][0]["reason"]
    assert not (nb.root / "resources" / "race.md").exists()
    assert read_index(nb.root)["next"]["Resource"] == 1


# ---------------------------------------------------------------------------
# restore: add .ragnart/dropped/<item>
# ---------------------------------------------------------------------------

def test_restore_from_dropped_takes_a_fresh_label_and_the_origins_of_the_sidecar(nb):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    write_provenance(
        nb.root, "Resource-1", "resources/a.md", external_origin("mail://mailbox/m-3", None, None, FETCHED), FETCHED,
        further=True,
    )
    drop(nb.root, "resources/a.md", nb.registry, nb.config)

    result = _keep(nb, "a.md", from_dropped=True, no_commit=False)

    assert result["copies"][0]["label"] == "Resource-2"
    assert result["copies"][0]["outcome"] == "pending"
    origins = _record(nb, "Resource-2")["origins"]
    assert origins == [page_origin(URL, FETCHED), external_origin("mail://mailbox/m-3", None, None, FETCHED)]
    assert not (nb.root / ".ragnart" / "dropped" / "a.md").exists()
    assert not inbox.dropped_sidecar_path(nb.root, "a.md").exists()


# ---------------------------------------------------------------------------
# drop
# ---------------------------------------------------------------------------

def test_drop_inbox_item_moves_it_with_a_dropped_sidecar_and_runs_no_commit(nb):
    _inbox_item(nb, "old.md", "old\n", origin=page_origin(URL, FETCHED), captured_at="2026-12-01T09:00:00+00:00")

    result = drop(nb.root, "inbox/old.md", nb.registry, nb.config)

    assert result == {"kind": "inbox", "path": "inbox/old.md", "dropped": "old.md", "label": None, "commit": None}
    assert not (nb.root / "inbox" / "old.md").exists()
    assert not inbox.inbox_sidecar_path(nb.root, "old.md").exists()
    assert (nb.root / ".ragnart" / "dropped" / "old.md").read_text(encoding="utf-8") == "old\n"
    sidecar = json.loads(inbox.dropped_sidecar_path(nb.root, "old.md").read_text(encoding="utf-8"))
    assert sidecar["origins"] == [page_origin(URL, FETCHED)]
    assert sidecar["label"] is None
    assert sidecar["path"] == "inbox/old.md"
    assert sidecar["captured_at"] == "2026-12-01T09:00:00+00:00"
    assert sidecar["dropped_at"]
    assert nb.registry.upserts == []


def test_drop_resource_removes_its_index_item_and_provenance_and_commits_the_removal(nb):
    nb.add_resource("a.md", "alpha\n")
    commit(nb.root, nb.registry, nb.config)
    assert _held(nb, "resources/a.md")

    result = drop(nb.root, "resources/a.md", nb.registry, nb.config)

    assert result["kind"] == "resource"
    assert result["label"] == "Resource-1"
    assert result["commit"] is not None
    assert not (nb.root / "resources" / "a.md").exists()
    assert not provenance_path(nb.root, "Resource-1").exists()
    index = read_index(nb.root)
    assert index["items"] == []
    assert index["next"]["Resource"] == 2
    assert index["resources_removed"][-1]["label"] == "Resource-1"
    assert index["resources_changed_at"]
    assert not _held(nb, "resources/a.md")
    sidecar = json.loads(inbox.dropped_sidecar_path(nb.root, "a.md").read_text(encoding="utf-8"))
    assert sidecar["label"] == "Resource-1"
    assert sidecar["origins"][0]["kind"] == "path"
    assert sidecar["path"] == "resources/a.md"


def test_drop_refuses_a_name_ending_in_json(nb):
    _inbox_item(nb, "data.json", "{}\n")

    with pytest.raises(NotebookError, match=r"\.json"):
        drop(nb.root, "inbox/data.json", nb.registry, nb.config)
    assert (nb.root / "inbox" / "data.json").exists()


def test_drop_refuses_a_dropped_item_of_the_same_name_and_moves_nothing(nb):
    _inbox_item(nb, "dup.md", "first\n")
    drop(nb.root, "inbox/dup.md", nb.registry, nb.config)
    _inbox_item(nb, "dup.md", "second\n")

    with pytest.raises(NotebookError, match="already"):
        drop(nb.root, "inbox/dup.md", nb.registry, nb.config)
    assert (nb.root / "inbox" / "dup.md").read_text(encoding="utf-8") == "second\n"
    assert (nb.root / ".ragnart" / "dropped" / "dup.md").read_text(encoding="utf-8") == "first\n"


def test_drop_refuses_a_resource_that_is_not_indexed_yet(nb):
    write_text(nb.root / "resources" / "pending.md", "p\n")

    with pytest.raises(NotebookError, match="not indexed"):
        drop(nb.root, "resources/pending.md", nb.registry, nb.config)
    assert (nb.root / "resources" / "pending.md").exists()


def test_drop_refuses_an_item_that_is_gone_and_a_path_outside_the_inbox_and_resources(nb):
    with pytest.raises(NotebookError, match="not a file"):
        drop(nb.root, "inbox/gone.md", nb.registry, nb.config)
    with pytest.raises(NotebookError, match="not an inbox item or a resource"):
        drop(nb.root, "collateral/summary.md", nb.registry, nb.config)


# ---------------------------------------------------------------------------
# gc: expiry, the grace period, the boundaries, orphan sidecars, and gc at commit
# ---------------------------------------------------------------------------

def test_gc_removes_an_inbox_item_past_its_expiry_by_the_captured_time(nb):
    _inbox_item(nb, "stale.md", origin=page_origin(URL, FETCHED), captured_at=_age(31))

    counts = gc(nb.root, now=NOW)

    assert counts == {"inbox": 1, "dropped": 0}
    assert not (nb.root / "inbox" / "stale.md").exists()
    assert not inbox.inbox_sidecar_path(nb.root, "stale.md").exists()


def test_gc_keeps_an_inbox_item_exactly_at_its_expiry_and_removes_it_a_second_later(nb):
    _inbox_item(nb, "edge.md", captured_at=_age(30))
    _inbox_item(nb, "over.md", captured_at=_age(30, seconds=1))

    counts = gc(nb.root, now=NOW)

    assert counts == {"inbox": 1, "dropped": 0}
    assert (nb.root / "inbox" / "edge.md").exists()
    assert not (nb.root / "inbox" / "over.md").exists()


def test_gc_uses_the_file_mtime_for_an_inbox_item_without_a_sidecar(nb):
    _inbox_item(nb, "bare.md")
    old = (NOW - timedelta(days=31)).timestamp()
    os.utime(nb.root / "inbox" / "bare.md", (old, old))

    assert gc(nb.root, now=NOW) == {"inbox": 1, "dropped": 0}


def test_gc_inbox_expiry_comes_from_project_toml_when_set(nb):
    marker = nb.root / ".ragnart" / "project.toml"
    marker.write_text(marker.read_text(encoding="utf-8") + "inbox_expiry_days = 5\n", encoding="utf-8")
    _inbox_item(nb, "week.md", captured_at=_age(6))

    assert gc(nb.root, now=NOW) == {"inbox": 1, "dropped": 0}


def test_gc_refuses_a_bad_inbox_expiry(nb):
    marker = nb.root / ".ragnart" / "project.toml"
    marker.write_text(marker.read_text(encoding="utf-8") + "inbox_expiry_days = 0\n", encoding="utf-8")

    with pytest.raises(NotebookError, match="inbox_expiry_days"):
        gc(nb.root, now=NOW)


def test_gc_dropped_grace_keeps_an_item_at_seven_days_and_removes_it_after(nb):
    _inbox_item(nb, "at-grace.md")
    _inbox_item(nb, "past-grace.md")
    drop(nb.root, "inbox/at-grace.md", nb.registry, nb.config)
    drop(nb.root, "inbox/past-grace.md", nb.registry, nb.config)
    _set_dropped_at(nb, "at-grace.md", _age(7))
    _set_dropped_at(nb, "past-grace.md", _age(7, seconds=1))

    counts = gc(nb.root, now=NOW)

    assert counts == {"inbox": 0, "dropped": 1}
    assert (nb.root / ".ragnart" / "dropped" / "at-grace.md").exists()
    assert not (nb.root / ".ragnart" / "dropped" / "past-grace.md").exists()
    assert not inbox.dropped_sidecar_path(nb.root, "past-grace.md").exists()


def test_gc_dropped_grace_falls_back_to_the_mtime_without_a_dropped_time(nb):
    dropped = nb.root / ".ragnart" / "dropped"
    dropped.mkdir(parents=True)
    (dropped / "old.md").write_text("old\n", encoding="utf-8")
    old = (NOW - timedelta(days=8)).timestamp()
    os.utime(dropped / "old.md", (old, old))

    assert gc(nb.root, now=NOW) == {"inbox": 0, "dropped": 1}


def test_gc_removes_sidecars_whose_item_is_gone(nb):
    inbox.write_sidecar(inbox.inbox_sidecar_path(nb.root, "ghost.md"), {"format": 1, "captured_at": _age(1)})
    inbox.write_sidecar(inbox.dropped_sidecar_path(nb.root, "ghost2.md"), {"format": 1, "dropped_at": _age(1)})

    gc(nb.root, now=NOW)

    assert not inbox.inbox_sidecar_path(nb.root, "ghost.md").exists()
    assert not inbox.dropped_sidecar_path(nb.root, "ghost2.md").exists()


def test_a_commit_runs_gc_first_and_removes_expired_items(nb):
    _inbox_item(nb, "old.md", origin=page_origin(URL, FETCHED), captured_at=_real_age(45))
    nb.add_resource("a.md", "alpha\n")

    result = commit(nb.root, nb.registry, nb.config)

    assert not (nb.root / "inbox" / "old.md").exists()
    assert "warnings" not in result


def test_a_gc_error_during_a_commit_is_a_warning_and_the_commit_still_runs(nb, monkeypatch):
    nb.add_resource("a.md", "alpha\n")

    def broken(root, marker, now=None):
        raise OSError("disk trouble")

    monkeypatch.setattr(notebook, "_gc_locked", broken)
    write_text(nb.root / "resources" / "b.md", "beta\n")

    result = commit(nb.root, nb.registry, nb.config)

    assert result["warnings"] == ["gc did not run: disk trouble"]
    assert [row["path"] for row in result["files"]] == ["resources/b.md"]
    assert all(row["outcome"] == "indexed" for row in result["files"])


# ---------------------------------------------------------------------------
# the listing and the status count
# ---------------------------------------------------------------------------

def test_inbox_rows_give_the_name_the_origin_uri_and_the_expiry_date(nb):
    _inbox_item(nb, "with-origin.md", origin=page_origin(URL, FETCHED), captured_at="2026-12-01T10:00:00+00:00")
    _inbox_item(nb, "dated.md", captured_at="2026-12-02T10:00:00+00:00")

    rows = inbox_rows(nb.root)

    assert rows == [
        {"name": "dated.md", "origin": "", "expires": "2027-01-01"},
        {"name": "with-origin.md", "origin": URL, "expires": "2026-12-31"},
    ]


def test_the_status_counts_the_inbox_items(nb):
    _inbox_item(nb, "one.md")
    _inbox_item(nb, "two.md")

    assert project_status(nb.root)["inbox"] == 2


# ---------------------------------------------------------------------------
# gc trims the capture hook's log
# ---------------------------------------------------------------------------

def test_gc_leaves_a_capture_log_at_or_below_one_mib_alone(nb):
    log = nb.root / ".ragnart" / "capture.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    body = b"line\n" * (notebook.CAPTURE_LOG_MAX_BYTES // 5)
    log.write_bytes(body)

    gc(nb.root, now=NOW)

    assert log.read_bytes() == body


def test_gc_trims_a_capture_log_over_one_mib_to_its_last_256_kib_on_a_line_boundary(nb):
    log = nb.root / ".ragnart" / "capture.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"entry {i:08d} {'x' * 90}\n".encode() for i in range(12000)]
    log.write_bytes(b"".join(lines))
    assert log.stat().st_size > notebook.CAPTURE_LOG_MAX_BYTES

    gc(nb.root, now=NOW)

    kept = log.read_bytes()
    assert len(kept) <= notebook.CAPTURE_LOG_KEEP_BYTES
    assert len(kept) > notebook.CAPTURE_LOG_KEEP_BYTES - 200
    assert kept.startswith(b"entry ")
    assert kept.endswith(lines[-1])
    assert all(line in lines for line in kept.splitlines(keepends=True))
    assert not list(log.parent.glob("capture.log.*"))


def test_gc_trim_of_a_missing_capture_log_is_a_no_op(nb):
    assert not (nb.root / ".ragnart" / "capture.log").exists()

    assert gc(nb.root, now=NOW) == {"inbox": 0, "dropped": 0}
    assert not (nb.root / ".ragnart" / "capture.log").exists()


# ---------------------------------------------------------------------------
# a notebook outside every crawl root: keep and restore are not admission (the file is already in the notebook)
# ---------------------------------------------------------------------------

@pytest.fixture
def outside_nb(tmp_path, monkeypatch) -> Notebook:
    """
    A notebook in a folder that is no crawl root of its registry's filesystem source (F1, D28). The one user of the
    configuration owns it. The files of the tests come from a mail export folder beside it, which no crawl root holds.
    """
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    secret = tmp_path / "nas.secret"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    config = {
        "db_base_path": str(tmp_path / "db"),
        "sources": copy_test_catalogue(),
        "registry": {"name": "home"},
        "users": {"a@example.test": {"owner": "owner-a", "nfs_roots": [str(crawl)]}},
        "rag": {"nas_ingest": {"secrets": {"nas": str(secret)}}},
    }
    registry = FakeRegistry()
    init("ACME-Q2", elsewhere, registry, config)
    return Notebook(root=elsewhere / "ACME-Q2", config=config, registry=registry, downloads=tmp_path / "mail-export")


def test_keep_from_outside_every_crawl_root_moves_the_inbox_item_in(outside_nb):
    _inbox_item(outside_nb, "notes.md", "notes\n")

    result = _keep(outside_nb, "notes.md", no_commit=False)

    assert result["copies"][0]["outcome"] == "pending"
    assert result["commit"] is not None
    assert (outside_nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == "notes\n"
    assert not (outside_nb.root / "inbox" / "notes.md").exists()
    assert _held(outside_nb, "resources/notes.md")


def test_restore_from_outside_every_crawl_root_puts_the_dropped_item_back(outside_nb):
    _inbox_item(outside_nb, "notes.md", "notes\n")
    _keep(outside_nb, "notes.md", no_commit=False)
    drop(outside_nb.root, "resources/notes.md", outside_nb.registry, outside_nb.config)

    result = _keep(outside_nb, "notes.md", from_dropped=True, no_commit=False)

    assert result["copies"][0]["label"] == "Resource-2"
    assert result["copies"][0]["outcome"] == "pending"
    assert (outside_nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == "notes\n"
    assert not (outside_nb.root / ".ragnart" / "dropped" / "notes.md").exists()


def test_note_from_outside_every_crawl_root_is_written_to_resources(outside_nb):
    result = note(outside_nb.root, "a note written by the operator\n", outside_nb.registry, outside_nb.config)

    assert result["copies"][0]["outcome"] == "pending"
    assert result["commit"] is not None
    assert list((outside_nb.root / "resources").glob("*.md"))


def test_an_outside_file_added_from_outside_every_crawl_root_is_still_refused(outside_nb):
    outside = write_text(outside_nb.downloads / "elsewhere.md", "material\n")

    result = add([str(outside)], outside_nb.root, outside_nb.registry, outside_nb.config, no_commit=True)

    [row] = result["copies"]
    assert row["outcome"] == "refused"
    assert "does not admit" in row["reason"]
    assert not (outside_nb.root / "resources" / "elsewhere.md").exists()
    assert outside_nb.registry.upserts == []


# ---------------------------------------------------------------------------
# smoke-fix-2: a keep or restore that CF-8 matches; the commit after it must not re-upload the resource
# ---------------------------------------------------------------------------

NEW_URL = "https://example.test/other"


def _dropped_item(nb, name: str, text: str, origin: dict) -> None:
    write_text(nb.root / ".ragnart" / "dropped" / name, text)
    inbox.write_sidecar(
        inbox.dropped_sidecar_path(nb.root, name),
        inbox.new_dropped_sidecar(f"resources/{name}", [origin], "Resource-1", FETCHED),
    )


def test_restore_of_a_uri_and_bytes_already_held_is_already_present_and_the_commit_uploads_nothing(nb):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    _dropped_item(nb, "again.md", "alpha\n", page_origin(URL, FETCHED))
    uploads = len(nb.registry.items())

    result = _keep(nb, "again.md", from_dropped=True, no_commit=False)

    [row] = result["copies"]
    assert row["outcome"] == "already present"
    assert row["label"] == "Resource-1"
    assert "same URI and bytes as Resource-1 (resources/a.md)" == row["reason"]
    assert not (nb.root / ".ragnart" / "dropped" / "again.md").exists()
    assert result["commit"]["counts"]["indexed"] == 0
    assert result["commit"]["counts"]["pending"] == 0
    assert len(nb.registry.items()) == uploads
    item = next(item for item in read_index(nb.root)["items"] if item["label"] == "Resource-1")
    assert item["outcome"] == "indexed"


def test_keep_of_a_uri_and_bytes_already_held_with_a_commit_is_already_present_and_uploads_nothing(nb):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    _inbox_item(nb, "again.md", "alpha\n", origin=page_origin(URL, FETCHED))
    uploads = len(nb.registry.items())

    result = _keep(nb, "again.md", no_commit=False)

    assert result["copies"][0]["outcome"] == "already present"
    assert result["copies"][0]["label"] == "Resource-1"
    assert result["commit"]["counts"]["indexed"] == 0
    assert len(nb.registry.items()) == uploads


def test_restore_of_the_same_bytes_under_a_new_uri_adds_the_origin_and_uploads_nothing(nb):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    _dropped_item(nb, "again.md", "alpha\n", page_origin(NEW_URL, FETCHED))
    uploads = len(nb.registry.items())

    result = _keep(nb, "again.md", from_dropped=True, no_commit=False)

    assert result["copies"][0]["outcome"] == "origin added"
    assert result["copies"][0]["label"] == "Resource-1"
    assert result["commit"]["counts"]["indexed"] == 0
    assert len(nb.registry.items()) == uploads
    assert not (nb.root / ".ragnart" / "dropped" / "again.md").exists()


def test_keep_of_a_uri_held_with_new_bytes_and_a_commit_reuploads_the_resource(nb):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.upserts)
    _inbox_item(nb, "newer.md", "alpha, revised\n", origin=page_origin(URL, FETCHED))

    result = _keep(nb, "newer.md", no_commit=False)

    assert result["copies"][0]["outcome"] == "updated"
    assert result["copies"][0]["label"] == "Resource-1"
    assert result["commit"]["counts"]["indexed"] == 1
    assert len(nb.registry.upserts) == uploads + 1


LATER = "2026-12-05T09:00:00+00:00"


def _captured_text(body: str, fetched: str) -> str:
    """A captured Markdown file: the front matter capture writes (title, url, fetched_at), a blank line, the body."""
    return f'---\ntitle: "Report"\nurl: "{URL}"\nfetched_at: "{fetched}"\n---\n\n{body}'


def test_keep_of_a_recaptured_unchanged_page_is_already_present_and_uploads_nothing(nb):
    nb.add_resource("a.md", _captured_text("alpha\n", FETCHED), page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    _inbox_item(nb, "again.md", _captured_text("alpha\n", LATER), origin=page_origin(URL, LATER))
    uploads = len(nb.registry.items())

    result = _keep(nb, "again.md", no_commit=False)

    assert result["copies"][0]["outcome"] == "already present"
    assert result["copies"][0]["label"] == "Resource-1"
    assert result["commit"]["counts"]["indexed"] == 0
    assert len(nb.registry.items()) == uploads
    assert not (nb.root / "inbox" / "again.md").exists()


def test_restore_of_a_recaptured_unchanged_page_is_already_present_and_uploads_nothing(nb):
    nb.add_resource("a.md", _captured_text("alpha\n", FETCHED), page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    _dropped_item(nb, "again.md", _captured_text("alpha\n", LATER), page_origin(URL, LATER))
    uploads = len(nb.registry.items())

    result = _keep(nb, "again.md", from_dropped=True, no_commit=False)

    assert result["copies"][0]["outcome"] == "already present"
    assert result["copies"][0]["label"] == "Resource-1"
    assert result["commit"]["counts"]["indexed"] == 0
    assert len(nb.registry.items()) == uploads
    assert not (nb.root / ".ragnart" / "dropped" / "again.md").exists()


def test_keep_of_a_recaptured_page_with_a_changed_body_is_updated_and_the_commit_reuploads_it(nb):
    nb.add_resource("a.md", _captured_text("alpha\n", FETCHED), page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.upserts)
    _inbox_item(nb, "newer.md", _captured_text("alpha, revised\n", LATER), origin=page_origin(URL, LATER))

    result = _keep(nb, "newer.md", no_commit=False)

    assert result["copies"][0]["outcome"] == "updated"
    assert result["commit"]["counts"]["indexed"] == 1
    assert len(nb.registry.upserts) == uploads + 1


def test_a_builtin_matched_inbox_file_is_never_an_inbox_row_or_a_gc_candidate(nb):
    _inbox_item(nb, "stale.md", origin=page_origin(URL, FETCHED), captured_at=_age(31))
    write_text(nb.root / "inbox" / ".DS_Store", "finder\n")
    write_text(nb.root / "inbox" / "._stale.md", "appledouble\n")

    assert inbox.inbox_item_names(nb.root) == ["stale.md"]
    assert notebook.project_status(nb.root)["inbox"] == 1

    counts = gc(nb.root, now=NOW)

    assert counts == {"inbox": 1, "dropped": 0}
    assert (nb.root / "inbox" / ".DS_Store").exists()
    assert (nb.root / "inbox" / "._stale.md").exists()
