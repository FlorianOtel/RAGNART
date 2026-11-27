"""
Tests for the endpoint configuration key registrar_url (v0.4b, session S1).

The key was called hub_url before the v0.4b rename. The public template example/source/endpoint.yaml.example
already uses registrar_url, and the parser must accept it. The old key must be refused, naming its replacement.
"""

from pathlib import Path

import pytest

from ragnart.endpoint import ConfigError, load_config

# The public endpoint template. Its values are placeholders, so loading it needs no real host or secret file.
EXAMPLE_PATH = Path(__file__).resolve().parent.parent / "example" / "source" / "endpoint.yaml.example"


def test_example_endpoint_config_is_accepted():
    # The parser reads the template as it ships: registrar_url is a known key and every placeholder is valid.
    config = load_config(str(EXAMPLE_PATH))

    assert config.registrar_url == "http://YOUR_HOST:8101"
    assert [source.id for source in config.sources] == ["YOUR-SOURCE-ID"]


def test_old_hub_url_key_is_refused_naming_registrar_url(tmp_path):
    # The template with the pre-rename key in place of registrar_url: refused by name, not as an unknown key.
    text = EXAMPLE_PATH.read_text(encoding="utf-8").replace("registrar_url:", "hub_url:")
    path = tmp_path / "endpoint.yaml"
    path.write_text(text, encoding="utf-8")

    with pytest.raises(ConfigError, match="'hub_url' was renamed to 'registrar_url'"):
        load_config(str(path))
