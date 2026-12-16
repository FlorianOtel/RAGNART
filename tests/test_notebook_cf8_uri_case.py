"""
Tests for CF-9 C2 (design D85): how `add` compares URIs and how it refuses a file whose name differs from a resource's
only in case.

A URI is compared as RFC 3986 (syntax-based normalisation, case) gives it: the scheme and, for http and https, the host, case-insensitively;
the rest case-sensitively. The authority of any other scheme is an opaque id and is case-sensitive. The URI is stored and
shown as given. A case-only file-name clash is refused by a pure comparison of the names in the folder's listing, so the
same answer comes on a case-sensitive and a case-insensitive filesystem.

Each notebook is made under pytest's tmp_path with the FakeRegistry of notebook_fakes. The URIs are invented placeholders
(example.test, mail://mailbox/...).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart.notebook import (
    _normalised_uri_for_match,
    add,
    provenance_path,
    read_index,
)

PAGE = "https://example.test/report"
FETCHED = "2026-12-01T10:00:00+00:00"


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.config["external_origins"] = {"schemes": ["mail"]}
    return notebook


def _file(nb: Notebook, folder: str, name: str, text: str) -> Path:
    """A source file under the downloads folder (outside the notebook), with the given text."""
    return write_text(nb.downloads / folder / name, text)


def _add(nb: Notebook, path: Path, *, origin: str | None = None, page_url: str | None = None,
         commit_now: bool = False) -> dict:
    """Add one file with an optional external origin or page URL, and return its row (the one copy)."""
    kwargs: dict = {"no_commit": not commit_now}
    if origin is not None:
        kwargs["origin"] = origin
    if page_url is not None:
        kwargs.update(page_url=page_url, fetched_at=FETCHED)
    [row] = add([str(path)], nb.root, nb.registry, nb.config, **kwargs)["copies"]
    return row


def _labels(nb: Notebook) -> list[str]:
    return [item["label"] for item in read_index(nb.root)["items"]]


# --- the URI match: scheme and host case, path case ----------------------------------------------------------------

def test_a_uri_with_a_different_case_scheme_and_host_is_the_same_origin(nb):
    _add(nb, _file(nb, "one", "a.md", "alpha\n"), page_url="HTTPS://Example.test/report", commit_now=True)

    row = _add(nb, _file(nb, "two", "again.md", "alpha, revised\n"), page_url="https://example.test/report")

    assert row["outcome"] == "updated"
    assert row["label"] == "Resource-1"
    assert row["reason"] == "same URI as Resource-1 (resources/a.md)"
    assert _labels(nb) == ["Resource-1"]


def test_the_origin_keeps_the_case_it_was_given_when_the_uri_is_matched(nb):
    _add(nb, _file(nb, "one", "a.md", "alpha\n"), page_url="HTTPS://Example.test/report", commit_now=True)
    _add(nb, _file(nb, "two", "again.md", "alpha\n"), page_url="https://example.test/report")

    data = json.loads(provenance_path(nb.root, "Resource-1").read_text(encoding="utf-8"))
    assert [origin["url"] for origin in data["origins"]] == ["HTTPS://Example.test/report"]


def test_a_path_that_differs_in_case_is_a_different_uri(nb):
    _add(nb, _file(nb, "one", "a.md", "alpha\n"), page_url="https://example.test/Report", commit_now=True)

    row = _add(nb, _file(nb, "two", "b.md", "beta\n"), page_url="https://example.test/report")

    assert row["outcome"] == "pending"
    assert row["label"] == "Resource-2"


def test_a_custom_scheme_authority_keeps_its_case(nb):
    _add(nb, _file(nb, "one", "a.md", "alpha\n"), origin="mail://MailboxID/x", commit_now=True)

    row = _add(nb, _file(nb, "two", "b.md", "beta\n"), origin="mail://mailboxid/x")

    assert row["outcome"] == "pending"
    assert row["label"] == "Resource-2"


def test_a_custom_scheme_in_capitals_still_matches_its_own_authority(nb):
    _add(nb, _file(nb, "one", "a.md", "alpha\n"), origin="mail://MailboxID/x", commit_now=True)

    row = _add(nb, _file(nb, "two", "again.md", "alpha, revised\n"), origin="MAIL://MailboxID/x")

    assert row["outcome"] == "updated"
    assert row["label"] == "Resource-1"


@pytest.mark.parametrize(("uri", "expected"), [
    ("HTTPS://Example.TEST/Report?Q=A#F", "https://example.test/Report?Q=A#F"),
    ("https://User@example.TEST:8443/x", "https://User@example.test:8443/x"),
    ("mail://MailboxID/x", "mail://MailboxID/x"),
    ("MAIL://MailboxID/x", "mail://MailboxID/x"),
    ("mail://mailbox/AAMkADkyZ-1", "mail://mailbox/AAMkADkyZ-1"),
    ("mailto:Someone", "mailto:Someone"),
    ("slack+https://Team.Example.TEST/Archives/C1", "slack+https://team.example.test/Archives/C1"),
    ("SLACK+HTTPS://Team.Example.TEST/Archives/C1", "slack+https://team.example.test/Archives/C1"),
    ("aya+file:///Meetings/Transcript.md", "aya+file:///Meetings/Transcript.md"),
    ("slack+ftp://Team.Example.TEST/x", "slack+ftp://Team.Example.TEST/x"),
])
def test_the_match_form_of_a_uri_lowercases_the_scheme_and_an_http_host_only(uri, expected):
    assert _normalised_uri_for_match(uri) == expected


# --- a case-only file-name clash is refused, naming the file and its label -----------------------------------

def test_a_case_only_name_clash_is_refused_naming_the_existing_file_and_label(nb):
    _add(nb, _file(nb, "one", "Notes.md", "alpha\n"), commit_now=True)

    row = _add(nb, _file(nb, "two", "notes.md", "beta\n"))

    assert row["outcome"] == "refused"
    assert row["label"] is None
    assert row["reason"] == "resources/notes.md differs only in case from resources/Notes.md (Resource-1); nothing was added"
    assert _labels(nb) == ["Resource-1"]
    assert (nb.root / "resources" / "Notes.md").read_text(encoding="utf-8") == "alpha\n"
    assert sorted(p.name for p in (nb.root / "resources").iterdir()) == ["Notes.md"]


def test_a_case_only_clash_with_a_file_the_index_does_not_know_names_no_label(nb):
    (nb.root / "resources").mkdir(parents=True, exist_ok=True)
    (nb.root / "resources" / "Stray.md").write_text("alpha\n", encoding="utf-8")

    row = _add(nb, _file(nb, "two", "stray.md", "beta\n"))

    assert row["outcome"] == "refused"
    assert row["reason"] == "resources/stray.md differs only in case from resources/Stray.md; nothing was added"
    assert (nb.root / "resources" / "Stray.md").read_text(encoding="utf-8") == "alpha\n"


def test_identical_bytes_under_a_case_different_name_are_already_present_under_the_existing_label(nb):
    _add(nb, _file(nb, "one", "Notes.md", "alpha\n"), commit_now=True)

    row = _add(nb, _file(nb, "two", "notes.md", "alpha\n"))

    assert row["outcome"] == "already present"
    assert row["label"] == "Resource-1"
    assert "Resource-1" in row["reason"]
    assert _labels(nb) == ["Resource-1"]
    assert sorted(p.name for p in (nb.root / "resources").iterdir()) == ["Notes.md"]
