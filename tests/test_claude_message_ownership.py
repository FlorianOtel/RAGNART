"""
The message-id table of both state stores (design §4.2, D11): the owner of a shared message id, by the three-step
rule of ragnart/message_owner.py (named origin, fork relation, fallback on the first turn), order independence,
the sessions whose owned turns change, forgetting a removed session, the force primitives, and both migrations.

A fork's copied turns keep the parent's uuid and timestamp. Each copied line names the session that first wrote it
(session_id), and the fork's own turns name the fork. So the fixtures below give the fork and its parent identical
first turn times, and the copies name their writer, as Claude Code writes them.

Each rule is checked on ragnart/state.py (the registry-local queue, StateDB) and on ragnart/endpoint_state.py
(the endpoint's state, EndpointState), which implement the same rule on their own schemas.
"""

from __future__ import annotations

import itertools
import sqlite3
from pathlib import Path

import pytest

from ragnart.endpoint_state import SCHEMA_VERSION as ENDPOINT_SCHEMA_VERSION
from ragnart.endpoint_state import EndpointState
from ragnart.message_owner import main_key
from ragnart.state import StateDB, latest_state_version

SOURCE = "claude-source"
EARLY = "2026-11-18T09:00:00Z"
LATER = "2026-11-18T10:00:00Z"

PARENT_UUID = "11111111-0000-4000-8000-000000000001"
FORK_UUID = "22222222-0000-4000-8000-000000000002"
PARENT = main_key(PARENT_UUID)
FORK = main_key(FORK_UUID)
SUBAGENT = PARENT + "/agent-abc"

# The same pair with the fork's key sorting before the parent's, for the tie-break cases that must not depend on it.
PARENT_UUID_LATE = "99999999-0000-4000-8000-000000000009"
FORK_UUID_EARLY = "33333333-0000-4000-8000-000000000003"

THIRD_UUID = "44444444-0000-4000-8000-000000000004"
GRANDCHILD_UUID = "55555555-0000-4000-8000-000000000005"


class _QueueStore:
    """The registry-local queue (ragnart/state.py StateDB), behind the same small surface as EndpointState."""

    def __init__(self, path: Path) -> None:
        self.db = StateDB(str(path))

    def record(self, source, key, first, copies, named=()):
        return self.db.record_session_turns(source, key, first, dict(copies), tuple(named))

    def owned(self, source, key, ids):
        return self.db.owned_message_ids(source, key, tuple(ids))

    def forget(self, source, key):
        return self.db.forget_session(source, key)

    def force(self, source, key):
        self.db.force_pending(key)

    def close(self):
        self.db.close()


class _EndpointStore:
    """The endpoint's state (ragnart/endpoint_state.py EndpointState), behind the same surface."""

    def __init__(self, path: Path) -> None:
        self.db = EndpointState(str(path))
        self._path = path

    def record(self, source, key, first, copies, named=()):
        return self.db.record_session_turns(source, key, first, dict(copies), tuple(named))

    def owned(self, source, key, ids):
        return self.db.owned_message_ids(source, key, tuple(ids))

    def forget(self, source, key):
        return self.db.forget_session(source, key)

    def force(self, source, key):
        self.db.clear_content_hash(source, key)

    def close(self):
        self.db.close()


@pytest.fixture(params=["queue", "endpoint"])
def store(request, tmp_path):
    cls = _QueueStore if request.param == "queue" else _EndpointStore
    made = cls(tmp_path / f"{request.param}.db")
    yield made
    made.close()


def _parent(store, uuid=PARENT_UUID, first=EARLY):
    """The parent: its own turns name itself, and it names only itself."""
    return store.record(SOURCE, main_key(uuid), first, {"shared": uuid, "parent-only": uuid}, [uuid])


def _fork(store, parent=PARENT_UUID, own=FORK_UUID, first=EARLY):
    """A fork of `parent`: its copies of the parent's turns name the parent, its own turn names the fork."""
    return store.record(SOURCE, main_key(own), first, {"shared": parent, "fork-only": own}, [parent, own])


# ---------------------------------------------------------------------------
# The named origin (rule 1) and the fork relation (rule 2)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("parent_uuid, fork_uuid", [
    (PARENT_UUID, FORK_UUID),
    (PARENT_UUID_LATE, FORK_UUID_EARLY),
], ids=["parent-key-first", "fork-key-first"])
@pytest.mark.parametrize("order", ["parent-first", "fork-first"])
def test_the_named_writer_owns_a_shared_id_whatever_the_key_order(store, parent_uuid, fork_uuid, order):
    """Identical first turns and copies naming the parent: the parent owns the shared turn in both recording orders."""
    if order == "parent-first":
        _parent(store, parent_uuid)
        _fork(store, parent_uuid, fork_uuid)
    else:
        _fork(store, parent_uuid, fork_uuid)
        _parent(store, parent_uuid)

    parent, fork = main_key(parent_uuid), main_key(fork_uuid)
    assert store.owned(SOURCE, parent, ["shared", "parent-only"]) == {"shared", "parent-only"}
    assert store.owned(SOURCE, fork, ["shared", "fork-only"]) == {"fork-only"}


def test_recording_the_parent_after_the_fork_reports_the_fork_as_the_loser(store):
    _fork(store)
    losers = _parent(store)

    assert losers == {FORK}


def test_recording_the_fork_after_the_parent_changes_no_one(store):
    _parent(store)
    changed = _fork(store)

    assert changed == set()
    assert store.owned(SOURCE, FORK, ["shared", "fork-only"]) == {"fork-only"}


def test_a_fork_whose_copies_name_nothing_yields_to_the_parent_it_names_elsewhere(store):
    """Rule 2: the fork's copies carry no session_id, but its own turns name the parent, so the parent owns the shared turn."""
    _parent(store)
    store.record(SOURCE, FORK, EARLY, {"shared": "", "fork-only": FORK_UUID}, [PARENT_UUID, FORK_UUID])

    assert store.owned(SOURCE, PARENT, ["shared", "parent-only"]) == {"shared", "parent-only"}
    assert store.owned(SOURCE, FORK, ["shared", "fork-only"]) == {"fork-only"}


def test_the_fork_relation_does_not_depend_on_the_order_of_recording(tmp_path):
    results = []
    for order in ([PARENT, FORK], [FORK, PARENT]):
        store = _EndpointStore(tmp_path / f"rule2-{len(results)}.db")
        for key in order:
            if key == PARENT:
                store.record(SOURCE, PARENT, EARLY, {"shared": ""}, [PARENT_UUID])
            else:
                store.record(SOURCE, FORK, EARLY, {"shared": ""}, [PARENT_UUID, FORK_UUID])
        results.append((store.owned(SOURCE, PARENT, ["shared"]), store.owned(SOURCE, FORK, ["shared"])))
        store.close()
    assert results[0] == results[1] == ({"shared"}, set())


def test_a_fork_of_a_fork_gives_each_turn_to_the_session_that_wrote_it(store):
    """
    A is the parent, B forks A, C forks B. A's turn is copied into B and C with A named; B's own turn is copied into C
    with B named. The shared turn goes to A, B's turn to B, and C keeps only its own.
    """
    a_copies = {"a-shared": PARENT_UUID}
    b_copies = {"a-shared": PARENT_UUID, "b-turn": THIRD_UUID}
    c_copies = {"a-shared": PARENT_UUID, "b-turn": THIRD_UUID, "c-turn": GRANDCHILD_UUID}
    store.record(SOURCE, PARENT, EARLY, a_copies, [PARENT_UUID])
    store.record(SOURCE, main_key(THIRD_UUID), EARLY, b_copies, [PARENT_UUID, THIRD_UUID])
    store.record(SOURCE, main_key(GRANDCHILD_UUID), EARLY, c_copies, [PARENT_UUID, THIRD_UUID, GRANDCHILD_UUID])

    assert store.owned(SOURCE, PARENT, ["a-shared"]) == {"a-shared"}
    assert store.owned(SOURCE, main_key(THIRD_UUID), ["a-shared", "b-turn"]) == {"b-turn"}
    assert store.owned(SOURCE, main_key(GRANDCHILD_UUID), ["a-shared", "b-turn", "c-turn"]) == {"c-turn"}


@pytest.mark.parametrize("order", list(itertools.permutations(["a", "b", "c"])))
def test_a_fork_of_a_fork_gives_the_same_owners_in_every_recording_order(tmp_path, order):
    keys = {"a": PARENT, "b": main_key(THIRD_UUID), "c": main_key(GRANDCHILD_UUID)}
    recorded = {
        "a": ({"a-shared": PARENT_UUID}, [PARENT_UUID]),
        "b": ({"a-shared": PARENT_UUID, "b-turn": THIRD_UUID}, [PARENT_UUID, THIRD_UUID]),
        "c": ({"a-shared": PARENT_UUID, "b-turn": THIRD_UUID, "c-turn": GRANDCHILD_UUID},
              [PARENT_UUID, THIRD_UUID, GRANDCHILD_UUID]),
    }
    store = _EndpointStore(tmp_path / f"chain-{''.join(order)}.db")
    for name in order:
        copies, named = recorded[name]
        store.record(SOURCE, keys[name], EARLY, copies, named)

    assert store.owned(SOURCE, keys["a"], ["a-shared"]) == {"a-shared"}
    assert store.owned(SOURCE, keys["b"], ["a-shared", "b-turn"]) == {"b-turn"}
    assert store.owned(SOURCE, keys["c"], ["a-shared", "b-turn", "c-turn"]) == {"c-turn"}
    store.close()


def test_a_subagent_whose_copies_name_the_parent_yields_to_the_parent(store):
    """A named uuid names the main session only: the subagent's copies name the parent's main key, which owns."""
    _parent(store)
    store.record(SOURCE, SUBAGENT, LATER, {"shared": PARENT_UUID}, [PARENT_UUID])

    assert store.owned(SOURCE, PARENT, ["shared"]) == {"shared"}
    assert store.owned(SOURCE, SUBAGENT, ["shared"]) == set()


def test_a_named_session_that_holds_nothing_is_not_an_owner(store):
    """A copy that names a session holding no such id falls through to the fallback."""
    store.record(SOURCE, FORK, LATER, {"shared": PARENT_UUID}, [PARENT_UUID, FORK_UUID])
    store.record(SOURCE, SUBAGENT, EARLY, {"shared": ""}, [])

    assert store.owned(SOURCE, SUBAGENT, ["shared"]) == {"shared"}
    assert store.owned(SOURCE, FORK, ["shared"]) == set()


# ---------------------------------------------------------------------------
# The fallback (rule 3): earliest first turn, then the smaller key
# ---------------------------------------------------------------------------

def test_with_no_naming_the_earliest_first_turn_owns_a_shared_id(store):
    store.record(SOURCE, FORK, LATER, {"shared": ""}, [])
    store.record(SOURCE, PARENT, EARLY, {"shared": ""}, [])

    assert store.owned(SOURCE, PARENT, ["shared"]) == {"shared"}
    assert store.owned(SOURCE, FORK, ["shared"]) == set()


def test_with_no_naming_and_equal_first_turns_the_smaller_key_owns(store):
    store.record(SOURCE, FORK, EARLY, {"shared": ""}, [])
    losers = store.record(SOURCE, PARENT, EARLY, {"shared": ""}, [])

    assert losers == {FORK}
    assert store.owned(SOURCE, PARENT, ["shared"]) == {"shared"}
    assert store.owned(SOURCE, FORK, ["shared"]) == set()


def test_the_fallback_does_not_depend_on_the_order_of_recording(tmp_path):
    results = []
    for order in ([PARENT, FORK], [FORK, PARENT]):
        store = _EndpointStore(tmp_path / f"fallback-{len(results)}.db")
        for key in order:
            store.record(SOURCE, key, EARLY, {"shared": ""}, [])
        results.append((store.owned(SOURCE, PARENT, ["shared"]), store.owned(SOURCE, FORK, ["shared"])))
        store.close()
    assert results[0] == results[1] == ({"shared"}, set())


def test_an_id_no_session_has_recorded_is_owned_by_the_caller(store):
    assert store.owned(SOURCE, FORK, ["never-seen"]) == {"never-seen"}


def test_sources_do_not_share_ownership(store):
    _parent(store)

    assert store.owned("other-source", FORK, ["shared"]) == {"shared"}


def test_first_turns_in_mixed_timestamp_forms_order_by_the_instant_not_the_text(store):
    """A first turn at 09:30+01:00 is 08:30Z, earlier than the parent's 09:00Z, so the fork owns the shared id."""
    store.record(SOURCE, PARENT, "2026-11-18T09:00:00Z", {"shared": ""}, [])
    losers = store.record(SOURCE, FORK, "2026-11-18T09:30:00+01:00", {"shared": ""}, [])

    assert losers == {PARENT}
    assert store.owned(SOURCE, FORK, ["shared"]) == {"shared"}
    assert store.owned(SOURCE, PARENT, ["shared"]) == set()


def test_a_session_with_no_usable_first_turn_time_sorts_after_one_that_has_it(store):
    """A missing or unparseable time counts as missing, and a session with no time loses the shared id."""
    store.record(SOURCE, PARENT, "not a timestamp", {"shared": ""}, [])
    store.record(SOURCE, FORK, LATER, {"shared": ""}, [])

    assert store.owned(SOURCE, FORK, ["shared"]) == {"shared"}
    assert store.owned(SOURCE, PARENT, ["shared"]) == set()


def test_two_sessions_without_a_time_are_ordered_by_key(store):
    store.record(SOURCE, FORK, "", {"shared": ""}, [])
    store.record(SOURCE, PARENT, "", {"shared": ""}, [])

    assert store.owned(SOURCE, PARENT, ["shared"]) == {"shared"}
    assert store.owned(SOURCE, FORK, ["shared"]) == set()


def test_first_turn_is_kept_from_the_first_recording(store):
    """A later record with a different first turn does not move the session's place in the order."""
    store.record(SOURCE, FORK, EARLY, {"fork-a": ""}, [])
    store.record(SOURCE, PARENT, LATER, {"shared": ""}, [])
    store.record(SOURCE, FORK, LATER, {"shared": ""}, [])

    assert store.owned(SOURCE, FORK, ["shared"]) == {"shared"}


# ---------------------------------------------------------------------------
# Sessions whose owned turns change
# ---------------------------------------------------------------------------

def test_a_recording_that_moves_the_owner_reports_the_loser_and_the_gainer(store):
    """X owns by the fallback. Y is named by the fork S's copy, so Y takes the id: X loses it and Y gains it."""
    x_key, y_key, s_key = main_key(THIRD_UUID), PARENT, FORK
    store.record(SOURCE, x_key, EARLY, {"shared": ""}, [THIRD_UUID])
    store.record(SOURCE, y_key, LATER, {"shared": ""}, [PARENT_UUID])
    changed = store.record(SOURCE, s_key, LATER, {"shared": PARENT_UUID}, [PARENT_UUID, FORK_UUID])

    assert changed == {x_key, y_key}
    assert store.owned(SOURCE, y_key, ["shared"]) == {"shared"}


def test_forgetting_the_session_that_held_a_copy_hands_the_id_back(store):
    """Removing the named writer returns the id to the holder the fallback picks, and that holder is reported."""
    x_key = main_key(THIRD_UUID)
    store.record(SOURCE, x_key, EARLY, {"shared": ""}, [THIRD_UUID])
    store.record(SOURCE, PARENT, LATER, {"shared": ""}, [PARENT_UUID])
    store.record(SOURCE, FORK, LATER, {"shared": PARENT_UUID}, [PARENT_UUID, FORK_UUID])

    assert store.forget(SOURCE, PARENT) == {x_key}
    assert store.owned(SOURCE, x_key, ["shared"]) == {"shared"}


# ---------------------------------------------------------------------------
# Forgetting a removed session
# ---------------------------------------------------------------------------

def test_removing_the_parent_gives_the_fork_its_turns_back(store):
    _parent(store)
    _fork(store)

    successors = store.forget(SOURCE, PARENT)

    assert successors == {FORK}
    assert store.owned(SOURCE, FORK, ["shared", "fork-only"]) == {"shared", "fork-only"}


def test_forgetting_a_non_owner_changes_no_one(store):
    _parent(store)
    _fork(store)

    assert store.forget(SOURCE, FORK) == set()
    assert store.owned(SOURCE, PARENT, ["shared"]) == {"shared"}


def test_forgetting_a_session_with_no_successor_names_nobody(store):
    store.record(SOURCE, PARENT, EARLY, {"only-parent": ""}, [])

    assert store.forget(SOURCE, PARENT) == set()


def test_forgetting_the_parent_removes_its_names_so_the_fork_stands_alone(store):
    """Once the parent is gone, the fork's copies name nothing that holds the id, and the fork keeps the shared turn."""
    _parent(store)
    _fork(store)
    store.forget(SOURCE, PARENT)
    store.record(SOURCE, FORK, EARLY, {"shared": PARENT_UUID, "fork-only": FORK_UUID}, [PARENT_UUID, FORK_UUID])

    assert store.owned(SOURCE, FORK, ["shared", "fork-only"]) == {"shared", "fork-only"}


# ---------------------------------------------------------------------------
# Subagent keys
# ---------------------------------------------------------------------------

def test_subagent_keys_are_independent_candidates_on_the_fallback(store):
    """A subagent transcript that names nothing and shares an id with its parent competes on its own first turn."""
    store.record(SOURCE, PARENT, LATER, {"shared": ""}, [])
    losers = store.record(SOURCE, SUBAGENT, EARLY, {"shared": ""}, [])

    assert losers == {PARENT}
    assert store.owned(SOURCE, SUBAGENT, ["shared"]) == {"shared"}


# ---------------------------------------------------------------------------
# Force primitives
# ---------------------------------------------------------------------------

def test_queue_force_pending_sets_pending_with_no_retries_used(tmp_path):
    db = StateDB(str(tmp_path / "queue.db"))
    path = "/srv/nas/owner-a/session.jsonl"
    db.discover_or_update(path, "owner-a", 1.0, origin_path=path, source_id=SOURCE)
    db.mark_completed(path, chunk_count=2)
    conn = sqlite3.connect(db._db_path)
    conn.execute("UPDATE ingestion_queue SET retry_count = 3 WHERE file_path = ?", (path,))
    conn.commit()
    conn.close()

    db.force_pending(path)

    conn = sqlite3.connect(db._db_path)
    conn.row_factory = sqlite3.Row
    row = dict(conn.execute("SELECT status, retry_count FROM ingestion_queue WHERE file_path = ?", (path,)).fetchone())
    conn.close()
    assert row == {"status": "pending", "retry_count": 0}
    db.close()


def test_endpoint_clear_content_hash_keeps_status_and_forgets_only_the_hash(tmp_path):
    state = EndpointState(str(tmp_path / "state.db"))
    state.put(SOURCE, FORK, size=10, mtime=1.0, content_hash="h", status="completed", chunk_count=4)

    state.clear_content_hash(SOURCE, FORK)

    row = state.rows(SOURCE)[FORK]
    assert row["content_hash"] is None
    assert row["status"] == "completed"
    assert row["chunk_count"] == 4
    state.close()


# ---------------------------------------------------------------------------
# Migrations
# ---------------------------------------------------------------------------

def _tables(path: Path) -> set[str]:
    conn = sqlite3.connect(path)
    try:
        return {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        conn.close()


def _columns(path: Path, table: str) -> set[str]:
    conn = sqlite3.connect(path)
    try:
        return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
    finally:
        conn.close()


def _user_version(path: Path) -> int:
    conn = sqlite3.connect(path)
    try:
        return conn.execute("PRAGMA user_version").fetchone()[0]
    finally:
        conn.close()


MESSAGE_TABLES = {"claude_message_sessions", "claude_session_first_turn", "claude_session_names"}


def test_endpoint_fresh_database_has_the_message_tables_and_the_origin_column(tmp_path):
    path = tmp_path / "fresh.db"
    state = EndpointState(str(path))
    state.close()

    assert _user_version(path) == ENDPOINT_SCHEMA_VERSION == 2
    assert {"items"} | MESSAGE_TABLES <= _tables(path)
    assert "origin_session" in _columns(path, "claude_message_sessions")


def test_endpoint_v1_database_upgrades_in_place_with_its_items_intact(tmp_path):
    path = tmp_path / "v1.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE items (source_id TEXT NOT NULL, key TEXT NOT NULL, size INTEGER, mtime REAL, "
        "content_hash TEXT, status TEXT NOT NULL CHECK (status IN ('pending', 'completed', 'ignored', 'failed')), "
        "request_id TEXT, reason TEXT, chunk_count INTEGER, missing_since TEXT, updated_at TEXT NOT NULL, "
        "PRIMARY KEY (source_id, key))"
    )
    conn.execute(
        "INSERT INTO items VALUES (?, ?, 10, 1.0, 'hash-1', 'completed', 'req-1', NULL, 3, NULL, '2026-11-18T00:00:00+00:00')",
        (SOURCE, FORK),
    )
    conn.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()

    state = EndpointState(str(path))
    try:
        row = state.rows(SOURCE)[FORK]
        assert (row["content_hash"], row["status"], row["chunk_count"]) == ("hash-1", "completed", 3)
        state.record_session_turns(SOURCE, PARENT, EARLY, {"shared": ""}, ())
    finally:
        state.close()

    assert _user_version(path) == 2
    assert MESSAGE_TABLES <= _tables(path)


def test_endpoint_newer_version_is_refused_and_the_file_is_left_alone(tmp_path):
    path = tmp_path / "newer.db"
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA user_version = 3")
    conn.commit()
    conn.close()

    with pytest.raises(RuntimeError, match="schema version 3"):
        EndpointState(str(path))
    assert _user_version(path) == 3
    assert _tables(path) == set()


def test_endpoint_read_only_on_a_v1_file_treats_every_id_as_owned(tmp_path):
    """A dry run on a version 1 file reads no message table, so it claims nothing and owns every id."""
    path = tmp_path / "v1-ro.db"
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE items (source_id TEXT NOT NULL, key TEXT NOT NULL, size INTEGER, mtime REAL, "
        "content_hash TEXT, status TEXT NOT NULL, request_id TEXT, reason TEXT, chunk_count INTEGER, "
        "missing_since TEXT, updated_at TEXT NOT NULL, PRIMARY KEY (source_id, key))"
    )
    conn.execute("PRAGMA user_version = 1")
    conn.commit()
    conn.close()

    state = EndpointState(str(path), read_only=True)
    try:
        assert state.owned_message_ids(SOURCE, FORK, ("a", "b")) == {"a", "b"}
    finally:
        state.close()


def test_queue_fresh_database_reaches_the_message_table_migration(tmp_path):
    path = tmp_path / "queue.db"
    StateDB(str(path)).close()

    assert _user_version(path) == latest_state_version() == 8
    assert MESSAGE_TABLES <= _tables(path)
    assert "origin_session" in _columns(path, "claude_message_sessions")


def test_queue_older_database_upgrades_with_its_rows_intact(tmp_path):
    path = tmp_path / "older.db"
    db = StateDB(str(path))
    db.discover_or_update("/srv/nas/owner-a/kept.md", "owner-a", 1.0, origin_path="/srv/nas/owner-a/kept.md",
                          source_id=SOURCE)
    db.close()
    conn = sqlite3.connect(path)
    conn.execute("DROP TABLE claude_message_sessions")
    conn.execute("DROP TABLE claude_session_first_turn")
    conn.execute("PRAGMA user_version = 7")
    conn.commit()
    conn.close()

    upgraded = StateDB(str(path))
    try:
        assert upgraded.record_session_turns(SOURCE, PARENT, EARLY, {"shared": ""}, ()) == set()
    finally:
        upgraded.close()

    assert _user_version(path) == 8
    conn = sqlite3.connect(path)
    kept = conn.execute("SELECT file_path, status FROM ingestion_queue").fetchall()
    conn.close()
    assert kept == [("/srv/nas/owner-a/kept.md", "pending")]


# ---------------------------------------------------------------------------
# Backfill on an existing database: both sessions unrecorded, both key orders (design §4.2, D11)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("order", ["parent-first", "fork-first"])
def test_backfill_of_unrecorded_fork_and_parent_forces_only_the_fork(store, order):
    """Recording the two in either order forces the fork, and never the parent, which owns every id it carries."""
    parent_rows = {"shared": PARENT_UUID, "parent-only": PARENT_UUID}
    fork_rows = {"shared": PARENT_UUID, "fork-only": FORK_UUID}
    recordings = [
        (PARENT, EARLY, parent_rows, [PARENT_UUID]),
        (FORK, EARLY, fork_rows, [PARENT_UUID, FORK_UUID]),
    ]
    if order == "fork-first":
        recordings.reverse()

    # Mirrors the caller (ragnart/sync_submit.py _claim_session): a session is forced when a recording changes it, or
    # when it does not own every id it carries after its own recording.
    forced: set[str] = set()
    for key, first, rows, named in recordings:
        forced |= store.record(SOURCE, key, first, rows, named)
        if store.owned(SOURCE, key, list(rows)) != set(rows):
            forced.add(key)

    assert forced == {FORK}
    assert store.owned(SOURCE, PARENT, ["shared", "parent-only"]) == {"shared", "parent-only"}
    assert store.owned(SOURCE, FORK, ["shared", "fork-only"]) == {"fork-only"}
