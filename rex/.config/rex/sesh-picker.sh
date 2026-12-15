#!/usr/bin/env bash
# The native Rex picker merges these cached choices with live sessions in Lua.
set -euo pipefail

SESH_TOML="${SESH_TOML:-$HOME/.config/sesh/sesh.toml}"

sesh_json() {
  [ -e "$SESH_TOML" ] || { echo '{}'; return; }
  python3 -I -c 'import json,sys,tomllib; print(json.dumps(tomllib.load(open(sys.argv[1],"rb"))))' "$SESH_TOML"
}

refresh() {
  local cache="$1"
  umask 077
  mkdir -p "$(dirname "$cache")"
  # Concurrent readers always see a complete snapshot, even if a refresh fails.
  tmp="$(mktemp "$cache.XXXXXXXX")"
  trap 'rm -f "$tmp"' EXIT

  sesh_json | jq -c --arg home "$HOME" '
    .session[]? | {kind: "config", name, dir: (.path | sub("^~"; $home))}
  ' > "$tmp"
  zoxide query --list | jq -Rc '
    {kind: "zoxide", dir: ., name: (rtrimstr("/") | split("/") | last | gsub("[.: ]"; "_"))}
  ' >> "$tmp"
  mv -f "$tmp" "$cache"
}

spec() {
  # A cached config may have moved since the picker opened. Read its current path
  # and startup commands together so commands always run in the intended directory.
  sesh_json | jq -c --arg kind "$1" --arg name "$2" --arg path "$3" --arg home "$HOME" '
    . as $cfg
    | (if $kind == "config" then
         first(.session[]? | select(.name == $name)) // error("Session config removed, reopen the picker")
       else {} end) as $s
    | (if $kind == "config" then ($s.path | sub("^~"; $home)) else $path end) as $dir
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
  refresh) refresh "$2" ;;
  spec) spec "$2" "$3" "$4" ;;
  *) echo "usage: $0 refresh <cache> | spec <kind> <name> <dir>" >&2; exit 2 ;;
esac
