---
title: "RAGNART -- contributor notes"
created_at: 2026-12-07--19-28
created_by: Claude Code (Claude Haiku 5.5 via /brain Actor, Claude Opus 5.5 orchestrating)
updated_by: Claude Code (Claude Opus 5.5, 2026-12-08 -- pointer to the Order); Claude Code (Claude Haiku 5.5 via Actor, 2026-12-16 -- lf-batch-4 LF-12: the pointer names the live-fix paragraphs of §6 and docs/Open-issues.md)
updated_at: 2026-12-16--19-15
context: >
  Written in the external-systems session (2026-12-07, session 20261207T163530Z-18118), when the operator decided how
  documentation is split between this public repository and the private side repositories of each instance. It states
  the documentation-placement rule (D76 in docs/RAGNART-design.md §14) for contributors and agents working in this
  repository.
---

# RAGNART -- contributor notes

Where work stands and what is next: `docs/Implementation-plan.md` §6 (the live-fix paragraphs at the end of its CF-5 section
are the latest state), and `docs/Open-issues.md` for what is still open.

## Documentation placement: core and side repositories

This repository holds RAGNART's functionality only (D60, D65, D76 in `docs/RAGNART-design.md` §14): code, generic
scripts that read every value through the configuration, and the templates under `example/`. It names no
instance's hosts, paths, people, corpus or notebooks, and no employer or employer's tool.

An instance is described in its own private side repository, `RAGNART-<role>-<name>`:
- `RAGNART-registry-<name>`: a registry's configuration, service units, installer and runbooks.
- `RAGNART-source-<name>`, `RAGNART-client-<name>`: a source or client deployment.
- `RAGNART-external-systems-<name>`: the catalogue, access paths and overlay skill for the external systems an
  instance's sessions reach (D72 to D76).

Documentation is biased toward this repository: write it here unless it cannot be public; a side repository holds
only that remainder. The dependency points one way: a side repository may name the registry and core concepts it
builds on, a registry repository may name core concepts, and this repository never names a side repository.
Decisions: `docs/RAGNART-design.md` §14. Open questions: `docs/Open-issues.md`.
