"""
Shared helpers for the client-side tests (ragnart search, ragnart registrars): a client card and secret files in a
tmp folder, and a fake registrar behind httpx.MockTransport.

Every host is a placeholder under the .invalid domain, and every secret is a placeholder. No test reaches the network:
search_client.TRANSPORT_FOR_TESTS is replaced by the MockTransport that make_transport() builds.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx
import yaml

from ragnart import search_client

SECRET_HOME = "placeholder-secret-home-0123456789abcdef"
SECRET_AWS = "placeholder-secret-aws-fedcba9876543210"

HOME_URL = "http://registrar-home.example.invalid:8100"
AWS_URL = "http://registrar-aws.example.invalid:8100"


def write_private(path: Path, text: str) -> str:
    """Write a file with owner-only mode, creating its folder. Return its path as a string."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.chmod(path, 0o600)
    return str(path)


def make_card(tmp_path: Path, registrars: dict[str, dict[str, str]] | None = None) -> str:
    """
    Write a client card with the given registrars (name -> {url, secret_file}) and return its path.

    The default card names two registrars in this order: home, then aws. Their secret files hold SECRET_HOME and
    SECRET_AWS, with a trailing newline, which read_secret strips.
    """
    if registrars is None:
        registrars = {
            "home": {"url": HOME_URL, "secret_file": str(tmp_path / "secrets" / "home")},
            "aws": {"url": AWS_URL, "secret_file": str(tmp_path / "secrets" / "aws")},
        }
    card_path = tmp_path / "client.yaml"
    write_private(card_path, yaml.safe_dump({"registrars": registrars}, sort_keys=False))
    write_private(tmp_path / "secrets" / "home", SECRET_HOME + "\n")
    write_private(tmp_path / "secrets" / "aws", SECRET_AWS + "\n")
    return str(card_path)


def search_body(
    good_hits: int = 1,
    reranked: bool = True,
    labels: tuple[str, ...] = ("Resource-3", "Resource-7"),
    scope_all: bool = True,
) -> dict[str, Any]:
    """A /v1/search response shaped as the registrar returns it, with one hit per label."""
    results = []
    for index, label in enumerate(labels, start=1):
        results.append({
            "id": index,
            "label": label,
            "source_path": f"/nas/notebook/resources/file-{index}.md",
            "source_id": "nas",
            "score": round(0.9 - 0.1 * index, 3),
            "content": f"Passage {index} text, with\nline breaks   and spacing.",
            "file_name": f"file-{index}.md",
            "file_type": "md",
            "session_title": "",
            "content_hash": f"hash-{index}",
            **({"rerank_score": round(3.21 - 2.17 * (index - 1), 2)} if reranked else {}),
        })
    return {
        "query": "what is this",
        "user": None,
        "scope": {
            "all": scope_all, "global": False,
            "projects": [{"id": "p1", "path": "/nas/notebook", "name": "notebook-a", "source_id": "nas"}],
            "sources": [],
        },
        "max_hits_per_source": 2,
        "reranked": reranked,
        "good_hits": good_hits,
        "results": results,
    }


def info_body(registrar: str = "home") -> dict[str, Any]:
    return {
        "registrar": registrar,
        "pipeline_version": "P1-test",
        "embedding_model": "embed-test-model",
        "reranker_model": "rerank-test-model",
        "retrieval_version": "R1-test",
        "min_relevance": 0.5,
        "sources": [
            {"id": "nas", "connector": "filesystem", "projects": True},
            {"id": "claude-code-test", "connector": "claude_code", "projects": False},
        ],
    }


def projects_body() -> dict[str, Any]:
    return {"projects": [
        {"id": "global", "path": None, "name": "global", "owner": "shared", "source_id": None,
         "tags": {}, "item_count": 3},
        {"id": "p1", "path": "/nas/notebook", "name": "notebook-a", "owner": "owner", "source_id": "nas",
         "tags": {}, "item_count": 2},
    ]}


class FakeRegistrars:
    """
    A table of fake registrars behind one MockTransport, keyed by host.

    Each entry: {"secret": str, "unreachable": bool, "search": dict|None, "info": dict|None, "projects": dict|None,
    "status": int|None}. A `status` overrides every answer with that HTTP status (for example 401 or 503). A missing
    body (None) answers 404. Every request is recorded in `requests`.
    """

    def __init__(self, table: dict[str, dict[str, Any]]) -> None:
        self.table = table
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        spec = self.table[request.url.host]
        if spec.get("unreachable"):
            raise httpx.ConnectError("connection refused", request=request)
        if spec.get("status"):
            return httpx.Response(spec["status"], json={"detail": "missing or invalid client secret"})
        if request.headers.get("authorization") != f"Bearer {spec['secret']}":
            return httpx.Response(401, json={"detail": "missing or invalid client secret"})
        key = {"/v1/search": "search", "/v1/info": "info", "/v1/projects": "projects"}.get(request.url.path)
        body = spec.get(key) if key else None
        if body is None:
            return httpx.Response(404, json={"detail": "Not Found"})
        return httpx.Response(200, content=json.dumps(body).encode("utf-8"),
                              headers={"content-type": "application/json"})

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def searches(self) -> list[httpx.Request]:
        return [r for r in self.requests if r.url.path == "/v1/search"]


def install(monkeypatch, fake: FakeRegistrars) -> None:
    """Route search_client's requests to the fake registrars for the rest of the test."""
    monkeypatch.setattr(search_client, "TRANSPORT_FOR_TESTS", fake.transport())


def standard_table(
    home: dict[str, Any] | None = None,
    aws: dict[str, Any] | None = None,
) -> dict[str, dict[str, Any]]:
    """
    The usual two registrars: home at HOME_URL, aws at AWS_URL, each answering with the usual bodies. Any key of
    `home` or `aws` overrides the default for that registrar.
    """
    def entry(secret: str, overrides: dict[str, Any] | None, registrar: str) -> dict[str, Any]:
        base = {"secret": secret, "unreachable": False, "search": search_body(),
                "info": info_body(registrar), "projects": projects_body()}
        base.update(overrides or {})
        return base

    return {
        "registrar-home.example.invalid": entry(SECRET_HOME, home, "home"),
        "registrar-aws.example.invalid": entry(SECRET_AWS, aws, "aws"),
    }
