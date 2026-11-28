"""
Tests for scope resolution (ragnart/scope.py), grammar as in docs/RAGNART-design.md §8.8.

Every test runs on a real RegistryDB in tmp_path with a small fixed set of ragnart
projects. No mocks, no Qdrant, no NAS. The projects are seeded through the public
upsert_project / replace_project_tags calls, the same ones the marker sync uses.

Seeded layout (the reserved 'global' row is present from the migrations). Every
project is homed in the `nas` source:

    /mnt/nfs/x/proj          id p-root   tags kind=customer
    /mnt/nfs/x/proj/sub      id p-child  tags kind=internal
    /mnt/nfs/y/other         id p-other  tags kind=customer
"""

from __future__ import annotations

import pytest

from conftest import TEST_CATALOGUE
from ragnart.registry import RegistryDB
from ragnart.schema import (
    FIELD_PROJECT_ID,
    FIELD_SOURCE_ID,
    GLOBAL_PROJECT_ID,
    SOURCE_ID_CLAUDE_LINUX_SHARED_NFS,
    SOURCE_ID_NAS,
    SOURCE_ID_OPENCODE_K11,
)
from ragnart.scope import ScopeError
from ragnart.scope import resolve_scope as _resolve_scope


def resolve_scope(scope_terms, registry_db, principal=None):
    """Resolve with the test catalogue: resolve_scope takes the catalogue to name the sources a path term may use."""
    return _resolve_scope(scope_terms, registry_db, TEST_CATALOGUE, principal)

OWNER = "tester"
ROOT_PATH = "/mnt/nfs/x/proj"
CHILD_PATH = "/mnt/nfs/x/proj/sub"
OTHER_PATH = "/mnt/nfs/y/other"


def _new_db(tmp_path) -> RegistryDB:
    """Return a fresh RegistryDB with the three test projects and their tags seeded."""
    registry_db = RegistryDB(str(tmp_path / "registry.db"))
    seed = [
        ("p-root", ROOT_PATH, "Root", {"kind": "customer"}),
        ("p-child", CHILD_PATH, "Child", {"kind": "internal"}),
        ("p-other", OTHER_PATH, "Other", {"kind": "customer"}),
    ]
    for project_id, path, name, tags in seed:
        registry_db.upsert_project(project_id, path, name, OWNER, SOURCE_ID_NAS)
        registry_db.replace_project_tags(project_id, tags)
    return registry_db


def _selected_ids(echo: dict) -> set[str]:
    """Return the set of project ids in a scope echo."""
    return {p["id"] for p in echo["projects"]}


def _filter_ids(query_filter) -> list[str]:
    """Return the project_id values a non-None scope filter restricts to."""
    assert len(query_filter.must) == 1
    condition = query_filter.must[0]
    assert condition.key == FIELD_PROJECT_ID
    return list(condition.match.any)


def _nas(path: str) -> str:
    """Return a path term qualified by the nas source, as a caller sends it."""
    return f"{SOURCE_ID_NAS}:{path}"


# ----------------------------------------------------------------------
# all

def test_all_returns_no_filter_and_echoes_every_project_plus_global(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["all"], registry_db)

    assert query_filter is None
    assert echo["all"] is True
    assert echo["global"] is True
    assert _selected_ids(echo) == {"p-root", "p-child", "p-other"}
    # The echo carries the public view only, with the source each project is homed in.
    root = next(p for p in echo["projects"] if p["id"] == "p-root")
    assert root == {"id": "p-root", "path": ROOT_PATH, "name": "Root", "source_id": SOURCE_ID_NAS}


def test_all_with_other_terms_still_returns_no_filter(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["all", _nas(ROOT_PATH)], registry_db)

    assert query_filter is None
    assert echo["all"] is True


def test_all_still_validates_every_other_term(tmp_path):
    # A bare path next to `all` is still refused: every term is validated.
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="must name its source"):
        resolve_scope(["all", ROOT_PATH], registry_db)


# ----------------------------------------------------------------------
# <source>:<path> exact

def test_exact_path_term_matches_one_project(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([_nas(ROOT_PATH)], registry_db)

    assert _filter_ids(query_filter) == ["p-root"]
    assert echo == {
        "all": False,
        "global": False,
        "sources": [],
        "projects": [{"id": "p-root", "path": ROOT_PATH, "name": "Root", "source_id": SOURCE_ID_NAS}],
    }


def test_exact_path_term_does_not_match_descendants(tmp_path):
    registry_db = _new_db(tmp_path)

    _, echo = resolve_scope([_nas(ROOT_PATH)], registry_db)

    assert "p-child" not in _selected_ids(echo)


def test_unknown_path_raises_scope_error(tmp_path):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="no ragnart project at this path"):
        resolve_scope([_nas("/mnt/nfs/x/not-a-project")], registry_db)


# ----------------------------------------------------------------------
# <source>:<path>/ subtree

def test_trailing_slash_term_matches_project_and_descendants(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([_nas(f"{ROOT_PATH}/")], registry_db)

    assert sorted(_filter_ids(query_filter)) == ["p-child", "p-root"]
    assert _selected_ids(echo) == {"p-root", "p-child"}


def test_trailing_slash_term_on_non_project_base_returns_projects_below(tmp_path):
    # /mnt/nfs/x is not itself a ragnart project, but two projects sit below it.
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([_nas("/mnt/nfs/x/")], registry_db)

    assert sorted(_filter_ids(query_filter)) == ["p-child", "p-root"]
    assert _selected_ids(echo) == {"p-root", "p-child"}


def test_trailing_slash_does_not_match_sibling_with_shared_prefix(tmp_path):
    # /mnt/nfs/x/proj/ must not match a sibling named /mnt/nfs/x/proj-extra.
    registry_db = _new_db(tmp_path)
    registry_db.upsert_project("p-sibling", "/mnt/nfs/x/proj-extra", "Sibling", OWNER, SOURCE_ID_NAS)

    _, echo = resolve_scope([_nas(f"{ROOT_PATH}/")], registry_db)

    assert "p-sibling" not in _selected_ids(echo)


def test_trailing_slash_term_with_no_projects_below_raises(tmp_path):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="no ragnart project at or below"):
        resolve_scope([_nas("/mnt/nfs/nowhere/")], registry_db)


# ----------------------------------------------------------------------
# Source qualification: bare paths, unknown sources, sources that hold no projects

@pytest.mark.parametrize("bare_term", [ROOT_PATH, f"{ROOT_PATH}/", "/mnt/nfs/x/"])
def test_bare_path_term_is_refused_as_unqualified(tmp_path, bare_term):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="a path term must name its source, e.g. nas:<path>"):
        resolve_scope([bare_term], registry_db)


def test_unknown_source_is_refused(tmp_path):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="unknown source 'nsa'"):
        resolve_scope([f"nsa:{ROOT_PATH}"], registry_db)


@pytest.mark.parametrize("source_id", [SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_OPENCODE_K11])
def test_source_that_cannot_hold_projects_is_refused(tmp_path, source_id):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match=f"{source_id} has no project support yet"):
        resolve_scope([f"{source_id}:{ROOT_PATH}"], registry_db)


def test_path_term_only_matches_projects_homed_in_its_source(tmp_path):
    # A project homed in another source is not matched by a nas: term, even at the same path.
    registry_db = _new_db(tmp_path)
    registry_db.upsert_project(
        "p-elsewhere", "/mnt/nfs/x/elsewhere", "Elsewhere", OWNER, SOURCE_ID_OPENCODE_K11,
    )

    with pytest.raises(ScopeError, match="no ragnart project at this path"):
        resolve_scope([_nas("/mnt/nfs/x/elsewhere")], registry_db)


# ----------------------------------------------------------------------
# name (design §8.8): resolved through the registry's project names, never the global row

def test_name_term_selects_the_project_with_that_name(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["name:Root"], registry_db)

    assert _filter_ids(query_filter) == ["p-root"]
    assert echo == {
        "all": False,
        "global": False,
        "sources": [],
        "projects": [{"id": "p-root", "path": ROOT_PATH, "name": "Root", "source_id": SOURCE_ID_NAS}],
    }


@pytest.mark.parametrize("term", ["name:root", "name:ROOT", "name:rOoT"])
def test_name_term_is_case_insensitive(tmp_path, term):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([term], registry_db)

    assert _filter_ids(query_filter) == ["p-root"]
    assert _selected_ids(echo) == {"p-root"}


def test_name_term_unions_with_other_terms(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([_nas(ROOT_PATH), "name:Other"], registry_db)

    assert sorted(_filter_ids(query_filter)) == ["p-other", "p-root"]
    assert _selected_ids(echo) == {"p-root", "p-other"}


def test_unknown_name_raises_scope_error(tmp_path):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="no ragnart project has this name"):
        resolve_scope(["name:Nowhere"], registry_db)


@pytest.mark.parametrize("term", ["name:Global", "name:global"])
def test_name_term_never_selects_the_global_row(tmp_path, term):
    # The reserved 'global' row is named 'Global' in the registry, but it is never a selection.
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="no ragnart project has this name"):
        resolve_scope([term], registry_db)


@pytest.mark.parametrize("bad_term", ["name:", "name:   "])
def test_empty_name_term_raises(tmp_path, bad_term):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="non-empty name"):
        resolve_scope([bad_term], registry_db)


# ----------------------------------------------------------------------
# principal (design D46, P5): accepted by every caller, enforced by nothing yet

def test_principal_is_accepted_and_does_not_change_the_result(tmp_path):
    registry_db = _new_db(tmp_path)

    without = resolve_scope(["tag:kind=customer"], registry_db)
    with_principal = resolve_scope(["tag:kind=customer"], registry_db, principal="florian")

    assert sorted(_filter_ids(with_principal[0])) == sorted(_filter_ids(without[0]))
    assert with_principal[1] == without[1]


def test_principal_with_all_still_returns_no_filter(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["all"], registry_db, principal="someone-else")

    assert query_filter is None
    assert echo["all"] is True


# ----------------------------------------------------------------------
# tag

def test_tag_term_matches_by_project_tags(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["tag:kind=customer"], registry_db)

    assert sorted(_filter_ids(query_filter)) == ["p-other", "p-root"]
    assert _selected_ids(echo) == {"p-root", "p-other"}
    assert echo["global"] is False


def test_tag_term_with_no_matching_project_raises(tmp_path):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="carries this tag"):
        resolve_scope(["tag:kind=vendor"], registry_db)


@pytest.mark.parametrize("bad_term", ["tag:kind", "tag:=customer", "tag:kind=", "tag:"])
def test_malformed_tag_term_raises(tmp_path, bad_term):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="tag:<key>=<value>"):
        resolve_scope([bad_term], registry_db)


# ----------------------------------------------------------------------
# union, errors, global

def test_repeated_terms_union(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([_nas(ROOT_PATH), "tag:kind=customer"], registry_db)

    # p-root is matched by both terms and must appear once.
    assert sorted(_filter_ids(query_filter)) == ["p-other", "p-root"]
    assert sorted(p["id"] for p in echo["projects"]) == ["p-other", "p-root"]


@pytest.mark.parametrize("bad_terms", [[], [""], ["   "], [_nas(ROOT_PATH), ""]])
def test_empty_or_missing_terms_raise(tmp_path, bad_terms):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError):
        resolve_scope(bad_terms, registry_db)


def test_selection_terms_never_include_global(tmp_path):
    registry_db = _new_db(tmp_path)

    selections = [
        [_nas(ROOT_PATH)],
        [_nas(f"{ROOT_PATH}/")],
        [_nas("/mnt/nfs/x/")],
        ["tag:kind=customer"],
        [_nas(ROOT_PATH), "tag:kind=customer"],
    ]
    for terms in selections:
        query_filter, echo = resolve_scope(terms, registry_db)
        assert GLOBAL_PROJECT_ID not in _filter_ids(query_filter), terms
        assert GLOBAL_PROJECT_ID not in _selected_ids(echo), terms
        assert echo["global"] is False, terms
        assert echo["all"] is False, terms


# ----------------------------------------------------------------------
# RegistryDB helper used by scope

def test_project_ids_by_tag_matches_exact_key_and_value(tmp_path):
    registry_db = _new_db(tmp_path)

    assert registry_db.project_ids_by_tag("kind", "customer") == ["p-other", "p-root"]
    assert registry_db.project_ids_by_tag("kind", "internal") == ["p-child"]
    # A value that is a prefix of an existing value must not match.
    assert registry_db.project_ids_by_tag("kind", "custom") == []
    assert registry_db.project_ids_by_tag("other", "customer") == []


# ---------------------------------------------------------------------------
# The source: term (v0.4b S3). OR among source: terms; ANDed with the project terms; bare = whole source.
# ---------------------------------------------------------------------------

def _source_ids_in(query_filter):
    """The sorted source_id values a filter restricts to, or None when it has no source condition."""
    if query_filter is None:
        return None
    conditions = [c for c in query_filter.must if c.key == FIELD_SOURCE_ID]
    if not conditions:
        return None
    (condition,) = conditions
    return sorted(condition.match.any)


def _project_ids_in(query_filter):
    """The sorted project_id values a filter restricts to, or None when it has no project condition."""
    if query_filter is None:
        return None
    conditions = [c for c in query_filter.must if c.key == FIELD_PROJECT_ID]
    if not conditions:
        return None
    (condition,) = conditions
    return sorted(condition.match.any)


def test_bare_source_term_restricts_to_the_whole_source_with_no_project_restriction(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([f"source:{SOURCE_ID_NAS}"], registry_db)

    assert _project_ids_in(query_filter) is None
    assert _source_ids_in(query_filter) == [SOURCE_ID_NAS]
    assert len(query_filter.must) == 1
    assert echo == {"all": False, "global": False, "projects": [], "sources": [SOURCE_ID_NAS]}


def test_bare_source_term_is_allowed_for_a_source_that_holds_no_projects(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([f"source:{SOURCE_ID_OPENCODE_K11}"], registry_db)

    assert _source_ids_in(query_filter) == [SOURCE_ID_OPENCODE_K11]
    assert echo["sources"] == [SOURCE_ID_OPENCODE_K11]


@pytest.mark.parametrize("term", ["source:NAS", "source:Nas", "source:nAs"])
def test_source_term_id_is_case_insensitive_and_echoes_the_stored_id(tmp_path, term):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([term], registry_db)

    assert _source_ids_in(query_filter) == [SOURCE_ID_NAS]
    assert echo["sources"] == [SOURCE_ID_NAS]


@pytest.mark.parametrize("term", ["source:nope", "source:nas-typo", "source:nas:/mnt/nfs/x"])
def test_unknown_source_term_raises_scope_error(tmp_path, term):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="unknown source"):
        resolve_scope([term], registry_db)


@pytest.mark.parametrize("bad_term", ["source:", "source:   "])
def test_empty_source_term_raises_scope_error(tmp_path, bad_term):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="non-empty id"):
        resolve_scope([bad_term], registry_db)


def test_several_source_terms_are_ored(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(
        [f"source:{SOURCE_ID_CLAUDE_LINUX_SHARED_NFS}", f"source:{SOURCE_ID_NAS}"], registry_db,
    )

    assert _project_ids_in(query_filter) is None
    assert _source_ids_in(query_filter) == sorted([SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_NAS])
    assert echo["sources"] == sorted([SOURCE_ID_CLAUDE_LINUX_SHARED_NFS, SOURCE_ID_NAS])


def test_source_term_is_anded_with_a_name_term(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["name:Root", f"source:{SOURCE_ID_NAS}"], registry_db)

    assert _project_ids_in(query_filter) == ["p-root"]
    assert _source_ids_in(query_filter) == [SOURCE_ID_NAS]
    assert len(query_filter.must) == 2
    assert _selected_ids(echo) == {"p-root"}
    assert echo["sources"] == [SOURCE_ID_NAS]


def test_source_term_is_anded_with_a_tag_term(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(
        ["tag:kind=customer", f"source:{SOURCE_ID_CLAUDE_LINUX_SHARED_NFS}"], registry_db,
    )

    assert _project_ids_in(query_filter) == ["p-other", "p-root"]
    assert _source_ids_in(query_filter) == [SOURCE_ID_CLAUDE_LINUX_SHARED_NFS]
    assert _selected_ids(echo) == {"p-root", "p-other"}


def test_source_term_is_anded_with_an_exact_path_term(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([_nas(ROOT_PATH), f"source:{SOURCE_ID_NAS}"], registry_db)

    assert _project_ids_in(query_filter) == ["p-root"]
    assert _source_ids_in(query_filter) == [SOURCE_ID_NAS]
    assert _selected_ids(echo) == {"p-root"}


def test_source_term_is_anded_with_a_subtree_path_term(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope([f"{SOURCE_ID_NAS}:/mnt/nfs/x/", f"source:{SOURCE_ID_NAS}"], registry_db)

    assert _project_ids_in(query_filter) == ["p-child", "p-root"]
    assert _source_ids_in(query_filter) == [SOURCE_ID_NAS]
    assert _selected_ids(echo) == {"p-root", "p-child"}


def test_several_name_terms_union_under_a_source_term(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(
        ["name:Root", "name:Other", f"source:{SOURCE_ID_NAS}"], registry_db,
    )

    assert _project_ids_in(query_filter) == ["p-other", "p-root"]
    assert _source_ids_in(query_filter) == [SOURCE_ID_NAS]
    assert _selected_ids(echo) == {"p-root", "p-other"}


def test_several_source_terms_are_ored_within_the_project_selection(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(
        ["name:Root", f"source:{SOURCE_ID_NAS}", f"source:{SOURCE_ID_CLAUDE_LINUX_SHARED_NFS}"], registry_db,
    )

    assert _project_ids_in(query_filter) == ["p-root"]
    assert _source_ids_in(query_filter) == sorted([SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS])
    assert echo["sources"] == sorted([SOURCE_ID_NAS, SOURCE_ID_CLAUDE_LINUX_SHARED_NFS])


def test_all_with_a_source_term_means_every_item_of_that_source(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["all", f"source:{SOURCE_ID_NAS}"], registry_db)

    # No project restriction: the filter is the source condition alone.
    assert _project_ids_in(query_filter) is None
    assert _source_ids_in(query_filter) == [SOURCE_ID_NAS]
    assert len(query_filter.must) == 1
    assert echo["all"] is True
    assert echo["global"] is True
    assert echo["sources"] == [SOURCE_ID_NAS]
    assert _selected_ids(echo) == {"p-root", "p-child", "p-other"}


def test_all_alone_still_has_no_filter_and_no_sources(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["all"], registry_db)

    assert query_filter is None
    assert echo["sources"] == []


def test_a_bad_term_beside_a_source_term_still_fails_the_request(tmp_path):
    registry_db = _new_db(tmp_path)

    with pytest.raises(ScopeError, match="no ragnart project has this name"):
        resolve_scope(["name:NoSuchProject", f"source:{SOURCE_ID_NAS}"], registry_db)
    with pytest.raises(ScopeError, match="unknown source"):
        resolve_scope(["all", "source:nope"], registry_db)


def test_project_terms_without_a_source_term_echo_no_sources(tmp_path):
    registry_db = _new_db(tmp_path)

    query_filter, echo = resolve_scope(["name:Root"], registry_db)

    assert _source_ids_in(query_filter) is None
    assert echo["sources"] == []

