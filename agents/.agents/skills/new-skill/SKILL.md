---
name: new-skill
description: Use when asked to create a new agent skill or turn a workflow into a reusable skill. Save it in the shared dotfiles checkout and show a key instruction in the thread.
---

# Create a shared skill

1. Read `~/.dots/AGENTS.md` and check for an existing skill with the requested name.
2. Write the skill once in `~/.dots/agents/skills/<name>/SKILL.md` so every harness uses the same source. The directory `agents/skills` links to `agents/.agents/skills`. Use the latter path for Git.
3. Match the folder name to the lowercase, hyphenated `name` in YAML frontmatter. Use `description` to say when the skill applies. Write the concrete instructions an agent should follow, including any important limits the user gave.
4. Check the Codex, Claude, and OpenCode skill paths. Where a harness needs a per-skill link, follow the relative symlink layout of `agents-branching` in the checkout. Create missing links only. Preserve existing files and flag any conflicting targets.
5. Validate the skill and verify that each local harness resolves `SKILL.md` to the shared file.
6. Follow the skill delivery instructions in `~/.dots/AGENTS.md` to publish the skill and verify its installation on the Mac, nixpi and t3os-1.

## Reply in the thread

Link to the finished `SKILL.md` and describe what it does in one sentence.
Quote one short instruction from the saved file that shows how the skill works.
