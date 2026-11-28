"""
Tests for utils/rag_client_register.py: the dry-run writes nothing, the apply stores only the hash of a secret
that sits in a 0600 file, an existing or case-only-duplicate id is refused with no file left behind, rotation
replaces only the hash, --list never shows a hash, and the secret never reaches stdout or stderr.

The registry and ragnart.yaml are tmp files. The ingestion lock is replaced by a recorder, so a test can
assert that the lock is taken on --apply and never on the dry-run or --list.
"""

from __future__ import annotations

import hashlib
import importlib.util
import stat
import sys
from pathlib import Path

import pytest

from conftest import TEST_REGISTRAR_NAME, write_test_config
from ragnart.cli import registry_db_path
from ragnart.config import load_config
from ragnart.registry import RegistryDB

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def tool(monkeypatch):
    """Load utils/rag_client_register.py as a module. It is a script, not a package."""
    name = "rag_client_register"
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "utils" / "rag_client_register.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def env(tmp_path, tool, monkeypatch, ragnart_config):
    """
    The fixture configuration, pointed at a tmp db_base_path, and a recorder in place of the lock.

    Returns a dict with the loaded configuration, the list of lock calls and the tmp path.
    """
    write_test_config(ragnart_config, {
        "db_base_path": str(tmp_path / "db"),
        "rag": {"ingest_lock": str(tmp_path / "rag-ingest.lock")},
    })
    cfg = load_config()

    lock_calls: list[str] = []
    monkeypatch.setattr(tool, "acquire_or_exit", lambda path: lock_calls.append(path))
    (tmp_path / "secrets").mkdir()
    return {"config": cfg, "lock_calls": lock_calls, "tmp": tmp_path}


def _registry(env) -> RegistryDB:
    return RegistryDB(registry_db_path(env["config"]))


def _apply_args(env, client_id: str, secret_out: Path, principal: str | None = None) -> list[str]:
    args = ["--id", client_id, "--apply", "--secret-out", str(secret_out)]
    if principal is not None:
        args += ["--principal", principal]
    return args


def _dry_args(client_id: str, principal: str | None = None) -> list[str]:
    args = ["--id", client_id]
    if principal is not None:
        args += ["--principal", principal]
    return args


def _client_row(env, client_id: str):
    registry = _registry(env)
    try:
        return registry.client_by_id(client_id)
    finally:
        registry.close()


def _stored_hash(env, client_id: str):
    registry = _registry(env)
    try:
        cur = registry._conn.execute("SELECT secret_hash FROM clients WHERE id = ? COLLATE NOCASE", (client_id,))
        row = cur.fetchone()
    finally:
        registry.close()
    return None if row is None else row[0]


def _seed_client(env, client_id: str = "aws-mba", principal: str | None = None) -> str:
    """Register a client directly in the registry, with a known hash and the test registrar identity. Returns the hash."""
    known_hash = "e" * 64
    registry = _registry(env)
    try:
        registry.check_or_set_identity(TEST_REGISTRAR_NAME)
        registry.register_client(client_id, known_hash, principal)
    finally:
        registry.close()
    return known_hash


# ---------------------------------------------------------------------------
# Dry-run
# ---------------------------------------------------------------------------

def test_dry_run_writes_nothing_and_takes_no_lock(tool, env, capsys):
    """The default mode reports what would be registered, and creates no registry, secret or lock."""
    rc = tool.main(_dry_args("aws-mba"))

    assert rc == 0
    assert "would register: id=aws-mba principal=none" in capsys.readouterr().out
    assert not Path(registry_db_path(env["config"])).exists()
    assert list((env["tmp"] / "secrets").iterdir()) == []
    assert env["lock_calls"] == []


def test_dry_run_reports_the_principal_when_given(tool, env, capsys):
    """A given principal is shown in the dry-run report, and nothing is written."""
    assert tool.main(_dry_args("aws-mba", principal="operator")) == 0
    assert "would register: id=aws-mba principal=operator" in capsys.readouterr().out


def test_dry_run_refuses_an_id_already_registered_in_another_case(tool, env, capsys):
    """A dry-run reports a case-only duplicate as a refusal, and writes nothing."""
    _seed_client(env, "mba")

    rc = tool.main(_dry_args("MBA"))

    assert rc == 1
    assert "REFUSED" in capsys.readouterr().out
    registry = _registry(env)
    try:
        family = [c["id"] for c in registry.list_clients() if c["id"].casefold() == "mba"]
    finally:
        registry.close()
    assert family == ["mba"]


@pytest.mark.parametrize("bad_id", ["a_b", "has space", "x_", "a:b"])
def test_invalid_client_id_is_refused_in_dry_run(tool, env, bad_id):
    """An id with a character outside the shape is refused, and nothing is written."""
    assert tool.main(_dry_args(bad_id)) == 1
    assert env["lock_calls"] == []


def test_a_client_id_may_be_a_source_reserved_word(tool, env):
    """A client id is its own namespace: 'tag' and 'all' are valid client ids."""
    assert tool.main(_dry_args("tag")) == 0
    assert tool.main(_dry_args("all")) == 0


# ---------------------------------------------------------------------------
# Apply
# ---------------------------------------------------------------------------

def test_apply_stores_the_hash_of_the_file_content(tool, env):
    """The registry holds sha256 of the file's content, which is the secret, and the lock was taken."""
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    rc = tool.main(_apply_args(env, "aws-mba", secret_file))

    assert rc == 0
    secret = secret_file.read_text(encoding="utf-8")
    row = _client_row(env, "aws-mba")
    assert row["id"] == "aws-mba"
    assert row["principal"] is None
    assert _stored_hash(env, "aws-mba") == hashlib.sha256(secret.encode("utf-8")).hexdigest()
    assert len(env["lock_calls"]) == 1


def test_apply_stores_the_principal_as_given(tool, env):
    """--principal is stored as given; it is informational under the shared-secret mode."""
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    assert tool.main(_apply_args(env, "aws-mba", secret_file, principal="operator")) == 0

    assert _client_row(env, "aws-mba")["principal"] == "operator"


def test_apply_stamps_created_at(tool, env):
    """The registration stamps created_at, which --list shows."""
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    assert tool.main(_apply_args(env, "aws-mba", secret_file)) == 0

    assert _client_row(env, "aws-mba")["created_at"]


def test_secret_file_is_mode_0600(tool, env):
    """The secret file is readable and writable by its owner only."""
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    tool.main(_apply_args(env, "aws-mba", secret_file))

    assert stat.S_IMODE(secret_file.stat().st_mode) == 0o600


def test_existing_secret_out_is_refused_and_not_overwritten(tool, env):
    """An existing --secret-out is refused, its content is kept, and nothing is registered."""
    secret_file = env["tmp"] / "secrets" / "aws-mba"
    secret_file.write_text("old-content", encoding="utf-8")

    rc = tool.main(_apply_args(env, "aws-mba", secret_file))

    assert rc == 1
    assert secret_file.read_text(encoding="utf-8") == "old-content"
    assert _client_row(env, "aws-mba") is None


def test_case_only_duplicate_is_refused_and_leaves_no_file(tool, env):
    """Registering 'MBA' after 'mba' is refused, and the refused id writes no secret file."""
    secrets_dir = env["tmp"] / "secrets"
    first = secrets_dir / "mba"
    assert tool.main(_apply_args(env, "mba", first)) == 0
    first_content = first.read_text(encoding="utf-8")

    # On a case-insensitive filesystem 'MBA' and 'mba' are one file, so check the directory listing
    # and the first file's content rather than a path's existence.
    second = secrets_dir / "MBA"
    rc = tool.main(_apply_args(env, "MBA", second))

    assert rc == 1
    assert sorted(p.name for p in secrets_dir.iterdir()) == ["mba"]
    assert first.read_text(encoding="utf-8") == first_content
    registry = _registry(env)
    try:
        assert [c["id"] for c in registry.list_clients() if c["id"].casefold() == "mba"] == ["mba"]
    finally:
        registry.close()


def test_failed_registration_removes_the_secret_file(tool, env, monkeypatch):
    """If the registration fails after the file is written, the file is removed."""
    def fail(self, *args, **kwargs):
        raise ValueError("simulated registration failure")

    monkeypatch.setattr(tool.RegistryDB, "register_client", fail)
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    rc = tool.main(_apply_args(env, "aws-mba", secret_file))

    assert rc == 1
    assert not secret_file.exists()


def test_apply_without_secret_out_is_a_usage_error(tool, env):
    """--apply needs --secret-out. argparse exits with 2 and nothing is taken or written."""
    with pytest.raises(SystemExit) as exc:
        tool.main(["--id", "aws-mba", "--apply"])
    assert exc.value.code == 2
    assert env["lock_calls"] == []


def test_an_empty_principal_is_a_usage_error(tool, env):
    """A principal given but blank is refused as a usage error, before anything is taken or written."""
    with pytest.raises(SystemExit) as exc:
        tool.main(_dry_args("aws-mba", principal="  "))
    assert exc.value.code == 2


def test_missing_id_is_a_usage_error(tool, env):
    """Registering, rotating and dry-running all need --id; only --list does not."""
    with pytest.raises(SystemExit) as exc:
        tool.main([])
    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# The secret is never printed
# ---------------------------------------------------------------------------

def test_stdout_and_stderr_never_contain_the_secret(tool, env, capsys):
    """Neither output stream carries the secret. The path of the secret file is reported."""
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    rc = tool.main(_apply_args(env, "aws-mba", secret_file, principal="operator"))

    captured = capsys.readouterr()
    secret = secret_file.read_text(encoding="utf-8")
    assert rc == 0
    assert secret not in captured.out
    assert secret not in captured.err
    assert f"secret written to {secret_file}" in captured.out
    assert "registered: id=aws-mba principal=operator" in captured.out


# ---------------------------------------------------------------------------
# --list
# ---------------------------------------------------------------------------

def test_list_with_no_registry_says_so_and_takes_no_lock(tool, env, capsys):
    """Before any registration the list reports no clients, creates no registry and takes no lock."""
    rc = tool.main(["--list"])

    assert rc == 0
    assert "no registry (registry.db) yet" in capsys.readouterr().out
    assert not Path(registry_db_path(env["config"])).exists()
    assert env["lock_calls"] == []


def test_list_shows_ids_and_created_at_but_never_a_hash(tool, env, capsys):
    """Each client is listed with its id and created_at. Neither the hash nor a secret appears."""
    known_hash = _seed_client(env, "aws-mba")
    _seed_client(env, "k11-home")

    rc = tool.main(["--list"])

    out = capsys.readouterr().out
    assert rc == 0
    assert "client: id=aws-mba created_at=" in out
    assert "client: id=k11-home created_at=" in out
    assert known_hash not in out
    assert "secret" not in out.lower()
    assert env["lock_calls"] == []


def test_list_refuses_a_registry_that_belongs_to_another_registrar(tool, env, capsys):
    """The list reads the registry only when its stored registrar name is this one."""
    registry = _registry(env)
    try:
        registry.check_or_set_identity("other-registrar")
    finally:
        registry.close()

    rc = tool.main(["--list"])

    assert rc == 1
    assert "REFUSED" in capsys.readouterr().out


@pytest.mark.parametrize("extra", [["--apply", "--secret-out", "x"], ["--rotate-secret"], ["--principal", "p"]])
def test_list_with_another_option_is_a_usage_error(tool, env, extra):
    """--list combined with a registration or rotation option is a usage error."""
    with pytest.raises(SystemExit) as exc:
        tool.main(["--list", *extra])
    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# Secret rotation (--rotate-secret)
# ---------------------------------------------------------------------------

def _rotate_args(client_id: str, secret_out: Path | None = None) -> list[str]:
    args = ["--rotate-secret", "--id", client_id]
    if secret_out is not None:
        args += ["--apply", "--secret-out", str(secret_out)]
    return args


def test_rotate_dry_run_writes_nothing_and_takes_no_lock(tool, env, capsys):
    """The rotation dry-run reports the client, and leaves the stored hash, the files and the lock alone."""
    old_hash = _seed_client(env, "aws-mba", principal="operator")

    rc = tool.main(_rotate_args("aws-mba"))

    assert rc == 0
    assert "would rotate the secret of: id=aws-mba principal=operator" in capsys.readouterr().out
    assert _stored_hash(env, "aws-mba") == old_hash
    assert list((env["tmp"] / "secrets").iterdir()) == []
    assert env["lock_calls"] == []


def test_rotate_refuses_an_unknown_id_in_dry_run_and_apply(tool, env):
    """A client that is not registered cannot be rotated. Neither mode writes a secret file."""
    secret_file = env["tmp"] / "secrets" / "ghost"

    assert tool.main(_rotate_args("ghost")) == 1
    assert tool.main(_rotate_args("ghost", secret_file)) == 1
    assert not secret_file.exists()
    assert env["lock_calls"] == [str(env["tmp"] / "rag-ingest.lock")]


def test_rotate_apply_replaces_the_hash_with_the_hash_of_the_new_file(tool, env):
    """After --apply the stored hash is the SHA-256 of the new file's content, and the old hash is gone."""
    old_hash = _seed_client(env, "aws-mba")
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    rc = tool.main(_rotate_args("aws-mba", secret_file))

    assert rc == 0
    secret = secret_file.read_text(encoding="utf-8")
    assert _stored_hash(env, "aws-mba") == hashlib.sha256(secret.encode("utf-8")).hexdigest()
    assert _stored_hash(env, "aws-mba") != old_hash
    assert len(env["lock_calls"]) == 1


def test_rotate_keeps_the_principal(tool, env):
    """Rotating changes only the hash: the principal the client was registered with is kept."""
    _seed_client(env, "aws-mba", principal="operator")
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    assert tool.main(_rotate_args("aws-mba", secret_file)) == 0

    assert _client_row(env, "aws-mba")["principal"] == "operator"


def test_rotate_writes_the_new_secret_with_mode_0600(tool, env):
    """The rotated secret file is created with owner-only permissions."""
    _seed_client(env, "aws-mba")
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    tool.main(_rotate_args("aws-mba", secret_file))

    assert stat.S_IMODE(secret_file.stat().st_mode) == 0o600


def test_rotate_matches_the_id_in_any_letter_case(tool, env):
    """Rotating 'AWS-MBA' finds the client registered as 'aws-mba', and keeps the stored case."""
    _seed_client(env, "aws-mba")
    secret_file = env["tmp"] / "secrets" / "AWS-MBA"

    assert tool.main(_rotate_args("AWS-MBA", secret_file)) == 0

    secret = secret_file.read_text(encoding="utf-8")
    assert _client_row(env, "aws-mba")["id"] == "aws-mba"
    assert _stored_hash(env, "aws-mba") == hashlib.sha256(secret.encode("utf-8")).hexdigest()


def test_rotate_refuses_an_existing_secret_out_and_keeps_the_hash(tool, env):
    """An existing --secret-out is refused, its content is kept, and the stored hash does not change."""
    old_hash = _seed_client(env, "aws-mba")
    secret_file = env["tmp"] / "secrets" / "aws-mba"
    secret_file.write_text("old-content", encoding="utf-8")

    rc = tool.main(_rotate_args("aws-mba", secret_file))

    assert rc == 1
    assert secret_file.read_text(encoding="utf-8") == "old-content"
    assert _stored_hash(env, "aws-mba") == old_hash


def test_rotate_removes_the_new_file_when_the_hash_is_not_replaced(tool, env, monkeypatch):
    """If the hash cannot be replaced after the file is written, the new file is removed and the refusal reported."""
    old_hash = _seed_client(env, "aws-mba")
    monkeypatch.setattr(tool.RegistryDB, "set_client_secret_hash", lambda self, client_id, secret_hash: False)
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    rc = tool.main(_rotate_args("aws-mba", secret_file))

    assert rc == 1
    assert not secret_file.exists()
    assert _stored_hash(env, "aws-mba") == old_hash


def test_rotate_with_principal_is_a_usage_error(tool, env):
    """A rotation keeps the principal, so passing --principal is a usage error."""
    with pytest.raises(SystemExit) as exc:
        tool.main(["--rotate-secret", "--id", "aws-mba", "--principal", "operator"])
    assert exc.value.code == 2
    assert env["lock_calls"] == []


def test_rotate_apply_without_secret_out_is_a_usage_error(tool, env):
    """--rotate-secret --apply needs --secret-out, like the register apply."""
    with pytest.raises(SystemExit) as exc:
        tool.main(["--rotate-secret", "--id", "aws-mba", "--apply"])
    assert exc.value.code == 2
    assert env["lock_calls"] == []


def test_rotate_stdout_and_stderr_never_contain_the_secret(tool, env, capsys):
    """The rotated secret never reaches either output stream."""
    _seed_client(env, "aws-mba")
    secret_file = env["tmp"] / "secrets" / "aws-mba"

    assert tool.main(_rotate_args("aws-mba", secret_file)) == 0

    captured = capsys.readouterr()
    secret = secret_file.read_text(encoding="utf-8")
    assert secret not in captured.out
    assert secret not in captured.err
    assert f"secret written to {secret_file}" in captured.out


def test_write_secret_file_removes_the_partial_file_when_the_write_fails(tool, tmp_path):
    """A write that fails after O_EXCL created the file leaves no partial secret behind, and the error is raised."""
    secret_file = tmp_path / "aws-mba"
    # A lone surrogate cannot be encoded as UTF-8, so the write fails after the file exists.
    with pytest.raises(UnicodeEncodeError):
        tool.write_secret_file(str(secret_file), "abc\ud800")

    assert not secret_file.exists()


def test_write_secret_file_leaves_no_file_so_a_retry_can_create_it(tool, tmp_path):
    secret_file = tmp_path / "aws-mba"
    with pytest.raises(UnicodeEncodeError):
        tool.write_secret_file(str(secret_file), "abc\ud800")

    tool.write_secret_file(str(secret_file), "placeholder-secret")

    assert secret_file.read_text(encoding="utf-8") == "placeholder-secret"
    assert stat.S_IMODE(secret_file.stat().st_mode) == 0o600
