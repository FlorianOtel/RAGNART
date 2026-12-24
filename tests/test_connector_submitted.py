"""
Tests for the submitted-connector helpers of ragnart/connector_decl.py: the schemes each submitted connector owns, and
which one owns a key. The configuration is a plain mapping here, so no file is read and no fetcher is imported.
"""

from __future__ import annotations

import pytest

from ragnart.catalogue import is_submitted_connector
from ragnart.connector_decl import (
    DeclarationError,
    declared_connectors,
    submitted_connector_for_key,
    submitted_connectors,
)


def _cfg(*entries) -> dict:
    return {"connectors": list(entries)}


SCHEMES_AND_HOSTS = {"type": "examplestore", "schemes": ["examplestore"], "hosts": ["*.example.test"],
                     "fetcher": "fetchers/examplestore.py:fetch"}
HOSTS_ONLY = {"type": "examplehosts", "hosts": ["*.example.org"], "fetcher": "fetchers/examplehosts.py:fetch"}


def test_submitted_connectors_map_the_web_connector_and_each_declared_one_to_its_schemes():
    """
    The web connector owns http and https; a declared connector owns its listed schemes and its derived composites
    (D102); a hosts-only connector owns its derived composites alone.
    """
    submitted = submitted_connectors(_cfg(SCHEMES_AND_HOSTS, HOSTS_ONLY))

    assert submitted == {
        "web": frozenset({"http", "https"}),
        "examplestore": frozenset({"examplestore", "examplestore+http", "examplestore+https", "examplestore+file"}),
        "examplehosts": frozenset({"examplehosts+http", "examplehosts+https", "examplehosts+file"}),
    }


def test_a_configuration_with_no_declaration_has_only_the_web_connector():
    assert submitted_connectors({}) == {"web": frozenset({"http", "https"})}


@pytest.mark.parametrize(("key", "owner"), [
    ("examplestore://collection-a/item-1", "examplestore"),
    ("https://www.example.test/docs/guide", "web"),
    ("http://www.example.test/", "web"),
])
def test_a_key_is_owned_by_the_connector_of_its_scheme(key, owner):
    assert submitted_connector_for_key(key, submitted_connectors(_cfg(SCHEMES_AND_HOSTS))) == owner


@pytest.mark.parametrize("key", [
    "examplestore://",                 # no rest after '://'
    "examplestore:/collection-a/item-1",
    "examplestore:collection-a/item-1",
    "/srv/nas/owner-a/notes.md",       # an absolute path has no scheme
    "ragnart://proj-1/notes.md",       # a managed file is not a submitted scheme
    "EXAMPLESTORE://collection-a/item-1",  # a scheme is compared exactly, as declared (lowercase)
    "ftp://host/file",                 # no connector owns it
])
def test_a_key_no_submitted_connector_owns_has_no_owner(key):
    assert submitted_connector_for_key(key, submitted_connectors(_cfg(SCHEMES_AND_HOSTS))) is None


@pytest.mark.parametrize("scheme", ["ragnart", "claude-session", "opencode", "http", "https"])
def test_a_declared_connector_may_not_claim_a_key_namespace_of_the_registry(scheme, tmp_path):
    """The registry's own key namespaces, and the web connector's schemes, belong to no declared connector."""
    entry = {"type": "examplestore", "schemes": [scheme], "fetcher": "fetchers/examplestore.py:fetch"}

    with pytest.raises(DeclarationError, match="scheme"):
        declared_connectors(_cfg(entry), base_dir=tmp_path)


def test_is_submitted_connector_names_the_web_and_declared_connectors_only():
    """Crawled connectors are not submitted. Every other name is submitted; no name is not."""
    assert is_submitted_connector("web") is True
    assert is_submitted_connector("examplestore") is True
    for crawled in ("filesystem", "claude_code", "opencode"):
        assert is_submitted_connector(crawled) is False
    assert is_submitted_connector(None) is False
    assert is_submitted_connector("") is False
