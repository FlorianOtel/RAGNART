"""
Bash-level tests for scripts/ragnart-watchdog.sh, with a stub for the venv's python.

The stub answers the two calls the watchdog makes: `-m ragnart.config get <key>` (the data root and the SQLite folder)
and `-c <probe> <store path>` (the Qdrant and intake numbers). Its answers come from environment variables, so a test
can move the numbers between two ticks. Nothing live is touched: no Qdrant, no registry, no journal unit.

Covered: the refusal of a missing or malformed threshold (exit 2, before any read); an OK tick that writes the state and
the status file; a growth breach that prints ALERT and runs the pause command once (exit 0); an intake-failure breach;
and a probe failure, which is an ERROR line and exit 1.
"""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
WATCHDOG = REPO_ROOT / "scripts" / "ragnart-watchdog.sh"

STUB = """#!/usr/bin/env bash
# Stub for the venv's python, as the watchdog calls it.
echo "$*" >> "$STUB_CALLS"
if [[ "$1" == "-m" && "$2" == "ragnart.config" && "$3" == "get" ]]; then
    case "$4" in
        db_base_path) echo "$STUB_DATA_ROOT" ;;
        sqlite_dir) echo "$STUB_SQLITE_DIR" ;;
        *) exit 1 ;;
    esac
    exit 0
fi
if [[ "$1" == "-c" ]]; then
    if [[ -n "${STUB_PROBE_FAIL:-}" ]]; then
        echo "Traceback: qdrant unreachable" >&2
        exit 1
    fi
    echo "points=${STUB_POINTS}"
    echo "older=${STUB_OLDER:-0}"
    echo "intake_queue=${STUB_QUEUE:-0}"
    echo "intake_failed=${STUB_FAILED:-0}"
    exit 0
fi
echo "unexpected stub call: $*" >&2
exit 9
"""

REQUIRED = {
    "WATCHDOG_MAX_POINTS_GROWTH": "1000",
    "WATCHDOG_MAX_DISK_PCT": "100",
    "WATCHDOG_MAX_ERROR_RATE": "5",
    "WATCHDOG_MAX_DESC_FAILURES": "5",
}


@pytest.fixture
def world(tmp_path):
    """A stub python, a data root with its SQLite folder, and the files the watchdog writes."""
    bin_dir = tmp_path / "venv" / "bin"
    bin_dir.mkdir(parents=True)
    python = bin_dir / "python"
    python.write_text(STUB, encoding="utf-8")
    python.chmod(0o755)
    (bin_dir / "activate").write_text("", encoding="utf-8")
    data = tmp_path / "data"
    sqlite_dir = data / "sqlite"
    sqlite_dir.mkdir(parents=True)
    (sqlite_dir / "store.db").write_bytes(b"")
    return {
        "python": str(python), "data": data, "sqlite": sqlite_dir, "calls": tmp_path / "calls.txt",
        "state": tmp_path / "watch" / "state", "status": tmp_path / "watch" / "status.txt",
        "log": tmp_path / "watch" / "watchdog.log", "marker": tmp_path / "paused.txt",
    }


def _env(world: dict, *, points: int, failed: int = 0, **extra) -> dict:
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(world["data"]),
           "RAGNART_PYTHON": world["python"], "RAGNART_CONFIG": str(world["data"] / "ragnart.yaml")}
    env.update(REQUIRED)
    env.update({
        "STUB_DATA_ROOT": str(world["data"]), "STUB_SQLITE_DIR": str(world["sqlite"]),
        "STUB_CALLS": str(world["calls"]), "STUB_POINTS": str(points), "STUB_FAILED": str(failed),
        "WATCHDOG_STATE_FILE": str(world["state"]), "WATCHDOG_STATUS_FILE": str(world["status"]),
        "WATCHDOG_LOG_FILE": str(world["log"]), "WATCHDOG_INTAKE_UNIT": "ragnart-intake-test-unit",
    })
    env.update(extra)
    return env


def _run(env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(WATCHDOG)], env=env, capture_output=True, text=True, timeout=120)


def _probe_calls(world: dict) -> int:
    if not world["calls"].exists():
        return 0
    return sum(1 for line in world["calls"].read_text(encoding="utf-8").splitlines() if line.startswith("-c "))


def test_the_script_passes_bash_syntax_check():
    result = subprocess.run(["bash", "-n", str(WATCHDOG)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("missing", sorted(REQUIRED))
def test_a_missing_threshold_is_refused_before_anything_is_read(world, missing):
    env = _env(world, points=100)
    del env[missing]

    result = _run(env)

    assert result.returncode == 2
    assert "[watchdog] ERROR refused" in result.stderr and missing in result.stderr
    assert _probe_calls(world) == 0


def test_a_threshold_that_is_not_a_whole_number_is_refused(world):
    result = _run(_env(world, points=100, WATCHDOG_MAX_POINTS_GROWTH="lots"))

    assert result.returncode == 2
    assert "WATCHDOG_MAX_POINTS_GROWTH must be a whole number" in result.stderr
    assert _probe_calls(world) == 0


def test_a_disk_threshold_above_100_is_refused(world):
    result = _run(_env(world, points=100, WATCHDOG_MAX_DISK_PCT="150"))

    assert result.returncode == 2
    assert _probe_calls(world) == 0


def test_the_first_tick_is_ok_and_writes_the_state_and_the_status_files(world):
    result = _run(_env(world, points=1000))

    assert result.returncode == 0, result.stderr
    lines = [line for line in result.stdout.splitlines() if "[watchdog]" in line]
    assert len(lines) == 1 and "[watchdog] OK points=1000 points_growth=0" in lines[0]
    assert "desc_failures=" in lines[0] and "disk_db_pct=" in lines[0]
    assert "points=1000" in world["state"].read_text(encoding="utf-8")
    status = world["status"].read_text(encoding="utf-8")
    assert "status=OK" in status and "points=1000" in status and "alerts=0" in status
    assert world["log"].read_text(encoding="utf-8").count("[watchdog] OK") == 1
    assert not world["marker"].exists()


def test_growth_above_the_threshold_is_an_alert_and_the_pause_runs_once(world):
    pause = f"echo paused >> {world['marker']}"
    assert _run(_env(world, points=1000, WATCHDOG_PAUSE_CMD=pause)).returncode == 0

    result = _run(_env(world, points=5000, WATCHDOG_PAUSE_CMD=pause))

    assert result.returncode == 0, result.stderr
    alerts = [line for line in result.stdout.splitlines() if "[watchdog] ALERT points_growth" in line]
    assert len(alerts) == 1 and "value=4000 max=1000" in alerts[0]
    assert "[watchdog] OK" not in result.stdout
    assert world["marker"].read_text(encoding="utf-8").count("paused") == 1
    assert "status=ALERT" in world["status"].read_text(encoding="utf-8")
    assert "[watchdog] ALERT points_growth" in world["log"].read_text(encoding="utf-8")


def test_growth_at_the_threshold_is_not_an_alert(world):
    _run(_env(world, points=1000))

    result = _run(_env(world, points=2000))

    assert "[watchdog] OK" in result.stdout
    assert "[watchdog] ALERT" not in result.stdout


def test_intake_failures_above_the_rate_are_an_alert(world):
    _run(_env(world, points=100, failed=0))

    result = _run(_env(world, points=100, failed=9))

    assert result.returncode == 0
    assert "[watchdog] ALERT intake_errors value=9 max=5" in result.stdout


def test_a_failed_probe_is_an_error_line_with_exit_1_and_no_state(world):
    result = _run(_env(world, points=100, STUB_PROBE_FAIL="1"))

    assert result.returncode == 1
    assert "[watchdog] ERROR probe failed" in result.stdout
    assert not world["state"].exists()


# --- The embedded PROBE snippet: the bash string must carry the Python exactly -----------------------------------------
# A single quote inside PROBE='...' ends the bash string early, so Python receives a broken program. The stub above
# never runs the real snippet, so these tests extract PROBE the way bash defines it and run it.

# eval, not source <(...): bash 3.2 (macOS) drops the assignment made by a sourced process substitution.
EXTRACT_PROBE = r'''eval "$(sed -n "/^PROBE=/,/^'$/p" "$1")"; printf %s "$PROBE"'''


def _extract_probe(script: Path) -> str:
    result = subprocess.run(["bash", "-c", EXTRACT_PROBE, "_", str(script)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_the_probe_snippet_has_no_single_quote_and_compiles():
    probe = _extract_probe(WATCHDOG)

    assert probe.startswith("\nimport sqlite3"), probe[:80]
    assert "'" not in probe, "a single quote inside PROBE='...' ends the bash string early"
    compile(probe, "<PROBE>", "exec")


def test_the_probe_snippet_runs_and_reports_the_intake_failures(tmp_path):
    """Runs the extracted PROBE against a real store.db, with stub modules for the ragnart package it imports."""
    pkg = tmp_path / "stubs" / "ragnart"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "collection.py").write_text(
        "class _Count:\n    def __init__(self, n):\n        self.count = n\n"
        "class _Client:\n    def count(self, name, exact):\n        return _Count(42)\n"
        "def alias_name(registry):\n    return 'alias'\n"
        "def count_affected_older_points(client, name, version):\n    return 3\n"
        "def get_client(url):\n    return _Client()\n",
        encoding="utf-8",
    )
    (pkg / "config.py").write_text(
        "def load_config():\n    return {'rag': {'qdrant_url': 'x'}, 'registry': {'name': 'r'}}\n", encoding="utf-8")
    (pkg / "schema.py").write_text("CURRENT_PIPELINE_VERSION = 1\n", encoding="utf-8")
    store = tmp_path / "store.db"
    conn = sqlite3.connect(store)
    conn.execute("CREATE TABLE intake (status TEXT)")
    conn.executemany("INSERT INTO intake VALUES (?)",
                     [("received",), ("processing",), ("failed",), ("failed",), ("failed",), ("done",)])
    conn.commit()
    conn.close()
    probe = _extract_probe(WATCHDOG)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}

    # cwd is the stub folder: python -c puts the cwd first on sys.path, ahead of the repository's real ragnart package.
    result = subprocess.run([sys.executable, "-c", probe, str(store)], env=env, cwd=str(tmp_path / "stubs"),
                            capture_output=True, text=True, timeout=60)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "points=42", "older=3", "intake_queue=2", "intake_failed=3",
    ]
