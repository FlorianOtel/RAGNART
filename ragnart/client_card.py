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

Rules, fail-closed (design D57):
  - The card is a mapping with exactly one key, `registries`, which maps each registry name to an entry.
    The key was `registrars` before the rename; a card that still has it is refused, naming the fix.
  - Each registry name follows the registry-name rule (ragnart/schema.py): lowercase letters, digits, hyphens,
    and not reserved.
  - Each entry has exactly the keys `url` and `secret_file`. A missing or unknown key is refused, so a typo is
    reported rather than ignored.
  - `url` must be an http or https URL with a host.
  - A card or a secret file that is readable by its group or by others is refused (mode & 0o077). The check reads
    the mode of the open file descriptor, so it is not a race with a later chmod.
  - `~` in a path is expanded. The order of the registries in the card is kept: the client command prints them in it.

The loader never reads a secret file: load_client_card() only names them. read_secret() reads one, strips it and
returns it, and is the one place a secret enters the process. Nothing here logs or prints a secret, and every error
message names the path, never the content.

The card path is resolved in this order: the `path` argument, then the RAGNART_CLIENT_CARD environment variable,
then ~/.ragnart/client.yaml. The environment variable exists so that tests can point at a tmp fixture, as
RAGNART_CONFIG does for ragnart.yaml. A production host does not set it.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from ragnart.config import ConfigError
from ragnart.schema import validate_registry_name

# The environment variable that names the card when no path is given. Tests use it; production does not set it.
CLIENT_CARD_ENV = "RAGNART_CLIENT_CARD"

# The default card path, before ~ is expanded.
DEFAULT_CLIENT_CARD = "~/.ragnart/client.yaml"

# The keys of the card's top level and of each registry entry. Nothing else is accepted.
_CARD_KEYS = frozenset({"registries"})
_ENTRY_KEYS = frozenset({"url", "secret_file"})

# The URL schemes a registry may be reached on. TLS is out of scope for v0.4b (D58), so http is allowed.
_URL_SCHEMES = frozenset({"http", "https"})


class ClientCardError(ConfigError):
    """
    The client card or a secret file is missing, unreadable, readable by others, or malformed.

    A subclass of ConfigError, so a bad configuration is handled as one exception type everywhere.
    """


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


def _check_url(name: str, url: object) -> str:
    """Return url when it is an http or https URL with a host. Refuse anything else, naming the registry."""
    if not isinstance(url, str) or not url.strip():
        raise ClientCardError(f"registry {name!r}: 'url' must be a non-empty string")
    parts = urlsplit(url.strip())
    if parts.scheme not in _URL_SCHEMES or not parts.netloc:
        raise ClientCardError(
            f"registry {name!r}: 'url' must be an http or https URL with a host, not {url!r}"
        )
    return url.strip()


def _check_entry(name: str, entry: object) -> dict[str, str]:
    """Return the checked entry {url, secret_file}, with secret_file expanded. Refuse a malformed entry."""
    if not isinstance(entry, dict):
        raise ClientCardError(f"registry {name!r}: its entry must be a mapping with 'url' and 'secret_file'")
    missing = sorted(_ENTRY_KEYS - entry.keys())
    if missing:
        raise ClientCardError(f"registry {name!r}: missing key(s) {', '.join(missing)}")
    unknown = sorted(str(key) for key in entry.keys() - _ENTRY_KEYS)
    if unknown:
        raise ClientCardError(f"registry {name!r}: unknown key(s) {', '.join(unknown)}")
    url = _check_url(name, entry["url"])
    secret_file = entry["secret_file"]
    if not isinstance(secret_file, str) or not secret_file.strip():
        raise ClientCardError(f"registry {name!r}: 'secret_file' must be a non-empty path")
    return {"url": url, "secret_file": str(Path(secret_file.strip()).expanduser())}


def load_client_card(path: str | None = None) -> dict[str, dict[str, str]]:
    """
    Load and validate the client card, and return {registry name: {url, secret_file}} in the card's order.

    The path comes from resolve_client_card_path(path). The card must be private (no group or other bits),
    must hold only the `registries` key, and every registry entry must pass _check_entry. secret_file is
    returned expanded but not read: read_secret() reads it.

    Raises:
        ClientCardError: the card is missing, unreadable, not private, malformed, or names a bad registry.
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
    registries = data["registries"]
    if not isinstance(registries, dict) or not registries:
        raise ClientCardError(f"the client card {card_path}: 'registries' must be a non-empty mapping")

    card: dict[str, dict[str, str]] = {}
    for name, entry in registries.items():
        try:
            validate_registry_name(name)
        except ValueError as exc:
            raise ClientCardError(f"the client card {card_path}: {exc}") from exc
        card[name] = _check_entry(name, entry)
    return card


def read_secret(entry: dict) -> str:
    """
    Read the shared secret of one card entry from its secret file, and return it with surrounding whitespace stripped.

    The file must be private (no group or other bits): a secret readable by others is refused, not used. An empty
    file is refused. The secret is returned to the caller and to nothing else: this function never logs, prints or
    includes it in an error.

    Args:
        entry: One value of load_client_card()'s result, {url, secret_file}.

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
