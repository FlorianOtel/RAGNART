"""
Tests for ragnart/notebook.py promote (D69): a draft under drafts/ becomes a collateral snapshot with its ragnart_label
front matter and a draft provenance, and only that file is committed through the format check.

Every branch and refusal is covered: the draft path checks, the --as name checks, the first promote, a promote again (a
one-off copy: refused without --replace, the same label with it, another name is an independent file, a renamed draft
replaces by name), the existing-collateral refusal and --replace, the format-check refusal with its rollback (a new
file removed, a replace restored), the undo of a failed, pending or raising commit (a definitive failure restores the index; an ambiguous one keeps it agreeing with the registry, and the next commit converges), the commit lock
(exit 75, nothing written), the single-path commit, and the draft left untouched. The registry is a FakeRegistry; no
live registry or configuration file is involved. Placeholders only: the notebook is ACME-Q2, the page is zorblax.
"""

from __future__ import annotations

import hashlib
import json
import multiprocessing
import os
import time
from datetime import datetime, timezone

import httpx
import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart.endpoint_client import RegistryError
from ragnart.hashing import hash_file
from ragnart.lock import ENV_HOLDERS, EXIT_LOCK_HELD
from ragnart.notebook import (
    NotebookError,
    _orphan_label,
    acquire_commit_lock,
    collateral_show,
    commit,
    draft_origin,
    promote,
    provenance_path,
    read_index,
    with_front_matter_label,
    write_index,
    write_provenance,
)

URL = "https://example.org/zorblax/zorblax-tide-tables"
# The link target a copy takes: its local file, from collateral/ (D78). The page URL is only provenance.
LOCAL = "../resources/a.md"
DRAFT = f"# Launch notes\n\nTides per [Resource-1]({LOCAL}).\n"
BARE_DRAFT = "# Launch notes\n\nTides per Resource-1.\n"
DRAFT_PATH = "drafts/launch-notes.md"
COLLATERAL_PATH = "collateral/launch-notes.md"


def _holder_child(project_root: str, ready) -> None:
    """Child process body: take the notebook's commit lock, announce it, and keep holding it until terminated."""
    acquire_commit_lock(project_root)
    ready.set()
    time.sleep(60)


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.add_resource("a.md", "alpha\n", page_url=URL)
    return notebook


def _draft(nb: Notebook, text: str = DRAFT, name: str = "launch-notes.md"):
    """Write a draft, and pin its mtime so a later check that it was not touched is exact."""
    path = write_text(nb.root / "drafts" / name, text)
    os.utime(path, (1_700_000_000, 1_700_000_000))
    return path


def _promote(nb: Notebook, draft=None, **kwargs):
    target = draft if draft is not None else nb.root / DRAFT_PATH
    return promote(nb.root, str(target), nb.registry, nb.config, **kwargs)


def _item(nb: Notebook, path: str) -> dict | None:
    return next((item for item in read_index(nb.root)["items"] if item["path"] == path), None)


def _provenance(nb: Notebook, label: str) -> dict:
    return json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))


def _md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


# ---------------------------------------------------------------------------
# the first promote
# ---------------------------------------------------------------------------

def test_first_promote_writes_a_labelled_snapshot_and_commits_that_one_file(nb):
    draft = _draft(nb)
    draft_bytes = draft.read_bytes()
    draft_mtime = os.stat(draft).st_mtime_ns
    upserts_before = len(nb.registry.upserts)

    result = _promote(nb)

    assert result["action"] == "promoted"
    assert result["kept"] is True
    assert result["draft"] == DRAFT_PATH
    assert result["path"] == COLLATERAL_PATH
    assert result["label"] == "Collateral-1"
    assert result["commit"]["counts"]["indexed"] == 1
    assert result["commit"]["counts"]["unchanged"] == 0

    snapshot = (nb.root / COLLATERAL_PATH).read_text(encoding="utf-8")
    assert snapshot == with_front_matter_label(DRAFT, "Collateral-1")
    assert snapshot.startswith("---\nragnart_label: Collateral-1\n---\n")

    # The draft is only read: its bytes and mtime are the same as before.
    assert draft.read_bytes() == draft_bytes
    assert os.stat(draft).st_mtime_ns == draft_mtime

    # Only the snapshot was submitted: the resource already held was not sent again.
    item = _item(nb, COLLATERAL_PATH)
    assert nb.registry.upserts[upserts_before:] == [item["key"]]
    assert item["label"] == "Collateral-1"
    assert item["outcome"] == "indexed"
    assert item["content_hash"] == hash_file(str(nb.root / COLLATERAL_PATH))[1]


def test_first_promote_records_the_draft_origin_in_the_provenance(nb):
    draft_bytes = _draft(nb).read_bytes()

    result = _promote(nb)

    provenance = _provenance(nb, "Collateral-1")
    assert provenance["format"] == 1
    assert provenance["label"] == "Collateral-1"
    assert provenance["path"] == COLLATERAL_PATH
    assert provenance["added_at"] == provenance["origin"]["promoted_at"]
    assert provenance["origin"] == draft_origin(DRAFT_PATH, _md5(draft_bytes), provenance["origin"]["promoted_at"])
    assert provenance["origin"]["hash"] == _md5(draft_bytes)
    assert result["label"] == "Collateral-1"


def test_first_promote_commits_only_its_own_file_and_leaves_other_pending_collateral_pending(nb):
    _draft(nb)
    write_text(nb.root / "collateral" / "other.md", "not yet committed\n")

    _promote(nb)

    assert _item(nb, "collateral/other.md") is None
    assert _item(nb, COLLATERAL_PATH)["outcome"] == "indexed"


def test_a_draft_without_front_matter_gets_a_new_front_matter_block(nb):
    _draft(nb, text="Plain start.\n")

    _promote(nb)

    assert (nb.root / COLLATERAL_PATH).read_text(encoding="utf-8") == (
        "---\nragnart_label: Collateral-1\n---\nPlain start.\n"
    )


def test_a_draft_with_front_matter_keeps_it_and_gets_the_label_line(nb):
    _draft(nb, text="---\ntitle: Launch\n---\nBody [Resource-1](" + LOCAL + ").\n")

    _promote(nb)

    assert (nb.root / COLLATERAL_PATH).read_text(encoding="utf-8") == (
        "---\ntitle: Launch\nragnart_label: Collateral-1\n---\nBody [Resource-1](" + LOCAL + ").\n"
    )


def test_as_names_the_collateral_file_and_is_used_as_given(nb):
    _draft(nb)

    result = _promote(nb, as_name="zorblax-summary.md")

    assert result["path"] == "collateral/zorblax-summary.md"
    assert (nb.root / "collateral" / "zorblax-summary.md").is_file()
    assert not (nb.root / COLLATERAL_PATH).exists()


def test_a_draft_in_a_subfolder_of_drafts_is_a_draft(nb):
    _draft(nb, name="weekly/launch-notes.md")

    result = _promote(nb, draft=nb.root / "drafts" / "weekly" / "launch-notes.md")

    assert result["draft"] == "drafts/weekly/launch-notes.md"
    assert result["path"] == COLLATERAL_PATH


def test_a_relative_draft_path_is_taken_from_the_working_directory(nb, monkeypatch):
    _draft(nb)
    monkeypatch.chdir(nb.root)

    result = promote(nb.root, "drafts/launch-notes.md", nb.registry, nb.config)

    assert result["draft"] == DRAFT_PATH


# ---------------------------------------------------------------------------
# promote again: a one-off copy, so an update is a promote onto the file's name with --replace
# ---------------------------------------------------------------------------

def test_promoting_the_same_draft_again_without_replace_is_refused_and_changes_nothing(nb):
    _draft(nb)
    _promote(nb)
    target_bytes = (nb.root / COLLATERAL_PATH).read_bytes()
    provenance_bytes = provenance_path(nb.root, "Collateral-1").read_bytes()

    with pytest.raises(NotebookError) as refused:
        _promote(nb)

    assert str(refused.value) == "collateral/launch-notes.md already exists; use --replace to overwrite it"
    assert (nb.root / COLLATERAL_PATH).read_bytes() == target_bytes
    assert provenance_path(nb.root, "Collateral-1").read_bytes() == provenance_bytes


def test_replace_from_the_same_draft_rewrites_the_file_under_its_label(nb):
    draft = _draft(nb)
    first = _promote(nb)
    validated_first = _item(nb, COLLATERAL_PATH)["validated_at"]
    provenance_first = _provenance(nb, "Collateral-1")
    draft.write_bytes((DRAFT + "\nA new line about the pass.\n").encode("utf-8"))
    new_draft_bytes = draft.read_bytes()

    second = _promote(nb, replace=True)

    assert first["action"] == "promoted"
    assert first["replaced"] is False
    assert second["action"] == "promoted"
    assert second["replaced"] is True
    assert second["path"] == COLLATERAL_PATH
    assert second["label"] == "Collateral-1"
    assert second["kept"] is True
    assert (nb.root / COLLATERAL_PATH).read_text(encoding="utf-8") == with_front_matter_label(
        DRAFT + "\nA new line about the pass.\n", "Collateral-1",
    )
    item = _item(nb, COLLATERAL_PATH)
    assert item["label"] == "Collateral-1"
    assert item["validated_at"] != validated_first
    provenance = _provenance(nb, "Collateral-1")
    assert provenance["origin"]["hash"] == _md5(new_draft_bytes)
    assert provenance["origin"]["promoted_at"] != provenance_first["origin"]["promoted_at"]
    # One collateral item, and the label counter did not move.
    assert [i["path"] for i in read_index(nb.root)["items"] if i["path"].startswith("collateral/")] == [COLLATERAL_PATH]
    assert read_index(nb.root)["next"]["Collateral"] == 2


def test_replace_with_unchanged_bytes_submits_nothing_and_refreshes_validated_at(nb):
    _draft(nb)
    _promote(nb)
    index = read_index(nb.root)
    next(i for i in index["items"] if i["path"] == COLLATERAL_PATH)["validated_at"] = "2000-01-01T00:00:00+00:00"
    write_index(nb.root, index)
    assert collateral_show(nb.root)["items"][0]["stale"] is True
    snapshot_bytes = (nb.root / COLLATERAL_PATH).read_bytes()

    result = _promote(nb, replace=True)

    assert result["replaced"] is True
    assert result["kept"] is True
    assert result["commit"]["counts"]["unchanged"] == 1
    assert result["commit"]["files"] == []
    assert (nb.root / COLLATERAL_PATH).read_bytes() == snapshot_bytes
    validated = datetime.fromisoformat(_item(nb, COLLATERAL_PATH)["validated_at"])
    assert validated > datetime(2020, 1, 1, tzinfo=timezone.utc)
    assert collateral_show(nb.root)["items"][0]["stale"] is False


def test_the_same_draft_under_another_name_is_a_second_independent_collateral_file(nb):
    _draft(nb)
    _promote(nb)
    first_bytes = (nb.root / COLLATERAL_PATH).read_bytes()

    result = _promote(nb, as_name="other.md")

    assert result["replaced"] is False
    assert result["path"] == "collateral/other.md"
    assert result["label"] == "Collateral-2"
    assert (nb.root / COLLATERAL_PATH).read_bytes() == first_bytes
    assert _item(nb, COLLATERAL_PATH)["label"] == "Collateral-1"
    assert _item(nb, "collateral/other.md")["label"] == "Collateral-2"


def test_a_renamed_draft_replaces_its_collateral_by_name_and_keeps_the_label(nb):
    draft = _draft(nb)
    _promote(nb)
    renamed = draft.with_name("launch-debrief.md")
    draft.rename(renamed)

    result = _promote(nb, draft=renamed, as_name="launch-notes.md", replace=True)

    assert result["replaced"] is True
    assert result["path"] == COLLATERAL_PATH
    assert result["label"] == "Collateral-1"
    assert _provenance(nb, "Collateral-1")["origin"]["path"] == "drafts/launch-debrief.md"
    assert sorted(p.name for p in (nb.root / ".ragnart" / "provenance").glob("Collateral-*.json")) == ["Collateral-1.json"]


def test_a_renamed_draft_promoted_under_its_new_name_leaves_the_earlier_collateral_alone(nb):
    draft = _draft(nb)
    _promote(nb)
    first_bytes = (nb.root / COLLATERAL_PATH).read_bytes()
    renamed = draft.with_name("launch-debrief.md")
    draft.rename(renamed)

    result = _promote(nb, draft=renamed)

    assert result["path"] == "collateral/launch-debrief.md"
    assert result["label"] == "Collateral-2"
    assert (nb.root / COLLATERAL_PATH).read_bytes() == first_bytes
    assert _item(nb, COLLATERAL_PATH)["outcome"] == "indexed"


def test_replace_of_a_file_whose_promote_record_cannot_be_kept_is_refused(nb):
    _draft(nb)
    _promote(nb)
    index = read_index(nb.root)
    index["items"] = [item for item in index["items"] if item["path"] != COLLATERAL_PATH]
    write_index(nb.root, index)
    target_bytes = (nb.root / COLLATERAL_PATH).read_bytes()

    with pytest.raises(NotebookError, match="collateral/launch-notes.md cannot be replaced: .*below the label counter"):
        _promote(nb, replace=True)
    assert (nb.root / COLLATERAL_PATH).read_bytes() == target_bytes


# ---------------------------------------------------------------------------
# refusals of the draft and the name
# ---------------------------------------------------------------------------

def test_a_path_that_is_not_under_drafts_is_refused(nb):
    target = write_text(nb.root / "collateral" / "x.md", "text\n")
    with pytest.raises(NotebookError) as refused:
        promote(nb.root, str(target), nb.registry, nb.config)
    assert str(refused.value) == f"{target} is not under drafts/"


def test_a_resource_is_not_a_draft(nb):
    with pytest.raises(NotebookError, match="is not under drafts/"):
        promote(nb.root, str(nb.root / "resources" / "a.md"), nb.registry, nb.config)


def test_a_missing_draft_is_refused(nb):
    missing = nb.root / "drafts" / "nope.md"
    with pytest.raises(NotebookError) as refused:
        promote(nb.root, str(missing), nb.registry, nb.config)
    assert str(refused.value) == f"{missing} does not exist"
    assert not (nb.root / "collateral" / "nope.md").exists()


def test_a_folder_under_drafts_is_not_a_draft_file(nb):
    (nb.root / "drafts" / "sub").mkdir(parents=True)
    with pytest.raises(NotebookError, match="is not a file"):
        promote(nb.root, str(nb.root / "drafts" / "sub"), nb.registry, nb.config)


# A pdf is not text: its bytes include NUL and non-UTF-8 bytes, and a bare label and a bold Coverage line that the
# format check would refuse in Markdown. Promoted as it is, none of that is read.
PDF_BYTES = b"%PDF-1.4\n\x00\xff\xfe Resource-1 **Coverage:** Resource-1\n\x89PNG-like \xc3\x28\n"
PDF_PATH = "drafts/brief.pdf"
PDF_COLLATERAL = "collateral/brief.pdf"


def _binary_draft(nb: Notebook, name: str = "brief.pdf", data: bytes = PDF_BYTES):
    """Write a non-Markdown draft with these exact bytes, and pin its mtime."""
    path = nb.root / "drafts" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    os.utime(path, (1_700_000_000, 1_700_000_000))
    return path


def test_a_pdf_draft_is_promoted_byte_for_byte_with_no_front_matter(nb):
    draft = _binary_draft(nb)
    draft_mtime = os.stat(draft).st_mtime_ns

    result = _promote(nb, draft=draft)

    assert result["kept"] is True
    assert result["label"] == "Collateral-1"
    assert result["path"] == PDF_COLLATERAL
    target = nb.root / PDF_COLLATERAL
    assert target.read_bytes() == PDF_BYTES
    assert b"ragnart_label" not in target.read_bytes()
    # The draft is only read.
    assert draft.read_bytes() == PDF_BYTES
    assert os.stat(draft).st_mtime_ns == draft_mtime


def test_a_non_markdown_promote_keeps_its_label_in_the_provenance_and_the_index_only(nb):
    draft = _binary_draft(nb)

    _promote(nb, draft=draft)

    provenance = _provenance(nb, "Collateral-1")
    assert provenance["label"] == "Collateral-1"
    assert provenance["path"] == PDF_COLLATERAL
    assert provenance["origin"] == draft_origin(PDF_PATH, _md5(PDF_BYTES), provenance["origin"]["promoted_at"])
    item = _item(nb, PDF_COLLATERAL)
    assert item["label"] == "Collateral-1"
    assert item["outcome"] == "indexed"
    assert item["content_hash"] == hash_file(str(nb.root / PDF_COLLATERAL))[1]
    # Not Markdown: no cited labels are recorded, so the key is absent (the "not tracked" sentinel).
    assert "cited" not in item


def test_a_text_draft_that_is_not_markdown_is_promoted_without_the_format_check(nb):
    # A .txt draft with a bare label and a bold Coverage line is not Markdown: no format check refuses it.
    text = b"Tides per Resource-1.\n**Coverage:** Resource-1\n"
    draft = _binary_draft(nb, name="notes.txt", data=text)

    result = _promote(nb, draft=draft)

    assert result["kept"] is True
    assert result["commit"]["format_refused"] == []
    assert (nb.root / "collateral" / "notes.txt").read_bytes() == text
    assert "cited" not in _item(nb, "collateral/notes.txt")


@pytest.mark.parametrize("name", ["data.bin", "table.jsonl", "page.htm"])
def test_a_draft_of_a_type_the_registry_does_not_take_is_refused(nb, name):
    _binary_draft(nb, name=name)
    with pytest.raises(NotebookError, match="the registry does not take"):
        promote(nb.root, str(nb.root / "drafts" / name), nb.registry, nb.config)
    assert not (nb.root / "collateral" / name).exists()


def test_a_url_draft_is_refused_with_the_snapshot_message(nb):
    _binary_draft(nb, name="remote.url", data=b"[InternetShortcut]\nURL=https://example.org/x.pdf\n")
    with pytest.raises(NotebookError, match="is a .url draft: it is not promoted directly"):
        promote(nb.root, str(nb.root / "drafts" / "remote.url"), nb.registry, nb.config)
    assert not (nb.root / "collateral" / "remote.url").exists()


def test_a_supported_type_list_is_the_registry_list_and_excludes_url(nb):
    from ragnart.ingest import _URL_TARGET_TYPES
    from ragnart.schema import URL_TARGET_TYPES

    assert _URL_TARGET_TYPES is URL_TARGET_TYPES
    assert {"pdf", "docx", "pptx", "xlsx", "png", "txt", "html", "ipynb"} <= URL_TARGET_TYPES
    assert "url" not in URL_TARGET_TYPES


@pytest.mark.parametrize("as_name", ["x.md", "x.pdf.md", "x"])
def test_as_must_keep_the_suffix_of_a_non_markdown_draft(nb, as_name):
    _binary_draft(nb, name="brief.docx", data=b"PK\x03\x04 docx bytes")
    with pytest.raises(NotebookError, match="must keep the draft's suffix"):
        promote(nb.root, str(nb.root / "drafts" / "brief.docx"), nb.registry, nb.config, as_name=as_name)
    assert not (nb.root / "collateral").exists() or not any((nb.root / "collateral").iterdir())


def test_as_keeping_the_suffix_of_a_non_markdown_draft_is_used_as_given(nb):
    _binary_draft(nb, name="brief.docx", data=b"PK\x03\x04 docx bytes")
    result = promote(nb.root, str(nb.root / "drafts" / "brief.docx"), nb.registry, nb.config, as_name="summary.docx")
    assert result["path"] == "collateral/summary.docx"
    assert (nb.root / "collateral" / "summary.docx").read_bytes() == b"PK\x03\x04 docx bytes"


def test_replace_of_a_non_markdown_collateral_keeps_its_label_and_takes_the_new_bytes(nb):
    draft = _binary_draft(nb)
    _promote(nb, draft=draft)
    new_bytes = PDF_BYTES + b"\nrevised\n"
    _binary_draft(nb, data=new_bytes)

    with pytest.raises(NotebookError, match="already exists"):
        _promote(nb, draft=draft)
    result = _promote(nb, draft=draft, replace=True)

    assert result["replaced"] is True
    assert result["label"] == "Collateral-1"
    assert (nb.root / PDF_COLLATERAL).read_bytes() == new_bytes
    assert _item(nb, PDF_COLLATERAL)["label"] == "Collateral-1"
    assert _provenance(nb, "Collateral-1")["origin"]["hash"] == _md5(new_bytes)


@pytest.mark.parametrize("as_name", ["sub/x.md", "..", ".", "a\\b.md"])
def test_an_as_name_that_is_a_path_is_refused(nb, as_name):
    _draft(nb)
    with pytest.raises(NotebookError, match="--as must be a file name in collateral/, not a path"):
        _promote(nb, as_name=as_name)
    assert not (nb.root / "collateral").joinpath("launch-notes.md").exists()


def test_an_as_name_that_is_not_markdown_is_refused(nb):
    _draft(nb)
    with pytest.raises(NotebookError, match=r"--as must name a Markdown file"):
        _promote(nb, as_name="summary.txt")


def test_a_draft_path_outside_the_notebook_is_refused(nb, tmp_path):
    outside = write_text(tmp_path / "elsewhere" / "drafts" / "x.md", "text\n")
    with pytest.raises(NotebookError, match="is not under drafts/"):
        promote(nb.root, str(outside), nb.registry, nb.config)


# ---------------------------------------------------------------------------
# existing collateral: refused without --replace, replaced with it
# ---------------------------------------------------------------------------

def test_existing_collateral_is_refused_without_replace(nb):
    nb.write_collateral("launch-notes.md", "hand-written summary\n")
    _draft(nb)
    target_bytes = (nb.root / COLLATERAL_PATH).read_bytes()
    index_before = read_index(nb.root)

    with pytest.raises(NotebookError) as refused:
        _promote(nb)

    assert str(refused.value) == (
        "collateral/launch-notes.md already exists; use --replace to overwrite it"
    )
    assert (nb.root / COLLATERAL_PATH).read_bytes() == target_bytes
    assert read_index(nb.root) == index_before
    assert not provenance_path(nb.root, "Collateral-2").exists()


def test_an_unindexed_file_at_the_target_is_refused_without_replace(nb):
    write_text(nb.root / COLLATERAL_PATH, "not committed yet\n")
    _draft(nb)

    with pytest.raises(NotebookError, match="collateral/launch-notes.md already exists; use --replace"):
        _promote(nb)
    assert (nb.root / COLLATERAL_PATH).read_text(encoding="utf-8") == "not committed yet\n"


def test_replace_overwrites_an_indexed_collateral_file_and_keeps_its_label(nb):
    nb.write_collateral("launch-notes.md", "hand-written summary\n")
    _draft(nb)

    result = _promote(nb, replace=True)

    assert result["action"] == "promoted"
    assert result["replaced"] is True
    assert result["label"] == "Collateral-1"
    assert result["kept"] is True
    assert (nb.root / COLLATERAL_PATH).read_text(encoding="utf-8") == with_front_matter_label(DRAFT, "Collateral-1")
    assert _item(nb, COLLATERAL_PATH)["outcome"] == "indexed"
    assert _provenance(nb, "Collateral-1")["origin"]["kind"] == "draft"


def test_replace_of_an_unindexed_file_takes_the_next_label(nb):
    write_text(nb.root / COLLATERAL_PATH, "not committed yet\n")
    _draft(nb)

    result = _promote(nb, replace=True)

    assert result["label"] == "Collateral-1"
    assert _item(nb, COLLATERAL_PATH)["label"] == "Collateral-1"


def test_replace_that_is_refused_by_the_format_check_restores_the_previous_file(nb):
    nb.write_collateral("launch-notes.md", "hand-written summary\n")
    _draft(nb, text=BARE_DRAFT)
    target_bytes = (nb.root / COLLATERAL_PATH).read_bytes()

    result = _promote(nb, replace=True)

    assert result["kept"] is False
    assert (nb.root / COLLATERAL_PATH).read_bytes() == target_bytes
    assert not provenance_path(nb.root, "Collateral-1").exists()
    assert _item(nb, COLLATERAL_PATH)["outcome"] == "indexed"


def test_a_folder_at_the_target_is_refused(nb):
    (nb.root / COLLATERAL_PATH).mkdir(parents=True)
    _draft(nb)
    with pytest.raises(NotebookError, match="is a folder; nothing was promoted"):
        _promote(nb)


# ---------------------------------------------------------------------------
# the format check: a refusal leaves nothing behind
# ---------------------------------------------------------------------------

def test_a_first_promote_refused_by_the_format_check_leaves_no_snapshot_and_takes_no_label(nb):
    _draft(nb, text=BARE_DRAFT)
    draft_bytes = (nb.root / DRAFT_PATH).read_bytes()

    result = _promote(nb)

    assert result["kept"] is False
    assert result["commit"]["counts"]["format_refused"] == 1
    assert result["commit"]["format_refused"][0]["path"] == COLLATERAL_PATH
    assert not (nb.root / COLLATERAL_PATH).exists()
    assert not provenance_path(nb.root, "Collateral-1").exists()
    assert _item(nb, COLLATERAL_PATH) is None
    assert read_index(nb.root)["next"]["Collateral"] == 1
    assert (nb.root / DRAFT_PATH).read_bytes() == draft_bytes


def test_a_replace_from_the_same_draft_refused_by_the_format_check_restores_the_previous_snapshot_and_provenance(nb):
    draft = _draft(nb)
    _promote(nb)
    target_bytes = (nb.root / COLLATERAL_PATH).read_bytes()
    provenance_bytes = provenance_path(nb.root, "Collateral-1").read_bytes()
    item_before = _item(nb, COLLATERAL_PATH)
    draft.write_bytes(BARE_DRAFT.encode("utf-8"))

    result = _promote(nb, replace=True)

    assert result["replaced"] is True
    assert result["kept"] is False
    assert result["commit"]["counts"]["format_refused"] == 1
    assert (nb.root / COLLATERAL_PATH).read_bytes() == target_bytes
    assert provenance_path(nb.root, "Collateral-1").read_bytes() == provenance_bytes
    assert _item(nb, COLLATERAL_PATH) == item_before


# ---------------------------------------------------------------------------
# the commit lock, and the registry's refusal of the record
# ---------------------------------------------------------------------------

def test_promote_that_finds_the_commit_lock_held_exits_75_and_writes_nothing(nb, capsys):
    _draft(nb)
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    child = ctx.Process(target=_holder_child, args=(str(nb.root), ready))
    child.start()
    try:
        assert ready.wait(timeout=10), "holder child did not take the commit lock in time"
        with pytest.raises(SystemExit) as held:
            _promote(nb)
    finally:
        child.terminate()
        child.join(timeout=10)

    assert held.value.code == EXIT_LOCK_HELD
    assert "another writer holds the ingestion lock" in capsys.readouterr().err
    assert not (nb.root / COLLATERAL_PATH).exists()
    assert not provenance_path(nb.root, "Collateral-1").exists()
    assert (nb.root / DRAFT_PATH).read_bytes() == DRAFT.encode("utf-8")


def test_the_lock_is_released_after_a_promote(nb, monkeypatch):
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    _draft(nb)
    _promote(nb)

    fd = acquire_commit_lock(nb.root)

    assert isinstance(fd, int)
    os.close(fd)


def test_a_registry_that_refuses_the_record_leaves_nothing_behind(nb, monkeypatch):
    _draft(nb)
    monkeypatch.setattr(
        nb.registry, "publish_project",
        lambda *args, **kwargs: {"refused": True, "reason": "the name is held by another project"},
    )

    with pytest.raises(NotebookError, match="the registry refused the record"):
        _promote(nb)

    assert not (nb.root / COLLATERAL_PATH).exists()
    assert not provenance_path(nb.root, "Collateral-1").exists()


def test_promote_refuses_a_notebook_without_a_marker(nb, tmp_path):
    _draft(nb)
    bare = tmp_path / "not-a-notebook"
    (bare / "drafts").mkdir(parents=True)
    write_text(bare / "drafts" / "x.md", "text\n")
    with pytest.raises(NotebookError, match="promote needs a notebook"):
        promote(bare, str(bare / "drafts" / "x.md"), nb.registry, nb.config)


# ---------------------------------------------------------------------------
# An interrupted promote: the snapshot and its provenance are on disk, the commit never ran (D69 review round 1)
# ---------------------------------------------------------------------------

def _write_orphan_state(nb: Notebook, label: str = "Collateral-1", text: str = DRAFT) -> None:
    """
    Leave the state a kill between promote's snapshot and its commit leaves on disk: the snapshot (its ragnart_label
    front matter) and its draft provenance, written directly. The index is not touched and no commit runs. No rollback
    runs either, since a killed process cannot run one.
    """
    promoted_at = "2026-12-01T10:00:00+00:00"
    write_text(nb.root / COLLATERAL_PATH, with_front_matter_label(text, label))
    write_provenance(
        nb.root, label, COLLATERAL_PATH, draft_origin(DRAFT_PATH, _md5(text.encode("utf-8")), promoted_at), promoted_at,
    )


def test_a_plain_commit_after_a_crashed_promote_indexes_the_orphan_under_its_provenance_label(nb):
    _draft(nb)
    _write_orphan_state(nb)
    assert (nb.root / COLLATERAL_PATH).exists()
    assert _item(nb, COLLATERAL_PATH) is None
    assert _provenance(nb, "Collateral-1")["path"] == COLLATERAL_PATH

    result = commit(nb.root, nb.registry, nb.config)

    assert result["format_refused"] == []
    item = _item(nb, COLLATERAL_PATH)
    assert item["label"] == "Collateral-1"
    assert item["outcome"] == "indexed"
    assert read_index(nb.root)["next"]["Collateral"] == 2
    assert _provenance(nb, "Collateral-1")["origin"]["kind"] == "draft"

    again = _promote(nb, replace=True)

    assert again["replaced"] is True
    assert again["label"] == "Collateral-1"
    assert _item(nb, COLLATERAL_PATH)["label"] == "Collateral-1"
    assert _provenance(nb, "Collateral-1")["path"] == COLLATERAL_PATH
    assert sorted(p.name for p in (nb.root / ".ragnart" / "provenance").glob("Collateral-*.json")) == ["Collateral-1.json"]


def test_a_plain_commit_refuses_an_orphan_whose_label_another_item_already_uses(nb):
    _draft(nb)
    _write_orphan_state(nb)
    # Another hand-written collateral file is committed first and takes Collateral-1, so the orphan's label is in use.
    write_text(nb.root / "collateral" / "other.md", f"Tides per [Resource-1]({LOCAL}).\n")
    commit(nb.root, nb.registry, nb.config, only={"collateral/other.md"})
    assert _item(nb, "collateral/other.md")["label"] == "Collateral-1"

    result = commit(nb.root, nb.registry, nb.config)

    rows = {row["path"]: row for row in result["files"]}
    assert rows[COLLATERAL_PATH]["outcome"] == "refused"
    assert rows[COLLATERAL_PATH]["label"] is None
    assert "Collateral-1" in rows[COLLATERAL_PATH]["reason"]
    assert _item(nb, COLLATERAL_PATH) is None
    assert _item(nb, "collateral/other.md")["label"] == "Collateral-1"


def test_the_commit_result_rows_are_in_label_order_with_the_orphan_refusals_last(nb):
    _draft(nb)
    _write_orphan_state(nb)
    write_text(nb.root / "collateral" / "other.md", f"Tides per [Resource-1]({LOCAL}).\n")
    commit(nb.root, nb.registry, nb.config, only={"collateral/other.md"})
    write_text(nb.root / "resources" / "b.md", "beta\n")

    result = commit(nb.root, nb.registry, nb.config)

    # The labelled submission comes first; the orphan refusal (no label) comes last, though its path sorts before it.
    assert [(row["label"], row["path"]) for row in result["files"]] == [
        ("Resource-2", "resources/b.md"),
        (None, COLLATERAL_PATH),
    ]


def test_an_orphan_whose_label_is_below_the_counter_is_refused(nb):
    _draft(nb)
    _write_orphan_state(nb)
    provenance = _provenance(nb, "Collateral-1")
    assert provenance["path"] == COLLATERAL_PATH

    index = read_index(nb.root)
    index["next"]["Collateral"] = 1
    assert _orphan_label(index, nb.root, COLLATERAL_PATH) == ("Collateral-1", None)

    index["next"]["Collateral"] = 2
    label, reason = _orphan_label(index, nb.root, COLLATERAL_PATH)
    assert label is None
    assert "Collateral-1" in reason
    assert "below the label counter" in reason
    assert "nothing was added" in reason


def test_replace_before_the_commit_after_a_crashed_promote_keeps_the_promote_record_label(nb):
    draft = _draft(nb)
    _write_orphan_state(nb)
    assert _item(nb, COLLATERAL_PATH) is None
    draft.write_bytes((DRAFT + "\nAfter the crash.\n").encode("utf-8"))

    result = _promote(nb, replace=True)

    assert result["replaced"] is True
    assert result["label"] == "Collateral-1"
    assert result["kept"] is True
    assert _item(nb, COLLATERAL_PATH)["label"] == "Collateral-1"
    assert read_index(nb.root)["next"]["Collateral"] == 2
    assert sorted(p.name for p in (nb.root / ".ragnart" / "provenance").glob("Collateral-*.json")) == ["Collateral-1.json"]


# ---------------------------------------------------------------------------
# A promote whose one-file commit does not make the file collateral is rolled back in full (the snapshot, its
# provenance and the index are restored, whether the row is failed or pending, or the commit raises in this process)
# ---------------------------------------------------------------------------

INDEX_FILE = ".ragnart/index.json"
CHANGED_TEXT = DRAFT + "\nA change the registry does not take.\n"


def _fault(nb: Notebook, monkeypatch, kind: str) -> None:
    """
    Make the one-file commit of a promote fail in one of three ways. `failed`: the upload is refused as a request
    (RegistryError), so the row is failed and the registry holds nothing new. `pending`: the upload reaches the registry and
    completes there, but the wait times out, so the row stays pending. `raises`: the upload reaches the registry and
    completes there, but a transport error escapes into this process before the answer is read.
    """
    upsert = nb.registry.upsert_bytes
    wait = nb.registry.wait

    if kind == "failed":
        def failing_upsert(*_args, **_kwargs):
            raise RegistryError(422, "the registry does not take this file type")

        monkeypatch.setattr(nb.registry, "upsert_bytes", failing_upsert)
    elif kind == "pending":
        def late_wait(request_id, *args, **kwargs):
            wait(request_id, *args, **kwargs)
            raise TimeoutError("the registry did not finish within 90 seconds")

        monkeypatch.setattr(nb.registry, "wait", late_wait)
    else:
        def lost_answer(path, key, file_type, *args, **kwargs):
            answer = upsert(path, key, file_type, *args, **kwargs)
            wait(answer["request_id"])
            raise httpx.TransportError("connection reset by peer")

        monkeypatch.setattr(nb.registry, "upsert_bytes", lost_answer)


def _held_key(nb: Notebook, rel: str) -> str | None:
    """The registry key the fake registry holds for the notebook file at `rel`, or None."""
    return next((key for key in nb.registry.held if key.endswith("/" + rel)), None)


def _run_faulted_promote(nb: Notebook, fault: str, **kwargs) -> dict | None:
    """Run a promote whose commit is faulted: returns its result, or None when it raises (the transport error)."""
    if fault == "raises":
        with pytest.raises(httpx.TransportError, match="connection reset"):
            _promote(nb, **kwargs)
        return None
    return _promote(nb, **kwargs)


@pytest.mark.parametrize("fault", ["failed", "pending", "raises"])
def test_a_new_file_promote_whose_commit_does_not_make_it_collateral_removes_the_file(nb, monkeypatch, fault):
    _draft(nb)
    index_before = (nb.root / INDEX_FILE).read_bytes()
    _fault(nb, monkeypatch, fault)

    result = _run_faulted_promote(nb, fault)

    if result is not None:
        assert result["kept"] is False
        [row] = [row for row in result["commit"]["files"] if row["path"] == COLLATERAL_PATH]
        assert row["outcome"] == fault
    assert not (nb.root / COLLATERAL_PATH).exists()
    assert not provenance_path(nb.root, "Collateral-1").exists()
    if fault == "failed":
        # Definitive: the registry holds nothing new, so the index is exactly as it was.
        assert (nb.root / INDEX_FILE).read_bytes() == index_before
        assert _item(nb, COLLATERAL_PATH) is None
    else:
        # Ambiguous: the registry may hold the key, so the index keeps the pending item, and it agrees with the registry.
        item = _item(nb, COLLATERAL_PATH)
        assert item["outcome"] == "pending"
        assert item["label"] == "Collateral-1"
        assert _held_key(nb, COLLATERAL_PATH) == item["key"]
        assert read_index(nb.root)["next"]["Collateral"] == 2


@pytest.mark.parametrize("fault", ["failed", "pending", "raises"])
def test_a_replace_whose_commit_does_not_make_it_collateral_restores_the_previous_bytes_and_provenance(nb, monkeypatch, fault):
    draft = _draft(nb)
    _promote(nb)
    target_before = (nb.root / COLLATERAL_PATH).read_bytes()
    provenance_before = provenance_path(nb.root, "Collateral-1").read_bytes()
    index_before = (nb.root / INDEX_FILE).read_bytes()
    item_before = _item(nb, COLLATERAL_PATH)
    draft.write_bytes(CHANGED_TEXT.encode("utf-8"))
    _fault(nb, monkeypatch, fault)

    result = _run_faulted_promote(nb, fault, replace=True)

    if result is not None:
        assert result["kept"] is False
        [row] = [row for row in result["commit"]["files"] if row["path"] == COLLATERAL_PATH]
        assert row["outcome"] == fault
    assert (nb.root / COLLATERAL_PATH).read_bytes() == target_before
    assert provenance_path(nb.root, "Collateral-1").read_bytes() == provenance_before
    if fault == "failed":
        assert (nb.root / INDEX_FILE).read_bytes() == index_before
        assert _item(nb, COLLATERAL_PATH) == item_before
    else:
        # Ambiguous: the item is pending with its prior hash, so the next commit resubmits the restored bytes.
        item = _item(nb, COLLATERAL_PATH)
        assert item["outcome"] == "pending"
        assert item["content_hash"] == item_before["content_hash"]
        assert item["key"] == item_before["key"]
        assert item["label"] == item_before["label"]
        assert nb.registry.held[item["key"]] != item_before["content_hash"]


@pytest.mark.parametrize("fault", ["pending", "raises"])
def test_the_next_commit_removes_the_key_of_an_ambiguous_new_file_promote(nb, monkeypatch, fault):
    _draft(nb)
    _fault(nb, monkeypatch, fault)
    _run_faulted_promote(nb, fault)
    key = _item(nb, COLLATERAL_PATH)["key"]
    assert key in nb.registry.held
    monkeypatch.undo()

    commit(nb.root, nb.registry, nb.config)

    assert key not in nb.registry.held
    assert _item(nb, COLLATERAL_PATH) is None
    assert read_index(nb.root)["next"]["Collateral"] == 2


@pytest.mark.parametrize("fault", ["pending", "raises"])
def test_the_next_commit_resubmits_the_old_bytes_of_an_ambiguous_replace(nb, monkeypatch, fault):
    draft = _draft(nb)
    _promote(nb)
    item_before = _item(nb, COLLATERAL_PATH)
    draft.write_bytes(CHANGED_TEXT.encode("utf-8"))
    _fault(nb, monkeypatch, fault)
    _run_faulted_promote(nb, fault, replace=True)
    key = item_before["key"]
    assert nb.registry.held[key] != item_before["content_hash"]
    monkeypatch.undo()

    result = commit(nb.root, nb.registry, nb.config)

    assert nb.registry.held[key] == item_before["content_hash"]
    item = _item(nb, COLLATERAL_PATH)
    assert item["outcome"] == "indexed"
    assert item["content_hash"] == item_before["content_hash"]
    assert [row["outcome"] for row in result["files"] if row["path"] == COLLATERAL_PATH] == ["indexed"]
