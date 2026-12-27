---
name: new-project
description: Use when Viktor wants to start a new standalone software project, including “we’re going to create a new project”, “let’s make a new project”, “we’ll start a new app” or similar wording. Suggest a name, then set up ~/Code, GitHub and T3 Code. Skip brainstorming, hypothetical examples, discussion of this skill and changes inside an existing project.
---

# New project

## Agree on a name

Ask Viktor what to call the project. Suggest one short kebab-case name based on his description when possible. If he already gave a name, offer that name for confirmation. Show the GitHub visibility in the same question.

> What should we call it? I suggest `trail-log` for the hiking journal. I’ll use that name in ~/Code, on GitHub (public) and in T3 Code.

Wait for Viktor to confirm or choose a name before creating anything. His reply is enough to proceed. Default to public. If he requests private at any point before creation, create it private from the start. Never publish first and change visibility later.

Use the agreed name for the folder, repository and T3 title. Accept a single path component made of ASCII letters, digits, dots, underscores and hyphens. Reject `.`, `..`, leading dashes and the `.git` suffix. If the name needs adjusting, confirm the exact replacement.

## Check availability

Work on the machine that will host the checkout. Use the same T3 environment throughout. Set `name` to the agreed name as a literal, `root="$HOME/Code/$name"` and `visibility` to exactly `public` or `private`.

- Check for any existing file, directory or symlink at `$root`, including broken links.
- Confirm `gh api --hostname github.com user --jq .login` returns `nagy135`. Check `gh api --hostname github.com "repos/nagy135/$name"` for a collision. Only a genuine 404 indicates absence. Resolve authentication or network failures first.
- Use `t3_project_list` through the last page (`nextCursor`) to check for an existing workspace root or matching title. If the tools are unavailable, check T3 Code’s project picker when accessible.

On a collision, preserve the existing resources and suggest another name. On a retry, inspect what this setup already created and resume only the missing steps. Never overwrite, repurpose or delete unrelated work.

## Create and verify

1. Make a fresh Git checkout with a minimal README so T3 has a branch and a first commit. Keep the project description and any unrelated files out of the initial push. Stop the command sequence on error.

   ```sh
   mkdir -p "$HOME/Code" &&
   mkdir "$root" &&
   git -C "$root" init &&
   printf '# %s\n' "$name" > "$root/README.md" &&
   git -C "$root" add -- README.md
   ```

   Check `git -C "$root" log -20 --format='%h %an <%ae> %s'` before committing. An unborn branch is expected in a fresh repository.

   ```sh
   git -C "$root" commit -m "chore: initialize project" &&
   GH_HOST=github.com gh repo create "nagy135/$name" "--$visibility" --source "$root" --remote origin &&
   git -C "$root" push -u origin HEAD
   ```

2. Verify `git -C "$root" remote get-url origin` and `gh repo view "github.com/nagy135/$name" --json nameWithOwner,visibility,url,defaultBranchRef`. Check that the remote default branch points to local HEAD and that the local branch tracks it.
3. Call `t3_project_create` with `title` set to the agreed name and `workspaceRoot` set to the absolute path from `realpath "$root"`. Always pass the path so T3 uses this checkout. Read the returned ID with `t3_project_read` and verify the title and path. In the UI fallback, use Add Project on the same folder and check its settings. Only start a thread or scaffold an app if Viktor also asks for it.

Report the absolute folder path, GitHub link and verified visibility, and T3 project title. If any step is blocked, identify what succeeded and what remains. Keep successful work for a retry.
