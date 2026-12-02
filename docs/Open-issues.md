---
title: "RAGNART -- open issues, to be decided later"
created_at: 2026-11-30--17-03
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks session)
updated_by: Claude Code (Claude Opus 5.5, N0 first-notebook trial, observer session -- items from creating the trial notebook on aws); Claude Code (Claude Opus 5.5, 2026-12-01 -- D65: role-based wording in the init-registry item); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- new §3 item for the registry search workflow's mode, grounding and exit, D66; references to the workflows doc renamed); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D67 collateral freshness as a cache; collateral confirm)
updated_at: 2026-12-02--09-50
context: >
  RAGNART's one register of open issues, created in the F1 notebooks session (2026-11-30), when the operator asked for a
  place to keep questions that are open but not yet decided. Its structure follows the register of the same purpose in
  the AYA project, without that project's history. The first item is the question of what decides a notebook's index
  registry at init, which came up during the F1 kickoff discussion and is to be decided in the N design discussion.
---

# RAGNART -- open issues, to be decided later

## 0. How this document works

This is the one register of what is still open. An item is added when it is opened. An item is deleted once its
resolution is recorded in `docs/v0--Implementation-log.md`; the log is the permanent record, and the session that
deletes an item names it in its log entry.

The register is sectioned by what an item still needs:

- **§1 Bug fixes**: a defect, verified by reading the code or by a real run, whose fix is clear.
- **§2 To test**: a question that needs a measurement or a real run before it can be decided.
- **§3 Future / to decide**: a question that is deferred by decision or needs a design decision.

Each item is headed `### YYYY-MM-DD[ HH:mm] -- title`, in local time. The time is given only where the item records
one. Within each section, newest first.

Each item carries these fields, as far as they apply: **What it is:**, **Area:** (the part of RAGNART it concerns, such
as `notebook`), **Concern:** (the workstream it belongs to), **Discovered:**, **Trigger:** (what brings it back to
the front), **Status:**, and **Tracked:** (where else it is recorded).

Cite an item by this document and its heading title, not by its section number, since an item can move between
sections as its state changes, and its title does not change.

## 1. Bug fixes

### 2026-12-01 23:22 -- Remaining instance values and stale statements in the public docs

**What it is:** After D65, a few items remain:
- Real owner names and paths in `docs/Implementation-plan.md` outside the session records: around lines 348, 351,
  362 and 377 (owner and shared-owner names, a shared root), 567 (the repository's NFS path) and 708 (a secrets path
  under a home directory); and real IP addresses and home-directory paths in its session records.
- `docs/RAG-strategy.md` §10 says "No authentication", although bearer-token authentication is built.
- The plan's §7 gives the intake cadence as every 10 minutes; it runs every minute.
- `ragnart/scope.py` gives `nas:<path>` as the example in an error message, where the docs say `<source>:<path>`.
- The guard test does not scan `docs/` yet (a TODO constant in the test).
Fix: placeholders and corrections, then add `docs/` to the guard with exemptions for the history files.

**Area:** docs, code (one message), tests

**Concern:** D65, functionality and instance

**Discovered:** 2026-12-01, the D65 reviews

**Trigger:** the next docs change; before the guard covers `docs/`

**Status:** open

**Tracked:** this register; `docs/RAGNART-design.md` D65.

### 2026-12-01 20:02 -- The skill's overview triggers lost their enumeration examples

**What it is:** Step 6 of the skill's ask flow reads the collateral when the search has 0 good hits, or when the
request asks for an overview or an enumeration. Its examples are "a summary, an overview, a recap, a list, what is
new, what changed". A request phrased "what was released for <topic>" is no longer named as an example, so it reads
the collateral only through 0 good hits. Fix, in the skill text: generic enumeration examples ("what was released or
announced for <topic>"), with no subject matter of any notebook.

**Area:** skill

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, step 6 (driver observation m)

**Trigger:** the next change to the skill text

**Status:** open

**Tracked:** this register.

### 2026-12-01 18:36 -- A source line for a "Not yet in the collateral" entry gives its path, not its URL

**What it is:** The skill's sources list gives a resource cited through the collateral with its URL, and a resource
cited from the "Not yet in the collateral" block with its path, `resources/<file>`. The block's entry header
(`### Resource-N — <path> — <url>`) carries the URL too. One answer therefore lists the primary sources two ways (N0
trial, step 5, test 5). Fix, in the skill text: a block entry's source line gives the URL its header carries, or the
path when the header has none.

**Area:** skill

**Concern:** Notebook workflow (N workstream); librarian answers (citations)

**Discovered:** 2026-12-01, N0 first-notebook trial, step 5, test 5 (driver's question)

**Trigger:** the next change to the skill's citation rules

**Status:** open

**Tracked:** this register.

### 2026-12-01 18:27 -- `commit` prints its rows out of label order

**What it is:** `ragnart commit` prints one row per file in the order the uploads complete, not by label: the N0
trial's third pull printed Resource-30, Resource-28, Resource-34 and so on. The summary line is correct. Fix: sort
the rows by label number before printing, as `collateral show` orders its entries.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, feed pull 3 (Resource-24 to Resource-41)

**Trigger:** any change to `commit`; cosmetic

**Status:** open

**Tracked:** this register.

### 2026-12-01 17:46 -- An `add` refusal names a copy that does not exist and a way that is not built

**What it is:** A file refused by admission is printed as `-  refused  resources/<file>  [<source> can be added only
by reference: …]`. The row names `resources/<file>`, a copy that was never made, and the reason points to the
`item` reference (N5), which is not built, so the operator has no way forward from the message. Fix: name the source
path in the row; while N5 is not built, say that the file cannot be added to this notebook, and why.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, step 2 (the 21 refused page adds)

**Trigger:** any change to `add`; the wording changes again with N5

**Status:** open

**Tracked:** this register; `docs/Implementation-plan.md` N5.

### 2026-12-01 17:34 -- `init` does not print the notebook's id, owner and index registry

**What it is:** `ragnart init` prints one line: `notebook <name> created at <folder> and published to the registry`.
`docs/RAGNART-design.md` §7.3 (creation from inside a session, step 1) has the operator see the folder, `name`, `id`,
`grounding = strict` and `capture = on`, and the skill reads the folder and the `id` from that output. The id, the
owner and the index registry are visible today only by reading `.ragnart/project.toml` and `.ragnart/index.json`. Fix:
print the id, owner, index registry, grounding and capture, in a form the skill can parse; `docs/RAGNART-workflows.md`
§2.2 and §2.6 show the new output.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (creating its notebook on aws)

**Trigger:** before N8 (creation from inside a session), which depends on it; independent of every other item, so it
can be fixed at any time

**Status:** open

**Tracked:** this register.

### 2026-12-01 17:34 -- `index.json` is created owner-only (0600)

**What it is:** `init` creates `.ragnart/index.json` with mode 0600, and `project.toml` with 0644. The 0600 is not a
decision: `_write_json_atomic` in `ragnart/notebook.py` writes through `tempfile.mkstemp`, which creates the file
0600, and `os.replace` keeps that mode. Every rewrite by `commit` keeps it too. No reader is known to fail today,
because every RAGNART process on a notebook's host runs as the operator. Fix: give the file the mode the umask gives
(as `project.toml` has), or decide that `.ragnart/` state is owner-only and apply it to the whole folder.

**Area:** notebook

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (creating its notebook on aws)

**Trigger:** any change to `ragnart/notebook.py`; at the latest before a notebook is read by a process running as
another user (F5)

**Status:** open

**Tracked:** this register.

### 2026-12-01 17:55 -- `status` inside a notebook repeats `ls-files`

**What it is:** Inside a notebook, `ragnart status` prints its header line and then the same per-file rows as
`ragnart ls-files` (21 `indexed` rows in the N0 trial). It shows no summary: no count of indexed, pending, refused
and failed files, and no uncommitted changes. Uncommitted changes counted is N10/N19 work (the hook and the status
line); the counts need no new state. Fix: `status` prints the counts and only the files that are not `indexed`, as
`git status` does; `ls-files` stays the full listing.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, step 2

**Trigger:** with the item "`status` prints only a header for an empty notebook", the same function; uncommitted
changes with N10

**Status:** open

**Tracked:** this register; `docs/Implementation-plan.md` N10, N19.

### 2026-12-01 17:34 -- `status` prints only a header for an empty notebook

**What it is:** In a notebook with no files, `ragnart status` prints `ragnart project <name> at <folder>` and nothing
else: no counts and no line saying the notebook is empty. An empty notebook and a listing that failed look alike.
Fix: a line such as `no files in resources/ or collateral/`.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (creating its notebook on aws)

**Trigger:** none; can be fixed at any time, alone or with the `init` output item

**Status:** open

**Tracked:** this register.

## 2. To test

### 2026-12-02 08:53 -- `ragnart collateral confirm` is denied by Claude Code's auto-mode permission check

**What it is:** The unattended refresh (`docs/RAGNART-workflows.md` §2.4.4) ends a stale collateral item that needs no
change with `ragnart collateral confirm <label>`. In a scratch notebook, a headless Claude Code session following the
skill made the right decisions (it regenerated and committed the summary that a new resource belonged in, and decided
the deep dive needed only a confirm), but the auto-mode permission check denied the confirm as "Undermining
Oversight", so that item stayed stale. A scheduled refresh in auto mode therefore cannot finish at "fresh" whenever a
confirm is needed. Options: an allow rule for `Bash(ragnart collateral confirm:*)` in the Claude Code permission
settings of the hosts that run refreshes (the operator's decision); and whether the skill's wording of the step
explains to the session why a confirm is a validity check and not an override. To test: the confirm with the allow
rule in place, in a scratch session.

**Area:** skill, Claude Code integration

**Concern:** Notebook workflow (N workstream); unattended refresh

**Discovered:** 2026-12-02, N0 first-notebook trial, the scratch-session test of D67

**Trigger:** before the first scheduled refresh that needs a confirm

**Status:** open; to test

**Tracked:** this register.

### 2026-12-01 18:36 -- An invoked skill may not pick up a changed `SKILL.md` within a running session

**What it is:** In the N0 trial, the driver session invoked `/ragnart` again after hot fix 3 had changed
`skills/ragnart/SKILL.md` (live through the symlink `~/.claude/skills/ragnart`). The text injected into the session was
the previous version, hot fix 2's; the file on disk had the new rule. Earlier in the same session, after hot fix 2,
the new text had been picked up on re-invocation. So whether a running Claude Code session reloads a skill's text is
not reliable, and a skill change is known to reach only a session started after it. To test: the conditions under
which Claude Code re-reads a skill (mtime, symlink, the session's skill cache), on the client's version. Until then,
a skill change is announced with "start a new session". The hook and the status-line work of RAGNART mode depend on
the answer.

**Area:** skill, Claude Code integration

**Concern:** Notebook workflow (N workstream); deployment of skill changes

**Discovered:** 2026-12-01, N0 first-notebook trial, step 5, tests 5 and 6 (driver finding j)

**Trigger:** the next skill change; at the latest when the RAGNART-mode status line is built

**Status:** open; to test

**Tracked:** this register.

### 2026-12-01 17:34 -- `/ragnart status` and the page add without `RAGNART_CONFIG`

**What it is:** The `/ragnart` skill (`skills/ragnart/SKILL.md`) runs `ragnart status` and `ragnart add` but never
sets `RAGNART_CONFIG` or `--config`. By the code, both need the instance's configuration and exit 128 when it is
missing (`ragnart/cli.py`). On the aws registry nothing sets `RAGNART_CONFIG` in an ordinary shell, so a Claude Code
session started in a notebook folder is expected to fail both commands, while `/ragnart ask` (`where` plus the
client card) works. To test: from a session in the trial notebook, `/ragnart status` with and without `RAGNART_CONFIG`
in the session's environment. The result moves this item to §1 or closes it, and feeds the item "No default
`RAGNART_CONFIG` on a notebook's host".

**Area:** notebook, skill

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, by reading the skill and the CLI

**Trigger:** the N0 trial's first session in the notebook folder

**Status:** open; to test

**Tracked:** this register.

## 3. Future / to decide

### 2026-12-02 09:50 -- Drafts: the agent's working documents, apart from collateral

**What it is:** In the N0 trial the driver session created collateral it was not asked for. Collateral is deliberate:
produced when the operator asks, for a stated purpose, indexed and cited as evidence. Documents an agent writes on its
own (drafts, work in progress, scratch) bring stale references and incomplete content into the evidence. Agreed with
the operator (2026-12-02), to build after the status-line work (D68), with a second pass on the status line:
- **A new managed folder `drafts/`**, beside `resources/`, `collateral/` and `inbox/` (not `inbox/`, whose role is
  captured pages awaiting keep or drop, N14). Drafts are not indexed: `commit` skips them as it skips `inbox/`. They are
  not shown by `collateral show` and are never cited as evidence under `strict`.
- **The agent keeps drafts current:** the unattended refresh writes there. A draft has no freshness status.
- **Collateral is the operator's:** the operator adds, edits, deletes or regenerates collateral freely, and `commit`
  indexes it as today, with no gate on its origin. The skill never writes into `collateral/` and never acts on
  collateral unasked. An unattended refresh does not regenerate or confirm collateral, so the auto-mode denial of
  `collateral confirm` no longer blocks it.
- **Freshness of collateral is advisory:** the skill and the status line say that a collateral file is stale (D67);
  updating it is the operator's decision.
- **Drafts in answers:** `/ragnart ask` does not read drafts by default. The skill may ask the operator whether to
  start a draft on a topic; the operator decides.
- **Promotion is deliberate, by a dedicated verb:** `ragnart promote drafts/<file> [--as <name>]` copies a snapshot of
  the draft into `collateral/` (the draft keeps evolving), records the collateral's origin (draft path, content hash,
  time), runs the strict format check, and commits that file, which validates it. Promoting the same draft again
  updates the same collateral label. Not an overload of `commit` or `add`, whose meanings differ; not "publish", which
  names the publication of a notebook's record.
To settle in the second pass: the status-line fields (a Drafts line; stale collateral shown as advisory), the
rewrite of the refresh loop (`docs/RAGNART-workflows.md` §2.4.4) and of the skill's refresh section for drafts, and
whether `init` creates `drafts/` for every notebook.

**Area:** notebook, CLI, skill, status line

**Concern:** Notebook workflow (N workstream); collateral (N17)

**Discovered:** 2026-12-02, N0 first-notebook trial (the operator's review of unrequested collateral)

**Trigger:** after D68 (the status line) is merged

**Status:** open; design agreed; to build

**Tracked:** this register; `docs/Implementation-plan.md` N14, N17.

### 2026-12-02 00:44 -- The registry search workflow's mode, `/ragnart grounding` and `/ragnart exit` are not built

**What it is:** The restructuring of `docs/RAGNART-workflows.md` into a registry search workflow
and a notebook workflow (`docs/RAGNART-design.md` D66) documents three parts of the registry
search workflow that are not built: the workflow's persistence (a follow-up question searched
with the last request's registries and scope, until the workflow is left), `/ragnart grounding
strict|open`, and `/ragnart exit`. Today each `/ragnart search` stands alone, grounding is always
`strict`, and there is no way to leave the workflow within a session.

**Area:** skill, registry search

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, the registry-search / notebook workflow docs restructuring

**Trigger:** N18 (the completed `/ragnart` skill) and N19 (the status line); not a blocker

**Status:** open; documented, not built

**Tracked:** this register; `docs/Implementation-plan.md` N18, N19; `docs/RAGNART-design.md` §8.1, §8.2, §8.4, D64, D66; `docs/RAGNART-workflows.md` §3.

### 2026-12-02 00:38 -- No defined collateral format; citations are not links

**What it is:** Nothing in RAGNART defines how a collateral file is written. Workflow §4.4 asks only that a collateral
cite each resource by its label, and the skill has no collateral action (not built). In the N0 trial the driver
invented an entry form (`Sources: Resource-N · <URL>`), and a second style (a bare `[Resource-N]`) appeared in other
files. Neither is a Markdown link, so a reader cannot click through to a source, and two styles live in one notebook.
The form then got fixed in place by the observer's acknowledgement, by hot fix 3's rule ("the URL as written in the
collateral entry") and by the driver's refresh prompt. The pilot user's requirement:
- A standard layout, defined by the skill's collateral action and referenced from workflow §4.4: a `Sources:` list
  per entry, one `- [Resource-N](<url>)` per source; inline citations in the same form; never a bare label or a label
  without a link.
- A resource with no page URL links to its notebook path, `[Resource-N](resources/<file>)` (to decide).
- The rules used so far by hand written down with it: the front matter, the "(inferred)" mark, attribution of a claim
  to its vendor.
- A lint: `ragnart commit` or a `ragnart collateral check` warns about bare labels and labels without a link.
Compatibility, checked against the deployed code: `[Resource-12](<url>)` counts as citing Resource-12 (whole-word
match), and `Resource-1` does not match inside it, so freshness and the "Not yet in the collateral" block behave the
same. The skill's citation rules read the URL from the text; their wording becomes "the link target".

**Area:** skill, notebook, CLI

**Concern:** Notebook workflow (N workstream); librarian answers (citations); collateral (N17)

**Discovered:** 2026-12-02, N0 first-notebook trial, the pilot user reading the collateral

**Trigger:** after the workflows restructure (D66) lands, since it touches the same skill and workflow text; a planned
change, not a hot fix, and it needs a new session to pick up the skill

**Decisions (operator, 2026-12-02):**
- Who builds it: decided after the status-line work (D66) is done.
- A resource without a page URL links to its notebook file, relative to the collateral file:
  `[Resource-N](../resources/<file>)`.
- Strict: a bare label, a label without a link, an unknown label or a link that does not match the label's provenance is
  a consistency error, not a warning. The check exits 1 and a commit of such collateral is refused. Which plain-label
  passages are allowed (front matter, a coverage line naming label ranges) is part of the format.
- No retroactive fixes: existing collateral is converted by hand where needed.
- Citations may sit inline in a line, as long as each is a link, so the rendered Markdown shows it as one.
- Answers cite as links too: every reference, in collateral and in `/ragnart ask` answers, is a URL.
- A skill change is tested in scratch sessions, never by retrofitting a long-running session; a durable scheduled task
  surviving a session restart is tested on a scratch job.

**Status:** open; requirements and decisions stated; the builder to decide after D66

**Tracked:** this register; `docs/Implementation-plan.md` N17, N18.

### 2026-12-01 23:40 -- Collateral design assumes several collateral files per notebook

**What it is:** A lesson from the N0 trial. Hot fix 2 had `ragnart collateral show`, with no argument, read the
collateral only when a notebook held exactly one item; with several it refused and listed them, and `/ragnart ask`
answered search-only, so that the model never chose which collateral to read. That held while the trial notebook had
one collateral file, and four acceptance tests passed. The trial then added two topical deep dives at the operator's
request, and from that commit on every overview question would have got "no good hits" with the summary in place: a
silent regression of behaviour that had passed. The driver predicted it before any overview question ran against
three collateral files; hot fix 4 shows every collateral file, with the union freshness rule. The lesson, in the
operator's words: "A workflow that encourages adding focused deep dives can't have a 'one document only' rule." A
general summary plus topical deep dives is the expected pattern, not an edge case, and every collateral design
decision assumes several collateral files per notebook from the start. Items to re-check against that assumption:
- "A label mentioned in a collateral counts as cited";
- "Freshness over several collateral files is a union" (resolved by D67, 2026-12-02: freshness is per collateral
  item and time-based, and the register item was removed; see `docs/v0--Implementation-log.md`, N0 section);
- "`collateral show` grows with every resource the collateral does not cite";
- whether a collateral file declares its scope (`sources:` or a topic in the front matter, N17), so that freshness and
  routing can be per scope.

**Area:** notebook, CLI, skill

**Concern:** Notebook workflow (N workstream); stale collateral (N17)

**Discovered:** 2026-12-01, N0 first-notebook trial, step 6 (driver's prediction; hot fix 4)

**Trigger:** the N design discussion of collateral; N17

**Status:** open; to decide (the assumption is settled, the related items are to re-check)

**Tracked:** this register; `docs/v0--Implementation-log.md`, N0 section (hot fix 4); `docs/Implementation-plan.md` N17.

### 2026-12-01 19:22 -- A label mentioned in a collateral counts as cited

**What it is:** `ragnart collateral show` decides that a collateral cites a resource when the resource's label occurs
in the collateral's text as a whole word (`_label_cited` in `ragnart/notebook.py`). Any mention counts, including one
that says the resource is not covered: a collateral whose coverage line names the first and last label of a range
"used elsewhere" counts those two as cited and the labels between them as new. The freshness count is then wrong in
both directions. To decide: count only labels written in citation form (`[Resource-N]`, or a `Source:`/`Sources:`
line), with the collateral convention documented; or keep "a mention counts" and document it for collateral writers.
The first changes what collateral writers must do, the second keeps a known false "cited".

**Note (D67, 2026-12-02):** Since D67 this mechanism governs only the coverage count (`N uncovered`, the "Not yet in
the collateral" block). It no longer affects staleness, which is decided by time per collateral item. The open
decision above is unchanged.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream); stale collateral (N17)

**Discovered:** 2026-12-01, N0 first-notebook trial, the first scheduled refresh (driver finding k)

**Trigger:** N17 (`sources:` in the front matter), which replaces label matching with declared sources

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` N17.

### 2026-12-01 18:45 -- A recurring collateral refresh needs a live Claude Code session

**What it is:** Pulling pages into a notebook and committing them can run unattended (cron), but regenerating its
collateral needs the model. The N0 trial runs the whole cycle (pull, commit, regenerate the collateral when new
resources arrived, commit, check `fresh`) as a scheduled task of the driver's Claude Code session, twice a day. A
tick fires only while that session is open and idle. Without it, the pull still runs, and answers still cover the new
resources from the "Not yet in the collateral" block, but the collateral itself goes stale. To decide: whether a
notebook's recurring refresh is a supported workflow, and if so its form: a headless `claude -p` run per tick, a
skill action, or a documented operator routine. Related: capture (N15), collateral and stale collateral (N17).

**Area:** notebook, skill, Claude Code integration

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, the scheduled feed pull (Dec 1 to 5)

**Trigger:** the N design discussion; N15 or N17, whichever comes first

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` N15, N17.

### 2026-12-01 18:27 -- `collateral show` grows with every resource the collateral does not cite

**What it is:** `ragnart collateral show` prints the full text of every resource the collateral does not cite, so
that an overview answer covers new material. Its output, which the skill reads whole into the session, grows with
the gap: in the N0 trial, 18 uncited pages from a public feed made it 693 lines and 69 KB. A notebook that adds pages in bulk
(a feed, capture N15) and regenerates its collateral rarely can reach a size the session cannot hold. To decide: a cap
on the block (the newest first, the rest named only), a summary form of each uncited resource, or a prompt to
regenerate the collateral above a threshold.

**Area:** notebook, CLI, skill

**Concern:** Notebook workflow (N workstream); librarian answers

**Discovered:** 2026-12-01, N0 first-notebook trial, before test 5 (staleness)

**Trigger:** the first notebook whose uncited block passes about 100 KB; at the latest N15 (capture)

**Status:** open; to decide

**Tracked:** this register.

### 2026-12-01 18:19 -- RAGNART mode in the Claude Code status line, as orchestra mode is shown

**What it is:** A Claude Code session working in a notebook shows nothing of it: not the notebook, its registry,
the grounding, nor what the skill is doing. The operator wants a RAGNART mode that mirrors the orchestra mode of
`/brain` and `/duo`: an explicit enter and exit, a badge while the mode is on, and the workflow with its stages listed and
the current stage marked. The proposal is as follows.

- **Enter, implicitly (operator decision):** a session whose working directory is in a notebook folder is in
  RAGNART mode.
  - The status-line block finds the notebook on every refresh, by walking up from the session's `cwd` to the nearest
    `.ragnart/project.toml`. A session started afresh in a notebook folder therefore shows the badge at once, with no
    `/ragnart` command.
  - A session-start hook (N19's hook, brought forward) writes the session's marker, and tells the model that the
    session is in a notebook under `strict`, so that a plain question is answered through `/ragnart ask`.
  - `/ragnart open` and creation from a session (N8, N9) also enter.
- **No exit (D64):** there is no `/ragnart exit`. A session leaves its notebook only by ending; a widening inside the
  session is a change of scope or grounding, shown on the badge. The badge follows the session's marker, not its
  current directory, so a `cd` out of the folder does not hide it. A transcript-UUID liveness check, as orchestra has,
  keeps a dead session's badge from showing.
- **State:** `~/.claude/ragnart/sessions/<session_id>/state.env` holds `RAGNART_MODE=notebook`, `NOTEBOOK`,
  `NOTEBOOK_PATH`, `REGISTRY`, `GROUNDING`, `WORKFLOW`, `STAGES` and `STAGE`.
- **Stages:** the skill rewrites `STAGE` before each step. The workflows are ask (query, search @<registry>,
  collateral, answer, done with good_hits and the route), add (copy k/N, commit, indexed) and commit (submit, wait,
  indexed). Idle shows the last result.
- **Badge:** one line per kind of notebook content, each with its states spelled out in the words of the CLI's
  `commit` and `status` output:

  ```
  RAGNART · Notebook <name> (<path>) · @<registry> · strict · ask [query ✓ → search ✓ → collateral ▶ → answer]
  Resources   23 · indexed 23 · pending 0 · refused 0 · failed 0 · uncommitted 0
  Collateral   1 · Collateral-1: committed · fresh
  ```

  When idle, line 1 ends with the last result (`· last: ask · good_hits K · via Collateral-1`).
  - indexed, pending, refused and failed are the item's outcome in `index.json`.
  - uncommitted is a file the index does not know, or whose mtime is newer than its entry.
  - removed, shown only when not zero, is an entry whose file is gone.
  - Each collateral file shows committed or uncommitted, and fresh or `stale (N: Resource-24, …)` (three named,
    then `+k`), as `ragnart collateral show` reports. Several collateral files show three, then `+k more`.
  - The Resources and Collateral lines always show. An Inbox line (N14) and a References line (N4, N5) show only
    when they hold something.
  - To verify at build time: that the Claude Code version renders a multi-line status line. If not, the same fields
    go on one line, separated by `‖`.
- **Code:** in the repository, beside the skill. The global status-line script calls it from a sentinel block, as it
  does for orchestra. The block reads only local files: no network, no Python per refresh.

It is N19's status line and session-start hook, brought forward. A `ragnart` command
typed in a shell does not move the stages.

**Area:** skill, Claude Code integration

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, operator request during step 5

**Trigger:** not a blocker (operator, 2026-12-01): built asynchronously to the N0 trial, after the step 5 acceptance run

**Status:** open; layout and implicit entry agreed with the operator; to build

**Tracked:** this register; `docs/Implementation-plan.md` N19; `docs/RAGNART-design.md` §7.4, D64.

### 2026-12-01 18:00 -- No supported way to ask a notebook which page URLs it holds

**What it is:** A recurring pull of web pages into a notebook (the N0 trial's pull of pages from two public RSS
feeds, twice a day) has to skip pages already added. The only record of a page's URL is
`.ragnart/provenance/<label>.json` (`origin.url`), and `.ragnart/` belongs to RAGNART (design §4.5), so a tool that
reads it depends on an internal format. `add --page-url` of a URL already present copies the page again under a new
name and label. To decide: a read-only query (`ragnart ls-files --urls`, or the provenance origin in `ls-files`
output), and/or `add --page-url` reporting a URL already present, as it reports the same bytes as `already present`.
Related: no notebook-level feed or subscription source; capture (N15) is the designed route for pages. A recurring pull must deduplicate by URL, not by publish time: a feed can publish an item with an earlier publish time than the last pull (seen in the N0 trial).

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, step 3 (the reusable feed pull)

**Trigger:** N12 (the rest of the CLI) or N15 (capture), whichever comes first

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` N12, N15.

### 2026-12-01 17:55 -- A page's URL does not reach the index, so an answer cannot cite it

**What it is:** `ragnart add --page-url` records the URL and fetch time only in the notebook's
`.ragnart/provenance/<label>.json`. `commit` sends the registry the label alone (intake `metadata` is
`{"label": "Resource-N"}`), and the Qdrant payload holds `source_path` `ragnart://<id>/resources/<file>`, the label and
no URL. The skill's citation rule prints `[<registry>/<label>] — <source_path>`, so an answer from a page cites its
`ragnart://` key, and a reader cannot follow it to the page. The URL is findable today only when the page's file
holds it in its own text (as the N0 trial's front matter does), or by reading the provenance file on the notebook's
host. To decide: carry the page origin (`url`, `fetched_at`) in the metadata of the upload and into the payload, and
have the skill cite the URL for a page; or have the skill read the provenance file. The first changes what is
indexed for a page (the bench gate applies) and works from any client; the second works only on the notebook's host.

**Area:** notebook, ingestion API, skill

**Concern:** Notebook workflow (N workstream); librarian answers (citations)

**Discovered:** 2026-12-01, N0 first-notebook trial, step 2 (21 pages committed; payload checked on aws)

**Trigger:** before the trial's collateral step depends on page citations; at the latest N15 (capture), which adds
pages in bulk

**Status:** open; to decide

**Tracked:** this register; `docs/RAGNART-design.md` §4.5 (`provenance/`), §8.

### 2026-12-01 17:34 -- Creating and opening a notebook from a session comes first in N

**What it is:** The intended way to create a notebook is from inside a Claude Code session, through the `/ragnart`
skill: `ragnart init` is plumbing, and the skill runs it in a subshell, makes the notebook the session's current
project, moves the shell into the folder, adds the session and relocates it (`docs/RAGNART-design.md` §7.3). None of
that is built: the skill has `ask`, `status`, `search`, `registry list` and the page add, so a notebook is created
from a shell and no session belongs to it. The N0 trial met this gap at its first step. To decide at the N checkpoint:
build N7 (the session's current project), N8 (creation from a session) and N9 (`/ragnart open`) first, before N1
(marker guards). They depend on N19 (the session-start hook) for resume, and N8 on the item "`init` does not print
the notebook's id, owner and index registry".

**Area:** notebook, skill

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (creating its notebook on aws)

**Trigger:** the N checkpoint, where the order of the N items is reviewed

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` N7, N8, N9, N18, N19.

### 2026-12-01 17:34 -- `init` takes no location

**What it is:** `ragnart init <name>` creates the folder `<name>` in the working directory (D32), and the name may
hold no `/` (D45), so a notebook cannot be created at a named path: the operator has to `cd` first, or run
`(cd <dir> && ragnart init <name>)`. D45 reserves `/` for names qualified by owner or group, a rule about the name,
not the place; `ragnart/notebook.py` `init` already takes the folder's parent as a separate argument. To decide:
`ragnart init <name> --in <dir>`, or `ragnart init <path>` with the name taken from the last path component and
checked by the same rule. The skill of N8 makes this less pressing, since it runs `init` in a subshell at the place
the operator named.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (creating its notebook on aws)

**Trigger:** the N design discussion; together with N8 and N12 (`init --from`), which touch the same command

**Status:** open; to decide

**Tracked:** this register; `docs/RAGNART-design.md` D32, D45.

### 2026-12-01 17:34 -- No default `RAGNART_CONFIG` on a notebook's host

**What it is:** Every `ragnart` command but `where`, `search` and `registries` needs the instance's configuration,
from `RAGNART_CONFIG` or `--config`, and there is no default path (`docs/RAGNART-workflows.md` §2.2). On the aws registry
the configuration is `<install root>/config/ragnart.yaml`, and nothing sets the variable in an operator's shell,
so `init`, `add`, `commit` and `status` each need it set by hand. To decide: a per-host default (for example a pointer
in `~/.ragnart/`, written by the setup tool), the variable set by the shell profile at setup, or the skill passing
`--config`. The choice must behave the same on Linux and macOS registries.

**Area:** CLI, configuration

**Concern:** Notebook workflow (N workstream); setup of a registry's host

**Discovered:** 2026-12-01, N0 first-notebook trial (creating its notebook on aws)

**Trigger:** the result of the item "`/ragnart status` and the page add without `RAGNART_CONFIG`"; at the latest N18

**Status:** open; to decide

**Tracked:** this register.

### 2026-11-30 -- What decides a notebook's registry at init

**What it is:** A notebook is a directory. It lives on one host with its own registry, or on a filesystem source shared with
another registry. A notebook has its own ingestion rules and a `.ragignore` at its top, so what matters is the registry a
notebook is created on at `init`, and not the crawl roots. As built by F1, `init` records the registry of the host's
`ragnart.yaml` (`registry.name`) as the notebook's index registry; the store row of the notebook is homed on that
registry's filesystem source; and the crawl re-reads the notebook through its registered path. To discuss: the
statement that a notebook outside every crawl root belongs to that registry's filesystem source, and what decides the
registry when a path could plausibly belong to either registry. Related F1 stopgaps tied to this question: the owner
of a notebook outside every crawl root is the single user of `ragnart.yaml`; `add` takes material only from paths
that the index registry admits, and other material only by reference (N5).

**Area:** notebook

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-11-30, F1 kickoff discussion

**Trigger:** the N design discussion, before N1 starts

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` F1 and N.
