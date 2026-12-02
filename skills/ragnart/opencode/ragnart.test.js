// Tests for the pure helpers of ragnart.js. Run with: node --test skills/ragnart/opencode/ragnart.test.js
// (tests/test_opencode_templates.py runs this file when node is available.)

import { test } from "node:test";
import assert from "node:assert/strict";
import { parseContext, rulesToAdd, sessionStartArgs } from "./ragnart.js";

const ALLOW_RAGNART = { action: "shell", resource: "ragnart *", effect: "allow" };
const ASK_RM = { action: "shell", resource: "rm *", effect: "ask" };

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
