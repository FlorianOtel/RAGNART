"""
Tests for ragnart/projects.py: project marker parsing.

Path matching no longer exists: every item is `global` (ragnart/sync_plan_core.py, ragnart/sync_submit.py).
"""

from __future__ import annotations

import logging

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
