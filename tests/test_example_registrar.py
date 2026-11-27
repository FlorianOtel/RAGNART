"""
The registrar template under example/registrar/ must stay in step with the loader.

ragnart.yaml.example is the template an operator copies into a private instance repository. It must pass
load_config() with the loader's current required keys, so a copy with its placeholders filled in is never
refused for a key the template forgot. The unit template must set both variables every unit must set:
RAGNART_CONFIG (which configuration to read) and RAGNART_PYTHON (which venv the scripts run in).
"""

from pathlib import Path

from ragnart.config import load_config

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_REGISTRAR = REPO_ROOT / "example" / "registrar"


def test_registrar_template_loads_with_the_current_required_keys():
    # load_config() raises ConfigError naming the key when a required one is missing or empty.
    config = load_config(str(EXAMPLE_REGISTRAR / "ragnart.yaml.example"))

    # The placeholder name stays a placeholder: nothing in the template is a real deployment value.
    assert config["registrar"]["name"] == "YOUR_REGISTRAR_NAME"
    # The sources catalogue holds at least one entry, as the loader requires.
    assert config["sources"]


def test_unit_template_sets_both_required_environment_variables():
    unit_text = (EXAMPLE_REGISTRAR / "ragnart-example.service").read_text(encoding="utf-8")

    # Each variable appears as its own Environment= line, so systemd sets it for the unit and its children.
    assert "Environment=RAGNART_CONFIG=" in unit_text
    assert "Environment=RAGNART_PYTHON=" in unit_text
