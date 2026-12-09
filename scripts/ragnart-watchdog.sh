#!/usr/bin/env bash
# RAGNART watchdog: one tick of health numbers for a registry, every run (timer every 10 minutes).
#
# Each tick reads: the Qdrant points of the registry's alias (and the growth since the last tick), the points still on
# an older pipeline version, the intake queue depth and the intake failures since the last tick (store.db, read only),
# the disk use of db_base_path (and of the Qdrant storage when given), the picture-description failures since the last
# tick (the intake unit's journal), and the GPU memory when nvidia-smi exists.
#
# Output: one line per tick. With no breach, "[watchdog] OK <metrics>". With a breach, one "[watchdog] ALERT <metric>"
# line per breach (each carries the same metrics), then WATCHDOG_PAUSE_CMD runs once. Exit 0 for OK and ALERT.
# Exit 1 with a "[watchdog] ERROR" line when a tick cannot read its numbers. Exit 2 when the environment or the
# configuration is refused, before any number is read.
#
# Required environment (set by the invoking systemd unit; there are no defaults for thresholds):
#   RAGNART_PYTHON               the venv's python (`python -m ragnart.config`, and the probe below).
#   RAGNART_CONFIG               the registry's ragnart.yaml. Read through `python -m ragnart.config get`.
#   WATCHDOG_MAX_POINTS_GROWTH   most points added to the alias in one tick (an integer). ALERT when more.
#   WATCHDOG_MAX_DISK_PCT        most used percent of the disk holding db_base_path (0 to 100). ALERT when more.
#   WATCHDOG_MAX_ERROR_RATE      most intake failures in one tick (an integer; the failed count of store.db's intake
#                                table, as the increase since the last tick). ALERT when more.
#   WATCHDOG_MAX_DESC_FAILURES   most "picture description failed:" lines in one tick (an integer). ALERT when more.
#
# Optional environment:
#   WATCHDOG_PAUSE_CMD           a shell command run once on every tick that has an ALERT (for example
#                                "systemctl stop ragnart-migrate.timer"). A failing command makes the tick an ERROR.
#   WATCHDOG_LOG_FILE            also append every line to this file (the registry's NAS-run log, rag-ingest.log).
#   WATCHDOG_STATE_FILE          the previous tick's numbers (key=value). Default: ${db_base_path}/logs/ragnart-watchdog.state
#                                (the same logs folder as the NAS run). Written after every tick that reads its numbers.
#   WATCHDOG_STATUS_FILE         the latest numbers and the status, as key=value, written atomically every tick.
#   WATCHDOG_QDRANT_STORAGE      the Qdrant storage folder; its disk use is reported too (disk_qdrant_pct).
#   WATCHDOG_INTAKE_UNIT         the intake unit whose journal is read for description failures (default: ragnart-intake).
#                                Without journalctl the description count is reported as n/a and not alerted on.
set -euo pipefail

# --- Refusal: the environment, before anything is read ---------------------------------------------------------------
missing=()
for var in RAGNART_PYTHON RAGNART_CONFIG WATCHDOG_MAX_POINTS_GROWTH WATCHDOG_MAX_DISK_PCT \
           WATCHDOG_MAX_ERROR_RATE WATCHDOG_MAX_DESC_FAILURES; do
    if [[ -z "${!var:-}" ]]; then
        missing+=("$var")
    fi
done
if (( ${#missing[@]} > 0 )); then
    echo "[watchdog] ERROR refused: required environment not set: ${missing[*]}" >&2
    exit 2
fi
for var in WATCHDOG_MAX_POINTS_GROWTH WATCHDOG_MAX_ERROR_RATE WATCHDOG_MAX_DESC_FAILURES; do
    if ! [[ "${!var}" =~ ^[0-9]+$ ]]; then
        echo "[watchdog] ERROR refused: $var must be a whole number, got '${!var}'" >&2
        exit 2
    fi
done
if ! [[ "$WATCHDOG_MAX_DISK_PCT" =~ ^[0-9]+$ ]] || (( WATCHDOG_MAX_DISK_PCT > 100 )); then
    echo "[watchdog] ERROR refused: WATCHDOG_MAX_DISK_PCT must be a whole number from 0 to 100, got '$WATCHDOG_MAX_DISK_PCT'" >&2
    exit 2
fi

PY="$RAGNART_PYTHON"
SELF="$(readlink -f "$0")"
PROJECT="$(dirname "$SELF")/.."
cd "$PROJECT"

# The data root and the SQLite folder come from the registry's configuration, through the same loader the services use.
if ! DATA_ROOT="$("$PY" -m ragnart.config get db_base_path 2>/dev/null)"; then
    echo "[watchdog] ERROR refused: db_base_path cannot be read from RAGNART_CONFIG" >&2
    exit 2
fi
if ! SQLITE_DIR="$("$PY" -m ragnart.config get sqlite_dir 2>/dev/null)"; then
    echo "[watchdog] ERROR refused: sqlite_dir cannot be read from RAGNART_CONFIG" >&2
    exit 2
fi
STORE_PATH="${SQLITE_DIR}/store.db"   # the same file as ragnart/config.py store_db_path(): sqlite_dir/store.db
STATE_FILE="${WATCHDOG_STATE_FILE:-${DATA_ROOT}/logs/ragnart-watchdog.state}"
STATUS_FILE="${WATCHDOG_STATUS_FILE:-}"
LOGFILE="${WATCHDOG_LOG_FILE:-}"
UNIT="${WATCHDOG_INTAKE_UNIT:-ragnart-intake}"
if [[ -n "$LOGFILE" ]]; then
    mkdir -p "$(dirname "$LOGFILE")"
fi

log() {
    local line
    line="$(date -u +%Y-%m-%dT%H:%M:%SZ)  $*"
    echo "$line"
    if [[ -n "$LOGFILE" ]]; then
        echo "$line" >> "$LOGFILE" || echo "[watchdog] ERROR cannot append to WATCHDOG_LOG_FILE=$LOGFILE" >&2
    fi
}

fail() {
    log "[watchdog] ERROR $*"
    exit 1
}
trap 'fail "unexpected failure at line $LINENO"' ERR

# The probe: Qdrant counts and the store's intake counts. One python call, so one start-up per tick.
# Qdrant is read through the registry's alias (ragnart/collection.py alias_name). Older points are those whose
# pipeline_version is not the current one. store.db is opened read only.
PROBE='
import sqlite3
import sys

from qdrant_client.models import FieldCondition, Filter, MatchValue

from ragnart.collection import alias_name, get_client
from ragnart.config import load_config
from ragnart.schema import CURRENT_PIPELINE_VERSION, FIELD_PIPELINE_VERSION

config = load_config()
client = get_client(config["rag"]["qdrant_url"])
name = alias_name(config["registry"]["name"])
points = client.count(name, exact=True).count
older = client.count(
    name,
    count_filter=Filter(must_not=[FieldCondition(
        key=FIELD_PIPELINE_VERSION, match=MatchValue(value=CURRENT_PIPELINE_VERSION),
    )]),
    exact=True,
).count
conn = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
try:
    by_status = dict(conn.execute("SELECT status, COUNT(*) FROM intake GROUP BY status").fetchall())
finally:
    conn.close()
queued = by_status.get("received", 0) + by_status.get("processing", 0)
print(f"points={points}")
print(f"older={older}")
print(f"intake_queue={queued}")
print(f"intake_failed={by_status.get('failed', 0)}")
'

if [[ ! -f "$STORE_PATH" ]]; then
    fail "store.db not found at $STORE_PATH"
fi
if ! probe_out="$("$PY" -c "$PROBE" "$STORE_PATH" 2>&1)"; then
    fail "probe failed (Qdrant or store.db unreadable): $(printf '%s' "$probe_out" | tail -n 1)"
fi
points="$(printf '%s\n' "$probe_out" | sed -n 's/^points=//p')"
older="$(printf '%s\n' "$probe_out" | sed -n 's/^older=//p')"
queue="$(printf '%s\n' "$probe_out" | sed -n 's/^intake_queue=//p')"
failed="$(printf '%s\n' "$probe_out" | sed -n 's/^intake_failed=//p')"
if [[ -z "$points" || -z "$older" || -z "$queue" || -z "$failed" ]]; then
    fail "probe answered without all four numbers: $(printf '%s' "$probe_out" | tail -n 1)"
fi

# --- Disk: the POSIX df form (-P, -k), the same on GNU and BSD ---------------------------------------------------------
disk_pct_of() {
    df -Pk "$1" | awk 'NR == 2 { sub("%", "", $5); print $5 }'
}
disk_db="$(disk_pct_of "$DATA_ROOT")"
disk_qdrant="n/a"
if [[ -n "${WATCHDOG_QDRANT_STORAGE:-}" ]]; then
    disk_qdrant="$(disk_pct_of "$WATCHDOG_QDRANT_STORAGE")"
fi

# --- GPU memory, when the host has nvidia-smi -----------------------------------------------------------------------
gpu_pct="n/a"
if command -v nvidia-smi >/dev/null 2>&1; then
    gpu_raw="$(nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader,nounits 2>/dev/null || true)"
    if [[ -n "$gpu_raw" ]]; then
        gpu_pct="$(printf '%s\n' "$gpu_raw" | awk -F', *' '{ used += $1; total += $2 } END { if (total > 0) printf "%d", used * 100 / total; else print "n/a" }')"
    fi
fi

# --- The previous tick (state file): growth, failures and the journal window ----------------------------------------
prev_epoch="" prev_points="" prev_failed=""
if [[ -f "$STATE_FILE" ]]; then
    prev_epoch="$(sed -n 's/^tick_epoch=//p' "$STATE_FILE" | tail -n 1)"
    prev_points="$(sed -n 's/^points=//p' "$STATE_FILE" | tail -n 1)"
    prev_failed="$(sed -n 's/^intake_failed=//p' "$STATE_FILE" | tail -n 1)"
fi
now="$(date +%s)"
growth=0
if [[ -n "$prev_points" ]] && (( points > prev_points )); then
    growth=$(( points - prev_points ))
fi
errors_tick=0
if [[ -n "$prev_failed" ]] && (( failed > prev_failed )); then
    errors_tick=$(( failed - prev_failed ))
fi

# Description failures: the intake unit's journal since the last tick (or the last 10 minutes on the first tick).
desc_failures="n/a"
if command -v journalctl >/dev/null 2>&1; then
    since_epoch="${prev_epoch:-$(( now - 600 ))}"
    desc_failures="$(journalctl -u "$UNIT" --since "@${since_epoch}" --no-pager -o cat 2>/dev/null \
        | grep -c -F "picture description failed: " || true)"
fi

# --- Breaches -------------------------------------------------------------------------------------------------------
metrics="points=${points} points_growth=${growth} older_points=${older} intake_queue=${queue} intake_failed=${failed}"
metrics="${metrics} intake_errors_tick=${errors_tick} disk_db_pct=${disk_db} disk_qdrant_pct=${disk_qdrant}"
metrics="${metrics} desc_failures=${desc_failures} gpu_pct=${gpu_pct}"

alerts=()
if [[ -n "$prev_points" ]] && (( growth > WATCHDOG_MAX_POINTS_GROWTH )); then
    alerts+=("points_growth value=${growth} max=${WATCHDOG_MAX_POINTS_GROWTH}")
fi
if (( disk_db > WATCHDOG_MAX_DISK_PCT )); then
    alerts+=("disk_db value=${disk_db}% max=${WATCHDOG_MAX_DISK_PCT}%")
fi
if [[ "$disk_qdrant" != "n/a" ]] && (( disk_qdrant > WATCHDOG_MAX_DISK_PCT )); then
    alerts+=("disk_qdrant value=${disk_qdrant}% max=${WATCHDOG_MAX_DISK_PCT}%")
fi
if (( errors_tick > WATCHDOG_MAX_ERROR_RATE )); then
    alerts+=("intake_errors value=${errors_tick} max=${WATCHDOG_MAX_ERROR_RATE}")
fi
if [[ "$desc_failures" != "n/a" ]] && (( desc_failures > WATCHDOG_MAX_DESC_FAILURES )); then
    alerts+=("description_failures value=${desc_failures} max=${WATCHDOG_MAX_DESC_FAILURES}")
fi

status="OK"
if (( ${#alerts[@]} > 0 )); then
    status="ALERT"
    for alert in "${alerts[@]}"; do
        log "[watchdog] ALERT ${alert} | ${metrics}"
    done
else
    log "[watchdog] OK ${metrics}"
fi

# --- The pause, once per tick with an ALERT -------------------------------------------------------------------------
pause_rc=""
if [[ "$status" == "ALERT" && -n "${WATCHDOG_PAUSE_CMD:-}" ]]; then
    pause_rc=0
    bash -c "$WATCHDOG_PAUSE_CMD" || pause_rc=$?
    log "[watchdog] pause command ran (exit ${pause_rc}): ${WATCHDOG_PAUSE_CMD}"
fi

# --- State and status, written atomically ----------------------------------------------------------------------------
mkdir -p "$(dirname "$STATE_FILE")"
{
    echo "tick_epoch=${now}"
    echo "points=${points}"
    echo "intake_failed=${failed}"
} > "$STATE_FILE.tmp"
mv -f "$STATE_FILE.tmp" "$STATE_FILE"

if [[ -n "$STATUS_FILE" ]]; then
    mkdir -p "$(dirname "$STATUS_FILE")"
    {
        echo "checked_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        echo "status=${status}"
        echo "alerts=${#alerts[@]}"
        echo "points=${points}"
        echo "points_growth=${growth}"
        echo "older_points=${older}"
        echo "intake_queue=${queue}"
        echo "intake_failed=${failed}"
        echo "intake_errors_tick=${errors_tick}"
        echo "disk_db_pct=${disk_db}"
        echo "disk_qdrant_pct=${disk_qdrant}"
        echo "desc_failures=${desc_failures}"
        echo "gpu_pct=${gpu_pct}"
    } > "$STATUS_FILE.tmp"
    mv -f "$STATUS_FILE.tmp" "$STATUS_FILE"
fi

if [[ -n "$pause_rc" ]] && (( pause_rc != 0 )); then
    fail "the pause command failed (exit ${pause_rc}); the ALERT lines above still stand"
fi
exit 0
