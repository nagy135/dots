---
name: secret-share
description: "Share a login and password, another secret, a private HTML page or an image through an expiring, end-to-end encrypted link on secret.infiniter.tech. Invoking it asks for the credentials in a private input card (never in chat) and returns a one-time link. Also use it when asked to share a secret with someone, to send something viewable once or for a limited time, or to check, list or revoke such links."
---

# Secret Share

`secret-share` encrypts content on this machine and uploads only ciphertext to
nixpi. The decryption key exists only in the link's `#fragment`, which browsers
never send to the server. A link opens a page with a **Reveal** button; only
Reveal counts as a view, so chat link previews do not use it up. The default is
**one view within 24 hours**, after which the server deletes the ciphertext.

Viktor sees every share and its history (created, opened with client and IP,
used up, expired, deleted) at <https://secret.infiniter.tech/dashboard>.

## Default workflow when invoked

An invocation, with or without arguments, is a request to share credentials.
Do not ask in chat what to share. Run these steps right away:

1. **Collect the values.** Call `request_secret` immediately with
   `delivery: "file"` and these fields: `login` (label "Login",
   `secret: false`) and `password` (label "Password"). Use other fields only if
   the invocation names something else, for example an API key, a PIN or a
   single Wi-Fi password. In `reason`, say that the values are encrypted on this
   machine and never appear in chat.
2. **Create the share** in a single command that reads the returned files (see
   below). Take the label, view count and lifetime from the invocation when
   given (for example "for Anna, 3 views, 7 days"). Otherwise use the label
   `Login for <recipient or service>`, or `Shared login` when neither is known,
   with the defaults of one view and 24 hours.
3. **Reply with the link:** the complete URL including the part after `#`, when
   it expires, how many views it allows, and one line pointing to the dashboard
   for its status. Never repeat the secret values.

## Client

- CLI: `node ~/Code/secret-share/bin/secret-share.mjs`. It has no npm dependencies, needs Node 22.13 or newer and must be run on the Mac.
- Config: `~/.config/secret-share/client.json` (API URL and token). Never print it.
- The API is only reachable over Tailscale (`http://nixpi.tail6650cb.ts.net:8447`).

## Never let secret values into the conversation

The point of this skill is that the secret never appears in chat, in your
context or in logs. **Do not ask the user to paste a secret in chat, and never
`cat`, echo or otherwise print secret values.**

Collect secrets with the `request_secret` tool using `delivery: "file"`. Use one
field per value (for example `login` with `secret: false`, `password`). Read
those files only inside the same command that creates the share:

```sh
cli=~/Code/secret-share/bin/secret-share.mjs
printf 'Login: %s\nPassword: %s\n' "$(cat "$login_file")" "$(cat "$password_file")" |
  node "$cli" create --label 'GitLab login for Anna' --stdin
```

For a single value: `node "$cli" create --label 'Wi-Fi password' --file "$secret_file"`.

The label is visible on the dashboard and stored unencrypted. Describe what the
share is and who it is for; never put the secret in it.

If the user has already pasted a secret into chat, you may still share it, but
point out that it is now in the chat transcript and should be rotated after use.

## HTML pages and images

```sh
node "$cli" create --label 'Floor plan for the movers' --file /abs/path/plan.png
node "$cli" create --label 'Onboarding notes' --file /abs/path/notes.html --views 3 --ttl 7d
```

The type is inferred from the extension (`.txt`, `.html`, `.png`, `.jpg`,
`.gif`, `.webp`, `.svg`); `--type` overrides it. Other files are offered as a
download. HTML renders in a sandboxed frame with **no scripts and no external
requests**, so put CSS inline and embed images as `data:` URIs. Do not use HTML
to carry credentials you would otherwise need to see; share those as text, as
shown above.

## Options

- `--views N`: permitted reveals, 1 to 20 (default 1).
- `--ttl 30m|24h|7d|SECONDS`: lifetime, 60 seconds to 30 days (default 24h).

Use the defaults unless the user asks for something else.

## Result

`create` prints JSON with `url`, `expiresAt` and `maxViews`. Return the
**complete** URL including the part after `#` (without it the link cannot be
decrypted), the expiry and the view limit. The link itself grants access: give
it only to the user, and do not put it in commits, tickets, notes or other tools.
Suggest sending a sensitive link over a different channel than the one used to
agree on it, and rotating the shared credential if the dashboard shows an
unexpected view.

## Status, history and revoking

```sh
node "$cli" list            # all shares, newest first
node "$cli" status ID       # one share with its event history
node "$cli" delete ID       # revoke now; the ciphertext is erased
```

`ID` is the 22-character path segment of the link. Revoke when asked to, or
once the user confirms the recipient has what they need. History is kept after
the content is gone.

## Errors

- **Could not reach the API:** check that Tailscale is connected. Do not retry a `create` blindly after a timeout; check `list` first so you do not create duplicates.
- **HTTP 401:** the token in the config does not match the server. Report it; do not create a new token unasked.
- **HTTP 413:** the encrypted content exceeds 10 MB.

## Source and details

Code, security model, API and this skill live in
<https://github.com/nagy135/secret-share> (local checkout `~/Code/secret-share`).
After sharing, tell the user that is where to find how the skill and service
work. The canonical copy of this skill is `skill/SKILL.md` in that repository;
the installed copy is `~/.agents/skills/secret-share/SKILL.md`.
