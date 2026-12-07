#!/bin/bash
# RAGNART session-start hook. When a session starts, resumes, clears or compacts inside a notebook (a folder with
# .ragnart/project.toml at it or above it), it records the notebook in the session state (ragnart-stage enter-notebook)
# and prints a short context block for the model. Anywhere else it prints nothing and writes nothing, except the
# registry-search resume block below. Never prints an error and always exits 0.
#
# Three invocations, the same state file and the same stdout lines:
#   Claude Code, SessionStart: the hook's JSON on stdin (cwd, session_id). Inside a notebook it also writes the notebook's
#     Claude Code permissions, <notebook>/.claude/settings.local.json, when that file does not exist (D70).
#   Claude Code, after /cd: session-start.sh --client claude-code --cwd <dir> --session <id>. SessionStart does not fire
#     on /cd (Claude Code 2.1.337), so after /cd the skill runs the hook in this mode, with the running session's id from
#     CLAUDE_CODE_SESSION_ID. It is the same sequence as the stdin path (notebook, state, permissions, context), and the
#     session is always Claude Code's: OPENCODE_SESSION_ID and OPENCODE are ignored in this mode.
#   OpenCode (or any caller that has the values): session-start.sh --cwd <dir> --session <id>, with no --client or with
#     --client opencode. This path never writes anything under .claude/: the settings file is Claude Code's own. OpenCode's
#     permissions are set by its plugin for the session, not in the notebook. It sets OPENCODE_SESSION_ID for the session
#     and empties CLAUDE_CODE_SESSION_ID so the helper cannot pick another session from the environment.
#     --cwd defaults to the current directory; without --session no session state is recorded.
#   --client selects the flag mode: claude-code (above), opencode or no --client (the OpenCode path), anything else exits 0
#     silently. Any --cwd, --session or --client flag selects a flag mode; the stdin JSON is then never read.
#
# Registry-search resume: when the folder is in no notebook and the Claude Code session's state file (written by
# ragnart-stage enter-registry) has MODE=registry, the stdin and claude-code invocations print a short context block
# (registries, scope, grounding, and that follow-ups continue this registry search until /ragnart exit). The OpenCode path
# never prints it.
#
# Bash 3.2 compatible; uses jq when it is present to read the JSON and the index.

export LC_ALL=C
exec 2>/dev/null

HERE=$(cd "$(dirname "$0")" && pwd) || exit 0
HELPER="$HERE/../bin/ragnart-stage"
SID_RE='^[A-Za-z0-9][A-Za-z0-9_.-]*$'

# CLEAN = $1 with every control byte (0x00-0x1F and 0x7F) replaced by a space. Same rule as the renderer's clean().
# Applied to every value this hook prints or passes on (name, path, registry, grounding).
clean() {
  if [[ "$1" == *[[:cntrl:]]* ]]; then
    CLEAN=$(printf '%s' "$1" | tr '\000-\037\177' ' ')
  else
    CLEAN=$1
  fi
}

# Prints the decoded, cleaned value of `<key> = "..."` in project.toml $2 (nothing when absent). Same rule as the renderer.
toml_value() {
  local key="$1" file="$2" line raw="" inner value
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      "$key = "\"*\")
        raw=${line#"$key = "}
        break
        ;;
    esac
  done < "$file"
  [ -n "$raw" ] || return 0
  case "$raw" in
    *\\*) value=$(printf '%s' "$raw" | jq -r '.') ;;
    *)
      inner=${raw#\"}
      inner=${inner%\"}
      value=$inner
      ;;
  esac
  clean "$value"
  printf '%s' "$CLEAN"
}

# Prints the value of a top-level string field $1 of the JSON text $2 (jq when present, else a plain pattern).
json_field() {
  if command -v jq >/dev/null 2>&1; then
    printf '%s' "$2" | jq -r --arg f "$1" '.[$f] // empty'
  else
    printf '%s' "$2" | sed -n "s/.*\"$1\" *: *\"\([^\"]*\)\".*/\1/p" | head -n 1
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

# Writes the template notebook-settings.local.json (beside this hook) to <notebook>/.claude/settings.local.json when that
# path does not exist in any form (D70). The template goes to a temporary file in the same folder, which is hard-linked
# to the path: the link fails when a file appeared meanwhile, so an existing file is never overwritten. Nothing is written
# when .claude is a symlink or is not a folder that can take the file. Never prints anything.
write_notebook_settings() {
  local dir="$1/.claude" target="$1/.claude/settings.local.json" tmp
  if [ -e "$target" ] || [ -L "$target" ]; then
    return 0
  fi
  if [ -L "$dir" ]; then
    return 0
  fi
  if [ ! -d "$dir" ]; then
    mkdir "$dir" || return 0
  fi
  tmp=$(mktemp "$dir/.settings.local.json.XXXXXX") || return 0
  [ -n "$tmp" ] || return 0
  cp "$HERE/notebook-settings.local.json" "$tmp" && chmod 644 "$tmp" && ln "$tmp" "$target"
  rm -f "$tmp"
  return 0
}

# UNESCAPED = the value of an escaped state-file string $1 (a backslash keeps the character after it). Same rule as
# ragnart-stage's unesc and the renderer's unesc.
unescape() {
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
  UNESCAPED=$out
}

# Prints the registry-search resume block for the Claude Code session CLAUDE_CODE_SESSION_ID, when its state file has
# MODE=registry and at least one registry. Prints nothing otherwise. The state file (ragnart-stage's format, the same one
# the status line reads) is read line by line and never sourced; only the keys of the block are taken.
resume_registry() {
  local sid="${CLAUDE_CODE_SESSION_ID:-}" file line key rest mode="" regs="" scope="" ground=""
  local state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/ragnart/sessions"
  [[ "$sid" =~ $SID_RE ]] || return 0
  file="$state_dir/$sid.env"
  [ -r "$file" ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      *=*) ;;
      *) continue ;;
    esac
    key=${line%%=*}
    rest=${line#*=}
    case "$rest" in
      \"*\") ;;
      *) continue ;;
    esac
    rest=${rest#\"}
    rest=${rest%\"}
    unescape "$rest"
    case "$key" in
      MODE) mode=$UNESCAPED ;;
      REGISTRIES) regs=$UNESCAPED ;;
      SCOPE) scope=$UNESCAPED ;;
      GROUNDING) ground=$UNESCAPED ;;
    esac
  done < "$file"
  [ "$mode" = registry ] || return 0
  [ -n "$regs" ] || return 0
  clean "$regs"
  regs=$CLEAN
  clean "$scope"
  scope=$CLEAN
  case "$ground" in open) ground=open ;; *) ground=strict ;; esac
  printf 'RAGNART registry search: registries %s, scope %s, grounding %s.\n' "${regs//,/, }" "$scope" "$ground"
  printf 'Follow-ups continue this registry search until /ragnart exit.\n'
  return 0
}

main() {
  local input cwd sid root shown name grounding registry client="" mode=stdin
  cwd=""
  sid=""
  while [ $# -gt 0 ]; do
    case "$1" in
      --cwd) mode=flags; cwd=${2-}; shift ;;
      --session) mode=flags; sid=${2-}; shift ;;
      --client) mode=flags; client=${2-}; shift ;;
    esac
    shift
  done
  if [ "$mode" = stdin ]; then
    input=$(cat)
    cwd=$(json_field cwd "$input")
    sid=$(json_field session_id "$input")
  fi
  case "$client" in
    ""|opencode|claude-code) ;;
    *) return 0 ;;
  esac
  if [ "$mode" = stdin ]; then
    if [ -z "${CLAUDE_CODE_SESSION_ID:-}" ] && [ -z "${OPENCODE_SESSION_ID:-}" ] && [ -n "$sid" ]; then
      export CLAUDE_CODE_SESSION_ID="$sid"
    fi
  elif [ "$client" = claude-code ]; then
    unset OPENCODE OPENCODE_SESSION_ID
    export CLAUDE_CODE_SESSION_ID="$sid"
  fi
  claude_code=0
  if [ "$mode" = stdin ] || [ "$client" = claude-code ]; then
    claude_code=1
  fi
  [ -n "$cwd" ] || cwd=$PWD
  case "$cwd" in
    /*) ;;
    *) cwd="$PWD/$cwd" ;;
  esac
  if ! find_root "$cwd"; then
    if [ "$claude_code" = 1 ]; then
      resume_registry
    fi
    return 0
  fi
  root=$ROOT_FOUND
  name=$(toml_value name "$root/.ragnart/project.toml")
  [ -n "$name" ] || return 0
  grounding=$(toml_value grounding "$root/.ragnart/project.toml")
  [ -n "$grounding" ] || grounding=strict
  registry=""
  if command -v jq >/dev/null 2>&1 && [ -f "$root/.ragnart/index.json" ]; then
    registry=$(jq -r '.registry // empty' "$root/.ragnart/index.json" 2>/dev/null)
  fi
  clean "$registry"
  registry=$CLEAN
  clean "$root"
  shown=$CLEAN

  if [ "$claude_code" = 1 ]; then
    if [ -f "$HELPER" ]; then
      bash "$HELPER" enter-notebook "$name" "$shown" "$registry" "$grounding" >/dev/null 2>&1
    fi
    write_notebook_settings "$root"
  elif [ -f "$HELPER" ]; then
    # The flag session is passed as OPENCODE_SESSION_ID; CLAUDE_CODE_SESSION_ID is emptied so ragnart-stage cannot pick
    # another session from the environment.
    CLAUDE_CODE_SESSION_ID= OPENCODE_SESSION_ID=$sid bash "$HELPER" enter-notebook "$name" "$shown" "$registry" "$grounding" >/dev/null 2>&1
  fi

  printf 'RAGNART notebook: %s (%s), registry %s, grounding %s.\n' "$name" "$shown" "$registry" "$grounding"
  printf 'Answer plain questions through /ragnart ask.\n'
  return 0
}

main "$@"
exit 0
