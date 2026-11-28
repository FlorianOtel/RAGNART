"""
Tests for `ragnart registrars` (v0.4b, S3, session A7): the live check of each card registrar (/v1/info and
/v1/projects), reachable or not, secret accepted or refused, the registrar-name match (a mismatch is a warning),
the pipeline and models, the sources and the notebooks (the global row is not a notebook), the fail-closed check
of a response (D57), the --json shape, the exit codes, and that the secret never reaches stdout or stderr.

The card and the secret files are tmp files; the registrars are fakes behind httpx.MockTransport. The configuration
file is never read.
"""

from __future__ import annotations

import json

import pytest

from client_fixtures import (
    AWS_URL,
    HOME_URL,
    SECRET_AWS,
    SECRET_HOME,
    FakeRegistrars,
    info_body,
    install,
    make_card,
    standard_table,
)
from ragnart import cli, search_client


@pytest.fixture
def client_env(monkeypatch, tmp_path):
    """A card-only environment: a card in RAGNART_CLIENT_CARD, no RAGNART_CONFIG, and load_config forbidden."""
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", make_card(tmp_path))
    monkeypatch.chdir(tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError("ragnart registrars must not read ragnart.yaml")

    monkeypatch.setattr(cli, "load_config", forbidden)
    return tmp_path


def _run(monkeypatch, fake: FakeRegistrars, capsys, argv):
    install(monkeypatch, fake)
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_a_healthy_registrar_prints_its_facts(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars"])

    assert code == cli.EXIT_OK
    lines = out.splitlines()
    assert lines[0] == ("[ragnart · home · http://registrar-home.example.invalid:8100 · "
                        "reachable, secret accepted]")
    assert "  registrar name: home (matches the card)" in lines
    assert "  pipeline P1-test · embedding embed-test-model · reranker rerank-test-model" in lines
    assert "    nas (filesystem, holds projects)" in lines
    assert "    claude-code-test (claude_code, no projects)" in lines
    assert "  notebooks: notebook-a" in lines


def test_the_global_row_is_not_listed_as_a_notebook(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table())

    _, out, _ = _run(monkeypatch, fake, capsys, ["registrars", "--json"])

    notebooks = [entry["notebooks"] for entry in json.loads(out)["registrars"]]
    assert notebooks == [["notebook-a"], ["notebook-a"]]


def test_a_registrar_with_no_notebooks_says_none(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table(home={"projects": {"projects": []}}))

    _, out, _ = _run(monkeypatch, fake, capsys, ["registrars"])

    assert "  notebooks: none" in out.splitlines()


def test_a_name_mismatch_is_a_warning_and_not_a_failure(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table(home={"info": info_body(registrar="something-else")}))

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars"])

    assert code == cli.EXIT_OK
    assert "WARNING: the registrar calls itself 'something-else', but the card names it 'home'" in out
    data = json.loads(_run(monkeypatch, FakeRegistrars(standard_table(home={"info": info_body("x")})),
                           capsys, ["registrars", "--json"])[1])
    assert data["registrars"][0]["name_matches"] is False


def test_an_unreachable_registrar_does_not_stop_the_others(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table(home={"unreachable": True}))

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert out.splitlines()[0] == ("[ragnart · home · http://registrar-home.example.invalid:8100 · "
                                   "unreachable (ConnectError: connection refused)]")
    assert "[ragnart · aws · http://registrar-aws.example.invalid:8100 · reachable, secret accepted]" in out


def test_a_refused_secret_is_reported_as_reachable_and_refused(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table(aws={"secret": "not-the-secret"}))

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert "[ragnart · aws · http://registrar-aws.example.invalid:8100 · reachable, secret refused (401)]" in out


def test_a_missing_info_field_fails_closed(client_env, monkeypatch, capsys):
    body = info_body()
    del body["pipeline_version"]
    fake = FakeRegistrars(standard_table(home={"info": body}))

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars"])

    assert code == cli.EXIT_SOME_UNANSWERED
    home_block = out.split("\n\n")[0].splitlines()
    assert home_block == [
        "[ragnart · home · http://registrar-home.example.invalid:8100 · "
        "error (the response is missing field(s): pipeline_version)]",
    ]


def test_a_missing_projects_field_fails_closed(client_env, monkeypatch, capsys):
    rows = [{"id": "p1", "path": "/x", "name": "notebook-a"}]
    rows[0].pop("name")
    fake = FakeRegistrars(standard_table(home={"projects": {"projects": rows}}))

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars", "--json"])

    entry = json.loads(out)["registrars"][0]
    assert entry["status"] == "error"
    assert entry["reason"] == "the response is missing field(s): projects[] entry fields"
    assert entry["notebooks"] == []
    assert code == cli.EXIT_SOME_UNANSWERED


def test_a_failing_projects_call_makes_the_registrar_not_ok(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table(home={"projects": None}))

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars", "--json"])

    entry = json.loads(out)["registrars"][0]
    assert entry["status"] == "error"
    assert entry["reason"] == "HTTP 404: Not Found"
    assert code == cli.EXIT_SOME_UNANSWERED


def test_json_has_the_documented_keys(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars", "--json"])

    data = json.loads(out)
    assert list(data) == ["registrars"]
    assert list(data["registrars"][0]) == [
        "name", "url", "status", "reason", "name_matches", "registrar_reported", "pipeline_version",
        "embedding_model", "reranker_model", "sources", "notebooks",
    ]
    home = data["registrars"][0]
    assert home["name"] == "home"
    assert home["url"] == "http://registrar-home.example.invalid:8100"
    assert home["status"] == "ok"
    assert home["name_matches"] is True
    assert home["reranker_model"] == "rerank-test-model"
    assert home["sources"] == [
        {"id": "nas", "connector": "filesystem", "projects": True},
        {"id": "claude-code-test", "connector": "claude_code", "projects": False},
    ]
    assert code == cli.EXIT_OK


def test_every_registrar_is_asked_for_both_endpoints_with_the_bearer_secret(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table())

    _run(monkeypatch, fake, capsys, ["registrars"])

    paths = sorted((r.url.host, r.url.path) for r in fake.requests)
    assert paths == [
        ("registrar-aws.example.invalid", "/v1/info"),
        ("registrar-aws.example.invalid", "/v1/projects"),
        ("registrar-home.example.invalid", "/v1/info"),
        ("registrar-home.example.invalid", "/v1/projects"),
    ]
    by_host = {r.url.host: r.headers["authorization"] for r in fake.requests}
    assert by_host["registrar-home.example.invalid"] == f"Bearer {SECRET_HOME}"
    assert by_host["registrar-aws.example.invalid"] == f"Bearer {SECRET_AWS}"


def test_the_secret_never_reaches_stdout_or_stderr(client_env, monkeypatch, capsys):
    scenarios = [
        standard_table(),
        standard_table(home={"unreachable": True}, aws={"secret": "wrong-secret-value"}),
        standard_table(home={"status": 500}, aws={"info": {"registrar": "x"}}),
    ]
    for table in scenarios:
        for argv in (["registrars"], ["registrars", "--json"]):
            _, out, err = _run(monkeypatch, FakeRegistrars(table), capsys, argv)
            for secret in (SECRET_HOME, SECRET_AWS):
                assert secret not in out
                assert secret not in err


def test_registrars_reads_only_the_card(client_env, monkeypatch, capsys):
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    fake = FakeRegistrars(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars"])

    assert code == cli.EXIT_OK
    assert "fatal: config" not in err


def test_the_card_entries_are_checked_in_card_order(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table())

    _, out, _ = _run(monkeypatch, fake, capsys, ["registrars", "--json"])

    assert [entry["name"] for entry in json.loads(out)["registrars"]] == ["home", "aws"]


def test_names_prints_the_card_names_in_card_order_and_makes_no_request(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars", "--names"])

    assert code == cli.EXIT_OK
    assert out == "home\naws\n"
    assert fake.requests == []


def test_names_json_has_the_name_and_url_of_each_entry_and_makes_no_request(client_env, monkeypatch, capsys):
    fake = FakeRegistrars(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars", "--names", "--json"])

    assert code == cli.EXIT_OK
    assert json.loads(out) == {"registrars": [
        {"name": "home", "url": HOME_URL},
        {"name": "aws", "url": AWS_URL},
    ]}
    assert fake.requests == []


def test_names_reads_no_secret(client_env, monkeypatch, capsys):
    def forbidden(entry):
        raise AssertionError("ragnart registrars --names must not read a secret")

    monkeypatch.setattr(search_client, "read_secret", forbidden)
    fake = FakeRegistrars(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["registrars", "--names"])

    assert code == cli.EXIT_OK
    assert fake.requests == []

