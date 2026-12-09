#!/usr/bin/env bash
# RAGNART ingestion wrapper (the NAS ingestion run, session B2).
# Run by systemd ragnart-ingest.service or directly for manual/debug use.
#
# This script holds the NAS-ingestion lock (rag.nas_ingest.lock in ragnart.yaml) for the WHOLE run:
# sync -> rag_state.db WAL checkpoint -> store WAL checkpoint -> snapshot. It does not hold the
# index lock (rag.ingest_lock): the sync submits to the ingestion API, and only the intake worker and registry
# maintenance write the index. The snapshot takes both locks itself (index first, then NAS, see
# scripts/sqlite-qdrant-snapshot.sh), so the restore triple is taken while neither writer runs.
#
# It takes the NAS lock via a `python -m ragnart.lock run --which nas` wrapper, re-invoking itself under
# that lock (see the guard below the `cd`). The child steps (the sync, the snapshot) see the NAS lock as held
# by an ancestor, so they do not take it again. If another NAS run holds the lock, this run exits 75
# (EXIT_LOCK_HELD) at once and names the holder. The service unit treats 75 as a skipped slot.
#
# Required environment (set by the invoking systemd unit; there are no defaults for deployment values):
#   RAGNART_PYTHON           the venv's python. Its activate script sits beside it, so it is sourced from there.
#   RAGNART_CONFIG           the registry's ragnart.yaml. The data root (db_base_path) and every other
#                            deployment value are read from it through `python -m ragnart.config get`.
#
# Arguments are passed through to utils/rag_sync_nfs.py. One form has its own run:
#   --resubmit-older-only [--batch-size N]
#       The p1 -> p2 migration tick: reconcile rule (c) only, then submit those rows (no scan). It takes the same
#       NAS lock, writes its [migrate] lines to the same log, and skips the WAL checkpoints and the snapshot. A busy
#       lock is not a failure here: it logs "[migrate] NAS lock busy, skipped" and exits 0, so the timer unit stays green.
#
# Optional environment:
#   RAG_LOGFILE              log file path (default: NAS logs dir, see below)
#   RAG_SNAPSHOT_MIN_AGE_H   take a snapshot only if the newest NAS snapshot is older
#                            than this many hours (default 20 -> one snapshot per day,
#                            normally on the 01:00 run)
#   RAG_FORCE_SNAPSHOT=1     take a snapshot on this run regardless of age
set -euo pipefail

# The venv's python must be named by the invoking unit. There is no default: a missing value stops the run here.
: "${RAGNART_PYTHON:?RAGNART_PYTHON must be set by the invoking unit}"

# This script's own location, resolved through symlinks. The project root is the directory above it, so the
# script works from any checkout and under any path, with no path written into it.
SELF="$(readlink -f "$0")"
PROJECT="$(dirname "$SELF")/.."

SNAPSHOT_MIN_AGE_H="${RAG_SNAPSHOT_MIN_AGE_H:-20}"
SNAPSHOT_KEEP=7   # NAS retention: 7 daily restore pairs (~150 GB)

# The venv's activate script sits beside its python. Sourcing it puts the venv's `python` on PATH for the sync below.
# shellcheck disable=SC1090
source "$(dirname "$RAGNART_PYTHON")/activate"
cd "$PROJECT"

# The data root (db_base_path) comes from the registry's configuration, read through the same loader the services use.
# RAGNART_CONFIG must name that configuration; the invoking unit sets it. A failure here stops the run (set -e).
DATA_ROOT="$("$RAGNART_PYTHON" -m ragnart.config get db_base_path)"
# The snapshot directory is the one scripts/sqlite-qdrant-snapshot.sh writes to: the same two keys, the same derivation.
COLLECTION="$("$RAGNART_PYTHON" -m ragnart.config get rag.qdrant_collection)"
# The folder of the two SQLite databases: sqlite_dir when the registry sets it, else {db_base_path}/sqlite (D62).
SQLITE_DIR="$("$RAGNART_PYTHON" -m ragnart.config get sqlite_dir)"
LOGFILE="${RAG_LOGFILE:-${DATA_ROOT}/logs/rag-ingest.log}"

mkdir -p "$(dirname "$LOGFILE")"
log() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ)  $*" | tee -a "$LOGFILE"; }

# The modification time of a file in whole seconds since the epoch, or 0 when it cannot be read.
# GNU stat takes -c, BSD stat (macOS) takes -f; trying both keeps the script portable between Linux and macOS.
file_mtime() { stat -c%Y "$1" 2>/dev/null || stat -f%m "$1" 2>/dev/null || echo 0; }

# --- Single-writer guard: hold the NAS-ingestion lock for the whole run -------------
# Why: the sync and the rag_state.db checkpoint write the NAS side's state database and submit to the registry.
# Two NAS runs must not overlap, so the whole run is one lock-holding unit.
#
# How: when this process is not already under the NAS lock holder, `held --which nas` fails and `exec`
# replaces this process with the `run --which nas` wrapper. The wrapper takes the lock and re-invokes this
# script, so the second invocation's `held` check succeeds and the body runs. The venv python is named
# explicitly, from RAGNART_PYTHON.
# The migration form (--resubmit-older-only) is recognised here, so the outer process can tell a busy lock apart.
MIGRATE=0
for arg in "$@"; do
    if [[ "$arg" == "--resubmit-older-only" ]]; then MIGRATE=1; fi
done

if ! "$RAGNART_PYTHON" -m ragnart.lock held --which nas; then
    if (( MIGRATE )); then
        # Not exec: the outer process must see the lock wrapper's exit code. 75 is a busy lock, a skipped tick.
        migrate_rc=0
        "$RAGNART_PYTHON" -m ragnart.lock run --which nas -- bash "$SELF" "$@" || migrate_rc=$?
        if (( migrate_rc == 75 )); then
            log "[migrate] NAS lock busy, skipped"
            exit 0
        fi
        exit "$migrate_rc"
    fi
    exec "$RAGNART_PYTHON" -m ragnart.lock run --which nas -- bash "$SELF" "$@"
fi

# The migration tick: the sync in its own form, then out. No checkpoints and no snapshot on this path.
if (( MIGRATE )); then
    migrate_rc=0
    python utils/rag_sync_nfs.py "$@" 2>&1 | tee -a "$LOGFILE" || migrate_rc=$?
    exit "$migrate_rc"
fi

# Logged here, after the guard, so the start line is written once per run (by the
# process that holds the lock), not once by the outer process and again by the wrapper.
log "=== RAG ingestion starting ==="

# A failing sync (refused deletion, or a crash) must not stop the checkpoints and the snapshot from running.
# Its exit code is recorded here and returned at the very end, so systemd still marks the unit failed.
# SYNC_RC stays 0 while every step succeeds, and keeps the first non-zero code otherwise.
SYNC_RC=0

# One sync call scans every configured root (the shared owner's included), so no per-user loop.
log "--- rag_sync_nfs.py ---"
# `|| rc=$?` stops set -e from aborting on a failing sync. pipefail makes the
# pipeline's status the sync's own exit code, not the exit code of tee.
rc=0
python utils/rag_sync_nfs.py "$@" 2>&1 | tee -a "$LOGFILE" || rc=$?
if (( rc != 0 )); then
    log "WARN: sync exited $rc — deletions not applied; see log above"
    if (( SYNC_RC == 0 )); then
        SYNC_RC=$rc
    fi
fi

log "--- SQLite WAL checkpoint ---"
DB_PATH="${SQLITE_DIR}/rag_state.db"
sqlite3 "$DB_PATH" "PRAGMA wal_checkpoint(TRUNCATE);" 2>&1 | tee -a "$LOGFILE" || \
  log "WARN: WAL checkpoint failed (non-fatal)"

# The store gets the same checkpoint when it exists. Before the store migration the file is
# absent, and that is not an error. The intake worker may write the store at the same time, under the
# index lock this run does not hold. A checkpoint that cannot finish then is not an error either: the
# snapshot checkpoints the store again under both locks.
STORE_PATH="${SQLITE_DIR}/store.db"
if [[ -e "$STORE_PATH" ]]; then
    log "--- store WAL checkpoint ---"
    sqlite3 "$STORE_PATH" "PRAGMA wal_checkpoint(TRUNCATE);" 2>&1 | tee -a "$LOGFILE" || \
      log "WARN: store WAL checkpoint failed (non-fatal)"
else
    log "--- store WAL checkpoint skipped: no store.db ---"
fi

# Snapshot policy: at most one restore pair per day. Ingestion itself runs 4x/day and
# is idempotent, so a restore to the last daily pair loses nothing that the next run
# will not re-ingest. Snapshot when the newest pair on the NAS is older than
# SNAPSHOT_MIN_AGE_H hours (or none exists), or when RAG_FORCE_SNAPSHOT=1.
SNAP_DIR="${DATA_ROOT}/qdrant-snapshots/${COLLECTION}"
NEWEST_SNAP=""
while IFS= read -r -d '' snap_file; do
    snap_mtime="$(file_mtime "$snap_file")"
    if [[ -z "$NEWEST_SNAP" ]] || (( snap_mtime > NEWEST_SNAP )); then
        NEWEST_SNAP="$snap_mtime"
    fi
done < <(find "$SNAP_DIR" -maxdepth 1 -type f -name "*.snapshot" -print0 2>/dev/null)
NOW=$(date +%s)
if [[ "${RAG_FORCE_SNAPSHOT:-0}" == "1" ]] || [[ -z "$NEWEST_SNAP" ]] \
   || (( NOW - ${NEWEST_SNAP%.*} > SNAPSHOT_MIN_AGE_H * 3600 )); then
    log "--- sqlite-qdrant-snapshot.sh (keep ${SNAPSHOT_KEEP}) ---"
    # The snapshot takes the index lock itself. The `|| snap_rc=$?` keeps set -e from ending the run here,
    # so the exit code can be classified below.
    snap_rc=0
    bash scripts/sqlite-qdrant-snapshot.sh --keep "$SNAPSHOT_KEEP" 2>&1 | tee -a "$LOGFILE" || snap_rc=$?
    if (( snap_rc == 75 )); then
        # Exit 75 is EXIT_LOCK_HELD: the intake worker or registry maintenance holds the index lock. This is a skipped
        # snapshot, not a failure. The next run takes the next daily pair.
        log "--- snapshot skipped: the index lock is held by another writer (exit 75) ---"
    elif (( snap_rc != 0 )); then
        log "ERROR: snapshot exited $snap_rc — see log above"
        if (( SYNC_RC == 0 )); then
            SYNC_RC=$snap_rc
        fi
    fi
else
    log "--- snapshot skipped: newest pair is younger than ${SNAPSHOT_MIN_AGE_H} h ---"
fi

log "=== RAG ingestion complete ==="

# Return the sync's failure code, if any, so systemd marks the unit failed. The checkpoint and snapshot steps
# above have already run by this point.
exit "$SYNC_RC"
