---
title: "RAWS -- RAGNART v0.4b (registries) implementation log"
created_at: 2026-11-28--23-28
created_by: Claude Code (Claude Opus 5.5)
updated_by: Claude Code (Claude Opus 5.5, 2026-11-29 -- entry: first scheduled home ingestion after the rename); Claude Code (Claude Haiku 5.5, 2026-11-29 -- entry: v0.4b S3b, home's Qdrant and SQLite move to the registry's host; plan reference to D62)
updated_at: 2026-11-29--17-30
context: >
  The implementation log of the RAWS work: RAGNART v0.4b, the registries (formerly hubs, then
  registrars), developed on branch raws in the clone RAGNART-raws. The entries were moved here,
  unchanged, from docs/v0--Implementation-log.md (v0.4 section), where a pointer replaces them.
  This file is to be merged back into the RAGNART implementation log when branch raws is merged
  into main (v0.4b session S6). Format and conventions as in docs/v0--Implementation-log.md §0:
  newest entry first, one entry per session, as-is wording.
---

# RAWS -- RAGNART v0.4b implementation log

Plan: `docs/Implementation-plan.md` Section 6, v0.4b. Design: `docs/RAGNART-design.md` §2.4 and D48 to D62.
Earlier versions (v0.1 to v0.4a) are logged in `docs/v0--Implementation-log.md`.

### 2026-11-29--17-30 -- v0.4b S3b: home's Qdrant and SQLite move to the registry's host

Run through the `/brain` pipeline (Claude Haiku 5.5 executing the code and document steps), with the session directory
`.claude/orchestra/sessions/20261129T102036Z-53159`. Plan Section 6 v0.4b, work items of session S3b. The session was run
from the aws registry's host, driving the home registry's host over ssh, with the operator present. The window ran from
about 15:55 to 17:30 CET. Code on branch `raws`: `a4b0c83` (optional `sqlite_dir` key, D62) and `08a2312` (the scripts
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
the refusals below. Two commits on branch `raws`: commit 1, `b5a1499` (pass 1, the store), and commit 2, the commit that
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
the operator present. The S1 home window ran first in the same session (its own entry below). Code on branch
`raws`: `efadc2f`, `0596dd9`, `cf27aad`, `211c5c3` and `e2af109` (HEAD of the rollout).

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
window that closes session S1 on home, run before S3. Code on branch `raws` at `0b2b601` (includes `df485f9`).
The window was driven from the aws registry's host over ssh, against the home registry's host (its Qdrant on Server 1) and the data
root. Units and the instance configuration live in the private instance repository, not in this repository.

**What was done.**

- Pre-checks: no writer running; both single-writer locks free.
- Snapshot triple taken with the pre-S1 code into `qdrant-snapshots/documents/` (rotation kept at 7).
- Bench before: 14 queries captured (scope all, top_k 5, rerank false).
- Timers and services stopped.
- The live checkout's local changes were stashed. It was switched to `raws` by fast-forward to `0b2b601`.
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
session S2. Code on branch `raws`: `7d4a5e8` (part A), `bb179b5` and `df485f9` (fixes found during bring-up).
The aws registry runs on the AWS-MBA, fully local under `/usr/local/RAWS`, as launchd user agents. Its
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
- Bring-up on the macOS host under `/usr/local/RAWS`, as launchd user agents. Every listener is on `127.0.0.1`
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
- Home window: fast-forward to a `raws` that includes `df485f9`.
- Home's old `qdrant-snapshots/documents` directory is no longer rotated. Decide at the window.
- The scrub of identifying content in older document text (LAN IPs, real paths in older log entries) remains.
- Pushes of `raws` are the operator's.

### 2026-11-27--18-32 -- v0.4b session S1b: macOS check of the S1 code

Run through the `/brain` pipeline (Claude Opus 5.5 orchestrating, Claude Haiku 5.5 executing), with the
session directory `.claude/orchestra/sessions/20261127T171437Z-8507`. The macOS follow-up of session S1, against
Plan Section 6, v0.4b. The code checked is commit `c06c243` on branch `raws`. Nothing was deployed and no service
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
session S1, on branch `raws`. Code, tests and docs are uncommitted at the time of this entry. The session is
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
