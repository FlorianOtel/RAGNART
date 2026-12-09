---
title: "Multimodal RAG: implementation plan (branch multimodal-RAG)"
created_at: 2026-12-08--22-56
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_at: 2026-12-09--05-02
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

- **Scope.** Picture extraction for PDF, DOCX and PPTX, and admission of image file types. Picture classification. A description chunk is marked as generated, with its page or slide number (`FIELD_PAGE` is 0 today, in `ingest.py`) and its saved-image path. The image path is returned in results. Pipeline version decision (D30, D50). If existing points change, the §4 bench gate of `docs/Implementation-plan.md` applies.
- **Definition of done.** Recorded in the log at the S1 step. Requires R1 adopted.
- **Rollback.** Revert the S1 commits. Existing points are unchanged unless the pipeline-version rule was triggered; in that case the D30 rollback applies.

### S1-aws, S1-home — deploy and live test

- **Scope.** Deploy S1 to `aws`, then to `home`, with the same model and settings on both.
- **Definition of done.** An image's OCR text is found by search on `aws`, then on `home`. A search on what an image shows, not only on its text, finds that image on both. The description model and settings are the same on both.
- **Rollback.** Redeploy the previous commit on the registry concerned.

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
