---
title: "RAGNART — registry search and notebook workflows"
created_at: 2026-11-21--19-30
created_by: Claude Code (Claude Opus 5.5)
updated_by: Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-26 -- v0.4b renamed v0.4c (hubs inserted as v0.4b)); Claude Code (Claude Opus 5.5, 2026-11-27 -- v0.4b terminology: hub renamed registrar, hub registry renamed registry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b S1: configuration note for the commands, registrar naming); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 1: registry renamed store); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 2: registrar renamed registry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- §6 Searching registries; §7 command reference split into notebooks and registries; Not built moved to §8); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks, 2026-11-30 -- notebook commands as built on f1-notebooks: init owner rule, where's registry field, add admission, commit mismatch guard, ask reads the registry from where); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0 pilot hot fix: the file of `add --page-url` is admitted from outside the crawl roots); Claude Code (Claude Opus 5.5 orchestrating, implementation subagent, 2026-12-01 -- N0 hot fix 2: ask answers overviews from collateral; ragnart collateral show); Claude Code (Claude Opus 5.5 orchestrating, implementation subagent, 2026-12-01 -- N0 hot fix 3: collateral citations name the primary resources); Claude Code (Claude Opus 5.5 orchestrating, implementation subagent, 2026-12-01 -- N0 hot fix 4: several collateral files are shown together); Claude Code (Claude Opus 5.5, 2026-12-01 -- D65: role-based wording (index registry host, filesystem source, crawl run)); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- restructured into the registry search workflow and the notebook workflow, D66; renamed from RAGNART-workflow.md); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D67 collateral freshness as a cache; collateral confirm); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- the status line (D68); /ragnart grounding and /ragnart exit built, minimal); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- review fixes: open grounding with no good hits answers uncited); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- review fix: control characters stripped from status-line values)
updated_at: 2026-12-02--10-02
context: >
  Operator's request after v0.4a was finished (2026-11-21): a document of the lifecycle of a
  notebook (a ragnart project) — how it is created, how it is used from a Claude Code session,
  how research is done, how and when indexing happens — and a complete reference of the
  `ragnart` commands. It describes what is built (v0.4a, commits 7520fee and fd224c9) and marks
  each designed but unbuilt part "Not built (v0.4c)", with a pointer to
  `docs/RAGNART-design.md`. The design is the authority for intent; this document is the
  operator's guide to what works today. It now also covers v0.4b S3 search: searching the
  registries named with `@` (`ragnart search`, `ragnart registries`, `/ragnart search`), the client
  card, and the registry-side client registration. It is organised as two workflows, registry search and notebook, chosen by where the session is (`docs/RAGNART-design.md` D66).
---

# RAGNART — notebook workflow

**Status.** v0.4a is built: create, add, commit, ask, status. v0.4b S3 is built: search of the
registries named with `@` (§1), with the client card (§1.1). The RAGNART status line in Claude Code, the
minimal `/ragnart grounding` and `/ragnart exit`, and the SessionStart hook are built (§2.3.3, §2.3.4, `docs/RAGNART-design.md`
D68). Parts of the design that are not
built yet are marked **Not built (v0.4c)**. v0.4c starts after v0.4a has been used for real work,
and its kickoff confirms, changes or drops each of those parts (`docs/Implementation-plan.md`
§6 v0.4). Where this document and the design differ, the design states the intent and this
document states what runs today.

## 0. Two workflows, one tool

One `/ragnart` skill and one `ragnart` CLI serve two workflows. Which one a session is in
follows from where the session is: outside every notebook, or at or below a notebook folder.

| | Registry search workflow | Notebook workflow |
|---|---|---|
| Where | Outside every notebook | At or below a notebook folder |
| Entered | Explicitly, by the first `/ragnart search` | Implicitly, by starting in the folder (`docs/RAGNART-design.md` D64) |
| Left | `/ragnart exit`, back to plain Claude (**Yes**, outside every notebook) | Never within the session (`docs/RAGNART-design.md` D64); `exit` is refused with the reason |
| Scope | Per request, from the command: the registries named with `@` and scope terms | Fixed: the notebook, at its registry |
| Grounding | `strict` or `open`, set by `/ragnart grounding strict\|open` (**Yes**, for the session) | `strict` by default; overridable only by an explicit `/ragnart grounding open` (**Yes**), shown on the status line |
| Commands | `search`, `registry list`, `grounding`, `exit` (§1) | `ask`, `status`, page add; CLI `init`, `add`, `commit`, `collateral show`; `grounding` (§2) |

A plain follow-up question in the registry search workflow, with no `/ragnart search`, is
searched with the last request's registries and scope, under the session's grounding, until
`/ragnart exit`. **Not built (v0.4c):** today each `/ragnart search` stands alone. `/ragnart
search @<registry> …` run inside a notebook is a one-off: it answers from those registries, and
the session stays in the notebook workflow (§2.3.6).

`docs/RAGNART-design.md` D66 records this split.

## 1. Registry search workflow

A **registry** is one RAGNART deployment (for example `home` or `aws`): one index (Qdrant), its
search API and its store (the SQLite database), on the host it runs on. A search asks one or more
registries and shows each one's answer on its own; nothing is merged across registries
(`docs/RAGNART-design.md` §2.4.3, §8.8, D55, D56).

### 1.1 The client card

A host that searches registries keeps a **client card**, `~/.ragnart/client.yaml`:

```yaml
registries:
  home:
    url: http://registry.example.invalid:8100
    secret_file: ~/.ragnart/secrets/home
  aws:
    url: http://127.0.0.1:8100
    secret_file: ~/.ragnart/secrets/aws
```

- **Format.** One top-level key, `registries`. Each registry name maps to exactly two keys: `url`
  (an http or https URL with a host: the registry's search API, port 8100) and `secret_file`. Any
  other key is refused, so a typo is reported.
- **Permissions.** The card holds no secret. Keep it, and every secret file, owner-only: a card or
  secret file readable by its group or by others is refused. Each secret file holds one line, the
  shared secret for that registry, and sits under `~/.ragnart/secrets/` (directories `0700`, files
  `0600`).
- **Consent.** A registry that is not on the card is never queried, not even by `@all`. Listing a
  registry is the consent to query it (D55).
- **Order.** The card's order is the order of `ragnart registries` and of `@all`.
- **Names.** A registry name is lowercase letters, digits and hyphens, starting with a letter or
  digit. The names `all`, `any`, `none`, `default` and `local` are reserved and refused on the card
  and in a registry's configuration.
- **Who reads it.** Only the `ragnart` CLI reads the card and the secret files. The `/ragnart` skill
  never does, and no secret goes on a command line or into a transcript.
- **Path.** `RAGNART_CLIENT_CARD` names another card path; it exists for tests only. Without it, the
  card is `~/.ragnart/client.yaml`.

### 1.2 Entering, following up and leaving

`/ragnart search @<registry> … <question>` is how the registry search workflow is entered:
explicitly, by the first such command. A plain follow-up question, with no `/ragnart search`, is
searched with the last request's registries and scope, under the session's grounding, until the
workflow is left. **Not built (v0.4c):** this persistence; today each `/ragnart search` stands
alone.

`/ragnart exit` leaves the registry search workflow, back to plain Claude, and removes its state from the status line.
It is **built**, outside every notebook only: inside a notebook it is refused, with the reason (§0, §2.6).

**Retired and absent.** `/rag` is retired (v0.4b S3); `/ragnart search` replaces `/rag search`. OpenCode
has no RAG command for now.

### 1.3 Choosing registries

- **`@name` is required.** Each registry searched is named by an `@` word, as typed: `@aws`. The
  name must be on the card.
- **Several are allowed:** `@aws @home`. They are answered in the order named, each once.
- **`@all` is explicit.** It means every registry on the card, in card order. It is never implied.
- **No default.** A search with no `@` word is refused (exit 1), and the refusal lists the card's
  registries. An `@name` that is not on the card is refused the same way.
- **One failing registry does not stop the others.** An unreachable registry, a refused secret or
  an error gets its own block, and the other registries still answer (exit 3).

### 1.4 Scope terms

`--scope TERM` is repeatable. Its default is `all` when no `--scope` is given. The terms:

| Term | Selects |
|---|---|
| `all` | Every notebook and every `global` item (the default) |
| `name:<name>` | The notebook with that name, without regard to case |
| `source:<id>` | Every item of that source, with no project restriction; the id is case-insensitive. The ids are listed by `ragnart registries` |
| `tag:<key>=<value>` | Every notebook carrying that tag |
| `<source>:<path>` | The notebook at exactly that path, in that source. Only a source with project support takes a path term (the filesystem source, today) |
| `<source>:<path>/` | Every notebook at that path or below it, in that source |

Repeated terms are unioned. `source:` terms are ORed with each other and ANDed with the project
terms, so `source:claude-aws-mba name:CCC` is the items of project CCC that come from that source.
`all` with `source:` terms means every item of those sources. A term that selects nothing is refused
by the registry (HTTP 422), which shows as an `error` block, so a typo does not look like an empty
search.

Examples:

```bash
ragnart search @aws backups                                   # all (the default), one registry
ragnart search @home @aws --scope name:ACME-Q2 "snapshot retention"
ragnart search @aws --scope source:claude-aws-mba CCC backups
```

### 1.5 Grounding

Grounding in the registry search workflow defaults to `strict`: an answer rests only on the hits
a registry returns as evidence (`docs/RAGNART-design.md` §8.1). `/ragnart grounding strict|open`
sets `open`, under which the evidence is cited first and the model's own knowledge follows,
marked as uncited. **Built** for the session, in both workflows (§2.3.4). The old `/rag only` and `/rag on` corresponded to
`strict` and `open`, before `/rag` was retired.

### 1.6 Free text in Claude Code: `/ragnart search`

Write the registries as `@` tokens and the question in plain words:

```
/ragnart search @aws in my Claude sessions, what did we decide about CCC backups
```

- The `@` tokens are the registries, exactly as typed. The skill never adds a registry.
- The rest of the sentence is mapped to `ragnart search` flags and scope terms: `--scope`,
  `--top-k`, `--file-types`, `--rerank` or `--no-rerank`, `--max-hits-per-source`. "In my Claude
  sessions" becomes `--scope source:<id>`, where `<id>` is the source of that registry's
  `claude_code` connector, read from `ragnart registries --json`. That lookup is live, because
  `--names` gives no sources.
- The skill shows the exact command before it runs it, for example
  `ragnart search @aws --scope source:<id> "what did we decide about CCC backups"`, and runs it in
  text form.
- When a phrase maps to no scope term, or to more than one source, the skill asks. It never invents
  a scope term or a source id.
- The blocks are shown as the CLI printed them, in order, and are not merged.

### 1.7 Reading the answer

`ragnart search` prints one block per registry, in the order named. Each block starts with a status
line, `[ragnart · <registry> · scope <scope> · good_hits <n> · reranked yes|no]`. The scope is the
one the registry applied, from its echo; `good_hits` is the number of hits the registry counts as
good.

```
(format example, not a real answer)
[ragnart · aws · scope project ACME-Q2 · good_hits 1 · reranked yes]
  aws/Resource-2  rerank 1.42  evidence
      <source path of the hit>
      <first 160 characters of the passage>
```

- **Evidence.** The first `good_hits` hits are marked `evidence`; the rest are marked
  `not evidence`. Cite evidence as `[<registry>/<label>]`, or `[<registry>/<id>]` when a hit has no
  label. Each block's citations are that registry's own.
- **Rerank score.** The text shows `rerank <score>` when the reranker ran.
- **No good hits.** When `good_hits` is 0, or the reranker did not run, the block is its status
  line and `no good hits`, with no hits listed. `--json` still shows the hits.
- **Blocks that answered nothing.** `[ragnart · <registry> · unreachable (…)]`,
  `[ragnart · <registry> · 401 (secret refused)]` and `[ragnart · <registry> · error (…)]` contribute
  no evidence.
- **Exit codes.** `0`: every named registry answered (a "no good hits" block counts as answered).
  `3`: at least one did not answer (unreachable, secret refused, or an error). `1`: a refusal (no
  `@` word, an unknown registry, an empty query). `2`: a command-line usage error. `128`: the card is
  missing, unreadable, not private, or malformed; the message names the fix. A missing or unreadable
  secret file is not `128`: that registry shows an `error` block, and the exit is `3`.
- **`--json`.** Prints one object, `{"registries": [...]}`, with one entry per named registry, in
  order: `name`, `url`, `status` (`ok`, `unreachable`, `unauthorized` or `error`), `reason`, `echo`,
  `good_hits`, `reranked` and `results`, each hit with its fields and `evidence`. The skill uses this
  form for `/ragnart ask`.

### 1.8 Checking what you can reach

- `ragnart registries`: a live check of each registry on the card. It calls the registry's info and
  projects endpoints and shows whether the registry is reachable, whether the secret is accepted
  (or refused with 401), the name the registry reports (a warning when it differs from the card's
  name), its pipeline and models, its sources (id, connector, whether it holds projects) and its
  notebooks. It is read-only, and its exit codes are those of `ragnart search`.
- `ragnart registries --names`: offline. It reads only the card, makes no request and reads no
  secret. It prints the card's names, one per line, in card order.
- `/ragnart registry list`: runs `ragnart registries` and shows its output as it is.

### 1.9 Command reference: working with registries

These commands read the client card (§1.1) and call registries. They need no `ragnart.yaml`.

#### `ragnart search [options] [@registry|word …]`

The `@` words name the registries, and the other words are the query. Options may come before,
between or after the words.

| Option | Effect |
|---|---|
| `@<name>` | One registry on the card. Required; several are allowed. `@all` names every registry on the card |
| `--scope TERM` | A scope term (§1.4), repeatable. Default `all` |
| `--top-k N` | Hits per registry (default 5) |
| `--file-types TYPE` | Restrict to a file type; repeatable |
| `--rerank` | Ask for cross-encoder reranking; needed for `good_hits` |
| `--no-rerank` | Ask for no reranking; `good_hits` is then 0 |
| `--max-hits-per-source N` | Cap the hits from any one source (default: the registry's configured cap) |
| `--json` | Print one JSON object instead of the blocks (§1.7) |
| `--timeout-connect SECONDS` | Connect timeout per registry (default 3) |
| `--timeout SECONDS` | Read timeout per registry (default 30) |

Neither `--rerank` nor `--no-rerank` given leaves the choice to the registry's configured default.
Exit codes and the block format: §1.7.

```bash
ragnart search @aws --top-k 3 "snapshot retention"
```

#### `ragnart registries [--names | --json]`

| Option | Effect |
|---|---|
| (none) | The live check of each registry on the card (§1.8). Exit 0 when every registry answered, 3 when one did not |
| `--names` | Offline: the card's names, one per line, in card order. No request, no secret read |
| `--json` | One JSON object instead of the blocks. With `--names`, each name with its `url` |

#### The client card

The format, the permissions and the consent rule are in §1.1. A client host needs only the card and
its secret files; it needs no `ragnart.yaml` for `search` or `registries`.

#### `utils/rag_client_register.py` (on the registry's host)

Run on the registry's host, from the project root, with that registry's configuration (`--config`,
default `$RAGNART_CONFIG`). It registers a client and writes the client's shared secret, once, to a
file. The operator copies that file to the client host as the secret file the card names (for
example `~/.ragnart/secrets/aws`, mode `0600`). The registry keeps only the SHA-256 digest of the
secret. The secret is never printed or logged.

| Option | Effect |
|---|---|
| `--id ID` | The client's id, for example `aws-mba`. Case is kept, and comparisons ignore case. Required unless `--list` |
| `--dry-run` | The default. Checks the id and reports whether it is already registered. Writes nothing |
| `--apply` | Registers the client and writes the secret. Requires `--secret-out`. Takes the ingestion lock. Refuses an id already registered, and an existing secret file |
| `--secret-out PATH` | Where the plaintext secret is written: created with mode `0600`, never overwritten. Required with `--apply` |
| `--rotate-secret` | Replaces the secret of an existing client instead of registering one. The old secret stops working as soon as the new hash is stored, so copy the new file to the client host in the same operation |
| `--principal NAME` | Informational under shared-secret mode; stored as given. Registration only |
| `--list` | Read-only: each registered client's id and creation time |
| `--config PATH` | The registry's configuration. Default: `$RAGNART_CONFIG` |

```
python utils/rag_client_register.py --id aws-mba                          # dry run
python utils/rag_client_register.py --id aws-mba --apply --secret-out /path/to/secret-file
python utils/rag_client_register.py --rotate-secret --id aws-mba --apply --secret-out /path/to/new-secret-file
python utils/rag_client_register.py --list
```

#### `/ragnart search` and `/ragnart registry list` (the Claude Code skill)

| Command | Does | Built |
|---|---|---|
| `/ragnart search @<registry> … <question>` | Maps the free text to `ragnart search` and shows its blocks (§1.6) | Yes |
| `/ragnart registry list` | Runs `ragnart registries` and shows its output | Yes |
| `/ragnart grounding strict\|open` | Sets the grounding for the session, in both workflows (§1.5, §2.3.4) | Yes |
| `/ragnart exit` | Leaves the registry search workflow, outside every notebook; refused inside one (§1.2) | Yes (registry search workflow only) |

#### Who runs where

- **A client host** needs only `~/.ragnart/client.yaml` and its secret files. There `ragnart search`,
  `ragnart registries` and `/ragnart search` run, with no `ragnart.yaml`.
- **A notebook's host** (the notebook's index registry host) runs `ragnart init`, `add` and `commit`, and needs the instance's
  `ragnart.yaml`.
- **A registry's host** holds that registry's configuration (`ragnart.yaml`), its store and its
  queue database, and runs `utils/rag_client_register.py`. The registry's configuration lives only
  there.

## 2. Notebook workflow

A **notebook** is a ragnart project: a folder made by `ragnart init`, whose material is the files
in its `resources/` and `collateral/` folders. A question asked of a notebook is answered only
from that material, with citations, or ends in "no good hits" (`docs/RAGNART-design.md` §4.5,
§8.1).

### 2.1 The lifecycle at a glance

```
ragnart init <name>         create the folder, publish the record to the registry
      │
      ├── ragnart add <file>…          copy into resources/, label, record provenance, index
      ├── a file put in resources/ or collateral/ by hand ── ragnart commit
      ├── a page: WebFetch → saved file → ragnart add <file> --page-url … --fetched-at …
      │
      ├── /ragnart ask "<question>"    cited answer from the notebook, or "no good hits"
      ├── ragnart status               every file with its label and outcome
      │
      └── delete the folder            the next crawl run removes the notebook and its index entries
```

Where things live:

| Path in the notebook | Holds | Indexed |
|---|---|---|
| `resources/` | The material: copies made by `add`, files you place there | Yes, by `commit` |
| `collateral/` | Material derived from the resources (summaries, notes you write) | Yes, by `commit`, as `source_type = collateral` |
| `inbox/` | Working material | No. **Not built (v0.4c):** capture into the inbox, keep and drop |
| Any other file of the folder | Your working files | No |
| `.ragnart/project.toml` | `format`, `name`, `id`, `grounding`, `capture`, and any tags you add | No |
| `.ragnart/index.json` | Each file's label, key, content hash and last outcome | No |
| `.ragnart/provenance/<label>.json` | Where each copy came from, and when | No |
| `.ragnart/commit.lock` | The lock one commit holds while it runs | No |

`project.toml` is yours: RAGNART writes it once, at `init`, and never again. The rest of
`.ragnart/` belongs to RAGNART (`docs/RAGNART-design.md` §10.6 R11).

### 2.2 Creating a notebook

Every `ragnart` command except `ragnart where`, `ragnart search` and `ragnart registries` needs the
instance's configuration: set `RAGNART_CONFIG` to the path of its `ragnart.yaml`, or pass
`--config <path>`. There is no default path. The examples below assume that one of them is set.
`where`, `search` and `registries` need no `ragnart.yaml`; the last two read only the client card (§1.1).

```bash
cd ~/Notebooks                         # any writable folder
ragnart init ACME-Q2
```

`init` does, in order:

1. Checks the name: not empty, no `/`, no `:`, and no folder of that name in the working directory.
2. Checks the owner: a folder under a crawl root of `ragnart.yaml` takes the owner that the crawl root maps
   to; a folder outside every crawl root takes the one `users:` entry of `ragnart.yaml` (a stopgap until
   per-principal ownership). When there is not exactly one such entry, `init` refuses and says so.
   The notebook's index registry is the `registry.name` of `ragnart.yaml`, and it is recorded in
   `.ragnart/index.json`.
3. Publishes the notebook's record (id, name, path, owner) to its index registry. A name already used by
   another notebook, compared without regard to case, is refused and nothing is created.
4. Creates `ACME-Q2/` with `.ragnart/project.toml`, `.ragnart/index.json`,
   `.ragnart/provenance/`, `resources/`, `collateral/` and `inbox/`.

When the registry cannot be reached, `init` still creates the folder and says the record is not
published; the next `ragnart commit` publishes it. `init` indexes nothing.

The new `project.toml`:

```toml
format = 1
name = "ACME-Q2"
id = "2b0661eb-1a85-49f3-a8f9-872c9bc0ac24"
grounding = "strict"
capture = true
```

You may add tags (`customer = "ACME"`); a commit publishes them with the record. Do not edit
`id`.

**Not built (v0.4c):** creating a notebook from inside a Claude Code session, with the session
moved into the new folder; `ragnart init --from`. (`docs/RAGNART-design.md` §7.3.)

### 2.3 Using a notebook from Claude Code

#### 2.3.1 Starting a session

Start Claude Code with its working directory inside the notebook folder:

```bash
cd ~/Notebooks/ACME-Q2 && claude
```

The `/ragnart` skill finds the notebook from the working directory each time it runs
(`ragnart where`). Nothing is remembered between commands: the notebook is the one that holds the
shell's working directory.

The SessionStart hook (`skills/ragnart/hooks/session-start.sh`) runs when Claude Code starts, resumes, clears or
compacts in a notebook folder. It records the notebook for the session, in the session's state file that the status line
reads (§2.3.3), and it gives the model the notebook's name and grounding. Outside a notebook it does nothing. The record
follows the session, not the working directory, so a `cd` out of the folder keeps the badge.

**Not built (v0.4c):** a session's *current project*, set once and recorded by a reference to the
session in the notebook; `/ragnart open <name>`; resuming a session in a notebook folder with its
notebook's references restored. (`docs/RAGNART-design.md` §4.5, §7.3, §7.4.)

#### 2.3.2 Asking: `/ragnart ask`

```
/ragnart ask What does the Zorblax tidal calendar list?
/ragnart ask Give me a summary of the Zorblax notes
```

The skill first finds the notebook's registry, then always makes one strict search request at
the notebook's scope (`name:ACME-Q2`), through `ragnart search`:

- **Finding the registry**: the skill runs `ragnart where`. The third field of its line is the
  notebook's index registry, and the search goes to that registry.
- **The route**: the strict search alone answers a specific question. The skill also reads the
  notebook's collateral with `ragnart collateral show` (§2.6) when the search gave 0 good hits,
  or when the request asks for an overview or an enumeration: a summary, an overview, a recap, a
  list, "what is new", "what changed". A survey question scores below `min_relevance`
  even on the right passages, so the collateral, the notebook's consolidated summary, is what
  answers it (§2.4.4). With no collateral, the answer is search-only.
- **The status line** starts every answer and names the route. Search only:
  `[ragnart · aws · scope name:ACME-Q2 · good_hits 2 · reranked yes]`. With the collateral:
  `[ragnart · <registry> · scope name:ACME-Q2 · good_hits 0 · + Collateral-1 · committed · stale (2 resources changed since <time>: Resource-6, Resource-7) · 3 uncovered]`.
  It names every collateral item read: `+ Collateral-1, Collateral-2 · committed · fresh · all resources covered`
  when the items share their state. When the items differ, each label carries its own committed state and
  staleness, and the coverage is named once for the group:
  `+ Collateral-1 · committed · fresh, Collateral-2 · committed · stale (2 resources changed since <time>: Resource-24, Resource-25) · 3 uncovered`.
  The collateral part is copied from the status lines of `ragnart collateral show`; the skill does
  not decide it. When an item is stale, the answer says so first and names its changed resources, and
  the resources no item cites are covered from their own text (§2.4.4).
- **Follow-ups**: a follow-up question ("and for the tides?") is rewritten into a standalone query
  from the conversation, and the query sent is shown under the status line, as
  `query: "summary of the Zorblax notes on the tides"`.
- **The answer** uses only the hits the registry marks as evidence (the first `good_hits`) and
  the `collateral show` output, citing each statement as `[<registry>/<label>]`: the hit's
  label, `Collateral-<n>` for the text of the collateral section it came from, `Resource-<n>` for
  a resource no collateral item cites yet. A statement from a collateral entry that names its resource labels itself
  cites them too, as `[<registry>/Collateral-<n> → Resource-<m>]` (several labels separated by
  commas); only the labels written in that same entry are used, never inferred ones or ones from
  another entry, and an entry with no label is cited as `[<registry>/Collateral-<n>]`. Every label
  an entry names applies to each statement drawn from it: the entry is the unit of attribution. It gives
  the URLs the cited text carries, and ends with the list of sources: the
  collateral's line with its path, and one line per resource cited through the collateral,
  `[<registry>/Resource-<m>] — <URL>`, with the URL as the collateral entry writes it, or the
  label alone when the entry gives none; a resource cited through several entries of one answer
  has one line, with the URL of any cited entry that writes it; a URL is never built. Questions that go beyond the sources are
  answered only from what the sources say, and what they do not cover is stated plainly.
- when `good_hits` is 0 (or the reranker did not run) and there is no collateral, it answers with
  the status line and only:

  ```
  No good hits in this scope. You may widen it: /ragnart ask <question> --scope <term>, or /ragnart search @<registry> <question> --scope <term>.
  ```

  When `good_hits` is 0 and the collateral says nothing on the topic, the answer is that the
  question is not in this notebook, with nothing made up. Under `open`, the answer says so and gives the
  model's own knowledge alone, under `Own knowledge (uncited)`.

`/ragnart ask` searches only the notebook's registry. With `--ext`, it searches every registry on the
client card (`@all`), one block per registry. To search other registries by name, use `/ragnart search`
(§1.6).

The verdict comes from the registry, not from the model: a hit is good when its rerank score is at or
above `min_relevance` (`docs/RAGNART-design.md` §9.4). A specific question whose answer is in the
notebook may still end in "no good hits" if it is phrased far from the text; rephrase it, or widen
the scope.

#### 2.3.3 Indicators

| Indicator | Where | Built |
|---|---|---|
| Status line at the head of every `/ragnart ask` answer, naming the route (search only, or `+ Collateral-<n>` with its state) | The answer | Yes |
| `registry/label` on every citation | The answer | Yes |
| `ragnart status` listing: label, outcome, path, reason | The shell | Yes |
| Status line in the Claude Code interface: notebook or registry search, registry, grounding, workflow stage, resources, collateral, uncommitted changes | The status line, rendered by `skills/ragnart/statusline/ragnart-statusline.sh` and installed by the operator (`docs/RAGNART-statusline-install.md`) | Yes (`docs/RAGNART-design.md` §7.4, D68) |
| Uncommitted changes counted at each status-line refresh | The status line | Yes |

The badge is a few lines, shown while the session is in a notebook or in the registry search workflow. The notebook's
lines are below; the names are placeholders (the notebook `ACME-Q2`, the registry `<registry>`), and each line is copied
from the renderer's plain output. The `✓` and `▶` marks are the stage marks: `✓` for a stage passed, `▶` for the stage
in progress. The renderer prints the registry and scope names that the session's state and index hold, as they are, except that it strips control characters (bytes 0x00–0x1F and 0x7F) from everything it displays: each becomes a space.

Notebook, while an answer is being made (the stages of `ask`):

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: strict (sources only)
  Workflow     init ✓ · add ✓ · commit ✓ · ask ▶ [query ✓ → search ▶ → collateral → answer]
  Resources:   23  --  indexed: 23 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0
  Collateral:   1  --  Collateral-1: committed · fresh
```

Notebook, when idle, after an answer (`ask ✓`, the good hits and the route of the answer):

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: strict (sources only)
  Workflow     init ✓ · add ✓ · commit ✓ · ask ✓ · good_hits 2 · via Collateral-1
  Resources:   23  --  indexed: 23 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0
  Collateral:   1  --  Collateral-1: committed · fresh
```

Notebook, with a one-off search of a registry (`/ragnart search @<registry> …` run inside the notebook), and then idle:

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: strict (sources only)
  Workflow     init ✓ · add ✓ · commit ✓ · search @<registry> ▶ (one-off) [query ✓ → @<registry> ▶ → answer]
```

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: strict (sources only)
  Workflow     init ✓ · add ✓ · commit ✓ · last: search @<registry> · good_hits 2
```

Notebook, with the grounding set to `open` (`/ragnart grounding open`); the clause is in the warning colour:

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: OPEN (sources + own knowledge, uncited marked)
```

Notebook, with a stale collateral item (two resources changed after its last validation, `ragnart collateral show` says
the same):

```
  Collateral:   1  --  Collateral-1: committed · stale (2 changed since 11:00Z)
```

Registry search workflow, while a search runs, then idle (its first line is the same, with the registry names and the scope
the registry echoes):

```
RAGNART · Registry search · @<registry-a> @<registry-b> · searching: all · answers: strict (sources only)
  Search       ▶ [query ✓ → @<registry-a> ✓ good_hits 3 → @<registry-b> ▶ → answer]
```

```
RAGNART · Registry search · @<registry-a> @<registry-b> · searching: all · answers: strict (sources only)
  Last: @<registry-a> good_hits 3 · @<registry-b> no good hits · follow-ups searched here until /ragnart exit
```

Inbox and References lines are not built (v0.4c).

#### 2.3.4 Scope and grounding

**Scope** is what is searched. **Grounding** is whether the answer may go beyond the evidence
(`docs/RAGNART-design.md` §8.1).

Scope terms the search API accepts today; repeated terms are unioned. The full grammar, with
`source:<id>` and how terms combine, is in §1.4.

| Term | Selects |
|---|---|
| `name:<name>` | One notebook, by name, without regard to case |
| `source:<id>` | Every item of that source, with no project restriction |
| `<source>:<path>` | The ragnart project at exactly that path on that filesystem source |
| `<source>:<path>/` | Every ragnart project at or below that path on that filesystem source |
| `tag:<key>=<value>` | Every ragnart project carrying that tag |
| `all` | Everything: every notebook and every `global` item (every filesystem and session source) |

Grounding is `strict` in `/ragnart ask` unless the operator sets `open`: answers come only from the returned
passages and the notebook's collateral as `ragnart collateral show` prints it, and a statement without a citation
is a fault.

Grounding may be changed to `open` only by an explicit operator act, never by the agent, and the change is shown on the
status line (`answers: OPEN …`, §2.3.3). Under `open`, an answer gives the evidence first, cited, and then the model's
own knowledge, marked uncited. With no good hits, the stop above applies under `strict`. Under `open`, the answer says there is no evidence at this scope and gives the model's own knowledge alone, under `Own knowledge (uncited)`.

The setting lasts for the session, with one reset. In a notebook, a resume, a compaction or `/clear` brings back the
project's grounding (`grounding` in `project.toml`, `strict` by default), because the SessionStart hook re-enters the
notebook with it. Outside a notebook the hook does nothing, so `/ragnart grounding` holds until `/ragnart exit`
(`docs/RAGNART-design.md` §8.4).

Toggles:

| Toggle | Built |
|---|---|
| One question at another scope: `/ragnart ask --scope all <question>` (the term is sent as given) | Yes |
| `/ragnart scope project \| <selection> \| all \| web \| none` for the rest of the conversation | **Not built (v0.4c)** |
| `/ragnart grounding strict \| open`, for the session, in both workflows; shown on the status line | Yes |
| `/ragnart source <source id>`: the source that completes a bare path | **Not built (v0.4c)** |
| `web` as a scope: the skill searches the web through the harness's tools | **Not built (v0.4c)** |
| Defaults at three levels (`ragnart.yaml`, `project.toml`, the session) | **Not built (v0.4c)**: the skill uses the notebook's scope, and `strict` unless the operator sets `open` |

The agent never widens or narrows the scope, or opens the grounding, on its own initiative
(`docs/RAGNART-design.md` §8.4).

#### 2.3.5 Search modes

| Mode | Searches | Answers |
|---|---|---|
| `/ragnart ask <question>` | The notebook (`name:<notebook>`), at its registry, or `--scope <term>`; for overviews and when nothing passes, also the notebook's collateral | Strict, cited, or "no good hits" |
| `/ragnart search @<registry> … <question>` | The registries named with `@`, at `all` unless `--scope` is given | One block per registry, each with its own verdict (§1) |
| `ragnart search --json`, or `GET /v1/search` on a registry (port 8100, Bearer secret) | Any scope above | JSON: per registry, `status`, `echo` (the scope applied), `good_hits`, `reranked`, and `results`, each hit with `id`, `label`, `rerank_score` (when reranked), `source_path`, `content` and `evidence` |
| `/rag search <query>` | — | **Retired** (v0.4b S3). `/ragnart search` replaces it (§1) |

#### 2.3.6 Crossing into registry search

`/ragnart search @<registry> … <question>` run inside a notebook is a one-off: it answers from
those registries, as §1 describes, and the session stays in the notebook workflow. It does not
enter the registry search workflow, and does not change the notebook's scope or grounding.

### 2.4 Doing research

#### 2.4.1 Adding a file or a folder

```bash
ragnart add ~/papers/attention.pdf ~/notes/meeting-2026-11-20.md
ragnart add ~/projects/ACME/specs/            # a folder: its files, with their layout
```

Each file is **copied** into `resources/`; the original is only read. The original stays in the
global index as it was: the notebook's copy is a second, point-in-time item
(`docs/RAGNART-design.md` §14 D28). Each copy gets a label (`Resource-<n>`) and a provenance
entry that records its origin: the item it was copied from (source and key) when the original is
indexed, otherwise its path. Then `add` commits and waits.

An existing file is never overwritten: the same bytes report `already present`, different bytes
are refused and the conflict is named.

#### 2.4.2 Adding a web page

A page enters a notebook as the harness's fetch tool returned it; the CLI never fetches a URL.
Ask the agent to add the page. The skill:

1. fetches it with WebFetch;
2. saves WebFetch's output, as it is, to a temporary `.md` file;
3. runs `ragnart add <file> --page-url <url> --fetched-at <time>`.

The page's provenance records its URL and fetch time. From a shell, without an agent, the same
works with a file you saved yourself.

**Not built (v0.4c):** automatic capture of every page the agent fetches into `inbox/` (the
capture hook, `capture = true`), with keep, drop and a 30-day expiry; `ragnart capture <url>`.
(`docs/RAGNART-design.md` §7.3, §7.5.)

#### 2.4.3 Web search

Web searches are made by the agent with the harness's own tools, as in any session. Their results
are not stored; a page worth keeping is added as in §2.4.2.

**Not built (v0.4c):** `web` as a scope of `/ragnart` (`docs/RAGNART-design.md` §8.1).

#### 2.4.4 Creating collateral

Collateral is material derived from the notebook's resources: a summary, a commented index, a
briefing. Ask the agent to write it from `/ragnart ask` answers into `collateral/`, as a Markdown
file, then run `ragnart commit`. It is indexed with `source_type = collateral` and a
`Collateral-<n>` label, so later answers can cite it.

The collateral is what `/ragnart ask` reads for overview and enumeration questions (§2.3.2), through
`ragnart collateral show` (§2.6), which shows every collateral file of the notebook together. Write
it citing each resource by its label (`Resource-<n>`). A resource cited in one collateral file is
covered, so a second file (a briefing beside the summary) need not repeat the first file's
citations. Each file is `uncommitted` when its hash differs from the one in the index, or its
outcome is not `indexed`. Run `ragnart commit` after each edit, and extend the collateral when new
resources arrive.

##### Fresh and stale collateral

Each collateral item has two signals, reported separately and never merged into one.

- **Fresh or stale** is the item's own state. The notebook records when its resources last changed:
  a resource added, a resource's content changed, or a resource removed. Each collateral item records
  when it was last validated. An item is **fresh** when it was validated after the last change to the
  resources, and **stale** when a resource has changed since then. Stale does not mean wrong: it means
  the item is no longer guaranteed to match the resources. The status line names the resources changed
  since the item was validated, a removed one as `Resource-<n> (removed)`, up to three of them and `+k`
  for the rest.
- **Uncovered** is the second signal: the resources that no collateral item shown cites by its label
  (a label counts when it occurs as a whole word). It is shared by the items shown together, and it does
  not decide freshness. The status line says `N uncovered`, or `all resources covered`, and the
  `## Not yet in the collateral (N resources)` block lists those resources.

An item is validated by a `ragnart commit` that changes its file and the registry indexes it, or by
`ragnart collateral confirm` (§2.6). A commit that leaves the file unchanged does not validate it.
Any resource added, changed or removed makes every collateral item in the notebook stale, whichever
resources that item cites: citing a resource gives no protection against changes to the others. The
check is by time, not by content, so a change the collateral does not need to reflect still makes the
item stale until it is confirmed.

**Unattended refresh.** After a pull that changes the resources, a scheduled task or an operator's
request runs this from the notebook folder:

1. After `ragnart commit` has changed the resources, run `ragnart collateral show`.
2. For each item whose status line says `stale`, read only the resources named in that item's stale clause.
3. For that item: if any named resource belongs in the collateral's scope, regenerate the collateral file
   and run `ragnart commit`, which validates it again; if none does, run `ragnart collateral confirm <label>`,
   which resets only that item, and only when its file is committed and unchanged.
4. Items whose status line says `fresh` are left alone: no re-read, no confirm.

The skill follows this procedure (`skills/ragnart/SKILL.md`, "refresh"); this section is its canonical
statement.

**Not built (v0.4c):** the skill's own collateral action; `sources:` in the front matter, with
stale collateral reported when its sources change (N17); adding collateral back as a resource
(`ragnart add collateral/<file>`). (`docs/RAGNART-design.md` §7.3.)

#### 2.4.5 Referring to other notebooks, sessions and files

| Need | Today | Built |
|---|---|---|
| Use another file | Copy it in with `ragnart add` | Yes |
| Ask across two notebooks | One question: `/ragnart ask --scope name:<other> <question>`; through the API, repeat `scope=` for each | Yes |
| Ask across everything | `/ragnart ask --scope all <question>` | Yes |
| Include another notebook in this one, by reference | — | **Not built (v0.4c)**: `ragnart add <notebook name>`, a `Reference-<n>` |
| Include a Claude Code session, by reference | — | **Not built (v0.4c)**: `ragnart add session:current`, a session id |

A reference is not a copy: it names its target, which stays where it is (`docs/RAGNART-design.md`
§4.5).

### 2.5 Indexing

Indexing of a notebook happens only when you ask for it.

| Trigger | What happens |
|---|---|
| `ragnart add <path>` | Copies, then commits the notebook |
| `ragnart add --no-commit <path>` | Copies and labels only. The files wait for the next commit |
| `ragnart commit` | Compares `resources/` and `collateral/` with `.ragnart/index.json` and the registry's listing; submits new and changed files; removes from the index the files that are gone; waits for each outcome |
| The scheduled crawl run (on the instance's timer) | Never enters a notebook folder and never changes a notebook's index entries. It publishes each notebook's record, and removes a notebook whose folder is gone |
| The intake worker (every minute) | Applies submitted requests on the registry. A commit waits on it, so a file is indexed about a minute after it is submitted |

What a commit does with each file:

| Case | Action |
|---|---|
| New file (no index entry) | Labelled (`Resource-<n>` or `Collateral-<n>`) and submitted |
| Changed content | Submitted again under the same label |
| Unchanged and indexed | Nothing |
| Refused before, unchanged | Not submitted again until it changes |
| Gone from the folder | Its index entry is deleted at once (no grace period); its label is never reused |
| Changed while it was being read | Skipped; the next commit takes it |

Each file ends with one outcome:

| Outcome | Meaning | Exit code |
|---|---|---|
| `indexed` | In the index, with its chunks | 0 |
| `refused` | An admission rule rejected it (for example, a binary file); the reason is shown | 1 |
| `failed` | Parsing or embedding failed | 1 |
| `pending` | The wait ended before the registry finished; it continues in the background | 0 |

Exclusion rules (`.ragignore`) do not apply inside a notebook: a file you put in `resources/` is
material, whatever its name. Admission rules (size, type, binary content) still apply.

Labels are permanent: a file keeps its label while it stays at its path; a renamed file is a new
file with a new label; numbers are never reused, and gaps are normal
(`docs/RAGNART-design.md` §14 D47).

**Not built (v0.4c):** commits that coalesce (ten quick adds cost at most two commits); a priority
lane for interactive submissions; uncommitted changes shown by the status line.

#### Removing, renaming and moving

| Action | Today |
|---|---|
| Remove a file | Delete it from `resources/` or `collateral/`, then `ragnart commit` |
| Remove a notebook | Delete its folder. The next crawl run removes its record and deletes its index entries |
| Rename or move a notebook on the same host | The next crawl run finds it at the new path by its `id` and updates its record. The index entries keep their keys; their stored locations are not rewritten (**Not built (v0.4c)**) |
| Copy a notebook folder | The copy is refused with an ERROR in the crawl run's log and is not indexed; the original keeps its id |
| `ragnart mv`, `ragnart repair` | **Not built (v0.4c)** |

### 2.6 Command reference: notebooks

The commands that create, read and index a notebook. They need the instance's configuration
(`RAGNART_CONFIG` or `--config`), except `ragnart where`, `ragnart collateral show` and `ragnart collateral confirm`. They run on the notebook's index registry host.

`ragnart` (the CLI):

| Command | Does | Writes |
|---|---|---|
| `ragnart init <name>` | Creates a notebook in the working directory and publishes it | Yes |
| `ragnart add <path>…` | Copies files or folders into `resources/`, then commits | Yes |
| `ragnart commit` | Indexes the notebook's current files | Yes |
| `ragnart where` | Names the notebook the working directory is in, its folder and its index registry | No |
| `ragnart collateral show [<label-or-path>]` | Prints the collateral items (all, or the one named): each item's committed state and its fresh or stale state, and the count of resources none of them cites | No |
| `ragnart collateral confirm <label-or-path>` | Resets one committed collateral item to fresh after its resources changed, and names those resources | Yes (`index.json`) |
| `ragnart status` | Inside a notebook: its files. Elsewhere: queue and index counts | No |
| `ragnart ls-files` | Inside a notebook: its files. Elsewhere: indexed filesystem files | No |
| `ragnart check-ignore <path>…` | Which `.ragignore` rule excludes each path | No |

Exit codes: 0 success; 1 a file was refused or failed, or the command was refused (the reason is
printed); 75 another commit of the same notebook holds its lock (the holder is printed);
128 a fatal error: an unreadable configuration, a path outside every configured root, a database
that cannot be opened.

#### `ragnart init <name>`

```
$ ragnart init ACME-Q2
notebook ACME-Q2 created at <notebook folder>/ACME-Q2 and published to the registry
```

`init` works at any path the client can write to. Refused: a name with `/` or `:`; an existing folder;
an owner that cannot be decided (a folder outside every crawl root, when `ragnart.yaml` does not list
exactly one user); a registry that has no `registry.name`; a name another notebook holds.

#### `ragnart add [--no-commit] [--page-url URL --fetched-at TIME] <path>…`

```
$ ragnart add ~/docs/RAG-troubleshoot.md
Resource-1  indexed  resources/RAG-troubleshoot.md
commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0

$ ragnart add /tmp/zorblax.md --page-url https://example.org/zorblax --fetched-at 2026-11-21T15:20:00+00:00
Resource-2  indexed  resources/zorblax.md
```

| Option | Effect |
|---|---|
| `--no-commit` | Copy and label only; run `ragnart commit` later |
| `--page-url URL` | The file is a saved web page from URL (one file only) |
| `--fetched-at TIME` | When the page was fetched, ISO-8601 with a UTC offset |

A path inside the notebook itself is refused. The file of an `add --page-url` is a saved page, which belongs to no
registry: it is admitted from anywhere, a temporary file included, except under a denied real path of the filesystem
source. Any other file that the notebook's index registry does not admit
is refused, and nothing is copied: it can be added only by reference (a file of another registry enters
only by reference, N5). The other files of the same `add` go on. `add` also refuses a notebook whose index
belongs to another registry than the host's `registry.name`.

#### `ragnart commit`

```
$ ragnart commit
Resource-3  indexed  resources/~$hand-placed.md
Resource-4  refused  resources/refuse-nul.md  [binary: NUL byte in first 8KB]
-  removed  resources/old-draft.md
commit ACME-Q2: indexed 1, refused 1, failed 0, pending 0, unchanged 2, deleted 1
```

Refused: run from a host that is not the notebook's ingestion host (the host whose `ragnart.yaml` holds the
secret of the filesystem source); a notebook whose index belongs to another registry than the host's
`registry.name` (a refusal that changes nothing); the notebook's name taken by another notebook. The
deletion phase is skipped, and the reason printed, when the
folder's `project.toml` no longer carries this notebook's id or a managed folder cannot be read.

#### `ragnart where`

```
$ ragnart where
ACME-Q2	<notebook folder>/ACME-Q2	<registry>
```

It prints three tab-separated fields: the notebook's name, its folder, and its index registry. Exit 1
outside a notebook.

#### `ragnart collateral show [<label-or-path>]`

Fresh, with every resource cited:

```
$ ragnart collateral show
[ragnart · <registry> · ACME-Q2 · summary from Collateral-1 · committed · fresh · all resources covered]

ACME-Q2 summary. [Resource-1] [Resource-2] [Resource-3] [Resource-4] [Resource-5].
```

Stale, with the changed resources named, the first three and `+k` for the rest, and the uncovered block:

```
$ ragnart collateral show
[ragnart · <registry> · ACME-Q2 · summary from Collateral-1 · committed · stale (4 resources changed since 2026-12-01 23:55Z: Resource-6, Resource-7, Resource-8 +1) · 4 uncovered]

ACME-Q2 summary. [Resource-1] [Resource-2] [Resource-3] [Resource-4] [Resource-5].

## Not yet in the collateral (4 resources)

### Resource-6 — resources/r6.md

<the text of resources/r6.md>

### Resource-7 — resources/r7.md

<the text of resources/r7.md>

…
```

A resource removed since the item was validated is named `(removed)`, and it is no longer in the notebook's
files, so no block lists it:

```
$ ragnart collateral show
[ragnart · <registry> · ACME-Q2 · summary from Collateral-1 · committed · stale (2 resources changed since 2026-12-01 23:55Z: Resource-1 (removed), Resource-4) · 1 uncovered]

Alpha [Resource-1]. Beta [Resource-2]. Gamma [Resource-3].

## Not yet in the collateral (1 resources)

### Resource-4 — resources/d.md

<the text of resources/d.md>
```

With two collateral files, each item shows its own freshness, and the coverage is one count for both:

```
$ ragnart collateral show
[ragnart · <registry> · ACME-Q2 · summary from Collateral-1 · committed · stale (2 resources changed since 2026-12-01 23:55Z: Resource-10, Resource-11) · 5 uncovered]

ACME-Q2 summary. [Resource-1] [Resource-2] [Resource-3] [Resource-4] [Resource-5].

[ragnart · <registry> · ACME-Q2 · summary from Collateral-2 · committed · fresh · 5 uncovered]

ACME-Q2 briefing. [Resource-10].

## Not yet in the collateral (5 resources)

### Resource-6 — resources/r6.md

<the text of resources/r6.md>

…

### Resource-11 — resources/r11.md

<the text of resources/r11.md>
```

It reads the notebook the working directory is in, and nothing else: it needs no configuration.
The collateral items are the index items under `collateral/`. With no argument, every collateral
item is shown, in label order. The argument is a collateral label (`Collateral-1`) or a path
relative to the notebook (`collateral/summary.md`), and shows that item alone.

The output gives each item shown as a section: its status line, then its full text. The status
line is the only boundary between sections; a `---` line is part of a collateral's own text. After the last section, when the
items shown leave some resources uncovered, one block headed `## Not yet in the collateral (N resources)` gives each
resource cited by none of the items shown, in label order, as a line with its label, its path
and, for a saved web page, the page URL from its provenance, followed by its text. A resource
that is not UTF-8 text gets a note in place of its text. With a single item, the output is one
status line, its text and that block.

| Status field | Meaning |
|---|---|
| `committed` | The item's file hash equals the index's `content_hash` and its outcome is `indexed` |
| `uncommitted` | The item's file changed since the commit, or its outcome is not `indexed` |
| `fresh` | The item was validated after the last change to the notebook's resources (§2.4.4) |
| `stale (N resources changed since <time>: <labels>)` | N resources were added, changed or removed after the item was validated. The first three are named, a removed one as `(removed)`, and `+k` counts the rest. `<time>` is the item's validation time, UTC to the minute |
| `all resources covered`, or `N uncovered` | The coverage: the resources none of the items shown cites by its label |

The committed state and the freshness are each item's own. The coverage is shared: every status
line carries the same N, counted over all the items shown, so with a label or path argument it is
counted over that item alone. The "Not yet in the collateral" block is present when N is not 0.

Exit 1 outside a notebook, with no collateral, and for a label or path that is not a collateral
item. `collateral show` exits 0 otherwise.

#### `ragnart collateral confirm <label-or-path>`

Confirms one collateral item fresh after its resources changed, for the case where the item still holds
for them: the item's validation time is reset to now, and the one line printed names the resources that
had changed since the item was validated. It takes the notebook's commit lock, like `commit`, and it refuses unless the
item is committed with its current content, so a file edited since its commit must be committed first.
It needs no configuration and no registry; it reads and writes the notebook's `index.json` only.

Fresh against changed resources, the full list printed, nothing elided:

```
$ ragnart collateral confirm Collateral-1
confirmed Collateral-1 fresh against 4 changed resources: Resource-6, Resource-7, Resource-8, Resource-9
```

Fresh with nothing changed since the item was validated:

```
$ ragnart collateral confirm Collateral-1
confirmed Collateral-1 fresh: no resources changed since 2026-12-01 23:55Z
```

Refused, because the file was edited after its commit:

```
$ ragnart collateral confirm Collateral-2
ragnart: refused: Collateral-2 (collateral/briefing.md) is not committed with this content; commit it instead
```

Refused, for a label that is not a collateral item of the notebook:

```
$ ragnart collateral confirm Collateral-9
ragnart: refused: 'Collateral-9' is not a collateral item of this notebook (its collateral: Collateral-1, Collateral-2)
```

Refused, outside a notebook:

```
$ ragnart collateral confirm Collateral-1
ragnart: refused: not inside a ragnart project: run this in a notebook folder, or `ragnart init <name>` makes one
```

Another commit or confirm holds the notebook's lock (exit 75), named as `commit` names it:

```
$ ragnart collateral confirm Collateral-1
ragnart: another writer holds the ingestion lock (<notebook folder>/.ragnart/commit.lock): pid <pid> on <host>, <command>, since <time>
```

Exit codes for `confirm`: 0 success; 1 refused (the file is not committed with its current content, the
label or path is not a collateral item, there is no collateral, or the command is outside a notebook); 75
another commit or confirm holds the notebook's lock (the holder is printed).

#### `ragnart status` and `ragnart ls-files`

Inside a notebook, with no option:

```
$ ragnart status
ragnart project ACME-Q2 at <notebook folder>/ACME-Q2
Resource-1  indexed  resources/RAG-troubleshoot.md
Resource-2  indexed  resources/zorblax.md
Resource-4  refused  resources/refuse-nul.md  [binary: NUL byte in first 8KB]
-  not indexed (not committed)  resources/new-notes.md
```

`ls-files` prints the same lines without the header. With an option (`status --user`,
`status --ignored`, `ls-files --ignored | --others | --stage`, or paths), both show the filesystem
corpus views, as outside a notebook.

#### `ragnart check-ignore [-v] [-n] <path>…`

Without `-v`, prints each excluded path. With `-v`, prints `<rule file>:<line>:<pattern>`, a tab
and the path, for each path a rule matches; with `-v -n`, also `::`, a tab and the path for each
path no rule matches. Explains the filesystem crawl's exclusions. It does not apply inside a notebook, where
exclusion rules are not used.

#### `/ragnart` in a notebook (the Claude Code skill)

Source: `skills/ragnart/SKILL.md` in the repository, installed as a symlink at
`~/.claude/skills/ragnart`.

| Command | Does | Built |
|---|---|---|
| `/ragnart ask <question>` | Strict, cited answer from the notebook's registry and, for overviews, its collateral, or "no good hits" (§2.3.2) | Yes |
| `/ragnart ask --scope <term> <question>` | The same, at another scope, for one question | Yes |
| `/ragnart status` | Runs `ragnart status` | Yes |
| Adding a page on request | WebFetch, save, `ragnart add --page-url` | Yes |
| `/ragnart grounding strict \| open` | Sets the session's grounding, shown on the status line (§2.3.4) | Yes |
| `/ragnart exit` | Refused inside a notebook, with the reason: a notebook is left only by ending the session (D64) | Yes |
| `/ragnart scope …`, `/ragnart source …` | Session toggles | **Not built (v0.4c)** |
| `/ragnart open <name>` | Open a notebook from inside a session | **Not built (v0.4c)** |
| Keep, drop, note, expect, the collateral action | The action vocabulary | **Not built (v0.4c)** |
| OpenCode | The same skill in OpenCode | **Not built (v0.4c)** |

#### Not built (v0.4c)

`init --from`, `rm`, `mv`, `repair`, `diff`, `fsck`, `gc`, `capture`, `drop`, `note`, `expect`,
`calibrate`, `grant`, `revoke`, `transfer`, and `ls` with type and time filters
(`docs/RAGNART-design.md` §1.2, §7.3).

## 3. Not built, in one place

| Part | Design |
|---|---|
| The registry search workflow's follow-up persistence (searching with the last request's registries and scope until `/ragnart exit`) | `docs/RAGNART-design.md` §8.2, §8.4, D66 |
| A session's current project, recorded by a reference to the session; `/ragnart open`; creating a notebook from a session and moving the session into it | `docs/RAGNART-design.md` §4.5, §7.3, §7.4 |
| Inbox and References lines of the status line (`Inbox-<n>`, `Reference-<n>`) | `docs/RAGNART-design.md` §7.4 (v0.4c) |
| Scope toggles (`/ragnart scope`); `/ragnart source`; `web` as a scope; the default source; defaults at three levels | `docs/RAGNART-design.md` §8.2, §8.4 |
| References to notebooks and sessions (`Reference-<n>`) | `docs/RAGNART-design.md` §4.5 |
| Capture into `inbox/`, keep, drop, note, expiry (`Inbox-<n>`) | `docs/RAGNART-design.md` §7.3, §7.5 |
| The collateral action; stale collateral from `sources:` in its front matter (N17) | `docs/RAGNART-design.md` §7.3 |
| Marker guards (tombstone a notebook whose marker disappears), `mv`, `repair`, rewritten locations | `docs/RAGNART-design.md` §4.5 |
| Coalescing commits; a priority lane for interactive submissions | `docs/RAGNART-design.md` §7.3, §10.6 |
| OpenCode support | `docs/Implementation-plan.md` §6 v0.4c |
| Calibration of `min_relevance` with a labelled set | `docs/RAGNART-design.md` §9.3, §9.4 |
