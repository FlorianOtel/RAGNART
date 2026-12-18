// Tests for ragnart.js. Run with: node --test skills/ragnart/opencode/ragnart.test.js
// (tests/test_opencode_templates.py runs this file when node is available.)

import { test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import {
  appendBounded,
  CAPTURE_DEDUPE_TTL_MS,
  claimCapture,
  createPlugin,
  LOG_KEEP_BYTES,
  LOG_MAX_BYTES,
  logFilePath,
  parentOf,
  parseContext,
  permissionsOf,
  pruneCaptureMarkers,
  rulesToAdd,
  sessionStartArgs,
} from "./ragnart.js";

const ALLOW_RAGNART = { action: "shell", resource: "ragnart *", effect: "allow" };
const ASK_RM = { action: "shell", resource: "rm *", effect: "ask" };

const RULES_FILE = fileURLToPath(new URL("./notebook-permissions.json", import.meta.url));
const TEMPLATE_RULES = JSON.parse(fs.readFileSync(RULES_FILE, "utf8"));
const NOTEBOOK_TEXT = "RAGNART notebook: ACME (/nb), registry home, grounding strict.";

test("sessionStartArgs passes the directory and the session id as flags", () => {
  assert.deepEqual(sessionStartArgs("/work/notebook", "ses_1"), ["--cwd", "/work/notebook", "--session", "ses_1"]);
});

test("parseContext returns the trimmed text of the hook output", () => {
  const stdout = "RAGNART notebook: ACME (/work/nb), registry home, grounding strict.\nAnswer plain questions through /ragnart ask.\n";
  assert.equal(
    parseContext(stdout),
    "RAGNART notebook: ACME (/work/nb), registry home, grounding strict.\nAnswer plain questions through /ragnart ask.",
  );
});

test("parseContext returns null when the output is empty or blank", () => {
  assert.equal(parseContext(""), null);
  assert.equal(parseContext("\n \n"), null);
  assert.equal(parseContext(undefined), null);
});

test("parentOf reads a child, a root and an unknown record", () => {
  assert.equal(parentOf({ parentID: "ses_p" }), "ses_p");
  assert.equal(parentOf({}), null);
  assert.equal(parentOf({ parentID: "" }), null);
  assert.equal(parentOf(undefined), undefined);
  assert.equal(parentOf(null), undefined);
});

test("rulesToAdd returns every rule when the session holds none", () => {
  const rules = [ALLOW_RAGNART, ASK_RM];
  assert.deepEqual(rulesToAdd([], rules), rules);
  assert.deepEqual(rulesToAdd(undefined, rules), rules);
});

test("rulesToAdd skips a rule already present by action, resource and effect", () => {
  const existing = [{ action: "shell", resource: "ragnart *", effect: "allow", extra: "kept elsewhere" }];
  assert.deepEqual(rulesToAdd(existing, [ALLOW_RAGNART, ASK_RM]), [ASK_RM]);
});

test("rulesToAdd treats the same resource with another effect as a different rule", () => {
  const existing = [{ action: "shell", resource: "rm *", effect: "deny" }];
  assert.deepEqual(rulesToAdd(existing, [ASK_RM]), [ASK_RM]);
});

test("rulesToAdd adds a repeated rule once and never mutates its inputs", () => {
  const existing = [{ action: "shell", resource: "git *", effect: "allow" }];
  const rules = [ALLOW_RAGNART, { ...ALLOW_RAGNART, extra: 1 }];
  const before = JSON.stringify([existing, rules]);
  assert.deepEqual(rulesToAdd(existing, rules), [ALLOW_RAGNART]);
  assert.equal(JSON.stringify([existing, rules]), before);
});

test("rulesToAdd ignores malformed entries", () => {
  assert.deepEqual(rulesToAdd([null], [null, "text", ASK_RM]), [ASK_RM]);
  assert.deepEqual(rulesToAdd([], undefined), []);
});

test("permissionsOf reads the permissions list of a session record", () => {
  assert.deepEqual(permissionsOf({ id: "ses_1", permissions: [ALLOW_RAGNART] }), [ALLOW_RAGNART]);
  assert.deepEqual(permissionsOf({ id: "ses_1", permissions: [] }), []);
  // The record has no permissions field when the stored ruleset is NULL: no rules, not an unreadable record.
  assert.deepEqual(permissionsOf({ id: "ses_1", location: { directory: "/nb" } }), []);
});

test("permissionsOf returns null when the record cannot be read", () => {
  assert.equal(permissionsOf(undefined), null);
  assert.equal(permissionsOf(null), null);
  assert.equal(permissionsOf({ permissions: [] }), null);
  assert.equal(permissionsOf({ id: "ses_1", permissions: "allow" }), null);
  assert.equal(permissionsOf({ id: "ses_1", permissions: null }), null);
});

// ---- plugin behaviour, with a fake OpenCode ctx and a fake execFile -------------------------------------------------

// Lets every pending promise and callback of the plugin run before the test looks at the results.
async function settle() {
  for (let i = 0; i < 20; i++) await new Promise((resolve) => setImmediate(resolve));
}

// The request objects of the OpenCode promise SDK (packages/plugin/src/promise/adapter.ts, SessionEndpoints). A bare
// string is not a request: the SDK decodes its input against the endpoint's params and payload, so it rejects.
function requireSessionRequest(name, request) {
  if (!request || typeof request !== "object" || typeof request.sessionID !== "string") {
    throw new TypeError(`${name} takes an object with a sessionID string, got ${JSON.stringify(request)}`);
  }
}

// A fake ctx. `sessions` maps session ids to session records as session.get returns them (OpenCode PublicSessionInfo:
// `id`, `permissions` and `parentID` only when set). `notebooks` lists the folders whose hook run prints context;
// every other folder prints nothing. `fail` makes single methods reject or throw; `getEmpty` makes get return nothing.
function fakeHost({ sessions = {}, notebooks = [], events = [], fail = {}, getEmpty = false } = {}) {
  const hooks = {};
  const calls = { execs: [], gets: [], updates: [], logs: [], captureStdins: [] };
  const store = new Map(Object.entries(sessions).map(([id, s]) => [id, { id, ...s }]));

  const execFile = (file, args, options, callback) => {
    calls.execs.push({ file, args, options });
    if (fail.exec) {
      callback(new Error("hook exploded"), "", "");
      return { stdin: { end: () => {} } };
    }
    const directory = args[args.indexOf("--cwd") + 1];
    callback(null, notebooks.includes(directory) ? NOTEBOOK_TEXT + "\n" : "", "");
    return { stdin: { end: (text) => calls.captureStdins.push(text) } };
  };

  const ctx = {
    session: {
      async get(request) {
        requireSessionRequest("session.get", request);
        calls.gets.push(request);
        if (fail.get) throw new Error("get rejected");
        if (getEmpty) return undefined;
        return store.get(request.sessionID);
      },
      async update(request) {
        requireSessionRequest("session.update", request);
        if (request.permissions !== undefined && !Array.isArray(request.permissions)) {
          throw new TypeError("session.update permissions must be a list");
        }
        calls.updates.push(request);
        if (fail.update) throw new Error("update rejected");
        store.get(request.sessionID).permissions = request.permissions;
      },
      async hook(name, fn) {
        hooks[name] = fn;
      },
    },
    tool: {
      async hook(name, fn) {
        hooks[`tool:${name}`] = fn;
      },
    },
    event: {
      subscribe() {
        if (fail.subscribe) throw new Error("subscribe threw");
        return (async function* () {
          for (const event of events) yield event;
        })();
      },
    },
  };

  const log = (...args) => calls.logs.push(args.join(" "));
  return { ctx, hooks, calls, store, execFile, log };
}

async function startPlugin(host, deps = {}) {
  const plugin = createPlugin({ execFile: host.execFile, log: host.log, ...deps });
  await plugin.setup(host.ctx);
  await settle();
  return plugin;
}

function sessionCreated(sessionID, extra = {}) {
  return { type: "session.created", data: { sessionID, ...extra } };
}

function contextOf(host, sessionID) {
  const system = [];
  return host.hooks.context({ sessionID, system }).then(() => system);
}

test("prompt fallback reads location.directory and applies the rules to a root session", async () => {
  const host = fakeHost({
    sessions: { ses_root: { location: { directory: "/nb" }, permissions: [] } },
    notebooks: ["/nb"],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_root" });
  await settle();

  assert.deepEqual(host.calls.gets, [{ sessionID: "ses_root" }, { sessionID: "ses_root" }]);
  assert.deepEqual(host.calls.execs[0].args.slice(1), ["--cwd", "/nb", "--session", "ses_root"]);
  assert.equal(host.calls.updates.length, 1);
  assert.deepEqual(host.calls.updates[0].permissions, rulesToAdd([], TEMPLATE_RULES));
  assert.equal(host.calls.updates[0].permissions.length, TEMPLATE_RULES.length);
});

test("session.get takes { sessionID } and session.update takes { sessionID, permissions }, on both paths", async () => {
  const host = fakeHost({
    sessions: { ses_s: { location: { directory: "/nb" } } },
    notebooks: ["/nb"],
    events: [sessionCreated("ses_s", { location: { directory: "/nb" } })],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_s" });
  await settle();

  // Event path: the record is read with get; the prompt path reads it again through applyPermissions only.
  assert.ok(host.calls.gets.length >= 1);
  for (const request of host.calls.gets) assert.deepEqual(Object.keys(request), ["sessionID"]);
  assert.equal(host.calls.updates.length, 1);
  assert.deepEqual(Object.keys(host.calls.updates[0]).sort(), ["permissions", "sessionID"]);
  assert.equal(host.calls.updates[0].sessionID, "ses_s");
  assert.ok(Array.isArray(host.calls.updates[0].permissions));
});

test("a get response without permissions is read as no rules, and the update holds exactly the RAGNART rules", async () => {
  const host = fakeHost({
    sessions: { ses_n: { location: { directory: "/nb" } } },
    notebooks: ["/nb"],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_n" });
  await settle();

  assert.equal(host.calls.updates.length, 1);
  assert.deepEqual(host.calls.updates[0].permissions, rulesToAdd([], TEMPLATE_RULES));
});

test("the rules a session already has come from its get response and are kept ahead of the RAGNART rules", async () => {
  const existing = [{ action: "shell", resource: "git *", effect: "allow" }];
  const host = fakeHost({
    sessions: { ses_k: { location: { directory: "/nb" }, permissions: existing } },
    notebooks: ["/nb"],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_k" });
  await settle();

  assert.equal(host.calls.updates.length, 1);
  assert.deepEqual(host.calls.updates[0].permissions, [...existing, ...rulesToAdd(existing, TEMPLATE_RULES)]);
});

test("a session whose record cannot be read gets no permission update, and the skip is logged", async () => {
  const odd = fakeHost({
    sessions: { ses_o: { location: { directory: "/nb" }, permissions: "allow" } },
    notebooks: ["/nb"],
  });
  await startPlugin(odd);
  await odd.hooks.prompt({ sessionID: "ses_o" });
  await settle();
  assert.equal(odd.calls.updates.length, 0);
  assert.ok(odd.calls.logs.some((line) => line.includes("permissions unreadable; not applied")));

  const empty = fakeHost({
    notebooks: ["/nb"],
    events: [sessionCreated("ses_e", { location: { directory: "/nb" } })],
    getEmpty: true,
  });
  await startPlugin(empty);
  await empty.hooks.prompt({ sessionID: "ses_e" });
  await settle();
  assert.equal(empty.calls.updates.length, 0);
  assert.ok(empty.calls.logs.some((line) => line.includes("permissions unreadable; not applied")));
});

test("a child session gets context but no permission update, on the event path", async () => {
  const host = fakeHost({
    sessions: { ses_child: { parentID: "ses_parent", location: { directory: "/nb" } } },
    notebooks: ["/nb"],
    events: [sessionCreated("ses_child", { parentID: "ses_parent", location: { directory: "/nb" } })],
  });
  await startPlugin(host);

  assert.equal(host.calls.execs.length, 1);
  assert.equal(host.calls.updates.length, 0);
  assert.deepEqual(await contextOf(host, "ses_child"), [{ type: "text", text: NOTEBOOK_TEXT }]);
});

test("a child session gets context but no permission update, on the prompt path", async () => {
  const host = fakeHost({
    sessions: { ses_child: { parentID: "ses_parent", location: { directory: "/nb" }, permissions: [] } },
    notebooks: ["/nb"],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_child" });
  await settle();

  assert.equal(host.calls.updates.length, 0);
  assert.deepEqual(await contextOf(host, "ses_child"), [{ type: "text", text: NOTEBOOK_TEXT }]);
});

test("a root session created on the event path gets its permissions once, and the existing ones are kept", async () => {
  const existing = [{ action: "shell", resource: "git *", effect: "allow" }];
  const host = fakeHost({
    sessions: { ses_r: { location: { directory: "/nb" }, permissions: existing } },
    notebooks: ["/nb"],
    events: [sessionCreated("ses_r", { location: { directory: "/nb" } })],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_r" });
  await host.hooks.prompt({ sessionID: "ses_r" });
  await settle();

  assert.equal(host.calls.updates.length, 1);
  const permissions = host.calls.updates[0].permissions;
  assert.deepEqual(permissions.slice(0, 1), existing);
  assert.deepEqual(permissions.slice(1), rulesToAdd(existing, TEMPLATE_RULES));
  const ragnartAllow = permissions.filter((r) => r.resource === "ragnart *" && r.effect === "allow");
  assert.equal(ragnartAllow.length, 1);
});

test("a session whose hook prints nothing (not a notebook) gets no context and no permissions", async () => {
  const host = fakeHost({
    sessions: { ses_plain: { location: { directory: "/elsewhere" }, permissions: [] } },
    notebooks: [],
    events: [sessionCreated("ses_plain", { location: { directory: "/elsewhere" } })],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_plain" });
  await settle();

  assert.equal(host.calls.execs.length, 1);
  assert.equal(host.calls.updates.length, 0);
  assert.deepEqual(await contextOf(host, "ses_plain"), []);
});

test("no handler throws when the ctx methods reject or throw", async () => {
  const sessions = { ses_x: { location: { directory: "/nb" }, permissions: [] } };

  const getFails = fakeHost({ sessions, notebooks: ["/nb"], fail: { get: true } });
  await startPlugin(getFails);
  await assert.doesNotReject(getFails.hooks.prompt({ sessionID: "ses_x" }));
  await assert.doesNotReject(contextOf(getFails, "ses_x"));
  assert.ok(getFails.calls.logs.some((line) => line.includes("prompt check failed")));

  const updateFails = fakeHost({ sessions: { ses_x: { location: { directory: "/nb" } } }, notebooks: ["/nb"], fail: { update: true } });
  await startPlugin(updateFails);
  await assert.doesNotReject(updateFails.hooks.prompt({ sessionID: "ses_x" }));
  await settle();
  assert.ok(updateFails.calls.logs.some((line) => line.includes("session permissions not applied")));

  const execFails = fakeHost({ sessions, notebooks: ["/nb"], fail: { exec: true } });
  await startPlugin(execFails);
  await assert.doesNotReject(execFails.hooks.prompt({ sessionID: "ses_x" }));
  assert.equal(execFails.calls.updates.length, 0);

  const subscribeFails = fakeHost({ sessions, notebooks: ["/nb"], fail: { subscribe: true } });
  await assert.doesNotReject(startPlugin(subscribeFails));
  await assert.doesNotReject(subscribeFails.hooks.prompt({ sessionID: "ses_x" }));

  const unknown = fakeHost({});
  await startPlugin(unknown);
  await assert.doesNotReject(unknown.hooks.prompt({ sessionID: "ses_missing" }));
  await assert.doesNotReject(unknown.hooks.prompt({}));
  await assert.doesNotReject(contextOf(unknown, "ses_missing"));
});

// ---- the log -------------------------------------------------------------------------------------------------------

test("a root notebook flow logs each decision point, and the context push once", async () => {
  const host = fakeHost({
    sessions: { ses_l: { location: { directory: "/nb" }, permissions: [] } },
    notebooks: ["/nb"],
    events: [sessionCreated("ses_l", { location: { directory: "/nb" } })],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_l" });
  await settle();
  await contextOf(host, "ses_l");
  await contextOf(host, "ses_l");

  const added = rulesToAdd([], TEMPLATE_RULES).length;
  const expected = [
    `ragnart: info: setup done: rules=${TEMPLATE_RULES.length}`,
    "ragnart: info: event received: type=session.created sessionID=ses_l",
    "ragnart: info: ensure start: sessionID=ses_l directory=/nb parentID=root",
    "ragnart: info: hook stdout non-empty (notebook context): sessionID=ses_l",
    "ragnart: info: permissionsOf result: count=0 sessionID=ses_l",
    `ragnart: info: update called: added=${added} total=${added} sessionID=ses_l`,
    "ragnart: info: update resolved sessionID=ses_l",
    "ragnart: info: prompt hook: sessionID=ses_l cached=yes fallback get=no",
    "ragnart: info: context pushed: sessionID=ses_l",
  ];
  for (const line of expected) {
    assert.ok(host.calls.logs.includes(line), `missing log line: ${line}\n${host.calls.logs.join("\n")}`);
  }
  assert.equal(host.calls.logs.filter((line) => line.includes("context pushed")).length, 1);
});

test("only session.created is logged as an event; other bus events are not", async () => {
  const host = fakeHost({
    sessions: {},
    notebooks: [],
    events: [
      { type: "session.updated", data: { sessionID: "ses_u" } },
      { type: "message.updated", data: { sessionID: "ses_u" } },
    ],
  });
  await startPlugin(host);
  assert.equal(host.calls.logs.filter((line) => line.includes("event received")).length, 0);
  assert.ok(!host.calls.logs.some((line) => line.includes("ses_u")));
});

test("a folder that is not a notebook logs an empty hook stdout and no update", async () => {
  const host = fakeHost({
    sessions: { ses_p: { location: { directory: "/elsewhere" }, permissions: [] } },
    notebooks: [],
    events: [sessionCreated("ses_p", { location: { directory: "/elsewhere" } })],
  });
  await startPlugin(host);
  await host.hooks.prompt({ sessionID: "ses_p" });
  await settle();

  assert.ok(host.calls.logs.includes("ragnart: info: hook stdout empty (not a notebook): sessionID=ses_p"));
  assert.equal(host.calls.logs.filter((line) => line.includes("update called")).length, 0);
});

test("the default logger writes timestamped lines under XDG_STATE_HOME and sends them to console.error", async (t) => {
  const stateHome = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-state-"));
  const savedStateHome = process.env.XDG_STATE_HOME;
  process.env.XDG_STATE_HOME = stateHome;
  const errors = [];
  t.mock.method(console, "error", (...args) => errors.push(args.join(" ")));
  try {
    const host = fakeHost({
      sessions: { ses_d: { location: { directory: "/nb" }, permissions: [] } },
      notebooks: ["/nb"],
      events: [sessionCreated("ses_d", { location: { directory: "/nb" } })],
    });
    const plugin = createPlugin({ execFile: host.execFile });
    await plugin.setup(host.ctx);
    await settle();
    await host.hooks.prompt({ sessionID: "ses_d" });
    await settle();

    const file = path.join(stateHome, "ragnart", "opencode-plugin.log");
    assert.equal(logFilePath(), file);
    const text = fs.readFileSync(file, "utf8");
    assert.match(text, /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z ragnart: info: setup done: rules=\d+$/m);
    assert.match(text, /ragnart: info: update resolved sessionID=ses_d$/m);
    assert.ok(errors.some((line) => line.endsWith("ragnart: info: update resolved sessionID=ses_d")));
  } finally {
    if (savedStateHome === undefined) delete process.env.XDG_STATE_HOME;
    else process.env.XDG_STATE_HOME = savedStateHome;
    fs.rmSync(stateHome, { recursive: true, force: true });
  }
});

test("logFilePath falls back to HOME/.local/state when XDG_STATE_HOME is unset", () => {
  assert.equal(logFilePath({ HOME: "/home/x" }), "/home/x/.local/state/ragnart/opencode-plugin.log");
  assert.equal(logFilePath({ XDG_STATE_HOME: "/st", HOME: "/home/x" }), "/st/ragnart/opencode-plugin.log");
});

test("appendBounded keeps a small file whole and cuts a large one to its last 128 KB at a line break", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-log-"));
  try {
    const file = path.join(dir, "nested", "opencode-plugin.log");
    appendBounded(file, "a\n");
    appendBounded(file, "b\n");
    assert.equal(fs.readFileSync(file, "utf8"), "a\nb\n");

    const line = `${"x".repeat(99)}\n`;
    fs.writeFileSync(file, line.repeat(Math.ceil((LOG_MAX_BYTES + 1000) / line.length)));
    appendBounded(file, "last line\n");
    const size = fs.statSync(file).size;
    assert.ok(size <= LOG_KEEP_BYTES, `size ${size}`);
    assert.ok(size > LOG_KEEP_BYTES - 200, `size ${size}`);
    const lines = fs.readFileSync(file, "utf8").split("\n");
    assert.equal(lines[lines.length - 1], "");
    assert.equal(lines[lines.length - 2], "last line");
    for (const kept of lines.slice(0, -2)) assert.match(kept, /^x{99}$/);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("appendBounded never throws, even when its folder cannot be created", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-log-"));
  try {
    const blocker = path.join(dir, "file");
    fs.writeFileSync(blocker, "not a folder");
    assert.doesNotThrow(() => appendBounded(path.join(blocker, "opencode-plugin.log"), "y\n"));
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

// ---- session.moved ---------------------------------------------------------------------------------------------------

function sessionMoved(sessionID, directory) {
  return { type: "session.moved", data: { sessionID, location: { directory } } };
}

test("session.moved re-runs the entry hook for the new directory and applies the rules to a root session", async () => {
  const host = fakeHost({
    sessions: { ses_m: { location: { directory: "/elsewhere" }, permissions: [] } },
    notebooks: ["/nb2"],
    events: [sessionCreated("ses_m", { location: { directory: "/elsewhere" } }), sessionMoved("ses_m", "/nb2")],
  });
  await startPlugin(host);

  assert.ok(host.calls.execs.some((e) => e.args[e.args.indexOf("--cwd") + 1] === "/nb2"));
  assert.equal(host.calls.updates.length, 1);
  assert.deepEqual(host.calls.updates[0].permissions, rulesToAdd([], TEMPLATE_RULES));
  assert.deepEqual(await contextOf(host, "ses_m"), [{ type: "text", text: NOTEBOOK_TEXT }]);
});

test("a second session.moved to the same notebook applies no further permission update", async () => {
  const host = fakeHost({
    sessions: { ses_m2: { location: { directory: "/elsewhere" }, permissions: [] } },
    notebooks: ["/nb2"],
    events: [
      sessionCreated("ses_m2", { location: { directory: "/elsewhere" } }),
      sessionMoved("ses_m2", "/nb2"),
      sessionMoved("ses_m2", "/nb2"),
    ],
  });
  await startPlugin(host);

  assert.equal(host.calls.updates.length, 1);
  assert.ok(host.calls.logs.includes("ragnart: info: update skipped: every RAGNART rule is present sessionID=ses_m2"));
});

test("a moved child session never gets root permissions, even when this instance never saw its parent", async () => {
  const host = fakeHost({
    sessions: { ses_k: { parentID: "ses_parent", location: { directory: "/elsewhere" }, permissions: [] } },
    notebooks: ["/nb"],
    events: [sessionMoved("ses_k", "/nb")],
  });
  await startPlugin(host);

  assert.ok(host.calls.execs.some((e) => e.args[e.args.indexOf("--cwd") + 1] === "/nb"));
  assert.equal(host.calls.updates.length, 0);
  assert.deepEqual(await contextOf(host, "ses_k"), [{ type: "text", text: NOTEBOOK_TEXT }]);
});

test("a moved session whose parent cannot be read gets no permission update, and the skip is logged", async () => {
  const host = fakeHost({
    sessions: { ses_u: { location: { directory: "/elsewhere" }, permissions: [] } },
    notebooks: ["/nb"],
    events: [sessionMoved("ses_u", "/nb")],
    fail: { get: true },
  });
  await startPlugin(host);

  assert.equal(host.calls.updates.length, 0);
  assert.ok(host.calls.logs.some((line) => line.includes("session parent not read after move")));
  assert.ok(host.calls.logs.some((line) => line.includes("session parent unknown; permissions not applied")));
});

// ---- the capture hook ------------------------------------------------------------------------------------------------

const CAPTURE_HOOK_FILE = path.join("hooks", "capture-hook.sh");

function captureEvent(extra = {}) {
  return { tool: "webfetch", status: "completed", sessionID: "ses_c", id: "call_1", input: { url: "https://example.org" }, ...extra };
}

function captureExecs(host) {
  return host.calls.execs.filter((e) => e.args.length === 1 && e.args[0].endsWith(CAPTURE_HOOK_FILE));
}

test("a completed webfetch call runs the capture hook once, with the session's directory and the URL on stdin", async () => {
  const dedupe = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-dedupe-"));
  try {
    const host = fakeHost({
      sessions: { ses_c: { location: { directory: "/nb" }, permissions: [] } },
      notebooks: ["/nb"],
    });
    await startPlugin(host, { captureDedupeDir: dedupe });
    await host.hooks["tool:execute.after"](captureEvent());

    assert.equal(captureExecs(host).length, 1);
    assert.equal(host.calls.execs.length, 1);
    assert.equal(captureExecs(host)[0].options.cwd, "/nb");
    assert.deepEqual(JSON.parse(host.calls.captureStdins[0]), {
      tool_name: "WebFetch",
      tool_input: { url: "https://example.org" },
      cwd: "/nb",
    });
  } finally {
    fs.rmSync(dedupe, { recursive: true, force: true });
  }
});

test("a webfetch call that is not completed, or not webfetch, runs nothing", async () => {
  const dedupe = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-dedupe-"));
  try {
    const host = fakeHost({ sessions: { ses_c: { location: { directory: "/nb" }, permissions: [] } }, notebooks: ["/nb"] });
    await startPlugin(host, { captureDedupeDir: dedupe });
    await host.hooks["tool:execute.after"](captureEvent({ status: "running" }));
    await host.hooks["tool:execute.after"](captureEvent({ tool: "shell", id: "call_2" }));
    assert.equal(captureExecs(host).length, 0);
    assert.equal(host.calls.captureStdins.length, 0);
  } finally {
    fs.rmSync(dedupe, { recursive: true, force: true });
  }
});

test("the same tool-call id is captured once even when the handler runs twice", async () => {
  const dedupe = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-dedupe-"));
  try {
    const host = fakeHost({ sessions: { ses_c: { location: { directory: "/nb" }, permissions: [] } }, notebooks: ["/nb"] });
    await startPlugin(host, { captureDedupeDir: dedupe });
    await host.hooks["tool:execute.after"](captureEvent());
    await host.hooks["tool:execute.after"](captureEvent());
    assert.equal(captureExecs(host).length, 1);
    assert.equal(host.calls.captureStdins.length, 1);
  } finally {
    fs.rmSync(dedupe, { recursive: true, force: true });
  }
});

test("a code-mode webfetch call is captured the same way", async () => {
  const dedupe = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-dedupe-"));
  try {
    const host = fakeHost({ sessions: { ses_c: { location: { directory: "/nb" }, permissions: [] } }, notebooks: ["/nb"] });
    await startPlugin(host, { captureDedupeDir: dedupe });
    await host.hooks["tool:execute.after"](captureEvent({ codemode: true, id: "call_cm" }));
    assert.equal(captureExecs(host).length, 1);
  } finally {
    fs.rmSync(dedupe, { recursive: true, force: true });
  }
});

test("claimCapture returns true once and false on a repeat for the same key, under a temp dir", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-claim-"));
  try {
    assert.equal(claimCapture("ses_a_call_1", dir), true);
    assert.equal(claimCapture("ses_a_call_1", dir), false);
    assert.equal(claimCapture("ses_a_call_2", dir), true);
    assert.ok(fs.existsSync(path.join(dir, "ses_a_call_1")));
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});

test("pruneCaptureMarkers removes a marker older than its TTL and keeps a fresh one", () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-prune-"));
  try {
    const stale = path.join(dir, "stale");
    const fresh = path.join(dir, "fresh");
    fs.writeFileSync(stale, "");
    fs.writeFileSync(fresh, "");
    const old = (Date.now() - CAPTURE_DEDUPE_TTL_MS - 1000) / 1000;
    fs.utimesSync(stale, old, old);
    pruneCaptureMarkers(dir);
    assert.equal(fs.existsSync(stale), false);
    assert.equal(fs.existsSync(fresh), true);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
