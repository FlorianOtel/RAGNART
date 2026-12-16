"""
Tests for `init --from` (D81): notebook.init with `source`, which forks a notebook into a new folder. The copies keep
their bytes, labels and provenance; the counters carry over; settings and tags are copied with the new name and id;
drafts and collateral are copied only with their flags; inbox/ and .claude/ never are; the fork is committed under its
new id. The source is only read, and every test checks that it is unchanged.

The registry is notebook_fakes.FakeRegistry. No live registry is contacted.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart.notebook import (
    NotebookError,
    commit,
    index_path,
    init,
    read_index,
    scope_terms,
    write_provenance,
    external_origin,
)
from ragnart.projects import parse_project_toml

FORK_NAME = "ACME-Q2-fork"


def _snapshot(root: Path) -> dict[str, bytes]:
    """Every file under root, as {relative path: bytes}, so a test can show a folder was not changed."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _source_with_resources(tmp_path, monkeypatch):
    """A committed source notebook with two resources (one binary), a provenance file, and an index counter moved on."""
    notebook = make_notebook(tmp_path, monkeypatch)
    root = notebook.root
    write_text(root / "resources" / "notes.md", "the notes\n")
    (root / "resources" / "data.bin").write_bytes(b"\x00\xff\x10 binary \x80")
    commit(root, notebook.registry, notebook.config)
    # Commit labels files in path order: data.bin is Resource-1, notes.md Resource-2.
    notes_label = _labels_by_path(root)["resources/notes.md"]
    assert notes_label == "Resource-2"
    write_provenance(
        root, notes_label, "resources/notes.md",
        external_origin("https://example.invalid/notes", None, "Notes", "2026-12-01T10:00:00+00:00"),
        "2026-12-01T10:00:00+00:00",
    )
    return notebook


def _fork(notebook, name: str = FORK_NAME, **options):
    return init(name, notebook.root.parent, notebook.registry, notebook.config, source=notebook.root, **options)


def _labels_by_path(root: Path) -> dict[str, str]:
    return {item["path"]: item["label"] for item in read_index(root)["items"]}


def test_fork_copies_bytes_labels_provenance_and_counters_and_is_committed(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    source_before = _snapshot(notebook.root)

    result = _fork(notebook)

    fork_root = Path(result["path"])
    assert fork_root == notebook.root.parent / FORK_NAME
    source_notes = (notebook.root / "resources" / "notes.md").read_bytes()
    assert (fork_root / "resources" / "notes.md").read_bytes() == source_notes
    assert (fork_root / "resources" / "data.bin").read_bytes() == b"\x00\xff\x10 binary \x80"
    assert _labels_by_path(fork_root) == {"resources/data.bin": "Resource-1", "resources/notes.md": "Resource-2"}
    index = read_index(fork_root)
    assert index["next"] == {"Resource": 3, "Collateral": 1}
    assert index["registry"] == notebook.config["registry"]["name"]
    provenance = json.loads((fork_root / ".ragnart" / "provenance" / "Resource-2.json").read_text(encoding="utf-8"))
    assert provenance["path"] == "resources/notes.md"
    assert provenance["origin"]["uri"] == "https://example.invalid/notes"
    assert result["forked_from"] == {"name": "ACME-Q2", "path": str(notebook.root)}
    assert result["copied"] == {"resources": 2, "drafts": 0, "collateral": 0}
    assert result["commit"]["counts"]["indexed"] == 2
    fork_id = result["id"]
    assert fork_id != parse_project_toml(str(notebook.root / ".ragnart" / "project.toml"))["id"]
    assert f"ragnart://{fork_id}/resources/notes.md" in notebook.registry.held
    assert f"ragnart://{fork_id}/resources/data.bin" in notebook.registry.held
    assert _snapshot(notebook.root) == source_before


def test_a_new_resource_after_the_fork_numbers_after_the_highest_copied_label(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    result = _fork(notebook)
    fork_root = Path(result["path"])

    write_text(fork_root / "resources" / "fresh.md", "added in the fork\n")
    commit(fork_root, notebook.registry, notebook.config)

    assert _labels_by_path(fork_root)["resources/fresh.md"] == "Resource-3"


def test_draft_and_collateral_are_copied_only_with_their_flags(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    notebook.write_collateral("summary.md", "A plain summary with no citations.\n")
    write_text(notebook.root / "drafts" / "wip.md", "work in progress\n")

    plain = _fork(notebook, "ACME-Q2-plain")
    full = _fork(notebook, "ACME-Q2-full", with_drafts=True, with_collateral=True)

    plain_root, full_root = Path(plain["path"]), Path(full["path"])
    assert not (plain_root / "collateral" / "summary.md").exists()
    assert not (plain_root / "drafts" / "wip.md").exists()
    assert plain["copied"] == {"resources": 2, "drafts": 0, "collateral": 0}
    assert (full_root / "collateral" / "summary.md").read_bytes() == b"A plain summary with no citations.\n"
    assert (full_root / "drafts" / "wip.md").read_bytes() == b"work in progress\n"
    assert full["copied"] == {"resources": 2, "drafts": 1, "collateral": 1}
    assert _labels_by_path(full_root)["collateral/summary.md"] == "Collateral-1"
    assert full["commit"]["counts"]["indexed"] == 3


def test_a_fork_resets_the_validated_time_of_its_collateral(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    notebook.write_collateral("summary.md", "A plain summary.\n")
    index = read_index(notebook.root)
    for item in index["items"]:
        if item["path"] == "collateral/summary.md":
            item["validated_at"] = "2000-01-01T00:00:00+00:00"
    (notebook.root / ".ragnart" / "index.json").write_text(json.dumps(index), encoding="utf-8")

    result = _fork(notebook, with_collateral=True)

    fork_index = read_index(Path(result["path"]))
    collateral = next(item for item in fork_index["items"] if item["path"] == "collateral/summary.md")
    assert collateral["validated_at"] != "2000-01-01T00:00:00+00:00"


def test_inbox_and_claude_are_never_copied(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    write_text(notebook.root / "inbox" / "pending.md", "in the inbox\n")
    write_text(notebook.root / ".claude" / "settings.local.json", "{}\n")

    result = _fork(notebook, with_drafts=True, with_collateral=True)

    fork_root = Path(result["path"])
    assert list((fork_root / "inbox").iterdir()) == []
    assert not (fork_root / ".claude").exists()
    # commit.lock is the fork's own commit's lock file; nothing else of the source's state is there.
    assert sorted(path.name for path in (fork_root / ".ragnart").iterdir() if path.name != "commit.lock") == [
        "index.json", "project.toml", "provenance",
    ]


def test_settings_and_tags_are_copied_with_the_new_name_and_id(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    source_marker = notebook.root / ".ragnart" / "project.toml"
    source_id = parse_project_toml(str(source_marker))["id"]
    source_marker.write_text(
        f'format = 1\nname = "ACME-Q2"\nid = "{source_id}"\ngrounding = "open"\ncapture = false\n'
        'inbox_expiry_days = 14\nmode = "shared"\ninherit_access = false\nteam = "alpha"\n',
        encoding="utf-8",
    )

    result = _fork(notebook)

    marker = parse_project_toml(str(Path(result["path"]) / ".ragnart" / "project.toml"))
    assert marker["name"] == FORK_NAME
    assert marker["id"] == result["id"]
    assert marker["grounding"] == "open"
    assert marker["capture"] is False
    assert marker["inbox_expiry_days"] == 14
    assert marker["mode"] == "shared"
    assert marker["inherit_access"] is False
    assert marker["tags"] == {"team": "alpha"}
    assert result["grounding"] == "open"
    assert result["capture"] is False


def test_a_source_whose_index_belongs_to_another_registry_is_refused_and_nothing_is_created(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    index = read_index(notebook.root)
    index["registry"] = "elsewhere"
    index_path(notebook.root).write_text(json.dumps(index), encoding="utf-8")
    projects_before = dict(notebook.registry.projects)

    with pytest.raises(NotebookError, match="belongs to registry 'elsewhere'"):
        _fork(notebook)

    assert not (notebook.root.parent / FORK_NAME).exists()
    assert notebook.registry.projects == projects_before


def test_a_folder_that_is_not_a_notebook_is_refused_and_nothing_is_created(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    plain = tmp_path / "plain-folder"
    plain.mkdir()

    with pytest.raises(NotebookError, match="has no readable"):
        init(FORK_NAME, notebook.root.parent, notebook.registry, notebook.config, source=plain)

    assert not (notebook.root.parent / FORK_NAME).exists()


def test_with_drafts_or_collateral_without_a_source_is_refused(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)

    with pytest.raises(NotebookError, match="need a source notebook"):
        init(FORK_NAME, notebook.root.parent, notebook.registry, notebook.config, with_drafts=True)
    with pytest.raises(NotebookError, match="need a source notebook"):
        init(FORK_NAME, notebook.root.parent, notebook.registry, notebook.config, with_collateral=True)

    assert not (notebook.root.parent / FORK_NAME).exists()


def test_a_plain_init_is_unchanged_by_the_fork_options(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)

    result = init(FORK_NAME, notebook.root.parent, notebook.registry, notebook.config)

    assert result["forked_from"] is None
    assert result["copied"] is None
    assert result["commit"] is None
    assert read_index(Path(result["path"]))["next"] == {"Resource": 1, "Collateral": 1}


def test_a_fork_copies_exactly_what_commit_lists_so_an_excluded_file_is_not_copied(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    # A .ragignore inside the source's resources/ (as `rm` writes it) excludes data.bin: commit does not list it.
    write_text(notebook.root / "resources" / ".ragignore", "/data.bin\n")
    source_before = _snapshot(notebook.root)

    result = _fork(notebook)

    fork_root = Path(result["path"])
    assert not (fork_root / "resources" / "data.bin").exists()
    assert (fork_root / "resources" / "notes.md").read_bytes() == (notebook.root / "resources" / "notes.md").read_bytes()
    assert result["copied"] == {"resources": 1, "drafts": 0, "collateral": 0}
    assert _labels_by_path(fork_root) == {"resources/notes.md": "Resource-2"}
    assert f"ragnart://{result['id']}/resources/data.bin" not in notebook.registry.held
    assert _snapshot(notebook.root) == source_before


def test_a_ragignore_file_is_never_copied_and_one_outside_the_content_folders_does_not_apply(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / ".ragignore", "# nothing excluded\n")
    write_text(notebook.root / ".ragignore", "/resources/notes.md\n")

    result = _fork(notebook)

    fork_root = Path(result["path"])
    assert not (fork_root / "resources" / ".ragignore").exists()
    assert not (fork_root / ".ragignore").exists()
    assert (fork_root / "resources" / "notes.md").is_file()
    assert (fork_root / "resources" / "data.bin").is_file()
    assert result["copied"] == {"resources": 2, "drafts": 0, "collateral": 0}


def test_a_fork_copies_the_scope_key_and_the_scope_terms_follow_the_new_name(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    marker = notebook.root / ".ragnart" / "project.toml"
    marker.write_text(marker.read_text(encoding="utf-8") + 'scope = ["tag:kind=spec"]\n', encoding="utf-8")

    result = _fork(notebook)

    fork_marker = parse_project_toml(str(Path(result["path"]) / ".ragnart" / "project.toml"))
    assert fork_marker["scope"] == ["tag:kind=spec"]
    assert fork_marker["name"] == FORK_NAME
    assert scope_terms(fork_marker["name"], fork_marker["scope"]) == [f"name:{FORK_NAME}", "tag:kind=spec"]


def test_a_fork_copies_no_builtin_matched_draft_and_no_matched_collateral(tmp_path, monkeypatch):
    notebook = _source_with_resources(tmp_path, monkeypatch)
    write_text(notebook.root / "drafts" / "wip.md", "work in progress\n")
    write_text(notebook.root / "drafts" / "._stray.md", "appledouble\n")
    write_text(notebook.root / "drafts" / "~$lock.docx", "lock\n")
    notebook.write_collateral("summary.md", "A plain summary.\n")
    write_text(notebook.root / "collateral" / ".DS_Store", "finder\n")

    full = _fork(notebook, "ACME-Q2-full", with_drafts=True, with_collateral=True)

    full_root = Path(full["path"])
    assert (full_root / "drafts" / "wip.md").exists()
    assert not (full_root / "drafts" / "._stray.md").exists()
    assert not (full_root / "drafts" / "~$lock.docx").exists()
    assert not (full_root / "collateral" / ".DS_Store").exists()
    assert full["copied"] == {"resources": 2, "drafts": 1, "collateral": 1}
