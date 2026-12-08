"""
Tests for the draft provenance helpers (D69): draft_origin, the "draft" origin kind, and write_provenance's overwrite
flag, which is the one exception to "a provenance file is never overwritten" (a promote --replace rewrites its own label).

Placeholders only: ACME-Q2. No registry, configuration or network is involved.
"""

from __future__ import annotations

import json

import pytest

from ragnart.notebook import NotebookError, draft_origin, provenance_path, write_provenance

ADDED_AT = "2026-12-02T10:00:00+00:00"
PROMOTED_AT = "2026-12-02T11:00:00+00:00"


@pytest.fixture
def notebook_root(tmp_path):
    """A notebook folder with .ragnart/provenance/, the state `init` leaves behind."""
    root = tmp_path / "ACME-Q2"
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    return root


def test_draft_origin_records_the_draft_path_hash_and_promotion_time():
    assert draft_origin("drafts/launch-notes.md", "abc123", PROMOTED_AT) == {
        "kind": "draft",
        "path": "drafts/launch-notes.md",
        "hash": "abc123",
        "promoted_at": PROMOTED_AT,
    }


def test_a_draft_provenance_file_has_the_format_one_envelope_with_the_draft_origin(notebook_root):
    origin = draft_origin("drafts/launch-notes.md", "abc123", PROMOTED_AT)

    path = write_provenance(notebook_root, "Collateral-3", "collateral/launch-notes.md", origin, ADDED_AT)

    assert path == provenance_path(notebook_root, "Collateral-3")
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "format": 1,
        "label": "Collateral-3",
        "path": "collateral/launch-notes.md",
        "origins": [origin],
        "origin": origin,
        "added_at": ADDED_AT,
    }


def test_write_provenance_still_refuses_to_overwrite_by_default(notebook_root):
    origin = draft_origin("drafts/launch-notes.md", "abc123", PROMOTED_AT)
    write_provenance(notebook_root, "Collateral-3", "collateral/launch-notes.md", origin, ADDED_AT)

    with pytest.raises(NotebookError, match="labels are never reused"):
        write_provenance(notebook_root, "Collateral-3", "collateral/launch-notes.md", origin, ADDED_AT)


def test_overwrite_rewrites_the_same_label_in_place(notebook_root):
    first = draft_origin("drafts/launch-notes.md", "abc123", PROMOTED_AT)
    write_provenance(notebook_root, "Collateral-3", "collateral/launch-notes.md", first, ADDED_AT)
    second = draft_origin("drafts/launch-notes.md", "def456", "2026-12-02T12:00:00+00:00")

    path = write_provenance(
        notebook_root, "Collateral-3", "collateral/launch-notes.md", second, ADDED_AT, overwrite=True,
    )

    recorded = json.loads(path.read_text(encoding="utf-8"))
    assert recorded["origin"] == second
    assert recorded["origin"]["hash"] == "def456"


def test_overwrite_still_refuses_an_unknown_origin_kind(notebook_root):
    with pytest.raises(ValueError, match="unknown origin kind"):
        write_provenance(notebook_root, "Collateral-3", "collateral/x.md", {"kind": "hand"}, ADDED_AT, overwrite=True)


def test_the_draft_kind_is_an_accepted_origin_kind(notebook_root):
    path = write_provenance(
        notebook_root, "Collateral-1", "collateral/x.md", draft_origin("drafts/x.md", "h", PROMOTED_AT), ADDED_AT,
    )
    assert path.exists()
