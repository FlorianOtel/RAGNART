"""
The notebook side of the origin migration (LF-8, D97): rewrites the external origins that notebooks hold.

A map is a TSV file with one `old<TAB>new` pair per line (blank lines and `#` comments are skipped). `old` is an origin
URI in the form the connectors wrote before LF-8 (for example `slack://…`); `new` is the `<connector>+<url>` form the
side repository's mapping builder chose. `ragnart migrate-origins --map FILE` walks the notebooks on this host and
rewrites each matching external origin in its provenance file (ragnart/notebook.py _rewrite_origin): only provenance
files change; no file is copied, no index is written and no commit runs.

Which notebooks: the notebook folders under this host's crawl roots (the config's nfs_roots, marker
`<folder>/.ragnart/project.toml`), and the notebooks the registries list in /v1/projects whose path is a notebook on this
host. A registry that does not answer, or a host with no client card, is reported as a note and skipped. A notebook
folder reached twice (a symlink, or both ways) is handled once.

Outcomes, per origin and copy: "changed" (dry run: "would change"), "collision" (the new URI is already an origin of the
copy, or two old URIs of the map share one new URI; both are reported and skipped, nothing is merged), and "not_found"
(not counted). A notebook whose commit lock is held is reported as locked and skipped; a provenance file that cannot be
read is an error for that notebook and the run goes on. Dry-run is the default. The registry side (Qdrant payloads and
store keys) is utils/rag_origin_migrate.py, run once per registry.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

from ragnart import notebook, search_client
from ragnart.notebook import NotebookError, URI_PATTERN, composite_uri_problem, split_connector_scheme
from ragnart.scanner import PROJECT_MARKER_FILENAME, RAGNART_DIRNAME, nfs_roots_from_config
from ragnart.search_client import GLOBAL_PROJECT_ID


class MigrateError(Exception):
    """A map that cannot be used: a malformed line, a bad URI, an old URI with two new ones, or a chained pair."""


def _is_uri(value: str) -> bool:
    """True when `value` is a URI of the form scheme://rest."""
    return URI_PATTERN.fullmatch(value) is not None


def _is_composite(value: str) -> bool:
    """True when `value` is a well-formed <connector>+<url> origin URI (the form the map gives as new)."""
    match = URI_PATTERN.fullmatch(value)
    if match is None or split_connector_scheme(match.group("scheme")) is None:
        return False
    return composite_uri_problem(value) is None


def read_origin_map(path: str) -> list[tuple[str, str]]:
    """
    The (old, new) pairs of the map file at `path`, in file order.

    Raises:
        MigrateError: the file cannot be read; a line is not two tab-separated fields; `old` is not a URI; `new` is not a
            <connector>+<url> origin URI; old equals new; one old URI is mapped twice; or a `new` URI is also an `old`
            URI of the map (a chain, which a rewrite would follow twice).
    """
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError as exc:
        raise MigrateError(f"the map {path} cannot be read: {exc.strerror or exc}") from exc
    pairs: list[tuple[str, str]] = []
    seen_old: set[str] = set()
    for number, raw in enumerate(lines, start=1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        fields = raw.split("\t")
        if len(fields) != 2:
            raise MigrateError(f"{path}:{number}: a map line is old<TAB>new (two fields); this line has {len(fields)}")
        old, new = fields[0].strip(), fields[1].strip()
        if not _is_uri(old):
            raise MigrateError(f"{path}:{number}: the old origin {old!r} is not a URI of the form scheme://...")
        if not _is_composite(new):
            raise MigrateError(
                f"{path}:{number}: the new origin {new!r} is not a <connector>+<url> URI with an absolute URL after the "
                "connector"
            )
        if old == new:
            raise MigrateError(f"{path}:{number}: the old and the new origin are the same: {old}")
        if old in seen_old:
            raise MigrateError(f"{path}:{number}: the old origin {old} is mapped twice")
        seen_old.add(old)
        pairs.append((old, new))
    olds = {old for old, _new in pairs}
    for old, new in pairs:
        if new in olds:
            raise MigrateError(f"the new origin {new} is also an old origin of the map (a chain); split the rewrite")
    return pairs


def shared_targets(pairs: list[tuple[str, str]]) -> dict[str, list[str]]:
    """The new URIs that more than one old URI maps to, each with its old URIs. Those rows are collisions (skipped)."""
    by_new: dict[str, list[str]] = {}
    for old, new in pairs:
        by_new.setdefault(new, []).append(old)
    return {new: olds for new, olds in by_new.items() if len(olds) > 1}


def _has_notebook(folder: str) -> bool:
    """True when `folder` holds a notebook marker, `<folder>/.ragnart/project.toml`."""
    return os.path.isfile(os.path.join(folder, RAGNART_DIRNAME, PROJECT_MARKER_FILENAME))


def crawled_notebooks(config: dict) -> list[Path]:
    """
    The notebook folders under this host's crawl roots: every directory holding a marker, found by a walk of each
    nfs_roots entry. Symlinked directories are followed once (by their real path). A folder that holds the RAGNART
    directory is not searched further, as a notebook's own files are never a notebook.
    """
    found: dict[str, Path] = {}
    visited: set[str] = set()
    for root, _owner in nfs_roots_from_config(config):
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, _filenames in os.walk(root, followlinks=True):
            real = os.path.realpath(dirpath)
            if real in visited:
                dirnames[:] = []
                continue
            visited.add(real)
            if RAGNART_DIRNAME in dirnames:
                dirnames.remove(RAGNART_DIRNAME)
                if _has_notebook(dirpath):
                    found.setdefault(real, Path(dirpath))
    return list(found.values())


def registry_notebooks(card: dict[str, dict]) -> tuple[list[Path], list[str]]:
    """
    The notebook folders the registries of the client card list in /v1/projects that are notebooks on this host, and a
    note for each registry that did not answer. The global row has no path and is never a notebook.
    """
    if not card:
        return [], []
    replies = asyncio.run(search_client.fan_out(list(card.items()), "/v1/projects"))
    paths: list[Path] = []
    notes: list[str] = []
    for reply in replies:
        if reply.status != search_client.STATUS_OK or reply.body is None:
            notes.append(f"registry {reply.name} did not list its notebooks ({reply.status}); its notebooks are skipped")
            continue
        for row in reply.body.get("projects", []):
            path = row.get("path")
            if row.get("id") == GLOBAL_PROJECT_ID or not isinstance(path, str) or not path:
                continue
            if _has_notebook(path):
                paths.append(Path(path))
    return paths, notes


def host_notebooks(config: dict, card: dict[str, dict]) -> tuple[list[Path], list[str]]:
    """The notebooks of this host (crawled and registered), each once, with the notes of the registry listing."""
    paths, notes = registry_notebooks(card)
    seen: dict[str, Path] = {}
    for folder in crawled_notebooks(config) + paths:
        seen.setdefault(os.path.realpath(folder), Path(os.path.abspath(folder)))
    return list(seen.values()), notes


def _labels(root: Path) -> list[str]:
    """The labels of the copies that have a provenance file in the notebook at `root`, in name order."""
    folder = root / RAGNART_DIRNAME / notebook.PROVENANCE_DIRNAME
    if not folder.is_dir():
        return []
    return sorted(path.stem for path in folder.glob("*.json"))


def _new_summary(apply: bool, notebooks: int) -> dict[str, Any]:
    """An empty summary of a run."""
    return {
        "apply": apply,
        "notebooks": notebooks,
        "changed": [],
        "collisions": [],
        "errors": [],
        "locked": [],
    }


def _migrate_notebook(root: Path, pairs: list[tuple[str, str]], apply: bool, summary: dict[str, Any]) -> None:
    """Rewrite the matching origins of one notebook. With apply, the notebook's commit lock is held for the whole pass."""
    lock_fd = None
    if apply:
        try:
            lock_fd = notebook.acquire_commit_lock(root)
        except SystemExit:
            # acquire_or_exit names the holder on stderr and exits; the run goes on with the next notebook.
            summary["locked"].append(str(root))
            return
    try:
        for label in _labels(root):
            for old, new in pairs:
                try:
                    outcome = notebook._rewrite_origin(root, label, old, new, write=apply)
                except NotebookError as exc:
                    summary["errors"].append(f"{root} {label}: {exc}")
                    continue
                record = {"notebook": str(root), "label": label, "old": old, "new": new}
                if outcome == "changed":
                    summary["changed"].append(record)
                elif outcome == "collision":
                    summary["collisions"].append(record)
    finally:
        if lock_fd is not None:
            os.close(lock_fd)


def migrate(notebooks: list[Path], pairs: list[tuple[str, str]], *, apply: bool) -> dict[str, Any]:
    """
    Rewrite the matching external origins of every notebook in `notebooks` (dry-run unless `apply`).

    A pair whose new URI is shared with another pair is a collision for every pair that shares it: all of them are
    reported and skipped. Returns the summary: notebooks, changed, collisions, errors, locked (lists of records or
    paths), and the per-run counts are the lengths of those lists.
    """
    shared = shared_targets(pairs)
    usable: list[tuple[str, str]] = []
    summary = _new_summary(apply, len(notebooks))
    for old, new in pairs:
        if new in shared:
            # Reported once for the whole map: the map itself is ambiguous, so no notebook is rewritten for it.
            summary["collisions"].append({"notebook": None, "label": None, "old": old, "new": new,
                                          "reason": f"{len(shared[new])} old origins of the map share {new}"})
        else:
            usable.append((old, new))
    for root in notebooks:
        _migrate_notebook(root, usable, apply, summary)
    return summary
