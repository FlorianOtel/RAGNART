"""
Tests of `ragnart remove --origin <uri> [--registry NAME]` (R3b, PD2): the registry and the connector are resolved as
for add (the card's sole registry or --registry; the connector that owns the URI's scheme), the removal is sent as the
endpoint source the card names, and the verb works inside a notebook as well as outside one. `ragnart rm` is not
touched here (its tests stay in the notebook suites).

The card and the endpoint client are the shared fixtures (submission_fixtures); the endpoint client is a recording
fake. Placeholders only.
"""

from __future__ import annotations

import json

import httpx
import pytest

from notebook_fakes import make_notebook
from ragnart import cli
from ragnart.endpoint_client import RegistryClient, RegistryError
from submission_fixtures import (
    SECRETS,
    FakeClient,
    default_registries,
    install_fake_registry,
    make_card,
    outside_notebook,
)

FILE_URI = "examplestore://drive-1/item-7"
PLAIN_LINK = "https://unclaimed.example.invalid/page"


@pytest.fixture(autouse=True)
def no_real_config(monkeypatch):
    """The removal never reads ragnart.yaml: load_config is a tripwire."""
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)

    def tripwire(*args, **kwargs):
        raise AssertionError("remove must not read ragnart.yaml")

    monkeypatch.setattr(cli, "load_config", tripwire)


@pytest.fixture
def work(tmp_path, monkeypatch):
    return outside_notebook(tmp_path, monkeypatch, make_card(tmp_path))


@pytest.fixture
def fake(monkeypatch):
    return install_fake_registry(monkeypatch)


def _remove(capsys, *argv) -> tuple[int, str, str]:
    code = cli.main(["remove", *argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_remove_sends_the_delete_for_the_uri_as_the_connectors_source(work, fake, capsys):
    code, out, err = _remove(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_OK, err
    assert fake.calls == [("delete", {"key": FILE_URI})]
    assert fake.made == [{
        "ingest_url": "http://registry-home.example.invalid:8101",
        "source_id": "home-examplestore",
        "secret_file": str(work.parent / "card" / "secrets" / "home-examplestore"),
    }]
    assert out == f"{FILE_URI}  removal sent to registry home\n"


def test_remove_of_a_web_uri_uses_the_web_source(work, fake, capsys):
    code, out, _err = _remove(capsys, "--origin", PLAIN_LINK, "--registry", "home")

    assert code == cli.EXIT_OK
    assert fake.calls == [("delete", {"key": PLAIN_LINK})]
    assert fake.made[0]["source_id"] == "home-web"
    assert out == f"{PLAIN_LINK}  removal sent to registry home\n"


def test_the_sole_registry_of_the_card_is_the_default_for_remove(tmp_path, monkeypatch, fake, capsys):
    only_home = default_registries(tmp_path / "card")
    only_home.pop("aws")
    outside_notebook(tmp_path, monkeypatch, make_card(tmp_path, registries=only_home))

    code, out, _err = _remove(capsys, "--origin", FILE_URI)

    assert code == cli.EXIT_OK
    assert fake.made[0]["ingest_url"] == "http://registry-home.example.invalid:8101"
    assert out == f"{FILE_URI}  removal sent to registry home\n"


def test_several_registries_without_the_flag_are_an_error_that_lists_them(work, fake, capsys):
    code, _out, err = _remove(capsys, "--origin", FILE_URI)

    assert code == cli.EXIT_FATAL
    assert "names 2 registries (home, aws): give one with --registry NAME" in err
    assert fake.calls == []


def test_an_unknown_registry_is_an_error(work, fake, capsys):
    code, _out, err = _remove(capsys, "--origin", FILE_URI, "--registry", "nowhere")

    assert code == cli.EXIT_FATAL
    assert "no registry 'nowhere' in the client card (registries: home, aws)" in err
    assert fake.calls == []


def test_a_uri_no_connector_owns_is_an_error_and_nothing_is_sent(work, fake, capsys):
    code, _out, err = _remove(capsys, "--origin", "mail://box/1", "--registry", "home")

    assert code == cli.EXIT_FATAL
    assert "no submitted connector owns mail://box/1" in err
    assert fake.calls == []


def test_a_registry_without_credentials_for_the_connector_is_an_error(work, fake, capsys):
    # The aws registry submits for examplestore only, so it has no web credentials to remove a web item with.
    code, _out, err = _remove(capsys, "--origin", PLAIN_LINK, "--registry", "aws")

    assert code == cli.EXIT_FATAL
    assert "registry 'aws' has no submit credentials for connector 'web'" in err
    assert fake.calls == []


def test_a_registry_refusal_is_printed_and_exits_refused(work, fake, monkeypatch, capsys):
    def refuse(self, key):
        raise RegistryError(404, "no such item")

    monkeypatch.setattr(FakeClient, "delete", refuse)

    code, _out, err = _remove(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert err == f"ragnart: refused: registry home refused the removal of {FILE_URI}: no such item\n"


def test_a_malformed_uri_is_refused_before_anything_is_sent(work, fake, capsys):
    code, _out, err = _remove(capsys, "--origin", "mail:/box/1")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert err == "ragnart: refused: --origin 'mail:/box/1' is not a URI of the form <scheme>://...\n"
    assert fake.calls == []


def test_the_secret_never_reaches_the_output(work, fake, capsys):
    code, out, err = _remove(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_OK
    for secret in SECRETS.values():
        assert secret not in out and secret not in err


def test_remove_works_inside_a_notebook_too(tmp_path, monkeypatch, fake, capsys):
    nb = make_notebook(tmp_path, monkeypatch)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", make_card(tmp_path))
    monkeypatch.chdir(nb.root)

    code, out, _err = _remove(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_OK
    assert fake.calls == [("delete", {"key": FILE_URI})]
    assert out == f"{FILE_URI}  removal sent to registry home\n"


def test_remove_requires_an_origin(work, capsys):
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["remove"])

    assert excinfo.value.code == 2
    assert "--origin" in capsys.readouterr().err


def test_remove_posts_the_key_to_the_delete_route_with_the_source_secret(work, monkeypatch, capsys):
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["auth"] = request.headers["Authorization"]
        seen["json"] = request.read()
        return httpx.Response(202, json={"request_id": "req-4", "status": "received"})

    def client_for_transport(base_url, secret_file, **kwargs):
        http = httpx.Client(base_url=base_url, transport=httpx.MockTransport(handler))
        return RegistryClient(base_url, secret_file, http_client=http, **kwargs)

    monkeypatch.setattr(cli, "RegistryClient", client_for_transport)

    code, out, err = _remove(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_OK, err
    assert seen["path"] == "/v1/delete"
    assert seen["auth"] == "Bearer " + SECRETS["home-examplestore"]
    assert json.loads(seen["json"]) == {"key": FILE_URI}
    assert out == f"{FILE_URI}  removal sent to registry home\n"
