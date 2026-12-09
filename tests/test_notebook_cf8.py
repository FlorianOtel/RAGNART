"""
Tests for CF-8 (D82, design §7.3): how `add` matches a file against the notebook's resources before it copies it.

Each matrix cell has its own test: a URI held by a resource (same bytes: already present; different bytes: updated in
place under the label, and the commit re-uploads it, so citing collateral goes stale, D79); the same bytes or the same
normalised text held by a resource (origin added when a URI is given, already present otherwise); a binary matches by
its bytes only; and a name collision without an identity is refused, naming the label. Several origins per resource,
the primary one and the older one-origin files are covered too.

Each notebook is made under pytest's tmp_path with the FakeRegistry of notebook_fakes; no live registry is contacted and
no ragnart.yaml is read. Placeholders only: the notebook is ACME-Q2, the URIs are mailbox placeholders.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart.hashing import hash_bytes, hash_file
from ragnart.notebook import (
    TEMP_PREFIX,
    _build_identity_maps,
    add,
    collateral_show,
    commit,
    normalised_text_bytes,
    provenance_path,
    read_index,
    write_provenance,
)

URI = "mail://mailbox/AAMkADkyZ-1"
OTHER_URI = "mail://mailbox/AAMkADkyZ-2"
PAGE = "https://example.test/report"
FETCHED = "2026-12-01T10:00:00+00:00"
ADDED_AT = "2026-12-01T10:00:00+00:00"


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.config["external_origins"] = {"schemes": ["mail"]}
    return notebook


def _file(nb: Notebook, folder: str, name: str, data: bytes | str) -> Path:
    """A source file under the downloads folder (outside the notebook), with the given bytes or text."""
    path = nb.downloads / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8", newline="")
    else:
        path.write_bytes(data)
    return path


def _add(nb: Notebook, path: Path, *, origin: str | None = None, page: bool = False, commit_now: bool = False,
         primary: bool = False) -> dict:
    """Add one file with an optional external origin or page URL, and return its row (the one copy)."""
    kwargs: dict = {"no_commit": not commit_now, "primary": primary}
    if origin is not None:
        kwargs["origin"] = origin
    if page:
        kwargs.update(page_url=PAGE, fetched_at=FETCHED)
    [row] = add([str(path)], nb.root, nb.registry, nb.config, **kwargs)["copies"]
    return row


def _provenance(nb: Notebook, label: str) -> dict:
    return json.loads(provenance_path(nb.root, label).read_text(encoding="utf-8"))


def _item(nb: Notebook, label: str) -> dict:
    return next(item for item in read_index(nb.root)["items"] if item["label"] == label)


# --- a URI held by a resource ----------------------------------------------------------------------------

def test_a_known_uri_with_the_same_bytes_is_already_present_and_names_the_resource(nb):
    first = _file(nb, "one", "notes.md", "alpha\n")
    _add(nb, first, origin=URI)
    again = _file(nb, "two", "copy.md", "alpha\n")

    row = _add(nb, again, origin=URI)

    assert row == {
        "path": "resources/copy.md", "label": "Resource-1", "outcome": "already present",
        "reason": "same URI and bytes as Resource-1 (resources/notes.md)",
    }
    assert len(read_index(nb.root)["items"]) == 1


def test_a_known_uri_with_new_bytes_is_updated_in_place_under_its_label(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)
    old_hash = _item(nb, "Resource-1")["content_hash"]
    changed = _file(nb, "two", "notes-2.md", "alpha, revised\n")

    row = _add(nb, changed, origin=URI)

    assert row["outcome"] == "updated"
    assert row["label"] == "Resource-1"
    assert row["reason"] == "same URI as Resource-1 (resources/notes.md)"
    assert (nb.root / "resources" / "notes.md").read_text(encoding="utf-8") == "alpha, revised\n"
    assert not (nb.root / "resources" / "notes-2.md").exists()
    item = _item(nb, "Resource-1")
    assert item["outcome"] == "pending"
    assert item["content_hash"] == hash_file(str(nb.root / "resources" / "notes.md"))[1]
    assert item["content_hash"] != old_hash
    assert len(read_index(nb.root)["items"]) == 1
    assert read_index(nb.root)["next"]["Resource"] == 2
    assert [p for p in (nb.root / "resources").iterdir() if p.name.startswith(TEMP_PREFIX)] == []


def test_the_commit_after_an_update_uploads_the_new_bytes(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)
    _add(nb, _file(nb, "two", "notes.md", "alpha, revised\n"), origin=URI)

    result = commit(nb.root, nb.registry, nb.config)

    assert _item(nb, "Resource-1")["outcome"] == "indexed"
    assert nb.registry.held[_item(nb, "Resource-1")["key"]] == _item(nb, "Resource-1")["content_hash"]
    assert result is not None


def test_an_updated_resource_makes_its_citing_collateral_stale_after_the_commit(nb):
    nb.add_resource("a.md", "alpha\n", page_url=PAGE)
    nb.write_collateral("summary.md", "Alpha [Resource-1](../resources/a.md).\n")
    assert collateral_show(nb.root)["items"][0]["stale"] is False

    _add(nb, _file(nb, "two", "a.md", "alpha, revised\n"), page=True, commit_now=True)

    assert collateral_show(nb.root)["items"][0]["stale"] is True


def test_a_uri_held_by_a_resource_that_is_not_a_file_is_refused_and_nothing_is_changed(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)
    (nb.root / "resources" / "notes.md").unlink()
    (nb.root / "resources" / "notes.md").mkdir()

    row = _add(nb, _file(nb, "two", "notes.md", "beta\n"), origin=URI)

    assert row["outcome"] == "refused"
    assert row["label"] == "Resource-1"
    assert "is not a file" in row["reason"]


# --- the same bytes or the same normalised text held by a resource --------------------------------------------

def test_known_bytes_with_a_new_uri_add_the_origin_to_that_resource(nb):
    nb.add_resource("a.md", "alpha\n")
    before = _provenance(nb, "Resource-1")
    other = _file(nb, "two", "copy.md", "alpha\n")

    row = _add(nb, other, origin=URI)

    assert row == {
        "path": "resources/copy.md", "label": "Resource-1", "outcome": "origin added",
        "reason": "same bytes as Resource-1 (resources/a.md)",
    }
    record = _provenance(nb, "Resource-1")
    # The copy's only origin was a path, so the URI origin takes the primary place (CF-8, no --primary needed).
    assert record["origin"] == record["origins"][0]
    assert [o["kind"] for o in record["origins"]] == ["external", "path"]
    assert record["origins"][0]["uri"] == URI
    assert record["origins"][1] == before["origin"]
    assert len(read_index(nb.root)["items"]) == 1


def test_known_bytes_without_a_uri_are_already_present_naming_the_resource_and_add_nothing(nb):
    nb.add_resource("a.md", "alpha\n")
    other = _file(nb, "two", "copy.md", "alpha\n")

    row = _add(nb, other)

    assert row == {
        "path": "resources/copy.md", "label": "Resource-1", "outcome": "already present",
        "reason": "same bytes as Resource-1 (resources/a.md)",
    }
    assert not (nb.root / "resources" / "copy.md").exists()
    assert len(read_index(nb.root)["items"]) == 1


def test_known_bytes_under_the_same_name_are_already_present_with_no_reason(nb):
    nb.add_resource("a.md", "alpha\n")

    row = _add(nb, _file(nb, "two", "a.md", "alpha\n"))

    assert row == {"path": "resources/a.md", "label": "Resource-1", "outcome": "already present", "reason": None}


@pytest.mark.parametrize("with_uri", [True, False])
def test_line_endings_and_trailing_spaces_make_a_text_file_match_by_normalised_text(nb, with_uri):
    nb.add_resource("notes.md", "alpha\nbeta\n")
    other = _file(nb, "two", "copy.md", "alpha  \r\nbeta\r\n\r\n")

    row = _add(nb, other, origin=URI if with_uri else None)

    expected = "origin added" if with_uri else "already present"
    assert row["outcome"] == expected
    assert row["label"] == "Resource-1"
    assert row["reason"] == "same normalised text as Resource-1 (resources/notes.md)"


def test_a_text_difference_beyond_whitespace_is_not_a_match(nb):
    nb.add_resource("notes.md", "alpha\nbeta\n")

    row = _add(nb, _file(nb, "two", "copy.md", "alpha\ngamma\n"))

    assert row["outcome"] == "pending"
    assert row["label"] == "Resource-2"


def test_a_binary_matches_by_its_bytes_only_so_a_changed_binary_is_not_text_matched(nb):
    _add(nb, _file(nb, "one", "x.pdf", b"%PDF\n"), commit_now=True)

    row = _add(nb, _file(nb, "two", "y.pdf", b"%PDF\r\n"))

    assert row["outcome"] == "pending"
    assert row["label"] == "Resource-2"


def test_a_binary_with_different_bytes_under_the_same_name_is_refused_naming_the_label(nb):
    _add(nb, _file(nb, "one", "x.pdf", b"\x00\x01"), commit_now=True)
    source = _file(nb, "two", "x.pdf", b"\x00\x02")

    row = _add(nb, source)

    assert row["outcome"] == "refused"
    assert row["label"] == "Resource-1"
    assert row["reason"] == "resources/x.pdf (Resource-1) already holds different content; nothing was replaced"
    assert (nb.root / "resources" / "x.pdf").read_bytes() == b"\x00\x01"


# --- capture front matter is not content -----------------------------------------------------------------------------

OTHER_PAGE = "https://example.test/other"
LATER = "2026-12-05T09:00:00+00:00"


def _captured(body: str, fetched: str = FETCHED) -> str:
    """A Markdown file as capture writes it: the title, url and fetched_at front matter, a blank line, the body."""
    return f'---\ntitle: "Report"\nurl: "{PAGE}"\nfetched_at: "{fetched}"\n---\n\n{body}'


def _add_page(nb: Notebook, path: Path, fetched: str, url: str = PAGE) -> dict:
    """Add one file with a page URL and its fetch time (as add --page-url --fetched-at), and return its row."""
    kwargs = {"no_commit": True, "page_url": url, "fetched_at": fetched}
    [row] = add([str(path)], nb.root, nb.registry, nb.config, **kwargs)["copies"]
    return row


def test_a_recapture_of_an_unchanged_page_at_a_new_fetch_time_is_already_present_and_nothing_is_copied(nb):
    nb.add_resource("a.md", _captured("alpha\n"), page_url=PAGE)
    uploads = len(nb.registry.upserts)

    row = _add_page(nb, _file(nb, "two", "again.md", _captured("alpha\n", LATER)), LATER)

    assert row == {
        "path": "resources/again.md", "label": "Resource-1", "outcome": "already present",
        "reason": "same URI and normalised text as Resource-1 (resources/a.md)",
    }
    assert not (nb.root / "resources" / "again.md").exists()
    assert (nb.root / "resources" / "a.md").read_text(encoding="utf-8") == _captured("alpha\n")
    assert len(nb.registry.upserts) == uploads


def test_a_recapture_of_an_unchanged_page_at_a_new_url_adds_the_origin_by_normalised_text(nb):
    nb.add_resource("a.md", _captured("alpha\n"), page_url=PAGE)

    row = _add_page(nb, _file(nb, "two", "again.md", _captured("alpha\n", LATER)), LATER, url=OTHER_PAGE)

    assert row == {
        "path": "resources/again.md", "label": "Resource-1", "outcome": "origin added",
        "reason": "same normalised text as Resource-1 (resources/a.md)",
    }
    urls = [origin.get("url") for origin in _provenance(nb, "Resource-1")["origins"]]
    assert sorted(urls) == sorted([PAGE, OTHER_PAGE])
    assert len(read_index(nb.root)["items"]) == 1


def test_a_changed_body_under_a_recaptured_url_is_updated_and_the_front_matter_is_replaced_with_it(nb):
    nb.add_resource("a.md", _captured("alpha\n"), page_url=PAGE)

    row = _add_page(nb, _file(nb, "two", "again.md", _captured("alpha, revised\n", LATER)), LATER)

    assert row["outcome"] == "updated"
    assert row["label"] == "Resource-1"
    assert row["reason"] == "same URI as Resource-1 (resources/a.md)"
    assert (nb.root / "resources" / "a.md").read_text(encoding="utf-8") == _captured("alpha, revised\n", LATER)


def test_a_hand_written_front_matter_is_ignored_too(nb):
    hand = '---\ntitle: "Report"\nauthor: "Jo"\n---\n\nalpha\n'
    nb.add_resource("a.md", hand, page_url=PAGE)

    row = _add_page(nb, _file(nb, "two", "again.md", _captured("alpha\n", LATER)), LATER)

    assert row["outcome"] == "already present"
    assert row["reason"] == "same URI and normalised text as Resource-1 (resources/a.md)"


def test_a_hand_written_front_matter_never_blocks_a_text_match(nb):
    hand = '---\ntitle: "Report"\nauthor: "Jo"\n---\n\nalpha\n'
    nb.add_resource("a.md", hand)

    other = _file(nb, "two", "copy.md", '---\ntitle: "Report"\nauthor: "Ann"\n---\n\nalpha\n')
    row = _add(nb, other)
    assert row["outcome"] == "already present"
    assert row["reason"] == "same normalised text as Resource-1 (resources/a.md)"

    same = _file(nb, "three", "again.md", hand.replace("\n", "\r\n"))
    row = _add(nb, same)
    assert row["outcome"] == "already present"
    assert row["reason"] == "same normalised text as Resource-1 (resources/a.md)"


def test_a_capture_front_matter_block_is_left_out_of_the_normalised_text():
    assert normalised_text_bytes(_captured("alpha\n").encode()) == b"alpha\n"
    assert normalised_text_bytes(_captured("alpha\n", LATER).encode()) == b"alpha\n"
    assert normalised_text_bytes(_captured("").encode()) == b""


@pytest.mark.parametrize("text", [
    '---\ntitle: "x"\nauthor: "y"\n---\n\nalpha\n',
    '---\ntitle: "x"\n  nested: "y"\n---\n\nalpha\n',
    '---\ntitle: "x"\n- item\n---\n\nalpha\n',
    "---\nsome free text\n---\n\nalpha\n",
])
def test_front_matter_whatever_its_keys_is_left_out_of_the_normalised_text(text):
    assert normalised_text_bytes(text.encode()) == b"alpha\n"


@pytest.mark.parametrize("text", [
    '---\ntitle: "x"\nalpha\n',
    '---\ntitle: "x"\n',
    "---\n---\n\nalpha\n",
    'alpha\n---\ntitle: "x"\n---\n',
])
def test_text_that_is_not_a_closed_leading_front_matter_block_is_kept_in_the_normalised_text(text):
    assert normalised_text_bytes(text.encode()) == (text.rstrip("\n") + "\n").encode()


# --- empty normalised text is no text identity ---------------------------------------------------------------------

@pytest.mark.parametrize("first, second", [("", "   \n"), ("\n\n", "  \r\n\r\n")])
def test_two_text_files_with_empty_normalised_text_and_different_bytes_are_separate_resources(nb, first, second):
    _add(nb, _file(nb, "one", "a.md", first))

    row = _add(nb, _file(nb, "two", "b.md", second))

    assert row["outcome"] == "pending"
    assert row["label"] == "Resource-2"
    assert len(read_index(nb.root)["items"]) == 2


def test_two_empty_text_files_added_in_one_call_are_separate_resources(nb):
    first = _file(nb, "one", "a.md", "")
    second = _file(nb, "two", "b.md", "  \n")

    rows = add([str(first), str(second)], nb.root, nb.registry, nb.config, no_commit=True)["copies"]

    assert [(row["outcome"], row["label"]) for row in rows] == [("pending", "Resource-1"), ("pending", "Resource-2")]


def test_empty_text_files_with_the_same_bytes_are_still_already_present(nb):
    _add(nb, _file(nb, "one", "a.md", "\n\n"), commit_now=True)

    row = _add(nb, _file(nb, "two", "b.md", "\n\n"))

    assert row["outcome"] == "already present"
    assert row["label"] == "Resource-1"
    assert len(read_index(nb.root)["items"]) == 1


# --- several origins, the primary one --------------------------------------------------------------------------------

def test_primary_puts_a_new_origin_first_and_says_it_was_added(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)

    row = _add(nb, _file(nb, "two", "copy.md", "alpha\n"), origin=OTHER_URI, primary=True)

    assert row["outcome"] == "origin added"
    record = _provenance(nb, "Resource-1")
    assert [o["uri"] for o in record["origins"]] == [OTHER_URI, URI]
    assert record["origin"]["uri"] == OTHER_URI


def test_primary_on_a_uri_already_held_moves_it_to_the_front_and_says_so(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)
    _add(nb, _file(nb, "two", "notes.md", "alpha\n"), origin=OTHER_URI)

    row = _add(nb, _file(nb, "three", "again.md", "alpha\n"), origin=OTHER_URI, primary=True)

    assert row == {
        "path": "resources/again.md", "label": "Resource-1", "outcome": "already present",
        "reason": "now the primary origin of Resource-1",
    }
    assert [o["uri"] for o in _provenance(nb, "Resource-1")["origins"]] == [OTHER_URI, URI]


def test_an_origin_already_held_as_primary_without_primary_adds_nothing(nb):
    _add(nb, _file(nb, "one", "notes.md", "alpha\n"), origin=URI, commit_now=True)
    path = provenance_path(nb.root, "Resource-1")
    before = path.read_bytes()

    row = _add(nb, _file(nb, "two", "notes.md", "alpha\n"), origin=URI)

    assert row["outcome"] == "already present"
    assert path.read_bytes() == before


def test_a_provenance_written_before_origins_gets_the_new_origin_after_its_one_origin(nb):
    nb.add_resource("a.md", "alpha\n")
    record = _provenance(nb, "Resource-1")
    old = {"format": 1, "label": "Resource-1", "path": "resources/a.md", "origin": record["origin"],
           "added_at": record["added_at"]}
    provenance_path(nb.root, "Resource-1").write_text(json.dumps(old), encoding="utf-8")

    row = _add(nb, _file(nb, "two", "copy.md", "alpha\n"), origin=URI)

    assert row["outcome"] == "origin added"
    assert [o["kind"] for o in _provenance(nb, "Resource-1")["origins"]] == ["external", "path"]


# --- the lookups themselves ------------------------------------------------------------------------------------------

def test_the_uri_lookup_reads_resources_provenance_only(nb):
    nb.add_resource("a.md", "alpha\n", page_url=PAGE)
    write_provenance(nb.root, "Collateral-1", "collateral/summary.md",
                     {"kind": "external", "uri": OTHER_URI, "parent": None, "title": None, "accessed_at": ADDED_AT},
                     ADDED_AT)

    uri_to_label, hash_to_label, _text = _build_identity_maps(nb.root, read_index(nb.root))

    assert OTHER_URI not in uri_to_label
    assert uri_to_label == {PAGE: "Resource-1"}
    assert list(hash_to_label.values()) == ["Resource-1"]


def test_normalised_text_drops_line_end_differences_trailing_spaces_and_trailing_blank_lines():
    assert normalised_text_bytes(b"a \r\nb\r\n\r\n\n") == b"a\nb\n"
    assert normalised_text_bytes(b"a\rb") == b"a\nb\n"
    assert normalised_text_bytes(b"") == b""
    assert normalised_text_bytes(b"\n\n") == b""


def test_text_that_is_not_utf8_has_no_normalised_text():
    assert normalised_text_bytes(b"\xff\xfe\x00") is None


def test_the_text_hash_is_the_md5_of_the_normalised_bytes():
    assert hash_bytes(b"a\nb\n") == hash_bytes("a\nb\n".encode("utf-8"))

