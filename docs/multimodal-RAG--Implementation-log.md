---
title: "Multimodal RAG: implementation log (branch multimodal-RAG)"
created_at: 2026-12-08--22-56
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_by: Claude Code (Claude Opus 5.5); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating, 2026-12-10 -- D88 built: big-file intake entry, measurement findings, two Open-issues items closed); Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating -- notebook commit and unprocessable finality); Claude Code (Claude Opus 5.5, session monitor-pipeline-version-migrations -- S1 migration done on home); Claude Code (Claude Opus 5.5, 2026-12-22 -- E0 rerun with palmyra-vision 7B: not adopted)
updated_at: 2026-12-22--10-30
context: >
  CF-2 (OCR and image description, docs/Implementation-plan.md CF-2, docs/Open-issues.md item "OCR and image description (CF-2) are parked") explored on branch multimodal-RAG in its own worktree; evaluate first (E0), build only if it proves its value; merge into main only when working and adding value; absorb-or-keep of these two docs decided at merge. Companion to docs/multimodal-RAG--Implementation-plan.md.
---

# Multimodal RAG: implementation log

## E0 — evaluation

### Models and runtime

Digests from the Ollama tag list on the home registry host, Ollama 0.40.18 (same version as the aws registry). Both
registries run the same pinned models; the aws rows are filled when the aws run is recorded.

| Model | Source | Ollama version | Digest | Host | GPU/CPU |
|---|---|---|---|---|---|
| qwen3-vl:4b | Ollama library | 0.40.18 | a1b29c246319cdcb1f3842f36d29f198f737c0cf516ba1bcba34b1b974e87980 | registry home | GPU (Ollama llamacpp runner, 100% GPU when loaded) |
| granite3.2-vision:2b | Ollama library | 0.40.18 | 3be41a661804ad72cd08269816c5a145f1df6479ad07e2b3a7e29dba575d2669 | registry home | GPU (100% GPU when loaded) |
| granite-vision-5.0:4b-q4km | vendor GGUF imported (IBM official GGUF Q4_K_M with mmproj-bf16, created as a local Ollama model) | 0.40.18 | 9c23903fea6dcb9ce1f65b95b0454da7281e2b8a48a45d89046a2d2dd953eb1c | registry home | GPU (100% GPU when loaded) |
| palmyra-vision 7B (variant desc-palmyra7b, E0 rerun) | Hugging Face Writer/palmyra-vision, served by vLLM 0.18.0 with FP8 quantization on load (`--hf-overrides` architecture MolmoForCausalLM) | n/a (vLLM, not Ollama) | Hugging Face revision c85c32364a2dcbcd0a717b31ad86f25883e37e37 | registry home | GPU (10.3 GB at `--gpu-memory-utilization 0.85`) |
| bge-m3 (text embedder, shared by all variants) | Ollama library | 0.40.18 | 7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab | registry home | GPU |
| Qwen3-VL-Embedding-2B (image vector, variant imgvec-qwen3vlemb2b) | Hugging Face Qwen/Qwen3-VL-Embedding-2B, loaded through sentence-transformers | n/a (Transformers, not Ollama) | Hugging Face revision 9f2f7e710d6d81056aa5c0a4f04764fec6bb7bda | registry home | CPU, fp32, 8 threads (Transformers 5.5.4, sentence-transformers 5.7.0, torch 2.15.0 CPU build) |

### Results

Home catalogue: 28 queries (19 image-content, 9 text-control), 137 pictures, k = 5, reranker on, in-memory Qdrant,
run 2026-12-08 to 2026-12-09 on the home registry host. Figures in brackets are image-content and text-control. Page
hit rate is not applicable on home (no page-labelled queries). s/image has two parts for the description variants:
docling RapidOCR per picture, then the VLM call per picture. Peak RAM is the peak RSS of the harness process; the VLM
runs in the Ollama process and is not counted. Empty = no message content returned; length = finish reason "length"
(the 1000-token budget was used up, usually by reasoning in qwen3-vl).

| Corpus | Variant | recall@5 | MRR | s/image | Peak RAM | Empty / errors / length stop (of 137) |
|---|---|---|---|---|---|---|
| home | ocr | 0.536 (IC 0.316, TC 1.000) | 0.412 (IC 0.213, TC 0.833) | 8.4 (OCR) | 4376 MiB | n/a |
| home | desc-qwen3vl4b | 0.607 (IC 0.421, TC 1.000) | 0.482 (IC 0.315, TC 0.833) | 9.0 OCR + 5.0 VLM | 3759 MiB | 43 / 0 / 61 |
| home | desc-granite2b | 0.500 (IC 0.263, TC 1.000) | 0.384 (IC 0.171, TC 0.833) | 9.2 OCR + 4.2 VLM | 3885 MiB | 0 / 0 / 77 |
| home | desc-granite5-4b | 0.607 (IC 0.421, TC 1.000) | 0.483 (IC 0.317, TC 0.833) | 9.8 OCR + 1.4 VLM | 4715 MiB | 0 / 0 / 0 |
| home | imgvec-qwen3vlemb2b | 0.536 (IC 0.316, TC 1.000) | 0.414 (IC 0.215, TC 0.833) | 5.6 OCR + 25.0 image embed (CPU fp32) | 22048 MiB | n/a (no VLM) |
| aws | ocr | | | | |
| aws | desc-qwen3vl4b | | | | |
| aws | desc-granite2b | | | | |
| aws | imgvec-qwen3vlemb2b | | | | |

### Decision

Home results only. The aws run is pending model approval.

- R1 (description): met on home. desc-granite5-4b and desc-qwen3vl4b raise image-content recall@5 from 0.316 to 0.421 (MRR 0.213 to 0.317 and 0.315) with no loss on text controls (1.000 and 0.833, unchanged).
  - Chosen model: granite-vision-5.0 4B (Q4_K_M with bf16 projector). 0 empty, 0 errors and 0 length stops of 137 pictures; 1.4 s per picture on the home GPU. Faithfulness spot-check: 1 faithful, 5 with minor numeric errors, 0 hallucinated of 6.
  - qwen3-vl:4b: same recall, but 43 empty and 61 length stops (its reasoning consumes the token budget).
  - granite3.2-vision:2b: dropped. Recall below the baseline; 6 of 6 spot-checked descriptions hallucinated.
- R2 (image vector): not met on home. imgvec-qwen3vlemb2b, fused with RRF, gives image-content recall@5 0.316, equal to OCR only and 10.5 points below the best description variant. Peak RAM 22 GB and 25 s per picture on CPU fp32. Stage 2 is not built.
- Caveats: 19 image-content queries, so the gain is 2 queries. No page-labelled queries on home. The aws run waits for model approval and will confirm or overturn R1 there.
- Next: aws E0 run (granite-vision-5.0 and qwen3-vl only, after approval). Then S1 stage-1 core with granite-vision-5.0, with description requests issued directly so that errors and empty answers are counted (docling's picture-description enrichment hides them).

### Rerun with palmyra-vision 7B (2026-12-21)

The operator asked whether palmyra-vision 7B would describe pictures better than granite-vision-5.0. The E0 harness was
run again on the home catalogue (the same 28 queries and 137 pictures, k = 5, reranker on, seed 0, temperature 0, the
E0 prompt, max tokens 1000), with the OCR baseline and granite-vision-5.0 run again the same day, so that the three rows
compare like with like. Variant `desc-palmyra7b` in `utils/rag_mm_bench.py`.

| Corpus | Variant | recall@5 | MRR | s/image | Peak RAM | Empty / errors / length stop (of 137) |
|---|---|---|---|---|---|---|
| home | ocr | 0.536 (IC 0.316, TC 1.000) | 0.420 (IC 0.224, TC 0.833) | 7.7 (OCR) | 4547 MiB | n/a |
| home | desc-granite5-4b | 0.607 (IC 0.421, TC 1.000) | 0.492 (IC 0.330, TC 0.833) | 7.9 OCR + 1.4 VLM | 4551 MiB | 0 / 0 / 0 |
| home | desc-palmyra7b | 0.536 (IC 0.316, TC 1.000) | 0.444 (IC 0.259, TC 0.833) | 7.9 OCR + 3.0 VLM | 4146 MiB | 0 / 0 / 0 |

- The model: the Hugging Face checkpoint `Writer/palmyra-vision` is Molmo-7B-D-0924 (allenai, Apache-2.0) under
  another name: the same 585 tensor names and configuration, and the same SHA-256 for each of the seven weight shards.
  Its repository declares no licence. It is stored as FP32 (8.0B parameters, about 32 GB) and needs its custom code
  (`trust_remote_code`). Neither llama.cpp nor Ollama supports the architecture, and there is no GGUF, AWQ or GPTQ
  build of it under that name; vLLM serves it as MolmoForCausalLM.
- Recall: palmyra-vision gives image-content recall@5 0.316, equal to OCR only and 10.5 points below granite-vision-5.0.
  It ranks two chart queries first that granite ranks second and fourth, and misses three that granite finds, one
  of them a query that OCR alone ranks first.
- Faithfulness: on dense dashboards and tables palmyra-vision misreads the visible text (titles and axis labels
  misspelt, a table described as a bar chart, months and years that the picture does not show); granite-vision-5.0
  reads the same pictures correctly. Checked by eye on one picture, and by comparing the two descriptions on the
  pictures of the queries that changed.
- Decision: palmyra-vision is not adopted. granite-vision-5.0 stays the pinned description model (D86).
- Runtime notes (the setup was removed after the run):
  - The checkpoint's image preprocessing imports tensorflow on a resize path it does not use (the default is
    torch-bilinear), and transformers refuses remote code whose imports are missing. The local copy wrapped that import
    in try/except.
  - FP8 weights take 8.5 GiB on the GPU and 278 s to load from the NAS. At `--gpu-memory-utilization` 0.72 vLLM has no
    room for its KV cache; at 0.90 Ollama's bge-m3 has 156 MiB left, and its runner aborts on the GPU instead of
    falling back to the CPU; 0.85 leaves room for both.
  - The OCR and granite-vision-5.0 rows match the 2026-12-08 runs (the same recall; MRR within 0.013).

### Log entries

#### 2026-12-08

- Branch `multimodal-RAG` and its worktree were created from `main` at `cb8af0b`.
- Research summary (`RESEARCH.md`):
  - ViDoRe V3: visual retrievers score 52 to 60 NDCG@10, against 41.3 for the text retriever bge-m3.
  - In that paper, descriptions did not improve the text pipeline.
  - Ollama has no multimodal embeddings (Ollama issue 5304). The image vector therefore runs through Transformers.
  - docling offers `PictureDescriptionApiOptions`, which calls an OpenAI-compatible endpoint, here Ollama.
- The plan `docs/multimodal-RAG--Implementation-plan.md` was approved by the operator.
- Approval for the first description model requested; reference recorded in the aws instance repository's private handover. Corporate and instance items tracked in private handovers with denylists (plan section 8).

#### 2026-12-08 — home runs and runtime changes

- Ollama on the home registry host upgraded 0.21.0 to 0.40.18, to match the aws registry. The registry was stopped for about 5 minutes; its health check passed afterwards. A drop-in sets `OLLAMA_MAX_LOADED_MODELS=1` and `OLLAMA_CONTEXT_LENGTH=2048`.
- granite-vision-5.0-4b added as a third description model, `granite-vision-5.0:4b-q4km`. It is imported from IBM's official GGUF (Q4_K_M) with the bf16 projector, because the hub pull picked a signature file as the projector.
- Harness (`utils/rag_mm_bench.py`):
  - variant `desc-granite5-4b` added; default `--max-tokens` raised to 1000.
  - every picture is described through one recorded request with docling's request body and the same prompt. Docling's picture-description enrichment is not used: it drops the reasoning field and turns request errors into empty text. The result keeps the message content only, the reasoning length when returned, the finish reason and any error; empty and error counts are in the summary.
  - the harness describes all pictures while indexing and calls bge-m3 only after that, so the VLM and bge-m3 are not interleaved per picture.
  - the first `ocr` run failed at embedding: one image text was 2157 tokens, over bge-m3's 2048-token batch. Image text is now split with the text chunker. All four home runs were repeated after the fix; the failed logs stay on the host.
- Runs: sequential on the home registry host, one variant at a time, `--vlm-url` on the local Ollama. Result files are kept in a scratch directory outside the repository (not committed).
- Not yet run: the aws run (pending model approval) and the image-vector variant (step 10 of the plan, separate). The decision rules are not applied (step 11).

#### 2026-12-09 — image-vector variant (home)

- Executor: Claude Haiku 5.5 (step 10 of the plan, variant `imgvec-qwen3vlemb2b` only).
- Scratch environment on the registry host, separate from the registry's own Python environment: Transformers 5.5.4 (not 5.27, which conflicts with docling's huggingface-hub pin), sentence-transformers 5.7.0, torch 2.15.0 CPU build. The docling, docling-core, docling-ibm-models, docling-parse, numpy, pillow, pypdfium2 and opencv-headless versions match the registry's own environment, so the OCR text is identical to the `ocr` run (137 of 137 pictures, 367 chunks in both).
- Harness fixes after the first run, per the model card's Sentence Transformers usage:
  - the image input is a PIL image; a `file://` URI is rejected by the processor;
  - the model is loaded with `dtype` (the `torch_dtype` name is deprecated in Transformers 5).
- Model check: text-only encoding through sentence-transformers reproduces the card's printed example similarities (0.8158 and 0.5195, the card's 2048-dimension output).
- The first full run was discarded: docling's layout model could not be found in the offline cache, so every picture's OCR text was empty (137 errors). The run was repeated after linking the two cached docling model repositories into the scratch cache. A second run was discarded when the OCR text differed from the `ocr` run (docling-core 2.110 instead of 2.73); the versions were then aligned and the run repeated. Only the final run is recorded.
- Result: recall@5 0.536 overall, the same as the `ocr` variant; MRR 0.414 against 0.412. Image-content recall 0.316 (unchanged), MRR 0.215 against 0.213. Text-control unchanged at 1.000.
- Reading: with reciprocal-rank fusion over the text and image lists, the image vector moves the ranking but not the file-level recall on this catalogue. The image vector alone was not measured, so this run does not show whether the image vector ranks the right pictures first.
- Cost: image embedding took 3430 s for 137 pictures (25 s per picture, CPU fp32, 8 threads, with the registry in use). Peak RSS of the harness process 22048 MiB. The OCR timings differ between the `ocr` run (8.4 s per picture) and this run (5.6 s per picture) because the host load differed; the OCR text is identical.
- Result file kept in the scratch directory, not committed.

## S1 — stage 1, core

### 2026-12-09 — S1 decisions and phase A

- Executor: Claude Haiku 5.5 (phase A and this entry).
- Decisions: protocol p2 is p1 plus picture chunks. Pictures come from PDF, DOCX and PPTX items, and standalone
  png, jpg and jpeg files only where a registry admits them (aws admits them; home does not, its crawl roots hold
  far more image files than its index). A picture is kept when its shorter side is at least 64 px and its top
  classifier label is not logo, icon, signature, qr_code, bar_code or stamp. The description model is granite-vision-5.0
  4B (Q4_K_M), pinned in code with the E0 prompt, seed 0, temperature 0, max tokens 1000 and a 120 s timeout. Requests
  are direct, so a failure leaves an OCR-only picture chunk (generated false). Text chunks are byte-identical to p1.
  Picture chunks carry the real page (PDF) or slide (PPTX), and 0 for DOCX and standalone images. `image_description.server_url`
  is required on registries. Merge text: plan §9.
- Built: phase A, commit 26cfa67 on the branch. Test suite 3064 passed.
- Verified: the markdown text of PDF, DOCX and PPTX items is byte-identical to p1, the PDF case with the real
  classifier and layout weights. PPTX picture chunks carry the slide number. DOCX picture chunks carry page 0.
- Model weights: docling's picture classifier (docling-project/DocumentFigureClassifier-v2.5) and the layout
  weights are downloaded on first use, about 538 MB together. They are pre-fetched on registry hosts before
  deployment (S1-home step 3).
- Cost: PDF parse takes about 10 s with picture work, against 3 s for p1 on the aws host.
- Not yet done: S1-aws and S1-home. No registry was changed by this step.

- 2026-12-09 (Claude Haiku 5.5, Actor): finding on aws: the p1 to p2 bump re-submitted every p1 item (Claude sessions,
  md, yaml and the rest), though p2 changes only pdf, docx, pptx and standalone png, jpg and jpeg. Fix: a version
  declares the file types it changed (ragnart/schema.py `PIPELINE_CHANGED_TYPES`, `needs_resubmission`); rule (c), the
  migration tick, the endpoint's re-submission and the watchdog's migration count use it. Finding on aws: standalone
  images were not classified, so an 80 px app icon was described; they now pass the classifier and the skip filter
  of document pictures (ragnart/ingest.py `_classify_image`). Open: items already written as p2 for standalone images
  keep the unclassified result until re-ingested; a p3 declaring png, jpg and jpeg would re-submit them.

#### 2026-12-09 — S1-aws

- Executor: Claude Haiku 5.5 (Actor).
- Deployed to the aws checkout, detached: 1d47fc4, then 37852c7.
- The first NAS run re-submitted every p1 item, including Claude sessions. Fix: the file-type rule in 37852c7
  (`PIPELINE_CHANGED_TYPES`, `needs_resubmission`).
- Notebook resources were migrated by the manual procedure (plan §6, "Migrating notebook resources to a new pipeline
  version"): 2 notebooks, 9 resources.
- Result: 57 picture chunks (29 png, 21 pptx, 5 pdf, 2 docx). All descriptions returned, 0 failures. PPTX slide and
  PDF page numbers are present.
- Live queries: a query on what a slide or chart shows ranks the picture chunk first (three slide or chart queries and
  one PDF chart query).
- Fixed: the import in `utils/rag_search_cli.py` (also broken on main).
- S1-aws definition of done met (plan §6, S1-aws). Open items for S1 are in plan §6, "S1 — open items".

#### 2026-12-09 — commit polls a recorded request

- Executor: Claude Haiku 5.5 (Actor).
- `ragnart/notebook.py`: a submitted item records its `request_id` in the index (an optional field; format stays 2). The
  next `commit` polls a pending item's request once instead of re-submitting it (`_poll_pending`). Tests in
  `tests/test_notebook_commit.py`. Full suite green.

#### 2026-12-09 — S1-home — install and first tick

- Executor: Claude Haiku 5.5 (Actor).
- aws moved to 2ca4df4 (the commit polls a pending item's request).
- home runs the branch from its worktree. Four processes (search, ingestion API, intake, NAS run) start through systemd
  drop-ins. Verified: each process imports the branch code, and the registry reports p2.
- Before the change: a snapshot pair was taken; the picture-classifier weights were fetched; config set
  `image_description.server_url`, NAS-run version re-submission off (cap 0), and no image extensions.
- Bench (14 queries): 9 of 14 expected files found before the deploy and 9 of 14 after it, in two captures. 12 of 14
  top-5 lists are identical between the two captures; the other differences are RRF tie order, seen before on this
  registry. No query lost its expected file.
- Watchdog: the probe's Python snippet held a single quote that ended its bash string, so the first run failed. Fixed
  in c8b5980, with tests that run the real snippet. Every 10-minute run since then reports OK.
- First migrate tick (50 per hour, at :30): 1,845 affected documents found, 50 re-submitted, 1,795 remaining. About
  11,800 items of unaffected types were left alone. The queue drained in about 15 minutes, with 0 description failures
  and 0 intake failures. GPU use 6.7 of 12.2 GB. Affected older points went from 67,977 to 67,181; points grew by 376
  net. The following normal NAS run was clean with version re-submission off.
- Projection: about 37 ticks, so about 37 hours. The picture chunks so far suggest a total growth well below the
  +25k to +40k estimate.
- Operating note: while the home registry runs from the worktree, an edit to its code reaches the home intake at its
  next run. Larger code changes go to a separate worktree and reach home by commit.

#### 2026-12-09 — S1-home — docling stack level with aws; checkpoint 2

- The docling stack differed between the registries: docling 2.89.0 on both, but home had docling-core 2.73.0,
  docling-ibm-models 3.13.0 and docling-parse 5.9.0 against 2.108.0, 3.15.0 and 5.11.0 on aws; the project pinned only
  docling. A measurement on 14 home documents (old stack against new, scratch venv): text byte-identical in 4 of 13,
  small differences in 9, one deck much longer; chunk counts equal in 12 of 13; pictures and classifier labels
  identical in all 13; one document fails on both; the model revisions are the same.
- Home was brought level mid-migration (p2 re-ingests every document type docling parses, so the remaining documents
  get the new stack): the intake, NAS-run and migrate timers and the running intake were stopped (its claimed requests
  are reset by the next run), the four packages installed with the dependencies pip added (doclang, opencv-python 5.1,
  requests 2.34.2), search and the ingestion API restarted, the registry reported p2, the timers resumed. Ingestion
  paused about 7 minutes. The package list before the upgrade is kept as the rollback set. 211 documents migrated
  before the upgrade carry the older stack's text; they are listed in the home instance repository.
- A first attempt failed cleanly (an extra pin conflicted with a docling-core requirement; nothing changed). Restarting
  the migrate timer fires one tick at once.
- Checkpoint 2 (7 ticks): 1,545 of 1,845 documents remaining, affected older points 63,252 (from 67,977), points
  +5,033 since the start and at most 330 in a 10-minute window, 0 description and 0 intake failures, 0 alerts.
  Projection: about 31 more ticks.

## p3 — 2026-12-09

- Executor: Claude Opus 5.5 (Brain); Haiku 5.5 (Actor), Sonnet 5 (Planner, Reviewer).
- Decisions (plan §6, "p3 — `.html` through docling"; merge text D87 in plan §9):
  - Protocol p3 is p2 plus `.html` parsed by docling's HTML converter. The converter is `build_html_converter()` in
    ragnart/capture.py, the builder web capture uses too; ragnart/ingest.py uses it through `_html_markdown`.
  - The markdown is exported with `blocked_meta_names={"classification"}`. No picture is taken from HTML: its images are
    pixel-less placeholders, so none is extracted, classified or described. `<!-- image -->` lines stay.
  - `.html` stays outside `_DOCLING_TYPES`, so it keeps the text-like admission checks (size cap on the raw bytes, NUL
    sniff, U+FFFD ratio). A docling failure fails the item; there is no raw fallback.
  - `PIPELINE_CHANGED_TYPES` for p3 is `{html}`. The model stays bge-m3.
  - pyproject.toml pins the docling sub-packages exactly next to docling 2.89.0: docling-core 2.108.0,
    docling-ibm-models 3.15.0, docling-parse 5.11.0. Two registries had resolved different versions at install time.
- Test result: full suite 3182 passed, 3 skipped.
- Test changes:
  - Tests that monkeypatched a hypothetical future version as `p3` now use `p4`, because `p3` is the current version.
  - `"p2"` literals that mean the current version now use `CURRENT_PIPELINE_VERSION`. Literals that name p2 itself stay.
  - New tests in `tests/test_ingest_html.py`.
- Code commit: `7e30e14` (branch multimodal-RAG-p3). Review: PASS; the reviewer re-ran the suite and traced the
  bytes-upload path (notebook resources) for `.html` to the docling parse.
- Rollout, aws registry (2026-12-09, `b7fd059` detached; rollback target `2ca4df4`):
  - Snapshot pair taken first. `ragnart-search` and `ragnart-ingest-api` restarted; `/v1/info` on both reports `p3`.
    No package installed: the venv already held the pinned docling set.
  - One NAS run re-submitted the 2 local `.html` files (`version_resubmitted=2`) and nothing of p2's types.
  - Notebook resources, by the manual procedure (plan §6): 9 in one notebook, 1 in the other; `commit` returned all
    10 indexed, 0 failed, with no confirm step needed.
  - Result: `.html` points 2,147 → 123, all `p3`; no chunk holds markup tags; the page text is kept. A live query on a
    page's content returns HTML pages as the top 5 results.
- Rollout, home registry: after its p1→p2 migration (plan §6, p3, second registry).

#### 2026-12-10 — p3 on home; CF-9 integrated; merge into main

- p3 deployed on home at 23:11 (the branch fast-forwarded to the p3 line, search and the ingestion API restarted,
  `/v1/info` reports p3). One migrate job now covers both versions: 2,068 items found (1,545 of p2's types, 523 HTML).
  First ticks: 0 description, intake or HTML failures; three HTML items went from 27 raw points to 10.
- CF-9 (on main, 86875f5) merged into the branch without conflicts; full suite 3,229 passed.
- Merged into main: the design rows D86 (p2) and D87 (p3), the §13.3 answer and the payload fields are in
  `docs/RAGNART-design.md`; `docs/Open-issues.md` drops the CF-2 item (built) and gains five items found on 2026-12-09.
  Scrub gate: the guard with both private denylists passed; the branch history's added lines carry no denylist, host
  or user pattern.


## D88 built: big-file intake — 2026-12-10

- Executor: Claude Opus 5.5 (Brain); Haiku 5.5 (Actor). Built on branch worktree-big-files.
- Decision (design §14, D88): a workflow inside pipeline p3. No new pipeline version, no changed file types, no
  re-submission. Every docling conversion runs in a supervised child process under a memory budget; a large pdf or
  pptx that does not fit is split into page windows by sequential halving; an item that still fails is unprocessable
  and final until its file changes.
- Measurement before code: six pdf files and one pptx file, page slices of several sizes, each in a fresh process, with
  picture images on and off, a seam check and a whole-deck peak. The results were reviewed with the operator at the
  checkpoint, before any code was written.
  - Peak memory of one conversion is a model baseline of about 2.3 to 4.9 GB plus about 12 to 30 MB per page for the
    p3 pdf options. Run-to-run noise on identical input reaches about 1.7 GB, so the page count predicts a whole
    conversion only loosely. This is why D88 tries the whole document and adapts by halving, instead of predicting.
  - Picture images on and off were not separable from that noise at 75 to 150 pages. D88 does not depend on it.
  - Seam effect: a paragraph across a window boundary is split in two (one blank line added). Everything else,
    pictures included, is identical. Accepted as p3.
  - Within one process, memory after a conversion stays above its starting size (about +440 MB after one conversion,
    about +870 MB after two, growing). This is why a child is recycled after a job above its threshold.
  - A 75-slide, 25 MB deck peaked at about 1.8 GB converted whole.
  - The 10-page split floor costs about 0.3 GB above the baseline, so the floor is reached only by a pathological
    page, not by ordinary growth.
- Built:
  - `ragnart/conversion.py` (new): the child job (`run_conversion_job`), the window join (`join_windows`), `ChildSlot`
    (one spawned child per worker, recycled by the rule: after a window job, after a resource failure, or above
    min(25% of the budget, 2 x its warm size)), `ConversionSupervisor` (a sampler thread, one second, that kills the
    largest child above the budget), `page_count` (pypdfium2, python-pptx, counted in the parent), `convert_item`
    (whole first, then halving; breaker state and picture numbering carried across windows), `UnprocessableError` with
    its attempt log, and `conversion_settings`.
  - `ragnart/ingest.py`: every docling type goes through `convert_item` when a `ConversionContext` is given; text-like
    types stay in process. Old points are deleted only on a final outcome (`_delete_item_points` with the new ids kept
    on success). The former delete before the write is removed.
  - `ragnart/intake_worker.py`: owns the supervisor (started after the lock, stopped in a `finally`), one child slot per
    drain worker, logs an unprocessable request at ERROR with its attempts, and ends the run with a summary line
    (completed, ignored, failed, unprocessable) and one line per unprocessable item.
  - Store migration 10: `intake.interrupted_count`. `reset_processing_intake` returns (reset, unprocessable); a request
    interrupted twice becomes `failed` with `unprocessable: interrupted twice`.
  - `ragnart/schema.py`: `UNPROCESSABLE_PREFIX` and `is_unprocessable`. The endpoint's `plan_actions` re-sends an
    unprocessable failed row only on a content-hash change. The NAS poll (`ragnart/sync_poll.py`) marks an
    unprocessable failed answer `ignored`, so an mtime change re-pends it, and counts it apart.
  - Configuration: `rag.conversion.memory_fraction` (0.8), `timeout_s` (3600), `split_min_pages` (10), read like
    `rag.admission`, documented in `example/registry/ragnart.yaml.example`. `psutil` is declared in the registry extra.
- Open issues closed (`docs/Open-issues.md`, §1 and §2, by title):
  - "A request that kills the intake worker is retried on every run, without limit": closed by the interrupted-run
    counter (store migration 10) and the unprocessable outcome.
  - "Intake memory: how many workers and what cap a registry host needs": closed by the supervised children and the
    budget. Host memory is bounded by D88, whatever the device.
- Tests: targeted suites per phase passed (conversion child, slot, supervisor, halving, delete-after-final, intake
  worker, store migrations, settings, sender finality); the full suite is the review step.
- Not covered: the finality of an unprocessable item covers the endpoint and NAS senders only.
- Commits on the branch: a51ca83 (step 3), cb8ed47 (step 4), 4ab2442 (step 5), 9ec43a4 (phase B), 3192fe8 (phase C),
  4d1949d (phases D and E), bb3e53d (phase F), and the docs commit for this entry.

## S1 migration done on home — 2026-12-12

- The home registry is on p2 for pdf, docx, pptx and images and on p3 for html. At the end, one point remained on p1
  of the p2 types and none of html. The migration ran from the temporary migrate job, at 50 to 100 items per tick and
  75 at the end, with the watchdog; the job, the watchdog units and `scripts/ragnart-watchdog.sh` are removed.
  `rag.nas_ingest.resubmit_batch_size` stays 0 on that registry.
- What the migration changed in the core along the way:
  - D88, the large-file intake (2026-12-10), after an intake run took the host out of memory.
  - 605df9e: the cause chain of a conversion failure is reported, an empty error message is replaced by the exception
    type, and a transient error is requeued once.
  - fbc225c: each conversion child has its own torch compile cache (a cache truncated by a killed child failed every
    later item). A docling pipeline failure is retried once in a fresh child and then fails the item, without
    splitting.
  - b2db286 (D89, D90): `_is_transient` matches a child's `type_name`, so a description timeout from a child is
    requeued.
- Open after the migration, in `docs/Open-issues.md`: the shared budget splitting or failing a document because of its
  neighbours; a child's CUDA out-of-memory counted as host memory; one transient requeue not enough for a long,
  picture-heavy document. The items that failed for these reasons were re-queued at the end, each
  after checking that no newer request existed for the same key.
