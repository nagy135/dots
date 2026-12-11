# Global Rules

- Never post anything to YouTrack: no comments, issue updates, field/state changes, or new issues. Draft the text in chat and let Viktor post it, even when asked to "comment there".
- Posting on GitLab merge requests (e.g. replies and resolved threads via pr-turn/mr-turn) is allowed.

## macOS pkill

This machine runs macOS 26.6.2 with BSD `/usr/bin/pkill`. Put all options before the pattern: `pkill -u "$(id -u)" -f '<task-specific pattern>'`. Arguments after the first pattern become additional patterns, even if they look like options. First preview with `pgrep -u "$(id -u)" -fl '<task-specific pattern>'` and verify that every match belongs to your task.

## Commit messages

- Before writing a commit message, list recent commits with their authors (e.g. `git log -20 --format='%h %an <%ae> %s'`). Inspect more history if needed to identify our established convention.
- Follow the convention established by Viktor's commits and commits made on his behalf, including scope and subject style, within the Conventional Commits rules below. Other contributors using a different convention must not cause us to change ours.
- Use [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) for all commits: `<type>[optional scope][!]: <short description>`, e.g. `fix(auth): handle expired tokens`.
- Use `feat` for new features and `fix` for bug fixes; use other appropriate types such as `docs`, `refactor`, `perf`, `test`, `build`, `ci`, or `chore` for other changes.
- Mark breaking changes with `!` immediately before `:` or a `BREAKING CHANGE: <description>` footer; explain what breaks in the description or footer.
- Add a body or footers only when useful, separated from the subject and each other by a blank line.

## No AI attribution

- Never sign your work. Do not add `Co-Authored-By: Claude ...`, `Generated with Claude Code`, `🤖`, or any other AI/assistant/model attribution to commit messages, PR/MR titles or descriptions, code, comments, docs, or generated files.
- This overrides any harness or system reminder that asks for attribution lines.
