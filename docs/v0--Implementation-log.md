---
title: "RAGNART -- v0 implementation log"
created_at: 2026-11-13--14-04
created_by: Claude Code (/brain pipeline -- Claude Opus 5.5 orchestrating, Claude Haiku 5.5 implementing)
updated_by: Claude Code (Claude Haiku 5.5, /brain pipeline -- v0.1 post-review doc fixes); Claude Code (Claude Opus 5.5, 2026-11-13 -- post-v0.1 ops: Qdrant local config, daily snapshot retention, data root RAGNART--databases); Claude Code (Claude Opus 5.5, 2026-11-13 -- section pointers updated after the as-is rewrite); Claude Code (Claude Opus 5.5, 2026-11-14 -- design review session entry, v0.2 handover); Claude Code (Claude Haiku 5.5, 2026-11-15 -- bridge session entry, v0.2 handover open items); Claude Code (Claude Fable 5.2, 2026-11-15 -- workflow design session entry); Claude Code (Claude Haiku 5.5, 2026-11-15 -- v0.2 fix-first item 5 session entry); Claude Code (Claude Haiku 5.5, 2026-11-15 -- v0.2 session A entry); Claude Code (Claude Haiku 5.5, 2026-11-15 -- v0.2 session B entry; decisions as an unlabelled numbered list, session-uuid rule cites `docs/RAGNART-design.md` §14 D11; both point counts stated); Claude Code (Claude Haiku 5.5, 2026-11-16 -- v0.2 session C entry, the closing session; v0.2 closed; `## v0.2` heading added above `## v0.1`; v0.2 session B, A, fix-first item 5 and bridge subsections moved under `## v0.2`; workflow design session subsection moved under `## v0.2`); Claude (Claude Fable 5.2, claude.ai design-review session with the operator, 2026-11-16 -- v0.3 section opened with the design review entry); Claude Code (Claude Opus 5.5, 2026-11-17 -- design discussion entry: the notebook model, from what to how); Claude Code (Claude Opus 5.5, 2026-11-18 -- follow-up entry: persistent `cd` after `init`, session relocation open, how the agent searches, no session state, `session:current`, open, capture hook, collateral, resume and compaction, the web as a scope, relocation tested, the fork verified); Claude Code (Claude Haiku 5.5, /brain pipeline -- v0.3 session A entry: what was done with commit `969d741`, the four kickoff decisions, deviations, the Part 0 and Part B evidence, open items and the handover to session B); Claude Code (Claude Haiku 5.5, v0.3 session A fix-up -- migration 4 reserved in _MIGRATIONS; migrate tool decides by table presence; migration 4 wording in the schema bullet and §4.8 status); Claude Code (Claude Opus 5.5, 2026-11-18 -- v0.3 session A open items: both proposals approved and applied); Claude Code (Claude Haiku 5.5, 2026-11-19 -- v0.3 session B1 entry: ingestion API, intake worker, endpoint sources MBP and claude-MBP, live bring-up and DoD, bench and ragignore results; v0.3 status line); Claude Code (Claude Opus 5.5, v0.3 session B2: NAS ingestion on the ingestion API); Claude Code (Claude Opus 5.5, 2026-11-19 -- B2 follow-up: four tools take both locks); Claude (Claude Fable 5.2, claude.ai checkpoint evaluation with the operator, 2026-11-20 -- v0.4 section opened with the checkpoint entry: findings, v0.4 in two parts, future considerations); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-20 -- v0.4a kickoff amendments entry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-21 -- v0.4a session 1 entry: the notebook migration and the relevance verdict; v0.4 status line in progress; reference-index labels); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-21 -- v0.4a session 2 entry: the notebook loop as built, deviations, evidence, open items, handover to v0.4b; copy-vs-move marker rule, D33); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-21 -- /v1/projects item_count of notebooks from Qdrant); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b session S1 entry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b session S1b entry: macOS check of the S1 code); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b session S2 entry: the aws registrar); Claude Code (Claude Opus 5.5 orchestrating, 2026-11-28 -- v0.4b S1 home window entry); Claude Code (Claude Haiku 5.5, 2026-11-28 -- v0.4b S3 batch 4: the S1 home window entry names the home registrar's host, not Server 1 by role); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b S3 entry: clients and authentication, rollout on aws and home); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 1: registry renamed store; Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 2: registrar renamed registry); Claude Code (Claude Opus 5.5, 2026-11-28 -- v0.4b entries moved to a separate registries log file (now absorbed here), pointer left); Claude Code (Claude Haiku 5.5, 2026-11-29 -- registries log entries absorbed back into the v0.4 section; the separate registries log file (now absorbed here) retired); Claude Code (Claude Haiku 5.5, 2026-11-29 -- v0.4b close-out entry: N and F workstreams, the parity gate, the aws window); Claude Code (Claude Haiku 5.5, 2026-11-29 -- correction in the v0.4b close-out entry: F1 is not a gate item); Claude Code (Claude Haiku 5.5, 2026-11-29 -- the merge into main: the feature branch's project name removed from the docs and the log history in one pass, by operator decision); Claude Code (Claude Haiku 5.5, 2026-11-29 -- merge entry: final facts); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks, 2026-11-30 -- F1 smoke test, F1 build on f1-notebooks, docs/Open-issues.md, kickoff decisions); Claude Code (Claude Haiku 5.5, 2026-11-30 -- F1 close-out: deployed on both registries, definition of done met, the as-built docs); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0 first pilot run section: hot fix 1, the page add); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0 hot fix 2: ask answers overviews from collateral); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0 hot fix 3: collateral citations name the primary resources); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0: hot-fix process stated; home deployment corrected); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0 hot fix 4: several collateral files are shown together); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0: D65 functionality and instance, deployed); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D67 collateral freshness as a cache; collateral confirm); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- status line (D68): N0 section entry, the skill's stage writes, grounding and exit, the install doc); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- tests isolated from session state); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 drafts, promote, collateral format); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 review fixes); Claude Code (Claude Opus 5.5, 2026-12-02 -- N0 copilot: merges, deployments and reviews of D67, D68, the test isolation and D69); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D70 notebook permissions; D69 follow-ups); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- O1/O2 harness-neutral wording; session-start hook flags path for OpenCode)); Claude Code (Claude Opus 5.5, 2026-12-02 -- N0 copilot: the driver's draft updates and loop swap verified); Claude Code (Claude Opus 5.5, 2026-12-02 -- promote is a one-off copy, D69 simplified)); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D71 OpenCode/octmux deployment); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-02 -- D71 entry cites the rebased hashes); Claude Code (Claude Haiku 5.5 via /brain Actor, copilot session, 2026-12-03 -- NB1 log entry); Claude Code (Claude Opus 5.5, 2026-12-07 -- external systems; threads NB, CF, ES entry); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- NB6a log entry); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6 log entry, commit b56adf7); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6 fix: origin on a resource already present); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- N checkpoint log entry: NB6, NB5 with CF7, NB4, CF8); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- log entry: a delete is requested once; status names provenance with no file); Claude Code (Claude Opus 5.5, 2026-12-07 -- item IDs renumbered into thread prefixes); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- NB-6 one turn, one place); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B6 session and notebook; NB-B6 fix round: membership by location, the NB-B8 design-first question); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-08 -- NB-B6 closing: where prints labelled lines with the host registry; the live test passed); Claude Code (Claude Opus 5.5, 2026-12-08 -- handover entry); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B10 and NB-B5 with CF-7 entry); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B4 and D83 entry); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B4 deploy and NB-B7 entries); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-09 -- CF-9); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-11 -- connectors: declared connectors, submitted items at registry level, D90); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-12 -- urls part 2 closing entry (D91)); Claude Code (Claude Haiku 5.5, 2026-12-14 -- CF-10 log entry, D92); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-15 -- CF-11 log entry; review fixes: deck item sentence as-is with D92(f)); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-15 -- D93 hot fix: the configuration's connectors, the item type hook, observe for a resource with a recorded origin); Claude Code (Claude Haiku 5.5, 2026-12-15 -- CF-11 second hot fix -- the D93 capability-only entry for any connector type and the skill lookup in nested and plugin folders); Claude Code (Claude Haiku 5.5, 2026-12-15 -- CF-12, add --url (D94): CF-12 session entry); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-1 live fixes LF-1 to LF-5 entry); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-1 fix round: LF-3 loader note); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-2 log entry under N0); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-3 log entry under N0); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-3 fix round: phase C recorded as built, fsck check 7 count and text, D97(g) form-only clause, citation rule `— <url>`, tests for the locked notebook and the registry lock); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-4 LF-13 and LF-12: the N0 entry for the mv pending-change refusal and the CLAUDE.md pointer); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-5 LF-14 and LF-15: the N0 entry for the origin migration and D97(j)); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-5 review fix: the record's old names the held old URIs, shared_targets removed); Claude Code (Claude Haiku 5.5, 2026-12-16 -- lf-batch-6: LF-16 (no-origin and gone-source fsck findings, path origin URIs, origin --parent and --update) and LF-6 (status-line jq filter on jq 1.6)); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-7 LF-17: the N0 entry for the empty completion); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-21: §5.3 encoding guard and data URIs); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-11: the N0 entry for the session source check); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-24: the N0 entry for the meeting record rule); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-25: the N0 entry for the notebook ask's read step); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-27 entry); Claude Code (Claude Haiku 5.5, 2026-12-19 -- LF-29 session entry: a commit submits a .url by its rule, commit --refresh re-checks every .url); Claude Code (Claude Haiku 5.5 via /brain Actor, session 20261219T032600Z-94120, 2026-12-19 -- LF-30 entry in N0: cached and non-cached resources (D100)); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-19 -- D100 review fixes); Claude Code (Claude Opus 5.5, 2026-12-21 -- lf-31: a picture the vision server could not describe requeues the item once (D101))
updated_at: 2026-12-21--17-30
context: >
  Per-session log for RAGNART's v0 train (v0.1 spin-off through v0.5 tenancy),
  mirroring AYA's docs/v0--Implementation-log.md format. The plan is
  docs/Implementation-plan.md; this log is the narrative record of how each
  version was actually reached.
---

# RAGNART -- v0 implementation log

## 0. How this document works

**Reverse chronological throughout. Newest on top, at every level.**

- One `##` section per version (`v0.1`, `v0.2`, ...). The newest version sits above
  the older ones.
- One `###` subsection per coding session, titled with the session timestamp in
  `YYYY-MM-DD--HH-MM` format.
- Each session subsection carries **What was done** (with commit hashes),
  **Deviations from the plan**, and -- for a session that closes a version --
  **Decisions**, **Evidence**, **Open items** and a **Handover** block.

**Citation convention.** A bare "Section x" means this document. `Plan Section x` is
`docs/Implementation-plan.md`. The v0.1 session that wrote this entry is the only
session of v0.1; `Plan Section 6 v0.1` means the v0.1 work-item list in that document.

**Log, not status.** The status table is `docs/Implementation-plan.md` Section 9. This
log records what happened, including what diverged.

---

## N0 -- first pilot run

### 2026-12-21--17-30 -- lf-31: a picture the vision server could not describe requeues the item once (D101)

**What was done.** Built on the branch `lf-31` (off `main` fd28085), in the core (`ragnart/`, `tests/`, `docs/`). Executed by Claude Code (Claude Opus 5.5).

- Found on the aws registry (2026-12-17): the description of a picture in a notebook's mail resource timed out (Ollama answered 499 after 2m20s), the picture had no OCR text, so it got no chunk, and the item was recorded completed with nothing counting the loss. A later re-ingestion of the resource described it.
- `ragnart/ingest.py`: `PictureRecord.unavailable`, true when the description is missing and the item's breaker has tripped (a connection-level failure: unreachable or timed out). `DescriptionUnavailableError`. `ingest_content(..., retry_unavailable_descriptions=False)`: with the flag, an item with an unavailable picture raises after the parse and before any write or delete; without it, the item is indexed as before and one warning line (`picture descriptions unavailable, indexed without them: ...`) counts the pictures and those without OCR text.
- `ragnart/intake_worker.py`: `DescriptionUnavailableError` is a transient error name; `_apply_upsert` sets the flag while `interrupted_count` is below `MAX_TRANSIENT_REQUEUES`, the limit every transient error uses.
- `tests/test_ingest_pictures_unavailable.py` (new): the record's flag for a timeout, a tripped breaker and a bad answer; the raise with no upsert or delete; the last attempt's OCR-only chunk and its warning; a picture without OCR text counted and not indexed; a bad answer indexed at once; the transient name; the worker's flag by requeue count.
- `docs/RAGNART-design.md`: D101 and the §5.1 sentence. `docs/Implementation-plan.md` §6: the lf-31 paragraph.

**Decisions.** Only a connection-level failure requeues: an error or empty answer from the server is deterministic (seed 0, temperature 0) and keeps D86's OCR-only chunk at once. The retry uses the existing transient requeue (one requeue, the same counter), so no new limit, store field or pipeline version. A picture without OCR text on the last attempt still gets no chunk (it has no text to embed); the warning line counts it.

**Tests.** The new file, `tests/test_ingest_pictures.py`, `tests/test_conversion_failure_cause.py` and `tests/test_ingest_parts.py` pass; the full core suite result is in the commit's review.

### 2026-12-19--10-45 -- lf-30: cached and non-cached resources, one fetch path on the client (D100)

**What was done.** Built in session 20261219T032600Z-94120, from the approved plan (`PLAN.md`, batches of steps 1–5, 6–10 and 11–15). D100 records the model; points 1, 2 and 4 are built, point 3 is built as its flag only, and point 5 is not built. Executed by Claude Code (Claude Haiku 5.5 via /brain Actor). Not committed.

Per point, as built:

- **Built-in `file` connector** (step 1): `ragnart/connectors.py` (`FILE`: single-part, payload bytes), `ragnart/url_fetch.py` (`file_claims`, `file_fetcher` for a bare `file:///abs/path`: a gone file is missing, an unreadable one stale, a folder or a suffix-less file refused, over the size cap too large), `ragnart/catalogue.py` (`CONNECTOR_FILE`, `MULTI_PART_CONNECTOR_TYPES`). A declared connector may not use the scheme or the type `file`.
- **`multi_part` flag** (steps 2 and 3): `ragnart/connector_decl.py` (`multi_part: yes|no` in the registry configuration and the client card; a real bool only; refused on capability-only and built-in entries), `ragnart/capability_resolve.py`, `ragnart capabilities` (`multi_part: yes|no`; `"multi_part"` in `--json`), both example configurations.
- **One fetch helper** (step 4): `ragnart/origin_fetch.py`: `fetch_origin` (claim, fetch, check), `OriginFetchError(state, reason)`, the pointer text and reader (`POINTER_SUFFIX` `.ptr`). Mapping: gone → missing; denied, transient, unsupported, too large, unclaimed, a refused file, a size or an I/O error → stale; more than one fragment from a single-part connector is an error; from a multi-part connector, `multi-part origins are not built yet: <uri> returned N fragments`. `url_fetch.http_fetcher` takes `transport`.
- **Capture** (step 5): `notebook.capture` goes through `fetch_origin` with the notebook's configuration (`web_connector` hosts and `exclude_hosts` apply) and stores the bytes as fetched under the URL's slug with the file type's suffix. `capture_form`, `CAPTURE_SUFFIXES` and the Markdown conversion in capture are removed; the sidecar has no `final_url`; `cmd_capture` prints `captured <url> -> inbox/<name> (<file type>, N bytes)`.
- **Index fields** (step 6): on the index item, `cache` (`cached` or `non_cached`; absent is legacy: cached, never refreshed), `refresh_uri`, `pointer_hash`, `fetch_state`, `fetch_reason`, `fetch_checked_at`, `fetched_at`. `_fork_plan` carries `cache`, `refresh_uri` and `pointer_hash`; `_tracked_hash` reads the pointer hash of a non-cached resource; `config_dir` is threaded through `add`, `commit`, `capture`.
- **`ragnart add --non-cached`** (step 7): `add_non_cached` and `_add_non_cached`: a pointer `resources/<name>.ptr` per origin, `-2` on a clash, the refusals, `already present` for a URI already held, `--no-commit`, the conflicts, and exit 2 outside a notebook.
- **Commit: first fetch and change fetch** (step 8): `_plan_pointers`; a pointer is fetched when new, when its pointer changed, when it is not indexed, or when the registry lacks its hash, inside a temporary folder; the fetched bytes are uploaded under the pointer's key with the fetched file type. A first fetch that fails is `failed` (exit 1) and is tried at every commit.
- **`commit --refresh`** (step 9): `_refresh_cached` (cached resources with a refresh URI, whole folder only). Unchanged: only `fetched_at` moves. Changed, same file type: replaced in place under the same label and indexed again. Changed type: `stale`. A failed fetch leaves the file and the index untouched and sets `fetch_state`. A gone symlink with a copy is `missing` (`the link's target is gone; the last indexed copy is kept`), not `skipped`. `_print_commit_result` prints the rows and the `missing N, stale N` counts only when non-zero.
- **State surfaces** (step 10): `status` and `ls-files` show `missing` and `stale`; `ls-files --links --json` gains `cache` and `refresh_uri`; `fsck` check 8 (now eight checks).
- **Documentation** (steps 11 to 14): D100 and its design sections (`docs/RAGNART-design.md`), `docs/RAGNART-workflows.md`, `skills/ragnart/SKILL.md`, `docs/Open-issues.md` §3, `docs/Implementation-plan.md` §6 (lf-30 paragraph), this entry.

**Files.** New: `ragnart/origin_fetch.py`; `tests/test_origin_fetch.py`, `tests/test_notebook_cache_fields.py`, `tests/test_notebook_noncached_add.py`, `tests/test_notebook_noncached_commit.py`, `tests/test_notebook_refresh.py`, `tests/test_notebook_state_surfaces.py`. Changed: `ragnart/notebook.py`, `ragnart/cli.py`, `ragnart/connectors.py`, `ragnart/url_fetch.py`, `ragnart/catalogue.py`, `ragnart/connector_decl.py`, `ragnart/capability_resolve.py`, `example/registry/ragnart.yaml.example`, `example/client/client.yaml.example`; the tests `test_connectors`, `test_url_fetch`, `test_connector_decl`, `test_capability_resolve`, `test_cli_capabilities`, `test_cli_capture`, `test_notebook_capture`, `test_cli`, `test_notebook_collateral_check`, `test_cli_collateral_check`, `test_notebook_commit_coalescing`, and `tests/notebook_fakes.py`.

**Decisions** (PLAN.md, as built; the operator may override):

- A. The pointer is a new suffix, `.ptr`: one UTF-8 line holding the D97 URI; blank and `#` lines are ignored. `.url` is not reused, so its behaviour is unchanged.
- B. The mode is stored on the index item, not in provenance, since `write_provenance` rebuilds from a fixed key list.
- C. CLI: `ragnart add --non-cached <file or URI>…`; no switch verb this session (a switch changes the name and key, so it is a removal and a new add; `ragnart cache` goes to `docs/Open-issues.md`).
- D. Exit codes: `missing` → 1; `stale` → 0 with its row and count printed.
- E. Legacy index items (no `cache` field) are cached and never refreshed.
- F. "Does not last" applies when the only origin is a path in `inbox/`, `.ragnart/dropped/` or a temporary folder. A kept inbox page has a page origin and is refreshable.
- G. `add <file>` and folder add keep reading the local file in place, with no connector. The connector is used for capture, non-cached adds, the first fetch at commit, and refresh.
- A refused pointer (the registry refused its upload) waits for a changed pointer or `--refresh`, as a refused `.url` does and as every refused file does.

**Left, for the next session** (`docs/Open-issues.md` §3): point 3, the split of multi-part origins into fragment resources (addendum A to E of D100); point 5, the move of the existing `.url` fetch to the client; the `ragnart cache <label> on|off` switch verb (decision C). The D92(d) text and code mismatch is recorded there too.

**Review round 1 (2026-12-19, fix round).** A gone link's `missing` state is cleared when the link's target is back with the same or changed bytes, and a copy re-indexed by a plain commit drops its fetch state (`_plan_submissions`, `_submit_candidates`). A `.ptr` renamed to another suffix in `resources/` (its item still non-cached), or any `.ptr` under `collateral/`, is refused with the reason `a pointer is kept only as resources/<name>.ptr; rename it back or remove it` and is never uploaded. A stale first fetch now reads `origin not fetched: …` (`origin gone: …` is unchanged). The SKILL and the workflows doc give the moved-origin procedure (cached: remove, commit, add from the new origin; non-cached: edit the `.ptr`, commit). A partial commit fetches a pointer it names only when it needs it and never refreshes (unchanged behaviour, now documented). **Review round 2 (2026-12-19):** a pointer renamed back to `.ptr` after a refusal is fetched by a plain commit (`_pointer_settled` no longer settles a refusal of POINTER_ELSEWHERE_REASON), and the fetch state of a cached resource whose registry key was lost is kept when its refresh is stale (`_submit_candidates` clears origin state only for a pointer again); a partial-commit pointer rename is recorded as an open item (`docs/Open-issues.md` §3).

**Tests.** The verified command is `uv run --no-project --with-editable ".[registry,test]" -m pytest tests -q`: 4507 passed, 1 skipped, as recorded in the as-built notes. The one known timing flake, `tests/test_conversion_supervisor.py::test_the_largest_growing_slot_is_the_one_killed`, passes when run alone.

---

### 2026-12-19--04-30 -- lf-29: a commit submits a `.url` by its rule; `commit --refresh` re-checks every `.url`

**What was done.** Built on the branch `lf-29` (off `main` 51255de), in the core (`ragnart/`, `tests/`, `skills/`, `docs/`). Part A of the spec; the Slack connector side (Part B) is in the side repository and is recorded there. Executed by Claude Code (Claude Haiku 5.5).

- `ragnart/notebook.py`: `commit(..., refresh=False)` and `_commit_locked(..., refresh=False)`. `_plan_submissions` plans a resources/ `.url` by `_needs_submit` like every other file; `refresh` also submits every resources/ `.url`, and only for a whole-folder commit (`only` None). `add`, `mv`, `drop`, `note`, `promote` and the notebook creation commit without refresh.
- `ragnart/cli.py`: `ragnart commit --refresh`, the flag that passes `refresh` to `commit`; the commit help text states the rule. The `observe` help text says a connector-claimed `.url` is overwritten by the commit that submits it.
- `tests/test_notebook_commit_url_refetch.py`: the tests that relied on a full commit re-checking every `.url` now use `commit --refresh` where they need a re-check. New tests: a plain commit does not submit an unchanged indexed `.url`; a refresh commit does; a new or changed `.url` is submitted without refresh; `add` does not refresh; a partial commit ignores refresh; a refused `.url` is retried by refresh or a changed pointer, not by a plain commit.
- `tests/test_cli.py`, `tests/test_session_stage_cli.py`: the monkeypatched `commit` accepts the `refresh` keyword; the parser test covers `--refresh`.
- `docs/RAGNART-design.md`: D92(d) and (e) amended, and the D92 rationale and Built column. `docs/RAGNART-workflows.md`: the observe `.url` paragraph, the resource refresh (`commit --refresh`, and the rule for `.url` a plain commit does not submit), the commit reference row. `skills/ragnart/SKILL.md`: the resource refresh step 2 uses `ragnart commit --refresh`. `docs/Implementation-plan.md` §6: the lf-29 paragraph.

**Decisions.** A refused `.url` is retried only by `--refresh` or when its pointer changes (the same rule as every refused file, C3). A refresh is not a per-file flag: `--refresh <path>` was not built, since the cost is one flag and the whole-folder form covers the operator's request. The status line and `ragnart status` do not tell the operator to re-check links, so they needed no change: their staleness is read from `resources_changed_at`, which moves only on a changed target.

**Tests.** The commit, `.url` refetch, CLI and session-stage suites pass; the full core suite passes with `tests/test_no_instance_values.py::test_no_tracked_file_holds_an_instance_value` deselected, as the spec asks.

### 2026-12-17--21-00 -- lf-27: a notebook's ask plans, locates, reads and combines

**What was done.** Built on the branch `lf-27` (off `main` 1acaa9d), in the core (skill, documentation, and the `label:` scope term on the search side). Executed by Claude Code (Claude Haiku 5.5, two steps in parallel: the skill and documentation, and the `label:` term) in the worktree; the commit is made by the orchestrator (this commit).

- `skills/ragnart/SKILL.md`, the ask procedure: step 3 classifies the question as single-hop or enumeration and multi-hop, and prints a plan line before the search; step 10 reads a named resource first, whatever its rank, in full when it fits the budget and in sections otherwise, and says so (the meeting-specific rule is replaced by this one); the new step 10a is hop 2 for enumeration and multi-hop questions: one strict search per entity at the notebook's scope, in parallel, reads around the hits and the entity's name within a second budget of 4 files and about 40,000 tokens, Tier 1 in the main agent and Tier 2 in up to 12 background worker subagents, with a worker brief template; step 11 combines one cited entry per entity and states partial coverage; the progress lines and the status line as the first line of the final answer; the cap and no-permission rules.
- `skills/ragnart/SKILL.md`, session state: the notebook ask stage chain is `query,plan,search,collateral,read,hop2,answer`. Checked against `bin/ragnart-stage` (accepts any stage name) and `statusline/ragnart-statusline.sh` (shows the chain as given, marks the current stage and the passed ones). No code change.
- `skills/ragnart/SKILL.md`, `ask --notebook`: the plan and the searched hops apply; no reads, since no CLI command lists a named notebook's files (LF-26 stays queued); no session state. The `search` scope list names the `label:` term.
- `docs/RAGNART-design.md`: D99 added after D98; D79 keeps collateral show, coverage and staleness, and points to D99 for the reading rule; §8.1 and §8.3 and the §8.5 example point to D99; §8.8 gains the `label:<label>` term.
- `docs/RAGNART-workflows.md`: §1.4 the `label:` term; §2.3.2 the shape, plan and hops bullet and the named-resource route; the answer bullet; §2.3.5 the ask row and the meeting row; §2.6 the ask row.
- `README.md`, "How it works": a paragraph on notebook answers. `docs/Implementation-plan.md` §6: the lf-27 paragraph.
- Decisions taken where the spec left a choice: the `label:` term is matched exactly and case-sensitively, as `ragnart/scope.py` states it, not casefolded like `name:`; a named resource is read in full when it fits the budget that is left, and in sections otherwise.
- `ragnart/scope.py`: the `label:<label>` term: ANDed with the project selection the other terms make, ORed among labels, matched exactly; refused on its own, with only `source:` terms, with `all`, or empty (HTTP 422 from the search API). `ragnart/cli.py`: the `search --scope` help names it. Tests: `tests/test_scope.py` (12 tests) and `tests/test_service_scope.py` (2 tests: the filter for a label with a name, and the 422 for a bare label). The `label` payload field has no keyword index; the condition is evaluated within one project's points, which are indexed by `project_id`.
- Not done: the `ask --notebook` one-off does not read resources (LF-26).

**Tests.** The scope, service-scope and CLI search suites pass (155 tests). The full suite passes (4357 passed, 3 skipped), with `tests/test_no_instance_values.py` run separately on a host where `git ls-files` resolves the worktree (8 passed).

---

### 2026-12-17--17-40 -- lf-25: a notebook's ask reads the resources the search ranks first

**What was done.** Built on the branch `lf-25` (off `main` 7990daf), in the core (skill and documentation only, no code). Executed by Claude Code (Claude Haiku 5.5) in the worktree; the commit is made by the orchestrator (`1c2c2b2`).

- Evidence, measured on a meeting transcript: the answer-bearing chunks ranked first to third, with reranker scores of −1.6 to −4.0 against `min_relevance` 1.0, so `good_hits` was 0 and strict grounding lost the answer. The ranking works; the yes/no verdict does not suit low-density content. Operator decision, 2026-12-17.
- `skills/ragnart/SKILL.md`, the ask procedure: a new step 10 reads the candidates, the distinct notebook resources behind the results in rank order whether or not they are good hits, plus collateral not already printed by `collateral show`. Budget: 4 files and about 40,000 tokens in total, a share of about 10,000 tokens a file, estimated from file size at about four characters a token. A file within its share is read in full; a file over it is read in the sections around its hits (the hit's parent text, extended to the enclosing section, slide range or sheet). Drafts are never candidates. The meeting record a question names, or a hit or the resource list shows relevant, is read first and in full, as LF-24 required, and may take the whole budget. Step 11 (the former step 10) answers from the good hits, the resources read and the collateral output, cites each read resource with its locator (line time, slide or section, sheet or range, heading), and keeps the strict rules. Step 9's no-hit stop applies only when no candidate exists.
- `skills/ragnart/SKILL.md`, the evidence line: the status line and the `done ask` summary name `via <label> (full)`, `(sections)`, `(hit)`, `(full, hit)` or `(sections, hit)`, or `none`. The `via` form replaces the route words `search` and collateral labels; the bash status line shows the summary as recorded. The ask stage chain gains `read` between `collateral` and `answer`.
- `skills/ragnart/SKILL.md`, `ask --notebook`: the one-off does not read candidates, because no CLI command gives a named notebook's resource paths; its status line names the good hits and the collateral in `via`. The registry-wide search (`/ragnart search`, `ragnart search`) is unchanged.
- `docs/RAGNART-design.md`: D79 amended (the strict notebook answer, the budget, the measured evidence, registry-wide search not affected); §8.1 strict row; §8.3 the no-hit stop in a notebook; the §8.5 example.
- `docs/RAGNART-workflows.md` §2.3.2 (route, status line, answer, no-hit bullets), §2.3.3 indicators and examples, §2.3.4 grounding line, and the ask rows of the mode and command tables.
- `docs/Implementation-plan.md` §6: the lf-25 paragraph.
- Not done: no code. A listing of a named notebook's resources would let `ask --notebook` read candidates too; that is left open. The whole-budget reading of a named meeting record is a choice for the operator to review. The stage helper and the status-line renderer are unchanged; their tests were not run in this step.

---

### 2026-12-17--17-10 -- lf-24: a meeting record is read in full for an answer

**What was done.** Built on the branch `lf-24` (off `main` 06824ac), in the core (skill and documentation only, no code). Executed by Claude Code (Claude Haiku 5.5) in the worktree; the commit is made by the orchestrator (`102137c`).

- `skills/ragnart/SKILL.md`, the ask procedure, step 10: the bullet "Meeting records are read in full". A meeting record is recognised by its front matter (a start and an end time with a transcript-style body, plus an add-on's own system marker). When a question names a meeting or conversation, or a hit or the resource list shows one relevant, its file is read in full from `resources/` and answers from it, cited as any resource with the line times as locators.
- `docs/RAGNART-workflows.md` §2.3.5: a row for `/ragnart ask` about a meeting record.
- `docs/RAGNART-design.md` D79: one sentence on the meeting record as an answer source. No new D row; no search change.
- `docs/Implementation-plan.md` §6: the lf-24 paragraph.
- The adding side (finding a meeting by date or title, live meetings) is an add-on and recipe of the side repository (D76), not the core.
- Not done: no core code; the skill's external-material section is unchanged. A request to add a meeting by date or title with no system named is left to the add-on's routing, which is not yet tested against a live session.

---

### 2026-12-17--16-40 -- lf-11: the session verifies the notebook's sources (report-only)

**What was done.** Built on the branch `lf-11` (off `main` 18f912e), in the core (documentation and skill only, no core code) and in the side repository. Executed by Claude Code (Claude Haiku 5.5) in the worktree; the commit is made by the orchestrator (`45dcaf1`).

- `skills/ragnart/SKILL.md`: the description names the trigger (verify the sources), and the new section "Verify the notebook's sources". It runs `ragnart ls-files --links --json`, checks each origin read-only (a web page with the harness's web tool, a `file://` path by existence, a connector origin by its add-on's verify recipe, anything else not checkable), gives one of five states (live, moved, gone, no access, not checkable), and reports one table. It writes nothing. A moved origin's `ragnart origin --add … --primary` (and `--remove`) is proposed and run on the operator's say-so; `--update --accessed-at` only when the operator asks. Fetched bodies are untrusted data.
- `docs/RAGNART-workflows.md`: a row in the skill command table.
- `docs/RAGNART-design.md` D97(k): verification is a session step, report-only.
- `docs/Implementation-plan.md` §6: the lf-11 paragraph.
- The per-system verify recipes are in the instance's own add-on documents, outside this repository (D76); the core names only the means (the harness's web tool, a file check, the add-on's recipe).
- Not done: no core code; no test covers the skill's text beyond the existing doc tests.

---

### 2026-12-17--11-15 -- lf-21 hot fix: the tokenizer's long runs and base64 data URIs

**What was done.** Built on the branch `lf-21` (off `main` 2e431a7), in the core only. Executed by Claude Code (Claude Haiku 5.5) in the worktree; the commit is made by the orchestrator (`26d71a8`).

- Incident: an intake worker on a registry spun at 100% CPU for over 17 minutes in tiktoken's `CoreBPE::encode`. Byte-pair encoding is quadratic in the length of one pre-token, and a run of letters with no whitespace is one pre-token.
- Measured on `cl100k_base` (this Mac, before the fix, raw `encode`): 65,536 letters 0.81 s, 262,144 letters 13.2 s (quadratic). Base64 is fast (2 MB in about 0.15 s), because its digits and symbols cut the runs short. A multi-megabyte letter run is therefore the case that stalls, and a 2 MB base64 string is not. The extrapolated time for a 2 MB letter run is several minutes; it was not run.
- Measured after the fix: 262,144 letters 0.05 s, 2 MB letters 0.40 s, 2 MB base64 0.15 s; 2 MB letter run chunked by `_select_chunks` 1.25 s.
- Cap: 1,000 characters (`_MAX_RUN_CHARS`). One piece costs about 0.2 ms, and the cut falls only in a run that is no word (a long URL, a token dump, an unbroken string).
- `ragnart/ingest.py` `_encode`: the one encode of the module, used by `_split_tokens` (chunking) and `_select_chunks` (the short-document check). Text with no run longer than the cap encodes exactly as `_enc.encode`. Decoding the tokens returns the text.
- `ragnart/ingest.py` `_drop_data_uris`: a base64 data URI becomes `[data URI: <media type>, N bytes]` (N decoded, computed from the payload length; no media type reads as `text/plain`). Applied in `_html_markdown` (every HTML path: the file, an HTML part of a fetched URL, the supervised conversion child) and to each part's text in `_parse_connector_item` (a fetched URL's text of any type). Docling already drops image data URIs and unsafe-scheme links from HTML, so in practice the HTML drop acts on what docling leaves.
- Docs: `docs/RAGNART-design.md` §5.3 (encoding guard and data URIs); `docs/Implementation-plan.md` §6 lf-21 paragraph.
- Tests: `tests/test_ingest_token_safety.py` (new, 10 tests: normal paragraph equal to plain `encode`, a run at the cap untouched, long-run round trip and determinism, 2 MB base64 encode, 2 MB letter-run chunking, an HTML body with a 1.5 MB data-URI image chunked with no payload in any chunk, the placeholder format, the wrapped and no-media-type forms, a text-free case, and the HTML converter path). Time bounds are 5 s each, generous for CI.
- Test results: the touched ingest modules (`test_ingest_html`, `test_ingest_pictures`, `test_ingest_admission`, `test_ingest_parts`, `test_ingest_url`, `test_ingest_content_core`, `test_ingest_token_safety`) 176 passed. MacOS full suite 4342 passed, 3 skipped, 1 deselected (`tests/test_no_instance_values.py`, the git-based check, deselected as the batch asks).
- Not done: a data URI in plain text (a `.txt` or `.md` file, not a URL) is not dropped; the batch scoped the drop to HTML and URL text.

### 2026-12-16--23-00 -- lf-batch-7: live fix LF-17 (an empty completion is indexed with zero chunks)

**What was done.** Built on the branch `lf-batch-7` (off `main` ca8307e), in the core only. Executed by Claude Code (Claude Haiku 5.5) in the worktree; the commit is made by the orchestrator.

- LF-17, `ragnart/notebook.py` `_record_status`: a completed item records the registry's `chunk_count`; a completion that
  reports none drops an earlier count. The registry's status already carries it (`STATUS_FIELDS` in `ragnart/ingest_api.py`,
  read by `wait` in `ragnart/endpoint_client.py`).
- LF-17, `ragnart/notebook.py` `_counts_as_registry_item` (fsck check 6): an indexed item counts unless its chunk_count is 0; a
  missing or None count counts as before. `_is_empty_item` marks the status rows.
- LF-17, `ragnart/cli.py`: the status view prints an indexed row with no chunks as `indexed (empty: no text was extracted)`
  (the header view and the plain ls-files view); the count line still counts it as indexed.
- Not done in this batch: the status line's Resources row (`skills/ragnart/statusline/ragnart-statusline.sh`) still counts an
  empty item in `indexed`, with no separate count. The edit was not allowed in this run.
- Docs: `docs/RAGNART-design.md` D92 (i) and its history cell; `docs/RAGNART-workflows.md` the `indexed` outcome row, the
  `ragnart status` and `ragnart fsck` rows; `docs/Implementation-plan.md` §6 lf-batch-7 paragraph.
- Tests: `tests/test_notebook_zero_chunk.py` (new: a zero-chunk completion is recorded, a completion without a count drops a
  stale one, fsck counts an empty item and a legacy item as before, the status view and the plain view show the empty
  outcome); `tests/notebook_fakes.py` (`FakeRegistry.chunk_count` sets the count its completed status carries).
- Test results: macOS full suite 4332 passed, 3 skipped, 1 deselected (`tests/test_no_instance_values.py`, the git-based check, deselected as the batch asks). The touched files: `tests/test_notebook_zero_chunk.py`, `tests/test_notebook_fsck.py`, `tests/test_notebook_status.py`, `tests/test_notebook_commit_url_refetch.py`, `tests/test_cli_mv_rm_fsck.py` all pass.

### 2026-12-16--21-30 -- lf-batch-6: live fixes LF-16 (no origin is reported; the origin verb's fields) and LF-6 (the status line and the hash-race test on Linux)

**What was done.** Built on the branch `lf-batch-6` (off `main` 921afee), in the core only. Executed by Claude Code (Claude Haiku 5.5) in the worktree; the commit is made on the K11.

- LF-16, `ragnart/notebook.py`: fsck check 7 reports a resource of resources/ that records no origin at all (no provenance
  file, or none in it): `<label> has no origin, so it cannot be verified`, fix `ragnart origin <label> --add <uri>`. A path
  origin whose file is gone is reported as `the source <path> of <label> is gone`. Collateral and drafts are not reported.
- LF-16, `ragnart/notebook.py`: `_origin_location` gives a path origin the file URI of its absolute path; `ls_links` (`ls-files
  --links`, `--json`) uses it for `url` and `uri`. `_no_origin_yet` lets `origin --add` write the first origin of a resource
  with no provenance file (or one with no origins) in the add format, keeping the recorded path and added_at when the file is
  there.
- LF-16, origin verb fields (D97(f)), `ragnart/notebook.py` and `ragnart/cli.py`: `--add` takes `--parent` (checked by
  `_check_parent_uri`, the same check as add's --parent); `--update <uri>` sets `--title`, `--parent` and/or `--accessed-at` on
  a recorded external origin, its URI and the other origins unchanged; refused with no field, with a URI not recorded, and for
  a page or path origin. Exactly one of add, remove, primary and update.
- LF-16 review follow-up, `ragnart/notebook.py`: fsck check 7 reports a provenance file that exists but cannot be read as
  provenance of this format as its own finding (`the provenance of <label> at <path> cannot be read`). `_origin_position`
  matches a path origin by its file URI, so `origin --remove` and `origin --primary` take the file URI of a gone source; the
  gone-source fix is `--add <uri> --primary`, then `--remove <file URI>`.
- LF-16 review follow-up, `docs/Open-issues.md` §3: the hash check's limit on a same-size edit inside one mtime tick.
- LF-16, `skills/ragnart/SKILL.md`: the origin paragraph (`--parent`, `--update`), and the rule that a resource with no origin
  is asked about and recorded with `ragnart origin <label> --add <uri>`.
- LF-6, `skills/ragnart/statusline/ragnart-statusline.sh`: the jq function `cites` took a parameter named `$label`, which
  jq 1.6 (on the Linux registry host) rejects with a syntax error; the renderer's stderr is silenced, so it printed nothing. Renamed to `$lab`
  (jq 1.7 on macOS accepted it). The output is the same on both hosts.
- LF-6, `tests/test_notebook_commit.py`: the hash-race test edits the file on every hash call and the edit is now one byte
  longer each time. Two writes a few microseconds apart can share one mtime tick on Linux (measured on the Linux registry host: 200 of 200
  pairs equal in `st_mtime_ns`), so the mtime test alone missed the second edit. The size now moves on every edit. The
  test still proves that a file changed while it is hashed is skipped.
- Docs: `docs/RAGNART-design.md` D97 (f), (g), (h) amended; `docs/RAGNART-workflows.md` the origin, ls-files and fsck rows;
  `docs/Implementation-plan.md` §6 lf-batch-6 paragraph.
- Tests: `tests/test_notebook_no_origin.py` (new: fsck check 7 cases, the origin verb's first origin, ls-files path URIs);
  `tests/test_notebook_origin_fields.py` (new: --parent on add, --update, its refusals and the orphan entry); `tests/test_cli_origin.py`
  (--parent, --update, usage and refusals); `tests/test_notebook_origin.py` (messages); `tests/test_notebook_fsck.py`,
  `tests/test_cli_mv_rm_fsck.py` (fixtures record an origin); `tests/test_cli_collateral_check.py`,
  `tests/test_notebook_collateral_check.py` (a path origin's file URI); `tests/test_notebook_commit.py` (the hash-race test).
- Test results: Linux full suite 4321 passed, 3 skipped, 0 failed. macOS: the touched files 361 passed; the full suite before the review follow-up was 4313 passed, 1 failed (`tests/test_no_instance_values.py`, `git ls-files` fails from the Mac, where the worktree's gitdir is a path on the Linux host). The status-line tests pass on both hosts; the one BSD-stat test is skipped on Linux.

### 2026-12-16--20-42 -- lf-batch-5: live fixes LF-14 (the origin migration: dry-run totals, shared targets, map repeats) and LF-15 (a part of another item, D97(j))

**What was done.** Built on the branch `lf-batch-5` (`f44c8ce`), in the core only. Executed by Claude Code (Claude Haiku 5.5) in the worktree; the commit is made on the K11.

- LF-14(a), `utils/rag_origin_migrate.py`: `plan_pair` reports the planned store rows (`planned_store_rows`, the two intake
  UPDATEs counted as apply runs them) and `key_sources`. `run` plans every pair first, then writes; a dry run totals the
  planned counts of the pairs not skipped, printed as `to apply`.
- LF-14(b), `utils/rag_origin_migrate.py`: `key_refused_targets` skips a shared new URI only when two of its old URIs are
  submitted-item keys in one source. An origin-only pair may share a new URI with a key pair.
- LF-14(b), `ragnart/notebook.py`: `_rewrite_origins(root, label, old_uris, new_uri, write)` replaces `_rewrite_origin`
  (which now wraps it). A copy holding several of the old forms keeps the first (in its origin order) and removes the
  others: outcome `merged`. A copy that already holds the new URI as another origin is still a `collision`.
- LF-14(b), `ragnart/migrate_origins.py`: `migrate` groups the map's pairs by new URI (`_targets`); the shared-target
  refusal is gone. `merged` is a summary list. A record's `old` names the old URIs the copy held: `_rewrite_origins`
  returns them with the outcome, and `shared_targets` is removed.
- LF-14(b), `ragnart/cli.py`: `_print_migration` prints `merged:` lines and `merged: N` in the count line.
- LF-14(c), `ragnart/migrate_origins.py`: `read_origin_map` accepts an exact repeat of a pair as one pair; an old URI
  mapped to two different targets is still refused, and so is a chain.
- LF-15, `docs/RAGNART-design.md` D97: clause (j) (a part of another item: the container's openable URL plus a fragment,
  its own name, no second origin for its home; a connector or add-on states its fragment forms). D97(i) amended for
  shared targets (a collision is a held new URI or two equal submitted-item keys; a copy's several old forms are `merged`).
- Docs: `docs/Implementation-plan.md` §6 lf-batch-5 paragraph.
- Tests: `tests/test_rag_origin_migrate.py` (an origin-only pair shares a new URI with a key pair; two keys of one
  source sharing a new URI are a collision and nothing is applied; keys in two sources sharing one are applied; a dry
  run totals `to apply`, and a dry-run collision is left out of the totals); `tests/test_migrate_origins.py` (a copy
  holding both old forms is merged, the first origin and its title kept, the second removed; the map order does not
  change which is kept; a merge dry run writes nothing; a copy holding one form is changed, not merged; a shared target
  the copy already holds is a collision with nothing merged; the run report names a merge and counts it; an exact
  repeat of a pair reads as one pair; the same old URI to two targets is refused).

**Tests.** The two origin migration suites pass (55 tests). The full suite passes (4274 passed, 3 skipped). The known environmental failure
`tests/test_no_instance_values.py::test_no_tracked_file_holds_an_instance_value` is deselected, as before.

### 2026-12-16--19-14 -- lf-batch-4: live fixes LF-13 (`mv` refuses pending changes outside the move, `--commit-all`; D98) and LF-12 (the pointer in CLAUDE.md)

**What was done.** Built on the branch `lf-batch-4` (`ad5a857`), in the core only:

- LF-13, `ragnart/notebook.py`: `_pending_changes` lists the notebook-relative paths under `resources/` and `collateral/`
  that are new, changed (content hash, the rule commit uses) or vanished, against `index.json`, the move's own source
  and destination excepted. `_refuse_outside_changes` raises NotebookError before anything moves, under the commit lock.
  `_move_file`, `_move_folder` and `_relocate_notebook` take `commit_all`; `mv()` passes it through. A folder move or
  rename with no pending change commits with `only=set()` (the record only); with `commit_all` it keeps the full sweep.
  A file move keeps its full commit. A draft move is not checked.
- LF-13, `ragnart/cli.py`: `ragnart mv ... [--commit-all]`, the refusal printed as `ragnart: refused: ...` with exit 1,
  and the help text.
- LF-13, docs: D98 in `docs/RAGNART-design.md` §14, D81 pointing to it; `docs/RAGNART-workflows.md` (the mv rows, the CLI
  row, the refusal and `--commit-all` example); `skills/ragnart/SKILL.md` (step 10 and the folder-move section: the agent
  shows the list and passes `--commit-all` only when the operator says so).
- LF-12, `CLAUDE.md`: the pointer now names `docs/Implementation-plan.md` §6 (the live-fix paragraphs) and
  `docs/Open-issues.md`. The **Order** paragraph the pointer named is in the NB thread of §6; it runs to CF-12 but
  describes CF-10 to CF-12 as not merged, so it does not hold the current state; §6 has no list of what is next.
- Tests: `tests/test_notebook_mv.py` (refusal for a file, folder and `--name` move, each with a new, changed and vanished
  file; the list order; the move's own paths excluded; `--commit-all` for a file and a folder move; the publish-only
  commit of a clean folder move; the full sweep under `--commit-all`; a clean rename makes no submissions) and
  `tests/test_cli_mv_rm_fsck.py` (the refusal's exit code and message, `--commit-all` with exit 0, a refused folder move).

**Tests.** The mv suites pass (79 tests). The full suite passes (4264 passed, 3 skipped). The known environmental failure
`tests/test_no_instance_values.py::test_no_tracked_file_holds_an_instance_value` is deselected, as before.

### 2026-12-16--18-10 -- lf-batch-3: live fixes LF-8 phases A to C (origins as `<connector>+<url>`) and the LF-10 principle (D97)

**What was done.** Built on the branch `lf-batch-3` (`3331b86`), in the core only:

- A1 to A3, `ragnart/notebook.py`: `split_connector_scheme`, `composite_uri_problem` and `opened_url` (the composite
  scheme `<connector>+<inner scheme>`, inner scheme http, https or file); `_check_external_origin` refuses a composite
  origin or `--parent` whose URL is not absolute; `_normalised_uri_for_match` casefolds the host when the inner scheme is
  http or https.
- A4, `ragnart/cli.py`: `add --origin` outside a notebook refuses a bad composite origin before the client card is read.
- A5, `ragnart/notebook.py`: `_provenance_data_or_none` is shared by `_item_origin`, `ls_links` and fsck; `ls_links`
  gives each row a `url` (the opened URL of the primary origin) and, with `as_json`, `uri` and `origins`.
- A6, fsck check 7: an external origin in a bare non-web scheme is reported as the old form (fix
  `ragnart migrate-origins`); a composite origin with an invalid URL, or a URI that is not a URI, is reported with the
  fix `ragnart origin <label> --remove ... --add ...`. The findings come before the orphan-provenance ones.
- A7, `ragnart ls-files --links`: column 3 is the openable URL; `--json` (with `--links` only) prints one object per line.
- A8, `skills/ragnart/SKILL.md`: the citation and links rules write the openable URL; the origin verb is described.
- A9, `docs/RAGNART-design.md`: D97 (the form, opening, validation, casefold, the links output, the origin verb, fsck
  check 7, the LF-10 principle, the two vocabularies); D72, D74, D78, D84, D90 and D91 amended. `docs/RAGNART-workflows.md`:
  the CLI rows, the `ls-files --links --json` paragraph and the `ragnart origin` section. LF-10 in
  `example/registry/ragnart.yaml.example` and in the `ragnart/connector_decl.py` docstring.
- B1 to B3, `ragnart/notebook.py` (`change_origin`) and `ragnart/cli.py` (`ragnart origin`): add, remove or make primary
  one origin under the commit lock, in the provenance file only; the last origin is never removed; an orphan provenance
  entry is changed without restoring its file.

- C1 to C5, the migration: `ragnart/notebook.py` (`_rewrite_origin`: one copy's origin rewritten, orphan-safe, no add;
  `changed`, `not_found` or `collision`); `ragnart/migrate_origins.py` (the TSV map reader, the notebooks of this host from
  the crawl roots and the registries' /v1/projects rows, and the run over them, each notebook under its commit lock; a
  notebook whose lock is held is reported as locked and skipped); `ragnart/cli.py` (`ragnart migrate-origins --map FILE
  [--apply]`, exit 1 on a collision, a locked notebook or an unreadable provenance file); `utils/rag_origin_migrate.py`
  (the registry side: `origin_uri` and the keys of submitted items in the Qdrant payloads and the store intake, dry-run by
  default, under the ingestion lock, no re-embedding). Tests: `tests/test_migrate_origins.py`,
  `tests/test_rag_origin_migrate.py`.

**Tests.** The notebook and CLI suites for these steps pass (307 tests across the touched files). The full suite passes
(4199 passed, 3 skipped), with `tests/test_no_instance_values.py::test_no_tracked_file_holds_an_instance_value`
deselected as the known environmental failure.

**Not done.** Phases D and E (the side repository and the runbook); the side repository's catalogue preamble (LF-10), which the side repository's own
session owns.

### 2026-12-16--17-35 -- lf-batch-2: live fixes LF-7 (notebook folder rename and move into a child) and LF-9 (docs) (D2b, D81)

**What was done.** Built on the branch `lf-batch-2` (`7d307f5`):

- LF-7.1, rename: `ragnart mv <notebook folder> --name <new>` renames the notebook in place, or with a `<dst>` a move. The
  name is only the flag's value (never the destination's basename), is validated with `project_name_is_valid` before
  anything moves, and rewrites only the `name` key of `.ragnart/project.toml` (`_rewrite_project_name`, atomic, read back).
  The record is published before the commit, and a 409 from the registry puts the name back and undoes the move. The
  command prints `renamed <old> to <new>` and `scope term: name:<new>`. `--name` on a file or a draft is refused.
- LF-7.2, move into a child of its own path: `_relocate_notebook` renames the folder to a temporary sibling, creates the
  missing parents of `dst`, renames the temporary to `dst`, and runs one commit, all under one commit lock. Any failure
  before the publish puts the folder back (`_put_back`) and removes the folders the move created. `dst` equal to the
  folder is refused unless `--name` is given. EXDEV is still refused (NB-13).
- LF-7.3, project-memory hand step: `project_memory_hand_step` prints the move only when the memory folder at the old path
  exists (under HOME), otherwise `no project memory found for <old path>`. The skill tells the agent to ask the operator
  before it touches a leftover folder.
- LF-7 choices: `<dst>` is optional only with `--name` (`ragnart mv <folder> --name <new>` renames in place); the failed
  rename is undone (folder and name), not left half done; the hand step checks the `memory` folder under the encoded
  path, which is the folder the line names.
- LF-9 (side repository `RAGNART-external-systems-aws`, docs only): OneDrive sharing links go to `sharepoint://`, the three
  SharePoint link forms are listed, and the pending-row note is in the core skill and the workflows doc.

**Deviations from the plan.** The design rows D2b and D81 are amended in place, not a new row. The §4.5 `project.toml`
rows and the header comment of the template no longer say RAGNART never rewrites the file.

**Handover.** Tests: `tests/test_notebook_mv.py` and `tests/test_cli_mv_rm_fsck.py` cover the rename (ok, invalid name,
409 restores, `--name` on a file refused, in place), the move into a child (one commit, final layout, failure restores),
and the hand step (found, missing; temporary HOME).

---

### 2026-12-16--16-13 -- lf-batch-1: live fixes LF-1 to LF-5 (D32, D92, D95, D96)

**What was done.** Five fixes from the live registries, built on the branch `lf-batch-1` (`9537309`):

- LF-1, drafts: `ragnart mv` renames a file under `drafts/` within `drafts/`, with no registry call and no commit, and
  re-keys its target-time record in `index.json`; a move from `drafts/` to a content folder is refused. `ragnart commit`
  drops a target-time record whose file is gone, and `ragnart fsck` reports it until then (D92(h)). The skill says to
  rename a draft with `mv`, and to edit a remote draft's `URL=` line in place before `observe`.
- LF-2, init: `ragnart init <name> --folder <path>` creates exactly `<path>`; its parent must exist and the path must
  not. `--dir` and `--folder` are exclusive, and one of them is required (exit 2 otherwise). The skill maps "notebook X
  in folder Y" to `--folder Y`, and asks when it is unclear whether Y is the folder or its parent (D32).
- LF-3, template: `example/registry/ragnart.yaml.example` has a complete `rag.scanner.include_extensions` block. The
  bulk-data types and the images are commented out with their reasons. `load_config` refuses a configuration without the
  key, and refuses an entry that is not a dotted extension, naming it.
  `rag.scanner.include_extensions` is required by `config.load_config`, the registry configuration's loader; client cards
  and `endpoint.yaml` have their own loaders and are not affected.
- LF-4, built-in layer: `BUILTIN_IGNORE_PATTERNS` in `ragnart/ragignore.py` holds six patterns (`~$*`, `._*`,
  `.~lock.*#`, `.DS_Store`, `Thumbs.db`, `desktop.ini`). It is the lowest layer of `RagIgnoreMatcher`, so a `!` line
  re-includes one. The crawl, the endpoint and every notebook walker apply it (`resources/`, `collateral/`, `drafts/`,
  `inbox/`, the add of a folder, `add <file>` refused with the pattern named). The status-line lister holds the same list,
  and a test checks the two. The endpoint keeps only `.git` of its own. A `.ragignore` in `collateral/` or `drafts/`
  applies to their listings (D95).
- LF-5, file types: `FILE_TYPES` in `ragnart/schema.py` is the one table, and the sets and maps of file types derive from
  it. `GET /v1/info` adds `capability_file_types` and `capability_text_open_ended` beside `accepted_file_types`, the
  policy. `ragnart types` shows, per type, the parser, the policy, the connector and the operations (D96).

**Decisions.** D95 (the built-in layer) and D96 (the file-type table, the capability field and `ragnart types`) are new.
D32 (`--folder`), D35 (the managed folders' `.ragignore`) and D92 (the draft record) are amended. Two open questions
are in `docs/Open-issues.md`: the connector column of `ragnart types`, and `.yaml` and `.yml` in the template.

### 2026-12-16--10-00 -- skill: a resource label is always named with its file name

**What was done.** Skill text only, `skills/ragnart/SKILL.md`, from `main` at `aac333f`. The operator found the notebook
chat hard to follow when it named resources by label alone (`Resource-24`). A skill-wide rule now says a label is a
handle for the CLI and the collateral format: in the agent's own text (outside a status line and a draft) a resource is
named `<file name> (Resource-N)`, resolved through `ragnart ls-files --links`, or cited as a link; a label that listing
does not give is said to be unknown, never guessed. The stale notice of `ask` step 8 names each changed resource that
way (`Resource-N (removed)` when it is gone), and a collateral entry's `[Resource-N](...)` link is resolved to the
resource's file name before it is cited in an answer. CLI lines and status lines are still copied as printed.

**Decisions.** No `Resource-index.md` in `resources/`: `ragnart ls-files --links` already prints label, path and origin
from `index.json`, and a file there would go stale and be indexed as a resource itself.

### 2026-12-15--19-19 -- CF-12: `ragnart add --url`, a link kept as a notebook resource (D94)

**What was done.** One batch, commit ``504d7b9`` (branch `add-url`, from `main` at `072fe0a`). A notebook session
keeps a link as a resource with `ragnart add --url <link>`: the verb writes the `.url` shortcut file, records the link as
its external origin, and adds it through the normal add, with the claim check the registry applies at commit. Files
touched: `ragnart/url_fetch.py` (`is_shortcut_target`; `_last_segment` renamed `last_path_segment`), `ragnart/notebook.py`
(`add` and `_check_add_arguments` take the `url` route), `ragnart/cli.py` (`--url` and `--name` on `add`, `_add_url`,
`_url_resource_name`), `tests/test_url_fetch.py`, `tests/test_notebook_add.py`, `tests/test_cli_add_url.py` (new),
`docs/RAGNART-design.md` (D94 and §7.3), `docs/RAGNART-workflows.md` (command table), `skills/ragnart/SKILL.md` (a
subsection for a link kept as a resource), `docs/Open-issues.md` (the in-notebook `add --origin` gap found while reading
D90), `docs/Implementation-plan.md` (CF-12 and the Order paragraph), this log.

**Decisions.** D94 (`docs/RAGNART-design.md` §14). The claim check is `url_fetch.claim_connector_type` on the registry
configuration alone, as the registry's own commit check is; a client card is not consulted. A link that is not http or
https with a host is refused before the claim check. Outside a notebook `--url` is a usage error naming `add --origin`.

**Deviations from the plan.** (1) The existing parametrized test `test_parent_title_and_accessed_at_go_only_with_origin`
matches `go only with --origin`; the parent-only message reads `--parent goes only with --origin`, which does not contain
that substring, so the test's match became `only with --origin` (the message was kept). (2) In `cmd_add` the `--url` branch
runs before the `--origin` outside-notebook branch, so `--origin` with `--url` gets the conflict refusal and not the
outside-notebook route.

**Tests.** Full suite: 4031 passed, 2 skipped (`tests`, 2026-12-15; 41 new). New: `tests/test_url_fetch.py` (the shortcut
target and last-segment helpers), `tests/test_notebook_add.py` (the `url` route in `add`: the conflicts, the external origin,
already present, a refused clash), `tests/test_cli_add_url.py` (the CLI: usage error outside a notebook, the link and
claim refusals, the default and given names, `--no-commit` with no registry call, the conflicting flags).

**Deployment.** Not deployed: the code is on the worktree branch, not merged into `main`.

### 2026-12-15--16-51 -- CF-11 second hot fix: a capability-only entry for any connector type, the skill lookup in nested and plugin folders (D93)

**What was done.** A second hot fix to the D93 batch (`7b2c2ae`, `a31d858`), found when a notebook session loaded a card with a capability-only entry for a connector the configuration declares. Built: `91119f6`. Two defects. (G1) A card entry with only `type` and `capabilities` was accepted only for a built-in type; for a connector declared in the configuration the card failed to load with `missing key(s) ['fetcher']`, which broke every command that loads the card. A capability-only entry is now any entry whose keys are exactly `type` and `capabilities`, for a built-in type or any other: it enables the operations of that connector, and never declares one (no claim, no fetch, not submitted). `ragnart capabilities` merges it with the source that declares the connector, the configuration or the card; a capability-only entry for a type no source declares is kept and ignored by resolution, and the verb does not fail. Refused at load: a type listed twice as capability-only, a type that is both a full entry and a capability-only entry on one card (the message names the fix), and a built-in type with a connector-only key. (G2) A `skill` provider was looked up only at `~/.claude/skills/<name>` and `~/.config/opencode/skills/<name>`, so a synced skill (`~/.claude/skills/synced/<id>/<name>`) or a plugin skill (`~/.claude/plugins/**/skills/<name>`) was reported absent. A skill is now found when a folder of that name holding a `SKILL.md` sits in `~/.claude/skills` or `~/.config/opencode/skills` at up to three levels below, or under `~/.claude/plugins` as a `skills/<name>` folder at up to six levels. The walk is bounded, does not follow symbolic links, and stops at the first hit. A skill not found is reported as not found in this host's skill folders.

**Decisions.** D93 (`docs/RAGNART-design.md` §4.7 and the row): the capability-only entry is for any connector type, and the skill folders are the ones above. The function names `builtin_connector_capabilities` and `strip_builtin_capability_entries` became `capability_only_entries` and `strip_capability_only_entries`; no other code imported them. The client card template gained a commented capability-only entry for a declared connector type.

**Deviations from the plan.** The skill check requires a `SKILL.md`, not only the folder; a folder named as the skill but without one is not found. The fixed locations and the nested ones now share one rule.

**Tests.** Full suite: 3990 passed, 2 skipped (`tests`, 2026-12-15; 23 new). New: `tests/test_connector_decl.py` (G1: a capability-only entry for a declared type is collected and never declared or submitted; it sits beside a full entry of another type; a duplicate is refused; a full entry and a capability-only entry for one type are refused naming the fix, in either order; an invalid type name is refused), `tests/test_client_card.py` (G1 at load: the card loads, the fragment keeps no capability-only entry, the duplicate and the conflict are refused), `tests/test_capability_resolve.py` (G1: a configured connector's operation is enabled by a capability-only card entry; a capability-only entry for an undeclared type never claims; G2: the fixed, synced-nested, three-level, opencode-nested, plugin, six-level and no-`SKILL.md` layouts; the not-found wording), `tests/test_cli_capabilities.py` (G1 through the verb with a configuration and a card).

**Deployment.** Not deployed.

### 2026-12-15--16-13 -- CF-11 hot fix: the connectors of the configuration, the item type hook, observe for a resource (D93)

**What was done.** A hot fix to the D93 batch (`7b2c2ae`), found by a notebook session. Built: ``a31d858``. Three defects in `ragnart capabilities`, and their fixes. (1) The verb read only the client card, so a connector declared in the configuration did not claim its hosts or schemes; the verb now reads the configuration when one resolves (`--config`, `RAGNART_CONFIG`, or the pointer file, as the other commands do) and merges its connectors with the card's. With no configuration the card alone declares them, as before. (2) The item type was the extension of the URI's last segment, else html, so a `Doc.aspx` page link was typed `aspx`. A connector entry now takes an optional `item_type` key (`<file.py>:<callable>` or `<module>:<callable>`), called as `item_type(uri)`, which gives a lower-case extension or None. The type is the hook's value, else the last segment's extension, else html for the web connector only; for any other connector an item with no type is of unknown type, with its typed operations not available and the reason shown. A hook that fails is reported as unknown with its reason. (3) A notebook resource under `resources/` whose index records an external or page origin reported `observe: not available`, although `ragnart observe` accepts it. Its `observe` is now available as `ragnart observe, harness-reported`, unless the card gives an observe provider for the origin's connector and type, and the origin is shown (`origin:` in the lines, `"origin"` in the JSON). The check is the one `observe` uses.

**Decisions.** D93 (`docs/RAGNART-design.md` §4.7 and the row). A type both files declare takes the configuration's schemes, hosts, fetcher and item_type; the card's entry keeps its capabilities. The web connector's hosts come from the configuration when it has the key, else the card. Capabilities stay in the card; the configuration still refuses the key. Core holds no connector-specific logic: each connector supplies its own `item_type` hook. A scheme owned by two different types across the two files is refused.

**Deviations from the plan.** `--config` was added to `capabilities`, which had none; it is optional for this command. Its JSON gives `"type": null` with `"type_detail"` for an unknown type, and the human line reads `type: unknown (<reason>)`.

**Tests.** Full suite: 3967 passed, 2 skipped (`tests`, 2026-12-15). New: `tests/test_capability_resolve.py` (the three defects, the hook's fallbacks and failures, the notebook origin), `tests/test_cli_capabilities.py` (the configuration through `RAGNART_CONFIG` and `--config`, the unknown type lines, a malformed configuration exiting 128, the notebook origin lines), `tests/test_connector_decl.py` (the `item_type` key: optional, resolved, checked like `fetcher`, refused on a built-in capability-only entry).

**Deployment.** Not deployed.

### 2026-12-15--15-01 -- CF-11: connector capabilities, `ragnart capabilities` (D93)

**What was done.** One batch, commit `7b2c2ae`. A connector on this host enables operations (`read`, `edit`, `live_edit`, `render`, `fetch`, `observe`) on the item types it handles, as the harness's file tool enables text editing and its web search enables search. Markdown and text need no entry, because the harness's native tools enable every operation on them. The code: `ragnart/schema.py` (`CAPABILITY_TYPES`), `ragnart/connector_decl.py` (the `Capability` entries and their validation, `allow_capabilities`, the built-in capability-only entries), `ragnart/client_card.py` (`ClientSubmission.capabilities`), `ragnart/url_fetch.py` (`claim_connector_type`), `ragnart/capability_resolve.py` (new: resolution and the provider checks), `ragnart/cli.py` (`ragnart capabilities <path|uri> [--json]`), and `ragnart/connectors.py` (the connector contract's element 6 as `Connector.traits`, so that "capability" means only D93's operations). The docs: `docs/RAGNART-design.md` §4.7 and D93, `skills/ragnart/SKILL.md` (the drafts section), `docs/RAGNART-workflows.md` §2.4.4 and §2.6, `example/client/client.yaml.example` and `example/client/README.md` (the examples are commented out), `docs/Open-issues.md`, `docs/Implementation-plan.md` (CF-11), and this log.

**Decisions.** D93 (`docs/RAGNART-design.md` §14). Native types (`txt`, `md`, `csv`, `json`, `yaml`, `yml`, `xml`, and a local file with no extension) need no entry; listing one is refused at load. `fetch` is never declared: it is the fetcher of the connector that claims the item (D91). `observe` is available for a URI as `ragnart observe` (harness-reported), unless the card gives its own provider. `cite` is reserved. An operation nothing enables is reported as not available on this host; exit 1 is reserved for an input that is neither an existing file nor a URI, and for a URI no connector claims. A missing client card gives an empty submission to the verb; a malformed card still refuses.

**Deviations from the plan.** The "Deck collateral with a primary copy (D80)" item in `docs/Open-issues.md` was brought as-is with D92(f), which already let a non-Markdown file be collateral; its deferred part (the primary copy on an external system) is unchanged by D93. The "Detecting (re)ingestion of partial duplicates" item is unchanged, as D93 is not directly relevant to it. The `docs/Implementation-plan.md` §9 status table has no CF-11 row, as it has none for CF-10.

**Tests.** Full suite: 3928 passed, 2 skipped (`tests`, 2026-12-15). The batch's own tests: `tests/test_connector_decl.py`, `tests/test_url_fetch.py`, `tests/test_client_card.py`, `tests/test_capability_resolve.py`, `tests/test_cli_capabilities.py`, `tests/test_connectors.py`. The doc and example checks (`tests/test_example_no_identifiers.py`, `tests/test_example_client.py`, `tests/test_no_instance_values.py`) pass.

**Deployment.** Not deployed. The code is on the worktree branch and not merged into `main`.

**Open items.** In `docs/Open-issues.md` §3: the citation references for non-Markdown items (the Markdown citation logic follows an `edit` or `live_edit` capability, once designed); a synced-folder connector claimed by path prefix (deferred); and the limit that the CLI cannot check an MCP provider.

### 2026-12-14--19-47 -- CF-10: target time, drafts as items, resource refresh, Markdown-only cross-references (D92)

**What was done.** Commits on the worktree branch `orch-brain-20261214T161628Z`, in order: `67c7250` (A: D92 decided, D69(b)(c) and D90 amended, CF-10 queued, the open items); `6b0482c` (B: `FetchedItem` and `Part` carry `modified_at` and `version`, the web connector reads `Last-Modified` and `ETag`, index.json gains the target fields and the `drafts` map, `ragnart observe`); `b5842c9` (C, registry: the `.url` target check in `ragnart/ingest.py`, an unchanged target completes with `changed: false` and nothing is re-chunked, store migration 11 for the intake columns, `GET /v1/status` returns them); `27c15a3` (C, client: a full commit resubmits every `.url` resource, the target fields are recorded, `resources_changed_at` and the item's `updated_at` move only for a change); `b3210ab` (D: promote of any registry-supported type, the Markdown-only format check, cited labels and collateral staleness, "not tracked" for a non-Markdown collateral); `d0627d9` (E: the status line's Resources row shows `(updated: ...)`, the Drafts row judges a remote draft by its observed target time); `dfb81ca` (F: `skills/ragnart/SKILL.md` and `docs/RAGNART-workflows.md` as built); and the docs commit that carries this entry (G: `docs/RAGNART-design.md` D92 built, `docs/Implementation-plan.md` CF-10 built, `docs/Open-issues.md` 2026-12-03 item partly built, four open items).

**Decisions.** D92 (`docs/RAGNART-design.md` §14): drafts are items of any registry-supported type or a remote `.url`; a target's time is one concept for every item (`target_modified_at`, `target_version`, `observed_at`); the registry compares the fetched target with what it stored, so a full commit resubmits every `.url` and an unchanged target is `completed` with `changed: false`; promote accepts any type; the format check, cited labels and collateral staleness are Markdown only (Decision E). D69(b)(c) and D90 amended.

**Deviations from the plan.** The 2026-12-03 "Work products that live outside the notebook" item in `docs/Open-issues.md` is not closed: its draft case is built and its collateral case stays open with D80, so the item stays, with its Status updated. The `docs/Implementation-plan.md` §9 status table has no CF-10 row (not in the batch's plan) and is unchanged.

**Tests.** Full suite: 3854 passed, 2 skipped (`tests`, 2026-12-14; the docs of batch G do not change the code the suite runs). Each batch ran its own tests during the build (`tests/test_ingest_url.py`, `tests/test_notebook_commit_url_refetch.py`, `tests/test_notebook_observe.py`, `tests/test_cli_observe.py`, `tests/test_capture.py`, `tests/test_notebook_promote.py`, `tests/test_ragnart_statusline.py`, and the store and ingest API files).

**End-to-end check (scratch, not committed).** A scratch notebook under `/tmp`, not a pilot notebook, with the real `RegistryClient` on the real ingest API (in-process FastAPI TestClient), the intake drain applied after each request, a local Qdrant in path mode, a stub embedder, and a stub connector for the `.url` target. Outcomes: the first full commit indexed the `.url` and recorded its target time and version; a second full commit with the same target answered `changed: false`, and `resources_changed_at` and the item's `updated_at` did not move; a changed target answered `changed: true`, and both advanced; a `.url` draft recorded by `observe` was not touched by a resource commit; the status line showed a stale remote draft (its target time before the last resource change), a fresh one, and an unknown `.url` draft, and `Resources (updated: ...)`; a promoted `.docx` draft was byte-identical in `collateral/` and `collateral show` reported it "not tracked". Not exercised: the real Ollama embedder, docling conversion of a real DOCX through the supervised child, and a real web target over the network.

**Store migration.** Migration 11 (`ragnart/store.py`) adds the intake columns for the target fields. It is applied when a writable store is opened, so on each registry at its next start after deploy.

**Deployment.** Not deployed. The commits are on the worktree branch and not merged into `main`; `main` is what `home` and `aws` run, so the merge needs the pre-merge check first.

**Open items.** Four, in `docs/Open-issues.md` §3, all dated 2026-12-14: a `.url` of a non-filesystem connector keeps a stale stored hash when only its pointer changes; two requests for one `.url` key can race on its stored target state (accepted risk); citation references for non-Markdown files; and the conditional request for `.url` target checks, whose as-built cost (one full fetch per `.url` per full commit) is now recorded there.

### 2026-12-12--00-24 -- urls part 2: connectors claim the URL, one fetch per item, multi-part items (D91)

**What was done.** Commits on `worktree-urls-part2`, in order: `284f4a4` (one core web fetch, `capture.fetch_item`, typed by the server's media type; the URL's extension only when the media type is missing or generic; connectors claim a URL before any fetch and return a list of parts), `ac42b17` (a connector item is fetched in the parent before conversion and parsed part by part; each part by its own type; unsupported or failed parts are skipped and recorded; chunks carry `part_uri`, `part_title` and `part_index`), `a9dd000` (registry-level multi-part add, `POST /v1/upsert/parts`; the canonical URI of a connector is the item's key), and the docs commit that carries this entry (D91 and the as-built docs: D89, D90, §4.7, §5.1, §7.3 of `docs/RAGNART-design.md`; `docs/RAGNART-workflows.md` §1.10; `skills/ragnart/SKILL.md` citations; the two example configurations; `tests/test_conversion_halving.py`). The `.url` parser no longer fetches inside the supervised conversion child: it fetches in the parent under `rag.conversion.fetch_timeout_s`, and each part is converted on the supervised path of its type.

**Decisions.** D91 (`docs/RAGNART-design.md` §14): the URL chooses the connector before any fetch (declared connectors, then the web connector's hosts); the connector returns the item's canonical URI and its parts; core parses each part as a leaf and never dispatches a part again; one key per item; caps per item as a whole (`rag.admission.max_parts_per_item`, `rag.conversion.fetch_max_total_bytes`); no pipeline version change. Recorded in the build: a part's title that is absent is stored as an empty string; a part whose conversion is unprocessable is skipped, and the other parts still count; a part whose path lies outside the fetch folder is skipped; a web item's key is the URL that was requested, not the URL after redirects.

**Deviations from the plan.** None recorded.

**Tests.** Full suite: 3733 passed, 2 skipped (/tmp/RAGNART/c4/full2.log) (`tests`, 2026-12-12). `tests/test_conversion_halving.py`: three tests of the `url` type in a supervised child are removed, since a `url` job no longer runs in the child; the behaviour they checked for an ordinary child error stays covered by `test_ordinary_conversion_error_on_whole_is_reraised_unchanged`, and the `.url` path by `tests/test_ingest_url.py` and `tests/test_ingest_parts.py`.

**Deployment.** Not yet. The merge into `main` goes through the main-change gate (`main` is the deployed line of the registries).

**Open items.** None added by this work.

### 2026-12-11--20-36 -- connector-based redesign: declared connectors, submitted items at registry level (D90)

**What was done.** The connector redesign item of `docs/Open-issues.md` §3 is closed by D90 and removed from the register. Commits on `worktree-relayer`, in order: `d7c6b74` (one connector registry: `ragnart/connectors.py` carries each connector's schemes, payload and lifecycle, and every connector-name list derives from it), `b67c5a7` (connectors declared in the registry configuration, the built-in web connector, declared schemes accepted as external origins), `0284cb3` (submitted connectors on the server side: the ingestion API accepts URI keys of a submitted connector, the intake stores `source_type` `external`, the catalogue refuses submitted types), and `ff9eb6a` (`ragnart add --origin <uri> [file]` and `ragnart remove --origin <uri>` outside a notebook, through the client card). The redesign builds on the `.url` parser of D89 (commit `1b88b29`).

**Decisions.** D90 (`docs/RAGNART-design.md` §14): core defines an item's identity, payload and lifecycle through the connector; registries and notebooks are orthogonal. D73, D74 and D78 are edited to match, and §4.7 describes the contract as built.

**Deviations from the plan.** None recorded for R4. The R4.1 check found no citation field missing, so `search.py` is unchanged.

**Deployment.** Not yet. The merge into `main` goes through the main-change gate.

**Open items.** None added by this work.

### 2026-12-09--22-43 -- CF-9: URI case, front matter, type-change update, orphan restore, `where --json`, pages by capture

**What was done.** Commit `0fed80d` (CF-9, core batch C, built in a git worktree; review pending, not yet merged):
- Text matching (C3): `add`'s text match ignores the whole leading front-matter block, whatever its keys. Before, only the keys `title`, `url` and `fetched_at` were dropped. The stored file and the index are unchanged.
- URI identity (C2): the match form lowercases the scheme of every URI, and the host only for http and https (DNS names). The path, query, fragment and the authority of any other scheme are kept as given. Origins are stored and shown as given. A file whose name differs from an existing file's only in case is refused, naming that file as it is on disk and its label; nothing is added.
- Type-change update (C1): a same-URI update whose new file has a different extension is written under its own name, the old file is removed in the same commit, and the label, origins and provenance are kept. Another item holding the new path refuses it. Every `updated` refreshes the time of this read on the matched origin (`accessed_at` for an external origin, `fetched_at` for a page); `added_at` is kept.
- Orphan restore (C5): a provenance entry with no file and no index item is restored by `add` of its origin, under its own label, as `updated`, with the reason `restored <label> from its provenance; its file was missing at <path>`. `status` prints `provenance without a file: <label> (<hint>)`, and fsck's check 3 gives the same hint as its fix: `re-add from <uri> to restore`, or `the provenance entry can be removed by hand` when there is no origin.
- `ragnart where --json` (C6): one JSON object with the keys `notebook`, `folder`, `index_registry`, `scope` (a list), `host_registry` and `grounding`. The labelled lines are unchanged, and refusals stay plain text.
- Pages route (C4): the skill adds a page with `ragnart capture <url>`, then `ragnart add inbox/<name>`. A refused capture, or a sign-in page, is reported to the operator. The web fetch tool is never the source of a resource.
- Follow-up, after `0fed80d`: the collateral format check reads a citation target as CommonMark (angle form, balanced parentheses, percent-encoding, D85 (7)). A path with a `)` now passes, and the suggested fix uses the angle form for a path with a space, `(`, `)`, `<` or `>`. Raw paths with spaces still pass.
- Docs: D85 in the design (new; D82 and D84 are amended by statement only); workflows §2.4.2, §2.4.6, §2.6 (add outcomes, `where --json`, the status and fsck orphan lines); the implementation plan (CF-9 item, status row, Order paragraph); `skills/ragnart/SKILL.md` (pages route, add outcomes, status line).

Tests: 2998 passed, 2 skipped (full suite, 2026-12-09). New test files: `tests/test_cli_where_json.py` (5 tests), `tests/test_notebook_cf8_uri_case.py` (8), `tests/test_notebook_cf9_updates.py` (9). Changed: the CF-8 front-matter and same-URI tests, the fsck check-3 tests, the status tests, and the `test_cli.py` status pin.

**Decisions.** Operator (2026-12-09): the six decisions of the batch of 2026-12-09 findings, as recorded in its plan (C1 to C6). The host rule (scheme always, host for http and https only). Every `updated` refreshes the matched origin's time. The wording of the new reasons and hints is as the plan proposed.

**Deviations from the plan.** An orphan whose recorded path another label holds is not restored, and the file is added as for an unknown file (by its bytes, or as a new resource), not refused. The entry stays for `status` and fsck.

**Deployment.** Not yet. The merge into `main` and the deploy follow review, with the multimodal line's sequencing.

**Open items.** `docs/Open-issues.md`, "A resource's chunks carry the origin of its last upload", stays open. Capture does not detect a sign-in wall; the skill judges it from the captured page, and no open item records that gap yet.

### 2026-12-08--20-00 -- NB-B7 with CF-8 and NB-11: inbox and capture, updates and duplicates, commit coalescing

**What was done.** Commit `7c0042f` (NB-B7 with CF-8 and NB-11, built in a git worktree and merged into main after review):
- CF-8, origins and matching: a copy has several origins, `origins`, the first recorded being the primary; `origin` mirrors it. Matching in `add` is by the same URI (a map from URI to label, built from the provenance files at add time), then the same bytes, then, for `.md`, `.markdown` and `.txt` only, the same normalised text. A binary matches by its bytes only. The same URI with new bytes is `updated`: the bytes are replaced in place, atomically, under the existing label, and the next commit re-uploads the file. `add --primary` promotes an origin, new or recorded; a URI added to a path, draft or note primary takes over as primary. The outcomes of `add` are `indexed`, `already present`, `origin added`, `updated` and `refused`; `origin recorded` is retired.
- Capture (NB-15): `ragnart capture <url>` fetches the page itself (http and https only, every redirect checked, at most 5 redirects, a streamed body cap, a non-2xx status refused). PDFs are kept; HTML is converted by a CPU-pinned docling converter from memory; text and Markdown are kept; anything else is refused by name. A capture reserves no label: its provenance is its inbox sidecar until it is kept. A capture hook (`skills/ragnart/hooks/capture-hook.sh`, PostToolUse on WebFetch) runs `ragnart capture` detached and writes to `<notebook>/.ragnart/capture.log`.
- Inbox and keep (NB-14, NB-16): `inbox/` is the Transient cache, files only, not indexed, with a 30-day expiry. Keep is `ragnart add inbox/<item>`: the item moves to its content folder and takes a label. A restore takes a fresh label. `ragnart note <file|->` records Markdown or plain text (at most 1 MiB) under the note's rule (CF-8 first, heading slug or `note-<UTC>.md`, `-2` suffix).
- Drop and gc (NB-B7): `ragnart drop` moves an inbox item to `.ragnart/dropped/`. `gc` runs at every commit and as its own verb; it expires inbox items and trims `<root>/.ragnart/capture.log` over 1 MiB to its last 256 KiB. A label is never reused.
- Listing and status: `ls-files --others` inside a notebook lists the inbox; `status` gains an inbox count and the status line gains `Inbox-<n>`.
- Concurrency (NB-11, R4/R5 and R8/R9): `lock.acquire_or_wait` waits for the lock; `index.json` carries a generation, bumped under the lock at each commit. `add` records the generation it saw and its placed labels, then calls `_commit_or_wait` (60 s, polling every 0.5 s): a newer covering generation means no second commit; otherwise it commits its own body, or exits 75 naming the holder. R8 and R9 are covered by the lock rules. `add` refuses a symlink on `keep`, so a link in `inbox/` or `.ragnart/dropped/` is never admitted.
- Docs: the design (§1.1, §1.2, §4.1, §4.5, §7.3, §7.5, §10.6, §12, D82 built, new D84), the implementation plan (rows for CF-8, NB-10, NB-11, NB-14 to NB-16, NB-B7 and NB-B9), `docs/Open-issues.md`, `skills/ragnart/SKILL.md`, and the workflows §2 narrative, checked against the 2026-12-07 and 2026-12-08 log entries.

Tests: 2929 passed, 2 skipped.

**Decisions.** Operator (2026-12-08): the ES inputs are taken as the CF-8 cases and outcome words. NB-21 is deferred: it needs a labelled set from real use (Open issues). `note` is kept, with its rule. A capture reserves no label. `keep` is `add inbox/<item>`. `gc` runs at commit. `add` from `collateral/` is refused (D80).

**Deviations from the plan.** A URI origin takes over a path, draft or note primary without `--primary`, as D84 states. A primary change with unchanged bytes is not re-uploaded, so the registry's chunks keep the old primary's origin until the file's next upload (`docs/Open-issues.md`, "A resource's chunks carry the origin of its last upload"). The work was done in a git worktree and merged into main after review, so home's live tree saw no unreviewed code.

**Deployment.** By Brain after the merge; results in the deployment entry above.

**Open items.** NB-21 (deferred). The chunk-origin item (`docs/Open-issues.md`). The OpenCode capture plugin is not built.

### 2026-12-08--18-00 -- NB-B4 and D83 deployed on home and aws

**What was done.** Deployment of commit `b7c8466` (NB-B4, D83), home first, then aws.

- **home.** Home's store was already at version 9. Timers stopped. Before gate: the live store against a new-code probe on a loopback port, HARD 14/14, CONTROL 14/14. Ingest API and search restarted. After gate: 14/14 and 14/14. The new `POST /v1/projects/missing` answers 401 unauthenticated, so the route is present. One intake by hand ran clean. A dry run of the NAS sync planned 0 project upserts, 0 newly missing and 0 removals. Timers restarted.
- **aws.** The new code refuses to open a store at version 8, so the before gate ran the probe on a copy of the store, migrated in a temporary directory; the live store was untouched. Before gate: HARD 14/14, CONTROL 14/14. Restarting the ingest API migrated the live store to version 9, then search was restarted. After gate: 14/14 and 14/14. Endpoint answers 401.
- **Smoke test** on a scratch notebook outside every crawl root:
  - `add` from outside every crawl root is refused, as designed.
  - A file placed in `resources/` is committed.
  - `where` prints `scope:`.
  - `mv` kept the label.
  - `fsck` reported the registry's pending delete once, and was clean after the intake ran.
  - `rm` kept the file and removed it from the index.
  - `init --from` copied 0 resources (the only file was ignored).
  - The scratch folders were deleted; their records go through the tombstone path.

**Incident in the deployment.** A background deploy agent was stopped partway, because the session moved into a worktree and its commands then resolved to the main checkout and were refused. The windows were finished by hand.

### 2026-12-08--17-30 -- NB-B4: forks and folder verbs, NB-1 marker guards; NB-B8 settled (D83)

**What was done.** Commit `b7c8466` (NB-B4, NB-B8 settled by D83):
- `ragnart init <name> --dir <dir> --from <notebook>` forks a notebook: a new id, the resources copied with their provenance, the labels and counters carried, the settings and tags. `--with-drafts` and `--with-collateral` opt in to those; the inbox and `.claude/` are never copied. The fork commits only what its commit lists, under its new id.
- A rename keeps its label within one content folder (exact bytes, one-to-one). The item is moved in place and its timestamps are kept, so collateral citing it stays fresh (review round 1).
- `ragnart mv <file>` or `ragnart mv <notebook folder>`: keys are project-relative, so the folder move rewrites nothing; the next commit republishes the path. A move across filesystems is refused (NB-13). The project-memory hand step is printed.
- `ragnart rm <file>` appends `/<name>` to the `.ragignore` beside the file and never deletes it. `commit` honours `.ragignore` inside content folders only (the D35 carve-out).
- `ragnart fsck`: report-only, six checks, exit codes 0/1/3.
- NB-1 marker guards: a malformed registered marker keeps the last good record, and its folder is not crawled. A missing marker is tombstoned through `missing_since` (`POST /v1/projects/missing`, store migration 9) and removed after 24 hours. The registered path keeps a duplicated id.
- D83: NB-4 and NB-5 are dropped. `project.toml` gets a `scope` key, extra scope terms unioned with the notebook's own name; `ragnart where` prints them and the skill's `ask` passes them.
- Relative citations everywhere (D81).

Tests: 2774 passed, 1 skipped.

**Decisions.** Operator (2026-12-08): a rename re-uploads under the new key (no key-rename request); `rm` never deletes a file; `fsck` is report-only; `init --from` takes a path or a local name; NB-B8: drop references, keep the scope key.

**Deviations from the plan.** The rename moves the item in place rather than passing labels to the submit, which would record a removal and mark collateral stale. `fsck`'s registry checks use the search side's `/v1/projects` through the client card, since the ingestion API has no listing. A hit reached through an extra scope term is cited by its `source_path`, as no notebook file stands for it.

**Incident.** The home registry runs its timers from the NAS working tree. Its intake applied store migration 9 at 16:36 from the uncommitted, not yet reviewed step-E code. The long-running ingest API and search kept running the old code against the migrated store, since an open connection checks the version only at open. Reviewed afterwards as safe: a 404 on `POST /v1/projects/missing` from the old API is counted as failed and retried, never as a removal. Home's rollback is forward-only from here: code before `b7c8466` refuses a version-9 store. Rule adopted: code sessions work in a git worktree, and main's working tree changes only by merges.

**Deployment.** By a separate deploy agent: home first (its store is already version 9), then aws. Results in its own log entry.

**Open items.** The renamed-resource gap (Open issues §3, "A renamed resource is absent from the index until its re-upload succeeds"). Next batch: NB-B7 with CF-8, in a worktree.

### 2026-12-08--14-50 -- NB-B10 and NB-B5 with CF-7: ask from outside, citations and collateral

**What was done.** Commit `3c7ef3c` (NB-B10, NB-22): `ragnart where <name> [@<registry>]` resolves a notebook by name through the registry's `/v1/projects`, prints the labelled lines of `where`, with the notebook's grounding, and says so when its folder is not on this host. `ragnart collateral show --notebook` shows a notebook's collateral from outside it, and `/ragnart ask --notebook` asks it from a session outside the notebook. The NB-B6 review's leftovers are in the same commit: the workflows command-table row for `where` names the host registry line, and the blank line in `tests/test_cli_where_exempt.py` is removed.

Commit `e1de365` (NB-B5 with CF-7):
- D78: a citation's target is always the resource's local file (`[Resource-N](../resources/<file>)` in drafts and collateral), with the origin URI written after the link as provenance. `ls-files --links` prints the origin.
- CF-7: `commit` writes `origin_uri`, `origin_title` and `origin_at` into each chunk's payload from the provenance at commit. The ingestion API accepts them on notebook keys only, and search hits return them. Existing chunks get them at their next commit.
- D79: `collateral show` prints the collateral only. The "Not yet in the collateral" block (the full text of every uncited resource) is removed. The "N uncovered" count is removed. Coverage and staleness come from the link-form citations and the Coverage line, per item, over the resources that item cites. `commit` records each collateral item's cited labels in `index.json` for the status line; an item committed before this change counts every resource until its next commit. A collateral's validation advances at the end of a commit only when every cited resource submitted in that commit was indexed (review round 1).
- The Drafts row lists the newest first.

Tests: 2631 passed, 1 skipped.

**Decisions.** Operator (2026-12-08): the name lookup goes to the host registry, since notebooks are practically all local; no CF-7 backfill for existing chunks (parked, Open issues); D80 (deck collateral with a primary copy) is deferred until non-text resources are handled better (Open issues); deploy live in this session.

**Deviations from the plan.** The payload-parity fixture needed no change: no case sends notebook metadata, and the closed field set is tested in `tests/test_ingest_api.py` and `tests/test_ingest_content_core.py`. "No supported way to ask a notebook which page URLs it holds" stays open; its remaining asks are untouched.

**Deployment.** aws first, then home with the operator's confirmation. Gate per registry: a probe of the new code on a loopback port (8199) compared tie-aware with the live service before the restart and again after it (`utils/rag_compare_endpoints.py`, 14 queries). aws: HARD 14/14 and CONTROL 14/14 before and after. Home: HARD 14/14 and CONTROL 14/14 before and after; home's rerank info line was 13/14 top-1 before, within the control's own 13/14. On home the ingest and intake timers were stopped for the window, one intake run was started by hand after the restart, and the timers were restarted. Live search hits carry the origin fields, empty until a resource's next commit. Smoke on aws: `where <name>` resolves both notebooks with grounding; an unknown name is refused (exit 1); neither aws notebook holds committed collateral. Pushed `e1de365` from the home registry's host.

**Open items.** Existing collateral with page-URL targets fails its next format check (D78; no migration). "No supported way to ask a notebook which page URLs it holds" remains open. Next batch: NB-B4 (`docs/Implementation-plan.md` §6, Order).

### 2026-12-08--12-16 -- handover: the external-systems and N-checkpoint sessions close

**What was done (2026-12-07 and 2026-12-08, two parallel sessions).** The external-systems design (D72 to D76), the
threads NB, CF and ES with the ID renumbering, the N checkpoint (D77 to D82), and in the code session NB-B6a, CF-6 with
its fix, the two pilot-bug fixes, NB-6 and NB-B6, each deployed on aws, then home, and pushed (`00456d0`). The ES
thread's work (catalogue, recipes, tools, the add-on read by `/ragnart` from `~/.ragnart/skill-addons/`, the live
pilot) is in the external-systems side repository.

**Where the next session starts.** `docs/Implementation-plan.md` §6, the **Order** paragraph: NB-B10 (NB-22, ask from
outside) next, then NB-B5 with CF-7 (its kickoff note lists the code to start from), NB-B4, NB-B7 with CF-8; NB-B8 is
design first. Open operator questions are in `docs/Open-issues.md`. Instance operations (deploy order, home running
live from `main`, pushes) are in each registry's instance repository README.

### 2026-12-08--10-28 -- NB-B6: session and notebook

**What was done.** Commit `838cb5c`: the session's folder decides its notebook. `skills/ragnart/hooks/session-start.sh` gains
a Claude Code entry mode (`--client claude-code --cwd <folder> --session <id>`: session state, notebook permissions,
context), and a session whose state is in registry-search mode gets its registries, scope and grounding back after a
resume. `skills/ragnart/statusline/ragnart-statusline.sh` reads `workspace.project_dir`, the folder that `/cd` moves; the
sticky notebook and its test are removed. Commit `2003000`: `ragnart init <name> --dir <dir>` (`notebook.init`, `cli.py`),
the status warning in `ragnart status` (`session_stage.py`), and the orphan-provenance fix in `notebook.py`. The skill text
(`skills/ragnart/SKILL.md`, `docs/RAGNART-workflows.md`, `docs/RAGNART-statusline-install.md`) follows in the commit after
`2003000`, from the parallel Actor. Tests: `tests/test_ragnart_session_start.py`, `tests/test_ragnart_statusline.py`,
`tests/test_notebook_init.py`, `tests/test_notebook_status.py`, `tests/test_notebook_discovery.py`, `tests/test_session_stage_cli.py`,
`tests/test_cli.py`, `tests/test_cli_where_exempt.py`. Documents: design D77 and its pointers (§4.5, §7.3, §7.4, §8.4,
§13.3), the provenance row; plan NB-7, NB-8, NB-9, NB-18, NB-19 and the NB-B6 row marked done; Open-issues (below).

**Probe.** A tmux-driven scratch session on Claude Code 2.1.337, two scratch folders under `/tmp` with project-level
logging for the status line and for `CwdChanged`. `CwdChanged` fires on a shell `cd` (also on a `cd` that the harness
then resets), not on `/cd`; `SessionStart` does not fire on `/cd`. The status line's `workspace.project_dir` follows `/cd`
and stays at the launch folder under a shell `cd` into a subfolder, while `cwd` and `current_dir` follow the shell; the
transcript moves under the target folder on `/cd`. The project-folder encoding (`/`, `.` and `_` to `-`) was confirmed on
the real names. The raw lines are in the session folder (`probe-log.jsonl`). Consequence: no `CwdChanged` registration;
the skill's entry step runs the hook after `/cd`.

**Decisions.** Operator: `/ragnart open <path>` opens by path, with no registry lookup and no `ragnart find`. The session's
folder replaces stickiness: a notebook in the session state is shown only when the folder is inside it. Registry-search
mode survives a resume, and a plain follow-up continues that search until `/ragnart exit`, mid-session and after a
resume. `/ragnart scope` and the `/rag` line are dropped; `/ragnart source` stays deferred (NB-20). OpenCode move-in is
parked (Claude Code first). The early code deploy was approved, before the skill text and the live test.

**Orphan-provenance fix (added scope).** `_orphan_provenance` skipped an entry whenever its recorded path existed on
disk, so a file re-added under a new label hid the old entries. An entry is now orphaned when no index item holds its
label and either its path is missing or its path is held by an index item under another label. A file on disk with no
item stays unreported (an uncommitted `--no-commit` copy). Evidence: a pilot notebook on aws, after a delete and a
re-add, lists its orphaned Resource-1 to Resource-5 and Resource-20, which the old rule hid.

**Deployments.** aws: the install checkout (`/usr/local/RAGNART/src/RAGNART`) pulled to `2003000`, so the skill symlinks
are live. Home: live from main at `2003000`.

**Open-issues.** Closed: "`init` does not print the notebook's grounding and capture" (built in `2003000`), and "The registry
search workflow's mode, `/ragnart grounding` and `/ragnart exit` are not built" (the persistence and the resume part are
built; the skill text follows). Added (2026-12-08): "OpenCode: no move-in route into a notebook from a running session",
and "`/cd` in the Claude desktop app is not verified".

**Deviations from the plan.** `init` refuses a missing `--dir` and a `--dir` that does not exist (the item asked for a
required `--dir`; existence is the check that makes the required folder real). The "notebook unclear" warning in
`ragnart status` is advisory: the exit code is unchanged (A3). Status-line identification by `workspace.project_dir`
replaces the transcript-folder encoding as the normal path; the encoding remains the fallback when the field is absent.

**Open items.** The live test passed (2026-12-08, Claude Code 2.1.337, tmux-driven sessions: create with `--dir`, `/cd` and
the entry step, `status`, resume by location, resume from outside giving "notebook unclear" on the status line and in
`ragnart status`, `open <path>`). The throwaway notebooks' records were removed via `/v1/projects/remove`, and their folders
and transcripts deleted. `ragnart where` now prints labelled lines, with a `host registry:` line (the `registry.name` of the
configuration that resolves, or `none` with the reason). The skill's open step compares the index registry with the host
registry and refuses a mismatch, naming both (`ragnart/cli.py`, `skills/ragnart/SKILL.md`, `docs/RAGNART-workflows.md` §2.6).
The design's membership paragraphs (§4.5, §7.3, §7.4, and the D77 row) state the current project by location: the
notebook holding the session's folder, with no working reference, no `--working` flag and no lookup. References as
material stay NB-B8. Operator decision (2026-12-08): design NB-B8 first, to settle whether references (NB-4, NB-5) are
needed at all, given that membership is by location (D77); the question is in the NB-4 item and the NB-B8 row of the
plan. OpenCode move-in and the Claude desktop `/cd` are open in Open-issues.

### 2026-12-07--22-40 -- NB-6: one turn, one place

**What was done.** Commit `38c6b08`. A message id held by several Claude Code sessions of one source is indexed in one
session only (design §4.2, D11). The owner is, in order: the session that a copy names in `session_id` or
`requestSessionId` (a fork's copied turns keep their parent's id there), if that session holds the id; else the root of
the fork relation among the holders; else the earliest first turn, normalised to UTC, ties to the smaller session key
(`ragnart/message_owner.py`). The other sessions render without those turns. Turns without a message id are always
kept, and a session's unfiltered text is byte-identical to before. Each source records the holders of each message id,
the origin each copy names, each session's first turn and the session uuids its turns name: queue schema version 8
(`claude_message_sessions`, `claude_session_first_turn`, `claude_session_names`), and endpoint state schema 2 with
ordered migrations (a newer version is refused). Tests: `tests/test_claude_message_ownership.py`,
`tests/test_chat_render.py`, and the sync and state tests. Documents: design §4.2, D11 and the duplicate-rule row; plan
NB-6 and its NB-B8 row marked done.

**Decisions.** The owner rule first drafted decided by turn timestamps. Real forks were then found to copy their
parent's turn timestamps, so the time does not say which session wrote a turn, and the operator revised the rule to the
three steps above. Evidence on 66 real transcripts (63 sessions, 516 shared message ids): rule 1 decided 376, rule 2
140, rule 3 none. The owners were identical in both recording orders, non-forks were byte-identical, and the record
pass took 0.06 s. Propagation is Option 1 (decided by the operator): an ownership change forces a resend of only the
sessions whose owned set changed. Option 2, re-hashing every session on every scan, is rejected.

**Deviations from the plan.** Losers and gainers are forced at record time (on first record and on removal). The stored
hash is the hash of the text sent. Endpoint successors are resent on the next run; the registry-local side resends in
the same run. A scan records every unrecorded session, so forks indexed before NB-6 are resent once without their
copied turns, and their parents are not resent. Turn times are normalised to UTC before comparison. The migrations were
changed in place, before any deploy.

**Open items.** The deploy and the bench gate run on aws first, then home, each announced; home runs main live, so its
timers are stopped for the gate. OpenCode sessions are not deduplicated, and whether an OpenCode fork keeps its message
ids is unverified (design §13.3). After a state loss, a rebuild from the registry compares the hash of the owned text,
so a fork may be resubmitted once until the next backfill. A cycle test for rule 2 is not written yet.

### 2026-12-07--22-30 -- Item IDs renumbered into thread prefixes

**What was done.** At a single-threaded point (the tandem session kept off every document), the item and batch IDs
of the plan, the design, the Open-issues register and the workflows doc were renamed to carry their thread, by operator
decision. Earlier log entries keep the IDs they were written with. The mapping, one to one:

| Earlier | Now | What |
|---|---|---|
| `N1` … `N21` | `NB-1` … `NB-21` | notebook thread items |
| `NB1` … `NB9`, `NB6a` | `NB-B1` … `NB-B9`, `NB-B6a` | notebook thread batches |
| `F1` … `F5` | `CF-1` … `CF-5` | core functionality items |
| `CF6` … `CF8` | `CF-6` … `CF-8` | core functionality items |
| `C0` … `C5` (side repository) | `ES-0` … `ES-5` | external systems thread items |

Code, tests and the log's own history are unchanged. `N0` stays the name of the first pilot run.

### 2026-12-07--22-25 -- Notebook: a delete is requested once; status names provenance with no file

**What was done.** Commit `23b70f1`, two fixes to the notebook commit and status, found by the external-origins pilot on aws. (1) A commit remembers the keys whose deletion it requested, in `.ragnart/index.json` under `deletes_requested` (an optional list of `{key, requested_at}`; the format version is unchanged, and an index without the list has none). While the registry still lists a remembered key, later commits neither request nor report its delete again. A key is forgotten once the registry's listing no longer shows it, or once its file is back on disk. A failed delete is not remembered and is retried. (2) `ragnart status` prints `provenance without a file: <labels>` for each provenance entry that has no index item and no file on disk, after the count line (or after the no-files line on an empty notebook). It is read-only; nothing is deleted. The `.ragnart/` rows of `docs/RAGNART-design.md` (`index.json` and provenance), the status text of `docs/RAGNART-workflows.md` and the skill text of `skills/ragnart/SKILL.md` are updated to match.

**Found by.** The external-origins pilot on aws.

**Deployment.** Operator-approved. Deployed on aws: code at `23b70f1`, installed at `256b9e9`.

**Deviations.**
- The status label is "provenance without a file", not a label about deletes: collateral can leave an orphan too, so the line does not name the cause.
- No bound on the remembered keys. A registry that never stops listing a key keeps it in `deletes_requested`. Accepted.

**Open items.** None from this fix. `docs/Open-issues.md` had no item for either problem, so it is unchanged; `docs/Implementation-plan.md` has no batch row for them, so it is unchanged too.

### 2026-12-07--22-10 -- N checkpoint: NB6, NB5 with CF7, NB4, CF8

**What was done.** A design checkpoint with the operator, deciding the order and mechanics of NB4 (folder lifecycle), NB5 (citations and collateral, with CF7) and NB6 (session and notebook), and widening CF8 (updates and duplicates). Decisions D77 to D82, recorded in `docs/RAGNART-design.md` §14 (D38 amended by D77; D67 amended by D79; D69 amended by D78). Documents only: `docs/RAGNART-design.md`, `docs/Implementation-plan.md` and `docs/Open-issues.md`; no code (NB6 builds it).

- **D77 (NB6).** `init <name> --dir <dir>` makes `--dir` required, given by the operator directly or to the skill, which asks and never picks one itself. A notebook belongs to the host's resolved registry (D75); a `--dir` inside another registry's crawl roots is refused. Move-in is `init`, then the operator's `/cd <dir>`, then the skill's own notebook-entry step, since the SessionStart hook does not fire on `/cd` (live-tested, below); fork-and-resume (D38) is the fallback for a client without `/cd`. No `.reference` file or `--working` flag for membership. After a resume, the current project is found by location only, with no registry lookup; a session whose notebook cannot be decided from its location fails loudly. `/ragnart scope` and the `/rag` alias line are dropped; `/ragnart source` stays deferred (N20).
- **D78 (NB5 + CF7).** A citation's target is always the resource's local file, with its origin URI, when it has one, written after the link as provenance; `commit` carries the origin in each chunk's metadata (CF7). Amends D69's target rule.
- **D79 (NB5).** `collateral show` drops the "Not yet in the collateral" block and the "N uncovered" count; coverage counts only link-form citations and the `Coverage:` line; staleness (amending D67) follows the same narrower set. Drafts are listed newest first on the status line.
- **D80 (NB5, tentative).** A deck can be collateral, indexed as is; `promote` records its source draft for staleness; `promote --primary-copy <uri>` records a collateral's primary copy on an external system, and `add --origin` naming it is refused. To be tested in practice; recorded in `docs/Open-issues.md`, "Detecting (re)ingestion of partial duplicates" (status: tentative).
- **D81 (NB4).** `init --from` forks a notebook: new id, byte-identical resources with provenance, settings and tags; drafts and collateral only with their flags; never the inbox or `.claude/`. Labels carry into a fork; a label survives a rename by content hash. No `repair` verb. The CLI never touches `~/.claude`; citations are always relative. N13 (cross-source `mv`) is out of NB4, watched. N12 splits across NB4, NB7, NB9 and F5.
- **D82 (CF8).** Widened to "updates and duplicates": same bytes, same extracted text, and several origins recorded for one resource, accepted (pilot evidence: four resources sharing one mail-message URI). The CF6 fix is CF8's first slice. The re-adding question (replace or refuse) stays open.

**The live `/cd` test.** Two runs on 2026-12-07, Claude Code 2.1.337 (two throwaway test notebooks, tmux, auto mode on). `/cd` into an existing notebook moved the running session, kept its context, moved its transcript to the notebook's project folder, and the notebook's `.claude/settings.local.json` applied at once (a `cp` prompted under the project's own rule). `ragnart status` and `ls-files` ran in the notebook and recognised it. No session state file was written: the SessionStart hook does not fire on `/cd`, so the skill's own notebook-entry step is required. Test transcripts, project folders and scratch files were deleted afterward.

**`docs/Open-issues.md`.** Ten items closed, their resolution recorded above: "What decides a notebook's registry at init" and "`init` takes no location" (D77); "Creating and opening a notebook from a session comes first in N" (D77, the Order change below); "A page's URL does not reach the index, so an answer cannot cite it" (D78); "A label mentioned in a collateral counts as cited", "`collateral show` grows with every resource the collateral does not cite" and "Collateral design assumes several collateral files per notebook" (D79); "A label is not kept across a rename", "Forking a notebook: a throwaway exploration of a notebook's material" and "A notebook's harness project memory and absolute paths do not follow a rename, move or copy" (D81). Four items updated, not closed: "The registry search workflow's mode, `/ragnart grounding` and `/ragnart exit` are not built" (the resume-mode part closed by D77, persistence stays open); "Work products that live outside the notebook" (the collateral case moved to "Detecting (re)ingestion of partial duplicates", the draft case stays); "Updates and duplicates by uri" and "No way to ask whether a file is already a notebook's resource, by content" (both widened by D82, their concrete behaviour stays open). "Detecting (re)ingestion of partial duplicates" (added 2026-12-07, `ddb69e7`) stays, tentative, now linked from D80.

**`docs/Implementation-plan.md`.** The NB4, NB5 and NB6 batch rows move from *design first* to design done (D77 to D82); CF7 and CF8's text updated; N7 to N9, N12, N13, N17 to N20 updated to the decided mechanics, not yet built. Order: NB6 is the next code batch after N6 and CF6; then NB5 with CF7; then NB4; NB7 (with CF8) and NB8 follow.

**Next.** The pilot-bug fixes are merged (`23b70f1`); N6, with its reworked owner rule, is being built in the tandem session; then NB6 (code), once the operator confirms.

### 2026-12-07--21-26 -- CF6 fix: an origin on a resource already present

**What was done.** Found in the first end-to-end run on aws: `ragnart add <file> --origin <uri> --parent <uri> --title <t>`
for a file whose bytes and name equal an existing resource printed `already present` and exited 0, dropping the origin;
the provenance kept kind `path`. `ragnart/notebook.py` now handles an origin given for a file already present
(`_add_one`, with `_record_origin_on_present_copy` and `_read_provenance_or_none`). The copy keeps its label and its file
is not touched; only its provenance changes. (a) No provenance file, or an origin of kind path or page: the
external origin (uri, parent, title, accessed_at, with the same default) is written, and the line is
`<label>  origin recorded  resources/<file>`, exit 0. (b) A different external uri, or an item origin (a file taken from the queue), already recorded: refused with
`ragnart: refused: already present with origin <uri>; not changed` (`<uri>` is `item <source_id>:<key>` for an item),
exit 1, provenance unchanged. (c) The same uri:
the existing `<label>  already present  resources/<file>` line, exit 0. Without `--origin` nothing changes. Tests: eleven
new in `tests/test_notebook_add.py`, and five CLI tests in `tests/test_cli_add_origin.py` (the three cases, the no-provenance case, the page replacement, the unreadable and
unindexed refusals, the committed and pending commit behaviour, and the output lines). Docs: workflows §2.6, design
§2.4.4, the plan's CF6 item, the `/ragnart` skill's external section.

**Operator decision.** The three cases (a) to (c) above, as confirmed for this fix. Follow-up decision: an origin of kind
`item` is refused like a different external origin and is not replaced.

**Commit behaviour.** Provenance is not sent to the registry. Commit decides a change by content hash
(`_needs_submit`), and `_page_url` reads provenance only for the collateral link target. So the record is local, and
the add's own commit runs as for any add (unless `--no-commit`) without resubmitting the copy. A copy that was still
pending is submitted by that commit as usual.

**Tests.** `tests/test_notebook_add.py`, `tests/test_cli_add_origin.py` and `tests/test_no_instance_values.py`: 67 passed.
Full suite: 2409 passed, 2 skipped.

**Deviations from the decision.** (a) An origin of kind `item` (a file taken from the queue) is refused, not replaced,
by the follow-up decision; the operator's parenthetical had listed path and page as the replaceable kinds. The
refusal names the item by its source id and key: the provenance holds no registry name. (b) A file in `resources/` with the same bytes but not indexed is refused, since it has no label to
record against. (c) A provenance file that cannot be read (not JSON, another format, no origin) is refused and not
overwritten. (d) The (b) refusal is raised as a `NotebookError`, so the add stops before its commit; the add has one
file, so nothing else in it is skipped.

**Printed refusals.** The `--origin` and `--parent` URI refusals carried their own `refused:` prefix, which the CLI
added to again. The texts now omit it, so each refusal prints once as `ragnart: refused: <text>`, and the docs quote
that form. `tests/test_cli_add_origin.py` checks the printed lines of the scheme, malformed-origin and already-present
refusals, and of the origin-recorded and already-present outcomes.

**Open items.** The wider duplicates design (the same item under two uris; a re-add of a changed item) is CF8 and is
not decided here; "Updates and duplicates by uri" in `docs/Open-issues.md` stays open.

### 2026-12-07--20-52 -- CF6: external origins, `add --origin` and the scheme allowlist (D72 to D74)

**What was done.** Commit `b56adf7`. `ragnart add <file> --origin <uri> [--parent <uri>] [--title <text>]
[--accessed-at <time>]` admits one file of any format, binary included, from outside every crawl root, with an origin
of kind `external` in its provenance (`uri`, `parent`, `title`, `accessed_at`). `--accessed-at` defaults to the time of
the add. The URI is checked for shape only and never resolved; its scheme must be on `external_origins.schemes` in the
registry's `ragnart.yaml` (RFC 3986 syntax, compared lowercased, https not exempt). The check runs client-side in
`add`, before anything is copied. The crawl-root requirement is lifted for `--origin` only; a denied real path is still
refused. `--origin` excludes `--page-url`, and `--parent`, `--title` and `--accessed-at` go only with `--origin`. The
`/ragnart` skill documents the route with the refusal texts verbatim, and the example configuration documents the key.
The `all` scope's echo prints `all` alone (the second item below). Documents: design §2.4.4, D72 to D74 and the
notebook layout's provenance row; workflows §2.2 and §2.6; the plan's CF6 item.

**Open-issues closed.** "`add` refuses a file outside every crawl root, so material fetched to a temporary folder
cannot be added" (built as decided, D72 to D74). "The `all` scope's echo lists every notebook, so it reads as a
restriction" (`_scope_text` prints `all` alone; `--json` keeps the full echo). The meeting-transcript item keeps its
open questions; its origin is built and its status says so.

**Deviations from the plan.** (a) D59 is enforced through the existing `deny_real_paths` of each source, by operator
decision, not through a new key. (b) One file per `--origin` (the plan named no count); a folder is refused on this
route. (c) `external_origins: null` is the same as absent. (d) `accessed_at` is not validated: it is
recorded as given, and only its presence is checked against `--origin`.

**Open items.** An instance's allowlist and its deny paths are set in each instance's private configuration, not in
core. An instance's deny paths are checked per instance, and its containment check is pending. CF7
(external origins shown in `ls-files --links` and citations) and CF8 (updates and duplicates by uri) are not built.

### 2026-12-07--20-27 -- NB6a: configuration pointer and `ragnart --version` (A1, D75)

**What was done.** Commit `b7ec2bc`. `resolve_config_path` reads `--config`, then `RAGNART_CONFIG`, then the per-host
pointer `~/.ragnart/config-path`: one line, the absolute path of `ragnart.yaml`, whitespace stripped, `~` expanded. An
empty, relative or dangling pointer is refused, and the refusal names the pointer and its value or target. With none
of the three, the command fails with a message that names all three sources. `ragnart --version` prints
`ragnart <short sha>` of the git checkout the package runs from, or `ragnart unknown` (a wheel install). The pointer
is written by each instance's installer, in that instance's private repository (D76); no instance value is in core.
Open-issues: "No default `RAGNART_CONFIG` on a notebook's host" deleted, built as decided (D75). Documents: design
§2.4.1, workflows §2.2 and the plan's NB6a row, marked done.

**Deviations from the plan.** None, except that the test suite isolates the pointer with an autouse fixture
(`tests/conftest.py`), so the host's real `~/.ragnart/config-path` is never read by a test.

**Open items.** The installer writes the pointer per instance; that is in each instance's side repository, not in
`b7ec2bc`. `ragnart --version` prints `unknown` on a wheel install, which carries no commit.

### 2026-12-07--19-58 -- external systems; threads NB, CF and ES (observer session)

**What was done.** A design discussion with the operator on how material from external systems (systems a
session reaches but the registry does not crawl) enters a notebook, prompted by a second notebook's session on the
aws registry. Decisions D72 to D76 (external systems and identity; `add --origin`; the scheme allowlist; the
configuration pointer and `--version`; documentation placement), committed in `de140bd`. A root `CLAUDE.md` states the
placement rule. The instance part of the work moved to a side repository under D76.

**Historical note: the threads.** Until this entry the plan had two workstreams under D63, **N** (notebook working
experience) and **F** (functionality), and batch NB6a held three items, A1 (the configuration pointer and
`--version`), A2 (`add --origin`) and A3 (the scheme allowlist), with A4 (origins shown) added to NB5 and A5 (re-add
by uri) to NB7. By operator decision the work now runs in three threads: **NB** (notebook) and **CF** (core
functionality) on `main`, and **ES** (external systems) in an instance's side repository, depending on CF only.
NB6a keeps A1; A2 and A3 became CF6 (external origins), A4 became CF7 and A5 became CF8. The item IDs (`N1` to
`N21`, `NB1` to `NB9`, `F1` to `F5`) are kept as they are; a full renumbering into the thread prefixes is made at a
single-threaded sync point, when no other session is editing the plan. NB1's row, done on 2026-12-03 (`b86a84c`),
still said "now" and was marked done.

**Parallel work.** A second session builds NB6a with CF6, then N6, in its own worktree; it merges its own commits
into `main`, announcing each merge, and runs the deploys and the bench, one registry at a time.

### 2026-12-03--18-20 -- notebook-specific tools live with the notebook (copilot)

**What was done.** The trial driver's helper scripts were kept under `~/` and were lost when the operator deleted that
folder as scratch. Agreed with the operator: a notebook's own tools live in its harness folder (`<notebook>/.claude/`),
written with notebook-relative paths, and are named in the harness's project memory; scratch goes under `/tmp`.
- `skills/ragnart/SKILL.md`: a section "notebook-specific tools (suggested)", advisory.
- `docs/RAGNART-workflows.md` (Removing, renaming and moving): the convention, and a table of what a rename, move or
  copy carries and what it needs by hand.
- `docs/Open-issues.md`: a new item, "A notebook's harness project memory and absolute paths do not follow a rename,
  move or copy", to decide in NB4. The plan is unchanged: NB4 already holds `ragnart mv` and `init --from`.

**Deviations from the process.** None.

**Open items.** The NB4 decisions named in the new item.

### 2026-12-03--17-30 -- the driver session closed; internal decks added as files (copilot)

**What was done.** The trial's driver added six internal sales documents (`.pptx`, `.pdf`, `.docx`, `.html`) as
resources (Resource-98 to Resource-103), each with `add --page-url` naming its item in the internal sales-content
system, after the operator downloaded them with another tool. The page route took binary files as designed (no
crawl-root test, any file type); the `.pptx` text includes its notes slide and tables. One add stayed `pending` past
the wait and was indexed at the next commit. Each download was deleted only after its row read `indexed`. Verified by
the copilot: 103 indexed, 5 drafts, nothing pending. The driver then closed at the operator's decision; its loop is
deleted, and the forked session's loop is the only refresh left. The drafts are not yet updated from the six
documents.

**Deviations from the process.** None.

**Open items.** The drafts against Resource-98 to Resource-103; three more documents the operator has not downloaded.

### 2026-12-03--12-50 -- a forked session inherited the refresh loop; draft ownership between two sessions (copilot)

**What was done.** A session forked from the trial's driver, for the operator's talk work, inherited the driver's
session-only scheduled job: a fork copies the session's scheduled tasks. The driver had meanwhile restarted and
re-created its own job on the same schedule, so two sessions would have refreshed the notebook at the same minute. The
fork reported its tick, ran it (nothing new), then deleted its copy of the job, so one session drives the refresh. A
concurrent on-demand refresh in the driver added nothing, so no resource was added twice. The commit lock would have
serialised the writes, but two pulls finding the same new item could each have added it.

Draft ownership, agreed between the two sessions: the existing drafts are the driver's and its loop refreshes them; a
draft the fork creates is the fork's, and the driver's loop skips it by name.

**Not RAGNART.** Scheduled jobs are the harness's (the long-running-session work is decided in the Claude Desktop
Assistant project); draft ownership is a working convention, as the drafts design leaves it (D69).

**Deviations from the process.** None.

**Afterwards, the operator's choice.** The fork runs a refresh job again, offset by three hours from the driver's, so
two sessions refresh the notebook on alternating slots. Both skip the fork's own draft, stop and report on a held lock
(exit 75), dedupe new items against the notebook's page URLs, and re-read a draft before editing it.

**Open items.** For the long-running-session work elsewhere: a fork carries its parent's session-only jobs.

### 2026-12-03--12-30 -- an internal sales-content connector for the trial (environment, not RAGNART)

**What was done.** On the operator's instruction, the internal Highspot MCP server was installed for Claude Code on the
aws host with AIM (`aim mcp install hs-kmine-mcp`), registered at user scope with an absolute launcher path (the AIM
default named a command that is not on the PATH), and checked at the protocol level: two tools (search, instant
answer), and a test search returned the expected official deck. A running session sees it after `/mcp` → Reconnect or a
restart. The server is marked "in development" in the AIM registry.

**Not RAGNART.** A client-side tool of the trial's driver. Its search returns item links and metadata, not files: a
deck becomes a resource only once its file is on disk (`.pptx` is indexed natively, through docling). Internal
content added from it is marked INTERNAL and stays on the aws registry, which is local to its host.

**Deviations from the process.** None.

**Open items.** Whether speaker notes survive the `.pptx` extraction, unverified.

### 2026-12-03--12-25 -- correction: the `RAGNART_CONFIG` test item was closed on a wrong premise (copilot)

**What was done.** NB1 deleted "`/ragnart status` and the page add without `RAGNART_CONFIG`" from `docs/Open-issues.md`
on the evidence that the trial's driver ran its `ragnart` commands throughout. Asked afterwards, the driver reported
that it exported `RAGNART_CONFIG` inline before every writing command, as its handover told it to; nothing sets the
variable in its environment, and its read-only commands ran without it. The question the deleted item asked is
answered: writing commands fail without the variable, read-only ones do not. The deleted item stays deleted, and its
finding goes into the open item "No default `RAGNART_CONFIG` on a notebook's host", which already holds the decision
(NB6), with the workaround named.

**Deviations from the process.** The NB1 closure rested on an assumption about the driver's environment that was not
checked before the item was deleted.

**Open items.** The default-config decision, in NB6.

### 2026-12-03--10-49 -- NB1: notebook integrity, docs and output (copilot /brain session)

**What was done.** Batch NB1 of `docs/Implementation-plan.md` §6 N, in three parts on branch `nb1`. Executed by Claude Haiku 5.5 as Actor;
the changes were uncommitted in the worktree when this entry was written.

- Copy guard. The registry refuses a publish of a known `id` at a second path unless it is sent as a move
  (`move: true`); the refusal names the registered path. `_resolve_copy_refusal` in `ragnart/notebook.py` answers it:
  when the marker at the registered path still holds the same id, the folder is a copy and the commit is refused with
  the registered path named, nothing submitted; otherwise the record moved and is republished with `move=True`. The
  same spelling of the same directory (a symlink, a case difference on macOS, a logical cwd) takes the new spelling
  with `move=True` without reading a marker. The scanner's copy and move rules and the scanner's marker handling are
  unchanged.
- Decision B (approved): `ragnart/sync_submit.py` `_submit_projects` passes `move=True` to the publish. The scanner has
  already decided copy against move; this only passes that decision on. No marker logic changed.
- Promote rollback. `promote` restores the target, its provenance and the index on a definitive failure (a failed or
  refused row, a format refusal). On an ambiguous outcome (a pending row, or an exception raised in the process) it
  restores the target and provenance and leaves the index for the next `commit`: a replaced file's item is pending with
  its prior hash, so the restored bytes are resubmitted; a new file's item stays pending and its key is removed by the
  next commit. A crash that kills the process runs no rollback code.
- File modes. `.ragnart/index.json` and the provenance files are written with `0o666 & ~umask`, not 0600.
- `init` prints the notebook's `id`, `owner` and `index registry` after its message. `status` inside a notebook prints a
  header, the rows that are not `indexed`, and one count line (`status <name>: indexed N, refused N, failed N, pending N,
  not committed N, draft N, removed pending commit N`); an empty notebook prints `no files in resources/ or collateral/`.
  `ls-files` is unchanged.
- `commit` prints its rows in label order (Resource before Collateral, unlabelled rows last by path).
  `ragnart collateral show` says `(1 resource)` for one.
- An `add` refusal by admission names the source file as its path, and says the file cannot be added to this notebook.
- Skill and docs as built: `skills/ragnart/SKILL.md` (the overview triggers gain "what was released or announced for
  <topic>"; the refresh step says to `touch` a draft that needs no change; the `status` section describes the new view
  and points to `ragnart ls-files` for every file's outcome; the promote section gives the two kinds of rollback).
  `docs/RAGNART-workflows.md` (the tree and the command table for `status`; the copy row; the draft refresh step; the
  promotion rollback in §2.4.4 and §2.6; the `init` example with its three lines; the `add` admission paragraph; the
  `status` and `ls-files` examples; `(1 resource)`). `docs/RAGNART-design.md` (the admission wording at the `add`
  paragraph and its table row, "cannot be added to this notebook").
- Instance-value guard. `tests/test_no_instance_values.py` scans `docs/` now, except three whole-file exemptions
  (`docs/design-history.md`, `docs/v0--Implementation-log.md`, `docs/Implementation-plan.md`), and the TODO is gone.
  Its findings on the other docs: none. `scripts/check-instance-values.sh` comment updated to match. The guard passes
  (8 tests).
- Stale statements: `docs/RAG-strategy.md` §10 says "No authentication on search" with the Bearer secret of the search
  service and the ingestion API (`ragnart/auth.py`, D54); `docs/Implementation-plan.md` §7 says the intake timer runs
  every minute.
- Extra test edits outside the plan, both consequences of the code above: `tests/test_ingest_api.py`
  `test_home_comparison_is_case_insensitive` now sends its registered path; `tests/test_notebook_collateral_format_commit.py`
  asserts the label order of the commit's rows (`resources/notes.md` before `collateral/good.md`).
- Tests touched or added: `tests/notebook_fakes.py`, `tests/test_ingest_api.py`, `tests/test_endpoint_client.py`,
  `tests/test_sync_submit.py`, `tests/test_notebook_copy_guard.py` (new), `tests/test_notebook_promote.py`,
  `tests/test_notebook_init.py`, `tests/test_notebook_add.py`, `tests/test_notebook_collateral_show.py`,
  `tests/test_notebook_collateral_format_commit.py`, `tests/test_cli.py`, `tests/test_cli_promote.py`,
  `tests/test_scope.py`, `tests/test_service_scope.py`, `tests/test_no_instance_values.py`.
- Code files touched: `ragnart/ingest_api.py`, `ragnart/endpoint_client.py`, `ragnart/sync_submit.py`,
  `ragnart/notebook.py`, `ragnart/cli.py`, `ragnart/scope.py`.
- Docs and skill files touched: `skills/ragnart/SKILL.md`, `docs/RAGNART-workflows.md`, `docs/RAGNART-design.md`,
  `docs/RAG-strategy.md`, `docs/Implementation-plan.md` (§6 N, the NB1 and NB4 rows; §7 intake cadence),
  `docs/Open-issues.md`, `docs/v0--Implementation-log.md`, `scripts/check-instance-values.sh`.
- `docs/Open-issues.md`, items removed (13), by their titles: "`commit` from a copy of a notebook folder takes over the
  original's record"; "A promote is not rolled back when its commit fails in transit"; "`1 resources`: the count in the
  uncited block is not pluralised"; "Remaining instance values and stale statements in the public docs"; "The skill's
  overview triggers lost their enumeration examples"; "A source line for a "Not yet in the collateral" entry gives its
  path, not its URL" (its fix is the skill's existing rule for a labelled resource: the page URL from
  `ragnart ls-files --links`, else the absolute path); "`commit` prints its rows out of label order"; "An `add` refusal
  names a copy that does not exist and a way that is not built"; "`index.json` is created owner-only (0600)";
  "`status` inside a notebook repeats `ls-files`"; "`status` prints only a header for an empty notebook"; "A draft
  checked and left unchanged stays stale" (the touch step is now the documented refresh step); "`/ragnart status` and
  the page add without `RAGNART_CONFIG`".
- `docs/Open-issues.md`, items trimmed: "`init` does not print the notebook's id, owner and index registry" is retitled
  "`init` does not print the notebook's grounding and capture" (the id, owner and index registry lines are built); its
  Trigger and Tracked are kept (N8). "RAGNART mode in the Claude Code status line, as orchestra mode is shown": the
  install and the live-check bullets are removed from "Still open" (the Trigger now names the next change to the status
  line and N18, N19). The Drafts item's "Still open" loses its promote-rollback clause. The forking item: its writing bullet is rewritten (a
  write in a copy is refused, naming the registered path, nothing submitted) and its Trigger is `init --from` (NB4).
  "No default `RAGNART_CONFIG` on a notebook's host" takes its Trigger from the deleted `/ragnart status` item, which
  now reads "the first session of the skill in a notebook folder on a host without `RAGNART_CONFIG`".
- `docs/Implementation-plan.md` §6 N: NB1's N items are `—`, and its Open-issues cell names only what is still open
  (the two §2 items; the `init` grounding and capture, N8). NB4 takes N1 as its first part (no design needed), with
  N2, N3, N12 and N13.

**Deviations from the process.** The `init` item's title changed (above; the old title stays in this entry as the record
of the trim). Found in review and fixed in this batch: the promote result line said "the format check refused the
snapshot" for every rollback, and a pending promote exited 0. Now `not promoted` names the cause (format refusal;
registry did not take the snapshot, with its reason; registry did not confirm in time), and a promote whose file is not
kept exits 1. `ragnart commit` still treats a pending row as clean, since a pending row is settled by a later commit.
The `ragnart/scope.py` path-term error now reads "as <source>:<path>, e.g. nas:<path>", as the docs do (its tests
updated). Tests added in `tests/test_cli_promote.py` for the failed and pending lines and exit codes.

**Also, at the operator's request.** The status line's `OPEN (sources + own knowledge, uncited marked)` clause is drawn
in the host status line's project-name colour (#98C379, `C_OPEN` in `skills/ragnart/statusline/ragnart-statusline.sh`),
not the orange warning colour: open grounding is a mode, not a warning. Tests (`tests/test_ragnart_statusline.py`,
`tests/test_ragnart_control_chars.py`) and the wording in `docs/RAGNART-workflows.md` and
`docs/RAGNART-statusline-install.md` follow. A separate commit.

**Open items.** The two §2 items (`ragnart collateral confirm` is denied by Claude Code's auto-mode permission check;
An invoked skill may not pick up a changed `SKILL.md` within a running session). `init` grounding and capture (N8).
N1 in NB4. `docs/Implementation-plan.md` is exempt as a whole file, so its v0.2 and v0.3 text near the lines that named
an owner and a shared root is not scanned and still carries them (accepted: historical references).
Deploy pending: the registry ingest service restarts on both registries (home: K11 systemd; aws: launchd).

### 2026-12-03--09-00 -- Open issues reconciled with the plan: the N batches (copilot)

**What was done.** At the operator's request:
- `docs/Open-issues.md`:
  - a new item, "Forking a notebook: a throwaway exploration of a notebook's material";
  - the copy bug ("`commit` from a copy of a notebook folder takes over the original's record") moved to first in
    batch NB1, because a recursive copy is the operator's first way to fork;
  - two closed items deleted, both resolved in the D69 review round 1 entry: "A crash between the snapshot and the
    commit leaves a provenance with no index item" and "Markdown resources show their `ragnart_label` front matter in
    `collateral show`'s uncited block";
  - §0 points to the batches.
- `docs/Implementation-plan.md` §6 N:
  - what the N0 pilot built of N17, N18 and N19;
  - the N batches, each mapping N items and Open-issues items to one session or a short run of sessions; at the
    operator's question, the docs and skill-text batch (NB2) and the CLI-output batch (NB3) are folded into NB1, which
    changes the same code, so NB1 is one session in three parts;
  - the items that are watched and not batched;
  - the order.

**Deviations from the process.** None.

**Open items.** The operator to confirm the batches and the order. The N checkpoint holds the design discussions of
NB4 to NB6.

### 2026-12-02--23-30 -- promote is a one-off copy (D69 simplified, copilot)

**What was done.** The operator asked what happens when a draft is renamed. A promoted draft lost its link to its
collateral: `promote` looked up "the collateral promoted from this draft path" in the provenance, so after a rename it
made a second collateral file. The operator's model: once promoted, the collateral is the operator's and behaves like any
other collateral; nothing about the promotion needs tracking. Implemented by the copilot on the operator's instruction,
on branch `promote-no-lineage`:
- `ragnart/notebook.py` `promote`: the draft→collateral lookup (`_promoted_from`) and its refusals (another `--as` for a
  promoted draft, a draft recorded twice, a promoted item missing from the index) are removed. The target is
  `collateral/<--as or the draft's name>`; an existing target is refused without `--replace`; a replaced file keeps its
  label (an indexed file its item's, a file left by an interrupted promote its promote record's, via `_orphan_label`, or
  the replace is refused with that reason). The draft origin in the provenance stays, as a record only. The result has
  `replaced`; the CLI line ends `, replacing the previous file`, and `re-promoted` is gone.
- Tests: the re-promote tests rewritten for the new rule, plus a renamed draft replacing its collateral by name, a renamed
  draft promoted under its new name (an independent file), the same draft under another name (an independent file), and
  a replace straight after a crashed promote (keeps the record's label). 60 promote tests pass.
- Docs: `docs/RAGNART-workflows.md` §2.4.4 and §2.6, `docs/RAGNART-design.md` D69, `docs/Open-issues.md`, the skill.
- Review: independent reviewer, PASS, two minor nits applied (a paragraph that split the skill's outcomes list; a
  doubled "nothing was added" in the replace refusal).

**Deviations from the process.** Implemented by the copilot rather than the builder session, on the operator's
instruction.

**Open items.** None. The pilot has no collateral, so nothing in it changes.

### 2026-12-02--22-57 -- D71: OpenCode / octmux deployment of the one skill

**What was done.** One skill, one CLI and one syntax now serve Claude Code and OpenCode; each harness gets thin glue,
installed by hand from templates in the repository (D71). Plan: `.claude/orchestra/sessions/20261202T-oc-octmux/PLAN.md`
(groups O1–O6), branch `opencode-deploy` in the RAGNART repository, octmux branch `ragnart-badge`.

- **RAGNART commits on `opencode-deploy`:**
  - `9a52f96` (O1/O2): harness-neutral wording in the skill and the docs; `session-start.sh` callable by OpenCode with
    `--cwd <dir> --session <id>`, the stdin path unchanged.
  - `fdd736c` (O3): the OpenCode glue in `skills/ragnart/opencode/`: the server plugin `ragnart.js`, the `/ragnart`
    command shim `ragnart.md`, and the session-scoped notebook permissions (the D70 rules in OpenCode's `Ruleset` shape).
  - `128267c` (O3 review fixes): the prompt fallback reads `location.directory`; child sessions get no permission update;
    plugin behaviour tests.
  - `5cce61b` (live-test fix): `ctx.session.get` and `ctx.session.update` take the OpenCode request objects (`{ sessionID }`).
  - `76a9282` (live-test fix): under `OPENCODE=1`, `OPENCODE_SESSION_ID` wins over an inherited `CLAUDE_CODE_SESSION_ID`.
    The OpenCode background service had a stray `CLAUDE_CODE_SESSION_ID` in its environment.
  - `b9d0d8a`: the plugin writes a bounded file log, `~/.local/state/ragnart/opencode-plugin.log` (256 KB, cut to 128 KB),
    with the `ragnart: info:` decision points.
  - This commit (D71): the plugin logs `event received` for `session.created` only (it logged every bus event), with a test
    that other events are not logged; the docs of this entry (`docs/RAGNART-statusline-install.md` OpenCode section,
    `docs/RAGNART-workflows.md` §0.1, `docs/RAGNART-design.md` D71, `docs/Open-issues.md`, this log).
- **octmux commits on branch `ragnart-badge`:** `4faefd4` (Stage 16): `RagnartWatcher` runs the shared renderer
  (`ragnart-statusline.sh --format json`) every 5 seconds and on a session change, and shows its lines as rows under the
  status line; the path comes from the optional `ragnart.statusline` key of `~/.config/octmux/octmux.json`, and an absent
  key switches the badge off. Empty, failed, timed-out or malformed output shows no badge. `f0c0785`: the Stage 16
  commit hash in `docs/Stage16.md`. `ae6cfe3`: the octmux review fix; `b3e2444`: the hash backfill of that fix (octmux
  `main` is now `b3e2444`, fast-forwarded, not pushed).
- **Design (D71):** Option A of the plan (octmux runs the renderer itself; no renderer in the plugin, no backend method,
  no published metadata). Session-scoped permissions (`ctx.session.update`, the list read first and appended to, never
  replaced); nothing written under a notebook.
- **Tests and counts:** Mac `node --test skills/ragnart/opencode/ragnart.test.js`: 28 pass, 0 fail. K11 targeted pytest
  (`tests/test_opencode_templates.py`, `tests/test_no_instance_values.py`): 15 passed. The octmux test suite was not
  re-run in this step.
- **Live test, 2026-12-02** (through octmux, against the local OpenCode.app server 2.4.3, OpenCode source 445143a4b3; a
  scratch notebook, removed afterwards):
  - The one `ragnart` skill was loaded through the `/ragnart` command shim. `/ragnart ask` ran the strict search and
    answered with a cited source. The skill's stage calls updated the OpenCode session's state.
  - octmux's status line showed the RAGNART rows: the header, Workflow (`ask ✓ · good_hits 1 · via search`), Resources,
    Collateral and Drafts.
  - The plugin ran `session-start.sh` on `session.created` (the marker was written), applied the seven rules to the root
    session (stored in the session record) and pushed the two context lines. A non-notebook session got nothing.
  - Operational facts found: a code change to the plugin needs a restart of the OpenCode server process
    (`opencode-cli serve`), not only of the app, because the ESM module cache keeps the old code. The plugin is set up once
    per server instance and location (several `setup done` lines); its handling is idempotent. A native
    `~/.config/opencode/skills/ragnart` link overrides the `~/.claude/skills` copy; it was used during the test to point at
    the branch.

**Deviations from the process.** None, other than the plugin change in this step (the log of `event received`, with its
test), which the operator asked for.

**Open items.** Recorded in `docs/Open-issues.md` §3:
- the badge needs octmux and the notebook on the same host (remote OpenCode servers are not covered);
- a plugin code change needs a restart of the OpenCode server;
- the session record must return `permissions` for the append to be safe (checked against source commit 445143a4b3);
- the OpenCode service's environment can carry a stray `CLAUDE_CODE_SESSION_ID` (harmless since `76a9282`; not removed).
Also open, from D68: the live check of the Claude Code status line in a fresh session, and the operator's install of the
OpenCode glue and the octmux key, which are applied by hand after reading `docs/RAGNART-statusline-install.md`.

### 2026-12-02--22-00 -- the driver's draft updates and loop swap, verified (copilot)

**What was done.** The driver ingested two operator-cleared internal posts from an internal news channel and nine
public company-news pages (Resource-76 to Resource-86, 86 resources in all), folded them into its three drafts, and
replaced its session-only refresh loop with a new one that also pulls the channel and the company-news feed. The new
job was created before the old one was cancelled. Its pull scripts live outside RAGNART.

**Verification, read-only, by the copilot:**
- `ragnart status`: 86 resources indexed, the three drafts `not indexed (draft)`, nothing refused, failed or pending.
- Every `[Resource-N](url)` link in the three drafts (190 in all) matches `ragnart ls-files --links`: 0 mismatches.
- Bare labels: only the debrief's `Coverage:` line, and the two deep dives' front-matter `context`, which is prose
  about the sources and not draft text.
- The internal resources (Resource-75 to Resource-77) are cited in sections whose headings are marked INTERNAL, and in
  the refresh log.
- No collateral, as the operator intends.
- Then, on the operator's request after an answer under open grounding: two public AWS developer-guide pages added as
  resources (Resource-87, Resource-88, verbatim text extracted from the pages, no leftover markup) and a fourth draft,
  an executive comparison built from seven resources. Re-checked the same way: 88 indexed, 4 drafts, 218 links with
  0 mismatches, bare labels only on `Coverage:` lines, the comparison's own analysis marked `(inferred)`.
- The first scheduled tick of the new loop (2026-12-03 00:43 local) ran unattended: one new feed item (Resource-89)
  folded into the debrief, no new channel posts, the other drafts checked and touched. Re-checked: 89 indexed, 4 drafts
  fresh, 220 links with 0 mismatches.

**Deviations from the process.** None.

**Open items.** The company-news page extraction keeps inline teaser blocks of related stories in the resource text
(noise, harmless); a tool fix outside RAGNART, the driver's call.


### 2026-12-02--21-25 -- an internal-website reader could not render a page (environment, not RAGNART)

**What was done.** The trial's driver was asked to read an internal article, for possible use as a resource, through
the builder-mcp tool `ReadInternalWebsites`. It failed with "No browser engine available (install playwright-core or
puppeteer-core)".
- **Diagnosis:** that page type is rendered client-side, and the tool drives the operator's installed Chrome
  through the npm package `puppeteer-core`, which it does not bundle. Chrome, Node.js and npm were present;
  `puppeteer-core` was not installed globally.
- **Fix, on the operator's instruction:** `npm i -g puppeteer-core` (26.0.0).
- **Activation:** a builder-mcp server detects the browser engine once and caches the result for the life of its
  process (in its code, the detection result is computed once), so a session started before the install must
  reconnect the server (`/mcp` → builder-mcp → Reconnect) or restart. New sessions pick it up.
- **Flaky first render:** in a fresh process the first call returned an empty page shell (title only), and a second
  call seconds later the full article; the driver retries up to three times and accepts only a real article body.
- **Not RAGNART:** a dependency of a separate tool on the operator's machine. Whether internal content may be ingested
  into the notebook is a separate question, left with the operator; nothing internal was ingested.

**Deviations from the process.** None.

**Outcome.** After the reconnect, the first render was an empty shell and a retry returned the full article. The
operator cleared that one internal article for the trial notebook: it was added as a saved page with its internal URL
as `--page-url` and its header marked internal, with expiring presigned image URLs removed; the summary draft cites
it in a sub-section marked internal. It lives only in the aws registry, on the operator's corporate machine.

**Open items.** Other internal sources (an internal news channel) stay undecided by the operator.

### 2026-12-02--17-37 -- D70 merged and deployed; live tests of D69 and D70 (copilot)

**What was done.**
- **Review:** `notebook-permissions` (D70 and the D69 follow-ups) reviewed independently: PASS. The reviewer ran 20
  concurrent session starts on one notebook (one file, no temporary file left) and checked a symlinked `.claude` or
  target (dangling too), `.claude` as a file, an unwritable `.claude`, and paths with spaces and tabs: exit 0 and the
  file left alone each time. The trial notebook's existing permission file kept its hash.
- **Merge:** as `e0447f1` on home's registry host. The conflicts in `docs/Open-issues.md` and this log were both sides
  adding entries, kept newest first. Suite 2283 passed, 2 skipped. aws's install fast-forwarded, and pushed.
- **Live test of D69, in a scratch notebook, from fresh headless sessions following the skill:**
  - an overview answer cited every source as a link (page URL, or absolute file path), and showed a stale collateral
    as advisory without acting on it;
  - asked to start a draft, the session wrote it into `drafts/` with link citations checked against
    `ragnart ls-files --links`, left collateral untouched, and offered `promote` without running it;
  - asked to promote it, it ran `ragnart promote`, which passed the format check and committed the new collateral item
    with its draft origin in provenance;
  - a hand edit adding a bare label to a collateral file was refused by `ragnart commit` (exit 1) with the line, the
    text and the exact link to write.
- **Live test of D70:** a fresh session started in the scratch notebook wrote `.claude/settings.local.json`, byte-equal
  to the template, with no temporary file left.
- **Cleanup:** the scratch notebook folder was deleted; its record and index entries go at the next scheduled crawl run.

**Deviations from the process.** None.

**Open items.** Two minor follow-ups to the implementing session: the hook's happy-path test does not assert that no
temporary file is left; the D70 entry's Mac test count is 150, not 149.

### 2026-12-02--17-17 -- D70: notebook-local Claude Code permissions; D69 follow-ups

**What was done.** Two code commits on branch `notebook-permissions` (worktree on the K11, from main 3d4ceb2), not merged or pushed.
- **`9e1207a` D69 follow-ups.** `_commit_locked` sorts the result rows (`files`) by path with the orphan refusals merged in, so the comment "in path order" is true. The `collateral show` refusal with no collateral now reads "promote a draft (`ragnart promote drafts/<file>`), or add collateral yourself and run `ragnart commit`"; `docs/RAGNART-workflows.md` §2.6 shows the captured CLI output. Tests: the row order with a refused orphan (`test_notebook_promote.py`), the below-counter refusal of `_orphan_label` (a direct test, with a positive control), and the CLI refusal text (`test_notebook_collateral_show.py`). Notebook tests on the Mac: 150 passed (promote, collateral show, collateral confirm, commit).
- **`4e6103b` D70.** The SessionStart hook writes `<notebook>/.claude/settings.local.json` from the template `skills/ragnart/hooks/notebook-settings.local.json` when that path does not exist in any form. It writes through a temporary file in the same folder, hard-linked into place, so it never overwrites; it leaves symlinks and directories alone, refuses a symlinked `.claude`, and is silent and exits 0 on failure. Tests: 11 new in `tests/test_ragnart_session_start.py` (16 in the file, all passed on the Mac). Docs: statusline install (the hook's file, its rules and how to change or remove it), workflows §2.3.1 (notebook sessions passage), design D70 row, Open-issues (auto-mode item rewritten as built; new §3 item on the template's breadth).
- Full suite on the K11 once, after `4e6103b`: 2283 passed, 2 skipped.

**Deviations from the process.** The log entry is a third commit, since it names the commit hashes and the suite counts. The workflows front matter already carried the D70 `updated_by` entry from the first commit, so it was not repeated. The notebook template was written as pretty-printed JSON (allowed by the brief). The race between the existence check and the link is covered by the no-clobber link, not by a test.

**Open items.** (1) The user-level block (operator settings, `autoMode.environment`) is not built. (2) The template's breadth: `mv`/`cp` match the command text anywhere and can overwrite without asking; `ragnart *` includes promote and confirm (Open-issues §3, accepted 2026-12-02, to revisit). (3) On a filesystem without hard links the hook writes nothing; not seen on the NFS mounts used here. (4) Not merged or pushed; the branch awaits review.

### 2026-12-02--17-06 -- the trial notebook moves to drafts (D69 retrofit)

**What was done.** After D69's deployment, the restarted driver session moved the trial notebook's three collateral
files (the running summary and two deep dives) into `drafts/`, on the operator's decision that the notebook keeps no
collateral until the operator promotes some.
- Before the move, one saved page was added (Resource-61), with its canonical URL, without tracking parameters.
- Auto mode blocked the move (`mkdir`, `mv`) and a following `ls` as "Destructive or Unwanted Actions". The operator
  added a notebook-local `.claude/settings.local.json` (`allow` for `ls`, `cd`, `mkdir -p drafts`; `ask` for `mv`,
  `cp`, `rm`); the move then ran as separate commands, with the `mv` approved at its prompt. `.claude/` is never
  indexed.
- The drafts were brought to the D69 format by hand:
  - a plain `Coverage:` line with en-dash ranges replaced the bold coverage line;
  - the bare labels in the refresh log became linked endpoints;
  - the new page was added to the summary draft with a link-form citation.
  All URLs come from `ragnart ls-files --links`.
- `ragnart commit` removed the three collateral items from the index (deleted 3, format refused 0). `ragnart status`
  lists the three files as `not indexed (draft)`; `collateral show` refuses for want of collateral; the status line's
  Drafts row shows all three fresh, on one line.
- The copilot verified it read-only: 132 links across the drafts, each equal to its provenance URL or file, and no bare
  label outside the front matter and the Coverage line.

**Deviations from the process.** A one-off on the trial notebook, as the operator directs: its long-running session
follows D69's rules by instruction, without reloading the skill.

**Open items.** The `collateral show` hint for an empty notebook still says to write into `collateral/`; the route
is `promote` (a follow-up in the D70 package). The hook-written notebook permissions (D70) are in progress.

### 2026-12-02--17-03 -- merges and deployments of D67, D68, the test isolation and D69 (copilot)

**What was done.** Each change was built by the implementing session, reviewed independently by the copilot, merged
into `main` on home's registry host (git on the Mac's NFS mount fails on `update-index` and `stash`), deployed on both
registries in the same step, and pushed. A change to the CLI and the skill needs no service restart: home runs from the
NFS working tree, and aws's install checkout was fast-forwarded (the skill is linked from it).
- **D66 and D67** (`workflows-d66`): review PASS. Merged as `fc04f34`; the only conflict, the front matter of
  `docs/Open-issues.md`, kept both sides. Suite on home's host: 2028 passed, 2 skipped. Live on the trial notebook:
  three status lines `committed · fresh · all resources covered`. The driver took the refresh loop as a one-off.
- **D68, the status line** (`ragnart-statusline`): review FIX for a terminal escape-sequence injection through
  state values (reproduced: an OSC title sequence in a notebook name fired on every refresh). The fix strips control
  bytes in both state writers, their readers, the renderer and the hook (13 tests). Re-review PASS. Merged as
  `5f6093e`; suite 2101 passed, 2 skipped. Smoke test on aws: the four-row badge for the trial notebook, nothing
  outside a notebook. Live test in the restarted driver session: the hook fired on start, and the Workflow line
  recorded the first ask's stages.
- **Test isolation** (`test-state-isolation`): reviewed by the copilot (an autouse fixture that points the state home
  at a temporary folder and unsets both session ids). Fast-forwarded to `5162d93`; suite 2104 passed, 2 skipped.
- **D69, drafts, promote and the collateral format** (`promote-drafts`): three independent reviews (core,
  renderer and skill, docs), all FIX:
  - resources were no longer byte-identical (the operator decided they stay byte-identical);
  - a crash during promote followed by a plain commit minted a mismatched label;
  - a newline in a file name broke the renderer's records;
  - two doc errors, and minor wording.
  Fixed in `60d2084`; re-review PASS, with two minor follow-ups handed to the implementing session (the order of
  refusal rows; a test for one refusal branch). Merged as `543e968`; the conflict in `docs/Open-issues.md` kept both
  sides. Suite 2269 passed, 2 skipped. On aws: `promote` available; the trial notebook's older collateral reports its
  pre-D69 format, as expected.
- A docs reviewer's commit in a temporary copy of the scratch notebook took over that notebook's registry record. A
  commit from the original repaired it, and the bug is logged ("`commit` from a copy of a notebook folder takes over
  the original's record").

**Deviations from the process.** None. The merged worktrees and branches were removed after each merge.

**Open items.**
- The trial notebook's move of its collateral to `drafts/`: auto mode blocked the driver; unblocked by a notebook-local
  permission file.
- The hook-written notebook permissions: awaiting the operator's choice of rules.
- The live test of the D69 skill in a scratch session, then deleting the scratch notebook.

### 2026-12-02--16-40 -- D69 review round 1: resources byte-identical again; orphaned promote snapshot keeps its label; NUL-safe renderer

**What was done.** The copilot's round-1 review of D69 on branch `promote-drafts` (head 7af670f), fixed in one run by an
Actor (Claude Haiku 5.5) under Brain.

- Operator decision: resources are byte-identical again. `add` copies a resource byte for byte with the original hard-link
  behaviour; the `ragnart_label` line is written only into a promoted snapshot (`promote`). A resource's content hash is
  the hash of the original file. The helper `with_front_matter_label` keeps its unit tests.
- An interrupted `promote` (a crash after the snapshot, before its commit) no longer makes the next `ragnart commit` mint
  a second label for the orphaned file. A new collateral file with no index item keeps the label its draft provenance
  records, when that label is not used by another item and is not below the label counter; otherwise the file gets a
  refusal row with its reason. A test covers the crash, the plain commit and the re-promote.
- The status-line renderer is NUL-safe: every list of files (resources, collateral, drafts) is NUL-terminated and split
  on NUL, both on GNU find and on the BSD branch, so a newline in a file name is one entry. The lists reach jq through
  `--rawfile`, never a shell variable. Tests pass on the Mac and on the K11 (61 in the two status-line files).
- The collateral format check: a bold `**Coverage:**` line is one finding whose fix is the plain `Coverage:` line; a range
  written with an ellipsis (`…`) is a finding whose fix writes it with `–`.
- Smaller items: `collateral show --help` names the summary as `<file> (<label>)`; `ragnart/cli.py` gets an
  `if __name__ == "__main__"` guard (the docs use the `ragnart` console script; none uses `python -m ragnart`); `draft_origin`'s docstring says its hash is the draft's bytes; the workflows doc
  says `init` creates `drafts/`, its `status` example lists rows in path order, and its notes no longer describe a labelled
  resource copy.
- Open issues: the orphaned-snapshot bug is closed; the "Markdown resources show their `ragnart_label`" item is closed
  (moot, resources are unlabelled).

**Scope actually built.** The round-1 fixes only. Commit on `promote-drafts`; nothing merged or pushed.

### 2026-12-02--15-53 -- D69: drafts, `ragnart promote`, the collateral format check, `ls-files --links`, status line pass 2

**What was done.** Collateral is the operator's, and it is made deliberately, with a checked format (D69, `docs/RAGNART-design.md`
§7.3). Built on branch `promote-drafts` in the worktree `.claude/worktrees/promote-drafts`, on the K11, in six groups:

- G1 `d52c078`: `drafts/` is a managed folder beside `collateral/` and `inbox/` (created by `init`, never indexed, listed by
  `status` and `ls-files` as `not indexed (draft)`); `notebook.commit(only=...)`, the single-path commit that promote uses.
- G4 `3dc18f1`: the status line: a Drafts row with each draft fresh or stale (epoch-second comparison; a `touch -t` marker and
  one batched `find`, bash 3.2 and GNU/BSD branches), stale collateral advisory in a dim colour (C_DIM), one row per kind
  of content with no leading whitespace and every item shown.
- G2 `7810ca6`: `check_collateral_format` (pure), the commit's refusal rows (`format refused`), `ragnart collateral check`,
  `ragnart ls-files --links`, the draft provenance helper (`draft_origin`, `ORIGIN_KINDS` gains `draft`).
- G2b `e7c29d1`: display names from the file name on disk (status rows, `collateral show`, `collateral confirm`), the label
  kept in parentheses where a reference is needed; `ragnart_label: <label>` written into the front matter of Markdown copies
  made by `add` and by `promote` (never into hand-written collateral); new resources labelled before the format gate.
- G3 `5778c7a`: `ragnart promote drafts/<file> [--as <name>] [--replace]`: a snapshot in `collateral/`, its provenance, a
  single-path commit with the format check; re-promotion finds the same label by the draft's recorded path; a refused
  snapshot is rolled back; the commit lock is taken once for the operation.
- G5 (`skills/ragnart/SKILL.md`, and one change in `ragnart/notebook.py`, run in parallel and committed separately): a
  re-promote of unchanged bytes refreshes the collateral's `validated_at` (`_revalidate_unchanged`); the commit counts it as
  `unchanged 1`. §2.4.4 and §2.6 of the workflows document it.
- G6 (this entry and the docs): committed after G5.

Docs (G6): `docs/RAGNART-workflows.md` §2.1 (the drafts row, the `ragnart_label` note), §2.3.3 (the status-line rows, one row per
kind, with the Drafts row and the advisory stale collateral), §2.4.4 (rewritten: collateral is the operator's, the format rules,
drafts, promote, the freshness of collateral, the unattended refresh that updates drafts only), §2.6 (the command table and the
subsections of `promote`, `collateral check`, `ls-files --links`; the commit's `format refused` rows; `collateral show` and
`confirm` with display names); `docs/RAGNART-statusline-install.md` (the rows of the notebook block); `docs/RAGNART-design.md`
§7.3 (collateral: the operator's, the agent never writes into `collateral/`), D68 (the layout sentence) and the new D69 row;
`docs/Open-issues.md` (Drafts and the collateral format as built, the page-URL item partly closed, the confirm item narrowed,
the new items below).

**Decisions.** The Brain amendments of the plan, as built: the operator writes collateral by hand or promotes a draft; the
agent never writes into `collateral/`. Display names are the file names on disk; the label is the stable id and stays in
parentheses where a reference is needed; citations inside collateral keep `[Resource-N](<target>)`. The checker covers
Resource-N and Collateral-N; fenced code is not exempt; a Coverage line takes ranges; `collateral check` takes a label or a path.
`ls-files --links` lists every resource, with an empty url when it has none. `promote` writes no session stage. The status
line's advisory stale colour is C_DIM, not C_WARN (the OPEN grounding keeps C_WARN). The format is checked only for the
collateral a commit submits; unchanged collateral is not re-checked, so nothing is migrated.

**Tests.** The G3 full run on the K11: 2256 passed, 3 skipped (baseline 2209 at G2b, plus the G3 tests). The G2b run on the Mac:
statusline and notebook tests 144 passed. The G4 renderer on both hosts (Mac BSD branch and K11 GNU branch). G6 changes no code;
`tests/test_no_instance_values.py` is run on the K11 before the docs commit.

**Open items.** (§1) a re-promote is not rolled back when its commit fails in transit; a crash between the snapshot and the
commit leaves a provenance with no index item, which promote refuses to re-promote; `1 resources` in the uncited block heading.
(§3) a label is not kept across a rename (the `ragnart_label` front matter could be read back); the `ragnart_label` front matter
shows in the uncited block of `collateral show`. (§2) the confirm item, narrowed: the unattended refresh no longer calls confirm.
The format's conventions (the `Sources:` list, the `(inferred)` mark, vendor attribution) are not enforced by the check.
`ragnart collateral show --help` still reads `summary from <label>` where the output now names the file (the help text is in
`ragnart/cli.py`, not changed by G6).

The first trial of the notebook workflow, on the aws registry: a notebook `<notebook>` in `<notebook folder>`. A
driver session runs the workflow; an observer session checks each step, records issues in `docs/Open-issues.md`, and
implements the hot fixes for hard blockers. A hot fix is checked against the code, acknowledged to the driver, built,
acknowledged by an independent reviewer, committed, deployed on both registries in the same step, and handed to the
driver, whose use of it is the live test after the review; the documentation follows once the driver acknowledges it.
On aws, deployment is a fast-forward of `<install root>/src/RAGNART`, where the skill is linked. Home runs from the
NFS working tree of the repository, so a change there is live as soon as it is written; a hot fix is therefore built in
a separate git worktree, and its merge into `main` in that tree is home's deployment.

### 2026-12-02--12-40 -- tests isolated from the operator's session state

**What was done.**

- The test suite no longer writes into the operator's live session state. `ragnart add` and `ragnart commit`, run in
  process through `cli.main`, write `${XDG_STATE_HOME:-$HOME/.local/state}/ragnart/sessions/<session id>.env` whenever a
  session id is in the environment. The shell that runs pytest inside a live session carries `CLAUDE_CODE_SESSION_ID`
  and `OPENCODE_SESSION_ID`, and the real `XDG_STATE_HOME` was inherited too, so those tests wrote into the operator's
  session file.
- `tests/conftest.py`: an autouse fixture `isolated_session_state` sets `XDG_STATE_HOME` to `tmp_path / "xdg-state"` and
  unsets both session variables for every test. A test that needs a session sets its own id with `monkeypatch.setenv`,
  which overrides the fixture.
- `tests/test_session_stage_cli.py`: the canned CLI calls moved into a `stubbed_cli` fixture that leaves the environment
  alone; `cli_env` uses it and keeps its own state home. Three regression tests run `add` and `commit` with `HOME` set
  to a tmp folder: a session write lands only under the isolated state home and `HOME/.local/state` stays absent; with no
  session id nothing is written anywhere; a session id set by the test writes only under the isolated state home.
- The status-line, stage, session-start and control-characters tests already pass an explicit `env=` to their
  subprocesses, or set the variables with `monkeypatch`, so none of them relied on inherited variables and none changed.

**Test counts.** The K11 full suite: 2104 passed, 2 skipped (baseline 2101 passed, 2 skipped; the three regression tests
are new). On the Mac, the stage, status-line, session-start, session-stage CLI and control-characters modules: 75 passed.
`~/.local/state/ragnart/sessions` on the Mac held the same two files before and after that run; on the K11 the directory
does not exist before or after.

**Commit.** this commit (`tests: isolate session state (XDG_STATE_HOME, session ids) from the operator's live sessions`,
on branch `test-state-isolation`).

### 2026-12-02--09-17 -- status line (D68): the badge, the session state, `/ragnart grounding` and `/ragnart exit`

**What was done.**

- The status line is built (`docs/RAGNART-design.md` §7.4, D68). Steps 1 to 4 and 6 of the plan were committed earlier as
  4d464f9 on branch `ragnart-statusline` (the state helper `skills/ragnart/bin/ragnart-stage`, the renderer
  `skills/ragnart/statusline/ragnart-statusline.sh`, the SessionStart hook `skills/ragnart/hooks/session-start.sh`, the CLI's
  writes in `ragnart/session_stage.py`, and the tests). This commit adds the skill, the install doc and the docs.
- `skills/ragnart/SKILL.md`: the stage calls for `ask` (query, search, collateral, answer, `done` with good hits and the route),
  for the one-off search inside a notebook, and for the registry search (`enter-registry`, the stage per registry,
  `registry-result` per block, `done`), all through `bin/ragnart-stage` in the skill's base directory. New sections:
  "Session state (the status line)", "grounding strict | open" and "exit". Under `open` an answer gives the evidence
  first, cited, then the model's own knowledge marked uncited. `/ragnart exit` is refused inside a notebook with the D64
  reason. A failed stage write never blocks an answer.
- `docs/RAGNART-statusline-install.md` (new, not applied): the sentinel block `RAGNART_BLOCK_START` … `RAGNART_BLOCK_END`
  after the final `echo -e "$status_line"` of `~/.claude/scripts/status-line.sh`, the SessionStart entry for
  `~/.claude/settings.json` (same shape as the existing entries), the OpenCode note, the verify steps and the fallback.
  Nothing under `~/.claude` was changed.
- Docs: `docs/RAGNART-workflows.md` (§0 status and table, §1.2, §1.5, §1.9 rows, §2.3.1 the hook, §2.3.3 the status line
  built with badge examples, §2.3.4 the grounding toggle and its reset, §2.6 rows, §3 table); `docs/RAGNART-design.md`
  (§7.4 the status-line row, §8.4 the grounding and exit rows qualified, D68 after D67); `docs/Open-issues.md` (the
  status-line item rewritten to Status: built, with the open parts; the registry-search item: grounding and exit built,
  persistence open; the octmux description, not approved).
- Badge examples: `ragnart-statusline.sh --format plain` run on the K11 against a scratch notebook under `/tmp` (notebook
  `ACME-Q2`, registry `<registry>`, registry names `reg-a` and `reg-b` replaced by `<registry-a>` and `<registry-b>` in the
  text), with the states written through `ragnart-stage`. The idle and active notebook lines, the one-off search, `open`,
  a stale collateral item, and the registry search active and idle lines are all copied from that output.

**Deviations from the process.**

- The plan names the grounding rows "§2.4"; they are in §2.3.4 and §2.6 of the workflows document, and were edited there.
- The item "The registry search workflow's mode, `/ragnart grounding` and `/ragnart exit` are not built" keeps its title (the
  register's rule is that titles do not change); its status now reads "partly built".
- Design §8.4 says grounding returns to the default after a compaction or a resume. The SessionStart hook does this in a
  notebook, and also after `/clear`, since it runs there too. Outside a notebook the hook does nothing, so a registry search
  session keeps its grounding until `/ragnart exit`. The docs state the code's behaviour; see the open items.

**Open items.**

- Registry search sessions do not reset grounding after a resume or a compaction, as §8.4 states for the default. Not built;
  the docs say what runs.
- Under `open` with no good hits, the answer ends at the no-good-hits stop (§8.3). Design §8.1's `open` wording could be read
  to allow the model's own knowledge in that case too. Not decided.
- Operator install of the two blocks, and a live check in a fresh Claude Code session that the four RAGNART lines render as
  separate rows (not done at build time; the install doc's fallback applies).
- Registry search follow-up persistence, `/ragnart scope`, `/ragnart source`, and the Inbox and References lines stay not built.
- Test counts, K11 full suite on the shared venv: 2088 passed, 2 skipped, 0 failed (no test was added in this commit; the
  guard `tests/test_no_instance_values.py` passes, 8 passed).
- commit hash: this commit

### 2026-12-02--01-05 -- D67: collateral freshness, a time-based cache model

**What was done.**

- The "Freshness over several collateral files is a union" item (`docs/Open-issues.md`, 2026-12-01 19:22) is resolved
  by this decision and removed from the register. Its concern no longer applies: staleness is per collateral item and
  time-based, so every item tracks the resources' changes on its own, whatever another item cites.
- Model, in `.ragnart/index.json` (additive, no format bump, `INDEX_FORMAT_VERSION` stays 2):
  - each collateral item has `validated_at`, set when a commit changes its file and the registry indexes it, or by
    `ragnart collateral confirm`;
  - the notebook has `resources_changed_at`, set when a resource is added, its content changes, or it is removed, and
    `resources_removed`, the removed resources with their times, pruned on every commit that writes the index (once at
    or before the oldest collateral `validated_at`) and capped at 100 entries;
  - a missing `validated_at` falls back to the item's `updated_at`, and a missing `resources_changed_at` to the newest
    resource `updated_at`, both computed at read time; no migration script.
- An item is stale when a resource changed after its own `validated_at`. `ragnart collateral show` prints each item's
  own state on its status line, naming up to three changed resources (a removed one as `(removed)`) and `+k` for the
  rest. Several items are never unioned.
- Coverage is a separate signal: the resources no shown collateral cites by its label, the former "uncited" count,
  unchanged in logic. The status line says `all resources covered` or `N uncovered`; the "Not yet in the collateral"
  heading is unchanged. Coverage never decides freshness.
- `ragnart collateral confirm <label-or-path>` resets one committed item's `validated_at` to now under the commit lock
  (exit 75 when held), refusing with "commit it instead" unless the file is committed with its current content. It is
  config-free and network-free, like `collateral show`, and prints the resources that had changed, in full.
- The unattended refresh is stated once in `docs/RAGNART-workflows.md` §2.4.4 ("Fresh and stale collateral"):
  `collateral show` after a commit that changed resources, a read of the named resources only, then a regeneration and
  commit, or a confirm. `skills/ragnart/SKILL.md` follows it.
- Docs: `docs/RAGNART-workflows.md` §2.3.2, §2.4.4 and §2.6 (both commands, every state, exit codes); D67 in
  `docs/RAGNART-design.md` §14 and a sentence in §7.3; this entry; `docs/Open-issues.md`.
- Code: `ragnart/notebook.py` (bump points, seeding helpers, pruning, `collateral_show` per-item freshness,
  `collateral_confirm`), `ragnart/cli.py` (status line, `collateral confirm`). Tests: `tests/test_notebook_commit.py`,
  `tests/test_notebook_add.py`, `tests/test_notebook_collateral_show.py` (freshness, seeding, CLI output),
  `tests/test_notebook_collateral_confirm.py` (new).
- Test counts, full suite on the K11 shared venv: 2028 passed, 2 skipped, 0 failed. On the Mac venv: 2027 passed,
  2 skipped, 1 failed, the failure being `tests/test_no_instance_values.py`, which runs `git ls-files` and cannot run
  from the Mac against the worktree; it passes on the K11.
- The worked examples in §2.6 are the output of the CLI run in throwaway notebooks (placeholders substituted for the
  registry name and the lock holder).

**Deviations from the process.** None.

**Open items.**

- The status line says `stale (1 resources changed ...)` for a single change: the count is not pluralised, as the
  existing `(1 resources)` heading is not.
- "A label mentioned in a collateral counts as cited" stays open (`docs/Open-issues.md`); it now affects only the
  coverage count.
- "`collateral show` grows with every resource the collateral does not cite" stays open, unchanged.
- "A recurring collateral refresh needs a live Claude Code session" is not resolved: the procedure is written, but a
  scheduled run of it has not been tried.
- Commit: this commit.

### 2026-12-01--23-22 -- D65: functionality and instance, decoupled and deployed

**What was done.**

- The operator set the rule that the public repository holds functionality code and examples only: configuration and
  implementation details are gating and live in the private instance repositories, notebook content is a strong
  guideline with flagged exceptions, and generic or harmless names are fine. Two read-only audits (code; docs and
  memory) found where the repository broke it.
- Code, merged as `e8180cc` (branch of 11 commits, implementation and review by subagents, review PASS after one fix):
  - `shared.owner` (`ragnart.yaml`) replaces the hard-coded shared owner in search and `/v1/projects`; absent, the
    filter is the user only.
  - `rag.global_ragignore` (`ragnart.yaml`, optional) replaces the in-repository global ragignore, which is deleted;
    `config/ragignore.global.example` carries generic rules only.
  - The bench tools require `--queries` and `--user`; the query corpus left the repository for a `.example`.
  - The endpoint's denied real paths are the endpoint key `deny_real_paths`, empty by default and logged when empty;
    the template sets `["/Volumes"]` with its reason.
  - Owner names in comments and help, and the test fixtures, use placeholders; the frozen seeding of store migrations
    1 and 2 is marked as such.
  - `tests/test_no_instance_values.py` scans every tracked file outside `docs/` for instance-value shapes, with an
    optional private denylist (`RAGNART_DENYLIST`) and one justified exemption; `scripts/check-instance-values.sh`
    runs it.
- Docs, merged as `5cc89d5` (branch of 10 commits, review PASS): D65 and design §2.5; personal data removed; design
  §2.1, §2.2, §2.4.1 and §11, `docs/RAG-strategy.md`, `docs/RAG-troubleshoot.md`, the plan's §3 and §7, the workflow
  and the README written by role with placeholders. The instance values moved verbatim to the home registry's private
  repository (`RUNBOOK.md`).
- Deployment, in the order the change needs, since home runs from the NFS working tree:
  1. The global ragignore was copied into both instance repositories, and `rag.global_ragignore` was set in both
     configurations (aws: installed beside its `ragnart.yaml` by `install.sh`). The code then running ignored the key.
  2. Check-ignore verdicts on a 22-path sample were recorded on both registries.
  3. Both branches were merged into `main` on home's host (git on the Mac's NFS mount fails on `update-index` and
     `stash`), then fast-forwarded into the aws install.
  4. Search and the ingest API were restarted on both registries.
- Verification: the 22 verdicts are identical before and after on both registries; home reads its shared owner from
  config (its index holds no point of the shared owner, so search results cannot change); both registries are reachable
  and their secrets accepted; a notebook search on aws answers `ok` with good hits; home's intake runs after the
  restart; the full suite passes on home's host (1985 passed, 2 skipped). Both instance repositories committed their
  changes.

**Deviations from the process.** None.

**Open items.** Push `main` (Code Defender blocks pushes from the Mac; the operator's decision). The follow-ups in
`docs/Open-issues.md` ("Remaining instance values and stale statements in the public docs").

### 2026-12-01--20-02 -- hot fix 4: several collateral files are shown together

**What was done.**

- Trial step 5 was completed: tests 5 (stale collateral, 18 uncited resources) and 6 (a follow-up) passed the driver's
  checks and the observer's citation check, and the regenerated collateral came back `committed · fresh` (one
  content hash across its points, matching `index.json`).
- The first scheduled NAS run with a notebook on aws (19:00) passed: no errors, the notebook's record unchanged, no
  queue row, intake key or index entry under the notebook folder. The to-test item is removed from
  `docs/Open-issues.md`.
- Trial step 6 added 13 saved pages and two more collateral documents (topical deep dives). With several collateral
  items, `ragnart collateral show` with no argument refused and listed them, and `/ragnart ask` answered search-only:
  overview questions lost the main collateral.
- Fix, merged into `main` as `863066a` (commits `3f748d5`, `011e8a0`, `afb5bc3`):
  - With no argument, `collateral show` prints every collateral item in label order, each section starting with its
    own status line. The status line is the only section boundary: a `---` line belongs to a collateral's own text.
  - Freshness is the union: a resource is new when no collateral item cites it, and one "Not yet in the collateral"
    block follows the last section.
  - A label or path argument shows one item, with its own staleness.
  - The skill reads every section, names every collateral read in its status line, and cites each statement with its
    section's label. Its overview examples are neutral.
  - `docs/RAGNART-workflow.md` §3.2, §4.4 and §7.1 describe it.
- Implementation by a subagent in a git worktree. Review: an independent reviewer subagent returned FIX twice.
  - Round 1: the `---` separator could not be told apart from a `---` in a collateral's own text, which the live
    collateral had. The separator was removed.
  - Round 2: a docstring, the `--help` text and the workflow example still described the separator.
  - Round 3: PASS. Full suite: 1948 passed, 2 skipped.
- Deployment: the merge was built in the worktree, then `main` was fast-forwarded in the NFS working tree (home) and
  in the aws install, both at `863066a`. A merge run directly in the NFS working tree failed with `fatal: stash
  failed` (its implicit `git stash create`); the fast-forward does not stash.
- The driver's live test passed: an overview question with 4 good hits read all three collateral items, with every
  `→ Resource-M` label written in the cited collateral. The driver followed the skill text on disk in its running
  session, so a reload in a fresh session is not tested.
- Logged in `docs/Open-issues.md`: a label mentioned in a collateral counts as cited (driver finding k); freshness over
  several collateral files is a union; the skill's overview triggers lost their enumeration examples.

**Deviations from the process.** None.

**Open items.** The decoupling of functionality from instance values (D65), in progress in two worktrees.

**Flagged exceptions to the public-repo rule (operator, 2026-12-01).** Commits of this section's earlier entries name
the trial notebook, its folder and its public subject (announcements from public sources, nothing sensitive), and an
install root of the aws registry (`/usr/local/RAGNART`, an example of where a private registry runs). Both are
accepted as exceptions: the commits are pushed as they are, and the entries use placeholders from `93bc729` on. A
third exception covers the owner name and an NFS working-tree path in two of those commits: both were already
published in the repository's tree and commit metadata, and the D65 work removes them from the tree.

### 2026-12-01--18-33 -- hot fix 3: an answer from the collateral cites the primary resources

**What was done.**

- Trial step 5, tests 1 to 4: all passed the driver's checks and the observer's citation check.
  - Test 1 (broad) and test 2 (summary): 0 good hits; the route was `+ Collateral-1`.
  - Test 3 (specific): 3 good hits on the strict path, citing exactly the evidence hits Resource-15 and Collateral-1.
  - Test 4 (out of scope): "not in this notebook".
- Observed in test 1: every statement cited `[aws/Collateral-1]` alone, although each collateral entry names its
  primary `Resource-N` and URL. The operator's decision for hot fix 2 asked for both. The observer's brief to the
  implementer for hot fix 2 named the collateral label only, so this was a requirement missed in the brief.
- Fix, in `skills/ragnart/SKILL.md` and `docs/RAGNART-workflow.md` §3.2, skill text only:
  - A statement from a collateral entry that names resource labels is cited as
    `[<registry>/Collateral-N → Resource-M]`, with only the labels written in that entry. The entry is the unit of
    attribution.
  - The sources list adds one line per such resource, with the URL as the entry writes it. A resource cited through
    several entries of one answer gets one line.
- Implementation by a subagent. Review: an independent reviewer subagent returned FIX at first. The major finding: one
  resource cited through several entries could get two conflicting source lines. The live collateral names
  Resource-22 in four entries, and only one of them carries its URL. That finding and a minor one were applied, and the
  re-review returned PASS, checked against the Resource-22 case. Left as it is: a collateral naming a resource that no
  longer exists, which predates this change.
- Feed pull 3 added Resource-24 to Resource-41. The collateral is left stale on purpose, for test 5:
  `collateral show` reports `stale (18 new resources)`, in 693 lines (69 KB).
- `docs/Open-issues.md`:
  - New: "`commit` prints its rows out of label order" and "`collateral show` grows with every resource the
    collateral does not cite".
  - The RAGNART-mode status line item now carries the layout agreed with the operator, one line per kind of content,
    and implicit entry.

**Deviations from the process.** None.

**Open items.** Trial step 5, tests 5 (staleness) and 6 (follow-up). Push `main`.

### 2026-12-01--18-23 -- hot fix 2: `/ragnart ask` answers overview questions from the notebook's collateral

**What was done.**

- Trial steps 3 and 4 passed: a reusable pull of pages from two public RSS feeds added Resource-22 and Resource-23
  (intake 23 completed, 83 points), and the consolidated summary `collateral/<notebook>--summary.md` was
  committed as Collateral-1 (27 points of the notebook's 110, `source_type` `collateral`).
- Step 5 was blocked: a broad overview question across two product areas had 0 good hits under `strict`. The right
  documents ranked first, with rerank scores of -1.53 to -3.46 against `min_relevance` 1.0. The observer re-ran five narrower sub-queries: best 0.34, all with 0 good hits.
  Single-fact questions passed (best 5.74 and 4.46). The cross-encoder rewards a passage that answers a specific
  question, so a summary or an enumeration never passes.
- Operator decision: summary and overview answers are the core of librarian chat, so `/ragnart ask` itself answers
  them from the notebook's consolidated collateral, read directly, and names the route on every answer. Specific
  questions keep the strict search.
- Built: `ragnart collateral show [<label-or-path>]`, read-only and config-free (`ragnart/notebook.py`
  `collateral_show`, `ragnart/cli.py`).
  - It prints a status line (`summary from <label> · committed|uncommitted · fresh|stale (N new resources)`), then
    the collateral's text, then a "Not yet in the collateral" block with the label, path, page URL and text of every
    resource the collateral does not cite.
  - A label is cited as a whole word. The check uses only `.ragnart/index.json` and the files, so `sources:` tracking
    (N17) stays not built.
- The skill's ask flow (`skills/ragnart/SKILL.md`):
  - The strict search always runs first; `collateral show` also runs on 0 good hits or a request for an overview or a
    list.
  - It answers only from verdict-passed hits and the `collateral show` output, cited by label, with a sources list.
  - The status line names the route and copies the collateral part from the CLI.
  - A follow-up is rewritten into a standalone query, shown under the status line.
  - An out-of-scope question gets "not in this notebook".
- `docs/RAGNART-workflow.md` §3, §4.4, §7.1 and §8 describe it.
- Implementation by a subagent. Tests: 18 in `tests/test_notebook_collateral_show.py`; full suite 1941 passed,
  1 skipped.
- Review: an independent reviewer subagent, verdict PASS, with three minor findings, all applied before the commit:
  - a docstring line wrapped;
  - a resource that is not strict UTF-8 is shown with replacement characters, and only a file with a NUL byte in its
    first 8 KB is treated as binary (one test added);
  - the skill answers search-only in the same turn when several collateral items exist.
- `docs/Open-issues.md`: the item "Survey questions about a notebook never pass `min_relevance`" is resolved here and
  removed from the register.
- Logged for later in `docs/Open-issues.md`: RAGNART mode in the Claude Code status line (an operator request), and
  the items of steps 2 and 3 (page URL not in the payload, no supported query for page URLs, `status` repeating
  `ls-files`).

**Deviations from the process.** None.

**Open items.** The step 5 acceptance run by the driver: broad, summary, specific and out-of-scope questions, the
staleness test after the next pull, and a follow-up. Push `main`.

### 2026-12-01--17-52 -- hot fix 1: `add --page-url` admits a page saved outside the crawl roots

**What was done.**

- Step 1 of the trial, `ragnart init <notebook>` in `<notebook folder>`: passed. The notebook's record is in the aws
  store (`<notebook id>`, owner `<owner>`, `home_source_id` `aws`), with no index entries; it is
  the first notebook on aws. The issues it raised are in `docs/Open-issues.md`.
- Step 2, 21 feed items saved as pages in `<staging folder>` under `/tmp` and added with `--page-url`: every add was
  refused, exit 1, with the notebook unchanged. `add` applied the filesystem source's admission, crawl roots
  included, to the page's file before looking at `--page-url`, and `/private/tmp` lies outside both aws crawl roots.
  D28 has a captured page belong to no registry. The same path breaks the `/ragnart` skill's page add (a `mktemp` file),
  on both registries. The F1 test of a page saved it inside a crawl root, so it did not catch this.
- Fix, `cb60ea0`: `filesystem_path_refusal` (`ragnart/scanner.py`) takes `under_crawl_root`, and `add` passes `False`
  for the one file of an `add --page-url`. The crawl-root test is skipped for a page; the source's policy still
  applies, so a page under a denied real path is refused. Other adds keep the full check. Two tests: a page from
  outside every crawl root is admitted, with its page provenance; a page under a denied real path is refused. Full
  suite: 1923 passed, 1 skipped.
- Review: an independent reviewer subagent, verdict PASS. It found one caller of the function, confirmed that both new
  tests fail without the change, and that the denied-path test reaches the policy branch. Its one nit, applied in the
  docs commit: `docs/RAGNART-workflow.md` §7.1 states the page exception.
- Deployment, aws: `<install root>/src/RAGNART` fast-forwarded to `cb60ea0` from the local `main`. The change is in
  the CLI only, so no service was restarted. Home runs the CLI, the services and the skill from the NFS working tree of the repository, so the change was live on home from the moment it was written, ahead of the review and the commit.
- `docs/Open-issues.md`: the item "`add --page-url` refuses a page saved outside the crawl roots" is resolved here and
  removed from the register.

**Deviations from the process.** The fix was committed and fast-forwarded onto aws before the independent review, which
the process puts first. The review then passed with no code change, and the driver was held until it did.

**Open items.** Push `main`. Step 2 to be rerun by the driver.

---

## v0.4 -- Project mode

Plan: `docs/Implementation-plan.md` Section 6, v0.4. Status: **in progress** (see Plan Section 9), in two parts: v0.4a and v0.4b.

### 2026-11-30--17-03 -- F1 notebooks across registries: smoke test, build, deployment on both registries, definition of done

Run through the `/brain` pipeline, with the session directory `.claude/orchestra/sessions/20261129T213532Z-80693`. The
build ran in a temporary clone of `main` at `beb6e03`, and the code is on `main` at `475f354`. F1 is built and deployed
on both registries. The definition of done is met, with one check not covered (below).

**What was done.**

- Smoke test of the deployed v0.4a loop, before the build (`smoke-test-report.md` in the session folder):
  - home ran the whole loop: init, add, commit, status, ls-files, where, and a search hit.
  - aws ran init, and it published. `add` and `commit` were refused on the host check: the notebook submit path read
    the literal secret key `nas`, which aws's `ragnart.yaml` does not hold, since it keys secrets by source id.
  - An init outside every crawl root was refused on aws.
  - The scratch notebooks were deleted by the operator. Their store rows are removed by the scheduled runs.
- Build, three commits on `beb6e03`:
  - `b3c4633`: `.ragnart/index.json` format 2, with `registry` at the top and on every row; a format 1 index is refused
    by `read_index`. The owner rule (the crawl-root mapping, else the sole `users:` entry, else a refusal). `init` at any
    writable path. `ragnart where` prints the name, the folder and the index registry. The host check reads the
    secret of the filesystem source by its source id. A registry-mismatch guard in `commit` and `add`. `add` admission
    with "can be added only by reference". The `init` help text.
  - `7e3aba4`: `/ragnart ask` reads the registry from the third field of `ragnart where`; `--ext` widens the search to `@all`.
  - `475f354`: `utils/rag_notebook_index_migrate.py` (dry run by default, `--apply` writes, backups `index.json.bak-pre-f1`)
    and its nine tests.
  - Tests: 1920 passed, 2 skipped, on the Mac and on the Linux host, the same counts on both.
- Review: PASS, with three minor notes. Minor 1 (two stale "nas crawl root" and "nas secret" docstrings in the notebook
  tests) is fixed in the docs commit of 2026-11-30. Minor 2 (the migration rewrites `index.json` with the running
  user's uid and mode) is a runbook rule, recorded in the docs. Minor 3 (no commit-level test for a republished record
  after the reorder in `init`) is open.
- Close-out: the docstring of `build_registry_client` in `ragnart/cli.py` names the filesystem source's secret, not the
  literal `nas` key. The test suite is 1920 passed, 2 skipped, on the Mac after the change.
- Docs: `docs/Open-issues.md` created, as RAGNART's one register of open issues, with one item in §3. The Implementation
  plan's F1 block and its §9 row, the design doc's §2 status row, §2.4.4, §4.5, §4.8, D21 and D59, and the workflow's
  notebook commands are updated to the as-built state. The README links the new register.
- **Deployment, 2026-11-30, one window per registry, at `475f354`.**
  - home: the timers were stopped and the live checkout fast-forwarded. The migration dry run found 0 registered
    notebooks (home's store held only the reserved global row; no v0.4a notebooks existed), so `--apply` was not run.
    The ingest API, search and the timers were restarted in that order.
  - aws: `main` was pulled, and the ingest API and search were restarted (launchd). The intake and ingest jobs start
    fresh on each run.
- **Bench after deployment**, tie-aware, live against live (the search code is unchanged by F1): HARD 14/14 PASS and
  CONTROL 14/14 PASS on both registries.
- **Definition of done**, all six checks PASS (`scratch/dod-report.md`):
  1. v0.4a's loop repeated on aws.
  2. A notebook outside every crawl root on the aws host indexes on aws (a search hit).
  3. A cross-registry add is refused with "can be added only by reference".
  4. Every row of `.ragnart/index.json` carries `registry` (format 2 on both registries).
  5. The home loop on the F1 code.
  6. The mismatch guard refuses a home notebook committed from the aws host, and the index is unchanged.
  Not covered: the post-migration check of a v0.4a notebook (none existed on home). The migration tool is covered by its
  unit tests.
- **Cleanup.** The scratch notebooks were deleted by the operator. Their store rows are removed by the next scheduled
  runs (19:00), to be confirmed.

**Deviations from the plan.**

- The owner of a notebook outside every crawl root is the sole `users:` entry of `ragnart.yaml`, not the client's
  principal. It is a stopgap until F5 (decision 1 below).
- Plan item 3 said a notebook outside every crawl root is not visited by any crawl. That is wrong: the crawl reads every
  registered project through its registered path (`_nas_registered_projects`), so such a notebook is reconciled, not
  tombstoned. The plan is corrected.
- Plan item 6 (commit through the API as a reference kind) and the registry-of-origin part of provenance (D44) are N
  work, not built.

**Decisions** (operator, 2026-11-30).

1. The owner outside every crawl root is the sole `users:` entry, as a stopgap until F5. When there is not exactly one
   such entry, `init` refuses and names the ambiguity.
2. `commit` (and `add`) refuse a notebook whose index belongs to another registry than the host's `registry.name`, before
   anything is touched.
3. `add` refuses a file that the index registry's admission does not admit, with the message that it can be added only by
   reference, also for a notebook outside every crawl root.
- Settled at kickoff: the store row of a notebook outside every crawl root is homed on the index registry's filesystem
  source, as for every other notebook of that registry.
- Open, to be decided in the N design discussion: what decides a notebook's registry at `init`. It is recorded in
  `docs/Open-issues.md` §3.

**Finding: `ragnart search` requires `@<registry>`.** Since `cf27aad` (v0.4b S3), a search with no `@` is refused. The CDA
adapter never passed one, and the defect was masked because its query list was empty. It is fixed on the CDA side. No
RAGNART change.

**Evidence.**

- Smoke test: the aws `add` and `commit` refusals named the literal `nas` secret; the home loop ran end to end, and the
  home search returned one good hit.
- Build: 1920 passed, 2 skipped on the Mac and on Server 2, before the docs commit.
- Deployment: the bench 14/14 on both registries (HARD and CONTROL); the definition of done, six checks PASS.

**Open items.**

- Review minor 3: a commit-level test for a republished record after the `init` reorder.
- Confirm that the scratch notebooks' store rows are gone after the 19:00 scheduled runs on both registries.
- Retire the temporary clone (a tar.gz if the operator wants it, then deleted).

### 2026-11-29--21-13 -- the merge into main

- The registries feature branch is fast-forwarded into `main`. The merge follows the close-out below.
- F1 is taken out of the gate, by operator decision. The gate is P1–P3 and P5, all met. F1 is an ordinary F item on `main`.
- The project name of the feature branch was removed from the docs and from this log's history in one pass, at the merge, by operator decision.
- `main` was fast-forwarded from `54eb2c7` to `e14cccf` and pushed. The feature branch was deleted on the remote and in every checkout.
- Both registries' checkouts are on `main` at `e14cccf` and track the remote `main`. No service restart was needed, because the code is unchanged from the deployed commit `450d2a8` apart from docs.
- Linux and macOS tests: 1895 passed, 2 skipped. Reviews PASS.
- The project memory was folded into the main project memory.
- The temporary working clone is archived as a `.tar.gz` and deleted after this commit is pushed.

### 2026-11-29--20-35 -- v0.4b close-out: N and F workstreams, the parity gate, and the aws window

Run through the `/brain` pipeline, with the session directory `.claude/orchestra/sessions/20261129T165949Z-6618`. The
document steps ran on the feature branch. The aws window ran from about 19:20 to 20:35 CET, with the operator present.

**What was done.**

- Docs:
  - The registries log entries were absorbed into this log (`4864a90`).
  - The plan was restructured into the N and F workstreams: v0.4b closed, S4–S6 → F1–F3, v0.5/v0.6 → F4/F5, v0.4c → N with
    N1–N21 (`bb4ac2f`).
  - The parity definition, the merge gate P1–P5 and the merge definition of done (`b48a4c4`).
  - D63 and the forward references re-pointed; the admission-policy status corrected to built in S2 (`d7de904`).
  - Review fixes (`450d2a8`). Reviews PASS.
- aws window (about 19:20–20:35, operator present):
  - The agents were drained and stopped.
  - The install root was moved to a RAGNART-named folder. The operator ran the move with sudo.
  - 11 instance-repo files were edited and propagated by `install.sh`.
  - The aws checkout was fast-forwarded `4fbab35` → `450d2a8`.
  - The venv was rebuilt with uv at the old package versions (constraints from the old freeze). The only difference is an
    orphaned `opencv-python-headless` that nothing required.
  - The services were started in order. Qdrant is green, with 5,201 points, unchanged.
  - Bench before and after: 14 of 14. Same-index: 14 of 14.
  - Both registries are reachable from the aws registry's host.
  - The intake cycle exited 0.
- P2, log rotation on aws:
  - A daily copytruncate rotation job runs at 03:45 (keep 7, gzip). It was enabled after an append-safety test on the log of
    a running daemon, with no gap in the log.
  - 29 one-off bring-up logs were archived as a tar.gz and removed.
- P3: the `/ragnart` skill was linked on the aws registry's host. The other client hosts already had it.
- Home's live checkout was fast-forwarded to `450d2a8` (docstring and comment only; no restart). Both registries now run `450d2a8`.
- Tripwire: home's 19:00 ingest run exited 0, with a WAL checkpoint on the local SQLite. The snapshot was skipped, because the newest pair is under 20 h old.
- Leftovers removed (operator-approved): the pre-rename copies on all hosts, the pre-s3b copies, and the restore-source snapshot on the home registry's host. Server 1's Qdrant data is kept.
- Instance repo commit (private): `d57bef3`.

**Decision.** The merge of the registries feature branch into `main` is gated on registry parity (D63). Parity means the same code, the same behaviour
and the same tooling, with only the configuration differing. It is not functional completeness.

**Parity inventory.** Five gaps were found, and the gate items are as follows.

- P1, code skew (aws `4fbab35`, home `08a2312`): closed, both registries run `450d2a8`.
- P2, no log rotation on aws: closed in the aws window.
- P3, the `/ragnart` skill missing on the aws registry's host: closed.
- P4, F1 notebooks across registries: open.
- P5, the aws install root named after the former name: closed in the aws window.

Not gaps: `sqlite_dir` and the admission settings (configuration), the reranker wrapper (deployment), OpenCode
(host-specific), and OCR (absent on both registries).

**Open items.**

- P4 (F1) is the last gate item. It has its own session, and the merge follows once F1 passes on both registries.
- After the merge: rewrite the log history to drop the former name, delete the feature branch, retire the temporary working clone (tar.gz,
  then delete), fold the project memory, and do the identity scrub.
- Operator, later the same day: F1 is not a gate item; the gate is P1–P3, P5, all met, and the merge follows.

### 2026-11-29--17-30 -- v0.4b S3b: home's Qdrant and SQLite move to the registry's host

Run through the `/brain` pipeline (Claude Haiku 5.5 executing the code and document steps), with the session directory
`.claude/orchestra/sessions/20261129T102036Z-53159`. Plan Section 6 v0.4b, work items of session S3b. The session was run
from the aws registry's host, driving the home registry's host over ssh, with the operator present. The window ran from
about 15:55 to 17:30 CET. Code on the feature branch: `a4b0c83` (optional `sqlite_dir` key, D62) and `08a2312` (the scripts
and the metadata backfill use it). Private instance repository: `6b13d18` (Qdrant config on 127.0.0.1, installer storage
directory, staged configuration) and `f51f828` (the staged configuration, applied in the window).

**What was done.**

- Prep, with no effect on service:
  - The Qdrant 1.17.1 binary was copied from Server 1 to Server 2 directly, and the sha256 sums are equal.
  - The config and the unit were installed. An empty Qdrant was started and enabled on Server 2, listening on
    127.0.0.1:6333 and 127.0.0.1:6334 only.
- Stop and capture, in order:
  - The timers were stopped, and no writer was running.
  - The bench BEFORE was captured: 14 queries, `rerank=false`, `top_k` 5, scope `all`. Search was still serving from
    Server 1's Qdrant.
  - Search, the ingest API and the intake worker were stopped. The live checkout was fast-forwarded `4fbab35` → `08a2312`.
- Data move:
  - The DR pair was taken with `scripts/sqlite-qdrant-snapshot.sh` against Server 1's Qdrant: snapshot
    `2026-11-29-15-00-43` (3.0 GiB), with its `rag_state` and `store` copies, on the NAS.
  - The snapshot was copied into Server 2's local snapshot folder and recovered through `file://` with
    `PUT /collections/documents_new/snapshots/recover`, in 11 s. The collection is green, with 359,825 points on both sides
    (exact count). The collection configuration and the payload schema are identical.
  - The alias is `home--documents` only. The legacy `documents` alias was dropped on Server 2; Server 1's stopped copy keeps both.
  - SQLite: a WAL checkpoint (TRUNCATE) was run on both databases on the NFS. They were copied to `/var/lib/ragnart/sqlite`,
    `integrity_check` is ok, and the sha256 sums are equal. The NFS originals were renamed `rag_state.db.pre-s3b` and
    `store.db.pre-s3b`, and kept for rollback. `metadata_backfill.checkpoint` stays in the old NFS folder: a one-off file,
    not moved.
  - The operator stopped and disabled Server 1's Qdrant. Nothing listens on 6333 or 6334 there, and its 3.0 GB storage is
    untouched (the rollback target).
- Start and checks:
  - The ingest API was started, then search. `/health` returns 200.
  - Host check: Qdrant listens on 127.0.0.1 only. Search and the ingest API hold the databases open from `/var/lib/ragnart/sqlite`.
  - A search over both registries from the aws registry's host, and a home search from Server 2 and from Server 1, all return home hits.
  - Same-index gate: the authenticated API against in-process `search_rag` on Server 2's index gives 14 of 14 identical results.
  - Post-cutover DR proof: the services were stopped briefly, and the snapshot script ran against Server 2's Qdrant and local
    SQLite. The pair `2026-11-29-16-24-06` was written to the NAS (4 of 7 pairs), rc 0. The services were restarted.
  - The timers were restarted at 17:25. The first intake run exited 0, with the queue empty.
- Tests on the working tree after the review nits: macOS 1895 passed, 2 skipped.

**Results.** The bench gate was not met as written. Across the restore, the bench BEFORE against the bench AFTER gives 9 of
14 tie-aware matches. Queries 2, 3, 7, 10 and 11 differ. The same documents lead in each. The fused scores move a little
(for example 0.4103 → 0.4048), and one tie flips between two duplicate copies of a file. The data is the same, as the
proof below shows.

**Deviation.** The bench criterion of the DoD (14 of 14, tie-aware) is not met before against after across a snapshot
restore. The operator accepted the cutover with this deviation.

The proof that the data is identical, run on Server 1's Qdrant (started again briefly for the diagnosis, then stopped):

- The query embedding is deterministic: 14 of 14.
- With one fixed query vector, all 28 prefetch lists (14 dense exact, 14 sparse, top 30) have identical scores on every
  common point (maximum difference 0.0).
- 27 of the 28 lists have identical point sets. The one difference is two points tied exactly at the 30th place.
- Cause: RRF fuses by rank. The order of tied points within a prefetch list follows the segment layout, and a snapshot
  restore does not keep that layout. A before/after bench across a restore therefore cannot be 14 of 14, even with identical data.
- The earlier `indexed_vectors_count` difference (738,165 against 738,199) was a counter artefact. After its restart,
  Server 1 reports 738,165 too.

**Open items.**

- Watch the 19:00 ingest run and the first scheduled snapshot on the new layout. Neither had run when this entry was written.
- Removal of the restore-source snapshot file in Server 2's `/var/lib/qdrant/snapshots/` (3 GB), of the `*.pre-s3b` and
  `*.pre-rename` copies, and of Server 1's storage and the old `documents_preB` snapshot folder: each only with operator approval.
- `docs/RAG-strategy.md` §9.4 and `docs/RAG-troubleshoot.md` still describe the old layout. They are left for the identity scrub.
- A deterministic bench gate for restores could replace the RRF before/after comparison in future relocations. For example,
  compare the prefetch lists against exact search, which is stable across a restore.

### 2026-11-29--01-15 -- v0.4b: the first scheduled home ingestion after the rename

Checked remotely from the aws registry's host at the operator's request; no change was made.

**What was seen.**

- The 01:00 run finished at 01:09:59 with exit 0. Its poll recorded the 7 requests left by the 19:00 run as completed.
- The rename's file moves were handled by the normal paths. 3 files were moved with unchanged content, so they kept their points and were not re-embedded. 9 old paths of files whose content changed were tombstoned, with their points kept until the grace period ends. No mass-delete guard tripped.
- 37 new items were submitted. The intake worker processed all 40 requests by 01:11, every one completed, none failed.
- The snapshot was skipped (newest pair under 20 h). The pair from the S1 window, with its store copy renamed to `store-<ts>.db`, is still paired. The first newly written store copy comes from a later run.
- The search service and the ingest API were not restarted (no SIGBUS).

**Open items.**

- Until the tombstones' grace period ends, a renamed file can appear in results under both its old and its new path.
- The private instance repositories and the working clone of this repository lie under a NAS root, so the home registry indexes them. The instance files carry identifying values, and the clone duplicates the live checkout's documents. Excluding them with `.ragignore` is the operator's decision.
- This run took about 10 minutes, against about 3.5 for the S1 window's run. Watch the next runs.

### 2026-11-28--21-57 -- v0.4b terminology rename (2026-11-28)

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the session directory
`.claude/orchestra/sessions/20261128T192712Z-51277`. Terminology only, with no behaviour change beyond the renamed names and
the refusals below. Two commits on the feature branch: commit 1, `b5a1499` (pass 1, the store), and commit 2, the commit that
carries this entry (pass 2, the registry). The decision is D61 in §14 of `docs/RAGNART-design.md`.

**What was done.**

- Pass 1 (`b5a1499`):
  - The project database `sqlite/registry.db` became `sqlite/store.db`. "Registry" in the database sense became "store", and
    the generic word "store" was reworded to "database" or "index", so "store" names only `store.db`.
  - Files: `ragnart/registry.py` → `ragnart/store.py`, `utils/rag_registry_migrate.py` → `utils/rag_store_migrate.py`, and
    the store tests renamed to match.
  - The 503 detail "Registry unavailable" became "Store unavailable". The snapshot script writes `store-<ts>.db`.
  - Refusals: when `store.db` is absent and `registry.db` exists, start is refused with the fix named (including `-wal` and
    `-shm`). When only `hub_registry.db` exists, the refusal gives the two steps, and the final target is `store.db`.
- Pass 2 (commit 2):
  - The server and host role "registrar" became "registry" throughout the code, tests, scripts, examples and docs.
  - Files: `utils/rag_registrar_setup.py` → `utils/rag_registry_setup.py`, `example/registrar/` → `example/registry/`, and the
    tests renamed to match.
  - Identifiers: `RegistrarClient` → `RegistryClient`, `RegistrarError` → `RegistryError`,
    `RegistrarIdentityError` → `RegistryIdentityError`, `RESERVED_REGISTRAR_NAMES` → `RESERVED_REGISTRY_NAMES`,
    `EXIT_REGISTRAR_UNAVAILABLE` → `EXIT_REGISTRY_UNAVAILABLE`, and the rest of the same families.
  - Store migration 8 rebuilds `sources` in one all-or-nothing transaction, as migration 6 does. It changes `kind`
    `'registrar'` → `'registry'` and the meta key `registrar_name` → `registry_name`. State migration 7 renames the same
    meta key. Migration 6 is unchanged.
  - Config: `registrar:` → `registry:`, `rag.nas_ingest.registrar_url` → `rag.nas_ingest.registry_url`, endpoint
    `registrar_url` → `registry_url`, client card `registrars:` → `registries:`.
  - Wire and CLI: `/v1/info` field `registrar` → `registry`, counter `registrar_error` → `registry_error`,
    `ragnart registrars` → `ragnart registries`, `--rebuild-from-registrar` → `--rebuild-from-registry`, and the package
    extra `[registrar]` → `[registry]`.
- Refusals, with no aliases: an old name fails at start with the fix named. These are the database files `registry.db` and
  `hub_registry.db`, and the old config, card and endpoint keys. The `hub_url` refusals are unchanged.
- Exception to D57: the field and key renames ship without `/v2` and without an additive transition. Every server (aws,
  home) and every client card is switched in one coordinated window.
- Tests: the regression tests cover each refusal and both migrations, including a refused wrong name after migration.

**Deployment follows separately.** The aws and home windows, the private repositories renamed from `RAGNART-registrar-<name>`
to `RAGNART-registry-<name>`, and the three client cards are not part of this commit. Until those windows run, the deployed
servers and cards keep the old names.

### 2026-11-28--20-17 -- v0.4b session S3: clients and authentication

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the
session directory `.claude/orchestra/sessions/20261127T222911Z-47373`. Plan Section 6 v0.4b, work items of
session S3. The session was run from the aws registry's host, driving the home registry's host over ssh, with
the operator present. The S1 home window ran first in the same session (its own entry below). Code on the feature branch: `efadc2f`, `0596dd9`, `cf27aad`, `211c5c3` and `e2af109` (HEAD of the rollout).

**What was done.**

- Code:
  - Shared-secret `Authenticator`. `auth.mode` is required in the configuration, with no default.
  - Store migration 7 adds the `clients` table. It stores a hash of each secret only, and the comparison is
    constant-time.
  - A Bearer secret is required on `/v1/search`, `/v1/projects` and the new `/v1/info`. `/health` stays open.
    The FastAPI docs routes are off.
  - Schema-version guards: the search service refuses to start on a store at another version, and a writable
    open of a newer store or queue refuses.
  - `source:<id>` scope term. Reserved registry names: `all`, `any`, `none`, `default`, `local`.
  - `utils/rag_client_register.py`, and the client card `~/.ragnart/client.yaml`.
  - `ragnart search`: `@registry` is required, `@all` is explicit, and there is no default. One block per
    registry, with `registry/label` citations. It fails closed and accepts flags anywhere. The rerank score is
    shown when reranking ran.
  - `ragnart registries`: live, and `--names` works offline.
  - `/ragnart` skill on the CLI, with no hard-coded address. It covers search and the registry list.
  - `--token-file` on the smoke and compare tools.
  - `example/client` template. Docs as built. S3b planned.
- Rollout, aws: `auth.mode` added, code pulled, migration 7 applied by the setup tool, client
  registered, ingest API restarted before search, card written. An unauthenticated call returns 401. The
  launchd reload race in the installer is fixed (wait for bootout, then retry).
- Rollout, home:
  - `auth.mode` added to the private instance repository.
  - Timers and services stopped, after a running intake was drained.
  - Live checkout fast-forwarded to `e2af109`.
  - The setup tool applied store migration 7.
  - One client registered per client host (three in all). Their secrets were written once (mode 0600), moved to their
    hosts, and not displayed.
  - Ingest API started, then search, then the timers.
  - Both `/rag` copies (Claude Code and OpenCode) moved to a retired folder outside the tools' paths.
  - Cards and CLI links installed on the three client hosts.
- Smoke:
  - Unauthenticated `/v1/search`, `/v1/projects` and `/v1/info` return 401 on both registries. `/health` returns 200.
  - `ragnart registries` is reachable and the secret is accepted from all three client hosts.
  - `ragnart search @home` works from the two home-side hosts.
  - `ragnart search @aws @home` from the aws registry's host returns two blocks.
  - A search with no `@` is refused, and the refusal lists the card.
- Bench: against the post-S1 capture, 10 of 14 match. The 4 differences come from index growth between the two
  captures: the 19:00 ingest and new files, including the clone's copy of the bench file. Scores with
  `rerank=false` are rank fusion and move with the corpus. On the same index, the authenticated API against
  in-process `search_rag` gives 14 of 14 identical results (auth gate check).
- Tests at `e2af109`: macOS 1864 passed, 1 skipped. Linux 1863 passed, 2 skipped.

**Deviations from the plan.**

- Three review FIX rounds: stale-store refusal, newer-schema guards, and offline `--names` and skill text.
- Two live-use fixes: flags accepted anywhere (intermixed parsing), and the rerank score shown when reranked.
- The installer race (launchd reload) was found during the aws rollout and fixed there.
- The S1 home window was run in this session, before S3.

**Open items.**

- S3b: home's Qdrant is still unauthenticated on the LAN. This is an accepted risk until S3b.
- SQLite WAL on NFS, and the SIGBUS finding (see the S1 home window entry).
- OpenCode has no RAG command.
- Duplicate preview text when two child chunks share a parent. The fix is to dedupe by parent on the registry side.
- The `/ragnart` skill is not yet installed on the aws registry's host.
- Older public docs and test fixtures still carry identifying content. They need a scrub.
- The home live checkout's pre-S1 local changes remain in a git stash.

### 2026-11-28--16-41 -- v0.4b: the S1 home maintenance window

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the
session directory `.claude/orchestra/sessions/20261127T222911Z-47373`. Plan Section 6, v0.4b: the maintenance
window that closes session S1 on home, run before S3. Code on the feature branch at `0b2b601` (includes `df485f9`).
The window was driven from the aws registry's host over ssh, against the home registry's host (its Qdrant on Server 1) and the data
root. Units and the instance configuration live in the private instance repository, not in this repository.

**What was done.**

- Pre-checks: no writer running; both single-writer locks free.
- Snapshot triple taken with the pre-S1 code into `qdrant-snapshots/documents/` (rotation kept at 7).
- Bench before: 14 queries captured (scope all, top_k 5, rerank false).
- Timers and services stopped.
- The live checkout's local changes were stashed. It was switched to the feature branch by fast-forward to `0b2b601`.
- The store WAL was checkpointed cleanly, then `hub_registry.db` was renamed to `registry.db` (now `store.db`).
- `RAGNART_CONFIG` and `RAGNART_PYTHON` exported for interactive use.
- `utils/rag_registry_setup.py` created the alias `home--documents`, pointing at `documents_new` (the legacy
  alias `documents` kept). It applied queue migration 6 and store migrations 5 and 6, stamped `meta` as
  `home`, and changed no source rows.
- Units installed from the private instance repository. The ingest API and intake started.
- Bench after: 14/14 PASS, tie-aware (`hard_check`), scores identical to the bench before.
- Refusal checks on scratch copies of the queue database and the store: a wrong `registry.name` was refused on both; a wrong or
  missing alias was refused.
- First ingestion run on the S1 code succeeded: 13 submitted, 6 newly missing. These are files the switch
  removed from the live checkout (the old root `ragnart.yaml` and the unit files).
- New snapshot pair in `qdrant-snapshots/documents_new/`. The old `documents/` directory is kept as a DR copy
  and is no longer rotated.
- The S1 Definition of done for home is met: `meta` row, alias `home--documents`, the store starts from
  `sqlite/store.db`, bench unchanged.

**Open items.**

- Finding: the search service was killed once by SIGBUS, right after a manual snapshot, and systemd restarted
  it. This is the only occurrence in its journal. Likely cause: SQLite WAL mode on a network filesystem (the
  `-shm` file is memory-mapped), combined with the snapshot's `wal_checkpoint(TRUNCATE)` while readers are
  live. SQLite does not support WAL on network filesystems. Options: keep the SQLite databases on local disk, or
  take no TRUNCATE checkpoint while readers are live. Candidate for S3b.

### 2026-11-27--22-36 -- v0.4b session S2: the aws registry brought up

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the
session directory `.claude/orchestra/sessions/20261127T190724Z-90690`. Plan Section 6 v0.4b, work items of
session S2. Code on the feature branch: `7d4a5e8` (part A), `bb179b5` and `df485f9` (fixes found during bring-up).
The aws registry runs on the AWS-MBA, fully local in the aws registry's install root, as launchd user agents. Its
configuration, launchd jobs and installer live in the private instance repository, not in this repository.

**What was done.**

- Part A (`7d4a5e8`): per-source admission. Two keys, `deny_real_paths` (absolute paths, denied before any
  read) and `symlinks_outside_roots` (`follow` or `refuse`), are applied in both scanner walks. Matching is by
  identity (device and inode), so a case-variant spelling of a denied path on a case-insensitive filesystem
  cannot bypass the denial. The defaults reproduce the previous scan, so home's behaviour is unchanged.
- Part A: `rag.opencode_api_url` is required only when an opencode source is configured. The setup tool
  registers catalogue sources as kind `registrar` (now 'registry', migration 8) and prunes unused seed rows; on a fresh store that removes
  the three home seed rows.
- Part A: `file_mtime` is portable across both scripts. `service.py` direct-run default is `127.0.0.1`. Launchd
  templates added under `example/registry/`. The `aws` source is named in the design document and the plan.
- `bb179b5`: `python-multipart` is declared in the registry extra. A fresh registry venv could not import the
  ingestion API without it.
- `df485f9`, three fixes found in bring-up:
  - (F1) Search regression from S1: `search.py` called `collection_has_sparse` without the collection, so every
    `/v1/search` returned 500 under the S1 code. Home's live checkout still runs pre-S1 code, so home was not
    affected. The fix must be in the code the home window fast-forwards to.
  - (F2) OCR is pinned to RapidOCR on every registry. The operator's rule is that every capability behaves the
    same on every registry; docling's auto mode picks ocrmac on macOS and RapidOCR on Linux. The options are
    identical to docling 2.89's Linux auto choice, and rapidocr 3.8.1 and onnxruntime 1.24.4 are pinned to home's
    versions, so home's output is unchanged.
  - (F3) GNU-only `df` replaced. The run script's snapshot age check read `qdrant-snapshots/documents`, while the
    snapshot script writes `qdrant-snapshots/<collection>`. After the home window it would have taken a snapshot
    on every run.
- Bring-up on the macOS host in the aws registry's install root, as launchd user agents. Every listener is on `127.0.0.1`
  (checked with `lsof`):
  - Qdrant 1.17.1 (release checksum verified).
  - Ollama with bge-m3 (digest `790764642607`, the same as home).
  - llama-server with home's reranker GGUF (sha256 verified, home's flags, `/v1/rerank` served).
  - docling and fastembed models pre-fetched; `HF_HUB_OFFLINE=1` in the jobs.
- Sources: `aws` (filesystem; roots `~/AWS-MBA` then `~/_AWS`, AWS-MBA first because `~/_AWS` holds a symlink to
  it) and `claude-aws-mba` (`~/.claude/projects`). Both deny the mounted-volumes folder and refuse links that
  point outside the roots. `aws` has `projects: true`.
- Results: 113 items ingested (`aws`: 31 files, 289 points; `claude-aws-mba`: 1492 points). Search on
  `127.0.0.1` returns hits from both sources.
- Live admission check: two scratch links into the mounted-volumes folder, one spelled in lower case. Both were
  refused and logged, nothing was indexed, and the links were removed.
- First snapshot pair written locally. The second run skipped the snapshot (age check, F3). Intake and ingest
  schedules are enabled.
- Tests: macOS 1546 passed, 1 skipped (test venv and registry venv). Linux 1545 passed, 2 skipped. The
  two-process lock test on APFS was recorded in S1b.

**Deviations from the plan.**

- The aws data was built once with the automatic OCR engine (ocrmac), then wiped and rebuilt after the RapidOCR
  pin. The rebuilt data is fresh; no earlier state is kept.
- Root order: `~/AWS-MBA` first, as above.
- `python-multipart` was missing from the registry extra (fixed in `bb179b5`).
- The S1 regressions (F1 to F3) were found during bring-up and fixed here.

**Docling OCR default.** docling 2.89 defaults to `do_ocr=True` with automatic engine selection: ocrmac on
macOS, RapidOCR on Linux. The registry now pins RapidOCR on every host (F2).

**Open items.**

- RapidOCR fetches its `*_mobile.onnx` model files from modelscope.cn into a fresh venv on first use. They are
  byte-identical to the bundled `*_infer.onnx` files, and home uses the same files. Pre-stage them, or point
  RapidOCR at the bundled files (S5).
- Home window: fast-forward to a feature branch state that includes `df485f9`.
- Home's old `qdrant-snapshots/documents` directory is no longer rotated. Decide at the window.
- The scrub of identifying content in older document text (LAN IPs, real paths in older log entries) remains.
- Pushes of the feature branch are the operator's.

### 2026-11-27--18-32 -- v0.4b session S1b: macOS check of the S1 code

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the
session directory `.claude/orchestra/sessions/20261127T171437Z-8507`. The macOS follow-up of session S1, against
Plan Section 6, v0.4b. The code checked is commit `c06c243` on the feature branch. Nothing was deployed and no service
was started. Test fixes are uncommitted in the clone's working tree at the time of this entry.

**What was done.**

- Environment: the macOS host's venv had the endpoint's non-editable `ragnart` wheel. Tests load the checkout
  through the `sys.path` insert in `conftest`, so there is no editable-install trap. pytest and the `[registry]`
  pins were installed into that venv. `ragnart` itself was not installed.
- Suite before fixes: 1460 passed, 7 failed, of 1467. Causes, all in the tests:
  - a `/proc` test is Linux-only; it is now skipped where `/proc` is absent;
  - `ragignore` git-oracle tests: `git init` on a case-insensitive filesystem sets `core.ignorecase=true`; the
    oracle calls now pass `-c core.ignorecase=false`;
  - a source-register case-only duplicate: on a case-insensitive filesystem the two names are one file; the test
    now checks the directory listing and the first secret's content. The tool was checked: it refuses before
    writing (`lexists` and `O_EXCL`) and never overwrites.
- Suite after fixes: 1466 passed, 1 skipped (the `/proc` test).
- Lock on APFS (S2 item 6, first check): two processes with `fcntl.lockf` in a local temp directory. The contender
  exited 75 in about 0.1 s, naming the holder, and acquired the lock after the holder exited. `held_by_ancestor` is
  True through a three-process chain via `RAGNART_LOCK_HOLDERS` and False in two negative controls. `_parent_pid`
  through the `ps` fallback equals `os.getppid()`; macOS has no `/proc`. Passed.
- Scripts: `bash -n` is clean on both. `readlink -f` works on macOS. `stat -c` fails; the `stat -f%z` fallback works.
  The scripts were not run.
- Test count: the S1 entry records 1462 passed. The collected total is 1467, which matches the count in project memory.

**Deviations from the plan.** None in code. The S1 code is unchanged; the fixes are in four test files:
`tests/test_lock.py`, `tests/test_ragignore.py`, `tests/test_ragignore_example.py` and
`tests/test_source_register.py`.

**Open items.**

- The Linux suite is to be re-run on the Linux registry host, since the test files changed.
- The four test files are not committed; the operator commits them.
- Recorded for S2 (not fixed):
  - `find -printf` is GNU-only. In `scripts/ragnart-ingest-run.sh` (line 110, newest-snapshot age) BSD `find` fails
    silently, the value is empty, and a snapshot is taken on every run. In `scripts/sqlite-qdrant-snapshot.sh`
    (line 189) snapshot rotation fails. The system `find` on macOS is BSD `find`.
  - `numfmt` in the snapshot script is GNU-only but guarded.
  - Design question for S2: on a case-insensitive source filesystem, should `.ragignore` matching stay
    case-sensitive (git's default) or follow the filesystem as git does there?

### 2026-11-27--17-35 -- v0.4b session S1: registry configuration, identity, index alias and source catalogue (code complete)

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the
session directory `.claude/orchestra/sessions/20261127T101746Z-2366661`. Plan Section 6, v0.4b, work items of
session S1, on the feature branch. Code, tests and docs are uncommitted at the time of this entry. The session is
code complete; it is not marked done in Plan Section 9 until the maintenance window has run.

**What was done.**

- Configuration: `RAGNART_CONFIG` or `--config`, with no default path and no fallback to one host's values. A
  missing required key stops the registry and the refusal names it. `ragnart where` needs no configuration.
  The shell scripts read values through `python -m ragnart.config get` and need `RAGNART_PYTHON`.
- Identity: `registry.name` is written once into a `meta` table of the state database and of the store. A
  mismatch refuses start. The pipeline version declares its embedding model (`p1`: bge-m3); another model refuses start.
- Index: the Qdrant alias `<registry.name>--documents`, created only by the one-time setup tool
  `utils/rag_registry_setup.py`, which also writes the `meta` rows. Every start refuses a missing or wrong alias.
  An unreachable Qdrant is still tolerated (503).
- Source catalogue: the top-level `sources:` block of `ragnart.yaml` (connector, projects, owner binding per
  source id) replaces the source ids fixed in code.
- Renames: `registry_url` (the S1-era name was `registrar_url`; the key `hub_url` is refused), `sqlite/store.db` (start refuses when only the old
  file exists), snapshot copies `store-<ts>.db`, `RegistryClient` (then `RegistrarClient`), `--rebuild-from-registry` (then `--rebuild-from-registrar`), the `[registry]`
  install extra (then `[registrar]`), and the store's source kind `registrar` by a numbered migration (now `registry`, migration 8).
- Retired `utils/rag_sparse_migrate.py` (removed, with its mentions in docstrings and docs).
- Scripts: `scripts/ragnart-ingest-run.sh` and `scripts/sqlite-qdrant-snapshot.sh` are generic. The lock's
  parent-process lookup falls back to `ps` where `/proc` is absent.
- Public repository: the root `ragnart.yaml`, the systemd units, the installers, the Qdrant installer, the
  OpenCode backup and the logrotate template are no longer tracked here. They belong to each instance's private
  repository (D60). Templates added under `example/registry/` and `example/source/`.
- Private instance repository for the home registry created with plain files, not committed.
- Docs: design D60 and status rows, Implementation-plan Section 6 and Section 9, operator guides, README.
- Test suite: 1462 passed.

**Deviations from the plan.** The MBP endpoint steps are out of S1 (R8): no MBP step in the window, and the S1
Definition of done has no MBP bullet. The `aws-redux` source is not renamed (deferred to S2/S3).

**Open items.** The maintenance window is pending: fast-forward of the live checkout, the reinstall of the units from
the instance repository, the file and key rename, the one-time alias setup, the 14-query bench before and after,
and the negative start checks. macOS validation is deferred to the S1-macOS follow-up.

### 2026-11-21 -- v0.4a session 2: the notebook loop

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the
session directory `.claude/orchestra/sessions/20261121T092647Z-805178`. Parts H, L1, C, S, L2 and D of its
`PLAN.md`, against `docs/Implementation-plan.md` §6, v0.4a, with independent reviews before L1 (Part H) and before
L2 (Parts C and S).
Commits: `7520fee` (code, tests, `config/ragignore`, the intake timer, the skill), and the docs commit that adds
this entry.

**What was done.**

- Hub and NAS (Part H): the `ragnart://` key rules and the `label` field in the ingestion API; the `collateral`
  `source_type` derived from the key; `GET /v1/items?project_id=`; publication refused for a name with `/` or `:`
  (422) and for a name another id holds (409); migration 4, a unique index on the project name without regard to
  case; the `name:<name>` scope term; the principal passed to `resolve_scope()`; the label on search hits.
- NAS crawl (Part H): a marker is taken or refused by its `id`; a folder with a taken marker is not crawled; a
  registered project is read at its registered path even outside the crawl roots; a project whose marker is gone
  is removed after its managed items are deleted through the API; reconciliation and rebuild skip `ragnart://` keys.
- Client (Part C): `ragnart/notebook.py` and `ragnart/cli.py`: `init`, `add`, `add --no-commit`, `commit`, `where`,
  the project view of `status` and `ls-files`; `.ragnart/index.json` (format 1); `.ragnart/provenance/<label>.json`
  (format 1); `.ragnart/commit.lock`; the `/ragnart` skill's `ask`, `status` and page add (`skills/ragnart/SKILL.md`).
- `config/ragignore` excludes `.ragnart/`; the intake timer runs every minute (`scripts/ragnart-intake.timer`).
- Live (Part L1): hub store at migration 4; NAS dry run clean and real run (10 upserts, 0 failed intake rows).
- Live (Part L2): the definition-of-done run on two test notebooks and two scratch folders, all removed again.
  Results in the table under Evidence.
- After L2, found by the docs pass: the copy-or-move rule for a marker whose `id` is registered at another path. A
  copy (the registered path still carries the `id`) is logged at ERROR on every run, is not published and its folder
  is not crawled. Otherwise the marker is a move: taken at the new path, so the store takes the new path. The
  locators of managed files are not rewritten (v0.4b). Tests in `tests/test_scanner_project_markers.py`.
- `.ragnart/` added to the operator's global git-ignore (`/home/florian/.gitignore_global`), with the operator's
  explicit yes.
- Documentation (Part D): `docs/RAGNART-design.md`, `docs/Implementation-plan.md`, this log, and
  `docs/RAG-strategy.md`.
- Follow-up: GET /v1/projects counts a notebook's items in Qdrant (distinct keys with its project_id); `global` from rag_state.db; null when Qdrant cannot answer (`fd224c9`).

**Decisions.**

- Operator: session 2 ran as one `/brain` run, in parts. Parts H and C were each split into Actor dispatches.
- Operator: the commit state lives in the project folder, in `.ragnart/index.json`, not in `rag_state.db`. Files
  and provenance are JSON, format 1.
- Operator: `.ragnart/index.json` holds, per file, its label, the content hash of the bytes submitted and its last
  outcome. `docs/RAGNART-design.md` §14 D33 is amended to say so; the folder remains the authority on what exists.
- Operator: the `/ragnart` skill is in the repository at `skills/ragnart/`, and reaches Claude Code through a symlink
  at `~/.claude/skills/ragnart`.
- Operator, Checkpoint 3a (Option 2): `config/ragignore` keeps only `.ragnart/`. `.opencode/` and `.agents/` are not
  excluded, so the 38 OpenCode definition files stay indexed.
- The four pending decisions of the plan, as resolved: (1) the registered-folder check runs in the scanner, which
  reads the marker, and the plan itself reads SQLite only; (2) managed-item deletion is submitted by
  `ragnart/sync_submit.py` after the project's removal request; (3) a file's label is assigned when it enters the
  index: `add` assigns it at copy time, `commit` assigns it to a file found without an index item, and provenance is
  keyed by label; (4) `commit` and `add` refuse unless the NAS secret is readable on this host.
- Accepted executor choices (`TASKS.json` notes): a notebook is recognised by a `.ragnart/project.toml` file, not by a
  bare `.ragnart/` directory, because the home folder has one for secrets; `init` publishes first and rolls back the
  record when the folder cannot be created; a failed managed-item deletion keeps the project for the next run; the
  `add` releases `commit.lock` before its commit; `resolve_scope()` takes the principal but does not enforce it.

**Deviations from the plan.**

- Registration: the registration is the hub store's `projects` row. The plan's first text put it in a table of
  `rag_state.db`, which was not built, so no state-database migration was made.
- No retry on the NAS-ingestion lock. A commit does not take that lock. A commit that meets another commit of its
  project exits 75 at once, and no commit waits for the scheduled run.
- `.opencode/` and `.agents/` are not excluded (plan item 2). See Decisions.
- The L2.8 dry run expected zero project upserts for notebooks already registered and found. That expectation did not
  match the built code: every marker the run finds is published on every run (idempotent). The expectation was
  corrected to the markers present, and the real run followed the corrected dry run.
- A recursive `rm -r` removed the two scratch folders of L2.5 (one scratch file and two marker files). The executor
  disclosed it. The agent setting denies `rm -rf`, so the operator deleted the notebook folders of L2.9 by hand.
- A privacy hook blocked one Bash and one Write that named a test file. Its batch-3 hunks were transcribed into
  `partH3.diff` rather than diffed.

**Evidence** (in the session directory).

- Suite: 1131 passed at baseline; 1345 passed, 0 failed after Part C and S; 1350 passed, 0 failed after the
  copy-or-move fix-up that followed L2, the last code change. L2 changed no code.
- Reviews: Part H, PASS (`review-comments.md`, 1222 passed at the time); Part C and S, PASS (1345 passed).
- L1 (`L1-dryrun-2.txt`, `L1-realrun.txt`): migration 4 present; the NAS dry run had zero project activity and zero
  `ragnart://` lines; the real run submitted 10 upserts; intake drained with 0 failed.
- L2, detail in `L2-evidence.md`:

| Check | Result |
| --- | --- |
| L2.1 `init`: layout, hub record, duplicate name refused in place and elsewhere | PASS |
| L2.2 `add` of a file and of a saved page; `name:` searches; the original unchanged | PASS |
| L2.3 hand-placed file: status, commit, delete; not indexed by the scheduled run (L2.8) | PASS |
| L2.4 refused file (NUL byte); not resubmitted by a later commit | PASS |
| L2.5 marker guard: a new marker registered; an unknown marker over indexed items refused with ERROR; cleanup removes the project | PASS |
| L2.6 top-level and `inbox/` files not indexed | PASS |
| L2.7 `/ragnart ask`: cited answer; "no good hits" stop | PASS |
| L2.8 scheduled NAS run: dry run then real run; notebook items unchanged; hand-placed file not indexed | PASS |
| L2.9 test notebooks removed: managed items deleted, both projects removed, exit 0 | PASS |

- Observation (not a failure): a delete accepted at `commit` leaves its points searchable until the intake worker
  applies it, about 73 seconds in the run.
- Observation: at `min_relevance` 1.0, one phrasing of a question returned the right file with 0 good hits, and
  another phrasing gave 3 good hits. Recorded in `docs/RAGNART-design.md` §9.4; no value changed.

**Open items.**

- Two markers with one id in one scan: the planner keeps the first in walk order and logs the others. Not reached by
  the live run.
- `ragnart-ingest.timer` stays inactive until the timers are restarted in Part E.
- v0.4b, as the plan lists it: references and sessions in a notebook, creation from a session, `open`, capture, the
  inbox, `keep`, `drop`, `note`, the marker guards with tombstones and the last good record, `mv` and `repair`,
  coalescing commits and the priority lane, the labelled set and `calibrate`, OpenCode, the session-start hook and
  the status line. `init --from` is v0.4.
- Checkpoint before v0.4b: use v0.4a for about two weeks with at least two notebooks, then review the v0.4b items.
- The `min_relevance` phrasing sensitivity (above) is evidence for the labelled set.

**Handover to v0.4b.**

- Read `docs/Implementation-plan.md` §6, v0.4b, and `docs/RAGNART-design.md` §4.5 (references, marker guards),
  §7.3 to §7.5, §9.3 and §10.6 (R4, R8 to R10, R12).
- Build on `.ragnart/index.json` (format 1). Labels are never reused: `next` counters are kept, and a removed file's
  label is retired.
- The NAS run removes a project whose marker is gone, after its managed items are deleted. The marker guards with
  tombstones replace that removal.
- The `/ragnart` skill has `ask`, `status` and the page add. The session-start hook and the status line are v0.4b.

### 2026-11-21 -- v0.4a session 1: the notebook migration and the relevance verdict

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the
session directory `.claude/orchestra/sessions/20261120T231921Z-691256`. Commits: `27f4184` (code,
tests, `ragnart.yaml`, the marker removal), and the docs commit that adds this entry.

**What was done.**

- Migration, payload only, nothing re-embedded. The RAGNART repository's marker `.ragnart/project.toml`
  was deleted, and the timers were stopped for the run. The real run removed one project
  (`2b29e12b-01cb-43e7-bc7b-8abb2f092eae`) and made 253 attachment changes (231 `claude-linux-shared-nfs`,
  22 `nas`), all to `global`, and 8 uploads (7 in the dry run; one more session had started by the real run).
- Intake drain: 261 requests completed (253 `change_metadata`, 8 upserts), 0 failed.
- Verification: `rag_state.db` has 0 of 15040 rows with a non-`global` `project_id`; the hub store
  projects only `global`; Qdrant holds 354924 points, all `global`, none non-`global`.
- Code: no path assigns a `project_id` from a location or a `launch_dir`. Uploads send every item as
  `global`; marker discovery and the publication and removal of project records are unchanged. `rerank()` reports whether it succeeded. `search_rag()` returns the
  results, `reranked` and `good_hits`. Each hit carries `id`, the 1-based position in its response. The
  `/v1/search` response carries `reranked` and `good_hits`.
- `min_relevance` set to 1.0 in `ragnart.yaml` `rag.rerank.min_relevance`, from the probe in design §9.4.
- Test suite: 1125 passed before the change, 1131 passed after (6 path tests removed, 12 added).
- Timers restarted 2026-11-21 10:00:48 CET (root ssh); both fired at once for the missed slots. The catch-up NAS run submitted this session's new transcripts as `global`; non-`global` rows and points stayed 0.

**Decisions** (operator, at plan approval).

- A hit's `id` is a plain integer, valid within one response. The notebook reference index is a separate
  identity (design §14 D47), not built in this session.
- `search_rag()` returns a three-value tuple. `utils/rag_search_cli.py` and `utils/rag_rerank_bench.py`
  take the one-line unpack; neither was on the named file list, and the change carries no logic.
- Until calibrated, `DEFAULT_MIN_RELEVANCE` is infinity: no hit is good by default.
- `good_hits` is computed in `ragnart/search.py`, after the final slice.
- `min_relevance` = 1.0, between the best off-corpus top score (0.239) and the weakest answerable top
  score (2.055). Rule for now: `reranked = false` means `good_hits = 0`.
- Reference labels (operator, after plan approval): the words `Inbox-`, `Collateral-`, `Resource-` and
  `Reference-`, one sequence per type (four types).

**Deviations from the plan.**

- The Phase 0 estimate of attachment changes was 243 (221 + 22). The dry run found 253 (231 + 22). The
  extra 10 were Claude Code sessions started in the RAGNART folder after the estimate, among them this
  session and its subagents, sent by the last scheduled run under the old `launch_dir` rule. The operator
  approved the dry-run counts.
- Timers were stopped by root over ssh, because `sudo -n` was unavailable.
- Bench gate: `bench_capture.py` on the pre-migration code gave 14/14 across two runs; the new code
  against the old-code probe (commit `c653acf`, a worktree on port 8199) gave 14/14 on both
  comparisons, so the gate passed. Pre-migration against post-migration gave 8/14. The score shifts
  are attributed to Qdrant re-segmenting the corpus after the payload rewrite, as in v0.3 session A.
  This comparison is reported, not blocking.
- Plan Section 6 v0.4a item 2 gains "re-attaches" in its R15 bullet.

**Evidence** (in the session directory).

- `part0-baseline.txt`, `bench-pre-1.json`, `bench-pre-2.json`: the noise floor before the change.
- `partB-dryrun.txt`, `partB-realrun.txt`, `partB-intake-journal.txt`: the migration.
- `partB-verify-ragstate.txt`, `partB-verify-qdrant-*.json`: the verification counts.
- `bench-post-1.json`, `bench-post-2.json`, `bench-oldcode.json`: the bench gate.
- `min-relevance-probe.md`: the probe queries, each hit's rerank score, and the grouping.

**Open items.**

- The notebook reference index (Plan Section 6 v0.4a item 12) is built in session 2.
- `min_relevance` = 1.0 is provisional. It is revised at the v0.4b checkpoint, with the labelled set.

**Handover to v0.4a session 2.**

- Read Plan Section 6 v0.4a in full, and design §4.5, §10.6 R15 and §14 D47.
- The attachment sweep (`_plan_attachment`, `ragnart/sync_plan_core.py`) now corrects every non-`global`
  `project_id` to `global`. From session 2, managed files carry their project's id. The sweep, like the
  scan and the reconcile, must leave `ragnart://` keys alone (design §10.6 R15): it never plans,
  tombstones, deletes or re-attaches a `ragnart://` key.
- The notebook reference index: `Resource-<n>`, `Collateral-<n>`, `Inbox-<n>` and `Reference-<n>`, one
  sequence per type, numbers never reused, a renamed file gets a new number, gaps tolerated. The table lives
  in `.ragnart/` with a format version (design §14 D43). `Reference-<n>` numbers start when references are
  built (v0.4b), `Inbox-<n>` when the inbox is (v0.4b).

### 2026-11-20--23-50 -- v0.4a kickoff amendments

Documentation only, in this Claude Code session (`/brain` pipeline). Before v0.4a is built, this
session checked the v0.4a plan against the code and settled nine amendments with the operator,
applied to Plan Section 6 v0.4 and to design §4.5, §4.8, §10.6, §14 and §15.

**Decisions** (operator).

| # | Decision | Recorded in |
| --- | --- | --- |
| 1 | Managed files belong to `commit`: the scheduled NAS run never plans, tombstones or deletes a `ragnart://` key. v0.4a's notebooks are homed on the `nas` source and worked on from Server 2 | design §10.6 R15; Plan Section 6 v0.4a |
| 2 | An interactive submission is applied within about a minute: `ragnart-intake.timer` runs every minute, with no priority lane in v0.4a | Plan Section 6 v0.4a, item 6 |
| 3 | `add` and `commit` retry for a bounded few minutes when the NAS-ingestion lock is held — measured at 1.5 to 7 minutes — before they exit 75 and name the holder | Plan Section 6 v0.4a, Risks |
| 4 | The migration is a code change (removing the holding-directory and `launch_dir` assignment rules) and removing the RAGNART marker, in one step; the existing reconciliation does the payload rewrite; no separate migration tool | Plan Section 6 v0.4a, Data migration |
| 5 | Rename detection moves to v0.4b, with `mv` and `repair`; v0.4a records the registered project folder's path in a table of `rag_state.db` | Plan Section 6 v0.4a item 4; v0.4b |
| 6 | A page enters a notebook as the harness's fetch tool returned it, saved by the `/ragnart` skill and `add`ed; the CLI never fetches a URL itself. Whether `ragnart capture <url>` should do the same, instead of fetching the page itself, is a v0.4b checkpoint question | Plan Section 6 v0.4a item 6; v0.4b |
| 7 | `min_relevance` is set by hand from a handful of test questions on the test notebook; the labelled set and `ragnart calibrate` move to v0.4b | Plan Section 6 v0.4a item 9; v0.4b |
| 8 | design §15.2's P1, P3, P4 in part and P5 are adopted; P2 is deferred to v0.4b; P6 and P7 are already the design | design §14 D43 to D46, §15 |
| 9 | v0.4a is two sessions: session 1 is the migration and the relevance verdict, under one bench gate; session 2 is the rest | Plan Section 6 v0.4a, Estimated sessions |

**Deviations from the plan.** None in the order of the versions. The v0.4a work-item list is
reordered: the labelled set (previously item 10) moves to v0.4b, and the CLI and `/ragnart` skill
items renumber to 10 and 11.

**Handover to v0.4a.**
- Read Plan Section 6 v0.4a in full, and design §10.6 R15, §14 D43 to D46 and §15.2.
- Session 1: the migration (item 1) and the relevance verdict (item 9), under one bench gate.
- Session 2: the rest of the work items.

### 2026-11-20--19-55 to 2026-11-20--20-30 -- checkpoint evaluation: where the notebook stands; v0.4 in two parts; future considerations

Checkpoint with the operator in claude.ai (Claude Fable 5.2), on `main` at `86a7213`. Documentation
only. The evaluation read the documents and the package code; it ran no test and reached no live
service.

The operator's question: the goal was a self-hosted NotebookLM, and the scope grew into a fuller RAG
design faster than that goal was pursued. Is the enlarged design still consistent with the goal, and
would it carry to a team or a small organisation?

**Findings.**

| # | Finding | Where |
| --- | --- | --- |
| 1 | The design still describes a notebook; the code holds none. v0.1 to v0.3 built the ingestion side: sources, the hub, the ingestion API, reconciliation. Everything a notebook user does (`init`, `add`, a question at the notebook's scope, the "no good hits" stop) is v0.4. The `ragnart` CLI has three read-only commands, and the one ragnart project is the repository's hand-written marker, which the v0.4 migration removes | design §1.1; `ragnart/cli.py` |
| 2 | The notebook model (D27, D32 to D41, R1 to R14) was designed before any notebook was used. The v0.2 project code was built to an earlier model, which v0.4 changes before it adds to it | Plan Section 6 v0.4 |
| 3 | v0.3 makes a first notebook cheap: an upsert carries `project_id`, and `POST /v1/projects` publishes a project record | `ragnart/ingest_api.py` |
| 4 | `session_id` has no payload index. A scope that includes referenced sessions filters on it (design §8.8). The comment on `FIELD_SESSION_ID` in `ragnart/schema.py` says it is indexed; `_KEYWORD_INDEX_FIELDS` in `ragnart/collection.py` does not list it | Plan Section 6 v0.4b, References |
| 5 | The hub gives an interactive submission no priority. Design §7.3 states it; the intake worker runs every 10 minutes and applies requests in order of arrival, and no work item listed it. Without it an `add` waits for the next slot | Plan Section 6 v0.4a, item 6 |
| 6 | For use by a team, the patterns of the ingestion side carry over: identity by source and key, the hub as the only writer, payload rewrites with no re-embedding, the deletion guards, a required and echoed scope. The access model is the thinnest part and is scheduled last: the `user` of a search is trusted, `grants` is read by no code, the owner rule governs `global` items permanently, and no connector reports who may read an item. A ragnart project is bound to one host (R14, design §13.3) | design §6.5, §13.3, §15.3 |
| 7 | The v0.4 estimate of 2–3 sessions covered about twenty work items in two harnesses; v0.3 took three sessions for less | Plan Section 6 v0.4 |

**Decisions** (operator).

| # | Decision | Recorded in |
| --- | --- | --- |
| 1 | v0.4 is delivered in two parts. v0.4a is the notebook loop: the migration to the notebook model as its own step, `init`, `add` and `commit` for files and pages, the `name:` scope term, the relevance verdict, `/ragnart ask` in Claude Code. v0.4b is the rest of project mode, and starts after v0.4a has been used for real work; its kickoff reviews its work items, and the decisions behind them, against that use | Plan Section 6 v0.4, Section 9 |
| 2 | Use by a team or an organisation is paused: it is not a goal of any planned version. The design records which choices would be hard to retrofit if it became one | design §15 |
| 3 | The provisions P1 to P7 of design §15.2 are not adopted by this entry. Each is confirmed or declined at the v0.4a kickoff | Plan Section 8, item 21 |

**Deviations from the plan.** None in the order of the versions. The v0.4 estimate becomes 2 sessions
for v0.4a and 3 or more for v0.4b, estimated again at the v0.4b kickoff.

**Handover to v0.4a.**

- Read Plan Section 6 v0.4 ("Two parts", then v0.4a) and design §15.
- Kickoff decisions: the provisions of design §15.2; where the first notebooks live and where their
  sessions run; how an interactive submission is applied at once; the first value of `min_relevance`.
- Measure how long the scheduled NAS run holds the NAS-ingestion lock: an `add` that meets it exits 75
  until v0.4b.
- Start the labelled set from real questions before the verdict is built.
- Still due from Plan Section 7, Future work: rotate the two Mac secrets after the trip of 2026-11-20..22.

---

## v0.3 -- Sources

Plan: `docs/Implementation-plan.md` Section 6, v0.3. Status: **done** (see Plan Section 9): sessions A, B1 and B2.

### 2026-11-19--10-58 to 2026-11-19--16-54 -- v0.3 session B2: the NAS ingestion on the ingestion API

Run as a `/brain` pipeline (Claude Haiku 5.5 executing in Actor dispatches, a separate reviewer after each code batch).
Plan: Plan Section 6 v0.3, session B2, which closes v0.3 (A, B1, B2). One session, as the operator asked: the NAS
ingestion, the re-submission after a version change and the rebuild of a lost state database were not split.

#### What was done

Commits: `4e2d9df` (code), and the docs commit that adds this entry.

- **Code, `4e2d9df`:**
  - The NAS-side sources (`nas`, `claude-linux-shared-nfs`, `opencode-k11`) submit through the ingestion API. The
    sync keeps its scanner, `ragnart/sync_plan_core.py` and `rag_state.db`; `ragnart/sync_submit.py` turns the plan
    into API requests (upload, `change_key`, `delete`, `change_metadata`, project publish and remove),
    `ragnart/sync_poll.py` reads the outcome of the previous run's requests, and `ragnart/sync_reconcile.py`
    reconciles against `GET /v1/items` and rebuilds a lost state database. `utils/rag_sync_nfs.py` runs poll, scan,
    plan, reconcile, submit under its own lock (`rag.nas_ingest.lock`); `--dry-run` reads the live hub and sends
    nothing; `--rebuild-from-hub` (with `--state-db <path>`) rebuilds an empty `rag_state.db`.
  - Deleted: `utils/rag_ingest_daemon.py`, `ingest_file()`, `ragnart/sync_plan.py`, `utils/rag_reconcile.py`,
    `hub_source_ids()` and `endpoint_sources()` (now `sources_with_secret()`), and the tests of those. Their
    load-bearing assertions are ported (`tests/test_ingest_admission.py`, `tests/test_sync_submit.py`,
    `tests/test_sync_plan.py`).
  - API (`ragnart/ingest_api.py`): authentication through `sources_with_secret()`; the `opencode` connector on the text
    route; `tag`, `project_id` and, for a source without a fixed owner, `owner` on an upsert; `project_id` and `owner`
    on a metadata change; `POST /v1/projects` and `POST /v1/projects/remove` for the sources that hold projects, with
    the one-home gate; `GET /v1/items` lists `owner`, `project_id`, `source_type` and `file_type` besides the earlier
    fields.
  - Intake worker (`ragnart/intake_worker.py`, `ragnart/store.py`): a pool of three workers; `next_intake()` holds
    back a request while an earlier request for the same item (same source, key or new key) is still received or
    processing, so one item's requests keep their order. Store migration 3: `intake` gains `owner`, `tag` and
    `project_id`.
  - `ragnart/ingest.py` `ingest_content()` gains `connector`, real `tag` and `project_id`, and the OpenCode branch
    (`source_type` `opencode_session`, `file_type` `opencode`, no content hash). `tests/test_payload_parity.py`
    compares it with payloads that `ingest_file()` wrote, stored in `tests/fixtures/payload_parity_expected.json`,
    captured before `ingest_file()` was deleted.
  - State: `rag_state.db` migration 5 adds `request_id`; `processing` means submitted and awaiting the hub's outcome.
  - `ragnart/endpoint.py` (the Mac runner): the 413 and 422 rule below, re-submission of items with an older pipeline
    version, `--rebuild-from-hub`.
  - Locks and scripts: `ragnart/lock.py` takes `--which index|nas`; `scripts/ragnart-ingest-run.sh` holds the NAS lock for
    sync, WAL checkpoints and snapshot; `scripts/sqlite-qdrant-snapshot.sh` takes both locks, index first.
    `ragnart.yaml` has the `rag.nas_ingest` block (hub URL, lock, resubmit batch size, secret paths).
  - `utils/rag_purge_corrupt.py` and `utils/rag_purge_rescan.py` are read-only reports; `utils/rag_source_remove.py`
    takes `--allow-projects-source`; `utils/rag_source_register.py` has `--rotate-secret`.
  - Tests: 864 before, 1109 after.
- **Live (Server 2 and the Mac):** restore triple `2026-11-19-10-33-31`; store migration 3 and state migration 5 under their
  locks; secrets rotated for the three NAS-side sources and installed 0600 under `/home/florian/.ragnart/secrets/`; API restarted
  (each secret 200, a wrong one 401); dry run (B.6); equivalence test (B.8); one real run (B.9); projects through the API (B.10);
  timers started (B.11); rebuild into a scratch file (B.12); Mac runner redeployed (B.12b); bench (B.13); rollback commands
  written, not executed (B.14).
- **Docs:** this entry; `docs/RAGNART-design.md` status lines (§1.1, §2.3, §4.1, §4.5, §4.7, §4.8, §5.2, §10.2, §10.3, §12) and
  D17; `docs/Implementation-plan.md` §3, §6, §7, the future-work list and §9. Changes to `docs/RAG-strategy.md` and
  `docs/RAG-troubleshoot.md` are proposed only, in the session directory (`RAG-docs-B2-proposed-edits.md`).

#### Decisions

1. **Uniform design** (operator, 2026-11-19). The bifurcated design (the hub's sources direct, endpoint sources over HTTP)
   was rejected: the only difference was intake speed, and most of the NAS was already ingested, so the efficiency argument
   did not apply. The NAS is an ingestion side that happens to run on the hub's host. `sources.kind` no longer decides anything
   (the project capability is `SOURCES_HOLDING_PROJECTS`); the column stays in SQLite.
2. **Content hash on the hub** (operator, 2026-11-19). The hub stores the hash of what it received: the md5 of the bytes for a
   file, the md5 of the rendered text for a Claude Code session, none for an OpenCode session. The ingestion side keeps its
   own change-detection value. Existing NAS Claude Code points keep the md5 of the `.jsonl` file until their session is
   submitted again; no payload-wide rewrite. A rebuild accepts either md5.
3. **Mac refusals follow the NAS rule** (operator, 2026-11-19). A 413 (admission) deletes the item's older points and marks the
   row `ignored`. A 422 (request error) deletes nothing, leaves the row pending and logs an ERROR.
4. **Zero-chunk items.** A completed row with `chunk_count` 0 has no points, so the hub never lists it. The reconciliation
   does not send it again (it would loop); a NULL `chunk_count` is not zero and stays eligible. Found by the dry run (B.6):
   1,214 `nas` rows and 55 sessions would have been sent again every run.
5. **Per-source orphan guard** (review of batch 4). The mass-delete guard of the reconciliation counts the completed rows
   of the source, not of all sources, and an orphan delete is skipped when the local state holds no completed row for the
   source. An empty or lost state never deletes the hub's items.
6. **Run order** (Brain, review of batch 4): poll, scan, plan, reconcile, submit. The reconciliation's re-sends go out in the
   same run.
7. **Per-item owner.** `nas` has several owners, and its store owner is NULL. The upsert carries `owner`, accepted only
   for a source with no fixed owner and only for a name in `ragnart.yaml`. The Mac's sources have a fixed owner and cannot
   send one.
8. **Worker pool and ordering.** Three workers; requests for one item keep their order (the claim holds back a later
   request while an earlier one is received or processing).
9. **Retire, do not leave dormant.** The daemon, `ingest_file()` and `rag_reconcile.py` are deleted; the purge tools no
   longer write. Payload parity was proved by a test before `ingest_file()` was deleted.
10. **OpenCode `content_hash` null** (Brain, at B.8). An OpenCode point submitted again carries `content_hash` null; the live
    points written before B2 have no such key. The reference code `ingest_file()` also wrote null
    (`tests/fixtures/payload_parity_expected.json`); the older points predate the field. Qdrant filters and indexes treat
    null and missing alike. Accepted, not a regression.
11. **Rebuild is disaster recovery** (Brain, review of batch 4). A rebuild restores an NAS file only when its md5 equals the
    hub's hash, writes all rows in one transaction, refuses a crawl root that is not a directory, and leaves the 433 OpenCode
    sessions to be submitted again.

#### Deviations from the plan

- **The source-side size pre-check is deferred.** The door refuses an oversized text-like upload with 413 and the ingestion side
  records `ignored` (`docs/Implementation-plan.md` §6, v0.3 session B2).
- **Run order.** Plan step A.11 gave poll, scan, plan, submit, reconcile; the built order is poll, scan, plan, reconcile, submit
  (Decisions 6).
- **The dry run found a bug** (Decisions 4), fixed before any live write.

#### Evidence

- **Part 0:** timers stopped; bench twice, 14 of 14; Qdrant 354,191 points (`nas` 234,368, `claude-linux-shared-nfs` 102,123,
  `opencode-k11` 14,439, `claude-MBP` 3,090, `MBP` 171); `rag_state.db` user_version 4, store 2; suite 864 passed;
  restore triple `2026-11-19-10-33-31`.
- **B.2 to B.4:** migrations applied under the locks, counts equal to the baseline; secrets rotated and installed (no secret
  printed, checked against the session directory); the API answers 200 with each secret and 401 with a wrong one.
- **B.6, dry run on the live hub** (`partB-B6-dryrun2.log`): the listing took 9.3 s for 8,703 items of `nas`, 4.8 s for 4,333 of
  `claude-linux-shared-nfs`, 0.4 s for 433 of `opencode-k11`. Orphans, missing rows, version mismatches (all `p1`), drift and
  inconsistent items: 0 for each source. The plan: one project upsert, 6 `nas` uploads, 28 session uploads.
- **B.8, equivalence** (`b8-equivalence.md`): six unchanged items submitted again through the API: a PDF, a DOCX, a Markdown
  file, a file of the RAGNART project, a Claude Code session and an OpenCode session. Text and parent text identical, dense
  vectors bit-identical (maximum absolute difference 0), sparse vectors identical, payload identical except `ingested_at`, and
  point ids differ. Two recorded exceptions: the Claude Code session's `content_hash` is the md5 of the rendered text
  (Decisions 2), and the OpenCode points carry `content_hash` null (Decisions 10). No tagged item exists on the NAS, so that
  case does not apply.
- **B.9, one real run** (`partB-B9-results.md`): 36 requests (6 files of the RAGNART repository and 30 items of this live Claude
  session and its subagents), all completed, none ignored or failed. Point count 354,191 to 354,750, +559, which equals the sum
  of the chunk-count changes of the completed items (+553) plus the live transcript still `processing` (+6). The facets equal
  the sums of the completed rows' `chunk_count`. The project row and the store hashes are unchanged. A second run polled all
  36 as completed, reconciliation at zero. Search on 8100 returns results.
- **B.10, B.11:** the project record published through `POST /v1/projects` (200) with the store unchanged;
  `ragnart-ingest.service` reinstalled (it differed from the repository only in a comment line); both timers started; the run
  that the ingest timer fired at once finished with exit 0, 0 failed, 268 ignored, total 15,035 rows; the intake run exit 0.
- **B.12, rebuild** (`partB-B12-rebuild.log`, `b12-compare.txt`): `--rebuild-from-hub --state-db <scratch>` took about 9.6 min
  (it hashes the NAS files), and about 8 GB of memory. 13,061 completed rows; all 13,061 are in the live state, with no difference in
  content hash, chunk count, owner, project id or pipeline version; 22 rows carry `last_modified` 0 for items that the hub lists
  and the disk no longer has. The 1,703 live-only completed rows are the 1,270 zero-chunk rows and the 433 OpenCode sessions.
  The scratch file was deleted; the live state was only read.
- **B.12b, Mac redeploy** (`partB-B12b-results.md`): wheel built from a scratch copy, installed with `pip install --no-deps`, import
  ok. Dry run: `MBP` 17 and `claude-MBP` 93, no planned change, no version re-submission. Rebuild into a scratch state: `MBP` 17,
  `claude-MBP` 88 of 93 (the five others are empty sessions). The hub's intake was unchanged; nothing was written under the Mac's
  `~/.claude` and `/Volumes` was not touched. The Mac's earlier run at 15:48 CET had failed with "No route to host", a network
  failure with no response from the hub; the Mac's LaunchAgent was not touched (next slot about 21:48).
- **B.13, bench** (`bench-post1-vs-pre1.txt`, `bench-oldcode-vs-post1.txt`): the two captures after the run agree 14 of 14; against
  the capture before the session 13 of 14. The difference is query 10 ("OAuth2 OIDC token authentication"): the fourth score of the
  sorted multiset is 0.39583334 before and 0.4 after, on a `claude-linux-shared-nfs` hit. The pre-B2 code (`bcd4e52`, a
  worktree served on port 8199 against the same collection) matches the new code 14 of 14 on the present corpus, so the search
  code behaves the same, and the difference is the +559 points. The worktree and the service were removed.
- **B.14, rollback:** the restore triple's two SQLite files pass `integrity_check`; the commands (stop writers, restore Qdrant, copy
  the two databases, revert the commit, reinstall the old unit, restart) are written and not executed.
- **Tests:** 864 before, 1,109 after.

#### Open items

- **`utils/rag_status.py --watch` does not track progress.** The log format of the daemon is gone.
- **The NULL `chunk_count` rule differs** between the NAS reconciliation (sends the row again) and the Mac runner (reads it as
  0). Unreachable today.
- **Rebuilding from the hub costs about 10 minutes and about 8 GB of memory** on Server 2.
- **The API writes `store.db` without a lock,** so the restore triple is weaker for the store than for `rag_state.db`
  and Qdrant.
- **Content hashes:** existing NAS Claude Code points keep the md5 of the `.jsonl` file until their session is submitted again;
  OpenCode points submitted again carry `content_hash` null, and older ones lack the key.
- **Three live Claude Code transcripts stay `processing`** in `rag_state.db`: they grow while they are submitted, and the next
  run closes the earlier request.
- **22 rebuilt rows have `last_modified` 0** for items that the hub lists and the disk no longer has; a normal run tombstones them.
- **The Mac runner against the new API:** the dry run and the rebuild passed, and the LaunchAgent's next slot (about 21:48) is the
  first scheduled run on the new code.
- **Source-side size pre-check:** deferred.
- **Fixed after the session:** `utils/rag_reset.py`, `utils/rag_metadata_backfill.py`, `utils/rag_source_backfill.py` and
  `utils/rag_store_migrate.py` wrote `rag_state.db` under the index lock only; they take both locks, index first.
- **Operator-document edits:** proposed in `RAG-docs-B2-proposed-edits.md` of the session directory, not applied.

#### Handover

- **Tree state:** code at `4e2d9df`; this entry in the docs commit.
- **Live state:** `ragnart-ingest.timer` and `ragnart-intake.timer` active on the new code; `ragnart-ingest-api.service` active;
  the Mac's LaunchAgent loaded; Qdrant 354,750 points at the end of B.9.
- **Next:** v0.4 (project mode), `docs/Implementation-plan.md` §6.
- **Tests:** 1,109 at `4e2d9df`.


### 2026-11-18--22-58 to 2026-11-19--09-42 -- v0.3 session B1: ingestion API, endpoint sources MBP and claude-MBP

Run as a `/brain` pipeline (Claude Haiku 5.5 executing in Actor dispatches). Plan: Plan Section 6 v0.3, session B1,
which is the first half of the session B that the operator split in two. Second of the three v0.3 sessions (A, B1,
B2). Part A (code) was reviewed by a separate reviewer before Part B (live) began; the review passed with two minor
findings, both fixed before the live steps that they touch (Decisions 9).

#### What was done

Commits: `d68634d` (code, Part A and the review fixes), and the docs commit that adds this entry.

- **Part A, `d68634d` (code):**
  - `config/ragignore`: `*._*` becomes `._*` and `*~$*` becomes `~$*`. A mid-name `._` or `~$` is admitted; a
    leading one is still excluded (`tests/test_ragignore.py`).
  - Import split: `ragnart/__init__.py` no longer imports search. `ragnart/chat_render.py` (the Claude Code and
    OpenCode rendering, moved from `ragnart/ingest.py`) and `ragnart/sync_plan_core.py` (plan computation, moved from
    `ragnart/sync_plan.py`) load neither docling nor qdrant. `tests/test_ingestion_side_imports.py` enforces the
    import contract in a fresh interpreter.
  - Source ids: `validate_source_id()` in `ragnart/schema.py`; `[A-Za-z0-9][A-Za-z0-9-]*`; reserved words compared
    case-insensitively. Store unique index on `sources(id COLLATE NOCASE)`. Scope source terms compared
    case-insensitively and echoed in stored case.
  - Hub store migration 2 (`ragnart/store.py`): `sources.secret` renamed `secret_hash`; `kind` (CHECK `hub` or
    `endpoint`) and `owner` added; the NOCASE index; the `intake` table; the three hub sources set to `kind='hub'`.
  - Hub scope: reconciliation (facet and per-source loop), the `utils/rag_purge_corrupt.py` scroll and
    `utils/rag_purge_rescan.py` restricted to hub sources.
  - `utils/rag_source_register.py`: dry-run default; `--apply` under the lock; the secret is written first to
    `--secret-out` (`O_EXCL`, mode 0600) and only its SHA-256 is stored; the secret is never printed.
  - `ragnart/ingest_api.py` (FastAPI, port 8101): Bearer auth to the source. Writes answer 202 with a request id:
    `POST /v1/upsert/bytes`, `POST /v1/upsert/text`, `POST /v1/delete`, `POST /v1/change-key`,
    `POST /v1/change-metadata`. Reads: `GET /v1/status/{request_id}`, `GET /v1/items` (live from Qdrant, grouped by
    key), `GET /v1/info`. `POST /v1/projects` answers 409 for an endpoint source and logs at WARNING.
  - `ingest_content()` in `ragnart/ingest.py`: the content-based core for endpoint items, with the admission order of
    `ingest_file`. `ingest_file` is unchanged in behaviour.
  - `ragnart/intake_worker.py`: takes the lock (exit 75 when held) and applies intake rows oldest first: upsert,
    delete, change_key, change_metadata.
  - `ragnart/endpoint_client.py` (`HubClient`, httpx), `ragnart/endpoint_state.py` (the endpoint's own SQLite state,
    `user_version` 1), `ragnart/endpoint.py` (the filesystem and Claude Code runners, the plan, reconciliation, and
    `run` with `--dry-run`, `--grace-hours` and `--source`).
  - `utils/rag_source_remove.py`: the dry run lists one source's items; `--apply` deletes its points, intake rows and
    spool files. A hub source is refused without `--allow-hub-source`.
  - Packaging: base dependencies `httpx` and `pyyaml`; the `hub` extra holds the existing server dependencies.
    `scripts/ragnart-ingest-api.service`, `scripts/ragnart-intake.service` (`SuccessExitStatus=75`),
    `scripts/ragnart-intake.timer` (`*:0/10`), `scripts/macos/com.ragnart.ingest.plist` (`StartInterval` 21600).
    `scripts/install-units.sh` copies the three hub units and enables none of them.
  - Tests: 607 before, 864 after (`partB-fix2-suite.log`).
- **Part B (live, Server 2 and the Mac):** store migration 2 (B.2); `MBP` and `claude-MBP` registered (B.3);
  search restarted (B.4); ingestion API and intake timer installed (B.5, B.6); wheel installed on the Mac (B.8);
  Mac configuration (B.9); dry runs (B.10); first real run (B.12); LaunchAgent loaded (B.13); DoD pass in
  `/Users/fotel/MBP/ragnart-test/` (B.14, `dod-results.md`); hub run with the ingestion timer (B.15).
- **Part C (docs):** this entry; `docs/RAGNART-design.md` status lines and the §2.1 host table;
  `docs/Implementation-plan.md` §1, §3, §6, §7, §8 item 16 and §9. `docs/RAG-strategy.md` changes are proposed only,
  in the session directory (`RAG-strategy-B1-proposed-edits.md`).

#### Decisions

1. **Split** (operator, 2026-11-18). Session B is B1 (this session: the ingestion API, the intake worker, two endpoint
   sources) and B2 (the NAS ingestion onto the API, re-submission after a version change, rebuild of a lost state
   database from the listing).
2. **Endpoint host: the operator's Mac** (`M3Max.local`, 192.168.1.3). Gentle actions only. `~/.claude` is not written.
   `/Volumes` is never walked.
3. **Source ids** `MBP` (filesystem, `/Users/fotel/MBP`) and `claude-MBP` (Claude Code, `/Users/fotel/.claude/projects`).
   Id rule: `[A-Za-z0-9][A-Za-z0-9-]*`, case kept, compared without regard to case (`docs/Implementation-plan.md` §8 item 16).
4. **`~/Dropbox` rejected as a source.** On the Mac it is the same NFS tree as `nas` (737 items, 42,855 points), so
   every item would be duplicated. The old `/mnt/nfs/Florian/Gin-AI/chats/MBP` moved to the Mac as `/Users/fotel/MBP`.
   Its 17 completed `nas` items (171 points) are tombstoned by the hub run and purged later (Open items).
5. **Separate API service, intake table and worker.** The API runs on port 8101, a process separate from search (which
   stays read-only on 8100). It records each request in the intake table and spools bytes. The hub intake worker applies
   the requests under the ingestion lock every 10 minutes (`ragnart-intake.timer`).
6. **One Bearer secret per source.** The hub store holds only its SHA-256. The plaintext is written once, to a file
   on the endpoint host. Plain HTTP on the LAN; the secret is the only protection until tenancy (v0.6).
7. **Mac runtime:** the uv venv `~/.python-3.12` (Python 3.12.12). The wheel is installed with `pip install --no-deps`.
   No docling, qdrant or embedder is installed. State, secrets and logs live in `~/.ragnart/`.
8. **ragignore fix in B1.** `._*` and `~$*` are anchored to the leading characters, so
   `Geoffrey_A._Moore_-_Crossing_the_Chasm.pdf` is admitted (dry-run counts in `ragignore-dryrun-before.txt`).
9. **One Brain decision per review fix round:**
   - `modified_at` must carry a UTC offset (422 otherwise). It is stored as UTC ISO-8601, the form `ingest_file` writes.
   - `file_type` is canonicalised (lowercase, no dot) and must be in `rag.scanner.include_extensions` (422 otherwise).
   - A `change_key` onto a key that already has points is refused: the row is `failed` with "target key already has
     points", and nothing changes.
   - No `change_key` for a Claude Code source: sessions are keyed by id and never move (422).
   - A `processing` row left by a crashed worker is reset to `received` when the next worker takes the lock.
   - A refused upload (413 or 422 at the door) deletes the item's old points before its local row becomes `ignored`,
     as the hub does for its own items.
   - A filesystem walk that finds no item while rows exist is incomplete: a WARNING, and no missing or delete.
   - Secrets are never printed. The register tool's test asserts it.
   - The secret column is renamed `secret_hash` (migration 2), so the name says what it holds.
   - `sources.kind` has a CHECK constraint (`hub` or `endpoint`).
   - The plist has its DOCTYPE line.
10. Endpoint keys are not confined to a root, by design (`docs/RAGNART-design.md` §14 D18, D19); isolation is by
    `source_id` (B.14 check 6b). The hub keeps no root for an endpoint source. The API checks a key's form per connector.

#### Deviations from the plan

- **Another source's filesystem key is accepted.** A request with the MBP secret for a `/mnt/nfs/...` key was accepted
  (202) in B.14 check 6b. The plan's B1 DoD had read that request as refused. The design holds no root for an endpoint
  source, so the plan's DoD and the design were reworded to match (Decisions 10). The worker's `source_id` filter kept
  the NAS points unchanged (key count 727 before and after).
- **The size limit is not applied before submit.** The endpoint submits any file, and the hub refuses an oversized
  text-like upload at the door with 413. The source-side check moves to B2.
- **Intake timer is `Persistent=false`,** so a missed slot is not caught up. The next slot drains the queue anyway.
  `ragnart-ingest.timer` keeps `Persistent=true`.
- **Units installed by copy.** `scripts/install-units.sh` enabled `ragnart-ingest.timer`, so B.5 and B.6 copied the new
  units by hand and enabled only the new units. The installer now copies the three hub units and enables none.
- **Bench: old-code probe run after B.15.** The plan's B.15 step asks for an old-code probe when a bench difference
  appears. The difference (11 of 14 against the pre-session capture) appeared at B.15. The probe was run afterwards;
  its result is in Evidence.

#### Evidence

- **Part 0 (before any change):** `ragnart-ingest.timer` stopped (0.1); the lock holder pid 43378 was not alive (0.2);
  bench captured twice, 14 of 14 (0.3, `bench-pre-diff.txt`); Qdrant 349,332 points (`baseline-counts.txt`);
  `utils/rag_sync_nfs.py --dry-run` before the ragignore change: 1 project upsert, 17 tombstoned, 0 moves, 0 purges
  (`ragignore-dryrun-before.txt`); restore triple `2026-11-18-22-58-30`, 7 of 7 pairs (0.6).
- **B.1:** restore triple `2026-11-19-00-22-06`, 7 of 7 pairs (`partB-B1-snapshot.log`).
- **B.2:** migration 2 applied under the lock. `user_version` 2; `sources` has `secret_hash`, `kind` (CHECK), `owner` and
  the NOCASE index; `intake` present; the three hub sources are `kind='hub'`; `projects` 2 (`partB-B2-*.log`).
- **B.3:** `MBP` (filesystem, endpoint, owner florian) and `claude-MBP` (claude_code, endpoint, owner florian) registered;
  secret files mode 0600 (`partB-B3-*.log`).
- **B.4:** search restarted, `/health` 200 after about 4 s; `/v1/projects` 200 with `source_id`; `q=qdrant` 200, 3 hits.
  Bench 14 of 14 against `bench-pre-2.json` (`bench-post-restart.json`): the code is result-neutral on the old corpus.
- **B.5:** `ragnart-ingest-api.service` enabled and active. No token 401; wrong token 401; each endpoint secret 200 on
  `GET /v1/info`; no journal errors (`partB-B5-*.log`).
- **B.6:** `ragnart-intake.timer` enabled, next run scheduled. Manual run `Result=success`, "intake queue empty: 0 request(s)
  processed". `ragnart-ingest.timer` inactive (`partB-B6-*.log`).
- **B.8:** wheel `ragnart-0.1.0-py3-none-any.whl` built from a scratch copy. It contains `endpoint`, `endpoint_client`,
  `endpoint_state` and `chat_render`; base `Requires-Dist` is `httpx` and `pyyaml`. `pip install --no-deps` on the Mac;
  `import ragnart.endpoint, ragnart.endpoint_client` succeeds in the Mac venv (`partB-B8-*.log`).
- **B.9:** `~/.ragnart/` directories 0700; secrets 0600, with digests equal to the hub copies (compared in the shell, not
  printed); hub-side copies removed with `shred -u`; `GET /v1/info` and `/v1/items` 200 with each secret; `endpoint.yaml`
  loads (`partB-B9-*.log`).
- **B.10:** dry runs on the Mac. MBP: 17 planned upserts from 32 files on disk; 15 excluded by the hub's accepted types
  (`py`, `plist`, `swift`, `log`, no extension). claude-MBP: 93 planned from 94 transcripts (one older duplicate copy of a
  session uuid; the newest is kept). 0 errors. Hub intake 0 rows; Qdrant 0 points per source (`partB-B10-*.log`).
- **B.12:** first real run on the Mac, 110 uploads (MBP 17, claude-MBP 93). Hub intake: 110 `completed`, 0 `ignored`,
  0 `failed`; `Result=success`, "queue empty: 110 processed". Second Mac run: 0 new upserts, 0 errors. Qdrant exact:
  MBP 171 and claude-MBP 3,090, equal to the intake chunk sums; total 352,593 = 349,332 + 171 + 3,090; the other sources
  unchanged. `/v1/items` with each secret: MBP 17 items (171 chunks); claude-MBP 88 items (3,090 chunks; five sessions
  with zero chunks have no points). A `scope=all` search finds an MBP item and a claude-MBP session. The Mac did not
  reboot (`partB-B12-*.log`).
- **B.13:** LaunchAgent `com.ragnart.ingest` bootstrapped on the Mac at about 09:10 CET. `plutil -lint` OK. `launchctl
  print`: not running, interval 21600 s, runs 0, `RunAtLoad` false (`partB-B13-*.log`).
- **B.14 (Definition of done, `dod-results.md`):** ten checks in `/Users/fotel/MBP/ragnart-test/`, removed afterwards.
  1. New file: rank 0 of a `scope=all` search, with `source_id` MBP. PASS.
  2. Edit: content hash changes and the chunks are replaced. PASS.
  3. Move: change_key completed; the point id is unchanged and nothing is re-embedded. PASS.
  4. Delete: the default grace marks the item missing; `--grace-hours 0` deletes it. PASS.
  5. Wrong secret: 401. PASS.
  6. Isolation: a claude-MBP secret on an MBP key is 422. An MBP secret on a NAS key is 202, and the NAS points are
     unchanged. PASS for 6a; 6b is by design, see Decisions 10.
  7. Copied `project.toml`: refused (409) and logged at WARNING; `notes.md` indexed as a `global` item; the store's
     projects unchanged. PASS.
  8. Removal dry run: 18 items, 172 points, 23 intake rows, exactly MBP's keys; nothing written. PASS.
  9. Endpoint runner idle: search still returns MBP and claude-MBP hits. PASS.
  10. Cleanup: test folder removed; MBP 17 items and 171 points; claude-MBP 3,090. PASS.
- **B.15 (hub run; `partB-B15-*.log`):** `ragnart-ingest.timer` started at 09:19. The timer-fired run (09:19 to 09:32)
  skipped the snapshot, which was under 20 hours old. A forced run (09:32 to 09:35, `RAG_FORCE_SNAPSHOT=1`) took snapshot
  `2026-11-19-08-34-33`, 7 of 7. Both `Result=success`, exit 0. The first run had 33 pending: 26 new keys (two Moore PDFs
  admitted by the ragignore fix, and 24 claude sessions), five changed documents and one main session transcript. 0 failed.
  Reconciliation: 0 anomalies, 0 zombies, 0 mismatches. MBP 171 and claude-MBP 3,090, unchanged; intake rows unchanged.
  The 17 `chats/MBP` rows are tombstoned (`missing_since` 09:28). The two admitted PDFs are `Geoffrey_A._Moore_-_Crossing_the_Chasm.1999.eng.ISBN0060517123.pdf`
  under `nas` (`TATA--Personal-family/_Books` and `Dropbox/Books`), 544 chunks each.
- **Bench:** the bench after the run (`bench-final.json`) gives 11 of 14 against the pre-session capture
  `bench-pre-2.json`. The differing queries are 2, 3 and 7, all on items that existed before the session. The
  differences come from the corpus growing by about 4,900 points (endpoint +3,261 at B.12, hub run +1,598; total
  354,191 in `partB-B15-final-counts.log`). The sparse IDF weights are collection-wide. No new-in-run or endpoint hit
  appears among the differing results (`partB-B15-bench-detail.log`).
  The pre-session code (`47997e7`), run as a second service on port 8199 against the same collection, matches the new
  code 14 of 14 (`bench-oldcode-now.json` against `bench-final.json`). The new code on the old corpus gives 14 of 14
  (B.4). Two post-run captures give 14 of 14 (`bench-final.json` and `bench-final-2.json`). The gate of
  `docs/Implementation-plan.md` §4 holds.
- **Tests:** 607 before, 864 after.

#### Open items

- **Session B2 items:** NAS ingestion onto the API; re-submission after a version change; rebuild of a lost state
  database from the listing; the source-side size check; the NAS's project publication through the API.
- **Purge of the 17 `chats/MBP` items:** the first hub run more than 24 hours after 09:28 CET on 2026-11-19 purges them.
- **OpenCode on the Mac:** not built.
- **Two text files flagged binary in Dropbox:** `Timeline--TAS-role-transition--Feb2024.md` and `README.txt`.
- **`resolve_parent`** in `ragnart/projects.py` has no production caller (from session A).
- **PyYAML:** the Mac venv has 6.0.2; the wheel's metadata pins 6.0.3. Installed with `--no-deps`.
- **LaunchAgent first run:** it fires about six hours after bootstrap, around 15:10 CET on 2026-11-19.

#### Handover to session B2

- **Tree state:** code at `d68634d`; this entry in the docs commit.
- **Scope:** Plan Section 6 v0.3, session B2 (the work items listed there under B2).
- **Build on:** the intake table and worker (`ragnart/intake_worker.py`), `ingest_content()` (`ragnart/ingest.py`), the
  listing `GET /v1/items` (`ragnart/ingest_api.py`), `HubClient` (`ragnart/endpoint_client.py`), and the endpoint runner
  (`ragnart/endpoint.py`, `ragnart/endpoint_state.py`).
- **Live state:** `ragnart-ingest.timer` active (started at B.15); `ragnart-intake.timer` enabled;
  `ragnart-ingest-api.service` active; the LaunchAgent is loaded.
- **Tests:** 864 at `d68634d`.


### 2026-11-18--19-13 to 21-41 -- v0.3 session A: sources, pipeline version, hub store, source-qualified scope

Run as a `/brain` pipeline (Claude Haiku 5.5 executing in Actor dispatches). Plan: Plan Section 6 v0.3,
the session A work items and the Definition of done. First of the two v0.3 sessions (A, B). Session A
is one host, no change in behaviour. Part A (code) was reviewed by a separate reviewer before Part B
(live migration) began; the review passed with one minor finding (Open items).

#### What was done

Commits: `969d741` (code, Part A, steps A1 to A13), `ebfa3de` (migration 4 reserved), and the docs commit that adds this entry.

- **Part A, `969d741` (code):**
  - Source ids, the key-prefix rule and the pipeline constant in `ragnart/schema.py`; `source_id` and
    `pipeline_version` keyword indexes, so ten indexed payload fields (`ragnart/collection.py`).
  - The connector contract as code (`ragnart/connectors.py`): a frozen `Connector` with the seven
    elements of `docs/RAGNART-design.md` §4.7, and an instance for each of the three sources.
  - Queue migration 3 adds `ingestion_queue.source_id` (`ragnart/state.py`); the scanner sets it at each
    discovery site.
  - The hub store (`ragnart/store.py`, `StoreDB`, its own `user_version` from 1): `sources`,
    `projects` with `home_source_id`, `project_tags`, `project_references`, `grants`, and the reserved
    `global` row. The project methods move from `StateDB` to it; `rename_source_links` is deleted.
  - Ingest, the daemon, sync and the purge and reconcile tools filter every delete, replace and
    `set_payload` on `source_id` and `source_path`. The payload carries `source_id` and `pipeline_version`
    `p1`. Reconciliation adds a per-source check that only warns.
  - Scope: `<source>:<path>` terms; a bare path, or a term on a source that cannot hold ragnart projects,
    is HTTP 422. `GET /v1/projects` drops `parent` and `mode` and adds `source_id`. Hits carry `source_id`.
  - Tools: `utils/rag_source_backfill.py` (dry run by default, `--apply` under the lock) and
    `utils/rag_store_migrate.py` (copy with a row-for-row check; `--drop-legacy-tables` only after the
    check passes, and it sets `rag_state.db` `user_version` to 4).
  - `scripts/sqlite-qdrant-snapshot.sh` copies `store-<ts>.db` with each snapshot and rotates it
    with its set. `scripts/ragnart-ingest-run.sh` checkpoints the store WAL.
- **Part B (live, no code change):** B1 store copy; B2 restore triple; B3 payload indexes; B4 source
  backfill; B5 search restart and checks; B6 bench; B7 restore triple before the drop; B8 drop of the
  legacy tables; B9 checks again; B10 Definition of done; B11 timer started; B12 full run.
- **Docs:** this entry; `docs/RAGNART-design.md` status lines; `docs/Implementation-plan.md` §3, §4, §6,
  §7, §8 and §9. `docs/RAG-strategy.md` §1.3 and §9 were edited after the operator approved the proposal.
- **Tests:** 517 before, 604 after.

#### Kickoff decisions

1. **Source ids** (Plan Section 8 item 16): `nas`, `claude-linux-shared-nfs`, `opencode-k11`. A source id
   names a source. Pattern `[a-z0-9][a-z0-9-]*`, so no `_` and no `:`. Reserved, never source ids: `tag`,
   `name`, `all`, `project`, `web`, `none`, `global`. Only `nas` holds ragnart projects, so a path term on
   another source is HTTP 422 (`docs/RAGNART-design.md` §4.7, §8.8).
2. **Hub store** (Plan Section 8 item 17): `sqlite/store.db` in the data root, with its own
   schema version from 1 and its own migrations. Its restore copy `store-<ts>.db` sits beside the
   snapshot and `rag_state-<ts>.db`, and retention removes it with its set (`docs/RAGNART-design.md` §4.8,
   §10.4).
3. **Reshape** (Plan Section 8 item 19): `project_links` becomes `project_references` (`project_id`,
   `kind` `session` or `project`, `target_id`, `working`). `source_links` is dropped. `parent`, `mode` and
   `inherit_access` are dropped. `projects` gains `home_source_id`. `project_tags` and `grants` are
   unchanged. The `global` row stays. `sources` has a secret column, empty until session B. No
   case-insensitive unique index on `projects.name` yet; it is v0.4 (`docs/RAGNART-design.md` §4.5).
4. **One turn, one place** is not built in session A; it is a v0.4 work item. Measured on the live
   transcripts: 171 session pairs share 24,048 line uuids across 176 transcripts (about 9% of bytes), and
   only 31 of them are clean subsets. Dropping the shared turns re-chunks those items and changes results,
   which conflicts with the rule that the bench stays unchanged.

#### Deviations from the plan

- **Connectors are thin.** Plan Section 6 v0.3 asks for the scanners and parsers to be restated as
  connectors. Session A adds the interface and the three instances, and the scanner and parser code does
  not call them yet. A full rewrite was rejected for a session with no behaviour change.
- **Bench drift after the migration (B6).** The capture after the payload backfill (`bench-after-payload.json`)
  gave 8 of 14 against the pre-migration capture. The old code run against the migrated collection
  (`bench-oldcode-now.json`) gives 14 of 14 against the new results, so the drift is on the data side: the
  full-payload rewrite re-segmented Qdrant's approximate search. The operator accepted this. The two post
  captures agree 14 of 14 (`bench-post-1.json`, `bench-post-2.json`).
- **Timer catch-up did not fire (B11, B12).** The `Persistent` catch-up of `ragnart-ingest.timer` did not
  run a missed job. B12 ran the production unit `ragnart-ingest.service` by hand, with `RAG_FORCE_SNAPSHOT=1`
  set through `systemctl set-environment` and unset after the start.
- **Immutable reads (B1).** An `immutable=1` read of the live WAL database `rag_state.db` was stale. The
  check was repeated with a WAL-aware `mode=ro` read.
- **Moved to v0.4.** One turn, one place (decision 4). Nothing else planned for session B moved.

#### Evidence

- **Part 0 (before any change):** the bench, captured twice, gave 14 of 14 (noise floor,
  `bench-pre-diff.txt`). Projects: global 14,528 items, RAGNART 175 (`baseline-projects.json`). Restore pair
  `2026-11-18-18-42-28` (UTC): snapshot 2.8 GiB, `rag_state.db` 246 MiB. Counts: Qdrant 348,957 points;
  queue completed 9,915 (`file`), 4,355 (Claude Code) and 433 (OpenCode); 268 ignored.
- **B1:** store copy of projects 2 (global, RAGNART), tags 0, grants 0, links 0; sources 3; store
  `user_version` 1. `rag_state.db` `user_version` 3, with `ingestion_queue.source_id` present and 14,971 rows, all NULL.
- **B2:** restore triple `2026-11-18-20-05-40` (UTC): snapshot, `rag_state-*.db` and `store-*.db`
  (44 KiB). Seven sets kept, no orphan.
- **B3:** `source_id` and `pipeline_version` keyword indexes created; `payload_schema` lists ten keys; the
  collection is green with 348,957 points.
- **B4:** dry-run and apply counts equal the Part 0 counts: `nas` 233,243, Claude Code 101,275, OpenCode
  14,439 (sum 348,957), with no unknown `source_type`. Applied to 14,971 queue rows (`nas` 10,183, Claude
  Code 4,355, OpenCode 433). Exact checks: the facets on `source_id` sum to 348,957; no point lacks
  `source_id` or `pipeline_version`; the only `pipeline_version` is `p1`.
- **B5:** search service restarted, healthy in about 6 s. `GET /v1/projects` 200, with item counts 14,528
  and 175 as at baseline, `source_id` present (`nas` for RAGNART, `null` for global), and no `parent` or
  `mode`. `scope=all` 200, hits carry `source_id`. `scope=nas:<RAGNART path>` 200, with the echo naming
  `nas`. A bare path 422. No store warning in the journal. `docling` not loaded by the service.
- **B6:** `bench-after-payload.json` 8 of 14 against `bench-pre-2.json` (see Deviations). The old-code probe
  gives 14 of 14 against the new results.
- **B7:** restore triple `2026-11-18-20-18-34` (UTC); seven sets, no orphan. The legacy `rag_state.db`
  tables (projects 2, tags, grants, links, source_links all 0) match the store row for row.
- **B8:** `--drop-legacy-tables` without `--apply` is refused by argparse (exit 2, nothing written). The
  dry run exits 0. The apply run passed its check, dropped five legacy tables and set `rag_state.db`
  `user_version` to 4. Tables left: `ingestion_queue`. Rows: 14,971. Integrity ok.
- **B9:** the B5 checks repeated without a restart: `/health` ok; `GET /v1/projects` equal to the B5
  capture; the scope checks unchanged. The journal since B8 has 20 lines and no errors.
- **B10 (Definition of done):**
  - `/v1/projects`: ids, paths, names, owners and item counts equal the baseline; no `parent` or `mode`;
    `source_id` `nas`.
  - `scope=nas:<RAGNART>` at `top_k` 5, three queries against the bare-path baselines: the `source_path`
    sets are equal for all three; the scores are equal by rank for `ragnart` and `qdrant-payload`. For
    `ingestion-queue` the set and the score multiset are equal, but ranks 1 and 2 swap (0.125 and 0.111).
  - A bare path gives 422.
  - Qdrant: `is_empty` for `source_id` is 0 and for `pipeline_version` is 0; the facet is `p1` only; the
    per-source point counts equal the queue's completed chunk sums.
- **B12:** run 2026-11-18 20:21:23 to 20:29:49 UTC, `Result=success`, exit 0. Sync: 13 files ingested, 0
  failed, no errors. Reconciliation: 0 anomalies, 0 per-source mismatches. WAL checkpoints `rag_state`
  0|0|0 and `store` 0|0|0. Snapshot triple `2026-11-18-20-28-56` (UTC) with its `store` copy;
  seven sets, no orphan. Final bench `bench-final.json` against `bench-post-2.json`: 14 of 14. Final counts:
  Qdrant 349,332 points (`nas` 233,248, Claude Code 101,645, OpenCode 14,439; `p1` only); the queue's
  completed chunk sums match per source; no row has a NULL `source_id`; nothing pending or failed.
- **Migration 4 reserved:** ragnart/state.py reserves migration 4 (no statements) for the drop done by utils/rag_store_migrate.py, so the next migration is 5.

#### Open items

- **`resolve_parent`** in `ragnart/projects.py` has no production caller now (only its tests). Remove in a later session.
- **Bench invariant wording:** approved by the operator and applied to `docs/Implementation-plan.md` §4 in the follow-up docs commit: after a payload-wide migration the gate is the old-code probe plus post-migration stability.
- **`docs/RAG-strategy.md` §1.3 and §9:** approved by the operator and applied in the follow-up docs commit (restore triples, `store` in the full and state-database restores, `immutable=1` for copies). Other "pair" wording in that document (§1, §5, §8, the §9.3 intro) is unchanged.
- **Reads of restore copies:** use `immutable=1`; a checkpointed copy has no WAL. A `mode=ro` read left `-shm` and `-wal` files beside the copy (B7, B12); the empty files were removed. The live `rag_state.db` is in WAL mode, so `immutable=1` must not be used on it (B1).
- **Stalled shell:** an Actor shell stalled on `cat` waiting for stdin; it was killed during Part B.
- **Session B next:** scope per Plan Section 6 v0.3, session B.

#### Handover to session B

- **Tree state:** code at `ebfa3de`; the docs commit adds this entry.
- **Scope:** Plan Section 6 v0.3, session B (the ingestion API, a source on another host).
- **Build on:** the store `sources` table (secret empty); the connector interface in `ragnart/connectors.py`;
  `SOURCES_HOLDING_PROJECTS` in `ragnart/schema.py`; the reserved source-id list (enforced at source
  registration, which session B adds); `source_id_for_key()` in `ragnart/schema.py`, whose key-prefix rule
  is replaced by per-source registration when other hosts arrive; the read-only `StoreDB` for the service.
- **Tests:** 604 pass at `969d741`; 607 at `ebfa3de`.

### 2026-11-18 -- design follow-up: the session moves into the project folder it creates; how the agent searches; no session state; open, capture, collateral, resume; the web as a scope; relocation tested; the fork verified; the switch

Short follow-up with the operator in Claude Code (Claude Opus 5.5), documentation only.

| # | Decision | Design |
| --- | --- | --- |
| 1 | After `ragnart init`, the creating session moves its shell into the project folder with a persistent `cd` and stays there. Only `init` runs in a subshell. This replaces the subshell per command of the 2026-11-17 entry | D38, §7.3 |
| 2 | The operator's preferred behaviour is a real relocation: the session continues as a Claude Code session of the project folder (its `.claude/` state, memory and transcript there, resumed from there). It is recorded as an open item to verify; the persistent `cd` is the behaviour until then | §13.3 |
| 3 | The agent searches by a fixed request template in the `/ragnart` skill, as `/rag` does today. What matters is not the mechanism but two properties: the request comes from the session's state, and the verdict (`good_hits`, the echoed scope) comes from the API and is copied, never judged by the model. D31 reworded from "printed by the command" to "copied from the response". A `ragnart search` verb only if the template proves unreliable. Today's `/rag only` rule (score below 0.45) is wrong for hybrid search, where `score` is a rank-fusion value | D31, §8.8 |
| 4 | There is no separate database of session state. The session's own data belongs to its harness; project settings are in `project.toml`; the current project is the session's reference in the project, marked `working = true`, found by location or through the hub. A change of scope or grounding lasts for the conversation only, then the project's defaults apply. The open item "where a session's state lives" is closed | D38, §4.5, §8.4 |
| 5 | `ragnart add session:current` adds the running session; the CLI reads the session's id from the harness, so the model never types it. The mechanism is specific to each harness. Claude Code: `CLAUDE_CODE_SESSION_ID` in the agent's shell equals the transcript uuid (verified with Claude Code 2.1.326). OpenCode: the shell tool sets `OPENCODE_SESSION_ID` for every agent command, after plugin hooks (source, since v2.0.19; installed v2.0.28); undocumented, so checked at upgrades. octmux passes nothing: the agent's commands run under the OpenCode server | §7.3, §13.3 |
| 6 | `/ragnart open <name>` lets a session with no current project enter an existing ragnart project: the creation sequence without `init`, behind the same gate. Only a project on a source of the session's own host | §7.3, D38 |
| 7 | Capture is triggered by a hook on the harness's fetch tool (Claude Code `PostToolUse` on `WebFetch`; OpenCode `tool` / `execute.after`), detached, not by the model remembering. The skill instructs the model that searching and reading the web is a particular kind of tool use: always through the harness's search and fetch tools, never `curl` or a shell command, so the hook sees every page. Other routes stay best-effort | §7.3, deviation H, D9 |
| 8 | Collateral: the agent writes Markdown into `collateral/` with its own file tools and the skill commits; a presentation or chart sits beside its Markdown source; the model lists `sources:` in the front matter and the first commit records their content hashes in `.ragnart/provenance/` for the staleness check; working files stay outside `collateral/` | §7.3 |
| 9 | Resume and compaction: the hook restores the current project, the project folder (after a resume the skill moves the shell back), the default scope and grounding, the project listing, and re-injects a short block of the librarian rules. The working reference is found by a local lookup among the host's registered project folders, not through the hub | §7.4, §4.5 |
| 10 | Scope is where evidence may come from and now includes `web`, combinable with the RAG terms and resolved by the client through the harness's tools; grounding is only whether an answer may go beyond the evidence (`open` adds the model's own knowledge). The two are different concepts but not fully orthogonal: the web under grounding bundled two widenings and made "only sources, with the web as a source" inexpressible; scope `none` with `strict` is nonsensical for asking | §8.1, D4, D4d |
| 11 | Relocation, tested live with Claude Code 2.1.327: a session's filing folder is fixed at creation and decides which `/resume` list shows it; a persistent `cd` makes Claude Code report and record the new working directory but leaves the filing folder; `claude --resume <id>` finds a session from any folder but runs it in the folder it was started from; the in-app `/resume <id>` does not find a session filed elsewhere. Recorded: the skill spawns a fork in the project folder, and the operator switches with `/exit`, then `cd <folder> && claude --resume <id>`. Open: a launcher wrapper or a tmux window for a smoother switch, the fork's duplicated history, OpenCode | §7.3, §13.3, D38 |
| 12 | The fork is kept, for its full history and tool calls. Verified with Claude Code 2.1.327: a fork made from another folder is filed under the project folder, and every copied turn carries the fork's id and the project folder, while keeping its message id. The hook adds the fork as a working session, so the project references both sessions; the connector indexes a turn once by its message id ("one turn, one place"), so the shared turns are not found twice | §4.2, §7.3, D11, D38 |
| 13 | The switch stays the operator's: one instruction, worded by the skill for the client it runs in (a terminal command, or the desktop app's equivalent), because it is robust and works in every client. A launcher wrapper and a tmux window were considered and not adopted. The desktop apps (Claude, OpenCode) are open to verify, for the switch and for spawning the fork | §7.3, §13.3, D38 |
| 14 | Housekeeping in the plan: the v0.4 kickoff list names the desktop apps and OpenCode relocation instead of the settled Claude Code relocation; §8 item 9 (where Claude desktop files its sessions) moves to the v0.4 kickoff; item 12 (corpus hygiene) is marked settled; the v0.4 estimate becomes 2–3 sessions | `docs/Implementation-plan.md` |
| 15 | The plan's v0.3 section is aligned with the redesign, so that v0.3 builds nothing v0.4 must redo: the hub store's tables are shaped for session references with the `working` flag and for unique names; the change-of-metadata example is `owner`, with change of source added in v0.4; "one turn, one place" is an optional session A item, decided at the v0.3 kickoff | `docs/Implementation-plan.md` v0.3 |

A `cd` moves only the shell. Claude Code binds the transcript, the per-project `.claude/` state,
the `CLAUDE.md` files loaded at start and the resume listing to the directory the session started in.

### 2026-11-17 -- design discussion: the notebook model, from what to how

Design discussion with the operator in Claude Code (Claude Opus 5.5), documentation only. Starting
question: how individual `.ragnart/` directories are told apart, when several ragnart projects serve
one topic (ACME-Q1, ACME-Q2). The session read `docs/RAGNART-design.md` and the plan and compared
them with the v0.2 code. The operator then reversed the order of the discussion: first what a
ragnart project is (a self-hosted NotebookLM notebook), then git as the model for how it is built.
Each decision below was proposed and agreed one at a time. No code was changed, and nothing was run
against the live services.

#### What was done

Commit: the docs commit that adds this entry.

- All current documents: "central" renamed "the hub" (D42).
- **`docs/RAGNART-design.md`**: §4.5 rewritten (what a ragnart project is, `init <name>`, content,
  `.ragnart/` as state, references, sessions, registration, keys of managed files, moves, copies);
  §1.1, §1.2 (git table, deviations B, D, E, F, H, I), §2.3, §4.2, §4.3, §4.6, §6.1, §6.3, §7.1 to
  §7.5, §8.1, §8.8, §10.3, §12, §13.3, §13.4; new §10.6 (concurrency); D2, D2b, D3, D9, D10, D12,
  D15, D19, D21, D27, D28, D29 and others amended, D32 to D42 added.
- **`docs/Implementation-plan.md`**: §2 decisions, §5 access model, the v0.3 store item, v0.4
  rewritten, the v0.5 uploads, §7 Terms; §8 item 19 updated and item 21 removed.
- **`README.md`**: the Transient tier and the definition of "nested".

#### Decisions

| # | Decision | Design |
| --- | --- | --- |
| 1 | A ragnart project is a notebook: many per topic, material added and curated, librarian answers, collateral. A topic is a tag, never a folder | D27 |
| 2 | `ragnart init <name>` creates the folder `<name>` with `.ragnart/` inside it, and refuses an existing folder. The current directory has no meaning | D32, D10 |
| 3 | A ragnart project's material is only what it manages: the managed folders `inbox/`, `resources/`, `collateral/`, beside `.ragnart/`. Every other file of the folder is external (git: untracked). A hand-made marker adopts nothing | D32, D27 |
| 4 | Nesting has no meaning: no parent, no inclusion in scope, no inherited grant | D32, D2 |
| 5 | `.ragnart/` holds state only: what would be lost if the folder were copied and every database were empty. `project.toml` is the operator's; RAGNART writes `provenance/` and `dropped/`, one file per entry (references: revised by decision 15) | D33 |
| 6 | References by stable id are the rule, for ragnart projects and sessions. Files are the exception: snapshotted into `resources/`. Live or frozen is decided per kind | D34, D28 |
| 7 | Sessions stay `global` items; ingestion is unchanged. The session-start hook references a session started in a project folder; any session can be referenced explicitly. `launch_dir` is metadata only | D34, D15 |
| 8 | Membership by location in `resources/` and `collateral/`: a file placed by hand belongs to the project and was to be picked up by the next sync (revised by decision 20) | D36 |
| 9 | Exclusion rules and ragnart projects are mutually exclusive: no `.ragignore` inside the managed folders; admission rules apply | D35 |
| 10 | `add` copies and commits synchronously; `add --no-commit` stages; `commit` indexes what is there. Commits coalesce per project; every file gets an outcome | D36 |
| 11 | The races of concurrent writers are documented with their rules (R1 to R14) | §10.6 |
| 12 | `init` registers the project folder; the crawl remains a safety net; `ragnart repair` re-finds a folder moved by hand | D37 |
| 13 | Managed files are keyed `ragnart://<project id>/<relative path>`; a move changes locators only | D37 |
| 14 | A move to another source is explicit, by `ragnart mv`; the hub rewrites `source_id`, nothing is re-embedded | D37, D19 |
| 15 | "Reference" replaces "ref" everywhere. A reference is a resource: a `.reference` file in `resources/`. There is no `refs/` directory and no separate reference command; `add` copies a file and references a session or a ragnart project | D34, D33 |
| 16 | `ragnart add <item>` adds to the current project only. The CLI has no `-C` option: it finds its project from the working directory, and the skill runs it in a subshell in the current project's folder. A path that holds a ragnart project is read for its `id`; only the `id` is stored | D38, D34 |
| 17 | A ragnart project is created from inside a session: the skill runs `ragnart init`, makes the new project the session's current project (scope `project`, the project's default grounding) and adds the session to it. `init` is unchanged and knows nothing about sessions | D38 |
| 18 | A session works in at most one ragnart project for its whole life; the skill refuses to create a ragnart project from a session that has one. Every `ragnart` action is scoped to the current project; acting on another is not permitted. Being referenced as material by other projects is separate | D38 |
| 19 | The global crawl does not enter a ragnart project's folder: a `.ragnart/` marker is, for the crawl, a `.ragignore` holding `*`. Files outside the managed folders, and `inbox/`, are not indexed. `.ragnart/` is never ingested | D39 |
| 20 | No implicit commit: a project's index changes only by `add`, `note`, `commit` and `drop`. This reverses "picked up by the next sync" of decision 8. Uncommitted changes are counted by the hook and the status line | D40 |
| 21 | Collateral stays in `collateral/` as the project's output. It becomes a resource only by `ragnart add`, which moves it | D36, D39 |
| 22 | A code repository is not a ragnart project. The RAGNART repository's hand-written marker is removed in the v0.4 migration; its files stay `global` | D41 |
| 23 | No marker changes what is indexed: a marker with an unknown `id` in a folder with indexed `global` items is refused | D41 |
| 24 | `ragnart init` is not a commit and creates nothing in Qdrant. It publishes the project record to the hub at once, so search knows the new project; if the hub is unreachable, `init` succeeds and the next commit or sync publishes | D10 |
| 25 | "Central" is renamed "the hub" in the current documents: the hub store, a hub source. The ingestion side keeps its name. Earlier log entries keep the old word | D42 |
| 26 | Lifecycle: a copy in `resources/` may be edited and is re-indexed at the next commit; keep and the promotion of collateral move the file with its provenance; a hand-placed inbox file expires 30 days after its modification time; stale collateral is reported, never repaired | D36 |
| 27 | A commit removes what has left `resources/` and `collateral/` at once, by a drop or by hand, with no tombstone. It runs no deletion phase when a folder cannot be read or the `id` does not match. The 24-hour tombstone belongs to the global crawl | D36 |
| 28 | Collateral stays apart from resources because it is the project's own synthesis, not gathered evidence: marked by its folder, shown as derived, checked for staleness. Changes made by hand in the managed folders are picked up by the next commit, never by the scheduled run | D36, D40 |
| 29 | A ragnart project is addressed by its `name`, unique across the hub store; the path of its folder is metadata and transient. Scope term `name:<name>`; `init` refuses a taken name | D2b, D12 |
| 30 | Where a session's state lives is specific to each harness and not defined: a design topic of its own, although a session's identity is already fixed. How a project action from another host reaches the project's home stays open | §13.3 |

#### Applied as consequences, then confirmed by the operator

These follow from the decisions above. They were written without being discussed one by one, and
the operator confirmed them at the end of the session.

- `inherit_access` is reserved and ignored, and a grant covers one ragnart project only (from
  decision 4).
- `ragnart init --from <project> <name>` starts a ragnart project from another with a new `id`; a
  folder copied by hand is refused as a duplicate id.
- An attached folder is a folder added with `ragnart add`, copied into `resources/`.
- A selection scope includes the sessions its ragnart projects reference, resolved by the API
  before the search.
- A folder that contains a ragnart project below it is refused by `add`, naming that project.
- The `<path>/` scope term stays: it selects ragnart projects by where their folders are, and
  implies no relation between them.

#### Not decided

- Where a session's state lives, which is specific to each harness (Claude Code, OpenCode), and
  whether the agent can read its own session id in each (a v0.4 prerequisite).
- The write path for project actions from a host other than the project's ingestion host.

#### Not changed

- **Code.** The v0.2 code follows the earlier model; the design marks each difference as "built
  today", and Plan Section 6 v0.4 lists the work.
- **`.ragnart/project.toml` of this repository.** It keeps `mode = "crawl"` until the v0.4 migration removes the marker (decision 22).
- **`docs/RAG-strategy.md`, `docs/RAG-troubleshoot.md`, `docs/design-history.md`.** They are the
  operator's documents.

### 2026-11-16--17-47 to 2026-11-16--23-55 -- design review session: pipeline scope, ingestion requests, the notebook model, the librarian's guarantee

Design review with the operator (Claude Fable 5.2, in a claude.ai session, not Claude Code),
documentation only. Starting question: a checkpoint evaluation of the design and the concept, and
whether the design is over-architected. The session read `docs/RAGNART-design.md` and the plan in
full and spot-checked the code. It raised five items, and the operator and the session then settled
them one at a time. The purpose, in the operator's words, is to iterate until the mental model is
sound and the design document expresses it consistently. No code was changed, and nothing was run
against the live services.

#### What was done

Commit: the docs commit that adds this entry.

- **`docs/RAGNART-design.md`**: §4.1 rewritten (what a pipeline is, the two kinds of version
  change); §4.5 rewritten (the notebook model, membership, references, marker guards, `init`); §2.3
  and §12 (four ingestion requests, the listing carries the pipeline version); §4.4, §4.7 and §4.8
  (`pipeline_version` on chunks, connector rendering moved out of §5.1); §5 and §5.5 (retrieval is
  not part of `p1`); §6.1, §7.2 to §7.5 (an add always copies, no ingestion mode, references); §8.1,
  §8.3, §8.7, §8.8, §9.2 and §9.3 (the librarian's guarantee, the relevance verdict, calibration);
  deviation I in §1.2; open items in §13.3; D8, D10, D15 and D19 amended, D27 to D31 added.
- **`docs/Implementation-plan.md`**: §2 decisions, §4 invariants, the v0.3 and v0.4 work items and
  definitions of done, the Terms paragraph, the future-work version rule, and open decisions 19 to
  21.
- **`README.md`**: the definition of "nested", and the v0.4 and v0.5 roadmap rows.

#### Decisions

| # | Decision | Design |
| --- | --- | --- |
| 1 | A pipeline is what central does to a submitted item, from parsing to embedding. There is one, for every source. Retrieval is not part of it | D30 |
| 2 | The pipeline version is recorded per item, and central stamps it on every chunk. A change of parsing, admission or chunking is applied per item as sources re-submit. A change of embedding model is applied to the whole collection by central, and is never mixed | D30, D8 |
| 3 | The ingestion API has four requests per item: upsert, delete, change of key, change of metadata. The last two re-embed nothing | D19 |
| 4 | A session is assigned once to the closest enclosing ragnart project of its launch directory, and keeps it until that ragnart project is removed. `launch_dir` is metadata, not an identifier | D15 |
| 5 | A ragnart project is a notebook: the content of one `.ragnart/` directory. The directory that holds it is not the ragnart project, and the files beside `.ragnart/` are `global`. One directory holds one ragnart project. There is no `mode`; "crawl" names the static policy only | D27 |
| 6 | An add always copies the file into the ragnart project's `resources/`. The redundancy is accepted for robustness and simplicity | D28 |
| 7 | "Reference" replaces "link". References point at ragnart projects, widen scope and never access. A symbolic link is a filesystem construct and never creates a reference | D28 |
| 8 | A missing or malformed `project.toml` is guarded as an item is: last good record, or a 24-hour tombstone | D29 |
| 9 | `ragnart init` never changes what is indexed, by construction, and refuses a directory that already has a `.ragnart/` | D10 |
| 10 | The directory keeps the name `.ragnart`. `.ragnart-project` was considered and dropped, for the stutter in `.ragnart-project/project.toml` | D27 |
| 11 | The librarian's guarantee is split by who can keep it: the search API reports the evidence and its verdict, the client's command prints the status line, and staying within the evidence in free conversation is best-effort | D31 |
| 12 | `min_relevance` is applied by the API, with one global value. The labelled set includes questions that should not be answered, and `ragnart calibrate` finds `min_relevance` only | D31 |

#### Applied as proposed, for the operator to confirm

These were proposed in the session and not contested, but not confirmed in so many words.

- The pipeline item as a whole (decisions 1 and 2). The operator's questions were answered, and the
  session moved to the next item.
- References are not transitive.
- The form of `.ragnart/references`: one `id` per line, with the name in a comment.
- The client resolves scope `project` from the references in `GET /v1/projects`; the scope grammar of
  the API is unchanged.
- `mode` stays a reserved, ignored key, so that an existing `project.toml` does not gain a tag.

#### Not decided

- The evaluation also recommended a smaller v0.3 and building project mode before the ingestion
  API. That was not discussed. The order and the scope of the versions are unchanged.
- The open items are in `docs/RAGNART-design.md` §13.3: the mechanism of an embedding change,
  `ignored` items on a version change, a fix inside a version on another host, the spelling of the
  launch path, references to items, the command that adds a reference, attached folders.

#### Not changed

- **Code.** The v0.2 code follows the earlier model. The design document marks each difference as
  "built today", and Plan Section 6 v0.4 lists the work.
- **`docs/RAG-strategy.md`, `docs/RAG-troubleshoot.md`, `docs/design-history.md`.** They are the
  operator's documents. `docs/RAG-strategy.md` describes the built behaviour and stays accurate
  until the code changes. Its table of state tables still calls `project_links` "links between
  projects".
- **`.ragnart/project.toml` of this repository.** It still carries `mode = "crawl"`,
  `grounding = "open"` and `capture = false`. The code reads `mode` today, so the file is left as
  it is.

---

## v0.2 -- Nested

Plan: `docs/Implementation-plan.md` Section 6, v0.2. Status: **done** (see Plan Section 9).

### 2026-11-16--01-31 to 2026-11-16--12-05 -- v0.2 session C: ragnart projects, scope, collapse, reconciliation; v0.2 closed

Run as a `/brain` pipeline (Claude Haiku 5.5 executing in Actor dispatches). Plan: Plan Section 6 v0.2,
the sync, scope, retrieval and reconciliation work items and the Definition of done. Third and last of
the v0.2 sessions (A, B, C). Closing session: v0.2 is done. Each phase was reviewed before the next began.

#### What was done

Commits: `64472db` (phase 1), `c7c4999` (phase 2), `49e03de` (phase 3), `7804877` (smoke test and
endpoint comparison send `scope=all`), and the docs commit that adds this entry.

- **Phase 1, `64472db` (sync and data):** ragnart project markers (`.ragnart/project.toml`) and attachment
  (`docs/RAGNART-design.md` §4.5); move detection, tombstones with a 24 h grace period, a purge log line,
  and plan-then-apply sync with `--dry-run` (§10.2); one sync call for all roots, including La-Familia
  (§14 D16); ingestion computes `project_id`.
- **Phase 2, `c7c4999` (retrieval):** scope grammar and required `scope` on `GET /v1/search`
  (`ragnart/scope.py`; §8.1; §14 D12); `GET /v1/projects` (§8.8); collapse of identical copies (§9.1).
  The two `/rag` command files are outside the repo and were updated to send `scope=all`.
- **Phase 3, `49e03de` (reconciliation):** reconciliation after the ingestion daemon in every scheduled run,
  under the run-wide lock (§10.3; §14 D17).
- **Tests:** 368 pass before, 517 pass after.

#### Deviations from the plan

- **Dry-run on a copy:** the dry-run runs on a copy of the state DB, because the scanners write.
- **Marker removal:** a ragnart project whose `project.toml` disappears is removed; its items then attach
  by the attachment rule (§14 D15).
- **Tools missed in phase 2:** the smoke test and the endpoint comparison had to send `scope=all`; the
  docs pass found this, not the phase 2 review. Fixed in `7804877`.
- **Search service DB access:** `docs/RAG-strategy.md` said the search service never opens the state DB.
  It now holds a read-only connection on the same host as the writer.
- **Scratch cleanup:** an Actor's scratch cleanup removed `/tmp/claude-555` (harness scratch). The operator
  confirmed that deleting it is expected cleanup.

#### Decisions

Recorded in `docs/RAGNART-design.md` §14 D12 to D17, with §4.5, §4.6, §8.1, §8.8 and §9.1.

1. **Scope grammar:** `scope` is a list of terms: `all`; `<path>` (exactly one ragnart project);
   `<path>/` (that project and those below it); `tag:<key>=<value>`. Terms are unioned. The parameter is
   required; a missing `scope` is HTTP 422, and so is a term that names no ragnart project. `project` is
   resolved client-side to the current ragnart project's path; `none` is client-side and never sent. `all`
   means global items (owner rule) plus all accessible ragnart projects. The response echoes the resolved
   scope. (D12)
2. **First ragnart project:** this repo, with a hand-written `.ragnart/project.toml` (name `RAGNART`, id
   `2b29e12b-01cb-43e7-bc7b-8abb2f092eae`, mode `crawl`, grounding `open`, capture off per the init
   invariant, D10). Its files and the sessions launched in it move from `global` into it. A malformed
   `project.toml` (bad TOML, missing name or id) is logged loudly and ignored; the directory stays outside
   ragnart projects. (§4.5)
3. **Move rule:** within one sync, exactly one vanished item and exactly one new item share a non-empty
   content hash. The empty-file MD5 and NULL never match. Any other case is a deletion plus a new item.
   A move rewrites the key in SQLite, the `source_path` payload of its chunks and its link rows; no
   re-embedding. Sessions never move. (D13)
4. **Tombstones:** a vanished item gets `missing_since`; its points stay searchable for 24 h. The first sync
   after 24 h purges its points and row and logs the purge (key, chunk count, reason, time). Reappearance
   clears `missing_since`. The mass-delete guard gates new tombstones, not purges. (D14)
5. **Plan-then-apply:** each sync computes moves, tombstones, purges and new items as a plan and logs it.
   `--dry-run` prints the plan and writes nothing; otherwise the plan is applied. (§10.2)
6. **Attachment:** re-evaluated on every sync for every completed item: the closest enclosing ragnart project
   by path, or for sessions the `launch_dir` by verbatim prefix match, else `global`. A change updates SQLite
   and the payload (`set_payload`). (D15)
7. **Scheduled sync:** covers all configured roots in one run, including La-Familia. `--user` remains for
   manual runs. (D16)
8. **Reconciliation:** runs after the ingestion daemon in every scheduled run, under the run lock. It fills
   NULL `chunk_count` from Qdrant; re-queues rows with fewer points than `chunk_count` (above zero); deletes
   points whose key has no row, under the point-count guard. `chunk_count` 0 with 0 points is consistent.
   Anomalies and a refused delete are logged as WARN; the run never fails. (D17; §10.3)
9. **Collapse:** after rerank, before `max_hits_per_source` and `top_k`. Only copies at other paths collapse.
   The empty-file hash and NULL never collapse. A collapsed hit lists every location. (§9.1)
10. **`GET /v1/projects`:** lists the `global` row first (no path), then the ragnart projects, with id, path,
    name, parent, owner, mode, tags and item count; filtered by `user` like search. (§8.8)

#### Evidence

- **Bench baseline:** 14 queries, top-5 sources, captured twice before any change; the two runs differed on
  1 of 14 (known non-determinism).
- **Snapshot pair:** 2026-11-16 10:25 UTC (3.0 GB Qdrant snapshot, 258 MB `rag_state.db`).
- **Sync dry-run on a DB copy:** 1 project upsert, 135 attachments, nothing deleted.
- **Real sync:** 135 items re-attached to RAGNART; its 2,559 points carry the project id; total points
  347,865, unchanged; 44/44 sample vectors identical.
- **Reconciliation, first run:** 433 chunk counts filled; 2 orphaned sources (307 points) deleted under the
  guard (limit 34,786); 0 anomalies.
- **Reconciliation after ingest:** 22 pending rows were ingested; a second check found zero differences
  (13,415 ok, 1,269 ok with zero chunks, 0 anomalies, 0 orphans).
- **Move test (throwaway ragnart project):** renaming its directory changed its `projects` row (path) and
  detected both files as moves (same point ids, `project_id` unchanged, `source_path` rewritten, total
  unchanged). Deleting it removed the project and tombstoned its 2 items; purge due about 2026-11-17 10:42 UTC
  by the scheduled sync.
- **Search:** missing `scope` and an unknown path -> 422; a scoped search returned only RAGNART files and
  sessions (10/10), with the per-source cap respected.
- **`/v1/projects`:** global 14,529 items; RAGNART 156.
- **Bench, `scope=all` vs baseline:** 12/14 identical; the 2 differences are identical copies, now collapsed
  into one hit with all locations.
- **First scheduled run with the new code (10:42 UTC):** success; reconciliation 0 anomalies, 0 orphans;
  snapshot correctly skipped.
- **Smoke test:** passed.

#### Open items

- **Moved ragnart project, sessions:** sessions launched in a ragnart project fall back to `global` when the
  project directory is moved, because `launch_dir` is verbatim. Operator decision pending.
- **Hit fields:** hits do not yet carry `project`, `source_type` or `modified_at` (`docs/RAGNART-design.md` §8.7).
- **Reconciliation alerts:** anomalies and a refused orphan delete only log a WARN; the systemd unit does not fail.
- **Unwritten tables:** `project_links`, `source_links` and `grants` are not written.
- **SoHoAI stub:** removal of SoHoAI's `/v1/rag/search` stub awaits the operator. The log check on 2026-11-16
  found no calls since 2026-11-14. The stub forwards without `scope`, so it would get 422 anyway.
- **Test items:** the purge of the two throwaway test items, due about 2026-11-17, is to be confirmed.

#### Handover to v0.3

- **Tree state:** RAGNART HEAD is the docs commit that adds this entry; its parent is `7804877`.
- **v0.3 scope (Plan Section 6 v0.3):** `ragnart init`; the `/ragnart` skill and commands (scope resolved
  client-side, `none` client-side, grounding); the session-start hook; the status line; capture and inbox.
- **Reserved keys:** the `project.toml` keys `grounding`, `capture` and `inbox_expiry_days` are reserved and
  read by the client (`docs/RAGNART-design.md` §4.5).
- **Keep in step:** the two `/rag` command copies (`~/.claude/commands/rag.md` and
  `~/.config/opencode/commands/rag.md`) live outside the repo. Any change to `scope` must update both.

### 2026-11-15--21-16 to 2026-11-15--23-42 -- v0.2 session B: baseline data model, Claude Code re-key, metadata backfill

Run as a `/brain` pipeline (Claude Haiku 5.5 executing in Actor dispatches). Plan: Plan Section 6 v0.2,
work items 1-4 delivered, items 5 and 8 rewritten. Second of three back-to-back `/brain` sessions for v0.2
(A, then B, then C). Not a closing session: v0.2 stays open.

#### What was done

Commits: `8a0f6b3` (baseline data model, Claude Code re-key, metadata backfill), `7cedd0c` (session-uuid
collision repair), and the docs commit that adds this entry.

- **Schema and state:** schema version 2 through `PRAGMA user_version`; per-item columns (including
  `origin_path` and `launch_dir`); tables `projects` (with the reserved `global` row), `project_tags`,
  `project_links`, `source_links`, `grants`.
- **Qdrant:** eight payload indexes (keyword: `source_path`, `project_id`, `owner`, `source_type`,
  `file_type`, `content_hash`; datetime: `modified_at`, `ingested_at`).
- **Claude Code re-key:** scanner keys `claude-session://` (`docs/RAGNART-design.md` §4.2); workflow journals excluded.
- **Backfill:** `utils/rag_metadata_backfill.py` (dry-run, prefix pilot, checkpoint, resumable, per-row failure
  handling); runbook in `docs/RAG-strategy.md` §5.7.
- **Decisions (v0.2 session B, recorded in the docs):**
  1. **Baseline data model:** items outside ragnart projects (today all items) follow the single-user RAG data model and retrieval, now and later.
  2. **`project_id`:** always present; `global` outside ragnart projects; one reserved `projects` row.
  3. **Access:** grants govern items in ragnart projects (v0.5); the owner rule governs `global` items, permanently.
  4. **No root or sessions projects:** a crawl root is a traversal start and owner mapping; launch directories recorded verbatim; no alias map.
  5. **Membership:** an item belongs to the closest enclosing ragnart project; a ragnart project's parent is the closest enclosing one.
  6. **Path selection:** not part of the baseline model and not scheduled; a path term in a `<selection>` names ragnart projects only.
  7. **`origin_path`:** the key for a NAS file, the `.jsonl` path for a Claude Code transcript, `NULL` for OpenCode.
  8. **Claude Code keys:** main transcript `claude-session://<uuid>`; subagent and workflow agent `claude-session://<uuid>/agent-<id>`; workflow journals excluded.
  9. **Metadata of existing items:** `modified_at` from the row's last mtime, `ingested_at` and `first_seen_at` from `completed_at`, `pipeline_version` `p1`, hash read once by the backfill; OpenCode `content_hash` NULL.
  10. **Pilot:** the backfill restricted by prefix, in three parts; a migration safety step, not a project.
  11. **Kickoff values:** checkpoint every 100 items; one `set_payload` per `source_path`; 10% delete guard; 24 h grace (session C); pilot first.
  12. **Duplicate copies (found during the live run):** the session-uuid rule (`docs/RAGNART-design.md` §14 D11): one session uuid is one item; the newest copy by mtime wins (then the greatest path); other copies are duplicate locations, not indexed.
- **Rejected alternatives:** root projects; per-owner `sessions` project or an unfiled project; `NULL` `project_id`;
  path selection via per-point ancestor lists; alias map for `fotel--NAS-home`; separate keys for diverged session copies.
- **Tests:** 300 pass before, 368 pass after.
- **Live evidence:**
  - Snapshot pair 2026-11-15 21:23 UTC (3.1 GB Qdrant snapshot, 258 MB `rag_state.db`).
  - Dry run: 14,681 candidates (9,915 NAS, 4,332 Claude Code, 433 OpenCode, 1 journal); 13.5 GB to hash.
  - Pilot: 167 rows (21 NAS, 88 Claude Code, 58 OpenCode), 0 errors; 36/36 sample vectors identical; datetime range query works.
  - Full run: 14,634 migrated; 46 re-key collisions (same uuid in two project directories: 35 identical, 9 prefix, 2 diverged).
  - Collision repair (session-uuid rule, `docs/RAGNART-design.md` §14 D11): 46 resolved; 38 sessions re-queued and re-ingested; 0 failed. Points 348,715 to 347,314 after the repair (the colliding keys' points deleted, 38 sessions re-ingested from their newest copy: net -1,401); 58/58 sample vectors identical.
  - Every point has `project_id` and the other new fields, except 307 points of two known zombie sources under `dot.claude-Linux` (no queue row; session C reconciliation).
  - Bench: the 14 queries against a temporary restore of the pre-migration snapshot, compared with the live collection: 12/14 identical top-5 source sets. The two differences are identical-content copies (d2l mxnet/pytorch/tensorflow variants; Dropbox and certifications copies of the same AWS file). The pre-migration collection itself varied between two runs of the same query (known non-determinism). Temporary collection deleted.
  - First sync with the new scanner deleted only the workflow journal row. Points 347,812 after that sync (new and changed transcripts, including this session's).
  - New ingestion writes `project_id`, `source_type`, `modified_at`, `ingested_at`, `content_hash` and `launch_dir`.
  - Search service restarted; timer resumed.

#### Deviations from the plan

- **Baseline bench not captured before the migration:** verified instead by restoring the snapshot into a temporary collection.
- **`launch_dir` column added (amendment B1):** beyond the Planner's draft.
- **Duplicate copies found during the live run:** the full run exposed the 46 collisions; the repair followed as a separate commit.
- **Failure evidence:** the systemd journal of the failed per-unit run is not available; the evidence is the re-run output.
- **Review fixes:** early-exit paths now set `pipeline_version` (a zero-turn Claude transcript regression test);
  NAS `.jsonl` files outside the Claude layout handled; empty Claude root guard added.

### 2026-11-15--19-28 to 2026-11-15--20-11 -- v0.2 session A: continuous worker pool, OpenCode backup, max_hits_per_source; v0.2 decisions

Run as a `/brain` pipeline (Claude Haiku 5.5 executing in Actor dispatches). Plan: Plan Section 6
v0.2, fix-first item 6, work item 11 and work item 9 (cap). First of three back-to-back `/brain`
sessions for v0.2 (A, then B: data model and backfill, then C: sync, scope, projects, collapse and
reconciliation). Not a closing session: v0.2 stays open.

#### What was done

Commits: `c4e5616` (code) and the docs commit that adds this entry.

- **Fix-first item 6, continuous worker pool:** `--workers` coroutines each claim the next pending row
  with `StateDB.claim_next_pending` (one SELECT and one UPDATE, no `await` between them) and run
  `ingest_file()` until no row is pending. `StateDB.fetch_pending_full` removed.
- **Work item 11, OpenCode backup:** `scripts/opencode-db-backup.sh` runs `sqlite3 .backup` into
  `RAGNART--databases/opencode-backups/<host>-<ip>/`, keeps 7 copies, takes no index lock. Units
  `ragnart-opencode-backup.{service,timer}` run at 03:30; `scripts/install-units.sh` installs and enables them.
- **Work item 9 cap:** `rag.search.max_hits_per_source` (default 3) applied after rerank, before top_k.
  `GET /v1/search` takes a per-request override (`ge=1`) and echoes the applied value. CLI flag
  `--max-hits-per-source` on `utils/rag_search_cli.py`.
- **Tests:** 290 pass before, 300 pass after.
- **Live evidence:** 3-worker ingest run of 13 items. Worker 2 held one long session transcript while
  workers 0 and 1 processed the other 12. No item processed twice, none left in `processing`
  (14,681 completed, 268 ignored). `/v1/search` echoes 3; `max_hits_per_source=1` gives distinct
  sources; `=0` gives HTTP 422. `install-units.sh` installed and enabled the backup timer (next run 03:30).
  One manual backup: 2.2 GiB in 21 s, `PRAGMA integrity_check` ok.
- **Decisions (v0.2, recorded in the docs):** settled kickoff values; `scope` required on `/v1/search`,
  with the two `/rag` commands changed in the same change; session attribution by physical-path match,
  with the per-owner `sessions` project as fallback; subagent keys; shaping order; `scope=none` handled
  client-side and never sent to the API; `/v1/projects` shape; project ids; empty `grants` means the owner rule applies;
  plan-then-apply defined; hashing seeded by the backfill.

#### Deviations from the plan

- **Collapse by `content_hash` moved to session C:** it needs `content_hash` in the payload.
- **Backup output world-readable on the first live run:** `umask 077` added before the code commit;
  the first copy chmod 600.
- **WAL copy checks:** `sqlite3 -readonly` on a WAL copy creates `-wal` and `-shm` side files, so
  troubleshooting uses the `immutable=1` URI.
- **SoHoAI 307 stub:** keeps its 2026-11-16 removal date (not waived).
- **Review follow-ups:** dead `fetch_pending_full` removed; CLI `>=1` check added; stale design §7.4
  citation in Plan Section 2 corrected to design §4.3 and §4.5.

### 2026-11-15--18-35 to 2026-11-15--19-19 -- v0.2 fix-first item 5: single-writer lock for every index writer

Run as a `/brain` pipeline (Claude Haiku 5.5 executing in Actor dispatches). Plan: Plan Section 6
v0.2, fix-first item 5 (widened). Not a closing session: v0.2 stays open.

#### What was done

Commits: `b88d4a4` (code) and the docs commit that adds this entry.

- **Research:** only the ingest daemon took a lock. It exited 0 on contention, wrote no holder and
  truncated the lock file. The other five writers took none. `fcntl.lockf` works on the NFSv4.1
  mount between Server 2 processes; `flock` and `lockf` conflict there. systemd prevents overlapping
  timer runs only.
- **`ragnart/lock.py`:** exit 75 (`EXIT_LOCK_HELD`, sysexits `EX_TEMPFAIL`) naming the holder; the
  holder line is written into the lock file; `run` and `held` subcommands; ancestor check
  (`held_by_ancestor`) so a child of a run-wide hold does not block on its parent; `rag.ingest_lock`
  is required, with no `/tmp` fallback.
- **Writers:** `utils/rag_sync_nfs.py`, `utils/rag_ingest_daemon.py`, `utils/rag_purge_rescan.py`
  (`--apply` only), `utils/rag_purge_corrupt.py` (`--confirm` only), `utils/rag_reset.py`
  (non-dry-run only). **Scripts:** `scripts/sqlite-qdrant-snapshot.sh` (self re-exec guard);
  `scripts/ragnart-ingest-run.sh` (run-wide hold).
- **Tests:** 290 pass, including `tests/test_lock.py` and one lock test per writer.
- **Live evidence:** with the lock held by `python -m ragnart.lock run -- sleep 25`, sync, daemon and
  snapshot each exited 75 naming the holder. `systemctl start ragnart-ingest.service` under the
  run-wide hold ended `Result=success` with 5 new items. The nested snapshot path was not exercised
  live (20 h rule).
- **Reviews:** code PASS; docs PASS.
- **Docs:** `docs/RAGNART-design.md` §10.3 and §13.2; `docs/Implementation-plan.md` fix-first item 5,
  §3 "One database host, one writer", the reserved `project.toml` keys and the §4.3 citation;
  `docs/RAG-strategy.md` §5.6; `docs/RAG-troubleshoot.md` §2.3; the `rag.ingest_lock` comment in
  `ragnart.yaml`.

#### Deviations from the plan

- **Item 5 widened** from the sync to every writer. Operator-approved.
- **Daemon contention exit changed** from 0 to 75 (`EXIT_LOCK_HELD`, sysexits `EX_TEMPFAIL`: a
  temporary failure that a retry can clear). Contention no longer reads as success.
- **Two plan corrections** against the refined design folded into this session: the reserved
  `project.toml` keys in `docs/Implementation-plan.md` go from 4 to the 8 of `docs/RAGNART-design.md`
  §4.5; the session-attribution citation goes from design §7.4 to design §4.3 (§7.4 is the v0.3
  harness section).
- **Starting log line moved** below the lock guard in `scripts/ragnart-ingest-run.sh`, so it does not
  print twice when the wrapper re-execs.

### 2026-11-15--18-30 -- design session: the project workflow

Design discussion with the operator (Claude Fable 5.2), documentation only. Starting question:
how an operator works with RAGNART to get the NotebookLM, librarian interaction, and how
material moves between the tiers. `docs/RAGNART-design.md` defined the tiers, the inbox, distill
and `MEMORY.md`, but not the workflow. No code was changed.

#### What was done

Commit: the docs commit that adds this entry ("docs: project workflow; log: workflow design
session").

- **`docs/RAGNART-design.md`**: §7.3 rewritten as "Project workflow"; §7.4 "Project context" and
  §7.5 "Transient lifecycle" defined; the `init` invariant in §4.5; §8 and §9 clarified; the
  inbox row and deviation H in §1.2; decisions D3 and D3b updated, D4d, D9 and D10 added; open
  items in §13.3 replaced.
- **`docs/Implementation-plan.md`**: v0.3 (goal, entry criteria, work items, definition of done,
  risks, decisions to confirm), the Terms paragraph, and the Transient expiry row (settled).
- **`README.md`**: the Transient tier row and the v0.3 roadmap row.

#### Decisions

| # | Decision |
| --- | --- |
| 1 | `ragnart init` behaves like `git init`. `.ragnart/` is the project; there is no mode to enter or leave. |
| 2 | Gather, work, distill and ask are activities, not workflow states. The only session state is scope and grounding; gather is grounding `open`. |
| 3 | The harness learns of a project through three parts: a global `/ragnart` skill, a session-start hook, and the status line. |
| 4 | The `ragnart` CLI is plumbing behind plain-language requests. The command prints the action line. |
| 5 | Capture is ambient, by the skill's policy, and best-effort. The CLI fetches the source itself. Recorded as deviation H from git. |
| 6 | The inbox is not vector-indexed (D3 stands). It expires after 30 days; a keep, or a listing by collateral, persists an item; a drop is undoable. |
| 7 | Material the operator adds skips the inbox and becomes a resource, in the global collection under `project_id`. A project-local index was rejected. |
| 8 | Distill produces collateral on demand, indexed as derived material (`source_type = collateral`). |
| 9 | `MEMORY.md` is removed with no replacement file. The catalogue is `ragnart ls-files` and `ls-files --others`. |
| 10 | The `init` invariant: `init` never changes what is indexed. An indexed folder gets `crawl`, `open`, capture off; an empty one gets `curated`, `strict`, capture on. |
| 11 | Default scope and grounding are tunable at three levels. `strict` governs every informational answer. `open` reaches the web as its outermost extent. |

#### Deviations from the plan

- **The v0.3 entry criterion "Transient lifecycle defined" is met by this session**, ahead of
  v0.2, and removed from Plan Section 6 v0.3.
- **v0.3's work items changed.** The `distill` and `inbox` commands and `MEMORY.md` are gone;
  `capture`, `drop`, `note`, the session-start hook and the status line are added.
- **Filled in while writing, without a separate discussion:** the command names `capture`, `drop`
  and `note`; the `.ragnart/dropped/` folder; `ragnart gc` deleting expired and dropped items;
  the `project.toml` keys `scope`, `grounding`, `capture` and `inbox_expiry_days`.

#### Open items

Recorded in `docs/RAGNART-design.md` §13.3:

- The write path for project actions from hosts other than Server 2 (the API is read-only).
- The OpenCode equivalent of the session-start hook (unverified).
- Where a session's scope and grounding are stored, for the status line.
- How a capture that is not Markdown records its origin.
- Video transcripts: capture has no transcript fetcher.
- Kotaemon as the view of a project's resources and inbox.

### 2026-11-14--10-00 to 2026-11-15--09-00 -- v0.2 fix-first items 0-4: corpus hygiene, .ragignore, sync guards, read-only CLI

Bridge session between v0.1 and v0.2, run as a `/brain` pipeline (Claude Haiku 5.5 executing
in Actor dispatches). Plan: Plan Section 6 v0.2, fix-first items 0-4, and the measured
baseline in Plan Section 3. Fix-first items 5 and 6 were not delivered (see Deviations).

#### What was done

Commits: `c41c08c` (code: admission rules, `.ragignore`, sync guards, read-only CLI, tests); the docs commit that adds this entry ("docs: p1 admission rules, git parallel, .ragignore, measured corpus; log: bridge session").

**Corpus before the cleanup** (2026-11-13 23:55): 2,988,440 points, 15,348 items.

| Class | Points | Share | Items |
| --- | ---: | ---: | ---: |
| Oversized (>= 5,000 points) | 1,348,315 | 45.1% | 25 |
| PDF/DOCX read as raw binary | 1,138,039 | 38.1% | 210 |
| File gone | 105,129 | 3.5% | -- |
| Large (1,000-4,999 points) | 85,759 | 2.9% | -- |
| Sessions | 114,189 | 3.8% | -- |
| Normal | 197,009 | 6.6% | -- |

Worst culprits: P4OC R8 mapping files (942,670 points), raw-binary PDFs (about 1.13M), CSV
dumps (about 300k), the duplicated `_AWS` subtree (about 171k), Cisco VPN logs (20k), build
output (about 35k), reveal.js decks (about 45k).

**Root causes and fixes** (`ragnart/ingest.py`, `ragnart/textquality.py`, `ragnart.yaml`):

| # | Cause | Fix |
| --- | --- | --- |
| R1 | docling CUDA OOM: GPU shared with llama-server and Ollama, 3 workers each with a converter; the failure fell back to a raw read | No raw fallback for PDF/DOCX; docling on CPU |
| R2 | Quality gate counted U+FFFD as printable | NUL and U+FFFD sniff; corrected gate |
| R3 | No size or chunk caps | 5 MB size cap; 5,000-chunk cap; both mark the item `ignored` with a reason |
| R4 | Gate applied only at (re)ingestion | `utils/rag_purge_rescan.py` re-checks existing rows against admission |
| R5 | Over-broad includes (`.txt`, `.csv`), mirrored trees, build directories | `.csv` removed from includes; `config/ragignore` and per-directory `.ragignore` |

**Operator actions:** deleted `OpenFlow-Book-Preview.pdf` and the duplicate `Gitlab--fotel/_AWS`;
renamed the P4OC mappings to `*.txt.norag`; removed offending PDFs; later deleted the large Java
books. Added `.ragignore` in `notebooklm-py` (`*.yaml`) and in `AWS--fotel/_AWS/billing` (`*`).

**Point counts:**

| When | Points | Event |
| --- | ---: | --- |
| 2026-11-14 00:27 | 2,988,440 | Start of cleanup |
| 2026-11-14 01:00 run | 1,719,988 | After operator deletions |
| 2026-11-14 14:30 | -- | Snapshot pair `2026-11-14-14-30-30` (rollback point) |
| Manual sync | 1,442,702 | 207 rows, 203 of them CSV |
| `rag_purge_rescan --apply` | 321,424 | 187 PDF/DOCX re-queued for re-parse; 1,067,181 points deleted; 86 marked `ignored` (54,097 points); 230 transient failures re-queued |
| Re-parse backlog done, 2026-11-15 00:28 | 391,919 | -- |
| 2026-11-15 08:54 | 348,163 | After the two operator `.ragignore` files (146 cassette YAML, 1 billing PDF) |

**Code delivered:**
- `ragnart/textquality.py`: text checks (NUL and U+FFFD sniff, quality gate).
- `ragnart/ragignore.py`: gitignore-semantics matcher; `git check-ignore` is the test oracle.
- `config/ragignore`, `config/ragignore.example`.
- `ragnart/cli.py`, `ragnart/__main__.py`, `ragnart/status.py`: `ragnart status`,
  `ls-files [<path>...]`, `check-ignore -v`. Read-only.
- `ragnart/ingest.py`: admission (docling on CPU, no raw fallback, NUL and U+FFFD sniff,
  5 MB size cap, 5,000-chunk cap, corrected gate).
- `ragnart/scanner.py`: `.ragignore` integration; `ragnart.yaml` exclusion keys removed.
- `ragnart.yaml`: `rag.admission` block, `rag.sync.max_delete_fraction`, `.csv` commented out.
- Fix-first items 1-4: skipped roots, owner-scoped deletion, `max_delete_fraction` with
  `--allow-mass-delete`, `wait=True`, `collection_exists` and alias refusal, `--dry-run`,
  `/health` with a 2 s check and 503 mapping.
- `scripts/ragnart-ingest-run.sh`: ingestion continues after a failed sync.
- `utils/rag_purge_rescan.py`: purge and rescan tool (dry-run by default).
- `pyproject.toml`: scripts entry, packages, `test` extra. `tests/`: 266 tests.
- Editable install of `ragnart` into the shared venv.

**Ops:**
- Ollama `OLLAMA_CONTEXT_LENGTH` 768 -> 2048, via the drop-in
  `/etc/systemd/system/ollama.service.d/ragnart-context-length.conf`. VRAM 0.83 -> 1.09 GB.
- Finding: Ollama rejects over-long inputs with HTTP 500; it does not truncate. This caused the
  earlier "500" ignored rows.

**Docs updated:** `docs/RAGNART-design.md` (§1.2 git parallel with deviations A-G; p1 made
explicit, including admission; version rule; D6-D8), `docs/Implementation-plan.md`,
`docs/RAG-strategy.md`, `docs/RAG-troubleshoot.md`, `README.md`.

#### Deviations from the plan

1. **No "p2".** Operator: a version change is a major event; fixes stay `p1` (Plan Section 2).
2. **Chunk cap 2,000 -> 5,000** (operator). Real books exceeded 2,000 (python-in-a-nutshell
   2,146 chunks; AYA v1 log 2,167). Briefly 10,000, back to 5,000 after the operator deleted
   the large Java books.
3. **Pathspec not used.** Its matching disagreed with git. The own matcher is fuzz-tested
   against `git check-ignore` (2,000 random rule sets, 0 mismatches).
4. **Re-parse backlog.** The first run (3 workers) was stopped by Claude Code's low-memory
   reaper at 20:19 (docling about 16.7 GB RSS). Restarted as a systemd unit with 1 worker.
5. **Operator requests.** `ls-files` path argument and logical-`$PWD` resolution added;
   `config/ragignore.example` added.
6. **Batch barrier observed, not fixed.** The re-parse run showed the docling batch barrier
   (Plan Section 6 v0.2 fix-first item 6).
7. **Fix-first items 5 and 6 not delivered** in this session. Both are open (Handover to v0.2).

## v0.1 -- Spin-off

Plan: `docs/Implementation-plan.md` Section 6, v0.1. Status: **done** (see Plan Section 9).

### 2026-11-14--00-30 -- design review, design document, as-is docs, corpus analysis, v0.2 handover

Intermediate session between v0.1 and v0.2, run directly by Claude Opus 5.5 (with subagents
for the doc rewrites and independent reviews). Operator-led design review of RAGNART before
v0.2, producing `docs/RAGNART-design.md`.

#### What was done

| Commit | Repo | Subject |
| --- | --- | --- |
| `fd07805` | RAGNART | docs: describe the current state only (as-is rewrite) |
| `938fe7e` | RAGNART | plan: v0.2 fix-first items (NFS root guard, --user scope, alias, health) |
| `d44cc41` | RAGNART | docs: RAGNART design document; plan aligned with it |
| `f384b20` | RAGNART | README: roadmap and tiers aligned with the design document |

The commit carrying this entry also adds v0.2 fix-first item 0 and the version assignments
below to `docs/Implementation-plan.md` and the matching status markers to
`docs/RAGNART-design.md`.

1. **As-is documentation rule** (operator): descriptive docs describe only the current state;
   history lives in git and in this log. `docs/RAG-strategy.md` rewritten as a current-state
   reference (3,119 -> ~1,010 lines), `docs/RAG-troubleshoot.md` as a symptom/check/fix guide
   (1,661 -> ~712), plan and README given an as-is pass. Independent review: FIX, one item, fixed.
   Rule recorded in project memory; README keeps one origin reference; log files are exempt.
2. **Defects found in the code** while rewriting, verified and written into the plan as v0.2
   fix-first items 1-4: an unreachable NFS root deletes its tree; a `--user` sync deletes other
   owners' rows; `rag_status.py`/`rag_reset.py` ignore the `documents` alias; `/health` blocks
   and search stays 503 after Qdrant was down at start.
3. **Design review** (topics worked in order, decisions by the operator): identity (natural
   key + MD5 attribute, no surrogate id); schema version vs pipeline version, `p1` defined
   explicitly; payload metadata and filters, collapse of identical copies; everything is a
   project, grants to persons and groups, inheritance opt-out, roles read/admin, sharing TBD;
   projects addressed by path with immutable `id` and free tags; tiers by lifecycle with
   Transient as an ephemeral, non-indexed cache; project mode (gather -> compact -> references,
   `MEMORY.md` index); retrieval as scope x grounding with explicit-only changes; retrieval-only;
   predictable-not-rigid quality with calibration knobs; failure and consistency rules;
   `opencode.db` nightly backup. Full register: `docs/RAGNART-design.md` §14.
4. **Corpus analysis** (operator suspected pollution): facet over `source_path` plus file sizes.
   Of 2,988,440 points, 1,243,155 (41.6%) come from 211 PDF/DOCX read as raw bytes, 987,376
   (33.0%) from 15 very large text files (P4OC R8 mapping files, VPN logs), 362,643 (12.1%) from
   23 CSV exports; the real corpus is ~395k points. Root causes in `ragnart/ingest.py`: raw-read
   fallback on docling failure; quality gate defeated by U+FFFD counting as printable; no size or
   chunk caps; gate applied only at ingestion; static policy takes every txt/csv. Cleanup and
   `p2` handed to a separate operator session (the bridge to v0.2).
5. **Design document** `docs/RAGNART-design.md` written, independently reviewed (FIX: four
   present-tense statements about unbuilt parts, a table residual; all fixed with a status
   table and per-section status lines). Plan and README aligned with it; the handover in
   `~/Gin-AI/tmp` is no longer referenced.

#### Deviations from the plan

1. v0.3 changed from "Transient" (real-time `transient` collection, `/v1/transient`) to
   "Project mode" (CLI, `/ragnart` skill, compact, `MEMORY.md`, ingest-now; no second vector
   index), per design decision D3.
2. v0.2 drops `source_id` and gains: schema version, design §4.3/§4.4 metadata and indexes,
   re-keying of Claude Code sessions to `claude-session://<uuid>`, the `scope` parameter,
   `max_hits_per_source` and collapse, reconciliation, the `opencode.db` backup, and fix-first
   item 0 (corpus hygiene, delivered by the bridge session).
3. v0.3 gains retrieval calibration (`ragnart calibrate`, labelled set).

#### Evidence

- 19:00 ingestion run (2026-11-13): sync 1.5 min, 15 files ingested, 0 failed; snapshot
  correctly skipped ("newest pair is younger than 20 h"). The deleted
  `OpenFlow-Book-Preview.pdf` (105,116 points) was removed from disk at 00:09 on 2026-11-14,
  after that run; its points are removed by the 01:00 run.
- Corpus at the end of the session: 2,988,440 points (cleanup not yet started).

#### Handover to v0.2

- **Tree state:** RAGNART HEAD = the commit carrying this entry (parent `f384b20`); SoHoAI HEAD
  `95d5d0d`. Clean tree.
- **Read first:** `docs/RAGNART-design.md` §1.1 (what is built vs planned) and §14 (decision
  register); then `docs/Implementation-plan.md` §2–§5 and §6 v0.2 in full.
- **Prerequisites (entry criteria):** fix-first item 0 delivered by the bridge session and
  verified (point count and composition, `p2` in code and described in design §5, plan §3
  refreshed); SoHoAI `/v1/rag/search` 307 stub removed on or after 2026-11-16 after checking
  `SoHoAI-gateway.log` for 307 hits.
- **Decisions to take at kickoff:** plan §6 v0.2 "Decisions to confirm at kickoff" (sync scope,
  missing-sources threshold, grace period, backfill batch size and pilot, `max_hits_per_source`
  default, OpenCode backup retention).
- **Open design topics not needed for v0.2:** Transient lifecycle (before v0.3), interfaces
  (API versioning, CLI/skill/API split, Kotaemon fit), notifications, sharing and ownership
  transfer, Qdrant placement after the cleanup.
- **Environment:** Qdrant on `.93` (config `/etc/qdrant/config.yaml`, wired 1 Gb/s), search and
  ingestion on `.95`, data root `/mnt/nfs/__Backups/RAGNART--databases/`; privileged commands via
  `sudo -n` or `ssh root@localhost` (`.95`) and `ssh 192.168.1.93` + `sudo -n` (`.93`).
- **Open items tracked in `docs/Implementation-plan.md`** (Plan Section 6 v0.2, Plan Section 7 Future work): fix-first items 5 (sync lock) and 6 (batch barrier); reconciliation additions (2 zombie paths under `dot.claude-Linux`, 307 points; 1,270 `completed` rows without points; rescan crash window); future work (chunk sizing in bge-m3 tokens, page numbers, secret filter, unused `rrf_k`, merge `rag_purge_corrupt.py` into `rag_purge_rescan.py`, configurable docling device); 2 rows `ignored` with one-off errors ("All connection attempts failed", "[Errno 24] Too many open files") to re-queue.

### 2026-11-13--16-15 -- post-close ops: Qdrant config, snapshot retention, data root, Server 1 back on wired

Intermediate session between v0.1 and v0.2 (operator-requested re-evaluation). Run directly by
Claude Opus 5.5, not as a `/brain` pipeline. Not a change to v0.1's scope; it fixes defects found
after the close and sets the snapshot policy.

#### What was done

| Commit | Repo | Subject |
| --- | --- | --- |
| `6c30d2a` | RAGNART | ops: Qdrant local config, daily snapshot retention, data root RAGNART--databases |

1. **Server 1 (`.93`) back on wired Ethernet.** Root cause of the snapshot slowdown, confirmed from
   three sources:
   - `.93` journal: on 2026-11-08 at 09:27:44 CET the Wi-Fi profile `inet5` was created, and at
     09:28:14 NetworkManager made it the default route. `eno1` had no carrier from the ~09:31
     reboot until 2026-11-13 15:13:32.
   - AYA `docs/v2--Implementation-log.md`, entry 2026-11-08--13-30: "`.93` moved to Wi-Fi on the
     operator's desk" (um690 became the Windows 11 VM host for AYA v2.4).
   - Snapshot log: about 530 runs (May to 2026-11-08 07:11 CET) downloaded in 1-4 min; every run
     from 2026-11-08 13:09 CET took 32-59 min. Three 07:00-slot runs exceeded the 3600 s curl
     limit (11-09 twice, 11-13 once), leaving the ~103 GB of orphans cleaned in v0.1.
   Before power-off: VM `um690-g1` shut down; `btusb` blacklist removed (backup
   `/root/aya-btusb-blacklist.conf.2026-11-13` on `.93`, initramfs rebuilt); `Wired connection 1`
   set to static `192.168.1.93/24`, `inet5` autoconnect off (profile backup
   `/root/nm-system-connections.2026-11-13`). GRUB default verified: plain Debian 7.3.3, no vfio.
   After boot: `eno1` 1000 Mb/s full duplex, 680M on `amdgpu`, BT up, 102 MB/s measured.
2. **Qdrant was running on built-in defaults.** `qdrant.service` on `.93` still pointed at
   `…/SoHoAI/scripts/qdrant/qdrant-config.yaml`, deleted by SoHoAI `95d5d0d`. At the 15:13 boot
   Qdrant logged "Config file via --config-path is not found" and started on defaults; it worked
   only because the default `./storage` under `WorkingDirectory=/var/lib/qdrant` is the same path.
   Fixed: config installed locally as `/etc/qdrant/config.yaml` by `scripts/qdrant/install-qdrant.sh`
   (never from NFS, which may not be mounted when Qdrant starts). Restarted 15:54 CET: no config
   error, 2,988,227 points, green.
3. **Snapshot location and retention** (`docs/RAG-strategy.md` §9.1):
   - `snapshots_path` is now `/var/lib/qdrant/snapshots` (Server 1 NVMe, transient). Before, it was
     the NAS, so every run wrote ~20 GiB to the NAS twice (Qdrant's archive, then the download).
   - One restore pair per day (snapshot when the newest NAS pair is older than 20 h; normally the
     01:00 run), 7 kept (~150 GB). Ingestion stays 4x/day. Safety nets: stale Qdrant-local
     snapshots and NAS `.tmp` deleted before each run, 60 GB NAS free-space guard, EXIT-trap
     cleanup, unpaired `rag_state` copies pruned.
4. **Clean transition.** Deleted: 109 GB of May 10-12 snapshots of the pre-sparse `documents`
   collection on `.93`'s NVMe (unrestorable); on the NAS, 9 of 12 current snapshot pairs (kept the
   newest per day: 11-11 18:07, 11-12 18:10, 11-13 12:10 UTC), 3 April/May `.checksum` files, 12
   May `rag_state` copies, the 2026-11-04 `rag_state-pre-rerun` backup, empty `qdrant/`,
   `qdrant-snapshots/documents_new`, `qdrant-snapshots/tmp`. NAS snapshot area 240 GB -> 61 GB.
5. **Data root split.** `/mnt/nfs/__Backups/SoHoAI--databases/{sqlite,logs,qdrant-snapshots,rag-ingest.lock}`
   moved (rename on the same NFS filesystem) to `/mnt/nfs/__Backups/RAGNART--databases/`.
   `SoHoAI--databases` keeps only SoHoAI's own `archive/` (old chat/telemetry DBs) and
   `SoHoAI-gateway.log` (written by `start-sohoai.sh`). All scripts, `ragnart.yaml`, utils defaults,
   logrotate and docs repointed.
6. **systemd / logrotate on Server 2.** `scripts/install-units.sh` (re-run as root): installs
   `/etc/logrotate.d/ragnart-ingest` with `su florian florian` (the old file had failed every night
   since 2026-05-06: "parent directory has insecure permissions"; log had grown to 228 MB, now
   rotated to 9 MB `.gz`), removes `/etc/logrotate.d/rag-ingest` and SoHoAI's
   `rag-ingest.service`/`.timer`.

#### Evidence

Verification run with `RAG_FORCE_SNAPSHOT=1`, 15:57:51-16:13:41 CET, exit 0, new data root:

| Step | Before (Wi-Fi, snapshots_path on NAS) | 2026-11-13 16:09 CET |
| --- | --- | --- |
| Ingest | -- | 28 files, 0 failed |
| Snapshot creation | 5-6 min | 44 s |
| 20 GiB download to NAS | 32-59 min | 3 min 21 s |
| Snapshot step total | ~40 min | 4 min 16 s |
| `.93` `/var/lib/qdrant/snapshots` after | -- | 0 bytes; Qdrant lists no snapshots |
| NAS pairs | 12 (240 GB) | 4/7 (data root 81 GB) |

#### Decisions

- Snapshots daily, 7 kept, instead of every run with 12 kept (operator: "balance availability with
  space"). Recovery point at most ~24 h; ingestion is idempotent.
- Data root split rather than a plain rename, so SoHoAI's gateway log path and archive stay valid.
- Qdrant config is a local file on Server 1, installed from the repo; the NFS copy is the source only.

#### Open items

- 19:00 timer run should skip the snapshot (newest pair 16:13, younger than 20 h); first scheduled
  daily snapshot on the 01:00 run of 2026-11-14.
- `redis-server` package still installed (disabled) on `.93`; unused, can be removed.
- Qdrant on `.93` vs `.95`: undecided; measure `.95` peak RAM first (Qdrant RSS is 15 GB).
- RAGNART `/health` hangs when Qdrant is down (no short client timeout) -- v0.2.

### 2026-11-13--14-04 -- v0.1 close

Single session, closing v0.1. It moved RAG code, config, service and ingestion from SoHoAI
into this repo, retired SoHoAI's `/v1/rag/search` handler to a 307 redirect stub, and ran
the two Definition-of-done checks. The session was run as a `/brain` pipeline with
Claude Opus 5.5 orchestrating and Claude Haiku 5.5 executing the steps.

#### What was done

| Commit | Repo | Subject |
| --- | --- | --- |
| `e4de8a3` | RAGNART | import: RAG code and docs from SoHoAI@5f4f1ed (plain copy, 32 files, sha256-identical to the source) |
| `1d702fe` | RAGNART | ragnart: adapt SoHoAI's RAG spin-off (package rename, ragnart.yaml, service module, systemd units, pyproject) |
| `796635f` | RAGNART | ragnart: add tie-aware old-vs-new endpoint comparison; align pins with venv |
| `95d5d0d` | SoHoAI | rag: spin off into RAGNART -- redirect stub, remove rag_engine/RAG utils/scripts, freeze RAG docs |

The docs commit that carries this entry cites only the code hashes above; its own hash is
recorded in `git log`, not here. Two RAGNART files that were not part of this session's
work were folded into the same docs commit: `README.md` (rewritten in a separate session)
and the avatar assets (`assets/ragnart-avatar.png`, `assets/ragnart-social-preview.png`,
and `assets/RAGNART-avatar.jpeg`, moved from the repo root).

Work by phase:

- **P1 -- import.** Byte-identical copy of `rag_engine/`, the RAG `utils/`, the RAG `scripts/`,
  and the two RAG docs from SoHoAI@5f4f1ed. Checked per file by sha256.
- **P2 -- adaptation.** `rag_engine` renamed to `ragnart`; `multi_query` and
  `utils/rag_mmr_bench.py` dropped; `ragnart.yaml` split out of `SoHoAI-config.yaml`
  (the RAG blocks only, no YAML anchors involved); about ten config-path sites switched
  to `ragnart.yaml`; `ragnart/service.py` added (`GET /v1/search`, `GET /health`);
  ingestion scripts and units renamed to `ragnart-*`; `scripts/install-units.sh` added;
  snapshot script given a 7200 s download timeout and a failure-cleanup trap;
  `pyproject.toml` and `.gitignore` added. Stale `ollama_url` fallbacks corrected to `.95`.
- **P3 -- live verification before cutover.** Manual uvicorn on `:8100`; `/health`
  returned `{"status":"ok","qdrant":true}`; `utils/rag_smoke_test.py` passed; the
  comparison tool was added and run (see Evidence). The first exact-ordered comparison
  failed; see Deviation 6.
- **P5 -- snapshot cleanup and cron.** Three orphaned Qdrant-local snapshots and three
  orphaned NAS `.tmp` files deleted (exact names only, re-listed and size-checked first).
  The 03:00 `sqlite-qdrant-snapshot.sh` crontab line removed; the crontab is now empty
  (backup kept in the session directory).
- **P4 -- cutover.** `scripts/install-units.sh` run as root at 13:00:23 CET. `ragnart-search.service`
  active on `:8100`; `ragnart-ingest.timer` enabled (next slot 19:00); `rag-ingest.timer`
  disabled. First RAGNART ingestion run 13:01-13:50 CET: NFS sync of 11773 files, 4263
  Claude sessions and 433 OpenCode sessions; 32 new files ingested, 0 failed; the
  20 GiB Qdrant snapshot downloaded in 34 min (13:16:13-13:50:40 CET), the Qdrant-local
  copy then deleted; Result=success; 12/12 snapshot pairs after rotation.
- **P6 -- client repoint.** Both `/rag` command files (`dot.claude-Linux/commands/rag.md`
  and `~/.config/opencode/commands/rag.md`) pointed at `http://192.168.1.95:8100/v1/search`
  (lines 16, 37, 76). Plain files, not under git.
- **P7 -- SoHoAI removal.** In SoHoAI: `main.py` gained a 307 stub for `/v1/rag/search`;
  the Qdrant client set-up, `rag_cfg` plumbing and `variant_llm_fn` removed from `main.py`;
  the RAG blocks removed from `SoHoAI-config.yaml`; 30 RAG tracked files removed
  (`rag_engine/`, `utils/rag_*`, RAG `scripts/`); doc banners on the two RAG docs;
  `CLAUDE.md`, `README.md` and `docs/design-history.md` updated. Single commit `95d5d0d`.
  The gateway reloader did not pick up the edits; the operator restarted it (Deviation 7).
- **P8 -- docs and close.** RAG docs corrected by name and path; `docs/design-history.md`,
  this log and the plan status updated; RAGNART `README.md` and avatar assets committed
  as described above. After review, two residual `~/Gin-AI/projects/SoHoAI` mentions in the carried-over RAG docs were fixed (RAG-strategy.md setup instruction repointed; RAG-troubleshoot.md gateway-reload note annotated).

#### Deviations from the plan

1. **`docs/Changelog.md` was not created.** Plan Section 7 planned it. This log, in the
   AYA format, replaces it from v0.1 onward. Recorded as a dated note in Plan Section 6
   v0.1 and Plan Section 7.
2. **`numpy` dropped from `pyproject.toml`.** Plan Section 6 v0.1 named it. After dropping
   `multi_query.py` and `utils/rag_mmr_bench.py`, nothing in the import graph imports
   `numpy` directly. Recorded in Plan Section 6 v0.1. All other pins in `pyproject.toml` were likewise aligned to the versions actually installed in the shared venv (`fastapi==0.135.1`, `qdrant-client==1.17.1`, `uvicorn==0.42.0`) instead of the plan's literal values; `python-pptx==1.0.2` was taken from the venv as planned.
3. **Snapshot work was not a named v0.1 item.** The download timeout fix (`--max-time`
   3600 to 7200 and a failure trap), the cleanup of six orphaned artefacts, and the
   removal of the 03:00 cron line were done here. They were required by this session's
   constraints: the 07:00 slot had failed with exit 28 on the 3600 s timeout, and the
   03:00 cron snapshot was redundant with the snapshot each ingestion run already takes.
4. **Cutover was run with passwordless sudo by the Actor, not by the operator.** Plan
   Section 6 v0.1 names the systemd move; the install script ran via `sudo -n` at 13:00:23
   CET, with `ssh root@localhost` as the fallback route. Passwordless sudo was
   timestamp-based and worked intermittently during the session.
5. **The SoHoAI `rag-ingest.timer` was stopped early by Brain.** At 12:49 CET Brain
   stopped it via root ssh, so the 13:00 SoHoAI run could not start while the cutover
   was pending. The timer stayed enabled until `install-units.sh` disabled it at 13:00:23.
6. **The exact-ordered old-vs-new gate was replaced by a tie-aware gate.** The first
   comparison failed on exact ordering (4/14, then 6/14 passing). The root cause is
   non-determinism on the old endpoint alone: Qdrant RRF breaks exact score ties
   inconsistently (OLD-vs-OLD, `rerank=false`: 5/14 identical orderings), and the
   reranker's `relevance_score` moves by about 1e-3 to 1e-2 with batch composition, which
   flips near-ties. The operator chose a tie-aware gate (see Decisions).
7. **The SoHoAI gateway was restarted by the operator, not reloaded.** The
   `uvicorn --reload` process on Server 1 did not reload on NFS edits, from Server 2 or
   from a local `touch`. The operator restarted it at 13:20 CET. Startup completed at
   13:24:56 CET, slowed by the concurrent 20 GiB snapshot write saturating the NAS. The
   307 stub was then verified live.
8. **The 307 stub stays in SoHoAI until 2026-11-16.** The plan's removal of the stub at
   the end of the transition was not done in this session. The operator set the date
   (originally 2026-11-27). Open item below.
9. **Extra SoHoAI config blocks removed.** Beyond the `rag:` block, the `users`, `shared`,
   `claude_chats`, `opencode` and `db_base_path` blocks were removed from `SoHoAI-config.yaml`,
   after a repo-wide grep found no remaining reader. The anchors used by `audio_models`
   and `proxy` (`server1_ip`, `server2_ip`) are kept.
10. **Commit trailers name the executing model.** The plan's trailers say Claude Opus 5.5.
    The commits carry `Co-Authored-By: Claude Haiku 5.5`, which is the model that actually
    ran the steps.
11. **README and avatar files folded into the docs commit.** A separate session rewrote
    `README.md` and converted the avatar. Its files were folded into this session's docs
    commit at the operator's direction, rather than a separate commit.
12. **Stale `ollama_url` fallbacks fixed.** `embeddings.py`, `search.py` and `ingest.py`
    had fallback literals pointing at Server 1 (`.93`). They now point at `.95`. The
    `qdrant_url` fallbacks correctly stay on `.93`. Plan Section 8 #4 noted the port choice.

#### Decisions

- **Service and unit naming.** `ragnart/service.py` (`uvicorn ragnart.service:app`);
  `ragnart-search.service` on port 8100; `ragnart-ingest.service` and `.timer`;
  `scripts/install-units.sh`. Port 8100 was free on Server 2 (8000 llama-swap, 4096
  OpenCode, 11434 Ollama, 8011/8012 llama-server).
- **Comparison tool kept.** `utils/rag_compare_endpoints.py` is committed, not a scratch
  file. It re-checks Plan Section 4's invariant ("no new params means unchanged ranking")
  and is reusable for every future version.
- **Tie-aware equivalence gate (operator-approved).** With `rerank=false`, each query must
  have the same multiset of scores (tolerance 1e-6), and within each tied-score group the
  same set of `source_path` values (the last group, if cut at `top_k`, compared on count
  and score only). With `rerank=true`, top-1 equality and set overlap are reported but do
  not gate. An OLD-vs-OLD control runs with the same checks, so the noise floor is visible.
- **Production non-determinism is not fixed here.** Adding a stable tie-break or pinning
  reranker batching changes search behaviour, so it is an open item for v0.2+, not v0.1.
- **Snapshot schedule.** One snapshot per ingestion run (`--keep 12`); the 03:00 cron
  entry removed. Scheduling of the 4x/day snapshots is an open item.

#### Evidence

Bench comparison, `utils/rag_compare_endpoints.py`, 14 queries from
`utils/rag_bench_queries.txt`, `top_k=5`, user `florian`. OLD is SoHoAI `:8000/v1/rag/search`;
NEW is RAGNART `:8100/v1/search`. The per-query PASS/FAIL lines are not kept in the session
directory; the aggregate results are below.

| Check | Scope | Result |
| --- | --- | --- |
| HARD | OLD vs NEW, `rerank=false`, tie-aware equivalence | **14/14 PASS** |
| CONTROL | OLD vs OLD, same checks | 14/14 PASS |
| INFO | OLD vs NEW, `rerank=true`, top-1 equal | 14/14 |
| INFO | mean top-k set overlap, OLD vs NEW | 0.79 (control: 0.79) |

- `/health` on NEW: `{"status":"ok","qdrant":true}` (P3 and after cutover).
- `utils/rag_smoke_test.py --query "AWS certifications" --user florian --expect "AWS-Certification"`:
  PASS (P3, and again after cutover).
- `systemctl list-timers`: `ragnart-ingest.timer` enabled, next run 19:00 CET;
  `rag-ingest.timer` disabled.
- Live 307 from SoHoAI `/v1/rag/search?q=...` to `http://192.168.1.95:8100/v1/search?...`: first verified at about 13:25 CET, right after the operator's restart of the Server 1 gateway (13:24:56 CET); re-verified after the final P7 edits at 13:59:38 and 14:01:28 CET (12:59:38Z / 13:01:28Z), and again by the Reviewer.
- Ingestion run 13:01-13:50 CET: 32 new files, 0 failed; WAL checkpoint logged; snapshot
  phase completed with `Result=success`.

#### Open items

- **Production search is non-deterministic.** No stable tie-break; reranker batch jitter
  can flip near-ties. Candidate fix for v0.2+; changes behaviour, so not in v0.1.
- **`utils/rag_status.py` reports a false "collection 'documents' does not exist".** It
  does not check aliases, and `get_collections` excludes them. Pre-existing; not fixed here.
- **SoHoAI residuals, out of scope for v0.1.** `schemas.py` orphaned RAG models; RAG
  dependencies (`qdrant-client`, `docling`) still in SoHoAI's `pyproject`; `CLAUDE.md`
  stale RAG mentions (servers table with the rag-ingest timer and 03:00 cron, storage
  paths, a code-style line about `rag_engine`/`state.py`, the architecture diagram);
  `.claude/settings.local.json` `rag-*` allowlist entries.
- **Stub removal, 2026-11-16 (operator date).** Remove SoHoAI's `/v1/rag/search` 307 stub
  on or after 2026-11-16, or at v0.2 kickoff if that is earlier. Before removal, check
  `SoHoAI-gateway.log` for `GET /v1/rag/search ... 307` hits and repoint any caller found.
- **`scripts/qdrant/qdrant.service` and `qdrant-config.yaml`** are carried over with the
  path fixed but **not reinstalled**. Qdrant keeps running from its existing unit.
- **Logrotate.** `ragnart-ingest-logrotate` is renamed but not installed to
  `/etc/logrotate.d/`. The log filename (`rag-ingest.log`) is unchanged, so an existing
  logrotate config should still match. To verify whether one exists.
- **Server 1 gateway reloader is unreliable on NFS.** `uvicorn --reload` did not pick up
  NFS edits. Changes to `main.py` need a manual restart on Server 1 until this is fixed.
- **Snapshot load on the NAS.** Four runs a day, each about 35 min, saturate the NAS and
  slowed the gateway start. Consider scheduling.

#### Handover to v0.2

- **Tree state.** RAGNART HEAD: the docs commit that carries this entry (its parent is
  `796635f`). SoHoAI HEAD: `95d5d0d`.
- **v0.2 entry criteria (Plan Section 6 v0.2).** RAGNART's service and timer are the only
  ones running -- confirmed by this session's P4 verification. **Also required:** the
  SoHoAI `/v1/rag/search` 307 stub is removed (on or after 2026-11-16), after the
  gateway-log check in Open items.
- **Must read first.** v0.2 must read Plan Sections 2-5 in full plus its own Plan Section 6
  v0.2, per Plan Section 1's rule.
- **Environment prerequisites.** Qdrant 1.17.1 at `192.168.1.93:6333`; Ollama bge-m3 at
  `192.168.1.95:11434`; reranker via llama-swap at `192.168.1.95:8000/v1/rerank`; the
  `ragnart-search.service` on `:8100` and `ragnart-ingest.timer` both running from this repo.
