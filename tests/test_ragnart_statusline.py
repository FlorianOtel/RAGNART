"""
Tests for skills/ragnart/statusline/ragnart-statusline.sh: the exact text of each badge state (--format plain), the
warning colour of the OPEN grounding and the dim colour of the advisory stale collateral (--format ansi), the drafts row
(fresh and stale drafts, the layout rules: one row per kind, no leading whitespace), the silence cases (no notebook,
malformed index, no jq), the JSON form, and the wall time of one render on a 100-resource notebook.

Fixture notebooks are built under tmp_path with hand-written .ragnart/project.toml and index.json, and a HOME of their
own so the ~ abbreviation is exercised. The state files are written by the test in the ragnart-stage format. The
notebook name is the placeholder ACME-Q2. No registry, network or ragnart CLI is involved.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
RENDERER = REPO_ROOT / "skills" / "ragnart" / "statusline" / "ragnart-statusline.sh"
NAME = "ACME-Q2"
HOME_NAME = "home"
PERF_BUDGET_SECONDS = 0.150  # the documented goal is 50 ms; this is the CI-safe bound (see the report)
ESC = "\x1b["
DIM = "38;5;245"  # the advisory colour of stale collateral (C_DIM)
OPEN = "38;2;152;195;121"  # the colour of the OPEN grounding (C_OPEN), the host status line's project-name colour
WARN = "38;5;208"  # a warning colour the renderer does not emit (an advisory clause must never use it)


def ts(hour: int, minute: int = 0, second: int = 0) -> str:
    """An index timestamp on 2026-12-01, as the writers record it: ISO-8601 in UTC with microseconds."""
    return f"2026-12-01T{hour:02d}:{minute:02d}:{second:02d}.000000+00:00"


def md5(text: str) -> str:
    """The MD5 hex digest of a text's UTF-8 bytes, as hash_file and md5 -q compute it."""
    return hashlib.md5(text.encode("utf-8")).hexdigest()


class Home:
    """The sandbox of one test: a HOME, a state home, and the notebook folder under the HOME (so ~ applies)."""

    def __init__(self, tmp_path: Path) -> None:
        self.home = tmp_path / "home"
        self.home.mkdir()
        self.state = tmp_path / "state"
        self.notebook = self.home / "work" / NAME

    @property
    def sessions(self) -> Path:
        return self.state / "ragnart" / "sessions"

    def write_state(self, sid: str, values: dict[str, str]) -> None:
        """A state file in the ragnart-stage format: KEY="value" lines, the values given already escaped."""
        self.sessions.mkdir(parents=True, exist_ok=True)
        body = "".join(f'{key}="{value}"\n' for key, value in values.items())
        (self.sessions / f"{sid}.env").write_text(body, encoding="utf-8")

    def make_notebook(
        self,
        resources: list[dict],
        collateral: list[dict],
        *,
        changed_at: str | None = None,
        removed: list[dict] | None = None,
        registry: str = HOME_NAME,
        grounding: str = "strict",
        root: Path | None = None,
    ) -> Path:
        """
        Write a notebook: each resource and collateral is {'file', 'label', 'text', 'updated_at', 'outcome'} (and
        'validated_at' for collateral). The index is written after the files, and the files are settled to the past
        so only what a test changes is newer than the index.
        """
        root = root or self.notebook
        (root / ".ragnart").mkdir(parents=True, exist_ok=True)
        (root / ".ragnart" / "project.toml").write_text(
            f'format = 1\nname = "{NAME}"\nid = "ACME-Q2-id"\ngrounding = "{grounding}"\ncapture = true\n',
            encoding="utf-8",
        )
        items = []
        for kind, folder in (("resource", "resources"), ("collateral", "collateral")):
            entries = resources if kind == "resource" else collateral
            for entry in entries:
                path = root / folder / entry["file"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(entry["text"], encoding="utf-8")
                item = {
                    "path": f"{folder}/{entry['file']}",
                    "label": entry["label"],
                    "registry": registry,
                    "key": f"ragnart://ACME-Q2-id/{folder}/{entry['file']}",
                    "content_hash": md5(entry["text"]),
                    "outcome": entry.get("outcome", "indexed"),
                    "reason": None,
                    "updated_at": entry["updated_at"],
                }
                if "chunk_count" in entry:
                    item["chunk_count"] = entry["chunk_count"]
                if kind == "collateral":
                    item["validated_at"] = entry["validated_at"]
                    # The labels the item cites, as commit records them (D79): given, or the link-form citations.
                    item["cited"] = entry.get(
                        "cited",
                        sorted(set(re.findall(r"\[(Resource-\d+|Collateral-\d+)\]\(", entry["text"]))),
                    )
                items.append(item)
        index = {
            "format": 2,
            "registry": registry,
            "next": {"Resource": len(resources) + 1, "Collateral": len(collateral) + 1},
            "items": items,
        }
        if changed_at is not None:
            index["resources_changed_at"] = changed_at
        if removed:
            index["resources_removed"] = removed
        (root / ".ragnart" / "index.json").write_text(json.dumps(index), encoding="utf-8")
        settle(root)
        return root


def settle(root: Path) -> None:
    """Make the managed files older than index.json, so `find -newer` sees only the files a test edits afterwards."""
    now = time.time()
    for folder in ("resources", "collateral"):
        for path in (root / folder).rglob("*"):
            if path.is_file():
                os.utime(path, (now - 3600, now - 3600))
    os.utime(root / ".ragnart" / "index.json", (now - 60, now - 60))


def touch_newer(path: Path) -> None:
    """Make a file newer than index.json (an edit after the commit)."""
    now = time.time()
    os.utime(path, (now, now))


def utc_epoch(hour: int, minute: int = 0, second: int = 0) -> float:
    """The epoch seconds of 2026-12-01 at hh:mm:ss UTC, the day of every fixture timestamp."""
    return datetime(2026, 12, 1, hour, minute, second, tzinfo=timezone.utc).timestamp()


def write_draft(root: Path, name: str, when: float, text: str = "draft\n") -> Path:
    """A draft file under drafts/ whose mtime is `when` (epoch seconds), as the agent's own edit would leave it."""
    path = root / "drafts" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.utime(path, (when, when))
    return path


@pytest.fixture
def box(tmp_path, monkeypatch) -> Home:
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.delenv("OPENCODE_SESSION_ID", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return Home(tmp_path)


def render(box: Home, *, cwd: Path | None, sid: str | None = "sess1", fmt: str = "plain", stdin: str = "") -> subprocess.CompletedProcess:
    """Run the renderer the way the status line does: --cwd and --session, or Claude Code's JSON on stdin."""
    env = {"PATH": os.environ["PATH"], "HOME": str(box.home), "XDG_STATE_HOME": str(box.state)}
    args = [str(RENDERER), "--format", fmt]
    if cwd is not None:
        args += ["--cwd", str(cwd)]
    if sid is not None:
        args += ["--session", sid]
    return subprocess.run(args, input=stdin, capture_output=True, text=True, env=env, timeout=60)


def plain_lines(box: Home, **kwargs) -> list[str]:
    """The plain output of a render, which must exit 0."""
    proc = render(box, fmt="plain", **kwargs)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.splitlines()


def two_resources_and_a_summary() -> tuple[list[dict], list[dict]]:
    resources = [
        {"file": "a.md", "label": "Resource-1", "text": "alpha launch\n", "updated_at": ts(9)},
        {"file": "b.md", "label": "Resource-2", "text": "beta launch\n", "updated_at": ts(10)},
    ]
    collateral = [
        {
            "file": "summary.md",
            "label": "Collateral-1",
            "text": "Alpha [Resource-1](../resources/a.md) and beta [Resource-2](../resources/b.md).\n",
            "updated_at": ts(11),
            "validated_at": ts(11),
        }
    ]
    return resources, collateral


HEADER = "RAGNART · Notebook ACME-Q2 (~/work/ACME-Q2) · @home · searching: this notebook · answers: strict (sources only)"
RESOURCES_2 = "Resources (updated: 2026-12-01 10:00Z): 2 -- indexed: 2 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0"


# ---------------------------------------------------------------------------
# Notebook mode
# ---------------------------------------------------------------------------

def test_notebook_idle_with_no_state_is_found_by_walking_up_from_cwd(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    cwd = box.notebook / "resources"
    assert plain_lines(box, cwd=cwd) == [
        HEADER,
        "Workflow: init ✓ · add ✓ · commit ✓",
        RESOURCES_2,
        "Collateral: 1 -- summary.md: committed · fresh",
        "Drafts: 0",
    ]


@pytest.mark.parametrize(
    ("stage", "expected"),
    [
        ("query", "ask ▶ [query ▶ → search → collateral → answer]"),
        ("search", "ask ▶ [query ✓ → search ▶ → collateral → answer]"),
        ("collateral", "ask ▶ [query ✓ → search ✓ → collateral ▶ → answer]"),
        ("answer", "ask ▶ [query ✓ → search ✓ → collateral ✓ → answer ▶]"),
    ],
)
def test_notebook_active_ask_marks_each_stage(box, stage, expected):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    box.write_state("sess1", {
        "MODE": "notebook",
        "NOTEBOOK_NAME": NAME,
        "NOTEBOOK_PATH": str(box.notebook),
        "REGISTRY": HOME_NAME,
        "GROUNDING": "strict",
        "WORKFLOW": "ask",
        "STAGES": "query,search,collateral,answer",
        "STAGE": stage,
    })
    lines = plain_lines(box, cwd=box.notebook)
    assert lines[1] == f"Workflow: init ✓ · add ✓ · commit ✓ · {expected}"


# ---------------------------------------------------------------------------
# The session folder decides the notebook (no stickiness)
# ---------------------------------------------------------------------------

def notebook_state(box: Home, sid: str = "sess1") -> None:
    box.write_state(sid, {"MODE": "notebook", "NOTEBOOK_NAME": NAME, "NOTEBOOK_PATH": str(box.notebook),
                          "REGISTRY": HOME_NAME, "GROUNDING": "strict"})


def render_json(box: Home, *, cwd: Path, project_dir: Path | None, sid: str = "sess1") -> subprocess.CompletedProcess:
    """Claude Code's JSON on stdin: cwd is the shell's folder; workspace.project_dir is the session folder when given."""
    payload = {"cwd": str(cwd), "session_id": sid, "workspace": {"current_dir": str(cwd)}}
    if project_dir is not None:
        payload["workspace"]["project_dir"] = str(project_dir)
    return render(box, cwd=None, sid=None, fmt="plain", stdin=json.dumps(payload))


def test_a_session_folder_inside_the_notebook_shows_it_when_the_shell_is_elsewhere(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    notebook_state(box)
    proc = render_json(box, cwd=box.home, project_dir=box.notebook / "resources")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines()[0] == HEADER


def test_a_shell_cd_into_the_notebook_does_not_move_a_session_folder_outside_it(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    notebook_state(box)
    scratch = box.home / "scratch"
    scratch.mkdir()
    proc = render_json(box, cwd=box.notebook, project_dir=scratch)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == [
        "RAGNART · notebook unclear: session state says ACME-Q2 (~/work/ACME-Q2), this session's folder is ~/scratch"
    ]


def test_a_mismatch_is_one_loud_line_naming_the_state_and_the_session_folder(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    notebook_state(box)
    scratch = box.home / "scratch"
    scratch.mkdir()
    proc = render(box, cwd=None, sid=None, fmt="plain",
                  stdin=json.dumps({"cwd": str(scratch), "session_id": "sess1",
                                    "workspace": {"project_dir": str(scratch)}}))
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == (
        "RAGNART · notebook unclear: session state says ACME-Q2 (~/work/ACME-Q2), this session's folder is ~/scratch\n"
    )


def test_the_mismatch_line_in_json_carries_the_state_grounding(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    box.write_state("sess1", {"MODE": "notebook", "NOTEBOOK_NAME": NAME, "NOTEBOOK_PATH": str(box.notebook),
                              "REGISTRY": HOME_NAME, "GROUNDING": "open"})
    scratch = box.home / "scratch"
    scratch.mkdir()
    proc = render(box, cwd=None, sid=None, fmt="json",
                  stdin=json.dumps({"cwd": str(scratch), "session_id": "sess1",
                                    "workspace": {"project_dir": str(scratch)}}))
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["grounding"] == "open"
    assert payload["lines"] == [
        "RAGNART · notebook unclear: session state says ACME-Q2 (~/work/ACME-Q2), this session's folder is ~/scratch"
    ]


def test_a_sibling_folder_whose_name_starts_like_the_notebook_is_a_mismatch(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    notebook_state(box)
    sibling = box.home / "work" / "ACME-Q2-old"
    sibling.mkdir()
    proc = render_json(box, cwd=sibling, project_dir=sibling)
    assert proc.stdout.splitlines() == [
        "RAGNART · notebook unclear: session state says ACME-Q2 (~/work/ACME-Q2), this session's folder is ~/work/ACME-Q2-old"
    ]


def test_a_state_whose_notebook_marker_is_gone_is_a_loud_line_not_a_block(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    notebook_state(box)
    (root / ".ragnart" / "project.toml").unlink()
    proc = render_json(box, cwd=root, project_dir=root)
    assert proc.stdout.splitlines() == [
        "RAGNART · notebook unclear: session state says ACME-Q2 (~/work/ACME-Q2), this session's folder is ~/work/ACME-Q2"
    ]


def test_without_notebook_state_the_session_folder_finds_the_notebook(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    proc = render_json(box, cwd=box.home, project_dir=box.notebook / "resources")
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines()[0] == HEADER


def test_without_project_dir_the_cwd_is_the_session_folder(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    proc = render_json(box, cwd=box.notebook, project_dir=None)
    assert proc.stdout.splitlines()[0] == HEADER
    notebook_state(box)
    proc = render_json(box, cwd=box.notebook, project_dir=None)
    assert proc.stdout.splitlines()[0] == HEADER


def test_a_symlinked_notebook_path_matches_its_real_folder_both_ways(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    link = box.home / "work-link"
    os.symlink(box.notebook, link)
    # The state holds the symlinked spelling; the session folder is the real one (as /private/tmp is for /tmp).
    box.write_state("sess1", {"MODE": "notebook", "NOTEBOOK_NAME": NAME, "NOTEBOOK_PATH": str(link),
                              "REGISTRY": HOME_NAME, "GROUNDING": "strict"})
    proc = render_json(box, cwd=box.home, project_dir=box.notebook / "resources")
    assert proc.stdout.splitlines()[0].startswith("RAGNART · Notebook ACME-Q2 (~/work-link)"), proc.stdout
    # The state holds the real spelling; the session folder is the symlink.
    box.write_state("sess1", {"MODE": "notebook", "NOTEBOOK_NAME": NAME, "NOTEBOOK_PATH": str(box.notebook),
                              "REGISTRY": HOME_NAME, "GROUNDING": "strict"})
    proc = render_json(box, cwd=box.home, project_dir=link / "resources")
    assert proc.stdout.splitlines()[0].startswith("RAGNART · Notebook ACME-Q2 (~/work/ACME-Q2)"), proc.stdout


def test_one_off_search_inside_a_notebook(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    box.write_state("sess1", {
        "MODE": "notebook", "NOTEBOOK_PATH": str(box.notebook), "REGISTRY": HOME_NAME, "GROUNDING": "strict",
        "WORKFLOW": "search", "STAGES": "query,@home,answer", "STAGE": "@home",
    })
    lines = plain_lines(box, cwd=box.notebook)
    assert lines[1] == "Workflow: init ✓ · add ✓ · commit ✓ · search @home ▶ (one-off) [query ✓ → @home ▶ → answer]"


def test_idle_ask_shows_its_summary(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    box.write_state("sess1", {
        "MODE": "notebook", "NOTEBOOK_PATH": str(box.notebook), "REGISTRY": HOME_NAME, "GROUNDING": "strict",
        "WORKFLOW": "ask", "STAGES": "query,search,collateral,answer", "STAGE": "done",
        "LAST_WORKFLOW": "ask", "LAST_SUMMARY": "good_hits 2 · via Collateral-1", "LAST_AT": "2026-12-01T10:00:00Z",
    })
    assert plain_lines(box, cwd=box.notebook)[1] == (
        "Workflow: init ✓ · add ✓ · commit ✓ · ask ✓ · good_hits 2 · via Collateral-1"
    )


def test_idle_search_inside_a_notebook_is_shown_as_last(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    box.write_state("sess1", {
        "MODE": "notebook", "NOTEBOOK_PATH": str(box.notebook), "REGISTRY": HOME_NAME, "GROUNDING": "strict",
        "STAGE": "done", "LAST_WORKFLOW": "search", "LAST_SUMMARY": "@home · good_hits 2",
    })
    assert plain_lines(box, cwd=box.notebook)[1] == (
        "Workflow: init ✓ · add ✓ · commit ✓ · last: search @home · good_hits 2"
    )


def test_the_cli_idle_summary_of_add_and_commit_is_shown(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    box.write_state("sess1", {
        "MODE": "notebook", "NOTEBOOK_PATH": str(box.notebook), "REGISTRY": HOME_NAME, "GROUNDING": "strict",
        "STAGE": "done", "LAST_WORKFLOW": "add", "LAST_SUMMARY": "✓", "LAST_AT": "2026-12-01T10:00:00Z",
    })
    assert plain_lines(box, cwd=box.notebook)[1].endswith("commit ✓ · last: add ✓")


def test_stale_collateral_names_the_count_and_the_minute(box):
    # Resource-2 is cited and changed at 12:00; Resource-3 is added at 12:30 and is not cited, so it does not count.
    resources, collateral = two_resources_and_a_summary()
    resources[1]["updated_at"] = ts(12)
    resources.append({"file": "c.md", "label": "Resource-3", "text": "gamma\n", "updated_at": ts(12, 30)})
    box.make_notebook(resources, collateral, changed_at=ts(12, 30))
    assert plain_lines(box, cwd=box.notebook)[3] == (
        "Collateral: 1 -- summary.md: committed · stale, advisory (1 changed since 11:00Z)"
    )


def test_removals_of_a_cited_resource_count_toward_the_stale_collateral(box):
    resources, collateral = two_resources_and_a_summary()
    resources = [resources[1]]
    resources[0]["updated_at"] = ts(10)
    box.make_notebook(
        resources,
        collateral,
        changed_at=ts(11, 30),
        removed=[{"label": "Resource-1", "removed_at": ts(11, 30)}],
    )
    assert plain_lines(box, cwd=box.notebook)[3] == (
        "Collateral: 1 -- summary.md: committed · stale, advisory (1 changed since 11:00Z)"
    )


def test_a_collateral_citing_only_resource_1_stays_fresh_when_resource_2_changes_or_is_added(box):
    resources, collateral = two_resources_and_a_summary()
    collateral[0]["text"] = "Alpha [Resource-1](../resources/a.md).\n"
    resources[1]["updated_at"] = ts(12)
    resources.append({"file": "c.md", "label": "Resource-3", "text": "gamma\n", "updated_at": ts(12, 30)})
    box.make_notebook(resources, collateral, changed_at=ts(12, 30))
    assert plain_lines(box, cwd=box.notebook)[3].endswith("summary.md: committed · fresh")


def test_a_collateral_citing_only_resource_1_is_stale_when_resource_1_changes(box):
    resources, collateral = two_resources_and_a_summary()
    collateral[0]["text"] = "Alpha [Resource-1](../resources/a.md).\n"
    resources[0]["updated_at"] = ts(12)
    box.make_notebook(resources, collateral, changed_at=ts(12))
    assert plain_lines(box, cwd=box.notebook)[3] == (
        "Collateral: 1 -- summary.md: committed · stale, advisory (1 changed since 11:00Z)"
    )


def test_a_bare_label_does_not_make_the_collateral_cite_a_changed_resource(box):
    resources, collateral = two_resources_and_a_summary()
    collateral[0]["text"] = "Alpha Resource-2 only, bare.\n"
    collateral[0]["cited"] = []
    resources[1]["updated_at"] = ts(12)
    box.make_notebook(resources, collateral, changed_at=ts(12))
    assert plain_lines(box, cwd=box.notebook)[3].endswith("summary.md: committed · fresh")


def test_a_coverage_range_counts_as_cited_for_staleness(box):
    resources, collateral = two_resources_and_a_summary()
    collateral[0]["text"] = "Coverage: Resource-1–Resource-2\n"
    collateral[0]["cited"] = ["Resource-1", "Resource-2"]
    resources[1]["updated_at"] = ts(12)
    box.make_notebook(resources, collateral, changed_at=ts(12))
    assert plain_lines(box, cwd=box.notebook)[3] == (
        "Collateral: 1 -- summary.md: committed · stale, advisory (1 changed since 11:00Z)"
    )


def test_an_index_without_the_cited_list_counts_every_resource(box):
    # An index written before D79 has no cited list on its items: every resource counts, as before.
    resources, collateral = two_resources_and_a_summary()
    collateral[0]["text"] = "Alpha [Resource-1](../resources/a.md).\n"
    resources[1]["updated_at"] = ts(12)
    root = box.make_notebook(resources, collateral, changed_at=ts(12))
    index_file = root / ".ragnart" / "index.json"
    index = json.loads(index_file.read_text(encoding="utf-8"))
    for item in index["items"]:
        item.pop("cited", None)
    index_file.write_text(json.dumps(index), encoding="utf-8")
    assert plain_lines(box, cwd=root)[3] == (
        "Collateral: 1 -- summary.md: committed · stale, advisory (1 changed since 11:00Z)"
    )


def test_a_collateral_committed_after_its_resources_is_fresh(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    assert plain_lines(box, cwd=box.notebook)[3].endswith("summary.md: committed · fresh")


def test_an_edited_collateral_is_uncommitted_and_its_edit_counts_as_uncommitted(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    summary = root / "collateral" / "summary.md"
    summary.write_text("Edited after the commit.\n", encoding="utf-8")
    touch_newer(summary)
    lines = plain_lines(box, cwd=root)
    assert lines[1] == "Workflow: init ✓ · add ✓ · commit"
    assert lines[2] == "Resources (updated: 2026-12-01 10:00Z): 2 -- indexed: 2 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 1"
    assert lines[3] == "Collateral: 1 -- summary.md: uncommitted · fresh"


def test_a_file_not_in_the_index_is_uncommitted_and_a_missing_file_is_removed(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    (root / "resources" / "new.md").write_text("new\n", encoding="utf-8")
    (root / "resources" / "a.md").unlink()
    lines = plain_lines(box, cwd=root)
    assert lines[2] == (
        "Resources (updated: 2026-12-01 10:00Z): 2 -- indexed: 2 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 1 · removed: 1"
    )


def test_resource_outcomes_are_counted_by_kind(box):
    resources, collateral = two_resources_and_a_summary()
    resources.append({"file": "c.md", "label": "Resource-3", "text": "c\n", "updated_at": ts(10), "outcome": "refused"})
    resources.append({"file": "d.md", "label": "Resource-4", "text": "d\n", "updated_at": ts(10), "outcome": "pending"})
    box.make_notebook(resources, collateral, changed_at=ts(10))
    assert plain_lines(box, cwd=box.notebook)[2] == (
        "Resources (updated: 2026-12-01 10:00Z): 4 -- indexed: 2 · pending: 1 · refused: 1 · failed: 0 · uncommitted: 0"
    )


def test_a_notebook_without_collateral_shows_a_zero_count(box):
    resources, _collateral = two_resources_and_a_summary()
    box.make_notebook(resources, [], changed_at=None)
    lines = plain_lines(box, cwd=box.notebook)
    assert lines[3] == "Collateral: 0"
    assert lines[4] == "Drafts: 0"


def test_the_open_grounding_is_in_warning_colour_in_the_ansi_form(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    box.write_state("sess1", {"MODE": "notebook", "NOTEBOOK_PATH": str(box.notebook), "REGISTRY": HOME_NAME,
                              "GROUNDING": "open"})
    ansi = render(box, cwd=box.notebook, fmt="ansi")
    assert ansi.returncode == 0
    first = ansi.stdout.splitlines()[0]
    assert f"answers: {ESC}{OPEN}mOPEN (sources + own knowledge, uncited marked){ESC}0m" in first
    plain = plain_lines(box, cwd=box.notebook)[0]
    assert plain.endswith("answers: OPEN (sources + own knowledge, uncited marked)")
    assert ESC not in plain


def test_the_ansi_form_paints_the_check_marks_and_the_plain_form_has_no_escapes(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    ansi = render(box, cwd=box.notebook, fmt="ansi").stdout
    assert ESC in ansi
    assert ESC not in "\n".join(plain_lines(box, cwd=box.notebook))


def test_the_json_form_carries_the_same_lines(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    proc = render(box, cwd=box.notebook, fmt="json")
    assert proc.returncode == 0
    data = json.loads(proc.stdout)
    assert data["mode"] == "notebook"
    assert data["grounding"] == "strict"
    assert data["lines"] == plain_lines(box, cwd=box.notebook)


# ---------------------------------------------------------------------------
# Drafts, the advisory collateral colour, and the row layout (notebook badge)
# ---------------------------------------------------------------------------

def no_stray_controls(text: str) -> None:
    """No control byte in `text` but the newlines, and no SGR escape other than the renderer's own colours."""
    assert "\x07" not in text and "\x1b]" not in text, repr(text)
    stripped = re.sub(r"\x1b\[[0-9;]*m", "", text)
    assert not any(ord(ch) < 32 and ch != "\n" for ch in stripped), repr(text)


def test_no_drafts_folder_shows_a_zero_drafts_row(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    assert not (root / "drafts").exists()
    assert plain_lines(box, cwd=root)[4] == "Drafts: 0"


def test_an_empty_drafts_folder_shows_a_zero_drafts_row(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    (root / "drafts").mkdir()
    assert plain_lines(box, cwd=root)[4] == "Drafts: 0"


def test_one_fresh_draft_shows_its_name_status_and_mtime(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "launch-notes.md", utc_epoch(11, 40))
    assert plain_lines(box, cwd=root)[4] == "Drafts: 1 -- launch-notes.md: fresh · updated 11:40Z"


def test_one_stale_draft_older_than_the_resources_change(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "launch-notes.md", utc_epoch(9, 15))
    assert plain_lines(box, cwd=root)[4] == "Drafts: 1 -- launch-notes.md: stale · updated 09:15Z"


def test_two_drafts_one_fresh_one_stale_newest_first_on_one_row(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "pricing.md", utc_epoch(9, 15))
    write_draft(root, "launch-notes.md", utc_epoch(11, 40))
    lines = plain_lines(box, cwd=root)
    assert len(lines) == 5
    assert lines[4] == (
        "Drafts: 2 -- launch-notes.md: fresh · updated 11:40Z ‖ pricing.md: stale · updated 09:15Z"
    )


def test_drafts_are_listed_newest_first_even_where_the_name_order_disagrees(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "alpha.md", utc_epoch(9, 15))
    write_draft(root, "omega.md", utc_epoch(11, 40))
    assert plain_lines(box, cwd=root)[4] == (
        "Drafts: 2 -- omega.md: fresh · updated 11:40Z ‖ alpha.md: stale · updated 09:15Z"
    )


def test_without_a_recorded_change_time_the_newest_resource_is_the_reference(box):
    resources, collateral = two_resources_and_a_summary()  # resources updated at 09:00 and 10:00
    root = box.make_notebook(resources, collateral, changed_at=None)
    write_draft(root, "a.md", utc_epoch(9, 30))
    write_draft(root, "b.md", utc_epoch(10, 30))
    assert plain_lines(box, cwd=root)[4] == "Drafts: 2 -- b.md: fresh · updated 10:30Z ‖ a.md: stale · updated 09:30Z"


def test_with_no_resources_every_draft_is_fresh(box):
    root = box.make_notebook([], [], changed_at=None)
    write_draft(root, "a.md", utc_epoch(9, 30))
    assert plain_lines(box, cwd=root)[4] == "Drafts: 1 -- a.md: fresh · updated 09:30Z"


def test_drafts_are_compared_in_whole_epoch_seconds(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "same-second.md", utc_epoch(10) + 0.9)  # the change second, sub-second later: fresh
    write_draft(root, "one-second-earlier.md", utc_epoch(10) - 1)  # a second before the change: stale
    assert plain_lines(box, cwd=root)[4] == (
        "Drafts: 2 -- same-second.md: fresh · updated 10:00Z ‖ one-second-earlier.md: stale · updated 09:59Z"
    )


def test_a_draft_name_with_control_bytes_is_cleaned_in_every_format(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    try:
        write_draft(root, "ev\x1b]0;X\x07.md", utc_epoch(11, 40))
    except OSError as exc:
        pytest.skip(f"the filesystem refuses a file name with control bytes: {exc}")
    plain = render(box, cwd=root, fmt="plain")
    assert plain.returncode == 0, plain.stderr
    assert plain.stdout.splitlines()[4] == "Drafts: 1 -- ev ]0;X .md: fresh · updated 11:40Z"
    no_stray_controls(plain.stdout)
    ansi = render(box, cwd=root, fmt="ansi")
    assert ansi.returncode == 0, ansi.stderr
    no_stray_controls(ansi.stdout)
    assert "ev ]0;X .md: fresh" in re.sub(r"\x1b\[[0-9;]*m", "", ansi.stdout)


def test_stale_collateral_is_advisory_in_the_dim_colour_not_the_warning_colour(box):
    resources, collateral = two_resources_and_a_summary()
    resources[1]["updated_at"] = ts(12)
    resources.append({"file": "c.md", "label": "Resource-3", "text": "gamma\n", "updated_at": ts(12, 30)})
    root = box.make_notebook(resources, collateral, changed_at=ts(12, 30))
    ansi_rows = render(box, cwd=root, fmt="ansi").stdout.splitlines()
    row = ansi_rows[3]
    assert row.startswith("Collateral:")
    assert f"{ESC}{DIM}mstale, advisory (1 changed since 11:00Z){ESC}0m" in row
    assert WARN not in row
    assert plain_lines(box, cwd=root)[3] == (
        "Collateral: 1 -- summary.md: committed · stale, advisory (1 changed since 11:00Z)"
    )


def test_a_fresh_collateral_is_not_painted_as_advisory(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    row = render(box, cwd=root, fmt="ansi").stdout.splitlines()[3]
    assert DIM not in row and WARN not in row


def test_each_kind_of_content_is_exactly_one_row_with_no_leading_whitespace(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "a.md", utc_epoch(11))
    write_draft(root, "b.md", utc_epoch(9))
    for fmt in ("plain", "ansi"):
        raw = render(box, cwd=root, fmt=fmt).stdout.splitlines()
        assert len(raw) == 5, raw
        assert not any(line[:1].isspace() for line in raw), raw
        labels = [re.sub(r"\x1b\[[0-9;]*m", "", line).split(":")[0].split(" (")[0] for line in raw[1:]]
        assert labels == ["Workflow", "Resources", "Collateral", "Drafts"]


def test_a_notebook_with_twelve_drafts_and_twelve_collateral_items_keeps_one_row_each(box):
    resources, _ = two_resources_and_a_summary()
    collateral = [
        {"file": f"c{i:02d}.md", "label": f"Collateral-{i}", "text": f"summary {i}\n",
         "updated_at": ts(11), "validated_at": ts(11)}
        for i in range(1, 13)
    ]
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    for i in range(1, 13):
        write_draft(root, f"d{i:02d}.md", utc_epoch(9, i))
    lines = plain_lines(box, cwd=root)
    assert len(lines) == 5
    assert lines[3].startswith("Collateral: 12 -- ") and lines[3].count(" ‖ ") == 11
    assert lines[4].startswith("Drafts: 12 -- ") and lines[4].count(" ‖ ") == 11
    for i in range(1, 13):
        assert f"c{i:02d}.md: committed · fresh" in lines[3]
        assert f"d{i:02d}.md: stale · updated 09:{i:02d}Z" in lines[4]
    assert "+" not in lines[3] and "+" not in lines[4]
    assert "more" not in lines[3] and "more" not in lines[4]


@pytest.mark.skipif(sys.platform != "darwin", reason="the BSD stat branch needs BSD stat (macOS)")
def bsd_env(box: Home, tmp_path: Path) -> dict:
    """
    An environment in which the renderer takes its BSD branch: a find that refuses -printf, as BSD find does. On Linux
    the stat of that branch must be BSD's `stat -f %m`, which GNU stat does not take, so a shim maps it to `stat -c %Y`.
    """
    shim = tmp_path / "shim-bin"
    shim.mkdir(exist_ok=True)
    real_find = shutil.which("find")
    (shim / "find").write_text(
        f'#!/bin/bash\nfor a in "$@"; do [ "$a" = -printf ] && exit 1; done\nexec "{real_find}" "$@"\n',
        encoding="utf-8",
    )
    (shim / "find").chmod(0o755)
    real_stat = shutil.which("stat")
    (shim / "stat").write_text(
        "#!/bin/bash\n"
        'if [ "$1" = -f ] && [ "$2" = %m ] && "' + real_stat + '" --version >/dev/null 2>&1; then\n'
        "  shift 2; for f in \"$@\"; do \"" + real_stat + "\" -c %Y -- \"$f\"; done; exit 0\n"
        "fi\n"
        f'exec "{real_stat}" "$@"\n',
        encoding="utf-8",
    )
    (shim / "stat").chmod(0o755)
    return {"PATH": f"{shim}:{os.environ['PATH']}", "HOME": str(box.home), "XDG_STATE_HOME": str(box.state)}


def render_with_env(box: Home, root: Path, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["/bin/bash", str(RENDERER), "--format", "plain", "--cwd", str(root), "--session", "sess1"],
        env=env, capture_output=True, text=True, timeout=60,
    )


def test_the_bsd_branch_without_find_printf_gives_the_same_drafts_row(box, tmp_path):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "launch-notes.md", utc_epoch(11, 40))
    write_draft(root, "pricing.md", utc_epoch(9, 15))

    proc = render_with_env(box, root, bsd_env(box, tmp_path))

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines()[4] == (
        "Drafts: 2 -- launch-notes.md: fresh · updated 11:40Z ‖ pricing.md: stale · updated 09:15Z"
    )


@pytest.mark.parametrize("branch", ["gnu", "bsd"])
def test_a_draft_name_with_a_newline_is_one_entry_on_both_branches(box, tmp_path, branch):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    try:
        write_draft(root, "line\none.md", utc_epoch(11, 40))
    except OSError as exc:
        pytest.skip(f"the filesystem refuses a file name with a newline: {exc}")
    env = bsd_env(box, tmp_path) if branch == "bsd" else {
        "PATH": os.environ["PATH"], "HOME": str(box.home), "XDG_STATE_HOME": str(box.state),
    }

    proc = render_with_env(box, root, env)

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines()[4] == "Drafts: 1 -- line one.md: fresh · updated 11:40Z"
    no_stray_controls(proc.stdout)


def test_a_resource_name_with_a_newline_is_one_uncommitted_file(box):
    # The same notebook twice: one uncommitted file named plainly, one named with a newline. Each row is the same, so the
    # newline makes no phantom entry for the piece before it.
    resources, collateral = two_resources_and_a_summary()
    plain = box.make_notebook(resources, collateral, changed_at=ts(10), root=box.home / "plain")
    touch_newer(write_draft_resource(plain, "plain.md"))
    odd = box.make_notebook(resources, collateral, changed_at=ts(10), root=box.home / "odd")
    try:
        touch_newer(write_draft_resource(odd, "odd\nname.md"))
    except OSError as exc:
        pytest.skip(f"the filesystem refuses a file name with a newline: {exc}")

    # The header names the notebook's path, so only the rows after it are compared.
    assert plain_lines(box, cwd=odd)[1:] == plain_lines(box, cwd=plain)[1:]


def write_draft_resource(root: Path, name: str) -> Path:
    """A new file under resources/ that is not in the index (an uncommitted file)."""
    path = root / "resources" / name
    path.write_text("new\n", encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# Registry-search mode
# ---------------------------------------------------------------------------

REGISTRY_HEADER = "RAGNART · Registry search · @aws @home · searching: the echoed term · answers: strict (sources only)"


def test_registry_search_idle_shows_each_registry_last_result(box):
    box.write_state("sess1", {
        "MODE": "registry", "REGISTRIES": "aws,home", "SCOPE": "the echoed term", "GROUNDING": "strict",
        "STAGE": "done", "LAST_REG_aws": "good_hits 3", "LAST_REG_home": "no good hits",
    })
    assert plain_lines(box, cwd=box.home) == [
        REGISTRY_HEADER,
        "Last: @aws good_hits 3 · @home no good hits · follow-ups searched here until /ragnart exit",
    ]


def test_registry_search_active_shows_the_chain_with_the_finished_registry(box):
    box.write_state("sess1", {
        "MODE": "registry", "REGISTRIES": "aws,home", "SCOPE": "the echoed term", "GROUNDING": "strict",
        "STAGES": "query,@aws,@home,answer", "STAGE": "@home", "LAST_REG_aws": "good_hits 3",
    })
    assert plain_lines(box, cwd=box.home)[1] == "Search: ▶ [query ✓ → @aws ✓ good_hits 3 → @home ▶ → answer]"


def test_registry_mode_wins_over_a_notebook_under_the_cwd(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    box.write_state("sess1", {"MODE": "registry", "REGISTRIES": "aws", "SCOPE": "s", "GROUNDING": "strict",
                              "STAGE": "done"})
    assert plain_lines(box, cwd=box.notebook)[0].startswith("RAGNART · Registry search")


def test_registry_badge_is_one_row_per_kind_with_no_leading_whitespace(box):
    box.write_state("sess1", {
        "MODE": "registry", "REGISTRIES": "aws,home", "SCOPE": "the echoed term", "GROUNDING": "strict",
        "STAGES": "query,@aws,@home,answer", "STAGE": "@home", "LAST_REG_aws": "good_hits 3",
    })
    active = render(box, cwd=box.home, fmt="ansi").stdout.splitlines()
    assert len(active) == 2 and not any(line[:1].isspace() for line in active), active
    box.write_state("sess1", {
        "MODE": "registry", "REGISTRIES": "aws,home", "SCOPE": "the echoed term", "GROUNDING": "strict",
        "STAGE": "done", "LAST_REG_aws": "good_hits 3", "LAST_REG_home": "no good hits",
    })
    idle = render(box, cwd=box.home, fmt="ansi").stdout.splitlines()
    assert len(idle) == 2 and not any(line[:1].isspace() for line in idle), idle


# ---------------------------------------------------------------------------
# Silence: no notebook, malformed index, no jq
# ---------------------------------------------------------------------------

def test_no_notebook_and_no_state_prints_nothing_and_exits_zero(box):
    box.home.mkdir(exist_ok=True)
    proc = render(box, cwd=box.home)
    assert (proc.returncode, proc.stdout, proc.stderr) == (0, "", "")


def test_a_malformed_index_prints_nothing_and_exits_zero(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    (root / ".ragnart" / "index.json").write_text("{not json", encoding="utf-8")
    proc = render(box, cwd=root)
    assert (proc.returncode, proc.stdout) == (0, "")


def test_a_bare_ragnart_directory_does_not_make_a_notebook(box):
    (box.home / ".ragnart").mkdir(parents=True)
    proc = render(box, cwd=box.home)
    assert (proc.returncode, proc.stdout) == (0, "")


def test_without_jq_the_renderer_prints_nothing(box, tmp_path):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    empty_bin = tmp_path / "empty-bin"
    empty_bin.mkdir()
    env = {"PATH": str(empty_bin), "HOME": str(box.home), "XDG_STATE_HOME": str(box.state)}
    proc = subprocess.run(
        ["/bin/bash", str(RENDERER), "--cwd", str(box.notebook), "--session", "sess1"],
        env=env, capture_output=True, text=True, timeout=60,
    )
    assert (proc.returncode, proc.stdout) == (0, "")


def test_claude_code_json_on_stdin_supplies_cwd_and_session(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    stdin = json.dumps({"cwd": str(box.notebook), "session_id": "sess1", "workspace": {"current_dir": "/"}})
    proc = render(box, cwd=None, sid=None, fmt="plain", stdin=stdin)
    assert proc.returncode == 0
    assert proc.stdout.splitlines()[0] == HEADER


# ---------------------------------------------------------------------------
# Timing on a 100-resource notebook
# ---------------------------------------------------------------------------

def best_render(box: Home, *, cwd: Path, sid: str | None, runs: int = 5) -> tuple[float, subprocess.CompletedProcess]:
    """The best wall time of several renders, and the last render's process; each render must exit 0."""
    render(box, cwd=cwd, sid=sid)  # warm the file cache, as a status line would
    best, last = float("inf"), None
    for _ in range(runs):
        started = time.perf_counter()
        last = render(box, cwd=cwd, sid=sid)
        best = min(best, time.perf_counter() - started)
        assert last.returncode == 0, last.stderr
    return best, last


def test_one_render_of_a_hundred_resource_notebook_is_fast(box):
    resources = [
        {"file": f"r{i:03d}.md", "label": f"Resource-{i}", "text": f"resource {i}\n", "updated_at": ts(8, i % 60)}
        for i in range(1, 101)
    ]
    collateral = [
        {
            "file": "summary.md",
            "label": "Collateral-1",
            "text": "A summary of the hundred resources.\n",
            "updated_at": ts(11),
            "validated_at": ts(11),
        }
    ]
    box.make_notebook(resources, collateral, changed_at=ts(8, 59))
    box.write_state("sess1", {"MODE": "notebook", "NOTEBOOK_PATH": str(box.notebook), "REGISTRY": HOME_NAME,
                              "GROUNDING": "strict"})
    # Script start-up and the filesystem dominate on a slow one (NFS on the Mac), and they cost the same
    # for any folder. So the budget is on what the 100 resources add: the same script run from a folder
    # that is not a notebook, with no session, on the same filesystem, is the baseline.
    elsewhere = box.home / "elsewhere"
    elsewhere.mkdir()
    baseline, _ = best_render(box, cwd=elsewhere, sid=None)
    best, proc = best_render(box, cwd=box.notebook, sid="sess1")
    lines = proc.stdout.splitlines()
    assert lines[2] == "Resources (updated: 2026-12-01 08:59Z): 100 -- indexed: 100 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0"
    print(f"\nrender time (best of 5, 100 resources): {best * 1000:.1f} ms; baseline: {baseline * 1000:.1f} ms")
    assert best - baseline < PERF_BUDGET_SECONDS


def test_under_opencode_the_status_line_reads_the_opencode_session_not_an_inherited_claude_code_one(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    # Only the stray Claude Code session is in a notebook; the OpenCode session is not.
    box.write_state("stray-claude", {"MODE": "notebook", "NOTEBOOK_PATH": str(box.notebook), "REGISTRY": HOME_NAME,
                                     "GROUNDING": "strict"})
    env = {"PATH": os.environ["PATH"], "HOME": str(box.home), "XDG_STATE_HOME": str(box.state),
           "OPENCODE": "1", "OPENCODE_SESSION_ID": "oc-live", "CLAUDE_CODE_SESSION_ID": "stray-claude"}
    proc = subprocess.run([str(RENDERER), "--format", "plain", "--cwd", str(box.home)], input="",
                          capture_output=True, text=True, env=env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == plain_lines(box, cwd=box.home, sid="oc-live")
    assert proc.stdout.splitlines() != plain_lines(box, cwd=box.home, sid="stray-claude")


# ---------------------------------------------------------------------------
# The inbox row (NB-B7): Inbox-<n> counts the files directly in inbox/, and shows only when there are some
# ---------------------------------------------------------------------------

def test_no_inbox_folder_shows_no_inbox_row(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    assert not any(line.startswith("Inbox-") for line in plain_lines(box, cwd=root))


def test_an_empty_inbox_folder_shows_no_inbox_row(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    (root / "inbox").mkdir()
    assert not any(line.startswith("Inbox-") for line in plain_lines(box, cwd=root))


def test_inbox_files_count_on_an_inbox_row_after_the_drafts_row(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    (root / "inbox").mkdir()
    (root / "inbox" / "page.md").write_text("a", encoding="utf-8")
    (root / "inbox" / "paper.pdf").write_text("b", encoding="utf-8")

    lines = plain_lines(box, cwd=root)

    assert lines[4] == "Drafts: 0"
    assert lines[5] == "Inbox-2"


def test_inbox_subfolders_are_not_counted(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    (root / "inbox" / "sub").mkdir(parents=True)
    (root / "inbox" / "sub" / "nested.md").write_text("n", encoding="utf-8")
    (root / "inbox" / "one.md").write_text("o", encoding="utf-8")

    assert plain_lines(box, cwd=root)[5] == "Inbox-1"


# ---------------------------------------------------------------------------
# A collateral file that is not Markdown (Decision E): "not tracked", never fresh or stale
# ---------------------------------------------------------------------------

def _drop_cited(box: Home, rel: str) -> None:
    """Remove the `cited` key of one index item, as a non-Markdown collateral item has none (D3 of batch D)."""
    index_file = box.notebook / ".ragnart" / "index.json"
    index = json.loads(index_file.read_text(encoding="utf-8"))
    for item in index["items"]:
        if item["path"] == rel:
            item.pop("cited", None)
    index_file.write_text(json.dumps(index), encoding="utf-8")


def test_a_non_markdown_collateral_reads_not_tracked_and_is_not_stale(box):
    resources, _ = two_resources_and_a_summary()
    brief = [{
        "file": "brief.pdf", "label": "Collateral-1", "text": "%PDF-1.4 Alpha Resource-1\n",
        "updated_at": ts(11), "validated_at": ts(11),
    }]
    box.make_notebook(resources, brief)
    _drop_cited(box, "collateral/brief.pdf")

    assert plain_lines(box, cwd=box.notebook)[3] == "Collateral: 1 -- brief.pdf: committed · not tracked"


def test_a_resource_change_after_a_non_markdown_collateral_still_reads_not_tracked(box):
    resources, _ = two_resources_and_a_summary()
    resources[0]["updated_at"] = ts(12)
    brief = [{
        "file": "brief.pdf", "label": "Collateral-1", "text": "%PDF-1.4 Alpha Resource-1\n",
        "updated_at": ts(11), "validated_at": ts(11),
    }]
    box.make_notebook(resources, brief, changed_at=ts(12))
    _drop_cited(box, "collateral/brief.pdf")

    assert plain_lines(box, cwd=box.notebook)[3] == "Collateral: 1 -- brief.pdf: committed · not tracked"


def test_a_non_markdown_collateral_is_not_tracked_in_the_ansi_form_without_the_advisory_colour(box):
    resources, _ = two_resources_and_a_summary()
    brief = [{
        "file": "brief.pdf", "label": "Collateral-1", "text": "%PDF-1.4 Alpha\n",
        "updated_at": ts(11), "validated_at": ts(11),
    }]
    box.make_notebook(resources, brief)
    _drop_cited(box, "collateral/brief.pdf")

    out = render(box, cwd=box.notebook, fmt="ansi").stdout
    assert "not tracked" in out
    assert DIM not in out.split("Collateral")[1].splitlines()[0]


# ---------------------------------------------------------------------------
# The change time on the Resources row (E1) and remote drafts (E2, D92)
# ---------------------------------------------------------------------------

def add_drafts_map(root: Path, drafts: dict) -> None:
    """index["drafts"] as `ragnart observe` writes it: keys drafts/<file>, values target_modified_at and the rest."""
    index_path = root / ".ragnart" / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["drafts"] = drafts
    index_path.write_text(json.dumps(index), encoding="utf-8")
    settle(root)


def test_the_resources_row_shows_the_recorded_change_time_not_the_newest_resource(box):
    resources, collateral = two_resources_and_a_summary()  # the newest resource is updated at 10:00
    root = box.make_notebook(resources, collateral, changed_at=ts(9, 30))
    assert plain_lines(box, cwd=root)[2].startswith("Resources (updated: 2026-12-01 09:30Z): 2 -- ")


def test_without_a_recorded_change_time_the_row_falls_back_to_the_newest_resource(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=None)
    assert plain_lines(box, cwd=root)[2].startswith("Resources (updated: 2026-12-01 10:00Z): 2 -- ")


def test_a_notebook_that_never_had_a_resource_keeps_today_s_resources_row(box):
    root = box.make_notebook([], [], changed_at=None)
    assert plain_lines(box, cwd=root)[2] == (
        "Resources: 0 -- indexed: 0 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0"
    )


def test_an_empty_indexed_resource_is_counted_apart_in_the_resources_row(box):
    resources, collateral = two_resources_and_a_summary()
    resources[0]["chunk_count"] = 0
    resources[1]["chunk_count"] = 3
    root = box.make_notebook(resources, collateral, changed_at=ts(9, 30))
    assert "indexed: 2 (1 empty: no text was extracted) · pending: 0" in plain_lines(box, cwd=root)[2]


def test_a_resource_with_no_chunk_count_is_not_counted_empty(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(9, 30))
    line = plain_lines(box, cwd=root)[2]
    assert "indexed: 2 · pending: 0" in line and "empty" not in line


def test_the_json_form_carries_the_change_time_as_a_field_and_the_same_lines(box):
    resources, collateral = two_resources_and_a_summary()
    box.make_notebook(resources, collateral, changed_at=ts(10))
    data = json.loads(render(box, cwd=box.notebook, fmt="json").stdout)
    assert data["resources_changed_at"] == "2026-12-01T10:00:00Z"
    assert data["lines"] == plain_lines(box, cwd=box.notebook)
    assert data["lines"][2] == "Resources (updated: 2026-12-01 10:00Z): 2 -- indexed: 2 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0"


def test_the_json_form_has_no_change_time_field_when_there_is_none(box):
    root = box.make_notebook([], [], changed_at=None)
    data = json.loads(render(box, cwd=root, fmt="json").stdout)
    assert "resources_changed_at" not in data
    assert data["lines"][2] == "Resources: 0 -- indexed: 0 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0"


def test_a_remote_draft_fresh_when_its_target_is_not_older_than_the_change(box):
    resources, collateral = two_resources_and_a_summary()  # changed at 10:00
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "page.url", utc_epoch(9))  # the local mtime is older: it must not be used
    add_drafts_map(root, {"drafts/page.url": {"target_modified_at": "2026-12-01T11:40:00Z", "observed_at": ts(12)}})
    assert plain_lines(box, cwd=root)[4] == "Drafts: 1 -- page.url: fresh · updated 11:40Z"


def test_a_remote_draft_stale_when_its_target_is_older_than_the_change_even_if_the_file_is_newer(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "page.url", utc_epoch(11, 40))  # the local mtime is newer: it must not be used
    add_drafts_map(root, {"drafts/page.url": {"target_modified_at": "2026-12-01T09:15:00Z", "observed_at": ts(12)}})
    assert plain_lines(box, cwd=root)[4] == "Drafts: 1 -- page.url: stale · updated 09:15Z"


def test_a_remote_draft_with_no_entry_is_unknown_never_fresh_or_stale(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "page.url", utc_epoch(11, 40))
    assert plain_lines(box, cwd=root)[4] == "Drafts: 1 -- page.url: unknown · updated unknown"


def test_a_remote_draft_entry_without_a_target_time_is_unknown(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "page.url", utc_epoch(11, 40))
    add_drafts_map(root, {"drafts/page.url": {"target_version": "v9", "observed_at": ts(12)}})
    assert plain_lines(box, cwd=root)[4] == "Drafts: 1 -- page.url: unknown · updated unknown"


def test_a_resource_target_record_is_never_read_for_a_draft_row(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    index_path = root / ".ragnart" / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["items"][0]["target_modified_at"] = "2026-12-01T11:50:00Z"  # a commit's result on a resource, not a draft
    index_path.write_text(json.dumps(index), encoding="utf-8")
    settle(root)
    write_draft(root, "page.url", utc_epoch(9))
    assert plain_lines(box, cwd=root)[4] == "Drafts: 1 -- page.url: unknown · updated unknown"


def test_a_local_draft_is_still_judged_by_its_mtime_beside_a_remote_one(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "notes.md", utc_epoch(9, 15))
    write_draft(root, "page.url", utc_epoch(9))
    add_drafts_map(root, {"drafts/page.url": {"target_modified_at": "2026-12-01T11:40:00Z", "observed_at": ts(12)}})
    assert plain_lines(box, cwd=root)[4] == (
        "Drafts: 2 -- page.url: fresh · updated 11:40Z ‖ notes.md: stale · updated 09:15Z"
    )


def test_drafts_are_ordered_by_effective_time_and_unknown_ones_last(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "notes.md", utc_epoch(11))  # local, 11:00
    write_draft(root, "page.url", utc_epoch(9))  # remote, target 11:40 despite the older file
    write_draft(root, "ref.url", utc_epoch(12))  # no entry: unknown, sorted last whatever its mtime
    add_drafts_map(root, {"drafts/page.url": {"target_modified_at": "2026-12-01T11:40:00Z", "observed_at": ts(12)}})
    assert plain_lines(box, cwd=root)[4] == (
        "Drafts: 3 -- page.url: fresh · updated 11:40Z ‖ notes.md: fresh · updated 11:00Z ‖ "
        "ref.url: unknown · updated unknown"
    )


def test_a_remote_draft_is_compared_in_whole_epoch_seconds(box):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "same.url", utc_epoch(9))
    write_draft(root, "earlier.url", utc_epoch(9))
    add_drafts_map(root, {
        "drafts/same.url": {"target_modified_at": "2026-12-01T10:00:00Z", "observed_at": ts(12)},
        "drafts/earlier.url": {"target_modified_at": "2026-12-01T09:59:59Z", "observed_at": ts(12)},
    })
    assert plain_lines(box, cwd=root)[4] == (
        "Drafts: 2 -- same.url: fresh · updated 10:00Z ‖ earlier.url: stale · updated 09:59Z"
    )


@pytest.mark.skipif(sys.platform != "darwin", reason="the BSD stat branch needs BSD stat (macOS)")
def test_remote_drafts_on_the_bsd_branch_match_the_gnu_result(box, tmp_path):
    resources, collateral = two_resources_and_a_summary()
    root = box.make_notebook(resources, collateral, changed_at=ts(10))
    write_draft(root, "page.url", utc_epoch(9))
    write_draft(root, "ref.url", utc_epoch(12))
    add_drafts_map(root, {"drafts/page.url": {"target_modified_at": "2026-12-01T11:40:00Z", "observed_at": ts(12)}})
    env = bsd_env(box, tmp_path)
    proc = render_with_env(box, root, env)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines()[4] == (
        "Drafts: 2 -- page.url: fresh · updated 11:40Z ‖ ref.url: unknown · updated unknown"
    )
