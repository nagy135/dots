#!/usr/bin/env bash
# One-time agent setup for a Linux machine. Run from the Mac: setup-machine.sh <ssh-host>
# Links the global instructions and turns on audio notifications by default.
# The machine needs the dots checkout at ~/.dots first. Safe to repeat, but a
# repeat recreates the audio marker if it was removed to turn audio off.
set -euo pipefail
host=${1:?Usage: setup-machine.sh <ssh-host>}

# The remote script is an argument, so the credentials travel only on stdin.
ssh -o BatchMode=yes -o ConnectTimeout=15 "$host" "bash -c $(printf '%q' '
set -euo pipefail
fail() { echo "$*" >&2; exit 1; }
[[ $(uname) == Linux ]] || fail "Expected Linux. On a Mac the app manages audio."
source=$HOME/.dots/agents/AGENTS.md
[[ -f $source ]] || fail "Clone dots to ~/.dots first"

link() {
  local src=$1 dest=$2
  mkdir -p "$(dirname "$dest")"
  if [[ -e $dest || -L $dest ]]; then
    [[ $dest -ef $src ]] || fail "Conflicting path preserved: $dest"
  else
    ln -sT "$src" "$dest"
  fi
  cmp "$source" "$dest"
}
link "$HOME/.dots/claude/.claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"
link "$HOME/.dots/codex/.codex/AGENTS.md" "$HOME/.codex/AGENTS.md"

umask 077
config=$HOME/.config/audio-notifications/client.json
mkdir -p "$(dirname "$config")" "$HOME/.cache"
new=$(mktemp "$config.XXXXXX")
trap "rm -f \"\$new\"" EXIT
cat > "$new"
[[ -s $new ]] || fail "No audio credentials received"
if [[ -e $config ]]; then
  cmp -s "$new" "$config" || fail "Different credentials preserved: $config"
else
  mv "$new" "$config"
fi
chmod 600 "$config"

# Linux has no Audio Notifications app, so create its marker by hand.
touch "$HOME/.cache/audio-notify-toggle-enabled"
echo "$(hostname): global instructions linked, audio notifications on by default"
')" < "$HOME/.config/audio-notifications/client.json"
