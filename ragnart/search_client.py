"""
The client side of a registry's search API (v0.4b, S3, session A7): the calls behind `ragnart search` and
`ragnart registries`.

A client host names the registries it may call in its card (ragnart/client_card.py). This module takes the card's
entries and asks each registry in parallel, with the registry's Bearer secret read from its secret file. It never
reads ragnart.yaml: a client host needs the card and nothing else.

Each registry answers independently. A registry that is unreachable, refuses the secret (401), answers with an
error, or answers without a field the client needs, gets a Reply with that status. The others still answer. Nothing
is merged across registries (design D56): the caller renders one block per registry.

D57, fail closed: a 200 response that lacks a field the client renders is an `error` for that registry, with the
missing field names in the reason. The client never guesses a value.

The secret is read by read_secret() and placed in the Authorization header of the request, and nowhere else. No
reason, reply or result carries it: exception text from httpx names the URL and the failure, not the headers.

Connect and read timeouts are separate. A registry that is slow to answer still answers; an unreachable one fails
on the short connect timeout (CONNECT_TIMEOUT_S by default), so it does not hold up the others.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx

from ragnart.client_card import ClientCardError, read_secret

# Default timeouts in seconds: connect is short (an unreachable registry fails fast), read is generous (a
# reranked search over a large pool is slow). The CLI exposes both as --timeout-connect and --timeout.
CONNECT_TIMEOUT_S = 3.0
READ_TIMEOUT_S = 30.0

# The four states of one registry's answer. `ok` means the response is a valid object for the endpoint asked.
STATUS_OK = "ok"
STATUS_UNREACHABLE = "unreachable"
STATUS_UNAUTHORIZED = "unauthorized"
STATUS_ERROR = "error"

# The fields the client needs from each endpoint (D57). A missing one fails that registry closed.
SEARCH_FIELDS = ("scope", "reranked", "good_hits", "results")
# The keys of the scope echo the client renders, with the type each must have (D57).
SCOPE_FIELDS: dict[str, type] = {"all": bool, "global": bool, "projects": list, "sources": list}
HIT_FIELDS = ("id", "label", "source_path", "score", "content")
INFO_FIELDS = ("registry", "pipeline_version", "embedding_model", "reranker_model", "sources")
INFO_SOURCE_FIELDS = ("id", "connector", "projects")
PROJECT_FIELDS = ("id", "name", "path", "source_id")

# The reserved id of the global row in /v1/projects. It is not a notebook, so `registries` does not list it.
GLOBAL_PROJECT_ID = "global"

# Test hook: a httpx transport (for example httpx.MockTransport) used instead of the network. Production leaves it None.
TRANSPORT_FOR_TESTS: httpx.AsyncBaseTransport | None = None


class SelectionError(ValueError):
    """The registry selection or the query on the `ragnart search` line is refused. The message says why."""


@dataclass
class Reply:
    """One registry's answer to one GET. `body` is set only when status is ok."""

    name: str
    url: str
    status: str
    reason: str | None = None
    body: dict[str, Any] | None = None


@dataclass
class Selection:
    """The registries a command names, in the order they are answered, and the query (search only)."""

    names: list[str] = field(default_factory=list)
    query: str = ""


# ---------------------------------------------------------------------------
# Choosing the registries: the @ rules
# ---------------------------------------------------------------------------

def card_listing(card: dict[str, dict[str, str]]) -> str:
    """The card's registry names, in card order, as a comma-separated list for the refusal messages."""
    return ", ".join(card) if card else "none"


def select_for_search(words: Sequence[str], card: dict[str, dict[str, str]]) -> Selection:
    """
    Split the words of `ragnart search` into the registries it names and the query.

    Rules (operator decision, 2026-11-27):
      - A word starting with '@' names a registry, read literally. '@<name>' must be on the card; an unknown
        name is refused and the refusal lists the card's registries.
      - '@all' names every registry on the card. It is explicit only; it is never implied.
      - Several '@' words are allowed. The registries are answered in the order they were named, with each name once.
        When '@all' is among them, the card's order is used.
      - A search with no '@' word is refused, with the card's registries listed. There is no default registry.
      - Every other word, joined by single spaces, is the query. It must not be empty.

    Raises:
        SelectionError: no '@' word, an unknown or empty registry name, or an empty query.
    """
    selectors = [word[1:] for word in words if word.startswith("@")]
    query = " ".join(word for word in words if not word.startswith("@")).strip()

    if not selectors:
        raise SelectionError(
            "no registry named: give at least one @<registry> (or @all). "
            f"This card names: {card_listing(card)}"
        )
    for name in selectors:
        if name == "":
            raise SelectionError("an '@' word names no registry: write @<registry>, for example @" + next(iter(card)))
        if name != "all" and name not in card:
            raise SelectionError(
                f"'@{name}' is not a registry on this card. The card names: {card_listing(card)}"
            )
    if not query:
        raise SelectionError("the query is empty: give the words to search for, after the @<registry> words")

    if "all" in selectors:
        names = list(card)
    else:
        names = []
        for name in selectors:
            if name not in names:
                names.append(name)
    return Selection(names=names, query=query)


# ---------------------------------------------------------------------------
# Asking the registries
# ---------------------------------------------------------------------------

def _detail_of(response: httpx.Response) -> str:
    """The FastAPI `detail` of an error answer, when it is a short string. Empty otherwise."""
    try:
        body = response.json()
    except ValueError:
        return ""
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, str) and detail:
        return ": " + detail[:120]
    return ""


async def _ask(
    client: httpx.AsyncClient,
    name: str,
    entry: dict[str, str],
    path: str,
    params: list[tuple[str, str]],
    timeout: httpx.Timeout,
) -> Reply:
    """GET one endpoint of one registry and classify the answer. Never raises for a registry's failure."""
    url = f"{entry['url'].rstrip('/')}{path}"
    try:
        secret = read_secret(entry)
    except ClientCardError as exc:
        return Reply(name, url, STATUS_ERROR, str(exc))
    try:
        response = await client.get(
            url, params=params, headers={"Authorization": f"Bearer {secret}"}, timeout=timeout,
        )
    except httpx.TimeoutException as exc:
        return Reply(name, url, STATUS_UNREACHABLE, f"timed out: {type(exc).__name__}")
    except httpx.TransportError as exc:
        return Reply(name, url, STATUS_UNREACHABLE, f"{type(exc).__name__}: {exc}")
    if response.status_code == 401:
        return Reply(name, url, STATUS_UNAUTHORIZED, "secret refused (401)")
    if response.status_code != 200:
        return Reply(name, url, STATUS_ERROR, f"HTTP {response.status_code}{_detail_of(response)}")
    try:
        body = response.json()
    except ValueError:
        return Reply(name, url, STATUS_ERROR, "the response is not JSON")
    if not isinstance(body, dict):
        return Reply(name, url, STATUS_ERROR, "the response is not a JSON object")
    return Reply(name, url, STATUS_OK, None, body)


async def fan_out(
    entries: Sequence[tuple[str, dict[str, str]]],
    path: str,
    params: list[tuple[str, str]] | None = None,
    *,
    connect_timeout: float = CONNECT_TIMEOUT_S,
    read_timeout: float = READ_TIMEOUT_S,
) -> list[Reply]:
    """
    GET `path` on every (name, card entry) at once, and return one Reply per entry, in the order given.

    Only the entries passed in are asked, so a secret is read only for the registries the command names.
    """
    timeout = httpx.Timeout(read_timeout, connect=connect_timeout)
    async with httpx.AsyncClient(transport=TRANSPORT_FOR_TESTS) as client:
        return list(await asyncio.gather(*(
            _ask(client, name, entry, path, params or [], timeout) for name, entry in entries
        )))


def search_params(
    query: str,
    scope: Sequence[str],
    top_k: int,
    file_types: Sequence[str] | None = None,
    rerank: bool | None = None,
    max_hits_per_source: int | None = None,
) -> list[tuple[str, str]]:
    """
    The query string of GET /v1/search. `scope` is sent once per term. rerank and max_hits_per_source are sent only
    when given, so the registry's configured default applies otherwise.
    """
    params: list[tuple[str, str]] = [("q", query), ("top_k", str(top_k))]
    params.extend(("scope", term) for term in scope)
    params.extend(("file_types", kind) for kind in file_types or [])
    if rerank is not None:
        params.append(("rerank", "true" if rerank else "false"))
    if max_hits_per_source is not None:
        params.append(("max_hits_per_source", str(max_hits_per_source)))
    return params


def _missing(body: dict[str, Any], fields: Sequence[str]) -> list[str]:
    return [key for key in fields if key not in body]


def _scope_problems(scope: object) -> list[str]:
    """The scope-echo keys that are absent or have the wrong type (D57). Empty when the echo has the shape rendered."""
    if not isinstance(scope, dict):
        return ["scope (not an object)"]
    return [
        f"scope.{key} (expected {expected.__name__})"
        for key, expected in SCOPE_FIELDS.items()
        if key not in scope or not isinstance(scope[key], expected)
    ]


def _search_answer(reply: Reply) -> dict[str, Any]:
    """
    One registry's search answer, as the CLI and --json show it.

    The keys are always present. For an answer that is not ok, the search fields are None and results is []. An ok
    answer whose body lacks a field the client needs (D57) becomes an error answer, and the reason names the fields.
    """
    answer: dict[str, Any] = {
        "name": reply.name,
        "url": reply.url,
        "status": reply.status,
        "reason": reply.reason,
        "echo": None,
        "good_hits": None,
        "reranked": None,
        "results": [],
    }
    if reply.status != STATUS_OK or reply.body is None:
        return answer
    body = reply.body
    missing = _missing(body, SEARCH_FIELDS)
    results = body.get("results")
    if not missing and not isinstance(results, list):
        missing = ["results (not a list)"]
    if not missing:
        for hit in results:
            if not isinstance(hit, dict) or _missing(hit, HIT_FIELDS):
                missing = ["results[] hit fields"]
                break
    if not missing and not isinstance(body.get("good_hits"), int):
        missing = ["good_hits (not an integer)"]
    if not missing:
        scope_problems = _scope_problems(body["scope"])
        if scope_problems:
            answer["status"] = STATUS_ERROR
            answer["reason"] = "the scope echo is missing or mistyped: " + ", ".join(scope_problems)
            return answer
    if missing:
        answer["status"] = STATUS_ERROR
        answer["reason"] = "the response is missing field(s): " + ", ".join(missing)
        return answer
    good_hits = body["good_hits"]
    answer["echo"] = body["scope"]
    answer["good_hits"] = good_hits
    answer["reranked"] = bool(body["reranked"])
    # Only the first good_hits hits are evidence. The rest are kept, marked, so the operator can see them.
    answer["results"] = [dict(hit, evidence=index < good_hits) for index, hit in enumerate(results)]
    return answer


def search_answers(replies: Sequence[Reply]) -> list[dict[str, Any]]:
    """Turn the search replies into answers, in the order given."""
    return [_search_answer(reply) for reply in replies]


def _info_answer(name: str, entry: dict[str, str], info: Reply, projects: Reply) -> dict[str, Any]:
    """
    One registry's `registries` answer, from its /v1/info and /v1/projects replies.

    The status is the first failing reply's status, else ok. name_matches compares the card's key with the
    registry's own name for itself; a mismatch is a warning, not a failure.
    """
    answer: dict[str, Any] = {
        "name": name,
        "url": entry["url"],
        "status": STATUS_OK,
        "reason": None,
        "name_matches": None,
        "registry_reported": None,
        "pipeline_version": None,
        "embedding_model": None,
        "reranker_model": None,
        "sources": [],
        "notebooks": [],
    }
    for reply in (info, projects):
        if reply.status != STATUS_OK:
            answer["status"] = reply.status
            answer["reason"] = reply.reason
            return answer

    missing = _missing(info.body or {}, INFO_FIELDS)
    sources = (info.body or {}).get("sources")
    if not missing and not isinstance(sources, list):
        missing = ["sources (not a list)"]
    if not missing and any(not isinstance(s, dict) or _missing(s, INFO_SOURCE_FIELDS) for s in sources):
        missing = ["sources[] entry fields"]
    project_rows = (projects.body or {}).get("projects")
    if not missing and not isinstance(project_rows, list):
        missing = ["projects (not a list)"]
    if not missing and any(not isinstance(p, dict) or _missing(p, PROJECT_FIELDS) for p in project_rows):
        missing = ["projects[] entry fields"]
    if missing:
        answer["status"] = STATUS_ERROR
        answer["reason"] = "the response is missing field(s): " + ", ".join(missing)
        return answer

    body = info.body or {}
    answer["registry_reported"] = body["registry"]
    answer["name_matches"] = body["registry"] == name
    answer["pipeline_version"] = body["pipeline_version"]
    answer["embedding_model"] = body["embedding_model"]
    answer["reranker_model"] = body["reranker_model"]
    answer["sources"] = [
        {"id": s["id"], "connector": s["connector"], "projects": bool(s["projects"])} for s in sources
    ]
    answer["notebooks"] = [p["name"] for p in project_rows if p["id"] != GLOBAL_PROJECT_ID]
    return answer


async def info_answers(entries: Sequence[tuple[str, dict[str, str]]]) -> list[dict[str, Any]]:
    """
    Ask /v1/info and /v1/projects of every named registry, and return one answer each, in the order given.

    Both endpoints are asked, so a registry is reported ok only when both answer; a 401 on either is a 401.
    """
    infos = await fan_out(entries, "/v1/info")
    projects = await fan_out(entries, "/v1/projects")
    return [
        _info_answer(name, entry, info, proj)
        for (name, entry), info, proj in zip(entries, infos, projects, strict=True)
    ]


def run_search(
    names: Sequence[str],
    card: dict[str, dict[str, str]],
    params: list[tuple[str, str]],
    *,
    connect_timeout: float,
    read_timeout: float,
) -> list[dict[str, Any]]:
    """Run GET /v1/search on the named registries in parallel and return their answers, in the order named."""
    entries = [(name, card[name]) for name in names]
    replies = asyncio.run(fan_out(entries, "/v1/search", params,
                                  connect_timeout=connect_timeout, read_timeout=read_timeout))
    return search_answers(replies)


@dataclass
class ProjectLookup:
    """
    The answer to one notebook-name lookup on one registry. status is `ok` (project is the notebook's row), `not_found`,
    `ambiguous` (more than one notebook has that name, ignoring case), or the status of a failed Reply.
    """

    status: str
    reason: str | None = None
    project: dict[str, Any] | None = None


def resolve_project_by_name(name: str, reply: Reply) -> ProjectLookup:
    """
    Find the notebook called `name` in one registry's /v1/projects answer (the client-side match; the registry has no
    name filter). The global row is not a notebook and is never matched. The match ignores case. A reply that is not
    ok, or whose rows lack a field the client needs (D57), is reported with its own status.
    """
    if reply.status != STATUS_OK or reply.body is None:
        return ProjectLookup(reply.status, reply.reason)
    rows = reply.body.get("projects")
    if not isinstance(rows, list):
        return ProjectLookup(STATUS_ERROR, "the response is missing field(s): projects (not a list)")
    if any(not isinstance(row, dict) or _missing(row, PROJECT_FIELDS) for row in rows):
        return ProjectLookup(STATUS_ERROR, "the response is missing field(s): projects[] entry fields")
    wanted = name.casefold()
    matches = [row for row in rows if row["id"] != GLOBAL_PROJECT_ID and str(row["name"]).casefold() == wanted]
    if not matches:
        return ProjectLookup("not_found", f"no notebook named {name!r} on registry {reply.name!r}")
    if len(matches) > 1:
        return ProjectLookup(
            "ambiguous", f"{len(matches)} notebooks are named {name!r} on registry {reply.name!r}; none is chosen",
        )
    return ProjectLookup(STATUS_OK, None, matches[0])


def run_project_lookup(name: str, registry_name: str, card: dict[str, dict[str, str]]) -> ProjectLookup:
    """Ask the one named registry's /v1/projects (only that registry's secret is read) and match the notebook name."""
    replies = asyncio.run(fan_out([(registry_name, card[registry_name])], "/v1/projects"))
    return resolve_project_by_name(name, replies[0])


def run_info(name: str, card: dict[str, dict[str, str]]) -> Reply:
    """Ask the one named registry's /v1/info (only that registry's secret is read): its reply, ok or not."""
    return asyncio.run(fan_out([(name, card[name])], "/v1/info"))[0]


def run_registries(names: Sequence[str], card: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    """Run the live check of the named registries (/v1/info and /v1/projects) and return their answers."""
    entries = [(name, card[name]) for name in names]
    return asyncio.run(info_answers(entries))
