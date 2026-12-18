---
title: "RAGNART in octmux: implementation log (branch opencode)"
created_at: 2026-12-18--13-00
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating); Claude Code (Claude Opus 5.5, 2026-12-18 -- O0 live results); Claude Code (Claude Opus 5.5, 2026-12-18 -- O0 probes 2-12, 16, 18); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-18 -- O1, O2 (live test written, not yet run), O3 sections); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-18 -- O6 parity run); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-18 -- v1 OpenCode parity merged (O6, M))
updated_at: 2026-12-18--22-49
context: >
  Companion to docs/v1--Implementation-plan.md. Records the Phase 0 evaluation that produced the plan's
  gap table and staged plan, and records each stage (O0 to O6) and the merge-or-drop decision (M) as
  they run.
---

# RAGNART in octmux: implementation log

## E — evaluation (2026-12-18)

### What was checked

- The RAGNART skill (`skills/ragnart/SKILL.md`), its hooks (`skills/ragnart/hooks/`), its OpenCode plugin and templates (`skills/ragnart/opencode/`), its status line (`skills/ragnart/statusline/ragnart-statusline.sh`) and its ingestion code (`ragnart/scanner.py`, `ragnart/chat_render.py`, `ragnart/opencode_client.py`).
- OpenCode's release tags, read with `git show <tag>:<path>`, never the local checkout. This entry's first pass read `v2.4.3`, the desktop app's version at the time; the operator updated the desktop app to `v2.6.4` the same day and asked for a re-check, and every finding below was re-read and re-verified against `v2.6.4` before the plan was finalised.
- octmux, at its current HEAD and its Stage 16 badge integration.
- An OpenCode orchestration plugin, read as prior art for its patterns only (a native `subagent` tool, agents with permission rules, `session.update` for metadata); its code is not merged here.
- The external-systems add-ons, described generically, naming no instance.

### Versions

- OpenCode 2.6.4: the desktop app's own built-in server (the "sidecar"), the reference build for every finding in this entry. At this version the app itself is a native (Rust) application; the server process is separate from the app's own window process.
- The recalibration: this entry's first pass read the release tag `v2.4.3`; the desktop app was updated to `2.6.4` the same day, and this entry, the gap table (plan section 4) and every verdict were re-run against `v2.6.4` before the plan was written. No finding from the first pass is carried over unverified.
- The local OpenCode checkout was not used as a source of fact in either pass: only release tags, read with `git show`, were. Reading the checkout first, before any tag, produced a contradiction on background subagents in the first pass (see "The corrected premise," below).
- octmux: current HEAD, Stage 16; its bundled OpenCode client (2.0.28) is older than the 2.6.4 reference server.

### Key findings (mirrors the gap-table verdicts)

1. Skill discovery: works, confirmed live.
2. `/ragnart` command shim: works, built (D71).
3. Session identity env (`OPENCODE_SESSION_ID`): works, built.
4. SessionStart-equivalent entry on `session.created`: works, built (D71); a separate `experimental.step` hook exists but is not a once-per-session substitute; fires-once behaviour still needs a live probe (O0).
5. Move-in via `opencode_session_move`: a real capability, local-host-only, refuses a session carrying a `workspaceID`, not yet wired into RAGNART (port, O1/O2).
6. Fork-and-resume (D38): fork message ids are not preserved on OpenCode (irreconcilable); the native move tool replaces the need for the fallback there.
7. Notebook permissions via the session Ruleset: works, built (D71), live round trip unverified (O0).
8. Auto-mode classifier: no OpenCode equivalent exists, and none is needed; the Ruleset already covers it.
9. Status line via `--format json` and the octmux badge: works, built (D71), same-host limitation stands.
10. Capture hook on `webfetch`/`tool.execute.after`: not built on OpenCode (port, O2).
11. LF-27 background workers: the `subagent` tool's own background-and-wake mechanism already does this, with no foreground option and no concurrency cap found; subagent nesting now defaults to depth 2, so the skill text must say a worker never dispatches its own subagent; the 12-worker cap is RAGNART's own wording, not an OpenCode limit (O1 states both explicitly; O0 sizes the cap against cost and provider throttling).
12. A subagent follow-up by `sessionID` (SendMessage equivalent): available on OpenCode; RAGNART uses neither form.
13. `interrupt`/`wait`: `interrupt` is always registered, ungated; a new `wait` tool exists, gated off by default; HTTP wait/list is unchanged and available regardless — works, nothing irreconcilable here.
14. The `question` tool: always on; matches CC's `AskUserQuestion` use.
15. `todowrite`: opt-in, off by default; not used by RAGNART on either harness.
16. Skill reload mid-session: unreliable on CC; on OpenCode, skills are re-scanned by a file watcher and the next call sees the change — works; live confirmation against the reference build still pending (O0).
17. Plugin reload: the loader's reload-generation cache-busting and the operational fact that project plugins and `opencode.json` load only at service start disagree for a *global* plugin like `ragnart.js`; a probe is needed (O0), with the restart procedure as the fallback meanwhile.
18. Ingestion of OpenCode sessions and child sessions, with NB-6-equivalent dedup: the `{data[, cursor]}` envelope is already unwrapped correctly by the existing ingestion code (see "The API envelope check," below); the dedup itself is not built (port, O3).
19. MCP tool naming (`server_tool` vs `mcp__server__tool`): a wording fix in add-on recipes (port, O4); the same name is also the per-tool permission action.
20. MCP registration and per-tool permissions on OpenCode: the `mcp` key of `opencode.json`, local or remote servers; OpenCode does not read Claude Code's MCP configuration, so each harness registers its own servers. On the reference host, OpenCode has 3 MCP servers registered; the add-on recipes need 5 more (a meeting-transcript server, an M365 server, a chat server, a sales-content server, and the Office bridge server) (port, O4; registration owned by the OpenCode-configuration workstream).
21. Capability providers `{skill: docx|pptx|xlsx}`: CC's office skills are synced onto disk a few levels under the Claude skill root, and OpenCode's Claude-compatibility scan reads that same root for a `SKILL.md`, to a depth of 6, with the skill's id taken from its directory name — so OpenCode probably already discovers them, but this was not confirmed live in Phase 0 (check, O0; the "absent unless discovered" fallback and the `capability_resolve.py` reporting check stay in O4 if the probe fails).
22. New tool schemas picked up live: MCP tools are relisted on connect and on `list_changed` — works.
23. Instructions file handling (`AGENTS.md` vs `CLAUDE.md`): `AGENTS.md` is primary, `CLAUDE.md` a per-directory fallback, the global `CLAUDE.md` read only if the global `AGENTS.md` is missing, each gated by its own env var; a global OpenCode `AGENTS.md` hides the global `CLAUDE.md`, so a RAGNART instruction relying on the latter needs an `AGENTS.md` equivalent too (works, mechanism confirmed; the consequence is an O1 item).
24. `allowed-tools` skill frontmatter: not read at all by OpenCode's compatibility layer (irreconcilable); the Ruleset is the one enforcement point on both harnesses.
25. Commands loaded only from OpenCode's own commands directories, never `.claude/commands`: already true of RAGNART's install (works).
26. Session default model for a client that names none: the reference server's restricted provider policy may block the fallback model; `octmux`'s older bundled client may be exposed to this (check, O0, O5).
27. Subagent child model under the restricted provider policy: not guaranteed by the runtime on its own (check, O0).
28. Provider throttling bounding the worker cap: the real limit on the cap of item 11 is the provider's own throttling and quota, not anything OpenCode enforces (check, O0).
29. Server lifecycle on macOS: the server must be started by the desktop app; a restart is quit-stop-reopen (works, with this rule; section 3).
30. MCP servers an add-on recipe's tools need, registered in OpenCode: 5 of them are not yet registered, against 3 already registered; the rest is a registration request to the OpenCode-configuration workstream; whether the Office bridge's document pane works when OpenCode launches that server is a separate check (port, O4; O0 Office-bridge check).
31. `octmux`'s bundled client (2.0.28), older than the reference server (2.6.4): an open item owned by octmux, flagged here only as a dependency (check, O5).
32. Web search: a native `websearch` tool backed by third-party search services (consent asked on first use; denied by a `policies` entry with action `websearch.use`), or a web-search MCP server registered in OpenCode's config: works, by configuration (O4).

### The corrected premise

The local OpenCode checkout was older than the desktop app's server, in both passes of this evaluation. Read against the checkout's `HEAD`, background subagents looked unsupported; read against a release tag, the `subagent` tool always runs in the background, and a synthetic `<background-result kind="subagent">` message wakes an idle parent on completion. The plan and its gap table (section 4 of `docs/v1--Implementation-plan.md`) are built against a release tag, never the checkout, in both passes.

### The API envelope check

`GET /api/session`, `/api/session/{id}` and `/api/session/{id}/message` return `{data[, cursor]}` on v2.6.4; RAGNART's ingestion already unwraps `data` and follows `cursor.next` (`ragnart/chat_render.py:417-439`, `ragnart/scanner.py:981-992`), so this needed no code change. `/api/config` now returns a list of config documents; `/api/provider` and `/api/model/default` are wrapped `{location, data}`; none of the three is read by RAGNART today.

### Coordination with the OpenCode-configuration workstream

OpenCode's installation and configuration on the reference host — its config file, providers, MCP registration and per-tool permissions, service registration, the restart tool, desktop updates — is owned by a separate workstream; this evaluation reads that configuration but does not change it. Pending from it, recorded here for O0/O4/O5 to pick up: MCP parity registration for the 5 servers the add-on recipes' tools need (a meeting-transcript server, an M365 server, a chat server, a sales-content server, and the Office bridge server) against the 3 already registered, and the tool names OpenCode exposes once registered (items 19, 20, 30); whether the Office bridge's document pane works when OpenCode itself launches that server (items 20, 30); a plugin load/reload check after a restart (item 17); the session model `octmux` gets by default (item 26); the model a fan-out subagent child gets under the restricted provider policy (item 27).

### The restart-procedure finding

On macOS, a server started from a terminal, `tmux` or an SSH session is blocked by the macOS Local Network privacy check, and its model calls fail; the desktop app itself must start the server. The server process, once started, outlives the app, so restarting it is quit the app, stop the background service, then reopen the app; an operator-facing restart tool exists for this and is named here only generically. The bundled CLI is staged in a per-version directory whose name carries a build fingerprint, so no doc or script may hardcode that path.

### The external-systems side repository's documentation gap

An instance's external-systems side repository's own setup documentation is written for one harness only today: its registration commands and its permission files assume Claude Code, and its MCP server table does not list all the servers an add-on recipe's tools actually need (see "Coordination with the OpenCode-configuration workstream," above, for the 3-registered-vs-5-needed count). The recommendation this evaluation records, generically, is that such a repository add the OpenCode registration and permission form alongside the existing Claude Code one, with a per-harness column, so the same table states both harnesses' registration commands and permission files side by side (O4).

### Doc inconsistencies found

- `docs/RAGNART-workflows.md:2225`: "OpenCode | The same skill in OpenCode | **Not built (v0.4c)**" — contradicted by D71, which the same document already records as built.
- `docs/Implementation-plan.md` §8, row 8: "OpenCode skill loading from `~/.claude/skills` | unverified per OpenCode docs — test early" — contradicted by the live confirmation already recorded in `docs/RAGNART-statusline-install.md:238`.
- Both fixes are a plan item (O6) and are applied on `main` at the merge step, not here.

### The conflict to probe

Plugin hot reload vs. restart, for a global plugin: the plugin loader's reload-generation cache-busting (source) and the operational fact that project plugins and `opencode.json` are read only when the service starts disagree for a plugin like `ragnart.js`, which is global, not project-scoped. O0's probe 9 settles which is true in practice; the restart procedure above is the fallback meanwhile.

## O0

### Live results on the reference build (2026-12-18)

Run on the reference host against the desktop app's server (2.6.4), together with the OpenCode-configuration
workstream, which made every configuration change; this plan's session only read the configuration. The gap-table
verdicts these results changed are applied in the plan (rows 17, 20, 21, 26, 27, 30 to 32; row 33 added).

| Probe | Result |
|---|---|
| Post-update checklist, baseline (17) | Pass: loopback only; 401 without and 200 with Basic auth; the model catalogue re-curated against the approved list; default-model round trips succeed; all MCP servers connected; `octmux` attaches; the restart tool's app-start check passes after it was made independent of the bundled CLI's versioned path |
| Session default model from `octmux` (14) | Failed first: an `octmux` session sent its prompt without a model, the server applied its built-in fallback model, and the restricted provider policy blocked it. Cause: `GET /api/model/default` answers `data: null` on the first call for a directory the running server has not seen yet, and `octmux` asked once. Fixed in `octmux` (retry a null default; fetch the default at send time when none is set). Pass after the fix: an `octmux` session in a never-used directory runs on the configured default and answers |
| Subagent child model (15) | Pass: a `subagent` child (agent `general`) ran on the configured default model and succeeded. The child's session record has no model field; the model is on its assistant messages |
| Plugin load and reload (9) | `ragnart.js` loads at service start and is listed active (`/api/plugin`). A new plugin file in the global plugins folder loads about half a second after it appears, without a restart. Not yet observed: an edited, already-loaded plugin re-imported without a restart |
| Synced office skills (18) | The server's skill list includes `docx`, `pptx`, `xlsx` and `pdf` from the synced Claude skill folder. Not yet observed: running one of their scripts from an OpenCode session |
| MCP parity (13) | The servers the add-on recipes need and a web-search server are registered under `mcp.servers` with the same commands as in Claude Code; all connect. The M365 server's write tools are denied by `policies` entries, its two file-transfer tools are `ask`, its read tools `allow`. MCP tools are reached through the session's tool-search namespace; their effective names are `<server>_<tool>`. `opencode-cli mcp list` can print "No MCP servers configured" or "pending" right after a restart or from some folders while the server's log shows them connected |
| Office bridge (19) | OpenCode's copy of the bridge runs as a follower of the bridge process started first, which holds the document pane's listener; the code is client-agnostic. No pane was connected, so a live edit from OpenCode is not yet observed. After a bridge update, OpenCode needs a server restart (MCP servers start with it) |
| Web search | The native `websearch` tool is denied for every provider by a `policies` entry and is no longer offered; the web-search MCP server is the route. `webfetch` stays available |
| Session API envelopes | `GET /api/session`, `/api/session/{id}` and `/api/session/{id}/message` use `{data[, cursor]}`, which ingestion already reads. `/api/provider` and `/api/model/default` use `{location, data}`; their directory parameter is the query `location[directory]=…` (`?directory=` is ignored). RAGNART sends neither |
| Model context limit | The 2.6.4 catalogue lowered the default model's context limit below what the provider serves; a per-model `limit` override in `opencode.json` restores it, and the server's model API reports the override. RAGNART reads no model limit |

### Probes 2 to 12 and 18 (2026-12-18)

Run from scratch sessions in scratch folders over the server's HTTP API; the throwaway probe plugin of probes 8 and 9
was installed, edited and removed by the OpenCode-configuration workstream.

| Probe | Result |
|---|---|
| 2. Session id in the shell | Pass: `OPENCODE_SESSION_ID` is the session's id and `OPENCODE=1` |
| 3. `session.created` once per session | Pass: not sent again on a later prompt. The plugin runs once per location instance (three to four on this server), so each instance logs the event, while the entry hook runs once. A fork sends no `session.created`; the fork's entry runs on its first prompt through the plugin's prompt-hook fallback |
| 4. A session moves itself | Pass for OpenCode: the model called `opencode.session.move` inside `execute`; the shell's working directory and the session record followed. Gap for RAGNART: the plugin does not react to the move (no entry step, no notebook rules for the destination); this is O2 |
| 5. Background fan-out and wake | Pass: three parallel `general` workers; each result arrived as a `synthetic` message (metadata `source: subagent`, `childID`, `state: completed`) and woke the parent |
| 6. Follow-up by `sessionID` | Pass: a follow-up reached the same child and its result arrived as a new `synthetic` message |
| 7. Tool availability | The session's direct tools are `edit`, `glob`, `grep`, `question`, `read`, `shell`, `skill`, `subagent`, `webfetch`, `write`, `execute`. Every MCP server, `opencode.session.move`, `opencode.session.interrupt`, `automation` and the worktree tools are namespace members called from JavaScript inside `execute` (gap-table row 34). `wait` is not offered |
| 8. `webfetch` hook payload | Pass: `tool.execute.before` and `tool.execute.after` fire for a direct `webfetch` call with `tool`, `info`, `codemode`, `sessionID`, `agent`, `messageID`, `id`, `input` (`url`, `format`), and on `after` `status` and `result` |
| 9. Plugin reload | Pass: an edited, already-loaded plugin was re-imported within a second with no restart; its setup re-ran in every instance and only the new version's hooks fired on the next call. A deleted plugin file was unloaded without a restart |
| 10. Permissions round trip | Pass: `PATCH` then `GET` of a session's `permissions` returns the rules; clearing them returns an empty list. A session that never had rules has no `permissions` key |
| 11. Fork message ids | As expected: the fork's messages have new ids of the form `<forkEventID>_<seq>`; none is shared with the original |
| 12. Worker cap | Pass: 12 parallel workers on the default model all completed in 15 s; no throttling in the server log; the parent and its 12 children cost about a quarter of a dollar together for one-line tasks. The cap of 12 holds |
| 18. Office skill scripts | `docx` loads by id and the model is given its real base directory. Its scripts need an npm package (creating documents) and a Python XML package (the editing scripts), neither installed on the reference host; nothing was installed. A host prerequisite, not a harness difference |
| 16. Credential expiry | Not run: simulating an expired credential means changing the provider configuration. Recorded behaviour: an expired credential hangs a call rather than failing fast; the mitigation is a credential check before a long fan-out |

O0 is complete except probe 19 (a live Office bridge edit from OpenCode), which runs with the Office bridge's own
workstream.

## O1

### Skill text made harness-neutral (2026-12-18)

`skills/ragnart/SKILL.md` updated: "create and open a notebook" describes move-in on both harnesses (Claude
Code's operator `/cd`, OpenCode's own `opencode.session.move` call inside `execute`), with a single entry step shown
in both flag forms; the fork-and-resume fallback is marked Claude Code only, with OpenCode needing no such fallback
(gap-table item 6). LF-27's Tier 2 states the 12-worker cap explicitly holds on both harnesses and that a worker
never dispatches a subagent of its own. The external-add-ons and resource-refresh sections name `execute` as
where such a tool is reached on OpenCode. The project-memory paragraph names `~/.claude/projects` as Claude Code's
own, and states OpenCode's own convention (a note goes in the notebook's `AGENTS.md`; OpenCode reads a folder's
`CLAUDE.md` only where it has no `AGENTS.md`).

O1 touched no code, only the skill's prose. `tests/test_opencode_templates.py` passes.

## O2

### Plugin: session.moved reaction, capture hook, live test harness (2026-12-18)

`skills/ragnart/opencode/ragnart.js`: a new handler reacts to `session.moved` (the agent's own
`opencode.session.move`, gap-table item 5): it updates the session's cached directory, re-runs the entry hook and
re-applies the RAGNART permissions for a root session, the same way as `session.created` does. When this plugin
instance never saw the session's parent, the parent is read with `ctx.session.get` first, so a child session is never
given root permissions; when that read fails, the parent stays unknown and no permissions are applied (fail closed).
This runs independently in every plugin instance; both steps are idempotent (the hook records the same state again,
`rulesToAdd` adds nothing once the rules are already present), so no cross-instance coordination is needed for the
move.

A new capture hook reacts to a completed `webfetch` tool call (the `execute.after` tool hook the plugin registers
with `ctx.tool.hook`, gap-table item 10): it calls `skills/ragnart/hooks/capture-hook.sh` unchanged, with the same
stdin shape as Claude Code's `PostToolUse` hook. Because the plugin runs in 3 to 4 instances for one server, each
instance would otherwise see the same tool call; the plugin claims each call once, across every instance, with an
atomic marker file (`fs.openSync(path, "wx")`; `EEXIST` means another instance already claimed it) under
`$XDG_STATE_HOME/ragnart/capture-dedupe/`, or `~/.local/state/ragnart/capture-dedupe/` when `XDG_STATE_HOME` is
unset. Markers older than an hour are pruned. The marker folder is injectable through `deps.captureDedupeDir` for
tests. A direct `webfetch` call is covered by the unit tests with a fake host, and the code-mode case by a unit test
as well. The live run (below) observed the move reaction and the capture claim (one marker per `webfetch` call)
on a live server; whether `ragnart capture` itself ran was not checked.

A new opt-in live test file, `skills/ragnart/opencode/ragnart.live.test.js`, is skipped unless `RAGNART_OC_LIVE=1`; when run, it exercises a real server: a real `session.created`, a real
`session.moved` (the model calling `opencode.session.move` from inside `execute`, from a short prompt), and a real
`webfetch` call, asserting only what is observable without touching a registry (the plugin's own log lines, and a
capture-dedupe marker file). It never assumes `ragnart` is on the server's own `PATH`. The server address comes from
`RAGNART_OC_URL` and `RAGNART_OC_PASSWORD`, or from the service registration file (`RAGNART_OC_SERVICE_FILE`, default
`$XDG_STATE_HOME/opencode/service.json` or `~/.local/state/opencode/service.json`), which holds the keys `url` and
`password`. Its routes and the registration file's keys were verified against the reference build. Without the flag its
3 tests are skipped, as checked in this batch.

`skills/ragnart/opencode/ragnart.test.js` (the fake-host unit tests): the existing cases still pass with the fake host
extended, and new cases cover the move handler (including the child-session and unreadable-parent cases), the
capture hook (once per call, the code-mode case, dedupe) and the marker claim and prune. 38 tests pass.

### Live run (2026-12-18)

`RAGNART_OC_LIVE=1 node --test skills/ragnart/opencode/ragnart.live.test.js` against the reference build: 3 of 3 passed
(entry in a scratch notebook; a session that moved itself into a scratch notebook got the entry hook and the notebook
rules, with the `moved:` line logged by each of the plugin's four instances; one `webfetch` call wrote exactly one
capture-dedupe marker). Whether `ragnart capture` itself then ran was not checked: it depends on `ragnart` being on the
server's own PATH. A first run failed for the move and the capture because the server still ran the previous plugin:
repointing the plugin symlink is not picked up by a hot reload; the service must restart (editing a plugin file in
place is picked up without a restart).

## O3

### Ingestion: forks, child titles and the model line (2026-12-18)

`ragnart/chat_render.py`'s `_parse_opencode_session`: a forked session (`fork {sessionID, boundary {type,
messageID}}` on its session record) is rendered without its copied prefix — the parent's messages are walked in the
same order, the boundary message's position gives the count of copied messages, and that many of the fork's own
leading messages are skipped before its turns, its title synthesis and its model line are built; a parent that
cannot be read (network error, or the boundary message not found) falls back to rendering the fork in full, with a
logged warning, never a crash. This is RAGNART's NB-6 equivalent for OpenCode (gap-table item 18): one turn is
rendered in one place, keyed on the fork's own boundary position, never on a shared message id (ids are not
preserved across a fork). A child session (`parentID` on its session record) is titled `"<parent title>
[subagent]"`, the parent's own title when it has one, else synthesised from the parent's first user message, else
the parent's id; a parent that cannot be read falls back to the parent's id as the title, with a logged warning. The
header gains a `Model:` line when any assistant message of the (trimmed) session names one (`model {id,
providerID}`, rendered `<providerID>/<id>`, or just `<id>` without a provider), and is omitted otherwise, so a
session with no model information renders exactly as before this change.

`ragnart/scanner.py` and `ragnart/opencode_client.py` needed no change: the queue row synthesised by
`scan_opencode_sessions` already carries no fork or parent information, and the fork and parent record fields are
read only when a session's full content is fetched, in `chat_render.py`.

Tests (`tests/test_chat_render_opencode.py`, 10 tests) cover a forked session (`boundary.type` `"through"` and
`"before"`, a parent that cannot be reached, and a boundary message not found), a child session (parent with and
without its own title, and a parent that cannot be reached), and the model line (present, absent, and a bare model id
without a provider). The existing OpenCode parity fixture (`tests/fixtures/payload_parity_expected.json`, case
`opencode_session`) is unchanged, because its session carries no fork, no `parentID`, and no message names a model.

No pipeline version bump (operator decision, `docs/v1--Implementation-plan.md` §6 O3); ingestion of these sessions
changes only on the next natural re-submission after the branch merges into `main`. The bench gate (O3's own
definition of done) runs at the merge step (M), not here.

## O4

### Extensions: web search, capture hook, MCP rules, office skills, side repository (2026-12-18)

The core docs now state the OpenCode web-search route. `docs/RAGNART-workflows.md` §2.4.3 names both OpenCode routes
generically: a native `websearch` tool backed by third-party services (consent on first use, a `policies` entry with
action `websearch.use` denies it), or a web-search MCP server registered in OpenCode's configuration, with `webfetch`
available either way. The instance's route is recorded in its external-systems side repository.

The capture-hook text is corrected to what O2 built. `docs/RAGNART-workflows.md` (the v0.4c capture paragraph) and
`docs/RAGNART-design.md` §7.3 now say the hook runs on both harnesses: Claude Code's `PostToolUse` hook on `WebFetch`
runs `skills/ragnart/hooks/capture-hook.sh` directly, and the OpenCode plugin (`skills/ragnart/opencode/ragnart.js`)
runs the same script on a completed `webfetch` call, translating the event into the hook's stdin shape and
de-duplicating by session and call id. The header comment of `capture-hook.sh` (line 2) says the same; the script's
behaviour is unchanged, and `bash -n` passes. No "OpenCode has no capture hook" or "OpenCode plugin is not built"
text remains in the design or workflow documents.

`docs/RAGNART-design.md` §4.7 gained the generic rule "MCP registration is per harness": each harness registers its own
MCP servers and enforces its own per-tool permissions; OpenCode uses the `mcp.servers` map of `opencode.json` (or
`opencode-cli mcp add`), names a tool `<server>_<tool>` (single underscore), and uses that name as its permission
action. The capability-provider rule above it is unchanged.

The gap table (`docs/v1--Implementation-plan.md` §4) records the outcome for rows 19, 20, 21, 22 and 32. Row 19: the
side repository's recipes already name tools by server and action, and the double-underscore form appears only as a
labelled contrast, so no recipe rewrite was needed. Row 20: the generic rule is in §4.7. Row 21: the office skills'
host dependencies are installed and named in the side repository's setup, and were checked live on both harnesses.
Row 22: confirmed by source (the tool list is relisted on `list_changed`) and by the MCP servers registered live on
2026-12-18, which connected without further steps. Row 32: the instance records its route in its side repository.
Row 30 is unchanged; its remaining part, the Office bridge live edit from OpenCode, stays open under O0. §8 marks O4
`done`.

Install results (2026-12-18). `defusedxml` is present in the RAGNART venv and was installed in the operator's default
Python 3.12 venv; `lxml` (imported by the office skill's validator) was already in the RAGNART venv and is now in the
default venv too. `npm install -g docx` was run; a script that requires `docx` needs `NODE_PATH="$(npm root -g)"`,
because Node does not search the global folder otherwise. `pandoc` and LibreOffice (`soffice`) are not installed and
remain missing host prerequisites; they were recorded, not installed. Live check: the `docx` skill, loaded from Claude
Code and from OpenCode 2.6.4, created a document, and the skill's `validate.py` passed in both harnesses.

Two OpenCode live findings (batch 3, 2026-12-18). First, a tool call through OpenCode's `execute` tool returned about
23.6k characters: the result came back inline and untruncated, and no file was saved, which differs from Claude Code's
behaviour of saving a large result to a file. Second, a tool result can be read afterwards from the session's message
API (the `execute` part, its `metadata.toolCalls`, and the tool's `state.content` text). Image-returning results were
not checked: the office render path needs a connected document pane, which is not available headless, so this stays
unverified, as in row 30. Because the transcript-based recipe reader needs a Claude Code transcript file that OpenCode
does not write, the side repository's recipe tool gained an OpenCode-session mode that reads the message API (it
follows the cursor pages), with its own tests; the mode was checked against a real session, where authentication and
paging work.

Side repository (`RAGNART-external-systems-<instance>`, committed locally, not pushed). Its setup documentation gained
an office-skill dependency rule (the Python and npm packages above, the `NODE_PATH` rule, and the two missing
prerequisites), mirrored in the add-on's Office section. OpenCode notes were added to the lines that assume Claude Code
only (the registration commands, the reconnect step and the removal command, plus a note that the Cowork row does not
apply to either coding harness). The README now says that its Claude Code setup pointer is Claude-Code-specific and
names where OpenCode's setup is. The side repository's per-harness recipe notes record the two live findings above, so a recipe
states what each harness does with a large result and which reader applies to it.

## O5

### octmux: subagent rows, background-result notices, default model, bundled client (2026-12-18)

The octmux-owned items of the plan were built in octmux's own public repository (branch to be merged into its main).
The Stage 15.11 items (subagent rows, transcript lines, tmux notice, README) are octmux commits 98e8bae and 347f10a. Results:

- **Subagent rows.** Plain subagent children, such as background workers dispatched with the `subagent` tool, now show
  as status-line rows. They carry no RAGNART badge; the badge rows are unchanged. The separate octmux tracking item
  about badge rows not being drawn is untouched.
- **Transcript system lines.** A subagent's background result and a session's location switch appear as compact system
  lines in the transcript, live and on resync. Known limit: after a gap resync a live result can repeat, because the
  live frame carries no message id.
- **Notice for an idle session.** When a subagent result arrives while the session is idle and its tmux window is not
  focused, a tmux notice (`display-message`, 4 seconds) is shown. It is rate-limited, and nothing is shown outside tmux.
- **Question prompts.** On OpenCode 2.6.4 question prompts arrive as forms. Confirmed by reading the code: they render
  in octmux's form modal, unchanged by this stage.
- **Same-host limit.** octmux's README now states the same-host limit of the RAGNART status-line badge (gap-table item 9).
- **Default model and bundled client (gap-table items 26 and 31, octmux Stages 15.8 to 15.10).** A session created
  without a named model gets the server's configured default model. octmux's bundled OpenCode client was updated to
  2.6.4 by the OpenCode-configuration workstream, matching the reference server.
- **Verification.** octmux tests: 769 pass, with one failure that predates this work. Type-check is unchanged. Not yet
  verified live in a real tmux session. The deployed octmux build is pending: the configuration workstream rebuilds and
  deploys after the merge.

### Live check in tmux, and the fix it needed (2026-12-18)

The first live check of octmux Stage 15.11 against the reference build found that the location-switch line worked, but
plain subagent rows, the live subagent-result line and the tmux notice did not: 15.11 had relied on events the server
does not send. A capture of the server's event stream for one `subagent` dispatch showed that the tool call ends at once
(`session.tool.success` right after the child's `session.created`), that the child's lifetime is reported to the parent by
`experimental.job.updated` (`kind: "subagent"`, `status` running, then completed), and that the result reaches the parent
as `session.inbox.enqueued` with a `synthetic` item (`metadata.source: "subagent"`); no `session.synthetic` frame is
sent. octmux Stage 15.12 (commits 4954966, 0ebf690, 7db0249) drives the rows from the job frames, renders the result from
the inbox item (`▷ subagent <agent> <state> — <description>: <first line>`, the same line live and on replay), fires the
notice from it, and updates the status line's project label after a move; the capture is recorded in octmux's protocol
capture document.

Live check of Stage 15.12, with a real tmux client attached and octmux's window not focused, two background workers:
both rows shown while the workers ran (after the parent's tool call had ended) and removed when they completed; one
result line per worker, each followed by the parent's wake-up reply; the notice shown in the attached client's status
line for each result, about 4 seconds; the project label updated after a session move; a cold-directory start on the
configured default model. All passed. Known limits: rows carry no model tag (the job frame has none); a replay does not
move the label or fire the notice.

## O6

### Parity run in Claude Code and octmux (2026-12-18)

The parity run drove both harnesses on this host through the same flows, each in tmux. The host's registry clone was moved
to the branch for the run. OpenCode ran through the desktop app's built-in server, with octmux attached to it, and each
harness had one scratch notebook on the host's registry.

- **Create and open.** Pass on both. Claude Code: the skill created the notebook and the operator typed `/cd` to move the
  session in. OpenCode: the agent created the notebook and moved the session itself with `opencode.session.move`. Starting
  Claude Code in the notebook folder shows the status rows; starting octmux in the folder shows the badge.
- **Move-in.** Pass on both.
- **Ask.** Tier 1 passed on both: the plan, hop 1 and hop 2 (nine searches), with citations and coverage lines. Tier 2 on
  OpenCode passed with background workers: three workers were dispatched for three ended meeting transcripts, and octmux
  showed their rows and result lines. On Claude Code, the same question and a many-entity question in a fresh session were
  answered by reading the files in sections within the budget, and no workers were dispatched. The skill's budget rule
  allows this, so the worker path on Claude Code was not exercised by this run. This is agent judgment under the same
  rule, not a harness gap.
- **Search `@registry`.** Pass on both, with the same hits.
- **Add an external item through an add-on.** Pass on both: the item was rendered, added with its origin and indexed.
  Claude Code asked before deleting the staged copy, which is the notebook's own permission rule. OpenCode did not ask,
  because its notebook permissions come from the plugin.
- **Capture a page.** Explicit capture and add passed on both. Automatic capture of a web-fetched page (a public
  encyclopedia page) passed on Claude Code. On OpenCode it failed first: `ragnart capture` ran in the server's working
  directory and refused with "not inside a ragnart project". This is fixed in this stage: the capture hook runs
  `ragnart capture` from the notebook root, and the plugin starts the hook in the session folder (commit c9845f0). The
  re-check passed after the plugin hot-reloaded, with no server restart.
- **Status line and badge.** Pass on Claude Code. On octmux, after the agent's own move-in the badge kept octmux's launch
  folder and showed "notebook unclear". With octmux started in the notebook folder the badge rows were complete. The
  octmux side is fixed in octmux Stage 15.16: the badge follows the session's folder after a move; with a server directory
  map the folder is mapped back; with a fixed server directory it is not followed. Its live re-check after the deploy is
  recorded below.
- **Verify a citation.** Pass on both: every resource's origin was checked live, read-only.

Also observed: both harnesses returned zero good hits on the notebook ask, the same on both. This is not a parity
difference.

**Badge re-check after the octmux deploy:** pass — after the agent's own move-in, a fresh octmux showed the full RAGNART badge rows.

## M

### Merge into main (2026-12-18)

**Decision:** merged into main on 2026-12-18 by the operator. Every O6 flow passed on both harnesses. The Claude Code
worker path was not exercised by this run: that was an agent judgment under the budget rule, recorded here so it is not
implicit. The badge same-host limit is an accepted difference (§5, gap item 9).

**Main since the O6 branch:** main had one later commit, on a meeting record's locator (the time of a line or of a
speaker turn). It is merged into the O6 branch as 79c0536. The one conflict was the front matter of one file, taken
from main.

**Plan and log:** the v1 plan and this log stay as they are on main, with a pointer from `docs/Implementation-plan.md`
§8.

**Open-issues items closed by the merge** (deleted from `docs/Open-issues.md`, as its §0 requires): the OpenCode
move-in item (2026-12-08) and the plugin-restart item (2026-12-02). A repointed plugin symlink still needs a server
restart; that is documented in `docs/RAGNART-statusline-install.md`. The badge same-host item stays open as an accepted
difference of this plan. The tenancy item keeps only its Claude Desktop check, since the OpenCode Desktop check is done.

**Bench gate:** a baseline of the 14 bench queries (rerank false and true) was captured before the merge, on the
registry that indexes OpenCode sessions. No OpenCode session has been re-rendered by the new code yet, so the
comparison runs after the first ingest run that re-renders one. **Open follow-up:** that comparison, triggered by the
first re-render.
