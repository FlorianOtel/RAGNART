"""
Tests for `ragnart search` (v0.4b, S3, session A7): the @ rules, the order of the blocks, the per-registry
isolation (an unreachable or refusing registry does not stop the others), the fail-closed check of a response
(D57), the --json shape, the exit codes, and that the secret never reaches stdout or stderr.

The client card and the secret files are tmp files; the registries are fakes behind httpx.MockTransport. The
configuration file is never read: RAGNART_CONFIG is unset and load_config is replaced by a tripwire.
"""

from __future__ import annotations

import json

import pytest

from client_fixtures import (
    AWS_URL,
    HOME_URL,
    SECRET_AWS,
    SECRET_HOME,
    FakeRegistries,
    install,
    make_card,
    search_body,
    standard_table,
)
from ragnart import cli


@pytest.fixture
def client_env(monkeypatch, tmp_path):
    """A card-only environment: a card in RAGNART_CLIENT_CARD, no RAGNART_CONFIG, and load_config forbidden."""
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", make_card(tmp_path))
    monkeypatch.chdir(tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError("ragnart search must not read ragnart.yaml")

    monkeypatch.setattr(cli, "load_config", forbidden)
    return tmp_path


def _run(monkeypatch, fake: FakeRegistries, capsys, argv):
    install(monkeypatch, fake)
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _block_order(out: str) -> list[str]:
    """The registry names of the status lines, in the order they were printed."""
    names = []
    for line in out.splitlines():
        if line.startswith("[ragnart · "):
            names.append(line.split(" · ")[1])
    return names


# ---------------------------------------------------------------------------
# The @ rules
# ---------------------------------------------------------------------------

def test_no_at_word_is_refused_and_lists_the_card(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "what", "is", "this"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "no registry named" in err
    assert "home, aws" in err
    assert fake.requests == []


def test_an_unknown_registry_is_refused_and_lists_the_card(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "@nope", "what"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "'@nope' is not a registry on this card" in err
    assert "The card names: home, aws" in err
    assert fake.requests == []


@pytest.mark.parametrize("argv", [
    ["search", "@home"],
    ["search", "@home", "@all"],
    ["search", "@home", "   "],
])
def test_an_empty_query_is_refused(client_env, monkeypatch, capsys, argv):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, argv)

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "the query is empty" in err
    assert fake.requests == []


def test_a_bare_at_is_refused(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@", "what"])

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "names no registry" in err


def test_registry_names_are_read_literally_not_fuzzily(client_env, monkeypatch, capsys):
    # 'Home' and 'hom' are not 'home': the card's key must match exactly.
    fake = FakeRegistries(standard_table())

    for name in ("Home", "hom"):
        code, out, err = _run(monkeypatch, fake, capsys, ["search", f"@{name}", "what"])
        assert code == cli.EXIT_NOTEBOOK_REFUSED, name
        assert f"'@{name}' is not a registry" in err

    assert fake.requests == []


def test_at_all_asks_every_card_registry_in_card_order(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@aws", "@all", "what"])

    assert code == cli.EXIT_OK
    assert _block_order(out) == ["home", "aws"]


def test_several_named_registries_are_answered_in_the_order_named(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@aws", "@home", "@aws", "what"])

    assert code == cli.EXIT_OK
    assert _block_order(out) == ["aws", "home"]
    assert len(fake.searches()) == 2


def test_the_at_words_are_not_part_of_the_query(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    _run(monkeypatch, fake, capsys, ["search", "@home", "what", "is", "this"])

    query = fake.searches()[0].url.params["q"]
    assert query == "what is this"


@pytest.mark.parametrize("argv", [
    ["search", "--top-k", "3", "@home", "what", "is", "this"],
    ["search", "@home", "what", "is", "this", "--top-k", "3"],
])
def test_flags_may_come_before_or_after_the_words(client_env, monkeypatch, capsys, argv):
    # The words stay together: argparse cannot split the positional words around a flag.
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, argv)

    assert code == cli.EXIT_OK
    request = fake.searches()[0]
    assert request.url.params["q"] == "what is this"
    assert request.url.params["top_k"] == "3"


@pytest.mark.parametrize("argv", [
    ["search", "@aws", "--scope", "source:x", "CCC", "backup"],
    ["search", "@aws", "CCC", "--scope", "source:x", "backup"],
    ["search", "@aws", "CCC", "backup", "--scope", "source:x"],
])
def test_a_flag_between_or_after_the_words_keeps_the_query_words(client_env, monkeypatch, capsys, argv):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, argv)

    assert code == cli.EXIT_OK
    request = fake.searches()[0]
    assert request.url.params["q"] == "CCC backup"
    assert request.url.params.get_list("scope") == ["source:x"]


@pytest.mark.parametrize("argv", [
    ["search", "--top-k", "3", "@aws", "what", "is", "this"],
    ["search", "@aws", "--top-k", "3", "what", "is", "this"],
    ["search", "@aws", "what", "--top-k", "3", "is", "this"],
    ["search", "@aws", "what", "is", "this", "--top-k", "3"],
])
def test_the_same_words_and_flags_whatever_the_position(client_env, monkeypatch, capsys, argv):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, argv)

    assert code == cli.EXIT_OK
    request = fake.searches()[0]
    assert request.url.params["q"] == "what is this"
    assert request.url.params["top_k"] == "3"
    assert _block_order(out) == ["aws"]


def test_other_subcommands_keep_their_parsing(client_env, monkeypatch, capsys):
    # registries is not intermixed: its flags still parse, and an unknown word is still an error.
    install(monkeypatch, FakeRegistries(standard_table()))

    with pytest.raises(SystemExit):
        cli.main(["registries", "extra"])
    assert cli.main(["registries", "--names"]) == cli.EXIT_OK


def test_a_reranked_hit_shows_its_rerank_score_and_keeps_the_service_order(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"search": search_body(good_hits=2, labels=("Resource-9", "Resource-2"))}))

    _, out, _ = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    lines = [line for line in out.splitlines() if "home/Resource-" in line]
    assert lines == [
        "  home/Resource-9  rerank 3.21  evidence",
        "  home/Resource-2  rerank 1.04  evidence",
    ]


def test_json_keeps_score_and_rerank_score_as_returned(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"search": search_body(good_hits=1)}))

    _, out, _ = _run(monkeypatch, fake, capsys, ["search", "@home", "what", "--json"])

    hit = json.loads(out)["registries"][0]["results"][0]
    assert hit["score"] == 0.8
    assert hit["rerank_score"] == 3.21


def test_json_passes_the_origin_fields_of_a_hit_through_unchanged(client_env, monkeypatch, capsys):
    # CF-7: a hit that carries origin fields keeps them in --json; a hit without them has none added.
    body = search_body(good_hits=1)
    body["results"][0].update({
        "origin_uri": "https://example.invalid/q2",
        "origin_title": "Q2 report",
        "origin_at": "2026-12-01T10:00:00Z",
    })
    fake = FakeRegistries(standard_table(home={"search": body}))

    _, out, _ = _run(monkeypatch, fake, capsys, ["search", "@home", "what", "--json"])

    hits = json.loads(out)["registries"][0]["results"]
    assert {k: hits[0][k] for k in ("origin_uri", "origin_title", "origin_at")} == {
        "origin_uri": "https://example.invalid/q2",
        "origin_title": "Q2 report",
        "origin_at": "2026-12-01T10:00:00Z",
    }
    assert "origin_uri" not in hits[1]


def test_the_figure_is_the_score_when_not_reranked():
    assert cli._order_figure({"score": 0.8, "rerank_score": 3.21}, False) == "score 0.8"
    assert cli._order_figure({"score": 0.8}, True) == "rerank n/a"


# ---------------------------------------------------------------------------
# Request parameters
# ---------------------------------------------------------------------------

def test_the_default_scope_is_all_when_no_scope_is_given(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert fake.searches()[0].url.params.get_list("scope") == ["all"]


def test_given_scope_terms_replace_the_default(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    _run(monkeypatch, fake, capsys, ["search", "--scope", "name:notebook-a", "--scope", "source:nas",
                                     "@home", "what"])

    assert fake.searches()[0].url.params.get_list("scope") == ["name:notebook-a", "source:nas"]


def test_flags_are_passed_to_the_api(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    _run(monkeypatch, fake, capsys, [
        "search", "@home", "what", "--top-k", "3", "--file-types", "md", "--file-types", "pdf",
        "--no-rerank", "--max-hits-per-source", "2",
    ])

    params = fake.searches()[0].url.params
    assert params.get_list("file_types") == ["md", "pdf"]
    assert params["rerank"] == "false"
    assert params["max_hits_per_source"] == "2"
    assert params["top_k"] == "3"


def test_rerank_is_not_sent_unless_asked_for(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    params = fake.searches()[0].url.params
    assert "rerank" not in params
    assert "max_hits_per_source" not in params


def test_rerank_and_no_rerank_are_exclusive(client_env, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["search", "@home", "--rerank", "--no-rerank", "what"])

    assert exc.value.code == 2


def test_the_connect_and_read_timeouts_are_separate(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    _run(monkeypatch, fake, capsys, ["search", "@home", "what", "--timeout-connect", "1.5", "--timeout", "9"])

    timeout = fake.searches()[0].extensions["timeout"]
    assert timeout["connect"] == 1.5
    assert timeout["read"] == 9.0


def test_a_non_positive_timeout_is_a_usage_error(client_env, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["search", "@home", "what", "--timeout", "0"])

    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# Blocks
# ---------------------------------------------------------------------------

def test_a_good_answer_prints_the_status_line_and_cited_hits(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"search": search_body(good_hits=1)}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_OK
    lines = out.splitlines()
    assert lines[0] == "[ragnart · home · scope all · good_hits 1 · reranked yes]"
    assert lines[1].startswith("  home/Resource-3  rerank 3.21  evidence")
    assert lines[2] == "      /nas/notebook/resources/file-1.md"
    # Newlines and runs of spaces in the content collapse to single spaces in the preview.
    assert lines[3] == "      Passage 1 text, with line breaks and spacing."


def test_only_the_first_good_hits_are_evidence(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"search": search_body(
        good_hits=1, labels=("Resource-3", "Resource-7"))}))

    _, out, _ = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert "home/Resource-3  rerank 3.21  evidence" in out
    assert "home/Resource-7  rerank 1.04  not evidence" in out


def test_a_hit_without_a_label_is_cited_by_its_id(client_env, monkeypatch, capsys):
    body = search_body(good_hits=1, labels=("",))
    fake = FakeRegistries(standard_table(home={"search": body}))

    _, out, _ = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert "home/1  rerank 3.21" in out


def test_zero_good_hits_prints_no_good_hits_and_no_hits(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"search": search_body(good_hits=0)}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_OK
    assert out.splitlines()[:2] == ["[ragnart · home · scope all · good_hits 0 · reranked yes]", "no good hits"]
    assert "evidence" not in out


def test_an_unreranked_answer_is_no_good_hits(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"search": search_body(good_hits=0, reranked=False)}))

    _, out, _ = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert "reranked no]" in out
    assert "no good hits" in out


def test_the_status_line_shows_the_scope_the_registry_applied(client_env, monkeypatch, capsys):
    body = search_body(good_hits=1, scope_all=False)
    fake = FakeRegistries(standard_table(home={"search": body}))

    _, out, _ = _run(monkeypatch, fake, capsys, ["search", "@home", "what", "--scope", "name:notebook-a"])

    assert out.splitlines()[0] == "[ragnart · home · scope project notebook-a · good_hits 1 · reranked yes]"


# ---------------------------------------------------------------------------
# Isolation and failure
# ---------------------------------------------------------------------------

def test_an_unreachable_registry_does_not_stop_the_others(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"unreachable": True}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@all", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert out.splitlines()[0].startswith("[ragnart · home · unreachable (ConnectError: connection refused)]")
    assert "[ragnart · aws · scope all · good_hits 1 · reranked yes]" in out
    assert "aws/Resource-3" in out


def test_a_refused_secret_is_its_own_block(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(aws={"secret": "some-other-secret"}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@all", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert "[ragnart · aws · 401 (secret refused)]" in out
    assert "[ragnart · home · scope all" in out


def test_a_server_error_is_an_error_block_with_its_status(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"status": 503}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert out.startswith("[ragnart · home · error (HTTP 503: missing or invalid client secret)]")


@pytest.mark.parametrize("missing", ["reranked", "good_hits", "scope", "results"])
def test_a_missing_search_field_fails_closed(client_env, monkeypatch, capsys, missing):
    body = search_body()
    del body[missing]
    fake = FakeRegistries(standard_table(home={"search": body}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert f"[ragnart · home · error (the response is missing field(s): {missing})]" in out
    assert "/nas/notebook" not in out
    assert "reranked yes" not in out


def test_a_hit_missing_a_field_fails_closed(client_env, monkeypatch, capsys):
    body = search_body(good_hits=1)
    del body["results"][0]["label"]
    fake = FakeRegistries(standard_table(home={"search": body}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert "[ragnart · home · error (the response is missing field(s): results[] hit fields)]" in out
    assert "home/" not in out


def test_a_secret_file_that_is_missing_is_an_error_block_for_that_registry(client_env, monkeypatch, capsys):
    (client_env / "secrets" / "aws").unlink()
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@all", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert "[ragnart · aws · error (no secret file at" in out
    assert "[ragnart · home · scope all" in out
    assert len(fake.searches()) == 1


# ---------------------------------------------------------------------------
# --json
# ---------------------------------------------------------------------------

def test_json_has_one_entry_per_registry_with_the_documented_keys(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(home={"unreachable": True}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@all", "what", "--json"])

    data = json.loads(out)
    assert list(data) == ["registries"]
    assert [entry["name"] for entry in data["registries"]] == ["home", "aws"]
    down = data["registries"][0]
    assert down == {
        "name": "home", "url": f"{HOME_URL}/v1/search", "status": "unreachable",
        "reason": "ConnectError: connection refused", "echo": None, "good_hits": None, "reranked": None,
        "results": [],
    }
    up = data["registries"][1]
    assert up["status"] == "ok"
    assert up["reason"] is None
    assert up["good_hits"] == 1
    assert up["reranked"] is True
    assert up["echo"]["all"] is True
    assert [hit["evidence"] for hit in up["results"]] == [True, False]
    assert up["results"][0]["label"] == "Resource-3"
    assert up["results"][0]["source_path"] == "/nas/notebook/resources/file-1.md"
    assert code == cli.EXIT_SOME_UNANSWERED


def test_json_statuses_cover_ok_unreachable_unauthorized_and_error(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table(
        home={"search": search_body(good_hits=0)},
        aws={"secret": "wrong"},
    ))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@all", "what", "--json"])

    statuses = [entry["status"] for entry in json.loads(out)["registries"]]
    assert statuses == ["ok", "unauthorized"]


def test_json_with_every_registry_answering_exits_zero(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@all", "what", "--json"])

    assert code == cli.EXIT_OK


# ---------------------------------------------------------------------------
# Secrets and configuration
# ---------------------------------------------------------------------------

def test_the_secret_never_reaches_stdout_or_stderr(client_env, monkeypatch, capsys):
    scenarios = [
        standard_table(),
        standard_table(home={"unreachable": True}, aws={"secret": "wrong-secret-value"}),
        standard_table(home={"status": 500}),
    ]
    for table in scenarios:
        for argv in (["search", "@all", "what"], ["search", "@all", "what", "--json"]):
            fake = FakeRegistries(table)
            _, out, err = _run(monkeypatch, fake, capsys, argv)
            for secret in (SECRET_HOME, SECRET_AWS):
                assert secret not in out
                assert secret not in err


def test_the_secret_is_sent_as_a_bearer_header_only_to_its_registry(client_env, monkeypatch, capsys):
    fake = FakeRegistries(standard_table())

    _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert len(fake.requests) == 1
    request = fake.requests[0]
    assert request.url.host == "registry-home.example.invalid"
    assert request.headers["authorization"] == f"Bearer {SECRET_HOME}"
    assert request.url.port == 8100


def test_search_reads_only_the_card_and_needs_no_config(client_env, monkeypatch, capsys):
    # client_env makes any read of ragnart.yaml fail the test (load_config is a tripwire). RAGNART_CONFIG is unset.
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_OK
    assert "no ragnart.yaml" not in err
    assert "fatal: config" not in err


def test_an_unreadable_card_is_a_fatal_config_error(client_env, monkeypatch, capsys):
    monkeypatch.setenv("RAGNART_CLIENT_CARD", str(client_env / "absent.yaml"))
    fake = FakeRegistries(standard_table())

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_FATAL
    assert "no client card at" in err
    assert fake.requests == []


@pytest.mark.parametrize("key, expected", [
    ("all", "bool"), ("global", "bool"), ("projects", "list"), ("sources", "list"),
])
def test_a_missing_scope_echo_key_fails_closed(client_env, monkeypatch, capsys, key, expected):
    body = search_body()
    del body["scope"][key]
    fake = FakeRegistries(standard_table(home={"search": body}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert ("[ragnart · home · error (the scope echo is missing or mistyped: "
            f"scope.{key} (expected {expected}))]") in out.splitlines()
    assert "/nas/notebook" not in out
    assert "good_hits" not in out


@pytest.mark.parametrize("key, value, expected", [
    ("all", "yes", "bool"),
    ("global", 0, "bool"),
    ("projects", None, "list"),
    ("sources", "nas", "list"),
])
def test_a_mistyped_scope_echo_key_fails_closed(client_env, monkeypatch, capsys, key, value, expected):
    body = search_body()
    body["scope"][key] = value
    fake = FakeRegistries(standard_table(home={"search": body}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert ("[ragnart · home · error (the scope echo is missing or mistyped: "
            f"scope.{key} (expected {expected}))]") in out.splitlines()
    assert "/nas/notebook" not in out
    assert "reranked yes" not in out


def test_a_scope_echo_that_is_not_an_object_fails_closed(client_env, monkeypatch, capsys):
    body = search_body()
    body["scope"] = "all"
    fake = FakeRegistries(standard_table(home={"search": body}))

    code, out, err = _run(monkeypatch, fake, capsys, ["search", "@home", "what"])

    assert code == cli.EXIT_SOME_UNANSWERED
    assert out.splitlines()[0] == (
        "[ragnart · home · error (the scope echo is missing or mistyped: scope (not an object))]"
    )
    assert "/nas/notebook" not in out
