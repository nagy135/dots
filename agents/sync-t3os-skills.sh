#!/usr/bin/env bash
# Run from the Mac as described in AGENTS.md. All paths below are on t3os-1.
set -euo pipefail
export GIT_TERMINAL_PROMPT=0

fail() { echo "$*" >&2; exit 1; }
[[ $(hostname -s) == t3os-1 && $(id -un) == viktor ]] || fail "Expected viktor@t3os-1"

# Keep external skills separate from working copies of their projects.
dots=$HOME/Code/dots
external=$HOME/Code/skill-sources
shared=$HOME/.agents/skills
mkdir -p "$external" "$shared" "$HOME/.claude/skills" "$HOME/.codex/skills"

sync_repo() (
  local dir=$1 url=https://github.com/$2.git ref=$3
  if [[ ! -e $dir && ! -L $dir ]]; then
    if [[ $ref =~ ^[0-9a-f]{40}$ ]]; then
      git clone --depth 1 --revision "$ref" "$url" "$dir"
    else
      git clone --depth 1 --branch "$ref" "$url" "$dir"
    fi
  fi
  cd "$dir"
  [[ -d .git ]] || fail "Expected a checkout in $dir"
  git status --short --branch
  git remote -v
  # Compare the stored URLs: the laptop's Git config rewrites GitHub HTTPS to SSH.
  [[ $(git config remote.origin.url) == "$url" && $(git config remote.origin.pushurl || echo "$url") == "$url" &&
     -z $(git status --porcelain) ]] || fail "Inspect remotes and local changes in $dir"
  if [[ $ref =~ ^[0-9a-f]{40}$ ]]; then
    # glab is pinned by the Git entry in dots.
    [[ -z $(git branch --show-current) ]] || fail "Expected a detached checkout in $dir"
    if [[ $(git rev-parse HEAD) != "$ref" ]]; then
      git fetch --depth 1 origin "$ref"
      git checkout --detach "$ref"
    fi
  else
    [[ $(git branch --show-current) == "$ref" ]] || fail "Expected $ref in $dir"
    git pull --ff-only origin "$ref"
    [[ $(git rev-parse HEAD) == "$(git rev-parse FETCH_HEAD)" ]] || fail "Local commits in $dir"
  fi
)

link_if_missing() {
  local src=$1 dest=$2
  if [[ -e $dest || -L $dest ]]; then
    [[ $dest -ef $src ]] || fail "Conflicting path preserved: $dest"
  else
    ln -sT "$src" "$dest"
  fi
}

count=0
install_skill() {
  local src=$1 name=${1##*/} provider dest
  git -C "$src" show HEAD:./SKILL.md | cmp - "$src/SKILL.md"
  if [[ -f $src/agents/openai.yaml ]]; then
    git -C "$src" show HEAD:./agents/openai.yaml | cmp - "$src/agents/openai.yaml"
  fi
  link_if_missing "$src" "$shared/$name"
  for provider in .claude .codex; do
    dest=$HOME/$provider/skills/$name
    link_if_missing "$shared/$name" "$dest"
    cmp "$src/SKILL.md" "$dest/SKILL.md"
  done
  ((count+=1))
}

sync_repo "$dots" nagy135/dots master
link_if_missing "$dots" "$HOME/.dots"
cd "$dots"
while IFS= read -r -d '' file; do
  install_skill "$dots/${file%/SKILL.md}"
done < <(git ls-files -z ':(glob)agents/.agents/skills/*/SKILL.md')
((count > 0)) || fail "No skills found in $dots"
echo "Verified $count skills from dots at $(git rev-parse HEAD)"

sync_repo "$external/glab" henricook/claude-glab-skill "$(git rev-parse HEAD:agents/.agents/skills/glab)"
sync_repo "$external/auto-blog" nagy135/auto-blog master
sync_repo "$external/toggl-tracker" nagy135/toggl-tracker main
sync_repo "$external/user-ui-request" nagy135/user-ui-request master
install_skill "$external/glab"
install_skill "$external/auto-blog/skills/auto-blog"
install_skill "$external/toggl-tracker/skills/toggl-tracker"
install_skill "$external/user-ui-request"
echo "Verified $count skills for Claude and Codex"
