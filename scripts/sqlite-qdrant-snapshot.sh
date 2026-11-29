#!/usr/bin/env bash
# Take a Qdrant snapshot of the `documents` collection plus a matching copy of
# rag_state.db, and keep them on the NAS as a restore pair.
#
# Where things live (retention policy: docs/RAG-strategy.md §9.1):
#   - Qdrant writes the snapshot to its LOCAL snapshots_path on the Qdrant host
#     (the snapshots_path of that host's Qdrant config, kept with the instance). That copy is
#     transient: it is downloaded to the NAS and then deleted, so Server 1's NVMe holds
#     at most one snapshot (~21 GB), and only while this script runs.
#   - The NAS keeps the newest KEEP restore pairs (default 7 = one week of daily pairs):
#       ${DATA_ROOT}/qdrant-snapshots/<collection>/<name>.snapshot
#       ${DATA_ROOT}/qdrant-snapshots/<collection>/rag_state-<timestamp>.db
#       ${DATA_ROOT}/qdrant-snapshots/<collection>/store-<timestamp>.db  (when the store exists, v0.3)
#   where <collection> is rag.qdrant_collection (the physical collection). The NAS run script
#   (scripts/ragnart-ingest-run.sh) reads the same directory for its snapshot-age check.
#
# Safety nets against filling a disk:
#   1. Before creating a snapshot, any snapshot Qdrant still holds for the collection
#      (left by an earlier crashed run) is deleted through the Qdrant API.
#   2. Before creating a snapshot, stale partial downloads (*.tmp) on the NAS are removed.
#   3. The NAS must have at least MIN_FREE_GB free, or the run aborts before creating anything.
#   4. On any failure after creation, an EXIT trap deletes the Qdrant-local snapshot and
#      the partial download.
#   5. Rotation keeps exactly KEEP pairs and removes orphan rag_state-*.db and
#      store-*.db copies.
#
# Usage: bash scripts/sqlite-qdrant-snapshot.sh [--keep N]   (default: keep 7)
# Required environment (set by the invoking unit; there are no defaults for deployment values):
#   RAGNART_PYTHON  the venv's python. Used to run `python -m ragnart.config get` and the lock guard.
#   RAGNART_CONFIG  the registry's ragnart.yaml. The Qdrant URL, the collection name, the data root
#                   (db_base_path) and the SQLite folder (sqlite_dir, default {db_base_path}/sqlite) are read from it.
set -euo pipefail

# The venv's python must be named by the invoking unit. There is no default: a missing value stops the run here.
: "${RAGNART_PYTHON:?RAGNART_PYTHON must be set by the invoking unit}"

# --- Single-writer guard: this script must run under BOTH locks -----------------------
# Why: the SQLite WAL checkpoints, the Qdrant snapshot and the copies of rag_state.db and store.db
# are one logical point-in-time pair. The index writers (the intake worker and registry maintenance) hold the
# index lock (rag.ingest_lock in ragnart.yaml), and the NAS ingestion run holds the NAS lock
# (rag.nas_ingest.lock). The whole body runs with both held, so neither writer can change the state between
# these steps.
#
# How: the body runs only when this process is under both lock holders. Otherwise `exec` replaces this
# process with a `run --which index` wrapper. That wrapper takes the index lock and runs a `run --which nas`
# wrapper, which takes the NAS lock and re-invokes this script. The index lock is taken first, then the NAS
# lock. Each take fails fast with exit 75 (EXIT_LOCK_HELD) when another writer holds it, and nothing is written.
#
# When the NAS run script (scripts/ragnart-ingest-run.sh) already holds the NAS lock, the nested
# `run --which nas` finds that lock held by its ancestor, so it takes nothing new and the body runs under it.
#
# The project directory is resolved from this file's own location, so the guard works both when called by the
# run script and when an operator runs it directly. The python named by RAGNART_PYTHON is used explicitly, so that
# a bare python3 without pyyaml cannot be used.
SELF="$(readlink -f "$0")"
PROJECT_DIR="$(dirname "$SELF")/.."
# `ragnart` is importable only from the project root, so run the guard from there.
cd "$PROJECT_DIR"
if ! { "$RAGNART_PYTHON" -m ragnart.lock held --which index && "$RAGNART_PYTHON" -m ragnart.lock held --which nas; }; then
    exec "$RAGNART_PYTHON" -m ragnart.lock run --which index -- "$RAGNART_PYTHON" -m ragnart.lock run --which nas -- bash "$SELF" "$@"
fi

# Every deployment value is read through the same loader the services use (`python -m ragnart.config get`).
QDRANT_URL="$("$RAGNART_PYTHON" -m ragnart.config get rag.qdrant_url)"
# The physical collection name, not an alias: Qdrant's snapshot API is addressed by the name the collection really has.
COLLECTION="$("$RAGNART_PYTHON" -m ragnart.config get rag.qdrant_collection)"
DATA_ROOT="$("$RAGNART_PYTHON" -m ragnart.config get db_base_path)"
# The folder of the two SQLite databases: sqlite_dir when the registry sets it, else {db_base_path}/sqlite (D62).
SQLITE_DIR="$("$RAGNART_PYTHON" -m ragnart.config get sqlite_dir)"
SNAPSHOTS_NFS_DIR="${DATA_ROOT}/qdrant-snapshots/${COLLECTION}"
SQLITE_DB="${SQLITE_DIR}/rag_state.db"
# The store (v0.3). It is copied with the pair when the file exists; before the v0.3
# store migration it does not, and the copy is skipped.
STORE_DB="${SQLITE_DIR}/store.db"
KEEP=7
MIN_FREE_GB=60           # ~3x one snapshot (~21 GB); abort below this

log() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ)  $*"; }

# The size of a file in bytes, or 0 when it cannot be read. GNU stat takes -c; BSD stat (macOS) takes -f.
# Trying both keeps the script portable between Linux and macOS.
file_size() { stat -c%s "$1" 2>/dev/null || stat -f%z "$1" 2>/dev/null || echo 0; }

# The modification time of a file in whole seconds since the epoch, or 0 when it cannot be read.
# Same GNU-then-BSD shape as file_size(): GNU stat takes -c, BSD stat (macOS) takes -f.
file_mtime() { stat -c%Y "$1" 2>/dev/null || stat -f%m "$1" 2>/dev/null || echo 0; }

# Free space of the filesystem holding a directory, in whole GiB, rounded up (the same figure GNU
# df gives in GiB units). Only POSIX df flags: -P (one line per filesystem) and -k (1024-byte blocks), so the
# same code runs on GNU (Linux) and BSD (macOS). The 4th column of the second line is "Available".
free_gib() { df -Pk "$1" | awk 'NR==2 {print int(($4 + 1048575) / 1048576)}'; }

while [[ $# -gt 0 ]]; do
    case "$1" in
        --keep) KEEP="$2"; shift 2 ;;
        *) echo "Unknown option: $1" >&2; exit 1 ;;
    esac
done

mkdir -p "${SNAPSHOTS_NFS_DIR}"

# --- Safety net 1: delete any snapshot Qdrant still holds for this collection -------
# Normally there are none; a crashed earlier run could have left one on Server 1's NVMe.
STALE_NAMES=$(curl -sf "${QDRANT_URL}/collections/${COLLECTION}/snapshots" \
    | python3 -c "import sys,json; print('\n'.join(s['name'] for s in json.load(sys.stdin)['result']))")
for stale in ${STALE_NAMES}; do
    log "Deleting stale Qdrant-local snapshot: ${stale}"
    curl -sf -X DELETE "${QDRANT_URL}/collections/${COLLECTION}/snapshots/${stale}" > /dev/null
done

# --- Safety net 2: remove partial downloads left by an earlier crashed run -----------
# Only one snapshot can be active at a time: it takes both locks, so a second one exits 75
# before it gets here. Any *.tmp here is therefore stale.
find "${SNAPSHOTS_NFS_DIR}" -maxdepth 1 -type f -name "*.tmp" -print -delete \
    | sed "s|^|$(date -u +%Y-%m-%dT%H:%M:%SZ)  Deleted stale partial download: |"

# --- Safety net 3: enough free space on the NAS? ------------------------------------
FREE_GB=$(free_gib "${SNAPSHOTS_NFS_DIR}")
if [[ "${FREE_GB}" -lt "${MIN_FREE_GB}" ]]; then
    log "ERROR: only ${FREE_GB} GB free on the NAS (need ${MIN_FREE_GB} GB) -- snapshot skipped" >&2
    exit 1
fi

# Checkpoint SQLite WAL first so rag_state.db is fully self-contained before
# the Qdrant snapshot is created -- both reflect the same logical point in time.
log "Checkpointing SQLite WAL..."
sqlite3 "${SQLITE_DB}" "PRAGMA wal_checkpoint(TRUNCATE);"

# Create snapshot (written by Qdrant to its local snapshots_path on Server 1)
log "Creating snapshot for '${COLLECTION}'..."
RESPONSE=$(curl -sf -X POST "${QDRANT_URL}/collections/${COLLECTION}/snapshots")
NAME=$(python3 -c "import sys,json; print(json.load(sys.stdin)['result']['name'])" <<< "$RESPONSE")
log "Created: ${NAME}"

# --- Safety net 4: on any failure from here on, delete the Qdrant-local snapshot and
# the partial download, so nothing is orphaned on Server 1 or on the NAS. On success
# the EXIT trap receives rc=0 and does nothing.
cleanup_on_failure() {
    local rc="$1"
    if [[ "${rc}" -ne 0 ]]; then
        log "ERROR: snapshot run failed (exit ${rc}) -- cleaning up Qdrant-local snapshot and .tmp" >&2
        if [[ -n "${NAME:-}" ]]; then
            # The snapshot may already be deleted on the success path; a 404 is fine.
            curl -sf -X DELETE "${QDRANT_URL}/collections/${COLLECTION}/snapshots/${NAME}" >/dev/null 2>&1 || true
        fi
        if [[ -n "${TEMP_FILE:-}" ]]; then
            rm -f "${TEMP_FILE}"
        fi
    fi
}
trap 'cleanup_on_failure $?' EXIT

# Download snapshot to the NAS
log "Downloading to NFS..."
TEMP_FILE="${SNAPSHOTS_NFS_DIR}/${NAME}.tmp"
FINAL_FILE="${SNAPSHOTS_NFS_DIR}/${NAME}"

curl -sf --max-time 7200 \
    "${QDRANT_URL}/collections/${COLLECTION}/snapshots/${NAME}" \
    -o "${TEMP_FILE}"

# Verify download is non-empty
FILE_SIZE=$(file_size "${TEMP_FILE}")
if [[ "${FILE_SIZE}" -le 0 ]]; then
    log "ERROR: Downloaded snapshot is empty (${FILE_SIZE} bytes)" >&2
    exit 1
fi

mv "${TEMP_FILE}" "${FINAL_FILE}"
log "Download complete ($(numfmt --to=iec-i --suffix=B "${FILE_SIZE}" 2>/dev/null || echo "${FILE_SIZE} bytes"))"

# Delete the transient snapshot from Qdrant (Server 1 local NVMe)
log "Deleting snapshot from Qdrant local storage..."
curl -sf -X DELETE "${QDRANT_URL}/collections/${COLLECTION}/snapshots/${NAME}" > /dev/null
log "Qdrant local copy deleted"

# Copy rag_state.db alongside the Qdrant snapshot with a matching timestamp.
# NAME is e.g. documents_new-8393594205839792-2026-11-13-12-10-48.snapshot
SNAP_TS="${NAME#*-*-}"          # -> 2026-11-13-12-10-48.snapshot
SNAP_TS="${SNAP_TS%.snapshot}"  # -> 2026-11-13-12-10-48
SQLITE_DST="${SNAPSHOTS_NFS_DIR}/rag_state-${SNAP_TS}.db"
log "Copying rag_state.db -> $(basename "${SQLITE_DST}")..."
cp "${SQLITE_DB}" "${SQLITE_DST}"
log "SQLite copy complete ($(numfmt --to=iec-i --suffix=B "$(file_size "${SQLITE_DST}")" 2>/dev/null || echo "?"))"

# The store travels with the same pair, under the same timestamp. Its WAL is folded
# into the main file first, so the copy alone holds every committed change (the -wal file is
# not copied). This script holds both locks, so nothing writes to it during the copy.
if [[ -e "${STORE_DB}" ]]; then
    log "Checkpointing store WAL..."
    sqlite3 "${STORE_DB}" "PRAGMA wal_checkpoint(TRUNCATE);"
    STORE_DST="${SNAPSHOTS_NFS_DIR}/store-${SNAP_TS}.db"
    log "Copying store.db -> $(basename "${STORE_DST}")..."
    cp "${STORE_DB}" "${STORE_DST}"
    log "Store copy complete ($(numfmt --to=iec-i --suffix=B "$(file_size "${STORE_DST}")" 2>/dev/null || echo "?"))"
else
    log "No store.db at ${STORE_DB}: store not copied"
fi

# --- Safety net 5: rotation. Keep the KEEP newest pairs, delete the rest. ------------
log "Rotating snapshots (keeping ${KEEP} most recent)..."
find "${SNAPSHOTS_NFS_DIR}" -maxdepth 1 -type f -name "*.snapshot" -print0 \
    | while IFS= read -r -d '' snap_file; do
        printf '%s %s\n' "$(file_mtime "${snap_file}")" "${snap_file}"
    done \
    | sort -rn \
    | tail -n +"$((KEEP + 1))" \
    | cut -d' ' -f2- \
    | while read -r old_file; do
        rm -f "${old_file}"
        log "Deleted old snapshot: $(basename "${old_file}")"
    done

# Remove any <prefix>-*.db copy whose matching snapshot no longer exists (its pair was
# rotated out above, or it was left behind by an older script version). The copies carry
# the snapshot's timestamp, so the snapshot is matched on that timestamp.
remove_unpaired_copies() {
    local prefix="$1"
    local db_copy ts
    for db_copy in "${SNAPSHOTS_NFS_DIR}/${prefix}"-*.db; do
        [[ -e "${db_copy}" ]] || continue
        ts="$(basename "${db_copy}" .db)"; ts="${ts#"${prefix}"-}"
        if ! compgen -G "${SNAPSHOTS_NFS_DIR}/*-${ts}.snapshot" > /dev/null; then
            rm -f "${db_copy}"
            log "Deleted unpaired SQLite copy: $(basename "${db_copy}")"
        fi
    done
}
remove_unpaired_copies rag_state
remove_unpaired_copies store

log "Snapshot pairs in NFS: $(find "${SNAPSHOTS_NFS_DIR}" -maxdepth 1 -type f -name "*.snapshot" | wc -l)/${KEEP}"
log "Snapshot complete"
