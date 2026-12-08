---
title: "RAGNART -- open issues, to be decided later"
created_at: 2026-11-30--17-03
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks session)
updated_by: Claude Code (Claude Opus 5.5, N0 first-notebook trial, observer session -- items from creating the trial notebook on aws); Claude Code (Claude Opus 5.5, 2026-12-01 -- D65: role-based wording in the init-registry item); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- new §3 item for the registry search workflow's mode, grounding and exit, D66; references to the workflows doc renamed); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D67 collateral freshness as a cache; collateral confirm); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- status line (D68): the status-line item is Status: built with its open parts; the registry search item: grounding and exit built, persistence open); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 drafts, promote, collateral format); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 review fixes); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D70 notebook permissions; D69 follow-ups); Claude Code (Claude Opus 5.5, 2026-12-02 -- promote is a one-off copy, D69 simplified)); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D71 OpenCode/octmux deployment); Claude Code (Claude Opus 5.5, 2026-12-03 -- forking a notebook; copy bug first; two closed items removed; N batches pointer); Claude Code (Claude Haiku 5.5 via /brain Actor, copilot session, 2026-12-03 -- NB1: thirteen items removed, the init item retitled to grounding and capture, the status-line and forking items trimmed); Claude Code (Claude Opus 5.5, 2026-12-03 -- RAGNART_CONFIG item: N0 evidence); Claude Code (Claude Opus 5.5, 2026-12-03 -- project memory and absolute paths on a notebook rename, move or copy); Claude Code (Claude Opus 5.5, 2026-12-03 -- work products outside the notebook); Claude Code (Claude Opus 5.5, 2026-12-07 -- add outside every crawl root; RAGNART_CONFIG item: second notebook's evidence; mail material, duplicate check, the `all` scope's echo; meeting transcripts); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- D72 to D75: RAGNART_CONFIG and add-outside-crawl-roots items decided; meeting-transcript origin decided; new item: updates and duplicates by uri); Claude Code (Claude Opus 5.5, 2026-12-07 -- references to A4, A5 and the external-origin part of NB6a now cite CF6 to CF8); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- item "No default `RAGNART_CONFIG` on a notebook's host" closed by NB6a, named in the log); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6: two items closed, the meeting-transcript origin built); Claude Code (Claude Opus 5.5, 2026-12-07 -- N checkpoint: detecting (re)ingestion of partial duplicates, tentative solution); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- N checkpoint: ten items closed (named in the log), four items updated, "Detecting (re)ingestion of partial duplicates" linked from D80); Claude Code (Claude Opus 5.5, 2026-12-07 -- item IDs renumbered into thread prefixes); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B6: the init item and the registry search mode item closed; OpenCode move-in and the Claude desktop /cd items added); Claude Code (Claude Opus 5.5, 2026-12-08 -- new item: ask for a notebook from a session outside it); Claude Code (Claude Opus 5.5, 2026-12-08 -- ask-from-outside item tracked as NB-22, NB-B10); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B10 and NB-B5 with CF-7 -- ask-from-outside item closed; CF-7 backfill and D80 deferral items added; collateral format item as built); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- Drafts item, rename label clause as-is (D81 built); badge line without a References line (D83)); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B4 and D83 entry)
updated_at: 2026-12-08--17-30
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

None.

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

### 2026-12-08 -- A renamed resource is absent from the index until its re-upload succeeds

**What it is:** a rename keeps the resource's label but re-uploads it under the new key, and the commit deletes the old
key in the same commit. When the new upload fails, the resource is in neither key until the next successful commit,
which retries it automatically. No data is lost: the file and its label are untouched.

**Area:** notebook, commit

**Concern:** NB thread (NB-B4 rename, D81)

**Discovered:** 2026-12-08, NB-B4 review

**Trigger:** a rename whose upload fails in practice, or NB-B7's update handling

**Status:** open; accepted for now. Possible fix: delete the old key only after the new key is indexed.

**Tracked:** this register; `docs/Implementation-plan.md` NB-B4; `docs/RAGNART-design.md` D81.

### 2026-12-08 -- Notebook chunks committed before CF-7 carry no origin

**What it is:** a resource committed before CF-7 has no origin in the registry's payload: `origin_uri`, `origin_title` and
`origin_at` are written only when the resource is committed, so they come with its next commit that submits it. There is
no backfill and no forced re-commit. Until then the origin is shown by `ragnart ls-files --links` (read from the
provenance file), and the search results of its old chunks carry an empty origin.

**Area:** registry (payload, search results), notebook commit

**Concern:** CF-7 (origin in chunk metadata)

**Discovered:** 2026-12-08, the CF-7 build (NB-B5 batch)

**Trigger:** a decision to backfill the origin of existing chunks, or a need for the origin in search results of a
resource that has not been committed since CF-7

**Status:** parked by the operator (2026-12-08): no backfill, no forced re-commit

**Tracked:** this register; `docs/Implementation-plan.md` CF-7; `docs/RAGNART-design.md` D78.

### 2026-12-08 -- Deck collateral with a primary copy (D80) waits for better handling of non-text resources

**What it is:** a deck, or any non-Markdown file, as collateral with a primary copy on an external system (D80) is deferred
by the operator (2026-12-08). It needs better handling of non-text resources first (PDF, PPTX, DOCX, ...): how their text
is extracted, OCR of their images and charts (CF-2), and how they are indexed and cited. Until then collateral is Markdown,
and `ragnart promote` takes no `--primary-copy`.

**Area:** notebook (collateral, `promote`), registry ingestion of non-text files, citations

**Concern:** Notebook workflow (NB thread); CF-2

**Discovered:** 2026-12-08, the operator's decision on NB-B5 (the D80 part of the batch)

**Trigger:** the handling of non-text resources (PDF, PPTX, DOCX, ...) is built

**Status:** deferred by the operator (2026-12-08); D80 stays tentative, and its part of "Detecting (re)ingestion of
partial duplicates" waits with it

**Tracked:** this register; `docs/Implementation-plan.md` NB-B5, CF-2; `docs/RAGNART-design.md` D80; "Detecting
(re)ingestion of partial duplicates".

### 2026-12-08 -- OpenCode: no move-in route into a notebook from a running session

**What it is:** A session running in OpenCode cannot be moved into a notebook. The RAGNART plugin reads the session's
directory at `session.created` only, and no equivalent of Claude Code's `/cd` that changes a running session's directory
is known for OpenCode. The Claude Code move-in (`/cd`, then the skill's entry step, D77) therefore has no OpenCode form:
the route is a new session started in the notebook folder, or the fork-and-resume sequence of D38, whose behaviour on
OpenCode is not verified (whether an OpenCode fork keeps each turn's message id is also open). The OpenCode Desktop
app's live check is pending. The operator chose Claude Code first, so OpenCode parity is parked.

**Area:** notebook, skill, OpenCode plugin

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-08, the NB-B6 design of session and notebook, from the plugin's directory reading

**Trigger:** the operator asks for move-in from OpenCode, or the OpenCode Desktop live check is run

**Status:** open; parked by the operator (Claude Code first); D38 fork-and-resume on OpenCode not verified; OpenCode Desktop 2.4.3 live check pending

**Tracked:** this register; `docs/Implementation-plan.md` NB-B6, NB-19; `docs/RAGNART-design.md` §7.4, §13.3, D71, D77.

### 2026-12-08 -- `/cd` in the Claude desktop app is not verified

**What it is:** Move-in into a notebook uses the operator's `/cd <folder>` in Claude Code 2.1.337, verified in a
tmux-driven Claude Code session (the probe of 2026-12-07). Whether `/cd` in the Claude desktop app moves a running
session and its transcript the same way, and whether the skill's entry step can run there, is not verified. Until it
is, the desktop app's route is the fork-and-resume fallback (D38), whose desktop form is itself open
(`docs/RAGNART-design.md` §13.3).

**Area:** notebook, skill, Claude desktop app

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-08, NB-B6 as built (the `/cd` probe ran in the Claude Code client, not the desktop app)

**Trigger:** the first move-in from the Claude desktop app, or the operator asks for move-in from the desktop app

**Status:** open; not verified

**Tracked:** this register; `docs/Implementation-plan.md` NB-8, NB-9; `docs/RAGNART-design.md` §13.3, D77.

### 2026-12-07 -- Detecting (re)ingestion of partial duplicates

**What it is:** a notebook's material can come back in a changed form, which no exact check can recognise. The
case met: a deck made from a draft and promoted as collateral was uploaded to a document library, co-edited there,
and could then be fetched and added as a resource, so that the notebook's own synthesis returns as evidence (under
`strict`, answers would cite it as a source). After co-editing, neither the bytes nor the extracted text match, so
the duplicate checks planned in CF-8 (same bytes, same text, several origins per resource) cannot catch it. The same
holds for a resource re-exported in another format, an edited version of a mail attachment, or a slide deck and the
document it was made from. Deciding at ingestion time that two different files carry the same material is not
practically possible.

Tentative solution, agreed with the operator at the N checkpoint (2026-12-07), to be tested in practice:
1. A deck (or any non-Markdown file) can be collateral. It is indexed as is; OCR of images and charts comes with CF-2.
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

**Concern:** Notebook workflow (NB thread, NB-B5); CF-8; CF-2 for decks and charts

**Discovered:** 2026-12-07, the N checkpoint (the first notebook's talk deck, co-edited in a document library)

**Trigger:** CF-8; and the deck item "Deck collateral with a primary copy (D80) waits for better handling of
non-text resources" (deferred), when it is built and tested on a notebook whose collateral is a deck with a primary copy

**Status:** open; tentative solution agreed, to be tested in practice; its deck part is deferred (see "Deck collateral
with a primary copy (D80) waits for better handling of non-text resources", 2026-12-08)

**Tracked:** this register; `docs/Implementation-plan.md` NB-B5, CF-8, CF-2; `docs/RAGNART-design.md` D80.

### 2026-12-07 -- Updates and duplicates by uri

**What it is:** once an external item's identity is a URI (D72) recorded by `add --origin` (D73), two questions
follow. Re-adding: when `add --origin <uri>` names a URI a resource of the notebook already carries, whether the
resource is replaced in place (same label, new content) or refused. Duplicates: when the same item arrives under
two URIs, which RAGNART cannot tell apart, since it never resolves a URI. RAGNART matches by the URI string only;
keeping a URI stable under a rename, a move or a re-fetch through another access path is the job of the side
repository that reaches the system. Linked to "No way to ask whether a file is already a notebook's resource, by
content", which covers same bytes under no or different URIs. Widened at the N checkpoint (D82, 2026-12-07) to three kinds of match: same bytes, same extracted text, and several origins recorded for one resource, accepted rather than refused (pilot evidence: four resources shared one mail-message URI origin). The re-adding question above (replace in place, or refuse) stays open.

**Area:** notebook, CLI (`add`), origin

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-07, the external-systems design discussion

**Trigger:** NB-B7 (CF-8); the first external item re-added after a change at its source

**Status:** widened (D82); the re-adding question stays open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` CF-8 and the N batches (NB-B7); `docs/RAGNART-design.md` D72, D73, D82.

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

**Trigger:** NB-B7 (inbox and capture); or an AYA export

**Status:** origin built (CF-6, D72, D73): the meeting recorder's own form `aya://meetings/<meeting_id>` is recorded by `add --origin`. Still open: the canonical route (an export, or `add` of a meeting by its id); the raw `transcript.jsonl` or a rendering; merging consecutive lines of one speaker; whether an inferred speaker name enters the resource. Interim: the session's rendering, hand-placed, with the meeting id in front matter.

**Tracked:** this register; `docs/Implementation-plan.md` N batches (NB-B7); `docs/RAGNART-design.md` D72, D73.

### 2026-12-07 -- No way to ask whether a file is already a notebook's resource, by content

**What it is:** asked to add a file from the operator's downloads folder, a session found by its own `shasum` that the
file was byte-identical to an existing resource, and did not add it. RAGNART keeps each managed item's
`content_hash` (`ragnart/notebook.py`), but no command answers "is this file already here?", and `add` does not warn on
a file whose content an existing resource already has. To decide: whether `add` reports such a file (as
`duplicate of Resource-<n>`, adding nothing, or adding with a warning), or a read-only query does it, so a session does
not hash files itself. The same material also arrives by routes that give no content before a download: an attachment shared again in
a chat (same name and size, not fetched); a check by name and size, before the download, would serve there. Linked to "Updates and duplicates by uri": CF-8 is widened (D82, 2026-12-07) to match by same bytes, same extracted text or several recorded origins, which is the matching mechanism this item's content check would use; the concrete `add` behaviour (report, warn or add silently) stays open.

**Area:** notebook, CLI (`add`, `ls-files`)

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-07, a second notebook on aws

**Trigger:** NB-B7 (inbox and capture), where the same material arrives by more than one route

**Status:** open; to decide (CF-8's match criteria widened, D82)

**Tracked:** this register; `docs/RAGNART-design.md` D82.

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

**Trigger:** a second notebook whose work product lives outside it; or the NB-B5 design discussion of collateral

**Status:** the collateral case is decided and moved to "Detecting (re)ingestion of partial duplicates" (D80, tentative, to be tested); the draft case stays open, parked by the operator (2026-12-03), to decide in NB-B5. Until then: a `primary_copy:` link in the draft's front matter, by convention

**Tracked:** this register; `docs/Implementation-plan.md` N batches (NB-B5); `docs/RAGNART-design.md` D80; "Detecting (re)ingestion of partial duplicates".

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


### 2026-12-02 09:50 -- Drafts: the agent's working documents, apart from collateral

**What it is:** Built (D69). `drafts/` is a managed folder beside `resources/`, `collateral/` and `inbox/`, created by `init`.
Its files are not indexed: `commit` skips them, and `status` and `ls-files` list each one as `not indexed (draft)`. `collateral
show` does not read them, and `/ragnart ask` reads one only when the operator names it. The status line's Drafts row shows
each draft as fresh or stale, by time, for display only. The unattended refresh updates stale drafts and never collateral,
and the skill never writes into `collateral/`. `ragnart promote drafts/<file> [--as <name>] [--replace]` is the only way a
draft becomes collateral: a snapshot in `collateral/`, its provenance (origin kind `draft`), and a commit of that one file
with the format check. A promotion is a one-off copy: nothing links the draft to the collateral afterwards, and updating a
collateral file is a promotion onto its name with `--replace`, which keeps its label.

**Limit:** the
freshness of a draft is its file's modification time, so a copy made without preserving it reads `fresh`: this is
documented (`docs/RAGNART-workflows.md` §2.4.4) as a display-only limit.

**Area:** notebook, CLI, skill, status line

**Concern:** Notebook workflow (N workstream); collateral (NB-17)

**Discovered:** 2026-12-02, N0 first-notebook trial (the operator's review of unrequested collateral)

**Status:** built (D69); the open parts are listed under "Still open"

**Tracked:** this register; `docs/Implementation-plan.md` NB-14, NB-17; `docs/RAGNART-design.md` §7.3, D69; `docs/RAGNART-workflows.md` §2.4.4, §2.6.

### 2026-12-02 00:38 -- No defined collateral format; citations are not links

**What it is:** Built (D69). A collateral file is Markdown, and every `Resource-N` and `Collateral-N` in it is a link
`[Resource-N](<target>)`, inline, wherever it appears, fenced code included. The target of a collateral item is its file relative to `collateral/`. The target of a resource is always its local
file, `../resources/<file>`, whatever its origin (D78); the origin, when there is one, is written after the link.
The YAML front matter and one `Coverage:` line (comma-separated labels, or ranges such as `Resource-1–Resource-12`) are the only
exemptions. `commit` refuses a collateral file that breaks the rule, on its own row, with each finding's line, text, exact fix
and reason, and exits 1; `ragnart collateral check` runs the same check on demand. A resource's origin (page URL or external URI) is listed by
`ragnart ls-files --links`. Answers cite as links as well (`skills/ragnart/SKILL.md`). No retroactive fixes: a collateral
file that predates the rule is checked when a commit next submits it.

**Still open:** the rules that are conventions and that the check does not enforce: a `Sources:` list per entry, the
`(inferred)` mark on a statement the resources do not state, and attribution of a claim to its vendor. Whether the check
should require any of them is to decide, after the first real collateral has been written under the rule.

**Area:** skill, notebook, CLI

**Concern:** Notebook workflow (N workstream); librarian answers (citations); collateral (NB-17)

**Discovered:** 2026-12-02, N0 first-notebook trial, the pilot user reading the collateral

**Status:** built (D69, D78); the open parts are listed under "Still open"

**Tracked:** this register; `docs/Implementation-plan.md` NB-17, NB-18; `docs/RAGNART-design.md` D69; `docs/RAGNART-workflows.md` §2.4.4, §2.6.

### 2026-12-01 18:45 -- A recurring collateral refresh needs a live Claude Code session

**What it is:** Pulling pages into a notebook and committing them can run unattended (cron), but regenerating its
collateral needs the model. The N0 trial runs the whole cycle (pull, commit, regenerate the collateral when new
resources arrived, commit, check `fresh`) as a scheduled task of the driver's Claude Code session, twice a day. A
tick fires only while that session is open and idle. Without it, the pull still runs, and answers still cover the new
resources from the search hits, but the collateral itself goes stale when a resource it cites changes. To decide: whether a
notebook's recurring refresh is a supported workflow, and if so its form: a headless `claude -p` run per tick, a
skill action, or a documented operator routine. Related: capture (NB-15), collateral and stale collateral (NB-17).

**Area:** notebook, skill, Claude Code integration

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, the scheduled feed pull (Dec 1 to 5)

**Trigger:** the N design discussion; NB-15 or NB-17, whichever comes first

**Status:** open; to decide

**Tracked:** this register; `docs/Implementation-plan.md` NB-15, NB-17.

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
- No coverage count is on the badge or the `ask` status line: D79 removed the count from every status line.

**Still open:**

-  `/ragnart source`, and the Inbox line of the badge (`Inbox-<n>`): v0.4c (no References line: references are dropped,
  D83).
  `/ragnart scope` is dropped, not deferred (D77, NB-B6).
**octmux badge (built, D71):** octmux, the terminal client for OpenCode, runs the shared renderer locally
(`ragnart-statusline.sh --format json`) every 5 seconds and on a session change, with its working directory and the
OpenCode session id, and shows the `lines` as rows under its status line. It is switched on by `ragnart.statusline` in
`~/.config/octmux/octmux.json` (the path to the renderer); without the key it is off. The code is on octmux's branch
`ragnart-badge`, commits 4faefd4 and f0c0785 (Stage 16). The live test of 2026-12-02 showed the rows. The badge needs
octmux and the notebook on the same host (see the item "The badge needs octmux and the notebook on the same host").

**Area:** skill, Claude Code integration

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, operator request during step 5

**Trigger:** the next change to the status line, or to the registry search workflow's persistence (NB-18, NB-19)

**Status:** built (D68, D71); the open parts are listed under "Still open"

**Tracked:** this register; `docs/Implementation-plan.md` NB-19; `docs/RAGNART-design.md` §7.4, D64, D68, D71; `docs/RAGNART-workflows.md` §0.1, §2.3.3, §3; `docs/RAGNART-statusline-install.md`; octmux `docs/Stage16.md`.

### 2026-12-01 18:00 -- No supported way to ask a notebook which page URLs it holds

**What it is:** A recurring pull of web pages into a notebook (the N0 trial's pull of pages from two public RSS
feeds, twice a day) has to skip pages already added. The only record of a page's URL is
`.ragnart/provenance/<label>.json` (`origin.url`), and `.ragnart/` belongs to RAGNART (design §4.5), so a tool that
reads it depends on an internal format. `add --page-url` of a URL already present copies the page again under a new
name and label. To decide: a read-only query (`ragnart ls-files --urls`, or the provenance origin in `ls-files`
output), and/or `add --page-url` reporting a URL already present, as it reports the same bytes as `already present`.
Related: no notebook-level feed or subscription source; capture (NB-15) is the designed route for pages. A recurring pull must deduplicate by URL, not by publish time: a feed can publish an item with an earlier publish time than the last pull (seen in the N0 trial).

**Area:** notebook, CLI

**Concern:** Notebook workflow (N workstream)

**Discovered:** 2026-12-01, N0 first-notebook trial, step 3 (the reusable feed pull)

**Trigger:** NB-12 (the rest of the CLI) or NB-15 (capture), whichever comes first

**Status:** partly closed (D69): `ragnart ls-files --links` is built and answers the query (each resource's label, path and
origin, a page URL or an external URI, empty when it has none); whether `add --page-url` reports a URL already present is still to decide

**Tracked:** this register; `docs/Implementation-plan.md` NB-12, NB-15; `docs/RAGNART-workflows.md` §2.6; `docs/RAGNART-design.md` D69.
