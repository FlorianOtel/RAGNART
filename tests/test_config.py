"""
Tests for ragnart/config.py: config path resolution, load_config() validation, the path helpers and
the `get` command.

Every test writes its own configuration under tmp_path, with placeholder values that name no host,
address or path of any real deployment. No test reads the repository's ragnart.yaml.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from ragnart import config as config_module
from ragnart.config import (
    ConfigError,
    _REQUIRED_KEYS,
    load_config,
    store_db_path,
    resolve_config_path,
    sqlite_dir,
    state_db_path,
)


def _complete_config() -> dict:
    """A configuration with every required key set to a placeholder value."""
    return {
        "registry": {"name": "example"},
        "db_base_path": "/data/example-databases",
        "rag": {
            "qdrant_url": "http://qdrant.example.invalid:6333",
            "qdrant_collection": "documents",
            "embedding_model": "bge-m3",
            "ollama_url": "http://models.example.invalid:11434/api/embeddings",
            "opencode_api_url": "http://opencode.example.invalid:4096",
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


def _write(path, data) -> str:
    """Write a configuration mapping as YAML and return its path as a string."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data))
    return str(path)


@pytest.fixture(autouse=True)
def _no_ambient_config(monkeypatch, tmp_path):
    """
    Start every test with RAGNART_CONFIG unset, HOME in a temporary folder and the pointer at its documented
    location under that HOME, so the pointer file (~/.ragnart/config-path) is never the real one.
    """
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "home").mkdir(exist_ok=True)
    # The pointer is the documented HOME-relative path, so its `~` expansion is exercised for real (under the
    # HOME above). tests/conftest.py points it elsewhere for every other test.
    monkeypatch.setattr(config_module, "CONFIG_POINTER_PATH", "~/.ragnart/config-path")


def _write_pointer(text: str) -> Path:
    """Write the pointer file under the test's HOME (see _no_ambient_config) and return its path."""
    pointer = Path(config_module.CONFIG_POINTER_PATH).expanduser()
    pointer.parent.mkdir(parents=True, exist_ok=True)
    pointer.write_text(text)
    return pointer


# ---------------------------------------------------------------------------
# resolve_config_path
# ---------------------------------------------------------------------------

def test_explicit_path_wins_over_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGNART_CONFIG", str(tmp_path / "from-env.yaml"))
    assert resolve_config_path(str(tmp_path / "explicit.yaml")) == tmp_path / "explicit.yaml"


def test_environment_is_used_without_an_explicit_path(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGNART_CONFIG", str(tmp_path / "from-env.yaml"))
    assert resolve_config_path() == tmp_path / "from-env.yaml"


def test_neither_explicit_nor_environment_refuses(tmp_path):
    # No default path exists: with nothing named, the loader refuses rather than guessing.
    with pytest.raises(ConfigError, match="RAGNART_CONFIG") as info:
        resolve_config_path()
    # The refusal offers the pointer file as the third way to name a configuration.
    assert "~/.ragnart/config-path" in str(info.value)


def test_pointer_is_used_when_nothing_else_names_a_configuration(tmp_path):
    target = tmp_path / "registry" / "ragnart.yaml"
    target.parent.mkdir()
    target.write_text("")
    _write_pointer(f"{target}\n")
    assert resolve_config_path() == target


def test_pointer_value_is_stripped_and_tilde_expanded(tmp_path):
    home = tmp_path / "home"
    target = home / "registry" / "ragnart.yaml"
    target.parent.mkdir(parents=True)
    target.write_text("")
    _write_pointer("   ~/registry/ragnart.yaml  \r\n\n")
    assert resolve_config_path() == target


def test_environment_wins_over_pointer(monkeypatch, tmp_path):
    target = tmp_path / "pointed.yaml"
    target.write_text("")
    _write_pointer(f"{target}\n")
    monkeypatch.setenv("RAGNART_CONFIG", str(tmp_path / "from-env.yaml"))
    assert resolve_config_path() == tmp_path / "from-env.yaml"


def test_explicit_wins_over_pointer(tmp_path):
    target = tmp_path / "pointed.yaml"
    target.write_text("")
    _write_pointer(f"{target}\n")
    assert resolve_config_path(str(tmp_path / "explicit.yaml")) == tmp_path / "explicit.yaml"


def test_relative_pointer_value_is_refused_naming_pointer_and_value(tmp_path):
    _write_pointer("relative/ragnart.yaml\n")
    with pytest.raises(ConfigError, match="must hold an absolute path") as info:
        resolve_config_path()
    message = str(info.value)
    assert "~/.ragnart/config-path" in message
    assert "relative/ragnart.yaml" in message


def test_missing_pointer_target_is_refused_naming_pointer_and_target(tmp_path):
    absent = tmp_path / "absent.yaml"
    _write_pointer(f"{absent}\n")
    with pytest.raises(ConfigError, match="does not exist") as info:
        resolve_config_path()
    message = str(info.value)
    assert "~/.ragnart/config-path" in message
    assert str(absent) in message


def test_empty_pointer_is_refused_naming_pointer(tmp_path):
    _write_pointer("  \n")
    with pytest.raises(ConfigError, match="is empty") as info:
        resolve_config_path()
    assert "~/.ragnart/config-path" in str(info.value)


def test_pointer_is_not_read_when_explicit_or_environment_names_a_path(monkeypatch, tmp_path):
    # A broken pointer does not affect a command that already names its configuration.
    _write_pointer("relative/ragnart.yaml\n")
    assert resolve_config_path(str(tmp_path / "explicit.yaml")) == tmp_path / "explicit.yaml"
    monkeypatch.setenv("RAGNART_CONFIG", str(tmp_path / "from-env.yaml"))
    assert resolve_config_path() == tmp_path / "from-env.yaml"


# ---------------------------------------------------------------------------
# load_config
# ---------------------------------------------------------------------------

def test_complete_configuration_loads(tmp_path):
    data = load_config(_write(tmp_path / "ragnart.yaml", _complete_config()))
    assert data["registry"]["name"] == "example"


def test_load_config_reads_the_environment_path(monkeypatch, tmp_path):
    monkeypatch.setenv("RAGNART_CONFIG", _write(tmp_path / "ragnart.yaml", _complete_config()))
    assert load_config()["db_base_path"] == "/data/example-databases"


def test_missing_file_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match="cannot read configuration"):
        load_config(str(tmp_path / "absent.yaml"))


@pytest.mark.parametrize("dotted", _REQUIRED_KEYS)
def test_each_required_key_is_refused_when_absent(dotted, tmp_path):
    # Remove the key from a complete configuration, one key at a time, and expect a refusal naming it.
    data = copy.deepcopy(_complete_config())
    parts = dotted.split(".")
    parent = data
    for part in parts[:-1]:
        parent = parent[part]
    del parent[parts[-1]]

    with pytest.raises(ConfigError, match=dotted.replace(".", r"\.")):
        load_config(_write(tmp_path / "ragnart.yaml", data))


def test_empty_sources_catalogue_is_refused(tmp_path):
    data = _complete_config()
    data["sources"] = {}
    with pytest.raises(ConfigError, match="'sources' must not be empty"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


def test_empty_registry_name_is_refused(tmp_path):
    data = _complete_config()
    data["registry"]["name"] = ""
    with pytest.raises(ConfigError, match="'registry.name' must not be empty"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


@pytest.mark.parametrize("name", ["all", "local", "Home", "has_underscore"])
def test_reserved_or_malformed_registry_name_is_refused(tmp_path, name):
    data = _complete_config()
    data["registry"]["name"] = name
    with pytest.raises(ConfigError, match="'registry.name' is refused"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


def test_a_valid_registry_name_is_accepted(tmp_path):
    data = _complete_config()
    data["registry"]["name"] = "home-2"
    assert load_config(_write(tmp_path / "ragnart.yaml", data))["registry"]["name"] == "home-2"


def test_a_tuning_key_is_not_required(tmp_path):
    # top_k keeps its code default, so a configuration without it is still valid.
    data = _complete_config()
    assert "top_k" not in data["rag"]
    load_config(_write(tmp_path / "ragnart.yaml", data))


# ---------------------------------------------------------------------------
# Database path helpers
# ---------------------------------------------------------------------------

def test_state_db_path_is_under_db_base_path():
    assert state_db_path(_complete_config()) == "/data/example-databases/sqlite/rag_state.db"


def test_store_db_path_is_under_db_base_path():
    assert store_db_path(_complete_config()) == "/data/example-databases/sqlite/store.db"


def test_sqlite_dir_defaults_to_db_base_path_sqlite():
    # Without the optional key, the folder is unchanged: {db_base_path}/sqlite.
    assert sqlite_dir(_complete_config()) == "/data/example-databases/sqlite"


@pytest.mark.parametrize("empty", ["", None])
def test_empty_sqlite_dir_falls_back_to_the_default(empty):
    data = _complete_config()
    data["sqlite_dir"] = empty
    assert sqlite_dir(data) == "/data/example-databases/sqlite"


def test_configured_sqlite_dir_is_used_by_both_database_paths():
    data = _complete_config()
    data["sqlite_dir"] = "/var/lib/ragnart/sqlite"
    assert state_db_path(data) == "/var/lib/ragnart/sqlite/rag_state.db"
    assert store_db_path(data) == "/var/lib/ragnart/sqlite/store.db"


def test_configured_sqlite_dir_is_optional_and_loads(tmp_path):
    # sqlite_dir is not a required key: a configuration holding it loads, and so does one without it.
    data = _complete_config()
    data["sqlite_dir"] = "/var/lib/ragnart/sqlite"
    loaded = load_config(_write(tmp_path / "ragnart.yaml", data))
    assert loaded["sqlite_dir"] == "/var/lib/ragnart/sqlite"
    assert "sqlite_dir" not in _REQUIRED_KEYS


def test_legacy_store_file_refusal_follows_the_configured_folder(tmp_path):
    # The old store name sits in the configured folder: the start is refused there, and no store.db is created.
    local = tmp_path / "local-sqlite"
    local.mkdir()
    (local / "registry.db").write_bytes(b"")
    data = _complete_config()
    data["db_base_path"] = str(tmp_path / "base")
    data["sqlite_dir"] = str(local)

    with pytest.raises(ConfigError, match="Rename sqlite/registry.db to sqlite/store.db"):
        store_db_path(data)
    assert not (local / "store.db").exists()


def test_legacy_hub_file_refusal_follows_the_configured_folder(tmp_path):
    local = tmp_path / "local-sqlite"
    local.mkdir()
    (local / "hub_registry.db").write_bytes(b"")
    data = _complete_config()
    data["db_base_path"] = str(tmp_path / "base")
    data["sqlite_dir"] = str(local)

    with pytest.raises(ConfigError, match="hub_registry.db"):
        store_db_path(data)


def test_legacy_file_in_the_default_folder_is_ignored_when_sqlite_dir_is_set(tmp_path):
    # A legacy file under {db_base_path}/sqlite is not consulted once the store lives in the configured folder.
    default = tmp_path / "sqlite"
    default.mkdir()
    (default / "registry.db").write_bytes(b"")
    data = _complete_config()
    data["db_base_path"] = str(tmp_path)
    data["sqlite_dir"] = str(tmp_path / "local-sqlite")

    assert store_db_path(data) == f"{tmp_path}/local-sqlite/store.db"


def test_old_hub_url_key_is_refused_naming_registry_url(tmp_path):
    # A configuration still holding the pre-rename key is refused by name, not as a generic missing key.
    data = copy.deepcopy(_complete_config())
    data["rag"]["nas_ingest"]["hub_url"] = data["rag"]["nas_ingest"].pop("registry_url")
    path = _write(tmp_path / "ragnart.yaml", data)
    with pytest.raises(ConfigError, match="'rag.nas_ingest.hub_url' was renamed to 'rag.nas_ingest.registry_url'") as info:
        load_config(path)
    assert path in str(info.value)


def test_old_registry_url_key_is_refused_naming_registry_url(tmp_path):
    # rag.nas_ingest.registrar_url was renamed to rag.nas_ingest.registry_url: refused by name, with the file.
    data = copy.deepcopy(_complete_config())
    data["rag"]["nas_ingest"]["registrar_url"] = data["rag"]["nas_ingest"].pop("registry_url")
    path = _write(tmp_path / "ragnart.yaml", data)
    with pytest.raises(ConfigError, match="'rag.nas_ingest.registrar_url' was renamed to 'rag.nas_ingest.registry_url'") as info:
        load_config(path)
    assert path in str(info.value)


def test_old_registrar_block_is_refused_naming_registry(tmp_path):
    # The top-level registrar: block was renamed to registry:. Refused by name, with the file, before any other check.
    data = copy.deepcopy(_complete_config())
    data["registrar"] = data.pop("registry")
    path = _write(tmp_path / "ragnart.yaml", data)
    with pytest.raises(ConfigError, match="the key 'registrar' was renamed to 'registry'") as info:
        load_config(path)
    assert path in str(info.value)


def test_store_db_path_refuses_when_only_registry_db_exists(tmp_path):
    # Only sqlite/registry.db on disk (the name before the store rename): the start is refused, naming the
    # fix, and no store.db is created.
    sqlite_dir = tmp_path / "sqlite"
    sqlite_dir.mkdir()
    (sqlite_dir / "registry.db").write_bytes(b"")
    data = _complete_config()
    data["db_base_path"] = str(tmp_path)

    with pytest.raises(ConfigError, match="Rename sqlite/registry.db to sqlite/store.db") as excinfo:
        store_db_path(data)
    assert "-wal and -shm" in str(excinfo.value)
    assert not (sqlite_dir / "store.db").exists()


def test_store_db_path_refuses_when_only_hub_registry_db_exists(tmp_path):
    # Only sqlite/hub_registry.db on disk: the start is refused, naming both files with store.db as the final
    # target, and no store.db is created.
    sqlite_dir = tmp_path / "sqlite"
    sqlite_dir.mkdir()
    (sqlite_dir / "hub_registry.db").write_bytes(b"")
    data = _complete_config()
    data["db_base_path"] = str(tmp_path)

    with pytest.raises(ConfigError, match="hub_registry.db") as excinfo:
        store_db_path(data)
    assert "sqlite/hub_registry.db to sqlite/store.db" in str(excinfo.value)
    assert not (sqlite_dir / "store.db").exists()
    assert not (sqlite_dir / "registry.db").exists()


def test_store_db_path_uses_store_db_once_it_exists(tmp_path):
    # With the store file in place, the old files beside it no longer block the start.
    sqlite_dir = tmp_path / "sqlite"
    sqlite_dir.mkdir()
    (sqlite_dir / "hub_registry.db").write_bytes(b"")
    (sqlite_dir / "registry.db").write_bytes(b"")
    (sqlite_dir / "store.db").write_bytes(b"")
    data = _complete_config()
    data["db_base_path"] = str(tmp_path)

    assert store_db_path(data) == f"{tmp_path}/sqlite/store.db"


# ---------------------------------------------------------------------------
# python -m ragnart.config get
# ---------------------------------------------------------------------------

def test_get_prints_a_scalar_value(tmp_path, capsys):
    path = _write(tmp_path / "ragnart.yaml", _complete_config())
    assert config_module.main(["get", "rag.qdrant_url", "--config", path]) == 0
    assert capsys.readouterr().out == "http://qdrant.example.invalid:6333\n"


def test_get_reads_the_environment_when_no_config_flag(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("RAGNART_CONFIG", _write(tmp_path / "ragnart.yaml", _complete_config()))
    assert config_module.main(["get", "db_base_path"]) == 0
    assert capsys.readouterr().out == "/data/example-databases\n"


def test_get_refuses_a_mapping_value(tmp_path, capsys):
    path = _write(tmp_path / "ragnart.yaml", _complete_config())
    assert config_module.main(["get", "rag", "--config", path]) == 1
    assert "not a single value" in capsys.readouterr().err


def test_get_sqlite_dir_prints_the_default_when_absent(tmp_path, capsys):
    path = _write(tmp_path / "ragnart.yaml", _complete_config())
    assert config_module.main(["get", "sqlite_dir", "--config", path]) == 0
    assert capsys.readouterr().out == "/data/example-databases/sqlite\n"


def test_get_sqlite_dir_prints_the_configured_value(tmp_path, capsys):
    data = _complete_config()
    data["sqlite_dir"] = "/var/lib/ragnart/sqlite"
    path = _write(tmp_path / "ragnart.yaml", data)
    assert config_module.main(["get", "sqlite_dir", "--config", path]) == 0
    assert capsys.readouterr().out == "/var/lib/ragnart/sqlite\n"


def test_get_refuses_with_neither_config_source(capsys):
    assert config_module.main(["get", "db_base_path"]) == 1
    assert "RAGNART_CONFIG" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# rag.opencode_api_url: required only when the catalogue has an opencode source (v0.4b S2)
# ---------------------------------------------------------------------------

def _opencode_catalogue() -> dict:
    """A catalogue with one opencode source, as the home registry holds."""
    return {"opencode-k11": {"connector": "opencode", "projects": False, "owner_binding": "opencode.owner text"}}


def test_configuration_without_an_opencode_source_loads_without_the_opencode_url(tmp_path):
    # The shape the aws registry uses: filesystem and claude_code sources only, and no opencode_api_url key.
    data = _complete_config()
    del data["rag"]["opencode_api_url"]
    data["sources"] = {
        "aws": {"connector": "filesystem", "projects": True, "owner_binding": "crawl roots in ragnart.yaml"},
        "claude-aws-mba": {"connector": "claude_code", "projects": False, "owner_binding": "claude_chats roots"},
    }

    loaded = load_config(_write(tmp_path / "ragnart.yaml", data))

    assert "opencode_api_url" not in loaded["rag"]


def test_opencode_source_without_the_url_is_refused_naming_the_key(tmp_path):
    data = _complete_config()
    del data["rag"]["opencode_api_url"]
    data["sources"] = _opencode_catalogue()

    with pytest.raises(ConfigError, match="rag.opencode_api_url") as excinfo:
        load_config(_write(tmp_path / "ragnart.yaml", data))
    assert "opencode-k11" in str(excinfo.value)


@pytest.mark.parametrize("empty", ["", None])
def test_opencode_source_with_an_empty_url_is_refused(tmp_path, empty):
    data = _complete_config()
    data["rag"]["opencode_api_url"] = empty
    data["sources"] = _opencode_catalogue()

    with pytest.raises(ConfigError, match="'rag.opencode_api_url' must be set and not empty"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


def test_opencode_source_with_a_valid_url_still_loads(tmp_path):
    data = _complete_config()
    data["sources"] = _opencode_catalogue()

    loaded = load_config(_write(tmp_path / "ragnart.yaml", data))

    assert loaded["rag"]["opencode_api_url"] == "http://opencode.example.invalid:4096"


def test_shared_owner_reads_the_shared_owner_key():
    from ragnart.config import shared_owner

    assert shared_owner({"shared": {"owner": "shared", "nfs_roots": []}}) == "shared"


def test_shared_owner_is_none_when_the_key_is_absent_or_empty():
    from ragnart.config import shared_owner

    assert shared_owner({}) is None
    assert shared_owner({"shared": {}}) is None
    assert shared_owner({"shared": {"owner": ""}}) is None


# ---------------------------------------------------------------------------
# external_origins (CF6, D74): the per-registry allowlist of schemes for add --origin
# ---------------------------------------------------------------------------

def test_absent_external_origins_accepts_no_scheme(tmp_path):
    data = load_config(_write(tmp_path / "ragnart.yaml", _complete_config()))
    assert config_module.external_origin_schemes(data) == frozenset()


@pytest.mark.parametrize("block", [{"schemes": []}, {"schemes": None}, None])
def test_empty_external_origins_accepts_no_scheme(block, tmp_path):
    # The shape the home registry carries is exactly {schemes: []}; an empty or null key means the same.
    data = _complete_config()
    data["external_origins"] = block
    loaded = load_config(_write(tmp_path / "ragnart.yaml", data))
    assert config_module.external_origin_schemes(loaded) == frozenset()


def test_valid_external_origins_are_loaded_lowercased(tmp_path):
    data = _complete_config()
    data["external_origins"] = {"schemes": ["Mail", "chat", "ms-teams", "x+y.z"]}
    loaded = load_config(_write(tmp_path / "ragnart.yaml", data))
    assert config_module.external_origin_schemes(loaded) == frozenset({"mail", "chat", "ms-teams", "x+y.z"})


def test_external_origin_schemes_on_a_plain_mapping_validates_too():
    assert config_module.external_origin_schemes({"external_origins": {"schemes": ["MAIL"]}}) == frozenset({"mail"})
    with pytest.raises(ConfigError, match="'1chat'"):
        config_module.external_origin_schemes({"external_origins": {"schemes": ["1chat"]}})


@pytest.mark.parametrize("block", ["mail", ["mail"]])
def test_external_origins_that_is_not_a_mapping_is_refused(block, tmp_path):
    data = _complete_config()
    data["external_origins"] = block
    with pytest.raises(ConfigError, match="'external_origins' must be a mapping"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


@pytest.mark.parametrize("schemes", ["mail", {"mail": 1}])
def test_schemes_that_is_not_a_list_is_refused(schemes, tmp_path):
    data = _complete_config()
    data["external_origins"] = {"schemes": schemes}
    with pytest.raises(ConfigError, match="'external_origins.schemes' must be a list"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


@pytest.mark.parametrize("entry", [42, ["mail"], None])
def test_scheme_entry_that_is_not_a_string_is_refused(entry, tmp_path):
    data = _complete_config()
    data["external_origins"] = {"schemes": ["mail", entry]}
    with pytest.raises(ConfigError, match="is not a string"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


@pytest.mark.parametrize("entry", ["1mail", "mail:", "my mail", "", "-mail", "mail/x", "ümail"])
def test_scheme_entry_that_is_not_a_scheme_is_refused_naming_it(entry, tmp_path):
    data = _complete_config()
    data["external_origins"] = {"schemes": [entry]}
    with pytest.raises(ConfigError, match="is not a URI scheme") as info:
        load_config(_write(tmp_path / "ragnart.yaml", data))
    assert repr(entry) in str(info.value)


def test_missing_include_extensions_is_refused_naming_the_key(tmp_path):
    data = _complete_config()
    del data["rag"]["scanner"]
    with pytest.raises(ConfigError, match=r"rag\.scanner\.include_extensions"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


def test_empty_include_extensions_is_refused(tmp_path):
    data = _complete_config()
    data["rag"]["scanner"]["include_extensions"] = []
    with pytest.raises(ConfigError, match=r"rag\.scanner\.include_extensions"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


@pytest.mark.parametrize("entry", ["pdf", "", ".", 42, None])
def test_an_include_extensions_entry_that_is_not_a_dotted_string_is_refused_naming_it(tmp_path, entry):
    data = _complete_config()
    data["rag"]["scanner"]["include_extensions"] = [".pdf", entry]
    with pytest.raises(ConfigError, match=r"include_extensions") as caught:
        load_config(_write(tmp_path / "ragnart.yaml", data))
    assert repr(entry) in str(caught.value)


def test_include_extensions_that_is_not_a_list_is_refused(tmp_path):
    data = _complete_config()
    data["rag"]["scanner"]["include_extensions"] = ".pdf"
    with pytest.raises(ConfigError, match=r"must be a list"):
        load_config(_write(tmp_path / "ragnart.yaml", data))


def test_include_extensions_is_checked_never_changed(tmp_path):
    """The loader validates the policy and returns the configuration as written: it adds and removes nothing."""
    data = _complete_config()
    data["rag"]["scanner"]["include_extensions"] = [".yml", ".csv", ".PDF"]
    loaded = load_config(_write(tmp_path / "ragnart.yaml", data))
    assert loaded["rag"]["scanner"]["include_extensions"] == [".yml", ".csv", ".PDF"]


def test_registry_template_scanner_block_names_every_known_type_once():
    """
    The template's scanner block is the example intake policy: its active entries are the ones the example enables, and
    every type of the core's table (ragnart/schema.py FILE_TYPES) appears there, active or commented with its reason.
    """
    from pathlib import Path

    from ragnart.schema import FILE_TYPES

    template = Path(__file__).resolve().parent.parent / "example" / "registry" / "ragnart.yaml.example"
    lines = template.read_text(encoding="utf-8").splitlines()
    start = lines.index("  scanner:")
    block = []
    for line in lines[start + 1:]:
        if line.strip() and not line.startswith("      ") and not line.startswith("    "):
            break
        block.append(line)
    active = [line.split("#")[0].strip()[2:].strip().strip('"') for line in block
              if line.strip().startswith("- ")]
    commented = [line.strip()[4:].strip().strip('"') for line in block if line.strip().startswith("# - ")]
    assert active == [f".{t}" for t in ["pdf", "docx", "pptx", "xlsx", "html", "ipynb", "url", "txt", "md", "yaml", "yml"]]
    assert sorted(commented) == sorted(f".{t}" for t in ["csv", "json", "xml", "png", "jpg", "jpeg", "jsonl"])
    assert {entry.lstrip(".") for entry in active + commented} == set(FILE_TYPES)
    assert ".htm" not in active + commented
