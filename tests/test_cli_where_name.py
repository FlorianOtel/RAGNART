"""
Tests for `ragnart where <name> [@<registry>]` and the bare `where` grounding line (v0.4b NB-B10).

`where <name>` asks the named registry's GET /v1/projects (through the client card, as `ragnart search` does) and
matches the name on the client side. The folder is shown when the row's source is this host's filesystem source and the
folder is a notebook here; otherwise the folder line says it is not on this host and the grounding is strict.

No test reaches the network: search_client.TRANSPORT_FOR_TESTS is a fake registry (tests/client_fixtures.py). The host
configuration is a stub: its registry is 'aws' and its catalogue is the test catalogue.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from client_fixtures import (
    AWS_URL,
    SECRET_AWS,
    FakeRegistries,
    install,
    make_card,
    projects_body,
    standard_table,
)
from conftest import copy_test_catalogue
from ragnart import cli
from ragnart.config import ConfigError
from ragnart.schema import SOURCE_ID_NAS

OTHER_SOURCE = "other-host-source"
NOTEBOOK_NAME = "ACME-Q2"


def _notebook(root: Path, grounding: str = "open", registry: str = "aws", extra: str = "") -> Path:
    """A real notebook folder at `root`: marker with the grounding (and `extra` lines), a valid index, the folders."""
    (root / ".ragnart" / "provenance").mkdir(parents=True)
    for sub in ("resources", "collateral", "inbox"):
        (root / sub).mkdir()
    (root / ".ragnart" / "project.toml").write_text(
        f'format = 1\nname = "{NOTEBOOK_NAME}"\nid = "11111111-2222-3333-4444-555555555555"\n'
        f'grounding = "{grounding}"\n{extra}',
        encoding="utf-8",
    )
    (root / ".ragnart" / "index.json").write_text(
        f'{{"format": 2, "registry": "{registry}", "next": {{"Resource": 1, "Collateral": 1}}, "items": []}}',
        encoding="utf-8",
    )
    return root


def _row(project_id: str, name: str, path: str, source_id: str) -> dict:
    return {"id": project_id, "path": path, "name": name, "owner": "owner", "source_id": source_id,
            "tags": {}, "item_count": 1}


def _projects(*rows: dict) -> dict:
    """A /v1/projects body: the global row, as the registry always sends it, then the given notebook rows."""
    return {"projects": [projects_body()["projects"][0], *rows]}


@pytest.fixture
def host(monkeypatch):
    """
    A host whose configuration names registry 'aws' and the test catalogue. The card names home and aws. The fake
    registries are installed with the aws projects set by the test (`fake.table[...]`).
    """
    state = {"config": {"registry": {"name": "aws"}, "sources": copy_test_catalogue()}}

    def load_host_config():
        return state["config"], (None if state["config"] else "no configuration")

    monkeypatch.setattr(cli, "_load_host_config", load_host_config)
    return state


@pytest.fixture
def card(tmp_path, monkeypatch):
    path = make_card(tmp_path)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", path)
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    return path


def _run(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(["where", *argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _fake(monkeypatch, projects: dict, aws_overrides: dict | None = None) -> FakeRegistries:
    table = standard_table(aws={"projects": projects, **(aws_overrides or {})})
    fake = FakeRegistries(table)
    install(monkeypatch, fake)
    return fake


# ---------------------------------------------------------------------------
# bare `where`: the grounding line
# ---------------------------------------------------------------------------

def test_bare_where_prints_the_grounding_of_the_notebook(tmp_path, monkeypatch, host, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME, grounding="open")
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(root / "resources"))

    code, out, _ = _run(capsys)

    assert code == cli.EXIT_OK
    assert out.splitlines() == [
        f"notebook: {NOTEBOOK_NAME}",
        f"folder: {root}",
        "index registry: aws",
        f"scope: name:{NOTEBOOK_NAME}",
        "host registry: aws",
        "grounding: open",
    ]


def test_bare_where_is_card_free(tmp_path, monkeypatch, host, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(root))
    monkeypatch.setenv("RAGNART_CLIENT_CARD", str(tmp_path / "absent.yaml"))

    code, out, _ = _run(capsys)

    assert code == cli.EXIT_OK
    assert out.splitlines()[-1] == "grounding: open"


# ---------------------------------------------------------------------------
# `where <name> [@<registry>]`: found and local, found and not local
# ---------------------------------------------------------------------------

def test_where_name_found_on_this_host_prints_the_six_lines(tmp_path, monkeypatch, host, card, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME, grounding="open")
    _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, str(root), SOURCE_ID_NAS)))

    code, out, err = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_OK
    assert err == ""
    assert out.splitlines() == [
        f"notebook: {NOTEBOOK_NAME}",
        f"folder: {root}",
        "index registry: aws",
        f"scope: name:{NOTEBOOK_NAME}",
        "host registry: aws",
        "grounding: open",
    ]


def test_where_name_match_ignores_case(tmp_path, monkeypatch, host, card, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME)
    _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, str(root), SOURCE_ID_NAS)))

    code, out, _ = _run(capsys, "acme-q2")

    assert code == cli.EXIT_OK
    assert out.splitlines()[0] == f"notebook: {NOTEBOOK_NAME}"


def test_where_name_on_another_source_is_not_on_this_host(monkeypatch, host, card, capsys):
    _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, "/elsewhere/ACME-Q2", OTHER_SOURCE)))

    code, out, err = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_OK
    assert err == ""
    assert out.splitlines() == [
        f"notebook: {NOTEBOOK_NAME}",
        f"folder: not on this host (registered at /elsewhere/ACME-Q2 on source {OTHER_SOURCE})",
        "index registry: aws",
        f"scope: name:{NOTEBOOK_NAME}",
        "host registry: aws",
        "grounding: strict (not on this host)",
    ]


def test_where_name_on_this_source_but_folder_missing_here_is_not_on_this_host(
    tmp_path, monkeypatch, host, card, capsys,
):
    missing = tmp_path / "gone" / NOTEBOOK_NAME
    _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, str(missing), SOURCE_ID_NAS)))

    code, out, _ = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_OK
    assert out.splitlines()[1] == f"folder: not on this host (registered at {missing} on source {SOURCE_ID_NAS})"
    assert out.splitlines()[-1] == "grounding: strict (not on this host)"


def test_where_name_with_an_at_registry_asks_that_registry(tmp_path, monkeypatch, host, card, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME, registry="home")
    fake = FakeRegistries(standard_table(home={"projects": _projects(
        _row("p2", NOTEBOOK_NAME, str(root), SOURCE_ID_NAS))}))
    install(monkeypatch, fake)

    code, out, _ = _run(capsys, NOTEBOOK_NAME, "@home")

    assert code == cli.EXIT_OK
    assert out.splitlines()[2] == "index registry: home"
    assert [r.url.host for r in fake.requests] == ["registry-home.example.invalid"]


def test_where_name_asks_only_the_one_registry_and_reads_only_its_secret(tmp_path, monkeypatch, host, card, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME)
    fake = _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, str(root), SOURCE_ID_NAS)))

    _run(capsys, NOTEBOOK_NAME)

    assert [r.url.host for r in fake.requests] == ["registry-aws.example.invalid"]
    assert fake.requests[0].url.path == "/v1/projects"
    assert fake.requests[0].headers["authorization"] == f"Bearer {SECRET_AWS}"


# ---------------------------------------------------------------------------
# refusals: exit 1 for the lookup, exit 3 for a registry that does not answer
# ---------------------------------------------------------------------------

def test_where_name_not_found_exits_1(monkeypatch, host, card, capsys):
    _fake(monkeypatch, _projects())

    code, out, err = _run(capsys, "Nobody")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "ragnart: refused: no notebook named 'Nobody' on registry 'aws'" in err


def test_where_never_matches_the_global_row(monkeypatch, host, card, capsys):
    _fake(monkeypatch, _projects())

    code, _, err = _run(capsys, "global")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "no notebook named 'global'" in err


def test_where_name_matching_two_notebooks_exits_1_and_chooses_none(tmp_path, monkeypatch, host, card, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME)
    _fake(monkeypatch, _projects(
        _row("p2", NOTEBOOK_NAME, str(root), SOURCE_ID_NAS),
        _row("p3", "acme-q2", "/elsewhere/acme-q2", OTHER_SOURCE),
    ))

    code, out, err = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "2 notebooks are named" in err


def test_where_unknown_at_registry_exits_1_and_lists_the_card(monkeypatch, host, card, capsys):
    _fake(monkeypatch, _projects())

    code, _, err = _run(capsys, NOTEBOOK_NAME, "@nope")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "'nope' is not a registry on this host's client card" in err
    assert "home, aws" in err


@pytest.mark.parametrize(
    ("overrides", "status_text"),
    [
        ({"unreachable": True}, "unreachable"),
        ({"status": 401}, "unauthorized"),
        ({"status": 503}, "error"),
    ],
)
def test_where_name_with_a_registry_that_does_not_answer_exits_3(
    monkeypatch, host, card, capsys, overrides, status_text,
):
    _fake(monkeypatch, _projects(), overrides)

    code, out, err = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_SOME_UNANSWERED
    assert out == ""
    assert f"ragnart: refused: registry aws at {AWS_URL}: {status_text} (" in err


def test_where_name_with_no_host_registry_and_no_at_exits_1(monkeypatch, host, card, capsys):
    host["config"] = None
    _fake(monkeypatch, _projects())

    code, out, err = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "this host's configuration names no registry: give @<registry>" in err


def test_where_name_with_no_host_registry_and_an_at_registry_still_asks(tmp_path, monkeypatch, host, card, capsys):
    host["config"] = None
    root = _notebook(tmp_path / NOTEBOOK_NAME)
    _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, str(root), SOURCE_ID_NAS)))

    code, out, _ = _run(capsys, NOTEBOOK_NAME, "@aws")

    assert code == cli.EXIT_OK
    assert out.splitlines()[2] == "index registry: aws"
    assert out.splitlines()[3] == f"scope: name:{NOTEBOOK_NAME}"
    assert out.splitlines()[4] == "host registry: none (no configuration)"


def test_where_name_with_no_configuration_resolving_exits_1(monkeypatch, card, capsys):
    def no_config(explicit=None):
        raise ConfigError("no configuration given")

    monkeypatch.setattr(cli, "resolve_config_path", no_config)
    _fake(monkeypatch, _projects())

    code, _, err = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "give @<registry>" in err


def test_where_name_with_an_unreadable_card_exits_1(monkeypatch, host, tmp_path, capsys):
    monkeypatch.setenv("RAGNART_CLIENT_CARD", str(tmp_path / "absent.yaml"))

    code, _, err = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "ragnart: refused:" in err


@pytest.mark.parametrize(
    "words",
    [
        ["@aws"],
        ["ACME-Q2", "Other"],
        ["ACME-Q2", "@aws", "@home"],
        ["ACME-Q2", "@"],
        [""],
    ],
)
def test_where_refuses_bad_words_with_exit_1(monkeypatch, host, card, capsys, words):
    code, out, err = _run(capsys, *words)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "ragnart: refused:" in err


def test_where_name_takes_no_config_flag():
    with pytest.raises(SystemExit) as exc:
        cli.build_parser().parse_args(["where", "ACME-Q2", "--config", "x.yaml"])

    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# the `scope:` line (D83): the project.toml `scope` key, as a string, a list, or refused
# ---------------------------------------------------------------------------

def test_bare_where_prints_the_scope_key_terms_after_the_name_term_once(tmp_path, monkeypatch, host, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME, extra='scope = ["tag:kind=spec", "source:nas", "tag:kind=spec"]\n')
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(root))

    code, out, _ = _run(capsys)

    assert code == cli.EXIT_OK
    assert out.splitlines()[3] == f"scope: name:{NOTEBOOK_NAME}, tag:kind=spec, source:nas"


def test_bare_where_with_a_string_scope_key_prints_it_as_one_extra_term(tmp_path, monkeypatch, host, capsys):
    root = _notebook(tmp_path / NOTEBOOK_NAME, extra='scope = "source:nas"\n')
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(root))

    code, out, _ = _run(capsys)

    assert code == cli.EXIT_OK
    assert out.splitlines()[3] == f"scope: name:{NOTEBOOK_NAME}, source:nas"


@pytest.mark.parametrize("value", ['scope = 3\n', 'scope = {a = "b"}\n', 'scope = ["source:nas", 4]\n'])
def test_bare_where_refuses_a_scope_key_that_is_not_a_term_or_a_list_of_terms(
    tmp_path, monkeypatch, host, capsys, value,
):
    root = _notebook(tmp_path / NOTEBOOK_NAME, extra=value)
    monkeypatch.setattr(cli, "logical_cwd", lambda: str(root))

    code, out, err = _run(capsys)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "project.toml's scope key must be a scope term or a list of scope terms" in err


def test_where_name_on_this_host_refuses_an_invalid_scope_key_instead_of_saying_not_on_this_host(
    tmp_path, monkeypatch, host, card, capsys,
):
    root = _notebook(tmp_path / NOTEBOOK_NAME, extra="scope = 3\n")
    _fake(monkeypatch, _projects(_row("p2", NOTEBOOK_NAME, str(root), SOURCE_ID_NAS)))

    code, out, err = _run(capsys, NOTEBOOK_NAME)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert out == ""
    assert "scope key must be a scope term" in err
    assert "not on this host" not in err
