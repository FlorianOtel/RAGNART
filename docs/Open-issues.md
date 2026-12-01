---
title: "RAGNART -- open issues, to be decided later"
created_at: 2026-11-30--17-03
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks session)
updated_by: Claude Code (Claude Opus 5.5, N0 first-notebook trial, observer session -- items from creating ReInvent-2026 on aws)
updated_at: 2026-12-01--17-52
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
print the id, owner, index registry, grounding and capture, in a form the skill can parse; `docs/RAGNART-workflow.md`
§2 and §7.1 show the new output.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (`ReInvent-2026` on aws)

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

**Discovered:** 2026-12-01, N0 first-notebook trial (`ReInvent-2026` on aws)

**Trigger:** any change to `ragnart/notebook.py`; at the latest before a notebook is read by a process running as
another user (F5)

**Status:** open

**Tracked:** this register.

### 2026-12-01 17:34 -- `status` prints only a header for an empty notebook

**What it is:** In a notebook with no files, `ragnart status` prints `ragnart project <name> at <folder>` and nothing
else: no counts and no line saying the notebook is empty. An empty notebook and a listing that failed look alike.
Fix: a line such as `no files in resources/ or collateral/`.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (`ReInvent-2026` on aws)

**Trigger:** none; can be fixed at any time, alone or with the `init` output item

**Status:** open

**Tracked:** this register.

## 2. To test

### 2026-12-01 17:34 -- `/ragnart status` and the page add without `RAGNART_CONFIG`

**What it is:** The `/ragnart` skill (`skills/ragnart/SKILL.md`) runs `ragnart status` and `ragnart add` but never
sets `RAGNART_CONFIG` or `--config`. By the code, both need the instance's configuration and exit 128 when it is
missing (`ragnart/cli.py`). On the aws registry nothing sets `RAGNART_CONFIG` in an ordinary shell, so a Claude Code
session started in a notebook folder is expected to fail both commands, while `/ragnart ask` (`where` plus the
client card) works. To test: from a session in `ReInvent-2026`, `/ragnart status` with and without `RAGNART_CONFIG`
in the session's environment. The result moves this item to §1 or closes it, and feeds the item "No default
`RAGNART_CONFIG` on a notebook's host".

**Area:** notebook, skill

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, by reading the skill and the CLI

**Trigger:** the N0 trial's first session in the notebook folder

**Status:** open; to test

**Tracked:** this register.

### 2026-12-01 17:34 -- The first scheduled NAS run with a notebook on aws

**What it is:** `ReInvent-2026` is the first notebook homed on the aws registry (`store.db` `projects` held only
`Global` before it). The scheduled NAS run (01:00, 07:00, 13:00, 19:00) is to publish the notebook's record again,
never enter the folder, and add no index entry for it (`docs/RAGNART-workflow.md` §5). To check after the next
run: the run log has no ERROR for the notebook; the `projects` row is unchanged (id, path, name, owner `florian`,
`home_source_id` `aws`); Qdrant `aws-physical-p1` has no point with its `project_id` and none under its path, unless
a commit added them.

**Area:** notebook, NAS ingestion

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (`ReInvent-2026` on aws)

**Trigger:** the aws registry's next scheduled NAS run, 2026-12-01 19:00

**Status:** open; to test

**Tracked:** this register.

## 3. Future / to decide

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

**Discovered:** 2026-12-01, N0 first-notebook trial (`ReInvent-2026` on aws)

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

**Discovered:** 2026-12-01, N0 first-notebook trial (`ReInvent-2026` on aws)

**Trigger:** the N design discussion; together with N8 and N12 (`init --from`), which touch the same command

**Status:** open; to decide

**Tracked:** this register; `docs/RAGNART-design.md` D32, D45.

### 2026-12-01 17:34 -- No default `RAGNART_CONFIG` on a notebook's host

**What it is:** Every `ragnart` command but `where`, `search` and `registries` needs the instance's configuration,
from `RAGNART_CONFIG` or `--config`, and there is no default path (`docs/RAGNART-workflow.md` §2). On the aws registry
the configuration is `/usr/local/RAGNART/config/ragnart.yaml`, and nothing sets the variable in an operator's shell,
so `init`, `add`, `commit` and `status` each need it set by hand. To decide: a per-host default (for example a pointer
in `~/.ragnart/`, written by the setup tool), the variable set by the shell profile at setup, or the skill passing
`--config`. The choice must behave the same on Linux and macOS registries.

**Area:** CLI, configuration

**Concern:** Notebook workflow (N workstream); setup of a registry's host

**Discovered:** 2026-12-01, N0 first-notebook trial (`ReInvent-2026` on aws)

**Trigger:** the result of the item "`/ragnart status` and the page add without `RAGNART_CONFIG`"; at the latest N18

**Status:** open; to decide

**Tracked:** this register.

### 2026-11-30 -- What decides a notebook's registry at init

**What it is:** A notebook is a directory. It lives on one host with its own registry (the Mac, `@aws`), or on the NAS
(`@home`). A notebook has its own ingestion rules and a `.ragignore` at its top, so what matters is the registry a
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
