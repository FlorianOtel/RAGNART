---
title: "RAGNART — registry search and notebook workflows"
created_at: 2026-11-21--19-30
created_by: Claude Code (Claude Opus 5.5)
updated_by: Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-26 -- v0.4b renamed v0.4c (hubs inserted as v0.4b)); Claude Code (Claude Opus 5.5, 2026-11-27 -- v0.4b terminology: hub renamed registrar, hub registry renamed registry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b S1: configuration note for the commands, registrar naming); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 1: registry renamed store); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 2: registrar renamed registry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- §6 Searching registries; §7 command reference split into notebooks and registries; Not built moved to §8); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks, 2026-11-30 -- notebook commands as built on f1-notebooks: init owner rule, where's registry field, add admission, commit mismatch guard, ask reads the registry from where); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0 pilot hot fix: the file of `add --page-url` is admitted from outside the crawl roots); Claude Code (Claude Opus 5.5 orchestrating, implementation subagent, 2026-12-01 -- N0 hot fix 2: ask answers overviews from collateral; ragnart collateral show); Claude Code (Claude Opus 5.5 orchestrating, implementation subagent, 2026-12-01 -- N0 hot fix 3: collateral citations name the primary resources); Claude Code (Claude Opus 5.5 orchestrating, implementation subagent, 2026-12-01 -- N0 hot fix 4: several collateral files are shown together); Claude Code (Claude Opus 5.5, 2026-12-01 -- D65: role-based wording (index registry host, filesystem source, crawl run)); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- restructured into the registry search workflow and the notebook workflow, D66; renamed from RAGNART-workflow.md); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D67 collateral freshness as a cache; collateral confirm); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- the status line (D68); /ragnart grounding and /ragnart exit built, minimal); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- review fixes: open grounding with no good hits answers uncited); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- review fix: control characters stripped from status-line values); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 drafts, promote, collateral format); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 review fixes); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D70 notebook permissions; D69 follow-ups); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- O1/O2 harness-neutral wording; session-start hook flags path for OpenCode)); Claude Code (Claude Opus 5.5, 2026-12-02 -- promote is a one-off copy, D69 simplified)); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D71 OpenCode/octmux deployment); Claude Code (Claude Haiku 5.5 via /brain Actor, copilot session, 2026-12-03 -- NB1: copy guard, promote rollback in two kinds, init and status output, draft touch step, skill-facing text); Claude Code (Claude Opus 5.5, 2026-12-03 -- notebook-specific tools; what a rename, move or copy carries); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- §2.2 pointer to batch NB6a (D75)); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- §2.2 configuration pointer as built, NB6a); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6: add --origin, its flags, refusals and the allowlist, documented); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6 fix: origin on a resource already present); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-07 -- NB6 fixes: a delete is sent once and remembered until applied; status names provenance with no file); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- status: the provenance line follows the count line, or the no-files line on an empty notebook); Claude Code (Claude Opus 5.5, 2026-12-07 -- item IDs renumbered into thread prefixes); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-08 -- NB-B6 C1: init --dir and its output lines; creating and opening a notebook from Claude Code; the session folder and notebook unclear; registry search follow-ups built; /ragnart scope dropped (D77)); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B6 fix round: the current project by location (§2.3.1, §3), NB-B8 for references); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-08 -- NB-B6 closing: where prints labelled lines with the host registry; the live test passed); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B10: where <name> [@<registry>] and its not-local form, the grounding line, collateral show --notebook); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B10 and NB-B5 with CF-7 -- ask --notebook and where (NB-22); collateral show without coverage; citation target and origin after the link; Drafts newest first); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B4 verbs in §2.5 and §2.6 (init --from, mv, rm, fsck with real output), the scope line and scope key (§2.3.4, §2.6 where), relative citations (§2.3.2), references dropped (D83)); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B7 with CF-8 -- section 2 narrative and command reference for the inbox, capture, keep, drop, note, gc and CF-8 outcomes, section 3); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- CF-8 normalised text leaves out capture front matter; same-URI match by normalised text); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-09 -- CF-9); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-09 -- CF-9 follow-up: citation targets as CommonMark, angle form for a path with spaces or parentheses); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-10 -- D88: the failed outcome of an unprocessable file); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-11 -- connectors: declared connectors, submitted items at registry level, D90); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-12 -- .url as a dispatcher; multi-part items; D91); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-12 -- .url outcomes: gone, denied and unclaimed targets ignored; web_connector exclude_hosts (D89, D91)); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-14 -- CF-10 F2: drafts of any supported type and remote drafts, ragnart observe, the resource refresh, promote of any type, Markdown-only citations, the status line's Resources and Drafts rows); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-15 -- §2.4.4 drafts paragraph, §2.6 capabilities row); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-15 -- D93 hot fix: the verb's connectors from the configuration and the card, the item type hook, unknown types); Claude Code (Claude Haiku 5.5, 2026-12-15 -- CF-12, add --url (D94): command table row for a link kept as a resource); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-1 live fixes: init --folder, the draft rename and its record, the built-in ignore patterns, `ragnart types`); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-2: pending row needs repeated commit runs; mv --name and the folder move as built); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-3 LF-8: ls-files --links prints the openable URL and --json, the origin verb, D97); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-3 fix round: phase C recorded as built, fsck check 7 count and text, D97(g) form-only clause, citation rule `— <url>`, tests for the locked notebook and the registry lock); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-4 LF-13: the mv rows and examples for the pending-change refusal, `--commit-all` and the publish-only folder move, D98); Claude Code (Claude Haiku 5.5, 2026-12-16 -- lf-batch-6: LF-16 (no-origin and gone-source fsck findings, path origin URIs, origin --parent and --update) and LF-6 (status-line jq filter on jq 1.6)); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-7 LF-17: the indexed outcome with no chunks, the status and fsck rows); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-11: the verify-the-sources row of the skill table); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-24: the ask row for a meeting record); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-25: the ask route, status line, answer and table rows, the notebook's resources read); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-27: §2.3.2 route with the question shapes, the plan, progress and hops, the named resource first; §2.3.5 meeting row and ask row; §2.6 ask row; §1.4 label term); Claude Code (Claude Opus 5.5, 2026-12-18 -- a meeting record's locator is the time of a line or speaker turn); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-18 -- OpenCode built in the registry search and notebook workflows (D71); v1 OpenCode parity merged (O6, M)); Claude Code (Claude Haiku 5.5, 2026-12-19 -- LF-29: a commit submits a `.url` only when its rule says so; `commit --refresh` re-checks every `.url`; resource refresh and the commit reference updated); Claude Code (Claude Haiku 5.5 via /brain Actor, session 20261219T032600Z-94120, 2026-12-19 -- cached and non-cached resources (D100): capture stores the raw fetch, add --non-cached, commit --refresh, missing and stale, the command reference and the skill's procedures); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-19 -- D100 review fixes)
updated_at: 2026-12-19--10-45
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
registries named with `@` (§1), with the client card (§1.1). Submission to a registry outside a notebook is built (§1.10). The RAGNART status line in Claude Code, the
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
| Left | `/ragnart exit`, back to the plain assistant (**Yes**, outside every notebook) | Never within the session (`docs/RAGNART-design.md` D64); `exit` is refused with the reason |
| Scope | Per request, from the command: the registries named with `@` and scope terms | Fixed: the notebook, at its registry |
| Grounding | `strict` or `open`, set by `/ragnart grounding strict\|open` (**Yes**, for the session) | `strict` by default; overridable only by an explicit `/ragnart grounding open` (**Yes**), shown on the status line |
| Commands | `search`, `registry list`, `grounding`, `exit` (§1) | `ask`, `status`, page add; CLI `init`, `add`, `commit`, `collateral show`; `grounding` (§2) |

A plain follow-up question in the registry search workflow, with no `/ragnart search`, is
searched with the last request's registries and scope, under the session's grounding, until
`/ragnart exit`. The session state keeps the search's registries, scope and grounding, and after a
resume the session-start hook prints them again (`docs/RAGNART-statusline-install.md`). `/ragnart
search @<registry> …` run inside a notebook is a one-off: it answers from those registries, and
the session stays in the notebook workflow (§2.3.6).

`docs/RAGNART-design.md` D66 records this split.

### 0.1 Claude Code and OpenCode

The two harnesses share one skill, one CLI and one syntax: `/ragnart` means the same in Claude Code and in OpenCode,
and the workflows above are the same in both. Only the deployment differs, per harness: the skill is linked into each
harness's skill folder, and each harness has its own thin glue (in Claude Code, the SessionStart hook and the
settings template; in OpenCode, a `/ragnart` command file and a server plugin that calls the same session-start hook).
The glue is installed by hand; the repository holds the templates. The install steps, the OpenCode restart and the
octmux status-line badge are in `docs/RAGNART-statusline-install.md` (the OpenCode section). The OpenCode desktop app
gets the skill, the session start and the notebook permissions, but no status-line badge.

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

- **Format.** The top-level key `registries`, and the optional `connectors` for submission (§1.10). Each registry
  name maps to the keys `url` (an http or https URL with a host: the registry's search API, port 8100) and
  `secret_file`, and for submission the optional `ingest_url` and `submit` (§1.10). Any other key is refused, so a
  typo is reported.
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
workflow is left. A resumed session gets the same search back (§2.3.1).

`/ragnart exit` leaves the registry search workflow, back to the plain assistant, and removes its state from the status line.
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
| `label:<label>` | The notebook item whose reference label is this one, `Resource-N` or `Collateral-N`, matched exactly and case-sensitively as stored. A label is unique only within a notebook, so it needs a `name:`, `tag:` or path term in the same scope, and it is refused beside `all`. The skill searches within one resource with `--scope name:<name> --scope label:<label>` |
| `<source>:<path>` | The notebook at exactly that path, in that source. Only a source with project support takes a path term (the filesystem source, today) |
| `<source>:<path>/` | Every notebook at that path or below it, in that source |

Repeated terms are unioned. `source:` terms are ORed with each other and ANDed with the project
terms, so `source:claude-aws-mba name:CCC` is the items of project CCC that come from that source.
`all` with `source:` terms means every item of those sources. `label:` terms are ORed with each other and ANDed with the project terms, so `name:CCC label:Resource-18` is the item of project CCC with that label. A term that selects nothing is refused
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

### 1.6 Free text: `/ragnart search`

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
| `--config PATH` | The registry's configuration. Default: `$RAGNART_CONFIG`, then `~/.ragnart/config-path` |

```
python utils/rag_client_register.py --id aws-mba                          # dry run
python utils/rag_client_register.py --id aws-mba --apply --secret-out /path/to/secret-file
python utils/rag_client_register.py --rotate-secret --id aws-mba --apply --secret-out /path/to/new-secret-file
python utils/rag_client_register.py --list
```

#### `/ragnart search` and `/ragnart registry list` (the skill)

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

### 1.10 Submitting an item to a registry outside a notebook

A host can submit an item to a registry with no notebook: a mail, a chat message, a document or a web page, keyed by
its URI (D90). The item has no local copy and is not in any project. Its key is the URI, so it is searched like any
item, and its citation target is that URI (D78, D90). The connector that claims the URI decides the key (below): a connector may key an item by its own canonical URI, which can differ from the URI given, and an item may consist of several parts, each named in its citation (D91). The host needs the client card (§1.1) with the submission keys
added for each registry it submits to:

```yaml
connectors:                          # the connectors this host fetches for, as in the registry's ragnart.yaml
  - type: examplestore
    schemes: ["examplestore"]
    hosts: ["*.example.com"]
    fetcher: "fetchers/examplestore.py:fetch"
registries:
  home:
    url: http://registry.example.invalid:8100
    secret_file: ~/.ragnart/secrets/home
    ingest_url: http://registry.example.invalid:8101
    submit:                          # per connector type: the endpoint source this host submits as, and its secret
      examplestore:
        source_id: examplestore-endpoint
        secret_file: ~/.ragnart/secrets/home-examplestore
      web:
        source_id: home-web
        secret_file: ~/.ragnart/secrets/home-web
```

- **`connectors`** (optional): the connectors whose fetches run on this host, with the same entries as the registry's
  `connectors` list. A relative fetcher path is taken from the card's folder. The built-in web connector (http and https)
  claims every host; `web_connector` (optional, `hosts` and `exclude_hosts` as in ragnart.yaml) narrows the hosts it claims on this host, and `exclude_hosts` names hosts it never claims, even where `hosts` matches.
- **`ingest_url`** (the ingestion API, port 8101) goes with `submit`, and `submit` needs `ingest_url`. Each `submit`
  entry names a connector type, the endpoint source `source_id` and its `secret_file` (mode 0600). A connector type with
  no entry cannot be submitted from this host. Each secret file holds one line.

The endpoint source is registered once on the registry's host, with `utils/rag_source_register.py`. Its `--connector`
is `web` or a connector type the registry's configuration declares, and `--owner` is the fixed owner of its items:

```
python utils/rag_source_register.py --id examplestore-endpoint --connector examplestore --owner <owner>
python utils/rag_source_register.py --id examplestore-endpoint --connector examplestore --owner <owner> --apply --secret-out <path>
```

The first run is a dry run. The second registers the source and writes its secret to `<path>`, which is copied to the
client's `secret_file`. Rotating a secret (`--rotate-secret`) keeps the connector and the owner.

The commands:

| Command | Does |
|---|---|
| `ragnart add --origin <uri> <file>` | Sends the file's bytes to the registry, keyed by `<uri>` |
| `ragnart add --origin <uri>` | Fetches the item on this host, through the connector that claims the URI (below). The item is keyed by the canonical URI that the fetch returns, which can differ from `<uri>`. One part is sent as one file; several parts are sent as one item |
| `ragnart remove --origin <key>` | Removes the submitted item with that key. `<key>` is the key `add` printed: the canonical URI of an item fetched without a file, which can differ from the `<uri>` given to `add` |

`add` also takes `--title TEXT` (the title in the external system) and `--accessed-at TIME` (ISO-8601 with a UTC offset;
the default is the time of the add). Both `add` and `remove` take `--registry NAME`. Without it the card's only
registry is used; when the card names several and none is given, the command is refused and names them. The
notebook-only flags (`--no-commit`, `--page-url`, `--fetched-at`, `--parent`, `--primary`) are refused outside a notebook.

A URI is claimed before anything is fetched (D91). An http or https URI goes to the first declared connector of the card whose `hosts` glob matches its host, else to the web connector for the hosts of the card's `web_connector` key (every host by default), less its `exclude_hosts`. Any other URI goes to the declared connector that owns its scheme. A URI of a scheme that no submitted connector owns is refused before anything is fetched (exit 128, as above). A declared connector with hosts only owns no scheme, so it cannot key an item: `add` refuses it by name, before anything is fetched. An http or https URI that no connector claims is refused as `ragnart: refused: fetching <uri> failed: unsupported item type: no connector claims <uri>` (exit 1), and nothing is fetched. A URI whose fetch finds the target gone or denied is refused the same way (exit 1), with the reason of the fetch.

A connector may return several parts for one item. `add` sends them as one item (`POST /v1/upsert/parts`) and prints the part count. The registry parses each part by its own type; a part it cannot parse is skipped and recorded on the item, and the item is refused only when no part parses. The registry refuses an item over its caps, 50 parts and 200 MB of parts in all (`rag.admission.max_parts_per_item`, `rag.conversion.fetch_max_total_bytes`), with HTTP 413, which `add` reports as `refused: registry <name> refused <key>`. A search result of a part carries the part's fields (`part_uri`, `part_title`, `part_index`) and the item's `skipped_parts`.

On success, `add` prints `<key>  submitted to registry <name>` and `remove` prints `<key>  removal sent to registry <name>`,
with exit 0. The refusals, each printed once on stderr:

- `ragnart: refused: --origin '<uri>' is not a URI of the form <scheme>://...` (exit 1)
- `ragnart: refused: registry <name> refused <key>: <detail>`, when the registry refuses the item (exit 1)
- `ragnart: refused: fetching <uri> failed: <error>`, for a permanent fetch failure (exit 1)
- `ragnart: retry: fetching <uri> failed (<error>): run the add again later`, for a transient fetch failure: a transport
  error, a timeout, HTTP 429 or a 5xx answer. Exit 75, the code for "try again"; run the same `add` later.
- `ragnart: fatal: no submitted connector owns <uri>: the schemes this client card submits are <list>`, when no connector
  of the card owns the URI's scheme, before anything is fetched or sent (exit 128). The same exit covers a card that
  names no submit credentials for the connector, and a `--registry` the card does not hold.

A submitted item is removed only by `remove`: no scheduled run refreshes or removes it, and submitting the same URI
again replaces the item. The notebook add reaches the same registry route and also keeps a project and a local copy
(§2.4.1, §2.6); D90 holds the rule.

**A `.url` file in a crawled folder.** A Windows internet shortcut (`.url`) in a crawl root is a file of its own, admitted
where the registry's configuration lists `.url` among the crawled extensions. The registry reads its `URL=` target,
claims the target by the rule above, and fetches it on the registry host. Each part the fetch returns is parsed by its own
type, and the item is keyed by the `.url` file, so the target is fetched again only when the file changes. Nothing is
added from the client for it. A target that no connector of the registry claims, that is gone (HTTP 404 or 410, a host name
that does not exist), denied (HTTP 401 or 403), or of an unsupported type, ignores the file with its reason, and its points
are deleted; the file is not fetched again until it changes. A transient failure is retried once, and any other permanent
failure fails the file with its reason. The shortcut's own text is never used (D89, D91).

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
      ├── a draft in drafts/ ── ragnart promote drafts/<file>   a snapshot in collateral/, committed
      ├── a page: web-fetch tool → saved file → ragnart add <file> --page-url … --fetched-at …
      ├── a page the agent fetches (capture on) ── inbox/, not indexed, expires in 30 days (§2.4.6)
      │     ├── ragnart add inbox/<item>        keep: moves it into resources/ under a new label, committed
      │     ├── ragnart drop <path>             set aside (an inbox item, or a resource, which is committed)
      │     └── ragnart add .ragnart/dropped/<item>   restore, within 7 days of the drop
      ├── ragnart note <file|->        your own words, saved as a Markdown resource, committed (§2.4.6)
      ├── ragnart gc                   removes expired inbox items and dropped items (also at every commit)
      │
      ├── /ragnart ask "<question>"    cited answer from the notebook, or "no good hits"
      ├── ragnart status               the files not indexed, and a count line (ragnart ls-files lists every file)
      │
      └── delete the folder            the next crawl run removes the notebook and its index entries
```

Where things live:

| Path in the notebook | Holds | Indexed |
|---|---|---|
| `resources/` | The material: copies made by `add`, files you place there | Yes, by `commit` |
| `collateral/` | The operator's material derived from the resources: a summary, a commented index, a briefing. Written or edited by hand, or promoted from a draft (§2.4.4) | Yes, by `commit`, as `source_type = collateral`; each file's links are checked (§2.4.4) |
| `drafts/` | Your working documents, which the agent keeps current. Not collateral until `ragnart promote` (§2.4.4) | No, like `inbox/`; `status` and `ls-files` list each draft as `not indexed (draft)` |
| `inbox/` | Captured pages and other working material; an item expires (§2.4.6). Keep it with `ragnart add inbox/<item>`, set it aside with `ragnart drop` | No |
| Any other file of the folder | Your working files | No |
| `.ragnart/project.toml` | `format`, `name`, `id`, `grounding`, `capture` (§2.4.6), `inbox_expiry_days` (§2.4.6), `scope` (extra scope terms, §2.3.4), and any tags you add | No |
| `.ragnart/inbox/<item>.json`, `.ragnart/dropped/<item>.json` | The origin, title and capture time of an inbox item; the former path, origins and label of a dropped item. They travel with the item | No |
| `.ragnart/capture.log` | What the capture hook printed for each fetch (a failed fetch is named here, not in the conversation); trimmed to its last 256 KiB once it passes 1 MiB | No |
| `.ragnart/index.json` | Each file's label, key, content hash and last outcome | No |
| `.ragnart/provenance/<label>.json` | Where each copy came from, and when; for a promoted draft, the draft's path, the MD5 of the bytes copied and the time of promotion | No |
| `.ragnart/commit.lock` | The lock one commit holds while it runs | No |

`init` creates `drafts/` with the other managed folders. A snapshot in `collateral/` that `promote` makes carries
`ragnart_label: <label>` in its YAML front matter (a front matter block is created when there is none). The label is a
reference only: nothing reads it back. A renamed file keeps its label when `ragnart mv` (or a rename in the same commit)
matches its content hash one-to-one (§2.5). A hand-written
collateral file never gets one. Every resource, Markdown or not, is a byte-identical copy of its original, so its content
hash is the hash of the original file and its file has no `ragnart_label` line. A resource's label and metadata live only in
sidecar files: `.ragnart/provenance/<Label>.json` (label, path, origin and page URL, `added_at`) and `.ragnart/index.json`.
`ragnart ls-files --links` prints the path, label and URL mapping (§2.6).

`project.toml` is yours: RAGNART writes it once, at `init`, and never again. Its `scope` key is yours too: a string or a
list of scope terms, added to the notebook's own `name:<name>` term on its strict ask (§2.3.4). The rest of
`.ragnart/` belongs to RAGNART (`docs/RAGNART-design.md` §10.6 R11).

### 2.2 Creating a notebook

Every `ragnart` command except `ragnart where`, `ragnart search` and `ragnart registries` needs the
instance's configuration `ragnart.yaml`. It is read from the first of three sources: `--config <path>`, then the
`RAGNART_CONFIG` environment variable, then the per-host pointer `~/.ragnart/config-path` (D75). The pointer is one
line, the absolute path of `ragnart.yaml`, and each instance's installer writes it. Its value is stripped of
surrounding whitespace, and `~` is expanded. An empty, relative or dangling pointer is refused, and the refusal names
the pointer and its value or target, for example `configuration pointer ~/.ragnart/config-path names <target>, which
does not exist`. With none of the three, the command fails with `no configuration given: pass --config PATH, set
RAGNART_CONFIG, or write the configuration path into ~/.ragnart/config-path`. The examples below assume that one of
them is set.
`where`, `search` and `registries` need no `ragnart.yaml`; the last two read only the client card (§1.1).
`ragnart --version` prints `ragnart <short sha>` of the git checkout the package runs from, or `ragnart unknown` for an
install with no checkout (a wheel).

```bash
ragnart init ACME-Q2 --dir ~/Notebooks   # --dir: an existing, writable folder
```

Give exactly one of `--dir` and `--folder`; without either, or with both, `init` exits 2 and creates nothing. `--dir`
is a directory the notebook folder `<name>` goes in. A relative one is resolved against the working directory, and `~`
is expanded. The directory must exist: `init` creates the notebook folder inside it and no parent folder.

`--folder <path>` names the notebook folder itself, and it is created exactly at that path, whatever its basename:

```bash
ragnart init ACME-Q2 --folder ~/Notebooks/q2   # the notebook folder is ~/Notebooks/q2; ~/Notebooks must exist
```

Its parent must exist, and the path must not.

`init` does, in order:

1. Checks the name: not empty, no `/`, no `:`. Checks `--dir`: it must exist and be a directory, and `<dir>/ACME-Q2`
   must not exist. With `--folder`, the folder's parent must exist and the folder must not.
2. Checks the owner: a folder under a crawl root of `ragnart.yaml` takes the owner that the crawl root maps
   to; a folder outside every crawl root takes the one `users:` entry of `ragnart.yaml` (a stopgap until
   per-principal ownership). When there is not exactly one such entry, `init` refuses and says so.
   The notebook's index registry is the `registry.name` of `ragnart.yaml`, and it is recorded in
   `.ragnart/index.json`. A folder under a denied real path of the registry's filesystem source is refused here, as
   `add --origin` refuses a file there (D59).
3. Publishes the notebook's record (id, name, path, owner) to its index registry. A name already used by
   another notebook, compared without regard to case, is refused and nothing is created.
4. Creates `<dir>/ACME-Q2/` (or the `--folder` path) with `.ragnart/project.toml`, `.ragnart/index.json`,
   `.ragnart/provenance/`, `resources/`, `collateral/`, `inbox/` and `drafts/`.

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

Creating a notebook from inside a Claude Code session, with the session moved into the new folder, is done
in §2.3.1: `init` with `--dir`, then the operator's `/cd`, then the skill's entry step; or `/ragnart open <path>` for a
notebook that already exists on this host.

**Forking a notebook.** `ragnart init <name> --dir <dir> --from <notebook>` makes a new notebook in `<dir>` from
another. `<notebook>` is a folder path or a local notebook name. The fork has a new id; its resources are copied
byte-identical, with their provenance, their labels and the label counters, and the settings and tags of the source.
Drafts come with `--with-drafts` and collateral with `--with-collateral`; the inbox and `.claude/` never come. The fork
commits under its new id. A folder copied by hand is refused: its id is the original's, so `init --from` makes it a
notebook of its own (§2.5).

### 2.3 Using a notebook from Claude Code

#### 2.3.1 Starting a session

Start Claude Code with its working directory inside the notebook folder:

```bash
cd ~/Notebooks/ACME-Q2 && claude
```

The `/ragnart` skill finds the notebook from the working directory each time it runs
(`ragnart where`). Nothing is remembered between commands: the notebook is the one that holds the
shell's working directory.

The session-start hook (`skills/ragnart/hooks/session-start.sh`) runs when Claude Code starts, resumes, clears or
compacts in a notebook folder. It records the notebook for the session, in the session's state file that the status line
reads (§2.3.3), and it gives the model the notebook's name and grounding. Outside a notebook it does nothing. The record
follows the session, not the working directory, so a `cd` out of the folder keeps the badge.

**Notebook sessions in Claude Code.** The first session that starts in a notebook writes
`.claude/settings.local.json` into the notebook folder, from the template in `skills/ragnart/hooks/` (D70; the rules and
the hook's behaviour are in `docs/RAGNART-statusline-install.md`). The session may then run every `ragnart` command, `ls`,
`cd`, `mkdir`, `mv` and `cp` without a prompt, and `rm` asks first. `ragnart promote` and `ragnart collateral confirm` are
allowed too, under the same `ragnart *` rule. Without the file, auto mode can block routine notebook actions, since it
judges each command and never asks. The `.claude/` folder inside a notebook is never indexed: `commit` reads only
`resources/` and `collateral/`, so nothing under `.claude/` is submitted, whatever the global ragignore holds. Edit or
delete the file to change the rules; the hook never rewrites it.

**Moving in from a Claude Code session** is built. A session that is in no notebook can create one, with
`ragnart init <name> --dir <dir>` (or `--folder <path>`), or open an existing one by path, with `/ragnart open <path>` (the path must hold a
notebook, and its index registry must be this host's). Then the operator types `/cd <folder>`: Claude Code moves the
session, its transcript and its settings into the folder. Claude Code fires no hook on `/cd`
(`docs/RAGNART-statusline-install.md`), so the skill runs the session-start hook's Claude Code mode itself, which records
the notebook in the session state, writes the notebook's permissions when absent and prints the context lines. The
client without `/cd` uses the fork and resume of D38 instead. The skill asks the operator for the directory and never
picks one.

A session's notebook is the one its folder is in, not the notebook the session state last named. After a resume, a
compaction or `/clear`, the hook takes the notebook from the folder again. When the session state names another notebook,
the status line shows `notebook unclear` and `ragnart status` prints the same warning with both names (§2.6). The
operator decides which is right. A registry search in progress is restored after a resume, and a plain follow-up continues
it until `/ragnart exit` (§1.2).

References are dropped (D83): a notebook holds no reference to a session or to another notebook. The current project is
the
notebook holding the session's folder (D77). (`docs/RAGNART-design.md` §4.5, §7.3, §7.4.)

#### 2.3.2 Asking: `/ragnart ask`

```
/ragnart ask What does the Zorblax tidal calendar list?
/ragnart ask Give me a summary of the Zorblax notes
```

The skill first finds the notebook's registry, then always makes one strict search request at
the notebook's scope (`name:ACME-Q2`), through `ragnart search`:

- **Finding the registry**: the skill runs `ragnart where`. Its `index registry:` line is the
  notebook's index registry, and the search goes to that registry.
- **Shape, plan and hops**: the skill classifies the question before its first search. A single-hop question (one
  resource, or one set of passages, answers it) runs the route below. An enumeration or multi-hop question (the answer
  is a set of entities, each needing more, or the query lacks the terms its answer needs) runs a second hop: the set
  is established from the evidence, then one strict search per entity, in parallel, at the notebook's scope, with the
  sections around the hits and around the entity's name read. At most two hops. The skill prints a plan line before its
  first search and a progress line after each hop or worker batch, naming only what it found. When the second hop's
  reads exceed their budget, up to 12 worker subagents, launched in the background, each read one entity or a batch of
  entities and return cited extracts; the main agent alone writes the answer. The skill narrows on its own and says so;
  it never widens (`--ext`, the web and `open` grounding are the operator's). Each cap that leaves something out is
  stated in the answer.
- **The route**: the strict search locates the material. The skill then reads the resources the search
  ranks first, the candidates, whether or not they are good hits, in rank order: each in full, or in the
  sections around its hits when it is over its share of a budget of 4 files and about 40,000 tokens (about
  10,000 tokens a file). A resource that the question names (by title, date, file name, label, or as "the
  meeting") is read first, whatever its rank, in full when it fits the budget and in sections around the hits
  and the question's terms when it does not (`docs/RAGNART-design.md` D99). The good hits are cited directly;
  the candidates add to them and do not replace them. The skill also reads the notebook's collateral with `ragnart collateral show` (§2.6) when the
  search gave 0 good hits, or when the request asks for an overview or an enumeration: a summary, an overview,
  a recap, a list, "what is new", "what changed". A survey question scores below `min_relevance`
  even on the right passages, so the collateral, the notebook's consolidated summary, is what
  answers it (§2.4.4). With no collateral and no candidate, the answer is search-only.
- **The status line** starts every answer and names the evidence. `via` lists each resource read in full
  (`(full)`) or in sections (`(sections)`), and each good hit (`(hit)`, or `(full, hit)` and `(sections, hit)`
  when the resource was read too), or `none`. Without collateral:
  `[ragnart · <registry> · scope name:ACME-Q2 · good_hits 2 · via Resource-3 (full), Resource-2 (hit) · reranked yes]`. With the collateral:
  `[ragnart · <registry> · scope name:ACME-Q2 · good_hits 0 · via Resource-3 (sections), Collateral-1 (full) · + Collateral-1 · committed · stale (2 resources changed since <time>: Resource-6, Resource-7)]`.
  It names every collateral item read: `+ Collateral-1, Collateral-2 · committed · fresh` when the items share their
  state. When the items differ, each label carries its own committed state and staleness:
  `+ Collateral-1 · committed · fresh, Collateral-2 · committed · stale (2 resources changed since <time>: Resource-24, Resource-25)`.
  The collateral part is copied from the status lines of `ragnart collateral show`; the skill does
  not decide it. When an item is stale, the answer says so first and names its changed resources (§2.4.4).
- **Follow-ups**: a follow-up question ("and for the tides?") is rewritten into a standalone query
  from the conversation, and the query sent is shown under the status line, as
  `query: "summary of the Zorblax notes on the tides"`.
- **The answer** uses only the good hits (the first `good_hits`), the resources the route and the second hop read, and the
  `collateral show` output. An enumeration answer gives one cited entry per entity, and it says which resources or
  entities it did not read. A statement drawn from a resource read in full or in sections gives its locator after the link: the time
  of a line or turn for a meeting record, a slide or section for a deck, a sheet or range for a spreadsheet, a heading for a
  document. Every citation is a link, and its text names the source by its file name on disk: `[<registry>/<file name>]`,
  for a resource or a collateral item. Its target is always the local file, relative to the notebook folder:
  `resources/<file>` (or `collateral/<file>`). The origin
  (a page URL or an external URI) written after the link as ` — <origin>` is a resource's origin from `ragnart ls-files
  --links` when the notebook folder is local; otherwise, and for a search hit that is not one of the notebook's labelled
  resources, it is the hit's `origin_uri` from the `--json` output, when that is not empty. A collateral item has none.
  A statement drawn from a collateral item that names resources itself is cited as the collateral
  link, then the resource link: `[<registry>/<collateral file name>](collateral/<file name>) → [<registry>/<resource
  file name>](resources/<file>)`.
  Only the labels written in that same entry are used, never inferred ones or ones from another entry. An origin is
  never built or guessed. The answer ends with a sources list, one line per cited source, each once: its link, and the
  origin after it when there is one. Questions that go beyond the sources
  are answered only from what the sources say, and what they do not cover is stated plainly.
- when `good_hits` is 0 (or the reranker did not run), there is no candidate resource and there is no collateral, it
  answers with the status line and only:

  ```
  No good hits in this scope. You may widen it: /ragnart ask <question> --scope <term>, or /ragnart search @<registry> <question> --scope <term>.
  ```

  When the reads and the collateral say nothing on the topic, the answer names the resources it read and says that
  the question is not in this notebook, with nothing made up. Under `open`, the answer says so and gives the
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
| Status line at the head of every `/ragnart ask` answer, naming the evidence (`via`: each resource read and each good hit; `+ Collateral-<n>` with its state) | The answer | Yes |
| Every citation a link, named by registry and file name: `[<registry>/<file name>](<target>)` (§2.3.2) | The answer | Yes |
| `ragnart status` listing: label, outcome, path, reason | The shell | Yes |
| Status line in the Claude Code interface: notebook or registry search, registry, grounding, workflow stage, resources, collateral, drafts, uncommitted changes | The status line, rendered by `skills/ragnart/statusline/ragnart-statusline.sh` and installed by the operator (`docs/RAGNART-statusline-install.md`) | Yes (`docs/RAGNART-design.md` §7.4, D68, D69) |
| Uncommitted changes counted at each status-line refresh | The status line | Yes |

The badge is a few rows, shown while the session is in a notebook or in the registry search workflow. The notebook's
rows are below; the names are placeholders (the notebook `ACME-Q2`, its folder `~/Notebooks/ACME-Q2`, the registry
`<registry>`), and each row is copied from the renderer's plain output. The `✓` and `▶` marks are the stage marks: `✓`
for a stage passed, `▶` for the stage in progress. The renderer prints the registry and scope names that the session's
state and index hold, as they are, except that it strips control characters (bytes 0x00–0x1F and 0x7F) from everything
it displays: each becomes a space.

Each kind of content is one row, and no row starts with whitespace (Claude Code strips it from status-line rows): the
Workflow, Resources, Collateral and Drafts rows, and the registry search's Search or Last row. Items on a row are joined
with ` ‖ `, and every item is shown: no truncation, no `+k more`, and no line break inside a row. A long row wraps in the
terminal. The Collateral and Drafts rows name each file by its file name on disk, not by its label (the label is shown
in `collateral show`, §2.6).

Notebook, while an answer is being made (the stages of `ask`):

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: strict (sources only)
Workflow: init ✓ · add ✓ · commit ✓ · ask ▶ [query ✓ → search ▶ → collateral → read → answer]
Resources (updated: 2026-11-14 09:12Z): 23 -- indexed: 23 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0
Collateral: 2 -- summary.md: committed · fresh ‖ launch-notes.md: committed · fresh
Drafts: 1 -- pricing.md: fresh · updated 11:40Z
```

Notebook, when idle, after an answer (`ask ✓`, the good hits and the route of the answer):

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: strict (sources only)
Workflow: init ✓ · add ✓ · commit ✓ · ask ✓ · good_hits 2 · via Resource-3 (full), Resource-2 (hit), Collateral-1 (full)
Resources (updated: 2026-11-14 09:12Z): 23 -- indexed: 23 · pending: 0 · refused: 0 · failed: 0 · uncommitted: 0
Collateral: 2 -- summary.md: committed · fresh ‖ launch-notes.md: committed · fresh
Drafts: 0
```

Notebook, with a one-off search of a registry (`/ragnart search @<registry> …` run inside the notebook), and then idle:

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: strict (sources only)
Workflow: init ✓ · add ✓ · commit ✓ · search @<registry> ▶ (one-off) [query ✓ → @<registry> ▶ → answer]
```

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: strict (sources only)
Workflow: init ✓ · add ✓ · commit ✓ · last: search @<registry> · good_hits 2
```

Notebook, with the grounding set to `open` (`/ragnart grounding open`); the clause is in the open colour, the host status line's project-name colour:

```
RAGNART · Notebook ACME-Q2 (~/Notebooks/ACME-Q2) · @<registry> · searching: this notebook · answers: OPEN (sources + own knowledge, uncited marked)
```

Notebook, with collateral that is stale: the item's own clause says so, in the dim colour and as advisory. The
collateral is not regenerated or confirmed by the status line; updating it is the operator's decision (§2.4.4):

```
Collateral: 2 -- summary.md: committed · stale, advisory (1 changed since 14:45Z) ‖ launch-notes.md: committed · fresh
```

Notebook, with drafts: one item per draft, newest first by its update time, then by file name, each fresh, stale or unknown
(§2.4.4). A draft is stale when the notebook's resources changed after the draft's time, and fresh otherwise. A local
draft's time is its file's modification time; a remote draft (a `.url` draft) has its observed target time, and one with
no observation reads `unknown` and sorts last. With no drafts the row is `Drafts: 0`:

```
Drafts: 3 -- launch-notes.md: stale · updated 14:45Z ‖ pricing.md: fresh · updated 14:45Z ‖ old-outline.md: stale · updated 12:45Z
Drafts: 1 -- budget.url: unknown · updated unknown
```

The Resources row's `(updated: <YYYY-MM-DD HH:MM>Z)` is the notebook's `resources_changed_at`: the last change of any
resource, local or target (§2.4.4). When the index holds no such time, the newest resource's update time is used instead.
The date is shown in full, since it can be days old.

Registry search workflow, while a search runs, then idle (its first row is the same, with the registry names and the scope
the registry echoes):

```
RAGNART · Registry search · @<registry-a> @<registry-b> · searching: all · answers: strict (sources only)
Search: ▶ [query ✓ → @<registry-a> ✓ good_hits 3 → @<registry-b> ▶ → answer]
```

```
RAGNART · Registry search · @<registry-a> @<registry-b> · searching: all · answers: strict (sources only)
Last: @<registry-a> good_hits 3 · @<registry-b> no good hits · follow-ups searched here until /ragnart exit
```

The Inbox count (`Inbox-<n>`) appears when the inbox holds items (§2.4.6). There is no References row: references are
dropped (D83).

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
passages, the notebook resources the search ranks first and that the route reads, and the notebook's collateral as
`ragnart collateral show` prints it, and a statement without a citation is a fault.

Grounding may be changed to `open` only by an explicit operator act, never by the agent, and the change is shown on the
status line (`answers: OPEN …`, §2.3.3). Under `open`, an answer gives the evidence first, cited, and then the model's
own knowledge, marked uncited. With no good hits, the stop above applies under `strict`. Under `open`, the answer says there is no evidence at this scope and gives the model's own knowledge alone, under `Own knowledge (uncited)`.

The setting lasts for the session, with one reset. In a notebook, a resume, a compaction or `/clear` brings back the
project's grounding (`grounding` in `project.toml`, `strict` by default), because the session-start hook re-enters the
notebook with it. Outside a notebook the hook does nothing, so `/ragnart grounding` holds until `/ragnart exit`
(`docs/RAGNART-design.md` §8.4).

Toggles:

| Toggle | Built |
|---|---|
| One question at another scope: `/ragnart ask --scope all <question>` (the term is sent as given) | Yes |
| `/ragnart scope …` (a session scope) | Dropped (D77): there is no session scope; widen one question at a time with `/ragnart search @<registry> …` or `/ragnart ask --scope <term>` |
| `/ragnart grounding strict \| open`, for the session, in both workflows; shown on the status line | Yes |
| `/ragnart source <source id>`: the source that completes a bare path | **Not built (v0.4c)** |
| `web` as a scope: the skill searches the web through the harness's tools | **Not built (v0.4c)** |
| Defaults at three levels (`ragnart.yaml`, `project.toml`, the session) | **Not built (v0.4c)**: the skill uses the notebook's scope, and `strict` unless the operator sets `open` |

The agent never widens or narrows the scope, or opens the grounding, on its own initiative
(`docs/RAGNART-design.md` §8.4).

**The notebook's extra scope terms (D83).** `project.toml` may carry a `scope` key: one term as a string, or a list of
terms (`scope = ["tag:kind=spec", "source:nas"]`). The notebook's strict ask searches with `name:<name>` and each of
these
terms, each as its own `--scope`, on the notebook's own registry; `ragnart where` shows them on its `scope:` line, and
`/ragnart ask --notebook <name>` uses the same line for a notebook on this host. An operator's `--scope` replaces the
whole
set. The key is not transitive: a notebook's terms do not reach a search of another notebook. A term the registry
refuses
is reported by the search (HTTP 422).

#### 2.3.5 Search modes

| Mode | Searches | Answers |
|---|---|---|
| `/ragnart ask <question>` | The notebook (`name:<notebook>`) at its registry, or `--scope <term>`: the search locates the material, and the resources it ranks first are read (in full, or in the sections around their hits, within 4 files and about 40,000 tokens); for overviews, and when nothing passes, also the notebook's collateral | Strict, cited to the good hits and the resources read, or "no good hits" when no resource is behind any result; the evidence line names each resource read and each good hit (the skill's ask steps 5 to 11, and step 10a for an enumeration or multi-hop question) |
| `/ragnart ask <question>` about a meeting: the question names the meeting (a date, a title, "the meeting"), or a search hit or the resource list shows a meeting record relevant to it | As above, and the named meeting record is read first, whatever its rank, because a long, sparse transcript ranks low in search: in full from `resources/` when it fits the budget, else in sections around the hits and the question's terms | Strict, cited to the file, with the line times as locators (the skill's ask step 10, "Named resources first", and step 11) |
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

An existing file is never overwritten. Before it copies, `add` compares the file with what the notebook already holds,
in this order, and the line it prints says which case held (the words are §2.6):

- **The same URI** (`--origin`) as a resource already holds: with the same bytes, or for a text file the same normalised text (the front matter of a capture made before raw capture left out), the file is
  `already present`; with different content the resource is **updated** in place. Its bytes are replaced under its existing label, which is kept,
  and the next commit re-indexes it. Collateral that cites it becomes stale (§2.4.4).
- **The same bytes** as a resource, or, for a `.md`, `.markdown` or `.txt` file, the same text once line endings,
  trailing spaces and, for a capture made before raw capture, its front matter (`title`, `url`, `fetched_at`) are set aside: a new URI makes the file a **further origin** of that resource (`origin added`); no
  URI given is `already present`, naming the resource.
- **Otherwise** the file is new and is copied under a new label (`indexed`; `pending` with `--no-commit`).

A file at a name that another, different file already holds is `refused` and nothing is replaced. Binary files match
by their bytes only: a binary re-exported in another format is a new resource.

A resource can have several origins, for example the same mail under two URIs. The first recorded is its **primary
origin**: citations and the sources of an answer show that one. `--primary`, given with `--origin`, makes the URI the
primary origin, whether it is new or already recorded. A URI added to a resource whose primary origin is a path, a draft
or a note takes over as primary without `--primary`.

A primary change with unchanged bytes is not re-uploaded, so the registry's chunks keep the origin of the file's last
upload (`docs/Open-issues.md`, "A resource's chunks carry the origin of its last upload").

**Cached or non-cached.** Every resource has a mode, chosen when it is added. A **cached** resource (the default) keeps a
copy of its origin's bytes in `resources/`, and `ragnart commit --refresh` re-fetches the origin and replaces the copy
when the origin changed. A **non-cached** resource (`ragnart add --non-cached`) keeps no copy: a pointer file in
`resources/` holds the origin's URI, and each commit fetches the origin through the connector that claims it, so the
registry indexes what was fetched. A file added from a temporary folder, from `inbox/` or from `.ragnart/dropped/` is
cached and is never re-fetched, since its original does not last. The options and refusals are in §2.6 under
`ragnart add`, and the refresh in §2.4.4.

#### 2.4.2 Adding a web page

A page enters a notebook through capture, never as the harness's fetch tool returned it. Ask the agent to add the page.
The skill:

1. runs `ragnart capture <url>`, which fetches the page over http or https through the web connector, stores it as
   fetched (an HTML page as `.html`, with no conversion) and puts it in `inbox/` (§2.4.6);
2. when the capture is refused, tells you the refusal and stops; when the captured page is a sign-in wall, tells you
   and does not keep it. A host's own add-on may name a browser route for such a page;
3. otherwise runs `ragnart add inbox/<name>`, which moves the item into `resources/` under a new label, with its page
   origin, and commits.

The harness's fetch tool is for reading a page and for searching; its output is never a resource. The page's provenance
records its URL and the time of its capture. From a shell, a page you saved yourself is added with
`ragnart add <file> --page-url <url> --fetched-at <time>` (§2.6).

A page the agent fetches while capture is on is not added here: it is captured into `inbox/` and waits there until you
keep it, drop it or it expires (§2.4.6).

**A file from an external system.** Material from a system the registry does not crawl (a mail attachment, a chat
download, a document library, a meeting record) is added with `--origin`, one file at a time: save it, as it is, to a
temporary file outside the notebook and outside the operator's folders, then run
`ragnart add <file> --origin <uri> [--parent <uri>] [--title <text>] [--accessed-at <time>]`. The options and refusals
are in §2.6 under `ragnart add`. The skill runs this route when the operator asks for such material.

#### 2.4.3 Web search

Web searches are made by the agent with the harness's own tools, as in any session. Their results
are not stored. Each page the agent then reads with the fetch tool is captured into the inbox while capture is on;
a page worth keeping is kept with `ragnart add inbox/<item>` (§2.4.6), or added as in §2.4.2.

On OpenCode, a web search is either a native `websearch` tool backed by third-party search services (the first use of a provider asks the operator's consent; a `policies` entry with action `websearch.use` denies it, after which the tool is not offered), or a web-search MCP server registered in OpenCode's own configuration; `webfetch` is a separate tool and stays available either way. Which route an instance uses is that instance's own choice, recorded in its external-systems side repository's setup documentation.

**Not built (v0.4c):** `web` as a scope of `/ragnart` (`docs/RAGNART-design.md` §8.1).

#### 2.4.4 Collateral and drafts

Collateral is the operator's. It is material derived from the notebook's resources: a summary, a commented index, a
briefing. Each file in `collateral/` is either written or edited by hand, or promoted from a draft with
`ragnart promote` (below). The agent never writes into `collateral/`. It writes and keeps current the drafts in
`drafts/`, and it runs `ragnart promote` only when you ask it to. After any change, run `ragnart commit`: it indexes
collateral as it indexes resources, with no gate on where a file came from, as `source_type = collateral` with a
`Collateral-<n>` label, so later answers can cite it. The format check below applies to every collateral file that a
commit submits.

The collateral is what `/ragnart ask` reads for overview and enumeration questions (§2.3.2), through
`ragnart collateral show` (§2.6), which shows every collateral file of the notebook together. Each file stands on its own:
its freshness follows the resources it cites, and a second file (a briefing beside the summary) cites its own. Each file
is `uncommitted` when its hash differs from the one in the index, or its outcome is not `indexed`.

##### Collateral format

Every label in a collateral file is a link to its target, so a reader can click through to a source. The checker
(`ragnart collateral check`, and every commit that submits a collateral file) holds the file to these rules:

- **Labels are links.** Every `Resource-<n>` and every `Collateral-<n>` is written as `[Resource-<n>](<target>)`, inline,
  wherever it appears: in the text, in a list, in a table. A bare label, or a label in brackets with no target, is a
  finding. So is a label inside a fenced code block: fences are checked too.
- **Targets.** A resource's target is always its local file: the notebook path of the file relative to the collateral
  file, `../resources/<file>`, whatever its origin. A collateral item's target is its file relative to `collateral/`
  (`summary.md`). A link whose target does not match is a finding (`target does not match provenance`). A path with
  spaces or parentheses is written in the angle form, and percent-encoding is accepted.
- **Origins.** A resource's origin (its page URL or external URI, from `ragnart ls-files --links`) is written after the
  link as ` — <origin>`, outside the link text, when it has one. The checker does not read it. The origin is the primary
  origin (§2.4.1). A collateral written before this rule, whose link targets a page URL, fails its next format check:
  change the link to the local file, `../resources/<file>`.
- **Unknown and removed labels.** A label the notebook does not hold is a finding, and so is a label of a resource
  since removed from the notebook (its label is not reused). Remove the citation or add the resource.
- **The Coverage line.** One plain line per file, `Coverage: Resource-1–Resource-12, Resource-15`, lists the labels the
  file covers, comma-separated. A range is two labels of one kind, lower first, joined by `–`, `-`, `--` or `..`. The line
  is exempt from the link rule, but each label on it is checked. A second `Coverage:` line in the same file is a finding.
- **Coverage findings.** A bold `**Coverage:** …` line is one finding, whose fix is the plain `Coverage:` line (its labels
  are not reported again). A range written with an ellipsis (`Resource-1…Resource-12`) is a finding, because `…` is not a
  range separator: its fix writes the range with `–`.
- **Exempt.** The YAML front matter, from its opening `---` to its closing `---`, and the one plain `Coverage:` line.
  Nothing else is exempt.

The format has no rule that the checker enforces for these, which are conventions of the writing:

- A `Sources:` list in each entry, one `- [Resource-<n>](<target>)` per source, so the sources of a claim are read at a glance.
- The `(inferred)` mark on a statement that the resources do not state in terms.
- Attribution of a claim to its vendor, by name, where the resources give it.

A finding is printed on its own line, with the line number, the offending text, the exact replacement and the reason:

```
line 42: Resource-7 → [Resource-7](../resources/a.md) (bare label: every label is a link)
```

Collateral written by hand gets no `ragnart_label`: that line is written only into a snapshot that `promote` makes (§2.1).
The snapshots are files RAGNART writes itself, so the `ragnart_label:` front matter appears in collateral snapshots and nowhere
else. Resources are never labelled in their files: they are byte-identical copies, and their labels are in the sidecar files
of §2.1.
Collateral that predates this format is not re-checked until a commit submits it again. There is no retroactive fix:
the file is converted by hand where needed.

##### Creating collateral by hand

Write or edit the Markdown file in `collateral/` in the format above, then run `ragnart commit`. A file that fails the
check is refused on its own row, with its findings, and nothing else in the commit waits for it:

```
$ ragnart commit
-  format refused  collateral/briefing.md
  line 4: Resource-9 → (no such resource in this notebook; remove it or add the resource)
  line 5: Resource-1 → [Resource-1](../resources/a.md) (bare label: every label is a link)
commit ACME-Q2: indexed 0, refused 0, failed 0, pending 0, unchanged 4, deleted 0, format refused 1
```

The refused file is left as it is on disk and is not indexed; its previous index entry, if it had one, keeps the old hash,
so the file shows as `uncommitted`. `ragnart commit` exits 1 when a collateral file is refused. `ragnart collateral check`
runs the same check without committing (§2.6).

##### Drafts

`drafts/` holds the agent's working documents, and the operator's own drafts. It is a managed folder beside
`resources/`, `collateral/` and `inbox/`, created by `ragnart init`. Its files are not indexed: `commit` skips them, and
`ragnart status` and `ragnart ls-files` list each one as `not indexed (draft)`. `collateral show` does not read them, and
`/ragnart ask` does not read them unless the operator names one.

A draft is a file of any type the registry supports (the types its parsers accept, D86, D88), under `drafts/`, or a `.url`
that points at a remote item: a remote draft, such as a document co-edited live on a document library. A `.url` draft is
never submitted to a registry, so the target check of a commit never runs on it (D92(a)).

Each item has one target time (D92(b)). For a local file it is the file's modification time. For an item whose target is
external, it is the target's own last-modified time (`target_modified_at`), its version tag where the target has one
(`target_version`), and the time RAGNART last observed it (`observed_at`, internal). The times are recorded in
`.ragnart/index.json`, under the commit lock.

`ragnart observe <path> --modified-at <time> [--version <tag>]` records a target time as the harness read it over MCP.
It applies to a `.url` draft, and to a resource in `resources/` with an external or page origin, or a `.url`. `<time>` is
an ISO-8601 time with a UTC offset, recorded as given and trusted as `add --origin`'s accessed time is; nothing is fetched.
A local draft is refused, since its time is its mtime. `observe` does not move `resources_changed_at`. For a `.url`
resource whose target a connector claims, the result of the next commit that submits it (a new or changed pointer, or
`commit --refresh`) replaces the recorded time (D92(e)).

A draft is shown on the status line in the Drafts row (§2.3.3): the number of drafts, and each draft's file name, with
`fresh`, `stale` or `unknown` and its time (UTC to the minute). A draft is **stale** when the notebook's
`resources_changed_at` is newer than the draft's time, and **fresh** otherwise. The comparison is by instant, in whole
seconds. A remote draft's time is its observed target time; a `.url` draft with none is `unknown`, shown as
`unknown · updated unknown`. With no resource change every draft is fresh. The status is display only: nothing acts on it,
and no index field holds it.

The status of a local draft depends on the file's modification time, not its content. A copy of a local draft made without
preserving its modification time (for example `cp` without `-p`) shows as `fresh`, whatever its content. Editing a local
draft refreshes its time, and so does a promotion onto an existing collateral file (below). A remote draft's time changes
only when its target is observed again.

How the agent edits each kind is set out in the skill (`skills/ragnart/SKILL.md`, "drafts"). A Markdown draft is written
as a file. For a draft of another type, a remote draft, or a non-Markdown collateral item, `ragnart capabilities <path|uri>`
(§2.6) says which operations on it are available on this host, and by which provider. A connector on this host enables an
operation for an item type through its capability entry on the client card (D93), and the harness's native tools enable
read and edit on Markdown and text, the same model. An operation nothing on this host enables is reported as not available
on this host, and the agent then asks the operator how to proceed. A remote draft's URL comes from the operator.

Citations are tracked for Markdown only. The citation links, the format check, cited labels, coverage and collateral
staleness apply to `.md` and `.markdown` files, the files Claude Code reads natively (D92(g)). A draft of another type
cites a resource as `Resource-N`, as a link to the resource's origin when it has one, and nothing tracks that citation.
Extending the citation references to other types is an open item (`docs/Open-issues.md`, "Evaluate how / if to extend
citation references for other file types, e.g. via docling").

##### Promotion: `ragnart promote`

`ragnart promote drafts/<file> [--as <name>] [--replace]` is the only way a draft becomes collateral. The operator runs it.
The agent runs it only when the operator asks it to. It does, in order:

1. Copies the draft's bytes to `collateral/<file>` (or to `collateral/<name>` with `--as`, a file name in `collateral/`, not
   a path; for a draft of a type other than Markdown, the name keeps the draft's suffix). The draft is only read: it is not
   changed, and it keeps evolving. A Markdown copy's front matter gets `ragnart_label: <label>`. A copy of any other type is
   byte for byte, and its label is kept in the index and the provenance only (D92(f), D69(h)).
2. Writes the provenance of the collateral: the draft's path, the MD5 of the bytes copied, and the time of promotion.
3. Commits that one file. The format check applies to a Markdown copy, and every other pending change stays pending.

Any supported type can be promoted. A `.url` draft cannot: the agent downloads a snapshot of its target into `drafts/`
through the harness, and promotes that file.

A promotion is a one-off copy. Once written, the collateral file is the operator's, like any other collateral, and
nothing links it to the draft: the draft's path in the provenance records where the copy came from, and no later command
looks it up. Renaming, editing or deleting the draft changes nothing in the collateral.

A target that already exists is refused unless `--replace` is given. A replaced file keeps its label, so its citations
stay valid. Updating a collateral file from a draft is a promotion onto that file's name with `--replace`: the draft's
own name by default, or `--as <name>` when the draft was renamed or the collateral has another name. The same draft
promoted under another name makes a second, independent collateral file with its own label. A promotion that does not
end as collateral (the format check refuses the snapshot, the registry refuses or fails the file, or its outcome is not
known) is rolled back on disk, in one of two ways:

- A definitive failure (the format check refused the snapshot, or the registry refused or failed the file): every file
  is put back as it was, and the index is restored byte for byte. A promotion to a new file removes the snapshot and its
  provenance; a replacement puts the previous collateral file and its provenance back.
- An ambiguous outcome (the file's row is `pending`, or the commit raised an error in the process, so the registry may hold
  the new bytes): the collateral file and its provenance are put back as above, and the index is left for the next
  `commit`. A replacement's index item is marked pending with its prior hash, so the next commit resubmits the restored
  bytes. A new file's index item stays pending, and the next commit removes its registry key, since the file is gone.

A replacement with bytes that are unchanged submits nothing: the snapshot is the same bytes the collateral already
holds, so the commit counts it as `unchanged 1`. That promotion is the operator's deliberate validation, so it refreshes
the collateral's `validated_at` under the same lock, as `collateral confirm` does: the collateral shows `fresh` again
(§2.4.4, "Fresh and stale collateral"). A changed draft is submitted as usual, and its commit counts it as `indexed`.

`ragnart promote` needs the instance's configuration and the registry, as `commit` does, and takes the commit lock. Its
exit codes, and the text of each refusal, are in §2.6.

##### Fresh and stale collateral

Each collateral item has two signals, reported separately and never merged into one.

- **Fresh or stale** is the item's own state. Each collateral item records when it was last validated. The resources it
  **cites** are the resources its text links to (`[Resource-<n>](<target>)`) and the labels on its `Coverage:` line,
  a range included. An item is **fresh** when no resource it cites has changed, or been removed, since it was validated,
  and **stale** when one has. A resource added, or changed, that the item does not cite never makes it stale. Stale does
  not mean wrong: it means the item is no longer guaranteed to match the resources it cites. The status line names the
  cited resources changed since the item was validated, a removed one as `Resource-<n> (removed)`, up to three of them
  and `+k` for the rest. A bare label, one not written as a link, does not count as cited.

An item is validated by a `ragnart commit` that changes its file and the registry indexes it, by a replacement from an
unchanged draft (above), or by `ragnart collateral confirm` (§2.6). A commit that leaves the file unchanged does not
validate it. A change to a resource the item cites makes it stale until it is validated again, and a change to a resource
it does not cite leaves it fresh. The check is by time, not by content, so a change to a cited resource that the
collateral does not need to reflect still makes the item stale until it is confirmed. A commit advances a collateral's
validation only when every resource it cites was indexed in that commit.

The stale status is advisory. The status line shows it in a dim colour, not a warning colour, and says so
(`stale, advisory`). Nothing regenerates, drops or confirms collateral on its own. Updating a stale item is the
operator's decision: edit the file and commit it, promote a draft over it, or confirm it with `ragnart collateral confirm`.

Citation tracking is Markdown only (D92(g)). A collateral item that is not Markdown records no cited labels, so its
staleness is **not tracked**: `ragnart collateral show` prints `text not shown (not Markdown)`
and `staleness: not tracked` for it, the status line says `not tracked`, and `ragnart collateral confirm` refuses it. Its
state is not reported as fresh.

**Unattended refresh.** After a pull that changes the resources, a scheduled task or an operator's request runs the two
procedures below from the notebook folder, in this order. Neither touches collateral.

**Resource refresh** (the canonical statement the skill follows, `skills/ragnart/SKILL.md`, "resource refresh"):

1. For each resource with an external origin and no `.url`, that no connector claims (`ragnart ls-files --links --json` gives
   its `refresh_uri` as `null`), whose target only the harness can reach, read the target's
   last-modified time over MCP, with its version tag where the system reports one. Where that time is later than the
   `target_modified_at` recorded for the resource, or none is recorded, fetch the target and run `ragnart add --origin
   <uri> <file>` again: the same URI with a changed body is `updated`, in place, under the same label (D84(4)).
   Then, on every check, changed or not, record the time read with `ragnart observe`.
2. Run `ragnart commit --refresh`. It re-fetches, through the connector that claims each origin, every cached resource
   with a `refresh_uri` and every non-cached pointer (the rules in §2.5), and it resubmits every `.url` resource, so the
   registry checks each target. The registry compares each target's modified time and version,
   or the hash of the fetched content when neither is reported: an unchanged target completes with `changed false` and is
   not indexed again; a changed one is indexed, with `changed true`. The commit's result is the recorded target time of a
   `.url` resource.
3. Report what changed. `resources_changed_at` moves only when a target changed (D92(d)), and the status line's Resources
   row shows it. Report each `missing` and `stale` row the command prints, with its reason, as it is printed.

**Cached and non-cached resources (D100).** The commit fetches an origin only on the host where `ragnart commit` runs,
and only through the connector that claims its URI. A refresh never removes
a resource: a failed fetch keeps the last indexed content and reports the resource as `missing` (the origin is gone) or
`stale` (the origin could not be read this time). Removing a resource whose origin is gone is the operator's decision
(`ragnart rm <path>`, or `ragnart drop <path>`). An origin that moved, rather than went: for a cached resource,
`ragnart rm <path>`, then commit, then add it again from the new origin (the label changes); for a non-cached resource, edit
its `resources/<name>.ptr` to hold the new URI and commit (a changed pointer is fetched). A pointer kept anywhere else is
refused, with the reason `a pointer is kept only as resources/<name>.ptr; rename it back or remove it`, and its text is never
uploaded: a `.ptr` under `collateral/`, or a `.ptr` renamed to another suffix in `resources/` whose item is non-cached.
The procedure above covers the agent-only origins, those no connector
claims; the others are the commit's.

A `.url` resource is submitted by a plain `ragnart commit` as any other file: when it is new, when its pointer changed, when
the registry does not hold it, or when its last submission is pending or failed. A `.url` that a plain commit does not
submit keeps its last observed target time, version and `observed_at`, and a refused one is tried again only when its
pointer changes or by `ragnart commit --refresh`. A partial commit and `ragnart add` never re-check a `.url`.

**Drafts refresh** (`skills/ragnart/SKILL.md`, "refresh"):

1. Find the stale drafts by the status line's rule: a draft is stale when the notebook's `resources_changed_at` is newer
   than the draft's time, which is its file's mtime or, for a remote draft, its observed target time. A remote draft with no
   observed time is `unknown`: observe its target first, then compare.
2. For each stale draft, read the changed resources that bear on its topic, and update the draft in the format of the
   collateral (every label a link, for a Markdown draft). Saving a local draft refreshes its time, so it shows `fresh`. When
   no change belongs in a local draft, leave its text as it is and run `touch drafts/<file>` instead. A remote draft's time
   is its target's, so with no change to the target it stays stale.
3. Leave collateral alone: no regeneration, no commit of a collateral file, and no `collateral confirm`. A stale collateral
   item stays stale, advisory, until the operator acts on it. A collateral item that is not Markdown is `not tracked`, not
   stale.

The skill follows these procedures (`skills/ragnart/SKILL.md`, "resource refresh" and "refresh"); this section is their
canonical statement. Because the refresh does not call `collateral confirm`, a scheduled refresh is not blocked by the
auto-mode check on that command (`docs/Open-issues.md`).

`ragnart add collateral/<file>` is refused: a collateral file does not become evidence again (D80).

#### 2.4.5 Referring to other notebooks, sessions and files

| Need | Today | Built |
|---|---|---|
| Use another file | Copy it in with `ragnart add` | Yes |
| Ask across two notebooks | One question: `/ragnart ask --scope name:<other> <question>`; through the API, repeat `scope=` for each | Yes |
| Ask across everything | `/ragnart ask --scope all <question>` | Yes |
| Include another notebook in this one, by reference | — | Dropped (D83): search it instead, `/ragnart ask --notebook <name>` or `/ragnart search @<registry> --scope name:<name>` |
| Include a Claude Code session, by reference | — | Dropped (D83): a session is reached by search, not included; `ragnart add` takes files, folders and pages only |

Nothing is referenced: a session or a notebook that is not in this notebook is reached by search, and what should be
in this notebook is copied in with `ragnart add` (`docs/RAGNART-design.md` §4.5, D83). A forked Claude Code session is
indexed once: a turn that the fork copied from its parent belongs to the session that wrote it, so a search does not
return it twice (NB-6, `docs/RAGNART-design.md` §4.2).

#### 2.4.6 Inbox, capture and note

The inbox is material you have not decided to keep. It is not indexed, and it expires.

**What enters it.** Two things: a web page the agent fetches while capture is on, and any file you put in `inbox/`
by hand. The skill's pages route (§2.4.2) runs `ragnart capture <url>` itself too, and the page then waits in the inbox
until it is kept. Capture is the notebook's `capture` key in `.ragnart/project.toml`; `init` writes `capture = true`, and a
notebook without the key counts as on. Set it to `false` to stop capture. While it is on, the skill has the agent do
every web search and fetch with the harness's own tools, never `curl` or a shell command, so that the capture hook
sees each page. The hook is `skills/ragnart/hooks/capture-hook.sh`, run for each page the fetch tool reads on both harnesses: Claude Code's own `PostToolUse` hook on `WebFetch` runs it directly; the OpenCode plugin (`skills/ragnart/opencode/ragnart.js`) runs the same script on a completed `webfetch` call, translating the event into the hook's stdin shape first, and de-duplicating by session and call id so one call runs the hook at most once across every plugin instance. It runs `ragnart capture <url>` in the background, so a slow fetch never holds up the conversation, and it prints nothing. Its output goes to `.ragnart/capture.log`.

`ragnart capture <url>` fetches the page itself, over http or https only, through the web connector: the connector that claims
the URL, so the `web_connector` hosts and `exclude_hosts` of the registry apply, and a host it excludes is refused. The
page is kept as the connector returned it, raw, with no conversion and no front matter: an HTML page as `.html`, a PDF as
`.pdf`, and any other type in the file-type table (`ragnart types`) as its own type. A type the table does not list is
refused by name. A capture reserves no label and is not indexed.
A second capture of the same URL replaces the item and restarts its expiry. When the item is kept or restored, a re-capture whose bytes are unchanged is `already present` (or `origin added` at a new URL); `updated` means the bytes changed. A raw HTML page is compared by its bytes, so a page that changes on every fetch counts as `updated` each time. Search result lists are not captured:
each page the agent then reads is.

**Expiry.** An inbox item expires `inbox_expiry_days` (default 30, set in `project.toml`) after its capture time; a
file you put there by hand expires 30 days after its modification time. `ragnart ls-files --others`, inside a
notebook, lists the inbox, one line per item, tab separated: its name, its origin (the URI or URL of its primary
origin, empty when it has none) and the date it expires. `ragnart status` counts the items, and the status line shows
`Inbox-<n>` while there are any.

**Keep.** `ragnart add inbox/<item>` moves the item into `resources/` under a new label, with the page origin it was
captured with, then commits. That is the skill's "keep". A kept item is indexed like any added file. A kept page is a cached
resource: `ragnart commit --refresh` fetches its URL again and replaces the copy when the page changed (§2.4.4).

**Drop and restore.** `ragnart drop <path>` sets an inbox item aside. It moves to `.ragnart/dropped/`, with its origins,
its label if it had one, and the time it was dropped. Dropping a resource does the same and then commits, so it
leaves the index at once. A dropped item can be restored within 7 days: `ragnart add .ragnart/dropped/<item>` puts it
back in `resources/` under a new label, since labels are never reused. After 7 days it is deleted.

**Gc.** `ragnart gc` deletes the inbox items past their expiry and the dropped items past their 7 days, with their
sidecars. An item is kept up to its boundary: one exactly 30 days old stays, and it goes a second later. `gc` runs at
the start of every commit, as a best-effort step: a failure is a warning and the commit still runs. It is also a
command of its own. It is not part of the scheduled ingestion run, since a notebook may live on a host without one.
At the same time it trims `.ragnart/capture.log` to its last 256 KiB once the log passes 1 MiB.

**Note.** `ragnart note <file|->` saves something the operator says as a Markdown resource: `<file>` is a `.md`,
`.markdown` or `.txt` file, `-` reads standard input, and the text is UTF-8 and at most 1 MiB. The note goes to
`resources/`, named from its first heading (`<heading-slug>.md`), or `note-<UTC time>.md` when it has none; a name
already taken gets a `-2` suffix. Its origin is the kind `note`, with its creation time. It is then committed, and its
row is printed as `add` prints it.

A note is written **only from the operator's own words, when the operator asks for it**. It is never the agent's
conclusion, a summary of its own, or a line it wrote to itself. Under `strict` grounding an answer rests on the
evidence in the notebook, so a note the agent wrote from its own reasoning would be evidence for its own claim. A note
differs from the other ways material gets in: `add` copies a file the operator already has, keep moves a captured page
in, a draft is the agent's working document and is not indexed until it is promoted (§2.4.4), and a note is the
operator's own words, saved as they are.

Example, in a session on the ACME-Q2 notebook:

> Operator: note that the ACME renewal moves to Q3, as agreed on the call.
>
> Agent: runs `ragnart note -` with exactly that sentence, under a heading, and reports the row it prints.

```
$ printf '%s\n' '# ACME renewal moves to Q3' '' 'As agreed on the call, the ACME renewal moves to Q3.' | ragnart note -
Resource-4  indexed  resources/acme-renewal-moves-to-q3.md
commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0
```

### 2.5 Indexing

Indexing of a notebook happens only when you ask for it.

| Trigger | What happens |
|---|---|
| `ragnart add <path>` | Copies, then commits the notebook. If a commit is already running, the add waits up to 60 seconds for a commit that covers its files, and exits 75 naming the holder when none comes |
| `ragnart add --no-commit <path>` | Copies and labels only. The files wait for the next commit |
| `ragnart add --non-cached <file or URI>…` | Writes one pointer per origin (§2.6, `ragnart add`), then commits, which makes the first fetch of each pointer |
| `ragnart commit` | Compares `resources/` and `collateral/` with `.ragnart/index.json` and the registry's listing; checks the format of the collateral it would submit (§2.4.4); submits new and changed files; removes from the index the files that are gone; waits for each outcome |
| `ragnart commit --refresh` | As `commit`, and first re-fetches every cached resource with a `refresh_uri` and every non-cached pointer through its connector (§2.4.4). Whole-folder only: a commit that covers some files, and `add`, never refresh |
| The scheduled crawl run (on the instance's timer) | Never enters a notebook folder and never changes a notebook's index entries. It publishes each notebook's record, and removes a notebook whose folder is gone |
| The intake worker (every minute) | Applies submitted requests on the registry. A commit waits on it, so a file is indexed about a minute after it is submitted |

What a commit does with each file:

| Case | Action |
|---|---|
| New file (no index entry) | Labelled (`Resource-<n>` or `Collateral-<n>`) and submitted |
| Changed content | Submitted again under the same label |
| Unchanged and indexed | Nothing |
| Refused before, unchanged | Not submitted again until it changes |
| Gone from the folder | Its index entry is deleted at once (no grace period); its label is never reused. The delete is sent once: until the registry has applied it, later commits neither send it again nor count it as deleted again |
| Changed while it was being read | Skipped; the next commit takes it |
| Broken symlink, with a copy indexed | `missing`, reason `the link's target is gone; the last indexed copy is kept`: the copy stays indexed and the command exits 1. A link whose target changed while it was being read is still `skipped` |
| Non-cached pointer, `resources/<name>.ptr` | Fetched through its connector when new, when its pointer changed, when not indexed yet, or at `--refresh`; the bytes fetched are uploaded under the pointer's label, and the pointer file itself is never uploaded. A refused pointer waits for a changed pointer or `--refresh`, as a `.url` does |
| Cached resource with a `refresh_uri` | Re-fetched at `commit --refresh` only (below); otherwise nothing |
| Collateral, new or changed, that fails the format check | Refused on its own row with its findings, not submitted; the other files go on; the command exits 1 |
| `drafts/` and `inbox/` | Not read, not indexed. `status` and `ls-files` list the drafts as `not indexed (draft)`; `ls-files --others` lists the inbox (§2.4.6) |
| `ragnart gc`, at the start of a commit | Deletes the expired inbox items and the dropped items past their grace period (§2.4.6). It changes no index |

Each file ends with one outcome:

| Outcome | Meaning | Exit code |
|---|---|---|
| `indexed` | In the index, with its chunks. A completion with no chunks (no text was extracted, for example a `.url` whose page is rendered by script) is `indexed` too, and `status` shows it as `indexed (empty: no text was extracted)` | 0 |
| `refused` | An admission rule rejected it (for example, a binary file); the reason is shown | 1 |
| `failed` | Parsing or embedding failed. A file the registry cannot convert within its memory budget is `failed` too, with an `unprocessable:` reason (D88) | 1 |
| `pending` | The wait ended before the registry finished. Each `ragnart commit` run does one status check, so the row may need `ragnart commit` run again more than once until it is no longer pending | 0 |
| `missing` | The origin of a resource is gone: a 404 or 410, a name that does not resolve, or a file that no longer exists. The last indexed copy stays; the row shows the reason | 1 |
| `stale` | The origin could not be read this time: access denied, a transient error, a size or a multi-part origin the connector refuses, or an origin that now delivers another file type. The last indexed copy stays, and the next `commit --refresh` tries again | 0 |

A failed fetch keeps the last indexed content (D100). Where the resource has no copy yet (a pointer whose first fetch
fails), its outcome is `failed`, with the reason `origin gone: …` or `origin not fetched: …`, and the next commit tries
again. The rows of a resource whose origin could not be fetched, by surface:

| Surface | `missing` | `stale` | First fetch failed (no copy yet) |
|---|---|---|---|
| `commit`, `add`, `commit --refresh` | row, exit 1 | row, exit 0 | `failed`, exit 1 |
| `status` | row (outcome `missing`), exit 0 | row (outcome `stale`), exit 0 | `failed` row, exit 0 |
| `ls-files` | the same as `status`, exit 0 | the same, exit 0 | the same, exit 0 |
| `fsck` | finding, exit 1 | finding, exit 1 | the `failed` row is already shown |

At `commit --refresh`, a cached resource whose origin fetches again is handled as follows: unchanged, its copy stays and only
its fetch time moves, with nothing uploaded; changed with the same file type, the copy is replaced under the same label
and indexed again (`resources_changed_at` moves, as for any changed file); changed to another file type, the copy is kept
and the resource is `stale`, with the reason `the origin now delivers a <type> file but the copy is <type>; re-add it to
replace it`. A legacy resource (one added before modes existed, with no mode recorded) is never re-fetched, and nor is a
resource whose origin is a file in `inbox/`, `.ragnart/dropped/` or a temporary folder.

Inside a notebook, a file you put in `resources/`, `collateral/` or `drafts/` is material, whatever its name, unless
a `.ragignore` beside it excludes it (`ragnart rm` writes that rule). Some files are never material: the built-in
transient-file patterns `~$*` (Word lock files), `._*` (AppleDouble companions), `.~lock.*#` (LibreOffice lock files),
`.DS_Store`, `Thumbs.db` and `desktop.ini` are skipped by every notebook walker (the crawl applies them too), and `add`
refuses one named on the command line. A `!` line in a `.ragignore` re-includes a file they match. Admission rules (size,
type, binary content) still apply.

Labels are permanent: a file keeps its label while it stays at its path; a file renamed within its content folder keeps
its label when its content hash matches one-to-one in the same commit (`ragnart mv`, D81); any other renamed file is a
new
file with a new label; numbers are never reused, and gaps are normal. A rename or move keeps the file's timestamps, so
collateral that cites it stays fresh.
(`docs/RAGNART-design.md` §14 D47).

An add that arrives while a commit of its notebook runs waits up to 60 seconds for a commit that covers its files,
so a run of quick adds costs at most two commits. A `commit` does not wait: it exits 75 at once, naming the holder.
**Not built:** a priority lane for interactive submissions.

#### Removing, renaming and moving

| Action | Today |
|---|---|
| Remove a file | Delete it from `resources/` or `collateral/`, then `ragnart commit`. To stop indexing it and keep it on disk, `ragnart rm <path>`, then `ragnart commit`. To set it aside and keep the option to restore it for 7 days, `ragnart drop <path>`, which commits a resource (§2.4.6) |
| Remove a notebook | Delete its folder. The next crawl run removes its record and deletes its index entries |
| Rename or move a notebook on the same host | The next crawl run, or the first `ragnart commit` in the new folder, finds it at the new path by its `id` and updates its record. The index entries keep their keys, so a folder move rewrites nothing and re-embeds nothing (`ragnart mv` does the move and that commit) |
| Copy a notebook folder | The copy is refused with an ERROR in the crawl run's log and is not indexed; the original keeps its id. A `commit`, `add` (with its commit) or `promote` run in the copy is refused before anything is submitted, naming the registered path; the original's record is not taken over |
| Move a file within `resources/` or `collateral/` | `ragnart mv <src> <dst>`: moves it and commits; the label is kept when the content hash matches one-to-one. Within one filesystem (EXDEV refused, NB-13). Refused while the notebook holds a change outside the move (see the row below) |
| Rename a draft | `ragnart mv drafts/<old> drafts/<new>`: renamed within `drafts/`, its target-time record follows it; no commit. A move from `drafts/` to a content folder is refused (promote the draft instead) |
| Move a notebook folder | `ragnart mv <folder> <dst>`: moves the folder and commits, then prints the project-memory hand step (only when the memory folder exists). A `<dst>` inside the folder is one move and one commit. Within one filesystem (EXDEV refused, NB-13). With no change outside the move, the commit publishes the record only (no file is submitted or deleted). There is no `ragnart repair` (D81) |
| Rename a notebook | `ragnart mv <folder> --name <new>` renames it in place, or `ragnart mv <folder> <dst> --name <new>` moves and renames; the name is the flag's value only, and it rewrites the `name` key of `project.toml` (D2b). A name the registry refuses is put back and the move undone. The scope term becomes `name:<new>`. With no change outside the move, the commit publishes the record only |
| A move while the notebook has other pending changes | Refused, nothing moved, nothing committed: `ragnart: refused: <n> uncommitted change(s) outside this move: <paths>; run ragnart commit first, or pass --commit-all; nothing was moved`. A change is a new, changed or vanished file under `resources/` or `collateral/` (D98). Run `ragnart commit` first, or pass `--commit-all` to commit those changes with the move. A draft move is not affected |

`ragnart rm <path>` stops indexing a file or a folder of a content folder by appending its rule to the `.ragignore`
beside it; it deletes nothing, and the file stays on disk. `ragnart fsck` reports what does not agree in the notebook,
in eight checks, and a draft target-time record whose file is gone, with one line each and its fix, and changes nothing; it exits 1 when it has findings. The marker guards
keep the index right when the marker of a notebook folder is damaged: a malformed marker keeps the last good record,
and a missing one is removed from the index after 24 hours.

Notebook-specific tools and notes live with the notebook, not under `~/`: scripts and skills in the notebook's own
harness folder (`<notebook>/.claude/` in Claude Code, `<notebook>/.opencode/` in OpenCode), written with paths
relative to the notebook folder, and what they are for in the harness's project memory. RAGNART never indexes anything
in a notebook outside `resources/` and `collateral/`. Scratch files go under `/tmp`.

What a rename, move or copy of a notebook folder carries, and what it needs by hand:

| Part | Rename or move | Copy |
|---|---|---|
| `resources/`, `collateral/`, `drafts/`, `.ragnart/`, the harness folder | Carried | Carried |
| The registry record | The next crawl run, or the first `ragnart commit` in the new folder, moves it to the new path | Refused as a copy; make the copy its own notebook with `ragnart init <name> --dir <dir> --from <notebook>` (a fork, with a new id) |
| The harness's project memory (Claude Code: `~/.claude/projects/<name derived from the path>/memory/`) | Not carried: `ragnart mv` prints the hand step, the move of that folder to the name derived from the new path; ragnart never touches `~/.claude` | Not carried: copy it if wanted |
| Session-only scheduled jobs | Not carried: sessions restart in the new folder; recreate them | None |
| Absolute paths in tools, prompts or drafts | Break; write them relative to the notebook folder (the citations of answers and drafts are already relative) | Point at the original |

### 2.6 Command reference: notebooks

The commands that create, read and index a notebook. They need the instance's configuration
(`RAGNART_CONFIG` or `--config`), except `ragnart where` and `ragnart collateral show` without a name, `ragnart collateral check`, `ragnart collateral confirm` and `ragnart ls-files --links`, which read the notebook folder only. `ragnart where <name>` and `ragnart collateral show --notebook <name>` read the client card and this host's configuration (§1.1, §2.6). `ragnart promote` needs the configuration, as `commit` does. They run on the notebook's index registry host.

`ragnart` (the CLI):

| Command | Does | Writes |
|---|---|---|
| `ragnart init <name> (--dir <dir> \| --folder <path>) [--from <notebook>] [--with-drafts] [--with-collateral]` | Creates the notebook folder `<dir>/<name>` (`--dir`) or exactly `<path>` (`--folder`, whose parent must exist) and publishes it; with `--from`, forks a notebook (new id, copied resources and labels) | Yes |
| `ragnart add [--non-cached] <path>…` | Copies files or folders into `resources/`, then commits; `add --non-cached <file or URI>…` keeps a pointer to each origin instead of a copy (below); `add inbox/<item>` keeps a captured item and `add .ragnart/dropped/<item>` restores a dropped one | Yes |
| `ragnart capture <url>` | Fetches a web page through the web connector and stores it as fetched (an HTML page stays `.html`), into `inbox/`, with no label and no commit (§2.4.6) | Yes (`inbox/`, `.ragnart/inbox/`) |
| `ragnart drop <path>` | Sets an inbox item, or a resource, aside in `.ragnart/dropped/`; a resource is committed (§2.4.6) | Yes |
| `ragnart gc` | Deletes the expired inbox items and the dropped items past their grace period; also runs at the start of every commit (§2.4.6) | Yes |
| `ragnart note <file\|->` | Saves the operator's own words as a Markdown resource in `resources/`, then commits (§2.4.6) | Yes |
| `ragnart commit [--refresh]` | Indexes the notebook's new and changed files; refuses a collateral file that fails the format check, on its own row; fetches each non-cached pointer through its connector when it is new or changed; submits a `.url` resource as it submits any file (new, changed, or missing from the registry, or pending or failed), and records the result's target time (§2.4.4). `--refresh` (whole folder only) also re-fetches every cached resource with a `refresh_uri` and every non-cached pointer, and resubmits every `.url` resource so the registry checks each target again; a failed fetch keeps the last copy and reports `missing` or `stale` (§2.5). A partial commit (`only`) fetches a pointer it names only when that pointer needs it, and never refreshes (`--refresh` is whole-folder only) | Yes |
| `ragnart observe <path> --modified-at <time> [--version <tag>]` | Records a target's last-modified time (and its version tag) as the harness read it, for a `.url` draft (`drafts/<file>.url`) or a resource in `resources/` with an external or page origin, or a `.url`; fetches nothing, does not move `resources_changed_at`. A local draft and a resource with neither origin are refused (exit 1); exit 75 when the commit lock is held (§2.4.4) | Yes (`index.json`) |
| `ragnart capabilities <path\|uri> [--json]` | For one local file, `.url` shortcut or URI, prints each operation (`read`, `edit`, `live_edit`, `render`, `fetch`, `observe`) as available, with the provider that enables it, or as not available on this host. A `cli` provider is checked on PATH, a `skill` provider by its folder, and an `mcp` provider is not checked (reported available). For a URI it also prints the connector that claims it and that connector's `multi_part` flag (`yes` or `no`; the flag is declared in the configuration or the card, and a multi-part fetch is refused until fragments are built, D100). The connectors are the registry configuration's, when one resolves (`--config`, `RAGNART_CONFIG`, or `~/.ragnart/config-path`), merged with the client card's; the capability entries come from the card. An item's type comes from its connector's `item_type` hook, else the path's extension (for the web connector, `html`); a non-web connector's item with no type is of unknown type. Without a configuration and a card, only the native tools and the web connector's default hosts apply. Exit 1 when the input is neither an existing file nor a URI, or no connector claims the URI (D93) | No |
| `ragnart types [--json] [--registry <name>] [--config PATH]` | Lists each file type the core knows: its parser; whether this host's registry policy accepts it (the registry's `rag.scanner.include_extensions`, from the configuration, or from `/v1/info` of `--registry`; `not known` when neither resolves); the connector whose capability entries name it, or `none declared`; and the operations this host's capabilities enable for it. The capability is the core's table (`ragnart/schema.py`, `FILE_TYPES`); the policy is the registry's | No |
| `ragnart mv <src> <dst> [--name <new>] [--commit-all]` | Moves a file within its content folder, or the notebook folder (and renames it with `--name`), then commits; refused while another change is pending unless `--commit-all` (D98); for a folder, prints the project-memory hand step; a draft under `drafts/` is renamed within `drafts/` with no commit (prints `(draft)`) | Yes (not for a draft) |
| `ragnart rm <path>` | Stops indexing a file or folder of a content folder: appends its rule to the `.ragignore` beside it; deletes nothing | Yes (`.ragignore`) |
| `ragnart fsck` | Reports what does not agree in the notebook: eight checks (check 8: a resource whose origin could not be fetched, `missing` or `stale`), and a draft target-time record whose file is gone, one line each with its fix; check 6 compares the registry's item count with the indexed items whose chunk count is not 0 (an empty completion has none in the registry); changes nothing | No |
| `ragnart promote drafts/<file> [--as <name>] [--replace]` | Makes a draft of any supported type (not a `.url`) into collateral: a snapshot in `collateral/`, with its provenance, committed as that one file | Yes |
| `ragnart where [<name>] [@<registry>] [--json]` | Names the notebook the working directory is in, or the notebook called `<name>` on a registry: its folder (on this host), its index registry, its scope, this host's registry and its grounding; `--json` prints them as one object | No |
| `ragnart collateral show [<label-or-path>] [--notebook <name>]` | Prints the collateral items (all, or the one named): each item's committed state and its fresh or stale state (`staleness: not tracked` for a non-Markdown item, whose text is not shown); `--notebook` reads the named notebook on this host's registry, from any folder | No |
| `ragnart collateral check [<label-or-path>]` | Checks the links of the collateral: every file, or the one named; prints each finding (exit 1) | No |
| `ragnart collateral confirm <label-or-path>` | Resets one committed collateral item to fresh after its resources changed, and names those resources; refused for a non-Markdown item | Yes (`index.json`) |
| `ragnart status` | Inside a notebook: the files not indexed, each indexed file with no chunks as `indexed (empty: no text was extracted)`, a resource whose origin could not be fetched as `missing` or `stale` (§2.5), and a count line that gains `missing N` and `stale N` when there are any. Elsewhere: queue and index counts | No |
| `ragnart ls-files` | Inside a notebook: its files. Elsewhere: indexed filesystem files | No |
| `ragnart ls-files --links [--json]` | Inside a notebook: each resource's label, path and openable URL (empty when it has none; a file added from this host gives the file URI of its path); `--json` prints one object per line with the identity and every origin, and the mode (`cache`: `cached`, `non_cached`, or `null` for a legacy resource) and `refresh_uri` (`null` when none) | No |
| `ragnart origin <label> (--add <uri> [--primary] \| --remove <uri> \| --primary <uri> \| --update <uri>) [--parent <uri>] [--title] [--accessed-at]` | Adds, removes, makes primary or updates the fields (`--title`, `--parent`, `--accessed-at`) of one external origin of a resource (D97); `--remove` and `--primary` also name a path origin by its file URI; the provenance only, under the commit lock; the last origin is never removed; a resource with no origin takes its first one with `--add` | Provenance file |
| `ragnart migrate-origins --map <file> [--apply]` | Rewrites the external origins of this host's notebooks (crawl roots and the registries' notebooks on this host) from the old form to the `<connector>+<url>` form, as the TSV map (`old<TAB>new` per line) gives them (D97); dry-run unless `--apply`; provenance files only, each notebook under its commit lock; a collision is reported and skipped, and any collision, locked notebook or unreadable provenance file exits 1 | Provenance files, with `--apply` |
| `ragnart check-ignore <path>…` | Which `.ragignore` rule excludes each path | No |

Exit codes: 0 success; 1 a file was refused or failed, or the command was refused (the reason is
printed); `fsck` exits 1 when it has findings; 75 another commit of the same notebook holds its lock (the holder is
printed; an `add` waits up to 60 seconds first, §2.5);
128 a fatal error: an unreadable configuration, a path outside every configured root, a database
that cannot be opened.

#### `ragnart init <name> --dir <dir>`

```
$ ragnart init ACME-Q2 --dir ~/Notebooks
notebook ACME-Q2 created at <dir>/ACME-Q2 and published to the registry
id: <id>
owner: <owner>
index registry: <registry>
grounding: strict
capture: on
```

The message is followed by the notebook's id, its owner, its index registry, its grounding and its capture, one line each.
The grounding and the capture are read back from the new `project.toml`; `capture` is `on` or `off`. When the registry
could not be reached, the first line reads `notebook ACME-Q2 created at <folder>; record not published (the registry was
unreachable), the next commit publishes it`.

`--dir` and `--folder` are exclusive, and one of them is required (exit 2 otherwise). `--dir` must exist and be a
directory; a relative one is resolved against the working directory. `--folder <path>` is the notebook folder itself: its
parent must exist and `<path>` must not. Refused (exit 1, nothing created): a name with `/` or `:`; an existing folder, or
a `--dir` that does not exist or is not a directory, or a `--folder` whose parent does not exist; a folder under a denied real path of the registry's filesystem source (D59); an owner that cannot be decided
(a folder outside every crawl root, when `ragnart.yaml` does not list exactly one user); a registry that has no
`registry.name`; a name another notebook holds.

#### `ragnart init <name> --folder <path>`

```
$ ragnart init ACME-Q2 --folder ~/Notebooks/q2
notebook ACME-Q2 created at ~/Notebooks/q2 and published to the registry
```

The folder is `<path>`, not `<path>/ACME-Q2`; the rest of the output is the same as for `--dir`.

#### `ragnart init <name> --dir <dir> --from <notebook>`

```
$ ragnart init ACME-Q3 --dir ~/Notebooks --from ACME-Q2
notebook ACME-Q3 created at <dir>/ACME-Q3, forked from ACME-Q2 at <dir>/ACME-Q2 and published to the registry
id: <new id>
owner: <owner>
index registry: <registry>
grounding: strict
capture: on
copied: 2 resources
commit ACME-Q3: indexed 2, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0
```

`<notebook>` is the source's folder, or its name on this host's registry (a name is resolved as `ragnart where <name>`
does, and its folder must be on this host). The fork is a new notebook with a new `id` and its own folder, created as
`init` creates one. It copies the source's resources byte-identical with their provenance, and its settings and tags
(`project.toml`, with the new name and id; the `scope` key too). It carries the source's labels and counters, so its
new resources number after the highest copied label. The files it copies are exactly those the source's commit lists
(a file a `.ragignore` in the source's `resources/` or `collateral/` excludes is not copied, and no `.ragignore` file
is).
The inbox and `.claude/` are never copied. Drafts and collateral are copied only with `--with-drafts` and
`--with-collateral`; `copied:` names what was copied (`2 resources, 1 draft, 3 collateral items`). The fork is committed
under its new id: its first line of output says where it was forked from, and the commit's lines follow `copied:`.

Refused (exit 1, nothing created): `--with-drafts` or `--with-collateral` without `--from`; a source that is not a
notebook (`<folder> has no readable .ragnart/project.toml; init --from needs a notebook`); a name that is not found on
the
registry (`the source notebook 'X' was not found on registry <registry>`), or found but whose folder is not on this host
(`the source notebook 'X' is not on this host; init --from needs a local folder`); a source whose index belongs to
another
registry than this host's; a source whose files cannot be listed completely (a copied folder is missing, or a
`.ragignore`
cannot be read), so nothing was copied. The source is only read: it is never changed.

#### `ragnart add [--no-commit] [--page-url URL --fetched-at TIME | --origin URI [--parent URI] [--title TEXT] [--accessed-at TIME] | --non-cached] <path>…`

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
| `--origin URI` | The file is taken from the external system named by URI, `<scheme>://<collection>/<native id>` (one file only; exclusive with `--page-url`) |
| `--parent URI` | The URI of the item the file belongs to (with `--origin` only) |
| `--title TEXT` | The file's title in the external system (with `--origin` only) |
| `--accessed-at TIME` | When the file was read from the external system, ISO-8601 with a UTC offset (with `--origin` only; default: the time of the add) |
| `--primary` | With `--origin` only: makes the URI the primary origin of the resource the file matches, whether the URI is new or already recorded (§2.4.1) |
| `--non-cached` | Keeps a pointer to each origin instead of a copy. Each `<path>` is a file (kept as its file URI) or a URI (`<scheme>://…`) that a connector claims. Cached is the default. Exclusive with `--origin`, `--page-url`, `--fetched-at`, `--parent`, `--primary` and `--url`; `--title` and `--accessed-at` go with it. See below |

**Cached and non-cached (D100).** A resource's mode is chosen when it is added. A **cached** resource keeps a copy of its
origin's bytes in `resources/`; `commit --refresh` re-fetches the origin and replaces the copy when it changed. A
**non-cached** resource keeps no copy: `resources/<name>.ptr` holds the origin's URI on one line (`#` comment lines and
blank lines are ignored), and each commit fetches the origin through its connector when the pointer is new or changed,
and each `commit --refresh` fetches it again. The bytes fetched are what the registry indexes, under the pointer's label,
with the file type the fetch returned.

- **Naming.** A file's pointer is named by the file's name with `.ptr` added (`Notes.docx.ptr`); a URI's is the URI's slug
  (as a capture names its page) with `.ptr`. A name in use takes the `-2` suffix before `.ptr`.
- **Refusals**, each printed as `ragnart: refused: …` with exit 1, and nothing is added:
  - a folder: `--non-cached takes files and URIs, one pointer per origin`;
  - a file in `inbox/`, `.ragnart/dropped/`, or a temporary folder (`/tmp`, `$TMPDIR`, the system temporary folder):
    `<file> is in <where>/, which does not last; add it cached (without --non-cached)`, or `is in a temporary folder, which
    does not last; add it cached (without --non-cached)`;
  - a file inside the notebook: `<file> overlaps the notebook folder <root>; add takes files from outside the notebook`;
  - a name the built-in ignore patterns match: `<file> matches the built-in ignore pattern '<pattern>'; nothing was added`;
  - a URI no connector claims: `unsupported item type: no connector claims <uri>`;
  - a file that does not exist: `<path> does not exist`;
  - a file the notebook's registry does not admit is refused as a plain add refuses it.
- **Already held.** A URI the notebook already has (as a resource's origin) gives `already present`, and the row names the
  resource. To change a resource's mode, remove it (`ragnart rm <path>`, then `ragnart commit`) and add it again in the
  other mode: the label changes, since a label is never reused. `ragnart cache <label> on|off` is not built (D100).
- **Outside a notebook**, `add --non-cached` is a usage error (exit 2): `--non-cached goes only inside a notebook`.
- **Multi-part origins.** A URI whose connector returns several fragments (a mail with its attachments, a message with its
  files) is not fetched: the commit reports it with the reason `origin not fetched: multi-part origins are not built yet:
  <uri> returned N fragments`. Splitting such an origin into a resource per fragment is the next session's work (D100; `docs/Open-issues.md`).
- **The commit.** `add --non-cached` writes the pointers and, unless `--no-commit`, commits them, and the commit does the
  first fetch. A pointer whose first fetch fails is `failed` (exit 1) with the reason `origin gone: …` or `origin not
  fetched: …`; its pointer stays, and each later commit tries again.

`add <file>` and a folder add keep reading the local file in place, with no connector: only a pointer's origin is fetched
through a connector.

`--origin` admits one file of any format, binary included, from outside every crawl root. The URI is checked for
shape only and is never resolved. Its scheme must be on the registry's `external_origins.schemes` list in
`ragnart.yaml`; the scheme is compared lowercased, and `https` gets no exemption. The key is absent by default, and an
absent, null or empty list accepts no scheme. The provenance records the origin as kind `external`: the URI, `parent`,
`title` and `accessed_at`, each null when not given. A denied real path is refused on the `--origin` route as on any
other. Another registry's crawl roots are kept out by listing them in the `deny_real_paths` of the sources in the
registry's configuration (D59); each instance's deny paths are its own. The refusals, verbatim:

- `ragnart: refused: origin scheme '<scheme>' is not in this registry's external_origins.schemes (allowed: <list>)` (`none` when the list is empty)
- `ragnart: refused: --origin '<uri>' is not a URI of the form <scheme>://...`
- `ragnart: refused: --parent '<uri>' is not a URI of the form <scheme>://...`

Each is printed once, on stderr, with exit 1.

Other argument errors refuse the whole `add` before anything is copied: `--origin` with `--page-url`; `--parent`,
`--title` or `--accessed-at` without `--origin`; `--origin` with more than one path, or with a path that is not a file.

Outside a notebook, `ragnart add --origin <uri> [file]` is not this command: it submits to a registry of the client
card, with no notebook, project or local copy (§1.10, D90). `ragnart remove --origin <uri>` is the matching removal;
`ragnart rm` stays the notebook's own verb.

`--origin` on a file that is already present (the same bytes are already in `resources/` under the file's name) does not
drop the origin. The copy keeps its label and its file is not touched; only its provenance changes, and the output
line names the case:

The outcome of each file is one of five words, the first column after its label. A file that matches a resource already
in the notebook is reported against that resource's label, with the reason that names it:

- `indexed`: a new copy, committed (`pending` with `--no-commit`, and `pending` while the registry works; the commit
  line gives the final outcome).
- `already present`: the same URI and the same bytes, or for a text file the same normalised text (for a capture made before
  raw capture, its front matter is ignored), or the same bytes with no URI given. Nothing changes, unless
  `--primary` makes a recorded URI the primary origin, which is then reported as `already present` with the reason
  `now the primary origin of <label>`.
- `origin added`: the same bytes (or the same normalised text) as a resource, under a URI the resource does not yet
  have. The URI becomes a further origin of that resource, with its file untouched. The reason names the resource:
  `same bytes as Resource-2 (resources/<file>)`.
- `updated`: the same URI as a resource, with new bytes. When the new file has the same extension as the resource's
  file, it replaces that file in place, atomically, and keeps its label; the commit re-indexes it. When the extension
  differs (a type change, such as `.md` to `.txt`), the new file is written under its own name, the old file is removed
  in the same commit, and the label, origins and provenance are kept. The line's path is the new file, and its reason
  names the old one: `same URI as Resource-1 (resources/a.md)`. A type change is refused when another item already
  holds the new path (`<rel> (<label>) already holds that path; nothing was changed`). Either way collateral citing the
  resource becomes stale, and the time of this read is recorded on the matched origin (`accessed_at` for an external
  origin, `fetched_at` for a page); its `added_at` is kept.
- `updated`, restoring an orphan: a provenance entry with no file and no index item (§2.6 `status`) is restored when its
  origin is added again. The file goes under the orphan's own label, not a new one, and the reason reads
  `restored <label> from its provenance; its file was missing at <path>`. When another item holds the entry's recorded
  path, the entry is not restored: the file is added as for an unknown file (by its bytes, or as a new resource), and
  the entry stays for `status` and `fsck` to report.
- `refused`: a name that another, different file holds, with no URI to match it by. Its reason is
  `resources/<file> (<label>) already holds different content; nothing was replaced`; nothing changes. A file that is
  a folder, or a provenance entry that cannot be read, is refused the same way (exit 1). A file whose name differs from
  an existing file's name only in case is refused too, since a case-insensitive filesystem would hold both as one: its
  reason is `<rel> differs only in case from <existing rel> (<label>); nothing was added`, and the existing file is
  named as it is on disk. This refusal applies only when no existing resource already matches the new file by URI,
  bytes or normalised text; a file with identical bytes under a case-different name is `already present` under the
  existing label. Core never takes two paths that differ in case for one item; the operator or the notebook's
  tools decide, and the file is added again under the existing URI.

URI identity (the same URI as a resource) follows RFC 3986, section on case normalisation (design D85): the scheme is
compared case-insensitively; the host is compared case-insensitively for http and https only, since those hosts are DNS
names; the authority of any other scheme is an opaque id and is compared as given; the path, query and fragment are
compared case-sensitively. A URI is stored and shown as it was given. A URI that differs from another only in the case of
its path is a different URI. A file whose name differs only in case from an existing file's is refused (`refused`
above) only when no resource already matches it by URI, bytes or normalised text.

With `add`, the origin is written as an external origin (kind `external`) when a `--origin` is given; a file whose
primary origin is a path, a draft or a note gains the URI as its primary origin, without `--primary`; a page or an
external primary stays, unless `--primary` says otherwise. `ragnart ls-files --links` shows
the primary origin; the others are kept in the provenance, and citations use the primary.

A provenance file that cannot be read is refused the same way and left as it is. A file in `resources/` that is not
indexed is refused too, since it has no label to record against. Provenance is not sent to the registry: the add's
commit runs as for any add (unless `--no-commit`) and submits the copy only when its content is not yet there.

A path inside the notebook itself is refused. The file of an `add --page-url` is a saved page, which belongs to no
registry: it is admitted from anywhere, a temporary file included, except under a denied real path of the filesystem
source. Any other file that the notebook's index registry does not admit
is refused, and nothing is copied. Its row names the file by its own path (the file the operator gave, not a copy in
`resources/`), and its reason names the registry and the cause, and says that the file cannot be added to this notebook.
A file of another registry is refused, and nothing is referenced (D83). The other files of the same `add` go on. `add`
also refuses a notebook whose index
belongs to another registry than the host's `registry.name`.

#### `ragnart capture <url>`

```
$ ragnart capture https://example.org/zorblax
captured https://example.org/zorblax -> inbox/zorblax.html (html, 14210 bytes)
captured https://example.org/pricing -> inbox/pricing.html (html, 9120 bytes); already a resource: Resource-2
```

- Fetches over http and https only, through the web connector that claims the URL, so the registry's `web_connector`
  `hosts` and `exclude_hosts` apply (a host it excludes is refused as `unsupported item type: no connector claims <url>`).
  The fetch has a timeout, a size limit checked while the body arrives, and the RAGNART User-Agent. Each redirect is
  checked, and a non-2xx status is refused. The bytes are kept as the connector returned them: no conversion, no front
  matter. A type the file-type table lists (`ragnart types`) is kept as its own type, and any other type is refused by
  name.
- Writes `inbox/<name>`, the raw bytes, where `<name>` is the URL's slug with the suffix of its file type, and its sidecar
  `.ragnart/inbox/<name>.json` (the page origin, the title and the capture time). The title is the HTML title of an HTML
  page, else none. No label is reserved, no index item is made, and nothing is committed. A capture of a URL already in
  the inbox replaces it and restarts its expiry; a name in use by another item takes a `-2` suffix.
- The line ends `; already a resource: <label>` when the URL is already a resource of the notebook; the page is still
  captured.
- Exit 0 when captured. Exit 1 for a refusal or a failed fetch, with the reason on stderr; exit 75 when another commit
  of the notebook holds its lock. Under the capture hook, the output goes to `.ragnart/capture.log`.

#### `ragnart drop <path>`

```
$ ragnart drop inbox/zorblax.md
dropped inbox/zorblax.md -> .ragnart/dropped/zorblax.md

$ ragnart drop resources/pricing.md
dropped resources/pricing.md -> .ragnart/dropped/pricing.md (Resource-3)
commit ACME-Q2: indexed 0, refused 0, failed 0, pending 0, unchanged 0, deleted 1
```

- An inbox item moves to `.ragnart/dropped/` with its sidecar; nothing is committed, since it was never indexed.
- A resource moves the same way, its label is kept in the dropped sidecar, its provenance entry leaves
  `.ragnart/provenance/`, and the drop commits, so it leaves the index at once.
- Restore within 7 days: `ragnart add .ragnart/dropped/<name>`, which puts the file back in `resources/` under a new
  label. After 7 days `ragnart gc` deletes it.
- Refused, with nothing moved: a folder; a name that ends in `.json`; a path that is neither an inbox item nor a resource;
  a dropped item of the same name already held.
- Exit 0, or 1 when the commit of a resource did not complete cleanly; 75 when another commit holds the lock.

#### `ragnart gc`

```
$ ragnart gc
gc: removed 2 inbox item(s) and 1 dropped item(s)
```

- Removes an inbox item once its capture time (or, for an item with no sidecar, its modification time) is more than
  `inbox_expiry_days` days (default 30) old, and a dropped item more than 7 days after it was dropped. The boundary is
  kept: an item exactly that old stays, and goes the next second. Sidecars go with their items.
- Runs at the start of every commit, as a best-effort step: a failure is a warning, and the commit runs anyway. Its
  command takes the commit lock, so it exits 75 when another commit holds it.
- Trims `.ragnart/capture.log` to its last 256 KiB once it is more than 1 MiB, cut at a line.
- Changes no index: an inbox item is never indexed, and a drop has already committed.

#### `ragnart note <file|->`

```
$ printf '%s\n' '# ACME renewal moves to Q3' '' 'As agreed on the call, the ACME renewal moves to Q3.' | ragnart note -
Resource-4  indexed  resources/acme-renewal-moves-to-q3.md
commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0
```

- `<file>` is a Markdown or plain text file (`.md`, `.markdown` or `.txt`); `-` reads standard input. At most 1 MiB, in
  UTF-8. Anything else is refused and nothing is added.
- The name comes from the first heading (its slug, `.md`), or `note-<UTC time>.md` when there is none; a name in use gets
  a `-2` suffix. Its origin is the kind `note`, with the time it was created.
- The rows are printed as `add` prints them, and the notebook is committed. The rule for writing a note is in §2.4.6.

#### `ragnart commit`

```
$ ragnart commit
Resource-3  indexed  resources/~$hand-placed.md
Resource-4  refused  resources/refuse-nul.md  [binary: NUL byte in first 8KB]
-  removed  resources/old-draft.md
commit ACME-Q2: indexed 1, refused 1, failed 0, pending 0, unchanged 2, deleted 1, format refused 0
```

A collateral file that fails the format check (§2.4.4) is refused on its own row, which names the file, and its findings
follow, one indented line each, as `line <n>: <text> → <fix> (<reason>)`. The other files go on. The summary counts the
refused collateral as `format refused`, and the command exits 1 when any file is refused:

```
$ ragnart commit
-  format refused  collateral/briefing.md
  line 4: Resource-9 → (no such resource in this notebook; remove it or add the resource)
  line 5: Resource-1 → [Resource-1](../resources/a.md) (bare label: every label is a link)
  line 6: [Resource-3](../resources/a.md) → [Resource-3](../resources/c.md) (target does not match provenance)
  line 7: [Resource-42](x) → (no such resource in this notebook; remove it or add the resource)
  line 7: [Resource-4](x) → (Resource-4 was removed from this notebook; remove it)
  line 9: Resource-2 inside a code fence → [Resource-2](../resources/b.md) (labels in fences are checked; or list it on the Coverage line)
  line 11: Coverage: Resource-2–Resource-1 → (one Coverage line per file: move these labels onto the first one)
  line 12: [Collateral-1] → [Collateral-1](summary.md) (label in brackets has no link target)
commit ACME-Q2: indexed 0, refused 0, failed 0, pending 0, unchanged 4, deleted 0, format refused 1
```

A row carries the collateral's label when the file has an index item, as `Collateral-1  format refused  collateral/summary.md`,
and `-` when it has none yet.

Refused: run from a host that is not the notebook's ingestion host (the host whose `ragnart.yaml` holds the
secret of the filesystem source); a notebook whose index belongs to another registry than the host's
`registry.name` (a refusal that changes nothing); the notebook's name taken by another notebook. The
deletion phase is skipped, and the reason printed, when the
folder's `project.toml` no longer carries this notebook's id or a managed folder cannot be read.

`ragnart commit --refresh` is the whole-folder commit with the refresh of the origins it can fetch (§2.4.4, D100): it
first fetches each cached resource that has a `refresh_uri` and each non-cached pointer, through the connector that claims
its origin, then commits as above, and resubmits every `.url` resource as before (LF-29). A commit that covers only some
files, and the commit of `add`, `mv`, `drop`, `note` and `promote`, never refreshes. A resource whose origin cannot be
fetched keeps its last indexed copy and is printed as `missing` (exit 1) or `stale` (exit 0), with its reason, on its own
row; the summary's count line gains `missing N` and `stale N` only when there are any:

```
$ ragnart commit --refresh
Resource-3  indexed  resources/zorblax.html
Resource-7  missing  resources/report.docx  [origin gone: no file at <folder>/report.docx]
Resource-8  stale    resources/budget.xlsx  [origin not fetched: cannot read <folder>/budget.xlsx]
commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 4, deleted 0, missing 1, stale 1
```

#### `ragnart mv <src> <dst>`

A file moves within its content folder (`resources/` or `collateral/`), and the commit that follows records the move:

```
$ ragnart mv resources/notes.md resources/meeting-notes.md
moved resources/notes.md -> resources/meeting-notes.md (Resource-2)
Resource-2  indexed  resources/meeting-notes.md
commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 3, deleted 0, format refused 0
```

The label is kept when the file's content hash matches one-to-one in that commit; the old key is deleted by the same
commit. A folder moves as a whole, and the commit republishes the notebook under its new path (its keys do not change):

```
$ ragnart mv ~/Notebooks/ACME-Q2 ~/Archive/ACME-Q2
moved ~/Notebooks/ACME-Q2 -> ~/Archive/ACME-Q2
commit ACME-Q2: indexed 0, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0
project memory: move it by hand (ragnart does not touch ~/.claude):
  ~/.claude/projects/<old name>/memory  ->  ~/.claude/projects/<new name>/memory
```

When the memory folder does not exist at the old path, the hand step is one line instead: `no project memory found for
~/Notebooks/ACME-Q2`. A notebook renamed with `--name` keeps its folder, and prints its new scope term:

```
$ ragnart mv ~/Archive/ACME-Q2 --name ACME-Q3
renamed ACME-Q2 to ACME-Q3
scope term: name:ACME-Q3
commit ACME-Q3: indexed 0, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0
```

A move refuses while `resources/` or `collateral/` holds a change outside the move: a new file, a changed file, or a file
that is gone. Nothing moves and nothing is committed; the refusal lists every such path, and the operator either runs
`ragnart commit` first or passes `--commit-all`, which commits those changes with the move:

```
$ ragnart mv resources/notes.md resources/meeting-notes.md
ragnart: refused: 1 uncommitted change(s) outside this move: resources/hand.md; run `ragnart commit` first, or pass --commit-all; nothing was moved
$ ragnart mv resources/notes.md resources/meeting-notes.md --commit-all
moved resources/notes.md -> resources/meeting-notes.md (Resource-2)
Resource-2  indexed  resources/meeting-notes.md
Resource-3  indexed  resources/hand.md
commit ACME-Q2: indexed 2, refused 0, failed 0, pending 0, unchanged 3, deleted 0, format refused 0
```

A folder move or rename with no such change commits the record only, so it submits and deletes no file. A draft under `drafts/` (a local draft or a `.url` draft) is renamed within `drafts/`, with no registry call and no
commit. Its target-time record (`index.json`, for a `.url` draft) moves with it:

```
$ ragnart mv drafts/remote.url drafts/remote-2.url
moved drafts/remote.url -> drafts/remote-2.url (draft)
```

A move from `drafts/` to `resources/` or `collateral/` is refused (`a move between drafts/ and a content folder is not
supported; nothing was moved (promote the draft instead)`); promote is the way a draft becomes collateral (§2.4).

The project-memory lines are printed only for a folder move. Refused (exit 1, nothing moved): a source that is not
inside a
notebook's `resources/` or `collateral/` (for a file), or a folder that is not the notebook folder itself; a destination
outside the file's own content folder (a move between `resources/` and `collateral/` is not supported: copy it and
commit); a destination that already exists, or whose parent does not exist; a folder moved into itself; a move across
filesystems (`cross-filesystem moves are not supported (NB-13)`). A commit that fails after the move leaves the move in
place and says so. Exit 75 when another commit of the same notebook holds its lock.

#### `ragnart rm <path>`

```
$ ragnart rm resources/old-draft.md
ignored resources/old-draft.md (pattern /old-draft.md in resources/.ragignore); run `ragnart commit` to remove it from the index
```

`rm` writes a rule into the `.ragignore` beside the file (for a folder, `/<name>/`), so the next commit lists the path
as
ignored and removes its item. Nothing is deleted: a file you want gone from the disk is deleted by hand. A path that
was never indexed says `it was not indexed` instead of the commit line. A path already ignored prints
`resources/old-draft.md is already ignored`. A later line of that `.ragignore` that re-includes the path prints a
warning
on stderr, and the path stays listed. Refused (exit 1, nothing written): a path that does not exist, a `.ragignore` file
(`is a rules file, not content; edit it by hand`), a path that is not inside `resources/` or `collateral/` (`is not
inside resources/ or collateral/ of the notebook`), and a folder that is not a
notebook (`has no readable .ragnart/project.toml; rm needs a notebook`).

#### `ragnart fsck`

Read only. It checks the notebook's files, index and provenance, and the notebook's record in the registry, and prints
one line per finding, with the command or the edit that fixes it:

```
$ ragnart fsck
resources/meeting-notes.md has no index item (not committed); fix: ragnart commit
label counter Resource is 2 but Resource-5 is in use; fix: edit .ragnart/index.json: set next.Resource to 6
fsck ACME-Q2: 2 finding(s)
```

The eight checks: a file of `resources/` or `collateral/` with no index item (fix `ragnart commit`); an index item whose
file
is not listed, gone or ignored (fix `ragnart commit`); a provenance file with no file and no item (informational; its
fix is the hint: re-add from its origin to restore it, or remove the entry by hand when it has no origin); a label counter at or below the highest label in use (fix an edit of `.ragnart/index.json`); the registry's
record
of the notebook, missing or at another folder (fix `ragnart commit`); the registry's item count against the indexed
items
(fix `ragnart commit`); check 7 (D97): every external origin of every resource is in the `<connector>+<url>` form with an absolute openable URL, an origin in a bare non-web scheme is in the old form (fix `ragnart migrate-origins`), and a composite origin with a bad URL is fixed by `ragnart origin <label> --remove ... --add ...`; a resource that records no origin at all is reported as `<label> has no origin, so it cannot be verified` (fix `ragnart origin <label> --add <uri>`, an external URI; a file's own path is recorded by `ragnart add <path>`), a path origin whose file is gone as `the source <path> of <label> is gone` (fix `ragnart origin <label> --add <uri> --primary, then --remove <file URI>`), and a provenance file that cannot be read as `the provenance of <label> at <path> cannot be read` (fix: repair or remove the file by hand, then `ragnart origin <label> --add <uri>`); check 7 findings come before check 3's. Check 8 (D100) reports a resource whose origin could not be fetched at its last fetch, as `<label> <path>: origin <missing|stale>: <reason>` (fix `ragnart commit --refresh` retries it; `ragnart rm <path>` stops indexing it); it exits 1. Checks 1 and 2 are skipped when a managed folder cannot be read, and checks 5 and 6 when the
registry
cannot answer, and each skip is a finding of its own. Exit 0 when clean, 1 with findings, 3 when the registry did not
answer.

#### `ragnart promote drafts/<file> [--as <name>] [--replace]`

Makes a draft into collateral (§2.4.4): the only way a draft becomes collateral. The draft is a file of a type the registry
supports, under `drafts/` (a `.url` draft is refused: download a snapshot of its target into `drafts/` and promote that
file). Its bytes are copied to `collateral/` as a snapshot, the draft is only read, and a Markdown snapshot's front matter
gets `ragnart_label: <label>`; any other type is copied byte for byte, with its label kept in the index and the provenance
only. Its provenance records the draft's path, the MD5 of the bytes copied and the time of promotion. Then `commit` runs
for that one file: the format check applies to a Markdown snapshot, and every other pending change stays pending. The
output and the exit code are those of that commit.

| Option | Effect |
|---|---|
| `--as <name>` | The collateral file name in `collateral/`, instead of the draft's own file name. A file name, not a path; for a Markdown draft it must be a Markdown name, and for another type it must keep the draft's suffix |
| `--replace` | Overwrites an existing collateral file. The replaced file keeps its label |

A promotion is a one-off copy (§2.4.4): nothing links the draft to the collateral afterwards. Updating a collateral file
from a draft is a promotion onto its name with `--replace`; the output then ends with `, replacing the previous file`.

Promoted (the first time), then committed:

```
$ ragnart promote drafts/launch-notes.md
promoted drafts/launch-notes.md → collateral/launch-notes.md (Collateral-1)
Collateral-1  indexed  collateral/launch-notes.md
commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0
```

Promoted again onto the same file, after the draft was edited:

```
$ ragnart promote drafts/launch-notes.md --replace
promoted drafts/launch-notes.md → collateral/launch-notes.md (Collateral-1), replacing the previous file
Collateral-1  indexed  collateral/launch-notes.md
commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0
```

Promoted again onto the same file with the draft unchanged: nothing is submitted (the commit counts the snapshot as
`unchanged 1`), and the collateral's validation is refreshed, so it shows `fresh` again:

```
$ ragnart promote drafts/launch-notes.md --replace
promoted drafts/launch-notes.md → collateral/launch-notes.md (Collateral-1), replacing the previous file
commit ACME-Q2: indexed 0, refused 0, failed 0, pending 0, unchanged 1, deleted 0, format refused 0
```

Replacing a collateral file that was written by hand:

```
$ ragnart promote drafts/pricing.md --replace
promoted drafts/pricing.md → collateral/pricing.md (Collateral-2), replacing the previous file
Collateral-2  indexed  collateral/pricing.md
commit ACME-Q2: indexed 1, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 0
```

The snapshot fails the format check. Nothing is kept: the snapshot and its provenance are removed (a replacement
restores the previous file instead), and the draft stays a draft:

```
$ ragnart promote drafts/bare.md
not promoted drafts/bare.md → collateral/bare.md (the format check refused the snapshot; nothing was kept)
-  format refused  collateral/bare.md
  line 6: Resource-1 → [Resource-1](../resources/a.md) (bare label: every label is a link)
commit ACME-Q2: indexed 0, refused 0, failed 0, pending 0, unchanged 0, deleted 0, format refused 1
```

Refused, each with exit code 1 and nothing written. The reason is on stderr:

```
$ ragnart promote collateral/x.md
ragnart: refused: collateral/x.md is not under drafts/

$ ragnart promote drafts/nope.md
ragnart: refused: drafts/nope.md does not exist

$ ragnart promote drafts/pricing.md
ragnart: refused: collateral/pricing.md already exists; use --replace to overwrite it
```

Another commit or promote holds the notebook's lock: exit 75, the holder printed as `commit` prints it:

```
$ ragnart promote drafts/launch-notes.md
ragnart: another writer holds the ingestion lock (<notebook folder>/.ragnart/commit.lock): pid <pid> on <host>, <command>, since <time>
```

Exit codes for `promote`: 0 promoted and committed; 1 refused, or the format check refused the snapshot, or the registry
did not take or did not confirm the file (the file is rolled back, as above); 75 another writer holds the lock. Refused without a commit: a path that is not under
`drafts/`, a file that does not exist, a `.url` draft, a file of a type the registry does not take, an `--as` that is a path,
an `--as` that does not keep the draft's suffix (a Markdown name for a Markdown draft), an existing collateral file without `--replace`, and a replacement of a file left by an interrupted promotion
whose recorded label cannot be kept.

A promotion that does not end as collateral is rolled back on disk, as described in §2.4.4 (Promotion): the definitive
failures restore every file and the index, and the ambiguous outcomes restore the collateral file and its provenance and
leave the index for the next `commit`. Its output is a `not promoted` line naming the cause, then the commit's rows and
summary. It exits 1, pending included.

The registry did not take the snapshot (the file's row is `failed` or `refused`), with the row's reason:

```
$ ragnart promote drafts/launch-notes.md
not promoted drafts/launch-notes.md → collateral/launch-notes.md (the registry did not take the snapshot: <reason>; nothing was kept)
Collateral-1  failed  collateral/launch-notes.md  [<reason>]
commit ACME-Q2: indexed 0, refused 0, failed 1, pending 0, unchanged 0, deleted 0, format refused 0
```

The registry did not confirm the upload in time (the file's row is `pending`); the collateral file is put back, and the
next `commit` settles the index:

```
$ ragnart promote drafts/launch-notes.md
not promoted drafts/launch-notes.md → collateral/launch-notes.md (the registry did not confirm the upload in time; the collateral file is put back, and the next `ragnart commit` settles the index)
Collateral-1  pending  collateral/launch-notes.md  [<reason>]
commit ACME-Q2: indexed 0, refused 0, failed 0, pending 1, unchanged 0, deleted 0, format refused 0
```

A format refusal prints `not promoted … (the format check refused the snapshot; nothing was kept)`, then one row per
finding, as above.

#### `ragnart where`

```
$ ragnart where
notebook: ACME-Q2
folder: <notebook folder>/ACME-Q2
index registry: <registry>
scope: name:ACME-Q2
host registry: <registry>
grounding: strict
```

With no argument it prints labelled lines, one field per line: the notebook's name, its folder, its index registry, its
`scope:` line, this host's registry (`registry.name` of the configuration that resolves, D75), and the notebook's
grounding (`strict` or
`open`, from its `project.toml`; `strict` when the marker sets none). `where` with no argument needs no configuration:
with none, the host registry line reads `host registry: none (no configuration)`; with one that cannot be read,
`host registry: none (configuration unreadable)`. The skill's open workflow goes on only when the index registry and the
host registry are the same. Exit 1 outside a notebook, with no output on stdout.

With a name, `ragnart where <name> [@<registry>]` finds the notebook of that name from any folder: it asks the registry's
`/v1/projects` through the client card, as `ragnart search` does, and matches the name without regard to case (the
registry's global row is never a notebook). The registry is the `@` word, else this host's registry. When the
notebook's folder is on this host (its row's source is this host's filesystem source and the folder is a notebook here),
the output is the five labelled lines above. When it is not:

```
$ ragnart where ACME-Q2
notebook: ACME-Q2
folder: not on this host (registered at <notebook folder>/ACME-Q2 on source <source id>)
index registry: <registry>
scope: name:ACME-Q2
host registry: <registry>
grounding: strict (not on this host)
```

The `scope:` line lists the terms of the notebook's strict ask, comma-separated: `name:<name>` first, then the extra
terms of
the `scope` key of `project.toml` (D83). The key is a string (one term) or a list of strings; an empty value adds
nothing,
and a term repeated is listed once. `/ragnart ask` passes each term as its own `--scope` (`skills/ragnart/SKILL.md`). A
notebook not on this host shows `scope: name:<name>` only, since its key is not read here. A `scope` key that is neither
a
term nor a list of terms refuses the command (exit 1, with the value found):
`ragnart: refused: project.toml's scope key must be a scope term or a list of scope terms (found 3)`.

Exit 0 in both cases. Exit 1 with `ragnart: refused: …` when the name is not found, when two notebooks on the registry have
it (none is chosen), when no registry is named (no `@` word and this host's configuration names none), or when the `@`
registry is not on the card. Exit 3 with `ragnart: refused: registry <registry> at <url>: <status> (<reason>)` when the
registry does not answer: unreachable, secret refused (401), or an error. One `@` word and one name at most; a bare
`where` takes none. `where <name>` takes no `--config`.

`--json` (`ragnart where --json`, `ragnart where <name> [@<registry>] --json`) prints one JSON object instead of the
labelled lines, with the same fields, in this order. This is the stable machine form of `where`; the labelled lines are
for people:

```
{
  "notebook": "ACME-Q2",
  "folder": "<notebook folder>/ACME-Q2",
  "index_registry": "<registry>",
  "scope": ["name:ACME-Q2"],
  "host_registry": "<registry>",
  "grounding": "strict"
}
```

`notebook`, `folder`, `index_registry`, `host_registry` and `grounding` are strings, as the lines print them. `scope` is a
list of the scope terms, not the comma-joined line. A notebook not on this host keeps the same six keys: its `folder`
is the `not on this host (registered at <path> on source <id>)` text, and its `grounding` is `strict (not on this
host)`. Refusals are unchanged: plain text on stderr, with the same exit codes, and nothing on stdout.

#### `ragnart collateral show [<label-or-path>] [--notebook <name>]`

Fresh, one item (the status line names each item by its file name, and its label in parentheses where a reference is
needed):

```
$ ragnart collateral show
[ragnart · <registry> · ACME-Q2 · summary from summary.md (Collateral-1) · committed · fresh]

# Tide summary

Spring tables per [Resource-1](../resources/a.md) and the ledger per [Resource-3](../resources/c.md).

[ragnart · <registry> · ACME-Q2 · summary from launch-notes.md (Collateral-2) · committed · fresh]

---
ragnart_label: Collateral-2
---
# Launch notes

Tides per [Resource-1](../resources/a.md) and the quarter per [Resource-3](../resources/c.md).
```

Stale, with the changed resource named, and the item's own clause in the stale form:

```
$ ragnart collateral show Collateral-1
[ragnart · <registry> · ACME-Q2 · summary from summary.md (Collateral-1) · committed · stale (1 resources changed since 2026-12-02 14:45Z: Resource-1)]

# Tide summary

…
```

Stale with more than three changed resources, the first three named and `+k` for the rest, and a removed resource named
`(removed)` (the form is the same as the example above, with `stale (4 resources changed since <time>: Resource-6, Resource-7, Resource-8 +1)`).

The output gives each item shown as a section: its status line, then its full text. The status
line is the only boundary between sections; a `---` line is part of a collateral's own text. Resources the items do not
cite are not printed: they are reached through the search hits, as any resource is.

It reads the notebook the working directory is in, and nothing else: it needs no configuration.
The collateral items are the index items under `collateral/`. With no argument, every collateral
item is shown, in label order. The argument is a collateral label (`Collateral-1`) or a path
relative to the notebook (`collateral/summary.md`), and shows that item alone.

| Status field | Meaning |
|---|---|
| `committed` | The item's file hash equals the index's `content_hash` and its outcome is `indexed` |
| `uncommitted` | The item's file changed since the commit, or its outcome is not `indexed` |
| `fresh` | No resource the item cites changed or was removed after the item was validated (§2.4.4) |
| `stale (N resources changed since <time>: <labels>)` | N resources the item cites were changed or removed after it was validated. The first three are named, a removed one as `(removed)`, and `+k` counts the rest. `<time>` is the item's validation time, UTC to the minute. The status line shows the same clause as `stale, advisory (N changed since <time>)` |

The committed state and the freshness are each item's own.

With no collateral in the notebook, the command refuses and names the two ways to get some:

```
$ ragnart collateral show
ragnart: refused: this notebook has no committed collateral: promote a draft (`ragnart promote drafts/<file>`), or add collateral yourself and run `ragnart commit`
```

Exit 1 outside a notebook, with no collateral, and for a label or path that is not a collateral
item. `collateral show` exits 0 otherwise.

`ragnart collateral show --notebook <name>` prints the collateral of the notebook called `<name>` on this host's registry,
from any folder, in the same form. The name is resolved as `ragnart where <name>` resolves it (this host's registry; there
is no `@` form here). It refuses with exit 1 and `ragnart: refused: …` when the notebook is not found, when the registry
cannot be asked, or when the notebook's folder is not on this host (`notebook <name> is not on this host`). It needs the
client card and this host's configuration, and takes no `--config`. The skill's `ask --notebook <name>` reads it.

#### `ragnart collateral confirm <label-or-path>`

Confirms one collateral item fresh after its resources changed, for the case where the item still holds
for them: the item's validation time is reset to now, and the one line printed names the file and its label, and the
resources that had changed since the item was validated. It takes the notebook's commit lock, like `commit`, and it refuses unless the
item is committed with its current content, so a file edited since its commit must be committed first.
It needs no configuration and no registry; it reads and writes the notebook's `index.json` only. The argument is a
collateral label (`Collateral-1`) or a path (`collateral/summary.md`); a bare file name is refused.

Fresh against changed resources, the full list printed, nothing elided:

```
$ ragnart collateral confirm Collateral-1
confirmed summary.md (Collateral-1) fresh against 1 changed resources: Resource-1
```

Fresh with nothing changed since the item was validated, by path:

```
$ ragnart collateral confirm collateral/summary.md
confirmed summary.md (Collateral-1) fresh: no resources changed since 2026-12-02 14:45Z
```

Refused, because the file was edited after its commit:

```
$ ragnart collateral confirm Collateral-2
ragnart: refused: Collateral-2 (collateral/briefing.md) is not committed with this content; commit it instead
```

Refused, for a name that is not a collateral item of the notebook (a file name is not accepted: give the label or the path):

```
$ ragnart collateral confirm launch-notes.md
ragnart: refused: 'launch-notes.md' is not a collateral item of this notebook (its collateral: Collateral-1, Collateral-2)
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

The unattended refresh does not call `confirm` (§2.4.4). Confirm is the operator's action on a stale item that still
holds for its resources.

#### `ragnart collateral check [<label-or-path>]`

Checks the links of the collateral (§2.4.4, "Collateral format"). With no argument, every file under `collateral/` is
checked, indexed or not, so a new file can be checked before its first commit. With a collateral label or a path under
`collateral/`, that one file is checked. It is read-only and needs no configuration.

A clean notebook prints nothing and exits 0. Otherwise each file with findings gets one row, then its findings, one
indented line each, in the same form as the commit's refusal rows above, and the command exits 1:

```
$ ragnart collateral check
-  format refused  collateral/briefing.md
  line 4: Resource-9 → (no such resource in this notebook; remove it or add the resource)
  line 5: Resource-1 → [Resource-1](../resources/a.md) (bare label: every label is a link)
  line 6: [Resource-3](../resources/a.md) → [Resource-3](../resources/c.md) (target does not match provenance)
  line 7: [Resource-42](x) → (no such resource in this notebook; remove it or add the resource)
  line 7: [Resource-4](x) → (Resource-4 was removed from this notebook; remove it)
  line 9: Resource-2 inside a code fence → [Resource-2](../resources/b.md) (labels in fences are checked; or list it on the Coverage line)
  line 11: Coverage: Resource-2–Resource-1 → (one Coverage line per file: move these labels onto the first one)
  line 12: [Collateral-1] → [Collateral-1](summary.md) (label in brackets has no link target)
```

A file that has an index item shows its label in its row. A clean file prints nothing, and exits 0 when it is the only file checked:

```
$ ragnart collateral check Collateral-1
Collateral-1  format refused  collateral/summary.md
  line 2: [Resource-1](../resources/b.md) → [Resource-1](../resources/a.md) (target does not match provenance)
```

A label or path that is neither a collateral label nor a file under `collateral/` is refused, with exit 1:

```
$ ragnart collateral check NoSuchLabel
ragnart: refused: 'NoSuchLabel' is not a collateral label or a file under collateral/ of this notebook
```

Outside a notebook the command is refused with the same reason as `commit` (`ragnart: refused: not inside a ragnart project`), exit 1.

Exit codes for `collateral check`: 0 every checked file is clean; 1 a file has findings, or the argument is refused.

#### `ragnart status` and `ragnart ls-files`

Inside a notebook, with no option. `status` prints a header, the files that are not `indexed` (the drafts are listed as
`not indexed (draft)`), and one count line. A notebook with no files prints `no files in resources/ or collateral/` in
place of the rows. Provenance that is left with no file (its label has no index item and its file is gone, as after a
delete) is named on a line `provenance without a file: <label> (<hint>)`, which follows the count line or, on a notebook
with no files, the no-files line. The hint is `re-add from <uri> to restore` when the entry has an origin: adding that
URI again restores the orphan under its label (§2.6, `updated`). Without an origin the hint is `the provenance entry can
be removed by hand`. `status` only reports it: nothing is deleted, and the line is absent when there is no such
provenance. An entry is reported as having no file when no index item holds its label, and either its file is gone, or
an index item with another label holds its path (a file removed and added again under a new label). A file on disk with
no index item at all, such as the copy of an `add --no-commit` awaiting its first commit, is not reported.

Inside a notebook with inbox items, `status` prints `inbox: <n> item(s)` after the count line. The inbox itself is
listed by `ls-files --others` (below).

A resource whose origin could not be fetched at its last fetch shows `missing` or `stale` as its outcome, with its
reason, in both `status` and `ls-files` (§2.5); the count line gains `missing N` and `stale N` only when there are any.
Neither command changes anything or fails on them.

When the session state names a notebook other than the one this folder is in (a Claude Code session that moved, or was
resumed, elsewhere), `ragnart status` first prints one line on stderr,
`ragnart: notebook unclear: session state says <A>, this folder is <B>`, where `<B>` is the folder's notebook or `outside
any notebook`. The output and the exit code are unchanged. The line is advisory: the operator decides which notebook is
meant.

```
$ ragnart status
ragnart project ACME-Q2 at <notebook folder>/ACME-Q2
-  not indexed (draft)  drafts/launch-notes.md
-  not indexed (draft)  drafts/pricing.md
-  not indexed (not committed)  resources/new-notes.md
Resource-4  refused  resources/refuse-nul.md  [binary: NUL byte in first 8KB]
status ACME-Q2: indexed 4, refused 1, failed 0, pending 0, not committed 1, draft 2, removed pending commit 0
provenance without a file: Resource-2 (re-add from https://example.org/notes/ACME-Q2 to restore)
```

`ls-files` prints every file, the indexed ones too, with no header and no count line:

```
$ ragnart ls-files
Collateral-2  indexed  collateral/launch-notes.md
Collateral-1  indexed  collateral/summary.md
-  not indexed (draft)  drafts/launch-notes.md
-  not indexed (draft)  drafts/pricing.md
Resource-1  indexed  resources/RAG-troubleshoot.md
-  not indexed (not committed)  resources/new-notes.md
Resource-4  refused  resources/refuse-nul.md  [binary: NUL byte in first 8KB]
Resource-2  indexed  resources/zorblax.md
```

With an option (`status --user`, `status --ignored`, `ls-files --ignored | --others | --stage`, or paths), both show the
filesystem corpus views, as outside a notebook.

#### `ragnart ls-files --links`

Inside a notebook: one line per resource, `label`, its path and its openable URL, separated by tabs. The URL is the
primary origin with its connector prefix removed (D97): `slack+https://…` is printed as `https://…`, and a plain URI is
printed as it is. The origin is the one in the resource's provenance: a page URL (a saved web page's `--page-url`) or an external URI (`--origin`), and is empty
when the resource has none. Every resource is listed, in label order, whether or not it has an origin. The resource file
itself is a byte-identical copy and carries no label: the label and the origin come from the sidecar files
(`.ragnart/provenance/<Label>.json`, §2.1), and this command is the path→label→origin mapping read from them. Read-only
and config-free:

```
$ ragnart ls-files --links
Resource-1	resources/a.md	https://example.org/zorblax/zorblax-tide-tables
Resource-2	resources/b.md	
Resource-3	resources/c.md	https://example.org/zorblax/zorblax-ledger
```

(`Resource-2` has no origin: its line ends with the tab.) Outside a notebook it is refused:

```
$ ragnart ls-files --links
ragnart: refused: not inside a ragnart project: run this in a notebook folder, or `ragnart init <name>` makes one
```

Exit 0 inside a notebook, 1 outside it.

`ragnart ls-files --links --json` prints one JSON object per line instead: `label`, `path`, `uri` (the primary origin's
identity, as stored), `url` (its openable form) and `origins`, every origin with a URI as `{uri, url}`, primary first. It
also gives `cache` (`cached`, `non_cached`, or `null` for a resource with no mode: a legacy resource, which is never re-fetched, or a `.url`)
and `refresh_uri` (the URI `commit --refresh` fetches, or `null`). The agent's resource refresh reads `refresh_uri` to see
which origins only the harness can reach (§2.4.4).
`--json` goes only with `--links`; without it the command is a usage error (exit 128).

#### `ragnart origin` (inside a notebook)

`ragnart origin <label> --add <uri> [--primary] [--title <text>] [--accessed-at <time>]` records an external origin of a
resource; `--remove <uri>` drops one, and `--primary <uri>` moves a recorded one to the front (D97). The added URI is
checked as `add --origin` checks it, against the registry's `external_origins.schemes`. The last origin of a resource
is never removed. A resource whose file is gone can still be changed: its provenance is changed, and the file is not
restored. The verb writes the provenance file only, under the commit lock; nothing is copied and no commit runs:

```
$ ragnart origin Resource-3 --add slack+https://team.example.invalid/archives/C1/p1700000000000100
origin added: Resource-3 slack+https://team.example.invalid/archives/C1/p1700000000000100
$ ragnart origin Resource-3 --remove https://wiki.example.invalid/page/9
ragnart: refused: https://wiki.example.invalid/page/9 is not an origin of Resource-3; nothing was changed
```

A missing flag, two flags, or `--title` or `--accessed-at` without `--add` is a usage error (exit 2). A refusal exits 1.

#### `ragnart ls-files --others` (inside a notebook)

```
$ ragnart ls-files --others
zorblax.md	https://example.org/zorblax	2027-01-07
```

Lists the inbox, in name order, one line per item, tab separated: the name, the origin (the URI or URL of the primary
origin, empty when there is none) and the date the item expires (`YYYY-MM-DD`). Read-only. Outside a notebook it is
refused, as the other `ls-files` forms are.

#### `ragnart check-ignore [-v] [-n] <path>…`

Without `-v`, prints each excluded path. With `-v`, prints `<rule file>:<line>:<pattern>`, a tab
and the path, for each path a rule matches; with `-v -n`, also `::`, a tab and the path for each
path no rule matches. Explains the filesystem crawl's exclusions. It does not apply inside a notebook, where
exclusion rules are not used.

#### `/ragnart` in a notebook (the skill)

Source: `skills/ragnart/SKILL.md` in the repository, installed as a symlink at
`~/.claude/skills/ragnart`.

| Command | Does | Built |
|---|---|---|
| `/ragnart ask <question>` | Strict, cited answer from the notebook's registry: its good hits, the resources the search ranks first (read within a budget), and, for overviews, its collateral; for an enumeration, one search per entity; or "no good hits" when no resource is behind any result (§2.3.2) | Yes |
| `/ragnart ask --scope <term> <question>` | The same, at another scope, for one question | Yes |
| `/ragnart status` | Runs `ragnart status` | Yes |
| Verifying the sources or links on request | Checks each origin read-only (`ragnart ls-files --links --json`, then the host's means per system) and reports one table: live, moved, gone, no access or not checkable. It writes nothing; a moved origin's `ragnart origin` is proposed and run on the operator's say-so (§2.6, `ragnart ls-files --links`) | Yes |
| Adding a page on request | web-fetch tool, save, `ragnart add --page-url` | Yes |
| Adding a file from an external system on request | save to a temporary file, `ragnart add --origin <uri>` | Yes |
| Adding a link as a notebook resource on request | `ragnart add --url <link>` (D94) | Yes |
| `/ragnart grounding strict \| open` | Sets the session's grounding, shown on the status line (§2.3.4) | Yes |
| `/ragnart exit` | Refused inside a notebook, with the reason: a notebook is left only by ending the session (D64) | Yes |
| Creating a notebook on request (Claude Code) | `ragnart init <name> --dir <dir>`, then the operator's `/cd` and the entry step (§2.3.1) | Yes |
| `/ragnart open <path>` (Claude Code) | Opens the notebook at `<path>` from a session in no notebook: the operator's `/cd`, then the entry step (§2.3.1) | Yes |
| `/ragnart scope …` | Dropped (D77): no session scope (§2.3.4) | Dropped |
| `/ragnart source …` | Session toggle | **Not built (v0.4c)** |
| Keep, drop, restore and note | Keep an inbox item (`add inbox/<item>`), drop, restore, and the operator's own words saved as a note (§2.4.6) | Yes |
| `expect` and the collateral action | The labelled set for calibration, and the collateral action | **Not built** (`expect`: NB-21, deferred) |
| OpenCode | The same skill in OpenCode | Yes |

#### Not built (v0.4c)

`diff`, `expect`, `calibrate` (NB-21, deferred), `grant`, `revoke`, `transfer`, and `ls` with type and time filters
(`docs/RAGNART-design.md` §1.2, §7.3). `repair` is dropped (D81).

## 3. Not built, in one place

| Part | Design |
|---|---|
| Multi-part origins (one resource per fragment, named `<origin URI>#<fragment>`; `#body` for the body; an unsupported fragment type reported and ignored; no archive connector). Until then a multi-part fetch is refused, and `multi_part` is declared and shown only | `docs/RAGNART-design.md` D100 (addendum A to E); `docs/Open-issues.md` |
| Moving the fetch of an existing `.url` to the client (the registry still fetches `.url` files it crawls, and `commit --refresh` re-checks them there) | `docs/RAGNART-design.md` D100 (point 5); `docs/Open-issues.md` |
| Changing a resource's mode in place (`ragnart cache <label> on\|off`); a change is remove and add again | `docs/RAGNART-design.md` D100 (point 2); `docs/Open-issues.md` |
| Calibration (NB-21, deferred by the operator, 2026-12-08): `type_weights`, the fetch sizes at three levels, the labelled set, `ragnart expect`, `ragnart calibrate` (`min_relevance` is set by hand) | `docs/RAGNART-design.md` §9.1 to §9.4; `docs/Open-issues.md` |
| The Claude desktop app's `/cd` | `docs/RAGNART-design.md` §7.3; `docs/Open-issues.md` |
| Deck collateral with a primary copy (D80, tentative) | `docs/RAGNART-design.md` §4.5; `docs/Open-issues.md` |
| `ragnart mv` of a notebook to another source (NB-13, watched until a second source holds notebooks) | `docs/RAGNART-design.md` §4.5 |
| The collateral action; `sources:` in the front matter of collateral (dropped, D79) | `docs/RAGNART-design.md` §7.3 |
| A priority lane for interactive submissions (NB-11) | `docs/RAGNART-design.md` §7.3, §10.6 |
| `/ragnart source` (NB-20); `web` as a scope; the default source; defaults at three levels | `docs/RAGNART-design.md` §8.2, §8.4 |
| The commands `diff`, `expect`, `calibrate`, `grant`, `revoke`, `transfer` and `ls` with type and time filters | `docs/RAGNART-design.md` §1.2, §12 |
| The core functionality items CF-2 to CF-5 (CF-2 is OCR of images and charts) | `docs/Implementation-plan.md` §6 |
