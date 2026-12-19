"""
Shared test helpers for the D69 collateral tests (the format check, `collateral check`, commit refusal rows and
`ls-files --links`): a notebook on an admitted crawl root, a FakeRegistry that completes every upload at once, and a
folder of source files outside the notebook.

No live registry is contacted and no configuration file is read: the config is a dict, as the tests in
test_notebook_collateral_show.py build it. Placeholders only: the notebook is ACME-Q2, the registry is `home`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from conftest import copy_test_catalogue
from ragnart import notebook
from ragnart.hashing import hash_file
from ragnart.lock import ENV_HOLDERS
from ragnart.notebook import _format_references, add, commit, init, read_index
from ragnart.origin_fetch import FetchedOrigin, OriginFetchError

PROJECT_NAME = "ACME-Q2"
REGISTRY = "home"


class FakeRegistry:
    """Stands in for RegistryClient: every upload completes at once, and its hash is held as the registry's."""

    def __init__(self) -> None:
        self.held: dict[str, str] = {}
        self.upserts: list[str] = []
        self._requests: dict[str, tuple[str, str]] = {}
        self.projects: dict[str, str] = {}
        # When set, every completed status carries this chunk_count (the registry's answer, LF-17); None omits the field.
        self.chunk_count: int | None = None

    def publish_project(self, project_id, name, path=None, *, owner=None, tags=None, move=False):
        """Like the registry's copy guard: a known project published at another path is refused unless move is set."""
        registered = self.projects.get(project_id)
        if registered is not None and path is not None and path != registered and not move:
            return {
                "refused": True,
                "reason": (f"project {project_id} ({name!r}) is registered at {registered!r}, not at {path!r}; "
                           "send move: true for a move, nothing for a copy"),
                "registered_path": registered,
            }
        if path is not None:
            self.projects[project_id] = path
        return {"published": True}

    def upsert_bytes(
        self, path, key, file_type, modified_at=None, *, owner=None, tag=None, project_id=None, metadata=None,
    ):
        _size, digest = hash_file(path)
        self.upserts.append(key)
        request_id = f"req-{len(self._requests) + 1}"
        self._requests[request_id] = (key, digest)
        return {"request_id": request_id, "status": "received"}

    def wait(self, request_id, timeout_seconds=90, poll_interval_seconds=2.0):
        key, digest = self._requests[request_id]
        self.held[key] = digest
        answer = {"status": "completed", "content_hash": digest, "admission_reason": None, "error": None}
        if self.chunk_count is not None:
            answer["chunk_count"] = self.chunk_count
        return answer

    def items(self, project_id=None):
        prefix = f"ragnart://{project_id}/"
        return [{"key": k, "content_hash": d, "chunk_count": 1} for k, d in self.held.items() if k.startswith(prefix)]

    def delete(self, key):
        self.held.pop(key, None)
        return {"request_id": "req-delete", "status": "received"}


@dataclass
class Notebook:
    """An initialised notebook, the config add and commit read, the fake registry, and a folder of source files."""

    root: Path
    config: dict
    registry: FakeRegistry
    downloads: Path

    def add_resource(self, name: str, text: str, page_url: str | None = None) -> None:
        source = write_text(self.downloads / name, text)
        fetched_at = "2026-12-01T10:00:00+00:00" if page_url else None
        add([str(source)], self.root, self.registry, self.config, page_url=page_url, fetched_at=fetched_at)

    def write_collateral(self, name: str, text: str, do_commit: bool = True) -> Path:
        path = write_text(self.root / "collateral" / name, text)
        if do_commit:
            commit(self.root, self.registry, self.config)
        return path


def link_citations(root: Path, text: str) -> str:
    """
    The fixture text with each Resource-N or Collateral-N the notebook holds written as the link the D69 format check
    requires, [Label](<target>), the target being the one notebook._format_references gives for it.

    Fixtures cite in the short form (a bracketed or a bare label); they are linked here before they are written as
    collateral, so the collateral is valid and commits. A label the notebook does not hold is left as it is, so its
    commit is refused, and the test shows that.
    """
    targets, _removed = _format_references(read_index(root), root)

    def linked(match: re.Match) -> str:
        label = match.group(1)
        return f"[{label}]({targets[label]})" if label in targets else match.group(0)

    text = re.sub(r"\[(Resource-\d+|Collateral-\d+)\](?!\()", linked, text)
    return re.sub(r"(?<![\w\[/])((?:Resource|Collateral)-\d+)(?![\w\]/(])", linked, text)


def stub_origin_fetch(monkeypatch, outcomes: dict) -> list[str]:
    """
    Replace notebook.fetch_origin (the one origin fetch of commit) with a stub, and return the list the stub appends each
    fetched URI to. `outcomes` maps a URI to what its fetch gives: bytes (a fragment of type md), a (bytes, file type)
    pair, or an OriginFetchError, which is raised. A URI not in `outcomes` fails the test.
    """
    calls: list[str] = []

    def fake(uri, config, dest_dir, *, config_dir=None, transport=None):
        calls.append(uri)
        outcome = outcomes[uri]
        if isinstance(outcome, OriginFetchError):
            raise outcome
        data, file_type = outcome if isinstance(outcome, tuple) else (outcome, "md")
        path = Path(dest_dir) / f"fetched.{file_type}"
        path.write_bytes(data)
        return FetchedOrigin(path=str(path), file_type=file_type, title=None, modified_at=None, version=None)

    monkeypatch.setattr(notebook, "fetch_origin", fake)
    return calls


def write_text(path: Path, text: str) -> Path:
    """Write a text file, making its folder first, and return the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def make_notebook(tmp_path: Path, monkeypatch) -> Notebook:
    """An initialised notebook on the ingestion host, with no ragnart run wrapper and a folder of sources beside it."""
    monkeypatch.delenv(ENV_HOLDERS, raising=False)
    crawl = tmp_path / "crawl"
    crawl.mkdir()
    secret = tmp_path / "nas.secret"
    secret.write_text("not-a-real-secret", encoding="utf-8")
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    config = {
        "db_base_path": str(tmp_path / "db"),
        "sources": copy_test_catalogue(),
        "registry": {"name": REGISTRY},
        "shared": {"owner": "test-owner", "nfs_roots": [str(crawl), str(downloads)]},
        "rag": {"nas_ingest": {"secrets": {"nas": str(secret)}}},
    }
    registry = FakeRegistry()
    init(PROJECT_NAME, crawl, registry, config)
    return Notebook(root=crawl / PROJECT_NAME, config=config, registry=registry, downloads=downloads)
