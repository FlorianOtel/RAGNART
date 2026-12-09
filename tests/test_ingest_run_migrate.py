"""
Bash-level tests for the migration form of scripts/ragnart-ingest-run.sh (--resubmit-older-only).

The wrapper takes the NAS-ingestion lock through `python -m ragnart.lock run`. Here that call and the lock's `held`
check are a stub, and so is the sync (a `python` on PATH that echoes its arguments). What is covered:
  - a busy lock on a migration tick is a skipped tick: "[migrate] NAS lock busy, skipped" in the log, exit 0;
  - a free lock runs the sync with the arguments passed through, and writes no checkpoint and no start line;
  - a busy lock on a normal run is unchanged: exit 75 (EX_TEMPFAIL), so the service unit reads it as a skipped slot.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
WRAPPER = REPO_ROOT / "scripts" / "ragnart-ingest-run.sh"

# The venv's python: the lock calls and the config reads. `run` takes the command after `--` and runs it with the lock
# held (STUB_HELD=1), unless STUB_BUSY=1, which is a busy lock (exit 75).
VENV_STUB = """#!/usr/bin/env bash
if [[ "$1" == "-m" && "$2" == "ragnart.lock" && "$3" == "held" ]]; then
    [[ "${STUB_HELD:-0}" == "1" ]] && exit 0
    exit 1
fi
if [[ "$1" == "-m" && "$2" == "ragnart.lock" && "$3" == "run" ]]; then
    if [[ "${STUB_BUSY:-0}" == "1" ]]; then
        echo "ragnart: lock held by another writer" >&2
        exit 75
    fi
    while [[ "$1" != "--" ]]; do shift; done
    shift
    STUB_HELD=1 "$@"
    exit $?
fi
if [[ "$1" == "-m" && "$2" == "ragnart.config" && "$3" == "get" ]]; then
    case "$4" in
        db_base_path) echo "$STUB_DATA_ROOT" ;;
        sqlite_dir) echo "$STUB_SQLITE_DIR" ;;
        rag.qdrant_collection) echo "documents" ;;
        *) exit 1 ;;
    esac
    exit 0
fi
echo "unexpected venv stub call: $*" >&2
exit 9
"""

# The `python` on PATH: the sync. It echoes its arguments, so a test can see what the wrapper passed through.
SYNC_STUB = """#!/usr/bin/env bash
echo "SYNC STUB ran: $*"
exit 0
"""


@pytest.fixture
def world(tmp_path):
    venv_bin = tmp_path / "venv" / "bin"
    venv_bin.mkdir(parents=True)
    venv_python = venv_bin / "python"
    venv_python.write_text(VENV_STUB, encoding="utf-8")
    venv_python.chmod(0o755)
    (venv_bin / "activate").write_text("", encoding="utf-8")
    path_bin = tmp_path / "path-bin"
    path_bin.mkdir()
    sync_python = path_bin / "python"
    sync_python.write_text(SYNC_STUB, encoding="utf-8")
    sync_python.chmod(0o755)
    data = tmp_path / "data"
    sqlite_dir = data / "sqlite"
    sqlite_dir.mkdir(parents=True)
    return {"venv_python": str(venv_python), "path_bin": str(path_bin), "data": data, "sqlite": sqlite_dir,
            "log": tmp_path / "logs" / "rag-ingest.log"}


def _run(world: dict, args: list[str], *, busy: bool) -> subprocess.CompletedProcess:
    env = {
        "PATH": f"{world['path_bin']}:{os.environ.get('PATH', '/usr/bin:/bin')}",
        "HOME": str(world["data"]),
        "RAGNART_PYTHON": world["venv_python"],
        "RAGNART_CONFIG": str(world["data"] / "ragnart.yaml"),
        "RAG_LOGFILE": str(world["log"]),
        "STUB_DATA_ROOT": str(world["data"]),
        "STUB_SQLITE_DIR": str(world["sqlite"]),
        "STUB_BUSY": "1" if busy else "0",
    }
    return subprocess.run(["bash", str(WRAPPER), *args], env=env, capture_output=True, text=True, timeout=120)


def test_the_script_passes_bash_syntax_check():
    result = subprocess.run(["bash", "-n", str(WRAPPER)], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr


def test_a_busy_lock_on_a_migration_tick_is_a_skipped_tick_with_exit_0(world):
    result = _run(world, ["--resubmit-older-only", "--batch-size", "50"], busy=True)

    assert result.returncode == 0, result.stderr
    log = world["log"].read_text(encoding="utf-8")
    assert "[migrate] NAS lock busy, skipped" in log
    assert "SYNC STUB ran" not in result.stdout, "the sync does not run without the lock"


def test_a_free_lock_runs_the_migration_sync_with_its_arguments_and_no_checkpoint(world):
    result = _run(world, ["--resubmit-older-only", "--batch-size", "50"], busy=False)

    assert result.returncode == 0, result.stderr
    log = world["log"].read_text(encoding="utf-8")
    assert "SYNC STUB ran: utils/rag_sync_nfs.py --resubmit-older-only --batch-size 50" in log
    assert "RAG ingestion starting" not in log
    assert "WAL checkpoint" not in log
    assert "snapshot" not in log


def test_a_busy_lock_on_a_normal_run_still_exits_75(world):
    result = _run(world, [], busy=True)

    assert result.returncode == 75
    assert "SYNC STUB ran" not in result.stdout
