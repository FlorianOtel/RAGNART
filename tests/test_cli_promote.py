"""
Tests for the D69 command-line surface of `ragnart promote <drafts/file> [--as NAME] [--replace]`: the output lines and
exit codes of success, re-promote, a refused draft path, a missing file, a re-promote with a different --as, an existing
collateral file without --replace, --replace, the format-check refusal (with its findings), and the commit lock (exit
75). The text is the text the command really printed in a scratch notebook; the notebook is ACME-Q2 on a FakeRegistry
(notebook_fakes), and the configuration is a dict, so no ragnart.yaml and no live registry are read. Placeholders only.
"""

from __future__ import annotations

import multiprocessing
import time

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart import cli
from ragnart.lock import ENV_HOLDERS, EXIT_LOCK_HELD
from ragnart.notebook import acquire_commit_lock

URL = "https://example.org/zorblax/zorblax-tide-tables"
DRAFT = f"# Launch notes\n\nTides per [Resource-1]({URL}).\n"


def _holder_child(project_root: str, ready) -> None:
    """Child process body: take the notebook's commit lock, announce it, and keep holding it until terminated."""
    acquire_commit_lock(project_root)
    ready.set()
    time.sleep(60)


@pytest.fixture
def nb(tmp_path, monkeypatch) -> Notebook:
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    notebook = make_notebook(tmp_path, monkeypatch)
    notebook.add_resource("a.md", "alpha\n", page_url=URL)
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: notebook.config)
    monkeypatch.setattr(cli, "build_registry_client", lambda config: notebook.registry)
    monkeypatch.chdir(notebook.root)
    return notebook


def _draft(nb: Notebook, text: str = DRAFT, name: str = "launch-notes.md"):
    return write_text(nb.root / "drafts" / name, text)


def test_first_promote_prints_the_promoted_line_and_the_commit_summary_and_exits_zero(nb, capsys):
    _draft(nb)

    code = cli.main(["promote", "drafts/launch-notes.md"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    assert captured.out == (
        "promoted drafts/launch-notes.md → collateral/launch-notes.md (Collateral-1)\n"
        "Collateral-1  indexed  collateral/launch-notes.md\n"
        "commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0\n"
    )
    assert captured.err == ""


def test_re_promote_prints_re_promoted_with_the_same_label_and_exits_zero(nb, capsys):
    draft = _draft(nb)
    cli.main(["promote", "drafts/launch-notes.md"])
    capsys.readouterr()
    draft.write_text(DRAFT + "\nA new line.\n", encoding="utf-8")

    code = cli.main(["promote", "drafts/launch-notes.md"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        "re-promoted drafts/launch-notes.md → collateral/launch-notes.md (Collateral-1)\n"
        "Collateral-1  indexed  collateral/launch-notes.md\n"
        "commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0\n"
    )


def test_a_path_that_is_not_under_drafts_is_refused_with_exit_one(nb, capsys):
    write_text(nb.root / "collateral" / "x.md", "text\n")

    code = cli.main(["promote", "collateral/x.md"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err == "ragnart: refused: collateral/x.md is not under drafts/\n"
    assert not (nb.root / "collateral" / "launch-notes.md").exists()


def test_a_missing_draft_is_refused_with_exit_one(nb, capsys):
    code = cli.main(["promote", "drafts/nope.md"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err == "ragnart: refused: drafts/nope.md does not exist\n"


def test_a_re_promote_with_a_different_as_is_refused_with_exit_one(nb, capsys):
    _draft(nb)
    cli.main(["promote", "drafts/launch-notes.md"])
    capsys.readouterr()

    code = cli.main(["promote", "drafts/launch-notes.md", "--as", "other.md"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err == (
        "ragnart: refused: drafts/launch-notes.md was already promoted as collateral/launch-notes.md; "
        "re-promote it with that name, or omit --as\n"
    )


def test_existing_collateral_not_from_this_draft_is_refused_without_replace(nb, capsys):
    write_text(nb.root / "collateral" / "pricing.md", "Hand summary.\n")
    _draft(nb, text=f"Pricing per [Resource-1]({URL}).\n", name="pricing.md")

    code = cli.main(["promote", "drafts/pricing.md"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err == (
        "ragnart: refused: collateral/pricing.md already exists and was not promoted from drafts/pricing.md; "
        "use --replace to overwrite it\n"
    )
    assert (nb.root / "collateral" / "pricing.md").read_text(encoding="utf-8") == "Hand summary.\n"


def test_replace_overwrites_the_existing_collateral_and_exits_zero(nb, capsys):
    write_text(nb.root / "collateral" / "pricing.md", "Hand summary.\n")
    _draft(nb, text=f"Pricing per [Resource-1]({URL}).\n", name="pricing.md")

    code = cli.main(["promote", "drafts/pricing.md", "--replace"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    assert captured.out == (
        "promoted drafts/pricing.md → collateral/pricing.md (Collateral-1)\n"
        "Collateral-1  indexed  collateral/pricing.md\n"
        "commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0\n"
    )
    assert captured.err == ""


def test_as_names_the_collateral_file_on_the_promoted_line(nb, capsys):
    _draft(nb)

    code = cli.main(["promote", "drafts/launch-notes.md", "--as", "zorblax-summary.md"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out.startswith(
        "promoted drafts/launch-notes.md → collateral/zorblax-summary.md (Collateral-1)\n"
    )


def test_a_format_refusal_prints_the_findings_and_exits_one_and_keeps_nothing(nb, capsys):
    _draft(nb, text="# Launch notes\n\nTides per Resource-1.\n")

    code = cli.main(["promote", "drafts/launch-notes.md"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == (
        "not promoted drafts/launch-notes.md → collateral/launch-notes.md "
        "(the format check refused the snapshot; nothing was kept)\n"
        "-  format refused  collateral/launch-notes.md\n"
        "  line 6: Resource-1 → [Resource-1](https://example.org/zorblax/zorblax-tide-tables) "
        "(bare label: every label is a link)\n"
        "commit ACME-Q2: indexed 0, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 1\n"
    )
    assert captured.err == ""
    assert not (nb.root / "collateral" / "launch-notes.md").exists()


def test_a_promote_that_finds_the_commit_lock_held_exits_75_and_names_the_holder(nb, capsys):
    _draft(nb)
    ctx = multiprocessing.get_context("fork")
    ready = ctx.Event()
    child = ctx.Process(target=_holder_child, args=(str(nb.root), ready))
    child.start()
    try:
        assert ready.wait(timeout=10), "holder child did not take the commit lock in time"
        with pytest.raises(SystemExit) as held:
            cli.main(["promote", "drafts/launch-notes.md"])
    finally:
        child.terminate()
        child.join(timeout=10)

    assert held.value.code == EXIT_LOCK_HELD
    err = capsys.readouterr().err
    assert "another writer holds the ingestion lock" in err
    assert f"pid {child.pid} on " in err
    assert not (nb.root / "collateral" / "launch-notes.md").exists()


def test_promote_outside_a_notebook_is_refused_with_exit_one(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    # Like commit, promote reads the configuration first; the notebook check then refuses the folder.
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: {})
    monkeypatch.chdir(tmp_path)

    code = cli.main(["promote", "drafts/launch-notes.md"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "not inside a ragnart project" in capsys.readouterr().err
