"""
The snapshot scripts must not depend on GNU-only find options.

find -printf is not available on macOS (BSD find). Both scripts now list *.snapshot files with
find -print0 and read each file's mtime through file_mtime(), which tries GNU stat (-c%Y) and then
BSD stat (-f%m), the same shape as file_size(). These tests check that both scripts still parse,
and run the real snippets, extracted from the scripts themselves, against a temporary directory of
snapshot files with distinct mtimes: the newest-snapshot selection of ragnart-ingest-run.sh and the
keep-N rotation of sqlite-qdrant-snapshot.sh. They must pass on macOS and on GNU Linux.
"""

import os
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_SCRIPT = REPO_ROOT / "scripts" / "sqlite-qdrant-snapshot.sh"
INGEST_SCRIPT = REPO_ROOT / "scripts" / "ragnart-ingest-run.sh"

HELPER_RE = re.compile(r"^file_mtime\(\) \{.*\}$", re.MULTILINE)
BASE_MTIME = 1_700_000_000


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def extract_helper(script_text: str) -> str:
    match = HELPER_RE.search(script_text)
    assert match, "file_mtime() one-liner not found"
    return match.group(0)


def extract_rotation_block(script_text: str) -> str:
    """The find ... -print0 pipeline through the `done` that ends the rotation's deletion loop."""
    lines = script_text.splitlines()
    start = next(
        i for i, line in enumerate(lines)
        if line.startswith('find "${SNAPSHOTS_NFS_DIR}" -maxdepth 1 -type f -name "*.snapshot" -print0')
    )
    cut_seen = False
    for j in range(start, len(lines)):
        if "cut -d' ' -f2-" in lines[j]:
            cut_seen = True
        if cut_seen and lines[j].strip() == "done":
            return "\n".join(lines[start:j + 1]) + "\n"
    raise AssertionError("rotation block end not found")


def extract_newest_block(script_text: str) -> str:
    """NEWEST_SNAP=\"\" through the `done < <(find ...)` line that ends its selection loop."""
    lines = script_text.splitlines()
    start = next(i for i, line in enumerate(lines) if line == 'NEWEST_SNAP=""')
    for j in range(start, len(lines)):
        if lines[j].startswith('done < <(find "$SNAP_DIR"'):
            return "\n".join(lines[start:j + 1]) + "\n"
    raise AssertionError("newest-snapshot block end not found")


def make_snapshots(directory: Path) -> dict[str, int]:
    """Three snapshot files with distinct mtimes, one with a space in its name, plus a non-snapshot file."""
    mtimes = {"old.snapshot": BASE_MTIME, "mid with space.snapshot": BASE_MTIME + 100,
              "new.snapshot": BASE_MTIME + 200}
    for name, mtime in mtimes.items():
        path = directory / name
        path.write_bytes(b"x")
        os.utime(path, (mtime, mtime))
    other = directory / "rag_state-x.db"
    other.write_bytes(b"x")
    os.utime(other, (BASE_MTIME + 300, BASE_MTIME + 300))
    return mtimes


def run_bash(driver: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(driver), *args], capture_output=True, text=True, timeout=60)


def test_both_scripts_pass_bash_syntax_check():
    for script in (SNAPSHOT_SCRIPT, INGEST_SCRIPT):
        result = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, timeout=60)
        assert result.returncode == 0, f"bash -n failed for {script.name}: {result.stderr}"


def test_no_gnu_only_find_printf_remains():
    for script in (SNAPSHOT_SCRIPT, INGEST_SCRIPT):
        assert "-printf" not in read_text(script), f"{script.name} still uses find -printf"


def test_file_mtime_helper_matches_the_filesystem(tmp_path: Path):
    helper = extract_helper(read_text(SNAPSHOT_SCRIPT))
    assert extract_helper(read_text(INGEST_SCRIPT)) == helper, "the two scripts define file_mtime differently"

    target = tmp_path / "one.snapshot"
    target.write_bytes(b"x")
    os.utime(target, (BASE_MTIME + 42, BASE_MTIME + 42))

    result = subprocess.run(
        ["bash", "-c", 'eval "$1"; file_mtime "$2"', "_", helper, str(target)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert int(result.stdout.strip()) == int(os.path.getmtime(target)) == BASE_MTIME + 42

    missing = subprocess.run(
        ["bash", "-c", 'eval "$1"; file_mtime "$2"', "_", helper, str(tmp_path / "absent")],
        capture_output=True, text=True, timeout=60,
    )
    assert missing.stdout.strip() == "0"


def test_newest_snapshot_selection_from_ingest_script(tmp_path: Path):
    snap_dir = tmp_path / "documents"
    snap_dir.mkdir()
    make_snapshots(snap_dir)

    driver = tmp_path / "newest_driver.sh"
    driver.write_text(
        "set -euo pipefail\n"
        + extract_helper(read_text(INGEST_SCRIPT)) + "\n"
        + 'SNAP_DIR="$1"\n'
        + extract_newest_block(read_text(INGEST_SCRIPT))
        + 'printf "%s\\n" "$NEWEST_SNAP"\n',
        encoding="utf-8",
    )
    result = run_bash(driver, str(snap_dir))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == str(BASE_MTIME + 200)


def test_newest_snapshot_is_empty_when_none_exist(tmp_path: Path):
    snap_dir = tmp_path / "documents"
    snap_dir.mkdir()

    driver = tmp_path / "newest_empty_driver.sh"
    driver.write_text(
        "set -euo pipefail\n"
        + extract_helper(read_text(INGEST_SCRIPT)) + "\n"
        + 'SNAP_DIR="$1"\n'
        + extract_newest_block(read_text(INGEST_SCRIPT))
        + 'printf "[%s]\\n" "$NEWEST_SNAP"\n',
        encoding="utf-8",
    )
    result = run_bash(driver, str(snap_dir))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_rotation_keeps_the_newest_n_from_snapshot_script(tmp_path: Path):
    snap_dir = tmp_path / "documents"
    snap_dir.mkdir()
    make_snapshots(snap_dir)

    driver = tmp_path / "rotate_driver.sh"
    driver.write_text(
        "set -euo pipefail\n"
        + extract_helper(read_text(SNAPSHOT_SCRIPT)) + "\n"
        + "log() { :; }\n"
        + 'SNAPSHOTS_NFS_DIR="$1"\n'
        + 'KEEP="$2"\n'
        + extract_rotation_block(read_text(SNAPSHOT_SCRIPT)),
        encoding="utf-8",
    )
    result = run_bash(driver, str(snap_dir), "2")
    assert result.returncode == 0, result.stderr
    remaining = sorted(p.name for p in snap_dir.glob("*.snapshot"))
    # Keep 2: the oldest snapshot is deleted; the space-named middle one and the newest stay.
    assert remaining == ["mid with space.snapshot", "new.snapshot"]
    # The non-snapshot file is untouched by the rotation.
    assert (snap_dir / "rag_state-x.db").exists()


def test_rotation_deletes_nothing_when_within_keep_or_empty(tmp_path: Path):
    snap_dir = tmp_path / "documents"
    snap_dir.mkdir()

    driver = tmp_path / "rotate_empty_driver.sh"
    driver.write_text(
        "set -euo pipefail\n"
        + extract_helper(read_text(SNAPSHOT_SCRIPT)) + "\n"
        + "log() { :; }\n"
        + 'SNAPSHOTS_NFS_DIR="$1"\n'
        + 'KEEP="$2"\n'
        + extract_rotation_block(read_text(SNAPSHOT_SCRIPT))
        + 'printf "rotation-ok\\n"\n',
        encoding="utf-8",
    )
    # No files at all: the pipeline must finish without error under set -euo pipefail.
    empty = run_bash(driver, str(snap_dir), "7")
    assert empty.returncode == 0, empty.stderr
    assert "rotation-ok" in empty.stdout

    # Three files, keep 7: nothing is within the keep count, so nothing is deleted.
    make_snapshots(snap_dir)
    within = run_bash(driver, str(snap_dir), "7")
    assert within.returncode == 0, within.stderr
    assert len(list(snap_dir.glob("*.snapshot"))) == 3
