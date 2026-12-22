---
name: mac-notification
description: Send a native Mac notification that stays on the desktop until dismissed. Use when the user asks for a Mac or macOS notification, asks to be notified on their Mac, or invokes $mac-notification.
---

# Mac notification

Send one persistent alert on the user's Mac at the requested moment. For “send me a Mac notification”, send it now. For “notify me on my Mac when the build finishes”, wait for the outcome and include success or failure. Send further alerts only as requested. Discussing or editing the skill alone does not trigger a send.

## Check persistence

Run `terminal-notifier -diagnose` on the Mac. The expected alert style is `alerts (stay until dismissed)`. macOS controls persistence per app in **System Settings → Notifications → terminal-notifier**. Allow notifications, enable Desktop and Lock Screen, and select **Persistent**. If the style is Temporary, switch it to Persistent for this app and verify again. If blocked, explain the missing setting before claiming persistence.

Leave privacy, Focus and sleep settings alone. A sleeping display can hide the alert, and locked previews may hide the message until unlock.

## Send without expiration

Use the requested text or a short, concrete summary. Pass the title and message as quoted arguments. Give every send a fresh group ID so a later alert leaves earlier ones intact.

```sh
group="mac-notification-$(uuidgen)"
terminal-notifier -title "$title" -message "$message" -sound default -group "$group"
```

Leave each alert in place until the user dismisses it. Never set an expiry, schedule cleanup, reuse a group ID, or remove an alert on task completion. Persistence applies to each alert independently of how often the user wants updates.

Check the send's exit status. On failure, report the error. To verify delivery, use `terminal-notifier -list "$group"`. A delivery record alone cannot prove the alert was visible. Include the same message text in chat.
