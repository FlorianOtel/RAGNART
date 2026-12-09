"""
Tests for `ragnart where --json` (CF-9, C6): one JSON object with the same fields as the labelled lines.

The helpers mirror tests/test_cli_where_name.py. No test reaches the network: the registries are the fake of
tests/client_fixtures.py, and the host configuration is a stub naming registry 'aws'.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from client_fixtures import (
    FakeRegistries,
    install,
    make_card,
    projects_body,
    standard_table,
)
from conftest import copy_test_catalogue
from ragnart import cli
from ragnart.schema import SOURCE_ID_NAS

OTHER_SOURCE = "other-host-source"
NOTEBOOK_NAME = "ACME-Q2"
JSON_KEYS = {"notebook", "folder", "index_registry", "scope", "host_registry", "grounding"}


def _notebook(root: Path, grounding: str = "open", registry: str = "aws") -> Path:
    """A real notebook folder at `root`: marker with the grounding, a valid index, the folders."""
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    for sub in ("resources", "collateral", "inbox"):
        (root / sub).mkdir()
    (root / ".ragnart" / "project.toml").write_text(
        f'format = 1\nname = "{NOTEBOOK_NAME}"\nid = "11111111-2222-3333-4444-555555555555"\n'
        f'grounding = "{grounding}"\n',
        encoding="utf-8",
    )
    (root / ".ragnart" / "index.json").write_text(
        f'{{"format": 2, "registry": "{registry}", "next": {{"Resource": 1, "Collateral": 1}}, "items": []}}',
        encoding="utf-8",
    )
    return root


def _row(project_id: str, name: str, path: str, source_id: str) -> dict:
    return {"id": project_id, "path": path, "name": name, "owner": "owner", "source_id": source_id,
            "tags": {}, "item_count": 1}


def _projects(*rows: dict) -> dict:
    return {"projects": [projects_body()["projects"][0], *rows]}


@pytest.fixture
def host(monkeypatch):
    state = {"config": {"registry": {"name": "aws"}, "sources": copy_test_catalogue()}}

    def load_host_config():
        return state["config"], (None if state["config"] else "no configuration")

    monkeypatch.setattr(cli, "_load_host_config", load_host_config)
    return state


@pytest.fixture
def card(tmp_path, monkeypatch):
    path = make_card(tmp_path)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", path)
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    return path


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(["where", *argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _fake(monkeypatch, projects: dict) -> FakeRegistries:
    fake = FakeRegistries(standard_table(aws={"projects": projects}))
    install(monkeypatch, fake)
    return fake


def _text_as_fields(lines: list[str]) -> dict:
    """The six labelled lines read back into the field names of the JSON form (scope split on ', ')."""
    values = {line.split(": ", 1)[0]: line.split(": ", 1)[1] for line in lines}
    return {
        "notebook": values["notebook"],
        "folder": values["folder"],
        "index_registry": values["index registry"],
        "scope": values["scope"].split(", "),
        "host_registry": values["host registry"],
        "grounding": values["grounding"],
    }


def test_where_here_json_prints_one_object_with_the_same_fields(tmp_path, monkeypatch, host, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME, grounding="open")
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(root / "resources"))

    code, out, err = _run(capsys, "--json")

    assert code == cli.EXIT_OK
    assert err == ""
    data = json.loads(out)
    assert set(data) == JSON_KEYS
    assert data == {
        "notebook": NOTEBOOK_NAME,
        "folder": str(root),
        "index_registry": "aws",
        "scope": [f"name:{NOTEBOOK_NAME}"],
        "host_registry": "aws",
        "grounding": "open",
    }
    assert isinstance(data["scope"], list)


def test_where_named_json_on_this_host(tmp_path, monkeypatch, host, card, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME, grounding="open")
    _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, str(root), SOURCE_ID_NAS)))

    code, out, err = _run(capsys, NOTEBOOK_NAME, "--json")

    assert code == cli.EXIT_OK
    assert err == ""
    data = json.loads(out)
    assert set(data) == JSON_KEYS
    assert data["folder"] == str(root)
    assert data["grounding"] == "open"
    assert data["scope"] == [f"name:{NOTEBOOK_NAME}"]


def test_where_named_json_when_not_on_this_host(monkeypatch, host, card, capsys):
    _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, "/elsewhere/ACME-Q2", OTHER_SOURCE)))

    code, out, err = _run(capsys, NOTEBOOK_NAME, "--json")

    assert code == cli.EXIT_OK
    assert err == ""
    assert json.loads(out) == {
        "notebook": NOTEBOOK_NAME,
        "folder": f"not on this host (registered at /elsewhere/ACME-Q2 on source {OTHER_SOURCE})",
        "index_registry": "aws",
        "scope": [f"name:{NOTEBOOK_NAME}"],
        "host_registry": "aws",
        "grounding": "strict (not on this host)",
    }


def test_where_json_and_text_agree(tmp_path, monkeypatch, host, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME, grounding="open")
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(root))

    _, text, _ = _run(capsys)
    _, as_json, _ = _run(capsys, "--json")

    assert _text_as_fields(text.splitlines()) == json.loads(as_json)


def test_where_json_refusals_stay_plain_text(tmp_path, monkeypatch, host, capsys):
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(tmp_path))

    code, out, err = _run(capsys, "--json")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert err == "ragnart: not inside a ragnart project\n"
