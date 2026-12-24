"""
Tests for config.external_origin_schemes() (D74): the schemes `add --origin` accepts are the legacy external_origins
list united with the schemes of the declared connectors (ragnart/connector_decl.py). The built-in web connector adds
no scheme, so the http and https acceptance of notebook add stays unchanged.
"""

from __future__ import annotations

import pytest

from ragnart.config import ConfigError, external_origin_schemes


def _derived(index: int) -> set[str]:
    """The composite schemes the declared connector fake-store-<index> owns from its type (D102)."""
    return {f"fake-store-{index}+http", f"fake-store-{index}+https", f"fake-store-{index}+file"}


def _declared(*schemes_and_hosts: tuple) -> dict:
    connectors = []
    for index, (schemes, hosts) in enumerate(schemes_and_hosts):
        entry = {"type": f"fake-store-{index}", "fetcher": "/abs/fake.py:fetch"}
        if schemes is not None:
            entry["schemes"] = schemes
        if hosts is not None:
            entry["hosts"] = hosts
        connectors.append(entry)
    return {"connectors": connectors}


def test_legacy_list_alone_is_as_before():
    config = {"external_origins": {"schemes": ["mail", "chat"]}}
    assert external_origin_schemes(config) == frozenset({"mail", "chat"})


def test_no_scheme_declared_accepts_none():
    assert external_origin_schemes({}) == frozenset()
    assert external_origin_schemes({"external_origins": {"schemes": []}}) == frozenset()


def test_declared_schemes_alone_are_accepted():
    config = _declared((["fakestore"], None))
    assert external_origin_schemes(config) == frozenset({"fakestore"} | _derived(0))


def test_the_legacy_list_and_the_declared_schemes_are_united():
    config = {
        "external_origins": {"schemes": ["mail"]},
        **_declared((["fakestore", "FakeAlt"], None), (["other"], ["*.other.test"])),
    }
    expected = {"mail", "fakestore", "fakealt", "other"} | _derived(0) | _derived(1)
    assert external_origin_schemes(config) == frozenset(expected)


def test_a_host_only_connector_adds_its_derived_composites_and_no_listed_scheme():
    assert external_origin_schemes(_declared((None, ["*.fake.test"]))) == frozenset(_derived(0))


def test_the_built_in_web_connector_adds_no_scheme():
    config = {"connectors": [{"type": "fake-store", "hosts": ["*.fake.test"], "fetcher": "/abs/fake.py:fetch"}]}
    assert "https" not in external_origin_schemes(config)
    assert "http" not in external_origin_schemes(config)


def test_a_relative_fetcher_path_does_not_stop_the_scheme_read():
    # The configuration is read as it is in the file, so its fetcher path may still be relative here.
    config = {"connectors": [{"type": "fake-store", "schemes": ["fakestore"], "fetcher": "fetchers/fake.py:fetch"}]}
    assert external_origin_schemes(config) == frozenset(
        {"fakestore", "fake-store+http", "fake-store+https", "fake-store+file"}
    )


def test_a_malformed_declaration_is_a_config_error():
    with pytest.raises(ConfigError, match="'connectors' entry 1"):
        external_origin_schemes({"connectors": [{"type": "filesystem", "schemes": ["x"], "fetcher": "/a.py:fetch"}]})


def test_a_malformed_legacy_block_is_still_a_config_error():
    with pytest.raises(ConfigError):
        external_origin_schemes({"external_origins": {"schemes": ["1chat"]}})
