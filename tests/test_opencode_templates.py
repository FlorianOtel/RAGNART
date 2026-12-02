"""
Tests for the OpenCode templates in skills/ragnart/opencode/:

- notebook-permissions.json holds the same rules as the Claude Code template skills/ragnart/hooks/notebook-settings.local.json
  (D70): the same commands, and the same allow and ask split. Only the spelling differs (OpenCode's shell rules).
- ragnart.md is the command shim: its front matter has a description and nothing else, and its body loads the ragnart
  skill and passes $ARGUMENTS on.
- The pure helpers of ragnart.js are tested by skills/ragnart/opencode/ragnart.test.js; this module runs that file with
  node (or bun) when one is installed, and skips with a reason otherwise.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
OPENCODE_DIR = REPO_ROOT / "skills" / "ragnart" / "opencode"
RULES_JSON = OPENCODE_DIR / "notebook-permissions.json"
COMMAND_MD = OPENCODE_DIR / "ragnart.md"
PLUGIN_JS = OPENCODE_DIR / "ragnart.js"
JS_TESTS = OPENCODE_DIR / "ragnart.test.js"
CC_TEMPLATE = REPO_ROOT / "skills" / "ragnart" / "hooks" / "notebook-settings.local.json"

BASH_RULE = re.compile(r"^Bash\((?P<command>.+)\)$")


def _claude_rules() -> tuple[set[str], set[str]]:
    """The (allow, ask) resources of the Claude Code template, in OpenCode's spelling ("ragnart *")."""
    data = json.loads(CC_TEMPLATE.read_text(encoding="utf-8"))["permissions"]
    allow = {BASH_RULE.match(rule).group("command") for rule in data["allow"]}
    ask = {BASH_RULE.match(rule).group("command") for rule in data["ask"]}
    return allow, ask


def _opencode_rules() -> list[dict]:
    return json.loads(RULES_JSON.read_text(encoding="utf-8"))


def test_opencode_rules_are_a_ruleset_of_shell_rules():
    rules = _opencode_rules()
    assert isinstance(rules, list) and rules, "notebook-permissions.json must be a non-empty array"
    for rule in rules:
        assert set(rule) == {"action", "resource", "effect"}, rule
        assert rule["action"] == "shell", rule
        assert rule["effect"] in {"allow", "ask"}, rule


def test_opencode_rules_match_the_claude_code_template():
    allow, ask = _claude_rules()
    got_allow = {r["resource"] for r in _opencode_rules() if r["effect"] == "allow"}
    got_ask = {r["resource"] for r in _opencode_rules() if r["effect"] == "ask"}
    assert got_allow == allow
    assert got_ask == ask


def test_opencode_rules_have_no_duplicates():
    rules = [(r["action"], r["resource"], r["effect"]) for r in _opencode_rules()]
    assert len(rules) == len(set(rules))


def test_command_front_matter_has_only_a_description():
    text = COMMAND_MD.read_text(encoding="utf-8")
    match = re.match(r"^---\n(?P<front>.*?)\n---\n", text, re.DOTALL)
    assert match, "ragnart.md needs a front matter block"
    keys = [line.split(":", 1)[0] for line in match.group("front").splitlines() if line.strip()]
    assert keys == ["description"]
    description = match.group("front").split(":", 1)[1].strip()
    assert description, "description must not be empty"


def test_command_body_loads_the_skill_and_passes_arguments():
    body = re.sub(r"^---\n.*?\n---\n", "", COMMAND_MD.read_text(encoding="utf-8"), count=1, flags=re.DOTALL)
    assert "`skill`" in body and "`ragnart`" in body
    assert "$ARGUMENTS" in body
    assert body.rstrip().endswith("$ARGUMENTS")
    assert len(body.splitlines()) <= 20, "the command shim is meant to stay short"


def _node_or_bun() -> str | None:
    for name in ("node", "bun"):
        path = shutil.which(name)
        if path:
            return path
    return None


@pytest.mark.skipif(_node_or_bun() is None, reason="neither node nor bun is installed; the JS helper tests need one")
def test_plugin_helpers_pass_their_js_tests():
    runner = _node_or_bun()
    args = ["--test", str(JS_TESTS)] if Path(runner).name == "node" else ["test", str(JS_TESTS)]
    result = subprocess.run([runner, *args], capture_output=True, text=True, timeout=120, cwd=str(REPO_ROOT))
    assert result.returncode == 0, result.stdout + result.stderr


def test_plugin_and_js_tests_exist():
    assert PLUGIN_JS.is_file()
    assert JS_TESTS.is_file()
