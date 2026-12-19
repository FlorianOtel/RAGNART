"""
Notebook folders: the client side of a ragnart project (docs/RAGNART-design.md §4.5, §10.6).

A notebook is a folder holding `.ragnart/project.toml`, the marker that ragnart/projects.py parses. This module
holds the folder-level operations the notebook commands build on:

- find_project_root: the nearest notebook at or above a directory.
- init: create a new notebook folder and publish its record to the registry.
- read_index, write_index, next_label: `.ragnart/index.json`, the notebook reference index (design §4.5).
- acquire_commit_lock: `.ragnart/commit.lock`, which serialises the commands that change one notebook (§10.6).
- write_provenance and its origin helpers: one JSON file per copy RAGNART placed, keyed by the copy's label (§4.5).
- commit: submits the notebook's managed files to the registry under `ragnart://<id>/...` keys, records each outcome in
  the index, and deletes the managed items of files that are gone (§7.3, §10.6).
- add: copies files or folders into resources/ without ever replacing a file, gives each copy its label, records
  its provenance, and then (unless asked not to) runs commit (§7.3, §10.6 R3).
- where and project_status: the project-scoped views that `ragnart where`, `status` and `ls-files` show inside a
  notebook (§7.3). Both only read.
- collateral_show: the notebook's consolidated collateral, read directly: every collateral item (or the one named),
  each with its commit state, and the resources none of them cites yet. `/ragnart ask` reads it for overview
  questions, which the strict search cannot answer (`ragnart collateral show`). It only reads.

Dependencies are injected. The registry is reached only through a RegistryClient the caller passes in, and ragnart.yaml
is passed in as a dict, so tests use fakes and never contact a live registry. No service imports this module: the
ingestion API, the search service and the NAS run do not use it.
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import posixpath
import re
import shutil
import sqlite3
import string
import tempfile
import time
import tomllib
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Iterator, Literal
from urllib.parse import unquote, urlsplit

import httpx

from .capture import (
    CaptureError,
    _check_url,
    html_title,
    markdown_title,
    slug_for_url,
    slug_of,
)
from .config import external_origin_schemes, state_db_path
from .endpoint_client import TERMINAL_STATUSES, RegistryError
from .hashing import hash_bytes, hash_file
from .inbox import (
    DEFAULT_INBOX_EXPIRY_DAYS, DROPPED_DIRNAME, DROPPED_GRACE_DAYS, INBOX_DIRNAME, SIDECAR_SUFFIX, dropped_dir,
    dropped_sidecar_path, expired, expiry_date, inbox_dir, inbox_item_names, inbox_sidecar_dir, inbox_sidecar_path,
    keep_kind, new_dropped_sidecar, new_inbox_sidecar, read_sidecar, sidecar_origins, stamp_or_mtime, write_sidecar,
)
from .lock import acquire_or_exit, acquire_or_wait, held_by_ancestor, exit_lock_held
from .origin_fetch import (
    POINTER_SUFFIX, STATE_MISSING, STATE_STALE, FetchedOrigin, OriginFetchError, connector_base_dir, fetch_origin,
    pointer_text, read_pointer,
)
from .url_fetch import claim_connector_type
from .moves import detect_moves
from .ragignore import RAGIGNORE_FILENAME, RagIgnoreMatcher, append_pattern, builtin_verdict
from .projects import parse_project_toml
from .catalogue import CONNECTOR_FILESYSTEM, CatalogueError, single_source_id, source_id_for_key
from .schema import RAGNART_KEY_PREFIX, URL_TARGET_TYPES, project_name_is_valid
from .scanner import PROJECT_MARKER_FILENAME, RAGNART_DIRNAME, filesystem_path_refusal, nfs_roots_from_config

# The format version of every file that `init` and the notebook commands write (design §14 D43).
PROJECT_FORMAT_VERSION = 1

# The format version of `.ragnart/index.json` (design §4.5, §14 D43). Format 2 adds the notebook's index registry at the
# top of the file and `registry` on every item row. Format 1 (v0.4a) files need the F1 index migration before they read.
# The optional key `deletes_requested` (a list of {key, requested_at}, the deletes a commit has sent and the registry may
# not yet have applied) is not a format change: an index written without it reads as having none.
INDEX_FORMAT_VERSION = 2

# The file names inside `.ragnart/`.
INDEX_FILENAME = "index.json"
COMMIT_LOCK_FILENAME = "commit.lock"
PROVENANCE_DIRNAME = "provenance"

# The managed folders of a notebook (design §4.5, D69). `init` creates them; only resources/ and collateral/
# hold indexed material. inbox/ and drafts/ are working material that is never indexed: drafts/ holds the agent's
# work-in-progress documents, and `ragnart promote` is the only way one becomes collateral.
MANAGED_FOLDERS = ("resources", "collateral", "inbox", "drafts")

# The label kinds in use in v0.4a (design §4.5, D47). Inbox- and Reference- start in v0.4b.
LABEL_KINDS = ("Resource", "Collateral")

# The two folders whose files commit indexes (design §4.5). inbox/ is working material and is never indexed.
CONTENT_FOLDERS = ("resources", "collateral")

# The label kind a content folder's files are given when they enter the index (design §4.5).
_KIND_OF_FOLDER = {"resources": "Resource", "collateral": "Collateral"}

# The add-time mode of a resource (D100, decision B): an index item's `cache` field. A legacy item (no field) is cached
# and is never refreshed (decision E). `refresh_uri` is the origin URI a cached resource is re-fetched from; absent
# means never re-fetched. A non-cached item holds `pointer_hash`, the md5 of its .ptr file, in place of its content hash.
CACHE_CACHED = "cached"
CACHE_NON_CACHED = "non_cached"
# The index fields a fork carries over from the source item (_fork_plan), beside the fixed ones.
_CARRIED_FORK_FIELDS = ("cache", "refresh_uri", "pointer_hash")

# The name prefix of an in-progress `add` copy (C.7). commit skips any file whose name starts with it, so a copy
# that has not been linked into place yet is never indexed (design §10.6 R3).
TEMP_PREFIX = ".ragnart-tmp-"

# The kinds of origin a provenance entry can record (design §15.2 P3, D44; "draft" is D69, `ragnart promote`).
ORIGIN_KINDS = ("item", "page", "path", "draft", "external", "note")

# A well-formed URI for `add --origin` and `--parent` (D72): a scheme, '://', then a non-empty rest with no white space.
# It is checked for shape only; the URI is never resolved.
URI_PATTERN = re.compile(r"(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*)://(?P<rest>\S+)")

# The parts of a URI that identity compares: the scheme, the authority (up to the next '/', '?' or '#') and the rest.
_URI_PARTS = re.compile(r"(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*)://(?P<authority>[^/?#]*)(?P<rest>.*)", re.DOTALL)

# An origin URI of an external item is `<connector>+<url>` (LF-8, D97): the connector name, '+', then an absolute URL
# whose scheme is one of these. The URI's scheme is then `<connector>+<inner scheme>`, e.g. slack+https.
_OPENABLE_INNER_SCHEMES = frozenset({"http", "https", "file"})

# A connector name: lowercase letters, digits, '.' and '-'. It never holds '+', which separates it from the URL.
_CONNECTOR_NAME = re.compile(r"[a-z0-9.-]+")


def _inner_scheme(scheme: str) -> str:
    """The scheme of the URL after a connector prefix (`slack+https` gives https); the scheme itself when it has none."""
    return scheme.partition("+")[2] if "+" in scheme else scheme


def split_connector_scheme(scheme: str) -> tuple[str, str] | None:
    """
    `(connector, inner scheme)` of a composite scheme such as `slack+https`, or None when it is not one (D97).

    It is composite when it has a '+', its connector part is a connector name ([a-z0-9.-]+), and its inner scheme is
    http, https or file. The scheme is compared lowercased. A bare scheme (`https`, `slack`) is not composite.
    """
    lowered = scheme.lower()
    connector, plus, inner = lowered.partition("+")
    if not plus or _CONNECTOR_NAME.fullmatch(connector) is None or inner not in _OPENABLE_INNER_SCHEMES:
        return None
    return connector, inner


def _valid_inner_url(inner: str, rest: str) -> bool:
    """
    True when `rest` (what follows '://') is an absolute URL of the scheme `inner`: a file URL with an absolute path,
    or an http or https URL with a host.
    """
    if inner == "file":
        return rest.startswith("/") and len(rest) > 1
    try:
        host = urlsplit(f"{inner}://{rest}").hostname
    except ValueError:
        return False
    return bool(host)


def composite_uri_problem(uri: str) -> str | None:
    """
    Why `uri` is not a well-formed `<connector>+<url>` origin, or None when it is one, or when it has no connector
    prefix (a bare scheme is checked by the allowlist alone). The text completes "--origin '<uri>' ...".
    """
    match = URI_PATTERN.fullmatch(uri)
    if match is None or "+" not in match.group("scheme"):
        return None
    composite = split_connector_scheme(match.group("scheme"))
    if composite is None or not _valid_inner_url(composite[1], match.group("rest")):
        return (
            "is not <connector>+<absolute URL>: the connector is lowercase letters, digits, '.' or '-', and the URL is "
            "an absolute http, https or file URL (for example slack+https://...)"
        )
    return None


def opened_url(uri: str) -> str:
    """
    The URL a person opens to check an origin (LF-8, D97): the URI without its connector prefix, rebuilt from the
    scheme and the rest of the URI (never a split on '+'). A URI with no connector prefix is returned as it is.
    """
    match = URI_PATTERN.fullmatch(uri)
    if match is None:
        return uri
    composite = split_connector_scheme(match.group("scheme")) if "+" in match.group("scheme") else None
    if composite is None:
        return uri
    return f"{composite[1]}://{match.group('rest')}"

# The most `resources_removed` entries an index keeps (D67). Older entries are pruned first; see _prune_resources_removed.
RESOURCES_REMOVED_CAP = 100


class NotebookError(Exception):
    """
    A notebook command refused, with a message the operator can act on.

    The command-line wrapper prints the message and exits non-zero. Nothing is left half-done when this is raised
    before the folder is created.
    """


class ScopeError(NotebookError):
    """A notebook whose project.toml `scope` key is not a scope term or a list of scope terms (D83)."""


# ---------------------------------------------------------------------------
# Discovery (C.1)
# ---------------------------------------------------------------------------

def _marker_path(folder: Path) -> Path:
    """The marker file of the notebook at `folder`: `<folder>/.ragnart/project.toml`."""
    return folder / RAGNART_DIRNAME / PROJECT_MARKER_FILENAME


def find_project_root(start: Path) -> Path | None:
    """
    Return the nearest notebook folder at or above `start`, or None when there is none.

    The search is git-style: `start` itself is checked first, then each parent in turn, so the innermost
    notebook wins when notebooks are nested (design §4.5: a notebook has no parent).

    A folder counts as a notebook only when `.ragnart/project.toml` exists as a file. A bare `.ragnart/` directory
    does not count: the operator's home folder holds one for its secrets, and it must not make every command under
    the home folder act on a notebook. The path is made absolute without resolving symbolic links, so the
    logical path the operator is in is the one reported.

    Args:
        start: The directory to search from. It need not exist.

    Returns:
        The notebook folder as an absolute path, or None when no ancestor holds a marker.
    """
    current = Path(os.path.abspath(start))
    for candidate in (current, *current.parents):
        if _marker_path(candidate).is_file():
            return candidate
    return None


# ---------------------------------------------------------------------------
# init (C.2)
# ---------------------------------------------------------------------------

def init(
    name: str,
    directory: Path | None,
    registry_client,
    config: dict,
    *,
    folder: Path | None = None,
    source: Path | None = None,
    with_drafts: bool = False,
    with_collateral: bool = False,
) -> dict:
    """
    Create the notebook folder `<directory>/<name>` and publish its record to the registry.

    With `source` (a notebook folder, D81, `ragnart init --from`) the new folder is a fork of that notebook: see
    _fork_plan. Its resources/ files are copied byte-identical with their labels and provenance, and its label counters
    carry over, so new resources number after the highest copied label. The source's settings and tags are copied. Its
    inbox/ and .claude/ are never copied, and nothing else of .ragnart/ except the provenance files. drafts/ is copied
    only with `with_drafts`, and collateral/ only with `with_collateral`. After the folder is created, the fork is
    committed (commit), so the copies are submitted under the new id. The source is only read.

    The order is fixed. The name is checked first, then the folder is checked for existence, for an owner
    (_notebook_owner) and for a denied real path (the filesystem source's deny_real_paths, as `add --origin` applies it).
    Then the record is published with the planned path, and only after the registry accepts it is the folder created.
    So a name the registry already holds (409) creates nothing. When the registry cannot be reached (a transport error,
    or a 5xx answer) the folder is created anyway and the result says the record is not published. The next commit
    publishes it (design §4.5).

    The folder layout is `.ragnart/` (with `provenance/` and `project.toml`, and `index.json`), `resources/`,
    `collateral/`, `inbox/` and `drafts/`. Nothing is indexed here (design §4.5: `init` is not a commit).

    Args:
        name: The notebook's name. It may not be empty and may not hold '/' or ':' (design §14 D45).
        directory: The directory the folder `<directory>/<name>` is created in. Only where the folder goes; the folder has
            no other relation to it. None when `folder` is given.
        folder: The exact notebook folder, created at this path (its parent must exist, the path must not). Exactly one of
            `directory` and `folder` is given; anything else is refused.
        registry_client: A RegistryClient, or a fake with publish_project(project_id, name, path=, owner=, tags=).
        config: The loaded ragnart.yaml. Its crawl roots and users decide who owns the notebook, and its registry name
            becomes the notebook's index registry.
        source: None for a new notebook, or the folder of the notebook to fork (`init --from`). The source must be a
            notebook whose index belongs to this host's registry; it is read, never changed.
        with_drafts: copy the source's drafts/ too. Only valid with `source`.
        with_collateral: copy the source's collateral/ too. Only valid with `source`.

    Returns:
        A dict with name, id, path (absolute), owner, registry (the index registry's name), grounding and capture (both
        read back from the written project.toml), published (bool) and message (a line for the operator). For a fork,
        forked_from ({name, path} of the source), copied ({resources, drafts, collateral}, file counts) and commit (the
        commit's result) are set too; for a new notebook they are None.

    Raises:
        NotebookError: the name is invalid, not exactly one of directory and folder is given, the directory or the folder's
            parent does not exist or is not a directory, the folder exists, the
            owner cannot be decided (see _notebook_owner), the folder lies under a denied real path, or the registry
            refused the name (409). For a fork: the source is not a readable notebook of this registry, this host is not
            the ingestion host, or with_drafts / with_collateral is given without a source. Nothing is created in these
            cases.
        RegistryError: the registry answered with a 4xx other than the 409 refusal, which is not an unreachable registry.
        CatalogueError: the config has zero, or several, filesystem sources (the denied-path check reads the one source).
    """
    if (directory is None) == (folder is None):
        raise NotebookError("init takes exactly one of a directory (--dir) or an exact folder (--folder); nothing was created")
    _check_name(name)
    if folder is not None:
        # The notebook folder is exactly `folder`: its parent must exist and the folder itself must not.
        project_folder = Path(os.path.abspath(folder))
        if not os.path.isdir(project_folder.parent):
            raise NotebookError(
                f"{project_folder.parent} does not exist or is not a directory; init creates no parent folder"
            )
    else:
        if not os.path.isdir(directory):
            raise NotebookError(f"{directory} does not exist or is not a directory; init creates no parent folder")
        project_folder = Path(os.path.abspath(Path(directory) / name))
    if os.path.lexists(project_folder):
        raise NotebookError(f"{project_folder} already exists; init creates a new folder and never adopts an existing one")
    owner = _notebook_owner(project_folder, config)
    registry_name = _index_registry_name(config)
    # A folder under another registry's denied real path is refused on its own (D59), as `add` refuses a file there.
    # The crawl roots do not matter here: a notebook may be created outside them, as before.
    refusal = filesystem_path_refusal(str(project_folder), config, under_crawl_root=False)
    if refusal is not None:
        raise NotebookError(
            f"the filesystem source of registry {registry_name!r} does not admit {project_folder} ({refusal}); "
            "the notebook cannot be created there"
        )
    fork = None
    if source is None:
        if with_drafts or with_collateral:
            raise NotebookError("--with-drafts and --with-collateral need a source notebook (init --from)")
    else:
        # The source is read and the ingestion-host rule checked before anything is created,
        # so a refused fork leaves nothing behind.
        fork = _fork_plan(Path(os.path.abspath(source)), registry_name, with_drafts, with_collateral)
        _refuse_off_host(config)

    project_id = str(uuid.uuid4())
    published = _publish_before_create(registry_client, project_id, name, project_folder, owner)
    try:
        _create_folder(project_folder, name, project_id, registry_name, fork)
    except BaseException:
        # The registry holds a record with no folder behind it, so the record is removed again before the error goes up.
        if published:
            _remove_record_best_effort(registry_client, project_id)
        raise

    marker = parse_project_toml(str(_marker_path(project_folder)))
    commit_result = commit(project_folder, registry_client, config) if fork is not None else None
    if fork is not None:
        message = f"notebook {name} created at {project_folder}, forked from {fork['source_name']} at {fork['source_path']}"
        if not published:
            # The commit publishes the record too, and it has just succeeded, so the record is published now.
            message += "; the record was not published before the copy and the commit published it"
    elif published:
        message = f"notebook {name} created at {project_folder} and published to the registry"
    else:
        message = (
            f"notebook {name} created at {project_folder}; record not published (the registry was unreachable), "
            "the next commit publishes it"
        )
    return {
        "name": name,
        "id": project_id,
        "path": str(project_folder),
        "owner": owner,
        "registry": registry_name,
        "grounding": marker["grounding"],
        "capture": marker["capture"],
        "published": published,
        "message": message,
        "forked_from": None if fork is None else {"name": fork["source_name"], "path": fork["source_path"]},
        "copied": None if fork is None else dict(fork["counts"]),
        "commit": commit_result,
    }


def _check_name(name: str) -> None:
    """Raise NotebookError unless `name` can name a notebook: not blank, and no '/' or ':'."""
    if not name.strip():
        raise NotebookError("a notebook needs a name")
    if not project_name_is_valid(name):
        raise NotebookError(f"the name {name!r} holds a '/' or a ':', and a notebook name may hold neither")


def _crawl_root_owner(folder: Path, config: dict) -> str | None:
    """
    Return the owner of the innermost crawl root that holds `folder`, or None when no crawl root holds it.

    The owner is the one the config maps to that root (ragnart/scanner.py nfs_roots_from_config). With nested roots,
    the deepest one that holds the folder decides the owner.
    """
    best_root: Path | None = None
    best_owner: str | None = None
    for root, owner in nfs_roots_from_config(config):
        root_path = Path(os.path.abspath(root))
        # `in folder.parents` means strictly under the root: the root folder itself is not a place for a notebook.
        if root_path in folder.parents:
            if best_root is None or len(root_path.parts) > len(best_root.parts):
                best_root, best_owner = root_path, owner
    return best_owner


def _notebook_owner(folder: Path, config: dict) -> str:
    """
    Return the owner of a notebook at `folder`: the crawl-root mapping when a crawl root holds it, else the one user.

    A folder under a crawl root takes the owner the config maps to that root (_crawl_root_owner). A folder outside
    every crawl root takes the sole entry of config["users"] (the 'shared' section is ignored). This is a stopgap until
    per-principal ownership (F5). When there is not exactly one user, the folder has no owner that can be decided, and
    the refusal says so.

    Raises:
        NotebookError: no crawl root holds the folder, and config["users"] does not list exactly one user.
    """
    owner = _crawl_root_owner(folder, config)
    if owner is not None:
        return owner
    users = config.get("users") or {}
    owners = [str(entry["owner"]) for entry in users.values() if isinstance(entry, dict) and "owner" in entry]
    if len(owners) == 1:
        return owners[0]
    if not owners:
        detail = "ragnart.yaml lists no user to own it"
    else:
        detail = f"ragnart.yaml lists {len(owners)} users ({', '.join(sorted(set(owners)))}), so the owner is ambiguous"
    raise NotebookError(
        f"{folder} is not under a crawl root of ragnart.yaml, and {detail}; "
        "a notebook outside every crawl root needs exactly one user in ragnart.yaml to own it"
    )


def _index_registry_name(config: dict) -> str:
    """
    Return config registry.name, the registry a new notebook's index is written for.

    Raises NotebookError when the config has no registry name.
    """
    registry = config.get("registry")
    name = registry.get("name") if isinstance(registry, dict) else None
    if not isinstance(name, str) or not name:
        raise NotebookError("ragnart.yaml has no registry.name, and a notebook's index needs the registry it belongs to")
    return name


def _refuse_registry_mismatch(index: dict, config: dict) -> None:
    """
    Refuse to act on a notebook whose index belongs to another registry than this host's ragnart.yaml names.

    A notebook's index names the registry it was made for (where). A commit or add run on a host configured for a
    different registry would submit the notebook's files to the wrong store, so it is refused before anything is touched.

    Raises:
        NotebookError: the index's registry differs from config registry.name. The message names both.
    """
    index_registry = index.get("registry")
    config_registry = _index_registry_name(config)
    if index_registry != config_registry:
        raise NotebookError(
            f"this notebook's index belongs to registry {index_registry!r}, but ragnart.yaml on this host names "
            f"registry {config_registry!r}; run it on the host of registry {index_registry!r}, and nothing was changed"
        )


def _publish_before_create(registry_client, project_id: str, name: str, folder: Path, owner: str) -> bool:
    """
    Publish the notebook's record before its folder exists.

    Returns True when the registry accepted the record, and False when the registry could not be reached (a transport error,
    or a 5xx answer). Raises NotebookError when the registry refused the name (its 409 answer, returned as a dict by
    RegistryClient.publish_project). Any other 4xx answer is raised as RegistryError, since retrying later cannot fix it.
    """
    try:
        answer = registry_client.publish_project(project_id, name, path=str(folder), owner=owner, tags={})
    except httpx.TransportError:
        return False
    except RegistryError as exc:
        if exc.status_code >= 500:
            return False
        raise
    if answer.get("refused"):
        raise NotebookError(f"the registry refused the notebook name {name!r}: {answer.get('reason')}")
    return True


def _remove_record_best_effort(registry_client, project_id: str) -> None:
    """
    Remove the registry record of a notebook whose folder could not be created (follow-up 1 of session 2).

    Best effort: a failure to remove the record is ignored, because the error that stopped `init` is the one the
    operator must see. A record left behind can still be removed later with ragnart's project removal.
    """
    with contextlib.suppress(RegistryError, httpx.HTTPError):
        registry_client.remove_project(project_id)


def _create_folder(
    folder: Path, name: str, project_id: str, registry_name: str, fork: dict | None = None,
) -> None:
    """
    Create the folder layout and its files: `.ragnart/` (with project.toml, index.json and provenance/) and the
    three managed folders. The index is written for `registry_name`.

    With `fork` (_fork_plan's result) the settings, the index, the copied files and their provenance come from the
    source notebook instead of the defaults. The index is written last, after the copies, so an index never names a
    file that is not there yet.

    os.mkdir is used for the folder itself, so a folder that appeared in the meantime is an error, never reused.
    """
    try:
        os.mkdir(folder)
    except FileExistsError:
        raise NotebookError(f"{folder} appeared while the notebook was being published; nothing was created") from None
    for sub in MANAGED_FOLDERS:
        (folder / sub).mkdir()
    marker_dir = folder / RAGNART_DIRNAME
    marker_dir.mkdir()
    (marker_dir / PROVENANCE_DIRNAME).mkdir()
    if fork is None:
        _write_project_toml(folder, name, project_id)
        write_index(folder, _empty_index(registry_name))
        return
    _write_project_toml(folder, name, project_id, _fork_project_toml_text(name, project_id, fork["settings"]))
    for rel in fork["copies"]:
        destination = folder / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(fork["source_root"] / rel, destination)
    for label in fork["labels"]:
        shutil.copy2(provenance_path(fork["source_root"], label), provenance_path(folder, label))
    write_index(folder, fork["index"])


def _project_toml_text(name: str, project_id: str) -> str:
    """
    The text of a new project.toml (design §4.5's template, with the format version of D43).

    The name is written as a JSON string. With ensure_ascii off, JSON's escapes for quote, backslash and control
    characters are all valid TOML basic-string escapes, so the name reads back exactly.
    """
    return _fork_project_toml_text(name, project_id, {})


def _fork_project_toml_text(name: str, project_id: str, settings: dict) -> str:
    """
    The text of a project.toml with `settings` (a fork's: the source's keys other than name, id and format) after the
    identity lines. grounding and capture default to strict and on, as a new notebook's do, and a setting of the
    source overrides them. Each setting is written with _toml_value, so a value reads back as it was.
    """
    merged = {"grounding": "strict", "capture": True, **settings}
    lines = [
        "# Written by `ragnart init` (docs/RAGNART-design.md §4.5). Only `ragnart mv --name` rewrites the name key.",
        f"format = {PROJECT_FORMAT_VERSION}",
        f"name = {json.dumps(name, ensure_ascii=False)}",
        f'id = "{project_id}"',
    ]
    lines += [f"{_toml_key(key)} = {_toml_value(value)}" for key, value in merged.items()]
    return "\n".join(lines) + "\n"


def _toml_key(key: str) -> str:
    """A TOML key: the bare key when it is made of letters, digits, '-' and '_', else the key as a quoted string."""
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else json.dumps(key, ensure_ascii=False)


def _toml_value(value) -> str:
    """
    A TOML value for a setting copied from a source project.toml: a string, a boolean, a number or a list of these.

    Raises NotebookError for any other type, since a value that cannot be written as it was must not be guessed at.
    """
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(_toml_value(item) for item in value) + "]"
    raise NotebookError(f"a project.toml value of type {type(value).__name__} cannot be copied to the fork")


def _write_project_toml(folder: Path, name: str, project_id: str, text: str | None = None) -> None:
    """Write project.toml exclusively (mode 'x' refuses to overwrite). `text` defaults to a new notebook's text."""
    marker = _marker_path(folder)
    with open(marker, "x", encoding="utf-8") as handle:
        handle.write(_project_toml_text(name, project_id) if text is None else text)


# Keys of a source project.toml that a fork does not copy: its own name and id, and the format it writes itself.
_FORK_IDENTITY_KEYS = frozenset({"name", "id", "format"})


def _fork_plan(source_root: Path, registry_name: str, with_drafts: bool, with_collateral: bool) -> dict:
    """
    Read the source notebook and return what a fork copies (D81, `init --from`). Nothing is written here.

    The source must be a notebook with a readable marker and index, and its index must belong to this host's registry
    (registry_name), since a fork's labels are only meaningful there. The copies are every file under resources/ (and
    under collateral/ with `with_collateral`, drafts/ with `with_drafts`), walked as commit walks them; no file under
    inbox/ or .claude/ is ever listed. A copy of a resource or collateral with an index item keeps that item's label:
    the fork gets a pending item for it (no content hash, no outcome, no validated_at), so the fork's first commit
    submits it under the new id. A copy with no item gets its label at that commit. The counters are the source's, so
    a new resource numbers after the highest copied label. The provenance file of each copied label is copied too.

    Returns:
        A dict: source_root, source_name, source_path, settings (the source's project.toml keys other than name, id and
        format), copies (relative paths, sorted per folder), labels (the labels whose provenance is copied), index (the
        fork's index), and counts ({resources, drafts, collateral}: file counts).

    Raises:
        NotebookError: the source has no readable marker or index, or its index belongs to another registry.
    """
    marker = _read_marker_or_none(source_root)
    if marker is None:
        raise NotebookError(f"{source_root} has no readable .ragnart/project.toml; init --from needs a notebook")
    try:
        source_index = read_index(source_root)
    except (OSError, ValueError) as exc:
        raise NotebookError(
            f"{index_path(source_root)} is missing or unreadable ({exc}); init --from needs the source's index"
        ) from exc
    if source_index.get("registry") != registry_name:
        raise NotebookError(
            f"the source notebook's index belongs to registry {source_index.get('registry')!r}, "
            "but ragnart.yaml on this "
            f"host names registry {registry_name!r}; nothing was changed"
        )
    with open(_marker_path(source_root), "rb") as handle:
        raw = tomllib.load(handle)
    settings = {key: value for key, value in raw.items() if key not in _FORK_IDENTITY_KEYS}

    copied_folders = ("resources", "collateral") if with_collateral else ("resources",)
    copies = _fork_content_files(source_root, copied_folders)
    draft_errors: list[str] = []
    drafts = _list_draft_files(source_root, draft_errors) if with_drafts else []
    if draft_errors:
        raise NotebookError(
            "the source notebook's drafts/ cannot be listed completely, so nothing was copied: "
            + "; ".join(draft_errors)
        )

    items = []
    labels = []
    for rel in copies:
        source_item = _item_for_path(source_index, rel)
        if source_item is None:
            continue
        entry = {
            "path": rel,
            "label": source_item["label"],
            "registry": registry_name,
            "key": None,
            "content_hash": None,
            "outcome": None,
            "reason": None,
            "updated_at": None,
        }
        # The add-time mode and its refresh origin describe how the resource is kept, not what the fork holds, so a
        # fork keeps them (a legacy item has none of these fields, and gets none).
        entry.update({key: source_item[key] for key in _CARRIED_FORK_FIELDS if key in source_item})
        items.append(entry)
        if provenance_path(source_root, source_item["label"]).is_file():
            labels.append(source_item["label"])
    index = {
        "format": INDEX_FORMAT_VERSION,
        "registry": registry_name,
        "next": {kind: source_index["next"][kind] for kind in LABEL_KINDS},
        "items": items,
    }
    return {
        "source_root": Path(os.path.abspath(source_root)),
        "source_name": marker["name"],
        "source_path": str(Path(os.path.abspath(source_root))),
        "settings": settings,
        "copies": copies + drafts,
        "labels": labels,
        "index": index,
        "counts": {
            "resources": sum(1 for rel in copies if rel.startswith("resources/")),
            "drafts": len(drafts),
            "collateral": sum(1 for rel in copies if rel.startswith("collateral/")),
        },
    }


def _fork_content_files(source_root: Path, folders: tuple[str, ...]) -> list[str]:
    """
    The relative paths a fork copies from the `folders` of the source, in folder order and sorted within each folder:
    exactly the files commit lists for them (_list_content_files), so a file a `.ragignore` in the source's content
    folder excludes is not copied.

    A missing content folder that the fork does not copy is no error (a hand-made source may lack collateral/). Any
    other listing error (a folder the fork copies is missing, or a `.ragignore` cannot be read) refuses the fork, since
    a copy made from an incomplete listing would silently lose files.

    Raises:
        NotebookError: the listing of a copied folder is incomplete.
    """
    files, errors = _list_content_files(source_root)
    not_copied = {f"{folder}/ is missing or is not a folder" for folder in CONTENT_FOLDERS if folder not in folders}
    blocking = [error for error in errors if error not in not_copied]
    if blocking:
        raise NotebookError(
            "the source notebook's files cannot be listed completely, so nothing was copied: " + "; ".join(blocking)
        )
    return [rel for folder in folders for rel in sorted(path for path in files if path.startswith(folder + "/"))]


# ---------------------------------------------------------------------------
# The notebook reference index (C.3)
# ---------------------------------------------------------------------------

def index_path(project_root: Path) -> Path:
    """The reference index of a notebook: `<project_root>/.ragnart/index.json`."""
    return Path(project_root) / RAGNART_DIRNAME / INDEX_FILENAME


def _empty_index(registry: str | None = None) -> dict:
    """
    The index `init` writes: no items, the label counters at 1 (design §4.5), and the index registry.

    `registry` is the name of the registry the notebook's index belongs to (config registry.name). It is None only for a
    skeleton that is filled in later. `drafts` maps the relative path of a draft to its target-time record (D92(b)).
    """
    return {
        "format": INDEX_FORMAT_VERSION,
        "registry": registry,
        "next": {kind: 1 for kind in LABEL_KINDS},
        "items": [],
        "drafts": {},
    }


def read_index(project_root: Path) -> dict:
    """
    Read `.ragnart/index.json` and return it as a dict.

    Raises NotebookError when the file's format is not INDEX_FORMAT_VERSION. A format-1 file (written by v0.4a) is
    refused with a message that names the F1 index migration, and a later RAGNART's file is refused the same way, so
    an index is never misread.
    """
    path = index_path(project_root)
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    found = data.get("format") if isinstance(data, dict) else None
    if found != INDEX_FORMAT_VERSION:
        hint = (
            " (an index written by v0.4a needs the F1 index migration, utils/rag_notebook_index_migrate.py, first)"
            if found == 1
            else ""
        )
        raise NotebookError(f"{path} has format {found!r}; this RAGNART reads format {INDEX_FORMAT_VERSION}{hint}")
    return data


def generation_of(index: dict) -> int:
    """
    The commit generation of an index (R4, design §10.6): bumped by each commit under the commit lock.

    `generation` is additive: an index written before it has none, which reads as 0.
    """
    return int(index.get("generation", 0))


def write_index(project_root: Path, data: dict) -> None:
    """Write `data` to `.ragnart/index.json` atomically (see _write_json_atomic)."""
    _write_json_atomic(index_path(project_root), data)


def next_label(index: dict, kind: Literal["Resource", "Collateral"]) -> str:
    """
    Return the next label of `kind` (e.g. 'Resource-3') and advance the counter in `index`.

    The counter lives in index["next"], not in the items list, so a label is never reused: removing an item from
    index["items"] does not lower the counter. Gaps are allowed (design §4.5, D47). The caller must write the index
    afterwards for the new counter to persist.

    Args:
        index: The index dict as read_index returns it. It is changed in place.
        kind: 'Resource' or 'Collateral'.

    Raises:
        ValueError: kind is not one of LABEL_KINDS.
    """
    if kind not in LABEL_KINDS:
        raise ValueError(f"unknown label kind {kind!r}: use one of {', '.join(LABEL_KINDS)}")
    number = index["next"][kind]
    index["next"][kind] = number + 1
    return f"{kind}-{number}"


def _default_file_mode() -> int:
    """The mode of a new file under the process umask, 0o666 & ~umask (the umask is read and set back at once)."""
    umask = os.umask(0)
    os.umask(umask)
    return 0o666 & ~umask


def _write_json_atomic(path: Path, data: dict) -> None:
    """
    Write `data` as JSON to `path` so that a reader sees the old file or the new one, never a part-written file.

    The text goes to a temporary file in the same folder, which is then moved over `path` with os.replace. The
    temporary file gets the mode a new file gets under the umask (mkstemp creates it owner-only), so the file is not
    left 0600. The temporary file is removed again when the write fails.
    """
    fd, temp_name = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temp_name, _default_file_mode())
        os.replace(temp_name, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temp_name)
        raise


# ---------------------------------------------------------------------------
# The commit lock (C.4)
# ---------------------------------------------------------------------------

def commit_lock_path(project_root: Path) -> str:
    """The commit lock of a notebook: `<project_root>/.ragnart/commit.lock`."""
    return str(Path(project_root) / RAGNART_DIRNAME / COMMIT_LOCK_FILENAME)


def acquire_commit_lock(project_root: Path) -> int | None:
    """
    Take the notebook's commit lock, or exit the process with EXIT_LOCK_HELD (75) naming the holder.

    This is ragnart/lock.py's acquire_or_exit on the notebook's own lock file, so the holder-line format and the
    fail-fast rule are the same as for the index lock. There is no retry: a second commit on the same notebook, or
    an overlapping run, is told at once who holds the lock (design §10.6, R5 as reduced in v0.4a).

    Returns:
        The lock's file descriptor. The process keeps the lock until it exits. None only when an ancestor process
        already holds this lock (see ragnart/lock.py held_by_ancestor).

    Raises:
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the lock. The holder is printed to stderr.
    """
    return acquire_or_exit(commit_lock_path(project_root))


# ---------------------------------------------------------------------------
# Provenance (C.5)
# ---------------------------------------------------------------------------

def provenance_path(project_root: Path, label: str) -> Path:
    """
    The provenance file of the copy with this label: `<project_root>/.ragnart/provenance/<label>.json`.

    It is keyed by the label, which `add` assigns at copy time (design §4.5 reference index), so a copy made with
    --no-commit has its provenance file before any commit runs.
    """
    return Path(project_root) / RAGNART_DIRNAME / PROVENANCE_DIRNAME / f"{label}.json"


def page_origin(url: str, fetched_at: str) -> dict:
    """The origin of a web page that was saved to a file and added (design §15.2 P3): its URL and fetch time."""
    return {"kind": "page", "url": url, "fetched_at": fetched_at}


def external_origin(uri: str, parent: str | None, title: str | None, accessed_at: str) -> dict:
    """
    The origin of a file brought in from an external system (D72, D73): its URI, the item it belongs to, its title in
    that system, and when it was read from there. `parent` and `title` are None when the operator gave none.
    """
    return {"kind": "external", "uri": uri, "parent": parent, "title": title, "accessed_at": accessed_at}


def path_origin(original: Path) -> dict:
    """The origin of a file that is not an indexed item: the path it was copied from."""
    return {"kind": "path", "path": os.path.abspath(original)}


def draft_origin(path: str, content_hash: str, promoted_at: str) -> dict:
    """
    The origin of a collateral file promoted from a draft (D69, `ragnart promote`).

    `path` is the draft's path relative to the notebook folder ("drafts/launch-notes.md"), `content_hash` the md5 of the
    DRAFT's bytes as promote read them (not the snapshot's: the snapshot adds its ragnart_label line), and `promoted_at`
    the ISO-8601 time of the promotion. It records where the copy came from; no later promote looks it up.
    """
    return {"kind": "draft", "path": path, "hash": content_hash, "promoted_at": promoted_at}


def item_origin_for_path(original: Path, state_db_path: Path, catalogue: dict) -> dict | None:
    """
    Return the item origin of `original` when it is an indexed item in rag_state.db, else None.

    The lookup is read-only: the queue database is opened through a mode=ro URI (the same way the other read-only
    commands open it), and it matches a completed row whose file_path or origin_path is `original`. The origin
    records the row's key and its source id (design D44, §15.2 P3). A missing database gives None, not an error.

    Args:
        original: The file the operator is adding, as typed or as found.
        state_db_path: The path of rag_state.db. It lives in sqlite_dir (ragnart.yaml, D62), which defaults to
            db_base_path/sqlite.
        catalogue: The `sources` mapping of the loaded configuration; it names the row's source from its key.
    """
    db = Path(state_db_path)
    if not db.is_file():
        return None
    absolute = os.path.abspath(original)
    uri = db.absolute().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        row = conn.execute(
            "SELECT file_path FROM ingestion_queue "
            "WHERE status = 'completed' AND (file_path = ? OR origin_path = ?) LIMIT 1",
            (absolute, absolute),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    key = row[0]
    return {"kind": "item", "source_id": source_id_for_key(key, catalogue), "key": key}


def file_origin(original: Path, state_db_path: Path, catalogue: dict) -> dict:
    """The item origin of `original` when it is an indexed item, otherwise its path origin."""
    item = item_origin_for_path(original, state_db_path, catalogue)
    if item is not None:
        return item
    return path_origin(original)


def _read_origins(data: dict) -> list:
    """
    The origins of a provenance file's data, primary first (CF-8, D82).

    `origins` is the list a file written by this version holds. A file written before it has only `origin`, one dict,
    which is then the one and only origin. A file with neither gives [].
    """
    origins = data.get("origins")
    if isinstance(origins, list) and origins:
        return origins
    single = data.get("origin")
    if isinstance(single, dict):
        return [single]
    return []


def _origin_identity(origin: dict):
    """
    What makes two origins the same one: the URI of an external origin or the URL of a page, else the whole origin.

    Two origins with the same URI are one origin, whatever else differs (their titles, their fetch times). The URI is
    compared as _normalised_uri_for_match gives it.
    """
    uri = _origin_uri(origin)
    if uri is not None:
        return ("uri", _normalised_uri_for_match(uri))
    return ("whole", json.dumps(origin, sort_keys=True))


def _uri_takes_over(origins: list, origin: dict) -> bool:
    """
    True when `origin` becomes the primary origin without --primary (CF-8).

    That happens when the copy's primary origin is a path, draft or note origin (no uri or url) and `origin` has a URI:
    a copy whose only origin is a local file gains the web or external source it is matched with as its primary. A
    page, external or item primary is kept unless --primary says otherwise.
    """
    if not origins or _origin_uri(origin) is None:
        return False
    return origins[0].get("kind") in ("path", "draft", "note")


def write_provenance(
    project_root: Path,
    label: str,
    rel_path: str,
    origin: dict,
    added_at: str,
    *,
    overwrite: bool = False,
    further: bool = False,
    primary: bool = False,
) -> Path:
    """
    Write the provenance file of one copy and return its path.

    The file is {"format": 1, "label", "path", "origins": [...], "origin": origins[0], "added_at"} (CF-8, D82): the
    origins list holds every origin the copy has, the first being the primary one, which is what citations and the
    CF-7 metadata use; `origin` mirrors it, so readers that know only `origin` still see the primary. `rel_path` is the
    copy's path relative to the notebook folder, with '/' separators (for example "resources/notes.md"). The file is
    written atomically.

    By default a provenance file is never overwritten: a label is never reused, so an existing file means a bug, and it
    is refused. Three calls write to an existing file:
      - overwrite=True replaces it with a single origin (a promote with --replace, D69).
      - further=True adds `origin` as a further origin of the copy (CF-8, `origin added`): appended, or with
        primary=True inserted first. An origin already there (the same URI or URL, _origin_identity) is not added twice:
        without primary nothing changes; with primary it moves to the front. The path and added_at are kept.
      - further=True on a copy with no provenance file writes one with `origin` alone.
    `primary` means nothing without `further` or on a new file: a new file's first origin is its primary.

    Args:
        project_root: The notebook folder.
        label: The copy's label, e.g. 'Resource-3'.
        rel_path: The copy's path relative to the notebook folder.
        origin: One of page_origin, external_origin, path_origin, item_origin_for_path's result, or draft_origin's result.
        added_at: When the copy was added, as an ISO-8601 string.
        overwrite: True to replace an existing provenance file of this label.
        further: True to add `origin` to the copy's origins, see above.
        primary: With further, True to make `origin` the primary origin.

    Raises:
        ValueError: origin's kind is not one of ORIGIN_KINDS.
        NotebookError: a provenance file for this label already exists and neither overwrite nor further is True, or the
            existing file cannot be read as provenance of this format (nothing is written).
    """
    if origin.get("kind") not in ORIGIN_KINDS:
        raise ValueError(f"unknown origin kind {origin.get('kind')!r}: use one of {', '.join(ORIGIN_KINDS)}")
    path = provenance_path(project_root, label)
    if overwrite or not path.exists():
        origins, kept_path, kept_added_at = [origin], rel_path, added_at
    elif not further:
        raise NotebookError(f"a provenance file for {label} already exists at {path}; labels are never reused")
    else:
        recorded = _read_provenance_or_none(project_root, label)
        origins = list(_read_origins(recorded))
        kept_path, kept_added_at = recorded.get("path", rel_path), recorded.get("added_at", added_at)
        identity = _origin_identity(origin)
        primary = primary or _uri_takes_over(origins, origin)
        position = next((i for i, held in enumerate(origins) if _origin_identity(held) == identity), None)
        if position is None:
            if primary:
                origins.insert(0, origin)
            else:
                origins.append(origin)
        elif primary and position != 0:
            origins.insert(0, origins.pop(position))
        else:
            return path
    _write_json_atomic(
        path,
        {
            "format": PROJECT_FORMAT_VERSION,
            "label": label,
            "path": kept_path,
            "origins": origins,
            "origin": origins[0],
            "added_at": kept_added_at,
        },
    )
    return path


# ---------------------------------------------------------------------------
# commit (C.6)
# ---------------------------------------------------------------------------

@dataclass
class _Candidate:
    """
    One file this commit will submit.

    rel is the path relative to the notebook folder ('resources/notes.md'); path is the file on disk; content_hash
    and modified_at describe the bytes read for this run; item is the file's index item, or None when the index
    has no item for it yet (the file was placed by hand).
    """

    rel: str
    path: Path
    content_hash: str
    modified_at: str
    item: dict | None
    # The file type the registry is given: the fetched fragment's for a non-cached pointer, else the file's own suffix.
    file_type: str | None = None
    # The md5 of the .ptr file, for a non-cached pointer whose origin was fetched (None for every other file).
    pointer_hash: str | None = None

    def __post_init__(self) -> None:
        if self.file_type is None:
            self.file_type = _file_type(self.rel)


def commit(
    project_root: Path, registry_client, config: dict, *, only: set[str] | None = None, refresh: bool = False,
    config_dir: Path | None = None,
) -> dict:
    """
    Make the registry's copy of the notebook's managed files match the folder, and report what was done.

    The steps, in order (docs/RAGNART-design.md §10.6, §7.3):
      1. R14: refuse a commit that is not run on the ingestion host.
      2. Read the marker, then take .ragnart/commit.lock. A second commit, or the NAS run, is refused at once (exit 75).
      3. Publish the project record. Publishing is idempotent; a refusal (for example the name is taken) aborts here,
         before any file is submitted.
      4. Walk resources/ and collateral/ and hash each file (R1, R2). Read the registry's items of this project.
      5. Poll: a pending item whose earlier request is recorded is read once from the registry (_poll_pending), and is
         not planned again this run. Plan: a file is submitted when it is new to the index, changed, or missing from the
         registry (see _needs_submit).
      6. Submit the planned resources first (a new one gets its label now), then format-check each planned collateral/
         file against the index as it now stands (D69, check_collateral_format, so a resource new in this commit is
         linkable); one with findings is refused on its own (result["format_refused"]) and is not submitted. Unchanged
         indexed collateral is not checked. Then submit the collateral that passed.
      7. Wait for each request, so the registry works on the files in parallel. A request not terminal after the wait
         leaves its item pending with its request id, for step 5 of the next commit.
      8. Delete the managed items of files that are gone, when the marker still names this project (R13).

    The index is written after each phase. A label therefore reaches the disk before its file is submitted.

    `only` makes this a single-path commit (D69, `ragnart promote`). Only the files whose relative paths are in `only`
    are walked into the plan, so every other file stays pending, whatever its state. The deletion sweep (step 7) does
    not run: a file that is gone is not an error of a single-path commit, so result["deletion_skipped"] stays None and
    only the index is pruned and written. With `only` None (the default) the commit is the sweep described above.

    Args:
        project_root: The notebook folder.
        registry_client: A RegistryClient, or a fake with publish_project, items, upsert_bytes, wait and delete.
        config: The loaded ragnart.yaml. The filesystem source's secret proves the host; the crawl roots give the owner.
        only: None for the whole sweep, or the set of relative paths (for example {"collateral/x.md"}) to submit alone.
        refresh: True to resubmit every resources/ .url, so the registry checks each target again (D92(d)). Only a
            whole-folder commit (only None) refreshes; with only set, refresh is ignored.
        config_dir: The folder declared connector paths resolve against, for the fetch of a non-cached pointer (None: the
            folder of the configuration file, when one can be named).

    Returns:
        A dict with name, id, path; files (one row per file submitted this run: path, label, outcome, reason);
        unchanged (a count); skipped (paths changed while they were hashed, not submitted); deleted (paths whose registry
        item was deleted); delete_failed ([{path, error}]); format_refused ([{path, label, findings}], the collateral
        files the format check refused, label None for a file with no index item yet); deletion_skipped (None, or why the
        deletion phase did not run); and counts (the number of rows per outcome, plus unchanged, skipped, deleted,
        delete_failed and format_refused).

    Raises:
        NotebookError: this is not the ingestion host, the folder has no readable marker, the owner cannot be decided
            (see _notebook_owner), or the registry refused the project record.
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    _refuse_off_host(config)
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; commit needs a notebook")
    owner = _notebook_owner(root, config)

    lock_fd = acquire_commit_lock(root)
    try:
        return _commit_locked(
            registry_client, config, root, marker, owner, only=only, refresh=refresh, config_dir=config_dir,
        )
    finally:
        # Closing the descriptor releases the lock. A commit started under a `run` wrapper holds no fd (None).
        if lock_fd is not None:
            os.close(lock_fd)


def _commit_locked(
    registry_client,
    config: dict,
    root: Path,
    marker: dict,
    owner: str,
    *,
    only: set[str] | None,
    publish: bool = True,
    refresh: bool = False,
    config_dir: Path | None = None,
) -> dict:
    """
    The body of commit, for a caller that already holds the notebook's commit lock (D69, `promote` takes it once for its
    snapshot and this commit together). Steps 2 to 8 of commit, with the same result. The caller checks the off-host
    rule, reads the marker and the owner, and takes and releases the lock.

    `publish` False skips step 3 for a caller that has published the project record already (`promote` does, before it
    writes the snapshot, so a refused record leaves nothing behind).

    `refresh` resubmits every resources/ .url of a whole-folder commit (D92(d)); see commit. `config_dir` is the folder the
    declared connectors of the configuration resolve against, for the fetch of a non-cached pointer (see commit).
    """
    project_id = marker["id"]
    # gc runs first, best-effort (NB-B7): a failure is reported as a warning and never aborts the commit.
    gc_warnings = _gc_at_commit(root, marker)
    index = read_index(root)
    _refuse_registry_mismatch(index, config)
    # R4: the commit takes its generation now, under the lock and before the walk. An add that placed its files earlier
    # holds an older generation, so this commit covers it (_commit_or_wait). The rest of the commit uses this index.
    index["generation"] = generation_of(index) + 1
    write_index(root, index)
    if publish:
        _publish_record_for_commit(registry_client, marker, root, owner)
    registry_hashes = _registry_hashes(registry_client, project_id)
    files, walk_errors = _list_content_files(root)
    result = _new_result(marker, root)
    if gc_warnings:
        result["warnings"] = gc_warnings
    # A rename keeps its label (D81). Only a whole-folder commit with a complete listing decides renames: a file the
    # listing missed would look vanished.
    renamed: frozenset[str] = frozenset()
    if only is None and not walk_errors:
        renamed = _apply_renames(root, index, project_id, _detect_renames(files, index))
    plan_files = files if only is None else {rel: path for rel, path in files.items() if rel in only}
    # A pending item whose request an earlier commit recorded is polled, not re-submitted (_poll_pending). Its file is not
    # planned again this run, whatever the outcome of the poll.
    polled = _poll_pending(registry_client, root, index, plan_files, project_id, renamed)
    polled_rels = {item["path"] for item in polled}
    plan_files = {rel: path for rel, path in plan_files.items() if rel not in polled_rels}
    # A whole-folder refresh re-fetches each cached resource first (D100, decision B), so its copy is planned below.
    if only is None and refresh:
        _refresh_cached(root, plan_files, index, result, config=config, config_dir=config_dir)
    fetch_states = _fetch_state_paths(index)
    candidates = _plan_submissions(
        plan_files, index, registry_hashes, project_id, result, refresh_urls=(only is None and refresh),
    )
    # The index is written when a row of an origin or a refused pointer (origin_rows) or a cleared fetch state changed
    # an item in _plan_submissions: a gone link is missing, a restored one is cleared, a renamed pointer is refused.
    if result.get("origin_rows") or _fetch_state_paths(index) != fetch_states:
        write_index(root, index)
    # The non-cached pointers are fetched here, in a folder that lasts until they are submitted (D100 step 8).
    with tempfile.TemporaryDirectory(prefix="ragnart-fetch-") as fetch_root:
        pointer_candidates = _plan_pointers(
            root, plan_files, index, registry_hashes, project_id, result, config=config, config_dir=config_dir,
            fetch_root=fetch_root, refresh=(only is None and refresh),
        )
        # Resources first: a resource new in this commit gets its label here, so the format check of the collateral
        # below sees it (and its provenance origin). Then the collateral, format-checked against that index.
        resource_candidates = sorted(
            [cand for cand in candidates if not cand.rel.startswith("collateral/")] + pointer_candidates,
            key=lambda cand: cand.rel,
        )
        collateral_candidates = [cand for cand in candidates if cand.rel.startswith("collateral/")]
        submissions = _submit_candidates(
            registry_client, root, index, resource_candidates, project_id, owner, renamed=renamed,
        )
    # A new collateral file of an interrupted promote keeps the label its promote record gives it (D69), or is refused.
    collateral_candidates, orphan_labels, orphan_refusals = _adopt_orphans(collateral_candidates, index, root)
    collateral_candidates = _format_gate(collateral_candidates, root, index, result)
    submissions += _submit_candidates(
        registry_client, root, index, collateral_candidates, project_id, owner, orphan_labels, renamed=renamed,
    )
    # Settled in path order, as every candidate of a commit always was (collateral/ sorts first). The result rows are in
    # label order (_result_row_sort_key), the refusals of orphans (_adopt_orphans) merged in with the submitted items.
    submissions.sort(key=lambda pair: pair[0]["path"])
    _settle_submissions(registry_client, root, index, submissions, renamed=renamed, polled=polled)
    # The rows of a failed or missing origin (_plan_pointers) join the rows of the submitted files; they are not a key of
    # the result of their own.
    origin_rows = result.pop("origin_rows", [])
    result["files"] = sorted(
        _file_rows([item for item, _request_id in submissions] + polled) + orphan_refusals + origin_rows,
        key=_result_row_sort_key,
    )
    _delete_phase(
        registry_client, root, index, files, registry_hashes, project_id, walk_errors, result,
        enabled=(only is None),
    )
    return _with_counts(result)


def _gc_at_commit(root: Path, marker: dict) -> list[str]:
    """
    Run gc's removals for a commit that already holds the commit lock (NB-B7). Returns the warnings: one line naming the
    error when gc fails, so the commit goes on and the operator sees why the inbox was not cleaned; nothing else.
    """
    try:
        _gc_locked(root, marker)
    except Exception as exc:  # gc is housekeeping: whatever it hits, the commit still runs
        return [f"gc did not run: {exc}"]
    return []


def _refuse_off_host(config: dict) -> None:
    """
    Refuse a commit that is not started on the ingestion host (docs/RAGNART-design.md §10.6 R14).

    Only the ingestion host holds the filesystem source's secret file, so the host is the ingestion host when that file
    (rag.nas_ingest.secrets.<filesystem source id>) exists and is readable here. No new config key is needed for this.

    Raises:
        NotebookError: the filesystem source is not single, or its secret file is not configured, missing or unreadable
            on this host. The message names the source id.
    """
    try:
        source_id = single_source_id(config["sources"], CONNECTOR_FILESYSTEM)
    except (CatalogueError, KeyError, TypeError) as exc:
        raise NotebookError(f"ragnart.yaml sources: {exc}") from exc
    try:
        secret = config["rag"]["nas_ingest"]["secrets"][source_id]
    except (KeyError, TypeError):
        secret = None
    if not secret or not os.path.isfile(secret) or not os.access(secret, os.R_OK):
        raise NotebookError(
            f"this host is not the ingestion host: the secret file of source {source_id!r} "
            f"(rag.nas_ingest.secrets.{source_id}) is not readable here, so commit cannot submit; "
            "run commit on the ingestion host"
        )


def _read_marker_or_none(root: Path) -> dict | None:
    """Return the parsed .ragnart/project.toml of the notebook, or None when it is missing, unreadable or invalid."""
    try:
        return parse_project_toml(str(_marker_path(root)))
    except OSError:
        return None


def _same_directory(path: str, root: Path) -> bool:
    """True when `path` exists and is the same directory as `root` (os.path.samefile); False when either cannot be stat'ed."""
    try:
        return os.path.samefile(path, root)
    except OSError:
        return False


def _resolve_copy_refusal(registry_client, marker: dict, root: Path, owner: str, registered_path: str) -> dict:
    """
    Answer a registry refusal of a record published at a path other than the one it is registered at.

    The notebook is a copy when the marker at the registered path still holds the same id: the original is still
    there, so this folder is refused and nothing is committed. Otherwise the original moved away (its folder is gone,
    or its marker now names another notebook), so this folder is the record's new home and the publish is repeated
    with move=True. Returns the answer of that publish.

    A registered path that is the same directory as root under another spelling (a symlink, a case difference on
    macOS, a logical cwd against its realpath) is this notebook itself, so the record takes this spelling with move=True
    and the marker is not read.
    """
    if _same_directory(registered_path, root):
        return registry_client.publish_project(
            marker["id"], marker["name"], path=str(root), owner=owner, tags=marker["tags"], move=True,
        )
    original = _read_marker_or_none(Path(registered_path))
    if original is not None and original.get("id") == marker["id"]:
        raise NotebookError(
            f"{root} is a copy of the notebook registered at {registered_path} (the same id, {marker['id']}); "
            "nothing was committed. Make this folder its own notebook with `ragnart init` in a new folder "
            "(copying an existing notebook's history is not supported yet)"
        )
    return registry_client.publish_project(
        marker["id"], marker["name"], path=str(root), owner=owner, tags=marker["tags"], move=True,
    )


def _publish_record_for_commit(registry_client, marker: dict, root: Path, owner: str) -> None:
    """
    Publish the project record on every commit, so a record that `init` could not publish appears now.

    The publish is idempotent. A refusal at another registered path is resolved by _resolve_copy_refusal: a copy
    is refused with the registered path named, a moved notebook is republished at its new path. Any other refusal
    (409: the name is held by another project, or the project is homed on another source) raises NotebookError
    before any file is submitted.
    """
    answer = registry_client.publish_project(marker["id"], marker["name"], path=str(root), owner=owner, tags=marker["tags"])
    if answer.get("refused") and answer.get("registered_path"):
        answer = _resolve_copy_refusal(registry_client, marker, root, owner, answer["registered_path"])
    if answer.get("refused"):
        raise NotebookError(
            f"the registry refused the record of notebook {marker['name']!r}: {answer.get('reason')}; nothing was submitted"
        )


def _registry_hashes(registry_client, project_id: str) -> dict[str, str | None]:
    """Return {key: content_hash} for every managed item the registry holds for this project."""
    return {item["key"]: item.get("content_hash") for item in registry_client.items(project_id=project_id)}


def _joined(relpath: str, name: str) -> str:
    """Join a walk-relative folder path ('.' for the top) and an entry name, with '/' separators."""
    return name if relpath in ("", ".") else f"{relpath}/{name}"


def _walk_matched(top: Path, errors: list[str]) -> list[Path]:
    """
    Return the files under the folder ``top`` that no ignore rule excludes, as absolute paths in walk order.

    The rules are those of RagIgnoreMatcher rooted at ``top`` with no global file: the built-in transient-file patterns
    and any `.ragignore` inside ``top``. A folder a rule excludes is not descended into. An in-progress copy (TEMP_PREFIX)
    and a `.ragignore` file are never returned. An unreadable sub-folder or `.ragignore` is recorded in ``errors``.
    """
    matcher = RagIgnoreMatcher(str(top), None)
    found: list[Path] = []
    # os.walk reports an unreadable sub-folder through onerror and then skips it, so the error is recorded here.
    for dirpath, dirnames, filenames in os.walk(top, onerror=lambda exc: errors.append(str(exc))):
        kept_dirs = []
        for name in dirnames:
            excluded = _excluded_by_ragignore(
                matcher, lambda: matcher.is_dir_excluded(dirpath, name), dirpath, name, errors,
            )
            if not excluded:
                kept_dirs.append(name)
        dirnames[:] = kept_dirs
        for name in filenames:
            if name.startswith(TEMP_PREFIX) or name == RAGIGNORE_FILENAME:
                continue
            path = Path(dirpath) / name
            if _excluded_by_ragignore(matcher, lambda: matcher.is_path_excluded(str(path)), dirpath, name, errors):
                continue
            found.append(path)
    return found


def _list_content_files(root: Path) -> tuple[dict[str, Path], list[str]]:
    """
    Return the files under resources/ and collateral/ as {relative path: absolute path}, with the errors met.

    Every sub-folder is walked. A file is a member of the notebook (design D35) unless a `.ragignore` file or the
    built-in transient-file patterns (D95) exclude it. The `.ragignore` files that apply are the ones that live inside
    the notebook's content folders (D81, which `rm` writes). Each content folder has its own matcher, rooted at that
    folder with no global file, so a `.ragignore` in the notebook root, outside the content folders, or above the
    notebook, never applies. A folder a rule excludes is not walked. The `.ragignore` files themselves are never listed, and neither is an in-progress
    `add` copy, whose name starts with TEMP_PREFIX. A managed folder that is missing or cannot be read adds an error and
    contributes no files. The caller then skips the deletion phase, because an empty listing must never read as "every
    file is gone". A `.ragignore` that cannot be read adds an error and keeps the files it would have excluded.
    """
    files: dict[str, Path] = {}
    errors: list[str] = []
    for folder in CONTENT_FOLDERS:
        top = root / folder
        if not top.is_dir():
            errors.append(f"{folder}/ is missing or is not a folder")
            continue
        for path in _walk_matched(top, errors):
            files[path.relative_to(root).as_posix()] = path
    return files, errors


def _excluded_by_ragignore(matcher: RagIgnoreMatcher, decide: Callable[[], bool], dirpath: str, name: str,
                           errors: list[str]) -> bool:
    """
    Ask the matcher about one entry of a content folder. A `.ragignore` that cannot be read is an error (it goes into
    `errors`, so the deletion phase does not run), and the entry is kept, so a read error never drops a file.
    """
    try:
        return decide()
    except OSError as exc:
        errors.append(f"cannot read the .ragignore rules for {Path(dirpath) / name}: {exc}")
        return False


def _list_draft_files(root: Path, errors: list[str]) -> list[str]:
    """
    Return the relative paths of the files under drafts/, sorted (D69), and record the walk's errors in ``errors``.

    drafts/ is not a content folder, so it is never walked by the commit. Unlike a content folder it may be missing (a
    notebook initialised before D69 has none), which is not an error: there are simply no drafts. The walk is the
    content folders' walk (_walk_matched): an in-progress copy (TEMP_PREFIX), a `.ragignore` file and a file or folder
    the built-in transient-file patterns match are skipped. An unreadable sub-folder or `.ragignore` inside drafts/ is
    recorded in ``errors``, and the listing is then incomplete: a file missing from it is not known to be gone.
    """
    top = root / "drafts"
    if not top.is_dir():
        return []
    found = [path.relative_to(root).as_posix() for path in _walk_matched(top, errors)]
    return sorted(found)


def _hash_if_unchanged(path: Path) -> tuple[str, str] | None:
    """
    Return (md5 hex digest, ISO-8601 UTC modified time) of the file, or None when it cannot be hashed unchanged (R1).

    The size and mtime are read before and after the hash. A file whose size or mtime moved while it was read may be
    a mix of two versions, so it is not used. A file that vanished or became unreadable is not used either. In both
    cases this run does not submit the file, and the next run will.
    """
    try:
        before = os.stat(path)
        _size, digest = hash_file(str(path))
        after = os.stat(path)
    except OSError:
        return None
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        return None
    modified_at = datetime.fromtimestamp(after.st_mtime, tz=timezone.utc).isoformat()
    return digest, modified_at


def _needs_submit(item: dict | None, digest: str, registry_hash: str | None) -> bool:
    """
    Decide whether a file with this digest must be submitted this run.

    - A file with no index item is new: submit it.
    - A file whose recorded hash differs from the digest is changed: submit it under its existing label.
    - A file the index recorded as refused, with the same hash, is not resubmitted. It is resubmitted once its
      content changes (design C3). A refused resources/ .url is also resubmitted by a whole-folder commit with refresh
      (D92(d)).
    - A file the index recorded as indexed, with the same hash, is submitted only when the registry does not hold it with
      that hash (the registry lost it, or holds another version).
    - Any other outcome (pending, failed) with the same hash is submitted again. A pending item with a recorded request
      is not reached here: _poll_pending settles it or leaves it in flight first.
    """
    if item is None:
        return True
    if item.get("content_hash") != digest:
        return True
    outcome = item.get("outcome")
    if outcome == "refused":
        return False
    if outcome == "indexed":
        return registry_hash != digest
    return True


def _key_prefix(project_id: str) -> str:
    """The key prefix of every managed item of a notebook: 'ragnart://<id>/'."""
    return f"{RAGNART_KEY_PREFIX}{project_id}/"


def _key_for(project_id: str, rel: str) -> str:
    """The registry key of the managed file at `rel`: 'ragnart://<id>/<rel>'."""
    return _key_prefix(project_id) + rel


def _managed_rel(key: str, project_id: str) -> str | None:
    """
    Return the relative path of a registry key of this notebook when it names a managed folder, else None.

    A key of this notebook under inbox/, or any key of another project, is not a managed item and returns None.
    """
    prefix = _key_prefix(project_id)
    if not key.startswith(prefix):
        return None
    rel = key[len(prefix):]
    return rel if rel.split("/", 1)[0] in CONTENT_FOLDERS else None


def _is_url_resource(rel: str) -> bool:
    """True for a resources/ .url: a pointer whose target a connector may claim and re-check (D92)."""
    return _top_folder(rel) == "resources" and _file_type(rel) == "url"


def _is_pointer_resource(rel: str) -> bool:
    """True for a resources/ .ptr: the pointer of a non-cached resource (D100), which holds an origin's URI, not content."""
    return _top_folder(rel) == "resources" and rel.endswith(POINTER_SUFFIX)


def _tracked_hash(item: dict) -> str | None:
    """
    The hash commit compares a file's bytes with for an index item: the md5 of its .ptr file for a non-cached item
    (pointer_hash), else its content hash. A cached item has no pointer_hash, so it is its content hash, as before.
    """
    if item.get("cache") == CACHE_NON_CACHED:
        return item.get("pointer_hash")
    return item.get("content_hash")


GONE_LINK_REASON = "the link's target is gone; the last indexed copy is kept"
POINTER_ELSEWHERE_REASON = "a pointer is kept only as resources/<name>.ptr; rename it back or remove it"


def _is_gone_symlink(path: Path) -> bool:
    """True for a symbolic link whose target no longer exists (it cannot be hashed, and is not a file that changed)."""
    return path.is_symlink() and not path.exists()


def _stray_pointer_refusal(rel: str, item: dict | None) -> str | None:
    """
    The reason a file outside resources/*.ptr is refused because it holds a pointer (D100): a pointer is kept only as
    resources/<name>.ptr, so its text is never uploaded as the bytes of another file. Refused are any .ptr under
    collateral/, and a file that is not a pointer but whose item is non-cached (a .ptr renamed to another suffix). None
    for every other file.
    """
    if _is_pointer_resource(rel):
        return None
    if _top_folder(rel) == "collateral" and rel.endswith(POINTER_SUFFIX):
        return POINTER_ELSEWHERE_REASON
    if item is not None and item.get("cache") == CACHE_NON_CACHED:
        return POINTER_ELSEWHERE_REASON
    return None


def _fetch_state_paths(index: dict) -> set[str]:
    """The paths of the index items that carry a fetch_state (missing or stale), to see whether a commit changed any."""
    return {item["path"] for item in index["items"] if "fetch_state" in item}


def _plan_submissions(
    files: dict[str, Path],
    index: dict,
    registry_hashes: dict[str, str | None],
    project_id: str,
    result: dict,
    *,
    refresh_urls: bool = False,
) -> list[_Candidate]:
    """
    Hash each file and return the ones this run must submit. Unchanged files are counted; skipped files are listed.

    A file that could not be hashed unchanged goes to result["skipped"] and is not submitted.

    A .url in resources/ is planned by _needs_submit like every other file: it is submitted when it is new, changed, or
    missing from the registry, and a refused one only when its pointer changes. `refresh_urls` (commit --refresh) also
    submits every resources/ .url, whatever _needs_submit says, so the registry checks each target again (D92(d)).

    A file that holds a pointer outside resources/*.ptr is refused, not submitted (_stray_pointer_refusal). A file that
    hashes fine and has a fetch_state has it cleared when it has no refresh URI, or when the state is a gone link (the link
    is back). A cached copy with a refresh URI keeps a state that --refresh set, until --refresh fetches it again. The
    refused rows and the cleared items reach the index: commit writes it when they exist (_fetch_state_paths).
    """
    items_by_path = {item["path"]: item for item in index["items"]}
    candidates: list[_Candidate] = []
    for rel in sorted(files):
        if _is_pointer_resource(rel):
            # A resources/ .ptr is never uploaded as its own bytes: _plan_pointers fetches the origin it names (D100).
            continue
        item = items_by_path.get(rel)
        refusal = _stray_pointer_refusal(rel, item)
        if refusal is not None:
            if item is not None:
                _set_fields(item, outcome="refused", reason=refusal)
            result.setdefault("origin_rows", []).append(
                {"path": rel, "label": item["label"] if item is not None else None, "outcome": "refused",
                 "reason": refusal},
            )
            continue
        stable = _hash_if_unchanged(files[rel])
        if stable is None:
            if _is_gone_symlink(files[rel]) and item is not None and item.get("content_hash") is not None:
                # A link whose target is gone is a missing origin: the last indexed copy stays (D100), it is not a
                # file that changed while it was read.
                reason = GONE_LINK_REASON
                _set_origin_state(item, STATE_MISSING, reason)
                result.setdefault("origin_rows", []).append(
                    {"path": rel, "label": item["label"], "outcome": STATE_MISSING, "reason": reason},
                )
                continue
            result["skipped"].append(rel)
            continue
        digest, modified_at = stable
        if item is not None and "fetch_state" in item and (
            not item.get("refresh_uri") or item.get("fetch_reason") == GONE_LINK_REASON
        ):
            # The file hashes fine again: a restored link, or a copy whose origin is not checked by a plain commit.
            _clear_origin_state(item)
        recheck = refresh_urls and _is_url_resource(rel)
        if recheck or _needs_submit(item, digest, registry_hashes.get(_key_for(project_id, rel))):
            candidates.append(_Candidate(rel, files[rel], digest, modified_at, item))
        else:
            result["unchanged"] += 1
    return candidates


def _top_folder(rel: str) -> str:
    """The first path component of a relative path: 'resources' for 'resources/a/b.md'."""
    return rel.split("/", 1)[0]


def _set_origin_state(item: dict, state: str, reason: str, at: str | None = None) -> None:
    """
    Record on an indexed item that its origin could not be fetched (D100): fetch_state ("missing" or "stale"), the
    reason, and the time checked. It is an overlay on the outcome: the item keeps its outcome, its copy and its hash.
    """
    item["fetch_state"] = state
    item["fetch_reason"] = reason
    item["fetch_checked_at"] = at if at is not None else _utc_now()


def _clear_origin_state(item: dict) -> None:
    """Drop the fetch_state fields of an item whose origin fetched again (_set_origin_state's counterpart)."""
    for field in ("fetch_state", "fetch_reason", "fetch_checked_at"):
        item.pop(field, None)


def _pointer_uri(pointer: Path, config: dict, base_dir: Path | None) -> tuple[str | None, str | None]:
    """
    Return (the origin URI a .ptr holds, None) when a connector claims it, else (None, why it cannot be fetched). A
    pointer that is not one readable line, a URI that is not well formed, or a URI no connector claims is not fetched:
    its resource fails (no upload).
    """
    try:
        uri = read_pointer(pointer)
    except ValueError as exc:
        return None, str(exc)
    problem = composite_uri_problem(uri)
    if problem is not None:
        return None, f"'{uri}' {problem}"
    if claim_connector_type(uri, config, base_dir) is None:
        return None, f"unsupported item type: no connector claims {uri}"
    return uri, None


def _pointer_settled(item: dict | None, digest: str, registry_hash: str | None) -> bool:
    """
    True when a non-cached pointer needs no fetch on a plain commit: it is indexed, its pointer file is unchanged, and the
    registry holds the content the item records for its key. A new pointer, a changed one, one whose last fetch failed or
    is pending, and one the registry lost (or holds under another hash, or under no key after a rename) is fetched.

    A pointer the registry refused (outcome refused) with the same pointer hash is settled too: like a refused .url
    (_needs_submit), it is fetched again only by commit --refresh or once its pointer changes. The exception is a pointer
    refused for being kept outside resources/*.ptr (POINTER_ELSEWHERE_REASON): renamed back to .ptr, it is fetched.
    """
    if item is None or item.get("cache") != CACHE_NON_CACHED or item.get("pointer_hash") != digest:
        return False
    if item.get("outcome") == "refused":
        return item.get("reason") != POINTER_ELSEWHERE_REASON
    return (
        item.get("outcome") == "indexed"
        and item.get("content_hash") is not None
        and registry_hash == item.get("content_hash")
    )


def _origin_reason(exc: OriginFetchError) -> str:
    """The reason a failed fetch shows: 'origin gone' for a missing origin, 'origin not fetched' for a stale one."""
    lead = "origin gone" if exc.state == STATE_MISSING else "origin not fetched"
    return f"{lead}: {exc.reason}"


def _plan_pointers(
    root: Path,
    files: dict[str, Path],
    index: dict,
    registry_hashes: dict[str, str | None],
    project_id: str,
    result: dict,
    *,
    config: dict,
    config_dir: Path | None,
    fetch_root: str,
    refresh: bool,
) -> list[_Candidate]:
    """
    Fetch each non-cached pointer of resources/ that needs it, and return the candidates whose fetched bytes must be
    uploaded (D100, step 8). A pointer needs a fetch when `refresh` is set, or when _pointer_settled is False.

    A fetched fragment whose bytes equal the item's content hash, which the registry holds, is unchanged: no upload, the
    pointer hash and fetch time are kept. Any other fragment is a candidate, uploaded with its fetched file type under
    the pointer's key (_submit_candidates).

    A pointer whose content is not a claimable URI fails its resource, with no fetch and no upload. A fetch that fails
    with no copy held (the first fetch) fails the resource. A fetch that fails with a copy held keeps the copy and the
    last indexed content: the item takes fetch_state (missing or stale) through _set_origin_state, and its pointer hash
    stays the one it had, so the next plain commit fetches a changed pointer again. Every row of a failure goes to
    result["origin_rows"], merged into the commit's rows by commit (which then drops the key).
    """
    items_by_path = {item["path"]: item for item in index["items"]}
    base_dir = connector_base_dir(config_dir)
    candidates: list[_Candidate] = []
    changed = False
    for number, rel in enumerate(sorted(files)):
        if not _is_pointer_resource(rel):
            continue
        item = items_by_path.get(rel)
        stable = _hash_if_unchanged(files[rel])
        if stable is None:
            result["skipped"].append(rel)
            continue
        pointer_digest = stable[0]
        key = _key_for(project_id, rel)
        if not refresh and _pointer_settled(item, pointer_digest, registry_hashes.get(key)):
            result["unchanged"] += 1
            continue

        uri, problem = _pointer_uri(files[rel], config, base_dir)
        fetched: FetchedOrigin | None = None
        failure: tuple[str, str] | None = None
        if problem is not None:
            failure = ("failed", problem)
        else:
            dest = Path(fetch_root) / str(number)
            dest.mkdir()
            try:
                fetched = fetch_origin(uri, config, dest, config_dir=config_dir)
            except OriginFetchError as exc:
                failure = (exc.state, _origin_reason(exc))

        if failure is not None:
            state, reason = failure
            kept_copy = item is not None and item.get("content_hash") is not None and state != "failed"
            if kept_copy:
                _set_origin_state(item, state, reason)
                changed = True
                result.setdefault("origin_rows", []).append(
                    {"path": rel, "label": item["label"], "outcome": state, "reason": reason},
                )
                continue
            if item is None:
                item = _new_item(index, rel)
            _set_fields(
                item, key=key, cache=CACHE_NON_CACHED, pointer_hash=pointer_digest, outcome="failed", reason=reason,
            )
            changed = True
            result.setdefault("origin_rows", []).append(
                {"path": rel, "label": item["label"], "outcome": "failed", "reason": reason},
            )
            continue

        _size, digest = hash_file(fetched.path)
        if (
            item is not None and item.get("outcome") == "indexed" and item.get("content_hash") == digest
            and registry_hashes.get(key) == digest
        ):
            item.update(cache=CACHE_NON_CACHED, pointer_hash=pointer_digest, fetched_at=_utc_now())
            _clear_origin_state(item)
            changed = True
            result["unchanged"] += 1
            continue
        modified_at = fetched.modified_at or _utc_now()
        candidates.append(_Candidate(
            rel, Path(fetched.path), digest, modified_at, item,
            file_type=fetched.file_type, pointer_hash=pointer_digest,
        ))
    if changed:
        write_index(root, index)
    return candidates


def _refresh_cached(
    root: Path,
    files: dict[str, Path],
    index: dict,
    result: dict,
    *,
    config: dict,
    config_dir: Path | None,
) -> None:
    """
    Fetch the origin of each cached resource that has a refresh URI, for commit --refresh (D100, decision B), and bring its
    copy up to date.

    Only a resources/ item with cache "cached", a refresh_uri and a file on disk is fetched. A .url is never here (the
    registry checks it, D92), nor is a legacy item with no cache field (decision E: it is never refreshed). Each origin is
    fetched once, through fetch_origin, into a folder that lasts for this function:
      - the fetched bytes equal the copy's content hash: unchanged; fetched_at is stamped and any fetch state is dropped;
      - the fetched file type differs from the copy's: the copy is kept and the resource is stale, with the reason that
        names both types (a re-add replaces it, decision C);
      - otherwise the copy is replaced in place under its own label and path (_replace_in_place), and the item is pending
        with the new hash, so _plan_submissions uploads it;
      - a fetch that fails (OriginFetchError): the file and the outcome are untouched; the item takes fetch_state (missing or
        stale) and a row goes to result["origin_rows"].
    """
    items = sorted(index["items"], key=lambda item: item["path"])
    refreshable = [
        item for item in items
        if item.get("cache") == CACHE_CACHED and item.get("refresh_uri") and _in_folder(item, "resources")
        and not _is_url_resource(item["path"]) and item["path"] in files
        and files[item["path"]].is_file()
    ]
    if not refreshable:
        return
    changed = False
    with tempfile.TemporaryDirectory(prefix="ragnart-refresh-") as fetch_root:
        for number, item in enumerate(refreshable):
            rel = item["path"]
            final = files[rel]
            dest = Path(fetch_root) / str(number)
            dest.mkdir()
            try:
                fetched = fetch_origin(item["refresh_uri"], config, dest, config_dir=config_dir)
            except OriginFetchError as exc:
                reason = _origin_reason(exc)
                _set_origin_state(item, exc.state, reason)
                changed = True
                result.setdefault("origin_rows", []).append(
                    {"path": rel, "label": item["label"], "outcome": exc.state, "reason": reason},
                )
                continue
            if fetched.file_type != _file_type(rel):
                reason = (
                    f"the origin now delivers a {fetched.file_type} file but the copy is {_file_type(rel)}; "
                    "re-add it to replace it"
                )
                _set_origin_state(item, STATE_STALE, reason)
                changed = True
                result.setdefault("origin_rows", []).append(
                    {"path": rel, "label": item["label"], "outcome": STATE_STALE, "reason": reason},
                )
                continue
            _size, digest = hash_file(fetched.path)
            if digest == item.get("content_hash"):
                item["fetched_at"] = _utc_now()
                _clear_origin_state(item)
                changed = True
                continue
            _touch_resources_changed(index, item, digest)
            replaced = _replace_in_place(final, Path(fetched.path))
            _set_fields(item, content_hash=replaced, outcome="pending", reason=None, fetched_at=_utc_now())
            _clear_origin_state(item)
            changed = True
    if changed:
        write_index(root, index)


def _detect_renames(files: dict[str, Path], index: dict) -> dict[str, str]:
    """
    Return {new relative path: label} for each file that renames an indexed item (D81: a label survives a rename).

    A rename is an item whose path vanished and a file with no item yet that has the same content hash (exact bytes),
    paired one to one by detect_moves: a hash held by two vanished items, or by two new files, pairs with none. The pair
    must lie in the same content folder, so a resource moved into collateral/ gets a fresh label. An item without a
    content hash never pairs. Each new file is hashed once here (_hash_if_unchanged); a file that cannot be hashed
    unchanged is not paired.
    """
    vanished = {
        item["path"]: _tracked_hash(item)
        for item in index["items"]
        if item["path"] not in files and _tracked_hash(item)
    }
    known = {item["path"] for item in index["items"]}
    new_hashes: dict[str, str] = {}
    for rel in sorted(files):
        if rel in known:
            continue
        stable = _hash_if_unchanged(files[rel])
        if stable is not None:
            new_hashes[rel] = stable[0]
    label_of = {item["path"]: item["label"] for item in index["items"]}
    renames: dict[str, str] = {}
    for old_rel, new_rel in detect_moves(vanished, new_hashes).items():
        if _top_folder(old_rel) == _top_folder(new_rel):
            renames[new_rel] = label_of[old_rel]
    return renames


def _apply_renames(root: Path, index: dict, project_id: str, renames: dict[str, str]) -> frozenset[str]:
    """
    Move each renamed item to its new path and key, so this commit submits the file under the new key with its label.

    The item keeps its label, its content hash and its outcome; only path and key change, so no label counter moves and
    no resource is counted as changed or removed (the bytes are the same). The old key is not deleted here: it is no
    longer an item's key, so the deletion phase finds it in the registry's listing and deletes it, as for any gone file.
    The copy's provenance file is keyed by label and stays; its recorded path is rewritten to the new path. A provenance
    file that cannot be read is left as it is.

    Returns the labels renamed here. Their re-upload keeps updated_at and validated_at (keep_stamp), so a rename never
    makes a citing collateral stale nor marks a collateral fresh (D79).
    """
    for new_rel, label in renames.items():
        item = next(item for item in index["items"] if item["label"] == label)
        old_rel = item["path"]
        item["path"] = new_rel
        item["key"] = _key_for(project_id, new_rel)
        path = provenance_path(root, label)
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get("format") == PROJECT_FORMAT_VERSION and data.get("path") == old_rel:
            data["path"] = new_rel
            _write_json_atomic(path, data)
    return frozenset(renames.values())


def _claim_label(index: dict, label: str) -> None:
    """
    Take `label`, an existing label kept from an interrupted promote (see _orphan_label), as the item's own label.

    The label counter is moved past it when it is at or above the counter, so next_label never gives it out again.
    """
    kind, number = label.split("-", 1)
    index["next"][kind] = max(index["next"][kind], int(number) + 1)


def _new_item(index: dict, rel: str, label: str | None = None) -> dict:
    """
    Add an index item for a file the index does not know yet, and return it.

    The label is `label` when given (a label kept from an interrupted promote, claimed by _claim_label), else a fresh one
    from next_label, so it is never a label the index used before. The item carries the index's
    registry (the notebook's own registry, the same value as the top of the file). The item's other fields are set
    by _set_fields before the file is submitted.
    """
    kind = _KIND_OF_FOLDER[rel.split("/", 1)[0]]
    if label is None:
        label = next_label(index, kind)
    else:
        _claim_label(index, label)
    item = {
        "path": rel,
        "label": label,
        "registry": index.get("registry"),
        "key": None,
        "content_hash": None,
        "outcome": None,
        "reason": None,
        "updated_at": None,
    }
    index["items"].append(item)
    return item


def _utc_now() -> str:
    """The current time as an ISO-8601 UTC string, as every timestamp of the index is written."""
    return datetime.now(timezone.utc).isoformat()


def _parse_time(iso: str) -> datetime:
    """The datetime of an ISO-8601 string the index holds, so times compare as instants and not as text."""
    return datetime.fromisoformat(iso)


def _set_fields(item: dict, at: str | None = None, keep_stamp: bool = False, **fields) -> None:
    """
    Set the given fields of an index item and stamp its updated_at (with `at` when the caller holds the time).

    `keep_stamp` True leaves updated_at as it is: a renamed item is re-keyed with the same bytes, which is not a change
    (see _apply_renames).
    """
    item.update(fields)
    if not keep_stamp:
        item["updated_at"] = at if at is not None else _utc_now()


def _item_validated_at(item: dict) -> str | None:
    """
    The time an index item was last validated: its validated_at, or for an index written before D67 its updated_at.

    None only when the item has neither (a hand-edited index); the caller treats that item as stale.
    """
    return item.get("validated_at") or item.get("updated_at")


def _touch_resources_changed(index: dict, item: dict, new_hash: str) -> None:
    """
    Bump the notebook's resources_changed_at when a resources/ item is about to take a different content hash.

    Called before the item's fields are overwritten, so item["content_hash"] is still the old one. A new resource
    (no hash yet) counts as a change; a collateral item never does.
    """
    if _in_folder(item, "resources") and item.get("content_hash") != new_hash:
        index["resources_changed_at"] = _utc_now()


def _prune_drafts(index: dict, root: Path) -> None:
    """
    Drop each index["drafts"] record whose draft file is gone (D92(b)).

    A draft is never indexed, so nothing else removes its record: a .url draft deleted or renamed by hand leaves one
    behind. The commit owns index.json, so it drops the record here; fsck reports such a record until then.

    When the drafts/ listing is incomplete (an unreadable sub-folder or `.ragignore`), nothing is pruned, as the
    deletion phase prunes nothing from an incomplete content listing: a file missing from it is not known to be gone.
    fsck reports the listing error.
    """
    drafts = index.get("drafts")
    if not drafts:
        return
    errors: list[str] = []
    listed = set(_list_draft_files(root, errors))
    if errors:
        return
    for rel in [rel for rel in drafts if rel not in listed]:
        del drafts[rel]


def _prune_resources_removed(index: dict) -> None:
    """
    Keep index["resources_removed"] short (D67).

    An entry whose removed_at is at or before the oldest validated_at of the current collateral items cannot make
    any of them stale, so it is dropped. Then the list is capped at RESOURCES_REMOVED_CAP, keeping the newest. With no
    collateral yet, only the cap applies. Entries are appended in time order, so the newest are at the end.
    """
    entries = index.get("resources_removed")
    if not entries:
        return
    validated = [
        _parse_time(stamp)
        for stamp in (_item_validated_at(i) for i in index["items"] if _in_folder(i, "collateral"))
        if stamp is not None
    ]
    if validated:
        oldest = min(validated)
        entries = [e for e in entries if _parse_time(e["removed_at"]) > oldest]
    if len(entries) > RESOURCES_REMOVED_CAP:
        entries = entries[-RESOURCES_REMOVED_CAP:]
    index["resources_removed"] = entries


def _file_type(rel: str) -> str:
    """The declared file type the registry checks against its include list: the suffix without the dot, lower-cased."""
    return Path(rel).suffix.lstrip(".").lower()


def _submit_candidates(
    registry_client,
    root: Path,
    index: dict,
    candidates: list[_Candidate],
    project_id: str,
    owner: str,
    labels: dict[str, str] | None = None,
    *,
    renamed: frozenset[str] = frozenset(),
) -> list[tuple[dict, str | None]]:
    """
    Submit each planned file and return (item, request id) for each, the request id being None when it was refused.

    An item whose label is in `renamed` (_apply_renames) keeps its updated_at: the upload only re-keys the same bytes.

    For each file the item is first set to outcome `pending` with the new hash and key, and the index is written. Only
    then is the file uploaded. So a label is on disk before its file reaches the registry. An upload that the registry refuses
    as a request (RegistryError, for example a file type it does not take) sets the item to `failed` with the registry's
    message. A transport error is not caught: the commit stops, and the items left pending are settled by a later
    commit, which resubmits them.

    `labels` maps a new file's path to the label it keeps from an interrupted promote (_adopt_orphans); other new files
    take a fresh label.

    The metadata carries the label, and the origin of a copy with one (CF-7): origin_uri always when the origin has a
    URI, origin_title and origin_at only when they are not None. A draft, a path or an item has no origin.
    """
    submissions: list[tuple[dict, str | None]] = []
    labels = labels or {}
    for cand in candidates:
        key = _key_for(project_id, cand.rel)
        item = cand.item if cand.item is not None else _new_item(index, cand.rel, labels.get(cand.rel))
        # A .url resource's change is stamped from the registry's result (_record_status, D92), not from its pointer
        # bytes: a pointer edit whose target is unchanged is not a change. Its updated_at is kept until then too.
        url_recheck = cand.item is not None and _is_url_resource(cand.rel)
        if not _is_url_resource(cand.rel):
            _touch_resources_changed(index, item, cand.content_hash)
        keep_stamp = item["label"] in renamed or url_recheck
        _set_fields(
            item, key=key, content_hash=cand.content_hash, outcome="pending", reason=None, keep_stamp=keep_stamp,
        )
        item.pop("request_id", None)
        if cand.pointer_hash is not None:
            # A re-indexed pointer's origin state is past: its fetch is the one that just succeeded (_plan_pointers).
            _clear_origin_state(item)
            item.update(cache=CACHE_NON_CACHED, pointer_hash=cand.pointer_hash, fetched_at=_utc_now())
        if _is_collateral_markdown(cand.rel):
            # The labels this version cites (D79), recorded so the status line decides staleness from the index alone.
            item["cited"] = sorted(_cited_labels(cand.path.read_text(encoding="utf-8", errors="replace")))
        elif _in_folder(item, "collateral"):
            # Decision E: a non-Markdown collateral item has no cited labels. The key is absent (not []), which is the
            # "not tracked" sentinel for the status line and collateral show.
            item.pop("cited", None)
        write_index(root, index)
        metadata = {"label": item["label"]}
        origin = _item_origin(root, item["label"])
        if origin is not None:
            metadata["origin_uri"] = origin["uri"]
            if origin["title"] is not None:
                metadata["origin_title"] = origin["title"]
            if origin["at"] is not None:
                metadata["origin_at"] = origin["at"]
        try:
            answer = registry_client.upsert_bytes(
                str(cand.path),
                key,
                cand.file_type,
                modified_at=cand.modified_at,
                owner=owner,
                project_id=project_id,
                metadata=metadata,
            )
        except RegistryError as exc:
            _set_fields(item, outcome="failed", reason=str(exc), keep_stamp=keep_stamp)
            submissions.append((item, None))
            continue
        # The request is recorded as soon as the registry accepts it, so a later commit can poll it (_poll_pending).
        item["request_id"] = answer["request_id"]
        write_index(root, index)
        submissions.append((item, answer["request_id"]))
    write_index(root, index)
    return submissions


def _record_status(item: dict, status: dict, index: dict, keep_stamp: bool = False) -> None:
    """
    Record one terminal registry status on its item (design C3: the outcome mapping).

    completed → indexed. The item keeps the hash the registry reports for the bytes it received, which is the hash of
    the bytes this commit submitted (R2); the locally read hash is kept when the registry reports none. The item takes
    the registry's chunk_count (0 for an empty completion; no count when the registry reports none).
    ignored → refused, with the registry's admission_reason. failed → failed, with the registry's error.
    Any other status (not reached: wait() returns only terminal statuses) is recorded as pending.

    A resources/ .url (D92) takes its target's time and version from the result, and observed_at = now, when it
    completes. The result is the authoritative writer of these fields for a connector-claimed .url, overwriting what
    `ragnart observe` recorded. resources_changed_at moves unless the result says the target is unchanged
    (changed false); a result without the field (an older registry) counts as changed. A renamed item is not a change.

    `keep_stamp` True (a renamed item, _apply_renames) keeps updated_at and, for a collateral, its validated_at.
    """
    state = status["status"]
    if state in TERMINAL_STATUSES:
        item.pop("request_id", None)
    url_resource = _is_url_resource(item["path"])
    # A .url's change moves resources_changed_at and updated_at only on a completed or ignored result (the target is
    # new, or gone and its points removed) that the registry does not call unchanged. A failed result changed nothing
    # in the index, and changed false keeps updated_at: D79's collateral staleness reads it (a collateral citing an
    # unchanged .url stays fresh).
    url_changed = (
        url_resource and not keep_stamp and state in ("completed", "ignored") and status.get("changed") is not False
    )
    if url_changed:
        index["resources_changed_at"] = _utc_now()
    elif url_resource:
        keep_stamp = True
    if state == "completed":
        stamp = _utc_now()
        _set_fields(
            item,
            at=stamp,
            keep_stamp=keep_stamp,
            outcome="indexed",
            reason=None,
            content_hash=status.get("content_hash") or item["content_hash"],
        )
        # The chunk count the registry reports for the bytes it indexed (LF-17). Zero is a real outcome: a page with
        # no extractable text completes with no points, so the registry's item_count leaves it out. A registry that
        # reports no count leaves the item without one (a stale count from an earlier completion is dropped).
        chunk_count = status.get("chunk_count")
        if chunk_count is None:
            item.pop("chunk_count", None)
        else:
            item["chunk_count"] = chunk_count
        if url_resource:
            item["target_modified_at"] = status.get("target_modified_at")
            item["target_version"] = status.get("target_version")
            item["observed_at"] = stamp
        if _in_folder(item, "collateral") and not keep_stamp:
            item["validated_at"] = stamp
    elif state == "ignored":
        _set_fields(item, outcome="refused", reason=status.get("admission_reason"), keep_stamp=keep_stamp)
    elif state == "failed":
        _set_fields(item, outcome="failed", reason=status.get("error"), keep_stamp=keep_stamp)
    else:
        _set_fields(item, outcome="pending", reason=f"the registry reports status {state!r}", keep_stamp=keep_stamp)


def _poll_pending(
    registry_client,
    root: Path,
    index: dict,
    files: dict[str, Path],
    project_id: str,
    renamed: frozenset[str],
) -> list[dict]:
    """
    Read once the registry's status of each pending item whose earlier request commit recorded (`request_id`), and
    return the items this commit settled or left in flight. Each returned item is not planned for submission this run.

    Only an item whose file is in `files` (this commit's scope) and whose content hash is unchanged is polled. A changed
    file is planned as usual and re-submitted. A renamed item (_apply_renames) is re-keyed, so its old request is dropped.
    - terminal status: the outcome is recorded as commit's settle would record it (_record_status).
    - still non-terminal: the item stays pending with the registry's state as its reason, and is not re-submitted.
    - the registry does not know the request (404, expired): the id is dropped and the file is planned as usual.
    - any other registry error on the status read: the item stays pending with the error as its reason, not re-submitted.
    No long wait is made here: one status read per item.
    """
    polled: list[dict] = []
    for item in index["items"]:
        request_id = item.get("request_id")
        if item.get("outcome") != "pending" or not request_id:
            continue
        rel = item["path"]
        if item["label"] in renamed:
            item.pop("request_id", None)
            continue
        if rel not in files:
            continue
        stable = _hash_if_unchanged(files[rel])
        if stable is None or stable[0] != _tracked_hash(item):
            continue
        try:
            status = registry_client.status(request_id)
        except RegistryError as exc:
            if exc.status_code == 404:
                item.pop("request_id", None)
                continue
            _set_fields(
                item, reason=f"request {request_id} could not be read ({exc}); not resubmitted", keep_stamp=True,
            )
            polled.append(item)
            continue
        if status["status"] in TERMINAL_STATUSES:
            _record_status(item, status, index)
        else:
            _set_fields(
                item,
                reason=f"request {request_id} is still {status['status']} at the registry; not resubmitted",
                keep_stamp=True,
            )
        polled.append(item)
    if polled:
        write_index(root, index)
    return polled


def _settle_submissions(
    registry_client,
    root: Path,
    index: dict,
    submissions: list[tuple[dict, str | None]],
    *,
    renamed: frozenset[str] = frozenset(),
    polled: list[dict] | None = None,
) -> None:
    """
    Wait for each submitted request and record its outcome. A request whose wait times out stays `pending`, with its
    request id, so the next commit polls it (_poll_pending).

    Waiting is done after every upload is submitted, so the registry works on the files in parallel. The index is written
    once, after the last wait. An item whose upload already failed (request id None) is left as it is. An item whose
    label is in `renamed` keeps its updated_at and validated_at (see _apply_renames). `polled` are the items this commit
    settled or left in flight from earlier requests (_poll_pending); they count as this commit's resources for the
    collateral check below.
    """
    for item, request_id in submissions:
        if request_id is None:
            continue
        keep_stamp = item["label"] in renamed
        try:
            status = registry_client.wait(request_id)
        except TimeoutError as exc:
            # A .url's updated_at waits for its result (_record_status), as it does at submit (_submit_candidates).
            pending_keep = keep_stamp or _is_url_resource(item["path"])
            _set_fields(item, outcome="pending", reason=str(exc), keep_stamp=pending_keep)
            continue
        _record_status(item, status, index, keep_stamp=keep_stamp)
    # A collateral indexed by this commit is validated after the last wait, so no resource of the same commit (settled
    # in submission order, after a collateral when its path sorts first) can be newer than its validated_at (D79). That
    # holds only when every resource it cites that this commit submitted ended indexed: one that ended otherwise changed
    # without a new copy in the registry, so the collateral keeps its own settle time and reads stale against it.
    validated = _utc_now()
    unindexed = {
        item["label"] for item, _request_id in submissions
        if not _in_folder(item, "collateral") and item.get("outcome") != "indexed"
    }
    polled = polled or []
    unindexed |= {
        item["label"] for item in polled if not _in_folder(item, "collateral") and item.get("outcome") != "indexed"
    }
    settled_collateral = [
        item for item, request_id in submissions if request_id is not None and _in_folder(item, "collateral")
    ] + [item for item in polled if _in_folder(item, "collateral")]
    for item in settled_collateral:
        if item["label"] in renamed:
            continue
        if item.get("outcome") == "indexed" and unindexed.isdisjoint(item.get("cited", [])):
            _set_fields(item, at=validated, validated_at=validated)
    write_index(root, index)


def _file_rows(items: list[dict]) -> list[dict]:
    """The per-file rows of the commit result: path, label, outcome and reason of each submitted item."""
    return [
        {"path": item["path"], "label": item["label"], "outcome": item["outcome"], "reason": item["reason"]}
        for item in items
    ]


def _new_result(marker: dict, root: Path) -> dict:
    """The empty commit result for this notebook. The lists and counts are filled in as the phases run."""
    return {
        "name": marker["name"],
        "id": marker["id"],
        "path": str(root),
        "files": [],
        "unchanged": 0,
        "skipped": [],
        "deleted": [],
        "delete_failed": [],
        "format_refused": [],
        "deletion_skipped": None,
    }


def _with_counts(result: dict) -> dict:
    """Add the 'counts' entry to the result: the number of rows per outcome, and the other lists' lengths."""
    counts = {"indexed": 0, "refused": 0, "failed": 0, "pending": 0}
    # An origin outcome (missing, stale) is counted only when a row has it, so a commit without one keeps the same keys.
    for row in result["files"]:
        counts[row["outcome"]] = counts.get(row["outcome"], 0) + 1
    counts["unchanged"] = result["unchanged"]
    counts["skipped"] = len(result["skipped"])
    counts["deleted"] = len(result["deleted"])
    counts["delete_failed"] = len(result["delete_failed"])
    counts["format_refused"] = len(result["format_refused"])
    result["counts"] = counts
    return result


def _deletion_refusal(root: Path, project_id: str, walk_errors: list[str]) -> str | None:
    """
    Return why the deletion phase must not run now, or None when it may run (design §10.6 R13).

    The phase is skipped when a managed folder could not be read, and when the marker is gone or names another id
    now. The marker is read again here, because the folder may have been replaced while the commit ran.
    """
    if walk_errors:
        return "a managed folder could not be read: " + "; ".join(walk_errors)
    marker = _read_marker_or_none(root)
    if marker is None:
        return "the marker .ragnart/project.toml is missing or unreadable"
    if marker["id"] != project_id:
        return f"the marker now names id {marker['id']}, not {project_id}"
    return None


def _doomed_keys(index: dict, files: dict[str, Path], registry_hashes: dict[str, str | None], project_id: str) -> list[str]:
    """
    Return the registry keys whose files are gone: the keys of index items with no file on disk, and the managed keys the
    registry holds with no file on disk (an item the index never recorded). Sorted, so the run is repeatable.

    A key in index["deletes_requested"] is left out: an earlier commit has already asked for its deletion, and the
    registry applies that delete asynchronously, so its listing may still show the key (see _reconcile_deletes_requested).
    """
    keys = {item["key"] for item in index["items"] if item["path"] not in files}
    for key in registry_hashes:
        rel = _managed_rel(key, project_id)
        if rel is not None and rel not in files:
            keys.add(key)
    keys -= {entry["key"] for entry in index.get("deletes_requested", [])}
    return sorted(keys)


def _reconcile_deletes_requested(index: dict, files: dict[str, Path], registry_hashes: dict[str, str | None], project_id: str) -> None:
    """
    Drop from index["deletes_requested"] the keys that no longer need remembering (changed in place).

    The field is optional: an index written before it existed has none, and one with no remembered delete has none
    written (so the file is unchanged for a notebook that never deleted). A remembered key is dropped when the
    registry's listing no longer shows it (the delete was applied), and when its file is back on disk (the file was
    re-added, so the next submission is the item the key names now). A key the registry still lists with no file stays,
    so the next commit does not send the delete again.
    """
    if "deletes_requested" not in index:
        return
    prefix = _key_prefix(project_id)
    kept = []
    for entry in index["deletes_requested"]:
        key = entry["key"]
        rel = key[len(prefix):] if key.startswith(prefix) else None
        if key not in registry_hashes or (rel is not None and rel in files):
            continue
        kept.append(entry)
    index["deletes_requested"] = kept


def _delete_phase(
    registry_client,
    root: Path,
    index: dict,
    files: dict[str, Path],
    registry_hashes: dict[str, str | None],
    project_id: str,
    walk_errors: list[str],
    result: dict,
    *,
    enabled: bool = True,
) -> None:
    """
    Delete the registry item of each gone file and drop its index item (design §10.6 R13).

    Nothing is tombstoned: the delete is sent at once. The index item is removed, and its label is retired, never
    reused, because the counter lives in index["next"]. A failed delete keeps its index item, so the next commit
    retries it. A delete that was sent is remembered in index["deletes_requested"] until the registry's listing no
    longer shows the key, so a commit made before the registry applies it does not send it again or report it again.
    When the deletion phase is refused, the reason is recorded in result["deletion_skipped"] and nothing is deleted.

    With `enabled` False (a single-path commit, D69) no deletion is attempted and result["deletion_skipped"] stays None,
    because nothing was refused: only the pruning and the index write run.
    """
    _reconcile_deletes_requested(index, files, registry_hashes, project_id)
    if enabled:
        reason = _deletion_refusal(root, project_id, walk_errors)
        if reason is not None:
            result["deletion_skipped"] = reason
        else:
            prefix = _key_prefix(project_id)
            for key in _doomed_keys(index, files, registry_hashes, project_id):
                rel = key[len(prefix):]
                try:
                    registry_client.delete(key)
                except RegistryError as exc:
                    result["delete_failed"].append({"path": rel, "error": str(exc)})
                    continue
                removed = next((item for item in index["items"] if item["key"] == key), None)
                if removed is not None and _in_folder(removed, "resources"):
                    # A removed resource can make any collateral stale, so it is named for the freshness check (D67).
                    stamp = _utc_now()
                    index["resources_changed_at"] = stamp
                    index.setdefault("resources_removed", []).append({"label": removed["label"], "removed_at": stamp})
                index["items"] = [item for item in index["items"] if item["key"] != key]
                index.setdefault("deletes_requested", []).append({"key": key, "requested_at": _utc_now()})
                result["deleted"].append(rel)
    # Pruned on every commit that reaches this point, not only on one that deleted something (D67, D92(b)).
    _prune_drafts(index, root)
    _prune_resources_removed(index)
    write_index(root, index)


# ---------------------------------------------------------------------------
# add (C.7)
# ---------------------------------------------------------------------------

# The folder that add copies into (design §4.5). collateral/ is filled by hand, never by add.
ADD_FOLDER = "resources"

def _state_db_path(config: dict) -> Path:
    """The queue database file_origin looks in: the path ragnart/config.py builds from db_base_path (a required key)."""
    return Path(state_db_path(config))


def _check_external_origin(origin: str, parent: str | None, allowed_schemes: frozenset[str]) -> None:
    """
    Refuse an --origin or --parent that is not a well-formed URI, or an --origin whose scheme is not allowed (D74).

    The scheme is compared lowercased; https gets no exemption. A composite origin `<connector>+<url>` (LF-8, D97) must
    carry an absolute http, https or file URL after its connector; the same holds for --parent. A bare scheme is not
    checked for its URL here: the allowlist alone decides it during the transition. The refusal texts are the ones the
    skill reports verbatim, so they are not reworded here.
    """
    match = URI_PATTERN.fullmatch(origin)
    if match is None:
        raise NotebookError(f"--origin '{origin}' is not a URI of the form <scheme>://...")
    problem = composite_uri_problem(origin)
    if problem is not None:
        raise NotebookError(f"--origin '{origin}' {problem}")
    if match.group("scheme").lower() not in allowed_schemes:
        allowed = ", ".join(sorted(allowed_schemes)) or "none"
        raise NotebookError(
            f"origin scheme '{match.group('scheme')}' is not in this registry's external_origins.schemes "
            f"(allowed: {allowed})"
        )
    _check_parent_uri(parent)


def _check_parent_uri(parent: str | None) -> None:
    """Refuse a --parent that is not a URI, or a composite one whose URL is not absolute and openable (D74, D97(c))."""
    if parent is None:
        return
    if URI_PATTERN.fullmatch(parent) is None:
        raise NotebookError(f"--parent '{parent}' is not a URI of the form <scheme>://...")
    parent_problem = composite_uri_problem(parent)
    if parent_problem is not None:
        raise NotebookError(f"--parent '{parent}' {parent_problem}")


def _check_add_arguments(
    paths: list[str],
    page_url: str | None,
    fetched_at: str | None,
    origin: str | None = None,
    parent: str | None = None,
    title: str | None = None,
    accessed_at: str | None = None,
    allowed_schemes: frozenset[str] = frozenset(),
    primary: bool = False,
    url: str | None = None,
) -> None:
    """
    Refuse an add whose arguments do not make sense, before anything is copied.

    A page is added with both --page-url and --fetched-at, or with neither. A page is one saved file, so --page-url
    takes exactly one path, and that path must be a file.

    An external file is added with --origin, which takes exactly one path that is a file, and is exclusive with
    --page-url. --parent, --title and --accessed-at go only with --origin. The origin and parent URIs must be
    well-formed, and the origin's scheme must be in allowed_schemes (D73, D74).

    A .url resource is added with --url (D94), which takes exactly one path that is a file, the shortcut file --url
    writes, and is exclusive with --origin and --page-url. --title and --accessed-at go with --url as with --origin;
    --parent does not.
    """
    if not paths:
        raise NotebookError("add needs at least one path")
    if origin is not None and page_url is not None:
        raise NotebookError("--origin and --page-url are two routes for a file: give one of them, not both")
    if url is not None and (origin is not None or page_url is not None):
        raise NotebookError("--url is its own route for a file: give it alone, not with --origin or --page-url")
    if parent is not None and origin is None:
        raise NotebookError("--parent goes only with --origin")
    if (title is not None or accessed_at is not None) and origin is None and url is None:
        raise NotebookError("--title and --accessed-at go only with --origin or --url")
    if primary and origin is None:
        raise NotebookError("--primary goes only with --origin")
    if (page_url is None) != (fetched_at is None):
        raise NotebookError("--page-url and --fetched-at go together: give both for a web page, or neither")
    if origin is not None:
        _check_external_origin(origin, parent, allowed_schemes)
        if len(paths) != 1:
            raise NotebookError("an external file is added one file at a time: give exactly one path with --origin")
        if not os.path.isfile(paths[0]):
            raise NotebookError(f"{paths[0]} is not a file: an external file is one file taken from outside the notebook")
    if url is not None:
        if len(paths) != 1:
            raise NotebookError("a .url resource is added one file at a time: give exactly one path with --url")
        if not os.path.isfile(paths[0]):
            raise NotebookError(f"{paths[0]} is not a file: a .url resource is the shortcut file --url writes")
    if page_url is not None:
        if len(paths) != 1:
            raise NotebookError("a web page is added one saved file at a time: give exactly one path with --page-url")
        if not os.path.isfile(paths[0]):
            raise NotebookError(f"{paths[0]} is not a file: a web page is the saved output of one fetch")


def _planned_copies(paths: list[str], root: Path) -> list[tuple[Path, str]]:
    """
    Return (original file, path inside the notebook) for every file the operator asked to add.

    A file goes to resources/<its name>. A folder's files go to resources/<folder name>/, and the layout below the
    folder is kept: resources/notes/sub/a.md for notes/sub/a.md. Originals are absolute, as typed, with no symlink
    resolved. An inbox item (inbox/<name>) or a dropped item (.ragnart/dropped/<name>) is the one exception to the
    refusal below: it is kept (moved) into resources/<name> by add (see add).

    Raises NotebookError when a path does not exist, is neither a file nor a folder, or overlaps the notebook: a path
    inside the notebook is not copied into it (moving files between its folders is v0.4b), and a folder that holds the
    notebook would copy the notebook into itself.
    """
    planned: list[tuple[Path, str]] = []
    for given in paths:
        original = Path(os.path.abspath(given))
        if not os.path.lexists(original):
            raise NotebookError(f"{given} does not exist")
        kind = keep_kind(root, original)
        if kind is not None:
            # An inbox item or a dropped item is kept (moved) into resources/: only a file, never a folder. A symbolic
            # link is passed on to add, which refuses it as a row (_keep_one).
            if not original.is_file() and not original.is_symlink():
                raise NotebookError(f"{given} is not a file; an inbox item is kept one file at a time")
            verdict = builtin_verdict(original.name)
            if verdict.ignored:
                raise NotebookError(
                    f"{given} matches the built-in ignore pattern '{verdict.pattern}'; nothing was added"
                )
            planned.append((original, f"{ADD_FOLDER}/{original.name}"))
            continue
        if original == root or root in original.parents or original in root.parents:
            raise NotebookError(f"{given} overlaps the notebook folder {root}; add takes files from outside the notebook")
        if original.is_file():
            verdict = builtin_verdict(original.name)
            if verdict.ignored:
                raise NotebookError(
                    f"{given} matches the built-in ignore pattern '{verdict.pattern}'; nothing was added"
                )
            planned.append((original, f"{ADD_FOLDER}/{original.name}"))
        elif original.is_dir():
            for dirpath, dirnames, filenames in os.walk(original):
                # Sorted, so the same folder always gives the same order of copies and labels. A folder the built-in
                # patterns match is not descended into, and a file they match is not copied (the add of a folder).
                dirnames.sort()
                relpath = Path(dirpath).relative_to(original).as_posix()
                dirnames[:] = [
                    name for name in dirnames
                    if not builtin_verdict(_joined(relpath, name), is_dir=True).ignored
                ]
                for name in sorted(filenames):
                    source = Path(dirpath) / name
                    inside = source.relative_to(original).as_posix()
                    if builtin_verdict(_joined(relpath, name)).ignored:
                        continue
                    planned.append((source, f"{ADD_FOLDER}/{original.name}/{inside}"))
        else:
            raise NotebookError(f"{given} is neither a file nor a folder")
    return planned


# The YAML front-matter key RAGNART writes into the collateral snapshots promote makes (D69): a reference label, which
# nothing reads back. A hand-written collateral file never gets it, and commit never writes it. Resources never get it:
# they are copied byte for byte, so their hash is the hash of the original file.
FRONT_MATTER_LABEL_KEY = "ragnart_label"
MARKDOWN_SUFFIXES = (".md", ".markdown")
# The staleness of a collateral file that is not Markdown: no cited labels are tracked for it (Decision E, D92(g)).
NOT_TRACKED = "not tracked"
# The files whose normalised text takes part in add's matching (CF-8). A binary matches by its bytes only.
TEXT_IDENTITY_SUFFIXES = (".md", ".markdown", ".txt")
_LABEL_LINE_RE = re.compile(rf"^{FRONT_MATTER_LABEL_KEY}\s*:")


def _is_markdown(rel: str) -> bool:
    """True when the file at `rel` is Markdown by its extension (.md or .markdown, any case)."""
    return rel.lower().endswith(MARKDOWN_SUFFIXES)


def _is_collateral_markdown(rel: str) -> bool:
    """True when `rel` is a collateral file that is Markdown: the only collateral the format check, cited labels and
    staleness apply to (Decision E, D92(g)). Any other collateral file is "not tracked"."""
    return rel.startswith(f"{COLLATERAL_FOLDER}/") and _is_markdown(rel)


def with_front_matter_label(text: str, label: str) -> str:
    """
    Return `text` with the line `ragnart_label: <label>` in its YAML front matter (D69). Every other character is kept.

    An existing front matter (a '---' first line and a closing '---' or '...') gets the line: an existing ragnart_label
    line is replaced in place, else the line is inserted just before the closing fence. A file without front matter
    gets a new block at its top. Applying it twice gives the same text as applying it once. A byte order mark at the
    very start stays first. Used by promote for its collateral snapshot only; add never calls it.

    Args:
        text: The Markdown text.
        label: The label to write, for example 'Resource-3' (a plain YAML scalar, written as it is).

    Returns:
        The new text.
    """
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    body = text[len(bom):]
    newline = "\r\n" if body.split("\n", 1)[0].endswith("\r") else "\n"
    entry = f"{FRONT_MATTER_LABEL_KEY}: {label}"
    lines = body.splitlines(keepends=True)
    if lines and lines[0].strip() == "---":
        for closing in range(1, len(lines)):
            if lines[closing].strip() not in ("---", "..."):
                continue
            for index in range(1, closing):
                if _LABEL_LINE_RE.match(lines[index]):
                    ending = "\r\n" if lines[index].endswith("\r\n") else "\n"
                    lines[index] = entry + ending
                    return bom + "".join(lines)
            lines.insert(closing, entry + newline)
            return bom + "".join(lines)
    return bom + "---" + newline + entry + newline + "---" + newline + body


def _case_clash(index: dict, final: Path, rel: str) -> tuple[str, str | None] | None:
    """
    A file in final's folder whose name differs from final's only in case, as (its path, its label), or None.

    This is a pure comparison of names in the folder's listing, so it gives the same answer on a case-sensitive and a
    case-insensitive filesystem. The label is None when the index has no item at that path. A file with exactly
    final's name is not a clash here; _place_copy handles it.
    """
    if not final.parent.is_dir():
        return None
    for name in sorted(os.listdir(final.parent)):
        if name != final.name and name.lower() == final.name.lower():
            existing_rel = posixpath.join(posixpath.dirname(rel), name)
            item = _item_for_path(index, existing_rel)
            return existing_rel, (item["label"] if item is not None else None)
    return None


def _place_copy(
    original: Path, final: Path, rel: str, index: dict, label: str | None = None,
) -> tuple[str, str | None, str]:
    """
    Place a copy of `original` at `final` without ever replacing a file (design §10.6 R3).

    The bytes are first copied to a temporary name in final's own folder, so the hard link below stays on one
    filesystem. os.link refuses to replace an existing file, and that is the point: the copy is linked into place
    only when nothing is there. When something is there, the two contents are compared.

    A file whose name differs from final's only in case (_case_clash) is refused before anything else, naming that
    file and its label; it is never taken as the same file, even when the bytes match.

    Returns (outcome, reason, content hash of the original bytes):
      'pending': the copy is in place, and commit will index it.
      'already present': the same bytes are already in place, so nothing new is added.
      'refused': different bytes, a folder, or a case-only name clash is in place. Nothing is replaced.
    The temporary copy is removed in every case.
    """
    final.parent.mkdir(parents=True, exist_ok=True)
    temp = final.parent / f"{TEMP_PREFIX}{uuid.uuid4().hex}"
    try:
        shutil.copy2(original, temp)
        _size, digest = hash_file(str(temp))
        clash = _case_clash(index, final, rel)
        if clash is not None:
            existing_rel, existing_label = clash
            held = f" ({existing_label})" if existing_label is not None else ""
            return "refused", f"{rel} differs only in case from {existing_rel}{held}; nothing was added", digest
        try:
            os.link(temp, final)
        except FileExistsError:
            if final.is_dir():
                return "refused", f"{rel} is a folder; nothing was added", digest
            if hash_file(str(final))[1] == digest:
                return "already present", None, digest
            held = f" ({label})" if label is not None else ""
            return "refused", f"{rel}{held} already holds different content; nothing was replaced", digest
        return "pending", None, digest
    finally:
        # The temporary name is gone on every path, so a later commit never sees it (commit skips TEMP_PREFIX).
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temp)


def _peek_label(index: dict, kind: str) -> str:
    """The label next_label would give next for `kind`, without advancing the counter."""
    return f"{kind}-{index['next'][kind]}"


def _item_for_path(index: dict, rel: str) -> dict | None:
    """The index item for the file at `rel`, or None when the index has none."""
    return next((item for item in index["items"] if item["path"] == rel), None)


def _draft_target(index: dict, rel: str) -> dict | None:
    """
    The target-time record of the draft at `rel` (index["drafts"], D92(b)), or None when none was recorded. An index
    written before the key existed has no "drafts", which reads as no records.
    """
    return index.get("drafts", {}).get(rel)


def _read_provenance_or_none(project_root: Path, label: str) -> dict | None:
    """
    The provenance data of the copy with this label, or None when it has no provenance file.

    A file that exists but is not readable provenance of this RAGNART's format (or holds no origin) raises NotebookError:
    an origin is never recorded over a file that cannot be read.
    """
    path = provenance_path(project_root, label)
    if not path.exists():
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict) or data.get("format") != PROJECT_FORMAT_VERSION or not _read_origins(data):
        raise NotebookError(f"the provenance of {label} at {path} cannot be read; nothing was changed")
    return data


def _normalised_uri_for_match(uri: str) -> str:
    """
    `uri` as identity compares it (RFC 3986, syntax-based normalisation: case); never used to store or display a URI.

    The scheme is compared case-insensitively, so it is lowercased. The host is compared case-insensitively only for
    http and https, whose hosts are DNS names; for a composite `<connector>+<url>` origin (D97) that is the inner
    scheme. The authority of any other scheme is an opaque id and is kept as given (so mail://MailboxID/x and
    mail://mailboxid/x are different). A userinfo part is never lowercased. The path, query and fragment are
    case-sensitive and kept. A file path is never casefolded. A string with no 'scheme://' form is returned unchanged.
    """
    match = _URI_PARTS.fullmatch(uri)
    if match is None:
        return uri
    scheme = match.group("scheme").lower()
    authority = match.group("authority")
    if _inner_scheme(scheme) in ("http", "https"):
        userinfo, at, hostport = authority.rpartition("@")
        authority = userinfo + at + hostport.lower()
    return f"{scheme}://{authority}{match.group('rest')}"


def _origin_uri(origin: dict | None) -> str | None:
    """The URI an origin is known by: an external origin's uri, a page's url; None for any other origin or no origin."""
    if origin is None:
        return None
    if origin.get("kind") == "external":
        value = origin.get("uri")
    elif origin.get("kind") == "page":
        value = origin.get("url")
    else:
        return None
    return value if isinstance(value, str) and value else None


def _origin_location(origin: dict | None) -> str | None:
    """
    The identity of an origin as a location: _origin_uri for an external origin or a page; for a path origin (a file
    added from this host by `ragnart add <path>`) the file URI of its absolute path (LF-16, D97(h)); else None.
    """
    if origin is not None and origin.get("kind") == "path":
        value = origin.get("path")
        return Path(value).as_uri() if isinstance(value, str) and os.path.isabs(value) else None
    return _origin_uri(origin)


def _item_for_label(index: dict, label: str) -> dict | None:
    """The index item with this label, or None when the index has none."""
    return next((item for item in index["items"] if item["label"] == label), None)


def _without_front_matter(lines: list[str]) -> list[str]:
    """
    `lines` (right-stripped) without a leading front-matter block and the blank lines after it.

    Front matter is transient metadata, not content, so the block is removed whatever its keys. It is removed only when
    its first line is `---`, a later `---` line closes it, and it has at least one line between the delimiters.
    Otherwise `lines` is returned unchanged.
    """
    if not lines or lines[0] != "---":
        return lines
    end = next((i for i in range(1, len(lines)) if lines[i] == "---"), None)
    if end is None or end == 1:
        return lines
    start = end + 1
    while start < len(lines) and lines[start] == "":
        start += 1
    return lines[start:]


def normalised_text_bytes(data: bytes) -> bytes | None:
    """
    The text of `data` as CF-8 compares text: UTF-8, universal newlines, trailing whitespace of each line removed,
    a leading front-matter block removed, whatever its keys (_without_front_matter), trailing blank lines removed, and
    one final newline. None when the bytes are not UTF-8 text.

    Two files whose only difference is their line endings, trailing spaces or front matter have the same normalised
    text: front matter is transient metadata, not content.
    """
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    lines = _without_front_matter(lines)
    while lines and lines[-1] == "":
        lines.pop()
    return ("\n".join(lines) + "\n").encode("utf-8") if lines else b""


def _is_text_identity_file(rel: str) -> bool:
    """True for a file whose normalised text takes part in matching (CF-8): .md, .markdown or .txt by extension."""
    return rel.lower().endswith(TEXT_IDENTITY_SUFFIXES)


def _build_identity_maps(root: Path, index: dict) -> tuple[dict, dict, dict]:
    """
    The three lookups add matches a file against (CF-8), built once per add:

      uri_to_label: every URI or URL (any origin) of a provenance file whose copy is under resources/, to its label.
      hash_to_label: the content hash of each index item under resources/, to its label.
      text_to_label: the hash of the normalised text of each text resource (normalised_text_bytes), to its label.

    The first label found wins for a key held by two copies. A provenance file that cannot be read is skipped.
    """
    uri_to_label: dict[str, str] = {}
    folder = Path(root) / RAGNART_DIRNAME / PROVENANCE_DIRNAME
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("format") != PROJECT_FORMAT_VERSION:
            continue
        rel = data.get("path")
        if not isinstance(rel, str) or not rel.startswith(ADD_FOLDER + "/"):
            continue
        label = data.get("label") or path.stem
        for origin in _read_origins(data):
            uri = _origin_uri(origin)
            if uri is not None:
                uri_to_label.setdefault(_normalised_uri_for_match(uri), label)
    hash_to_label: dict[str, str] = {}
    text_to_label: dict[str, str] = {}
    for item in index["items"]:
        if not _in_folder(item, ADD_FOLDER):
            continue
        if item.get("content_hash"):
            hash_to_label.setdefault(item["content_hash"], item["label"])
        if _is_text_identity_file(item["path"]):
            try:
                normalised = normalised_text_bytes((Path(root) / item["path"]).read_bytes())
            except OSError:
                continue
            if normalised:
                text_to_label.setdefault(hash_bytes(normalised), item["label"])
    return uri_to_label, hash_to_label, text_to_label


def _replace_in_place(final: Path, original: Path) -> str:
    """
    Replace the bytes of the resource file `final` with those of `original`, atomically, and return their hash.

    The copy is made in final's own folder under the TEMP_PREFIX name (commit skips those) and moved over final with
    os.replace, so a reader sees the old file or the new one. The file keeps its mode; its label and path do not change.
    The temporary copy is removed when the replace fails.
    """
    mode = os.stat(final).st_mode & 0o7777
    fd, temp_name = tempfile.mkstemp(dir=final.parent, prefix=TEMP_PREFIX, suffix=".tmp")
    os.close(fd)
    try:
        shutil.copyfile(original, temp_name)
        os.chmod(temp_name, mode)
        _size, digest = hash_file(temp_name)
        os.replace(temp_name, final)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temp_name)
        raise
    return digest


def _named_reason(label: str, path: str, rel: str, lead: str) -> str | None:
    """
    The reason of a row whose file matched a resource: it names the resource when the resource is not the file the
    operator gave (its path differs from `rel`), and is None when they are the same file.
    """
    return None if path == rel else f"{lead} {label} ({path})"


def _origin_outcome(
    root: Path, item: dict, rel: str, origin: dict, added_at: str, primary: bool, lead: str,
) -> dict:
    """
    Record `origin` as a further origin of the matched resource `item` (CF-8) and return its row.

    The row is 'origin added' when the origin is new to the copy. When the copy already has this origin (the same URI),
    nothing is added: the row is 'already present'. With primary the origin is made the primary one (moved to the front,
    or inserted there), and the row then says so in its reason. The copy's label and file are not touched; citations
    and CF-7 metadata use the primary origin, so an added origin shows there only once it is made primary.

    Raises:
        NotebookError: the copy's provenance cannot be read (write_provenance); nothing is written.
    """
    label, path = item["label"], item["path"]
    recorded = _read_provenance_or_none(root, label)
    held = _read_origins(recorded) if recorded is not None else []
    identity = _origin_identity(origin)
    present = any(_origin_identity(known) == identity for known in held)
    primary = primary or _uri_takes_over(held, origin)
    promotes = primary and (not held or _origin_identity(held[0]) != identity)
    if present and not promotes:
        reason = _named_reason(label, path, rel, lead)
        return {"path": rel, "label": label, "outcome": "already present", "reason": reason}
    write_provenance(root, label, path, origin, added_at, further=True, primary=primary)
    if present:
        reason = f"now the primary origin of {label}"
        return {"path": rel, "label": label, "outcome": "already present", "reason": reason}
    reason = _named_reason(label, path, rel, lead)
    return {"path": rel, "label": label, "outcome": "origin added", "reason": reason}


def _same_normalised_text(final: Path, original: Path) -> bool:
    """
    True when both files are text (.md, .markdown, .txt by name) and their normalised texts are equal (CF-8).

    False for a binary on either side, for a text that is not UTF-8, and for different text: those compare by bytes.
    """
    if not (_is_text_identity_file(final.name) and _is_text_identity_file(original.name)):
        return False
    first = normalised_text_bytes(final.read_bytes())
    second = normalised_text_bytes(original.read_bytes())
    return bool(first) and first == second


def _refresh_matched_origin(root: Path, label: str, rel_path: str, origin: dict, when: str) -> None:
    """
    Record that the copy `label` was read again just now, from the origin `origin` (A2 of CF-9).

    The copy's matched origin (the one with origin's identity, _origin_identity) gets the time of this read: accessed_at
    for an external origin, fetched_at for a page. Its added_at is kept. The file's recorded path becomes `rel_path`,
    the path the copy has now. A provenance file that is missing or unreadable, or has no matching origin, is left as
    it is (nothing is written).
    """
    path = provenance_path(root, label)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict) or data.get("format") != PROJECT_FORMAT_VERSION:
        return
    origins = list(_read_origins(data))
    identity = _origin_identity(origin)
    matched = next((held for held in origins if _origin_identity(held) == identity), None)
    if matched is None:
        return
    matched["fetched_at" if matched.get("kind") == "page" else "accessed_at"] = when
    data["path"] = rel_path
    data["origins"] = origins
    data["origin"] = origins[0]
    _write_json_atomic(path, data)


def _move_resource_to(
    root: Path, index: dict, label: str, item: dict | None, rel: str, original: Path, digest: str, project_id: str,
) -> dict | None:
    """
    Make `rel` the path of the resource `label`, with the new bytes of `original` (C1 and C5).

    The bytes are placed at `rel` first (_place_copy, which never replaces a file). When another item already holds
    `rel`, or the placement refuses, the refused row is returned and nothing is changed. Otherwise the old file of
    `item` (when it is at another path) is removed; the item is the given one, or a new item under `label` when it is
    None (a restored orphan); and the item is pending at `rel` with the new content hash, so the commit submits the new
    key and the deletion phase removes the old one (the one-upload mechanism of _apply_renames). Returns None when the
    file is placed.
    """
    held = _item_for_path(index, rel)
    if held is not None:
        held_label = held["label"]
        reason = f"{rel} ({held_label}) already holds that path; nothing was changed"
        return {"path": rel, "label": held_label, "outcome": "refused", "reason": reason}
    outcome, reason, _digest = _place_copy(original, root / rel, rel, index)
    if outcome == "refused":
        return {"path": rel, "label": None, "outcome": "refused", "reason": reason}
    if item is None:
        item = _new_item(index, rel, label=label)
    elif item["path"] != rel:
        with contextlib.suppress(FileNotFoundError):
            os.remove(root / item["path"])
    _touch_resources_changed(index, item, digest)
    item["path"] = rel
    _set_fields(item, key=_key_for(project_id, rel), content_hash=digest, outcome="pending", reason=None)
    write_index(root, index)
    return None


def _type_change_outcome(
    root: Path, index: dict, item: dict, rel: str, original: Path, digest: str, origin: dict, added_at: str,
    primary: bool, project_id: str,
) -> dict:
    """
    The row of a same-URI file whose extension differs from the resource's current file (C1, operator decision of
    2026-12-09): the new file is written under its own name and the old file is removed. The label, the origins and
    the provenance are kept; the matched origin's time of this read is refreshed (_refresh_matched_origin).

    The row is 'updated' and names the old path it replaces. A refusal (_move_resource_to) leaves the old file and its
    item as they are.
    """
    label, path = item["label"], item["path"]
    refusal = _move_resource_to(root, index, label, item, rel, original, digest, project_id)
    if refusal is not None:
        return refusal
    if primary:
        write_provenance(root, label, rel, origin, added_at, further=True, primary=True)
    _refresh_matched_origin(root, label, rel, origin, added_at)
    reason = _named_reason(label, path, rel, "same URI as")
    return {"path": rel, "label": label, "outcome": "updated", "reason": reason}


def _same_uri_outcome(
    root: Path, index: dict, item: dict, rel: str, original: Path, digest: str, origin: dict, added_at: str,
    primary: bool, project_id: str,
) -> dict:
    """
    The row of a file whose URI (origin) is already held by the resource `item` (CF-8, first rule of add).

    Same content: 'already present', with the primary change of _origin_outcome when primary is given, and nothing is
    replaced. The content is the normalised text of a text file (_same_normalised_text) and the bytes of a binary; the
    bytes of the file are checked first, so identical bytes always say 'same URI and bytes as'. Different content:
    'updated'. When the extension is the same, the resource's file is replaced in place (_replace_in_place) and its
    index item is pending, so the commit re-uploads it; the label and path are kept. When the extension differs, the
    new file is written under its own name and the old one removed (_type_change_outcome). Either way
    _touch_resources_changed makes citing collateral stale (D79), and the matched origin's time of this read is
    refreshed (A2 of CF-9); its added_at is kept.
    """
    label, path = item["label"], item["path"]
    final = root / path
    if not final.is_file():
        reason = f"{path} ({label}) is not a file; nothing was changed"
        return {"path": rel, "label": label, "outcome": "refused", "reason": reason}
    if hash_file(str(final))[1] == digest:
        return _origin_outcome(root, item, rel, origin, added_at, primary, "same URI and bytes as")
    if _same_normalised_text(final, original):
        return _origin_outcome(root, item, rel, origin, added_at, primary, "same URI and normalised text as")
    if Path(path).suffix.lower() != Path(rel).suffix.lower():
        return _type_change_outcome(root, index, item, rel, original, digest, origin, added_at, primary, project_id)
    _touch_resources_changed(index, item, digest)
    replaced = _replace_in_place(final, original)
    _set_fields(item, content_hash=replaced, outcome="pending", reason=None)
    write_index(root, index)
    if primary:
        write_provenance(root, label, path, origin, added_at, further=True, primary=True)
    _refresh_matched_origin(root, label, path, origin, added_at)
    reason = _named_reason(label, path, rel, "same URI as")
    return {"path": rel, "label": label, "outcome": "updated", "reason": reason}


def _orphan_restorable(root: Path, index: dict, label: str) -> dict | None:
    """
    The provenance data of `label` when that label is an orphan add may restore (C5), else None.

    An orphan is a provenance entry with no index item under its label whose recorded path has no file on disk, or is
    held by an index item with another label (_orphan_provenance). A recorded path that another label holds is not
    restored: the entry is left for status and fsck to report.
    """
    try:
        recorded = _read_provenance_or_none(root, label)
    except NotebookError:
        return None
    if recorded is None:
        return None
    rel = recorded.get("path")
    if not isinstance(rel, str) or _item_for_path(index, rel) is not None or os.path.lexists(root / rel):
        return None
    return recorded


def _restore_orphan_outcome(
    root: Path, index: dict, label: str, recorded: dict, rel: str, original: Path, digest: str, origin: dict,
    added_at: str, primary: bool, project_id: str,
) -> dict:
    """
    Restore the orphan `label` from an add of its origin (C5): the file goes under the orphan's own label, at `rel`.

    The row is 'updated' and its reason names the restore and the path the file was missing at (the recorded path). A
    refusal (_move_resource_to, for example another resource holds `rel`) is returned as it is; the orphan stays an
    orphan.
    The provenance file keeps its origins and added_at; its matched origin's time of this read is refreshed, and its
    path becomes `rel`.
    """
    refusal = _move_resource_to(root, index, label, None, rel, original, digest, project_id)
    if refusal is not None:
        return refusal
    if primary:
        write_provenance(root, label, rel, origin, added_at, further=True, primary=True)
    _refresh_matched_origin(root, label, rel, origin, added_at)
    reason = f"restored {label} from its provenance; its file was missing at {recorded['path']}"
    return {"path": rel, "label": label, "outcome": "updated", "reason": reason}


def _resolve_identity(
    root: Path, index: dict, maps: tuple[dict, dict, dict], original: Path, rel: str, origin: dict | None,
    added_at: str, primary: bool, project_id: str,
) -> dict | None:
    """
    Match a file the operator is adding against the notebook's resources (CF-8), and return its row, or None.

    In order:
      1. Its URI (origin: a page URL or an external URI) is held by a resource: the same content (normalised text, or
         bytes for a binary) gives 'already present'; different content gives 'updated' (_same_uri_outcome). A URI
         held only by an orphan provenance entry restores that entry under its label (C5, _restore_orphan_outcome).
      2. Its bytes are a resource's content hash: with a URI, the URI becomes a further origin of that resource
         ('origin added'); without one, 'already present', naming the resource (it adds nothing).
      3. It is a text file (.md, .markdown, .txt) whose normalised text is a text resource's: as 2, with
         'same normalised text as' in the reason.
      4. None: the file is not known, and add copies it as a new resource (_add_one).
    """
    uri_to_label, hash_to_label, text_to_label = maps
    digest = hash_file(str(original))[1]
    uri = _origin_uri(origin)
    key = _normalised_uri_for_match(uri) if uri is not None else None
    if key is not None and key in uri_to_label:
        label = uri_to_label[key]
        item = _item_for_label(index, label)
        if item is not None and _in_folder(item, ADD_FOLDER):
            return _same_uri_outcome(root, index, item, rel, original, digest, origin, added_at, primary, project_id)
        recorded = _orphan_restorable(root, index, label) if item is None else None
        if recorded is not None:
            return _restore_orphan_outcome(
                root, index, label, recorded, rel, original, digest, origin, added_at, primary, project_id,
            )
    lead = "same bytes as"
    label = hash_to_label.get(digest)
    if label is None and _is_text_identity_file(original.name):
        normalised = normalised_text_bytes(original.read_bytes())
        if normalised:
            label = text_to_label.get(hash_bytes(normalised))
            lead = "same normalised text as"
    item = _item_for_label(index, label) if label is not None else None
    if item is None:
        return None
    if origin is None:
        reason = _named_reason(item["label"], item["path"], rel, lead)
        return {"path": rel, "label": item["label"], "outcome": "already present", "reason": reason}
    return _origin_outcome(root, item, rel, origin, added_at, primary, lead)


def _record_origin_on_present_copy(
    root: Path, item: dict | None, rel: str, external: dict, added_at: str, primary: bool,
) -> dict:
    """
    Record an external --origin for a file already in resources/ with the same bytes, which the identity lookup did not
    match (the copy is not indexed under this hash, or not indexed at all). CF-8: the origin is added (_origin_outcome).

    Raises:
        NotebookError: the file is not indexed (it has no label to record against), or its provenance cannot be read.
    """
    if item is None:
        raise NotebookError(f"{rel} is already present but is not indexed; no origin was recorded")
    return _origin_outcome(root, item, rel, external, added_at, primary, "same bytes as")


def _temp_roots() -> tuple[str, ...]:
    """
    The real folders a file counts as temporary in (D100, decision F): the system temporary folder, $TMPDIR, /tmp and
    /var/tmp, each with its real path (on macOS /tmp is /private/tmp). A file under one does not last, so its origin is
    not re-fetched. Tests monkeypatch this function, since pytest's own folders lie under the system temporary folder.
    """
    candidates = (
        tempfile.gettempdir(), os.environ.get("TMPDIR", ""), "/tmp", "/private/tmp", "/var/tmp", "/private/var/tmp",
    )
    return tuple(sorted({os.path.realpath(path) for path in candidates if path}))


def _under_any(path: str, folders: tuple[str, ...]) -> bool:
    """True when the real path of `path` is one of `folders` or lies below one."""
    real = os.path.realpath(path)
    return any(real == folder or real.startswith(folder.rstrip(os.sep) + os.sep) for folder in folders)


def _refresh_uri_for(origin: dict | None, root: Path, config: dict, config_dir: Path | None) -> str | None:
    """
    The origin URI a copy is re-fetched from by commit --refresh, or None when it is never re-fetched (D100, decision
    F).

    - a page origin: its URL, when a connector claims it;
    - an external origin: its URI, when a connector claims it;
    - a path origin: the file's own file:// URI, unless the file is in a temporary folder (_temp_roots) or in the
      notebook's inbox/ or .ragnart/dropped/ (the file does not last there, so it is not re-fetched);
    - any other origin (an indexed item, a draft, none): None.
    The claim is url_fetch.claim_connector_type on the configuration, so nothing is fetched here.
    """
    if origin is None:
        return None
    kind = origin.get("kind")
    if kind == "page":
        uri = origin.get("url")
    elif kind == "external":
        uri = origin.get("uri")
    elif kind == "path":
        path = origin.get("path")
        if not isinstance(path, str) or not os.path.isabs(path):
            return None
        notebook_folder = str(root)
        kept = (os.path.join(notebook_folder, INBOX_DIRNAME),
                os.path.join(notebook_folder, RAGNART_DIRNAME, DROPPED_DIRNAME))
        if _under_any(path, _temp_roots()) or any(_under_any(path, (folder,)) for folder in kept):
            return None
        uri = Path(path).as_uri()
    else:
        return None
    if not isinstance(uri, str) or not uri:
        return None
    if claim_connector_type(uri, config, connector_base_dir(config_dir)) is None:
        return None
    return uri


def _cache_fields(rel: str, origin: dict | None, root: Path, config: dict, config_dir: Path | None) -> dict:
    """
    The index fields a new copy of `rel` gets for its add-time mode (D100): cached, with its refresh URI when one is
    derivable (_refresh_uri_for). A resources/ .url gets none: it is re-checked by the registry's own .url path (D92).
    """
    if _is_url_resource(rel):
        return {}
    fields = {"cache": CACHE_CACHED}
    uri = _refresh_uri_for(origin, root, config, config_dir)
    if uri is not None:
        fields["refresh_uri"] = uri
    return fields


def _add_one(
    root: Path,
    index: dict,
    project_id: str,
    config: dict,
    original: Path,
    rel: str,
    page_url: str | None,
    fetched_at: str | None,
    added_at: str,
    external: dict | None = None,
    primary: bool = False,
    origins: list[dict] | None = None,
    config_dir: Path | None = None,
) -> dict:
    """
    Copy one file into the notebook and record it. Returns its row: path, label, outcome and reason.

    It runs when _resolve_identity matched nothing: the file is not a known URI, bytes or normalised text.

    `origins` (a kept inbox or dropped item) gives the copy's origins from its sidecar, primary first; it replaces
    the origin the other arguments would give. An empty or missing list means the usual origin.

    For a new copy the order is fixed. The copy is linked into place first. Then its index item is written as
    `pending` with a label, and only then its provenance file. A crash between steps leaves a file the index does not
    know (commit labels it later) or a label without provenance (harmless). It never leaves a label that is not
    on disk, so no label is reused.

    A file already in the index under the same path keeps its label, since it is the same file coming back. A
    provenance file that already exists is kept, not replaced: its origin is the first copy's origin. The one exception
    is an external --origin given for a file already present (_record_origin_on_present_copy).

    A new copy is cached (CACHE_CACHED), with the refresh URI its origin gives when one is derivable (_cache_fields).
    """
    final = root / rel
    item = _item_for_path(index, rel)
    outcome, reason, digest = _place_copy(original, final, rel, index, item["label"] if item else None)
    if outcome == "refused":
        return {"path": rel, "label": item["label"] if item else None, "outcome": "refused", "reason": reason}
    if outcome == "already present":
        if external is None:
            return {"path": rel, "label": item["label"] if item else None, "outcome": "already present", "reason": None}
        return _record_origin_on_present_copy(root, item, rel, external, added_at, primary)

    if external is not None:
        origin = external
    elif page_url is not None:
        origin = page_origin(page_url, fetched_at)
    else:
        origin = file_origin(original, _state_db_path(config), config["sources"])
    if origins:
        origin, further = origins[0], origins[1:]
    else:
        further = []
    if item is None:
        item = _new_item(index, rel)
    _touch_resources_changed(index, item, digest)
    _set_fields(
        item, key=_key_for(project_id, rel), content_hash=digest, outcome="pending", reason=None,
        **_cache_fields(rel, origin, root, config, config_dir),
    )
    write_index(root, index)

    if not provenance_path(root, item["label"]).exists():
        write_provenance(root, item["label"], rel, origin, added_at)
        for extra in further:
            write_provenance(root, item["label"], rel, extra, added_at, further=True)
    return {"path": rel, "label": item["label"], "outcome": "pending", "reason": None}


def _refused_by_admission(index: dict, original: Path, rel: str, refusal: str, config: dict) -> dict:
    """
    Return the row of a file the index registry's filesystem source does not admit (design §2.4.2, D28). Nothing is copied.

    The file is refused on its own: the other files of the same add go on. The row names the file by its original path
    (the file the operator gave, which is not in the notebook), and the reason names the registry, the cause, and that
    the file cannot be added to this notebook.
    """
    item = _item_for_path(index, rel)
    registry = index.get("registry", config.get("registry", {}).get("name"))
    return {
        "path": str(original),
        "label": item["label"] if item else None,
        "outcome": "refused",
        "reason": (
            f"the filesystem source of registry {registry!r} does not admit it ({refusal}); "
            "it cannot be added to this notebook"
        ),
    }


def _register_pending(maps: tuple[dict, dict, dict], root: Path, item: dict | None, origin: dict | None) -> None:
    """
    Add a copy this add just made to the identity maps, so a later file of the same add matches it (CF-8).

    The copy's hash, its origin's URI and, for a text file, its normalised text are registered; setdefault keeps the
    first label for a key already held.
    """
    if item is None:
        return
    uri_to_label, hash_to_label, text_to_label = maps
    if item.get("content_hash"):
        hash_to_label.setdefault(item["content_hash"], item["label"])
    uri = _origin_uri(origin)
    if uri is not None:
        uri_to_label.setdefault(_normalised_uri_for_match(uri), item["label"])
    if _is_text_identity_file(item["path"]):
        normalised = normalised_text_bytes((root / item["path"]).read_bytes())
        if normalised:
            text_to_label.setdefault(hash_bytes(normalised), item["label"])


def _consume_source(original: Path, sidecar: Path) -> None:
    """
    Remove a kept item and its sidecar, after the item is in resources/ (or matched a resource) (R8, design §10.6).

    The caller holds the commit lock, so gc (which takes it too) cannot delete the item between the two steps.
    """
    with contextlib.suppress(FileNotFoundError):
        os.unlink(original)
    with contextlib.suppress(FileNotFoundError):
        os.unlink(sidecar)


def _keep_one(
    root: Path, index: dict, maps: tuple[dict, dict, dict], project_id: str, config: dict, original: Path, rel: str,
    kind: str, added_at: str, config_dir: Path | None = None,
) -> dict:
    """
    Keep one inbox item (kind "inbox") or restore one dropped item (kind "dropped") into resources/ (design §7.3).

    The item's sidecar gives its origins, primary first. CF-8 applies first, as for any file: a resource with the same
    URI or bytes takes the outcome (already present, updated, origin added), and the item is then consumed. Otherwise
    the item is copied in as a new resource with a fresh label, and its origins become its provenance. Either way, after
    a copy that is not refused, the item and its sidecar are removed (under the commit lock, so gc cannot race this).

    An item that is gone when the lock is taken (gc or a drop removed it) is refused, and nothing is added. A symbolic
    link is refused and never followed or consumed: its target is not the operator's item to move.
    """
    where = INBOX_DIRNAME if kind == "inbox" else f"{RAGNART_DIRNAME}/{DROPPED_DIRNAME}"
    if original.is_symlink():
        return {
            "path": rel, "label": None, "outcome": "refused",
            "reason": f"{where}/{original.name} is a symbolic link; it cannot be kept",
        }
    if not original.is_file():
        return {
            "path": rel, "label": None, "outcome": "refused",
            "reason": f"{original.name} is no longer in {where}/ (it expired or was dropped); nothing was added",
        }
    sidecar = inbox_sidecar_path(root, original.name) if kind == "inbox" else dropped_sidecar_path(root, original.name)
    origins = sidecar_origins(read_sidecar(sidecar))
    keep_origin = origins[0] if origins else None
    row = _resolve_identity(root, index, maps, original, rel, keep_origin, added_at, False, project_id)
    if row is None:
        row = _add_one(
            root, index, project_id, config, original, rel, None, None, added_at, origins=origins or None,
            config_dir=config_dir,
        )
        if row["outcome"] == "pending":
            _register_pending(maps, root, _item_for_label(index, row["label"]), keep_origin)
    if row["outcome"] != "refused":
        _consume_source(original, sidecar)
    return row


def add(
    paths: list[str],
    project_root: Path,
    registry_client,
    config: dict,
    no_commit: bool = False,
    page_url: str | None = None,
    fetched_at: str | None = None,
    origin: str | None = None,
    parent: str | None = None,
    title: str | None = None,
    accessed_at: str | None = None,
    primary: bool = False,
    url: str | None = None,
    config_dir: Path | None = None,
) -> dict:
    """
    Copy files or folders into the notebook's resources/ folder, and by default commit them (design §7.3, §10.6 R3).

    Each file is first matched against the notebook's resources (CF-8, _resolve_identity), in this order: its URI (the
    --origin or --page-url) held by a resource gives 'already present' (same bytes) or 'updated' (different bytes: the
    resource's file is replaced in place under its label); its bytes, or for a text file its normalised text, held by a
    resource gives 'origin added' (the URI, if any, becomes a further origin of that resource) or 'already present'.
    A file that matches nothing is copied as a new resource (_add_one), with 'pending' as its outcome.

    Each file is copied with a non-replacing hard link (see _place_copy), so an existing file is never overwritten:
    the same bytes are reported as 'already present', and different bytes are 'refused' with the conflict named. A new
    copy gets its label and index item at once, as `pending`, and its provenance (design §4.5, §15.2 P3): a web page
    when --page-url is given, otherwise the item it came from in the queue or its path. The copies and the index are
    written under commit.lock, so a commit running at the same time cannot overwrite them. The lock is released before
    commit runs, which takes its own.

    Args:
        paths: The files or folders to add, as typed (relative paths are taken from the process's directory).
        project_root: The notebook folder.
        registry_client: A RegistryClient, or a fake for commit.
        config: The loaded ragnart.yaml. The ingestion-host check and the queue database path come from it.
        no_commit: When True, the copies are indexed as `pending` but nothing is submitted to the registry.
        page_url: The URL of a web page that was saved to the one file in `paths`.
        fetched_at: When that page was fetched, as an ISO-8601 string. Given with page_url, and only then.
        origin: The URI of the external system the one file in `paths` was read from (D73). It must be well-formed and
            its scheme must be in config's external_origins.schemes (D74). Exclusive with page_url.
        parent: The URI of the item the external file belongs to. Given with origin, and only then.
        title: The file's title in the external system. Given with origin, and only then.
        accessed_at: When the file was read from the external system, as an ISO-8601 string. Given with origin, and only
            then; the default is the time of this add.
        primary: With origin, True to make it the primary origin of the copy it matches (an origin added to a resource
            is appended unless this is given; an origin already held is moved to the front). Given with origin only.
        url: The URI the one file in `paths` already is: a .url shortcut the caller wrote and validated as a link a
            connector claims (add does not re-validate its form or claim here). Its origin is the external origin of
            that URI (kind external, uri the link). Exclusive with origin and page_url; title and accessed_at go with it
            as with origin, parent does not.
        config_dir: The folder declared connector paths resolve against, for the refresh URI a new copy is given (D100).
            None: the folder of the configuration file, when one can be named.

    Returns:
        A dict: copies (one row per file: path, label, outcome, reason), and commit (the commit result, or None when
        no_commit). The outcome is one of: 'pending' (a new copy, indexed at once; when commit runs, its row gives the
        final outcome, 'indexed' or 'refused'), 'already present' (same bytes, or the same URI and bytes, or the same
        origin again), 'origin added' (a further origin of a resource with the same bytes or normalised text), 'updated'
        (the URI's resource got new bytes, replaced in place under its label), or 'refused'. The reason names the
        resource (its label and path) when the resource is not the file the operator gave.

    Raises:
        NotebookError: the arguments are inconsistent, a path does not exist or overlaps the notebook, this is not the
            ingestion host, the folder has no readable marker, or a provenance file cannot be read (nothing is changed
            for that file).
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    _check_add_arguments(
        paths, page_url, fetched_at, origin, parent, title, accessed_at,
        external_origin_schemes(config) if origin is not None else frozenset(),
        primary=primary, url=url,
    )
    _refuse_off_host(config)
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; add needs a notebook")
    planned = _planned_copies(paths, root)
    added_at = datetime.now(timezone.utc).isoformat()
    external = None
    if origin is not None:
        external = external_origin(origin, parent, title, accessed_at if accessed_at is not None else added_at)
    elif url is not None:
        external = external_origin(url, None, title, accessed_at if accessed_at is not None else added_at)

    rows: list[dict] = []
    if (page_url is not None or origin is not None or url is not None) and any(
        keep_kind(root, original) for original, _rel in planned
    ):
        raise NotebookError(
            "an inbox or dropped item keeps the origin it was captured or dropped with; add it without --origin, "
            "--page-url or --url"
        )
    lock_fd = acquire_commit_lock(root)
    try:
        index = read_index(root)
        _refuse_registry_mismatch(index, config)
        maps = _build_identity_maps(root, index)
        identity_origin = external
        if identity_origin is None and page_url is not None:
            identity_origin = page_origin(page_url, fetched_at)
        for original, rel in planned:
            kind = keep_kind(root, original)
            if kind is not None:
                # An inbox or dropped item is already inside the notebook: keep (or restore) moves it into resources/,
                # so the crawl-root admission does not apply to it. _keep_one keeps its other checks: a symbolic link is
                # refused there, so its row names the link and not the location of its target; CF-8 and the lock apply.
                rows.append(_keep_one(
                    root, index, maps, marker["id"], config, original, rel, kind, added_at, config_dir=config_dir,
                ))
                continue
            # A saved web page and an external file belong to no crawl root (D28, D73): each is admitted from anywhere
            # but a denied real path. Files under another registry's crawl roots are refused by listing them in the
            # sources' deny_real_paths (D59).
            refusal = filesystem_path_refusal(
                str(original), config, under_crawl_root=page_url is None and origin is None and url is None,
            )
            if refusal is not None:
                rows.append(_refused_by_admission(index, original, rel, refusal, config))
                continue
            row = _resolve_identity(
                root, index, maps, original, rel, identity_origin, added_at, primary, marker["id"],
            )
            if row is None:
                row = _add_one(
                    root, index, marker["id"], config, original, rel, page_url, fetched_at, added_at,
                    external=external, primary=primary, config_dir=config_dir,
                )
                if row["outcome"] == "pending":
                    _register_pending(maps, root, _item_for_label(index, row["label"]), identity_origin)
            rows.append(row)
        # R4: the generation the files were placed under. A commit that bumps it later started after they were placed.
        since_generation = generation_of(index)
        placed = [row["label"] for row in rows if row.get("outcome") in ("pending", "updated") and row.get("label")]
    finally:
        # Closing the descriptor releases the lock. A run under a `run` wrapper holds no descriptor (None).
        if lock_fd is not None:
            os.close(lock_fd)

    result = {"copies": rows, "commit": None}
    if not no_commit:
        result["commit"] = _commit_or_wait(
            root, registry_client, config, marker, since_generation, placed, config_dir=config_dir,
        )
    return result


def add_non_cached(
    targets: list[str],
    project_root: Path,
    registry_client,
    config: dict,
    *,
    no_commit: bool = False,
    title: str | None = None,
    accessed_at: str | None = None,
    config_dir: Path | None = None,
) -> dict:
    """
    Add origins as non-cached resources (D100, decision C): one pointer file per origin in resources/, holding the
    origin's URI, and no copy of its content.

    Each target is either a URI (`<scheme>://...`, claimed by a connector of the configuration) or an existing file, which
    becomes the file:// URI of its absolute path. A folder is refused, as is a file the notebook would lose (in the
    inbox, the dropped folder or a temporary folder: those are cached), a file inside the notebook, an ignored file name,
    and a file the registry's filesystem source does not admit (a refused row, as add does).

    A URI already held by a resource (its provenance) gives 'already present' and no new pointer. A new pointer is
    indexed at once as `pending` with cache 'non_cached', its pointer_hash (the md5 of the pointer file) and no content
    hash, and its provenance records the URI (external origin, with title and accessed_at). The first fetch is commit's
    (D100 step 8); with no_commit nothing is submitted.

    Raises:
        NotebookError: a target is not a URI or a file that may be added, the URI is not claimed by a connector, or the
            folder has no readable marker (nothing is changed).
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    if not targets:
        raise NotebookError("add --non-cached needs at least one file or URI")
    _refuse_off_host(config)
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; add needs a notebook")
    added_at = datetime.now(timezone.utc).isoformat()
    accessed = accessed_at if accessed_at is not None else added_at
    cfg_dir = connector_base_dir(config_dir)
    planned = [_non_cached_target(root, config, given, cfg_dir) for given in targets]
    lock_fd = acquire_commit_lock(root)
    try:
        index = read_index(root)
        _refuse_registry_mismatch(index, config)
        maps = _build_identity_maps(root, index)
        rows: list[dict] = []
        for uri, original, name in planned:
            if original is not None:
                refusal = filesystem_path_refusal(str(original), config, under_crawl_root=True)
                if refusal is not None:
                    rows.append(_refused_by_admission(index, original, f"{ADD_FOLDER}/{original.name}", refusal, config))
                    continue
            held = maps[0].get(_normalised_uri_for_match(uri))
            if held is not None:
                item = _item_for_label(index, held)
                rows.append({
                    "path": item["path"] if item is not None else uri, "label": held, "outcome": "already present",
                    "reason": f"same origin as {held} ({item['path']})" if item is not None else None,
                })
                continue
            rel = _free_pointer_rel(root, index, name)
            origin = external_origin(uri, None, title, accessed)
            with tempfile.TemporaryDirectory(prefix="ragnart-pointer-") as staging:
                staged = Path(staging) / "pointer"
                staged.write_text(pointer_text(uri), encoding="utf-8")
                outcome, reason, digest = _place_copy(staged, root / rel, rel, index, None)
            if outcome != "pending":
                rows.append({"path": rel, "label": None, "outcome": outcome, "reason": reason})
                continue
            item = _new_item(index, rel)
            _touch_resources_changed(index, item, digest)
            _set_fields(
                item, key=_key_for(marker["id"], rel), pointer_hash=digest, content_hash=None, outcome="pending",
                reason=None, cache=CACHE_NON_CACHED,
            )
            write_index(root, index)
            if not provenance_path(root, item["label"]).exists():
                write_provenance(root, item["label"], rel, origin, added_at)
            _register_pending(maps, root, item, origin)
            rows.append({"path": rel, "label": item["label"], "outcome": "pending", "reason": None})
        since_generation = generation_of(index)
        placed = [row["label"] for row in rows if row.get("outcome") == "pending" and row.get("label")]
    finally:
        if lock_fd is not None:
            os.close(lock_fd)
    result = {"copies": rows, "commit": None}
    if not no_commit:
        result["commit"] = _commit_or_wait(
            root, registry_client, config, marker, since_generation, placed, config_dir=config_dir,
        )
    return result


def _non_cached_target(root: Path, config: dict, given: str, cfg_dir: Path | None) -> tuple[str, Path | None, str]:
    """
    Check one target of add --non-cached and return (its URI, its file or None for a URI, the pointer's stem name).

    Raises NotebookError for a target that may not be added as a pointer (see add_non_cached). Nothing is written here.
    """
    if URI_PATTERN.fullmatch(given) is not None:
        problem = composite_uri_problem(given)
        if problem is not None:
            raise NotebookError(f"'{given}' {problem}")
        if claim_connector_type(given, config, cfg_dir) is None:
            raise NotebookError(f"unsupported item type: no connector claims {given}")
        return given, None, f"{slug_for_url(given)}{POINTER_SUFFIX}"
    original = Path(os.path.abspath(given))
    if not os.path.lexists(original):
        raise NotebookError(f"{given} does not exist")
    if not original.is_file():
        raise NotebookError("--non-cached takes files and URIs, one pointer per origin")
    kind = keep_kind(root, original)
    if kind is not None:
        where = INBOX_DIRNAME if kind == "inbox" else f"{RAGNART_DIRNAME}/{DROPPED_DIRNAME}"
        raise NotebookError(f"{given} is in {where}/, which does not last; add it cached (without --non-cached)")
    if original == root or root in original.parents:
        raise NotebookError(f"{given} overlaps the notebook folder {root}; add takes files from outside the notebook")
    if _under_any(str(original), _temp_roots()):
        raise NotebookError(f"{given} is in a temporary folder, which does not last; add it cached (without --non-cached)")
    verdict = builtin_verdict(original.name)
    if verdict.ignored:
        raise NotebookError(f"{given} matches the built-in ignore pattern '{verdict.pattern}'; nothing was added")
    return original.as_uri(), original, f"{original.name}{POINTER_SUFFIX}"


def _free_pointer_rel(root: Path, index: dict, name: str) -> str:
    """The resources/ path of a new pointer named `name`, with -2, -3 ... before .ptr on a clash (_free_name)."""
    def taken(candidate: str) -> bool:
        rel = f"{ADD_FOLDER}/{candidate}"
        return (root / rel).exists() or _item_for_path(index, rel) is not None

    stem = name[: -len(POINTER_SUFFIX)]
    return f"{ADD_FOLDER}/{_free_name(stem, POINTER_SUFFIX, taken)}"


# R4 and R5 (design §10.6): an add does not exit 75 when a commit is running. It waits for the next commit, which covers
# its files, for at most COALESCE_TIMEOUT_S; `ragnart commit` itself still exits 75 at once.
COALESCE_TIMEOUT_S = 60.0
COALESCE_POLL_S = 0.5


def _newer_generation(root: Path, since_generation: int) -> bool:
    """True when the notebook's index has a commit generation above `since_generation` (R4)."""
    return generation_of(read_index(root)) > since_generation


def _release_lock(fd: int | None) -> None:
    """Close the commit lock's descriptor, which releases the lock. None (a lock held by an ancestor) closes nothing."""
    if fd is not None:
        os.close(fd)


def _await_commit_lock(lock_path: str, deadline: float) -> int | None:
    """
    Wait for the commit lock until the monotonic `deadline`, then return its descriptor (None under an ancestor).

    Exits with EXIT_LOCK_HELD, naming the holder, when the deadline passes with the lock still held.
    """
    while True:
        remaining = max(0.0, min(COALESCE_POLL_S, deadline - time.monotonic()))
        fd = acquire_or_wait(lock_path, timeout_s=remaining, poll_s=COALESCE_POLL_S)
        if fd is not None or held_by_ancestor(lock_path):
            return fd
        if time.monotonic() >= deadline:
            exit_lock_held(lock_path)


def _covered_result(root: Path, marker: dict, placed: list[str]) -> dict:
    """
    The commit result of an add whose files a newer commit covered (R4): the final index rows of its placed labels.

    The result has the shape of commit's: files holds one row per placed label still in the index, with the outcome the
    covering commit gave it, and the counts. No second commit runs, so the deletion phase (run by that commit)
    is not reported here.
    """
    index = read_index(root)
    rows = []
    for label in placed:
        item = _item_for_label(index, label)
        if item is None:
            continue
        rows.append({
            "path": item["path"], "label": label, "outcome": item.get("outcome", "pending"),
            "reason": item.get("reason"),
        })
    result = _new_result(marker, root)
    result["files"] = sorted(rows, key=_result_row_sort_key)
    return _with_counts(result)


def _commit_or_wait(
    root: Path, registry_client, config: dict, marker: dict, since_generation: int, placed: list[str],
    timeout_s: float | None = None, *, config_dir: Path | None = None,
) -> dict:
    """
    The commit that follows an add (design §10.6 R4, R5): run it, or report from the commit that covers the add's files.

    `since_generation` is the index generation the add held while it placed `placed` (labels) under the commit lock. A
    commit that bumps the generation past it started after the files were placed, so its walk covers them:
      - while the add waits, a generation above `since_generation` means such a commit is running or has run: the add
        waits for the lock to be free (at most `timeout_s` more), then returns _covered_result, with no second commit;
      - when the lock is taken and no such generation exists, the add runs the commit body (_commit_locked), which
        bumps the generation (R4), and returns its result.
    With no newer generation, the lock still held after `timeout_s` (COALESCE_TIMEOUT_S by default) exits 75 naming the
    holder, as acquire_or_exit does. A lock held by an ancestor process is taken as held by this process.

    Returns:
        The commit result (as commit returns it), or the covered result.

    Raises:
        SystemExit: with code EXIT_LOCK_HELD (75) when the lock stays held past the timeout.
    """
    if timeout_s is None:
        timeout_s = COALESCE_TIMEOUT_S
    lock_path = commit_lock_path(root)
    deadline = time.monotonic() + timeout_s
    while True:
        if _newer_generation(root, since_generation):
            fd = _await_commit_lock(lock_path, time.monotonic() + timeout_s)
            try:
                return _covered_result(root, marker, placed)
            finally:
                _release_lock(fd)
        remaining = max(0.0, min(COALESCE_POLL_S, deadline - time.monotonic()))
        fd = acquire_or_wait(lock_path, timeout_s=remaining, poll_s=COALESCE_POLL_S)
        if fd is None and not held_by_ancestor(lock_path):
            if time.monotonic() >= deadline:
                exit_lock_held(lock_path)
            continue
        try:
            if _newer_generation(root, since_generation):
                return _covered_result(root, marker, placed)
            owner = _notebook_owner(root, config)
            return _commit_locked(registry_client, config, root, marker, owner, only=None, config_dir=config_dir)
        finally:
            _release_lock(fd)


# ---------------------------------------------------------------------------
# The inbox (NB-B7): drop, gc and the inbox listing (design §7.3)
# ---------------------------------------------------------------------------

def _inbox_expiry_days(marker: dict) -> int:
    """The inbox expiry of the notebook in days: project.toml's inbox_expiry_days, else DEFAULT_INBOX_EXPIRY_DAYS."""
    value = marker.get("inbox_expiry_days")
    if value is None:
        return DEFAULT_INBOX_EXPIRY_DAYS
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise NotebookError("project.toml inbox_expiry_days must be a whole number of days, at least 1")
    return value


def _move_into_dropped(
    root: Path, source: Path, name: str, rel: str, origins: list[dict], label: str | None, dropped_at: str,
    captured_at: str | None,
) -> None:
    """
    Move `source` into .ragnart/dropped/<name> and write its sidecar (R8, R9).

    The item is linked there without replacing anything: a dropped item of the same name is refused, and nothing moves.
    The sidecar is written after the link and before the source is removed, so a crash leaves a sidecar without an
    item (gc removes it) or an item without a sidecar (gc reads its mtime), never a lost item.
    """
    folder = dropped_dir(root)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    refusal = (
        f"a dropped item named {name} is already in {RAGNART_DIRNAME}/{DROPPED_DIRNAME}/; nothing was dropped. "
        "Restore it (ragnart add) or wait for gc to remove it, then drop this one"
    )
    try:
        os.link(source, target)
    except FileExistsError:
        raise NotebookError(refusal) from None
    write_sidecar(
        dropped_sidecar_path(root, name),
        new_dropped_sidecar(rel, origins, label, dropped_at, captured_at=captured_at),
    )
    os.unlink(source)


# The origin kinds whose target only the harness can reach (D72-D74, D92(e)): a saved web page and an external file.
TARGET_OBSERVED_ORIGIN_KINDS = ("external", "page")


def _target_origin(project_root: Path, label: str) -> dict | None:
    """The first origin of the copy with this label whose target is outside the notebook (see the kinds above), or None."""
    data = _read_provenance_or_none(project_root, label)
    if data is None:
        return None
    return next(
        (
            origin
            for origin in _read_origins(data)
            if isinstance(origin, dict) and origin.get("kind") in TARGET_OBSERVED_ORIGIN_KINDS
        ),
        None,
    )


def _has_target_origin(project_root: Path, label: str) -> bool:
    """True when the copy with this label has an origin whose target is outside the notebook (see the kinds above)."""
    return _target_origin(project_root, label) is not None


def observable_resource_origin(project_root: Path, rel: str) -> str | None:
    """
    The URI of the external or page origin of the resource at `rel` (relative to the notebook folder), when `observe`
    accepts that resource for its target time (the same check as observe, D92(e)); None otherwise.

    None when `rel` is not an indexed resource under resources/, or its copy has no external or page origin. A .url
    resource is not answered here: the caller reads its target as a URI. Read only: nothing is written and no lock is
    taken. A provenance file that cannot be read raises NotebookError, as it does for observe.
    """
    rel = posixpath.normpath(rel.replace(os.sep, "/"))
    if _top_folder(rel) != ADD_FOLDER:
        return None
    index = read_index(Path(project_root))
    item = _item_for_path(index, rel)
    if item is None:
        return None
    return _origin_uri(_target_origin(Path(project_root), item["label"]))


def observe(project_root: Path, rel: str, modified_at: str, version: str | None = None) -> dict:
    """
    Record the target time of a resource or a draft, as the harness read it (D92(b), (c), (e)): `ragnart observe`.

    `rel` is the path relative to the notebook folder: resources/<file> or drafts/<file>. `modified_at` is the target's
    own last-modified time as a UTC ISO-8601 string (the CLI validates it), and `version` its ETag or change tag, or
    None.
    They are recorded as given, never verified; the trust is the same as `add --origin`'s accessed_at. The record is
    target_modified_at, target_version and observed_at on a resource's index item, and index["drafts"][rel] for a draft.
    The write takes the commit lock. A resource's file time does not move: resources_changed_at moves only on a commit
    that changes content (D92(d)).

    Precedence (D92(e)): observe is the only writer of these fields for a resource with an external or page origin and
    no .url, and for every .url draft. For a resource whose .url target a connector claims, the commit's result is the
    authoritative writer: it is written by each commit that submits the .url (a new or changed pointer, or commit
    --refresh), and overwrites what observe recorded, so an observation of such a resource is transient until the next
    such commit. Do not refuse observe on a connector-claimed .url: the CLI loads no connectors, so it cannot know.

    Refusals (NotebookError, nothing written): the path is neither an indexed resource nor a draft; a resource with no
    external or page origin and no .url content; a local draft that is not a .url (its time is its mtime); a draft that
    is not a file. Raises SystemExit with EXIT_LOCK_HELD (75) when another commit holds the lock.

    Returns:
        A dict: kind ('resource' or 'draft'), path (rel), label (the resource's label, None for a draft), and the
        recorded target_modified_at and target_version.
    """
    root = Path(os.path.abspath(project_root))
    if _read_marker_or_none(root) is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; observe needs a notebook")
    rel = posixpath.normpath(rel.replace(os.sep, "/"))
    folder = _top_folder(rel)
    lock_fd = acquire_commit_lock(root)
    try:
        index = read_index(root)
        if folder == ADD_FOLDER:
            item = _item_for_path(index, rel)
            if item is None:
                raise NotebookError(f"{rel} is not an indexed resource; nothing was observed")
            if _file_type(rel) != "url" and not _has_target_origin(root, item["label"]):
                raise NotebookError(
                    f"{rel} has no external or page origin and is not a .url, so its target is not observed; "
                    "nothing was observed"
                )
            kind, label, target = "resource", item["label"], item
        elif folder == DRAFTS_FOLDER:
            if _file_type(rel) != "url":
                raise NotebookError(
                    f"{rel} is a local draft: its time is its modification time, so it is not observed; "
                    "only a .url draft is"
                )
            if not (root / rel).is_file():
                raise NotebookError(f"{rel} is not a file in the notebook; nothing was observed")
            kind, label = "draft", None
            target = index.setdefault("drafts", {}).setdefault(rel, {})
        else:
            raise NotebookError(
                f"{rel} is neither a resource nor a draft: observe takes resources/<file> or drafts/<file>"
            )
        target["target_modified_at"] = modified_at
        target["target_version"] = version
        target["observed_at"] = _utc_now()
        write_index(root, index)
    finally:
        _release_lock(lock_fd)
    return {
        "kind": kind, "path": rel, "label": label,
        "target_modified_at": modified_at, "target_version": version,
    }


def drop(project_root: Path, rel: str, registry_client, config: dict) -> dict:
    """
    Drop an inbox item or a resource: move it into .ragnart/dropped/ with its sidecar (design §7.3, §10.6 R8, R9).

    `rel` is the path relative to the notebook folder: inbox/<item>, or resources/<path> (an indexed file).
    The move takes the commit lock, and the file is linked into .ragnart/dropped/ without replacing anything.
      - An inbox item has no index item and no label: no commit runs.
      - A resource loses its index item and its provenance file (its label is retired, never reused, as a deleted
        file's is, and the collateral that cites it is marked stale, D67); then a commit runs, and its chunks leave the
        index with the registry's delete.
    A dropped item is restorable with `ragnart add .ragnart/dropped/<name>` until gc removes it (DROPPED_GRACE_DAYS).
    A name ending in .json is refused: the .json files of .ragnart/dropped/ are the sidecars.

    Returns:
        A dict: kind ('inbox' or 'resource'), path (rel), dropped (the name in .ragnart/dropped/), label (None for an
        inbox item), and commit (the commit result for a resource, else None).

    Raises:
        NotebookError: the path is not an inbox item or an indexed resource, the file is gone, the name ends in
            .json, or a dropped item of that name exists (nothing moved).
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    if _read_marker_or_none(root) is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; drop needs a notebook")
    rel = posixpath.normpath(rel.replace(os.sep, "/"))
    parts = rel.split("/")
    if len(parts) == 2 and parts[0] == INBOX_DIRNAME:
        kind = "inbox"
    elif len(parts) >= 2 and parts[0] == ADD_FOLDER:
        kind = "resource"
    else:
        raise NotebookError(f"{rel} is not an inbox item or a resource: drop takes inbox/<item> or resources/<file>")
    name = parts[-1]
    if name.endswith(SIDECAR_SUFFIX):
        raise NotebookError(
            f"{name} ends in {SIDECAR_SUFFIX}, the suffix of the sidecars of dropped items; rename it first"
        )
    source = root / rel
    lock_fd = acquire_commit_lock(root)
    try:
        if not source.is_file():
            raise NotebookError(f"{rel} is not a file in the notebook (gone, or a folder); nothing was dropped")
        dropped_at = _utc_now()
        if kind == "inbox":
            sidecar = read_sidecar(inbox_sidecar_path(root, name))
            _move_into_dropped(
                root, source, name, rel, sidecar_origins(sidecar), None, dropped_at,
                sidecar.get("captured_at") if sidecar else None,
            )
            with contextlib.suppress(FileNotFoundError):
                os.unlink(inbox_sidecar_path(root, name))
            result = {"kind": "inbox", "path": rel, "dropped": name, "label": None, "commit": None}
        else:
            index = read_index(root)
            item = _item_for_path(index, rel)
            if item is None:
                raise NotebookError(f"{rel} is not indexed yet; run `ragnart commit` first, then drop it")
            label = item["label"]
            recorded = _read_provenance_or_none(root, label)
            origins = _read_origins(recorded) if recorded is not None else []
            _move_into_dropped(root, source, name, rel, origins, label, dropped_at, None)
            stamp = _utc_now()
            index["resources_changed_at"] = stamp
            index.setdefault("resources_removed", []).append({"label": label, "removed_at": stamp})
            index["items"] = [entry for entry in index["items"] if entry is not item]
            write_index(root, index)
            with contextlib.suppress(FileNotFoundError):
                os.unlink(provenance_path(root, label))
            result = {"kind": "resource", "path": rel, "dropped": name, "label": label, "commit": None}
    finally:
        # Closing the descriptor releases the lock. A run under a `run` wrapper holds no descriptor (None).
        if lock_fd is not None:
            os.close(lock_fd)
    if kind == "resource":
        result["commit"] = commit(root, registry_client, config)
    return result


def _gc_locked(root: Path, marker: dict, now: datetime | None = None) -> dict:
    """
    Delete the expired inbox items and dropped items, with their sidecars, for a caller that holds the commit lock.

    An inbox item expires inbox_expiry_days after its captured_at (its file's mtime when it has no sidecar time); a
    dropped item DROPPED_GRACE_DAYS after its dropped_at. The boundary is not expired: an item exactly that old stays.
    Sidecars whose item is gone are removed too. Returns {"inbox": n, "dropped": m}, the numbers of items removed.
    """
    now = now if now is not None else datetime.now(timezone.utc)
    days = _inbox_expiry_days(marker)
    removed_inbox = 0
    for name in inbox_item_names(root):
        item = inbox_dir(root) / name
        sidecar_path = inbox_sidecar_path(root, name)
        since = stamp_or_mtime(read_sidecar(sidecar_path), "captured_at", item)
        if expired(since, now, days):
            _consume_source(item, sidecar_path)
            removed_inbox += 1
    _remove_orphan_sidecars(inbox_sidecar_dir(root), inbox_dir(root))
    removed_dropped = 0
    folder = dropped_dir(root)
    if folder.is_dir():
        for entry in sorted(os.scandir(folder), key=lambda e: e.name):
            if not entry.is_file(follow_symlinks=False) or entry.name.endswith(SIDECAR_SUFFIX):
                continue
            item = folder / entry.name
            sidecar_path = dropped_sidecar_path(root, entry.name)
            since = stamp_or_mtime(read_sidecar(sidecar_path), "dropped_at", item)
            if expired(since, now, DROPPED_GRACE_DAYS):
                _consume_source(item, sidecar_path)
                removed_dropped += 1
        _remove_orphan_sidecars(folder, folder)
    _trim_capture_log(root)
    return {"inbox": removed_inbox, "dropped": removed_dropped}


CAPTURE_LOG_MAX_BYTES = 1024 * 1024
CAPTURE_LOG_KEEP_BYTES = 256 * 1024


def _trim_capture_log(root: Path) -> bool:
    """
    Trim <root>/.ragnart/capture.log (the capture hook's output) when it exceeds CAPTURE_LOG_MAX_BYTES.

    The file is rewritten to its last CAPTURE_LOG_KEEP_BYTES, starting after the first newline in that tail so no
    line is cut in half. The rewrite is atomic (a temporary file moved over the log). Returns True when it trimmed.
    A missing log is not an error. Lines the hook appends during the rewrite may be lost; the log is diagnostic only.
    """
    log = root / ".ragnart" / "capture.log"
    try:
        size = log.stat().st_size
    except FileNotFoundError:
        return False
    if size <= CAPTURE_LOG_MAX_BYTES:
        return False
    with open(log, "rb") as handle:
        handle.seek(size - CAPTURE_LOG_KEEP_BYTES)
        tail = handle.read()
    newline = tail.find(b"\n")
    if newline != -1:
        tail = tail[newline + 1:]
    _write_bytes_atomic(log, tail)
    return True


def _remove_orphan_sidecars(sidecar_folder: Path, item_folder: Path) -> None:
    """Remove each `<name>.json` in sidecar_folder whose item `name` is not in item_folder (a sidecar with no item)."""
    if not sidecar_folder.is_dir():
        return
    for entry in os.scandir(sidecar_folder):
        if not entry.name.endswith(SIDECAR_SUFFIX) or not entry.is_file(follow_symlinks=False):
            continue
        item_name = entry.name[: -len(SIDECAR_SUFFIX)]
        if not (item_folder / item_name).is_file():
            with contextlib.suppress(FileNotFoundError):
                os.unlink(entry.path)


def gc(project_root: Path, now: datetime | None = None) -> dict:
    """
    Remove the expired inbox items and dropped items of a notebook, under the commit lock (NB-B7, design §7.3, R8).

    gc also runs at the start of every commit, best-effort (see _commit_locked). Returns {"inbox": n, "dropped": m}.

    Raises:
        NotebookError: no readable marker, or a bad inbox_expiry_days.
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; gc needs a notebook")
    lock_fd = acquire_commit_lock(root)
    try:
        return _gc_locked(root, marker, now)
    finally:
        # Closing the descriptor releases the lock. A run under a `run` wrapper holds no descriptor (None).
        if lock_fd is not None:
            os.close(lock_fd)


def inbox_rows(project_root: Path) -> list[dict]:
    """
    The inbox items of a notebook for `ls-files --others`: name, origin (the URI or URL of the item's primary origin,
    '' when it has none) and expires (the date gc removes it, YYYY-MM-DD). Sorted by name. Only reads.
    """
    root = Path(os.path.abspath(project_root))
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; the inbox needs a notebook")
    days = _inbox_expiry_days(marker)
    rows = []
    for name in inbox_item_names(root):
        item = inbox_dir(root) / name
        sidecar = read_sidecar(inbox_sidecar_path(root, name))
        origins = sidecar_origins(sidecar)
        uri = _origin_uri(origins[0]) if origins else None
        since = stamp_or_mtime(sidecar, "captured_at", item)
        rows.append({"name": name, "origin": uri or "", "expires": expiry_date(since, days)})
    return rows


# ---------------------------------------------------------------------------
# The project view: where, and the status of the notebook's files (C.8)
# ---------------------------------------------------------------------------

def where(cwd: Path) -> dict | None:
    """
    Return the notebook at or above `cwd` as {'name', 'path', 'registry'}, or None when `cwd` is not inside a notebook.

    The registry is the notebook's index registry (`.ragnart/index.json`, the registry its index belongs to).

    The scope is the notebook's own term `name:<name>` first, then the extra terms of the project.toml `scope` key
    (D83), in the order written and without repeats: the terms the notebook's strict ask searches with.

    Raises NotebookError when a notebook is found but its marker cannot be read or is not valid, since then the
    notebook's name is unknown, or when its index is missing, unreadable, or not of the format this RAGNART reads.
    Raises ScopeError (a NotebookError) when the `scope` key is not a term or a list of terms.
    """
    root = find_project_root(Path(cwd))
    if root is None:
        return None
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{_marker_path(root)} is not a valid project marker")
    try:
        index = read_index(root)
    except (OSError, ValueError) as exc:
        raise NotebookError(
            f"{index_path(root)} is missing or unreadable ({exc}); the notebook's index is needed to name its registry"
        ) from exc
    return {
        "name": marker["name"],
        "path": str(root),
        "registry": index["registry"],
        "scope": scope_terms(marker["name"], marker.get("scope")),
    }


def scope_terms(name: str, scope: object) -> list[str]:
    """
    The scope terms of a notebook's strict ask (D83): `name:<name>`, then the terms of the project.toml `scope` key.

    The key is a string (one term) or a list of strings (several terms), read as parse_project_toml returns it. None
    (absent) and an empty string or list add no term. Empty strings inside a list are skipped, and a term that repeats
    is listed once. Any other type refuses with ScopeError, which names the value it found.
    """
    if scope is None:
        extra: list = []
    elif isinstance(scope, str):
        extra = [scope]
    elif isinstance(scope, list) and all(isinstance(term, str) for term in scope):
        extra = list(scope)
    else:
        raise ScopeError(
            f"project.toml's scope key must be a scope term or a list of scope terms (found {scope!r})"
        )
    terms = [f"name:{name}"]
    for term in extra:
        if term.strip() and term not in terms:
            terms.append(term)
    return terms


def _counts_as_registry_item(item: dict) -> bool:
    """
    True when an index item is one the registry's item_count includes (fsck check 6).

    An indexed item counts unless its chunk_count is 0: an empty completion has no points, so the registry's facet
    leaves it out. A missing or None chunk_count (an index written before LF-17, or a registry that reports none) counts.
    """
    return item.get("outcome") == "indexed" and item.get("chunk_count") != 0


def _is_empty_item(item: dict) -> bool:
    """True for an indexed item whose registry completion had no chunks (LF-17): no text was extracted."""
    return item.get("outcome") == "indexed" and item.get("chunk_count") == 0


def _status_row(label: str | None, rel: str, outcome: str, reason: str | None) -> dict:
    """One row of the project view, in the same shape as an add or commit row."""
    return {"path": rel, "label": label, "outcome": outcome, "reason": reason}


def _orphan_provenance_detail(root: Path, index: dict) -> list[dict]:
    """
    The provenance files that no longer describe a copy, each with the hint that says how to deal with it (C5).

    An entry is an orphan (design §4.5, the provenance row: an entry whose file is gone is reported and ignored) when
    no index item has its label, and either its file is not on disk, or an index item with another label holds its path
    (the file was removed and added again under a new label, so the old entry names a file the index now records under a
    different label). A file on disk with no index item at all, such as a copy of an add with --no-commit awaiting its
    first commit, is not reported.

    Each orphan is returned as {"label", "hint"}. The hint is "re-add from <uri> to restore" when its primary origin has
    a URI or URL (the URI as stored, not normalised: an add of that origin restores the label, _orphan_restorable), else
    "the provenance entry can be removed by hand". Nothing is deleted or changed. A file that cannot be read, or is not
    of the current format, is skipped. Sorted by kind and then by number, so Resource-2 comes before Resource-10.
    """
    held = {item["label"] for item in index["items"]}
    indexed_paths = {item["path"] for item in index["items"]}
    folder = Path(root) / RAGNART_DIRNAME / PROVENANCE_DIRNAME
    orphans: list[dict] = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        label = path.stem
        if label in held:
            continue
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("format") != PROJECT_FORMAT_VERSION:
            continue
        rel = data.get("path")
        if not isinstance(rel, str):
            continue
        if os.path.lexists(root / rel) and rel not in indexed_paths:
            continue
        origins = _read_origins(data)
        uri = _origin_uri(origins[0]) if origins else None
        hint = (
            f"re-add from {uri} to restore" if uri is not None
            else "the provenance entry can be removed by hand"
        )
        orphans.append({"label": label, "hint": hint})
    return sorted(orphans, key=lambda entry: (entry["label"].rpartition("-")[0], _label_number(entry["label"])))


def _orphan_provenance(root: Path, index: dict) -> list[str]:
    """The labels of the orphan provenance files, see _orphan_provenance_detail (the same entries, without hints)."""
    return [entry["label"] for entry in _orphan_provenance_detail(root, index)]


def project_status(project_root: Path) -> dict:
    """
    Describe every file of the notebook's content folders, from the index and the folders on disk. Only reads.

    Each file on disk gets its index item's label, outcome and reason. A file on disk with no index item is 'not
    indexed (not committed)', which includes a file placed by hand. An index item whose file is gone is 'removed,
    pending commit': the next commit deletes its registry item. A file under drafts/ is 'not indexed (draft)' (D69).
    Rows are sorted by path.

    The listing is the one commit uses (_list_content_files): a file is listed unless a `.ragignore` inside a content
    folder excludes it (design D35, D81). An indexed file that a new `.ragignore` line excludes is therefore 'removed,
    pending commit' until the next commit deletes its registry item.

    Returns:
        A dict with name, path, files (the rows), errors (a managed folder that is missing or unreadable, or an
        unreadable rules file or sub-folder under drafts/, so files may be missing from the rows), orphan_provenance (the labels of provenance files with no index item and no
        file, see _orphan_provenance; they are reported, never deleted) and inbox (the number of inbox items).

    Raises:
        NotebookError: no readable marker, or an index of another format.
    """
    root = Path(os.path.abspath(project_root))
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; the project view needs a notebook")
    index = read_index(root)
    items_by_path = {item["path"]: item for item in index["items"]}
    files, errors = _list_content_files(root)
    orphan_detail = _orphan_provenance_detail(root, index)
    orphans = [entry["label"] for entry in orphan_detail]

    rows: list[dict] = []
    for rel in files:
        item = items_by_path.get(rel)
        if item is None:
            rows.append(_status_row(None, rel, "not indexed (not committed)", None))
        else:
            if item.get("fetch_state"):
                # D100: a failed origin fetch shows as the outcome 'missing' or 'stale', with its reason.
                row = _status_row(item["label"], rel, item["fetch_state"], item.get("fetch_reason"))
            else:
                row = _status_row(item["label"], rel, item.get("outcome"), item.get("reason"))
            if _is_empty_item(item):
                row["empty"] = True
            rows.append(row)
    for item in index["items"]:
        if item["path"] not in files:
            rows.append(_status_row(item["label"], item["path"], "removed, pending commit", None))
    # drafts/ is never indexed (D69): its files are listed so the operator sees them, and no commit ever submits them.
    for rel in _list_draft_files(root, errors):
        rows.append(_status_row(None, rel, "not indexed (draft)", None))
    rows.sort(key=lambda row: row["path"])
    return {
        "name": marker["name"], "path": str(root), "files": rows, "errors": errors, "orphan_provenance": orphans,
        "orphan_provenance_detail": orphan_detail, "inbox": len(inbox_item_names(root)),
    }


# ---------------------------------------------------------------------------
# The collateral view: `ragnart collateral show`
# ---------------------------------------------------------------------------

def _label_number(label: str) -> int:
    """The number of a label ('Resource-24' gives 24), so labels sort as 2, 10, 24 and not as text."""
    _kind, _sep, number = label.rpartition("-")
    return int(number) if number.isdigit() else 0


def _result_row_sort_key(row: dict) -> tuple:
    """
    The order of a commit's result rows: labelled rows first, by LABEL_KINDS order (Resource before Collateral) and then
    by label number; unlabelled rows last, by path. Every row of a kind is printed together, in label order.
    """
    label = row.get("label")
    if not label:
        return (1, 0, 0, row["path"])
    kind = label.rpartition("-")[0]
    kind_rank = LABEL_KINDS.index(kind) if kind in LABEL_KINDS else len(LABEL_KINDS)
    return (0, kind_rank, _label_number(label), row["path"])


def _coverage_labels(content: str) -> set[str]:
    """
    The labels named by the text after 'Coverage:' (D69(c)): each item a label, or a range of two labels of one kind.

    An item that is not a label or a range, or a range that is not of one kind with the lower label first, names
    nothing here; the format check reports it.
    """
    labels: set[str] = set()
    for part in content.split(","):
        match = _COVERAGE_ITEM_RE.match(part.strip())
        if match is None:
            continue
        first, last = match.group("first"), match.group("last")
        if last is None:
            labels.add(first)
            continue
        kind = first.split("-")[0]
        if last.split("-")[0] != kind or _label_number(first) > _label_number(last):
            continue
        labels.update(f"{kind}-{number}" for number in range(_label_number(first), _label_number(last) + 1))
    return labels


def _cited_labels(text: str) -> frozenset[str]:
    """
    The resource and collateral labels a collateral text cites (D79).

    A label is cited when it is a link, [Resource-N](<target>), outside the YAML front matter, or when the file's one
    Coverage line names it, alone or in a range (Resource-1–Resource-12). A bare label is not cited: the format check
    makes it a finding, so the collateral does not reach a commit with it.
    """
    lines = text.splitlines()
    cited: set[str] = set()
    coverage_seen = False
    for line in lines[_front_matter_end(lines):]:
        for _, _, label, is_bare, link in _label_tokens(line):
            if not is_bare and link is not None:
                cited.add(label)
        coverage = _COVERAGE_RE.match(line)
        if coverage is not None and not coverage_seen:
            coverage_seen = True
            cited.update(_coverage_labels(coverage.group(1)))
    return frozenset(cited)


def change_origin(
    project_root: Path,
    label: str,
    *,
    add: str | None = None,
    remove: str | None = None,
    primary: str | None = None,
    add_as_primary: bool = False,
    title: str | None = None,
    accessed_at: str | None = None,
    parent: str | None = None,
    update: str | None = None,
    allowed_schemes: frozenset[str] = frozenset(),
) -> dict:
    """
    Add, remove or promote one origin of the copy `label` in its provenance file (the origin verb, D97), under the
    commit lock. Nothing is copied and no commit runs: only the provenance file changes.

    Exactly one of `add` (a URI to record as an external origin), `remove` (the URI of a recorded origin to drop),
    `primary` (the URI of a recorded origin to move to the front) and `update` (the URI of a recorded external origin
    whose fields change) is given. `add_as_primary` with `add` puts the added origin first. `title`, `parent` and
    `accessed_at` go with `add` or `update`; accessed_at defaults to now on an add. `update` needs at least one of the
    three fields and changes only those fields: its URI and every other origin stay (outcome "origin updated"). An
    update works on an orphan provenance entry too. `parent` is checked as an add's --parent is. `add` is checked as an
    --origin is (_check_external_origin, against `allowed_schemes`). A copy with no file and no index item (an orphan
    provenance entry) can be changed; it is not restored. A resource that records no origin (no provenance file, or one
    with no origins) takes its first origin with `add` (_no_origin_yet). The last origin of a copy is never removed.

    Returns {"label", "outcome", "uri", "origins", "primary"}: outcome is "origin added", "origin removed", "now the
    primary origin" or "origin updated"; origins lists the URIs of every origin with one, primary first.

    Raises:
        NotebookError: a refusal, with nothing changed: a usage error, no provenance, an unreadable provenance file, an
            add whose URI is malformed or not allowed or already recorded, a URI that is not an origin of the copy, or
            the removal of the last origin.
    """
    given = [value for value in (add, remove, primary, update) if value is not None]
    if len(given) != 1:
        raise NotebookError("give exactly one of add, remove, primary or update: one origin change at a time")
    if add_as_primary and add is None:
        raise NotebookError("add_as_primary goes only with add")
    fields = [value for value in (title, accessed_at, parent) if value is not None]
    if fields and add is None and update is None:
        raise NotebookError("title, parent and accessed_at go only with add or update")
    if update is not None and not fields:
        raise NotebookError("update needs a field to set: title, parent or accessed_at")
    _check_parent_uri(parent)
    root = Path(os.path.abspath(project_root))
    if _read_marker_or_none(root) is None:
        raise NotebookError(f"{_marker_path(root)} is not a valid project marker")
    lock_fd = acquire_commit_lock(root)
    try:
        return _change_origin_locked(
            root, label, add, remove, primary, add_as_primary, title, accessed_at, parent, update, allowed_schemes,
        )
    finally:
        if lock_fd is not None:
            os.close(lock_fd)


def _origin_position(origins: list, uri: str, label: str) -> int:
    """
    The position in `origins` of the origin whose URI is `uri` (compared as identity does); a refusal when none is.

    A path origin has no URI of its own, so it is matched by the file URI that ls-files --links prints for it
    (_origin_location), which is how an operator names it to remove it or make it primary (LF-16).
    """
    identity = ("uri", _normalised_uri_for_match(uri))
    for position, held in enumerate(origins):
        if _origin_identity(held) == identity:
            return position
        if held.get("kind") == "path" and _origin_location(held) == uri:
            return position
    raise NotebookError(f"{uri} is not an origin of {label}; nothing was changed")


def _no_origin_yet(root: Path, label: str) -> tuple[str, str] | None:
    """
    (path, added_at) when the resource `label` records no origin yet, else None (LF-16).

    The resource is an index item under resources/ whose provenance file is missing, or is of this format and holds no
    origin. The path and added_at are the file's own when it is there, else the item's path and the time now. None for
    any other label, and for a provenance file that cannot be read: the caller then refuses as it does for any
    unreadable file, and nothing is written.
    """
    item = _item_for_label(read_index(root), label)
    if item is None or not _in_folder(item, "resources"):
        return None
    path = provenance_path(root, label)
    if not path.exists():
        return item["path"], _utc_now()
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if isinstance(data, dict) and data.get("format") == PROJECT_FORMAT_VERSION and not _read_origins(data):
        return data.get("path", item["path"]), data.get("added_at", _utc_now())
    return None


def _change_origin_locked(
    root: Path,
    label: str,
    add: str | None,
    remove: str | None,
    primary: str | None,
    add_as_primary: bool,
    title: str | None,
    accessed_at: str | None,
    parent: str | None,
    update: str | None,
    allowed_schemes: frozenset[str],
) -> dict:
    """
    change_origin under the commit lock: read the provenance, change the origin list, write it back atomically.

    A resource with no origin recorded (no provenance file, or one with no origins) takes its first origin with `add`
    (LF-16): the file is written in the add format, with the resource's recorded path and added_at when the file is
    there, else its index path and the time now (_no_origin_yet).
    """
    first = _no_origin_yet(root, label) if add is not None else None
    if first is None:
        data = _read_provenance_or_none(root, label)
        if data is None:
            raise NotebookError(f"{label} has no provenance file: there is no origin to change")
        origins = list(_read_origins(data))
    else:
        origins = []
    if add is not None:
        _check_external_origin(add, None, allowed_schemes)
        new = external_origin(add, parent, title, accessed_at if accessed_at is not None else _utc_now())
        identity = _origin_identity(new)
        if any(_origin_identity(held) == identity for held in origins):
            raise NotebookError(f"{add} is already an origin of {label}; nothing was changed")
        if add_as_primary:
            origins.insert(0, new)
        else:
            origins.append(new)
        uri, outcome = add, "origin added"
    elif remove is not None:
        position = _origin_position(origins, remove, label)
        if len(origins) == 1:
            raise NotebookError(f"{remove} is the last origin of {label}; an origin is removed only when another remains")
        del origins[position]
        uri, outcome = remove, "origin removed"
    elif primary is not None:
        position = _origin_position(origins, primary, label)
        origins.insert(0, origins.pop(position))
        uri, outcome = primary, "now the primary origin"
    if update is not None:
        position = _origin_position(origins, update, label)
        held = origins[position]
        if held.get("kind") != "external":
            raise NotebookError(f"{update} of {label} is not an external origin: only its title, parent and accessed_at change")
        changed = dict(held)
        if title is not None:
            changed["title"] = title
        if parent is not None:
            changed["parent"] = parent
        if accessed_at is not None:
            changed["accessed_at"] = accessed_at
        origins[position] = changed
        uri, outcome = update, "origin updated"
    if first is not None:
        path, added_at = first
        write_provenance(root, label, path, origins[0], added_at, overwrite=True)
    else:
        data["origins"] = origins
        data["origin"] = origins[0]
        _write_json_atomic(provenance_path(root, label), data)
    return {
        "label": label,
        "outcome": outcome,
        "uri": uri,
        "origins": [held for held in (_origin_uri(origin) for origin in origins) if held],
        "primary": _origin_uri(origins[0]),
    }


def _rewrite_origin(root: Path, label: str, old_uri: str, new_uri: str, *, write: bool = True) -> str:
    """Replace the one external origin `old_uri` of the copy `label` by `new_uri` (see _rewrite_origins)."""
    return _rewrite_origins(root, label, [old_uri], new_uri, write=write)[0]


def _rewrite_origins(
    root: Path, label: str, old_uris: list[str], new_uri: str, *, write: bool = True,
) -> tuple[str, list[str]]:
    """
    Replace the external origins `old_uris` of the copy `label` by `new_uri` in its provenance file (LF-8, the migration).

    Only the external origins whose URI is one of `old_uris` (compared as identity does) change: their titles and times
    stay, and the first of them keeps its position. Several old forms of one item may share one new URI (LF-14): when
    the copy holds more than one of them, the first (in its origin order) is rewritten and the others are removed, so
    no duplicate origin is created. Nothing is added, and the copy's file and index are not read or written, so a copy
    with no file and no index item (an orphan provenance entry) is rewritten in place and not restored. The caller holds
    the notebook's commit lock (ragnart/migrate_origins.py takes it once per notebook).

    Returns (outcome, held): the outcome is "changed" (rewritten, or would be when `write` is False: a dry run), "merged"
    (as changed, and the other old origins of the copy are removed), "not_found" (no provenance file, or no external
    origin with one of the URIs), or "collision" (`new_uri` is already an origin of the copy that no old URI matches, so
    nothing is merged). `held` lists, in the copy's origin order, the old URIs of `old_uris` the copy actually holds, as
    stored; it is empty for "not_found".

    Raises:
        NotebookError: the provenance file cannot be read, or `new_uri` is not a <connector>+<url> origin URI; nothing
            is changed.
    """
    match = URI_PATTERN.fullmatch(new_uri)
    if match is None or split_connector_scheme(match.group("scheme")) is None:
        raise NotebookError(f"the new origin {new_uri} is not a <connector>+<url> URI; nothing was changed")
    problem = composite_uri_problem(new_uri)
    if problem is not None:
        raise NotebookError(f"the new origin {new_uri} {problem}; nothing was changed")
    data = _read_provenance_or_none(root, label)
    if data is None:
        return "not_found", []
    origins = list(_read_origins(data))
    old_identities = {("uri", _normalised_uri_for_match(old)) for old in old_uris}
    positions = [
        index for index, origin in enumerate(origins)
        if origin.get("kind") == "external" and _origin_identity(origin) in old_identities
    ]
    if not positions:
        return "not_found", []
    held = [origins[index]["uri"] for index in positions]
    new_identity = ("uri", _normalised_uri_for_match(new_uri))
    if any(_origin_identity(origin) == new_identity for origin in origins):
        return "collision", held
    outcome = "merged" if len(positions) > 1 else "changed"
    if not write:
        return outcome, held
    first, others = positions[0], positions[1:]
    origins[first] = {**origins[first], "uri": new_uri}
    for index in reversed(others):
        del origins[index]
    data["origins"] = origins
    data["origin"] = origins[0]
    _write_json_atomic(provenance_path(root, label), data)
    return outcome, held


def _provenance_data_or_none(project_root: Path, label: str) -> dict | None:
    """
    The provenance data of the copy `label` when its file is readable provenance of this RAGNART's format, else None.

    Read-only and never raises: a missing, unreadable, malformed or other-format file gives None. Used by the views
    (_item_origin, ls_links) and by fsck, which report such a file rather than stop.
    """
    try:
        with open(provenance_path(project_root, label), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("format") != PROJECT_FORMAT_VERSION:
        return None
    return data


def _item_origin(project_root: Path, label: str) -> dict | None:
    """
    The origin of a copy, from its provenance file: {"uri", "title", "at"}, or None.

    A page origin gives its URL as uri, title None, and its fetched_at as at. An external origin gives its URI, its
    title (None when the system gives none), and its accessed_at as at. None for a draft, a path, an item, a file
    that is missing or unreadable, a file not of the provenance format this RAGNART writes (PROJECT_FORMAT_VERSION),
    or an origin of another kind. A missing origin leaves the line without one; it never stops the view.
    """
    data = _provenance_data_or_none(project_root, label)
    if data is None:
        return None
    origins = _read_origins(data)
    if not origins:
        return None
    origin = origins[0]
    if origin.get("kind") == "page":
        uri, title, at = origin.get("url"), None, origin.get("fetched_at")
    elif origin.get("kind") == "external":
        uri, title, at = origin.get("uri"), origin.get("title"), origin.get("accessed_at")
    else:
        return None
    if not isinstance(uri, str) or not uri:
        return None
    return {
        "uri": uri,
        "title": title if isinstance(title, str) and title else None,
        "at": at if isinstance(at, str) and at else None,
    }


def _in_folder(item: dict, folder: str) -> bool:
    """True when the index item's path is under `folder`/ of the notebook."""
    return str(item.get("path", "")).startswith(folder + "/")


def _choose_collateral(items: list[dict], choice: str | None) -> list[dict]:
    """
    Pick the collateral items to show: all of them, in label order, or the one `choice` names by label or by path.

    Raises:
        NotebookError: the notebook has no collateral, or `choice` names none of its items.
    """
    if not items:
        raise NotebookError(
            "this notebook has no committed collateral: promote a draft (`ragnart promote drafts/<file>`), or add "
            "collateral yourself and run `ragnart commit`"
        )
    if choice is None:
        return list(items)
    wanted = choice.strip()
    path_form = Path(wanted).as_posix()
    if path_form.startswith("./"):
        path_form = path_form[2:]
    for item in items:
        if item["label"] == wanted or item["path"] == path_form:
            return [item]
    known = ", ".join(i["label"] for i in items)
    raise NotebookError(f"{choice!r} is not a collateral item of this notebook (its collateral: {known})")


def _collateral_view(root: Path, item: dict) -> dict:
    """
    One collateral item as shown: its label, path, committed state and text.

    Raises:
        NotebookError: the collateral file cannot be read.
    """
    path = root / item["path"]
    markdown = _is_markdown(item["path"])
    try:
        _size, digest = hash_file(str(path))
        # A non-Markdown file's bytes are never decoded as text (Decision E): its text is None, not a replaced decode.
        text = path.read_text(encoding="utf-8", errors="replace") if markdown else None
    except OSError as exc:
        raise NotebookError(
            f"{item['label']} ({item['path']}) cannot be read ({exc}); `ragnart status` shows the notebook's files"
        ) from exc
    committed = digest == item.get("content_hash") and item.get("outcome") == "indexed"
    return {"label": item["label"], "path": item["path"], "committed": committed, "text": text}


def _changed_resources(index: dict, resources: list[dict], validated_at: str, cited: frozenset[str]) -> list[dict]:
    """
    The resources cited in `cited` that changed after `validated_at`, as [{'label', 'removed'}] by label number.

    A resource is listed when its updated_at is later (an add or a content change), and a removal when its
    resources_removed entry is later. A removed resource has no index item, so it is listed with removed True. A
    resource the collateral does not cite is never listed (D79): adding or changing it does not make the item stale.
    """
    cutoff = _parse_time(validated_at)
    changed = [
        {"label": res["label"], "removed": False}
        for res in resources
        if res["label"] in cited and res.get("updated_at") and _parse_time(res["updated_at"]) > cutoff
    ]
    changed += [
        {"label": entry["label"], "removed": True}
        for entry in index.get("resources_removed", [])
        if entry["label"] in cited and _parse_time(entry["removed_at"]) > cutoff
    ]
    return sorted(changed, key=lambda change: _label_number(change["label"]))


def _item_freshness(index: dict, resources: list[dict], item: dict, cited: frozenset[str]) -> dict:
    """
    The freshness of one collateral item (D67, narrowed by D79): {'stale', 'validated_at', 'changed'}.

    The item is stale when a resource it cites (`cited`, its _cited_labels) changed or was removed after the item's own
    validated_at. Resources it does not cite never make it stale. With no validated_at at all, the item is stale and
    has no changed list (defensive; a format-2 index always has updated_at). The changed list names the cited resources
    that changed, and is filled only when the item is stale.
    """
    validated_at = _item_validated_at(item)
    if validated_at is None:
        return {"stale": True, "validated_at": None, "changed": []}
    changed = _changed_resources(index, resources, validated_at, cited)
    return {"stale": bool(changed), "validated_at": validated_at, "changed": changed}


def collateral_show(project_root: Path, choice: str | None = None) -> dict:
    """
    Describe the collateral for `ragnart collateral show`: each item's text and whether it is committed, and its
    staleness. Only reads; needs no configuration and no registry.

    The strict search answers specific questions, but an overview question ("give me a summary") scores below
    min_relevance even on the right passages. The collateral is the notebook's consolidated summary, so `/ragnart ask`
    reads it directly for those. The state it is read in is reported, so an answer never passes off an edited or
    out-of-date summary as the committed one:

    - committed (per item): the file's current hash (hash_file, as commit uses) equals the index item's content_hash
      and the item's outcome is 'indexed'. Otherwise uncommitted.
    - stale (per item, D67, narrowed by D79): a resource the item cites (_cited_labels) was changed or removed since the
      item was last validated. The changed cited resources are named on the item. A resource the item does not cite
      never makes it stale, and no coverage of the notebook's resources is computed.

    Collateral items are the index items under collateral/ (format 2). A file placed there and never committed has no
    item and is not shown.

    Args:
        project_root: The notebook folder.
        choice: A collateral label ('Collateral-1') or a path relative to the notebook ('collateral/x.md'). None shows
            every collateral item.

    Returns:
        A dict with registry, name, items: a list of {'label', 'path', 'committed' (bool), 'text', 'stale' (bool),
        'stale_since' (the item's validated_at, or None), 'changed' ([{'label', 'removed'}])} in label order.

    Raises:
        NotebookError: no readable marker or index, no collateral, an unknown choice, or a collateral file is gone.
    """
    root = Path(os.path.abspath(project_root))
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{_marker_path(root)} is not a valid project marker")
    try:
        index = read_index(root)
    except (OSError, ValueError) as exc:
        raise NotebookError(f"{index_path(root)} is missing or unreadable ({exc})") from exc

    items = index.get("items", [])
    collateral = sorted((i for i in items if _in_folder(i, "collateral")), key=lambda i: _label_number(i["label"]))
    resources = sorted((i for i in items if _in_folder(i, "resources")), key=lambda i: _label_number(i["label"]))
    views = []
    for item in _choose_collateral(collateral, choice):
        view = _collateral_view(root, item)
        if view["text"] is None:
            # Not Markdown: no cited labels are tracked, so staleness is NOT_TRACKED (Decision E).
            freshness = {"stale": NOT_TRACKED, "validated_at": _item_validated_at(item), "changed": []}
        else:
            freshness = _item_freshness(index, resources, item, _cited_labels(view["text"]))
        view["stale"] = freshness["stale"]
        view["stale_since"] = freshness["validated_at"]
        view["changed"] = freshness["changed"]
        views.append(view)

    return {"registry": index.get("registry"), "name": marker["name"], "items": views}


def collateral_confirm(project_root: Path, choice: str) -> dict:
    """
    Confirm one collateral item fresh, for `ragnart collateral confirm` (D67): reset its validated_at to now.

    This is the operator's answer that the item still holds after the resources changed. It is refused unless the file
    is committed with its current content (the outcome is 'indexed' and the file's hash equals content_hash): a file
    edited after its commit is confirmed by committing it, not by confirming it. It takes the commit lock, as commit
    does, so it never writes the index beside a commit; it never touches the registry or the configuration.

    Args:
        project_root: The notebook folder.
        choice: A collateral label ('Collateral-1') or a path relative to the notebook ('collateral/x.md').

    Returns:
        A dict with label, path, changed (the cited resources that changed since the item was validated, as
        _changed_resources gives it, or [] when it was never validated) and old_validated_at (the validated_at before
        this call, or None).

    Raises:
        NotebookError: no readable marker or index, no collateral, an unknown choice, the file cannot be read, or the
            file is not committed with its current content.
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{_marker_path(root)} is not a valid project marker")

    lock_fd = acquire_commit_lock(root)
    try:
        try:
            index = read_index(root)
        except (OSError, ValueError) as exc:
            raise NotebookError(f"{index_path(root)} is missing or unreadable ({exc})") from exc
        items = index.get("items", [])
        collateral = sorted((i for i in items if _in_folder(i, "collateral")), key=lambda i: _label_number(i["label"]))
        [item] = _choose_collateral(collateral, choice)
        if not _is_markdown(item["path"]):
            raise NotebookError(
                f"{item['label']} ({item['path']}) is not Markdown: staleness is not tracked for this file; "
                "nothing to confirm"
            )
        resources = sorted((i for i in items if _in_folder(i, "resources")), key=lambda i: _label_number(i["label"]))

        try:
            _size, digest = hash_file(str(root / item["path"]))
            text = (root / item["path"]).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise NotebookError(
                f"{item['label']} ({item['path']}) cannot be read ({exc}); `ragnart status` shows the notebook's files"
            ) from exc
        if item.get("outcome") != "indexed" or digest != item.get("content_hash"):
            raise NotebookError(f"{item['label']} ({item['path']}) is not committed with this content; commit it instead")

        old_validated_at = _item_validated_at(item)
        changed = (
            _changed_resources(index, resources, old_validated_at, _cited_labels(text))
            if old_validated_at is not None else []
        )
        item["validated_at"] = _utc_now()
        _prune_resources_removed(index)
        write_index(root, index)
    finally:
        # Closing the descriptor releases the lock. A run under a `run` wrapper holds no descriptor (None).
        if lock_fd is not None:
            os.close(lock_fd)
    return {"label": item["label"], "path": item["path"], "changed": changed, "old_validated_at": old_validated_at}


# ---------------------------------------------------------------------------
# Collateral format (D69): every label in a collateral file is a link
# ---------------------------------------------------------------------------
#
# A collateral file may name a resource or another collateral item only as a Markdown link, [Resource-N](<target>),
# whose target is the resource's file (`../resources/<file>`), whatever its origin (D78), and for a collateral item the
# file beside it. The exemptions are the YAML front matter and one `Coverage:` line per file, which
# lists the labels the file covers as comma-separated labels or ranges (Resource-1–Resource-12). Everything else,
# fenced code included, is checked. The checker is pure: it gets the text and the targets, and reads no file.

_LABEL = r"(?:Resource|Collateral)-\d+"

# A label in a line: a whole word, either bracketed, optionally with a registry prefix in the
# link text ([home/Resource-3]), or bare. A bracketed label may be followed by its link target, read by _link_target.
_LABEL_TOKEN_RE = re.compile(
    rf"\[(?:[A-Za-z0-9_.\-]+/)?(?P<bracket>{_LABEL})\]"
    rf"|(?<![A-Za-z0-9_])(?P<bare>{_LABEL})(?![A-Za-z0-9_])"
)

# The ASCII punctuation a backslash may escape in a link destination (CommonMark).
_ESCAPABLE = frozenset(string.punctuation)
_BACKSLASH_ESCAPE_RE = re.compile(r"\\([!-/:-@\[-`{-~])")


def _link_target(text: str, start: int) -> tuple[str, int] | None:
    """
    The target of the link whose '(' is at text[start]: (the target as the link means it, the index after its ')'),
    or None when the parentheses hold no well-formed target.

    Read as CommonMark reads a destination. The angle form, (<…>), runs to the first '>' that is not escaped, and
    that '>' must be followed by ')'; an unescaped '<' inside it is not a target. The raw form ends at the ')' that
    closes the opening '(', so its parentheses balance. A raw target may contain spaces, which CommonMark does not
    allow: they are accepted so that a draft that already cites such a file still passes. A backslash before ASCII
    punctuation is an escape in the angle form and is taken off the target (the raw form has none).
    """
    if text.startswith("<", start + 1):
        index = start + 2
        while index < len(text):
            char = text[index]
            if char == "\\" and index + 1 < len(text) and text[index + 1] in _ESCAPABLE:
                index += 2
                continue
            if char == "<":
                return None
            if char == ">":
                if not text.startswith(")", index + 1):
                    return None
                return _BACKSLASH_ESCAPE_RE.sub(r"\1", text[start + 2:index]), index + 2
            index += 1
        return None
    depth = 0
    for index in range(start + 1, len(text)):
        char = text[index]
        if char == "(":
            depth += 1
        elif char == ")":
            if depth == 0:
                return text[start + 1:index], index + 1
            depth -= 1
    return None


def _label_tokens(text: str) -> Iterator[tuple[int, int, str, bool, tuple[str, int] | None]]:
    """
    Each label of `text` as (start, end, label, is_bare, link), in order. `link` is _link_target's result for a
    bracketed label followed by '(' (else None), and `end` is the index after the link, or after the label. A label
    inside the target of a link already read is not yielded.
    """
    done = 0
    for token in _LABEL_TOKEN_RE.finditer(text):
        if token.start() < done:
            continue
        is_bare = token.group("bare") is not None
        label = token.group("bare") if is_bare else token.group("bracket")
        link = None if is_bare or not text.startswith("(", token.end()) else _link_target(text, token.end())
        end = link[1] if link is not None else token.end()
        done = end
        yield token.start(), end, label, is_bare, link


def _same_target(target: str, expected: str) -> bool:
    """Whether a link's target names the expected target, which is the resource's path with no percent-encoding."""
    return target == expected or unquote(target) == expected


def _link_fix(label: str, target: str) -> str:
    """
    The link a finding suggests for `label`: the angle form when the target holds a space, '(', ')', '<' or '>', else
    the raw form. In the angle form a backslash escapes '\\', '<' and '>'.
    """
    if any(char in target for char in " ()<>"):
        escaped = re.sub(r"([\\<>])", r"\\\1", target)
        return f"[{label}](<{escaped}>)"
    return f"[{label}]({target})"

# An opening or closing code fence (up to three spaces of indent), with the rest of the line.
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")

# The one Coverage line of a file, and the grammar of its items: one label, or a range of two labels of one kind.
_COVERAGE_RE = re.compile(r"^\s*Coverage:(.*)$")
_COVERAGE_ITEM_RE = re.compile(rf"^(?P<first>{_LABEL})(?:\s*(?:–|--?|\.\.)\s*(?P<last>{_LABEL}))?$")
# The Coverage line in bold (a finding: the line must be plain `Coverage:` text), and a range written with an ellipsis
# (a finding: the fix writes it with an en dash, the one range separator).
_BOLD_COVERAGE_RE = re.compile(r"^\s*\*\*Coverage:\*\*(.*)$")
_COVERAGE_ELLIPSIS_RE = re.compile(rf"^(?P<first>{_LABEL})\s*…\s*(?P<last>{_LABEL})$")


def _finding(line: int, kind: str, text: str, fix: str, why: str = "") -> dict:
    """One finding of the format check: where it is, what is wrong, the exact replacement, and the reason if any."""
    return {"line": line, "kind": kind, "text": text, "fix": fix, "why": why}


def finding_text(finding: dict) -> str:
    """One finding as commit's refusal rows and `collateral check` print it: 'line N: text → fix (why)'."""
    text = f"line {finding['line']}: {finding['text']} → {finding['fix']}"
    return f"{text} ({finding['why']})" if finding["why"] else text


def _missing_label_finding(line: int, kind: str, label: str, shown: str) -> dict:
    """The finding for a label the notebook does not hold ('unknown') or held and since removed ('removed')."""
    if kind == "removed":
        return _finding(line, kind, shown, f"({label} was removed from this notebook; remove it)")
    noun, to_add = ("resource", "resource") if label.startswith("Resource-") else ("collateral", "collateral file")
    return _finding(line, kind, shown, f"(no such {noun} in this notebook; remove it or add the {to_add})")


def _front_matter_end(lines: list[str]) -> int:
    """The index of the first line after the YAML front matter, or 0 when the file has none (or no closing fence)."""
    if not lines or lines[0].strip() != "---":
        return 0
    for index in range(1, len(lines)):
        if lines[index].strip() in ("---", "..."):
            return index + 1
    return 0


def _coverage_findings(line: int, raw: str, content: str, targets: dict[str, str], removed: frozenset[str]) -> list[dict]:
    """The findings of the Coverage line `raw` (its text after 'Coverage:' is `content`): grammar first, then labels."""
    whole = raw.strip()
    if not content.strip():
        return [_finding(line, "bad_coverage", whole, "(list the labels this file covers, e.g. Coverage: Resource-1–Resource-3)")]
    found: list[dict] = []
    for part in content.split(","):
        item = part.strip()
        if not item:
            found.append(_finding(line, "bad_coverage", whole, "(an empty item between commas; remove the extra comma)"))
            continue
        match = _COVERAGE_ITEM_RE.match(item)
        if match is None:
            ellipsis = _COVERAGE_ELLIPSIS_RE.match(item)
            if ellipsis is not None:
                fix = f"{ellipsis.group('first')}–{ellipsis.group('last')}"
                found.append(_finding(
                    line, "bad_coverage", item, fix,
                    "… is not a range separator: write the range with an en dash (–)",
                ))
                continue
            found.append(_finding(line, "bad_coverage", item, "(not a label or a range; write Resource-N, or Resource-A–Resource-B)"))
            continue
        first, last = match.group("first"), match.group("last")
        labels = [first]
        if last is not None:
            if first.split("-")[0] != last.split("-")[0] or _label_number(first) > _label_number(last):
                found.append(_finding(
                    line, "bad_coverage", item,
                    "(a range is two labels of one kind, lower first: Resource-1–Resource-12)",
                ))
                continue
            labels.append(last)
        for label in labels:
            if label not in targets:
                kind = "removed" if label in removed else "unknown"
                found.append(_missing_label_finding(line, kind, label, label))
    return found


def _label_findings(line: int, text: str, targets: dict[str, str], removed: frozenset[str], fenced: bool) -> list[dict]:
    """The findings of one ordinary line: every label in it must be a link to its target (fenced lines included)."""
    found: list[dict] = []
    for start, end, label, is_bare, link in _label_tokens(text):
        whole = text[start:end]
        if label not in targets:
            shown = label if is_bare else whole
            kind = "removed" if label in removed else "unknown"
            found.append(_missing_label_finding(line, kind, label, shown))
            continue
        target = targets[label]
        if is_bare or link is None:
            kind = "bare" if is_bare else "unlinked"
            shown = label if is_bare else f"[{label}]"
            fix = _link_fix(label, target)
            if fenced:
                found.append(_finding(
                    line, kind, f"{shown} inside a code fence", fix,
                    "labels in fences are checked; or list it on the Coverage line",
                ))
            elif is_bare:
                found.append(_finding(line, kind, shown, fix, "bare label: every label is a link"))
            else:
                found.append(_finding(line, kind, shown, fix, "label in brackets has no link target"))
        elif not _same_target(link[0], target):
            found.append(_finding(line, "mismatched_target", whole, _link_fix(label, target), "target does not match provenance"))
    return found


def check_collateral_format(text: str, targets: dict[str, str], removed: frozenset[str] = frozenset()) -> list[dict]:
    """
    Check one collateral file's text and return its findings, in line order (D69). An empty list means it is clean.

    The rules: the YAML front matter is exempt; the one Coverage line is exempt from the link rule but its items are
    checked (a label or a range Resource-A–Resource-B, with – (U+2013), - or .. between the two labels; an unknown or
    removed label is a finding); every other label, inside a fenced code block too, must be a link [Label](<target>)
    whose target is the one in `targets`. A bare label, a bracketed label with no link, a link to another target, a
    label the notebook does not hold and a removed one are each a finding with its exact replacement (the `fix`) and the
    reason (`why`). The Coverage line must be plain text: a line `**Coverage:** …` is one finding whose fix is the plain
    `Coverage:` line, and its labels are not reported again. A range written with an ellipsis (U+2026) is not a range
    separator: a finding whose fix writes it with an en dash. A second Coverage line is a finding.

    Args:
        text: The file's text.
        targets: {label: the target a link to it must name} for every current Resource-N and Collateral-N item (see
            _format_references).
        removed: The resource labels the notebook removed (their label is not reused, so a citation to one is named).

    Returns:
        A list of {"line" (1-based), "kind" (bare, unlinked, mismatched_target, unknown, removed or bad_coverage),
        "text" (the offending text), "fix" (the exact replacement, or an instruction in parentheses), "why"}.
    """
    lines = text.splitlines()
    findings: list[dict] = []
    fence: str | None = None
    coverage_seen = False
    for index in range(_front_matter_end(lines), len(lines)):
        number = index + 1
        line = lines[index]
        opened = _FENCE_RE.match(line)
        if fence is None and opened:
            fence = opened.group(1)
            continue
        if (
            fence is not None and opened is not None and opened.group(1)[0] == fence[0]
            and len(opened.group(1)) >= len(fence) and not opened.group(2).strip()
        ):
            fence = None
            continue
        if fence is None:
            bold = _BOLD_COVERAGE_RE.match(line)
            if bold is not None:
                # The line is checked as a whole: its labels are not also reported as bare labels. The fix is the plain line.
                rest = bold.group(1).strip()
                fix = f"Coverage: {rest}" if rest else "Coverage:"
                findings.append(_finding(number, "bad_coverage", line.strip(), fix, "use a plain `Coverage:` line"))
                continue
            coverage = _COVERAGE_RE.match(line)
            if coverage is not None:
                if coverage_seen:
                    findings.append(_finding(
                        number, "bad_coverage", line.strip(),
                        "(one Coverage line per file: move these labels onto the first one)",
                    ))
                else:
                    findings.extend(_coverage_findings(number, line, coverage.group(1), targets, removed))
                coverage_seen = True
                continue
        findings.extend(_label_findings(number, line, targets, removed, fenced=fence is not None))
    return findings


def _format_references(index: dict, root: Path) -> tuple[dict[str, str], frozenset[str]]:
    """
    The targets the format check holds each label to, and the removed resource labels (D69).

    A resource's target is always its local file, '../' + its path (a file beside collateral/ holds a link to
    resources/ by that relative path), whatever its origin (D78): the page URL or external URI is written after the
    link, not used as the target. A collateral item's target is its file relative to collateral/. A label in the
    removed set has no target and is named as removed.
    """
    targets: dict[str, str] = {}
    for item in index.get("items", []):
        if _in_folder(item, "resources"):
            targets[item["label"]] = f"../{item['path']}"
        elif _in_folder(item, "collateral"):
            targets[item["label"]] = posixpath.relpath(item["path"], "collateral")
    removed = frozenset(entry["label"] for entry in index.get("resources_removed", [])) - frozenset(targets)
    return targets, removed


def _format_gate(candidates: list[_Candidate], root: Path, index: dict, result: dict) -> list[_Candidate]:
    """
    Format-check each collateral candidate of this commit and return the candidates that may be submitted (D69).

    A candidate with findings is recorded in result["format_refused"] with its label (None when the index has no item
    for it yet, so it gets none now) and is not submitted. Only candidates are checked: unchanged indexed collateral is
    not. A candidate that cannot be read is listed as skipped, as a file changed while it was read is.
    """
    if not any(cand.rel.startswith("collateral/") for cand in candidates):
        return candidates
    targets, removed = _format_references(index, root)
    proceed: list[_Candidate] = []
    for cand in candidates:
        if not _is_collateral_markdown(cand.rel):
            # Decision E: the format check is Markdown-only. Any other collateral file is submitted as it is.
            proceed.append(cand)
            continue
        try:
            text = cand.path.read_bytes().decode("utf-8", errors="replace")
        except OSError:
            result["skipped"].append(cand.rel)
            continue
        findings = check_collateral_format(text, targets, removed)
        if findings:
            label = cand.item["label"] if cand.item is not None else None
            result["format_refused"].append({"path": cand.rel, "label": label, "findings": findings})
        else:
            proceed.append(cand)
    return proceed


def _collateral_files_on_disk(root: Path) -> list[str]:
    """
    The relative paths of every file under collateral/ on disk, indexed or not, sorted.

    The walk is the content folders' walk (_walk_matched): an in-progress copy (TEMP_PREFIX), a `.ragignore` file and a
    file or folder the built-in transient-file patterns match are not returned. An unreadable rules file keeps what it
    would have excluded, and its error is not reported here (the commit reports it).
    """
    top = root / "collateral"
    if not top.is_dir():
        return []
    found = [path.relative_to(root).as_posix() for path in _walk_matched(top, [])]
    return sorted(found)


def _collateral_file_for(root: Path, label_of: dict[str, str], choice: str) -> str:
    """
    The collateral file a `collateral check` argument names: a collateral label first, then a path under collateral/
    that is a file on disk (an un-indexed file has no label, so it is named by its path).

    Raises:
        NotebookError: the argument is neither.
    """
    wanted = choice.strip()
    for path, label in label_of.items():
        if label == wanted:
            return path
    path_form = posixpath.normpath(Path(wanted).as_posix())
    if path_form.startswith("collateral/") and (root / path_form).is_file():
        return path_form
    raise NotebookError(f"{choice!r} is not a collateral label or a file under collateral/ of this notebook")


def collateral_check(project_root: Path, choice: str | None = None) -> dict:
    """
    Check the collateral's links for `ragnart collateral check` (D69). Read-only; needs no configuration and no registry.

    With no choice every file on disk under collateral/ is checked, indexed or not, so a new file can be checked before
    its first commit. A choice is a collateral label (Collateral-1) or a path under collateral/; it is refused when it is
    neither. Each file is checked against the targets of the notebook's current items (see check_collateral_format).

    Args:
        project_root: The notebook folder.
        choice: None for every file, or one collateral label or path.

    Returns:
        {"files": [{"path", "label" (None for a file with no index item), "findings" (a list, empty when clean)}]} in
        path order.

    Raises:
        NotebookError: no readable marker or index, the choice names no collateral file, or a file cannot be read.
    """
    root = Path(os.path.abspath(project_root))
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{_marker_path(root)} is not a valid project marker")
    try:
        index = read_index(root)
    except (OSError, ValueError) as exc:
        raise NotebookError(f"{index_path(root)} is missing or unreadable ({exc})") from exc

    label_of = {i["path"]: i["label"] for i in index.get("items", []) if _in_folder(i, "collateral")}
    targets, removed = _format_references(index, root)
    if choice is None:
        paths = _collateral_files_on_disk(root)
    else:
        paths = [_collateral_file_for(root, label_of, choice)]
    files = []
    for rel in paths:
        if not _is_collateral_markdown(rel):
            # Decision E: the format check is Markdown-only; a non-Markdown file has no findings.
            files.append({"path": rel, "label": label_of.get(rel), "findings": []})
            continue
        try:
            text = (root / rel).read_bytes().decode("utf-8", errors="replace")
        except OSError as exc:
            raise NotebookError(f"{rel} cannot be read ({exc})") from exc
        files.append({"path": rel, "label": label_of.get(rel), "findings": check_collateral_format(text, targets, removed)})
    return {"files": files}


def ls_links(project_root: Path, *, as_json: bool = False) -> list[dict]:
    """
    The resources of the notebook with their origins, for `ragnart ls-files --links` (D69, D78, D97). Read-only.

    One {"label", "path", "url"} per resource item of the index, in label order. url is the openable URL of the primary
    origin (opened_url: the connector prefix removed; a path origin is the file URI of its path), or "" when the resource
    has no origin with a location (a draft, or a file placed by hand). With as_json, each row also has "uri", the primary origin's identity as stored, and
    "origins", every origin with a URI as [{"uri", "url"}], primary first.

    Raises:
        NotebookError: no readable marker or index.
    """
    root = Path(os.path.abspath(project_root))
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{_marker_path(root)} is not a valid project marker")
    try:
        index = read_index(root)
    except (OSError, ValueError) as exc:
        raise NotebookError(f"{index_path(root)} is missing or unreadable ({exc})") from exc
    resources = sorted(
        (i for i in index.get("items", []) if _in_folder(i, "resources")),
        key=lambda i: _label_number(i["label"]),
    )
    rows = []
    for res in resources:
        data = _provenance_data_or_none(root, res["label"])
        origins = _read_origins(data) if data is not None else []
        primary = (_origin_location(origins[0]) or "") if origins else ""
        row = {"label": res["label"], "path": res["path"], "url": opened_url(primary) if primary else ""}
        if as_json:
            held = [uri for uri in (_origin_location(origin) for origin in origins) if uri]
            row["uri"] = primary
            row["origins"] = [{"uri": uri, "url": opened_url(uri)} for uri in held]
            # D100: the mode (cached, non_cached; null for a legacy item) and the URI a cached copy is refreshed from.
            row["cache"] = res.get("cache")
            row["refresh_uri"] = res.get("refresh_uri") or None
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# promote (D69): a draft becomes collateral
# ---------------------------------------------------------------------------

DRAFTS_FOLDER = "drafts"
COLLATERAL_FOLDER = "collateral"


def _draft_checked(root: Path, draft_path: str) -> tuple[str, Path]:
    """
    Check that `draft_path` names a file under drafts/ of the notebook that promote takes (D92(f)): a Markdown file, or
    a file of a type the registry takes (URL_TARGET_TYPES). Return (its path relative to the notebook, its absolute
    path). A relative path is taken from the working directory, as `add` takes its paths.

    A .url draft is refused: it is not promotable (D92(a)); the skill downloads a snapshot of its target first, and that
    snapshot is what is promoted.

    Raises:
        NotebookError: the path is not under drafts/, does not exist, is not a file, is a .url, or is of a type the
            registry does not take.
    """
    absolute = Path(os.path.abspath(draft_path))
    try:
        rel = absolute.relative_to(root).as_posix()
    except ValueError:
        rel = ""
    if not rel.startswith(DRAFTS_FOLDER + "/"):
        raise NotebookError(f"{draft_path} is not under {DRAFTS_FOLDER}/")
    if not absolute.exists():
        raise NotebookError(f"{draft_path} does not exist")
    if not absolute.is_file():
        raise NotebookError(f"{draft_path} is not a file")
    if _file_type(rel) == "url":
        raise NotebookError(
            f"{draft_path} is a .url draft: it is not promoted directly; download a snapshot of its target first, "
            "and promote that file"
        )
    if not _is_markdown(rel) and _file_type(rel) not in URL_TARGET_TYPES:
        raise NotebookError(
            f"{draft_path} is of a type the registry does not take; only Markdown and the registry's file types "
            "are promoted"
        )
    return rel, absolute


def _checked_as_name(as_name: str, draft_rel: str) -> str:
    """
    Check the `--as` name: a file name in collateral/ (no path separator, not '.' or '..'), and, for a Markdown draft, a
    Markdown file name. A draft of any other type keeps its suffix: the name must end in the draft's own suffix (a .docx
    cannot be promoted as .md). The name is used as it is given; no suffix is added.

    Raises:
        NotebookError: the name is a path, is not Markdown for a Markdown draft, or does not keep the draft's suffix.
    """
    if not as_name or as_name in (".", "..") or "/" in as_name or "\\" in as_name or as_name.startswith(TEMP_PREFIX):
        raise NotebookError(f"--as must be a file name in {COLLATERAL_FOLDER}/, not a path: {as_name!r}")
    if _is_markdown(draft_rel):
        if not _is_markdown(as_name):
            raise NotebookError(f"--as must name a Markdown file (.md or .markdown): {as_name!r}")
        return as_name
    draft_suffix = os.path.splitext(draft_rel)[1].lower()
    if os.path.splitext(as_name)[1].lower() != draft_suffix:
        raise NotebookError(
            f"--as must keep the draft's suffix ({draft_suffix}): {as_name!r} would not be a {draft_suffix} file"
        )
    return as_name


def _draft_provenances(project_root: Path) -> list[tuple[str, dict]]:
    """
    Every readable provenance file whose origin is a draft (D69), as (its label, its data), sorted by label file name.

    A file that cannot be read, or is not of the current format, is skipped.
    """
    folder = Path(project_root) / RAGNART_DIRNAME / PROVENANCE_DIRNAME
    found: list[tuple[str, dict]] = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or data.get("format") != PROJECT_FORMAT_VERSION:
            continue
        origins = _read_origins(data)
        if not origins or origins[0].get("kind") != "draft":
            continue
        found.append((path.stem, data))
    return found


_COLLATERAL_LABEL_RE = re.compile(r"Collateral-(\d+)")


def _orphan_label(index: dict, root: Path, rel: str) -> tuple[str | None, str | None]:
    """
    The label of a collateral file with no index item, from the draft provenance an interrupted promote left (D69).

    A promote writes the snapshot and its provenance, then commits. A crash in between leaves the file on disk with a
    provenance file (origin kind 'draft', top-level path `rel`) and no item. The commit that finds the file keeps that
    label, so the snapshot and the provenance agree. Returns (label, None) to keep it, (None, reason) to refuse the file
    (nothing is added for it), or (None, None) when no draft provenance names the file.

    A label is refused when it is not a Collateral-N label, when the provenance file name and its label disagree, when
    another index item already uses it, or when it is below the label counter: a label below the counter was minted
    before and may have belonged to an item that is gone. A label at or above the counter is kept, and _claim_label
    moves the counter past it.
    """
    found = [(stem, data) for stem, data in _draft_provenances(root) if data.get("path") == rel]
    if not found:
        return None, None
    if len(found) > 1:
        names = ", ".join(stem for stem, _data in found)
        return None, f"{rel} has more than one promote record ({names}); nothing was added"
    stem, data = found[0]
    label = data.get("label")
    match = _COLLATERAL_LABEL_RE.fullmatch(stem)
    if match is None or label != stem:
        return None, f"its promote record {stem}.json does not name a collateral label; nothing was added"
    holder = next((item for item in index["items"] if item["label"] == label), None)
    if holder is not None:
        return None, f"{label}, the label of its promote record, is already used by {holder['path']}; nothing was added"
    if int(match.group(1)) < index["next"]["Collateral"]:
        return None, (
            f"{label}, the label of its promote record, is below the label counter, so it may have been used; "
            f"nothing was added"
        )
    return label, None


def _adopt_orphans(
    candidates: list[_Candidate], index: dict, root: Path,
) -> tuple[list[_Candidate], dict[str, str], list[dict]]:
    """
    Resolve the labels of the new collateral candidates from interrupted promotes (see _orphan_label).

    Returns (the candidates that may proceed, {path: label} for the ones that keep a label, and the refusal rows of the
    ones refused). A candidate with an index item keeps its item's label and is not looked at. Nothing is changed here:
    the label is claimed when the candidate is submitted.
    """
    proceed: list[_Candidate] = []
    labels: dict[str, str] = {}
    refused: list[dict] = []
    for cand in candidates:
        if cand.item is not None:
            proceed.append(cand)
            continue
        label, reason = _orphan_label(index, root, cand.rel)
        if reason is not None:
            refused.append({"path": cand.rel, "label": None, "outcome": "refused", "reason": reason})
            continue
        if label is not None:
            labels[cand.rel] = label
        proceed.append(cand)
    return proceed, labels, refused


def _prior_state(path: Path) -> tuple[bytes, int] | None:
    """The bytes and permission bits of the file at `path` before a promote changes it, or None when there is no file."""
    if not path.is_file():
        return None
    return path.read_bytes(), os.stat(path).st_mode & 0o7777


def _restore_state(path: Path, prior: tuple[bytes, int] | None) -> None:
    """Put back what _prior_state recorded: the old bytes and mode, or no file at all when there was none before."""
    if prior is None:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(path)
        return
    data, mode = prior
    _write_bytes_atomic(path, data, mode=mode)


def _write_bytes_atomic(path: Path, data: bytes, *, stat_from: Path | None = None, mode: int | None = None) -> None:
    """
    Write `data` to `path` so that a reader sees the old file or the new one: a temporary file in the same folder, then
    os.replace. With `stat_from` the temporary file first takes that file's timestamps and mode (a copy's stat); with
    `mode` it takes that permission. The temporary file is removed when the write fails.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(dir=path.parent, prefix=TEMP_PREFIX, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if stat_from is not None:
            shutil.copystat(stat_from, temp_name)
        if mode is not None:
            os.chmod(temp_name, mode)
        os.replace(temp_name, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temp_name)
        raise


def _revalidate_unchanged(project_root: Path, rel: str) -> None:
    """
    Set the validated_at of the collateral item at `rel` to now, for a promote whose snapshot the commit found unchanged
    (D69). A replace with the same bytes submits nothing, but it is the operator's deliberate validation, as
    `collateral confirm` is, so the item's freshness is reset here. The caller holds the commit lock, as collateral_confirm
    does; the index is written atomically. An item that is not indexed as committed is left as it is.
    """
    index = read_index(project_root)
    item = _item_for_path(index, rel)
    if item is None or item.get("outcome") != "indexed":
        return
    item["validated_at"] = _utc_now()
    _prune_resources_removed(index)
    write_index(project_root, index)


def promote(
    project_root: Path,
    draft_path: str,
    registry_client,
    config: dict,
    *,
    as_name: str | None = None,
    replace: bool = False,
) -> dict:
    """
    Make a draft into collateral (D69, `ragnart promote`): the only way a draft becomes collateral.

    The draft is a file under drafts/ of a registry-supported type, and not a .url (D92(a), (f)). A Markdown draft's bytes
    are copied to collateral/ as a snapshot whose YAML front matter carries `ragnart_label: <label>`
    (with_front_matter_label). Any other type is copied byte for byte, its label kept only in the index and provenance
    (D69(h)). The draft itself is only read, never changed. The snapshot's provenance is written with the draft's origin
    (draft_origin: the draft's path, the md5 of the bytes copied, and the promotion time). Then commit runs for that one
    file alone (`only`), so the format check of collateral (D69) applies to a Markdown snapshot, and every other pending
    change stays pending.

    A promote is a one-off copy: once written, the collateral file is the operator's, like any other collateral, and
    nothing links the draft to it afterwards. The provenance's draft origin is a record of where the copy came from, not
    a link that a later promote looks up, so renaming or deleting the draft changes nothing.

    The target is collateral/<as_name> (as_name is used as it is given), else collateral/<the draft's file name>. A target
    that exists (an indexed collateral file, or a file on disk) is refused unless `replace` is True. A replaced file keeps
    its label: an indexed file its item's label, a file left by an interrupted promote the label of its promote record
    (_orphan_label; a record that cannot be kept refuses the replace). Updating a collateral file from a draft is a
    promote onto that file's name with `replace`.

    A promote that does not make the file collateral is undone on disk: the snapshot and its provenance are removed (a
    promote to a new file) or the previous collateral bytes and provenance are put back (a replace). The outcome of the
    upload decides what the index keeps. There are two kinds:

    - Definitive (the target's row is failed or refused, or the format check refused the snapshot): the registry holds no
      new bytes for the file, so the index is restored byte for byte, as it was before the promote.
    - Ambiguous (the target's row is pending, or the commit raises in this process): the upload may have reached the
      registry. A new file keeps the index item this commit wrote (pending, with its label); the next commit's deletion
      phase removes the registry key, since the file is gone. A replace restores the prior index and marks the item
      pending with its prior content_hash, so the next commit resubmits the restored bytes and the registry converges on
      them.

    result["kept"] is False in both cases.

    When the snapshot is unchanged (the commit submits nothing, because the collateral already holds these bytes), the
    item's validated_at is still set to now, under the same lock, as `collateral confirm` does: a replace with the same
    bytes is the operator's deliberate validation, so the item leaves the stale state even though nothing was submitted.

    The commit lock is taken once for the whole operation (exit 75 when another process holds it).

    Args:
        project_root: The notebook folder.
        draft_path: The draft's path, absolute or relative to the working directory (for example drafts/launch-notes.md).
        registry_client: A RegistryClient, or a fake with publish_project, items, upsert_bytes, wait and delete.
        config: The loaded ragnart.yaml, as for commit.
        as_name: The collateral file name to promote to, or None for the draft's own file name.
        replace: True to overwrite an existing collateral file.

    Returns:
        A dict: action ('promoted'), replaced (True when an existing collateral file was overwritten), kept (False when
        the file is not kept as collateral: the format check refused it, or its row is refused, failed or pending), draft (the
        draft's path relative to the notebook), path (the collateral path relative to the notebook), label (the
        collateral label), and commit (the commit result of the single-path commit, see commit).

    Raises:
        NotebookError: the draft path is not under drafts/, does not exist, or is not Markdown; the --as name is a path or
            is not Markdown; an existing collateral file would be replaced without `replace`; a file left by an
            interrupted promote whose label cannot be kept; the collateral folder cannot take the file; or the usual
            commit refusals (off host, no marker, registry refused the record).
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    _refuse_off_host(config)
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; promote needs a notebook")
    owner = _notebook_owner(root, config)

    lock_fd = acquire_commit_lock(root)
    try:
        index = read_index(root)
        _refuse_registry_mismatch(index, config)
        draft_rel, draft_file = _draft_checked(root, draft_path)
        try:
            raw = draft_file.read_bytes()
        except OSError as exc:
            raise NotebookError(f"{draft_path} cannot be read ({exc})") from exc
        name = _checked_as_name(as_name, draft_rel) if as_name is not None else None

        target_rel = f"{COLLATERAL_FOLDER}/{name if name is not None else draft_file.name}"
        target_file = root / target_rel
        item = _item_for_path(index, target_rel)
        if target_file.is_dir():
            raise NotebookError(f"{target_rel} is a folder; nothing was promoted")
        replaced = item is not None or target_file.exists()
        if replaced and not replace:
            raise NotebookError(f"{target_rel} already exists; use --replace to overwrite it")
        if item is not None:
            label = item["label"]
        elif replaced:
            # A file with no index item: an interrupted promote's snapshot keeps the label its promote record gives it.
            orphan, reason = _orphan_label(index, root, target_rel)
            if reason is not None:
                raise NotebookError(f"{target_rel} cannot be replaced: {reason.removesuffix('; nothing was added')}")
            label = orphan if orphan is not None else _peek_label(index, "Collateral")
        else:
            label = _peek_label(index, "Collateral")

        target_file = root / target_rel
        prov = provenance_path(root, label)
        index_file = index_path(root)
        prior_target = _prior_state(target_file)
        prior_prov = _prior_state(prov)
        prior_index = _prior_state(index_file)
        had_item = item is not None

        def restore_target() -> None:
            _restore_state(target_file, prior_target)
            _restore_state(prov, prior_prov)

        def restore_definitively() -> None:
            # The registry holds no new bytes for the target (a failed upload, or a format refusal): every file is put back
            # as it was, the index included.
            restore_target()
            _restore_state(index_file, prior_index)

        def settle_ambiguous() -> None:
            # The registry may hold the new bytes: the upload was sent and its outcome is not known (a pending row, or an
            # exception from this process). The index must then agree with the registry on what comes next, not with the
            # old state. The target file and its provenance go back as they were, on disk.
            #  - A replace of an indexed file: the prior index is restored and its item is marked pending with its prior
            #    content_hash. The next commit finds the restored bytes under a pending item, and resubmits them (_needs_submit),
            #    so the registry converges on the old bytes.
            #  - A new file, or an orphan of an earlier promote: the index keeps what this commit wrote (the item, pending, with
            #    its label; its key when the upload was sent). The file is gone for a new file, so the next commit's deletion
            #    phase removes the key (_doomed_keys); an orphan's file is back, so the next commit resubmits it.
            restore_target()
            if not had_item:
                return
            _restore_state(index_file, prior_index)
            restored = read_index(root)
            restored_item = _item_for_path(restored, target_rel)
            _set_fields(
                restored_item,
                outcome="pending",
                reason="a promote's upload was not confirmed; the next commit resubmits this file",
            )
            write_index(root, restored)

        # Publish the project record before anything is written, as commit does, so a refused record leaves nothing behind.
        _publish_record_for_commit(registry_client, marker, root, owner)
        promoted_at = _utc_now()
        if _is_markdown(draft_rel):
            snapshot_bytes = with_front_matter_label(raw.decode("utf-8", errors="surrogateescape"), label).encode(
                "utf-8", errors="surrogateescape"
            )
        else:
            # Any other type is copied byte for byte: no front matter; its label is in the provenance and index (D69(h)).
            snapshot_bytes = raw
        try:
            _write_bytes_atomic(target_file, snapshot_bytes, stat_from=draft_file)
            write_provenance(
                root,
                label,
                target_rel,
                draft_origin(draft_rel, hashlib.md5(raw).hexdigest(), promoted_at),
                promoted_at,
                overwrite=prior_prov is not None,
            )
        except BaseException:
            _restore_state(target_file, prior_target)
            _restore_state(prov, prior_prov)
            raise

        try:
            commit_result = _commit_locked(
                registry_client, config, root, marker, owner, only={target_rel}, publish=False,
            )
        except BaseException:
            # An exception from this process: the upload may have reached the registry (an ambiguous outcome).
            settle_ambiguous()
            raise
        target_row = next((row for row in commit_result["files"] if row["path"] == target_rel), None)
        format_refused = any(entry["path"] == target_rel for entry in commit_result["format_refused"])
        if format_refused or (target_row is not None and target_row["outcome"] in ("refused", "failed")):
            # Definitive: the registry refused the snapshot, or the format check did; nothing new is held.
            restore_definitively()
            kept = False
        elif target_row is not None and target_row["outcome"] == "pending":
            # Ambiguous: the wait did not confirm the upload, so the registry may hold the new bytes.
            settle_ambiguous()
            kept = False
        else:
            kept = True
            if commit_result["unchanged"] == 1:
                # The single-path commit found the snapshot unchanged (the same bytes as the collateral already committed).
                _revalidate_unchanged(root, target_rel)
    finally:
        # Closing the descriptor releases the lock. A run under a `run` wrapper holds no descriptor (None).
        if lock_fd is not None:
            os.close(lock_fd)
    return {
        "action": "promoted",
        "replaced": replaced,
        "kept": kept,
        "draft": draft_rel,
        "path": target_rel,
        "label": label,
        "commit": commit_result,
    }


# ---------------------------------------------------------------------------
# rm, mv and fsck (D81): `ragnart rm`, `ragnart mv`, `ragnart fsck`
# ---------------------------------------------------------------------------

def _content_rel(rel_path: str) -> str:
    """
    Return `rel_path`, relative to the notebook root, as a posix path that lies under resources/ or collateral/.

    Raises NotebookError when it is not under one of the content folders, or names a content folder itself.
    """
    rel = posixpath.normpath(rel_path.replace(os.sep, "/")) if rel_path else "."
    parts = rel.split("/")
    if parts[0] not in CONTENT_FOLDERS or len(parts) < 2:
        raise NotebookError(f"{rel_path} is not inside resources/ or collateral/ of the notebook")
    return rel


def _notebook_rel(root: Path, path: str) -> str | None:
    """The posix path of the absolute `path` under the notebook root, or None when it is not inside the notebook."""
    try:
        rel = Path(path).relative_to(root).as_posix()
    except ValueError:
        return None
    return None if rel == "." else rel


def rm(project_root: Path, rel_path: str) -> dict:
    """
    Stop indexing a file or a folder of the notebook by appending its rule to the `.ragignore` beside it (D81).

    `rel_path` is relative to the notebook root and must lie under resources/ or collateral/. The rule is '/<name>'
    for a file and '/<name>/' for a folder, in the `.ragignore` of the target's own directory, so it names that entry
    only.
    Nothing is deleted and nothing is committed. The next commit deletes the registry item of an indexed path (the
    path is no longer listed), and status shows it as 'removed, pending commit' until then.

    Returns:
        A dict with rel (the path), ragignore (the rules file, relative to the notebook root), pattern, changed (False
        when the rule was already there), indexed (True when an index item exists for the path or under it, a folder)
        and still_listed (True when a later line of a rules file re-includes the entry, so it is still listed).

    Raises:
        NotebookError: no readable marker; the path is not under a content folder, does not exist, or is a .ragignore.
    """
    root = Path(os.path.abspath(project_root))
    if _read_marker_or_none(root) is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; rm needs a notebook")
    rel = _content_rel(rel_path)
    name = posixpath.basename(rel)
    if name == RAGIGNORE_FILENAME:
        raise NotebookError(f"{rel} is a rules file, not content; edit it by hand")
    target = root / rel
    if not os.path.lexists(target):
        raise NotebookError(f"{rel} does not exist")
    is_dir = target.is_dir()
    pattern = f"/{name}/" if is_dir else f"/{name}"
    ragignore = target.parent / RAGIGNORE_FILENAME
    changed = append_pattern(str(ragignore), pattern)
    index = read_index(root)
    indexed = any(item["path"] == rel or item["path"].startswith(rel + "/") for item in index["items"])
    matcher = RagIgnoreMatcher(str(root / rel.split("/", 1)[0]), None)
    still_listed = not matcher.explain(str(target), is_dir=is_dir).ignored
    return {
        "rel": rel,
        "ragignore": ragignore.relative_to(root).as_posix(),
        "pattern": pattern,
        "changed": changed,
        "indexed": indexed,
        "still_listed": still_listed,
    }


def _claude_project_name(folder: str) -> str:
    """
    The name Claude Code gives a project folder under ~/.claude/projects: the absolute path with every / and every _
    replaced by -. This is the rule the folder names under ~/.claude/projects on this host show (for example
    /srv/_team/Sales becomes -srv--team-Sales). Other characters are not checked against it.
    """
    return re.sub(r"[/_]", "-", folder)


def _claude_memory_folder(folder: str) -> str:
    """The Claude Code project-memory folder of a notebook folder, in the ~ spelling the hand step prints."""
    return f"~/.claude/projects/{_claude_project_name(folder)}/memory"


def project_memory_hand_step(old_root: str, new_root: str) -> list[str]:
    """
    The lines that tell the operator to move the notebook's Claude Code project memory by hand after a folder move.

    The memory folder is read at the old path (HOME's ~/.claude/projects/<encoded path>/memory). Only when it exists is the
    move printed; otherwise the one line says none was found. ragnart never touches ~/.claude, so the move is printed,
    not done (D81).
    """
    old_dir = _claude_memory_folder(old_root)
    if not os.path.isdir(os.path.expanduser(old_dir)):
        return [f"no project memory found for {old_root}"]
    return [
        "project memory: move it by hand (ragnart does not touch ~/.claude):",
        f"  {old_dir}  ->  {_claude_memory_folder(new_root)}",
    ]


def _commit_after_move(root: Path, registry_client, config: dict, moved: str) -> dict:
    """
    Commit the notebook after a rename. A commit that fails leaves the rename in place, so the message says so.

    Raises:
        NotebookError: the commit was refused or could not reach the registry, with the rename named as done.
    """
    try:
        return commit(root, registry_client, config)
    except (NotebookError, RegistryError, httpx.TransportError) as exc:
        raise NotebookError(f"{moved}, but the commit failed: {exc}; run ragnart commit once it can run") from exc


def _pending_changes(root: Path, index: dict, exclude: frozenset[str] | set[str] = frozenset()) -> list[str]:
    """
    The notebook-relative paths under resources/ and collateral/ that a whole-folder commit would act on but a move
    did not make: a new file (no index item), a file whose content hash differs from its item's, or an indexed path
    whose file is gone (the commit would delete it). The hash rule is the one _needs_submit uses for "changed"; a file
    that cannot be hashed unchanged counts as changed. Paths in `exclude` (a move's own source and destination) are left
    out. Sorted. Reads the folder and the index only; no registry call and nothing is written (LF-13, D98).
    """
    files, _walk_errors = _list_content_files(root)
    items = {item["path"]: item for item in index["items"] if _top_folder(item["path"]) in CONTENT_FOLDERS}
    pending: set[str] = set()
    for rel, path in files.items():
        if rel in exclude:
            continue
        stable = _hash_if_unchanged(path)
        item = items.get(rel)
        if stable is None or item is None or item.get("content_hash") != stable[0]:
            pending.add(rel)
    for rel in items:
        if rel not in files and rel not in exclude:
            pending.add(rel)
    return sorted(pending)


def _refuse_outside_changes(root: Path, exclude: set[str], commit_all: bool) -> list[str]:
    """
    Refuse a move while the notebook holds changes outside the move (LF-13, D98), unless `commit_all` lets them go in.

    Returns the pending paths (empty, or the list the caller may pass on when commit_all is set). Called under the commit
    lock, before anything changes on disk. A refusal names every path, so the operator can commit them first.

    Raises:
        NotebookError: some change is outside the move and commit_all is False; nothing was moved.
    """
    pending = _pending_changes(root, read_index(root), exclude)
    if pending and not commit_all:
        raise NotebookError(
            f"{len(pending)} uncommitted change(s) outside this move: {', '.join(pending)}; run `ragnart commit` first, "
            "or pass --commit-all; nothing was moved"
        )
    return pending


def _move_file(
    root: Path, registry_client, config: dict, src: str, dst: str, commit_all: bool = False,
) -> dict:
    """
    Move one file to a new name or folder inside its content folder, then commit (see mv).

    The commit keeps the file's label: _detect_renames pairs the vanished item with the new file by content hash. Unless
    `commit_all`, a move refuses while the notebook holds other pending changes (_refuse_outside_changes), so the commit
    that follows, which needs rename detection and so sweeps the whole folder, only ever submits this move.
    """
    rel_src = _notebook_rel(root, src)
    if rel_src is None or "/" not in rel_src or rel_src.split("/", 1)[0] not in CONTENT_FOLDERS:
        raise NotebookError(f"{src} is not inside resources/ or collateral/ of the notebook {root}; nothing was moved")
    if not os.path.isfile(src):
        raise NotebookError(f"{src} is not a file; a folder moves only as the whole notebook; nothing was moved")
    top = rel_src.split("/", 1)[0]
    if os.path.isdir(dst):
        dst = os.path.join(dst, os.path.basename(src))
    rel_dst = _notebook_rel(root, dst)
    if rel_dst is None or "/" not in rel_dst:
        raise NotebookError(f"{dst} is not inside a content folder of the notebook; nothing was moved")
    dst_top = rel_dst.split("/", 1)[0]
    if dst_top != top:
        if dst_top in CONTENT_FOLDERS:
            raise NotebookError("a move between resources/ and collateral/ is not supported; copy it and commit")
        raise NotebookError(f"{dst} is not inside {top}/ of the notebook; nothing was moved")
    if os.path.lexists(dst):
        raise NotebookError(f"{dst} already exists; nothing was moved")
    if not os.path.isdir(os.path.dirname(dst)):
        raise NotebookError(f"{os.path.dirname(dst)} does not exist; nothing was moved")
    item = _item_for_path(read_index(root), rel_src)
    label = item["label"] if item is not None else None
    lock_fd = acquire_commit_lock(root)
    try:
        _refuse_outside_changes(root, {rel_src, rel_dst}, commit_all)
        os.rename(src, dst)
    finally:
        if lock_fd is not None:
            os.close(lock_fd)
    result = _commit_after_move(root, registry_client, config, f"moved {rel_src} -> {rel_dst}")
    return {"kind": "file", "old": rel_src, "new": rel_dst, "label": label, "commit": result}


def _move_draft(root: Path, src: str, dst: str) -> dict:
    """
    Rename one draft inside drafts/ (see mv). No registry call and no commit: drafts are not indexed.

    The file is renamed under the commit lock, and its index["drafts"] record (the target time of a .url draft, D92(b))
    is re-keyed from the old path to the new one with its fields kept. A draft moved to a content folder is refused:
    promote is the way a draft becomes a resource or collateral.
    """
    rel_src = _notebook_rel(root, src)
    if rel_src is None or not rel_src.startswith(DRAFTS_FOLDER + "/"):
        raise NotebookError(f"{src} is not inside drafts/ of the notebook {root}; nothing was moved")
    if not os.path.isfile(src):
        raise NotebookError(f"{src} is not a file; nothing was moved")
    if os.path.isdir(dst):
        dst = os.path.join(dst, os.path.basename(src))
    rel_dst = _notebook_rel(root, dst)
    if rel_dst is None or not rel_dst.startswith(DRAFTS_FOLDER + "/"):
        if rel_dst is not None and rel_dst.split("/", 1)[0] in CONTENT_FOLDERS:
            raise NotebookError(
                "a move between drafts/ and a content folder is not supported; nothing was moved "
                "(promote the draft instead)"
            )
        raise NotebookError(f"{dst} is not inside drafts/ of the notebook; nothing was moved")
    if os.path.lexists(dst):
        raise NotebookError(f"{dst} already exists; nothing was moved")
    if not os.path.isdir(os.path.dirname(dst)):
        raise NotebookError(f"{os.path.dirname(dst)} does not exist; nothing was moved")
    lock_fd = acquire_commit_lock(root)
    try:
        os.rename(src, dst)
        index = read_index(root)
        drafts = index.get("drafts", {})
        if rel_src in drafts:
            drafts[rel_dst] = drafts.pop(rel_src)
            write_index(root, index)
    finally:
        _release_lock(lock_fd)
    return {"kind": "draft", "old": rel_src, "new": rel_dst}


_PROJECT_NAME_LINE = re.compile(r"name\s*=")


def _rewrite_project_name(folder: Path, name: str) -> None:
    """
    Rewrite only the `name` key of the folder's .ragnart/project.toml, to `name`, atomically (LF-7, D2b).

    The key is the first line before any table header that is `name =`. The file is replaced through a temporary file in
    its own folder (os.replace), so a reader sees the old file or the new one; every other line is kept as it was, and
    the file's mode is kept. The result is read back, and the old bytes are put back when the name does not read back.
    This is the only writer of project.toml after `init` (`_write_project_toml` stays exclusive-create for init).

    Raises:
        NotebookError: the file has no `name` key before a table header, or it does not read back with `name`.
    """
    marker = _marker_path(folder)
    prior = _prior_state(marker)
    if prior is None:
        raise NotebookError(f"{marker} does not exist; the name was not changed")
    data, mode = prior
    lines = data.decode("utf-8").splitlines(keepends=True)
    for position, line in enumerate(lines):
        if line.lstrip().startswith("["):
            break
        if _PROJECT_NAME_LINE.match(line.lstrip()):
            ending = "\n" if line.endswith("\n") else ""
            lines[position] = f"name = {json.dumps(name, ensure_ascii=False)}{ending}"
            break
    else:
        raise NotebookError(f"{marker} has no name key before a table header; the name was not changed")
    _write_bytes_atomic(marker, "".join(lines).encode("utf-8"), mode=mode)
    read_back = parse_project_toml(str(marker))
    if read_back is None or read_back["name"] != name:
        _restore_state(marker, prior)
        raise NotebookError(f"{marker} did not read back with the new name; the name was not changed")


def _make_missing_folders(folder: Path, created: list[Path]) -> None:
    """
    Create `folder` and each of its parents that does not exist, top down. Each folder is appended to `created` once its
    mkdir has succeeded, so a failure part-way leaves the list naming exactly the folders this call made (a folder whose
    mkdir failed is not listed, and so is not removed by the put-back).
    """
    missing: list[Path] = []
    current = folder
    while not os.path.lexists(current):
        missing.append(current)
        current = current.parent
    for path in reversed(missing):
        os.mkdir(path)
        created.append(path)


def _put_back(root: Path, dst: Path, state: dict, old_name: str) -> list[str]:
    """
    Undo a relocation that failed before its commit: the name goes back to `old_name`, and the folder goes back to root.

    A folder that was moved to a destination inside itself is first taken out of that destination; the folders this mv
    created on the way are removed (only when empty), and the folder is renamed back. Returns one line for each step that
    could not be undone; an empty list means the folder and its name are as they were before the mv.
    """
    problems: list[str] = []
    if state["renamed"]:
        try:
            _rewrite_project_name(state["at"], old_name)
        except (OSError, NotebookError) as exc:
            problems.append(f"the name could not be set back to {old_name!r} in {state['at']}: {exc}")
    if state["at"] != root:
        try:
            if state["temp"] is not None and state["at"] == dst:
                os.rename(dst, state["temp"])
                state["at"] = state["temp"]
            for path in reversed(state["created"]):
                os.rmdir(path)
            os.rename(state["at"], root)
            state["at"] = root
        except OSError as exc:
            problems.append(f"the folder could not be moved back from {state['at']} to {root}: {exc}")
    return problems


def _relocate_notebook(
    root: Path, registry_client, config: dict, dst: Path, name: str | None, old_name: str, commit_all: bool = False,
) -> dict:
    """
    Move the notebook folder from `root` to `dst`, rename it to `name`, or both, then commit it at its place (LF-7).

    Everything runs under the notebook's commit lock, taken before the first rename and held to the end of the commit.
    The steps are: the folder moves (a rename on the same filesystem, a cross-filesystem move refused with EXDEV; a `dst`
    inside the folder goes through a temporary sibling, so the folder's own path can hold the new parents of `dst`), the
    name key is rewritten, the record is published at the new place, and the commit runs without taking the lock again.
    A failure before the record is published puts everything back (_put_back). A failure of the commit after the publish
    keeps the move and the name, and says so.

    Returns:
        A dict: kind 'folder', old and new (absolute), name ({old, new} or None when the name did not change), scope_term
        ('name:<name>' or None), commit (the commit's result) and hand_step (the project-memory lines, empty when the path
        did not change).

    Raises:
        NotebookError: a refusal before the publish (nothing was left changed), or the commit failed after it.
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock (taken before any rename).
    """
    moved = dst != root
    nested = moved and root in dst.parents
    name_changed = name is not None and name != old_name
    state: dict = {"at": root, "temp": None, "created": [], "renamed": False}
    done = f"moved {root} -> {dst}" if moved else f"renamed {old_name!r} to {name!r}"
    if moved and name_changed:
        done += f" and renamed {old_name!r} to {name!r}"
    attempted = f"the move of {root} to {dst}" if moved else f"the rename of {old_name!r} to {name!r}"
    if moved and name_changed:
        attempted += f" and rename to {name!r}"
    lock_fd = acquire_commit_lock(root)
    try:
        # Refused before anything changes on disk (LF-13, D98): a change outside the move goes to the operator first.
        _refuse_outside_changes(root, set(), commit_all)
        try:
            if moved and nested:
                temp = root.parent / f"{TEMP_PREFIX}{uuid.uuid4().hex}"
                os.rename(root, temp)
                state["at"], state["temp"] = temp, temp
                _make_missing_folders(dst.parent, state["created"])
                os.rename(temp, dst)
                state["at"] = dst
            elif moved:
                os.rename(root, dst)
                state["at"] = dst
            if name_changed:
                _rewrite_project_name(state["at"], name)
                state["renamed"] = True
            marker = _read_marker_or_none(state["at"])
            if marker is None:
                raise NotebookError(f"{state['at']} has no readable .ragnart/project.toml after the change")
            owner = _notebook_owner(dst, config)
            _publish_record_for_commit(registry_client, marker, dst, owner)
        except (OSError, NotebookError, RegistryError, httpx.HTTPError) as exc:
            problems = _put_back(root, dst, state, old_name)
            if isinstance(exc, OSError) and exc.errno == errno.EXDEV:
                reason = "cross-filesystem moves are not supported (NB-13); move the folder within one filesystem"
            else:
                reason = str(exc)
            tail = "; nothing was changed" if not problems else "; PUT-BACK FAILED: " + " ".join(problems)
            raise NotebookError(f"{attempted} was not done: {reason}{tail}") from exc
        # Nothing outside the move is pending (or commit_all lets it in), so the commit publishes and does not sweep,
        # unless commit_all keeps the whole-folder sweep (LF-13, D98).
        try:
            result = _commit_locked(
                registry_client, config, dst, marker, owner, only=None if commit_all else set(), publish=False,
            )
        except (NotebookError, RegistryError, httpx.TransportError) as exc:
            raise NotebookError(
                f"{done}, but the commit failed: {exc}; run ragnart commit once it can run"
            ) from exc
    finally:
        _release_lock(lock_fd)
    return {
        "kind": "folder",
        "old": str(root),
        "new": str(dst),
        "name": {"old": old_name, "new": name} if name_changed else None,
        "scope_term": None if name is None else f"name:{name}",
        "commit": result,
        "hand_step": project_memory_hand_step(str(root), str(dst)) if moved else [],
    }


def _move_folder(
    root: Path, registry_client, config: dict, dst: str, name: str | None, commit_all: bool = False,
) -> dict:
    """
    Move the notebook folder to `dst`, or rename it in place (`dst` equal to root, which needs `name`), then commit (see mv).

    A `dst` must not exist, may lie inside the folder (its missing parents are made, see _relocate_notebook), and when it
    lies outside, its parent must exist. Each refusal is raised before anything moves.
    """
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; mv needs a notebook")
    old_name = marker["name"]
    dst_path = Path(dst)
    if dst_path == root:
        if name is None:
            raise NotebookError(
                f"{root} is the notebook's own folder; a move needs a new folder, or --name to rename it in place; "
                "nothing was moved"
            )
        if name == old_name:
            raise NotebookError(f"the notebook is already named {name!r} in {root}; nothing was changed")
    else:
        if os.path.lexists(dst_path):
            raise NotebookError(f"{dst} already exists; nothing was moved")
        if root in dst_path.parents:
            for ancestor in dst_path.parents:
                if ancestor == root:
                    break
                if os.path.lexists(ancestor) and not os.path.isdir(ancestor):
                    raise NotebookError(f"{ancestor} is not a folder; nothing was moved")
        elif not os.path.isdir(dst_path.parent):
            raise NotebookError(f"{dst_path.parent} does not exist; nothing was moved")
    _refuse_off_host(config)
    _notebook_owner(dst_path, config)
    return _relocate_notebook(root, registry_client, config, dst_path, name, old_name, commit_all)


def mv(
    project_root: Path,
    registry_client,
    config: dict,
    src: str,
    dst: str | None = None,
    *,
    name: str | None = None,
    commit_all: bool = False,
) -> dict:
    """
    Move a file within one content folder, a draft within drafts/, or the notebook folder itself, and commit (D81, LF-7).

    `src` and `dst` are absolute paths (the CLI resolves them from the logical working directory), and `project_root`
    is the notebook that holds `src`. `dst` may be None only with `name`, which renames the notebook folder in place.

    - A file: `src` is a file under resources/ or collateral/. `dst` is its new path, or an existing folder of the same
      content folder (the file keeps its name there). Both must lie in the same content folder; the file's label is
      kept, and the commit then submits the file under its new key. A refusal leaves everything as it was.
    - A draft: `src` is a file under drafts/ (a local draft or a .url). `dst` must stay under drafts/. The file is renamed
      and its index record re-keyed; no registry call and no commit happen (drafts are not indexed). A move between
      drafts/ and a content folder is refused.
    - The notebook folder (`src` is the notebook root): `dst` is the new folder, which must not exist and have an existing
      parent, unless it lies inside the notebook (its missing parents are made, and the folder moves through a temporary
      sibling in one operation). The rename is refused across filesystems (EXDEV, NB-13). `dst` equal to the notebook
      folder is refused, unless `name` is given: the folder then keeps its place and is renamed in place. The commit
      republishes the record at `dst`; keys do not change. The project-memory hand step is returned with a move.
    - `name` (LF-7, D2b) is only valid when `src` is the notebook root. It is validated with project_name_is_valid before
      anything moves, is never taken from `dst`, and rewrites only the name key of project.toml. A name the registry
      refuses (409) is put back, and the folder move is undone.
    - Pending changes (LF-13, D98): a file move, a folder move and a rename refuse while resources/ or collateral/ holds
      a change outside the move (_pending_changes), unless `commit_all`. A file move then commits the whole folder as
      before (rename detection needs it). A folder move or rename with no pending change commits publish-only; with
      `commit_all` it commits the whole folder, indexing the pending changes too. A draft move never commits, so it is
      not checked.

    Returns:
        For a file: {kind 'file', old, new (notebook-relative), label (None when the file has no item yet), commit}.
        For a draft: {kind 'draft', old, new (notebook-relative)}.
        For the folder: {kind 'folder', old, new (absolute), name, scope_term, commit, hand_step} (see _relocate_notebook).

    Raises:
        NotebookError: a refusal (nothing moved), or the commit failed after the rename (the rename is named).
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock (taken before any rename).
    """
    root = Path(os.path.abspath(project_root))
    if _read_marker_or_none(root) is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; mv needs a notebook")
    src = os.path.normpath(os.path.abspath(src))
    if src == str(root):
        if dst is None:
            dst = src
        if name is not None:
            _check_name(name)
        return _move_folder(root, registry_client, config, os.path.normpath(os.path.abspath(dst)), name, commit_all)
    if name is not None:
        raise NotebookError(
            "--name is only valid when the source is the notebook folder itself, not a file or a draft; nothing was moved"
        )
    if dst is None:
        raise NotebookError("mv needs a destination; nothing was moved")
    dst = os.path.normpath(os.path.abspath(dst))
    rel_src = _notebook_rel(root, src)
    if rel_src is not None and rel_src.startswith(DRAFTS_FOLDER + "/"):
        return _move_draft(root, src, dst)
    return _move_file(root, registry_client, config, src, dst, commit_all)


# The check-6 and check-5 lookup statuses that mean the registry answered (see ragnart/search_client.py).
_FSCK_ANSWERED = frozenset({"ok", "not_found", "ambiguous"})


def _unverifiable_origin_findings(label: str, uri: str) -> list[dict]:
    """
    The fsck findings (check 7, D97) for one external origin URI of the resource `label`: none when it is an openable
    `<connector>+<absolute URL>` or a plain http, https or file URI.

    A URI whose scheme has no connector prefix and is not http, https or file is in the old form: it is migrated by
    `ragnart migrate-origins`. A composite URI with a bad inner URL, or a URI that is not a URI at all, is fixed by
    replacing it with the `origin` verb.
    """
    replace = f"ragnart origin {label} --remove '{uri}' --add '<connector>+<absolute URL>'"
    match = URI_PATTERN.fullmatch(uri)
    if match is None:
        return [_fsck_finding(f"the origin {uri} of {label} is not a URI", replace)]
    scheme = match.group("scheme").lower()
    if "+" in scheme:
        problem = composite_uri_problem(uri)
        if problem is not None:
            return [_fsck_finding(f"the origin {uri} of {label} {problem}", replace)]
        return []
    if scheme not in _OPENABLE_INNER_SCHEMES:
        return [_fsck_finding(f"the origin {uri} of {label} is in the old form; migrate it", "ragnart migrate-origins")]
    return []


def _no_origin_finding(label: str) -> dict:
    """
    The fsck finding (check 7, D97(h), LF-16) for a resource that records no origin at all: it has no provenance file
    or one with no origins (a file placed by hand). A file added by `ragnart add <path>` records its own path, so it is
    not reported; the origin verb takes an external URI.
    """
    return _fsck_finding(
        f"{label} has no origin, so it cannot be verified",
        f"ragnart origin {label} --add <uri> (an external URI; a file's own path is recorded by ragnart add <path>)",
    )


def _gone_source(origin: dict) -> bool:
    """True when a path origin names an absolute path that no longer exists (a broken symlink counts as gone)."""
    value = origin.get("path")
    return isinstance(value, str) and os.path.isabs(value) and not os.path.lexists(value)


def _gone_source_finding(label: str, path: str, file_uri: str) -> dict:
    """
    The fsck finding (check 7, LF-16) for a path origin whose file is gone. The fix adds the external URI that is now
    the copy's home as the primary origin, then removes the path origin by its file URI (_origin_position).
    """
    return _fsck_finding(
        f"the source {path} of {label} is gone",
        f"ragnart origin {label} --add <uri> --primary, then --remove {file_uri}",
    )


def _unreadable_provenance_finding(label: str, path: Path) -> dict:
    """The fsck finding (check 7, LF-16) for a provenance file that exists but cannot be read as provenance of this format."""
    return _fsck_finding(
        f"the provenance of {label} at {path} cannot be read",
        "repair or remove the file by hand, then ragnart origin <label> --add <uri>",
    )


def _fsck_finding(text: str, fix: str) -> dict:
    """One finding of fsck: what is wrong (text) and the command or edit that fixes it (fix)."""
    return {"text": text, "fix": fix}


def _highest_label_numbers(index: dict, root: Path) -> dict[str, int]:
    """The highest number in use per label kind, over the index items and the provenance files (0 when none)."""
    highest = {kind: 0 for kind in LABEL_KINDS}
    labels = [item["label"] for item in index["items"]]
    folder = root / RAGNART_DIRNAME / PROVENANCE_DIRNAME
    if folder.is_dir():
        labels += [path.stem for path in folder.glob("*.json")]
    for label in labels:
        kind = label.rpartition("-")[0]
        if kind in highest:
            highest[kind] = max(highest[kind], _label_number(label))
    return highest


def fsck(project_root: Path, lookup: Callable[[str], object], config: dict) -> dict:
    """
    Check the notebook's own state against its index and its registry record, and report what does not agree.

    Report only: nothing is changed, and each finding names the command or the edit that fixes it. The eight checks:
      1. a file of resources/ or collateral/ that has no index item: fix `ragnart commit`;
      2. an index item whose file is not listed (gone, or ignored by a `.ragignore`): fix `ragnart commit`;
      3. a provenance file with no file and no item (_orphan_provenance_detail): informational; its fix is the hint
         (re-add from its origin to restore it, or remove the entry by hand when it has no origin);
      4. a label counter at or below the highest label in use: fix an edit of .ragnart/index.json;
      5. the registry's record of this notebook: none with this id, or one at another folder: fix `ragnart commit`;
      6. the registry's item count against the indexed items: fix `ragnart commit`;
      7. provenance is verifiable (D97): every external origin of every resource is in the `<connector>+<url>` form
         with an absolute openable URL. An origin still in a bare non-web scheme is in the old form: fix
         `ragnart migrate-origins`; a composite origin with a bad URL: fix `ragnart origin <label> --remove ... --add ...`.
         A resource (of resources/ only) that records no origin at all (no provenance file, or none in it) cannot be
         verified: fix `ragnart origin <label> --add <uri>` (LF-16, D97(h)). A path origin whose file is gone is reported
         too, and the fix adds the external URI that is now the copy's home, then removes the path origin by its file URI.
         A provenance file that exists but cannot be read as provenance of this format is reported as
         `the provenance of <label> at <path> cannot be read` (fix: repair or remove the file by hand).
         Check 7 findings are reported before check 3's.
    A draft's target-time record (index["drafts"]) whose file is gone is also reported, with the fix `ragnart commit`.
    Check 8 (D100): an index item whose origin could not be fetched (fetch_state missing or stale) is reported as
         `<label> <path>: origin <state>: <reason>`, fix `ragnart commit --refresh retries it; ragnart rm <path>
         stops indexing it`.
    Checks 1 and 2 are skipped when a managed folder cannot be read (the listing would be wrong). Checks 5 and 6 come
    from `lookup(name)`, a search-side lookup returning an object with status, reason and project (the registry row).
    When the registry did not answer, checks 5 and 6 are skipped and one finding says so.

    Args:
        project_root: The notebook folder.
        lookup: Looks up the notebook by name on its registry, as ragnart/search_client.py run_project_lookup does.
        config: The loaded ragnart.yaml; the index must belong to its registry (refused otherwise, as commit does).

    Returns:
        A dict with name, path, findings (a list of {text, fix}) and registry_answered (False when checks 5 and 6 were
        skipped because the registry did not answer).

    Raises:
        NotebookError: no readable marker, an index of another format, or an index of another registry.
    """
    root = Path(os.path.abspath(project_root))
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; fsck needs a notebook")
    index = read_index(root)
    _refuse_registry_mismatch(index, config)
    findings: list[dict] = []
    files, errors = _list_content_files(root)
    if errors:
        for error in errors:
            findings.append(_fsck_finding(f"{error}; checks 1 and 2 skipped", "make the folder readable, run fsck"))
    else:
        indexed = {item["path"]: item for item in index["items"]}
        for rel in sorted(files):
            if rel not in indexed:
                findings.append(_fsck_finding(f"{rel} has no index item (not committed)", "ragnart commit"))
        for item in index["items"]:
            if item["path"] not in files:
                findings.append(_fsck_finding(
                    f"{item['label']} {item['path']} has an index item but no listed file (gone, or ignored)",
                    "ragnart commit",
                ))
    # Check 8 (D100): an origin that the last fetch could not get (missing: the origin is gone; stale: it is unreachable
    # for now). The copy is kept; the operator retries or removes the item.
    for item in index["items"]:
        if item.get("fetch_state"):
            findings.append(_fsck_finding(
                f"{item['label']} {item['path']}: origin {item['fetch_state']}: {item.get('fetch_reason') or 'no reason recorded'}",
                f"ragnart commit --refresh retries it; ragnart rm {item['path']} stops indexing it",
            ))
    # Check 7 (D97): every external origin of every resource can be opened. Reported before the provenance findings.
    for item in index["items"]:
        if not _in_folder(item, "resources"):
            continue
        provenance = provenance_path(root, item["label"])
        data = _provenance_data_or_none(root, item["label"])
        if provenance.exists() and data is None:
            findings.append(_unreadable_provenance_finding(item["label"], provenance))
            continue
        origins = _read_origins(data) if data is not None else []
        if not origins:
            findings.append(_no_origin_finding(item["label"]))
        for origin in origins:
            if origin.get("kind") == "external" and isinstance(origin.get("uri"), str):
                findings.extend(_unverifiable_origin_findings(item["label"], origin["uri"]))
            if origin.get("kind") == "path" and _gone_source(origin):
                findings.append(_gone_source_finding(item["label"], origin["path"], _origin_location(origin)))
    for entry in _orphan_provenance_detail(root, index):
        findings.append(_fsck_finding(
            f"provenance {entry['label']} has no file and no index item (informational, ragnart ignores it)",
            entry["hint"],
        ))
    highest = _highest_label_numbers(index, root)
    for kind in LABEL_KINDS:
        if highest[kind] and index["next"][kind] <= highest[kind]:
            findings.append(_fsck_finding(
                f"label counter {kind} is {index['next'][kind]} but {kind}-{highest[kind]} is in use",
                f"edit .ragnart/index.json: set next.{kind} to {highest[kind] + 1}",
            ))
    # A draft's target-time record whose file is gone: commit drops it (_prune_drafts, D92(b)).
    draft_errors: list[str] = []
    listed_drafts = set(_list_draft_files(root, draft_errors))
    if draft_errors:
        for error in draft_errors:
            findings.append(_fsck_finding(
                f"drafts/ cannot be listed completely: {error}; the draft target time check skipped",
                "make the folder readable, run fsck",
            ))
    else:
        for rel in sorted(index.get("drafts", {})):
            if rel not in listed_drafts:
                findings.append(_fsck_finding(
                    f"a draft target time without a file: {rel} (the next commit removes it)", "ragnart commit",
                ))
    name = marker["name"]
    registry_name = _index_registry_name(config)
    located = lookup(name)
    status = getattr(located, "status", None)
    if status == "ok":
        row = located.project
        if row["id"] != marker["id"]:
            findings.append(_fsck_finding(
                f"the registry has no record with this id ({marker['id']}); "
                f"its record named {name!r} has id {row['id']}",
                "ragnart commit",
            ))
        elif not _same_directory(str(row["path"]), root):
            findings.append(_fsck_finding(
                f"the registry records notebook {name!r} at {row['path']}, not at {root}",
                "ragnart commit (re-registers it here)",
            ))
        if row["id"] == marker["id"]:
            count = sum(1 for item in index["items"] if _counts_as_registry_item(item))
            registered = row.get("item_count")
            if registered is None:
                findings.append(_fsck_finding(
                    "the registry gives no item count for this notebook (Qdrant did not answer); check 6 skipped",
                    "run fsck again later",
                ))
            elif registered != count:
                findings.append(_fsck_finding(
                    f"the registry holds {registered} items of this notebook, the index has {count} indexed",
                    "ragnart commit",
                ))
    elif status == "not_found":
        findings.append(_fsck_finding(
            f"the registry {registry_name} has no record with this id ({marker['id']}); checks 5 and 6 skipped",
            "ragnart commit",
        ))
    elif status == "ambiguous":
        findings.append(_fsck_finding(f"{located.reason}; checks 5 and 6 skipped", "rename one on the registry"))
    else:
        reason = getattr(located, "reason", None) or status
        findings.append(_fsck_finding(f"registry unreachable: checks 5 and 6 skipped ({reason})", "run fsck again"))
    return {
        "name": name,
        "path": str(root),
        "findings": findings,
        "registry_answered": status in _FSCK_ANSWERED,
    }


# ---------------------------------------------------------------------------
# Capture and note (NB-B7, design §7.3): what lands in the inbox from the web, and what the operator says as a note
# ---------------------------------------------------------------------------

# The largest note `ragnart note` takes, in bytes (design §7.3).
NOTE_MAX_BYTES = 1024 * 1024
def _prior_capture(root: Path, url: str) -> str | None:
    """
    The inbox name of an earlier capture of `url`, found by scanning the inbox sidecars for a page origin with that
    URL, or None when there is none.
    """
    folder = inbox_sidecar_dir(root)
    for path in sorted(folder.glob(f"*{SIDECAR_SUFFIX}")) if folder.is_dir() else []:
        origins = sidecar_origins(read_sidecar(path))
        if any(origin.get("kind") == "page" and origin.get("url") == url for origin in origins):
            return path.name[: -len(SIDECAR_SUFFIX)]
    return None


def _inbox_name_taken(root: Path, name: str) -> bool:
    """True when `name` is in use in the inbox: an item, a sidecar, or a dropped item of that name."""
    return (
        (inbox_dir(root) / name).exists()
        or inbox_sidecar_path(root, name).exists()
        or (dropped_dir(root) / name).exists()
    )


def _free_name(stem: str, suffix: str, taken: Callable[[str], bool]) -> str:
    """`stem` + `suffix` when `taken` says it is free, else `stem-2` + suffix, `stem-3` + suffix, and so on."""
    name = f"{stem}{suffix}"
    number = 2
    while taken(name):
        name = f"{stem}-{number}{suffix}"
        number += 1
    return name


def capture(
    project_root: Path, url: str, config: dict, *, transport=None, config_dir: Path | None = None,
) -> dict:
    """
    Fetch `url` and put it in the notebook's inbox/ (design §7.3, NB-B7). No label is reserved, no index item is made,
    and nothing is committed: the file waits in the inbox until `ragnart add inbox/<name>` keeps it.

    The fetch is the one origin fetch (ragnart/origin_fetch.py): the web connector of the configuration claims the URL
    (web_connector hosts and exclude_hosts apply), and the file is kept as the connector returned it, raw, with no
    conversion. Only an http or https URL is accepted. config_dir is the folder declared connector paths resolve against.

    A prior capture of the same URL (found by its inbox sidecar) is replaced: the file and its sidecar are written
    again, and captured_at restarts the expiry. A new capture is named from the URL (ragnart/capture.py slug_for_url)
    with the suffix of its file type, and -2, -3 ... when the name is taken. The sidecar is .ragnart/inbox/<name>.json:
    origin is the page origin of the URL as given.

    The fetch runs before the commit lock is taken; the lock is held only while the file and sidecar are written. When
    the URL is already a resource (its URI is held by a provenance file), the capture still goes to the inbox, and the
    result gives the label of that resource (already_resource).

    Returns:
        A dict: name, path ('inbox/<name>'), kind (the file type the file is kept as, e.g. 'html', 'pdf' or 'docx'), size
        (bytes written), url, title (the HTML title of an html page, else None), replaced (True when a prior capture was
        replaced) and already_resource (the label, or None).

    Raises:
        NotebookError: the folder is not a notebook, or the URL is not http or https, or the fetch was refused or failed
            (the reason is the message); nothing is written.
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    if _read_marker_or_none(root) is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; capture needs a notebook")
    try:
        _check_url(url)
    except CaptureError as exc:
        raise NotebookError(str(exc)) from exc
    with tempfile.TemporaryDirectory(prefix="ragnart-capture-") as staging:
        try:
            origin = fetch_origin(url, config, staging, config_dir=config_dir, transport=transport)
        except OriginFetchError as exc:
            raise NotebookError(exc.reason) from exc
        file_type = origin.file_type
        content = Path(origin.path).read_bytes()
        title = html_title(content) if file_type == "html" else None
    kind = file_type
    fetched_at = _utc_now()
    suffix = f".{kind}"
    lock_fd = acquire_commit_lock(root)
    try:
        index = read_index(root)
        uri_to_label = _build_identity_maps(root, index)[0]
        prior = _prior_capture(root, url)
        if prior is not None and prior == prior[: prior.rfind(".")] + suffix:
            name = prior
        else:
            stem = prior[: prior.rfind(".")] if prior is not None else slug_for_url(url)
            name = _free_name(stem, suffix, lambda taken: _inbox_name_taken(root, taken))
        _write_bytes_atomic(inbox_dir(root) / name, content, mode=_default_file_mode())
        sidecar = new_inbox_sidecar(f"{INBOX_DIRNAME}/{name}", page_origin(url, fetched_at), title, fetched_at)
        write_sidecar(inbox_sidecar_path(root, name), sidecar)
        if prior is not None and prior != name:
            for stale in (inbox_dir(root) / prior, inbox_sidecar_path(root, prior)):
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(stale)
    finally:
        if lock_fd is not None:
            os.close(lock_fd)
    return {
        "name": name,
        "path": f"{INBOX_DIRNAME}/{name}",
        "kind": kind,
        "size": len(content),
        "url": url,
        "title": title,
        "replaced": prior is not None,
        "already_resource": uri_to_label.get(_normalised_uri_for_match(url)),
    }


def _note_name(text: str, created: datetime, taken: Callable[[str], bool]) -> str:
    """
    The file name of a note (design §7.3): the slug of its first Markdown heading with .md, else
    note-<UTC timestamp>.md.
    A name in use gets -2, -3 ... (_free_name).
    """
    heading = markdown_title(text)
    stem = slug_of(heading) if heading else ""
    if not stem:
        stem = f"note-{created.strftime('%Y%m%dT%H%M%SZ')}"
    return _free_name(stem, ".md", taken)


def note(project_root: Path, text: str, registry_client, config: dict) -> dict:
    """
    Save the operator's note as a Markdown file in resources/ and commit it (design §7.3, NB-B7). Its provenance is the
    origin kind "note", with created_at.

    The note is matched first against the resources (CF-8, _resolve_identity): the same bytes, or the same normalised
    text, already held by a resource give 'already present', and nothing is written or committed. Otherwise the note is
    placed under its name (_note_name) with a fresh label, and the commit follows as add's does (_commit_or_wait).

    Returns:
        A dict shaped like add's: copies (one row) and commit (the commit result, or None when nothing was placed).

    Raises:
        NotebookError: the note is empty or over NOTE_MAX_BYTES, the folder is not a notebook, or the registry check
            refuses.
        SystemExit: with code EXIT_LOCK_HELD (75) when another process holds the commit lock.
    """
    root = Path(os.path.abspath(project_root))
    if not text.strip():
        raise NotebookError("the note is empty; nothing was added")
    data = text.encode("utf-8")
    if len(data) > NOTE_MAX_BYTES:
        raise NotebookError(f"the note is {len(data)} bytes, over the {NOTE_MAX_BYTES}-byte limit; nothing was added")
    _refuse_off_host(config)
    marker = _read_marker_or_none(root)
    if marker is None:
        raise NotebookError(f"{root} has no readable .ragnart/project.toml; note needs a notebook")
    created = datetime.now(timezone.utc)
    added_at = created.isoformat()
    placed: list[str] = []
    since_generation = 0
    with tempfile.TemporaryDirectory(prefix="ragnart-note-") as scratch:
        original = Path(scratch) / "note.md"
        original.write_bytes(data)
        lock_fd = acquire_commit_lock(root)
        try:
            index = read_index(root)
            _refuse_registry_mismatch(index, config)
            maps = _build_identity_maps(root, index)
            name = _note_name(text, created, lambda taken: _resource_name_taken(root, index, taken))
            rel = f"{ADD_FOLDER}/{name}"
            row = _resolve_identity(root, index, maps, original, rel, None, added_at, False, marker["id"])
            if row is None:
                origin = {"kind": "note", "created_at": added_at}
                row = _add_one(root, index, marker["id"], config, original, rel, None, None, added_at, origins=[origin])
            if row["outcome"] == "pending":
                placed = [row["label"]]
            since_generation = generation_of(index)
        finally:
            if lock_fd is not None:
                os.close(lock_fd)
    result = {"copies": [row], "commit": None}
    if placed:
        result["commit"] = _commit_or_wait(root, registry_client, config, marker, since_generation, placed)
    return result


def _resource_name_taken(root: Path, index: dict, name: str) -> bool:
    """True when resources/<name> exists on disk or the index holds an item at that path."""
    rel = f"{ADD_FOLDER}/{name}"
    return (root / rel).exists() or _item_for_path(index, rel) is not None
