"""
Tests for ragnart/client_card.py: the card loader (names, URLs, unknown keys, mode checks, path resolution)
and read_secret (the one place a secret is read, stripped, and refused when it is not private).

Every card and secret file is a tmp file, with placeholder values that name no host. The card path comes from
an explicit argument or from RAGNART_CLIENT_CARD, which conftest does not set, so no test reads a real card.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml

from ragnart.client_card import (
    CLIENT_CARD_ENV,
    ClientCardError,
    load_client_card,
    load_client_submission,
    read_secret,
    resolve_client_card_path,
)
from ragnart.config import ConfigError

SECRET_TEXT = "placeholder-secret-do-not-use-0123456789"


def _write_card(path: Path, data, mode: int = 0o600) -> str:
    """Write a card as YAML with the given mode and return its path as a string."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False) if not isinstance(data, str) else data, encoding="utf-8")
    os.chmod(path, mode)
    return str(path)


def _write_secret(path: Path, content: str = SECRET_TEXT, mode: int = 0o600) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    os.chmod(path, mode)
    return str(path)


def _card_data(secrets_dir: Path) -> dict:
    """A valid card with two registries, in a fixed order. The secret files need not exist to load the card."""
    return {
        "registries": {
            "home": {"url": "http://127.0.0.1:8100", "secret_file": str(secrets_dir / "home")},
            "aws": {"url": "https://registry.example.invalid:8100", "secret_file": str(secrets_dir / "aws")},
        }
    }


@pytest.fixture(autouse=True)
def _no_ambient_card(monkeypatch):
    """No test reads a card named by the environment unless it sets the variable itself."""
    monkeypatch.delenv(CLIENT_CARD_ENV, raising=False)


# ---------------------------------------------------------------------------
# Loading a valid card
# ---------------------------------------------------------------------------

def test_a_valid_card_loads_with_the_registries_in_card_order(tmp_path):
    path = _write_card(tmp_path / "card" / "client.yaml", _card_data(tmp_path / "secrets"))

    card = load_client_card(path)

    assert list(card) == ["home", "aws"]
    assert card["home"] == {"url": "http://127.0.0.1:8100", "secret_file": str(tmp_path / "secrets" / "home")}
    assert card["aws"]["url"] == "https://registry.example.invalid:8100"


def test_the_card_is_not_required_to_hold_a_secret_file_that_exists(tmp_path):
    """load_client_card names the secret files and does not read them: a missing secret file still loads."""
    path = _write_card(tmp_path / "client.yaml", _card_data(tmp_path / "no-such-dir"))

    assert set(load_client_card(path)) == {"home", "aws"}


def test_tilde_in_secret_file_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    data = {"registries": {"home": {"url": "http://127.0.0.1:8100", "secret_file": "~/.ragnart/secrets/home"}}}
    path = _write_card(tmp_path / "client.yaml", data)

    card = load_client_card(path)

    assert card["home"]["secret_file"] == str(tmp_path / ".ragnart" / "secrets" / "home")


def test_a_card_path_with_tilde_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    _write_card(tmp_path / ".ragnart" / "client.yaml", _card_data(tmp_path / "secrets"))

    assert set(load_client_card("~/.ragnart/client.yaml")) == {"home", "aws"}


# ---------------------------------------------------------------------------
# Path resolution: argument, then RAGNART_CLIENT_CARD, then the default
# ---------------------------------------------------------------------------

def test_the_environment_variable_names_the_card_when_no_path_is_given(tmp_path, monkeypatch):
    path = _write_card(tmp_path / "from-env.yaml", _card_data(tmp_path / "secrets"))
    monkeypatch.setenv(CLIENT_CARD_ENV, path)

    assert set(load_client_card()) == {"home", "aws"}


def test_an_explicit_path_wins_over_the_environment_variable(tmp_path, monkeypatch):
    monkeypatch.setenv(CLIENT_CARD_ENV, str(tmp_path / "does-not-exist.yaml"))
    path = _write_card(tmp_path / "explicit.yaml", _card_data(tmp_path / "secrets"))

    assert set(load_client_card(path)) == {"home", "aws"}


def test_the_default_path_is_under_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))

    assert resolve_client_card_path() == tmp_path / ".ragnart" / "client.yaml"
    _write_card(tmp_path / ".ragnart" / "client.yaml", _card_data(tmp_path / "secrets"))
    assert set(load_client_card()) == {"home", "aws"}


def test_a_missing_card_is_refused_and_the_path_is_named(tmp_path):
    missing = tmp_path / "absent.yaml"

    with pytest.raises(ClientCardError, match="no client card at") as exc:
        load_client_card(str(missing))
    assert str(missing) in str(exc.value)


# ---------------------------------------------------------------------------
# Mode checks: a card readable by its group or by others is refused
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mode", [0o640, 0o604, 0o644, 0o666])
def test_a_card_readable_by_group_or_others_is_refused(tmp_path, mode):
    path = _write_card(tmp_path / "client.yaml", _card_data(tmp_path / "secrets"), mode=mode)

    with pytest.raises(ClientCardError, match="readable by its group or by others"):
        load_client_card(path)


@pytest.mark.parametrize("mode", [0o600, 0o400])
def test_an_owner_only_card_is_accepted(tmp_path, mode):
    path = _write_card(tmp_path / "client.yaml", _card_data(tmp_path / "secrets"), mode=mode)

    assert set(load_client_card(path)) == {"home", "aws"}


def test_a_card_that_is_a_directory_is_refused(tmp_path):
    (tmp_path / "dir.yaml").mkdir()

    with pytest.raises(ClientCardError):
        load_client_card(str(tmp_path / "dir.yaml"))


# ---------------------------------------------------------------------------
# Registry names in the card follow the registry-name rule
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["all", "local", "default", "Home", "a_b", "has space"])
def test_a_reserved_or_malformed_registry_name_is_refused(tmp_path, name):
    data = {"registries": {name: {"url": "http://127.0.0.1:8100", "secret_file": str(tmp_path / "s")}}}
    path = _write_card(tmp_path / "client.yaml", data)

    with pytest.raises(ClientCardError, match="registry name"):
        load_client_card(path)


# ---------------------------------------------------------------------------
# Each entry: exactly url and secret_file, the url a real http(s) URL
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("missing", ["url", "secret_file"])
def test_a_missing_entry_key_is_refused(tmp_path, missing):
    entry = {"url": "http://127.0.0.1:8100", "secret_file": str(tmp_path / "s")}
    del entry[missing]
    path = _write_card(tmp_path / "client.yaml", {"registries": {"home": entry}})

    with pytest.raises(ClientCardError, match=f"missing key\\(s\\) {missing}"):
        load_client_card(path)


def test_an_unknown_entry_key_is_refused_so_a_typo_is_not_ignored(tmp_path):
    entry = {"url": "http://127.0.0.1:8100", "secret_file": str(tmp_path / "s"), "secert_file": "x"}
    path = _write_card(tmp_path / "client.yaml", {"registries": {"home": entry}})

    with pytest.raises(ClientCardError, match="unknown key"):
        load_client_card(path)


@pytest.mark.parametrize("url", ["ftp://127.0.0.1:8100", "127.0.0.1:8100", "http://", "", 8100])
def test_a_url_that_is_not_http_or_https_with_a_host_is_refused(tmp_path, url):
    entry = {"url": url, "secret_file": str(tmp_path / "s")}
    path = _write_card(tmp_path / "client.yaml", {"registries": {"home": entry}})

    with pytest.raises(ClientCardError, match="'url'"):
        load_client_card(path)


def test_an_entry_that_is_not_a_mapping_is_refused(tmp_path):
    path = _write_card(tmp_path / "client.yaml", {"registries": {"home": "http://127.0.0.1:8100"}})

    with pytest.raises(ClientCardError, match="must be a mapping"):
        load_client_card(path)


def test_an_empty_secret_file_path_is_refused(tmp_path):
    entry = {"url": "http://127.0.0.1:8100", "secret_file": "  "}
    path = _write_card(tmp_path / "client.yaml", {"registries": {"home": entry}})

    with pytest.raises(ClientCardError, match="'secret_file' must be a non-empty path"):
        load_client_card(path)


# ---------------------------------------------------------------------------
# The card's top level
# ---------------------------------------------------------------------------

def test_a_card_without_registries_is_refused(tmp_path):
    path = _write_card(tmp_path / "client.yaml", {"clients": {}})

    with pytest.raises(ClientCardError, match="'registries' key"):
        load_client_card(path)


def test_the_old_registrars_key_is_refused_naming_registries(tmp_path):
    """A card still written with the pre-rename key is refused by name, naming the new key and the file."""
    card_path = tmp_path / "client.yaml"
    data = _card_data(tmp_path / "secrets")
    data["registrars"] = data.pop("registries")
    path = _write_card(card_path, data)

    with pytest.raises(ClientCardError, match="'registrars' was renamed to 'registries'") as info:
        load_client_card(path)
    assert "rename it in this file" in str(info.value)
    assert path in str(info.value)


def test_an_unknown_top_level_key_is_refused(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["secret"] = "not-allowed-here"
    path = _write_card(tmp_path / "client.yaml", data)

    with pytest.raises(ClientCardError, match="unknown top-level key"):
        load_client_card(path)


@pytest.mark.parametrize("registries", [{}, [], "home"])
def test_an_empty_or_non_mapping_registries_is_refused(tmp_path, registries):
    path = _write_card(tmp_path / "client.yaml", {"registries": registries})

    with pytest.raises(ClientCardError, match="non-empty mapping"):
        load_client_card(path)


def test_invalid_yaml_is_refused(tmp_path):
    path = _write_card(tmp_path / "client.yaml", "registries: [unclosed\n")

    with pytest.raises(ClientCardError, match="not valid YAML"):
        load_client_card(path)


def test_a_client_card_error_is_a_configuration_error(tmp_path):
    """One exception type for a bad configuration: the card error is a ConfigError."""
    with pytest.raises(ConfigError):
        load_client_card(str(tmp_path / "absent.yaml"))


# ---------------------------------------------------------------------------
# read_secret
# ---------------------------------------------------------------------------

def test_read_secret_returns_the_stripped_content(tmp_path):
    secret_path = _write_secret(tmp_path / "home", content=f"  {SECRET_TEXT}\n")

    assert read_secret({"url": "http://127.0.0.1:8100", "secret_file": secret_path}) == SECRET_TEXT


@pytest.mark.parametrize("mode", [0o640, 0o644, 0o604])
def test_read_secret_refuses_a_secret_readable_by_group_or_others(tmp_path, mode):
    secret_path = _write_secret(tmp_path / "home", mode=mode)

    with pytest.raises(ClientCardError, match="readable by its group or by others") as exc:
        read_secret({"url": "http://127.0.0.1:8100", "secret_file": secret_path})
    # The refusal names the path, and never the content.
    assert SECRET_TEXT not in str(exc.value)


def test_read_secret_refuses_an_empty_file(tmp_path):
    secret_path = _write_secret(tmp_path / "home", content="\n")

    with pytest.raises(ClientCardError, match="is empty"):
        read_secret({"url": "http://127.0.0.1:8100", "secret_file": secret_path})


def test_read_secret_refuses_a_missing_file_and_names_it(tmp_path):
    missing = str(tmp_path / "absent")

    with pytest.raises(ClientCardError, match="no secret file at") as exc:
        read_secret({"url": "http://127.0.0.1:8100", "secret_file": missing})
    assert missing in str(exc.value)


def test_read_secret_refuses_an_entry_without_a_secret_file():
    with pytest.raises(ClientCardError, match="has no secret_file"):
        read_secret({"url": "http://127.0.0.1:8100"})


def test_read_secret_of_a_loaded_entry_round_trips(tmp_path):
    """The secret file a loaded card names is the file read_secret reads."""
    secrets_dir = tmp_path / "secrets"
    _write_secret(secrets_dir / "home")
    path = _write_card(tmp_path / "client.yaml", _card_data(secrets_dir))

    assert read_secret(load_client_card(path)["home"]) == SECRET_TEXT


def test_a_card_web_connector_block_is_carried_in_the_submission(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["web_connector"] = {"hosts": ["*.public.example"]}
    path = _write_card(tmp_path / "client.yaml", data)

    assert load_client_submission(path).connectors == {"web_connector": {"hosts": ["*.public.example"]}}


def test_a_card_web_connector_block_with_an_unknown_key_is_refused(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["web_connector"] = {"hosts": ["*.public.example"], "port": 8080}
    path = _write_card(tmp_path / "client.yaml", data)

    with pytest.raises(ClientCardError, match="'web_connector'"):
        load_client_submission(path)


def test_a_card_web_connector_exclude_hosts_is_carried_in_the_submission(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["web_connector"] = {"exclude_hosts": ["video.public.example"]}
    path = _write_card(tmp_path / "client.yaml", data)

    assert load_client_submission(path).connectors == {"web_connector": {"exclude_hosts": ["video.public.example"]}}


@pytest.mark.parametrize("block", [{"exclude_hosts": "video.public.example"}, {"exclude_hosts": [""]}])
def test_a_card_web_connector_malformed_exclude_hosts_is_refused(tmp_path, block):
    data = _card_data(tmp_path / "secrets")
    data["web_connector"] = block
    path = _write_card(tmp_path / "client.yaml", data)

    with pytest.raises(ClientCardError, match="'web_connector'"):
        load_client_submission(path)


# ---------------------------------------------------------------------------
# D93: connector capabilities in the client card. Existing cards load with the same result; the capabilities are
# carried only in the submission.
# ---------------------------------------------------------------------------

_BASE_REGISTRIES_EXPECTED = (
    lambda secrets: {
        "home": {"url": "http://127.0.0.1:8100", "secret_file": str(secrets / "home")},
        "aws": {"url": "https://registry.example.invalid:8100", "secret_file": str(secrets / "aws")},
    }
)


def test_regression_base_card_loads_with_the_same_registries_and_no_capabilities(tmp_path):
    path = _write_card(tmp_path / "client.yaml", _card_data(tmp_path / "secrets"))

    assert load_client_card(path) == _BASE_REGISTRIES_EXPECTED(tmp_path / "secrets")
    submission = load_client_submission(path)
    assert submission.capabilities == {}
    assert submission.connectors == {}


def test_regression_web_hosts_card_loads_with_the_same_result_and_no_capabilities(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["web_connector"] = {"hosts": ["*.public.example"]}
    path = _write_card(tmp_path / "client.yaml", data)

    assert load_client_card(path) == _BASE_REGISTRIES_EXPECTED(tmp_path / "secrets")
    submission = load_client_submission(path)
    assert submission.capabilities == {}
    assert submission.connectors == {"web_connector": {"hosts": ["*.public.example"]}}


def test_regression_web_exclude_hosts_card_loads_with_the_same_result_and_no_capabilities(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["web_connector"] = {"exclude_hosts": ["video.public.example"]}
    path = _write_card(tmp_path / "client.yaml", data)

    assert load_client_card(path) == _BASE_REGISTRIES_EXPECTED(tmp_path / "secrets")
    submission = load_client_submission(path)
    assert submission.capabilities == {}
    assert submission.connectors == {"web_connector": {"exclude_hosts": ["video.public.example"]}}


def test_a_builtin_capability_only_entry_gives_the_web_connector_capabilities(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["connectors"] = [{"type": "web", "capabilities": [
        {"operation": "read", "types": ["pdf"], "provider": {"mcp": "example-reader", "tool": "convert"}},
    ]}]
    path = _write_card(tmp_path / "client.yaml", data)

    submission = load_client_submission(path)
    assert set(submission.capabilities) == {"web"}
    assert submission.capabilities["web"][0].operation == "read"
    assert submission.capabilities["web"][0].provider == {"mcp": "example-reader", "tool": "convert"}
    # The built-in entry is removed from the fragment, so no declaration or fetcher lookup ever sees it.
    assert submission.connectors == {}
    assert "web" in submission.submitted
    assert load_client_card(path) == _BASE_REGISTRIES_EXPECTED(tmp_path / "secrets")


def test_a_declared_connector_with_fetcher_and_capabilities_is_carried_in_the_submission(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["connectors"] = [{
        "type": "examplestore",
        "schemes": ["examplestore"],
        "fetcher": "fetchers/examplestore.py:fetch",
        "capabilities": [
            {"operation": "edit", "types": ["docx"], "provider": {"skill": "example-docx"}, "notes": "see the add-on"},
            {"operation": "observe", "types": ["pdf"], "provider": {"cli": "example-tool"}},
        ],
    }]
    path = _write_card(tmp_path / "card" / "client.yaml", data)

    submission = load_client_submission(path)
    assert [c.operation for c in submission.capabilities["examplestore"]] == ["edit", "observe"]
    assert submission.capabilities["examplestore"][0].notes == "see the add-on"
    assert submission.connectors["connectors"][0]["type"] == "examplestore"
    assert submission.submitted["examplestore"] == frozenset(
        {"examplestore", "examplestore+http", "examplestore+https", "examplestore+file"}
    )
    assert load_client_card(path) == _BASE_REGISTRIES_EXPECTED(tmp_path / "secrets")


def test_a_builtin_capability_entry_naming_a_native_type_is_refused_at_load(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["connectors"] = [{"type": "filesystem", "capabilities": [
        {"operation": "edit", "types": ["md"], "provider": {"cli": "example-tool"}},
    ]}]
    path = _write_card(tmp_path / "client.yaml", data)

    with pytest.raises(ClientCardError, match="native tools already enable edit on it"):
        load_client_submission(path)


def test_a_capabilities_key_on_a_registry_connector_is_still_refused_by_the_registry_loader(tmp_path):
    # The registry configuration (ragnart.yaml) refuses the key: capabilities are client-card only (D93).
    from ragnart.connector_decl import DeclarationError, declared_connectors

    with pytest.raises(DeclarationError, match="unknown key"):
        declared_connectors({"connectors": [{
            "type": "examplestore", "schemes": ["examplestore"], "fetcher": "/abs/f.py:fetch",
            "capabilities": [{"operation": "edit", "types": ["docx"], "provider": {"cli": "x"}}],
        }]})


def test_a_capability_only_entry_for_a_non_builtin_type_loads_and_is_never_a_declared_connector(tmp_path):
    # G1: the configuration declares the connector; the card gives only what this host can do with it.
    data = _card_data(tmp_path / "secrets")
    data["connectors"] = [{"type": "examplestore", "capabilities": [
        {"operation": "read", "types": ["pdf"], "provider": {"mcp": "example-reader"}},
    ]}]
    path = _write_card(tmp_path / "client.yaml", data)

    submission = load_client_submission(path)
    assert set(submission.capabilities) == {"examplestore"}
    assert submission.capabilities["examplestore"][0].provider == {"mcp": "example-reader"}
    assert submission.connectors == {}
    assert "examplestore" not in submission.submitted
    assert load_client_card(path) == _BASE_REGISTRIES_EXPECTED(tmp_path / "secrets")


def test_a_capability_only_entry_beside_a_full_entry_of_another_type_is_kept_in_the_fragment(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["connectors"] = [
        {"type": "examplestore", "capabilities": [{"operation": "read", "types": ["pdf"], "provider": {"cli": "x-read"}}]},
        {"type": "otherstore", "schemes": ["otherstore"], "fetcher": "fetchers/o.py:fetch"},
    ]
    path = _write_card(tmp_path / "card" / "client.yaml", data)

    submission = load_client_submission(path)
    assert [entry["type"] for entry in submission.connectors["connectors"]] == ["otherstore"]
    assert submission.submitted["otherstore"] == frozenset(
        {"otherstore", "otherstore+http", "otherstore+https", "otherstore+file"}
    )
    assert "examplestore" not in submission.submitted


def test_a_duplicate_capability_only_entry_is_refused_at_load(tmp_path):
    data = _card_data(tmp_path / "secrets")
    entry = {"type": "examplestore", "capabilities": [{"operation": "read", "types": ["pdf"], "provider": {"cli": "x"}}]}
    data["connectors"] = [dict(entry), dict(entry)]
    path = _write_card(tmp_path / "client.yaml", data)

    with pytest.raises(ClientCardError, match="'examplestore' is declared twice as capability-only"):
        load_client_submission(path)


def test_a_full_entry_and_a_capability_only_entry_for_one_type_are_refused_at_load(tmp_path):
    data = _card_data(tmp_path / "secrets")
    data["connectors"] = [
        {"type": "examplestore", "schemes": ["examplestore"], "fetcher": "fetchers/e.py:fetch"},
        {"type": "examplestore", "capabilities": [{"operation": "read", "types": ["pdf"], "provider": {"cli": "x"}}]},
    ]
    path = _write_card(tmp_path / "client.yaml", data)

    with pytest.raises(ClientCardError, match="put its capabilities on that full entry"):
        load_client_submission(path)
