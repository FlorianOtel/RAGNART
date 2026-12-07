"""
Tests for the CLI's session stage write (ragnart/session_stage.py, called at the end of `ragnart add` and `ragnart
commit`): with CLAUDE_CODE_SESSION_ID (or OPENCODE_SESSION_ID) set, the session's state file records the workflow's
idle summary and the stage collapsed to done; without one, no file is created and the command's output and exit code
are those they were before the write existed. A failing write never changes the output or the exit code.

notebook.add and notebook.commit, the registry client and the configuration are replaced with canned results, so no
registry is contacted. The notebook folder is a placeholder (ACME-Q2) under tmp_path.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ragnart import cli, session_stage

NAME = "ACME-Q2"
EXIT_OK = 0
EXIT_REFUSED = 1


def _commit_result(indexed: int = 1, refused: int = 0) -> dict:
    """The dict notebook.commit returns, with one file row and the counts the printer reads."""
    rows = [{"path": "resources/a.md", "label": "Resource-1", "outcome": "indexed", "reason": None}]
    if refused:
        rows.append({"path": "resources/b.md", "label": "Resource-2", "outcome": "refused",
                     "reason": "file is too large"})
    return {
        "name": NAME,
        "id": "ACME-Q2-id",
        "path": "/nowhere/ACME-Q2",
        "files": rows,
        "unchanged": 0,
        "skipped": [],
        "deleted": [],
        "delete_failed": [],
        "format_refused": [],
        "deletion_skipped": None,
        "counts": {
            "indexed": indexed,
            "refused": refused,
            "failed": 0,
            "pending": 0,
            "unchanged": 0,
            "deleted": 0,
            "delete_failed": 0,
            "format_refused": 0,
        },
    }


@pytest.fixture
def stubbed_cli(tmp_path, monkeypatch):
    """Canned configuration, registry and notebook calls. The environment is not touched: the caller sets it."""
    monkeypatch.setattr(cli, "load_config", lambda _path: {})
    monkeypatch.setattr(cli, "build_registry_client", lambda _config: None)
    monkeypatch.setattr(cli, "_notebook_here", lambda: tmp_path / NAME)
    box = {"commit": _commit_result(), "add": None}
    monkeypatch.setattr(cli.notebook, "commit", lambda _root, _registry, _config: box["commit"])

    def fake_add(paths, root, registry, config, *, no_commit, page_url, fetched_at, **external):
        copies = [{"path": "resources/a.md", "label": "Resource-1", "outcome": "pending", "reason": None}]
        commit = None if no_commit else box["commit"]
        return {"copies": copies, "commit": commit}

    monkeypatch.setattr(cli.notebook, "add", fake_add)
    return box


@pytest.fixture
def cli_env(stubbed_cli, tmp_path, monkeypatch):
    """Canned calls (stubbed_cli); a state home under tmp_path; no session variables."""
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)
    state = tmp_path / "state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    return state, stubbed_cli


def _state_file(state: Path, sid: str) -> Path:
    return state / "ragnart" / "sessions" / f"{sid}.env"


def test_commit_with_a_session_records_the_idle_summary_and_stage_done(cli_env, monkeypatch, capsys):
    state, _box = cli_env
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-commit")
    code = cli.main(["commit"])
    assert code == EXIT_OK
    text = _state_file(state, "sess-commit").read_text(encoding="utf-8").splitlines()
    values = dict(line.split("=", 1) for line in text)
    assert values["LAST_WORKFLOW"] == '"commit"'
    assert values["LAST_SUMMARY"] == '"✓"'
    assert values["STAGE"] == '"done"'
    assert values["LAST_AT"].endswith('Z"')


def test_commit_output_and_exit_code_are_unchanged_by_the_write(cli_env, monkeypatch, capsys):
    state, _box = cli_env
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-commit")
    cli.main(["commit"])
    out = capsys.readouterr().out
    assert out == (
        "Resource-1  indexed  resources/a.md\n"
        "commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0\n"
    )


def test_a_refused_commit_records_a_cross_and_exits_as_before(cli_env, monkeypatch, capsys):
    state, box = cli_env
    box["commit"] = _commit_result(indexed=1, refused=1)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-refused")
    code = cli.main(["commit"])
    assert code == EXIT_REFUSED
    text = _state_file(state, "sess-refused").read_text(encoding="utf-8")
    assert 'LAST_SUMMARY="✗"' in text
    assert "Resource-2  refused  resources/b.md  [file is too large]" in capsys.readouterr().out


def test_add_with_a_session_records_add_and_its_commit_collapses_the_stage(cli_env, monkeypatch, tmp_path, capsys):
    state, _box = cli_env
    monkeypatch.setenv("OPENCODE_SESSION_ID", "oc-add")
    source = tmp_path / "a.md"
    source.write_text("alpha\n", encoding="utf-8")
    code = cli.main(["add", str(source)])
    assert code == EXIT_OK
    text = _state_file(state, "oc-add").read_text(encoding="utf-8")
    assert 'LAST_WORKFLOW="add"' in text
    assert 'LAST_SUMMARY="✓"' in text
    assert 'STAGE="done"' in text


def test_add_with_no_commit_still_records_add(cli_env, monkeypatch, tmp_path):
    state, _box = cli_env
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-nc")
    source = tmp_path / "a.md"
    source.write_text("alpha\n", encoding="utf-8")
    assert cli.main(["add", "--no-commit", str(source)]) == EXIT_OK
    assert 'LAST_WORKFLOW="add"' in _state_file(state, "sess-nc").read_text(encoding="utf-8")


def test_without_a_session_id_no_file_is_written_and_the_output_is_the_same(cli_env, capsys):
    state, _box = cli_env
    code = cli.main(["commit"])
    assert code == EXIT_OK
    assert capsys.readouterr().out == (
        "Resource-1  indexed  resources/a.md\n"
        "commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0\n"
    )
    assert not state.exists()


def test_an_unusable_state_directory_never_changes_the_command(cli_env, monkeypatch, tmp_path, capsys):
    state, _box = cli_env
    blocker = tmp_path / "blocker"
    blocker.write_text("a file, not a folder\n", encoding="utf-8")
    monkeypatch.setenv("XDG_STATE_HOME", str(blocker))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-blocked")
    code = cli.main(["commit"])
    assert code == EXIT_OK
    assert capsys.readouterr().out.endswith("deleted 0, format refused 0\n")


# The isolation regression: the autouse fixture (tests/conftest.py) keeps these tests out of the operator's live
# session state, even when the shell that runs pytest has a session id. HOME is a tmp folder, so a write to the
# default state home (~/.local/state) would show up under it.

@pytest.fixture
def home_dir(tmp_path, monkeypatch) -> Path:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    return home


def test_a_session_write_lands_only_in_the_isolated_state_home(stubbed_cli, isolated_session_state, home_dir,
                                                               tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-iso-commit")
    source = tmp_path / "a.md"
    source.write_text("alpha\n", encoding="utf-8")
    assert cli.main(["commit"]) == EXIT_OK
    assert cli.main(["add", str(source)]) == EXIT_OK
    assert not (home_dir / ".local" / "state").exists()
    written = sorted(path.name for path in isolated_session_state.rglob("*") if path.is_file())
    assert written == ["sess-iso-commit.env"]
    assert 'LAST_WORKFLOW="add"' in _state_file(isolated_session_state, "sess-iso-commit").read_text(encoding="utf-8")


def test_with_no_session_id_nothing_is_written_anywhere(stubbed_cli, isolated_session_state, home_dir,
                                                        tmp_path, capsys):
    assert "CLAUDE_CODE_SESSION_ID" not in os.environ
    assert "OPENCODE_SESSION_ID" not in os.environ
    source = tmp_path / "a.md"
    source.write_text("alpha\n", encoding="utf-8")
    assert cli.main(["commit"]) == EXIT_OK
    assert cli.main(["add", str(source)]) == EXIT_OK
    assert not isolated_session_state.exists()
    assert not (home_dir / ".local" / "state").exists()
    assert not any(path.is_file() for path in home_dir.rglob("*"))


def test_a_session_id_set_by_the_test_writes_only_under_the_fixture_state_home(stubbed_cli, isolated_session_state,
                                                                               home_dir, monkeypatch):
    monkeypatch.setenv("OPENCODE_SESSION_ID", "oc-iso-commit")
    assert cli.main(["commit"]) == EXIT_OK
    assert _state_file(isolated_session_state, "oc-iso-commit").exists()
    assert not (home_dir / ".local" / "state").exists()
    assert not any(path.is_file() for path in home_dir.rglob("*"))


# ---- the session id from the environment: under OpenCode the OpenCode id wins ----------------------------------------

@pytest.fixture
def no_session_env(monkeypatch):
    for name in ("OPENCODE", "CLAUDE_CODE_SESSION_ID", "OPENCODE_SESSION_ID"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_session_id_under_opencode_is_the_opencode_id_over_an_inherited_claude_code_id(no_session_env):
    no_session_env.setenv("OPENCODE", "1")
    no_session_env.setenv("CLAUDE_CODE_SESSION_ID", "stray-claude")
    no_session_env.setenv("OPENCODE_SESSION_ID", "oc-live")
    assert session_stage.session_id() == "oc-live"


def test_session_id_without_opencode_keeps_claude_code_first(no_session_env):
    no_session_env.setenv("CLAUDE_CODE_SESSION_ID", "cc-live")
    no_session_env.setenv("OPENCODE_SESSION_ID", "oc-other")
    assert session_stage.session_id() == "cc-live"


def test_session_id_under_opencode_without_an_opencode_id_falls_back_to_claude_code(no_session_env):
    no_session_env.setenv("OPENCODE", "1")
    no_session_env.setenv("CLAUDE_CODE_SESSION_ID", "cc-live")
    no_session_env.setenv("OPENCODE_SESSION_ID", "")
    assert session_stage.session_id() == "cc-live"


def test_session_id_takes_the_opencode_id_alone_without_the_flag(no_session_env):
    no_session_env.setenv("OPENCODE_SESSION_ID", "oc-only")
    assert session_stage.session_id() == "oc-only"


def test_session_id_under_opencode_with_an_unusable_id_is_none(no_session_env):
    no_session_env.setenv("OPENCODE", "1")
    no_session_env.setenv("CLAUDE_CODE_SESSION_ID", "cc-live")
    no_session_env.setenv("OPENCODE_SESSION_ID", "../escape")
    assert session_stage.session_id() is None
