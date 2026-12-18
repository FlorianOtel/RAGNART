"""
Rendering of Claude Code and OpenCode sessions into searchable text.

Moved here verbatim from ragnart/ingest.py (v0.3 session B1) so that the ingestion side
can render chat sessions without importing docling, qdrant_client or the embedder.
ragnart/ingest.py imports the two parsers back, so existing callers keep working.

Each parser returns (text, metadata, launch_dir). Nothing in this module writes to
SQLite or Qdrant. Its imports are limited to the light modules: opencode_client
(HTTP and password reads), scanner (the .claude directory lookup) and schema (field names).
"""

from __future__ import annotations

import functools
import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .opencode_client import get_json, load_password
from .scanner import claude_dot_claude_dir
from .turn_time import normalize_turn_timestamp
from .schema import FIELD_PROJECT, FIELD_SESSION_ID, FIELD_SESSION_TITLE

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Claude Code session titles
# ---------------------------------------------------------------------------

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


@functools.lru_cache(maxsize=8)
def _build_title_map(dot_claude_dir: Path) -> dict[str, str]:
    """Walk ~/.claude/chats/ symlinks → {realpath: human_title}.
    Excludes UUID-named symlinks (auto-created by Claude Code, not user-chosen).
    Returns {} if chats dir absent or inaccessible.
    """
    chats_dir = dot_claude_dir / "chats"
    if not chats_dir.is_dir():
        return {}
    title_map: dict[str, str] = {}
    try:
        for category in chats_dir.iterdir():
            if not category.is_dir():
                continue
            for f in category.iterdir():
                if f.suffix != ".jsonl" or not f.is_symlink():
                    continue
                if _UUID_RE.match(f.stem):
                    continue
                try:
                    title_map[str(f.resolve())] = f.stem
                except OSError:
                    continue
    except OSError as exc:
        logger.warning("_build_title_map: cannot scan %s: %s", chats_dir, exc)
    return title_map


def _synthesize_title(path: Path, max_chars: int = 60) -> str:
    """Derive a title from the first non-empty, non-command user message.
    Falls back to path.stem (UUID) on any failure.
    """
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return path.stem
    for raw in lines:
        try:
            entry = json.loads(raw.strip())
        except (json.JSONDecodeError, ValueError):
            continue
        if entry.get("type") != "user" or entry.get("isMeta"):
            continue
        content = (entry.get("message") or {}).get("content", "")
        if isinstance(content, str):
            text = content.strip()
        elif isinstance(content, list):
            text = " ".join(
                b.get("text", "").strip()
                for b in content
                if isinstance(b, dict) and b.get("type") == "text"
            )
        else:
            text = ""
        if not text or text.startswith("<"):
            continue
        title = text.replace("\n", " ").strip()[:max_chars]
        if len(text) > max_chars:
            title += "..."
        return title
    return path.stem


# ---------------------------------------------------------------------------
# Claude Code session transcripts
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ChatTurn:
    """
    One rendered turn of a Claude Code transcript.

    message_id is the JSONL line's `uuid`, or "" when the line has none (older transcripts). A turn with no
    id is never shared with another session, so it is always rendered (design §4.2, D11).

    origin_session is the uuid the line names as its session: its `session_id`, else its `requestSessionId`, else "".
    A forked session's copied turns keep the uuid of the session that first wrote them, so this names the writer
    of a shared turn (ragnart/message_owner.py). It is not rendered.
    """

    message_id: str
    timestamp: str
    line: str
    origin_session: str = ""


@dataclass(frozen=True)
class ParsedChat:
    """
    A Claude Code transcript read once: its turns, and the header fields the rendering uses.

    metadata and launch_dir describe the file as a whole. A file with no turns has metadata {} and
    launch_dir None, which is what _parse_claude_chat has always returned for it.
    """

    session_id: str
    cwd: str
    timestamp: str
    model: str
    git_branch: str
    version: str
    turns: tuple[ChatTurn, ...]
    metadata: dict
    launch_dir: str | None

    @property
    def message_ids(self) -> tuple[str, ...]:
        """The distinct non-empty message ids of the turns, in file order."""
        return tuple(dict.fromkeys(turn.message_id for turn in self.turns if turn.message_id))

    @property
    def first_turn_at(self) -> str:
        """
        The earliest turn time, normalised to UTC (ragnart/turn_time.py), or "" when no turn has a usable one.

        Unparseable timestamps are skipped, as missing ones are (design §4.2, D11).
        """
        stamps = [normalize_turn_timestamp(turn.timestamp) for turn in self.turns]
        stamps = [stamp for stamp in stamps if stamp]
        return min(stamps) if stamps else ""

    @property
    def message_origins(self) -> dict[str, str]:
        """
        Each distinct message id of the turns, with the origin session its copies name (design §4.2, D11).

        When several lines carry one id, the smallest non-empty origin is kept, so the value does not depend on the
        line order. An id whose lines name no session maps to "".
        """
        origins: dict[str, str] = {}
        for turn in self.turns:
            if not turn.message_id:
                continue
            current = origins.get(turn.message_id, "")
            candidates = [value for value in (current, turn.origin_session) if value]
            origins[turn.message_id] = min(candidates) if candidates else ""
        return origins

    @property
    def named_sessions(self) -> tuple[str, ...]:
        """Every session uuid the turns name, the session's own uuid included, sorted and distinct (design §4.2, D11)."""
        return tuple(sorted({turn.origin_session for turn in self.turns if turn.origin_session}))


def _claude_session_title(path: Path) -> str:
    """
    The session title of a transcript, as the registry's title map or the first user message gives it.

    Subagent transcripts are titled after their parent session, with " [subagent]" appended.
    """
    # Not in the Claude Code layout (e.g. a plain notes.jsonl on the NAS). There is no `.claude` directory
    # or parent session to look up, so the synthesized title is the only title. This is what such a file got
    # before the Claude Code re-key.
    if "projects" not in path.parts:
        return _synthesize_title(path)
    # The .claude directory is found by anchoring on the `projects` component, so the same code handles main
    # sessions, direct subagents and workflow-depth subagents.
    dot_claude_dir = claude_dot_claude_dir(path)
    if "subagents" in path.parts:
        # Subagent path: .../projects/<mangled>/<uuid>/subagents/[workflows/wf_X/]agent-xxx.jsonl
        # The parent session is <mangled>/<uuid>.jsonl, whatever the depth below <uuid>.
        idx = path.parts.index("subagents")
        session_uuid = path.parts[idx - 1]
        parent_jsonl = Path(*path.parts[: idx - 1]) / f"{session_uuid}.jsonl"
        title_map = _build_title_map(dot_claude_dir)
        parent_title = title_map.get(str(parent_jsonl.resolve())) or _synthesize_title(parent_jsonl)
        return f"{parent_title} [subagent]"
    # Main session path: .../projects/<mangled>/<uuid>.jsonl
    title_map = _build_title_map(dot_claude_dir)
    return title_map.get(str(path.resolve())) or _synthesize_title(path)


def parse_claude_chat_turns(path: Path) -> ParsedChat:
    """
    Read a Claude Code session JSONL once into its turns, each with the line's message id and timestamp.

    Skips: meta entries, tool_use blocks, tool_result blocks, thinking blocks, XML-tagged command strings,
    and file-history-snapshot entries. A file that cannot be read has no turns.

    metadata (session_id, project, session_title) and launch_dir (the first non-empty `cwd`, verbatim, or
    None) are set only when the file has turns. launch_dir goes to the SQLite `launch_dir` column only.
    """
    session_id = ""
    cwd = ""
    timestamp = ""
    model = ""
    git_branch = ""
    version = ""

    turns: list[ChatTurn] = []

    def _empty() -> ParsedChat:
        return ParsedChat(
            session_id="", cwd="", timestamp="", model="", git_branch="", version="",
            turns=(), metadata={}, launch_dir=None,
        )

    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return _empty()

    for raw_line in lines:
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        try:
            entry = json.loads(raw_line)
        except json.JSONDecodeError:
            continue

        entry_type = entry.get("type", "")

        # Collect session metadata from any entry
        if not session_id:
            session_id = entry.get("sessionId", "")
        if not cwd:
            cwd = entry.get("cwd", "")
        if not git_branch:
            git_branch = entry.get("gitBranch", "")
        if not version:
            version = entry.get("version", "")

        message_id = entry.get("uuid") or ""
        line_timestamp = entry.get("timestamp") or ""
        origin_session = entry.get("session_id") or entry.get("requestSessionId") or ""
        if not isinstance(origin_session, str):
            origin_session = ""

        if entry_type == "user":
            if entry.get("isMeta"):
                continue
            msg = entry.get("message", {})
            content = msg.get("content", "")
            text = ""
            if isinstance(content, str):
                c = content.strip()
                if c and not c.startswith("<"):
                    text = c
            elif isinstance(content, list):
                parts = []
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        t = block.get("text", "").strip()
                        if t:
                            parts.append(t)
                text = "\n".join(parts)
            if text:
                if not timestamp:
                    timestamp = entry.get("timestamp", "")
                turns.append(ChatTurn(message_id, line_timestamp, f"**User**: {text}", origin_session))

        elif entry_type == "assistant":
            msg = entry.get("message", {})
            if not model:
                model = msg.get("model", "")
            content = msg.get("content", [])
            if isinstance(content, list):
                parts = []
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        t = block.get("text", "").strip()
                        if t:
                            parts.append(t)
                text = "\n".join(parts)
                if text:
                    turns.append(ChatTurn(message_id, line_timestamp, f"**Claude**: {text}", origin_session))

    if not turns:
        return _empty()

    project = Path(cwd).name if cwd else "unknown"
    metadata = {
        FIELD_SESSION_ID:    session_id,
        FIELD_PROJECT:       project,
        FIELD_SESSION_TITLE: _claude_session_title(path),
    }
    return ParsedChat(
        session_id=session_id, cwd=cwd, timestamp=timestamp, model=model,
        git_branch=git_branch, version=version, turns=tuple(turns),
        metadata=metadata, launch_dir=cwd or None,
    )


def render_claude_text(parsed: ParsedChat, owned_message_ids: set[str] | frozenset[str] | None = None) -> str:
    """
    The searchable text of a parsed session, with the turns this session may index.

    owned_message_ids is the set of message ids this session owns (the ownership rule of design §4.2, D11,
    applied by the store that holds the message-id table). A turn is kept when it has no id, or when its id is
    owned. None keeps every turn, which is the unfiltered rendering. A session whose turns are all dropped
    renders as "", so the caller sends an empty session, as for any session with no text.
    """
    kept = [
        turn.line
        for turn in parsed.turns
        if owned_message_ids is None or not turn.message_id or turn.message_id in owned_message_ids
    ]
    if not kept:
        return ""

    project = Path(parsed.cwd).name if parsed.cwd else "unknown"
    header = (
        f"# Claude Code Session\n\n"
        f"Session: {parsed.session_id}\n"
        f"Project: {project}  ({parsed.cwd})\n"
        f"Date: {parsed.timestamp}\n"
        f"Model: {parsed.model}\n"
        f"Branch: {parsed.git_branch}\n"
        f"Version: {parsed.version}\n\n"
        f"---\n\n"
    )
    return header + "\n\n".join(kept)


def _parse_claude_chat(path: Path) -> tuple[str, dict, str | None]:
    """
    Extract user/assistant text turns from a Claude Code session JSONL, unfiltered.

    Returns (text, metadata, launch_dir):
      - metadata contains session_id, project and session_title for storage as
        Qdrant payload fields.
      - launch_dir is the first non-empty `cwd` in the transcript, verbatim (never
        normalised), or None. It goes to the SQLite `launch_dir` column only, never
        into the Qdrant payload.

    A file with no text turns returns ("", {}, None). See parse_claude_chat_turns for what is skipped.
    """
    parsed = parse_claude_chat_turns(path)
    text = render_claude_text(parsed)
    if not text:
        return "", {}, None
    return text, parsed.metadata, parsed.launch_dir


# ---------------------------------------------------------------------------
# OpenCode sessions (fetched over the OpenCode HTTP API)
# ---------------------------------------------------------------------------


def _walk_opencode_messages(oc_api_url: str, password: str, session_id: str, page_limit: int = 200) -> list[dict]:
    """All messages of a session, oldest first, walked page by page (the loop _parse_opencode_session used inline)."""
    messages: list[dict] = []
    params: dict[str, str] = {"order": "asc", "limit": str(page_limit)}
    for _page_index in range(200):
        page = get_json(oc_api_url, f"/api/session/{session_id}/message", password, params)
        items = page.get("data", [])
        if not items:
            break
        messages.extend(items)
        next_cursor = (page.get("cursor") or {}).get("next")
        if not next_cursor:
            break
        # The cursor carries the order; the server rejects cursor + order together.
        params = {"cursor": next_cursor, "limit": str(page_limit)}
    return messages


def _synthesize_opencode_session_title(messages: list[dict], fallback: str, max_chars: int = 60) -> str:
    """The title synthesised from the first non-slash user message's text (oldest first), or `fallback` when none."""
    for message in messages:
        if message.get("type") != "user":
            continue
        text = (message.get("text") or "").strip()
        if not text or text.startswith("/"):
            continue
        truncated = text.lstrip("<").replace("\n", " ").strip()[:max_chars]
        return truncated + "..." if len(text) > max_chars else truncated
    return fallback


def _opencode_model_label(messages: list[dict]) -> str:
    """"<providerID>/<id>" of the first assistant message that names a model, or just "<id>" when providerID is
    empty, or "" when no assistant message of `messages` names one."""
    for message in messages:
        if message.get("type") != "assistant":
            continue
        model = message.get("model")
        if not isinstance(model, dict):
            continue
        model_id = (model.get("id") or "").strip()
        if not model_id:
            continue
        provider_id = (model.get("providerID") or "").strip()
        return f"{provider_id}/{model_id}" if provider_id else model_id
    return ""


def _parse_opencode_session(
    path: str, oc_api_url: str, password_env_file: str | None = None
) -> tuple[str, dict, str | None]:
    """
    Fetch an OpenCode 2.x session via its HTTP API and extract user/assistant text turns.

    path is the synthetic key "opencode://{session_id}".
    oc_api_url is the opencode API base URL (e.g. "http://HOST:4096").
    password_env_file names the file holding OPENCODE_SERVER_PASSWORD
    (opencode.password_env_file; see ragnart/opencode_client.py).

    Routes (OpenCode 2.x, Basic auth):
      GET /api/session/{id}          -> {"data": {title, time, location.directory, ...}}
      GET /api/session/{id}/message  -> {"data": [...], "cursor": {"next", ...}}
        newest-first by default, so we ask for order=asc; cursor.next is set while
        a page is non-empty, so the walk stops at the first empty page.

    Returns (text, metadata, launch_dir) with session_id and session_title. No `project`
    field — opencode sessions have no path-derived project (the launch
    directory is cwd-at-launch metadata, not topic classification). The
    directory is preserved inside the searchable header body as forensic context.
    launch_dir is location.directory verbatim, or None when the session has none.
    It goes to the SQLite `launch_dir` column only, never into the Qdrant payload.

    HTTP, auth and non-JSON errors are RAISED, so the item is marked failed and
    retried; only a session with no user/assistant text returns ("", {}, None).
    """
    # Parse session_id from synthetic path
    if not path.startswith("opencode://"):
        return "", {}, None
    session_id = path[len("opencode://"):]
    if not session_id:
        return "", {}, None

    password = load_password(password_env_file)

    # Session metadata (title, created timestamp, launch directory)
    session = get_json(oc_api_url, f"/api/session/{session_id}", password).get("data", {})
    session_title = (session.get("title") or "").strip()
    launched_from = (session.get("location") or {}).get("directory", "") or ""
    created_ms = (session.get("time") or {}).get("created", 0)
    created_timestamp = (
        datetime.fromtimestamp(created_ms / 1000.0).isoformat() if created_ms else ""
    )

    # All messages, oldest first, walked page by page. The page cap only guards
    # against a self-referential cursor (200 x 200 = 40,000 messages).
    messages = _walk_opencode_messages(oc_api_url, password, session_id)

    # A fork copies its parent's messages through a boundary; trim that copied prefix.
    fork_info = session.get("fork")
    if isinstance(fork_info, dict):
        parent_session_id = fork_info.get("sessionID")
        boundary = fork_info.get("boundary")
        boundary = boundary if isinstance(boundary, dict) else {}
        boundary_type = boundary.get("type")
        boundary_message_id = boundary.get("messageID")
        if (
            isinstance(parent_session_id, str) and parent_session_id
            and boundary_type in ("through", "before")
            and isinstance(boundary_message_id, str) and boundary_message_id
        ):
            try:
                parent_messages = _walk_opencode_messages(oc_api_url, password, parent_session_id)
                boundary_index = next(
                    (i for i, m in enumerate(parent_messages) if m.get("id") == boundary_message_id), None
                )
                if boundary_index is None:
                    logger.warning(
                        "opencode: fork boundary message %s not found in parent session %s of %s; rendering in full",
                        boundary_message_id, parent_session_id, session_id,
                    )
                else:
                    skip = boundary_index + 1 if boundary_type == "through" else boundary_index
                    messages = messages[skip:]
            except Exception as exc:
                logger.warning(
                    "opencode: parent session %s of fork %s unreachable (%s); rendering %s in full",
                    parent_session_id, session_id, exc, session_id,
                )

    model_label = _opencode_model_label(messages)

    turns: list[str] = []

    # Extract text turns. 2.x messages are typed by a top-level "type":
    #   user      -> "text" (the prompt as typed)
    #   assistant -> "content": [{type: text|reasoning|tool, ...}]; keep only "text"
    # Everything else (synthetic, system, skill, shell, compaction, idle,
    # agent/model/location switches) is harness bookkeeping, not conversation.
    first_user_text = ""
    for message in messages:
        message_type = message.get("type", "")

        if message_type == "user":
            combined_text = (message.get("text") or "").strip()
            if combined_text and not combined_text.startswith("/"):  # Skip slash commands
                turns.append(f"**User**: {combined_text}")
                if not first_user_text:
                    first_user_text = combined_text

        elif message_type == "assistant":
            text_parts = [
                (part.get("text") or "").strip()
                for part in message.get("content") or []
                if part.get("type") == "text"
            ]
            combined_text = "\n".join(t for t in text_parts if t)
            if combined_text:
                turns.append(f"**Assistant**: {combined_text}")

    if not turns:
        return "", {}, None

    # Synthesise session_title if absent or empty
    if not session_title:
        if first_user_text:
            # Use first non-empty user text (up to 60 chars), stripping leading <
            text = first_user_text.lstrip("<").replace("\n", " ").strip()[:60]
            session_title = text + "..." if len(first_user_text) > 60 else text
        else:
            session_title = session_id  # Fallback to session_id

    # A child session (a subagent) is titled after its parent.
    parent_id = session.get("parentID")
    if isinstance(parent_id, str) and parent_id:
        try:
            parent_record = get_json(oc_api_url, f"/api/session/{parent_id}", password).get("data", {})
            parent_title = (parent_record.get("title") or "").strip()
            if not parent_title:
                parent_messages = _walk_opencode_messages(oc_api_url, password, parent_id)
                parent_title = _synthesize_opencode_session_title(parent_messages, parent_id)
        except Exception as exc:
            logger.warning(
                "opencode: parent session %s of child %s unreachable (%s); using %s as its title",
                parent_id, session_id, exc, parent_id,
            )
            parent_title = parent_id
        session_title = f"{parent_title} [subagent]"

    # Build header block. "Launched from" is forensic information about cwd
    # at session start — NOT a project classification (opencode sessions have
    # no genuine path-derived project; see schema.py FIELD_PROJECT comment).
    model_line = f"Model: {model_label}\n" if model_label else ""
    header = (
        f"# Opencode Session\n\n"
        f"Session: {session_id}\n"
        f"Launched from: {launched_from}\n"
        f"Date: {created_timestamp}\n"
        f"{model_line}"
        f"Title: {session_title}\n\n"
        f"---\n\n"
    )

    body = "\n\n".join(turns)
    text = header + body

    # No FIELD_PROJECT — opencode points intentionally omit the project field.
    metadata = {
        FIELD_SESSION_ID:    session_id,
        FIELD_SESSION_TITLE: session_title,
    }
    return text, metadata, launched_from or None
