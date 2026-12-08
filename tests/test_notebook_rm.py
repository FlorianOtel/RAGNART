"""
Tests for `ragnart rm` (ragnart/notebook.py rm, D81) and the .ragignore carve-out of the content listing (D35, D81).

rm appends a rule to the .ragignore beside the target and never deletes. A .ragignore is honoured only inside
resources/ or collateral/; the global rules file and any .ragignore above or beside the notebook never apply. A
.ragignore is never listed as content. The registry is notebook_fakes.FakeRegistry; no live registry is contacted.
"""

from __future__ import annotations

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart.notebook import NotebookError, commit, project_status, read_index, rm


def _key(notebook, rel: str) -> str:
    project_id = next(iter(notebook.registry.projects))
    return f"ragnart://{project_id}/{rel}"


def _outcome(status: dict, rel: str) -> str | None:
    return next((row["outcome"] for row in status["files"] if row["path"] == rel), None)


def test_rm_appends_the_rule_to_the_ragignore_beside_the_file(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")

    result = rm(notebook.root, "resources/notes.md")

    assert (notebook.root / "resources" / ".ragignore").read_text(encoding="utf-8") == "/notes.md\n"
    assert result == {
        "rel": "resources/notes.md",
        "ragignore": "resources/.ragignore",
        "pattern": "/notes.md",
        "changed": True,
        "indexed": False,
        "still_listed": False,
    }
    assert (notebook.root / "resources" / "notes.md").is_file()


def test_rm_is_idempotent(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    rm(notebook.root, "resources/notes.md")
    before = (notebook.root / "resources" / ".ragignore").read_bytes()

    result = rm(notebook.root, "resources/notes.md")

    assert result["changed"] is False
    assert (notebook.root / "resources" / ".ragignore").read_bytes() == before


def test_rm_of_a_folder_uses_a_directory_rule_and_reports_indexed_items_under_it(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "batch" / "a.md", "a\n")
    commit(notebook.root, notebook.registry, notebook.config)

    result = rm(notebook.root, "resources/batch")

    assert result["pattern"] == "/batch/"
    assert result["indexed"] is True
    assert (notebook.root / "resources" / ".ragignore").read_text(encoding="utf-8") == "/batch/\n"


def test_commit_after_rm_deletes_the_registry_item_and_keeps_the_file(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    commit(notebook.root, notebook.registry, notebook.config)
    assert _key(notebook, "resources/notes.md") in notebook.registry.held

    rm(notebook.root, "resources/notes.md")
    result = commit(notebook.root, notebook.registry, notebook.config)

    assert result["deleted"] == ["resources/notes.md"]
    assert _key(notebook, "resources/notes.md") not in notebook.registry.held
    assert read_index(notebook.root)["items"] == []
    assert (notebook.root / "resources" / "notes.md").read_text(encoding="utf-8") == "notes\n"


def test_status_shows_an_rm_ed_indexed_file_pending_removal_before_commit(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    commit(notebook.root, notebook.registry, notebook.config)

    rm(notebook.root, "resources/notes.md")

    status = project_status(notebook.root)
    assert _outcome(status, "resources/notes.md") == "removed, pending commit"
    assert _key(notebook, "resources/notes.md") in notebook.registry.held


def test_a_never_committed_file_that_is_rm_ed_is_never_submitted(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "draft-notes.md", "never sent\n")

    rm(notebook.root, "resources/draft-notes.md")
    result = commit(notebook.root, notebook.registry, notebook.config)

    assert result["counts"]["indexed"] == 0
    assert notebook.registry.upserts == []
    assert read_index(notebook.root)["items"] == []
    assert _outcome(project_status(notebook.root), "resources/draft-notes.md") is None


def test_a_ragignore_in_a_content_folder_excludes_the_files_below_it_from_commit(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "private" / "secret.md", "secret\n")
    write_text(notebook.root / "resources" / "open.md", "open\n")
    write_text(notebook.root / "resources" / ".ragignore", "/private/\n")

    commit(notebook.root, notebook.registry, notebook.config)

    assert [item["path"] for item in read_index(notebook.root)["items"]] == ["resources/open.md"]
    assert _outcome(project_status(notebook.root), "resources/private/secret.md") is None


def test_a_ragignore_file_is_never_listed_as_content_or_committed(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    write_text(notebook.root / "resources" / ".ragignore", "/other.md\n")

    commit(notebook.root, notebook.registry, notebook.config)

    assert [item["path"] for item in read_index(notebook.root)["items"]] == ["resources/notes.md"]
    assert _outcome(project_status(notebook.root), "resources/.ragignore") is None
    assert _key(notebook, "resources/.ragignore") not in notebook.registry.held


def test_a_ragignore_in_the_notebook_root_or_above_the_notebook_never_applies(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    write_text(notebook.root / ".ragignore", "*.md\n")
    write_text(notebook.root.parent / ".ragignore", "/ACME-Q2/resources/notes.md\n")

    commit(notebook.root, notebook.registry, notebook.config)

    assert [item["path"] for item in read_index(notebook.root)["items"]] == ["resources/notes.md"]


def test_the_global_ragignore_never_applies_to_a_notebook_file(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    global_rules = write_text(tmp_path / "global.ragignore", "*.md\n")
    notebook.config["rag"]["global_ragignore"] = str(global_rules)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")

    commit(notebook.root, notebook.registry, notebook.config)

    assert [item["path"] for item in read_index(notebook.root)["items"]] == ["resources/notes.md"]


def test_a_later_negation_line_leaves_the_file_listed_and_says_so(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")

    write_text(notebook.root / "resources" / ".ragignore", "/notes.md\n!/notes.md\n")

    result = rm(notebook.root, "resources/notes.md")

    assert result["changed"] is False
    assert result["still_listed"] is True
    assert [item["path"] for item in read_index(notebook.root)["items"]] == []
    assert _outcome(project_status(notebook.root), "resources/notes.md") == "not indexed (not committed)"


@pytest.mark.parametrize("path", ["drafts/wip.md", "resources", "../outside.md", "resources/.ragignore"])
def test_rm_refuses_a_path_outside_the_content_folders_or_a_rules_file(tmp_path, monkeypatch, path):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "drafts" / "wip.md", "draft\n")
    write_text(notebook.root / "resources" / ".ragignore", "")

    with pytest.raises(NotebookError):
        rm(notebook.root, path)

    assert not (notebook.root / "drafts" / ".ragignore").exists()


def test_rm_refuses_a_path_that_does_not_exist(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)

    with pytest.raises(NotebookError, match="does not exist"):
        rm(notebook.root, "resources/missing.md")

    assert not (notebook.root / "resources" / ".ragignore").exists()
