"""
Tests for the built-in transient-file patterns in the bash status line (LF-4, D95).

The bash list must equal ragnart/ragignore.py BUILTIN_IGNORE_PATTERNS, in the same order. The functional cases write a
notebook, add the transient files a Mac or Windows host leaves behind, and check that the rows and the uncommitted state
read exactly as they do without them. Placeholders only: the notebook is ACME-Q2.
"""

from __future__ import annotations

import os
import subprocess
import time

import pytest

from ragnart.ragignore import BUILTIN_IGNORE_PATTERNS
from test_ragnart_statusline import (  # noqa: F401  (the fixture and helpers of the status line tests)
    RENDERER,
    box,
    plain_lines,
    two_resources_and_a_summary,
    write_draft,
)


def test_bash_list_equals_the_python_list_in_order():
    completed = subprocess.run(
        [str(RENDERER), "--print-builtin-patterns"], capture_output=True, text=True, timeout=60,
    )
    assert completed.returncode == 0
    assert completed.stdout.splitlines() == list(BUILTIN_IGNORE_PATTERNS)


def _newer(path, when=None):
    """Make a file newer than the index (the status line's -newer test sees it as an edit after the commit)."""
    stamp = time.time() + 120 if when is None else when
    os.utime(path, (stamp, stamp))


def test_builtin_files_under_resources_never_count_nor_flip_uncommitted(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral)
    before = plain_lines(box, cwd=box.notebook)

    for name in (".DS_Store", "Thumbs.db", "~$report.docx", "._report.pdf"):
        path = root / "resources" / name
        path.write_text("transient\n", encoding="utf-8")
        _newer(path)

    assert plain_lines(box, cwd=box.notebook) == before


def test_a_builtin_matched_folder_under_resources_is_pruned(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral)
    before = plain_lines(box, cwd=box.notebook)

    (root / "resources" / "._dir").mkdir()
    inner = root / "resources" / "._dir" / "inner.md"
    inner.write_text("inside a matched folder\n", encoding="utf-8")
    _newer(inner)

    assert plain_lines(box, cwd=box.notebook) == before


def test_a_builtin_file_under_collateral_is_not_counted(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral)
    before = plain_lines(box, cwd=box.notebook)

    path = root / "collateral" / "~$summary.md"
    path.write_text("lock\n", encoding="utf-8")
    _newer(path)

    assert plain_lines(box, cwd=box.notebook) == before


def test_a_builtin_file_under_drafts_is_not_a_draft_row(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral)
    before = plain_lines(box, cwd=box.notebook)

    stray = write_draft(root, "._stray.md", time.time())
    lock = write_draft(root, "~$lock.docx", time.time())
    assert stray.exists() and lock.exists()

    assert plain_lines(box, cwd=box.notebook) == before


def test_a_builtin_file_in_the_inbox_is_not_counted(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral)
    before = plain_lines(box, cwd=box.notebook)

    (root / "inbox").mkdir(exist_ok=True)
    (root / "inbox" / ".DS_Store").write_text("finder\n", encoding="utf-8")

    assert plain_lines(box, cwd=box.notebook) == before
    assert not any("Inbox" in line for line in plain_lines(box, cwd=box.notebook))
