"""
The launchd templates under example/registrar/ must parse and must hold placeholders only.

ragnart-example.plist is the KeepAlive service shape and ragnart-example-timer.plist is the scheduled
ingestion shape; both replace systemd units on macOS. They are loaded with plistlib (the same parser
launchd's property lists use) and checked for the keys launchd needs, for no all-interfaces bind address,
and for no value that looks like a real address or contact detail.
"""

import plistlib
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EXAMPLE_REGISTRAR = REPO_ROOT / "example" / "registrar"
PLISTS = [
    EXAMPLE_REGISTRAR / "ragnart-example.plist",
    EXAMPLE_REGISTRAR / "ragnart-example-timer.plist",
]

REQUIRED_KEYS = ("Label", "ProgramArguments", "EnvironmentVariables")
IPV4_SHAPED = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
LOOPBACK_ADDRESS = "127.0.0.1"


def load(path: Path) -> dict:
    with path.open("rb") as handle:
        return plistlib.load(handle)


def string_values(node):
    """Every string inside a loaded property list, at any depth, keys included."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from string_values(value)
    elif isinstance(node, (list, tuple)):
        for item in node:
            yield from string_values(item)


def test_each_template_parses_and_has_the_required_keys():
    for path in PLISTS:
        data = load(path)
        assert isinstance(data, dict), f"{path.name}: top level is not a dict"
        for key in REQUIRED_KEYS:
            assert key in data, f"{path.name}: missing required key {key}"
        assert data["ProgramArguments"], f"{path.name}: ProgramArguments is empty"
        assert "RAGNART_CONFIG" in data["EnvironmentVariables"], f"{path.name}: RAGNART_CONFIG not set"
        assert "RAGNART_PYTHON" in data["EnvironmentVariables"], f"{path.name}: RAGNART_PYTHON not set"


def test_service_template_binds_loopback_and_is_kept_alive():
    data = load(EXAMPLE_REGISTRAR / "ragnart-example.plist")
    args = data["ProgramArguments"]
    assert "--host" in args
    assert args[args.index("--host") + 1] == "127.0.0.1"
    assert data.get("KeepAlive") is True


def test_timer_template_has_a_schedule_and_no_keep_alive():
    data = load(EXAMPLE_REGISTRAR / "ragnart-example-timer.plist")
    assert "StartCalendarInterval" in data or "StartInterval" in data
    assert "KeepAlive" not in data


def test_no_all_interfaces_address_in_any_template():
    for path in PLISTS:
        for value in string_values(load(path)):
            assert "0.0.0.0" not in value, f"{path.name}: all-interfaces address in {value!r}"


def test_no_real_address_or_contact_detail_in_any_template():
    for path in PLISTS:
        for value in string_values(load(path)):
            # The loopback address is the one address a template may hold; every other address-shaped value is refused.
            assert value == LOOPBACK_ADDRESS or not IPV4_SHAPED.search(value), \
                f"{path.name}: address-shaped value {value!r}"
            assert "@" not in value, f"{path.name}: email-shaped value {value!r}"
            assert "/Users/" not in value, f"{path.name}: macOS home path in {value!r}"
