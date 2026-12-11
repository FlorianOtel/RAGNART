#!/usr/bin/env python3
"""
Register an endpoint source on the registry: one id, one connector, one owner, one secret.

An endpoint source is an input that a host (for example the operator's Mac) submits to through
the ingestion API (ragnart/ingest_api.py). Its requests carry a Bearer secret. This tool creates
the source in the store (sqlite/store.db, ragnart/store.py) and writes the
secret once, to a file the operator then copies to the host.

The registry keeps only the SHA-256 hex digest of the secret. The plaintext goes to --secret-out and
nowhere else. It is never printed, logged or returned: stdout and stderr carry the id, the kind,
the connector, the owner and the path of the secret file, and nothing else.

Modes (the dry-run is the default):

    --dry-run (default)   Validates the id and reports whether it is already registered (the
                          comparison is case-insensitive). Writes nothing, takes no lock.

    --apply               Under the ingestion lock. Refuses if the id is already registered in any
                          letter case, or if --secret-out already exists. Then:
                          1. Creates --secret-out with O_EXCL and mode 0600, and writes the secret.
                          2. Registers the source with kind 'endpoint' and the hash of the secret.
                          If step 2 fails, the secret file is removed, so no orphan secret is left.
                          The file is written before the registration, so a secret never exists
                          without its hash, and a refused run never leaves a file behind.

Secret rotation (--rotate-secret, session B2) replaces the secret of a source that already exists,
of any kind. The source's connector and owner are kept, so --connector and --owner must not be
given with it. The same rules apply:

    --rotate-secret --id MBP                       Dry-run (the default). Reports the source it
                                                   would rotate. Writes nothing, takes no lock.
    --rotate-secret --id MBP --apply --secret-out  Under the ingestion lock. Refuses an id that is
                                                   not registered (any letter case), or an existing
                                                   --secret-out. Then:
                                                   1. Creates --secret-out with O_EXCL and mode 0600,
                                                      and writes the new secret.
                                                   2. Replaces the stored hash with the hash of the
                                                      new secret. If step 2 fails, the new secret
                                                      file is removed; the old secret stays valid.
                                                   The old secret stops working as soon as the hash
                                                   is replaced (the registry reads the hash on every
                                                   request), so the new file must reach the host
                                                   in the same operation.

Usage (run from project root):
    python utils/rag_source_register.py --id MBP --connector filesystem --owner <owner>
    python utils/rag_source_register.py --id MBP --connector filesystem --owner <owner> \\
        --apply --secret-out /path/to/secrets/MBP
    python utils/rag_source_register.py --rotate-secret --id nas
    python utils/rag_source_register.py --rotate-secret --id nas --apply \\
        --secret-out /path/to/secrets/nas

Exit codes: 0 when the run registered or rotated (apply) or would do so (dry-run). 1 when refused:
an invalid id, an id already registered (register) or not registered (rotate), an existing
--secret-out, or a write that failed. 2 for a usage error (argparse), including --apply without
--secret-out, and --connector or --owner given with --rotate-secret.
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

from ragnart.catalogue import ENDPOINT_CONNECTORS  # noqa: E402
from ragnart.connector_decl import submitted_connectors  # noqa: E402
from ragnart.config import load_config, store_db_path  # noqa: E402
from ragnart.lock import acquire_or_exit, lock_path_from_config  # noqa: E402
from ragnart.store import StoreDB, StoreOutdatedError  # noqa: E402
from ragnart.schema import validate_source_id  # noqa: E402

logger = logging.getLogger(__name__)




# The kind every source registered by this tool gets. Registry sources are created by the migrations.
ENDPOINT_KIND = "endpoint"

# The connectors an endpoint source may use in B1 (ragnart/catalogue.py ENDPOINT_CONNECTORS).
CONNECTORS = ENDPOINT_CONNECTORS


def registrable_connectors(config: dict) -> frozenset[str]:
    """
    The connectors an endpoint source may be registered with: the endpoint connectors, and the submitted connectors of
    the configuration (the web connector and each declared connector, ragnart/connector_decl.py submitted_connectors()).

    Widening ENDPOINT_CONNECTORS itself is not done: that tuple is what the Mac endpoint scanner supports.
    """
    return frozenset(CONNECTORS) | frozenset(submitted_connectors(config))

# Bytes of entropy in the generated secret. token_urlsafe(32) gives a 43-character string.
SECRET_BYTES = 32


def secret_hash(secret: str) -> str:
    """Return the SHA-256 hex digest of the secret. Only this digest is ever stored."""
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def write_secret_file(path: str, secret: str) -> None:
    """
    Create `path` with mode 0600 and write the secret into it.

    O_EXCL makes the call fail if the file already exists, so an existing secret is never
    overwritten. The mode is set at creation, so the secret is never readable by others.
    """
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(secret)


def existing_source(store_path: str, source_id: str) -> dict | None:
    """
    Return the registered source whose id matches source_id in any letter case, or None.

    The store file may be absent (a fresh registry): then nothing is registered yet.
    """
    if not Path(store_path).exists():
        return None
    store = StoreDB(store_path, read_only=True)
    try:
        return store.source_by_id(source_id)
    finally:
        store.close()


def run_dry_run(store_path: str, source_id: str, connector: str, owner: str | None) -> int:
    """Report what --apply would do. Writes nothing. Returns the exit code."""
    print("=== rag_source_register (DRY-RUN) ===")
    try:
        validate_source_id(source_id)
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 1
    if not Path(store_path).exists():
        print("store (store.db): absent; --apply would create it")
    existing = existing_source(store_path, source_id)
    if existing is not None:
        print(f"REFUSED (would refuse on --apply): {source_id!r} is already registered as "
              f"{existing['id']!r} (ids are compared case-insensitively)")
        return 1
    print(f"would register: id={source_id} kind={ENDPOINT_KIND} connector={connector} owner={owner}")
    print("(dry-run: nothing written. Re-run with --apply and --secret-out to register.)")
    return 0


def run_apply(
    store_path: str, source_id: str, connector: str, owner: str, secret_out: str, registry_name: str
) -> int:
    """
    Register the source and write its secret. The caller already holds the ingestion lock.

    Returns the exit code. The secret is never printed: only the path is reported.
    """
    try:
        validate_source_id(source_id)
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 1
    # A writable open first: it migrates an older store, which a read-only open would refuse.
    store = StoreDB(store_path)
    try:
        # Refuse a store that belongs to another registry, before the source is written.
        store.check_or_set_identity(registry_name)
        already = store.source_by_id(source_id)
    finally:
        store.close()
    if already is not None:
        print(f"REFUSED: {source_id!r} is already registered (ids are compared case-insensitively). "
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

    store = StoreDB(store_path)
    try:
        store.register_source(source_id, connector, ENDPOINT_KIND, owner, secret_hash(secret))
    except ValueError as exc:
        # Registration failed (a race with another registration, say). Remove the secret file so
        # no secret is left without a registered hash.
        os.remove(secret_out)
        print(f"REFUSED: {exc}. The secret file was removed; nothing was registered.")
        return 1
    finally:
        store.close()

    print(f"registered: id={source_id} kind={ENDPOINT_KIND} connector={connector} owner={owner}")
    print(f"secret written to {secret_out}")
    return 0


def run_rotate_dry_run(store_path: str, source_id: str) -> int:
    """Report what --rotate-secret --apply would do. Writes nothing. Returns the exit code."""
    print("=== rag_source_register --rotate-secret (DRY-RUN) ===")
    existing = existing_source(store_path, source_id)
    if existing is None:
        print(f"REFUSED (would refuse on --apply): {source_id!r} is not registered")
        return 1
    print(f"would rotate the secret of: id={existing['id']} kind={existing['kind']} "
          f"connector={existing['connector']} owner={existing['owner']}")
    print("(dry-run: nothing written. Re-run with --apply and --secret-out to rotate.)")
    return 0


def run_rotate_apply(store_path: str, source_id: str, secret_out: str, registry_name: str) -> int:
    """
    Replace the stored secret hash of a registered source and write the new secret.

    The caller already holds the ingestion lock. Returns the exit code. The secret is never
    printed: only the path is reported.
    """
    # A writable open first: it migrates an older store, which a read-only open would refuse.
    store = StoreDB(store_path)
    try:
        # Refuse a store that belongs to another registry, before the source is written.
        store.check_or_set_identity(registry_name)
        existing = store.source_by_id(source_id)
    finally:
        store.close()
    if existing is None:
        print(f"REFUSED: {source_id!r} is not registered. Nothing was written.")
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

    store = StoreDB(store_path)
    try:
        updated = store.set_secret_hash(existing["id"], secret_hash(secret))
    finally:
        store.close()
    if not updated:
        # The hash was not replaced, so the new file would be a secret the registry does not accept. Remove it.
        os.remove(secret_out)
        print(f"REFUSED: the hash of {existing['id']!r} was not replaced. The secret file was removed.")
        return 1

    print(f"rotated: id={existing['id']} kind={existing['kind']} "
          f"connector={existing['connector']} owner={existing['owner']}")
    print(f"secret written to {secret_out}")
    return 0


def _refused_if_outdated(dry_run, store_path: str, *args) -> int:
    """Run a dry-run; a store at the wrong schema version is reported as REFUSED, not raised."""
    try:
        return dry_run(store_path, *args)
    except StoreOutdatedError as exc:
        print(f"REFUSED: {exc}")
        return 1


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns the process exit code (see the module docstring)."""
    parser = argparse.ArgumentParser(
        description="Register an endpoint source on the registry and write its secret to a file, "
                    "or rotate the secret of an existing source."
    )
    parser.add_argument("--id", required=True, help="The source id, e.g. MBP. Case is kept; comparisons ignore it.")
    # --connector and --owner are needed to register, and must be absent when rotating: a rotation keeps them.
    parser.add_argument(
        "--connector",
        help="The source's connector (register only): filesystem or claude_code, or the web connector or a connector "
             "the configuration declares (checked against the configuration).",
    )
    parser.add_argument("--owner", help="The fixed owner of the source's items, e.g. <owner> (register only).")
    parser.add_argument(
        "--rotate-secret",
        action="store_true",
        help="Replace the secret of an existing source of any kind, instead of registering a new one.",
    )
    parser.add_argument(
        "--secret-out",
        help="Where the plaintext secret is written (created with mode 0600, never overwritten). "
             "Required with --apply.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Report only (the default).")
    mode.add_argument("--apply", action="store_true", help="Register the source (or rotate its secret) and write the secret file.")
    parser.add_argument("--config", default=None, help="configuration file (default: $RAGNART_CONFIG, then ~/.ragnart/config-path)")
    args = parser.parse_args(argv)
    if args.apply and not args.secret_out:
        parser.error("--apply needs --secret-out: the secret is written only to that file")
    if args.rotate_secret:
        if args.connector is not None or args.owner is not None:
            parser.error("--rotate-secret keeps the source's connector and owner: do not pass --connector or --owner")
    else:
        if args.connector is None:
            parser.error("--connector is required to register a source")
        if args.owner is None:
            parser.error("--owner is required to register a source")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    config = load_config(args.config)
    if args.connector is not None and args.connector not in registrable_connectors(config):
        parser.error(f"--connector must be one of {', '.join(sorted(registrable_connectors(config)))}, not {args.connector!r}")
    registry_name = config["registry"]["name"]
    store_path = store_db_path(config)
    if args.rotate_secret:
        if not args.apply:
            # The dry-run takes no lock and writes nothing.
            return _refused_if_outdated(run_rotate_dry_run, store_path, args.id)
        acquire_or_exit(lock_path_from_config(config))
        return run_rotate_apply(store_path, args.id, args.secret_out, registry_name)

    if not args.apply:
        # The dry-run takes no lock and writes nothing.
        return _refused_if_outdated(run_dry_run, store_path, args.id, args.connector, args.owner)

    # Apply: take the single-writer ingestion lock before the store is opened for writing.
    acquire_or_exit(lock_path_from_config(config))
    return run_apply(store_path, args.id, args.connector, args.owner, args.secret_out, registry_name)


if __name__ == "__main__":
    sys.exit(main())
