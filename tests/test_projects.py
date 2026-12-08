"""
Tests for ragnart/projects.py: project marker parsing.

Path matching no longer exists: every item is `global` (ragnart/sync_plan_core.py, ragnart/sync_submit.py).
"""

from __future__ import annotations

import logging

import pytest

from ragnart.notebook import ScopeError, scope_terms
from ragnart.projects import (
    RESERVED_PROJECT_KEYS,
    parse_project_toml,
)


def _write_toml(tmp_path, text: str) -> str:
    """Write `text` to a project.toml under tmp_path and return its path."""
    marker = tmp_path / "project.toml"
    marker.write_text(text, encoding="utf-8")
    return str(marker)


def test_parse_valid_toml_returns_name_id_and_tags(tmp_path):
    # Non-reserved keys (here `kind`) must come back as tags.
    path = _write_toml(
        tmp_path,
        'name = "Acme"\nid = "acme"\nkind = "customer"\n',
    )

    parsed = parse_project_toml(path)

    assert parsed is not None
    assert parsed["name"] == "Acme"
    assert parsed["id"] == "acme"
    assert parsed["tags"] == {"kind": "customer"}
    # Defaults when the reserved keys are absent.
    assert parsed["inherit_access"] is True
    assert parsed["mode"] is None


def test_parse_reserved_keys_are_not_tags(tmp_path):
    path = _write_toml(
        tmp_path,
        'name = "RAGNART"\nid = "ragnart"\nmode = "crawl"\n'
        'grounding = "open"\ncapture = false\n',
    )

    parsed = parse_project_toml(path)

    assert parsed is not None
    assert parsed["mode"] == "crawl"
    assert parsed["tags"] == {}
    assert {"name", "id", "mode", "grounding", "capture"} <= RESERVED_PROJECT_KEYS


def test_parse_returns_init_fields_when_set(tmp_path):
    # The four keys `init` writes come back as their raw values.
    path = _write_toml(
        tmp_path,
        'format = 1\nname = "ACME-Q2"\nid = "acme-q2"\n'
        'grounding = "strict"\ncapture = true\ninbox_expiry_days = 14\n',
    )

    parsed = parse_project_toml(path)

    assert parsed is not None
    assert parsed["format"] == 1
    assert parsed["grounding"] == "strict"
    assert parsed["capture"] is True
    assert parsed["inbox_expiry_days"] == 14


def test_parse_init_fields_are_none_when_absent(tmp_path):
    path = _write_toml(tmp_path, 'name = "Acme"\nid = "acme"\n')

    parsed = parse_project_toml(path)

    assert parsed is not None
    assert parsed["format"] is None
    assert parsed["grounding"] is None
    assert parsed["capture"] is None
    assert parsed["inbox_expiry_days"] is None


def test_format_key_is_reserved_not_a_tag(tmp_path):
    # A `format` key must never become a stray tag (design §14 D43).
    path = _write_toml(tmp_path, 'format = 1\nname = "Acme"\nid = "acme"\n')

    parsed = parse_project_toml(path)

    assert parsed is not None
    assert parsed["tags"] == {}
    assert "format" in RESERVED_PROJECT_KEYS


def test_parse_missing_name_or_id_logs_and_returns_none(tmp_path, caplog):
    path = _write_toml(tmp_path, 'id = "acme"\n')

    with caplog.at_level(logging.ERROR):
        result = parse_project_toml(path)

    assert result is None
    assert any(
        record.levelno == logging.ERROR and path in record.getMessage()
        for record in caplog.records
    )


def test_parse_malformed_toml_logs_and_returns_none(tmp_path, caplog):
    path = _write_toml(tmp_path, 'name = "unterminated\n')

    with caplog.at_level(logging.ERROR):
        result = parse_project_toml(path)

    assert result is None
    assert any(
        record.levelno == logging.ERROR and path in record.getMessage()
        for record in caplog.records
    )


# ---------------------------------------------------------------------------
# the `scope` key (D83): parsed raw, validated by the notebook logic
# ---------------------------------------------------------------------------

def test_scope_is_returned_raw_as_a_string_or_a_list_and_is_not_a_tag(tmp_path):
    as_string = parse_project_toml(_write_toml(tmp_path, 'name = "A"\nid = "a"\nscope = "source:nas"\n'))
    assert as_string["scope"] == "source:nas"
    assert "scope" not in as_string["tags"]

    as_list = parse_project_toml(_write_toml(tmp_path, 'name = "A"\nid = "a"\nscope = ["tag:k=v", "source:nas"]\n'))
    assert as_list["scope"] == ["tag:k=v", "source:nas"]
    assert "scope" not in as_list["tags"]


def test_scope_is_none_when_the_key_is_absent(tmp_path):
    assert parse_project_toml(_write_toml(tmp_path, 'name = "A"\nid = "a"\n'))["scope"] is None


def test_parse_does_not_validate_scope_so_a_bad_value_does_not_drop_the_project(tmp_path):
    parsed = parse_project_toml(_write_toml(tmp_path, 'name = "A"\nid = "a"\nscope = 3\n'))
    assert parsed is not None
    assert parsed["scope"] == 3


def test_scope_terms_is_the_name_term_then_the_string_or_each_list_term_without_repeats():
    assert scope_terms("ACME", None) == ["name:ACME"]
    assert scope_terms("ACME", "") == ["name:ACME"]
    assert scope_terms("ACME", []) == ["name:ACME"]
    assert scope_terms("ACME", "source:nas") == ["name:ACME", "source:nas"]
    assert scope_terms("ACME", ["tag:k=v", "", "source:nas", "tag:k=v"]) == [
        "name:ACME", "tag:k=v", "source:nas",
    ]


@pytest.mark.parametrize("value", [3, True, {"a": "b"}, ["source:nas", 4], [["nested"]]])
def test_scope_terms_refuses_any_other_type_and_names_the_value_found(value):
    with pytest.raises(ScopeError) as excinfo:
        scope_terms("ACME", value)
    assert f"(found {value!r})" in str(excinfo.value)
    assert "project.toml's scope key must be a scope term or a list of scope terms" in str(excinfo.value)
