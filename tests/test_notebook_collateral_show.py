"""
Tests for ragnart/notebook.py collateral_show and the `ragnart collateral show` command: every collateral item shown
in label order or the one chosen, each item's committed state from the index's content hash and outcome, the freshness
from the resources the item itself cites (D79: link-form citations and the Coverage line), the refusals, and the exit
codes.

Every notebook is made under pytest's tmp_path with init, add and commit against a FakeRegistry; no live registry is
contacted. The CLI tests run with RAGNART_CONFIG unset, as the command needs no configuration.
"""

from __future__ import annotations

import multiprocessing
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from conftest import copy_test_catalogue
from client_fixtures import FakeRegistries, install, make_card, standard_table
from notebook_fakes import link_citations
from ragnart import cli, notebook
from ragnart.hashing import hash_file
from ragnart.lock import ENV_HOLDERS, EXIT_LOCK_HELD
from ragnart.schema import SOURCE_ID_NAS
from ragnart.notebook import (
    NotebookError,
    add,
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

    def add_resource(self, name: str, text: str, page_url: str | None = None) -> None:
        source = _write(self.downloads / name, text)
        fetched_at = "2026-12-01T10:00:00+00:00" if page_url else None
        add([str(source)], self.root, self.registry, self.config, page_url=page_url, fetched_at=fetched_at)

    def write_collateral(self, name: str, text: str, do_commit: bool = True) -> Path:
        path = _write(self.root / "collateral" / name, link_citations(self.root, text))
        if do_commit:
            commit(self.root, self.registry, self.config)
        return path


def _write(path: Path, text: str) -> Path:
    """Write a text file, making its folder first, and return the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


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


def _two_resources_and_a_summary(nb: Notebook, summary: str) -> None:
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", summary)


# ---------------------------------------------------------------------------
# collateral_show
# ---------------------------------------------------------------------------

def test_a_committed_collateral_that_cites_every_resource_is_fresh(nb):
    _two_resources_and_a_summary(nb, "# Summary\nAlpha [Resource-1]. Beta [Resource-2].\n")

    view = collateral_show(nb.root)

    assert view["registry"] == REGISTRY
    assert view["name"] == PROJECT_NAME
    assert view["items"] == [
        {
            "label": "Collateral-1",
            "path": "collateral/summary.md",
            "committed": True,
            "text": "# Summary\nAlpha [Resource-1](../resources/a.md). Beta [Resource-2](../resources/b.md).\n",
            "stale": False,
            "stale_since": _stored_validated_at(nb.root, "Collateral-1"),
            "changed": [],
        }
    ]


def test_an_edit_after_the_commit_is_uncommitted(nb):
    _two_resources_and_a_summary(nb, "Alpha [Resource-1]. Beta [Resource-2].\n")
    _write(nb.root / "collateral" / "summary.md", "Edited. Resource-1 Resource-2\n")

    [item] = collateral_show(nb.root)["items"]

    assert item["committed"] is False
    assert item["text"] == "Edited. Resource-1 Resource-2\n"


def test_an_item_whose_outcome_is_not_indexed_is_uncommitted(nb):
    _two_resources_and_a_summary(nb, "Resource-1 Resource-2\n")
    index = read_index(nb.root)
    for item in index["items"]:
        if item["label"] == "Collateral-1":
            item["outcome"] = "pending"
    write_index(nb.root, index)

    assert collateral_show(nb.root)["items"][0]["committed"] is False


def test_resources_the_collateral_does_not_cite_never_make_it_stale(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.add_resource("b.md", "beta launch\n", page_url="https://example.org/beta")
    nb.add_resource("c.md", "gamma launch\n")

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is False
    assert item["changed"] == []


def _stored_validated_at(root: Path, label: str) -> str:
    """The validated_at the index holds for the item with this label."""
    return next(i for i in read_index(root)["items"] if i["label"] == label)["validated_at"]


def _collateral_item(view: dict, label: str) -> dict:
    """The one item of a collateral_show view with this label."""
    return next(item for item in view["items"] if item["label"] == label)


def test_a_collateral_committed_after_its_resources_is_fresh_and_names_nothing(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is False
    assert item["changed"] == []
    assert item["stale_since"] == _stored_validated_at(nb.root, "Collateral-1")


def test_a_changed_resource_and_its_citing_collateral_committed_in_one_commit_end_fresh(nb):
    # The resource is indexed first; then it changes and its citing collateral is written, and one commit submits both.
    # The resource's change time is set when it is submitted, and the collateral's validated_at when its upload
    # completes, later in the same commit, so the collateral is fresh and names nothing.
    nb.add_resource("a.md", "alpha launch\n")
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    _write(nb.root / "collateral" / "summary.md", "Alpha [Resource-1](../resources/a.md).\n")
    commit(nb.root, nb.registry, nb.config)

    view = collateral_show(nb.root)
    [item] = view["items"]
    assert item["committed"] is True
    assert item["stale"] is False
    assert item["changed"] == []


def test_a_new_resource_and_its_citing_collateral_committed_in_one_commit_end_fresh(nb):
    # Both files are new in one commit. The resources are submitted, and so labelled, before the collateral's format check
    # runs, so the collateral's link to the new resource is accepted. The resource's change time is set when it is
    # submitted, and the collateral's validated_at when its upload completes, later in the same commit, so the collateral
    # is fresh and names nothing.
    _write(nb.root / "resources" / "a.md", "alpha launch\n")
    _write(nb.root / "collateral" / "summary.md", "Alpha [Resource-1](../resources/a.md).\n")
    result = commit(nb.root, nb.registry, nb.config)

    assert result["format_refused"] == []
    view = collateral_show(nb.root)
    [item] = view["items"]
    assert item["committed"] is True
    assert item["stale"] is False
    assert item["changed"] == []


def test_a_resource_added_after_the_collateral_it_does_not_cite_leaves_it_fresh(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.add_resource("b.md", "beta launch\n")

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is False
    assert item["changed"] == []
    assert item["stale_since"] == _stored_validated_at(nb.root, "Collateral-1")


def test_an_item_citing_only_resource_1_stays_fresh_when_resource_2_changes_is_added_or_is_removed(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    _write(nb.root / "resources" / "b.md", "beta launch, revised\n")
    commit(nb.root, nb.registry, nb.config)
    assert collateral_show(nb.root)["items"][0]["stale"] is False

    nb.add_resource("c.md", "gamma launch\n")
    commit(nb.root, nb.registry, nb.config)
    assert collateral_show(nb.root)["items"][0]["stale"] is False

    (nb.root / "resources" / "b.md").unlink()
    commit(nb.root, nb.registry, nb.config)

    [item] = collateral_show(nb.root)["items"]
    assert item["stale"] is False
    assert item["changed"] == []


def test_an_item_citing_only_resource_1_goes_stale_when_resource_1_changes(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    commit(nb.root, nb.registry, nb.config)

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is True
    assert item["changed"] == [{"label": "Resource-1", "removed": False}]


def test_a_content_change_after_the_collateral_makes_it_stale_and_is_named(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1]. Beta [Resource-2].\n")
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    commit(nb.root, nb.registry, nb.config)

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is True
    assert item["changed"] == [{"label": "Resource-1", "removed": False}]


def test_a_removal_after_the_collateral_makes_it_stale_and_is_named_as_removed(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1]. Beta [Resource-2].\n")
    (nb.root / "resources" / "a.md").unlink()
    commit(nb.root, nb.registry, nb.config)

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is True
    assert item["changed"] == [{"label": "Resource-1", "removed": True}]


def test_changed_names_every_cited_change_and_is_sorted_by_label_number(nb):
    for number in range(1, 13):
        nb.add_resource(f"r{number:02d}.md", f"resource {number}\n")
    cited = " ".join(f"[Resource-{n}]" for n in range(1, 13))
    nb.write_collateral("summary.md", f"All: {cited}.\n")
    nb.add_resource("new.md", "a new one\n")
    _write(nb.root / "resources" / "r09.md", "resource 9, revised\n")
    (nb.root / "resources" / "r02.md").unlink()
    commit(nb.root, nb.registry, nb.config)

    [item] = collateral_show(nb.root)["items"]

    # Resource-13 is new and not cited, so it is not named: adding a resource the item does not cite changes nothing.
    assert item["stale"] is True
    assert item["changed"] == [
        {"label": "Resource-2", "removed": True},
        {"label": "Resource-9", "removed": False},
    ]


def test_several_items_each_report_their_own_staleness(nb):
    # The summary cites Resource-1 and is committed before it changes; the briefing cites Resource-2 and is committed in
    # the same commit as the change, after it, so only the summary is stale.
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")

    view = collateral_show(nb.root)

    summary = _collateral_item(view, "Collateral-1")
    briefing = _collateral_item(view, "Collateral-2")
    assert summary["stale"] is True
    assert summary["changed"] == [{"label": "Resource-1", "removed": False}]
    assert briefing["stale"] is False
    assert briefing["changed"] == []
    assert summary["stale_since"] != briefing["stale_since"]


def test_an_uncommitted_edit_is_judged_by_the_resources_its_text_cites(nb):
    # Staleness reads the item's text as shown: an edit that cites a resource added after the item was validated is stale
    # until it is committed, and the item is uncommitted in the meantime.
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.add_resource("b.md", "beta launch\n")
    _write(
        nb.root / "collateral" / "summary.md",
        "Alpha [Resource-1](../resources/a.md) and Beta [Resource-2](../resources/b.md).\n",
    )

    [item] = collateral_show(nb.root)["items"]

    assert item["committed"] is False
    assert item["stale"] is True
    assert item["changed"] == [{"label": "Resource-2", "removed": False}]


# ---------------------------------------------------------------------------
# Seeding: an index written before D67 has no resources_changed_at and no validated_at
# ---------------------------------------------------------------------------

def _strip_d67_fields(root: Path, collateral_label: str) -> None:
    """Turn the index into a pre-D67 one: no top-level resources_changed_at, no validated_at on one collateral item."""
    index = read_index(root)
    index.pop("resources_changed_at", None)
    index.pop("resources_removed", None)
    for item in index["items"]:
        if item["label"] == collateral_label:
            item.pop("validated_at", None)
    write_index(root, index)


def test_a_pre_d67_collateral_after_the_newest_resource_seeds_as_fresh(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1]. Beta [Resource-2].\n")
    _strip_d67_fields(nb.root, "Collateral-1")

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is False
    assert item["changed"] == []


def test_a_pre_d67_collateral_before_a_later_change_to_a_resource_it_cites_seeds_as_stale_and_names_it(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    commit(nb.root, nb.registry, nb.config)
    _strip_d67_fields(nb.root, "Collateral-1")

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is True
    assert item["changed"] == [{"label": "Resource-1", "removed": False}]


def test_seeding_writes_nothing_back_to_the_index(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    _strip_d67_fields(nb.root, "Collateral-1")
    before = read_index(nb.root)

    collateral_show(nb.root)

    assert read_index(nb.root) == before


def test_an_item_with_neither_validated_at_nor_updated_at_is_stale_with_no_changes(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    index = read_index(nb.root)
    for item in index["items"]:
        if item["label"] == "Collateral-1":
            item.pop("validated_at", None)
            item.pop("updated_at", None)
    write_index(nb.root, index)

    [item] = collateral_show(nb.root)["items"]

    assert item["stale"] is True
    assert item["changed"] == []
    assert item["stale_since"] is None


def test_a_stray_byte_in_the_collateral_is_replaced_in_its_text(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Nothing cited yet.\n")
    (nb.root / "collateral" / "summary.md").write_bytes(b"caf\xe9 summary\n")

    [item] = collateral_show(nb.root)["items"]

    assert item["text"] == "caf\ufffd summary\n"


def test_a_label_is_cited_only_as_a_whole_word(nb):
    # Resource-23 is cited; Resource-2 is not, so a change to Resource-2 does not make the item stale.
    for number in range(1, 24):
        nb.add_resource(f"r{number:02d}.md", f"resource {number}\n")
    cited = " ".join(f"[Resource-{n}]" for n in range(1, 24) if n != 2)
    nb.write_collateral("summary.md", f"All but one: {cited}.\n")
    _write(nb.root / "resources" / "r02.md", "resource 2, revised\n")
    commit(nb.root, nb.registry, nb.config)

    [item] = collateral_show(nb.root)["items"]

    assert "Resource-23" in item["text"]
    assert item["stale"] is False
    assert item["changed"] == []


def test_a_provenance_of_another_format_gives_no_origin(nb):
    nb.write_collateral("summary.md", "Nothing cited yet.\n")
    nb.add_resource("b.md", "beta\n", page_url="https://example.org/beta")
    provenance = nb.root / ".ragnart" / "provenance" / "Resource-1.json"
    provenance.write_text(provenance.read_text(encoding="utf-8").replace('"format": 1', '"format": 9'), encoding="utf-8")

    [row] = [r for r in notebook.ls_links(nb.root) if r["label"] == "Resource-1"]

    assert row["origin"] == ""


def test_several_collateral_items_are_all_shown_in_label_order(nb):
    for number in range(1, 12):
        nb.write_collateral(f"c{number:02d}.md", f"text {number}\n")

    items = collateral_show(nb.root)["items"]

    # Label order is numeric: Collateral-2 comes before Collateral-10.
    assert [i["label"] for i in items] == [f"Collateral-{n}" for n in range(1, 12)]
    assert [i["text"] for i in items] == [f"text {n}\n" for n in range(1, 12)]


def test_each_shown_item_is_judged_on_its_own_citations(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.add_resource("c.md", "gamma launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")

    view = collateral_show(nb.root)

    assert [i["label"] for i in view["items"]] == ["Collateral-1", "Collateral-2"]
    assert [i["stale"] for i in view["items"]] == [False, False]


def test_each_shown_item_has_its_own_committed_state(nb):
    nb.write_collateral("summary.md", "one\n")
    nb.write_collateral("briefing.md", "two\n")
    _write(nb.root / "collateral" / "briefing.md", "two, edited\n")

    items = collateral_show(nb.root)["items"]

    assert [(i["label"], i["path"], i["committed"]) for i in items] == [
        ("Collateral-1", "collateral/summary.md", True),
        ("Collateral-2", "collateral/briefing.md", False),
    ]


def test_a_chosen_item_is_shown_alone_and_its_staleness_is_its_own(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")

    view = collateral_show(nb.root, "Collateral-1")

    assert [i["label"] for i in view["items"]] == ["Collateral-1"]
    assert view["items"][0]["stale"] is False


def test_a_collateral_item_is_chosen_by_label_or_by_path(nb):
    nb.write_collateral("summary.md", "one\n")
    nb.write_collateral("briefing.md", "two\n")
    labels = {i["path"]: i["label"] for i in read_index(nb.root)["items"]}

    [by_label] = collateral_show(nb.root, labels["collateral/briefing.md"])["items"]
    [by_path] = collateral_show(nb.root, "collateral/summary.md")["items"]

    assert by_label["text"] == "two\n"
    assert by_path["text"] == "one\n"


def test_an_unknown_label_is_refused(nb):
    nb.write_collateral("summary.md", "one\n")

    with pytest.raises(NotebookError, match="Collateral-9"):
        collateral_show(nb.root, "Collateral-9")


def test_a_notebook_without_collateral_is_refused(nb):
    nb.add_resource("a.md", "alpha\n")

    with pytest.raises(NotebookError) as refused:
        collateral_show(nb.root)

    assert str(refused.value) == (
        "this notebook has no committed collateral: promote a draft (`ragnart promote drafts/<file>`), or add "
        "collateral yourself and run `ragnart commit`"
    )


# ---------------------------------------------------------------------------
# `ragnart collateral show`
# ---------------------------------------------------------------------------

def _since(root: Path, label: str = "Collateral-1") -> str:
    """The item's validated_at as the status line shows it (UTC to the minute)."""
    return cli._format_utc_minute(_stored_validated_at(root, label))


@pytest.fixture
def at(monkeypatch):
    """Run the CLI from a folder, with no configuration set: the command must not need one."""
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)

    def chdir(folder: Path) -> None:
        monkeypatch.chdir(folder)
        monkeypatch.setenv("PWD", str(folder))

    return chdir


def test_cli_prints_the_status_line_and_the_text_when_fresh(nb, at, capsys):
    _two_resources_and_a_summary(nb, "Alpha [Resource-1]. Beta [Resource-2].\n")
    at(nb.root / "resources")
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    lines = out.splitlines()
    assert lines[0] == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from summary.md (Collateral-1) · committed · fresh]"
    )
    assert "Alpha [Resource-1](../resources/a.md). Beta [Resource-2](../resources/b.md)." in out
    assert "uncovered" not in out and "Not yet" not in out


def test_cli_status_line_names_the_cited_resource_that_changed(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1]. Beta [Resource-2].\n")
    _write(nb.root / "resources" / "b.md", "beta launch, revised\n")
    commit(nb.root, nb.registry, nb.config)
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show", "Collateral-1"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    assert out.splitlines()[0] == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from summary.md (Collateral-1) · committed · "
        f"stale (1 resources changed since {_since(nb.root)}: Resource-2)]"
    )
    assert "Not yet" not in out


def test_cli_one_item_output_is_exact(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "# Summary\nAlpha [Resource-1]. Beta [Resource-2].")
    _write(nb.root / "resources" / "b.md", "beta launch, revised\n")
    commit(nb.root, nb.registry, nb.config)
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from summary.md (Collateral-1) · committed · "
        f"stale (1 resources changed since {_since(nb.root)}: Resource-2)]\n"
        "\n"
        "# Summary\n"
        "Alpha [Resource-1](../resources/a.md). Beta [Resource-2](../resources/b.md).\n"
    )


def test_cli_several_items_each_show_their_own_staleness(nb, at, capsys):
    # Summary cites Resource-1, which changes after it is committed, so it is stale; briefing cites Resource-2 and is
    # committed in the same commit as the change, so it is fresh.
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from summary.md (Collateral-1) · committed · "
        f"stale (1 resources changed since {_since(nb.root, 'Collateral-1')}: Resource-1)]\n"
        "\n"
        "Alpha [Resource-1](../resources/a.md).\n"
        "\n"
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from briefing.md (Collateral-2) · committed · fresh]\n"
        "\n"
        "Beta [Resource-2](../resources/b.md).\n"
    )


def test_a_collateral_file_never_committed_is_not_shown(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    _write(nb.root / "collateral" / "draft.md", "Not committed yet.\n")

    view = collateral_show(nb.root)

    assert [item["label"] for item in view["items"]] == ["Collateral-1"]


def test_a_rule_inside_a_collateral_text_is_printed_as_text(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Part one [Resource-1].\n\n---\n\nPart two.\n")
    nb.write_collateral("briefing.md", "Briefing [Resource-1].\n")
    at(nb.root)
    capsys.readouterr()

    assert cli.main(["collateral", "show"]) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert out.count("[ragnart · ") == 2
    assert out.splitlines().count("---") == 1


def test_cli_several_items_committed_after_every_resource_are_fresh_whatever_they_cite(nb, at, capsys):
    # Both items are committed after both resources, so both are fresh, whatever they cite.
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Nothing cited here.\n")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    status_lines = [line for line in out.splitlines() if line.startswith("[ragnart ·")]
    assert status_lines == [
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from summary.md (Collateral-1) · committed · fresh]",
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from briefing.md (Collateral-2) · committed · fresh]",
    ]


def test_cli_a_label_shows_that_item_alone(nb, at, capsys):
    # Both items are committed; then Resource-2, which only the briefing cites, changes. Only the briefing is stale, and
    # the one item shown is the only one printed.
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")
    _write(nb.root / "resources" / "b.md", "beta launch, revised\n")
    commit(nb.root, nb.registry, nb.config)
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show", "Collateral-2"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    assert out.splitlines()[0] == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from briefing.md (Collateral-2) · committed · "
        f"stale (1 resources changed since {_since(nb.root, 'Collateral-2')}: Resource-2)]"
    )
    assert "Collateral-1" not in out
    assert "Alpha" not in out


@pytest.mark.parametrize("argv", [["collateral", "show"], ["collateral", "show", "Collateral-9"]])
def test_cli_exits_1_with_no_collateral_or_an_unknown_label(nb, at, capsys, argv):
    at(nb.root)

    code = cli.main(argv)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "ragnart: refused:" in capsys.readouterr().err


def test_cli_exits_1_outside_a_notebook(tmp_path, at, capsys):
    at(tmp_path)

    code = cli.main(["collateral", "show"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "not inside a ragnart project" in captured.err
    assert "RAGNART_CONFIG" not in captured.err


def test_collateral_show_takes_no_config_flag():
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["collateral", "show", "--config", "x.yaml"])

    assert exc.value.code == 2


def _notebook_row(root: Path, source_id: str = SOURCE_ID_NAS) -> dict:
    """The /v1/projects row of the notebook at `root`, as the registry names it."""
    return {"id": "p2", "path": str(root), "name": PROJECT_NAME, "owner": "owner", "source_id": source_id,
            "tags": {}, "item_count": 1}


@pytest.fixture
def named(nb, at, monkeypatch, tmp_path):
    """
    Run `collateral show --notebook` against a fake registry: the host's configuration is the notebook's own (its
    registry is REGISTRY, its catalogue the test catalogue), the card names the fake registries, and the working
    directory is a plain folder outside the notebook. Returns a setter for the projects the registry lists.
    """
    monkeypatch.setenv("RAGNART_CLIENT_CARD", make_card(tmp_path / "card"))
    monkeypatch.setattr(cli, "_load_host_config", lambda: (nb.config, None))
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    at(outside)

    def list_projects(rows: list[dict]) -> None:
        projects = {"projects": [{"id": "global", "path": None, "name": "global", "owner": "shared",
                                  "source_id": None, "tags": {}, "item_count": 0}, *rows]}
        install(monkeypatch, FakeRegistries(standard_table(home={"projects": projects})))

    return list_projects


def test_cli_collateral_show_notebook_prints_a_local_notebook_from_anywhere(nb, named, capsys):
    _two_resources_and_a_summary(nb, "Alpha [Resource-1]. Beta [Resource-2].\n")
    named([_notebook_row(nb.root)])
    capsys.readouterr()

    code = cli.main(["collateral", "show", "--notebook", PROJECT_NAME])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    assert captured.out.startswith(f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from ")
    assert "Alpha " in captured.out and "Beta " in captured.out


def test_cli_collateral_show_notebook_refuses_a_notebook_not_on_this_host(nb, named, capsys):
    _two_resources_and_a_summary(nb, "Alpha [Resource-1]. Beta [Resource-2].\n")
    named([_notebook_row(nb.root, source_id="other-host-source")])
    capsys.readouterr()

    code = cli.main(["collateral", "show", "--notebook", PROJECT_NAME])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert f"ragnart: refused: notebook {PROJECT_NAME} is not on this host" in captured.err


def test_cli_collateral_show_notebook_refuses_an_unknown_name(nb, named, capsys):
    named([])

    code = cli.main(["collateral", "show", "--notebook", "Nobody"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert "no notebook named 'Nobody'" in captured.err


def _holder_child_cli(project_root: str, ready) -> None:
    """Child process body: take the notebook's commit lock, announce it, and keep holding it until terminated."""
    notebook.acquire_commit_lock(project_root)
    ready.set()
    time.sleep(60)


def test_cli_confirm_names_every_changed_resource_in_full_with_nothing_elided(nb, at, capsys):
    for number in range(1, 10):
        nb.add_resource(f"r{number}.md", f"resource {number}\n")
    cited = " ".join(f"[Resource-{n}]" for n in range(1, 10))
    nb.write_collateral("summary.md", f"All: {cited}.\n")
    for number in range(6, 10):
        _write(nb.root / "resources" / f"r{number}.md", f"resource {number}, revised\n")
    commit(nb.root, nb.registry, nb.config)
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "confirm", "Collateral-1"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    assert captured.out == (
        "confirmed summary.md (Collateral-1) fresh against 4 changed resources: "
        "Resource-6, Resource-7, Resource-8, Resource-9\n"
    )
    assert captured.err == ""
    assert cli.main(["collateral", "show"]) == cli.EXIT_OK
    assert capsys.readouterr().out.splitlines()[0].endswith("· fresh]")


def test_cli_confirm_with_nothing_changed_says_when_the_item_was_last_validated(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    since = cli._format_utc_minute(_stored_validated_at(nb.root, "Collateral-1"))
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "confirm", "Collateral-1"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == f"confirmed summary.md (Collateral-1) fresh: no resources changed since {since}\n"


def test_cli_confirm_names_a_removed_resource_as_removed(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1]. Beta [Resource-2].\n")
    (nb.root / "resources" / "a.md").unlink()
    commit(nb.root, nb.registry, nb.config)
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "confirm", "collateral/summary.md"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        "confirmed summary.md (Collateral-1) fresh against 1 changed resources: Resource-1 (removed)\n"
    )


def test_cli_confirm_of_an_edited_file_is_refused_and_says_to_commit_it(nb, at, capsys):
    nb.write_collateral("summary.md", "one\n")
    _write(nb.root / "collateral" / "summary.md", "one, edited\n")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "confirm", "Collateral-1"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "commit it instead" in captured.err
    assert captured.err.startswith("ragnart: refused:")


@pytest.mark.parametrize("argv", [["collateral", "confirm", "Collateral-9"], ["collateral", "confirm", "collateral/none.md"]])
def test_cli_confirm_of_an_unknown_label_or_path_is_refused(nb, at, capsys, argv):
    nb.write_collateral("summary.md", "one\n")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(argv)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "is not a collateral item of this notebook" in capsys.readouterr().err


def test_cli_confirm_outside_a_notebook_is_refused(tmp_path, at, capsys):
    at(tmp_path)

    code = cli.main(["collateral", "confirm", "Collateral-1"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "not inside a ragnart project" in captured.err


def test_cli_confirm_while_the_commit_lock_is_held_exits_75(nb, at, capsys):
    nb.write_collateral("summary.md", "one\n")
    at(nb.root)
    capsys.readouterr()
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    holder = ctx.Process(target=_holder_child_cli, args=(str(nb.root), ready))
    holder.start()
    try:
        assert ready.wait(timeout=10), "holder child did not take the commit lock in time"

        with pytest.raises(SystemExit) as refused:
            cli.main(["collateral", "confirm", "Collateral-1"])

        assert refused.value.code == EXIT_LOCK_HELD
    finally:
        holder.terminate()
        holder.join(timeout=10)


def test_collateral_confirm_takes_no_config_flag():
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["collateral", "confirm", "Collateral-1", "--config", "x.yaml"])

    assert exc.value.code == 2


def test_cli_refuses_a_notebook_without_collateral_with_the_promote_hint(nb, at, capsys):
    nb.add_resource("a.md", "alpha\n")
    at(nb.root / "resources")
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err == (
        "ragnart: refused: this notebook has no committed collateral: promote a draft "
        "(`ragnart promote drafts/<file>`), or add collateral yourself and run `ragnart commit`\n"
    )


# ---------------------------------------------------------------------------
# D79: the labels a collateral cites
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text, cited",
    [
        ("Alpha [Resource-1](../resources/a.md).", {"Resource-1"}),
        ("Alpha [Resource-23](../resources/x.md) and [Resource-2](../resources/y.md).", {"Resource-23", "Resource-2"}),
        ("Alpha Resource-1 and [Resource-2], bare or unlinked.", set()),
        ("[home/Resource-3](../resources/c.md)", {"Resource-3"}),
        ("[Collateral-1](summary.md)", {"Collateral-1"}),
        ("Coverage: Resource-1–Resource-3\n", {"Resource-1", "Resource-2", "Resource-3"}),
        ("Coverage: Resource-2, Resource-5\n", {"Resource-2", "Resource-5"}),
        ("Coverage: Resource-3–Resource-1\n", set()),
        ("Coverage: Resource-1 … Resource-4\n", set()),
        ("**Coverage:** Resource-1\n", set()),
        ("Coverage: Resource-1\nCoverage: Resource-2\n", {"Resource-1"}),
        ("---\ntitle: Resource-1\n---\nText with nothing cited.\n", set()),
    ],
)
def test_cited_labels_are_the_link_citations_and_the_one_coverage_line(text, cited):
    assert notebook._cited_labels(text) == frozenset(cited)


def test_commit_records_the_labels_a_collateral_cites(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1]. Coverage: Resource-2.\n")

    [item] = [i for i in read_index(nb.root)["items"] if i["label"] == "Collateral-1"]

    assert item["cited"] == ["Resource-1", "Resource-2"]


# ---------------------------------------------------------------------------
# A collateral file that is not Markdown (Decision E): no text shown, staleness not tracked
# ---------------------------------------------------------------------------

BRIEF_BYTES = "%PDF-1.4 Alpha Resource-1 **Coverage:** Resource-1\n"


def test_a_non_markdown_collateral_is_shown_with_no_text_and_staleness_not_tracked(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("brief.pdf", BRIEF_BYTES)

    shown = _collateral_item(collateral_show(nb.root), "Collateral-1")

    assert shown["path"] == "collateral/brief.pdf"
    assert shown["text"] is None
    assert shown["committed"] is True
    assert shown["stale"] == "not tracked"
    assert shown["changed"] == []


def test_a_resource_change_after_a_non_markdown_collateral_is_not_stale(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("brief.pdf", BRIEF_BYTES)
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    commit(nb.root, nb.registry, nb.config)

    shown = _collateral_item(collateral_show(nb.root), "Collateral-1")

    assert shown["stale"] == "not tracked"
    assert shown["changed"] == []


def test_cli_shows_a_non_markdown_collateral_as_text_not_shown_with_staleness_not_tracked(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("brief.pdf", BRIEF_BYTES)
    at(nb.root / "resources")
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    assert out.splitlines() == [
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from brief.pdf (Collateral-1) · committed · "
        "staleness: not tracked]",
        "",
        "text not shown (not Markdown)",
    ]


def test_a_markdown_collateral_is_still_judged_by_its_cited_resources(nb):
    _two_resources_and_a_summary(nb, "Alpha [Resource-1]. Beta [Resource-2].\n")
    _write(nb.root / "resources" / "a.md", "alpha launch, revised\n")
    commit(nb.root, nb.registry, nb.config)

    shown = _collateral_item(collateral_show(nb.root), "Collateral-1")

    assert shown["stale"] is True
    assert shown["text"] is not None
