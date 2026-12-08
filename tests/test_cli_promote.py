"""
Tests for the D69 command-line surface of `ragnart promote <drafts/file> [--as NAME] [--replace]`: the output lines and
exit codes of success, a promote again onto the same file with --replace, a refused draft path, a missing file, an
existing collateral file without --replace, --replace, the format-check refusal (with its findings), and the commit lock (exit
75). The text is the text the command really printed in a scratch notebook; the notebook is ACME-Q2 on a FakeRegistry
(notebook_fakes), and the configuration is a dict, so no ragnart.yaml and no live registry are read. Placeholders only.
"""

from __future__ import annotations

import multiprocessing
import time

import pytest

from notebook_fakes import Notebook, make_notebook, write_text
from ragnart import cli
from ragnart.endpoint_client import RegistryError
from ragnart.lock import ENV_HOLDERS, EXIT_LOCK_HELD
from ragnart.notebook import acquire_commit_lock

URL = "https://example.org/zorblax/zorblax-tide-tables"
# The link target a copy takes: its local file, from collateral/ (D78). The page URL is only provenance.
LOCAL = "../resources/a.md"
DRAFT = f"# Launch notes\n\nTides per [Resource-1]({LOCAL}).\n"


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


def test_promote_again_with_replace_prints_replacing_with_the_same_label_and_exits_zero(nb, capsys):
    draft = _draft(nb)
    cli.main(["promote", "drafts/launch-notes.md"])
    capsys.readouterr()
    draft.write_text(DRAFT + "\nA new line.\n", encoding="utf-8")

    code = cli.main(["promote", "drafts/launch-notes.md", "--replace"])

    assert code == cli.EXIT_OK
    assert capsys.readouterr().out == (
        "promoted drafts/launch-notes.md → collateral/launch-notes.md (Collateral-1), replacing the previous file\n"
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


def test_promote_again_without_replace_is_refused_with_exit_one(nb, capsys):
    _draft(nb)
    cli.main(["promote", "drafts/launch-notes.md"])
    capsys.readouterr()

    code = cli.main(["promote", "drafts/launch-notes.md"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err == (
        "ragnart: refused: collateral/launch-notes.md already exists; use --replace to overwrite it\n"
    )


def test_existing_collateral_is_refused_without_replace(nb, capsys):
    write_text(nb.root / "collateral" / "pricing.md", "Hand summary.\n")
    _draft(nb, text=f"Pricing per [Resource-1]({LOCAL}).\n", name="pricing.md")

    code = cli.main(["promote", "drafts/pricing.md"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert captured.out == ""
    assert captured.err == (
        "ragnart: refused: collateral/pricing.md already exists; use --replace to overwrite it\n"
    )
    assert (nb.root / "collateral" / "pricing.md").read_text(encoding="utf-8") == "Hand summary.\n"


def test_replace_overwrites_the_existing_collateral_and_exits_zero(nb, capsys):
    write_text(nb.root / "collateral" / "pricing.md", "Hand summary.\n")
    _draft(nb, text=f"Pricing per [Resource-1]({LOCAL}).\n", name="pricing.md")

    code = cli.main(["promote", "drafts/pricing.md", "--replace"])

    captured = capsys.readouterr()
    assert code == cli.EXIT_OK
    assert captured.out == (
        "promoted drafts/pricing.md → collateral/pricing.md (Collateral-1), replacing the previous file\n"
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
        "  line 6: Resource-1 → [Resource-1](../resources/a.md) "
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


def _registry_fault(nb: Notebook, monkeypatch, kind: str) -> None:
    """Make the one-file upload of a promote fail as a refused request (`failed`) or stay unconfirmed (`pending`)."""
    if kind == "failed":
        def failing_upsert(*_args, **_kwargs):
            raise RegistryError(422, "the registry does not take this file type")

        monkeypatch.setattr(nb.registry, "upsert_bytes", failing_upsert)
    else:
        wait = nb.registry.wait

        def late_wait(request_id, *args, **kwargs):
            wait(request_id, *args, **kwargs)
            raise TimeoutError("the registry did not finish within 90 seconds")

        monkeypatch.setattr(nb.registry, "wait", late_wait)


def test_a_promote_the_registry_does_not_take_says_so_with_the_reason_and_exits_one(nb, monkeypatch, capsys):
    _draft(nb)
    _registry_fault(nb, monkeypatch, "failed")

    code = cli.main(["promote", "drafts/launch-notes.md"])

    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert lines[0].startswith(
        "not promoted drafts/launch-notes.md → collateral/launch-notes.md "
        "(the registry did not take the snapshot: "
    )
    assert "does not take this file type" in lines[0]
    assert lines[0].endswith("; nothing was kept)")
    assert "the format check" not in captured.out
    assert not (nb.root / "collateral" / "launch-notes.md").exists()


def test_a_promote_the_registry_does_not_confirm_in_time_says_so_and_exits_one(nb, monkeypatch, capsys):
    _draft(nb)
    _registry_fault(nb, monkeypatch, "pending")

    code = cli.main(["promote", "drafts/launch-notes.md"])

    captured = capsys.readouterr()
    lines = captured.out.splitlines()
    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert lines[0] == (
        "not promoted drafts/launch-notes.md → collateral/launch-notes.md (the registry did not confirm the upload in "
        "time; the collateral file is put back, and the next `ragnart commit` settles the index)"
    )
    assert any(line.startswith("Collateral-1  pending  collateral/launch-notes.md") for line in lines)
    assert "the format check" not in captured.out
    assert not (nb.root / "collateral" / "launch-notes.md").exists()
