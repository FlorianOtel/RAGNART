"""
Tests for the OpenCode session rendering in ragnart/chat_render.py (_parse_opencode_session):
fork trimming, child-session titles, and the model line.

The OpenCode HTTP API is replaced by a fake get_json that serves a dict of session records and
message lists keyed by session id, and the password by a fake load_password. No OpenCode server,
Qdrant or NFS is contacted. All names are generic (ses_parent, ses_fork, ...).
"""

from __future__ import annotations

import logging

import pytest

import ragnart.chat_render as chat_render
from ragnart.chat_render import _parse_opencode_session
from ragnart.schema import FIELD_SESSION_TITLE

API_URL = "http://oc.invalid:4096"
SESSION_ID = "ses_abc"
PARENT_ID = "ses_parent"
FORK_ID = "ses_fork"
CHILD_ID = "ses_child"


def _install(monkeypatch, sessions: dict, messages: dict, raise_on: frozenset[str] = frozenset()) -> None:
    """Serve `sessions` (id -> record) and `messages` (id -> list) through a fake get_json.

    A request whose path is in `raise_on` raises, to model an unreachable route.
    """

    def fake_get_json(api_url, path, password, params=None, timeout=30):
        if path in raise_on:
            raise RuntimeError("route unreachable")
        if path.endswith("/message"):
            session_id = path[len("/api/session/"):-len("/message")]
            return {"data": list(messages.get(session_id, [])), "cursor": {"next": None}}
        session_id = path[len("/api/session/"):]
        return {"data": sessions[session_id]}

    monkeypatch.setattr(chat_render, "get_json", fake_get_json)
    monkeypatch.setattr(chat_render, "load_password", lambda env_file: "pw")


def _user(message_id: str, text: str) -> dict:
    return {"id": message_id, "type": "user", "text": text}


def _assistant(message_id: str, text: str, model: dict | None = None) -> dict:
    message = {"id": message_id, "type": "assistant", "content": [{"type": "text", "text": text}]}
    if model is not None:
        message["model"] = model
    return message


def _session(title: str = "Session title", **extra) -> dict:
    record = {
        "title": title,
        "location": {"directory": "/srv/example/project"},
        "time": {"created": 1_700_000_000_000},
    }
    record.update(extra)
    return record


def _parent_messages() -> list[dict]:
    return [
        _user("m1", "parent question one"),
        _assistant("m2", "parent answer one"),
        _user("m3", "parent question two"),
        _assistant("m4", "parent answer two"),
    ]


def _fork_messages() -> list[dict]:
    """The fork's own list: the parent's four messages copied, then two new ones."""
    return _parent_messages() + [
        _user("f1", "fork question"),
        _assistant("f2", "fork answer"),
    ]


def _fork_session(boundary_type: str, boundary_message_id: str) -> dict:
    return _session(
        "Fork title",
        fork={
            "sessionID": PARENT_ID,
            "boundary": {"type": boundary_type, "messageID": boundary_message_id},
        },
    )


def test_fork_through_boundary_skips_the_copied_prefix(monkeypatch):
    sessions = {FORK_ID: _fork_session("through", "m4"), PARENT_ID: _session("Parent title")}
    messages = {FORK_ID: _fork_messages(), PARENT_ID: _parent_messages()}
    _install(monkeypatch, sessions, messages)

    text, _metadata, _launch = _parse_opencode_session(f"opencode://{FORK_ID}", API_URL, None)

    assert "fork question" in text
    assert "fork answer" in text
    for copied in ("parent question one", "parent answer one", "parent question two", "parent answer two"):
        assert copied not in text


def test_fork_before_boundary_keeps_the_boundary_message(monkeypatch):
    sessions = {FORK_ID: _fork_session("before", "m3"), PARENT_ID: _session("Parent title")}
    messages = {FORK_ID: _fork_messages(), PARENT_ID: _parent_messages()}
    _install(monkeypatch, sessions, messages)

    text, _metadata, _launch = _parse_opencode_session(f"opencode://{FORK_ID}", API_URL, None)

    assert "parent question two" in text
    assert "parent answer two" in text
    assert "fork question" in text
    assert "fork answer" in text
    assert "parent question one" not in text
    assert "parent answer one" not in text


def test_fork_with_unreachable_parent_renders_in_full(monkeypatch, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.chat_render")
    sessions = {FORK_ID: _fork_session("through", "m4"), PARENT_ID: _session("Parent title")}
    messages = {FORK_ID: _fork_messages(), PARENT_ID: _parent_messages()}
    _install(monkeypatch, sessions, messages, raise_on=frozenset({f"/api/session/{PARENT_ID}/message"}))

    text, _metadata, _launch = _parse_opencode_session(f"opencode://{FORK_ID}", API_URL, None)

    for own in ("parent question one", "parent answer two", "fork question", "fork answer"):
        assert own in text
    assert any(
        record.levelno == logging.WARNING and FORK_ID in record.getMessage() for record in caplog.records
    )


def test_fork_boundary_message_not_found_renders_in_full(monkeypatch, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.chat_render")
    sessions = {FORK_ID: _fork_session("through", "m99"), PARENT_ID: _session("Parent title")}
    messages = {FORK_ID: _fork_messages(), PARENT_ID: _parent_messages()}
    _install(monkeypatch, sessions, messages)

    text, _metadata, _launch = _parse_opencode_session(f"opencode://{FORK_ID}", API_URL, None)

    for own in ("parent question one", "parent answer two", "fork question", "fork answer"):
        assert own in text
    assert any(
        record.levelno == logging.WARNING and "m99" in record.getMessage() for record in caplog.records
    )


def test_child_session_title_uses_the_parents_own_title(monkeypatch):
    sessions = {
        CHILD_ID: _session("Child title", parentID=PARENT_ID),
        PARENT_ID: _session("Printer renewal"),
    }
    messages = {
        CHILD_ID: [_user("c1", "check the toner"), _assistant("c2", "the toner is low")],
        PARENT_ID: _parent_messages(),
    }
    _install(monkeypatch, sessions, messages)

    _text, metadata, _launch = _parse_opencode_session(f"opencode://{CHILD_ID}", API_URL, None)

    assert metadata[FIELD_SESSION_TITLE] == "Printer renewal [subagent]"


def test_child_session_title_synthesized_when_parent_has_no_title(monkeypatch):
    sessions = {
        CHILD_ID: _session("Child title", parentID=PARENT_ID),
        PARENT_ID: _session(""),
    }
    messages = {
        CHILD_ID: [_user("c1", "check the toner"), _assistant("c2", "the toner is low")],
        PARENT_ID: [_user("p1", "How do I reset the router?"), _assistant("p2", "Unplug it.")],
    }
    _install(monkeypatch, sessions, messages)

    _text, metadata, _launch = _parse_opencode_session(f"opencode://{CHILD_ID}", API_URL, None)

    assert metadata[FIELD_SESSION_TITLE] == "How do I reset the router? [subagent]"


def test_child_session_with_unreachable_parent_falls_back_to_parent_id_title(monkeypatch, caplog):
    caplog.set_level(logging.WARNING, logger="ragnart.chat_render")
    sessions = {CHILD_ID: _session("Child title", parentID=PARENT_ID)}
    messages = {CHILD_ID: [_user("c1", "check the toner"), _assistant("c2", "the toner is low")]}
    _install(monkeypatch, sessions, messages, raise_on=frozenset({f"/api/session/{PARENT_ID}"}))

    _text, metadata, _launch = _parse_opencode_session(f"opencode://{CHILD_ID}", API_URL, None)

    assert metadata[FIELD_SESSION_TITLE] == f"{PARENT_ID} [subagent]"
    assert any(
        record.levelno == logging.WARNING and PARENT_ID in record.getMessage() for record in caplog.records
    )


def test_model_line_present_when_an_assistant_message_names_a_model(monkeypatch):
    sessions = {SESSION_ID: _session("Model session")}
    messages = {
        SESSION_ID: [
            _user("u1", "which model answers this?"),
            _assistant("a1", "claude answers", model={"id": "claude-sonnet-5", "providerID": "anthropic"}),
        ],
    }
    _install(monkeypatch, sessions, messages)

    text, _metadata, _launch = _parse_opencode_session(f"opencode://{SESSION_ID}", API_URL, None)

    assert "Model: anthropic/claude-sonnet-5\nTitle: Model session\n" in text


def test_model_line_omitted_when_no_message_names_one(monkeypatch):
    sessions = {SESSION_ID: _session("Certificate renewal")}
    messages = {
        SESSION_ID: [
            {"type": "user", "text": "How do I renew the certificate for the printer?"},
            {"type": "assistant", "content": [{"type": "text", "text": "Renew it through the portal."}]},
        ],
    }
    _install(monkeypatch, sessions, messages)

    text, _metadata, _launch = _parse_opencode_session(f"opencode://{SESSION_ID}", API_URL, None)

    assert "Model:" not in text
    header = text.split("---\n\n", 1)[0]
    lines = header.split("\n")
    assert lines[0] == "# Opencode Session"
    assert lines[1] == ""
    assert lines[2] == f"Session: {SESSION_ID}"
    assert lines[3] == "Launched from: /srv/example/project"
    assert lines[4].startswith("Date: ")
    assert lines[5] == "Title: Certificate renewal"


def test_model_line_providerid_absent_uses_bare_model_id(monkeypatch):
    sessions = {SESSION_ID: _session("Local session")}
    messages = {
        SESSION_ID: [
            _user("u1", "which model answers this?"),
            _assistant("a1", "the local one answers", model={"id": "local-model"}),
        ],
    }
    _install(monkeypatch, sessions, messages)

    text, _metadata, _launch = _parse_opencode_session(f"opencode://{SESSION_ID}", API_URL, None)

    assert "Model: local-model\n" in text
