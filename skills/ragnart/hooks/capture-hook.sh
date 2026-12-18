#!/bin/bash
# RAGNART capture hook (design §7.3, NB-B7). Claude Code runs it directly after a tool call (PostToolUse, matcher "WebFetch"); the OpenCode plugin (skills/ragnart/opencode/ragnart.js) runs this same script on a completed webfetch call, translating the event into this script's stdin shape first.
# When the call was a WebFetch, and the session's working directory is in a notebook (a folder with
# .ragnart/project.toml at it or above it) whose project.toml does not set capture = false, it starts
# `ragnart capture <url>` detached, so the page lands in the notebook's inbox/ and waits there until the operator keeps
# it. Anywhere else it does nothing.
#
# It prints nothing on stdout, never prints an error and always exits 0. It returns at once: the capture runs after it
# has returned, with its output appended to <notebook>/.ragnart/capture.log.
#
# The hook's JSON comes on standard input: tool_name, tool_input.url and cwd (session_id is not used). The URL is passed
# to ragnart as one argument, never through eval or a shell: the page it names is untrusted data. The ragnart command is
# the one on PATH.
#
# Bash 3.2 compatible; uses jq to read the JSON, as the status line does. Without jq it does nothing.

export LC_ALL=C
exec 2>/dev/null

# Sets ROOT_FOUND to the nearest folder at or above $1 whose .ragnart/project.toml is a file. Returns 1 when none.
# The same rule as session-start.sh's find_root.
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

# Sets CAPTURE_SETTING to on or off from the top-level `capture` key of the project.toml $1. Absent means on; the value
# true means on; false, and any other value, means off. The file is read line by line and never sourced.
capture_setting() {
  local file="$1" line key value
  CAPTURE_SETTING=on
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in
      \[*) break ;;
      *=*) ;;
      *) continue ;;
    esac
    key=${line%%=*}
    key=${key#"${key%%[![:space:]]*}"}
    key=${key%"${key##*[![:space:]]}"}
    [ "$key" = capture ] || continue
    value=${line#*=}
    value=${value%%#*}
    value=${value#"${value%%[![:space:]]*}"}
    value=${value%"${value##*[![:space:]]}"}
    if [ "$value" = true ]; then
      CAPTURE_SETTING=on
    else
      CAPTURE_SETTING=off
    fi
    return 0
  done < "$file"
  return 0
}

# Starts `ragnart capture` with the URL $1 as its one argument, detached from this hook: stdin from /dev/null, stdout
# and stderr appended to the log $2. It runs in the notebook root $3, whatever the hook's own working directory is.
# setsid is used where it exists (Linux); macOS has nohup only.
run_detached() {
  if command -v setsid >/dev/null 2>&1; then
    (cd "$3" && setsid ragnart capture "$1") </dev/null >>"$2" 2>&1 &
  else
    (cd "$3" && nohup ragnart capture "$1") </dev/null >>"$2" 2>&1 &
  fi
}

main() {
  local input tool url cwd root
  command -v jq >/dev/null 2>&1 || return 0
  input=$(cat)
  tool=$(printf '%s' "$input" | jq -r '.tool_name // empty')
  [ "$tool" = WebFetch ] || return 0
  url=$(printf '%s' "$input" | jq -r '.tool_input.url // empty')
  [ -n "$url" ] || return 0
  cwd=$(printf '%s' "$input" | jq -r '.cwd // empty')
  [ -n "$cwd" ] || cwd=$PWD
  case "$cwd" in
    /*) ;;
    *) cwd="$PWD/$cwd" ;;
  esac
  find_root "$cwd" || return 0
  root=$ROOT_FOUND
  capture_setting "$root/.ragnart/project.toml"
  [ "$CAPTURE_SETTING" = on ] || return 0
  command -v ragnart >/dev/null 2>&1 || return 0
  run_detached "$url" "$root/.ragnart/capture.log" "$root"
  return 0
}

main "$@"
exit 0
