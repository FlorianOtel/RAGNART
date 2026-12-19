"""
CLI tests of `ragnart capabilities` (D93): the human lines and --json for a native file, a local .docx with and without
a card capability, a .url shortcut, an unclaimed URI (exit 1, the refusal line), and a local file with no card at all.

The card is a real client card file under a temporary folder (RAGNART_CLIENT_CARD), with a private secret file, so the
loader runs as it does for every command. HOME and PATH are temporary: the skill and cli providers are looked up there.
No ragnart.yaml is read and no registry is contacted.
"""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest
import yaml

from ragnart import cli
from ragnart.capability_resolve import OPERATIONS

SECRET_TEXT = "placeholder-secret-do-not-use-0123456789"
DOCX_URI = "https://docs.example.invalid/reports/quarterly.docx"


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    monkeypatch.delenv("RAGNART_CLIENT_CARD", raising=False)
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    return folder


@pytest.fixture
def empty_path(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "empty-bin"
    folder.mkdir()
    monkeypatch.setenv("PATH", str(folder))
    return folder


def _card(tmp_path: Path, monkeypatch, capabilities: list[dict] | None = None) -> Path:
    """Write a valid private card with one registry, and point RAGNART_CLIENT_CARD at it."""
    secrets = tmp_path / "secrets"
    secrets.mkdir(exist_ok=True)
    secret = secrets / "home"
    secret.write_text(SECRET_TEXT, encoding="utf-8")
    os.chmod(secret, 0o600)
    data: dict = {"registries": {"home": {"url": "http://127.0.0.1:8100", "secret_file": str(secret)}}}
    if capabilities is not None:
        data["connectors"] = capabilities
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


def _lines(capsys) -> list[str]:
    return capsys.readouterr().out.splitlines()


def test_a_native_markdown_file_prints_the_lines_and_exits_zero(tmp_path, home, empty_path, capsys):
    note = tmp_path / "notes.md"
    note.write_text("# notes\n", encoding="utf-8")

    assert cli.main(["capabilities", str(note)]) == 0

    lines = _lines(capsys)
    assert lines[:4] == [f"target: {note}", "connector: filesystem", "multi_part: no", "type: md (native)"]
    assert lines[4:6] == ["read: available (native)", "edit: available (native)"]
    assert lines[6].startswith("live_edit: not available on this host (")
    assert lines[7].startswith("render: not available on this host (")
    assert lines[8].startswith("fetch: not available on this host (")
    assert lines[9].startswith("observe: not available on this host (")
    assert len(lines) == 4 + len(OPERATIONS)


def test_json_prints_one_object_with_each_operation(tmp_path, home, empty_path, capsys):
    note = tmp_path / "notes.md"
    note.write_text("# notes\n", encoding="utf-8")

    assert cli.main(["capabilities", str(note), "--json"]) == 0

    listing = json.loads(capsys.readouterr().out)
    assert listing["target"] == str(note)
    assert listing["connector"] == "filesystem"
    assert listing["type"] == "md"
    assert listing["native"] is True
    assert list(listing["operations"]) == list(OPERATIONS)
    assert listing["operations"]["read"] == {"available": True, "detail": "native"}
    assert listing["operations"]["observe"]["available"] is False


def test_a_local_docx_with_no_card_at_all_exits_zero_and_enables_nothing(tmp_path, home, empty_path, capsys, monkeypatch):
    monkeypatch.setenv("RAGNART_CLIENT_CARD", str(tmp_path / "no-such-card.yaml"))
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")

    assert cli.main(["capabilities", str(doc)]) == 0

    lines = _lines(capsys)
    assert lines[1] == "connector: filesystem"
    assert lines[3] == "type: docx"
    assert all("not available on this host" in line for line in lines[4:])
    assert lines[4] == (
        "read: not available on this host (no connector on this host enables read for docx)"
    )


def test_a_local_docx_with_a_card_capability_prints_the_provider_on_this_host(
    tmp_path, home, empty_path, capsys, monkeypatch,
):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    _executable(tmp_path / "bin", "fake-office-edit")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    _card(tmp_path, monkeypatch, capabilities=[{
        "type": "filesystem",
        "capabilities": [{"operation": "edit", "types": ["docx"], "provider": {"cli": "fake-office-edit"}}],
    }])

    assert cli.main(["capabilities", str(doc)]) == 0

    lines = _lines(capsys)
    assert lines[4] == "read: not available on this host (no connector on this host enables read for docx)"
    assert lines[5] == "edit: available (the filesystem connector's cli fake-office-edit)"


def test_a_missing_cli_provider_is_not_available_with_its_reason(tmp_path, home, empty_path, capsys, monkeypatch):
    doc = tmp_path / "plan.docx"
    doc.write_bytes(b"x")
    _card(tmp_path, monkeypatch, capabilities=[{
        "type": "filesystem",
        "capabilities": [{"operation": "edit", "types": ["docx"], "provider": {"cli": "fake-office-edit"}}],
    }])

    assert cli.main(["capabilities", str(doc)]) == 0

    assert _lines(capsys)[5] == (
        "edit: not available on this host (the filesystem connector's cli fake-office-edit is not on PATH)"
    )


def test_a_url_file_to_a_web_docx_shows_fetch_and_observe_from_the_web_connector(
    tmp_path, home, empty_path, capsys, monkeypatch,
):
    monkeypatch.setenv("RAGNART_CLIENT_CARD", str(tmp_path / "no-such-card.yaml"))
    shortcut = tmp_path / "report.url"
    shortcut.write_text(f"[InternetShortcut]\nURL={DOCX_URI}\n", encoding="utf-8")

    assert cli.main(["capabilities", str(shortcut)]) == 0

    lines = _lines(capsys)
    assert lines[0] == f"target: {DOCX_URI}"
    assert lines[1] == "connector: web"
    assert lines[3] == "type: docx"
    assert lines[8] == "fetch: available (the web connector's fetcher)"
    assert lines[9] == "observe: available (ragnart observe, harness-reported)"


def test_an_unclaimed_uri_exits_one_with_the_refusal_line(tmp_path, home, empty_path, capsys, monkeypatch):
    monkeypatch.setenv("RAGNART_CLIENT_CARD", str(tmp_path / "no-such-card.yaml"))

    assert cli.main(["capabilities", "ftp://files.example.invalid/archive.zip"]) == 1

    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == (
        "ragnart: refused: unsupported item type: no connector claims ftp://files.example.invalid/archive.zip\n"
    )


def test_an_input_that_is_neither_a_file_nor_a_uri_exits_one(tmp_path, home, empty_path, capsys, monkeypatch):
    monkeypatch.setenv("RAGNART_CLIENT_CARD", str(tmp_path / "no-such-card.yaml"))

    assert cli.main(["capabilities", "missing-item.docx"]) == 1

    assert "ragnart: refused: missing-item.docx: not an existing file and not a URI" in capsys.readouterr().err


def test_the_help_text_says_enables_and_available_and_never_gate_or_restrict(capsys):
    with pytest.raises(SystemExit) as caught:
        cli.main(["capabilities", "--help"])

    assert caught.value.code == 0
    text = capsys.readouterr().out.lower()
    assert "enables" in text
    assert "not available on this host" in text
    for word in ("gate", "restrict"):
        assert word not in text


# F1 to F3: the configuration's connectors, the item type hook, and a notebook resource's origin.

CONFIG_HOST = "files.example.invalid"
CONFIG_URI = f"https://{CONFIG_HOST}/shared/Doc.aspx?file=Report.docx&action=default"
CONFIG_SCHEME_URI = "examplestore://collection/item-1"


def _write_config(tmp_path: Path, monkeypatch, data: dict, name: str = "ragnart.yaml", env: bool = True) -> Path:
    """Write a configuration mapping (not a full registry configuration) and point RAGNART_CONFIG at it."""
    path = tmp_path / "config" / name
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    if env:
        monkeypatch.setenv("RAGNART_CONFIG", str(path))
    return path


@pytest.fixture
def config_loader(monkeypatch):
    """Stand the configuration loader in for load_config's required-key checks: the file is read as its mapping."""
    def load(path=None):
        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))

    monkeypatch.setattr(cli, "load_config", load)


def _hook_spec(tmp_path: Path) -> str:
    hook = tmp_path / "hooks" / "item_hooks.py"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("def item_type(uri):\n    return 'docx' if 'file=' in uri else None\n", encoding="utf-8")
    return f"{hook}:item_type"


def _notebook_resource(tmp_path: Path, origins: list | None) -> Path:
    root = tmp_path / "notebook"
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    (root / ".ragnart" / "project.toml").write_text('format = 1\nname = "example"\n', encoding="utf-8")
    (root / "resources").mkdir()
    path = root / "resources" / "meeting.md"
    path.write_text("# meeting\n", encoding="utf-8")
    index = {"format": 2, "items": [{"label": "Resource-1", "path": "resources/meeting.md"}], "drafts": {}}
    (root / ".ragnart" / "index.json").write_text(json.dumps(index), encoding="utf-8")
    if origins is not None:
        data = {"format": 1, "origins": origins}
        (root / ".ragnart" / "provenance" / "Resource-1.json").write_text(json.dumps(data), encoding="utf-8")
    return path


def test_b1_a_configured_connector_claims_the_host_and_its_type_comes_from_the_hook(
    tmp_path, home, empty_path, capsys, monkeypatch, config_loader,
):
    _write_config(tmp_path, monkeypatch, {"connectors": [{
        "type": "examplestore", "hosts": [CONFIG_HOST], "fetcher": "fetchers/examplestore.py:fetch",
        "item_type": _hook_spec(tmp_path),
    }]})

    assert cli.main(["capabilities", CONFIG_URI, "--json"]) == 0

    listing = json.loads(capsys.readouterr().out)
    assert listing["connector"] == "examplestore"
    assert listing["type"] == "docx"
    assert listing["operations"]["fetch"] == {"available": True, "detail": "the examplestore connector's fetcher"}


def test_b1_an_explicit_config_flag_names_the_configuration(tmp_path, home, empty_path, capsys, monkeypatch, config_loader):
    monkeypatch.setenv("RAGNART_CONFIG", str(tmp_path / "no-such-config.yaml"))
    config = _write_config(tmp_path, monkeypatch, {"connectors": [{
        "type": "examplestore", "schemes": ["examplestore"], "fetcher": "fetchers/examplestore.py:fetch",
    }]}, env=False)

    assert cli.main(["capabilities", CONFIG_SCHEME_URI, "--config", str(config)]) == 0

    assert _lines(capsys)[1] == "connector: examplestore"


def test_b2_a_configured_scheme_is_not_refused_and_its_untyped_item_is_unknown(
    tmp_path, home, empty_path, capsys, monkeypatch, config_loader,
):
    _write_config(tmp_path, monkeypatch, {"connectors": [{
        "type": "examplestore", "schemes": ["examplestore"], "fetcher": "fetchers/examplestore.py:fetch",
    }]})

    assert cli.main(["capabilities", CONFIG_SCHEME_URI]) == 0

    lines = _lines(capsys)
    assert lines[1] == "connector: examplestore"
    assert lines[3] == (
        "type: unknown (the path has no extension and the examplestore connector's item_type hook gives none)"
    )
    assert lines[4].startswith("read: not available on this host (the item type is unknown: ")
    assert lines[8] == "fetch: available (the examplestore connector's fetcher)"


def test_b2_the_json_of_an_unknown_type_gives_null_and_the_reason(tmp_path, home, empty_path, capsys, monkeypatch, config_loader):
    _write_config(tmp_path, monkeypatch, {"connectors": [{
        "type": "examplestore", "schemes": ["examplestore"], "fetcher": "fetchers/examplestore.py:fetch",
    }]})

    assert cli.main(["capabilities", CONFIG_SCHEME_URI, "--json"]) == 0

    listing = json.loads(capsys.readouterr().out)
    assert listing["type"] is None
    assert listing["type_detail"] == "the path has no extension and the examplestore connector's item_type hook gives none"
    assert "origin" not in listing


def test_b2_a_web_page_with_no_extension_is_typed_html_with_no_configuration(tmp_path, home, empty_path, capsys):
    # no configuration and no card: the web connector's default hosts
    assert cli.main(["capabilities", "https://docs.example.invalid/notes/page"]) == 0

    lines = _lines(capsys)
    assert lines[1] == "connector: web"
    assert lines[3] == "type: html"


def test_a_malformed_configuration_fails_as_other_commands_do(tmp_path, home, empty_path, capsys, monkeypatch):
    bad = tmp_path / "bad.yaml"
    bad.write_text("- not a mapping\n", encoding="utf-8")
    monkeypatch.setenv("RAGNART_CONFIG", str(bad))

    assert cli.main(["capabilities", CONFIG_URI]) == 128

    assert "ragnart: fatal: config:" in capsys.readouterr().err


def test_b3_a_notebook_resource_with_an_external_origin_is_observable_and_names_its_origin(
    tmp_path, home, empty_path, capsys,
):
    path = _notebook_resource(tmp_path, [{"kind": "external", "uri": CONFIG_SCHEME_URI, "title": None, "accessed_at": "x"}])

    assert cli.main(["capabilities", str(path)]) == 0

    lines = _lines(capsys)
    assert lines[1] == "connector: filesystem"
    assert lines[3] == "type: md (native)"
    assert lines[4] == f"origin: {CONFIG_SCHEME_URI}"
    assert "observe: available (ragnart observe, harness-reported)" in lines


def test_b3_the_json_of_a_notebook_resource_names_its_origin(tmp_path, home, empty_path, capsys):
    path = _notebook_resource(tmp_path, [{"kind": "page", "url": "https://docs.example.invalid/notes/page", "fetched_at": "x"}])

    assert cli.main(["capabilities", str(path), "--json"]) == 0

    listing = json.loads(capsys.readouterr().out)
    assert listing["origin"] == "https://docs.example.invalid/notes/page"
    assert listing["operations"]["observe"] == {"available": True, "detail": "ragnart observe, harness-reported"}


def test_b3_a_notebook_resource_without_an_origin_is_not_observable(tmp_path, home, empty_path, capsys):
    path = _notebook_resource(tmp_path, None)

    assert cli.main(["capabilities", str(path)]) == 0

    lines = _lines(capsys)
    assert not any(line.startswith("origin:") for line in lines)
    assert lines[9] == "observe: not available on this host (no connector on this host enables observe for md)"


def test_g1_a_capability_only_card_entry_for_a_configured_connector_enables_its_operation(
    tmp_path, home, empty_path, capsys, monkeypatch, config_loader,
):
    # The configuration claims the host; the card's capability-only entry says what this host can do with the type.
    _executable(tmp_path / "bin", "fake-config-read")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    _write_config(tmp_path, monkeypatch, {"connectors": [{
        "type": "examplestore", "hosts": [CONFIG_HOST], "fetcher": "fetchers/examplestore.py:fetch",
        "item_type": _hook_spec(tmp_path),
    }]})
    _card(tmp_path, monkeypatch, capabilities=[{"type": "examplestore", "capabilities": [
        {"operation": "read", "types": ["docx"], "provider": {"cli": "fake-config-read"}},
    ]}])

    assert cli.main(["capabilities", CONFIG_URI, "--json"]) == 0

    listing = json.loads(capsys.readouterr().out)
    assert listing["connector"] == "examplestore"
    assert listing["operations"]["read"] == {
        "available": True, "detail": "the examplestore connector's cli fake-config-read",
    }


def test_g1_registries_loads_a_card_with_a_capability_only_entry_for_an_undeclared_type(
    tmp_path, home, empty_path, capsys, monkeypatch,
):
    _card(tmp_path, monkeypatch, capabilities=[{"type": "ghoststore", "capabilities": [
        {"operation": "read", "types": ["pdf"], "provider": {"mcp": "example-reader"}},
    ]}])

    # The card loads: a capability-only entry is never a declared connector, so no other command refuses it.
    assert cli.main(["capabilities", "/nonexistent/file.pdf"]) == 1
    assert cli.load_client_card() is not None


def test_a_bare_file_uri_shows_the_file_connector_and_multi_part_no(tmp_path, home, empty_path, capsys, monkeypatch):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)

    assert cli.main(["capabilities", "file:///srv/share/report.pdf"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[1] == "connector: file"
    assert lines[2] == "multi_part: no"


def test_a_declared_multi_part_connector_shows_yes_in_text_and_true_in_json(
    tmp_path, home, empty_path, capsys, monkeypatch, config_loader,
):
    _write_config(tmp_path, monkeypatch, {"connectors": [{
        "type": "examplestore", "schemes": ["examplestore"], "fetcher": "fetchers/examplestore.py:fetch",
        "multi_part": True,
    }]})

    assert cli.main(["capabilities", CONFIG_SCHEME_URI]) == 0
    assert "multi_part: yes" in capsys.readouterr().out.splitlines()

    assert cli.main(["capabilities", CONFIG_SCHEME_URI, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["multi_part"] is True
