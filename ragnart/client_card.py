"""
The client card: which registries this host may call, where each one is, and the file that holds its secret (v0.4b, S3).

A host that calls a registry's search API (the `ragnart search` and `ragnart registries` commands, session A7)
keeps a card at ~/.ragnart/client.yaml. The card names each registry, its URL, and the path of a secret file
that holds the shared secret for that registry. The card itself holds no secret:

    registries:
      home:
        url: http://registry.example.invalid:8100
        secret_file: ~/.ragnart/secrets/home
      aws:
        url: http://127.0.0.1:8100
        secret_file: ~/.ragnart/secrets/aws

Submission (R3, `ragnart add --origin` and `ragnart remove --origin` outside a notebook). A host that submits
items to a registry declares, in the same card, the connectors it submits for and the endpoint source it
submits as, per registry. The fetch of a no-file add runs on this host, so the connectors are declared here too:

    connectors:                         # optional; the same shape as the connectors list of ragnart.yaml
      - type: examplestore
        schemes: ["examplestore"]
        hosts: ["*.example.com"]
        fetcher: "fetchers/examplestore.py:fetch"   # a relative path is taken from the card's folder
    registries:
      home:
        url: http://registry.example.invalid:8100
        secret_file: ~/.ragnart/secrets/home
        ingest_url: http://registry.example.invalid:8101   # the ingestion API; needed with submit
        submit:                                           # the endpoint source this host submits as, per connector
          examplestore:
            source_id: examplestore-endpoint
            secret_file: ~/.ragnart/secrets/home-examplestore
          web:
            source_id: home-web
            secret_file: ~/.ragnart/secrets/home-web

Rules, fail-closed (design D57):
  - The card is a mapping with a `registries` key, which maps each registry name to an entry, and may have the
    keys `connectors`, the list of declared connectors (ragnart/connector_decl.py, read with the card's folder as base),
    and `web_connector`, the hosts the web connector claims (`hosts`, and `exclude_hosts`, the hosts it never claims,
    the same shape as in ragnart.yaml; absent `hosts` claims every host).
    The key was `registrars` before the rename; a card that still has it is refused, naming the fix. Any other
    top-level key is refused.
  - Each registry name follows the registry-name rule (ragnart/schema.py): lowercase letters, digits, hyphens,
    and not reserved.
  - Each entry has the keys `url` and `secret_file`, and may have `ingest_url` and `submit`. A missing or unknown key
    is refused, so a typo is reported rather than ignored.
  - `url` and `ingest_url` must be http or https URLs with a host.
  - `ingest_url` goes only with `submit`, and `submit` needs `ingest_url`. `submit` is a non-empty mapping of a
    connector type to {source_id, secret_file}, each with exactly those two keys. The type must be submitted by this
    card: the built-in `web` connector (http and https), or a declared connector that owns at least one scheme.
    source_id follows the source-id rule (ragnart/schema.py).
  - A card or a secret file that is readable by its group or by others is refused (mode & 0o077). The check reads
    the mode of the open file descriptor, so it is not a race with a later chmod.
  - `~` in a path is expanded. The order of the registries in the card is kept: the client command prints them in it.

The loaders never read a secret file: load_client_card() and load_client_submission() only name them. read_secret()
reads one, strips it and returns it, and is the one place a secret enters the process. Nothing here logs or prints a
secret, and every error message names the path, never the content.

The card path is resolved in this order: the `path` argument, then the RAGNART_CLIENT_CARD environment variable,
then ~/.ragnart/client.yaml. The environment variable exists so that tests can point at a tmp fixture, as
RAGNART_CONFIG does for ragnart.yaml. A production host does not set it.
"""

from __future__ import annotations

import os
import stat
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from ragnart.config import ConfigError
from ragnart.connector_decl import (
    CONNECTORS_KEY,
    WEB_CONNECTOR_KEY,
    Capability,
    DeclarationError,
    capability_only_entries,
    declared_connectors,
    strip_capability_only_entries,
    submitted_connectors,
    web_excluded_hosts,
    web_hosts,
)
from ragnart.schema import validate_registry_name, validate_source_id

# The environment variable that names the card when no path is given. Tests use it; production does not set it.
CLIENT_CARD_ENV = "RAGNART_CLIENT_CARD"

# The default card path, before ~ is expanded.
DEFAULT_CLIENT_CARD = "~/.ragnart/client.yaml"

# The keys of the card's top level and of each registry entry. Nothing else is accepted. The entry's optional keys are
# the submission ones: ingest_url and submit. Each submit credential has exactly source_id and secret_file.
_CARD_KEYS = frozenset({"registries", CONNECTORS_KEY, WEB_CONNECTOR_KEY})
_ENTRY_KEYS = frozenset({"url", "secret_file"})
_SUBMIT_ENTRY_KEYS = frozenset({"ingest_url", "submit"})
_CREDENTIAL_KEYS = frozenset({"source_id", "secret_file"})

# The URL schemes a registry may be reached on. TLS is out of scope for v0.4b (D58), so http is allowed.
_URL_SCHEMES = frozenset({"http", "https"})


class ClientCardError(ConfigError):
    """
    The client card or a secret file is missing, unreadable, readable by others, or malformed.

    A subclass of ConfigError, so a bad configuration is handled as one exception type everywhere.
    """


@dataclass(frozen=True)
class ClientSubmission:
    """
    The card as the submission commands read it.

    registries: {name: entry}, in the card's order. An entry has url and secret_file, and ingest_url and submit when the
        card declares them (submit maps each connector type to {source_id, secret_file}, secret_file expanded).
    connectors: the configuration fragment of the card's declared connectors and web hosts: {"connectors": [...]} and
        {"web_connector": {...}}, each present only when the card has it, or {} when it has neither. It is the shape
        fetcher_for_uri(uri, cfg, base_dir) takes.
    card_dir: the card's folder (absolute), against which a relative fetcher path is resolved.
    submitted: {connector type: the URI schemes it owns} for every connector this card submits for (web, then the declared).
    capabilities: {connector type: its capabilities} (D93) for each connector the card gives some, built-in types included;
        empty when the card has none. Only the client card carries them; a registry configuration refuses the key.
    """

    registries: dict[str, dict]
    connectors: dict
    card_dir: Path
    submitted: dict[str, frozenset[str]]
    capabilities: dict[str, tuple[Capability, ...]] = field(default_factory=dict)


def resolve_client_card_path(path: str | None = None) -> Path:
    """
    Return the card path: the explicit `path` if given, else RAGNART_CLIENT_CARD, else ~/.ragnart/client.yaml.

    The file is not opened here, and ~ is expanded. load_client_card() reads it.
    """
    if path:
        return Path(path).expanduser()
    from_env = os.environ.get(CLIENT_CARD_ENV)
    if from_env:
        return Path(from_env).expanduser()
    return Path(DEFAULT_CLIENT_CARD).expanduser()


def _read_private_file(path: Path, what: str) -> str:
    """
    Read a text file that must not be readable by its group or by others, and return its content.

    The mode is read from the open descriptor (fstat), so the check and the read see the same file. A missing
    file, a directory, or a mode with any group or other bit set is refused with a ClientCardError that names
    the path and the reason. The content is never part of a message.
    """
    try:
        fd = os.open(path, os.O_RDONLY)
    except FileNotFoundError as exc:
        raise ClientCardError(f"no {what} at {path}") from exc
    except OSError as exc:
        raise ClientCardError(f"cannot open the {what} {path}: {exc.strerror}") from exc
    try:
        with os.fdopen(fd, "r", encoding="utf-8") as handle:
            mode = stat.S_IMODE(os.fstat(handle.fileno()).st_mode)
            if mode & 0o077:
                raise ClientCardError(
                    f"the {what} {path} is readable by its group or by others (mode {mode:o}): "
                    "make it owner-only (chmod 600)"
                )
            return handle.read()
    except UnicodeDecodeError as exc:
        raise ClientCardError(f"the {what} {path} is not UTF-8 text") from exc
    except OSError as exc:
        raise ClientCardError(f"cannot read the {what} {path}: {exc.strerror}") from exc


def _check_url(name: str, url: object, key: str = "url") -> str:
    """Return url when it is an http or https URL with a host. Refuse anything else, naming the registry and the key."""
    if not isinstance(url, str) or not url.strip():
        raise ClientCardError(f"registry {name!r}: {key!r} must be a non-empty string")
    parts = urlsplit(url.strip())
    if parts.scheme not in _URL_SCHEMES or not parts.netloc:
        raise ClientCardError(
            f"registry {name!r}: {key!r} must be an http or https URL with a host, not {url!r}"
        )
    return url.strip()


def _check_credential(name: str, connector_type: str, creds: object, submitted: dict[str, frozenset[str]]) -> dict[str, str]:
    """Return one checked submit credential {source_id, secret_file}, secret_file expanded. Refuse a malformed one."""
    label = f"registry {name!r}: submit {connector_type!r}"
    if not isinstance(connector_type, str) or not submitted.get(connector_type):
        raise ClientCardError(
            f"{label}: this card does not submit for that connector (the built-in 'web', or a type declared under "
            f"'{CONNECTORS_KEY}' with schemes)"
        )
    if not isinstance(creds, dict):
        raise ClientCardError(f"{label}: must be a mapping with 'source_id' and 'secret_file'")
    missing = sorted(_CREDENTIAL_KEYS - creds.keys())
    if missing:
        raise ClientCardError(f"{label}: missing key(s) {', '.join(missing)}")
    unknown = sorted(str(key) for key in creds.keys() - _CREDENTIAL_KEYS)
    if unknown:
        raise ClientCardError(f"{label}: unknown key(s) {', '.join(unknown)}")
    source_id = creds["source_id"]
    try:
        validate_source_id(source_id)
    except (TypeError, ValueError) as exc:
        raise ClientCardError(f"{label}: source_id {source_id!r} is not a valid source id") from exc
    secret_file = creds["secret_file"]
    if not isinstance(secret_file, str) or not secret_file.strip():
        raise ClientCardError(f"{label}: 'secret_file' must be a non-empty path")
    return {"source_id": source_id, "secret_file": str(Path(secret_file.strip()).expanduser())}


def _check_submit(name: str, submit: object, submitted: dict[str, frozenset[str]]) -> dict[str, dict[str, str]]:
    """Return the checked submit mapping of one registry: {connector type: {source_id, secret_file}}."""
    if not isinstance(submit, dict) or not submit:
        raise ClientCardError(f"registry {name!r}: 'submit' must be a non-empty mapping of connector type to credentials")
    return {
        connector_type: _check_credential(name, connector_type, creds, submitted)
        for connector_type, creds in submit.items()
    }


def _check_entry(name: str, entry: object, submitted: dict[str, frozenset[str]]) -> dict:
    """Return the checked entry, with secret_file expanded. Refuse a malformed entry."""
    if not isinstance(entry, dict):
        raise ClientCardError(f"registry {name!r}: its entry must be a mapping with 'url' and 'secret_file'")
    missing = sorted(_ENTRY_KEYS - entry.keys())
    if missing:
        raise ClientCardError(f"registry {name!r}: missing key(s) {', '.join(missing)}")
    unknown = sorted(str(key) for key in entry.keys() - _ENTRY_KEYS - _SUBMIT_ENTRY_KEYS)
    if unknown:
        raise ClientCardError(f"registry {name!r}: unknown key(s) {', '.join(unknown)}")
    url = _check_url(name, entry["url"])
    secret_file = entry["secret_file"]
    if not isinstance(secret_file, str) or not secret_file.strip():
        raise ClientCardError(f"registry {name!r}: 'secret_file' must be a non-empty path")
    checked = {"url": url, "secret_file": str(Path(secret_file.strip()).expanduser())}
    if "submit" in entry:
        if "ingest_url" not in entry:
            raise ClientCardError(f"registry {name!r}: 'submit' needs 'ingest_url', the registry's ingestion API")
        checked["ingest_url"] = _check_url(name, entry["ingest_url"], key="ingest_url")
        checked["submit"] = _check_submit(name, entry["submit"], submitted)
    elif "ingest_url" in entry:
        raise ClientCardError(f"registry {name!r}: 'ingest_url' goes only with 'submit'")
    return checked


def _load_card(
    path: str | None,
) -> tuple[Path, Path, dict, dict[str, dict], dict[str, frozenset[str]], dict[str, tuple[Capability, ...]]]:
    """
    Read and validate the card. Return (card path, its folder, the connectors fragment, the checked registries, the
    submitted schemes of each connector, the capabilities of each connector that has some).

    The connectors fragment is {"connectors": [...]} or {}. The registries are checked against the submitted connectors
    the fragment declares, so a submit credential for an undeclared type is refused here.
    """
    card_path = resolve_client_card_path(path)
    text = _read_private_file(card_path, "client card")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ClientCardError(f"the client card {card_path} is not valid YAML") from exc
    # The key was called registrars before the rename. Refuse it by name, so the operator is told what to rename.
    if isinstance(data, dict) and "registrars" in data:
        raise ClientCardError(
            f"the client card {card_path}: the key 'registrars' was renamed to 'registries'; rename it in this file"
        )
    if not isinstance(data, dict) or "registries" not in data:
        raise ClientCardError(f"the client card {card_path} must be a mapping with a 'registries' key")
    unknown = sorted(str(key) for key in data.keys() - _CARD_KEYS)
    if unknown:
        raise ClientCardError(f"the client card {card_path} has unknown top-level key(s) {', '.join(unknown)}")
    card_dir = Path(os.path.abspath(card_path)).parent

    raw: dict = {}
    for key in (CONNECTORS_KEY, WEB_CONNECTOR_KEY):
        if data.get(key) is not None:
            raw[key] = data[key]
    try:
        # Capability-only entries (D93: type and capabilities, for a built-in or any other connector type) are read and
        # removed first, so the declaration loader sees only the declared connectors and the web hosts, as before.
        only_caps = capability_only_entries(raw)
        connectors = strip_capability_only_entries(raw)
        declared = declared_connectors(connectors, card_dir, allow_capabilities=True)
        web_hosts(connectors)
        web_excluded_hosts(connectors)
    except DeclarationError as exc:
        raise ClientCardError(f"the client card {card_path}: {exc}") from exc
    submitted = submitted_connectors(connectors, allow_capabilities=True)
    capabilities = {**only_caps, **{c.type: c.capabilities for c in declared if c.capabilities}}

    registries = data["registries"]
    if not isinstance(registries, dict) or not registries:
        raise ClientCardError(f"the client card {card_path}: 'registries' must be a non-empty mapping")

    card: dict[str, dict] = {}
    for name, entry in registries.items():
        try:
            validate_registry_name(name)
        except ValueError as exc:
            raise ClientCardError(f"the client card {card_path}: {exc}") from exc
        card[name] = _check_entry(name, entry, submitted)
    return card_path, card_dir, connectors, card, submitted, capabilities


def load_client_card(path: str | None = None) -> dict[str, dict]:
    """
    Load and validate the client card, and return {registry name: entry} in the card's order.

    An entry is {url, secret_file}, with ingest_url and submit when the card declares them. The path comes from
    resolve_client_card_path(path). The card must be private (no group or other bits), must hold only the keys
    `registries` and `connectors`, and every registry entry must pass _check_entry. secret_file is returned expanded but
    not read: read_secret() reads it.

    Raises:
        ClientCardError: the card is missing, unreadable, not private, malformed, or names a bad registry or connector.
    """
    return _load_card(path)[3]


def load_client_submission(path: str | None = None) -> ClientSubmission:
    """
    Load the card for the submission commands: the registries, the declared connectors, and the submitted schemes.

    The same checks as load_client_card(). Raises ClientCardError for a malformed card.
    """
    _card_path, card_dir, connectors, registries, submitted, capabilities = _load_card(path)
    return ClientSubmission(
        registries=registries,
        connectors=connectors,
        card_dir=card_dir,
        submitted=submitted,
        capabilities=capabilities,
    )


def read_secret(entry: dict) -> str:
    """
    Read the shared secret of one card entry from its secret file, and return it with surrounding whitespace stripped.

    The file must be private (no group or other bits): a secret readable by others is refused, not used. An empty
    file is refused. The secret is returned to the caller and to nothing else: this function never logs, prints or
    includes it in an error. A submit credential ({source_id, secret_file}) is read the same way.

    Args:
        entry: One value of load_client_card()'s result, {url, secret_file}, or a submit credential.

    Raises:
        ClientCardError: the entry has no secret_file, or the file is missing, not private, unreadable or empty.
    """
    secret_file = entry.get("secret_file") if isinstance(entry, dict) else None
    if not secret_file:
        raise ClientCardError("the client card entry has no secret_file")
    secret = _read_private_file(Path(secret_file), "secret file").strip()
    if not secret:
        raise ClientCardError(f"the secret file {secret_file} is empty")
    return secret
