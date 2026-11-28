"""
Tests for the search API's authentication core (v0.4b S3, ragnart/auth.py) and the registry's clients table
(migration 7, ragnart/registry.py).

No service, Qdrant or network is used. The registry is a real RegistryDB in tmp_path. The HTTP behaviour
(401 answers, the routes) is tested in test_service_refusals.py and test_service_info.py.
"""

from __future__ import annotations

import hashlib
import sqlite3

import pytest

from ragnart.auth import (
    AUTH_MODE_SHARED_SECRET,
    AuthError,
    AuthenticationFailed,
    Caller,
    authorize,
    bearer_token,
    build_authenticator,
)
from ragnart.config import ConfigError
from ragnart.registry import RegistryDB

REGISTRAR = "testregistrar"
CLIENT_ID = "aws-mba"
CLIENT_SECRET = "a-client-secret-placeholder"


def _digest(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


@pytest.fixture
def registry_db(tmp_path):
    db = RegistryDB(str(tmp_path / "registry.db"))
    db.register_client(CLIENT_ID, _digest(CLIENT_SECRET))
    yield db
    db.close()


# ---------------------------------------------------------------------------
# bearer_token: the same parsing as the ingestion API
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("header", [None, "", "Basic abc", "Bearer", "Bearer   ", "Token abc"])
def test_bearer_token_is_none_for_absent_or_malformed_headers(header):
    assert bearer_token(header) is None


@pytest.mark.parametrize("header, token", [
    ("Bearer abc", "abc"),
    ("bearer abc", "abc"),
    ("BEARER   abc  ", "abc"),
])
def test_bearer_token_reads_the_token(header, token):
    assert bearer_token(header) == token


# ---------------------------------------------------------------------------
# build_authenticator: auth.mode refuses every value but shared-secret (D54)
# ---------------------------------------------------------------------------

def test_shared_secret_mode_builds_an_authenticator():
    authenticator = build_authenticator({"registrar": {"name": REGISTRAR}, "auth": {"mode": AUTH_MODE_SHARED_SECRET}})
    assert authenticator is not None


@pytest.mark.parametrize("auth_block", [
    {"mode": "oidc"},
    {"mode": "Shared-Secret"},
    {"mode": ""},
    {"mode": None},
    {},
    None,
    "shared-secret",
])
def test_any_other_auth_mode_refuses_the_start(auth_block):
    config = {"registrar": {"name": REGISTRAR}}
    if auth_block is not None:
        config["auth"] = auth_block
    with pytest.raises(AuthError, match="auth.mode"):
        build_authenticator(config)


def test_auth_error_is_a_config_error():
    # One exception type for a bad configuration, as the loader raises.
    assert issubclass(AuthError, ConfigError)


# ---------------------------------------------------------------------------
# authenticate: the secret decides the client
# ---------------------------------------------------------------------------

def _authenticator():
    return build_authenticator({"registrar": {"name": REGISTRAR}, "auth": {"mode": AUTH_MODE_SHARED_SECRET}})


def test_a_valid_secret_authenticates_its_client(registry_db):
    caller = _authenticator().authenticate(CLIENT_SECRET, registry_db)

    assert caller == Caller(registrar=REGISTRAR, client_id=CLIENT_ID, principal=None, groups=[])


def test_the_principal_and_groups_are_empty_under_shared_secret(registry_db):
    # A client is not a principal (design D48), even when the row names one.
    registry_db.register_client("with-principal", _digest("other-secret"), principal="florian")

    caller = _authenticator().authenticate("other-secret", registry_db)

    assert caller.principal is None
    assert caller.groups == []


@pytest.mark.parametrize("wrong", ["wrong-secret", CLIENT_SECRET + "x", CLIENT_SECRET.upper(), ""])
def test_a_wrong_secret_is_refused(registry_db, wrong):
    with pytest.raises(AuthenticationFailed):
        _authenticator().authenticate(wrong, registry_db)


def test_no_client_registered_refuses_every_secret(tmp_path):
    empty = RegistryDB(str(tmp_path / "empty.db"))
    try:
        with pytest.raises(AuthenticationFailed):
            _authenticator().authenticate(CLIENT_SECRET, empty)
    finally:
        empty.close()


def test_authorize_is_a_no_op_seam():
    caller = Caller(registrar=REGISTRAR, client_id=CLIENT_ID)
    assert authorize(caller) is None


# ---------------------------------------------------------------------------
# The clients table: migration 7, register_client, clients_with_secret
# ---------------------------------------------------------------------------

def test_migration_seven_creates_the_clients_table(tmp_path):
    path = str(tmp_path / "registry.db")
    RegistryDB(path).close()
    raw = sqlite3.connect(path)
    try:
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 7
        columns = {row[1] for row in raw.execute("PRAGMA table_info(clients)").fetchall()}
    finally:
        raw.close()
    assert columns == {"id", "secret_hash", "principal", "created_at"}


def test_reopening_the_registry_keeps_its_clients(tmp_path):
    path = str(tmp_path / "registry.db")
    first = RegistryDB(path)
    first.register_client(CLIENT_ID, _digest(CLIENT_SECRET))
    first.close()

    second = RegistryDB(path)
    try:
        assert [row["id"] for row in second.clients_with_secret()] == [CLIENT_ID]
    finally:
        second.close()


def test_only_the_digest_is_stored_never_the_secret(registry_db, tmp_path):
    raw = sqlite3.connect(str(tmp_path / "registry.db"))
    try:
        stored = [row[0] for row in raw.execute("SELECT secret_hash FROM clients").fetchall()]
        dump = "\n".join(str(row) for row in raw.iterdump())
    finally:
        raw.close()
    assert stored == [_digest(CLIENT_SECRET)]
    assert CLIENT_SECRET not in dump


def test_client_ids_are_unique_case_insensitively(registry_db):
    with pytest.raises(ValueError, match="already registered"):
        registry_db.register_client("AWS-MBA", _digest("another-secret"))

    assert [row["id"] for row in registry_db.clients_with_secret()] == [CLIENT_ID]


@pytest.mark.parametrize("bad_id", ["", "   "])
def test_an_empty_client_id_is_refused(registry_db, bad_id):
    with pytest.raises(ValueError, match="must not be empty"):
        registry_db.register_client(bad_id, _digest("s"))


def test_clients_with_secret_lists_id_hash_and_principal_only(registry_db):
    rows = registry_db.clients_with_secret()

    assert rows == [{"id": CLIENT_ID, "secret_hash": _digest(CLIENT_SECRET), "principal": None}]
