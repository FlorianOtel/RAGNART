"""
Tests of `ragnart add --origin <uri>` (no file) for an item that its connector gives as several parts (D91).

One part is sent as before, through upsert_content, keyed by its part URI. Several parts are sent as one item through
upsert_parts, keyed by the input URI, with the connector that owns that URI (the same connector `remove --origin` uses).
The fetch is a fake that writes its parts into the fetch folder; the endpoint client is the recording fake, except in
the wire test, which sends through the real RegistryClient over httpx.MockTransport.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from ragnart import cli, url_fetch
from ragnart.endpoint_client import RegistryClient, RegistryError
from ragnart.url_fetch import FetchedItem, Part
from submission_fixtures import SECRETS, FakeClient, install_fake_registry, make_card, outside_notebook

FILE_URI = "examplestore://drive-1/item-7"
SHARE_LINK = "https://share.example.invalid/x/abc"
PART_A = FILE_URI + "/attachment/a"
PART_B = FILE_URI + "/attachment/b"


def _parts_fetch(*specs, uri=FILE_URI):
    """
    A fetch that writes one file per spec (data, file_type, part_uri, title) into its dest_dir and returns the item: its
    canonical URI is uri (the input URI by default).
    """

    def fetch(requested, dest_dir):
        out = []
        for index, (data, file_type, part_uri, title) in enumerate(specs):
            path = Path(dest_dir) / f"part-{index}.{file_type}"
            path.write_bytes(data)
            out.append(Part(path=str(path), file_type=file_type, part_uri=part_uri, title=title))
        return FetchedItem(uri=uri, parts=out)

    return fetch


@pytest.fixture(autouse=True)
def no_real_config(monkeypatch):
    """The no-file route never reads ragnart.yaml."""
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)

    def tripwire(*args, **kwargs):
        raise AssertionError("this route must not read ragnart.yaml")

    monkeypatch.setattr(cli, "load_config", tripwire)


@pytest.fixture
def work(tmp_path, monkeypatch):
    return outside_notebook(tmp_path, monkeypatch, make_card(tmp_path))


@pytest.fixture
def fake(monkeypatch):
    return install_fake_registry(monkeypatch)


@pytest.fixture
def fetch_with(monkeypatch):
    """Make the fetch of every URI the given fetch function."""

    def install(fetch):
        monkeypatch.setattr(cli, "fetcher_for_uri", lambda uri, connectors, base_dir=None: fetch)

    return install


def _run(capsys, *argv) -> tuple[int, str, str]:
    code = cli.main(["add", *argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_two_parts_are_sent_as_one_item_keyed_by_the_input_uri(work, fake, fetch_with, capsys):
    fetch_with(_parts_fetch((b"# Alpha\n", "md", PART_A, "Alpha"), (b"a,b\n1,2\n", "csv", PART_B, None)))

    code, out, err = _run(capsys, "--origin", FILE_URI, "--registry", "home", "--title", "Item seven")

    assert code == cli.EXIT_OK, err
    [(method, call)] = fake.calls
    assert method == "upsert_parts"
    assert call["key"] == FILE_URI
    assert [(file_type, part_uri, title) for _path, file_type, part_uri, title in call["parts"]] == [
        ("md", PART_A, "Alpha"),
        ("csv", PART_B, None),
    ]
    assert set(call["metadata"]) == {"origin_title", "origin_at"}
    assert call["metadata"]["origin_title"] == "Item seven"
    assert fake.made[0]["source_id"] == "home-examplestore"
    assert out == f"{FILE_URI}  submitted to registry home (2 parts)\n"


def test_one_part_still_goes_to_upsert_content_keyed_by_its_part_uri(work, fake, fetch_with, capsys):
    fetch_with(_parts_fetch((b"# Only\n", "md", PART_A, "Only")))

    code, out, err = _run(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_OK, err
    [(method, call)] = fake.calls
    assert method == "upsert_content"
    assert call["key"] == FILE_URI
    assert out == f"{FILE_URI}  submitted to registry home\n"


def test_a_share_link_of_several_parts_is_keyed_by_the_canonical_uri_the_fetch_returns(work, fake, fetch_with, capsys):
    """The key is the item's canonical URI, not the link the user gave; its connector is the one that owns that URI."""
    fetch_with(_parts_fetch((b"# Alpha\n", "md", PART_A, "Alpha"), (b"a,b\n1,2\n", "csv", PART_B, None)))

    code, out, err = _run(capsys, "--origin", SHARE_LINK, "--registry", "home")

    assert code == cli.EXIT_OK, err
    [(method, call)] = fake.calls
    assert method == "upsert_parts"
    assert call["key"] == FILE_URI
    assert fake.made[0]["source_id"] == "home-examplestore"
    assert out == f"{FILE_URI}  submitted to registry home (2 parts)\n"


def test_a_share_link_of_one_part_is_keyed_by_the_canonical_uri_the_fetch_returns(work, fake, fetch_with, capsys):
    fetch_with(_parts_fetch((b"# Only\n", "md", PART_A, "Only")))

    code, out, err = _run(capsys, "--origin", SHARE_LINK, "--registry", "home")

    assert code == cli.EXIT_OK, err
    [(method, call)] = fake.calls
    assert method == "upsert_content"
    assert call["key"] == FILE_URI
    assert fake.made[0]["source_id"] == "home-examplestore"
    assert out == f"{FILE_URI}  submitted to registry home\n"


def test_a_fetch_that_gives_no_parts_is_refused_and_nothing_is_sent(work, fake, fetch_with, capsys):
    fetch_with(_parts_fetch())

    code, _out, err = _run(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "gave no parts" in err
    assert fake.calls == []


def test_an_item_the_listing_shows_over_the_caps_is_refused_and_nothing_is_sent(work, fake, fetch_with, capsys):
    def fetch(uri, dest_dir):
        raise url_fetch.ItemTooLarge("too many parts listed: 60 > 50 part cap")

    fetch_with(fetch)

    code, _out, err = _run(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert "too many parts listed: 60 > 50 part cap" in err
    assert fake.calls == []


def test_a_registry_refusal_of_several_parts_is_printed_and_exits_refused(work, fake, fetch_with, monkeypatch, capsys):
    fetch_with(_parts_fetch((b"# A\n", "md", PART_A, None), (b"# B\n", "md", PART_B, None)))

    def refuse(self, key, parts, metadata=None, **_item_fields):
        raise RegistryError(422, "key outside the namespace")

    monkeypatch.setattr(FakeClient, "upsert_parts", refuse)

    code, _out, err = _run(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_NOTEBOOK_REFUSED
    assert f"registry home refused {FILE_URI}: key outside the namespace" in err


def test_several_parts_go_to_the_parts_route_on_the_wire_with_the_source_secret(work, fetch_with, monkeypatch, capsys):
    fetch_with(_parts_fetch((b"# Alpha\n", "md", PART_A, "Alpha"), (b"a,b\n1,2\n", "csv", PART_B, None)))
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

    code, out, err = _run(capsys, "--origin", FILE_URI, "--registry", "home")

    assert code == cli.EXIT_OK, err
    assert seen["path"] == "/v1/upsert/parts"
    assert seen["auth"] == "Bearer " + SECRETS["home-examplestore"]
    body = seen["body"]
    assert b'name="files"' in body and b'filename="part-0"' in body and b'filename="part-1"' in body
    entries = json.loads(body.split(b'name="parts_metadata"\r\n\r\n', 1)[1].split(b"\r\n", 1)[0])
    assert entries == [
        {"file_type": "md", "part_uri": PART_A, "title": "Alpha"},
        {"file_type": "csv", "part_uri": PART_B, "title": None},
    ]
    assert out == f"{FILE_URI}  submitted to registry home (2 parts)\n"
