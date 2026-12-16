"""
Shared payload field name constants and owner derivation.

All ingestion and search code must import field names from here — no
string literals for Qdrant payload keys anywhere else in the codebase.
"""

from __future__ import annotations

import re
from typing import NamedTuple

# ---------------------------------------------------------------------------
# Qdrant payload field name constants
# ---------------------------------------------------------------------------

FIELD_TEXT = "text"                 # child chunk content (what was embedded)
FIELD_PARENT_TEXT = "parent_text"   # parent chunk (what gets returned to LLM)
FIELD_OWNER = "owner"               # an owner name from ragnart.yaml (users.*.owner, shared.owner), e.g. "<owner>"
FIELD_SOURCE_PATH = "source_path"   # full NFS path — provenance returned to user
FIELD_FILE_NAME = "file_name"
FIELD_FILE_TYPE = "file_type"       # pdf | docx | pptx | txt | ipynb | md | yaml
FIELD_PAGE = "page"                 # page number / slide index / notebook cell index
FIELD_CHUNK_INDEX = "chunk_index"   # child chunk index within its parent
FIELD_TAG = "tag"                   # e.g. "certifications", "cisco-backup", "family"
FIELD_SESSION_ID = "session_id"     # UUID of the Claude Code session; carried on the payload, no Qdrant index (D83)
FIELD_PROJECT = "project"           # NFS document folder or claude_chat project; absent on opencode points (session.directory is cwd-at-launch metadata, not topic classification)
FIELD_SESSION_TITLE = "session_title"  # claude_chat + opencode sessions; absent on NFS document points
FIELD_PROJECT_ID = "project_id"     # owning RAGNART project; GLOBAL_PROJECT_ID until ragnart projects exist
FIELD_SOURCE_TYPE = "source_type"   # kind of source the point came from (document, session, ...)
FIELD_MODIFIED_AT = "modified_at"   # source modification time (datetime-indexed)
FIELD_INGESTED_AT = "ingested_at"   # time this point was ingested (datetime-indexed)
FIELD_CONTENT_HASH = "content_hash" # MD5 of the source content; change/duplicate detection, not security
SPARSE_VECTOR_NAME = "sparse_text"   # named sparse vector space in the Qdrant collection

FIELD_SOURCE_ID = "source_id"               # the source the point came from; its id is named by the catalogue (ragnart/catalogue.py)
FIELD_PIPELINE_VERSION = "pipeline_version" # version of the ingestion pipeline that produced the point
FIELD_LABEL = "label"                       # a managed file's reference label, e.g. "Resource-3" (design §14 D47)
FIELD_ORIGIN_URI = "origin_uri"             # a copy's page URL or external-system URI (design D72, D78, CF-7)
FIELD_ORIGIN_TITLE = "origin_title"         # external origin: its title, when the external system gives one (CF-7)
FIELD_ORIGIN_AT = "origin_at"               # page fetched_at or external accessed_at, unified (CF-7)
# The three fields below are written on every point of a reindexed .url item (ragnart/ingest.py, D92): the target
# time and version its connector reported, and the MD5 of the fetched parts. A later upsert compares them with the target
# it fetches; a point without FIELD_TARGET_HASH is never unchanged.
FIELD_TARGET_MODIFIED_AT = "target_modified_at"  # the fetched target's own last-modified time (UTC ISO-8601), or None
FIELD_TARGET_VERSION = "target_version"          # the fetched target's version tag (an ETag or change tag), or None
FIELD_TARGET_HASH = "target_hash"               # MD5 over the fetched parts, in order: their identities and bytes (D92)
# The four fields below are written on the chunks of a .url item fetched by its connector (ragnart/ingest.py,
# _parse_connector_item). No other item carries them.
FIELD_PART_URI = "part_uri"                 # a part of the item: its URI, as its connector defines it (opaque to core)
FIELD_PART_TITLE = "part_title"             # the part's title; "" when the source gives none
FIELD_PART_INDEX = "part_index"             # the part's position among the parts its fetch returned (a skipped part leaves a gap)
FIELD_SKIPPED_PARTS = "skipped_parts"       # JSON list of the item's refused parts: {part_uri, file_type, reason}; written only when there are some

# Reserved project id for items that do not belong to a user-defined project.
# Every item carries it until ragnart projects are introduced.
GLOBAL_PROJECT_ID = "global"


# ---------------------------------------------------------------------------
# Source ids (v0.3). A source id names a configured source, not a connector type.
# Reserved words (tag, name, all, project, web, none, global)
# can never be source ids; that rule is enforced when a source is registered.
#
# Which sources a registry has, and which connector and project support each one has, is read from
# the `sources` catalogue of its ragnart.yaml (ragnart/catalogue.py). Production code takes source ids
# from that catalogue and never from these constants.
#
# These SOURCE_ID_* constants are labels only. They are the home registry's ids, used by the
# historical store migrations (ragnart/store.py, which must not change) and by the tests.
# ---------------------------------------------------------------------------

SOURCE_ID_NAS = "nas"                                       # label: the home filesystem source
SOURCE_ID_CLAUDE_LINUX_SHARED_NFS = "claude-linux-shared-nfs"  # label: the home claude_code source
SOURCE_ID_OPENCODE_K11 = "opencode-k11"                     # label: the home opencode source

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
# Registry names and client ids (v0.4b, S3). A registry name is a namespace of its own: it names a
# deployment, appears as an `@name` token in the client command, and builds the alias '<name>--documents'.
# A client id names a caller of the search API. Neither is a scope term, so neither shares the source
# reserved list above.
# ---------------------------------------------------------------------------

# Words that can never be a registry name: @all selects every registry on the card, and the others are kept
# free so that they cannot collide with a keyword of the client command. Compared exactly: names are
# lowercase by rule (validate_registry_name), so there is no case to fold.
RESERVED_REGISTRY_NAMES = frozenset({"all", "any", "none", "default", "local"})

# A registry name: lowercase letters and digits, with hyphens allowed after the first character.
_REGISTRY_NAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9-]*")


def validate_registry_name(name: str) -> None:
    """
    Raise ValueError unless name is a valid registry name.

    A valid name matches [a-z0-9][a-z0-9-]* as a whole string (fullmatch, so a trailing newline is refused),
    and it is not in RESERVED_REGISTRY_NAMES. Uppercase is refused rather than folded, so the name in the
    configuration, the card and the alias is always the same string.

    Args:
        name: The candidate name, as it appears in ragnart.yaml or in the client card.

    Raises:
        ValueError: if the name is not a string, has a character outside the allowed shape, or is reserved.
    """
    if not isinstance(name, str):
        raise ValueError(f"invalid registry name {name!r}: it must be a string")
    if not _REGISTRY_NAME_PATTERN.fullmatch(name):
        raise ValueError(
            f"invalid registry name {name!r}: use lowercase letters, digits and '-' only, "
            "starting with a letter or a digit"
        )
    if name in RESERVED_REGISTRY_NAMES:
        raise ValueError(f"registry name {name!r} is reserved")


def validate_client_id(client_id: str) -> None:
    """
    Raise ValueError unless client_id is a valid client id.

    A client id has the same shape as a source id, [A-Za-z0-9][A-Za-z0-9-]* as a whole string, and nothing
    more: no reserved-word list. A client id is never a scope term or a keyword, so the source reserved words
    do not apply. Ids are compared case-insensitively where they are stored (clients table, COLLATE NOCASE).

    Raises:
        ValueError: if the id has a character outside the allowed shape.
    """
    if not _SOURCE_ID_PATTERN.fullmatch(client_id):
        raise ValueError(
            f"invalid client id {client_id!r}: use letters, digits and '-' only, "
            "starting with a letter or a digit"
        )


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
    operator typed them. Uniqueness of the name is a separate check, made by the store
    (ragnart/store.py), not here.

    Args:
        name: The candidate project name, as the operator typed it.

    Returns:
        False when the name has a '/' or a ':', True otherwise.
    """
    return "/" not in name and ":" not in name

# The pipeline version every point and queue row carried before pictures were indexed (multimodal-RAG S1).
PIPELINE_VERSION_P1 = "p1"

# The pipeline version p2 = p1 + picture chunks. Text chunks are unchanged; pictures inside indexed documents
# (and standalone image files, where a registry admits them) are described, OCR'd and indexed as their own chunks.
PIPELINE_VERSION_P2 = "p2"

# The pipeline version p3 = p2 + .html parsed by docling (the HTML converter, ragnart/capture.py build_html_converter).
# Text chunks of every other file type are unchanged; .html is the only file type whose points change.
PIPELINE_VERSION_P3 = "p3"

# The version new ingestion writes. Every point, queue row and GET /v1/info reports this one.
CURRENT_PIPELINE_VERSION = PIPELINE_VERSION_P3

# The retrieval version a search answers with (GET /v1/info on the search side, design §2.4.3). It names the
# retrieval behaviour of the search API, as the pipeline version names the ingestion behaviour. Purely informational.
RETRIEVAL_VERSION_R1 = "r1"

# The embedding model each pipeline version was built with. A pipeline is a functionality fact
# (design D50), so the model it needs is declared here, in code, and not left to a configuration.
# A configuration may name only this model for a pipeline; any other model is refused at start.
# A model's location (which URL serves it) is a deployment fact and stays in the configuration.
PIPELINE_MODELS: dict[str, str] = {
    PIPELINE_VERSION_P1: "bge-m3",
    PIPELINE_VERSION_P2: "bge-m3",
    PIPELINE_VERSION_P3: "bge-m3",
}

# The picture-description model p2 is built with (D50 amendment, design D86). It is pinned here with the prompt and
# the sampling settings below: no configuration key can name another model or change these values. A registry
# configuration supplies only the server that serves the model (image_description.server_url).
PICTURE_DESCRIPTION_MODEL = "granite-vision-5.0:4b-q4km"
PIPELINE_DESCRIPTION_MODELS: dict[str, str] = {
    PIPELINE_VERSION_P2: PICTURE_DESCRIPTION_MODEL,
}
# The prompt of the E0 bench (utils/rag_mm_bench.py DEFAULT_PROMPT), verbatim.
PICTURE_DESCRIPTION_PROMPT = (
    "Describe what this image shows, factually and without speculation. For a chart or diagram, give the chart "
    "type, the axes and their labels, the series or categories, the trends, the largest and the smallest values, "
    "all visible labels, and the relations between boxes, arrows or shapes. Do not guess anything that is not "
    "visible. Use at most 150 words."
)
PICTURE_DESCRIPTION_SEED = 0
PICTURE_DESCRIPTION_TEMPERATURE = 0
PICTURE_DESCRIPTION_MAX_TOKENS = 1000   # the reasoning field of some models counts against this budget
PICTURE_DESCRIPTION_TIMEOUT_S = 120.0

# The picture filter (p2). A picture whose shorter side is below this many pixels is decorative or a bullet, and is
# not described. A picture whose top docling classification (document_figure_classifier_v2) is one of the labels
# below is decorative and is not described. The labels are the v2 classifier's, as listed in docling_ibm_models
# (document_figure_classifier_predictor.py); the other v2 labels (charts, tables, screenshots, photographs, maps)
# carry content and are kept.
PICTURE_MIN_DIMENSION_PX = 64
PICTURE_SKIP_CLASSES = frozenset({"logo", "icon", "signature", "qr_code", "bar_code", "stamp"})

# Payload fields of the picture chunks (p2). chunk_kind is on every p2 point: 'text' or 'picture'. generated and
# description_model are written on picture chunks only: generated is False for an OCR-only picture chunk, and
# description_model is then None.
FIELD_CHUNK_KIND = "chunk_kind"
FIELD_GENERATED = "generated"
FIELD_DESCRIPTION_MODEL = "description_model"
CHUNK_KIND_TEXT = "text"
CHUNK_KIND_PICTURE = "picture"


class PipelineModelError(RuntimeError):
    """The configuration names an embedding model that the pipeline it runs was not built with."""


def check_pipeline_model(config: dict) -> None:
    """
    Refuse a configuration whose embedding model differs from the model of CURRENT_PIPELINE_VERSION.

    Reads rag.embedding_model from the loaded configuration. Raises PipelineModelError naming
    both models, so the operator can see which setting to correct.

    The picture-description model is pinned in code (PICTURE_DESCRIPTION_MODEL), so image_description may
    carry only server_url. Any other key there would name a model or a setting the pipeline does not allow, and
    is refused here too.
    """
    expected = PIPELINE_MODELS[CURRENT_PIPELINE_VERSION]
    configured = config["rag"]["embedding_model"]
    if configured != expected:
        raise PipelineModelError(
            f"pipeline {CURRENT_PIPELINE_VERSION} is built with embedding model {expected!r}, "
            f"but the configuration names {configured!r} (rag.embedding_model)"
        )
    described = config.get("image_description") or {}
    extra = sorted(str(key) for key in described if key != "server_url")
    if extra:
        raise PipelineModelError(
            f"pipeline {CURRENT_PIPELINE_VERSION} pins its picture-description model and settings in code: "
            f"image_description may name only server_url, not {', '.join(extra)}"
        )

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
    registry_match = _PIPELINE_VERSION_PATTERN.fullmatch(version)
    current_match = _PIPELINE_VERSION_PATTERN.fullmatch(current)
    if registry_match is None or current_match is None:
        return False
    return int(registry_match.group(1)) < int(current_match.group(1))


# The file types each pipeline version changed relative to the version before it (design D86). A version not listed
# changed no file type (p1 is the first version, so it has no entry). The sentinel CHANGES_ALL_FILE_TYPES means the
# version changed every file type (an embedding-model change, for example). No version uses it yet.
CHANGES_ALL_FILE_TYPES = "*"
PIPELINE_CHANGED_TYPES: dict[str, frozenset[str] | str] = {
    PIPELINE_VERSION_P2: frozenset({"pdf", "docx", "pptx", "png", "jpg", "jpeg"}),
    PIPELINE_VERSION_P3: frozenset({"html"}),
}


def resubmission_types(item_version: str | None, current: str) -> frozenset[str] | str:
    """
    The file types whose items must be submitted again when an item stamped `item_version` meets `current`.

    The union of the changed types of every version after `item_version`, up to and including `current`. A None
    version counts as before p1. Returns CHANGES_ALL_FILE_TYPES when any of those versions changed every type, and an
    empty frozenset when none of them changed a type (or the versions cannot be ordered).
    """
    if not pipeline_version_is_older(item_version, current):
        return frozenset()
    current_number = int(_PIPELINE_VERSION_PATTERN.fullmatch(current).group(1))
    item_number = 0 if item_version is None else int(_PIPELINE_VERSION_PATTERN.fullmatch(item_version).group(1))
    types: set[str] = set()
    for number in range(item_number + 1, current_number + 1):
        changed = PIPELINE_CHANGED_TYPES.get(f"p{number}", frozenset())
        if changed == CHANGES_ALL_FILE_TYPES:
            return CHANGES_ALL_FILE_TYPES
        types |= changed
    return frozenset(types)


def older_versions(current: str) -> list[str]:
    """Every pipeline version before `current` that a point may carry (p1 up to the one before current). [] if unordered."""
    current_match = _PIPELINE_VERSION_PATTERN.fullmatch(current)
    if current_match is None:
        return []
    return [f"p{number}" for number in range(1, int(current_match.group(1)))]


def file_type_of_key(key: str) -> str | None:
    """
    The file type a filesystem key implies: its name's suffix, lower-case, no dot. None when there is no suffix, or the
    key is a session (claude-session:// or opencode://), which has no file suffix. Used only when the registry's
    listing gives no file_type.
    """
    if key.startswith(CLAUDE_KEY_PREFIX) or key.startswith(OPENCODE_KEY_PREFIX):
        return None
    name = key.rsplit("/", 1)[-1]
    if "." not in name:
        return None
    return name.rsplit(".", 1)[1].lower() or None


def needs_resubmission(item_version: str | None, current_version: str, file_type: str | None) -> bool:
    """
    True only when an item stamped `item_version` is older than `current_version` AND its file type is one that a
    version after it changed (resubmission_types).

    An unknown or empty file type (None, '') is NOT affected: nothing is resubmitted on a guess. The file type is
    compared without a leading dot and in lower case. Items that are older but unaffected keep their older stamp; for
    them the older stamp is equivalent, because their points are the same as the current version would produce.
    """
    if not file_type:
        return False
    canonical = file_type.lstrip(".").lower()
    if not canonical:
        return False
    types = resubmission_types(item_version, current_version)
    if types == CHANGES_ALL_FILE_TYPES:
        return True
    return canonical in types


def item_needs_resubmission(item: dict, current_version: str) -> bool:
    """
    needs_resubmission for one registry listing item (GET /v1/items). Its file_type comes from the points; when the
    listing has none, the key's suffix is used.
    """
    file_type = item.get(FIELD_FILE_TYPE) or file_type_of_key(item["key"])
    return needs_resubmission(item.get(FIELD_PIPELINE_VERSION), current_version, file_type)


# Key prefixes of the non-filesystem sources. The key-to-source rule itself is in ragnart/catalogue.py
# source_id_for_key(); a key with neither prefix is a filesystem path. OPENCODE_KEY_PREFIX is public because
# the ingestion API checks the keys that an opencode source submits (ragnart/ingest_api.py).
CLAUDE_KEY_PREFIX = "claude-session://"
OPENCODE_KEY_PREFIX = "opencode://"


# ---------------------------------------------------------------------------
# Unprocessable requests (D88). The registry records a request that cannot be converted within its memory budget
# as 'failed', with an error that starts with this prefix. The senders (the Mac endpoint, ragnart/endpoint.py, and the
# NAS poll, ragnart/sync_poll.py) read that prefix: such a request is final until the file's content changes.
# ---------------------------------------------------------------------------

UNPROCESSABLE_PREFIX = "unprocessable:"


def is_unprocessable(error: str | None) -> bool:
    """True when a registry error (or a recorded failure reason) names an unprocessable request (D88)."""
    return error is not None and error.startswith(UNPROCESSABLE_PREFIX)


# ---------------------------------------------------------------------------
# Owner derivation
# ---------------------------------------------------------------------------

def derive_owner(file_path: str, user_config: dict) -> str:
    """
    Map an NFS file path to its owner string.

    Checks per-user NFS roots first, then the shared root.
    Raises ValueError if the path is not under any configured root.

    Args:
        file_path:   Absolute NAS path (e.g. /mnt/nas/<user>/docs/cert.pdf)
        user_config: Top-level config dict — must contain 'users' and 'shared' keys.

    Returns:
        Owner string from ragnart.yaml, e.g. "<owner>".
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


# ---------------------------------------------------------------------------
# File types the registry takes (D86, D88, D92). Kept here, dependency-free, so the CLI's notebook code can name the
# same list without importing ragnart/ingest.py (which loads docling and the registry's stack). ragnart/ingest.py
# aliases these names.
# ---------------------------------------------------------------------------

# The one table of file types the core knows (D86, D96). Each known type names its parser kind, whether its chunks are
# flat (compact, no parent-child split), and the media types a fetched item of it may declare (ragnart/capture.py).
#   parser: "docling" (converted by docling), "image" (one picture, on page 0), "html" (_html_markdown), "ipynb"
#           (RAGNART's notebook parser), "jsonl" (its own parser), "url" (a Windows internet shortcut, D89), "text"
#           (read as UTF-8 text).
# Text is open-ended: a file of any extension not listed here is read as text (is_text_like_type). The rule is explicit
# so that a new text type needs no entry to be ingested. The registry's include_extensions is its intake POLICY; this
# table is the core's CAPABILITY (`ragnart types`).
_DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
_XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class FileTypeSpec(NamedTuple):
    """One known file type: its parser kind, whether it is chunked flat, and its media types (ragnart/capture.py)."""

    parser: str
    flat_chunked: bool
    mime_types: tuple[str, ...] = ()


FILE_TYPES: dict[str, FileTypeSpec] = {
    "pdf": FileTypeSpec("docling", False, ("application/pdf", "application/x-pdf")),
    "docx": FileTypeSpec("docling", False, (_DOCX_MIME,)),
    "pptx": FileTypeSpec("docling", True, (_PPTX_MIME,)),
    "xlsx": FileTypeSpec("docling", False, (_XLSX_MIME,)),
    "png": FileTypeSpec("image", False, ("image/png",)),
    "jpg": FileTypeSpec("image", False, ("image/jpeg",)),
    "jpeg": FileTypeSpec("image", False, ()),
    "html": FileTypeSpec("html", False, ("text/html", "application/xhtml+xml")),
    "ipynb": FileTypeSpec("ipynb", False, ("application/x-ipynb+json",)),
    "jsonl": FileTypeSpec("jsonl", False, ()),
    "url": FileTypeSpec("url", False, ()),
    "txt": FileTypeSpec("text", False, ("text/plain",)),
    "md": FileTypeSpec("text", False, ("text/markdown",)),
    "csv": FileTypeSpec("text", True, ("text/csv",)),
    "json": FileTypeSpec("text", False, ("application/json",)),
    "yaml": FileTypeSpec("text", True, ("application/yaml", "application/x-yaml", "text/yaml", "text/x-yaml")),
    "yml": FileTypeSpec("text", True, ()),
    "xml": FileTypeSpec("text", False, ("application/xml", "text/xml")),
}

# Types that docling converts. ipynb is read by its own parser and html by _html_markdown; neither is listed here.
DOCLING_TYPES = frozenset(t for t, spec in FILE_TYPES.items() if spec.parser == "docling")

# Standalone image files. A registry admits them through include_extensions; each is one picture, on page 0.
IMAGE_TYPES = frozenset(t for t, spec in FILE_TYPES.items() if spec.parser == "image")

# The text types a .url part may be, once fetched, besides the docling, image, html and ipynb types.
URL_TARGET_TEXT_TYPES = frozenset(t for t, spec in FILE_TYPES.items() if spec.parser == "text")

# The types a .url part may be, once fetched (_parse_connector_item). A fetched 'url' part is refused (no chains of
# shortcuts), and so is any other type not listed here. A draft or collateral file of any of these types is promotable
# (D92(f)); a .url file is not (it is fetched first).
URL_TARGET_TYPES = frozenset(
    t for t, spec in FILE_TYPES.items() if spec.parser in ("docling", "image", "text", "html", "ipynb")
)

# The item types a client-card connector capability may name (D93). A type outside this set that is not Markdown or
# text is not a capability type. URL_TARGET_TEXT_TYPES needs no entry: the harness's native tools enable every
# operation on those types, so a capability naming one is refused at load time.
CAPABILITY_TYPES = frozenset(
    t for t, spec in FILE_TYPES.items() if spec.parser in ("docling", "image", "html", "ipynb")
)


def is_text_like_type(file_type: str) -> bool:
    """
    True when ingestion reads a file of this declared type directly as UTF-8 text: the rule for an open-ended text
    type. A known type is text-like when its parser is html or text; the docling, image, ipynb, jsonl and url types are
    not. Any other type is text (the table lists the known text types; the rule is this one). The name is given as
    written (no leading dot, lower case); the callers normalise it.
    """
    spec = FILE_TYPES.get(file_type)
    return spec is None or spec.parser in ("html", "text")


def flat_chunked_types() -> frozenset[str]:
    """The file types that are always chunked flat (compact; the parent-child split is not worth its overhead)."""
    return frozenset(t for t, spec in FILE_TYPES.items() if spec.flat_chunked)


def media_type_map() -> dict[str, str]:
    """Every media type a known type declares, mapped to its file type (ragnart/capture.py MEDIA_TYPE_FILE_TYPES)."""
    return {mime: t for t, spec in FILE_TYPES.items() for mime in spec.mime_types}


def extension_fallback_map() -> dict[str, str]:
    """
    The file type a URL path's extension gives when the server's media type is missing or generic
    (ragnart/capture.py EXTENSION_FILE_TYPES): the identity for each type a fetched item may be (URL_TARGET_TYPES), and
    'htm' for html. A url or jsonl item is not a fetched type, so its extension gives no type.
    """
    mapping = {t: t for t in URL_TARGET_TYPES}
    mapping["htm"] = "html"
    return mapping
