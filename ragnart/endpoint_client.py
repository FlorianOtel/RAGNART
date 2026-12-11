"""
Client for the RAGNART ingestion API (v0.3 session B1): the endpoint host's side of ragnart/ingest_api.py.

An endpoint host (the operator's Mac, in B1) submits its items to the registry through the ingestion API.
RegistryClient has one method per API endpoint. Each method sends the request the API expects and returns
the answer as a dict (or a list, for items). Every failure the registry reports, except the 409 refusal of a
project publish, raises RegistryError.

Dependencies: httpx only. This module loads no docling, qdrant_client or embedder. The import contract
is enforced by tests/test_ingestion_side_imports.py.

The secret: RegistryClient reads it once, from a file, when it is made. The secret is sent only as the Bearer
header of each request. It is never logged, and it is not part of repr() or of any exception message.
"""

from __future__ import annotations

import json
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

# The statuses after which a request will not change again. `wait()` stops polling on any of them.
# Anything else ('received', 'processing') means the registry has not finished with the request yet.
TERMINAL_STATUSES = ("completed", "ignored", "failed")


class RegistryError(Exception):
    """
    The registry answered with a failure status.

    status_code: the HTTP status the registry returned.
    detail:      the registry's error detail (the 'detail' field of its JSON answer, or the raw body text).
                 The registry never echoes a source secret, so neither field can carry one.
    """

    def __init__(self, status_code: int, detail: Any) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"registry answered HTTP {status_code}: {detail}")


def _error_detail(response: httpx.Response) -> Any:
    """
    Return the detail of a failed answer: the JSON 'detail' field when there is one, else the body.

    A JSON body without 'detail' (the 409 refusal of a project publish, for example) is returned whole.
    A body that is not JSON is returned as text.
    """
    try:
        body = response.json()
    except ValueError:
        return response.text
    if isinstance(body, dict) and "detail" in body:
        return body["detail"]
    return body


def _json_or_raise(response: httpx.Response) -> Any:
    """Return the JSON body of a successful answer, or raise RegistryError for any other status."""
    if response.is_success:
        return response.json()
    raise RegistryError(response.status_code, _error_detail(response))


def _item_fields(owner: str | None, tag: str | None, project_id: str | None) -> dict:
    """
    The per-item fields of an upsert, as they go on the wire: each one only when it was given.

    A field left out is absent from the request, so the registry applies its own default for it (the
    source's owner, an empty tag, the 'global' project). An endpoint that never sends these fields
    therefore sends the same request as before session B2.
    """
    fields = {}
    if owner is not None:
        fields["owner"] = owner
    if tag is not None:
        fields["tag"] = tag
    if project_id is not None:
        fields["project_id"] = project_id
    return fields


def _package_version() -> str:
    """The installed version of the ragnart package, or 'unknown' when it has no package metadata."""
    try:
        return version("ragnart")
    except PackageNotFoundError:
        return "unknown"


class RegistryClient:
    """
    One endpoint source's connection to the registry's ingestion API.

    Args:
        base_url:    The API's base URL, e.g. 'http://<registry>:8101'.
        secret_file: A file holding the source's secret. Surrounding whitespace is stripped.
        timeout:     Seconds to wait for one request.
        source_id:   The id of the source this client submits for; it goes in the User-Agent header only.
        agent:       The program name sent in the User-Agent header, so the registry's log shows who submitted:
                     'ragnart-endpoint' (the Mac runner) or 'ragnart-nas-ingest' (the NAS ingestion run).
                     The header reads '<agent>/<package version> (source <source id>)'.
        http_client: Optional httpx.Client to send through instead of a new one. Tests pass a client
                     bound to the API app; in that case base_url is kept for repr() only.

    Raises:
        ValueError: the secret file is empty. The message names the file, never its content.
    """

    def __init__(
        self,
        base_url: str,
        secret_file: str | Path,
        timeout: float = 60,
        *,
        source_id: str = "unknown",
        agent: str = "ragnart-client",
        http_client: httpx.Client | None = None,
    ) -> None:
        # Read once. A later change to the file does not affect this client.
        secret = Path(secret_file).read_text(encoding="utf-8").strip()
        if not secret:
            raise ValueError(f"secret file {secret_file} is empty")
        self._secret = secret
        self._base_url = base_url
        # Identifies the caller in the registry's log. Built once: it holds no secret.
        self._user_agent = f"{agent}/{_package_version()} (source {source_id})"
        if http_client is not None:
            self._http = http_client
        else:
            self._http = httpx.Client(base_url=base_url, timeout=timeout)

    def __repr__(self) -> str:
        """Name the registry only. The secret is never shown."""
        return f"RegistryClient(base_url={self._base_url!r})"

    def close(self) -> None:
        """Close the underlying HTTP connection pool."""
        self._http.close()

    # ------------------------------------------------------------------
    # Requests

    def _send(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """Send one request with this source's Bearer secret. The answer is returned unchecked."""
        headers = {"Authorization": f"Bearer {self._secret}", "User-Agent": self._user_agent}
        return self._http.request(method, path, headers=headers, **kwargs)

    # ------------------------------------------------------------------
    # Writes: each one returns the API's 202 answer, {request_id, status}

    def upsert_bytes(
        self,
        path: str,
        key: str,
        file_type: str,
        modified_at: str | None = None,
        *,
        owner: str | None = None,
        tag: str | None = None,
        project_id: str | None = None,
        metadata: dict | None = None,
    ) -> dict:
        """
        Submit one local file's bytes as an upsert.

        The file is opened here and streamed by httpx while it is sent, so a large file is never read
        into memory whole. file_type is the declared type (the API checks it against its include list).
        modified_at, when given, must be an ISO-8601 string with a UTC offset.
        owner, tag and project_id are optional and sent only when given: owner only to a source with
        no fixed owner (the API refuses it otherwise), project_id must name a store project or 'global'.
        metadata, when given, is sent as the 'metadata' form field, JSON-encoded, as upsert_text sends it
        in its JSON body. For a ragnart:// key the API accepts the 'label' field (a notebook item's reference
        label) and the origin fields 'origin_uri' (the copy's page URL or external URI), 'origin_title' (an
        external origin's title) and 'origin_at' (the page's fetched_at or the external accessed_at); any other
        field is refused with 422.
        """
        data = {"key": key, "file_type": file_type}
        if modified_at is not None:
            data["modified_at"] = modified_at
        if metadata is not None:
            # A multipart form carries strings only, so the metadata object travels as its JSON text.
            data["metadata"] = json.dumps(metadata)
        data.update(_item_fields(owner, tag, project_id))
        with open(path, "rb") as stream:
            response = self._send(
                "POST", "/v1/upsert/bytes",
                data=data,
                files={"file": (Path(path).name, stream)},
            )
        return _json_or_raise(response)

    def upsert_content(
        self,
        key: str,
        content: bytes,
        file_name: str,
        file_type: str,
        metadata: dict | None = None,
    ) -> dict:
        """
        Submit bytes held in memory as an upsert: the payload of an item a connector fetched on this host.

        The same route and form fields as upsert_bytes, without a local file. file_name is the multipart file name
        (the registry names the item by its origin_title when the request gives one). metadata is sent as in upsert_bytes.
        """
        data = {"key": key, "file_type": file_type}
        if metadata is not None:
            data["metadata"] = json.dumps(metadata)
        response = self._send(
            "POST", "/v1/upsert/bytes",
            data=data,
            files={"file": (file_name, content)},
        )
        return _json_or_raise(response)

    def upsert_parts(
        self,
        key: str,
        parts: list[tuple[str | bytes, str, str, str | None]],
        *,
        metadata: dict | None = None,
        owner: str | None = None,
        tag: str | None = None,
        project_id: str | None = None,
    ) -> dict:
        """
        Submit one multi-part item (POST /v1/upsert/parts): several parts under one key, as one request.

        parts is a list of (content, file_type, part_uri, title) in order. content is a local file's path (streamed) or the
        part's bytes in memory. file_type is the part's declared type; part_uri its identity (opaque, non-empty); title its
        title or None. The files travel as part-0, part-1, ... (the registry names them itself), and parts_metadata
        carries the entries in the same order. metadata, owner, tag and project_id are as upsert_bytes sends them.
        """
        if not parts:
            raise ValueError("upsert_parts needs at least one part")
        handles = []
        try:
            files = []
            entries = []
            for index, (content, file_type, part_uri, title) in enumerate(parts):
                if isinstance(content, bytes):
                    payload = content
                else:
                    handle = open(content, "rb")
                    handles.append(handle)
                    payload = handle
                files.append(("files", (f"part-{index}", payload)))
                entries.append({"file_type": file_type, "part_uri": part_uri, "title": title})
            data = {"key": key, "parts_metadata": json.dumps(entries)}
            if metadata is not None:
                data["metadata"] = json.dumps(metadata)
            data.update(_item_fields(owner, tag, project_id))
            response = self._send("POST", "/v1/upsert/parts", data=data, files=files)
        finally:
            for handle in handles:
                handle.close()
        return _json_or_raise(response)

    def upsert_text(
        self,
        key: str,
        text: str,
        metadata: dict | None = None,
        modified_at: str | None = None,
        *,
        owner: str | None = None,
        tag: str | None = None,
        project_id: str | None = None,
    ) -> dict:
        """
        Submit one item's rendered text as an upsert (claude_code and opencode sources).

        metadata holds the chat fields. owner, tag and project_id are optional, as in upsert_bytes.
        """
        body = {"key": key, "text": text, "metadata": metadata, "modified_at": modified_at}
        body.update(_item_fields(owner, tag, project_id))
        return _json_or_raise(self._send("POST", "/v1/upsert/text", json=body))

    def delete(self, key: str) -> dict:
        """Ask the registry to remove one item of this source."""
        return _json_or_raise(self._send("POST", "/v1/delete", json={"key": key}))

    def change_key(self, key: str, new_key: str) -> dict:
        """Ask the registry to move one item to a new key. Its points are kept, nothing is re-embedded."""
        return _json_or_raise(self._send("POST", "/v1/change-key", json={"key": key, "new_key": new_key}))

    def change_metadata(self, key: str, owner: str | None = None, project_id: str | None = None) -> dict:
        """
        Ask the registry to change the owner and/or the project of one item of this source.

        Only the fields given are sent. At least one is required: a call with neither raises ValueError
        before anything is sent. project_id must name a store project or 'global' (the registry refuses
        any other with 422).
        """
        metadata = {}
        if owner is not None:
            metadata["owner"] = owner
        if project_id is not None:
            metadata["project_id"] = project_id
        if not metadata:
            raise ValueError("change_metadata needs an owner or a project_id")
        body = {"key": key, "metadata": metadata}
        return _json_or_raise(self._send("POST", "/v1/change-metadata", json=body))

    def publish_project(
        self,
        project_id: str,
        name: str,
        path: str | None = None,
        *,
        owner: str | None = None,
        tags: dict[str, str] | None = None,
        move: bool = False,
    ) -> dict:
        """
        Ask the registry to publish a ragnart project from this source (session B2: the registry writes the store).

        owner and tags are sent only when given: owner for a source with no fixed owner (nas), tags as the
        project's whole tag set. A project homed on another source is refused with 409 first (D21); then a source whose
        project support is not built (not nas yet, v0.4) is refused with 409 too. A project registered at another path
        is refused with 409 unless move is True (the copy guard); the body then names the registered_path. move is sent
        only when True. A refusal is an answer, not a failure,
        so its body ({'refused': True, 'reason': ...}) is returned rather than raised.
        """
        body = {"id": project_id, "name": name, "path": path}
        if owner is not None:
            body["owner"] = owner
        if tags is not None:
            body["tags"] = tags
        if move:
            body["move"] = True
        response = self._send("POST", "/v1/projects", json=body)
        if response.status_code == 409:
            return response.json()
        return _json_or_raise(response)

    def remove_project(self, project_id: str) -> dict:
        """
        Ask the registry to remove a ragnart project that this source homes.

        Unlike publish_project, a refusal is raised: 404 (no such project) and 409 (homed on another source,
        or project support is not built for the source) come back as RegistryError, so the caller decides what they mean.
        """
        return _json_or_raise(self._send("POST", "/v1/projects/remove", json={"id": project_id}))

    def mark_project_missing(self, project_id: str) -> dict:
        """
        Ask the registry to mark a ragnart project's marker as not found (its missing_since, set once).

        The same refusals as remove_project, and they are raised the same way: 404 (no such project), 409 (homed on
        another source, or project support is not built for the source). The project is removed only after the grace
        period, by remove_project.
        """
        return _json_or_raise(self._send("POST", "/v1/projects/missing", json={"id": project_id}))

    # ------------------------------------------------------------------
    # Reads

    def status(self, request_id: str) -> dict:
        """Return how far one request has got, with its admission result and error when it has them."""
        return _json_or_raise(self._send("GET", f"/v1/status/{quote(request_id, safe='')}"))

    def wait(self, request_id: str, timeout_seconds: float = 90, poll_interval_seconds: float = 2.0) -> dict:
        """
        Poll one request's status until it reaches a terminal status, and return that status dict.

        The terminal statuses are 'completed', 'ignored' (refused at admission, with admission_reason) and
        'failed' (with error). The status is read at once, then again every poll_interval_seconds, until
        it is terminal or timeout_seconds have passed since the first read. A request still not terminal
        then raises TimeoutError, naming the request and its last status. The registry's own answer for a
        status read (RegistryError) is not caught here.

        `add` and `commit` use this to wait on each item they submitted; no other caller is expected.
        """
        start = time.monotonic()
        while True:
            answer = self.status(request_id)
            if answer["status"] in TERMINAL_STATUSES:
                return answer
            if time.monotonic() - start >= timeout_seconds:
                raise TimeoutError(
                    f"request {request_id} is still {answer['status']} after {timeout_seconds:g} s"
                )
            time.sleep(poll_interval_seconds)

    def items(self, project_id: str | None = None) -> list[dict]:
        """
        Return this source's items as the registry sees them: key, chunk_count, content_hash, pipeline_version.

        project_id, when given, narrows the listing to the items of that project (GET /v1/items?project_id=...).
        Without it, every item of the source is listed. The query parameter is sent only when given.
        """
        params = {} if project_id is None else {"project_id": project_id}
        return _json_or_raise(self._send("GET", "/v1/items", params=params))["items"]

    def info(self) -> dict:
        """Return the pipeline version, the accepted file types and the admission limits."""
        return _json_or_raise(self._send("GET", "/v1/info"))
