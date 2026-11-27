"""
The search service must bind to loopback by default.

ragnart/service.py runs under uvicorn when started directly (python -m ragnart.service style). Its default
bind address is 127.0.0.1, so a start with no --host override listens on loopback only. Usage examples in
docstrings and the README still show 0.0.0.0 for the home deployment, which binds it on purpose; this test
checks code literals only: the uvicorn.run call and any host="0.0.0.0" literal under ragnart/ and utils/.
"""

import ast
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SERVICE_PY = REPO_ROOT / "ragnart" / "service.py"
CODE_DIRS = [REPO_ROOT / "ragnart", REPO_ROOT / "utils"]

ALL_INTERFACES_LITERAL = re.compile(r"""host\s*=\s*["']0\.0\.0\.0["']""")


def uvicorn_run_calls(tree: ast.AST) -> list[ast.Call]:
    calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "run":
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "uvicorn":
                calls.append(node)
    return calls


def test_service_main_binds_loopback():
    tree = ast.parse(SERVICE_PY.read_text(encoding="utf-8"))
    calls = uvicorn_run_calls(tree)
    assert len(calls) == 1, "expected exactly one uvicorn.run call in ragnart/service.py"

    host_values = [
        kw.value.value for kw in calls[0].keywords
        if kw.arg == "host" and isinstance(kw.value, ast.Constant)
    ]
    assert host_values == ["127.0.0.1"], f"uvicorn.run host is {host_values}, expected 127.0.0.1"


def test_no_all_interfaces_host_literal_in_code():
    offenders: list[str] = []
    for code_dir in CODE_DIRS:
        for path in sorted(code_dir.rglob("*.py")):
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in ALL_INTERFACES_LITERAL.finditer(text):
                line_number = text.count("\n", 0, match.start()) + 1
                offenders.append(f"{path.relative_to(REPO_ROOT)}:{line_number}: {match.group(0)}")
    assert not offenders, "all-interface host literal in code:\n" + "\n".join(offenders)
