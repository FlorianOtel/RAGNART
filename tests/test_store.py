"""
Tests for the project methods of ragnart/store.py StoreDB.

Covers upsert_project (insert, update, and an upsert over the seeded 'global' row),
replace_project_tags, project_tags, project_ids_by_tag, list_projects (shape: no parent,
mode or inherit_access), list_sources (no secret), and remove_project (tags, references
in both directions, grants; other projects untouched).

Also covers the sources methods (register_source, source_by_id, sources_with_secret) and the
intake methods (insert_intake, intake_by_id, next_intake, update_intake, delete_intake_for_source).

Every test runs on a StoreDB in tmp_path. No queue database and no Qdrant server are used.
"""

from __future__ import annotations

import sqlite3

import pytest

from ragnart.store import StoreDB
from ragnart.schema import SOURCE_ID_NAS


@pytest.fixture
def store(tmp_path):
    db = StoreDB(str(tmp_path / "store.db"))
    yield db
    db.close()


def _project(store: StoreDB, project_id: str, name: str | None = None) -> None:
    """
    Insert one project. Its name is the id unless given: project names are unique (migration 4), so a
    shared default name would make the second project's insert fail.
    """
    store.upsert_project(project_id, f"/nas/{project_id}", name or project_id, "tester", SOURCE_ID_NAS)


def test_upsert_inserts_a_new_project(store) -> None:
    store.upsert_project("pid-a", "/nas/a", "Alpha", "tester", SOURCE_ID_NAS)

    row = {p["id"]: p for p in store.list_projects()}["pid-a"]
    assert row == {
        "id": "pid-a",
        "path": "/nas/a",
        "name": "Alpha",
        "owner": "tester",
        "home_source_id": SOURCE_ID_NAS,
        "missing_since": None,
    }


def test_upsert_updates_the_row_with_the_same_id(store) -> None:
    store.upsert_project("pid-a", "/nas/a", "Alpha", "tester", SOURCE_ID_NAS)

    store.upsert_project("pid-a", "/nas/moved", "Alpha Renamed", "someone", SOURCE_ID_NAS)

    projects = [p for p in store.list_projects() if p["id"] == "pid-a"]
    assert len(projects) == 1
    assert projects[0]["path"] == "/nas/moved"
    assert projects[0]["name"] == "Alpha Renamed"
    assert projects[0]["owner"] == "someone"


def test_upsert_over_the_seeded_global_row_updates_it_in_place(store) -> None:
    store.upsert_project("global", "/nas/global", "Global Renamed", "tester", SOURCE_ID_NAS)

    globals_ = [p for p in store.list_projects() if p["id"] == "global"]
    assert len(globals_) == 1
    assert globals_[0]["name"] == "Global Renamed"


def test_list_projects_has_the_v04_columns(store) -> None:
    _project(store, "pid-a")

    for project in store.list_projects():
        assert set(project) == {"id", "path", "name", "owner", "home_source_id", "missing_since"}


def _row(store, project_id: str) -> dict:
    return {p["id"]: p for p in store.list_projects()}[project_id]


def test_set_project_missing_since_is_set_once_and_upsert_clears_it(store) -> None:
    """The first missing sighting keeps its time; a later one does not move it; a publish clears it (NB-1)."""
    store.upsert_project("pid-a", "/nas/a", "Alpha", "tester", SOURCE_ID_NAS)

    store.set_project_missing_since("pid-a", "2026-12-01T10:00:00+00:00")
    store.set_project_missing_since("pid-a", "2026-12-08T10:00:00+00:00")
    assert _row(store, "pid-a")["missing_since"] == "2026-12-01T10:00:00+00:00"

    store.upsert_project("pid-a", "/nas/a", "Alpha", "tester", SOURCE_ID_NAS)
    assert _row(store, "pid-a")["missing_since"] is None


def test_set_project_missing_since_of_an_unknown_id_changes_nothing(store) -> None:
    before = store.list_projects()

    store.set_project_missing_since("no-such-project", "2026-12-01T10:00:00+00:00")

    assert store.list_projects() == before


def test_project_by_name_returns_missing_since(store) -> None:
    store.upsert_project("pid-a", "/nas/a", "Alpha", "tester", SOURCE_ID_NAS)
    store.set_project_missing_since("pid-a", "2026-12-01T10:00:00+00:00")

    assert store.project_by_name("alpha")["missing_since"] == "2026-12-01T10:00:00+00:00"


def test_project_by_name_finds_the_project_in_any_letter_case(store) -> None:
    store.upsert_project("pid-a", "/nas/a", "ACME-Q2", "tester", SOURCE_ID_NAS)

    found = store.project_by_name("acme-q2")

    assert found == {
        "id": "pid-a",
        "path": "/nas/a",
        "name": "ACME-Q2",
        "owner": "tester",
        "home_source_id": SOURCE_ID_NAS,
        "missing_since": None,
    }


def test_project_by_name_returns_none_for_an_unknown_name(store) -> None:
    _project(store, "pid-a", name="Alpha")

    assert store.project_by_name("Beta") is None


def test_project_by_name_returns_none_for_a_project_with_no_name(store) -> None:
    """A project row with a NULL name cannot match any name."""
    store.upsert_project("pid-a", "/nas/a", None, "tester", SOURCE_ID_NAS)

    assert store.project_by_name("") is None


def test_replace_project_tags_replaces_the_whole_set(store) -> None:
    _project(store, "pid-a")
    store.replace_project_tags("pid-a", {"kind": "customer", "region": "eu"})

    store.replace_project_tags("pid-a", {"kind": "internal"})

    assert store.project_tags("pid-a") == {"kind": "internal"}


def test_project_tags_is_empty_for_a_project_with_none(store) -> None:
    assert store.project_tags("no-such-project") == {}


def test_project_ids_by_tag_returns_sorted_exact_matches(store) -> None:
    for project_id in ("pid-b", "pid-a", "pid-c"):
        _project(store, project_id)
    store.replace_project_tags("pid-b", {"kind": "customer"})
    store.replace_project_tags("pid-a", {"kind": "customer"})
    store.replace_project_tags("pid-c", {"kind": "customers"})

    assert store.project_ids_by_tag("kind", "customer") == ["pid-a", "pid-b"]
    assert store.project_ids_by_tag("kind", "nothing") == []


def test_list_sources_returns_no_secret_column(store) -> None:
    sources = store.list_sources()

    assert [s["id"] for s in sources] == sorted(s["id"] for s in sources)
    for source in sources:
        assert set(source) == {"id", "connector", "owner_binding"}


def test_remove_project_deletes_its_tags_references_grants_and_row(store) -> None:
    _project(store, "pid-a")
    _project(store, "pid-b")
    store.replace_project_tags("pid-a", {"kind": "customer"})
    store._conn.executemany(
        "INSERT INTO project_references (project_id, kind, target_id, working) VALUES (?, ?, ?, ?)",
        [
            ("pid-a", "session", "sess-1", 0),     # a reference the removed project makes
            ("pid-b", "project", "pid-a", 0),      # a reference another project makes to the removed one
            ("pid-b", "session", "sess-2", 0),     # an unrelated reference, must survive
        ],
    )
    store._conn.execute(
        "INSERT INTO grants (project_id, principal, role) VALUES ('pid-a', 'owner-b', 'reader')"
    )
    store._conn.execute(
        "INSERT INTO grants (project_id, principal, role) VALUES ('pid-b', 'owner-b', 'reader')"
    )
    store._conn.commit()

    store.remove_project("pid-a")

    assert [p["id"] for p in store.list_projects()] == ["global", "pid-b"]
    assert store.project_tags("pid-a") == {}
    refs = store._conn.execute(
        "SELECT project_id, kind, target_id FROM project_references ORDER BY project_id, target_id"
    ).fetchall()
    assert [tuple(r) for r in refs] == [("pid-b", "session", "sess-2")]
    grants = store._conn.execute("SELECT project_id FROM grants").fetchall()
    assert [g["project_id"] for g in grants] == ["pid-b"]


# ---------------------------------------------------------------------------
# Sources: registration, lookup and the case-insensitive id rule
# ---------------------------------------------------------------------------

def _register_mbp(store: StoreDB) -> None:
    """Register the endpoint source 'MBP' with a fixed hash, owned by owner-a."""
    store.register_source("MBP", "filesystem", "endpoint", "owner-a", "hash-mbp")


def test_register_source_stores_the_id_in_its_case(store) -> None:
    _register_mbp(store)

    assert store.source_by_id("MBP")["id"] == "MBP"


def test_source_by_id_is_case_insensitive_and_returns_the_stored_id(store) -> None:
    _register_mbp(store)

    found = store.source_by_id("mbp")

    assert found == {
        "id": "MBP",
        "connector": "filesystem",
        "kind": "endpoint",
        "owner": "owner-a",
        "secret_hash": "hash-mbp",
    }


def test_source_by_id_finds_a_seeded_registry_source_in_any_case(store) -> None:
    found = store.source_by_id("NAS")

    assert found["id"] == SOURCE_ID_NAS
    assert found["kind"] == "registry"
    assert found["owner"] is None
    assert found["secret_hash"] is None


def test_source_by_id_returns_none_for_an_unknown_id(store) -> None:
    assert store.source_by_id("nope") is None


def test_list_sources_never_returns_the_secret_hash(store) -> None:
    _register_mbp(store)

    for source in store.list_sources():
        assert "secret_hash" not in source
        assert set(source) == {"id", "connector", "owner_binding"}


@pytest.mark.parametrize("source_id", ["Nas", "NAS", "claude-LINUX-shared-nfs"])
def test_registering_a_case_only_duplicate_of_a_seeded_source_is_refused(store, source_id) -> None:
    with pytest.raises(ValueError, match="already registered"):
        store.register_source(source_id, "filesystem", "endpoint", "owner-a", "hash-x")


def test_registering_a_case_only_duplicate_of_an_endpoint_source_is_refused(store) -> None:
    _register_mbp(store)

    with pytest.raises(ValueError, match="already registered"):
        store.register_source("mbp", "filesystem", "endpoint", "owner-a", "hash-y")


@pytest.mark.parametrize("source_id", ["TAG", "Global", "has:colon", "has_underscore", ""])
def test_registering_an_invalid_or_reserved_id_is_refused(store, source_id) -> None:
    with pytest.raises(ValueError):
        store.register_source(source_id, "filesystem", "endpoint", "owner-a", "hash-z")


def test_registering_an_unknown_kind_is_refused(store) -> None:
    with pytest.raises(ValueError, match="unknown source kind"):
        store.register_source("MBP", "filesystem", "bogus", "owner-a", "hash-z")


# ---------------------------------------------------------------------------
# Intake: round trip, claim order, updates, per-source delete
# ---------------------------------------------------------------------------

def test_intake_round_trip_keeps_the_payload_and_starts_received(store) -> None:
    request_id = store.insert_intake(
        "MBP", "upsert", "/Users/owner-a/src-a/a.md",
        file_type="md", text="hello", metadata={"owner": "owner-a"},
    )

    row = store.intake_by_id(request_id)

    assert len(request_id) == 32  # uuid4 hex
    assert row["id"] == request_id
    assert row["source_id"] == "MBP"
    assert row["kind"] == "upsert"
    assert row["key"] == "/Users/owner-a/src-a/a.md"
    assert row["file_type"] == "md"
    assert row["text"] == "hello"
    assert row["metadata"] == {"owner": "owner-a"}
    assert row["status"] == "received"
    assert row["created_at"] == row["updated_at"]


def test_intake_by_id_returns_none_for_an_unknown_request(store) -> None:
    assert store.intake_by_id("0" * 32) is None


def test_intake_metadata_none_stays_none(store) -> None:
    request_id = store.insert_intake("MBP", "delete", "/Users/owner-a/src-a/a.md")

    assert store.intake_by_id(request_id)["metadata"] is None


def test_intake_rejects_an_unknown_kind(store) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        store.insert_intake("MBP", "rename", "/Users/owner-a/src-a/a.md")


def test_next_intake_claims_in_insertion_order_and_marks_processing(store) -> None:
    first = store.insert_intake("MBP", "delete", "/k/1")
    second = store.insert_intake("MBP", "delete", "/k/2")
    third = store.insert_intake("MBP", "delete", "/k/3")

    claimed = [store.next_intake()["id"] for _ in range(3)]

    assert claimed == [first, second, third]
    assert store.intake_by_id(first)["status"] == "processing"
    assert store.next_intake() is None


def test_next_intake_skips_rows_that_are_not_received(store) -> None:
    done = store.insert_intake("MBP", "delete", "/k/done")
    waiting = store.insert_intake("MBP", "delete", "/k/waiting")
    store.update_intake(done, status="completed")

    assert store.next_intake()["id"] == waiting


def test_update_intake_sets_result_columns_and_bumps_updated_at(store) -> None:
    request_id = store.insert_intake("MBP", "upsert", "/k/1", text="x")
    before = store.intake_by_id(request_id)

    store.update_intake(request_id, status="completed", chunk_count=3, content_hash="abc",
                           pipeline_version="p1")

    row = store.intake_by_id(request_id)
    assert (row["status"], row["chunk_count"], row["content_hash"], row["pipeline_version"]) == (
        "completed", 3, "abc", "p1",
    )
    assert row["updated_at"] >= before["updated_at"]
    assert row["text"] == "x"  # the request's own payload is untouched


def test_update_intake_refuses_a_request_field_and_an_unknown_name(store) -> None:
    request_id = store.insert_intake("MBP", "upsert", "/k/1", text="x")

    with pytest.raises(ValueError, match="cannot update intake field"):
        store.update_intake(request_id, key="/k/other")
    # A name that is not a column at all is refused before any SQL is built.
    with pytest.raises(ValueError, match="cannot update intake field"):
        store.update_intake(request_id, **{"status = 'completed'; --": "x"})


def test_delete_intake_for_source_removes_only_that_source_in_any_case(store) -> None:
    store.insert_intake("MBP", "delete", "/k/1")
    store.insert_intake("mbp", "delete", "/k/2")
    keep = store.insert_intake("claude-MBP", "delete", "/k/3")

    removed = store.delete_intake_for_source("Mbp")

    assert removed == 2
    assert store.intake_by_id(keep) is not None


def test_insert_intake_uses_the_caller_request_id(store) -> None:
    """A caller-supplied request id is the row's id, so a spool file can be named before the row exists."""
    request_id = store.insert_intake(SOURCE_ID_NAS, "delete", "/nas/a.md", request_id="abc123")

    assert request_id == "abc123"
    assert store.intake_by_id("abc123")["key"] == "/nas/a.md"


def test_insert_intake_stores_owner_tag_and_project_id(store) -> None:
    """The B2 upsert fields are stored on the row as given; when absent they read back as None."""
    with_fields = store.insert_intake(
        "nas", "upsert", "/srv/nas/owner-a/a.md", owner="owner-a", tag="cisco", project_id="global",
    )
    without = store.insert_intake("nas", "upsert", "/srv/nas/owner-a/b.md")

    row = store.intake_by_id(with_fields)
    assert (row["owner"], row["tag"], row["project_id"]) == ("owner-a", "cisco", "global")
    bare = store.intake_by_id(without)
    assert (bare["owner"], bare["tag"], bare["project_id"]) == (None, None, None)


def test_sources_with_secret_lists_every_kind_that_holds_a_hash(store) -> None:
    """sources_with_secret covers registry and endpoint sources alike, and leaves out rows without a hash."""
    store.register_source("MBP", "filesystem", "endpoint", "owner-a", "f" * 64)
    # The seeded registry sources have no secret, so they are not listed until one is stored.
    assert [row["id"] for row in store.sources_with_secret()] == ["MBP"]

    store._conn.execute("UPDATE sources SET secret_hash = ? WHERE id = ?", ("h" * 64, SOURCE_ID_NAS))
    store._conn.commit()

    rows = {row["id"]: row for row in store.sources_with_secret()}
    assert set(rows) == {"MBP", SOURCE_ID_NAS}
    assert rows[SOURCE_ID_NAS]["secret_hash"] == "h" * 64
    assert set(rows[SOURCE_ID_NAS]) == {"id", "connector", "owner", "secret_hash"}


def test_set_secret_hash_replaces_the_hash_of_a_registry_source_in_any_case(store) -> None:
    """set_secret_hash stores the new hash on the row whatever its kind, and matches the id case-insensitively."""
    assert store.set_secret_hash("nas", "a" * 64) is True

    rows = {row["id"]: row for row in store.sources_with_secret()}
    assert rows[SOURCE_ID_NAS]["secret_hash"] == "a" * 64

    # The stored id is 'nas'; a differently cased id still finds the row.
    assert store.set_secret_hash("NAS", "b" * 64) is True
    assert store.source_by_id("nas")["secret_hash"] == "b" * 64


def test_set_secret_hash_for_an_unknown_id_changes_nothing(store) -> None:
    assert store.set_secret_hash("no-such-source", "c" * 64) is False
    assert store.sources_with_secret() == []


# ---------------------------------------------------------------------------
# Registry bookkeeping (v0.4b S2): owner_binding, sources_full, the home-source count, and removal
# ---------------------------------------------------------------------------

def test_register_source_without_owner_binding_stores_none(store) -> None:
    """An earlier caller passes no owner_binding: the column is NULL, as before the new keyword."""
    store.register_source("MBP", "filesystem", "endpoint", "owner-a", "hash-mbp")

    rows = {row["id"]: row for row in store.sources_full()}
    assert rows["MBP"]["owner_binding"] is None


def test_register_source_stores_owner_binding_and_no_secret(store) -> None:
    """A catalogue registry source: kind registry, no owner, no secret hash, the binding text kept."""
    store.register_source(
        "example-reg", "filesystem", kind="registry", owner=None, secret_hash=None,
        owner_binding="crawl roots mapping in ragnart.yaml",
    )

    row = store.source_by_id("example-reg")
    assert row == {
        "id": "example-reg",
        "connector": "filesystem",
        "kind": "registry",
        "owner": None,
        "secret_hash": None,
    }
    assert {r["id"]: r for r in store.sources_full()}["example-reg"]["owner_binding"] == (
        "crawl roots mapping in ragnart.yaml"
    )


def test_sources_full_returns_every_column_sorted_by_id(store) -> None:
    store.register_source("MBP", "filesystem", "endpoint", "owner-a", "hash-mbp", owner_binding=None)

    rows = store.sources_full()

    assert [row["id"] for row in rows] == sorted(row["id"] for row in rows)
    assert set(rows[0]) == {"id", "connector", "kind", "owner", "owner_binding", "secret_hash"}
    assert {row["id"] for row in rows} >= {SOURCE_ID_NAS, "MBP"}


def test_project_count_for_home_source_counts_homed_projects(store) -> None:
    assert store.project_count_for_home_source(SOURCE_ID_NAS) == 0

    _project(store, "pid-a")
    _project(store, "pid-b")

    assert store.project_count_for_home_source(SOURCE_ID_NAS) == 2
    # The id is compared case-insensitively.
    assert store.project_count_for_home_source(SOURCE_ID_NAS.upper()) == 2
    assert store.project_count_for_home_source("no-such-source") == 0


def test_remove_registry_source_deletes_an_unused_registry_row(store) -> None:
    store.register_source("example-reg", "filesystem", "registry", None, None)

    assert store.remove_registry_source("EXAMPLE-REG") is True
    assert store.source_by_id("example-reg") is None


def test_remove_registry_source_removes_a_seeded_registry_row(store) -> None:
    # The seeded 'nas' row is a registry source with no secret: the guard lets it go.
    assert store.remove_registry_source(SOURCE_ID_NAS) is True
    assert store.source_by_id(SOURCE_ID_NAS) is None


def test_remove_registry_source_returns_false_for_an_unknown_id(store) -> None:
    assert store.remove_registry_source("no-such-source") is False


def test_remove_registry_source_refuses_an_endpoint_row(store) -> None:
    _register_mbp(store)

    with pytest.raises(ValueError, match="kind"):
        store.remove_registry_source("MBP")
    assert store.source_by_id("MBP") is not None


def test_remove_registry_source_refuses_a_registry_row_holding_a_secret_hash(store) -> None:
    store.register_source("hashed-reg", "filesystem", "registry", None, "h" * 64)

    with pytest.raises(ValueError, match="secret"):
        store.remove_registry_source("hashed-reg")
    assert store.source_by_id("hashed-reg")["secret_hash"] == "h" * 64
