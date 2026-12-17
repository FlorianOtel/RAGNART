#!/bin/bash
# ragnart-statusline: the RAGNART block of the Claude Code status line (OpenCode and octmux read --format json).
#
# Usage:
#   ragnart-statusline.sh --cwd <dir> --session <session id> [--format ansi|plain|json]
#   ragnart-statusline.sh [--format ...]     no --cwd or --session: Claude Code's JSON is read from stdin
#
# The session folder is the folder the session was started in and /cd moved it to: workspace.project_dir of Claude
# Code's JSON (it follows /cd and not a shell cd), or --cwd. Without workspace.project_dir the JSON's cwd is used.
# Which notebook a session is in is decided by that folder, never by the shell's cwd and never by a sticky state:
#   - registry-search state (MODE=registry): the registry block, whatever the folder;
#   - notebook state (MODE=notebook, NOTEBOOK_PATH): the notebook block when the session folder is NOTEBOOK_PATH or inside
#     it (real paths compared) and NOTEBOOK_PATH/.ragnart/project.toml exists; otherwise one loud "notebook unclear" line
#     naming the state's notebook and the session folder;
#   - no state: the notebook the session folder is in (the nearest folder at or above it with .ragnart/project.toml).
#
# Prints one line per row, or nothing: nothing when the session is in no notebook and has no registry-search state,
# and nothing on any error. It always exits 0. Reads only: the session state file written by ragnart-stage (or the
# CLI), the notebook's .ragnart/project.toml and index.json, the names of the files under resources/ and collateral/,
# the names and mtimes of the files under drafts/, and the MD5 of each collateral file the index records as indexed.
# Every row is one kind of content on one line, with no leading whitespace. It never runs the ragnart CLI, Python, or the
# network, so it stays well inside the status line's refresh budget.
#
# Bash 3.2 compatible (macOS /bin/bash) and needs jq (jq 1.6 or later); without jq it prints nothing.

export LC_ALL=C
exec 2>/dev/null

STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/ragnart/sessions"
SID_RE='^[A-Za-z0-9][A-Za-z0-9_.-]*$'
NAME_RE='^[A-Za-z0-9][A-Za-z0-9_-]*$'
KEY_RE='^[A-Za-z_][A-Za-z0-9_]*$'

# The built-in transient-file patterns (ragnart/ragignore.py BUILTIN_IGNORE_PATTERNS, D95). They are the same six names
# in the same order; tests/test_statusline_builtin_patterns.py checks that this list equals the Python one. Every find
# below skips them: a matched directory is pruned, and a matched file is not listed. Only portable find options are used
# (-name, -type, -prune, ! and -o), so GNU and BSD find behave the same.
RAGNART_BUILTIN_IGNORE=('~$*' '._*' '.~lock.*#' '.DS_Store' 'Thumbs.db' 'desktop.ini')

# Builds the find tests from RAGNART_BUILTIN_IGNORE: BUILTIN_DIR_TESTS (a -name list, OR-ed, for a directory to prune)
# and BUILTIN_FILE_TESTS (one "! -name" per pattern, for a file to list).
set_builtin_find_tests() {
  local p
  BUILTIN_DIR_TESTS=()
  BUILTIN_FILE_TESTS=()
  for p in "${RAGNART_BUILTIN_IGNORE[@]}"; do
    if [ "${#BUILTIN_DIR_TESTS[@]}" -eq 0 ]; then
      BUILTIN_DIR_TESTS=(-name "$p")
    else
      BUILTIN_DIR_TESTS+=(-o -name "$p")
    fi
    BUILTIN_FILE_TESTS+=(! -name "$p")
  done
}
set_builtin_find_tests

# The index fields in one pass. Input: index.json. Arguments: --rawfile disk (the files under resources/ and collateral/)
# --rawfile newer (the same, newer than index.json) and --rawfile drafts (the drafts/ files as NUL-terminated records
# "mtime-epoch<TAB>name"). Every list is NUL-terminated, since a name may hold a newline. Output: '|'-separated lines, one kind letter each:
#   R|count|indexed|pending|refused|failed|YYYY-MM-DD HH:MMZ|YYYY-MM-DDTHH:MM:SSZ
#                                              resources/ items and their outcomes, then the notebook's change time
#                                              (resources_changed_at, else the newest resource updated_at); both
#                                              time fields are empty when there is no time
#   E|empty                                    indexed resources/ items whose registry reported 0 chunks (no text was
#                                              extracted, D92(i)); an item with no chunk_count is not empty
#   U|uncommitted|removed                      files not in the index or newer than it; index items with no file
#   I|registry                                 the index's registry
#   C|label|outcome|content_hash|stale|changed|since|path   one per collateral item, in label order (the status
#                                              line shows the path's basename, not the label). stale is 1 (stale),
#                                              0 (fresh), or 2 (not tracked: a collateral file that is not Markdown,
#                                              Decision E; its staleness is not tracked). An item is stale when
#                                              a resource it cites (its `cited` labels, recorded at commit, D79)
#                                              changed or was removed after its validated_at; an item with no `cited`
#                                              list (an index written before D79) counts every resource.
#   D|fresh-or-stale|HH:MMZ|name               one per draft, newest first, then by name (a draft is stale when the
#                                              notebook's resources changed after its time; no resources change: fresh).
#                                              A draft's time is its file mtime, except for a remote draft (a .url
#                                              with an index["drafts"] entry that has target_modified_at), whose time is
#                                              that target time. A .url draft with no such entry is unknown (its row
#                                              reads "unknown" for both fields, never fresh or stale); unknown drafts
#                                              sort after the dated ones.
# Remote drafts' target times are written by `ragnart observe` (harness-supplied, D92(c)), never observed here. A
# resource's target_modified_at, target_version and observed_at (its commit's result for a .url, D92(d)) are never read
# for a draft row: drafts and resources are distinct index structures.
# Inbox-<n> is not from this program: find counts the files directly in <root>/inbox, and the row shows when n > 0.
# A timestamp is compared as a fixed-width key (seconds, then microseconds), the same order as the CLI's datetime
# comparison. The writers always write UTC, so anything else is an error and the block is not printed. Draft mtimes and
# the resources change time are compared as whole epoch seconds.
# Every string taken from index.json is cleaned (control bytes 0x00-0x1F and 0x7F become spaces) before it is printed,
# so a control byte in the index cannot reach the output or split a line of this program's output.
read -r -d '' PROGRAM <<'JQ'
def clean: tostring | explode | map(if . < 32 or . == 127 then 32 else . end) | implode;
def tk:
  if . == null or . == "" then null
  elif (test("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]+)?(\\+00:00|Z)?$") | not) then error("bad timestamp")
  else capture("^(?<s>[0-9T:-]{19})(?:\\.(?<f>[0-9]+))?") | .s + "." + (((.f // "") + "000000")[0:6])
  end;
def lnum: (split("-") | last) as $n | (try ($n | tonumber) catch 0);
def tmpname: split("/") | last | startswith(".ragnart-tmp-");
def keep: split("\u0000") | map(select(length > 0 and (tmpname | not)));
def cites($cited; $lab): $cited == null or any($cited[]; . == $lab);
. as $ix
| ($ix.items // []) as $items
| ($items | map(select(.path | startswith("resources/")))) as $res
| ($items | map(select(.path | startswith("collateral/")))) as $coll
| ($ix.resources_removed // []) as $gone
| ([ $res[] | (.updated_at | tk) | select(. != null) ] | max) as $resmax
| (($ix.resources_changed_at | tk) // $resmax) as $rca
| ($disk | keep) as $dl
| ($newer | keep) as $nl
| (reduce $dl[] as $p ({}; .[$p] = true)) as $dset
| (reduce $items[] as $it ({}; .[$it.path] = true)) as $idx
| ([ $dl[] | select($idx[.] == null) ] + $nl | unique | length) as $unc
| ([ $items[] | select(.path | test("^(resources|collateral)/")) | select($dset[.path] == null) ] | length) as $rem
| ($rca | if . == null then null else (.[0:19] + "Z" | fromdateiso8601) end) as $re
| (($ix.drafts // {})) as $dm
| ($drafts | split("\u0000") | map(select(contains("\t")) | split("\t") as $p
    | ($p[1:] | join("\t") | (if startswith("./") then .[2:] else . end) | clean) as $n
    | select(($n | split("/") | last | startswith(".ragnart-tmp-")) | not)
    | ($dm["drafts/" + $n].target_modified_at | tk) as $tk
    | (if $tk != null then "remote" elif ($n | ascii_downcase | endswith(".url")) then "unknown" else "local" end) as $kind
    | {kind: $kind, n: $n,
       e: (if $kind == "remote" then ($tk[0:19] + "Z" | fromdateiso8601)
           elif $kind == "local" then (($p[0] | split(".") | .[0] | tonumber?) // 0)
           else 0 end)})
  | sort_by((if .kind == "unknown" then 1 else 0 end), -.e, .n)) as $dr
| ("R|\($res | length)|\([$res[] | select(.outcome == "indexed")] | length)|\([$res[] | select(.outcome == "pending")] | length)|\([$res[] | select(.outcome == "refused")] | length)|\([$res[] | select(.outcome == "failed")] | length)|\(if $rca == null then "" else ($rca[0:10] + " " + $rca[11:16] + "Z") end)|\(if $rca == null then "" else ($rca[0:19] + "Z") end)"),
  ("E|\([$res[] | select(.outcome == "indexed" and .chunk_count == 0)] | length)"),
  ("U|\($unc)|\($rem)"),
  ("I|\(($ix.registry // "") | clean)"),
  ( $coll | sort_by(.label | lnum) | .[] as $c
    | (($c.validated_at // "") | if . == "" then ($c.updated_at // "") else . end) as $v
    | ($v | tk) as $vk
    | ($c.path | ascii_downcase | (endswith(".md") or endswith(".markdown"))) as $md
    | ($c.cited) as $cited
    | (if ($md | not) then 0 elif $vk == null then 0 else
         ([ $res[] | (.updated_at | tk) as $u | select($u != null and $u > $vk and cites($cited; .label)) ] | length)
         + ([ $gone[] | (.removed_at | tk) as $r | select($r != null and $r > $vk and cites($cited; .label)) ] | length)
       end) as $chg
    | (if ($md | not) then 2 elif (($vk == null) or ($chg > 0)) then 1 else 0 end) as $stale
    | "C|\($c.label | clean)|\(($c.outcome // "") | clean)|\(($c.content_hash // "") | clean)|\($stale)|\($chg)|\(if $v == "" then "" else $v[11:16] + "Z" end)|\($c.path | clean)" ),
  ( $dr[] | "D|\(if .kind == "unknown" then "unknown" elif $re != null and $re > .e then "stale" else "fresh" end)|\(if .kind == "unknown" then "unknown" else ((.e | todate | .[11:16]) + "Z") end)|\(.n)" )
JQ

FORMAT=ansi
CWD=""
SID=""
INPUT=""
GROUND=strict
MODE_NAME=""
OUT=()
CHAIN=""
CHAIN_HEADS=""
RCA_ISO=""

# CLEAN = $1 with every control byte (0x00-0x1F and 0x7F) replaced by a space. Applied to every value the renderer did
# not compose itself (the state file, project.toml, index.json, paths) before it is placed in output. The renderer's own
# colour escapes are added after cleaning and are never passed through here.
clean() {
  if [[ "$1" == *[[:cntrl:]]* ]]; then
    CLEAN=$(printf '%s' "$1" | tr '\000-\037\177' ' ')
  else
    CLEAN=$1
  fi
}

# Sets RS_<KEY> for every valid KEY="value" line of file $1 (the format ragnart-stage writes), cleaned. Never sourced.
load_state() {
  local line key rest
  [ -r "$1" ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      *=*) ;;
      *) continue ;;
    esac
    key=${line%%=*}
    rest=${line#*=}
    [[ "$key" =~ $KEY_RE ]] || continue
    case "$rest" in
      \"*\") ;;
      *) continue ;;
    esac
    rest=${rest#\"}
    rest=${rest%\"}
    unesc "$rest"
    clean "$UNESC"
    printf -v "RS_$key" '%s' "$CLEAN"
  done < "$1"
}

# UNESC = the value of an escaped string $1 (a backslash keeps the character after it).
unesc() {
  local s="$1" out="" i=0 n c
  n=${#s}
  while [ "$i" -lt "$n" ]; do
    c=${s:$i:1}
    if [ "$c" = '\' ] && [ $((i+1)) -lt "$n" ]; then
      i=$((i+1))
      out="$out${s:$i:1}"
    else
      out="$out$c"
    fi
    i=$((i+1))
  done
  UNESC=$out
}

# Prints the decoded value of a JSON string literal (the form project.toml uses for its string values).
decode_string() {
  local raw="$1" inner
  case "$raw" in
    *\\*) printf '%s' "$raw" | jq -r '.' ;;
    *)
      inner=${raw#\"}
      inner=${inner%\"}
      printf '%s' "$inner"
      ;;
  esac
}

# Prints the decoded, cleaned value of `<key> = "..."` in a project.toml file $2. Prints nothing when the key is absent.
toml_value() {
  local key="$1" file="$2" line raw="" value
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      "$key = "\"*\")
        raw=${line#"$key = "}
        break
        ;;
    esac
  done < "$file"
  [ -n "$raw" ] || return 0
  value=$(decode_string "$raw")
  clean "$value"
  printf '%s' "$CLEAN"
}

# The MD5 of file $1 as 32 hex digits: md5sum where it exists (Linux), else md5 -q (macOS).
file_md5() {
  if command -v md5sum >/dev/null 2>&1; then
    md5sum < "$1" | cut -c1-32
  else
    md5 -q "$1"
  fi
}

# Sets ROOT_FOUND to the nearest folder at or above $1 whose .ragnart/project.toml is a file. Returns 1 when none.
find_root() {
  local d="$1" next
  d=${d%/}
  [ -n "$d" ] || d=/
  while :; do
    if [ -f "$d/.ragnart/project.toml" ]; then
      ROOT_FOUND=$d
      return 0
    fi
    [ "$d" = / ] && return 1
    next=${d%/*}
    [ -n "$next" ] || next=/
    [ "$next" = "$d" ] && return 1
    d=$next
  done
}

# Sets CHAIN to the bracketed stage chain for the stages csv $1 and the current stage $2, and CHAIN_HEADS to the
# registry stages (@name) of the chain. A stage before the current one gets a tick; a registry stage that has a
# per-registry result shows it after the tick. The current stage gets the arrow.
build_chain() {
  local stages="$1" current="$2" st=() i=0 n cur=-1 item res piece text="" heads=""
  IFS=, read -r -a st <<< "$stages"
  n=${#st[@]}
  while [ "$i" -lt "$n" ]; do
    [ "${st[$i]}" = "$current" ] && cur=$i
    i=$((i+1))
  done
  i=0
  while [ "$i" -lt "$n" ]; do
    item=${st[$i]}
    case "$item" in
      @*) heads="${heads:+$heads }$item" ;;
    esac
    if [ "$cur" -ge 0 ] && [ "$i" -eq "$cur" ]; then
      piece="$item ${C_ACT}▶${C_RST}"
    elif [ "$cur" -ge 0 ] && [ "$i" -lt "$cur" ]; then
      piece="$item ${C_OK}✓${C_RST}"
      case "$item" in
        @*)
          res=$(registry_result "${item#@}")
          [ -n "$res" ] && piece="$piece $res"
          ;;
      esac
    else
      piece="$item"
    fi
    text="${text:+$text → }$piece"
    i=$((i+1))
  done
  CHAIN="[$text]"
  CHAIN_HEADS=$heads
}

# Prints the per-registry result of registry $1 (the LAST_REG_<name> state key), or nothing.
registry_result() {
  local name="$1" var
  [[ "$name" =~ $NAME_RE ]] || return 0
  var="RS_LAST_REG_${name//-/_}"
  printf '%s' "${!var}"
}

# Prints the grounding clause of the answers line, the OPEN form in the open colour (the host status line's project-name
# colour, #98C379): a mode, not a warning.
answers_clause() {
  if [ "$GROUND" = open ]; then
    printf '%s' "answers: ${C_OPEN}OPEN (sources + own knowledge, uncited marked)${C_RST}"
  else
    printf '%s' "answers: strict (sources only)"
  fi
}

# True when a stage is in progress: STAGE is set and is not done.
stage_active() {
  [ -n "${RS_STAGE:-}" ] && [ "$RS_STAGE" != done ]
}

# Builds the registry-search block into OUT. Returns 1 when the state names no registry.
build_registry() {
  local names=() name heads="" last="" piece res lines=()
  [ -n "${RS_REGISTRIES:-}" ] || return 1
  IFS=, read -r -a names <<< "$RS_REGISTRIES"
  for name in "${names[@]}"; do
    [[ "$name" =~ $NAME_RE ]] || return 1
    heads="${heads:+$heads }@$name"
  done
  GROUND=${RS_GROUNDING:-strict}
  MODE_NAME=registry
  lines[${#lines[@]}]="${C_HEAD}RAGNART${C_RST} · Registry search · $heads · searching: ${RS_SCOPE:-} · $(answers_clause)"
  if stage_active; then
    build_chain "${RS_STAGES:-}" "$RS_STAGE"
    lines[${#lines[@]}]="Search: ${C_ACT}▶${C_RST} $CHAIN"
  else
    for name in "${names[@]}"; do
      res=$(registry_result "$name")
      piece="@$name"
      [ -n "$res" ] && piece="$piece $res"
      last="${last:+$last · }$piece"
    done
    lines[${#lines[@]}]="Last: $last · follow-ups searched here until /ragnart exit"
  fi
  OUT=("${lines[@]}")
}

# Prints the workflow trailer of the notebook line 2 (empty when there is nothing to show).
notebook_trailer() {
  local summary="${RS_LAST_SUMMARY:-}"
  if stage_active && [ -n "${RS_WORKFLOW:-}" ]; then
    build_chain "${RS_STAGES:-}" "$RS_STAGE"
    if [ "$RS_WORKFLOW" = search ]; then
      printf '%s' "search${CHAIN_HEADS:+ $CHAIN_HEADS} ${C_ACT}▶${C_RST} (one-off) $CHAIN"
    else
      printf '%s' "$RS_WORKFLOW ${C_ACT}▶${C_RST} $CHAIN"
    fi
    return 0
  fi
  case "${RS_LAST_WORKFLOW:-}" in
    "") ;;
    ask)
      printf '%s' "ask ${C_OK}✓${C_RST}"
      [ -n "$summary" ] && printf '%s' " · $summary"
      ;;
    *)
      printf '%s' "last: $RS_LAST_WORKFLOW"
      [ -n "$summary" ] && printf '%s' " $summary"
      ;;
  esac
  return 0
}

# Writes the drafts/ files of the notebook at $1 to stdout as NUL-terminated records "mtime-epoch<TAB>path relative to
# drafts/", the mtime in epoch seconds. GNU find's -printf where it exists (probed once). Elsewhere (BSD) one stat per
# batch of files (find -exec ... {} +), its mtimes read back in order and written with the name: no process per draft.
# The built-in transient-file patterns are skipped (set_builtin_find_tests).
draft_records() {
  [ -d "$1/drafts" ] || return 0
  if find /dev/null -printf '' >/dev/null 2>&1; then
    (cd "$1/drafts" && find . \( -type d \( "${BUILTIN_DIR_TESTS[@]}" \) -prune \) -o \
      \( -type f "${BUILTIN_FILE_TESTS[@]}" -printf '%T@\t%P\0' \) 2>/dev/null)
  else
    (cd "$1/drafts" && find . \( -type d \( "${BUILTIN_DIR_TESTS[@]}" \) -prune \) -o \
      \( -type f "${BUILTIN_FILE_TESTS[@]}" -exec sh -c \
      'stat -f "%m" "$@" | { for f; do IFS= read -r m; printf "%s\t%s\0" "$m" "$f"; done; }' sh {} + \) 2>/dev/null)
  fi
}

# Prints the real path of the folder $1 (cd -P and pwd -P, so a symlinked spelling such as /tmp for /private/tmp gives the
# real folder); the path itself when the folder cannot be entered. No trailing slash.
real_path() {
  local p
  p=$(cd -P "$1" 2>/dev/null && pwd -P) || p=$1
  p=${p%/}
  printf '%s' "$p"
}

# True when the session folder $1 is the notebook folder $2 or inside it, by real paths. A sibling whose name starts the
# same way (ACME-Q2-old beside ACME-Q2) is not inside it.
session_in_notebook() {
  local s n
  s=$(real_path "$1")
  n=$(real_path "$2")
  case "$s/" in
    "$n/"*) return 0 ;;
  esac
  return 1
}

# TILDE = the path $1 with the HOME folder shown as ~, and cleaned.
tilde_of() {
  TILDE=$1
  case "$1" in
    "$HOME"/*) TILDE="~${1#"$HOME"}" ;;
  esac
  clean "$TILDE"
  TILDE=$CLEAN
}

# Sets OUT to the one loud line of a session whose notebook state does not match its folder $1 (the folder is outside the
# notebook, or the notebook's marker is gone). The line names the state's notebook and path, and the session folder.
build_unclear() {
  local folder="$1" shown_nb shown_folder
  tilde_of "$RS_NOTEBOOK_PATH"
  shown_nb=$TILDE
  tilde_of "$folder"
  shown_folder=$TILDE
  GROUND=${RS_GROUNDING:-strict}
  case "$GROUND" in open) GROUND=open ;; *) GROUND=strict ;; esac
  MODE_NAME=notebook
  OUT=("${C_ACT}RAGNART · notebook unclear${C_RST}: session state says ${RS_NOTEBOOK_NAME:-notebook} ($shown_nb), this session's folder is $shown_folder")
}

# Builds the notebook block of the notebook at $1 into OUT. Returns 1 when the notebook cannot be shown.
build_notebook() {
  local root="$1" name reg="" gproject="" disp line kind a b c d e f g rest fw hm dn
  local data committed word fresh ok trailer wf inbox lines=() coll=() drafts=()
  local count=0 indexed=0 pending=0 refused=0 failed=0 total=0 uncommitted=0 removed=0 nindex="" committed=0 empty=0
  local rca_text=""
  local project="$root/.ragnart/project.toml" index="$root/.ragnart/index.json"
  [ -f "$project" ] && [ -f "$index" ] || return 1
  name=$(toml_value name "$project")
  [ -n "$name" ] || return 1
  gproject=$(toml_value grounding "$project")
  # The file lists go to jq as NUL-terminated records through process substitution, never through a shell variable (a
  # shell cannot hold NUL). A name may hold a newline, so no list is split on newlines; jq splits on NUL.
  data=$(jq -r --rawfile disk <(cd "$root" && find resources collateral \( -type d \( "${BUILTIN_DIR_TESTS[@]}" \) -prune \) \
      -o \( -type f "${BUILTIN_FILE_TESTS[@]}" -print0 \) 2>/dev/null) \
    --rawfile newer <(cd "$root" && find resources collateral \( -type d \( "${BUILTIN_DIR_TESTS[@]}" \) -prune \) \
      -o \( -type f "${BUILTIN_FILE_TESTS[@]}" -newer .ragnart/index.json -print0 \) 2>/dev/null) \
    --rawfile drafts <(draft_records "$root") "$PROGRAM" "$index") || return 1

  while IFS= read -r line; do
    IFS='|' read -r kind a b c d e f g <<< "$line"
    case "$kind" in
      R)
        count=$a; indexed=$b; pending=$c; refused=$d; failed=$e
        total=$((indexed + pending + refused + failed))
        # The change time: rca_text for the Resources row (empty when there is none), RCA_ISO for the json field.
        rca_text=$f
        RCA_ISO=$g
        ;;
      E)
        empty=$a
        ;;
      U)
        uncommitted=$a; removed=$b
        ;;
      I)
        nindex=$a
        ;;
      C)
        committed=0
        if [ "$b" = indexed ] && [ -n "$c" ] && [ -f "$root/$g" ]; then
          [ "$(file_md5 "$root/$g")" = "$c" ] && committed=1
        fi
        if [ "$committed" = 1 ]; then word=committed; else word=uncommitted; fi
        if [ "$d" = 1 ]; then
          if [ -n "$f" ]; then
            fresh="${C_DIM}stale, advisory ($e changed since $f)${C_RST}"
          else
            fresh="${C_DIM}stale, advisory${C_RST}"
          fi
        elif [ "$d" = 2 ]; then
          fresh="not tracked"
        else
          fresh="fresh"
        fi
        # The display name is the file name on disk (the basename of the index path, already cleaned in the jq program);
        # the label is the stable id and is not shown here.
        coll[${#coll[@]}]="${g##*/}: $word · $fresh"
        ;;
      D)
        # D|fresh-or-stale|HH:MMZ|name: the name is last, so a '|' in it survives.
        rest=${line#D|}
        fw=${rest%%|*}
        rest=${rest#*|}
        hm=${rest%%|*}
        dn=${rest#*|}
        drafts[${#drafts[@]}]="$dn: $fw · updated $hm"
        ;;
    esac
  done <<< "$data"

  if [ -n "${RS_GROUNDING:-}" ]; then GROUND=$RS_GROUNDING; else GROUND=${gproject:-strict}; fi
  case "$GROUND" in open) GROUND=open ;; *) GROUND=strict ;; esac
  reg=${RS_REGISTRY:-$nindex}

  disp=$root
  case "$root" in
    "$HOME"/*) disp="~${root#"$HOME"}" ;;
  esac
  clean "$disp"
  disp=$CLEAN
  MODE_NAME=notebook
  line="${C_HEAD}RAGNART${C_RST} · Notebook $name ($disp)"
  [ -n "$reg" ] && line="$line · @$reg"
  lines[${#lines[@]}]="$line · searching: this notebook · $(answers_clause)"

  # One row per kind of content, every item on it (rows are never indented, split, or capped).
  ok="${C_OK}✓${C_RST}"
  wf="Workflow: init $ok"
  if [ "$count" -gt 0 ]; then wf="$wf · add $ok"; else wf="$wf · add"; fi
  if [ "$uncommitted" -eq 0 ]; then wf="$wf · commit $ok"; else wf="$wf · commit"; fi
  trailer=$(notebook_trailer)
  [ -n "$trailer" ] && wf="$wf · $trailer"
  lines[${#lines[@]}]="$wf"

  local indexed_text="$indexed"
  [ "$empty" -gt 0 ] && indexed_text="$indexed ($empty empty: no text was extracted)"
  line="Resources: $total -- indexed: $indexed_text · pending: $pending · refused: $refused · failed: $failed · uncommitted: $uncommitted"
  [ -n "$rca_text" ] && line="Resources (updated: $rca_text): $total -- indexed: $indexed_text · pending: $pending · refused: $refused · failed: $failed · uncommitted: $uncommitted"
  [ "$removed" -gt 0 ] && line="$line · removed: $removed"
  lines[${#lines[@]}]="$line"

  if [ "${#coll[@]}" -eq 0 ]; then
    lines[${#lines[@]}]="Collateral: 0"
  else
    join_items "${coll[@]}"
    lines[${#lines[@]}]="Collateral: ${#coll[@]} -- $JOINED"
  fi

  if [ "${#drafts[@]}" -eq 0 ]; then
    lines[${#lines[@]}]="Drafts: 0"
  else
    join_items "${drafts[@]}"
    lines[${#lines[@]}]="Drafts: ${#drafts[@]} -- $JOINED"
  fi

  # The inbox (NB-B7): the files directly in inbox/, counted without any Python; the row shows only when there are some.
  # The NUL-terminated names are counted, so a name holding a newline counts once.
  inbox=$(find "$root/inbox" -maxdepth 1 -type f "${BUILTIN_FILE_TESTS[@]}" -print0 2>/dev/null | tr -dc '\000' | wc -c | tr -d ' ')
  case "$inbox" in ''|*[!0-9]*) inbox=0 ;; esac
  [ "$inbox" -gt 0 ] && lines[${#lines[@]}]="Inbox-$inbox"
  OUT=("${lines[@]}")
}

# JOINED = the items $@ joined with " ‖ " on one row.
join_items() {
  local item out=""
  for item in "$@"; do
    out="${out:+$out ‖ }$item"
  done
  JOINED=$out
}

# Prints OUT in the chosen format. Prints nothing when OUT is empty.
emit() {
  [ "${#OUT[@]}" -gt 0 ] || return 0
  if [ "$FORMAT" = json ]; then
    # The lines are the plain form's lines; the notebook's change time (UTC, to the second) is a field, present only when known.
    printf '%s\n' "${OUT[@]}" | jq -R -s -c --arg mode "$MODE_NAME" --arg grounding "$GROUND" --arg rca "$RCA_ISO" \
      '{mode: $mode, grounding: $grounding, lines: (split("\n") | map(select(length > 0)))}
       + (if $rca == "" then {} else {resources_changed_at: $rca} end)'
  else
    printf '%s\n' "${OUT[@]}"
  fi
}

set_colours() {
  if [ "$FORMAT" = ansi ]; then
    C_RST=$'\033[0m'
    C_HEAD=$'\033[1;38;5;108m'
    C_OK=$'\033[38;5;142m'
    C_ACT=$'\033[38;5;214m'
    C_OPEN=$'\033[38;2;152;195;121m'
    C_DIM=$'\033[38;5;245m'
  else
    C_RST=""
    C_HEAD=""
    C_OK=""
    C_ACT=""
    C_OPEN=""
    C_DIM=""
  fi
}

main() {
  local opt val root=""
  command -v jq >/dev/null 2>&1 || return 0
  while [ $# -gt 0 ]; do
    opt=$1
    val=${2-}
    if [ $# -ge 2 ]; then shift 2; else shift; fi
    case "$opt" in
      --cwd) CWD=$val ;;
      --session) SID=$val ;;
      --format) FORMAT=$val ;;
      --print-builtin-patterns) printf '%s\n' "${RAGNART_BUILTIN_IGNORE[@]}"; exit 0 ;;
    esac
  done
  case "$FORMAT" in ansi|plain|json) ;; *) FORMAT=ansi ;; esac
  set_colours

  if [ -z "$CWD" ] || [ -z "$SID" ]; then
    if [ ! -t 0 ]; then INPUT=$(cat); fi
    if [ -n "$INPUT" ]; then
      [ -n "$CWD" ] || CWD=$(printf '%s' "$INPUT" | jq -r '(.workspace.project_dir // .cwd // .workspace.current_dir) // empty' 2>/dev/null)
      [ -n "$SID" ] || SID=$(printf '%s' "$INPUT" | jq -r '.session_id // empty' 2>/dev/null)
    fi
  fi
  # Under OpenCode (OPENCODE=1, non-empty OPENCODE_SESSION_ID) the OpenCode id wins over an inherited
  # CLAUDE_CODE_SESSION_ID; otherwise Claude Code's id first, then OpenCode's (same rule as ragnart-stage).
  if [ -z "$SID" ] && [ "${OPENCODE:-}" = 1 ] && [ -n "${OPENCODE_SESSION_ID:-}" ]; then
    SID=$OPENCODE_SESSION_ID
  fi
  [ -n "$SID" ] || SID=${CLAUDE_CODE_SESSION_ID:-}
  [ -n "$SID" ] || SID=${OPENCODE_SESSION_ID:-}
  [ -n "$CWD" ] || CWD=$PWD
  case "$CWD" in
    /*) ;;
    *) CWD="$PWD/$CWD" ;;
  esac
  if [ -n "$SID" ] && [[ "$SID" =~ $SID_RE ]] && [ -f "$STATE_DIR/$SID.env" ]; then
    load_state "$STATE_DIR/$SID.env"
  fi

  if [ "${RS_MODE:-}" = registry ]; then
    build_registry || return 0
  elif [ "${RS_MODE:-}" = notebook ] && [ -n "${RS_NOTEBOOK_PATH:-}" ]; then
    if session_in_notebook "$CWD" "$RS_NOTEBOOK_PATH" && [ -f "$RS_NOTEBOOK_PATH/.ragnart/project.toml" ]; then
      build_notebook "$RS_NOTEBOOK_PATH" || return 0
    else
      build_unclear "$CWD"
    fi
  else
    find_root "$CWD" || return 0
    build_notebook "$ROOT_FOUND" || return 0
  fi
  emit
  return 0
}

main "$@"
exit 0
