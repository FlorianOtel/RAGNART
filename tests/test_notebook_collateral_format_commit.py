"""
Tests for the format check inside commit (D69): a collateral file with findings is refused on its own, with no index
item and no upload, while the other pending files proceed; unchanged indexed collateral is not checked again; and the
summary counts the refusals as `format refused`.

Every notebook is made with the FakeRegistry of notebook_fakes; no live registry is contacted. Placeholders only.
"""

from __future__ import annotations

import pytest

import ragnart.notebook as notebook_module
from notebook_fakes import Notebook, make_notebook, write_text
from ragnart.notebook import commit, read_index


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    return make_notebook(tmp_path, monkeypatch)


def _labels(root) -> dict[str, str]:
    return {item["path"]: item["label"] for item in read_index(root)["items"]}


def test_a_new_collateral_file_with_a_bare_label_is_refused_on_its_own_row(nb):
    nb.add_resource("a.md", "alpha\n", page_url="https://example.org/zorblax/zorblax-tide-tables")
    write_text(nb.root / "collateral" / "summary.md", "Tides, per Resource-1.\n")

    result = commit(nb.root, nb.registry, nb.config)

    assert result["counts"]["format_refused"] == 1
    [refusal] = result["format_refused"]
    assert refusal["path"] == "collateral/summary.md"
    assert refusal["label"] is None
    assert [(f["line"], f["kind"], f["text"]) for f in refusal["findings"]] == [(1, "bare", "Resource-1")]
    assert refusal["findings"][0]["fix"] == "[Resource-1](../resources/a.md)"
    # No index item and no upload for the refused file; the registry holds only the resource.
    assert "collateral/summary.md" not in _labels(nb.root)
    assert all("collateral" not in key for key in nb.registry.upserts)


def test_other_files_in_the_same_commit_proceed(nb):
    write_text(nb.root / "collateral" / "bad.md", "Resource-1 bare.\n")
    write_text(nb.root / "collateral" / "good.md", "clean text\n")
    write_text(nb.root / "resources" / "notes.md", "notes\n")

    result = commit(nb.root, nb.registry, nb.config)

    # Label order: the Resource row before the Collateral row, whatever the paths' order.
    assert [row["path"] for row in result["files"]] == ["resources/notes.md", "collateral/good.md"]
    assert [row["outcome"] for row in result["files"]] == ["indexed", "indexed"]
    assert [r["path"] for r in result["format_refused"]] == ["collateral/bad.md"]
    assert result["counts"]["indexed"] == 2
    assert result["counts"]["format_refused"] == 1


def test_a_changed_indexed_collateral_file_is_refused_and_keeps_its_committed_state(nb):
    nb.write_collateral("summary.md", "clean text\n")
    before = read_index(nb.root)["items"]
    before_hash = [i for i in before if i["path"] == "collateral/summary.md"][0]["content_hash"]
    write_text(nb.root / "collateral" / "summary.md", "now with Resource-3 bare\n")

    result = commit(nb.root, nb.registry, nb.config)

    [refusal] = result["format_refused"]
    assert refusal["label"] == "Collateral-1"
    assert result["files"] == []
    after = [i for i in read_index(nb.root)["items"] if i["path"] == "collateral/summary.md"][0]
    assert after["outcome"] == "indexed"
    assert after["content_hash"] == before_hash


def test_a_refused_file_is_indexed_once_it_is_fixed(nb):
    write_text(nb.root / "collateral" / "summary.md", "Resource-1 bare.\n")
    commit(nb.root, nb.registry, nb.config)
    nb.add_resource("a.md", "alpha\n", page_url="https://example.org/zorblax/zorblax-tide-tables")
    write_text(nb.root / "collateral" / "summary.md",
               "[Resource-1](../resources/a.md)\n")

    result = commit(nb.root, nb.registry, nb.config)

    assert result["counts"]["format_refused"] == 0
    assert [(row["label"], row["outcome"]) for row in result["files"]] == [("Collateral-1", "indexed")]


def test_unchanged_indexed_collateral_is_not_checked_again(nb, monkeypatch):
    nb.write_collateral("summary.md", "clean text\n")

    def must_not_run(*args, **kwargs):
        raise AssertionError("an unchanged indexed collateral file must not be format-checked")

    monkeypatch.setattr(notebook_module, "check_collateral_format", must_not_run)

    result = commit(nb.root, nb.registry, nb.config)

    assert result["unchanged"] == 1
    assert result["format_refused"] == []


def test_the_summary_counts_are_present_with_zero_when_nothing_is_refused(nb):
    write_text(nb.root / "resources" / "notes.md", "notes\n")

    result = commit(nb.root, nb.registry, nb.config)

    assert result["counts"]["format_refused"] == 0
    assert result["format_refused"] == []
    assert result["deletion_skipped"] is None


def test_the_refusal_applies_to_a_file_placed_in_collateral_by_hand_with_a_fenced_label(nb):
    write_text(nb.root / "collateral" / "summary.md", "```\nResource-1\n```\n")
    nb.add_resource("a.md", "alpha\n")

    result = commit(nb.root, nb.registry, nb.config)

    [refusal] = result["format_refused"]
    assert refusal["findings"][0]["text"] == "Resource-1 inside a code fence"
    assert _labels(nb.root).get("collateral/summary.md") is None


def test_a_non_markdown_collateral_file_is_committed_with_no_format_check_and_no_cited_key(nb):
    # The text would be refused as Markdown (a bare label, a bold Coverage line); as a .pdf it is submitted as it is.
    write_text(nb.root / "collateral" / "brief.pdf", "%PDF-1.4 Resource-1 **Coverage:** Resource-9\n")

    result = commit(nb.root, nb.registry, nb.config)

    assert result["format_refused"] == []
    item = next(i for i in read_index(nb.root)["items"] if i["path"] == "collateral/brief.pdf")
    assert item["outcome"] == "indexed"
    assert "cited" not in item
