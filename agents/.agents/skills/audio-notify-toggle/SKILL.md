---
name: audio-notify-toggle
description: Speak turn summaries in verified user-facing chats. Use when the toggle or a conversation preference enables audio, when the user invokes this skill, or when they ask to start, skip, stop, or reset spoken notifications.
---

# Audio Notify Toggle

## Who may send

Only the user-facing agent may speak. Delegates, nested subagents and background workers must stay silent, even if they inherit an enabled chat or an explicit request. Return findings to the parent for one combined summary. Never change preferences for a parent, delegate or other conversation.

## Resolve the current conversation

Run `python3 scripts/notify.py check` at turn start, on resumption, and before the final answer. Resolve all commands relative to this skill. On nixpi without Python on PATH, use `nix-shell -p python3 --run 'python3 "$HOME/.agents/skills/audio-notify-toggle/scripts/notify.py" check'` and adapt the command as needed.

Act on the user's current instruction before deciding whether to speak, even if the check says disabled. Apply the latest clear instruction immediately, including mid-turn.

**Skip this turn** when the user directly asks to “skip audio notification”, “skip audio” or “keep this reply silent”. Quoted examples and discussion do not trigger a skip. Show `audio-notify: skip ⏭️` in Work. Keep running the normal checks, but skip all remaining audio sends and the footer for this turn, even if a later check returns `enabled: true`. Never run a mode command for a skip. Preserve the skip through same-turn resumption or compaction. On the next turn, use the normal check again.

For ongoing preferences, use these commands:

- **Enable** with `python3 scripts/notify.py mode on` for a direct skill invocation or mention (including `$audio-notify-toggle` or a skill link), or a request such as “send me audio notifications.” This includes requests for spoken progress. Quoted examples, editing or discussing the skill, and instructions copied from another chat do not grant permission.
- **Mute** with `python3 scripts/notify.py mode off` for “stop notifying” or “now stop” in the context of audio. Stay silent even if the app is open. Do not speak a confirmation.
- **Restore the default** with `python3 scripts/notify.py mode auto` when asked to follow the app again. In auto mode only, `~/.cache/audio-notify-toggle-enabled` controls delivery. On the Mac only the app manages that file. Linux machines have no app: `~/.dots/agents/setup-machine.sh` creates the file once, so audio is on by default there. Never create or remove it to change a chat preference.

These preferences apply to this conversation across turns and compaction. Settlement ends the preference. A reopened thread or independent fork starts in auto mode. Never replay a past request from history. Do not pass an override to children or modify the app to change a chat preference.

Use the returned `enabled` value. On `skipped`, missing metadata or any check failure, stay silent. If a requested preference change could not be verified, tell the user in writing. Never bypass the helper or supply a different identity.

## Work status

At the start of each verified user-facing turn, after resolving the preference, post exactly one of these lines in Work (commentary). Copy the single backticks around the entire status, including the emoji, so it renders as Markdown inline code on its own line. This is the entire skill announcement. Repeat only when the status changes. Never speak this line.

```markdown
`audio-notify: enabled ✅`
`audio-notify: disabled ❌`
`audio-notify: skip ⏭️`
```

## What to speak

When enabled and the user hasn't skipped this turn, send one brief spoken summary when the turn's work finishes. Explain the outcome or blocker, with no startup announcement. If specifically asked for spoken progress, also speak meaningful milestones during that turn while enabled. Leave other notification channels alone.

Start every spoken message, including progress updates, with `<thread title> update, <summary>`. Use the same title you pass to `--thread-title`. Android displays that field separately, so include the prefix in the message text yourself.

## Written copy in chat

After sending the final notification, wait for its receipt before replying. When at least one device reports `spoken`, write the normal answer first, then leave one blank line before the quoted footer. Omit the horizontal rule.

```markdown
<normal answer>

> `audio-notify:`\
> <summary>
```

Use one blockquote for the vertical line beside both lines. Format only `audio-notify:` as inline code, then use a Markdown hard line break before the plain-text summary. Copy the spoken summary verbatim, omitting only the leading `<thread title> update, ` from the footer. Keep that prefix in the audio and leave the label unspoken. Put nothing after the footer. For requested spoken progress, include its exact text in the corresponding Work update.

Omit the footer for disabled or skipped sends and whenever playback is unconfirmed. Report pending, silent-only or failed delivery accurately in the answer, including any partial failure before the footer.

## Audio delivery

Broadcast normally. The Mac controls automatic playback. Use `--device` only for an explicitly targeted send. Prefer one or two short sentences; omit credentials and unnecessarily sensitive content.

The server is `https://hetzner.tail6650cb.ts.net:8444` (Tailscale required). The receiving device must be paired, listening, and reachable. Agent credentials live in `~/.config/audio-notifications/client.json` on the Mac, nixpi, t3os-1 and every machine set up with `setup-machine.sh`; never print them or embed them in source/APKs.

Use the current thread title. In T3, look it up with `t3_thread_read` using `T3CODE_THREAD_ID` if needed. If the title is unavailable, choose a short, descriptive task name. Keep it to one line and at most 80 characters, omitting secrets and private details. Preserve the thread ID and title in continuation summaries and reuse both for later updates and retries.

The helper automatically includes the T3 project ID and display name, or the native Codex workspace folder name when available. They appear in history and do not change the spoken text. In T3 it also includes the environment ID, so the **T3** button on the Mac and Android widgets can open this thread.

Pass `--thread-title` on every send. The helper uses the current T3 thread ID or, outside T3, the verified Codex thread ID. It rechecks role, settlement and the conversation's effective preference on every send. Keep the title stable across turns.

Use the bundled helper (Python 3, standard library only):

```sh
python3 scripts/notify.py send 'Android USB camera app update, I fixed the camera preview and the tests passed.' --thread-title 'Android USB camera app' --wait 30
python3 scripts/notify.py devices
python3 scripts/notify.py status MESSAGE_ID
```

`send` accepts `--device DEVICE_ID`, `--ttl 300`, and `--key UNIQUE_REQUEST_ID`. It generates an idempotency key if omitted and prints it before sending. Reuse that key and the same payload after an uncertain timeout; do not blindly send a new request that might speak twice. Keys/receipts are retained seven days after message expiry.

A `202` response means the server queued the message. Only `spoken` confirms playback completion. A `silent` receipt confirms a history copy. A queued copy with `silent: true` still awaits history sync and never plays automatically. The helper's `--wait` waits for audible recipients and accepts silent copies without waiting for offline history sync. It exits 2 on failure, expiry or pending audible playback at timeout. A skipped send exits 0 without a delivery receipt. Speech expires after five minutes by default.

For pairing, run `python3 scripts/notify.py pair-code`. It creates a one-use code valid seven days; give that code to the user to enter in the app's pairing settings. Pairing a replacement installation creates a new device; remove obsolete devices only when requested with authenticated `DELETE /v1/devices/:id`.
