"""
Command-line interface for RAGNART.

Run it from the repository checkout as `python -m ragnart <command>`. Once the
package is installed, `ragnart <command>` runs the same code (pyproject.toml
[project.scripts]).

There are two kinds of command, and they must not be confused.

- Read-only commands: check-ignore, where, collateral show, collateral check, search, registries, ls-files (and
  ls-files --links) and status when they are run outside a notebook. None of them writes to the queue database, to Qdrant or to the NAS. The queue is opened through a `mode=ro`
  URI (StateDB(read_only=True)), and the NAS is only listed and read for its metadata. search and registries call a
  registry's search API with GET requests only; they read the client card (ragnart/client_card.py), never ragnart.yaml.
- Notebook commands: init, add, commit and collateral confirm. They write. init creates a notebook folder and publishes its record to
  the registry. add copies files into a notebook's resources/ folder and records their labels and provenance. commit
  submits the notebook's managed files to the registry and records each outcome in the notebook's index. Their folder
  logic lives in ragnart/notebook.py, and the registry is reached through RegistryClient (ragnart/endpoint_client.py).

ls-files and status look at the notebook they are run in when the working directory is inside one (design
docs/RAGNART-design.md §7.3). The plain command then lists the notebook's files and their outcomes. Outside a
notebook, and with the options that ask about the queue or the NAS, they behave as before.

Commands, each named after the git command it mirrors:
  check-ignore  explain which .ragignore rule excludes each path   (git check-ignore)   read-only
  ls-files      list indexed, ignored, untracked or queued files   (git ls-files)       read-only
  status        queue counts and Qdrant point counts               (git status)         read-only
  init <name>   create a notebook folder in --dir and publish it   (git init)           writes
  add <path>    copy files or folders into the notebook            (git add)            writes
  commit        submit the notebook's files to the registry       (git commit)         writes
  promote <drafts/file>  make a draft into collateral/ and commit it  (no git analogue)  writes
  where         name the notebook the working directory is in      (no git analogue)    read-only
  collateral show  print the notebook's collateral and whether each item is fresh
                                                                   (no git analogue)    read-only
  collateral confirm  reset one committed collateral item to fresh after its resources changed
                                                                   (no git analogue)    writes
  collateral check  check the collateral's links (every label a link to its target)
                                                                   (no git analogue)    read-only
  ls-files --links  print each resource's label, path and origin  (no git analogue)    read-only
  search        ask the registries named with @ (client card)      (no git analogue)    read-only
  registries    check each registry on the client card, live      (no git analogue)    read-only
  mv <src> <dst>  move a notebook file, or the notebook folder, and commit  (git mv)   writes
  rm <path>     stop indexing a notebook file or folder (.ragignore)  (git rm, no delete) writes
  drop <path>  move an inbox item or resource to .ragnart/dropped/, commit a resource  (no git analogue)  writes
  gc            remove expired inbox and dropped items, at each commit too  (no git analogue)  writes
  capture <url>  fetch a page into the notebook's inbox/, no commit    (no git analogue)    writes
  note <file|->  save the operator's own note into resources/ and commit it  (no git analogue)  writes
  fsck          report what disagrees: files, index, counter, registry record (git fsck) read-only

Exit codes follow git's conventions:
  0    success. For check-ignore: at least one path matched a rule. For search and registries: every named registry
       answered (for search, a registry with no good hits still answered).
  1    check-ignore only: no path matched a rule. For the notebook commands: a refusal, a file refused or failed by
       the registry, a collateral file refused by the format check, or a notebook command that could not run (for
       example, not inside a notebook). For collateral check: a finding in a file, or a refused argument. For collateral
       confirm: a refusal (the file is not committed with its current content, or an unknown label or path). For
       search: a refusal (no @ word, an unknown registry, an empty query).
  3    search and registries only: some named registry did not answer (unreachable, secret refused, or an error,
       including a response missing a field the client needs). The other registries' blocks are still printed.
  75   a notebook command found another commit holding the notebook's lock (EXIT_LOCK_HELD, ragnart/lock.py). Also
       collateral confirm, mv, drop, gc, capture and note, which take the same lock.
  128  fatal error: unreadable config, path outside every root, unopenable database, or an unusable client card.
  2    usage error, reported by argparse. Git uses 129 here; this CLI does not.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from . import capability_resolve, migrate_origins, notebook, search_client, session_stage
from .catalogue import CONNECTOR_FILESYSTEM, CatalogueError, single_source_id
from .capture import CaptureError
from .client_card import (
    ClientCardError,
    ClientSubmission,
    load_client_card,
    load_client_submission,
    read_secret,
    resolve_client_card_path,
)
from .collection import alias_name
from .config import (
    CONFIG_POINTER_PATH,
    RAGNART_CONFIG_ENV,
    ConfigError,
    external_origin_schemes,
    load_config,
    resolve_config_path,
    store_db_path,
    state_db_path,
)
from .connector_decl import submitted_connector_for_key
from .endpoint_client import RegistryClient, RegistryError
from .identity import RegistryIdentityError
from .notebook import URI_PATTERN, _file_type, composite_uri_problem
from .projects import parse_project_toml
from .ragignore import RagIgnoreMatcher, Verdict, global_ragignore_path
from .store import StoreDB
from .scanner import (
    PROJECT_MARKER_FILENAME,
    RAGNART_DIRNAME,
    filesystem_path_refusal,
    include_extensions_from_config,
    is_includable,
    nfs_roots_from_config,
)
from .schema import FIELD_ORIGIN_AT, FIELD_ORIGIN_TITLE, FILE_TYPES
from .url_fetch import (
    FetchTransientError,
    ItemAccessDenied,
    ItemGone,
    ItemTooLarge,
    check_fetched,
    claim_connector_type,
    declared_connector_for_uri,
    fetcher_for_uri,
    is_shortcut_target,
    last_path_segment,
)
from .state import StateDB
from .status import print_status

EXIT_OK = 0
EXIT_NO_MATCH = 1
EXIT_FATAL = 128

# The exit code of a notebook command that was refused, or whose files were refused or failed by the registry. check-ignore
# also uses 1, for "no path matched", which has a different meaning there.
EXIT_NOTEBOOK_REFUSED = 1

# The exit code of search and registries when some named registry did not answer (unreachable, refused, or an error).
EXIT_SOME_UNANSWERED = 3

# The exit code of an add or remove outside a notebook when the fetch failed in a way a later run may fix (a transport
# error, a timeout, HTTP 429 or a 5xx answer). It is EX_TEMPFAIL (75), the code the lock uses for "try again".
EXIT_TRANSIENT = 75


class FatalError(Exception):
    """A failure that makes a command stop with git's fatal exit code (128)."""


# ---------------------------------------------------------------------------
# Config, database and root helpers
# ---------------------------------------------------------------------------

def open_queue_read_only(config: dict, registry_name: str) -> StateDB:
    """
    Open the queue database read-only, and refuse it unless it belongs to registry_name.

    A missing or unreadable file is fatal (FatalError). The file is never created here, unlike a normal
    StateDB open. An identity mismatch is NOT turned into FatalError: RegistryIdentityError propagates,
    so a service start does not tolerate it either. Every read-only caller goes through this check.
    """
    path = state_db_path(config)
    try:
        db = StateDB(path, read_only=True)
    except sqlite3.Error as exc:
        raise FatalError(f"cannot open queue database read-only: {path}: {exc}") from exc
    try:
        db.check_identity_read_only(registry_name)
    except BaseException:
        # Do not leak the read-only connection when the store is refused.
        db.close()
        raise
    return db


def open_store_read_only(config: dict, registry_name: str) -> StoreDB:
    """
    Open the store read-only, and refuse it unless it belongs to registry_name.

    A missing or unreadable file is fatal (FatalError). The file is never created here, unlike a normal
    StoreDB open. An identity mismatch propagates as RegistryIdentityError, as for the queue database.
    """
    path = store_db_path(config)
    try:
        db = StoreDB(path, read_only=True)
    except sqlite3.Error as exc:
        raise FatalError(f"cannot open store read-only: {path}: {exc}") from exc
    try:
        db.check_identity_read_only(registry_name)
    except BaseException:
        # Do not leak the read-only connection when the store is refused.
        db.close()
        raise
    return db


def open_store(config: dict) -> StoreDB:
    """
    Open the store for writing. Creates the file and applies pending migrations.

    Used by the sync and the migration tools. No read-only command calls it.
    """
    return StoreDB(store_db_path(config))


def build_matchers(config: dict) -> dict[str, RagIgnoreMatcher]:
    """
    Return one RagIgnoreMatcher per configured root, keyed by the normalised root path.

    Insertion order is the config order (see configured_roots).
    """
    matchers: dict[str, RagIgnoreMatcher] = {}
    for normalised in configured_roots(config):
        try:
            matchers[normalised] = RagIgnoreMatcher(normalised, global_ragignore_path(config))
        except OSError as exc:
            # The global file (rag.global_ragignore) is read eagerly; a missing file is fatal.
            raise FatalError(f"cannot read ignore rules for {normalised}: {exc}") from exc
    return matchers


def configured_roots(config: dict) -> list[str]:
    """
    Return the normalised NFS root paths from the config, in config order, without duplicates.

    Roots and owners come from nfs_roots_from_config, the same helper scan_nfs_roots uses.
    """
    roots: list[str] = []
    for root, _owner in nfs_roots_from_config(config):
        normalised = os.path.normpath(root)
        if normalised not in roots:
            roots.append(normalised)
    return roots


def containing_root(path: str, roots: list[str]) -> str | None:
    """
    Return the configured root that is `path` or contains it, or None if there is none.

    `path` must be absolute and normalised. When several roots contain it, the longest
    one wins, because it is the most specific.
    """
    containing = [r for r in roots if path == r or path.startswith(r + os.sep)]
    return max(containing, key=len) if containing else None


def logical_cwd() -> str:
    """
    Return the working directory as the shell spells it, following the `pwd -L` rule.

    os.getcwd() always returns the physical path, with symlinks resolved. When the
    operator entered the directory through a symlink, the shell keeps the logical
    spelling in $PWD. That spelling is used only when it is absolute and really is the
    current directory (same inode as "."). A stale or missing $PWD falls back to
    os.getcwd().
    """
    pwd = os.environ.get("PWD")
    if pwd and os.path.isabs(pwd):
        try:
            if os.path.samefile(pwd, "."):
                return pwd
        except OSError:
            # $PWD names a path that cannot be stat'ed; it is not trusted.
            pass
    return os.getcwd()


def resolve_path(given: str, roots: list[str]) -> str:
    """
    Return `given` as the NAS walk spells it, under the configured root's own spelling.

    A relative path is joined with the logical working directory (see logical_cwd), not
    the physical one, so `cd` through a symlink into a root keeps the root's logical
    spelling. The result is normalised lexically with os.path.normpath, not with
    os.path.realpath. This is deliberate: `..` is resolved against the logical path,
    as the shell does, so `L/..` means the parent of the symlink L, not the parent of
    its target. An absolute path is only normalised, so it is returned unchanged.

    When the result lies under a root it is returned as it is. When it does not, the
    path is resolved with os.path.realpath and mapped back onto the root's configured
    spelling. A path that is outside every root after both tries is fatal.
    """
    if os.path.isabs(given):
        absolute = os.path.normpath(given)
    else:
        absolute = os.path.normpath(os.path.join(logical_cwd(), given))
    if containing_root(absolute, roots) is not None:
        return absolute

    real = os.path.realpath(given)
    # Among the roots that contain the resolved path, the most specific one is used.
    # Each root is compared in its own resolved form, because the root may be a symlink.
    best: tuple[str, str] | None = None  # (configured root, its resolved form)
    for root in roots:
        real_root = os.path.realpath(root)
        if real == real_root or real.startswith(real_root + os.sep):
            if best is None or len(real_root) > len(best[1]):
                best = (root, real_root)
    if best is None:
        raise FatalError(f"{given}: is outside every configured root")
    root, real_root = best
    return root + real[len(real_root):]


def root_for(absolute: str, roots: list[str]) -> str:
    """
    Return the configured root that contains `absolute`.

    `absolute` must be absolute and normalised, as resolve_path returns it. A path that
    is itself a root is refused, since it is not a path inside one.
    """
    if absolute in roots:
        raise FatalError(f"{absolute}: is a configured root, not a path inside one")
    root = containing_root(absolute, roots)
    if root is None:
        raise FatalError(f"{absolute}: is outside every configured root")
    return root


def _walk_files(
    start: str,
    matcher: RagIgnoreMatcher,
    descend_excluded: bool,
    visited_real_dirs: set[str],
) -> Iterator[str]:
    """
    Yield every file path under the directory `start`, in os.walk order.

    Directories are pruned as walk_includable describes. `visited_real_dirs` is shared
    by the caller, so a real directory is walked only once across all targets.
    """
    for dirpath, dirnames, filenames in os.walk(start, topdown=True, followlinks=True):
        # Directory dedupe: a real directory reached twice is walked once.
        real_dirpath = os.path.realpath(dirpath)
        if real_dirpath in visited_real_dirs:
            dirnames.clear()
            continue
        visited_real_dirs.add(real_dirpath)

        if not descend_excluded:
            dirnames[:] = [
                d for d in dirnames if not matcher.is_dir_excluded(dirpath, d)
            ]

        for filename in filenames:
            yield os.path.join(dirpath, filename)


def walk_includable(
    matchers: dict[str, RagIgnoreMatcher],
    include_exts: frozenset[str],
    descend_excluded: bool,
    targets: list[str] | None = None,
) -> Iterator[tuple[str, Verdict]]:
    """
    Yield (path, verdict) for every includable file under the configured roots, or under `targets`.

    `targets` are walked paths as resolve_path returns them: a root, a directory under
    one, or a file. Each target is walked with the matcher of the root that contains it.
    The matcher reads every .ragignore from that root down to the target, and it treats
    an excluded ancestor as deciding every path below it, so a subtree walk gives the
    same verdicts as a full walk. When `targets` is None, every configured root is walked.

    The walk is read-only and mirrors scan_nfs_roots: it follows symlinks, skips a
    real directory or file it has already seen, and warns about roots that are not
    directories. Unlike the scanner it does not write anything.

    When `descend_excluded` is False, excluded directories are pruned, so their files
    are not yielded. When True, the walk goes into them, and each file's verdict then
    names the rule that excludes it. Files under an excluded directory come back with
    ignored=True.
    """
    roots = list(matchers)
    if targets is None:
        scopes = [(root, root) for root in roots]
    else:
        scopes = [(containing_root(target, roots), target) for target in targets]

    visited_real_dirs: set[str] = set()
    visited_real_files: set[str] = set()
    # Targets can overlap, for example "." and "sub". Each path is yielded once.
    emitted: set[str] = set()

    for root, start in scopes:
        if not os.path.isdir(root):
            print(f"ragnart: warning: NFS root not accessible, skipping: {root}", file=sys.stderr)
            continue
        matcher = matchers[root]

        if os.path.isfile(start):
            candidates = [start]
        else:
            # A missing target yields nothing, as git ls-files does for a pathspec that matches nothing.
            candidates = _walk_files(start, matcher, descend_excluded, visited_real_dirs)

        for filepath in candidates:
            if filepath in emitted or not is_includable(filepath, include_exts):
                continue
            verdict = matcher.explain(filepath)
            # As in the scanner, only admitted files take part in the file dedupe.
            # An excluded file is yielded without being recorded, so a later
            # admitted path to the same real file is not lost.
            if not verdict.ignored:
                real_filepath = os.path.realpath(filepath)
                if real_filepath in visited_real_files:
                    continue
                visited_real_files.add(real_filepath)
            emitted.add(filepath)
            yield filepath, verdict


def in_scope(file_path: str, targets: list[str] | None) -> bool:
    """
    True if a queue row's path is one of `targets`, or lies under a target directory.

    With no targets every row is in scope. The comparison is exact on the path or on
    the path plus a separator, so "notes.txt" does not match "notes.txt.bak".
    """
    if targets is None:
        return True
    return any(file_path == t or file_path.startswith(t + os.sep) for t in targets)


# ---------------------------------------------------------------------------
# Notebook helpers: the registry client, the notebook the working directory is in, and the printed outcomes
# ---------------------------------------------------------------------------

def build_registry_client(config: dict) -> RegistryClient:
    """
    Make the RegistryClient the notebook commands use: the filesystem source's client, built as
    utils/rag_sync_nfs.py builds it.

    The registry URL is rag.nas_ingest.registry_url and the secret is rag.nas_ingest.secrets.<filesystem source id>.
    The client is named 'ragnart-cli' in the registry's log. utils/rag_sync_nfs.py cannot be imported here: it
    changes sys.path and configures logging when it is loaded. So the few lines are repeated, and they read the
    same config keys.

    Raises:
        FatalError: the config lacks the registry URL or the filesystem source's secret path, or the secret file
            cannot be read.
    """
    block = (config.get("rag") or {}).get("nas_ingest")
    if not isinstance(block, dict):
        raise FatalError("ragnart.yaml is missing the 'rag.nas_ingest' block")
    registry_url = block.get("registry_url")
    if not isinstance(registry_url, str) or not registry_url:
        raise FatalError("ragnart.yaml rag.nas_ingest.registry_url must be a non-empty URL string")
    # The filesystem source's id comes from the catalogue, not from a constant. The secret is keyed by that id.
    try:
        filesystem_id = single_source_id(config["sources"], CONNECTOR_FILESYSTEM)
    except CatalogueError as exc:
        raise FatalError(f"ragnart.yaml sources: {exc}") from exc
    secret_path = (block.get("secrets") or {}).get(filesystem_id)
    if not secret_path:
        raise FatalError(f"ragnart.yaml rag.nas_ingest.secrets has no path for source '{filesystem_id}'")
    try:
        return RegistryClient(registry_url, secret_path, source_id=filesystem_id, agent="ragnart-cli")
    except (OSError, ValueError) as exc:
        raise FatalError(f"cannot build the registry client: {exc}") from exc


def _notebook_here() -> Path:
    """
    Return the notebook the working directory is in, or raise NotebookError when it is not in one.

    The directory is the logical one the shell reports (see logical_cwd), so a notebook reached through a symlink is
    found under the operator's own spelling.
    """
    root = notebook.find_project_root(Path(logical_cwd()))
    if root is None:
        raise notebook.NotebookError(
            "not inside a ragnart project: run this in a notebook folder, "
            "or `ragnart init <name> --dir <dir>` makes one"
        )
    return root


def _notebook_at_cwd() -> Path | None:
    """Return the notebook the working directory is in, or None when it is not inside one. Never raises."""
    return notebook.find_project_root(Path(logical_cwd()))


def _print_outcome_row(row: dict) -> None:
    """
    Print one file as '<label>  <outcome>  <path>  [reason]'. A file with no label shows '-'.

    The same line format is used by add, commit and the project view, so the operator reads one shape everywhere.
    """
    label = row.get("label") or "-"
    outcome = "indexed (empty: no text was extracted)" if row.get("empty") else row["outcome"]
    line = f"{label}  {outcome}  {row['path']}"
    if row.get("reason"):
        line += f"  [{row['reason']}]"
    print(line)


def _print_format_refusal(refusal: dict) -> None:
    """
    Print one collateral file the format check refused: its row '<label or ->  format refused  <path>', then one
    indented line per finding (D69). The same shape is printed by commit and by `collateral check`.
    """
    print(f"{refusal['label'] or '-'}  format refused  {refusal['path']}")
    for finding in refusal["findings"]:
        print(f"  {notebook.finding_text(finding)}")


def _print_commit_result(result: dict) -> bool:
    """
    Print a commit's result: one line per file it submitted, the collateral files the format check refused, the
    deletions, and a summary.

    Returns True when the commit did not complete cleanly: a file was refused, failed or format-refused, a registry item
    could not be deleted, a cached or non-cached origin is missing (its last copy is kept, D100), or the deletion phase
    was skipped (its reason is printed). Changed-while-read files are not a failure: the next commit submits them. A stale
    origin (a fetch that failed for now) is printed and counted, but is not a failure: the next --refresh retries it.
    """
    for row in result["files"]:
        _print_outcome_row(row)
    for refusal in result["format_refused"]:
        _print_format_refusal(refusal)
    for rel in result["deleted"]:
        print(f"-  removed  {rel}")
    for failure in result["delete_failed"]:
        print(f"-  delete failed  {failure['path']}  [{failure['error']}]")
    for rel in result["skipped"]:
        print(f"-  skipped  {rel}  [changed while it was read; the next commit submits it]")
    if result["deletion_skipped"]:
        print(f"-  deletion skipped  [{result['deletion_skipped']}]")
    for warning in result.get("warnings", []):
        print(f"ragnart: warning: {warning}", file=sys.stderr)
    counts = result["counts"]
    # The origin counts (missing, stale) are named only when a commit has one, so the line of a commit without one is the
    # same as before.
    origin_counts = "".join(
        f", {state} {counts[state]}" for state in ("missing", "stale") if counts.get(state)
    )
    print(
        f"commit {result['name']}: indexed {counts['indexed']}, refused {counts['refused']}, "
        f"failed {counts['failed']}, pending {counts['pending']}, unchanged {counts['unchanged']}, "
        f"deleted {counts['deleted']}, format refused {counts['format_refused']}{origin_counts}"
    )
    return bool(
        counts["refused"] or counts["failed"] or counts["delete_failed"] or counts["format_refused"]
        or counts.get("missing") or result["deletion_skipped"]
    )


# The project view's outcomes, in the fixed order of the count line: (the outcome project_status emits, the word shown).
_STATUS_OUTCOME_LABELS = (
    ("indexed", "indexed"),
    ("refused", "refused"),
    ("failed", "failed"),
    ("pending", "pending"),
    ("not indexed (not committed)", "not committed"),
    ("not indexed (draft)", "draft"),
    ("removed, pending commit", "removed pending commit"),
)


def _status_counts_line(name: str, rows: list[dict]) -> str:
    """
    The one count line of the status view: 'status <name>: indexed N, refused N, ...', every outcome in the fixed order
    of _STATUS_OUTCOME_LABELS, a zero count included.
    """
    counts = [f"{word} {sum(1 for row in rows if row['outcome'] == outcome)}" for outcome, word in _STATUS_OUTCOME_LABELS]
    # D100: the origin states follow the fixed counts, and only when non-zero, so a notebook with none reads as before.
    for state in ("missing", "stale"):
        number = sum(1 for row in rows if row["outcome"] == state)
        if number:
            counts.append(f"{state} {number}")
    return f"status {name}: " + ", ".join(counts)


def _print_project_view(root: Path, header: bool) -> int:
    """
    Print the notebook's files, one line each, and any managed folder that could not be read.

    With `header` (status, as git status), the view is shortened: the first line names the notebook, the rows that are
    'indexed' are not printed, and one count line closes it; a notebook with no files says so. Provenance left with no
    file (see project_status) is named on a line of its own after the count line. An indexed row with no chunks is printed
    too, as 'indexed (empty: no text was extracted)'. Without `header` (ls-files, as git
    ls-files), every file is printed and no count line is.
    """
    view = notebook.project_status(root)
    if header:
        print(f"ragnart project {view['name']} at {view['path']}")
        if not view["files"]:
            print("no files in resources/ or collateral/")
        else:
            for row in view["files"]:
                if row["outcome"] != "indexed" or row.get("empty"):
                    _print_outcome_row(row)
        if view["inbox"]:
            print(f"inbox: {view['inbox']} item(s)")
        if view["files"]:
            print(_status_counts_line(view["name"], view["files"]))
        if view["orphan_provenance_detail"]:
            parts = [f"{entry['label']} ({entry['hint']})" for entry in view["orphan_provenance_detail"]]
            print("provenance without a file: " + ", ".join(parts))
    else:
        for row in view["files"]:
            _print_outcome_row(row)
    for error in view["errors"]:
        print(f"ragnart: warning: {error}", file=sys.stderr)
    return EXIT_OK


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_check_ignore(args: argparse.Namespace) -> int:
    """Explain, for each path, the rule that excludes it (git check-ignore)."""
    # Git's checks come first: it refuses these before looking at any path.
    if not args.paths:
        raise FatalError("no path specified")
    if args.non_matching and not args.verbose:
        raise FatalError("--non-matching is only valid with --verbose")

    config = load_config(args.config)
    matchers = build_matchers(config)
    roots = list(matchers)

    # Resolve every path before printing anything. A fatal error on any path then
    # leaves stdout empty, as git does.
    decisions: list[tuple[str, Verdict]] = []
    for given in args.paths:
        # The same resolver as ls-files, so a symlinked spelling such as ~/projects resolves too.
        absolute = resolve_path(given, roots)
        root = root_for(absolute, roots)
        # A directory is checked as a directory, so a `dir/` rule matches it.
        verdict = matchers[root].explain(absolute, is_dir=os.path.isdir(absolute))
        decisions.append((given, verdict))

    # Git's exit status is 0 when at least one path matched a rule. For -v this
    # includes a matched negation (`!pattern`), which is not an exclusion.
    any_match = False
    for given, verdict in decisions:
        if args.verbose:
            if verdict.source_file is not None:
                any_match = True
                print(f"{verdict.source_file}:{verdict.lineno}:{verdict.pattern}\t{given}")
            elif args.non_matching:
                # Git's marker for a path that no rule mentions.
                print(f"::\t{given}")
        elif verdict.ignored:
            any_match = True
            print(given)

    return EXIT_OK if any_match else EXIT_NO_MATCH


def cmd_origin(args: argparse.Namespace) -> int:
    """
    Add, remove or promote an origin of a resource of the notebook the working directory is in (the origin verb, D97).

    Exactly one of --add URI, --remove URI and --primary URI. A bare --primary goes with --add and makes the added origin
    the primary one. --title and --accessed-at go only with --add. The added URI is checked as an add --origin is, against
    the registry's external_origins.schemes. The notebook's provenance file is the only thing written, under the commit
    lock; nothing is copied and no commit runs. Usage errors exit 2; a refusal exits 1 (NotebookError, printed by main).
    """
    promote = args.primary if isinstance(args.primary, str) else None
    add_as_primary = args.primary is True
    if add_as_primary and args.add is None:
        return _usage_error("--primary with no URI goes with --add; give --primary URI to make an origin primary")
    if len([value for value in (args.add, args.remove, promote, args.update) if value is not None]) != 1:
        return _usage_error("give exactly one of --add URI, --remove URI, --primary URI or --update URI")
    if args.add is None and args.update is None and (
        args.title is not None or args.accessed_at is not None or args.parent is not None
    ):
        return _usage_error("--title, --parent and --accessed-at go only with --add or --update")
    accessed_at = None
    if args.accessed_at is not None:
        accessed_at = _origin_time(args.accessed_at)
        if accessed_at is None:
            return _usage_error(f"--accessed-at {args.accessed_at!r} is not an ISO-8601 time with a UTC offset")
    root = _notebook_here()
    config = load_config(args.config)
    result = notebook.change_origin(
        root, args.label,
        add=args.add, remove=args.remove, primary=promote, add_as_primary=add_as_primary,
        title=args.title, accessed_at=accessed_at, parent=args.parent, update=args.update,
        allowed_schemes=external_origin_schemes(config),
    )
    print(f"{result['outcome']}: {result['label']} {result['uri']}")
    return EXIT_OK


def _print_migration(summary: dict) -> None:
    """Print a migrate-origins run: one line per rewritten origin (or per one that would be), each collision and error, and a count line."""
    verb = "changed" if summary["apply"] else "would change"
    for record in summary["changed"]:
        print(f"{verb}: {record['notebook']} {record['label']}  {record['old']} -> {record['new']}")
    for record in summary["merged"]:
        print(f"merged: {record['notebook']} {record['label']}  {record['old']} -> {record['new']}  "
              "(one origin kept, the other old origins removed)")
    for record in summary["collisions"]:
        where = f"{record['notebook']} {record['label']}" if record["notebook"] else "the map"
        reason = record.get("reason") or f"{record['new']} is already an origin of this copy"
        print(f"collision: {where}  {record['old']} -> {record['new']}  ({reason}); skipped")
    for locked in summary["locked"]:
        print(f"locked: {locked} is being committed; skipped")
    for error in summary["errors"]:
        print(f"error: {error}")
    print(
        f"notebooks: {summary['notebooks']}, origins {'changed' if summary['apply'] else 'to change'}: "
        f"{len(summary['changed'])}, merged: {len(summary['merged'])}, collisions: {len(summary['collisions'])}, "
        f"locked: {len(summary['locked'])}, "
        f"errors: {len(summary['errors'])}"
    )
    if not summary["apply"]:
        print("(dry-run: nothing written. Re-run with --apply to rewrite the provenance files.)")


def cmd_migrate_origins(args: argparse.Namespace) -> int:
    """
    Rewrite the external origins of this host's notebooks from the old form to the <connector>+<url> form (LF-8, D97),
    as the map (TSV, old<TAB>new) gives them. Dry-run unless --apply. Only provenance files are written, each notebook
    under its commit lock; nothing is copied and no commit runs.

    The notebooks are the ones under this host's crawl roots and the ones the registries of the client card list on
    this host. A host with no client card lists the crawl roots only, and a note says so. Exit 1 when any collision, a
    locked notebook or an unreadable provenance file was found (the run still went on for the rest); 0 otherwise.
    """
    try:
        pairs = migrate_origins.read_origin_map(args.map)
    except migrate_origins.MigrateError as exc:
        raise FatalError(str(exc)) from exc
    config = load_config(args.config)
    notes: list[str] = []
    try:
        card = load_client_card()
    except ClientCardError as exc:
        card = {}
        notes.append(f"no client card, so the registries' notebooks are not listed: {exc}")
    notebooks, registry_notes = migrate_origins.host_notebooks(config, card)
    notes.extend(registry_notes)
    for note in notes:
        print(f"note: {note}")
    summary = migrate_origins.migrate(notebooks, pairs, apply=args.apply)
    _print_migration(summary)
    clean = not (summary["collisions"] or summary["locked"] or summary["errors"])
    return EXIT_OK if clean else EXIT_NOTEBOOK_REFUSED


def cmd_ls_files(args: argparse.Namespace) -> int:
    """
    List files, as git ls-files does. The default lists the indexed files.

    Inside a notebook, the plain command (no mode flag, no path) lists the notebook's own files with their labels and
    outcomes (the project view). Any flag or path keeps the NAS behaviour below.

    --links (D69, D78, D97) lists each resource of the notebook as label, path and openable URL (the primary origin
    with its connector prefix removed; empty otherwise), tab separated, in label order. --json with --links prints one
    JSON object per line instead: label, path, uri (the primary origin's identity), url, and origins. It is
    notebook-only and config-free: outside a notebook it is refused (exit 1).
    """
    if args.json and not args.links:
        raise FatalError("--json goes only with --links")
    if args.links:
        if args.paths:
            raise FatalError("--links lists the notebook's resources and takes no path")
        for row in notebook.ls_links(_notebook_here(), as_json=args.json):
            if args.json:
                print(json.dumps(row, ensure_ascii=False))
            else:
                print(f"{row['label']}\t{row['path']}\t{row['url']}")
        return EXIT_OK

    plain = not (args.ignored or args.others or args.stage or args.paths)
    if plain:
        notebook_root = _notebook_at_cwd()
        if notebook_root is not None:
            return _print_project_view(notebook_root, header=False)
    if args.others and not (args.ignored or args.stage or args.paths):
        notebook_root = _notebook_at_cwd()
        if notebook_root is not None:
            # Inside a notebook, --others is the inbox: name, origin (empty when none) and the date gc removes it.
            for row in notebook.inbox_rows(notebook_root):
                print(f"{row['name']}\t{row['origin']}\t{row['expires']}")
            return EXIT_OK

    config = load_config(args.config)
    roots = configured_roots(config)

    # Resolve every path before reading anything, so a path outside every root is
    # fatal with nothing printed, as in check-ignore. No paths means no limit.
    targets: list[str] | None = None
    if args.paths:
        targets = [resolve_path(given, roots) for given in args.paths]

    if args.ignored or args.others:
        # These two walk the NAS, so they need the rules and the inclusion whitelist.
        matchers = build_matchers(config)
        include_exts = include_extensions_from_config(config)

    if args.ignored:
        # Includable on-disk files that a .ragignore rule excludes. The walk goes
        # into excluded directories, so their files are listed too.
        for path in sorted(
            p for p, v in walk_includable(matchers, include_exts, True, targets) if v.ignored
        ):
            print(path)
        return EXIT_OK

    db = open_queue_read_only(config, config["registry"]["name"])
    try:
        if args.others:
            # Includable, not excluded, on disk, and absent from the queue entirely.
            # Pruning excluded directories is safe, because nothing under them is
            # wanted here.
            queued = {row["file_path"] for row in db.list_rows()}
            for path in sorted(
                p for p, v in walk_includable(matchers, include_exts, False, targets)
                if not v.ignored and p not in queued
            ):
                print(path)
        elif args.stage:
            # Every queue row, with its status: the analogue of the index state.
            for row in db.list_rows():
                if in_scope(row["file_path"], targets):
                    print(f"{row['status']}\t{row['file_path']}")
        else:
            # The default: indexed files, which are the completed queue rows.
            for row in db.list_rows(status="completed"):
                if in_scope(row["file_path"], targets):
                    print(row["file_path"])
    finally:
        db.close()
    return EXIT_OK


def _warn_if_session_notebook_unclear() -> None:
    """
    Print one stderr line when the session's state names a notebook other than the one this folder is in.

    The folder is the logical working directory. Both sides are compared by their real paths, so two spellings of one
    folder agree. Advisory only: the caller's output and exit code do not depend on it. Nothing is printed when the
    session state names no notebook, or when this folder's notebook cannot be read (the command reports that itself).
    """
    stated = session_stage.notebook_path_from_state()
    if stated is None:
        return
    try:
        found = notebook.where(Path(logical_cwd()))
    except notebook.NotebookError:
        return
    here = found["path"] if found is not None else None
    if here is not None and os.path.realpath(stated) == os.path.realpath(here):
        return
    where_text = here if here is not None else "outside any notebook"
    print(f"ragnart: notebook unclear: session state says {stated}, this folder is {where_text}", file=sys.stderr)


def cmd_status(args: argparse.Namespace) -> int:
    """
    Show queue and Qdrant counts, as git status does for the working tree.

    Inside a notebook, the plain command shows the notebook's files and their outcomes (the project view), with the
    notebook's name first. --user and --ignored ask about the queue, so they keep the queue view.
    """
    _warn_if_session_notebook_unclear()
    if args.user is None and not args.ignored:
        notebook_root = _notebook_at_cwd()
        if notebook_root is not None:
            return _print_project_view(notebook_root, header=True)

    config = load_config(args.config)
    qdrant_url = config["rag"]["qdrant_url"]
    collection_name = alias_name(config["registry"]["name"])
    db = open_queue_read_only(config, config["registry"]["name"])
    try:
        print_status(
            db, qdrant_url=qdrant_url, collection_name=collection_name, user=args.user, show_ignored=args.ignored,
        )
    finally:
        db.close()
    return EXIT_OK


# ---------------------------------------------------------------------------
# Notebook commands: init, add, commit, where, collateral show
# ---------------------------------------------------------------------------

def cmd_init(args: argparse.Namespace) -> int:
    """
    Create the notebook folder (--dir <dir>/<name>, or the exact --folder <path>) and publish it (ragnart/notebook.py
    init). With --from, the folder is a fork of the source notebook: <notebook> is its folder, or its name on this host's
    registry (a name must be local).
    """
    if args.source is None and (args.with_drafts or args.with_collateral):
        print("ragnart: refused: --with-drafts and --with-collateral need --from <notebook>", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    config = load_config(args.config)
    source = None
    if args.source is not None:
        source, refusal = _init_source(args.source)
        if refusal is not None:
            print(f"ragnart: refused: {refusal}", file=sys.stderr)
            return EXIT_NOTEBOOK_REFUSED
    registry = build_registry_client(config)
    # --folder names the exact notebook folder; --dir names the directory the folder <name> goes in.
    folder_options = {}
    if args.folder is not None:
        given = os.path.expanduser(args.folder)
        exact = given if os.path.isabs(given) else os.path.join(logical_cwd(), given)
        folder_options["folder"] = Path(os.path.normpath(exact))
        directory = None
    else:
        given = os.path.expanduser(args.dir)
        directory = given if os.path.isabs(given) else os.path.join(logical_cwd(), given)
        directory = Path(os.path.normpath(directory))
    fork_options = {} if source is None else {
        "source": source, "with_drafts": args.with_drafts, "with_collateral": args.with_collateral,
    }
    result = notebook.init(args.name, directory, registry, config, **folder_options, **fork_options)
    print(result["message"])
    print(f"id: {result['id']}")
    print(f"owner: {result['owner']}")
    print(f"index registry: {result['registry']}")
    print(f"grounding: {result['grounding']}")
    print(f"capture: {'on' if result['capture'] else 'off'}")
    if result.get("forked_from") is None:
        return EXIT_OK
    print(f"copied: {_copied_summary(result['copied'], args.with_drafts, args.with_collateral)}")
    return EXIT_NOTEBOOK_REFUSED if _print_commit_result(result["commit"]) else EXIT_OK


def _copied_summary(copied: dict, with_drafts: bool, with_collateral: bool) -> str:
    """'N resources[, M drafts][, K collateral items]': a fork's file counts, drafts and collateral only when copied."""
    parts = [f"{copied['resources']} resource{'' if copied['resources'] == 1 else 's'}"]
    if with_drafts:
        parts.append(f"{copied['drafts']} draft{'' if copied['drafts'] == 1 else 's'}")
    if with_collateral:
        parts.append(f"{copied['collateral']} collateral item{'' if copied['collateral'] == 1 else 's'}")
    return ", ".join(parts)


def _init_source(given: str) -> tuple[Path | None, str | None]:
    """
    Resolve `init --from <notebook>` to a local notebook folder: (folder, None), or (None, why it is refused).

    An existing directory that is itself a notebook is the folder. Anything else is a name, resolved on this host's
    registry (or the @ registry) by _locate_notebook: it must be found and its folder must be on this host.
    """
    typed = os.path.expanduser(given)
    candidate = typed if os.path.isabs(typed) else os.path.join(logical_cwd(), typed)
    if os.path.isdir(candidate):
        folder = Path(os.path.abspath(candidate))
        if notebook.find_project_root(folder) == folder:
            return folder, None
    located = _locate_notebook(given, None)
    if located["status"] == "ok":
        if located["local"] is None:
            return None, f"the source notebook '{given}' is not on this host; init --from needs a local folder"
        return Path(located["local"]["path"]), None
    if located["status"] == "not_found":
        return None, f"the source notebook '{given}' was not found on registry {located['registry_name']}"
    return None, _lookup_refusal(located)


def cmd_add(args: argparse.Namespace) -> int:
    """
    Copy files or folders into the notebook the working directory is in, and by default commit them.

    The paths are taken relative to the working directory. With --no-commit no registry client is needed, so none is built.

    Outside a notebook, only `add --origin <uri> [file]` is served: the item goes to a registry named in the client card
    (_add_outside_notebook). Every other form is refused as it was before: there is nothing to copy into.
    """
    if not args.paths and args.origin is None and args.url is None:
        return _usage_error(ADD_PATH_REQUIRED)
    if args.non_cached:
        return _add_non_cached(args)
    if args.url is not None:
        if args.origin is None and _notebook_at_cwd() is None:
            return _usage_error("--url goes only inside a notebook; add --origin <uri> works outside one")
        return _add_url(args)
    if args.origin is not None and _notebook_at_cwd() is None:
        return _add_outside_notebook(args)
    if not args.paths:
        return _usage_error(ADD_PATH_REQUIRED)
    config = load_config(args.config)
    root = _notebook_here()
    registry = None if args.no_commit else build_registry_client(config)
    cwd = Path(logical_cwd())
    paths = [str(cwd / given) for given in args.paths]
    result = notebook.add(
        paths,
        root,
        registry,
        config,
        no_commit=args.no_commit,
        page_url=args.page_url,
        fetched_at=args.fetched_at,
        origin=args.origin,
        parent=args.parent,
        title=args.title,
        accessed_at=args.accessed_at,
        primary=args.primary,
        config_dir=_connector_config_dir(args.config),
    )
    code = _print_add_result(result)
    session_stage.write_stage_after("add", "✓" if code == EXIT_OK else "✗")
    return code


def _add_non_cached(args: argparse.Namespace) -> int:
    """
    `ragnart add --non-cached <target>...` inside a notebook (D100, decision C): one pointer per origin, no copy kept.

    Each target is a file (its file:// URI) or a URI a connector claims; the notebook adds the pointers and, unless
    --no-commit, commits them. Outside a notebook it is a usage error: there is no notebook to point into.
    """
    if _notebook_at_cwd() is None:
        return _usage_error("--non-cached goes only inside a notebook")
    for flag, attribute in _NON_CACHED_CONFLICTING_FLAGS:
        if getattr(args, attribute) not in (None, False):
            raise notebook.NotebookError(f"--non-cached is its own route for a file or URI: give it alone, not with {flag}")
    config = load_config(args.config)
    cwd = Path(logical_cwd())
    targets = [given if notebook.URI_PATTERN.fullmatch(given) else str(cwd / given) for given in args.paths]
    result = notebook.add_non_cached(
        targets,
        _notebook_here(),
        None if args.no_commit else build_registry_client(config),
        config,
        no_commit=args.no_commit,
        title=args.title,
        accessed_at=args.accessed_at,
        config_dir=_connector_config_dir(args.config),
    )
    code = _print_add_result(result)
    session_stage.write_stage_after("add", "✓" if code == EXIT_OK else "✗")
    return code


# The flags that cannot go with --non-cached, by the name the refusal prints.
_NON_CACHED_CONFLICTING_FLAGS = (
    ("--origin", "origin"),
    ("--page-url", "page_url"),
    ("--fetched-at", "fetched_at"),
    ("--parent", "parent"),
    ("--primary", "primary"),
    ("--url", "url"),
)


def _connector_config_dir(explicit: str | None) -> Path | None:
    """
    The folder declared connector paths resolve against: the folder of the configuration file, or None when no
    configuration path can be named (the notebook then falls back as connector_base_dir does).
    """
    try:
        return Path(os.path.abspath(resolve_config_path(explicit))).parent
    except ConfigError:
        return None


def _add_url(args: argparse.Namespace) -> int:
    """
    `ragnart add --url <link>` inside a notebook (D94): write the link as a .url resource and add it.

    The shortcut file is written here, under a temporary folder, and the notebook add takes it as its one file with the
    link as its external origin, so the copy is matched, named and committed like any other file. The link must be an
    http or https URL with a host, and a connector of the registry's configuration must claim it: the same claim check
    the registry applies to a .url at commit (url_fetch.claim_connector_type on the configuration alone). A refusal is
    raised as NotebookError, which main prints as `ragnart: refused: ...` with exit EXIT_NOTEBOOK_REFUSED.
    """
    link = args.url
    if args.paths:
        raise notebook.NotebookError("--url writes the .url file itself: give no <path> with --url")
    for flag, attribute in _URL_CONFLICTING_FLAGS:
        if getattr(args, attribute) not in (None, False):
            raise notebook.NotebookError(f"--url is its own route for a file: give it alone, not with {flag}")
    if not is_shortcut_target(link):
        raise notebook.NotebookError(f"--url {link!r} is not an http or https URL with a host")
    config = load_config(args.config)
    config_dir = Path(os.path.abspath(resolve_config_path(args.config))).parent
    if claim_connector_type(link, config, config_dir) is None:
        raise notebook.NotebookError(f"unsupported item type: no connector claims {link}")
    name = _url_resource_name(args.name, args.title, link)
    with tempfile.TemporaryDirectory(prefix="ragnart-add-url-") as staging:
        shortcut = Path(staging) / name
        shortcut.write_bytes(f"[InternetShortcut]\nURL={link}\n".encode("utf-8"))
        result = notebook.add(
            [str(shortcut)],
            _notebook_here(),
            None if args.no_commit else build_registry_client(config),
            config,
            no_commit=args.no_commit,
            url=link,
            title=args.title,
            accessed_at=args.accessed_at,
            config_dir=_connector_config_dir(args.config),
        )
    code = _print_add_result(result)
    session_stage.write_stage_after("add", "✓" if code == EXIT_OK else "✗")
    return code


# The file-name characters a derived .url name keeps; every other run becomes one '-'.
_UNSAFE_NAME_CHARS = re.compile(r"[^A-Za-z0-9._-]+")

# The flags that cannot go with --url, by the name the refusal prints.
_URL_CONFLICTING_FLAGS = (
    ("--origin", "origin"),
    ("--page-url", "page_url"),
    ("--fetched-at", "fetched_at"),
    ("--parent", "parent"),
    ("--primary", "primary"),
)


def _url_resource_name(name: str | None, title: str | None, link: str) -> str:
    """
    Return the file name of the .url resource --url writes (under resources/).

    A given name (--name) must be a plain file name ending in .url, with no path separator. Without one, the name comes
    from the title, else the link's last path segment, else its host, else 'link', with every run of characters outside
    [A-Za-z0-9._-] folded to '-', and '.url' appended.
    """
    if name is not None:
        if (
            os.sep in name or (os.altsep is not None and os.altsep in name) or name in (".", "..")
            or not name.lower().endswith(".url")
        ):
            raise notebook.NotebookError("--name must be a plain file name ending in .url, with no path separator")
        return name
    base = title or last_path_segment(link) or urlsplit(link).hostname or "link"
    stem = _UNSAFE_NAME_CHARS.sub("-", base).strip("-._") or "link"
    return stem if stem.lower().endswith(".url") else f"{stem}.url"


ADD_PATH_REQUIRED = "the following arguments are required: <path>"

# The notebook-only flags of add. Outside a notebook each one is refused by name.
_NOTEBOOK_ONLY_FLAGS = (
    ("--no-commit", "no_commit"),
    ("--page-url", "page_url"),
    ("--fetched-at", "fetched_at"),
    ("--parent", "parent"),
    ("--primary", "primary"),
)


def _usage_error(message: str) -> int:
    """Print a usage error in argparse's words, on stderr, and return its exit code (2)."""
    print(f"ragnart: error: {message}", file=sys.stderr)
    return 2


def _submission_registry(submission: ClientSubmission, requested: str | None) -> str:
    """
    Return the registry a registry-level submission goes to (PD1): the one --registry names, else the card's sole registry.

    Raises FatalError when --registry names a registry the card does not hold, or when the card holds several and none is
    named. The message lists the names.
    """
    names = list(submission.registries)
    if requested is not None:
        if requested not in submission.registries:
            raise FatalError(f"no registry {requested!r} in the client card (registries: {', '.join(names)})")
        return requested
    if len(names) == 1:
        return names[0]
    raise FatalError(f"the client card names {len(names)} registries ({', '.join(names)}): give one with --registry NAME")


def _connector_for_uri(uri: str, submission: ClientSubmission) -> str:
    """
    Return the submitted connector that owns a URI by its scheme (the built-in web connector for http and https, else a
    connector the card declares). Raises FatalError when none does, before anything is fetched or sent.
    """
    connector = submitted_connector_for_key(uri, submission.submitted)
    if connector is None:
        schemes = ", ".join(sorted(f"{scheme}://" for owned in submission.submitted.values() for scheme in owned))
        raise FatalError(f"no submitted connector owns {uri}: the schemes this client card submits are {schemes}")
    return connector


def _submission_client(entry: dict, creds: dict) -> RegistryClient:
    """
    Make the RegistryClient that submits as one endpoint source of a registry.

    The secret file is checked as the card's readers check it (read_secret: private, non-empty) before RegistryClient
    reads it for the Bearer header. Neither the secret nor the file's content is printed.
    """
    read_secret({"secret_file": creds["secret_file"]})
    try:
        return RegistryClient(entry["ingest_url"], creds["secret_file"], source_id=creds["source_id"], agent="ragnart-cli")
    except (OSError, ValueError) as exc:
        raise FatalError(f"cannot build the registry client: {exc}") from exc


def _send_to_registry(submission: ClientSubmission, registry_name: str, connector: str, send):
    """
    Call send(client) with the client of the endpoint source the card names for this registry and connector, and return
    what it returns. The client is closed afterwards. RegistryError from send is the caller's to report.
    """
    entry = submission.registries[registry_name]
    creds = entry.get("submit", {}).get(connector)
    if creds is None:
        raise FatalError(
            f"registry {registry_name!r} has no submit credentials for connector {connector!r} in the client card"
        )
    client = _submission_client(entry, creds)
    try:
        return send(client)
    finally:
        client.close()


def _origin_time(given: str | None) -> str | None:
    """
    The accessed_at of an outside add, as a UTC ISO-8601 string: the time given, or now. None when the given time has no
    UTC offset or is not ISO-8601 (the caller refuses it).
    """
    if given is None:
        return datetime.now(timezone.utc).isoformat()
    try:
        moment = datetime.fromisoformat(given)
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(timezone.utc).isoformat()


def _origin_metadata(title: str | None, accessed_at: str) -> dict:
    """The origin fields of a submitted item: origin_at always, origin_title when there is one. origin_uri is the key."""
    metadata = {FIELD_ORIGIN_AT: accessed_at}
    if title is not None:
        metadata[FIELD_ORIGIN_TITLE] = title
    return metadata


def _item_file_name(key: str, file_type: str) -> str:
    """The multipart file name of a fetched item: the last segment of the URI's path, with the declared type as suffix."""
    name = Path(urlsplit(key).path).name or "item"
    if file_type and not name.lower().endswith(f".{file_type.lower()}"):
        name = f"{name}.{file_type}"
    return name


def _add_outside_notebook(args: argparse.Namespace) -> int:
    """
    `ragnart add --origin <uri> [file]` outside a notebook (R3, PD1): submit one item to a registry of the client card.

    With a file, the file's bytes are sent keyed by the URI, after the admission check the notebook add applies to a file
    (filesystem_path_refusal: a denied real path, under this configuration's sources). Without a file, the declared
    connector that owns the URI's scheme fetches the item on this host, and the item is keyed by the canonical origin_uri
    the fetch returns (a share link may resolve to the connector's own scheme). The registry is --registry, else the
    card's sole registry. The key printed is the one the registry holds the item under.
    """
    for flag, attribute in _NOTEBOOK_ONLY_FLAGS:
        if getattr(args, attribute):
            return _usage_error(f"{flag} goes only inside a notebook")
    if len(args.paths) > 1:
        return _usage_error("an item is added one file at a time: give at most one path with --origin")
    uri = args.origin
    if URI_PATTERN.fullmatch(uri) is None:
        print(f"ragnart: refused: --origin '{uri}' is not a URI of the form <scheme>://...", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    problem = notebook.composite_uri_problem(uri)
    if problem is not None:
        print(f"ragnart: refused: --origin '{uri}' {problem}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    accessed_at = _origin_time(args.accessed_at)
    if accessed_at is None:
        return _usage_error(f"--accessed-at {args.accessed_at!r} is not an ISO-8601 time with a UTC offset")
    submission = load_client_submission()
    registry_name = _submission_registry(submission, args.registry)
    if args.paths:
        return _submit_file(args, uri, submission, registry_name, accessed_at)
    return _submit_fetched(args, uri, submission, registry_name, accessed_at)


def _submit_file(
    args: argparse.Namespace, uri: str, submission: ClientSubmission, registry_name: str, accessed_at: str,
) -> int:
    """Send one file of this host to the registry, keyed by the URI (the file route of _add_outside_notebook)."""
    path = str(Path(logical_cwd()) / args.paths[0])
    if not os.path.isfile(path):
        return _usage_error(f"{path} is not a file: an item with a file is one file")
    connector = _connector_for_uri(uri, submission)
    config = load_config(args.config)
    refusal = filesystem_path_refusal(path, config, under_crawl_root=False)
    if refusal is not None:
        print(f"ragnart: refused: {refusal}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    metadata = _origin_metadata(args.title, accessed_at)
    try:
        _send_to_registry(
            submission, registry_name, connector,
            lambda client: client.upsert_bytes(path, uri, _file_type(path), metadata=metadata),
        )
    except RegistryError as exc:
        print(f"ragnart: refused: registry {registry_name} refused {uri}: {exc.detail}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    print(f"{uri}  submitted to registry {registry_name}")
    return EXIT_OK


def _submit_fetched(
    args: argparse.Namespace, uri: str, submission: ClientSubmission, registry_name: str, accessed_at: str,
) -> int:
    """
    Fetch an item on this host through its declared connector, and send it to the registry, keyed by the item's URI.

    The fetch returns the item's canonical URI (FetchedItem.uri), and the item is keyed by that URI for one part and for
    several alike: the registry holds the item under the URI the connector names, and a later remove takes the same URI.
    One part is sent as one file (POST /v1/upsert/bytes); several parts are sent as one multi-part item (POST
    /v1/upsert/parts), each part keeping its own part URI. The endpoint source is the submitted connector that owns the
    key's scheme (D90).

    The connector that fetches the URI must own the key the fetch returns (its scheme, D102): a declared connector whose
    fetch comes back under a key another connector owns is refused after that one fetch, and the message names both.
    """
    claimant = declared_connector_for_uri(uri, submission.connectors, submission.card_dir)
    # Refuse an input that no connector owns before anything is fetched.
    _connector_for_uri(uri, submission)
    with tempfile.TemporaryDirectory(prefix="ragnart-add-") as fetch_dir:
        try:
            item = check_fetched(
                fetcher_for_uri(uri, submission.connectors, submission.card_dir)(uri, fetch_dir), uri,
            )
        except FetchTransientError as exc:
            print(f"ragnart: retry: fetching {uri} failed ({exc}): run the add again later", file=sys.stderr)
            return EXIT_TRANSIENT
        except (CaptureError, ItemGone, ItemAccessDenied, ItemTooLarge, ValueError) as exc:
            print(f"ragnart: refused: fetching {uri} failed: {exc}", file=sys.stderr)
            return EXIT_NOTEBOOK_REFUSED
        if not item.parts:
            print(f"ragnart: refused: fetching {uri} gave no parts", file=sys.stderr)
            return EXIT_NOTEBOOK_REFUSED
        key = item.uri
        connector = _connector_for_uri(key, submission)
        if claimant is not None and connector != claimant.type:
            raise FatalError(
                f"connector {claimant.type} fetched {uri}, but the item is keyed {key}, which connector {connector} "
                "owns: a connector adds only the items whose key it owns (its type, D102), so nothing is sent"
            )
        if len(item.parts) > 1:
            return _submit_parts(args, key, connector, item.parts, submission, registry_name, accessed_at)
        part = item.parts[0]
        title = args.title if args.title is not None else part.title
        metadata = _origin_metadata(title, accessed_at)
        file_name = _item_file_name(key, part.file_type)
        with open(part.path, "rb") as handle:
            data = handle.read()
        try:
            _send_to_registry(
                submission, registry_name, connector,
                lambda client: client.upsert_content(key, data, file_name, part.file_type, metadata=metadata),
            )
        except RegistryError as exc:
            print(f"ragnart: refused: registry {registry_name} refused {key}: {exc.detail}", file=sys.stderr)
            return EXIT_NOTEBOOK_REFUSED
    print(f"{key}  submitted to registry {registry_name}")
    return EXIT_OK


def _submit_parts(
    args: argparse.Namespace, key: str, connector: str, parts: list, submission: ClientSubmission, registry_name: str,
    accessed_at: str,
) -> int:
    """
    Send several fetched parts as one item keyed by the item's canonical URI, through POST /v1/upsert/parts.

    Each part is streamed from the fetch folder, which the caller removes after this returns. The item's origin title is
    --title when the user gave one; each part keeps its own title in parts_metadata.
    """
    metadata = _origin_metadata(args.title, accessed_at)
    sent = [(part.path, part.file_type, part.part_uri, part.title) for part in parts]
    try:
        _send_to_registry(
            submission, registry_name, connector,
            lambda client: client.upsert_parts(key, sent, metadata=metadata),
        )
    except RegistryError as exc:
        print(f"ragnart: refused: registry {registry_name} refused {key}: {exc.detail}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    print(f"{key}  submitted to registry {registry_name} ({len(parts)} parts)")
    return EXIT_OK


def cmd_remove(args: argparse.Namespace) -> int:
    """
    Remove one submitted item from a registry: `ragnart remove --origin <uri> [--registry NAME]` (R3, PD2).

    The item's key is its URI, as `add --origin` printed it. The registry is --registry, else the card's sole registry. The
    removal is authenticated as the endpoint source the card names for the URI's connector. It works anywhere, not only in
    a notebook; `ragnart rm` is the notebook's own verb and is unchanged.
    """
    uri = args.origin
    if URI_PATTERN.fullmatch(uri) is None:
        print(f"ragnart: refused: --origin '{uri}' is not a URI of the form <scheme>://...", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    submission = load_client_submission()
    registry_name = _submission_registry(submission, args.registry)
    connector = _connector_for_uri(uri, submission)
    try:
        _send_to_registry(submission, registry_name, connector, lambda client: client.delete(uri))
    except RegistryError as exc:
        print(f"ragnart: refused: registry {registry_name} refused the removal of {uri}: {exc.detail}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    print(f"{uri}  removal sent to registry {registry_name}")
    return EXIT_OK


def _print_add_result(result: dict) -> int:
    """
    Print an add's result and return its exit code.

    The copies are printed first. When a commit ran, a copy that is still pending is not printed here, because the
    commit's own row for that file gives its final outcome. The exit code is EXIT_NOTEBOOK_REFUSED when a copy was
    refused, or when the commit did not complete cleanly.
    """
    copies = result["copies"]
    commit_result = result["commit"]
    for row in copies:
        if commit_result is None or row["outcome"] != "pending":
            _print_outcome_row(row)
    refused_copy = any(row["outcome"] == "refused" for row in copies)
    if commit_result is None:
        return EXIT_NOTEBOOK_REFUSED if refused_copy else EXIT_OK
    commit_failed = _print_commit_result(commit_result)
    return EXIT_NOTEBOOK_REFUSED if (refused_copy or commit_failed) else EXIT_OK


def cmd_commit(args: argparse.Namespace) -> int:
    """Submit the notebook's managed files to the registry and record each outcome (ragnart/notebook.py commit)."""
    config = load_config(args.config)
    root = _notebook_here()
    registry = build_registry_client(config)
    result = notebook.commit(root, registry, config, refresh=args.refresh, config_dir=_connector_config_dir(args.config))
    code = EXIT_NOTEBOOK_REFUSED if _print_commit_result(result) else EXIT_OK
    session_stage.write_stage_after("commit", "✓" if code == EXIT_OK else "✗")
    return code


def cmd_promote(args: argparse.Namespace) -> int:
    """
    Promote a draft of the notebook the working directory is in into collateral/ (D69, ragnart/notebook.py promote).

    The draft path is taken relative to the working directory, as `add` takes its paths. The exit code and the commit rows
    are the single-path commit's own (see _print_promote_result). Like `commit`, this needs the configuration.
    """
    config = load_config(args.config)
    root = _notebook_here()
    registry = build_registry_client(config)
    result = notebook.promote(root, args.draft, registry, config, as_name=args.as_name, replace=args.replace)
    return _print_promote_result(result)


def _print_promote_result(result: dict) -> int:
    """
    Print a promote's result: the line 'promoted <draft> → <collateral path> (<label>)' (with ', replacing the previous
    file' when an existing collateral file was overwritten), or, when the file is not kept, a 'not promoted' line that
    names the cause: the format check refused the snapshot; the registry did not take it (failed or refused, with its
    reason); or the registry did not confirm the upload in time (pending). Then the commit's rows and summary, as
    _print_commit_result prints them. Returns EXIT_NOTEBOOK_REFUSED when the file is not kept, or the commit was not
    clean, else EXIT_OK. A pending promote is not kept, so it exits 1 even though the commit's own rule counts pending as
    clean.
    """
    if result["kept"]:
        replacing = ", replacing the previous file" if result.get("replaced") else ""
        print(f"{result['action']} {result['draft']} → {result['path']} ({result['label']}){replacing}")
    else:
        head = f"not promoted {result['draft']} → {result['path']}"
        target_row = next((row for row in result["commit"]["files"] if row["path"] == result["path"]), None)
        format_refused = any(entry["path"] == result["path"] for entry in result["commit"]["format_refused"])
        if format_refused:
            print(f"{head} (the format check refused the snapshot; nothing was kept)")
        elif target_row is None:
            print(f"{head} (nothing was kept)")
        elif target_row["outcome"] == "pending":
            print(
                f"{head} (the registry did not confirm the upload in time; the collateral file is put back, and the "
                "next `ragnart commit` settles the index)"
            )
        else:
            reason = target_row.get("reason") or target_row["outcome"]
            print(f"{head} (the registry did not take the snapshot: {reason}; nothing was kept)")
    unclean = _print_commit_result(result["commit"])
    return EXIT_NOTEBOOK_REFUSED if (unclean or not result["kept"]) else EXIT_OK


def _load_host_config() -> tuple[dict | None, str | None]:
    """
    This host's configuration as (config, None), or (None, reason) when none resolves or the one that does is unreadable.

    Read for the host registry line of `where`, and by the name lookups (`where <name>`, `collateral show --notebook`)
    for the host registry and the filesystem source. `collateral show` without --notebook never reads it.
    """
    try:
        path = resolve_config_path(None)
    except ConfigError:
        return None, "no configuration"
    try:
        return load_config(str(path)), None
    except ConfigError:
        return None, "configuration unreadable"


def _host_registry() -> str:
    """
    This host's registry name (D75): the registry.name of the configuration that resolves, or 'none' with the reason.

    `where` does not require a configuration, so an absent or unreadable one is shown on the host line instead of
    failing the command.
    """
    config, reason = _load_host_config()
    if config is None:
        return f"none ({reason})"
    return config["registry"]["name"]


def _host_registry_name() -> str | None:
    """This host's registry name, or None when no configuration resolves. Never raises."""
    config, _ = _load_host_config()
    if config is None:
        return None
    name = (config.get("registry") or {}).get("name")
    return name if isinstance(name, str) and name else None


def _host_filesystem_source_id() -> str | None:
    """The id of this host's one filesystem source, or None when no configuration resolves or it names none, or several."""
    config, _ = _load_host_config()
    if config is None or not isinstance(config.get("sources"), dict):
        return None
    try:
        return single_source_id(config["sources"], CONNECTOR_FILESYSTEM)
    except CatalogueError:
        return None


def _grounding_of(folder: str) -> str:
    """The grounding of the notebook at `folder`, from its project.toml; 'strict' when the marker does not set one."""
    marker = parse_project_toml(str(Path(folder) / RAGNART_DIRNAME / PROJECT_MARKER_FILENAME))
    value = marker.get("grounding") if marker else None
    return str(value) if value else "strict"


def _local_notebook_of(project: dict) -> dict | None:
    """
    The notebook a registry row names, when its folder is on this host: the row's source is this host's filesystem
    source and notebook.where finds that very folder. Returns notebook.where's dict, or None when it is not here.
    """
    host_source = _host_filesystem_source_id()
    if host_source is None or project["source_id"] != host_source:
        return None
    try:
        found = notebook.where(Path(project["path"]))
    except notebook.ScopeError:
        raise
    except notebook.NotebookError:
        return None
    if found is None or Path(found["path"]) != Path(os.path.abspath(project["path"])):
        return None
    return found


def _locate_notebook(name: str, at_registry: str | None) -> dict:
    """
    Find the notebook called `name` on one registry: the @ word's registry, else this host's registry. The client card
    is read, and the registry's /v1/projects is asked (only that registry's secret).

    Returns a dict: status ('ok', 'not_found', 'ambiguous', 'no_host_registry', 'no_client_card', 'unknown_registry', or
    the status of a registry that did not answer), reason, project (the registry's row when ok), registry_name, url,
    and local (notebook.where's dict when the folder is on this host, else None).
    """
    registry_name = at_registry if at_registry is not None else _host_registry_name()
    if registry_name is None:
        return {"status": "no_host_registry", "reason": "this host's configuration names no registry: give @<registry>",
                "project": None, "registry_name": None, "url": None, "local": None}
    try:
        card = load_client_card()
    except ClientCardError as exc:
        return {"status": "no_client_card", "reason": str(exc), "project": None,
                "registry_name": registry_name, "url": None, "local": None}
    if registry_name not in card:
        return {"status": "unknown_registry",
                "reason": f"'{registry_name}' is not a registry on this host's client card; "
                          f"the card names: {search_client.card_listing(card)}",
                "project": None, "registry_name": registry_name, "url": None, "local": None}
    lookup = search_client.run_project_lookup(name, registry_name, card)
    local = _local_notebook_of(lookup.project) if lookup.status == "ok" else None
    return {"status": lookup.status, "reason": lookup.reason, "project": lookup.project,
            "registry_name": registry_name, "url": card[registry_name]["url"], "local": local}


# The statuses of _locate_notebook that are not a registry answering: the refusals that exit 1.
_LOOKUP_REFUSALS = frozenset({"not_found", "ambiguous", "no_host_registry", "no_client_card", "unknown_registry"})


def _lookup_refusal(located: dict) -> str:
    """The sentence that says why a located notebook is not usable: the registry's failure, or the lookup's reason."""
    if located["status"] in _LOOKUP_REFUSALS:
        return located["reason"]
    return f"registry {located['registry_name']} at {located['url']}: {located['status']} ({located['reason'] or 'no reason'})"


def _print_where(fields: dict, as_json: bool) -> None:
    """
    The fields of `where`: the six labelled lines (the text form, unchanged), or with as_json one JSON object with the
    same fields under the keys notebook, folder, index_registry, scope, host_registry, grounding. scope is a list in
    the JSON; the text line joins it with ', '.
    """
    if as_json:
        print(json.dumps(fields, ensure_ascii=False, indent=2))
        return
    print(f"notebook: {fields['notebook']}")
    print(f"folder: {fields['folder']}")
    print(f"index registry: {fields['index_registry']}")
    print(f"scope: {', '.join(fields['scope'])}")
    print(f"host registry: {fields['host_registry']}")
    print(f"grounding: {fields['grounding']}")


def _where_here(as_json: bool = False) -> int:
    """`where` with no name: the notebook the working directory is in. Config-free and card-free."""
    found = notebook.where(Path(logical_cwd()))
    if found is None:
        print("ragnart: not inside a ragnart project", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    fields = {
        "notebook": found["name"],
        "folder": str(found["path"]),
        "index_registry": found["registry"],
        "scope": list(found["scope"]),
        "host_registry": _host_registry(),
        "grounding": _grounding_of(found["path"]),
    }
    _print_where(fields, as_json)
    return EXIT_OK


def _where_named(name: str, at_registry: str | None, as_json: bool = False) -> int:
    """`where <name> [@<registry>]`: the named notebook, with its folder when it is on this host."""
    located = _locate_notebook(name, at_registry)
    if located["status"] != "ok":
        print(f"ragnart: refused: {_lookup_refusal(located)}", file=sys.stderr)
        return EXIT_SOME_UNANSWERED if located["status"] not in _LOOKUP_REFUSALS else EXIT_NOTEBOOK_REFUSED
    project = located["project"]
    found = located["local"]
    if found is not None:
        fields = {
            "notebook": found["name"],
            "folder": str(found["path"]),
            "index_registry": found["registry"],
            "scope": list(found["scope"]),
            "host_registry": _host_registry(),
            "grounding": _grounding_of(found["path"]),
        }
    else:
        fields = {
            "notebook": project["name"],
            "folder": f"not on this host (registered at {project['path']} on source {project['source_id']})",
            "index_registry": located["registry_name"],
            "scope": [f"name:{project['name']}"],
            "host_registry": _host_registry(),
            "grounding": "strict (not on this host)",
        }
    _print_where(fields, as_json)
    return EXIT_OK


def _resolve_logical(given: str) -> str:
    """`given` as a normalised absolute path; a relative one is joined with the logical working directory."""
    expanded = os.path.expanduser(given)
    if os.path.isabs(expanded):
        return os.path.normpath(expanded)
    return os.path.normpath(os.path.join(logical_cwd(), expanded))


def cmd_mv(args: argparse.Namespace) -> int:
    """
    Move a file within its content folder, or the notebook folder itself, and commit (ragnart/notebook.py mv).

    The notebook is the one that holds <src>. A file prints `moved <old> -> <new> (<label>)`, then the commit's lines. The
    folder prints `moved <old> -> <new>` when its path changes, `renamed <old name> to <new name>` and
    `scope term: name:<new>` when --name is given, then the commit's lines, then the project-memory hand step when the
    path changed. A draft (a file under drafts/) prints `moved <old> -> <new> (draft)` and nothing else: it is renamed
    without a commit. With --name, <dst> may be left out, which renames the notebook folder in place (LF-7).
    """
    if args.dst is None and args.name is None:
        print("ragnart: refused: mv needs <dst>, or --name to rename the notebook folder; nothing was moved", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    src = _resolve_logical(args.src)
    dst = _resolve_logical(args.dst if args.dst is not None else args.src)
    root = notebook.find_project_root(Path(src))
    if root is None:
        print(f"ragnart: refused: {args.src} is not inside a ragnart project; nothing was moved", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    config = load_config(args.config)
    registry = build_registry_client(config)
    result = notebook.mv(root, registry, config, src, dst, name=args.name, commit_all=args.commit_all)
    if result["kind"] == "draft":
        # A draft is not indexed: nothing is committed, so there is no commit result to print.
        print(f"moved {result['old']} -> {result['new']} (draft)")
        return EXIT_OK
    if result["kind"] == "file":
        print(f"moved {result['old']} -> {result['new']} ({result['label'] or '-'})")
    else:
        if result["old"] != result["new"]:
            print(f"moved {result['old']} -> {result['new']}")
        if result["name"] is not None:
            print(f"renamed {result['name']['old']} to {result['name']['new']}")
        if result["scope_term"] is not None:
            print(f"scope term: {result['scope_term']}")
    failed = _print_commit_result(result["commit"])
    for line in result.get("hand_step", []):
        print(line)
    return EXIT_NOTEBOOK_REFUSED if failed else EXIT_OK


def cmd_rm(args: argparse.Namespace) -> int:
    """
    Stop indexing a notebook file or folder by appending its rule to the .ragignore beside it (ragnart/notebook.py rm).

    Nothing is deleted. An indexed path is named with the command that removes it from the index; a path that was never
    indexed says so; a rule already present is reported as such.
    """
    root = _notebook_here()
    rel = os.path.relpath(_resolve_logical(args.path), root)
    result = notebook.rm(root, rel)
    rel = result["rel"]
    if not result["changed"]:
        print(f"{rel} is already ignored")
    else:
        where = result["ragignore"].rsplit("/", 1)[0]
        if result["indexed"]:
            print(
                f"ignored {rel} (pattern {result['pattern']} in {where}/.ragignore); "
                "run `ragnart commit` to remove it from the index"
            )
        else:
            print(f"ignored {rel} (pattern {result['pattern']} in {where}/.ragignore); it was not indexed")
    if result["still_listed"]:
        print(
            f"ragnart: warning: {rel} is still listed: a later line of {result['ragignore']} re-includes it",
            file=sys.stderr,
        )
    return EXIT_OK


def cmd_drop(args: argparse.Namespace) -> int:
    """
    Move an inbox item or a resource into .ragnart/dropped/ (ragnart/notebook.py drop). A resource is then committed.

    Prints `dropped <path> -> .ragnart/dropped/<name>` (with the label of a resource), then a resource's commit lines.
    """
    root = _notebook_here()
    rel = os.path.relpath(_resolve_logical(args.path), root)
    config = load_config(args.config)
    registry = build_registry_client(config)
    result = notebook.drop(root, rel, registry, config)
    label = f" ({result['label']})" if result["label"] else ""
    print(f"dropped {result['path']} -> .ragnart/dropped/{result['dropped']}{label}")
    if result["commit"] is None:
        return EXIT_OK
    return EXIT_NOTEBOOK_REFUSED if _print_commit_result(result["commit"]) else EXIT_OK


def cmd_observe(args: argparse.Namespace) -> int:
    """
    Record the target time of a resource or a draft, as the harness read it (ragnart/notebook.py observe, D92).

    Prints `observed <path> (<label>): target modified <UTC time>`, with `(draft)` for a draft. A refusal exits 1 with
    nothing written; exit 75 when another commit holds the lock.
    """
    root = _notebook_here()
    modified_at = _origin_time(args.modified_at)
    if modified_at is None:
        print(
            f"ragnart: refused: --modified-at {args.modified_at!r} is not an ISO-8601 time with a UTC offset; "
            "nothing was observed",
            file=sys.stderr,
        )
        return EXIT_NOTEBOOK_REFUSED
    rel = os.path.relpath(_resolve_logical(args.path), root)
    result = notebook.observe(root, rel, modified_at, args.version or None)
    print(f"observed {result['path']} ({result['label'] or 'draft'}): target modified {result['target_modified_at']}")
    return EXIT_OK


def cmd_capture(args: argparse.Namespace) -> int:
    """
    Fetch a web page into the notebook's inbox/ (ragnart/notebook.py capture). Prints `captured <url> -> inbox/<name>
    (<kind>, <size> bytes)`, with `; already a resource: <label>` when the URL is a resource already. Exit 1 on a
    refusal or a fetch error (the message names it), 75 when another commit holds the lock.
    """
    config = load_config(args.config)
    config_dir = Path(os.path.abspath(resolve_config_path(args.config))).parent
    root = _notebook_here()
    result = notebook.capture(root, args.url, config, config_dir=config_dir)
    note_text = f"; already a resource: {result['already_resource']}" if result["already_resource"] else ""
    print(f"captured {args.url} -> {result['path']} ({result['kind']}, {result['size']} bytes){note_text}")
    return EXIT_OK


def _note_text(given: str, cwd: Path) -> str:
    """The text of `ragnart note <file|->`: stdin for '-', else the file (Markdown or plain text, at most 1 MiB)."""
    if given == "-":
        data = sys.stdin.buffer.read(notebook.NOTE_MAX_BYTES + 1)
    else:
        path = cwd / given
        if path.suffix.lower() not in (".md", ".markdown", ".txt"):
            raise notebook.NotebookError(
                f"{given} is not Markdown or plain text (.md, .markdown or .txt); nothing was added"
            )
        if not path.is_file():
            raise notebook.NotebookError(f"{given} is not a file; nothing was added")
        with open(path, "rb") as handle:
            data = handle.read(notebook.NOTE_MAX_BYTES + 1)
    if len(data) > notebook.NOTE_MAX_BYTES:
        raise notebook.NotebookError(f"the note is over the {notebook.NOTE_MAX_BYTES}-byte limit; nothing was added")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise notebook.NotebookError("the note is not UTF-8 text; nothing was added") from exc


def cmd_note(args: argparse.Namespace) -> int:
    """
    Save the operator's own words as a Markdown note in resources/ and commit it (ragnart/notebook.py note). The rows
    are printed as add prints them, and the exit code is add's.
    """
    config = load_config(args.config)
    root = _notebook_here()
    text = _note_text(args.source, Path(logical_cwd()))
    registry = build_registry_client(config)
    result = notebook.note(root, text, registry, config)
    return _print_add_result(result)


def cmd_gc(args: argparse.Namespace) -> int:
    """Remove the notebook's expired inbox items and dropped items (ragnart/notebook.py gc); prints the counts."""
    counts = notebook.gc(_notebook_here())
    print(f"gc: removed {counts['inbox']} inbox item(s) and {counts['dropped']} dropped item(s)")
    return EXIT_OK


def _fsck_lookup(registry_name: str | None):
    """
    The name lookup fsck uses: the search side's /v1/projects on the one named registry, read from the client card.

    It returns a search_client.ProjectLookup; a registry that cannot be asked gives its own status (unknown_registry,
    no_client_card, or the status of a failed reply), which fsck reports as unreachable.
    """
    def lookup(name: str) -> search_client.ProjectLookup:
        if registry_name is None:
            return search_client.ProjectLookup("unknown_registry", "this host's configuration names no registry")
        located = _locate_notebook(name, registry_name)
        return search_client.ProjectLookup(located["status"], located["reason"], located["project"])
    return lookup


def cmd_fsck(args: argparse.Namespace) -> int:
    """
    Report what does not agree in the notebook the working directory is in (ragnart/notebook.py fsck). Read only.

    One line per finding, `<text>; fix: <fix>`, then the count line. Exit 1 when there are findings, 3 when the registry
    did not answer (checks 5 and 6 were skipped), 0 when clean.
    """
    config = load_config(args.config)
    root = _notebook_here()
    registry = config.get("registry")
    registry_name = registry.get("name") if isinstance(registry, dict) else None
    result = notebook.fsck(root, _fsck_lookup(registry_name), config)
    for finding in result["findings"]:
        print(f"{finding['text']}; fix: {finding['fix']}")
    print(f"fsck {result['name']}: {len(result['findings'])} finding(s)")
    if not result["registry_answered"]:
        return EXIT_SOME_UNANSWERED
    return EXIT_NOTEBOOK_REFUSED if result["findings"] else EXIT_OK


def cmd_where(args: argparse.Namespace) -> int:
    """
    Print a notebook as labelled lines: its name, its folder, its index registry, its scope (the `scope:` line, the
    terms of its strict ask, D83), this host's registry (the `host registry:` line), and its grounding.

    With no word, the notebook the working directory is in (config-free and card-free). With `<name> [@<registry>]`,
    the notebook of that name on the registry (default this host's); its folder is shown when it is on this host, and
    otherwise the folder line says so and the grounding is strict.
    """
    words = list(args.words or [])
    at_words = [word for word in words if word.startswith("@")]
    plain = [word for word in words if not word.startswith("@")]
    usage = "where [<name>] [@<registry>]"
    if len(at_words) > 1 or len(plain) > 1:
        print(f"ragnart: refused: where takes one notebook name and at most one @<registry>: {usage}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    if not plain:
        if at_words:
            print("ragnart: refused: where needs a notebook name before @<registry>: where <name> [@<registry>]",
                  file=sys.stderr)
            return EXIT_NOTEBOOK_REFUSED
        return _where_here(as_json=args.json)
    if plain[0] == "":
        print("ragnart: refused: the notebook name is empty", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    at_registry = at_words[0][1:] if at_words else None
    if at_registry == "":
        print("ragnart: refused: an '@' word names no registry: write @<registry>", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    return _where_named(plain[0], at_registry, as_json=args.json)


def _format_utc_minute(iso: str) -> str:
    """An index timestamp as UTC to the minute, 'YYYY-MM-DD HH:MMZ', the form the status line shows."""
    return datetime.fromisoformat(iso).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def _display_name(item: dict) -> str:
    """
    The name a collateral or resource item is shown by (D69): its file's name on disk, then its label in parentheses
    where the label is needed for reference, e.g. 'summary.md (Collateral-1)'. The name is the basename of the item's
    current index path, so a renamed file shows its new name at once. The label stays the stable internal id.
    """
    return f"{Path(item['path']).name} ({item['label']})"


def _changed_clause(item: dict) -> str:
    """
    The staleness of one collateral item, for its own status line (D67): 'fresh', or 'stale' with the resources that
    changed since the item was validated. Up to three are named; a removed one reads 'Resource-N (removed)'.
    """
    if item["stale"] == notebook.NOT_TRACKED:
        return "staleness: not tracked"
    if not item["stale"]:
        return "fresh"
    if item["stale_since"] is None:
        return "stale (never validated)"
    changed = item["changed"]
    names = [f"{c['label']} (removed)" if c["removed"] else c["label"] for c in changed[:3]]
    more = f" +{len(changed) - 3}" if len(changed) > 3 else ""
    return (
        f"stale ({len(changed)} resources changed since {_format_utc_minute(item['stale_since'])}: "
        f"{', '.join(names)}{more})"
    )


def cmd_collateral_show(args: argparse.Namespace) -> int:
    """
    Print the collateral of the notebook the working directory is in, or of the notebook named by --notebook when it is
    on this host, for `/ragnart ask` to answer overviews from. --notebook resolves the name as `where <name>` does, on
    this host's registry, and refuses (exit 1) when the notebook is not found or its folder is not on this host.

    With no argument every collateral item is printed, in label order; with a label or path, that one. Each item's
    section starts with its status line, so the skill copies the item's state into its own status line instead of
    deciding it, then gives the item's full text. The status line is the only boundary between sections. Each status
    line carries the item's freshness: fresh, or stale with the cited resources changed since it was validated (D79).
    Config-free like `where`: only the notebook folder is read. Exit 1 outside a notebook, with no collateral, and for
    an unknown label.
    """
    if args.notebook is not None:
        located = _locate_notebook(args.notebook, None)
        if located["status"] != "ok":
            print(f"ragnart: refused: {_lookup_refusal(located)}", file=sys.stderr)
            return EXIT_NOTEBOOK_REFUSED
        if located["local"] is None:
            project = located["project"]
            print(f"ragnart: refused: notebook {project['name']} is not on this host "
                  f"(registered at {project['path']} on source {project['source_id']})", file=sys.stderr)
            return EXIT_NOTEBOOK_REFUSED
        root = Path(located["local"]["path"])
    else:
        root = _notebook_here()
    view = notebook.collateral_show(root, args.choice)
    for number, item in enumerate(view["items"]):
        if number:
            # The status line is the only boundary between sections: a `---` here could not be told apart from a
            # horizontal rule or a front-matter fence inside the collateral's own text.
            print()
        state = "committed" if item["committed"] else "uncommitted"
        print(
            f"[ragnart · {view['registry']} · {view['name']} · summary from {_display_name(item)} · {state} · "
            f"{_changed_clause(item)}]"
        )
        print()
        text = item["text"]
        if text is None:
            # Not Markdown (Decision E): the bytes are not shown as text.
            print("text not shown (not Markdown)")
        else:
            print(text, end="" if text.endswith("\n") else "\n")
    return EXIT_OK


def cmd_collateral_check(args: argparse.Namespace) -> int:
    """
    Check the collateral's links for the notebook the working directory is in (D69): every file under collateral/, or
    the one a label or path names. Prints nothing and exits 0 when every file is clean. Otherwise prints one row per
    file with findings, then its indented findings, and exits 1. An argument that is neither a collateral label nor a
    file under collateral/ is refused (exit 1). Config-free and read-only, like `collateral show`.
    """
    root = _notebook_here()
    result = notebook.collateral_check(root, args.choice)
    refused = [entry for entry in result["files"] if entry["findings"]]
    for entry in refused:
        _print_format_refusal(entry)
    return EXIT_NOTEBOOK_REFUSED if refused else EXIT_OK


def cmd_collateral_confirm(args: argparse.Namespace) -> int:
    """
    Confirm one committed collateral item fresh, for the notebook the working directory is in (D67).

    Prints one line. When resources changed since the item was validated, the full list is printed, nothing elided.
    Takes the notebook's commit lock (exit 75 when it is held) and refuses unless the file is committed with its
    current content (exit 1: "commit it instead"). Config-free and network-free, like `collateral show`.
    """
    root = _notebook_here()
    result = notebook.collateral_confirm(root, args.choice)
    changed = result["changed"]
    if changed:
        names = ", ".join(f"{c['label']} (removed)" if c["removed"] else c["label"] for c in changed)
        print(f"confirmed {_display_name(result)} fresh against {len(changed)} changed resources: {names}")
    else:
        since = _format_utc_minute(result["old_validated_at"]) if result["old_validated_at"] else "never"
        print(f"confirmed {_display_name(result)} fresh: no resources changed since {since}")
    return EXIT_OK


# ---------------------------------------------------------------------------
# Client commands: search and registries (v0.4b S3). Card only, no ragnart.yaml.
# ---------------------------------------------------------------------------

# Preview length of a hit's content in the text output. The full content is in --json.
PREVIEW_CHARS = 160


def _scope_text(echo: object) -> str:
    """The scope the registry applied, as the status line shows it, built from its echo."""
    if not isinstance(echo, dict):
        return "?"
    # The all scope covers every notebook: it is shown alone, not with the notebooks its echo lists.
    if echo.get("all"):
        return "all"
    parts: list[str] = []
    if echo.get("global"):
        parts.append("global")
    parts.extend(f"project {project.get('name')}" for project in echo.get("projects") or [])
    if echo.get("sources"):
        parts.append("source " + ", ".join(str(source) for source in echo["sources"]))
    return ", ".join(parts) or "none"


def _preview(content: object) -> str:
    """The first PREVIEW_CHARS characters of a hit's content, on one line."""
    text = " ".join(str(content).split())
    return text if len(text) <= PREVIEW_CHARS else text[:PREVIEW_CHARS] + "…"


def _order_figure(hit: dict, reranked: bool) -> str:
    """
    The number shown for a hit. A reranked response is ordered by the reranker, so its rerank_score is shown (the
    service order is kept by the caller); otherwise the fusion/dense score is shown. --json keeps both fields.
    """
    if reranked:
        value = hit.get("rerank_score")
        return f"rerank {value:.2f}" if isinstance(value, (int, float)) else "rerank n/a"
    return f"score {hit['score']}"


def _search_block(answer: dict) -> list[str]:
    """The lines of one registry's block in `ragnart search`: a status line, then its hits or its refusal."""
    name = answer["name"]
    status = answer["status"]
    if status == search_client.STATUS_UNAUTHORIZED:
        return [f"[ragnart · {name} · 401 (secret refused)]"]
    if status == search_client.STATUS_UNREACHABLE:
        return [f"[ragnart · {name} · unreachable ({answer['reason']})]"]
    if status == search_client.STATUS_ERROR:
        return [f"[ragnart · {name} · error ({answer['reason']})]"]
    good = answer["good_hits"]
    reranked = answer["reranked"]
    head = (f"[ragnart · {name} · scope {_scope_text(answer['echo'])} · good_hits {good} · "
            f"reranked {'yes' if reranked else 'no'}]")
    if not good or not reranked:
        return [head, "no good hits"]
    lines = [head]
    for hit in answer["results"]:
        mark = "evidence" if hit["evidence"] else "not evidence"
        citation = f"{name}/{hit['label'] or hit['id']}"
        lines.append(f"  {citation}  {_order_figure(hit, reranked)}  {mark}")
        lines.append(f"      {hit['source_path']}")
        lines.append(f"      {_preview(hit['content'])}")
    return lines


def _registry_block(answer: dict) -> list[str]:
    """The lines of one registry's block in `ragnart registries`."""
    name, url = answer["name"], answer["url"]
    status = answer["status"]
    if status == search_client.STATUS_UNREACHABLE:
        return [f"[ragnart · {name} · {url} · unreachable ({answer['reason']})]"]
    if status == search_client.STATUS_UNAUTHORIZED:
        return [f"[ragnart · {name} · {url} · reachable, secret refused (401)]"]
    if status == search_client.STATUS_ERROR:
        return [f"[ragnart · {name} · {url} · error ({answer['reason']})]"]
    lines = [f"[ragnart · {name} · {url} · reachable, secret accepted]"]
    if answer["name_matches"]:
        lines.append(f"  registry name: {answer['registry_reported']} (matches the card)")
    else:
        lines.append(f"  WARNING: the registry calls itself {answer['registry_reported']!r}, "
                     f"but the card names it {name!r}")
    lines.append(f"  pipeline {answer['pipeline_version']} · embedding {answer['embedding_model']} · "
                 f"reranker {answer['reranker_model'] or 'none'}")
    lines.append("  sources:")
    for source in answer["sources"]:
        holds = "holds projects" if source["projects"] else "no projects"
        lines.append(f"    {source['id']} ({source['connector']}, {holds})")
    lines.append("  notebooks: " + (", ".join(answer["notebooks"]) or "none"))
    return lines


def _exit_for_answers(answers: list[dict]) -> int:
    """EXIT_OK when every named registry answered; EXIT_SOME_UNANSWERED when one did not."""
    if all(answer["status"] == search_client.STATUS_OK for answer in answers):
        return EXIT_OK
    return EXIT_SOME_UNANSWERED


def _print_blocks(blocks: list[list[str]]) -> None:
    """Print the blocks in order, one blank line between them."""
    for index, block in enumerate(blocks):
        if index:
            print()
        for line in block:
            print(line)


def cmd_search(args: argparse.Namespace) -> int:
    """
    Ask the registries named with @ words, in parallel, and print one block per registry.

    The card is the only configuration this reads. Refused (exit 1) with no @ word, an unknown or empty registry,
    or an empty query. The scope defaults to `all`, applied when no --scope is given.
    """
    card = load_client_card()
    try:
        selection = search_client.select_for_search(args.words, card)
    except search_client.SelectionError as exc:
        print(f"ragnart: refused: {exc}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    scope = args.scope or ["all"]
    params = search_client.search_params(
        selection.query, scope, args.top_k, args.file_types, args.rerank, args.max_hits_per_source,
    )
    answers = search_client.run_search(
        selection.names, card, params, connect_timeout=args.timeout_connect, read_timeout=args.timeout,
    )
    if args.json:
        print(json.dumps({"registries": answers}, ensure_ascii=False, indent=2))
    else:
        _print_blocks([_search_block(answer) for answer in answers])
    return _exit_for_answers(answers)


def cmd_registries(args: argparse.Namespace) -> int:
    """
    For each registry on the card, check it live (/v1/info and /v1/projects) and print one block per registry.

    With --names, only the card is read: no request is made and no secret is read. The names come one per line, in
    card order (with --json, each name with its url).
    """
    card = load_client_card()
    if args.names:
        if args.json:
            listing = [{"name": name, "url": entry["url"]} for name, entry in card.items()]
            print(json.dumps({"registries": listing}, ensure_ascii=False, indent=2))
        else:
            for name in card:
                print(name)
        return EXIT_OK
    answers = search_client.run_registries(list(card), card)
    if args.json:
        print(json.dumps({"registries": answers}, ensure_ascii=False, indent=2))
    else:
        _print_blocks([_registry_block(answer) for answer in answers])
    return _exit_for_answers(answers)


def _capability_submission() -> ClientSubmission:
    """
    The client card's submission for `capabilities`, or an empty one when there is no card (D93): a missing card
    declares no connector, so only the native tools, the web connector's default hosts and the harness's own observe
    apply. A card that exists is loaded as every other command loads it, so a malformed one still fails.
    """
    if not resolve_client_card_path().exists():
        return ClientSubmission(
            registries={}, connectors={}, card_dir=Path(logical_cwd()), submitted={}, capabilities={},
        )
    return load_client_submission()


def _capability_configuration(explicit: str | None) -> tuple[dict | None, Path | None]:
    """
    The configuration `capabilities` declares connectors from (F1), and its folder: the same resolution as every other
    command (--config, then RAGNART_CONFIG, then the pointer file), loaded by the same loader. With none of the three
    given, it is (None, None) and the verb reads the client card alone; a configuration that is named but cannot be
    loaded fails as it does for every other command.
    """
    pointer = Path(CONFIG_POINTER_PATH).expanduser()
    if not (explicit or os.environ.get(RAGNART_CONFIG_ENV) or pointer.exists()):
        return None, None
    path = Path(os.path.abspath(resolve_config_path(explicit)))
    return load_config(str(path)), path.parent


def cmd_capabilities(args: argparse.Namespace) -> int:
    """
    Print which operations on one item are available on this host, and by what: a connector on this host enables an
    operation for an item type through its capability entry on the client card, and the harness's native tools enable
    read and edit on Markdown and text. An operation nothing enables is reported as not available on this host.
    The connectors come from the configuration when one resolves, merged with the client card (D93, F1).
    """
    config, config_dir = _capability_configuration(args.config)
    try:
        resolution = capability_resolve.resolve(args.target, _capability_submission(), config, config_dir)
    except capability_resolve.CapabilityResolveError as exc:
        print(f"ragnart: refused: {exc}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    if args.json:
        listing = {
            "target": resolution.target,
            "connector": resolution.connector_type,
            "type": resolution.item_type,
            "native": resolution.native,
            "multi_part": resolution.multi_part,
            "operations": {
                name: {"available": found.available, "detail": found.detail}
                for name, found in resolution.operations.items()
            },
        }
        if not resolution.type_known:
            listing["type_detail"] = resolution.type_detail
        if resolution.origin is not None:
            listing["origin"] = resolution.origin
        print(json.dumps(listing, ensure_ascii=False, indent=2))
        return EXIT_OK
    kind = resolution.item_type or "none"
    if not resolution.type_known:
        kind = f"unknown ({resolution.type_detail})"
    print(f"target: {resolution.target}")
    print(f"connector: {resolution.connector_type}")
    print(f"multi_part: {'yes' if resolution.multi_part else 'no'}")
    print(f"type: {kind}{' (native)' if resolution.native else ''}")
    if resolution.origin is not None:
        print(f"origin: {resolution.origin}")
    for name in capability_resolve.OPERATIONS:
        found = resolution.operations[name]
        state = "available" if found.available else "not available on this host"
        print(f"{name}: {state} ({found.detail})")
    return EXIT_OK


def _accepted_from_config(config: dict) -> frozenset[str]:
    """The registry's intake policy, from its configuration: the extensions it accepts, without the dot, lower case."""
    return frozenset(ext.lstrip(".").lower() for ext in include_extensions_from_config(config))


def _accepted_from_info(reply: search_client.Reply) -> frozenset[str] | None:
    """The intake policy a registry reports on GET /v1/info (accepted_file_types), or None when it does not answer."""
    if reply.status != search_client.STATUS_OK or not isinstance(reply.body, dict):
        return None
    accepted = reply.body.get("accepted_file_types")
    if not isinstance(accepted, list):
        return None
    return frozenset(str(ext).lstrip(".").lower() for ext in accepted)


def _types_connectors(file_type: str, submission: ClientSubmission) -> list[str]:
    """The connectors whose capability entries (the card's, D93) name this type, sorted."""
    return sorted(
        connector
        for connector, capabilities in submission.capabilities.items()
        if any(file_type in capability.types for capability in capabilities)
    )


def _types_operations(file_type: str, connectors: list[str], submission: ClientSubmission) -> list[str]:
    """
    The operations this host enables for one type, in OPERATIONS order: resolved as a local item of the type, for each
    connector that names it (the filesystem connector when none does), by capability_resolve, so the provider checks
    and the native rule are the ones `ragnart capabilities` applies.
    """
    enabled: set[str] = set()
    for connector in connectors or [CONNECTOR_FILESYSTEM]:
        resolution = capability_resolve.resolve_for_type(file_type, connector, submission)
        enabled.update(name for name, found in resolution.operations.items() if found.available)
    return [name for name in capability_resolve.OPERATIONS if name in enabled]


def cmd_types(args: argparse.Namespace) -> int:
    """
    One view of the file types the core knows (D96): per type, its parser, whether this host's registry policy accepts
    it, the connector that claims it (the card's capability entries, as `ragnart capabilities` merges them), and the
    operations this host's capabilities enable for it.

    The policy comes from the local registry configuration when one resolves. Otherwise it comes from GET /v1/info of
    the registry named by --registry, or of the card's one registry when it has exactly one. The capability (what the
    core parses) is the same on every host; the policy is the registry's own.
    """
    config, _config_dir = _capability_configuration(args.config)
    submission = _capability_submission()
    source: str | None = None
    accepted: frozenset[str] | None = None
    policy_unknown = "not known"
    if config is not None:
        source = "the local registry configuration"
        accepted = _accepted_from_config(config)
    else:
        name = args.registry
        if name is None and len(submission.registries) == 1:
            name = next(iter(submission.registries))
        if name is None:
            policy_unknown = "not known (give --registry)"
        elif name not in submission.registries:
            print(f"ragnart: refused: registry {name!r} is not on the client card", file=sys.stderr)
            return EXIT_NOTEBOOK_REFUSED
        else:
            source = f"registry {name} (GET /v1/info)"
            accepted = _accepted_from_info(search_client.run_info(name, submission.registries))
    rows = []
    for file_type, spec in FILE_TYPES.items():
        if accepted is None:
            policy = policy_unknown
        else:
            policy = "accepted" if file_type in accepted else "not accepted"
        connectors = _types_connectors(file_type, submission)
        operations = _types_operations(file_type, connectors, submission)
        rows.append({
            "type": file_type,
            "parser": spec.parser,
            "flat_chunked": spec.flat_chunked,
            "policy": policy,
            "connectors": connectors,
            "operations": operations,
        })
    if args.json:
        print(json.dumps({"policy_source": source, "types": rows}, ensure_ascii=False, indent=2))
        return EXIT_OK
    if source is not None:
        print(f"policy from: {source}")
    else:
        print(f"policy: {policy_unknown}")
    table = [
        ("type", "parser", "policy", "connector", "operations"),
        *[
            (
                row["type"],
                row["parser"],
                row["policy"],
                ", ".join(row["connectors"]) or "none declared",
                ", ".join(row["operations"]) or "none",
            )
            for row in rows
        ],
    ]
    widths = [max(len(line[i]) for line in table) for i in range(len(table[0]))]
    for line in table:
        print("  ".join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip())
    return EXIT_OK


def _positive_seconds(text: str) -> float:
    """argparse type for a timeout: a number of seconds above zero."""
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not a number of seconds: {text!r}") from exc
    if not value > 0:
        raise argparse.ArgumentTypeError(f"must be above zero: {text!r}")
    return value


# ---------------------------------------------------------------------------
# Argument parsing and entry point
# ---------------------------------------------------------------------------

# The longest `git rev-parse` may run for --version before the command gives up and prints 'unknown'.
VERSION_TIMEOUT_SECONDS = 5


def ragnart_version() -> str:
    """
    Return the short commit of the checkout the package was loaded from, or "unknown".

    The checkout root is the parent of the ragnart package directory. `git rev-parse --short HEAD` runs there.
    Any failure (no git binary, not a repository, a nonzero exit, a timeout) gives "unknown"; the command never raises.
    """
    checkout = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        completed = subprocess.run(
            ["git", "-C", checkout, "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=VERSION_TIMEOUT_SECONDS, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    sha = completed.stdout.strip() if completed.returncode == 0 else ""
    return sha or "unknown"


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser with one subcommand per command."""
    parser = argparse.ArgumentParser(
        prog="ragnart",
        description=(
            "RAGNART notebooks and the NAS corpus. check-ignore, ls-files, status, where and collateral show only read; "
            "init, add and commit create and index a notebook through the registry."
        ),
    )
    # main() answers --version before parsing, so this entry only lists the option in the help text.
    parser.add_argument(
        "--version", action="store_true",
        help="print 'ragnart <short-sha>' of the installed checkout (or 'ragnart unknown') and exit",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<command>")

    check = sub.add_parser(
        "check-ignore",
        help="explain which .ragignore rule excludes each path (mirrors git check-ignore)",
        description="Show which rule excludes each path. Without -v, print only excluded paths.",
    )
    check.add_argument(
        "-v", "--verbose", action="store_true",
        help="print source:line:pattern<TAB>path for each path a rule matches",
    )
    check.add_argument(
        "-n", "--non-matching", action="store_true",
        help="with -v, also print paths no rule matches, as ::<TAB>path",
    )
    check.add_argument("paths", nargs="*", metavar="path", help="paths to check, absolute or relative to cwd")
    check.set_defaults(handler=cmd_check_ignore)

    ls = sub.add_parser(
        "ls-files",
        help="list indexed files by default, or --ignored/--others/--stage, under optional paths (mirrors git ls-files)",
        description=(
            "Inside a notebook, with no flag and no path: list the notebook's files, as status does there. "
            "Otherwise, with no flag, list indexed files (completed queue rows). "
            "--ignored lists on-disk files a .ragignore rule excludes. "
            "--others lists on-disk files that are neither excluded nor queued. "
            "--stage lists every queue row as status<TAB>path. "
            "Inside a notebook, --links lists each resource as label<TAB>path<TAB>url, the openable URL of its origin "
            "(empty when none); --links --json prints one JSON object per line. "
            "With <path> arguments, only files under those paths are listed; a path may be "
            "a directory or a file, absolute or relative to cwd. A path outside every "
            "configured root is fatal (exit 128). Like git ls-files, a path that matches "
            "nothing prints nothing and is not an error."
        ),
    )
    modes = ls.add_mutually_exclusive_group()
    modes.add_argument("--ignored", action="store_true", help="on-disk includable files excluded by a rule")
    modes.add_argument("--others", action="store_true", help="on-disk includable files not excluded and not queued")
    modes.add_argument("--stage", action="store_true", help="every queue row with its status")
    modes.add_argument(
        "--links", action="store_true",
        help="inside a notebook: each resource as label, path and openable URL (empty when none), tab separated",
    )
    ls.add_argument(
        "--json", action="store_true",
        help="with --links: one JSON object per line (label, path, uri, url, origins) instead of the tab-separated rows",
    )
    ls.add_argument(
        "paths", nargs="*", metavar="<path>",
        help="limit the listing to files under these paths (a directory or a file), absolute or relative to cwd",
    )
    ls.set_defaults(handler=cmd_ls_files)

    origin = sub.add_parser(
        "origin",
        help="add, remove or make primary an origin of a resource (D97); writes the provenance only",
        description=(
            "Change the origins of one resource (its label, e.g. Resource-3) in the notebook the working directory is "
            "in. --add URI records an external origin (a <connector>+<absolute URL> or a plain http, https or file URI; "
            "--primary makes it the first origin), --remove URI drops one (the last origin is never removed), and "
            "--primary URI moves a recorded origin to the front, and --update URI sets the title, parent and accessed-at "
            "of a recorded external origin. Works on a resource whose file is gone, without "
            "restoring it. Nothing is copied and no commit runs."
        ),
    )
    origin.add_argument("label", metavar="<label>", help="the resource's label, e.g. Resource-3")
    origin.add_argument("--add", metavar="URI", help="record URI as an external origin of the resource")
    origin.add_argument("--remove", metavar="URI", help="drop the origin URI from the resource")
    origin.add_argument(
        "--primary", nargs="?", const=True, default=None, metavar="URI",
        help="make the origin URI the primary one; with --add and no URI, make the added origin primary",
    )
    origin.add_argument(
        "--update", metavar="URI",
        help="set --title, --parent and/or --accessed-at on the recorded external origin URI (its URI stays)",
    )
    origin.add_argument("--parent", metavar="URI", help="with --add or --update: the item this one belongs to (D72)")
    origin.add_argument("--title", help="with --add or --update: the title the system gives the item")
    origin.add_argument(
        "--accessed-at",
        help="with --add or --update: when the item was read (ISO-8601 with a UTC offset; --add defaults to now)",
    )
    origin.set_defaults(handler=cmd_origin)

    migrate_origins_cmd = sub.add_parser(
        "migrate-origins",
        help="rewrite the external origins of this host's notebooks to the <connector>+<url> form (LF-8, D97)",
        description=(
            "Read a map (TSV, one old<TAB>new pair per line) and rewrite each matching external origin in the provenance "
            "file of every notebook on this host (crawl roots and registered notebooks). Dry-run by default; --apply "
            "writes. A collision (the new URI is already an origin of the copy, or two old URIs share one new) is "
            "reported and skipped. Nothing is copied and no commit runs."
        ),
    )
    migrate_origins_cmd.add_argument("--map", required=True, metavar="FILE", help="the TSV map: old<TAB>new per line")
    migrate_origins_cmd.add_argument("--apply", action="store_true", help="write the rewritten provenance files")
    migrate_origins_cmd.set_defaults(handler=cmd_migrate_origins)

    status = sub.add_parser(
        "status",
        help="queue counts and Qdrant point counts (mirrors git status)",
        description=(
            "Inside a notebook, with no option: list the notebook's files with their labels and outcomes, and the "
            "files not indexed and why. Otherwise: show queue counts and Qdrant point counts, the same display as "
            "utils/rag_status.py."
        ),
    )
    status.add_argument("--user", metavar="OWNER", help="filter counts by owner (e.g. <owner>)")
    status.add_argument("--ignored", action="store_true", help="also list ignored files with retry count and reason")
    status.set_defaults(handler=cmd_status)

    init_cmd = sub.add_parser(
        "init",
        help="create a notebook folder in --dir and publish it to the registry",
        description=(
            "Create the notebook folder with .ragnart/project.toml, resources/, collateral/ and inbox/, and publish its "
            "record to the registry. Give exactly one of --dir and --folder: --dir <dir> creates the folder <dir>/<name>; "
            "--folder <path> creates exactly <path> as the notebook folder (its parent must exist, and <path> must not). "
            "A relative path is resolved against the working directory. The owner is the one the crawl root of ragnart.yaml "
            "that holds the folder maps to; when no crawl root holds it, the one user in ragnart.yaml owns it. "
            "Nothing is indexed: use `ragnart add` and then `ragnart commit`. With --from the folder is a fork of "
            "another notebook, and the fork's copies are committed at once."
        ),
    )
    init_cmd.add_argument("name", metavar="<name>", help="the notebook's name: no '/' and no ':'")
    location = init_cmd.add_mutually_exclusive_group(required=True)
    location.add_argument(
        "--dir", metavar="<dir>",
        help="the directory the notebook folder <name> is created in (a relative path: against the working directory)",
    )
    location.add_argument(
        "--folder", metavar="<path>",
        help="the exact notebook folder to create (a relative path: against the working directory); its parent must "
             "exist and the path must not",
    )
    init_cmd.add_argument(
        "--from", dest="source", metavar="<notebook>", default=None,
        help=(
            "fork a notebook: its folder, or its name on this host's registry (the notebook must be on this host). "
            "Its resources, their labels and provenance, its settings and tags are copied, and the fork is committed"
        ),
    )
    init_cmd.add_argument(
        "--with-drafts", action="store_true", help="with --from: copy the source's drafts/ too",
    )
    init_cmd.add_argument(
        "--with-collateral", action="store_true", help="with --from: copy the source's collateral/ too",
    )
    init_cmd.set_defaults(handler=cmd_init)

    add_cmd = sub.add_parser(
        "add",
        help="copy files or folders into the notebook's resources/, and commit them",
        description=(
            "Copy each file (or each folder's files, with their layout) into resources/ of the notebook the working "
            "directory is in. A file the notebook already holds is matched first by its URI (--origin or --page-url), "
            "then by its bytes, or for a text file by its normalised text: 'already present' (same bytes), 'origin "
            "added' (the URI becomes a further origin of that resource), 'updated' (the URI's resource gets the new "
            "bytes, under its label). A file that matches nothing is copied, with a label and its provenance; a "
            "different file at a name already in use is refused. Unless --no-commit is given, the copies are then "
            "committed. A web page is added with --page-url and --fetched-at, one saved file at a time."
        ),
    )
    add_cmd.add_argument(
        "paths", nargs="*", metavar="<path>",
        help="files or folders to copy into the notebook; outside a notebook, with --origin, at most one file",
    )
    add_cmd.add_argument(
        "--registry", metavar="NAME",
        help="the registry to submit to, outside a notebook (with --origin); default: the client card's sole registry",
    )
    add_cmd.add_argument(
        "--no-commit", action="store_true",
        help="copy and record the files, but do not submit them to the registry (run `ragnart commit` later)",
    )
    add_cmd.add_argument("--page-url", metavar="URL", help="the URL of the web page the one saved file came from")
    add_cmd.add_argument(
        "--fetched-at", metavar="TIME", help="when the page was fetched, as an ISO-8601 time with a UTC offset",
    )
    add_cmd.add_argument(
        "--origin", metavar="URI",
        help="the URI of the external system the one file came from, e.g. mail://...; its scheme must be allowed by "
        "the registry's external_origins.schemes",
    )
    add_cmd.add_argument("--parent", metavar="URI", help="the URI of the item the external file belongs to (with --origin)")
    add_cmd.add_argument("--title", metavar="TEXT", help="the file's title in the external system (with --origin)")
    add_cmd.add_argument(
        "--accessed-at", metavar="TIME",
        help="when the file was read from the external system, as an ISO-8601 time (with --origin; default: now)",
    )
    add_cmd.add_argument(
        "--primary", action="store_true",
        help="make --origin the primary origin of the file it matches: the one citations use (with --origin): a new "
        "origin goes first, an origin already held moves to the front",
    )
    add_cmd.add_argument(
        "--url", metavar="LINK",
        help="the http(s) link to write as a .url resource in the notebook; exclusive with <path>, --origin and "
        "--page-url",
    )
    add_cmd.add_argument(
        "--name", metavar="<file>.url",
        help="the resource's file name under resources/ (with --url); default: derived from --title or the link",
    )
    add_cmd.add_argument(
        "--non-cached", action="store_true",
        help="keep each <path> or URI as a pointer (.ptr) holding its origin instead of a copy; the origin is fetched by "
        "commit and at commit --refresh. A <path> is a file (not in the inbox, dropped items or a temporary folder); a "
        "URI is one a connector claims. Exclusive with --origin, --page-url, --fetched-at, --parent, --primary and --url",
    )
    add_cmd.set_defaults(handler=cmd_add)

    commit_cmd = sub.add_parser(
        "commit",
        help="submit the notebook's files to the registry and record each outcome",
        description=(
            "Submit the notebook's new, changed and missing files to the registry under ragnart:// keys, wait for each "
            "outcome, record it in .ragnart/index.json, and delete the registry items of files that are gone. A .url "
            "resource is submitted like any other file: when it is new, changed or missing from the registry, and a refused "
            "one only when its pointer changes. With --refresh every .url resource is submitted again, so the registry "
            "checks each target (a changed target is indexed again). "
            "Exit 1 when a file was refused or failed. Exit 75 when another commit of this notebook holds its lock "
            "(.ragnart/commit.lock); a commit never waits for the scheduled NAS run."
        ),
    )
    commit_cmd.add_argument(
        "--refresh", action="store_true",
        help=(
            "fetch again every resource whose origin can be fetched: each cached resource with a refresh URI (a changed "
            "origin replaces its copy under the same label), each non-cached pointer, and resubmit every resources/ .url, "
            "so the registry checks each link's target again (D92(d)). A failed fetch keeps the last copy and is reported "
            "missing (exit 1) or stale (exit 0)"
        ),
    )
    commit_cmd.set_defaults(handler=cmd_commit)

    promote_cmd = sub.add_parser(
        "promote",
        help="make a draft in drafts/ into collateral/, and commit that one file",
        description=(
            "Promote a draft under drafts/ into collateral/. A Markdown draft's snapshot gets its ragnart_label in the front "
            "matter and goes through the format check. Any other registry-supported type is copied byte for byte, with its "
            "label only in the index and the provenance. A .url draft is not promoted directly: download a snapshot of its "
            "target and promote that. The draft itself is not changed, its provenance records the draft, and only that file "
            "is committed. A promote is a one-off copy: the collateral "
            "file is then the operator's, and nothing links it to the draft. An existing collateral file is refused unless "
            "--replace is given; a replaced file keeps its label, so updating a collateral file from a draft is a promote "
            "onto its name with --replace. A snapshot the format check refuses is taken back out, and the previous "
            "collateral file is restored. Exit 1 when the draft is refused or the commit was not clean; exit 75 when another "
            "commit holds the notebook's lock."
        ),
    )
    promote_cmd.add_argument(
        "draft", metavar="drafts/<file>",
        help="the draft to promote: a file under the notebook's drafts/ of a registry-supported type (not a .url)",
    )
    promote_cmd.add_argument(
        "--as", dest="as_name", metavar="NAME",
        help="the collateral file name to promote to, in collateral/ (default: the draft's own file name)",
    )
    promote_cmd.add_argument(
        "--replace", action="store_true",
        help="overwrite an existing collateral file (it keeps its label)",
    )
    promote_cmd.set_defaults(handler=cmd_promote)

    mv_cmd = sub.add_parser(
        "mv",
        help="move a notebook file within its content folder, or the notebook folder, then commit",
        description=(
            "Move a file under resources/ or collateral/ to a new name, or into another folder of the same content "
            "folder, then commit it: its label is kept, and the registry gets it under its new key. A move between "
            "resources/ and collateral/ is refused (copy it and commit). A file under drafts/ (a draft, or a .url "
            "draft) is renamed within drafts/ with no commit, and its target-time record follows it; a move from "
            "drafts/ to a content folder is refused (promote the draft). Given the notebook folder itself, the "
            "notebook moves to <dst> (on the same filesystem; a cross-filesystem move is refused) and is committed "
            "at its new place, its keys unchanged; the project-memory hand step is printed, since ragnart does not "
            "touch ~/.claude. --name renames the notebook folder (only when <src> is the notebook folder): the name is "
            "given by the flag alone, never taken from <dst>, and <dst> may be left out to rename in place. The "
            "registry refuses a name another project holds; the move is then undone. Exit 1 on a refusal or when the "
            "commit was not clean; exit 75 when another commit holds the notebook's lock (checked before anything moves). "
            "A move refuses (exit 1, nothing moved) while resources/ or collateral/ holds a change outside the move: a "
            "new, changed or vanished file, listed by path. Run `ragnart commit` first, or pass --commit-all to commit "
            "those changes with the move (only on the operator's say-so). A folder move or rename with no such change "
            "commits publish-only."
        ),
    )
    mv_cmd.add_argument(
        "src", metavar="<src>", help="a file under resources/, collateral/ or drafts/, or the notebook folder",
    )
    mv_cmd.add_argument(
        "dst", metavar="<dst>", nargs="?",
        help="the new path, or an existing folder of the same folder (a file keeps its name); a draft stays in drafts/; "
             "may be left out only with --name",
    )
    mv_cmd.add_argument(
        "--name", metavar="<new>", default=None,
        help="rename the notebook to <new> (its scope term becomes name:<new>); only when <src> is the notebook folder",
    )
    mv_cmd.add_argument(
        "--commit-all", action="store_true", default=False,
        help="let the move commit the notebook's other pending changes (new, changed or vanished files under "
             "resources/ and collateral/) too; without it a move with such changes is refused and lists them",
    )
    mv_cmd.set_defaults(handler=cmd_mv)

    rm_cmd = sub.add_parser(
        "rm",
        help="stop indexing a notebook file or folder by adding its rule to the .ragignore beside it",
        description=(
            "Append '/<name>' (or '/<name>/' for a folder) to the .ragignore in the target's own folder, so the file "
            "or folder is no longer part of the notebook. Nothing is deleted. An indexed path is removed from the "
            "registry by the next commit; status shows it as 'removed, pending commit' until then. The path must lie "
            "under resources/ or collateral/. Exit 1 on a refusal."
        ),
    )
    rm_cmd.add_argument("path", metavar="<path>", help="a file or folder under resources/ or collateral/")
    rm_cmd.set_defaults(handler=cmd_rm)

    remove_cmd = sub.add_parser(
        "remove",
        help="remove one submitted item from a registry, by its URI (outside a notebook)",
        description=(
            "Ask the registry named in the client card to remove the item that `ragnart add --origin` submitted under "
            "this URI. The item's key is the URI, as add printed it. The removal is authenticated as the endpoint source "
            "the card names for the URI's connector. Works anywhere, not only inside a notebook; `ragnart rm` is the "
            "notebook's own verb. Exit 1 on a refusal."
        ),
    )
    remove_cmd.add_argument("--origin", required=True, metavar="URI", help="the URI of the item to remove")
    remove_cmd.add_argument(
        "--registry", metavar="NAME",
        help="the registry the item was submitted to; default: the client card's sole registry",
    )
    remove_cmd.set_defaults(handler=cmd_remove)

    drop_cmd = sub.add_parser(
        "drop",
        help="move an inbox item or a resource into .ragnart/dropped/ (a resource is then committed)",
        description=(
            "Move inbox/<item> or a resource under resources/ into .ragnart/dropped/, with a sidecar that keeps its "
            "origins. A resource loses its label's index item and provenance and is committed, so its chunks leave the "
            "index; its label is not reused. A dropped item can be restored with `ragnart add .ragnart/dropped/<item>` "
            "until gc removes it after 7 days. A name ending in .json is refused. Exit 1 on a refusal (a path that is "
            "not an inbox item or an indexed resource, a file that is gone, a dropped item of that name) or when the "
            "commit was not clean; exit 75 when another commit holds the lock (checked before anything moves)."
        ),
    )
    drop_cmd.add_argument("path", metavar="<path>", help="an inbox/ item, or a resources/ file that is indexed")
    drop_cmd.set_defaults(handler=cmd_drop)

    observe_cmd = sub.add_parser(
        "observe",
        help="record a resource's or a draft's target time, as the harness read it",
        description=(
            "Record the target's last-modified time (and its version tag, when it has one) of a resources/ file with "
            "an external or page origin, or a .url, or of a drafts/ .url, as the harness read it over MCP. The time is "
            "trusted as given, as with add --origin's --accessed-at. A commit of a .url resource whose target a connector "
            "claims is overwritten by the commit that submits it (a new or changed pointer, or commit --refresh). Exit 1 on a refusal (a path that is neither an indexed resource nor a draft, a "
            "resource with no external or page origin and no .url, a local draft, an unparsable time); exit 75 when another "
            "commit holds the lock."
        ),
    )
    observe_cmd.add_argument("path", metavar="<path>", help="a resources/ file or a drafts/ .url")
    observe_cmd.add_argument(
        "--modified-at", metavar="TIME", required=True,
        help="the target's last-modified time, as an ISO-8601 time with a UTC offset",
    )
    observe_cmd.add_argument("--version", metavar="V", help="the target's version tag (an ETag or change tag)")
    observe_cmd.set_defaults(handler=cmd_observe)

    gc_cmd = sub.add_parser(
        "gc",
        help="remove the notebook's expired inbox items and dropped items",
        description=(
            "Delete the inbox items older than the notebook's inbox_expiry_days (project.toml, default 30) and the "
            "dropped items older than 7 days, with their sidecars. Ages count from the captured or dropped time in the "
            "sidecar, else from the file's modification time. gc also runs at the start of every commit, so this "
            "command is for a notebook that is not committed. Exit 75 when another commit holds the lock."
        ),
    )
    gc_cmd.set_defaults(handler=cmd_gc)

    capture_cmd = sub.add_parser(
        "capture",
        help="fetch a web page into the notebook's inbox/ (no label, no commit)",
        description=(
            "Fetch <url> (http or https only) into inbox/ through the web connector of the configuration (its "
            "web_connector hosts and exclude_hosts apply). The connector's output is kept as it was fetched: an HTML "
            "page is kept as raw .html, a PDF as .pdf, any other type under its own suffix, with no conversion. A "
            "sidecar .ragnart/inbox/<name>.json records the origin. A second capture of the same URL replaces the item "
            "and restarts its expiry. Nothing is indexed until `ragnart add inbox/<name>` keeps it. The page is "
            "untrusted data. Exit 1 when the URL is refused or the fetch fails (the message says why), "
            "75 "
            "when another commit holds the lock."
        ),
    )
    capture_cmd.add_argument("url", metavar="<url>", help="the http or https address of the page or document")
    capture_cmd.set_defaults(handler=cmd_capture)

    note_cmd = sub.add_parser(
        "note",
        help="save the operator's own note into resources/ and commit it",
        description=(
            "Save a Markdown note into resources/, named from its first heading (else note-<UTC time>.md), with origin "
            "kind note, then commit it. Write a note only from the operator's own words, never from the agent's "
            "conclusions. The text is <file> (.md, .markdown or .txt, at most 1 MiB) or '-' for standard input. Text "
            "the notebook already holds (same bytes or same normalised text) is reported as already present, and "
            "nothing is written. Exit codes are add's."
        ),
    )
    note_cmd.add_argument("source", metavar="<file|->", help="a Markdown or plain text file, or - for standard input")
    note_cmd.set_defaults(handler=cmd_note)

    fsck_cmd = sub.add_parser(
        "fsck",
        help="report what does not agree between the notebook, its index and its registry record (read only)",
        description=(
            "Check the notebook the working directory is in: files without an index item, items without a file, "
            "orphan provenance, label counters, the registry's record of the notebook and its item count. Each finding "
            "names the command or edit that fixes it. Nothing is changed. Exit 1 when there are findings, 3 when the "
            "registry did not answer (its checks are skipped), 0 when clean."
        ),
    )
    fsck_cmd.set_defaults(handler=cmd_fsck)

    where_cmd = sub.add_parser(
        "where",
        help="name the notebook the working directory is in, or the notebook called <name> on a registry",
        description=(
            "Print labelled lines: notebook: <name>, folder: <path>, index registry: <registry>, host registry: "
            "<this host's registry>, grounding: <strict|open>. With no argument, the notebook the working directory is "
            "in. With <name> [@<registry>], the notebook of that name on the registry (default: this host's registry); "
            "when its folder is on this host the same five lines are printed, otherwise the folder line reads "
            "'folder: not on this host (registered at <path> on source <id>)' and the grounding is strict. --json "
            "prints one JSON object with the same fields instead (keys: notebook, folder, index_registry, scope as a "
            "list, host_registry, grounding). Exit 1 when "
            "the directory is not in a notebook, or the name is not found or the registry is not on the card; exit 3 "
            "when the registry does not answer."
        ),
    )
    where_cmd.add_argument(
        "words", nargs="*", metavar="<name> [@<registry>]",
        help="a notebook name, and optionally one @<registry> (default this host's registry); none for the working directory",
    )
    where_cmd.add_argument("--json", action="store_true", help="print one JSON object instead of the labelled lines")
    where_cmd.set_defaults(handler=cmd_where)

    collateral_cmd = sub.add_parser(
        "collateral",
        help="read the notebook's collateral (`show`), check its links (`check`), or confirm an item fresh (`confirm`)",
        description=(
            "The notebook's collateral (the files under collateral/): show reads it; check verifies that every label in "
            "it is a link to its target; confirm records a freshness decision."
        ),
    )
    collateral_sub = collateral_cmd.add_subparsers(dest="collateral_command", required=True, metavar="<action>")
    collateral_show_cmd = collateral_sub.add_parser(
        "show",
        help="print the collateral items, their state, and whether each is fresh",
        description=(
            "Print, for each collateral item, one status line, [ragnart · <registry> · <notebook> · summary from "
            "<file> (<label>) · committed|uncommitted · fresh|stale (N resources changed since <time>: <labels>)], "
            "then the item's full text; the status line is the only boundary between items. A collateral item is stale "
            "when a resource it cites changed or was removed since it was validated; resources it does not cite never "
            "make it stale (D79). With no argument every collateral item is shown, in label order; with a label or "
            "path, that item alone. Needs no configuration, except with --notebook NAME: that reads this host's "
            "configuration and client card, and shows the named notebook of this host's registry when its folder is on "
            "this host (refused otherwise)."
        ),
    )
    collateral_show_cmd.add_argument(
        "choice", nargs="?", default=None, metavar="<label-or-path>",
        help="a collateral label (Collateral-1) or a path relative to the notebook (collateral/summary.md)",
    )
    collateral_show_cmd.add_argument(
        "--notebook", default=None, metavar="NAME",
        help="show the collateral of the notebook called NAME on this host's registry, not the working directory's; "
             "refused when it is not found or its folder is not on this host",
    )
    collateral_show_cmd.set_defaults(handler=cmd_collateral_show)
    collateral_check_cmd = collateral_sub.add_parser(
        "check",
        help="check the collateral's links: every label a link to its target (exit 1 with findings)",
        description=(
            "Check the collateral under collateral/ (every file, indexed or not, or the one a collateral label or path "
            "names). Every Resource-N and Collateral-N must be a link [Resource-N](<target>) whose target is the "
            "resource's file or the collateral file (D78: never its page URL); the YAML front matter and one plain "
            "Coverage line "
            "(Coverage: Resource-1–Resource-12, Resource-15) are exempt; a bold **Coverage:** line and a range written "
            "with an ellipsis (…) are findings, the fix naming the plain line or the en dash (–). Prints nothing and exits 0 when clean; otherwise "
            "one row per file with findings, then each finding as 'line N: text → exact replacement (reason)', and "
            "exits 1. Needs no configuration and no registry."
        ),
    )
    collateral_check_cmd.add_argument(
        "choice", nargs="?", default=None, metavar="<label-or-path>",
        help="a collateral label (Collateral-1) or a path relative to the notebook (collateral/summary.md); default every file",
    )
    collateral_check_cmd.set_defaults(handler=cmd_collateral_check)
    collateral_confirm_cmd = collateral_sub.add_parser(
        "confirm",
        help="confirm one committed collateral item fresh after its resources changed (takes the commit lock)",
        description=(
            "Confirm one collateral item fresh: its validated_at is reset to now, and the line printed names the resources "
            "that had changed since it was validated. Refused (exit 1, 'commit it instead') unless the file is committed "
            "with its current content, so an edited file is committed first, not confirmed. Takes the notebook's commit "
            "lock, as commit does: exit 75 when another commit or confirm holds it. Needs no configuration and no registry."
        ),
    )
    collateral_confirm_cmd.add_argument(
        "choice", metavar="<label-or-path>",
        help="a collateral label (Collateral-1) or a path relative to the notebook (collateral/summary.md)",
    )
    collateral_confirm_cmd.set_defaults(handler=cmd_collateral_confirm)

    search_cmd = sub.add_parser(
        "search",
        help="ask the registries named with @ (from the client card), one block per registry",
        description=(
            "Search the registries named with @ words: @<name> for one registry on the client card, @all for every "
            "registry on it. Each @ word is read literally; several are allowed. Options may come before, between or "
            "after the words. A search with no @ word is refused, "
            "and the refusal lists the card's registries: there is no default registry. The other words, joined, are "
            "the query. The scope defaults to `all` when no --scope is given. Each registry is asked in parallel: "
            "one block per registry, in the order named (@all in card order), with a status line that shows the "
            "scope the registry applied and its good_hits count. Only the first good_hits hits are evidence; the "
            "rest are marked. Exit 0 when every named registry answered, 3 when one did not. Reads only the client "
            "card (RAGNART_CLIENT_CARD, or ~/.ragnart/client.yaml); needs no ragnart.yaml."
        ),
    )
    search_cmd.add_argument(
        "words", nargs="*", metavar="@registry|word",
        help="@<name> or @all names the registries; the other words are the query",
    )
    search_cmd.add_argument(
        "--scope", action="append", metavar="TERM",
        help="a scope term: all, name:<notebook>, source:<id>, tag:<key>=<value>, <source>:<path>, or label:<label> "
             "(with a project term); repeatable. "
             "Default: all, when no --scope is given",
    )
    search_cmd.add_argument("--top-k", type=int, default=5, metavar="N", help="hits per registry (default 5)")
    search_cmd.add_argument(
        "--file-types", action="append", metavar="TYPE", help="restrict to a file type; repeatable",
    )
    rerank_group = search_cmd.add_mutually_exclusive_group()
    rerank_group.add_argument(
        "--rerank", dest="rerank", action="store_true", default=None,
        help="ask for cross-encoder reranking (needed for good_hits)",
    )
    rerank_group.add_argument(
        "--no-rerank", dest="rerank", action="store_false", help="ask for no reranking (good_hits is then 0)",
    )
    search_cmd.add_argument(
        "--max-hits-per-source", type=int, default=None, metavar="N",
        help="cap the hits from any one source (default: the registry's configured cap)",
    )
    search_cmd.add_argument("--json", action="store_true", help="print one JSON object instead of the blocks")
    search_cmd.add_argument(
        "--timeout-connect", type=_positive_seconds, default=search_client.CONNECT_TIMEOUT_S, metavar="SECONDS",
        help="connect timeout per registry (default 3)",
    )
    search_cmd.add_argument(
        "--timeout", type=_positive_seconds, default=search_client.READ_TIMEOUT_S, metavar="SECONDS",
        help="read timeout per registry (default 30)",
    )
    search_cmd.set_defaults(handler=cmd_search)
    # main() parses `search` through this parser alone, so its options may sit before, between or after the words.
    parser.intermixed_parsers = {"search": search_cmd}

    registries_cmd = sub.add_parser(
        "registries",
        help="check each registry on the client card: reachable, secret accepted, name, models, sources, notebooks",
        description=(
            "For each registry on the client card, GET /v1/info and /v1/projects live: reachable or not, whether its "
            "secret is accepted (401 otherwise), whether the name it reports matches the card's key (a mismatch is a "
            "warning), its pipeline and models, its sources and its notebooks. Exit 0 when every registry answered, "
            "3 when one did not. Reads only the client card."
        ),
    )
    registries_cmd.add_argument("--json", action="store_true", help="print one JSON object instead of the blocks")
    registries_cmd.add_argument(
        "--names", action="store_true",
        help="print only the card's registry names, one per line, with no request made (offline; --json adds urls)",
    )
    registries_cmd.set_defaults(handler=cmd_registries)

    capabilities_cmd = sub.add_parser(
        "capabilities",
        help="say which operations on one item are available on this host, and what enables each",
        description=(
            "For one item, a local file (a .url shortcut is read to its target) or a URI, print each operation (read, "
            "edit, live_edit, render, fetch, observe) as available or not available on this host, with the detail that "
            "says why. A connector on this host enables an operation for an item type through its capability entry on "
            "the client card; the harness's native tools enable read and edit on Markdown and text, the same model. "
            "fetch comes from the connector that claims a URI; observe is available for a URI, as ragnart observe. "
            "A cli provider is checked on PATH, a skill provider by its folder, an mcp provider is not checked. The "
            "connectors are the configuration's (--config, RAGNART_CONFIG, or the pointer file, when one resolves) merged "
            "with the client card's (RAGNART_CLIENT_CARD, or ~/.ragnart/client.yaml); the capability entries come from the "
            "card only. Exit 0 when the item resolves, 1 when no connector claims the URI. With no configuration and no "
            "card, only the native tools and the web connector's default hosts apply, and neither file is needed."
        ),
    )
    capabilities_cmd.add_argument(
        "target", metavar="<path|uri>", help="a local file, a .url shortcut, or a URI a connector claims",
    )
    capabilities_cmd.add_argument("--json", action="store_true", help="print one JSON object instead of the lines")
    capabilities_cmd.add_argument(
        "--config",
        metavar="PATH",
        default=None,
        help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path); optional for this command",
    )
    capabilities_cmd.set_defaults(handler=cmd_capabilities)

    types_cmd = sub.add_parser(
        "types",
        help="list the file types: the parser, whether this host's registry accepts each, its connector and operations",
        description=(
            "One line per known file type (the core's table, the capability): the parser that reads it (docling, image, "
            "html, ipynb, jsonl, url or text; any other extension is read as text), whether this host's registry accepts "
            "it (the registry's intake policy, include_extensions), the connector whose capability entry on the client card "
            "names it, and the operations this host enables for it. The policy is read from the configuration (--config, "
            "RAGNART_CONFIG, or the pointer file) when one resolves; otherwise from GET /v1/info of the registry named by "
            "--registry, or of the card's one registry. The connectors are the card's capability entries, merged as "
            "`ragnart capabilities` merges them."
        ),
    )
    types_cmd.add_argument("--json", action="store_true", help="print one JSON object instead of the table")
    types_cmd.add_argument(
        "--registry",
        metavar="NAME",
        default=None,
        help="the card's registry whose /v1/info gives the policy when no configuration resolves "
             "(default: the card's one registry)",
    )
    types_cmd.add_argument(
        "--config",
        metavar="PATH",
        default=None,
        help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path); optional for this command",
    )
    types_cmd.set_defaults(handler=cmd_types)

    # Every command except `where`, `collateral`, `search` and `registries` reads the configuration, so each of them
    # takes --config. `where` and `collateral show` stay config-free: they read only the notebook folder, and work with
    # neither --config nor RAGNART_CONFIG set. `search` and `registries` read only the client card, so they take no
    # --config either. `capabilities` takes --config itself (optional: it runs without one).
    for name, subparser in sub.choices.items():
        if name in ("where", "collateral", "search", "registries", "capabilities", "types"):
            continue
        subparser.add_argument(
            "--config",
            metavar="PATH",
            default=None,
            help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)",
        )

    return parser


def _parse(parser: argparse.ArgumentParser, argv: list[str] | None) -> argparse.Namespace:
    """
    Parse the command line. argparse ends a `nargs="*"` positional at the first option, so `search` is parsed by its
    own parser with parse_intermixed_args: its options work before, between and after the @ and query words. Every
    other command is parsed as before.
    """
    words = list(sys.argv[1:] if argv is None else argv)
    if words[:1] == ["search"]:
        namespace = argparse.Namespace(command="search")
        return parser.intermixed_parsers["search"].parse_intermixed_args(words[1:], namespace)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """
    Run one command and return its exit code. The console script passes this to sys.exit.

    Fatal errors are reported on stderr and return 128, so the caller never sees a traceback
    for an expected failure.

    `--version` as the first word is answered before any parsing or configuration is read: it prints
    `ragnart <short-sha>` (see ragnart_version) and returns 0.
    """
    words = list(sys.argv[1:] if argv is None else argv)
    if words[:1] == ["--version"]:
        print(f"ragnart {ragnart_version()}")
        return 0
    parser = build_parser()
    args = _parse(parser, argv)
    try:
        return args.handler(args)
    except FatalError as exc:
        print(f"ragnart: fatal: {exc}", file=sys.stderr)
        return EXIT_FATAL
    except ConfigError as exc:
        # The configuration is missing (no --config and no RAGNART_CONFIG), unreadable, or lacks a required key.
        print(f"ragnart: fatal: config: {exc}", file=sys.stderr)
        return EXIT_FATAL
    except ValueError as exc:
        # Raised by scanner.include_extensions_from_config for a stale or missing key.
        print(f"ragnart: fatal: config: {exc}", file=sys.stderr)
        return EXIT_FATAL
    except RegistryIdentityError as exc:
        # A database (the queue or the store) belongs to another registry, or carries no identity yet. Refused, not read.
        print(f"ragnart: fatal: identity: {exc}", file=sys.stderr)
        return EXIT_FATAL
    except sqlite3.Error as exc:
        print(f"ragnart: fatal: queue database: {exc}", file=sys.stderr)
        return EXIT_FATAL
    except notebook.NotebookError as exc:
        # A notebook command that could not run, or a folder the notebook logic refused. Nothing was left half-done.
        print(f"ragnart: refused: {exc}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    except RegistryError as exc:
        print(f"ragnart: refused: the registry answered: {exc}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    except httpx.TransportError as exc:
        print(f"ragnart: refused: the registry could not be reached: {exc}", file=sys.stderr)
        return EXIT_NOTEBOOK_REFUSED
    except BrokenPipeError:
        # The reader went away, as with `ragnart ls-files | head`. Point stdout at
        # devnull so the interpreter's final flush does not print a second error.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
