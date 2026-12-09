"""
The search CLI's main() path (utils/rag_search_cli.py) resolves the registry alias.

main() derives the collection name with alias_name(); the name was not imported, so every run failed with a
NameError before the search started. These tests load the CLI without touching sys.path, replace the config
loader and the async run, and check that main() reaches run() with the registry's alias.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from ragnart import collection

UTILS_DIR = Path(__file__).resolve().parents[1] / "utils"


def _load_utils(name: str):
    spec = importlib.util.spec_from_file_location(name, UTILS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_alias_name_is_bound_in_the_cli_module():
    cli = _load_utils("rag_search_cli")

    assert cli.alias_name is collection.alias_name
    assert cli.alias_name("home") == "home--documents"


def test_main_resolves_the_alias_and_reaches_run(monkeypatch):
    cli = _load_utils("rag_search_cli")
    config = {"rag": {"qdrant_url": "http://127.0.0.1:1"}, "registry": {"name": "home"}}
    captured = {}

    async def fake_run(query, user_id, top_k, qdrant_url, rag_cfg, collection_name, **kwargs):
        captured.update(query=query, user_id=user_id, qdrant_url=qdrant_url, collection_name=collection_name)

    monkeypatch.setattr(cli, "load_config", lambda path=None: config)
    monkeypatch.setattr(cli, "run", fake_run)
    monkeypatch.setattr("sys.argv", ["rag_search_cli.py", "--query", "test", "--user", "alice"])

    cli.main()

    assert captured == {
        "query": "test",
        "user_id": "alice",
        "qdrant_url": "http://127.0.0.1:1",
        "collection_name": "home--documents",
    }
