#!/usr/bin/env python3
"""
Show RAG ingestion queue status and Qdrant collection stats.

Usage (run from project root):
    python utils/rag_status.py
    python utils/rag_status.py --user <owner>
    python utils/rag_status.py --ignored                 # detailed listing: ignored files + rationale
    python utils/rag_status.py --watch /tmp/ingest.log   # live monitor
    python utils/rag_status.py --list-pending            # print every pending file path (pipeable)
    python utils/rag_status.py --list-pending 50         # limit to first 50
    python utils/rag_status.py --list-pending --user <owner>
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from datetime import datetime as _DT
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ragnart.collection import alias_name  # noqa: E402
from ragnart.config import load_config, state_db_path  # noqa: E402
from ragnart.state import StateDB  # noqa: E402
from ragnart.status import print_status  # noqa: E402


# ---------------------------------------------------------------------------
# Log parsing patterns for --watch mode
# ---------------------------------------------------------------------------

_RE_TIMESTAMP = re.compile(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d+)')


def _parse_ts(line: str) -> float | None:
    """Return Unix timestamp from the log-line prefix, or None."""
    m = _RE_TIMESTAMP.match(line)
    if not m:
        return None
    try:
        return _DT.strptime(m.group(1), '%Y-%m-%d %H:%M:%S,%f').timestamp()
    except ValueError:
        return None


# "Starting ingest: 507 files pending"
_RE_START = re.compile(r'Starting ingest: (\d+) files pending')

# "Processing [270 done / 10 failed]: /mnt/nas/<user>/.../stockdata2.csv"
_RE_PROCESSING = re.compile(r'Processing \[(\d+) done / (\d+) failed\]: (.+)')

# "Chunked CFM Radar - 2022 Annual Report.pdf → 33 chunks  strategy=flat  file_type=pdf"
# Group 1: filename, 2: chunk count, 3: strategy, 4: file_type
_RE_CHUNKED = re.compile(r'Chunked (.+?) → (\d+) chunks\s+strategy=(\S+)\s+file_type=(\S+)')

# "Ingested Example Report.pdf: 33 points  owner=<owner>  tag=—"
# Group 1: filename, 2: point count
_RE_INGESTED = re.compile(r'Ingested (.+?): (\d+) points')

# "Embedding progress: 50/6806  stockdata2.csv"
# Group 1: done, 2: total, 3: filename (trailing whitespace stripped by caller)
_RE_EMBED_PROG = re.compile(r'Embedding progress: (\d+)/(\d+)\s+(.+)')


def parse_log(log_path: str) -> dict:
    """
    Single-pass scan of an ingestion log file (the log the ingestion run writes).

    Tracks all in-flight files simultaneously (required for --workers > 1).
    With multiple workers, Processing/Chunked/Embedding lines from different
    files interleave in the log. The old single-state machine would reset on
    each new Processing line, losing progress for any file whose Chunked line
    appeared before a later Processing line.

    Returns state for the most interesting in-flight file:
      - prefers the file currently in 'embedding' phase with the most recent
        progress timestamp (i.e. the file the GPU is actively working on)
      - falls back to the last 'parsing' file, then the last 'done' file

    Keys in the returned dict (same interface as before):
      files_done        int|None
      files_failed      int|None
      current_file_path str|None
      total_chunks      int|None
      chunks_embedded   int
      initial_pending   int|None
      phase             str        -- idle | parsing | embedding | done
      file_type         str|None
      strategy          str|None
      embed_start_ts    float|None
      last_progress_ts  float|None
    """
    # Per-file state keyed by full NFS path
    files: dict[str, dict] = {}
    # basename → full path (for associating Chunked/Embedded/Ingested with Processing)
    name_to_path: dict[str, str] = {}
    initial_pending: int | None = None

    with open(log_path, 'r', errors='replace') as fh:
        for line in fh:

            m = _RE_START.search(line)
            if m:
                initial_pending = int(m.group(1))
                continue

            m = _RE_PROCESSING.search(line)
            if m:
                full_path = m.group(3).strip()
                fname = Path(full_path).name
                name_to_path[fname] = full_path
                files[full_path] = {
                    'files_done':        int(m.group(1)),
                    'files_failed':      int(m.group(2)),
                    'current_file_path': full_path,
                    'total_chunks':      None,
                    'chunks_embedded':   0,
                    '_last_embed_prog':  None,
                    'phase':             'parsing',
                    'file_type':         None,
                    'strategy':          None,
                    'embed_start_ts':    None,
                    'last_progress_ts':  None,
                }
                continue

            m = _RE_CHUNKED.search(line)
            if m:
                full_path = name_to_path.get(m.group(1))
                if full_path and full_path in files:
                    files[full_path].update({
                        'total_chunks':   int(m.group(2)),
                        'strategy':       m.group(3),
                        'file_type':      m.group(4),
                        'phase':          'embedding',
                        'embed_start_ts': _parse_ts(line),
                    })
                continue

            m = _RE_INGESTED.search(line)
            if m:
                full_path = name_to_path.get(m.group(1))
                if full_path and full_path in files:
                    fs = files[full_path]
                    fs['chunks_embedded'] = fs['total_chunks'] or int(m.group(2))
                    fs['phase'] = 'done'
                continue

            m = _RE_EMBED_PROG.search(line)
            if m:
                full_path = name_to_path.get(m.group(3).strip())
                if full_path and full_path in files:
                    files[full_path]['_last_embed_prog'] = (int(m.group(1)), int(m.group(2)))
                    files[full_path]['last_progress_ts'] = _parse_ts(line)
                continue

    # Resolve _last_embed_prog for every tracked file
    for fs in files.values():
        lp = fs.pop('_last_embed_prog')
        if lp is not None and fs['phase'] == 'embedding':
            fs['chunks_embedded'] = lp[0]

    # Pick the most interesting file to display:
    #   1. embedding phase — most recently active (highest last_progress_ts)
    #   2. parsing phase   — most recently started (last in dict order)
    #   3. done phase      — most recently completed (last in dict order)
    #   4. nothing seen    — return idle sentinel
    if not files:
        return {
            'files_done': None, 'files_failed': None, 'current_file_path': None,
            'total_chunks': None, 'chunks_embedded': 0, 'initial_pending': initial_pending,
            'phase': 'idle', 'file_type': None, 'strategy': None,
            'embed_start_ts': None, 'last_progress_ts': None,
        }

    embedding = [fs for fs in files.values() if fs['phase'] == 'embedding']
    if embedding:
        best = max(embedding, key=lambda fs: fs.get('last_progress_ts') or 0.0)
    else:
        # Prefer parsing over done; within each phase take last-seen (dict insertion order)
        parsing = [fs for fs in files.values() if fs['phase'] == 'parsing']
        best = parsing[-1] if parsing else list(files.values())[-1]

    best['initial_pending'] = initial_pending
    return best


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def _clear() -> None:
    sys.stdout.write('\033[2J\033[H')
    sys.stdout.flush()


def _fmt_duration(secs: float) -> str:
    """Format a duration in seconds as '1h 23m 45s' or '23m 45s'."""
    secs = max(0.0, secs)
    h = int(secs // 3600)
    m = int((secs % 3600) // 60)
    s = int(secs % 60)
    if h:
        return f"{h}h {m:02d}m {s:02d}s"
    return f"{m}m {s:02d}s"


def _bar(done: int, total: int, width: int = 38) -> str:
    """ASCII progress bar: [####···]"""
    if total <= 0:
        return '[' + '·' * width + ']'
    filled = int(width * done / total)
    return '[' + '#' * filled + '·' * (width - filled) + ']'


def _row(label: str, value: str, lw: int = 12) -> str:
    return f"  {label:<{lw}}: {value}"


# ---------------------------------------------------------------------------
# Watch mode
# ---------------------------------------------------------------------------

def watch_mode(log_path: str, state_db: StateDB, interval: int = 2) -> None:
    """
    Continuously display per-file chunk progress and overall queue stats.

    Reads log_path on every refresh for file-level chunk progress.
    Reads SQLite (state_db) for overall queue counts.
    Refreshes every `interval` seconds until Ctrl-C.
    """
    if not Path(log_path).exists():
        sys.exit(f"ERROR: log file not found: {log_path}")

    try:
        while True:
            log = parse_log(log_path)

            try:
                db = state_db.get_counts()
                db_err = None
            except Exception as exc:
                db = {}
                db_err = str(exc)

            _clear()
            now = time.strftime('%H:%M:%S')
            print(f"=== RAG Ingest Monitor  (refresh: {interval}s · Ctrl-C to stop) ===\n")

            # ---- Current file ----------------------------------------
            if log['current_file_path']:
                path  = log['current_file_path']
                fname = Path(path).name
                parts = Path(path).parts
                # Show last 4 path components to keep it readable
                short = os.path.join(*parts[-4:]) if len(parts) > 4 else path

                print(_row("Ingesting", fname))
                print(_row("Path", f".../{short}"))
                if log['file_type']:
                    strat = f"  ({log['strategy']})" if log['strategy'] else ""
                    print(_row("Type", f"{log['file_type']}{strat}"))
                print(_row("Phase", log['phase']))
                print()

                total = log['total_chunks']
                done  = log['chunks_embedded']

                if total is None:
                    print("  Chunks    : parsing in progress…")
                else:
                    pct_done      = done / total * 100 if total else 0.0
                    pct_left      = 100.0 - pct_done
                    remaining_cnt = total - done
                    print(_row("Chunks", f"{done:,} / {total:,}"))
                    print(f"  {_bar(done, total)}  {pct_done:.1f}% done · {pct_left:.1f}% remaining  ({remaining_cnt:,} left)")

                    # ETA: derived from embed_start_ts (Chunked line) and last progress ts
                    embed_start_ts   = log.get('embed_start_ts')
                    last_progress_ts = log.get('last_progress_ts')
                    if (
                        embed_start_ts and last_progress_ts
                        and last_progress_ts > embed_start_ts
                        and done > 0
                    ):
                        rate = done / (last_progress_ts - embed_start_ts)  # chunks/sec
                        elapsed_secs  = time.time() - embed_start_ts
                        eta_secs      = remaining_cnt / rate
                        eta_abs_str   = time.strftime('%H:%M:%S', time.localtime(time.time() + eta_secs))
                        print(
                            f"  Elapsed : {_fmt_duration(elapsed_secs)}"
                            f"  ·  Rate: {rate * 60:.1f} chunks/min"
                            f"  ·  ETA: ~{_fmt_duration(eta_secs)} ({eta_abs_str})"
                        )
            else:
                print("  No file currently being processed.")

            # ---- Overall progress ------------------------------------
            print()
            print("Overall (from DB):")

            if db_err:
                print(f"  DB unavailable: {db_err}")
            else:
                total_f  = db.get('total', 0)
                done_f   = db.get('completed', 0)
                pend_f   = db.get('pending', 0)
                proc_f   = db.get('processing', 0)
                ignor_f  = db.get('ignored', 0)
                pct_f    = done_f / total_f * 100 if total_f else 0.0

                print(_row("Files", f"{done_f:,} / {total_f:,}  ({pct_f:.1f}%)"))
                print(f"  {_bar(done_f, total_f)}")
                print()
                print(f"  {'pending':<12}: {pend_f:>6,}")
                print(f"  {'processing':<12}: {proc_f:>6,}")
                print(f"  {'completed':<12}: {done_f:>6,}")
                print(f"  {'ignored':<12}: {ignor_f:>6,}")
                print(f"  {'─' * 20}")
                print(f"  {'total':<12}: {total_f:>6,}")

            print(f"\n  Updated: {now}")
            time.sleep(interval)

    except KeyboardInterrupt:
        print("\nStopped.")


# ---------------------------------------------------------------------------
# Original one-shot status display
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Show RAG pipeline status")
    parser.add_argument("--user", metavar="OWNER", help="Filter counts by owner (e.g. <owner>)")
    parser.add_argument("--ignored", action="store_true", help="Detailed listing of ignored files with retry count and last error")
    parser.add_argument(
        "--watch", metavar="LOG_FILE",
        help="Continuously monitor an ingestion log file (error if not given)",
    )
    parser.add_argument(
        "--list-pending", dest="list_pending",
        nargs="?", type=int, const=-1, default=None, metavar="LIMIT",
        help="Print pending file paths (one per line). Optional LIMIT caps output. Honors --user.",
    )
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args()

    config = load_config(args.config)
    rag_cfg = config["rag"]
    db_path = state_db_path(config)
    state_db = StateDB(db_path)
    # A display tool never writes: refuse a queue database that does not carry this registry's identity.
    state_db.check_identity_read_only(config["registry"]["name"])

    # --watch mode: live monitor from a log file
    if args.watch is not None:
        watch_mode(args.watch, state_db, interval=2)
        state_db.close()
        return

    # --list-pending mode: print pending file paths, one per line (pipeable)
    if args.list_pending is not None:
        limit = args.list_pending if args.list_pending > 0 else 10**9
        for path in state_db.fetch_pending(limit=limit, owner=args.user):
            print(path)
        state_db.close()
        return

    # --- One-shot display: queue counts, Qdrant points, optional ignored listing ---
    print_status(
        state_db,
        qdrant_url=rag_cfg["qdrant_url"],
        collection_name=alias_name(config["registry"]["name"]),
        user=args.user,
        show_ignored=args.ignored,
    )

    state_db.close()


if __name__ == "__main__":
    main()
