"""
The snapshot scripts agree on one directory, and the free-space check uses POSIX df only.

  - sqlite-qdrant-snapshot.sh writes to ${DATA_ROOT}/qdrant-snapshots/<rag.qdrant_collection>.
    ragnart-ingest-run.sh reads its snapshot age from the same directory. Before this, the run script read
    qdrant-snapshots/documents while the snapshot script wrote to the collection's own name, so once the
    collection was renamed the age check saw a stale directory and took a snapshot on every run.
  - free_gib() replaces the GNU-only df --output=avail form. It must give the same whole-GiB figure as GNU
    df in GiB units, which rounds up, so it is compared here with os.statvfs() on the same directory.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_SCRIPT = REPO_ROOT / "scripts" / "sqlite-qdrant-snapshot.sh"
INGEST_SCRIPT = REPO_ROOT / "scripts" / "ragnart-ingest-run.sh"

FREE_GIB_RE = re.compile(r"^free_gib\(\) \{.*\}$", re.MULTILINE)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def run_bash(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", *args], capture_output=True, text=True, timeout=60)


def test_both_scripts_pass_bash_syntax_check():
    for script in (SNAPSHOT_SCRIPT, INGEST_SCRIPT):
        result = run_bash("-n", str(script))
        assert result.returncode == 0, f"bash -n failed for {script.name}: {result.stderr}"


def test_no_gnu_only_df_flags_remain():
    text = read_text(SNAPSHOT_SCRIPT)
    assert "--output=" not in text, "sqlite-qdrant-snapshot.sh still uses GNU df --output"
    assert "-BG" not in text, "sqlite-qdrant-snapshot.sh still uses GNU df -BG"


def test_free_gib_matches_statvfs_rounded_up_to_whole_gib(tmp_path: Path):
    helper = FREE_GIB_RE.search(read_text(SNAPSHOT_SCRIPT))
    assert helper, "free_gib() one-liner not found"

    result = subprocess.run(
        ["bash", "-c", 'eval "$1"; free_gib "$2"', "_", helper.group(0), str(tmp_path)],
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr

    st = os.statvfs(tmp_path)
    avail_bytes = st.f_bavail * st.f_frsize
    gib = 1024 ** 3
    expected = -(-avail_bytes // gib)  # ceiling division, as GNU df -BG rounds
    assert int(result.stdout.strip()) == expected


def test_snapshot_dir_is_derived_the_same_way_in_both_scripts():
    snap_text = read_text(SNAPSHOT_SCRIPT)
    run_text = read_text(INGEST_SCRIPT)

    # Both read the physical collection name, the data root and the SQLite folder through the same config loader.
    for text in (snap_text, run_text):
        assert 'config get rag.qdrant_collection)"' in text
        assert 'config get db_base_path)"' in text
        assert 'config get sqlite_dir)"' in text
        assert "${DATA_ROOT}/sqlite/" not in text, "the SQLite folder must come from sqlite_dir, not db_base_path"

    snap_dir = re.search(r'^SNAPSHOTS_NFS_DIR="([^"]+)"', snap_text, re.MULTILINE)
    run_dir = re.search(r'^SNAP_DIR="([^"]+)"', run_text, re.MULTILINE)
    assert snap_dir and run_dir
    assert snap_dir.group(1) == "${DATA_ROOT}/qdrant-snapshots/${COLLECTION}"
    assert run_dir.group(1) == "${DATA_ROOT}/qdrant-snapshots/${COLLECTION}"
    assert "qdrant-snapshots/documents" not in run_text
