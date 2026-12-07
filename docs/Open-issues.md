---
title: "RAGNART -- open issues, to be decided later"
created_at: 2026-11-30--17-03
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks session)
updated_by: Claude Code (Claude Opus 5.5, N0 first-notebook trial, observer session -- items from creating the trial notebook on aws); Claude Code (Claude Opus 5.5, 2026-12-01 -- D65: role-based wording in the init-registry item); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- new §3 item for the registry search workflow's mode, grounding and exit, D66; references to the workflows doc renamed); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D67 collateral freshness as a cache; collateral confirm); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- status line (D68): the status-line item is Status: built with its open parts; the registry search item: grounding and exit built, persistence open); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 drafts, promote, collateral format); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 review fixes); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D70 notebook permissions; D69 follow-ups); Claude Code (Claude Opus 5.5, 2026-12-02 -- promote is a one-off copy, D69 simplified)); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D71 OpenCode/octmux deployment); Claude Code (Claude Opus 5.5, 2026-12-03 -- forking a notebook; copy bug first; two closed items removed; N batches pointer); Claude Code (Claude Haiku 5.5 via /brain Actor, copilot session, 2026-12-03 -- NB1: thirteen items removed, the init item retitled to grounding and capture, the status-line and forking items trimmed); Claude Code (Claude Opus 5.5, 2026-12-03 -- RAGNART_CONFIG item: N0 evidence); Claude Code (Claude Opus 5.5, 2026-12-03 -- project memory and absolute paths on a notebook rename, move or copy); Claude Code (Claude Opus 5.5, 2026-12-03 -- work products outside the notebook); Claude Code (Claude Opus 5.5, 2026-12-07 -- add outside every crawl root; RAGNART_CONFIG item: second notebook's evidence; mail material, duplicate check, the `all` scope's echo; meeting transcripts); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- D72 to D75: RAGNART_CONFIG and add-outside-crawl-roots items decided; meeting-transcript origin decided; new item: updates and duplicates by uri); Claude Code (Claude Opus 5.5, 2026-12-07 -- references to A4, A5 and the external-origin part of NB6a now cite CF6 to CF8); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- item "No default `RAGNART_CONFIG` on a notebook's host" closed by NB6a, named in the log); Claude Code (Claude Opus 5.5, 2026-12-07 -- N checkpoint: detecting (re)ingestion of partial duplicates, tentative solution)
updated_at: 2026-12-07--21-44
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

### 2026-12-01 17:34 -- `init` does not print the notebook's grounding and capture

**What it is:** `ragnart init` prints the message `notebook <name> created at <folder> and published to the registry`,
then the notebook's `id`, `owner` and `index registry`. `docs/RAGNART-design.md` §7.3 (creation from inside a session,
step 1) has the operator see the folder, `name`, `id`, `grounding = strict` and `capture = on`, and the skill reads the
folder and the `id` from that output. The grounding and the capture are visible today only by reading
`.ragnart/project.toml`. Fix: print the grounding and the capture too, in a form the skill can parse;
`docs/RAGNART-workflows.md` §2.6 shows the output.

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial (creating its notebook on aws)

**Trigger:** before N8 (creation from inside a session), which depends on it; independent of every other item, so it
can be fixed at any time

**Status:** open for the grounding and the capture; the id, owner and index registry lines are built (batch NB1)

**Tracked:** this register; `docs/Implementation-plan.md` N8 and the N batches (NB1).

### 2026-12-07 -- The `all` scope's echo lists every notebook, so it reads as a restriction

**What it is:** with the default scope `all`, the registry's echo lists every project it holds (`ragnart/scope.py`
`resolve_scope`, the `all` branch), and the status line of `ragnart search` prints them
(`ragnart/cli.py` `_scope_text`): `scope all, global, project <name>`. A session searching outside every notebook read
`project <name>` as the search being narrowed to that one notebook. Fix: for `all`, print `all` alone (or with a
count of the notebooks it covers); list projects only when the scope names them. `--json` keeps the full echo.

**Area:** CLI (`search`), status line

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-07, a second notebook on aws (a search run from outside every notebook)

**Trigger:** independent; can be fixed at any time

**Status:** open; fix clear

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

## 3. Future / to decide

### 2026-12-07 -- Detecting (re)ingestion of partial duplicates

**What it is:** a notebook's material can come back in a changed form, which no exact check can recognise. The
case met: a deck made from a draft and promoted as collateral was uploaded to a document library, co-edited there,
and could then be fetched and added as a resource, so that the notebook's own synthesis returns as evidence (under
`strict`, answers would cite it as a source). After co-editing, neither the bytes nor the extracted text match, so
the duplicate checks planned in CF8 (same bytes, same text, several origins per resource) cannot catch it. The same
holds for a resource re-exported in another format, an edited version of a mail attachment, or a slide deck and the
document it was made from. Deciding at ingestion time that two different files carry the same material is not
practically possible.

Tentative solution, agreed with the operator at the N checkpoint (2026-12-07), to be tested in practice:
1. A deck (or any non-Markdown file) can be collateral. It is indexed as is; OCR of images and charts comes with F2.
   `promote` records the draft it was made from, and that draft's citations count as the collateral's for
   staleness (D67 as changed: only cited resources make a collateral stale).
2. A collateral records the URI of its primary copy on an external system (D72 identity), set by
   `promote --primary-copy <uri>`, not by a front-matter convention. `add --origin <uri>` naming a collateral's
   primary copy is refused: `this is Collateral-N's primary copy; refresh the collateral instead`. The identity holds
   after co-editing, since a document library's item ids survive edits, renames and moves.
3. Refreshing from the primary copy is a collateral operation that replaces the collateral's file and keeps its
   label (`promote` from a file with `--primary-copy`, or `collateral refresh <label> <file>`), never an `add`.
Not covered: a partial duplicate with no recorded identity (a copy forwarded by mail, a re-export saved elsewhere).
Similarity detection is not planned: it is an opinion, and at most a later report ("similar to Resource-N").

**Area:** notebook, collateral, `add`, `promote`

**Concern:** Notebook workflow (NB thread, NB5); CF8; F2 for decks and charts

**Discovered:** 2026-12-07, the N checkpoint (the first notebook's talk deck, co-edited in a document library)

**Trigger:** NB5 (collateral and citations) and CF8; tested on a notebook whose collateral is a deck with a primary
copy outside it, before the rule is final

**Status:** open; tentative solution agreed, to be tested in practice

**Tracked:** this register; `docs/Implementation-plan.md` NB5, CF8, F2.

### 2026-12-07 -- Updates and duplicates by uri

**What it is:** once an external item's identity is a URI (D72) recorded by `add --origin` (D73), two questions
follow. Re-adding: when `add --origin <uri>` names a URI a resource of the notebook already carries, whether the
resource is replaced in place (same label, new content) or refused. Duplicates: when the same item arrives under
two URIs, which RAGNART cannot tell apart, since it never resolves a URI. RAGNART matches by the URI string only;
keeping a URI stable under a rename, a move or a re-fetch through another access path is the job of the side
repository that reaches the system. Linked to "No way to ask whether a file is already a notebook's resource, by
content", which covers same bytes under no or different URIs.

**Area:** notebook, CLI (`add`), origin

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-07, the external-systems design discussion

**Trigger:** NB7 (CF8); the first external item re-added after a change at its source

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` CF8 and the N batches (NB7); `docs/RAGNART-design.md` D72, D73.

### 2026-12-07 -- No path to add a meeting transcript (AYA) to a notebook

**What it is:** asked to "add the AYA meeting as a resource", a session found no route. The AYA MCP has no export and
does not give the meeting's folder, so the session located `~/.local/share/aya/meetings/<meeting_id>/` with `find`,
rendered its `transcript.jsonl` (one line per ASR fragment of about three seconds) to Markdown with its own script,
recorded the meeting id, the session name, the start and end and the engine in front matter, and hand-placed the file
in `resources/`. It also dropped AYA's reader note, which is addressed to an AI reader and, once indexed, would be
served back as evidence. To decide: the canonical route (an AYA export, or `add` of a meeting by its id, recorded as
`aya://meetings/<meeting_id>`, the form CDA already uses); whether the resource is the raw `transcript.jsonl` or a
rendering; whether consecutive lines of one speaker are merged into one chunk-friendly paragraph (the fragments split
sentences across retrieval chunks); and whether a speaker's inferred name ever enters the resource (today only the
operator is named, the others are raw labels).

**Area:** notebook, skill, origin (with AYA)

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-07, a second notebook on aws (its meeting was recorded by AYA)

**Trigger:** NB7 (inbox and capture), with the origin question of the item on `add` outside every crawl root; or an
AYA export

**Status:** origin decided (D72, D73): the meeting recorder's own form `aya://meetings/<meeting_id>`, recorded by `add --origin` once CF6 is built. Still open: the canonical route (an export, or `add` of a meeting by its id); the raw `transcript.jsonl` or a rendering; merging consecutive lines of one speaker; whether an inferred speaker name enters the resource. Interim: the session's rendering, hand-placed, with the meeting id in front matter.

**Tracked:** this register; `docs/Implementation-plan.md` N batches (NB7); `docs/RAGNART-design.md` D72, D73.

### 2026-12-07 -- No way to ask whether a file is already a notebook's resource, by content

**What it is:** asked to add a file from the operator's downloads folder, a session found by its own `shasum` that the
file was byte-identical to an existing resource, and did not add it. RAGNART keeps each managed item's
`content_hash` (`ragnart/notebook.py`), but no command answers "is this file already here?", and `add` does not warn on
a file whose content an existing resource already has. To decide: whether `add` reports such a file (as
`duplicate of Resource-<n>`, adding nothing, or adding with a warning), or a read-only query does it, so a session does
not hash files itself. The same material also arrives by routes that give no content before a download: an attachment shared again in
a chat (same name and size, not fetched); a check by name and size, before the download, would serve there.

**Area:** notebook, CLI (`add`, `ls-files`)

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-07, a second notebook on aws

**Trigger:** NB7 (inbox and capture), where the same material arrives by more than one route

**Status:** open; to decide

**Tracked:** this register.

### 2026-12-07 -- `add` refuses a file outside every crawl root, so material fetched to a temporary folder cannot be added

**What it is:** `ragnart add` admits a file only when the notebook's index registry admits its real path; the one
exception is a saved page (`--page-url`, `--fetched-at`), admitted from anywhere but a denied real path
(`ragnart/notebook.py` `filesystem_path_refusal(..., under_crawl_root=page_url is None)`). Material that a session
fetches itself lands in a temporary folder first: an email attachment, an email converted to Markdown, a file
downloaded from a document library. `add` refuses it ("lies outside every crawl root of the filesystem source"), and the
only way in is to stage it under a crawl root, which puts scratch files in the operator's own folders. Making the
temporary folder a crawl root would index scratch. Decided (D72 to D74): `add --origin <uri>` admits such a file (outside
every crawl root of every registry, not under a denied path) as it admits a saved page, since the copy in `resources/`
lies under the notebook's root anyway, and records its origin (an email's message id, a document library's URL, "given
by the operator") for any format, binary included, because the temporary file it came from is gone once the folder is
cleaned. A file of another registry still enters only by reference (N5).
The skill has the same gap: its one recipe for outside material is a web page (`pages`: web-fetch, then
`add --page-url`), which cannot reach a source behind the operator's sign-in (a mail web view) and would record a
false origin. In that notebook the session improvised: it fetched the attachment through the mail MCP (into the MCP's
own downloads folder, outside every crawl root), and, asked for "each email as an individual reference", transcribed an
HTML thread into one Markdown file per message, so their provenance is the agent's transcription, not the raw message.
To decide with the above: a skill recipe for mail material (attachment as is; a message as Markdown or as the raw
`.eml`) and what origin it records. Operator direction (2026-12-07): the origin to record is the mail thread itself
(its message ids or its web link), not the temporary file and not the transcription; the attachment and each
message are resources of that one source thread. As an interim, the session put the thread's link and ids in each Markdown
resource's front matter (`source:`). A binary resource (the `.docx` attachment) has no front matter, so nothing
records its origin, and its origin in the store is the staging path it was added from, which no longer exists. So the
origin belongs to `add` (a flag such as `--origin <ref>`, recorded as a page's URL is, for any format), not to the
file; a sidecar file per resource is the alternative. A route that works today for text the session writes itself (mail
messages, chat messages): write the Markdown file straight into `resources/`, with its origin in front matter, and run
`ragnart commit`, which labels a hand-placed file; it keeps no `add` provenance, which for a temporary original would
name a deleted file anyway. It does not cover a binary attachment.

**Area:** notebook, CLI (`add`)

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-07, a second notebook on aws, created from a meeting-tracking session (its inputs were an
email attachment and emails fetched through the mail MCP)

**Trigger:** NB7 (inbox and capture), which brings outside material in; any session that adds what it fetched

**Status:** decided (D72 to D74): `add --origin <uri>` admits a file from outside every crawl root, except a denied path or a path inside another registry's crawl roots, for the schemes the registry's allowlist names; the origin is recorded for any format, binary included. To be built in item CF6. Interim until then: the session asks the operator before an `add` of a file outside the crawl roots; no staging under the operator's folders; text the session writes itself may be hand-placed in `resources/` and committed.

**Tracked:** this register; `docs/Implementation-plan.md` CF6; `docs/RAGNART-design.md` D72 to D74.

### 2026-12-03 22:20 -- Work products that live outside the notebook: a draft or a collateral kept on SharePoint

**What it is:** in the N0 pilot the talk deck's primary copy moved to a SharePoint library, co-edited in desktop
PowerPoint by the operator, the team and the agent; the notebook keeps only its outline (a Markdown draft) and a stale
local `.pptx`. RAGNART knows drafts and collateral only as files in `drafts/` and `collateral/`. Today a link in the
draft's front matter (for example `primary_copy: <url>`) covers it by convention. The two cases differ:
- **A draft** is the agent's working document and is not indexed: a remote primary copy costs nothing but visibility.
  Possible: the status line shows a draft's `primary_copy` link as "→ remote"; its fresh/stale stays local-file time,
  since the remote file's time is the harness's to read (an MCP), not the CLI's.
- **A collateral** is indexed and answers `ask`: a link alone gives nothing to search. A remote collateral needs its
  content in the notebook: a snapshot exported and committed, which for a deck means collateral that is not Markdown
  (the format check is Markdown-only) or a Markdown rendering of the deck's text and notes, with the remote link as its
  primary-copy pointer and the snapshot refreshed by a deliberate step, like `promote`.

To decide: whether either is worth building, or the front-matter convention stays. Not a pattern yet: one notebook,
one deck.

**Area:** notebook, drafts, collateral, status line

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-03, N0 pilot (the talk deck moved to SharePoint)

**Trigger:** a second notebook whose work product lives outside it; or the NB5 design discussion of collateral

**Status:** parked by the operator (2026-12-03); to decide in NB5. Until then: a `primary_copy:` link in the draft's
front matter, by convention

**Tracked:** this register; `docs/Implementation-plan.md` N batches (NB5).

### 2026-12-03 18:20 -- A notebook's harness project memory and absolute paths do not follow a rename, move or copy

**What it is:** a notebook's folder carries everything RAGNART manages and the notebook's own harness folder
(`<notebook>/.claude/`), but not the harness's project memory, which Claude Code keys by the folder's path
(`~/.claude/projects/<name derived from the path>/memory/`), nor the session-only scheduled jobs. Absolute paths written
into a notebook's tools, loop prompts or drafts break on a rename or move, and point at the original after a copy; the
skill's citation fallback for a resource with no page URL is an absolute path (`<folder>/<path>`), which a draft keeps.
Renames and copies are exceptions, so per-instance work is acceptable: the hand steps are in `docs/RAGNART-workflows.md`
("Removing, renaming and moving"), and the skill asks for notebook-relative paths in notebook tools. To decide with
NB4: whether `ragnart mv` and `init --from` move or copy the project memory and the harness folder (regenerating
`settings.local.json` rather than copying it), and whether drafts cite a pathless resource relatively
(`../resources/<file>`, as collateral does).

**Area:** notebook, skill, harness

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-03, N0 pilot (the trial's tools were lost when a folder under `~/` was deleted; their
re-homing into the notebook raised the question)

**Trigger:** the first rename, move or copy of a notebook in use; batch NB4 (`ragnart mv`, `init --from`)

**Status:** open; the hand steps documented; to decide in NB4

**Tracked:** this register; `docs/Implementation-plan.md` N batches (NB4); `docs/RAGNART-workflows.md` (Removing,
renaming and moving); `skills/ragnart/SKILL.md` (notebook-specific tools).

### 2026-12-03 08:58 -- Forking a notebook: a throwaway exploration of a notebook's material

**What it is:** The operator wants to explore a tangent from a notebook's material, most likely a throwaway discussion,
without changing the notebook: the notebook equivalent of forking a Claude Code session. What exists:

- A read-only exploration needs no notebook fork. A fresh session in the notebook folder, or a fork of the current one
  (`claude --resume <id> --fork-session`), with `/ragnart grounding open`, reads the notebook and writes nothing to it.
  A scratch document goes in `drafts/`, which is never indexed, and is deleted afterwards.
- A recursive copy (`cp -r`, `rsync`) of the folder keeps the original's `id`. Reading in the copy is harmless: `ask`
  searches the original's index by id. Writing is refused: a `commit`, `add` (with its commit) or `promote` run in the
  copy is refused before anything is submitted, naming the registered path (the original), so the original's record is
  not taken over. The NAS run reports the copy as an error.
- An exploration that adds material needs a notebook of its own: `ragnart init` in a new folder, the resources it needs
  added again (pages with `--page-url`, so their URLs are kept), and the folder deleted afterwards; the next NAS run
  drops its record. It works, by hand, and indexes the copied resources again.

To decide: whether `ragnart init --from <notebook>` (N12) is the fork: a new id, the resources copied byte-identical
with their provenance, drafts optionally. No `/ragnart fork` in the skill: session forking is the harness's, and the
skill names the read-only route.

**Area:** notebook, CLI, skill

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-03, N0 pilot (the operator, an exploration based on the trial notebook)

**Trigger:** `init --from` (batch NB4)

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` N12 and the N batches (NB4).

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

**Still open:** a label is not kept across a rename (§3). The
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

**Trigger:** the next change to the status line, or to the registry search workflow's persistence (N18, N19)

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
the notebook's grounding and capture".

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
