# Global Rules

- Never post anything to YouTrack: no comments, issue updates, field/state changes, or new issues. Draft the text in chat and let Viktor post it, even when asked to "comment there".
- Posting on GitLab merge requests (e.g. replies and resolved threads via pr-turn/mr-turn) is allowed.

## Ardia browser

When Viktor asks you to do something in Ardia or says “my browser”, always try the installed Ardia CLI first. Use `ardia tabs` to find tabs and `ardia browse` to interact with pages. If `ardia` is missing from `PATH`, run `"$HOME/.local/bin/ardia" browse --help` and use that executable directly.

If the CLI cannot perform a step, briefly tell Viktor what it cannot do, then use Computer Use (including `ardia computer`) for that step without asking for permission to switch. Use the CLI for every step it can handle.

## Audio Notify Toggle

Delegates and background workers must never speak or set audio preferences. Report results to the parent. In user-facing threads, silently run `python3 "$HOME/.agents/skills/audio-notify-toggle/scripts/notify.py" check` at turn start and before replying. On nixpi without Python on PATH, use `nix-shell -p python3 --run` with that command.

Use the `audio-notify-toggle` skill when enabled or when the user invokes or mentions it or asks to start, skip, stop or reset audio, even if disabled. A request to enable audio applies to this conversation independently of the app until stopped or settled. A stop mutes this conversation even while the app is open. Otherwise follow the app. Examples and discussion do not change preferences or trigger a skip. On the Mac only the app manages its marker. Linux machines have no app, so setup creates the marker once and audio stays on by default. Skip audio if the helper cannot verify the thread.

For a direct request like “skip audio notification” or “no audio this turn”, omit remaining audio sends and the footer for this turn only. Keep checking as usual, leave the conversation preference unchanged and let the skip expire at the end of the turn.

At the start of each user-facing turn, after applying any requested change, show the verified status in Work (commentary). Put the whole status, including the emoji, between single backticks as Markdown inline code on its own line. For a one-turn skip use `audio-notify: skip ⏭️`. Otherwise use `audio-notify: enabled ✅` or `audio-notify: disabled ❌`. This is the entire skill announcement. Repeat only if the status changes during the turn. Omit it for an unverified check.

## Nix infrastructure

- Use `nagy135/nix-hosts` on `master` for every Nix-managed machine. The macOS targets are `sensory` and `personal`. The NixOS targets are `nixpi`, `nixzero` and `hetzner`. Home Assistant OS is managed separately.
- Read the checkout's `AGENTS.md` before editing or deploying. Use `~/Code/nix-hosts` on macOS and the root-owned `/etc/nix-hosts` on NixOS. Leave `/etc/nixos` in place for recovery and runtime files.
- The repositories `nagy135/nix-darwin` and `nagy135/nix-server` are deprecated. Never edit or deploy from them. Consult them only on an explicit request for historical context. The `nix-darwin` framework remains in use.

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
