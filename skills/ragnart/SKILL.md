---
name: ragnart
description: Ask questions of the current RAGNART notebook (ragnart project) and show its status — /ragnart ask <question> [--scope <term>], /ragnart status. Use when the working directory is inside a ragnart project folder.
---

# /ragnart — the notebook's librarian

Design reference: `docs/RAGNART-design.md` §8.1 (scope and grounding), §8.3 (status line and the no-hit stop),
§8.8 (the API). The `/rag` command is a different command, unchanged by this skill.

Grounding in this skill is `strict`: answers come only from the search response. The verdict (good hits, the
scope echoed) comes from the API. Never judge relevance yourself, and never copy a score into the status line.

## ask <question> [--scope <term>]

1. Run `ragnart where`. It prints `<name>`, a tab, and the notebook folder. If it fails (exit 1, "not inside a
   ragnart project"), stop and tell the operator that this folder is not a ragnart project. Do not search.
2. Make ONE request. The scope is the notebook's own name, `name:<name>`, unless the operator passed `--scope`.
   Never choose another scope yourself:

   ```bash
   curl -s 'http://192.168.1.95:8100/v1/search' --get \
     --data-urlencode "q=<question>" \
     --data-urlencode "scope=name:<name>" \
     --data-urlencode "user=florian" \
     --data-urlencode "top_k=8"
   ```

   With an operator `--scope <term>`, send that term verbatim as `scope=<term>` instead.
3. Start the answer with the status line, copied from the response. For the notebook's own scope it is
   `[ragnart · scope project <name> · grounding strict]`. For an operator `--scope`, build the scope text from the
   response's echoed scope (`projects` names, or `all` when `all` was searched).
4. If the response has `good_hits` equal to 0, or `reranked` false, reply with the status line and exactly this
   text, then stop:

   `No good hits in this scope. You may widen it (/ragnart scope …, including web) or open the grounding (/ragnart grounding open).`

5. Otherwise, answer ONLY from the first `good_hits` results (they are the ones at or above the relevance threshold;
   the rest are not evidence). Rules:
   - Cite every statement as `[<id>]`, the hit's `id`.
   - Show the hit's `label` (for example `Resource-3`) next to its citation when it has one.
   - End with a sources list, one line per cited hit: `[<id>] <label> — <source_path>`.
   - Use no outside knowledge. Under `strict`, a statement without a citation is a fault.
   - If the passages do not answer the question, say so plainly. Do not guess.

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
