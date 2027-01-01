---
name: show-in-terminal
description: Use when Viktor asks to see something in his terminal, open a command or shell in Rex for him, or give him a popup that jumps to terminal output. Skip for ordinary commands the agent runs for itself.
---

# Show in Terminal

Run on the Mac with Viktor's desktop available. From another host, use an available Mac session with the right files or explain the limitation. Never silently substitute a Mac command for a requested remote one.

1. Choose a short title that identifies the output. Use the actual agent and project names. Keep secrets out of the popup, arguments and output.
2. Run the helper once from the project directory. Every request opens a new Rex window (tab) in the `show-in-terminal` session. The helper creates the session if needed and calls `$user-ui-request` for the popup. **Open in Rex ↗** selects that exact tab. **Open thread ↗** returns to the calling T3 Code conversation when available.
3. Wait on the same process while the popup is open. Dismissing it leaves the command and tab alone. Never rerun a command just to bring its tab forward.

```sh
~/.agents/skills/show-in-terminal/scripts/show --agent Codex --title 'Working tree' -- git --no-pager diff --stat
```

- Omit `-- PROGRAM ...` to open a shell. Use `--cwd DIR` to start elsewhere. The popup uses the folder name unless you pass `--project NAME`. All projects share the same Rex session.
- The command starts **before** the popup. Run only authorized commands. Pass arguments separately after `--`. For plain text, use `-- printf '%s\n' 'Literal text'`. Never interpret untrusted text as shell code.
- Output stays visible when the command finishes. For an interactive program that should close the tab on exit, use `--close-on-exit -- nvim README.md`.
- The helper prints the session, window and block IDs before waiting. If the popup fails, report the tab name and session. If command success matters, check the block's output or exit status with the Rex skill. Opening a tab only confirms navigation.
