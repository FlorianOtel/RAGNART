"""
Tests for the endpoint configuration key registry_url (v0.4b, session S1; renamed from registrar_url in v0.4b pass 2).

The key was called hub_url before the v0.4b rename, then registrar_url before the registry rename. The public
template example/source/endpoint.yaml.example already uses registry_url, and the parser must accept it. Each old
key must be refused, naming its replacement and the file.
"""

from pathlib import Path

import pytest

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
