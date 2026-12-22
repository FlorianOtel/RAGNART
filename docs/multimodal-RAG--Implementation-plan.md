---
title: "Multimodal RAG: implementation plan (branch multimodal-RAG)"
created_at: 2026-12-08--22-56
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_by: Claude Code (Claude Opus 5.5); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating); Claude Code (Claude Opus 5.5, 2026-12-22 -- E0 rerun with palmyra-vision 7B: not adopted)
updated_at: 2026-12-22--10-30
context: >
  CF-2 (OCR and image description, docs/Implementation-plan.md CF-2, docs/Open-issues.md item "OCR and image description (CF-2) are parked") explored on branch multimodal-RAG in its own worktree; evaluate first (E0), build only if it proves its value; merge into main only when working and adding value; absorb-or-keep of these two docs decided at merge. Operator parked CF-2 on 2026-12-08; this plan is the evaluation track for it.
---

# Multimodal RAG: implementation plan

## 1. Purpose and branch rules

1. This plan covers CF-2 (OCR and image description) on the branch `multimodal-RAG`, created from `main` at `cb8af0b`.
2. The work runs in its own worktree, `.claude/worktrees/multimodal-RAG`. Code and docs for this plan are committed on the branch only.
3. `main` stays free for hot fixes. Nothing on the branch is merged into `main` before the merge decision (M).
4. Merge-or-drop rule: the branch is merged into `main` only when the feature works on both registries and adds value under the decision rules (section 4). Otherwise the branch is dropped.
5. Dead end: the branch is deleted, and a dated outcome is recorded on the CF-2 item in `docs/Open-issues.md` on `main`.
6. Open-issues is not edited on the branch. The outcome is written on `main` at the dead-end or merge step.
7. This plan and the log `docs/multimodal-RAG--Implementation-log.md` are absorbed into the main docs or kept as they are, decided at the merge (M).

## 2. The split

1. Core (this repository): the code, the generic scripts, and the templates under `example/`. Core names no instance host, path, corpus file or customer.
2. Registries: `aws` and `home`. Each registry's catalogue is in its private instance repository, `RAGNART-registry-<name>`.
3. External systems: no change. The external-systems repositories are not touched by this plan.

## 3. Models and how they are used

| Model | Role | Runtime | Licence | Notes |
|---|---|---|---|---|
| qwen3-vl:4b | image describer | Ollama, called by docling `PictureDescriptionApiOptions` (OpenAI-compatible) | Apache-2.0 | Candidate for R1 |
| granite3.2-vision:2b | image describer | Ollama, called by docling `PictureDescriptionApiOptions` (OpenAI-compatible) | Apache-2.0 | Candidate for R1 |
| Qwen3-VL-Embedding-2B | candidate second dense vector (image vector) | Transformers, fp32, CPU | Apache-2.0 | Candidate for R2 |
| palmyra-vision 7B (Writer/palmyra-vision, the Molmo-7B-D checkpoint) | image describer | vLLM, FP8 quantization on load | none declared (Molmo-7B-D: Apache-2.0) | Measured in the E0 rerun (log, 2026-12-21): not adopted |
| RapidOCR | OCR | docling, same engine on Linux and macOS | per engine | Baseline for every variant |

1. The candidate list may change before the pulls. granite-vision-5.0-4b is under consideration.
   As-is note: E0 on home selected granite-vision-5.0 for R1 (granite3.2-vision:2b dropped) and closed stage 2 (R2 not met).
2. Pinned settings for every description model, recorded before the first run: model digest, Ollama version, seed, temperature 0, prompt, max tokens.
3. Parity means the same model digest and the same settings on both registries. It does not mean byte-identical descriptions.
4. Ollama has no multimodal embeddings (Ollama issue 5304). The image vector therefore runs through Transformers, not Ollama.
5. Every model download is confirmed by the operator before it starts.
6. Live models are never evicted from the GPU. If headroom is short, the run uses the CPU only.

## 4. Decision rules

Both rules are agreed by the operator (2026-12-08). Other sections refer to this section.

- **R1 (description).** A description variant is adopted if it beats the OCR-only baseline on image-content queries, with no loss on text-control queries. The measures are recall@5 and MRR.
- **R2 (image vector).** Stage 2 is built only if the image-vector variant beats the best description variant by at least 10 points of recall@5.

## 5. Model approval

1. On a registry host under an employer's model policy, each model needs that employer's approval before it is pulled.
2. The `aws` E0 run waits for that approval. The approval reference is recorded in the aws instance repository's private scrub handover, not here.

## 6. Sessions

Each session has a scope, a definition of done, and a rollback.

### E0 — evaluation (this session)

- **Scope.** Corpus catalogues in each registry's private instance repository, at `bench/multimodal-RAG/catalogue.yaml`. Each catalogue holds an inventory and 20 to 30 labelled queries, of two types: image-content and text-control. Each query names the expected files and pages. The bench script `utils/rag_mm_bench.py` runs four variants: `ocr`, `desc-qwen3vl4b`, `desc-granite2b`, and `imgvec-qwen3vlemb2b`. It uses in-memory Qdrant, and the live collections are not touched. Metrics: recall@5, MRR, seconds per image, peak RAM, and a faithfulness spot-check. The run is on `home` first, and on `aws` after approval. The outcome is recorded in the log with R1 and R2 applied.
- **Definition of done.** Steps E0.1 to E0.12 are complete. They mirror `PLAN.md` steps 1 to 12, with the Brain amendments folded in:
  1. `docs/Open-issues.md` is not edited on the branch.
  2. Every model download is confirmed by the operator.
  3. Live models are never evicted on the GPU. The run is CPU-only if headroom is short.
  4. The docling and in-memory Qdrant APIs are checked early.
- **Rollback.** Delete the branch and its worktree. Live registries are not changed by E0.

### S1 — stage 1, core

- **Scope.** Protocol `p2` is `p1` plus picture chunks. Pictures come from PDF, DOCX and PPTX items (docling), and
  standalone png, jpg and jpeg files only where a registry's configuration admits them. The aws registry admits them.
  The home registry does not: its crawl roots hold several hundred thousand image files, about twice its whole index.
  The markdown text of every item is byte-identical to `p1`.
- **Filter.** A picture is kept when its shorter side is at least 64 px and its top classifier label (docling
  DocumentFigureClassifier) is not one of logo, icon, signature, qr_code, bar_code or stamp. Standalone images are not
  classified. Classification stays out of the markdown export.
- **Description.** Each kept picture is OCR'd (RapidOCR) and described by granite-vision-5.0 4B (Q4_K_M) through
  `image_description.server_url`. The model and its settings are pinned in code: the E0 prompt verbatim, seed 0,
  temperature 0, max tokens 1000, timeout 120 s. Requests are direct OpenAI-compatible calls, so errors and empty
  answers are counted. A failed request leaves an OCR-only picture chunk with `generated` false. A connection failure
  skips description for the rest of that item.
- **Payload.** Every `p2` point carries `chunk_kind` (`text` or `picture`). Picture chunks also carry `generated` and
  `description_model`, and their `page` is real: the page for PDF, the slide for PPTX, 0 for DOCX and standalone
  images. No picture crop is stored and no image path is returned.
- **File types of a version.** A pipeline version declares the file types it changed relative to the one before
  (`PIPELINE_CHANGED_TYPES`, ragnart/schema.py). p2 changes pdf, docx, pptx, png, jpg and jpeg. Re-submission of an
  older item touches only the changed types; an older item of another type keeps its older stamp, which is
  equivalent for it.
- **Configuration.** A registry requires `image_description.server_url`. A registry refuses an `image_description`
  section that names anything but that URL, because the model is pinned in code (D50, amended in §9).
- **Commit of a slow request.** `commit` waits 90 s for each request it submits. An item whose request is not terminal
  by then stays `pending` with its request id in `.ragnart/index.json`. The next `commit` reads that request's status
  once, without waiting: a terminal status is recorded as the outcome (indexed, refused or failed); a request still
  processing leaves the item pending and is not re-submitted; a request the registry does not know (404) is submitted
  again. An item whose content changed since is submitted again.
- **Definition of done.** Phase A tests pass on the branch (full suite, Reviewer PASS, commit). The live tests of
  S1-aws and S1-home below pass. Recorded in the log at the S1 step. Requires R1 adopted (met on home, §6 E0).
- **Rollback.** Revert the S1 commits. Points already written as `p2` stay (D30). A rollback therefore leaves their
  picture chunks in the collection; removing them is a separate step.

### S1-aws — deploy and live test

- **Scope.** In order: (1) snapshot (`scripts/sqlite-qdrant-snapshot.sh`); (2) aws configuration: `image_description.server_url`
  (local Ollama) and the extensions png, jpg and jpeg in `include_extensions`; (3) deploy the branch commit to the aws
  checkout, detached, recording the prior commit; (4) restart search and ingest-api; (5) the NAS run re-submits the `p1`
  items and intake drains; (6) live test. aws has no 14-query bench; the live test is the gate.
- **Definition of done.** An image's OCR text is found by search. A query on what a slide or picture shows returns the
  right file with `chunk_kind` picture and its page. The description model and settings equal the home registry's.
- **Rollback.** Redeploy the prior commit. Restore the snapshot if needed.

### S1-home — staged rollout

- **Scope.** In order:
  1. Snapshot, and a 14-query "before" capture on the current configuration.
  2. Home configuration: `image_description.server_url` (home Ollama); no image extensions.
  3. Systemd drop-ins point `ragnart-search`, `ragnart-ingest-api`, `ragnart-intake` and `ragnart-ingest` at the branch
     worktree. Picture-classifier weights are pre-fetched and readable by the service user. Each unit must import
     ragnart from the worktree, and `/v1/info` must report `p2` after restart.
  4. The NAS run's cap `rag.nas_ingest.resubmit_batch_size` is set to 0.
  5. A temporary migrate job: `ragnart-migrate.service` and timer, running `utils/rag_sync_nfs.py --resubmit-older-only`,
     hourly at :30, 50 items per tick, under the same NAS lock. The lock never waits: a second holder exits at once.
  6. A watchdog every 10 min (`scripts/ragnart-watchdog.sh`). On an alert it pauses only `ragnart-migrate.timer`, so
     ingestion continues. It writes `[watchdog]` lines, and the migrate job writes `[migrate]` lines, to the NAS-run log.
  7. Checkpoints: at the first tick, after about 4 ticks, then about every 12 h, and a final bench and picture query.
     Bench rule: two post-deploy captures are stable at 14/14. Differences from "before" are reported. A lost expected
     file blocks the rollout until it is investigated.
  8. After the migration: remove the migrate and watchdog units and `scripts/ragnart-watchdog.sh`, and restore the NAS
     run's cap to the value the operator decides.
- **Definition of done.** Bench rule met. An image's OCR text is found by search, and a search on what an image shows
  finds that image with its page. The description model and settings equal the aws registry's.
- **Rollback.** Light: remove the drop-ins, daemon-reload, restart. `p2` points stay (D30). Heavy: stop the timers and
  services, restore the snapshot, then the light rollback.
- **Handover.** The check commands, healthy ranges and alert actions are in the home instance repository's rollout
  handover, so any session can run a checkpoint.

### Migrating notebook resources to a new pipeline version

- **Why it is manual.** The NAS reconcile never re-submits `ragnart://` keys (R15). `commit` re-submits a resource only
  when its content hash changes. Notebook resources therefore do not move to a new pipeline version by themselves.
- **Scope.** One notebook at a time, run on the notebook's host. Rare, and manual by decision (operator, 2026-12-09).
  A script is a one-off kept out of the repository.
- **Procedure.**
  1. List the notebook's items whose registry pipeline version is older and whose file type the current version
     changed (`needs_resubmission`, ragnart/schema.py).
  2. Back up `.ragnart/index.json`.
  3. Under the notebook's commit lock, set those items' outcome to `pending`.
  4. Run `ragnart commit`. It re-submits them through the normal path.
  5. An item still processing after commit's 90 s wait stays `pending` with its request id. Once the registry's
     intake has finished, run `commit` again: it records the request's outcome without re-submitting the item, and
     the item is `indexed` when the registry holds it at the current version with the same content hash.
- **Checks.** `ragnart status` before (no uncommitted changes) and after (0 pending).

### S1 — open items

1. A p2 standalone image ingested before the classifier fix keeps its unclassified result until it is re-ingested
   (aws only, a few icons).

### p3 — `.html` through docling

- **Scope.** Protocol `p3` is `p2` plus `.html` parsed by docling's HTML converter (`_html_markdown`, ragnart/ingest.py).
  The converter is `build_html_converter()` in ragnart/capture.py, the builder web capture uses too, so a captured page
  and an ingested `.html` file of the same content parse the same way. Changed file types: `html` only
  (`PIPELINE_CHANGED_TYPES`). Text chunks of every other type are unchanged, and the model stays bge-m3. No picture is
  extracted, classified or described from an HTML file: its images are pixel-less placeholders, and `<!-- image -->`
  lines stay in the text, as in capture. `.html` keeps the text-like admission checks (size cap on the raw bytes, NUL
  sniff, U+FFFD ratio), so it stays outside the docling set that admission keys on. A docling failure fails the item;
  there is no raw fallback.
- **Docling pins.** `pyproject.toml` pins the docling sub-packages exactly, next to docling 2.89.0: docling-core 2.108.0,
  docling-ibm-models 3.15.0 and docling-parse 5.11.0. Unpinned sub-packages resolve to whatever version a host installs,
  so registries installed at different times can parse the same file differently. Parsing output must not depend on
  install time, so every registry runs the same parsing engines. A change of pin is a change of parsing and is recorded
  as one.
- **Definition of done.** The suite is green (3182 passed, 3 skipped, on the branch). On each registry: `GET /v1/info`
  reports `p3`; the `.html` points re-made at `p3` contain no markup; a live query finds the text of an HTML page.
- **Rollout, first registry (aws registry).** In order: (1) snapshot (`scripts/sqlite-qdrant-snapshot.sh`); (2) deploy
  the p3 commit to the aws checkout, detached, recording the prior commit; (3) restart search and ingest-api; (4) one NAS
  run re-submits the `.html` items; (5) for each notebook `.html` resource, the procedure in "Migrating notebook resources
  to a new pipeline version"; (6) live test.
- **Rollout, second registry (home registry).** Starts after its p1 to p2 migration ends: the last migrate line reports 0
  remaining, the older-points count is 0, and the final p2 bench is done. Then: fast-forward its branch to the p3 tip;
  restart search and ingest-api; the same migrate job and watchdog re-submit only the `.html` items; live test as above.
- **Rollback.** Redeploy the previous commit and restart. Points already written as `p3` stay valid (D30). Deploying p3
  again runs the `.html` re-submission under the same rule.

### S2 — second named dense vector, RRF

- **Scope.** A second named dense vector for images, fused with the text vector by RRF.
- **Gate.** Built only if R2 is met.
- **Rollback.** Revert the S2 commits, and drop the second named vector from the registry collection.

### M — merge or drop

- **Scope.** Decide per section 1, rule 4. Merge into `main`, or drop the branch and record the outcome on the CF-2 item in `docs/Open-issues.md` on `main`.
- **Decided at merge.** Whether this plan and the log are absorbed into the main docs or kept as they are.
- **Scrub gate (all three must pass before merge):**
  1. Concatenate the two private denylists (`bench/multimodal-RAG/denylist.txt` of each instance repository) into one temporary file. Run `RAGNART_DENYLIST=<that file> bash scripts/check-instance-values.sh` on the branch. It must pass.
  2. Grep `git log -p main..multimodal-RAG` with the same patterns. No commit may match. On a match, rewrite the branch history before the merge.
  3. Walk the scrub handover (`bench/multimodal-RAG/multimodal-RAG--private-ledger.md`) item by item.

## 7. Public-repo rule

1. No instance host, path, corpus file name or customer name appears in this repository.
2. Catalogues live in the private instance repositories only.

## 8. Corporate and instance information

1. The branch merges into a public repository. Corporate- or instance-specific items (approval processes, tickets, internal references, corpus files, customer names, hosts, paths) live only in the private instance repositories.
2. Each instance repository lists them in a short scrub handover, `bench/multimodal-RAG/multimodal-RAG--private-ledger.md`, with a private denylist, `bench/multimodal-RAG/denylist.txt`.
3. Branch docs refer to them only generically, for example "approval recorded in the aws instance repository".
4. At merge (M), run the scrub gate in section M and walk each handover.

## 9. Design decisions recorded for merge

Ready to paste at merge (M) into `docs/RAGNART-design.md`. Nothing here is applied on the branch's design doc.

**Decisions table (§14), new row:**

```
| D86 | S1, picture chunks (protocol p2 = p1 plus picture chunks). Pictures of PDF, DOCX and PPTX items, and standalone png, jpg and jpeg files where a registry's configuration admits them, are OCR'd and described; each kept picture is a chunk with `chunk_kind` picture, `generated`, `description_model` and its real page or slide. Text chunks are byte-identical to p1. The description model (granite-vision-5.0 4B, Q4_K_M) and its settings are pinned in code, and a registry refuses an `image_description` section that names anything but its server URL. This amends D50 for the description model. A version declares the file types it changes, and re-submission touches only those; an older item of another type keeps its older stamp, which is equivalent for it | A description in words lets a search on what an image shows find it, with the OCR text indexed alongside. Pinning the model in code keeps it equal on every registry, as D50 does for the embedding model | A change of picture extraction or admission is a parsing change, applied per item as sources re-submit (D30). A change of description model is a new pipeline version. Points written as p2 stay on a rollback. Notebook resources follow D30 through the manual procedure in plan §6 ("Migrating notebook resources to a new pipeline version") |
| D87 | p3, `.html` through docling (protocol p3 = p2 plus `.html` parsed by docling's HTML converter). The converter is built by one builder, `build_html_converter()`, shared with web capture, so a captured page and an ingested `.html` file of the same content parse the same way. Changed file types: `html` only. No picture is extracted, classified or described from HTML. The model is bge-m3, unchanged. `.html` keeps the text-like admission checks (size cap on the raw bytes, NUL sniff, U+FFFD ratio); a docling failure fails the file, with no raw read. The docling sub-packages (docling-core, docling-ibm-models, docling-parse) are pinned exactly next to docling, so every registry runs the same parsing engines | One parser for HTML on every path, so a captured page and an ingested file agree. Pinning the engines keeps parsing output independent of install time, as D86 pins its description model | A change of HTML parsing is a parsing change, applied per item as sources re-submit (D30). Points written as p2 for `.html` stay on a rollback. Notebook resources follow the manual procedure in plan §6 ("Migrating notebook resources to a new pipeline version") |
```

**§13.3, answered:**

> **Answered by D86.** The OCR engine is RapidOCR, the same engine on Linux and macOS. A new file type, or picture extraction for a file type, is a parsing change: it is applied per item as sources re-submit, and old and new points coexist (D30).

**§4.4, payload, new paragraph:**

> Every chunk carries `chunk_kind` (`text` or `picture`, D86). Picture chunks also carry `generated` (true when the description came from the model, false for an OCR-only picture) and `description_model`. On a picture chunk `page` is real: the page for PDF, the slide for PPTX, and 0 for DOCX and standalone images.
