"""
NFS filesystem scanner — discovers files and populates the ingestion queue.

Used by:
  - utils/rag_sync_nfs.py  (CLI invocation; run by the instance's ingestion wrapper, see example/registry/)
  (The orchestrator's POST /v1/rag/ingest/sync was removed 2026-11-04: the RAG
  state DB must only be opened from one host. See main.py's RAG SEARCH ENDPOINT note.)

Inclusion rules come from config["rag"]["scanner"]["include_extensions"] in
ragnart.yaml. Exclusion rules come from the global file named by rag.global_ragignore
(when it is set) and from per-directory .ragignore files; both are applied by ragnart/ragignore.py.

ragnart.yaml must not carry the removed exclude_dir_names, exclude_dir_suffixes
or exclude_file_patterns keys. A config that still has one of them raises
ValueError, so a stale exclusion is never silently ignored.
"""

from __future__ import annotations

import logging
import os
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

from .hashing import hash_file
from .opencode_client import get_json, load_password
from .projects import parse_project_toml
from .ragignore import RagIgnoreMatcher, global_ragignore_path
from .catalogue import (
    CONNECTOR_CLAUDE_CODE,
    CONNECTOR_FILESYSTEM,
    admission_for_connector,
    source_id_for_key,
)
from .state import StateDB

logger = logging.getLogger(__name__)

# The directory that marks a ragnart project, and the marker file inside it.
# The directory is never walked as content: its files are configuration, not documents.
RAGNART_DIRNAME = ".ragnart"
PROJECT_MARKER_FILENAME = "project.toml"


# The ragnart.yaml keys that exclusions used to live in. Exclusions now live in
# the global rag.global_ragignore file and per-directory .ragignore files. A config that still sets
# one of these keys is refused.
_REMOVED_EXCLUDE_KEYS = ("exclude_dir_names", "exclude_dir_suffixes", "exclude_file_patterns")


# ---------------------------------------------------------------------------
# Inclusion helper
# ---------------------------------------------------------------------------

def is_includable(path: str, include_exts: frozenset[str]) -> bool:
    """
    True if the file's extension is on the include whitelist (case-insensitive).

    This is the inclusion half of the scanner's rules only. Exclusion rules
    (the rag.global_ragignore file and .ragignore files) are not applied here. Callers that
    need them use RagIgnoreMatcher as well.
    """
    return Path(path).suffix.lower() in include_exts


def include_extensions_from_config(config: dict) -> frozenset[str]:
    """
    Return rag.scanner.include_extensions as a frozenset.

    Raises ValueError when rag.scanner is missing, when it still sets a removed
    exclusion key, or when include_extensions is missing. Shared by scan_nfs_roots
    and the read-only CLI, so both refuse the same configs.
    """
    scanner_cfg = config.get("rag", {}).get("scanner")
    if not scanner_cfg:
        raise ValueError(
            "ragnart.yaml is missing the 'rag.scanner' section. "
            "Add include_extensions."
        )

    # Exclusion keys moved to ignore files. A stale key would be silently
    # ignored, so refuse to run until it is removed.
    stale = [k for k in _REMOVED_EXCLUDE_KEYS if k in scanner_cfg]
    if stale:
        raise ValueError(
            f"ragnart.yaml rag.scanner still sets removed exclusion key(s): {', '.join(stale)}. "
            "Exclusions now live in the rag.global_ragignore file and per-directory .ragignore files. "
            "Remove these keys from ragnart.yaml."
        )

    _REQUIRED = ("include_extensions",)
    missing = [k for k in _REQUIRED if k not in scanner_cfg]
    if missing:
        raise ValueError(
            f"ragnart.yaml rag.scanner is missing required key(s): {', '.join(missing)}"
        )

    return frozenset(scanner_cfg["include_extensions"])


def nfs_roots_from_config(
    config: dict,
    user_filter: str | None = None,
) -> list[tuple[str, str]]:
    """
    Return (nfs_root_path, owner) pairs from the 'users' and 'shared' config sections.

    The order is the config order: per-user roots first, then shared roots.
    If user_filter is set, only that owner's roots are returned and shared roots
    are left out.
    """
    roots_to_scan: list[tuple[str, str]] = []  # (nfs_root_path, owner)

    for _email, cfg in config.get("users", {}).items():
        owner = cfg["owner"]
        if user_filter and owner != user_filter:
            continue
        for root in cfg.get("nfs_roots", []):
            roots_to_scan.append((root, owner))

    # Shared roots are included unless we're filtering to a specific user
    if not user_filter:
        shared = config.get("shared", {})
        for root in shared.get("nfs_roots", []):
            roots_to_scan.append((root, shared["owner"]))

    return roots_to_scan


# ---------------------------------------------------------------------------
# Admission (governance, design §2.4.2): shared by both walks
# ---------------------------------------------------------------------------

def _is_under(path: str, base: str) -> bool:
    """True when path equals base or lies beneath it. Whole path components are compared, never text prefixes."""
    base = base.rstrip(os.sep)  # '/' becomes '', so every absolute path lies under it
    return path == base or path.startswith(base + os.sep)


class _Target(NamedTuple):
    """A real path of the admission policy: its text, and the identity of the object it names (None when absent)."""

    real: str
    stat: os.stat_result | None


class _Admission:
    """
    The admission policy of one source, prepared once per walk (design §2.4.2).

    The real roots and the denied real paths are resolved and stat'ed here, once, so that no walked path repeats
    that work. Every stat is memoised by path string for the life of the walk.

    A real path lies under a target when its text does (the fast first check), or, failing that, when the target
    exists and the real path or one of its ancestors is the same filesystem object (os.path.samestat). The second
    test catches a spelling that differs only in case on a case-insensitive filesystem (APFS by default): realpath
    keeps the spelling a link was written with, so the text alone would miss it. A target that does not exist can
    only match by text.

    With the home defaults (no denied path, and 'follow') nothing is resolved or stat'ed: every path is admitted.

    Args:
        roots:                  The real roots of the source, as configured. Each is resolved here.
        deny_real_paths:        The denied real paths of the source. Each is resolved here.
        symlinks_outside_roots: 'follow' or 'refuse' (see catalogue.py).
    """

    def __init__(self, roots: list[str], deny_real_paths: list[str], symlinks_outside_roots: str) -> None:
        self.home = not deny_real_paths and symlinks_outside_roots == "follow"
        self.refuse_outside_roots = symlinks_outside_roots == "refuse"
        self._stats: dict[str, os.stat_result | None] = {}
        self.roots: list[_Target] = []
        self.denied: list[_Target] = []
        if not self.home:
            self.roots = [self.target(root) for root in roots]
            self.denied = [self.target(denied) for denied in deny_real_paths]

    def target(self, path: str) -> _Target:
        """Resolve a configured path once and record the identity of what it names."""
        real = os.path.realpath(path)
        return _Target(real, self.stat(real))

    def stat(self, path: str) -> os.stat_result | None:
        """os.stat of path, memoised by its text. None when path cannot be stat'ed."""
        if path not in self._stats:
            try:
                self._stats[path] = os.stat(path)
            except OSError:
                self._stats[path] = None
        return self._stats[path]

    def is_within(self, real: str, target: _Target) -> bool:
        """
        True when the real path is the target, lies beneath it by text, or reaches the target's object through
        itself or one of its ancestors. The ancestor walk stops at '/'.
        """
        if _is_under(real, target.real):
            return True
        if target.stat is None:
            return False
        candidate = real
        while True:
            found = self.stat(candidate)
            if found is not None and os.path.samestat(found, target.stat):
                return True
            parent = os.path.dirname(candidate)
            if parent == candidate:
                return False
            candidate = parent


def _admission_verdict(path: str, admission: _Admission) -> tuple[bool, str | None]:
    """
    Decide whether a walked path is admitted under its source's policy. Returns (True, None) when it is
    admitted, or (False, reason) when it is refused. The reason names the real path.

    Refused when the real path (after every symbolic link resolves) lies under a denied real path, or when
    the walked path is itself a symbolic link whose real path lies outside every real root and the policy is
    'refuse'. A symlinked ancestor needs no separate test: the walks prune a refused directory before they
    descend into it, so nothing beneath it is ever reached.

    With the home defaults (no denied path, and 'follow') every path is admitted, and no path is resolved.
    """
    if admission.home:
        return True, None
    real = os.path.realpath(path)
    for denied in admission.denied:
        if admission.is_within(real, denied):
            return False, f"real path {real} lies under the denied real path {denied.real}"
    if admission.refuse_outside_roots and os.path.islink(path):
        if not any(admission.is_within(real, root) for root in admission.roots):
            return False, f"symbolic link resolves to real path {real}, outside the real roots"
    return True, None


def _admit(path: str, admission: _Admission) -> bool:
    """True when the walked path is admitted. A refusal is logged with its path, real path and reason."""
    admitted, reason = _admission_verdict(path, admission)
    if not admitted:
        logger.warning("Admission refused: %s (%s)", path, reason)
    return admitted


def filesystem_path_refusal(path: str, config: dict, *, under_crawl_root: bool = True) -> str | None:
    """
    Return why the filesystem source of `config` does not admit the file at `path`, or None when it admits it.

    This is the crawl's admission (design §2.4.2) applied to one path instead of a walk. The real path must lie under
    one of the source's real roots, since the crawl never reaches a path outside them, and must pass the source's
    policy (_admission_verdict). The reason names the real path.

    With under_crawl_root=False the crawl-root test is skipped and only the source's policy applies. That is the check
    for a saved web page: a page belongs to no registry (D28), so where its file was saved does not matter, but a file
    under a denied real path is still refused.

    Raises:
        CatalogueError: the sources mapping has zero or several filesystem sources.
    """
    deny_real_paths, symlinks_outside_roots = admission_for_connector(config["sources"], CONNECTOR_FILESYSTEM)
    all_roots = [root for root, _owner in nfs_roots_from_config(config, None)]
    admission = _Admission(all_roots, deny_real_paths, symlinks_outside_roots)
    real = os.path.realpath(path)
    if under_crawl_root and not any(admission.is_within(real, admission.target(root)) for root in all_roots):
        return f"real path {real} lies outside every crawl root of the filesystem source"
    admitted, reason = _admission_verdict(path, admission)
    return None if admitted else reason


def _dirpath_is_excluded(matcher: RagIgnoreMatcher, root: str, dirpath: str) -> bool:
    """
    True if the walked directory `dirpath` is excluded by the ignore rules.

    The crawl root itself cannot be excluded: RagIgnoreMatcher refuses paths equal to
    its root, and nothing above the root is consulted. Every other directory the walk
    yields has already survived its parent's pruning, so this check normally returns
    False. It is kept so a marker can never be read from an excluded directory even if
    the pruning step changes.
    """
    if os.path.normpath(dirpath) == os.path.normpath(root):
        return False
    return matcher.is_dir_excluded(os.path.dirname(dirpath), os.path.basename(dirpath))


def _read_marker_file(dirpath: str, owner: str) -> tuple[dict | None, bool]:
    """
    Read the project marker of `dirpath`. Return (marker, unreadable).

    The marker is `<dirpath>/.ragnart/project.toml`. marker is the dict _read_project_marker returns, or None.
    unreadable is True when the file is there but cannot be read or parsed: invalid TOML, `name` or `id` missing
    or not a string (parse_project_toml has logged the reason at ERROR), or an OSError. A missing file is
    (None, False). The caller tells an unreadable marker from a missing one, because the marker guards of
    docs/RAGNART-design.md §4.5 treat them differently for a registered project.

    On success the dict is {path, owner, name, id, inherit_access, mode, tags}.
    `path` is the directory with any trailing separator removed, so it matches the
    paths that file rows carry.
    """
    toml_path = os.path.join(dirpath, RAGNART_DIRNAME, PROJECT_MARKER_FILENAME)
    if not os.path.isfile(toml_path):
        return None, False
    try:
        parsed = parse_project_toml(toml_path)
    except OSError as exc:
        logger.error("project marker %s cannot be read: %s", toml_path, exc)
        return None, True
    if parsed is None:
        return None, True
    return {
        "path": dirpath.rstrip(os.sep) or os.sep,
        "owner": owner,
        **parsed,
    }, False


def _read_project_marker(dirpath: str, owner: str) -> dict | None:
    """
    Return the project marker of `dirpath` as a dict, or None.

    A missing file returns None silently. A present but invalid or unreadable file returns None too (see
    _read_marker_file, which tells the two apart). The directory then stays an ordinary directory and its
    files are still scanned, unless it is a registered project (see scan_nfs_roots).
    """
    marker, _unreadable = _read_marker_file(dirpath, owner)
    return marker


def _registered_id_at(dirpath: str, registered_projects: dict[str, tuple[str, str]]) -> str | None:
    """Return the id of the registered project whose registered path is `dirpath`, or None (compared with normpath)."""
    for project_id, (registered_path, _owner) in registered_projects.items():
        if os.path.normpath(registered_path) == os.path.normpath(dirpath):
            return project_id
    return None


# The verdicts of _take_marker (docs/RAGNART-design.md §4.5, "Registration" and "Copies").
MARKER_TAKEN = "taken"      # a project: published, and its folder is not crawled
MARKER_COPY = "copy"        # a copy of a registered project: not published, but its folder is not crawled
MARKER_REFUSED = "refused"  # not a project: the folder is walked as ordinary content
MARKER_UNREADABLE = "unreadable"  # a registered project whose marker cannot be read: kept, not crawled


def _take_marker(
    marker: dict,
    dirpath: str,
    registered_projects: dict[str, tuple[str, str]],
    state_db: StateDB,
) -> str:
    """
    Decide what the walk does with a marker it found in `dirpath`. Returns one of the MARKER_* verdicts.

    MARKER_TAKEN means the folder is a ragnart project: the marker is published, and the walk neither
    enters the folder nor admits any file in it (docs/RAGNART-design.md §1.2 D).
    MARKER_COPY means the folder is a copy of a registered project: nothing is published, but the walk
    still neither enters the folder nor admits any file in it, so its files never become global items.
    MARKER_REFUSED means the marker is refused, and the folder is walked as ordinary content.

    The decision depends on the marker's id (docs/RAGNART-design.md §4.5, D41):
      - a registered id found at its registered path is taken;
      - a registered id found at another path is a copy when the registered path still carries a
        marker with that id (an ERROR names both paths and the id, on every run until one of them is
        removed); otherwise the project moved here, and it is taken so the store takes the new path;
      - an unknown id is taken when the folder holds no indexed `global` item: a new project;
      - an unknown id over indexed `global` items is refused. An ERROR is logged on every run until
        the marker or the content is removed. Nothing is published or pruned, so nothing leaves the index.

    Paths are compared with os.path.normpath, not realpath.

    Args:
        marker:              The parsed marker of `dirpath` (see _read_project_marker).
        dirpath:             The folder that holds the `.ragnart/` directory.
        registered_projects: {project id: (registered path, owner)} for the nas-homed projects.
        state_db:            Read only here: the count of indexed global items under the folder.
    """
    project_id = marker["id"]
    if project_id in registered_projects:
        registered_path, registered_owner = registered_projects[project_id]
        if os.path.normpath(registered_path) == os.path.normpath(dirpath):
            return MARKER_TAKEN
        # The registered folder is elsewhere. Does it still carry this id? Then this folder is a copy.
        # Otherwise the registered folder no longer carries the marker, and the project has moved here.
        original, original_unreadable = _read_marker_file(registered_path, registered_owner)
        if original_unreadable:
            # The registered marker cannot be read, so it cannot show that the project has moved. The record is
            # kept as it is (docs/RAGNART-design.md §4.5, "Marker guards"): this folder is neither taken nor crawled.
            logger.error(
                "project marker %s carries the id %s, but the marker of the registered project at %s cannot be read; "
                "this folder is not taken as a move, not published and not crawled. Fix the registered marker to clear "
                "this error.",
                os.path.join(dirpath, RAGNART_DIRNAME, PROJECT_MARKER_FILENAME),
                project_id,
                os.path.join(registered_path, RAGNART_DIRNAME, PROJECT_MARKER_FILENAME),
            )
            return MARKER_COPY
        if original is None or original["id"] != project_id:
            return MARKER_TAKEN
        logger.error(
            "project marker %s carries the id %s of the registered project at %s; it is a copy, "
            "not published, and its folder is not crawled. Remove the copy's marker or the copy "
            "to clear this error.",
            os.path.join(dirpath, RAGNART_DIRNAME, PROJECT_MARKER_FILENAME),
            project_id,
            os.path.join(registered_path, RAGNART_DIRNAME, PROJECT_MARKER_FILENAME),
        )
        return MARKER_COPY
    # The prefix ends in a separator, so a sibling folder with a longer name is not counted.
    if state_db.count_global_completed_with_prefix(os.path.join(dirpath, "")) == 0:
        return MARKER_TAKEN
    logger.error(
        "project marker %s has the unknown id %s, but its folder holds indexed global items; "
        "refused, the folder is walked as ordinary content. Remove the marker or the indexed "
        "content to clear this error.",
        os.path.join(dirpath, RAGNART_DIRNAME, PROJECT_MARKER_FILENAME),
        project_id,
    )
    return MARKER_REFUSED


def _hash_new_file(filepath: str) -> tuple[int | None, str | None, str | None]:
    """
    Hash a genuinely new file and return (size_bytes, content_hash, hashed_at).

    A file that cannot be read is admitted without a hash rather than dropped. A
    missing hash only means the file cannot be a move target or source, and the
    ingestion worker hashes it again before ingesting. The failure is logged.
    """
    try:
        size_bytes, content_hash = hash_file(filepath)
    except OSError as exc:
        logger.warning("could not hash new file %s, admitting it without a hash: %s", filepath, exc)
        return None, None, None
    return size_bytes, content_hash, datetime.now(timezone.utc).isoformat()


def scan_nfs_roots(
    state_db: StateDB,
    config: dict,
    user_filter: str | None = None,
    registered_projects: dict[str, tuple[str, str]] | None = None,
) -> dict:
    """
    Walk all configured NFS roots and update the ingestion queue.

    Reads the top-level 'users' and 'shared' sections from config to discover
    which NFS paths to scan and which owner string to assign.

    For each discovered file:
      - New files      → inserted as 'pending'
      - Modified files → mtime on disk > stored mtime → reset to 'pending'
      - Unchanged      → no-op

    Completed rows whose files no longer exist are removed from SQLite;
    their Qdrant points should be cleaned up separately.

    Args:
        state_db:             StateDB instance to populate.
        config:               Full config dict (reads 'users' + 'shared' sections).
        user_filter:          If set (e.g. "<owner>"), only scan that owner's NFS roots.
        registered_projects:  {project id: (registered path, owner)} for the projects homed on the
                              nas source, read from the store by the caller (utils/rag_sync_nfs.py).
                              The registered path is non-empty. None means no project is registered.
                              The owner is the store's owner: a marker found by the direct check
                              below is published with it, and the registry overwrites the owner with it.

    Project markers:
        A directory holding `.ragnart/project.toml` is a ragnart project. The marker is
        read before the directory's children are pruned, so a marker is never missed
        because of a rule on its children. A directory excluded by .ragignore is not a
        project, so its marker is skipped. The `.ragnart` directory itself is never
        walked as content.

        A marker the walk reads gets a verdict from _take_marker(). A taken marker makes its folder a
        project folder: the walk does not enter its subfolders, and admits no file directly in it
        (docs/RAGNART-design.md §1.2 D, §4.5). A copy of a registered project is logged at ERROR and is
        not published, but its folder is pruned the same way. A refused marker leaves the folder as
        ordinary content.

        After the walk, each registered project the walk did not find is read directly from its
        registered path. Its marker is added when it still carries the registered id. A project
        outside the crawl roots, or under an excluded directory, is therefore not seen as removed.
        A project whose marker is gone or changed is not added: the planner tombstones it. A project
        whose marker is present but unreadable is reported in malformed_registered_ids instead, and
        the planner keeps its last good record. The walk treats a registered folder with an unreadable
        marker the same way: it is not crawled.

    New-file hashing:
        A file with no queue row yet is hashed here, so a move can be detected in the
        same sync that finds the old path vanished. Files that already have a row are
        not hashed.

    Returns:
        {
          'scanned': N,                  # files admitted to the queue this scan
          'existing_paths': set[str],    # every admitted path, for find_deleted()
          'skipped_roots': list[str],    # roots that could not be trusted this scan
          'project_markers': list[dict], # {path, owner, name, id, inherit_access, mode, format, grounding, capture, inbox_expiry_days, tags}
          'malformed_registered_ids': set[str], # registered projects whose marker is unreadable this scan
          'new_hashes': dict[str, str],  # file_path -> content_hash, for genuinely new files only
        }

        A root is skipped when it is not a directory, or when it is a directory that
        yielded zero files while the queue still holds rows under it. An unmounted
        NFS mount point looks like the second case. Callers must not delete rows
        for a skipped root, because its files were not seen.
    """
    # Inclusion rules and the removed-key check (fail loud, no silent fallback).
    include_exts = include_extensions_from_config(config)
    registered = registered_projects or {}

    roots_to_scan = nfs_roots_from_config(config, user_filter)

    if not roots_to_scan:
        logger.warning(
            "No NFS roots to scan. "
            "Fill in 'users' / 'shared' sections in ragnart.yaml."
        )

    # The admission policy of the filesystem source (design §2.4.2). With no roots there is nothing to walk,
    # so the catalogue is not consulted for the policy. The real roots are every root of the source, not the
    # user-filtered subset: a link under one owner's root may lead into another owner's root, which is inside.
    if roots_to_scan:
        deny_real_paths, symlinks_outside_roots = admission_for_connector(config["sources"], CONNECTOR_FILESYSTEM)
        all_roots = [root for root, _owner in nfs_roots_from_config(config, None)]
    else:
        deny_real_paths, symlinks_outside_roots, all_roots = [], "follow", []
    admission = _Admission(all_roots, deny_real_paths, symlinks_outside_roots)

    scanned = 0
    existing_paths: set[str] = set()
    skipped_roots: list[str] = []
    project_markers: list[dict] = []
    malformed_registered_ids: set[str] = set()
    new_hashes: dict[str, str] = {}
    visited_real_dirs: set[str] = set()   # global — prevents re-walking the same real dir via different symlinks
    visited_real_files: set[str] = set()  # global — prevents ingesting the same real file via different symlink paths

    for root, owner in roots_to_scan:
        if not os.path.isdir(root):
            logger.warning("NFS root not accessible, skipping: %s", root)
            skipped_roots.append(root)
            continue

        # One matcher per root. Its global rules and per-directory .ragignore files
        # are all interpreted relative to this root.
        matcher = RagIgnoreMatcher(root, global_ragignore_path(config))

        root_count = 0
        logger.info("Scanning %s  (owner=%s)", root, owner)

        for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=True):
            # Directory dedup — skip any real dir path already visited (handles circular symlinks
            # and the same dir reachable via multiple symlinks across roots)
            real_dirpath = os.path.realpath(dirpath)
            if real_dirpath in visited_real_dirs:
                dirnames.clear()
                continue
            visited_real_dirs.add(real_dirpath)

            # Project marker. Read before the pruning below, so a marker directory is
            # never missed because of a rule on its own children. An excluded directory
            # is not a project, so its marker is skipped.
            if RAGNART_DIRNAME in dirnames and not _dirpath_is_excluded(matcher, root, dirpath):
                marker, unreadable = _read_marker_file(dirpath, owner)
                if unreadable:
                    # An unreadable marker of a registered project keeps its record: the folder is not crawled
                    # (its files would become global items), and the planner is told the id. Any other unreadable
                    # marker is ignored, as an invalid marker always was.
                    registered_id = _registered_id_at(dirpath, registered)
                    if registered_id is not None:
                        malformed_registered_ids.add(registered_id)
                        verdict = MARKER_UNREADABLE
                    else:
                        verdict = None
                else:
                    verdict = _take_marker(marker, dirpath, registered, state_db) if marker is not None else None
                if verdict == MARKER_TAKEN:
                    # Only a taken project is published. A copy is not (docs/RAGNART-design.md §4.5, "Copies").
                    project_markers.append(marker)
                if verdict in (MARKER_TAKEN, MARKER_COPY, MARKER_UNREADABLE):
                    # A project folder, a copy of one, or a registered folder whose marker cannot be read, is not
                    # crawled: no subfolder is entered and no file directly in it is admitted (docs/RAGNART-design.md
                    # §1.2 D). Its material is managed by `commit`, not by the crawl, so its files must not become
                    # global items. Clearing both lists stops the walk here.
                    dirnames.clear()
                    filenames.clear()

            # Prune excluded subtrees in-place — prevents os.walk from descending.
            # Because an excluded directory is never entered, a .ragignore inside it
            # is never read, so nothing under it can be re-included.
            # The .ragnart marker directory is pruned unconditionally: it holds
            # configuration, not content.
            # Admission (design §2.4.2) prunes first: a directory that is refused, for example a symbolic link
            # into a denied real path, is never entered.
            dirnames[:] = [
                d for d in dirnames
                if d != RAGNART_DIRNAME
                and _admit(os.path.join(dirpath, d), admission)
                and not matcher.is_dir_excluded(dirpath, d)
            ]

            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                if not _admit(filepath, admission):
                    continue
                # Inclusion first (cheap whitelist), then the exclusion rules.
                if not is_includable(filepath, include_exts):
                    continue
                if matcher.is_path_excluded(filepath):
                    continue
                real_filepath = os.path.realpath(filepath)
                if real_filepath in visited_real_files:
                    continue
                visited_real_files.add(real_filepath)
                try:
                    mtime = os.path.getmtime(filepath)
                except OSError:
                    continue

                # Hash only a file with no queue row yet. A file already in the queue keeps
                # the hash it was given at discovery, so no existing file is re-read here.
                size_bytes = content_hash = hashed_at = None
                if not state_db.row_exists(filepath):
                    size_bytes, content_hash, hashed_at = _hash_new_file(filepath)
                    if content_hash is not None:
                        new_hashes[filepath] = content_hash

                state_db.discover_or_update(
                    filepath,
                    owner,
                    mtime,
                    origin_path=filepath,
                    source_type="file",
                    file_type=Path(filepath).suffix.lstrip(".").lower(),
                    size_bytes=size_bytes,
                    content_hash=content_hash,
                    hashed_at=hashed_at,
                    source_id=source_id_for_key(filepath, config["sources"]),
                )
                existing_paths.add(filepath)
                scanned += 1
                root_count += 1

        logger.info("  → %d file(s) found in %s", root_count, root)

        # An empty directory while the queue still holds rows under it is treated as
        # unmounted: a mount point that failed to mount is an empty directory too.
        # The check is read-only.
        if root_count == 0 and state_db.count_with_prefix(os.path.join(root, "")) > 0:
            logger.warning(
                "NFS root %s yielded 0 files but the queue has rows under it; treating as unmounted",
                root,
            )
            skipped_roots.append(root)

    # Direct check of the registered projects the walk did not take. A registered folder may lie
    # outside the crawl roots, or under an excluded directory, so the walk never reaches its marker.
    # Reading the registered path directly means such a project is not seen as removed. Three outcomes
    # (docs/RAGNART-design.md §4.5, "Marker guards"):
    #   found:      the marker carries the registered id; it is added to project_markers;
    #   malformed:  the marker file is there but cannot be read or parsed; the id goes to
    #               malformed_registered_ids, and the planner keeps the project's last good record;
    #   missing:    no marker file, or a marker with another id; nothing is added, and the planner
    #               tombstones the project (it is removed only after the grace period).
    found_ids = {marker["id"] for marker in project_markers}
    for project_id, (registered_path, registered_owner) in registered.items():
        if project_id in found_ids:
            continue
        marker, unreadable = _read_marker_file(registered_path, registered_owner)
        if unreadable:
            malformed_registered_ids.add(project_id)
        elif marker is not None and marker["id"] == project_id:
            project_markers.append(marker)

    return {
        "scanned": scanned,
        "existing_paths": existing_paths,
        "skipped_roots": skipped_roots,
        "project_markers": project_markers,
        "malformed_registered_ids": malformed_registered_ids,
        "new_hashes": new_hashes,
    }


def claude_dot_claude_dir(path: Path) -> Path:
    """
    Return the `.claude` directory that holds a Claude Code transcript.

    Anchors on the `projects` directory instead of counting parent levels, so the same
    answer comes back for a main session, a direct subagent transcript, and a
    workflow-depth subagent transcript (`.../subagents/workflows/wf_X/agent-*.jsonl`).
    The nearest `projects` component is the one directly under `.claude`: mangled
    project directory names (e.g. `-mnt-nfs-...-projects-RAGNART`) never equal `projects`.
    """
    parts = path.parts
    projects_indexes = [index for index, part in enumerate(parts) if part == "projects"]
    if not projects_indexes:
        raise ValueError(f"not a Claude Code transcript path (no 'projects' directory): {path}")
    return Path(*parts[: projects_indexes[-1]])


def claude_jsonl_key(path: Path) -> str | None:
    """
    Return the ingestion-queue key for a Claude Code transcript, or None to exclude it.

    The key depends on the session the file belongs to, not on where the file sits:

      main session        .../<uuid>.jsonl                                       -> claude-session://<uuid>
      direct subagent     .../<uuid>/subagents/agent-<id>.jsonl                  -> claude-session://<uuid>/agent-<id>
      workflow agent      .../<uuid>/subagents/workflows/wf_<w>/agent-<id>.jsonl -> claude-session://<uuid>/agent-<id>
      workflow journal    .../<uuid>/subagents/workflows/wf_<w>/journal.jsonl    -> None

    A workflow journal is an orchestration log, not a conversation, so it is never
    indexed. None means the scanner must not discover the file at all.
    """
    # Workflow depth: .../<uuid>/subagents/workflows/wf_<w>/<file>.jsonl
    if path.parent.parent.name == "workflows" and path.parent.parent.parent.name == "subagents":
        if path.name == "journal.jsonl":
            return None
        session_uuid = path.parent.parent.parent.parent.name
        return f"claude-session://{session_uuid}/{path.stem}"

    # Direct subagent: .../<uuid>/subagents/<file>.jsonl
    if path.parent.name == "subagents":
        session_uuid = path.parent.parent.name
        return f"claude-session://{session_uuid}/{path.stem}"

    # Main session: .../<uuid>.jsonl
    return f"claude-session://{path.stem}"


class ClaudeSessionWinners(NamedTuple):
    """
    The result of walking the claude_chats roots (see collect_claude_session_winners()).

    best:             key -> (mtime, filepath, owner) of the winning copy of each session.
    walked_roots:     (root, transcripts seen under it) for every root that could be walked.
    unreachable_roots: roots that are not a directory (or have no path). They were not walked.
    """

    best: dict[str, tuple[float, str, str]]
    walked_roots: list[tuple[str, int]]
    unreachable_roots: list[str]


def collect_claude_session_winners(
    roots_cfg: list[dict],
    catalogue: dict,
    user_filter: str | None = None,
) -> ClaudeSessionWinners:
    """
    Walk the claude_chats roots and pick the winning copy of each session key. Nothing is written.

    This is the walk shared by scan_claude_chats() (which then writes the queue) and by the NAS
    rebuild (ragnart/sync_reconcile.py), which reads the same winners without writing. Both must
    pick the same copy, so the rule lives here once.

    Rules:
      - a root that is not a directory is reported in unreachable_roots and not walked;
      - a real file is counted once, even when followlinks reaches it through two paths;
      - a workflow journal has no key and is skipped before the dedup;
      - all copies of one key compete: the newest mtime wins, and an exact tie goes to the greatest
        path (comparing (mtime, path) tuples makes the choice deterministic);
      - admission (design §2.4.2) is applied to the claude_code source of the catalogue: a refused directory
        is not entered, and a refused transcript is not a candidate, so it cannot win. The other copies of
        its key still compete.

    Args:
        roots_cfg:   config["claude_chats"]["roots"], a list of {path, owner} dicts.
        catalogue:   config["sources"], the validated source catalogue. Its one claude_code entry gives the policy.
        user_filter: If set, only roots whose owner matches are walked.
    """
    visited_real_files: set[str] = set()
    best_by_key: dict[str, tuple[float, str, str]] = {}
    walked_roots: list[tuple[str, int]] = []
    unreachable_roots: list[str] = []

    walkable: list[tuple[str, str]] = []  # (root, owner) of every root that can be walked
    for entry in roots_cfg:
        root = entry.get("path", "")
        owner = entry.get("owner", "")
        if user_filter and owner != user_filter:
            continue
        if not root or not os.path.isdir(root):
            logger.warning("claude_chats root not accessible, skipping: %s", root)
            unreachable_roots.append(root)
            continue
        walkable.append((root, owner))

    # The policy is read only when there is something to walk, so a registry without a claude_code source
    # and without claude_chats roots is not refused here. The real roots are every configured root that is a
    # directory, the user filter aside: a link under one owner's root may lead into another owner's root.
    if walkable:
        deny_real_paths, symlinks_outside_roots = admission_for_connector(catalogue, CONNECTOR_CLAUDE_CODE)
        all_roots = [entry["path"] for entry in roots_cfg if entry.get("path") and os.path.isdir(entry["path"])]
    else:
        deny_real_paths, symlinks_outside_roots, all_roots = [], "follow", []
    admission = _Admission(all_roots, deny_real_paths, symlinks_outside_roots)

    for root, owner in walkable:
        root_count = 0
        logger.info("Scanning claude chats: %s  (owner=%s)", root, owner)

        for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=True):
            # Admission prunes first, as in scan_nfs_roots: a refused directory is never entered.
            dirnames[:] = [
                d for d in dirnames
                if _admit(os.path.join(dirpath, d), admission)
            ]
            for filename in filenames:
                if not filename.endswith(".jsonl"):
                    continue
                filepath = os.path.join(dirpath, filename)
                if not _admit(filepath, admission):
                    continue
                # The queue key is the session identity. None means the file is excluded
                # (a workflow journal): skip it before the dedup, so it never reaches
                # existing_paths and the next sync removes any row it had.
                key = claude_jsonl_key(Path(filepath))
                if key is None:
                    continue
                real_filepath = os.path.realpath(filepath)
                if real_filepath in visited_real_files:
                    continue
                visited_real_files.add(real_filepath)
                try:
                    mtime = os.path.getmtime(filepath)
                except OSError:
                    continue
                root_count += 1

                # Newest mtime wins. Comparing (mtime, path) tuples breaks an exact tie by
                # the greatest path, so the choice is deterministic.
                best = best_by_key.get(key)
                if best is None or (mtime, filepath) > (best[0], best[1]):
                    best_by_key[key] = (mtime, filepath, owner)

        logger.info("  → %d transcript(s) found in %s", root_count, root)
        walked_roots.append((root, root_count))

    return ClaudeSessionWinners(best_by_key, walked_roots, unreachable_roots)


def scan_claude_chats(
    state_db: StateDB,
    config: dict,
    user_filter: str | None = None,
) -> dict:
    """
    Walk configured claude_chats roots and update the ingestion queue with .jsonl session files.

    Reads config["claude_chats"]["roots"] (list of {path, owner} dicts).
    Skips gracefully if the key is absent.

    Each transcript is queued under its claude_jsonl_key() (a claude-session:// key),
    with origin_path set to the real .jsonl path that ingestion reads. Workflow
    journals have no key and are not queued.

    One session can exist as several transcript files (the same uuid in two project
    directories, from copies made when a session moves). Within this scan, all copies
    of one key compete: the newest copy (largest mtime) wins, and a tie goes to the
    lexicographically greatest path. Each key is written once, from its winning copy,
    so origin_path always follows the winner. The other copies are not queued.

    Returns:
        {
          'scanned': N,                  # session keys admitted to the queue this scan
          'existing_paths': set[str],    # every admitted key, for find_deleted()
          'skipped_roots': list[str],    # roots that could not be trusted this scan
        }

        A root is skipped when it is not a directory, or when it is a directory that
        yielded zero transcripts while the queue still holds rows whose origin_path lies
        under it. Callers must not delete rows for a skipped root, because its transcripts
        were not seen.
    """
    roots_cfg = config.get("claude_chats", {}).get("roots", [])
    if not roots_cfg:
        logger.info("No claude_chats roots configured — skipping chat scan")
        return {"scanned": 0, "existing_paths": set(), "skipped_roots": []}

    # Pass 1: walk every root and keep the best copy of each key. Nothing is written
    # yet, because two copies of one key may sit under different roots. The walk is
    # shared with the NAS rebuild (collect_claude_session_winners).
    winners = collect_claude_session_winners(roots_cfg, config["sources"], user_filter)
    skipped_roots: list[str] = list(winners.unreachable_roots)

    # Pass 2: one write per key, from its winning copy.
    existing_paths: set[str] = set()
    for key, (mtime, filepath, owner) in winners.best.items():
        state_db.discover_or_update(
            key,
            owner,
            mtime,
            origin_path=filepath,
            source_type="claude_session",
            file_type="claude_chat",
            source_id=source_id_for_key(key, config["sources"]),
        )
        existing_paths.add(key)

    # Pass 3: the empty-root check. It runs after the writes, so it sees the queue as this
    # scan leaves it. A root that yielded no transcripts while the queue still holds rows
    # whose origin_path lies under it is treated as unreachable, as scan_nfs_roots does
    # for NFS roots. Its rows must not be deleted. The check is read-only.
    for root, root_count in winners.walked_roots:
        if root_count == 0 and state_db.count_origin_with_prefix(os.path.join(root, "")) > 0:
            logger.warning(
                "claude_chats root %s yielded 0 transcripts but the queue has rows under it; "
                "treating as unreachable",
                root,
            )
            skipped_roots.append(root)

    return {
        "scanned": len(winners.best),
        "existing_paths": existing_paths,
        "skipped_roots": skipped_roots,
    }


def scan_opencode_sessions(
    state_db: StateDB,
    config: dict,
    user_filter: str | None = None,
) -> dict:
    """
    Discover opencode sessions via the opencode HTTP API and update the
    ingestion queue.

    Walks GET /api/session (v2) with cursor pagination until exhausted. This
    endpoint returns every session opencode knows about (project-bound or
    loose, archived or active) — no directory filter, no /project enumeration.

    Reads config["opencode"]:
      - api_url: base URL of the opencode HTTP API
      - owner:   constant owner for all opencode sessions (single-user per host)

    Returns gracefully if the config key is absent. On any HTTP failure mid-
    walk, returns existing_paths=None to preserve already-indexed Qdrant points
    (callers must skip this source in find_deleted()).

    Synthesises file_path as "opencode://{session_id}". Mtime is derived from
    session["time"]["updated"] / 1000.0 (UNIX milliseconds).

    user_filter, if set, narrows the scan to that owner; if the configured
    opencode.owner doesn't match user_filter, the scan is skipped.

    Returns:
        {'scanned': N, 'existing_paths': set[str] | None}
    """
    opencode_cfg = config.get("opencode", {})
    if not opencode_cfg:
        logger.info("No opencode config — skipping opencode scan")
        return {"scanned": 0, "existing_paths": set()}

    api_url = opencode_cfg.get("api_url", "http://localhost:4096")
    owner = opencode_cfg.get("owner", "")
    if not owner:
        logger.info("No opencode owner configured — skipping opencode scan")
        return {"scanned": 0, "existing_paths": set()}

    if user_filter and user_filter != owner:
        logger.info(
            "Opencode owner %r doesn't match --user %r — skipping opencode scan",
            owner, user_filter,
        )
        return {"scanned": 0, "existing_paths": set()}

    # OpenCode 2.x requires Basic auth. A missing password is a configuration
    # error: log it loudly and treat the source as unreachable, so existing
    # opencode points are preserved (see utils/rag_sync_nfs.py).
    try:
        password = load_password(opencode_cfg.get("password_env_file"))
    except RuntimeError as exc:
        logger.error("OpenCode scan skipped: %s", exc)
        return {"scanned": 0, "existing_paths": None}

    scanned = 0
    existing_paths: set[str] = set()
    cursor: str | None = None
    page_limit = 100

    # Walk /api/session with cursor pagination. Cursor is opaque; walk until next is empty.
    # Cap pages to avoid an unbounded loop if the API returns a self-referential cursor.
    for _page_index in range(1000):
        params: dict[str, str] = {"limit": str(page_limit)}
        if cursor:
            params["cursor"] = cursor

        try:
            payload = get_json(api_url, "/api/session", password, params, timeout=10)
        except urllib.error.HTTPError as exc:
            # 401/403 means the password is wrong — a configuration error, not
            # a transient outage, so it is logged as ERROR.
            level = logging.ERROR if exc.code in (401, 403) else logging.WARNING
            logger.log(
                level,
                "opencode /api/session at %s answered HTTP %d (%s) — check "
                "opencode.password_env_file; skipping opencode scan, existing "
                "opencode Qdrant points are preserved",
                api_url, exc.code, exc.reason,
            )
            return {"scanned": scanned, "existing_paths": None}
        except Exception as exc:
            logger.warning(
                "opencode /api/session unreachable at %s: %s — skipping opencode scan, "
                "existing opencode Qdrant points are preserved",
                api_url, exc,
            )
            return {"scanned": scanned, "existing_paths": None}

        items = payload.get("data", []) if isinstance(payload, dict) else []
        for session in items:
            session_id = session.get("id", "")
            if not session_id:
                continue

            path = f"opencode://{session_id}"
            time_info = session.get("time", {})
            updated_ms = time_info.get("updated", 0)
            mtime = updated_ms / 1000.0

            state_db.discover_or_update(
                path,
                owner,
                mtime,
                source_type="opencode_session",
                file_type="opencode",
                source_id=source_id_for_key(path, config["sources"]),
            )
            existing_paths.add(path)
            scanned += 1

        cursor_info = payload.get("cursor", {}) if isinstance(payload, dict) else {}
        next_cursor = cursor_info.get("next") if isinstance(cursor_info, dict) else None
        if not next_cursor or not items:
            break
        cursor = next_cursor
    else:
        logger.warning(
            "opencode /api/session pagination exceeded 1000 pages — stopping; "
            "this likely indicates a self-referential cursor from the API"
        )

    logger.info("  → %d opencode session(s) discovered", scanned)

    return {"scanned": scanned, "existing_paths": existing_paths}
