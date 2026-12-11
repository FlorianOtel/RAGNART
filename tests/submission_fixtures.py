"""
Shared fixtures of the registry-level submission tests (R3b): a client card with a declared connector and two
registries, the secret files it names, a declared fetcher file, and a recording fake of the endpoint client.

Placeholders only: the hosts are *.invalid, the connector is 'examplestore', the sources are '<registry>-examplestore'
and '<registry>-web'. The secrets are fixed strings that a test checks never reach stdout or stderr.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from ragnart import cli

HOME_SEARCH = "http://registry-home.example.invalid:8100"
HOME_INGEST = "http://registry-home.example.invalid:8101"
AWS_SEARCH = "http://registry-aws.example.invalid:8100"
AWS_INGEST = "http://registry-aws.example.invalid:8101"

# The secret of each endpoint source the card names. Never printed by the commands; tests assert that.
SECRETS = {
    "home-examplestore": "secret-home-examplestore-0001",
    "home-web": "secret-home-web-0002",
    "aws-examplestore": "secret-aws-examplestore-0003",
}

# The declared fetcher. A URI with 'transient' in it fails with a transient error; any other fetch returns the item
# under its canonical examplestore:// URI, which is a different scheme from the https share link the add was given.
FETCHER_SOURCE = '''\
import os

from ragnart.url_fetch import FetchedItem, FetchTransientError, Part


def fetch(uri, dest_dir):
    if "transient" in uri:
        raise FetchTransientError("connection reset by peer")
    path = os.path.join(dest_dir, "target.pdf")
    with open(path, "wb") as handle:
        handle.write(b"%PDF-1.4 fake bytes")
    return FetchedItem(uri="examplestore://drive-1/item-7", parts=[Part(
        path=path,
        file_type="pdf",
        part_uri="examplestore://drive-1/item-7",
        title="Item seven",
    )])
'''

CONNECTORS = [
    {
        "type": "examplestore",
        "schemes": ["examplestore"],
        "hosts": ["share.example.invalid"],
        "fetcher": "fetchers/examplestore.py:fetch",
    },
]


def write_private(path: Path, text: str) -> None:
    """Write a file readable by its owner only (mode 600), creating its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o600)


def default_registries(card_dir: Path) -> dict:
    """
    The card's registries: home submits for examplestore and web, aws for examplestore only. The secret files are
    absolute paths in card_dir/secrets, since the loader expands ~ but does not resolve a relative secret path.
    """
    secrets = card_dir / "secrets"
    return {
        "home": {
            "url": HOME_SEARCH,
            "secret_file": str(secrets / "home-search"),
            "ingest_url": HOME_INGEST,
            "submit": {
                "examplestore": {"source_id": "home-examplestore", "secret_file": str(secrets / "home-examplestore")},
                "web": {"source_id": "home-web", "secret_file": str(secrets / "home-web")},
            },
        },
        "aws": {
            "url": AWS_SEARCH,
            "secret_file": str(secrets / "aws-search"),
            "ingest_url": AWS_INGEST,
            "submit": {
                "examplestore": {"source_id": "aws-examplestore", "secret_file": str(secrets / "aws-examplestore")},
            },
        },
    }


def make_card(
    tmp_path: Path,
    registries: dict | None = None,
    connectors: list | None = None,
    *,
    with_connectors: bool = True,
) -> str:
    """
    Write a client card in tmp_path/card, with its fetcher and its secret files beside it, and return the card's path.

    The card's folder is tmp_path/card, so the relative fetcher path resolves there. Pass with_connectors=False for a
    card with no connectors block. registries and connectors replace the defaults when given.
    """
    card_dir = tmp_path / "card"
    write_private(card_dir / "fetchers" / "examplestore.py", FETCHER_SOURCE)
    for name, secret in SECRETS.items():
        write_private(card_dir / "secrets" / name, secret + "\n")
    for name in ("home-search", "aws-search"):
        write_private(card_dir / "secrets" / name, "search-" + name + "\n")
    data: dict = {}
    if with_connectors:
        data["connectors"] = CONNECTORS if connectors is None else connectors
    data["registries"] = default_registries(card_dir) if registries is None else registries
    card_path = card_dir / "client.yaml"
    write_private(card_path, yaml.safe_dump(data, sort_keys=False))
    return str(card_path)


class FakeRegistry:
    """
    Stands in for the endpoint client. It records each client the commands make (the registry's ingestion URL and the
    source id and secret file the card gave it) and each call made on it.
    """

    def __init__(self) -> None:
        self.made: list[dict] = []
        self.calls: list[tuple[str, dict]] = []

    def factory(self, entry: dict, creds: dict) -> "FakeClient":
        self.made.append({"ingest_url": entry["ingest_url"], "source_id": creds["source_id"],
                          "secret_file": creds["secret_file"]})
        return FakeClient(self)


class FakeClient:
    """One fake endpoint client: records its calls on the FakeRegistry and answers like the API's 202."""

    def __init__(self, log: FakeRegistry) -> None:
        self._log = log

    def upsert_bytes(self, path, key, file_type, modified_at=None, *, owner=None, tag=None, project_id=None,
                     metadata=None):
        self._log.calls.append(("upsert_bytes", {"path": path, "key": key, "file_type": file_type,
                                                 "metadata": metadata}))
        return {"request_id": "req-1", "status": "received"}

    def upsert_content(self, key, content, file_name, file_type, metadata=None):
        self._log.calls.append(("upsert_content", {"key": key, "content": content, "file_name": file_name,
                                                   "file_type": file_type, "metadata": metadata}))
        return {"request_id": "req-2", "status": "received"}

    def upsert_parts(self, key, parts, metadata=None, **_item_fields):
        self._log.calls.append(("upsert_parts", {"key": key, "parts": parts, "metadata": metadata}))
        return {"request_id": "req-4", "status": "received"}

    def delete(self, key):
        self._log.calls.append(("delete", {"key": key}))
        return {"request_id": "req-3", "status": "received"}

    def close(self) -> None:
        return None


def install_fake_registry(monkeypatch) -> FakeRegistry:
    """Replace the endpoint client factory of the CLI with a FakeRegistry and return it."""
    fake = FakeRegistry()
    monkeypatch.setattr(cli, "_submission_client", fake.factory)
    return fake


def outside_notebook(tmp_path: Path, monkeypatch, card: str) -> Path:
    """
    Point RAGNART_CLIENT_CARD at card, drop RAGNART_CONFIG, and change into tmp_path/work, which is not in a notebook.
    Return that folder.
    """
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    monkeypatch.delenv("RAGNART_CONFIG", raising=False)
    monkeypatch.setenv("RAGNART_CLIENT_CARD", card)
    monkeypatch.chdir(work)
    return work
