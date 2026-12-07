"""
The owner of a shared Claude Code message id, decided from the facts each holding session recorded (design §4.2, D11).

A fork of a Claude Code session copies its parent's turns: the copies keep the parent's uuid and timestamp, and each
copied line keeps the `session_id` (or `requestSessionId`) of the session that first wrote it. So a shared message id
is held by several sessions, and the owner is the session that wrote it, found in this order:

1. Named origin: a holder whose copy of the message names a session (by uuid) that also holds the message. The named
   session owns it. A session's own turns name the session itself, so the session that wrote a turn is named by it.
2. Fork relation: otherwise, a holder whose turns name another holder is a fork of it. The parent, transitively the
   root among the holders, owns the message.
3. Fallback: the earliest first turn, then the smaller session key (the order of the file-level tie-break).

A subagent key (claude-session://<uuid>/agent-<id>) is never named by a session_id, so a named uuid names only the
main-session key claude-session://<uuid>. The rule is a pure function of the holders' facts. It does not depend on the
order in which the sessions were recorded, which is what makes one scan converge.

This module is stdlib only, so the endpoint's state module and the registry-local state module can both import it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .turn_time import owner_rank

MAIN_KEY_PREFIX = "claude-session://"


@dataclass(frozen=True)
class HolderFacts:
    """
    What one holding session recorded about itself, for the owner rule.

    first_turn_at is the session's normalised first turn time, "" when it has none. copy_origin is the session uuid
    named by this session's copy of the message, "" when the copy names none. named is every session uuid that any
    turn of the session names (session_id or requestSessionId), the session's own uuid included.
    """

    first_turn_at: str
    copy_origin: str
    named: frozenset[str]


def main_key(session_uuid: str) -> str:
    """The session key of the main session with this uuid. A named uuid names this key and no subagent key."""
    return MAIN_KEY_PREFIX + session_uuid


def choose_owner(holders: Mapping[str, HolderFacts]) -> str | None:
    """
    The session key that owns a message id, given every session that holds it (design §4.2, D11).

    holders maps each holding session key to its facts. None when there are no holders. Rules 1 and 2 apply only
    to a holder named by another holder; rule 3 is the fallback. Among several candidates of one rule, the smallest
    owner rank wins (the earliest first turn, then the smaller key).
    """
    if not holders:
        return None

    def rank(key: str) -> tuple[bool, str, str]:
        return owner_rank(holders[key].first_turn_at, key)

    # Rule 1: a holder's copy names a session that holds the message.
    named_writers = set()
    for key, facts in holders.items():
        if facts.copy_origin and main_key(facts.copy_origin) in holders:
            named_writers.add(main_key(facts.copy_origin))
    if named_writers:
        return min(named_writers, key=rank)

    # Rule 2: a holder names another holder, which is its parent. Walk up the parents to the root.
    parent_of: dict[str, str] = {}
    for key, facts in holders.items():
        named_here = [
            other for other in holders
            if other != key and other.startswith(MAIN_KEY_PREFIX)
            and other[len(MAIN_KEY_PREFIX):] in facts.named
        ]
        if named_here:
            parent_of[key] = min(named_here, key=rank)
    roots: set[str] = set()
    for start in parent_of:
        seen = {start}
        current = start
        while current in parent_of:
            current = parent_of[current]
            if current in seen:
                current = None  # a cycle has no root
                break
            seen.add(current)
        if current is not None:
            roots.add(current)
    if roots:
        return min(roots, key=rank)

    # Rule 3: the fallback on the first turn time, then the key.
    return min(holders, key=rank)


def changed_owners(
    before: Mapping[str, str | None], after: Mapping[str, str | None], session_key: str,
) -> set[str]:
    """
    The sessions other than session_key whose owned turns change between two owner maps (design §4.2, D11).

    before and after map each message id to its owner (None when no session holds it). A message whose owner moved
    changes both its old owner, which loses it, and its new owner, which gains it. Both need a re-send, so both are
    returned. session_key itself is left out: the caller renders it straight away.
    """
    changed: set[str] = set()
    for message_id, previous in before.items():
        current = after.get(message_id)
        if previous != current:
            changed.update(owner for owner in (previous, current) if owner is not None and owner != session_key)
    return changed
