"""
CLI tests of `ragnart types` (D96): one line per known file type with its parser, the registry policy, the connector
that claims it (the card's capability entries) and the operations this host enables.

The policy comes from the configuration (the autouse fixture's, which lists .md, .txt and .pdf) unless a test removes it;
then it comes from GET /v1/info of the card's registry, answered by the fake registries of tests/client_fixtures.py.
The card and secrets are temporary files; HOME and PATH are temporary, as in tests/test_cli_capabilities.py.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest
import yaml

from ragnart import cli
from ragnart.schema import FILE_TYPES
from client_fixtures import HOME_URL, SECRET_HOME, FakeRegistries, info_body, install, make_card, standard_table

SECRET_TEXT = "placeholder-secret-do-not-use-0123456789"


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.delenv("RAGNART_CLIENT_CARD", raising=False)
    return folder


@pytest.fixture
def empty_path(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "empty-bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", str(folder))
    return folder


def _card(tmp_path: Path, monkeypatch, connectors: list[dict] | None = None) -> Path:
    """A private card with one registry (home), and RAGNART_CLIENT_CARD pointing at it."""
    secrets = tmp_path / "secrets"
    secrets.mkdir(exist_ok=True)
    secret = secrets / "home"
    secret.write_text(SECRET_TEXT, encoding="utf-8")
    os.chmod(secret, 0o600)
    data: dict = {"registries": {"home": {"url": HOME_URL, "secret_file": str(secret)}}}
    if connectors is not None:
        data["connectors"] = connectors
    card = tmp_path / "card" / "client.yaml"
    card.parent.mkdir(exist_ok=True)
    card.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    os.chmod(card, 0o600)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", str(card))
    return card


def _executable(folder: Path, name: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / name
    script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IXUSR)


def test_the_table_lists_every_known_type_with_its_parser_and_the_configured_policy(home, empty_path, capsys):
    assert cli.main(["types"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "policy from: the local registry configuration"
    assert lines[1].split() == ["type", "parser", "policy", "connector", "operations"]
    assert len(lines) == 2 + len(FILE_TYPES)
    rows = {line.split()[0]: line for line in lines[2:]}
    assert set(rows) == set(FILE_TYPES)
    assert "docling" in rows["pdf"] and "accepted" in rows["pdf"] and "not accepted" not in rows["pdf"]
    assert "not accepted" in rows["csv"]
    assert "url" in rows["url"] and "not accepted" in rows["url"]
    assert "none declared" in rows["md"]


def test_json_gives_parser_flat_policy_connectors_and_operations_per_type(home, empty_path, capsys):
    assert cli.main(["types", "--json"]) == 0

    data = json.loads(capsys.readouterr().out)
    assert data["policy_source"] == "the local registry configuration"
    by_type = {row["type"]: row for row in data["types"]}
    assert list(by_type) == list(FILE_TYPES)
    assert by_type["pdf"]["parser"] == "docling" and by_type["pdf"]["flat_chunked"] is False
    assert by_type["pdf"]["policy"] == "accepted"
    assert by_type["yaml"]["flat_chunked"] is True and by_type["yml"]["parser"] == "text"
    assert by_type["jsonl"]["parser"] == "jsonl" and by_type["jsonl"]["policy"] == "not accepted"
    assert by_type["md"]["operations"] == ["read", "edit"]
    assert by_type["md"]["connectors"] == []
    assert by_type["pdf"]["operations"] == []


def test_a_card_capability_names_its_connector_and_enables_its_operation(home, empty_path, capsys, monkeypatch, tmp_path):
    _executable(tmp_path / "bin", "fake-office-edit")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    _card(tmp_path, monkeypatch, connectors=[{
        "type": "filesystem",
        "capabilities": [{"operation": "edit", "types": ["docx"], "provider": {"cli": "fake-office-edit"}}],
    }])

    assert cli.main(["types", "--json"]) == 0

    by_type = {row["type"]: row for row in json.loads(capsys.readouterr().out)["types"]}
    assert by_type["docx"]["connectors"] == ["filesystem"]
    assert by_type["docx"]["operations"] == ["edit"]
    assert by_type["pdf"]["connectors"] == []


def test_a_capability_whose_provider_is_not_on_this_host_names_the_connector_but_enables_nothing(
    home, empty_path, capsys, monkeypatch, tmp_path,
):
    _card(tmp_path, monkeypatch, connectors=[{
        "type": "filesystem",
        "capabilities": [{"operation": "edit", "types": ["docx"], "provider": {"cli": "absent-office-edit"}}],
    }])

    assert cli.main(["types", "--json"]) == 0

    by_type = {row["type"]: row for row in json.loads(capsys.readouterr().out)["types"]}
    assert by_type["docx"]["connectors"] == ["filesystem"]
    assert by_type["docx"]["operations"] == []


def test_without_a_configuration_the_policy_comes_from_info_of_the_named_registry(
    home, empty_path, capsys, monkeypatch, tmp_path,
):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    card = make_card(tmp_path)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", card)
    info = {**info_body("home"), "accepted_file_types": [".md", ".pdf"]}
    install(monkeypatch, FakeRegistries(standard_table(home={"info": info})))

    assert cli.main(["types", "--registry", "home", "--json"]) == 0

    data = json.loads(capsys.readouterr().out)
    assert data["policy_source"] == "registry home (GET /v1/info)"
    by_type = {row["type"]: row for row in data["types"]}
    assert by_type["pdf"]["policy"] == "accepted"
    assert by_type["md"]["policy"] == "accepted"
    assert by_type["docx"]["policy"] == "not accepted"


def test_without_a_configuration_and_two_registries_the_policy_is_not_known_until_one_is_named(
    home, empty_path, capsys, monkeypatch, tmp_path,
):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", make_card(tmp_path))
    install(monkeypatch, FakeRegistries(standard_table()))

    assert cli.main(["types"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "policy: not known (give --registry)"
    assert all("not known (give --registry)" in line for line in lines[2:])


def test_a_registry_that_does_not_answer_info_leaves_the_policy_not_known(
    home, empty_path, capsys, monkeypatch, tmp_path,
):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", make_card(tmp_path))
    install(monkeypatch, FakeRegistries(standard_table(home={"status": 503})))

    assert cli.main(["types", "--registry", "home", "--json"]) == 0

    data = json.loads(capsys.readouterr().out)
    assert {row["policy"] for row in data["types"]} == {"not known"}


def test_a_registry_name_not_on_the_card_is_refused(home, empty_path, capsys, monkeypatch, tmp_path):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", make_card(tmp_path))

    assert cli.main(["types", "--registry", "nowhere"]) == 1

    assert "ragnart: refused: registry 'nowhere' is not on the client card" in capsys.readouterr().err


def test_the_help_names_the_policy_and_the_capability(capsys):
    with pytest.raises(SystemExit):
        cli.main(["types", "--help"])
    text = capsys.readouterr().out
    assert "--registry" in text and "--config" in text and "--json" in text
    assert "parser" in text and "policy" in text
