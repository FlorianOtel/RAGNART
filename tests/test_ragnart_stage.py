"""
Tests for skills/ragnart/bin/ragnart-stage (the session state helper) and for its cross-check with
ragnart/session_stage.py (the CLI's writer): the exact file each subcommand writes, the escaping, atomic replacement,
the no-session no-op, the stale-file reaping, and that the two writers agree on one format.

The helper is run as a subprocess with a temporary XDG_STATE_HOME and a placeholder session id (ACME-Q2 is the only
notebook name used). No registry, network or ragnart CLI is involved.
"""

from __future__ import annotations

import os
import subprocess
import threading
import time
from pathlib import Path

import pytest

from ragnart import session_stage

REPO_ROOT = Path(__file__).resolve().parent.parent
STAGE = REPO_ROOT / "skills" / "ragnart" / "bin" / "ragnart-stage"
SESSION = "test123"


def _env(state_home: Path, home: Path, *, sid: str | None = SESSION, opencode: str | None = None,
         opencode_flag: bool = False) -> dict:
    """A minimal environment: PATH for find, date and mv, a temporary HOME and state home, and the session variables.
    opencode_flag sets OPENCODE=1, as OpenCode does for every shell it starts."""
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_STATE_HOME": str(state_home)}
    if sid is not None:
        env["CLAUDE_CODE_SESSION_ID"] = sid
    if opencode is not None:
        env["OPENCODE_SESSION_ID"] = opencode
    if opencode_flag:
        env["OPENCODE"] = "1"
    return env


def run_stage(args: list[str], state_home: Path, home: Path, **kwargs) -> subprocess.CompletedProcess:
    """Run the helper with `args` and return the completed process."""
    return subprocess.run(
        [str(STAGE), *args],
        env=_env(state_home, home, **kwargs),
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.fixture
def dirs(tmp_path):
    """A state home (not yet created) and a home folder, both under tmp_path."""
    home = tmp_path / "home"
    home.mkdir()
    return tmp_path / "state", home


def state_file(state_home: Path, sid: str = SESSION) -> Path:
    """The state file of a session under a state home."""
    return state_home / "ragnart" / "sessions" / f"{sid}.env"


def lines_of(path: Path) -> list[str]:
    """The lines of a state file, without the trailing newline."""
    return path.read_text(encoding="utf-8").splitlines()


def test_enter_notebook_writes_its_keys_in_order(dirs):
    state, home = dirs
    proc = run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home"], state, home)
    assert proc.returncode == 0
    assert proc.stdout == ""
    assert lines_of(state_file(state)) == [
        'MODE="notebook"',
        'NOTEBOOK_NAME="ACME-Q2"',
        'NOTEBOOK_PATH="/work/ACME-Q2"',
        'REGISTRY="home"',
        'GROUNDING="strict"',
    ]


def test_enter_notebook_takes_an_explicit_grounding(dirs):
    state, home = dirs
    run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home", "open"], state, home)
    assert 'GROUNDING="open"' in lines_of(state_file(state))


def test_enter_registry_writes_mode_registries_scope_and_default_grounding(dirs):
    state, home = dirs
    proc = run_stage(["enter-registry", "aws,home", "the echoed term"], state, home)
    assert proc.returncode == 0
    assert lines_of(state_file(state)) == [
        'MODE="registry"',
        'REGISTRIES="aws,home"',
        'SCOPE="the echoed term"',
        'GROUNDING="strict"',
    ]


def test_enter_registry_keeps_an_open_grounding_already_set_this_session(dirs):
    state, home = dirs
    run_stage(["grounding", "open"], state, home)
    run_stage(["enter-registry", "aws", "scope"], state, home)
    assert 'GROUNDING="open"' in lines_of(state_file(state))


def test_stage_writes_workflow_stages_and_current_stage(dirs):
    state, home = dirs
    run_stage(["stage", "ask", "query,search,collateral,answer", "search"], state, home)
    assert lines_of(state_file(state)) == [
        'WORKFLOW="ask"',
        'STAGES="query,search,collateral,answer"',
        'STAGE="search"',
    ]


def test_done_writes_the_idle_summary_and_collapses_the_stage(dirs):
    state, home = dirs
    run_stage(["stage", "ask", "query,search,answer", "search"], state, home)
    proc = run_stage(["done", "ask", "good_hits", "2", "·", "via", "Collateral-1"], state, home)
    assert proc.returncode == 0
    values = dict(line.split("=", 1) for line in lines_of(state_file(state)))
    assert values["STAGE"] == '"done"'
    assert values["LAST_WORKFLOW"] == '"ask"'
    assert values["LAST_SUMMARY"] == '"good_hits 2 · via Collateral-1"'
    assert values["LAST_AT"].startswith('"20') and values["LAST_AT"].endswith('Z"')
    assert values["WORKFLOW"] == '"ask"' and values["STAGE"] == '"done"'


def test_registry_result_uses_the_name_with_dashes_as_underscores(dirs):
    state, home = dirs
    run_stage(["registry-result", "my-reg", "good_hits 1"], state, home)
    run_stage(["registry-result", "aws", "no good hits"], state, home)
    assert lines_of(state_file(state)) == ['LAST_REG_my_reg="good_hits 1"', 'LAST_REG_aws="no good hits"']


def test_grounding_writes_only_grounding_and_refuses_other_values(dirs):
    state, home = dirs
    run_stage(["grounding", "open"], state, home)
    assert lines_of(state_file(state)) == ['GROUNDING="open"']
    bad = run_stage(["grounding", "loose"], state, home)
    assert bad.returncode == 2
    assert lines_of(state_file(state)) == ['GROUNDING="open"']


def test_a_second_write_replaces_the_line_in_place_and_keeps_the_others(dirs):
    state, home = dirs
    run_stage(["stage", "ask", "query,answer", "query"], state, home)
    run_stage(["grounding", "open"], state, home)
    run_stage(["stage", "ask", "query,answer", "answer"], state, home)
    assert lines_of(state_file(state)) == [
        'WORKFLOW="ask"',
        'STAGES="query,answer"',
        'STAGE="answer"',
        'GROUNDING="open"',
    ]


def test_exit_removes_the_state_file(dirs):
    state, home = dirs
    run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home"], state, home)
    assert state_file(state).exists()
    proc = run_stage(["exit"], state, home)
    assert proc.returncode == 0
    assert not state_file(state).exists()


def test_no_session_id_is_a_no_op_with_no_file_and_exit_zero(dirs):
    state, home = dirs
    proc = run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home"], state, home, sid=None)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert not state.exists()


def test_an_unusable_session_id_is_a_no_op(dirs):
    state, home = dirs
    proc = run_stage(["stage", "ask", "query", "query"], state, home, sid="../escape")
    assert (proc.returncode, proc.stdout) == (0, "")
    assert not state.exists()


def test_opencode_session_id_is_used_when_claude_code_has_none(dirs):
    state, home = dirs
    run_stage(["grounding", "open"], state, home, sid=None, opencode="oc-42")
    assert lines_of(state_file(state, "oc-42")) == ['GROUNDING="open"']


def test_values_with_quotes_backslashes_and_spaces_round_trip(dirs):
    state, home = dirs
    tricky = 'a "quoted" \\back slash $HOME `tick`'
    run_stage(["enter-notebook", "ACME-Q2", tricky, "home"], state, home)
    raw = lines_of(state_file(state))[2]
    assert raw == 'NOTEBOOK_PATH="a \\"quoted\\" \\\\back slash $HOME `tick`"'
    assert session_stage.read_state(state_file(state))["NOTEBOOK_PATH"] == tricky


def test_stale_state_files_are_reaped_on_a_write(dirs):
    state, home = dirs
    sessions = state / "ragnart" / "sessions"
    sessions.mkdir(parents=True)
    old = sessions / "old.env"
    old.write_text('MODE="notebook"\n', encoding="utf-8")
    eight_days = time.time() - 8 * 24 * 3600
    os.utime(old, (eight_days, eight_days))
    recent = sessions / "recent.env"
    recent.write_text('MODE="notebook"\n', encoding="utf-8")
    run_stage(["grounding", "open"], state, home)
    assert not old.exists()
    assert recent.exists()
    assert state_file(state).exists()


def test_a_reader_never_sees_a_partial_file_while_the_helper_writes(dirs):
    """Writes race a reader in a loop: every read is a whole file, with all of its keys, never a part of one."""
    state, home = dirs
    run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home"], state, home)
    target = state_file(state)
    expected = {"MODE", "NOTEBOOK_NAME", "NOTEBOOK_PATH", "REGISTRY", "GROUNDING"}
    failures: list[str] = []
    stop = threading.Event()

    def writer() -> None:
        for i in range(40):
            run_stage(["stage", "ask", "query,search,answer", "search"], state, home)
            run_stage(["done", "ask", f"good_hits {i}"], state, home)
        stop.set()

    thread = threading.Thread(target=writer)
    thread.start()
    reads = 0
    while not stop.is_set() or reads < 5:
        text = target.read_text(encoding="utf-8")
        reads += 1
        keys = {line.split("=", 1)[0] for line in text.splitlines() if "=" in line}
        if not text.endswith("\n") or not expected <= keys:
            failures.append(text)
            break
    thread.join()
    assert failures == []
    assert reads >= 5


def test_the_bash_writer_and_the_python_writer_agree_on_one_format(dirs, monkeypatch):
    state, home = dirs
    run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home"], state, home)
    run_stage(["done", "ask", "good_hits 2"], state, home)
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SESSION)
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)
    session_stage.write_stage_after("commit", "✓")
    values = session_stage.read_state(state_file(state))
    assert values["MODE"] == "notebook"
    assert values["NOTEBOOK_PATH"] == "/work/ACME-Q2"
    assert values["LAST_WORKFLOW"] == "commit"
    assert values["LAST_SUMMARY"] == "✓"
    assert values["STAGE"] == "done"
    # The bash helper then merges into the Python writer's file and keeps the keys it did not touch.
    run_stage(["grounding", "open"], state, home)
    after = session_stage.read_state(state_file(state))
    assert after["GROUNDING"] == "open" and after["LAST_WORKFLOW"] == "commit"
    assert 'GROUNDING="open"' in lines_of(state_file(state))


def test_python_escaping_matches_the_bash_escaping_on_the_same_value(dirs, monkeypatch):
    state, home = dirs
    value = 'x "y" \\z'
    run_stage(["registry-result", "aws", value], state, home)
    bash_line = lines_of(state_file(state))[0]
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    session_stage.set_state(SESSION, [("LAST_REG_aws", value)])
    assert lines_of(state_file(state)) == [bash_line]


def test_under_opencode_the_opencode_session_wins_over_an_inherited_claude_code_id(dirs):
    state, home = dirs
    # OpenCode's server can inherit a CLAUDE_CODE_SESSION_ID from the shell that launched it; the state must go to
    # the OpenCode session.
    proc = run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home"], state, home,
                     sid="stray-claude", opencode="oc-live", opencode_flag=True)
    assert proc.returncode == 0, proc.stderr
    assert state_file(state, "oc-live").is_file()
    assert not state_file(state, "stray-claude").exists()


def test_without_the_opencode_flag_the_claude_code_session_still_comes_first(dirs):
    state, home = dirs
    proc = run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home"], state, home,
                     sid=SESSION, opencode="oc-42")
    assert proc.returncode == 0, proc.stderr
    assert state_file(state, SESSION).is_file()
    assert not state_file(state, "oc-42").exists()


def test_under_opencode_the_bash_and_python_writers_agree_on_the_opencode_session(dirs, monkeypatch):
    state, home = dirs
    run_stage(["enter-notebook", "ACME-Q2", "/work/ACME-Q2", "home"], state, home,
              sid="stray-claude", opencode="oc-live", opencode_flag=True)
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    monkeypatch.setenv("OPENCODE", "1")
    monkeypatch.setenv("OPENCODE_SESSION_ID", "oc-live")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "stray-claude")
    session_stage.write_stage_after("commit", "\u2713")
    values = session_stage.read_state(state_file(state, "oc-live"))
    assert values["MODE"] == "notebook"
    assert values["LAST_WORKFLOW"] == "commit"
    assert not state_file(state, "stray-claude").exists()
