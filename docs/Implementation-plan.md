---
title: "RAGNART — Implementation plan"
created_at: 2026-11-13--08-30
created_by: Claude Code (Claude Opus 5.5)
updated_by: Claude Code (Claude Haiku 5.5, /brain pipeline -- v0.1 close: §6 v0.1 dated note, §7 changelog note, §9 status row, v0.2 entry criterion); Claude Code (Claude Opus 5.5, 2026-11-13 -- post-v0.1 ops: Qdrant local config, daily snapshot retention, data root RAGNART--databases); Claude Code (Claude Opus 5.5, 2026-11-13 -- as-is pass: current-state only); Claude Code (Claude Opus 5.5, 2026-11-13 -- v0.2 fix-first items); Claude Code (Claude Opus 5.5, 2026-11-14 -- aligned with docs/RAGNART-design.md; v0.3 rewritten as project mode); Claude Code (Claude Opus 5.5, 2026-11-14 -- v0.2 prerequisites: corpus hygiene item 0, unscheduled design items assigned); Claude Code (Claude Haiku 5.5, 2026-11-14 -- p1 version rule, ragnart-git parallel decision, items 0-4 delivered, v0.3 CLI verbs on the git mapping); Claude Code (Claude Haiku 5.5, 2026-11-14 -- deviations A–G reference, Ollama context length 2048, v0.2 fix-first item 5 and reconciliation findings, future-work subsection); Claude Code (Claude Haiku 5.5); Claude Code (Claude Haiku 5.5, 2026-11-15 -- §3 item 1 measured baseline, fix-first list order 0-6); Claude Code (Claude Fable 5.2, 2026-11-15 -- v0.3 aligned with the project workflow of docs/RAGNART-design.md §7.3 to §7.5); Claude Code (Claude Haiku 5.5, 2026-11-15 -- v0.2 fix-first item 5 delivered for every index writer; project.toml reserved keys per design §4.5; session attribution cites design §4.3); Claude Code (Claude Haiku 5.5, v0.2 session A -- fix-first item 6 delivered; search cap and OpenCode backup delivered; scope required on /v1/search; settled kickoff decisions; subagent and session attribution rules); Claude Code (Claude Haiku 5.5, v0.2 session B -- baseline data model and kickoff decisions, work items 1-4 delivered, items 5 and 8 rewritten, migration steps 3-5 and DoD status; the session-uuid collision rule (`docs/RAGNART-design.md` §4.2, §14 D11) and the measured DoD point-count outcome; DoD bench result, backfill runtime and restore pair size; decision labels removed from the plan, `docs/RAGNART-design.md` §14 is the only register; point-count arithmetic and access/attribution rows aligned with design §4.3, §4.6, §6); Claude Code (Claude Haiku 5.5, v0.2 session C -- scope required and §4 invariants, §6 v0.2 work items and Definition-of-done results, §9 v0.2 row done; §3 item 1 consistent empty rows, §1 and §2 v0.2 session count, §6 v0.2 project_id item delivered; §6 v0.2 estimated-sessions line keeps the estimate only; the Actual sentence removed); Claude Code (Claude Fable 5.2, 2026-11-16 -- multi-source design of docs/RAGNART-design.md §2.3, §4.7, §4.8: new v0.3 Sources, later versions renumbered (project mode v0.4, Kotaemon v0.5, tenancy v0.6); §2 decisions, §4 invariants, §7 terms, §8 parameters, §9 status); Claude (Claude Fable 5.2, claude.ai design-review session with the operator, 2026-11-16 -- design D27 to D31 and the amended D8, D10, D15, D19: §2 decisions, §4 invariants, v0.3 and v0.4 work items and definitions of done, §7 terms and future work, §8 open decisions); Claude Code (Claude Opus 5.5, 2026-11-17 -- design discussion with the operator, design D32 to D37 and the amended D2, D2b, D3, D9, D10, D12, D15, D19, D21, D27, D28, D29: §2 decisions, §5 access model, v0.3 registry item, v0.4 rewritten, v0.5 uploads, §7 terms, §8 open decisions; then D38 to D41, references as resources, the crawl and project folders, no implicit commit, D42: central renamed the hub; projects addressed by unique name); Claude Code (Claude Opus 5.5, 2026-11-18 -- housekeeping: v0.4 kickoff list, §8 items 9 and 12, v0.4 estimate 2–3; v0.3 aligned with the redesign: registry shaped for references and names, metadata example, optional one-turn-one-place; v0.4: persistent `cd` into the project folder after `init`; session relocation to verify; how the agent searches; the working reference, no session state; `session:current`; open, capture, collateral, resume; `web` as a scope); Claude Code (Claude Haiku 5.5, /brain pipeline -- v0.3 session A: §3 baseline re-measured (corpus, indexed fields, restore triple, registry), §4 invariants as built, §6 v0.3 session A items delivered and the kickoff decisions, one turn one place moved to v0.4, §7 snapshots, §8 items 16, 17 and 19 settled, §9 v0.3 row); Claude Code (Claude Haiku 5.5, v0.3 session A fix-up -- migration 4 reserved in _MIGRATIONS; migrate tool decides by table presence; migration 4 wording in the schema bullet and §4.8 status); Claude Code (Claude Opus 5.5, 2026-11-18 -- operator-approved §4 bench gate for payload-wide migrations: old-code probe and post-migration stability); Claude Code (Claude Haiku 5.5, 2026-11-19 -- v0.3 session B1: §6 v0.3 split into B1 and B2, B1 delivered items and DoD; §2 version-count row; §3 items 1, 7 and 8 (item 1 re-measured over all five sources); §7 operations; §8 item 16 id rule and endpoint ids; §9 row); Claude Code (Claude Opus 5.5, v0.3 session B2: NAS ingestion on the ingestion API); Claude Code (Claude Opus 5.5, 2026-11-20 -- project support is built for the NAS ingestion only; D21 checked first); Claude Code (Claude Opus 5.5, 2026-11-20 -- RAGNART names, User-Agent, one-line hub-unreachable log); Claude (Claude Fable 5.2, claude.ai checkpoint evaluation with the operator, 2026-11-20 -- v0.4 in two parts, v0.4a the notebook loop and v0.4b the rest, with a checkpoint between them; the interactive-submission item and the `session_id` index named; §1, §2, §8 items 8, 9 and 21, §9); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-20 -- v0.4a kickoff amendments: managed files belong to `commit`; the one-minute intake timer and no priority lane; the NAS-lock retry; the migration mechanism; rename detection moved to v0.4b; pages as `WebFetch` output; `min_relevance` set by hand, the labelled set moved to v0.4b; §15.2 P1, P3, P4 in part and P5 adopted, P2 deferred; the two v0.4a sessions; §2, §6 v0.4a, §6 v0.4b, §8 item 21); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-21 -- v0.4a session 1: §9 status row in progress, 1 of 2; §6 v0.4a item 2 R15 bullet (re-attaches), item 12 the notebook reference index, the first `min_relevance` decided; reference-index labels); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-21 -- v0.4a session 2: §3 intake cadence; §6 v0.4a items 2, 3, 4 and 12 as built; the "Reduced in v0.4a" rows for commit locking and the marker removal; the risks and the definition-of-done wording a live result contradicted; §9 row done, 2 of 2); Claude Code (Claude Opus 5.5, 2026-11-21 -- /v1/projects item_count of notebooks from Qdrant: §3 baseline); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-26 -- v0.4b Hubs: v0.4 in three parts; new §6 v0.4b Hubs, sessions S1 to S6; v0.4b renamed v0.4c; §1, §2, §8, §9 updated); Claude Code (Claude Opus 5.5, 2026-11-27 -- v0.4b terminology: hub renamed registrar, hub registry renamed registry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b S1: work items, migrations and rollback as built, the definition of done and risks, identifiers and files renamed, status row; alias points at documents_new, DoD alias bullet); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b S2: source aws with roots ~/_AWS and ~/AWS-MBA in S2 item 3 and the symlink checks); Claude Code (Claude Opus 5.5, 2026-11-27 -- v0.4b S5: image description added as a must-have work item, DoD bullet and kickoff decision); Claude Code (Claude Opus 5.5, 2026-11-27 -- v0.4b S3: topics that need clarification at kickoff — registrar selection, scope incl. a source term, presentation; for /ragnart and /rag); Claude Code (Claude Haiku 5.5, 2026-11-28 -- v0.4b S3 as built (code) and rollout status; kickoff topics answered; S3 decided; accepted risk recorded; S3b addendum (doc-only); estimated sessions 7); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b S3 done: §6 S3 status, rollout item and DoD met; §9 v0.4b row 3 of 6); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 1: registry renamed store); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 2: registrar renamed registry); Claude Code (Claude Opus 5.5, 2026-11-28 -- §7 note: v0.4b sessions are logged in a separate registries log file (now absorbed here)); Claude Code (Claude Haiku 5.5, 2026-11-29 -- v0.4b S3b done: status line, bench deviation in the DoD, accepted risk closed, rollback cost, §9 row 4 of 7); Claude Code (Claude Haiku 5.5, 2026-11-29 -- N and F workstreams: v0.4b closed (S1–S3b), S4–S6 → F1–F3, v0.5/v0.6 → F4/F5, v0.4c → N; merge into main gated on registry parity (F1)); Claude Code (Claude Haiku 5.5, 2026-11-29 -- parity definition and merge gate P1–P5); Claude Code (Claude Haiku 5.5, 2026-11-29 -- v0.4b close-out: merge gate P1, P2, P3, P5 met, P4 (F1) open; §9 v0.4b row); Claude Code (Claude Haiku 5.5, 2026-11-29 -- merge into main: F1 taken out of the merge gate, gate P1–P3 and P5 met; the merge on 2026-11-29); Claude Code (Claude Haiku 5.5, 2026-11-29 -- the merge into main: the feature branch's project name removed from the docs and the log history in one pass, by operator decision); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks, 2026-11-30 -- F1 as built on f1-notebooks, the kickoff decisions recorded, §9 F1 row); Claude Code (Claude Haiku 5.5, 2026-11-30 -- F1 close-out: deployed on both registries, definition of done met, the as-built docs); Claude Code (Claude Opus 5.5, 2026-12-01 -- D65: instance values moved to the instance repository; placeholders and role-based wording); Claude Code (Claude Opus 5.5, 2026-12-03 -- §6 N: built during the N0 pilot; the N batches, reconciled with docs/Open-issues.md); Claude Code (Claude Haiku 5.5 via /brain Actor, copilot session, 2026-12-03 -- NB1: the NB1 and NB4 batch rows; §7 intake cadence every minute); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- batch NB6a (config pointer, external origins); NB5, NB6, NB7 cross-references); Claude Code (Claude Opus 5.5, 2026-12-07 -- threads NB, CF, ES: headings renamed; CF6 to CF8 external origins; NB6a is A1 only; NB1 marked done); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- NB6a row and order note: NB6a done); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6 done (b56adf7); N6 next); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6 fix: origin on a resource already present); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- N checkpoint: NB4, NB5, NB6 design done (D77 to D82); CF7, CF8 text; N7 to N9, N12, N13, N17 to N20 updated; Order); Claude Code (Claude Opus 5.5, 2026-12-07 -- item IDs renumbered into thread prefixes); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- NB-6 one turn, one place); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B6 session and notebook: NB-7, NB-8, NB-9, NB-18, NB-19 done, the NB-B6 row done, the order paragraph); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B6 fix round: NB-4 and the NB-B8 row carry the design-first question on references); Claude Code (Claude Opus 5.5, 2026-12-08 -- handover: NB-22 and batch NB-B10; NB-B5 kickoff note; Order; NFS git note); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B10 and NB-B5 with CF-7 -- NB-22, CF-7 and NB-B5 done, table and Order updated, next NB-B4; D80 deferred); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-1 first part built, NB-2 as built, NB-4 and NB-5 dropped (D83), NB-12 and the NB-B4 and NB-B8 rows, order next NB-B7 with CF-8); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B7 with CF-8 and NB-11 -- items NB-10 to NB-16 and CF-8 done, NB-B7 and NB-B9 rows, Order); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- CF-8 as-is wording: normalised text ignores capture front matter; same-URI match by normalised text); Claude Code (Claude Opus 5.5, 2026-12-08 -- CF-2 to CF-5 parked); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-09 -- CF-9); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating); Claude Code (Claude Opus 5.5, 2026-12-10 -- configurable docling device: host memory and device parity); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-10 -- D88: host memory bounded by supervised conversion children, cross-reference to design §14); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-11 -- connectors: declared connectors, submitted items at registry level, D90); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-14 -- CF-10 entry (D92, batches B to G) and Order paragraph); Claude Code (Claude Haiku 5.5, 2026-12-14 -- CF-10 built per batch with commits; Order paragraph as built); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-15 -- CF-11 entry and the §6 Order paragraph; second hot fix: capability-only entries for any connector type); Claude Code (Claude Haiku 5.5, 2026-12-15 -- CF-12, add --url (D94): CF-12 entry and the Order paragraph sentence); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-1 live fixes: §6 paragraph); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-2 live fixes: LF-7 rename and move into a child, the hand step; LF-9 link forms); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-3 live fixes: LF-8 phases A and B, the origin form and the origin verb; the LF-10 principle); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-3 fix round: phase C recorded as built, fsck check 7 count and text, D97(g) form-only clause, citation rule `— <url>`, tests for the locked notebook and the registry lock); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-4 LF-13: the lf-batch-4 paragraph in §6, D98); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-5 LF-14 and LF-15: the lf-batch-5 paragraph in §6); Claude Code (Claude Haiku 5.5, 2026-12-16 -- lf-batch-6: LF-16 (no-origin and gone-source fsck findings, path origin URIs, origin --parent and --update) and LF-6 (status-line jq filter on jq 1.6)); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-7 LF-17: the §6 lf-batch-7 paragraph); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-21: §5.3 encoding guard and data URIs); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-11: the §6 lf-11 paragraph); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-24: the §6 lf-24 paragraph); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-25: the §6 lf-25 paragraph); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-27: §6 lf-27 paragraph); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-18 -- §8 row 8 verified live; pointer to the v1 OpenCode parity docs (M)); Claude Code (Claude Haiku 5.5, 2026-12-19 -- LF-29 paragraph in §6: commit submits a .url by its rule, commit --refresh re-checks every .url); Claude Code (Claude Haiku 5.5 via /brain Actor, session 20261219T032600Z-94120, 2026-12-19 -- lf-30 paragraph in §6: cached and non-cached resources (D100), the next session's two items); Claude Code (Claude Opus 5.5, 2026-12-21 -- lf-31: a picture the vision server could not describe requeues the item once (D101)); Claude Code (Claude Opus 5.5, 2026-12-21 -- CF-2 status entries brought to the as-built state); Claude Code (Claude Haiku 5.5), 2026-12-24 -- LF-32, D102: derived composite schemes, cross-references (lf-32 paragraph; Open-issues §3 entries)
updated_at: 2026-12-24--19-24
context: >
  Versioned, staged implementation plan for RAGNART, a self-hosted RAG
  retrieval service, built out into a nested, three-tier (Archive / Runtime /
  Transient) RAG with a self-hosted notebook UI (Kotaemon). Operator
  constraints: backward compatible with the existing corpus and ingestion
  pipeline (no re-embedding migration; renames and payload-only changes are
  fine); access control open-ended for multi-tenancy, enforced through one
  logical-ACL seam rather than filesystem permissions; the work kept to five
  versions, one working session each except v0.2, which may take two. The
  design this plan implements is docs/RAGNART-design.md. The current
  baseline (§3) is checked against the repository and the live
  services of a registry; each instance's operational detail lives in its
  instance repository. This document states the plan as it currently stands.
---

# RAGNART — Implementation plan

## 1. Purpose and how to use this plan

This plan implements the design in `docs/RAGNART-design.md` in six versions,
each sized to one Claude Code `/brain` session, except v0.2, which takes five
(the bridge session, the item 5 session, and v0.2 sessions A, B and C), and
v0.3, which takes three (sessions A, B1 and B2). v0.4 is delivered in three
parts, v0.4a, v0.4b and N (the former v0.4c, §6); after v0.4b the remaining work runs in two workstreams, N and F, defined at the head of §6. The design
document says *what* RAGNART is and why; this plan says in which order it is
built and how each step is accepted. Each version section is meant to be
self-contained: a session reads this document, its own version section, and the
design sections it cites.

Rules for a version session:

1. Re-read this document in full and `docs/RAGNART-design.md` §1 (principles
   and the status table) and §14 (decision register), especially §2 (Decisions already taken),
   §3 (Current baseline), §4 (Backward-compatibility invariants)
   and §5 (Access-control model) — these apply to every version, not just
   one.
2. Read its own version section in §6 in full.
3. Do its own `/brain` planning for the detailed design. This document gives
   goals, work items and acceptance checks, not file-by-file diffs — that
   level of detail belongs to each version's own planning session.
4. At the end, update its row in §9 (Version status table) and add its
   entry to the implementation log, `docs/v0--Implementation-log.md` (see §7,
   Docs & git discipline).

This document states the current plan. When something planned here turns out
to be wrong, the affected text is rewritten in place; the reason goes in the
commit message and in the implementation log.

## 2. Decisions already taken

| Decision | Choice | Source |
| --- | --- | --- |
| Where RAG work happens | The RAGNART repo and service only; SoHoAI carries no RAG code | operator |
| Design basis | `docs/RAGNART-design.md`; its decision register (§14) is binding for every version | operator |
| Item identity | The pair (source, natural key); the key's format is its connector's; `content_hash` (MD5) as attribute; no surrogate item id | design D1, D18 (§4.2, §4.7) |
| Versions of data | Schema version (data model) and per-item pipeline version (`p1`) | design D1b (§4.1, §5) |
| Pipeline version | `p1` is the working name of the current pipeline: what the registry does to a submitted item, from parsing to embedding. Retrieval is not part of it. A version change is a major event: a change of parsing, admission or chunking that is incompatible or changes results significantly, or a different embedding model. Fixes and improvements stay `p1`. The registry stamps the version on every chunk. A change of parsing or chunking is applied per item as sources re-submit; a change of embedding model is applied to the whole collection by the registry and is never mixed | operator; design D8, D30 (§4.1) |
| ragnart ↔ git parallel | RAGNART mimics git as closely as possible for ingestion, exclusion and lifecycle: git command names where the mapping is one-to-one, RAGNART terms otherwise; deviations from git are named (A–I). Full mapping and deviations: `docs/RAGNART-design.md` §1.2 | operator; design §1.2 |
| Access model | Every item belongs to exactly one project: a ragnart project, or the reserved `global` project. Grants apply on ragnart projects; the owner rule applies to `global` items | design §4.6, §6.1, §6.5 |
| Projects | A ragnart project is a notebook: a folder created by `ragnart init <name>`, whose managed folders `inbox/`, `resources/` and `collateral/` sit beside `.ragnart/`; its material, indexed by commits, is `resources/` and `collateral/`. Every other file of the folder is not indexed: the global crawl does not enter a project folder. `.ragnart/` holds state only. Nesting has no meaning. Addressed by its `name`, unique across the store; the folder's path is metadata; `project.toml` with required `name`, immutable `id`, free tags, and no `mode` | design D2b, D27, D32, D33 (§4.5) |
| Tiers | Transient = ephemeral cache (not indexed); Archive; Runtime; one index and one pipeline per registry, two policies that do not overlap: curated in a ragnart project's managed folders, static everywhere else | design D3, D27 (§7) |
| Retrieval | Scope × grounding: scope is where evidence may come from, including `web`; grounding is whether an answer may go beyond it; not fully orthogonal. Defaults `project+strict` / `all+strict`, changes only by the operator; retrieval-only | design D4, D4b (§8) |
| Number of versions / sessions | Six versions; v0.2 takes five sessions (bridge, item 5, A, B, C), v0.3 takes three (A, B1, B2), v0.4 is in three parts (v0.4a two, v0.4b six, N open-ended), the others one each | operator |
| Version scope | v0.1 spin-off · v0.2 nested tree and data model · v0.3 sources (connectors, the registry and the ingestion side, store, ingestion API) · v0.4 project mode (CLI, skill, session-start hook, capture, collateral), in three parts: v0.4a the notebook loop, v0.4b registries, N the rest · CF-1 to CF-3 functionality · CF-4 Kotaemon · CF-5 tenancy & authentication | operator |
| Package name, dot-directory | `ragnart`, `.ragnart/` | operator |
| Service host | The registry host, beside ingestion | operator |
| Symbolic links | A filesystem construct, ingested by the filesystem connector's rules as any file is. A symbolic link never creates a reference | design D28 (§4.5, §13.4) |
| Sessions in ragnart projects | Every session is a `global` item of its owner, keyed by its id, ingested as before. A ragnart project includes it by a reference to its id: the session-start hook references a session started in a project folder, and any session can be referenced explicitly. `launch_dir` is recorded verbatim and is metadata only | design D15, D34 (§4.3, §4.5) |
| v0.2 migration mechanism | Payload-only `set_payload` backfill on the live collection; no new collection, no re-embedding | operator; §3 items 1 and 4 |
| Baseline data model | Items outside ragnart projects (today: all items) follow the single-user RAG data model and retrieval semantics, now and later; the ragnart model applies only inside a ragnart project | operator, v0.2 session B; `docs/RAGNART-design.md` §4.6 |
| `global` project_id | Every item carries `project_id`; items outside ragnart projects carry the reserved `global` (one value per registry, not per owner); a session keeps `global`; a file of the same registry enters a notebook as a copy, a file of another registry is refused (D83: the reference kind, NB-4 and NB-5, is dropped) | operator, v0.2 session B; `docs/RAGNART-design.md` §4.6 |
| Two access rules | Grants govern items inside ragnart projects (CF-5); the owner rule (owner may read; anyone may read `la-familia` items) governs `global` items, permanently | operator, v0.2 session B; `docs/RAGNART-design.md` §4.6 |
| No root or sessions projects | No root-level projects, no per-owner `sessions` project, no common-ancestor attachment; a crawl root is only a traversal starting point plus the owner mapping | operator, v0.2 session B; `docs/RAGNART-design.md` §4.6 |
| Path selection outside ragnart projects | Not scheduled: a path term in a `<selection>` names ragnart projects only, resolved through `projects.path` | operator, v0.2 session B; `docs/RAGNART-design.md` §4.6, §8.1 |
| Workflow journals | Excluded as orchestration logs, not conversation; subagent and workflow-agent transcripts are keyed `claude-session://<uuid>/agent-<id>` | operator, v0.2 session B; `docs/RAGNART-design.md` §4.2 |
| Duplicate session copies | One session uuid is one item. When several transcript files carry it, the newest copy by modification time (an exact tie goes to the greatest path) is the item's origin; the other copies are duplicate locations and are not indexed | operator, v0.2 session B; `docs/RAGNART-design.md` §4.2, §14 D11 |
| Connectors and sources | A connector is a type; a source is a configured instance of one. Key, locator and display formats are the connector's own, and a key is unique within its source only | operator; design D18 (§4.2, §4.7) |
| The registry and the ingestion side | Each ingestion side owns its bookkeeping and the lifecycle of its items. The registry parses, chunks, embeds, stores and searches; it is the only writer of the index and keeps nothing of an item beyond its chunks. An ingestion side makes five requests per item: upsert, delete, change of key, change of metadata and change of source; the last three rewrite payload fields and re-embed nothing | operator; design D19, D37 (§2.3) |
| Three databases | The Qdrant payload and the store in each registry; a state database on each ingestion host | operator; design D20 (§4.8) |
| Sharing | A ragnart project has one index registry and one path. Built (v0.4a): on a source of that registry that RAGNART can write to. Not built (v0.4b, D59): any path the client can write to, with no source requirement. Sharing is a grant on a ragnart project homed on a registry source (built, v0.4a), never a replica. A project id published by a second source is refused and reported | operator; design D21 (§4.5) |
| Write-time gates | The registry checks that a source is known, presents its secret, stays within its own items, and publishes no project id homed elsewhere. One secret per source. Removing a dead source's items is a break-glass operator tool | operator; design D22 (§10.2, §12) |
| Submission form | Bytes for a general document format, parsed by the registry; text for a connector's native format, rendered by the connector | operator; design D23 (§4.7, §5.1) |
| Scope path terms | `<source>:<path>`; the API has no default source; the client's default source is explicit, visible and changeable | operator; design D24 (§8.2, §8.8) |
| Result origin | A hit names `source_id`, key and display label, with no promise that the caller can open the item | operator; design D25 (§8.7) |
| The NAS as a source | One source; its crawl roots are traversal starting points inside it; `global` stays one value | operator; design D26 (§4.6, §4.7) |
| Sequencing of sources | The multi-source data model (v0.3) is built before project mode (v0.4), so that project mode is not built on tables and scope terms that then change | operator |
| `multi_query` / `rag_mmr_bench.py` | Not part of RAGNART | operator |
| Add and references | Files are the material: an add copies a file of the notebook's index registry into `resources/`; a file of another registry is refused; captured pages stay copies. References are dropped (D83): a session or a ragnart project is not referenced, and the `scope` key of `project.toml` holds extra scope terms | operator; design D28, D34 (§4.5, §7.3), D83 |
| Crawl, commits and markers | The global crawl does not enter a project folder. A project's index changes only by `add`, `note`, `commit` and `drop`: there is no implicit commit, and uncommitted changes are shown. No marker changes what is indexed: a marker `init` did not make is refused in a folder with indexed content. A code repository is not a ragnart project | operator; design D39, D40, D41 (§1.2, §4.5, §7.3) |
| Sessions and creation | A ragnart project is created from inside a session by the `/ragnart` skill: `ragnart init`, then the new project becomes the session's current project and the session is added to it. A session works in at most one ragnart project for its whole life; every `ragnart` command acts on the current project only | operator; design D38 (§4.5, §7.3) |
| Marker guards | A registered ragnart project whose marker is malformed keeps its last good record; one whose marker is missing is tombstoned for 24 hours before removal; within one source the registered path keeps a duplicated id | operator; design D29 (§4.5) |
| `init` | `ragnart init <name>` creates the folder `<name>`; the current directory has no meaning. It never changes what is indexed, by construction. Every new ragnart project starts `strict` with capture on. It refuses a folder that already exists, and registers the new one | operator; design D10, D32 (§4.5) |
| Exclusion and projects | No exclusion rule applies inside a ragnart project's managed folders; admission rules do | operator; design D35 (§1.2) |
| `add` and `commit` | Membership by location in `resources/` and `collateral/`. `add` copies and commits, `add --no-commit` only copies, `commit` indexes what is there; commits coalesce per ragnart project; every file gets an outcome | operator; design D36 (§7.3, §10.6) |
| Registration and moves | `init` registers the project folder; a folder moved by hand is re-registered by its first commit (no repair verb, D81); managed files are keyed relative to the project; `mv` changes the home source with no re-embedding | operator; design D37 (§4.2, §4.5) |
| Librarian guarantee | The search API returns the evidence and its verdict: hit id, rerank score, count of good hits, reranker status. The client's command prints the status line and the "no good hits" message. Staying within the evidence in free conversation is best-effort. `min_relevance` is applied by the API, with one global value | operator; design D31 (§8.1, §8.7, §9.2) |
| Scope of the design review of 2026-11-16 | It settled D27 to D31 and amended D8, D10, D15 and D19. The order and the scope of the versions in §6 are unchanged | operator |
| Scope of the design discussion of 2026-11-17 | It settled D32 to D42 and amended D2, D2b, D3, D9, D10, D12, D15, D19, D21, D27, D28 and D29. The order of the versions is unchanged; v0.4 grows by references to sessions, registration, `commit`, `mv` and `repair` | operator |
| Delivery of v0.4 | In three parts. v0.4a is the notebook loop: the migration to the notebook model, `init`, `add` and `commit` for files and pages, the `name:` scope term, the relevance verdict, `/ragnart ask` in Claude Code. v0.4b is registries (§6 v0.4b): two registries from one code base, `home` and `aws`, with the client command and notebooks across registries; it starts when v0.4a's Definition of done is met and is not gated by the checkpoint. N is the rest of project mode, open-ended; it starts after v0.4a has been used for real work, and its kickoff reviews its work items against that use. The order of the versions is unchanged | operator, checkpoint evaluation of 2026-11-20 (§6 v0.4) |
| Use by a team or an organisation | Not a goal of any planned version. `docs/RAGNART-design.md` §15 records which choices would be hard to retrofit; its provisions (§15.2) are adopted or deferred (§14 D43 to D46) | operator, checkpoint evaluation of 2026-11-20; v0.4a kickoff amendments of 2026-11-20 |

## 3. Current baseline

These facts hold for every version below. They are checked against the
repository and the live services of a registry; each instance's own values
(corpus counts, source ids, collection name, hosts, addresses, paths) are in
its instance repository.

1. **Corpus.** One collection per registry: dense vector (1024-dim, Cosine, unnamed) plus sparse
   `sparse_text` (IDF), `on_disk_payload: true`. No item is above the 5,000-chunk cap. Items are distinct
   (source, `source_path`) pairs. Claude Code sessions are the `claude_chat` file type; OpenCode sessions are
   `opencode`. The per-type and per-source composition of a registry's corpus is in its instance repository.

   Queue: the filesystem and session sources that the registry's ingestion side scans have rows in
   `rag_state.db`; endpoint items have none. Completed rows without points are consistent:
   they have `chunk_count` 0 (empty documents, no chunks), and reconciliation treats them as consistent.
   No migration step may require re-embedding or rewriting vectors.
2. **The collection name is configured, and `documents` may be an alias.** Every
   reference to "the `documents` collection" below means the configured
   collection or its alias; the underlying name matters only for snapshot restore
   (`docs/RAG-strategy.md` §4.2 and §9.3).
3. **Ten payload fields are Qdrant-indexed.** Keyword indexes on `source_id`, `source_path`, `project_id`,
   `owner`, `source_type`, `file_type`, `content_hash` and `pipeline_version`; datetime indexes on
   `modified_at` and `ingested_at`. `ensure_payload_indexes()` (`ragnart/collection.py:140`) registers them. The index
   list is `docs/RAGNART-design.md` §4.4.
4. **Point IDs are random; replace deletes by `source_path`.**
   `ragnart/ingest.py:812` uses `uuid.uuid4()`; a file replace deletes by a
   `source_id` and `source_path` filter in `ragnart/ingest.py` (`ingest_content`, which the intake worker calls). So `set_payload` filtered by
   `source_path` can add or rewrite payload fields (including the key itself)
   without touching vectors, and a later full re-ingest still replaces cleanly by
   filter.
5. **Owner comes from config, per NFS root.** The scanner assigns each
   configured root's `owner` literal (`ragnart/scanner.py:93-112`), and the registry's ingestion side sends it as the owner of each
   item, because the sources it scans have no fixed owner in the store;
   `derive_owner()` in `ragnart/schema.py:42` is not called. Search filters
   `owner IN [user, <shared owner>]` only when `user` is supplied
   (`ragnart/search.py:155-160`).
6. **Filesystem permissions cannot carry tenancy.** A filesystem source's roots
   need not carry per-person ownership: files may share one uid, roots may be
   world-writable, and an NFS mount may use `sec=sys` without squashing. Hence §5
   is a logical ACL rather than a mirror of `uid`/`gid`/`mode`; those values may be
   recorded as hints only and are never consulted by `authorize()`.
7. **Data root and snapshots.** All persistent data lives under the configured
   data root (`sqlite/rag_state.db`, `sqlite/store.db`, `logs/`,
   `qdrant-snapshots/documents/`, `rag-ingest.lock` and `rag-nas-ingest.lock`) and `spool/` (uploaded bytes from endpoint sources, held until their items are ingested; not part of the restore triple). One restore triple
   (`<collection>-*.snapshot`, plus `rag_state-*.db` and `store-*.db`) is taken per
   day at the end of an ingestion run by `scripts/sqlite-qdrant-snapshot.sh`, which holds both locks;
   7 triples are kept (`docs/RAG-strategy.md` §9.1).
8. **Services and hosts.** Qdrant at `<qdrant_url>`.
   `ragnart-search.service` (`GET /v1/search`, `GET /health`, port 8100) and
   `ragnart-ingest.timer` (01:00, 07:00, 13:00, 19:00; the registry's ingestion side, which submits to the ingestion API on loopback with one secret per source, holds the ingestion-run lock and never opens a Qdrant client) on the registry host,
   which is the only host that opens `rag_state.db`. Also on the registry host: `ragnart-ingest-api.service` (ingestion API, port 8101; it records requests and never writes Qdrant) and `ragnart-intake.timer` (registry intake worker, every minute, under the index lock, three workers; the only process that writes the index). An endpoint host runs the endpoint runner every 6 hours from a LaunchAgent (§7). The search service reads the store (read-only)
   for scope and the project listing, and `rag_state.db` (read-only) for the `global` item count; a notebook's count comes from a Qdrant facet.
   Client hosts call `<registry url>/v1/search`. The instance repository names each host and address.

## 4. Backward-compatibility invariants

These are hard rules that every version from v0.2 onward obeys.

- **No migration re-embeds.** Every schema or layout change after v0.1 is
  additive metadata, applied through `set_payload` (filtered by
  `source_path`, or later by `project_id`) —
  never a new collection, never a vector rewrite. A change of embedding model is
  not a migration of this kind: it re-embeds by definition, and its mechanism is
  open (`docs/RAGNART-design.md` §4.1, §13.3).
- **SQLite and Qdrant move together.** `ingestion_queue.file_path` is the
  SQLite primary key. A project or source move updates the SQLite row and
  the Qdrant payload in the same operation (plan-then-apply). Updating only
  one side makes the next scan see delete+new and re-embed — wasteful, not
  corrupting, but it defeats the point of move detection.
- **Schema changes are additive-only, through the ordered `_MIGRATIONS` in `ragnart/state.py`.** Each
  entry is a schema version with its SQL statements. The version is SQLite's `PRAGMA user_version`;
  version 2 is the v0.2 session B model (per-item columns including `origin_path` and `launch_dir`, and
  the `projects`, `project_tags`, `project_links`, `source_links` and `grants` tables). A migration runs
  once, in ascending order; a statement that fails with an `OperationalError` is skipped, so a run that
  crashed part-way can be repeated. Never rename or drop a column, and never change
  `ingestion_queue.file_path`'s role as primary key. Version 3 adds `ingestion_queue.source_id`. One
  exception: the ragnart project tables are in the store (`docs/RAGNART-design.md` §4.8), which
  has its own schema version. `utils/rag_store_migrate.py` removed them from `rag_state.db` after the
  store copy was verified, with a restore triple taken first. `rag_state.db` is at schema version 4
  and holds `ingestion_queue` only. Version 4: the project tables removed (by the gated tool
  `utils/rag_store_migrate.py`); migration 4 in `_MIGRATIONS` carries no statements.
- **Search outside ragnart projects keeps today's results.** `GET /v1/search`
  requires `scope`, with no server-side default: a request without it answers
  HTTP 422 (`docs/RAGNART-design.md` §8.8). The `/rag` command copies send
  `scope=all`. A query whose matches are all outside ragnart projects returns
  today's results, except that identical copies now collapse into one hit that
  lists every location (§6 v0.2). The regression
  test is the 14 queries in `utils/rag_bench_queries.txt`, run before and
  after every version's data migration, compared tie-aware, as search ordering
  is not fully deterministic (`docs/RAG-strategy.md` §6.5). A payload-wide
  migration can shift approximate dense ranks through Qdrant's re-segmentation
  of the collection, so the gate after such a migration is: (1) the unchanged
  code reproduces the new results against the migrated collection (an old-code
  probe, tie-aware, 14 of 14); (2) the results are stable after the migration
  (two post-migration captures, 14 of 14). Differences between the pre- and
  post-migration captures are then reported, not blocking.
- **Collection name/alias and `rag_state.db`'s name do not change.**
  The configured collection, its `documents` alias, and the file name `rag_state.db` stay the
  same at every version. The recovery procedures in `docs/RAG-strategy.md`
  §9 refer to both by name.
- **One writer of the index, one host per state database.** The registry is the
  only writer of the index (`docs/RAGNART-design.md` §2.3). A state database is
  opened by its own ingestion host only: `rag_state.db` is opened from the registry host
  only. On that host one writer runs at a time, enforced by the NFS
  `lockf` lock that every writer takes (`docs/RAG-strategy.md` §5.6). The search service opens
  the store read-only, for scope resolution and the project listing, and
  `rag_state.db` read-only, for the `global` item count; a notebook's count comes from a Qdrant facet.
- **Snapshot before scale.** A matching Qdrant snapshot and `rag_state.db`
  copy is taken before any step that touches payload or schema at scale
  (v0.2's backfill, in particular), in the data root of §3 item 7.
- **A source id and a pipeline version are metadata, never a re-key.** Existing
  rows and points receive `source_id`, and existing points `pipeline_version`
  (`p1`), by an additive column and a `set_payload` backfill. No key changes and
  nothing is re-embedded (`docs/RAGNART-design.md` §4.4, §14 D26, D30).

## 5. Access-control model

The model is `docs/RAGNART-design.md` §6: everything is a project; access is
granted on one project at a time to persons and groups, with no inheritance,
because nesting has no meaning; `owner` is the accountable person
(metadata and default grantee), not a filter; grants live in the
store (the state database until v0.3). Filesystem permissions carry no tenancy (§3 item 6).

**The single seam:** `resolve_scope()` in `ragnart/scope.py` is the only
function that turns a request into a Qdrant filter; `authorize(principal,
action, project_id)` is the only function that decides whether a principal may
touch a project.

**What each version adds:**

| Version | Addition |
| --- | --- |
| v0.1 | No seam. `GET /v1/search` applies the owner-only filter (§3 item 5). |
| v0.2 | Projects, `project_tags`, `grants` (shaped for persons and groups, roles `read`/`admin`) and the seam. Items outside ragnart projects (`project_id` `global`) keep the owner rule; the result equals today's owner filter. |
| v0.3 | No change to access: the owner rule and the seam are unchanged. A source's secret gates writes to the index; it is not a principal and gives no read access (`docs/RAGNART-design.md` §12). |
| v0.4 | Project-mode actions (capture, add, commit, drop, note, rm, gc) go through the CLI and the skill, and take the ingestion lock on the ingestion side while they write the state database (`docs/RAGNART-design.md` §10.3, §10.6). A reference widens scope, never access. |
| CF-4 | Kotaemon's login is mapped to a principal; still no authentication. |
| CF-5 | Authentication (per-client tokens first, OAuth with group claims optional); `authorize()` enforces grants; grant management through CLI and API. |

## 6. Versions

### Two workstreams: N and F

After v0.4b, the remaining work runs in two workstreams that are independent of each other and of the version numbers. The version numbers v0.1 to v0.4b stay as history.

-  **NB, notebook working experience (open-ended).** Sessions in a notebook, capture and the inbox, and the rest of
  project mode (the marker guards, `mv` and `init --from` are built in NB-B4). This is the former v0.4c. It runs at its
  own pace, and its work items are NB-1 to NB-21 in the N section below.
- **CF, core functionality (CF-1 to CF-5, then CF-6 on).** CF-1 notebooks across registries, CF-2 OCR and images with image description, CF-3 symlink hygiene report, CF-4 Kotaemon, CF-5 tenancy & authentication. F continues on `main` and covers both registries.

**Parity.** Parity means the `ragnart` tool works identically on both registries, `home` and `aws`: the same indexing capabilities, the same dynamics and the same tooling, from the same code base. Only configuration and instance details differ: secrets, file permissions, source configuration, paths and schedules. Parity is not functional completeness: a capability absent on both registries is not a gap (OCR, CF-2, is absent on both today). Rule: both registries run the same commit, deployed together, and every N and F item is built and verified on both.

**Merge gate.** The merge of the registries feature branch into `main` is gated on parity. The gate items are:

- **P1.** `aws` runs the same commit as `home`. Met 2026-11-29.
- **P2.** Log rotation on `aws` as on `home`. Met 2026-11-29.
- **P3.** The `/ragnart` skill installed on every client host that has a card. Met 2026-11-29.
- **P5.** The aws registry's install root is renamed from its former name to RAGNART. Met 2026-11-29.

CF-1, notebooks across registries, was first listed here as gate item P4. On 2026-11-29 the operator took it out of the gate: notebook functionality has not been exercised on either registry, so it is not a parity gap. CF-1 is an ordinary F item and continues on `main` like every other F item. Gate items P1, P2, P3 and P5 are all met, and the merge into `main` happens on 2026-11-29.

**Merge definition of done.** After the merge nothing carrying the former name remains: the aws registry's install root (P5), the feature branch (deleted locally and on the remote after `main` is pushed), the temporary working clone, project memory, and the docs. After the merge, the temporary working clone is retired: archived as a .tar.gz, then deleted. The log history is rewritten once, at the merge, to drop the name; that is an operator decision, recorded in the merge entry.

### v0.1 — Spin-off

**Status.** Done (§9). The RAG code, its operations and its docs live in the
RAGNART repo and service; SoHoAI carries no RAG code.

**What exists.**
- The `ragnart` package, `utils/` operator tools and `scripts/` (systemd
  units, ingestion wrapper, snapshot script, Qdrant installer) in this repo;
  configuration in `ragnart.yaml`; dependencies pinned in `pyproject.toml`.
- `ragnart-search.service` on Server 2, port 8100: `GET /v1/search` and
  `GET /health` (`ragnart/service.py`).
- `ragnart-ingest.timer` → `ragnart-ingest.service` on Server 2, the only
  ingestion schedule.
- Both `/rag` command copies call the RAGNART service (§3 item 8).
- `utils/rag_compare_endpoints.py`: tie-aware result comparison between two
  search endpoints (`docs/RAG-strategy.md` §6.5).
- Docs: `docs/RAG-strategy.md`, `docs/RAG-troubleshoot.md`,
  `docs/design-history.md` and the session record
  `docs/v0--Implementation-log.md`.
- SoHoAI's `GET /v1/rag/search` is a 307 redirect stub to this service; its
  removal is a v0.2 entry criterion.

### v0.2 — Nested

**Goal.** Land the project tree in `rag_state.db` and in the Qdrant payload
by payload-only backfill, with no vectors touched, and give search project
scoping.

**Entry criteria.** v0.1 done (§9). SoHoAI's `GET /v1/rag/search` 307 stub
removed, on or after 2026-11-16, after checking `SoHoAI-gateway.log` for 307
hits and repointing any caller found. Fix-first item 0 delivered (below).

**Fix first (before any schema or backfill work).** The backfill and the
move detection below rely on a clean corpus and on the sync never deleting
wrongly. Item 0 is delivered by a separate operator session that bridges
v0.1 and v0.2; the v0.2 session verifies it. Items 1–6 are fixed, tested and
run once by hand (log inspected) before the timer picks up the new sync.
None of items 1–6 changes Qdrant data or the schema.

0. **Corpus hygiene: admission rules and the purge, within `p1`.** The admission rules keep binary, oversized and over-chunked
   content out of the index (`docs/RAGNART-design.md` §5); the pollution measurements, root causes and
   the purge are recorded in `docs/v0--Implementation-log.md` (bridge session
   entry).
   Delivered by the bridge session:
   - admission rules in the current pipeline `p1`: no raw-read fallback for
     binary types, a binary check before parsing, size and chunk caps that mark
     items `ignored` with a visible reason, a corrected quality gate; the rules
     are stated in `docs/RAGNART-design.md` §5 (admission);
   - `.ragignore` exclusion rules with gitignore semantics, and the global
     `config/ragignore`; described in `docs/RAGNART-design.md` §1.2;
   - the purge tool `utils/rag_purge_rescan.py` (dry-run by default; applies
     only with `--apply`, after a snapshot pair) and the corrected test in
     `utils/rag_purge_corrupt.py`;
   - the policy decisions behind it (CSV and data files, cap values, mirrored
     trees) recorded in `docs/RAGNART-design.md`.
   Verified: point count and composition (no item above the
   caps, a sample of PDF chunks is text); §3 item 1 holds the measured figures.

1. **An unreachable NFS root deletes its whole tree from the index (critical).**
   Delivered by the bridge session.
   `ragnart/scanner.py` (`scan_nfs_roots`) skips a root that fails
   `os.path.isdir()`, so that root adds nothing to `existing_paths`;
   `StateDB.find_deleted()` (`ragnart/state.py`) treats every queue row missing
   from the scan as deleted, and `utils/rag_sync_nfs.py` then deletes the Qdrant
   points of every completed file under that root and purges the rows.
   Fix:
   - `scan_nfs_roots()` returns `scanned_roots` and `skipped_roots`.
   - If any in-scope root was skipped, `rag_sync_nfs.py` skips the whole deletion
     phase (`find_deleted`, Qdrant deletes, `purge_deleted`), logs an ERROR and
     exits non-zero; queueing new and modified files still runs.
   - A root that is a directory but empty while the queue holds completed rows
     for it counts as unmounted.
   - Missing-sources threshold: if `deleted_paths` exceeds
     `rag.sync.max_delete_fraction` of completed rows (default 0.10), the deletion
     phase is skipped with an ERROR; `--allow-mass-delete` overrides it.
   Test: a temporary root with one ingested file made inaccessible -> sync exits
   non-zero, row and points remain; deleting more than 10% of rows -> deletion
   phase aborted unless `--allow-mass-delete`.

2. **`--user florian` deletes other owners' rows.** The scanners honour
   `user_filter`, but `find_deleted()` selects all rows of `ingestion_queue`, so
   rows of any other owner (including the shared `la-familia` root) look gone on
   a run that scans only one owner. No live impact while `/mnt/nfs/La-Familia` is
   empty.
   Delivered by the bridge session (owner restriction) and by v0.2 session C
   (the scheduled sync is one call over every configured root, La-Familia
   included; there is no per-owner loop).
   Fix:
   - `find_deleted(existing_paths, owners)` restricts to `WHERE owner IN (...)`
     (the `owner` column already exists); `rag_sync_nfs.py` passes the owners
     whose sources were actually scanned.
   - The scheduled sync covers every configured root in one call (settled at
     kickoff; `scripts/ragnart-ingest-run.sh`).
   Test: a `la-familia` row whose file is on disk survives a `--user florian` sync,
   with its points.

3. **`rag_status.py` and `rag_reset.py` ignore the `documents` alias.** Both
   build their collection set from `get_collections()` (real names only:
   `documents_new`) and test it for `documents`. `rag_status.py` reports the
   collection as missing; `rag_reset.py --user X` skips the Qdrant delete but
   still resets rows to `pending`, and the full reset skips its Qdrant step.
   Delivered by the bridge session.
   Fix:
   - `collection_exists(client, name)` in `ragnart/collection.py`, true for a real
     collection or an alias (`get_aliases()`); used by both scripts.
   - `rag_reset.py` never drops a collection by alias name: the full reset either
     refuses and points to `docs/RAG-strategy.md` §9.3, or deletes points by filter.
   - `rag_reset.py --dry-run` reports what would be deleted.
   Test: `rag_status.py` shows the point count; `rag_reset.py --user florian
   --dry-run` reports the points it would delete.

4. **`/health` hangs and `/v1/search` stays 503 when Qdrant was down.**
   `ragnart/service.py` sets `app.state.qdrant_client = None` if Qdrant is
   unreachable at start-up, so every `/v1/search` answers 503 until the service
   restarts; `/health` calls `get_collections()` with the 60 s client timeout
   (`ragnart/collection.py` `get_client`).
   Delivered by the bridge session.
   Fix:
   - The client is always created at start-up; failures surface per request.
   - `/health` checks Qdrant's `/healthz` with a 2 s timeout and answers
     `{"status":"degraded","qdrant":false}` immediately when it fails.
   Test: Qdrant stopped -> `/health` answers `degraded` within 3 s; Qdrant started
   -> `/v1/search` answers 200 without restarting `ragnart-search.service`.

5. **Writers of the index can overlap.** Only the ingestion daemon took
   `rag.ingest_lock`, so a manual sync, a purge, a reset or the snapshot could
   change `rag_state.db` or Qdrant while the daemon or another run wrote
   (`docs/RAGNART-design.md` §10.3, §13.2).
   Delivered by the v0.2 item 5 session (2026-11-15).
   Fix:
   - `ragnart/lock.py` is the one lock for every writer. The sync, the daemon,
     `utils/rag_purge_rescan.py --apply`, `utils/rag_purge_corrupt.py --confirm`,
     `utils/rag_reset.py` without `--dry-run` and `scripts/sqlite-qdrant-snapshot.sh`
     take it before their first write. `scripts/ragnart-ingest-run.sh` holds it
     for the whole run (sync, daemon, WAL checkpoint, snapshot).
   - Contention fails fast: a second writer exits 75 (`EXIT_LOCK_HELD`, sysexits
     `EX_TEMPFAIL`) at once and prints the holder's pid, host, command and start
     time, read from the lock file. It never waits.
   - `rag.ingest_lock` is required in `ragnart.yaml`; there is no host-local fallback.
   Test: `tests/test_lock.py` (contention between two processes, holder line,
   no truncation by a contender, run-wide hold) and the per-writer lock tests.
   Live: with a holder running, the sync, the daemon and the snapshot each exited
   75 naming it; a timer run under the run-wide hold ended `Result=success`.

6. **The ingest daemon waits for the slowest item of each batch.**
   `utils/rag_ingest_daemon.py` `run()` fetches 10 pending rows per loop
   iteration (`_FETCH_BATCH_SIZE`, hardcoded). `--batch` is not the fetch size;
   it sets the Ollama embedding concurrency within one file. The 10 rows run
   under an `asyncio.Semaphore(--workers)` in one `asyncio.gather`, and the next
   fetch happens only when all 10 have finished. Parsing runs in a worker thread
   (`asyncio.to_thread`, with a thread-local converter from `_get_converter()` in
   `ragnart/ingest.py`). One long document (a book on CPU docling takes 6–25 min)
   leaves the other workers idle until it completes. Measured during the re-parse
   backlog on Server 2: mostly one of three workers busy.
   Delivered by v0.2 session A.
   Fix:
   - Replace the fetch-and-gather loop with a continuous pool: `--workers`
     tasks, each taking the next pending row as soon as its previous file
     finishes.
   - The fetch and the claim of the row are one step on the event loop, so two
     workers never take the same row.
   - Keep the single-writer rule (one ingestion daemon, `rag_state.db` written
     from it, `docs/RAG-strategy.md` §5.6 lock on `rag.ingest_lock`) unchanged.
   Test: with `ingest_file` mocked and `--workers 3`, one item that sleeps for
   30 s (scaled down for the test) and 20 fast items: all fast items complete
   while the slow one is still running. With 12 uniform items of 1 s, the run
   takes about 4 s, so throughput approaches N times the single-worker rate.
   Each file path is processed exactly once.

**Work items.**
- Introduce the schema version (`docs/RAGNART-design.md` §4.1) and add the
  tables (`projects`, `project_tags`, `project_links`, `source_links`,
  `grants`) and the per-item metadata of design §4.3 (`source_type`,
  `project_id`, `size_bytes`, `content_hash`, `hashed_at`, `first_seen_at`,
  `modified_at`, `pipeline_version` (the version that produced the item's
  chunks; every item is `p1`, and the column records the version for a future
  major change, §2),
  `chunk_count`, `missing_since`, origin details) to `ragnart/state.py`. Delivered by v0.2 session B.
- Add the payload fields and indexes of design §4.4 (`project_id`, `owner`,
  `source_type`, `file_type`, `content_hash` as keywords; `modified_at`,
  `ingested_at` as datetimes) — online and additive; `documents` keeps serving
  search while they build. Delivered by v0.2 session B.
- Re-key Claude Code sessions from their `.jsonl` path to
  `claude-session://<uuid>` (design §4.2), in the state database and the
  payload together; no re-embedding. Claude Code subagent transcripts are separate items keyed
  `claude-session://<session-uuid>/agent-<id>`, with the parent session's `project_id` (design §4.2).
  Delivered by v0.2 session B, including workflow-depth subagent transcripts and exclusion of
  workflow orchestration journals.
- Write a backfill script that does `set_payload` by `source_path` filter on the live
  `documents` alias — no new collection, no alias swap. Dry-run first;
  resumable (checkpoint by last `source_path` processed); batched. It must
  derive `project_id` and the new metadata the same way the extended scanner
  does. Launch directories are recorded verbatim in `launch_dir` (Claude Code
  `cwd`, OpenCode `location.directory`), never normalised; title and start time
  stay in the payload (`session_title`) and in `first_seen_at`. The backfill also
  seeds `size_bytes` and `content_hash` (MD5) by reading every NAS file and every
  Claude Code transcript once; after that a file is hashed only when its size or
  modification time changes (design §4.2). Delivered by v0.2 session B as
  `utils/rag_metadata_backfill.py`.
- Every item carries a `project_id`: the id of the closest enclosing ragnart
  project, or the reserved `global` value for an item outside any ragnart
  project (`docs/RAGNART-design.md` §4.6, §6.1). There is no root-level project
  and no per-owner `sessions` project; a crawl root is only a traversal starting
  point plus the owner mapping. Delivered by v0.2 session B (items outside ragnart
  projects carry `global`) and v0.2 session C (attachment to ragnart projects).
- Extend the scanner and `rag_sync_nfs.py` with marker discovery
  (`.ragnart/project.toml`: reserved keys `name`, `id`, `inherit_access`, `mode`,
  `scope`, `grounding`, `capture`, `inbox_expiry_days`; every other key is a tag,
  `docs/RAGNART-design.md` §4.5),
  move detection by `content_hash`, tombstones with a grace period, and
  plan-then-apply reconciliation (design §10.2, §10.3), on top of the mount
  guard and missing-sources threshold of fix-first item 1. Delivered by v0.2
  session C, including attachment of every item to its closest enclosing
  ragnart project, re-evaluated on every sync.
- Add `ragnart/scope.py` (`resolve_scope`, `authorize`, per §5), the `scope`
  parameter on `GET /v1/search` (project path, selection by paths and tags,
  `all`; resolved scope echoed in the response; design §8.8), and
  `GET /v1/projects`. `scope` is required on `GET /v1/search`, with no server-side
  default (design §8.8). The two `/rag` command copies (`~/.claude/commands/rag.md`,
  `~/.config/opencode/commands/rag.md`) are updated in the same change.
  Delivered by v0.2 session C. The `scope` terms are `all`, a ragnart project
  path, a path with a trailing `/` (that project and its subtree), and
  `tag:<key>=<value>`; the terms are repeatable and form a union.
- Record each session's launch directory verbatim in `launch_dir`, including a
  stale or deleted directory: never normalised or resolved. A session launched
  outside a ragnart project is an ordinary RAG item
  (`docs/RAGNART-design.md` §4.6). Delivered by v0.2 session C: a session
  attaches to the closest ragnart project whose path is a verbatim prefix of its
  `launch_dir` (`docs/RAGNART-design.md` §4.5). A launch directory reached
  through a symlink does not attach.
- Search: `max_hits_per_source` cap and collapse of identical copies by
  `content_hash` (design §9.1, §8.7), with the cap as a knob in `ragnart.yaml`
  and per request (echoed). Delivered by v0.2 session A (the cap) and v0.2
  session C (collapse: after rerank, before the cap and `top_k`; a collapsed hit
  lists every location; empty-file and NULL hashes never collapse).
- Reconciliation: a scheduled check of `chunk_count` against Qdrant and of
  Qdrant keys against rows; repairs under the deletion rules and fails loudly
  in the log (design §10.3). Delivered by v0.2 session C (`utils/rag_reconcile.py`,
  run at the end of every scheduled ingestion run, under the run-wide lock).
  It resolves these findings (measured results in the Definition of done):
  - **Zombie paths.** Two paths under `Gin-AI/dot.claude-Linux` (an AYA session
    `.jsonl` and `memory/aya-v06a-phased.md`, 307 points) have points but no
    queue row. Rationale: the check compares Qdrant keys with rows, so it must
    report and resolve points without a row.
  - **Completed rows without points.** 1,269 `completed` rows have zero Qdrant
    points and `chunk_count` 0; the check treats that as consistent (empty
    documents, no chunks) and leaves them alone. Rationale: a `completed` row
    with a non-zero `chunk_count` whose points are missing is the divergence
    this check exists to find.
  - **Crash in the purge.** A crash between the Qdrant delete and the row update
    in `utils/rag_purge_rescan.py` leaves a `completed` row without points.
    Rationale: the same divergence, with a known cause.
- Nightly online backup of `opencode.db` to
  `RAGNART--databases/opencode-backups/<hostname>-<ip>/`, installed by
  the units installer of the registry's private instance repository (design §10.5). Delivered by v0.2 session A.

**Data migration & rollback.**
1. Snapshot pair first: Qdrant snapshot of `documents_new` plus a
   `rag_state.db` copy in the data root of §3 item 7, taken on demand per
   `docs/RAG-strategy.md` §9.5.
2. Pause the ingestion timer (hold its NFS lock) for the backfill's
   duration — the backfill and an ingestion run must not touch the same
   rows concurrently.
3. Apply `_MIGRATIONS` (tables and columns). Delivered by v0.2 session B.
4. Create the payload indexes of `docs/RAGNART-design.md` §4.4 (eight fields).
   Delivered by v0.2 session B.
5. Run the backfill dry-run, inspect the plan, then run it for real,
   batched and resumable. Delivered by v0.2 session B
   (`utils/rag_metadata_backfill.py`).
6. Resume the ingestion timer.

Rollback after the backfill: restore the snapshot pair together, the Qdrant snapshot and the matching
`rag_state.db` copy, per `docs/RAG-strategy.md` §9.3. A SQLite-only rollback (`docs/RAG-strategy.md` §9.4)
is not sufficient: the backfill re-keyed Qdrant payloads (the `source_path` of Claude Code transcripts
moved to their `claude-session://` keys, and the collision repair deleted duplicate points), so an older
`rag_state.db` would no longer match them. The extra payload fields and indexes left in Qdrant are inert
to the old code and are left in place by design, not removed.

**Definition of done.**
- Point count in `documents`. The backfill's payload pass left it unchanged (348,715 before and after).
  Resolving the 46 duplicate-copy collisions (session-uuid rule, `docs/RAGNART-design.md` §14 D11) deleted the colliding keys' points and
  re-ingested 38 sessions once from their newest copy: 348,715 to 347,314 (net -1,401). The first sync with the new scanner then
  added new and changed transcripts: live count 347,812 on 2026-11-15 (§3 item 1). Results in
  `docs/v0--Implementation-log.md`.
- No vectors are rewritten (verified on a sample of points: vectors read
  before and after are identical). Checked by v0.2 session B's live backfill;
  results in `docs/v0--Implementation-log.md`.
- The 14 bench queries return the same results with `scope=all`. Checked by
  v0.2 session B's live backfill; results in `docs/v0--Implementation-log.md`. Measured against a
  temporary restore of the pre-migration snapshot: 12 of 14 queries had identical top-5 source sets;
  the 2 differences were identical-content copies. The pre-migration collection itself varied between
  two runs of the same query (known non-determinism, `docs/RAG-strategy.md` §6.5, which covers rank
  ties and reranker shifts, not set-level variation between runs). Verified
  (session C): against a pre-change baseline captured twice, 12 of 14 queries
  are identical with `scope=all`; the 2 differ only because identical copies
  now collapse into one hit with all locations.
- A scoped search (`scope=<ragnart project path>`) returns only that ragnart
  project's sources, and the response names the ragnart projects searched.
  Verified (session C): `scope=/mnt/nfs/Florian/Gin-AI/projects/RAGNART`
  returned only RAGNART files and sessions (10/10) and echoed the project.
- Moving a ragnart project directory changes one `projects` row and zero Qdrant
  points. Verified (session C, live, on a throwaway ragnart project that was
  renamed): one `projects` row changed (path), item `project_id` unchanged, both
  files detected as moves (`source_path` rewritten, same point ids, no
  re-embedding), total points unchanged; deleting the project removed it and
  tombstoned its 2 items.
- Fix-first item 0 verified; items 1–5 pass their tests.
- Reconciliation reports zero unexplained differences on the clean corpus.
  Verified (session C): the first run filled 433 chunk counts and deleted the 2
  orphaned sources (307 points); after that, zero differences (13,415 ok, 1,269
  ok with zero chunks, 0 anomalies, 0 orphans).
- A result list never contains more than `max_hits_per_source` passages from
  one item. Verified (session C, after collapse): a scoped search returned 3 hits
  from each of two sessions.

**Risks.** Backfill runtime measured: 14,681 rows, 13.5 GB hashed, about 20 minutes for the full pass on Server 2. Re-deriving session `cwd`/`location.directory` at
backfill time may disagree with what a later ingestion run derives if
sessions moved in the meantime. The 10% missing-threshold default may be
wrong for this corpus's real churn rate and needs a dry run before being
trusted.

**Decisions (settled at kickoff).** Scheduled sync covers all configured roots in
one run. Missing-sources threshold: 10% (`rag.sync.max_delete_fraction`). Grace
period before purging a missing source's chunks: 24 hours. Backfill: checkpoint
every 100 items, one `set_payload` per `source_path`, pilot on one subtree first.
Default `max_hits_per_source`: 3. OpenCode backup copies kept: 7.

Kickoff decisions of v0.2 session B (operator, 2026-11-15), each documented in `docs/RAGNART-design.md`:
- Baseline data model: an item outside ragnart projects follows the single-user RAG data model and retrieval semantics, now and later (`docs/RAGNART-design.md` §4.6).
- `project_id` is always present; items outside ragnart projects carry the reserved `global`, with one reserved `projects` row (`docs/RAGNART-design.md` §4.6).
- Two access rules by design: grants govern items inside ragnart projects; the owner rule governs `global` items, permanently (`docs/RAGNART-design.md` §4.6).
- No root-level projects, no per-owner `sessions` project; a crawl root is only a traversal starting point plus the owner mapping; launch directories are recorded verbatim (`docs/RAGNART-design.md` §4.6).
- An item belongs to the closest enclosing ragnart project; a ragnart project's parent is the closest enclosing ragnart project (`docs/RAGNART-design.md` §4.5).
- Path selection outside ragnart projects is not scheduled; a path term in a `<selection>` names ragnart projects only (`docs/RAGNART-design.md` §4.6).
- `origin_path` records where an item's bytes are read: the key for a NAS file, the `.jsonl` path for a Claude Code transcript, `NULL` for OpenCode (`docs/RAGNART-design.md` §4.3).
- Claude Code main transcripts are keyed `claude-session://<uuid>`, subagent and workflow-agent transcripts `claude-session://<uuid>/agent-<id>`; workflow journals are excluded (`docs/RAGNART-design.md` §4.2).
- Session-uuid rule (operator, 2026-11-15, found during the live backfill): one session uuid is one item; the newest copy by modification time wins (an exact tie goes to the greatest path); the other copies are not indexed. The backfill resolves collisions automatically (`docs/RAG-strategy.md` §5.7; `docs/RAGNART-design.md` §4.2, §14 D11).

**Estimated sessions.** 2 (the migration script and the reconciliation/
scoping work are each large enough to warrant a session).
### v0.3 — Sources

**Goal.** Make ingestion multi-point (`docs/RAGNART-design.md` §2.3, §4.7,
§4.8): name the connectors and sources that already exist, give every item and
chunk its source, separate the registry from the ingestion side behind an ingestion
API, and bring up one source on another host. Retrieval for existing callers is
unchanged.

**Entry criteria.** v0.2's Definition of done met. `ragnart-ingest.timer` is
stopped for each migration step.

**Why before project mode.** v0.4 writes project state. Built first, it would
rest on the ragnart project tables in `rag_state.db`, which this version moves
to the store, and on bare path terms, which this version qualifies
by source.

**Work items, session A: one host, no change in behaviour.**
- `source_id` on every queue row (an additive column) and on every point (a
  `set_payload` backfill, with a keyword index), for the three existing
  sources. A restore pair is taken first (§4). Delivered by v0.3 session A.
- `pipeline_version` on every point, in the same backfill and with a keyword
  index: every existing point is `p1`. Ingestion stamps it on every chunk it
  writes (design §4.1, §4.4). Delivered by v0.3 session A.
- Register the three existing sources: the NAS files (filesystem connector),
  the Claude Code sessions and the OpenCode sessions. Their ids are an operator
  decision (§8 item 16). Delivered by v0.3 session A.
- Restate the three scanners and the two session parsers as connectors behind
  the contract of design §4.7: key, locator, display, enumeration with its
  completeness signal, fetch, capabilities and duplicate rule. Delivered by v0.3 session A as the contract
  interface and the three connector instances (`ragnart/connectors.py`); the scanners and parsers do not
  call it yet.
- Not in this version: "one turn, one place" (design §4.2), indexing each turn once by its message id,
  so that a forked session's copied turns are not indexed again. It is a v0.4 work item (see v0.4),
  because it changes what forked sessions index and so the bench results.
- The store: a database of its own, holding the sources and the
  ragnart project tables, where `projects` records each ragnart project's home
  source. Which tables and columns move is a kickoff decision (§8 item 19): the
  design has no use for `source_links` or for the `parent` and `mode` columns
  of `projects`, and the published references cover sessions as well as
  ragnart projects (design §4.5). The tables are shaped for v0.4 from the
  start: a published reference records its kind (`session` or `project`) and,
  for a session, the `working` flag that marks the session's current project;
  and `projects.name` can carry a uniqueness constraint without regard to case
  (design D2b), enforced from v0.4. The sync publishes project records to it. `ragnart/scope.py` and
  `ragnart/service.py` read it. The project tables leave `rag_state.db` (the one
  exception of §4). Delivered by v0.3 session A.
- Scope grammar (design §8.8): a path term is `<source>:<path>` or
  `<source>:<path>/`; a path term without a source is HTTP 422; `tag` and
  `name` are reserved and are never source ids; the echo names each project's source. The `/rag` command copies and
  the `utils/` callers send `scope=all` and are unaffected. Any caller that
  sends a path term is updated in the same change. Delivered by v0.3 session A.
- Hits carry `source_id` (design §8.7). Delivered by v0.3 session A.
- Deleting and replacing an item's points filters on `source_id` and
  `source_path` (design §4.4, §5.4). Reconciliation and the purge tools use the same two conditions. Delivered by v0.3
  session A.
- The restore triple includes the store (design §10.4). Delivered by v0.3 session A. The recovery
  procedures of `docs/RAG-strategy.md` §9 follow; that document is the
  operator's, so the edit is proposed, not made.

**Work items, session B1: the ingestion API and one endpoint host.** Each item is delivered by
v0.3 session B1 unless it is marked otherwise.
- Ingestion API on the registry (design §12): upsert an item, as bytes with a file type or as text; delete an
  item; change an item's key (a move) and change an item's metadata (such as `owner`), both as payload
  rewrites with no content and no re-embedding (the fifth request, change of source, is added in v0.4 with
  `ragnart mv`); list the source's own items (key, content hash, chunk count, pipeline version); read the
  status of a submitted item; read the current pipeline version, the accepted file types and the admission
  limits. Publishing ragnart project records is refused for endpoint sources (409). The NAS publishes its
  records through the API (session B2). Delivered by v0.3 session B1.
- Write-time gates and one secret per source (design §14 D22): the source is known, a request touches its
  own items only, and a project id is not homed on another source. Delivered by v0.3 session B1 for endpoint
  sources. A filesystem source's keys are checked to be absolute paths and are not confined to the source's
  root, by design: the registry keeps no root for an endpoint source, and isolation between sources is by
  `source_id`, which comes from the authenticated secret (`docs/RAGNART-design.md` §14 D18, D19).
- Content in transit is held until its item is ingested, then deleted (design §2.3). Delivered by v0.3
  session B1; a failed upload keeps its spool file.
- Admission results are returned to the source, which records `ignored` and the reason (design §5.2).
  Delivered by v0.3 session B1.
- The ingestion side as an installable part without docling and without the embedder, for the endpoint
  runner, its state database and the API client. Delivered by v0.3 session B1, checked by
  `tests/test_ingestion_side_imports.py`.
- An endpoint source reconciles against the registry's listing of its items (design §2.3, §10.3). Delivered by
  v0.3 session B1.
- Reconciliation acts on the ingestion side, against the registry's listing; the purge tools are read-only reports (design §10.2,
  §10.3). Delivered by v0.3 sessions B1 and B2.
- An operator tool on the registry that removes every item of one `source_id` (design §10.2): dry-run by default,
  taking the ingestion lock in write mode, as the existing purge tools do. Delivered by v0.3 session B1
  (`utils/rag_source_remove.py`).
- One endpoint source on a second host, end to end: a filesystem source (`MBP`) and a Claude Code source
  (`claude-MBP`) of one owner. Delivered by v0.3 session B1.

**Work items, session B2: the NAS on the API, and the rest of session B.** Delivered by v0.3 session B2.
- NAS ingestion on Server 2 submits through the same API, so that there is one write path, for the three NAS-side
  sources (`nas`, `claude-linux-shared-nfs`, `opencode-k11`) as for the Mac's. The NAS side is an ingestion side
  on the registry's host: the run is poll, scan, plan, reconcile, submit (`utils/rag_sync_nfs.py`), it keeps
  `rag_state.db` as its state database (schema version 5, a `request_id` per row), takes the NAS-ingestion lock
  (`rag.nas_ingest.lock`) and not the index lock, and never opens a Qdrant client. The registry is the ingestion API
  plus the intake worker, the only writer of the index; the worker drains with three workers and keeps the requests
  for one item in order. `utils/rag_ingest_daemon.py`, `ingest_file()`, `ragnart/sync_plan.py` and
  `utils/rag_reconcile.py` are gone.
- Uniform design: one secret per source (`/home/florian/.ragnart/secrets/<source-id>`, mode 0600), a per-item owner
  for the sources without a fixed owner, the `opencode` connector on the text route, `tag` and `project_id` on an
  upsert, `project_id` and `owner` on a metadata change, and the publication of project records through
  `POST /v1/projects` and `POST /v1/projects/remove` for the sources whose project support is built (`nas`), the one-home gate (D21) checked first.
- The NAS listing: `GET /v1/items` lists the items of a source with key, content hash, chunk count, pipeline version,
  owner and project id. Measured on the live registry: 9.3 s for the 8,703 items of `nas`, 4.8 s for the 4,333 of
  `claude-linux-shared-nfs`, 0.4 s for the 433 of `opencode-k11`.
- Reconciliation on the ingestion side (`ragnart/sync_reconcile.py`): orphans deleted under an empty-state guard and a
  per-source mass-delete guard, rows missing on the registry sent again (a completed row with 0 chunks is not), and drift in
  `owner` and `project_id` corrected. The Mac runner reconciles the same way.
- A source re-submits its items whose chunks carry an older pipeline version in the registry's listing, at most 200 per NAS
  run (`rag.nas_ingest.resubmit_batch_size`), and the Mac runner does the same (design §4.1).
- A source rebuilds a lost state database from the registry's listing of its items: `utils/rag_sync_nfs.py --rebuild-from-registry`
  (refused unless `rag_state.db` has no rows; `--state-db <path>` redirects it to a scratch file) and the Mac runner's
  `--rebuild-from-registry` (design §2.3, §10.3).
- The purge tools `utils/rag_purge_corrupt.py` and `utils/rag_purge_rescan.py` are read-only reports; `utils/rag_source_remove.py`
  takes `--allow-projects-source`; the snapshot takes both locks.
- Deferred: the source-side size pre-check (design §5.2). The door refuses an oversized text-like upload with 413, and
  the ingestion side records `ignored` and deletes the item's older points.

**Data migration & rollback.** Session A: one additive column and one payload
backfill (`source_id`), then the move of the ragnart project tables. Each step
is preceded by a restore pair and can be re-run. The backfill needs no
rollback, because an unread payload field changes no result. The rollback of
the table move is the restore pair. Session B1 adds store migration 2 (`sources` gains `kind`, `owner` and `secret_hash`, with a case-insensitive unique index on the id, and the `intake` table), applied live with the timer stopped and after a restore triple. Session B2 adds store migration 3 (`intake` gains `owner`, `tag` and `project_id`) and state migration 5 (`request_id` on `ingestion_queue`), each applied live under its lock after a restore triple. Sessions B1 and B2 add no migration to `documents`:
the items of a source on another host are new points, and the per-source tool
removes them. The rollback of B2 is the restore triple and `git revert` of the B2 code commit.

**Definition of done.**
- Session A:
  - The 14 bench queries return the same results before and after (tie-aware,
    §4).
  - Every point and every completed row has a `source_id`, and for each source
    the point count equals the sum of its rows' `chunk_count`.
  - Every point has `pipeline_version` `p1`.
  - `GET /v1/projects`, and a search with a `<source>:<path>` term, return what
    the bare path returned before. A bare path term is HTTP 422.
  - A scheduled ingestion run completes, including reconciliation and a restore
    pair that holds the store.
- Session B1 (delivered by v0.3 session B1):
  - An item of the endpoint source is found by a `scope=all` search, with its `source_id`. An edit replaces
    its chunks. A deletion tombstones it and then purges it.
  - A file moved on the endpoint source keeps its points: its key is rewritten by a request to the registry, and
    nothing is re-embedded.
  - With the endpoint host switched off, its items are still returned, and no run on the registry touches them.
  - A request with a wrong secret is refused. A request for another source's item is refused when its key
    lies outside the namespace of the source's connector. A filesystem key is checked only to be absolute, so
    a request for a key under another source's root is accepted as an item of the requesting source. It
    changes no point of any other source (`docs/RAGNART-design.md` §14 D18, D19).
  - A `project.toml` copied from the NAS to the endpoint is refused and reported, and the files under it are
    indexed as `global` items.
  - The per-source removal tool, in dry-run, lists exactly that source's items.
  - A scheduled registry run completes with reconciliation at zero anomalies and no endpoint point touched.
  - The ingestion side imports neither docling, qdrant_client nor the embedder (`tests/test_ingestion_side_imports.py`).
- Session B2 (delivered by v0.3 session B2):
  - Equivalence: six unchanged items (a PDF, a DOCX, a Markdown file, a project-attached file, a Claude Code session and an
    OpenCode session) were submitted again through the API, and their points were compared before and after: text,
    sparse vectors and payload are identical except `ingested_at`, and the dense vectors are bit-identical. The
    exceptions are the recorded ones: the Claude Code session's `content_hash` is the md5 of the rendered text, and the
    OpenCode points carry `content_hash` null. No tagged item exists on the NAS, so that case does not apply.
  - One real run: 36 requests, all completed, none failed or ignored; the point count went from 354,191 to 354,750
    (+559), which equals the summed chunk-count change of the completed items plus one live session transcript. The
    projects in the store are unchanged. A second run: reconciliation at zero.
  - The 14 bench queries: 13 of 14 equal to the run before the session, and 14 of 14 between the two runs after it and
    against the pre-B2 code on the same corpus. The one difference is a score of one hit that the +559 points move.
  - The timers run the new script: the run that `ragnart-ingest.timer` started finished with exit 0 and no failed row, and the intake run with exit 0.
  - A rebuild of `rag_state.db` from the registry into a scratch file: 13,061 completed rows, all equal to the live rows in hash,
    chunk count, owner, project and pipeline version. The live-only rows are the 1,270 zero-chunk rows and the 433 OpenCode
    sessions, which a rebuild leaves for the next run.
  - The Mac runner redeployed with `pip install --no-deps`: dry-run of both Mac sources plans nothing, and a rebuild into a
    scratch state gives 17 rows for `MBP` and 88 of 93 for `claude-MBP` (the other five are empty sessions).
  - The ingestion side imports neither docling, qdrant_client nor the embedder (`tests/test_ingestion_side_imports.py`).
  - The suite: 1,109 tests pass (864 before the session).

**Risks.** Session B2 moved the NAS ingestion onto a new write path. A
regression there affects the whole corpus, so the bench comparison and one full
scheduled run gated it. Large files are uploaded over whatever link the endpoint
has. The store and `rag_state.db` could disagree during the table move, so
the move runs with the timer stopped. Until tenancy (CF-5), the secret per
source is the only protection of the write path.

**Decisions taken at kickoff.** The ids of the three existing sources are `nas`, `claude-linux-shared-nfs`
and `opencode-k11` (§8 item 16). "One turn, one place" is built in v0.4, not here: it changes the chunks of
forked sessions, so it changes bench results. The store is `sqlite/registry.db` (now `sqlite/store.db`) in the data
root, with its own schema version (§8 item 17). The store's tables are reshaped as §8 item 19 states.

**Estimated sessions.** 3 (A, B1, B2).

### v0.4 — Project mode

**Goal.** Make projects usable as notebooks (`docs/RAGNART-design.md` §4.5,
§7.3 to §7.5, §8): `ragnart init <name>` and the managed folders, references
to ragnart projects and sessions, `add` and `commit`, the `ragnart` CLI as
plumbing, the `/ragnart` skill with the action vocabulary, scope and grounding,
the session-start hook and the status line, ambient capture into the inbox,
keep and drop, collateral, registration, `mv`. The Transient tier
is an ephemeral cache of files; nothing in this version creates a second
vector index.

**Entry criteria.** v0.3's Definition of done met.

**Model.** A ragnart project is a notebook: a folder created by
`ragnart init <name>`, whose material is the content of its managed folders
beside `.ragnart/`, and which includes sessions and other ragnart projects by
reference (`docs/RAGNART-design.md` §4.5, §14 D32 to D37). The v0.2 code was
built to an earlier model, so this version changes that behaviour before it
adds to it.

**Three parts.** v0.4 is delivered in three parts, each with its own work items and
Definition of done. v0.3 built the write path a notebook needs: an upsert carries
`project_id`, and `POST /v1/projects` publishes a project record. The first part
is therefore small.

| Part | Delivers | Starts when |
| --- | --- | --- |
| **v0.4a — the notebook loop** | Create a notebook, add files and pages to it, ask it, and get cited passages or "no good hits": the migration to the notebook model, `init`, `add`, `commit`, the `name:` scope term, the relevance verdict, `/ragnart ask` in Claude Code | v0.3 is done |
| **v0.4b — Registries** | Two registries from one code base, `home` and `aws`: registry identity and configuration, the source catalogue, the admission policy, authentication of clients, the client command with fan-out and per-registry verdicts, notebooks across registries, and OCR and images as a shared capability (`docs/RAGNART-design.md` §2.4) | v0.4a's Definition of done is met; not gated by the checkpoint below |
| **N — the rest of project mode** (open-ended) | Sessions in a notebook (references, the current project, creation from a session, the hook and the status line), capture and the inbox, collateral, the marker guards, `mv`, coalescing commits, calibration, OpenCode | After the checkpoint below |

The v0.4b work is integrated on the registries feature branch. It is merged into `main` on 2026-11-29, once parity holds (gate items P1–P3 and P5, §6 "Two workstreams: N and F").

- **v0.4a is built to the design as it stands.** Where it builds less than the
  design, the smaller form is named in its "Reduced in v0.4a" table, and N
  completes it. v0.4a builds nothing that N must undo.
- **Checkpoint before N.** No ragnart project has been used under the
  notebook model yet: the model was designed ahead of any use, and the v0.2 code
  was built to an earlier one. N therefore starts after v0.4a has been used
  for real work: at least two notebooks, over about two weeks. The N kickoff
  reviews its work items, and the design decisions they implement (design §14
  D9, D29, D34, D36, D38), against that use. Each item is confirmed, changed or
  dropped there, and a changed decision is amended in the design first. The
  checkpoint sits between v0.4a and N; v0.4b (Registries) is infrastructure work
  and does not depend on it.
- **Use by a team or an organisation is not a goal of v0.4.** The provisions of
  `docs/RAGNART-design.md` §15.2 keep that option open at the cost of a field or
  a reserved word each. P1, P3, P4 in part and P5 are adopted; P2 is deferred to
  N; P6 and P7 are already the design (§8 item 21).

#### v0.4a — the notebook loop

**Goal.** The shortest path to a usable notebook: `ragnart init <name>`,
`ragnart add <file or page>`, a question at the notebook's scope, and an answer
with its sources or the "no good hits" stop reported by the API. Its notebooks
are homed on the `nas` source and worked on from Server 2; a project action
from another host is open (design §13.3) and out of scope here.

**Work items**, in this order.

1. **The migration to the notebook model, as its own step** (Data migration,
   below), before any new behaviour. It changes what a scoped search returns, so
   it is gated on its own.
2. **Project content and membership** (design §4.5), which change v0.2 behaviour:
   - A file belongs to a ragnart project only when it is in that project's
     `resources/` or `collateral/`; `inbox/` is created by `init`, holds working
     material and is never indexed. Every other file of the project folder is not
     indexed. A nested ragnart project has no `parent`, and its files are not the
     outer one's. `mode` and `inherit_access` are reserved and ignored.
   - Managed files are keyed `ragnart://<project id>/<relative path>`, with their
     full path as locator (design §4.2).
   - The scheduled NAS run (scan, plan, reconcile) never plans, tombstones,
     deletes or re-attaches a `ragnart://` key: only `commit` does (design §10.6 R15). The file
     an `add` copied from stays indexed under its own full-path key too: two
     uses, two contexts, two ingestions; the redundancy of the copy is the
     accepted price of a point-in-time copy in context (design §14 D28).
   - Sessions are `global` items; no rule reads `launch_dir`. The v0.2 assignment
     of sessions by `launch_dir` is removed.
   - The global crawl reads a `.ragnart/` marker and does not enter its folder
     (design §1.2, deviation D). A commit applies the admission rules and no
     exclusion rule. `check-ignore` names the project folder.
   - A marker with an unknown `id` in a folder that holds indexed `global` items
     is refused, logged at ERROR on every run, and walked past as if it were not
     there (design §4.5, D41). This rule is delivered with the one before it: once
     the crawl stops at a marker, a marker placed by hand would otherwise remove
     its folder's content from the index.
   - `config/ragignore` excludes `.ragnart/`, so the NAS crawl never ingests it, including under a refused
     marker (`docs/RAGNART-design.md` §1.2, §4.5). `.opencode/` and `.agents/` are not excluded: the operator
     decided, during session 2, to keep the 38 OpenCode definition files indexed. The entry for `.ragnart/` in
     the global git-ignore file (`core.excludesFile`) awaits the operator's approval.
3. **`init`** (design §4.5): it creates the folder `<name>` with `.ragnart/`, the
   managed folders and a `project.toml` with a format version (design §15.2
   P1), `name`, a new `id`,
   `grounding = "strict"` and `capture = true`; prints them; publishes the project
   record to the registry at once, which is its registration (item 4), so the new project
   is known to search immediately. It publishes before it creates the folder: a name
   the registry holds for another `id` is refused with nothing created, and a folder that
   cannot be created after the record was published withdraws the record. It commits
   nothing. When the registry cannot be reached it still creates the folder, says that the
   record is not published, and the next commit or sync publishes it. It refuses a
   folder `<name>` that already exists, and a folder outside a `nas` crawl root of
   `ragnart.yaml`. It never changes what is indexed.
4. **Registration** (design §4.5): the registration is the project's row in the
   store's `projects` table, with its `id`, `name`, `path`, `owner` and
   `home_source_id` (`nas`). `init` publishes that row. The NAS run reads the
   registered rows of its source from the store, and reads each registered
   folder's marker at its registered path on every run, also when the folder lies
   outside the crawl roots. No table of `rag_state.db` holds a registration, and no
   state-database migration is made. The registered path is what `commit` and the
   rule of item 2 (above) need. v0.4a does not detect a project folder renamed or
   moved by hand: that, with `ragnart mv`, is N.
5. **Names** (design §4.5, §8.8, §15.2 P4, P5): `name` unique across the
   store without regard to case, checked at `init` and at every
   publication; a name contains no `/` and no `:`; the scope term
   `name:<name>`, resolved with the request's principal, which the client
   completes from a bare name.
6. **`add` and `commit`** for files, folders and pages (design §7.3): `add`
   copies a file, a folder or a saved page into `resources/`, wherever the
   original is and whether or not it is already an item (D28), records the
   provenance, commits and waits; `add --no-commit` only copies; `commit`
   reconciles `resources/` and `collateral/` with the index and waits. A file
   in `collateral/` is indexed with `source_type = collateral`. The CLI does
   not fetch a URL itself: a page enters a notebook as the harness's fetch
   tool (`WebFetch`) returned it, saved to a file by the `/ragnart` skill,
   with its URL and fetch time recorded in a provenance entry (design §15.2
   P3), and then `add`ed as a file; there is no HTML-to-Markdown step, and
   `ragnart add <URL>` from a bare shell is not provided in v0.4a. There is no
   implicit commit: the scheduled run commits no ragnart project. A commit
   removes what has left `resources/` and `collateral/` at once, with no
   tombstone, and runs no deletion phase when a folder cannot be read or the
   `id` does not match. Every file gets an outcome: indexed, refused, failed
   or pending. Non-zero exit when a file was refused or failed.
   - **`add` and `commit` are clients of the ingestion API.** They plan on the
     ingestion side, submit through the API with the project's `project_id`,
     and wait on the status of each request (design §7.3, §12). They write
     neither the index nor the store directly.
   - **An interactive submission is applied within about a minute.** The
     design has the registry give an interactive submission priority over a
     scheduled run's bulk (design §7.3); no priority lane is built in v0.4a.
     `ragnart-intake.timer` runs every minute; the intake worker is a pool of
     3 that keeps order per item, not a queue applied in order of arrival.
     Without a priority lane, an `add` waits for the next minute's slot,
     behind whatever the last NAS run queued for intake. Completed in N
     if the checkpoint keeps the design's priority lane (below, "Reduced in
     v0.4a").
7. **`.ragnart/provenance/`**, one file per copy placed by `add`, recording its
   origin as an identity — `source_id` and key when the original is an item,
   the URL for a page, the path otherwise (design §15.2 P3) — and when it was
   added (design §4.5).
8. **The concurrency rules that `add` and `commit` need** (design §10.6): R1, R2,
   R3, R11, R13 and R14. R6 and R7 are the registry's per-item order of requests,
   built in v0.3. R5 is built in a reduced form (below).
9. **The relevance verdict in the search response** (design §8.7): a hit id and
   the rerank score on each hit, the count of good hits, and whether reranking
   ran. `min_relevance` is applied by the API to the raw rerank score, with one
   global value, set by hand from a handful of test questions asked of the
   test notebook, and revised at the N checkpoint. The existing cosine
   `score_threshold` is untouched. The labelled set and `ragnart calibrate`
   (design §9.3) are N. This item depends on nothing else in v0.4 and may
   be delivered first.
10. **CLI**: `init`, `add`, `add --no-commit`, `commit`, and `where`, which prints
    the ragnart project of the working directory (the nearest `.ragnart/` at or
    above it). The read-only `status`, `ls-files` and `check-ignore` were
    delivered with v0.2 item 0; here `status` and `ls-files` gain a project
    scope: they list a ragnart project's resources and collateral with their
    outcomes, and the files not indexed, and why (design §7.3, §7.4).
11. **The `/ragnart` skill for Claude Code, in its smallest form**:
    `/ragnart ask` and `/ragnart status`. `ask` sends a fixed request template
    whose scope is the `name:` term of the working directory's ragnart project,
    or the scope the operator gave with `--scope`; it copies the echoed scope
    into the status line of the answer, stops when the API reports no good hit,
    and answers under the project's `grounding` (`strict` by default) (design
    §8.1, §8.3, §8.8). `/rag` is unchanged.

12. **The notebook reference index** (built in session 2 for `Resource-<n>` and
    `Collateral-<n>`; design §4.5, §14 D47): each file in a managed folder gets a stable label. The labels are whole
    words, one sequence per type,
    two types: `Resource-<n>` for the files of `resources/` and `Collateral-<n>` for `collateral/`. An inbox item has no label
    until it is kept, when it gets its `Resource-<n>` (D84). There is no reference label (D83). A
    number is never reused, a file renamed within its content folder keeps its label when its content hash matches
    one-to-one in the same commit (D81), and any other renamed file gets a new number, and gaps
    are tolerated. The index is `.ragnart/index.json`, format 1 (design §14 D43). A
    hit from a notebook item carries its label next to its per-response `id`.

**Reduced in v0.4a.** Each row is completed by N.

| In v0.4a | In the design |
| --- | --- |
| The ragnart project a command or `/ragnart ask` acts on is the one that holds the shell's working directory, found each time | A session's current project, set once for its life and recorded by its working reference (D38) |
| `strict` governs `/ragnart ask` only | `strict` governs every informational answer of a session in a ragnart project; the hook re-injects the librarian rules (§7.4, §8.1) |
| A commit or an `add` that meets another running commit of its ragnart project exits 75 at once and names the holder. A commit does not take the NAS-ingestion lock, so it never meets the scheduled NAS run, and it does not retry | Commits coalesce per ragnart project, and an add waits for the first commit that started after its files were in place (D36, R4, R5) |
| An interactive submission is applied within about a minute, not ahead of an already-queued bulk | An interactive submission has priority over a scheduled run's bulk (design §7.3) |
| A ragnart project whose marker is missing or malformed is removed in the same sync, after its managed items are deleted through the API; a refused deletion keeps the project for the next run | The marker guards: last good record, and a 24-hour tombstone (D29) |
| Material is files, folders and pages | Also references to sessions and to ragnart projects (D34) |
| Scope `project` is the ragnart project alone | The ragnart project, the sessions it references and the ragnart projects it references (§8.1) |
| Uncommitted changes are listed by `ragnart status` | Also counted by the session-start hook and the status line (§7.4) |
| Claude Code | Claude Code and OpenCode |

**Data migration & rollback.** A code change, not a separate migration tool:
removing the two rules that assign `project_id` from location — the
holding-directory rule (`project_id_for_path` in `ragnart/sync_plan_core.py`)
and the `launch_dir` rule for sessions (`ragnart/sync_submit.py`) — together
with removing the RAGNART repository's hand-written marker, in the same step.
The payload rewrite is the existing drift handling of the NAS ingestion
(`ragnart/sync_reconcile.py`, `ragnart/sync_submit.py`): the next scheduled NAS
run finds every file and session whose registry `project_id` differs from the code's
new, `global` value and sends
`POST /v1/change-metadata`, which calls `set_payload`; nothing is re-embedded,
and no separate migration tool is run. The bench gate for a payload-wide
migration (§4) applies, after a restore triple.
- The files that today carry a ragnart project's `project_id` because they
  sit under its holding directory return to `global`, by `set_payload` and
  with no re-embedding (today: the files of the RAGNART repository).
- The sessions that today carry a ragnart project's `project_id` return to
  `global` the same way. No reference is written for them: no ragnart project
  is left to hold them.
- The RAGNART repository's hand-written marker is removed, and with it the
  RAGNART ragnart project: a code repository is not a ragnart project (design
  §4.5, D41). The repository's files stay `global` and indexed. A notebook
  about RAGNART, if wanted, is created later with `ragnart init`, and the
  sessions wanted in it are added there once references are built (N).
- No managed files exist yet, so no item is re-keyed to `ragnart://`.
- Resources and collateral enter through the normal ingestion pipeline.

**Definition of done.**
- After the migration, the bench gate of §4 passes, and no item carries a
  `project_id` other than `global`.
- `ragnart init ACME-Q2`, run in a folder with indexed content, creates
  `ACME-Q2/` with `.ragnart/` and the managed folders, writes `strict` and
  capture on, and leaves the index unchanged. Run again, it refuses. A second
  `init` with the same name elsewhere is refused.
- A file, and a page saved from the harness's fetch tool and then added, are
  returned by a search at `name:<project>`, each with its source, and by no
  search at the scope of another ragnart project. Each is a copy under
  `resources/`, with a provenance entry, and its origin is untouched.
- An `add` reports "indexed" within about a minute, plus processing.
- A file placed into `resources/` by hand is listed as not indexed by
  `ragnart status`, is not indexed by the scheduled run, and is indexed by
  `ragnart commit`. A file that an exclusion rule would match is indexed there
  all the same. A file deleted from `resources/` is removed from the index by the
  next commit, which has the registry accept the deletion; its points leave when the
  intake worker applies it, within about a minute.
- A scheduled NAS run, run while a ragnart project holds material, plans,
  tombstones and deletes nothing under its `ragnart://` keys: only `commit`
  changes them (design §10.6 R15).
- A refused file is reported with its reason, and the command exits non-zero.
- A marker placed by hand in a folder with indexed content is refused with an
  ERROR, and nothing leaves the index; a marker placed in an empty folder
  makes a ragnart project.
- The files of a project folder outside `resources/` and `collateral/`, those
  of its `inbox/` included, are not indexed: no search returns them. A ragnart
  project nested in another's folder is not covered by a search at the outer
  project's scope.
- `/ragnart ask`, run in the project folder, starts its answer with the status
  line copied from the API's response, and cites the passages it used. A
  question whose answer is not in the ragnart project ends in "no good hits",
  reported by the API.

**Risks.** Staying within the evidence under `strict` depends on the skill being
followed; nothing enforces it (design §8.1). The change of project content alters
built v0.2 behaviour: a scoped search of a ragnart project no longer returns the
other files of its folder. A commit does not take the NAS-ingestion lock, so it
does not wait for the scheduled NAS run, which holds that lock for about 1.5 to 7
minutes. A commit that meets another commit of its ragnart project exits 75 at
once and names the holder (above, "Reduced in v0.4a").

**Decisions to confirm at kickoff.**
- The first value of `min_relevance` (item 9) is decided: 1.0, set 2026-11-21 (`docs/RAGNART-design.md` §9.4).

**Estimated sessions.** 2. Session 1: the migration (item 1) and the relevance
verdict (item 9), the two items that change what a search returns, under one
bench gate. Session 2: everything else — the rule that only `commit` plans,
tombstones or deletes a `ragnart://` key (item 2), `init` (item 3), the
registration (item 4), the `name:` index (item 5), `add` and `commit`
with the one-minute intake timer (item 6), provenance (item 7), the
concurrency rules (item 8), the CLI including `where` (item 10), and the
`/ragnart ask` and `status` skill (item 11), and the notebook reference index (item 12).

#### v0.4b — Registries

**Closed 2026-11-29: S1, S1b, S2, S3, S3b done; both registries (home and aws) in production.** The merge into `main` happens on 2026-11-29, once parity holds: gate items P1–P3 and P5 (§6 "Two workstreams: N and F").

**Goal.** Run two registries from one code base, each with ingestion, notebooks and
`/ragnart ask`, and let a client query both: the home registry on Server 2 (the
running RAGNART, search on 192.168.1.95:8100, ingest API on :8101), and the aws
registry on the AWS-MBA (192.168.1.5, a Mac with Apple silicon and 16 GB), which runs
in the aws registry's install root and is fully local. The design is
`docs/RAGNART-design.md` §2.4 and decisions D48 to D59. S1 changes no search
result on the home registry (§4 bench gate); the one step that changes what the home
registry's callers send is S3, in a maintenance window.

**Entry criteria.** v0.4a's Definition of done met. This version is not gated by
the checkpoint of v0.4 above.

**Model.** The four terms of D48. A **registry** is one RAGNART instance: one index
with its pipeline, its search API and its records database, the **store**. A **source** writes items into a registry. A **client** is a
tool on a host that reads from registries; it is registered per registry and is still not a
principal. A **principal** is a person or a group, and the holder of grants
(§2.4.1, §2.4.3, §6.2). Each registry has its own configuration file, `registry.name`,
Qdrant alias `<registry>--documents` and source catalogue (§2.4.1, D49, D51).
Admission is governance, enforced per source by shared code; `.ragignore` stays
hygiene (§2.4.2, D52).

**Work items, session S1: foundations, no change in search results on home.**
Configuration, identity and the source catalogue.
1. Configuration selected by `RAGNART_CONFIG` or by `--config`, with no default path
   and no fallback to Server 2's values. Every command and service requires one of
   them, except `ragnart where`. A missing required key stops the registry, and the
   refusal names the key (D49, §2.4.1). The fallbacks to one host's values are removed
   from the code, from the copies in `utils/` and from the scripts. The scripts take
   every path, host and venv from the configuration (read through
   `python -m ragnart.config get`) and from `RAGNART_PYTHON`.
2. The configuration file is not in the public repository. It lives in the registry's
   own private instance repository (D60), and every entry point reads it from
   `RAGNART_CONFIG` or `--config`.
3. The Qdrant collection name is configured; the home registry's value is `documents_new` (the legacy alias `documents` also points at it).
   The registry reads and writes its index through the alias `<registry>--documents`.
   The alias is created only by the explicit one-time setup tool
   `utils/rag_registry_setup.py`, which also writes the `meta` rows, and every start
   refuses a missing or wrong alias (§2.4.1, D49). An unreachable Qdrant is tolerated
   and answers 503.
4. Registry identity: `registry.name` in the configuration is written once into a `meta`
   table of the state database (a numbered migration after version 5,
   `state.py`) and of the store (after version 4, `store.py`), and is
   checked on every start. A mismatch refuses start (§2.4.1, D49).
5. Each pipeline version declares its embedding model by name, in its code:
   `p1` declares `bge-m3`. A registry refuses a configuration that names another
   model (D50, amending D8 and §4.1).
6. A per-registry source catalogue in the configuration (connector, roots, owner
   binding, project capability) replaces the source ids fixed in code:
   `schema.py:50-52, 181-185`, the store seeds (`store.py:104-109,
   130-131`), `sync_submit.py:100` (`REQUIRED_SOURCES`, with
   `sync_reconcile.py:493-540`) and `connectors.py:136-140` (`BY_SOURCE_ID`).
   The home registry keeps its ids, and existing items keep their `source_id` with no
   re-keying (D51, D26). The `claude-session://` keys map to
   `claude-linux-shared-nfs` (`schema.py:51`); the catalogue lets the aws registry's
   `claude-aws-mba` map its own.
7. The paths that are notebook-capable only for `nas` read the catalogue:
   `schema.py:122` (`SOURCES_WITH_PROJECT_SUPPORT`), `connectors.py:79-93`,
   `ingest_api.py:788-795`, `scope.py:37,50,154`, `notebook.py:191-212`, and
   `utils/rag_sync_nfs.py:208-226` (§2.4.4, D51).
8. The tests that read the live `ragnart.yaml` use fixtures instead:
   `test_sync_nfs_run.py:129,170,172`, `test_sync_lock.py` (through
   `utils/rag_sync_nfs.py:564`) and `test_ragignore_example.py:44,473` (D49).
9. macOS portability of the code: the lock's ancestor check (`lock.py`) reads the
   parent process from `/proc` where it exists (Linux) and asks `ps` where it does not
   (macOS). The shell scripts take their paths from `RAGNART_CONFIG` and
   `RAGNART_PYTHON`, and the GNU `stat -c` is replaced (`sqlite-qdrant-snapshot.sh`).
10. Identifiers, config keys and file names use the registry naming (D48):
   `RegistryClient` and `RegistryError` in `ragnart/endpoint_client.py`;
   `build_registry_client` in `ragnart/cli.py`; the config key `registry_url`
   (`rag.nas_ingest.registry_url` in the registry's `ragnart.yaml`, and the top-level
   key of the endpoint's `~/.ragnart/endpoint.yaml`, `ragnart/endpoint.py`); the
   file `sqlite/registry.db` (now `sqlite/store.db`) in the data root and its snapshot copies
   `store-<ts>.db`; `--rebuild-from-registry` of `utils/rag_sync_nfs.py`; and the
   source kind `'registry'` in the store's `sources` table, set by a numbered
   store migration that rebuilds the table (SQLite cannot change a `CHECK`
   constraint in place; `ragnart/store.py`). No alias is kept for an old name: an
   old key, flag or file name fails early and loudly, and a start refuses when only
   the old `registry.db` file (now `store.db`) exists.

**Work items, session S2: the aws registry brought up.** A fully local registry on the
AWS-MBA, with the admission policy in shared code (§2.4.1, §2.4.2, §2.4.5).
1. Install in the aws registry's install root: Ollama with bge-m3 at the home digest
   790764642607; llama.cpp `llama-server` with the home reranker file
   `bge-reranker-v2-m3-q8_0.gguf` and the home flags `-c 768 -b 768 -ub 768
   --reranking --pooling rank`; native Qdrant with its service host set to
   127.0.0.1; a dedicated venv with the registry extra; fastembed's Qdrant/bm25
   models and docling's models, then `HF_HUB_OFFLINE=1`; launchd agents for the
   services. The aws registry's model digest is checked against the home registry's at
   bring-up (D50). The aws registry's configuration likewise lives in its own private
   instance repository (D60).
2. Every listener is bound to 127.0.0.1 only. The llama-server, Qdrant and
   Ollama listeners are checked with `lsof` (§2.4.1).
3. The sources `aws` (filesystem, roots `~/_AWS` and `~/AWS-MBA`) and
   `claude-aws-mba` (Claude Code sessions, `~/.claude/projects`). A memory folder
   redirected to the NAS is refused by `deny_real_paths`, because its real path
   lies under `/Volumes`.
4. Admission in shared code, per source (§2.4.2, D52): roots compared by real
   path; `deny_real_paths` (aws: `/Volumes`); `symlinks_outside_roots` (aws
   refuses, home follows). A symbolic link from `~/_AWS` or `~/AWS-MBA` into `/Volumes` is
   refused and logged.
5. The docling OCR default is recorded by a runtime probe: `ingest.py:159-191`
   pins docling to CPU, and its default is open until the probe runs (§13.3).
6. The lock is checked with a two-process test on APFS (`fcntl.lockf`), the
   first check of this session.
7. Offline tests and the two-process lock test run green on macOS. Both aws
   sources are ingested into the aws registry, and a search at 127.0.0.1 returns aws
   hits.

**Work items, session S3: clients and authentication.** One step change on both
registries, with every client switched in it and no period that accepts an
unauthenticated call (D58, §2.4.5).

**Status (v0.4b S3, done 2026-11-28: code commits efadc2f, 0596dd9, cf27aad, 211c5c3, e2af109; rollout run on aws and home).** Items 1 to 6 are built and tested (macOS and Linux). Item 7 is the rollout (the S3 home window and the aws switch), run on 2026-11-28: both registries answer 401 without a secret, and the S3 DoD is met. Details in `docs/v0--Implementation-log.md`, the v0.4b S3 entry.

1. An `Authenticator` with two modes behind it: `shared-secret`, built now, and
   `oidc` with group claims, which comes when a second principal exists (§6.5).
   An unknown mode in the configuration refuses start (D54, §2.4.3).
2. A Bearer secret is required on `/v1/search`, `/v1/projects` and `/v1/info`.
   `/v1/info` exists today only on the ingest API (`ingest_api.py:785`); it
   gains on the search side the informational fields of §2.4.3: the registry, the
   pipeline version, the models, the retrieval `r1` and `min_relevance`. The
   checks follow the ingest API's own per-source Bearer with `hmac.compare_digest`
   (`ingest_api.py:200-237`). The routes are `service.py:216` (search), `service.py:334` (projects)
   and `service.py:389` (info). Built.
3. `Caller{registry, client_id, principal, groups}` comes from the authenticator. The
   registry-level `authorize()` runs first, then `resolve_scope(..., caller)`, the
   seam of D46. Each store gets a `clients` table through the numbered
   migration in Data migration & rollback (D54, §4.8). Per-project grants stay in
   CF-5 (§6.5).
4. The registration card `~/.ragnart/client.yaml` lists each registry the client may
   query, with the secret for each. A registry that is not listed is never queried,
   and listing a registry is the client's consent to query it (D55, parallel to D22).
5. One client command fans a search out to the listed registries, or to the registry that
   an `@registry` prefix in the scope names. Each registry's verdict stays with that registry's
   hits, and citations are `registry/label`, unique because labels are unique per registry
   (D56, D31, D47). Built: `/ragnart search` and `/ragnart registry list` use the command. `/rag` is
   retired (design §8.9) and is removed from both Claude Code copies in the S3 home window. The hard-coded
   address of the `/ragnart` skill is removed (`skills/ragnart/SKILL.md`).
6. API versioning by path prefix only: additive changes stay in `/v1`, and a
   breaking change makes `/v2`. A negotiated `api_version` field is not built. A
   client that finds a required field missing refuses to answer (D57).
7. (Rollout, done 2026-11-28.) The maintenance window on home, with root ssh for the timers: stop
   `ragnart-ingest.timer` and `ragnart-intake.timer`; merge into the live
   checkout; run the writable setup tool `utils/rag_registry_setup.py` first (it applies migration 7, the
   `clients` table); then restart `ragnart-ingest-api`, and only then `ragnart-search`, because the search service
   opens the store read-only and refuses a store version it does not expect; install the client cards and the
   new `/ragnart` skill on every host, and remove `/rag` from both Claude Code copies; restart the timers; then the
   smoke test: an old-style call gets 401, a new client searches home, and a new client on the AWS-MBA searches aws
   and home. The aws switch follows the same order on the AWS-MBA. It needs no window (loopback only, operator-only).

**Status (v0.4b S3b, done 2026-11-29; window run with the operator present).** Items 1 to 4 and 6 are done as written.
Item 5 is done with a deviation (see the Definition of done). Item 7 is decided and done. Decided at the kickoff and done:
the Qdrant data is restored from the snapshot on the home registry's host behind `home--documents`; the two SQLite
databases move to `sqlite_dir` (D62); the legacy alias `documents` is dropped there, and Server 1's stopped copy keeps
both; Server 1's Qdrant is stopped and disabled, with its data kept for rollback. Details in
`docs/v0--Implementation-log.md`, the v0.4 section, the v0.4b S3b entry.

**Work items, session S3b: home's Qdrant moves to the home registry's host.** Added by the operator on
2026-11-28, as its own maintenance window, right after S3. It is a storage relocation: what is indexed and what is
returned do not change. It is documented here and not executed in this session.
1. Stop Qdrant on Server 1. Snapshot its `documents_new` collection; the DR snapshot goes to the NAS, as today.
2. Restore the snapshot on the home registry's host, behind the same alias `home--documents`. The collection name and
   the alias do not change.
3. Bind that Qdrant's ports (6333 and 6334) to 127.0.0.1 only.
4. Set `rag.qdrant_url` to `http://127.0.0.1:6333` in the home registry's `ragnart.yaml` (its private instance
   repository, D60).
5. Run the §4 bench gate: the 14 queries, tie-aware, unchanged.
6. Keep the Server 1 copy, stopped and untouched, as the rollback target. DR snapshots continue onto the NAS.
7. Consider moving the SQLite databases (`rag_state.db` and the store) from the NFS data root to the host's local disk,
   because of the SIGBUS finding: SQLite in WAL mode on NFS. Decided at the S3b kickoff, not here.

**Entry criterion: headroom.** The home registry's host has 27 GB RAM (about 19 GB available), 258 GB free on local
NVMe, and a GPU with 6.9 of 12.2 GB in use (measured 2026-11-28). The index is about 3 GB. Qdrant cannot keep its
RocksDB storage on NFS, so the storage goes to local NVMe.

**Closes the accepted risk.** S3 authenticates the search API. S3b removes the Qdrant port from the LAN, which S3's
secret alone did not: until S3b, home's Qdrant on Server 1 is reachable on 0.0.0.0 with no `api_key`. Closed 2026-11-29 by S3b.

**Data migration & rollback.** Metadata only where the home registry is concerned,
and nothing is re-embedded.
- S1: numbered migrations add a `meta` table to the state database and to the
  store, and rename the store's source kind. The Qdrant alias `home--documents`
  is created by the setup tool, not by a start, and points at the existing
  collection `documents_new` (the legacy alias `documents` also points at it and stays
  for the pre-S1 code). No `set_payload`, no point rewrite and no re-embedding
  (A2). The file rename and the config key rename of work item 10 are made in S1's
  maintenance window: the file becomes `sqlite/registry.db` (now `sqlite/store.db`) after a WAL
  checkpoint with the services stopped, and the config key is `registry_url` in the
  home `ragnart.yaml`. The units come from the registry's private instance
  repository (D60). Rollback: `git revert` of the S1 change and restart, with the
  file `sqlite/registry.db` (now `sqlite/store.db`) and the config key restored to the names the previous code reads;
  the home registry also restores the pre-migration snapshot triple (§4).
- S2: none on home. The aws databases are created fresh by the migrations on
  first start, and nothing is copied from home. Rollback: stop the launchd
  agents and `git revert`; the aws registry holds no earlier state to restore.
- S3: a numbered store migration adds the `clients` table to each registry's
  store. Rollback: `git revert` and restart, and the home registry also restores
  the snapshot triple.
- S3b: no payload, schema or point change, and nothing is re-embedded: a storage relocation only. Rollback: set
  `rag.qdrant_url` back to Server 1's Qdrant, start that Qdrant (its copy was kept, stopped), then restart
  `ragnart-ingest-api` and then `ragnart-search`. Post-window cost (writes have resumed on the home registry's host):
  copy the local databases back to the NFS names, restore a fresh snapshot of Server 2's Qdrant onto Server 1 (a copy of
  about 3 GB and a recovery in about 11 s, as in the window), and revert `rag.qdrant_url` and `sqlite_dir`. Nothing written
  after the cutover is lost, because both halves are taken from Server 2 at rollback time.

**Definition of done.**
- S1:
  - The offline tests are green on Linux, and on macOS where a test does not
    depend on Linux.
  - No test reads the live `ragnart.yaml`.
  - The 14 bench queries of §4, tie-aware, are unchanged on home.
  - The home registry has its `meta` row and the alias `home--documents`.
  - A registry whose `registry.name` or embedding model does not match its store, or whose
    alias `<registry>--documents` is missing or points elsewhere, refuses to start.
  - `grep -rn -i "\bhub" ragnart/ utils/ scripts/ tests/` returns only intended hits.
  - The home registry starts with `sqlite/registry.db` (now `sqlite/store.db`).
- S2:
  - `lsof -iTCP -sTCP:LISTEN` shows only 127.0.0.1 for every aws listener.
  - The two-process lock test passes on APFS.
  - The offline tests are green on macOS.
  - A symlink from `~/_AWS` or `~/AWS-MBA` to `/Volumes/...` is refused and logged.
  - Both aws sources are ingested, and a search at 127.0.0.1 returns aws hits.
  - The docling OCR default is recorded.
- S3:
  - An unauthenticated call to each registry returns 401.
  - The client command returns per-registry verdicts from `aws` and `home` on the
    AWS-MBA, and only `home` on a home host.
  - `/rag` and `/ragnart` work through the client command.
  - Met on 2026-11-28 (rollout on aws and home; the log entry lists the evidence).
- S3b: met on 2026-11-29 (the log entry lists the evidence).
  - Bench on the new location (§4, tie-aware): **deviation, accepted by the operator.** Before against after across the
    snapshot restore gives 9 of 14 tie-aware matches, so 14 of 14 is not met. The data is proven identical: with one fixed
    query vector, all 28 prefetch lists have identical scores, and 27 of 28 have identical point sets. The one difference
    is two points tied exactly at the 30th place. RRF fuses by rank, and the tied order follows the segment layout, which a
    restore does not keep. The same-index gate (authenticated API against in-process `search_rag`) gives 14 of 14.
  - Qdrant's ports (6333 and 6334) listen on 127.0.0.1 only on the home registry's host (host check in the window).
  - Nothing listens on Server 1's Qdrant ports after the stop. Its storage is untouched, and the copy still exists for rollback.
  - The accepted risk recorded at S3 is closed in design §2.1 and in this plan's risks.
**Risks.**
- No TLS at the start. Query text and Bearer secrets cross the home LAN in plain
  HTTP. This is accepted, as for the Mac endpoint's secrets, and TLS is future
  work (D58, §2.4.5).
- The lock's behaviour on APFS and docling's OCR default are unknown until S2.
  S2's first checks settle both.
- Every current caller of the home search API must be inventoried before S3's
  window: the `/rag` copies, the `/ragnart` skill (which hard-codes
  192.168.1.95:8100), the `utils/` tools, and any SoHoAI path. A caller not
  switched in the window gets 401.
- Accepted risk, recorded at S3: home's Qdrant on Server 1 listens on 0.0.0.0 with no `api_key`, so it is reachable
  on the home LAN without the search API's secret. S3 does not close it. Closed 2026-11-29 by S3b (below).
- The live checkout is the production code, since its services run from it.
  Work happens in a separate clone, and reaches home only by a fast-forward of the
  live checkout inside a maintenance window. The live checkout runs the feature branch
  for v0.4b, fast-forwarded at each window, and is merged into `main` on 2026-11-29, once parity holds (gate items P1–P3 and P5, §6 "Two workstreams: N and F").

**Topics that need clarification at S3 kickoff** (operator, 2026-11-27). They hold for the notebook
workflow (`/ragnart`) and outside it (`/rag`, the CLI, any other client). Today `/rag` and `/ragnart` hard-code
one registry's address, the `scope=all` and `user=` parameters, and the result rendering (the `/rag` rule
judges relevance from `score` below 0.45). Both must be able to select one or more registries and pass every
parameter a search needs.
- How a registry is selected: one, several, or every registry on the registration card; the `@registry`
  prefix (D56); a default when none is named; how `/rag` and `/ragnart` take the choice (argument, mode,
  per-session setting).
  **Answered (operator, 2026-11-27):** `@name` is required and read literally by the CLI; several are allowed
  (`@aws @home`); `@all` means every registry on the card and is explicit only; there is no default registry, so
  a search with no `@` is refused and the card's registries are listed. An unreachable registry gets its own
  "unreachable" block after a short timeout, and the others still answer. `/rag` is retired, so the choice is made in
  `/ragnart search @<name> …`. Inside a notebook, `/ragnart ask` keeps targeting its notebook (the index registry is CF-1).
- How the scope is defined: the terms today are `all`, `<source>:<path>` and `<source>:<path>/` (notebooks
  only, on a source with project support), `name:` and `tag:`. Nothing selects a whole source: on `aws`,
  `scope=claude-aws-mba:/` is refused ("has no project support yet"), and the only workaround is the
  `file_types=claude_chat` filter, which selects by connector type, not by source. A source term (for
  example `source:<id>`, or `<source>:` meaning the whole source) is needed, so that "search the Claude Code
  sessions on `aws` for CCC backups" reads `@aws source:claude-aws-mba CCC backups`. The other search
  parameters (`file_types`, `top_k`, `rerank`, `max_hits_per_source`, time filters) and how a client
  passes them.
  **Answered (operator, 2026-11-27):** the new term is `source:<id>`. It filters on the indexed `source_id`, and it
  combines with `name:`, `tag:` and path terms (design §8.8). The `source:` terms are ORed with each other and ANDed
  with the other terms, and a bare `source:<id>` selects the whole source. The other search parameters are the CLI's
  flags, which the skill fills in from the sentence (`ragnart search --help` lists them).
- How results are presented: per registry (D56), with each registry's verdict, `good_hits` and status line;
  `registry/label` citations; what `/rag search`, `/rag on|only` and `/ragnart ask` show; the `/rag` score
  rule replaced by the API's verdict (§8.7).
  **Answered (operator, 2026-11-27):** one block per registry, in the order named. Each block starts with its status
  line (scope, grounding, good hits) and cites hits as `registry/label`, or says unreachable, 401, or no good hits.
  Verdicts are never merged (D56). Free text is used for everything except registries, and when a phrase maps to no
  scope term the skill asks instead of guessing (design §8.9). Registry names `all`, `any`, `none`, `default` and
  `local` are reserved. The list command is `/ragnart registry list` (CLI `ragnart registries`).

**Decisions to confirm at kickoff.**
- S3: decided (operator, 2026-11-27) and built: the three topics above, answered in the block above.

**Actual: 4 (S1, S2, S3, S3b).**

### Threads

RAGNART's work runs in three threads. **NB** (notebook) and **CF** (core functionality) are planned here and built on
`main`. **ES** (external systems) holds an instance's work on the external systems its sessions reach (D72): its
catalogue, recipes, overlay skill and pilots. It is planned in that instance's side repository (D76). ES depends on CF
items, which are generic and planned here; nothing here depends on ES. Item IDs carry their thread's prefix: `NB-<n>` for notebook items, `NB-B<n>` for the notebook batches, `CF-<n>` for
core functionality items; ES items are `ES-<n>` in the side repository. The earlier IDs (`N<n>`, `NB<n>`, `F<n>`, `CF<n>`)
map one to one; the table is in `docs/v0--Implementation-log.md`, "Item IDs renumbered".

### CF — Core functionality thread

New functionality that continues on `main` and covers both registries; the parity definition is at the head of §6. Every F item is built and verified on both registries, `home` and `aws`, under that definition. CF-1 comes first in the F order. It is not a merge-gate item (§6 merge gate). CF-4 and CF-5 keep their own sections after N.

**CF-1 — Notebooks across registries (aws v0.4a parity).** The aws registry reaches v0.4a parity here (§2.4.4, D59). Built in the commits `b3c4633`, `7e3aba4` and `475f354` (on `beb6e03`), and the docs commits of 2026-11-30. Deployed on both registries on 2026-11-30, at `475f354`. The definition of done is met, with one check not covered (below).
1. Built (`b3c4633`): `.ragnart/index.json` is format 2. It carries `registry` on each row, copies included, and the notebook's index registry at the top of the file. The format version rises per D43. The index registry is recorded there and not in `project.toml`, which gains no key (§2.4.4, D59). `read_index` refuses any other format and names the migration for format 1. The notebooks of v0.4a are migrated by the data migration below.
2. Built (`b3c4633`): `init` works at any path the client can write to. The `nas` crawl-root check is dropped. The owner is the crawl-root mapping when a crawl root holds the folder; otherwise it is the sole `users:` entry of `ragnart.yaml` (the `shared:` section is ignored). When there is not exactly one such user, `init` refuses and names the ambiguity. This owner rule is a stopgap until per-principal ownership (CF-5).
3. Built (`b3c4633`): `init` and `commit` register the notebook on its index registry through the API. `commit` and `add` refuse a notebook whose index belongs to another registry than the `registry.name` of the host's `ragnart.yaml`, before anything is touched. `ragnart where` prints the notebook's name, its folder and its index registry. The crawl reads the markers of every registered project through its registered path, including one outside every crawl root (`utils/rag_sync_nfs.py` `_nas_registered_projects`). Removing a notebook outside every crawl root is the explicit `ragnart rm` of NB-12 (§2.4.4).
4. Built (`b3c4633`): the ingestion-host check of `commit` reads the secret of the filesystem source by its source id, not the literal `nas` key. On a host whose `ragnart.yaml` names the notebook's index registry, the notebook is submitted through that registry's client (D51); the mismatch guard of item 3 refuses any other host's notebook.
5. Built (`b3c4633`): `add` copies a file only when its real path is one that the index registry's filesystem source admits under its admission policy (D28, §2.4.2). The crawl's admission is applied to that one path. Material that the admission refuses is refused, with the message that it can be added only by reference (NB-5); the other files of the same `add` go on. No cross-registry copy is made in either direction. The provenance part of D44 (the registry of origin on an `item` origin) belongs to NB-5 and is not built.
6. **Not built (N).** `commit` submits to the index registry through the ingestion API, as item 3 describes. The `item`
   reference kind is dropped (NB-5, D83).
7. Built (`7e3aba4`): `/ragnart ask` takes the notebook's registry from the third field of `ragnart where`, with no card lookup. `--ext` widens its one search to `@all`, over every registry of the client card.

**CF-1 data migration and rollback.** No database migration. The notebooks of v0.4a on Server 2 gain the index registry and the `registry` of each row in `.ragnart/index.json`, by a one-time rewrite of that file made by `utils/rag_notebook_index_migrate.py` (`475f354`). The tool is a dry run by default, and `--apply` writes. It finds the notebooks through the store, read-only, and reads each index as raw JSON. A format 1 index is kept as `index.json.bak-pre-f1` (an existing backup that differs from the file is refused), and is then rewritten atomically in format 2 under the notebook's commit lock. A format 2 index is left alone. The tool runs as the notebook's owner, since the backup and the rewritten file keep the uid and mode of the user who runs it. `project.toml` is not changed, and no copy, collateral file or item is re-embedded. Run on `home` on 2026-11-30 as a dry run: the store held no registered notebook (only the reserved global row), so the count was 0 and `--apply` was not run. Rollback: `git revert` of the CF-1 commits, and the `index.json.bak-pre-f1` backups copied back over the migrated files.

**CF-1 definition of done.** Met at deployment on 2026-11-30, on both registries.
- Met: v0.4a's Definition of done is repeated on `aws`.
- Met: a notebook outside every crawl root indexes on `aws` (a search hit).
- Met: a cross-registry add is refused with the message that it can be added only by reference.
- Met: every row of `.ragnart/index.json` carries `registry` (format 2 on both registries).
- Also met: the v0.4a loop on `home` with the CF-1 code, and the registry-mismatch guard, which refused a `home` notebook committed from `aws` and left its index unchanged.
- Not covered: the post-migration check of a v0.4a notebook on `home`, because none existed. The migration tool is covered by its unit tests.

**CF-1 risks.** CF-1 is where `aws` reaches v0.4a parity. It is not a merge gate item.

**CF-1 decisions (settled at kickoff, 2026-11-30).**
- The store's `projects` row for a notebook outside every crawl root has `home_source_id` set to the index registry's filesystem source, as for every other notebook of that registry (design §4.8, "Tables").
- Operator decision 1: the owner of a notebook outside every crawl root is the sole `users:` entry of `ragnart.yaml`, a stopgap until CF-5. When there is not exactly one, `init` refuses and names the ambiguity.
- Operator decision 2: `commit` and `add` refuse a notebook whose index belongs to another registry than the host's `registry.name`, before anything is touched.
- Operator decision 3: `add` refuses a file that the index registry's admission policy does not admit, with the message that it can be added only by reference, also for a notebook outside every crawl root.

**CF-2 — OCR and images, one capability for every registry.**
**Status (2026-12-21).** Built as pipelines p2 (picture chunks, D86) and p3 (`.html` through docling, D87), on the
branch `multimodal-RAG` (`docs/multimodal-RAG--Implementation-plan.md`, `docs/multimodal-RAG--Implementation-log.md`),
in `main` from `1094ed3` (fast-forward). Both registries run p3, and the migration of both is done (`aws` 2026-12-09, `home`
2026-12-12). The `aws` definition of done is met (S1-aws). On `home` the final bench capture and picture query of
S1-home are open. A picture the vision server could not describe requeues its item once (D101).
Live-tested on `aws` first (§2.4.5, §13.3, D50).
1. The OCR engine that runs on Linux and on macOS, and the pipeline-version rule
   for a new file type, are decided at kickoff (see below).
2. Image input for docling: `ingest.py:149` lists `_DOCLING_TYPES` as `pdf`,
   `docx` and `pptx`, and `ingest.py:182-188` has no image `InputFormat`.
3. Image types in `include_extensions`. `ragnart.yaml:102-115` lists the types
   ingested today.
4. Admission for images under §5.2: the printable gate of 0.85
   (`textquality.py:18-53`, `ingest.py:480-490`) and the chunk cap apply to every
   type, and the size, NUL and fffd checks apply to text-like types only.
5. A live test on `aws`, then on `home`.
6. Image description (must-have, operator 2026-11-27). OCR alone indexes only the text in an image. A
   screenshot of a slide or a diagram also carries meaning that is not text: the shape of a curve, the
   direction of arrows, how boxes relate, what a chart shows. Each image is also described in words, and
   the description is indexed with its OCR text, so a search on what the image shows finds it. CF-2
   investigates and then builds it:
   - the options: docling's picture description (`do_picture_description`) with a local vision-language
     model, or a vision model served beside the embedder; model size and RAM on the 16 GB AWS-MBA and on
     the home registry's host (Server 2); time per image;
   - the same model, version and settings on every registry, run locally (no external service), as for
     OCR;
   - how the description is stored: chunked with the OCR text or as its own chunk, and marked as
     generated, so a citation can tell description from text;
   - images inside PDF, DOCX and PPTX as well as standalone image files;
   - the pipeline-version rule (D30) and the §4 bench gate if existing points change.

**CF-2 data migration and rollback.** No existing point is changed. If OCR or images make a new pipeline
  version, D30 applies, and the bench gate of §4 gates it.

**CF-2 definition of done.**
- An image's OCR text is found by search on `aws`, then on `home`.
- The pipeline-version decision is recorded.
- A search on what an image shows, not only on its text, finds that image on `aws`, then on `home`;
  the description model and its settings are the same on both.

**CF-2 decisions.**
- The OCR engine: RapidOCR (onnxruntime), pinned in code, the same on Linux and on macOS (design §2.4.5, §13.3).
- The pipeline-version rule for a new file type: a version declares the file types it changes
  (`PIPELINE_CHANGED_TYPES`), and re-submission is per item and touches only those types (design D86, D30).
- The image-description model: granite-vision-5.0 4B (Q4_K_M), pinned in code with its prompt and settings, served by
  each registry's own Ollama at `image_description.server_url` (design D86, amending D50).

**CF-3 — Symlink hygiene report** (§2.4.2, D53).
1. The symlink-aware hygiene check: a path is excluded under either its walked or
   its real path. It is a dry-run report only, run on `home`; it lists what would
   change and changes nothing (D53).
- The as-built docs pass: `docs/RAGNART-workflows.md` and the strategy document
  describe what was built.

**CF-3 data migration and rollback.** None. Rollback: `git revert`.

**CF-3 definition of done.**
- The hygiene dry-run report runs on `home` and changes nothing.
- The docs as built (the workflow and the strategy) are updated.

**Estimated sessions.** 3, each re-estimated at its own kickoff.

**CF-6 — External origins** (D72 to D74). `ragnart add <file> --origin <uri> [--parent <uri>] [--title <text>]
[--accessed-at <time>]`: a new origin kind `external` in the provenance record; a file outside every crawl root
admitted when it carries an origin, except a denied path or another registry's crawl roots; the per-registry
allowlist `external_origins.schemes` (an `https` origin needs `https` on the list; `--page-url` is unchanged); the
`/ragnart` skill text for `--origin`. Built together with NB-B6a; registry steps on every registry (parity): each
registry's configuration sets its allowlist, empty by default. Done (2026-12-07, `b56adf7`). An `--origin` on a file
already present records the origin on the file's existing label (since CF-8, `origin added`), keeps the label and the
file, and prints `already present` for the same URI; a different URI is now a further origin, not a refusal (D84;
`docs/RAGNART-workflows.md` §2.6).

**CF-7 — External origins shown** (D72, D78). `ls-files --links` and citations show a resource's external origin: the
citation target is always the resource's local file (D78), with the origin URI, when there is one, written after the
link as provenance, for every scheme alike, never only `https`. `commit` carries the origin (URI, title, accessed-at or
fetched-at) in each chunk's metadata, not in the embedded text; the bench gate applies, expected neutral. Done (2026-12-08, `e1de365`,
with NB-B5): the origin fields (`origin_uri`, `origin_title`, `origin_at`) are in the payload, the search results carry
them, and `commit` sends them for page and external copies. Existing chunks get the origin at their next commit (no
backfill; Open issues).

**CF-8 — Updates and duplicates by uri, widened to updates and duplicates** (D82; Open issues, "Updates and duplicates
by uri"). Matching widened at the N checkpoint to three kinds: same bytes (the existing content-hash check), same
extracted text, and several origins recorded for one resource, accepted rather than refused (pilot evidence: four
resources shared one mail-message URI origin). The CF-6 fix (origin dropped on an `add --origin` of a same-bytes file)
is CF-8's first slice. Done (2026-12-08, `7c0042f`), in NB-B7: the outcomes `indexed`, `already present`, `origin added`,
`updated` and `refused` (D84; `origin recorded` is retired); several origins with a primary, and `--primary`; matching
by URI (same URI: same normalised text, or bytes for a binary, else `updated`), then bytes, then normalised text for `.md`, `.markdown` and `.txt`, which ignores a capture's front matter (binaries by bytes only, a stated limitation);
an update in place under the existing label. Whether `add --origin` of a URI the notebook already holds is refused or
updated is settled: it is updated in place (D84).

**CF-9 — Core batch C: URI case, front matter, type-change update, orphan restore, `where --json`, pages by capture** (D85).
Found in use on 2026-12-09, and fixed in core, with its documentation, as one batch. (1) Text matching for `.md`,
`.markdown` and `.txt` ignores the whole leading front-matter block, whatever its keys (it replaces CF-8's key list).
(2) URI identity follows RFC 3986, section on case normalisation: the scheme is compared case-insensitively, the host
case-insensitively for http and https only, and the path, query, fragment and any other scheme's authority are
case-sensitive. Core never guesses that two paths differing in case are one item; a case-only file-name clash is
refused, naming the existing file and its label. (3) A same-URI update whose new file has a different extension is
written under its own name, the old file is removed in the same commit, and the label, origins and provenance are kept.
Every `updated` refreshes the time of this read on the matched origin. (4) An orphan provenance entry (no file, no
index item) is restored by `add` of its origin, under its own label, as `updated`; `status` and `fsck` print a hint
(`re-add from <uri> to restore`, or `the provenance entry can be removed by hand`). (5) `ragnart where --json` prints one
object with the same fields as the labelled lines. (6) The public skill's pages route is `ragnart capture <url>` and then
`ragnart add inbox/<name>`; web-fetch output is never saved as a resource. Built (2026-12-09):
`0fed80d`. Not built: capture does not detect a sign-in wall; the skill judges it from the captured page.

**CF-10 — Target time, drafts as items, resource refresh, Markdown-only cross-references** (D92). Decided 2026-12-14;
built 2026-12-14, batch by batch (commits below). Drafts are items of any registry-supported type, and every item has a target time: a local file's
mtime, or the external target's own modified time, version and observation time. Batches, in order:
- B. Core data model, connector fields and the `observe` verb: `FetchedItem` and `Part` gain `modified_at` and `version`;
  the web connector reads `Last-Modified` and `ETag`; index.json gains the target fields and a `drafts` map;
  `ragnart observe <path> --modified-at T [--version V]`. Built: `6b0482c`.
- C. Registry-side `.url` target check: the registry compares the fetched target with what it stored for the key;
  an unchanged target is `completed` with `changed: false`, and is not re-chunked or re-embedded; the client records
  the target fields and moves `resources_changed_at` only for a change. Built: `b5842c9` (registry), `27c15a3` (client).
- D. Promote of any supported type (Markdown keeps its label front matter; other types are copied byte for byte);
  the format check, cited labels, coverage and collateral staleness apply to Markdown only, and a non-Markdown item
  reads "not tracked". Built: `b3210ab`.
- E. Status line: the Resources row shows `(updated: …)` from `resources_changed_at`; the Drafts row judges a remote
  draft by its observed target time, and reads `unknown` until one is observed. Built: `d0627d9`.
- F. Skill procedures: the draft's citation rules by type, the resource-refresh procedure, and the drafts-refresh
  staleness rule aligned with the status line; `docs/RAGNART-workflows.md` §2.4.4 and §2.6. Built: `dfb81ca`.
- G. Docs as built, the implementation log entry, and an end-to-end check on a scratch notebook. Built: the commit that
  carries this entry, with the implementation log entry of 2026-12-14.
The deferred items are in `docs/Open-issues.md`: the citation references of non-Markdown files, and a conditional
request for the `.url` target check. Not deployed: the code is on the worktree branch, not merged into `main`.

**CF-11 — Connector capabilities: the operations a connector enables per item type, and `ragnart capabilities`** (D93).
Decided by the operator and built 2026-12-15, as one batch. A connector on this host enables operations (`read`, `edit`,
`live_edit`, `render`, `fetch`, `observe`) on the item types it handles, as the harness's file tool enables text editing
and its web search enables search. A connector's capabilities are a `capabilities` list on its entry in the client card;
a connector of any type, built-in or declared in the configuration, takes them as a capability-only entry (its `type` and `capabilities` only); the registry configuration refuses them. Markdown and text
need no entry, because the harness's native tools enable every operation on them. Built as:
- the decision and `docs/RAGNART-design.md` §4.7 and D93: the traits rename (the connector contract's element 6), the
  capabilities section with example providers (freely available tools, labelled as examples), and the register row;
- the client card: `ragnart/schema.py` (`CAPABILITY_TYPES`), `ragnart/connector_decl.py` (the `Capability` entries, their
  validation, `allow_capabilities`, the built-in capability-only entries), `ragnart/client_card.py`
  (`ClientSubmission.capabilities`), `ragnart/url_fetch.py` (`claim_connector_type`), `ragnart/connectors.py` (the
  connector contract's element 6 as `Connector.traits`, so that "capability" means only D93's operations);
- the verb: `ragnart/capability_resolve.py` (resolution and the provider checks: `cli` on PATH, `skill` folder, `mcp`
  reported with its verification limit) and `ragnart/cli.py` (`ragnart capabilities <path|uri> [--json]`, which needs no
  `ragnart.yaml`);
- the skill (`skills/ragnart/SKILL.md`), `docs/RAGNART-workflows.md` §2.4.4 and §2.6, `example/client/client.yaml.example`
  and `example/client/README.md`, with the examples commented out.
Built: `7b2c2ae`. Not built: citations for non-Markdown items (`docs/Open-issues.md`); a connector
for a synced folder, claimed by path prefix (deferred, `docs/Open-issues.md`); the capabilities of a host's own client
card in its private instance repository (a follow-up there). Not deployed: the code is on the worktree branch, not merged
into `main`.

**CF-12 — `ragnart add --url`: a link kept as a notebook resource** (D94).
Decided by the operator and built 2026-12-15, as one batch. A notebook session keeps a link as a resource with
`ragnart add --url <link>`: the verb writes the `.url` shortcut file, records the link as its external origin and adds
it through the normal add, with the claim check the registry applies at commit (the configuration alone, no client
card). Built as:
- the decision and `docs/RAGNART-design.md` §7.3 and D94: the register row, the §7.3 table row and paragraph;
- `ragnart/url_fetch.py` (`is_shortcut_target`, `last_path_segment`, the shared shortcut check of `read_url_shortcut`);
- `ragnart/notebook.py` (`add` and `_check_add_arguments`, the `url` route: exclusive with `--origin` and `--page-url`,
  admitted without a crawl root, its external origin);
- `ragnart/cli.py` (`ragnart add --url <link> [--name <file>.url]`, `_add_url`, `_url_resource_name`);
- the skill (`skills/ragnart/SKILL.md`), `docs/RAGNART-workflows.md` (the command table), `docs/Open-issues.md` (the
  in-notebook `add --origin` gap found while reading D90, logged and not built);
- tests: `tests/test_url_fetch.py`, `tests/test_notebook_add.py`, `tests/test_cli_add_url.py`.
Built: `504d7b9`. Not built: D90's in-notebook `add --origin` without a file, which fetches nothing
(`docs/Open-issues.md`). Not deployed: the code is on the worktree branch `add-url`, not merged into `main`.

### NB — Notebook thread (open-ended)

**Entry criteria.** v0.4a's Definition of done met, and the checkpoint above held.

**Work items.** Each is reviewed at the checkpoint before it is built.
-  NB-1. Marker guards (design §4.5, D29). First part built (2026-12-08, `b7c8466`): a registered project whose marker
  is
  malformed or unreadable keeps its last good record; one whose marker is missing is tombstoned (`missing_since`, set by
  `POST /v1/projects/missing`) and removed after the 24-hour grace period; the registered path keeps a duplicated id.
- **NB-2. Rename detection** (design §4.5, "Moving a ragnart project"): a project folder renamed or moved on the same
  ingestion host is found by the next sync by its `id`, and its `projects` row takes the new path. Keys are
  project-relative
  (`ragnart://<id>/<path>`), so a folder move rewrites no key and re-embeds nothing. Built in NB-B4 (2026-12-08,
  `b7c8466`)
  with `ragnart mv`: a file, or the folder (move plus its commit).
- NB-3. Dropped (D81): `ragnart repair <path>`, which would re-register a folder moved by hand to a place no
  registration or walk covers (design §4.5). D81 (NB-B4 session, 2026-12-07): no separate `repair` verb — the first `commit` in a moved folder re-registers it (`mv` = move + that commit + NB-2's locator rewrite); NB-1's tombstone covers the gap.
- NB-4. Dropped (D83). References (design §4.5): no `.reference` file, no `project_references` writes, no `session_id`
  index. The `scope` key of `project.toml` carries extra scope terms instead (design §8.8).
- NB-5. Dropped (D83). The `item` reference kind (design §4.5, D59, P2): a file of another registry is refused, and
  nothing is referenced.
- NB-6. One turn, one place (design §4.2): the Claude Code connector indexes each turn once, by its message
  id, so a forked session's copied turns are not indexed again. It changes the chunks of forked sessions,
  so the bench gate (§4) applies to it as to any change of what is indexed. The OpenCode equivalent is
  not verified. Done (2026-12-07, `38c6b08`): built for Claude Code sessions; OpenCode sessions are not deduplicated.
- NB-7. The session's current project (design §4.5, §7.3): recorded by the
  session's reference in the project, marked `working = true`; found by the
  hook by location or by a local lookup of the working reference to the
  session's id among the host's registered project folders. Set once, never changed. No separate database of session state:
  a change of scope or grounding lasts for the conversation only. NB-B6 drops the `.reference` file and `--working` flag of this design: membership follows from where the session's transcript is filed (the notebook's project folder after `/cd`), and the skill's notebook-entry step only sets the session's notebook mode. Done (2026-12-08, `838cb5c`, `2003000`): membership is the session's folder (`workspace.project_dir`, which follows `/cd`); no `.reference` file, no `--working` flag, no CwdChanged hook.
- NB-8. Creation from inside a session (design §7.3): the skill checks the gate (no
  current project), runs `ragnart init`, makes the new project current with
  scope `project` and the project's default grounding, and adds the session.
  After `init` the session's shell moves into the project folder with a
  persistent `cd` and stays there (only `init` runs in a subshell); the CLI
  has no option naming another project. Relocation (design §7.3): the skill
  spawns a fork of the creating session in the project folder and tells the
  operator to `/exit`, then `cd <folder> && claude --resume <id>`. The fork
  is filed in the project folder and the hook adds it as a working session
  (verified). The Claude Code connector indexes a turn once, by its message
  id, so a fork's copied turns are not indexed again (design §4.2). The
  switch stays the operator's: the skill words the instruction for its client
  (terminal command, or the desktop app's equivalent). The desktop apps and
  OpenCode are open (design §13.3). `ragnart add session:current`
  resolves the running session's id from the harness, specific to each:
  Claude Code reads `CLAUDE_CODE_SESSION_ID`, OpenCode `OPENCODE_SESSION_ID`
  (design §4.5). The OpenCode variable is undocumented: check it at every
  OpenCode upgrade, and once from a live OpenCode session in this version's
  test. NB-B6 (2026-12-07): the primary move-in route is `/cd <dir>` after `init`, followed by the skill's own notebook-entry step, since the SessionStart hook does not fire on `/cd`; the fork-and-resume sequence above is the fallback for a client without `/cd`. `init` takes `--dir <dir>`, required; the skill asks the operator for the directory and never picks one itself. Done (2026-12-08, `838cb5c`, `2003000`): `init --dir` is required; move-in is the operator's `/cd`, then the skill's entry step (`session-start.sh --client claude-code`); no CwdChanged hook, since `/cd` fires none.
- NB-9. Opening an existing ragnart project from inside a session (design §7.3):
  `/ragnart open <path>`, by path with no registry lookup, the creation sequence without `init`, behind the
  same gate; only a project on a source of the session's own host. Done (2026-12-08, `838cb5c`, `2003000`): built by path, not by name.
- NB-10. `add` and `commit`, completed (design §7.3). Done (2026-12-08, `7c0042f`, NB-B7): `add` takes a file from the
  project's own `inbox/` (keep) and from `.ragnart/dropped/` (restore), with its provenance; `note` and `drop` commit.
  Not built: the move of a file from `collateral/` into `resources/` (the D80 loop). The generation number that `add`
  waits on is NB-11.
- NB-11. The remaining concurrency rules (design §10.6). Done (2026-12-08, `7c0042f`, NB-B7): R4 (the commit
  generation in `index.json`, and the `add` that waits up to 60 seconds for a commit covering its files), R8 and R9 (the
  keep, restore and gc moves under the commit lock). R5 is built in its reduced form (a `commit` exits 75 at once).
  R10 is moot (D83); R12 was built in NB-1's first part. Not built: the priority lane of an interactive submission.
- NB-12. The rest of the `ragnart` CLI, built on the git mapping (`docs/RAGNART-design.md` §1.2). Built in NB-B4
  (2026-12-08, `b7c8466`): `init --from`, `mv` (a file, or a ragnart project's folder), `rm` (appends a pattern to the
  `.ragignore` beside the file; never deletes a file), and `fsck` (report only, six checks). `repair` is dropped (no
  repair
  verb, D81): the first `commit` in a moved folder re-registers it. Not built: `diff`,
  `expect`, `calibrate`, `grant`, `revoke`, `transfer`, and the metadata listing (`ls` with type and time filters). The
  split: `capture`, `drop`, `note` and `gc` are built in NB-B7 (2026-12-08, `7c0042f`); `expect` and `calibrate` to NB-B9; `grant`, `revoke` and
  `transfer` to CF-5. NB-13 is out of NB-B4 (D81, 2026-12-07): watched, not batched, until a second source holds
  notebooks.
- NB-13. `ragnart mv` of a ragnart project to another source (design §4.5): copy,
  verify, release the old home, claim the new one; the registry rewrites the
  `source_id` of the managed files' chunks, the fifth request of the
  ingestion API (design §2.3), added to the v0.3 API in this version. Out of NB-B4 (D81, 2026-12-07): watched, not batched, until a second source holds notebooks.
- NB-14. Done (2026-12-08, `7c0042f`): `inbox/` as the Transient cache (design §7.5). Files only, not indexed, 30-day
  expiry (`inbox_expiry_days`), `drop` into `.ragnart/dropped/` with a 7-day grace, and `gc` at every commit and as its
  own verb. `gc` is not part of the ingestion run.
- NB-15. Done (2026-12-08, `7c0042f`): capture (design §7.3). `ragnart capture <url>` fetches the page itself (http and
  https; HTML converted to Markdown by the CPU-pinned docling converter; a PDF or a text file kept as it is) and writes
  it to `inbox/`, with its origin in the sidecar `.ragnart/inbox/<name>.json`: no label and no provenance entry. The
  Claude Code capture hook (`PostToolUse` on `WebFetch`, `skills/ragnart/hooks/capture-hook.sh`) runs it detached when
  the notebook's `capture` is on. The skill instructs the model to do every web search and fetch with the harness's
  tools, never `curl` or a shell command. Not built: the OpenCode plugin.
- NB-16. Done (2026-12-08, `7c0042f`): keep and note (design §7.3). Keep is `ragnart add inbox/<item>`: the item moves to
  `resources/` under a fresh label, with its origin, and is committed. Restore is `add .ragnart/dropped/<item>` within
  the grace period. `ragnart note <file|->` saves a Markdown note in `resources/` with origin kind `note`, and commits.
- NB-17. Collateral (design §7.3): Markdown written by the agent's own file tools
  into `collateral/`, then committed; a presentation or chart sits beside its
  Markdown source. The model lists `sources:` in the front matter; the first
  commit records their content hashes in `.ragnart/provenance/`, and later
  commits and `status` report stale collateral. The inbox items it lists are
  kept. Working files stay out of `collateral/`. Superseded by D67/D79 (2026-12-02 and 2026-12-07): collateral staleness and coverage work from citation links and the `Coverage:` line, not from a `sources:` front-matter list, which is dropped.
- NB-18. The `/ragnart` skill, completed, for Claude Code and OpenCode: the action
  vocabulary and the capture policy (design §7.3), scope (including `web`,
  resolved by the skill through the harness's tools) and grounding knobs with
  defaults at three levels (design §8.2), the status line and the "no good hits
  in this scope" stop on every answer that used retrieval, verbose translation
  of natural-language requests. A `ragnart search` verb only if the template
  proves unreliable. `/rag` becomes an alias (design §8.9). NB-B6 (2026-12-07, D77): `/ragnart scope` is dropped (no purpose beyond the explicit `/ragnart search @<registry>` and the open-grounding side chat); the `/rag` alias line is dropped (§8.9 retired `/rag`); `/ragnart source` is item NB-20, deferred. Done (2026-12-08, `838cb5c`, `2003000`; the skill text is in the commit that follows them).
- NB-19. Session-start hook and harness status line (design §7.4): the session's
  current project from its working reference, or, for a session started in a project
  folder, that project made current and the session added to it; and the
  project name, scope, grounding and a capped listing in every session. On a
  resume or a compaction the hook restores the context: the current project,
  the project folder (the skill moves the shell back into it after a resume),
  the project's default scope and grounding, and a short block of the
  librarian rules (design §7.4). NB-B6 (D77): after a resume, the hook finds the notebook by location (the cwd) only, with no registry lookup; a session whose notebook cannot be decided from its location fails loudly, named on the status line and by `/ragnart status`, rather than guessed. Done (2026-12-08, `838cb5c`, `2003000`): the hook's Claude Code entry mode and registry-mode resume block; the status line reads the folder from `workspace.project_dir`; no CwdChanged registration, since `/cd` fires none.
- NB-20. The client's default source (design §8.2): a setting of the `/ragnart`
  skill, shown by `/ragnart status` and changed by `/ragnart source`. The
  skill completes a bare path term with it and shows the completed term. Deferred by the N checkpoint (NB-B6, 2026-12-07, D77).
- NB-21. Retrieval calibration (design §9.2, §9.3): `type_weights` (including
  `collateral` and the session types; they change order only) and the fetch
  sizes as knobs at three levels; the labelled set — a plain file of queries
  with the sources they should return and of questions that should end in
  "no good hits" — started from real use and grown with `/ragnart expect`;
  `ragnart calibrate`, which finds `min_relevance` and sweeps nothing else. Deferred by the operator (2026-12-08): the
  labelled set must come from real use, and `type_weights` has no place in the §9.1 shaping order yet, which is a design
  decision (Open issues, "Retrieval calibration (NB-21) waits for a labelled set from real use").
- NB-22. Done (2026-12-08, `3c7ef3c`): `ask` for a notebook from a session outside it. `ragnart where <name> [@<registry>]`
  resolves the name through the registry's `/v1/projects` and prints the labelled lines of `ragnart where` plus the
  notebook's grounding when its folder is on this host, else says it is not on this host; `ragnart collateral show
  --notebook <name>` resolves it on this host's registry and refuses when the folder is not local. Skill: `/ragnart ask
  --notebook <name> <question>` runs the same ask with that notebook's registry and grounding (strict search only when
  the folder is not local), and the session's own mode and grounding are left as they are.

**Built during the N0 pilot.** Parts of three items were built during the first pilot run
(`docs/v0--Implementation-log.md`, "N0 -- first pilot run"). What is left of each is in the batches below.
- NB-17: the collateral format and its check, drafts, `ragnart promote` (a one-off copy) and collateral freshness
  (D67, D69, amended by D79). Dropped, not deferred: `sources:` in the front matter (D79). Tentative, to be tested: a
  deck or chart as collateral with a primary copy (D80). The citation-target change (D78) is built in NB-B5 (2026-12-08).
- NB-18: implicit RAGNART mode, `/ragnart grounding` and `/ragnart exit` (D64, D68), and the skill under OpenCode
  (D71). Dropped, not deferred: `/ragnart scope` and the `/rag` alias line (D77). Deferred: `/ragnart source` (NB-20).
  Not built: the persistence of the registry search workflow.
- NB-19: the SessionStart hook, the status line, the notebook-local permissions and the octmux badge (D68, D70, D71).
  Decided (D77): after a resume, the current project is found by location only, with no registry lookup, and a session
  whose notebook cannot be decided from its location fails loudly rather than being guessed. Not built: the restore
  after a resume.

**N batches.** The remaining N items and the items of `docs/Open-issues.md` grouped into batches. A batch is one
session, or a short run of sessions, with one review and one merge. The batches marked *design first* start with a
design discussion with the operator. The other batches have a clear fix and need no discussion. An Open-issues item is
cited by its title.

| Batch | Scope | NB items | `docs/Open-issues.md` items | When |
|---|---|---|---|---|
| NB-B1 Notebook integrity, docs and output | One session in three parts: (a) the guards that keep a notebook's registry record and files right; (b) the docs and skill text, with the §2 tests closed from the pilot's evidence; (c) the CLI's output, which is the same code as (a) | — | Still open after NB-B1: the two §2 items ("`ragnart collateral confirm` is denied by Claude Code's auto-mode permission check"; "An invoked skill may not pick up a changed `SKILL.md` within a running session"), and "`init` does not print the notebook's grounding and capture" (NB-8) | done (2026-12-03, `b86a84c`) |
| NB-B6a Config pointer | The configuration lookup order and `ragnart --version`; built together with CF-6 (external origins) | A1 (`--config`, `RAGNART_CONFIG`, then the `~/.ragnart/` pointer; `--version`); registry step on every registry (parity, D63): the instance's installer writes the pointer | "No default `RAGNART_CONFIG` on a notebook's host" (decided: D75; closed) | done (2026-12-07, `b7ec2bc`) |
| NB-B4 Folder lifecycle | Copy (fork), move and rename of a notebook folder; no separate `repair` verb | NB-1 (its first part), NB-2, NB-12 (`init --from`, `mv`, `rm`, `fsck`) | — | done (2026-12-08, `b7c8466`); design D81 |
| NB-B5 Citations and collateral | What an answer and a collateral file can cite, and how a collateral's freshness follows its citations (D78, D79) | NB-17 (the rest), CF-7 (external origins shown, D72, D78) | "No supported way to ask a notebook which page URLs it holds" (the rest); "Detecting (re)ingestion of partial duplicates" (tentative, D80) | done (2026-12-08, `e1de365`); D80 deferred (Open issues) |
| NB-B6 Session and notebook | How a session finds, creates and opens its notebook (D77), and the skill's knobs | NB-7, NB-8, NB-9, NB-18 (the rest), NB-19 (the rest), NB-20 | — (the item "The registry search workflow's mode, `/ragnart grounding` and `/ragnart exit` are not built" closed with this batch, 2026-12-08) | done (2026-12-08, `838cb5c`, `2003000`); NB-20 deferred |
| NB-B10 Ask from outside | `ask` for a named notebook from a session outside it; the NB-B6 review's leftovers (the workflows command-table row for `where` names the host registry line; a blank line in `tests/test_cli_where_exempt.py`) | NB-22 | "`ask` for a notebook from a session outside it" (closed with this batch, 2026-12-08) | done (2026-12-08, `3c7ef3c`) |
| NB-B7 Inbox and capture | The Transient tier: inbox, capture, keep, note, drop | NB-10, NB-14, NB-15, NB-16, CF-8 (updates and duplicates by uri), NB-11 (R4, R5 reduced, R8, R9) | Closed with this batch (2026-12-08): "A recurring collateral refresh needs a live Claude Code session" (nothing left on RAGNART's side); "Updates and duplicates by uri"; "No way to ask whether a file is already a notebook's resource, by content"; "No path to add a meeting transcript (AYA) to a notebook" (the route and rendering belong to the external-systems recipes). "Detecting (re)ingestion of partial duplicates" is as-is: CF-8 is built (D84) | done (2026-12-08, `7c0042f`) |
| NB-B8 References | Sessions and other notebooks or registries as references | NB-4, NB-5 (dropped, D83), NB-6 (done 2026-12-07, `38c6b08`) | — | settled by D83 (2026-12-08): references dropped, the `scope` key is the one extra term list; nothing left |
| NB-B9 Calibration and concurrency | Retrieval knobs and the remaining concurrency rules | NB-11 (built in NB-B7, 2026-12-08, `7c0042f`), NB-21 | — | NB-21 deferred (2026-12-08): it needs a labelled set from real use (Open issues) |

**NB-B5 with CF-7 (2026-12-08, `e1de365`).** Built: D78 (the citation target is the local file, the origin after the link), D79
(`collateral show` has no coverage part; a collateral is stale only for a resource it cites, and the index records each
item's cited labels at `commit`), the Drafts row newest first, and CF-7's origin in
each chunk's metadata at `commit`. D80 (deck collateral, `--primary-copy`) is deferred until non-text resources are
handled better (Open issues, "Deck collateral with a primary copy (D80) waits for better handling of non-text
resources"), and "Detecting (re)ingestion of partial duplicates" (tentative) points there.

**Watched, not batched.** These items are taken up only when their trigger fires:
- the four D71 items (the badge on one host, the OpenCode server restart, the session record's `permissions`, a stray
  `CLAUDE_CODE_SESSION_ID`);
- "The notebook permissions template is broad: `mv` and `cp` can overwrite without asking";
- "Notebook sessions in Claude Code's auto mode: deliberate actions are blocked, not asked" (the user-level block);
- "Scheduled notebook refresh: a durable scheduled task is denied by auto mode", which is decided in the Claude
  Desktop Assistant project, not here.
- NB-13 (`ragnart mv` of a ragnart project to another source), watched until a second source holds notebooks (D81).

**Order.** Done: NB-B1, NB-B6a, CF-6 (with its fix), NB-6 (pulled forward from NB-B8), NB-B6 (all deployed on both
registries, main `00456d0`), then NB-B10 (`3c7ef3c`) and NB-B5 with CF-7 (2026-12-08, `e1de365`), NB-B4 (2026-12-08,
`b7c8466`) and NB-B8, settled by D83, then NB-B7 with CF-8 and NB-11 (2026-12-08, `7c0042f`), then CF-9 (built
2026-12-09, `0fed80d`; merged and deployed in the order of the deploy
rule). The N checkpoint
(2026-12-07) decided NB-B4, NB-B5 and NB-B6 by design (D77 to D83). Next: NB-21 when a labelled set exists (deferred by
the operator, 2026-12-08); CF-2 built as pipelines p2 and p3 (2026-12-09, D86, D87; both live on `aws` and `home`; the `home` migration of existing items runs until about 2026-12-11); CF-3 to CF-5 parked by the operator (2026-12-08, `docs/Open-issues.md`); NB-13 watched. The connector-based redesign (D90, on D89) is built (2026-12-11): declared connectors, submitted items at registry level, `add --origin` and `remove --origin` outside a notebook. CF-10 (D92) is built after CF-9, in batches B to G of its entry (`6b0482c`, `b5842c9`, `27c15a3`, `b3210ab`, `d0627d9`, `dfb81ca`, and the commit of batch G); it is not merged into `main`, so not deployed. CF-11 (D93, connector capabilities) is built after CF-10, as one batch (Built: `7b2c2ae`, see its entry); it is not merged into `main`, so not deployed. CF-12 (D94, `add --url`) is built after CF-11, as one batch; it is not merged into `main`, so not deployed.
Deploy rule for every batch: aws first, then home with the operator's confirmation; home runs its code from the
NAS checkout of `main`, so a batch that changes ingestion is merged into `main` only with home's timers stopped.

**Data migration & rollback.** None planned: v0.4a made the migration. The
inbox is plain files.

**Definition of done.**
- In a test project: pages fetched by the agent appear in the inbox listing
  with an expiry date and are not in the index; after "keep" and an operator
  "add", those items are returned by a `project + strict` search with
  citations; a dropped item is restored by a keep within the grace period and
  deleted by `gc` after it.
- A file placed into `resources/` by hand is counted as an uncommitted change
  by the status line.
- `ragnart add collateral/<file>` is refused: a collateral file does not become evidence again (D80).
- Ten adds in quick succession cost at most two commits, and each reports the
  outcome of its own files.
- A piece of collateral is returned as derived material, and the inbox items
  it lists are kept.
- The same flow works in Claude Code and OpenCode.
- Every answer shows the status line; scope changes happen only through the
  commands or a stated natural-language translation.
- A session that creates a ragnart project is added to it and has it as its
  current project; asked to create a second one, the skill refuses. A session
  started in a project folder is added to it and found at its scope; a session referenced explicitly from elsewhere is found too; neither
  is re-ingested.
- After the project folder is moved by hand and its first commit re-registers it, its sessions and its
  references still belong to it, and
  nothing is re-embedded. After `ragnart mv` to another source, the same holds.
- A `project.toml` made invalid leaves the ragnart project, its tags and its
  references unchanged and logs an error. A `project.toml` removed tombstones
  the ragnart project, and restoring it within the grace period clears the
  tombstone.
- A search at scope `project` covers a referenced ragnart project, and does not
  follow that project's own references.

**Risks.** Capture and the action vocabulary depend on the skill being followed;
nothing enforces them (design §8.1). Whether OpenCode loads skills from
`~/.claude/skills`, and whether it has an equivalent of the session-start hook,
is unverified (§8). The session mechanics depend on behaviour of Claude Code and
OpenCode that their documentation does not state, verified against single
versions (design §4.5, §7.3).

**Decisions to confirm at kickoff.** The outcome of the checkpoint, item by
item. The open items of `docs/RAGNART-design.md` §13.3 that this part depends
on: the write path for project actions from a host other than the ragnart
project's ingestion host; the desktop apps (Claude, OpenCode): how the operator
opens the fork and whether the agent can spawn it there; OpenCode relocation and
whether an OpenCode fork keeps each turn's message id (design §13.3). Whether
`ragnart capture <url>` fetches the page itself, as design §7.3 states, or
saves the harness's fetch tool's own output, as v0.4a's `add` does for a page
(§6 v0.4a, item 6). Verified at kickoff: §8 items 8 and 9.

### CF-4 — Kotaemon

**Goal.** Give RAGNART a browser UI that reads it through its own index
plugin, for asking across a project's sources with citations, without
driving the CLI.

**Entry criteria.** None strict for the stock-Kotaemon spike, which can be
done any time. The plugin needs v0.2's `scope` parameter and
`GET /v1/projects`, and v0.4a's `add`.

**Work items.**
- Spike (any time before this version, if useful): run stock Kotaemon
  against SoHoAI's `/proxy/v1`, confirm one chat turn works; change the
  default `admin` login immediately — LAN-only is not a reason to skip this.
- Write the index plugin: retriever over `GET /v1/search`, project picker
  from `GET /v1/projects` as the scope (sent as source-qualified path terms,
  design §8.8), project and `source_type` shown on
  each citation, librarian (strict) prompt by default (design §8.8). Registers
  through `KH_INDEX_TYPES`/`KH_INDICES` in `flowsettings.py`, modelled on
  Kotaemon's bundled GraphRAG index (`libs/ktem/ktem/index/file/graph`).
- Uploads become resources of the selected project: an operator add, which
  copies into `resources/` and commits (design §7.3, §7.4).
- Map the Kotaemon login to a principal and pass it on every call (§5, CF-4
  row). RAGNART still trusts the passed value until CF-5.
- Pin the Kotaemon version used; deploy as one container on a host beside the vector store, port
  7860 (the filesystem source mounted read-only if citation previews need source files).

**Data migration & rollback.** None — this version adds a client, not
state.

**Definition of done.**
- A question asked with a project selected cites only that project's
  sources.
- The top sources match `ragnart search` run with the same query and scope.
- A search issued from a given Kotaemon login returns only projects granted
  to that principal.

**Risks.** Kotaemon's base-class interface for custom index types is
thinly documented (unverified) — the plugin may need more reverse-engineering
than estimated. Version drift on every
Kotaemon upgrade, since the plugin depends on internal classes. Whether
Docker is installed on the Kotaemon host is unverified and blocks the container step
until checked.

**Decisions to confirm at kickoff.** Which Kotaemon version to pin; whether
the filesystem source's read-only mount for citation previews is needed from day one or can
be deferred.

**Estimated sessions.** 1.

### CF-5 — Tenancy & authentication

**Goal.** Make the principal non-spoofable, enforce grants, add grant
management, and validate the two desktop clients end to end.

**Entry criteria.** The `grants` table (in the store since v0.3)
and the `authorize()` seam exist;
v0.4/CF-4 give something worth protecting.

**Work items.**
- Per-client API tokens first; OIDC retained as an option, not required for
  this version's Definition of done — SoHoAI `docs/TODO.md` already lists
  Google OIDC as a plan with no code, and it can be picked up here instead
  of tokens if the operator prefers (decision to confirm at kickoff, not
  pre-decided).
- `authorize()` starts consulting the `grants` table instead of only the
  owner rule; `resolve_scope()`'s shape is unchanged, its `authorize()`
  calls now have teeth.
- `user`/principal is derived from the validated token, never from a
  request parameter the caller sets.
- Grant management (`read`, `admin`) through the CLI and API; groups from
  the token's groups claim (design §6.2–§6.4).
- Decide how sources enter the access model (design §13.3): whether access is
  also scoped by source, and how a source's secret relates to a person's
  token. A client token authenticates a reader; a source's secret authorises
  writes for one source. The two stay distinct.
- Validate OpenCode Desktop against an OpenCode server on the registry host
  (`<opencode server url>`) — confirm the skill and commands load there (not
  stated in OpenCode's docs).
- Validate Claude Desktop Code sessions, local and over SSH; confirm where
  their transcripts land relative to `claude_chats.roots` — unverified.

**Data migration & rollback.** None to vector data. This version is
additive application logic over tables that already exist from v0.2.
Rollback is a feature flag / config revert (disable token enforcement, fall
back to the owner-only rule), not a data rollback.

**Definition of done.**
- A request without a valid token is rejected, or mapped to an anonymous
  principal with no project access (operator's choice at kickoff, see §8).
- A second principal (for example, a `la-familia`-only token) sees only
  content it has been granted, not the full corpus.
- A group grant gives every member of the group access, and only them.
- OpenCode Desktop sessions and Claude Desktop Code sessions (local and
  SSH) both appear correctly in the Runtime tier after the next ingestion
  run.

**Risks.** This version turns an until-now-open system into an enforced
one — a bug here fails closed (locks someone out) or fails open (leaks
data); test both directions before calling it done. Desktop-app transcript
locations are unverified and may require a
short side investigation before the Runtime-tier check can be written.

**Decisions to confirm at kickoff.** Tokens vs OIDC (or both, tokens
first); whether an invalid/missing token means "rejected" (HTTP 401) or
"anonymous, no grants" — these are different failure modes; whether access
is scoped by source.

**Estimated sessions.** 1.

**lf-batch-1 (live fixes).** Five fixes found on the live registries, built together on the branch `lf-batch-1`
(`9537309`). LF-1: a draft is renamed within `drafts/` by `ragnart mv`, and a commit drops the target-time record of a
draft whose file is gone (D92(h)). LF-2: `ragnart init <name> --folder <path>` creates exactly the named folder (D32).
LF-3: the registry template has a complete `rag.scanner.include_extensions` block, and `load_config` refuses a
configuration without the key. LF-4: one built-in list of transient-file patterns is applied by every crawl and
notebook walker (D95). LF-5: one file-type table in the core, with `GET /v1/info` reporting the capability beside the
registry's policy, and `ragnart types` showing both (D96).

**lf-batch-2 (live fixes).** LF-7: `ragnart mv <notebook folder> --name <new>` renames a notebook (D2b), and the folder can move into a child of its own path in one commit; the project-memory hand step is printed only when the memory folder exists (D81). LF-9: the SharePoint and OneDrive link forms in the side repository's docs. Built on `lf-batch-2` (`7d307f5`).

**lf-batch-3 (live fixes).** LF-8, phases A to C: an external origin is `<connector>+<absolute URL>` (D97), for example `slack+https://...` or `aya+file:///...`; a plain http or https origin keeps its form. The core checks the composite form for `add --origin`, `--parent` and the origin verb, casefolds the host of a composite http origin, prints the openable URL in `ragnart ls-files --links` (and its `--json` form), and fsck check 7 reports an origin in the old form or one that cannot be opened. `ragnart origin <label>` adds, removes or makes primary one origin, under the commit lock, in the provenance only (D97). The principle is D97(h): every origin holds a location the operator can open, for every connector. The migration of existing origins is built (phase C): `ragnart migrate-origins` rewrites the provenance files of this host's notebooks, and `utils/rag_origin_migrate.py` the registry's payloads and store keys, both from a per-connector map, dry-run by default and under the commit or ingestion lock (D97(i)). Not built here: the side repository's per-system forms, fetchers and catalogue (phase D), and the runbook (phase E).

**lf-batch-4 (live fixes).** LF-13: `ragnart mv` never sweeps unrelated pending changes (D98). A move of a file, of the notebook folder or with `--name` refuses while `resources/` or `collateral/` holds a new, changed or vanished file outside the move, lists the paths and moves nothing; `--commit-all` lets those changes in with the move. A folder move or rename with no such change commits the record only. Built on `lf-batch-4` (`ad5a857`).

**lf-batch-5 (live fixes).** LF-14: a shared new URI is one target of the origin migration (D97(i)). An origin-only rewrite may share it: a notebook copy that holds several of the old forms keeps one origin (`merged`), and the registry skips a shared target only when two of its old URIs are submitted-item keys in one source. The registry's dry run totals the planned counts as "to apply". The map reader accepts an exact repeat of a pair and refuses an old URI mapped to two targets. LF-15: a part of another item has its container's openable URL plus a fragment as its origin, and its own name (D97(j)). Built on `lf-batch-5` (`f44c8ce`).

**lf-batch-6 (live fixes).** LF-16: fsck check 7 reports a resource that records no origin at all, and a path origin whose file is gone (D97(h)). A path origin (a file added from this host by `ragnart add <path>`) is the openable form of that file: `ls-files --links` gives its file URI. The origin verb records the first origin of a resource with no provenance file, takes `--parent` with `--add`, and sets the fields of a recorded external origin with `--update` (D97(f)). LF-6: the status-line renderer's jq filter named a parameter `$label`, which jq 1.6 (on Linux) rejects, so the renderer printed nothing on Linux; the filter parameter is renamed. The hash-race test now makes its edit longer on every call, so the size moves even when the mtime tick does not (Linux stamps files with a coarse clock). Built on `lf-batch-6` (`4a9bb96`).

**lf-batch-7 (live fixes).** LF-17: a completed item takes the registry's `chunk_count` into its index item (a completion with no count leaves none), so an empty completion (a `.url` whose target yields no text, such as a page rendered by script) is `indexed` with 0 chunks (D92(i)). fsck check 6 counts the indexed items whose chunk count is not 0, which matches the registry's item count, so the empty item is no longer a false mismatch; `ragnart status` shows it as `indexed (empty: no text was extracted)`. The status line's Resources row shows them as `indexed: N (M empty: no text was extracted)`. Built on `lf-batch-7` (`31b179c`).

**lf-21 (hot fix).** The chunking guard and the data-URI drop (design §5.3). Every tokenizer encode goes through `_encode`, which cuts a non-whitespace run longer than 1,000 characters into pieces before encoding, so a long run of letters can no longer stall the intake worker in tiktoken's byte-pair encoding. A base64 data URI in an HTML document or a fetched URL is replaced by a placeholder before chunking. Built on `lf-21` (`26d71a8`), off `main` 2e431a7.

**lf-11 (live fixes).** LF-11: a session verifies a notebook's sources. The `/ragnart` skill's "Verify the notebook's sources" procedure, triggered by the operator's request to verify or check the sources or links, checks each origin of each resource read-only, by the means its host gives (a web page with the harness's web tool, a `file://` path by existence, a connector origin by its add-on's verify recipe), and reports one table: live, moved, gone, no access or not checkable. It writes nothing: a moved origin's `ragnart origin` is proposed, and run only on the operator's say-so; a check is recorded only when the operator asks (D97(k)). The add-ons of each host hold the per-system checks. No core code. Built on `lf-11` (`45dcaf1`), off `main` 18f912e.

**lf-24 (live fixes).** LF-24: a meeting record is ingested and used like a document. The core `/ragnart` skill's ask procedure reads a meeting record's file in full from `resources/` when the question names a meeting or conversation, or when a hit or the resource list shows one relevant, and answers from it under `strict`, citing it with the line times as locators (a meeting record is recognised by its front matter: a start and an end time with a transcript-style body, and an add-on's own system marker). Search is unchanged (D79). The side repository's add-on and its meeting recipe find a meeting by its date or title through the system's listing, with no id from the operator, and handle a live meeting. Built on `lf-24` (`102137c`), off `main` 06824ac.

**lf-25 (live fixes).** LF-25: a notebook's `/ragnart ask` reads what the strict search ranks first, so a low verdict does not lose the answer. The search locates the material; the candidates (the distinct notebook resources behind the results, good or not, in rank order, and collateral not already printed) are read in full, or in the sections around their hits, within a budget of 4 files and about 40,000 tokens. The good hits stay the strongest evidence and are cited directly. A meeting record that a question names is read first, in full, which folds LF-24 into the same rule. The evidence line names each resource read and each good hit (`via`). The registry's verdict decides which hits are good, not which resources may be read (D79). Registry-wide search is unchanged. Skill and documentation only, no code. Built on `lf-25` (`1c2c2b2`), off `main` 7990daf.

**lf-27 (live fixes).** LF-27: a notebook's `/ragnart ask` plans, locates, reads and combines. The skill classifies the question first, as single-hop or as enumeration and multi-hop. It prints a plan line, then runs the strict search and reads as LF-25 does, with a resource the question names read first whatever its rank (this general rule replaces the meeting-specific one). An enumeration or multi-hop question runs a second hop: one strict search per entity, and reads around the hits and the entity's name, at most two hops. When those reads exceed their budget, up to 12 worker subagents, launched in the background, return cited extracts, and the main agent alone writes the answer. Progress and plan lines are printed as the steps run, and the status line is the first line of the final answer; narrowing needs no permission, widening stays the operator's. The search side gains a `label:` scope term (`ragnart/scope.py`), which narrows a search to one resource within a notebook. The one-off `ask --notebook` gets the plan and the searched hops; its reads need a listing of the named notebook's files, which is not built (LF-26 stays queued). The design is D99; D79 keeps the collateral, coverage and staleness rules. Skill, documentation and the `label:` term only; the stage helper and the status-line renderer are unchanged. Built on `lf-27` (this commit), off `main` 1acaa9d.

**lf-29 (live fixes).** LF-29: a commit submits a resources/ `.url` only when its rule says so, as it submits every other file: when it is new, changed, or missing from the registry, or its last submission is pending or failed, and a refused one when its pointer changes. A commit that re-adds files no longer re-submits every `.url` and so does not re-fetch the targets of unchanged links. `ragnart commit --refresh` resubmits every `.url`, so the registry checks each target again; `add` and a partial commit never refresh. A `.url` that a commit does not submit keeps its last observed target time, version and `observed_at` (D92(d), D92(e)). The skill's resource refresh and the workflow guide use `commit --refresh`. Built on `lf-29`, off `main` 51255de.

**lf-30 (live fixes).** Cached and non-cached notebook resources (D100). Points 1, 2 and 4 are built, and point 3 is built as its flag only; point 5 and the split of multi-part origins are the next session's. Every origin is fetched on the client through one helper (`ragnart/origin_fetch.py`): `ragnart capture` stores the connector's raw output (an HTML page stays `.html`, with no conversion and no front matter) and honours the `web_connector` hosts and `exclude_hosts`; `ragnart add --non-cached` writes a `resources/<name>.ptr` pointer per origin in place of a copy; `ragnart commit` fetches the pointers, and `commit --refresh` re-fetches each cached resource with a refresh URI and each pointer. A failed fetch keeps the last copy and reports the resource as `missing` (exit 1) or `stale` (exit 0). Every connector carries a `multi_part` flag, declared, validated and shown by `ragnart capabilities`, and a multi-part fetch is refused until the split is built. The built-in `file` connector fetches `file://` origins. The next session has two items, in `docs/Open-issues.md` §3: moving the existing `.url` fetch to the client (point 5, which reverses the registry-side notebook fetch and changes LF-29), and splitting multi-part origins into fragment resources (point 3). The `ragnart cache <label> on|off` switch verb is not built (decision C). Built in session 20261219T032600Z-94120, not yet committed.

**lf-31 (live fixes).** LF-31: a picture the vision server could not describe, because it could not be reached or timed out, requeues the item once instead of indexing it without the description (D101). On the last attempt the item is indexed as D86 says, with one warning line that counts the pictures left undescribed and those without OCR text, which get no chunk. Found on the aws registry: a mail resource's picture whose description timed out and which had no OCR text was dropped, and the item was recorded completed. Log: `docs/v0--Implementation-log.md`, lf-31.

**lf-32 (live fixes).** LF-32: a declared connector owns its composite schemes from its type (D102). `<type>+http`, `<type>+https` and `<type>+file` need no listing: `schemes` holds bare schemes, and a composite listed there is refused at config load, the refusal naming the reason. The type pattern has no `_`, a built-in name is refused as a built-in, and an entry needs neither `schemes` nor `hosts`. Every claim and every accepted origin reads one accessor (`owned_schemes`, `ragnart/connector_decl.py`), and the composite parsing moved to `ragnart/connector_scheme.py`. A registry-level add checks the key its fetch returns after that one fetch: a key another connector owns is refused, naming both, and nothing is sent; the refusal before the fetch for a hosts-only connector is withdrawn. The composite prefix must name the system that owns the item, never its kind, and a listed composite could name another owner than the type (D97(a), D90). Deferred, logged in `docs/Open-issues.md` §3: the item kind, `multi_part` per kind, and the check that runs only after a fetch. The instance side (its configuration, its connector declaration, the rename of its composite origins and the migration) is in the instance's own repositories. Built in session 20261224T163750Z-47153, not yet committed.

## 7. Cross-cutting

### Operations

Each instance's hosts, addresses, paths and secrets locations are in its instance repository.

- Data root: the configured data root (§3 item 7;
  `docs/RAG-strategy.md` §1.3).
- Snapshots: `scripts/sqlite-qdrant-snapshot.sh`, run by the ingestion
  wrapper once per day, writes `<collection>-*.snapshot`, `rag_state-*.db` and
  `store-*.db` files with the same timestamp to
  `qdrant-snapshots/documents/`; 7 triples are kept. Qdrant's own
  `snapshots_path` is the vector store host's local disk and holds a snapshot only while it
  is being downloaded. Policy and triple consistency: `docs/RAG-strategy.md`
  §9.1.
- Recovery: `docs/RAG-strategy.md` §9.3 (full) and §9.4 (state-DB-only).
- Ingestion side on the registry host: `ragnart-ingest.timer` (01:00, 07:00, 13:00, 19:00) starts `ragnart-ingest.service`, which runs
  `scripts/ragnart-ingest-run.sh` under the NAS-ingestion lock (`rag.nas_ingest.lock`, `rag-nas-ingest.lock` in the data root):
  `utils/rag_sync_nfs.py` (poll, scan, plan, reconcile, submit), the WAL checkpoints of `rag_state.db` and
  `store.db`, and the daily snapshot. The sync submits to `http://127.0.0.1:8101` with the secret of each source
  from `rag.nas_ingest.secrets`; the plaintext secrets are in `<secrets dir>/<source-id>` (directory 0700,
  files 0600). The service exits 75 when the lock is held, and systemd counts that as success. The sync exits 1 when a
  guard refuses a deletion, which marks the unit failed. `--dry-run` reads the live registry and sends nothing. The intake
  worker drains the requests, so a change appears in search after the next intake run (every minute).
- Rebuild of a lost `rag_state.db`: `python utils/rag_sync_nfs.py --rebuild-from-registry` (add `--state-db <path>` to write a
  scratch file). It reads the registry's listings, hashes each file of the filesystem sources and re-renders each Claude Code session.
- Registry services on the registry host: `ragnart-ingest-api.service` (`uvicorn ragnart.ingest_api:app`, port 8101) and
  `ragnart-intake.timer`, which starts `ragnart-intake.service` (`python -m ragnart.intake_worker`) every
  minute, with three workers. The intake service exits 75 when the index lock is held, and systemd counts that as success.
  The registry's units are installed from its private instance repository (D60), whose installer copies the three
  registry units and enables none of them.
- Endpoint host (a Mac): the package is installed into a Python venv with
  `pip install --no-deps` from a wheel, and does not run from a shared checkout. Its files are
  `~/.ragnart/endpoint.yaml`, the state database `~/.ragnart/state.db` and the logs in `~/.ragnart/logs/`. A
  vanished item is deleted once it has been missing for `grace_hours` (24 by default). macOS charges Local
  Network access to the app that connects, so the runner is started through a small launcher app. On the Mac,
  `example/source/ragnart-ingest-app/build.sh` builds `~/Applications/RAGNART Ingest.app` (`--replace` rebuilds
  it); the first network use shows a "RAGNART Ingest" prompt, which the operator approves at the Mac, and a
  rebuild with a new signature may ask again. The LaunchAgent `com.ragnart.ingest`
  (`example/source/com.ragnart.ingest.plist`, copied to `~/Library/LaunchAgents/` and bootstrapped) runs the app's
  `ragnart-ingest run --config ~/.ragnart/endpoint.yaml`, which runs `python -m ragnart.endpoint run`, every 6
  hours (`StartInterval` 21600), and does not run at load. Each request carries `User-Agent: <agent>/<version>
  (source <id>)`, with agent `ragnart-endpoint` (an endpoint host) or `ragnart-nas-ingest` (the registry's ingestion run); the ingestion API
  logs one line per accepted write with it. A run that cannot reach the registry logs one line,
  without a traceback.
- Journal identifiers of the units on the registry host equal the unit names without `.service`
  (`SyslogIdentifier`): `ragnart-search`, `ragnart-ingest-api`, `ragnart-intake`, `ragnart-ingest`,
  `ragnart-opencode-backup`; `journalctl -t <identifier>` and `journalctl -u <unit>.service` both select them.
- Secrets per source: the store keeps only the SHA-256 of each source's secret (`secret_hash`).
  The plaintext is written once, at registration or at rotation (`--rotate-secret`), by
  `utils/rag_source_register.py --apply --secret-out <path>` (mode 0600, never printed), and lives only on the source's host:
  `~/.ragnart/secrets/<source-id>` on an endpoint host, `<secrets dir>/<source-id>` on the registry host.
- Removing one source's items: `utils/rag_source_remove.py --source <id>` deletes its points, intake rows and
  spool files. It is a dry run by default, takes the ingestion lock on `--apply`, keeps the source's store row
  and secret hash, and refuses a source that is the home of at least one project in the store unless `--allow-projects-source` is given.
- The collection name and its alias are unchanged
  across every version (§4).

### Docs & git discipline

- On a checkout over NFS, a non-fast-forward `git merge` or `cherry-pick` can fail with "stash failed" or "local
  changes would be overwritten" on a clean tree, because the index's stat data goes stale. Run
  `git -c core.trustctime=false -c core.checkStat=minimal update-index --really-refresh`, then the same `-c` flags
  on the merge. Never bypass a hook with `--no-verify`.
- On the same checkout an empty `.git/index.lock` can be left behind with no git process running ("Unable to create
  ... index.lock: File exists"). Check that no git process runs (`pgrep -fl git`), then remove the file.
- Each version's session updates RAGNART's docs before its commit, per the
  operator's global git-discipline rule.
- `docs/v0--Implementation-log.md` is the session record: one entry per
  version session, naming the commit(s) and the Definition-of-done checks
  that passed. The v0.4b (registries) sessions are logged in
  `docs/v0--Implementation-log.md` under v0.4. The separate registries log (now absorbed here) was retired on 2026-11-29, when its entries moved back into the v0 log.
- This document is updated at the end of each version: the version's row in
  §9, and any affected text rewritten in place to the current plan.
- Descriptive docs (this plan, `README.md`, `docs/RAG-strategy.md`,
  `docs/RAG-troubleshoot.md`) describe the current state only; history lives
  in git, the implementation log and `docs/design-history.md`.
- `docs/RAG-strategy.md`, `docs/RAG-troubleshoot.md` and
  `docs/design-history.md` are the operator's own documents: ask before any
  content edit.

### Terms

The vocabulary is defined in `docs/RAGNART-design.md`: tiers (§7.1),
ingestion policies (§7.2), the project workflow (§7.3), scope and
grounding (§8.1). A ragnart project is a **project folder**, created by
`ragnart init <name>`. Its **managed folders** sit beside `.ragnart/`:
`inbox/` is the Transient cache, `resources/` holds the project's kept and
added material, and `collateral/` holds the documents produced from it.
`.ragnart/` holds state and metadata only: `project.toml`, `provenance/` and
`dropped/`. A **resource** is a copy in `resources/` or `collateral/`. A session's **current project** is the one
ragnart project it works in (`docs/RAGNART-design.md` §4.5).

Every other file of a project folder is external to the project and is
not indexed: the global crawl does not enter a project folder. "Reference" is the only word for a pointer from a ragnart
project to another ragnart project or to a session: "link" is not used for
it, and a symbolic link is a filesystem construct. A **commit** indexes the
content of a project's `resources/` and `collateral/` (`docs/RAGNART-design.md` §7.3).

A **connector** is a type of place RAGNART can read, or of item it receives by URI (D90). A **source** is one
configured instance of a connector, identified by `source_id`. **The registry** is
the pipeline, the index and the search API. The **ingestion side** is an
ingestion host with its sources and its state database. The registry's
**store** holds the sources and the published ragnart project records
(`docs/RAGNART-design.md` §2.3, §4.7, §4.8). In the names `source_path`,
`source_type`, `source_links` and `max_hits_per_source`, "source" refers to an
item: `source_path` is the item's key within its source.

### Future work (unscheduled)

- **Secrets over plain HTTP.** An endpoint runner sends its secret to a fixed registry address
  on whatever network its host is on; on a foreign network with a host at that address the endpoint host's
  secrets could be exposed. After such exposure, rotate them
  (`utils/rag_source_register.py --rotate-secret`). TLS with a pinned registry certificate is the fix (CF-5).

Pipeline and tooling items with no version assigned. Version rule (§2): a
results-changing change of parsing, admission or chunking, or a different
embedding model, is a new pipeline version; fixes and improvements stay `p1`.
A change to retrieval is not a pipeline change: it is gated by the labelled
set (`docs/RAGNART-design.md` §5.5, §9.3).

- **Size chunks in bge-m3 tokens.** Removes the residual rejection of
  over-length chunks by Ollama (`docs/RAGNART-design.md` §5.6). Changes chunk
  boundaries and therefore search results: candidate for the next pipeline
  version, not `p1`.
- **Real page, slide and cell numbers.** `page` is always `0` (`ragnart/schema.py`
  `FIELD_PAGE`; `docs/RAGNART-design.md` §4.4, §5.4), so it carries no
  information. `p1` improvement; applies to newly ingested items.
- **Secret and credential filter before embedding.** Credentials in files and
  sessions are embedded and returned today (`docs/RAGNART-design.md` §13.4).
  `p1` improvement: it changes which items are indexed, not how they are
  embedded or ranked.
- **`rag.hybrid.rrf_k: 60` in `ragnart.yaml` is read by no code.** Fusion uses
  Qdrant's built-in RRF constant, which the fused scores show is k = 2
  (`docs/RAG-strategy.md` §6.1), so the file's 60 does not describe the
  behaviour. Remove the key: `p1` improvement, no result change. Wiring it at
  any value other than the built-in one changes fused ranking: a change to
  retrieval, gated by the labelled set.
- **`utils/rag_status.py --watch` does not track progress.** It read the log format of the ingestion daemon, which is
  gone; the NAS run logs a different format. Tooling only.
- **The rule for a NULL `chunk_count` differs between the NAS reconciliation and the Mac runner.** The NAS side sends
  such a completed row again; the Mac runner reads it as 0 chunks and leaves it alone. Unreachable today:
  no completed row has a NULL `chunk_count`.
- **Rebuilding `rag_state.db` from the registry is slow and large.** On a registry host it can take minutes and several GB
  of memory, because it hashes every file of the filesystem sources. It is a recovery path, not a routine one.
- **The ingestion API writes `store.db` without a lock.** The restore triple is therefore weaker for the store
  than for `rag_state.db` and Qdrant (design §10.3).
- **Content hashes of NAS Claude Code sessions.** The registry's store records the md5 of what it received. Existing NAS
  Claude Code points keep the md5 of the `.jsonl` file as `content_hash` until their session is submitted again; a
  session submitted again carries the md5 of the rendered text. A rebuild accepts either.
- **OpenCode points carry `content_hash` null or no `content_hash` key.** An OpenCode session submitted again carries
  `content_hash` null, and older points lack the key. Qdrant filters and indexes treat the two alike.
- **Consolidate `utils/rag_purge_corrupt.py` into `utils/rag_purge_rescan.py`.**
  The two tools overlap in purpose. Tooling only; not a pipeline change.
- **Configurable docling device.** `rag.docling.device: cpu | cuda` in
  `ragnart.yaml` (default `cpu`), optionally overridden by an environment
  variable for a single manual run. `_build_converter()` in `ragnart/ingest.py`
  hard-codes `AcceleratorDevice.CPU` for PDF, DOCX and PPTX. The default stays
  CPU: a registry host's GPU may share its memory with a chat LLM,
  the reranker and Ollama bge-m3. A docling converter needs
  about 1–3 GB per worker, and docling holding GPU memory can push an Ollama model
  reload onto CPU or make it fail. `cuda` is for an operator-chosen backlog run
  at a quiet time, for example after unloading the chat model. No automatic
  GPU-first with CPU fallback: considered and not planned (complexity, VRAM
  contention with Ollama, device-dependent parse differences). This is not a
  pipeline version change: same models, speed only. GPU and CPU inference can
  differ slightly, so before adopting it, time one book on GPU and on CPU and
  compare the two texts; a registry without CUDA (macOS) stays on `cpu`, so a
  `cuda` registry may parse a file slightly differently from its peers.
  The device moves the layout, table, OCR and picture-classification models
  only. It does not change host memory, which D88 bounds whichever device is chosen: conversions run in supervised
  child processes under a memory budget, and a large PDF or PPTX that does not fit is split into page windows
  (`docs/RAGNART-design.md` §14, D88).

## 8. Open decisions and parameters to confirm

| # | Item | Suggested default | Confirm at |
| --- | --- | --- | --- |
| 1 | Transient expiry | 30 days | settled |
| 2 | Grace period before purging missing Archive sources | 24 hours | settled |
| 3 | Missing-sources threshold that aborts a sync | 10% | settled |
| 4 | RAGNART service port on the registry host | 8100 | settled |
| 5 | Token vs OIDC detail (format, issuer, storage) | per-client tokens first, OIDC optional later | CF-5 kickoff |
| 6 | Invalid/missing-token behaviour | not pre-decided — rejected (401) vs anonymous-no-grants | CF-5 kickoff |
| 7 | Docker on the Kotaemon host (for Kotaemon's container) | unverified — check before CF-4 kickoff | CF-4 kickoff |
| 8 | OpenCode skill loading from `~/.claude/skills` | verified live (v1 OpenCode parity, O0 and O1) | N kickoff |
| 9 | Claude Desktop Code session transcript location | unverified — needed for relocating a session in the desktop app (design §13.3) and before the Runtime-tier check can be written | N kickoff |
| 10 | Backfill batch size / pilot scope (one owner first?) | checkpoint every 100 items; pilot on one subtree first | settled |
| 11 | Notifications (channel, events: failed run, guard tripped, snapshot failed, reconciliation problems) | not scheduled; ntfy is a candidate | open |
| 12 | Corpus-hygiene policy: CSV and data files, size and chunk caps, mirrored trees | decided in fix-first item 0 (design §5.2, D6) | settled |
| 13 | Default `max_hits_per_source` | 3 | settled |
| 14 | OpenCode backup copies kept | 7 | settled |
| 15 | Scheduled sync scope | all configured roots in one run | settled |
| 16 | Source ids: the three registry sources (filesystem files, Claude Code sessions, OpenCode sessions) and the endpoint sources of session B1 | one id per registry source and per endpoint source, chosen by the instance (its instance repository lists them). A source id names one place that RAGNART reads. Pattern `[A-Za-z0-9][A-Za-z0-9-]*`: letters, digits and hyphens, no `_` and no `:`. Case is kept for storage and display; every comparison ignores case, so `CCC` and `ccc` are one source. Reserved, never source ids (compared without regard to case): `tag`, `name`, `all`, `project`, `web`, `none`, `global` | settled |
| 17 | Store: file name and place | `sqlite/registry.db` (now `sqlite/store.db`) in the data root, with its own schema version | settled |
| 18 | Whether access is scoped by source | open; part of the tenancy design | CF-5 kickoff |
| 19 | The ragnart project tables when they move to the store: rename `project_links` for references to ragnart projects and sessions, drop `source_links` and the `parent` and `mode` columns of `projects` | settled: `project_links` becomes `project_references` (`project_id`, `kind` `session` or `project`, `target_id`, `working`); `source_links` dropped; `parent`, `mode` and `inherit_access` dropped; `home_source_id` added to `projects`; `project_tags` and `grants` unchanged; the name-uniqueness index deferred to v0.4 | settled |
| 20 | Mechanism of an embedding model change: a second vector or a second collection, and the switch between them | open; needed only when a second embedding model is chosen | when needed |
| 21 | The provisions of `docs/RAGNART-design.md` §15.2: P1 (a format version in the files of a project folder), P3 (the origin of a copy recorded as an identity) and P5 (a principal on every search request, applied as a rule: no new path builds a filter or resolves a scope without it) are adopted. P4 is adopted in part: `id` reserved among the source ids and no `/` or `:` in a name, with the `id:` scope term itself not built until needed. P2 (the source in a session reference) is deferred to N, the first part that writes a session reference. P6 and P7 are already the design | adopted provisions recorded in `docs/RAGNART-design.md` §14 D43 to D46 | settled |
| 22 | OCR engine, to run on Linux and macOS | RapidOCR (onnxruntime), pinned in code (design D86) | settled |
| 23 | Pipeline-version rule for a new file type (design §13.3, §4.1, D8) | a version declares the file types it changes (`PIPELINE_CHANGED_TYPES`); re-submission is per item and touches only those (design D86, D30) | settled |

OpenCode/octmux parity (v1): `docs/v1--Implementation-plan.md` and `docs/v1--Implementation-log.md`.

## 9. Version status table

| Version | Status | Session(s) | Commit(s) |
| --- | --- | --- | --- |
| v0.1 Spin-off | done | 1 | RAGNART: `e4de8a3` (import), `1d702fe` (adaptation), `796635f` (comparison tool, pins); SoHoAI: `95d5d0d` (removal, 307 stub) |
| v0.2 Nested | done | 5 | `c41c08c` (items 0-4), `b88d4a4` (item 5), `c4e5616` (session A), `8a0f6b3` (session B), `64472db` (session C phase 1), `c7c4999` (session C phase 2), `49e03de` (session C phase 3) |
| v0.3 Sources | done | 3 of 3 (A, B1, B2) | `969d741`, `ebfa3de` (session A); `d68634d` (session B1); `4e2d9df` (session B2) |
| v0.4a Project mode: the notebook loop | done | 2 of 2 (session 1: items 1, 9; session 2: items 2–8, 10–12) | `27f4184` (session 1); `7520fee` (session 2) |
| v0.4b Registries | done, closed 2026-11-29; both registries (home and aws) in production; merged into `main` on 2026-11-29: gate P1–P3 and P5 met; CF-1 is not a gate item | 4 (S1, S2, S3, S3b) | S1 `c06c243`; S1b `1dea36c`; S2 `7d4a5e8`, `bb179b5`, `df485f9`; S3 `efadc2f`, `0596dd9`, `cf27aad`, `211c5c3`, `e2af109`, `6f01b4b`; S3b `a4b0c83`, `08a2312`, `8214d48` |
| N Notebook working experience (open-ended) | open-ended; starts after the checkpoint of §6 v0.4, which sits between v0.4a and N | — | — |
| CF-1 Notebooks across registries | done: deployed on both registries on 2026-11-30; definition of done met, one check not covered (see the CF-1 block); ordinary F item on `main`; not a merge-gate item | 1 (build) | `b3c4633`, `7e3aba4`, `475f354` (on `beb6e03`), and the docs commits of 2026-11-30 |
| CF-2 OCR and images, with image description | done: p2 and p3 on both registries, migrations done (`aws` 2026-12-09, `home` 2026-12-12); open on `home`: the S1-home final bench and picture query | branch `multimodal-RAG` (E0, S1, p3), D88 | `1094ed3` (`main` fast-forwarded to the branch), `93b1242` (D101) |
| CF-3 Symlink hygiene report | planned | — | — |
| CF-4 Kotaemon | planned | — | — |
| CF-5 Tenancy & authentication | planned | — | — |
| CF-9 Core batch C (URI case, front matter, type-change update, orphan restore, `where --json`, pages by capture) | done (2026-12-09) | 1 (build) | `0fed80d` |

Each version's session updates its own row (`planned` → `in progress` →
`done`) and fills in the session count and commit hash(es) when it finishes.
