// ragnart.js — OpenCode server plugin for RAGNART. Template in the RAGNART repository; installed by hand as a symlink
// at ~/.config/opencode/plugins/ragnart.js (docs/RAGNART-statusline-install.md, OpenCode section).
//
// What it does, for every OpenCode client (the plugin runs in the server process):
//   - Session start. When a session is created, and again before its first prompt (the prompt hook covers the race),
//     it runs the shared hook skills/ragnart/hooks/session-start.sh with --cwd <session directory> --session <id>.
//     Inside a notebook the script records the notebook in the session state and prints two context lines.
//   - Context. Those two lines are added to the system context of every model request of that session.
//   - Permissions. Inside a notebook, the session's permissions get the RAGNART rules of notebook-permissions.json
//     (the same rules as D70 for Claude Code, in OpenCode's Ruleset shape). They are set for this session only; nothing
//     is written under the notebook or under ~/.config/opencode.
//
// Hard rules (this code runs inside the OpenCode server process):
//   - never throw out of a hook or an event handler; every failure is logged with a "ragnart:" prefix and swallowed
//   - bounded work: the hook script runs with a timeout
//   - only node: builtins are imported; no npm packages
//
// Symlink install: the module resolves its real path, so the template folder (../hooks, ./notebook-permissions.json)
// is found through a symlink at ~/.config/opencode/plugins/ragnart.js.

import { execFile } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fs.realpathSync(fileURLToPath(import.meta.url)));
const HOOK_PATH = path.join(HERE, "..", "hooks", "session-start.sh");
const RULES_PATH = path.join(HERE, "notebook-permissions.json");

// The hook is a few shell lines and a jq call at most; this bound only stops a hung run.
const HOOK_TIMEOUT_MS = 5000;

// Per session: { directory, started, context, permsRun }.
//   started   promise of the hook run (null before the run starts, or after a failed run, so the next call retries)
//   context   the two context lines, or null when the session is not in a notebook
//   permsRun  promise of the permission update (null until it runs, or after a failed run)
const cache = new Map();

// The RAGNART rules, loaded once at setup. Empty when the file cannot be read: no rules are then added (fail closed).
let RULES = [];

function errorText(err) {
  return err instanceof Error ? err.message : String(err);
}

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

function loadRules() {
  try {
    const parsed = JSON.parse(fs.readFileSync(RULES_PATH, "utf8"));
    if (!Array.isArray(parsed)) throw new Error("notebook-permissions.json is not an array");
    return parsed;
  } catch (err) {
    console.error("ragnart: notebook permissions not loaded:", errorText(err));
    return [];
  }
}

// Runs the hook for one session. Resolves to its stdout, or to null when the run failed (timeout, spawn error).
function runSessionStart(directory, sessionID) {
  return new Promise((resolve) => {
    try {
      execFile(
        "/bin/bash",
        [HOOK_PATH, ...sessionStartArgs(directory, sessionID)],
        { timeout: HOOK_TIMEOUT_MS, maxBuffer: 64 * 1024 },
        (err, stdout) => {
          if (err) {
            console.error("ragnart: session-start hook failed:", errorText(err));
            resolve(null);
            return;
          }
          resolve(String(stdout));
        },
      );
    } catch (err) {
      console.error("ragnart: session-start hook could not start:", errorText(err));
      resolve(null);
    }
  });
}

// Adds the RAGNART rules to the session's permissions. The update replaces the whole list, so the current list is read
// first and kept; only the missing RAGNART rules are appended.
function applyPermissions(ctx, sessionID, entry) {
  if (!entry.permsRun) {
    entry.permsRun = (async () => {
      const session = await ctx.session.get(sessionID);
      const existing = Array.isArray(session?.permissions) ? session.permissions : [];
      const add = rulesToAdd(existing, RULES);
      if (add.length > 0) {
        await ctx.session.update({ sessionID, permissions: [...existing, ...add] });
      }
    })().catch((err) => {
      entry.permsRun = null;
      console.error("ragnart: session permissions not applied:", errorText(err));
    });
  }
  return entry.permsRun;
}

// Makes sure the session has been checked: runs the hook once, and when the session is in a notebook, applies the
// permissions. Safe to call many times; a failed step is retried on the next call.
async function ensure(ctx, sessionID, directory) {
  if (typeof sessionID !== "string" || sessionID === "") return;
  let entry = cache.get(sessionID);
  if (!entry) {
    entry = { directory: null, started: null, context: null, permsRun: null };
    cache.set(sessionID, entry);
  }
  if (typeof directory === "string" && directory !== "") entry.directory = directory;
  if (!entry.directory) {
    console.error("ragnart: session directory unknown; session not checked:", sessionID);
    return;
  }
  if (!entry.started) {
    entry.started = runSessionStart(entry.directory, sessionID).then((stdout) => {
      if (stdout === null) {
        entry.started = null;
        return;
      }
      entry.context = parseContext(stdout);
    });
  }
  await entry.started;
  if (entry.context !== null) await applyPermissions(ctx, sessionID, entry);
}

// Subscribes to the event bus. Runs detached; any failure is logged only.
function startEventWatch(ctx) {
  const subscribe = ctx.event?.subscribe;
  if (typeof subscribe !== "function") {
    console.error("ragnart: ctx.event.subscribe unavailable; sessions are checked on their first prompt only");
    return;
  }
  (async () => {
    try {
      const stream = subscribe.call(ctx.event);
      if (!stream || typeof stream[Symbol.asyncIterator] !== "function") {
        console.error("ragnart: event subscription is not async-iterable; sessions are checked on their first prompt only");
        return;
      }
      for await (const event of stream) {
        if (event?.type !== "session.created") continue;
        try {
          await ensure(ctx, event.data?.sessionID, event.data?.location?.directory);
        } catch (err) {
          console.error("ragnart: session start failed:", errorText(err));
        }
      }
    } catch (err) {
      console.error("ragnart: event watch stopped:", errorText(err));
    }
  })();
}

export default {
  id: "ragnart",

  async setup(ctx) {
    RULES = loadRules();

    try {
      startEventWatch(ctx);
    } catch (err) {
      console.error("ragnart: event watch not started:", errorText(err));
    }

    // Before the first prompt of a session runs, the session must be checked. The hook awaits this run, so a prompt
    // that starts right after session.created does not race the permission update.
    await ctx.session.hook("prompt", async (event) => {
      try {
        const sessionID = event?.sessionID;
        let directory = cache.get(sessionID)?.directory;
        if (!directory) {
          const session = await ctx.session.get(sessionID);
          directory = session?.directory;
        }
        await ensure(ctx, sessionID, directory);
      } catch (err) {
        console.error("ragnart: prompt check failed:", errorText(err));
      }
    });

    // The context of a notebook session is added to every model request of that session.
    await ctx.session.hook("context", async (event) => {
      try {
        const entry = cache.get(event?.sessionID);
        if (!entry || entry.context === null || !Array.isArray(event.system)) return;
        event.system.push({ type: "text", text: entry.context });
      } catch (err) {
        console.error("ragnart: context not added:", errorText(err));
      }
    });
  },
};
