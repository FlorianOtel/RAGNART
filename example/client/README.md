# client example

A template, not a runnable instance. A real instance's client card and secret files live on the host that calls
the registries, and in the private instance repository named `RAGNART-client-<name>` (role is one of `registry`,
`source`, `client`; name identifies the particular host or caller). The design is in
`docs/RAGNART-design.md` §2.4.3. The split between this public repository and the private instance repositories
is decision D60 (`docs/RAGNART-design.md` §14).

Files in this folder:

- `client.yaml.example`: the client card, with placeholder values. It loads with `ragnart/client_card.py`'s
  `load_client_card()`, so a copy with its placeholders filled in passes the same check.

A client is a caller of the search API of one or more registries. It is not a principal: it holds one shared
secret per registry, and the registry checks that secret on every `/v1/search`, `/v1/projects` and `/v1/info`
request. `/health` stays open for liveness only.

| Dimension | Fill in for your host |
|---|---|
| Card location | `~/.ragnart/client.yaml` (the default; `RAGNART_CLIENT_CARD` names another path for tests only) |
| Registries on the card | one entry per registry this host may query: `url`, `secret_file` |
| Secret files | `~/.ragnart/secrets/<registry name>`, one per entry, owner-only |
| Registry side | the client id registered with `utils/rag_client_register.py` on each registry |

## The card

The card is a mapping with a top-level key `registries`, and an optional `connectors` list. Each registry name maps to
two keys, and may take two more for submission:

- `url`: an `http` or `https` URL with a host, the registry's search API (port 8100 on the registry).
- `secret_file`: the path of the file that holds this host's secret for that registry. The card holds the path only.
- `ingest_url` (optional, with `submit`): the registry's ingestion API (port 8101), an `http` or `https` URL with a host.
- `submit` (optional): for each connector type this host submits items for, the endpoint source it submits as:
  `source_id` and `secret_file`. The type is `web` (http and https, built in) or a type declared under `connectors`
  with `schemes`.

`connectors` is the list ragnart.yaml takes (type, schemes, hosts, fetcher). A host that only submits (`ragnart add
--origin`, `ragnart remove --origin`) needs it, since the fetch runs here. See the commented block in
`client.yaml.example`.

A connector entry may take a `capabilities` list (D93): the operations the connector enables on this host, for the item
types it enables them for. Each entry names one `operation` (`read`, `edit`, `live_edit`, `render` or `observe`; `fetch`
comes from the connector's own fetcher), its `types` (the capability types of `ragnart/schema.py`; Markdown and text need
no entry, because the harness's native tools enable every operation on them), and its `provider`: `mcp` with the server's
name and an optional `tool`, `skill` with the skill's name, or `cli` with the command. An optional `notes` names prose the
skill follows, such as a host add-on's file. A connector whose claim fields are not on this card, a built-in one
(`filesystem`, `claude_code`, `opencode`, `web`) or one declared in the host's `ragnart.yaml`, takes the list as a
capability-only entry on the same `connectors` list: its `type` and `capabilities`, with no `schemes`, `hosts` or
`fetcher`. A capability-only entry for a type that neither this card nor the configuration declares is kept and never
applies, since no connector of that type claims an item. `ragnart capabilities <path|uri> [--json]` prints, for one local file, `.url` shortcut or URI, each
operation as available with the provider that enables it, or as not available on this host. A `cli` provider is checked on
the host's PATH, a `skill` provider by a folder of its name holding a `SKILL.md` under `~/.claude/skills` or
`~/.config/opencode/skills` (up to three levels down) or under `~/.claude/plugins`, and an `mcp` provider is reported
available without a check, since the CLI cannot see the session's MCP servers. The verb takes the connectors from the
host's `ragnart.yaml` when one resolves and from this card, and needs no `ragnart.yaml`.

Any other key is refused, so a typo in a key is reported rather than ignored. The order of the entries is the order
`ragnart registries` prints them in. The card never names a registry that is not on it: a registry absent from the
card is never queried, even with `@all`, which means every registry on the card.

## Secret files and directories

- `~/.ragnart/` is `0700`, and so is every directory under it.
- Each secret file is `0600`, one line, and holds only the secret. The card and every secret file are refused when
  they are readable by their group or by others.
- `utils/rag_client_register.py --apply --secret-out <path>` writes a new secret with `O_EXCL` and mode `0600`. The
  the registry's store keeps only the SHA-256 digest; the plaintext exists in that one file and nowhere else.
- Nothing prints or logs a secret. The skill (`/ragnart`) calls the CLI, never reads a card or a secret file itself,
  so no secret enters a transcript.

## Using the card

- `ragnart registries`: for every card entry, the live status: URL, reachable or not, whether the secret is accepted
  (or refused with 401), whether the registry's own name matches the card's name, its pipeline and models, and its
  sources and notebooks. Read-only.
- `ragnart search @<name> "<query>"`: search one registry. `@` is required. Several registries may be named
  (`@aws @home`), and `@all` means every registry on the card. There is no default registry: a search without
  `@` is refused, and the CLI lists the registries the card holds. Each registry's verdict is printed on its own
  block; verdicts are never merged.

## Reserved registry names

The names `all`, `any`, `none`, `default` and `local` are reserved. The registry refuses them in its own
configuration, and the card refuses them as entry names. A registry name is lowercase letters, digits and hyphens,
starting with a letter or digit.

## Where a real card lives

A real card, with its registries' URLs and its secret files, lives only on the host that uses it, and in the private
instance repository `RAGNART-client-<name>`. It never lives in this public folder, and nothing in this folder holds a
real host, address, path or secret. `test_example_no_identifiers.py` checks that for every file under `example/`.
