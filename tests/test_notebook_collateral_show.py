"""
Tests for ragnart/notebook.py collateral_show and the `ragnart collateral show` command: every collateral item shown
in label order or the one chosen, each item's committed state from the index's content hash and outcome, the freshness
from the resource labels the items shown cite (whole words only, over all of them), the block of resources none of them
cites yet with their page URLs, the refusals, and the exit codes.

Every notebook is made under pytest's tmp_path with init, add and commit against a FakeRegistry; no live registry is
contacted. The CLI tests run with RAGNART_CONFIG unset, as the command needs no configuration.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from conftest import copy_test_catalogue
from ragnart import cli
from ragnart.hashing import hash_file
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import (
    NotebookError,
    add,
    collateral_show,
    commit,
    init,
    read_index,
    write_index,
)

PROJECT_NAME = "ACME-Q2"
REGISTRY = "home"


class FakeRegistry:
    """Stands in for RegistryClient: every upload completes at once, and its hash is held as the registry's."""

    def __init__(self) -> None:
        self.held: dict[str, str] = {}
        self._requests: dict[str, tuple[str, str]] = {}

    def publish_project(self, project_id, name, path=None, *, owner=None, tags=None):
        return {"published": True}

    def upsert_bytes(
        self, path, key, file_type, modified_at=None, *, owner=None, tag=None, project_id=None, metadata=None,
    ):
        _size, digest = hash_file(path)
        request_id = f"req-{len(self._requests) + 1}"
        self._requests[request_id] = (key, digest)
        return {"request_id": request_id, "status": "received"}

    def wait(self, request_id, timeout_seconds=90, poll_interval_seconds=2.0):
        key, digest = self._requests[request_id]
        self.held[key] = digest
        return {"status": "completed", "content_hash": digest, "admission_reason": None, "error": None}

    def items(self, project_id=None):
        prefix = f"ragnart://{project_id}/"
        return [{"key": k, "content_hash": d, "chunk_count": 1} for k, d in self.held.items() if k.startswith(prefix)]

    def delete(self, key):
        self.held.pop(key, None)
        return {"request_id": "req-delete", "status": "received"}


@dataclass
class Notebook:
    """An initialised notebook, the config add and commit read, the fake registry, and a folder of source files."""

    root: Path
    config: dict
    registry: FakeRegistry
    downloads: Path

    def add_resource(self, name: str, text: str, page_url: str | None = None) -> None:
        source = _write(self.downloads / name, text)
        fetched_at = "2026-12-01T10:00:00+00:00" if page_url else None
        add([str(source)], self.root, self.registry, self.config, page_url=page_url, fetched_at=fetched_at)

    def write_collateral(self, name: str, text: str, do_commit: bool = True) -> Path:
        path = _write(self.root / "collateral" / name, text)
        if do_commit:
            commit(self.root, self.registry, self.config)
        return path


def _write(path: Path, text: str) -> Path:
    """Write a text file, making its folder first, and return the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    """An initialised notebook on the ingestion host, with a separate admitted folder of source files outside it."""
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    secret = tmp_path / "nas.secret"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    config = {
        "db_base_path": str(tmp_path / "db"),
        "sources": copy_test_catalogue(),
        "registry": {"name": REGISTRY},
        "shared": {"owner": "test-owner", "nfs_roots": [str(crawl), str(downloads)]},
        "rag": {"nas_ingest": {"secrets": {"nas": str(secret)}}},
    }
    registry = FakeRegistry()
    init(PROJECT_NAME, crawl, registry, config)
    return Notebook(root=crawl / PROJECT_NAME, config=config, registry=registry, downloads=downloads)


def _two_resources_and_a_summary(nb: Notebook, summary: str) -> None:
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", summary)


# ---------------------------------------------------------------------------
# collateral_show
# ---------------------------------------------------------------------------

def test_a_committed_collateral_that_cites_every_resource_is_fresh(nb):
    _two_resources_and_a_summary(nb, "# Summary\nAlpha [Resource-1]. Beta [Resource-2].\n")

    view = collateral_show(nb.root)

    assert view["registry"] == REGISTRY
    assert view["name"] == PROJECT_NAME
    assert view["items"] == [
        {
            "label": "Collateral-1",
            "path": "collateral/summary.md",
            "committed": True,
            "text": "# Summary\nAlpha [Resource-1]. Beta [Resource-2].\n",
        }
    ]
    assert view["uncited"] == []


def test_an_edit_after_the_commit_is_uncommitted(nb):
    _two_resources_and_a_summary(nb, "Alpha [Resource-1]. Beta [Resource-2].\n")
    _write(nb.root / "collateral" / "summary.md", "Edited. Resource-1 Resource-2\n")

    [item] = collateral_show(nb.root)["items"]

    assert item["committed"] is False
    assert item["text"] == "Edited. Resource-1 Resource-2\n"


def test_an_item_whose_outcome_is_not_indexed_is_uncommitted(nb):
    _two_resources_and_a_summary(nb, "Resource-1 Resource-2\n")
    index = read_index(nb.root)
    for item in index["items"]:
        if item["label"] == "Collateral-1":
            item["outcome"] = "pending"
    write_index(nb.root, index)

    assert collateral_show(nb.root)["items"][0]["committed"] is False


def test_uncited_resources_make_it_stale_and_carry_their_text_and_page_url(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.add_resource("b.md", "beta launch\n", page_url="https://example.org/beta")
    nb.add_resource("c.md", "gamma launch\n")

    view = collateral_show(nb.root)

    assert view["uncited"] == [
        {"label": "Resource-2", "path": "resources/b.md", "url": "https://example.org/beta", "text": "beta launch\n"},
        {"label": "Resource-3", "path": "resources/c.md", "url": None, "text": "gamma launch\n"},
    ]


def test_a_stray_byte_is_replaced_and_a_binary_resource_has_no_text(nb):
    nb.add_resource("latin.md", "placeholder\n")
    nb.add_resource("binary.md", "placeholder\n")
    nb.write_collateral("summary.md", "Nothing cited yet.\n")
    (nb.root / "resources" / "latin.md").write_bytes(b"caf\xe9 launch\n")
    (nb.root / "resources" / "binary.md").write_bytes(b"%PDF\x00\x01binary")

    by_label = {row["label"]: row for row in collateral_show(nb.root)["uncited"]}

    assert by_label["Resource-1"]["text"] == "caf\ufffd launch\n"
    assert by_label["Resource-2"]["text"] is None


def test_a_label_is_cited_only_as_a_whole_word(nb):
    # Resource-23 in the text must not count as a citation of Resource-2.
    for number in range(1, 24):
        nb.add_resource(f"r{number:02d}.md", f"resource {number}\n")
    cited = " ".join(f"[Resource-{n}]" for n in range(1, 24) if n != 2)
    nb.write_collateral("summary.md", f"All but one: {cited}.\n")

    view = collateral_show(nb.root)

    assert "Resource-23" in view["items"][0]["text"]
    assert [r["label"] for r in view["uncited"]] == ["Resource-2"]


def test_a_provenance_of_another_format_gives_no_url(nb):
    nb.write_collateral("summary.md", "Nothing cited yet.\n")
    nb.add_resource("b.md", "beta\n", page_url="https://example.org/beta")
    provenance = nb.root / ".ragnart" / "provenance" / "Resource-1.json"
    provenance.write_text(provenance.read_text(encoding="utf-8").replace('"format": 1', '"format": 9'), encoding="utf-8")

    [uncited] = collateral_show(nb.root)["uncited"]

    assert uncited["url"] is None


def test_several_collateral_items_are_all_shown_in_label_order(nb):
    for number in range(1, 12):
        nb.write_collateral(f"c{number:02d}.md", f"text {number}\n")

    items = collateral_show(nb.root)["items"]

    # Label order is numeric: Collateral-2 comes before Collateral-10.
    assert [i["label"] for i in items] == [f"Collateral-{n}" for n in range(1, 12)]
    assert [i["text"] for i in items] == [f"text {n}\n" for n in range(1, 12)]


def test_a_resource_cited_by_any_shown_item_is_not_new(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.add_resource("c.md", "gamma launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")

    view = collateral_show(nb.root)

    assert [i["label"] for i in view["items"]] == ["Collateral-1", "Collateral-2"]
    assert [r["label"] for r in view["uncited"]] == ["Resource-3"]


def test_each_shown_item_has_its_own_committed_state(nb):
    nb.write_collateral("summary.md", "one\n")
    nb.write_collateral("briefing.md", "two\n")
    _write(nb.root / "collateral" / "briefing.md", "two, edited\n")

    items = collateral_show(nb.root)["items"]

    assert [(i["label"], i["path"], i["committed"]) for i in items] == [
        ("Collateral-1", "collateral/summary.md", True),
        ("Collateral-2", "collateral/briefing.md", False),
    ]


def test_a_chosen_item_is_shown_alone_and_its_staleness_is_its_own(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")

    view = collateral_show(nb.root, "Collateral-1")

    assert [i["label"] for i in view["items"]] == ["Collateral-1"]
    assert [r["label"] for r in view["uncited"]] == ["Resource-2"]


def test_a_collateral_item_is_chosen_by_label_or_by_path(nb):
    nb.write_collateral("summary.md", "one\n")
    nb.write_collateral("briefing.md", "two\n")
    labels = {i["path"]: i["label"] for i in read_index(nb.root)["items"]}

    [by_label] = collateral_show(nb.root, labels["collateral/briefing.md"])["items"]
    [by_path] = collateral_show(nb.root, "collateral/summary.md")["items"]

    assert by_label["text"] == "two\n"
    assert by_path["text"] == "one\n"


def test_an_unknown_label_is_refused(nb):
    nb.write_collateral("summary.md", "one\n")

    with pytest.raises(NotebookError, match="Collateral-9"):
        collateral_show(nb.root, "Collateral-9")


def test_a_notebook_without_collateral_is_refused(nb):
    nb.add_resource("a.md", "alpha\n")

    with pytest.raises(NotebookError, match="no committed collateral"):
        collateral_show(nb.root)


# ---------------------------------------------------------------------------
# `ragnart collateral show`
# ---------------------------------------------------------------------------

@pytest.fixture
def at(monkeypatch):
    """Run the CLI from a folder, with no configuration set: the command must not need one."""
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)

    def chdir(folder: Path) -> None:
        monkeypatch.chdir(folder)
        monkeypatch.setenv("PWD", str(folder))

    return chdir


def test_cli_prints_the_status_line_and_the_text_when_fresh(nb, at, capsys):
    _two_resources_and_a_summary(nb, "Alpha [Resource-1]. Beta [Resource-2].\n")
    at(nb.root / "resources")
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    lines = out.splitlines()
    assert lines[0] == f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from Collateral-1 · committed · fresh]"
    assert "Alpha [Resource-1]. Beta [Resource-2]." in out
    assert "Not yet in the collateral" not in out


def test_cli_prints_the_not_yet_block_when_stale(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.add_resource("b.md", "beta launch\n", page_url="https://example.org/beta")
    _write(nb.root / "collateral" / "summary.md", "Alpha [Resource-1], edited.\n")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show", "Collateral-1"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    assert out.splitlines()[0] == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from Collateral-1 · uncommitted · stale (1 new resources)]"
    )
    block = out[out.index("## Not yet in the collateral (1 resources)"):]
    assert "Resource-2 — resources/b.md — https://example.org/beta" in block
    assert "beta launch" in block


def test_cli_one_item_output_is_exact(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "# Summary\nAlpha [Resource-1].")
    nb.add_resource("b.md", "beta launch\n", page_url="https://example.test/beta")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from Collateral-1 · committed · stale (1 new resources)]\n"
        "\n"
        "# Summary\n"
        "Alpha [Resource-1].\n"
        "\n"
        "## Not yet in the collateral (1 resources)\n"
        "\n"
        "### Resource-2 — resources/b.md — https://example.test/beta\n"
        "\n"
        "beta launch\n"
    )


def test_cli_shows_several_collateral_items_with_the_union_staleness(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.add_resource("c.md", "gamma launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")
    _write(nb.root / "collateral" / "briefing.md", "Beta [Resource-2], edited.\n")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from Collateral-1 · committed · stale (1 new resources)]\n"
        "\n"
        "Alpha [Resource-1].\n"
        "\n"
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from Collateral-2 · uncommitted · stale (1 new resources)]\n"
        "\n"
        "Beta [Resource-2], edited.\n"
        "\n"
        "## Not yet in the collateral (1 resources)\n"
        "\n"
        "### Resource-3 — resources/c.md\n"
        "\n"
        "gamma launch\n"
    )


def test_a_collateral_file_never_committed_is_not_shown(nb):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    _write(nb.root / "collateral" / "draft.md", "Not committed yet.\n")

    view = collateral_show(nb.root)

    assert [item["label"] for item in view["items"]] == ["Collateral-1"]


def test_a_rule_inside_a_collateral_text_is_printed_as_text(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.write_collateral("summary.md", "Part one [Resource-1].\n\n---\n\nPart two.\n")
    nb.write_collateral("briefing.md", "Briefing [Resource-1].\n")
    at(nb.root)
    capsys.readouterr()

    assert cli.main(["collateral", "show"]) == cli.EXIT_OK
    out = capsys.readouterr().out
    assert out.count("[ragnart · ") == 2
    assert out.splitlines().count("---") == 1


def test_cli_several_items_citing_every_resource_between_them_are_fresh(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    status_lines = [line for line in out.splitlines() if line.startswith("[ragnart ·")]
    assert status_lines == [
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from Collateral-1 · committed · fresh]",
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from Collateral-2 · committed · fresh]",
    ]
    assert "Not yet in the collateral" not in out


def test_cli_a_label_shows_that_item_alone(nb, at, capsys):
    nb.add_resource("a.md", "alpha launch\n")
    nb.add_resource("b.md", "beta launch\n")
    nb.write_collateral("summary.md", "Alpha [Resource-1].\n")
    nb.write_collateral("briefing.md", "Beta [Resource-2].\n")
    at(nb.root)
    capsys.readouterr()

    code = cli.main(["collateral", "show", "Collateral-2"])

    out = capsys.readouterr().out
    assert code == cli.EXIT_OK
    assert out.splitlines()[0] == (
        f"[ragnart · {REGISTRY} · {PROJECT_NAME} · summary from Collateral-2 · committed · stale (1 new resources)]"
    )
    assert "---" not in out.splitlines()
    assert "Collateral-1" not in out
    assert "### Resource-1 — resources/a.md" in out


@pytest.mark.parametrize("argv", [["collateral", "show"], ["collateral", "show", "Collateral-9"]])
def test_cli_exits_1_with_no_collateral_or_an_unknown_label(nb, at, capsys, argv):
    at(nb.root)

    code = cli.main(argv)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "ragnart: refused:" in capsys.readouterr().err


def test_cli_exits_1_outside_a_notebook(tmp_path, at, capsys):
    at(tmp_path)

    code = cli.main(["collateral", "show"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "not inside a ragnart project" in captured.err
    assert "RAGNART_CONFIG" not in captured.err


def test_collateral_show_takes_no_config_flag():
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["collateral", "show", "--config", "x.yaml"])

    assert exc.value.code == 2
