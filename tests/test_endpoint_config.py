"""
Tests for the endpoint configuration key registry_url (v0.4b, session S1; renamed from registrar_url in v0.4b pass 2).

The key was called hub_url before the v0.4b rename, then registrar_url before the registry rename. The public
template example/source/endpoint.yaml.example already uses registry_url, and the parser must accept it. Each old
key must be refused, naming its replacement and the file.
"""

from pathlib import Path

import pytest

import ragnart.endpoint as endpoint
from ragnart.endpoint import ConfigError, load_config

# The public endpoint template. Its values are placeholders, so loading it needs no real host or secret file.
EXAMPLE_PATH = Path(__file__).resolve().parent.parent / "example" / "source" / "endpoint.yaml.example"


def _write_template(tmp_path, old_key: str, new_key: str) -> str:
    """The template with its top-level registry_url key replaced by an old key name; returns the file path."""
    text = EXAMPLE_PATH.read_text(encoding="utf-8").replace(f"{new_key}:", f"{old_key}:")
    path = tmp_path / "endpoint.yaml"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_example_endpoint_config_is_accepted():
    # The parser reads the template as it ships: registry_url is a known key and every placeholder is valid.
    config = load_config(str(EXAMPLE_PATH))

    assert config.registry_url == "http://YOUR_HOST:8101"
    assert [source.id for source in config.sources] == ["YOUR-SOURCE-ID"]


def test_old_hub_url_key_is_refused_naming_registry_url(tmp_path):
    # The template with the pre-rename key in place of registry_url: refused by name, not as an unknown key.
    path = _write_template(tmp_path, "hub_url", "registry_url")

    with pytest.raises(ConfigError, match="'hub_url' was renamed to 'registry_url'") as info:
        load_config(path)
    assert path in str(info.value)


def test_old_registry_url_key_is_refused_naming_registry_url(tmp_path):
    # The template with the key that was registrar_url before the registry rename: refused by name, with the file.
    path = _write_template(tmp_path, "registrar_url", "registry_url")

    with pytest.raises(ConfigError, match="'registrar_url' was renamed to 'registry_url'") as info:
        load_config(path)
    assert path in str(info.value)


# ---------------------------------------------------------------------------
# deny_real_paths: the endpoint's denied real paths (default: none)
# ---------------------------------------------------------------------------

def _minimal_config(tmp_path, **extra) -> str:
    import yaml as _yaml

    cfg = {
        "registry_url": "http://127.0.0.1:9",
        "state_db": str(tmp_path / "endpoint.db"),
        "sources": [{"id": "src-a", "connector": "filesystem", "root": str(tmp_path), "secret_file": str(tmp_path / "s")}],
        **extra,
    }
    path = tmp_path / "endpoint.yaml"
    path.write_text(_yaml.safe_dump(cfg), encoding="utf-8")
    return str(path)


def test_deny_real_paths_defaults_to_none(tmp_path):
    config = endpoint.load_config(_minimal_config(tmp_path))
    assert config.sources[0].deny_real_paths == ()


def test_no_deny_real_paths_is_logged(tmp_path, caplog):
    with caplog.at_level("INFO", logger="ragnart.endpoint"):
        endpoint.load_config(_minimal_config(tmp_path))
    assert "no real path is denied" in caplog.text


def test_a_deny_real_paths_list_is_not_logged_as_empty(tmp_path, caplog):
    with caplog.at_level("INFO", logger="ragnart.endpoint"):
        endpoint.load_config(_minimal_config(tmp_path, deny_real_paths=["/srv/nas"]))
    assert "no real path is denied" not in caplog.text


def test_deny_real_paths_applies_to_every_source_normalised(tmp_path):
    config = endpoint.load_config(_minimal_config(tmp_path, deny_real_paths=["/Volumes/", "/srv/nas"]))
    assert config.sources[0].deny_real_paths == ("/Volumes", "/srv/nas")


@pytest.mark.parametrize("value", [["relative/dir"], "/Volumes", [""], [3]])
def test_deny_real_paths_refuses_a_bad_value(tmp_path, value):
    with pytest.raises(endpoint.ConfigError, match="deny_real_paths"):
        endpoint.load_config(_minimal_config(tmp_path, deny_real_paths=value))


def test_the_template_denies_the_mounted_volumes_folder():
    """The source template sets deny_real_paths to /Volumes, where a NAS is mounted on a macOS client."""
    config = endpoint.load_config(str(Path(__file__).resolve().parent.parent / "example" / "source" / "endpoint.yaml.example"))
    assert all(source.deny_real_paths == ("/Volumes",) for source in config.sources)
