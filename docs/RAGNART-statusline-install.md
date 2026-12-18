---
title: "RAGNART -- status line and session-start hook: operator install"
created_at: 2026-12-02--09-06
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 drafts, promote, collateral format); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D70 notebook permissions; D69 follow-ups); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-02 -- O3 OpenCode section); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- O3 review fixes: main session only, skill discovery to confirm); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-02 -- O5 live-test fix: ctx.session.get/update request objects); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D71 OpenCode/octmux deployment); Claude Code (Claude Opus 5.5, 2026-12-03 -- the OPEN clause in the project-name colour); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-08 -- NB-B6 C2: /cd fires no hook on Claude Code 2.1.337, so the skill runs the entry step; the status line follows workspace.project_dir; the notebook unclear line); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-08 -- NB-B7 capture hook, PostToolUse WebFetch); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-18 -- O2 session.moved reaction and the capture-hook cross-instance dedupe)
updated_at: 2026-12-18--17-57
context: >
  Part 2 of the RAGNART status line (the agreed badge of RESEARCH-part2-statusline.md, PLAN-part2 step 7, decision D68).
  The repository holds the renderer (skills/ragnart/statusline/ragnart-statusline.sh), the session-state helper
  (skills/ragnart/bin/ragnart-stage) and the SessionStart hook (skills/ragnart/hooks/session-start.sh). The operator's
  global Claude Code status line (~/.claude/scripts/status-line.sh) and settings (~/.claude/settings.json) are outside
  the repository and are changed by hand, from the two blocks below. This document is that hand-applied diff. The
  Actor that wrote it did not change anything under ~/.claude.
---

# RAGNART in the Claude Code status line: operator install

**Status: not applied.** The two changes below are for the operator to read, confirm and apply by hand. Nothing under
`~/.claude` is changed by the repository or by the skill.

**Placeholder.** `<ragnart repo>` stands for the path of the RAGNART checkout, or of the worktree, that holds the
`skills/ragnart` folder. Substitute your own path in both blocks before you apply them. The placeholder is not a value
to paste.

## What it adds

- In a Claude Code session whose folder is a notebook, or in a session of the registry search workflow, four lines (or
  two, in the registry search workflow) at the foot of the status line: the notebook or the registry search, the
  workflow with the stage it is at, the resources, the collateral. The shapes are in `docs/RAGNART-workflows.md` §2.3.3.
- Outside a notebook and outside the registry search workflow, nothing: the renderer prints nothing, and the status line
  is what it was.
- A SessionStart hook that records the notebook for the session when Claude Code starts, resumes, clears or compacts in
  a notebook folder, and gives the model the notebook's name and grounding. Outside a notebook it does nothing.

The renderer reads files only: the session state, the notebook's `.ragnart/project.toml` and `index.json`, and the names
of the files under `resources/` and `collateral/`. It never runs the `ragnart` CLI, Python or the network. It needs `jq`
(version 1.6 or later); without `jq` it prints nothing.

## 1. The status line: `~/.claude/scripts/status-line.sh`

The script reads Claude Code's JSON into `$input` at its top, and its last statement is `echo -e "$status_line"`, which
prints the one-line status. Add the block below directly after that line, so that it is the last thing the script does:

```bash
# RAGNART_BLOCK_START -- RAGNART state lines (docs/RAGNART-statusline-install.md); delete this block to remove them
ragnart_statusline="<ragnart repo>/skills/ragnart/statusline/ragnart-statusline.sh"
if [ -x "$ragnart_statusline" ]; then
    printf '%s' "$input" | "$ragnart_statusline" --format ansi
fi
# RAGNART_BLOCK_END
```

The renderer takes the session id and the folder from the JSON on its standard input, so the block passes `$input` through
unchanged. Each line it prints is one row of the status line, after the existing one-line status.

Unified diff for `~/.claude/scripts/status-line.sh` (the context lines are the script's last two lines):

```diff
 # Output the status line
 echo -e "$status_line"
+# RAGNART_BLOCK_START -- RAGNART state lines (docs/RAGNART-statusline-install.md); delete this block to remove them
+ragnart_statusline="<ragnart repo>/skills/ragnart/statusline/ragnart-statusline.sh"
+if [ -x "$ragnart_statusline" ]; then
+    printf '%s' "$input" | "$ragnart_statusline" --format ansi
+fi
+# RAGNART_BLOCK_END
```

The block sits after the `# ORCHESTRA_BLOCK_START` … `# ORCHESTRA_BLOCK_END` block and the AYA field, and it does not
change `$status_line`, so the orchestra, Midway and AYA fields keep their place and their separators.

## 2. The SessionStart hook: `~/.claude/settings.json`

`hooks.SessionStart` is an array of entries, each `{"hooks": [{"type": "command", "command": "..."}]}`. Its existing
entries (the iTerm2 `it2` hook and the AYA hook) stay as they are. Add one entry at the end of that array, after a comma
that follows the last existing entry's closing brace:

```json
      {
        "hooks": [
          {
            "type": "command",
            "command": "\"<ragnart repo>/skills/ragnart/hooks/session-start.sh\""
          }
        ]
      }
```

The quotes in the `command` value are JSON escapes, as in the existing `it2` entry, so a path with a space still works.
The hook reads its JSON from standard input (`cwd`, `session_id`) and always exits 0. When it finds a notebook it runs
`bin/ragnart-stage enter-notebook` (it writes `~/.local/state/ragnart/sessions/<session id>.env`), and it prints two
lines to the session's context:

```
RAGNART notebook: <name> (<path>), registry <registry>, grounding <strict|open>.
Answer plain questions through /ragnart ask.
```

No JSON envelope is needed: plain stdout from a SessionStart hook is added to the model's context, as the Claude Code
hooks documentation describes.

### `/cd` and the entry step (Claude Code 2.1.337)

`/cd` fires no SessionStart hook and no CwdChanged hook on Claude Code 2.1.337 (the probe of 2026-12-07 found that a shell
`cd` fires CwdChanged, and `/cd` does not). This document therefore adds no hook registration for `/cd`. After the
operator's `/cd` into a notebook, the skill runs the same hook itself, in its Claude Code mode
(`session-start.sh --client claude-code --cwd <folder> --session "$CLAUDE_CODE_SESSION_ID"`), which records the notebook,
writes the notebook's permissions and prints the same context lines. That is the entry step in `skills/ragnart/SKILL.md`
(create and open a notebook). No change to `~/.claude/settings.json` is needed for it.

The status line decides a session's folder from `workspace.project_dir` of Claude Code's JSON. That field follows `/cd`
and not a shell `cd`, so the status line follows the operator's `/cd`. When the session state names a notebook that does
not contain that folder, the notebook block is replaced by one line, `RAGNART · notebook unclear`, which names the notebook
the state names and the session's folder. The session state is then not shown as the folder's notebook, and the operator
decides which one is right.

### The notebook's Claude Code permissions (D70)

When a session starts, resumes, clears or compacts in a notebook folder, and `<notebook>/.claude/settings.local.json`
does not exist, the hook writes that file from the template `skills/ragnart/hooks/notebook-settings.local.json`. It is
Claude Code's project-local settings for that notebook, so the rules apply to sessions started in the notebook and not
to the operator's user settings. The template holds these rules:

| Rule | Meaning |
|---|---|
| `allow`: `Bash(ragnart *)` | every `ragnart` command runs without a prompt or a classifier block |
| `allow`: `Bash(mv *)`, `Bash(cp *)`, `Bash(mkdir *)`, `Bash(ls *)`, `Bash(cd *)` | file moves and copies, folder creation, listing and changing folder run without a prompt |
| `ask`: `Bash(rm *)` | removing a file asks first |

The reason is that in auto mode Claude Code judges each shell command and never asks, so routine notebook actions were
blocked (`docs/Open-issues.md`, the auto-mode item). The template is broad on purpose, as the operator chose it
(`docs/RAGNART-design.md` D70): `mv` and `cp` match the command text anywhere in a command and can overwrite a file
without asking, and `ragnart *` includes `ragnart promote` and `ragnart collateral confirm`.

How the hook treats the file:

- It writes the file only when the path does not exist in any form. A file, a directory or a symlink (a dangling one
  too) at that path is left alone, and so is a `.claude` that is a symlink: the hook does not write through it.
- It never overwrites or merges an existing file, a malformed one included. The file is written to a temporary file in
  the same folder and then hard-linked into place, and the link fails rather than replace a file that appeared meanwhile.
- On any failure (an unwritable folder, a filesystem without hard links) it writes nothing, prints nothing extra and
  exits 0; its context output is unchanged.
- It writes nothing outside a notebook, and `ragnart init` and the other CLI commands write nothing into `.claude/`.
  OpenCode is not affected.

To change the rules, edit the file. To remove them, delete the file: the hook writes the template again at the next
session start in that notebook. To keep a notebook without rules, keep the file with no rules, for example `{}`. The
hook never rewrites a file that exists.

## 3. The capture hook: `~/.claude/settings.json`

`hooks.PostToolUse` is an array of entries, each `{"matcher": "...", "hooks": [{"type": "command", "command": "..."}]}`.
The capture hook is one entry, with the matcher `WebFetch`, so Claude Code runs it only after a WebFetch call. Add it at
the end of that array (create the array when the file has none), after a comma that follows the last entry's closing
brace:

```json
      {
        "matcher": "WebFetch",
        "hooks": [
          {
            "type": "command",
            "command": "\"<ragnart repo>/skills/ragnart/hooks/capture-hook.sh\""
          }
        ]
      }
```

The quotes in the `command` value are JSON escapes, as in section 2, so a path with a space still works. The hook reads
its JSON from standard input (`tool_name`, `tool_input.url`, `cwd`). When the call was a WebFetch and `cwd` is in a
notebook, and that notebook's `.ragnart/project.toml` does not set `capture = false`, it starts `ragnart capture <url>`
detached: stdin from `/dev/null`, output appended to `<notebook>/.ragnart/capture.log`. The URL is one argument, never
run through a shell. The hook prints nothing and always exits 0; the capture runs after it has returned.

What the operator needs:

- `ragnart` on the `PATH` of the Claude Code session, and `jq` (the status line needs it too). Without either, the hook
  does nothing.
- A captured page is untrusted data. It waits in `inbox/` (not indexed, no label, no commit) until
  `ragnart add inbox/<name>` keeps it, and `inbox/` items expire after 30 days (`ragnart gc` removes them).
- `capture = false` at the top of a notebook's `project.toml` turns the hook off for that notebook; `ragnart capture <url>`
  still works by hand.
- A capture that fails leaves its message in `<notebook>/.ragnart/capture.log`.

To remove it, delete the `PostToolUse` entry from `~/.claude/settings.json`. Nothing else changes.

## OpenCode

The skill, the `/ragnart` command and the session start work in OpenCode the same way as in Claude Code. The OpenCode
glue is two templates in `skills/ragnart/opencode/`, installed by hand as symlinks:

- `ragnart.js`, the OpenCode server plugin. It runs for every OpenCode client. When a session is created, and before its
  first prompt, it runs the shared hook `skills/ragnart/hooks/session-start.sh --cwd <session folder> --session <id>`.
  In a notebook the hook records the notebook in the session state and prints the two context lines; the plugin adds
  those lines to the system context of every model request of that session. Inside a notebook it also gives that session
  the RAGNART permissions: the same rules as the Claude Code template (the table in the D70 section above), in OpenCode's
  form. The rules apply to that session only, and to the main session only: subagent sessions get the context lines
  but never a permission update. The plugin writes nothing under the notebook or under `~/.config/opencode`.
  The permission update reads the session with `ctx.session.get({ sessionID })`, which returns the session record with
  its `permissions` (present when the session has rules, absent when it has none), and writes with
  `ctx.session.update({ sessionID, permissions })`, which replaces the whole list; the RAGNART rules are appended to the
  list read. A record that cannot be read (no session id, or `permissions` that is not a list) is skipped and logged
  with the prefix `ragnart: session permissions unreadable`; the session then keeps its rules and gets no RAGNART rules.
  Limitation: this relies on the OpenCode build returning `permissions` on the session record (checked against OpenCode
  source commit 445143a4b3, `packages/protocol/src/groups/session.ts`, `PublicSessionInfo`). On a build that drops the
  field, a session that has rules cannot be told apart from one without, so the RAGNART rules would replace them; do not
  run the plugin on such a build.
- The plugin also reacts to `session.moved` (the agent calling `opencode.session.move` from inside `execute`, D71's
  move-in item): it re-runs the entry hook for the session's new directory and re-applies the RAGNART permissions for
  a root session, the same way as at `session.created`. This runs independently in every plugin instance; both steps
  are idempotent (the hook records the same state again, and `rulesToAdd` adds nothing once the rules are already
  present), so no cross-instance coordination is needed for it. A child session whose parent the instance never saw is
  given no permissions when its parent cannot be read.
- The plugin also runs the capture hook on a completed `webfetch` tool call (the `execute.after` tool hook):
  it calls `skills/ragnart/hooks/capture-hook.sh` unchanged, with the same stdin shape as Claude Code's `PostToolUse`
  hook (`tool_name: "WebFetch"`, `tool_input.url`, `cwd` from the session's directory). Because the plugin runs in 3 to
  4 instances for one server, each instance would otherwise see the same tool call and run the hook more than once;
  the plugin claims each tool call once, across every instance, with an atomic marker file under
  `$XDG_STATE_HOME/ragnart/capture-dedupe/` (`fs.openSync(path, "wx")`; a marker older than an hour is pruned), so the
  hook runs once per webfetch call. The hook event for a direct `webfetch` call has been observed live on OpenCode
  2.6.4. The move reaction and the capture claim were checked live on 2.6.4 (the opt-in live test).
- `ragnart.md`, the command `/ragnart`. It loads the `ragnart` skill and treats the text after the command as the
  `/ragnart` request, with the same syntax as in Claude Code. It adds no command of its own.

The renderer is also usable from OpenCode: `ragnart-statusline.sh --format json` prints `{"mode": "notebook" | "registry",
"grounding": "strict" | "open", "lines": [...]}`, or nothing outside both workflows. The badge that shows these lines is
the octmux status line. octmux, the terminal client for OpenCode, runs the renderer itself. It is switched on by the
`ragnart.statusline` key of its own configuration, `~/.config/octmux/octmux.json`, which holds the path to the renderer:

```json
{ "ragnart": { "statusline": "<ragnart repo>/skills/ragnart/statusline/ragnart-statusline.sh" } }
```

octmux runs the renderer every 5 seconds and on a change of session, with its own working directory and the OpenCode
session id, and shows the `lines` as rows under the status line. Empty, failed, timed-out or malformed output shows no
badge. Without the key the badge is off. octmux and the renderer run on the same host, so the notebook must be on that
host too. The OpenCode desktop app has no status-line hook and shows no badge; it still gets the skill, the session
start and the permissions.

### Install (by hand, after reading the two templates)

`<ragnart repo>` is the placeholder for the RAGNART checkout, or the worktree, that holds `skills/ragnart`. Substitute
your own path. The commands are not run by the repository.

```bash
mkdir -p ~/.config/opencode/plugins ~/.config/opencode/commands
ln -s "<ragnart repo>/skills/ragnart/opencode/ragnart.js" ~/.config/opencode/plugins/ragnart.js
ln -s "<ragnart repo>/skills/ragnart/opencode/ragnart.md" ~/.config/opencode/commands/ragnart.md
```

The skill itself is not linked a second time. OpenCode finds it through the existing link `~/.claude/skills/ragnart`,
the one the Claude Code install uses, by its Claude-compatible discovery (confirmed by the live test, OpenCode 2.4.3).
The plugin finds the hook and the rules file through the real path of the symlink, so the templates stay in the
repository.

**Optional: a native skill link (to test a branch).** A link under OpenCode's own skill folder overrides the
`~/.claude/skills` copy. Use it to run the skill of a worktree or a branch in OpenCode while Claude Code keeps the
installed copy:

```bash
mkdir -p ~/.config/opencode/skills
ln -s "<ragnart repo>/skills/ragnart" ~/.config/opencode/skills/ragnart
```

Delete that link to return to the `~/.claude/skills` copy.

### Restart and the plugin log

Restart the OpenCode server after the links are made or repointed; a later edit of the linked `ragnart.js` is picked up without a restart. Quitting and reopening the
OpenCode app is not enough: the plugin watcher re-imports a changed plugin, but the server process keeps the old module
in its cache. Restart the process that runs `opencode-cli serve` (stop it and start it again, or restart its service
when a service manager runs it). The plugin is set up once per server instance and location, so a server with several
locations logs one `setup done` line for each; the handling is idempotent.

The plugin logs its errors and its `ragnart: info:` decision points to the server's console and to a bounded file,
`~/.local/state/ragnart/opencode-plugin.log` (`$XDG_STATE_HOME/ragnart/opencode-plugin.log` when that is set). Past 256 KB
the file is cut to its last 128 KB. Only `session.created` is logged as a bus event, so the log shows one event line per
session start. To follow a session start:

```bash
tail -f ~/.local/state/ragnart/opencode-plugin.log
```

### Verify

1. Start OpenCode in a scratch notebook folder (a folder with `ragnart init` run in it). Send a `/ragnart ask <question>`.
   The model loads the skill and answers the question as the skill defines.
2. Ask the model which notebook it is in. The hook's two lines are in its context.
3. The state file records the notebook under the OpenCode session id, in the same place the hook writes it for Claude
   Code (`ragnart-stage`, under `~/.local/state/ragnart/sessions/`).
4. In the same session, a shell command `ragnart …` runs without a prompt, and `rm …` asks first. In a session started
   outside a notebook, the same `rm` follows OpenCode's usual rules, and nothing from RAGNART is added.

**Headless runs.** `opencode run` cannot answer a question. Every `ask` rule is rejected automatically there, unless
`--auto` is given. A notebook command that needs an `ask` (`rm`) therefore fails in a headless run unless `--auto` is
used.

### Remove

Delete the two links, then restart OpenCode:

```bash
rm ~/.config/opencode/plugins/ragnart.js ~/.config/opencode/commands/ragnart.md
```

Deleting the links removes the plugin and the command, and a native skill link is deleted too if it was made. Then
restart the OpenCode server. Sessions already open keep the permissions they were given until they end. Nothing under a notebook needs to be cleaned up, because nothing was written there.

## Verify

1. **The renderer, by hand.** In a scratch notebook folder (a folder with `ragnart init` run in it), run:

   ```bash
   printf '{"cwd": "<scratch notebook folder>", "session_id": "verify-1"}' | "<ragnart repo>/skills/ragnart/statusline/ragnart-statusline.sh" --format plain
   ```

   Expect the notebook block: the `RAGNART · Notebook …` line, then one row each for `Workflow:`, `Resources:`,
   `Collateral:` and `Drafts:`. Every row starts at the left margin, with no leading space, and each kind of content is
   one row (items joined with ` ‖ `). An empty notebook shows `Collateral: 0` and `Drafts: 0`. A notebook with a draft
   shows it by name, `fresh` or `stale`, as `Drafts: 1 -- launch-notes.md: fresh · updated 11:40Z`.

2. **A fresh Claude Code session.** Start `claude` from inside the scratch notebook folder. Expect the status line's
   existing one-line status, followed by the RAGNART rows of the notebook block (the header, then `Workflow:`, `Resources:`, `Collateral:` and `Drafts:`), each on its own row. A stale collateral item reads `stale, advisory` in a dim colour, which is not an error. Then:
   - `/ragnart ask <question>`: the `Workflow` line shows `ask ▶ [query ✓ → search ▶ …]` while the answer is made, and
     `ask ✓ · good_hits K · via …` after it.
   - `/ragnart grounding open`: the `answers:` clause of the first line reads `OPEN (sources + own knowledge, uncited
     marked)` in the open colour (the project name's colour). `/ragnart grounding strict` puts it back.
   - `/ragnart exit` inside the notebook is refused, and the status line does not change.
   - Ask the model which notebook it is in: the hook's two lines are in its context.

3. **Outside a notebook.** Start `claude` in an ordinary folder: no RAGNART lines appear, and the status line is what it
   was before the change.

**Fallback if the lines do not render as separate rows.** If Claude Code shows only the first RAGNART line, joins the rows,
or shows the lines garbled, do not change the block by hand into some other form. Remove the block, from
`# RAGNART_BLOCK_START` to `# RAGNART_BLOCK_END`, which restores the status line exactly as it was. The SessionStart entry
can stay: it changes no status line. A one-line form (the fields joined by `‖`) is not built and needs its own design step,
recorded in `docs/Open-issues.md`; report the rendering to the Brain before choosing one.

**To remove everything.** Delete the `RAGNART_BLOCK_START` … `RAGNART_BLOCK_END` block from the status line script, and
the SessionStart entry from `~/.claude/settings.json`. The state files under `~/.local/state/ragnart/sessions/` are reaped
after seven days; they can also be deleted by hand.
