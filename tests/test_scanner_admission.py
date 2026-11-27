"""
Tests for the admission policy in the shared scanner walks (design §2.4.2): scan_nfs_roots and
collect_claude_session_winners.

Two groups:
  - home equivalence: with the default policy (no denied real path, symlinks followed) the scan admits exactly
    what a plain followlinks walk reaches, and logs no refusal;
  - refusal: a denied real path, or a symbolic link that leaves the real roots under 'refuse', is excluded from
    the scan result, and the refusal is logged with the path, the real path and the reason.

Every tree is built under tmp_path. No real path or host is used, and no network, Qdrant or NAS is contacted.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pytest

from conftest import copy_test_catalogue
from ragnart.catalogue import CONNECTOR_CLAUDE_CODE, CONNECTOR_FILESYSTEM
from ragnart.scanner import (
    _Admission,
    _admission_verdict,
    _is_under,
    collect_claude_session_winners,
    is_includable,
    scan_nfs_roots,
)
from ragnart.state import StateDB

INCLUDE = [".md", ".pdf", ".txt"]
CLAUDE_UUID = "11111111-1111-1111-1111-111111111111"
CLAUDE_UUID_2 = "22222222-2222-2222-2222-222222222222"
MTIME = 1_700_000_000.0


def _write(path, text: str = "x") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _nfs_tree(base: Path, cycle: bool = False) -> dict[str, Path]:
    """
    A NAS-shaped tree under base/nas, with a directory outside it at base/outside.
      nas/a.md, nas/sub/b.txt, nas/sub/deep/c.pdf          plain files
      nas/linkdir      -> outside                          a symlinked directory leaving the root
      nas/linkfile.md  -> outside/secret.md                a symlinked file leaving the root
      nas/sub/loop     -> nas                              a cycle (only when cycle=True)
    """
    nas = base / "nas"
    outside = base / "outside"
    _write(str(nas / "a.md"))
    _write(str(nas / "sub" / "b.txt"))
    _write(str(nas / "sub" / "deep" / "c.pdf"))
    _write(str(outside / "secret.md"))
    _write(str(outside / "dir" / "e.md"))
    os.symlink(outside, nas / "linkdir")
    os.symlink(outside / "secret.md", nas / "linkfile.md")
    if cycle:
        os.symlink(nas, nas / "sub" / "loop")
    return {"nas": nas, "outside": outside}


def _nfs_config(root, deny: list[str] | None = None, policy: str | None = None) -> dict:
    """A catalogue with one filesystem source, carrying the admission keys when given."""
    sources = copy_test_catalogue()
    entry = sources["nas"]
    if deny is not None:
        entry["deny_real_paths"] = deny
    if policy is not None:
        entry["symlinks_outside_roots"] = policy
    return {
        "sources": sources,
        "rag": {"scanner": {"include_extensions": list(INCLUDE)}},
        "users": {"tester@example.com": {"owner": "tester", "nfs_roots": [str(root)]}},
    }


def _scan(state_dir: Path, config, user_filter: str = "tester") -> tuple[dict, set[str]]:
    """Run the real scanner with a real StateDB kept under state_dir. Return (result, admitted paths)."""
    state_dir.mkdir(parents=True, exist_ok=True)
    state_db = StateDB(str(state_dir / "rag_state.db"))
    try:
        result = scan_nfs_roots(state_db, config, user_filter=user_filter)
        admitted = {row["file_path"] for row in state_db._conn.execute("SELECT file_path FROM ingestion_queue")}
    finally:
        state_db.close()
    return result, admitted


def _real(paths) -> set[str]:
    """The real path of each path, so that two walks can be compared without caring which link reached a file."""
    return {os.path.realpath(p) for p in paths}


def _plain_followlinks_walk(root: Path) -> set[str]:
    """
    The pre-admission scan, reimplemented: a plain os.walk with followlinks=True, the same real-directory and
    real-file dedup as scan_nfs_roots, and the same whitelist. Returns the real paths it admits.
    """
    seen_dirs: set[str] = set()
    seen_files: set[str] = set()
    found: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(str(root), topdown=True, followlinks=True):
        real_dir = os.path.realpath(dirpath)
        if real_dir in seen_dirs:
            dirnames.clear()
            continue
        seen_dirs.add(real_dir)
        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            if not is_includable(filepath, frozenset(INCLUDE)):
                continue
            real_file = os.path.realpath(filepath)
            if real_file in seen_files:
                continue
            seen_files.add(real_file)
            found.add(real_file)
    return found


def _refusals(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("Admission refused")]


# ----------------------------------------------------------------------------
# Home equivalence: the default policy changes nothing
# ----------------------------------------------------------------------------

def test_default_policy_admits_exactly_what_a_followlinks_walk_reaches(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    trees = _nfs_tree(tmp_path, cycle=True)

    result, admitted = _scan(tmp_path / "state", _nfs_config(trees["nas"]))

    expected = _plain_followlinks_walk(trees["nas"])
    assert _real(admitted) == expected
    assert result["scanned"] == len(admitted) == len(result["existing_paths"])
    assert result["existing_paths"] == admitted
    # The symlinked directory is followed, so a file under the outside directory is admitted through it.
    assert any(p.endswith(os.path.join("linkdir", "dir", "e.md")) for p in admitted)
    assert _refusals(caplog) == []


def test_default_policy_is_the_same_as_an_explicit_empty_deny_list_and_follow(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    trees = _nfs_tree(tmp_path)

    _, implicit = _scan(tmp_path / "state-implicit", _nfs_config(trees["nas"]))
    _, explicit = _scan(tmp_path / "state-explicit", _nfs_config(trees["nas"], deny=[], policy="follow"))

    assert implicit == explicit
    assert _refusals(caplog) == []


def test_default_claude_walk_admits_every_copy_reached_through_a_symlink(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    root = tmp_path / "claude"
    _write(str(root / "p1" / f"{CLAUDE_UUID}.jsonl"))
    os.utime(root / "p1" / f"{CLAUDE_UUID}.jsonl", (MTIME, MTIME))
    outside = tmp_path / "outside"
    _write(str(outside / f"{CLAUDE_UUID_2}.jsonl"))
    os.utime(outside / f"{CLAUDE_UUID_2}.jsonl", (MTIME, MTIME))
    os.symlink(outside, root / "p2")

    winners = collect_claude_session_winners([{"path": str(root), "owner": "tester"}], copy_test_catalogue())

    assert set(winners.best) == {f"claude-session://{CLAUDE_UUID}", f"claude-session://{CLAUDE_UUID_2}"}
    assert winners.best[f"claude-session://{CLAUDE_UUID_2}"][1] == str(root / "p2" / f"{CLAUDE_UUID_2}.jsonl")
    assert _refusals(caplog) == []


# ----------------------------------------------------------------------------
# Refusal: denied real paths
# ----------------------------------------------------------------------------

def test_a_symlink_into_a_denied_real_path_is_refused_and_logged(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    trees = _nfs_tree(tmp_path)
    outside_real = os.path.realpath(trees["outside"])

    _, admitted = _scan(tmp_path / "state", _nfs_config(trees["nas"], deny=[str(trees["outside"])]))

    assert _real(admitted) == {os.path.realpath(trees["nas"] / "a.md"),
                               os.path.realpath(trees["nas"] / "sub" / "b.txt"),
                               os.path.realpath(trees["nas"] / "sub" / "deep" / "c.pdf")}
    refusals = _refusals(caplog)
    assert any(str(trees["nas"] / "linkdir") in r and outside_real in r and "denied" in r for r in refusals)
    assert any(str(trees["nas"] / "linkfile.md") in r and "denied" in r for r in refusals)


def test_a_denied_entry_is_compared_by_its_real_path(tmp_path, caplog):
    """The deny entry is a symlink to the outside directory: its real path is what is denied."""
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    trees = _nfs_tree(tmp_path)
    alias = tmp_path / "alias"
    os.symlink(trees["outside"], alias)

    _, admitted = _scan(tmp_path / "state", _nfs_config(trees["nas"], deny=[str(alias)]))

    outside_real = os.path.realpath(trees["outside"])
    assert not any(p == outside_real or p.startswith(outside_real + os.sep) for p in _real(admitted))
    assert len(_refusals(caplog)) >= 2


def test_denial_is_by_whole_path_component_not_text_prefix(tmp_path):
    """A denied '/x/outside' does not refuse '/x/outside2'."""
    assert _is_under(str(tmp_path / "outside" / "f.md"), str(tmp_path / "outside"))
    assert _is_under(str(tmp_path / "outside"), str(tmp_path / "outside"))
    assert not _is_under(str(tmp_path / "outside2" / "f.md"), str(tmp_path / "outside"))
    assert _is_under("/anything", "/")


def test_a_directory_refused_by_policy_is_never_entered(tmp_path, caplog):
    """A file that only a refused directory reaches is absent, and the refused directory is named once."""
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    trees = _nfs_tree(tmp_path)
    _write(str(trees["outside"] / "dir" / "only-here.txt"))

    _, admitted = _scan(tmp_path / "state", _nfs_config(trees["nas"], deny=[str(trees["outside"])]))

    assert not any(p.endswith("only-here.txt") for p in admitted)
    assert sum(1 for r in _refusals(caplog) if str(trees["nas"] / "linkdir") in r) == 1


# ----------------------------------------------------------------------------
# Refusal: symbolic links that leave the real roots, under 'refuse'
# ----------------------------------------------------------------------------

def test_refuse_policy_excludes_links_that_leave_the_real_roots(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    trees = _nfs_tree(tmp_path)

    _, admitted = _scan(tmp_path / "state", _nfs_config(trees["nas"], policy="refuse"))

    assert _real(admitted) == {os.path.realpath(trees["nas"] / "a.md"),
                               os.path.realpath(trees["nas"] / "sub" / "b.txt"),
                               os.path.realpath(trees["nas"] / "sub" / "deep" / "c.pdf")}
    refusals = _refusals(caplog)
    assert any(str(trees["nas"] / "linkdir") in r and "outside the real roots" in r for r in refusals)
    assert any(str(trees["nas"] / "linkfile.md") in r and "outside the real roots" in r for r in refusals)


def test_refuse_policy_admits_a_link_that_stays_inside_the_roots(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    trees = _nfs_tree(tmp_path)
    os.symlink(trees["nas"] / "sub", trees["nas"] / "inner")

    _, admitted = _scan(tmp_path / "state", _nfs_config(trees["nas"], policy="refuse"))

    assert _real(admitted) >= {os.path.realpath(trees["nas"] / "sub" / "b.txt")}
    assert not any("inner" in r for r in _refusals(caplog))


def test_admission_verdict_for_a_plain_path_is_admitted_under_any_policy(tmp_path):
    plain = tmp_path / "nas" / "a.md"
    _write(str(plain))
    roots = [str(tmp_path / "nas")]
    assert _admission_verdict(str(plain), _Admission(roots, [], "refuse")) == (True, None)
    assert _admission_verdict(str(plain), _Admission(roots, [str(tmp_path / "x")], "follow")) == (True, None)


def test_home_defaults_resolve_and_stat_nothing(tmp_path, monkeypatch):
    """The home fast path does no realpath and no stat, so a walk under the defaults costs what it did before."""
    def forbidden(*_args, **_kwargs):
        raise AssertionError("the home defaults must not resolve or stat any path")

    plain = tmp_path / "nas" / "a.md"
    _write(str(plain))
    admission = _Admission([str(tmp_path / "nas")], [], "follow")
    monkeypatch.setattr(os.path, "realpath", forbidden)
    monkeypatch.setattr(os, "stat", forbidden)
    assert _admission_verdict(str(plain), admission) == (True, None)


def test_a_sibling_whose_name_starts_with_a_denied_name_is_admitted(tmp_path, caplog):
    """Denied '<base>/outside' does not refuse the real sibling '<base>/outside2', even though its text starts the same."""
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    trees = _nfs_tree(tmp_path)
    sibling = tmp_path / "outside2"
    _write(str(sibling / "kept.md"))
    os.symlink(sibling, trees["nas"] / "linksib")

    _, admitted = _scan(tmp_path / "state", _nfs_config(trees["nas"], deny=[str(trees["outside"])]))

    assert any(p.endswith(os.path.join("linksib", "kept.md")) for p in admitted)
    assert not any("secret" in p for p in admitted)
    assert not any("linksib" in r for r in _refusals(caplog))


def _case_insensitive(directory: Path) -> bool:
    """True when the filesystem holding directory matches names regardless of case (APFS by default on macOS)."""
    (directory / "RagnartCaseProbe").write_text("x", encoding="utf-8")
    return os.path.exists(str(directory / "ragnartcaseprobe"))


def test_a_link_spelled_with_other_case_into_a_denied_dir_is_refused(tmp_path, caplog):
    """On a case-insensitive filesystem the link target differs from the denied path only in case. Text alone misses it."""
    if not _case_insensitive(tmp_path):
        pytest.skip("the filesystem under tmp_path is case-sensitive")
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    nas = tmp_path / "nas"
    outside = tmp_path / "OutsideDir"
    _write(str(nas / "a.md"))
    _write(str(outside / "secret.md"))
    alt_spelling = str(outside).lower()
    assert alt_spelling != str(outside)
    os.symlink(alt_spelling, nas / "linkdir")

    _, admitted = _scan(tmp_path / "state", _nfs_config(nas, deny=[str(outside)]))

    assert not any("secret" in p for p in admitted)
    assert any(p.endswith("a.md") for p in admitted)
    assert any(str(nas / "linkdir") in r and "denied" in r for r in _refusals(caplog))


def test_a_case_variant_denied_entry_refuses_the_real_directory(tmp_path, caplog):
    """The denied entry is spelled in other case than the real directory: identity, not text, decides."""
    if not _case_insensitive(tmp_path):
        pytest.skip("the filesystem under tmp_path is case-sensitive")
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    nas = tmp_path / "nas"
    outside = tmp_path / "OutsideDir"
    _write(str(nas / "a.md"))
    _write(str(outside / "secret.md"))
    os.symlink(outside, nas / "linkdir")

    _, admitted = _scan(tmp_path / "state", _nfs_config(nas, deny=[str(outside).lower()]))

    assert not any("secret" in p for p in admitted)
    assert any(str(nas / "linkdir") in r and "denied" in r for r in _refusals(caplog))


def test_a_denied_path_that_does_not_exist_matches_by_text_only(tmp_path):
    """No object to compare with, so only the text of the denied path can refuse a path."""
    missing = tmp_path / "never-created"
    admission = _Admission([str(tmp_path)], [str(missing)], "follow")
    assert admission.denied[0].stat is None
    assert _admission_verdict(str(tmp_path / "never-created" / "f.md"), admission)[0] is False
    assert _admission_verdict(str(tmp_path / "never-created2" / "f.md"), admission) == (True, None)


def test_a_link_into_another_owners_root_is_admitted_under_refuse(tmp_path, caplog):
    """user_filter narrows the walk to owner A, but the real roots are every root: B's root is inside."""
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    root_a = tmp_path / "nas-a"
    root_b = tmp_path / "nas-b"
    _write(str(root_a / "a.md"))
    _write(str(root_b / "shared-b.md"))
    os.symlink(root_b / "shared-b.md", root_a / "into-b.md")
    config = {
        "sources": copy_test_catalogue(),
        "rag": {"scanner": {"include_extensions": list(INCLUDE)}},
        "users": {
            "a@example.com": {"owner": "owner-a", "nfs_roots": [str(root_a)]},
            "b@example.com": {"owner": "owner-b", "nfs_roots": [str(root_b)]},
        },
    }
    config["sources"]["nas"]["symlinks_outside_roots"] = "refuse"

    _, admitted = _scan(tmp_path / "state", config, user_filter="owner-a")

    assert str(root_a / "into-b.md") in admitted
    assert not any(p.startswith(str(root_b)) for p in admitted)
    assert _refusals(caplog) == []


# ----------------------------------------------------------------------------
# Refusal: the Claude walk
# ----------------------------------------------------------------------------

def _claude_catalogue(deny: list[str] | None = None, policy: str | None = None) -> dict:
    catalogue = copy_test_catalogue()
    for entry in catalogue.values():
        if entry["connector"] == CONNECTOR_CLAUDE_CODE:
            if deny is not None:
                entry["deny_real_paths"] = deny
            if policy is not None:
                entry["symlinks_outside_roots"] = policy
    return catalogue


def test_claude_walk_does_not_enter_a_denied_directory(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    root = tmp_path / "claude"
    _write(str(root / "p1" / f"{CLAUDE_UUID}.jsonl"))
    outside = tmp_path / "outside"
    _write(str(outside / f"{CLAUDE_UUID_2}.jsonl"))
    os.symlink(outside, root / "p2")

    winners = collect_claude_session_winners(
        [{"path": str(root), "owner": "tester"}], _claude_catalogue(deny=[str(outside)]),
    )

    assert set(winners.best) == {f"claude-session://{CLAUDE_UUID}"}
    assert any(str(root / "p2") in r and os.path.realpath(outside) in r and "denied" in r for r in _refusals(caplog))


def test_a_refused_copy_cannot_win_but_an_admitted_copy_of_the_same_session_can(tmp_path, caplog):
    """The newest copy is a link into a denied directory. The older admitted copy is the one that is kept."""
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    root = tmp_path / "claude"
    admitted_copy = root / "p1" / f"{CLAUDE_UUID}.jsonl"
    _write(str(admitted_copy))
    os.utime(admitted_copy, (MTIME, MTIME))
    outside = tmp_path / "outside"
    refused_copy_target = outside / f"{CLAUDE_UUID}.jsonl"
    _write(str(refused_copy_target))
    os.utime(refused_copy_target, (MTIME + 100, MTIME + 100))
    refused_copy = root / "p3" / f"{CLAUDE_UUID}.jsonl"
    refused_copy.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(refused_copy_target, refused_copy)

    winners = collect_claude_session_winners(
        [{"path": str(root), "owner": "tester"}], _claude_catalogue(deny=[str(outside)]),
    )

    assert winners.best == {f"claude-session://{CLAUDE_UUID}": (MTIME, str(admitted_copy), "tester")}
    assert any(str(refused_copy) in r and "denied" in r for r in _refusals(caplog))


def test_claude_walk_refuse_policy_excludes_a_link_that_leaves_the_roots(tmp_path, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.scanner")
    root = tmp_path / "claude"
    _write(str(root / "p1" / f"{CLAUDE_UUID}.jsonl"))
    outside = tmp_path / "outside"
    _write(str(outside / f"{CLAUDE_UUID_2}.jsonl"))
    os.symlink(outside, root / "p2")

    winners = collect_claude_session_winners(
        [{"path": str(root), "owner": "tester"}], _claude_catalogue(policy="refuse"),
    )

    assert set(winners.best) == {f"claude-session://{CLAUDE_UUID}"}
    assert any(str(root / "p2") in r and "outside the real roots" in r for r in _refusals(caplog))


def test_claude_walk_without_a_claude_source_or_roots_does_not_consult_the_catalogue(tmp_path):
    """Nothing to walk, so an absent claude_code source is not an error (the rebuild and the scan run it every time)."""
    catalogue = {"nas": copy_test_catalogue()["nas"]}
    assert catalogue["nas"]["connector"] == CONNECTOR_FILESYSTEM
    winners = collect_claude_session_winners([], catalogue)
    assert winners.best == {} and winners.walked_roots == [] and winners.unreachable_roots == []
