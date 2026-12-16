"""
Tests for LF-16 (D97(h)): a resource that records no origin at all cannot be verified, so fsck check 7 reports it; the
origin verb records the first origin of such a resource; a path origin (a file added by `ragnart add <path>`) is the
openable form of a file added from this host, so `ls-files --links` gives its file URI, and fsck reports it only when
its file is gone. Placeholders only: example.invalid, and files under the test's own temporary folder.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart.notebook import (
    PROJECT_FORMAT_VERSION,
    NotebookError,
    change_origin,
    commit,
    fsck,
    ls_links,
    provenance_path,
    read_index,
)
from ragnart.search_client import ProjectLookup

HTTPS = frozenset({"https"})
EXTERNAL = "https://example.invalid/doc/7"
NO_ORIGIN_PREFIX = "has no origin, so it cannot be verified"
GONE_PREFIX = "is gone"
UNREADABLE_PREFIX = "cannot be read"


@pytest.fixture
def nb(tmp_path, monkeypatch):
    return make_notebook(tmp_path, monkeypatch)


def _check7(nb) -> list[dict]:
    """The fsck findings of check 7 for the no-origin, gone-source and unreadable-provenance cases (the other checks are not under test)."""
    indexed = sum(1 for item in read_index(nb.root)["items"] if item.get("outcome") == "indexed")
    row = {
        "id": next(iter(nb.registry.projects)), "name": "ACME-Q2", "path": str(nb.root), "source_id": "nas",
        "item_count": indexed,
    }
    result = fsck(nb.root, lambda name: ProjectLookup("ok", None, row), nb.config)
    return [f for f in result["findings"] if NO_ORIGIN_PREFIX in f["text"] or GONE_PREFIX in f["text"] or UNREADABLE_PREFIX in f["text"]]


def _record(nb, label: str) -> dict:
    return json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))


def _hand_placed(nb, name: str = "hand.md") -> None:
    """A file placed in resources/ by hand and committed: no provenance file (the add never ran)."""
    write_text(nb.root / "resources" / name, f"{name}\n")
    commit(nb.root, nb.registry, nb.config)


# ---------------------------------------------------------------------------
# fsck check 7: no origin at all
# ---------------------------------------------------------------------------

def test_a_resource_with_no_provenance_file_is_reported_with_the_origin_verb_as_the_fix(nb):
    _hand_placed(nb)

    findings = _check7(nb)

    assert [f["text"] for f in findings] == ["Resource-1 has no origin, so it cannot be verified"]
    assert findings[0]["fix"] == (
        "ragnart origin Resource-1 --add <uri> (an external URI; a file's own path is recorded by ragnart add <path>)"
    )


def test_a_resource_whose_provenance_records_no_origins_is_reported(nb):
    _hand_placed(nb)
    provenance_path(nb.root, "Resource-1").parent.mkdir(parents=True, exist_ok=True)
    provenance_path(nb.root, "Resource-1").write_text(
        json.dumps({"format": PROJECT_FORMAT_VERSION, "label": "Resource-1", "path": "resources/hand.md",
                    "origins": [], "added_at": "2026-12-01T10:00:00+00:00"}),
        encoding="utf-8",
    )

    assert [f["text"] for f in _check7(nb)] == ["Resource-1 has no origin, so it cannot be verified"]


def test_a_resource_with_an_external_origin_is_not_reported(nb):
    _hand_placed(nb)
    change_origin(nb.root, "Resource-1", add=EXTERNAL, allowed_schemes=HTTPS)

    assert _check7(nb) == []


def test_a_file_added_with_no_origin_keeps_its_path_origin_and_is_not_reported_while_the_file_is_there(nb):
    nb.add_resource("notes.md", "notes\n")

    assert _record(nb, "Resource-1")["origins"][0]["kind"] == "path"
    assert _check7(nb) == []


def test_a_path_origin_whose_file_is_gone_is_reported_with_the_source_path(nb):
    nb.add_resource("notes.md", "notes\n")
    source = os.path.abspath(nb.downloads / "notes.md")
    os.unlink(source)

    findings = _check7(nb)

    assert [f["text"] for f in findings] == [f"the source {source} of Resource-1 is gone"]
    assert findings[0]["fix"] == (
        f"ragnart origin Resource-1 --add <uri> --primary, then --remove {Path(source).as_uri()}"
    )


def test_collateral_and_drafts_with_no_provenance_are_not_reported(nb):
    write_text(nb.root / "collateral" / "brief.md", "brief\n")
    write_text(nb.root / "drafts" / "wip.md", "draft\n")
    commit(nb.root, nb.registry, nb.config)

    assert _check7(nb) == []


# ---------------------------------------------------------------------------
# origin --add on a resource that records no origin
# ---------------------------------------------------------------------------

def test_origin_add_on_a_resource_with_no_provenance_file_writes_the_provenance_in_the_add_format(nb):
    _hand_placed(nb)
    assert not provenance_path(nb.root, "Resource-1").exists()

    result = change_origin(nb.root, "Resource-1", add=EXTERNAL, title="Doc 7",
                           accessed_at="2026-12-02T09:00:00+00:00", allowed_schemes=HTTPS)

    assert result == {
        "label": "Resource-1", "outcome": "origin added", "uri": EXTERNAL, "origins": [EXTERNAL], "primary": EXTERNAL,
    }
    record = _record(nb, "Resource-1")
    assert set(record) == {"format", "label", "path", "origins", "origin", "added_at"}
    assert record["format"] == PROJECT_FORMAT_VERSION
    assert record["label"] == "Resource-1"
    assert record["path"] == "resources/hand.md"
    assert record["origins"] == [{"kind": "external", "uri": EXTERNAL, "parent": None, "title": "Doc 7",
                                  "accessed_at": "2026-12-02T09:00:00+00:00"}]
    assert record["origin"] == record["origins"][0]
    assert isinstance(record["added_at"], str) and record["added_at"]


def test_origin_add_on_a_resource_with_no_provenance_is_checked_against_the_allowlist(nb):
    _hand_placed(nb)

    with pytest.raises(NotebookError, match="not in this registry's external_origins.schemes"):
        change_origin(nb.root, "Resource-1", add="slack+https://example.invalid/x", allowed_schemes=HTTPS)
    assert not provenance_path(nb.root, "Resource-1").exists()


def test_origin_add_on_a_resource_whose_provenance_has_no_origins_keeps_its_path_and_added_at(nb):
    _hand_placed(nb)
    provenance_path(nb.root, "Resource-1").write_text(
        json.dumps({"format": PROJECT_FORMAT_VERSION, "label": "Resource-1", "path": "resources/hand.md",
                    "origins": [], "added_at": "2026-12-01T10:00:00+00:00"}),
        encoding="utf-8",
    )

    change_origin(nb.root, "Resource-1", add=EXTERNAL, allowed_schemes=HTTPS)

    record = _record(nb, "Resource-1")
    assert record["path"] == "resources/hand.md"
    assert record["added_at"] == "2026-12-01T10:00:00+00:00"
    assert [origin["uri"] for origin in record["origins"]] == [EXTERNAL]


def test_origin_add_on_a_resource_with_a_path_origin_appends_the_external_origin(nb):
    nb.add_resource("notes.md", "notes\n")

    change_origin(nb.root, "Resource-1", add=EXTERNAL, allowed_schemes=HTTPS)

    kinds = [origin["kind"] for origin in _record(nb, "Resource-1")["origins"]]
    assert kinds == ["path", "external"]


def test_origin_add_on_collateral_with_no_provenance_is_still_refused(nb):
    write_text(nb.root / "collateral" / "brief.md", "brief\n")
    commit(nb.root, nb.registry, nb.config)

    with pytest.raises(NotebookError, match="has no provenance file"):
        change_origin(nb.root, "Collateral-1", add=EXTERNAL, allowed_schemes=HTTPS)
    assert not provenance_path(nb.root, "Collateral-1").exists()


def test_origin_add_on_an_unknown_label_is_still_refused(nb):
    with pytest.raises(NotebookError, match="Resource-9 has no provenance file"):
        change_origin(nb.root, "Resource-9", add=EXTERNAL, allowed_schemes=HTTPS)


def test_origin_remove_on_a_resource_with_no_provenance_is_still_refused(nb):
    _hand_placed(nb)

    with pytest.raises(NotebookError, match="has no provenance file"):
        change_origin(nb.root, "Resource-1", remove=EXTERNAL, allowed_schemes=HTTPS)


# ---------------------------------------------------------------------------
# ls-files --links: a path origin is the file URI of its path
# ---------------------------------------------------------------------------

def test_ls_links_gives_a_path_origin_the_file_uri_of_its_path(nb):
    nb.add_resource("notes.md", "notes\n")
    source = Path(os.path.abspath(nb.downloads / "notes.md"))

    rows = ls_links(nb.root)

    assert rows[0]["url"] == source.as_uri()


def test_ls_links_json_gives_the_path_origin_as_uri_and_origin(nb):
    nb.add_resource("notes.md", "notes\n")
    source = Path(os.path.abspath(nb.downloads / "notes.md"))

    rows = ls_links(nb.root, as_json=True)

    assert rows[0]["uri"] == source.as_uri()
    assert rows[0]["origins"] == [{"uri": source.as_uri(), "url": source.as_uri()}]


def test_ls_links_percent_encodes_a_path_with_a_space(nb):
    nb.add_resource("my notes.md", "notes\n")
    source = Path(os.path.abspath(nb.downloads / "my notes.md"))

    rows = ls_links(nb.root)

    assert rows[0]["url"] == source.as_uri()
    assert "%20" in rows[0]["url"]
    assert " " not in rows[0]["url"]


def test_ls_links_gives_an_empty_url_for_a_resource_with_no_origin(nb):
    _hand_placed(nb)

    rows = ls_links(nb.root, as_json=True)

    assert rows[0]["url"] == ""
    assert rows[0]["uri"] == ""
    assert rows[0]["origins"] == []


def test_ls_links_keeps_the_primary_external_origin_first_over_a_path_origin(nb):
    nb.add_resource("notes.md", "notes\n")
    change_origin(nb.root, "Resource-1", add=EXTERNAL, add_as_primary=True, allowed_schemes=HTTPS)

    rows = ls_links(nb.root)

    assert rows[0]["url"] == EXTERNAL


# ---------------------------------------------------------------------------
# fsck check 7: a provenance file that cannot be read is its own finding
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("body", ["not json at all", json.dumps({"format": 99, "origins": []})])
def test_an_unreadable_or_wrong_format_provenance_file_is_its_own_finding(nb, body):
    _hand_placed(nb)
    provenance_path(nb.root, "Resource-1").write_text(body, encoding="utf-8")
    path = provenance_path(nb.root, "Resource-1")

    findings = _check7(nb)

    assert [f["text"] for f in findings] == [f"the provenance of Resource-1 at {path} cannot be read"]
    assert findings[0]["fix"] == "repair or remove the file by hand, then ragnart origin <label> --add <uri>"


# ---------------------------------------------------------------------------
# a path origin is cleared by its file URI: --remove and --primary
# ---------------------------------------------------------------------------

def _file_uri(nb, name: str = "notes.md") -> str:
    return Path(os.path.abspath(nb.downloads / name)).as_uri()


def test_remove_by_the_file_uri_drops_a_path_origin(nb):
    nb.add_resource("notes.md", "notes\n")
    change_origin(nb.root, "Resource-1", add=EXTERNAL, allowed_schemes=HTTPS)

    result = change_origin(nb.root, "Resource-1", remove=_file_uri(nb), allowed_schemes=HTTPS)

    assert result == {
        "label": "Resource-1", "outcome": "origin removed", "uri": _file_uri(nb),
        "origins": [EXTERNAL], "primary": EXTERNAL,
    }
    assert [origin["kind"] for origin in _record(nb, "Resource-1")["origins"]] == ["external"]


def test_primary_by_the_file_uri_makes_the_path_origin_first(nb):
    nb.add_resource("notes.md", "notes\n")
    change_origin(nb.root, "Resource-1", add=EXTERNAL, allowed_schemes=HTTPS)

    result = change_origin(nb.root, "Resource-1", primary=_file_uri(nb), allowed_schemes=HTTPS)

    assert result["outcome"] == "now the primary origin"
    assert [origin["kind"] for origin in _record(nb, "Resource-1")["origins"]] == ["path", "external"]


def test_removing_the_last_path_origin_by_its_file_uri_is_refused(nb):
    nb.add_resource("notes.md", "notes\n")

    with pytest.raises(NotebookError, match="is the last origin of Resource-1"):
        change_origin(nb.root, "Resource-1", remove=_file_uri(nb), allowed_schemes=HTTPS)
    assert [origin["kind"] for origin in _record(nb, "Resource-1")["origins"]] == ["path"]


def test_a_file_uri_that_is_not_recorded_is_refused_by_remove(nb):
    nb.add_resource("notes.md", "notes\n")
    change_origin(nb.root, "Resource-1", add=EXTERNAL, allowed_schemes=HTTPS)

    with pytest.raises(NotebookError, match="is not an origin of Resource-1"):
        change_origin(nb.root, "Resource-1", remove=_file_uri(nb, "other.md"), allowed_schemes=HTTPS)


def test_a_gone_source_is_cleared_by_add_primary_then_remove_and_fsck_is_clean(nb):
    nb.add_resource("notes.md", "notes\n")
    os.unlink(os.path.abspath(nb.downloads / "notes.md"))
    assert [f["text"] for f in _check7(nb)] == [
        f"the source {os.path.abspath(nb.downloads / 'notes.md')} of Resource-1 is gone",
    ]

    change_origin(nb.root, "Resource-1", add=EXTERNAL, add_as_primary=True, allowed_schemes=HTTPS)
    change_origin(nb.root, "Resource-1", remove=_file_uri(nb), allowed_schemes=HTTPS)

    assert _check7(nb) == []
