"""
Tests for ragnart/notebook.py find_project_root (C.1): the nearest notebook at or above a directory.

Every folder is made under pytest's tmp_path. No registrar, no service and no live path is touched.
"""

from __future__ import annotations

from pathlib import Path

from ragnart.notebook import find_project_root


def _make_notebook(folder: Path) -> Path:
    """Create `folder` with a minimal project.toml marker, the way a notebook has one."""
    marker_dir = folder / ".ragnart"
    marker_dir.mkdir(parents=True)
    (marker_dir / "project.toml").write_text('format = 1\nname = "nb"\nid = "x"\n', encoding="utf-8")
    return folder


def test_finds_a_notebook_at_the_start_directory(tmp_path):
    notebook = _make_notebook(tmp_path / "ACME-Q2")

    assert find_project_root(notebook) == notebook


def test_finds_a_notebook_at_an_ancestor(tmp_path):
    notebook = _make_notebook(tmp_path / "ACME-Q2")
    deep = notebook / "resources" / "sub" / "deeper"
    deep.mkdir(parents=True)

    assert find_project_root(deep) == notebook


def test_returns_none_outside_every_notebook(tmp_path):
    plain = tmp_path / "plain" / "folder"
    plain.mkdir(parents=True)

    assert find_project_root(plain) is None


def test_innermost_notebook_wins_when_nested(tmp_path):
    # A notebook inside another notebook's folder: the nearest one is the answer (design §4.5, no parent).
    outer = _make_notebook(tmp_path / "outer")
    inner = _make_notebook(outer / "inner")
    inside_inner = inner / "resources"
    inside_inner.mkdir()

    assert find_project_root(inside_inner) == inner


def test_a_bare_ragnart_directory_is_not_a_notebook(tmp_path):
    # The operator's home folder holds a .ragnart/ with secrets only. Without a project.toml it must not
    # make commands under it act on a notebook.
    home_like = tmp_path / "home"
    (home_like / ".ragnart" / "secrets").mkdir(parents=True)
    work = home_like / "work"
    work.mkdir()

    assert find_project_root(work) is None


def test_a_bare_ragnart_directory_below_a_notebook_is_skipped_for_the_notebook_above(tmp_path):
    notebook = _make_notebook(tmp_path / "ACME-Q2")
    (notebook / "resources" / ".ragnart").mkdir(parents=True)

    assert find_project_root(notebook / "resources") == notebook


def test_a_relative_start_is_made_absolute(tmp_path, monkeypatch):
    notebook = _make_notebook(tmp_path / "ACME-Q2")
    monkeypatch.chdir(notebook)

    assert find_project_root(Path(".")) == notebook
