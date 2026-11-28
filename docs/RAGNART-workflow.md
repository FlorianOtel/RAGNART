---
title: "RAGNART — notebook workflow"
created_at: 2026-11-21--19-30
created_by: Claude Code (Claude Opus 5.5)
updated_by: Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-26 -- v0.4b renamed v0.4c (hubs inserted as v0.4b)); Claude Code (Claude Opus 5.5, 2026-11-27 -- v0.4b terminology: hub renamed registrar, hub registry renamed registry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b S1: configuration note for the commands, registrar naming); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 1: registry renamed store); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 2: registrar renamed registry)
updated_at: 2026-11-28--22-15
context: >
  Operator's request after v0.4a was finished (2026-11-21): a document of the lifecycle of a
  notebook (a ragnart project) — how it is created, how it is used from a Claude Code session,
  how research is done, how and when indexing happens — and a complete reference of the
  `ragnart` commands. It describes what is built (v0.4a, commits 7520fee and fd224c9) and marks
  each designed but unbuilt part "Not built (v0.4c)", with a pointer to
  `docs/RAGNART-design.md`. The design is the authority for intent; this document is the
  operator's guide to what works today.
---

# RAGNART — notebook workflow

A **notebook** is a ragnart project: a folder made by `ragnart init`, whose material is the files
in its `resources/` and `collateral/` folders. A question asked of a notebook is answered only
from that material, with citations, or ends in "no good hits" (`docs/RAGNART-design.md` §4.5,
§8.1).

**Status.** v0.4a is built: create, add, commit, ask, status. Parts of the design that are not
built yet are marked **Not built (v0.4c)**. v0.4c starts after v0.4a has been used for real work,
and its kickoff confirms, changes or drops each of those parts (`docs/Implementation-plan.md`
§6 v0.4). Where this document and the design differ, the design states the intent and this
document states what runs today.

## 1. The lifecycle at a glance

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
      └── delete the folder            the next NAS run removes the notebook and its index entries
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

## 2. Creating a notebook

Every `ragnart` command except `ragnart where` needs the instance's configuration: set `RAGNART_CONFIG`
to the path of its `ragnart.yaml`, or pass `--config <path>`. There is no default path. The examples below
assume that one of them is set.

```bash
cd /mnt/nfs/Florian/Notebooks          # any folder under a nas crawl root of ragnart.yaml
ragnart init ACME-Q2
```

`init` does, in order:

1. Checks the name: not empty, no `/`, no `:`, and no folder of that name in the working directory.
2. Checks the place: the folder must lie under a `nas` crawl root, whose owner becomes the
   notebook's owner. Notebooks are homed on the `nas` source and worked on from Server 2.
3. Publishes the notebook's record (id, name, path, owner) to the registry. A name already used by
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

## 3. Using a notebook from Claude Code

### 3.1 Starting a session

Start Claude Code with its working directory inside the notebook folder:

```bash
cd /mnt/nfs/Florian/Notebooks/ACME-Q2 && claude
```

The `/ragnart` skill finds the notebook from the working directory each time it runs
(`ragnart where`). Nothing is remembered between commands: the notebook is the one that holds the
shell's working directory.

**Not built (v0.4c):** a session's *current project*, set once and recorded by a reference to the
session in the notebook; the session-start hook; `/ragnart open <name>`; resuming a session in a
notebook folder with its context restored. (`docs/RAGNART-design.md` §4.5, §7.3, §7.4.)

### 3.2 Asking: `/ragnart ask`

```
/ragnart ask What does the Zorblax tidal calendar list?
```

The skill sends one search request at the notebook's scope (`name:ACME-Q2`), then:

- starts the answer with the **status line** copied from the response:
  `[ragnart · scope project ACME-Q2 · grounding strict]`
- answers only from the passages the API counts as good hits, citing each statement as `[id]`
  with the file's label (`[1] Resource-2`), and ends with the list of sources;
- when the API reports no good hit, answers only:

  ```
  [ragnart · scope project ACME-Q2 · grounding strict]
  No good hits in this scope. You may widen it (/ragnart scope …, including web) or open the
  grounding (/ragnart grounding open).
  ```

The verdict comes from the API, not from the model: a hit is good when its rerank score is at or
above `min_relevance` (1.0 today, `docs/RAGNART-design.md` §9.4). A question whose answer is in the
notebook may still end in "no good hits" if it is phrased far from the text; rephrase it, or
widen the scope.

### 3.3 Indicators

| Indicator | Where | Built |
|---|---|---|
| Status line at the head of every `/ragnart ask` answer | The answer | Yes |
| `id` and label on every citation | The answer | Yes |
| `ragnart status` listing: label, outcome, path, reason | The shell | Yes |
| Status line in the Claude Code interface: notebook, scope, grounding, uncommitted changes | The harness | **Not built (v0.4c)** (`docs/RAGNART-design.md` §7.4) |
| Uncommitted changes counted at session start | The hook | **Not built (v0.4c)** |

### 3.4 Scope and grounding

**Scope** is what is searched. **Grounding** is whether the answer may go beyond the evidence
(`docs/RAGNART-design.md` §8.1).

Scope terms the search API accepts today; repeated terms are unioned:

| Term | Selects |
|---|---|
| `name:<name>` | One notebook, by name, without regard to case |
| `nas:<path>` | The ragnart project at exactly that path |
| `nas:<path>/` | Every ragnart project at or below that path |
| `tag:<key>=<value>` | Every ragnart project carrying that tag |
| `all` | Everything: every notebook and every `global` item (the NAS, sessions, the Mac) |

Grounding today is always `strict` in `/ragnart ask`: answers come only from the returned
passages, and a statement without a citation is a fault.

Toggles:

| Toggle | Built |
|---|---|
| One question at another scope: `/ragnart ask --scope all <question>` (the term is sent as given) | Yes |
| `/ragnart scope project \| <selection> \| all \| web \| none` for the rest of the conversation | **Not built (v0.4c)** |
| `/ragnart grounding strict \| open` | **Not built (v0.4c)** |
| `/ragnart source <source id>`: the source that completes a bare path | **Not built (v0.4c)** |
| `web` as a scope: the skill searches the web through the harness's tools | **Not built (v0.4c)** |
| Defaults at three levels (`ragnart.yaml`, `project.toml`, the session) | **Not built (v0.4c)**: the skill always uses the notebook's scope and `strict` |

The agent never widens or narrows the scope, or opens the grounding, on its own initiative
(`docs/RAGNART-design.md` §8.4).

### 3.5 Search modes

| Mode | Searches | Answers |
|---|---|---|
| `/ragnart ask <question>` | The notebook (`name:<notebook>`), or `--scope <term>` | Strict, cited, or "no good hits" |
| `/rag search <query>` | `scope=all` | A ranked list of hits, no verdict. Unchanged by v0.4a; it becomes an alias of `/ragnart` in v0.4c |
| `GET http://192.168.1.95:8100/v1/search?q=…&scope=…&user=florian` | Any scope above | JSON: `results` (each with `id`, `label`, `rerank_score`, `source_path`, passage), `reranked`, `good_hits`, the echoed `scope` |

## 4. Doing research

### 4.1 Adding a file or a folder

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

### 4.2 Adding a web page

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

### 4.3 Web search

Web searches are made by the agent with the harness's own tools, as in any session. Their results
are not stored; a page worth keeping is added as in §4.2.

**Not built (v0.4c):** `web` as a scope of `/ragnart` (`docs/RAGNART-design.md` §8.1).

### 4.4 Creating collateral

Collateral is material derived from the notebook's resources: a summary, a commented index, a
briefing. Ask the agent to write it from `/ragnart ask` answers into `collateral/`, as a Markdown
file, then run `ragnart commit`. It is indexed with `source_type = collateral` and a
`Collateral-<n>` label, so later answers can cite it.

**Not built (v0.4c):** the skill's own collateral action; `sources:` in the front matter, with
stale collateral reported when its sources change; adding collateral back as a resource
(`ragnart add collateral/<file>`). (`docs/RAGNART-design.md` §7.3.)

### 4.5 Referring to other notebooks, sessions and files

| Need | Today | Built |
|---|---|---|
| Use another file | Copy it in with `ragnart add` | Yes |
| Ask across two notebooks | One question: `/ragnart ask --scope name:<other> <question>`; through the API, repeat `scope=` for each | Yes |
| Ask across everything | `/ragnart ask --scope all <question>` | Yes |
| Include another notebook in this one, by reference | — | **Not built (v0.4c)**: `ragnart add <notebook name>`, a `Reference-<n>` |
| Include a Claude Code session, by reference | — | **Not built (v0.4c)**: `ragnart add session:current`, a session id |

A reference is not a copy: it names its target, which stays where it is (`docs/RAGNART-design.md`
§4.5).

## 5. Indexing

Indexing of a notebook happens only when you ask for it.

| Trigger | What happens |
|---|---|
| `ragnart add <path>` | Copies, then commits the notebook |
| `ragnart add --no-commit <path>` | Copies and labels only. The files wait for the next commit |
| `ragnart commit` | Compares `resources/` and `collateral/` with `.ragnart/index.json` and the registry's listing; submits new and changed files; removes from the index the files that are gone; waits for each outcome |
| The scheduled NAS run (01:00, 07:00, 13:00, 19:00) | Never enters a notebook folder and never changes a notebook's index entries. It publishes each notebook's record, and removes a notebook whose folder is gone |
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

### Removing, renaming and moving

| Action | Today |
|---|---|
| Remove a file | Delete it from `resources/` or `collateral/`, then `ragnart commit` |
| Remove a notebook | Delete its folder. The next NAS run removes its record and deletes its index entries |
| Rename or move a notebook on the same host | The next NAS run finds it at the new path by its `id` and updates its record. The index entries keep their keys; their stored locations are not rewritten (**Not built (v0.4c)**) |
| Copy a notebook folder | The copy is refused with an ERROR in the NAS run log and is not indexed; the original keeps its id |
| `ragnart mv`, `ragnart repair` | **Not built (v0.4c)** |

## 6. Command reference

### 6.1 `ragnart` (the CLI, on Server 2)

Run with the RAGNART virtual environment (`~/Gin-AI/.Gin-AI-python-3.12/bin/ragnart`).

| Command | Does | Writes |
|---|---|---|
| `ragnart init <name>` | Creates a notebook in the working directory and publishes it | Yes |
| `ragnart add <path>…` | Copies files or folders into `resources/`, then commits | Yes |
| `ragnart commit` | Indexes the notebook's current files | Yes |
| `ragnart where` | Names the notebook the working directory is in | No |
| `ragnart status` | Inside a notebook: its files. Elsewhere: queue and index counts | No |
| `ragnart ls-files` | Inside a notebook: its files. Elsewhere: indexed NAS files | No |
| `ragnart check-ignore <path>…` | Which `.ragignore` rule excludes each path | No |

Exit codes: 0 success; 1 a file was refused or failed, or the command was refused (the reason is
printed); 75 another commit of the same notebook holds its lock (the holder is printed);
128 a fatal error: an unreadable configuration, a path outside every configured root, a database
that cannot be opened.

#### `ragnart init <name>`

```
$ ragnart init ACME-Q2
notebook ACME-Q2 created at /mnt/nfs/Florian/Notebooks/ACME-Q2 and published to the registry
```

Refused: a name with `/` or `:`; an existing folder; a place outside the `nas` crawl roots; a
name another notebook holds.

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

A path inside the notebook itself is refused.

#### `ragnart commit`

```
$ ragnart commit
Resource-3  indexed  resources/~$hand-placed.md
Resource-4  refused  resources/refuse-nul.md  [binary: NUL byte in first 8KB]
-  removed  resources/old-draft.md
commit ACME-Q2: indexed 1, refused 1, failed 0, pending 0, unchanged 2, deleted 1
```

Refused: run from a host that is not the notebook's ingestion host (Server 2); the notebook's
name taken by another notebook. The deletion phase is skipped, and the reason printed, when the
folder's `project.toml` no longer carries this notebook's id or a managed folder cannot be read.

#### `ragnart where`

```
$ ragnart where
ACME-Q2	/mnt/nfs/Florian/Notebooks/ACME-Q2
```

Exit 1 outside a notebook.

#### `ragnart status` and `ragnart ls-files`

Inside a notebook, with no option:

```
$ ragnart status
ragnart project ACME-Q2 at /mnt/nfs/Florian/Notebooks/ACME-Q2
Resource-1  indexed  resources/RAG-troubleshoot.md
Resource-2  indexed  resources/zorblax.md
Resource-4  refused  resources/refuse-nul.md  [binary: NUL byte in first 8KB]
-  not indexed (not committed)  resources/new-notes.md
```

`ls-files` prints the same lines without the header. With an option (`status --user`,
`status --ignored`, `ls-files --ignored | --others | --stage`, or paths), both show the NAS
corpus views, as outside a notebook.

#### `ragnart check-ignore [-v] [-n] <path>…`

Without `-v`, prints each excluded path. With `-v`, prints `<rule file>:<line>:<pattern>`, a tab
and the path, for each path a rule matches; with `-v -n`, also `::`, a tab and the path for each
path no rule matches. Explains the NAS crawl's exclusions. It does not apply inside a notebook, where exclusion rules
are not used.

#### Not built (v0.4c)

`init --from`, `rm`, `mv`, `repair`, `diff`, `fsck`, `gc`, `capture`, `drop`, `note`, `expect`,
`calibrate`, `grant`, `revoke`, `transfer`, and `ls` with type and time filters
(`docs/RAGNART-design.md` §1.2, §7.3).

### 6.2 `/ragnart` (the Claude Code skill)

Source: `skills/ragnart/SKILL.md` in the repository, installed as a symlink at
`~/.claude/skills/ragnart`.

| Command | Does | Built |
|---|---|---|
| `/ragnart ask <question>` | Strict, cited answer from the notebook, or "no good hits" | Yes |
| `/ragnart ask --scope <term> <question>` | The same, at another scope, for one question | Yes |
| `/ragnart status` | Runs `ragnart status` | Yes |
| Adding a page on request | WebFetch, save, `ragnart add --page-url` | Yes |
| `/ragnart scope …`, `/ragnart grounding …`, `/ragnart source …` | Session toggles | **Not built (v0.4c)** |
| `/ragnart open <name>` | Open a notebook from inside a session | **Not built (v0.4c)** |
| Keep, drop, note, expect, the collateral action | The action vocabulary | **Not built (v0.4c)** |
| OpenCode | The same skill in OpenCode | **Not built (v0.4c)** |

### 6.3 `/rag` (the global search command)

| Command | Does |
|---|---|
| `/rag search <query>` | One search at `scope=all`; shows ranked hits |
| `/rag on`, `/rag off`, `/rag only` | Turn automatic retrieval for the conversation on, off, or retrieval-only |

`/rag` is independent of notebooks and unchanged by v0.4a.

## 7. Not built yet, in one place

| Part | Design |
|---|---|
| A session's current project; the session-start hook; `/ragnart open`; creating a notebook from a session and moving the session into it | `docs/RAGNART-design.md` §4.5, §7.3, §7.4 |
| The status line in the harness, and uncommitted changes counted | `docs/RAGNART-design.md` §7.4 |
| Scope and grounding toggles; `web` as a scope; the default source; defaults at three levels | `docs/RAGNART-design.md` §8.2, §8.4 |
| References to notebooks and sessions (`Reference-<n>`) | `docs/RAGNART-design.md` §4.5 |
| Capture into `inbox/`, keep, drop, note, expiry (`Inbox-<n>`) | `docs/RAGNART-design.md` §7.3, §7.5 |
| The collateral action and stale collateral | `docs/RAGNART-design.md` §7.3 |
| Marker guards (tombstone a notebook whose marker disappears), `mv`, `repair`, rewritten locations | `docs/RAGNART-design.md` §4.5 |
| Coalescing commits; a priority lane for interactive submissions | `docs/RAGNART-design.md` §7.3, §10.6 |
| OpenCode support | `docs/Implementation-plan.md` §6 v0.4c |
| Calibration of `min_relevance` with a labelled set | `docs/RAGNART-design.md` §9.3, §9.4 |
