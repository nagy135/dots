#!/usr/bin/env bash
# Data source for the sesh_picker action in init.lua (prefix+f): running Rex
# sessions, sesh configs, then zoxide directories, like `sesh connect`.
#
#   sesh-picker.sh list [current session id]
#       kind <TAB> name <TAB> directory <TAB> session id, one row per choice
#   sesh-picker.sh spec <kind> <name> <directory>
#       session.create arguments: the sesh startup command in the first window,
#       then one window per configured sesh window, each typing its startup script
set -euo pipefail

SESH_TOML="${SESH_TOML:-$HOME/.config/sesh/sesh.toml}"

REX="$(command -v rex || true)"
[ -n "$REX" ] || REX="/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex"

sesh_json() {
  [ -r "$SESH_TOML" ] || { echo '{}'; return; }
  python3 -I -c 'import json,sys,tomllib; print(json.dumps(tomllib.load(open(sys.argv[1],"rb"))))' "$SESH_TOML"
}

list() {
  local current="${1:-}" sessions name path
  sessions="$("$REX" session ls --json 2>/dev/null || echo '{"sessions":[]}')"

  # As in tuios-sesh, index all running sessions once, including the hidden current one.
  local -A labels=()
  while IFS= read -r name; do
    [[ -n "$name" ]] && labels["$name"]=1
  done < <(jq -r '.sessions[].label' <<<"$sessions")
  has_session() { [[ -n "$1" && -n "${labels[$1]:-}" ]]; }

  jq -r --arg current "$current" \
    '.sessions[] | select(.session_id != $current) | ["rex", .label, "", .session_id] | @tsv' <<<"$sessions"

  while IFS=$'\t' read -r name path; do
    has_session "$name" && continue
    printf 'config\t%s\t%s\t\n' "$name" "${path/#"~"/$HOME}"
  done < <(sesh_json | jq -r '.session[]? | "\(.name)\t\(.path)"')

  while IFS= read -r path; do
    # Same naming as sesh: the folder name, with characters tmux rejects replaced.
    name="${path%/}"
    name="${name##*/}"
    name="${name//[.: ]/_}"
    has_session "$name" && continue
    printf 'zoxide\t%s\t%s\t\n' "$name" "$path"
  done < <(zoxide query --list 2>/dev/null)
}

spec() {
  sesh_json | jq -c --arg kind "$1" --arg name "$2" --arg dir "$3" '
    . as $cfg
    | (if $kind == "config" then ($cfg.session[]? | select(.name == $name)) else {} end) as $s
    | def shell($input): { block: { flavor: "com.superlogical.terminal.shell",
          options: ({ cwd: $dir } + (if ($input // "") != "" then { initial_input: ($input + "\n") } else {} end)) } };
    { label: $name,
      initial_windows: (
        [ { window_label: $name, layout: shell($s.startup_command) } ]
        + [ ($s.windows // [])[] as $w
            | { window_label: $w,
                layout: shell(([$cfg.window[]? | select(.name == $w) | .startup_script] | first)) } ]
      ) }'
}

case "${1:-}" in
  list) list "${2:-}" | awk -F '\t' '!seen[$2]++' ;;
  spec) spec "$2" "$3" "$4" ;;
  *) echo "usage: $0 list [session id] | spec <kind> <name> <dir>" >&2; exit 2 ;;
esac
