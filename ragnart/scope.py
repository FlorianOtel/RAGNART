"""
Scope resolution for the search API's `scope` query parameter (RESEARCH C1, design §8.8).

The grammar, one term per `scope` value. Repeated terms are unioned.

    all                       every ragnart project plus global items (no project filter)
    <source>:<path>           the ragnart project at exactly this path, in this source
    <source>:<path>/          the ragnart project at this path (if any) and every
                              ragnart project below it, in this source
    tag:<key>=<value>         every ragnart project carrying that tag
    name:<name>               the ragnart project with this name (case-insensitive)
    source:<id>               every item of this source (case-insensitive id); no project restriction
    label:<label>             the items whose reference label is this one, e.g. label:Resource-18 (exact,
                              case-sensitive, as stored); needs a project term in the same scope

Combination (v0.4b S3): the source: terms are ORed with each other, and the source selection is ANDed with
the project selection that the other terms make. So `source:claude-aws-mba name:CCC` is the items of project
CCC that come from that source. A bare `source:<id>` (with no other project term) restricts to the source only.
`all` is unrestricted by projects: combined with source: terms it means every item of those sources.

Labels (LF-27): a label is only unique within a notebook (a ragnart project), so a label: term is refused
unless a project term (name:, tag:, or a path) is in the same scope, and it is refused beside `all`. The
label: terms are ORed with each other, and the label selection is ANDed with the project and source selections.
So `name:CCC label:Resource-18` is the items of project CCC whose label is Resource-18. A label is matched as
written, not casefolded: the labels live in the item payloads, not in the store, so there is nothing to
resolve a casefolded label against (the tag and path terms are exact in the same way).

A path term names its source first. The text before the first ':' is the source id
(for example `nas`), and the rest is the path. A path term with no ':' is refused: a
bare path does not say which source it is in. The source must be registered, and its
project support must be built for it (only `nas`, in v0.3).

A name term is matched against the names of the ragnart projects only, never against
the reserved `global` row. A name matching no project is refused, like any other term
that selects nothing.

`global` is never part of a selection. It is only included by `all`, and the echo
reports it through the `global` flag. Path terms never match the `global` row,
because that row has no path.

resolve_scope() returns the Qdrant filter to apply (None means unrestricted) and an
echo dict that the API returns so the caller can see what was actually searched.
The store is needed for every term, `all` included, because the echo of `all`
lists every project. A caller whose store is missing therefore gets no scope at all.
"""

from __future__ import annotations

from qdrant_client.models import FieldCondition, Filter, MatchAny

from .catalogue import has_projects
from .store import StoreDB
from .schema import FIELD_LABEL, FIELD_PROJECT_ID, FIELD_SOURCE_ID, GLOBAL_PROJECT_ID

# The single term that selects everything (global items plus all ragnart projects).
ALL_TERM = "all"

# Prefix of a tag term. The text after it must be `<key>=<value>`.
TAG_PREFIX = "tag:"

# Prefix of a name term. The text after it is a project name, compared case-insensitively.
NAME_PREFIX = "name:"

# Prefix of a source term. The text after it is a source id, compared case-insensitively against the catalogue.
SOURCE_PREFIX = "source:"

# Prefix of a label term. The text after it is a reference label (FIELD_LABEL), compared exactly as stored.
LABEL_PREFIX = "label:"


class ScopeError(ValueError):
    """
    A scope term is empty, unknown, or names no ragnart project.

    The API maps this to HTTP 422 and passes the message through to the caller.
    """


def resolve_scope(
    scope_terms: list[str],
    store_db: StoreDB,
    catalogue: dict,
    principal: str | None = None,
) -> tuple[Filter | None, dict]:
    """
    Turn a list of scope terms into a Qdrant filter and an echo of the selection.

    Every term is validated, even when `all` is present, so a bad term always
    fails the request.

    Args:
        scope_terms: The raw `scope` values, in request order. Must not be empty.
        store_db: The StoreDB holding the projects and the tags.
        catalogue:   The `sources` catalogue of the loaded configuration. It names the sources a path
                     term may use, and says which of them can hold projects (ragnart/catalogue.py).
        principal:   The authenticated caller's principal (design D46), or None. Under shared-secret it is
                     always None (D48). It is NOT enforced yet: the result does not depend on it.
                     It is accepted here so that access rules can be added later without
                     changing the callers. Until then, this argument is a forward-compatible no-op.

    Returns:
        (filter, echo). `filter` is None when `all` was one of the terms and no source term was given,
        which means no restriction. Otherwise it restricts project_id to the matched projects (when a
        project term was given) and/or source_id to the matched sources (when a source term was given),
        the two conditions ANDed. `echo` is {"all": bool, "global": bool, "projects": [...], "sources": [...]},
        where each project is {"id", "path", "name", "source_id"} and `sources` lists the source ids
        applied as a restriction (the stored ids, in sorted order; [] when no source term was given).
        A label term adds a FIELD_LABEL condition (the labels it names, ORed) to the same filter; it is not
        echoed, so the echo keeps its shape.

    Raises:
        ScopeError: if there are no terms, a term is empty, a path term is not qualified
                    by a usable source, a source term names no configured source, or a path, name
                    or tag term matches no ragnart project; or a label term is given with `all` or
                    without a project term.
    """
    if not scope_terms:
        raise ScopeError(
            "scope is required: use 'all', '<source>:<path>', '<source>:<path>/', or 'tag:<key>=<value>'"
        )

    # Every ragnart project, in a stable order. The reserved global row is excluded.
    projects = [p for p in store_db.list_projects() if p["id"] != GLOBAL_PROJECT_ID]
    # Maps the casefolded id of each configured source to its stored id. A term's source is
    # looked up through this map, so 'NAS:' finds the source whose id is 'nas'. The catalogue is the
    # list of sources, so a source the registry does not configure is an unknown source here.
    source_ids = {source_id.casefold(): source_id for source_id in catalogue}

    select_all = False
    # The project ids the project terms (tag, name, path) select, and the source ids the source terms select.
    matched_ids: set[str] = set()
    matched_sources: set[str] = set()
    # The labels the label: terms name, in request order. They are ORed, and ANDed with the project selection.
    label_terms: list[str] = []
    for term in scope_terms:
        if term.strip() == "":
            raise ScopeError(
                "empty scope term: use 'all', '<source>:<path>', '<source>:<path>/', 'tag:<key>=<value>', "
                "'name:<name>', 'source:<id>' or 'label:<label>'"
            )
        if term == ALL_TERM:
            select_all = True
        elif term.startswith(TAG_PREFIX):
            matched_ids |= _ids_for_tag_term(term, store_db)
        elif term.startswith(NAME_PREFIX):
            matched_ids |= _ids_for_name_term(term, projects)
        elif term.startswith(SOURCE_PREFIX):
            matched_sources.add(_source_for_source_term(term, source_ids))
        elif term.startswith(LABEL_PREFIX):
            label_terms.append(_label_for_label_term(term))
        else:
            matched_ids |= _ids_for_path_term(term, projects, source_ids, catalogue)

    applied_sources = sorted(matched_sources)
    source_condition = (
        [FieldCondition(key=FIELD_SOURCE_ID, match=MatchAny(any=applied_sources))] if matched_sources else []
    )
    # A label is only unique within a notebook, so a label term needs the project selection it is ANDed with.
    if label_terms and select_all:
        raise ScopeError(
            f"{LABEL_PREFIX}{label_terms[0]}: a label term cannot be combined with all, since a label is only "
            "unique within a notebook: name the project with name:, tag:, or a path"
        )
    if label_terms and not matched_ids:
        raise ScopeError(
            f"{LABEL_PREFIX}{label_terms[0]}: a label term needs a project term (name:, tag:, or a path) in the "
            "same scope, since a label is only unique within a notebook"
        )
    label_condition = (
        [FieldCondition(key=FIELD_LABEL, match=MatchAny(any=sorted(set(label_terms))))] if label_terms else []
    )

    if select_all:
        # `all` has no project restriction. A source term still restricts the items to those sources.
        return (Filter(must=source_condition) if source_condition else None), {
            "all": True,
            "global": True,
            "projects": [_echo_project(p) for p in projects],
            "sources": applied_sources,
        }

    # The project restriction, when a project term was given; then the source restriction, if any. ANDed.
    must = []
    selected = []
    if matched_ids:
        must.append(FieldCondition(key=FIELD_PROJECT_ID, match=MatchAny(any=sorted(matched_ids))))
        selected = [p for p in projects if p["id"] in matched_ids]
    must.extend(source_condition)
    must.extend(label_condition)
    return Filter(must=must), {
        "all": False,
        "global": False,
        "projects": [_echo_project(p) for p in selected],
        "sources": applied_sources,
    }


def _source_for_source_term(term: str, source_ids: dict[str, str]) -> str:
    """
    Return the stored id of the source that `source:<id>` names, compared case-insensitively.

    The id must be a source of the catalogue; an unknown id, or an empty one, is refused. A bare source term
    names the whole source, so no path or project is involved here.
    """
    typed = term[len(SOURCE_PREFIX):]
    if not typed.strip():
        raise ScopeError(f"{term}: source term must be source:<id> with a non-empty id")
    stored = source_ids.get(typed.casefold())
    if stored is None:
        raise ScopeError(f"{term}: unknown source '{typed}'")
    return stored


def _label_for_label_term(term: str) -> str:
    """
    Return the reference label that `label:<label>` names, as written.

    The label must be non-empty. It is not casefolded: the labels live in the item payloads, so there is
    no store row to resolve a casefolded label against (like the tag and path terms, which are exact).
    """
    label = term[len(LABEL_PREFIX):]
    if not label.strip():
        raise ScopeError(f"{term}: label term must be label:<label> with a non-empty label")
    return label


def _ids_for_path_term(
    term: str, projects: list[dict], source_ids: dict[str, str], catalogue: dict,
) -> set[str]:
    """
    Return the ids of the projects a `<source>:<path>` or `<source>:<path>/` term selects.

    The text before the first ':' is the source, matched case-insensitively. It must be a
    registered source with project support built. Only projects whose home
    source is that source are then matched, by exact path or by subtree (for a trailing slash).

    source_ids maps the casefolded id of each registered source to its stored id. From here
    on the stored id is used, so the error text names the source as the operator typed it
    but the matching uses the stored form.
    """
    typed_source, separator, path = term.partition(":")
    if not separator:
        raise ScopeError(f"{term}: a path term must name its source, as <source>:<path>, e.g. nas:<path>")
    stored_source = source_ids.get(typed_source.casefold())
    if stored_source is None:
        raise ScopeError(f"{term}: unknown source '{typed_source}'")
    # Only a source whose catalogue entry says projects: true can hold a project a path term may name.
    if not has_projects(catalogue, stored_source):
        raise ScopeError(f"{term}: {stored_source} has no project support yet")

    # Only the projects homed in this source can match this term. Compared case-insensitively.
    homed = [
        p for p in projects
        if (p["home_source_id"] or "").casefold() == stored_source.casefold()
    ]
    if path.endswith("/"):
        return _ids_for_subtree_term(term, path, homed)
    return _ids_for_exact_path_term(term, path, homed)


def _ids_for_exact_path_term(term: str, path: str, projects: list[dict]) -> set[str]:
    """Return the id of the single ragnart project whose path equals `path` exactly."""
    ids = {p["id"] for p in projects if p["path"] == path}
    if not ids:
        raise ScopeError(f"{term}: no ragnart project at this path")
    return ids


def _ids_for_subtree_term(term: str, path: str, projects: list[dict]) -> set[str]:
    """
    Return the ids of the projects at or below the path named by a trailing-slash term.

    `path` is the path after the source, with its trailing slash. The base path (without
    the slash) may or may not be a project itself. Its descendants are the projects whose
    path starts with `base + "/"`. Zero matches is an error, so a typo does not silently
    search nothing.
    """
    base = path.rstrip("/")
    ids = {
        p["id"]
        for p in projects
        if p["path"] == base or p["path"].startswith(base + "/")
    }
    if not ids:
        raise ScopeError(f"{term}: no ragnart project at or below this path")
    return ids


def _ids_for_name_term(term: str, projects: list[dict]) -> set[str]:
    """
    Return the id of the ragnart project named by `name:<name>`, compared case-insensitively.

    `projects` is the list without the reserved `global` row, so `name:global` matches nothing and is
    refused: the global row is never part of a selection. Migration 4 makes project names unique
    case-insensitively, so at most one project matches; a set is returned all the same, for symmetry
    with the other term kinds.
    """
    name = term[len(NAME_PREFIX):]
    if not name.strip():
        raise ScopeError(f"{term}: name term must be name:<name> with a non-empty name")
    wanted = name.casefold()
    # A project row may carry no name (the column is nullable); such a row never matches a name term.
    ids = {p["id"] for p in projects if p["name"] is not None and p["name"].casefold() == wanted}
    if not ids:
        raise ScopeError(f"{term}: no ragnart project has this name")
    return ids


def _ids_for_tag_term(term: str, store_db: StoreDB) -> set[str]:
    """Return the ids of every ragnart project carrying the tag named by `tag:<key>=<value>`."""
    body = term[len(TAG_PREFIX):]
    key, separator, value = body.partition("=")
    if not separator or not key or not value:
        raise ScopeError(f"{term}: tag scope must be tag:<key>=<value> with a non-empty key and value")
    ids = store_db.project_ids_by_tag(key, value)
    if not ids:
        raise ScopeError(f"{term}: no ragnart project carries this tag")
    return set(ids)


def _echo_project(project: dict) -> dict:
    """Return the public view of one project for the scope echo, with the source it is homed in."""
    return {
        "id": project["id"],
        "path": project["path"],
        "name": project["name"],
        "source_id": project["home_source_id"],
    }
