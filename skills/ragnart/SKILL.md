---
name: ragnart
description: Ask questions of the current RAGNART notebook, search the registries named with @ (from this host's client card), list those registries, and show notebook status — /ragnart ask <question>, /ragnart search @<registry> … <free text>, /ragnart registry list, /ragnart status. Use when the working directory is inside a ragnart project folder, or when the operator names a registry with @.
---

# /ragnart — the notebook's librarian and the client of the registries

Design reference: `docs/RAGNART-design.md` §8.1 (scope and grounding), §8.3 (status line and the no-hit stop),
§8.8 (the API), §2.4.3 (the client). The `/rag` command is retired (v0.4b S3): `/ragnart search` replaces it.

Rules for the whole skill:

- Every registry call is made by the `ragnart` CLI: `ragnart search` and `ragnart registries`. The CLI reads the
  client card and the secret files itself. This skill never reads the card or a secret file, and never puts a secret
  on a command line. A 401 means the secret was refused: report it, and do not look for the secret.
- Grounding is `strict`: answers come only from good hits in the CLI's output. The verdict (good_hits, the scope
  echoed, reranked) comes from the registry. Never judge relevance yourself, and never copy a score into a status line.
- Never invent a registry name or a scope term. Use only the names the operator typed, the names
  `ragnart registries --names` lists, and the scope terms of `ragnart search`.
- Status line format, for every registry: `[ragnart · <registry> · scope <scope> · good_hits N · reranked yes|no]`,
  built from the registry's echo, as the CLI prints it.

## ask <question> [--scope <term>]

Inside a notebook, the question is asked of the notebook's own registry.

1. Run `ragnart where`. It prints three tab-separated fields: `<name>`, the notebook folder, and `<registry>`, the
   registry the notebook's index belongs to. If it fails (exit 1, "not inside a ragnart project"), stop and tell the
   operator that this folder is not a ragnart project. Do not search.
2. The notebook's registry is the third field of that line, `<registry>`. Use it directly, without asking.
3. Make ONE search. The scope is the notebook's own name, `name:<name>`, unless the operator passed `--scope`.
   Never choose another scope yourself. Put the question in double quotes, and do not start it with `@`:

   ```bash
   ragnart search @<registry> --scope name:<name> --json "<question>"
   ```

   With an operator `--scope <term>`, pass `--scope <term>` instead of `--scope name:<name>`.

   With `--ext`, the operator asks to widen beyond the notebook's own registry. Then the search covers every registry
   on the card, and the call is `ragnart search @all --scope name:<name> --json "<question>"`, in place of the
   single-registry call above. Show the per-registry blocks as in `search`, one for each registry.
4. Read the JSON: `registries[0]`. If its `status` is not `ok`, show its block as the CLI prints it, `[ragnart ·
   <registry> · unreachable (…)]`, `401 (secret refused)`, or `error (…)`, then stop. Do not answer.
5. Start the answer with the status line, built from that entry's `echo`, `good_hits` and `reranked`.
6. If `good_hits` is 0, or `reranked` is false, reply with the status line and exactly this text, then stop:

   `No good hits in this scope. You may widen it: /ragnart ask <question> --scope <term>, or /ragnart search @<registry> <question> --scope <term>.`

7. Otherwise, answer ONLY from the results whose `evidence` is true (the first `good_hits`; the others are not
   evidence). Rules:
   - Cite every statement as `[<registry>/<label>]`. When the hit has no label, cite `[<registry>/<id>]`.
   - End with a sources list, one line per cited hit: `[<registry>/<label>] — <source_path>`.
   - Use no outside knowledge. Under `strict`, a statement without a citation is a fault.
   - If the passages do not answer the question, say so plainly. Do not guess.

## search @<registry> … <free text>

The operator types the registries, then the question in plain words. The registries are the `@` tokens, exactly
as typed. `@all` is every registry on the card. There is no default registry.

1. Registries: take the `@` tokens as typed. Never infer or add a registry. If the operator gave no `@` token,
   ask which registry or registries to use, and stop.
2. Map the rest of the sentence to the flags of `ragnart search`, and no others:
   - `--scope <term>`: `all`, `name:<notebook>`, `source:<id>`, `tag:<key>=<value>`, or `<source>:<path>`. The default
     is `all`. For example, "in my Claude sessions" maps to `--scope source:<id>`, where `<id>` is the `source`
     of the `claude_code` connector of that registry. Find it under `sources` in `ragnart registries --json`. This is
     a live call on purpose: the sources come only from the live check, which contacts the registry, so `--names`
     cannot supply them.
   - `--top-k N`, `--file-types TYPE`, `--rerank` or `--no-rerank`, `--max-hits-per-source N`.
   - When a phrase maps to nothing, or to more than one source, ask the operator. Never invent a scope term or a
     source id.
3. Show the exact command line you will run, for example `ragnart search @home @aws --scope source:<id> "<question>"`.
   Then run it, in its text form, without `--json`.
4. Show the per-registry blocks exactly as the CLI printed them, in the order it printed them. Do not merge them.
   Each block starts with its status line.
5. Answer from good hits only: the hits marked `evidence`, in each block. Cite each one as `[<registry>/<label>]`.
   Say which registry each statement comes from. Blocks that are `no good hits`, `unreachable`, `401` or `error`
   contribute nothing; say so for each.
6. The CLI exits 3 when some named registry did not answer. Say which, and why, from its block.

## registry list

Run `ragnart registries` and show its output as it is. It checks each registry on this host's card live: reachable,
secret accepted or refused, the name it reports, its pipeline and models, its sources and its notebooks. A warning
line means the registry's own name differs from the card's key; report it. Exit 3 means some registry did not
answer. Do not read the card to answer this.

## status

Run `ragnart status` and show its output. Inside a notebook it prints the notebook's files with their labels and
outcomes. Outside one it prints the queue view.

## pages: add a web page the operator asks for

1. Fetch the page with WebFetch.
2. Save WebFetch's output, as it is, to a new temporary `.md` file (for example `mktemp --suffix=.md`).
3. Run `ragnart add <that file> --page-url <url> --fetched-at <time>`, where `<time>` is the fetch time as an
   ISO-8601 string with a UTC offset, for example `date -u +%Y-%m-%dT%H:%M:%S+00:00`.
4. Report the outcome line that `ragnart add` prints (label, outcome, path). Exit 1 means the registry refused or failed
   the page.

Adding a page changes neither the scope nor the grounding.
