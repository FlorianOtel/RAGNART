---
name: ragnart
description: Ask questions of the current RAGNART notebook, search the registries named with @ (from this host's client card), list those registries, and show notebook status — /ragnart ask <question>, /ragnart search @<registry> … <free text>, /ragnart registry list, /ragnart status. Use when the working directory is inside a ragnart project folder, or when the operator names a registry with @.
---

# /ragnart — the notebook's librarian and the client of the registries

Design reference: `docs/RAGNART-design.md` §8.1 (scope and grounding), §8.3 (status line and the no-hit stop),
§7.4 and D68 (the session state the status line shows), §8.8 (the API), §2.4.3 (the client). The `/rag` command is retired (v0.4b S3): `/ragnart search` replaces it.

Rules for the whole skill:

- Every registry call is made by the `ragnart` CLI: `ragnart search` and `ragnart registries`. The CLI reads the
  client card and the secret files itself. This skill never reads the card or a secret file, and never puts a secret
  on a command line. A 401 means the secret was refused: report it, and do not look for the secret.
- Grounding is `strict` by default (the `grounding` section says when it is `open`). Under `strict`, answers come only from good hits in the CLI's output, and, in `ask`, from the output of
  `ragnart collateral show` (the notebook's own consolidated summary, read directly). The verdict (good_hits, the
  scope echoed, reranked) comes from the registry. Never judge relevance yourself, and never copy a score into a
  status line.
- Never invent a registry name or a scope term. Use only the names the operator typed, the names
  `ragnart registries --names` lists, and the scope terms of `ragnart search`.
- Status line format, for every registry: `[ragnart · <registry> · scope <scope> · good_hits N · reranked yes|no]`,
  built from the registry's echo, as the CLI prints it.

## Session state (the status line)

The Claude Code status line shows the session's RAGNART state, which this skill records with a helper, `bin/ragnart-stage`
in this skill's own directory: `<this skill's directory>/bin/ragnart-stage`, where `<this skill's directory>` is the base
directory the harness reports when it loads this skill. Never write an instance path. Each call is one Bash command. Its
output is ignored; it always exits 0.

- A stage call that fails never blocks, delays or changes the answer or the command. Carry on.
- Without a session id in the environment, the calls do nothing.
- The arguments are exact: `stage <workflow> <stages-csv> <current-stage>` (three values); `enter-registry <registries-csv>
  "<scope>"` (two); `done <workflow> "<summary>"`; `registry-result <registry> "<result>"`; `grounding <strict|open>`; `exit`.

Notebook ask, stages `query,search,collateral,answer`:

- After `ragnart where` succeeds: `stage ask query,search,collateral,answer query`.
- Before the strict search: `stage ask query,search,collateral,answer search`.
- Before `ragnart collateral show`: `stage ask query,search,collateral,answer collateral`. When the route is search only,
  skip collateral by moving past it: `stage ask query,search,collateral,answer answer` in its place. The stage list still
  names collateral, so it reads as passed.
- Before the answer, or the no-good-hits text: `stage ask query,search,collateral,answer answer`.
- Last, however the answer ends: `done ask "good_hits K · via <route>"`. K is the count of good hits the registry
  returned, 0 when it did not answer. The route is `search` when only the search was read, or the collateral labels
  named in the status line, comma-separated (`via Collateral-1, Collateral-2`).

One-off search inside a notebook (`/ragnart search` run where `ragnart where` succeeds): it does not enter the registry
search workflow, so there is no `enter-registry`, and the session stays in the notebook workflow. Before the run:
`stage search query,@<a>,@<b>,answer @<a>`. After each block, in CLI order: `registry-result <name> "<result>"`, then
`stage search query,@<a>,@<b>,answer @<next>`, or `answer` after the last block. At the end:
`done search "@<a> <result> · @<b> <result>"`.

Registry search (outside every notebook, where `ragnart where` fails), stages `query,@<a>,@<b>,…,answer`:

- Before the run: `enter-registry "<a>,<b>" "<scope as typed>"`, then `stage search query,@<a>,@<b>,answer @<a>`. The
  first `/ragnart search` outside a notebook enters the workflow; each later one updates its registries and scope.
- After the run: `enter-registry "<a>,<b>" "<scope>"` again, with the scope as the first block's status line echoes it,
  so the badge shows the echo and not the typed term.
- After each block, in CLI order: `registry-result <name> "<result>"`, then `stage search query,@<a>,@<b>,answer @<next>`
  for the next registry, or `answer` after the last block. The result is `good_hits K` (K ≥ 1), `no good hits`,
  `unreachable`, `401` or `error`, as the block says.
- At the end, however the answer ends: `done search "@<a> <result> · @<b> <result>"`.

## ask <question> [--scope <term>]

Inside a notebook, the question is asked of the notebook's own registry. Specific questions are answered from the
strict search. Overview questions (a summary, what launched) score below the registry's threshold even on the right
passages, so they are answered from the notebook's collateral as well, read with `ragnart collateral show`.

1. Run `ragnart where`. It prints three tab-separated fields: `<name>`, the notebook folder, and `<registry>`, the
   registry the notebook's index belongs to. If it fails (exit 1, "not inside a ragnart project"), stop and tell the
   operator that this folder is not a ragnart project. Do not search. When it succeeds, record the stage (the session
   state section).
2. The notebook's registry is the third field of that line, `<registry>`. Use it directly, without asking.
3. The query. When the question is a follow-up that leans on the conversation ("and for storage?"), rewrite it into a
   standalone query from the conversation ("what launched for storage"), and use that. Otherwise the query is the
   question as typed.
4. Always make the strict search first, ONE search. Record the stage `search` before it runs. The scope is the notebook's own name, `name:<name>`, unless the
   operator passed `--scope`. Never choose another scope yourself. Put the query in double quotes, and do not start
   it with `@`:

   ```bash
   ragnart search @<registry> --scope name:<name> --json "<query>"
   ```

   With an operator `--scope <term>`, pass `--scope <term>` instead of `--scope name:<name>`.

   With `--ext`, the operator asks to widen beyond the notebook's own registry. Then the search covers every registry
   on the card, and the call is `ragnart search @all --scope name:<name> --json "<query>"`, in place of the
   single-registry call above. Show the per-registry blocks as in `search`, one for each registry.
5. Read the JSON: `registries[0]`. If its `status` is not `ok`, show its block as the CLI prints it, `[ragnart ·
   <registry> · unreachable (…)]`, `401 (secret refused)`, or `error (…)`, then stop. Do not answer.
   The good hits are the results whose `evidence` is true (the first `good_hits`; the others are not evidence). When
   `reranked` is false there are no good hits.
6. Also run `ragnart collateral show` (from the notebook, no argument) when either holds:
   - the search gave 0 good hits; or
   - the request asks for an overview or an enumeration: a summary, an overview, a recap, a list, "what is new",
     "what changed".

   Record the stage `collateral` before it runs, or `answer` when the route is search only (the session state section).
   It prints one section per collateral item, in label order. Each section starts with its status line, and the
   status line is the only section boundary (a `---` line belongs to the text): `[ragnart · <registry> · <name> ·
   summary from <label> · committed|uncommitted · fresh|stale (N resources changed since <time>: <labels>) ·
   all resources covered|N uncovered]`, then gives that item's full text. Read every section. Each item's staleness
   is its own, from its own line. The coverage clause is shared: N is the number of resources cited by none of the
   sections, and it is the same on every status line. After the last section, when N is not 0, comes one block headed
   `## Not yet in the collateral (N resources)` with each of those resources' label, path, page URL (when it has one)
   and text. Exit 1 means the notebook has no collateral; the answer is then search-only.
7. Status line, the first line of every answer, naming the route:
   - search only: `[ragnart · <registry> · scope name:<name> · good_hits K · reranked yes]` (with `reranked no` when
     the registry says so, and the operator's scope term when one was passed);
   - with the collateral: `[ragnart · <registry> · scope name:<name> · good_hits K · + <Collateral labels> ·
     committed|uncommitted · fresh|stale (N resources changed since <time>: <labels>) · all resources covered|N uncovered]`,
     naming every collateral item read, in the order printed. When the items all share one committed state and one
     staleness, name them together: `+ Collateral-1, Collateral-2 · committed · fresh · all resources covered`. When
     they differ, name each label with its own state, and keep the coverage clause once, for the group:
     `+ Collateral-1 · committed · fresh, Collateral-2 · committed · stale (2 resources changed since <time>:
     Resource-24, Resource-25) · 3 uncovered`. The `committed` state and the staleness are each item's own, never
     a union over the group. Copy the collateral part (labels, committed states, freshness, coverage) from the
     `collateral show` status lines. Never decide it yourself.

   When the query was rewritten in step 3, the next line is `query: "<rewritten>"`.
8. When a collateral item is stale, say so before the answer, and name its changed resources as its status line does.
   Stale means the collateral is not guaranteed to be fresh, not that it is wrong: the answer still comes from what the
   collateral says. The resources cited by no collateral item are the uncovered ones, and they are covered from their
   own text (the "Not yet in the collateral" block, which is unchanged and is the source of the N uncovered count).
9. Under `strict` (the `grounding` section states the `open` exception): if there are 0 good hits and no collateral was read (none exists), reply with the status line and exactly this
   text, then stop:

   `No good hits in this scope. You may widen it: /ragnart ask <question> --scope <term>, or /ragnart search @<registry> <question> --scope <term>.`

   Under `strict` (the `grounding` section states the `open` exception): if there are 0 good hits and the collateral output says nothing about the topic, the question is out of scope:
   say plainly that it is not in this notebook, and make nothing up.
10. Record the stage `answer` (the session state section). Then answer ONLY from the good hits and the `collateral show`
    output. Rules:
    - Cite every statement as `[<registry>/<label>]`: the label of the collateral section it came from
      (`Collateral-N`, from that section's status line) for a collateral's text, the resource's label (`Resource-N`)
      for the "Not yet in the collateral" block, and each hit's `label` for a search hit. When a hit has no label,
      cite `[<registry>/<id>]`.
    - A statement from a collateral entry that names its resource labels itself is cited as
      `[<registry>/Collateral-N → Resource-M]`, or `[<registry>/Collateral-N → Resource-M, Resource-K]` for several,
      where `Collateral-N` is the label of the section the entry is in.
      Use only the labels written in that same entry. Never infer or guess a label, or carry one over from another
      entry. When the entry names no label, cite `[<registry>/Collateral-N]`. Every label an entry names applies to
      each statement drawn from that entry: the entry, not the sentence, is the unit of attribution.
    - Give the announcement URLs the cited text itself carries. Never build or guess a URL.
    - End with a sources list, one line per cited source: `[<registry>/<label>] — <path>`, the hit's `source_path`, or
      each cited collateral's or resource's path from the `collateral show` output. Add one line per resource cited
      through the collateral: `[<registry>/Resource-M] — <URL>`, the URL as written in the collateral entry; when the entry
      gives no URL, the line is `[<registry>/Resource-M]` alone. A resource cited through several entries of the
      same answer gets one line: with the URL when any of those cited entries writes one, taken from that entry, and
      never from an entry the answer does not cite.
    - Use no outside knowledge. Under `strict`, a statement without a citation is a fault. Under `open` (the `grounding`
      section), the model's own knowledge follows the cited answer, marked uncited.
    - Customer and pitch questions ("what should I pitch to this customer"): say only what the sources say, and state
      plainly what they do not cover.
    - If the sources do not answer the question, say so plainly. Do not guess.

## search @<registry> … <free text>

The operator types the registries, then the question in plain words. The registries are the `@` tokens, exactly
as typed. `@all` is every registry on the card. There is no default registry.

1. Registries: take the `@` tokens as typed. Never infer or add a registry. If the operator gave no `@` token,
   ask which registry or registries to use, and stop. Then run `ragnart where`: it succeeds inside a notebook (the
   one-off search of the session state section) and fails outside one (the registry search workflow of that section).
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
   Record the stages first, as the session state section gives them for the workflow the session is in. Then run it,
   in its text form, without `--json`.
4. Show the per-registry blocks exactly as the CLI printed them, in the order it printed them. Do not merge them. After
   each block, record its result and the next stage (the session state section).
   Each block starts with its status line.
5. Answer from good hits only: the hits marked `evidence`, in each block. Cite each one as `[<registry>/<label>]`.
   Say which registry each statement comes from. Blocks that are `no good hits`, `unreachable`, `401` or `error`
   contribute nothing; say so for each. Under `open`, when every block contributes nothing, say there is no evidence at this scope, then give the model's own knowledge alone, under `Own knowledge (uncited)` (the `grounding` section).
6. The CLI exits 3 when some named registry did not answer. Say which, and why, from its block.

## grounding strict | open

Typed by the operator, in either workflow: `/ragnart grounding strict` or `/ragnart grounding open`. Run
`grounding <value>` (the session state section) and reply with one line: `Grounding: <value>, for this session.` The
agent never sets `open` on its own initiative (design §8.4).

Under `open`, an answer from `ask`, and an answer from a search, has two parts:

1. The evidence first, cited exactly as the rules above.
2. Then the model's own knowledge beyond that evidence, under the heading `Own knowledge (uncited)`, each statement
   in it marked `(uncited)`. Nothing in part 2 is cited, and it does not replace part 1.

With no good hits, under `strict` the no-good-hits stop of `ask` step 9 applies as written: the answer ends there (design §8.3). Under `open`, part 1 is empty: say plainly that there is no evidence at this scope, then give part 2 alone — the model's own knowledge, under the heading `Own knowledge (uncited)`, every statement marked `(uncited)`.

The setting lasts for the session, with one reset. In a notebook, a resume, a compaction or `/clear` brings back the
project's grounding from its `project.toml`, because the SessionStart hook re-enters the notebook with that value
(design §8.4). Outside a notebook the hook does nothing, so the setting stays until `/ragnart exit`.

## exit

`/ragnart exit` leaves the registry search workflow, back to plain Claude. It is valid only outside every notebook.

- Inside a notebook (`ragnart where` succeeds): refuse, and run nothing. Reply: "A session in a notebook cannot exit the
  notebook workflow: it leaves its notebook only by ending the session (design D64). `/ragnart exit` applies to the
  registry search workflow, outside every notebook."
- Outside a notebook: run `exit` (the session state section), then reply: "Left the registry search workflow. Plain
  questions are answered as plain Claude again." This is also the reply when the session was not in that workflow.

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

## refresh: stale collateral, run unattended

Use this when the operator asks to refresh the notebook's collateral, or when a scheduled task invokes the skill after
a pull. The procedure is stated once, in `docs/RAGNART-workflows.md` §2.4.4 ("Fresh and stale collateral"); this section
follows it. Run it from the notebook folder.

1. After `ragnart commit` has changed the notebook's resources, run `ragnart collateral show` (no argument).
2. For each item whose status line says `stale`, read only the resources named in that item's stale clause. Do not
   read the whole "Not yet in the collateral" block, and do not read the rest of the notebook.
3. Decide for that item from the named resources:
   - if any named resource belongs in that collateral's scope, regenerate the collateral file and run `ragnart commit`,
     which validates it again;
   - if none of them does, run `ragnart collateral confirm <label>`, which resets only that item's freshness after
     checking that its file is committed and unchanged.
4. Items whose status line says `fresh` are left untouched: no re-read, no confirm.

A refusal from `ragnart collateral confirm` ("commit it instead") means the file differs from its commit: commit it
first, then confirm. Exit 75 means another commit holds the notebook's lock: wait, then run the step again.
