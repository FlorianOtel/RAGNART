"""
Tests for the label of a renamed file in notebook commit (D81): a file whose path vanished and that reappears under a
new path with the same bytes, in the same content folder, keeps its label. The item moves to the new path and key, the
registry gets the file under the new key and the old key is deleted, and no label counter moves.

The registry is notebook_fakes.FakeRegistry, which completes every upload at once. No live registry is contacted.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from notebook_fakes import link_citations, make_notebook, write_text
from ragnart.notebook import _format_references, check_collateral_format, collateral_show, commit, read_index
from ragnart.notebook import write_provenance
from ragnart.notebook import external_origin


def _registry_key(notebook, rel: str) -> str:
    project_id = next(iter(notebook.registry.projects))
    return f"ragnart://{project_id}/{rel}"


def _labels_by_path(root: Path) -> dict[str, str]:
    return {item["path"]: item["label"] for item in read_index(root)["items"]}


def test_rename_keeps_label_and_counter_and_moves_the_key(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "the same bytes\n")
    commit(root, notebook.registry, notebook.config)
    assert _labels_by_path(root) == {"resources/notes.md": "Resource-1"}
    next_before = read_index(root)["next"]["Resource"]

    os.rename(root / "resources" / "notes.md", root / "resources" / "renamed.md")
    result = commit(root, notebook.registry, notebook.config)

    index = read_index(root)
    assert _labels_by_path(root) == {"resources/renamed.md": "Resource-1"}
    assert index["next"]["Resource"] == next_before
    assert _registry_key(notebook, "resources/renamed.md") in notebook.registry.held
    assert _registry_key(notebook, "resources/notes.md") not in notebook.registry.held
    assert _registry_key(notebook, "resources/renamed.md") in notebook.registry.upserts
    assert result["deleted"] == ["resources/notes.md"]
    assert [row["label"] for row in result["files"]] == ["Resource-1"]
    assert result["files"][0]["outcome"] == "indexed"


def test_rename_updates_the_provenance_path_and_keeps_the_provenance_file(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "page.md", "page text\n")
    commit(root, notebook.registry, notebook.config)
    write_provenance(
        root, "Resource-1", "resources/page.md",
        external_origin("https://example.invalid/page", None, "Page", "2026-12-01T10:00:00+00:00"),
        "2026-12-01T10:00:00+00:00",
    )

    os.rename(root / "resources" / "page.md", root / "resources" / "page-renamed.md")
    commit(root, notebook.registry, notebook.config)

    provenance = json.loads((root / ".ragnart" / "provenance" / "Resource-1.json").read_text(encoding="utf-8"))
    assert provenance["path"] == "resources/page-renamed.md"
    assert provenance["label"] == "Resource-1"
    assert provenance["origin"]["uri"] == "https://example.invalid/page"


def test_two_vanished_files_with_the_same_hash_get_fresh_labels(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "a.md", "twin\n")
    write_text(root / "resources" / "b.md", "twin\n")
    commit(root, notebook.registry, notebook.config)
    assert _labels_by_path(root) == {"resources/a.md": "Resource-1", "resources/b.md": "Resource-2"}

    os.rename(root / "resources" / "a.md", root / "resources" / "c.md")
    os.rename(root / "resources" / "b.md", root / "resources" / "d.md")
    commit(root, notebook.registry, notebook.config)

    labels = _labels_by_path(root)
    assert set(labels) == {"resources/c.md", "resources/d.md"}
    assert set(labels.values()) == {"Resource-3", "Resource-4"}
    assert read_index(root)["next"]["Resource"] == 5


def test_an_empty_file_never_pairs_so_its_rename_gets_a_fresh_label(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "empty.md", "")
    commit(root, notebook.registry, notebook.config)

    os.rename(root / "resources" / "empty.md", root / "resources" / "empty-renamed.md")
    commit(root, notebook.registry, notebook.config)

    assert _labels_by_path(root) == {"resources/empty-renamed.md": "Resource-2"}


def test_resource_moved_to_collateral_with_the_same_bytes_gets_a_fresh_label(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "a.md", "moved across folders\n")
    commit(root, notebook.registry, notebook.config)

    os.rename(root / "resources" / "a.md", root / "collateral" / "a.md")
    commit(root, notebook.registry, notebook.config)

    assert _labels_by_path(root) == {"collateral/a.md": "Collateral-1"}
    assert read_index(root)["next"]["Resource"] == 2


def test_renamed_resource_cited_by_collateral_names_the_new_path_in_the_format_finding(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "a.md", "cited text\n")
    commit(root, notebook.registry, notebook.config)
    collateral_text = link_citations(root, "Summary of Resource-1.\n")
    write_text(root / "collateral" / "summary.md", collateral_text)
    commit(root, notebook.registry, notebook.config)
    assert "../resources/a.md" in collateral_text

    os.rename(root / "resources" / "a.md", root / "resources" / "b.md")
    result = commit(root, notebook.registry, notebook.config)

    # The collateral is unchanged, so this commit does not submit or format-check it again (one upload, from before).
    assert notebook.registry.upserts.count(_registry_key(notebook, "collateral/summary.md")) == 1
    assert result["format_refused"] == []
    assert _labels_by_path(root)["resources/b.md"] == "Resource-1"

    # The label still resolves, but the link names the old file: the format check reports the mismatch and its fix
    # names the new path.
    targets, removed = _format_references(read_index(root), root)
    assert targets["Resource-1"] == "../resources/b.md"
    findings = check_collateral_format(collateral_text, targets, removed)
    assert [finding["kind"] for finding in findings] == ["mismatched_target"]
    assert findings[0]["fix"] == "[Resource-1](../resources/b.md)"


def _items_by_label(root: Path) -> dict[str, dict]:
    return {item["label"]: item for item in read_index(root)["items"]}


def _collateral_stale(root: Path, label: str) -> bool:
    return next(i for i in collateral_show(root)["items"] if i["label"] == label)["stale"]


def _cited_collateral(notebook, resource_text: str, collateral_text: str) -> None:
    root = notebook.root
    write_text(root / "resources" / "a.md", resource_text)
    commit(root, notebook.registry, notebook.config)
    write_text(root / "collateral" / "summary.md", link_citations(root, collateral_text))
    commit(root, notebook.registry, notebook.config)


def test_renaming_a_cited_resource_keeps_its_stamps_and_the_citing_collateral_fresh(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    _cited_collateral(notebook, "cited text\n", "Summary of Resource-1.\n")
    before = _items_by_label(root)
    assert _collateral_stale(root, "Collateral-1") is False
    changed_before = read_index(root).get("resources_changed_at")
    removed_before = read_index(root).get("resources_removed")

    os.rename(root / "resources" / "a.md", root / "resources" / "b.md")
    commit(root, notebook.registry, notebook.config)

    index = read_index(root)
    after = _items_by_label(root)
    assert after["Resource-1"]["path"] == "resources/b.md"
    assert after["Resource-1"]["outcome"] == "indexed"
    assert after["Resource-1"]["updated_at"] == before["Resource-1"]["updated_at"]
    assert after["Collateral-1"]["validated_at"] == before["Collateral-1"]["validated_at"]
    assert index.get("resources_changed_at") == changed_before
    assert index.get("resources_removed") == removed_before
    assert _collateral_stale(root, "Collateral-1") is False


def test_renaming_a_fresh_collateral_keeps_it_fresh_with_its_validated_at(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    _cited_collateral(notebook, "cited text\n", "Summary of Resource-1.\n")
    before = _items_by_label(root)["Collateral-1"]

    os.rename(root / "collateral" / "summary.md", root / "collateral" / "summary-2.md")
    commit(root, notebook.registry, notebook.config)

    after = _items_by_label(root)["Collateral-1"]
    assert after["path"] == "collateral/summary-2.md"
    assert after["outcome"] == "indexed"
    assert after["validated_at"] == before["validated_at"]
    assert after["updated_at"] == before["updated_at"]
    assert _collateral_stale(root, "Collateral-1") is False


def test_renaming_a_genuinely_stale_collateral_leaves_it_stale(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    _cited_collateral(notebook, "cited text\n", "Summary of Resource-1.\n")
    time.sleep(0.01)
    write_text(root / "resources" / "a.md", "changed text\n")
    commit(root, notebook.registry, notebook.config)
    assert _collateral_stale(root, "Collateral-1") is True
    before = _items_by_label(root)["Collateral-1"]

    os.rename(root / "collateral" / "summary.md", root / "collateral" / "summary-2.md")
    commit(root, notebook.registry, notebook.config)

    after = _items_by_label(root)["Collateral-1"]
    assert after["path"] == "collateral/summary-2.md"
    assert after["validated_at"] == before["validated_at"]
    assert _collateral_stale(root, "Collateral-1") is True
