"""
Tests for skills/ragnart/hooks/capture-hook.sh: driven as a subprocess with the PostToolUse JSON on stdin, and a stub
`ragnart` first on PATH. The stub records its argv to a file and sleeps 2 s, so the tests show that the hook returns at
once and passes the URL as one argument. No network is used, and nothing real is run.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "skills" / "ragnart" / "hooks" / "capture-hook.sh"
URL = "https://example.test/a;b$(touch PWNED)?q=\"x y\"&z='1' `id`"

pytestmark = pytest.mark.skipif(shutil.which("jq") is None, reason="the hook reads its JSON with jq")


@pytest.fixture
def stub_env(tmp_path, monkeypatch):
    """A PATH with a stub ragnart first. Returns (env, the argv file the stub writes)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    argv_file = tmp_path / "argv.bin"
    stub = bin_dir / "ragnart"
    stub.write_text('#!/bin/bash\nprintf \'%s\\0\' "$@" > "$RAGNART_STUB_ARGV"\nsleep 2\n', encoding="utf-8")
    stub.chmod(0o755)
    env = dict(os.environ)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    env["RAGNART_STUB_ARGV"] = str(argv_file)
    return env, argv_file


def _notebook(tmp_path: Path, project_toml: str | None = "name = \"ACME-Q2\"\n") -> Path:
    root = tmp_path / "nb"
    (root / ".ragnart").mkdir(parents=True)
    if project_toml is not None:
        (root / ".ragnart" / "project.toml").write_text(project_toml, encoding="utf-8")
    (root / "sub").mkdir(exist_ok=True)
    return root


def _payload(tool: str = "WebFetch", url: str = URL, cwd: Path | str = "") -> str:
    return json.dumps({
        "session_id": "s1",
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {"url": url},
        "cwd": str(cwd),
    })


def _run_hook(payload: str, env: dict) -> tuple[subprocess.CompletedProcess, float]:
    started = time.monotonic()
    done = subprocess.run(
        ["bash", str(HOOK)], input=payload, capture_output=True, text=True, env=env, timeout=10,
    )
    return done, time.monotonic() - started


def _wait_for(path: Path, seconds: float = 5.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if path.exists() and path.stat().st_size > 0:
            return True
        time.sleep(0.05)
    return False


def _argv(path: Path) -> list[str]:
    return path.read_bytes().decode("utf-8").split("\0")[:-1]


def test_webfetch_in_a_notebook_runs_capture_with_the_url_as_one_argument(tmp_path, stub_env):
    env, argv_file = stub_env
    root = _notebook(tmp_path)
    done, elapsed = _run_hook(_payload(cwd=root / "sub"), env)
    assert done.returncode == 0
    assert done.stdout == ""
    assert elapsed < 1.0, f"the hook took {elapsed:.2f} s; it must return at once"
    assert _wait_for(argv_file)
    assert _argv(argv_file) == ["capture", URL]
    assert not (root / "sub" / "PWNED").exists()


def test_the_capture_output_goes_to_the_log_not_stdout(tmp_path, stub_env):
    env, argv_file = stub_env
    root = _notebook(tmp_path)
    done, _elapsed = _run_hook(_payload(cwd=root), env)
    assert done.stdout == "" and done.stderr == ""
    assert _wait_for(argv_file)


def test_other_tools_do_not_run_the_capture(tmp_path, stub_env):
    env, argv_file = stub_env
    root = _notebook(tmp_path)
    done, _elapsed = _run_hook(_payload(tool="Bash", cwd=root), env)
    assert done.returncode == 0 and done.stdout == ""
    time.sleep(0.5)
    assert not argv_file.exists()


def test_capture_false_turns_the_hook_off(tmp_path, stub_env):
    env, argv_file = stub_env
    root = _notebook(tmp_path, project_toml='name = "x"\ncapture = false\n')
    done, _elapsed = _run_hook(_payload(cwd=root), env)
    assert done.returncode == 0 and done.stdout == ""
    time.sleep(0.5)
    assert not argv_file.exists()


@pytest.mark.parametrize("line", ["capture = true", "capture=true   # on", 'capture = "yes"', "capture = 1"])
def test_capture_setting_other_than_false_follows_the_documented_rule(tmp_path, stub_env, line):
    env, argv_file = stub_env
    root = _notebook(tmp_path, project_toml=f'name = "x"\n{line}\n')
    _run_hook(_payload(cwd=root), env)
    expected_on = line.startswith("capture = true") or line.startswith("capture=true")
    if expected_on:
        assert _wait_for(argv_file)
    else:
        time.sleep(0.5)
        assert not argv_file.exists()


def test_absent_capture_key_means_on(tmp_path, stub_env):
    env, argv_file = stub_env
    root = _notebook(tmp_path, project_toml='name = "x"\ngrounding = "strict"\n')
    _run_hook(_payload(cwd=root), env)
    assert _wait_for(argv_file)


def test_outside_a_notebook_nothing_runs(tmp_path, stub_env):
    env, argv_file = stub_env
    outside = tmp_path / "plain"
    outside.mkdir()
    done, _elapsed = _run_hook(_payload(cwd=outside), env)
    assert done.returncode == 0 and done.stdout == ""
    time.sleep(0.5)
    assert not argv_file.exists()


def test_a_missing_url_runs_nothing(tmp_path, stub_env):
    env, argv_file = stub_env
    root = _notebook(tmp_path)
    payload = json.dumps({"tool_name": "WebFetch", "tool_input": {}, "cwd": str(root)})
    done, _elapsed = _run_hook(payload, env)
    assert done.returncode == 0 and done.stdout == ""
    time.sleep(0.5)
    assert not argv_file.exists()


def test_malformed_input_exits_0_silently(tmp_path, stub_env):
    env, _argv_file = stub_env
    done, _elapsed = _run_hook("not json at all", env)
    assert done.returncode == 0
    assert done.stdout == ""


def test_the_capture_runs_in_the_notebook_root_whatever_the_hook_cwd_is(tmp_path, stub_env):
    env, argv_file = stub_env
    root = _notebook(tmp_path)
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    pwd_file = tmp_path / "pwd.txt"
    stub = tmp_path / "bin" / "ragnart"
    stub.write_text(
        '#!/bin/bash\npwd > "$RAGNART_STUB_PWD"\nprintf \'%s\\0\' "$@" > "$RAGNART_STUB_ARGV"\nsleep 2\n',
        encoding="utf-8",
    )
    env["RAGNART_STUB_PWD"] = str(pwd_file)
    done = subprocess.run(
        ["bash", str(HOOK)], input=_payload(cwd=root / "sub"), capture_output=True, text=True, env=env,
        timeout=10, cwd=outside,
    )
    assert done.returncode == 0 and done.stdout == ""
    assert _wait_for(argv_file)
    assert _wait_for(pwd_file)
    assert Path(pwd_file.read_text(encoding="utf-8").strip()).resolve() == root.resolve()
    assert _argv(argv_file) == ["capture", URL]
