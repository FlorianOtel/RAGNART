"""
Single-writer ingestion lock for every process that writes the RAG index.

Two locks, each one exclusive, each named in ragnart.yaml:

- `rag.ingest_lock` (the index lock, `--which index`, the default). Every writer of the index takes
  it: the intake worker and registry maintenance. The snapshot script takes it too.
- `rag.nas_ingest.lock` (the NAS-ingestion lock, `--which nas`). The NAS ingestion run takes it. It
  writes only its own state DB and submits to the registry, so it does not exclude the intake worker.

The snapshot takes both (index first, then NAS), so the restore triple is taken while neither writer runs.

Design points, in short:

- Contention fails fast. A second writer prints the current holder and exits
  with EXIT_LOCK_HELD (75, sysexits.h EX_TEMPFAIL: "temporary failure, retry
  later"). It never waits, the same way `git` fails on `index.lock`.
- The lock is `fcntl.lockf` (POSIX record lock). It is per process and it is
  released by the kernel when the process exits, so a crashed writer never
  leaves a stale lock behind.
- The lock file doubles as the holder record. The holder writes one line,
  `pid N on HOST, CMD, since ISO_TIME`, into the file after it has the lock.
  A contender reads that line but never truncates or rewrites the file.
- `run [--which index|nas] -- CMD` takes the named lock in a wrapper process and runs CMD as a child.
  The wrapper records its pid for that lock in ENV_HOLDERS, a JSON map from lock path to pid, so more
  than one lock can be held at once. The NAS run script holds the NAS lock, and the snapshot inside it
  takes the index lock and finds the NAS lock held by its ancestor. A child's `held` check and its
  acquire both look up that map. A child cannot take a lock again because POSIX record locks never
  conflict with the same process's own locks, and because the child is a different pid.
"""

from __future__ import annotations

import argparse
import errno
import fcntl
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from .config import load_config

# Exit code for "another writer holds the ingestion lock". 75 is sysexits.h
# EX_TEMPFAIL: a temporary failure that a retry may fix. It is deliberately
# different from rag_sync_nfs.py's EXIT_DELETION_REFUSED = 1, which is a
# permanent safety refusal.
EXIT_LOCK_HELD = 75

# Environment variable that `run` sets for its children. Its value is a JSON object that maps each lock
# file path the wrapper chain holds to the pid of the wrapper process that holds it. One variable covers
# every lock, so a child of a NAS run and a process nested under it both see the locks above them.
ENV_HOLDERS = "RAGNART_LOCK_HOLDERS"

# Longest command line that is written into the holder line. Longer command
# lines are cut so that the holder line stays readable in an error message.
MAX_CMD_CHARS = 160

# The holder line always starts with this pattern. The pid is the group.
_HOLDER_PID_RE = re.compile(r"^pid (\d+) on ")

# The open file descriptor of the lock this process holds, if any. It is kept
# in a module-level variable so that the lock stays for the whole process
# lifetime. The fd is an int, so nothing closes it automatically, but keeping
# it in a named variable makes the intent explicit.
_held_fd: int | None = None


def _required_lock_path(config: dict, keys: tuple[str, ...]) -> str:
    """
    Return the string at the nested config path `keys` (for example ('rag', 'ingest_lock')).

    The key is required. There is no fallback to a host-local path such as /tmp. A per-host
    fallback would give each host its own lock, and that would silently defeat the whole
    purpose of the lock.

    Raises ValueError if the key is missing or empty.
    """
    dotted = ".".join(keys)
    value = config
    try:
        for key in keys:
            value = value[key]
    except (KeyError, TypeError):
        # TypeError covers a config where a level (for example `rag`) is null or not a mapping.
        raise ValueError(f"ragnart.yaml is missing the '{dotted}' key.") from None
    if not value or not isinstance(value, str):
        raise ValueError(f"ragnart.yaml {dotted} must be a non-empty path string.")
    return value


def lock_path_from_config(config: dict) -> str:
    """
    Return the index-writer lock file path (`rag.ingest_lock`) from a loaded ragnart.yaml dict.

    This is the lock every writer of the index takes: the intake worker, registry maintenance and the
    snapshot. The NAS ingestion run takes its own lock instead (nas_ingest_lock_path_from_config).

    Raises ValueError if the key is missing or empty.
    """
    return _required_lock_path(config, ("rag", "ingest_lock"))


def nas_ingest_lock_path_from_config(config: dict) -> str:
    """
    Return the NAS ingestion run's lock file path (`rag.nas_ingest.lock`) from a loaded ragnart.yaml dict.

    The NAS ingestion run (utils/rag_sync_nfs.py) takes this lock, not rag.ingest_lock. It writes only its
    own state DB and submits to the registry, so it does not need to exclude the intake worker. The snapshot takes
    both locks, so the restore triple stays consistent.

    Raises ValueError if the key is missing or empty.
    """
    return _required_lock_path(config, ("rag", "nas_ingest", "lock"))


def lock_path_for(config: dict, which: str) -> str:
    """
    Return the lock file path of the named lock: "index" (rag.ingest_lock) or "nas" (rag.nas_ingest.lock).

    The command-line entry points take this name (`--which`), so a script can hold either lock.
    Raises ValueError for any other name.
    """
    if which == "index":
        return lock_path_from_config(config)
    if which == "nas":
        return nas_ingest_lock_path_from_config(config)
    raise ValueError(f"unknown lock {which!r}: use 'index' or 'nas'.")


def _holder_line() -> str:
    """
    Build the holder line for this process.

    Format: `pid {pid} on {host}, {cmd}, since {iso_time}`. The time is local
    time with seconds precision. Newlines are removed from the command line so
    that the holder stays on one line.
    """
    cmd = " ".join(sys.argv).replace("\n", " ")
    if len(cmd) > MAX_CMD_CHARS:
        cmd = cmd[: MAX_CMD_CHARS - 3] + "..."
    since = datetime.now().astimezone().replace(microsecond=0).isoformat()
    return f"pid {os.getpid()} on {socket.gethostname()}, {cmd}, since {since}"


def _read_holder_line(lock_path: str) -> str:
    """
    Read the holder line from the lock file. This is best-effort and never takes a lock.

    Returns an empty string if the file is missing, empty, or unreadable. The
    holder can be in the middle of rewriting the file, so an empty or partial
    read is possible. Callers must treat the result as advisory only.
    """
    try:
        with open(lock_path, encoding="utf-8", errors="replace") as handle:
            return handle.readline().strip()
    except OSError:
        return ""


def _read_holder_pid(lock_path: str) -> int | None:
    """Return the pid recorded in the holder line of the lock file, or None if there isn't one."""
    match = _HOLDER_PID_RE.match(_read_holder_line(lock_path))
    if match is None:
        return None
    return int(match.group(1))


def _try_acquire(lock_path: str) -> int | None:
    """
    One non-blocking attempt at the lock file. Returns its file descriptor, or None when another process holds it.

    The holder line is not written here (see _claim). On contention the descriptor is closed: this process does not
    hold the lock, and closing a descriptor releases only the POSIX locks this process holds on the file.
    """
    # O_RDWR | O_CREAT without O_TRUNC: a contender must not wipe the holder's
    # line. Truncation happens only after the lock is actually ours.
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        os.close(fd)
        # A held lock shows up as EAGAIN (BlockingIOError), and sometimes as
        # EACCES on NFS. Any other error is a real failure and is re-raised.
        if exc.errno not in (errno.EAGAIN, errno.EACCES):
            raise
        return None
    return fd


def _claim(fd: int) -> None:
    """Replace the old holder line with this process's, and flush it, once the lock is ours."""
    os.ftruncate(fd, 0)
    os.write(fd, (_holder_line() + "\n").encode("utf-8"))
    os.fsync(fd)


def exit_lock_held(lock_path: str) -> None:
    """Print the current holder of the lock to stderr and exit the process with EXIT_LOCK_HELD (75)."""
    holder = _read_holder_line(lock_path) or "(holder unknown)"
    print(
        f"ragnart: another writer holds the ingestion lock ({lock_path}): {holder}",
        file=sys.stderr,
    )
    sys.exit(EXIT_LOCK_HELD)


def acquire_or_exit(lock_path: str) -> int | None:
    """
    Take the ingestion lock, or exit the process with EXIT_LOCK_HELD on contention.

    Returns:
        The lock file descriptor on success. The process keeps the lock until it exits.
        None if this process is a child of the wrapper that already holds the
        lock (see `held_by_ancestor`). In that case no new lock is taken.

    On contention this prints the holder to stderr and calls sys.exit(EXIT_LOCK_HELD).
    """
    global _held_fd

    # A child of a `run` wrapper that already holds the lock must not try to
    # take it again. Its lock would conflict with the wrapper's lock, and the
    # child would be refused.
    if held_by_ancestor(lock_path):
        return None

    fd = _try_acquire(lock_path)
    if fd is None:
        exit_lock_held(lock_path)
    _claim(fd)
    _held_fd = fd
    return fd


def acquire_or_wait(lock_path: str, timeout_s: float, poll_s: float = 0.5) -> int | None:
    """
    Take the ingestion lock, waiting up to `timeout_s` seconds for its holder to release it, and polling every `poll_s`.

    Returns:
        The lock file descriptor on success, with the holder line written as acquire_or_exit writes it.
        None when an ancestor process holds the lock (as acquire_or_exit; no lock is taken), or when the timeout passed
        without the lock. The caller tells the two apart with held_by_ancestor. Unlike acquire_or_exit this never exits.
    """
    global _held_fd

    if held_by_ancestor(lock_path):
        return None
    deadline = time.monotonic() + max(0.0, timeout_s)
    while True:
        fd = _try_acquire(lock_path)
        if fd is not None:
            _claim(fd)
            _held_fd = fd
            return fd
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        time.sleep(min(poll_s, remaining))


def _pid_alive(pid: int) -> bool:
    """Return True if a process with this pid exists. Signal 0 checks existence without sending a signal."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # The process exists but belongs to another user, so it is still alive.
        return True
    return True


def _parent_pid_from_ps(pid: int) -> int | None:
    """
    Return the parent pid of `pid` by asking `ps`, or None if ps fails or prints nothing usable.

    `ps -o ppid= -p <pid>` prints only the parent pid, with no header line. It is the fallback for hosts
    without /proc, such as macOS. For a pid that no longer exists, ps exits non-zero and prints nothing,
    which gives None.
    """
    try:
        result = subprocess.run(
            ["ps", "-o", "ppid=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        # ps is missing, or it did not finish in time: the parent cannot be found.
        return None
    if result.returncode != 0:
        return None
    try:
        return int(result.stdout.strip())
    except ValueError:
        return None


def _parent_pid(pid: int) -> int | None:
    """
    Return the parent pid of `pid`, or None if it cannot be found.

    /proc is tried first: on Linux it is read directly, with no child process. Where /proc/<pid>/stat cannot
    be read (macOS has no /proc), `ps` is asked instead (_parent_pid_from_ps).

    /proc/<pid>/stat has the form `pid (comm) state ppid ...`. The comm field
    can contain spaces and parentheses, so the line is split after the LAST
    ')'. After that split, the first token is the state (field 3) and the
    second token is the ppid (field 4).
    """
    try:
        text = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
    except OSError:
        # No /proc entry for this pid: on macOS there is no /proc at all, so ask ps.
        return _parent_pid_from_ps(pid)
    after_comm = text.rsplit(")", 1)[1].split()
    try:
        return int(after_comm[1])
    except (IndexError, ValueError):
        return None


def _holders_from_env(environ) -> dict[str, int]:
    """
    Return the {lock path: holder pid} map that `run` passed down in ENV_HOLDERS.

    A missing, malformed or differently shaped value gives an empty map, so the caller takes the lock
    normally. The map is not trusted on its own: held_by_ancestor also checks the lock file and the
    process tree.
    """
    raw = environ.get(ENV_HOLDERS)
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except ValueError:
        return {}
    if not isinstance(parsed, dict):
        return {}
    return {path: pid for path, pid in parsed.items() if isinstance(path, str) and isinstance(pid, int)}


def held_by_ancestor(lock_path: str) -> bool:
    """
    Return True if this process is a descendant of the process that holds the lock.

    The check is deliberately strict. All of these must hold:
      1. The ENV_HOLDERS environment variable maps this lock path to an integer pid.
      2. The lock file's holder line records that same pid. An env var alone
         can be forged or inherited by accident, so the lock file is checked too.
      3. That pid is still alive.
      4. That pid is a real ancestor of this process, found by walking up the parent pids (_parent_pid).

    If any check fails, the env var is ignored and the caller must acquire the lock normally.
    The parent of each pid is read from /proc where it exists (Linux), and from `ps` where it does not
    (macOS), so the check works on both. A parent that cannot be found at all ends the walk as "not an ancestor".
    """
    holder_pid = _holders_from_env(os.environ).get(lock_path)
    if holder_pid is None:
        return False

    if _read_holder_pid(lock_path) != holder_pid:
        return False
    if not _pid_alive(holder_pid):
        return False

    # Walk up from this process. The walk stops at pid 1, or when a parent pid cannot be found by either method.
    current = os.getpid()
    while current > 1:
        parent = _parent_pid(current)
        if parent is None:
            return False
        if parent == holder_pid:
            return True
        current = parent
    return False


def _cmd_run(config_path: str | None, which: str, command: list[str]) -> int:
    """
    Take the lock in this wrapper, run `command` as a child, and return its exit code.

    The child is started with this wrapper's pid recorded for this lock in ENV_HOLDERS. The wrapper
    stays alive for the whole run, so it keeps holding the lock. This is why the
    child is not exec'd.

    SIGTERM and SIGINT are forwarded to the child, so `systemctl stop` and Ctrl-C
    reach the real work. The wrapper then waits for the child and returns its exit code.
    """
    lock_path = _lock_path_from_file(config_path, which)
    # None means an ancestor of this wrapper already holds this lock. Nothing new is taken, and the
    # ancestor's pid stays in ENV_HOLDERS for the child.
    took_lock = acquire_or_exit(lock_path) is not None

    holders = _holders_from_env(os.environ)
    if took_lock:
        holders[lock_path] = os.getpid()
    env = dict(os.environ)
    env[ENV_HOLDERS] = json.dumps(holders)

    # The child is kept in a list so that the signal handler can reach it
    # before Popen returns.
    child: list[subprocess.Popen] = []

    def forward(signum: int, _frame: object) -> None:
        """Pass the signal on to the child, if it has started."""
        if child:
            child[0].send_signal(signum)

    signal.signal(signal.SIGTERM, forward)
    signal.signal(signal.SIGINT, forward)

    proc = subprocess.Popen(command, env=env)
    child.append(proc)
    returncode = proc.wait()

    # A negative returncode means the child died from a signal. Use the shell
    # convention 128 + signal number so that the wrapper's own exit code says so.
    if returncode < 0:
        return 128 - returncode
    return returncode


def _lock_path_from_file(config_path: str | None, which: str) -> str:
    """
    Load the configuration and return the path of the named lock. Used by the command-line entry points only.

    config_path is the --config value, or None to fall back to RAGNART_CONFIG, then the per-host pointer ~/.ragnart/config-path;
    load_config() refuses only when none of the three resolves.
    """
    return lock_path_for(load_config(config_path), which)


def _build_parser():
    """Build the argument parser for `python -m ragnart.lock`."""
    parser = argparse.ArgumentParser(
        prog="python -m ragnart.lock",
        description="Ingestion lock helpers: run a command under the lock, or test whether this process is covered by it.",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to ragnart.yaml (default: $RAGNART_CONFIG, then ~/.ragnart/config-path; no other default).",
    )
    sub = parser.add_subparsers(dest="subcommand", required=True)

    run_parser = sub.add_parser(
        "run",
        help="Hold the lock while running a command. Usage: run -- CMD [ARGS...]",
    )
    run_parser.add_argument(
        "--which",
        choices=("index", "nas"),
        default="index",
        help="Which lock to hold: index (rag.ingest_lock, the default) or nas (rag.nas_ingest.lock).",
    )
    run_parser.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="The command to run. Put `--` before it.",
    )

    held_parser = sub.add_parser(
        "held",
        help="Exit 0 if this process runs under a lock holder that is its ancestor, 1 otherwise.",
    )
    held_parser.add_argument(
        "--which",
        choices=("index", "nas"),
        default="index",
        help="Which lock to check: index (rag.ingest_lock, the default) or nas (rag.nas_ingest.lock).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point for `python -m ragnart.lock`."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.subcommand == "held":
        lock_path = _lock_path_from_file(args.config, args.which)
        return 0 if held_by_ancestor(lock_path) else 1

    # `run`: argparse.REMAINDER keeps a leading `--`, so strip it here.
    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("run needs a command after `--`.")
    return _cmd_run(args.config, args.which, command)


if __name__ == "__main__":
    sys.exit(main())
