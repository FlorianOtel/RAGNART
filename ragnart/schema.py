"""
Shared payload field name constants and owner derivation.

All ingestion and search code must import field names from here — no
string literals for Qdrant payload keys anywhere else in the codebase.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Qdrant payload field name constants
# ---------------------------------------------------------------------------

FIELD_TEXT = "text"                 # child chunk content (what was embedded)
FIELD_PARENT_TEXT = "parent_text"   # parent chunk (what gets returned to LLM)
FIELD_OWNER = "owner"               # "florian" | "eva" | "annika" | "laura" | "la-familia"
FIELD_SOURCE_PATH = "source_path"   # full NFS path — provenance returned to user
FIELD_FILE_NAME = "file_name"
FIELD_FILE_TYPE = "file_type"       # pdf | docx | pptx | txt | ipynb | md | yaml
FIELD_PAGE = "page"                 # page number / slide index / notebook cell index
FIELD_CHUNK_INDEX = "chunk_index"   # child chunk index within its parent
FIELD_TAG = "tag"                   # e.g. "certifications", "cisco-backup", "family"
FIELD_SESSION_ID = "session_id"     # UUID of the Claude Code session — indexed for Qdrant filter queries
FIELD_PROJECT = "project"           # NFS document folder or claude_chat project; absent on opencode points (session.directory is cwd-at-launch metadata, not topic classification)
FIELD_SESSION_TITLE = "session_title"  # claude_chat + opencode sessions; absent on NFS document points
FIELD_PROJECT_ID = "project_id"     # owning RAGNART project; GLOBAL_PROJECT_ID until ragnart projects exist
FIELD_SOURCE_TYPE = "source_type"   # kind of source the point came from (document, session, ...)
FIELD_MODIFIED_AT = "modified_at"   # source modification time (datetime-indexed)
FIELD_INGESTED_AT = "ingested_at"   # time this point was ingested (datetime-indexed)
FIELD_CONTENT_HASH = "content_hash" # MD5 of the source content; change/duplicate detection, not security
SPARSE_VECTOR_NAME = "sparse_text"   # named sparse vector space in the Qdrant collection

FIELD_SOURCE_ID = "source_id"               # the source (store) the point came from; see SOURCE_ID_* below
FIELD_PIPELINE_VERSION = "pipeline_version" # version of the ingestion pipeline that produced the point
FIELD_LABEL = "label"                       # a managed file's reference label, e.g. "Resource-3" (design §14 D47)

# Reserved project id for items that do not belong to a user-defined project.
# Every item carries it until ragnart projects are introduced.
GLOBAL_PROJECT_ID = "global"


# ---------------------------------------------------------------------------
# Source ids (v0.3). A source id names a store, not a connector type: one per
# configured source. Reserved words (tag, name, all, project, web, none, global)
# can never be source ids; that rule is enforced when a source is registered.
# ---------------------------------------------------------------------------

SOURCE_ID_NAS = "nas"                                       # filesystem connector: the NAS crawl roots
SOURCE_ID_CLAUDE_LINUX_SHARED_NFS = "claude-linux-shared-nfs"  # Claude Code transcripts under the NFS-shared ~/.claude/projects
SOURCE_ID_OPENCODE_K11 = "opencode-k11"                     # OpenCode server on K11 (Server 2)

# The shape of a source id: letters and digits, with hyphens allowed after the first
# character. No ':' (it separates the source from the path in a scope term), no '_', no spaces.
_SOURCE_ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*")

# Words that can never be a source id, because scope terms and the API use them as keywords.
# They are compared case-insensitively, so 'TAG' and 'Global' are refused as well.
RESERVED_SOURCE_IDS = frozenset({"tag", "name", "all", "project", "web", "none", "global"})


def validate_source_id(source_id: str) -> None:
    """
    Raise ValueError unless source_id is a valid source id.

    A valid id matches [A-Za-z0-9][A-Za-z0-9-]* as a whole string (fullmatch, so a trailing
    newline is refused too), and its casefolded form is not in RESERVED_SOURCE_IDS. The id
    keeps its case for storage and display. Every comparison of ids is case-insensitive, so
    'MBP' and 'mbp' name the same source and cannot both be registered.

    Args:
        source_id: The candidate id, as the operator typed it.

    Raises:
        ValueError: if the id has a character outside the allowed shape, or is reserved.
    """
    if not _SOURCE_ID_PATTERN.fullmatch(source_id):
        raise ValueError(
            f"invalid source id {source_id!r}: use letters, digits and '-' only, "
            "starting with a letter or a digit"
        )
    if source_id.casefold() in RESERVED_SOURCE_IDS:
        raise ValueError(f"source id {source_id!r} is reserved")


# ---------------------------------------------------------------------------
# Project names and managed-file keys (v0.4a). A project name appears in scope
# terms (name:<name>), and ':' and '/' separate parts of a scope term and of a
# key, so neither may appear in a name (design §14 D45).
# ---------------------------------------------------------------------------

# The prefix of every key of a ragnart-managed file: ragnart://<project id>/<relative path>.
# Only the notebook commit submits these keys. The NAS reconcile and the scanner never see
# them (design §10.6 R15, docs/RAGNART-design.md).
RAGNART_KEY_PREFIX = "ragnart://"


def project_name_is_valid(name: str) -> bool:
    """
    True when name may name a project: it contains neither '/' nor ':'.

    Only these two characters are refused. Case, spaces and other characters are kept as the
    operator typed them. Uniqueness of the name is a separate check, made by the hub registry
    (ragnart/registry.py), not here.

    Args:
        name: The candidate project name, as the operator typed it.

    Returns:
        False when the name has a '/' or a ':', True otherwise.
    """
    return "/" not in name and ":" not in name

# The sources whose ingestion side has ragnart-project support built: marker
# discovery, publishing and attachment (design §4.5). It is not a property or a
# rule of a source: endpoint project support is v0.4, and this set grows then.
# Where a project may live is decided by D21 (one home), not by this set.
# scope.py reads this set instead of importing ragnart.connectors, because that module pulls in the
# ingestion code (docling), which the search service must never load.
# tests/test_connectors.py keeps this set in step with the connector table.
SOURCES_WITH_PROJECT_SUPPORT = frozenset({SOURCE_ID_NAS})

# The pipeline version every point and queue row carries from v0.3 on.
PIPELINE_VERSION_P1 = "p1"

# The most items one run sends again because their pipeline version is older (rule (c) of the NAS
# reconcile, ragnart/sync_reconcile.py, and the same rule of the Mac runner, ragnart/endpoint.py). A version
# change is therefore spread over runs, and never spools or re-embeds the whole corpus at once.
DEFAULT_RESUBMIT_BATCH_SIZE = 200

# A pipeline version is 'p' followed by its number, so 'p2' is newer than 'p1'.
_PIPELINE_VERSION_PATTERN = re.compile(r"p(\d+)")


def pipeline_version_is_older(version: str | None, current: str) -> bool:
    """
    True when a point written with `version` predates the current pipeline version `current`.

    A point with no version at all (None) predates the field, so it counts as older. A version that
    cannot be ordered (not of the form 'p<number>') is never called older: it is left alone rather than
    re-embedded on a guess. Both the NAS reconcile (ragnart/sync_reconcile.py) and the Mac runner
    (ragnart/endpoint.py) use this one rule.
    """
    if version is None:
        return True
    hub_match = _PIPELINE_VERSION_PATTERN.fullmatch(version)
    current_match = _PIPELINE_VERSION_PATTERN.fullmatch(current)
    if hub_match is None or current_match is None:
        return False
    return int(hub_match.group(1)) < int(current_match.group(1))

# Key prefixes that name a non-filesystem source. A key with neither prefix is a
# filesystem path, and belongs to the NAS source. OPENCODE_KEY_PREFIX is public because the
# ingestion API checks the keys that an opencode source submits (ragnart/ingest_api.py).
_CLAUDE_KEY_PREFIX = "claude-session://"
OPENCODE_KEY_PREFIX = "opencode://"


def source_id_for_key(key: str) -> str:
    """
    Return the source id of a HUB item from its queue key.

    This is the only place the key-prefix rule is written. A key starting with
    'claude-session://' belongs to the Claude Code source, one starting with
    'opencode://' to the OpenCode source, and any other key is a NAS path.

    It is for hub items only: the hub's own sources, whose keys are full paths or session
    prefixes and whose queue rows live in rag_state.db. An endpoint item's source_id comes
    from the authenticated request (the source the presented secret belongs to), never from
    its key. Endpoint keys, such as a path on a laptop, would map to 'nas' here and must not
    be passed in.

    Args:
        key: The ingestion-queue key (file_path column): a NAS path, a
             claude-session:// key or an opencode:// key.

    Returns:
        One of the SOURCE_ID_* constants.
    """
    if key.startswith(_CLAUDE_KEY_PREFIX):
        return SOURCE_ID_CLAUDE_LINUX_SHARED_NFS
    if key.startswith(OPENCODE_KEY_PREFIX):
        return SOURCE_ID_OPENCODE_K11
    return SOURCE_ID_NAS


# ---------------------------------------------------------------------------
# Owner derivation
# ---------------------------------------------------------------------------

def derive_owner(file_path: str, user_config: dict) -> str:
    """
    Map an NFS file path to its owner string.

    Checks per-user NFS roots first, then the shared root.
    Raises ValueError if the path is not under any configured root.

    Args:
        file_path:   Absolute NFS path (e.g. /mnt/nfs/Florian/docs/cert.pdf)
        user_config: Top-level config dict — must contain 'users' and 'shared' keys.

    Returns:
        Owner string, e.g. "florian", "eva", "la-familia".
    """
    for _email, cfg in user_config.get("users", {}).items():
        for root in cfg.get("nfs_roots", []):
            if file_path.startswith(root):
                return cfg["owner"]

    shared = user_config.get("shared", {})
    for root in shared.get("nfs_roots", []):
        if file_path.startswith(root):
            return shared["owner"]

    raise ValueError(
        f"File {file_path!r} is not under any configured NFS root. "
        f"Users: {list(user_config.get('users', {}).keys())}, "
        f"Shared: {shared.get('nfs_roots', [])}"
    )
