"""
RAGNART ingestion API (v0.3 sessions B1 and B2): the registry's write endpoints for every source.

An endpoint source is an input that a host submits to (the operator's Mac, for example). The API
is served by its own uvicorn process on port 8101. The search
service on port 8100 stays read-only and does not import this module.

Run (systemd: a registry's units live in its own private instance repository, named RAGNART-<role>-<name>;
see example/registry/ for the unit template):
    uvicorn ragnart.ingest_api:app --host 0.0.0.0 --port 8101

What the API does, and what it never does:
  - Every request carries `Authorization: Bearer <secret>`. The secret identifies one endpoint
    source. The store stores only the SHA-256 of each secret.
  - A request writes one row to the intake table of the store, with status 'received'.
    The registry's intake worker applies the row later, under the ingestion lock. A bytes upload is
    first written to the spool directory, <db_base_path>/spool/<request id>. A multi-part upload
    (POST /v1/upsert/parts, D91) is written to a folder of that name: its part files and a manifest.
  - The API never touches Qdrant for a write. The only Qdrant access is the read in GET /v1/items.

Source identity invariant: the source of a request is the source its secret belongs to. The
request body never names a source, so a host cannot write to, or read the status of, another
source's items by putting that source's id in a body or a key.
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
import shutil
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from qdrant_client.models import FieldCondition, Filter, MatchValue

from ragnart.catalogue import (
    CONNECTOR_CLAUDE_CODE,
    CONNECTOR_FILESYSTEM,
    CONNECTOR_OPENCODE,
    has_projects,
)
from ragnart.connector_decl import submitted_connector_for_key, submitted_connectors
from ragnart.collection import alias_name, check_alias, get_client
from ragnart.config import load_config, store_db_path
from ragnart.parts_spool import MANIFEST_NAME, part_file_name
from ragnart.store import StoreDB
from ragnart.url_fetch import item_caps
from ragnart.schema import check_pipeline_model
from ragnart.schema import (
    FIELD_CONTENT_HASH,
    FIELD_FILE_TYPE,
    FIELD_LABEL,
    FIELD_ORIGIN_AT,
    FIELD_ORIGIN_TITLE,
    FIELD_ORIGIN_URI,
    FIELD_OWNER,
    FIELD_PIPELINE_VERSION,
    FIELD_PROJECT_ID,
    FIELD_SESSION_ID,
    FIELD_SESSION_TITLE,
    FIELD_PROJECT,
    FIELD_SOURCE_ID,
    FIELD_SOURCE_PATH,
    FIELD_SOURCE_TYPE,
    CLAUDE_KEY_PREFIX,
    GLOBAL_PROJECT_ID,
    OPENCODE_KEY_PREFIX,
    CURRENT_PIPELINE_VERSION,
    RAGNART_KEY_PREFIX,
    project_name_is_valid,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# The connectors whose items are sessions. They send their items as text (never as bytes), and a
# session is keyed by its id, so it never moves: a change_key from one of them is refused.
# These are the connectors with payload "text" in ragnart/connectors.py.
SESSION_CONNECTORS = frozenset({CONNECTOR_CLAUDE_CODE, CONNECTOR_OPENCODE})

# Key namespaces. A claude_code source keys its items by session; a filesystem source keys them by
# absolute path; an opencode source keys them by session as well. The claude and opencode prefixes are
# ragnart/schema.py CLAUDE_KEY_PREFIX and OPENCODE_KEY_PREFIX.
FILESYSTEM_KEY_PREFIX = "/"

# File types that docling converts. ragnart/ingest.py _DOCLING_TYPES holds the same set.
# ipynb and jsonl are read by their own parsers, and url (a .url shortcut) by its fetch-and-parse path (D89). None of
# them is text-like.
_DOCLING_FILE_TYPES = frozenset({"pdf", "docx", "pptx", "xlsx"})
_NON_TEXT_FILE_TYPES = frozenset({"ipynb", "jsonl", "url"})

# The only metadata an upsert may carry. The worker spreads upsert metadata into every point it
# writes, so any other name (source_id, source_path, content_hash, ...) would let a host overwrite
# a field that the registry sets itself. These three are the chat-session fields that
# ragnart/chat_render.py _parse_claude_chat returns. A ragnart:// key adds the notebook fields in
# _check_upsert_metadata (label and the origin fields, D47, D78).
ALLOWED_UPSERT_METADATA = frozenset({FIELD_SESSION_ID, FIELD_PROJECT, FIELD_SESSION_TITLE})

# The only metadata a change_metadata request may set. Anything else is refused with 422.
# project_id must name a project in the store (or 'global'); the owner is checked as a string only.
CHANGEABLE_METADATA = frozenset({"owner", "project_id"})

# The intake row fields that GET /v1/status returns. The metadata and text of a request are not returned.
STATUS_FIELDS = (
    "status", "admission_reason", "error", "chunk_count", "content_hash",
    "pipeline_version", "kind", "key", "created_at", "updated_at",
    "target_modified_at", "target_version", "changed",
)

# The payload fields that GET /v1/items reads from each point. No vectors are read.
# owner, project_id, source_type and file_type are read too, so the NAS reconcile can compare them with its
# own rows (drift) and rebuild a lost state database from the listing. Every item field is one value; see
# group_points_by_key() for how points that disagree are reported.
ITEM_PAYLOAD_FIELDS = [
    FIELD_SOURCE_PATH,
    FIELD_CONTENT_HASH,
    FIELD_PIPELINE_VERSION,
    FIELD_OWNER,
    FIELD_PROJECT_ID,
    FIELD_SOURCE_TYPE,
    FIELD_FILE_TYPE,
]

# The per-item fields that a listed item takes from its points, besides chunk_count. Each one is
# read from the item's first point. When another point of the same item disagrees, the field name is
# reported in the item's `inconsistent` list, so a caller can see that the value is not reliable.
ITEM_VALUE_FIELDS = (
    FIELD_CONTENT_HASH,
    FIELD_PIPELINE_VERSION,
    FIELD_OWNER,
    FIELD_PROJECT_ID,
    FIELD_SOURCE_TYPE,
    FIELD_FILE_TYPE,
)

# Points per Qdrant scroll page.
SCROLL_PAGE_SIZE = 1000

# Bytes read from an upload per step, so a large upload is never held in memory at once.
UPLOAD_CHUNK_BYTES = 1024 * 1024


# ---------------------------------------------------------------------------
# Config and startup
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Load the config, open the store for writing, and create the spool directory.

    The store is opened once for the whole process. Every store call runs on the event-loop
    thread (the endpoints are async, and the Qdrant scroll runs in a worker thread that never
    touches the store), so the single connection is never used from two threads.
    """
    # load_config() also validates the `sources` catalogue, so a bad catalogue refuses the start here.
    config = load_config()
    app.state.config = config
    # The source catalogue: which sources exist, their connector, and which of them can hold projects.
    app.state.catalogue = config["sources"]
    # The submitted connectors (the built-in web connector and the declared ones) and the URI schemes each owns.
    app.state.submitted_connectors = submitted_connectors(config)
    # Refuse a configuration naming another embedding pipeline, before anything is opened or written.
    check_pipeline_model(config)
    registry_name = config["registry"]["name"]
    app.state.store = StoreDB(store_db_path(config))
    # Refuse a store that belongs to another registry; the first writer stores this name.
    app.state.store.check_or_set_identity(registry_name)

    # The spool holds uploaded bytes until the intake worker ingests them. Owner-only access,
    # because the spool holds other people's files until they are deleted.
    app.state.spool_dir = Path(config["db_base_path"]) / "spool"
    app.state.spool_dir.mkdir(mode=0o700, parents=True, exist_ok=True)

    # The client construction does not contact Qdrant, so the API still starts when Qdrant is down.
    app.state.qdrant_client = get_client(config["rag"]["qdrant_url"])
    # The registry's alias: every read goes through it. check_alias refuses a reachable Qdrant that lacks
    # it or aims it elsewhere; an unreachable Qdrant is tolerated there (a warning, then answers 503 later).
    app.state.collection_name = alias_name(registry_name)
    check_alias(app.state.qdrant_client, app.state.collection_name, config["rag"]["qdrant_collection"])
    logger.info("RAGNART ingestion API ready (spool %s)", app.state.spool_dir)

    yield

    app.state.store.close()


app = FastAPI(
    title="RAGNART ingestion API",
    version="0.3.0-b1",
    lifespan=lifespan,
    # No interactive docs and no schema: the API is not published to browsers.
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)


# ---------------------------------------------------------------------------
# Auth: the secret decides the source
# ---------------------------------------------------------------------------

def _bearer_token(authorization: str | None) -> str | None:
    """Return the token of an `Authorization: Bearer <token>` header, or None when it is absent or malformed."""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def _unauthorized() -> HTTPException:
    """The one 401 answer. It does not say whether the secret was absent, malformed or wrong."""
    return HTTPException(
        status_code=401,
        detail="missing or invalid source secret",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def authenticated_source(
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict:
    """
    FastAPI dependency: return the endpoint source that the request's secret belongs to.

    The presented secret is hashed with SHA-256 and compared with the stored hash of each source that
    holds a secret, using hmac.compare_digest. A source's kind does not decide whether it may submit:
    a source with a secret hash may, and a source without one (a NULL hash) may not. The loop does not
    stop at the first match, so the time taken does not depend on which source matched.

    Returns the source row ({id, connector, owner, secret_hash}). Callers use id, connector and
    owner only; the hash is never returned to a client.
    """
    token = _bearer_token(authorization)
    if token is None:
        raise _unauthorized()
    presented = hashlib.sha256(token.encode("utf-8")).hexdigest()

    matched = None
    for source in request.app.state.store.sources_with_secret():
        if hmac.compare_digest(source["secret_hash"], presented):
            matched = source
    if matched is None:
        raise _unauthorized()
    return matched


# ---------------------------------------------------------------------------
# Request checks
# ---------------------------------------------------------------------------

def _check_key(source: dict, key: str, catalogue: dict, submitted: dict[str, frozenset[str]]) -> None:
    """
    Refuse a key that is outside the source's namespace, with 422.

    A claude_code source keys by 'claude-session://...'. An opencode source keys by 'opencode://...'.
    A filesystem source keys by absolute path, or by 'ragnart://<project id>/...' for a managed file
    of a notebook (design §10.6 R15). _check_ragnart_key() checks the project of such a key.
    A source of a submitted connector keys by the item's URI: an absolute URI whose scheme that connector owns.

    catalogue is the `sources` mapping of the configuration. It says whether the source can hold projects,
    which decides whether a ragnart:// key is accepted from it. submitted is the mapping from
    ragnart/connector_decl.py submitted_connectors(): each submitted connector type and the schemes it owns.
    """
    connector = source["connector"]
    if connector == CONNECTOR_CLAUDE_CODE:
        if key.startswith(CLAUDE_KEY_PREFIX):
            return
        raise HTTPException(422, f"key {key!r} is outside the {source['id']} namespace: "
                                 f"keys for a claude_code source start with {CLAUDE_KEY_PREFIX!r}")
    if connector == CONNECTOR_OPENCODE:
        if key.startswith(OPENCODE_KEY_PREFIX):
            return
        raise HTTPException(422, f"key {key!r} is outside the {source['id']} namespace: "
                                 f"keys for an opencode source start with {OPENCODE_KEY_PREFIX!r}")
    if connector == CONNECTOR_FILESYSTEM:
        if key.startswith(FILESYSTEM_KEY_PREFIX):
            return
        # A managed file (ragnart://) is accepted only from a source whose catalogue entry says projects: true.
        # An endpoint source that has no projects of its own may not write into a notebook.
        if key.startswith(RAGNART_KEY_PREFIX) and has_projects(catalogue, source["id"]):
            return
        raise HTTPException(422, f"key {key!r} is outside the {source['id']} namespace: "
                                 f"keys for a filesystem source are absolute paths, or ragnart:// keys "
                                 "from a source with project support")
    if connector in submitted:
        if submitted_connector_for_key(key, submitted) == connector:
            return
        schemes = ", ".join(f"{scheme}://" for scheme in sorted(submitted[connector])) or "none declared"
        raise HTTPException(422, f"key {key!r} is outside the {source['id']} namespace: keys for a {connector} "
                                 f"source are URIs with one of these schemes: {schemes}")
    # Unreachable for the connectors named above. Refusing is the safe answer for any other.
    raise HTTPException(422, f"source {source['id']} has connector {connector!r}, which takes no keys here")


def is_text_like_file_type(file_type: str) -> bool:
    """
    True when ingestion reads a file of this type directly as UTF-8 text.

    This mirrors ragnart/ingest.py is_text_like_path(), which cannot be imported here because it
    lives in a module that imports docling. tests/test_ingest_api.py asserts that the two sets
    agree, so a change in ingest.py that is not made here fails the suite.
    """
    raw = file_type.lstrip(".").lower()
    return raw not in _DOCLING_FILE_TYPES and raw not in _NON_TEXT_FILE_TYPES


def _check_upsert_metadata(metadata: dict | None, key: str, submitted_key: bool = False) -> None:
    """
    Refuse upsert metadata with a field the key may not carry, with 422.

    The allowed fields are ALLOWED_UPSERT_METADATA. A ragnart:// key (a managed file of a notebook) may also
    carry its reference label, FIELD_LABEL (design §14 D47), and its origin: FIELD_ORIGIN_URI (the copy's page
    URL or external URI), FIELD_ORIGIN_TITLE and FIELD_ORIGIN_AT (design D72, D78, CF-7). A plain path key may
    not: its label or origin would be a claim the NAS side cannot make.

    A submitted_key (a key of a submitted connector, whose key is its URI) may carry the origin fields but no label.
    Its origin_uri, when given, must equal the key: the key is the item's identity, so it is also its origin.
    """
    if metadata is None:
        return
    allowed = ALLOWED_UPSERT_METADATA
    if submitted_key:
        allowed = ALLOWED_UPSERT_METADATA | {FIELD_ORIGIN_URI, FIELD_ORIGIN_TITLE, FIELD_ORIGIN_AT}
    elif key.startswith(RAGNART_KEY_PREFIX):
        allowed = ALLOWED_UPSERT_METADATA | {FIELD_LABEL, FIELD_ORIGIN_URI, FIELD_ORIGIN_TITLE, FIELD_ORIGIN_AT}
    unknown = set(metadata) - allowed
    if unknown:
        raise HTTPException(422, f"metadata field(s) not allowed on an upsert: {sorted(unknown)}")
    if submitted_key and FIELD_ORIGIN_URI in metadata and metadata[FIELD_ORIGIN_URI] != key:
        raise HTTPException(422, f"origin_uri {metadata[FIELD_ORIGIN_URI]!r} must equal the key {key!r}: "
                                 "the key of a submitted item is its URI")


def _parse_metadata_form(raw: str | None, key: str, submitted_key: bool = False) -> dict | None:
    """Parse the metadata form field (a JSON object string), or refuse it with 422. The key decides the allowed fields."""
    if raw is None:
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(422, f"metadata is not valid JSON: {exc.msg}") from exc
    if not isinstance(value, dict):
        raise HTTPException(422, "metadata must be a JSON object")
    _check_upsert_metadata(value, key, submitted_key)
    return value


def _checked_file_type(config: dict, file_type: str) -> str:
    """
    Return a declared file type in canonical form, or refuse it with 422.

    Canonical form is lowercase with no leading dot, so '.MD' becomes 'md'. The type must be one of
    rag.scanner.include_extensions, the list GET /v1/info publishes, so a host can only send types the
    registry would ingest. That list is compared in the same canonical form.
    """
    canonical = file_type.lstrip(".").lower()
    accepted = {ext.lstrip(".").lower() for ext in config["rag"]["scanner"]["include_extensions"]}
    if canonical not in accepted:
        raise HTTPException(
            422,
            f"file type {file_type!r} is not accepted: the registry ingests only the types listed by GET /v1/info",
        )
    return canonical


def _checked_modified_at(raw: str | None) -> str | None:
    """
    Return an item's modification time as an ISO-8601 UTC string, or refuse it with 422.

    The value must carry a UTC offset: a naive time means different instants on different hosts. It is
    converted to UTC, so the stored form is isoformat() of a UTC datetime.
    """
    if raw is None:
        return None
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise HTTPException(422, f"modified_at is not ISO-8601: {raw!r}") from exc
    if parsed.tzinfo is None:
        raise HTTPException(422, "modified_at must carry a UTC offset, e.g. 2023-11-14T22:13:20+00:00")
    return parsed.astimezone(timezone.utc).isoformat()


def configured_owners(config: dict) -> set[str]:
    """
    Return the owner names configured in ragnart.yaml: the owner of each `users` entry, and `shared`'s owner.

    These are the only names an upsert's owner may take. The same keys are read by ragnart/scanner.py
    when the NAS is crawled, so a name the registry accepts is one the crawl would use.
    """
    owners = {entry["owner"] for entry in config.get("users", {}).values()}
    shared = config.get("shared", {})
    if "owner" in shared:
        owners.add(shared["owner"])
    return owners


def _checked_owner(config: dict, source: dict, owner: str | None) -> str | None:
    """
    Return the owner an upsert may carry for this source, or refuse it with 422.

    A source with a fixed owner (its store owner is set) takes no owner in the request: the worker
    writes that fixed owner. A source with no fixed owner (nas, whose items have several owners) must
    name the owner of each item, and the name must be one configured in ragnart.yaml. The owner is
    stored on the request row; None means the request did not carry one.
    """
    if source["owner"] is not None:
        if owner is not None:
            raise HTTPException(422, f"source {source['id']} has the fixed owner {source['owner']!r}: "
                                     "an upsert may not name an owner")
        return None
    if owner is None:
        raise HTTPException(422, f"source {source['id']} has no fixed owner: an upsert must name the "
                                 "owner of the item")
    if owner not in configured_owners(config):
        raise HTTPException(422, f"owner {owner!r} is not configured in ragnart.yaml (users or shared)")
    return owner


def _checked_project_id(store: StoreDB, project_id: str | None) -> str | None:
    """
    Return a project id that exists in the store, or 'global'; refuse any other with 422.

    None means the request did not name a project, and passes through unchanged.
    """
    if project_id is None or project_id == GLOBAL_PROJECT_ID:
        return project_id
    known = {project["id"] for project in store.list_projects()}
    if project_id not in known:
        raise HTTPException(422, f"project {project_id!r} does not exist in the store")
    return project_id


def _check_ragnart_key(store: StoreDB, key: str, project_id: str | None) -> None:
    """
    Refuse a ragnart:// key whose project is not the request's project, with 422.

    The key is 'ragnart://<project id>/<relative path>'. The request must name that same project in
    project_id, and the project must exist in the store. The reserved 'global' id is refused as the owner
    of a managed file: a managed file always belongs to a notebook project. A key with any other prefix is
    not checked here.
    """
    if not key.startswith(RAGNART_KEY_PREFIX):
        return
    owning_id = key[len(RAGNART_KEY_PREFIX):].split("/", 1)[0]
    if owning_id == GLOBAL_PROJECT_ID:
        raise HTTPException(422, f"key {key!r}: a managed file may not belong to the reserved project {GLOBAL_PROJECT_ID!r}")
    if project_id != owning_id:
        raise HTTPException(422, f"key {key!r} names project {owning_id!r}, but the request names project {project_id!r}")
    if _project_by_id(store, owning_id) is None:
        raise HTTPException(422, f"project {owning_id!r} does not exist in the store")


def _accepted(request: Request, source: dict, request_id: str) -> JSONResponse:
    """
    The 202 answer every write returns: the request id, and the status it was recorded with.

    Logs one INFO line per accepted write, naming the route, the source and the caller's User-Agent
    (cut to 200 characters), so the journal shows which program submitted which request.
    The line holds no secret: the Authorization header is never read here.
    """
    user_agent = request.headers.get("user-agent", "-")[:200]
    logger.info("%s from %s (%s) -> request %s", request.url.path, source["id"], user_agent, request_id)
    return JSONResponse(status_code=202, content={"request_id": request_id, "status": "received"})


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------

class TextUpsertBody(BaseModel):
    """A text upsert: the item's text travels inline. Used by claude_code and opencode sources."""
    key: str
    text: str
    metadata: dict[str, Any] | None = None
    # ISO-8601 with a UTC offset; checked by _checked_modified_at().
    modified_at: str | None = None
    # The item's owner (only for a source with no fixed owner), its tag, and its ragnart project.
    # Checked by _checked_owner() and _checked_project_id().
    owner: str | None = None
    tag: str | None = None
    project_id: str | None = None


class DeleteBody(BaseModel):
    """Remove one item of this source."""
    key: str


class ChangeKeyBody(BaseModel):
    """Move one item of this source to a new key, with its points kept."""
    key: str
    new_key: str


class ChangeMetadataBody(BaseModel):
    """Change fields of one item of this source: `owner` or `project_id` (see CHANGEABLE_METADATA)."""
    key: str
    metadata: dict[str, Any]


class ProjectBody(BaseModel):
    """
    A request to publish a ragnart project.

    id, name and path are the marker's fields. owner is the project's owner: it is required for a
    source with no fixed owner (nas) and must be configured in ragnart.yaml, and it may not be sent
    to a source with a fixed owner (checked by _checked_owner). tags is the marker's tag set, each
    value a string; the store replaces the project's whole tag set with it. move says the project
    really moved to path (its registered path is replaced); without it a request whose path differs
    from the registered one is refused, so a copy of a notebook folder cannot take over the
    original's record. A request from a source whose project support is not built is refused
    before these fields are checked.
    """
    id: str
    name: str
    path: str | None = None
    owner: str | None = None
    tags: dict[str, str] = {}
    move: bool = False


class ProjectRemoveBody(BaseModel):
    """A request to remove a ragnart project. Only the source that homes the project may remove it."""
    id: str


class ProjectMissingBody(BaseModel):
    """A request to mark a ragnart project's marker as not found. Only the source that homes the project may send it."""
    id: str


# ---------------------------------------------------------------------------
# Writes: each one records an intake row and returns 202
# ---------------------------------------------------------------------------

@app.post("/v1/upsert/bytes", status_code=202)
async def upsert_bytes(
    request: Request,
    file: UploadFile = File(...),
    key: str = Form(...),
    file_type: str = Form(...),
    metadata: str | None = Form(default=None),
    modified_at: str | None = Form(default=None),
    owner: str | None = Form(default=None),
    tag: str | None = Form(default=None),
    project_id: str | None = Form(default=None),
    source: dict = Depends(authenticated_source),
):
    """
    Accept a file's bytes for a filesystem source or a submitted-connector source. The bytes are spooled, and ingested later.

    The file type must be an accepted include extension (422 otherwise), and is stored in canonical
    form. A text-like file above rag.admission.max_text_file_size_bytes is refused with 413 and nothing
    is spooled. The cap is checked while the upload streams, and a partial file is removed. Other
    file types have no size cap here: docling files are checked by the worker.

    Only a filesystem source and a submitted-connector source send bytes (422 for any other connector). The owner, tag
    and project_id fields are checked before anything is spooled.
    """
    state = request.app.state
    # A filesystem or submitted-connector source sends bytes. A claude_code or opencode source sends its sessions as text.
    connector = source["connector"]
    submitted = state.submitted_connectors
    if connector != CONNECTOR_FILESYSTEM and connector not in submitted:
        raise HTTPException(422, f"source {source['id']} is a {connector} source: only a filesystem "
                                 "source sends bytes; send its sessions with POST /v1/upsert/text")
    _check_key(source, key, state.catalogue, submitted)
    parsed_metadata = _parse_metadata_form(metadata, key, connector in submitted)
    parsed_modified_at = _checked_modified_at(modified_at)

    checked_owner = _checked_owner(state.config, source, owner)
    checked_project_id = _checked_project_id(state.store, project_id)
    _check_ragnart_key(state.store, key, checked_project_id)
    # From here on the canonical type is used: the one stored on the row and the one the size rule sees.
    file_type = _checked_file_type(state.config, file_type)
    size_cap = None
    if is_text_like_file_type(file_type):
        size_cap = state.config["rag"]["admission"]["max_text_file_size_bytes"]

    # The request id names the spool file, and is also the intake row's id, so the worker can find
    # the file from the row. The file is written in full before the row exists.
    request_id = uuid.uuid4().hex
    spool_path = state.spool_dir / request_id
    written = 0
    try:
        # 'xb' fails if the file already exists, so a spool file is never overwritten.
        with open(spool_path, "xb") as out:
            while chunk := await file.read(UPLOAD_CHUNK_BYTES):
                written += len(chunk)
                if size_cap is not None and written > size_cap:
                    raise HTTPException(
                        413,
                        f"text-like file is larger than the {size_cap}-byte admission cap",
                    )
                out.write(chunk)
        state.store.insert_intake(
            source["id"], "upsert", key,
            file_type=file_type, metadata=parsed_metadata, modified_at=parsed_modified_at,
            spool_path=str(spool_path), request_id=request_id,
            owner=checked_owner, tag=tag, project_id=checked_project_id,
        )
    except BaseException:
        # Any failure (the cap, a dropped connection, a store error) leaves no spool file behind.
        if spool_path.exists():
            os.remove(spool_path)
        raise
    return _accepted(request, source, request_id)


# The fields a part's entry of parts_metadata may carry. Its file is never named by the client: the server names it.
PART_METADATA_FIELDS = frozenset({"file_type", "part_uri", "title"})


def _checked_parts_metadata(raw: str, count: int, config: dict) -> list[dict]:
    """
    Return the checked entries of a multi-part upsert's parts_metadata: one {file_type, part_uri, title} per file, in order.

    The JSON array must hold exactly count entries, so entry i describes file i (422 otherwise). Each file type is checked
    with _checked_file_type, as a single bytes upload's is. part_uri is a non-empty string; title is a string or null. An
    unknown field is refused. A client's file name is never read here.
    """
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(422, f"parts_metadata is not valid JSON: {exc.msg}") from exc
    if not isinstance(value, list):
        raise HTTPException(422, "parts_metadata must be a JSON array with one object per part")
    if len(value) != count:
        raise HTTPException(422, f"parts_metadata names {len(value)} part(s) but {count} file(s) were sent: "
                                 "the entries must line up with the files, in order")
    checked = []
    for index, entry in enumerate(value):
        if not isinstance(entry, dict):
            raise HTTPException(422, f"parts_metadata entry {index} must be a JSON object")
        unknown = set(entry) - PART_METADATA_FIELDS
        if unknown:
            raise HTTPException(422, f"parts_metadata entry {index} has field(s) not allowed: {sorted(unknown)}")
        file_type, part_uri, title = entry.get("file_type"), entry.get("part_uri"), entry.get("title")
        if not isinstance(file_type, str):
            raise HTTPException(422, f"parts_metadata entry {index} needs a file_type")
        if not isinstance(part_uri, str) or not part_uri.strip():
            raise HTTPException(422, f"parts_metadata entry {index} needs a non-empty part_uri")
        if title is not None and not isinstance(title, str):
            raise HTTPException(422, f"parts_metadata entry {index}: title must be a string or null")
        checked.append({
            "file_type": _checked_file_type(config, file_type),
            "part_uri": part_uri,
            "title": title,
        })
    return checked


@app.post("/v1/upsert/parts", status_code=202)
async def upsert_parts(
    request: Request,
    files: list[UploadFile] = File(...),
    parts_metadata: str = Form(...),
    key: str = Form(...),
    metadata: str | None = Form(default=None),
    modified_at: str | None = Form(default=None),
    owner: str | None = Form(default=None),
    tag: str | None = Form(default=None),
    project_id: str | None = Form(default=None),
    source: dict = Depends(authenticated_source),
):
    """
    Accept one multi-part item of a submitted connector (D91): several files, spooled as one request and ingested as one item.

    files and parts_metadata line up by order: parts_metadata[i] gives the file type, part URI and title of files[i]. The
    item's key, metadata, modified_at, owner, tag and project_id are checked as POST /v1/upsert/bytes checks them, and the
    submitted-connector key rule applies. Only a submitted-connector source sends parts (422 for any other).

    Caps, checked before anything is spooled where the sizes are known: more than rag.admission.max_parts_per_item files, or
    more than rag.conversion.fetch_max_total_bytes in all, is refused with 413; a text-like part above the per-file cap is
    refused with 413. The totals are checked again while the files stream, and a partial spool is removed.

    The request id names a spool folder, <spool>/<request id>, holding part-0, part-1, ... (the server's names; the client's
    file names are never used) and manifest.json. The intake row's spool_path is that folder, and its file_type is NULL: the
    worker reads the manifest (ragnart/parts_spool.py). No row is written for a refused request, and the folder is removed.
    """
    state = request.app.state
    connector = source["connector"]
    submitted = state.submitted_connectors
    if connector not in submitted:
        raise HTTPException(422, f"source {source['id']} is a {connector} source: only a submitted-connector source "
                                 "sends several parts")
    _check_key(source, key, state.catalogue, submitted)
    parsed_metadata = _parse_metadata_form(metadata, key, True)
    parsed_modified_at = _checked_modified_at(modified_at)
    checked_owner = _checked_owner(state.config, source, owner)
    checked_project_id = _checked_project_id(state.store, project_id)
    _check_ragnart_key(state.store, key, checked_project_id)
    if not files:
        raise HTTPException(422, "a multi-part upsert needs at least one file")
    parts = _checked_parts_metadata(parts_metadata, len(files), state.config)

    max_parts, max_total_bytes = item_caps(state.config["rag"])
    if len(files) > max_parts:
        raise HTTPException(413, f"{len(files)} parts exceed the {max_parts}-part cap (rag.admission.max_parts_per_item)")
    text_cap = state.config["rag"]["admission"]["max_text_file_size_bytes"]

    def part_size_cap(file_type: str) -> int | None:
        return text_cap if is_text_like_file_type(file_type) else None

    # Sizes the framework already knows are checked before any byte is spooled.
    known_sizes = [upload.size for upload in files]
    for upload, part in zip(files, parts):
        cap = part_size_cap(part["file_type"])
        if cap is not None and upload.size is not None and upload.size > cap:
            raise HTTPException(413, f"text-like part {part['part_uri']!r} is larger than the {cap}-byte admission cap")
    if all(size is not None for size in known_sizes) and sum(known_sizes) > max_total_bytes:
        raise HTTPException(413, f"the parts total {sum(known_sizes)} bytes, over the {max_total_bytes}-byte cap "
                                 "(rag.conversion.fetch_max_total_bytes)")

    # The request id names the spool folder, and the intake row's id. The folder is created with owner-only access.
    request_id = uuid.uuid4().hex
    spool_path = state.spool_dir / request_id
    spool_path.mkdir(mode=0o700)
    entries: list[dict] = []
    total_bytes = 0
    try:
        for index, (upload, part) in enumerate(zip(files, parts)):
            name = part_file_name(index)
            size_cap = part_size_cap(part["file_type"])
            written = 0
            # 'xb' fails if the file already exists, so a part file is never overwritten.
            with open(spool_path / name, "xb") as out:
                while chunk := await upload.read(UPLOAD_CHUNK_BYTES):
                    written += len(chunk)
                    total_bytes += len(chunk)
                    if size_cap is not None and written > size_cap:
                        raise HTTPException(413, f"text-like part {part['part_uri']!r} is larger than the "
                                                 f"{size_cap}-byte admission cap")
                    if total_bytes > max_total_bytes:
                        raise HTTPException(413, f"the parts total more than the {max_total_bytes}-byte cap "
                                                 "(rag.conversion.fetch_max_total_bytes)")
                    out.write(chunk)
            entries.append({"file": name, **part})
        with open(spool_path / MANIFEST_NAME, "x", encoding="utf-8") as out:
            json.dump({"parts": entries}, out, ensure_ascii=False)
        state.store.insert_intake(
            source["id"], "upsert", key,
            file_type=None, metadata=parsed_metadata, modified_at=parsed_modified_at,
            spool_path=str(spool_path), request_id=request_id,
            owner=checked_owner, tag=tag, project_id=checked_project_id,
        )
    except BaseException:
        # Any failure (a cap, a dropped connection, a store error) leaves no spool folder behind.
        shutil.rmtree(spool_path, ignore_errors=True)
        raise
    return _accepted(request, source, request_id)


@app.post("/v1/upsert/text", status_code=202)
async def upsert_text(
    request: Request,
    body: TextUpsertBody,
    source: dict = Depends(authenticated_source),
):
    """Accept an item's text inline. Only session sources (claude_code, opencode) send text: a filesystem source sends bytes."""
    if source["connector"] not in SESSION_CONNECTORS:
        raise HTTPException(422, f"source {source['id']} is a {source['connector']} source: send its files as bytes "
                                 "with POST /v1/upsert/bytes, not as text")
    _check_key(source, body.key, request.app.state.catalogue, request.app.state.submitted_connectors)
    _check_upsert_metadata(body.metadata, body.key)
    parsed_modified_at = _checked_modified_at(body.modified_at)
    state = request.app.state
    checked_owner = _checked_owner(state.config, source, body.owner)
    checked_project_id = _checked_project_id(state.store, body.project_id)
    _check_ragnart_key(state.store, body.key, checked_project_id)
    request_id = state.store.insert_intake(
        source["id"], "upsert", body.key, text=body.text, metadata=body.metadata,
        modified_at=parsed_modified_at,
        owner=checked_owner, tag=body.tag, project_id=checked_project_id,
    )
    return _accepted(request, source, request_id)


@app.post("/v1/delete", status_code=202)
async def delete_item(
    request: Request,
    body: DeleteBody,
    source: dict = Depends(authenticated_source),
):
    """Ask the registry to remove one item of this source. The worker deletes its points."""
    _check_key(source, body.key, request.app.state.catalogue, request.app.state.submitted_connectors)
    request_id = request.app.state.store.insert_intake(source["id"], "delete", body.key)
    return _accepted(request, source, request_id)


@app.post("/v1/change-key", status_code=202)
async def change_key(
    request: Request,
    body: ChangeKeyBody,
    source: dict = Depends(authenticated_source),
):
    """Ask the registry to rewrite one item's key, so a moved file keeps its points."""
    # A session item (claude_code or opencode) is keyed by its id. A session never moves, so the request is refused.
    if source["connector"] in SESSION_CONNECTORS:
        raise HTTPException(422, f"source {source['id']} is a {source['connector']} source: sessions are keyed by id "
                                 "and never move")
    # A submitted item is keyed by its URI, which is also its origin: it never moves either.
    if source["connector"] in request.app.state.submitted_connectors:
        raise HTTPException(422, f"source {source['id']} is a {source['connector']} source: items are keyed by their "
                                 "URI and never move; delete the item and submit it under the new URI")
    _check_key(source, body.key, request.app.state.catalogue, request.app.state.submitted_connectors)
    _check_key(source, body.new_key, request.app.state.catalogue, request.app.state.submitted_connectors)
    request_id = request.app.state.store.insert_intake(
        source["id"], "change_key", body.key, new_key=body.new_key,
    )
    return _accepted(request, source, request_id)


@app.post("/v1/change-metadata", status_code=202)
async def change_metadata(
    request: Request,
    body: ChangeMetadataBody,
    source: dict = Depends(authenticated_source),
):
    """Ask the registry to change one item's metadata: `owner` or `project_id` (CHANGEABLE_METADATA); anything else is 422."""
    _check_key(source, body.key, request.app.state.catalogue, request.app.state.submitted_connectors)
    unknown = set(body.metadata) - CHANGEABLE_METADATA
    if unknown:
        raise HTTPException(422, f"metadata field(s) not changeable in this API version: {sorted(unknown)}")
    state = request.app.state
    # The metadata that is stored: a copy of the request's, with the owner replaced by its checked value.
    stored_metadata = dict(body.metadata)
    if "owner" in body.metadata:
        if not isinstance(body.metadata["owner"], str):
            raise HTTPException(422, "owner must be a string")
        # The same owner rule as an upsert: a fixed-owner source may not name an owner, and a source
        # with no fixed owner may name only a configured one. The checked value is the one stored.
        stored_metadata["owner"] = _checked_owner(state.config, source, body.metadata["owner"])
    if "project_id" in body.metadata:
        if not isinstance(body.metadata["project_id"], str):
            raise HTTPException(422, "project_id must be a string")
        _checked_project_id(state.store, body.metadata["project_id"])
    request_id = state.store.insert_intake(
        source["id"], "change_metadata", body.key, metadata=stored_metadata,
    )
    return _accepted(request, source, request_id)


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

@app.get("/v1/status/{request_id}")
async def request_status(
    request: Request,
    request_id: str,
    source: dict = Depends(authenticated_source),
):
    """
    Return how far one request has got, with its admission result and error when it has them.

    A request id that belongs to another source answers 404, the same as an unknown id, so a host
    cannot tell which request ids exist elsewhere.
    """
    row = request.app.state.store.intake_by_id(request_id)
    if row is None or row["source_id"].casefold() != source["id"].casefold():
        raise HTTPException(404, "no such request")
    answer = {field: row[field] for field in STATUS_FIELDS}
    # changed is stored as 0, 1 or NULL (migration 11); the answer carries True, False or None.
    answer["changed"] = None if row["changed"] is None else bool(row["changed"])
    return answer


def _scroll_source_points(
    client: Any, collection_name: str, source_id: str, project_id: str | None = None,
) -> list[dict]:
    """
    Return the payload of every point whose source_id is `source_id`, read from Qdrant page by page.

    `collection_name` is the registry's alias the points are read through. When project_id is given,
    only the points whose project_id is that value are read as well.
    Runs in a worker thread (asyncio.to_thread), because the Qdrant client is synchronous.
    """
    conditions = [FieldCondition(key=FIELD_SOURCE_ID, match=MatchValue(value=source_id))]
    if project_id is not None:
        conditions.append(FieldCondition(key=FIELD_PROJECT_ID, match=MatchValue(value=project_id)))
    scroll_filter = Filter(must=conditions)
    payloads: list[dict] = []
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=collection_name,
            scroll_filter=scroll_filter,
            with_payload=ITEM_PAYLOAD_FIELDS,
            with_vectors=False,
            limit=SCROLL_PAGE_SIZE,
            offset=offset,
        )
        payloads.extend(point.payload for point in points)
        if offset is None:
            return payloads


def group_points_by_key(payloads: list[dict]) -> list[dict]:
    """
    Group point payloads into one item per source_path (the key), sorted by key.

    Each item carries its chunk count, and the values of ITEM_VALUE_FIELDS (content hash, pipeline
    version, owner, project_id, source_type, file_type). The points of one item should share them, so
    each value is the one the item's FIRST point carries.

    When a later point of the same item carries a different value, the first point's value stays, and
    the field's name is listed in the item's `inconsistent` list. The list is empty for an item whose
    points agree. Nothing is dropped: a caller that needs the true value of a mixed item must look at
    the points themselves.

    The registry keeps no per-item table: the items are derived from the points each time, because the
    registry keeps nothing beyond the chunks themselves (design D19).
    """
    items: dict[str, dict] = {}
    # Per item, the field names on which a point disagrees with the first point. Kept apart from the
    # item so the item's shape stays the same for every item.
    disagreeing: dict[str, set[str]] = {}
    for payload in payloads:
        key = payload[FIELD_SOURCE_PATH]
        if key not in items:
            item = {"key": key, "chunk_count": 0}
            for field in ITEM_VALUE_FIELDS:
                item[field] = payload.get(field)
            items[key] = item
            disagreeing[key] = set()
        else:
            for field in ITEM_VALUE_FIELDS:
                if payload.get(field) != items[key][field]:
                    disagreeing[key].add(field)
        items[key]["chunk_count"] += 1

    result = []
    for key, item in items.items():
        item["inconsistent"] = sorted(disagreeing[key])
        result.append(item)
    return sorted(result, key=lambda item: item["key"])


@app.get("/v1/items")
async def list_items(
    request: Request,
    project_id: str | None = Query(default=None),
    source: dict = Depends(authenticated_source),
):
    """
    List this source's items, derived live from the Qdrant points whose source_id is this source.

    With project_id, only the items of that project are listed (GET /v1/items?project_id=...). The commit
    of a notebook and the removal of a project use it to find the managed items of one project.

    Only this source's points are read: the filter carries the authenticated source's id, never a
    value from the request. The project_id is an extra condition on top of that, not a replacement.
    """
    state = request.app.state
    payloads = await asyncio.to_thread(
        _scroll_source_points, state.qdrant_client, state.collection_name, source["id"], project_id,
    )
    return {"items": group_points_by_key(payloads)}


@app.get("/v1/info")
async def info(
    request: Request,
    source: dict = Depends(authenticated_source),
):
    """Return the pipeline version, the accepted file types and the admission limits, from ragnart.yaml."""
    rag = request.app.state.config["rag"]
    admission = rag["admission"]
    return {
        "pipeline_version": CURRENT_PIPELINE_VERSION,
        "accepted_file_types": list(rag["scanner"]["include_extensions"]),
        "admission": {
            "max_text_file_size_bytes": admission["max_text_file_size_bytes"],
            "max_chunks_per_item": admission["max_chunks_per_item"],
            "fffd_ratio_threshold": admission["fffd_ratio_threshold"],
        },
    }


# ---------------------------------------------------------------------------
# Projects (session B2): the store is written here, synchronously
#
# A project is not an item, so it does not go through the intake queue: the store row and its
# tags are written when the request arrives. Three refusals, all 409, checked in this order:
#   1. D21 (one home): a project id homed on another source is refused, so one source can never
#      take over another source's project.
#   2. Project support: only a source whose catalogue entry says projects: true (ragnart/catalogue.py)
#      has project support built in its ingestion; endpoint project support is v0.4. Every other source
#      is refused until then.
#   3. Path (copy guard): a project id registered at another path is refused unless the request says
#      move, so a copy of a notebook folder cannot take over the original's record. The refusal names
#      the registered path.
# ---------------------------------------------------------------------------

def _project_refusal(source: dict, project_id: str, name: str, why: str, **extra) -> JSONResponse:
    """
    The 409 refusal of a project request, logged at WARNING with the source and the project.

    The body keeps the B1 shape: {'refused': True, 'reason': ...}, with any extra keys (the path
    refusal adds registered_path) merged into it. The client reads the refusal as an answer
    (ragnart/endpoint_client.py publish_project), not as a failure.
    """
    logger.warning(
        "refused project request: source=%s project=%s name=%s reason=%s",
        source["id"], project_id, name, why,
    )
    return JSONResponse(status_code=409, content={"refused": True, "reason": why, **extra})


def _unsupported_refusal(source: dict, project_id: str, name: str) -> JSONResponse:
    """The 409 refusal for a source whose project support is not built yet."""
    return _project_refusal(
        source, project_id, name,
        f"project records from {source['id']} are not supported yet: "
        "project support is built for the NAS ingestion only (v0.4)",
    )


def _home_refusal(source: dict, project: dict) -> JSONResponse:
    """The 409 refusal of the D21 gate: the project is homed on another source (or has no home)."""
    home = project["home_source_id"] or "no source"
    name = project["name"] or ""
    return _project_refusal(
        source, project["id"], name,
        f"project {project['id']} ({name}) is homed on {home}; a project has one home (D21)",
    )


def _project_by_id(store: StoreDB, project_id: str) -> dict | None:
    """Return the store row of one project, or None. The id is compared exactly."""
    return next((project for project in store.list_projects() if project["id"] == project_id), None)


def _homed_on_another_source(project: dict, source: dict) -> bool:
    """
    True when a project row is homed on a source other than the requesting one (the D21 gate).

    Source ids are compared case-insensitively. A project with no home (the reserved 'global' row)
    counts as homed elsewhere, so no source can take it over.
    """
    home = project["home_source_id"]
    return home is None or home.casefold() != source["id"].casefold()


@app.post("/v1/projects")
async def publish_project(
    request: Request,
    body: ProjectBody,
    source: dict = Depends(authenticated_source),
):
    """
    Publish one ragnart project from this source: write its store row and replace its tags.

    Refused with 409 when the project id is already homed on another source (D21, checked first),
    or when project support is not built for the source. Refused with 422 when the id is the
    reserved 'global', when the name contains '/' or ':' (design §14 D45), or when the owner does not pass
    _checked_owner. Refused with 409 when the name is already held by a different project id: names are
    unique case-insensitively (migration 4 of ragnart/store.py). On success the store matches the request.
    Re-publishing the same project from the same source updates it (upsert, idempotent).
    """
    if body.id == GLOBAL_PROJECT_ID:
        raise HTTPException(422, f"project id {GLOBAL_PROJECT_ID!r} is reserved")
    store = request.app.state.store
    # D21 first: a project homed elsewhere is refused whatever the source's project support.
    existing = _project_by_id(store, body.id)
    if existing is not None and _homed_on_another_source(existing, source):
        return _home_refusal(source, existing)
    if not has_projects(request.app.state.catalogue, source["id"]):
        return _unsupported_refusal(source, body.id, body.name)
    # A name names the project in scope terms (name:<name>), so it may not carry their separators.
    if not project_name_is_valid(body.name):
        raise HTTPException(422, f"project name {body.name!r} may not contain '/' or ':' (design §14 D45)")
    # A name held by another project is refused: two projects may not share one name, in any letter case.
    holder = store.project_by_name(body.name)
    if holder is not None and holder["id"] != body.id:
        return _project_refusal(
            source, body.id, body.name,
            f"project name {body.name!r} is already held by project {holder['id']!r} (names are unique)",
        )
    # A project registered at another path is refused unless the request says it moved (the copy guard).
    if existing is not None and body.path is not None and existing["path"] is not None:
        if existing["path"] != body.path and not body.move:
            return _project_refusal(
                source, body.id, body.name,
                f"project {body.id} ({body.name!r}) is registered at {existing['path']!r}, not at "
                f"{body.path!r}; send move: true for a move, nothing for a copy",
                registered_path=existing["path"],
            )
    checked_owner = _checked_owner(request.app.state.config, source, body.owner)

    # The project row and its tags are written in turn. Both writes are idempotent, so a failure
    # between them is repaired by the next publish of the same project.
    store.upsert_project(body.id, body.path, body.name, checked_owner, source["id"])
    store.replace_project_tags(body.id, body.tags)
    logger.info("published project %s from source %s", body.id, source["id"])
    return {"published": True, "id": body.id}


@app.post("/v1/projects/remove")
async def remove_project(
    request: Request,
    body: ProjectRemoveBody,
    source: dict = Depends(authenticated_source),
):
    """
    Remove one ragnart project that this source homes: its row, tags, references and grants.

    404 when no such project exists. 409 when the project is homed on another source or is the
    reserved 'global' (D21, checked first), or when project support is not built for the source. Items attached to the project are not
    touched here; the sync re-attaches them in the same run.
    """
    store = request.app.state.store
    existing = _project_by_id(store, body.id)
    # D21 first, then project support, then existence.
    if existing is not None and _homed_on_another_source(existing, source):
        return _home_refusal(source, existing)
    if not has_projects(request.app.state.catalogue, source["id"]):
        return _unsupported_refusal(source, body.id, "")
    if existing is None:
        raise HTTPException(404, f"no project {body.id!r} in the store")
    store.remove_project(body.id)
    logger.info("removed project %s from source %s", body.id, source["id"])
    return {"removed": True, "id": body.id}


@app.post("/v1/projects/missing")
async def mark_project_missing(
    request: Request,
    body: ProjectMissingBody,
    source: dict = Depends(authenticated_source),
):
    """
    Mark one registered project as not found by its marker: set its missing_since to now, once.

    The project is kept (tombstoned) until the grace period is over, when the sync removes it with
    POST /v1/projects/remove (docs/RAGNART-design.md §4.5, "Marker guards"). A project already marked keeps its
    first time. A later publish of the project, the marker found again, clears the mark.

    The same checks as POST /v1/projects/remove, in the same order: 409 when the project is homed on another
    source or is the reserved 'global' (D21), 409 when project support is not built for the source, 404 when the
    store holds no such project.
    """
    store = request.app.state.store
    existing = _project_by_id(store, body.id)
    # D21 first, then project support, then existence.
    if existing is not None and _homed_on_another_source(existing, source):
        return _home_refusal(source, existing)
    if not has_projects(request.app.state.catalogue, source["id"]):
        return _unsupported_refusal(source, body.id, "")
    if existing is None:
        raise HTTPException(404, f"no project {body.id!r} in the store")
    store.set_project_missing_since(body.id, datetime.now(timezone.utc).isoformat())
    logger.info("marked project %s missing from source %s", body.id, source["id"])
    return {"missing": True, "id": body.id}
