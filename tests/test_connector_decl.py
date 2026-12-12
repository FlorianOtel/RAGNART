"""
Tests for ragnart/connector_decl.py: the top-level `connectors` declaration of a registry configuration, its validation,
the refusal of the retired rag.url_fetchers key, and how the loaded configuration feeds the catalogue.

The declaration is read as data: no fetcher is imported, and no configuration other than the temporary files below is
read.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from ragnart.catalogue import CatalogueError, validate_catalogue
from ragnart.config import ConfigError, load_config
from ragnart.connector_decl import (
    DeclaredConnector,
    DeclarationError,
    declared_connector_types,
    declared_connectors,
    declared_schemes,
    web_excluded_hosts,
    web_hosts,
)


def _entry(**overrides) -> dict:
    entry = {"type": "fake-store", "schemes": ["fakestore"], "hosts": ["*.fake.test"], "fetcher": "/abs/fake.py:fetch"}
    entry.update(overrides)
    return {key: value for key, value in entry.items() if value is not None}


def _cfg(*entries) -> dict:
    return {"connectors": list(entries)}


# ---------------------------------------------------------------------------
# The shape of one declared connector
# ---------------------------------------------------------------------------

def test_no_connectors_key_declares_nothing():
    assert declared_connectors({}) == []
    assert declared_connectors({"connectors": None}) == []
    assert declared_connectors({"connectors": []}) == []


def test_an_entry_is_read_with_its_schemes_and_hosts_lowercased(tmp_path):
    cfg = _cfg(_entry(schemes=["FakeStore"], hosts=["*.Fake.TEST"], fetcher="/abs/fake.py:fetch"))
    assert declared_connectors(cfg, base_dir=tmp_path) == [
        DeclaredConnector(type="fake-store", schemes=("fakestore",), hosts=("*.fake.test",), spec="/abs/fake.py:fetch"),
    ]


def test_a_relative_fetcher_path_resolves_against_the_configuration_folder(tmp_path):
    cfg = _cfg(_entry(fetcher="fetchers/fake.py:fetch"))
    (connector,) = declared_connectors(cfg, base_dir=tmp_path)
    assert connector.spec == f"{tmp_path}/fetchers/fake.py:fetch"


def test_a_module_fetcher_keeps_its_module_name():
    (connector,) = declared_connectors(_cfg(_entry(fetcher="pkg.module:fetch")))
    assert connector.spec == "pkg.module:fetch"


def test_entries_keep_the_order_of_the_file(tmp_path):
    cfg = _cfg(
        _entry(type="first-store", schemes=["first"], hosts=None),
        _entry(type="second-store", schemes=None, hosts=["*.second.test"]),
    )
    assert [connector.type for connector in declared_connectors(cfg, base_dir=tmp_path)] == ["first-store", "second-store"]


def test_a_scheme_only_or_host_only_entry_is_valid():
    scheme_only = declared_connectors(_cfg(_entry(hosts=None)))[0]
    host_only = declared_connectors(_cfg(_entry(schemes=None)))[0]
    assert scheme_only.schemes == ("fakestore",) and scheme_only.hosts == ()
    assert host_only.schemes == () and host_only.hosts == ("*.fake.test",)


def test_the_fetcher_is_not_imported_when_the_configuration_is_read(tmp_path):
    # A missing file and a missing module are fine here: the fetcher is loaded only when it is first needed.
    cfg = _cfg(_entry(fetcher=f"{tmp_path}/nowhere.py:fetch"), _entry(type="other-store", schemes=["other"], fetcher="no.such.module:fetch"))
    assert len(declared_connectors(cfg)) == 2


@pytest.mark.parametrize("entry, message", [
    ("not-a-mapping", "must be a mapping"),
    ({"schemes": ["x"], "fetcher": "/a.py:fetch"}, "missing key(s) ['type']"),
    ({"type": "x-store", "schemes": ["x"]}, "missing key(s) ['fetcher']"),
    ({"type": "x-store", "schemes": ["x"], "fetcher": "/a.py:fetch", "extra": 1}, "unknown key(s) ['extra']"),
    ({"type": "x-store", "fetcher": "/a.py:fetch"}, "needs schemes, hosts, or both"),
    ({"type": "x-store", "schemes": "x", "fetcher": "/a.py:fetch"}, "schemes must be a list"),
    ({"type": "x-store", "schemes": ["1x"], "fetcher": "/a.py:fetch"}, "is not a URI scheme"),
    ({"type": "x-store", "schemes": ["x", "X"], "fetcher": "/a.py:fetch"}, "listed twice"),
    ({"type": "x-store", "hosts": [], "fetcher": "/a.py:fetch"}, "needs schemes, hosts, or both"),
    ({"type": "x-store", "hosts": "*.test", "fetcher": "/a.py:fetch"}, "hosts must be a list"),
    ({"type": "x-store", "hosts": ["*.test"], "fetcher": "no-colon"}, "must be '<file.py>:<callable>'"),
    ({"type": "x-store", "hosts": ["*.test"], "fetcher": "/a.py:not an id"}, "must be '<file.py>:<callable>'"),
    ({"type": "x-store", "hosts": ["*.test"], "fetcher": 3}, "fetcher must be"),
])
def test_a_malformed_entry_is_refused_and_named(entry, message):
    with pytest.raises(DeclarationError, match=re.escape(message)):
        declared_connectors({"connectors": [entry]}, base_dir=Path("/cfg"))


def test_a_connectors_value_that_is_not_a_list_is_refused():
    with pytest.raises(DeclarationError, match="must be a list"):
        declared_connectors({"connectors": {"type": "x-store"}})


# ---------------------------------------------------------------------------
# Type names
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["filesystem", "claude_code", "opencode", "web"])
def test_a_built_in_connector_name_is_refused(name):
    with pytest.raises(DeclarationError, match="is the name of a built-in connector"):
        declared_connectors(_cfg(_entry(type=name)))


@pytest.mark.parametrize("name", ["Upper", "1store", "has space", "", "dotted.name"])
def test_a_type_name_must_be_lowercase_letters_digits_dash_or_underscore(name):
    with pytest.raises(DeclarationError, match="must be lowercase letters"):
        declared_connectors(_cfg(_entry(type=name)))


def test_a_type_declared_twice_is_refused():
    with pytest.raises(DeclarationError, match="declared twice"):
        declared_connectors(_cfg(_entry(), _entry(schemes=["other"])))


def test_a_scheme_owned_by_two_connectors_is_refused():
    with pytest.raises(DeclarationError, match="already owned by connector 'fake-store'"):
        declared_connectors(_cfg(_entry(), _entry(type="other-store", schemes=["fakestore"])))


@pytest.mark.parametrize("scheme", ["http", "https", "HTTPS"])
def test_the_web_schemes_belong_to_the_built_in_connector(scheme):
    with pytest.raises(DeclarationError, match="belongs to the built-in web connector"):
        declared_connectors(_cfg(_entry(schemes=[scheme])))


# ---------------------------------------------------------------------------
# The retired key and relative paths
# ---------------------------------------------------------------------------

def test_a_configuration_with_rag_url_fetchers_is_refused_naming_connectors():
    cfg = {"rag": {"url_fetchers": [{"hosts": ["*.test"], "fetcher": "/a.py:fetch"}]}}
    with pytest.raises(DeclarationError, match="'connectors'"):
        declared_connectors(cfg)


def test_a_relative_fetcher_without_a_configuration_folder_is_refused():
    with pytest.raises(DeclarationError, match="needs the configuration's folder"):
        declared_connectors(_cfg(_entry(fetcher="fetchers/fake.py:fetch")))


def test_the_types_and_schemes_are_read_without_resolving_a_relative_path():
    cfg = _cfg(_entry(fetcher="fetchers/fake.py:fetch"))
    assert declared_connector_types(cfg) == frozenset({"fake-store"})
    assert declared_schemes(cfg) == frozenset({"fakestore"})


def test_declared_schemes_is_the_union_over_the_entries():
    cfg = _cfg(_entry(schemes=["alpha", "beta"]), _entry(type="gamma-store", schemes=["gamma"], hosts=None))
    assert declared_schemes(cfg) == frozenset({"alpha", "beta", "gamma"})
    assert declared_schemes({}) == frozenset()


# ---------------------------------------------------------------------------
# The loaded configuration and the catalogue
# ---------------------------------------------------------------------------

def _complete_config(**extra) -> dict:
    data = {
        "registry": {"name": "example"},
        "db_base_path": "/data/example-databases",
        "rag": {
            "qdrant_url": "http://qdrant.example.invalid:6333",
            "qdrant_collection": "documents",
            "embedding_model": "bge-m3",
            "ollama_url": "http://models.example.invalid:11434/api/embeddings",
            "ingest_lock": "/data/example-databases/rag-ingest.lock",
            "rerank": {"server_url": "http://models.example.invalid:8000/v1/rerank"},
            "nas_ingest": {
                "lock": "/data/example-databases/rag-nas-ingest.lock",
                "registry_url": "http://registry.example.invalid:8101",
            },
        },
        "auth": {"mode": "shared-secret"},
        "image_description": {"server_url": "http://models.example.invalid:11434/v1/chat/completions"},
        "sources": {
            "example-source": {"connector": "filesystem", "projects": False, "owner_binding": "example owner text"},
        },
    }
    data.update(extra)
    return data


def _write(tmp_path: Path, data: dict) -> str:
    path = tmp_path / "ragnart.yaml"
    path.write_text(yaml.safe_dump(data))
    return str(path)


def test_a_declared_connector_loads_and_a_catalogue_source_may_not_name_it(tmp_path):
    """The declaration loads. Its sources are submitted, so a 'sources' entry naming the declared type is refused."""
    data = _complete_config(connectors=[_entry(fetcher="fetchers/fake.py:fetch")])
    data["sources"] = {"fake-source": {"connector": "fake-store", "projects": False, "owner_binding": "example owner"}}
    with pytest.raises(ConfigError, match="registered in the store as an endpoint source"):
        load_config(_write(tmp_path, data))


def test_a_source_of_an_undeclared_type_is_refused_at_load(tmp_path):
    data = _complete_config()
    data["sources"] = {"fake-source": {"connector": "fake-store", "projects": False, "owner_binding": "example owner"}}
    with pytest.raises(ConfigError, match="connector 'fake-store' must be one of"):
        load_config(_write(tmp_path, data))


def test_a_configuration_with_rag_url_fetchers_is_refused_at_load(tmp_path):
    data = _complete_config()
    data["rag"]["url_fetchers"] = [{"hosts": ["*.test"], "fetcher": "/a.py:fetch"}]
    with pytest.raises(ConfigError, match="'connectors'"):
        load_config(_write(tmp_path, data))


def test_a_malformed_declaration_is_refused_at_load_naming_the_entry(tmp_path):
    data = _complete_config(connectors=[_entry(type="filesystem")])
    with pytest.raises(ConfigError, match="'connectors' entry 1"):
        load_config(_write(tmp_path, data))


def test_a_nonexistent_fetcher_file_does_not_stop_the_load(tmp_path):
    data = _complete_config(connectors=[_entry(fetcher=f"{tmp_path}/nowhere.py:fetch")])
    assert load_config(_write(tmp_path, data))["connectors"]


def test_the_web_connector_claims_every_host_when_its_key_is_absent():
    assert web_hosts({}) == ("*",)
    assert web_hosts({"connectors": []}) == ("*",)


def test_the_web_connector_hosts_are_read_lowercased_and_an_empty_list_claims_none():
    assert web_hosts({"web_connector": {"hosts": ["*.Public.Example", "docs.example.test"]}}) == (
        "*.public.example", "docs.example.test",
    )
    assert web_hosts({"web_connector": {"hosts": []}}) == ()


@pytest.mark.parametrize("block", [
    "*.example.test",
    ["*.example.test"],
    {"hosts": "*.example.test"},
    {"hosts": ["*.example.test", ""]},
    {"hosts": [3]},
    {"hosts": None},
    {},
    {"hosts": ["*.example.test"], "schemes": ["https"]},
])
def test_a_malformed_web_connector_block_is_refused(block):
    with pytest.raises(DeclarationError, match="'web_connector'"):
        web_hosts({"web_connector": block})


def test_a_malformed_web_connector_block_is_refused_at_load(tmp_path):
    data = _complete_config(web_connector={"hosts": "*.example.test"})
    with pytest.raises(ConfigError, match="'web_connector'"):
        load_config(_write(tmp_path, data))


def test_the_web_connector_excludes_no_host_when_the_key_is_absent_or_has_no_exclude_list():
    assert web_excluded_hosts({}) == ()
    assert web_excluded_hosts({"web_connector": {"hosts": ["*.example.test"]}}) == ()
    assert web_excluded_hosts({"web_connector": {"exclude_hosts": []}}) == ()


def test_the_excluded_hosts_are_read_lowercased():
    cfg = {"web_connector": {"exclude_hosts": ["Video.Example.Test", "*.Social.Example.Test"]}}
    assert web_excluded_hosts(cfg) == ("video.example.test", "*.social.example.test")


def test_web_hosts_claims_every_host_when_only_exclude_hosts_is_given():
    assert web_hosts({"web_connector": {"exclude_hosts": ["video.example.test"]}}) == ("*",)


def test_excluded_hosts_are_read_alongside_the_hosts_list():
    cfg = {"web_connector": {"hosts": ["*.example.test"], "exclude_hosts": ["video.example.test"]}}
    assert web_hosts(cfg) == ("*.example.test",)
    assert web_excluded_hosts(cfg) == ("video.example.test",)


@pytest.mark.parametrize("block", [
    {"exclude_hosts": "video.example.test"},
    {"exclude_hosts": ["video.example.test", ""]},
    {"exclude_hosts": ["  "]},
    {"exclude_hosts": [3]},
    {"exclude_hosts": None},
    {"hosts": ["*.example.test"], "exclude_hosts": "video.example.test"},
])
def test_a_malformed_exclude_hosts_list_is_refused(block):
    with pytest.raises(DeclarationError, match="'web_connector'"):
        web_excluded_hosts({"web_connector": block})


def test_a_malformed_exclude_hosts_list_is_refused_at_load(tmp_path):
    data = _complete_config(web_connector={"exclude_hosts": "video.example.test"})
    with pytest.raises(ConfigError, match="exclude_hosts"):
        load_config(_write(tmp_path, data))


def test_a_web_connector_block_with_no_hosts_loads(tmp_path):
    data = _complete_config(web_connector={"hosts": []})
    assert load_config(_write(tmp_path, data))["web_connector"] == {"hosts": []}


def test_the_catalogue_refuses_a_declared_type_as_a_source_connector_and_names_the_store():
    """A declared connector is a submitted connector: its source is an endpoint source in the store, never in 'sources'."""
    entry = {"connector": "fake-store", "projects": False, "owner_binding": "example owner"}
    with pytest.raises(CatalogueError, match="registered in the store as an endpoint source"):
        validate_catalogue({"fake-source": entry})


def test_projects_true_is_still_filesystem_only_for_a_declared_type():
    entry = {"connector": "fake-store", "projects": True, "owner_binding": "example owner"}
    with pytest.raises(CatalogueError, match="projects: true needs connector 'filesystem'"):
        validate_catalogue({"fake-source": entry})


def test_importing_the_declaration_loads_no_fetcher_or_ingestion_code():
    # The declaration is read by the configuration loader, so it must stay light. A fresh interpreter, so that modules
    # imported by other tests cannot hide a leak.
    code = (
        "import sys\n"
        "import ragnart.connector_decl\n"
        "for name in ('ragnart.url_fetch', 'ragnart.connectors', 'ragnart.ingest', 'ragnart.capture'):\n"
        "    assert name not in sys.modules, name + ' imported by connector_decl'\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(__file__).resolve().parent.parent,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr
