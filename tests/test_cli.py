"""
Tests for the read-only `ragnart` CLI (ragnart/cli.py) and `python -m ragnart`.

Every test works on a temporary NAS tree, a temporary config and a temporary SQLite
database. Qdrant is replaced by a fake for the status tests, so no live service is
touched. The global ignore file is the shipped template, config/ragignore.global.example.
"""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import yaml

# tests/test_cli.py -> parent is tests/, parent.parent is the repo root.
REPO_ROOT = Path(__file__).resolve().parent.parent

from conftest import EXAMPLE_GLOBAL_RAGIGNORE, TEST_REGISTRY_NAME, copy_test_catalogue, write_test_config
from ragnart import cli
from ragnart import notebook as notebook_module
from ragnart import status as status_module
from ragnart.config import ConfigError
from ragnart.endpoint_client import RegistryError
from ragnart.notebook import NotebookError
from ragnart.state import StateDB


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def env(tmp_path, ragnart_config):
    """
    A NAS root with a .ragignore, some files, a temp queue database and a temp config.

    The .ragignore file has a comment on line 1, then these rules:
      line 2: *.log      (excludes every log file)
      line 3: !keep.log  (re-includes keep.log)
      line 4: build/     (excludes the build directory and everything under it)

    Files on disk: notes.txt, doc.md, secret.log, keep.log, build/out.txt
    """
    nas = tmp_path / "nas"
    (nas / "build").mkdir(parents=True)
    (nas / ".ragignore").write_text("# test rules\n*.log\n!keep.log\nbuild/\n")
    for name in ("notes.txt", "doc.md", "secret.log", "keep.log", "build/out.txt"):
        (nas / name).write_text("x")

    db_base = tmp_path / "databases"
    # The fixture configuration (tests/conftest.py) already names db_base under tmp_path; these are this test's values.
    write_test_config(ragnart_config, {
        "rag": {
            "scanner": {"include_extensions": [".txt", ".md", ".log"]},
            "global_ragignore": EXAMPLE_GLOBAL_RAGIGNORE,
        },
        "users": {"example-user": {"owner": "owner-a", "nfs_roots": [str(nas)]}},
        "shared": {"owner": "shared", "nfs_roots": []},
    })

    db_path = db_base / "sqlite" / "rag_state.db"
    return SimpleNamespace(nas=nas, db_path=db_path, tmp=tmp_path)


def _seed_queue(db_path, rows: dict[str, str]) -> None:
    """Create the queue database with one row per (file_path -> status) entry, stamped with the test registry."""
    db = StateDB(str(db_path))
    # A writer stores the registry identity on first use; the read-only commands refuse a queue database without it.
    db.check_or_set_identity(TEST_REGISTRY_NAME)
    for file_path, status in rows.items():
        db.discover_or_update(file_path, "owner-a", 1.0)
        if status == "completed":
            db.mark_completed(file_path)
        elif status == "ignored":
            db.mark_ignored(file_path, "test reason")
        elif status == "processing":
            db.mark_processing(file_path)
        # 'pending' is the default state after discover_or_update().
    db.close()


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    """Run the CLI in-process and return (exit code, stdout, stderr)."""
    rc = cli.main(list(argv))
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


# ---------------------------------------------------------------------------
# check-ignore
# ---------------------------------------------------------------------------

def test_check_ignore_without_verbose_prints_only_excluded_paths(env, capsys):
    secret = str(env.nas / "secret.log")
    notes = str(env.nas / "notes.txt")

    rc, out, _ = _run(capsys, "check-ignore", secret, notes)

    assert rc == 0
    assert out == secret + "\n"


def test_check_ignore_verbose_prints_absolute_source_line_and_pattern(env, capsys):
    secret = str(env.nas / "secret.log")
    rules = os.path.join(str(env.nas), ".ragignore")

    rc, out, _ = _run(capsys, "check-ignore", "-v", secret)

    assert rc == 0
    assert out == f"{rules}:2:*.log\t{secret}\n"


def test_check_ignore_negation_is_reported_by_verbose_but_not_as_excluded(env, capsys):
    keep = str(env.nas / "keep.log")
    rules = os.path.join(str(env.nas), ".ragignore")

    # Without -v a negated path is not an exclusion, so nothing is printed and exit is 1.
    rc_plain, out_plain, _ = _run(capsys, "check-ignore", keep)
    assert (rc_plain, out_plain) == (1, "")

    # With -v the negation is shown, as git shows it. Git also exits 0 for it.
    rc_verbose, out_verbose, _ = _run(capsys, "check-ignore", "-v", keep)
    assert rc_verbose == 0
    assert out_verbose == f"{rules}:3:!keep.log\t{keep}\n"


def test_check_ignore_no_match_exits_one_with_no_output(env, capsys):
    notes = str(env.nas / "notes.txt")

    rc, out, _ = _run(capsys, "check-ignore", "-v", notes)

    assert (rc, out) == (1, "")


def test_check_ignore_non_matching_marker_with_verbose_and_non_matching(env, capsys):
    notes = str(env.nas / "notes.txt")
    secret = str(env.nas / "secret.log")
    rules = os.path.join(str(env.nas), ".ragignore")

    rc, out, _ = _run(capsys, "check-ignore", "-v", "-n", notes, secret)

    # Lines are in argument order. A path no rule mentions gets git's '::' marker.
    assert out == f"::\t{notes}\n{rules}:2:*.log\t{secret}\n"
    assert rc == 0


def test_check_ignore_non_matching_alone_exits_one(env, capsys):
    # Git's '::' lines do not count as a match, so the exit code stays 1.
    notes = str(env.nas / "notes.txt")

    rc, out, _ = _run(capsys, "check-ignore", "-v", "-n", notes)

    assert rc == 1
    assert out == f"::\t{notes}\n"


def test_check_ignore_directory_is_checked_as_a_directory(env, capsys):
    build = str(env.nas / "build")
    rules = os.path.join(str(env.nas), ".ragignore")

    rc, out, _ = _run(capsys, "check-ignore", "-v", build)

    # The `build/` rule has a trailing slash, so it matches only because build is a directory.
    assert rc == 0
    assert out == f"{rules}:4:build/\t{build}\n"


def test_check_ignore_path_under_excluded_directory_names_the_directory_rule(env, capsys):
    # The file itself matches no rule. Its excluded ancestor's rule decides, as in git.
    inner = str(env.nas / "build" / "out.txt")
    rules = os.path.join(str(env.nas), ".ragignore")

    rc, out, _ = _run(capsys, "check-ignore", "-v", inner)

    assert rc == 0
    assert out == f"{rules}:4:build/\t{inner}\n"


def test_check_ignore_path_outside_every_root_is_fatal_with_no_stdout(env, capsys):
    outside = str(env.tmp / "elsewhere.txt")
    inside = str(env.nas / "secret.log")

    rc, out, err = _run(capsys, "check-ignore", inside, outside)

    # Fatal errors are checked before any output, so the inside path is not printed either.
    assert rc == 128
    assert out == ""
    assert "outside every configured root" in err


def test_check_ignore_root_itself_is_fatal(env, capsys):
    rc, out, err = _run(capsys, "check-ignore", str(env.nas))

    assert rc == 128
    assert "is a configured root" in err


def test_check_ignore_non_matching_without_verbose_is_fatal(env, capsys):
    rc, out, err = _run(capsys, "check-ignore", "-n", str(env.nas / "notes.txt"))

    assert rc == 128
    assert "only valid with --verbose" in err


def test_check_ignore_without_paths_is_fatal(env, capsys):
    rc, out, err = _run(capsys, "check-ignore")

    assert rc == 128
    assert "no path specified" in err


# ---------------------------------------------------------------------------
# ls-files
# ---------------------------------------------------------------------------

def test_ls_files_ignored_lists_includable_files_excluded_by_rules(env, capsys):
    rc, out, _ = _run(capsys, "ls-files", "--ignored")

    expected = sorted([
        str(env.nas / "secret.log"),
        str(env.nas / "build" / "out.txt"),
    ])
    assert rc == 0
    assert out.splitlines() == expected


def test_ls_files_others_lists_on_disk_files_not_excluded_and_not_queued(env, capsys):
    # notes.txt is queued, so it is not "other". gone.txt is queued but not on disk.
    _seed_queue(env.db_path, {
        str(env.nas / "notes.txt"): "pending",
        str(env.nas / "gone.txt"): "completed",
    })

    rc, out, _ = _run(capsys, "ls-files", "--others")

    expected = sorted([str(env.nas / "doc.md"), str(env.nas / "keep.log")])
    assert rc == 0
    assert out.splitlines() == expected


def test_ls_files_default_lists_completed_rows_only(env, capsys):
    _seed_queue(env.db_path, {
        str(env.nas / "notes.txt"): "pending",
        str(env.nas / "doc.md"): "ignored",
        str(env.nas / "keep.log"): "processing",
        str(env.nas / "gone.txt"): "completed",
    })

    rc, out, _ = _run(capsys, "ls-files")

    assert rc == 0
    assert out == str(env.nas / "gone.txt") + "\n"


def test_ls_files_stage_prints_every_row_with_its_status(env, capsys):
    notes = str(env.nas / "notes.txt")
    doc = str(env.nas / "doc.md")
    _seed_queue(env.db_path, {notes: "pending", doc: "ignored"})

    rc, out, _ = _run(capsys, "ls-files", "--stage")

    assert rc == 0
    # Rows come out sorted by file_path, so the order is doc.md then notes.txt.
    assert out.splitlines() == [f"ignored\t{doc}", f"pending\t{notes}"]


def test_ls_files_missing_database_is_fatal_and_is_not_created(env, capsys):
    assert not env.db_path.exists()

    rc, out, err = _run(capsys, "ls-files", "--stage")

    assert rc == 128
    assert "cannot open queue database read-only" in err
    # The read-only open must not create the file or its directory.
    assert not env.db_path.exists()
    assert not env.db_path.parent.exists()


def test_ls_files_refuses_a_queue_database_of_another_registry(env, capsys):
    # A queue stamped with another registry's name is refused: nothing is listed from it.
    env.db_path.parent.mkdir(parents=True, exist_ok=True)
    other = StateDB(str(env.db_path))
    other.check_or_set_identity("some-other-registry")
    other.discover_or_update(str(env.nas / "notes.txt"), "owner-a", 1.0)
    other.mark_completed(str(env.nas / "notes.txt"))
    other.close()

    rc, out, err = _run(capsys, "ls-files")

    assert rc == 128
    assert out == ""
    assert "identity" in err and "some-other-registry" in err


def test_ls_files_modes_are_mutually_exclusive(env, capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["ls-files", "--ignored", "--stage"])

    assert excinfo.value.code == 2


# ---------------------------------------------------------------------------
# ls-files with <path> arguments
# ---------------------------------------------------------------------------

def test_ls_files_ignored_subtree_walk_is_limited_to_the_path(env, capsys, monkeypatch):
    # Record every directory os.walk is started on. Only the subtree may be walked.
    starts: list[str] = []
    real_walk = os.walk

    def recording_walk(top, *args, **kwargs):
        starts.append(top)
        return real_walk(top, *args, **kwargs)

    monkeypatch.setattr(cli.os, "walk", recording_walk)

    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(env.nas / "build"))

    assert rc == 0
    assert out.splitlines() == [str(env.nas / "build" / "out.txt")]
    assert starts == [str(env.nas / "build")]


def test_ls_files_ignored_subtree_applies_ancestor_ragignore(env, capsys):
    # The root .ragignore has `*.log`. It must still apply when only sub/ is walked.
    sub = env.nas / "sub"
    sub.mkdir()
    (sub / "x.log").write_text("x")
    (sub / "y.txt").write_text("y")

    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(sub))

    assert rc == 0
    assert out.splitlines() == [str(sub / "x.log")]


def test_ls_files_ignored_subtree_applies_global_config_rules(env, capsys):
    # The global template excludes `*.dist-info/`. The global file must apply to a subtree walk too.
    pkg = env.nas / "pkg.dist-info"
    pkg.mkdir()
    (pkg / "METADATA.txt").write_text("x")

    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(pkg))

    assert rc == 0
    assert out.splitlines() == [str(pkg / "METADATA.txt")]


def test_ls_files_excluded_ancestor_makes_every_file_below_it_ignored(env, capsys):
    # extra.md matches no rule itself. Its excluded ancestor build/ makes it ignored, as in git.
    extra = env.nas / "build" / "extra.md"
    extra.write_text("x")

    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(extra))
    assert rc == 0
    assert out.splitlines() == [str(extra)]

    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(env.nas / "build"))
    assert out.splitlines() == sorted([str(extra), str(env.nas / "build" / "out.txt")])


def test_ls_files_others_under_excluded_directory_prints_nothing(env, capsys):
    _seed_queue(env.db_path, {})

    rc, out, _ = _run(capsys, "ls-files", "--others", str(env.nas / "build"))

    assert (rc, out) == (0, "")


def test_ls_files_others_file_path_is_listed_when_not_queued(env, capsys):
    _seed_queue(env.db_path, {})

    rc, out, _ = _run(capsys, "ls-files", "--others", str(env.nas / "doc.md"))

    assert rc == 0
    assert out.splitlines() == [str(env.nas / "doc.md")]


def test_ls_files_relative_paths_resolve_against_cwd(env, capsys, monkeypatch):
    monkeypatch.chdir(env.nas)

    rc, out, _ = _run(capsys, "ls-files", "--ignored", "build")
    assert rc == 0
    assert out.splitlines() == [str(env.nas / "build" / "out.txt")]

    rc, out, _ = _run(capsys, "ls-files", "--ignored", "secret.log")
    assert out.splitlines() == [str(env.nas / "secret.log")]

    # "." is the root itself, so it gives the same listing as no path at all.
    _, dot_out, _ = _run(capsys, "ls-files", "--ignored", ".")
    _, none_out, _ = _run(capsys, "ls-files", "--ignored")
    assert dot_out == none_out


def test_ls_files_file_path_argument_lists_only_that_file(env, capsys):
    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(env.nas / "secret.log"))
    assert rc == 0
    assert out.splitlines() == [str(env.nas / "secret.log")]

    # notes.txt is not excluded, so a path to it lists nothing under --ignored.
    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(env.nas / "notes.txt"))
    assert (rc, out) == (0, "")


def test_ls_files_root_itself_gives_the_full_listing(env, capsys):
    _, full_out, _ = _run(capsys, "ls-files", "--ignored")

    rc, root_out, _ = _run(capsys, "ls-files", "--ignored", str(env.nas))

    assert rc == 0
    assert root_out == full_out


def test_ls_files_overlapping_paths_print_each_file_once(env, capsys):
    _, full_out, _ = _run(capsys, "ls-files", "--ignored")

    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(env.nas), str(env.nas / "build"))

    assert rc == 0
    assert out == full_out


def test_ls_files_symlinked_spelling_maps_onto_the_configured_root(env, capsys):
    # A path entered through a symlink into a root is reported with the root's own spelling.
    link = env.tmp / "link"
    link.symlink_to(env.nas)

    rc, out, _ = _run(capsys, "ls-files", "--ignored", str(link / "build"))
    assert rc == 0
    assert out.splitlines() == [str(env.nas / "build" / "out.txt")]

    # The symlinked root lists the same files as the real one: count parity.
    _, via_link, _ = _run(capsys, "ls-files", "--ignored", str(link))
    _, via_real, _ = _run(capsys, "ls-files", "--ignored", str(env.nas))
    assert via_link == via_real


def test_check_ignore_accepts_symlinked_spelling_of_a_path(env, capsys):
    link = env.tmp / "link"
    link.symlink_to(env.nas)
    rules = os.path.join(str(env.nas), ".ragignore")

    rc, out, _ = _run(capsys, "check-ignore", "-v", str(link / "secret.log"))

    assert rc == 0
    assert out == f"{rules}:2:*.log\t{link / 'secret.log'}\n"


def test_ls_files_default_and_stage_filter_rows_by_directory_prefix(env, capsys):
    build_a = str(env.nas / "build" / "a.txt")
    build_b = str(env.nas / "build" / "b.txt")
    _seed_queue(env.db_path, {
        build_a: "completed",
        build_b: "pending",
        str(env.nas / "buildings.txt"): "completed",  # shares a prefix but is not under build/
        str(env.nas / "notes.txt"): "completed",
    })

    rc, out, _ = _run(capsys, "ls-files", str(env.nas / "build"))
    assert rc == 0
    assert out == build_a + "\n"

    rc, out, _ = _run(capsys, "ls-files", "--stage", str(env.nas / "build"))
    assert rc == 0
    assert out.splitlines() == [f"completed\t{build_a}", f"pending\t{build_b}"]


def test_ls_files_default_and_stage_filter_rows_by_exact_file_path(env, capsys):
    notes = str(env.nas / "notes.txt")
    _seed_queue(env.db_path, {
        notes: "completed",
        notes + ".bak": "completed",
    })

    rc, out, _ = _run(capsys, "ls-files", notes)
    assert rc == 0
    assert out == notes + "\n"

    rc, out, _ = _run(capsys, "ls-files", "--stage", notes)
    assert out == f"completed\t{notes}\n"


def test_ls_files_path_matching_nothing_inside_a_root_prints_nothing(env, capsys):
    # As with git ls-files, a path that matches nothing is not an error.
    _seed_queue(env.db_path, {})

    rc, out, err = _run(capsys, "ls-files", "--ignored", str(env.nas / "missing.txt"))
    assert (rc, out, err) == (0, "", "")

    rc, out, err = _run(capsys, "ls-files", "--stage", str(env.nas / "missing.txt"))
    assert (rc, out, err) == (0, "", "")


@pytest.mark.parametrize("flags", [[], ["--ignored"], ["--others"], ["--stage"]])
def test_ls_files_path_outside_every_root_is_fatal_with_no_stdout(env, capsys, flags):
    _seed_queue(env.db_path, {str(env.nas / "notes.txt"): "completed"})
    outside = str(env.tmp / "elsewhere")
    inside = str(env.nas / "secret.log")

    # The inside path comes first, yet nothing is printed because the error is found first.
    rc, out, err = _run(capsys, "ls-files", *flags, inside, outside)

    assert rc == 128
    assert out == ""
    assert "outside every configured root" in err


def test_ls_files_help_names_the_path_argument(capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["ls-files", "--help"])

    assert excinfo.value.code == 0
    assert "[<path> ...]" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Relative paths from a directory entered through a symlink (logical cwd)
# ---------------------------------------------------------------------------

@pytest.fixture
def linked_env(env):
    """
    Extend `env` with a symlink inside the root that points OUTSIDE it.

    Layout:
      nas/L            -> tmp/outside          (symlink, target outside every root)
      tmp/outside/sub/ holds x.log and notes.txt
      nas/sub2/        a real directory inside the root, used for the fallback tests

    Returns (logical, physical): the logical spelling of the sub directory under the
    root, and its physical path, which os.getcwd() reports after a `cd` into it.
    """
    outside = env.tmp / "outside"
    (outside / "sub").mkdir(parents=True)
    (outside / "sub" / "x.log").write_text("x")
    (outside / "sub" / "notes.txt").write_text("x")
    (env.nas / "L").symlink_to(outside)
    (env.nas / "sub2").mkdir()
    logical = env.nas / "L" / "sub"
    physical = outside / "sub"
    return SimpleNamespace(env=env, logical=logical, physical=physical)


def test_relative_paths_resolve_through_logical_pwd(linked_env, capsys, monkeypatch):
    # The shell entered the directory via the symlink, so PWD keeps the logical spelling.
    # os.getcwd() reports the physical path, which lies outside the root.
    monkeypatch.chdir(linked_env.physical)
    monkeypatch.setenv("PWD", str(linked_env.logical))
    rules = os.path.join(str(linked_env.env.nas), ".ragignore")

    rc, out, err = _run(capsys, "ls-files", "--ignored", "./")
    assert rc == 0, err
    assert out.splitlines() == [str(linked_env.logical / "x.log")]

    rc, out, err = _run(capsys, "check-ignore", "-v", "./x.log")
    assert rc == 0, err
    assert out == f"{rules}:2:*.log\t./x.log\n"


def test_dotdot_is_resolved_lexically_against_the_logical_path(linked_env, capsys, monkeypatch):
    # From L/sub, `..` is L (the symlink), not the parent of the physical target.
    # L lies inside the root, so the listing is the whole of L, as the shell would give.
    monkeypatch.chdir(linked_env.physical)
    monkeypatch.setenv("PWD", str(linked_env.logical))

    rc, out, err = _run(capsys, "ls-files", "--ignored", "..")
    assert rc == 0, err
    # `..` is nas/L, so the walk starts there and reaches nas/L/sub/x.log.
    assert out.splitlines() == [str(linked_env.logical / "x.log")]


def test_stale_pwd_falls_back_to_getcwd(linked_env, capsys, monkeypatch):
    # The physical cwd lies inside the root here, so the fallback gives a usable answer.
    # PWD points at the temp directory, which is not the current directory.
    nas = linked_env.env.nas
    monkeypatch.chdir(nas / "sub2")
    monkeypatch.setenv("PWD", str(linked_env.env.tmp))

    rc, out, err = _run(capsys, "ls-files", "--ignored", "./")

    assert rc == 0, err
    assert out == ""
    assert cli.resolve_path("./", list(cli.configured_roots(cli.load_config()))) == str(nas / "sub2")


def test_missing_pwd_falls_back_to_getcwd(linked_env, capsys, monkeypatch):
    nas = linked_env.env.nas
    monkeypatch.chdir(nas / "sub2")
    monkeypatch.delenv("PWD", raising=False)

    rc, out, err = _run(capsys, "ls-files", "--ignored", "./")

    assert rc == 0, err
    assert out == ""


def test_missing_pwd_through_symlink_is_fatal_as_before(linked_env, capsys, monkeypatch):
    # With no PWD the physical cwd is the only spelling left. It lies outside the root,
    # so the call is refused as it was before the logical-cwd fix.
    monkeypatch.chdir(linked_env.physical)
    monkeypatch.delenv("PWD", raising=False)

    rc, out, err = _run(capsys, "ls-files", "--ignored", "./")

    assert rc == 128
    assert out == ""
    assert "outside every configured root" in err


def test_logical_cwd_rejects_relative_and_mismatched_pwd(linked_env, monkeypatch):
    monkeypatch.chdir(linked_env.physical)

    # A relative PWD is never trusted.
    monkeypatch.setenv("PWD", "relative/path")
    assert cli.logical_cwd() == os.getcwd()

    # An absolute PWD that is not the current directory is not trusted.
    monkeypatch.setenv("PWD", str(linked_env.env.tmp))
    assert cli.logical_cwd() == os.getcwd()

    # The logical spelling is returned when it names the current directory.
    monkeypatch.setenv("PWD", str(linked_env.logical))
    assert cli.logical_cwd() == str(linked_env.logical)


def test_absolute_paths_are_unchanged_by_pwd(env, capsys, monkeypatch):
    # An absolute path ignores PWD entirely, even a PWD that is wrong.
    monkeypatch.setenv("PWD", str(env.tmp))

    rc, out, _ = _run(capsys, "check-ignore", "-v", str(env.nas / "secret.log"))

    assert rc == 0
    assert out.endswith(f"\t{env.nas / 'secret.log'}\n")


# ---------------------------------------------------------------------------
# Read-only queue access
# ---------------------------------------------------------------------------

def test_read_only_statedb_refuses_writes(env):
    _seed_queue(env.db_path, {str(env.nas / "notes.txt"): "pending"})

    db = StateDB(str(env.db_path), read_only=True)
    try:
        # Reads work.
        assert db.get_counts()["pending"] == 1
        # Writes must fail at the SQLite level.
        with pytest.raises(sqlite3.OperationalError):
            db._conn.execute("DELETE FROM ingestion_queue")
    finally:
        db.close()

    # The row is still there, so the DELETE did not happen.
    check = sqlite3.connect(str(env.db_path))
    try:
        assert check.execute("SELECT COUNT(*) FROM ingestion_queue").fetchone()[0] == 1
    finally:
        check.close()


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------

class _FakeQdrant:
    """Stands in for the Qdrant client. It reports a fixed point count and never connects."""

    def __init__(self, total: int, per_owner: int) -> None:
        self._total = total
        self._per_owner = per_owner

    def count(self, name, count_filter=None, exact=False):
        # With a filter the owner-scoped count is returned, otherwise the total.
        return SimpleNamespace(count=self._per_owner if count_filter else self._total)


@pytest.fixture
def fake_qdrant(monkeypatch):
    """Replace the Qdrant client that print_status uses, with a fake that answers 7 and 3."""
    fake = _FakeQdrant(total=7, per_owner=3)
    monkeypatch.setattr(status_module, "get_client", lambda url, timeout=60: fake)
    monkeypatch.setattr(status_module, "collection_exists", lambda client, name: True)
    return fake


def test_status_prints_counts_and_qdrant_points(env, capsys, fake_qdrant):
    _seed_queue(env.db_path, {
        str(env.nas / "notes.txt"): "pending",
        str(env.nas / "doc.md"): "completed",
        str(env.nas / "secret.log"): "ignored",
    })

    rc, out, _ = _run(capsys, "status")

    assert rc == 0
    assert "Ingestion queue (all users):" in out
    assert "  pending    : 1" in out
    assert "  completed  : 1" in out
    assert "  ignored    : 1" in out
    assert "  total      : 3" in out
    assert "  total points    : 7" in out


def test_status_user_filter_adds_owner_points(env, capsys, fake_qdrant):
    _seed_queue(env.db_path, {str(env.nas / "notes.txt"): "pending"})

    rc, out, _ = _run(capsys, "status", "--user", "owner-a")

    assert rc == 0
    assert "Ingestion queue (owner=owner-a):" in out
    assert "  owner-a         : 3" in out


def test_status_ignored_flag_lists_reason(env, capsys, fake_qdrant):
    secret = str(env.nas / "secret.log")
    _seed_queue(env.db_path, {secret: "ignored"})

    rc, out, _ = _run(capsys, "status", "--ignored")

    assert rc == 0
    assert "Ignored files (1)" in out
    assert f"  [0 retries] {secret}" in out
    assert "→ test reason" in out


def test_status_missing_database_is_fatal(env, capsys, fake_qdrant):
    rc, out, err = _run(capsys, "status")

    assert rc == 128
    assert "cannot open queue database read-only" in err


def test_status_refuses_a_queue_database_of_another_registry(env, capsys, fake_qdrant):
    # `ragnart status` must not print another registry's queue counts: the queue database is refused, with nothing printed.
    env.db_path.parent.mkdir(parents=True, exist_ok=True)
    other = StateDB(str(env.db_path))
    other.check_or_set_identity("some-other-registry")
    other.close()

    rc, out, err = _run(capsys, "status")

    assert rc == 128
    assert "Ingestion queue" not in out
    assert "identity" in err and "some-other-registry" in err


def test_status_refuses_a_queue_database_with_no_identity_yet(env, capsys, fake_qdrant):
    # A read-only reader cannot verify a queue database that has no name stored yet: it is refused, not read.
    env.db_path.parent.mkdir(parents=True, exist_ok=True)
    StateDB(str(env.db_path)).close()

    rc, out, err = _run(capsys, "status")

    assert rc == 128
    assert "Ingestion queue" not in out
    assert "no registry identity yet" in err


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------

def test_module_entry_point_uses_the_same_main_as_the_console_script():
    # Importing ragnart.__main__ does not run the CLI, because of its __name__ guard.
    import ragnart.__main__ as module_entry

    assert module_entry.main is cli.main


def test_python_dash_m_runs_the_cli_from_the_checkout():
    # A real subprocess, as an operator would run it. --help exits 0 without touching data.
    result = subprocess.run(
        [sys.executable, "-m", "ragnart", "check-ignore", "--help"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=180,
    )

    assert result.returncode == 0, result.stderr
    assert "usage: ragnart check-ignore" in result.stdout


# ---------------------------------------------------------------------------
# Notebook commands (C.9): init, add, commit, where, and the project view of status and ls-files
#
# The notebook logic in ragnart/notebook.py is replaced by fakes here, except where a test reads a real notebook
# folder. No registry is contacted: build_registry_client is replaced, and every registry call happens inside a fake.
# ---------------------------------------------------------------------------

@pytest.fixture
def notebook_here(tmp_path, monkeypatch):
    """
    A real notebook folder ACME-Q2 (marker, index, the three managed folders), with the working directory set inside
    its resources/ folder. Returns the notebook's root.
    """
    root = tmp_path / "ACME-Q2"
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    for sub in ("resources", "collateral", "inbox"):
        (root / sub).mkdir()
    (root / ".ragnart" / "project.toml").write_text(
        'format = 1\nname = "ACME-Q2"\nid = "11111111-2222-3333-4444-555555555555"\ngrounding = "strict"\n',
        encoding="utf-8",
    )
    (root / ".ragnart" / "index.json").write_text(
        '{"format": 2, "registry": "home", "next": {"Resource": 1, "Collateral": 1}, "items": []}', encoding="utf-8",
    )
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(root / "resources"))
    return root


@pytest.fixture
def outside_notebooks(tmp_path, monkeypatch):
    """The working directory is a plain folder with no notebook at or above it. The config is a stub."""
    plain = tmp_path / "plain"
    plain.mkdir()
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(plain))
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    return plain


class _NoRegistry:
    """Stands in for a RegistryClient in tests where the notebook logic is faked and never calls the registry."""


def _commit_result(files=(), deletion_skipped=None, delete_failed=()) -> dict:
    """A commit result as ragnart/notebook.py returns it, with the counts recomputed from its rows."""
    counts = {"indexed": 0, "refused": 0, "failed": 0, "pending": 0, "unchanged": 0,
              "skipped": 0, "deleted": 0, "delete_failed": len(delete_failed), "format_refused": 0}
    for row in files:
        counts[row["outcome"]] += 1
    return {
        "name": "ACME-Q2",
        "id": "11111111-2222-3333-4444-555555555555",
        "path": "/nfs/ACME-Q2",
        "files": list(files),
        "unchanged": 0,
        "skipped": [],
        "deleted": [],
        "delete_failed": list(delete_failed),
        "format_refused": [],
        "deletion_skipped": deletion_skipped,
        "counts": counts,
    }


def _row(label, outcome, path, reason=None) -> dict:
    """One file row, as add and commit return it."""
    return {"path": path, "label": label, "outcome": outcome, "reason": reason}


def test_parser_reads_the_notebook_commands_and_their_options():
    parser = cli.build_parser()

    init_args = parser.parse_args(["init", "ACME-Q2", "--dir", "/nas/projects"])
    add_args = parser.parse_args(["add", "a.md", "folder", "--no-commit"])
    page_args = parser.parse_args(["add", "page.md", "--page-url", "https://example.test/", "--fetched-at", "T"])
    commit_args = parser.parse_args(["commit"])
    refresh_args = parser.parse_args(["commit", "--refresh"])
    where_args = parser.parse_args(["where"])

    assert init_args.name == "ACME-Q2" and init_args.dir == "/nas/projects" and init_args.handler is cli.cmd_init
    assert add_args.paths == ["a.md", "folder"] and add_args.no_commit is True and add_args.handler is cli.cmd_add
    assert page_args.page_url == "https://example.test/" and page_args.fetched_at == "T" and page_args.no_commit is False
    assert commit_args.handler is cli.cmd_commit and commit_args.refresh is False
    assert refresh_args.refresh is True and refresh_args.handler is cli.cmd_commit
    assert where_args.handler is cli.cmd_where


def test_status_inside_a_notebook_shows_its_files_with_the_project_header(notebook_here, capsys):
    (notebook_here / "resources" / "notes.md").write_text("x", encoding="utf-8")

    rc, out, _ = _run(capsys, "status")

    assert rc == 0
    assert out.splitlines()[0] == f"ragnart project ACME-Q2 at {notebook_here}"
    assert "-  not indexed (not committed)  resources/notes.md" in out
    assert out.splitlines()[-1] == (
        "status ACME-Q2: indexed 0, refused 0, failed 0, pending 0, not committed 1, draft 0, removed pending commit 0"
    )


def test_status_hides_indexed_rows_and_counts_them(notebook_here, capsys):
    # One file of each outcome the view can show, plus an indexed file that is hidden. The rows come out by path.
    (notebook_here / "resources" / "a.md").write_text("a", encoding="utf-8")
    (notebook_here / "resources" / "b.md").write_text("b", encoding="utf-8")
    (notebook_here / "collateral" / "c.md").write_text("c", encoding="utf-8")
    (notebook_here / "drafts").mkdir()
    (notebook_here / "drafts" / "d.md").write_text("d", encoding="utf-8")
    notebook_module.write_index(notebook_here, {
        "format": notebook_module.INDEX_FORMAT_VERSION, "registry": "home",
        "next": {"Resource": 4, "Collateral": 2},
        "items": [
            {"path": "resources/a.md", "label": "Resource-1", "outcome": "indexed", "reason": None},
            {"path": "resources/b.md", "label": "Resource-2", "outcome": "refused", "reason": "the registry refused it"},
            {"path": "collateral/c.md", "label": "Collateral-1", "outcome": "pending", "reason": None},
            {"path": "resources/gone.md", "label": "Resource-3", "outcome": "indexed", "reason": None},
        ],
    })

    rc, out, _ = _run(capsys, "status")

    assert rc == 0
    assert out.splitlines() == [
        f"ragnart project ACME-Q2 at {notebook_here}",
        "Collateral-1  pending  collateral/c.md",
        "-  not indexed (draft)  drafts/d.md",
        "Resource-2  refused  resources/b.md  [the registry refused it]",
        "Resource-3  removed, pending commit  resources/gone.md",
        "status ACME-Q2: indexed 1, refused 1, failed 0, pending 1, not committed 0, draft 1, removed pending commit 1",
    ]


def test_status_on_an_empty_notebook_prints_the_no_files_line(notebook_here, capsys):
    rc, out, _ = _run(capsys, "status")

    assert rc == 0
    assert out == f"ragnart project ACME-Q2 at {notebook_here}\nno files in resources/ or collateral/\n"


def test_status_names_provenance_with_no_file_after_the_count_line_and_deletes_nothing(notebook_here, capsys):
    notebook_module.write_provenance(
        notebook_here, "Resource-2", "resources/gone.md", {"kind": "path", "path": "/x.md"}, "2026-12-01T10:00:00+00:00",
    )

    (notebook_here / "resources" / "notes.md").write_text("x", encoding="utf-8")

    rc, out, _ = _run(capsys, "status")

    assert rc == 0
    assert out.splitlines() == [
        f"ragnart project ACME-Q2 at {notebook_here}",
        "-  not indexed (not committed)  resources/notes.md",
        "status ACME-Q2: indexed 0, refused 0, failed 0, pending 0, not committed 1, draft 0, removed pending commit 0",
        "provenance without a file: Resource-2 (the provenance entry can be removed by hand)",
    ]
    assert (notebook_here / ".ragnart" / "provenance" / "Resource-2.json").is_file()


def test_ls_files_does_not_name_provenance_with_no_file(notebook_here, capsys):
    notebook_module.write_provenance(
        notebook_here, "Resource-2", "resources/gone.md", {"kind": "path", "path": "/x.md"}, "2026-12-01T10:00:00+00:00",
    )

    rc, out, _ = _run(capsys, "ls-files")

    assert rc == 0
    assert out == ""


def test_ls_files_inside_a_notebook_lists_its_files_without_a_header(notebook_here, capsys):
    (notebook_here / "collateral" / "brochure.md").write_text("x", encoding="utf-8")

    rc, out, _ = _run(capsys, "ls-files")

    assert rc == 0
    assert out == "-  not indexed (not committed)  collateral/brochure.md\n"


def test_status_with_the_queue_options_inside_a_notebook_keeps_the_queue_view(env, notebook_here, capsys, fake_qdrant, monkeypatch):
    # --user asks about the queue, so the project view is not used even inside a notebook.
    monkeypatch.setattr(notebook_module, "project_status", lambda root: pytest.fail("the project view must not run"))
    _seed_queue(env.db_path, {str(env.nas / "notes.txt"): "pending"})
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(notebook_here / "resources"))

    rc, out, _ = _run(capsys, "status", "--user", "owner-a")

    assert rc == 0
    assert "Ingestion queue (owner=owner-a):" in out


def test_ls_files_with_a_mode_inside_a_notebook_keeps_the_nas_listing(env, notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(notebook_module, "project_status", lambda root: pytest.fail("the project view must not run"))
    _seed_queue(env.db_path, {str(env.nas / "doc.md"): "completed"})
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(notebook_here / "resources"))

    rc, out, _ = _run(capsys, "ls-files", "--stage")

    assert rc == 0
    assert out == f"completed\t{env.nas / 'doc.md'}\n"


def test_status_outside_a_notebook_is_the_queue_view(env, capsys, fake_qdrant, monkeypatch):
    # The NAS folder of the env fixture holds no notebook, so the queue view runs with the real config of the fixture.
    monkeypatch.setattr(notebook_module, "project_status", lambda root: pytest.fail("the project view must not run"))
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(env.nas))
    _seed_queue(env.db_path, {str(env.nas / "notes.txt"): "pending"})

    rc, out, _ = _run(capsys, "status")

    assert rc == 0
    assert "Ingestion queue (all users):" in out


@pytest.fixture
def host_registry_config(monkeypatch):
    """A host whose configuration resolves to registry 'aws'. Set `resolve` to None to make no configuration resolve."""
    state = {"resolve": "/fixture/ragnart.yaml"}

    def resolve(explicit=None):
        if state["resolve"] is None:
            raise ConfigError("no configuration given")
        return Path(state["resolve"])

    monkeypatch.setattr(cli, "resolve_config_path", resolve)
    monkeypatch.setattr(cli, "load_config", lambda path=None: {"registry": {"name": "aws"}})
    return state


def test_where_names_the_notebook_and_its_folder(notebook_here, host_registry_config, capsys):
    rc, out, _ = _run(capsys, "where")

    assert rc == 0
    assert out == (
        "notebook: ACME-Q2\n"
        f"folder: {notebook_here}\n"
        "index registry: home\n"
        "scope: name:ACME-Q2\n"
        "host registry: aws\n"
        "grounding: strict\n"
    )


def test_where_host_registry_is_none_without_a_configuration(notebook_here, host_registry_config, capsys):
    host_registry_config["resolve"] = None

    rc, out, _ = _run(capsys, "where")

    assert rc == 0
    assert "host registry: none (no configuration)" in out.splitlines()
    assert "index registry: home" in out.splitlines()
    assert out.splitlines()[-1] == "grounding: strict"


def test_where_host_registry_is_none_when_the_configuration_is_unreadable(notebook_here, monkeypatch, capsys):
    monkeypatch.setattr(cli, "resolve_config_path", lambda explicit=None: Path("/fixture/broken.yaml"))

    def broken(path=None):
        raise ConfigError("cannot read configuration /fixture/broken.yaml")

    monkeypatch.setattr(cli, "load_config", broken)

    rc, out, _ = _run(capsys, "where")

    assert rc == 0
    assert "host registry: none (configuration unreadable)" in out.splitlines()
    assert out.splitlines()[-1] == "grounding: strict"


def test_where_outside_a_notebook_exits_one(outside_notebooks, capsys):
    rc, out, err = _run(capsys, "where")

    assert rc == 1
    assert out == ""
    assert "not inside a ragnart project" in err


def test_init_prints_the_notebook_logic_message(tmp_path, capsys, monkeypatch):
    calls = {}
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(tmp_path))
    monkeypatch.setattr(cli, "load_config", lambda *args: {"config": True})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())

    def fake_init(name, directory, registry, config):
        calls.update(name=name, directory=directory, config=config)
        return {
            "message": "notebook ACME-Q2 created at somewhere and published to the registry",
            "id": "11111111-2222-3333-4444-555555555555",
            "owner": "owner-a",
            "registry": "home",
            "grounding": "strict",
            "capture": True,
        }

    monkeypatch.setattr(notebook_module, "init", fake_init)

    rc, out, _ = _run(capsys, "init", "ACME-Q2", "--dir", str(tmp_path))

    assert rc == 0
    assert out == (
        "notebook ACME-Q2 created at somewhere and published to the registry\n"
        "id: 11111111-2222-3333-4444-555555555555\n"
        "owner: owner-a\n"
        "index registry: home\n"
        "grounding: strict\n"
        "capture: on\n"
    )
    assert calls == {"name": "ACME-Q2", "directory": tmp_path, "config": {"config": True}}


def test_init_prints_capture_off_and_the_grounding_read_back(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(tmp_path))
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    monkeypatch.setattr(notebook_module, "init", lambda name, directory, registry, config: {
        "message": "m", "id": "i", "owner": "o", "registry": "home", "grounding": "open", "capture": False,
    })

    rc, out, _ = _run(capsys, "init", "ACME-Q2", "--dir", ".")

    assert rc == 0
    assert out.endswith("grounding: open\ncapture: off\n")


def test_init_resolves_a_relative_dir_against_the_logical_working_directory(tmp_path, capsys, monkeypatch):
    calls = {}
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(tmp_path / "work"))
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())

    def fake_init(name, directory, registry, config):
        calls["directory"] = directory
        return {"message": "m", "id": "i", "owner": "o", "registry": "home", "grounding": "strict", "capture": True}

    monkeypatch.setattr(notebook_module, "init", fake_init)

    rc, _, _ = _run(capsys, "init", "ACME-Q2", "--dir", "../projects/")

    assert rc == 0
    assert calls["directory"] == tmp_path / "projects"


def test_init_without_dir_is_a_usage_error(capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())

    with pytest.raises(SystemExit) as exited:
        cli.build_parser().parse_args(["init", "ACME-Q2"])

    assert exited.value.code == 2
    assert "--dir" in capsys.readouterr().err


def test_init_refused_by_the_notebook_logic_exits_one(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(tmp_path))
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())

    def refuse(name, cwd, registry, config):
        raise NotebookError("the registry refused the notebook name 'ACME-Q2': taken")

    monkeypatch.setattr(notebook_module, "init", refuse)

    rc, out, err = _run(capsys, "init", "ACME-Q2", "--dir", str(tmp_path))

    assert rc == 1
    assert out == ""
    assert "ragnart: refused: the registry refused the notebook name 'ACME-Q2': taken" in err


def test_init_with_a_missing_dir_is_refused_end_to_end_without_a_traceback(tmp_path, capsys, monkeypatch):
    # The real notebook.init runs here: only the configuration and the registry client are replaced.
    monkeypatch.setattr(cli, "load_config", lambda *args: {"registry": {"name": "home"}})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    missing = tmp_path / "no-such-parent"

    rc, out, err = _run(capsys, "init", "ACME-Q2", "--dir", str(missing))

    assert rc == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert err == (
        f"ragnart: refused: {missing} does not exist or is not a directory; init creates no parent folder\n"
    )
    assert not missing.exists()


def test_init_with_a_file_as_dir_is_refused_end_to_end_without_a_traceback(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {"registry": {"name": "home"}})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    a_file = tmp_path / "plain-file"
    a_file.write_text("x", encoding="utf-8")

    rc, out, err = _run(capsys, "init", "ACME-Q2", "--dir", str(a_file))

    assert rc == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "does not exist or is not a directory" in err
    assert "Traceback" not in err


def test_init_expands_a_tilde_in_dir_before_resolving(tmp_path, capsys, monkeypatch):
    home = tmp_path / "home"
    (home / "projects").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(tmp_path / "elsewhere"))
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    calls = {}

    def fake_init(name, directory, registry, config):
        calls["directory"] = directory
        return {"message": "m", "id": "i", "owner": "o", "registry": "home", "grounding": "strict", "capture": True}

    monkeypatch.setattr(notebook_module, "init", fake_init)

    rc, _, _ = _run(capsys, "init", "ACME-Q2", "--dir", "~/projects")

    assert rc == 0
    assert calls["directory"] == home / "projects"


def test_add_prints_each_copy_and_commit_row_and_exits_zero_when_indexed(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    commit_result = _commit_result(files=[_row("Resource-1", "indexed", "resources/notes.md")])

    def fake_add(paths, root, registry, config, no_commit, page_url, fetched_at, **external):
        return {"copies": [_row("Resource-1", "pending", "resources/notes.md")], "commit": commit_result}

    monkeypatch.setattr(notebook_module, "add", fake_add)

    rc, out, _ = _run(capsys, "add", "notes.md")

    assert rc == 0
    # The pending copy is not printed twice: the commit's row gives its final outcome.
    file_lines = [line for line in out.splitlines() if line.startswith("Resource-1")]
    assert file_lines == ["Resource-1  indexed  resources/notes.md"]


def test_add_with_a_refused_copy_exits_one_even_without_a_commit(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: pytest.fail("no registry client for --no-commit"))

    def fake_add(paths, root, registry, config, no_commit, page_url, fetched_at, **external):
        assert registry is None and no_commit is True
        return {
            "copies": [_row("Resource-1", "refused", "resources/notes.md", "already holds different content")],
            "commit": None,
        }

    monkeypatch.setattr(notebook_module, "add", fake_add)

    rc, out, _ = _run(capsys, "add", "--no-commit", "notes.md")

    assert rc == 1
    assert out == "Resource-1  refused  resources/notes.md  [already holds different content]\n"


def test_add_passes_the_paths_relative_to_the_working_directory(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    seen = {}

    def fake_add(paths, root, registry, config, no_commit, page_url, fetched_at, **external):
        seen["paths"] = paths
        seen["page"] = (page_url, fetched_at)
        return {"copies": [], "commit": _commit_result()}

    monkeypatch.setattr(notebook_module, "add", fake_add)

    rc, _out, _ = _run(
        capsys, "add", "notes.md", "--page-url", "https://example.test/", "--fetched-at", "2026-11-21T09:59:00+00:00",
    )

    assert rc == 0
    assert seen["paths"] == [str(notebook_here / "resources" / "notes.md")]
    assert seen["page"] == ("https://example.test/", "2026-11-21T09:59:00+00:00")


def test_parser_reads_the_external_origin_flags_on_add():
    parser = cli.build_parser()

    args = parser.parse_args([
        "add", "mail.eml", "--origin", "mail://mailbox/1", "--parent", "mail://mailbox/thread",
        "--title", "Q2 report", "--accessed-at", "2026-12-05T10:00:00+00:00",
    ])

    assert args.handler is cli.cmd_add
    assert (args.origin, args.parent, args.title, args.accessed_at) == (
        "mail://mailbox/1", "mail://mailbox/thread", "Q2 report", "2026-12-05T10:00:00+00:00",
    )
    bare = parser.parse_args(["add", "mail.eml"])
    assert (bare.origin, bare.parent, bare.title, bare.accessed_at) == (None, None, None, None)


def test_add_forwards_the_external_origin_flags_to_the_notebook(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    seen = {}

    def fake_add(paths, root, registry, config, no_commit, page_url, fetched_at, config_dir=None, **external):
        # config_dir is the folder declared connector paths resolve against (D100); it is not an add flag.
        seen.update(external)
        return {"copies": [], "commit": _commit_result()}

    monkeypatch.setattr(notebook_module, "add", fake_add)

    rc, _out, _ = _run(
        capsys, "add", "mail.eml", "--origin", "mail://mailbox/1", "--parent", "mail://mailbox/thread",
        "--title", "Q2 report", "--accessed-at", "2026-12-05T10:00:00+00:00",
    )

    assert rc == 0
    assert seen == {
        "origin": "mail://mailbox/1",
        "parent": "mail://mailbox/thread",
        "title": "Q2 report",
        "accessed_at": "2026-12-05T10:00:00+00:00",
        "primary": False,
    }


def test_scope_text_shows_the_all_scope_alone_and_lists_the_rest_otherwise():
    # The all scope covers every notebook, so its echo's notebook list is not printed beside it.
    echo_all = {"all": True, "projects": [{"name": "ACME-Q2"}, {"name": "Other"}]}
    assert cli._scope_text(echo_all) == "all"
    assert cli._scope_text({"projects": [{"name": "ACME-Q2"}], "global": True}) == "global, project ACME-Q2"
    assert cli._scope_text({}) == "none"
    assert cli._scope_text("not a mapping") == "?"



def test_add_outside_a_notebook_exits_one(outside_notebooks, capsys, monkeypatch):
    monkeypatch.setattr(notebook_module, "add", lambda *a, **k: pytest.fail("add must not run outside a notebook"))

    rc, out, err = _run(capsys, "add", "notes.md", "--no-commit")

    assert rc == 1
    assert "not inside a ragnart project" in err


def test_commit_exits_one_when_a_file_was_refused_or_failed(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    result = _commit_result(files=[
        _row("Resource-1", "indexed", "resources/a.md"),
        _row("Resource-2", "refused", "resources/b.pdf", "file is too large"),
    ])
    monkeypatch.setattr(notebook_module, "commit", lambda root, registry, config, **_kwargs: result)

    rc, out, _ = _run(capsys, "commit")

    assert rc == 1
    assert "Resource-1  indexed  resources/a.md" in out
    assert "Resource-2  refused  resources/b.pdf  [file is too large]" in out
    assert "commit ACME-Q2: indexed 1, refused 1, failed 0, pending 0, unchanged 0, deleted 0, format refused 0" in out


def test_commit_exits_zero_when_every_file_is_indexed(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    result = _commit_result(files=[_row("Resource-1", "indexed", "resources/a.md")])
    monkeypatch.setattr(notebook_module, "commit", lambda root, registry, config, **_kwargs: result)

    rc, _out, _ = _run(capsys, "commit")

    assert rc == 0


def test_commit_exits_one_when_the_deletion_phase_was_skipped(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())
    result = _commit_result(deletion_skipped="the marker now names id other")
    monkeypatch.setattr(notebook_module, "commit", lambda root, registry, config, **_kwargs: result)

    rc, out, _ = _run(capsys, "commit")

    assert rc == 1
    assert "-  deletion skipped  [the marker now names id other]" in out


def test_commit_lock_held_exits_75_through_the_notebook_logic(notebook_here, capsys, monkeypatch):
    # acquire_or_exit raises SystemExit(75) inside notebook.commit; the CLI does not catch it, so it reaches the caller.
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())

    def held(root, registry, config, **_kwargs):
        raise SystemExit(75)

    monkeypatch.setattr(notebook_module, "commit", held)

    with pytest.raises(SystemExit) as caught:
        cli.main(["commit"])

    assert caught.value.code == 75


def test_commit_with_the_registry_unreachable_exits_one(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())

    def unreachable(root, registry, config, **_kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(notebook_module, "commit", unreachable)

    rc, _out, err = _run(capsys, "commit")

    assert rc == 1
    assert "ragnart: refused: the registry could not be reached" in err


def test_commit_answered_by_the_registry_with_an_error_exits_one(notebook_here, capsys, monkeypatch):
    monkeypatch.setattr(cli, "load_config", lambda *args: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda config: _NoRegistry())

    def rejected(root, registry, config, **_kwargs):
        raise RegistryError(422, "bad key")

    monkeypatch.setattr(notebook_module, "commit", rejected)

    rc, _out, err = _run(capsys, "commit")

    assert rc == 1
    assert "ragnart: refused: the registry answered: registry answered HTTP 422: bad key" in err


def test_commit_outside_a_notebook_exits_one_without_a_registry(outside_notebooks, capsys, monkeypatch):
    monkeypatch.setattr(cli, "build_registry_client", lambda config: pytest.fail("no registry outside a notebook"))

    rc, _out, err = _run(capsys, "commit")

    assert rc == 1
    assert "not inside a ragnart project" in err


def test_build_registry_client_uses_the_nas_secret_and_the_registry_url(tmp_path):
    secret = tmp_path / "nas.secret"
    secret.write_text("a-secret-value\n", encoding="utf-8")
    config = {
        "sources": copy_test_catalogue(),
        "rag": {"nas_ingest": {"registry_url": "http://registry.example.test:8101", "secrets": {"nas": str(secret)}}},
    }

    client = cli.build_registry_client(config)

    # The repr names the registry only; the secret never appears in it.
    assert "registry.example.test" in repr(client)
    assert "a-secret-value" not in repr(client)


def test_build_registry_client_refuses_a_config_without_the_nas_settings():
    with pytest.raises(cli.FatalError, match="rag.nas_ingest"):
        cli.build_registry_client({})
    with pytest.raises(cli.FatalError, match="no path for source 'nas'"):
        cli.build_registry_client({
            "sources": copy_test_catalogue(),
            "rag": {"nas_ingest": {"registry_url": "http://registry.example.test:8101", "secrets": {}}},
        })


# ---------------------------------------------------------------------------
# --version
# ---------------------------------------------------------------------------

def _checkout_sha() -> str:
    """
    The short commit of the checkout the tests run from, as git reports it.

    Skips the test when the checkout is not a git repository (for example an unpacked archive), since the
    expected value does not exist there.
    """
    try:
        completed = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, check=False,
        )
    except OSError:
        pytest.skip("git is not available")
    if completed.returncode != 0 or not completed.stdout.strip():
        pytest.skip("the checkout is not a git repository")
    return completed.stdout.strip()


def test_version_prints_the_checkout_short_sha_and_returns_zero(capsys):
    rc, out, err = _run(capsys, "--version")
    assert rc == 0
    assert out == f"ragnart {_checkout_sha()}\n"
    assert err == ""


def test_version_is_answered_before_any_configuration_is_read(capsys, monkeypatch):
    # No configuration is named, and load_config is a tripwire: --version must not touch it.
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)

    def tripwire(*args, **kwargs):
        raise AssertionError("--version must not read the configuration")

    monkeypatch.setattr(cli, "load_config", tripwire)
    rc, out, _ = _run(capsys, "--version")
    assert rc == 0
    assert out.startswith("ragnart ")


@pytest.mark.parametrize("failure", [
    FileNotFoundError("git"),
    subprocess.TimeoutExpired(cmd="git", timeout=5),
    "nonzero",
    "empty",
])
def test_version_falls_back_to_unknown_when_git_fails(capsys, monkeypatch, failure):
    def fake_run(*args, **kwargs):
        if isinstance(failure, BaseException):
            raise failure
        if failure == "nonzero":
            return subprocess.CompletedProcess(args, 128, stdout="", stderr="fatal: not a git repository")
        return subprocess.CompletedProcess(args, 0, stdout="\n", stderr="")

    monkeypatch.setattr(cli.subprocess, "run", fake_run)
    rc, out, err = _run(capsys, "--version")
    assert rc == 0
    assert out == "ragnart unknown\n"
    assert err == ""


def test_version_is_listed_in_the_top_level_help(capsys):
    with pytest.raises(SystemExit) as info:
        cli.main(["--help"])
    assert info.value.code == 0
    assert "--version" in capsys.readouterr().out
