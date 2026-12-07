"""
The ordering of a Claude Code session's first turn, for the message-id ownership rule (design §4.2, D11).

A transcript's turn timestamps are ISO-8601 text, and the writers do not all use one form: some end in Z, some carry
an offset, some have fractional seconds. Comparing the raw text would order them wrongly, so every stored first-turn
time is normalised here to one form: YYYY-MM-DDTHH:MM:SS.ffffffZ in UTC. A timestamp that is missing or does not
parse counts as missing, and a session with no timestamped turn sorts after every session that has one, with the
session key as the tie-break.

This module is stdlib only, so the endpoint's state module and the registry-local state module can both import it.
"""

from __future__ import annotations

from datetime import datetime, timezone


def normalize_turn_timestamp(text: object) -> str:
    """
    One ISO-8601 timestamp in the stored form, or "" when it is missing or does not parse.

    A naive timestamp is taken as UTC. An offset is converted to UTC, so +01:00 and Z compare correctly.
    """
    if not isinstance(text, str) or not text.strip():
        return ""
    raw = text.strip()
    if raw[-1] in "zZ":
        raw = raw[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(raw)
    except ValueError:
        return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f") + "Z"


def owner_rank(first_turn_at: str, session_key: str) -> tuple[bool, str, str]:
    """
    The rank of a session for owning a shared message id: the smallest rank owns it.

    A session with a first turn time ranks by that time, then by its key. A session with no time ranks after every
    session that has one.
    """
    return (first_turn_at == "", first_turn_at, session_key)
