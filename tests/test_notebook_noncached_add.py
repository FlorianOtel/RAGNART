"""
Tests of `ragnart add --non-cached` (D100, decision C): a pointer resource per origin, holding its URI, with no copy.

The notebook is a FakeRegistry notebook (notebook_fakes). Origins are URIs the configuration's connectors claim (the
web connector for https, the built-in file connector for file://); nothing is fetched here: the first fetch is commit's
(step 8). pytest's tmp_path lies under the system temporary folder, so notebook._temp_roots is monkeypatched. Placeholders
only: example.test hosts.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart import cli, notebook
from ragnart.hashing import hash_file
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import CACHE_NON_CACHED, NotebookError, add_non_cached, provenance_path, read_index

LINK = "https://example.test/a"
TITLE = "Quarterly report"
ACCESSED = "2026-12-01T10:00:00+00:00"


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    notebook_ = make_notebook(tmp_path, monkeypatch)
    monkeypatch.setattr(notebook, "_temp_roots", lambda: ())
    return notebook_


def _items(root: Path) -> list[dict]:
    return read_index(root)["items"]


def _item(root: Path, rel: str) -> dict:
    return next(item for item in _items(root) if item["path"] == rel)


def _provenance(root: Path, label: str) -> dict:
    import json

    return json.loads(provenance_path(root, label).read_text(encoding="utf-8"))


# -- a URI target ----------------------------------------------------------------------------------------------------

def test_a_uri_becomes_a_pointer_named_from_its_slug_with_no_copy(nb):
    result = add_non_cached([LINK], nb.root, nb.registry, nb.config, no_commit=True, title=TITLE, accessed_at=ACCESSED)

    assert result["commit"] is None
    pointer = nb.root / "resources" / "example-test-a.ptr"
    assert pointer.read_text(encoding="utf-8") == f"{LINK}\n"
    assert result["copies"] == [
        {"path": "resources/example-test-a.ptr", "label": "Resource-1", "outcome": "pending", "reason": None},
    ]
    item = _item(nb.root, "resources/example-test-a.ptr")
    assert item["cache"] == CACHE_NON_CACHED
    assert item["pointer_hash"] == hash_file(str(pointer))[1]
    assert item["content_hash"] is None
    assert item["outcome"] == "pending"
    assert item["key"].endswith("resources/example-test-a.ptr")
    assert "refresh_uri" not in item


def test_the_provenance_of_a_uri_pointer_is_its_external_origin(nb):
    add_non_cached([LINK], nb.root, nb.registry, nb.config, no_commit=True, title=TITLE, accessed_at=ACCESSED)

    record = _provenance(nb.root, "Resource-1")
    origin = record["origins"][0] if "origins" in record else record["origin"]
    assert origin["kind"] == "external"
    assert origin["uri"] == LINK
    assert origin["title"] == TITLE
    assert origin["accessed_at"] == ACCESSED


def test_a_uri_already_held_is_already_present_and_adds_no_pointer(nb):
    add_non_cached([LINK], nb.root, nb.registry, nb.config, no_commit=True)

    result = add_non_cached([LINK], nb.root, nb.registry, nb.config, no_commit=True)

    assert result["copies"][0]["outcome"] == "already present"
    assert result["copies"][0]["label"] == "Resource-1"
    assert [item["path"] for item in _items(nb.root)] == ["resources/example-test-a.ptr"]


def test_the_same_uri_twice_in_one_add_gives_one_pointer(nb):
    result = add_non_cached([LINK, LINK], nb.root, nb.registry, nb.config, no_commit=True)

    outcomes = [row["outcome"] for row in result["copies"]]
    assert outcomes == ["pending", "already present"]
    assert len(_items(nb.root)) == 1


def test_a_uri_no_connector_claims_is_refused_before_anything_is_written(nb):
    nb.config["web_connector"] = {"hosts": [], "exclude_hosts": []}

    with pytest.raises(NotebookError, match=r"unsupported item type: no connector claims https://example.test/a"):
        add_non_cached([LINK], nb.root, nb.registry, nb.config, no_commit=True)

    assert _items(nb.root) == []
    assert not (nb.root / "resources" / "example-test-a.ptr").exists()


# -- a file target ---------------------------------------------------------------------------------------------------

def test_a_file_becomes_a_pointer_to_its_file_uri_named_after_the_file(nb):
    source = write_text(nb.downloads / "plan.docx", "not really a docx\n")

    add_non_cached([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

    pointer = nb.root / "resources" / "plan.docx.ptr"
    expected = Path(os.path.abspath(source)).as_uri()
    assert pointer.read_text(encoding="utf-8") == f"{expected}\n"
    item = _item(nb.root, "resources/plan.docx.ptr")
    assert item["cache"] == CACHE_NON_CACHED
    assert item["pointer_hash"] == hash_file(str(pointer))[1]
    assert not (nb.root / "resources" / "plan.docx").exists()


def test_a_second_file_with_the_same_name_gets_a_numbered_pointer(nb):
    first = write_text(nb.downloads / "one" / "a.md", "one\n")
    second = write_text(nb.downloads / "two" / "a.md", "two\n")

    add_non_cached([str(first), str(second)], nb.root, nb.registry, nb.config, no_commit=True)

    assert {item["path"] for item in _items(nb.root)} == {
        "resources/a.md.ptr", "resources/a.md-2.ptr",
    }


def test_a_folder_is_refused_one_pointer_per_origin(nb):
    folder = nb.downloads / "notes"
    folder.mkdir()

    with pytest.raises(NotebookError, match=r"^--non-cached takes files and URIs, one pointer per origin$"):
        add_non_cached([str(folder)], nb.root, nb.registry, nb.config, no_commit=True)


def test_an_inbox_item_is_refused_because_its_original_does_not_last(nb):
    item = write_text(nb.root / "inbox" / "kept.md", "kept\n")

    with pytest.raises(NotebookError, match=r"is in inbox/, which does not last; add it cached"):
        add_non_cached([str(item)], nb.root, nb.registry, nb.config, no_commit=True)
    assert _items(nb.root) == []


def test_a_file_in_a_temporary_folder_is_refused(nb, monkeypatch):
    source = write_text(nb.downloads / "scratch.md", "scratch\n")
    monkeypatch.setattr(notebook, "_temp_roots", lambda: (str(nb.downloads.resolve()),))

    with pytest.raises(NotebookError, match=r"is in a temporary folder, which does not last; add it cached"):
        add_non_cached([str(source)], nb.root, nb.registry, nb.config, no_commit=True)


def test_a_file_the_filesystem_source_does_not_admit_is_a_refused_row(nb, monkeypatch):
    source = write_text(nb.downloads / "secret.md", "x\n")
    monkeypatch.setattr(notebook, "filesystem_path_refusal", lambda path, config, **kwargs: "denied real path")

    result = add_non_cached([str(source)], nb.root, nb.registry, nb.config, no_commit=True)

    assert result["copies"][0]["outcome"] == "refused"
    assert "does not admit it (denied real path)" in result["copies"][0]["reason"]
    assert _items(nb.root) == []


def test_a_missing_target_is_refused(nb):
    with pytest.raises(NotebookError, match=r"does not exist"):
        add_non_cached([str(nb.downloads / "nothere.md")], nb.root, nb.registry, nb.config, no_commit=True)


# -- commit and the CLI ----------------------------------------------------------------------------------------------

def test_a_plain_commit_after_add_non_cached_never_uploads_the_pointer_bytes(nb):
    result = add_non_cached([LINK], nb.root, nb.registry, nb.config, no_commit=False)

    assert result["commit"] is not None
    key = _item(nb.root, "resources/example-test-a.ptr")["key"]
    assert key not in nb.registry.upserts


def test_outside_a_notebook_non_cached_is_a_usage_error(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    code = cli.main(["add", "--non-cached", "--no-commit", LINK])

    assert code == 2
    assert capsys.readouterr().err == "ragnart: error: --non-cached goes only inside a notebook\n"


def test_the_cli_adds_a_uri_as_a_pointer(nb, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: nb.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: nb.registry)
    monkeypatch.setattr(cli, "resolve_config_path", lambda *args, **kwargs: tmp_path / "ragnart.yaml")
    monkeypatch.chdir(nb.root)

    code = cli.main(["add", "--non-cached", "--no-commit", "--title", TITLE, LINK])

    assert code == 0
    assert (nb.root / "resources" / "example-test-a.ptr").exists()
    assert "resources/example-test-a.ptr" in capsys.readouterr().out


@pytest.mark.parametrize("flag", ["--origin", "--page-url", "--parent", "--primary"])
def test_the_cli_refuses_a_conflicting_flag(nb, tmp_path, monkeypatch, flag, capsys):
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: nb.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: nb.registry)
    monkeypatch.setattr(cli, "resolve_config_path", lambda *args, **kwargs: tmp_path / "ragnart.yaml")
    monkeypatch.chdir(nb.root)
    extra = [flag, "https://example.test/x"] if flag != "--primary" else [flag]
    if flag == "--page-url":
        extra += ["--fetched-at", ACCESSED]

    code = cli.main(["add", "--non-cached", "--no-commit", *extra, LINK])

    assert code == 1
    assert "--non-cached is its own route for a file or URI: give it alone, not with " + flag in capsys.readouterr().err
    assert _items(nb.root) == []
