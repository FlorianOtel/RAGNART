---
title: "RAGNART -- open issues, to be decided later"
created_at: 2026-11-30--17-03
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks session)
updated_by: Claude Code (Claude Opus 5.5, N0 first-notebook trial, observer session -- items from creating the trial notebook on aws); Claude Code (Claude Opus 5.5, 2026-12-01 -- D65: role-based wording in the init-registry item); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- new §3 item for the registry search workflow's mode, grounding and exit, D66; references to the workflows doc renamed); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D67 collateral freshness as a cache; collateral confirm); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- status line (D68): the status-line item is Status: built with its open parts; the registry search item: grounding and exit built, persistence open); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 drafts, promote, collateral format); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 review fixes); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D70 notebook permissions; D69 follow-ups); Claude Code (Claude Opus 5.5, 2026-12-02 -- promote is a one-off copy, D69 simplified)); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D71 OpenCode/octmux deployment); Claude Code (Claude Opus 5.5, 2026-12-03 -- forking a notebook; copy bug first; two closed items removed; N batches pointer)
updated_at: 2026-12-03--09-00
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

The order in which the items are taken up, in batches of one session each, is in `docs/Implementation-plan.md` §6 N,
"N batches". An item's **Tracked:** field names its batch where one is assigned.

Cite an item by this document and its heading title, not by its section number, since an item can move between
sections as its state changes, and its title does not change.

## 1. Bug fixes

### 2026-12-02 16:11 -- `commit` from a copy of a notebook folder takes over the original's record

**What it is:** A copy of a notebook folder keeps the original's `id`. The workflow says a copy is refused (an ERROR in
the NAS run log) and is not indexed, but that check is the NAS run's only: `ragnart commit` run in the copy publishes
the notebook's record with the copy's path, and indexes the copy's files under the original's keys
(`ragnart://<id>/...`). Seen in the D69 review: a reviewer committed in a temporary copy of the scratch notebook; the
registry's record then pointed at the temporary folder and held a collateral entry with no file in the original. A
commit from the original folder repaired both (the record re-published, the extra entry deleted). Fix: `commit` (and
`promote`, `add`) refuse when the registry's record for this id names another existing path, saying the folder is a
copy and how to make it a notebook of its own (`init --from`, N12).

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-02, D69 docs review (a commit in a copy of the scratch notebook)

**Trigger:** soon: a recursive copy is the first thing an operator tries to fork a notebook (see the item "Forking a
notebook: a throwaway exploration of a notebook's material"); at the latest before notebooks are copied for real

**Status:** open; first in batch NB1

**Tracked:** this register; `docs/RAGNART-workflows.md` (copying a notebook folder); `docs/Implementation-plan.md` N12
and the N batches (NB1).

### 2026-12-02 15:55 -- A promote is not rolled back when its commit fails in transit

**What it is:** `ragnart promote` writes the collateral snapshot and its provenance, then commits that one file. A format
refusal puts the previous collateral file and provenance back (or removes the snapshot of a promotion to a new file). A failure
in transit after the files are written (the registry cannot be reached, a request is lost) does not: the snapshot and its
provenance stay, the command reports the failure, and the index may still hold the old hash, so the file shows as
`uncommitted` until the next `commit` submits it. Fix: restore the previous state when the commit reports no outcome for
the file, as the format refusal does.

**Area:** notebook, promote

**Concern:** Notebook workflow (N workstream); collateral (D69)

**Discovered:** 2026-12-02, by reading the code of `promote` (D69)

**Trigger:** before `promote` is used on a notebook whose registry is not reliable

**Status:** open

**Tracked:** this register; `docs/RAGNART-workflows.md` §2.6 (`ragnart promote`); `docs/RAGNART-design.md` D69.

### 2026-12-02 15:55 -- `1 resources`: the count in the uncited block is not pluralised

**What it is:** `ragnart collateral show` prints `## Not yet in the collateral (1 resources)` when one resource is uncited.
Fix: `(1 resource)` for one, as the other counts read. The status line's `N uncovered` is not affected.

**Area:** CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-02, the first `collateral show` of a notebook with one uncited resource (D69 pass 2)

**Trigger:** any change to `collateral show`; cosmetic

**Status:** open

**Tracked:** this register.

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

**What it is:** In a scratch notebook, a headless Claude Code session following the skill's unattended refresh had to
end a stale collateral item that needed no change with `ragnart collateral confirm <label>`, and the auto-mode permission
check denied the confirm as "Undermining Oversight". Re-scoped by D69: the unattended refresh no longer calls `confirm`.
It updates drafts and never touches collateral, so a scheduled refresh is not blocked by this check. What is still open is
an operator's own `confirm`, run from a session in auto mode, which may be denied the same way. Options, for the operator:
an allow rule for `Bash(ragnart collateral confirm:*)` in the Claude Code settings of the hosts that run confirms by hand;
and whether the skill's wording explains that a confirm is a validity check and not an override. To test: a confirm run by
the operator in an auto-mode session, with and without the allow rule.

**Area:** skill, Claude Code integration

**Concern:** Notebook workflow (N workstream); collateral freshness (D67, D69)

**Discovered:** 2026-12-02, N0 first-notebook trial, the scratch-session test of D67

**Trigger:** the operator's first confirm from an auto-mode session

**Status:** open; narrowed by D69; to test

**Tracked:** this register; `docs/RAGNART-workflows.md` §2.4.4, §2.6; `docs/RAGNART-design.md` D67, D69.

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

### 2026-12-03 08:58 -- Forking a notebook: a throwaway exploration of a notebook's material

**What it is:** The operator wants to explore a tangent from a notebook's material, most likely a throwaway discussion,
without changing the notebook: the notebook equivalent of forking a Claude Code session. What exists:

- A read-only exploration needs no notebook fork. A fresh session in the notebook folder, or a fork of the current one
  (`claude --resume <id> --fork-session`), with `/ragnart grounding open`, reads the notebook and writes nothing to it.
  A scratch document goes in `drafts/`, which is never indexed, and is deleted afterwards.
- A recursive copy (`cp -r`, `rsync`) of the folder keeps the original's `id`. Reading in the copy is harmless: `ask`
  searches the original's index by id. Writing is not: `add`, `commit` or `promote` in the copy takes over the
  original's registry record (the bug "`commit` from a copy of a notebook folder takes over the original's record"),
  and the NAS run reports the copy as an error.
- An exploration that adds material needs a notebook of its own: `ragnart init` in a new folder, the resources it needs
  added again (pages with `--page-url`, so their URLs are kept), and the folder deleted afterwards; the next NAS run
  drops its record. It works, by hand, and indexes the copied resources again.

To decide: whether `ragnart init --from <notebook>` (N12) is the fork: a new id, the resources copied byte-identical
with their provenance, drafts optionally. No `/ragnart fork` in the skill: session forking is the harness's, and the
skill names the read-only route.

**Area:** notebook, CLI, skill

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-03, N0 pilot (the operator, an exploration based on the trial notebook)

**Trigger:** the copy guard (batch NB1) and `init --from` (batch NB4)

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` N12 and the N batches (NB1, NB4).

### 2026-12-02 22:57 -- The badge needs octmux and the notebook on the same host

**What it is:** The octmux badge runs the shared renderer on octmux's own host, in the session's working directory, so
the notebook must be on that host. A remote OpenCode server, or an octmux on another machine than the notebook, shows
no badge. The plugin and the permissions do not have this limit: they run in the server process, and the notebook is
read there.

**Area:** OpenCode integration, octmux badge

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-02, octmux live test (Option A of the plan: local renderer, same host assumed)

**Trigger:** a need to use octmux against a server or a notebook on another host, which needs a design decision (a
renderer on the server, or a published badge)

**Status:** open, by design (D71); documented in `docs/RAGNART-statusline-install.md`, OpenCode section

**Tracked:** `docs/RAGNART-design.md` D71; octmux `docs/Stage16.md`

### 2026-12-02 22:57 -- A plugin code change needs a restart of the OpenCode server

**What it is:** The OpenCode plugin watcher re-imports a changed `ragnart.js`, but the server process keeps the old module
in its ESM cache, so the change is not used until `opencode-cli serve` is restarted. Quitting and reopening the desktop
app does not restart the server.

**Area:** OpenCode integration (plugin)

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-02, octmux live test (a fix did not take effect until the server restarted)

**Trigger:** a change to `skills/ragnart/opencode/ragnart.js` or to the hook it calls

**Status:** documented (restart note in `docs/RAGNART-statusline-install.md`, OpenCode section); D71 records it as an
operational rule

**Tracked:** `docs/RAGNART-design.md` D71; `docs/RAGNART-statusline-install.md`

### 2026-12-02 22:57 -- The session record must return `permissions` for the append to be safe

**What it is:** The plugin appends the RAGNART rules to a session's existing permissions. It reads them with
`ctx.session.get({ sessionID })` and writes with `ctx.session.update`, which replaces the whole list. If an OpenCode
build stops returning `permissions` on the session record, a session with rules looks empty, and the update would drop
them. The plugin then skips the update when the field is not a list, but it cannot tell an absent field from an empty
ruleset on such a build. Checked against OpenCode source commit 445143a4b3 (`PublicSessionInfo`, `packages/protocol/src/groups/session.ts`).

**Area:** OpenCode integration (plugin, permissions)

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-02, reading OpenCode's session protocol for the D71 permissions

**Trigger:** an OpenCode upgrade, or a change to the session record's shape

**Status:** documented limitation (`ragnart.js`, `applyPermissions`; `docs/RAGNART-statusline-install.md`, OpenCode
section); the plugin must not run on a build that drops the field

**Tracked:** `docs/RAGNART-design.md` D71; `skills/ragnart/opencode/ragnart.js`

### 2026-12-02 22:57 -- The OpenCode service's environment can carry a stray `CLAUDE_CODE_SESSION_ID`

**What it is:** The OpenCode background service of the test host had `CLAUDE_CODE_SESSION_ID` in its environment, inherited
from a Claude Code session. Under OpenCode (`OPENCODE=1`) the hook and the helper now read `OPENCODE_SESSION_ID` first
(commit 76a9282), so the stray variable is harmless. It stays in the service's environment until the operator removes it.

**Area:** skill (session state), OpenCode integration

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-02, octmux live test

**Trigger:** a change to the session-id precedence, or a session that reads its id from `CLAUDE_CODE_SESSION_ID` under
OpenCode

**Status:** mitigated by the precedence (documented in D71); the variable is not removed

**Tracked:** `docs/RAGNART-design.md` D71; `docs/RAGNART-statusline-install.md`

### 2026-12-02 18:46 -- A draft checked and left unchanged stays stale

**What it is:** A draft is stale when its modification time is older than the notebook's last resource change (D69;
the status line's Drafts row). The unattended refresh updates a stale draft from the new resources only, and leaves a
draft unchanged when nothing new belongs in it. That draft then stays stale for good, and every later refresh examines
it again against a growing set of resources. Drafts have no counterpart of `ragnart collateral confirm`. In the N0
trial the driver bumps the file's modification time (`touch drafts/<file>`) after deciding a draft needs no change,
which is what the rule means: checked, current as of now. To decide: whether that is the documented step of the
refresh (in the skill's refresh section and `docs/RAGNART-workflows.md` §2.4.4), or whether drafts get a recorded
"checked" time of their own.

**Area:** skill, notebook, status line

**Concern:** Notebook workflow (N workstream); drafts (D69)

**Discovered:** 2026-12-02, N0 first-notebook trial (the refresh after 13 new resources, one draft out of scope)

**Trigger:** the next change to the skill's refresh section

**Status:** open; to decide

**Tracked:** this register; `docs/RAGNART-design.md` D69.

### 2026-12-02 17:12 -- The notebook permissions template is broad: `mv` and `cp` can overwrite without asking

**What it is:** The template of D70 allows `Bash(mv *)` and `Bash(cp *)`. Claude Code matches these rules against the
command text, so they match a `mv` or `cp` anywhere in a command and run without a prompt; a `mv` or `cp` onto an existing
collateral or resource file overwrites it silently. `Bash(ragnart *)` also allows `ragnart promote` and
`ragnart collateral confirm`, the deliberate verbs. The operator accepted this on 2026-12-02. A narrower template was
offered and not taken: `ask` for `mv`, `cp`, `promote` and `collateral confirm`, `allow` for the read-only `ragnart`
verbs (`where`, `status`, `ls-files`, `collateral show`, `collateral check`, `search`).

**Area:** Claude Code integration, notebook permissions template

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-02, D70 review of the template's breadth

**Trigger:** a notebook file overwritten by a `mv` or `cp` nobody asked for, or the next change to the template

**Status:** accepted trade-off (operator, 2026-12-02); to revisit

**Tracked:** `docs/RAGNART-design.md` D70; `docs/RAGNART-statusline-install.md`.

### 2026-12-02 17:09 -- Scheduled notebook refresh: a durable scheduled task is denied by auto mode

**What it is:** The N0 trial ran its feed pull and refresh as a durable, recurring scheduled task of the driver's
Claude Code session. After the session was restarted inside the notebook folder, re-creating the task (`CronCreate`,
durable and recurring, twice a day) was denied by auto mode as "Destructive or Unwanted Actions". The old task had
been cancelled at the handover, so the notebook has had no scheduled refresh since; refreshes run when the operator
asks. A session-only task (`CronCreate` with durable=false, every 6 hours) was then created without a denial: only the durable variant was denied. A session-only task ends with its session and expires after 30 days. In the same session auto mode also denied a `mkdir`/`mv` of collateral into `drafts/` and a following `ls`
(fixed by a notebook-local permission file), and a headless scratch session had a `ragnart collateral confirm`
denied ("Undermining Oversight"). Points for the discussion:
- how an unattended notebook refresh is authorized (allow or ask rules for scheduled tasks, per notebook or global);
- whether a durable task's `.claude/scheduled_tasks.json` belongs inside a notebook folder (harmless to RAGNART:
  `commit` reads only `resources/` and `collateral/`, the NAS run never enters a notebook, and `.claude/` is in the
  global ragignore);
- who owns a task's expiry and its re-creation across session restarts;
- any future task needs a refresh prompt written for D69 (keep `drafts/` current; never regenerate or confirm
  collateral); the trial's handover prompt predates it.
Out of scope for RAGNART and for the N0 trial, by the operator's decision: long-running notebooks (multi-day events on
a loop of ingesting, curating and drafting, as the trial notebook is) are to be evaluated within the Claude Desktop
Assistant's long-running sessions, where this is recorded as CDA-14 ("Long-running notebooks: scheduled, multi-day
ingest, curate and draft loops"). No hot fix and no workaround in RAGNART.

**Area:** Claude Code integration (scheduled tasks)

**Concern:** out of RAGNART's scope; for discussion in the Claude Desktop Assistant context

**Discovered:** 2026-12-02, N0 first-notebook trial (the driver session restarted in the notebook folder)

**Trigger:** the operator's discussion of long-running agents (Claude Desktop Assistant)

**Status:** open; to discuss elsewhere

**Tracked:** this register; the Claude Desktop Assistant's register (CDA-14); "Notebook sessions in Claude Code's auto mode: deliberate actions are blocked, not
asked"; "A recurring collateral refresh needs a live Claude Code session".

### 2026-12-02 16:57 -- Notebook sessions in Claude Code's auto mode: deliberate actions are blocked, not asked

**What it is:** Built as D70 (`docs/v0--Implementation-log.md`, the N0 entry): the SessionStart hook writes
`<notebook>/.claude/settings.local.json` from `skills/ragnart/hooks/notebook-settings.local.json` when that path does
not exist, with `allow` for `Bash(ragnart *)`, `Bash(mv *)`, `Bash(cp *)`, `Bash(mkdir *)`, `Bash(ls *)` and `Bash(cd *)`,
and `ask` for `Bash(rm *)`. Ask rules are evaluated before the classifier, so these commands run or prompt rather than
being blocked. The hook never overwrites the file; the operator edits or deletes it. In the N0 trial, auto mode blocked
`ragnart collateral confirm` (in a scratch session) and a `mkdir`/`mv` of collateral into `drafts/`, and a following `ls`
was blocked as well. Not built: the user-level block, a standard entry in the operator's user settings and an
`autoMode.environment` line naming notebook folders as trusted working folders. `init` writes nothing into `.claude/`.

**Area:** Claude Code integration, skill, install doc

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-02, N0 first-notebook trial (session2, the drafts retrofit)

**Trigger:** a notebook session blocked in auto mode, or the user-level block being decided

**Status:** notebook-local rules built (D70); the user-level block open, to decide

**Tracked:** this register; `docs/RAGNART-statusline-install.md`; `docs/RAGNART-design.md` D70.


### 2026-12-02 15:55 -- A label is not kept across a rename

**What it is:** A renamed resource or collateral file is a removal plus a new item, with a new label, because a label is
never reused. A promoted snapshot carries `ragnart_label: <label>` in its front matter (D69), so the label of the old
item can be read from the file, but nothing reads it back. Option: at commit, keep the label of a file whose
`ragnart_label` names a label the index removed. Decide first whether a rename should keep the label at all: a citation
to the old label in other collateral would then point at the renamed file.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream); collateral (D69)

**Discovered:** 2026-12-02, D69 (the `ragnart_label` front matter, G2b)

**Trigger:** the first rename of a file that collateral cites

**Status:** open; to decide

**Tracked:** this register; `docs/RAGNART-workflows.md` §2.1; `docs/RAGNART-design.md` D69.

### 2026-12-02 09:50 -- Drafts: the agent's working documents, apart from collateral

**What it is:** Built (D69). `drafts/` is a managed folder beside `resources/`, `collateral/` and `inbox/`, created by `init`.
Its files are not indexed: `commit` skips them, and `status` and `ls-files` list each one as `not indexed (draft)`. `collateral
show` does not read them, and `/ragnart ask` reads one only when the operator names it. The status line's Drafts row shows
each draft as fresh or stale, by time, for display only. The unattended refresh updates stale drafts and never collateral,
and the skill never writes into `collateral/`. `ragnart promote drafts/<file> [--as <name>] [--replace]` is the only way a
draft becomes collateral: a snapshot in `collateral/`, its provenance (origin kind `draft`), and a commit of that one file
with the format check. A promotion is a one-off copy: nothing links the draft to the collateral afterwards, and updating a
collateral file is a promotion onto its name with `--replace`, which keeps its label.

**Still open:** a label is not kept across a rename (§3); a promotion is not rolled back on a transport error (§1). The
freshness of a draft is its file's modification time, so a copy made without preserving it reads `fresh`: this is
documented (`docs/RAGNART-workflows.md` §2.4.4) as a display-only limit.

**Area:** notebook, CLI, skill, status line

**Concern:** Notebook workflow (N workstream); collateral (N17)

**Discovered:** 2026-12-02, N0 first-notebook trial (the operator's review of unrequested collateral)

**Status:** built (D69); the open parts are listed under "Still open"

**Tracked:** this register; `docs/Implementation-plan.md` N14, N17; `docs/RAGNART-design.md` §7.3, D69; `docs/RAGNART-workflows.md` §2.4.4, §2.6.

### 2026-12-02 00:44 -- The registry search workflow's mode, `/ragnart grounding` and `/ragnart exit` are not built

**What it is:** The restructuring of `docs/RAGNART-workflows.md` into a registry search workflow
and a notebook workflow (`docs/RAGNART-design.md` D66) documents a part of the registry search
workflow that is not built: its persistence, a follow-up question searched with the last request's
registries and scope, until the workflow is left. Today each `/ragnart search` stands alone.
`/ragnart grounding strict|open` and `/ragnart exit` are built, minimally and state only (D68): the
grounding is per session and shown on the status line, and `/ragnart exit` leaves the workflow
outside every notebook.

**Area:** skill, registry search

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, the registry-search / notebook workflow docs restructuring

**Trigger:** N18 (the completed `/ragnart` skill); not a blocker

**Status:** partly built (2026-12-02, `ragnart-statusline` branch): grounding and exit built; persistence open, documented as Not built

**Tracked:** this register; `docs/Implementation-plan.md` N18, N19; `docs/RAGNART-design.md` §8.1, §8.2, §8.4, D64, D66, D68; `docs/RAGNART-workflows.md` §1.2, §3; `skills/ragnart/SKILL.md`.

### 2026-12-02 00:38 -- No defined collateral format; citations are not links

**What it is:** Built (D69). A collateral file is Markdown, and every `Resource-N` and `Collateral-N` in it is a link
`[Resource-N](<target>)`, inline, wherever it appears, fenced code included. The target of a resource is its page URL from
its provenance, else `../resources/<file>`; the target of a collateral item is its file relative to `collateral/`. The YAML
front matter and one `Coverage:` line (comma-separated labels, or ranges such as `Resource-1–Resource-12`) are the only
exemptions. `commit` refuses a collateral file that breaks the rule, on its own row, with each finding's line, text, exact fix
and reason, and exits 1; `ragnart collateral check` runs the same check on demand. A resource's page URL is listed by
`ragnart ls-files --links`. Answers cite as links as well (`skills/ragnart/SKILL.md`). No retroactive fixes: a collateral
file that predates the rule is checked when a commit next submits it.

**Still open:** the rules that are conventions and that the check does not enforce: a `Sources:` list per entry, the
`(inferred)` mark on a statement the resources do not state, and attribution of a claim to its vendor. Whether the check
should require any of them is to decide, after the first real collateral has been written under the rule.

**Area:** skill, notebook, CLI

**Concern:** Notebook workflow (N workstream); librarian answers (citations); collateral (N17)

**Discovered:** 2026-12-02, N0 first-notebook trial, the pilot user reading the collateral

**Status:** built (D69); the open parts are listed under "Still open"

**Tracked:** this register; `docs/Implementation-plan.md` N17, N18; `docs/RAGNART-design.md` D69; `docs/RAGNART-workflows.md` §2.4.4, §2.6.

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
regenerate the collateral above a threshold. The collateral itself adds to it: an overview question reads every
collateral section, so with three collateral files and nothing uncited the N0 trial's first overview question after
the session restart read 947 lines. A notebook with several deep dives pays that on every overview question; options
include reading only the sections a topic needs (a collateral topic or scope in its front matter), or a short summary
per collateral.

**Area:** notebook, CLI, skill

**Concern:** Notebook workflow (N workstream); librarian answers

**Discovered:** 2026-12-01, N0 first-notebook trial, before test 5 (staleness)

**Trigger:** the first notebook whose uncited block passes about 100 KB; at the latest N15 (capture)

**Status:** open; to decide

**Tracked:** this register.

### 2026-12-01 18:19 -- RAGNART mode in the Claude Code status line, as orchestra mode is shown

**What it is:** A Claude Code session working in a notebook showed nothing of it: not the notebook, its registry,
the grounding, nor what the skill is doing. The operator wanted a RAGNART mode that mirrors the orchestra mode of
`/brain` and `/duo`. The badge is built (`docs/RAGNART-design.md` §7.4, D68). The code is in `skills/ragnart/statusline/ragnart-statusline.sh`
(renderer), `skills/ragnart/bin/ragnart-stage` (state helper), `skills/ragnart/hooks/session-start.sh` (SessionStart hook) and
`ragnart/session_stage.py` (the CLI's writes to the state on `add` and `commit`), on branch `ragnart-statusline`, commit
4d464f9 and the commit that adds the skill, the install doc and these docs.

**What shipped:**

- The notebook badge, four lines (`RAGNART · Notebook …`, `Workflow`, `Resources`, `Collateral`) with the exact formats of
  `docs/RAGNART-workflows.md` §2.3.3, and the registry search badge, two lines (`RAGNART · Registry search …`, `Search` or
  `Last`). Nothing outside a notebook and outside the registry search workflow.
- The session state file, `${XDG_STATE_HOME:-~/.local/state}/ragnart/sessions/<session id>.env`, written by the skill
  through `ragnart-stage`, by `ragnart add` and `ragnart commit` (the idle summary), and by the SessionStart hook (the
  notebook). The renderer reads it by line and never sources it. The session's marker follows the session, not the
  working directory.
- `/ragnart grounding strict|open` and `/ragnart exit` (minimal, state only, D68). `open` is shown on the status line;
  `exit` is refused inside a notebook.
- The install is a hand-applied diff, `docs/RAGNART-statusline-install.md` (the status line block and one SessionStart
  entry). Nothing under `~/.claude` is changed by the repository.
- OpenCode: the renderer's `--format json` output, and `OPENCODE_SESSION_ID` read by the renderer and the helper. The
  OpenCode glue and the octmux badge are built (D71).
- The "N uncovered" count is not on the badge: it needs the content of every resource, a cost the badge does not pay.
  The coverage stays on the `ask` status line. Adding it later is additive.

**Still open:**

- The operator's install of the status line block and the SessionStart entry, after reading the diff in
  `docs/RAGNART-statusline-install.md`.
- A live check, in a fresh Claude Code session, that the status line renders the RAGNART lines as separate rows. Not done
  at build time. The install doc's fallback applies if it does not.
- Registry search follow-up persistence (a plain follow-up searched with the last request's registries and scope, with no
  `/ragnart search`). Not built; see the item "The registry search workflow's mode, `/ragnart grounding` and `/ragnart exit` are not built".
- `/ragnart scope` and `/ragnart source`, and the Inbox and References lines of the badge (`Inbox-<n>`, `Reference-<n>`):
  v0.4c.
**octmux badge (built, D71):** octmux, the terminal client for OpenCode, runs the shared renderer locally
(`ragnart-statusline.sh --format json`) every 5 seconds and on a session change, with its working directory and the
OpenCode session id, and shows the `lines` as rows under its status line. It is switched on by `ragnart.statusline` in
`~/.config/octmux/octmux.json` (the path to the renderer); without the key it is off. The code is on octmux's branch
`ragnart-badge`, commits 4faefd4 and f0c0785 (Stage 16). The live test of 2026-12-02 showed the rows. The badge needs
octmux and the notebook on the same host (see the item "The badge needs octmux and the notebook on the same host").

**Area:** skill, Claude Code integration

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, operator request during step 5

**Trigger:** the operator's install and the live multi-line check (each in "Still open")

**Status:** built (D68, D71); the open parts are listed under "Still open"

**Tracked:** this register; `docs/Implementation-plan.md` N19; `docs/RAGNART-design.md` §7.4, D64, D68, D71; `docs/RAGNART-workflows.md` §0.1, §2.3.3, §3; `docs/RAGNART-statusline-install.md`; octmux `docs/Stage16.md`.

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

**Status:** partly closed (D69): `ragnart ls-files --links` is built and answers the query (each resource's label, path and
page URL, empty when it has none); whether `add --page-url` reports a URL already present is still to decide

**Tracked:** this register; `docs/Implementation-plan.md` N12, N15; `docs/RAGNART-workflows.md` §2.6; `docs/RAGNART-design.md` D69.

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
