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
    capability_only_entries,
    declared_connector_types,
    declared_connectors,
    declared_schemes,
    owned_schemes,
    web_excluded_hosts,
    web_hosts,
)


def _derived(type_name: str) -> set[str]:
    """The composite schemes a connector owns from its type alone (D102)."""
    return {f"{type_name}+http", f"{type_name}+https", f"{type_name}+file"}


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
    ({"type": "x-store", "schemes": "x", "fetcher": "/a.py:fetch"}, "schemes must be a list"),
    ({"type": "x-store", "schemes": ["1x"], "fetcher": "/a.py:fetch"}, "is not a URI scheme"),
    ({"type": "x-store", "schemes": ["x", "X"], "fetcher": "/a.py:fetch"}, "listed twice"),
    ({"type": "x-store", "hosts": "*.test", "fetcher": "/a.py:fetch"}, "hosts must be a list"),
    ({"type": "x-store", "hosts": ["*.test"], "fetcher": "no-colon"}, "must be '<file.py>:<callable>'"),
    ({"type": "x-store", "hosts": ["*.test"], "fetcher": "/a.py:not an id"}, "must be '<file.py>:<callable>'"),
    ({"type": "x-store", "hosts": ["*.test"], "fetcher": 3}, "fetcher must be"),
])
def test_a_malformed_entry_is_refused_and_named(entry, message):
    with pytest.raises(DeclarationError, match=re.escape(message)):
        declared_connectors({"connectors": [entry]}, base_dir=Path("/cfg"))


def test_an_entry_with_neither_schemes_nor_hosts_is_valid_and_owns_its_derived_schemes():
    entry = declared_connectors(_cfg(_entry(schemes=None, hosts=None)))[0]
    assert entry.schemes == () and entry.hosts == ()
    assert owned_schemes(entry) == frozenset(_derived("fake-store"))


@pytest.mark.parametrize("scheme", ["fake-store+https", "other-mail+https", "fakestore+file"])
def test_a_composite_scheme_in_schemes_is_refused_whatever_its_connector(scheme):
    # The composite is refused whether its connector part is this entry's type or another one: the type owns it.
    with pytest.raises(DeclarationError, match="is composite .* schemes holds bare schemes only"):
        declared_connectors(_cfg(_entry(schemes=[scheme])))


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
def test_a_type_name_must_be_lowercase_letters_digits_or_dash(name):
    with pytest.raises(DeclarationError, match="must be lowercase letters"):
        declared_connectors(_cfg(_entry(type=name)))


@pytest.mark.parametrize("name", ["under_score", "x_store"])
def test_an_underscore_in_a_declared_type_is_refused(name):
    # A composite origin's connector part is [a-z0-9.-]+, so a type with '_' could never name one (D102).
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
    assert declared_schemes(cfg) == frozenset({"fakestore"} | _derived("fake-store"))


def test_declared_schemes_is_the_union_over_the_entries_with_their_derived_composites():
    cfg = _cfg(_entry(schemes=["alpha", "beta"]), _entry(type="gamma-store", schemes=["gamma"], hosts=None))
    expected = {"alpha", "beta", "gamma"} | _derived("fake-store") | _derived("gamma-store")
    assert declared_schemes(cfg) == frozenset(expected)
    assert declared_schemes({}) == frozenset()


def test_owned_schemes_is_the_listed_bare_schemes_and_the_composites_of_the_type():
    connector = declared_connectors(_cfg(_entry()))[0]
    assert owned_schemes(connector) == frozenset({"fakestore"} | _derived("fake-store"))


def test_owned_schemes_of_a_hosts_only_entry_is_its_derived_composites_alone():
    connector = declared_connectors(_cfg(_entry(schemes=None)))[0]
    assert owned_schemes(connector) == frozenset(_derived("fake-store"))


def test_owned_schemes_is_not_the_inner_scheme_of_another_type():
    # A type is a connector name: 'fake' does not own the composites of 'fake-store'.
    connector = declared_connectors(_cfg(_entry(type="fake", schemes=None)))[0]
    assert "fake-store+https" not in owned_schemes(connector)
    assert owned_schemes(connector) == frozenset(_derived("fake"))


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
            "scanner": {"include_extensions": [".pdf", ".md"]},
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


# ---------------------------------------------------------------------------
# D93: connector capabilities (client card only). A capability names an operation, the item types it is enabled for,
# and the provider that performs it on this host.
# ---------------------------------------------------------------------------

from ragnart.connector_decl import (  # noqa: E402
    Capability,
    capability_only_entries,
    connector_capabilities,
    strip_capability_only_entries,
    submitted_connectors,
)


def _cap(operation: str = "edit", types=("docx",), provider=None, **extra) -> dict:
    entry = {"operation": operation, "types": list(types), "provider": provider or {"cli": "example-tool"}}
    entry.update(extra)
    return entry


def _card_with(entry: dict) -> dict:
    return {"connectors": [{"type": "examplestore", "schemes": ["examplestore"], "fetcher": "/abs/f.py:fetch", **entry}]}


def test_capability_entry_parses_into_a_capability() -> None:
    caps = connector_capabilities([_cap("live_edit", ("DOCX", "pptx"), {"mcp": "office", "tool": "open"}, notes="x")], "c")
    assert caps == (
        Capability(
            operation="live_edit",
            types=frozenset({"docx", "pptx"}),
            provider={"mcp": "office", "tool": "open"},
            notes="x",
        ),
    )


@pytest.mark.parametrize(
    "entry, message",
    [
        (_cap("fetch"), "derived from its own fetcher"),
        (_cap("cite"), "reserved for a later capability"),
        (_cap("publish"), "is not one of"),
        (_cap(types=("md",)), "Markdown/text: the harness's native tools already enable edit on it"),
        (_cap(types=("txt",)), "Markdown/text"),
        (_cap(types=("zip",)), "is not a capability type"),
        (_cap(types=()), "non-empty list"),
        (_cap(types=("docx", "DOCX")), "listed twice"),
        (_cap(provider={"tool": "x"}), "provider must be one of"),
        (_cap(provider={"mcp": "a", "skill": "b"}), "provider must be one of"),
        (_cap(provider={"cli": ""}), "provider cli must be a non-empty string"),
        (_cap(notes="  "), "notes must be a non-empty string"),
        ({"operation": "edit", "types": ["docx"], "provider": {"cli": "t"}, "extra": 1}, "unknown key"),
        ({"operation": "edit", "types": ["docx"]}, "missing key"),
    ],
)
def test_capability_entry_refusals(entry: dict, message: str) -> None:
    with pytest.raises(DeclarationError, match=re.escape(message)):
        connector_capabilities([entry], "connector 'examplestore'")


def test_capability_list_refuses_empty_and_duplicate_pairs() -> None:
    with pytest.raises(DeclarationError, match="non-empty list"):
        connector_capabilities([], "c")
    with pytest.raises(DeclarationError, match="non-empty list"):
        connector_capabilities("edit", "c")
    with pytest.raises(DeclarationError, match="twice"):
        connector_capabilities([_cap("edit", ("docx",)), _cap("edit", ("docx", "pdf"))], "c")


def test_capabilities_key_accepted_only_with_allow_capabilities() -> None:
    cfg = _card_with({"capabilities": [_cap()]})
    connectors = declared_connectors(cfg, allow_capabilities=True)
    assert connectors[0].capabilities[0].operation == "edit"
    assert connectors[0].capabilities[0].types == frozenset({"docx"})
    with pytest.raises(DeclarationError, match="unknown key"):
        declared_connectors(cfg)
    with pytest.raises(DeclarationError, match="unknown key"):
        submitted_connectors(cfg)


def test_declared_connector_without_capabilities_defaults_to_none() -> None:
    connector = declared_connectors(_card_with({}), allow_capabilities=True)[0]
    assert connector.capabilities == ()


def test_declared_connector_refuses_bad_capability_with_entry_label() -> None:
    with pytest.raises(DeclarationError, match="'connectors' entry 1 capabilities entry 1: operation 'fetch'"):
        declared_connectors(_card_with({"capabilities": [_cap("fetch")]}), allow_capabilities=True)


def test_builtin_capability_only_entry_is_collected_and_stripped() -> None:
    cfg = {
        "connectors": [
            {"type": "web", "capabilities": [_cap("read", ("pdf",))]},
            {"type": "examplestore", "schemes": ["examplestore"], "fetcher": "/abs/f.py:fetch"},
        ]
    }
    found = capability_only_entries(cfg)
    assert set(found) == {"web"}
    assert found["web"][0].operation == "read"
    stripped = strip_capability_only_entries(cfg)
    assert [entry["type"] for entry in stripped["connectors"]] == ["examplestore"]
    assert [entry["type"] for entry in cfg["connectors"]] == ["web", "examplestore"]
    assert declared_connectors(stripped)[0].type == "examplestore"


@pytest.mark.parametrize("extra", [{"schemes": ["x"]}, {"hosts": ["*.example.com"]}, {"fetcher": "f.py:fetch"}])
def test_builtin_entry_refuses_connector_only_keys(extra: dict) -> None:
    cfg = {"connectors": [{"type": "web", "capabilities": [_cap("read", ("pdf",))], **extra}]}
    with pytest.raises(DeclarationError, match="cannot be declared for a built-in connector"):
        capability_only_entries(cfg)


def test_builtin_entry_refuses_missing_capabilities_and_duplicates() -> None:
    with pytest.raises(DeclarationError, match="missing key"):
        capability_only_entries({"connectors": [{"type": "web"}]})
    with pytest.raises(DeclarationError, match="declared twice"):
        capability_only_entries(
            {"connectors": [{"type": "web", "capabilities": [_cap()]}, {"type": "web", "capabilities": [_cap()]}]}
        )
    with pytest.raises(DeclarationError, match="non-empty list"):
        capability_only_entries({"connectors": [{"type": "web", "capabilities": []}]})


def test_builtin_entry_refused_by_plain_declaration_loader() -> None:
    # Without the client-card path the built-in name is still refused, as before D93.
    with pytest.raises(DeclarationError, match="built-in connector"):
        declared_connectors(
            {"connectors": [{"type": "web", "capabilities": [_cap()], "fetcher": "/abs/f.py:fetch"}]}, allow_capabilities=True
        )


def test_no_connectors_list_gives_no_capability_only_entries() -> None:
    assert capability_only_entries({}) == {}
    assert capability_only_entries({"connectors": "nope"}) == {}
    cfg = {"connectors": "nope"}
    assert strip_capability_only_entries(cfg) is cfg


def test_regression_plain_declared_connectors_unchanged() -> None:
    cfg = {
        "connectors": [
            {"type": "examplestore", "schemes": ["examplestore"], "hosts": ["*.example.com"], "fetcher": "f.py:fetch"}
        ]
    }
    assert declared_connectors(cfg, Path("/base")) == [
        DeclaredConnector(
            type="examplestore",
            schemes=("examplestore",),
            hosts=("*.example.com",),
            spec="/base/f.py:fetch",
        )
    ]
    assert submitted_connectors(cfg)["examplestore"] == frozenset({"examplestore"} | _derived("examplestore"))


# item_type (D93, F2): the optional item type hook of a declared connector, validated like fetcher.


def test_item_type_is_optional_and_absent_gives_no_hook(tmp_path):
    cfg = {"connectors": [{"type": "examplestore", "hosts": ["*.example.invalid"], "fetcher": "/x/fetch.py:fetch"}]}

    declared = declared_connectors(cfg, tmp_path)

    assert declared[0].item_spec is None


def test_item_type_of_a_declared_entry_is_resolved_against_the_configuration_folder(tmp_path):
    cfg = {"connectors": [{
        "type": "examplestore", "hosts": ["*.example.invalid"], "fetcher": "fetchers/x.py:fetch",
        "item_type": "fetchers/x.py:item_type",
    }]}

    declared = declared_connectors(cfg, tmp_path)

    assert declared[0].item_spec == f"{tmp_path / 'fetchers/x.py'}:item_type"


def test_item_type_accepts_a_module_reference(tmp_path):
    cfg = {"connectors": [{
        "type": "examplestore", "hosts": ["*.example.invalid"], "fetcher": "pkg.mod:fetch",
        "item_type": "pkg.mod:item_type",
    }]}

    assert declared_connectors(cfg, tmp_path)[0].item_spec == "pkg.mod:item_type"


def test_item_type_is_checked_like_fetcher(tmp_path):
    cfg = {"connectors": [{
        "type": "examplestore", "hosts": ["*.example.invalid"], "fetcher": "/x/fetch.py:fetch", "item_type": "no-callable",
    }]}

    with pytest.raises(DeclarationError, match="item_type 'no-callable' must be"):
        declared_connectors(cfg, tmp_path)


def test_item_type_with_a_relative_file_and_no_folder_is_refused(tmp_path):
    cfg = {"connectors": [{
        "type": "examplestore", "hosts": ["*.example.invalid"], "fetcher": "/x/fetch.py:fetch",
        "item_type": "fetchers/x.py:item_type",
    }]}

    with pytest.raises(DeclarationError, match="item_type 'fetchers/x.py:item_type' has a relative file path"):
        declared_connectors(cfg)


def test_item_type_is_refused_on_a_built_in_capability_only_entry():
    cfg = {"connectors": [{
        "type": "web", "item_type": "/x/hook.py:item_type",
        "capabilities": [{"operation": "read", "types": ["pdf"], "provider": {"cli": "pdf-read"}}],
    }]}

    with pytest.raises(DeclarationError, match="item_type cannot be declared for a built-in connector"):
        capability_only_entries(cfg)


def test_item_type_is_accepted_on_a_client_card_entry_with_capabilities(tmp_path):
    cfg = {"connectors": [{
        "type": "examplestore", "hosts": ["*.example.invalid"], "fetcher": "fetchers/x.py:fetch",
        "item_type": "fetchers/x.py:item_type",
        "capabilities": [{"operation": "read", "types": ["pdf"], "provider": {"cli": "pdf-read"}}],
    }]}

    declared = declared_connectors(cfg, tmp_path, allow_capabilities=True)

    assert declared[0].item_spec == f"{tmp_path / 'fetchers/x.py'}:item_type"
    assert declared[0].capabilities[0].operation == "read"


# ---------------------------------------------------------------------------
# D93 fix 2 (G1): a capability-only entry is type and capabilities, for any connector type, never a declared connector.
# ---------------------------------------------------------------------------


def test_capability_only_entry_for_a_declared_non_builtin_type_is_collected_not_declared() -> None:
    cfg = {
        "connectors": [
            {"type": "examplestore", "capabilities": [_cap("read", ("pdf",))]},
        ]
    }
    found = capability_only_entries(cfg)
    assert set(found) == {"examplestore"}
    assert found["examplestore"][0].operation == "read"
    stripped = strip_capability_only_entries(cfg)
    assert "connectors" not in stripped
    assert declared_connectors(stripped) == []
    assert submitted_connectors(stripped, allow_capabilities=True) == {"web": frozenset({"http", "https"})}
    assert cfg["connectors"][0]["type"] == "examplestore"


def test_capability_only_entry_for_a_non_builtin_type_is_kept_beside_full_entries() -> None:
    cfg = {
        "connectors": [
            {"type": "examplestore", "capabilities": [_cap("read", ("pdf",))]},
            {"type": "otherstore", "schemes": ["otherstore"], "fetcher": "/abs/f.py:fetch"},
        ]
    }
    stripped = strip_capability_only_entries(cfg)
    assert [entry["type"] for entry in stripped["connectors"]] == ["otherstore"]
    assert [c.type for c in declared_connectors(stripped)] == ["otherstore"]


def test_capability_only_entry_for_a_non_builtin_type_refuses_connector_only_keys() -> None:
    cfg = {"connectors": [{"type": "examplestore", "schemes": ["examplestore"], "capabilities": [_cap()]}]}
    # Not capability-only (its keys are not exactly type and capabilities): the declaration loader refuses it as a
    # declared entry without a fetcher.
    assert capability_only_entries(cfg) == {}
    with pytest.raises(DeclarationError, match="missing key"):
        declared_connectors(cfg, allow_capabilities=True)


def test_duplicate_capability_only_entry_for_one_type_is_refused() -> None:
    cfg = {"connectors": [
        {"type": "examplestore", "capabilities": [_cap()]},
        {"type": "examplestore", "capabilities": [_cap("read", ("pdf",))]},
    ]}
    with pytest.raises(DeclarationError, match="'examplestore' is declared twice as capability-only"):
        capability_only_entries(cfg)


def test_full_entry_and_capability_only_entry_for_one_type_are_refused_naming_the_fix() -> None:
    cfg = {"connectors": [
        {"type": "examplestore", "schemes": ["examplestore"], "fetcher": "/abs/f.py:fetch"},
        {"type": "examplestore", "capabilities": [_cap()]},
    ]}
    with pytest.raises(DeclarationError, match="put its capabilities on that full entry"):
        capability_only_entries(cfg)
    reversed_cfg = {"connectors": list(reversed(cfg["connectors"]))}
    with pytest.raises(DeclarationError, match="put its capabilities on that full entry"):
        capability_only_entries(reversed_cfg)


def test_capability_only_entry_with_an_invalid_type_name_is_refused() -> None:
    cfg = {"connectors": [{"type": "Bad Type", "capabilities": [_cap()]}]}
    with pytest.raises(DeclarationError, match="must be lowercase letters"):
        capability_only_entries(cfg)


# ---------------------------------------------------------------------------
# multi_part (D100): declared and validated, defaulted to no, refused by name where it does not belong.
# ---------------------------------------------------------------------------


def test_multi_part_is_absent_by_default_and_read_as_a_bool() -> None:
    assert declared_connectors(_cfg(_entry()))[0].multi_part is False
    assert declared_connectors(_cfg(_entry(multi_part=True)))[0].multi_part is True
    assert declared_connectors(_cfg(_entry(multi_part=False)))[0].multi_part is False


@pytest.mark.parametrize("value", ["yes", "no", 1, 0, "true"])
def test_multi_part_must_be_a_real_bool(value) -> None:
    with pytest.raises(DeclarationError, match="multi_part must be yes or no"):
        declared_connectors(_cfg(_entry(multi_part=value)))


def test_multi_part_is_accepted_on_a_client_card_entry_and_refused_on_a_capability_only_one() -> None:
    card = {"connectors": [{
        "type": "examplestore", "schemes": ["examplestore"], "fetcher": "/abs/f.py:fetch", "multi_part": True,
        "capabilities": [{"operation": "read", "types": ["pdf"], "provider": {"cli": "pdf-read"}}],
    }]}
    assert declared_connectors(card, allow_capabilities=True)[0].multi_part is True
    with pytest.raises(DeclarationError, match="multi_part cannot be declared"):
        capability_only_entries({"connectors": [{
            "type": "web", "multi_part": False,
            "capabilities": [{"operation": "read", "types": ["pdf"], "provider": {"cli": "pdf-read"}}],
        }]})


def test_multi_part_is_refused_on_a_built_in_type_entry() -> None:
    with pytest.raises(DeclarationError, match="is the name of a built-in connector"):
        declared_connectors(_cfg(_entry(type="web", multi_part=True)))
