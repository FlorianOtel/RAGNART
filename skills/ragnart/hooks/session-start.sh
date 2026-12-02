#!/bin/bash
# RAGNART SessionStart hook. When a session starts, resumes, clears or compacts inside a notebook (a folder with
# .ragnart/project.toml at it or above it), it records the notebook in the session state (ragnart-stage enter-notebook)
# and prints a short context block, which Claude Code adds to the model's context. Anywhere else it prints nothing and
# writes nothing.
#
# Reads the hook's JSON on stdin (cwd, session_id). Never prints an error and always exits 0.
# Bash 3.2 compatible; uses jq when it is present to read the JSON and the index.

export LC_ALL=C
exec 2>/dev/null

HERE=$(cd "$(dirname "$0")" && pwd) || exit 0
HELPER="$HERE/../bin/ragnart-stage"

# Prints the decoded value of `<key> = "..."` in project.toml $2 (nothing when absent). Same rule as the renderer.
toml_value() {
  local key="$1" file="$2" line raw="" inner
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
    *\\*) printf '%s' "$raw" | jq -r '.' ;;
    *)
      inner=${raw#\"}
      inner=${inner%\"}
      printf '%s' "$inner"
      ;;
  esac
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

main() {
  local input cwd sid root name grounding registry
  input=$(cat)
  cwd=$(json_field cwd "$input")
  sid=$(json_field session_id "$input")
  [ -n "$cwd" ] || cwd=$PWD
  case "$cwd" in
    /*) ;;
    *) cwd="$PWD/$cwd" ;;
  esac
  find_root "$cwd" || return 0
  root=$ROOT_FOUND
  name=$(toml_value name "$root/.ragnart/project.toml")
  [ -n "$name" ] || return 0
  grounding=$(toml_value grounding "$root/.ragnart/project.toml")
  [ -n "$grounding" ] || grounding=strict
  registry=""
  if command -v jq >/dev/null 2>&1 && [ -f "$root/.ragnart/index.json" ]; then
    registry=$(jq -r '.registry // empty' "$root/.ragnart/index.json" 2>/dev/null)
  fi

  if [ -z "${CLAUDE_CODE_SESSION_ID:-}" ] && [ -z "${OPENCODE_SESSION_ID:-}" ] && [ -n "$sid" ]; then
    export CLAUDE_CODE_SESSION_ID="$sid"
  fi
  if [ -f "$HELPER" ]; then
    bash "$HELPER" enter-notebook "$name" "$root" "$registry" "$grounding" >/dev/null 2>&1
  fi

  printf 'RAGNART notebook: %s (%s), registry %s, grounding %s.\n' "$name" "$root" "$registry" "$grounding"
  printf 'Answer plain questions through /ragnart ask.\n'
  return 0
}

main
exit 0
