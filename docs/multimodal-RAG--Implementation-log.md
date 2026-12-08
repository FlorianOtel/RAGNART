---
title: "Multimodal RAG: implementation log (branch multimodal-RAG)"
created_at: 2026-12-08--22-56
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_at: 2026-12-08--23-15
context: >
  CF-2 (OCR and image description, docs/Implementation-plan.md CF-2, docs/Open-issues.md item "OCR and image description (CF-2) are parked") explored on branch multimodal-RAG in its own worktree; evaluate first (E0), build only if it proves its value; merge into main only when working and adding value; absorb-or-keep of these two docs decided at merge. Companion to docs/multimodal-RAG--Implementation-plan.md.
---

# Multimodal RAG: implementation log

## E0 — evaluation

### Models and runtime

To fill at E0.9.

| Model | Source | Ollama version | Digest | Host | GPU/CPU |
|---|---|---|---|---|---|
| qwen3-vl:4b | | | | | |
| granite3.2-vision:2b | | | | | |
| Qwen3-VL-Embedding-2B | | | | | |

### Results

To fill at E0.10.

| Corpus | Variant | recall@5 | MRR | s/image | Peak RAM |
|---|---|---|---|---|---|
| home | ocr | | | | |
| home | desc-qwen3vl4b | | | | |
| home | desc-granite2b | | | | |
| home | imgvec-qwen3vlemb2b | | | | |
| aws | ocr | | | | |
| aws | desc-qwen3vl4b | | | | |
| aws | desc-granite2b | | | | |
| aws | imgvec-qwen3vlemb2b | | | | |

### Decision

To fill at E0.11.

- R1 (description): to fill at E0.11.
- R2 (image vector): to fill at E0.11.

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
