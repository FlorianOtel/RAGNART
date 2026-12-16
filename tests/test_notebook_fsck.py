"""
Tests for `ragnart fsck` (ragnart/notebook.py fsck, D81): a report of six checks, each finding stating its fix, and
nothing changed. The registry's answer to the name lookup is a search_client.ProjectLookup built here, so no live
registry is contacted; the notebook's own registry is notebook_fakes.FakeRegistry.
"""

from __future__ import annotations

import json
import os

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart.notebook import (
    PROJECT_FORMAT_VERSION,
    change_origin,
    commit,
    fsck,
    provenance_path,
    read_index,
    write_index,
)
from ragnart.search_client import ProjectLookup


def _row(notebook, count: int | None, path=None, project_id=None) -> dict:
    marker_id = project_id or next(iter(notebook.registry.projects))
    return {
        "id": marker_id,
        "name": "ACME-Q2",
        "path": str(path or notebook.root),
        "source_id": "nas",
        "item_count": count,
    }


def _ok(notebook, count: int | None = 1, **kwargs) -> ProjectLookup:
    return ProjectLookup("ok", None, _row(notebook, count, **kwargs))


def _lookup(answer: ProjectLookup):
    return lambda name: answer


def _texts(result: dict) -> list[str]:
    return [finding["text"] for finding in result["findings"]]


def _fixes(result: dict) -> list[str]:
    return [finding["fix"] for finding in result["findings"]]


def _committed(tmp_path, monkeypatch):
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "notes\n")
    commit(notebook.root, notebook.registry, notebook.config)
    # The resource records an openable origin (LF-16: a resource with no origin is reported by check 7).
    change_origin(notebook.root, "Resource-1", add="https://example.org/notes", allowed_schemes=frozenset({"https"}))
    return notebook


def test_a_clean_committed_notebook_has_no_findings(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert result["findings"] == []
    assert result["registry_answered"] is True
    assert result["name"] == "ACME-Q2"


def test_check_1_a_file_with_no_index_item_is_reported_with_commit_as_the_fix(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "new.md", "new\n")

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert _texts(result) == ["resources/new.md has no index item (not committed)"]
    assert _fixes(result) == ["ragnart commit"]


def test_check_2_an_item_with_no_listed_file_is_reported_with_commit_as_the_fix(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    (notebook.root / "resources" / "notes.md").unlink()

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert len(result["findings"]) == 1
    assert "Resource-1 resources/notes.md has an index item but no listed file" in _texts(result)[0]
    assert _fixes(result) == ["ragnart commit"]


def test_check_2_an_item_whose_file_a_ragignore_excludes_is_reported_too(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / ".ragignore", "/notes.md\n")

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert any("ignored" in text for text in _texts(result))
    assert _fixes(result) == ["ragnart commit"]


def test_check_3_an_orphan_provenance_file_without_an_origin_is_informational_and_says_to_remove_it(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    provenance = notebook.root / ".ragnart" / "provenance"
    provenance.mkdir(parents=True, exist_ok=True)
    data = {"format": PROJECT_FORMAT_VERSION, "path": "resources/gone.md"}
    (provenance / "Resource-9.json").write_text(json.dumps(data), encoding="utf-8")
    index = read_index(notebook.root)
    index["next"]["Resource"] = 10
    write_index(notebook.root, index)

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert _texts(result) == [
        "provenance Resource-9 has no file and no index item (informational, ragnart ignores it)",
    ]
    assert _fixes(result) == ["the provenance entry can be removed by hand"]


def test_check_3_an_orphan_provenance_file_with_an_origin_names_the_uri_to_re_add_from(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    provenance = notebook.root / ".ragnart" / "provenance"
    provenance.mkdir(parents=True, exist_ok=True)
    origin = {"kind": "external", "uri": "mail://mailbox/AAMkADkyZ-9", "parent": None, "title": None,
              "accessed_at": "2026-12-01T10:00:00+00:00"}
    data = {"format": PROJECT_FORMAT_VERSION, "label": "Resource-9", "path": "resources/gone.md",
            "origins": [origin], "origin": origin, "added_at": "2026-12-01T10:00:00+00:00"}
    (provenance / "Resource-9.json").write_text(json.dumps(data), encoding="utf-8")
    index = read_index(notebook.root)
    index["next"]["Resource"] = 10
    write_index(notebook.root, index)

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert _texts(result) == [
        "provenance Resource-9 has no file and no index item (informational, ragnart ignores it)",
    ]
    assert _fixes(result) == ["re-add from mail://mailbox/AAMkADkyZ-9 to restore"]


def test_check_4_a_label_counter_at_or_below_the_highest_label_names_the_edit(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    index = read_index(notebook.root)
    index["next"]["Resource"] = 1
    write_index(notebook.root, index)

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert _texts(result) == ["label counter Resource is 1 but Resource-1 is in use"]
    assert _fixes(result) == ["edit .ragnart/index.json: set next.Resource to 2"]


def test_check_4_a_counter_above_every_label_is_clean(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert result["findings"] == []


def test_check_5_no_record_with_this_id_is_reported_with_commit_as_the_fix(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    result = fsck(notebook.root, _lookup(ProjectLookup("not_found", "no notebook named 'ACME-Q2'")), notebook.config)

    assert len(result["findings"]) == 1
    assert "has no record with this id" in _texts(result)[0]
    assert _fixes(result) == ["ragnart commit"]


def test_check_5_a_record_of_the_same_name_with_another_id_is_reported(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    result = fsck(notebook.root, _lookup(_ok(notebook, 1, project_id="someone-else")), notebook.config)

    assert len(result["findings"]) == 1
    assert "has no record with this id" in _texts(result)[0]
    assert "someone-else" in _texts(result)[0]
    assert _fixes(result) == ["ragnart commit"]


def test_check_5_a_record_at_another_folder_is_reported_and_commit_re_registers_it(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    result = fsck(notebook.root, _lookup(_ok(notebook, 1, path="/elsewhere/ACME-Q2")), notebook.config)

    assert len(result["findings"]) == 1
    assert "records notebook 'ACME-Q2' at /elsewhere/ACME-Q2" in _texts(result)[0]
    assert _fixes(result) == ["ragnart commit (re-registers it here)"]


def test_check_6_an_item_count_that_differs_from_the_indexed_items_is_reported(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    result = fsck(notebook.root, _lookup(_ok(notebook, 3)), notebook.config)

    assert _texts(result) == ["the registry holds 3 items of this notebook, the index has 1 indexed"]
    assert _fixes(result) == ["ragnart commit"]


def test_check_6_a_registry_with_no_item_count_skips_the_check_and_says_so(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    result = fsck(notebook.root, _lookup(_ok(notebook, None)), notebook.config)

    assert _texts(result) == [
        "the registry gives no item count for this notebook (Qdrant did not answer); check 6 skipped",
    ]
    assert result["registry_answered"] is True


def test_an_unreachable_registry_is_a_finding_of_its_own_and_checks_5_and_6_are_skipped(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    result = fsck(notebook.root, _lookup(ProjectLookup("unreachable", "connection refused")), notebook.config)

    assert _texts(result) == ["registry unreachable: checks 5 and 6 skipped (connection refused)"]
    assert result["registry_answered"] is False


def test_an_ambiguous_name_skips_5_and_6_and_answers_the_registry(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)

    ambiguous = ProjectLookup("ambiguous", "2 notebooks are named 'ACME-Q2'")

    result = fsck(notebook.root, _lookup(ambiguous), notebook.config)

    assert _texts(result) == ["2 notebooks are named 'ACME-Q2'; checks 5 and 6 skipped"]
    assert result["registry_answered"] is True


def test_an_unreadable_content_folder_skips_checks_1_and_2_and_says_so(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "new.md", "new\n")
    (notebook.root / "resources").rename(notebook.root / "resources-away")

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert len(result["findings"]) == 1
    assert _texts(result)[0] == "resources/ is missing or is not a folder; checks 1 and 2 skipped"


def _set_external_origin(notebook, label: str, uri: str) -> None:
    """Give `label` a provenance file holding one external origin with this URI, as an add would have recorded it."""
    path = provenance_path(notebook.root, label)
    path.parent.mkdir(parents=True, exist_ok=True)
    origin = {"kind": "external", "uri": uri, "parent": None, "title": None, "accessed_at": "2026-12-02T09:00:00+00:00"}
    data = {"format": PROJECT_FORMAT_VERSION, "path": "resources/notes.md", "origins": [origin], "origin": origin}
    path.write_text(json.dumps(data), encoding="utf-8")


def test_an_origin_in_the_old_form_is_reported_with_migrate_origins_as_the_fix(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    _set_external_origin(notebook, "Resource-1", "sharepoint://site/doc-1")

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert _texts(result) == ["the origin sharepoint://site/doc-1 of Resource-1 is in the old form; migrate it"]
    assert _fixes(result) == ["ragnart migrate-origins"]


def test_a_composite_origin_with_a_bad_inner_url_is_reported_with_the_origin_verb_as_the_fix(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    _set_external_origin(notebook, "Resource-1", "slack+https:///archives/C1/p1")

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    [text] = _texts(result)
    assert text.startswith("the origin slack+https:///archives/C1/p1 of Resource-1 is not <connector>+<absolute URL>")
    assert _fixes(result) == [
        "ragnart origin Resource-1 --remove 'slack+https:///archives/C1/p1' --add '<connector>+<absolute URL>'",
    ]


def test_openable_composite_and_bare_https_origins_give_no_check_7_finding(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    _set_external_origin(notebook, "Resource-1", "slack+https://team.example.invalid/archives/C1/p1")

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)
    assert result["findings"] == []

    _set_external_origin(notebook, "Resource-1", "https://wiki.example.invalid/page/9")
    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)
    assert result["findings"] == []


def test_fsck_changes_nothing(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "new.md", "new\n")
    (notebook.root / "resources" / "notes.md").unlink()
    before_index = read_index(notebook.root)
    uploads = list(notebook.registry.upserts)
    deletes = dict(notebook.registry.held)

    fsck(notebook.root, _lookup(_ok(notebook, 5)), notebook.config)

    assert read_index(notebook.root) == before_index
    assert notebook.registry.upserts == uploads
    assert notebook.registry.held == deletes
    assert (notebook.root / "resources" / "new.md").is_file()


def test_a_draft_target_time_without_a_file_is_reported_with_commit_as_the_fix(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    index = read_index(notebook.root)
    index["drafts"] = {"drafts/gone.url": {"target_modified_at": "2026-12-13T08:30:00+00:00"}}
    write_index(notebook.root, index)

    result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)

    assert _texts(result) == ["a draft target time without a file: drafts/gone.url (the next commit removes it)"]
    assert _fixes(result) == ["ragnart commit"]


needs_file_modes = pytest.mark.skipif(os.geteuid() == 0, reason="root reads a file whatever its mode")


@needs_file_modes
def test_an_unreadable_drafts_rules_file_is_reported_and_the_draft_check_is_skipped(tmp_path, monkeypatch):
    notebook = _committed(tmp_path, monkeypatch)
    index = read_index(notebook.root)
    index["drafts"] = {"drafts/gone.url": {"target_modified_at": "2026-12-13T08:30:00+00:00"}}
    write_index(notebook.root, index)
    rules = notebook.root / "drafts" / ".ragignore"
    write_text(rules, "*.tmp\n")
    write_text(notebook.root / "drafts" / "remote.url", "[InternetShortcut]\nURL=https://public.example/doc\n")
    rules.chmod(0)
    try:
        result = fsck(notebook.root, _lookup(_ok(notebook, 1)), notebook.config)
    finally:
        rules.chmod(0o644)

    texts = _texts(result)
    assert texts, "an unreadable drafts/.ragignore must be a finding"
    assert all(text.startswith("drafts/ cannot be listed completely: ") for text in texts)
    assert all(text.endswith("; the draft target time check skipped") for text in texts)
    assert set(_fixes(result)) == {"make the folder readable, run fsck"}
    assert read_index(notebook.root)["drafts"] == index["drafts"]
