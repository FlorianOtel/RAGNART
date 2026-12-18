// Live tests for the RAGNART OpenCode plugin (ragnart.js) against a real OpenCode server. Opt-in: every test is
// skipped unless RAGNART_OC_LIVE=1. Run by hand against the reference server:
//   RAGNART_OC_LIVE=1 node --test skills/ragnart/opencode/ragnart.live.test.js
//
// Server address: RAGNART_OC_URL and RAGNART_OC_PASSWORD when both are set. Otherwise the service registration file:
// RAGNART_OC_SERVICE_FILE when set, else $XDG_STATE_HOME/opencode/service.json (or
// ~/.local/state/opencode/service.json when XDG_STATE_HOME is unset). That file is JSON with the keys `url` (for
// example http://127.0.0.1:<port>) and `password`; requests use basic auth with the user `opencode`.
//
// The plugin's log and its capture markers are read from this test process's XDG_STATE_HOME, so run the test with the
// same XDG_STATE_HOME as the server; otherwise the log and marker assertions cannot see the plugin's files.
//
// Routes and shapes (verified live on OpenCode 2.6.4): POST /api/session with {title, location: {directory}} returns
// {data: {id}}; POST /api/session/<id>/prompt with {text} sends a prompt; GET /api/session/<id> returns {data: record};
// GET /api/session/<id>/message?limit=1 returns the newest message first, and a turn is finished when that message's
// type is "idle". If a later build changes one of these shapes, correct it here and record the fix in
// docs/v1--Implementation-log.md under O2.
//
// Scratch folders live under one fresh os.tmpdir() directory, removed when the file's tests finish. The sessions they
// host stay on the server: OpenCode has no route used here to delete them.

import { after, test } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { captureDedupeDir, logFilePath } from "./ragnart.js";

const LIVE = process.env.RAGNART_OC_LIVE === "1";
const SKIP = { skip: !LIVE, timeout: 300_000 };
const POLL_MS = 500;
const SHORT_WAIT_MS = 30_000;
const TURN_WAIT_MS = 240_000;

const scratchRoot = LIVE ? fs.mkdtempSync(path.join(os.tmpdir(), "ragnart-live-")) : null;
after(() => {
  if (scratchRoot) fs.rmSync(scratchRoot, { recursive: true, force: true });
});

// ---- the server ----------------------------------------------------------------------------------------------------

function serviceFilePath(env = process.env) {
  if (env.RAGNART_OC_SERVICE_FILE) return env.RAGNART_OC_SERVICE_FILE;
  const stateHome = env.XDG_STATE_HOME || path.join(env.HOME || os.homedir(), ".local", "state");
  return path.join(stateHome, "opencode", "service.json");
}

function serverConfig(env = process.env) {
  if (env.RAGNART_OC_URL && env.RAGNART_OC_PASSWORD) {
    return { url: env.RAGNART_OC_URL, password: env.RAGNART_OC_PASSWORD };
  }
  const file = serviceFilePath(env);
  let record;
  try {
    record = JSON.parse(fs.readFileSync(file, "utf8"));
  } catch (err) {
    throw new Error(`no OpenCode server config: ${file} is unreadable (${err.message})`);
  }
  if (typeof record.url !== "string" || record.url === "" || typeof record.password !== "string" || record.password === "") {
    throw new Error(`${file} must hold string keys "url" and "password"`);
  }
  return { url: record.url, password: record.password };
}

let configCache = null;

async function api(method, route, body) {
  configCache ??= serverConfig();
  const { url, password } = configCache;
  const headers = { authorization: `Basic ${Buffer.from(`opencode:${password}`).toString("base64")}` };
  if (body !== undefined) headers["content-type"] = "application/json";
  const res = await fetch(new URL(route, url), {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`${method} ${route} -> ${res.status}: ${text.slice(0, 200)}`);
  return text ? JSON.parse(text) : {};
}

async function createSession(title, directory) {
  const created = await api("POST", "/api/session", { title, location: { directory } });
  return created.data.id;
}

async function sendPrompt(sessionID, text) {
  await api("POST", `/api/session/${sessionID}/prompt`, { text });
}

async function sessionRecord(sessionID) {
  return (await api("GET", `/api/session/${sessionID}`)).data;
}

// ---- waiting -------------------------------------------------------------------------------------------------------

async function waitFor(label, check, ms = SHORT_WAIT_MS) {
  const deadline = Date.now() + ms;
  for (;;) {
    const value = await check();
    if (value) return value;
    if (Date.now() > deadline) throw new Error(`timed out waiting for ${label}`);
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
}

// A turn is finished when the newest message of the session is of type "idle".
function waitIdle(sessionID) {
  return waitFor(
    `session ${sessionID} to finish its turn`,
    async () => {
      const page = await api("GET", `/api/session/${sessionID}/message?limit=1`);
      return page.data?.[0]?.type === "idle";
    },
    TURN_WAIT_MS,
  );
}

function logText() {
  try {
    return fs.readFileSync(logFilePath(), "utf8");
  } catch {
    return "";
  }
}

function listDir(dir) {
  try {
    return fs.readdirSync(dir);
  } catch {
    return [];
  }
}

// ---- scratch folders -----------------------------------------------------------------------------------------------

function makeFolder(name) {
  return fs.realpathSync(fs.mkdtempSync(path.join(scratchRoot, `${name}-`)));
}

// A notebook is a folder with .ragnart/project.toml at it: session-start.sh finds it by that file alone and reads the
// name from it; no network call is made.
function makeNotebook(name) {
  const dir = makeFolder(name);
  fs.mkdirSync(path.join(dir, ".ragnart"));
  fs.writeFileSync(path.join(dir, ".ragnart", "project.toml"), `name = "${name}"\n`);
  return dir;
}

// ---- the tests -----------------------------------------------------------------------------------------------------

test("a real session.created in a scratch notebook gets the plugin's context", SKIP, async () => {
  const notebook = makeNotebook("live-created");
  const id = await createSession("ragnart live: created", notebook);

  await waitFor(`the notebook context line for ${id}`, () =>
    logText().includes(`hook stdout non-empty (notebook context): sessionID=${id}`),
  );
  await waitFor(`permissions on ${id}`, async () => {
    const record = await sessionRecord(id);
    return Array.isArray(record.permissions) && record.permissions.length > 0;
  });
});

test("a real session.moved into a scratch notebook re-runs the entry hook and applies permissions", SKIP, async () => {
  const plain = makeFolder("live-plain");
  const notebook = makeNotebook("live-moved");
  const id = await createSession("ragnart live: moved", plain);

  await sendPrompt(
    id,
    `Call opencode.session.move inside the execute tool, with the directory ${notebook}. Then reply done.`,
  );
  await waitIdle(id);

  await waitFor(`the moved line for ${id}`, () =>
    logText().includes(`moved: sessionID=${id} directory=${notebook}`),
  );
  const record = await sessionRecord(id);
  assert.equal(record.location?.directory, notebook);
  await waitFor(`permissions on ${id} after the move`, async () => {
    const latest = await sessionRecord(id);
    return Array.isArray(latest.permissions) && latest.permissions.length > 0;
  });
});

test("a real webfetch call reaches the plugin's capture wiring", SKIP, async () => {
  const notebook = makeNotebook("live-webfetch");
  const id = await createSession("ragnart live: webfetch", notebook);
  const dedupe = captureDedupeDir();
  const before = new Set(listDir(dedupe));

  await sendPrompt(id, "Use your web fetch tool to fetch https://example.com, then reply done.");
  await waitIdle(id);

  // A marker is named <sessionID>_<callID>, so a new one for this session shows the wiring claimed the call. This
  // does not assert that `ragnart capture` itself ran or that anything landed in inbox/: the server's PATH is outside
  // this test, and ragnart may not be installed there.
  await waitFor(`a new capture marker for ${id} in ${dedupe}`, () =>
    listDir(dedupe).some((name) => !before.has(name) && name.startsWith(`${id}_`)),
  );
});
