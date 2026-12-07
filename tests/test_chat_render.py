"""
Units of ragnart/chat_render.py for one turn, one place (design §4.2, D11): the per-line uuid and timestamp of a
turn, the ownership filter of render_claude_text, and the unchanged unfiltered rendering.

The transcripts are written under tmp_path with no `projects` component, so the title is the first user message
and no `.claude` directory is needed.
"""

from __future__ import annotations

import json
from pathlib import Path

from ragnart.chat_render import (
    _parse_claude_chat,
    parse_claude_chat_turns,
    render_claude_text,
)

SESSION = "11111111-2222-3333-4444-555555555555"
CWD = "/Users/owner-a/work/projects/demo"


def _write(path: Path, entries: list[dict]) -> Path:
    path.write_text("\n".join(json.dumps(entry) for entry in entries) + "\n", encoding="utf-8")
    return path


def _user(uuid: str | None, text: str, timestamp: str) -> dict:
    entry = {"type": "user", "sessionId": SESSION, "cwd": CWD, "timestamp": timestamp,
             "message": {"role": "user", "content": text}}
    if uuid is not None:
        entry["uuid"] = uuid
    return entry


def _assistant(uuid: str | None, text: str, timestamp: str) -> dict:
    entry = {"type": "assistant", "sessionId": SESSION, "cwd": CWD, "timestamp": timestamp,
             "message": {"role": "assistant", "model": "test-model",
                         "content": [{"type": "text", "text": text}]}}
    if uuid is not None:
        entry["uuid"] = uuid
    return entry


def test_each_turn_carries_its_line_uuid_and_timestamp(tmp_path):
    path = _write(tmp_path / "notes.jsonl", [
        _user("u-1", "How do I rotate the key?", "2026-11-18T09:00:00Z"),
        _assistant("a-1", "Run the rotate command.", "2026-11-18T09:00:05Z"),
    ])

    parsed = parse_claude_chat_turns(path)

    assert [(turn.message_id, turn.timestamp) for turn in parsed.turns] == [
        ("u-1", "2026-11-18T09:00:00Z"),
        ("a-1", "2026-11-18T09:00:05Z"),
    ]
    assert parsed.turns[0].line == "**User**: How do I rotate the key?"
    assert parsed.turns[1].line == "**Claude**: Run the rotate command."
    assert parsed.message_ids == ("u-1", "a-1")
    assert parsed.first_turn_at == "2026-11-18T09:00:00.000000Z"


def test_a_line_without_a_uuid_gives_an_empty_message_id(tmp_path):
    path = _write(tmp_path / "old.jsonl", [
        _user(None, "An older transcript", "2026-01-02T03:04:05Z"),
        _assistant("a-1", "Reply with an id.", "2026-01-02T03:04:06Z"),
    ])

    parsed = parse_claude_chat_turns(path)

    assert parsed.turns[0].message_id == ""
    assert parsed.message_ids == ("a-1",)


def test_message_ids_are_distinct_and_in_file_order(tmp_path):
    path = _write(tmp_path / "dup.jsonl", [
        _user("u-1", "first", "2026-11-18T09:00:00Z"),
        _assistant("a-1", "one", "2026-11-18T09:00:01Z"),
        _assistant("a-1", "one, second block", "2026-11-18T09:00:02Z"),
    ])

    assert parse_claude_chat_turns(path).message_ids == ("u-1", "a-1")


def test_first_turn_at_is_the_earliest_turn_timestamp_not_the_first_line(tmp_path):
    path = _write(tmp_path / "unsorted.jsonl", [
        _assistant("a-1", "late", "2026-11-18T10:00:00Z"),
        _user("u-1", "early", "2026-11-18T09:00:00Z"),
    ])

    assert parse_claude_chat_turns(path).first_turn_at == "2026-11-18T09:00:00.000000Z"


def test_unfiltered_rendering_is_the_golden_text(tmp_path):
    """The rendering with no ownership filter is the unfiltered text, byte for byte."""
    path = _write(tmp_path / "golden.jsonl", [
        _user("u-1", "How do I rotate the key?", "2026-11-18T09:00:00Z"),
        _assistant("a-1", "Run the rotate command.", "2026-11-18T09:00:05Z"),
    ])

    text, metadata, launch_dir = _parse_claude_chat(path)

    assert text == (
        "# Claude Code Session\n\n"
        f"Session: {SESSION}\n"
        f"Project: demo  ({CWD})\n"
        "Date: 2026-11-18T09:00:00Z\n"
        "Model: test-model\n"
        "Branch: \n"
        "Version: \n\n"
        "---\n\n"
        "**User**: How do I rotate the key?\n\n"
        "**Claude**: Run the rotate command."
    )
    assert metadata == {"session_id": SESSION, "project": "demo", "session_title": "How do I rotate the key?"}
    assert launch_dir == CWD


def test_render_with_no_filter_equals_the_unfiltered_parser(tmp_path):
    path = _write(tmp_path / "same.jsonl", [
        _user("u-1", "question", "2026-11-18T09:00:00Z"),
        _assistant("a-1", "answer", "2026-11-18T09:00:05Z"),
    ])

    text, _metadata, _launch = _parse_claude_chat(path)

    assert render_claude_text(parse_claude_chat_turns(path)) == text


def test_ownership_filter_drops_unowned_turns_and_keeps_turns_without_an_id(tmp_path):
    path = _write(tmp_path / "fork.jsonl", [
        _user("shared", "shared question", "2026-11-18T09:00:00Z"),
        _assistant("shared-a", "shared answer", "2026-11-18T09:00:05Z"),
        _user(None, "old turn without an id", "2026-11-18T09:01:00Z"),
        _user("own", "the fork's own question", "2026-11-18T10:00:00Z"),
    ])
    parsed = parse_claude_chat_turns(path)

    text = render_claude_text(parsed, owned_message_ids={"own"})

    assert "shared question" not in text
    assert "shared answer" not in text
    assert "old turn without an id" in text
    assert "the fork's own question" in text
    assert text.index("old turn without an id") < text.index("the fork's own question")


def test_ownership_filter_with_every_id_owned_matches_the_unfiltered_text(tmp_path):
    path = _write(tmp_path / "all.jsonl", [
        _user("u-1", "question", "2026-11-18T09:00:00Z"),
        _assistant("a-1", "answer", "2026-11-18T09:00:05Z"),
    ])
    parsed = parse_claude_chat_turns(path)

    assert render_claude_text(parsed, owned_message_ids=set(parsed.message_ids)) == render_claude_text(parsed)


def test_all_turns_dropped_renders_empty_text_but_keeps_the_metadata(tmp_path):
    """A fork that owns none of its turns renders "" (an empty session), with its metadata still available."""
    path = _write(tmp_path / "gone.jsonl", [
        _user("u-1", "question", "2026-11-18T09:00:00Z"),
        _assistant("a-1", "answer", "2026-11-18T09:00:05Z"),
    ])
    parsed = parse_claude_chat_turns(path)

    assert render_claude_text(parsed, owned_message_ids=set()) == ""
    assert parsed.metadata["session_id"] == SESSION
    assert parsed.launch_dir == CWD


def test_a_file_with_no_turns_has_empty_metadata_and_no_launch_dir(tmp_path):
    path = _write(tmp_path / "empty.jsonl", [
        {"type": "file-history-snapshot", "snapshot": {}},
    ])

    parsed = parse_claude_chat_turns(path)

    assert parsed.turns == ()
    assert parsed.metadata == {}
    assert parsed.launch_dir is None
    assert _parse_claude_chat(path) == ("", {}, None)


def test_an_unreadable_file_has_no_turns(tmp_path):
    parsed = parse_claude_chat_turns(tmp_path / "missing.jsonl")

    assert parsed.turns == ()
    assert render_claude_text(parsed) == ""


def test_first_turn_time_is_normalised_across_offsets_and_fractions(tmp_path):
    path = _write(tmp_path / "mixed.jsonl", [
        _user("u-1", "question", "2026-11-18T09:30:00+01:00"),
        _assistant("a-1", "answer", "2026-11-18T09:00:05.250Z"),
    ])

    parsed = parse_claude_chat_turns(path)

    assert parsed.first_turn_at == "2026-11-18T08:30:00.000000Z"
    assert [turn.timestamp for turn in parsed.turns] == ["2026-11-18T09:30:00+01:00", "2026-11-18T09:00:05.250Z"]


def test_normalise_turn_timestamp_forms():
    from ragnart.turn_time import normalize_turn_timestamp as normalise

    assert normalise("2026-11-18T09:00:00Z") == "2026-11-18T09:00:00.000000Z"
    assert normalise("2026-11-18T10:30:00+01:00") == "2026-11-18T09:30:00.000000Z"
    assert normalise("2026-11-18T09:00:00.5Z") == "2026-11-18T09:00:00.500000Z"
    assert normalise("2026-11-18T09:00:00") == "2026-11-18T09:00:00.000000Z"
    assert normalise("garbage") == ""
    assert normalise("") == ""
    assert normalise(None) == ""


# ---------------------------------------------------------------------------
# The writer of a turn: origin_session, message_origins, named_sessions (design §4.2, D11)
# ---------------------------------------------------------------------------

WRITER = "99999999-2222-3333-4444-555555555555"


def test_a_copied_line_names_its_writer_and_a_line_with_no_session_id_names_nothing(tmp_path):
    copied_user = _user("u-1", "shared question", "2026-11-18T09:00:00Z")
    copied_user["session_id"] = WRITER
    copied_assistant = _assistant("a-1", "shared answer", "2026-11-18T09:00:05Z")
    copied_assistant["requestSessionId"] = WRITER
    own_user = _user("u-2", "fork question", "2026-11-18T10:00:00Z")
    path = _write(tmp_path / "fork.jsonl", [copied_user, copied_assistant, own_user])

    parsed = parse_claude_chat_turns(path)

    assert [turn.origin_session for turn in parsed.turns] == [WRITER, WRITER, ""]


def test_session_id_wins_over_request_session_id_on_one_line(tmp_path):
    entry = _assistant("a-1", "answer", "2026-11-18T09:00:05Z")
    entry["session_id"] = WRITER
    entry["requestSessionId"] = SESSION
    path = _write(tmp_path / "both.jsonl", [entry])

    assert parse_claude_chat_turns(path).turns[0].origin_session == WRITER


def test_message_origins_map_each_id_to_its_smallest_named_writer_and_skip_ids_that_are_absent(tmp_path):
    first = _user("u-1", "shared question", "2026-11-18T09:00:00Z")
    first["session_id"] = WRITER
    second = _user("u-1", "shared question", "2026-11-18T09:00:00Z")
    second["session_id"] = "00000000-2222-3333-4444-555555555555"
    unnamed = _user("u-3", "no writer named", "2026-11-18T09:00:01Z")
    no_id = _user(None, "old turn", "2026-11-18T09:00:02Z")
    no_id["session_id"] = WRITER
    path = _write(tmp_path / "origins.jsonl", [first, second, unnamed, no_id])

    parsed = parse_claude_chat_turns(path)

    assert parsed.message_origins == {"u-1": "00000000-2222-3333-4444-555555555555", "u-3": ""}


def test_named_sessions_are_the_distinct_writers_of_every_turn_sorted(tmp_path):
    own = _assistant("a-1", "answer", "2026-11-18T09:00:05Z")
    own["session_id"] = SESSION
    copied = _user("u-1", "question", "2026-11-18T09:00:00Z")
    copied["session_id"] = WRITER
    plain = _user("u-2", "no writer", "2026-11-18T09:01:00Z")
    path = _write(tmp_path / "named.jsonl", [own, copied, plain])

    assert parse_claude_chat_turns(path).named_sessions == tuple(sorted([SESSION, WRITER]))


def test_the_writer_fields_do_not_change_the_rendered_text(tmp_path):
    plain = _write(tmp_path / "plain.jsonl", [
        _user("u-1", "How do I rotate the key?", "2026-11-18T09:00:00Z"),
        _assistant("a-1", "Run the rotate command.", "2026-11-18T09:00:05Z"),
    ])
    user = _user("u-1", "How do I rotate the key?", "2026-11-18T09:00:00Z")
    user["session_id"] = WRITER
    assistant = _assistant("a-1", "Run the rotate command.", "2026-11-18T09:00:05Z")
    assistant["requestSessionId"] = WRITER
    named = _write(tmp_path / "named.jsonl", [user, assistant])

    assert render_claude_text(parse_claude_chat_turns(named)) == render_claude_text(parse_claude_chat_turns(plain))
