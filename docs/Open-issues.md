---
title: "RAGNART -- open issues, to be decided later"
created_at: 2026-11-30--17-03
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks session)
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

No open items.

## 2. To test

No open items.

## 3. Future / to decide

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
