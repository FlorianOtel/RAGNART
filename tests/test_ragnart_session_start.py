"""
Tests for skills/ragnart/hooks/session-start.sh: inside a notebook (a folder with .ragnart/project.toml at it or above
it) the hook records the notebook in the session state and prints the context block; anywhere else it prints nothing
and writes nothing; it always exits 0. Notebooks are placeholders (ACME-Q2) under tmp_path.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK = REPO_ROOT / "skills" / "ragnart" / "hooks" / "session-start.sh"


def _notebook(root: Path, registry: str = "home") -> Path:
    (root / ".ragnart").mkdir(parents=True)
    (root / ".ragnart" / "project.toml").write_text(
        'format = 1\nname = "ACME-Q2"\nid = "ACME-Q2-id"\ngrounding = "strict"\ncapture = true\n', encoding="utf-8"
    )
    (root / ".ragnart" / "index.json").write_text(
        json.dumps({"format": 2, "registry": registry, "next": {"Resource": 1, "Collateral": 1}, "items": []}),
        encoding="utf-8",
    )
    (root / "resources").mkdir()
    return root


def _run(stdin: str, state: Path, home: Path, cwd: Path) -> subprocess.CompletedProcess:
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_STATE_HOME": str(state)}
    return subprocess.run(["/bin/bash", str(HOOK)], input=stdin, capture_output=True, text=True, env=env,
                          cwd=str(cwd), timeout=60)


@pytest.fixture
def sandbox(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    return tmp_path / "state", home


def test_inside_a_notebook_the_hook_prints_the_context_and_records_the_notebook(sandbox, tmp_path):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    stdin = json.dumps({"cwd": str(notebook / "resources"), "session_id": "sess-start", "source": "startup"})
    proc = _run(stdin, state, home, cwd=notebook)
    assert proc.returncode == 0
    assert proc.stdout == (
        f"RAGNART notebook: ACME-Q2 ({notebook}), registry home, grounding strict.\n"
        "Answer plain questions through /ragnart ask.\n"
    )
    text = (state / "ragnart" / "sessions" / "sess-start.env").read_text(encoding="utf-8")
    assert text.splitlines() == [
        'MODE="notebook"',
        'NOTEBOOK_NAME="ACME-Q2"',
        f'NOTEBOOK_PATH="{notebook}"',
        'REGISTRY="home"',
        'GROUNDING="strict"',
    ]


def test_outside_any_notebook_the_hook_is_silent_and_writes_nothing(sandbox, tmp_path):
    state, home = sandbox
    stdin = json.dumps({"cwd": str(home), "session_id": "sess-none"})
    proc = _run(stdin, state, home, cwd=home)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert not state.exists()


def test_a_bare_ragnart_folder_is_not_a_notebook(sandbox):
    state, home = sandbox
    (home / ".ragnart").mkdir()
    proc = _run(json.dumps({"cwd": str(home), "session_id": "sess-bare"}), state, home, cwd=home)
    assert (proc.returncode, proc.stdout) == (0, "")
    assert not state.exists()


def test_the_hook_takes_the_session_from_its_environment_when_it_is_set(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_STATE_HOME": str(state),
           "CLAUDE_CODE_SESSION_ID": "env-sess"}
    proc = subprocess.run(["/bin/bash", str(HOOK)], input=json.dumps({"cwd": str(notebook)}), capture_output=True,
                          text=True, env=env, timeout=60)
    assert proc.returncode == 0
    assert (state / "ragnart" / "sessions" / "env-sess.env").exists()


def test_garbage_on_stdin_is_silent_and_exits_zero(sandbox):
    state, home = sandbox
    proc = _run("not json at all", state, home, cwd=home)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
