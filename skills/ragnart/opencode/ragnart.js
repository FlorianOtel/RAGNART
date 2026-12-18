// ragnart.js — OpenCode server plugin for RAGNART. Template in the RAGNART repository; installed by hand as a symlink
// at ~/.config/opencode/plugins/ragnart.js (docs/RAGNART-statusline-install.md, OpenCode section).
//
// What it does, for every OpenCode client (the plugin runs in the server process):
//   - Session start. When a session is created, and again before its first prompt (the prompt hook covers the race),
//     it runs the shared hook skills/ragnart/hooks/session-start.sh with --cwd <session directory> --session <id>.
//     Inside a notebook the script records the notebook in the session state and prints two context lines.
//   - Context. Those two lines are added to the system context of every model request of that session, subagent
//     sessions included.
//   - Permissions. Inside a notebook, the permissions of the main (root) session get the RAGNART rules of
//     notebook-permissions.json (the same rules as D70 for Claude Code, in OpenCode's Ruleset shape). They are set for
//     that session only; nothing is written under the notebook or under ~/.config/opencode. Subagent sessions (those
//     with a parentID) never get a permission update, because a session allow rule would override an agent's deny.
//     A session whose parent is unknown gets no permission update either.
//
// Log. Every message (errors, and "ragnart: info:" decision points) goes to console.error and to a bounded file,
// $XDG_STATE_HOME/ragnart/opencode-plugin.log (default ~/.local/state/ragnart/opencode-plugin.log). See defaultLog.
//
// Hard rules (this code runs inside the OpenCode server process):
//   - never throw out of a hook or an event handler; every failure is logged with a "ragnart:" prefix and swallowed
//   - bounded work: the hook script runs with a timeout
//   - only node: builtins are imported; no npm packages
//
// Symlink install: the module resolves its real path, so the template folder (../hooks, ./notebook-permissions.json)
// is found through a symlink at ~/.config/opencode/plugins/ragnart.js.

import { execFile as nodeExecFile } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fs.realpathSync(fileURLToPath(import.meta.url)));
const HOOK_PATH = path.join(HERE, "..", "hooks", "session-start.sh");
const RULES_PATH = path.join(HERE, "notebook-permissions.json");

// The hook is a few shell lines and a jq call at most; this bound only stops a hung run.
const HOOK_TIMEOUT_MS = 5000;

// The argument list of the hook for one session. The flags select the hook's OpenCode path; stdin is never read.
export function sessionStartArgs(directory, sessionID) {
  return ["--cwd", directory, "--session", sessionID];
}

// The context text for stdout of the hook: the trimmed output, or null when it is empty (not a notebook).
export function parseContext(stdout) {
  if (typeof stdout !== "string") return null;
  const text = stdout.replace(/\s+$/, "");
  return text === "" ? null : text;
}

// The parent of a session record (a Session.Info, or the data of session.created): the parentID string for a child
// (subagent) session, null for a root session, undefined when the record is missing (unknown).
export function parentOf(record) {
  if (!record || typeof record !== "object") return undefined;
  return typeof record.parentID === "string" && record.parentID !== "" ? record.parentID : null;
}

// The rules of `rules` that `existing` does not hold yet, compared by action, resource and effect. A rule repeated in
// `rules` is added once. The result holds fresh objects with exactly these three fields.
export function rulesToAdd(existing, rules) {
  const key = (rule) => `${rule.action}\u0000${rule.resource}\u0000${rule.effect}`;
  const seen = new Set((Array.isArray(existing) ? existing : []).filter(Boolean).map(key));
  const out = [];
  for (const rule of Array.isArray(rules) ? rules : []) {
    if (!rule || typeof rule !== "object") continue;
    const k = key(rule);
    if (seen.has(k)) continue;
    seen.add(k);
    out.push({ action: rule.action, resource: rule.resource, effect: rule.effect });
  }
  return out;
}

// The permissions list of a session record from ctx.session.get: [] when the record has no `permissions` field (the
// stored ruleset is NULL), the list when it is one, null when the record cannot be read (not a session record, or a
// `permissions` value that is not a list). A null means the update is skipped, so existing rules are never replaced
// blindly.
export function permissionsOf(record) {
  if (!record || typeof record !== "object" || typeof record.id !== "string") return null;
  if (record.permissions === undefined) return [];
  return Array.isArray(record.permissions) ? record.permissions : null;
}

function errorText(err) {
  return err instanceof Error ? err.message : String(err);
}

// The file log. Past LOG_MAX_BYTES the file is cut to its last LOG_KEEP_BYTES, starting after a line break.
export const LOG_MAX_BYTES = 256 * 1024;
export const LOG_KEEP_BYTES = 128 * 1024;

export function logFilePath(env = process.env) {
  const stateHome = env.XDG_STATE_HOME || path.join(env.HOME || os.homedir(), ".local", "state");
  return path.join(stateHome, "ragnart", "opencode-plugin.log");
}

// Appends `text` to `file` (creating its folder), then keeps the file bounded. Never throws.
export function appendBounded(file, text) {
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.appendFileSync(file, text);
    const size = fs.statSync(file).size;
    if (size <= LOG_MAX_BYTES) return;
    const fd = fs.openSync(file, "r");
    let tail;
    try {
      const buffer = Buffer.alloc(LOG_KEEP_BYTES);
      const read = fs.readSync(fd, buffer, 0, LOG_KEEP_BYTES, size - LOG_KEEP_BYTES);
      tail = buffer.subarray(0, read);
    } finally {
      fs.closeSync(fd);
    }
    const firstBreak = tail.indexOf(0x0a);
    if (firstBreak >= 0) tail = tail.subarray(firstBreak + 1);
    fs.writeFileSync(file, tail);
  } catch {
    // the log must never break the plugin
  }
}

// The default logger: one line per message, "<ISO time> <message>", appended to the file log and sent to console.error.
export function defaultLog(...args) {
  try {
    const text = args.map((arg) => (arg instanceof Error ? arg.message : String(arg))).join(" ");
    const line = `${new Date().toISOString()} ${text}`;
    appendBounded(logFilePath(), `${line}\n`);
    console.error(line);
  } catch {
    // the log must never break the plugin
  }
}

// The capture hook: the same script Claude Code's PostToolUse hook runs for WebFetch, called unchanged.
const CAPTURE_HOOK_PATH = path.join(HERE, "..", "hooks", "capture-hook.sh");
// Far longer than any plugin instance needs to see the same tool call.
export const CAPTURE_DEDUPE_TTL_MS = 60 * 60 * 1000;

// The folder of the capture markers: one empty file per claimed tool call, shared by every plugin instance of a server.
export function captureDedupeDir(env = process.env) {
  const stateHome = env.XDG_STATE_HOME || path.join(env.HOME || os.homedir(), ".local", "state");
  return path.join(stateHome, "ragnart", "capture-dedupe");
}

// Deletes every marker in `dir` older than CAPTURE_DEDUPE_TTL_MS. Best-effort; never throws.
export function pruneCaptureMarkers(dir) {
  try {
    const now = Date.now();
    for (const name of fs.readdirSync(dir)) {
      const file = path.join(dir, name);
      try {
        if (now - fs.statSync(file).mtimeMs > CAPTURE_DEDUPE_TTL_MS) fs.unlinkSync(file);
      } catch {
        // another instance may already have removed it
      }
    }
  } catch {
    // pruning is best-effort
  }
}

// True the first time `key` is claimed (across every plugin instance of this server): the marker file is created
// with O_EXCL, so only the instance that creates it gets true. A pre-existing marker, or any filesystem error,
// returns false, so a webfetch call is captured by at most one instance, never by none through a race it cannot
// detect, and never by more than one.
export function claimCapture(key, dir = captureDedupeDir()) {
  const safeKey = key.replace(/[^A-Za-z0-9_.-]/g, "_");
  try {
    fs.mkdirSync(dir, { recursive: true });
    pruneCaptureMarkers(dir);
    fs.closeSync(fs.openSync(path.join(dir, safeKey), "wx"));
    return true;
  } catch (err) {
    if (err && err.code === "EEXIST") return false;
    defaultLog("ragnart: capture dedupe marker not written:", errorText(err));
    return false;
  }
}

// How a session's parent reads in a log line.
function parentText(parentID) {
  if (parentID === undefined) return "unknown";
  return parentID === null ? "root" : parentID;
}

// Creates the plugin. `deps` replaces the process-level helpers for tests: execFile, readFile(path) -> text, hookPath,
// rulesPath, captureHookPath, captureDedupeDir, log(...args). The defaults are the real ones (log: defaultLog). All
// state (the session cache, the rules) is per instance.
export function createPlugin(deps = {}) {
  const execFile = deps.execFile ?? nodeExecFile;
  const readFile = deps.readFile ?? ((file) => fs.readFileSync(file, "utf8"));
  const hookPath = deps.hookPath ?? HOOK_PATH;
  const rulesPath = deps.rulesPath ?? RULES_PATH;
  const captureHookPath = deps.captureHookPath ?? CAPTURE_HOOK_PATH;
  const captureDir = deps.captureDedupeDir ?? captureDedupeDir();
  const log = deps.log ?? defaultLog;
  const info = (message) => log(`ragnart: info: ${message}`);

  // Per session: { directory, parentID, started, context, permsRun }.
  //   directory  the session folder, or null when not known yet
  //   parentID   a string for a child session, null for a root session, undefined until known
  //   started    promise of the hook run (null before the run starts, or after a failed run, so the next call retries)
  //   context    the two context lines, or null when the session is not in a notebook
  //   permsRun   promise of the permission update (null until it runs, or after a failed run)
  //   pushLogged true once the first context push of the session has been logged
  const cache = new Map();

  function getEntry(sessionID) {
    let entry = cache.get(sessionID);
    if (!entry) {
      entry = { directory: null, parentID: undefined, started: null, context: null, permsRun: null, pushLogged: false };
      cache.set(sessionID, entry);
    }
    return entry;
  }

  // The RAGNART rules, loaded once at setup. Empty when the file cannot be read: no rules are then added (fail closed).
  let RULES = [];

  function loadRules() {
    try {
      const parsed = JSON.parse(readFile(rulesPath));
      if (!Array.isArray(parsed)) throw new Error("notebook-permissions.json is not an array");
      return parsed;
    } catch (err) {
      log("ragnart: notebook permissions not loaded:", errorText(err));
      return [];
    }
  }

  // Runs the hook for one session. Resolves to its stdout, or to null when the run failed (timeout, spawn error).
  function runSessionStart(directory, sessionID) {
    return new Promise((resolve) => {
      try {
        execFile(
          "/bin/bash",
          [hookPath, ...sessionStartArgs(directory, sessionID)],
          { timeout: HOOK_TIMEOUT_MS, maxBuffer: 64 * 1024 },
          (err, stdout) => {
            if (err) {
              log("ragnart: session-start hook failed:", errorText(err));
              resolve(null);
              return;
            }
            resolve(String(stdout));
          },
        );
      } catch (err) {
        log("ragnart: session-start hook could not start:", errorText(err));
        resolve(null);
      }
    });
  }

  // Adds the RAGNART rules to the session's permissions. The update replaces the whole list, so the current list is
  // read first and kept; only the missing RAGNART rules are appended. Runs once per session.
  //
  // The OpenCode request shapes (OpenCode packages/plugin/src/promise/adapter.ts, SessionEndpoints):
  //   ctx.session.get({ sessionID })                          -> the session record (PublicSessionInfo, packages/protocol/
  //                                                              src/groups/session.ts); `permissions` is there when the
  //                                                              session has a ruleset and absent when the stored column is
  //                                                              NULL (packages/core/src/session/info.ts, fromRow)
  //   ctx.session.update({ sessionID, permissions: [...] })   -> replaces the ruleset (setPermissions)
  // Limitation: a session's rules can only be read through `permissions` of that record. If an OpenCode build stopped
  // returning the field, a session that has rules would look empty here, so the list is not trusted then: see
  // permissionsOf, which skips the update for a record that cannot be read.
  function applyPermissions(ctx, sessionID, entry) {
    if (!entry.permsRun) {
      entry.permsRun = (async () => {
        const session = await ctx.session.get({ sessionID });
        const existing = permissionsOf(session);
        if (existing === null) {
          info(`permissionsOf result: null sessionID=${sessionID}`);
          log("ragnart: session permissions unreadable; not applied:", sessionID);
          return;
        }
        info(`permissionsOf result: count=${existing.length} sessionID=${sessionID}`);
        const add = rulesToAdd(existing, RULES);
        if (add.length === 0) {
          info(`update skipped: every RAGNART rule is present sessionID=${sessionID}`);
          return;
        }
        info(`update called: added=${add.length} total=${existing.length + add.length} sessionID=${sessionID}`);
        try {
          await ctx.session.update({ sessionID, permissions: [...existing, ...add] });
        } catch (err) {
          info(`update rejected: ${errorText(err)} sessionID=${sessionID}`);
          throw err;
        }
        info(`update resolved sessionID=${sessionID}`);
      })().catch((err) => {
        entry.permsRun = null;
        log("ragnart: session permissions not applied:", errorText(err));
      });
    }
    return entry.permsRun;
  }

  // Makes sure the session has been checked: runs the hook once, and when the session is in a notebook and is a root
  // session, applies the permissions. Safe to call many times; a failed step is retried on the next call.
  // `parentID` is a string (child), null (root) or undefined (unknown; then no permissions are applied).
  async function ensure(ctx, sessionID, { directory, parentID }) {
    if (typeof sessionID !== "string" || sessionID === "") return;
    let entry = getEntry(sessionID);
    if (typeof directory === "string" && directory !== "") entry.directory = directory;
    if (parentID !== undefined) entry.parentID = parentID;
    info(
      `ensure start: sessionID=${sessionID} directory=${entry.directory ?? "-"} parentID=${parentText(entry.parentID)}`,
    );
    if (!entry.directory) {
      log("ragnart: session directory unknown; session not checked:", sessionID);
      return;
    }
    if (!entry.started) {
      entry.started = runSessionStart(entry.directory, sessionID).then((stdout) => {
        if (stdout === null) {
          entry.started = null;
          return;
        }
        entry.context = parseContext(stdout);
        info(
          entry.context === null
            ? `hook stdout empty (not a notebook): sessionID=${sessionID}`
            : `hook stdout non-empty (notebook context): sessionID=${sessionID}`,
        );
      });
    }
    await entry.started;
    if (entry.context === null) return;
    if (entry.parentID === null) {
      await applyPermissions(ctx, sessionID, entry);
    } else if (entry.parentID === undefined) {
      log("ragnart: session parent unknown; permissions not applied:", sessionID);
    }
  }

  // Reacts to session.moved (opencode.session.move, called by the agent inside `execute`): updates the cached
  // directory, re-runs the entry hook for the new directory, and (for a root session) re-applies the RAGNART
  // permissions, the same way as at session.created. Safe in every plugin instance: the hook records the same state
  // again, and rulesToAdd adds nothing once the rules are already present, so no cross-instance coordination is
  // needed here. When this instance never saw the session's parent, the parent is read first, so a child session is
  // never given root permissions; a failed read leaves the parent unknown, which applies no permissions.
  async function handleMoved(ctx, sessionID, directory) {
    if (typeof sessionID !== "string" || sessionID === "" || typeof directory !== "string" || directory === "") return;
    const entry = getEntry(sessionID);
    entry.directory = directory;
    entry.started = null;
    entry.permsRun = null;
    info(`moved: sessionID=${sessionID} directory=${directory}`);
    let parentID = entry.parentID;
    if (parentID === undefined) {
      try {
        parentID = parentOf(await ctx.session.get({ sessionID }));
      } catch (err) {
        log("ragnart: session parent not read after move:", errorText(err));
      }
    }
    await ensure(ctx, sessionID, { directory, parentID });
  }

  // Subscribes to the event bus. Runs detached; any failure is logged only.
  function startEventWatch(ctx) {
    const subscribe = ctx.event?.subscribe;
    if (typeof subscribe !== "function") {
      log("ragnart: ctx.event.subscribe unavailable; sessions are checked on their first prompt only");
      return;
    }
    (async () => {
      try {
        const stream = subscribe.call(ctx.event);
        if (!stream || typeof stream[Symbol.asyncIterator] !== "function") {
          log("ragnart: event subscription is not async-iterable; sessions are checked on their first prompt only");
          return;
        }
        for await (const event of stream) {
          if (event?.type === "session.created") {
            info(`event received: type=${event.type} sessionID=${event?.data?.sessionID ?? "-"}`);
            const data = event.data;
            try {
              await ensure(ctx, data?.sessionID, { directory: data?.location?.directory, parentID: parentOf(data) });
            } catch (err) {
              log("ragnart: session start failed:", errorText(err));
            }
          } else if (event?.type === "session.moved") {
            info(`event received: type=${event.type} sessionID=${event?.data?.sessionID ?? "-"}`);
            try {
              await handleMoved(ctx, event?.data?.sessionID, event?.data?.location?.directory);
            } catch (err) {
              log("ragnart: session moved handling failed:", errorText(err));
            }
          }
        }
      } catch (err) {
        log("ragnart: event watch stopped:", errorText(err));
      }
    })();
  }

  // The directory of a session: the cached one, else the session record's location.directory (null when unknown).
  async function resolveDirectory(ctx, sessionID) {
    const entry = cache.get(sessionID);
    if (entry?.directory) return entry.directory;
    try {
      const session = await ctx.session.get({ sessionID });
      return session?.location?.directory ?? null;
    } catch {
      return null;
    }
  }

  // Runs the capture hook for one completed webfetch call, at most once across every plugin instance.
  async function runCaptureHook(ctx, event) {
    try {
      if (event?.tool !== "webfetch" || event?.status !== "completed") return;
      const url = event?.input?.url;
      const sessionID = event?.sessionID;
      const callID = event?.id;
      if (typeof url !== "string" || url === "") return;
      if (typeof sessionID !== "string" || sessionID === "" || typeof callID !== "string" || callID === "") return;
      if (!claimCapture(`${sessionID}_${callID}`, captureDir)) return;
      const directory = await resolveDirectory(ctx, sessionID);
      if (!directory) return;
      const stdin = JSON.stringify({ tool_name: "WebFetch", tool_input: { url }, cwd: directory });
      const child = execFile(
        "/bin/bash",
        [captureHookPath],
        { cwd: directory, timeout: HOOK_TIMEOUT_MS, maxBuffer: 64 * 1024 },
        (err) => {
          if (err) log("ragnart: capture hook failed:", errorText(err));
        },
      );
      if (child && child.stdin) child.stdin.end(stdin);
    } catch (err) {
      log("ragnart: capture hook not run:", errorText(err));
    }
  }

  return {
    id: "ragnart",

    async setup(ctx) {
      RULES = loadRules();

      try {
        startEventWatch(ctx);
      } catch (err) {
        log("ragnart: event watch not started:", errorText(err));
      }

      // Before the first prompt of a session runs, the session must be checked. The hook awaits this run, so a prompt
      // that starts right after session.created does not race the permission update. A session that is not in the
      // cache, or whose parent is not known yet, is fetched first; Session.Info keeps its folder in location.directory.
      await ctx.session.hook("prompt", async (event) => {
        try {
          const sessionID = event?.sessionID;
          if (typeof sessionID !== "string" || sessionID === "") return;
          const known = cache.get(sessionID);
          let directory = known?.directory ?? null;
          let parentID = known?.parentID;
          const fetchRecord = !directory || parentID === undefined;
          info(
            `prompt hook: sessionID=${sessionID} cached=${known ? "yes" : "no"} fallback get=${fetchRecord ? "yes" : "no"}`,
          );
          if (fetchRecord) {
            // The record's parentID is present for a child session only; an absent one is a root session
            // (packages/core/src/session/info.ts, fromRow, leaves parentID undefined when parent_id is NULL). The
            // session.created event carries the parent too and is preferred when it has been seen.
            const session = await ctx.session.get({ sessionID });
            if (!directory) directory = session?.location?.directory;
            if (parentID === undefined) parentID = parentOf(session);
          }
          await ensure(ctx, sessionID, { directory, parentID });
        } catch (err) {
          log("ragnart: prompt check failed:", errorText(err));
        }
      });

      // The context of a notebook session is added to every model request of that session.
      await ctx.session.hook("context", async (event) => {
        try {
          const entry = cache.get(event?.sessionID);
          if (!entry || entry.context === null || !Array.isArray(event.system)) return;
          event.system.push({ type: "text", text: entry.context });
          if (!entry.pushLogged) {
            entry.pushLogged = true;
            info(`context pushed: sessionID=${event.sessionID}`);
          }
        } catch (err) {
          log("ragnart: context not added:", errorText(err));
        }
      });

      // A completed webfetch call runs the capture hook (also for a code-mode call: the tool is still "webfetch").
      if (typeof ctx.tool?.hook === "function") {
        await ctx.tool.hook("execute.after", async (event) => {
          await runCaptureHook(ctx, event);
        });
      } else {
        log("ragnart: ctx.tool.hook unavailable; the capture hook is not wired for this server");
      }

      info(`setup done: rules=${RULES.length}`);
    },
  };
}

export default createPlugin();
