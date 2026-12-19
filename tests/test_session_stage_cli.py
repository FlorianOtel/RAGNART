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
    monkeypatch.setattr(cli.notebook, "commit", lambda _root, _registry, _config, **_kwargs: box["commit"])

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


# ---------------------------------------------------------------------------
# ragnart status: the session's notebook against the folder the command runs in (A3)
#
# The session state lives under tmp_path (XDG_STATE_HOME). The notebook folders are real (marker and index written by
# hand), so notebook.where reads them. The project view and the queue view are stubbed: only the warning is under test.
# ---------------------------------------------------------------------------

UNCLEAR = "ragnart: notebook unclear: session state says {stated}, this folder is {here}\n"


class _ClosableStub:
    """Stands in for the read-only queue database that the queue view of status opens and closes."""

    def close(self) -> None:
        return None


def _notebook_folder(root: Path, name: str, *, with_index: bool = True) -> Path:
    """A minimal notebook folder at `root` (marker, managed folders, index unless `with_index` is False)."""
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    for sub in ("resources", "collateral", "inbox"):
        (root / sub).mkdir()
    (root / ".ragnart" / "project.toml").write_text(
        f'format = 1\nname = "{name}"\nid = "11111111-2222-3333-4444-555555555555"\ngrounding = "strict"\n',
        encoding="utf-8",
    )
    if with_index:
        (root / ".ragnart" / "index.json").write_text(
            '{"format": 2, "registry": "home", "next": {"Resource": 1, "Collateral": 1}, "items": []}',
            encoding="utf-8",
        )
    return root


@pytest.fixture
def status_session(no_session_env, tmp_path, monkeypatch):
    """A session id of 'sess-status', a state home under tmp_path, and stubs for the views and the configuration."""
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "sess-status")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(cli, "_print_project_view", lambda root, header: EXIT_OK)
    monkeypatch.setattr(cli, "load_config", lambda _path: {"registry": {"name": "home"}, "rag": {"qdrant_url": "x"}})
    monkeypatch.setattr(cli, "open_queue_read_only", lambda config, name: _ClosableStub())
    monkeypatch.setattr(cli, "print_status", lambda *args, **kwargs: None)
    return monkeypatch


def _state_names(monkeypatch, mode: str, path: Path | None) -> None:
    """Write the session's state: MODE, and NOTEBOOK_PATH when a path is given."""
    values = [("MODE", mode)]
    if path is not None:
        values.append(("NOTEBOOK_PATH", str(path)))
    session_stage.set_state("sess-status", values)


def test_status_in_the_notebook_the_state_names_prints_nothing(status_session, tmp_path, capsys):
    folder = _notebook_folder(tmp_path / "ACME-Q2", "ACME-Q2")
    _state_names(status_session, "notebook", folder)
    status_session.setattr(cli, "logical_cwd", lambda: str(folder / "resources"))

    code = cli.main(["status"])

    captured = capsys.readouterr()
    assert code == EXIT_OK
    assert captured.err == ""


def test_status_in_another_notebook_names_both_and_exits_as_before(status_session, tmp_path, capsys):
    stated = _notebook_folder(tmp_path / "ACME-Q2", "ACME-Q2")
    here = _notebook_folder(tmp_path / "BETA-1", "BETA-1")
    _state_names(status_session, "notebook", stated)
    status_session.setattr(cli, "logical_cwd", lambda: str(here))

    code = cli.main(["status"])

    captured = capsys.readouterr()
    assert code == EXIT_OK
    assert captured.err == UNCLEAR.format(stated=stated, here=here)


def test_status_outside_any_notebook_names_the_state_and_exits_as_before(status_session, tmp_path, capsys):
    stated = _notebook_folder(tmp_path / "ACME-Q2", "ACME-Q2")
    plain = tmp_path / "plain"
    plain.mkdir()
    _state_names(status_session, "notebook", stated)
    status_session.setattr(cli, "logical_cwd", lambda: str(plain))

    code = cli.main(["status"])

    captured = capsys.readouterr()
    assert code == EXIT_OK
    assert captured.err == UNCLEAR.format(stated=stated, here="outside any notebook")


def test_status_compares_the_notebook_by_its_real_path(status_session, tmp_path, capsys):
    folder = _notebook_folder(tmp_path / "ACME-Q2", "ACME-Q2")
    link = tmp_path / "linked"
    link.symlink_to(folder, target_is_directory=True)
    _state_names(status_session, "notebook", folder)
    status_session.setattr(cli, "logical_cwd", lambda: str(link / "resources"))

    code = cli.main(["status"])

    assert code == EXIT_OK
    assert capsys.readouterr().err == ""


def test_status_with_no_session_id_prints_nothing_even_with_a_notebook_state_file(status_session, tmp_path, capsys):
    stated = _notebook_folder(tmp_path / "ACME-Q2", "ACME-Q2")
    plain = tmp_path / "plain"
    plain.mkdir()
    _state_names(status_session, "notebook", stated)
    status_session.delenv("CLAUDE_CODE_SESSION_ID")
    status_session.setattr(cli, "logical_cwd", lambda: str(plain))

    code = cli.main(["status"])

    assert code == EXIT_OK
    assert capsys.readouterr().err == ""


def test_status_with_no_state_file_prints_nothing(status_session, tmp_path, capsys):
    plain = tmp_path / "plain"
    plain.mkdir()
    status_session.setattr(cli, "logical_cwd", lambda: str(plain))

    code = cli.main(["status"])

    assert code == EXIT_OK
    assert capsys.readouterr().err == ""


def test_status_with_a_registry_mode_state_prints_nothing(status_session, tmp_path, capsys):
    plain = tmp_path / "plain"
    plain.mkdir()
    _state_names(status_session, "registry", None)
    status_session.setattr(cli, "logical_cwd", lambda: str(plain))

    code = cli.main(["status"])

    assert code == EXIT_OK
    assert capsys.readouterr().err == ""


def test_status_in_a_notebook_whose_index_is_unreadable_prints_nothing_extra(status_session, tmp_path, capsys):
    stated = _notebook_folder(tmp_path / "ACME-Q2", "ACME-Q2")
    broken = _notebook_folder(tmp_path / "BETA-1", "BETA-1", with_index=False)
    _state_names(status_session, "notebook", stated)
    status_session.setattr(cli, "logical_cwd", lambda: str(broken))

    code = cli.main(["status"])

    assert code == EXIT_OK
    assert capsys.readouterr().err == ""
