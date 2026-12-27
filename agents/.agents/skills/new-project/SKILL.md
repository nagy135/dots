---
name: new-project
description: Use when Viktor wants to start a new standalone software project, including “we’re going to create a new project”, “let’s make a new project”, “we’ll start a new app” or similar wording. Suggest a name, create one GitHub repository and register a checkout on each T3 Code machine. Skip brainstorming, hypothetical examples, discussion of this skill and changes inside an existing project.
---

# New project

## Agree on a name

Ask Viktor what to call the project. Suggest one short kebab-case name based on his description when possible. If he already gave a name, offer that name for confirmation. Show the GitHub visibility in the same question.

> What should we call it? I suggest `trail-log` for the hiking journal. I’ll create a public GitHub repo and set it up in T3 Code on the Mac and nixpi.

Wait for Viktor to confirm or choose a name before creating anything. His reply is enough to proceed. Default to public. If he requests private at any point before creation, create it private from the start. Never publish first and change visibility later.

Use the agreed name for the folder, repository and T3 title. Accept a single path component made of ASCII letters, digits, dots, underscores and hyphens. Reject `.`, `..`, leading dashes and the `.git` suffix. If the name needs adjusting, confirm the exact replacement.

## Find the T3 Code environments

Call `t3_environment_read` for the current machine and `t3_environment_links` for the others. Include the current machine once and identify each linked machine with `t3_environment_read` using its live `environmentId`. Exclude Hetzner even if it is linked. Use the same repository and title everywhere, with a separate checkout and T3 project ID on each machine.

| T3 environment | Checkout for new projects |
| --- | --- |
| Viktor-Mac | `/Users/Viktor/Code/<name>` |
| nixpi | `/home/infiniter/services/<name>` |

Use these defaults regardless of where the request starts. On nixpi, leave existing projects under `~/Code` alone. For any additional T3 machine, inspect its registered workspace roots and confirm the usual writable parent on that host. Ask only if the location is unclear. Never expand a remote `~` on the calling machine.

If a known environment is missing, offline or inaccessible, record it as pending and continue with the others. Never substitute the local environment for a missing remote.

## Check availability

Set `name` to the agreed name as a literal and `visibility` to exactly `public` or `private`. Check all reachable targets before creating anything.

- On each machine, set `root` to its absolute checkout path above. Check the parent and look for existing files, directories and symlinks at `$root`, including broken links. Use the local shell or SSH to the target (from the Mac, `infiniter@nixpi.tail6650cb.ts.net`).
- Confirm `gh api --hostname github.com user --jq .login` returns `nagy135`. Check `gh api --hostname github.com "repos/nagy135/$name"` for a collision. Only a genuine 404 indicates absence. Resolve authentication or network failures first.
- For each target, page through `t3_project_list` with that environment’s ID until `nextCursor` is null. Check the title, workspace root and repository identity for duplicates. In the UI fallback, select the correct environment in T3 Code’s project picker first.

On a collision, preserve existing resources and suggest another name. On a retry, verify the GitHub owner, visibility, origin and each existing registration before resuming missing steps. If a checkout already belongs to this project, reuse it in place. Never overwrite local changes, reset a branch or create a second repository to recover from a partial failure.

## Publish once

1. Initialize Git only on the originating machine if eligible, otherwise on one reachable target. Run these commands there with its own `root`. Make a minimal README so T3 has a branch and a first commit. Keep the description and unrelated files out of the initial push. Stop the command sequence on error.

   ```sh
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
   Record the published branch and SHA for verification on every machine.

## Register on every target

Repeat for each eligible environment, including the first. Pass that target’s `environmentId` to every T3 call in this step.

1. Reuse the initial checkout. On each other machine call `t3_project_clone` with `remoteUrl` set to the verified GitHub origin and `destinationPath` set to that machine’s absolute checkout path. Verify the returned `cwd` and remote. If needed, use `git clone` directly on the target with its own GitHub access. Never copy credentials or relax repository visibility.
2. On that host, verify the origin resolves to `nagy135/<name>`, the default branch tracks its upstream and `git -C "$root" rev-parse HEAD` matches the published SHA. On a retry check against the current remote branch and flag any divergence.
3. Call `t3_project_create` with `title` set to the agreed name and `workspaceRoot` set to that host’s absolute checkout path. Always pass the path. Use `t3_project_read` with the returned project ID to verify the title and workspace root. In the UI fallback, select the environment, use Add Project on the same folder and check its settings.

Only start a thread or scaffold an app if Viktor also asks for it. Report the GitHub link and visibility once, then show each machine’s checkout path, T3 title and verification status. Give the exact blocker for each pending target. Claim fleet completion only after every target is verified.
