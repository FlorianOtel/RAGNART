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


# ---------------------------------------------------------------------------
# The notebook's Claude Code permissions (D70): written when absent, never overwritten
# ---------------------------------------------------------------------------

TEMPLATE = REPO_ROOT / "skills" / "ragnart" / "hooks" / "notebook-settings.local.json"
EXPECTED_RULES = {
    "permissions": {
        "allow": ["Bash(ragnart *)", "Bash(mv *)", "Bash(cp *)", "Bash(mkdir *)", "Bash(ls *)", "Bash(cd *)"],
        "ask": ["Bash(rm *)"],
    }
}


def _start_in(notebook: Path, state: Path, home: Path) -> subprocess.CompletedProcess:
    return _run(json.dumps({"cwd": str(notebook), "session_id": "sess-perm"}), state, home, cwd=notebook)


def test_the_template_is_valid_json_with_exactly_the_agreed_rules():
    assert json.loads(TEMPLATE.read_text(encoding="utf-8")) == EXPECTED_RULES


def test_a_notebook_without_the_settings_file_gets_the_template(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")

    proc = _start_in(notebook, state, home)

    assert proc.returncode == 0
    settings = notebook / ".claude" / "settings.local.json"
    assert json.loads(settings.read_text(encoding="utf-8")) == EXPECTED_RULES
    assert settings.read_bytes() == TEMPLATE.read_bytes()
    assert sorted(p.name for p in (notebook / ".claude").iterdir()) == ["settings.local.json"]
    assert proc.stdout.startswith(f"RAGNART notebook: ACME-Q2 ({notebook}), registry home, grounding strict.\n")


def test_an_existing_valid_settings_file_is_left_byte_identical(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    (notebook / ".claude").mkdir()
    own = b'{"permissions": {"allow": ["Bash(git status)"]}}\n'
    (notebook / ".claude" / "settings.local.json").write_bytes(own)

    proc = _start_in(notebook, state, home)

    assert proc.returncode == 0
    assert (notebook / ".claude" / "settings.local.json").read_bytes() == own
    assert sorted(p.name for p in (notebook / ".claude").iterdir()) == ["settings.local.json"]


def test_an_existing_malformed_settings_file_is_left_byte_identical(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    (notebook / ".claude").mkdir()
    broken = b'{"permissions": {"allow": [ this is not json\n'
    (notebook / ".claude" / "settings.local.json").write_bytes(broken)

    proc = _start_in(notebook, state, home)

    assert proc.returncode == 0
    assert (notebook / ".claude" / "settings.local.json").read_bytes() == broken


def test_a_symlink_at_the_settings_path_is_left_alone(sandbox, tmp_path):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    (notebook / ".claude").mkdir()
    elsewhere = tmp_path / "elsewhere.json"
    elsewhere.write_text("{}\n", encoding="utf-8")
    link = notebook / ".claude" / "settings.local.json"
    link.symlink_to(elsewhere)

    proc = _start_in(notebook, state, home)

    assert proc.returncode == 0
    assert link.is_symlink() and os.readlink(link) == str(elsewhere)
    assert elsewhere.read_text(encoding="utf-8") == "{}\n"


def test_a_dangling_symlink_at_the_settings_path_is_left_alone(sandbox, tmp_path):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    (notebook / ".claude").mkdir()
    missing = tmp_path / "not-there.json"
    link = notebook / ".claude" / "settings.local.json"
    link.symlink_to(missing)

    proc = _start_in(notebook, state, home)

    assert proc.returncode == 0
    assert link.is_symlink() and os.readlink(link) == str(missing)
    assert not missing.exists()


def test_a_directory_at_the_settings_path_is_left_alone(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    (notebook / ".claude" / "settings.local.json").mkdir(parents=True)

    proc = _start_in(notebook, state, home)

    assert proc.returncode == 0
    assert (notebook / ".claude" / "settings.local.json").is_dir()
    assert list((notebook / ".claude" / "settings.local.json").iterdir()) == []


def test_a_symlinked_claude_folder_is_not_written_through(sandbox, tmp_path):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    elsewhere = tmp_path / "shared-claude"
    elsewhere.mkdir()
    (notebook / ".claude").symlink_to(elsewhere, target_is_directory=True)

    proc = _start_in(notebook, state, home)

    assert proc.returncode == 0
    assert list(elsewhere.iterdir()) == []


def test_outside_a_notebook_no_settings_are_written(sandbox):
    state, home = sandbox
    proc = _run(json.dumps({"cwd": str(home), "session_id": "sess-none"}), state, home, cwd=home)

    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert not (home / ".claude").exists()


def test_an_unwritable_notebook_folder_exits_zero_with_the_usual_output(sandbox):
    if os.geteuid() == 0:
        pytest.skip("root writes to a read-only folder")
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    notebook.chmod(0o555)
    try:
        proc = _start_in(notebook, state, home)
    finally:
        notebook.chmod(0o755)

    assert proc.returncode == 0
    assert proc.stdout == (
        f"RAGNART notebook: ACME-Q2 ({notebook}), registry home, grounding strict.\n"
        "Answer plain questions through /ragnart ask.\n"
    )
    assert not (notebook / ".claude").exists()


def test_a_notebook_path_with_a_control_character_gets_its_settings_and_a_cleaned_context_line(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME\tQ2")

    proc = _start_in(notebook, state, home)

    assert proc.returncode == 0
    assert json.loads((notebook / ".claude" / "settings.local.json").read_text(encoding="utf-8")) == EXPECTED_RULES
    cleaned = str(notebook).replace("\t", " ")
    assert proc.stdout.splitlines()[0] == f"RAGNART notebook: ACME-Q2 ({cleaned}), registry home, grounding strict."


# ---------------------------------------------------------------------------
# The flag path (OpenCode): --cwd <dir> --session <id>, no stdin, no .claude/ file
# ---------------------------------------------------------------------------


def _run_flags(args: list[str], state: Path, home: Path, cwd: Path, stdin: str = "") -> subprocess.CompletedProcess:
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_STATE_HOME": str(state)}
    return subprocess.run(["/bin/bash", str(HOOK), *args], input=stdin, capture_output=True, text=True, env=env,
                          cwd=str(cwd), timeout=60)


def test_the_flag_path_gives_the_same_state_and_stdout_as_the_stdin_path(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    notebook = _notebook(home / "work" / "ACME-Q2")
    state_stdin, state_flags = tmp_path / "state-stdin", tmp_path / "state-flags"

    by_stdin = _run(json.dumps({"cwd": str(notebook), "session_id": "sess-same"}), state_stdin, home, cwd=notebook)
    by_flags = _run_flags(["--cwd", str(notebook), "--session", "sess-same"], state_flags, home, cwd=home)

    assert (by_flags.returncode, by_flags.stdout, by_flags.stderr) == (0, by_stdin.stdout, "")
    sessions = "ragnart/sessions/sess-same.env"
    assert (state_flags / sessions).read_bytes() == (state_stdin / sessions).read_bytes()


def test_the_flag_path_writes_no_file_under_the_notebook(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    before = sorted(str(p) for p in notebook.rglob("*"))

    proc = _run_flags(["--cwd", str(notebook), "--session", "sess-flag"], state, home, cwd=home)

    assert proc.returncode == 0
    assert not (notebook / ".claude").exists()
    assert sorted(str(p) for p in notebook.rglob("*")) == before
    assert (state / "ragnart" / "sessions" / "sess-flag.env").exists()


def test_the_flag_path_does_not_read_stdin(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    elsewhere = json.dumps({"cwd": str(home), "session_id": "sess-stdin"})

    proc = _run_flags(["--cwd", str(notebook), "--session", "sess-flag"], state, home, cwd=home, stdin=elsewhere)

    assert proc.returncode == 0
    assert proc.stdout.startswith(f"RAGNART notebook: ACME-Q2 ({notebook}), registry home, grounding strict.\n")
    assert (state / "ragnart" / "sessions" / "sess-flag.env").exists()
    assert not (state / "ragnart" / "sessions" / "sess-stdin.env").exists()


def test_the_flag_path_outside_a_notebook_is_silent_and_writes_nothing(sandbox):
    state, home = sandbox
    proc = _run_flags(["--cwd", str(home), "--session", "sess-none"], state, home, cwd=home)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert not state.exists()


def test_the_flag_path_with_a_missing_folder_exits_zero_and_is_silent(sandbox):
    state, home = sandbox
    proc = _run_flags(["--cwd", str(home / "no-such-folder"), "--session", "sess-x"], state, home, cwd=home)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert not state.exists()


def test_the_flag_path_with_unknown_or_dangling_arguments_exits_zero(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    proc = _run_flags(["--bogus", "x", "--cwd"], state, home, cwd=notebook)
    assert proc.returncode == 0
    assert proc.stderr == ""


def test_the_flag_path_cleans_a_control_character_in_the_notebook_path(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME\tQ2")

    proc = _run_flags(["--cwd", str(notebook), "--session", "sess-ctl"], state, home, cwd=home)

    assert proc.returncode == 0
    cleaned = str(notebook).replace("\t", " ")
    assert proc.stdout.splitlines()[0] == f"RAGNART notebook: ACME-Q2 ({cleaned}), registry home, grounding strict."
    text = (state / "ragnart" / "sessions" / "sess-ctl.env").read_text(encoding="utf-8")
    assert f'NOTEBOOK_PATH="{cleaned}"' in text.splitlines()
    assert not any(ord(ch) < 32 and ch != "\n" for ch in text)


def test_the_flag_path_ignores_a_session_id_in_the_environment(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_STATE_HOME": str(state),
           "CLAUDE_CODE_SESSION_ID": "env-sess"}
    proc = subprocess.run(["/bin/bash", str(HOOK), "--cwd", str(notebook), "--session", "flag-sess"],
                          input="", capture_output=True, text=True, env=env, timeout=60)
    assert proc.returncode == 0
    assert (state / "ragnart" / "sessions" / "flag-sess.env").exists()
    assert not (state / "ragnart" / "sessions" / "env-sess.env").exists()


# ---------------------------------------------------------------------------
# The Claude Code flag mode (--client claude-code): the entry step after /cd
# ---------------------------------------------------------------------------

def _run_claude_flags(sid: str, folder: Path, state: Path, home: Path, cwd: Path, env_extra: dict | None = None,
                      stdin: str = "") -> subprocess.CompletedProcess:
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "XDG_STATE_HOME": str(state)}
    env.update(env_extra or {})
    args = ["--client", "claude-code", "--cwd", str(folder), "--session", sid]
    return subprocess.run(["/bin/bash", str(HOOK), *args], input=stdin, capture_output=True, text=True, env=env,
                          cwd=str(cwd), timeout=60)


def _write_state(state: Path, sid: str, lines: list[str]) -> None:
    sessions = state / "ragnart" / "sessions"
    sessions.mkdir(parents=True, exist_ok=True)
    (sessions / f"{sid}.env").write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")


def test_the_claude_code_flag_mode_gives_the_same_state_and_stdout_as_the_stdin_path(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    notebook = _notebook(home / "work" / "ACME-Q2")
    state_stdin, state_flags = tmp_path / "state-stdin", tmp_path / "state-flags"

    by_stdin = _run(json.dumps({"cwd": str(notebook), "session_id": "sess-cc"}), state_stdin, home, cwd=notebook)
    by_flags = _run_claude_flags("sess-cc", notebook, state_flags, home, cwd=home)

    assert (by_flags.returncode, by_flags.stdout, by_flags.stderr) == (0, by_stdin.stdout, "")
    sessions = "ragnart/sessions/sess-cc.env"
    assert (state_flags / sessions).read_bytes() == (state_stdin / sessions).read_bytes()


def test_the_claude_code_flag_mode_writes_the_notebook_permissions_like_the_stdin_path(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")

    proc = _run_claude_flags("sess-cc", notebook, state, home, cwd=home)

    assert proc.returncode == 0
    assert (notebook / ".claude" / "settings.local.json").read_bytes() == TEMPLATE.read_bytes()


def test_the_claude_code_flag_mode_keeps_the_claude_session_and_ignores_opencode(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")

    proc = _run_claude_flags("cc-flag", notebook, state, home, cwd=home,
                             env_extra={"OPENCODE": "1", "OPENCODE_SESSION_ID": "oc-env",
                                        "CLAUDE_CODE_SESSION_ID": "cc-env"})

    assert proc.returncode == 0
    assert (state / "ragnart" / "sessions" / "cc-flag.env").exists()
    assert not (state / "ragnart" / "sessions" / "oc-env.env").exists()
    assert not (state / "ragnart" / "sessions" / "cc-env.env").exists()


def test_the_claude_code_flag_mode_outside_a_notebook_is_silent_and_writes_nothing(sandbox):
    state, home = sandbox
    proc = _run_claude_flags("cc-none", home, state, home, cwd=home)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert not state.exists()


def test_an_explicit_opencode_client_is_the_same_as_no_client_selector(sandbox, tmp_path):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    plain_state, explicit_state = tmp_path / "plain", tmp_path / "explicit"

    plain = _run_flags(["--cwd", str(notebook), "--session", "oc-same"], plain_state, home, cwd=home)
    explicit = _run_flags(["--client", "opencode", "--cwd", str(notebook), "--session", "oc-same"], explicit_state,
                          home, cwd=home)

    assert (explicit.returncode, explicit.stdout, explicit.stderr) == (0, plain.stdout, "")
    assert (explicit_state / "ragnart" / "sessions" / "oc-same.env").read_bytes() == \
        (plain_state / "ragnart" / "sessions" / "oc-same.env").read_bytes()
    assert not (notebook / ".claude").exists()


def test_an_unknown_client_is_silent_and_writes_nothing(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    proc = _run_flags(["--client", "desktop", "--cwd", str(notebook), "--session", "x-1"], state, home, cwd=home)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")
    assert not state.exists()
    assert not (notebook / ".claude").exists()


# ---------------------------------------------------------------------------
# The registry-search resume block (MODE=registry in the session state, outside any notebook)
# ---------------------------------------------------------------------------

REGISTRY_BLOCK = (
    "RAGNART registry search: registries aws, home, scope the echoed term, grounding strict.\n"
    "Follow-ups continue this registry search until /ragnart exit.\n"
)
REGISTRY_LINES = ['MODE="registry"', 'REGISTRIES="aws,home"', 'SCOPE="the echoed term"', 'GROUNDING="strict"',
                  'STAGE="done"', 'LAST_REG_aws="good_hits 3"']


def test_a_registry_session_outside_a_notebook_gets_the_resume_block_on_stdin(sandbox):
    state, home = sandbox
    _write_state(state, "sess-reg", REGISTRY_LINES)

    proc = _run(json.dumps({"cwd": str(home), "session_id": "sess-reg", "source": "resume"}), state, home, cwd=home)

    assert (proc.returncode, proc.stdout, proc.stderr) == (0, REGISTRY_BLOCK, "")


def test_the_resume_block_comes_from_the_claude_code_flag_mode_too(sandbox):
    state, home = sandbox
    _write_state(state, "sess-reg2", REGISTRY_LINES)

    proc = _run_claude_flags("sess-reg2", home, state, home, cwd=home)

    assert (proc.returncode, proc.stdout) == (0, REGISTRY_BLOCK)


def test_the_resume_block_unescapes_the_scope_and_cleans_its_controls(sandbox):
    state, home = sandbox
    _write_state(state, "sess-esc", ['MODE="registry"', 'REGISTRIES="home"', r'SCOPE="say \"hi\" \\ now"',
                                     'GROUNDING="open"'])

    proc = _run(json.dumps({"cwd": str(home), "session_id": "sess-esc"}), state, home, cwd=home)

    assert proc.stdout == (
        'RAGNART registry search: registries home, scope say "hi" \\ now, grounding open.\n'
        "Follow-ups continue this registry search until /ragnart exit.\n"
    )


def test_the_opencode_flag_path_never_prints_the_resume_block(sandbox):
    state, home = sandbox
    _write_state(state, "oc-reg", REGISTRY_LINES)

    proc = _run_flags(["--cwd", str(home), "--session", "oc-reg"], state, home, cwd=home)

    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_notebook_state_outside_the_notebook_prints_nothing(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    _write_state(state, "sess-nb", ['MODE="notebook"', 'NOTEBOOK_NAME="ACME-Q2"', f'NOTEBOOK_PATH="{notebook}"',
                                    'REGISTRY="home"', 'GROUNDING="strict"'])

    proc = _run(json.dumps({"cwd": str(home), "session_id": "sess-nb"}), state, home, cwd=home)

    assert (proc.returncode, proc.stdout) == (0, "")


def test_a_registry_state_without_registries_prints_nothing(sandbox):
    state, home = sandbox
    _write_state(state, "sess-noreg", ['MODE="registry"', 'SCOPE="s"'])

    proc = _run(json.dumps({"cwd": str(home), "session_id": "sess-noreg"}), state, home, cwd=home)

    assert (proc.returncode, proc.stdout) == (0, "")


def test_inside_a_notebook_a_registry_state_still_gets_the_notebook_context(sandbox):
    state, home = sandbox
    notebook = _notebook(home / "work" / "ACME-Q2")
    _write_state(state, "sess-both", REGISTRY_LINES)

    proc = _run(json.dumps({"cwd": str(notebook), "session_id": "sess-both"}), state, home, cwd=notebook)

    assert proc.stdout.startswith(f"RAGNART notebook: ACME-Q2 ({notebook}), registry home, grounding strict.\n")
    assert "registry search" not in proc.stdout
