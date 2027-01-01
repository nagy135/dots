# Skill delivery

Shared skill sources live in `agents/.agents/skills`. Commit and push changes
to `master` on `origin` (`git@github.com:nagy135/dots.git`) before updating
remote checkouts. Deliver shared skill changes to the Mac, nixpi and t3os-1
in the same task. Use GitHub directly from each host. Run remote commands
from the Mac and report any host you could not verify.

## Mac

The checkout is `/Users/Viktor/.dots`. `/Users/Viktor/.agents` links to
`.dots/agents/.agents`; the Claude and Codex `commit-push-deploy` skill paths
resolve to the shared source. Editing the source updates those installed files.

## nixpi

Connect as `infiniter@nixpi.tail6650cb.ts.net`. The checkout is
`/home/infiniter/.dots` on `master`. Before updating, inspect the hostname,
branch, working tree, and fetch/push URLs; preserve unrelated changes. Pull:

```sh
git -C /home/infiniter/.dots pull --ff-only origin master
```

For a new skill, substitute its directory name for `commit-push-deploy`
in this example. Create missing links only and inspect existing paths
before making changes. See the separate `fleet-work` copy below.

```sh
mkdir -p /home/infiniter/.agents/skills /home/infiniter/.claude/skills /home/infiniter/.codex/skills
ln -s /home/infiniter/.dots/agents/.agents/skills/commit-push-deploy /home/infiniter/.agents/skills/commit-push-deploy
ln -s /home/infiniter/.agents/skills/commit-push-deploy /home/infiniter/.claude/skills/commit-push-deploy
ln -s /home/infiniter/.agents/skills/commit-push-deploy /home/infiniter/.codex/skills/commit-push-deploy
```

## t3os-1

Read `/etc/t3os/AGENTS.md` on the laptop first. For initial setup and every
subsequent skill delivery, run this from the Mac checkout after pushing:

```sh
ssh t3os-1 'cat /etc/t3os/AGENTS.md'
git show HEAD:agents/sync-t3os-skills.sh | ssh t3os-1 'bash -s'
```

The script runs as `viktor`. It clones or fast-forwards `~/Code/dots` on
`master` over HTTPS and links `~/.dots` to it. Each tracked
`agents/.agents/skills/<name>/SKILL.md` gets a directory link under
`~/.agents/skills` and matching links under `~/.claude/skills` and
`~/.codex/skills`. It checks each installed file against Git. Keep provider
directories intact, including Claude's `synced` and Codex's `.system`.
Inspect conflicts or local edits before retrying. Review obsolete links
manually after a rename or removal.

External skills have dedicated HTTPS checkouts under `~/Code/skill-sources`.
The script uses the commit recorded in dots for `glab` and the published
branches for `auto-blog`, `toggl-tracker` and `user-ui-request` because
their links in dots point to Mac paths. Add any new external source explicitly
to the script. Keep credentials and app data on their original hosts, except
the audio credentials that `agents/setup-machine.sh` installs.
Skills that require Mac apps still need to run those steps on the Mac.

## New machines

Viktor decided on 2027-01-01 that every new Linux machine that runs agents gets
the global instructions and audio notifications by default. After its dots
checkout is at `~/.dots` and its skills are linked, run this once from the Mac.
`sync-t3os-skills.sh` accepts only t3os-1, so extend its host check first:

```sh
~/.dots/agents/setup-machine.sh <ssh-host>
```

The script links `~/.claude/CLAUDE.md` and `~/.codex/AGENTS.md` to the shared
instructions and copies `~/.config/audio-notifications/client.json` from the
Mac with mode 600. It also creates `~/.cache/audio-notify-toggle-enabled`.
Linux has no Audio Notifications app to manage that marker, so it stays and
every conversation starts with audio on. To turn the default off on a machine,
delete its marker. The credentials are the producer token, which can also
manage paired devices, so install them only on Viktor's own machines.

t3os-1 was set up this way. nixpi was set up earlier and has no marker, so
audio there starts off.

## Verification

These are static skill files: no build, Nix activation, service restart, or HTTP
health check is required. Verify the published commit with `git rev-parse HEAD`
and `git ls-remote origin refs/heads/master`. Check that both installed skill
paths on each host resolve to the expected source and compare `SKILL.md`
and `agents/openai.yaml` (when present) with Git using `cmp`. For the
manual-only `commit-push-deploy` skill, verify
`disable-model-invocation: true` in `SKILL.md` and
`allow_implicit_invocation: false` in `agents/openai.yaml`. A fresh agent session
is needed to verify discovery behavior; file checks alone do not prove that an
existing session reloaded its skill catalog.

No installation was found in the checked root/infiniter home locations on
Hetzner. Nixzero was unreachable during delivery; its installation status is
unverified. Inspect those hosts before treating them as deployment targets.

## Fleet work

The shared `fleet-work` skill and global instructions point to
`nagy135/nix-hosts` on `master` for all five Nix targets. Keep the deployment
commands in that repository's `AGENTS.md`.

On nixpi, `~/.agents/skills/fleet-work` is a separate copy. Before pulling,
compare it with `~/.dots/agents/.agents/skills/fleet-work` and preserve any
local edits. After pulling, synchronize `SKILL.md` and `agents/openai.yaml`
and verify both files through the Codex and Claude skill links on all three hosts.

# Global agent instructions

The shared global instructions are `agents/AGENTS.md`. On the Mac,
`/Users/Viktor/.codex/AGENTS.md` and `/Users/Viktor/.claude/CLAUDE.md` resolve
through this checkout's `codex/.codex/AGENTS.md` and
`claude/.claude/CLAUDE.md` to that shared file. OpenCode uses the same source through
`opencode/.config/opencode/AGENTS.md`. Keep the provider files as relative
symlinks so future updates reach every agent.

Publish changes to `origin/master`, then pull on nixpi using the command above.
The global instruction links on nixpi are:

```sh
ln -s /home/infiniter/.dots/codex/.codex/AGENTS.md /home/infiniter/.codex/AGENTS.md
ln -s /home/infiniter/.dots/claude/.claude/CLAUDE.md /home/infiniter/.claude/CLAUDE.md
```

Inspect existing paths and create only missing links. Verify both installed
files resolve to the checkout's `agents/AGENTS.md`, compare each with that
file using `cmp`, and compare the source with `git show HEAD:agents/AGENTS.md`.
Verify the checkout revision matches the published commit. These are static
instructions; no build, activation, or service restart is required.

# Rex on the Mac

Rex.app runs locally on `Viktor-Mac.local`. The installed directory
`/Users/Viktor/.config/rex` links to `/Users/Viktor/.dots/rex/.config/rex`.
Publish to `origin/master` directly as above. From the Mac checkout, run:

```sh
cd /Users/Viktor/.dots
git pull --ff-only origin master
git rev-parse HEAD
git ls-remote origin refs/heads/master
realpath ~/.config/rex
for file in init.lua flash.lua; do
  git show "HEAD:rex/.config/rex/$file" | cmp - "$HOME/.config/rex/$file" || exit 1
done
rex="/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex"
"$rex" config check && "$rex" config reload
"$rex" -C Viktor-Mac actions --json | "$rex" keymap --request - --json |
  jq '{diagnostics, bindings: [.bindings[] | select(.action == "pane.copy_mode.enter" or .action == "flash_scrollback")]}'
```

Check that the revisions match, diagnostics are empty, and backtick then
`[` enters copy mode. In copy mode, `s` opens a fresh Neovim snapshot using
`flash.lua`. It needs `nvim` with `packadd flash.nvim`, Rex's `REX_BIN_DIR`,
and macOS `pbcopy`. Search for repeated text and check for bold cyan jump
labels. Escape cancels the search and `q` closes the viewer. Testing a yank
replaces the clipboard. No Nix rebuild or app restart is needed.
