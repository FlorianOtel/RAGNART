"""
Submit half of the NAS ingestion side (v0.3 session B2): carries a SyncPlan out as ingestion API requests.

The registry is the only writer of the index. The NAS side (sources nas, claude-linux-shared-nfs and
opencode-k11) therefore submits every change through the ingestion API, with one RegistryClient per source id,
and keeps its own state database (rag_state.db) as the record of what it has submitted.

submit_plan() sends every change instead. It keeps the same order and the same crash-safety reasoning,
rewritten for requests. Each step is safe to repeat after a crash, and the state changes only once the
registry has accepted the request the change depends on:

1. Projects. Each marker is published, each newly missing project is marked (POST /v1/projects/missing), then each
   removal whose grace period is over is sent. The registry writes its store row
   synchronously, so the project exists when its answer comes back. A project the registry refuses or cannot
   be reached for is logged and skipped. Its items are unaffected: every item is 'global'.
   A removal first deletes the project's managed items (its ragnart:// keys, found with
   GET /v1/items?project_id=...), and removes the project row only once every one of those deletes is
   accepted. A failed managed delete therefore keeps the project registered, so the next run's plan lists
   the same removal again and retries both. Plain NAS files are never deleted here: the planner re-attaches
   them (design §10.6 R15, docs/RAGNART-design.md §4.5).
2. Moves. change_key is sent first. Only after the registry accepts it is the scan's pending row at the new
   key deleted and the completed row renamed. A crash between the two leaves the move to be detected
   again on the next run: the old file is still gone, the new one is still pending, and change_key is
   sent again. Nothing is re-embedded in either case.
3. Reappeared rows: local only. missing_since is cleared.
4. Newly missing rows: local only. missing_since is set (the first time only). Their points are kept.
5. Purge. delete is sent for each row whose grace period is over. The row is removed only after the registry
   accepts the delete. A delete the registry accepts but later loses is repaired by reconciliation, which
   deletes a registry item with no local row.
6. Stale rows: local only. Any registry points they still have are removed by the orphan rule on the next run.
7. Attachment. change_metadata(project_id) is sent. The row's project_id is set after acceptance.
8. Upserts. Every pending row is submitted last, so each project it names exists (step 1) and each
   move has happened first (step 2). A file is uploaded as bytes. A claude or opencode session is
   rendered to text and sent as text. An accepted request marks the row 'processing' with its request
   id, so the status poll (ragnart/sync_poll.py) can follow it on the next run. An uploaded file's
   size, MD5 and hash time are recorded on the row at the same acceptance (see _send_item).

Outcomes of one upsert:
  - accepted by the registry: the row is 'processing', with its request id. Its launch_dir (sessions) and
    project_id are stored now, because attachment reads them from the row before the registry has finished.
    An uploaded file's size, MD5 and hash time are stored too.
  - refused at the door as too large (413): an admission refusal, so the item will never be accepted as
    it is. The item's old points are deleted first, as the registry would do itself for an item it ignores.
    Then the row is 'ignored', with the registry's reason. If that delete fails, the row stays pending and the
    next run tries again. This mirrors ragnart/endpoint.py for the same status.
  - refused as a bad request (422): a request error, such as an owner sent to a fixed-owner source. It is
    not an admission decision, so nothing is deleted and the row is NOT ignored. The row stays pending,
    an ERROR is logged with the registry's detail, and the run goes on. An operator must fix the cause.
  - any other registry failure, including a transport error: the row stays pending. The next run retries it.
    No attempt is counted, because the registry never saw the request.
  - the item itself could not be read or rendered (a file that vanished, a claude session that does not
    parse): the row is 'failed' with the reason, so the retry rule of ragnart/state.py applies.
  - an OpenCode session that cannot be read now (the OpenCode server is down, or its password is
    missing): the row stays pending, because the server's state is not the item's fault.

Outcomes of one project removal (step 1):
  - every managed item of the project is accepted for deletion, and the removal is accepted (or the registry
    already has no such project, 404): counted as project_removed, with managed_items_deleted per item.
  - a managed item is refused or cannot be sent, or the item listing fails: counted as
    managed_item_delete_failed, logged at ERROR, and the project row is kept for the next run.
  - the removal is refused by the registry (409) or cannot be sent: counted as project_refused or
    project_failed, as before. The managed items already deleted stay deleted.

Source of each request: the source the row's key belongs to (ragnart/catalogue.py source_id_for_key). The
owner is the row's owner, which the scanner set from the configured root. It is always sent, because the three NAS-side sources must have no fixed owner in the store.
check_nas_sources_have_no_fixed_owner() refuses to run when one has, before anything is sent.

Dependencies: httpx (through ragnart.endpoint_client), the chat renderers (ragnart.chat_render, docling-free),
and the state and store modules. No qdrant_client, docling or embedder is loaded. The import contract is
enforced by tests/test_ingestion_side_imports.py.
"""

from __future__ import annotations

import logging
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .catalogue import CONNECTOR_FILESYSTEM, single_source_id, source_id_for_key, source_ids
from .chat_render import ParsedChat, _parse_opencode_session, parse_claude_chat_turns, render_claude_text
from .endpoint_client import RegistryClient, RegistryError
from .hashing import hash_file
from .store import StoreDB
from .schema import (
    GLOBAL_PROJECT_ID,
    OPENCODE_KEY_PREFIX,
    RAGNART_KEY_PREFIX,
)
from .state import StateDB
from .sync_plan_core import REASON_GRACE_EXPIRED, SyncPlan

logger = logging.getLogger(__name__)

# The sources the NAS side submits for are every source of the registry's catalogue (config["sources"]).
# submit_plan() needs a client for each of them. The filesystem source's id is single_source_id(catalogue,
# CONNECTOR_FILESYSTEM), which is also where projects are submitted.

# 413: the registry refused the item as too large for its cap. This is an admission decision: the item will
# never be accepted as it is. The same status ragnart/endpoint.py treats as a refused upsert.
ADMISSION_REFUSED = 413

# 422: the registry refused the request itself, because it is malformed or does not match the source's
# configuration (for example, an owner sent to a source with a fixed owner). The item is not judged,
# so nothing is deleted and the row is not ignored. The request is simply not accepted, and it is
# sent again on the next run until the cause is fixed.
REQUEST_REFUSED = 422

# A registry failure of any kind: the registry's own RegistryError (a status answer), or a transport error (no answer).
REGISTRY_ERRORS = (httpx.HTTPError, RegistryError)

CLAUDE_KEY_PREFIX = "claude-session://"

# The OpenCode server address when rag.opencode_api_url is not set.
DEFAULT_OPENCODE_API_URL = "http://localhost:4096"


def _iso_utc(last_modified: float) -> str:
    """The row's last_modified (UNIX seconds) as an ISO-8601 UTC string, the form stored as modified_at."""
    return datetime.fromtimestamp(last_modified, tz=timezone.utc).isoformat()


def check_nas_sources_have_no_fixed_owner(store_db: StoreDB, catalogue: dict) -> None:
    """
    Refuse to submit when a NAS-side source has a fixed owner in the store.

    submit_plan() sends each item with its own owner. The registry accepts an owner only for a source with
    no fixed owner (ragnart/ingest_api.py _checked_owner) and answers 422 otherwise. With a fixed owner
    set, every upload would be refused, so the run is stopped here instead, before any request is sent.

    The sources checked are those of the catalogue. A source that is not in the store is not checked here,
    because the registry refuses a request from an unknown source on its own.

    Raises:
        RuntimeError: at least one NAS-side source has a non-NULL owner. The message names each one.
    """
    fixed = []
    for source_id in source_ids(catalogue):
        source = store_db.source_by_id(source_id)
        if source is not None and source["owner"] is not None:
            fixed.append(f"{source['id']} (fixed owner {source['owner']!r})")
    if fixed:
        raise RuntimeError(
            "refusing to submit: the NAS-side source(s) have a fixed owner in the store, so the registry "
            "would refuse every per-item owner: " + ", ".join(fixed)
            + ". Correct the store so that these sources have no fixed owner, then run again."
        )


# ---------------------------------------------------------------------------
# Steps 1 to 7
# ---------------------------------------------------------------------------

def _delete_managed_items(project_id: str, nas: RegistryClient, counts: Counter) -> bool:
    """
    Delete the ragnart:// items of a project that is being removed. Returns True when none is left undeleted.

    The items are listed with GET /v1/items?project_id=..., and only the keys that start with
    RAGNART_KEY_PREFIX are deleted. A plain NAS file can carry the same project id, because the planner
    re-attaches such files when their project goes. Those files are not managed items and stay.

    Returns False when the listing fails or any delete is not accepted. The caller then keeps the project
    row, so the next run plans the same removal again and retries these deletes (see _submit_projects).
    """
    try:
        listing = nas.items(project_id=project_id)
    except REGISTRY_ERRORS as exc:
        counts["managed_item_delete_failed"] += 1
        logger.error(
            "project %s: its items could not be listed; the project is kept and its removal retried next run: %s",
            project_id, exc,
        )
        return False

    all_deleted = True
    for item in listing:
        key = item["key"]
        if not key.startswith(RAGNART_KEY_PREFIX):
            continue
        try:
            nas.delete(key)
        except REGISTRY_ERRORS as exc:
            counts["managed_item_delete_failed"] += 1
            all_deleted = False
            logger.error(
                "project %s: managed item %s not deleted; the project is kept and its removal retried next run: %s",
                project_id, key, exc,
            )
            continue
        counts["managed_items_deleted"] += 1
        logger.info("project %s: deleted managed item %s", project_id, key)
    return all_deleted


def _submit_projects(plan: SyncPlan, nas: RegistryClient, counts: Counter) -> None:
    """
    Step 1. Publish each marker, mark each newly missing project, then remove each project whose grace period is over.
    Failures are logged and skipped.

    A marker not found is first marked (POST /v1/projects/missing, missing_since set once), and removed only after the
    grace period (docs/RAGNART-design.md §4.5, "Marker guards"). A marker found again is published, which clears
    the mark.

    A removal deletes the project's managed items first, and removes the row only when all of them are
    accepted (_delete_managed_items). This ordering is what lets a failed item delete be retried: a removed
    project would never be planned again.

    Each publish passes move=True: the scanner has already adjudicated a marker that sits at a new path
    (a move) from a copy, so the registry takes the planned path as the project's new registered path.
    """
    for marker in plan.project_upserts:
        try:
            answer = nas.publish_project(
                marker["id"], marker["name"], path=marker["path"],
                owner=marker["owner"], tags=marker["tags"], move=True,
            )
        except REGISTRY_ERRORS as exc:
            counts["project_failed"] += 1
            logger.error("project %s not published (the registry failed; retried next run): %s", marker["id"], exc)
            continue
        if answer.get("refused"):
            counts["project_refused"] += 1
            logger.warning("project %s refused by the registry: %s", marker["id"], answer.get("reason"))
        else:
            counts["project_published"] += 1
            logger.info("project %s published from %s", marker["id"], marker["path"])

    for project_id in plan.project_newly_missing:
        try:
            nas.mark_project_missing(project_id)
        except REGISTRY_ERRORS as exc:
            counts["project_failed"] += 1
            logger.error("project %s not marked missing (the registry failed; retried next run): %s", project_id, exc)
        else:
            counts["project_marked_missing"] += 1
            logger.info("project %s marked missing (marker not found; kept until the grace period is over)", project_id)

    for project_id in plan.project_removals:
        if not _delete_managed_items(project_id, nas, counts):
            # The project row stays, so the next run plans this removal again.
            continue
        try:
            nas.remove_project(project_id)
        except RegistryError as exc:
            if exc.status_code == 404:
                # Already gone on the registry: the removal is done.
                counts["project_removed"] += 1
                logger.info("project %s was already absent from the registry", project_id)
            else:
                counts["project_refused"] += 1
                logger.warning("project %s removal refused by the registry: %s", project_id, exc.detail)
        except httpx.HTTPError as exc:
            counts["project_failed"] += 1
            logger.error("project %s not removed (the registry failed; retried next run): %s", project_id, exc)
        else:
            counts["project_removed"] += 1
            logger.info("Project removed (marker no longer found): %s", project_id)


def _submit_moves(
    plan: SyncPlan, state_db: StateDB, clients: dict[str, RegistryClient], catalogue: dict, counts: Counter,
) -> None:
    """
    Step 2. change_key first. The local rename follows only once the registry accepts the request.

    The move target must already have its pending row. That is checked before
    anything is sent, so no request is made for a move the local state cannot record.
    """
    pending_paths = {row["file_path"] for row in state_db.pending_rows()}
    # A move is always a filesystem move, so it goes to the one filesystem source of the catalogue.
    filesystem_client = clients[single_source_id(catalogue, CONNECTOR_FILESYSTEM)]
    for old_path, new_path in plan.moves.items():
        if new_path not in pending_paths:
            # The scan queued new_path as pending just before this step. Without that row the move
            # cannot be recorded, so stop rather than guess.
            raise RuntimeError(f"move target has no pending row, refusing to move: {new_path}")
        try:
            filesystem_client.change_key(old_path, new_path)
        except REGISTRY_ERRORS as exc:
            counts["move_failed"] += 1
            logger.warning("move %s -> %s not sent (retried next run): %s", old_path, new_path, exc)
            continue
        # Accepted. The pending row at the new key goes, and the completed row takes its place.
        last_modified = state_db.delete_pending_row(new_path)
        state_db.rename_key(old_path, new_path, last_modified, origin_path=new_path)
        counts["moved"] += 1
        logger.info("Moved %s -> %s (content unchanged, no re-embed)", old_path, new_path)


def _submit_local_tombstones(
    plan: SyncPlan, state_db: StateDB, now_iso: str, catalogue: dict, counts: Counter,
) -> None:
    """Steps 3, 4 and 6. These change the local state only, and need no request."""
    for path in plan.reappeared:
        state_db.clear_missing(path)
        counts["reappeared"] += 1
        logger.info("Reappeared, tombstone cleared: %s", path)

    for path in plan.newly_missing:
        state_db.mark_missing(path, now_iso)
        counts["newly_missing"] += 1
        logger.info(
            "Tombstoned (%s), points kept until the grace period ends: %s",
            plan.reasons.get(path, "gone"), path,
        )

    for path in plan.stale_rows:
        logger.info("Queue row removed (%s): %s", plan.reasons.get(path, "gone"), path)
    for path in plan.stale_rows:
        _release_session(state_db, source_id_for_key(path, catalogue), path)
    if plan.stale_rows:
        state_db.purge_deleted(plan.stale_rows)
        counts["stale_removed"] += len(plan.stale_rows)


def _submit_purges(
    plan: SyncPlan, state_db: StateDB, clients: dict[str, RegistryClient], catalogue: dict, counts: Counter,
) -> None:
    """Step 5. delete is sent first. The row is removed only once the registry accepts it."""
    if not plan.purge_ready:
        return
    tombstones = state_db.tombstoned_rows()
    for path in plan.purge_ready:
        details = tombstones[path]
        try:
            clients[source_id_for_key(path, catalogue)].delete(path)
        except REGISTRY_ERRORS as exc:
            counts["purge_failed"] += 1
            logger.warning("purge of %s not sent (retried next run): %s", path, exc)
            continue
        _release_session(state_db, source_id_for_key(path, catalogue), path)
        state_db.purge_deleted([path])
        counts["purged"] += 1
        logger.info(
            "purged %s chunks=%s reason=%s missing_since=%s",
            path, details["chunk_count"], REASON_GRACE_EXPIRED, details["missing_since"],
        )


def _submit_attachments(
    plan: SyncPlan, state_db: StateDB, clients: dict[str, RegistryClient], catalogue: dict, counts: Counter,
) -> None:
    """Step 7. change_metadata(project_id) first. The local project_id is set once the registry accepts it."""
    for path, project_id in plan.attachment_changes.items():
        try:
            clients[source_id_for_key(path, catalogue)].change_metadata(path, project_id=project_id)
        except REGISTRY_ERRORS as exc:
            counts["attach_failed"] += 1
            logger.warning("re-attach of %s to %s not sent (retried next run): %s", path, project_id, exc)
            continue
        state_db.set_project_id(path, project_id)
        counts["attached"] += 1
    if plan.attachment_changes:
        logger.info("Re-attached %d item(s)", len(plan.attachment_changes))


# ---------------------------------------------------------------------------
# Step 8: upserts
# ---------------------------------------------------------------------------

def _claim_session(state_db: StateDB, source_id: str, key: str, parsed: ParsedChat) -> None:
    """
    Record a session's turns, and force pending every row whose rendered text the ownership change makes stale.

    A shared message id belongs to the session its copies name as the writer, found by the three-step rule of
    ragnart/message_owner.py (design §4.2, D11). Forced rows are the other sessions whose owned turns change, and
    this session when it does not own every id it carries. They are forced at the moment of recording, not after the
    send, so a send that fails cannot lose the force: the next run re-sends them. A session is always recorded, even
    with no message id, so it is not parsed again for the backfill.
    """
    for changed in state_db.record_session_turns(
        source_id, key, parsed.first_turn_at, parsed.message_origins, parsed.named_sessions,
    ):
        state_db.force_pending(changed)
    if parsed.message_ids and state_db.owned_message_ids(source_id, key, parsed.message_ids) != set(parsed.message_ids):
        state_db.force_pending(key)


def _backfill_session_ownership(state_db: StateDB, catalogue: dict, counts: Counter) -> None:
    """
    Record every claude session the message table does not know yet, before any row is submitted (design §4.2, D11).

    A session indexed before the table existed is not rendered again while its file is unchanged, so the submit
    path would never record it. All such sessions are recorded here first, and only then is the rendering
    decided: the forced rows are submitted in this same run, with the final owners of the run.
    A session whose origin file is gone is left alone.
    """
    for row in state_db.claude_session_rows():
        key = row["file_path"]
        source_id = source_id_for_key(key, catalogue)
        if state_db.has_first_turn(source_id, key) or not os.path.isfile(row["origin_path"]):
            continue
        _claim_session(state_db, source_id, key, parse_claude_chat_turns(Path(row["origin_path"])))
        counts["ownership_recorded"] += 1


def _release_session(state_db: StateDB, source_id: str, key: str) -> None:
    """
    Drop a removed claude session from the message table, and force pending the sessions that regain its turns.

    Called once the removal is accepted (purge) or the row is dropped as stale. Other keys are left alone.
    """
    if not key.startswith(CLAUDE_KEY_PREFIX):
        return
    for successor in state_db.forget_session(source_id, key):
        state_db.force_pending(successor)


def _send_item(
    row: dict,
    client: RegistryClient,
    oc_api_url: str,
    oc_password_env_file: str | None,
    state_db: StateDB,
    source_id: str,
) -> tuple[dict, str | None, tuple[int, str, str] | None]:
    """
    Render (for a session) and send one pending row. Every item is sent with project_id 'global'.

    Returns (the registry's answer, launch_dir, fingerprint):
      - launch_dir is the session's launch directory, or None for a file. It is recorded on the row, but
        no longer decides the item's project.
      - fingerprint is (size_bytes, content_hash, hashed_at) for an uploaded file, and None for a session.
        The caller stores it when the registry accepts the request.

    A file is uploaded as its bytes, read from origin_path (the file the scan found) or from the key.
    Its file type is the suffix of the key. A session is rendered with the chat parser of
    ragnart/chat_render.py, and sent as text with its chat metadata.
    """
    key = row["file_path"]
    modified_at = _iso_utc(row["last_modified"])

    if key.startswith(CLAUDE_KEY_PREFIX):
        # The key is a session identity, not a path. The real .jsonl is origin_path. The session keeps only the
        # turns it owns (design §4.2, D11). Its metadata is the file's, and an empty result is sent as an empty session.
        origin = row["origin_path"]
        if not origin:
            raise RuntimeError(f"claude-session key with no origin_path recorded: {key}")
        parsed = parse_claude_chat_turns(Path(origin))
        _claim_session(state_db, source_id, key, parsed)
        text = render_claude_text(parsed, state_db.owned_message_ids(source_id, key, parsed.message_ids))
        answer = client.upsert_text(
            key, text, metadata=parsed.metadata, modified_at=modified_at,
            owner=row["owner"], project_id=GLOBAL_PROJECT_ID,
        )
        return answer, parsed.launch_dir, None

    if key.startswith(OPENCODE_KEY_PREFIX):
        text, metadata, launch_dir = _parse_opencode_session(key, oc_api_url, oc_password_env_file)
        answer = client.upsert_text(
            key, text, metadata=metadata, modified_at=modified_at,
            owner=row["owner"], project_id=GLOBAL_PROJECT_ID,
        )
        return answer, launch_dir, None

    # A NAS file.
    file_type = Path(key).suffix.lstrip(".").lower()
    source_path = row["origin_path"] or key

    # The fingerprint is the size and MD5 of the file, taken with the same function the scanner uses
    # (ragnart/hashing.py hash_file). The client streams the file itself (ragnart/endpoint_client.py
    # upsert_bytes), so the hash comes from a read made just before the send, not from the stream.
    # If the file changes in between, its mtime is newer than the row's last_modified, so the next scan
    # queues it again and the fingerprint is taken afresh.
    size_bytes, content_hash = hash_file(source_path)
    hashed_at = datetime.now(timezone.utc).isoformat()
    answer = client.upsert_bytes(
        source_path, key, file_type, modified_at=modified_at,
        owner=row["owner"], project_id=GLOBAL_PROJECT_ID,
    )
    return answer, None, (size_bytes, content_hash, hashed_at)


def _refuse_at_door(key: str, client: RegistryClient, state_db: StateDB, exc: RegistryError, counts: Counter) -> None:
    """
    The registry refused the upsert at the door as too large (413). Delete the item's old points, then mark the row ignored.

    Only ADMISSION_REFUSED reaches here. A 422 is a request error and is handled in _submit_upserts,
    without a delete. The delete goes first, so a file that became too large does not keep its old text
    searchable. If the delete fails the row stays pending, and the next run tries the upsert again.
    """
    try:
        client.delete(key)
    except REGISTRY_ERRORS as delete_exc:
        counts["refused_delete_failed"] += 1
        logger.warning("%s refused, but its old points could not be deleted (retried next run): %s", key, delete_exc)
        return
    state_db.mark_ignored(key, str(exc.detail))
    counts["refused"] += 1
    logger.info("refused by the registry %s: %s", key, exc.detail)


def _submit_upserts(
    state_db: StateDB,
    clients: dict[str, RegistryClient],
    config: dict,
    counts: Counter,
    only_keys: frozenset[str] | None = None,
) -> None:
    """
    Step 8. Send every pending row, oldest first. Outcomes are as described in the module docstring.

    only_keys: when given, only the pending rows with these keys are sent (the --resubmit-older-only run).
    """
    rag_cfg = config.get("rag", {})
    oc_api_url = rag_cfg.get("opencode_api_url", DEFAULT_OPENCODE_API_URL)
    oc_password_env_file = config.get("opencode", {}).get("password_env_file")
    catalogue = config["sources"]

    for row in state_db.pending_rows():
        key = row["file_path"]
        if only_keys is not None and key not in only_keys:
            continue
        client = clients[source_id_for_key(key, catalogue)]
        try:
            answer, launch_dir, fingerprint = _send_item(
                row, client, oc_api_url, oc_password_env_file, state_db, source_id_for_key(key, catalogue),
            )
        except RegistryError as exc:
            if exc.status_code == ADMISSION_REFUSED:
                _refuse_at_door(key, client, state_db, exc, counts)
            elif exc.status_code == REQUEST_REFUSED:
                # A request error, not a decision on the item: nothing is deleted and the row is not
                # ignored. The row stays pending, and the ERROR line names the cause for the operator.
                counts["request_error"] += 1
                logger.error("%s refused by the registry as a bad request (422), left pending: %s", key, exc.detail)
            else:
                counts["registry_error"] += 1
                logger.warning("%s not accepted by the registry (retried next run): %s", key, exc)
            continue
        except httpx.HTTPError as exc:
            counts["transport"] += 1
            logger.warning("%s not sent, the registry was unreachable (retried next run): %s", key, exc)
            continue
        except (OSError, RuntimeError, ValueError) as exc:
            if key.startswith(OPENCODE_KEY_PREFIX):
                # OpenCode server down or misconfigured: not the item's fault, so it stays pending.
                counts["opencode_unavailable"] += 1
                logger.warning("%s not read from OpenCode (retried next run): %s", key, exc)
            else:
                state_db.mark_failed(key, str(exc))
                counts["render_failed"] += 1
                logger.error("%s could not be read or rendered: %s", key, exc)
            continue

        if key.startswith(CLAUDE_KEY_PREFIX) or key.startswith(OPENCODE_KEY_PREFIX):
            state_db.set_launch_dir(key, launch_dir)
        state_db.set_project_id(key, GLOBAL_PROJECT_ID)
        if fingerprint is not None:
            # An uploaded file: the size and MD5 of the bytes the registry accepted, for the row's fingerprint columns.
            state_db.set_fingerprint(key, *fingerprint)
        state_db.mark_processing(key, request_id=answer["request_id"])
        counts["submitted"] += 1
        logger.info("submitted %s (request %s)", key, answer["request_id"])


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def submit_plan(
    plan: SyncPlan,
    state_db: StateDB,
    store_db: StoreDB,
    clients: dict[str, RegistryClient],
    config: dict,
    now_iso: str,
    upsert_keys: frozenset[str] | None = None,
) -> Counter:
    """
    Carry out a plan through the ingestion API. Returns how many of each outcome there were.

    Args:
        plan:        The SyncPlan from build_sync_plan(). Read only.
        upsert_keys: None (the default) sends every pending row, as a normal run does. A set sends only the pending
                     rows with these keys (the --resubmit-older-only run passes the rows it just re-queued).
        state_db:    The NAS side's rag_state.db. Written after each accepted request.
        store_db: The store, opened for reading. It is read only by check_nas_sources_have_no_fixed_owner.
                     Nothing is written to it here.
        clients:     One RegistryClient per source id of config["sources"] (the catalogue).
        config:      The full ragnart.yaml dict. Reads sources (the catalogue), rag.opencode_api_url and
                     opencode.password_env_file.
        now_iso:     The run's time, ISO-8601 UTC. Written to missing_since.

    Raises:
        ValueError:   a source has no client. Nothing is sent.
        RuntimeError: a NAS-side source has a fixed owner in the store (see
                      check_nas_sources_have_no_fixed_owner). Nothing is sent.
        RuntimeError: a move's target has no pending row. Nothing is sent for that move, and the steps
                      before it have already run.
    """
    catalogue = config["sources"]
    missing = [source for source in source_ids(catalogue) if source not in clients]
    if missing:
        raise ValueError(f"no RegistryClient for source(s): {', '.join(missing)}")
    # Checked before any request, because every upload carries an owner that a fixed-owner source refuses.
    check_nas_sources_have_no_fixed_owner(store_db, catalogue)

    # Projects are submitted through the filesystem source, the only one whose catalogue entry can hold them.
    filesystem_id = single_source_id(catalogue, CONNECTOR_FILESYSTEM)
    counts: Counter = Counter()
    _submit_projects(plan, clients[filesystem_id], counts)
    _submit_moves(plan, state_db, clients, catalogue, counts)
    _submit_local_tombstones(plan, state_db, now_iso, catalogue, counts)
    _submit_purges(plan, state_db, clients, catalogue, counts)
    _submit_attachments(plan, state_db, clients, catalogue, counts)
    _backfill_session_ownership(state_db, catalogue, counts)
    _submit_upserts(state_db, clients, config, counts, only_keys=upsert_keys)
    return counts
