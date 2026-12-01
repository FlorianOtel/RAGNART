"""
The benchmark tools take the owner and the query corpus from the command line, never from a default.

utils/rag_rerank_bench.py and utils/rag_compare_endpoints.py both require --user and --queries: an owner
and a query corpus are instance values, so the repository ships neither (only
utils/rag_bench_queries.txt.example, whose format both tools read).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

UTILS_DIR = Path(__file__).resolve().parent.parent / "utils"


def _load(name: str):
    """Import utils/<name>.py as a module without touching sys.path."""
    spec = importlib.util.spec_from_file_location(name, UTILS_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


COMPARE_URLS = ["--old-url", "http://127.0.0.1:9/v1/rag/search", "--new-url", "http://127.0.0.1:9/v1/search"]


@pytest.mark.parametrize(
    ("tool", "base"),
    [("rag_rerank_bench", []), ("rag_compare_endpoints", COMPARE_URLS)],
)
@pytest.mark.parametrize(
    "given",
    [[], ["--user", "owner-a"], ["--queries", "queries.txt"]],
    ids=["neither", "user-only", "queries-only"],
)
def test_user_and_queries_are_required(tool, base, given, monkeypatch, capsys):
    module = _load(tool)
    monkeypatch.setattr(sys, "argv", [tool, *base, *given])

    with pytest.raises(SystemExit) as info:
        module.main()

    # argparse refuses a missing required option with exit code 2 and names it.
    assert info.value.code == 2
    err = capsys.readouterr().err
    assert "--user" in err or "--queries" in err


def test_the_shipped_query_template_parses_in_both_tools():
    template = UTILS_DIR / "rag_bench_queries.txt.example"

    bench_queries = _load("rag_rerank_bench")._load_queries(template)
    compare_queries = _load("rag_compare_endpoints").parse_queries(template)

    assert len(bench_queries) >= 2
    assert [q for q, _expected in bench_queries] == compare_queries
