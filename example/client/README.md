# client example

A template, not a runnable instance. A real instance's client card and secret files live on the host that calls
the registrars, and in the private instance repository named `RAGNART-client-<name>` (role is one of `registrar`,
`source`, `client`; name identifies the particular host or caller). The design is in
`docs/RAGNART-design.md` §2.4.3. The split between this public repository and the private instance repositories
is decision D60 (`docs/RAGNART-design.md` §14).

Files in this folder:

- `client.yaml.example`: the client card, with placeholder values. It loads with `ragnart/client_card.py`'s
  `load_client_card()`, so a copy with its placeholders filled in passes the same check.

A client is a caller of the search API of one or more registrars. It is not a principal: it holds one shared
secret per registrar, and the registrar checks that secret on every `/v1/search`, `/v1/projects` and `/v1/info`
request. `/health` stays open for liveness only.

| Dimension | Fill in for your host |
|---|---|
| Card location | `~/.ragnart/client.yaml` (the default; `RAGNART_CLIENT_CARD` names another path for tests only) |
| Registrars on the card | one entry per registrar this host may query: `url`, `secret_file` |
| Secret files | `~/.ragnart/secrets/<registrar name>`, one per entry, owner-only |
| Registrar side | the client id registered with `utils/rag_client_register.py` on each registrar |

## The card

The card is a mapping with one top-level key, `registrars`. Each registrar name maps to exactly two keys:

- `url`: an `http` or `https` URL with a host, the registrar's search API (port 8100 on the registrar).
- `secret_file`: the path of the file that holds this host's secret for that registrar. The card holds the path only.

Anything else is refused, so a typo is reported rather than ignored. The order of the entries is the order
`ragnart registrars` prints them in. The card never names a registrar that is not on it: a registrar absent from the
card is never queried, even with `@all`, which means every registrar on the card.

## Secret files and directories

- `~/.ragnart/` is `0700`, and so is every directory under it.
- Each secret file is `0600`, one line, and holds only the secret. The card and every secret file are refused when
  they are readable by their group or by others.
- `utils/rag_client_register.py --apply --secret-out <path>` writes a new secret with `O_EXCL` and mode `0600`. The
  registrar stores only the SHA-256 digest; the plaintext exists in that one file and nowhere else.
- Nothing prints or logs a secret. The skill (`/ragnart`) calls the CLI, never reads a card or a secret file itself,
  so no secret enters a transcript.

## Using the card

- `ragnart registrars`: for every card entry, the live status: URL, reachable or not, whether the secret is accepted
  (or refused with 401), whether the registrar's own name matches the card's name, its pipeline and models, and its
  sources and notebooks. Read-only.
- `ragnart search @<name> "<query>"`: search one registrar. `@` is required. Several registrars may be named
  (`@aws @home`), and `@all` means every registrar on the card. There is no default registrar: a search without
  `@` is refused, and the CLI lists the registrars the card holds. Each registrar's verdict is printed on its own
  block; verdicts are never merged.

## Reserved registrar names

The names `all`, `any`, `none`, `default` and `local` are reserved. The registrar refuses them in its own
configuration, and the card refuses them as entry names. A registrar name is lowercase letters, digits and hyphens,
starting with a letter or digit.

## Where a real card lives

A real card, with its registrars' URLs and its secret files, lives only on the host that uses it, and in the private
instance repository `RAGNART-client-<name>`. It never lives in this public folder, and nothing in this folder holds a
real host, address, path or secret. `test_example_no_identifiers.py` checks that for every file under `example/`.
