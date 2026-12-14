# Skill delivery

Shared skill sources live in `agents/.agents/skills`. Commit and push changes
to `master` on `origin` (`git@github.com:nagy135/dots.git`) before updating
remote checkouts. This repository uses the provider directly; no Git relay is
needed for these checkouts.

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

The `commit-push-deploy` skill uses these links. Create missing links only;
inspect existing paths rather than replacing them:

```sh
mkdir -p /home/infiniter/.agents/skills /home/infiniter/.claude/skills /home/infiniter/.codex/skills
ln -s /home/infiniter/.dots/agents/.agents/skills/commit-push-deploy /home/infiniter/.agents/skills/commit-push-deploy
ln -s /home/infiniter/.agents/skills/commit-push-deploy /home/infiniter/.claude/skills/commit-push-deploy
ln -s /home/infiniter/.agents/skills/commit-push-deploy /home/infiniter/.codex/skills/commit-push-deploy
```

## Verification

These are static skill files: no build, Nix activation, service restart, or HTTP
health check is required. Verify the published commit with `git rev-parse HEAD`
and `git ls-remote origin refs/heads/master`. Check that both installed skill
paths resolve to the checkout and compare `SKILL.md` and `agents/openai.yaml`
with the committed source using `cmp`. For this manual-only skill, verify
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
and verify both files through the Codex and Claude skill links on both hosts.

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
