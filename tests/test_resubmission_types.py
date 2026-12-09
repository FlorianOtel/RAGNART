"""
Tests for the file-type scope of a pipeline version change (design D86): ragnart/schema.py needs_resubmission and its
helpers, and the watchdog's migration count, ragnart/collection.py count_affected_older_points().

A version declares the file types it changed relative to the version before it (PIPELINE_CHANGED_TYPES). An item stamped
with an older version is submitted again only when its own file type is one such change lists. Nothing here touches a
registry, Qdrant or the NAS: the Qdrant client is a recording stub.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from ragnart import schema
from ragnart.collection import count_affected_older_points
from ragnart.schema import (
    CHANGES_ALL_FILE_TYPES,
    CURRENT_PIPELINE_VERSION,
    PIPELINE_CHANGED_TYPES,
    PIPELINE_VERSION_P1,
    PIPELINE_VERSION_P2,
    PIPELINE_VERSION_P3,
    file_type_of_key,
    item_needs_resubmission,
    needs_resubmission,
    older_versions,
    resubmission_types,
)

P2_TYPES = frozenset({"pdf", "docx", "pptx", "png", "jpg", "jpeg"})


def test_p2_and_p3_declare_the_file_types_they_changed():
    assert PIPELINE_CHANGED_TYPES[PIPELINE_VERSION_P2] == P2_TYPES
    assert PIPELINE_CHANGED_TYPES[PIPELINE_VERSION_P3] == frozenset({"html"})
    assert PIPELINE_VERSION_P1 not in PIPELINE_CHANGED_TYPES
    assert CURRENT_PIPELINE_VERSION == PIPELINE_VERSION_P3 == "p3"


@pytest.mark.parametrize("file_type", ["pdf", "docx", "pptx", "png", "jpg", "jpeg"])
def test_an_older_item_of_a_changed_type_needs_resubmission(file_type):
    assert needs_resubmission("p1", "p2", file_type) is True


def test_a_p2_html_item_needs_resubmission_under_p3_and_a_p2_pdf_item_does_not():
    assert needs_resubmission("p2", "p3", "html") is True
    assert needs_resubmission("p2", "p3", "pdf") is False
    assert needs_resubmission("p1", "p3", "png") is True


@pytest.mark.parametrize("file_type", ["md", "txt", "yaml", "ipynb", "jsonl", "claude_chat", "csv"])
def test_an_older_item_of_an_unchanged_type_is_left_alone(file_type):
    assert needs_resubmission("p1", "p2", file_type) is False


@pytest.mark.parametrize("file_type", [".PDF", "Pdf", ".Png"])
def test_the_file_type_is_compared_without_dot_and_in_lower_case(file_type):
    assert needs_resubmission("p1", "p2", file_type) is True


@pytest.mark.parametrize("file_type", [None, "", ".", "   "])
def test_an_unknown_or_empty_file_type_is_not_affected(file_type):
    assert needs_resubmission("p1", "p2", file_type) is False


def test_an_item_already_on_the_current_version_is_never_affected():
    assert needs_resubmission("p2", "p2", "pdf") is False


def test_an_item_with_no_version_is_affected_only_by_its_type():
    assert needs_resubmission(None, "p2", "pdf") is True
    assert needs_resubmission(None, "p2", "md") is False


def test_an_unordered_current_version_affects_nothing():
    assert needs_resubmission("p1", "current", "pdf") is False


def test_resubmission_types_is_the_union_of_the_later_changes():
    assert resubmission_types("p1", "p2") == P2_TYPES
    assert resubmission_types(None, "p2") == P2_TYPES
    assert resubmission_types("p2", "p2") == frozenset()
    assert resubmission_types("p2", "p3") == frozenset({"html"})
    assert resubmission_types("p1", "p3") == P2_TYPES | {"html"}


def test_a_later_version_that_changed_every_type_affects_every_older_type(monkeypatch):
    # A hypothetical future version (p4): the real versions are p1, p2 and p3.
    monkeypatch.setitem(PIPELINE_CHANGED_TYPES, "p4", CHANGES_ALL_FILE_TYPES)

    assert resubmission_types("p1", "p4") == CHANGES_ALL_FILE_TYPES
    assert needs_resubmission("p2", "p4", "md") is True
    assert needs_resubmission("p2", "p4", "jsonl") is True
    assert needs_resubmission("p4", "p4", "md") is False


def test_a_union_over_two_steps_covers_both_steps(monkeypatch):
    # A hypothetical future version (p4) on top of p2 and p3: the union covers all three steps.
    monkeypatch.setitem(PIPELINE_CHANGED_TYPES, "p4", frozenset({"md"}))

    assert resubmission_types("p1", "p4") == P2_TYPES | {"html", "md"}
    assert needs_resubmission("p1", "p4", "md") is True
    assert needs_resubmission("p2", "p4", "md") is True
    assert needs_resubmission("p2", "p4", "html") is True
    assert needs_resubmission("p2", "p4", "pdf") is False


def test_older_versions_lists_every_version_before_current():
    assert older_versions("p1") == []
    assert older_versions("p2") == ["p1"]
    assert older_versions("p4") == ["p1", "p2", "p3"]
    assert older_versions("nonsense") == []


@pytest.mark.parametrize("key, expected", [
    ("/srv/nas/Report.PDF", "pdf"),
    ("/srv/nas/deck.pptx", "pptx"),
    ("/srv/nas/no-suffix", None),
    ("/srv/nas/.hidden", "hidden"),
    ("claude-session://0b1f-uuid", None),
    ("opencode://ses_abc", None),
])
def test_file_type_of_key_reads_the_suffix_of_a_filesystem_key(key, expected):
    assert file_type_of_key(key) == expected


def test_a_registry_item_uses_its_own_file_type():
    item = {"key": "/srv/nas/a.md", "pipeline_version": "p1", "file_type": "pdf"}

    assert item_needs_resubmission(item, "p2") is True


def test_a_registry_item_without_a_file_type_falls_back_to_its_key_suffix():
    assert item_needs_resubmission({"key": "/srv/nas/a.pdf", "pipeline_version": "p1", "file_type": None}, "p2") is True
    assert item_needs_resubmission({"key": "/srv/nas/a.md", "pipeline_version": "p1", "file_type": None}, "p2") is False


def test_a_claude_session_item_is_never_affected_by_p2():
    item = {"key": "claude-session://uuid", "pipeline_version": "p1", "file_type": "claude_chat"}

    assert item_needs_resubmission(item, "p2") is False


def test_an_item_on_the_current_version_is_not_resubmitted_by_the_listing_rule():
    item = {"key": "/srv/nas/a.pdf", "pipeline_version": "p2", "file_type": "pdf"}

    assert item_needs_resubmission(item, "p2") is False


# ---------------------------------------------------------------------------
# The watchdog's migration count (count_affected_older_points)
# ---------------------------------------------------------------------------

def _counting_client(counts: list[int]) -> MagicMock:
    """A stub Qdrant client whose count() answers the given numbers in order, and records every filter it was given."""
    client = MagicMock()
    client.count.side_effect = [MagicMock(count=n) for n in counts]
    return client


def _conditions(filter_) -> dict[str, object]:
    """The (key, value) of each must-condition of a Qdrant filter, by payload key."""
    found: dict[str, object] = {}
    for condition in filter_.must:
        found[condition.key] = condition.match.value if hasattr(condition.match, "value") else condition.match.any
    return found


def test_the_count_is_the_older_points_of_a_changed_type_only():
    client = _counting_client([1234])

    total = count_affected_older_points(client, "documents", "p2")

    assert total == 1234
    assert client.count.call_count == 1
    _args, kwargs = client.count.call_args
    assert kwargs["exact"] is True
    conditions = _conditions(kwargs["count_filter"])
    assert conditions[schema.FIELD_PIPELINE_VERSION] == "p1"
    assert sorted(conditions[schema.FIELD_FILE_TYPE]) == sorted(P2_TYPES)


def test_the_count_is_zero_when_there_is_no_older_version():
    client = _counting_client([])

    assert count_affected_older_points(client, "documents", "p1") == 0
    client.count.assert_not_called()


def test_the_p3_count_sums_the_p1_and_p2_points_of_the_types_each_step_changed():
    # Real versions, no monkeypatch: p1 points of p2's and p3's types, p2 points of p3's type (html).
    client = _counting_client([100, 7])

    total = count_affected_older_points(client, "documents", CURRENT_PIPELINE_VERSION)

    assert total == 107
    assert client.count.call_count == 2
    first, second = (call.kwargs["count_filter"] for call in client.count.call_args_list)
    first_conditions = _conditions(first)
    assert first_conditions[schema.FIELD_PIPELINE_VERSION] == "p1"
    assert sorted(first_conditions[schema.FIELD_FILE_TYPE]) == sorted(P2_TYPES | {"html"})
    assert _conditions(second) == {schema.FIELD_PIPELINE_VERSION: "p2", schema.FIELD_FILE_TYPE: ["html"]}


def test_a_later_all_types_version_counts_every_point_of_the_older_version(monkeypatch):
    # A hypothetical future version (p4) that changed every type: each older version (p1, p2, p3) is counted whole.
    monkeypatch.setitem(PIPELINE_CHANGED_TYPES, "p4", CHANGES_ALL_FILE_TYPES)
    client = _counting_client([10, 20, 30])

    total = count_affected_older_points(client, "documents", "p4")

    assert total == 60
    filters = [call.kwargs["count_filter"] for call in client.count.call_args_list]
    # Every older version is followed by p4, which changed every type: each filter is the version alone.
    versions = [_conditions(f) for f in filters]
    assert versions == [
        {schema.FIELD_PIPELINE_VERSION: "p1"},
        {schema.FIELD_PIPELINE_VERSION: "p2"},
        {schema.FIELD_PIPELINE_VERSION: "p3"},
    ]
