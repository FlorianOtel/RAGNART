"""
Tests for `ragnart init <name> --dir <dir> --from <notebook> [--with-drafts] [--with-collateral]` (D81): the output
lines, the exit codes, the flags that need --from, and the resolution of <notebook> (a folder, or a name that must be
local).

The notebook logic runs for real on a fake registry (notebook_fakes.FakeRegistry); the configuration is a dict and the
host's name lookup is replaced, so no live registry and no configuration file is read.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from notebook_fakes import make_notebook, write_text
from ragnart import cli
from ragnart.notebook import commit


@pytest.fixture
def source(tmp_path, monkeypatch):
    """A committed source notebook (two resources, a collateral, a draft), with the CLI wired to a fake registry."""
    notebook = make_notebook(tmp_path, monkeypatch)
    write_text(notebook.root / "resources" / "notes.md", "the notes\n")
    write_text(notebook.root / "resources" / "more.md", "more notes\n")
    notebook.write_collateral("summary.md", "A plain summary.\n")
    write_text(notebook.root / "drafts" / "wip.md", "work in progress\n")
    commit(notebook.root, notebook.registry, notebook.config)
    monkeypatch.setattr(cli, "load_config", lambda *args: notebook.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: notebook.registry)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(notebook.root.parent))
    return notebook


def _snapshot(root: Path) -> dict[str, bytes]:
    return {path.relative_to(root).as_posix(): path.read_bytes() for path in sorted(root.rglob("*")) if path.is_file()}


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(["init", *argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_from_a_folder_prints_the_fork_lines_and_the_commit_summary(source, capsys):
    source_before = _snapshot(source.root)
    fork_root = source.root.parent / "ACME-Q2-fork"

    code, out, err = _run(capsys, "ACME-Q2-fork", "--dir", str(source.root.parent), "--from", str(source.root))

    assert code == cli.EXIT_OK
    assert err == ""
    lines = out.splitlines()
    assert lines[0] == (
        f"notebook ACME-Q2-fork created at {fork_root}, forked from ACME-Q2 at {source.root}"
    )
    assert lines[1].startswith("id: ")
    assert lines[2] == "owner: test-owner"
    assert lines[3] == "index registry: home"
    assert lines[4] == "grounding: strict"
    assert lines[5] == "capture: on"
    assert lines[6] == "copied: 2 resources"
    # The commit's own rows come next (one per file, in label order), then its summary line.
    assert lines[7:-1] == [
        "Resource-1  indexed  resources/more.md",
        "Resource-2  indexed  resources/notes.md",
    ]
    assert lines[-1] == (
        "commit ACME-Q2-fork: indexed 2, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0"
    )
    assert _snapshot(source.root) == source_before


def test_with_drafts_and_collateral_the_summary_names_their_counts(source, capsys):
    code, out, _err = _run(
        capsys, "ACME-Q2-fork", "--dir", str(source.root.parent), "--from", str(source.root),
        "--with-drafts", "--with-collateral",
    )

    assert code == cli.EXIT_OK
    assert "copied: 2 resources, 1 draft, 1 collateral item" in out.splitlines()
    assert "indexed 3" in out


def test_a_fork_whose_commit_refuses_exits_one(source, capsys):
    # A collateral file the source never indexed is copied as it is; the fork's commit format-checks it, refuses it
    # (exit 1), and the fork folder still exists.
    write_text(source.root / "collateral" / "bad.md", "Cites Resource-99 which the notebook does not hold.\n")
    code, out, _err = _run(
        capsys, "ACME-Q2-fork", "--dir", str(source.root.parent), "--from", str(source.root), "--with-collateral",
    )

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert (source.root.parent / "ACME-Q2-fork").is_dir()
    assert "format refused 1" in out


def test_with_drafts_or_collateral_without_from_is_refused_before_anything_is_created(source, capsys):
    target = source.root.parent / "ACME-Q2-plain"

    code, out, err = _run(capsys, "ACME-Q2-plain", "--dir", str(source.root.parent), "--with-drafts")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert err == "ragnart: refused: --with-drafts and --with-collateral need --from <notebook>\n"
    assert not target.exists()


def test_a_name_resolves_to_its_local_folder(source, capsys, monkeypatch):
    # The working directory is the crawl's parent, which holds no folder called by the notebook's name.
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(source.root.parent.parent))
    seen = {}

    def locate(name, at_registry):
        seen["name"] = name
        return {"status": "ok", "reason": None, "project": {"name": "ACME-Q2"}, "registry_name": "home",
                "url": None, "local": {"path": str(source.root)}}

    monkeypatch.setattr(cli, "_locate_notebook", locate)

    code, out, _err = _run(capsys, "ACME-Q2-fork", "--dir", str(source.root.parent), "--from", "ACME-Q2")

    assert code == cli.EXIT_OK
    assert seen["name"] == "ACME-Q2"
    assert f"forked from ACME-Q2 at {source.root}" in out


def test_a_name_not_on_this_host_is_refused_and_nothing_is_created(source, capsys, monkeypatch):
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(source.root.parent.parent))
    monkeypatch.setattr(cli, "_locate_notebook", lambda name, at_registry: {
        "status": "ok", "reason": None, "project": {"name": "ACME-Q2", "path": "/elsewhere"},
        "registry_name": "home", "url": None, "local": None,
    })

    code, out, err = _run(capsys, "ACME-Q2-fork", "--dir", str(source.root.parent), "--from", "ACME-Q2")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert err == (
        "ragnart: refused: the source notebook 'ACME-Q2' is not on this host; init --from needs a local folder\n"
    )
    assert not (source.root.parent / "ACME-Q2-fork").exists()


def test_a_name_not_found_is_refused_and_nothing_is_created(source, capsys, monkeypatch):
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(source.root.parent.parent))
    monkeypatch.setattr(cli, "_locate_notebook", lambda name, at_registry: {
        "status": "not_found", "reason": "no such notebook", "project": None,
        "registry_name": "home", "url": None, "local": None,
    })

    code, out, err = _run(capsys, "ACME-Q2-fork", "--dir", str(source.root.parent), "--from", "NoSuch")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert err == "ragnart: refused: the source notebook 'NoSuch' was not found on registry home\n"
    assert not (source.root.parent / "ACME-Q2-fork").exists()


def test_a_plain_folder_that_is_not_a_notebook_is_looked_up_as_a_name(source, capsys, monkeypatch):
    plain = source.root.parent / "plain"
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(source.root.parent.parent))
    plain.mkdir()
    looked_up = []

    def locate(name, at_registry):
        looked_up.append(name)
        return {"status": "not_found", "reason": None, "project": None,
                "registry_name": "home", "url": None, "local": None}

    monkeypatch.setattr(cli, "_locate_notebook", locate)

    code, _out, err = _run(capsys, "ACME-Q2-fork", "--dir", str(source.root.parent), "--from", str(plain))

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert looked_up == [str(plain)]
    assert "was not found" in err


def test_init_with_folder_creates_exactly_that_path(source, capsys):
    exact = source.root.parent / "exact-here"

    code, out, err = _run(capsys, "ACME-Q2-exact", "--folder", str(exact))

    assert code == cli.EXIT_OK
    assert err == ""
    assert out.splitlines()[0] == f"notebook ACME-Q2-exact created at {exact} and published to the registry"
    assert (exact / ".ragnart" / "project.toml").is_file()
    assert not (exact / "ACME-Q2-exact").exists()


def test_init_with_both_dir_and_folder_exits_2_and_creates_nothing(source, capsys):
    exact = source.root.parent / "exact-here"

    with pytest.raises(SystemExit) as caught:
        cli.main(["init", "ACME-Q2-exact", "--dir", str(source.root.parent), "--folder", str(exact)])
    captured = capsys.readouterr()

    assert caught.value.code == 2
    assert captured.out == ""
    assert "not allowed with argument" in captured.err
    assert not exact.exists()


def test_init_with_neither_dir_nor_folder_exits_2_and_creates_nothing(source, capsys):
    with pytest.raises(SystemExit) as caught:
        cli.main(["init", "ACME-Q2-exact"])
    captured = capsys.readouterr()

    assert caught.value.code == 2
    assert captured.out == ""
    assert "--folder" in captured.err and "--dir" in captured.err
