#!/usr/bin/env python3
"""
Register a client of the search API on the registrar: one id, one shared secret, one file for the host.

A client is a caller of the search API (ragnart/service.py, /v1/search, /v1/projects, /v1/info). It presents
`Authorization: Bearer <secret>`, and the registrar checks the secret against the `clients` table of the
registry (sqlite/registry.db, migration 7, ragnart/registry.py). This tool creates the client and writes the
secret once, to a file the operator then copies to the host's client card (~/.ragnart/client.yaml, ragnart/client_card.py).

The registrar keeps only the SHA-256 hex digest of the secret. The plaintext goes to --secret-out and nowhere
else. It is never printed, logged or returned: stdout and stderr carry the id, the principal (if any) and the path
of the secret file, and nothing else.

Under the shared-secret authentication mode (auth.mode, D54) a client is not a principal, so --principal is
optional and only informational. It is stored as given and defaults to none.

Modes (the dry-run is the default):

    --dry-run (default)   Validates the id and reports whether it is already registered (the comparison is
                          case-insensitive). Writes nothing, takes no lock.

    --apply               Under the ingestion lock. Refuses if the id is already registered in any letter case,
                          or if --secret-out already exists. Then:
                          1. Creates --secret-out with O_EXCL and mode 0600, and writes the secret.
                          2. Registers the client with the hash of the secret.
                          If step 2 fails, the secret file is removed, so no orphan secret is left. The file is
                          written before the registration, so a secret never exists without its hash, and a
                          refused run never leaves a file behind.

    --list                Read-only. Prints each registered client's id and created_at. Never prints or hashes a
                          secret. Takes no lock.

Secret rotation (--rotate-secret) replaces the secret of a client that already exists. The client's principal is
kept, so --principal must not be given with it. The same rules apply:

    --rotate-secret --id aws-mba                    Dry-run (the default). Reports the client it would rotate.
                                                    Writes nothing, takes no lock.
    --rotate-secret --id aws-mba --apply --secret-out PATH
                                                    Under the ingestion lock. Refuses an id that is not registered
                                                    (any letter case), or an existing --secret-out. Then:
                                                    1. Creates --secret-out with O_EXCL and mode 0600, and writes
                                                       the new secret.
                                                    2. Replaces the stored hash with the hash of the new secret.
                                                       If step 2 fails, the new file is removed; the old secret
                                                       stays valid.
                                                    The old secret stops working as soon as the hash is replaced
                                                    (the search service reads the clients table on every request),
                                                    so the new file must reach the host in the same operation.

Lock: --apply and --rotate-secret --apply take the ingestion lock (rag.ingest_lock), as utils/rag_source_register.py
does. Every writer of the registry's rows takes that lock (the ingest API, the intake worker, the registrar setup
and the source register), so a client write cannot interleave with them. The search service takes no lock: it only
reads. The dry-run and --list write nothing, so they take none.

Usage (run from project root):
    python utils/rag_client_register.py --list
    python utils/rag_client_register.py --id aws-mba
    python utils/rag_client_register.py --id aws-mba --apply --secret-out /path/to/secrets/aws-mba
    python utils/rag_client_register.py --id aws-mba --principal operator --apply --secret-out /path/to/secrets/aws-mba
    python utils/rag_client_register.py --rotate-secret --id aws-mba --apply --secret-out /path/to/secrets/aws-mba

Exit codes: 0 when the run registered, rotated or listed (apply) or would do so (dry-run). 1 when refused: an
invalid id, an id already registered (register) or not registered (rotate), an existing --secret-out,
an unreadable registry identity, or a write that failed. 2 for a usage error (argparse), including --apply without
--secret-out, an empty --principal, --principal with --rotate-secret, and --list combined with a registration option.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import secrets
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ragnart.config import load_config, registry_db_path  # noqa: E402
from ragnart.identity import RegistrarIdentityError  # noqa: E402
from ragnart.lock import acquire_or_exit, lock_path_from_config  # noqa: E402
from ragnart.registry import RegistryDB, RegistryOutdatedError  # noqa: E402
from ragnart.schema import validate_client_id  # noqa: E402

logger = logging.getLogger(__name__)

# Bytes of entropy in the generated secret. token_urlsafe(32) gives a 43-character string. The same as the source tool.
SECRET_BYTES = 32


def secret_hash(secret: str) -> str:
    """Return the SHA-256 hex digest of the secret. Only this digest is ever stored."""
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def write_secret_file(path: str, secret: str) -> None:
    """
    Create `path` with mode 0600 and write the secret into it.

    O_EXCL makes the call fail if the file already exists, so an existing secret is never overwritten.
    The mode is set at creation, so the secret is never readable by others.

    If the write fails after the file was created, the partial file is removed and the error is raised again:
    a half-written secret must not be left behind, and a retry must find no file at the path.
    """
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        handle = os.fdopen(fd, "w", encoding="utf-8")
    except BaseException:
        os.close(fd)
        _remove_partial(path)
        raise
    try:
        with handle:
            handle.write(secret)
    except BaseException:
        _remove_partial(path)
        raise


def _remove_partial(path: str) -> None:
    """Remove a file that write_secret_file created but could not finish writing. A missing file is not an error."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def existing_client(registry_path: str, client_id: str) -> dict | None:
    """
    Return the registered client whose id matches client_id in any letter case, or None.

    The registry file may be absent (a fresh registrar): then nothing is registered yet.
    """
    if not Path(registry_path).exists():
        return None
    registry = RegistryDB(registry_path, read_only=True)
    try:
        return registry.client_by_id(client_id)
    finally:
        registry.close()


def _principal_text(principal: str | None) -> str:
    """The principal as the reports show it: the value, or 'none' when the operator gave none."""
    return "none" if principal is None else principal


def run_list(registry_path: str, registrar_name: str) -> int:
    """Print every registered client's id and created_at. Read-only. Never prints a secret or a hash."""
    print("=== rag_client_register --list ===")
    if not Path(registry_path).exists():
        print("no registry (registry.db) yet: no clients are registered")
        return 0
    try:
        registry = RegistryDB(registry_path, read_only=True)
    except RegistryOutdatedError as exc:
        print(f"REFUSED: {exc}")
        return 1
    try:
        # The registry must belong to this registrar, as for every other tool that reads it.
        registry.check_identity_read_only(registrar_name)
        clients = registry.list_clients()
    except RegistrarIdentityError as exc:
        print(f"REFUSED: {exc}")
        return 1
    finally:
        registry.close()
    if not clients:
        print("no clients are registered")
        return 0
    for client in clients:
        print(f"client: id={client['id']} created_at={client['created_at']}")
    return 0


def run_dry_run(registry_path: str, client_id: str, principal: str | None) -> int:
    """Report what --apply would do. Writes nothing. Returns the exit code."""
    print("=== rag_client_register (DRY-RUN) ===")
    try:
        validate_client_id(client_id)
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 1
    if not Path(registry_path).exists():
        print("registry (registry.db): absent; --apply would create it")
    existing = existing_client(registry_path, client_id)
    if existing is not None:
        print(f"REFUSED (would refuse on --apply): {client_id!r} is already registered as "
              f"{existing['id']!r} (ids are compared case-insensitively)")
        return 1
    print(f"would register: id={client_id} principal={_principal_text(principal)}")
    print("(dry-run: nothing written. Re-run with --apply and --secret-out to register.)")
    return 0


def run_apply(
    registry_path: str, client_id: str, principal: str | None, secret_out: str, registrar_name: str
) -> int:
    """
    Register the client and write its secret. The caller already holds the ingestion lock.

    Returns the exit code. The secret is never printed: only the path is reported.
    """
    try:
        validate_client_id(client_id)
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 1
    # A writable open first: it migrates an older registry, which a read-only open would refuse.
    registry = RegistryDB(registry_path)
    try:
        # Refuse a registry that belongs to another registrar, before the client is written.
        registry.check_or_set_identity(registrar_name)
        already = registry.client_by_id(client_id)
    finally:
        registry.close()
    if already is not None:
        print(f"REFUSED: {client_id!r} is already registered (ids are compared case-insensitively). "
              "Nothing was written.")
        return 1
    if os.path.lexists(secret_out):
        print(f"REFUSED: {secret_out} already exists. Nothing was written.")
        return 1

    secret = secrets.token_urlsafe(SECRET_BYTES)
    # The file comes first: if it cannot be written, nothing is registered.
    try:
        write_secret_file(secret_out, secret)
    except OSError as exc:
        print(f"REFUSED: cannot write the secret file {secret_out}: {exc.strerror}. Nothing was registered.")
        return 1

    registry = RegistryDB(registry_path)
    try:
        registry.register_client(client_id, secret_hash(secret), principal)
    except ValueError as exc:
        # Registration failed (a race with another registration, say). Remove the secret file so no
        # secret is left without a registered hash.
        os.remove(secret_out)
        print(f"REFUSED: {exc}. The secret file was removed; nothing was registered.")
        return 1
    finally:
        registry.close()

    print(f"registered: id={client_id} principal={_principal_text(principal)}")
    print(f"secret written to {secret_out}")
    return 0


def run_rotate_dry_run(registry_path: str, client_id: str) -> int:
    """Report what --rotate-secret --apply would do. Writes nothing. Returns the exit code."""
    print("=== rag_client_register --rotate-secret (DRY-RUN) ===")
    existing = existing_client(registry_path, client_id)
    if existing is None:
        print(f"REFUSED (would refuse on --apply): {client_id!r} is not registered")
        return 1
    print(f"would rotate the secret of: id={existing['id']} principal={_principal_text(existing['principal'])}")
    print("(dry-run: nothing written. Re-run with --apply and --secret-out to rotate.)")
    return 0


def run_rotate_apply(registry_path: str, client_id: str, secret_out: str, registrar_name: str) -> int:
    """
    Replace the stored secret hash of a registered client and write the new secret.

    The caller already holds the ingestion lock. Returns the exit code. The secret is never printed:
    only the path is reported.
    """
    # A writable open first: it migrates an older registry, which a read-only open would refuse.
    registry = RegistryDB(registry_path)
    try:
        # Refuse a registry that belongs to another registrar, before the client is written.
        registry.check_or_set_identity(registrar_name)
        existing = registry.client_by_id(client_id)
    finally:
        registry.close()
    if existing is None:
        print(f"REFUSED: {client_id!r} is not registered. Nothing was written.")
        return 1
    if os.path.lexists(secret_out):
        print(f"REFUSED: {secret_out} already exists. Nothing was written.")
        return 1

    secret = secrets.token_urlsafe(SECRET_BYTES)
    # The file comes first: if it cannot be written, the stored hash stays as it was.
    try:
        write_secret_file(secret_out, secret)
    except OSError as exc:
        print(f"REFUSED: cannot write the secret file {secret_out}: {exc.strerror}. Nothing was rotated.")
        return 1

    registry = RegistryDB(registry_path)
    try:
        updated = registry.set_client_secret_hash(existing["id"], secret_hash(secret))
    finally:
        registry.close()
    if not updated:
        # The hash was not replaced, so the new file would be a secret the registrar does not accept. Remove it.
        os.remove(secret_out)
        print(f"REFUSED: the hash of {existing['id']!r} was not replaced. The secret file was removed.")
        return 1

    print(f"rotated: id={existing['id']} principal={_principal_text(existing['principal'])}")
    print(f"secret written to {secret_out}")
    return 0


def _refused_if_outdated(dry_run, registry_path: str, *args) -> int:
    """Run a dry-run; a registry at the wrong schema version is reported as REFUSED, not raised."""
    try:
        return dry_run(registry_path, *args)
    except RegistryOutdatedError as exc:
        print(f"REFUSED: {exc}")
        return 1


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code (see the module docstring)."""
    parser = argparse.ArgumentParser(
        description="Register a client of the search API and write its shared secret to a file, "
                    "rotate the secret of an existing client, or list the registered clients."
    )
    parser.add_argument("--id", help="The client id, e.g. aws-mba. Case is kept; comparisons ignore it. "
                                     "Required unless --list.")
    parser.add_argument(
        "--principal",
        help="Optional and informational under the shared-secret mode: the operator's name for the client. "
             "Stored as given; none by default. Register only.",
    )
    parser.add_argument(
        "--rotate-secret",
        action="store_true",
        help="Replace the secret of an existing client, instead of registering a new one.",
    )
    parser.add_argument(
        "--secret-out",
        help="Where the plaintext secret is written (created with mode 0600, never overwritten). "
             "Required with --apply.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Report only (the default).")
    mode.add_argument("--apply", action="store_true",
                      help="Register the client (or rotate its secret) and write the secret file.")
    mode.add_argument("--list", action="store_true", help="List the registered clients (read-only).")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG)")
    args = parser.parse_args(argv)

    if args.list:
        if args.apply or args.rotate_secret or args.secret_out or args.principal or args.id:
            parser.error("--list takes no other option: it only lists the registered clients")
    else:
        if args.id is None:
            parser.error("--id is required (unless --list)")
        if args.apply and not args.secret_out:
            parser.error("--apply needs --secret-out: the secret is written only to that file")
        if args.principal is not None and not args.principal.strip():
            parser.error("--principal must not be empty when given")
        if args.rotate_secret and args.principal is not None:
            parser.error("--rotate-secret keeps the client's principal: do not pass --principal")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    config = load_config(args.config)
    registrar_name = config["registrar"]["name"]
    registry_path = registry_db_path(config)

    if args.list:
        return run_list(registry_path, registrar_name)
    if args.rotate_secret:
        if not args.apply:
            # The dry-run takes no lock and writes nothing.
            return _refused_if_outdated(run_rotate_dry_run, registry_path, args.id)
        acquire_or_exit(lock_path_from_config(config))
        return run_rotate_apply(registry_path, args.id, args.secret_out, registrar_name)

    if not args.apply:
        # The dry-run takes no lock and writes nothing.
        return _refused_if_outdated(run_dry_run, registry_path, args.id, args.principal)

    # Apply: take the single-writer ingestion lock before the registry is opened for writing.
    acquire_or_exit(lock_path_from_config(config))
    return run_apply(registry_path, args.id, args.principal, args.secret_out, registrar_name)


if __name__ == "__main__":
    sys.exit(main())
