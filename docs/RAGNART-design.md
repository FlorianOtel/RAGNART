---
title: "RAGNART — Design"
created_at: 2026-11-13--23-55
created_by: Claude Code (Claude Opus 5.5)
updated_by: Claude Code (Claude Fable 5.2); Claude Code (Claude Haiku 5.5, 2026-11-15 -- §10.3 single-writer lock for every index writer, holder and fail-fast exit 75; §13.2 sync-lock item removed); Claude Code (Claude Haiku 5.5, 2026-11-15 -- v0.2 session A invariants); Claude Code (Claude Haiku 5.5, 2026-11-15 -- v0.2 session B: baseline data model; one item per session uuid (§14 D11, newest copy wins); ragnart project spelled out; §4.2 sentence restored after the one-item paragraph insert); Claude Code (Claude Haiku 5.5, 2026-11-16 -- v0.2 session C: built state for markers, attachment, moves, tombstones, plan-then-apply, scope API, /v1/projects, collapse and reconciliation; §14 D12 to D17; §4.5 marker-discovery wording says ragnart project); Claude Code (Claude Fable 5.2, 2026-11-16 -- multi-source design: connectors and sources, central and the ingestion side, the three stores, source-qualified scope terms; new §2.3, §4.7, §4.8; §14 D18 to D26; later versions renumbered for the new v0.3); Claude (Claude Fable 5.2, claude.ai design-review session with the operator, 2026-11-16 -- pipeline scope and the two kinds of version change §4.1, §5; four ingestion requests §2.3, §12; the notebook model, membership, references and marker guards §4.5; an add always copies §7.3; no ingestion mode §7.2, §7.4; the librarian's guarantee and the relevance verdict §8.1, §8.7, §9; open items §13.3; §14 D8, D10, D15, D19 amended, D27 to D31 added); Claude Code (Claude Opus 5.5, 2026-11-17 -- design discussion with the operator, the notebook model worked back from what to how: `ragnart init <name>`, managed folders beside `.ragnart/`, `.ragnart/` as state only, references by stable id with files as the exception, sessions referenced by the hook, exclusion rules out of managed folders, `add` and `commit`, registration, project-relative keys, `mv` and `repair`, concurrency §10.6; §14 D2, D2b, D3, D9, D10, D12, D15, D19, D21, D27, D28, D29 amended, D32 to D41 added; references are resources, the session's current project, creation from inside a session; the crawl does not enter a project folder, no implicit commit, hand-made markers; central renamed the hub, D42; `init` publishes the project record; projects addressed by unique name; corrections from an independent consistency review); Claude Code (Claude Opus 5.5, 2026-11-18 -- after `init` the session moves its shell into the project folder; relocating the session itself is an open item; how the agent searches, D31 amended; no separate session state, the working reference; `session:current`, settled for Claude Code and OpenCode; `/ragnart open`; the capture hook; writing collateral; resume and compaction; the web is a scope, scope and grounding not fully orthogonal; relocation tested: spawn in the project folder, operator resumes it; fork verified, one turn one place; the switch stays the operator's instruction, worded per client); Claude Code (Claude Haiku 5.5, 2026-11-18 -- v0.3 session A: source ids and the connector contract, the hub registry and its reshaped project tables, `source_id` and `pipeline_version` on every item and chunk, source-qualified scope terms and the bare-path 422, the per-source reconciliation check, the restore triple; status lines of §1.1, §2.3, §4.1 to §4.5, §4.7, §4.8, §8.3, §8.7, §8.8, §10.1, §10.3, §10.4, §12; one turn, one place marked not built, v0.4); Claude Code (Claude Haiku 5.5, v0.3 session A fix-up -- migration 4 reserved in _MIGRATIONS; migrate tool decides by table presence; migration 4 wording in the schema bullet and §4.8 status); Claude Code (Claude Haiku 5.5, 2026-11-19 -- v0.3 session B1: the ingestion API, the intake table and worker, endpoint sources MBP and claude-MBP, the source id rule; status lines of §1.1, §2.3, §4.2, §4.5, §4.7, §4.8, §5.2, §10.2, §10.3, §12 and the host table §2.1); Claude Code (Claude Opus 5.5, v0.3 session B2: NAS ingestion on the ingestion API); Claude Code (Claude Opus 5.5, 2026-11-20 -- project support is built for the NAS ingestion only; D21 checked first); Claude Code (Claude Opus 5.5, 2026-11-20 -- RAGNART names, User-Agent, one-line hub-unreachable log); Claude (Claude Fable 5.2, claude.ai checkpoint evaluation with the operator, 2026-11-20 -- §15 future considerations: what would be hard to retrofit for use by a team or an organisation; pointers in §1.1 and §6.5; v0.4 delivered in two parts); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-20 -- v0.4a kickoff amendments: §10.6 R15 (managed files belong to `commit`); §4.5 and §4.8 registration recorded in the state database; §14 D43 to D46 and §15, §15.2 status (§15.2 P1, P3, P4 in part and P5 adopted, P2 deferred); §1.1, §7.3 add of a page and the CLI table aligned); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-21 -- v0.4a session 1: the relevance verdict built (§8.7, §9.2, §9.4, `min_relevance` 1.0); the notebook reference index as not built, v0.4a session 2 (§4.5, §14 D47); §1.1, §4.5 status lines for the payload-only migration and the attachment of every item to `global`; reference-index labels; stale attachment and verdict wording elsewhere); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-21 -- v0.4a session 2: the notebook loop as built, status lines of §1.1, §2.3, §4.2, §4.5, §7.3, §8.7, §8.8, §9.4, §10.6 and §12; `.ragnart/` holds index.json and the rule on hashes amended to match it; registration in the hub registry's projects rows; the name rules; the `name:` term and the `label` field; R1 to R3, R11, R13 to R15 built, R5 reduced; copy-vs-move marker rule, D33; R5 row); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-21 -- /v1/projects item_count of notebooks from Qdrant); Claude Code (Claude Opus 5.5, 2026-11-21 -- §1.1 pointer to docs/RAGNART-workflow.md); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-26 -- v0.4b Hubs: new §2.4 hubs, clients and admission; D48 to D59; §1.1 status rows; amendments to §1.1, §2.1, §4.1, §6.2, §6.5, §8.8, §8.9, §12, §13.3; v0.4b renamed v0.4c); Claude Code (Claude Opus 5.5, 2026-11-27 -- v0.4b terminology: hub renamed registrar, hub registry renamed registry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b S1: configuration and identity in the instance repository, the setup tool and the alias, D60, §2.4 and §1.1 status, names); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-27 -- v0.4b S2: aws-redux renamed aws, roots ~/_AWS and ~/AWS-MBA, ~-relative paths only (§2.4.1, D51)); Claude Code (Claude Haiku 5.5, 2026-11-28 -- v0.4b S3 as built (code): client authentication, the clients table, /v1/info on the search side, the client card and command, source: scope, reserved registrar names; §1.1, §2.1, §2.4, §8.8, §8.9 status, /rag retired in the S3 home window; the S3b addendum recorded in the plan); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b S3 done: §1.1, §2.4.3 and §8.9 rollout status done); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 1: registry renamed store); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-28 -- v0.4b terminology pass 2: registrar renamed registry); Claude Code (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 editing, 2026-11-29 -- v0.4b S3b: D62 sqlite_dir); Claude Code (Claude Haiku 5.5, 2026-11-29 -- v0.4b S3b docs: §2.1 host table, accepted risk closed, §2.2 and §11 placement of Qdrant and the SQLite databases); Claude Code (Claude Haiku 5.5, 2026-11-29 -- D63 N/F workstreams and registry parity; forward references re-pointed to N/F IDs; admission-policy status corrected); Claude Code (Claude Haiku 5.5, 2026-11-29 -- D63 merge gate: P1–P3 and P5; F1 an ordinary F item); Claude Code (Claude Haiku 5.5, 2026-11-29 -- the merge into main: the feature branch's project name removed from the docs and the log history in one pass, by operator decision); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating; F1 notebooks, 2026-11-30 -- §2 status row, §2.4.4, §4.5 (init and index.json), §4.8, D21, D59 as built on f1-notebooks); Claude Code (Claude Haiku 5.5, 2026-11-30 -- F1 close-out: deployed on both registries, definition of done met, the as-built docs); Claude Code (Claude Opus 5.5, 2026-12-01 -- N0 first pilot run: D64 RAGNART mode entered implicitly, no exit; §7.4); Claude Code (Claude Opus 5.5, 2026-12-01 -- D65 Functionality and instance; §2.1-§2.2 by role; registry host, ingestion host and filesystem source wording); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D66 two workflows, registry search and notebook; §7.4, §8.2 and §8.4 amended; §14 D66; §1.1 names docs/RAGNART-workflows.md); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D67 collateral freshness as a cache; collateral confirm); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D68 the status line: session state file and bash/jq renderer; §7.4 status line built; §8.4 grounding and exit built, minimal); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- review fixes: open grounding with no good hits answers uncited); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- review fix: control characters stripped from status-line values); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 drafts, promote, collateral format); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D69 review fixes); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D70 notebook permissions; D69 follow-ups); Claude Code (Claude Opus 5.5, 2026-12-02 -- promote is a one-off copy, D69 simplified)); Claude Code (Claude Haiku 5.5 via Actor, Claude Opus 5.5 orchestrating, 2026-12-02 -- D71 OpenCode/octmux deployment); Claude Code (Claude Haiku 5.5 via /brain Actor, copilot session, 2026-12-03 -- NB1: the admission refusal wording, "cannot be added to this notebook"); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- external systems: D72 to D76; §2.4.1, §2.4.4 pointers to NB6a); Claude Code (Claude Opus 5.5, 2026-12-07 -- D63 threads NB, CF, ES; D73, D74, §2.4.4 point to CF6); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- §2.4.1 configuration pointer as built, NB6a, D75); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6 as built: add --origin in §2.4.4, provenance kind external, D73 and D74 consequences); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- CF6 fix: origin on a resource already present); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-07 -- N checkpoint: D77 to D82 (NB6 session and notebook; NB5/CF7 citations and collateral; NB4 fork and folder verbs; CF8 widened); D38, D67, D69 amended; §4.5, §7.3, §7.4, §8.4, §13.3 decided-not-built pointers); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- deletes requested once; orphaned provenance reported); Claude Code (Claude Opus 5.5, 2026-12-07 -- item IDs renumbered into thread prefixes); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-07 -- NB-6 one turn, one place); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B6 session and notebook as built: D77 row and pointers, the provenance row, §7.3 creation and open, §7.4 hook and resume rows, §8.4 scope row dropped, §13.3); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B6 fix round: the current project decided by location, no working reference in §4.5, the capture hook, the D77 row; references as material stay NB-B8); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-08 -- NB-B6 closing: where's labelled lines and the host registry line (§ notebook membership by location, D77 pointers)); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B5 with CF-7 -- D78 and D79 as built (commit e1de365), D67/D68/D69 rows as-is, D69 test citation fixed, D80 deferred); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B4 built (D81 status, §4.5 copies, moves and marker guards as built, D35 carve-out, D83 row, references dropped, the scope key); D34, D59 and §8.8 reference text as-is); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- NB-B7 with CF-8 -- design sections 4.5, 7.3, 7.5, 10.6 as built, D82 built, D84 added); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- CF-8 normalised text leaves out capture front matter; same-URI match by normalised text); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-08 -- CF-8 review fix: empty normalised text is no text identity; D84 limitation on capture-only front matter; page-URL open item closed by CF-8 and ls-files --links); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-09 -- CF-9); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-10 -- D88: parsing table, the sender-side outcome of a resource failure, the delete after a final outcome, the design row); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating -- notebook commit and unprocessable finality); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating -- D88: stale rows and orphan cleanup); Claude Code (Claude Opus 5.5, 2026-12-10 -- D88: docling pipeline failures and wrapped memory errors are resource failures; transient requeue); Claude Code (Claude Opus 5.5, 2026-12-10 -- D88: compile cache per child; pipeline failures retried once, not split); Claude Code (Claude Haiku 5.5 via /brain Actor, 2026-12-11 -- D89 .url parser: §5.1 rows for url and xlsx, D89); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-11 -- connectors declared in the registry configuration); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-11 -- connectors: declared connectors, submitted items at registry level, D90); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-12 -- .url as a dispatcher; multi-part items; D91); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-12 -- .url outcomes: gone, denied, unclaimed and unsupported targets ignored (D89, D91, §4.7); web_connector exclude_hosts (D90, D91, §4.7); Accept-Encoding in the web fetch (D91)); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-14 -- D92: drafts as items, target time, registry target check, Markdown-only cross-references; D69(b)(c) and D90 amended); Claude Code (Claude Haiku 5.5, 2026-12-14 -- D92 built: status cell names the CF-10 commits); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-15 -- D93 connector capabilities: §4.7 traits rename and capabilities section, the D93 register row); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-15 -- D93 hot fix: §4.7 connectors from the configuration and the card, the item_type hook, unknown type, observe for a resource with a recorded origin; D93 row); Claude Code (Claude Haiku 5.5, 2026-12-15 -- D93 second hot fix -- a capability-only entry for any connector type; the skill lookup in nested and plugin folders; §4.7 and the D93 row); Claude Code (Claude Haiku 5.5, 2026-12-15 -- CF-12, add --url (D94): D94 register row and §7.3 link row and paragraph); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-1 live fixes: D32 `--folder`, D92(h) draft records pruned, D35 amended and D95 built-in layer, D96 file-type table and `ragnart types`; §1.2, §4.5 and the `.ragignore` semantics); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-2 LF-7: `ragnart mv --name` rename (D2b, D81), the move into a child of the folder, the project-memory hand step only when it exists); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-3 LF-8 and LF-10: D97 origin form `<connector>+<url>` and openability, D72, D74, D78, D84, D90 and D91 amended, fsck check 7, the origin verb); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-3 fix round: phase C recorded as built, fsck check 7 count and text, D97(g) form-only clause, citation rule `— <url>`, tests for the locked notebook and the registry lock); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-4 LF-13: D98 `mv` refuses pending changes outside the move, `--commit-all`, the publish-only folder move; D81 amended to point to it); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-5 LF-15: D97(j) a part of another item has its container's openable URL plus a fragment as origin; LF-14: D97(i) amended for shared targets (merged, key collisions only)); Claude Code (Claude Haiku 5.5, 2026-12-16 -- lf-batch-6: LF-16 (no-origin and gone-source fsck findings, path origin URIs, origin --parent and --update) and LF-6 (status-line jq filter on jq 1.6)); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-7 LF-17: D92(i), the completed item's chunk count and the empty outcome in fsck check 6 and the status rows); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-21: §5.3 encoding guard and data URIs); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-11: D97(k), verification of the origins is a session step, report-only); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-24: D79, a meeting record is read in full for an answer); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-25: D79, a notebook answer reads the resources search ranks first; §8.1, §8.3); Claude Code (Claude Haiku 5.5, 2026-12-17 -- lf-27: D99 a notebook answer (plan, locate, read, combine; hops, workers, progress); D79 keeps collateral show, coverage and staleness; §8.1, §8.3, §8.5 pointers; §8.8 label term); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-18 -- D71 extended: session.moved reaction, the capture hook and its cross-instance dedupe; Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-18 -- O4: capture hook bullet on both harnesses; per-harness MCP registration rule (§4.7)); Claude Code (Claude Haiku 5.5, 2026-12-19 -- LF-29: D92(d) and (e): a commit resubmits a `.url` only when its rule says so, `commit --refresh` re-checks every `.url`); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-19 -- D100: cached / non-cached resources, one fetch path, the file connector, multi_part); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-19 -- D100 review fixes); Claude Code (Claude Opus 5.5, 2026-12-21 -- lf-31: a picture the vision server could not describe requeues the item once (D101)); Claude Code (Claude Opus 5.5, 2026-12-21 -- CF-2 status entries brought to the as-built state); Claude Code (Claude Haiku 5.5, 2026-12-24 -- D102: composite schemes derived from the connector type, amending D74, D90, D91, D97(a) and D97(c); cross-reference in §4.7; connectors status row)
updated_at: 2026-12-24--19-24
context: >
  The design of RAGNART: a self-hosted retrieval system and knowledge-base manager for one
  household lab, covering ingestion, access control,
  lifecycle and retrieval. It records the decisions taken by the operator in a design review
  held before version v0.2, each with its rationale and its consequences for the code. The
  review worked through identity, the data model, ownership and access, tiers and lifecycle,
  retrieval scope and grounding, retrieval quality, and failure and consistency, and ended
  with a measured analysis of the corpus. Inputs: the code in this repository, the running
  services (Qdrant, the search and ingestion services on the registry host), the ingestion
  queue and logs on the shared data root, docs/RAG-strategy.md, docs/Implementation-plan.md, and the
  operator's answers. docs/Implementation-plan.md sequences the work; this document is what
  that work implements.
---

# RAGNART — Design

## 1. Purpose and principles

RAGNART turns everything the operator has (documents on filesystem sources, Claude Code and OpenCode
sessions, material gathered for a project) into a searchable knowledge base, and manages that
knowledge over time: what goes in, who may see it, how long it lives, and how it is found.

It has two jobs:

1. **Retrieval** — given a question and a scope, return the relevant passages, each with the item
   it comes from, and say whether they are enough to answer from (§8.7).
2. **Knowledge-base management** — ingestion, access control and lifecycle, per project.

Its origin is a self-hosted NotebookLM: a per-project set of sources that a conversation is
grounded in. A ragnart project is such a notebook (§4.5). Its context is available automatically,
and it is built up by capturing material as the work goes, keeping what matters, and producing
collateral from it (§7.3).

**Principles.** Every design decision below follows from these.

| Principle | Meaning |
|---|---|
| **Librarian answers** | Answers are facts, references and quotes from the material at hand. Nothing is extrapolated or guessed unless the operator explicitly opens the grounding (§8). RAGNART guarantees the evidence and its verdict on it; staying within the evidence is the client's part (§8.1). |
| **Retrieval-only** | RAGNART returns evidence and says whether it is enough; it never writes answers and contains no model gateway. Clients (Claude Code, OpenCode, Kotaemon) compose answers. |
| **The source is the authority** | The content of each source (§4.7) is the truth; the files and session transcripts of the filesystem and session sources. A state database is bookkeeping; the vector index is derived. |
| **Explicit over implicit** | The current scope and grounding are always visible; every widening or narrowing is a deliberate act of the operator, loud and visible, never silent. |
| **KISS** | Use what exists (paths, folders, files, one pipeline, one index) before adding mechanisms. Add primitives where tuning is needed, not cleverness. |
| **Predictable, not rigid** | Same input on the same data gives the same result; behaviour changes only when the data or the settings change, and the settings are knobs the operator controls. |
| **Git parallel** | RAGNART mirrors git in ingestion, exclusion and lifecycle, using git's command names where the mapping is exact (§1.2). |
| **Current-state documentation** | Documents describe how things are; history is in git and in the implementation logs. |

### 1.1 Status of this design

This document describes the **target design**. Parts of it run today; the rest is built in
the versions of `docs/Implementation-plan.md` §6. Sections whose content is not yet built carry
a **Status** line. The notebook workflow as built, with every command, is in
`docs/RAGNART-workflows.md`. Summary:

| Area | Status |
|---|---|
| Hosts, services, data root, snapshot policy (§2, §10.4) | Built |
| Pipeline `p3` (§5), admission rules (§5.2) | Built |
| Parallel with git (§1.2): ignore rules and the read-only `ragnart` commands `check-ignore`, `ls-files`, `status` | Built. `add` (v0.4a); `rm`, `fsck` and `mv` within a source (NB-B4); `gc` for the inbox (NB-B7). Not built: `diff` (NB-12), and `mv` across sources (NB-13) |
| Item identity for filesystem-source files, `opencode://` and `claude-session://` keys, content hash (§4.2) | Built. Move detection: v0.2 |
| State-database metadata and payload fields and their indexes (§4.3, §4.4), schema version (§4.1), per-item pipeline version (§4.1) | Built, with `source_id` on every item and chunk and `pipeline_version` on every chunk. The registry's listing of a source's items, for every source including those of the scheduled ingestion run: built (v0.3, sessions B1 and B2, §12) |
| Projects data model: the `projects`, `project_tags`, `project_references`, `grants` and `sources` tables of the store, with the reserved `global` project; baseline data model (§4.6) | Built, in the store (§4.8): `projects` has `home_source_id`, and there are no `parent`, `mode` or `source_links` columns or tables. `project_references` is unused (no code writes it, D83), and name uniqueness without regard to case is built (v0.4a session 2). The RAGNART repository holds no ragnart project |
| `project.toml`, marker discovery, tags, `resolve_scope()` (§4.5, §8.8); owner rule as the access rule (§6.5) | Built. The coarse registry-level `authorize()` and client authentication: v0.4b (§2.4.3, §6.5). Per-project grants: CF-5 |
| Project content and membership (§4.5): `ragnart init <name>`, the managed folders beside `.ragnart/`, `.ragnart/` as state only, no meaning for nesting, marker guards | Built (v0.4a session 2): `init`, the managed folders, the `ragnart://` keys of their files, membership by location in `resources/` and `collateral/`, and the scheduled ingestion run's rule that does not enter a project folder. Not built: the inbox (NB-14). The marker guards (NB-1) are built in their first part (§4.5) |
| References (§4.5): dropped (D83). A session or a ragnart project is not referenced: membership is by location (D77), and sessions reach a notebook by search or by `add`. The `scope` key of `project.toml` carries extra scope terms (§8.8) | Built, as the `scope` key (D83) |
| Registration of project folders, project-relative keys of managed files, `ragnart mv` (§4.2, §4.5) | Built (v0.4a session 2): the registration in the store's `projects` rows, and the `ragnart://` keys of managed files. `ragnart mv` is built (NB-B4, D81); there is no `ragnart repair` (D81); a move to another source is the change-of-source request, not built (NB-13, §2.3) |
| Scope and grounding in the API and the `/ragnart` skill and commands (§8) | API scope (including the `name:` term) and project listing: built. Skill: `ask`, `status` and the page add, in Claude Code, built (v0.4a session 2). The other skill commands (NB-18), and OpenCode (N, no item number) |
| Project workflow (§7.3 to §7.5) | Built in v0.4a session 2, in a reduced form (§7.3): `init`, `add`, `commit`, `where`, collateral, the project view of `status` and `ls-files`, and the `/ragnart` skill's `ask`, `status` and page add. Built in NB-B7 (2026-12-08): capture and its Claude Code hook, the inbox, keep, restore, `drop`, `note`, `gc`, the CF-8 outcomes and several origins (D84), and the commit generation (R4). Not built (N): sessions in a notebook (NB-6 to NB-9), the OpenCode capture plugin, the session-start hook and the status line (NB-19). Concurrency rules (§10.6): all built; R5 reduced; R10 moot (D83) |
| Retrieval-quality knobs and calibration (§9) | `max_hits_per_source` and collapse by `content_hash`: built. Other knobs and calibration: NB-21 |
| Relevance verdict in the search response: hit id, rerank score, good-hit count, reranker status (§8.7, §9.2) | Built (§8.7, §9.2) |
| Deletion rules (§10.2), reconciliation (§10.3) | Built: all five rules of §10.2 (the purge record is the sync log line of rule 4), plan-then-apply, and the scheduled reconciliation of §10.3 |
| OpenCode database backup (§10.5) | v0.2 |
| Connectors and sources (§4.7), the registry and the ingestion side (§2.3), the three databases (§4.8), `source_id` on every item and chunk (§4.3, §4.4), source-qualified scope terms (§8.8), the composite schemes of a declared connector (§4.7, D102) | Built: the connector contract as a code interface, the three registry sources and the two endpoint sources registered, the store, `source_id` on every item and chunk, and source-qualified scope terms. Every source, those of the scheduled ingestion run included, submits through the ingestion API (v0.3, session B2). The scheduled ingestion run is an ingestion side on its ingestion host, with `rag_state.db` as its state database and its own lock; the endpoint sources run on their own host, with that host's state database (§2.3) | The composite schemes of a declared connector are derived from its type (D102, LF-32): built.
| Ingestion API, and sources on hosts other than the registry host (§2.3, §12) | Built (v0.3, sessions B1 and B2): the ingestion API for every source, the three sources of the scheduled ingestion run on it as an ingestion side, and endpoint sources on an endpoint host |
| Cached and non-cached resources, one fetch path for every origin, the built-in `file` connector, and the `multi_part` flag (§4.5, §4.7, D100) | Part 1 built: D100 points 1, 2 and 4, and the flag of point 3 (declared, validated, shown; a multi-part fetch is refused). Not built: moving the `.url` fetch to the client (point 5) and splitting multi-part origins into fragment resources (point 3), both next session. No verb switches a resource's mode |
| Kotaemon (§12) | CF-4 |
| Future considerations: use by a team or an organisation (§15) | The provisions of §15.2 are adopted or deferred (§14 D43 to D46). §15.3 is not scheduled |
| Multiple registries: registry identity and configuration, the `meta` table, the Qdrant alias, the per-registry source catalogue (§2.4.1, D49, D51) | Built (v0.4b S1), for one registry. The second registry's bring-up: v0.4b S2 |
| Admission policy: per-source real-path roots, `deny_real_paths`, `symlinks_outside_roots` (§2.4.2, D52) | Built (v0.4b S2, `7d4a5e8`): the two keys are validated in `ragnart/catalogue.py` and enforced in `ragnart/scanner.py`, and the aws registry's catalogue uses them. The symlink-aware hygiene report (§2.4.2, D53) is not built: CF-3 |
| Client authentication: the `Authenticator`, the `clients` table, Bearer secrets, and the coarse registry-level `authorize()` (§2.4.3, §6.5, D54) | Built in the code (v0.4b S3): both registries' search APIs require the Bearer secret; `auth.mode` is required. Rollout: done 2026-11-28 (the S3 home window and the aws switch) |
| Client registration card, the fan-out client command, `@registry` and `registry/label` citations (§2.4.3, D55, D56) | Built in the code (v0.4b S3): the card `~/.ragnart/client.yaml`, `ragnart search` and `ragnart registries`, `/ragnart search` and `/ragnart registry list`. Rollout: done 2026-11-28 (the S3 home window and the aws switch); `/rag` retired with it (§8.9) |
| Index registry in `.ragnart/index.json`, and cross-registry `add` (§2.4.4, §4.5, D59) | Built and deployed on both registries (CF-1, 2026-11-30): format 2 index with the registry, the owner rule, the host and registry checks, `add` admission. Cross-registry references: dropped (D83) |
| OCR and images as a shared pipeline capability: RapidOCR pinned on every registry, picture chunks with a description (p2), `.html` through docling (p3) (§2.4.5, §5.1, §13.3, D86, D87, D101) | Built (CF-2): p2 and p3 run on both registries. Standalone images are admitted where a registry's `include_extensions` lists them |
| Terminology: the store (`store.db`) and the registry (§14 D61) | Built in the code (v0.4b, passes 1 and 2): the project database is `store.db`, "store" names only that database, and the server role is "registry". Old names are refused with the fix named. Deployment: pending, one coordinated window per host and per client card |

v0.4 is delivered in three parts, v0.4a, v0.4b and N (`docs/Implementation-plan.md` §6). After v0.4b the work runs in two workstreams, N and F (§14 D63). A status of
"v0.4" in this document does not say which part.

### 1.2 Parallel with git

RAGNART follows git as closely as it can in ingestion, exclusion and lifecycle. Where a RAGNART
command does exactly what the git command of the same name does, it takes that name. Where the
mapping is not exact, RAGNART uses its own terms: the Archive, Runtime and Transient tiers (§7.1),
the queue, the index, the ragnart project, and the static and curated policies (§7.2). The reasons for
each deviation are recorded here and in decision D7 (§14).

| git concept | RAGNART | Note |
|---|---|---|
| Working tree | The files of a filesystem source (§4.7), under its crawl roots | The authority. RAGNART does not modify them. It writes only inside ragnart projects, in `.ragnart/` and the managed folders (§7.3), and appends lines to `.ragignore` files (by `rm`, deviation B). |
| Repository, created by `git init <dir>` | Ragnart project, created by `ragnart init <name>` | `init` creates the folder `<name>` with `.ragnart/` inside it (§4.5). The folder can be anywhere, and its place has no meaning. Unlike a repository, a ragnart project knows only its managed folders (deviation I). |
| `.git/` | `.ragnart/` | State and metadata only: `project.toml`, provenance, dropped items (§4.5). The material is in `resources/` and `collateral/` beside it. |
| Tracked files | The files of a ragnart project's `resources/` and `collateral/` | Tracked by location: a file placed there by hand belongs to the project as one placed by `add` does (§4.5, §7.3). |
| Untracked files | The files of a ragnart project's folder outside its managed folders; and its inbox, `inbox/` | Neither is indexed: the global crawl does not enter a project folder (deviation D), and a commit skips the inbox (§7.1). |
| Staging area | Queue rows with status `pending`; in a ragnart project, the files of its `resources/` and `collateral/` that no commit has indexed yet | Queued or placed, not yet indexed. |
| Committed content | The index: Qdrant points and `completed` queue rows | Derived from the sources (§10.1). |
| `.gitignore` | `.ragignore`, one per directory | Same syntax and precedence (below). Not applied to the crawl of a ragnart project's folder (deviation D). |
| `core.excludesFile` | `config/ragignore` | Global exclusion rules, above the built-in transient-file patterns and below every `.ragignore` (D95). There is no `.git/info/exclude` equivalent. |
| System, global and local config | `ragnart.yaml`, then `project.toml`, then the request | Each level overrides the one before it (§9.2). |
| `git status` | `ragnart status` (built) | Queue and Qdrant counts; `--ignored` lists ignored files with their reason. Planned: scoped to a ragnart project, it lists the files not indexed and why (§7.3). |
| `git ls-files`, with `--others`, `--ignored`, `--stage` | `ragnart ls-files` (built), same flags | Without a flag, lists indexed files. `--stage` lists every queue row with its status. Planned: scoped to a ragnart project, the listing is that ragnart project's catalogue, and `--others` lists its inbox (§7.4). |
| `git check-ignore -v` | `ragnart check-ignore -v` (built) | Prints the file, line and pattern that decide each path. |
| `git add` | `ragnart add --no-commit` | Copies a file of the same registry into the ragnart project's `resources/` and records its origin. Nothing is indexed until a commit (§7.3). |
| `git add` + `git commit` | `ragnart add` | Copies, records the origin and commits, and waits (deviation E). On an inbox item, `add` is the operator's "keep". |
| `git commit` | `ragnart commit` | Indexes every file of the ragnart project's `resources/` and `collateral/` that is not indexed yet, including files placed by hand, and waits for the outcome of each (§7.3). No history is kept (deviation F). |
| `git rm` | `ragnart rm` | Appends an anchored line to the nearest `.ragignore`; never deletes a file (deviation B). In a ragnart project the verb is `drop` (§7.5). |
| `git mv` | `ragnart mv` | A file: move detection by `content_hash` (§4.2); nothing is re-embedded. |
| `git worktree move` | `ragnart mv` of a ragnart project | Moves the project folder, to another place or another source, keeping its id; nothing is re-embedded (§4.5). |
| `git worktree list`, `git worktree repair` | The registered project folders; no repair verb | `init` publishes the project's record to the store, which is its registration (§4.5). A project folder moved by hand is re-registered by the first commit in it (D81). |
| `git diff` | `ragnart diff` (planned) | The plan of the next sync, shown without applying it. |
| `git fsck` | `ragnart fsck` | Reconciliation (§10.3). |
| `git gc` | `ragnart gc` | Purges tombstones after the grace period (§10.2), and removes expired and dropped inbox items (§7.5), built in NB-B7. |
| Staging everything on each run (`git add -A`) | Static policy, run by the timer | Every 6 hours, all files that the inclusion and exclusion rules admit (§7.2). It does not enter a project folder, and it commits no ragnart project (§7.3). |
| Staging chosen paths (`git add <path>`) | Curated policy | Only what is placed in a ragnart project's `resources/` and `collateral/` (§7.2, §7.3). |
| `git log`, branches, remotes | None | Deviation F. The snapshot triples (§10.4) are the nearest equivalent to tags and restore. |

**Deviations from git.** Each deviation is named by a letter and states its reason.

- **A. Ignore rules also remove indexed content.** The index is the filesystem source minus what the rules
  exclude. A newly excluded item leaves the index through the normal sync, under its deletion
  rules (§10.2). The sync log names the `.ragignore` file and line that matched. *Why:* git's
  ignore rules never affect tracked files. Here that would keep excluded content in the index
  indefinitely, which is what the exclusion exists to prevent.
- **B. `rm` appends a rule and never deletes a file.** `ragnart rm <path>` adds an
  anchored pattern to the nearest `.ragignore`. *Why:* the exclusion is durable, visible in a text
  file, and reversed by removing its line. The source is the authority, so RAGNART does not delete
  files from it. The one exception is files of a ragnart project: in its `inbox/` and under its
  `.ragnart/dropped/` (§7.5).
- **C. Symbolic links are followed.** The walk follows links, and patterns match the path as
  walked, never a resolved path. A file reached through several links is queued once, under the
  first path the walk meets. *Why:* `Gitlab--<user>` is reached through a link, and a rule should
  match the path the operator sees.
- **D. The global crawl does not enter a ragnart project's folder.** A `.ragnart/` marker acts, for
  the crawl, as a `.ragignore` holding `*`: the crawl reads the marker, so that it can register the
  ragnart project (§4.5), and does not walk the folder. Nothing in a project folder becomes a `global`
  item. Its `resources/` and `collateral/` are indexed only by a commit (§7.3), which applies the admission rules of
  §5.2, the built-in transient-file patterns (D95) and the `.ragignore` files in those folders (D35), and no other
  exclusion rule; the other files of the folder are not indexed at all. `ragnart
  check-ignore` names the project folder as the reason. *Why:* the global crawl and a ragnart project
  are two kinds of ingestion with different meanings. If the crawl walked a project folder, it would
  either give the project material it did not choose or turn its files into `global` items, and an
  exclusion rule written for the archive, such as `*.csv`, would drop material the operator chose.
- **E. `add` commits, and waits.** `ragnart add` copies the file, commits and waits for the outcome;
  `ragnart add --no-commit` only copies, as `git add` does (§7.3). *Why:* adding a source to a
  notebook makes it usable at once. Commits of one ragnart project coalesce (§7.3), so a run of adds
  does not cost one ingestion each.
- **F. No history, branches or remotes.** `ragnart commit` indexes the current content of a ragnart
  project and records nothing else: there is no log of commits. *Why:* the source is the authority, and the source's storage already
  keeps history: its own snapshots and an offsite copy (§10.1). A second history inside
  RAGNART would duplicate it and could disagree with it. The snapshot triples (§10.4) are the restore
  points of the index. A source that submits its items to the registry (§2.3) is not a remote: the registry
  holds a derived index, not a copy that can be fetched or cloned.
- **G. An unreadable `.ragignore` stops the sync.** Git warns and continues. RAGNART raises an
  error: the sync exits with a non-zero code and runs no deletion phase. *Why:* an exclusion that
  cannot be read must neither admit content it would exclude nor delete content it would keep.
  Continuing would do one or the other.
- **H. Capture is ambient.** In a ragnart project with capture on, a page the agent fetches is written to
  its `inbox/` without a command from the operator, by a capture hook on the harness's fetch tool
  (§7.3).
  *Why:* git records nothing unless asked. Work in a ragnart project finds its material during a conversation,
  and a command per item would interrupt it. Captured material stays out of the index until the
  operator keeps it, so the index still changes only by a deliberate act.
- **I. A ragnart project knows only its managed folders.** Its material is the content of
  `resources/` and `collateral/`, and its inbox is `inbox/` (§4.5). Every other file in its folder is
  external: the project does not know it, and it is not indexed (deviation D). A ragnart project
  nested in another one's folder is external to the outer one. *Why:* a repository
  tracks what is added to its working tree. A ragnart project is a notebook, whose material is what
  was put into it, and it never adopts what happens to lie around it.

**`.ragignore` semantics.** The format and matching are those of `.gitignore`:

- Blank lines and `#` comments are ignored. `\` escapes the next character, including `\#` and a
  trailing space.
- A leading `!` re-includes a path. The last matching pattern in a file decides.
- A trailing `/` matches directories only.
- A `/` anywhere except at the end anchors the pattern to the directory of its file. Otherwise the
  pattern matches at any depth below that directory.
- `*`, `?`, bracket expressions (including POSIX classes such as `[[:digit:]]`) and `**` behave as in
  gitignore.
- A `.ragignore` in a directory applies to the paths below it, matched relative to that directory.
  A file in a deeper directory takes precedence over one in a shallower directory. `config/ragignore`
  is below every `.ragignore`, and the built-in patterns (D95) are below it; both are matched relative to the
  crawled root.
- A path below an excluded directory cannot be re-included. The walk does not enter an excluded
  directory, so a `.ragignore` inside it is never read.
- The rules apply to sources of the filesystem connector only (§4.7); the crawl of a filesystem source.
  They do not apply to the Claude Code and OpenCode session connectors. The crawl does not enter a ragnart
  project's folder (deviation D). Inside that folder, a `.ragignore` beside a file in `resources/`,
  `collateral/` or `drafts/` applies to the listing of that folder (D35). A ragnart project under an excluded
  directory is still found, because its folder is registered (§4.5).
  `.gitignore` files are not read.
- The built-in transient-file patterns (`~$*`, `._*`, `.~lock.*#`, `.DS_Store`, `Thumbs.db`, `desktop.ini`) form
  the lowest-precedence layer: a `!` line in a `.ragignore` or in `config/ragignore` re-includes a file they match.
  Every walk applies them: the crawl, the endpoint, and every notebook folder's listings, drafts/ and inbox/
  included (D95).
- An unreadable `.ragignore` stops the sync (deviation G).
- `ragnart check-ignore -v <path>` shows the file, line and pattern that decide a path.

**Global and per-directory exclusion files.** Two files hold exclusion rules. `config/ragignore`
is the live global list. It applies to every crawl root on every scan, sits above the built-in patterns and below
every `.ragignore`,
and lives in the repository, so it is reviewed and versioned with the code. An instance's `ragnart.yaml` is kept in that instance's own private repository (D60).
It holds system-wide rules (`.git/`, `node_modules/`, `.venv/`, and similar). A `.ragignore` in a
directory holds that directory's own rules and belongs to its owner. Precedence, lowest first: the built-in
transient-file patterns (D95), `config/ragignore`, then the `.ragignore` files from the root downward, where a
deeper file wins.
`config/ragignore.example` is an inert template (every line commented out, excludes nothing; example
lines start with `#> `, remove the marker to activate one); copy it as `.ragignore` into a directory
to start local rules. This mirrors git's `core.excludesFile` against `.gitignore`.

## 2. Architecture

### 2.1 Hosts and components

RAGNART is described by role. Each instance repository (§2.5) holds the host table of its instance: which
machine plays which role, with its addresses, ports and paths.

| Role | What it runs |
|---|---|
| **Registry host** | One registry (§2.4.1) at `<registry host>`: the search API (`ragnart-search.service`, port 8100), the ingestion API (`ragnart-ingest-api.service`, port 8101), the registry intake worker (`ragnart-intake.timer`, every minute), the registry's vector store, and its embedding and rerank servers. It holds the two SQLite databases `rag_state.db` and `store.db` on local disk in `sqlite_dir` (D62). It may also be an ingestion host |
| **Ingestion host** | The ingestion side of one or more sources (§2.3, §4.7): their scanners, their sync and a state database. The scheduled ingestion run (`ragnart-ingest.timer`) of the filesystem and session sources runs on an ingestion host, the only host that opens its `rag_state.db`. An endpoint host is an ingestion host whose runner, `ragnart.endpoint`, submits from another machine (§2.3) |
| **Client host** | A host whose tools read from registries through its client card (§2.4.3): Claude Code and OpenCode sessions with the `/ragnart` skill, and the `ragnart` command-line tool |
| **Shared data root** | `<data root>` (`db_base_path`): snapshot triples, logs, spool and lock files. It may be a network filesystem shared by the hosts of an instance. The live SQLite databases and the vector store's storage are never on a network filesystem |
| **Vector store** | Qdrant at `<qdrant_url>`, bound to loopback on the registry host, with its storage on the registry host's local disk. Its configuration lives in the instance repository (D60) |
| **Embedding and rerank servers** | The embedding model (bge-m3 through Ollama) and the reranker (bge-reranker-v2-m3 through llama-swap or llama.cpp `llama-server`), at the URLs of the registry's configuration |
| **Filesystem source** | A tree of files under one or more crawl roots (§4.6, §4.7), read by its ingestion host. Its storage's own snapshots and offsite copy protect it |

Clients: Claude Code and OpenCode sessions (through the `/ragnart` skill and commands), the
`ragnart` command-line tool, and Kotaemon as the browser UI. A SoHoAI gateway supplies models to
clients; RAGNART does not use it.

### 2.2 What lives where

| Data | Location | Protection |
|---|---|---|
| Documents, Claude Code and OpenCode sessions | Their filesystem and session sources | The source's own storage: snapshots and offsite copy |
| `rag_state.db`, `store.db` (live) | Local disk of the ingestion host and the registry host, `sqlite_dir` (D62) | Snapshot triple on the shared data root (§10.4) |
| Logs, snapshot triples | Shared data root, `<data root>` | The data root's own snapshots and offsite copy |
| Qdrant live index | Registry host local disk (Qdrant refuses NFS) | Daily snapshot triple on the shared data root (§10.4) |
| Qdrant transient snapshot | Registry host, `snapshots_path` | Exists only during a snapshot run |
| OpenCode's database | Local disk of its host (SQLite in WAL mode is unsafe on NFS) | Nightly online copy to the shared data root (§10.5) |
| Installed configs and units | Each host's service manager | Reinstallable from the instance repository (D60) |

### 2.3 The registry and the ingestion side

**Status.** The split of roles below is the design. Built (v0.3, sessions B1 and B2): the ingestion API
(`ragnart-ingest-api.service`, port 8101, a process separate from search), which records each request in
the intake table of the store (§4.8) and spools uploaded bytes; and the registry intake worker
(`ragnart-intake.timer`, every minute), which applies the requests under the ingestion lock with a pool
of three workers and keeps the requests for one item in order. The registry, the API plus the intake worker, is the
only writer of the index. Every source submits through the API, those of the scheduled ingestion run included. The
scheduled ingestion run is an ingestion side on its ingestion host (`ragnart-ingest.timer`): it scans, keeps `rag_state.db` as its state
database, submits to the API with one secret per source (its filesystem source, its Claude Code
session source and its OpenCode session source), and reads the outcome of its requests on its next run. It never opens a Qdrant client. An
endpoint host runs endpoint sources, such as a filesystem source and a Claude Code source. A source
without a fixed owner (the sources of the scheduled ingestion run) names the owner of each item in its
upsert. Projects are published through `POST /v1/projects` for the sources that hold them, behind the
one-home gate (§14 D21). A failed upload keeps its spool file. Not built: endpoint sources on other hosts, and
the source-side size pre-check (§5.2) (`docs/Implementation-plan.md` §6).

Ingestion is multi-point: any number of sources (§4.7), on any number of hosts, submit to the
one index at the registry. RAGNART therefore has two roles.

| | Ingestion side, one per ingestion host | The registry, one |
|---|---|---|
| Runs | The sources of that host (§4.7) | The pipeline (§5), the index and the search API |
| Databases | Its state database (§4.3) | Qdrant and the store (§4.8) |
| Decides | What to submit, re-submit and delete: scanning, exclusion (§1.2), change, move and duplicate detection (§4.2), deletion guards and tombstones (§10.2), reconciliation of its own items (§10.3) | Nothing about the lifecycle of a source's items |
| Compute | Light: walking, hashing, rendering a connector-native format to text (§4.7) | Parsing, chunking, embedding, reranking |

- **Five requests per item.** An ingestion side asks the registry to upsert an item with its content, to
  delete an item, to change an item's key, to change an item's metadata, or to change an item's
  source. The last three rewrite payload fields only: a move of a file changes its key (§4.2), a
  correction of `owner` or `project_id` changes metadata, and the move of a ragnart project to
  another source changes the `source_id` of its managed files (§4.5). None carries content, and
  nothing is re-embedded. An ingestion side also publishes the records of the ragnart projects it
  holds (§4.5).
- **The registry is the only writer of the index.** No source writes to Qdrant.
- **The registry is agnostic to a source's lifecycle.** It does not track which items a source should
  have, and it does not notice that a source is silent. A source's items stay in the index until that
  source deletes them. A laptop that is offline for weeks keeps its items searchable.
- **The registry keeps nothing of an item beyond its chunks** (§4.4). Submitted content is held only in
  transit, from the request until the item is ingested, and is then deleted.
- **What the registry knows spans sources.** No single source can see these: the store of sources, the
  published ragnart project records that scope resolution needs (§8.8), and the write-time gates
  (§12).
- **An ingestion host is thin in compute, not in logic.** It carries the scanners, the sync and a
  state database. It carries no parser for general document formats and no embedder.

The registry owes a source three services, none of which is bookkeeping:

| Service | Use |
|---|---|
| A listing of the source's own items: key, content hash, chunk count, pipeline version | The source reconciles against it (§10.3), finds the items to re-submit after a pipeline change (§4.1), and rebuilds a lost state database from it |
| The status of a submitted item | Parsing and embedding take minutes, so an upsert is asynchronous |
| The current pipeline version, the accepted file types and the admission limits | The source re-submits the items whose chunks carry an older version (§4.1), and applies the size limit before it submits (§5.2) |

Removing the items of a source that no longer exists, such as a lost or reinstalled machine, is a
maintenance operation by the operator on the registry (§10.2). It is not part of the API.

### 2.4 Registries, clients and admission

**Status.** Built (v0.4b S1): the registry configuration, identity, pipeline model check, index alias and source catalogue (§2.4.1). Built (v0.4b S2): the second registry, the aws registry. Built in the code (v0.4b S3): client authentication, the client card and the client commands (§2.4.3). Their rollout to both registries was done in the S3 window (2026-11-28). Built (v0.4b S2): the admission policy (§2.4.2).

#### 2.4.1 Registries and database identity

Registries run one code base. Two run it: the **home registry**, on a Linux registry host whose filesystem
source lies on a shared data root, and the **aws registry**, on a Mac with Apple silicon, in its install root. The aws
registry is fully local: its models, its Qdrant and its state run on that machine. Its sources are a filesystem
source and a Claude Code session source. Each registry's instance repository holds its host table, roots and source
catalogue (§2.5). Elsewhere in this design, "the registry" means a given registry: the one whose index and
store a sentence concerns.

- **Configuration.** A registry reads one configuration file, selected by the `--config` option, then by the
  `RAGNART_CONFIG` environment variable, then by a per-host pointer under `~/.ragnart/` (D75). The pointer is written
  by the instance's installer and holds one line, the absolute path of the configuration file. It has no fallback to
  the values of another registry. A required key that is missing stops the registry.
- **Instance repository.** The configuration file and the deployment files of a registry (its service units,
  installers and run scripts) live in that registry's own private repository, not in the public repository (D60).
- **Index.** The Qdrant collection name is configured. The registry reads and writes its index through the
  alias `<registry>--documents`. The alias is created only by the explicit one-time setup step
  (`utils/rag_registry_setup.py`), and a start refuses a missing or wrong alias.
- **Identity.** `registry.name` in the configuration names the registry. The registry writes it once, into a `meta`
  table of the state database and of the store (§4.8), and checks it on every start. A mismatch
  refuses start.
- **Pipeline version and model.** Each pipeline version declares, in its code, the embedding model it
  uses, by name. A registry refuses a configuration that names another model (D50). The aws registry runs `p3`
  with the model of the home registry.
- **Sources.** Each registry has a source catalogue in its configuration. For every source it gives the
  connector, the roots, the owner binding and whether the source holds ragnart projects. The catalogue
  replaces the source ids fixed in code. The home registry keeps its ids (D51).

#### 2.4.2 Admission policy

Admission decides what material a registry may hold. That is governance, and it is not hygiene. Hygiene is
the ignore rules of §1.2, which keep out what is not worth keeping. Governance is enforced by the
shared code, per source:

- **Real-path roots.** A source's roots are checked against the real path of each file, after its
  symbolic links resolve.
- **`deny_real_paths`.** A source names the real paths it never admits. The aws registry denies `/Volumes`.
- **`symlinks_outside_roots`.** A symbolic link that leads outside the roots is refused by the aws registry
  and followed by the home registry.

Governance does not live in the data tree. A `@registries` directive in `.ragignore`, which would name the
registries a folder belongs to, is rejected (D52). `.ragignore` matches the walked path only, never the real
path. A symlink-aware check, which excludes a path under either the walked or the real path, is a
dry-run report and is not enforced (D53).

#### 2.4.3 Clients and authentication

A client is a tool on a host that reads from registries. It is not a principal (D48).

- **Caller.** The `Authenticator` turns a request into a `Caller{registry, client_id, principal, groups}`.
  Two modes exist behind it: `shared-secret`, built in v0.4b, and `oidc` with group claims, which comes
  when a second principal exists (§6.5). An unknown mode in the configuration refuses start.
- **Requests.** `/v1/search`, `/v1/projects` and `/v1/info` require a Bearer secret. Each store
  has a `clients` table of the clients the registry accepts (§4.8). `/health` stays unauthenticated, for liveness
  only. `auth.mode` is a required key of the configuration with no default: a missing or unknown value refuses start.
- **Reserved registry names.** `all`, `any`, `none`, `default` and `local` are refused as a registry's name, in its
  configuration and on a client card. A name is lowercase letters, digits and hyphens.
- **Authorization.** `authorize()` decides at registry level whether the caller may query the registry. It runs
  before `resolve_scope(..., caller)`, which receives the caller, as D46 requires. Per-project grants
  stay in CF-5 (§6.5).
- **Information.** `/v1/info` reports informational fields: the registry, the pipeline version, the models,
  the retrieval `r1` and `min_relevance`.
- **Registration card.** A client host keeps `~/.ragnart/client.yaml`. It lists each registry the client may
  query, with the secret for each. A registry that is not listed is never queried (D55).
- **Client command.** One client command fans a search out to the listed registries, or to the registry that an
  `@registry` prefix in the scope names. Each registry's verdict stays with that registry's hits (D31, D56). A citation
  is `registry/label`, which is unique because labels are unique per registry (D47). `/ragnart search` and
  `/ragnart registry list` use this command (`ragnart search` and `ragnart registries`). `/rag` is retired (§8.9).
- **Versioning.** The API is versioned by its path prefix only (D57). A client fails closed when a
  required field is missing.

#### 2.4.4 Notebooks across registries

A notebook has one index registry, as a ragnart project has one index registry and one path (D21, generalised
to registries by D59). Its record (id, name), its copies and its collateral are indexed there, and `commit`
submits there through the ingestion API. The index registry is recorded in `.ragnart/index.json`, which
RAGNART owns, and not in `project.toml`. The folder may lie on any path the client can write to; it
need not lie under a crawl root of any registry. Its owner is the crawl-root mapping of the crawl root that holds
the folder; otherwise it is the sole `users:` entry of `ragnart.yaml`, a stopgap until per-principal ownership (CF-5),
and `init` refuses when there is not exactly one such user. `init` records the `registry.name` of the host's
`ragnart.yaml` as the index registry, and the store row of the notebook is homed on that registry's filesystem source.
The crawl of a registry re-reads each notebook homed on its filesystem source through its registered path, including a
notebook outside every crawl root (`utils/rag_sync_nfs.py`, `_nas_registered_projects`).

- `ragnart where` reports, as labelled lines, the notebook (`notebook:`), its folder (`folder:`), its index registry
  (`index registry:`) and this host's registry (`host registry:`, the `registry.name` of the configuration that resolves,
  or `none` with the reason). It needs no configuration.
- `init` and `commit` register the notebook on its index registry through the API. `commit` and `add` refuse a
  notebook whose index belongs to another registry than the host's `registry.name`, before anything is touched.
- The ingestion-host check of `commit` reads the secret of the filesystem source by its source id, not the literal
  `nas` key.
- Every resource is a row of `.ragnart/index.json` that carries its `registry`, copies included.
- A file is copied only within its own registry: its real path must be one that the notebook's index registry
  may hold under its admission policy. `add` refuses any other file, saying it cannot be added to this notebook. A
  file of another registry is refused, and no reference to it is written (D83). There are no cross-registry copies in
  either direction.
- `add --origin <uri>` admits a file from outside every crawl root with a recorded external origin, for the URI schemes the registry's allowlist names (`external_origins.schemes`, D74). A denied real path is refused on this route too. Another registry's crawl roots are kept out by listing them in the sources' `deny_real_paths` (D59), which is instance configuration; `add` checks no other containment (D72 to D74; built in item CF-6). A file already present with the same bytes takes the origin as a further origin on its existing label (`origin added`, D84), keeping the label and the file; the same URI again is `already present`. The outcome words and the matching are D84 (`docs/RAGNART-workflows.md` §2.6).
- Removing a notebook outside every crawl root is explicit (`ragnart rm`, built in NB-B4).

#### 2.4.5 Rollout

- **Step change.** Each registry moves in one step. Its clients are switched with it, and no period accepts
  unauthenticated calls (D58).
- **No TLS at the start.** Query text and Bearer secrets cross the home LAN in plain HTTP, as the
  secrets of the endpoint host do. This is an accepted risk. TLS is future work.
- **OCR and images.** OCR and image ingestion is one pipeline capability for every registry. It is
  live-tested on the aws registry first, then on the home registry. The OCR engine is RapidOCR, pinned in code, and a
  pipeline version declares the file types it changes (§13.3, D86).

### 2.5 Functionality and instance

The public repository holds functionality only, and it is the only published artefact of RAGNART (D60, D65).
An instance, a registry or a source deployment, is described in its own private instance repository.

- **No instance details in the public repository.** Its code and documents name no instance's hosts,
  addresses, install or data-root paths, home or network-filesystem prefixes, users or owners, emails,
  collection names, corpus sizes or source catalogues. The public documents use placeholders, such as
  `<registry host>`, `<data root>` and `<qdrant_url>`, and commands driven by `$RAGNART_CONFIG`.
- **Every instance value is a configuration key or a file.** A value hard-coded in the public repository
  needs an explicit exemption, recorded with its rationale.
- **Instance repositories.** An instance repository holds the instance's configuration, service units,
  runbooks and host table. Where an instance fact is needed, the public documents say "see the instance
  repository".
- **Role-based text.** Normative text names roles: the registry host, the ingestion host, the client host,
  a filesystem source, the shared data root.
- **Notebooks are not part of RAGNART.** A notebook is a folder anywhere, owned by its principal. RAGNART keeps
  its `.ragnart/` state inside that folder and indexes the notebook into its index registry (§2.4.4). Neither
  the public repository nor an instance repository contains a notebook, or its name, id, path, questions,
  sources or subject matter. RAGNART's repository is never a notebook.
- **Examples use invented names.**
- **Logs and issue registers** follow the same rule.
- **Pre-push gate.** Before a push, every unpushed commit is scanned for instance details. A leak that is
  committed locally is removed by rebuilding the unpushed commits. History that is already pushed is left aside.
- **Parity (D63).** Registries differ only in their instance configuration, and that configuration lives in
  the instance repositories.

## 3. The layered model

RAGNART is organised in four layers. The first two are the same for every kind of material;
the last two are where kinds of material differ.

| Layer | Scope | Content |
|---|---|---|
| **Data and access model** | Global | Identity, sources, metadata, projects, grants (§4, §6) |
| **Ingestion mechanics** | Common | One pipeline in the registry, versioned (§5), fed by the sources through their connectors (§2.3, §4.7) |
| **Ingestion policy** | Per kind of material | **Static**: the inclusion rules of `ragnart.yaml` and the exclusion rules of §1.2, unattended, every 6 hours. **Curated**: only what a project deliberately keeps (§7) |
| **Curation (lifecycle)** | Per tier | Archive: blunt, mirrors the filesystem. Runtime: session records. Transient: material in flight (§7) |

## 4. Data model

### 4.1 Versions

Two version numbers govern the data. They are independent.

- **Schema version — the data model.** It names the set of tables and columns and the Qdrant
  payload layout. Each database stores its own value: a state database, and the store
  (§4.8). Each change to the data model is a numbered migration that runs once and records
  the new version.
- **Pipeline version — how a submitted item became chunks and vectors.** Recorded **per item**.
  The current pipeline is **`p3`**, defined in §5. `p2` added picture chunks (D86) and `p3` parses `.html`
  through docling (D87).

**What a pipeline is.** A pipeline is what the registry does to a submitted item (§2.3): parsing,
admission, chunking and embedding (§5.1 to §5.4). It starts at the submission. What a connector does
before that point (enumeration, exclusion, hashing, and rendering its native format, §4.7) is not
part of the pipeline. Retrieval (§5.5) is not part of it either.

- **There is one current pipeline, and it is the registry's.** It is the same for every source: a PDF is
  processed identically whichever source submitted it (§4.7). Processing that differs by file type,
  such as flat or parent–child chunking (§5.3), is a choice inside the pipeline, not a second
  pipeline. There is no pipeline per connector and none per source.
- **The version is recorded per item.** A change is applied in batches, so one source is partly on
  the old version while the change runs, and a record per source would be too coarse. The registry stamps
  `pipeline_version` on every chunk it writes (§4.4) and returns it in the listing of a source's
  items (§2.3). The ingestion side keeps a copy per item (§4.3).
- **A version changes only on a major event** (D8): a change of parsing, admission or chunking that
  makes items stored under the old version incompatible with new ones or changes results
  significantly, or a different embedding model. Bug fixes and improvements to the current pipeline
  are part of that version and do not create a version. A version therefore names a compatibility epoch, not
  an exact recipe: two items of one version may have been processed by different revisions of the code.
- **The pipeline version names its embedding model.** Each pipeline version declares, in its code, the
  embedding model it uses, by name. A registry refuses a configuration that names another model (D50,
  §2.4.1). The digest of an installed copy of the model is a deployment fact, checked at bring-up, and is
  not part of this rule.

**Status.** Built: the per-item `pipeline_version` column of the state database, and `pipeline_version`
on every chunk, stamped by ingestion; every item and chunk carries the version it was made under (`p1` to `p3`, D86, D87). Built (v0.3, sessions B1 and B2): `pipeline_version` in the listing that the registry
returns to every source, and the ingestion side re-submits the items whose `pipeline_version` is older than the registry's (the scheduled ingestion run at most 200 per run, `rag.nas_ingest.resubmit_batch_size`).

**Two kinds of change, handled differently.**

| | Parsing, admission or chunking | Embedding model |
|---|---|---|
| What changes | The chunks | The vectors |
| Redoing it needs | The item's content, so its source submits the item again | Only the chunk `text`, which the registry holds in the payload (§4.4) |
| Old and new together | Yes. Both are valid chunks with comparable vectors, so the collection can hold a mix | No. A query is embedded once, and one query vector cannot be compared with the vectors of two models |
| Applied | Per item, in batches, as each source re-submits | To the whole collection, by the registry, without the sources |

- **A change of parsing, admission or chunking.** The registry announces its current version (§12). A
  source re-submits the items whose chunks carry an older version, when it is next reachable.
  The registry keeps no record of an item beyond its chunks and waits for no source, so the items of an
  offline source stay on the old version, and stay searchable, until that source returns.
- **A change of embedding model.** It is never applied item by item and the collection never holds
  the vectors of two models in one searchable set. The registry re-embeds from the stored `text`; no
  source re-submits and nothing is parsed again. The mechanism (a second vector or a second
  collection, and the switch between them) is defined when a second embedding model is chosen
  (§13.3).

**Rendering version.** A connector that renders its own format to text (§4.7) has a rendering
version of its own, kept on the ingestion side. A change to the rendering makes that source
re-submit the affected items. It is not a pipeline version change.

**Retrieval has no version on items.** A change to retrieval (§5.5), such as the fetch sizes, the
fusion, the reranker or the shaping of results, changes no stored data, so no item is on an old or a
new version of it. It is a change to the settings of the search service, and the labelled set is its
gate (§9.3).

### 4.2 Identity of an item

An **item** is one ingestable thing: a file, a session, a captured page or an upload. It is
split into many chunks (Qdrant points).

**The identity of an item is the pair (source, key).** The source is the configured connector
instance the item comes from (§4.7). The key is the item's natural key, in the format its connector
defines. A key is unique within its source and makes no claim outside it: the same path on two
machines is two items, in two sources.

**Status.** Built: the keys below, and the `ragnart://<project id>/<path>` key of a ragnart project's managed
files in `resources/` and `collateral/` (v0.4a session 2, §4.5). Built (v0.3): the source is part of the identity.
Every item carries its `source_id` (§4.3, §4.4), and delete and replace filter on `source_id` and key. An endpoint item's `source_id` is the source whose secret submitted it, never a value from the request (§12; built, v0.3). The three registry sources share one state database; the endpoint sources keep theirs on their host (§4.8). Every delete and replace filters on `source_id` as well as the key, so a key is unique within its source.

| Connector | Item | Key |
|---|---|---|
| Filesystem | File | Full path, e.g. `<crawl root>/…/report.pdf` |
| Claude Code | Session | `claude-session://<session uuid>` |
| Claude Code | Subagent transcript (direct or workflow agent) | `claude-session://<session uuid>/agent-<id>` |
| OpenCode | Session | `opencode://<session id>` |
| Filesystem | File in a ragnart project's `resources/` or `collateral/`: added file, kept capture, note, collateral | `ragnart://<project id>/<path relative to the project folder>`, e.g. `ragnart://3f9c2e1a-…/resources/report.pdf`. The origin of a copy or a capture is recorded in the project's provenance (§4.5) |

**Claude Code transcripts.** The scanner derives the key from the transcript's path
(`claude_jsonl_key()` in `ragnart/scanner.py`). Workflow journals are excluded: a journal is an
orchestration log, not a conversation, so the scanner never discovers it.

| Transcript path (under `~/.claude/projects/<project dir>/`) | Key, or outcome |
|---|---|
| `.../<uuid>.jsonl` (main session) | `claude-session://<uuid>` |
| `.../<uuid>/subagents/agent-a1bbf3e4e190989ea.jsonl` (direct subagent) | `claude-session://<uuid>/agent-a1bbf3e4e190989ea` |
| `.../<uuid>/subagents/workflows/wf_08ea07fa-b92/agent-<id>.jsonl` (workflow agent) | `claude-session://<uuid>/agent-<id>` |
| `.../<uuid>/subagents/workflows/wf_08ea07fa-b92/journal.jsonl` (workflow journal) | Excluded: not indexed |

A subagent transcript's payload `session_id` is still the parent session's uuid. A journal row
already in the state database is removed by the normal deletion path (§10.2) once the scanner no longer discovers it.

**One session, one item.** A session's uuid can be found in more than one transcript file: for example in two Claude Code project folders after a session was copied, or in a git worktree. The copies are one item. The newest copy by modification time wins; an exact tie goes to the greatest path. The winning copy's path is the item's `origin_path` (§4.3). The other copies are duplicate locations and are not indexed. This is the Claude Code connector's duplicate rule (§4.7), and it holds within one source: the same uuid submitted by two sources is two items.

**One turn, one place** (built for Claude Code sessions, NB-6). A forked session copies the turns of the session it was forked from, under its own session id, and keeps each copied turn's message id (verified with Claude Code 2.1.327). Without a rule the shared turns would be found twice in every search. A message id held by several sessions of one source belongs to one of them, by the first rule that applies: (1) the session that a copy names in its `session_id` or `requestSessionId`, which a fork's copied turns keep from their parent, if that session holds the id; (2) otherwise the root of the fork relation among the holders, a session whose turns name another holder being that holder's fork; (3) otherwise the holder with the earliest first turn, times normalised to UTC, ties to the smaller session key. The owning session indexes the turn, and every other session renders without it. A turn without a message id is always kept, and a session with no shared message ids is indexed as before. The owner depends only on what each holder recorded, not on the order of the scans. When a session gains or loses turns it owns, only that session is re-sent. A fork indexed before this rule is re-sent once without its copied turns; its parent is not. The rule was checked on 66 real transcripts (63 sessions, 516 shared message ids): rule 1 decided 376, rule 2 140, rule 3 none. The recorded facts are in `rag_state.db` (migration 8, §4.8) and in the endpoint's state database (schema version 2). The OpenCode equivalent is not verified, and OpenCode sessions are not deduplicated.

Three kinds of identifier exist, and only the natural key, within its source, serves as identity:

| Kind | Example | Why it is or is not the key |
|---|---|---|
| Natural key | path, session id | Already exists, and is unique per item within its source: needed to delete the item's chunks, cite it, and place it in a project |
| Content hash | MD5 of the bytes | Not unique per item (identical copies collide) and changes on every edit; stored as an indexed **attribute** |
| Surrogate id | a generated UUID | Adds a mapping table but no capability: keeping it stable across a move needs the content hash anyway. Only useful for references held outside RAGNART; not used for items |

The file name alone is not a key: of 11,772 indexed NAS files, 6,495 names are distinct and
7,204 files (61%) share a name with another file (`README.md` 219 times,
`Timeline--meeting-notes.md` 254 times).

**Key, locator and display are three things**, and each connector defines its own (§4.7):

| | What it is | Guarantee |
|---|---|---|
| Key | The item's identity within its source | Unique within the source |
| Locator | What the connector needs to read the item's content (`origin_path`, §4.3) | Meaningful to its own connector only. It is opaque everywhere else, it never leaves the ingestion side, and the only valid operation on it is to hand it back to that connector |
| Display | A label for people: a file name, a session title | None |

For a file, the key and the locator are the same path. For a Claude Code session they differ: the
key carries the session uuid, and the locator is the transcript's path. For a file in a ragnart
project's `resources/` or `collateral/` they differ too: the key carries the project id and the path within the
project folder, and the locator is the file's full path, so a move of the project folder changes the
locator only (§4.5). No format is universal: a
key or a locator makes no claim outside its own source.

**Moves.** A move of a ragnart project's folder is not a move of its files: their keys do not change,
and the sync rewrites their locators. Moving a file within a ragnart project's `resources/` and
`collateral/`, and moving any other file, is a move in the following sense; for a file of a ragnart
project, the commit plays the part of the sync. A move is a one-to-one match within one sync of one source: exactly one completed file that vanished
and exactly one new file share a non-empty `content_hash`, and that hash is not the empty-file MD5
(`d41d8cd98f00b204e9800998ecf8427e`). Session keys never take part. Any other case is a deletion
plus a new item: several vanished or several new files with the same hash, a tombstoned item (§10.2),
or a file that was both moved and edited between two scans, whose hash changed. A move rewrites the
key in one operation in the state database and in the `source_path` payload of its chunks; nothing
is re-embedded. A source on another host asks the registry for the payload change (§2.3). A move is not
counted by the mass-delete guard (§10.2, rule 3).

**Sessions** are keyed by session id because their files move: `~/.claude/scripts/
project-chats.sh` relocates a session's `.jsonl` between Claude Code project folders. With the
session id as key, such a move changes only where the transcript is read from (`origin_path`). A session's place in a
notebook is its folder (D77), so the move changes nothing there either.

**Hashing** is MD5 (change, move and duplicate detection, not security). A file of a filesystem source is hashed when
the scan first discovers it, so that a move can be found in the same sync, and ingestion hashes it
again when it writes the item's chunks. A file that cannot be read at discovery is queued without a
hash, and it cannot take part in a move until ingestion sets one. OpenCode items have no hash.

### 4.3 Per-item metadata (state database)

One row per item in the `ingestion_queue` table of a state database. A state database belongs to one
ingestion host and covers the sources that host runs (§2.3, §4.8). Today there is one per ingestion host, on the shared data root,
opened by that host. Changing a value here is cheap.

**Status.** Built. The columns exist in schema version 3 (§4.1), `source_id` included. New ingestion writes them, and the
metadata backfill and the source backfill (`utils/rag_source_backfill.py`) give existing rows the same values. OpenCode rows have no `size_bytes`,
`content_hash` or `hashed_at`: their content is read through the OpenCode API, not from a file.
`missing_since` is set by tombstoning and cleared when the item reappears (§10.2, rule 2).

| Field | Meaning |
|---|---|
| key | Natural key (§4.2), primary key; the column is `file_path` |
| `source_id` | The source the item belongs to (§4.7) |
| `source_type` | `file`, `claude_session`, `opencode_session`, `web_capture`, `upload`, `collateral`. `external` is a submitted item (§4.7), held in the registry's index and not in this database |
| `file_type` | Extension class: `pdf`, `md`, `txt`, …. For sessions: `claude_chat` (Claude Code), `opencode` (OpenCode) |
| `project_id` | The ragnart project whose `resources/` or `collateral/` holds the item (§4.5), or `global` for every other item (§4.6). A session is always `global`: no ragnart project includes it by reference (D83) |
| `owner` | Accountable person (metadata, §6) |
| `size_bytes`, `content_hash`, `hashed_at` | Change, move and duplicate detection |
| `first_seen_at` | When RAGNART first discovered the item |
| `modified_at` | Per type: file mtime; session = time of last activity; capture = fetch time |
| `ingested_at` | When its chunks were last written |
| `pipeline_version` | The ingestion side's copy of the version the registry stamped on the item's chunks: `p1`, … (§4.1) |
| `chunk_count` | Number of points written; used by reconciliation (§10.3) |
| `status`, `error_msg`, `skip_reason`, `retry_count` | Queue state |
| `missing_since` | Tombstone: when the item was last seen missing (§10.2) |
| `origin_path` | The locator (§4.2): where the item's bytes are read. A file of a filesystem source: the same as its key. A Claude Code transcript: the real `.jsonl` path (its key is `claude-session://…`). OpenCode: `NULL`, read through the API |
| `launch_dir` | Session launch directory: for Claude Code, the first non-empty `cwd` of the transcript; for OpenCode, `location.directory`. Recorded verbatim, never normalised, including a stale or deleted directory. Metadata only: no rule reads it. `NULL` for files |
| origin details | Sessions: `session_id` and `session_title` in the payload (§4.4); there is no separate session start-time field, `first_seen_at` is when RAGNART first saw the item. Files of a ragnart project: the origin of a copy or a capture (URL or original path, and when it was added) is in the project's provenance (§4.5), not here |

### 4.4 Per-chunk payload (Qdrant)

The payload is copied onto every chunk of an item, so it carries only what a search needs to
filter on or to display.

**Status.** Built. Every point carries `source_id`, `source_path`, `project_id`, `owner`, `source_type`,
`file_type`, `modified_at`, `ingested_at`, `content_hash` and `pipeline_version`, with the indexes in the
table below: keyword indexes on `source_id`, `source_path`, `project_id`, `owner`, `source_type`,
`file_type`, `content_hash` and `pipeline_version`, datetime indexes on `modified_at` and `ingested_at`:
ten indexed fields. The metadata backfill (`utils/rag_metadata_backfill.py`) gives existing points these
fields without re-embedding, and the source backfill (`utils/rag_source_backfill.py`) gives existing
points `source_id` and `pipeline_version` the same way. Also
carried: `file_name`, `chunk_index`, `text`, `parent_text`, `page`, `tag`, and on sessions
`session_id`, `session_title` and `project` (a folder or session name, not a project id).

| Field | Indexed | Purpose |
|---|---|---|
| `source_id` | keyword | The item's source (§4.7); with the key, the item's identity |
| key (`source_path`) | keyword | The key within the source; delete and replace by `source_id` and key |
| `project_id` | keyword | Access and scope filter |
| `owner` | keyword | Metadata, display, optional filter |
| `source_type`, `file_type` | keyword | Metadata filters |
| `modified_at`, `ingested_at` | datetime | Time filters |
| `content_hash` | keyword | Collapse identical copies in results |
| `pipeline_version` | keyword | The pipeline version that made the chunk, set by the registry (§4.1) |
| `chunk_kind` | — | `text` or `picture` (D86) |
| `generated`, `description_model` | — | Picture chunks only. `generated` is true when the description came from the model, false for an OCR-only picture; `description_model` names the pinned model (D86) |
| `file_name` / title | — | Display |
| `chunk_index`, `text` (child, embedded), `parent_text` (returned) | — | Content |

The connector type is not copied onto chunks: the store maps a `source_id` to its
connector (§4.8). The locator is not in the payload (§4.2).

Project tags are **not** copied into payloads (§4.5). The field `page` is real on picture chunks (the page for PDF, the slide for PPTX, and 0 for DOCX and standalone
images) and `0` on text chunks. The field `tag` (always empty) carries no information; it is either implemented
or dropped.

### 4.5 ragnart projects

**Status.** Built in v0.4a session 2 (`docs/Implementation-plan.md` §6, v0.4a): `ragnart init`, the managed
folders and `project.toml`; the `ragnart://` keys of managed files; membership by location in `resources/` and
`collateral/`; the notebook reference index for `Resource-<n>` and `Collateral-<n>`; the registration in the
store's `projects` rows, and the scheduled ingestion run's handling of project folders; the name rules. Not built (N):
sessions in a notebook (NB-6 to NB-9). References are dropped (D83). Built in NB-B7 (2026-12-08): the inbox, with
capture, keep, drop, note and gc (§7.3, §7.5). Built in NB-B4 (2026-12-08):
`init --from`, `mv`, `rm`, `fsck`, and the marker guards (NB-1, first part). There is no `ragnart repair` (D81), and a
move across sources is NB-13, not built. Built before v0.4a: marker discovery by the walk of the crawl roots, tags, and
the publication
and removal of ragnart projects through the store tables (below). Items outside the managed folders of a
ragnart project are `global`. The RAGNART repository holds no ragnart project. Built (NB-B6, D77): `init --dir` and the
registry rule for creation. Built in NB-B4 (D81): `init --from`'s fork mechanics, the no-`repair` rule and labels
surviving a rename.

**What a ragnart project is: a notebook.** It is the self-hosted counterpart of a NotebookLM
notebook (§1).

- **Many per topic.** "ACME-Q1" and "ACME-Q2" are two ragnart projects. A topic is a tag
  (`customer = "ACME"`), never a folder.
- **Material is added, removed and curated** (§7.3).
- **Questions are answered from it**, librarian-style: facts, references and quotes (§8).
- **Collateral is produced from it**: a summary, a commented index of its material, a presentation
  (§7.3).

**How it is built: a folder, as a git repository is.** Git is the model for the mechanics, not for
what a ragnart project is (§1.2).

```
ACME-Q1/                  the project folder, created by `ragnart init ACME-Q1`
  .ragnart/               state and metadata only, as `.git/` is (below)
  inbox/                  captured material, not indexed, expires (§7.5)
  resources/              the material: copies (added files, kept captures, notes)
                          (sessions, ragnart projects); indexed
  collateral/             documents produced from the material; indexed as derived material (§7.3)
  draft.docx              external: not part of the ragnart project, and not indexed
```

**`ragnart init <name>`.** It creates the folder `<name>` in the directory given with `--dir`, or exactly the folder
given with `--folder <path>` (its parent must exist and the path must not; the two are exclusive), at any path the client
can write to (§2.4.4), and inside it `.ragnart/`, the managed folders, `drafts/` and a `project.toml` holding `name`, a new `id`,
`grounding = "strict"` and `capture = true`. It prints them, and publishes the ragnart project's record to its index registry at once (§2.3, §12); the
published record is the registration ("Registration" below). It is `git init <dir>`,
with two differences: the name is required, and a folder `<name>` that already exists is refused. There is no crawl-root check: the owner is the crawl-root mapping of the crawl root that holds the folder, or the
sole `users:` entry of `ragnart.yaml` otherwise (§2.4.4), and `init` registers the notebook on its index registry
through the API. If the folder cannot be created after the record was
published, the record is withdrawn again.

- **`init` is not a commit.** It indexes nothing, and nothing is created in Qdrant: a `project_id` is a
  value in the payload of chunks, and a new ragnart project has none. Its first chunks come from its
  first commit.
- **The record is published at `init`, not at the next sync**, so that search knows the ragnart
  project at once: a search at scope `project` answers "no good hits" instead of HTTP 422, and the
  registry's "one home" gate knows the `id`. When the registry cannot be reached, `init`
  still succeeds, says that the record is not published, and the next commit or sync publishes it. A
  new `id` is a fresh UUID, so the delay cannot cause a collision.

- **The current directory has no meaning.** It is only where the folder is created. A ragnart project
  created under `ACME/` has no relation to `ACME/` or to its files, and it can be moved anywhere
  later.
- **`init` never changes what is indexed.** The folder is new and empty, so nothing that already
  existed is adopted.
-  `ragnart init <name> --dir <dir> --from <notebook>` creates a ragnart project with a new `id` and a copy of the
  material and settings of another (built, NB-B4, D81; `<notebook>` is a path or a local name). A folder copied by hand
  keeps the `id` of its original and is refused ("Copies" below). The fork copies the resources byte-identical with
  their provenance, the settings and tags, and the labels with their counters; drafts and collateral only with
  `--with-drafts` and `--with-collateral`; the inbox and `.claude/` never.
- **A ragnart project is created from inside a session**, by the agent following the `/ragnart`
  skill, which runs `ragnart init` and then adds the session to the new project (§7.3). Creation from
  a shell is the exception. `init` behaves the same either way: it knows nothing about sessions.

**Content: what the ragnart project manages.**

- **Its managed folders are `inbox/`, `resources/` and `collateral/`.** Its material is the content
  of `resources/` and `collateral/`, which its commits index; `inbox/` holds its working material,
  which is never indexed. Membership is by location: a file placed there by hand belongs to the
  ragnart project as one placed by `ragnart add` does, and a file removed from there leaves it
  (§7.3).
- **`drafts/` is a folder beside them that is never indexed.** It holds the agent's working documents (D69, D92). `ragnart mv`
  renames a draft within `drafts/` with no commit, and a commit drops the target-time record of a draft whose file is
  gone (D92(h)).
-  **Its resources are copies**: a file, a folder or a page, held in `resources/` or `collateral/` ("Resources: copies"
  below). A session or another ragnart project is not a resource (D83).
- **Every other file in the project folder is external.** The ragnart project does not know it, as
  git does not know an untracked file, and it is not indexed: the global crawl does not enter a
  project folder (§1.2, deviation D).
- **Nesting has no meaning.** A ragnart project whose folder lies inside another one's folder is
  external content to the outer one. The outer one neither contains it nor includes it in its scope,
  and it is not its parent: a ragnart project has no parent. A file belongs to the ragnart project
  whose managed folders hold it.
- **No marker changes what is indexed.** `init` is the supported way to make a ragnart project, and
  its folder is new. A marker that `init` did not make (written by hand, copied in, or `.ragnart/`
  moved out of a project) is accepted only in a folder that holds no indexed `global` item
  ("Registration" below). Otherwise the crawl would stop at it, and the folder's content would leave
  the index.
- **A code repository is not a ragnart project.** Its files are `global` material, found by the
  global crawl. A ragnart project about a repository is a folder of its own, created by `init`, and
  the sessions held in the repository are added to it explicitly (§7.4).
- **There is no mode.** `project.toml` has no `mode` key (§7.2).

**`.ragnart/`: state and metadata only.** It holds what would be lost if the project folder were
copied to another host and every RAGNART database were empty: what the operator wrote, and what was
recorded at the moment of a project action. Everything that can be rebuilt is kept elsewhere.

| Content | Written by | Holds |
|---|---|---|
| `project.toml` | The operator, and `init` once | Identity, settings and tags (below). Only `ragnart mv --name` rewrites its `name` key (D2b, D81); RAGNART never rewrites it otherwise |
| `provenance/` | RAGNART: `add` and keep (§7.3) | Format 1, one file per copy that RAGNART placed, named by its label. Its `origins` is a list, the first being the primary (D84); `origin` mirrors the primary, so a reader of `origin` alone still works. Each origin is `{"kind": "item", "registry", "source_id", "key"}` when the original is an item, `{"kind": "page", "url", "fetched_at"}` for a saved page, `{"kind": "external", "uri", "parent", "title", "accessed_at"}` for a file added with `--origin` (D72, D73; `parent` and `title` null when not given), `{"kind": "note", "created_at"}` for a note saved by `note`, or `{"kind": "path", "path"}`, the path it was copied from, otherwise; and when it was added. `add --primary` promotes an origin, and a URI added to a path, draft or note primary takes over as primary (D84). A capture has no entry here until it is kept: its origin is in its inbox sidecar (below). The folder is the authority on what exists. An entry is reported by `ragnart status` (`provenance without a file`) when no index item holds its label and either its file is gone or its file is held by an index item under another label (a file re-added under a new label; D77). A file on disk that no item holds, with its entry's label unused, is not reported (an uncommitted `--no-commit` copy); a file placed by hand has no entry; otherwise an entry is ignored |
| `index.json` | RAGNART: `add` and `commit` (§7.3) | Format 2, as built (CF-1; format 1 of v0.4a is migrated to it by `utils/rag_notebook_index_migrate.py`, and `read_index` refuses any other format): the notebook's index `registry` at the top of the file, the next counter of each label type, and one item per file that `add` or `commit` has placed or found in `resources/` and `collateral/`: its label, path, key, and `registry` (the registry of each row, copies included), the content hash of the bytes it submitted, its outcome (`indexed`, `refused`, `failed`, `pending`) and reason, and when it was updated. The index's `generation` is the notebook's commit generation: each commit bumps it under the commit lock, right after it reads the index (R4, §10.6); an index without the field reads as 0. An optional `deletes_requested` list of `{key, requested_at}` holds the keys whose delete a commit has sent while the registry still lists them: a commit neither sends nor counts such a key again, a key is forgotten once the listing no longer shows it or its file is back, and a failed delete is not remembered (so it is retried); an index without the list has none, and the format is unchanged. It is the commit's state and the notebook reference index (§4.5, "The notebook reference index") |
| `inbox/` sidecars: `.ragnart/inbox/<name>.json` | `capture`, and `add` of an inbox item (§7.3) | One per inbox item, format 1: `path` (`inbox/<name>`), `origin` (a page origin: `url`, `fetched_at`), `title`, `captured_at`. A capture reserves no label and has no provenance entry until it is kept; keep, drop and gc remove the sidecar with its item |
| `dropped/` | `drop` (§7.5) | Items set aside until the grace period ends (7 days from the drop). Each has a sidecar `.ragnart/dropped/<name>.json`, format 1: `path` (its former path), `origins`, `label` (former, or null), `dropped_at`, and `captured_at` and `title` when it had them. `add .ragnart/dropped/<name>` restores it under a fresh label |
| `capture.log` | The Claude Code capture hook, which appends the output of each detached `ragnart capture`; `gc` trims it | Diagnostic only. When it exceeds 1 MiB, `gc` (at every commit and as its own verb) rewrites it atomically to its last 256 KiB, cut at a line boundary (§7.5) |

`.ragnart/` never holds parsing results, chunk counts or pipeline versions: they belong to the state database of
the ingestion side and to the registry (§2.3, §4.8), and a second copy could disagree with them. `index.json` keeps the
content hash of each file that a commit submitted, so that a file is not submitted again while its bytes are
unchanged, and that a refused file is not resubmitted until they change (§10.6, R1, R2). It never holds a session's
scope or grounding either: they belong to one session, not to the ragnart project ("Sessions" below). RAGNART
writes into `.ragnart/` one file per entry, created atomically, and never rewrites a shared file, except
`index.json`: it is rewritten whole, atomically (a temporary file, then a rename), while `.ragnart/commit.lock` is
held (§10.6, R10).

```toml
name = "ACME-Q1 strategy"          # required, human-readable
id   = "3f9c2e1a-6d1b-4c0e-9a57-2b8f0c4d7e11"   # written by `ragnart init`; never edited
grounding = "strict"               # optional: default grounding in this project (§8.2)
capture = true                     # optional: ambient capture into the inbox (§7.3)
inbox_expiry_days = 30             # optional: lifetime of an inbox item (§7.5)
customer = "ACME"                  # optional tags: any key = value
segment = "ISV"
```

**`id` is the immutable, unique ragnart project identifier.** It lives inside `.ragnart/`, so it
travels with any move or rename of the project folder.

**Address: the name.** People and commands refer to a ragnart project **by its `name`**
("ACME-Q1"), which is unique across the store, compared without regard to case. The `id` is
its identity; the name is how it is addressed.

**Status.** Built (v0.4a session 2): `projects.name` is unique without regard to case, by a unique index on the
name of the store (`COLLATE NOCASE`). A name containing `/` or `:` is refused at publication (HTTP 422).
A name that the registry holds for another `id` is refused at publication (HTTP 409), and `init` refuses it before
it creates anything. A scope term `name:<name>` is resolved case-insensitively (§8.8).

- **The path of the folder is metadata.** It says where the folder is now, on which source, and it
  changes whenever the folder moves (§4.2). A path still selects ragnart projects by where their
  folders are (§8.8), but a name, an `id` or a tag is the stable way to refer to one.
- **Uniqueness is checked when the record is published** (§2.3, §12). `init` refuses a name that the
  store already holds. When the registry cannot be reached, `init` succeeds, and a name found
  taken at the first publication is reported on every sync, and the record is not published, until
  the operator renames the ragnart project. A name changed in `project.toml` to one already taken is
  refused in the same way, and the store keeps the last good record (marker guards, below).
- **The folder's name is `name` at creation.** The two may diverge afterwards: `name` in
  `project.toml` is the authority.

**Resources: copies.** Every item of a ragnart project's material is a resource, in `resources/` (or `collateral/`,
§7.3). A resource is a copy: the file itself, held in the managed folder.

**Status.** Built (v0.4a session 2; the fork, the moves and the rename rule in NB-B4). A reference to a session, to a
ragnart project or to an item of another registry is dropped (D83): no code writes the `project_references` table of the
store, which stays empty and unused, and the reserved `scope` key of `project.toml` (§8.8) carries the extra scope
terms.

| Form | For | Held in `resources/` as |
|---|---|---|
| **Copy** | A file of the notebook's index registry, or a folder; a web page, captured; a note or collateral made in the notebook | The file itself, with its origin in `.ragnart/provenance/` |

-  **Files are snapshotted, within one registry.** A file of the notebook's index registry is copied into `resources/`
  and
  ingested from the copy, as part of the ragnart project (§7.3). The original may be edited, moved or deleted, and the
  ragnart project must not change or lose material when that happens. A web page is captured for the same reason (§7.3). A cached resource is re-fetched only by `commit --refresh`, and only when a connector claims its origin; a non-cached resource keeps a pointer and no copy (D100).
- **A file of another registry is not added.** `add` refuses it, and the notebook records nothing about it (D83).
- **Material made in the ragnart project**, notes and collateral, is written into its managed folders.
- **One verb for files.** `ragnart add <item>` adds a file, a folder, a page or an external file with its origin to the
  current ragnart project, and only to it (§7.3). A session or another ragnart project is not added (D83).
-  **A symbolic link is a filesystem construct.** How a file reached through a symbolic link is ingested is a matter of
  the
  filesystem connector, as for any file (§1.2, deviation C; §4.7).

**The notebook reference index.** **Status.** Built in v0.4a session 2 for `Resource-<n>` and `Collateral-<n>`, in
`index.json` (the table of "`.ragnart/`: state and metadata only" above). A label is assigned when the file enters the
index: `add` assigns it when it copies the file, and `commit` assigns it to a file it finds in `resources/` or
`collateral/` that has no index item, as a file placed by hand. Each file in a managed folder gets a stable label that a
cited passage keeps across a conversation. The labels are whole words, one sequence per type: `Resource-<n>` for the
files
of `resources/`, `Collateral-<n>` for `collateral/`. There is no `Inbox-<n>` sequence: an inbox item has no label
until it is kept, and a keep allocates the next `Resource-<n>` (D84). There is no reference label (D83). A number is never reused. A file renamed within its content
folder
keeps its label when its content hash matches one-to-one in the same commit (D81); otherwise it gets a new number, and
gaps
are tolerated. The index is a table in `.ragnart/` with a format version (§14 D43); the managed folders stay the
authority
for what is in the notebook (§14 D33). A search result's `id` (§8.7) is a different thing: a plain integer, valid within
one
response only (§14 D47). A hit from a notebook item carries its label next to that `id`.

**Sessions.** A Claude Code or OpenCode chat session relates to a ragnart project by its location alone.

-  **A session works in at most one ragnart project, its current project, for its whole life.** A session gets its
  current
  project once: when it starts in a project folder (the session-start hook, §7.4), when it creates a ragnart project, or
  when it opens an existing one (§7.3). It never changes it. The `ragnart` commands it runs act on its current project
  only.
- **The current project is decided by location.** A session's current project is the notebook that holds the session's
  folder (D77): the session's folder is the transcript's folder, which `/cd` moves. A session started in, or moved by
  `/cd`
  into, a project folder works in that notebook. Nothing is written into the notebook for it, no `--working` flag
  exists,
  and no lookup of a session id is made. A session is always on the host whose sources hold its ragnart project (§10.6,
  R14).
-  **There is no separate record of session state.** Three kinds of information meet in a session, and each has its
  place:
  the session's own data (turns, tool calls) belongs to its harness and is read by its connector (§4.7); the ragnart
  project's settings, including the `scope` key and the grounding, are in `project.toml`; the current project is the
  notebook the session's folder is in. A change of scope or grounding by the operator lasts for the conversation only:
  after a compaction or a resume, the session falls back to the ragnart project's defaults, and the status line shows it
  (§8.4).
-  **Ingestion does not change.** Every session is ingested by its connector as one `global` item of its owner, keyed by
  its
  id (§4.2). A ragnart project that a session works in does not change how that session is ingested.
-  **A session started in a project folder works in that ragnart project.** The session-start hook (§7.4) finds the
  closest
  `.ragnart/` at or above the session's folder and enters that ragnart project; it adds nothing to the project's
  material.
- **`launch_dir` is metadata only** (§4.3). No rule compares it with a project folder.

**Registration.** A ragnart project's folder may lie on a source that RAGNART can write to, inside or outside
the crawl roots, and under an excluded directory. **Status.** Built (v0.4a session 2) for a filesystem source that holds projects,
which homes the notebooks. Endpoint project support is not yet assigned to N or F.

- **The registration is the project's row in the store.** `init` publishes that row: `id`, `name`, `path`,
  `owner` and `home_source_id`, in the `projects` table (§4.8). The scheduled ingestion run reads the registered rows of its
  source from the store, and no table of `rag_state.db` holds a registration. On every run the marker of
  each registered folder is read at its registered path, also when the folder lies outside the crawl roots or
  under an excluded directory.
- **The walk does not enter a project folder.** The marker is read before the walk prunes a directory's children,
  so a rule on the children cannot hide it. A folder whose marker is taken is not crawled: neither its files nor
  its subfolders are entered (§1.2, deviation D).
- **Every marker the run takes is published on every run.** The publication is idempotent: a record that has not
  changed is sent again without effect.
- **A marker the walk finds that is not registered** is decided by its `id`:
  - a known `id` at a new path is a copy ("Copies" below) when its registered path still carries a marker
    with that `id`; otherwise it is a registered ragnart project that moved, and the store takes the new
    path. Built (v0.4a session 2). The locators of its managed files are not rewritten: that is NB-13 ("Moving" below);
  - an unknown `id`, in a folder that holds no indexed `global` item, is registered as a new ragnart
    project;
  - an unknown `id`, in a folder that holds indexed `global` items, is refused. The sync logs an
    ERROR on every run until the marker or the content is removed, and walks the folder as if the
    marker were not there, so nothing leaves the index. Turning an existing folder of material into
    a ragnart project is not supported: `init` a new one and `add` what is wanted, which copies it.
- **`.ragnart/` is never ingested**, whether its folder is a ragnart project or a refused one:
  `config/ragignore` excludes it.
- **No `ragnart repair`.** A project folder moved by hand is re-registered by the first `commit` in it; NB-1's
  tombstone covers the gap in between (D81).
- A marker with the reserved id `global` is logged at ERROR and ignored.
- `scope`, `grounding`, `capture` and `inbox_expiry_days` are reserved keys: they are not tags and
  are not stored. The `/ragnart` client (NB-18) reads them from `project.toml`.

**Keys of managed files.** Built (v0.4a session 2). A file in a ragnart project's `resources/` or `collateral/` is keyed
`ragnart://<project id>/<path relative to the project folder>`, and its full path is its locator
(§4.2). Its key does not change when the project folder moves. Every other file, including an
external file in a project folder, keeps its full path as its key.

**One home.** A ragnart project lives in exactly one place: one index registry and one path (§2.4.4). Built (v0.4a): one source and one path. Built (CF-1): the index registry, recorded in `.ragnart/index.json`; the store of that registry homes the notebook's row on that registry's filesystem source, including for a notebook outside every crawl root.

**Status.** Built: `home_source_id` on each project in the store, and one source holds ragnart
projects, with a duplicate rule within one scan ("Marker guards" below). Built (v0.3): the
write-time gate: a project id homed on another source is refused with 409 first, and then a publish request from a source whose project support is not built (every source but a filesystem source that holds projects; endpoint project support is not yet assigned to N or F) is refused with 409 (§12), so no endpoint source homes a project. The filesystem source publishes its records through `POST /v1/projects` (v0.3, session B2).

- **The source is tree-shaped and writable.** RAGNART writes `.ragnart/` and the managed folders
  (§7.3). A source that RAGNART can only read cannot hold a ragnart project, and its items are `global`
  (§4.6).
- **Sharing is a grant, never a replica.** A ragnart project that several people use lives on a
  registry source (§4.7), and each of them holds a grant on it (§6.3). It is not copied to their
  machines, and no machine ingests it a second time. A ragnart project on an endpoint source belongs
  to that source's owner and is not shared.
- **A second sighting of a project id is refused.** A project id that is homed on one source and is
  then published by another (§12) is refused and reported; the registered home keeps it. The cause
  does not matter: a cloned repository, a restored backup and a folder synchronised between machines
  all carry the marker with them. The managed folders under the refused marker are ordinary folders:
  their files are ingested as `global` items of their owner, under the exclusion rules.

**Moving a ragnart project.** Built (NB-B4, D81) for a move on one source. `ragnart mv` moves a file within a content
folder, or the notebook folder itself, and commits (§7.3). The keys are project-relative (`ragnart://<project id>/<path
in
the project>`), so a folder move rewrites no key: nothing is matched by hash and nothing is re-embedded. A folder moved
by hand
is found by the next sync at its new path, which gives its `projects` row the new path; until then its marker is not
found,
and the marker guards apply.

- **To another source** (not built, NB-13): only by `ragnart mv <project> <destination>`. It copies the project folder,
  verifies the copy, releases the old home and claims the new one. The registry rewrites the `source_id` of the managed
  files' chunks (§2.3), so nothing is re-embedded, there is no window in which the `id` is refused, and grants on the
  `id`
  survive. A project folder moved by hand to another source is refused there as a second sighting. The destination must
  be
  a writable source with a running ingestion side (§2.3).

**Copies.** A project folder copied by hand carries the `id` of its original. **Status.** Built (v0.4a session 2)
for a filesystem source that holds projects. A marker at a path other than the registered one is a copy when the registered path still
carries a marker with that `id`. The copy's marker is logged at ERROR on every run and is not published, and its
folder is not crawled, so its files do not become `global` items. The registered path keeps the `id`. A marker at
another path whose registered path no longer carries the `id` is a move ("Registration" above). Also built: two
markers with one id in one scan keep the first in walk order, and the others are logged at ERROR and ignored.
Across sources the copy is refused as a second sighting. `ragnart init --from` (built, NB-B4, D81) is the way to start a
ragnart project from another.

**Marker guards.** A ragnart project is protected as an item is (§10.2): a marker that cannot be
read, or that is not seen, neither removes the ragnart project nor changes what it holds.

**Status.** Built (NB-1, first part; NB-B4). The scan reads each registered project's marker three ways: found,
unreadable
(the file is there but is not valid TOML, or `name` or `id` is missing or not a string), or missing. Each sync then:

- **A malformed marker of a folder that holds no registered ragnart project** (invalid TOML, or
  `name` or `id` missing or not a string) is logged at ERROR and ignored. The folder holds no ragnart
  project.
- **A registered ragnart project whose marker turns malformed or unreadable keeps its last good
  record.** Its folder is not crawled, the planner leaves its row and its items untouched, and the sync logs an ERROR on
  every run until the marker can be read again. The reason is that of deviation G (§1.2): a rule that cannot be read
  must neither admit nor delete.
- **A registered ragnart project whose marker is not found is tombstoned, not removed.** The sync sends
  `POST /v1/projects/missing` for it, and the store sets its `missing_since` once: a later mark keeps the first time.
  Its
  record, its tags and its items stay as they are, and its points stay searchable, during the 24-hour grace period. The
  first sync at least 24 hours after `missing_since` removes it: its managed `ragnart://` items are deleted through the
  API, then its `projects` row and its tags go (`POST /v1/projects/remove`). A refused deletion keeps the project, and
  the
  next run retries it. A marker found again before that clears the tombstone: the publish of the project resets
  `missing_since`. As for items, this happens only when no root was skipped, and with `--user` only for that owner's
  ragnart projects (§10.2, rule 1).
- **Removal.** The ragnart project's `projects` row and its tags go. A file still in a managed folder of a removed
  ragnart project is an ordinary file: it is ingested as a `global` item under its full path, and its `ragnart://` item
  follows the deletion rules of §10.2.
- **Two markers with one id in one source.** The registered path keeps the id, and the other marker
  is logged at ERROR and ignored. This is the rule of "One home" above, applied within a source. When
  neither path is registered, the first in walk order keeps it. When the registered path has no
  marker any more and exactly one other marker carries the id, the ragnart project has moved.

**Tags** are arbitrary `key = value` pairs: every key except the reserved `name`, `id`, `scope`,
`grounding`, `capture` and `inbox_expiry_days`, and except `mode` and `inherit_access`, which stay
reserved and ignored so that a `project.toml` written before this model does not gain a tag. They are
stored as rows `(project_id, key, value)`. On each sync the tag set read from `project.toml` replaces
the stored set: changing `industry = "ISV"` to `segment = "ISV"` deletes one row and adds one, for
the same `project_id`. A tag filter is resolved to a set of ragnart project ids in the database
before the search, so tag changes never touch Qdrant.

**Tables.** The store (§4.8) holds `sources` (id, kind, connector, owner binding or owner, and `secret_hash`, the
SHA-256 of an endpoint source's secret), `projects` (id, path, name, owner, `home_source_id`, and `missing_since`, the
time a registered project's marker was first not found, NULL while it is seen; also the reserved `global` row, §4.6),
`project_tags`, `project_references` (unused: no code writes it, and no migration removes it, D83) and `grants` (§6).
The tables have no `parent`, `mode` or `source_links`. No code writes `project_references` or `grants` yet, and
`projects.name` is unique without regard to case (built, v0.4a session 2; see Address: the name, above).

These tables are records published for retrieval: scope resolution and the project listing read them
(§8.8, §12). `project.toml` stays the authority. Their place is the
store (§4.8), where `projects` also records each ragnart project's home source and each ingestion
side publishes its records (§12). Built today: the filesystem source's sync publishes its project records, marks a
missing
one through `POST /v1/projects/missing`, and removes them through `POST /v1/projects/remove`; the API writes the
`projects`
and `project_tags` tables, and the search service reads the store read-only. Endpoint sources cannot publish (§12).

**Items outside ragnart projects** are ingested and searched exactly as in the single-user RAG. Every
item that is not in the managed folders of a ragnart project follows the baseline data model (§4.6)
and the current RAG retrieval semantics, now and in the future.

### 4.6 Baseline data model

Every item outside every ragnart project follows the baseline data model. An item inside one follows
§4.5. The baseline model stays the model for every item not placed in a ragnart project, now and in
the future.

**Status.** Built. An item outside every ragnart project carries `project_id` `global`, and its
retrieval is the existing RAG's.

#### (a) What it is

The data model of every item outside any ragnart project. Today that is all items: filesystem-source files, Claude
Code sessions and subagent transcripts, and OpenCode sessions. In future it is every item not placed
in a ragnart project.

#### (b) Its data model

- **Natural key and location.** The natural key of §4.2, within the item's source, is the identity. `origin_path` (§4.3) is
  where the item's bytes are read. A session's uuid is one item even when several transcript files carry it (§4.2).
- **Owner.** Taken from the registration of the item's source (§4.7). For the built sources that is
  the crawl config (`ragnart.yaml`): the owner mapped to the crawl root or
  `claude_chats` root the item was found under. The owner is metadata, and for `global` items it
  also decides access (§6.5).
- **Item-level metadata.** The fields of §4.3, including `size_bytes`, `content_hash`, `modified_at`
  and `ingested_at`.
- **Launch directory.** Sessions carry `launch_dir` (§4.3), recorded verbatim and never rewritten or
  normalised, including a stale or deleted directory. It is metadata only. Files have none.
- **`project_id` is `global`.** One reserved value for every item outside a ragnart project. It is one
  value, not one per owner: tenancy is already carried by `owner`. It is not one per source either:
  the source is a separate field (`source_id`, §4.4), so the baseline items of one source are the
  items with `project_id` `global` and that `source_id`.
- **Reserved project row.** The `projects` table holds a row with `id` `global`. It has no path, and
  nothing inherits from it.

#### (c) Retrieval semantics

- Such items are searched by scope `all`, filtered by owner and file type exactly as `GET /v1/search`
  filters them today: by the requesting user's items and the shared owner's items when a user is given, and
  by the requested file types.
- Scope `project` never reaches `global` items, because they belong to no ragnart project.
- A path term in a `<selection>` names ragnart projects only (§8.1). Path selection over `global`
  items is not scheduled, and it stays out of the design: a path would need a per-item list of ancestor
  directories, an item can be reached through several paths (§1.2, deviation C), and a path goes stale
  when its item moves.

#### (d) Access

The owner rule governs `global` items, permanently and by design (§6.5): an item's owner may read it,
and anyone may read an item owned by the shared owner. Grants govern items in ragnart projects, once any
exist (CF-5). These are two deliberately distinct access rules.

#### (e) Backwards compatibility

Retrieval is unchanged: `/rag` (§8.9) and `GET /v1/search` return what they returned before, with the
same owner and file-type filters. With no ragnart project defined, RAGNART is the existing single-user
RAG.

#### (f) What a crawl root is

A crawl root is a traversal starting point inside a filesystem source (§4.7), plus the owner mapping,
and nothing more. A root is not a source: a filesystem source is one source with several roots. There are no root
ragnart projects, no per-owner `sessions` ragnart project, and no attachment of items to a ragnart
project by a common path ancestor.

#### (g) How an item comes to belong to a ragnart project

Within one registry, a file never passes from `global` into a ragnart project. It is copied into the ragnart
project's `resources/` (§7.3), and the copy is a new item, ingested as any file is. The original stays a
`global` item, and identical copies collapse within one registry's results (§9.1). A file of another registry is refused
(D83). A session never passes into a ragnart project either: it stays a `global` item, whatever folder it runs in (D83).

### 4.7 Connectors and sources

**Status.** The definitions and the contract are the design. Built: the three connectors below, as
scanners in `ragnart/scanner.py` and parsers in `ragnart/ingest.py`, run as three sources (a filesystem source, a Claude Code session source and
an OpenCode session source) by one ingestion host. The contract is a code interface in
`ragnart/connectors.py`; the three connectors are registered in the store, and the scanners and
parsers do not call the interface yet. Built (v0.3, session B1): two endpoint sources on another host, a filesystem source and a Claude Code source, run by the endpoint runner (`ragnart/endpoint.py`). Endpoint sources are registered with kind `endpoint`, hold no ragnart projects, and their items are `global`. OpenCode on an endpoint host: not built. Built (v0.3, session B2): the three sources of the scheduled ingestion run submit through the API. The filesystem source sends bytes. The Claude Code and OpenCode sources render a session with `ragnart/chat_render.py` on the ingestion side and send text, so the API accepts the `opencode` connector on its text route. A source without a fixed owner (the three sources of the scheduled ingestion run) sends the owner of each item, checked against the owners in `ragnart.yaml`; a source with a fixed owner (an endpoint source) cannot.

A **connector** is a type: the code that knows one kind of system. A **source** is one configured
instance of a connector: a system, a place in it, an owner binding and a credential. Three crawled sources
exist: the files of a filesystem source, the Claude Code sessions and the OpenCode sessions. The items of a
submitted connector have no crawled source: they are submitted to a store-only endpoint source (below).

**What a connector defines.**

| # | Element | Definition |
|---|---|---|
| 1 | Key | The identity of an item within one source, in the connector's own format. The connector states how stable the key is, for example whether it survives a move |
| 2 | Locator | What the connector needs to read the item's content. Opaque outside the connector (§4.2) |
| 3 | Display | A label for people. No guarantee |
| 4 | Enumeration | The items of the source, with a change token for each (size, modification time and hash for a file; the time of last activity for a session), and a **completeness signal**: whether this enumeration saw everything. Deletion rule 1 depends on it (§10.2) |
| 5 | Fetch | The item's content, in one of the two submission forms below |
| 6 | Traits, each optional | Tree-shaped exclusion (`.ragignore`, §1.2). Holding ragnart projects, which needs a tree and write access (§4.5). Resolving a location to the ragnart project that contains it (§7.4) |
| 7 | Duplicate rule | Its own rule for several copies of one item, when it has one |

The optional elements above are **traits** of a connector. The word **capability** is used only in the sense of
D93: an operation that a connector on this host enables for an item type, listed below.

**Capabilities on this host (D93).** A connector enables operations on the item types it handles, as the harness's file
tool enables reading and editing text files and its web search enables search. The operations are `read`, `edit`,
`live_edit`, `render`, `fetch` and `observe`; `cite` is reserved for a later capability. `fetch` is not declared: it is
the fetcher of the connector that claims the item (D91). `observe` is available for a URI as `ragnart observe`
(harness-reported) unless the card gives its own provider for it. A connector's capabilities live in the client card
(§2.4.3, D93), and no registry configuration takes them. A capability-only card entry, its `type` and `capabilities`
with no declaration key, enables the operations of a connector of any type: a built-in one, or one the configuration
declares. It never declares a connector, so it never claims an item or is submitted. A `skill` provider is found when a
folder of that name holding a `SKILL.md` sits in this host's skill folders: `~/.claude/skills` or
`~/.config/opencode/skills`, at up to three levels below (a synced skill is `~/.claude/skills/synced/<id>/<name>`), or
under `~/.claude/plugins` as a `skills/<name>` folder at up to six levels. Markdown and text, and a local file with no
extension, need no entry: the harness's native tools enable every operation on them, the same model as a declared connector enabling one.
An operation that no connector on the host enables is reported as not available on this host, with the reason. The
`ragnart capabilities <path|uri> [--json]` verb prints the table for one item (D93).

The connectors the verb sees are the connectors the registry configuration declares, when one resolves (`--config`,
`RAGNART_CONFIG`, or the pointer file, as for every other command), merged with the client card's connectors. A type both
files declare takes the configuration's schemes, hosts, fetcher and item_type, and the card's entry keeps its
capabilities. The built-in web connector's hosts come from the configuration when it has the `web_connector` key, else
from the card. An item's type comes from its connector's optional `item_type` hook, a `<file.py>:<callable>` or
`<module>:<callable>` reference called as `item_type(uri)`, which gives a lower-case extension or None; else the extension
of the URI's last path segment; else html for the web connector. A connector other than the web connector gives an item
with no such type an unknown type: its typed operations are not available on this host, and the reason is shown. A hook
that fails, or gives a value that is not an extension, makes the type unknown in the same way; the verb does not fail.
A local resource of a notebook (under `resources/`) whose index records an external or page origin is observable as that
origin: `observe` is available as `ragnart observe` (harness-reported), unless the card gives an observe provider for the
origin's connector and type, and the origin is shown with the resolution.

The providers below are examples of freely available tools a host might use to enable an operation. The examples are
not a configuration: core names none of them, and a host's card names what that host has.

| Operation | Item types (examples) | Example providers |
|---|---|---|
| `read` | `pdf`, `docx`, `pptx`, `xlsx` | markitdown-mcp, docling-mcp |
| `edit` | `docx`, `pptx`, `xlsx` | Anthropic's docx, pptx and xlsx skills; python-docx, python-pptx and openpyxl as a `cli` |
| `live_edit` | `docx`, `pptx`, `xlsx` | office-live-mcp, an Office.js bridge |
| `render` | `docx`, `pptx`, `xlsx` | LibreOffice headless as a `cli`, with pdftoppm |
| `observe` | any URI | ms-365-mcp-server, for a document library |

**MCP registration is per harness.** Each harness registers its own MCP servers and enforces its own per-tool permission rules; neither reads the other's configuration. Claude Code's registration (`claude mcp add`) and its allow/ask/deny settings live in its own settings files. OpenCode's registration is the `mcp.servers` map of `opencode.json` (global or project) or `opencode-cli mcp add`; a tool is named `<server>_<tool>` (single underscore, never Claude Code's `mcp__<server>__<tool>` form), and this name is also OpenCode's per-tool permission action (`allow`, `ask` or `deny`; a `policies` entry denies a tool without ever prompting). A tool's schema is relisted on connect and again on the server's `list_changed` notification, so a newly registered server's tools are picked up without a restart. This repository names no instance's servers; an instance's external-systems side repository registers each server once per harness it supports, and states each harness's registration command and permission form alongside the capability-provider rule above.

**The built connectors.**

| | Filesystem | Claude Code | OpenCode |
|---|---|---|---|
| Key | Full path | `claude-session://<uuid>[/agent-<id>]` | `opencode://<id>` |
| Locator | The same path | The transcript's path | None: the session is read by its id through the OpenCode API |
| Display | File name | Session title | Session title |
| Incomplete when | A root is not a directory, or yields no file while rows exist under it | A transcript root is not a directory, or yields no file while rows exist under it | The OpenCode API cannot be read |
| Traits | Exclusion, ragnart projects, location | None | None |
| Duplicate rule | A file reached through several links is queued once (§1.2, deviation C) | One session uuid is one item; the newest copy wins. Built for Claude Code sessions (NB-6): one turn, one place (§4.2); OpenCode is not deduplicated | None |
| Submits | Bytes | Text | Text |
| Renders its native format as | Nothing: it submits bytes | User and assistant text turns only; tool calls and tool results are dropped | User and assistant text, read from the OpenCode server API |

**Two submission forms, decided by who owns the format.**

| Form | For | Turned into text by |
|---|---|---|
| Bytes, with a declared file type | General document formats: `pdf`, `docx`, `pptx`, `ipynb` and the text-like extensions (§5.1) | The registry. Its parsers are chosen by file type, so a PDF is parsed identically whichever source submitted it |
| Text | A format native to the connector: a Claude Code transcript, an OpenCode session read from its API | The connector. No other connector produces that format, so there is nothing to keep consistent across sources |

A connector for a system whose documents have no bytes of their own exports them to a general format
and submits that. The registry publishes the file types it accepts, and the admission limits a source
applies before it submits (§5.2, §12).

**The connector contract in code.** `ragnart/connectors.py` holds one `Connector` for each built connector, with these fields:

- `connector_type`: the name a catalogue entry or an endpoint source gives (`filesystem`, `claude_code`, `opencode`, `web`, `file`).
- `schemes`: the URI schemes the connector owns. An item of the connector is keyed by `<scheme>://...` (D72). A filesystem key is an absolute path, so the filesystem connector owns none; `ragnart://` is a filesystem sub-namespace (§4.5). A declared connector's composite schemes are not listed here: it owns `<type>+http`, `<type>+https` and `<type>+file` from its type (D102).
- `payload`: `bytes` (the registry parses them by file type) or `text` (the connector renders them, §4.7 above).
- `lifecycle`: `crawled` (the sync reads the source, and reconciliation applies, §10.2) or `submitted` (the item is sent by URI and stays until an explicit delete; reconciliation never sees it).
- `fetch_by_uri`: the item's content from its key alone, as `fetch(uri, dest_dir)` returning a `FetchedItem`: the item's canonical URI and its parts, each written into `dest_dir` (D91; `ragnart/url_fetch.py`). A submitted connector has one, so a client can fetch an item it adds without a file. The enumeration and the completeness signal are for crawled connectors only.
- `multi_part`: whether one fetch returns several fragments (D100, point 3). `False` for every built-in connector, `file` included; a declared connector sets it with `multi_part: yes|no`. Built: the flag and its validation. A fetch that returns several fragments is refused until they are built.

| Connector | Type | Schemes | Payload | Lifecycle | Multi-part |
|---|---|---|---|---|---|
| Filesystem | `filesystem` | none (absolute paths; `ragnart://` from a source with projects) | Bytes | Crawled | no |
| Claude Code | `claude_code` | `claude-session` | Text | Crawled | no |
| OpenCode | `opencode` | `opencode` | Text | Crawled | no |
| Web (built in) | `web` | `http`, `https` | Bytes | Submitted; `fetch_by_uri` fetches the origin through `origin_fetch.fetch_origin`, which uses `ragnart/capture.py` (`fetch_item`), as one fragment typed by the server's media type | no |
| File (built in, D100) | `file` | `file` (bare: host empty or `localhost`) | Bytes | Submitted; `fetch_by_uri` copies the file at the path, as one fragment typed by its extension; a gone file is `missing`, a denied one `stale` | no |

A declared connector has no row here. Its schemes are its listed bare schemes and its composites `<type>+http`, `<type>+https` and `<type>+file` (D102).

**Declared connectors.** An instance adds connectors in the top-level `connectors` list of its registry configuration (`ragnart/connector_decl.py`). Each entry names a `type` that is not a built-in name, its `schemes` (optional, bare schemes only: its composites come from its type, D102), its `hosts` (optional, http or https host globs; neither key is needed, D102), and a `fetcher` (`<file.py>:<callable>` or `<module>:<callable>`, loaded when first needed), called as `fetch(uri, dest_dir)` and returning a `FetchedItem` (D91). A declared connector's payload is bytes, and its lifecycle is `submitted`. A client host that submits declares the same list in its client card, because the fetch of a registry-level add without a file runs on that host (D90). Its optional `multi_part` key (`yes` or `no`, default `no`) declares whether a fetch returns several fragments (D100); a `multi_part` fetch is refused until the fragments are built. A declared connector may not use the scheme or the type `file`, which the built-in `file` connector owns (D100).

**Which connector fetches a URI.** The URI is claimed before anything is fetched (D91). An http or https URI is claimed by the first declared connector whose `hosts` glob matches its host, else by the web connector when one of the `hosts` of its `web_connector` key matches (every host by default) and none of its `exclude_hosts` matches; a declared connector whose `hosts` glob matches an excluded host still claims it. Any other URI is claimed by the declared connector that owns its scheme. A URI that nothing claims is an unsupported item type and is never fetched. A `.url` target (D89) and a registry-level add without a file use this rule. A `.url` whose target is unclaimed, gone, denied or of an unsupported media type is ignored with the reason (D89). A declared connector with hosts only owns no scheme, so it cannot key a registry-level add. (Amended by D102: it owns its composites from its type, so it keys its items by them; the key its fetch returns is checked after the one fetch.) A bare `file://` URI is claimed by the built-in `file` connector after the declared connectors and the web connector, since no declared connector may own the scheme `file` (D100).

**Crawled and submitted sources.** A crawled source is an entry of the catalogue (`sources` in `ragnart.yaml`). The catalogue lists only crawled connector types and refuses a submitted type (`ragnart/catalogue.py`). A submitted source is a **store-only endpoint source**: an endpoint source of the store (`kind` `endpoint`), whose `connector` is a submitted type, registered with `utils/rag_source_register.py`, and authenticated by its secret as any endpoint source is. It is not in the catalogue. Its items are these:

- keyed by the item's URI (D72), the key being its identity within the source; the API accepts a key only when its scheme is one the source's connector owns;
- stored with `source_type` `external`, `origin_uri` equal to the key, `origin_title` and `origin_at` when the request gives them, and a `file_name` that is the origin title or the last segment of the URI;
- never moved: `change-key` is refused for a submitted source, and an item is deleted and submitted under the URI it moves to;
- removed only by an explicit delete (`/v1/delete`), never by reconciliation.

**What a source is.**

- **Id.** `source_id`, chosen by the operator when the source is registered, and unique within
  its registry's catalogue. It matches `[A-Za-z0-9][A-Za-z0-9-]*`: no `_` and no `:`. It keeps its case for storage and display, and every comparison ignores case, so `MBP` and `mbp` are one source. These ids are reserved and never source
  ids: `tag`, `name`, `all`, `project`, `web`, `none` and `global` (§8.8). The reserved list is written in
  `ragnart/schema.py` and compared without regard to case; it is enforced when a source is registered (built, v0.3).
- **Owner binding.** How the owner of each of its items is derived.
- **Credential.** One secret per source, checked at the write-time gate (§12).

| | Registry source | Endpoint source |
|---|---|---|
| Run by | The registry's own host | Any other host; typically a laptop that is reachable only some of the time |
| Owner | From the source's own mapping. The filesystem source maps each crawl root to an owner (`ragnart.yaml`) | One owner, fixed at registration. A machine used by two people runs one source per person |
| Its items | `global` items under the owner rule, and ragnart projects that grants can share (§6) | Its owner's: `global` items, and ragnart projects that are not shared (§4.5) |

- **A filesystem source is one source.** Its crawl roots are traversal starting points inside it, not sources
  (§4.6).
- **An ingestion host may run several sources.** The host of the scheduled ingestion run runs three. A laptop that submits its files
  and its Claude Code sessions runs two.
- **A source is not a ragnart project and not a tenant.** It is a separate field on every item, and a
  filter. Whether access is later scoped by source belongs to the tenancy design, which is open
  (§13.3).

**Systems that are not POSIX filesystems.** A shared system may be an object storage service or a file-sharing
service that is reached only through its API. The contract assumes no filesystem semantics: such a
connector takes the system's own URI as its key, and it holds no ragnart projects, since only the filesystem
connector can. The web connector and the connectors an instance declares (above) are of this kind: they are
submitted by URI and fetched by it.

### 4.8 What is stored where

**Status.** Built: the store, `sqlite/store.db` in the data root, with its own schema
version (§4.1), holds the sources and the ragnart project tables. `rag_state.db` holds the per-item queue
only, at schema version 8: the project tables removed (by the gated tool `utils/rag_store_migrate.py`); migration 4 in `_MIGRATIONS` carries no statements; migration 5 adds `request_id`; migrations 6 and 7 add the meta table and rename its key; migration 8 (NB-6) adds `claude_message_sessions`, `claude_session_first_turn` and `claude_session_names`, the message-id tables of §4.2, with an index on the message id. Built (v0.3, session B1): the intake table of the store, with one row per request from an endpoint source, and the spool directory. Built (v0.3, session B2): the listing of every source's items, and the scheduled ingestion run on the API: the ingestion host's `rag_state.db` is an ingestion-side state database, at schema version 8 (a `request_id` per queued row, and the §4.2 tables), and the store's intake table, at schema version 3, carries the `owner`, `tag` and `project_id` of a request. A lost state database is rebuilt from the listing: `utils/rag_sync_nfs.py --rebuild-from-registry` on the ingestion host (it refuses unless `rag_state.db` has no rows) and `--rebuild-from-registry` of the endpoint runner.

**The registry holds what retrieval filters on or displays, and what gates a write. The ingestion side
holds what decides whether to submit, re-submit or delete.** That gives three databases.

| Database | Where | Granularity | Contents |
|---|---|---|---|
| Qdrant payload (§4.4) | The registry | Per chunk | `source_id` and key; `project_id`, `owner`; `source_type`, `file_type`, `modified_at`, `ingested_at`, `content_hash`, `pipeline_version`; the display fields; `text` and `parent_text` |
| Store | The registry | Per source and per ragnart project | The sources: id, kind, connector, owner binding or owner, secret hash. The published ragnart project records: the tables of §4.5, with each ragnart project's home source. The current pipeline version. The status of items in transit. Grants, when tenancy is built (§6) |
| State database (§4.3) | Each ingestion host | Per item | Queue status, errors and retries; size, hash and hash time; `first_seen_at`; its copy of `pipeline_version`, and `chunk_count`; `missing_since`; the locator (`origin_path`); `launch_dir` |

- **Some fields exist on both sides**: the key, `project_id`, `owner`, the types, the times and the
  content hash. They are in the payload because search filters on them, and in the state database
  because the sync decides with them.
- **The locator never leaves the ingestion side** (§4.2).
-  **The authority for a ragnart project is its folder**: `.ragnart/project.toml` (§4.5). The store holds the published
  copy.
- **Each database can be inspected and repaired on its own.** The operator's maintenance tools act on
  the registry's two databases. A lost state database is rebuilt from the registry's listing of that source's
  items (§2.3).
- The store is not a ragnart project's catalogue (§7.4), which is the listing of that
  ragnart project's items.
- A ragnart project's registered folder path is the `path` of its row in the store's `projects` table, keyed by the project's `id` (§4.5). No table of `rag_state.db` holds it.

## 5. Pipeline `p3` and retrieval

`p3` is the current pipeline: the processing of §5.1 to §5.4, which turns a submitted item into
chunks and vectors and so decides what is stored. Its version rule is in §4.1. Retrieval (§5.5)
reads what the pipeline stored. It is described here and is not part of `p3`.

### 5.1 Parsing

The pipeline starts at the submission (§4.1). The registry parses the general document formats, which a
source submits as bytes. A connector renders its own native format to text before it submits; that
rendering belongs to the connector and is listed in §4.7. Built today: both run in
`ragnart/ingest.py` on the registry host.

| Input | Parser |
|---|---|
| `pdf`, `docx`, `pptx` | docling 2.89.0 `DocumentConverter`, exported to Markdown. The accelerator is set explicitly to CPU for each type, so the device is chosen in code and not by docling's automatic choice. PDF layout and table models run on the CPU. Every docling conversion, of these types and of `html` and the admitted images, runs in a supervised child process under the memory budget of `rag.conversion`; the parent holds no docling memory. A large `pdf` or `pptx` that does not fit is split into page windows (D88). |
| `pptx` when docling fails | python-pptx 1.0.2, after LibreOffice conversion for OLE2 files. If python-pptx also fails, the item fails (§5.2). |
| `pdf`, `docx` when docling fails | No fallback. The item fails with `docling failed: …` and follows the retry rule of §5.2. A resource failure (the child is killed for memory or time) is not this case: it follows D88, halving the page windows of a `pdf`, and a `docx` is unprocessable. |
| `ipynb` | RAGNART's notebook parser (cells as text) |
| `html` | docling's HTML converter, built by `build_html_converter()` and shared with web capture. No picture is extracted from HTML (D87) |
| `xlsx` | docling's spreadsheet backend (`ExcelFormatOption`), exported to Markdown tables. It has no model, so no accelerator is set. Supervised as the other docling types (D88) |
| `url` (a Windows internet shortcut) | `_parse_connector_item()` (D89, D91): the `URL=` target is claimed by a connector before any fetch (§4.7) and fetched in the registry's own process under `rag.conversion.fetch_timeout_s`, into a temporary folder removed on every path. The fetch returns the item's canonical URI and its parts; each part is parsed by the parser of its own type, as a leaf: the docling types, images, `html`, `ipynb` or a text type, on the supervised path of its type. A part of another type (`url` and `jsonl` included) is skipped and recorded, with its reason. The item stays keyed by the `.url` file; `origin_uri`, `origin_title` and `origin_at` go in its payload. An item fails only when no part parses. A transient fetch failure is requeued (§5.2) |
| Text submitted by a connector: a Claude Code or an OpenCode session | None. The connector has rendered it (§4.7) |
| All other included extensions | Read as UTF-8 text with replacement, then subject to the text-like rules of §5.2 |

Pictures of `pdf`, `docx`, `pptx` and admitted standalone images are OCR'd (RapidOCR) and described, and kept as
`picture` chunks (D86). When the vision server cannot be reached or does not answer in time for a picture, the item is
requeued once with its old points kept, as for any transient error; on the last attempt it is indexed without those
descriptions, a picture with OCR text as an OCR-only chunk and a picture without OCR text not at all, and one warning
line counts both (D101).

### 5.2 Admission

Admission decides, before any embedding, whether an item is indexed. A rule that rejects an item
sets its queue row to `ignored`, and `skip_reason` records the rule with the measured value.
`ragnart status --ignored` lists these rows with their reason and retry count. The thresholds and
caps are the values of `rag.admission` in `ragnart.yaml`. The purge tools in `utils/` use the
same definitions, so they cannot drift from ingestion.

**Before queueing (scan time), on the ingestion side.** An item is considered only if its extension is in
`rag.scanner.include_extensions` (`ragnart.yaml`) and no exclusion rule of §1.2 matches it. An
already-indexed item that an exclusion rule now matches leaves the index through the sync (§10.2).

**After queueing (ingestion), in this order.** These rules run where the content is processed, in
the registry. The result is returned to the source (§2.3), whose queue row records `ignored` and the
reason. The size rule is the exception to where the rules run: a source applies it before it
submits, with the limit the registry publishes (§12), so that an oversized file is not uploaded only to
be refused (not built: the source-side pre-check is deferred. Today the registry refuses an oversized text-like upload at the door, with 413, and the ingestion side marks the row `ignored` and deletes the item's older points). The size, NUL-byte and
replacement-character rules
apply to text-like files only: every type except `pdf`, `docx` and `pptx` (docling), `ipynb`,
Claude Code `.jsonl` sessions and OpenCode sessions.

| Rule | Value | Result and `skip_reason` |
|---|---|---|
| Size | More than 5,000,000 bytes (`max_text_file_size_bytes`), checked from the file size before the file is read | `too large: N bytes > 5000000 byte cap` |
| NUL byte | A NUL byte in the first 8 KB of the file | `binary: NUL byte in first 8KB` |
| Parsing | `pdf`, `docx`: docling raises. `pptx`: docling and python-pptx both raise. | Retried; after 5 failed attempts, the last error (`docling failed: …`) |
| Resource failure (D88): the child is killed for memory or time, or raises MemoryError | `pdf` and `pptx` are split into page windows, the window halving on each failure down to `rag.conversion.split_min_pages` (10). Any other type, and an item still failing at the floor, is unprocessable | `unprocessable: …`; not retried by the queue, and final until the file changes for the endpoint and NAS senders. Its older points are deleted |
| Replacement characters | U+FFFD above 0.5% of the decoded text (`fffd_ratio_threshold`, 0.005) | `binary: N% replacement chars` |
| Quality gate | Printable ratio below 0.85, all items (see below) | `binary content: N% printable chars` |
| Chunk cap | More than 5,000 chunks (`max_chunks_per_item`), all items. Checked after chunking and before embedding, so no embedding time is spent. | `too large: N chunks > 5000 chunk cap` |

**Quality gate.** The printable ratio is the share of characters in the parsed text that are
printable (`str.isprintable()`) or a tab, line feed or carriage return, and that are not U+FFFD.
Empty text, or text that is only whitespace, is not rejected: the item completes with no points.

**Retries.** A parse failure returns the item to `pending` with its retry count raised. The queue's
`max_retries` (default 5) decides when the item is ignored: the fifth failed attempt ignores it,
with the last error as `skip_reason`. The other rejections ignore the item at once, without retry.
A `pdf` or `docx` that docling cannot parse is never read as text. An unprocessable item (D88) is not retried by
this count. For the endpoint and NAS senders it stays failed, and is final until its file changes. An item whose
request was interrupted twice while processing is unprocessable too.

### 5.3 Chunking

- Tokenizer: **tiktoken 0.12.0, `cl100k_base`**.
- **Parent–child** for most documents: parents of **1000 tokens, overlap 100**; each parent is
  split into children of **250 tokens, overlap 20**. The child is embedded; the parent is what
  a search returns.
- **Flat** chunks of **512 tokens, overlap 50** for `pptx`, `yaml`, `yml`, `csv`, and for any
  document shorter than **600 tokens**.
- **Encoding guard.** Every encode of the text goes through `_encode` (`ragnart/ingest.py`). A run of
  non-whitespace characters longer than **1,000** is encoded in pieces of 1,000, because tiktoken's
  byte-pair encoding is quadratic in the length of one pre-token, and a run of letters with no whitespace
  is one pre-token. Text with no such run is encoded exactly as `cl100k_base` encodes it, and decoding the
  tokens returns the text unchanged. The cut moves token boundaries only inside the run. It is a bug fix under D8,
  so the pipeline version is unchanged: an item's chunks differ only if its text holds such a run.
- **Data URIs.** A base64 data URI (`data:<media type>;base64,<payload>`) in an HTML document, and in the
  text of a fetched URL, is replaced before chunking by `[data URI: <media type>, N bytes]`, where N is the
  decoded size. A missing media type reads as `text/plain`. The payload is not embedded.

### 5.4 Embedding

| Vector | Model | Details |
|---|---|---|
| Dense (unnamed) | **bge-m3** served by Ollama on the registry host | Model digest `790764642607`, F16, 566.7 M parameters, 1024 dimensions, cosine distance. Ollama runs with `OLLAMA_CONTEXT_LENGTH=2048`: input beyond 2048 bge-m3 tokens is rejected with HTTP 500, not truncated (§5.6). |
| Sparse `sparse_text` | **fastembed 0.8.0, `Qdrant/bm25`** | Qdrant IDF modifier |

**Storage.** Each chunk is one point in the `documents` collection (§7.1). A point holds the dense
vector and, when the collection has it, the sparse vector `sparse_text`. Its payload holds `text`
(the child, embedded), `parent_text` (the parent, returned), the payload fields of §4.4 that are
present today, and `page`, which is `0` on text chunks (§4.4). The new points are upserted in batches of 256. Then the
item's older points are deleted: every point of its `source_id` and `source_path` except the new ones. Old points are
deleted only on a final outcome (D88): a completed item after its upsert, or an ignored or unprocessable item, which
has no new points. Any other failure deletes nothing.

### 5.5 Retrieval

Retrieval is not part of the pipeline (§4.1). It reads what `p1` stored and changes no stored data,
so a change to it puts no item on a new version: it is a change to the settings of the search
service, gated by the labelled set (§9.3). The steps, as built in `ragnart/search.py` and
`ragnart/rerank.py`:

1. The query is embedded with bge-m3 (dense). When hybrid search is on and the collection has
   `sparse_text`, the query is also embedded as BM25 sparse vectors.
2. Hybrid search (`rag.hybrid`, on by default) runs a dense prefetch of 30 candidates
   (`dense_fetch`) and a sparse prefetch of 30 (`sparse_fetch`), fused by Qdrant's reciprocal rank
   fusion. Without `sparse_text` the query is dense-only.
3. Candidate count. With reranking on, hybrid keeps at most 30 candidates (`fetch_cap`), and
   dense-only fetches `min(limit × 6, 30)` (`fetch_multiplier` 6). With reranking off, hybrid keeps
   at most 50, and dense-only fetches `min(limit × 3, 50)`.
4. Reranking (`rag.rerank`, on by default): bge-reranker-v2-m3, served by llama-swap on the registry host,
   scores each candidate's child text, and candidates are ordered by that score. The request has a
   10-second timeout. If the reranker fails, the candidates keep their Qdrant order and a warning
   is logged. The response says so in `reranked` (§8.7).
5. The hits are collapsed by `content_hash` (§9.1), capped per source by `max_hits_per_source`
   (§9.2), and the first `limit` are returned, each with its `parent_text` as content. When a scope is
   given, the Qdrant query is also filtered by `project_id`, ANDed with the owner and file-type
   filters (§8.8).

The `score` field is the Qdrant score: the RRF value in hybrid search. The relevance signal is the
rerank score (§9.2), which a hit carries as `rerank_score` when reranking ran (§8.7).

### 5.6 Known properties

- Chunk sizes are counted in `cl100k_base` tokens, not bge-m3 tokens (§5.3). The embedder's limit is
  counted in bge-m3 tokens. Children (250 tokens) stay below the limit.
- Ollama runs with `OLLAMA_CONTEXT_LENGTH=2048` (§5.4). Flat 512-token chunks of code, YAML or
  non-English text can produce more than 512 bge-m3 tokens, and a pathological chunk can still exceed
  2048. Ollama rejects such input with HTTP 500 (`the input length exceeds the context length`); it
  does not truncate it. The item is retried, then ends `ignored` with the 500 as its `skip_reason`
  (`docs/RAG-troubleshoot.md` §2.13).
- Page, slide and cell numbers are not tracked, except that `page` is real on picture chunks (§4.4).
- There is no secret filter: credentials in files and sessions are embedded and returned.

## 6. Access model

### 6.1 Every item has exactly one project

Every item belongs to exactly one project, which is its access home: a ragnart project (§4.5) for a
file in that ragnart project's `resources/` or `collateral/`, or the reserved `global` project for every other item
(§4.6). The other files of a project folder are not indexed (§1.2, deviation D). Every session is a `global` item of its
owner. A nested ragnart project has no relation to the
one around it (§4.5). Crawl roots are not projects: a crawl root is a traversal starting point and the
owner mapping (§4.6). A source is not a project either (§4.7).

A ragnart project's scope terms are its name (`name:<name>`) and the extra terms of its `scope` key (§8.8, D83). A term
widens a search and never who may read: a principal sees only what the access rule (§6.1) lets them read. In a shared
ragnart project, sharing it shares nothing else.

Access to an item in a ragnart project is defined **only through grants on that ragnart project**
(§6.3). Access to a `global` item is the owner rule (§6.5). Content shared with the family is either
an item owned by the shared owner, which anyone may read (§6.5), or an item in a ragnart project granted
to each family member.

`owner` is the **accountable person** of an item: shown as metadata and given the default grant. In
a ragnart project it is not an access filter; for a `global` item it is the owner rule (§6.5).

**Why not filesystem permissions:** both NFS roots are mode `777`, nearly all files belong to a
single uid, and household members have no separate Unix accounts. File modes are recorded as
hints only.

### 6.2 Principals

A principal is a **person** or a **group**. Groups come from the identity provider (the groups
claim of an OAuth token), so team membership is managed there. Clients (Claude Code, OpenCode,
the CLI, Kotaemon) act **as the person** using them; they are not principals of their own. A client is
registered per registry, and it is still not a principal (D48): each registry's `clients` table lists the clients it
accepts (§2.4.3).

### 6.3 Grants

- A grant gives a principal a role on one ragnart project. It does not reach a ragnart project
  nested in that one's folder: nesting has no meaning (§4.5), so nothing is inherited. There are no
  deny rules.
- Grants live in the store (§4.8) and are managed through the CLI or API. `project.toml`
  holds structure only (the shared data root is writable by anyone with access, so it cannot hold access
  rules).
- Grants exist only on ragnart projects homed on a registry source (§4.5, §4.7). A ragnart project on
  an endpoint source, and every `global` item of an endpoint source, is its owner's.

Example (a sales organisation):

```
~/Notebooks/EMEA-plans/      ragnart project, granted to group sales-emea   (regional plans)
~/Notebooks/ACME-Q1/         ragnart project, granted to Alice              (customer material)
~/Notebooks/EMEA-plans/ACME/ a ragnart project inside EMEA-plans' folder: granted to Alice only;
                             the EMEA team does not see it, because no grant is inherited
```

### 6.4 Roles

| Role | Rights |
|---|---|
| `read` | Search and read the project's items |
| `admin` | Manage the project's grants |

**Sharing and ownership transfer** are not implemented. The mechanism that fits the existing
primitives:

- A `share` role: its holder may add and remove grants on the project, up to their own level,
  never `admin`. Checked by the same seam:
  `authorize(principal, "grant", project)`. Grants record `granted_by` and `granted_at`.
- Ownership transfer is a database transaction: set the project's owner, add the new owner's
  default grant, optionally revoke the old owner's. Access is project-based, so Qdrant is not
  touched.
- Interfaces: `POST`/`DELETE /v1/projects/{id}/grants`, `POST /v1/projects/{id}/owner`;
  `ragnart grant | revoke | transfer`.

### 6.5 Enforcement

One function turns a request into a filter, `resolve_scope()` (built, `ragnart/scope.py`), and one
decides access, `authorize()`. No other code builds a scope filter. **Built:** the owner rule, as the
owner filter of `search_rag()` in `ragnart/search.py`, which applies to every scope, including items
inside a ragnart project. **Not built:** the `grants` table, which is empty and read by no code (CF-5).
`authorize()` is built in v0.4b as a coarse check at registry level: whether a caller may query the registry at all
(§2.4.3, D54). Its check on the grants of a project is CF-5. Under the owner rule an item's owner may always read it, and so may
anyone when the item's owner is the shared owner.
This owner rule governs `global` items (items outside every ragnart project) permanently, by design,
not as a stopgap. Grants govern items inside a ragnart project, once any exist (CF-5). These are two
deliberately distinct access rules, not one rule with a temporary gap.
Authentication begins in v0.4b, behind the `Authenticator` seam (§2.4.3, D54). Its first mode,
`shared-secret`, identifies a client and not a person. OAuth with group claims (`oidc`) is added when a
second principal exists.
Multi-tenancy is designed now and built later: the data model (project ids on every chunk,
grants shaped for persons and groups) is in place from v0.2 so nothing has to be backfilled.
What would still be hard to retrofit for use by a team is listed in §15.
How sources enter the access model is open: whether access is also scoped by source is decided with
tenancy (§13.3).

## 7. Tiers and lifecycle

### 7.1 Three tiers, distinguished by lifecycle

| Tier | Lifecycle | Where | Vector-indexed | Leaves the tier by |
|---|---|---|---|---|
| **Transient** | Material in flight: captured, not yet kept | Files in a ragnart project's `inbox/` | **No.** The agent reads the files directly. | Keep (becomes a resource in the Archive), drop, or expiry after 30 days (§7.5) |
| **Archive** | Persistent | The roots of filesystem sources (static crawl; today the NFS roots); the `resources/` and `collateral/` of ragnart projects (curated) | Yes | The file is removed (after the grace period, §10.2) |
| **Runtime** | Persistent session record; a specific case of Archive | Claude Code and OpenCode sessions | Yes | — |

There is **one persistent index** (the registry's collection, behind its alias `<registry>--documents`)
and **one pipeline**. The Transient tier is an ephemeral cache, not an index: material there is
used while work is in progress and becomes persistent only by being kept.

### 7.2 Two ingestion policies

| Policy | What enters | Trigger |
|---|---|---|
| **Static** | Every item of every source: every file under a filesystem source's roots that `ragnart.yaml` includes and no rule of §1.2 excludes, plus every Claude Code and OpenCode session | Each ingestion host's own schedule; for the scheduled ingestion run, `ragnart-ingest.timer` |
| **Curated** | The content of a ragnart project's `resources/` and `collateral/`, wherever the project folder is (§4.5) | A commit: `ragnart add`, `ragnart note`, `ragnart commit` or `ragnart drop`. Never the scheduled run (§7.3) |

Archive curation is blunt: a file that exists is indexed; a file that is removed has its
chunks removed. Nothing else decides.

The two policies do not overlap: they are separated by the project folder. The static policy's
crawl does not enter a project folder (§1.2, deviation D), and the curated policy indexes only the
`resources/` and `collateral/` of one ragnart project, by a commit; never its `inbox/`. The files of a project folder outside its
managed folders follow neither and are not indexed. "Crawl" names the static policy's walk of a
source and nothing else: a ragnart project has no ingestion mode.

### 7.3 ragnart project workflow

**Status.** Built in v0.4a session 2, in a reduced form (`docs/Implementation-plan.md` §6, v0.4a, "Reduced in
v0.4a"): `init`, `add` (files, folders and saved pages), `add --no-commit`, `commit`, `where`, collateral indexed
as `collateral`, the provenance entries, the labels of §4.5, the project view of `status` and `ls-files`, and the
`/ragnart` skill's `ask`, `status` and page add. Built in NB-B7 (2026-12-08, with CF-8): `capture` and the Claude Code
capture hook, the inbox, keep (`add inbox/<item>`), restore (`add .ragnart/dropped/<item>`), `drop`, `note`, `gc`, the
`add` outcomes and several origins of CF-8 (D84), and the commit generation with the waiting `add` (R4, §10.6). CF-8 compares a text file by its normalised text, which leaves out the capture front matter (`title`, `url`, `fetched_at`): a re-captured unchanged page is `already present` or `origin added`, and `updated` means the body changed.
Reduced: a `commit` that meets another running commit of its ragnart project exits 75 at once and names the holder;
an `add` waits up to 60 seconds for the commit that covers its files, and exits 75 the same way when none comes; a
commit never takes the ingestion-run lock, so it does not wait for the scheduled run; and an interactive submission
has no priority over a scheduled run's bulk. Not built (N): sessions (NB-6 to NB-9), references (dropped, D83), the
OpenCode capture plugin, the session-start hook and the status line (NB-19), and the priority lane (NB-11). Built
(NB-B6, D77, 2026-12-08): `init` takes a required `--dir`;
move-in is `init`, then the operator's `/cd`, then the skill's notebook-entry step, with fork-and-resume as the
fallback; no `--working` flag for the working session.

Work in a ragnart project is RAGNART's reason to exist. It follows the dynamics of working with git:
`ragnart init <name>` once, then ordinary sessions in which the operator's requests are understood as
actions on the ragnart project.

**A ragnart project is a folder on disk.** `ragnart init <name>` creates it (§4.5), on a source that
RAGNART can write to, normally from inside a session (below). A session started in the project
folder, or below it, works in that ragnart project and is added to it when it starts, as a `.git`
directory makes a repository of the working directory (§4.5, §7.4). There is no mode to enter or
leave. Removing the project folder removes the ragnart project's identity, inbox, resources and collateral. Their chunks
leave the index under
the deletion rules of §10.2, and the ragnart project's record is removed after its grace period
(§4.5).

```
ACME-Q1/
  .ragnart/        state and metadata: project.toml, provenance/, dropped/ (§4.5)
  inbox/           Transient tier: captured material, not indexed (§7.5)
  resources/       copies (added files, kept captures, notes); indexed
  collateral/      documents produced from the resources; indexed as derived material
```

**Four activities, no workflow states.** They interleave in any session and are not entered or
left. The only per-session settings are scope and grounding (§8).

| Activity | What it is | Scope and grounding |
|---|---|---|
| Gather | A discussion in which material is found and captured | A scope that includes `web`, set by the operator, or a page the operator asked for; any grounding (§8.1) |
| Work | Ordinary session work on the material | Any |
| Distill | A request that produces collateral | `project`, `strict` |
| Ask | A question answered from the ragnart project | `project`, `strict`; widened only by the operator |

**Creating a ragnart project from inside a session.** A ragnart project is created from inside a
Claude Code or OpenCode session, by the agent following the `/ragnart` skill. `ragnart init` is
plumbing and makes no assumption about where or how it is called; the skill performs the further
steps after it completes. For a session S, working in `ACME/`, asked to "start a notebook ACME-Q2":

| # | The skill | Command | What the operator sees |
|---|---|---|---|
| 0 | Checks the gate: S has no current project. Takes the request literally if it starts with an action verb; otherwise states its translation first | — | "Creating ragnart project ACME-Q2 in `ACME/`" |
| 1 | Asks the operator for the folder and never picks one. Runs `init` with it | `ragnart init ACME-Q2 --dir <dir>` | The action line of `init`: folder, `name`, `id`, the registry, `grounding`, `capture` |
| 2 | Asks the operator to move the session with `/cd <folder>`. `/cd` moves S, its transcript and its context into the project folder | operator: `/cd <folder>` | — |
| 3 | Runs its notebook-entry step: the session's folder, then the hook in Claude Code mode with S's id, which writes the session state and the notebook's permissions and prints the context | Bash `cd <folder>`, then `session-start.sh --client claude-code --cwd <folder> --session <id>` | The status line shows ACME-Q2 |
| 4 | Reports the result | — | The context block's project, scope and grounding |

- **The gate.** A session works in at most one ragnart project for its whole life (§4.5). If S
  already has a current project, because it started in a project folder or already created one, the
  skill refuses: "this session is already part of a ragnart project; a new ragnart project cannot be
  started from an existing one". This is the session-level counterpart of "nesting has no meaning".
  `ragnart init` itself has no such check: it knows nothing about sessions.
- **Failures stop the sequence and are reported**, never retried silently and never undone. If
  `init` refuses (`--dir` missing, the folder missing, or a folder under a denied real path, refused
  before anything is published), steps 2 to 4 do not run. If the skill cannot obtain S's id, it
  reports that the entry step could not run.
- **Creation from a shell** is step 1 alone. No session is in the ragnart project until one starts
  in its folder, or opens it by path.

**Opening an existing ragnart project from inside a session (built, NB-9, D77).** A session outside every
notebook enters an existing ragnart project when the operator gives its folder: `/ragnart open <path>`, by
path, with no registry lookup. The skill runs the creation sequence without `init`:

| # | The skill | Command | What the operator sees |
|---|---|---|---|
| 0 | Checks the gate: the session has no current project | — | "Opening the ragnart project at `<path>`" |
| 1 | Checks that `<path>` holds a valid `.ragnart/project.toml`, read by `ragnart where` run in that folder | `ragnart where` | The project's name and `id` |
| 2 | Asks the operator to move the session with `/cd <path>` | operator: `/cd <path>` | — |
| 3 | Runs the entry step, as in creation | Bash `cd <path>`, then `session-start.sh --client claude-code --cwd <path> --session <id>` | The status line shows the project |
| 4 | Reports the result | — | The context block's project, scope and grounding |

- **The same gate as creation.** A session that already has a current project cannot open another:
  a session works in at most one ragnart project for its whole life.
- **Only a ragnart project on a source of the session's own host can be opened.** A ragnart project
  homed elsewhere has no folder here, and an action on it from another host is refused (§10.6,
  R14); it can still be searched by name.
- **Relocating the session** is `/cd` (D77). Where a client has no `/cd`, the fork-and-resume sequence
  of D38 is the fallback (§13.3).

**Every `ragnart` command acts on the current project only.** The skill runs all `ragnart` commands
only in the current project, the one created by `ragnart init` or found by the session-start hook.
Acting on another ragnart project is not permitted: `ragnart` actions are strictly scoped to the
current project. The CLI finds its project as git finds a repository, from the nearest `.ragnart/`
at or above the working directory, and has no option that names another project. After creating a
ragnart project, the session's shell moves into the project folder with a persistent `cd` and stays
there: the session now exists for the project, so its commands belong there. Only `init` runs in a
subshell, in the place where the folder is created. Reading another ragnart project is a search at a
selection scope (§8.1), not an action on it.

- **What the `cd` moves, in Claude Code** (tested with Claude Code 2.1.327). It moves the shell:
  later commands, relative paths, and `ragnart` finding its project. Claude Code follows it: the
  working directory it reports for the session, and records in every later transcript entry, becomes
  the project folder. It persists only when the project folder is inside the session's working
  directories; a folder created elsewhere is added with `/add-dir` first, otherwise the shell returns
  to the start folder. It does not move the session's **filing folder**: the Claude Code project folder
  under which the transcript is kept. The filing folder decides which `/resume` list shows the session.
  `/cd` does move the filing folder (Claude Code 2.1.337, probe 2026-12-07; D77). On a resume the hook
  finds the current project by location (D77), with no lookup of a session id (§4.5).
- **Relocating the session.** Claude Code 2.1.337 moves a running session with the operator's `/cd`
  (D77). Without `/cd`, a session is filed in the project folder only if it is created there, and the
  skill spawns a session in the project folder, a fork of the creating session, and
  tells the operator: "For further dialogue in ACME-Q2: `/exit`, then
  `cd <folder> && claude --resume <id>`." From then on the operator works in that session, and it is
  the project's working session. The `cd` in the instruction matters: `claude --resume <id>` finds a
  session from any folder, but the session then runs in the folder it was started from. The in-app
  `/resume <id>` cannot switch to it: it lists only the sessions filed under the current session's
  filing folder (tested with Claude Code 2.1.327).
- **The switch is the operator's, by this one instruction.** It is the most robust way, and the only
  one that does not depend on how the session was started. A launcher wrapper that switches on
  `/exit`, and opening the fork in a new tmux window, are not used: each works only in some clients.
  The skill words the instruction for the client it runs in, which it reads from the harness (Claude
  Code: `CLAUDE_CODE_ENTRYPOINT`, `cli` in a terminal): in a terminal, the command above; in a desktop
  app, the app's equivalent, opening the project folder and selecting the session. The desktop apps
  are not verified (§13.3).
- **The fork is a native session of the project folder** (verified with Claude Code 2.1.327). A fork
  made from another folder is filed under the project folder, carries all of the creating session's
  turns and tool calls, and records its own id and the project folder in every copied turn. Claude
  Code gives it the project folder's own per-folder state. When the fork starts, the session-start
  hook finds the project by location and adds the fork as a working session, so both sessions work in the ragnart
  project: the creating session, which worked in it until the switch, and the fork, which
  works in it from then on. Their shared turns are indexed once, with the creating session (§4.2,
  "One turn, one place"). Making the switch smoother is open (§13.3).

**Actions.** The operator speaks plain language. The agent, following the `/ragnart` skill (§7.4),
translates a request into a `ragnart` command. The `ragnart` CLI is plumbing: the operator does
not need to type it. A command acts on the ingestion host of the ragnart project's source, which holds
that ragnart project's files and its state database (§2.3).

| The operator says | Action | Command | Decided by |
|---|---|---|---|
| Nothing: the agent fetches a page while capture is on | The page is captured into the inbox | `ragnart capture <url>`, run by the capture hook | The capture hook |
| "add" a file, a folder, a page, a session or another ragnart project | A file or folder is copied into `resources/` without passing through the inbox; a page is the harness's fetch tool's output, saved to a file by the `/ragnart` skill and copied the same way; a session or a ragnart project is not added (D83). Then committed | `ragnart add` | The operator |
| "keep" an inbox item | It moves to `resources/` and is committed | `ragnart add` | The operator |
| "drop" a resource or an inbox item | It is set aside, deleted after the grace period, and committed (§7.5) | `ragnart drop` | The operator |
| "note" a remark | The remark is saved as a Markdown file in `resources/` and committed | `ragnart note` | The operator |
| A request for a summary, a commented index, a presentation, a chart | Collateral is written to `collateral/` and committed | `ragnart commit` | The operator |
| A question | A search at the current scope (§8) | The search API | The agent; read-only |

- **The command prints the action line; the model does not compose it.** For example:
  `[ragnart · keep · 2 items → resources]`.
- **A request that starts with an action verb is taken literally.** Any other wording is
  interpreted, and the agent states its translation before acting, as it does for scope (§8.4).
- **Every change to a ragnart project's content is a deliberate act**: a command, or a file the
  operator places into or removes from a managed folder by hand. Capture writes only to the inbox,
  which is not indexed. The session-start hook writes only its session's harness settings under `.claude/` (§7.4).
- **Capture is done by the harness, not by the model.** A capture hook runs after each call of the
  harness's fetch tool (below). A page reached any other way is captured only if the agent follows
  the skill's instruction, best-effort. A page the agent fetched and did not capture is still named
  in the session record.

**Capture.** `ragnart capture <url>` fetches the page itself, so the inbox holds the source and not
the agent's rendering of it. The page is therefore fetched twice, once by the agent and once by
`capture`; that is accepted.

- **The capture hook.** It runs after each call of the harness's fetch tool. As built, it is the Claude Code
  `PostToolUse` hook on `WebFetch` (`skills/ragnart/hooks/capture-hook.sh`), which reads the payload's `tool_name`,
  `tool_input.url` and `cwd`. When the notebook holding that folder (D77) has `capture` on (the `capture` key of
  `project.toml`; absent or `true` is on), the hook runs `ragnart capture <url>` detached, with its output appended to
  `.ragnart/capture.log`. It prints nothing and exits 0, so a slow fetch never holds up the conversation. Otherwise it
  does nothing. It runs as the same script on both harnesses: Claude Code's `PostToolUse` hook on `WebFetch` runs it
  directly; the OpenCode plugin (`skills/ragnart/opencode/ragnart.js`) runs it on a completed `webfetch` call, translating
  the event into the hook's stdin shape (`tool_name`, `tool_input.url`, `cwd`) first, de-duplicated so it runs at most
  once per call.
- **The skill routes every web fetch through the fetch tool.** Fetching a page is, for the model, a
  particular kind of tool use: the skill instructs it that a request such as "search the web" or
  "read this page" is done with the harness's search and fetch tools, never with `curl`, a shell
  command or another tool, so that the capture hook sees each page. A web search finds pages and
  the fetch tool reads them: the search-result list itself is not captured, and each page the agent
  then reads is. A page that has to be reached some other way is captured by the skill's instruction
  to run `ragnart capture <url>`, best-effort.

- Captured: the connector's output as fetched, raw, with no Markdown conversion (D100): every type the registry parses
  (an HTML page, a PDF, an Office file, an image, CSV, JSON, YAML, XML, a notebook, `text/plain`, `text/markdown`), kept under
  its own suffix (a page is `.html`). The type is the server's media type, or the URL's extension when the media type is missing or generic
  (`MEDIA_TYPE_FILE_TYPES` and `EXTENSION_FILE_TYPES` in `ragnart/capture.py`). Any other type is refused before its body is read, naming the
  type. The fetch goes through `origin_fetch.fetch_origin` (the claim, then the connector's fetcher, D100), which uses
  `capture.fetch_item` for a web page (D91), so the web connector's `hosts` and `exclude_hosts` apply, and an origin no connector
  claims is refused. The notebook keeps no conversion step. Search-result lists are not captured.
- `ragnart capture <url>` fetches over http and https only, with a timeout, a size cap checked while the body streams,
  and the RAGNART User-Agent. Every redirect is checked, the redirects are capped at five, and a non-2xx status is
  refused. The type is decided before the body is read. The page is stored as fetched; the registry's
  parser converts it when it is committed, as for any `.html` resource.
- A capture has no front matter (D100): a page's title is its HTML title, else none. Every capture, a PDF included, writes
  a sidecar `.ragnart/inbox/<name>.json` with its page origin, title and capture time (§4.5); the sidecar has no `final_url`. No label is reserved and
  no provenance entry is written until the item is kept.
- A second capture of the same URL replaces the item and restarts its expiry.
- A failed fetch is reported by the command. Under the hook, the message goes to `.ragnart/capture.log`, not to the
  conversation.

**Operator add.** Material the operator adds is a deliberate act and skips the inbox.

| Added | Result |
|---|---|
| A file of the notebook's index registry, wherever it is on that registry | Copied into `resources/` |
| A file of another registry | Not copied and not referenced: `add` refuses it, saying it cannot be added to this notebook (D83) |
| A folder of the notebook's index registry | Copied into `resources/`, with its files |
| A page | The harness's fetch tool's output, saved to a file by the `/ragnart` skill, copied into `resources/`. `add` does not fetch a URL: `--page-url` and `--fetched-at` record the URL and fetch time in the provenance entry, and `ragnart capture` is the command that fetches (above) |
| A link (`--url`) | Written as `resources/<name>.url`, a shortcut file holding the link, and added with the link as its external origin (D94). `add` does not fetch the link: the registry fetches it when the `.url` is ingested (D92). The link must be one the registry's configuration claims. The registry still fetches it (D100 point 5: next session) |
| A file or a URI with `--non-cached` (D100) | Written as `resources/<name>.ptr`, a pointer file holding the origin's URI, and no copy. The origin is fetched on the client at commit (the first fetch, or a changed pointer) and at `commit --refresh`, and the fetched bytes are committed under the pointer's key. Refused: a folder, a file in `inbox/`, `.ragnart/dropped/` or a temp folder, and a URI no connector claims |
| A file, cached (the default) | Copied into `resources/` as today. A path origin is re-fetched from its original by `commit --refresh`, unless the original is in a temp folder, in `inbox/` or in `.ragnart/dropped/`; a page added with `--page-url` is re-fetched from its page URL when a connector claims it (D100) |
| A file in the ragnart project's own `inbox/` or `collateral/` | Moved into `resources/`, not copied: a keep, or collateral made a resource. Its provenance entry follows it |
| A session, or another ragnart project | Not added (D83). A folder that contains a ragnart project below it is refused, naming that project |

**A link becomes a `.url` resource (D94).** Inside a notebook, `add --url <link> [--name <file>.url] [--title <text>] [--accessed-at <time>]` writes the shortcut and adds it with the link as its external origin, as `--origin` does for a file. It is the route for a link the notebook keeps as a resource. A file taken from an external system with its own item (a parent, a title in that system) is added with `--origin`. Outside a notebook `--url` is refused, naming `add --origin`.

**An add copies a file of the same registry.** Whether the original is already an item of that registry somewhere
else does not matter: it was not a resource of this ragnart project, and the copy is. A file of another registry is not
copied and not referenced (D83).

- The copy is a snapshot. A later edit of the original does not reach it until `commit --refresh` re-fetches
  a cached copy whose origin is claimed (D100), and the copy stays when the original is moved or deleted: a refresh that finds
  the origin gone reports it `missing` and keeps the copy.
- **The copy is the ragnart project's own file, and it may be edited.** An edit is re-indexed at the
  next commit. The original never sees it, and the provenance still names where the copy came
  from.
- The copy travels with the ragnart project and falls under its access rule (§6.1).
- Its origin and the time of the add are recorded in `.ragnart/provenance/` (§4.5).
- The cost is a duplicate file and a second ingestion. It is accepted for robustness and
  simplicity. Identical copies collapse into one hit in a search at scope `all` on one registry (§9.1).
- A file placed into `resources/` by hand is material of the ragnart project too, with no provenance
  entry (§4.5).

**`add` and `commit`.** A file in a managed folder is material of the ragnart project from the moment
it is there; a commit is what indexes it.

| Command | What it does |
|---|---|
| `ragnart add <path>…` | Copies each item into `resources/`, records its provenance, then commits and waits |
| `ragnart add --no-commit <path>…` | Copies and records, and nothing more. The items are indexed by the next commit |
| `ragnart commit` | Indexes every file of `resources/` and `collateral/` that is not indexed yet, removes from the index every file that has left them, and waits for the outcome of each file |

- **A commit reconciles `resources/` and `collateral/` with the index; it never indexes `inbox/`.** It covers everything present when it
  starts, however it got there: an add, a keep, collateral, or a file placed by hand. It is
  idempotent, and it records no history (§1.2, deviation F).
- **Changes made by hand in `resources/` and `collateral/` are picked up by the next commit**, never by the
  scheduled run. Until then they are uncommitted changes, counted on the status line (§7.4).

| Done by hand in `resources/` or `collateral/` | At the next commit |
|---|---|
| A file added | Indexed: the manual equivalent of `ragnart add --no-commit`, without a provenance entry |
| A file edited | Indexed again |
| A file deleted | Removed from the index at once (below) |
| A file renamed or moved within `resources/` and `collateral/` | A move when its content hash matches one-to-one (§4.2): the key changes and nothing is re-embedded. Otherwise a deletion and an addition |

- **A commit removes at once.** A file that has left `resources/` and `collateral/`, by a drop or by hand, leaves
  the index in that commit, with no tombstone: the commit is the operator's deliberate act, and
  undoing it means restoring the file and committing again. The guard is against a folder that cannot
  be read: a commit runs no deletion phase when the project folder or one of its managed folders
  cannot be read, or when the folder no longer carries the ragnart project's `id` (§10.6, R13). The
  24-hour tombstone of §10.2 belongs to the global crawl, where a vanished file may be a mount failure
  that nobody asked for.
- **There is no implicit commit.** The scheduled run never commits a ragnart project: a ragnart
  project's index changes only by `ragnart add`, `ragnart commit` and `ragnart drop`, and every file
  of a commit gets an outcome that is reported to whoever ran it. A file placed or deleted by hand is
  an uncommitted change until the next commit: it is not found, or still found, at scope `project`
  until then. Uncommitted changes are shown, not applied: the session-start hook's listing and the
  status line count them (§7.4), as `git status` does, and the skill offers a commit when a question
  at scope `project` meets uncommitted changes. It does not commit on its own.
- **What changes without a commit, by design.** The existence of the ragnart project is checked
  by the scheduled sync: a missing folder is guarded as §4.5 says.
- **An `add` waits for the commit that covers it (R4, R5; built in NB-B7).** An `add` places its files under the
  commit lock and records the index generation it saw. Its trailing commit then waits up to 60 seconds. If a commit
  that bumped the generation past it has run or is running, the `add` waits for the lock and reports that commit's
  outcome for its own files, with no second commit. If the lock is free and no such commit exists, the `add` runs the
  commit itself. If the lock is still held when the 60 seconds end, the `add` exits 75 and names the holder. A
  `commit` does not wait: it exits 75 at once.
- **Every file gets an outcome**, never silence:

| Outcome | Meaning | What follows |
|---|---|---|
| Indexed | The file is in the index, with its chunk count | — |
| Refused | An admission rule rejected it (§5.2), with the reason | The file stays in the folder: location is membership. The refusal is recorded, and later commits do not retry it until the file changes |
| Failed | Parsing or embedding failed | The file stays and is marked as an error. The next commit retries it, under the retry rule of §5.2 |
| Pending | The wait ended before the file was processed | Not an error. Ingestion continues in the background |

- `add` and `commit` exit with a non-zero code when any of their files was refused or failed.
  `ragnart status`, scoped to the ragnart project, lists the files that are not indexed and why.
- **A commit that waits depends on the split of the registry and the ingestion side** (§2.3). On the
  ingestion side, a commit only walks `resources/` and `collateral/`, plans and submits. It holds
  `.ragnart/commit.lock` and not the single-writer lock of the scheduled run (§10.3), so it does not
  wait for a scheduled run. The waiting is on the registry's status of each submitted item. The registry's priority
  for an interactive submission over the bulk of a scheduled run is not built (NB-11): the intake timer
  runs every minute instead. Without the split, a commit would meet the lock of a scheduled run that parses
  for hours. The concurrency rules are in §10.6.

**Collateral.** Distill produces a document on demand from the ragnart project's resources: an
executive summary, a commented index of its material, a presentation, a chart. It is written at scope
`project` and grounding `strict`, and it is the operator's.

- **Collateral is the operator's: written or edited by hand, or promoted from a draft with
  `ragnart promote`; the agent never writes into `collateral/`.** The agent writes its working documents
  into `drafts/`, a managed folder beside `collateral/` that is not indexed (D69), and keeps them current.
  `ragnart promote drafts/<file>` copies a draft into `collateral/` as a snapshot, records the draft as its
  origin in the provenance, and commits that one file. Promotion is the operator's act: the skill runs it
  only when the operator asks. A commit then indexes collateral as it indexes resources, with no gate on its
  origin. There is no `distill` command (D9).
- **Collateral is Markdown, and every label in it is a link.** A summary or a commented index is a Markdown
  file. Each `Resource-N` and `Collateral-N` in it is `[Resource-N](<target>)`, where the target is the
  resource's notebook path (`../resources/<file>`, D78), and the file's YAML front matter and one `Coverage:` line
  are the only exemptions (D69, `docs/RAGNART-workflows.md` §2.4.4). A file that breaks the rule is refused by
  `commit` on its own row, and `ragnart collateral check` reports the same findings. A presentation or a
  chart is produced from a Markdown source and kept beside it, so every piece of collateral has a Markdown
  file that states its sources.
- **Citation target and origin (D78, built in NB-B5 with CF-7).** The citation target is always the resource's local file, for a page and an external item alike; the origin URI, when there is one, is written after the link as ` — <uri>` and never followed. `ragnart ls-files --links` prints each resource's origin, and the registry's search results carry it as `origin_uri`.
- **Not built (NB-17): the model lists the sources; the commit records their state.** The front matter's
  `sources:` would list the resources it was made from, by their paths in `resources/` and by the labels of
  references. The first commit that indexed the collateral would record the content hash of each listed
  source in `.ragnart/provenance/`; the model would never compute or copy a hash. A listed source that does
  not exist would be reported at that commit. **Dropped (D79, as built in NB-B5):** this scheme is not built, and coverage is decided from link-form citations and the `Coverage:` line (above), never from a `sources:` list.
- **Working files stay out of `collateral/`.** Scratch and intermediate files the agent writes go to
  `drafts/` (an unindexed managed folder), elsewhere in the project folder, where they are external and not
  indexed, or in a temporary directory. Only finished collateral is written to `collateral/`, by hand or by
  promotion.
- It is indexed with `source_type = collateral`, so a result shows it as derived material and not
  as a source. Its weight in results is a `type_weights` setting (§9.2).
- An inbox item that it lists is kept.
- **Stale collateral is reported, never repaired.** The mechanism built is the time-based one of D67, not the
  `sources:` scheme above: a collateral item is stale when a resource changed after the item was last validated,
  and `ragnart collateral confirm` resets it. The status line shows that state as advisory. RAGNART never
  regenerates, drops or confirms collateral on its own, and the unattended refresh updates drafts only (D69).
  The `sources:` scheme remains not built (NB-17).
- **Collateral is the ragnart project's output, kept apart from what was gathered.** It stays in
  `collateral/`. `ragnart add collateral/<file>` is refused: a collateral file does not become evidence again (D80).
- **Why collateral is kept apart.** Both folders are the ragnart project's material, indexed by its
  commits, but they do not carry the same weight as evidence. A resource was gathered and chosen by
  the operator. Collateral is the ragnart project's own synthesis, written by the operator from those
  resources, by hand or by promoting a draft the operator chose. Under `strict` grounding, an answer resting
  on collateral rests on a summary someone wrote, which is circular unless it is marked: a hit from collateral is therefore shown as derived
  material (`source_type = collateral`), carries its own `type_weights` setting, and is the only
  material checked for staleness. Promoting collateral to a resource is the operator vouching for it
  as material. The mark is the folder and not a field in the file, because membership is by location
  (§4.5): a field in the file is lost when a file is placed or edited by hand, and a folder cannot be.

**The ask loop.** A question is asked at project scope. When the answer is "no good hits in this
scope" (§8.3), the operator widens the scope or opens the grounding. What is found there can be
added to the ragnart project: an Archive file as a copy and a web page as a capture; a session or another ragnart
project is not added (D83). The same question is then answered at project scope.

Relations between resources are not recorded. Search relates them when a question is asked.

### 7.4 ragnart project context

**Status.** Not yet built; NB-19.

Working in a ragnart project gives the same experience as a Claude Code session in a git repository: the
harness knows where it is, and nothing has to be re-seeded.

| Layer | Content | Use |
|---|---|---|
| **Resources** | `resources/` | Searched (§8) |
| **Collateral** | `collateral/` | Searched; shown as derived material |
| **Working set** | The Transient tier: `inbox/` | Read directly by the agent |

**The catalogue is a listing, not a file.** No index file is kept in the ragnart project: it would duplicate
the state database and the folders, and could disagree with them.

- `ragnart ls-files`, scoped to the ragnart project, lists its resources and collateral, each with
  its outcome (§7.3).
- `ragnart ls-files --others` lists its inbox, each item with its origin and expiry date.
- The resource listing reads the state database of the ragnart project's ingestion host (§10.3). From
  another host it is served by the item-listing endpoint (§12). The inbox listing reads the folder.

**How a session learns it is in a ragnart project.** Three parts, each mirroring how the harness knows git:

| Part | Carries | Counterpart for git |
|---|---|---|
| The `/ragnart` skill, installed once for all ragnart projects | The action vocabulary (§7.3), the librarian rules (§8) and the capture policy. It is the same for every ragnart project and is refined over time. | The harness's built-in git instructions |
| The session-start hook | Finds the session's current project by location: the nearest `.ragnart/` at or above the session's folder (D77). In Claude Code, the skill's entry step runs the hook in `--client claude-code` mode after `/cd`, with the session's id, and the hook writes the session state. The hook then injects the ragnart project name, scope, grounding and a capped listing: counts, uncommitted changes and the most recent items. A session with no current project, outside every project folder, gets nothing: the hook is silent and writes nothing. | "This is a git repository", and the status snapshot |
| The status line | Ragnart project, scope, grounding, inbox count and the count of uncommitted changes, at all times. **Built (D68), without the inbox count** (the Inbox line is v0.4c): `skills/ragnart/statusline/ragnart-statusline.sh` renders the notebook or the registry search from the session's state file (`~/.local/state/ragnart/sessions/<session id>.env`, written by `skills/ragnart/bin/ragnart-stage` and the CLI's `add` and `commit`) and from the notebook's `index.json`; the operator installs it (`docs/RAGNART-statusline-install.md`) | The branch name |

**RAGNART mode: entering, and no exit (D64).** A session is in RAGNART mode for its whole life once it has a current
project. It enters implicitly: by starting at or below a project folder, where the session-start hook finds the
nearest `.ragnart/` and writes the session's marker, or by `/ragnart open` and creation from a session (§7.3). There is
no `/ragnart exit`, since a session works in at most one ragnart project for its whole life (§4.5) and its current
project, once set, does not change. A session leaves its ragnart project only by ending: `/exit`, then a new session
started elsewhere. Answering beyond the project inside the session is a change of scope or grounding (§8), shown on
the status line while it lasts, and never an exit. The status line follows the session's marker, not its current
directory, so a `cd` out of the project folder does not take the session out of RAGNART mode. Outside every notebook, `/ragnart search` and `/ragnart exit` run a different workflow, entered and left explicitly (D66); `/ragnart search` run inside a notebook is a one-off and does not leave this one (D66).

In Claude Code the hook runs on new, resumed and compacted sessions, and after `/clear`; its input
says which. The OpenCode equivalent is open (§13.3).

**Resume and compaction.** On each, the hook restores the session's working context; nothing else
carries it over.

| | After a compaction (same process) | After a resume (new process) |
|---|---|---|
| Current project | Found again, by location (D77) | The same |
| The session's shell | Unchanged: still in the project folder | Back in the directory the session started in. The hook names the project folder, and the skill moves the shell into it before its first `ragnart` command |
| Scope and grounding | Back to the ragnart project's defaults, shown on the status line (§4.5, §8.4) | The same |
| The librarian rules | Re-injected by the hook as a short block: strict grounding, the status line copied from the API's response, every web fetch through the fetch tool, `ragnart` commands only in the current project. A compaction can summarise the skill's instructions away, and losing `strict` silently is the failure the librarian principle exists to prevent | The same |
| Project context | The ragnart project's name, scope, grounding and folder, and a capped listing: counts, the most recent items, the inbox count and the uncommitted changes | The same |

**Built (D77, NB-B6, 2026-12-08).** After a resume, the current project is found by location only (the session's folder); there is no registry lookup. The session's folder is the transcript's folder, which `/cd` moves, and the status line reads it as `workspace.project_dir`, not the shell's `cd`. A session whose notebook cannot be decided from its location is not guessed: the status line shows "notebook unclear", naming both notebooks, and `/ragnart status` warns the same way.


- **Context is the session's current project**, set by location (the nearest `.ragnart/` at or above
  the working directory when the session starts) or by creating a ragnart project (§7.3). Other
  ragnart projects are searched **explicitly by name**, at a selection scope (§8.1): "structure the
  docs the way AYA does" searches `name:AYA`. That reads AYA and acts on nothing in it (§7.3).
- **Context is alive.** Each session adds to it.
- **Location is resolved within a source.** A session's working directory is a path on its own host,
  so the hook finds only a ragnart project held by a source of that host (§4.7). A ragnart project on
  another source, such as a shared one on a registry source reached from a laptop, is named explicitly
  (§8.8), and a session there is reached by search (D83).
- **A code repository is not a ragnart project** (§4.5). Its files are `global` items, found at
  scope `all`. A ragnart project about a repository is a folder of its own, created by `init`, and the
  sessions held in the repository are added to it explicitly: a session started at the repository's
  root has no current project.

**Ragnart project resources are not the harness's memory files.** Claude Code keeps its own memory files per
working directory. RAGNART neither writes nor replaces them.

| | Claude Code memory files | Ragnart project resources |
|---|---|---|
| About | How to work in the ragnart project, and its state | What the material says |
| Written by | The agent, on its own judgement | The operator's adds and keeps |
| Reachable from | Claude Code, for that working directory | Any client; indexed and cited |

**A ragnart project has no ingestion mode.** Its content is curated: only its resources and
collateral are indexed as its own (§7.2). The other files of its folder are not its content, and
they are not indexed (§1.2, deviation D).

Captured material is noise until it is kept, and the session in which it was used is already
archived and resumable in the Runtime tier.

A folder that must be searchable by meaning before curation is added as a whole: `ragnart add
<folder>` copies it into `resources/` (§7.3). Kotaemon uploads are operator adds: they enter directly
as resources, and are committed.

### 7.5 Transient lifecycle

**Status.** Built in NB-B7 (2026-12-08; NB-14, and NB-15 for Claude Code): the inbox, `capture` and its Claude Code
hook, keep, restore, `drop`, `gc` and the inbox listing. Not built: the OpenCode capture plugin, and the Persist event
of the table below (a collateral that cites an inbox item as a source does not yet persist it).

The inbox is a cache of files. It is not vector-indexed, so capture, drop and expiry write nothing
to Qdrant. The only write to the index is a keep.

| Event | By the operator | Automatic |
|---|---|---|
| Enter | A file placed in `inbox/` | Capture (§7.3) |
| Persist | "keep" | A piece of collateral lists the item as a source |
| Leave | "drop" | Expiry, `inbox_expiry_days` (default 30) after capture |

- **Expiry is announced.** The inbox listing (§7.4) shows each item's expiry date. A file placed in
  `inbox/` by hand expires 30 days after its modification time.
- **A drop is undoable.** A dropped item moves to `.ragnart/dropped/`, with its sidecar, and is deleted 7 days after
  it was dropped (the grace period). Until then `ragnart add .ragnart/dropped/<item>` restores it under a fresh label:
  labels are never reused, so the restored file takes the next number (D84).
- **Dropping a resource** sets its file aside in the same way, and `drop` commits, so its chunks
  leave the index at once (§7.3). A restore within the grace period indexes the file again, at the
  next commit.
- **`ragnart gc` deletes** expired and dropped items, with their sidecars. It runs at the start of every commit,
  best-effort (a failure is a warning and the commit still runs), and as its own verb under the commit lock. It is not
  part of the ingestion run, since a notebook may live on a host with no ingestion run. It changes no index: inbox
  items were never indexed, and a drop has already committed. It also trims `.ragnart/capture.log` to its last 256 KiB
  when the log exceeds 1 MiB.
- **RAGNART deletes files only in a ragnart project's `inbox/` and `.ragnart/dropped/`** (with their sidecars under
  `.ragnart/inbox/` and `.ragnart/dropped/`), never elsewhere in a source (§1.2, deviation B). The capture log is
  trimmed, not deleted.
- **The inbox stays small.** Reading files directly works for a bounded working set, and expiry
  keeps it bounded. A larger body of material is kept, which indexes it.

## 8. Retrieval: scope and grounding

**Status.** The API part is built in v0.2: `GET /v1/search` requires `scope` (§8.8) and echoes the
resolved scope, and `GET /v1/projects` lists the ragnart projects (§12). Not built: the `/ragnart`
skill and commands, and the client-side values `project` and `none` (NB-7). The `/rag` command
passes `scope=all` (§8.9).

### 8.1 Two different dimensions

Every answer is governed by two settings that answer different questions. **Scope** is where
evidence may come from. **Grounding** is whether an answer may go beyond that evidence. Either can be
changed without the other, but they are not fully orthogonal: what each means depends on the other,
and not every combination makes sense ("Where the two meet", below).

**Scope — where evidence may come from**

| Value | Searches |
|---|---|
| `project` | The current ragnart project: its resources and collateral (§4.5). A ragnart project nested in its folder is not part of it, nor are the other files of its folder: they are not indexed (§1.2, deviation D). Inbox files are not searched: the agent reads them directly (§7.4) |
| `<selection>` | ragnart projects named explicitly: names (`ACME-Q1`), paths (`~/Gin-AI/projects/AYA`), subtrees (`~/Customers/`), tag filters (`kind=customer`, `segment=ISV`), in any combination |
| `all` | Everything the principal may read: the items outside every ragnart project (`project_id` `global`, filtered by owner and file type as today, §4.6), and all accessible ragnart projects |
| `web` | The web, through the harness's search and fetch tools. Resolved by the client and never sent to the API (§8.8). Every page read is captured into the current ragnart project's inbox by the capture hook (§7.3), so it can be cited and checked later. Combines with any value above: `project` with `web` searches the ragnart project, then the web; `web` alone searches only the web |
| `none` | No retrieval |

**Name terms in a `<selection>`.** A name term names a ragnart project by its unique `name` (§4.5),
resolved through the `projects` records to its `project_id`. It is the stable way to name a ragnart
project, because a path changes when its folder moves. The operator may write a bare name: the client
completes it to a name term and shows the completed term.

**Path terms in a `<selection>`.** A path term names a ragnart project by its source and its path
(§4.5). It is resolved through the `projects` records to that project's `project_id`. The operator
may write a bare path: the client completes it with its default source (§8.2) and shows the
completed term. Path selection over items outside ragnart projects
is not part of the baseline data model and is not scheduled (§4.6): a path would need a per-item
list of ancestor directories, an item can be reached through several paths (§1.2, deviation C), and
a path goes stale when its item moves.

**Grounding — whether an answer may go beyond the evidence**

| Value | Meaning |
|---|---|
| `strict` | Only the evidence found at the current scope: retrieved passages, pages read when the scope includes `web`, the inbox files of the current ragnart project, cited as inbox, and, in a notebook's ask, the notebook resources that the search ranks first, read within a budget (D99). Every statement cites its source. When the evidence is not there, the answer says so and stops (§8.3); a notebook's ask says what it read. |
| `open` | The evidence at the scope first, cited; beyond it the model's own knowledge, marked as uncited. A statement is one of three kinds: cited from RAGNART; cited from a page read on the web, which is captured (§7.3); or uncited, from the model. |

**Where the two meet.** Scope and grounding are different concepts, and each answers its own
question, but they are not independent.

- **The web is a scope, not a grounding.** The web supplies evidence: a page read is cited and
  captured like any other source. Placed under grounding, as the outermost reach of `open`, it would
  bundle two different widenings, more evidence and no evidence, into one switch. Then "answer only
  from sources, with the web as a source" could not be expressed at all: reaching the web would also
  let the model answer from its own memory. Keeping the web under scope makes `strict` with `web` the
  librarian's way of gathering sources from the web.
- **Not every combination makes sense.** Scope `none` with grounding `strict` asks for answers that
  rest only on evidence while searching for none: every question can only end in "no evidence". The
  combination is accepted, because actions still work under it (below), but it is nonsensical for
  asking, and the client says so when it is set.
- **A widening of either is the operator's act** (§8.4). Adding `web` to the scope is a widening like
  any other, and the agent never makes it on its own.

**What `strict` guarantees, and who guarantees it.**

| Part | Guaranteed by |
|---|---|
| Which evidence exists at the scope, how relevant each passage is, and whether it is enough to answer from (§8.7, §9.2) | The search API |
| The status line and the "no good hits" stop, copied from the API's response and not judged by the model (§8.3) | The `/ragnart` skill: a fixed request template, and the rule to copy the echoed scope and stop when the API reports no good hit |
| Using only that evidence, and citing every statement | The model, following the `/ragnart` skill. Best-effort, as capture is (§7.3) |

The first part is RAGNART's guarantee. The second is a fixed procedure of the skill: the model fills
in the query and copies the response, and never judges relevance itself. The third is an
instruction. `strict` is meant to
govern every informational answer in the session, not only those for which the agent chose to
search, and under it a statement of fact without a citation is a fault. No component of RAGNART sees
an answer that used no retrieval, so RAGNART cannot detect that fault: in free conversation, staying
within the evidence is best-effort.

**Actions are not answers.** Editing a file, running a command and fetching a page the operator
asked for are actions, and `strict` allows them. A page the operator asks for by name is a one-off
`web` scope for that page: it is captured into the inbox (§7.3), and an answer may then cite it as
inbox.

### 8.2 Defaults

Smallest first: the librarian is always on duty.

| Where the session starts | Scope | Grounding |
|---|---|---|
| Inside a ragnart project | `project` | `strict` |
| Outside any ragnart project (its items are `global`, §4.6) | `all` | `strict` |

Both defaults are `strict`; `docs/RAGNART-workflows.md` §1 and §2 describe the registry search and notebook workflows these defaults belong to (D66).

The defaults are tunable at three levels, each overriding the one before it, as the knobs of §9.2
are: `ragnart.yaml`; the ragnart project's `project.toml` (`scope`, `grounding`), where `init` writes
`grounding = "strict"` (§4.5); and the session or the single request (§8.4).

**Default source.** A path term sent to the API always names its source (§8.8). The client holds a
default source, with which it completes a bare path: the source of its own host that holds ragnart
projects. The default is explicit, visible and changeable. It is a setting of the client;
`/ragnart status` shows it; every completed term is shown with its source (§8.3); and the operator
changes it with `/ragnart source` (§8.4). Not built: it arrives with the `/ragnart` skill (NB-18).
The `/rag` command sends `scope=all`, which has no path term.

### 8.3 Visibility

Every answer that used retrieval starts with a status line, copied from the API's response: the
scope it shows is the scope the API echoes as searched, not the one the agent meant to search:

```
[ragnart · scope project ACME-Q1 · grounding strict]
```

A ragnart project is shown by its name (§4.5). A path term the operator used is shown with its
source, as `<source>:<path>` (§8.8), so the default source the client
applied is always visible.

When the API reports no good hit (§8.7), under `strict` the answer ends there:

```
[ragnart · scope project ACME-Q1 · grounding strict]
No good hits in this scope. You may widen it (/ragnart search @<registry>, including web) or open the
grounding (/ragnart grounding open).
```

In a notebook's ask the stop applies only when no resource is behind any result: the notebook reads those resources
before it answers (D99). The registry search keeps the stop as written. The response does not suggest where else to
look. Under `open` (§8.1) the answer says there is no evidence at this scope and continues with the model's own knowledge, uncited.

Between answers, the harness status line shows the project, scope, grounding and inbox count at all
times (§7.4).

### 8.4 Changing scope and grounding

Changes are made **only by the operator**, and always shown.

| How | Effect |
|---|---|
| `/ragnart grounding strict \| open` | Sets the grounding in the same way. Built minimally (D68): for the session, in both workflows, shown on the status line; a resume, a compaction or `/clear` returns a notebook session to the project's grounding (the SessionStart hook re-enters the notebook), and a registry search session keeps it until `/ragnart exit` |
| `/ragnart ask --scope <…> [--grounding <…>] "<question>"` | One answer at that scope; the session settings are unchanged |
| `/ragnart source <source id>` | Not built: deferred (NB-20). It would set the default source that completes a bare path term (§8.2) |
| `/ragnart exit` | Leaves the registry search workflow, outside every notebook; refused inside a notebook, which has no exit (D64, D66). Built minimally (D68): it removes the session's state |
| `/ragnart status` | Shows the current scope, grounding and default source |
| Natural language that names a scope | The agent may interpret it, and states its translation before the results, e.g. *"Any customer in the ISV segment" → searching `kind=customer, segment=ISV` across all accessible projects* |

**Dropped (D77, NB-B6, 2026-12-08).** `/ragnart scope` is dropped: no purpose beyond the explicit `/ragnart search @<registry>` (D56) and the open-grounding side chat, which already cover widening outside a notebook. `/ragnart source` (the row above) is deferred (NB-20).

The agent never widens or narrows the scope, or opens the grounding, on its own initiative.

Capturing a page into the inbox (§7.3) changes neither the scope nor the grounding.

### 8.5 Examples

| Situation | Status line and behaviour |
|---|---|
| In the ragnart project RAGNART-notes: "what is our snapshot retention?" | At `scope project RAGNART-notes · grounding strict` the answer is "no good hits" (in a notebook, the resources behind the results are read first, D99), unless that document was added to the ragnart project. At `scope all`, set by the operator, the answer quotes `docs/RAG-strategy.md`, a `global` item, with citations |
| In RAGNART-notes: "structure the docs the way AYA does" | Agent states "scope: `name:AYA`"; searches AYA |
| Working on customer A: "which other customers use vendor ABC?" | Agent states "scope: `~/Customers/` except `~/Customers/A`"; results grouped by customer, each with its source |
| "PDF files about Qdrant modified in the last month" | Filters `file_type=pdf`, `modified_at ≥ <date>` at the current scope |
| "OpenCode sessions last week about snapshots" | Filters `source_type=opencode_session`, `modified_at ≥ <date>` |
| Outside any project: "where did I write about Qdrant aliases?" | `scope all · grounding strict` |

### 8.6 Filtering

- **Structured filters** on any search: `source_type`, `file_type`, time ranges on
  `modified_at` and `ingested_at`, project tags (resolved to project ids). Turning a natural
  language request into filters is the client's job; the API accepts only structured filters.
- **Metadata-only queries** ("which PDFs changed last month") have no text to match and are
  answered from the state database through a listing endpoint.
- **Semantic plus metadata** queries run in Qdrant with payload filters.

### 8.7 Result shape

**Status.** Built: results are **collapsed** by `content_hash` (§9.1). The hit that represents a group
carries `locations`, the source path of every identical copy. A hit carries its `source_id`, `source_path`, file
name, `file_type`, `session_title`, passage (`content`, the `parent_text`), `score`, `content_hash`
and `locations`. Not built: the project, `source_type` and `modified_at` fields in a hit, and grouping
by project.

A hit names its origin by `source_id`, key (`source_path`) and display label. It makes no promise
that the caller can open the item: a key is meaningful within its own source only, and the caller may
be on another host (§4.2).

**The relevance verdict.** The response says how good the evidence is, so that the "no good hits"
stop (§8.3) is a fact the API reports and not a judgement of the model.

**Built.** Every response carries `reranked` and `good_hits`, and every hit an `id`; each hit carries
`rerank_score` when reranking ran. The value of `min_relevance` is in §9.4. A hit from a notebook item carries
its `label` (`Resource-<n>` or `Collateral-<n>`, the notebook reference index of §4.5), built in v0.4a session 2;
the field is empty for any other item.

| Field | On | Meaning |
|---|---|---|
| `id` | Each hit | A short handle, unique within the response, that an answer cites |
| `rerank_score` | Each hit | The reranker's score for the hit: the relevance signal (§9.2). Absent when the reranker did not run |
| `good_hits` | The response | The number of returned hits whose rerank score is at or above `min_relevance` (§9.2) |
| `reranked` | The response | False when reranking was off or the reranker failed. The hits are then in Qdrant order, and none counts as a good hit |

A hit names its item and returns the passage. It does not say where in the item the passage is:
`page` is `0` on text chunks and real on picture chunks (§4.4, §5.6).

### 8.8 The API

- `scope` is **required** on every search; there is no server-side default. A request without it
  is answered with HTTP 422.
- `scope` is repeatable, and the projects searched are the **union** of its terms. Each term is one of:
  - `all`: every ragnart project and the `global` items (owner rule). No project filter is sent.
  - `<source>:<path>`: the ragnart project at exactly this path on its source. A path that names no ragnart
    project is HTTP 422, with a message that names the path.
  - `<source>:<path>/`: the ragnart project at this path, if there is one, and every ragnart project whose
    folder is below it. It selects by where the folders are now, and implies no relation between
    those ragnart projects (§4.5). A path that names no project at or below it is HTTP 422.
  - `name:<name>`: the ragnart project with that name, compared without regard to case. A name that
    no ragnart project carries is HTTP 422. Built (v0.4a session 2): the name is compared case-insensitively
    over the ragnart projects only, so `global` never matches. The principal of the request is passed to
    `resolve_scope()` and is not enforced yet (§14 D46).
  - `label:<label>`: the items whose reference label is this one, `Resource-N` or `Collateral-N`, matched exactly and case-sensitively as stored. A label is unique only within a notebook, so a `label:` term is refused unless a project term (`name:`, `tag:` or a path) is in the same scope, and it is refused beside `all`. The `label:` terms are ORed with each other, and the label selection is ANDed with the project and source selections: `name:<name> label:Resource-18` is the items of that project whose label is `Resource-18`. Built (lf-27).
  - `tag:<key>=<value>`: every ragnart project carrying that tag. A tag that no project carries, or
    a term without a non-empty key and value, is HTTP 422.
  - `source:<id>`: every item of that source, with no project restriction; the id is case-insensitive. Built
    (v0.4b S3). The `source:` terms are ORed with each other, and the source selection is ANDed with the project
    selection that the other terms make: `source:claude-aws-mba name:CCC` is the items of project CCC that come from
    that source. A bare `source:<id>` restricts to the source only. `all` combined with `source:` terms means every
    item of those sources. The client command passes it through unchanged (§2.4.3).
  - An empty term is HTTP 422.
- **A path term names its source**: `<source>:<path>` and `<source>:<path>/`, split at the
  first `:`. The API has no default source, as it has no default scope: a path term without a source
  is HTTP 422. `tag` and `name` are reserved and are never source ids, so `tag:<key>=<value>` and
  `name:<name>` stay unambiguous. `all`, name terms and tag terms carry no source. Built: the
  source-qualified forms. Only a source whose project support is built accepts a path term, which is a filesystem source that holds projects
  today (endpoint project support is not yet assigned to N or F); a term on any other source is HTTP 422, and so is a bare path.
- **A ragnart project's `scope` key adds terms (D83).** The key holds extra scope terms (D12 grammar), which the skill
  passes with the notebook's own `name:` term as one `--scope` each. The API does not read `project.toml`, and nothing
  about the terms is stored in Qdrant.
- A selection (any term except `all`) never includes the `global` items. Only `all` includes them all.
- `project` and `web` are resolved by the client, and `none` causes no retrieval call at all. None of
  them is sent to the API: `web` means the harness's search and fetch tools. The client sends
  `project` as the `name:` term of the current ragnart project, and the terms of its `scope` key (D83), which the skill
  reads from the `scope:` line of `ragnart where`. A `none` term that is sent anyway is a path term and is answered with
  HTTP
  422.
- The response **echoes the resolved scope** in `scope`: `all` (whether `all` was a term), `global`
  (true only for `all`), and `projects`, the ragnart projects actually searched, each as `id`, `path`
  and `name`, and with its `source_id`. It also echoes `max_hits_per_source` (§9.2).
- The API returns evidence, and its verdict on that evidence (§8.7). It writes no answer. Strict
  grounding of the answer is applied by the client (§8.1): the `/ragnart` skill and commands for
  Claude Code and OpenCode, the prompt configuration in Kotaemon. The skill is where the librarian
  behaviour is defined.
- **How the agent searches.** The `/ragnart` skill calls `GET /v1/search` with a fixed request
  template, as the `/rag` command did before its retirement in v0.4b S3 (§8.9). Two properties make it trustworthy, whatever the
  mechanism. The request is built from the session's settings: the scope term is the current
  project's `name:` term or the scope the operator set in this conversation, never one the model chooses; a one-off scope is used
  only when the operator asked for it. The verdict comes from the API: the model copies the echoed
  scope into the status line and stops when `good_hits` is 0, and does not judge relevance from a
  score. A `ragnart search` CLI verb that renders the response in code is added only if the
  template proves unreliable in practice. The former `/rag` command's rule, which judged relevance
  from `score` below 0.45, does not survive: in hybrid search `score` is a rank-fusion value
  (§5.5).
- **Several registries.** A search goes to each registry the client is registered with, or to the one registry that an
  `@registry` prefix in front of the scope names (§2.4.3). Each registry resolves the scope against its own store
  and answers with its own hits and verdict, and the client keeps them apart (D31, D56). The registries come
  from the client's registration card, and no registry address is fixed in the skill.

### 8.9 The `/rag` command (retired)

**Status.** Retired in v0.4b S3: built in the code, and removed from both Claude Code copies of the command in the
S3 home window (done 2026-11-28). OpenCode gets no RAG command for now (operator decision, 2026-11-27), and that is
recorded here, not left as a gap. Nothing replaces `/rag` by name. Its job is done by `/ragnart search`, which runs
the client command of §2.4.3 (`ragnart search`), and `/ragnart registry list`, which runs `ragnart registries`.

Before its retirement, `/rag` was an alias of `/ragnart`: `on` set grounding `open`, `only` set grounding `strict`,
`off` set scope `none`, and `search <query>` made a one-off `ask`. Every search request it sent carried `scope=all`,
and it judged relevance from `score`, which §8.1 and §8.7 replace with the API's verdict. The `/ragnart` skill
answers strictly from good hits, and it does not carry those settings over.

**Syntax of `/ragnart search`** (operator, 2026-11-27, S3 decided). Free text for everything except registries. The
registry is named by `@name` tokens, which are required: several are allowed (`@aws @home`), `@all` means every
registry on the card and is explicit only, and there is no default registry. The skill maps the sentence to CLI
flags and scope terms, and the answer begins with each registry's status line, echoed from the API, so the applied
scope and filters are visible. When a phrase maps to no scope term, the skill asks; it never invents a registry or a
scope term. Each registry gets its own block (status line, hits cited `[registry/label]`, or unreachable, 401, or no
good hits), and verdicts are never merged (D56). The syntax is revisited after CF-1, from real use.

## 9. Retrieval quality

**Status.** Built: `rerank`, the fetch sizes, `max_hits_per_source` and collapse by `content_hash`,
all in `ragnart.yaml` (§9.2) except collapse, which has no knob. Not built: the other knobs, the
labelled set and `ragnart calibrate` (§9.3, NB-21).

### 9.1 Predictable, not rigidly deterministic

The corpus changes and polluting content appears; rankings must be able to change with it.
RAGNART is therefore **predictable** rather than fixed:

- **Stable for identical input.** Equal scores are ordered by key and chunk index, and the
  reranker receives its candidates in a fixed order, so the same query on the same data returns
  the same list.
- **Judged by tolerant criteria.** Quality checks ask whether expected sources appear in the
  top results and whether the first correct source stays near its rank, never whether lists
  are identical.
- **Bounded influence of one source.** A source contributes at most `max_hits_per_source`
  passages to a result; identical copies collapse within one registry's results; source types can be weighted or excluded.
  The shaping order is fixed: rerank, then collapse of identical copies by `content_hash`, then the
  `max_hits_per_source` cap, then the `top_k` cut. Collapse never merges the chunks of one file (they
  share its hash), and never merges empty-file or missing hashes.
- **Pollution is visible.** A corpus health report lists sources that appear in the results of
  many unrelated queries, items with abnormal chunk counts, and low-quality text.

These properties hold for search. They do not hold for inbox files, which the agent reads directly
and which are not ranked (§7.5).

### 9.2 Knobs

| Knob | Controls |
|---|---|
| `min_relevance` | Rerank score below which a hit is not a "good hit". The search API applies it to the raw rerank score and reports the count of good hits (§8.7). It decides the "no good hits" stop (§8.3), which is what leads the operator to widen the scope (§7.3) |
| `max_hits_per_source` | Per-source cap in one result list (default 3, `ragnart.yaml` `rag.search.max_hits_per_source`) |
| `type_weights` | Multipliers or exclusions by `file_type` / `source_type`, including `collateral` and the session types. A weight changes the order of hits only: it never decides whether a hit is good |
| `dense_fetch`, `sparse_fetch`, `fetch_cap` | Candidates brought to the reranker |
| `rerank` | Reranking on or off |

They are set at three levels, each overriding the previous: `ragnart.yaml` (global),
`project.toml` (per project), the request (echoed in the response). The exception is
`min_relevance`, which has one global value in `ragnart.yaml` until measurements show that ragnart
projects need different ones.

**The relevance signal is the rerank score.** In hybrid search the `score` field is an RRF
rank-fusion value and does not measure relevance.

### 9.3 Calibration

- A **labelled set** of two kinds of query: queries with the sources they should return, and
  questions whose answer is not in the material, which should end in "no good hits". It is a plain
  file, started from real use before any tooling exists, and grown by
  `/ragnart expect "<query>" <path>` and by agent-proposed entries the operator confirms.
- `ragnart calibrate` runs the set and finds `min_relevance`: the value that best separates the
  queries that should be answered from those that should stop. It also reports the hit rate in the
  top 5 and the rank of the first correct source. It does not sweep the other knobs.
- The operator applies settings explicitly; there is no automatic tuning.
- The same set is the gate for a new pipeline version (`p2`) and for a change to retrieval (§5.5):
  neither may lower the top-5 hit rate beyond an agreed tolerance.

### 9.4 Retrieval parameter tuning

The values of retrieval parameters as they are tuned, with the evidence for each.

| Parameter | Value | Date | Scope | Basis |
|---|---|---|---|---|
| `min_relevance` | 1.0 | 2026-11-21 | global | Probe queries, rerank on, `scope=all`, top 5; the top rerank score of each. Answerable: "what is the snapshot retention policy" 2.850; "how does the intake worker process requests" 3.075; "which port does the ingestion API listen on" 3.094; "how are Claude Code sessions ingested" 4.838; "what does the reconcile step do with orphans" 2.055; "AWS Machine Learning certification" 5.471; "attention mechanism transformer query key value" 2.338; "dropout regularization deep learning" 4.905. Not in the corpus: "what is the boiling point of tungsten" −4.787; "recipe for sourdough bread starter" 0.129; "who won the 1998 football world cup" −2.295; "how to configure a Cisco BGP route reflector" 0.239 |

Rule: `reranked = false ⇒ good_hits = 0` (for now).

**Observation, 2026-11-21 (not a value change).** At `min_relevance` 1.0, on a notebook of two indexed files, the
question "how to troubleshoot RAG retrieval returning no results" returned the right file with a verdict of 0 good
hits. The phrasing "RAG troubleshooting guide" returned the same file with 3 good hits. The threshold therefore
separates phrasings of one question unevenly. Evidence: `docs/v0--Implementation-log.md`, the v0.4a session 2 entry.
The labelled set that would settle a value is NB-21 (§9.3).

## 10. Failure and consistency

### 10.1 Authority

| Data | Role | Recovery |
|---|---|---|
| The content of each source; the files and session transcripts of the filesystem and session sources | The knowledge itself | The source's own protection; for a filesystem source, its storage's snapshots and offsite copy |
| A state database, one per ingestion host; today `rag_state.db` | Bookkeeping | Restore copy taken with the snapshot (§10.4), or a data-root snapshot plus reconciliation. A state database on another host is rebuilt from the registry's listing of its sources' items (§2.3) |
| Store (§4.8) | Sources and published ragnart project records | Restore copy taken with each snapshot (§10.4); the ragnart project records are published again by their sources |
| Qdrant | Derived index | Daily snapshot triple; full re-embedding as last resort, which needs every source to submit again |

Data-root backups are for emergencies; normal operation never relies on them.

### 10.2 Deletion rules

**Status.** All five rules are built. Rule 4 is built in its minimal form, the sync log line. The filesystem source's sync plans on its own state database and asks the registry: a purge is a `delete` request, and the row is removed once the registry has confirmed it (rule 5 holds through the request status). The 413 refusal of an oversized upload deletes the item's older points and marks the row `ignored`; a 422 deletes nothing and leaves the row pending with an error logged, for the endpoint runner as for the scheduled ingestion run.

Deletion is the dangerous operation. The sync applies these rules. They run on the ingestion side
(§2.3): each rule and each guard counts the rows of one ingestion host only. The registry deletes an item
only when its source asks.

1. Nothing is deleted because it was **not seen**, unless the scan that missed it is complete. A
   root is incomplete when it is not a directory, or when it yields zero files while the queue still
   holds rows under it, because an unmounted mount point looks the same. If any root is incomplete,
   the sync plans no moves, no tombstones and no ragnart project removals. It logs an error and exits
   with code 1, and the queueing done by the scan stands. Purges of rows whose grace period has ended
   still run (rule 2), because they do not depend on this run having seen every root. The check covers
   only the owners the sync scans: with `--user`, only that owner's rows. An OpenCode session row is
   kept while the OpenCode API cannot be read. An unreadable `.ragignore` stops the sync before this
   point (§1.2, deviation G).
2. A vanished item is **tombstoned**, not deleted. Its `missing_since` is set to the sync's time, and
   only the first time it is seen missing, so the grace period runs from that first sighting. Its
   points stay searchable. The first sync run more than 24 hours after `missing_since` purges it: its
   points are deleted (Qdrant, `wait=true`), and then its row. A tombstoned item found again before its
   purge has its `missing_since` cleared. A queue row that is not `completed` is removed at once when its
   source is gone, without a tombstone. Such a row may still have registry points: a failed item keeps its
   previous points until a final outcome (D88). Those points are removed by the orphan rule of reconciliation
   on the next run, when the key is listed by the registry and no longer in the local queue, subject to that
   rule's two guards. The grace period is 24 hours
   (`DEFAULT_GRACE_HOURS` in `ragnart/sync_plan_core.py`).
3. Tombstoning is limited to `rag.sync.max_delete_fraction` (0.10 in `ragnart.yaml`) of the **completed**
   rows. When more completed rows would be newly tombstoned than that fraction of all completed rows,
   no tombstone is set, the sync logs an error and exits with code 1. `--allow-mass-delete` lets the
   tombstoning proceed for that run. This limit gates only new tombstones. Moves and reappearances
   still apply, and purges of rows already tombstoned are not counted against it, because those rows
   were vetted when they were tombstoned.
4. Every purge is recorded in the sync log with one line: the key, the chunk count, the reason and
   the `missing_since` time, for example `purged <key> chunks=<n> reason=tombstone grace period expired
   missing_since=<time>`. The sync log also names each tombstoned path and each stale row removed, with
   its reason. No purge table exists: the sync log is the purge record.
5. Qdrant deletes wait for Qdrant to confirm them (`wait=true`), and a queue row is removed only after
   its points are gone. If a delete fails, the sync stops, the row survives, and the next sync retries.

**Ragnart projects.** A ragnart project whose marker is missing or unreadable is protected in the
same way: it is tombstoned for the same grace period, or it keeps its last good record (§4.5). Not
built (NB-1): today the sync removes it at once. The content of a ragnart project is not under these
rules: a commit removes what has left its `resources/` and `collateral/` at once, behind its own guard against an
unreadable folder (§7.3).

**A silent source.** The registry does not notice that a source has stopped submitting (§2.3). Its items
stay in the index and stay searchable for as long as it is silent. Nothing expires them: a tombstone
is set only by the source itself, from a complete enumeration.

**A source that no longer exists.** A lost or reinstalled machine cannot delete its own items.
Removing every item of one `source_id` is a break-glass operation by the operator, with a
maintenance tool on the registry, as the purge tools in `utils/` are today. There is no API request for it
and no automatic policy. Built (v0.3, session B1): `utils/rag_source_remove.py --source <id>` deletes the points, intake rows and spool files of one endpoint source. It is a dry run by default, takes the ingestion lock on `--apply`, keeps the source's store row and secret hash, and refuses a source that is the home of at least one project in the store unless `--allow-projects-source` is given.

### 10.3 Operating rules

**Status.** Built: the single-writer lock covering every writer of the index, idempotent ingestion,
plan-then-apply sync, and scheduled reconciliation. Built (v0.3, session B2): reconciliation is on the ingestion side, against the registry's listing of each source's items (`ragnart/sync_reconcile.py`), for the scheduled ingestion run's sources and the endpoint sources alike; there are two locks, the index lock for the intake worker and registry maintenance, and the ingestion-run lock for the scheduled ingestion run; the snapshot takes both. The purge tools `utils/rag_purge_corrupt.py` and `utils/rag_purge_rescan.py` are read-only reports. Notifications are not yet scheduled.

- **The registry is the only writer of the index.** No source writes to Qdrant: a source asks the registry
  (§2.3). Within the registry, and within each ingestion host, one writer runs at a time.
- **Two locks, two writers.** Every process that writes Qdrant points or the store holds the
  index lock (`<data root>/rag-ingest.lock`, `rag.ingest_lock`, required in `ragnart.yaml`) while it
  writes: the intake worker (`ragnart/intake_worker.py`), `utils/rag_source_remove.py --apply`,
  `utils/rag_reset.py` without `--dry-run`, and `scripts/sqlite-qdrant-snapshot.sh`. The scheduled ingestion run
  holds the ingestion-run lock (`<data root>/rag-nas-ingest.lock`, `rag.nas_ingest.lock`) while it
  writes `rag_state.db` and submits: `utils/rag_sync_nfs.py` without `--dry-run`, which takes no lock in a dry run.
  `scripts/ragnart-ingest-run.sh` holds the ingestion-run lock for its whole run (sync, WAL checkpoints, snapshot) and
  not the index lock, so the intake worker can drain while the scheduled ingestion run scans. The snapshot script takes both
  locks, the index lock first and then the ingestion-run lock, so the restore triple is taken while neither writer
  runs. A lock is fail-fast: a second writer exits with status 75 at once and prints the holder (pid,
  host, command line, start time), which is also written into the lock file. It never waits. The planned
  N verbs `add`, `commit`, `drop`, `rm` and `gc` will take the lock of the state database they write, on the
  ingestion side (§7.3, §10.6). A state database is opened by its own ingestion host only: `rag_state.db`
  is opened from its ingestion host only. `store.db` is also written by the ingestion API (the publish requests
  and the intake rows) without a lock, so the store copy of a restore triple is weaker than the other
  two (§10.4).
- **Idempotency.** Every operation (ingest a file, sync, backfill, `commit`, `gc`) can be
  re-run safely after a crash.
- **Failed sync.** A sync that refuses deletion or crashes does not stop the ingestion run. The
  WAL checkpoints and the snapshot step still run. The run then exits with the sync's exit
  code, so `ragnart-ingest.service` is marked failed.

- **Plan-then-submit.** The scheduled ingestion run is, in order: poll the outcome of the previous run's requests, scan,
  compute the sync plan, reconcile against the registry's listing, submit. The plan covers project upserts and
  removals, moves, tombstones, purges, reappearances, stale-row removals and attachment changes. The sync
  logs it, then submits it as API requests in a fixed order: projects, moves (`change_key`), purges
  (`delete`), attachment changes (`change_metadata`), uploads. A queue row is marked `processing` with the
  request id when the registry accepts the request, and `completed`, `failed` or `ignored` by the next run's poll
  of the request's status. A move, a purge or a project removal changes its local row only after the registry has
  accepted the request. `utils/rag_sync_nfs.py --dry-run` reads the live registry (listing, info, statuses), runs
  the scan on a private copy of the queue, prints the plan and the reconciliation counts, and exits 0; it
  sends no request, writes nothing and takes no lock.
- **Reconciliation** (`ragnart/sync_reconcile.py`). Every ingestion run reconciles each of its sources with the
  registry's listing of that source's items (`GET /v1/items`: key, content hash, chunk count, pipeline version,
  owner, `project_id`), the scheduled ingestion run's sources and the endpoint sources alike. It applies four rules. An **orphan**, a registry item
  with no local row, is deleted on the registry; this is skipped when the local state holds no completed row for
  that source, and when the orphans exceed `rag.sync.max_delete_fraction` of that source's own completed rows. A
  completed row that is present on the source and **missing** from the registry is sent again, except a row with a
  `chunk_count` of 0, which has no points to list. A row whose **pipeline version** on the registry is older than the
  registry's current one is sent again, at most `rag.nas_ingest.resubmit_batch_size` (200) per scheduled ingestion run. A row whose
  registry `owner` or `project_id` **differs** from the local value gets a `change_metadata` request. Reconciliation
  never touches Qdrant; a source whose listing cannot be read is skipped for that run, and in a dry run it only counts. A lost state database is rebuilt
  from the listing (§4.8). The run does not compare a source's point count with the sum of its completed rows'
  `chunk_count`.
- **Notifications** (failed run, guard tripped, snapshot failed, reconciliation problems) are
  part of the design; the channel and implementation are not defined (§13).

### 10.4 Snapshot policy

- One restore triple per day (the Qdrant snapshot, and the matching copies `rag_state-<ts>.db` and
  `store-<ts>.db`, §4.8), taken by the
  ingestion run when the newest triple is older than 20 hours (normally the 01:00 run);
  `RAG_FORCE_SNAPSHOT=1` forces one.
- Seven triples kept on the shared data root (`<data root>/qdrant-snapshots/documents/`).
- Qdrant writes the snapshot to its local `snapshots_path` and the script downloads it to the
  shared data root and deletes the local copy; stale local snapshots and partial downloads are removed
  before each run; the run aborts below 60 GB free on the shared data root.
- Restore procedures: `docs/RAG-strategy.md` §9.3 (full) and §9.4 (state database only).

### 10.5 OpenCode database

**Status.** Decided; built in v0.2.

`opencode.db` stays on its host's local disk. A nightly online copy (`sqlite3 .backup`) is
written to `<data root>/opencode-backups/<hostname>-<ip>/opencode-<YYYY-MM-DD>.db`,
with the last 7 copies kept, by a timer installed with RAGNART's units.

### 10.6 Concurrency in ragnart projects

**Status.** Built in v0.4a session 2: R1, R2, R3, R11, R13, R14 and R15, and R6 and R7 (the registry's per-item
order, built in v0.3). R5 is built in a reduced form: each commit takes `.ragnart/commit.lock`, and a commit that
meets another commit of its project exits 75 at once and names the holder. A commit does not take the
ingestion-run lock, and the scheduled run does not take the commit's lock, so the two never contend and no commit
retries. R4, R8 and R9 are built in NB-B7 (2026-12-08), and R12 in NB-1's first part (the marker guard). R10 is moot:
references are dropped (D83), so there are no reference files to append to. Not built: the priority lane of an
interactive submission (NB-11). Every rule here is part of the design of `add`,
`commit`, the inbox and `.ragnart/` (§4.5, §7.3, §7.5).

A ragnart project is written by several actors at once: the operator by hand, the commands of §7.3,
the session-start hook of every session started in its folder, the scheduled run and the registry. Each
race below names what would go wrong and the rule that prevents it.

| # | Race | What would go wrong | Rule |
|---|---|---|---|
| R1 | A file is still being copied when a commit's walk reaches it, as when a file manager drops it into `resources/` | A truncated file is indexed | `add` copies to a temporary name in the same folder and puts it in place with the non-replacing link of R3, so the file appears whole and replaces nothing. A file whose size or modification time changed between its discovery and its hashing is skipped, and the next commit takes it |
| R2 | A file changes between the plan of a commit and its submission | The stored hash does not match the indexed bytes | The stored hash is the hash of the bytes submitted, never the one seen at discovery |
| R3 | Two adds put files with one name into `resources/` | One silently replaces the other | The file is put in place by a link that refuses to replace, which is atomic on NFS. The same content is reported as already present; different content is refused, naming the conflict. An add never overwrites |
| R4 | An add joins the waiting commit just as that commit starts its walk | The add waits for a commit that does not cover its file | Each ragnart project has a commit generation number, `generation` in `index.json`, bumped by each commit under the lock right after it reads the index. An add records the number under the lock once its file is in place, and waits up to 60 seconds for a commit that bumped it past that number, then reports that commit's outcome for its files with no second commit; if none comes, it exits 75 naming the holder (§7.3). Built in NB-B7 |
| R5 | Two commits of one ragnart project start at once, from two sessions or a session and a shell | The same item is submitted twice | Each commit takes `.ragnart/commit.lock`; a commit that meets another commit of its project exits 75 at once and names the holder, with no retry (§7.3). An add that meets a running commit waits for it instead (R4). The registry treats an upsert whose content hash equals the stored one as a no-op |
| R6 | An item is deleted or dropped while its upsert is still in flight | The upsert lands after the delete and leaves points with no queue row | The registry applies the requests for one item in the order they were submitted: the later request wins. Reconciliation (§10.3) catches anything left |
| R7 | A newer version of a file is submitted while an older one is still in flight | The older version wins | Per-item order at the registry, as in R6: the latest submission wins |
| R8 | A keep runs while `gc` expires the same inbox item | The kept file is deleted | A keep puts the file in place with the non-replacing link of R3 and then removes it from `inbox/`. `gc` deletes an expired item under the same commit lock, and a keep whose item is already gone fails cleanly and adds nothing. Both hold the lock of the ragnart project (built in NB-B7) |
| R9 | A restore from `.ragnart/dropped/` runs while `gc` purges the same item | The restored file is deleted | As in R8 |
| R10 | Two sessions start in one project folder at once, and both hooks add their session | A lost update: an append is not atomic across NFS clients | One file per entry, each created atomically: an entry in `.ragnart/provenance/`. No shared file is rewritten |
| R11 | The hook or a command writes while the operator edits `project.toml` | The operator's edits or comments are lost | RAGNART never writes `project.toml` after `init`: the operator owns it, and RAGNART owns the rest of `.ragnart/` |
| R12 | `project.toml` is read while it is being saved | A torn read looks malformed | The marker guard keeps the last good record (§4.5) |
| R13 | The project folder is moved or renamed during a commit | Every file looks deleted | At its end, a commit checks that the project folder still carries the same `id`. If not, it runs no deletion phase, as for deviation G (§1.2); the next sync finds the move (§4.5) |
| R14 | A commit is started from a host that is not the ingestion host of the ragnart project's source, as from a laptop that mounts the shared data root | Two ingestion sides write one ragnart project | Refused: a ragnart project has one index registry (§4.5). How a project action from another host reaches the home is open (§13.3) |
| R15 | The scheduled ingestion run's reconciliation (§10.3) treats a managed file as an orphan, because the crawl does not walk project folders (D39) | A `ragnart://` item is deleted outside a commit | Reconciliation and the attachment sweep never plan, tombstone, delete or re-attach a `ragnart://` key; only `commit` does (§7.3) |

## 11. Capacity and placement

Qdrant keeps vectors in RAM, so the registry host needs memory for the index beside the embedding and rerank
models. A corpus that passes the admission rules of §5.2 has an order of magnitude fewer points than one without
them, which keeps the index's memory small. Qdrant runs on the registry host, with its storage on local disk. Each
instance repository records its hosts' memory and other duties.

## 12. Interfaces

| Interface | Role |
|---|---|
| HTTP API of each registry (port 8100) | `GET /v1/search`: hybrid search and reranking (§5.5); answers 503 when Qdrant is unreachable or fails. `GET /health`: `ok` when Qdrant's `/healthz` answers within 2 seconds, otherwise `degraded`. `GET /v1/projects` (built) returns the `global` row and every ragnart project, each with `id`, `path`, `name`, `owner`, `source_id`, `tags` and `item_count`: `global` counts its completed items in `rag_state.db`; any other project counts the distinct `source_path` values in Qdrant whose `project_id` is that project, with points, up to 100 000 per project (a notebook's managed items are not in `rag_state.db`); `item_count` is `null` when Qdrant cannot answer, and the endpoint still answers 200; the listing has no `parent` or `mode`, as the design has no use for them (§4.5). With `user`, it lists the `global` row and the projects whose owner is that user or the shared owner, the same owner rule as search. Planned: item listing for metadata queries and for the project catalogue (§7.4), grant management |
| Ingestion API (the registry) | Built (v0.3, sessions B1 and B2) for every source, the three sources of the scheduled ingestion run included. The write path from a source to the registry (§2.3). Requests: upsert an item, as bytes with a file type or as text (§4.7); delete an item; change an item's key, change an item's metadata such as `owner`, and change an item's source when a ragnart project moves to another source (NB-13), all three as payload rewrites that carry no content and re-embed nothing (§2.3); list the source's own items with key, content hash, chunk count and pipeline version; read the status of a submitted item; publish the source's ragnart project records (§4.5); read the current pipeline version, the accepted file types and the admission limits (§5.2). As built (v0.3, session B1): the write requests (upsert, delete, change key, change metadata) answer 202 with a request id and never touch Qdrant, and each one logs one INFO line naming the route, the source, the caller's User-Agent (`ragnart-endpoint` or `ragnart-nas-ingest`, with the package version and the source id) and the request id; `GET /v1/status/{request_id}`, `GET /v1/items` and `GET /v1/info` are built. Built (v0.3, session B2): the text route takes the `opencode` connector besides `claude_code`; an upsert carries `tag` and `project_id` (a project that exists in the store), and, for a source without a fixed owner, `owner`; a change-metadata request may change `owner` or `project_id`; `POST /v1/projects` publishes a project record and `POST /v1/projects/remove` removes one, and accepts project records from the sources whose project support is built (a filesystem source that holds projects). Built (v0.4a session 2): a `ragnart://<project id>/<path>` key is accepted only from a filesystem source with project support, with a `project_id` equal to the key's id, which must be registered and never `global`; an upsert of such a key may carry a `label` (`Resource-<n>` or `Collateral-<n>`), which search returns on its hits; the registry derives `source_type` `collateral` for a key under `collateral/`; `GET /v1/items?project_id=` lists the items of a project; a publish whose name holds `/` or `:` answers 422, and one whose name another id holds answers 409. It answers 409 first for a project id homed on another source (D21), and then for any source whose project support is not built (not yet assigned to N or F). The registry stores the content hash of what it received: the md5 of the bytes for a file, the md5 of the rendered text for a Claude Code session, none for an OpenCode session; a Claude Code point of the scheduled ingestion run written before B2 keeps the md5 of the `.jsonl` file until the session is submitted again. The change of source is not built (NB-13). Every request carries the Bearer secret of its source, and the source comes from that secret, never from the body. **Write-time gates**, each a sanity check and not a policy: the source is registered and presents its secret; a request touches only items of that source; a published project id is not homed on another source. One secret per source, and nothing richer until tenancy (§13.3). A filesystem source's key is checked to be an absolute path and is not confined to the source's root, by design (§14 D18, D19): the registry keeps no root for an endpoint source, and isolation between sources is by `source_id`, which comes from the authenticated secret. |
| `ragnart` CLI | Built: the read-only commands (§1.2) `check-ignore`, `ls-files` and `status`, the last two with a project view inside a notebook; and, in v0.4a session 2, `init`, `add` (with `--no-commit`, and `--page-url` and `--fetched-at` for a saved page), `commit` and `where`; in NB-B4, `init --from`, `rm`, `fsck` and `mv` within a source; in NB-B7, `capture`, `drop`, `note`, `gc`, the `add` outcomes with `--primary`, and `ls-files --others` in a notebook; in lf-batch-1 (`9537309`), `init --folder`, the `mv` of a draft within `drafts/`, and `types` (D96). Planned: `diff` (NB-12), `mv` across sources (NB-13), `expect` (NB-12), `calibrate` (NB-21), `grant`, `revoke`, `transfer` (CF-5). In project work the CLI is plumbing, called by the agent (§7.3). Until then, the operations tools are the separate `utils/rag_*.py` scripts. |
| `/ragnart` skill and commands (Claude Code, OpenCode) | Built for Claude Code (v0.4a session 2), from `skills/ragnart/` in the repository: `/ragnart ask`, `/ragnart status` and the page add. The `/rag` command is unchanged. Planned (NB-18): the rest of the action vocabulary, the scope and grounding commands, creation and opening from a session, and OpenCode (§7.3, §8) |
| Session-start hook, capture hook and status line (Claude Code, OpenCode) | Planned (NB-19). Project detection (§4.5), and the project's state in every session (§7.4). The capture hook on the harness's fetch tool (§7.3) |
| Kotaemon | Browser UI: project picker as scope, uploads as operator adds into a project's `resources/`, answers by its own model through the SoHoAI gateway |

API versioning is decided by path prefix (D57). The division of work between CLI, skill and API, and
Kotaemon's fit are open (§13). A client reaches each registry at the address on its registration card (§2.4.3),
and a search fans out to the registries with per-registry verdicts (D56). No address is fixed in a skill.

## 13. Open issues

### 13.1 Corpus pollution

Binary and oversized content is kept out by the admission rules of §5.2. A PDF or DOCX that docling
cannot parse is never read as text. Binary text-like files are rejected by the NUL-byte and
replacement-character checks, and items over the size, quality or chunk limits are ignored with a
reason. Mirrored trees are settled: `AWS--<user>` and `Gitlab--<user>` are both indexed (decision D6 in
§14).

### 13.2 Open items in sync and tooling

None open. The purge record is the sync log line of §10.2, rule 4.

### 13.3 Undefined parts of the design

- **Project actions from a host other than the ragnart project's ingestion host.** An add, a keep or
  a commit writes in the project folder and changes the state database of the ragnart project's
  ingestion host (§7.3), and a commit from another host is refused (§10.6, R14). The ingestion API
  (§12) carries items from a source to the registry; it does not carry a project action from another host
  to a source. How a session on a laptop adds to a ragnart project on a registry source, other than by
  placing the file in that source, is not defined.
- **Sources and tenancy.** Whether access is scoped by source, and how a source's secret relates to
  a person's identity, belong to the tenancy design.
- **Embedding model change.** The rule is settled (§4.1): collection-wide, by the registry, from the
  stored text, never mixed. The mechanism is not: a second vector or a second collection, and how
  search switches from one to the other.
- **`ignored` items and a pipeline version change.** A source re-submits the items whose chunks
  carry an older version. An item that the old pipeline rejected has no chunks, so whether and how
  it is submitted again under a new version is not defined.
- **A fix inside a pipeline version.** A fix stays in the current version (D8), so no version change
  makes a source on another host re-submit the items the fix affects. On the registry host a purge tool
  requeues them; the equivalent for a source on another host is not defined.
- **Grants of a removed ragnart project.** Whether they are kept or deleted is decided with tenancy.
- **A context boundary for `strict`.** Staying within the evidence is an instruction to the model
  (§8.1). If it proves leaky, `/ragnart ask` can be answered by a sub-call that receives only the
  retrieved passages and has no tools. Not scheduled.
- **Connectors for systems that are not POSIX filesystems.** The contract is defined (§4.7). No such
  connector is scheduled.
- **New file types and OCR.** Decided. The OCR engine is RapidOCR, pinned, and runs the same on Linux and macOS. A new file type or a parsing change is a new pipeline version that declares its changed file types; re-submission is per item (D30). See D86 and D87 (§14).
- **Session-start hook in OpenCode.** The Claude Code hook is defined (§7.4); its OpenCode
  equivalent is not verified.
- **Relocating a session into the project folder it created** (§7.3). Settled for Claude Code as the fallback
  to `/cd` (D77): the skill spawns a fork of the creating session in the project folder, and the operator switches to it
  with `/exit`, then `cd <folder> && claude --resume <id>`, an instruction the skill words for its
  client. Still open:
  - **The desktop apps.** Whether `/cd` works in the Claude desktop app is not verified (Open-issues, 2026-12-08). In the Claude desktop app and the OpenCode desktop app, for the fork route: how the operator
    opens the fork (presumably by opening the project folder and selecting the session, if the app
    lists sessions by the same filing folders), and whether the agent's shell can run the `claude`
    command that makes the fork. Where Claude desktop files its sessions is itself unverified
    (`docs/Implementation-plan.md` §8, item 9).
  - **OpenCode.** A session's directory is a property of the session (`location.directory`), and
    octmux switches sessions in-app, so relocation may need no switch at all. Not verified, nor
    whether an OpenCode fork keeps each turn's message id.
  - **Built (D77, NB-B6, 2026-12-08).** `/cd <dir>` is the primary move-in route for a client that has it: Claude Code 2.1.337 moves the running session, keeps its transcript and context, moves the transcript to the notebook's project folder, and applies the notebook's own `.claude/settings.local.json` at once. The SessionStart hook does not fire on `/cd`, and CwdChanged fires on a shell `cd` only (probe 2026-12-07), so the skill runs its own notebook-entry step afterward. The fork-and-resume sequence above stays the fallback for a client without `/cd`.
- **Video transcripts.** Capture has no transcript fetcher.
- **Interfaces**: CLI / skill / API division, Kotaemon fit, including Kotaemon as
  the view of a project's resources and inbox. API versioning is decided by path prefix (D57).
- **Sharing and ownership transfer**: mechanism in §6.4, not built.
- **Authentication**: authentication begins in v0.4b with `shared-secret` (§2.4.3, D54); OAuth with group claims (`oidc`) is added when a second principal exists.
- **Notifications**: channel and events.
- **Qdrant placement**: after the corpus cleanup (§11).

### 13.4 Archive limits

- The Archive keeps the current version of each item only; no document history.
- Symbolic links: a file reached through several paths is one item, by the filesystem connector's
  duplicate rule (§1.2, deviation C; §4.7). A symbolic link is ingested as the filesystem connector ingests the file it
  reaches (§4.5).
- A cached resource is a snapshot copy: it follows a later edit of its original only at `commit --refresh`, when a connector claims the origin (D100). A non-cached resource keeps a pointer and no copy (§7.3).
- An active Claude Code session is re-embedded in full on every change while it grows.
- Secrets in sessions and files are embedded and returned; there is no secret filter.
- The static policy runs every 6 hours; a ragnart project is indexed at once by `add` and `commit` (§7.3).
- Inputs longer than 2048 bge-m3 tokens are rejected by Ollama, not truncated (§5.6).

### 13.5 Smaller items

- SoHoAI's `/v1/rag/search` redirect stub is removed on or after 2026-11-16, after checking the
  gateway log for remaining callers.
- The Claude Code `rag` command still describes itself as "Search local SoHoAI RAG".
- The name RAGNART spells Archive, Runtime, Transient: the three lifecycle tiers of §7.1.

## 14. Decision register

| ID | Decision | Rationale | Consequence |
|---|---|---|---|
| D1 | Item identity = the pair (source, natural key); the key's format is its connector's (D18); content hash (MD5) as attribute; no surrogate id | A natural key already exists and is unique within its source; hash collides and changes on edit; surrogate adds nothing inside RAGNART | Moves rewrite the key everywhere in one step; sessions keyed by id survive file moves |
| D1b | Schema version (data model) and pipeline version (`p1`, per item), documented explicitly | Separate "shape of the data" from "how content was processed" | Explicit migrations; after a change of parsing or chunking, only the items still on the old version are submitted again (D30) |
| D1c | Payload carries filterable metadata; identical copies collapse within one registry's results (across registries the client keeps each registry's hits, D56); metadata and time filters; metadata-only queries from the state DB | Operator needs "PDF modified last month", "OpenCode sessions last week"; duplicates are noise | Indexes on type, time, hash; listing endpoint |
| D2 | Every item belongs to exactly one project, its access home: a ragnart project for a file in its `resources/` or `collateral/`, otherwise the reserved `global` project (§4.6, §6.1). Grants on one ragnart project at a time, to persons and groups, with no inheritance; grants in that registry's store; roles `read`, `admin`; owner = metadata | One access concept instead of three; filesystem permissions unusable; the shared data root cannot hold access rules. Nesting has no meaning (D32), so there is nothing to inherit from | `project_id` on every chunk; auth added later without backfill. Sessions are `global` items; none enters a ragnart project's scope by a reference (D34, D83). `inherit_access` is reserved and ignored |
| D2b | A ragnart project is addressed by its `name`, unique within one registry's store without regard to case, and the same name may exist on two registries, told apart by registry (`@registry`, `registry/label`); its identity is its immutable `id` in `project.toml`; the path of its folder is metadata, which changes when the folder moves. Free tags, DB-only (§4.5) | People refer to a project by name; a path is transient, so addressing by path alone is fragile. Moves must not touch Qdrant; tags change often | `init` refuses a name taken in its index registry's store. A scope accepts `name:<name>`; a path term still selects by location. Tag edits are row updates. A move changes the path, never the `id`; the name only by `ragnart mv --name` (D37, LF-7) |
| D3 | Tiers by lifecycle: Transient (ephemeral cache, not indexed), Archive, Runtime; one index and one pipeline per registry, two policies: curated in a ragnart project's managed folders, static everywhere else (D32) | Captured material is noise until kept; sessions already archive the work | No transient collection; a keep places a file and commits it (D36) |
| D3b | Project context = an on-demand listing of resources, collateral and inbox, with no index file; context implicit by location, explicit by name | No re-seeding. A file would duplicate the state database and the inbox folder, and could disagree with them | The session-start hook injects the listing |
| D4 | Scope × grounding: two different settings, scope for where evidence may come from (`project`, a selection, `all`, `web`, `none`; `web` combines with the others) and grounding for whether an answer may go beyond it (`strict`, `open`). They are not fully orthogonal: the web is a scope because it supplies evidence, and scope `none` with `strict` is nonsensical for asking. Defaults `project+strict` / `all+strict`; changes only by the operator, always shown; natural-language scope translated aloud (§8.1) | Librarian answers; no silent widening. Placing the web under grounding bundled two widenings, more evidence and no evidence, and made "only sources, with the web as a source" inexpressible | Status line; `/ragnart` commands; required `scope` in the API. `web` is resolved by the client and never sent to the API; every page read under it is captured |
| D4d | Default scope and grounding are tunable at three levels. `strict` governs every informational answer. `open` adds the model's own knowledge, uncited; the web is reached through scope, not grounding (D4) | Different ragnart projects need different defaults; an answer given without a search must not escape `strict` | `scope` and `grounding` in `project.toml`; three kinds of statement under `open` (§8.1) |
| D4b | Retrieval-only | Librarian answers; clients already have models | No model gateway; client enforces strict grounding |
| D4c | Predictable, not rigid; knobs at three levels; calibration with a labelled set; no auto-tuning | Corpus pollution is a permanent hazard; tuning needs primitives | `max_hits_per_source`, `type_weights`, `min_relevance`, `ragnart calibrate` |
| D5 | The source is the authority; reconciliation repairs and fails loudly; deletion rules; single writer per registry | Mirror SoHoAI's robustness; NAS backups cover disasters | Guards in the sync; scheduled reconciliation |
| D5b | `opencode.db` local, nightly copy to the shared data root per host | SQLite in WAL mode is unsafe on NFS | Backup timer installed with RAGNART |
| D5c | Daily snapshot pair, 7 kept; local transient `snapshots_path` | Balance restore points against NAS space; avoid double NAS writes | NAS snapshot area about 150 GB |
| D6 | Mirrored trees (`AWS--<user>`, `Gitlab--<user>`) are both indexed. The duplicated `_AWS` subtree is absent from the filesystem source | The remaining contents of the two trees differ | No deduplication rule in the scanner. A file reached through several links is queued once (§1.2, deviation C) |
| D7 | RAGNART mirrors git in ingestion, exclusion and lifecycle. It uses git's command names where the mapping is exact, and its own terms elsewhere (§1.2). Deviations A to I are recorded in §1.2 with their reasons | Git already answers the questions this system asks: what is on disk, what is excluded and why, what would change, what is indexed. Its names are widely known, so one vocabulary serves the CLI and the docs | CLI verbs follow §12. `.ragignore` follows gitignore syntax and precedence. Each deviation carries its reason |
| D8 | A pipeline version changes only on a major event: a change of parsing, admission or chunking that is incompatible with stored items or changes results significantly, or a different embedding model. Bug fixes and improvements stay in the current version (§4.1) | A version is a signal to the operator and to the calibration gate (§9.3). A new version per fix would make the signal meaningless and send every fix through the gate | A version names a compatibility epoch, not an exact recipe. Items affected by a fix are re-checked or re-ingested, with the version unchanged. A new version is applied as D30 defines |
| D9 | Project work follows the dynamics of git. A ragnart project is a folder created by `ragnart init <name>` (D32); a global `/ragnart` skill, a session-start hook and the status line make the harness aware of it; the `ragnart` CLI is plumbing behind plain-language requests. Capture is ambient, done by a hook on the harness's fetch tool, and goes to an unindexed inbox that expires after 30 days; the skill routes every web fetch through that tool; a file enters the index by being placed in a managed folder and committed, by an add, a keep or by hand (D36); distill produces collateral, indexed as derived material (§7.3 to §7.5) | Gathering happens inside a conversation, so a command per item would interrupt it. Transient material must not cause writes or deletes in the shared index | Deviation H (§1.2). No workflow states beyond scope and grounding. `capture`, `drop` and `note` in the CLI; no `distill` or `inbox` command; no `MEMORY.md` |
| D10 | `ragnart init <name>` never changes what is indexed, by construction: it creates a new, empty project folder, so nothing that existed is adopted (D32). Every new ragnart project starts with `strict` and capture on. `init` refuses a folder `<name>` that already exists (§4.5) | A ragnart project created in the current directory gave the directory a meaning it does not have, and raised the question of what to do with its content | `init` prints the settings it writes, registers the project folder (D37) and publishes the project record to its index registry at once; it commits nothing. The operator changes `grounding` or `capture` by editing `project.toml` |
| D11 | One session uuid = one item, within one source, and one turn is indexed once: a forked session's copied turns, recognised by their message ids, stay with the session that owns them (the session a copy names, else the fork's root, else the earliest first turn; §4.2). When several transcript copies carry the same uuid, the newest copy by modification time wins (an exact tie goes to the greatest path) | Copies come from moved sessions and worktrees and are the same conversation; indexing each copy would duplicate the item | The scanner keeps one copy per key; the backfill resolves collisions. A fork's item holds the turns it owns, normally only those added after the fork (§4.2) |
| D12 | `scope` on every search is a list of terms, a path term naming its source (D24): `all`; `name:<name>` (exactly one ragnart project, by name); `<path>` (exactly one ragnart project); `<path>/` (that project and those below it); `tag:<key>=<value>`. Repeated terms are unioned. The parameter is required and has no default. A term that names no ragnart project is HTTP 422 | One grammar for paths and tags, so no search silently covers nothing. The scope is stated on every request, as D4 requires | `ragnart/scope.py` is the only builder of a scope filter, in each registry and against that registry's store. `all` sends no project filter. A selection includes no `global` item (D34, D83). The response echoes the projects searched (§8.8) |
| D13 | A move is a one-to-one match, within one sync, of a vanished completed file and a new file with the same non-empty content hash, excluding the empty-file hash. Any other case is a deletion plus a new item | An ambiguous match could rewrite the key of an unrelated item, and the empty-file hash matches every empty file (§4.2) | The key is rewritten in SQLite and in the `source_path` payload, with no re-embedding. Sessions never move. Moves are not counted by the mass-delete guard (§10.2) |
| D14 | A vanished item is tombstoned (`missing_since`). Its points stay searchable for 24 hours, then the first sync after that purges its points and row. Reappearance clears the tombstone. The mass-delete guard gates new tombstones, not purges | A vanished file may be a mount failure or a move not yet visible, and a grace period lets a mistake be undone without re-embedding. Purges were vetted when their rows were tombstoned | Each purge is one line in the sync log (§10.2, rule 4). A tombstoned row is not tombstoned again on later syncs |
| D15 | A file belongs to the ragnart project whose `resources/` or `collateral/` holds it, else to `global`. A session is a `global` item of its owner, keyed by its id; no ragnart project includes it by a reference (D34, D83). The session-start hook finds the project of a session started in a project folder, once, when it starts (D77). `launch_dir` is metadata only (§4.5) | A file's place in a managed folder is a present fact. A session's membership is provenance, recorded at a known moment, not a rule re-evaluated against a tree that moves | Moving a ragnart project changes its `projects` row and no session. A launch path spelled differently has no effect, because no rule reads `launch_dir`. Built to the earlier rule, the re-evaluation of every item on every sync, until v0.4 |
| D16 | The scheduled sync scans every configured root in one run, including the shared root. `--user` remains available for manual runs | The per-owner loop in the scheduled run left the shared root out of the index | `utils/rag_sync_nfs.py` is called once per scheduled run. With `--user`, the scan and the deletion checks cover that owner only (§10.2) |
| D17 | Reconciliation runs in every scheduled ingestion run, on the ingestion side, against the listing of each source's items on that source's registry. It deletes orphans (under an empty-state guard and a per-source mass-delete guard), sends again the rows that are missing on the registry or older than its pipeline version, and corrects drift in `owner` and `project_id`. It never touches the index itself, and a source whose listing cannot be read is skipped for that run | The index can drift from the queue (§10.3). Unattended repair keeps it consistent, and the registry stays the only writer of the index | One listing per source per run: about 9 s for the NAS source's 8,703 items. The guard counts items |
| D18 | A connector is a type and a source is a configured instance of one. Each connector defines its own key, locator and display formats. A key is unique within its source only, and a locator is opaque outside its connector (§4.2, §4.7) | Claude Code and OpenCode sessions already had keys and locators unlike a file path. Naming the pattern removes the assumption of one filesystem namespace | `source_id` on every item and chunk. No format claims universality. A new kind of system is a new connector, not a change to the model |
| D19 | Ingestion is multi-point. Each ingestion side owns its bookkeeping and the lifecycle of its items. Each registry parses, chunks, embeds, stores and searches for its own sources; it is the only writer of its own index, is agnostic to a source's lifecycle, and keeps nothing of an item beyond its chunks (§2.3) | Consistency, deletion and reconciliation are specific to a source, and are decided where the source can be seen. An endpoint is reachable only some of the time, so the registry must not depend on it | Five requests per item: upsert, delete, change of key, change of metadata and change of source. The last three rewrite payload fields and re-embed nothing (D37). A silent source's items stay. After a change of parsing, admission or chunking a source re-submits when it is next reachable (§4.1) |
| D20 | Three databases: the Qdrant payload and the store in each registry, and a state database on each ingestion host (§4.8) | The registry needs what retrieval filters on or displays and what gates a write; the ingestion side needs what decides a submission. One database held both only because one host played both roles | The ragnart project tables and the sources live in the store. Each database is inspected and repaired on its own |
| D21 | A ragnart project has one index registry and one path. Built (v0.4a): on a source of that registry that RAGNART can write to. Built (CF-1, D59): the folder may lie on any path the client can write to, with no source requirement. Sharing is a grant, never a replica: a shared ragnart project lives on a registry source (built, v0.4a), and sharing stays a grant on that registry. A project id published by a second source of the same registry is refused and reported, unless it arrives by `ragnart mv` (D37) (§4.5) | A ragnart project living independently on several machines is distributed data management: consistency, races and divergent copies. RAGNART writes into the project folder, so a source that can only be read cannot hold one | Sharing stays inside the access model. A cloned or synchronised marker never forks a ragnart project; its files are `global` items. Within one source the registered path keeps a duplicated id (D29) |
| D22 | The registry's checks on a write are gates, not policy: the source is known and presents its secret, the request stays within that source, and a project id is not homed elsewhere. One secret per source. Removing the items of a source that no longer exists is a break-glass operator tool on that source's registry (§10.2, §12) | A submission is a write across hosts, so the source must prove which one it is. Anything richer is tenancy, which is open | No lifecycle logic in the registry. No API request and no automatic expiry for a dead source |
| D23 | A source submits bytes for a general document format, which the registry parses, and text for a format native to its connector, which the connector renders (§4.7, §5.1) | The line follows who owns the format. The registry's parsers are chosen by file type, so a document is treated identically whichever source submitted it; a native format has no second producer to stay consistent with | A connector's rendering version is kept on the ingestion side, separate from the pipeline version (§4.1). A system whose documents have no bytes exports them to a general format |
| D24 | A path term in a scope names its source: `<source>:<path>`. The API has no default source. The client completes a bare path with its default source, which is explicit, visible and changeable (§8.2, §8.8) | A path means nothing outside its source. A server-side default would hide which source was searched, against D4 | `tag` and `name` are reserved. `/ragnart status` shows the default source, and `/ragnart source` changes it |
| D25 | A hit names its origin by `source_id`, key and display label, and makes no promise that the caller can open the item (§8.7) | A key and a locator are meaningful to their own source only, and the caller may be on another host | The passage is returned in the hit. Opening an item is an operation of its connector, not of the client |
| D26 | A filesystem source is one source, and its crawl roots are traversal starting points inside it. `global` stays one value per registry, not one per source (§4.6, §4.7) | Existing keys are full paths, so one source for the NAS needs no re-keying. Crawl roots are not an identity (§4.6) | Existing items gain `source_id` by backfill, with no re-keying and no re-embedding. A registry source derives owners from its own mapping; an endpoint source has one owner |
| D27 | A ragnart project is a notebook, named and identified by its `project.toml`: its material is what it manages, the content of `resources/` and `collateral/`, with `inbox/` as working material: its three managed folders. Every other file of its folder is external and not indexed (D39). There is no `mode` (§4.5, §7.2, §7.4) | The intent is a self-hosted NotebookLM: several notebooks per topic, each independent of where its folder is. A ragnart project that claimed its folder's other files would change what is indexed there, and would need a mode to say how | Deviation I (§1.2). The project folder is where the session-start hook finds the project; its path is metadata. "Crawl" names the static policy's walk. At scope `project`, a repository's own files are not found |
| D28 | A file is copied into the ragnart project's `resources/` only when its real path is one the notebook's index registry may hold under its admission policy, whether or not the original is an item elsewhere on that registry: files are the exception (D34). A file of another registry is refused (D59, D83). Captured pages stay copies, as they belong to no registry. A symbolic link is a filesystem construct, ingested as the file it reaches (§4.5, §7.3) (amended by D100: a copy is a snapshot until `commit --refresh`, which re-fetches a cached resource whose origin is claimed; a non-cached resource keeps a pointer and no copy) | "Link" meant three things: a reference to a ragnart project, a reference to an item, and an instruction to ingest a file. A copy is robust and simple: it does not change or vanish with the original, it needs no filter of its own in search, and it raises no access question. The redundancy is accepted | No use for `source_links`. Identical copies collapse within one registry's results. A resource is a snapshot, with its origin in `.ragnart/provenance/` (D33) |
| D29 | A ragnart project's marker is guarded as an item is. A registered ragnart project whose marker is malformed or unreadable keeps its last good record. One whose marker is missing is tombstoned for 24 hours before it is removed. Within one source the registered path keeps a duplicated id (§4.5) | A typing error in `project.toml`, or a marker not seen in one scan, must not remove a ragnart project and what is recorded for it. The reasoning is that of deviation G | `missing_since` for ragnart projects; a folder moved by hand is re-registered by its first commit (D81). Not built (NB-1): today removal is immediate, and walk order decides between duplicates |
| D30 | A pipeline is what the registry does to a submitted item: parsing, admission, chunking and embedding. Retrieval is not part of it. There is one current pipeline per registry, for every one of its sources. The version is recorded per item, and the registry stamps it on every chunk. A change of parsing, admission or chunking is applied per item as sources re-submit, and old and new coexist. A change of embedding model is applied to the whole collection by the registry, from the stored text, and is never mixed (§4.1, §5) | One version number covered three things that behave differently when they change. The vectors of two embedding models cannot be searched with one query vector. A change to retrieval touches no stored data. The registry does the processing, so the registry is the one that knows which version made a chunk | `pipeline_version` in the payload and in the listing (v0.3). Connector rendering is listed in §4.7, not §5.1. A change to retrieval is gated by the labelled set and has no version on items. The mechanism of an embedding change is open (§13.3) |
| D31 | The librarian's guarantee is split by who can keep it. The search API guarantees the evidence and its verdict on it: a hit id, the rerank score, the count of good hits and the reranker's status. The client copies the status line and the "no good hits" stop from that response, and the model never judges relevance itself: the `/ragnart` skill calls the API with a fixed request template whose scope comes from the session's settings (§8.8). Staying within the evidence in free conversation is an instruction to the model, and best-effort. Actions, including fetching a page the operator asked for, are allowed under `strict` (§8.1, §8.7, §9.2) | `strict` was stated as a guarantee while no component could detect a breach. The threshold applies to the rerank score, which a hit did not carry, so no client could apply it | Any mechanism with those two properties is enough: a template-driven call from the skill, as `/rag` makes today, or a `ragnart search` verb if the template proves unreliable. `min_relevance` is applied by the API to the raw rerank score, with one global value; `type_weights` change order only. The labelled set includes questions that should not be answered. `ragnart calibrate` finds `min_relevance` and sweeps nothing else |
| D32 | `ragnart init <name>` creates the folder `<name>` in the directory given by `--dir` (the folder is `<dir>/<name>`), or exactly the folder given by `--folder <path>` (its parent must exist and the path must not; the two are exclusive), with `.ragnart/` and the managed folders inside it; the current directory has no meaning. A ragnart project's material is only what it manages. Nesting has no meaning: a ragnart project has no parent, a nested one is external content of the outer one, and scope `project` does not include it. A marker that `init` did not make is registered only in a folder with no indexed `global` item (D41) (§4.5) | What a ragnart project is comes first, and git is the model for how it is built. Creating `.ragnart/` in the current directory tied the project to a directory by chance, and raised the question of what to do with the directory's content | `init` is `git init <dir>` with a required name. `init --from` starts a ragnart project from another with a new `id`. A hand-made marker never changes what is indexed. `parent` is dropped |
| D33 | `.ragnart/` holds state and metadata only: what would be lost if the project folder were copied and every database were empty. `project.toml` is the operator's; RAGNART writes `provenance/` and `dropped/`, one file per entry. RAGNART also writes `index.json`, which holds, per file in `resources/` and `collateral/`, its label, the content hash of the bytes submitted, and its last outcome (the commit's state and the notebook reference index, §4.5). The folder remains the authority on what exists. Parsing results, queue state and a session's state are never kept there (§4.5) | `.git/` is heavy because it holds the objects; here the managed folders hold the material, so `.ragnart/` needs far less. A second copy of the bookkeeping would disagree with the state database | The managed folders sit beside `.ragnart/`. The provenance of a captured PDF is recorded. Concurrent writers never rewrite a shared file (§10.6) |
| D34 | Dropped (D83): a ragnart project does not include another ragnart project or a session by a reference to its id. Within one registry, files are the exception: they are snapshotted into `resources/` and ingested from the copy, as are captured pages. Across registries a file is refused (D83). Live or frozen is decided per kind of material (amended by D100: a cached resource is re-fetched by `commit --refresh`, and a non-cached one is a pointer with no copy) | A session has a stable id and its live record is wanted; a file can be rewritten or vanish, and the notebook must not change with it. A reference is material of the ragnart project like a copy, so it lives and is managed where the material is | Sessions stay `global` items; ingestion is unchanged. One verb, `add`, copies files, folders and pages; a session or a ragnart project is not added (D83). Nothing is written to Qdrant for membership |
| D35 | Exclusion rules do not apply in a ragnart project's folder: the global crawl does not enter it (D39), and a commit applies the admission rules and no exclusion rule of the global crawl. Commit honours the `.ragignore` files inside the notebook's content folders (`resources/`, `collateral/`), which `ragnart rm` writes, and the built-in transient-file patterns (D95) in every notebook folder; the global `.ragignore` file and any `.ragignore` outside the notebook never apply. A refusal is reported (§1.2, deviation D) | Placing a file in a managed folder is already the deliberate act of curation; an exclusion rule written for the archive would drop it silently | A ragnart project under an excluded directory is still found, because its folder is registered (D37) |
| D36 | Membership is by location in `resources/` and `collateral/`, and a commit indexes it. `ragnart add` copies, records the provenance, commits and waits; `ragnart add --no-commit` only copies; `ragnart commit` reconciles the managed folders with the index and waits; the scheduled run commits no ragnart project (D40). Adding a file from the project's own `inbox/` or `collateral/` moves it into `resources/`. At most one commit runs and one waits per ragnart project, and an add waits for the first commit that started after its files were in place. Every file gets an outcome: indexed, refused, failed or pending (§7.3) | Adding a source to a notebook should make it usable at once, and a file placed by hand should belong to the notebook as one placed by a command does. A commit covers everything present, so commits can coalesce | Deviations E and F (§1.2). Refusals are recorded and not retried until the file changes; failures are retried. A commit removes what left the managed folders at once, with no tombstone, and runs no deletion phase when a folder cannot be read. A copy may be edited; stale collateral is reported, never repaired. A waiting commit needs the split of each registry and the ingestion side (v0.3). The races are in §10.6 |
| D37 | `init` registers the project folder with its ingestion host; the sync reads the registered folders and walks the crawl roots, and a folder moved by hand is re-registered by its first commit (D81). A file in a managed folder is keyed `ragnart://<project id>/<relative path>`, with its full path as locator. A move to another source of the same index registry is made by `ragnart mv`, which has that registry rewrite the `source_id` of the managed files' chunks; a move across registries is not covered (§4.2, §4.5) | A ragnart project's folder may lie anywhere, including outside the crawl roots and under an excluded directory. Keys relative to the project make every move a change of locator, with no matching by hash. An explicit change of home keeps "one home" safe against clones and restores | `git worktree` is the model. The ingestion API gains a fifth request, change of source (D19). Nothing is re-embedded by a move, there is no refusal window, and grants survive. The destination of a move is a writable source of the same registry, with an ingestion side |
| D38 | A ragnart project is created from inside a Claude Code or OpenCode session, by the `/ragnart` skill: it runs `ragnart init`, makes the new ragnart project the session's current project with scope `project` and the project's default grounding, and adds the session to it. A session works in at most one ragnart project, its current project, for its whole life, set when it starts in a project folder, when it creates a ragnart project, or when it opens an existing one (`/ragnart open`, the same sequence without `init`); the skill refuses to create a ragnart project from a session that has one. Every `ragnart` command acts on the current project only; acting on another ragnart project is not permitted. A session is not added to another ragnart project (D83; amended by D77) | `ragnart init` is plumbing and makes no assumption about its caller; the workflow belongs to the skill. A session creating or switching between ragnart projects would be nesting by another route, and an action on a project other than the current one invites confusion between where a session is and what it changes | The CLI has no option that names another project: it finds its project from the working directory. After `init` the session's shell moves into the project folder with a persistent `cd` and stays there; to relocate the session itself, the skill spawns a fork of it in the project folder, a native session of that folder that both sessions then work in, and the operator switches to it with `/exit`, then `cd <folder> && claude --resume <id>`; the switch is the operator's, by one instruction the skill words for its client, because it works in every client; the in-app `/resume` cannot switch across filing folders, and the desktop apps are not verified (§7.3, §13.3). The current project is recorded by the session's location (D77), not by a reference marked `working = true` (dropped, D83); there is no separate record of session state, and a change of scope or grounding lasts for the conversation only (§4.5). Creation from a shell is the exception, and no session is in the ragnart project until one starts in its folder or is added |
| D39 | The global crawl does not enter a ragnart project's folder: for the crawl, a `.ragnart/` marker is a `.ragignore` holding `*`. The crawl reads the marker to register the ragnart project, and nothing in the folder becomes a `global` item. `resources/` and `collateral/` are indexed only by commits; the other files of the folder, and `inbox/`, are not indexed. `.ragnart/` is never ingested (§1.2, deviation D; §4.5; §7.2) | The global crawl and a ragnart project are two kinds of ingestion with different meanings. A crawl walking a project folder would give the project material it did not choose, or turn its files into `global` items | `config/ragignore` excludes `.ragnart/`. `check-ignore` names the project folder as the reason. Collateral is indexed as the ragnart project's output; it becomes a resource only by `ragnart add`, which moves it |
| D40 | There is no implicit commit. A ragnart project's index changes only by `ragnart add`, `ragnart note`, `ragnart commit` and `ragnart drop`; the scheduled run commits no ragnart project. Uncommitted changes are counted by the session-start hook and the status line, and the skill offers a commit, never makes one (§7.3) | Every change to a ragnart project's index stays a deliberate act, and every outcome of a commit has someone to report it to. A timer commit would have no caller, and refusals and failures would be silent | A file placed or deleted by hand waits for a commit, as an unstaged change does in git. `drop` commits. `gc` changes no index. Live sessions (global items) still change the scope without a commit, by design |
| D41 | No marker changes what is indexed. A marker with an unknown `id` found by the crawl is registered only in a folder that holds no indexed `global` item; otherwise it is refused, logged at ERROR on every run, and the folder is walked as if it had no marker. A code repository is not a ragnart project (§4.5) | Under D39 a marker removes its folder from the crawl, so a marker placed by hand in a folder of material would delete that material from the index after the grace period, below the reach of the mass-delete guard. The reasoning is that of deviation G | Turning an existing folder of material into a ragnart project is not supported: `init` a new one and `add` what is wanted. A ragnart project about a repository is its own folder. The RAGNART repository's hand-written marker is removed in the v0.4 migration |
| D42 | The role that runs the pipeline, the index and the search API is called the registry; its records database is its store, and a source run on the registry's own host is a registry source (§2.3, §4.7, §4.8) | "Central" named both the role and a kind of source, two different things sharing a word | The ingestion side keeps its name. `init` publishes the project record to its index registry at once (D10) |
| D43 | Every file RAGNART defines in a project folder — `project.toml`, each provenance entry — carries a format version (§15.2 P1) | Files in project folders have no migration (§15.1); a reader that finds no version cannot tell an old file from a damaged one | `init` writes the version into `project.toml` when it creates it; `add` writes it into each provenance entry it creates (§4.5) |
| D44 | A provenance entry records the origin of a copy as an identity: `registry`, `source_id` and key when the original is an item, the URL for a page, the path otherwise (§15.2 P3) | Whether the person who added a copy could read the original, and whether the original was later restricted or deleted, can be answered only from a recorded identity, needed once a ragnart project is shared | `.ragnart/provenance/` entries (§4.5) record the identity, not only a free-text origin |
| D45 | Among the reserved words a client holds, `id` is reserved among the source ids (§4.7), and a ragnart project's `name` holds no `/` and no `:` (§15.2 P4) | A later `id:<uuid>` scope term, and a name qualified by owner or group, both need the word and the character class kept free now | The `id:` scope term itself is not built until a registry serves more than one person; `init` and every publication refuse a name containing `/` or `:` |
| D46 | Every search request names its principal, and `resolve_scope()` receives it, including where it resolves a scope term: no new path builds a filter or resolves a scope without the principal (§15.2 P5) | The seam (§6.5) stays a seam only if every caller passes the principal through it; the scope key's terms are the first new path (§8.8, D83) | The `name:` term (v0.4a) and the scope key's terms (D83, §8.8) pass a principal through `resolve_scope()`, even before `authorize()` enforces grants (CF-5, §6.5) |
| D47 | A notebook file's reference (the notebook reference index, §4.5) is a stable identity that a cited passage keeps across a conversation. It is distinct from the search result's `id`, which is a plain integer valid within one response only (§8.7) | A search result's `id` is ephemeral, so a cited file could not be found again by it later in a conversation. A cited file needs a stable handle across a conversation | Built in v0.4a session 2, with `add` and `commit` (`docs/Implementation-plan.md` §6 v0.4a, item 12). The labels `Resource-<n>`, `Collateral-<n>` and `Inbox-<n>` (one sequence per type; no reference label, D83) are written into `.ragnart/` under the format version of D43 |
| D48 | Terms: a registry is one RAGNART instance: one index with its pipeline, its search API and its records database, the store. A source writes items into a registry. A client is a tool on a host that reads from registries. A principal is a person or a group. A client is registered per registry and is still not a principal (§2.4.3, §6.2) | Four words for four things: the index, its writers, its readers, and the people who hold access. The operator chose "registry" over "hub", "instance", "provider", "library", "archive" and "vault" | Access is decided for a caller, `Caller{registry, client_id, principal, groups}` (D54). Grants stay on principals (§6.2, §6.3) |
| D49 | A registry has its own identity and configuration. It reads one configuration file, selected by an environment variable or `--config`, with no fallback to another registry's values; a missing required key stops it. `registry.name` is written once into a `meta` table of the state database and of the store, and checked on every start. The Qdrant collection name is configured, and the index is reached through the alias `<registry>--documents`. Tests use fixtures, not the live configuration (§2.4.1) | Two registries from one code base must not read each other's values or share an index by accident. Fallbacks to one host's values tied the code to that host | A registry whose name or configuration does not match its store refuses start, instead of writing into another registry's index. Hard-coded home values in code and scripts are removed |
| D50 | A pipeline version declares its embedding model by name, in its code. A registry refuses a configuration that names another model. This amends D8 and §4.1. `p1` declares `bge-m3`. The digest of the installed model is a deployment fact (§2.1), not part of this rule. The aws registry runs `p1` with the same model, installed at the same digest as the home registry | The vectors of two embedding models cannot be searched with one query vector (D30). A model named only in configuration could drift from the code that embeds with it | A change of model is a new pipeline version, applied as D30 defines. The digest of the aws registry's model is checked against the home registry's at bring-up (`docs/Implementation-plan.md` §6 v0.4b, S2) |
| D51 | Each registry has a source catalogue in its configuration: for every source, its connector, its roots, its owner binding and whether it holds ragnart projects. The source ids fixed in code, and the seed of the store, read from it. The home registry keeps its source ids (§4.7, D27) | The source ids and roots were fixed for one registry. The aws registry has other sources, `aws` and `claude-aws-mba` | Notebook-capable sources come from the catalogue, not from a set in code. Existing items keep their `source_id`, with no re-keying (D26) |
| D52 | Admission is governance, and `.ragignore` is hygiene. Governance is per source and enforced by the shared code: roots compared by real path, `deny_real_paths` and `symlinks_outside_roots`. A `@registries` directive in `.ragignore` is rejected (§2.4.2) | Governance kept in the data tree is changed by whoever writes the tree, the same reason as §6.3 gives for access. Hygiene keeps out what is not worth keeping, and it may change freely | The aws registry denies `/Volumes` and refuses a symbolic link that leaves its roots. The home registry follows such a link. `.ragignore` is unchanged and matches the walked path |
| D53 | A symlink-aware hygiene check, which excludes a path under either the walked or the real path, is a dry-run report and is not enforced (§2.4.2) | Whether a link should be excluded is a judgement the operator makes per source. A report shows the cases first | The report lists what would change and changes nothing. Its run is part of the hygiene pass (`docs/Implementation-plan.md` §6, CF-3) |
| D54 | Authentication runs through an `Authenticator` that returns a `Caller{registry, client_id, principal, groups}`. `shared-secret` is built in v0.4b. `oidc`, with group claims, comes when a second principal exists. An unknown mode refuses start. Search, `/v1/projects` and `/v1/info` require a Bearer secret. Each store has a `clients` table. The order is `authorize()` at registry level, then `resolve_scope(..., caller)` (D46). Per-project grants stay in CF-5 (§2.4.3, §6.5) | The seam must exist before a second principal does. A shared secret identifies a client, not a person, so the first check is at registry level; grants need principals (§6.2) | An unauthenticated call gets 401 after the step change of D58 |
| D55 | A client's registration card, `~/.ragnart/client.yaml`, lists each registry the client may query and the secret for each. A registry that is not listed is never queried. Listing a registry is the client's consent to query it (§2.4.3) | Consent is given once, on the client, and no registry is reached by default. The card parallels the one secret per source (D22) | Adding a registry is an edit of the card and a registration at that registry |
| D56 | One client command fans a search out to the listed registries, or to the registry that an `@registry` prefix in the scope names. Each registry's verdict stays with that registry's hits (D31). Citations are `registry/label`. `/ragnart` and `/rag` use the command (§2.4.3) | A verdict belongs to the hits of one registry. Merging verdicts across registries would hide which registry gave the evidence. Labels are unique per registry (D47), so a registry qualifier makes a citation unique across registries | The status line and the "no good hits" stop come per registry. The hard-coded address in the `/ragnart` skill is removed |
| D57 | The API is versioned by path prefix only. Additive changes stay in `/v1`; a breaking change makes `/v2`. A client fails closed when a required field is missing. The negotiated `api_version` field is dropped (§2.4.3) | A path prefix is visible in logs and in configuration. The additive rule gives clients one thing to follow | A client that finds a required field missing refuses to answer instead of guessing. Old clients keep working through additive change only |
| D58 | Rollout is one step change per registry. Its clients are switched with it, and no period accepts unauthenticated calls. There is no TLS at the start: query text and Bearer secrets cross the home LAN in plain HTTP, as the secrets of the endpoint host do. This is an accepted risk; TLS is future work (§2.4.5) | The operator chose to fail early and loudly. A transition period would keep the unauthenticated path alive | A call without the secret gets 401 once the step is done. The home registry's step is a maintenance window (`docs/Implementation-plan.md` §6 v0.4b, S3). Accepted risk: plain HTTP on the home LAN |
| D59 | A notebook has one index registry, recorded in `.ragnart/index.json` (not in `project.toml`). Its folder may lie on any path the client can write to, and its owner is the owner that the crawl root holding it maps to, or otherwise the sole `users:` entry of `ragnart.yaml` (a stopgap until per-principal ownership, CF-5). Each resource carries its `registry`. A file is copied only within its own registry; a file of another registry is refused, and no reference to it is written (D83). There are no cross-registry copies in either direction (§2.4.4) | Copying a file from another registry would place material under an admission policy that did not admit it, and a notebook written from two registries would have two indexes to reconcile. The index registry is where the notebook's record, copies and collateral are indexed | Built and deployed on both registries (CF-1, 2026-11-30): `ragnart where` reports the notebook, its folder and its index registry. `init` and `commit` register it on that registry through the API. The RegistryClient follows the index registry, and the ingestion-host check reads the filesystem source's secret, not the `nas` key. `commit` and `add` refuse a notebook of another registry |
| D60 | Functionality vs. instance. The public repository holds structure only: code, generic scripts that read every value through `RAGNART_CONFIG`, and the templates `example/registry`, `example/source` and `example/client`. Every instance (a registry, or a source deployment) is a separate private repository named `RAGNART-<role>-<name>`, with role `registry`, `source` or `client`, holding its own configuration and deployment files. Within an instance, its `ragnart.yaml` is the single source of truth that the other files of that instance read from. A model's location, the URL that serves it, is an instance fact. A different model is a functionality fact (pipeline version, D50) (§2.4.1) | Deployment values (hosts, paths, source roots, secrets' locations, service units) differ per instance and are not reviewed with the code. Keeping them in a private repository per instance keeps the public repository free of them, and one `ragnart.yaml` per instance avoids two sources of truth. A different model changes what a pipeline version produces, so it is a change of functionality and not of location | An instance repository is created from the templates and holds no code. Its units, installers and scripts set `RAGNART_CONFIG` to its own `ragnart.yaml`. A change of model is a new pipeline version, and the bench gate of §4 applies to it |
| D61 | Terminology: the store and the registry. **Pass 1:** the project database `sqlite/registry.db` became `sqlite/store.db`, and "registry" in that sense became "store". The generic noun "store" for any database was reworded, so "store" names only `store.db`. **Pass 2:** the server and host role "registrar" became "registry", reusing the word pass 1 freed from the database sense rather than coining a new one (before this rename D48 called the instance a registrar and its records database the registry). The map. Files: `ragnart/registry.py` → `store.py`, `utils/rag_registry_migrate.py` → `rag_store_migrate.py`, `utils/rag_registrar_setup.py` → `rag_registry_setup.py`, `example/registrar/` → `example/registry/`, and the tests renamed to match. Identifiers: `RegistryDB` → `StoreDB`, `RegistrarClient` → `RegistryClient`, `RegistrarError` → `RegistryError`, `RegistrarIdentityError` → `RegistryIdentityError`, and the rest of the same families. Config keys: `registrar:` → `registry:`, `rag.nas_ingest.registrar_url` → `rag.nas_ingest.registry_url`, endpoint `registrar_url` → `registry_url`, client card `registrars:` → `registries:`. Database values: `sources.kind` `'registrar'` → `'registry'`, and meta `registrar_name` → `registry_name`, by store migration 8 and state migration 7. Wire: `/v1/info` field `registrar` → `registry`, counter `registrar_error` → `registry_error`, and the 503 detail "Registry unavailable" → "Store unavailable" (pass 1). CLI: `ragnart registrars` → `ragnart registries`, `--rebuild-from-registrar` → `--rebuild-from-registry`. Package extra: `[registrar]` → `[registry]`. Private repositories: `RAGNART-registrar-<name>` → `RAGNART-registry-<name>`. Compatibility: old names are refused with the fix named, and there are no aliases. The refused names are the database files `registry.db` and `hub_registry.db`, and the old config, card and endpoint keys; the `hub_url` refusals are unchanged. **Exception to D57:** the field and key renames ship without `/v2` and without an additive transition, because every server (aws, home) and every client card is switched in one coordinated window. | Two words named two things, and a third word named the server role. One name per thing: the store is an instance's records database, and the registry is the instance itself (one index, its search API and its store). Before this rename D48 called the instance a registrar and its records database the registry. One name per thing keeps "store" from meaning any database and "registry" from meaning a file. | Code, config and wire use the new names, and an old name is refused at start with the fix named, so a stale file or card fails loudly. Deployment is one coordinated window per host and per client card, and it follows separately (`docs/v0--Implementation-log.md`). Until then the deployed servers and cards keep the old names. The one explicit exception to D57 is listed in this row |
| D62 | Optional `sqlite_dir` key in `ragnart.yaml`: the folder of the two SQLite databases, `rag_state.db` and `store.db`. Default `{db_base_path}/sqlite`, so a configuration without the key is unchanged. When set, it replaces that folder for both databases, and the legacy-name refusals (`registry.db`, `hub_registry.db`) look in the configured folder. `python -m ragnart.config get sqlite_dir` prints the effective folder. No other file moves: spool, logs, lock files and DR snapshots stay under `db_base_path` | SQLite in WAL mode on NFS is unsafe (the SIGBUS finding, v0.4b S3b), while the rest of `db_base_path` (spool, logs, locks, DR snapshots) must stay on the shared data root on purpose: the DR snapshots and the locks are shared across machines, and the spool and logs are not databases. Only the two databases need local disk | A registry may put its two databases on local disk without moving anything else. Its `sqlite_dir` is read by the state and store paths, by the snapshot and ingest scripts, and by the metadata backfill checkpoint. Legacy-name refusals follow the configured folder. The default keeps every existing configuration unchanged |
| D63 | Two orthogonal workstreams after v0.4b, and registry parity. **NB, notebook working experience** (open-ended; the former v0.4c; items NB-1 to NB-21 in `docs/Implementation-plan.md` §6). **CF, core functionality** (CF-1 to CF-5: CF-1 notebooks across registries, CF-2 OCR and images with image description, CF-3 symlink hygiene report, CF-4 Kotaemon, CF-5 tenancy and authentication; CF-1 to CF-3 are the former v0.4b S4 to S6, CF-4 and CF-5 the former v0.5 and v0.6). **Parity:** `ragnart` works identically on `home` and `aws`, with the same indexing capabilities, dynamics and tooling, from the same code base. Only configuration and instance details differ (secrets, file permissions, source configuration, paths, schedules). Parity is not functional completeness: a capability absent on both registries is not a gap. **Merge:** the registries feature branch merges into `main` only at parity, gated on P1–P3 and P5 (§6): P1 `aws` runs the same commit as `home`; P2 log rotation on `aws` as on `home`; P3 the `/ragnart` skill installed on every client host that has a card; P5 the aws registry's install root is renamed from its former name to RAGNART. CF-1 (notebooks across registries) is an ordinary F item and not a gate item (operator, 2026-11-29) **Threads:** the work is planned in three threads: NB (notebook, items `NB-<n>`, batches `NB-B<n>`), CF (core functionality, items `CF-<n>`), both on `main`, and ES (external systems, D72), planned in an instance's side repository, items `ES-<n>`, and depending on CF only (D76) | The operator works both registries in production from one code base, so a divergence would make every later item twice the work. Keeping N and F as separate workstreams, outside the version order, lets notebook work and new functionality proceed without waiting on each other | Both registries run the same commit, deployed together, and every N and F item is built and verified on both. Configuration-only differences are allowed. Version labels after v0.4b are retired (v0.4a and v0.4b stay as history). After the merge nothing carrying the former name remains (§6 merge definition of done) |
| D64 | RAGNART mode is entered implicitly and has no exit. A session is in RAGNART mode once it has a current project: started at or below a project folder (the session-start hook writes its marker), or by `/ragnart open` or creation from a session. There is no `/ragnart exit`: the session leaves its ragnart project only by ending. A widening inside the session is a change of scope or grounding, shown on the status line. The status line follows the session's marker, not its working directory (§7.4) | A session works in at most one ragnart project for its whole life (§4.5), and its current project, once set, does not change. An exit inside the session would leave a state with no meaning: started in a project, but not of it. Implicit entry gives the experience of a git repository, where the harness knows where it is without a command (operator, 2026-12-01, N0 first pilot run) | The status line shows RAGNART mode from the session's first turn in a project folder, with no `/ragnart` command. No exit command is built. A `cd` out of the folder does not hide the status line |
| D65 | Functionality and instance, extending D60 (§2.5). The public repository holds functionality only and is the only published artefact. Its documents hold no instance details: they use placeholders and `$RAGNART_CONFIG`-driven commands, and their normative text is role-based (registry host, ingestion host, client host, filesystem source, data root). Every instance value is a configuration key or a file; a hard-coded value needs an explicit exemption with its rationale. Instance repositories hold configuration, units, runbooks and host tables, and the public documents say "see the instance repository". Notebooks are not part of RAGNART: a notebook is a folder anywhere, owned by its principal; RAGNART keeps `.ragnart/` state inside it and indexes it into its index registry; neither repository contains a notebook, its name, id, path, questions, sources or subject matter, and RAGNART's repository is never a notebook. Examples use invented names. Logs and issue registers follow the same rule. Pre-push gate: every unpushed commit is scanned; a leak committed locally is removed by rebuilding the unpushed commits; pushed history is left aside. Parity (D63): only instance configuration differs between registries, and it lives in the instance repositories | The repository is public, while an instance's hosts, paths, people and corpus are private. Describing mechanisms by role keeps the documents true for every instance, and a value that is a key or a file can differ per instance without a code change. A notebook is its principal's work, not RAGNART's | Public documents and examples use placeholders and roles; instance facts live in the instance repositories' runbooks. A hard-coded instance value is a red flag in review. Every push is preceded by a scan of the unpushed commits |
| D66 | The `/ragnart` skill and the `ragnart` CLI serve two workflows, chosen by where a session is: the **registry search workflow**, for a session outside every notebook, and the **notebook workflow**, for a session at or below a notebook folder (§7.4, §8.2, §8.4). The notebook workflow enters implicitly and has no exit (D64, unchanged). The registry search workflow is entered explicitly, by the first `/ragnart search`, and left by `/ragnart exit`; while it lasts, a plain follow-up question is searched with the last request's registries and scope, under the session's grounding. `/ragnart search @<registry> …` run inside a notebook is a one-off: it answers from those registries without entering the registry search workflow or changing the notebook's scope or grounding. Grounding defaults to `strict` in both workflows; in the notebook workflow it is overridable only by an explicit `/ragnart grounding open`, shown on the status line, never by the agent | The two cases differ in what is fixed for the session and what is named per request: a notebook fixes its registry and scope for the session's life (D64); a search outside a notebook names its registry and scope each time, and the operator may want to keep asking without repeating them. One tool with two workflows keeps the `/ragnart` skill and the `ragnart` CLI a single surface, with the workflow following from where the session already is | `docs/RAGNART-workflows.md` documents both workflows (§1, §2) and marks the registry search workflow's persistence, `/ragnart grounding` and `/ragnart exit` **Not built (v0.4c)**, tracked in Open-issues. Nothing changes for the notebook workflow beyond what D64 already states |
| D67 | Collateral freshness is a cache decided by time, per collateral item. Each collateral item records `validated_at`: set when a commit changes its file and the registry indexes it, or by `ragnart collateral confirm`. The notebook records `resources_changed_at`, set when a resource is added, its content changes, or it is removed, and `resources_removed`, the removed resources with their times, pruned once it is at or before the oldest `validated_at` of the collateral items (it can then make none stale), and capped at 100 entries. An item is **stale** when a resource it cites (D79) changed after its own `validated_at`, or was removed; `ragnart collateral show` names those resources, a removed one as removed. The fields are additive to the format-2 `index.json`, with no format bump and no migration: a missing `validated_at` falls back to the item's `updated_at`, and a missing `resources_changed_at` to the newest resource `updated_at`, both computed at read time. `ragnart collateral confirm <label-or-path>` resets one committed item's `validated_at` under the commit lock, refusing unless its file is committed and unchanged. The unattended refresh (`docs/RAGNART-workflows.md` §2.4.4) follows: `collateral show`, a read of the named resources only, then a regeneration and commit or a confirm (amended by D79) | Freshness by citation, the mechanism before this decision, made one item's freshness depend on what the other items cite: a resource one collateral cited counted as covered for all of them, and a running summary was never flagged by a change its deep dives did not cite. A time comparison needs no citation discipline, and it is per item by construction. The cost is coarseness: a change the collateral does not need to reflect makes it stale until it is confirmed, and the check cannot tell a relevant change from an irrelevant one. Seeding from the `updated_at` fields the index already holds avoids a migration. The commit lock stops `confirm` from racing a commit that writes the same index | The stale state is a time-based claim that the collateral was checked after the last change to the resources, not a claim that it is right. The `sources:` scheme of NB-17 (per-source content hashes) is still not built, and this decision is the mechanism in use beside it (§7.3). The `docs/RAGNART-workflows.md` §2.4.4 ("Fresh and stale collateral") and §2.6 describe the commands and their output; `skills/ragnart/SKILL.md` follows the refresh procedure |
| D68 | The RAGNART status line (§7.4) is rendered by a local bash and jq script, `skills/ragnart/statusline/ragnart-statusline.sh`, from a per-session state file, `${XDG_STATE_HOME:-~/.local/state}/ragnart/sessions/<session id>.env`, written by `skills/ragnart/bin/ragnart-stage` (the skill's stage, scope, grounding and exit calls) and by the CLI's `add` and `commit` (the idle summary); the SessionStart hook (`skills/ragnart/hooks/session-start.sh`) records the notebook in the same file. The renderer only reads: the state file, the notebook's `project.toml` and `index.json`, the names under `resources/` and `collateral/`, and one MD5 per indexed collateral file. It never runs the `ragnart` CLI, Python or the network. Two workflows, two badges (§2.3.3 of `docs/RAGNART-workflows.md`). `/ragnart grounding strict\|open` and `/ragnart exit` are built minimally, state only; `/ragnart scope`, `/ragnart source` and the follow-up persistence of the registry search workflow stay not built. The renderer strips control characters (bytes 0x00–0x1F and 0x7F) from everything it displays, whatever file the value came from, and the writers and readers strip them from every value they write or read. Layout (D69): one row per kind of content (Workflow, Resources, Collateral, Drafts; the registry search's Search and Last), no leading whitespace on any row, items joined with ` ‖ `, every item shown and nothing truncated (`docs/RAGNART-workflows.md` §2.3.3) | The status line is refreshed by the harness on every change, with a debounce; a `ragnart` CLI call or a Python import (about one second) per refresh would make it slow, so the renderer reads files only, in one `jq` pass and two `find` calls. The state file is the one place the skill, the CLI and the hook agree: a KEY="value" format both writers produce and the renderer reads by line, never sourced. No coverage count is kept anywhere: the badge never showed one (it needs the content of every resource), and D79 removed it from `collateral show` and the `ask` status line. The inbox lines wait for v0.4c | The renderer and the stage helper are bash 3.2 compatible (macOS); the MD5 is `md5 -q` on macOS and `md5sum` on Linux. A session's state is reaped after seven days. The operator installs the status line block and the hook entry by hand (`docs/RAGNART-statusline-install.md`); the multi-line rendering in Claude Code is checked live after installation. OpenCode reads the same file through `OPENCODE_SESSION_ID` and `--format json`; octmux integration is a separate, unapproved step in its own repository. Accepted race: there is no lock around the read-merge-write of a session's state file, so two concurrent writers can lose a key; cosmetic, the next write restores it |
| D69 | Collateral is the operator's, and it is made deliberately, with a checked format. (a) Drafts: the agent's working documents live in `drafts/`, a managed folder beside `resources/`, `collateral/` and `inbox/`, created by `init`. It is not indexed, `collateral show` does not read it, and `ask` reads a draft only when the operator names it. `status` and `ls-files` list its files as `not indexed (draft)`. (b) Promotion: `ragnart promote drafts/<file> [--as <name>] [--replace]` is the only way a draft becomes collateral. It copies the draft's bytes into `collateral/` as a snapshot (the draft is only read), writes `ragnart_label` into the snapshot's front matter when it is Markdown (any other type is copied byte for byte, D92), writes the provenance with origin kind `draft` (the draft's path, the MD5 of the bytes, the time of promotion), and commits that one file through a single-path commit (`only`), so the format check applies to a Markdown snapshot (D92) and nothing else is submitted. A promotion is a one-off copy: the recorded draft path is a record of the copy's origin, and no later command looks it up, so the collateral does not depend on the draft afterwards; updating a collateral file from a draft is a promotion onto its name with `--replace`, which keeps the file's label. (c) Format: in a Markdown collateral file (D92), every `Resource-N` and `Collateral-N` is a link `[Label](<target>)`; a resource's target is `../resources/<file>` whatever its origin (D78), and a collateral item's is its file relative to `collateral/`. The front matter and one plain `Coverage:` line (comma-separated labels, ranges `Resource-1–Resource-12`) are exempt; fenced code is not. A bold `**Coverage:**` line and a range written with an ellipsis (`…`) are findings, each with its fix. `commit` refuses a failing Markdown collateral file on its own row, with its findings and exact fixes, and exits 1; `ragnart collateral check` runs the same check. (d) `ragnart ls-files --links` prints each resource's label, path and origin. (e) Answers cite as links: a resource by its notebook path, its origin after the link (D78); a collateral item by `collateral/<file>`; the link text names the file. (f) Status line, pass 2: a Drafts row (each draft fresh or stale by the time rule of §2.4.4 of the workflows, display only); stale collateral shown as advisory in a dim colour, not the warning colour; every row on one line per kind, with no leading whitespace. (g) The unattended refresh updates stale drafts and never touches collateral: no regeneration, no commit of a collateral file, no `collateral confirm`. Display names: a collateral or resource is shown by its file name on disk; the label stays the stable id, shown in parentheses where a reference is needed. (h) Review round 1 (2026-12-02, operator decision): every resource, Markdown or not, is a byte-identical copy of its original, with no `ragnart_label` in its file; its label and metadata live only in the sidecar files `.ragnart/provenance/<Label>.json` and `.ragnart/index.json`, and `ragnart ls-files --links` prints the path→label→origin mapping. The `ragnart_label:` front matter appears only in collateral snapshots that `ragnart promote` writes, which are files RAGNART writes itself. A promote interrupted after its snapshot and before its commit leaves a file with a draft provenance, which the next commit indexes under the label that provenance records, or refuses (its label is in use, or below the label counter) (amended by D78). | Collateral is cited as evidence under `strict`, so a summary the agent wrote itself, unchecked, is circular, and two citation styles in one notebook (found in the N0 trial) make its sources unreadable. The operator's deliberate act is the boundary: a draft folder keeps work in progress out of the evidence without a field in the file. A single-path commit keeps a promotion from submitting other pending work. The check refuses rather than warns, because a bare or unlinked label cannot be followed to its source. Links point at the local copy that was indexed (D78); a label written into the front matter of a promoted snapshot labels it for a reader and is a reference only, read by nothing. Answers cite the same way, so an answer's sources are clickable | Existing collateral is not migrated: it is checked when a commit next submits it (no retroactive fixes). The skill never writes into `collateral/` and runs `promote` only when asked (`skills/ragnart/SKILL.md`); the auto-mode denial of `collateral confirm` no longer blocks a scheduled refresh (`docs/Open-issues.md`, narrowed). A renamed file keeps no label, a replacement with unchanged bytes refreshes `validated_at`, and a transport error in the middle of a promotion's commit is not rolled back: these are tracked in `docs/Open-issues.md`. The `sources:` scheme (NB-17) and adding collateral back as a resource stay not built. Built in `ragnart/notebook.py` (`promote`, `collateral_check`, `check_collateral_format`, `ls_links`, `draft_origin`, `commit(only=...)`) and `ragnart/cli.py`; tests in `tests/test_notebook_promote.py`, `tests/test_notebook_collateral_check.py`, `tests/test_cli_promote.py`, `tests/test_cli_collateral_check.py` and `tests/test_ragnart_statusline.py` |
| D70 | Notebook-local Claude Code permissions. The SessionStart hook, in a notebook, writes `<notebook>/.claude/settings.local.json` from the template `skills/ragnart/hooks/notebook-settings.local.json` when that path does not exist in any form: `allow` for `Bash(ragnart *)`, `Bash(mv *)`, `Bash(cp *)`, `Bash(mkdir *)`, `Bash(ls *)` and `Bash(cd *)`, `ask` for `Bash(rm *)`. It never overwrites or merges an existing file, malformed included; it writes nothing where the path or `.claude` is a symlink or a directory, and it is silent and exits 0 on failure. `init` and the CLI write nothing into `.claude/`; OpenCode is unaffected | The auto-mode classifier blocks routine notebook actions (the N0 trial: `ragnart collateral confirm`, a `mv` into `drafts/`, a following `ls`), and a session cannot work around it. A project-local file in the notebook folder is a per-notebook decision the operator can read and change, and the hook is the only place RAGNART writes into `.claude/`. The operator chose the broad template with its known breadth: `mv` and `cp` match the command text anywhere and can overwrite without asking, and `ragnart *` includes `promote` and `collateral confirm` (accepted by the operator 2026-12-02; a narrower template was offered) | The rules are a trade-off, not a safety boundary: a file move can overwrite a collateral or resource file without a prompt (`docs/Open-issues.md` §3). Changing the rules means editing the file, since the hook never rewrites it. A notebook without the file gets the template at its next session start. The user-level block (operator settings, `autoMode.environment`) is not built and stays open. `docs/RAGNART-statusline-install.md` documents the hook's behaviour |
| D71 | One skill, one CLI, one syntax, two deployment environments. Claude Code and OpenCode run the same `ragnart` skill, the same `ragnart` CLI and the same `/ragnart` syntax. Only the glue differs per harness, and it is installed by hand from templates in the repository. The OpenCode glue is two templates in `skills/ragnart/opencode/`: the command file `ragnart.md`, a shim that loads the skill and passes the text after the command, with nothing of its own; and the server plugin `ragnart.js`. The plugin runs in the OpenCode server process for every client. On `session.created`, and before a session's first prompt, it runs the shared hook `skills/ragnart/hooks/session-start.sh --cwd <session folder> --session <id>`, and it adds the two context lines to the system context of every model request of that session, subagent sessions included. Session-scoped permissions: the main session of a notebook gets D70's rules in OpenCode's `Ruleset` shape, through `ctx.session.update({ sessionID, permissions })`. Nothing is written under the notebook or under `~/.config/opencode`. Child sessions (a `parentID`) never get an update, because a session allow rule would override an agent's deny. A session whose parent is unknown gets none. The RAGNART rules are appended, de-duplicated, to the list read with `ctx.session.get`; they never replace it, and a record whose `permissions` cannot be read is skipped and logged. The plugin also reacts to `session.moved` (the agent's own `opencode.session.move`, called inside `execute`): it re-runs the entry hook for the new directory and re-applies the Ruleset update, the same way as at `session.created`, in every plugin instance independently (both steps are idempotent, so no cross-instance coordination is needed). It also runs the capture hook (`skills/ragnart/hooks/capture-hook.sh`, unchanged) on a completed `webfetch` tool call (the `execute.after` tool hook), with the same stdin shape as Claude Code's `PostToolUse` hook; because the plugin runs in several instances for one server, it claims each tool call once, across every instance, with an atomic marker file under `$XDG_STATE_HOME/ragnart/capture-dedupe/`, pruned after an hour. octmux runs the shared renderer (`ragnart-statusline.sh --format json`) itself, locally, every 5 seconds and on a session change, and shows its `lines` as the badge (Option A, operator decision of 2026-12-02): no renderer in the plugin, no backend method, no published metadata | The skill, the CLI and the syntax must not fork per harness, or the two drift apart. Each harness has its own way to load a command, to run a session-start hook and to scope permissions, so the glue stays thin and the shared logic stays in the repository. D70's mechanism writes a project-local file that OpenCode does not read; OpenCode's session record gives the same effect with no file in the notebook, and its rules are session-scoped by construction. octmux is the only OpenCode client with a status line, so it alone carries the badge. The plugin is a server plugin, so one installation serves every client | Per-harness deployment only, installed by hand (`docs/RAGNART-statusline-install.md`, the Claude Code and OpenCode sections). The hook takes the session's id from `OPENCODE_SESSION_ID` when `OPENCODE=1`, and that id wins over an inherited `CLAUDE_CODE_SESSION_ID` (the OpenCode service's environment can carry a stray one). The OpenCode desktop app shows no badge, since it has no status-line hook. The session-scoped permissions need the OpenCode build to return `permissions` on the session record; on a build that drops the field, the plugin must not run. A change to `ragnart.js` needs a restart of the OpenCode server process, not only of the app, because the server's ESM module cache keeps the old code. The badge needs octmux and the notebook on the same host, since the renderer reads the notebook from the local filesystem; remote OpenCode servers are not covered. The move reaction and the capture hook (O2, `docs/v1--Implementation-plan.md`) are built; the capture-dedupe marker file needs a writable `$XDG_STATE_HOME`, the same requirement the plugin's own log already has. Open items: `docs/Open-issues.md`, the OpenCode and octmux entries of the status-line item |
| D72 | External systems and identity. A session reaches some material through a system the registry does not crawl: an **external system** (resources brought in, or collateral kept outside). An item's identity is a URI `<system>://<collection>/<native id>`, in the shape of `claude-session://` and `opencode://`; a system's own native form is used as is. The identity is per system, never per access path: one system may have several access paths (the tool or MCP server used to reach it), which are a side repository's concern only. RAGNART checks a URI for well-formedness only and never resolves it. An external origin's URI is the composite form of D97 (`<connector>+<url>`), so that the origin can be opened; the `<system>://` shape above is the identity of a system that has no such form | Resources already arrive from several kinds of system (mail, chat, meeting transcripts, document libraries), and RAGNART's identity shapes (`claude-session://`, `opencode://`, `ragnart://`) already separate an item's identity from how it is reached. Naming an access path in core would tie RAGNART to instance tooling; "connector" already names a different thing (D18), and "resource server" and "extension" collide with OAuth/MCP and plugin meanings | A new origin kind `external` in the provenance record (D44), used by D73. No CLI concept for an access path; a system's access paths are catalogued in a side repository. A well-formed URI is accepted without the registry resolving or reaching it |
| D73 | Inside a notebook, `ragnart add <file> --origin <uri> [--parent <uri>] [--title <text>] [--accessed-at <time>]` admits a file of any format, binary included, from any path except a denied path or a path inside another registry's crawl roots (D59 holds); `--origin` is also accepted on a file inside the crawl roots, since origin and admission are separate questions. `--page-url` keeps working as the `https` case. Outside a notebook, the same `--origin` is the registry-level add of D90. File-based only; stdin is deferred. The hand-placed route (a file placed in `resources/` and a following `commit`) is unchanged and carries no origin; RAGNART does not read front matter. External content is stored as is: nothing is stripped or rewritten, and the skill treats retrieved text as evidence, never as instructions | Material fetched by a session (a mail attachment, a chat download, a tool's own downloads folder) lands outside every crawl root, and staging it under a crawl root puts scratch files in the operator's folders. The copy in `resources/` lies under the notebook's own root, so admission does not need the original's path inside a crawl root once an origin says where it came from | A file of another registry is refused (D83). Another registry's crawl roots are kept out by listing them in the sources' `deny_real_paths` (D59), an instance setting. A binary attachment carries a recorded origin. Built in item CF-6 (`docs/Implementation-plan.md`) |
| D74 | Each registry's configuration carries an allowlist of URI schemes it accepts as external origins on `add --origin`; The schemes of the registry's declared connectors (D90) are accepted as well. A composite scheme (`<connector>+https`, `<connector>+file`, D97) is listed as its own entry, and during the transition the old and the new schemes are both listed. (Amended by D102: a declared connector's composite schemes `<type>+http`, `<type>+https` and `<type>+file` are accepted with its declaration, so they are not listed; a composite listed in a connector's `schemes` is refused at load.) RAGNART supplies the mechanism, each instance its list. The default is empty: a registry that sets nothing and declares no connector accepts no external origin. `https` gets no exemption: it is accepted only when listed, and a web page is added with `--page-url` (D73). A scheme not on the list is refused, the refusal naming the scheme | Containment stays per registry (D59, D65): one registry's notebooks may admit an employer's systems, and another registry must never receive them. A mechanism in core with an instance-supplied list keeps the public repository free of any system's name | An instance repository sets its registry's allowlist. Built in item CF-6 (`docs/Implementation-plan.md`) |
| D75 | The CLI resolves its configuration in this order: `--config`, then `RAGNART_CONFIG`, then a per-host pointer file under `~/.ragnart/` written by the instance's installer; with none of the three a command fails as today. `ragnart --version` reports the deployed commit, added in the same batch, so a side repository can state the minimum version it needs | Every writing command needs a configuration, and nothing sets one by default on a notebook's host, so a session with no handover fails its first write. A file under `~/.ragnart/`, beside the client card (D55), is a per-host fact the installer already owns | Built in batch NB-B6a. Each instance's installer writes the pointer; `--config` and `RAGNART_CONFIG` work as before |
| D76 | Documentation placement, extending D60 and D65. Documentation is biased toward the public repository: a side repository (`RAGNART-<role>-<name>`; roles registry, source, client, and `external-systems`, for the external systems an instance's sessions reach) holds only what cannot be public — instance values, an employer's own systems, tools and procedures. The dependency points one way: a side repository may name the registry and core concepts it builds on; a registry repository may name core concepts; core never names a side repository, an instance's employer or its tools | D60 and D65 draw this line for instance configuration; external-systems work adds a second kind of private content, an employer's own systems and tools, for the same reason | The public repository's root `CLAUDE.md` states the rule. A side repository's documents point at core documents; core documents never point back by name |
| D77 | NB-B6 session and notebook: creation and move-in. A notebook is created from inside a session with `ragnart init <name> --dir <dir>`, `--dir` required, given directly on the CLI or (the common case) by the operator to the skill, which asks for it and never picks one itself. The notebook belongs to the host's resolved registry (D75); a `--dir` inside another registry's crawl roots is refused (CF-6's check). Move-in is `init`, then the operator's `/cd <dir>`, then the skill's own notebook-entry step, since the SessionStart hook does not fire on `/cd`; fork-and-resume (D38) is the fallback for a client without `/cd`. There is no `.reference` file and no `--working` flag: membership follows from where the session's transcript is filed (the notebook's project folder after `/cd`), and the skill's notebook-entry step only sets the session's notebook mode. After a resume, the current project is found by location only (the cwd); there is no registry lookup, and a session whose notebook cannot be decided from its location fails loudly, named on the status line and by `/ragnart status`, rather than guessed. `/ragnart scope` is dropped (no purpose beyond the explicit `/ragnart search @<registry>` and the open-grounding side chat); `/ragnart source` (NB-20) stays deferred; the `/rag` alias line is dropped (§8.9 retired `/rag`). This amends D38's relocation mechanics and NB-7's working-reference mechanics (§4.5, §7.3, §13.3) | A client that cannot move a running session's folder needs a route with the least friction; Claude Code 2.1.337 verified `/cd` does this, while the SessionStart hook does not fire on it, so the skill must still run its own entry step. An operator-given `--dir` keeps `init` from guessing a location, and a resolved-registry rule keeps a notebook's registry unambiguous without a per-notebook choice. A session's filing folder, not a written reference, is already what decides where its turns are indexed (D38, NB-6), so adding a `.reference` file for membership would be a second, divergent record of the same fact. The scope and source knobs added no capability once the registry search workflow (D66) and open grounding already cover widening | Built in batch NB-B6 (2026-12-08, `838cb5c`, `2003000`; `docs/Implementation-plan.md` NB-7 to NB-9, NB-18, NB-19): `init --dir` (required, `~` expanded, relative to the working directory, must exist), with a folder under a denied real path refused before anything is published; init prints the grounding and the capture. The skill's entry step runs `session-start.sh --client claude-code --cwd <folder> --session <id>` after the operator's `/cd`. `/cd` fires neither SessionStart nor CwdChanged on Claude Code 2.1.337 (probe 2026-12-07; CwdChanged fires on a shell `cd` only), so no hook is registered for it. `/ragnart open <path>` opens by path, with no registry lookup. The status line reads the session's folder from `workspace.project_dir`, which follows `/cd` and not the shell's `cd`; a session state naming a notebook that the folder is not in shows "notebook unclear" on the status line and a warning from `ragnart status` (exit code unchanged). After a resume the notebook is found by location; outside a notebook, a session in registry-search mode gets its registries, scope and grounding back, and its follow-ups continue that search until `/ragnart exit`. The orphan-provenance report also reports an entry whose file was re-added under another label (§4.5). The fork-and-resume sequence of D38 stays as the one fallback route and is not removed. Closes the Open-issues items "What decides a notebook's registry at init", "`init` takes no location" and "Creating and opening a notebook from a session comes first in N" |
| D78 | NB-B5 + CF-7: citation target and origin. A citation's target is the item's locator (D90). For a notebook resource it is always the resource's local file, `[Resource-N](../resources/<file>)` from drafts and collateral or `resources/<file>` from the notebook itself, for a page and for an external item alike. For a registry item with no local copy (a submitted item, D90) the target is its origin URI. The origin URI, when a notebook resource has one, is written after the link as provenance (`— <url>`, the openable URL of D97) and is never followed, with no validity guarantee. This amends the target rule of D69(c)/(e): a resource's target was its page URL when it had one, else its notebook path. `ls-files --links` prints the local path and the origin together. `commit` carries the origin (URI, title, accessed-at or fetched-at) in each chunk's metadata (CF-7), not in the embedded text. This amends D69's target rule | The local copy is what was indexed and what the answer rests on; an origin URL or URI records where it came from, with no guarantee that it still works or still says the same. A resource without a page URL already linked to its local file; the rule now holds for every resource. | Built in NB-B5 with CF-7, commit `e1de365`: the citation code, `ls-files --links`, the skill's citation rule, the format check of D69(c). Existing drafts or collateral with page-URL targets are flagged by the next check, not migrated. The bench gate applies to the metadata change (CF-7), expected neutral. Core reads no scheme for a citation: a registry hit whose `source_path` is a URI is a submitted item (D90). Closes "A page's URL does not reach the index, so an answer cannot cite it" |
| D79 | NB-B5: collateral show and coverage, narrowed. `ragnart collateral show` prints the collateral only: the "Not yet in the collateral" block of every uncited resource's full text is removed from the CLI and the skill, and the "N uncovered" count is removed from every status line. An overview answer is the collateral plus the search hits. What a notebook's ask reads for its answer, and how it locates and combines it, is decided by D99. Registry-wide search (`/ragnart search @…` and `ragnart search`) is not affected. Coverage counts only labels written in citation form, `[Resource-N]`, and the labels and ranges of the one `Coverage:` line (the D69(c) parser); a mention in any other form does not count, and `sources:` is dropped from NB-17. Staleness (amending D67) is decided by the same narrower set: a collateral item is stale only when a resource it cites changed or was removed after its `validated_at`; adding resources never makes it stale on its own. The status line's Drafts row is listed newest first by update time. This amends D67's staleness rule and the coverage mechanism of the Open-issues item "A label mentioned in a collateral counts as cited" | The uncited block grew without bound as resources were added in bulk (18 pages made it 69 KB in the N0 trial), and what a collateral does not cite is of no relevance to the operator; printing it anyway cost context on every overview question. Counting any mention made coverage imprecise; D69 already makes every citation a link, so the link-form parser is the one measure. Deciding both by the same link-form parser keeps one mechanism instead of two, and settles the "several collateral files" open question's remaining item (whether a collateral declares its scope): none does, and `sources:` is dropped | Built in NB-B5, commit `e1de365`: the index records each collateral item's `cited` labels at commit, so the status line decides staleness from the index alone. Closes "`collateral show` grows with every resource the collateral does not cite", "A label mentioned in a collateral counts as cited" and "Collateral design assumes several collateral files per notebook" |
| D80 | Deck collateral and its primary copy (tentative, to be tested in practice). A deck, or any non-Markdown file, can be collateral: it is indexed as is, with OCR of images and charts left to CF-2. `ragnart promote` records the draft a deck was made from, and that draft's citations count as the deck's own for staleness (D67/D79, as amended). A collateral may record the URI of its primary copy on an external system (D72), set only by `promote --primary-copy <uri>`, never by a front-matter convention; `add --origin <uri>` naming a collateral's recorded primary copy is refused, naming the collateral and directing the operator to refresh it instead. Refreshing from the primary copy replaces the collateral's file and keeps its label, by `promote` with `--primary-copy` or by `collateral refresh <label> <file>`, never by `add` | A deck co-edited on an external system after being promoted can be fetched back and added as a resource, so the notebook's own synthesis would return as evidence; neither its bytes nor its extracted text then match the original, so the duplicate checks of CF-8 (same bytes, same text, several origins) cannot catch it. Recording the primary copy's identity, which a document library's item id keeps stable across edits, renames and moves, lets `add` refuse the loop at its source instead of relying on a check that cannot see it | Not built; agreed with the operator at the N checkpoint (2026-12-07), to be tested in practice once a notebook holds a deck with a primary copy outside it. Recorded in `docs/Open-issues.md`, "Detecting (re)ingestion of partial duplicates" (status: tentative), which supersedes the collateral case of "Work products that live outside the notebook" (the draft case of that item stays open). Not covered: a partial duplicate with no recorded identity; similarity detection is not planned. Deferred by the operator on 2026-12-08 until non-text resources (PDF, PPTX, DOCX, ...) are handled better, as the Open issues item "Deck collateral with a primary copy (D80) waits for better handling of non-text resources" records. |
| D81 | NB-B4: fork and folder verbs. `ragnart init <name> --dir <dir> --from <notebook>` forks a notebook: a new id, the resources copied byte-identical with their provenance (origins kept), the settings and tags; drafts and collateral only with `--with-drafts` and `--with-collateral`; the inbox and `.claude/` are never copied. The fork's copies are re-indexed under the new id. Labels carry into a fork with their counters, so the fork's own new resources number after the highest copied label. A label survives a rename: a removed and an added file of one commit with the same content hash (exact bytes) keep the label, and `ragnart mv <file>` needs no logic of its own for this. There is no `repair` verb: the first `commit` in a moved folder re-registers it, `mv` is move plus that commit plus NB-2's locator rewrite, and NB-1's tombstone covers the gap in between. The CLI never touches `~/.claude`: `mv` carries `<notebook>/.claude/` inside the moved folder, a fork does not copy it (the hook writes it at the fork's first session), and for the harness's project memory the CLI prints the hand step, which the skill may perform after asking the operator. LF-7 (D2b): `mv` of the notebook folder also takes `--name <new>`, a rename in place or with a move, which rewrites only the `name` key of `project.toml` and republishes the record, with a 409 put back and the move undone; a `dst` inside the folder moves in one commit through a temporary sibling, creating the missing parents; the hand step is printed only when the memory folder exists, else `no project memory found for <old path>`. A move refuses while the notebook holds a change outside the move, unless `--commit-all`, and a folder move or rename with no such change commits publish-only (D98). Every citation in an answer, a draft or a notebook tool is relative (`resources/<file>` from the notebook root, `../resources/<file>` from `drafts/` or `collateral/`); none is an absolute path. NB-13 (`ragnart mv` across sources) is out of NB-B4, watched until a second source holds notebooks. NB-12 splits: `init --from`, `mv`, `rm` and `fsck` stay in NB-B4; `capture`, `drop`, `note` and `gc` move to NB-B7; `expect` and `calibrate` move to NB-B9; `grant`, `revoke` and `transfer` move to CF-5 | The operator's want was a throwaway exploration of a notebook's material without changing it; a copy of the folder keeps the original's id, so it is never published and its files are never crawled (§4.5 "Copies"), and a fork therefore needs its own id. Carrying labels keeps a citation in copied collateral pointing at the same material after a fork. A rename losing its label broke a citation in other collateral to the old label; keeping the label by content hash costs `mv` nothing beyond what a move already does. A repair verb duplicated what a plain commit already does once a folder is found again. The harness's project memory and absolute paths are tied to a path, which a fork, move or rename changes, so the CLI states the fact rather than silently copying stale state, and citations written relatively survive every one of these operations without a repair step | Built in batch NB-B4 (2026-12-08, `b7c8466`): `init --from` (`<notebook>` a path or a local name; the fork copies the files commit lists, honouring `.ragignore`, with the settings and tags including `scope`, the labels and counters, and commits under its new id); a file renamed within its content folder keeps its label in place (same folder, same bytes, one-to-one; the old key is deleted by the existing sweep); `ragnart mv` of a file or of the notebook folder (EXDEV refused; NB-13 out), with the project-memory hand step; `ragnart rm` (appends `/<name>` to the `.ragignore` beside the file, never deletes); `ragnart fsck`, report-only, six checks, exit 1 on findings. Closes "A label is not kept across a rename", "Forking a notebook: a throwaway exploration of a notebook's material" and "A notebook's harness project memory and absolute paths do not follow a rename, move or copy". LF-7 (lf-batch-2, `7d307f5`): `mv --name` and the move into a child of the folder, both built in `ragnart/notebook.py` (`mv`, `_relocate_notebook`, `_rewrite_project_name`); tests `tests/test_notebook_mv.py`, `tests/test_cli_mv_rm_fsck.py` |
| D82 | CF-8, widened to "updates and duplicates". Re-adding or sharing a resource is decided by three kinds of match, not one: same bytes (the existing content-hash check), same extracted text (a format change that does not change what was read), and several origins recorded for one resource (several URIs legitimately naming the same item, accepted rather than refused). Evidence from the pilot: four resources shared one mail-message URI (quoted mails in a thread), accepted without comment. The CF-6 fix (origin dropped on an `add --origin` of a same-bytes file) is CF-8's first slice | "Updates and duplicates by uri" as first scoped it covered only matching by the URI string; the pilot showed the same content legitimately reached under more than one URI, and a format change (the same text re-exported) is also not a new item. Widening the match criteria before CF-8 is built avoids a second widening once it is, and settles what CF-6's own fix must already do | Widened scope decided (2026-12-07); the remaining question (whether `add --origin` of a URI the notebook already holds replaces in place or is refused) is settled by D84: it is updated in place. Built in NB-B7 with CF-8 (2026-12-08, `7c0042f`) |
| D83 | NB-4 and NB-5 (references to sessions, ragnart projects and items of another registry) are dropped, not deferred. Membership is by location (D77): a session run in a notebook's folder is in that folder, and other sessions, notebooks and registries are reached by search (`search @<registry>`, `ask --notebook`, open grounding) or copied by `add` and `add --origin`. The reserved `project.toml` key `scope` holds extra scope terms (D12 grammar: a string, or a list of strings), which the skill unions with the notebook's own `name:<name>` term on its strict ask. It is set by hand, applies on the notebook's own registry only, and is not transitive. `ragnart where` prints it as the `scope:` line; a value that is neither a term nor a list of terms is refused | Without a reference kind, nothing has to be resolved, stored or dropped, and the searches the operator already runs reach the same material: a term for another session or notebook is one `--scope` away, and nothing is copied or stored. A scope term is a search filter that the operator types or sets, so it needs no new rule of access or ingestion | The table `project_references` stays, empty and unused: removing it needs a migration. No `.reference` file is written or read, and no `session_id` index exists: `session_id` is carried on the payload (`ragnart/schema.py`). The notebook logic validates the `scope` key, so an invalid value is refused where it is read and never tombstones a project on the scanner side. A term the registry refuses is reported by the search (HTTP 422) |
| D84 | NB-B7 with CF-8: the outcomes of `add`, several origins, the inbox. (1) `add` reports one of `indexed`, `already present`, `origin added`, `updated`, `refused`; `origin recorded` is retired. (2) A copy has several origins, `origins`, the first recorded being the primary; `origin` mirrors it. `add --primary` promotes an origin, new or recorded; a URI added to a path, draft or note primary takes over as primary. (3) Matching, in order: the same URI (a map from URI to label, built from the provenance files at add time); the same bytes; for `.md`, `.markdown` and `.txt` only, the same normalised text (UTF-8, universal newlines, trailing whitespace and trailing blank lines dropped, and a leading capture front-matter block made only of `title`, `url` and `fetched_at` dropped). A binary matches by its bytes only. (4) The same URI is compared the same way (for a composite origin, D97(d): its full form with the connector prefix, its host casefolded when its inner scheme is http or https): the same normalised text (bytes for a binary) is `already present` and nothing is replaced; different content is `updated`: the file's bytes are replaced in place, atomically, under its existing label, and the next commit re-uploads it. (5) A capture reserves no label: its provenance is its inbox sidecar until it is kept. (6) `gc` runs at every commit and as its own verb. A label is never reused: a restore takes a fresh one | Several URIs legitimately name one item: the pilot's mail thread had four resources under one URI (D82). An in-place update keeps the label that citations name while the bytes change, and D79 marks the citing collateral stale. Normalised text covers a format change that does not change the text; it is limited to text files, since a binary's text is not extracted at add time and the byte match is exact. A captured page that expires unkept would otherwise spend a label the operator never saw | Stated limitation: a binary re-exported with new bytes is a new resource, not matched by text. A front matter whose keys are all capture keys (`title`, `url`, `fetched_at`; for example a hand-written file with only `title:`) is left out of the text comparison. An `updated` file keeps its label, so a citation of its old bytes is stale until the next answer. A format 1 provenance file reads as one origin. A primary change with unchanged bytes is not re-uploaded, so the registry's chunks keep the old primary's origin until the file's next upload (`docs/Open-issues.md`, "A resource's chunks carry the origin of its last upload"). Built in NB-B7 with CF-8 (2026-12-08, `7c0042f`) |
| D85 | CF-9: the matching and update rules of `add`, orphan restore, `where --json`, and the pages route. It amends D82 and D84 by statement only; their text stands as written. (1) Text matching (`.md`, `.markdown`, `.txt`) ignores a leading front-matter block whatever its keys: a block whose first line is `---`, closed by a later `---` line with at least one line between them, is dropped with the blank lines after it. This replaces the key list of D84 (3). The stored file and the index are unchanged. (2) URI identity follows RFC 3986, section on case normalisation. The scheme is compared case-insensitively, always. The host is compared case-insensitively for http and https only. The path, query and fragment, and the authority of any other scheme, are case-sensitive. A URI is stored and shown as given. Core never takes two paths that differ only in case to be one item: a file whose name differs from an existing file's only in case is refused, naming the existing file as it is on disk and its label, when no existing resource already matches the new file by URI, bytes or normalised text; a file that does match one is `already present` under that resource's label. (3) A same-URI update whose new file has a different extension from the resource's current file is written under its own name, the old file is removed in the same commit, and the label, origins and provenance are kept; another item holding the new path refuses it. A same-extension update is still in place, as D84 (4) says. Every `updated` refreshes the time of this read on the matched origin (accessed_at for an external origin, fetched_at for a page); added_at is kept. (4) An orphan provenance entry (no index item under its label, and either no file at its recorded path or an index item with another label holding that path) is restored by `add` of its origin, under its own label, as `updated`, with the reason `restored <label> from its provenance; its file was missing at <path>`. `status` and `fsck` print a hint: `re-add from <uri> to restore`, or `the provenance entry can be removed by hand` when the entry has no origin. An orphan whose recorded path another label now holds is not restored, and `status` and `fsck` keep reporting it. (5) `ragnart where --json` prints one object with the keys notebook, folder, index_registry, scope (a list), host_registry and grounding; the labelled lines are unchanged. (6) The public skill adds a page only through `ragnart capture <url>` and then `ragnart add inbox/<name>`; the harness's web fetch is never the source of a resource. (7) Citation targets parse as CommonMark (angle form, balanced parentheses, percent-encoding): the format check of D69 reads a target so, and compares it after percent-decoding. A path with spaces or parentheses is cited in the angle form, and the check's suggested fix uses that form for it. | Rule (2): http and https hosts are DNS names, which are case-insensitive, so lowercasing them is the standard's own rule. In the authority of any other scheme, a source system writes an opaque id, whose case is part of its identity; lowercasing it would merge two items. The same reason forbids guessing from case in a path: the file system's case rules differ by host, and the notebook's tools decide the match by a URI they hold. Rule (3): a file of another type under the old name would keep a lie about its contents, and keeping the label keeps the citations of the resource. Rule (1): front matter is transient metadata, not content, whatever the file's author wrote in it. Rule (5): the `search --json` form, so a machine reader does not re-split the text lines. Rule (6): the fetch tool's output is a model's summary of a page, not the page. | Built in CF-9 (2026-12-09, `0fed80d`). Drafts and collateral that cite a type-changed resource's old path get the existing D79 stale flag; nothing is rewritten. A URI that differs from another only in the case of its path is a different URI: it matches by its bytes or is added as a new item. |
| D86 | S1, picture chunks (protocol p2 = p1 plus picture chunks). Pictures of PDF, DOCX and PPTX items, and standalone png, jpg and jpeg files where a registry's configuration admits them, are OCR'd and described; each kept picture is a chunk with `chunk_kind` picture, `generated`, `description_model` and its real page or slide. Text chunks are byte-identical to p1. The description model (granite-vision-5.0 4B, Q4_K_M) and its settings are pinned in code, and a registry refuses an `image_description` section that names anything but its server URL. This amends D50 for the description model. A version declares the file types it changes, and re-submission touches only those; an older item of another type keeps its older stamp, which is equivalent for it | A description in words lets a search on what an image shows find it, with the OCR text indexed alongside. Pinning the model in code keeps it equal on every registry, as D50 does for the embedding model | A change of picture extraction or admission is a parsing change, applied per item as sources re-submit (D30). A change of description model is a new pipeline version. Points written as p2 stay on a rollback. Notebook resources follow D30 through the manual procedure in plan §6 ("Migrating notebook resources to a new pipeline version") |
| D87 | p3, `.html` through docling (protocol p3 = p2 plus `.html` parsed by docling's HTML converter). The converter is built by one builder, `build_html_converter()`, shared with web capture, so a captured page and an ingested `.html` file of the same content parse the same way. Changed file types: `html` only. No picture is extracted, classified or described from HTML. The model is bge-m3, unchanged. `.html` keeps the text-like admission checks (size cap on the raw bytes, NUL sniff, U+FFFD ratio); a docling failure fails the file, with no raw read. The docling sub-packages (docling-core, docling-ibm-models, docling-parse) are pinned exactly next to docling, so every registry runs the same parsing engines | One parser for HTML on every path, so a captured page and an ingested file agree. Pinning the engines keeps parsing output independent of install time, as D86 pins its description model | A change of HTML parsing is a parsing change, applied per item as sources re-submit (D30). Points written as p2 for `.html` stay on a rollback. Notebook resources follow the manual procedure in plan §6 ("Migrating notebook resources to a new pipeline version") |
| D88 | Big-file intake, a workflow inside pipeline p3: no new pipeline version, no changed file types, no re-submission. Every docling conversion (pdf, docx, pptx, images, html) runs in a supervised child process, spawned on every host; the intake worker never converts itself. A parent-side sampler keeps the sum of the children's resident memory (each child with its descendants) under `rag.conversion.memory_fraction` (0.8) of host memory, and stops the largest child above it. A per-attempt timeout (`rag.conversion.timeout_s`, 3600) is a second resource limit. A memory error wrapped by docling's own wrapper error (`RuntimeError: Pipeline <name> failed`, raised for any exception in its document build, assembly or enrichment) is a resource failure. Any other such wrapper error is retried once in a fresh child and then fails the item as an ordinary failure, never split for: halving helps only a job that is too big. The child reports the root cause behind the wrapper and writes its traceback to the service log. Each child compiles into its own torch cache, removed when the child is retired, so a child stopped while compiling cannot leave a truncated kernel that fails later conversions. A resource failure on a type with a splitter (pdf and pptx, through docling page ranges) starts sequential halving of page windows: the whole document is tried first, the window halves on each failure, it never grows back, and the floor is `rag.conversion.split_min_pages` (10). The windows are joined and exported once and chunked once; picture numbering and the picture-description state carry across the windows of one item. An item that still fails, or whose type has no splitter, is unprocessable: status `failed` with the error `unprocessable: ...`, one ERROR log line with the key and every attempt, and a line in the intake run summary. It is final until the file changes: the NAS poll marks it `ignored` (an mtime change re-pends it), and the endpoint re-sends it only on a content-hash change. Old points are deleted only on a final outcome: a success after its upsert, keeping the new ids; an ignored or an unprocessable item. A transient failure deletes nothing: a timeout or a dropped connection to Ollama or Qdrant puts the request back to `received` once (`interrupted_count` up by one), and a failure with an empty message is recorded by its exception type. A request interrupted twice while processing is unprocessable (`unprocessable: interrupted twice`); store migration 10 counts the interruptions. A docling process does not give its memory back between documents, so a child is recycled after a job when its resident memory exceeds the lower of 25% of the budget and twice its size after its first job, and always after a window job or a resource failure | A single conversion's memory is a model baseline plus a per-page cost that varies by document and by run, so it is not predicted from the page count: the whole document is tried, and the code adapts only on a resource failure. Process exit is the only reliable way to return memory. Enforcement from the parent behaves the same on Linux and macOS, and the budget measures the children, so the parent holds no docling memory | Split output may differ slightly from a whole conversion at the window seams (a paragraph across a boundary is split in two) and between hosts with different budgets; both are accepted as p3. Search can briefly see old and new points of an item during the swap. The finality above covers the endpoint and NAS senders only |
| D89 | A `.url` file (a Windows internet shortcut) is an ordinary crawled file of type `url`, admitted where a registry's configuration lists `.url` in `rag.scanner.include_extensions`. Its parser reads the target from the `URL=` key of the `[InternetShortcut]` section (an http or https URL with a host; any other value is an unreadable shortcut, ignored with the reason). The target is claimed by a connector before anything is fetched (D91): the first declared connector of the top-level `connectors` list of the configuration whose `hosts` glob matches the target's host (http and https) or whose `schemes` contain its scheme, else the built-in web connector, when one of the `hosts` of its `web_connector` key matches (every host by default) and none of its `exclude_hosts` matches. A target that nothing claims is an unsupported item type and is never fetched. A fetcher is a callable `fetch(uri, dest_dir)` that returns a `FetchedItem` (its canonical URI and its parts, each written into `dest_dir`); it runs in the registry's own process under `rag.conversion.fetch_timeout_s`. Each part is parsed by the parser for its own file type, as a leaf. The item stays keyed by the `.url` file's path, and the intake writes `origin_uri` (the item's canonical URI), `origin_title` (the first parsed part's title) and `origin_at` into its payload. The target is fetched only when the `.url` file changes, as for any file. A failed fetch ends by its kind. A transient one (`FetchTransientError`, or a timeout) is requeued once (D88), then fails the item with the reason. A target that is gone (`ItemGone`: HTTP 404 or 410, a host name that does not exist), denied (`ItemAccessDenied`: HTTP 401 or 403), unclaimed, of an unsupported media type (`UnsupportedTypeError`), or refused by its fetcher as a link form it does not support (a `ValueError`) ends the item `ignored` with the reason, and so does a shortcut that cannot be read; its points are deleted, and the item is not fetched again until the `.url` file changes. Any other permanent failure ends the item `failed` with the reason. A part that cannot be parsed is skipped and recorded, and the item fails only when no part parses. Nothing falls back to the shortcut's text. `xlsx` is a docling type, so spreadsheets parse to Markdown tables. The optional `mcp` extra of the package serves fetchers that call MCP servers. No pipeline version is bumped and nothing is re-submitted, as for any added file type | A link stored in a registry is searchable where the shortcut lives, without a notebook or a session. The file keeps its path as identity, the target's canonical identity is recorded as `origin_uri`, and the parsing rules sit in one parser, as for every file type. Fetchers chosen by the connector that claims the target keep the public code free of any employer, service or tool, and let an instance supply fetchers for a document store that needs authentication; the fetcher's code and its credentials stay in the instance. The alternatives were: pending-link items resolved later by a skill in a session (a `.url` is a file, and its semantics belong to a parser); a registry-level connector or route for URI-keyed bytes (not needed for a `.url`; the registry-level route is D90 and D91); a dedicated notebook as the home of link targets (registries and notebooks are orthogonal); scheduled re-fetch of targets (a re-parse only on a change, as for any file); a fallback to the shortcut's text on a failed fetch (the failure is an ordinary parse failure) | The fetch is in the parent, before any conversion, and each part is converted on the supervised path of its type, so a large `pdf` or `pptx` part is split into page windows on a resource failure, as a local file is (D88, D91). Text parts (`txt`, `md`, `csv`, `json`, `yaml`, `yml`, `xml`) pass the text-like size, NUL and U+FFFD checks of §5.2 as the parts of any item do, and the printable-ratio gate applies to the item's text. The fetcher is instance configuration, so the parse is the same on every registry. A fetcher is code run by the registry, so an instance's fetcher is reviewed as the instance's code. The contract of a fetcher is the `fetch` of a declared connector (D90, D91) |
| D90 | Connectors define core's identity of an item. A connector owns the URI schemes of its items (their keys), the payload its items reach the registry in (bytes or text) and their lifecycle: `crawled` (the sync reads the source and reconciles it) or `submitted` (sent by URI, kept until an explicit delete). The built-in connectors are filesystem, claude_code and opencode (crawled) and web (submitted, http and https, fetched through `ragnart/capture.py`, for the hosts of its `web_connector` key less its `exclude_hosts`, by default every host). An instance adds connectors in the top-level `connectors` list of its registry configuration (type, schemes, hosts, fetcher; bytes; submitted), and its client card declares the same list for the fetches a client runs. A submitted source is a store-only endpoint source, authenticated as any endpoint source is, and is not in the catalogue, which refuses submitted types. Registries and notebooks are orthogonal. Registry-level `ragnart add --origin <uri> [file]` and `ragnart remove --origin <uri>` run outside a notebook and submit to a registry of the client card (`--registry`, else the card's sole registry): with a file, the bytes are sent keyed by the URI; without one, the connector that claims the URI (D91) fetches the item on the client and it is keyed by the canonical URI its fetch returns. A declared connector with hosts only owns no scheme, so it cannot key an item and is refused. (Amended by D102: a declared connector owns its composites `<type>+http`, `<type>+https` and `<type>+file` from its type, so a hosts-only one keys its items by them; a registry-level add is refused after its one fetch when the fetch returns a key another connector owns.) The card holds, per registry, `connectors`, `ingest_url` and `submit` (the endpoint source and its secret for each connector type). The notebook add is the same route plus a project and a local copy. The external origins a notebook accepts (D73, D74) are the configured `external_origins.schemes` with the schemes of the declared connectors. A submitted item is keyed by its URI (D72; the origin of an external item is the composite form of D97, `<connector>+<url>`), stored with `source_type` `external` and `origin_uri` equal to its key, never moved (`change-key` is refused for it), and never reconciled, except that a `.url` resource's target is checked at each full commit (D92). A citation's target is the item's locator (D78): the local copy for a notebook resource, the path for a file, and the origin URI for a submitted item, which has no local copy | Core defines an item's identity, payload and lifecycle, so a mail, a chat message or a document can be held by URI without a notebook, and every registry admits it the same way. Each instance supplies only its connector's fetcher and credentials (D89). Registry-level submission reuses the endpoint source and its secret, so no authentication model is added. Rejected: a route per system (each would need its own API and authentication); a notebook as the only home of an external item (the notebook is one project and one local copy, not the identity of the item) | Built: `ragnart/connectors.py` (the connector fields and the built-in connectors), `ragnart/connector_decl.py` (declared and submitted connectors), `ragnart/url_fetch.py` (the claim by host or scheme, D91), `ragnart/catalogue.py` (refusal of submitted types), `ragnart/ingest_api.py` (key and origin checks; `change-key` refused), `ragnart/cli.py` and `ragnart/client_card.py` (registry-level add and remove), `utils/rag_source_register.py` (submitted sources). No store migration: the store's `sources.connector` column takes any registered type. The notebook add's origin rules are unchanged apart from the declared schemes. (Amended by D100: every origin is fetched on the client by the connector that claims it, through `ragnart/origin_fetch.py`; the built-in `file` connector joins the built-in connectors. The statement in D92 that no fetch runs in the CLI is out of date: the registry-level add in `ragnart/cli.py` fetches on the client, and `add --non-cached` and `commit --refresh` use the same path. The registry still fetches the `.url` files it crawls, until D100 point 5.) |
| D91 | A `.url` file is a pointer, and the URL chooses its connector before any fetch. A connector claims a URI in this order: the declared connectors of the configuration (`connectors`, ragnart/connector_decl.py) by host glob for an http or https URI and by scheme for any other URI, then the built-in web connector by the hosts of its `web_connector` key (default: every host), less the hosts of its `exclude_hosts` key, which the web connector never claims. (Amended by D100: after the declared connectors and the web connector, the built-in `file` connector claims a bare `file://` URI whose host is empty or `localhost`; a declared connector may not use the scheme `file`.) A URI that nothing claims is an unsupported item type and is never fetched. The claim takes plain http and https URLs for a `.url` target and a `--url` link (D97(i)); the composite form of D97 is claimed by the scheme the connector declares for it (`slack+https`). (Amended by D102: the connector claims the composite form by the scheme it owns from its type, `<type>+https`, and declares none for it.) A part's file type chooses its parser: a part with no parser is skipped and recorded in `skipped_parts` with its reason. The connector fetches the item once and returns `FetchedItem(uri, parts)`: `uri` is the item's canonical URI, and `parts` are what the item consists of, each with its file type, its part URI and its title (a mail body and its attachments, a message and its files, a folder's tree). The connector decides the parts. Core parses each part as a leaf and never dispatches a part to a connector again (depth one). The item has one key: the `.url` file's path for a crawled shortcut, and the canonical URI for a registry-level add, which sends one part as one file (`POST /v1/upsert/bytes`) or several parts together (`POST /v1/upsert/parts`, submitted-connector sources only). Each chunk carries `part_uri`, `part_title` and `part_index`, and the item's `skipped_parts` where it has some, and search returns them. The fetch runs in the parent before any conversion, under `rag.conversion.fetch_timeout_s` (300), into a temporary folder removed on every path; each part is then converted on the supervised path of its type (D88). The caps are per item as a whole: `rag.admission.max_parts_per_item` (50) and `rag.conversion.fetch_max_total_bytes` (200000000), read through `url_fetch.item_caps`. An item over a cap, or a listing that a connector refuses with `ItemTooLarge` before any download, is ignored with the reason. A connector's fetch that raises `ItemGone` (the target no longer exists) or `ItemAccessDenied` (the target refuses access) ignores the item, with the exception's text as the reason and, for `ItemAccessDenied`, the prefix `access denied: `; a `ValueError` from the fetcher (a link form it does not support) does the same. The web connector raises `ItemGone` for HTTP 404 and 410 and a host name that does not exist, and `ItemAccessDenied` for HTTP 401 and 403. The web fetch is one core function, `capture.fetch_item`, typed by the server's media type, with the URL's extension used only when the media type is missing or generic, and it sends `Accept-Encoding: gzip, deflate`, so its result is the same whether or not a brotli package is installed. The web connector and the notebook capture both use it, and the notebook keeps its own step, the conversion of a page to Markdown. A registry-level add needs a key, so a declared connector with hosts only, which owns no scheme, is refused by name before anything is fetched. (Amended by D102: that refusal is withdrawn: such a connector owns its composites, and the key its fetch returns is checked after the one fetch.) No pipeline version changes: this is a workflow inside p3, as D88 is, and nothing is re-submitted | A link is searchable where it is held. The URL chooses the connector, so a URI is never fetched by a connector that does not claim it, and no public fallback exists for an undeclared host. One connector owns a system's identity, fetch and parts, so the rules live once, and each part keeps the item's key, so a citation names the item and its part. Depth one keeps the parsing rules in one place. Rejected: child items with their own keys (a second, unlinked identity per part, and a deletion would need a tree); recursive unpacking (unbounded nesting, which no cap bounds); a public fallback for a host no connector claims (it would fetch what the instance has not declared); a connector chosen by media type (a media type does not say which system a URL belongs to); typing by the URL's extension alone (the server's media type is the truth, and the extension only the fallback) | Built: `ragnart/url_fetch.py` (the connector contract: `FetchedItem`, `Part`, `ItemTooLarge`, `ItemGone`, `ItemAccessDenied`, `item_caps`, the dispatcher), `ragnart/capture.py` (`fetch_item`, the media-type table, the extension fallback, the unsupported item type, `CaptureError.status`, `is_nxdomain`), `ragnart/connector_decl.py` (`web_connector`, `exclude_hosts`), `ragnart/ingest.py` (`_parse_connector_item`, `_parse_parts`, the part fields), `ragnart/ingest_api.py` (`POST /v1/upsert/parts`), `ragnart/parts_spool.py` (the spool folder and its manifest), `ragnart/intake_worker.py` (the multi-part request), `ragnart/cli.py` (the registry-level add by parts), `ragnart/notebook.py` (`capture_form`), `ragnart/search.py` and `ragnart/schema.py` (the part fields). A multi-part item is stored with file type `url`. No store migration |
| D92 | Drafts are items, and a target's time is an item's time. (a) A draft is a file of any type the registry supports (D86, D88), under `drafts/`, or a `.url` that points at a remote item (a remote draft). A draft is not indexed (D69(a)). A `.url` draft is never submitted to a registry, so the target check below never runs on it. (b) Target time is one concept for every item: a local file's modification time, or, for an item whose target is external, the target's own last-modified time (`target_modified_at`), its version tag where one exists (`target_version`, an ETag or a document library's change tag), and the time RAGNART last observed it (`observed_at`, internal). Core records these in `.ragnart/index.json`, for resources and drafts alike, under the commit lock. (c) Two observation paths: a connector reports `modified_at` and `version` on its fetched item (D91); the trusted verb `ragnart observe <path> --modified-at T [--version V]` records what the harness read over MCP, with the trust of `add --origin`'s `accessed_at`. (d) A `.url` resource is submitted by a commit as any other file: when it is new, changed, or missing from the registry, or pending or failed, and a refused one only when its pointer changes. `commit --refresh` (a whole-folder commit) also resubmits every `.url` resource, so the registry checks each target again. A partial `commit` with `only`, and `add`, never refresh. The registry, not the client, compares the fetched target's `modified_at` and `version`, or, when neither is reported, the hash of the fetched content, with what it stored for that key. (Amended by D100: the code compares the target hash only; `modified_at` and `version` are recorded and not compared.) A different target URI is always a change. An unchanged target keeps the outcome `completed` and its result carries `changed: false`: the registry neither re-chunks nor re-embeds the item, and the client moves `resources_changed_at` only for a change. A changed target is indexed in the usual way and its result carries `changed: true`. A client facing a registry that sends no `changed` field treats the item as changed. (e) Precedence: the result of a commit that submits a `.url` resource whose target a connector claims is the authoritative writer of its three target fields; the fields of a `.url` that no commit submits keep their last observed values. `observe` on such an item is transient until the next commit that submits it. `observe` is the only writer for a resource with an external origin and no `.url` (its target read by the harness), and for every `.url` draft. (f) Promote accepts any type. A Markdown draft keeps its `ragnart_label` front matter; any other type is copied byte for byte, with its label in the provenance and index only (D69(h)). (g) Decision E: citation links, the format check, cited labels, coverage and collateral staleness apply only to Markdown (`.md`, `.markdown`), the files Claude Code reads natively. A non-Markdown collateral item is shown with its staleness as "not tracked" and its text not shown. This amends D69(b)(c) and D90's "never reconciled" clause, and cross-references D72–D74, D80, D86 and D91. (h) A commit drops a draft's target-time record in `index["drafts"]` whose file is gone, and `ragnart fsck` reports such a record until then. A draft renamed within `drafts/` (`ragnart mv`) keeps its record under its new path, with no commit. (i) A completed item takes the registry's `chunk_count` into its index item, and an empty completion is `indexed` with `chunk_count` 0: a `.url` whose target yields no text (for example a page rendered by script) has no points, so the registry's item count leaves it out. `ragnart fsck` check 6 counts an indexed item unless its `chunk_count` is 0; a missing or null `chunk_count` counts as before. `ragnart status` shows such an item as `indexed (empty: no text was extracted)`. | Core cannot tell a changed target from an unchanged one without asking the source, and the registry holds the stored state of each key, so the registry compares and the client only records the answer. A re-check fetches each target on the registry host, so it is an explicit refresh and not part of every commit. A target's own time is the time a reader cares about; a pointer's mtime moves with the pointer, not the target. A harness-only target has no connector to ask, so it is recorded by `observe`. Rejected: a new `unchanged` outcome (an older client treats an unknown status as pending for good); a fetch in the CLI (the CLI loads no connectors, D90); a pointer's mtime as a draft's time; a sidecar file for the status line (index.json keeps one writer); Markdown rendering of an Office draft on promote (it loses the original's form); a target check on a `.url` draft (a draft is never submitted, so no registry holds its state) | Built (CF-10, `docs/Implementation-plan.md` §6): `67c7250` (A: the decision and its amendments of D69 and D90), `6b0482c` (B: the target fields and the drafts map in `ragnart/notebook.py`, `observe` in `ragnart/cli.py`, the target time in `ragnart/capture.py` and `ragnart/url_fetch.py`), `b5842c9` (C, registry: the target check and the unchanged result in `ragnart/ingest.py`, `ragnart/intake_worker.py`, `ragnart/ingest_api.py`, `ragnart/schema.py`; migration 11 in `ragnart/store.py`, applied when the registry's store opens), `27c15a3` (C, client: `.url` resubmission and the recorded target fields in `ragnart/notebook.py`), `b3210ab` (D: promote of any type and the Markdown-only checks in `ragnart/notebook.py`; the type lists in `ragnart/schema.py`), `d0627d9` (E: the Resources and Drafts rows in `skills/ragnart/statusline/ragnart-statusline.sh`), `dfb81ca` (F: `skills/ragnart/SKILL.md`, `docs/RAGNART-workflows.md`), lf-batch-1 (`9537309`): (h) in `ragnart/notebook.py` (`_prune_drafts`, `_move_draft`, the fsck finding); lf-batch-7 (`31b179c`): (i) in `ragnart/notebook.py` (`_record_status`, `_counts_as_registry_item` for fsck check 6, the status rows) and `ragnart/cli.py` (the status row text); lf-29: (d) and (e) in `ragnart/notebook.py` (`commit`, `_commit_locked`, `_plan_submissions`) and `ragnart/cli.py` (the `commit --refresh` flag) |
| D93 | Connector capabilities: a connector on this host enables operations on the item types it handles. (a) The operations are `read`, `edit`, `live_edit`, `render`, `fetch` and `observe`; `cite` is reserved for a later capability. `fetch` is never declared: it is the fetcher of the connector that claims the item (D91). `observe` is available for a URI as `ragnart observe` (harness-reported), unless the card gives its own provider for that connector and type. (b) A capability is one entry of a `capabilities` list on a connector entry of the client card (`~/.ragnart/client.yaml`): `operation`, `types` (item types from `schema.CAPABILITY_TYPES`, each listed once), `provider` (exactly one of `mcp: <name>` with an optional `tool: <name>`, `skill: <name>`, or `cli: <command>`), and an optional `notes` for prose the skill follows. A declared connector takes it on its entry under `connectors`. A capability-only entry is `type` and `capabilities`, with no `schemes`, `hosts`, `fetcher` or `item_type`: it enables the operations of a connector of any type, a built-in one (filesystem, web, and the other built-in types) or one the configuration or the card declares; it never declares a connector, so it never claims an item or is submitted. A type listed twice as capability-only is refused, and so is a type that is both a full entry and a capability-only entry on the same card (the capabilities go on the full entry). A registry configuration refuses the key. Markdown and text (`URL_TARGET_TEXT_TYPES`) and a local file with no extension need no entry: the harness's native tools enable every operation on them, the same model as a declared connector enabling one, so listing one of those types is refused at load. (c) `ragnart capabilities <path|uri> [--json]` resolves one item (a local file, a `.url` file's target, or a URI) to its connector and item type, and reports each operation as available with the detail that says by what, or as not available on this host. Providers are checked on this host: a `cli` provider by its command on PATH, a `skill` provider by a folder of that name holding a `SKILL.md`, in this host's skill folders (`~/.claude/skills` or `~/.config/opencode/skills` at up to three levels below, or `~/.claude/plugins` as a `skills/<name>` folder at up to six levels); a skill not found there is reported as not found in this host's skill folders, an `mcp` provider not at all, reported available with the detail that its registration is the session's to see. The verb reads the configuration only when one resolves (`--config`, `RAGNART_CONFIG`, or the pointer file): with none,
the client card alone declares the connectors, and with no card, only the native tools and the web connector's default
hosts apply. A connector's `item_type` hook (optional on a declared entry, in the configuration and in the card) gives the
type of the items it claims, as §4.7 sets out; an item neither the hook nor the path types is of unknown type. (d) An operation nothing enables is reported as not available on this host, with the reason. Exit 1, with `ragnart: refused: …`, is reserved for an input that is neither an existing file nor a URI, and for a URI that no connector claims (`unsupported item type: no connector claims <uri>`, D89, D91). (e) The skill runs `ragnart capabilities` before it works on a non-Markdown item, and follows the text logic for each operation available; the logic for an operation that is not available is not run, and the operator is told. Core holds no Office or instance-tool logic. (f) Examples of providers, freely available tools only, are in §4.7 and in `example/client/client.yaml.example` as commented lines that are never active. This is the no-capability case of D92(g): an operation nothing enables is reported, not refused. Cross-references D90, D91, D92. | Operations on an item differ by the item's type and by the host's tools, and the registry engines must stay pinned for identical indexing (D86, D87), so the session's tools are chosen per host by the connector that owns the item. A connector is the owner that already defines an item's identity (D90), so it is the natural place to say what this host can do with its items. Markdown and text need no entry because the harness already enables every operation on them, which makes a declared entry the same model, not an exception. Rejected: a free-form add-on file as the table (not resolvable per item, not checkable); a separate capabilities file (a second list of connectors); naming an Office or instance tool in core (D76, public-repo rule); Office-specific logic in core; a path-prefix claim for synced folders (deferred, `docs/Open-issues.md`) | Built (CF-11, `docs/Implementation-plan.md` §6). Built: `7b2c2ae`. Hot fix (the configuration's connectors, the `item_type` hook, the unknown type, observe for a resource with a recorded origin; `docs/v0--Implementation-log.md`): ``a31d858``. Files: `ragnart/schema.py` (`CAPABILITY_TYPES`), `ragnart/connector_decl.py` (`Capability`, the entry validator, `allow_capabilities`, the built-in capability-only entries, the `item_type` key), `ragnart/url_fetch.py` (`claim_connector_type`, `claimant_among`, `web_claims`), `ragnart/client_card.py` (`ClientSubmission.capabilities`), `ragnart/capability_resolve.py` (new: resolution, the merged declarations, the item type hook, and the provider checks), `ragnart/notebook.py` (`observable_resource_origin`), `ragnart/cli.py` (`cmd_capabilities`, `_capability_configuration`, `_capability_submission`), `ragnart/connectors.py` (`Connector.traits`, element 6 of the contract, §4.7), `docs/RAGNART-design.md` §4.7, `skills/ragnart/SKILL.md`, `example/client/client.yaml.example`, `example/registry/ragnart.yaml.example`, `example/client/README.md`, `docs/RAGNART-workflows.md` |
| D94 | `ragnart add --url <link>` writes a link as a notebook resource. (a) Inside a notebook, `add --url <link>` writes `resources/<name>.url`, the `[InternetShortcut]` file with `URL=<link>`, and adds it through the normal add, so it is matched, named, committed and checked like any file. Its origin is the external origin of the link: kind `external`, `uri` the link, `accessed_at` the time of the add or `--accessed-at`, and `title` from `--title`. It is exclusive with a path, `--origin` and `--page-url`; `--parent` does not go with it. The file name is `--name <file>.url` when given (a plain name, no path separator), else derived from `--title` or the link's last path segment, else its host: every run of characters outside `A-Za-z0-9._-` becomes one `-`, and `.url` is appended. (b) The link must be an http or https URL with a host, and the claim check is the registry's own check at commit: `url_fetch.claim_connector_type` on the registry configuration alone, with no client card. A link no connector claims is refused as `unsupported item type: no connector claims <link>` and nothing is written. (c) A name in use is never replaced: a different link under it is refused by the file-clash check of `add` (the existing label is named); the same link and bytes again is `already present`. (d) Outside a notebook `--url` is a usage error naming `add --origin <uri>`, the registry-level route of D90. Refusals print `ragnart: refused: ...` with exit 1, and usage errors exit 2, as for the rest of `add`. Cross-references D73, D89, D90, D92(d). (Amended by D100: `--url` is unchanged, and the registry still fetches the `.url` it writes (point 5, next session). A non-cached origin is a `resources/<name>.ptr` pointer written by `add --non-cached`, not a `.url`.) | Without a sanctioned route, each session would write its own `.url` files under `resources/`: no claim check, no provenance, and a name each session chose. The claim check is commit's own, so a link `add` accepts is one the full-commit recheck (D92(d)) accepts too. Rejected: a hand-placed `.url` in `resources/` as the agent's route (no check, no provenance); the configuration merged with the client card for the claim (commit does not consult the card, so it would accept a link the recheck refuses); the registry-level `add --origin` without a file as the route (D90's notebook fetch is not built, `docs/Open-issues.md`) | Built: `504d7b9`. Files: `ragnart/url_fetch.py` (`is_shortcut_target`, `last_path_segment`), `ragnart/notebook.py` (`add`, `_check_add_arguments`, the `url` route), `ragnart/cli.py` (`cmd_add`, `_add_url`, `_url_resource_name`, the `--url` and `--name` flags), `tests/test_url_fetch.py`, `tests/test_notebook_add.py`, `tests/test_cli_add_url.py`, `docs/RAGNART-design.md` §7.3 and §14, `docs/RAGNART-workflows.md`, `skills/ragnart/SKILL.md`, `docs/Open-issues.md`, `docs/Implementation-plan.md` (CF-12), `docs/v0--Implementation-log.md` |
| D95 | Transient and system-metadata files are never material. (a) One built-in pattern list, `BUILTIN_IGNORE_PATTERNS` in `ragnart/ragignore.py`, in gitignore syntax: `~$*` (Word lock files), `._*` (AppleDouble companions), `.~lock.*#` (LibreOffice lock files), `.DS_Store`, `Thumbs.db`, `desktop.ini`. It is the lowest-precedence layer of `RagIgnoreMatcher`, below `config/ragignore` and every `.ragignore`, so a `!` line re-includes a matched file. (b) Applied by the crawl and by every notebook walker: `resources/`, `collateral/`, `drafts/` and `inbox/`; an add of a folder (a matched file is not copied, a matched folder is not entered); `add <file>` of a matched file, which is refused with the pattern named and nothing added. `status`, `commit`, `fsck`, `fork` (`--with-drafts`, `--with-collateral`), `mv`, `promote`, `inbox` and the status line never see such a file. The endpoint's walk takes the same layer, with `.git` as its own name. (c) The `.ragignore` beside a file in `collateral/` or `drafts/` applies to that folder's listing, as it does in `resources/` (amends D35). The inbox listing applies the built-in layer only. (d) The bash status-line lister holds the same six patterns, and a test checks that its list equals `BUILTIN_IGNORE_PATTERNS`. | A word lock or an AppleDouble companion is created by the operating system beside a real file. Indexed, it becomes a junk item, and it breaks the one-to-one rename rule of `commit`. A per-folder list would drift from the crawl's, so one list serves every walk. Rejected: an entry in the operator's global file only (a notebook folder never reads it, D35); a per-walk list. | lf-batch-1 (`9537309`): `ragnart/ragignore.py`, `ragnart/notebook.py` (`_walk_matched`, `_planned_copies`, `_list_draft_files`, `_collateral_files_on_disk`), `ragnart/inbox.py`, `ragnart/endpoint.py`, `skills/ragnart/statusline/ragnart-statusline.sh`; tests `tests/test_ragignore.py`, `tests/test_notebook_add.py`, `tests/test_statusline_builtin_patterns.py`, `tests/test_notebook_collateral_check.py`, `tests/test_notebook_mv.py` |
| D96 | One table of the file types the core knows, and the capability it describes kept apart from the registry's policy. (a) `FILE_TYPES` in `ragnart/schema.py` maps each known type to its parser kind (`docling`, `image`, `html`, `ipynb`, `jsonl`, `url`, `text`), whether its chunks are flat, and its media types. Every set and map of file types derives from it: `DOCLING_TYPES`, `IMAGE_TYPES`, `URL_TARGET_TYPES`, `CAPABILITY_TYPES`, `is_text_like_type`, `flat_chunked_types`, `media_type_map` and `extension_fallback_map`. Text is open-ended: a type the table does not list is read as text. (b) The registry's `rag.scanner.include_extensions` is its intake policy. The table is the core's capability. `load_config` requires the key, checks that each entry is a non-empty string beginning with a dot, and neither adds nor removes policy from it. (c) `GET /v1/info` keeps `accepted_file_types` (the policy) and adds `capability_file_types` (`sorted(FILE_TYPES)`, every known type) and `capability_text_open_ended: true`. (d) `ragnart types` shows, per type: the parser; whether this host's registry policy accepts it, from the configuration or from `/v1/info` of `--registry`, and `not known` when neither resolves; the connector whose capability entries name it, as `ragnart capabilities` merges config and card, else `none declared`; and the operations this host's capabilities enable. The connector column reads the entries as declared, a question kept in `docs/Open-issues.md`. (e) `tests/test_design_doc_file_types.py` checks that the §5.1 parsing table and the §4.7 capability table name only types of `FILE_TYPES`. | Five modules kept their own lists and drifted from one another. A registry's intake is a deliberate choice (D86, D88); what the core can parse is a fact about the code, so the two are shown side by side and not merged. Rejected: a policy default in the core (the policy is an instance's); a second table for the registry's `/v1/info` (it would drift from the parser). | lf-batch-1 (`9537309`): `ragnart/schema.py`, `ragnart/ingest.py`, `ragnart/ingest_api.py` (`/v1/info`), `ragnart/capture.py`, `ragnart/config.py`, `ragnart/cli.py` (`cmd_types`), `example/registry/ragnart.yaml.example`; tests `tests/test_schema_file_types.py`, `tests/test_cli_types.py`, `tests/test_design_doc_file_types.py`, `tests/test_ingest_api.py`, `tests/test_config.py` |
| D97 | Provenance is user-verifiable, and an external origin's URI is openable. (a) An external item's origin URI is the composite form `<connector>+<url>`: the connector's name (`[a-z0-9.-]+`), `+`, then an absolute URL whose scheme is `http`, `https` or `file` (`slack+https://…`, `aya+file:///…`). (Amended by D102: the connector part names the system that owns the item, the connector's type, and never the item's kind: a mail and a calendar event of one system share one connector, and the kind is in the URL path.) Its scheme is `<connector>+<inner scheme>`, so the whole is a valid RFC 3986 URI, whose host and path stay parseable for the host claims of D90. (b) Opening a URI strips up to and including its first `+`: `opened_url` rebuilds the URL from the URI's parts, and a URI without a connector prefix is opened as it is. A plain `http` or `https` origin (a web page, an internal wiki, a social profile) keeps its form: it is already an openable URL, and the web connector owns plain http and https (D90). (c) A composite origin, and a composite `--parent`, must carry an absolute URL after the connector (http or https with a host, or file with an absolute path); the refusal names the reason. A bare origin scheme is checked by the allowlist alone (D74), which lists the composite schemes too, and during the transition lists the old and the new schemes. A connector that claims composite origins names them in its `schemes`. (Amended by D102: a connector claims the composite origins of its type, `<type>+http`, `<type>+https` and `<type>+file`, and its `schemes` holds bare schemes only.) (d) The identity (D84) is the full URI as stored. The match form casefolds the host when the inner scheme is http or https, and never a file path (D85(2)). (e) `ragnart ls-files --links` prints the label, the path and the opened URL, tab separated; `--json` gives one object per line with `uri`, `url` and `origins`. A citation writes the opened URL after the link (D78); the identity is never written in a citation. (f) The origin verb, `ragnart origin <label> --add <uri> [--primary] [--parent <uri>] [--title] [--accessed-at]`, `--remove <uri>`, `--primary <uri>` (either may be a path origin's file URI) or `--update <uri> [--title] [--parent] [--accessed-at]`, changes one origin of a resource in its provenance file, under the commit lock. `--parent` is checked as an add's `--parent` is. `--update` sets the given fields on a recorded external origin and changes nothing else: its URI stays, and it needs at least one field and a URI that is recorded. A resource that records no origin takes its first origin with `--add`, written in the add format (LF-16). It writes no file but the provenance, copies nothing and runs no commit, works on an orphan provenance entry without restoring it, and never removes the last origin. (g) fsck check 7 reports every external origin of every resource that is not openable: a bare origin scheme that is not http, https or file is in the old form (fix `ragnart migrate-origins`), and a composite origin with an invalid URL is fixed by the origin verb. Check 7 checks the origin's form only (the composite form and an absolute inner URL); whether a scheme is accepted is the registry's allowlist (D74), checked at add time. Check 7 also reports a resource that records no origin at all (no provenance file, or none in it), and a path origin whose file is gone (LF-16). (h) The principle: every origin of every resource holds a location the operator can open (an http or https URL, or a `file://` path), recorded at ingestion by the connector or add-on and listed by `ragnart ls-files --links`. It applies to every connector, current and future. A connector or add-on that cannot produce one declares it, and check 7 reports such an origin. A path origin (kind `path`, recorded by `ragnart add <path>` for a file added from this host) is the openable form of that file: `ls-files --links` gives its file URI (`file://` of the absolute path, percent-encoded), and check 7 reports it only when the file is gone. A resource that records no origin at all (placed by hand, or without a provenance file) cannot be verified and check 7 reports it; the fix is `ragnart origin <label> --add <external URI>`; a file's own path is recorded by `ragnart add <path>`. `--remove` and `--primary` name a path origin by its file URI (the form `ls-files --links` prints), so a path origin whose file is gone is cleared by adding the external URI as primary (`--add <uri> --primary`) and then removing that file URI (`--remove <file URI>`). A provenance file that exists but cannot be read as provenance of this format is reported as its own finding, `the provenance of <label> at <path> cannot be read`, with the fix to repair or remove it by hand (LF-16). (i) Two vocabularies. The `.url` dispatch and the claim of a `.url` target (D89, D91) take plain http and https URLs only; the composite form names the origin of an external item, never a link. The migration of existing origins is built: a per-connector map of `old<TAB>new` pairs, supplied by the side repository, is applied to the provenance files by `ragnart migrate-origins` (`ragnart/migrate_origins.py`) and to the registry's Qdrant payloads (`origin_uri`, and `source_path` and `file_name` of a submitted item whose key is its URI) and store intake keys by `utils/rag_origin_migrate.py`. Both are dry-run by default, write under the commit lock or the ingestion lock, never re-embed, and skip a collision: the new URI already held by the copy or by the registry's item, or, for a shared new URI (several old URIs of the map give it), two submitted-item keys of one source made equal. An origin-only rewrite may share its new URI: a copy holding several of the old forms keeps one origin for it (reported as `merged`, the first kept, the others removed). `migrate-origins` exits 1 on any collision. The index holds no origin, so it is not rewritten; a `.url` resource is not an external origin and is not rewritten. (j) A part of another item (an attachment of a mail, a file shared in a message, a quoted piece) has as its origin the container's openable URL plus a fragment naming the part, and its name (file name and title) is the part's own name. It has no second origin for its home. A connector or add-on states its fragment forms. (Amended by D100, addendum A: a fragment's origin URI is `<origin URI>#<fragment>`, the origin being the part before `#`; not built in part 1.) (k) Verifying the origins is a session step, report-only: the `/ragnart` skill checks each origin read-only, by its host's means, and reports live, moved, gone, no access or not checkable; it writes nothing, and a moved origin's `ragnart origin` runs on the operator's say-so. | An origin is an identity (D84) and the evidence a citation rests on, so a person must be able to open it to check the reference; the old forms (`slack://`, `outlook-mail://`, `sharepoint://`) name a system but cannot be opened, and some of them do not identify one item. The scheme composition is the one pip and npm use for VCS URLs (`git+https://`, `svn+ssh://`), so the form reads as known and its URL stays a URL. A bare web URL already opens, so it needs no prefix. The connector name is the owner of the item (D90), so the origin says which system holds it without a second field | Old forms stay readable through the allowlist during the migration and are reported by check 7 until they are rewritten. The registries keep the old form in their keys and chunk metadata until the migration runs, and it never re-embeds. Built in lf-batch-3 (`3331b86`): `ragnart/notebook.py` (`split_connector_scheme`, `composite_uri_problem`, `opened_url`, `change_origin`, `ls_links`, fsck check 7, the match casefold), `ragnart/cli.py` (`ls-files --links --json`, `origin`, the refusal in `add --origin`), tests `tests/test_notebook_origin.py`, `tests/test_cli_origin.py`, and the origin, ls-files, fsck and casefold tests of the notebook and CLI suites. The migration tools are `ragnart/migrate_origins.py` with `ragnart migrate-origins` (`ragnart/cli.py`) and `utils/rag_origin_migrate.py`, tested in `tests/test_migrate_origins.py` and `tests/test_rag_origin_migrate.py`; the side repository's catalogue, fetchers and mapping builders are not part of this row's build |
| D98 | `mv` never sweeps unrelated pending changes. (a) A move (`mv` of a file, of the notebook folder, or `mv --name`) first checks resources/ and collateral/ for a change outside the move: a new file, a file whose content hash differs from its index item, or an indexed path whose file is gone (the hash rule commit uses for "changed"; the move's own source and destination are left out). When there is one, the move is refused before anything changes on disk: the paths are listed, nothing is moved and no commit runs. (b) `--commit-all` lets the move proceed with those changes. A file move then runs its full commit, as before; a folder move or rename keeps the whole-folder sweep. (c) A folder move or rename with no such change commits publish-only: the record is republished, nothing is submitted and nothing is deleted. A file move keeps its full commit, since rename detection needs it, and the refusal is what makes that safe. A draft move commits nothing and is not checked. The `--commit-all` flag is the operator's to give; the agent passes it only when the operator says so. | A commit submits every new, changed and vanished file of the folder, so a rename that committed them as a side effect indexed a file someone had placed by hand in resources/ as a new resource, with no provenance. The operator decides what enters the index (D40: an index changes only by the commit verbs), so the move refuses and names the paths, and `--commit-all` is the explicit choice to include them. Using commit's own hash rule keeps the two in agreement. | The check reads the folder and the index under the commit lock and makes no registry call. A publish-only commit does not recheck a resources/ .url (D92(d): only a full commit does), and it leaves a pending change pending for the next commit. Cross-references: D40 (no implicit commit), D81 (the `mv` verb, labels and the folder move, amended below), D92(d) (the full-commit recheck of a .url). Built in lf-batch-4 (LF-13, `ad5a857`): `ragnart/notebook.py` (`_pending_changes`, `_refuse_outside_changes`, `mv`, `_move_file`, `_move_folder`, `_relocate_notebook`), `ragnart/cli.py` (`mv --commit-all`); tests `tests/test_notebook_mv.py` and `tests/test_cli_mv_rm_fsck.py` |
| D99 | A notebook answer: plan, locate, read, combine. (a) Searching locates and reading answers. The strict search ranks the resources; the skill reads them within a budget of 4 files and about 40,000 tokens, a candidate file having a share of about 10,000 tokens, in full or in the sections around its hits. The registry's verdict decides which hits are good, not which resources may be read. (b) Named resources first. A resource the question names or points at (by title, date, file name, label, or as "the meeting", "the mail", "the sheet") is read first, whatever its rank, within the budget left; one too large for that is read in sections around the hits and the question's terms, and the answer says so. A meeting record is a named resource like any other, not read in full beyond the budget; its definition is kept where line times are the locators. (c) Question shapes, classified by the agent before any search. Single-hop: one strict search and the reads of the top-ranked resources. Enumeration or multi-hop (the answer is a set of entities, each needing more, or the question lacks the terms its answer needs): hop 1 establishes the set from cited evidence; hop 2 runs one strict search per entity at the notebook's scope, in parallel, and reads the sections around the hits and around the entity's name in the ranked resources (the name comes from the evidence); the answer combines one cited entry per entity. At most two hops. (d) Tiers. Tier 1: the main agent runs the hop-2 searches and reads itself while they fit the hop-2 budget, which is its own (4 files, about 40,000 tokens), not hop 1's. Tier 2: beyond it, up to 12 worker subagents, one per entity or per batch of entities, launched in the background. Each worker gets a self-contained brief (the entity, the question, the notebook root, the files from `ragnart ls-files --links`, its hop-2 hits, its own budget of about 40,000 tokens, read-only) and returns cited extracts with locators, not prose; only the main agent writes the answer. A client without subagents reads in sequence and says so. (e) Progress and no permission stops. A plan line comes before any search; progress lines follow each hop or worker batch and state only what was found; the status line is the first line of the final answer. Narrowing is the agent's own call and is announced: splitting the question, hop-2 searches, a `label:` search, reading sections, dispatching workers. Widening stays the operator's: `--ext`, the web, open grounding. Caps replace permission: two hops, twelve workers, the fixed budgets; a cap that leaves something out is stated in the answer. The existing stops stand (unreachable registry, 401, strict no-evidence). (f) The `label:` scope term (§8.8) names one resource or a few within a notebook: `--scope name:<name> --scope label:<label>`. (g) `ragnart ask --notebook <name>` (a one-off from outside the notebook) runs the plan, the progress lines and hop 2 as searches only: no resource file is listed for a named notebook, so no reads are made and the answer uses the hits and the collateral; the listing of a named notebook's files (LF-26) is not built. | A measurement on a meeting transcript: the answer-bearing chunks ranked first to third, with reranker scores of −1.6 to −4.0 against `min_relevance` 1.0, so `good_hits` was 0 and a strict answer lost the content. The ranking worked; the yes/no verdict did not suit low-density content, so what is read follows the rank, not the verdict. An enumeration test (a list of customers, each looked up in a second search) showed that the per-entity searches ranked exactly the resources that held the material for each entity, so the second hop is one search per entity and not one wider query. Narrowing is the agent's to announce; widening is never the agent's, because it reaches beyond the notebook's own sources. | Built in lf-27 (`(this commit)`): `skills/ragnart/SKILL.md` (the ask steps 3, 4, 10, 10a and 11, and the `ask --notebook` one-off; the stage chain `query,plan,search,collateral,read,hop2,answer`, shown as the status line already renders any chain), the `label:` term in `ragnart/scope.py` (search side, built in the same batch), and the documentation named in the lf-27 log entry. |
| D100 | Cached and non-cached resources, one fetch path for every origin, and the `multi_part` flag. Terminology: user-facing text says **origin** (what a URI names) and **fragment** (a part of a multi-part origin), not "item"; "item" stays only for the registry's stored unit (its key). (1) One fetch path. Every origin is fetched on the client by the connector that claims its URI (D91): the web connector for a bare http or https URI, the built-in `file` connector for a bare `file://` URI whose host is empty or `localhost`, and a declared connector for its scheme or hosts. `ragnart/origin_fetch.py` (`fetch_origin`) claims, fetches and checks. `ragnart capture`, `add --non-cached`, the first fetch at commit and `commit --refresh` all use it, and capture honours the `web_connector` `hosts` and `exclude_hosts` keys. An origin no connector claims is never fetched or refreshed; an origin only the agent can reach keeps the agent's refresh (§7.3). The registry still fetches the `.url` files it crawls outside a notebook (point 5). (2) Two modes, chosen at `add`, the same for every origin, default cached. Cached: the connector's output is kept in `resources/` under its file type; `commit --refresh` re-fetches it through its connector and replaces the copy under the same label when its bytes change; a failed fetch keeps the copy. Non-cached: `resources/<name>.ptr`, a UTF-8 pointer holding the origin's URI in the D97 form (one line; blank and `#` lines ignored), with no copy: the origin is fetched at the first commit, when the pointer changes, and at `--refresh`, and the fetched bytes are uploaded under the pointer's key. A path origin in a temp folder, in `inbox/` or in `.ragnart/dropped/` is never re-fetched, as its original does not last. A resource with no mode (a legacy one) is cached and never refreshed. No verb switches a mode: add the other mode, then `rm` the old resource. A failed fetch keeps the last indexed content and reports `missing` (the origin is gone: HTTP 404 or 410, a host that does not resolve, a file that is gone; exit 1) or `stale` (transient, access denied, or a type change; exit 0). (3) `multi_part`. Each connector declares `multi_part: yes|no` (default no; every built-in connector and `file` is no), in the registry configuration or the client card, and `ragnart capabilities` shows it. A fetch that returns several fragments from a single-part connector is an error; from a `multi_part` connector it is refused cleanly ("multi-part origins are not built yet"). Addendum, built next session: (A) a fragment's origin is `<origin URI>#<fragment>`, the origin being the part before `#`; (B) a fragment's file keeps its own name, the body takes capture's name rule (the origin URL's slug with the file type's suffix) and the fragment `#body`, and a clash takes the `-2` suffix; (C) the body is one fragment, kept as the connector returned it (typically `.html`) and indexed as that file type; (D) a fragment of an unsupported file type is reported on the commit, add or refresh line and ignored; (E) no archive connector is built or planned: a `.tar.gz` is a single-part origin claimed by the `file` connector. Mail and Slack message bodies with their attachments are n+1 fragments. (4) Capture stores the connector's output as fetched: the raw bytes under the slug of the URL with the file type's suffix (a page is `.html`), with no Markdown conversion and no front matter; a page's title is its HTML title. (5) Moving the registry's fetch of `.url` files to the client reverses D92's registry-side fetch and changes LF-29: next session | One fetch path means a URI is never fetched by a connector that does not claim it, and a fix to capture, add or refresh reaches all of them. A cached copy stays readable without the network and survives a gone original; a non-cached pointer keeps no bytes for an origin that changes, and a file pointer is the only form a registry cannot fetch, since the registry host cannot see the client's files. Refresh runs only on `commit --refresh`, so a plain commit makes no network call for an unchanged resource. Legacy resources keep their copies, so the first refresh after the upgrade does not overwrite them. `missing` and `stale` separate a gone origin, for which the operator decides whether to keep the copy or `rm` it, from an origin that is only unreachable now, which the next refresh retries as `pending` is retried. The fragment forms are fixed now, so that the next session builds to them and a fragment's origin stays openable (D97(j)). The mode lives in the index and not in provenance: provenance says where a resource came from and is rewritten from a fixed key list, so a mode stored there would be dropped | Rejected: a `.url` as the non-cached pointer (it would change the registry-side fetch of LF-29 in this session, and it cannot hold a `file://` or a composite URI); symlinks in `resources/` (D28, D34: a broken link is skipped forever and still shown as indexed); a registry-side fetch of file pointers (the registry host cannot see the client's files); three modes, snapshot, live and reference (reduced to two); a verb that switches a mode (a switch changes the file name and so the key, which is a delete and a re-upload, so the switch is two commands for now); capture's Markdown conversion (replaced by the raw connector output); multi-part as one folder resource (it needs a registry parts endpoint for notebook sources and folder-aware verbs), or as one container file split by a parser (it moves the part logic out of the connectors); deferred, not dropped | Part 1, built in session 20261219T032600Z-94120 (uncommitted when this row was written). Point 1: built for capture, `add --non-cached` and `commit --refresh`: `ragnart/origin_fetch.py`, `ragnart/connectors.py` (`FILE`), `ragnart/url_fetch.py` (`file_claims`, `file_fetcher`); the registry still fetches `.url` (next session). Point 2: built: `ragnart/notebook.py` (`add_non_cached`, `_plan_pointers`, `_refresh_cached`, `_set_origin_state`, `_clear_origin_state`, `_tracked_hash`, `_fork_plan`), `ragnart/cli.py` (`add --non-cached`, `commit --refresh`, `_print_commit_result`); index fields `cache`, `refresh_uri`, `pointer_hash`, `fetch_state`, `fetch_reason`, `fetch_checked_at` and `fetched_at`; `status`, `ls-files --links --json` and `fsck` check 8; exit rules as above; no switch verb. Point 3: flag only, built: `ragnart/connectors.py` (`multi_part`), `ragnart/connector_decl.py`, `ragnart/capability_resolve.py`, `ragnart/cli.py` (`capabilities`), both example configurations; splitting into fragment resources is next session. Point 4: built: `ragnart/notebook.py` (`capture`), `ragnart/cli.py` (`cmd_capture`). Point 5: next session. Tests: `tests/test_origin_fetch.py`, `tests/test_notebook_cache_fields.py`, `tests/test_notebook_noncached_add.py`, `tests/test_notebook_noncached_commit.py`, `tests/test_notebook_refresh.py`, `tests/test_notebook_state_surfaces.py`, `tests/test_connectors.py`, `tests/test_connector_decl.py`, `tests/test_capability_resolve.py`, `tests/test_url_fetch.py`, `tests/test_notebook_capture.py`, `tests/test_cli_capture.py` |
| D101 | A picture the vision server could not describe because it could not be reached or did not answer in time (a connection-level failure, which trips the item's breaker, or a picture skipped after it tripped) is marked unavailable. While the intake request may still be requeued (`MAX_TRANSIENT_REQUEUES`, the count every transient error uses), `ingest_content` raises `DescriptionUnavailableError` after the parse and before anything is written or deleted, and the intake worker requeues the request. On the last attempt the item is indexed as D86 says, and one warning line counts the pictures left undescribed and those of them without OCR text, which get no chunk. An answer from the server that is an error or empty is not unavailable: the OCR-only chunk of D86 stands at once | A busy or restarting vision server is a passing condition, like a busy embedder; without a retry, its pictures kept no description until the file changed, and a picture without OCR text was dropped with no count of it. An answer from the server is deterministic (seed 0, temperature 0), so retrying it would give the same answer | No new pipeline version and no re-submission: items indexed before stay as they are. A requeue costs one more conversion of the item. The descriptions of an item come from one attempt, never from two |
| D102 | A declared connector owns the composite schemes of its type, and its `schemes` holds bare schemes only. (a) A declared connector owns `<type>+http`, `<type>+https` and `<type>+file` from its `type` alone (`owned_schemes`, `ragnart/connector_decl.py`), so the connector part of a composite origin is always the type of the connector that claims it (`examplestore+https://…` is claimed by the connector of type `examplestore`). (b) Its `schemes` lists bare schemes only: a composite scheme listed there is refused at load, the refusal naming the scheme and the reason, since the type already gives it. (c) The type is `[a-z][a-z0-9-]*`, with no `_`, since a composite origin's connector name is `[a-z0-9.-]+` (D97); a built-in name is refused as a built-in before the pattern is checked. (d) An entry needs neither `schemes` nor `hosts`: a connector whose items are keyed only by its composites declares neither. (e) Every consumer of ownership reads one accessor: the claim of a URI (`fetcher_for_uri`, `declared_connector_for_uri`), the submitted connectors (`submitted_connectors`, `declared_schemes`), and through them the external origins a notebook accepts (D74) and the submit entries of a client card. The literal `schemes` is read only by the capability collision check. (f) A registry-level add without a file checks the key after its one fetch, not before: the fetch returns the item under its canonical key, and the add is refused, naming the connector, the URI, the key and the connector that owns the key, when that owner is not the connector that fetched it. The refusal before the fetch for a hosts-only connector is withdrawn. (g) The prefix names the system that owns the item, never the item's kind: a mail and a calendar event of one system share one connector, and the kind lives in the inner URL path (D97(a)); the connector fetches and claims, and the parser of each part's file type reads it (§4.7). Amends D74, D90, D91, D97(a) and D97(c), inline above. | The composite prefix and the declared type were two spellings of one name: a listed composite could name another owner than the type, so an origin could name the wrong owner, or be claimed by a connector that never fetches it. Deriving the composites from the type leaves one spelling; the type rule with no `_` makes every type a valid connector name in an origin; and the post-fetch key check puts the owner rule where the fetched key is known. Rejected: a warning in place of the refusal (a mismatch in the configuration is an error, and the operator chose refusal); a check before the fetch (it cannot see the key the fetch returns); a separate connector per item kind (the prefix would then name the kind, which the owner does not need); dropping the inner scheme (the inner URL must stay openable, D97(b), (h)) | A configuration or client card that lists a composite scheme in a connector's `schemes` fails to load until the entry drops it, since the type gives the composite. A registry-level add whose fetch returns another connector's key is refused after one fetch, and that fetch is discarded. A hosts-only or neither-key connector owns composites that no origin uses until one is added. Built in LF-32: `ragnart/connector_scheme.py` (the composite parsing moved out of `ragnart/notebook.py`, which imports it), `ragnart/connector_decl.py`, `ragnart/url_fetch.py`, `ragnart/cli.py` (`_submit_fetched`), and the tests of the declaration, the fetch claim, the registry-level add, the external origin schemes and the submitted connectors. The item kind, the `multi_part` flag per kind and the check that only runs after a fetch are open in `docs/Open-issues.md` §3 |

## 15. Future considerations: use by a team or an organisation

RAGNART is designed for one household lab and one operator (§1, §2.1). Use by a team or a small
organisation, as a shared service that manages the context given to models, is not a goal of any
planned version. This section records which choices would be hard to change if it became one, so
that the N workstream does not close the option by accident. Nothing here is a decision:
an item enters the decision register (§14) only when a version adopts it.

**Status.** The provisions of §15.2 are adopted or deferred (§15.2,
`docs/Implementation-plan.md` §8 item 21): P1, P3, P4 in part and P5 adopted
(§14 D43 to D46); P2 dropped with the references (D83); P6 and P7 already the design. §15.3 is
not scheduled.

### 15.1 What is hard to change

A choice is as hard to change as the place it is recorded in.

| Where a choice is recorded | Cost of a later change | Why |
|---|---|---|
| The store (§4.8) | Low | One database on one host, with numbered migrations (§4.1). Tags and grants are rows |
| A state database (§4.3) | Low | Bookkeeping. A lost one is rebuilt from the registry's listing (§4.8) |
| The Qdrant payload (§4.4) | Low to moderate | Rewritten by filter, with no re-embedding, as the metadata backfill and the source backfill were. The cost grows with the corpus |
| The vectors | High, with a defined procedure | A pipeline version change (§4.1) |
| Files in project folders: `project.toml`, `.ragnart/provenance/` (§4.5) | High | They lie in folders on every source that holds ragnart projects, they are the authority (§4.8), and RAGNART rewrites only the `name` key of `project.toml`, and only by `ragnart mv --name` (§10.6, R11; D2b, D81). No migration reaches them |
| Grammar that clients hold: scope terms (§8.8), key formats (§4.2), CLI verbs, the skill's request template | High | Every client carries a copy, so a change needs every client changed together |

The first three rows are where the design already keeps what changes often. The last two are where
N writes for the first time.

### 15.2 Provisions that are cheap when N writes its first files

Each provision keeps an option open at the cost of a field or a reserved word. Each would cost a
migration of files or of clients if it were added after ragnart projects exist.

**Status.** Adopted (§14 D43 to D46): P1, P3, P4 in part, and P5. P2 is dropped with the references (D83). Already the
design: P6, P7.

| # | Provision | What it keeps open | Why it is hard later |
|---|---|---|---|
| P1 | A format version in every file RAGNART defines in a project folder: `project.toml` (written by `init`), each provenance entry | Any later change to those formats | Files in project folders have no migration (§15.1). A reader that finds no version cannot tell an old file from a damaged one |
| P2 | A reference to a session names the session's source as well as its id: kind, `registry`, `source_id`, id. A reference of kind `item` names (registry, `source_id`, key). `project_references` gains the columns | References when one registry serves several people | An item's identity within a registry is the pair (source, key), and the same uuid submitted by two sources is two items (§4.2). A reference by id alone, matched by `session_id` (§8.8), covers both, and only the access rule then keeps them apart. A reference to a ragnart project needs no source: a ragnart project has one index registry and one path (D21) |
| P3 | A provenance entry records the origin of a copy as an identity: `registry`, `source_id` and key when the original is an item, the URL for a page, the path otherwise | Rules on what may be added to a shared ragnart project | An add copies (D28), and the copy falls under the ragnart project's access rule (§7.3). In a shared ragnart project an add therefore shares the content with everyone who holds a grant. Whether the person who added it could read the original, and whether the original was later restricted or deleted, can be answered only from a recorded identity |
| P4 | Clients address a ragnart project by its `id`: a scope term `id:<uuid>`, with `id` reserved among the source ids (§4.7). `name:` stays the term for people. A name contains no `/` and no `:` | Names unique per owner or per group, instead of across the registry | Names are unique within one registry's store (D2b). With many people, two will want the same name. Qualifying names by owner changes what `name:<name>` means, and the skill's request template sends that term on every search (§8.8) |
| P5 | Every search request names its principal, and `resolve_scope()` receives it, including where it resolves scope terms | Enforcing grants without changing any caller | The seam is in place (§6.5). It stays a seam only if no client builds a filter and no path resolves a scope without a principal. The scope key's terms are the first new path (§8.8, D83); the notebook logic builds them, and each reaches the API as the caller's own term |
| P6 | Nothing that expresses membership by reference, or access, is copied into the payload: references, tags and grants stay in the notebook's index registry's store | Changing who may read, or what a ragnart project references, without touching Qdrant | Already the design (§4.5, D34). It is listed because N is where the shortcut is tempting: a field on chunks naming the ragnart projects that reference them would simplify the scope filter and make every reference a payload rewrite |
| P7 | `add` and `commit` reach the index and the store only through the ingestion API (§12) | A project action started on another host (§13.3) | Already the design (§7.3). A command that wrote the store or a state database directly, from the ragnart project's own host, could not later be run from a laptop |

### 15.3 What N does not address

These parts of the design hold for one operator and would need design work before a team used
RAGNART. None is made harder by N, provided the provisions of §15.2 hold.

- **Access to `global` items.** The owner rule governs them permanently (§6.5): an item is read by
  its owner, or by everyone when its owner is the shared space, and the owner comes from the
  registration of the item's source (§4.7). In an organisation most material would be `global`
  (shared drives, wikis, tickets), and the system it comes from already says who may read each item.
  The connector contract (§4.7) has no element for that: a connector reports no readers for an item,
  and no change token for them. The payload side would be a rewrite (§15.1). The contract is the
  hard part, because it touches every connector and every item.
- **Identity.** The `user` of a search is trusted as given, and a source's secret identifies a
  source, not a person (§12). Both are CF-5, and how the two relate is open (§13.3).
- **Where a ragnart project lives.** A ragnart project has one index registry and one path, a folder on a
  source of that registry that RAGNART can write to (D21). Its folder is the authority (§4.8). An action on it from another host is refused
  (§10.6, R14). A session works in it only on the host that holds it (D38). A team on laptops meets
  all four at once. The alternative, with the store as the authority and the folder as one
  client's working copy, reverses D33 and §4.8. It stays reachable as long as the registry never depends
  on a ragnart project's path (D2b), and P4 and P7 hold.
- **Copies.** Every add of a file of the same registry duplicates it (D28). The redundancy is accepted for one operator. With
  many people adding the same documents it multiplies storage and ingestion, and each copy is
  detached from its original (P3).
- **What may be used for inference, and where.** An item carries an owner, a project, a source and a
  type, and nothing that says how sensitive it is or which models may receive it. RAGNART returns
  passages to any client that asks, and the client chooses the model (D4b). There is no secret
  filter (§5.6), and sessions, the largest kind of item in the corpus, hold whatever was typed into
  them. A sensitivity class would be a payload field and a filter (§15.1); a default per source,
  set when the source is registered, is the cheap place to start it. A search is written to the
  service log and to no audit record.
- **One registry.** A state database on NFS opened by one host, fail-fast locks, one intake worker on a
  timer and a crawl every 6 hours (§10.3) fit one operator. They are implementation behind the
  ingestion API and the search API, and can be replaced without changing either.

**Not hard to change.** The session mechanics (the current project, the hooks, capture, the inbox
and the status line) are client-side and specific to each harness (§7.3, §7.4). They can be rebuilt
without touching stored data.
