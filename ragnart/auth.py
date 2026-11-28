"""
Authentication of the search API's callers (v0.4b, session S3; design §2.4.3, D46, D48, D54, D58).

A caller presents `Authorization: Bearer <secret>`. The secret belongs to a client, a row of the registry's
`clients` table (migration 7), and that row holds only the SHA-256 hex digest of the secret. The presented
secret is hashed the same way and compared with every stored digest, using hmac.compare_digest, with no
early exit, so the time taken does not depend on which client matched. This is the same rule the ingestion
API applies per source (ragnart/ingest_api.py, authenticated_source).

The mode is named by the required key `auth.mode` in ragnart.yaml (ragnart/config.py). Only the
`shared-secret` mode exists. Any other value, including a missing one, refuses the start (D54): there is no
default mode, so a configuration cannot fall into an authenticated mode without the operator naming it.

authorize(caller) is the v0.4b seam for per-project grants (v0.6). It enforces nothing yet: every
authenticated client is authorized to query the registrar it authenticated against. The search service calls
it between authenticate and resolve_scope, so the order of D46 is visible in the code.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass, field
from typing import Any

from ragnart.config import ConfigError

# The one authentication mode this build implements. auth.mode must equal it.
AUTH_MODE_SHARED_SECRET = "shared-secret"


class AuthError(ConfigError):
    """
    The authentication mode is not one this build implements, so the service refuses to start.

    A subclass of ConfigError, so a bad configuration is handled as one exception type everywhere.
    """


class AuthenticationFailed(Exception):
    """
    A presented secret was absent, malformed or matched no client.

    The service maps this to the one 401 answer, which does not say which of the three it was.
    """


@dataclass
class Caller:
    """
    The authenticated caller of one request.

    registrar:  the name of the registrar that authenticated the caller (config registrar.name).
    client_id:  the id of the matched client row.
    principal:  the user the caller acts for. Always None under shared-secret: a client is not a principal (D48).
    groups:     the caller's groups. Always empty under shared-secret, for the same reason.
    """

    registrar: str
    client_id: str
    principal: str | None = None
    groups: list[str] = field(default_factory=list)


def bearer_token(authorization: str | None) -> str | None:
    """Return the token of an `Authorization: Bearer <token>` header, or None when it is absent or malformed."""
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


class SharedSecretAuthenticator:
    """Authenticate a bearer token against the registry's clients table."""

    def __init__(self, registrar: str) -> None:
        self._registrar = registrar

    def authenticate(self, token: str, registry_db: Any) -> Caller:
        """
        Return the Caller whose client holds the secret `token`.

        Raises AuthenticationFailed when no client's stored digest matches the digest of `token`.
        `registry_db` is the RegistryDB the service opened at start (the clients table lives there).
        """
        presented = hashlib.sha256(token.encode("utf-8")).hexdigest()

        matched = None
        for client in registry_db.clients_with_secret():
            if hmac.compare_digest(client["secret_hash"], presented):
                matched = client
        if matched is None:
            raise AuthenticationFailed("no client holds this secret")
        return Caller(registrar=self._registrar, client_id=matched["id"], principal=None, groups=[])


def build_authenticator(config: dict) -> SharedSecretAuthenticator:
    """
    Return the authenticator the configuration names by auth.mode.

    Raises AuthError when auth.mode is missing or is any value other than `shared-secret`. The service
    calls this in its lifespan, before it opens any store, so a bad mode refuses the start.
    """
    auth_block = config.get("auth")
    mode = auth_block.get("mode") if isinstance(auth_block, dict) else None
    if mode != AUTH_MODE_SHARED_SECRET:
        raise AuthError(
            f"configuration key 'auth.mode' must be {AUTH_MODE_SHARED_SECRET!r} (got {mode!r}); "
            "no other authentication mode is implemented"
        )
    return SharedSecretAuthenticator(registrar=config["registrar"]["name"])


def authorize(caller: Caller) -> None:
    """
    The v0.4b seam for per-project grants (v0.6). It enforces nothing yet: every authenticated caller passes.

    It is called for every authenticated search, so that adding a rule later changes this one function.
    """
    return None
