"""
Tests of `ragnart add --origin <uri> [file]` outside a notebook (R3b): the client card's declaration and its
checks, the registry resolution (PD1), the file route (keyed by the URI, admission as the notebook applies it), the
fetch route (keyed by the canonical origin_uri, the web fallback, transient and permanent failures), and the
unchanged behaviour inside a notebook.

The card, its secrets and the declared fetcher are tmp files (submission_fixtures). The endpoint client is a
recording fake, so nothing reaches a registry. ragnart.yaml is never read on the no-file route: load_config is a
tripwire there. Placeholders only.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import httpx
import pytest

from notebook_fakes import make_notebook
from ragnart import cli, url_fetch
from ragnart.client_card import ClientCardError, load_client_submission
from ragnart.endpoint_client import RegistryClient, RegistryError
from ragnart.url_fetch import FetchedItem, Part
from submission_fixtures import (
    CONNECTORS,
    HOME_INGEST,
    SECRETS,
    FakeClient,
    default_registries,
    install_fake_registry,
    make_card,
    outside_notebook,
    write_private,
)

FILE_URI = "examplestore://drive-1/item-7"
SHARE_LINK = "https://share.example.invalid/x/abc"
PLAIN_LINK = "https://unclaimed.example.invalid/page"


def _one_part(data: bytes, file_type: str, part_uri: str, title: str | None):
    """
    A fetch that writes one part of the given bytes into its dest_dir and returns the item. The item's URI is the part's
    URI, as it is for the web connector (the URL is the item's identity).
    """

    def fetch(uri, dest_dir):
        path = Path(dest_dir) / f"target.{file_type}"
        path.write_bytes(data)
        return FetchedItem(uri=part_uri, parts=[Part(path=str(path), file_type=file_type, part_uri=part_uri, title=title)])

    return fetch


@pytest.fixture(autouse=True)
def no_real_config(monkeypatch):
    """ragnart.yaml is read only on the file route; on the no-file route the read is a failure."""
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)

    def tripwire(*args, **kwargs):
        raise AssertionError("this route must not read ragnart.yaml")

    monkeypatch.setattr(cli, "load_config", tripwire)


@pytest.fixture
def card(tmp_path):
    return make_card(tmp_path)


@pytest.fixture
def work(tmp_path, monkeypatch, card):
    return outside_notebook(tmp_path, monkeypatch, card)


@pytest.fixture
def fake(monkeypatch):
    return install_fake_registry(monkeypatch)


@pytest.fixture
def config(tmp_path, monkeypatch):
    """The configuration the file route reads for its admission check: a notebook's, with one filesystem source."""
    nb = make_notebook(tmp_path, monkeypatch)
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: nb.config)
    return nb.config


def _run(capsys, *argv) -> tuple[int, str, str]:
    code = cli.main(["add", *argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# ---------------------------------------------------------------------------
# The card: its declaration and its checks (load time, fail closed)
# ---------------------------------------------------------------------------

def test_a_valid_submission_card_loads_its_connectors_and_submitted_schemes(tmp_path):
    submission = load_client_submission(make_card(tmp_path))

    assert list(submission.registries) == ["home", "aws"]
    assert submission.registries["home"]["ingest_url"] == HOME_INGEST
    assert submission.registries["home"]["submit"]["web"]["source_id"] == "home-web"
    assert submission.submitted == {
        "web": frozenset({"http", "https"}),
        "examplestore": frozenset({"examplestore", "examplestore+http", "examplestore+https", "examplestore+file"}),
    }
    assert submission.card_dir == tmp_path / "card"


def test_a_card_without_connectors_still_loads_for_search(tmp_path):
    registries = {"home": {"url": "http://127.0.0.1:8100", "secret_file": str(tmp_path / "card" / "s")}}
    path = make_card(tmp_path, registries=registries, with_connectors=False)

    submission = load_client_submission(path)

    assert submission.connectors == {}
    assert set(submission.submitted) == {"web"}


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        # submit without ingest_url: there is nowhere to send it
        (lambda r: r["home"].pop("ingest_url"), "needs 'ingest_url'"),
        # ingest_url without submit: a key with no use
        (lambda r: r["home"].pop("submit"), "goes only with 'submit'"),
        # ingest_url is not an http URL
        (lambda r: r["home"].update(ingest_url="ftp://registry-home.example.invalid:8101"), "'ingest_url' must be"),
        # a credential with a missing key
        (lambda r: r["home"]["submit"]["web"].pop("source_id"), "missing key(s) source_id"),
        # a credential with an unknown key (a typo is reported)
        (lambda r: r["home"]["submit"]["web"].update(secrets="x"), "unknown key(s) secrets"),
        # a source id that breaks the source-id rule
        (lambda r: r["home"]["submit"]["web"].update(source_id="Home Web"), "not a valid source id"),
        # a type this card does not submit for
        (lambda r: r["home"]["submit"].update(mail={"source_id": "home-mail", "secret_file": "/x"}),
         "does not submit for that connector"),
    ],
)
def test_a_malformed_submit_block_is_refused_at_load(tmp_path, mutate, message):
    registries = make_card_registries(tmp_path)
    mutate(registries)
    path = make_card(tmp_path, registries=registries)

    with pytest.raises(ClientCardError, match=re.escape(message)):
        load_client_submission(path)


def test_a_submit_for_a_hosts_only_type_is_accepted_for_the_composites_its_type_owns(tmp_path):
    """A connector with no listed scheme still owns its derived composites (D102), so a submit entry for it is valid."""
    connectors = [{"type": "examplestore", "hosts": ["share.example.invalid"], "fetcher": "fetchers/examplestore.py:fetch"}]
    registries = make_card_registries(tmp_path)
    registries["home"]["submit"]["examplestore"] = {"source_id": "home-examplestore", "secret_file": "/x"}
    path = make_card(tmp_path, registries=registries, connectors=connectors)

    submission = load_client_submission(path)

    assert submission.submitted["examplestore"] == frozenset(
        {"examplestore+http", "examplestore+https", "examplestore+file"}
    )


def test_a_declared_connector_with_a_builtin_type_name_is_refused(tmp_path):
    connectors = [{"type": "web", "schemes": ["examplestore"], "fetcher": "fetchers/examplestore.py:fetch"}]
    path = make_card(tmp_path, connectors=connectors)

    with pytest.raises(ClientCardError, match="built-in connector"):
        load_client_submission(path)


def test_a_connector_block_that_is_not_a_list_is_refused(tmp_path):
    path = make_card(tmp_path, connectors={"type": "examplestore"})

    with pytest.raises(ClientCardError, match="must be a list"):
        load_client_submission(path)


def make_card_registries(tmp_path) -> dict:
    """The default registries of the card, as a fresh dict a test may change."""
    from submission_fixtures import default_registries

    return default_registries(tmp_path / "card")


# ---------------------------------------------------------------------------
# Registry resolution (PD1)
# ---------------------------------------------------------------------------

def test_the_sole_registry_of_the_card_is_the_default(tmp_path, monkeypatch, fake, config, capsys):
    registries = make_card_registries(tmp_path)
    registries.pop("aws")
    outside_notebook(tmp_path, monkeypatch, make_card(tmp_path, registries=registries))
    (tmp_path / "work" / "report.md").write_text("# report\n", encoding="utf-8")

    code, out, _err = _run(capsys, "--origin", FILE_URI, "report.md")

    assert code == cli.EXIT_OK
    assert fake.made[0]["ingest_url"] == HOME_INGEST
    assert out == f"{FILE_URI}  submitted to registry home\n"


def test_registry_flag_picks_the_named_registry_among_several(tmp_path, work, fake, config, capsys):
    (work / "report.md").write_text("# report\n", encoding="utf-8")

    code, out, _err = _run(capsys, "--origin", FILE_URI, "report.md", "--registry", "aws")

    assert code == cli.EXIT_OK
    assert fake.made == [{"ingest_url": "http://registry-aws.example.invalid:8101", "source_id": "aws-examplestore",
                          "secret_file": str(tmp_path / "card" / "secrets" / "aws-examplestore")}]
    assert out == f"{FILE_URI}  submitted to registry aws\n"


def test_several_registries_without_the_flag_are_an_error_that_lists_them(work, fake, capsys):
    code, _out, err = _run(capsys, "--origin", FILE_URI, "--registry", "")  # an empty name is no registry
    assert code == cli.EXIT_FATAL
    assert "no registry ''" in err
    assert fake.calls == []

    code, _out, err = _run(capsys, "--origin", FILE_URI)
    assert code == cli.EXIT_FATAL
    assert "names 2 registries (home, aws): give one with --registry NAME" in err
    assert fake.calls == []


def test_an_unknown_registry_name_is_an_error_that_lists_the_card(work, fake, capsys):
    code, _out, err = _run(capsys, "--origin", FILE_URI, "--registry", "nowhere")

    assert code == cli.EXIT_FATAL
    assert "no registry 'nowhere' in the client card (registries: home, aws)" in err
    assert fake.calls == []


# ---------------------------------------------------------------------------
# The file route: keyed by the URI, admission as the notebook applies it
# ---------------------------------------------------------------------------

def test_a_file_is_sent_keyed_by_its_uri_with_the_origin_metadata(work, fake, config, capsys):
    (work / "report.pdf").write_bytes(b"%PDF-1.4 report")

    code, out, err = _run(
        capsys, "--origin", FILE_URI, "report.pdf", "--registry", "home",
        "--title", "Quarterly report", "--accessed-at", "2026-12-10T09:00:00+01:00",
    )

    assert code == cli.EXIT_OK, err
    [(method, call)] = fake.calls
    assert method == "upsert_bytes"
    assert call["key"] == FILE_URI
    assert call["path"] == str(work / "report.pdf")
    assert call["file_type"] == "pdf"
    assert call["metadata"] == {"origin_at": "2026-12-10T08:00:00+00:00", "origin_title": "Quarterly report"}
    assert fake.made[0]["source_id"] == "home-examplestore"
    assert out == f"{FILE_URI}  submitted to registry home\n"


def test_without_a_title_or_a_time_the_file_carries_only_the_access_time(work, fake, config, capsys):
    (work / "notes.md").write_text("notes\n", encoding="utf-8")
    before = dt.datetime.now(dt.timezone.utc)

    code, _out, err = _run(capsys, "--origin", FILE_URI, "notes.md", "--registry", "home")

    assert code == cli.EXIT_OK, err
    [(_method, call)] = fake.calls
    assert call["file_type"] == "md"
    assert set(call["metadata"]) == {"origin_at"}
    stamped = dt.datetime.fromisoformat(call["metadata"]["origin_at"])
    assert stamped.tzinfo is not None and stamped >= before - dt.timedelta(seconds=5)


def test_a_file_under_a_denied_real_path_is_refused_and_not_sent(tmp_path, work, fake, monkeypatch, capsys):
    nb = make_notebook(tmp_path, monkeypatch)
    denied = tmp_path / "denied"
    write_private(denied / "report.md", "not admitted\n")
    for entry in nb.config["sources"].values():
        if entry["connector"] == "filesystem":
            entry["deny_real_paths"] = [str(denied)]
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: nb.config)

    code, out, err = _run(capsys, "--origin", FILE_URI, str(denied / "report.md"), "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "ragnart: refused: " in err and "denied real path" in err
    assert out == ""
    assert fake.calls == []


def test_a_file_whose_scheme_no_submitted_connector_owns_is_an_error_before_anything_is_read(work, fake, config, capsys):
    (work / "mail.md").write_text("mail\n", encoding="utf-8")

    code, _out, err = _run(capsys, "--origin", "mail://box/1", "mail.md", "--registry", "home")

    assert code == cli.EXIT_FATAL
    assert "no submitted connector owns mail://box/1" in err
    assert fake.calls == []


def test_a_malformed_origin_is_refused_with_the_refused_prefix(work, fake, capsys):
    code, _out, err = _run(capsys, "--origin", "mail:/box/1")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert err == "ragnart: refused: --origin 'mail:/box/1' is not a URI of the form <scheme>://...\n"


def test_an_accessed_at_without_an_offset_is_a_usage_error(work, fake, capsys):
    code, _out, err = _run(capsys, "--origin", FILE_URI, "--accessed-at", "2026-12-10T09:00:00")

    assert code == 2
    assert "ISO-8601 time with a UTC offset" in err
    assert fake.calls == []


# ---------------------------------------------------------------------------
# The no-file route: the declared connector fetches on this host, keyed by the canonical origin_uri
# ---------------------------------------------------------------------------

def test_a_share_link_is_keyed_by_the_canonical_uri_of_its_connector(work, fake, capsys):
    code, out, err = _run(capsys, "--origin", SHARE_LINK, "--registry", "home")

    assert code == cli.EXIT_OK, err
    [(method, call)] = fake.calls
    assert method == "upsert_content"
    assert call["key"] == FILE_URI
    assert call["content"] == b"%PDF-1.4 fake bytes"
    assert call["file_name"] == "item-7.pdf"
    assert call["file_type"] == "pdf"
    assert call["metadata"]["origin_title"] == "Item seven"
    assert set(call["metadata"]) == {"origin_title", "origin_at"}
    # The credentials are those of the connector that owns the canonical scheme, not of the link's host
    assert fake.made[0]["source_id"] == "home-examplestore"
    assert out == f"{FILE_URI}  submitted to registry home\n"


def test_a_connector_whose_fetch_returns_another_keys_is_refused_after_one_fetch(tmp_path, monkeypatch, capsys):
    """
    A connector that claims hosts but returns the item under a key another connector owns cannot add it: the check is
    after the one fetch (D102), and nothing is sent. The fetcher here is examplestore's, so its key is examplestore://.
    """
    hosts_only = {"type": "hostsonly", "hosts": ["*.hosts-only.example.invalid"], "fetcher": "fetchers/examplestore.py:fetch"}
    card = make_card(tmp_path, connectors=[*CONNECTORS, hosts_only])
    outside_notebook(tmp_path, monkeypatch, card)
    fake = install_fake_registry(monkeypatch)

    code, _out, err = _run(capsys, "--origin", "https://files.hosts-only.example.invalid/x", "--registry", "home")

    assert code == cli.EXIT_FATAL
    assert "connector hostsonly fetched https://files.hosts-only.example.invalid/x" in err
    assert "the item is keyed examplestore://drive-1/item-7, which connector examplestore owns" in err
    assert fake.calls == []


DERIVED_ORIGIN = "derivedstore+https://files.derived.example.invalid/item-9"
DERIVED_FETCHER = (
    "from ragnart.url_fetch import FetchedItem, Part\n"
    "\n"
    "\n"
    "def fetch(uri, dest_dir):\n"
    "    import os\n"
    "    path = os.path.join(dest_dir, 'target.md')\n"
    "    with open(path, 'wb') as handle:\n"
    "        handle.write(b'# Derived item\\n')\n"
    "    return FetchedItem(uri=uri, parts=[Part(path=path, file_type='md', part_uri=uri, title='Derived item')])\n"
)


def test_a_connector_with_no_listed_scheme_adds_its_item_by_its_derived_scheme(tmp_path, monkeypatch, capsys):
    """
    A connector that lists neither schemes nor hosts owns <type>+https from its type (D102): its item is addressed by
    that scheme, fetched, and keyed by the same URI.
    """
    card_dir = tmp_path / "card"
    write_private(card_dir / "fetchers" / "derivedstore.py", DERIVED_FETCHER)
    write_private(card_dir / "secrets" / "home-derivedstore", "secret-home-derivedstore-0004\n")
    registries = default_registries(card_dir)
    registries["home"]["submit"]["derivedstore"] = {
        "source_id": "home-derivedstore", "secret_file": str(card_dir / "secrets" / "home-derivedstore"),
    }
    derived = {"type": "derivedstore", "fetcher": "fetchers/derivedstore.py:fetch"}
    card = make_card(tmp_path, registries=registries, connectors=[*CONNECTORS, derived])
    outside_notebook(tmp_path, monkeypatch, card)
    fake = install_fake_registry(monkeypatch)

    code, out, err = _run(capsys, "--origin", DERIVED_ORIGIN, "--registry", "home")

    assert code == cli.EXIT_OK, err
    [(method, call)] = fake.calls
    assert method == "upsert_content"
    assert call["key"] == DERIVED_ORIGIN
    assert call["content"] == b"# Derived item\n"
    assert fake.made[0]["source_id"] == "home-derivedstore"
    assert out == f"{DERIVED_ORIGIN}  submitted to registry home\n"


def test_a_fetched_uri_no_submitted_connector_owns_is_an_error_and_nothing_is_sent(work, fake, monkeypatch, capsys):
    def fetch(url, dest_dir):
        path = Path(dest_dir) / "target.md"
        path.write_bytes(b"# page\n")
        return FetchedItem(uri="mail://box/1", parts=[Part(path=str(path), file_type="md", part_uri="mail://box/1")])

    monkeypatch.setattr(url_fetch, "http_fetcher", fetch)

    code, _out, err = _run(capsys, "--origin", PLAIN_LINK, "--registry", "home")

    assert code == cli.EXIT_FATAL
    assert "no submitted connector owns mail://box/1" in err
    assert fake.calls == []


def test_an_unclaimed_https_host_falls_back_to_the_web_connector(tmp_path, work, fake, monkeypatch, capsys):
    plain_fetch = _one_part(b"# page\n", "md", PLAIN_LINK, "A page")
    monkeypatch.setattr(url_fetch, "http_fetcher", plain_fetch)

    code, out, err = _run(capsys, "--origin", PLAIN_LINK, "--registry", "home", "--title", "Page by hand")

    assert code == cli.EXIT_OK, err
    [(method, call)] = fake.calls
    assert method == "upsert_content"
    assert call["key"] == PLAIN_LINK
    assert call["file_name"] == "page.md"
    assert call["metadata"]["origin_title"] == "Page by hand"
    assert fake.made[0]["source_id"] == "home-web"
    assert out == f"{PLAIN_LINK}  submitted to registry home\n"


def test_a_transient_fetch_failure_exits_with_the_retry_code_and_sends_nothing(work, fake, capsys):
    code, _out, err = _run(capsys, "--origin", "https://share.example.invalid/transient/1", "--registry", "home")

    assert code == cli.EXIT_TRANSIENT
    assert "ragnart: retry: fetching https://share.example.invalid/transient/1 failed" in err
    assert "run the add again later" in err
    assert fake.calls == []


def test_a_permanent_capture_failure_is_refused(work, fake, monkeypatch, capsys):
    from ragnart import capture

    def refuse(url, dest_dir):
        raise capture.CaptureError("the page is not public")

    monkeypatch.setattr(url_fetch, "http_fetcher", refuse)

    code, _out, err = _run(capsys, "--origin", PLAIN_LINK, "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert err == f"ragnart: refused: fetching {PLAIN_LINK} failed: the page is not public\n"
    assert fake.calls == []


def test_a_gone_target_is_refused(work, fake, monkeypatch, capsys):
    def gone(url, dest_dir):
        raise url_fetch.ItemGone(f"{PLAIN_LINK} answered HTTP 404; nothing was captured")

    monkeypatch.setattr(url_fetch, "http_fetcher", gone)

    code, _out, err = _run(capsys, "--origin", PLAIN_LINK, "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert err == (
        f"ragnart: refused: fetching {PLAIN_LINK} failed: {PLAIN_LINK} answered HTTP 404; nothing was captured\n"
    )
    assert fake.calls == []


def test_an_access_denied_target_is_refused(work, fake, monkeypatch, capsys):
    def denied(url, dest_dir):
        raise url_fetch.ItemAccessDenied(f"{PLAIN_LINK} answered HTTP 403; nothing was captured")

    monkeypatch.setattr(url_fetch, "http_fetcher", denied)

    code, _out, err = _run(capsys, "--origin", PLAIN_LINK, "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert err == (
        f"ragnart: refused: fetching {PLAIN_LINK} failed: {PLAIN_LINK} answered HTTP 403; nothing was captured\n"
    )
    assert fake.calls == []


def test_an_input_no_connector_owns_is_an_error_before_any_fetch(work, fake, capsys):
    code, _out, err = _run(capsys, "--origin", "mail://box/1", "--registry", "home")

    assert code == cli.EXIT_FATAL
    assert "no submitted connector owns mail://box/1" in err
    assert fake.calls == []


def test_a_canonical_uri_of_a_connector_the_registry_has_no_credentials_for_is_an_error(work, fake, monkeypatch, capsys):
    # The aws registry submits for examplestore only; the web fallback has no credentials there.
    plain_fetch = _one_part(b"# page\n", "md", PLAIN_LINK, None)
    monkeypatch.setattr(url_fetch, "http_fetcher", plain_fetch)

    code, _out, err = _run(capsys, "--origin", PLAIN_LINK, "--registry", "aws")

    assert code == cli.EXIT_FATAL
    assert "registry 'aws' has no submit credentials for connector 'web'" in err
    assert fake.calls == []


def test_a_registry_refusal_is_printed_and_exits_refused(work, fake, monkeypatch, capsys):
    def refuse(self, key, content, file_name, file_type, metadata=None):
        raise RegistryError(422, "key is outside the namespace")

    monkeypatch.setattr(FakeClient, "upsert_content", refuse)

    code, _out, err = _run(capsys, "--origin", SHARE_LINK, "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert err == f"ragnart: refused: registry home refused {FILE_URI}: key is outside the namespace\n"


def test_the_secret_never_reaches_the_output(work, fake, capsys):
    code, out, err = _run(capsys, "--origin", SHARE_LINK, "--registry", "home")

    assert code == cli.EXIT_OK
    for secret in SECRETS.values():
        assert secret not in out and secret not in err


def test_a_secret_file_readable_by_others_is_refused_and_nothing_is_sent(tmp_path, work, capsys, monkeypatch):
    # No fake here: the real client factory checks the secret file, which the card's loader does not read.
    secret = tmp_path / "card" / "secrets" / "home-examplestore"
    secret.chmod(0o644)

    code = cli.main(["add", "--origin", SHARE_LINK, "--registry", "home"])
    err = capsys.readouterr().err

    assert code == cli.EXIT_FATAL
    assert "readable by its group or by others" in err
    assert SECRETS["home-examplestore"] not in err


# ---------------------------------------------------------------------------
# Outside a notebook, the other forms are unchanged; inside one, the add is unchanged
# ---------------------------------------------------------------------------

def test_a_bare_add_outside_a_notebook_is_refused_as_before(tmp_path, work, fake, monkeypatch, capsys):
    (work / "report.md").write_text("# report\n", encoding="utf-8")
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: {"sources": {}})

    code, _out, err = _run(capsys, "report.md")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert err.startswith("ragnart: refused: not inside a ragnart project")
    assert fake.calls == []


def test_an_add_with_no_path_and_no_origin_is_a_usage_error(work, capsys):
    code, _out, err = _run(capsys)

    assert code == 2
    assert "the following arguments are required: <path>" in err


@pytest.mark.parametrize(
    ("flag", "extra"),
    [
        ("--no-commit", []),
        ("--page-url", ["https://page.example.invalid/x"]),
        ("--parent", ["mail://box/1"]),
        ("--primary", []),
    ],
)
def test_a_notebook_only_flag_is_refused_outside_a_notebook(work, fake, flag, extra, capsys):
    code, _out, err = _run(capsys, "--origin", FILE_URI, flag, *extra, "--registry", "home")

    assert code == 2
    assert f"{flag} goes only inside a notebook" in err
    assert fake.calls == []


def test_inside_a_notebook_an_origin_without_a_file_keeps_the_usage_error(tmp_path, monkeypatch, fake, capsys):
    nb = make_notebook(tmp_path, monkeypatch)
    monkeypatch.setattr(cli, "load_config", lambda *args, **kwargs: nb.config)
    monkeypatch.chdir(nb.root)

    code, _out, err = _run(capsys, "--origin", FILE_URI, "--no-commit")

    assert code == 2
    assert "the following arguments are required: <path>" in err
    assert fake.calls == []


# ---------------------------------------------------------------------------
# The wire: the real RegistryClient, through httpx.MockTransport
# ---------------------------------------------------------------------------

def test_a_fetched_item_goes_to_the_upsert_route_with_the_source_secret_as_bearer(work, monkeypatch, capsys):
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers["Authorization"]
        seen["body"] = request.read()
        return httpx.Response(202, json={"request_id": "req-9", "status": "received"})

    def client_for_transport(base_url, secret_file, **kwargs):
        http = httpx.Client(base_url=base_url, transport=httpx.MockTransport(handler))
        return RegistryClient(base_url, secret_file, http_client=http, **kwargs)

    monkeypatch.setattr(cli, "RegistryClient", client_for_transport)

    code, out, err = _run(capsys, "--origin", SHARE_LINK, "--registry", "home")

    assert code == cli.EXIT_OK, err
    assert seen["path"] == "/v1/upsert/bytes"
    assert seen["auth"] == "Bearer " + SECRETS["home-examplestore"]
    assert b'name="key"' in seen["body"] and FILE_URI.encode() in seen["body"]
    assert b'filename="item-7.pdf"' in seen["body"]
    assert b'"origin_title": "Item seven"' in seen["body"]
    assert out == f"{FILE_URI}  submitted to registry home\n"
