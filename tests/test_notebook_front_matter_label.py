"""
Tests for the reference label RAGNART writes into the YAML front matter of its collateral snapshots (D69): the helper
with_front_matter_label itself, and a hand-written collateral file (never labelled, never edited by commit).

Resources are never labelled (D69, operator decision 2026-12-02): add copies a resource byte for byte, so its content
hash is the hash of the original file, and a Markdown resource with or without a ragnart_label line is copied unchanged.
The promote snapshot is labelled in promote's own tests (test_notebook_promote.py).

No live registry is contacted. The notebook is ACME-Q2 on an admitted crawl root, from notebook_fakes.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart.hashing import hash_file
from ragnart.notebook import add, commit, read_index, with_front_matter_label


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    return make_notebook(tmp_path, monkeypatch)


def _add_source(nb: Notebook, source: Path) -> None:
    """Add the file at `source` as it is, without a commit (add_resource would rewrite a source of the same name)."""
    add([str(source)], nb.root, nb.registry, nb.config, no_commit=True)


# ---------------------------------------------------------------------------
# with_front_matter_label
# ---------------------------------------------------------------------------

def test_a_file_without_front_matter_gets_a_new_block_and_keeps_its_text():
    assert with_front_matter_label("# Notes\n\nbody\n", "Resource-3") == (
        "---\nragnart_label: Resource-3\n---\n# Notes\n\nbody\n"
    )


def test_an_empty_file_gets_just_the_block():
    assert with_front_matter_label("", "Resource-3") == "---\nragnart_label: Resource-3\n---\n"


def test_the_line_is_inserted_before_the_closing_fence_and_other_keys_are_kept():
    text = "---\ntitle: Launch\ntags: [a, b]\n---\nbody\n"
    assert with_front_matter_label(text, "Resource-3") == (
        "---\ntitle: Launch\ntags: [a, b]\nragnart_label: Resource-3\n---\nbody\n"
    )


def test_an_existing_label_line_is_replaced_in_place():
    text = "---\nragnart_label: Resource-1\ntitle: Launch\n---\nbody"
    assert with_front_matter_label(text, "Resource-3") == "---\nragnart_label: Resource-3\ntitle: Launch\n---\nbody"


def test_a_dots_closing_fence_is_accepted_and_crlf_is_kept():
    text = "---\r\ntitle: x\r\n...\r\nbody\r\n"
    assert with_front_matter_label(text, "Resource-3") == "---\r\ntitle: x\r\nragnart_label: Resource-3\r\n...\r\nbody\r\n"


def test_an_unclosed_front_matter_is_not_taken_for_one():
    text = "---\ntitle: never closed\n"
    assert with_front_matter_label(text, "Resource-3") == "---\nragnart_label: Resource-3\n---\n---\ntitle: never closed\n"


def test_applying_it_twice_is_the_same_as_once():
    once = with_front_matter_label("---\ntitle: x\n---\nbody\n", "Resource-3")
    assert with_front_matter_label(once, "Resource-3") == once


def test_a_byte_order_mark_stays_first():
    text = "﻿---\ntitle: x\n---\nbody\n"
    assert with_front_matter_label(text, "Resource-3") == "﻿---\ntitle: x\nragnart_label: Resource-3\n---\nbody\n"


# ---------------------------------------------------------------------------
# add: the copy of a Markdown file
# ---------------------------------------------------------------------------

def test_a_markdown_resource_is_copied_byte_identical_and_its_index_hash_is_of_those_bytes(nb):
    source_text = "# Notes\n\nalpha launch\n"
    nb.add_resource("notes.md", source_text)

    copy = nb.root / "resources" / "notes.md"
    assert copy.read_text(encoding="utf-8") == source_text
    assert "ragnart_label" not in copy.read_text(encoding="utf-8")
    [item] = read_index(nb.root)["items"]
    assert item["label"] == "Resource-1"
    assert item["content_hash"] == hash_file(str(copy))[1]
    assert item["content_hash"] == hashlib.md5(source_text.encode("utf-8")).hexdigest()


def test_the_source_outside_the_notebook_is_byte_identical_with_the_same_inode_and_mtime(nb):
    source = write_text(nb.downloads / "notes.md", "---\ntitle: Src\n---\nalpha launch\n")
    os.utime(source, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before = source.read_bytes()
    before_stat = os.stat(source)

    _add_source(nb, source)

    after_stat = os.stat(source)
    assert source.read_bytes() == before
    assert after_stat.st_ino == before_stat.st_ino
    assert after_stat.st_mtime_ns == before_stat.st_mtime_ns
    assert after_stat.st_nlink == before_stat.st_nlink


def test_the_copy_is_a_fresh_file_sharing_no_inode_with_the_source(nb):
    source = write_text(nb.downloads / "notes.md", "alpha launch\n")

    _add_source(nb, source)

    copy = nb.root / "resources" / "notes.md"
    assert os.stat(copy).st_ino != os.stat(source).st_ino
    assert os.stat(copy).st_nlink == 1
    assert copy.read_text(encoding="utf-8") == "alpha launch\n"


def test_the_copy_keeps_the_original_modification_time(nb):
    source = write_text(nb.downloads / "notes.md", "alpha launch\n")
    os.utime(source, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))

    _add_source(nb, source)

    assert os.stat(nb.root / "resources" / "notes.md").st_mtime_ns == 1_700_000_000_000_000_000


def test_a_resource_with_its_own_label_line_is_copied_unchanged(nb):
    # The copy is the original's bytes: a ragnart_label line the file already has is not rewritten (D69).
    text = "---\nragnart_label: Resource-9\ntitle: x\n---\nbody\n"
    nb.add_resource("notes.md", text)

    copy = nb.root / "resources" / "notes.md"
    assert copy.read_text(encoding="utf-8") == text
    [item] = read_index(nb.root)["items"]
    assert item["label"] == "Resource-1"


def test_a_non_markdown_copy_is_byte_identical_and_its_label_is_only_in_the_index(nb):
    text = "alpha launch\n---\nragnart_label: nope\n"
    nb.add_resource("notes.txt", text)

    assert (nb.root / "resources" / "notes.txt").read_text(encoding="utf-8") == text
    [item] = read_index(nb.root)["items"]
    assert item["label"] == "Resource-1"


def test_a_refused_copy_takes_no_label(nb):
    # A different file already sits at the copy's place: nothing is replaced and the next label is not used up.
    write_text(nb.root / "resources" / "notes.md", "different\n")
    source = write_text(nb.downloads / "notes.md", "alpha launch\n")

    _add_source(nb, source)
    _add_source(nb, write_text(nb.downloads / "other.md", "beta launch\n"))

    assert (nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == "different\n"
    labels = {item["path"]: item["label"] for item in read_index(nb.root)["items"]}
    assert labels == {"resources/other.md": "Resource-1"}


# ---------------------------------------------------------------------------
# commit: hand-written collateral is never labelled, and commit never edits a file
# ---------------------------------------------------------------------------

def test_a_hand_written_collateral_file_never_gets_the_label_and_commit_does_not_edit_it(nb):
    nb.add_resource("notes.md", "alpha launch\n")
    text = "Alpha [Resource-1](../resources/notes.md).\n"
    summary = write_text(nb.root / "collateral" / "summary.md", text)

    commit(nb.root, nb.registry, nb.config)

    assert summary.read_text(encoding="utf-8") == text
    assert "ragnart_label" not in summary.read_text(encoding="utf-8")
