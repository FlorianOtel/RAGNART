---
name: ragnart
description: Ask questions of the current RAGNART notebook, search the registrars named with @ (from this host's client card), list those registrars, and show notebook status — /ragnart ask <question>, /ragnart search @<registrar> … <free text>, /ragnart registrar list, /ragnart status. Use when the working directory is inside a ragnart project folder, or when the operator names a registrar with @.
---

# /ragnart — the notebook's librarian and the client of the registrars

Design reference: `docs/RAGNART-design.md` §8.1 (scope and grounding), §8.3 (status line and the no-hit stop),
§8.8 (the API), §2.4.3 (the client). The `/rag` command is retired (v0.4b S3): `/ragnart search` replaces it.

Rules for the whole skill:

- Every registrar call is made by the `ragnart` CLI: `ragnart search` and `ragnart registrars`. The CLI reads the
  client card and the secret files itself. This skill never reads the card or a secret file, and never puts a secret
  on a command line. A 401 means the secret was refused: report it, and do not look for the secret.
- Grounding is `strict`: answers come only from good hits in the CLI's output. The verdict (good_hits, the scope
  echoed, reranked) comes from the registrar. Never judge relevance yourself, and never copy a score into a status line.
- Never invent a registrar name or a scope term. Use only the names the operator typed, the names
  `ragnart registrars --names` lists, and the scope terms of `ragnart search`.
- Status line format, for every registrar: `[ragnart · <registrar> · scope <scope> · good_hits N · reranked yes|no]`,
  built from the registrar's echo, as the CLI prints it.

## ask <question> [--scope <term>]

Inside a notebook, the question is asked of the notebook's own registrar.

1. Run `ragnart where`. It prints `<name>`, a tab, and the notebook folder. If it fails (exit 1, "not inside a
   ragnart project"), stop and tell the operator that this folder is not a ragnart project. Do not search.
2. Find the notebook's registrar. Run `ragnart registrars --names`: it reads only the client card, makes no request to
   any registrar, and prints one name per line. Count the names.
   This is a stopgap until S4 records each notebook's registrar in `.ragnart/index.json`:
   - If the card names exactly one registrar, that registrar is used, without asking.
   - If it names more than one, ask the operator which one, and stop until they answer. Never choose.
3. Make ONE search. The scope is the notebook's own name, `name:<name>`, unless the operator passed `--scope`.
   Never choose another scope yourself. Put the question in double quotes, and do not start it with `@`:

   ```bash
   ragnart search @<registrar> --scope name:<name> --json "<question>"
   ```

   With an operator `--scope <term>`, pass `--scope <term>` instead of `--scope name:<name>`.
4. Read the JSON: `registrars[0]`. If its `status` is not `ok`, show its block as the CLI prints it, `[ragnart ·
   <registrar> · unreachable (…)]`, `401 (secret refused)`, or `error (…)`, then stop. Do not answer.
5. Start the answer with the status line, built from that entry's `echo`, `good_hits` and `reranked`.
6. If `good_hits` is 0, or `reranked` is false, reply with the status line and exactly this text, then stop:

   `No good hits in this scope. You may widen it: /ragnart ask <question> --scope <term>, or /ragnart search @<registrar> <question> --scope <term>.`

7. Otherwise, answer ONLY from the results whose `evidence` is true (the first `good_hits`; the others are not
   evidence). Rules:
   - Cite every statement as `[<registrar>/<label>]`. When the hit has no label, cite `[<registrar>/<id>]`.
   - End with a sources list, one line per cited hit: `[<registrar>/<label>] — <source_path>`.
   - Use no outside knowledge. Under `strict`, a statement without a citation is a fault.
   - If the passages do not answer the question, say so plainly. Do not guess.

## search @<registrar> … <free text>

The operator types the registrars, then the question in plain words. The registrars are the `@` tokens, exactly
as typed. `@all` is every registrar on the card. There is no default registrar.

1. Registrars: take the `@` tokens as typed. Never infer or add a registrar. If the operator gave no `@` token,
   ask which registrar or registrars to use, and stop.
2. Map the rest of the sentence to the flags of `ragnart search`, and no others:
   - `--scope <term>`: `all`, `name:<notebook>`, `source:<id>`, `tag:<key>=<value>`, or `<source>:<path>`. The default
     is `all`. For example, "in my Claude sessions" maps to `--scope source:<id>`, where `<id>` is the `source`
     of the `claude_code` connector of that registrar. Find it under `sources` in `ragnart registrars --json`. This is
     a live call on purpose: the sources come only from the live check, which contacts the registrar, so `--names`
     cannot supply them.
   - `--top-k N`, `--file-types TYPE`, `--rerank` or `--no-rerank`, `--max-hits-per-source N`.
   - When a phrase maps to nothing, or to more than one source, ask the operator. Never invent a scope term or a
     source id.
3. Show the exact command line you will run, for example `ragnart search @home @aws --scope source:<id> "<question>"`.
   Then run it, in its text form, without `--json`.
4. Show the per-registrar blocks exactly as the CLI printed them, in the order it printed them. Do not merge them.
   Each block starts with its status line.
5. Answer from good hits only: the hits marked `evidence`, in each block. Cite each one as `[<registrar>/<label>]`.
   Say which registrar each statement comes from. Blocks that are `no good hits`, `unreachable`, `401` or `error`
   contribute nothing; say so for each.
6. The CLI exits 3 when some named registrar did not answer. Say which, and why, from its block.

## registrar list

Run `ragnart registrars` and show its output as it is. It checks each registrar on this host's card live: reachable,
secret accepted or refused, the name it reports, its pipeline and models, its sources and its notebooks. A warning
line means the registrar's own name differs from the card's key; report it. Exit 3 means some registrar did not
answer. Do not read the card to answer this.

## status

Run `ragnart status` and show its output. Inside a notebook it prints the notebook's files with their labels and
outcomes. Outside one it prints the queue view.

## pages: add a web page the operator asks for

1. Fetch the page with WebFetch.
2. Save WebFetch's output, as it is, to a new temporary `.md` file (for example `mktemp --suffix=.md`).
3. Run `ragnart add <that file> --page-url <url> --fetched-at <time>`, where `<time>` is the fetch time as an
   ISO-8601 string with a UTC offset, for example `date -u +%Y-%m-%dT%H:%M:%S+00:00`.
4. Report the outcome line that `ragnart add` prints (label, outcome, path). Exit 1 means the registrar refused or failed
   the page.

Adding a page changes neither the scope nor the grounding.
