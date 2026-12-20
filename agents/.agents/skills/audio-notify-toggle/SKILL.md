---
name: audio-notify-toggle
description: Check ~/.cache/audio-notify-toggle-enabled at the start of each turn and before sending. Automatically speak a short result on paired devices while the file exists.
---

# Audio Notify Toggle

## Check the toggle

First run `test -f "$HOME/.cache/audio-notify-toggle-enabled"`. Repeat before each notification, including the final response and after resuming work. If the file is absent or the check fails, skip audio silently. The Audio Notify Toggle app owns the file. Never create, remove, or edit it as part of this skill. Ignore old chat toggles and saved preferences. Keep only the thread ID and title across turns.

While enabled, send one brief spoken summary when the turn's work finishes. Explain the outcome or blocker. Skip startup announcements. If the user specifically asks for spoken progress, also speak meaningful milestones during that turn while the file exists. The request only selects the level of detail. It cannot enable delivery. Leave other notification channels alone.

## Written copy in chat

Include the exact spoken text in the corresponding commentary update or final answer, even if delivery fails. Add details separately as needed. Report delivery failures accurately. A skipped send needs no announcement.

## Audio delivery

The notification will be spoken aloud on every paired device unless a device is selected. Prefer one or two short sentences; omit credentials and unnecessarily sensitive content.

The server is `https://nixpi.tail6650cb.ts.net:8444` (Tailscale required). The receiving device must be paired, listening, and reachable. Agent credentials live in `~/.config/audio-notifications/client.json` on the Mac and nixpi; never print them or embed them in source/APKs.

Group every spoken update by conversation. Use the same thread ID and short, descriptive title for progress updates, completions, later turns and retries. Keep both in continuation summaries. The title appears above the messages on Android and is never read aloud. Choose a stable task name such as "Android build" (one line, at most 80 characters), omitting secrets and private details. Keep the notification text itself unchanged.

Pass `--thread-title` on every send. The helper uses `T3CODE_THREAD_ID` or, if absent, `CODEX_THREAD_ID`. If neither is available, pass `--thread-id` with the current conversation ID. If the host exposes no suitable ID, generate one UUID once and reuse it for that conversation. IDs accept 1–128 ASCII letters, digits, dots, underscores, colons or hyphens. Never reuse a thread ID across independent conversations. Each distinct message still gets its own idempotency key.

Use the bundled helper (Python 3, standard library only):

```sh
python3 scripts/notify.py send 'The build is finished and the tests passed.' --thread-title 'Android build' --wait 30
python3 scripts/notify.py devices
python3 scripts/notify.py status MESSAGE_ID
```

Resolve `scripts/notify.py` relative to this skill folder. Always use this helper for delivery. It checks the marker again and returns `{"skipped": "disabled"}` without sending if it is gone. `send` accepts `--device DEVICE_ID`, `--ttl 300`, and `--key UNIQUE_REQUEST_ID`. It generates an idempotency key if omitted and prints it before sending. Reuse that key and the same payload after an uncertain timeout; do not blindly send a new request that might speak twice. Keys/receipts are retained seven days after message expiry.

`202` means queued, not spoken. Report spoken only when the delivery status is `spoken`; `failed`, `expired`, and a still-queued message are distinct results. A spoken receipt means Android's TTS engine finished, not proof that the person heard it. A disabled skip exits 0. For a submitted message, `--wait` exits 0 when all recipients report spoken and 2 for failed, expired, or still-queued delivery. An offline phone receives queued messages upon reconnection until their TTL expires (default five minutes).

For pairing, run `python3 scripts/notify.py pair-code`. It creates a one-use code valid seven days; give that code to the user to enter in the app's pairing settings. Pairing a replacement installation creates a new device; remove obsolete devices only when requested with authenticated `DELETE /v1/devices/:id`.
