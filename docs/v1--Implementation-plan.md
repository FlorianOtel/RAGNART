---
title: "RAGNART in octmux: implementation plan (branch opencode)"
created_at: 2026-12-18--13-00
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating); Claude Code (Claude Opus 5.5, 2026-12-18 -- O0 live results: rows 17, 20, 21, 26, 27, 30-32 updated, row 33 added)
updated_at: 2026-12-18--18-30
context: >
  Original ask: port RAGNART and its extensions to OpenCode/octmux, bringing "RAGNART in octmux" on par
  with "RAGNART in Claude Code" (CC). The task crosses repositories: RAGNART core (the skill, its
  OpenCode plugin and command templates, hooks, status line, connectors, ingestion), octmux (its own
  public repository) and OpenCode itself (upstream, pinned, never forked); an OpenCode orchestration
  plugin is read as prior art. Evaluated first: this plan and its companion log,
  docs/v1--Implementation-log.md, are the Phase 0 record. The work itself runs on its own branch,
  `opencode`; absorb-or-keep of these two docs is decided at the merge.
---

# RAGNART in octmux: implementation plan

## 1. Purpose and branch rules

1. This plan covers bringing "RAGNART in octmux" on par with "RAGNART in Claude Code" (CC), on the branch `opencode`.
2. The work is committed on the branch `opencode` only, directly or from a temporary worktree branch merged into it. Code and docs for this plan are committed on the branch only.
3. `main` stays free for live fixes. Nothing on the branch is merged into `main` before the merge decision (M, section 6).
4. Merge-or-drop rule: the branch is merged into `main` only when the stages meet the parity check of section 6 (O6) and the operator accepts the result. Otherwise the branch is dropped.
5. Dead end: the branch is deleted, and a dated outcome is recorded on the matching item in `docs/Open-issues.md` on `main`.
6. `docs/Open-issues.md` is not edited on the branch. The outcome and the doc fixes of O6 are written on `main` at the merge or dead-end step.
7. This plan and the log `docs/v1--Implementation-log.md` are absorbed into the main docs, or kept as they are, decided at the merge (M).
8. Top guidance (operator): "whatever is needed to bring RAGNART in CC on par with RAGNART in octmux."

## 2. The split

1. **Core (this repository).** The skill (`skills/ragnart/SKILL.md`), the OpenCode plugin and command templates (`skills/ragnart/opencode/`), the hooks (`skills/ragnart/hooks/`), the status line (`skills/ragnart/statusline/`), the connectors and ingestion (`ragnart/connectors.py`, `ragnart/scanner.py`, `ragnart/chat_render.py`, `ragnart/opencode_client.py`). Core names no instance host, path, corpus file, customer or employer tool.
2. **octmux.** Its own public repository: a text TUI over the OpenCode HTTP API, not an orchestrator or a plugin host. Items that belong to its own code (the badge, subagent rows, notifications, modals) are owned by that repository and listed as their own items in section 6 (O5).
3. **OpenCode itself.** Upstream, pinned by release tag (section 3). RAGNART never forks it; a gap that only an OpenCode change could close is recorded as irreconcilable (section 5), not built here.
4. **An OpenCode orchestration plugin (prior art).** A plugin that ports agent-orchestration patterns to OpenCode: a native `subagent` tool, agents with a subagent mode and permission rules, a server plugin for hooks, `session.update` for metadata. Its patterns inform the items of section 6; its code is not merged into RAGNART, and it is referred to only as prior art, never by a private project name.
5. **An instance's external-systems side repository** (D72, D76) holds the add-on recipes, fetchers and credentials for the systems an instance's sessions reach. This plan and its log name it only generically. Per `CLAUDE.md`, this plan never names a side repository, an instance host, path, IP, person or employer tool.
6. **An instance's registry repository** is named only generically, the same way.
7. **An OpenCode-configuration workstream** owns installation and configuration of OpenCode on the reference host: its config file, providers, MCP registration and per-tool permissions, service registration, the restart tool, and desktop updates. This plan owns RAGNART's side only and reads that configuration; a probe needing a configuration change is requested from that workstream, not made here.

## 3. Versions and pinning

1. The reference build is OpenCode 2.6.4: the desktop app's own built-in server, the one octmux talks to in daily use. Every OpenCode fact in section 4 is checked against the release tag `v2.6.4`, read with `git show v2.6.4:<path>`, never a local checkout's `HEAD`.
2. At this version the desktop app itself is a native (Rust) application. It runs its own local server process (the "sidecar"); the app's own window and the server are separate processes.
3. Server lifecycle (macOS). The server must be started by the desktop app itself: a server started from a terminal, `tmux` or an SSH session is blocked by the macOS Local Network privacy check, and its model calls fail. Once started, the server process outlives the app; restarting it is quit the app, stop the background service, then reopen the app. An operator-facing restart tool exists for this and is named here only generically.
4. The bundled CLI is staged in a per-version directory whose name carries a build fingerprint. No doc or script that this plan produces may hardcode that path.
5. A local OpenCode source checkout, if read, is read for its source only; a checkout is never used as a stand-in for the release tag, and its own version may lag the reference build.
6. Post-update checklist. After every desktop app update, before any stage proceeds, this checklist runs and its result is recorded in the log: the server still binds loopback only; Basic auth still returns 401 unauthenticated and 200 authenticated; the model catalogue still matches the curated, approved list; a default-model round trip still succeeds; each per-model context-limit override (item 33) is still reported; every MCP server this plan depends on is still connected; `octmux` still attaches; the restart tool's own app-start check passes. The checklist is owned by the OpenCode-configuration workstream (section 2).
7. Re-check rule: at each OpenCode upgrade, every row of the gap table (section 4) whose "OpenCode mechanism" column could have moved is re-read against the new tag, and the post-update checklist (item 6) runs, before the stage that depends on it proceeds.
8. `octmux` is read at its current stage, Stage 16 (the badge: a 5-second poll of the status-line renderer in `--format json`); the bundled client it carries is older than the reference server (section 4, item 31).

## 4. Gap table

| # | Feature | CC mechanism | OpenCode mechanism | Verdict | Plan item |
|---|---|---|---|---|---|
| 1 | Skill discovery | Skill file under `.claude/skills`, discovered by the harness | Skills read from `~/.claude/skills` through a compatibility layer; frontmatter `{name, description, metadata, disable-model-invocation}`, no `allowed-tools` (confirmed live; `docs/RAGNART-statusline-install.md:238`) | Works | none (built); O0 probe 1 re-confirms against the reference build |
| 2 | `/ragnart` invocation (command shim) | The skill registers its own slash command from its frontmatter; no separate command file | Command shim `skills/ragnart/opencode/ragnart.md` loads the skill via the `skill` tool, passing `$ARGUMENTS`, with nothing of its own (D71) | Works | O1 (wording check only) |
| 3 | Session identity env | `CLAUDE_CODE_SESSION_ID` | `OPENCODE=1`, `OPENCODE_SESSION_ID`; the OpenCode id wins when set (`session_stage.py:23,42-54`; `ragnart-stage:38-50`; the shell tool sets the env) | Works | O1 (wording check only) |
| 4 | SessionStart entry (no once-per-session hook) | `SessionStart` hook, stdin JSON (`hooks/session-start.sh:1-27`) | No once-at-session-start inject hook as a primitive; built from the `session.created` event (`{sessionID, location.directory, parentID}`) in the plugin (`ragnart.js` event subscribe, D71). A separate hook, `experimental.step`, carries a `first` flag for "first step since idle", but fires on every idle-to-busy transition, not once per session, so it is not a substitute for `session.created` | Works (built) | O0 (probe 3: confirm `session.created` fires exactly once per session, not again on resume, fork, or an `experimental.step`-first transition) |
| 5 | Move-in `/cd` | `/cd` run by the operator, then the skill's own entry step, since SessionStart does not fire on `/cd` (D77; `SKILL.md:466-536`) | Model-facing tool `opencode_session_move` (namespace `opencode.session`); registered only when the server runs on the local host; refuses a session carrying a `workspaceID`; re-resolves project and location; fires a `session.moved` event; config, permissions (location rules), instructions and skills are re-resolved for the destination, while the session's own Ruleset stays with the session; the model is told its working directory changed, with no separate, dedicated notice beyond that instructions update. The agent can call this itself, unlike CC's operator-driven `/cd` | Port | O1 (skill text), O2 (plugin reacts to `session.moved`) |
| 6 | Fork-and-resume (D38) | `claude --resume <id>`, the fallback for a client with no `/cd` (`SKILL.md:533-536`) | A fork does **not** preserve message ids; it mints new ones (`<forkEventID>_<seq>`, session projector) | Irreconcilable | §5; O1 (drop the fallback for OpenCode, item 5 is primary), O3 (ingestion dedup must not key on fork-preserved ids) |
| 7 | Notebook permissions | `<notebook>/.claude/settings.local.json`, written once by the SessionStart hook from a template (D70) | Session-scoped Ruleset via `ctx.session.update({sessionID, permissions})`; rules appended and de-duplicated, never replacing the record; child sessions (a `parentID`) never updated (D71); built, tested only against a fake `ctx` (`tests/test_opencode_templates.py:54-59`), no live round trip | Works (built) | O0 (probe 10: live round trip of `session.update`/`get`), O2 (a live test harness) |
| 8 | Auto-mode classifier | Blocks some `ragnart` commands on CC (`docs/Open-issues.md:141-162,891-912`) | No equivalent classifier exists; the session Ruleset of item 7 is the one enforcement point on OpenCode, so there is nothing to port | Works (nothing to port) | none |
| 9 | Status line | Reads stdin JSON (`workspace.project_dir`/`current_dir`), rendered by the harness (`ragnart-statusline.sh:1-24,620-626`) | Renderer run with `--format json`; octmux polls it itself every 5 seconds and shows the `lines` as its badge (D71, "Option A"); the badge needs octmux and the notebook on the same host | Works (built) | O5 (octmux: confirm the same-host limit stays documented) |
| 10 | Capture hook | `PostToolUse` on the literal tool name `WebFetch`, `tool_input.url` (`hooks/capture-hook.sh:1-2,82-86`) | Tool hook `tool.execute.after` on the tool name `webfetch`, input field `url` (web-fetch tool). Not built: "OpenCode has no capture hook yet" (`docs/RAGNART-workflows.md:1159`); NB-15 "Not built: the OpenCode plugin" (`docs/Implementation-plan.md:1658`) | Port | O2 |
| 11 | LF-27 background workers | Dispatch worker subagents in the background, at most 12, "do not poll" (`SKILL.md:234-237,250-251`, D99) | The `subagent` tool always runs in the background and returns a `sessionID` — there is no foreground option; a synthetic `<background-result kind="subagent">` message wakes an idle parent on completion; parallel tool calls are each forked with no concurrency cap found in the runtime. `experimental.subagent_depth` now defaults to 2 (a subagent can itself spawn one level of subagent), where the prior default forbade it; a spawned child does not inherit a persistent-reasoning model from its parent | Works (mechanism exists) | O1 (state the 12-worker cap explicitly in the skill text; state explicitly that a worker never dispatches a subagent of its own, since depth 2 now permits what the prior default forbade); O0 (probe 5: fan-out and wake; probe 12: cost/rate probe to confirm the cap is affordable, including provider throttling, item 28) |
| 12 | SendMessage | `SendMessage` continues a running or finished subagent; RAGNART does not use it | `subagent` called again with an existing `sessionID` sends a follow-up to a running or finished child | Works (not used by RAGNART on either harness) | none required; optionally used later if a hop-2 follow-up proves useful |
| 13 | TaskStop/ListAgents | `TaskStop` and `ListAgents` exist; RAGNART does not use them | The `interrupt` tool is always registered, ungated by any feature flag. A separate `wait` tool (wait for, or collect, background jobs) exists but is gated behind `full_codemode` and `codemode_wait` flags, off by default; waiting over HTTP for a session (`POST /api/experimental/session/{id}/wait`) is unchanged and available regardless | Works | none required; `interrupt` is available if RAGNART ever needs it |
| 14 | `question` tool | `AskUserQuestion` (not found named anywhere in the skill or hook code; only prose "ask the operator") | A `question` tool is always on | Works | none |
| 15 | `todo` (not used) | `TodoWrite` not used by RAGNART (not found in skill or hook code) | `todowrite` is opt-in only, off by default | Works (not used on either harness) | none |
| 16 | Skill reload within a running session | Unreliable on CC (`docs/Open-issues.md:164-183`) | Skills are re-scanned by a file watcher; the next skill call sees the change | Works | O0 (probe: confirm live against the reference build); O1 (the caution stays for CC, named per harness) |
| 17 | Plugin reload | N/A (CC has no plugin) | The plugin loader appends a reload generation to each module specifier. Live on the reference build: `ragnart.js` (a global plugin) loads at service start and is listed active; a new plugin file in the global plugins folder is loaded about half a second after it appears, without a restart (log, O0). Whether an edited, already-loaded plugin is re-imported without a restart is not yet observed; the restart procedure of section 3, item 3 is the rule until it is | Check | O0 (probe 9, remaining part: an edited `ragnart.js` picked up without a restart) |
| 18 | Ingestion of OpenCode sessions, incl. child sessions, and NB-6 dedup | Parses the CC transcript tree, subagent transcripts included (`ragnart/scanner.py:687-734`, `ragnart/chat_render.py:103-212`); NB-6 one-turn-one-place dedup built for CC only | OpenCode sessions ingested over the HTTP API (`/api/session/{id}`, `/message`), not a database file (`ragnart/opencode_client.py:1-89`, `chat_render.py:380-501`); the `GET /api/session`, `/api/session/{id}` and `/api/session/{id}/message` envelopes are `{data[, cursor]}`; RAGNART's ingestion already unwraps `data` and follows `cursor.next` (`ragnart/chat_render.py:417-439`, `ragnart/scanner.py:981-992`) — this sub-part works unchanged. Child sessions carry a `parentID`; "OpenCode sessions are not deduplicated" (`docs/Implementation-plan.md:1600-1601`). `/api/config` now returns a list of config documents, and `/api/provider` and `/api/model/default` are wrapped `{location, data}`; none of these three is read by RAGNART | Port (dedup only; the envelope sub-part works) | O3 |
| 19 | MCP tool naming in add-on recipes | A recipe may name a tool in the `mcp__server__tool` (double-underscore) form | MCP tool names are `<server>_<tool>` (single underscore) as the model sees them, and this is also the effective permission-action name for per-tool permission rules | Port | O4 (rewrite recipes naming-form neutral: describe a tool by its server and action, never by a literal CC-form name) |
| 20 | MCP registration and per-tool permissions per harness | `claude mcp add`; allow/ask/deny set in CC settings files | The `mcp.servers` map of `opencode.json` (global or project), or `opencode-cli mcp add`, with a local server `{command, environment, …}` or a remote one `{url, headers, oauth, identity, …}`; per-tool permission rules use the effective tool name `<server>_<tool>` (item 19) with `allow`, `ask` or `deny`, and `policies` entries deny a tool without prompting. OpenCode does **not** read Claude Code's MCP configuration: each harness registers its own servers. On the reference host every server the add-on recipes need is registered and connected (item 30) | Works (by configuration) | O4 (write the generic registration rule for an instance's external-systems side repository) |
| 21 | Capability providers `{skill: docx\|pptx\|xlsx}` | CC's built-in office skills (`docx`, `pptx`, `xlsx`, `pdf`, …) are synced onto disk under a subfolder of the Claude skill root, at `<claude skill root>/synced/<id>/<skill>/SKILL.md`; `ragnart/capability_resolve.py:59-67` already knows the OpenCode skill roots too | OpenCode's Claude-compatibility scan reads `<claude root>/skills` for any `SKILL.md`, to a depth of 6, with a skill's id taken from its directory name. Live on the reference build, the server's skill list includes `docx`, `pptx`, `xlsx` and `pdf` from the synced folder (log, O0) | Works (listed; running a skill's scripts from OpenCode not yet observed) | O0 (probe 18, remaining part: load `docx` by id and run one of its scripts) |
| 22 | New tool schemas pickup | CC needs an `/mcp` reconnect or restart to see a new tool's schema | MCP tools are relisted on connect and again on the server's `list_changed` notification; a new tool's schema is picked up without a restart | Works | O4 (confirm live, once the config workstream registers a server, before a recipe assumes it) |
| 23 | Instructions files (`AGENTS.md` vs `CLAUDE.md` fallback) | Reads `CLAUDE.md` | `AGENTS.md` is primary; a directory's own `CLAUDE.md` is read only where no `AGENTS.md` exists in that directory; the global `~/.claude/CLAUDE.md` is read only where the global `AGENTS.md` is missing; each is gated by its own env var (`OPENCODE_DISABLE_CLAUDE_CODE` / `_SKILLS` / `_PROMPT`). Consequence: a global OpenCode `AGENTS.md` hides the global `CLAUDE.md`, so any instruction RAGNART relies on living in a `CLAUDE.md` file must also be present somewhere OpenCode reads, or it is silently absent there | Works (mechanism confirmed) | O1 (state the consequence in harness-neutral project-doc guidance, and check which RAGNART-relied-on `CLAUDE.md` instructions need an `AGENTS.md` equivalent) |
| 24 | `allowed-tools` frontmatter | A skill's frontmatter may carry `allowed-tools` to restrict its tool use | The skill compatibility layer reads only `{name, description, metadata, disable-model-invocation}`; `allowed-tools` is not read at all | Irreconcilable | §5; O1 (state plainly that any tool restriction must live in the session Ruleset, item 7, never in skill frontmatter) |
| 25 | Commands not loaded from `.claude/commands` | CC loads commands from `.claude/commands` (RAGNART ships none there; the skill registers its own command, item 2) | Commands are loaded only from `~/.config/opencode/commands` and `.opencode/commands` | Works (built, D71) | O1 (confirm the install docs name the correct OpenCode commands directory) |
| 26 | Session default model for a client that does not name one | CC always runs the model the harness itself is configured with | A prompt sent without a model gets the server's built-in fallback model, which the reference server's restricted provider policy blocks. The server's own configured default is returned by `GET /api/model/default`, which answers `data: null` on the first call for a directory the running server has not seen yet and resolves on a later call. `octmux` therefore retries a null default and, when no model is set at send time, fetches the default and sends with it (octmux, its own repository); live, an `octmux` session in a never-used directory runs on the configured default and answers (log, O0) | Works | none (fixed in octmux) |
| 27 | Subagent child session model, under a restricted provider policy | N/A (CC's subagents run whichever model the parent's configuration allows, uniformly) | A `subagent` child runs on an allowed model: live, a child of the `general` agent ran on the configured default model and succeeded (log, O0). The child session record carries no model field; the model is on each assistant message (`model {id, providerID}`) | Works | O3 (ingestion reads a child's model from its messages, not its session record) |
| 28 | Provider throttling bounds the worker cap | N/A (not applicable to CC's own fan-out limit) | The worker cap of item 11 is bounded by the provider's own throttling and quota on the default model, not by anything OpenCode itself enforces | Check | O0 (probe 12: a fan-out cost/rate probe against the default model) |
| 29 | Server lifecycle on macOS | N/A (CC is not a server process this plan manages) | The server must be started by the desktop app; a restart is quit the app, stop the service, then reopen the app (section 3, item 3) | Works (with this rule) | §3; O0 (confirm the restart tool's app-start check as part of the post-update checklist) |
| 30 | MCP servers an add-on recipe's tools need, registered in OpenCode | N/A (CC already has them registered via `claude mcp add`) | Registered by the OpenCode-configuration workstream: the five servers the add-on recipes needed (a meeting-transcript server, an M365 server, a chat server, a sales-content server, the Office bridge server) and a web-search server, with the same commands as their Claude Code entries; all servers connect, and the M365 server's write tools are denied by policy, its two file-transfer tools ask (log, O0). The Office bridge's copy started by OpenCode runs as a follower of the bridge process started first, which holds the document pane's listener; its code is client-agnostic. A live edit from OpenCode with a connected pane is not yet observed | Works (registered); Check (Office bridge live edit) | O0 (probe 19, remaining part: a live edit from OpenCode with a connected pane) |
| 31 | `octmux`'s bundled client version, older than the reference server | N/A | `octmux` bundles an OpenCode client at 2.0.28, while the reference server is at 2.6.4; `octmux` warns about the newer server. The surfaces RAGNART needs through it (session creation with a model, prompts, the badge) work live (item 26); other API surfaces are not evaluated | Check | O5 (octmux's own item: update its bundled client) |
| 32 | Web search | The harness's own web search tool | A native `websearch` tool backed by third-party search services (the first use asks for consent to a provider; a `policies` entry with action `websearch.use` denies it, after which the tool is no longer offered), or a web-search MCP server registered in OpenCode's config. The reference host denies the native tool for every provider and uses a web-search MCP server; `webfetch` is a separate tool and stays available (log, O0) | Works (by configuration) | O4 (the instance chooses its route; a native provider sends queries to a third-party service) |
| 33 | A model's context limit | The harness's model configuration | The built-in catalogue states each model's context limit, and input is capped at it; a catalogue update can lower a limit below what the provider serves. An instance sets a per-model `limit {context, output}` override in `opencode.json`; the server's model API then reports the override. RAGNART reads no model limit from the server; its read budget is fixed in the skill text | Works (by configuration) | §3 (the post-update checklist also re-checks each override) |

## 5. Irreconcilable differences

1. **Fork message ids are not preserved (item 6).** CC's fallback (`claude --resume <id>`, D38) assumes a forked session can be resumed by the same message ids; OpenCode mints new ones on every fork. Substitute: OpenCode's native `opencode_session_move` (item 5) is the primary move-in route there, so the fork-and-resume fallback is not needed on OpenCode at all; ingestion dedup for OpenCode (item 18, O3) is built on a key O3 defines from what OpenCode exposes stably, never on an inherited fork id. Parity statement: "OpenCode has no equivalent to D38's fork-and-resume fallback; it does not need one, because move-in is native there."
2. **`allowed-tools` frontmatter is ignored on OpenCode (item 24).** Substitute: every tool restriction that matters is expressed through the session Ruleset (item 7), not through skill frontmatter. Parity statement: "A skill's `allowed-tools` restriction has no effect on OpenCode; RAGNART does not rely on it there, and the Ruleset is the one enforcement point on both harnesses."

## 6. Stages

### O0 — live probes against the reference build

- **Goal.** Settle every question static reading could not, before any port work starts, against the reference build (v2.6.4).
- **Items (concrete probes).**
  1. Skill load via `~/.claude/skills` and the command shim.
  2. `OPENCODE_SESSION_ID` visible in the shell.
  3. The `session.created` event payload, and confirmation it fires exactly once per session (not again on resume, fork, or an `experimental.step`-first transition).
  4. `opencode_session_move` called from inside a session, and the plugin's reaction.
  5. Background subagent fan-out of N workers, with background-result delivery, the parent waking, and the default model the fan-out children actually run on.
  6. A subagent follow-up sent by `sessionID`.
  7. `interrupt` tool and `wait` tool availability (confirm the flags each is gated by, or not).
  8. `webfetch` `tool.execute.after` payload.
  9. Plugin hot reload vs. a server restart, for a *global* plugin specifically (`ragnart.js`); the restart procedure of section 3, item 3 is the fallback if reload does not pick it up.
  10. Permissions round trip via `session.update`/`session.get`.
  11. Fork message ids.
  12. A cost/rate probe to size the worker cap of item 11 of the gap table, against the default model, including the effect of provider throttling (item 28).
  13. MCP tool names as the model actually sees them, once the OpenCode-configuration workstream has registered the servers an add-on recipe's tools need (item 30).
  14. The session default model a client gets when it creates a session without naming one, specifically from `octmux` (item 26).
  15. A fan-out subagent child's model, confirmed allowed under the restricted provider policy (item 27).
  16. A credential check ahead of a long fan-out, confirming it fails fast rather than hanging on an expired credential.
  17. The post-update checklist (section 3, item 6), run once against the current reference build to establish its baseline result.
  18. Does OpenCode list and load `docx` (or another synced office skill) by id, and do its scripts run (item 21).
  19. Does the Office bridge's document pane work when OpenCode itself launches that server (items 20, 30).
- **Gate / definition of done.** Every probe's result (pass/fail, with the raw request/response or the exact observation) is recorded in `docs/v1--Implementation-log.md` under O0. Any result that overturns a gap-table verdict (section 4) is applied there before O1 starts. A probe that needs a configuration change (MCP registration, a provider added to the allowed list) is requested from the OpenCode-configuration workstream (section 2) rather than made here.
- **Owner.** Core (evaluation only; no code change); coordinates with the OpenCode-configuration workstream for probes needing a configuration change.

### O1 — skill text, harness-neutral

- **Goal.** `skills/ragnart/SKILL.md` and its hooks read the same regardless of which harness runs them.
- **Items.** Session id resolution named for both harnesses; the entry step's `--client` flag generalised past its CC-only hardcoding; move-in described per harness (CC: operator `/cd` plus the entry step; OpenCode: the agent's own `opencode_session_move` call); the LF-27 dispatch wording made explicit about the 12-worker cap for both harnesses, and explicit that a worker never dispatches a subagent of its own; add-on recipe wording made MCP-name-neutral; the frontmatter and instructions-file notes of gap-table items 23 to 25, including the `AGENTS.md`-hides-`CLAUDE.md` consequence of item 23 — check which RAGNART-relied-on `CLAUDE.md` instructions need an `AGENTS.md` equivalent so OpenCode still reads them.
- **Gate / definition of done.** `SKILL.md` contains no harness-only hardcoded command or environment variable; every place that named one harness now names both, or states plainly where a mechanism exists on one only; it states plainly that a worker never dispatches a subagent; existing tests (`tests/test_opencode_templates.py` and the skill-reading tests) still pass.
- **Owner.** Core.

### O2 — OpenCode plugin

- **Goal.** `skills/ragnart/opencode/ragnart.js` reacts to every event parity needs.
- **Items.** Entry on `session.created` (already built, D71; confirmed, not changed, unless O0 probe 3 found a gap); a new reaction on `session.moved` (re-run the entry step's equivalent, apply the Ruleset update of gap-table item 7 on move, not only at creation; the move is local-host-only and refuses a `workspaceID` session); a new capture hook on `webfetch` `tool.execute.after`; a live test harness that exercises a real OpenCode server round trip, replacing the fake-`ctx`-only tests of `ragnart.test.js`.
- **Gate / definition of done.** `ragnart.js` has handlers for `session.created`, `session.moved` and `webfetch` `execute.after`; the live test harness runs at least one real server call and is documented and reproducible; the existing fake-`ctx` unit tests still pass.
- **Owner.** Core.

### O3 — ingestion

- **Goal.** OpenCode sessions, including child sessions, are ingested and deduplicated the way CC sessions already are.
- **Items.** Parse OpenCode child sessions by `parentID` lineage into the same ingestion tree CC subagent transcripts already build; build the NB-6 equivalent, one-turn-one-place dedup for OpenCode sessions, keyed on something OpenCode exposes stably, never on a fork-preserved id (gap-table item 6). The `{data[, cursor]}` envelope unwrapping is already built (gap-table item 18) and does not need rework here.
- **Gate / definition of done.** Ingestion tests cover an OpenCode session with at least one child session and show no duplicate chunk from one turn; if what is indexed changes, the bench gate rule of `docs/Implementation-plan.md` §4 applies (a before/after bench run, no regression).
- **Owner.** Core.

### O4 — extensions

- **Goal.** Add-on recipes and MCP use read the same on both harnesses; capability-provider gaps are recorded, not silently dropped; the MCP servers an add-on recipe's tools need are registered in OpenCode; an instance's external-systems side repository documents both harnesses.
- **Items.** Rewrite add-on recipes to name an MCP tool by its server and action in prose, never in CC's literal double-underscore form; write the generic rule for OpenCode's own MCP registration and per-tool permission mechanism (gap-table items 19, 20, 30) that an external-systems side repository must follow, and request the OpenCode-configuration workstream register the 5 servers an add-on recipe's tools need that are not already registered (a meeting-transcript server, an M365 server, a chat server, a sales-content server, and the Office bridge server), including the Office bridge's document-pane check; check how `ragnart/capability_resolve.py` reports a missing office-skill provider if O0's probe (item 21) finds the capability is not discovered; confirm live, once a server is registered, that its tools' schemas are picked up without a restart (gap-table item 22); note, generically, that an instance's external-systems side repository's own setup documentation today is written for one harness only — its registration commands and permission files assume Claude Code, and its MCP server table is incomplete — and record the recommendation that such a repository add the OpenCode registration and permission form alongside the existing one, with a per-harness column, so the same table states both harnesses' registration commands and permission files side by side; record the web-search route (gap-table item 32): a native `websearch` tool with a third-party backend (consent asked on first use; a `policies` entry with action `websearch.use` denies it) or a web-search MCP server, the instance choosing which.
- **Gate / definition of done.** The public add-on documentation names no MCP tool in the double-underscore form; a generic paragraph exists stating the per-harness capability-provider rule for an instance's external-systems side repository; the MCP-registration rule is written and the registration request to the configuration workstream is recorded; the side-repository documentation recommendation above is recorded for that repository to act on; the web-search route (item 32) is recorded as one of these two options.
- **Owner.** Core rules; the generic items apply to an instance's external-systems side repository, whose own edits are out of this repository's scope; the registration itself is owned by the OpenCode-configuration workstream.

### O5 — octmux

- **Goal.** The octmux-owned pieces of parity exist in octmux's own repository.
- **Items.** Subagent rows (not currently rendered, per its own tracked issue); a notification on background-result delivery; question/permission modals adapted for the notebook flows of O1/O2 (move-in, the Ruleset-update prompt); the same-host limitation of the status-line badge (gap-table item 9) stays documented; the session default model a client gets when it creates a session without naming one (gap-table item 26), given octmux's own bundled client is older than the reference server (gap-table item 31).
- **Gate / definition of done.** octmux's own definition of done, tracked by reference only; this plan records these as owned-elsewhere items and sets no gate on them.
- **Owner.** octmux (its own repository).

### O6 — parity check

- **Goal.** The same scripted flows run and pass in Claude Code and in octmux.
- **Flows.** Create/open a notebook; move-in; ask, including a list or multi-hop question dispatching background workers; search `@registry`; add an external item through an add-on; capture a page; read the status line/badge; verify a citation opens its source.
- **Recording.** Every flow's result (pass/fail, harness, any observed difference) is recorded in `docs/v1--Implementation-log.md` under O6.
- **Doc fixes on `main` at merge.** `docs/RAGNART-workflows.md:2225` ("OpenCode | ... | **Not built (v0.4c)**") corrected to what D71 already built; `docs/Implementation-plan.md` §8, row 8 ("OpenCode skill loading ... unverified") corrected to "verified live"; the matching `docs/Open-issues.md` items closed or narrowed to whatever O1 to O5 actually left open.
- **Gate / definition of done.** Every flow passes on both harnesses, or its failure is named as one of section 5's accepted, documented differences; the doc fixes are committed on `main` at the merge step only, never before.
- **Owner.** Core for the doc fixes (on `main`); each flow is exercised against whichever repository owns the piece under test.

### M — merge-or-drop decision

- **Goal.** Decide whether branch `opencode` merges into `main`.
- **Items.** The operator reviews O6's results against section 5's accepted list; merge only if every flow passes or every remaining gap is an accepted, documented difference; otherwise the branch is dropped per section 1, items 4 to 5.
- **Gate / definition of done.** The decision and its date are recorded in the log at M; the absorb-or-keep choice for these two docs (section 1, item 7) is decided at the same time.
- **Owner.** Operator decision, recorded by whichever session runs the merge.

## 7. Open parameters

1. **The worker cap under OpenCode.** LF-27's cap of 12 is a limit RAGNART's own skill text states; OpenCode enforces none itself. O0's probe 15 confirmed a child runs on an allowed model; the cap stays open until probe 12 (a fan-out cost/rate probe against the default model, including provider throttling) runs.
2. **The plugin reload rule for a global plugin.** Whether a `ragnart.js` change needs a full server restart, or is picked up live, is contradicted between the loader's reload-generation cache-busting and the operational fact that project plugins and `opencode.json` are read only when the service starts. Live, a new plugin file loads without a restart; whether an edited one is re-imported is the remaining part of O0's probe 9. Open until then.
3. **Provider failover and credential expiry, as operational risks rather than RAGNART parity items.** The reference server has no automatic cross-provider failover, and an expired credential hangs a call rather than failing fast. O0's probe 16 (a credential check ahead of a long fan-out) is the mitigation this plan adopts; the underlying risk itself is not this plan's to fix.

## 8. Status table

| Stage | Status |
|---|---|
| Evaluation (Phase 0) | done |
| O0 | in progress |
| O1 | planned |
| O2 | planned |
| O3 | planned |
| O4 | planned |
| O5 | planned |
| O6 | planned |
| M | planned |
