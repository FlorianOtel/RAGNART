"""
CLI-level tests of the rows `ragnart add` prints when CF-8 matches a file and a commit runs after it (smoke-fix-2).

A file that CF-8 matches (already present, origin added) is printed as its add row, with the label named, and the
commit that follows does not submit the resource again: it counts it unchanged or does not run. The notebook is a
FakeRegistry notebook (notebook_fakes); no ragnart.yaml and no live registry are read.
"""

from __future__ import annotations

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart import cli, inbox
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import commit, page_origin, read_index

URL = "https://example.test/report"
NEW_URL = "https://example.test/other"
FETCHED = "2026-12-01T10:00:00+00:00"


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    notebook = make_notebook(tmp_path, monkeypatch)
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: notebook.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: notebook.registry)
    monkeypatch.chdir(notebook.root)
    return notebook


def _dropped(nb: Notebook, name: str, text: str, origin_url: str) -> str:
    path = write_text(nb.root / ".ragnart" / "dropped" / name, text)
    inbox.write_sidecar(
        inbox.dropped_sidecar_path(nb.root, name),
        inbox.new_dropped_sidecar(f"resources/{name}", [page_origin(origin_url, FETCHED)], "Resource-1", FETCHED),
    )
    return str(path)


def _lines(out: str) -> list[str]:
    return out.splitlines()


def test_a_plain_add_of_an_outside_file_with_the_same_uri_and_bytes_prints_already_present_and_no_upload(nb, capsys):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.items())
    source = write_text(nb.downloads / "a.md", "alpha\n")
    capsys.readouterr()

    code = cli.main(["add", str(source), "--page-url", URL, "--fetched-at", FETCHED])

    assert code == cli.EXIT_OK
    lines = _lines(capsys.readouterr().out)
    assert lines[0] == "Resource-1  already present  resources/a.md"
    assert lines[1].startswith("commit ")
    assert ": indexed 0, " in lines[1]
    assert len(nb.registry.items()) == uploads


def test_a_keep_of_an_inbox_item_with_the_same_uri_and_bytes_prints_already_present_and_no_upload(nb, capsys):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.items())
    write_text(nb.root / "inbox" / "again.md", "alpha\n")
    inbox.write_sidecar(
        inbox.inbox_sidecar_path(nb.root, "again.md"),
        inbox.new_inbox_sidecar("inbox/again.md", page_origin(URL, FETCHED), None, FETCHED),
    )
    capsys.readouterr()

    code = cli.main(["add", str(nb.root / "inbox" / "again.md")])

    assert code == cli.EXIT_OK
    lines = _lines(capsys.readouterr().out)
    assert lines[0] == (
        "Resource-1  already present  resources/again.md  [same URI and bytes as Resource-1 (resources/a.md)]"
    )
    assert ": indexed 0, " in lines[1]
    assert len(nb.registry.items()) == uploads


def test_a_restore_with_the_same_uri_and_bytes_prints_already_present_and_no_upload(nb, capsys):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.items())
    path = _dropped(nb, "again.md", "alpha\n", URL)
    capsys.readouterr()

    code = cli.main(["add", path])

    assert code == cli.EXIT_OK
    lines = _lines(capsys.readouterr().out)
    assert lines[0] == (
        "Resource-1  already present  resources/again.md  [same URI and bytes as Resource-1 (resources/a.md)]"
    )
    assert ": indexed 0, " in lines[1]
    assert len(nb.registry.items()) == uploads


def test_a_restore_of_the_same_bytes_under_a_new_uri_prints_origin_added_and_no_upload(nb, capsys):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.items())
    path = _dropped(nb, "again.md", "alpha\n", NEW_URL)
    capsys.readouterr()

    code = cli.main(["add", path])

    assert code == cli.EXIT_OK
    lines = _lines(capsys.readouterr().out)
    assert lines[0] == "Resource-1  origin added  resources/again.md  [same bytes as Resource-1 (resources/a.md)]"
    assert ": indexed 0, " in lines[1]
    assert len(nb.registry.items()) == uploads


def test_a_restore_with_the_same_uri_and_new_bytes_prints_updated_and_the_commit_reuploads_it(nb, capsys):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.upserts)
    path = _dropped(nb, "again.md", "alpha, revised\n", URL)
    capsys.readouterr()

    code = cli.main(["add", path])

    assert code == cli.EXIT_OK
    lines = _lines(capsys.readouterr().out)
    assert lines[0] == "Resource-1  updated  resources/again.md  [same URI as Resource-1 (resources/a.md)]"
    assert lines[1] == "Resource-1  indexed  resources/a.md"
    assert ": indexed 1, " in lines[2]
    assert len(nb.registry.upserts) == uploads + 1


def test_an_add_with_the_same_page_url_and_new_bytes_prints_updated_and_the_commit_reuploads_it(nb, capsys):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.upserts)
    source = write_text(nb.downloads / "again.md", "alpha, revised\n")
    capsys.readouterr()

    code = cli.main(["add", str(source), "--page-url", URL, "--fetched-at", FETCHED])

    assert code == cli.EXIT_OK
    lines = _lines(capsys.readouterr().out)
    assert lines[0] == "Resource-1  updated  resources/again.md  [same URI as Resource-1 (resources/a.md)]"
    assert lines[1] == "Resource-1  indexed  resources/a.md"
    assert ": indexed 1, " in lines[2]
    assert len(nb.registry.upserts) == uploads + 1


def test_an_add_of_a_recaptured_unchanged_page_at_a_new_fetch_time_prints_already_present_and_no_upload(nb, capsys):
    text = f'---\ntitle: "Report"\nurl: "{URL}"\nfetched_at: "{FETCHED}"\n---\n\nalpha\n'
    nb.add_resource("a.md", text, page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.items())
    later = f'---\ntitle: "Report"\nurl: "{URL}"\nfetched_at: "2026-12-05T09:00:00+00:00"\n---\n\nalpha\n'
    source = write_text(nb.downloads / "again.md", later)
    capsys.readouterr()

    code = cli.main(["add", str(source), "--page-url", URL, "--fetched-at", "2026-12-05T09:00:00+00:00"])

    assert code == cli.EXIT_OK
    lines = _lines(capsys.readouterr().out)
    reason = "same URI and normalised text as Resource-1 (resources/a.md)"
    assert lines[0] == f"Resource-1  already present  resources/again.md  [{reason}]"
    assert len(nb.registry.items()) == uploads


def test_a_restore_with_the_same_uri_and_a_new_extension_prints_updated_and_the_commit_removes_the_old_file(nb, capsys):
    nb.add_resource("a.md", "alpha\n", page_url=URL)
    commit(nb.root, nb.registry, nb.config)
    uploads = len(nb.registry.upserts)
    old_key = next(item["key"] for item in read_index(nb.root)["items"])
    path = _dropped(nb, "again.txt", "alpha, revised\n", URL)
    capsys.readouterr()

    code = cli.main(["add", path])

    assert code == cli.EXIT_OK
    lines = _lines(capsys.readouterr().out)
    assert lines[0] == "Resource-1  updated  resources/again.txt  [same URI as Resource-1 (resources/a.md)]"
    assert lines[1] == "Resource-1  indexed  resources/again.txt"
    assert lines[2] == "-  removed  resources/a.md"
    assert ": indexed 1, " in lines[3]
    assert len(nb.registry.upserts) == uploads + 1
    assert old_key not in nb.registry.held
