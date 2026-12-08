---
name: secret-share
description: "Share a login, a password, both, an API key, a note or other secret, a private HTML page or an image through an expiring, end-to-end encrypted link on secret.infiniter.tech. The text after the invocation names the share and says which values to collect (e.g. \"just one login for facebook.com\"); values are entered in a private input card, never in chat, and the user gets a one-time link. Also use it when asked to share a secret with someone, to send something viewable once or for a limited time, or to check, list or revoke such links."
---

# Secret Share

`secret-share` encrypts content on this machine and uploads only ciphertext to
nixpi. The decryption key exists only in the link's `#fragment`, which browsers
never send to the server. A link opens a page showing the share's **title** and
a **Reveal** button; only Reveal counts as a view, so chat link previews do not
use it up. The default is **one view within 24 hours**, after which the server
deletes the ciphertext.

Viktor sees every share by title, with its history (created, opened with client
and IP, used up, expired, deleted), at <https://secret.infiniter.tech/dashboard>.

## Default workflow when invoked

An invocation is a request to share secret values. The text after the
invocation (the arguments) describes **what the share is for** and, often,
**which values it contains**. Do not ask follow-up questions in chat; interpret
the text and run these steps right away.

### 1. Decide the title and the fields

**Title** (`--label`): a short, human-readable name for the share, shown to the
recipient above the Reveal button and on the dashboard. Derive it from the
arguments; tidy it up rather than copying the sentence verbatim. The title is
stored **unencrypted**, so it must never contain a secret value.

**Fields**: the values to collect, each with a short display name that the
recipient sees next to the value. Pick them from the arguments:

| Arguments say | Fields |
| --- | --- |
| nothing about which values, or "login", "credentials", "account" | `Login` + `Password` |
| "just the password", "only password", "the PIN" | `Password` (or `PIN`) |
| "just one login", "only the username/email" | `Login` (or `Username` / `Email`) |
| "API key", "token", "Wi-Fi password", "recovery code" | one field named after it |
| "login, password and 2FA codes" or another list | one field per item, in that order |
| "a note", "some text", "instructions", "longer text" | `Note`; see multi-line text below |

Examples:

| Invocation arguments | Title | Fields |
| --- | --- | --- |
| *(none)* | `Shared login` | Login, Password |
| `random credentials to test` | `Test credentials` | Login, Password |
| `Just one login to log in to facebook.com` | `Facebook login` | Login |
| `GitLab for Anna, 3 views, 7 days` | `GitLab login for Anna` | Login, Password (`--views 3 --ttl 7d`) |
| `only the Wi-Fi password for guests` | `Guest Wi-Fi password` | Wi-Fi password |
| `Stripe test API key` | `Stripe test API key` | API key |

Also take the view count (`--views`, 1 to 20) and lifetime (`--ttl`, up to 30
days) from the arguments when given; otherwise keep the defaults (one view, 24
hours).

### 2. Collect the values privately

Call `request_secret` immediately with `delivery: "file"` and one entry per
field in `fields`. Use the display name as its `label`, a lowercase `name`
(e.g. `login`, `password`, `api_key`), and `secret: false` only for values that
are not secret (a login, username or email). Set the card's `label` to the share
title. In `reason`, say that the values are encrypted on this machine and never
appear in chat.

`request_secret` inputs are single-line. For **multi-line text** (notes,
instructions, several codes on separate lines), do not use the card. Instead:

```sh
dir="$(mktemp -d)" && chmod 700 "$dir" && : > "$dir/note.txt" && chmod 600 "$dir/note.txt" && open -e "$dir/note.txt"
```

Ask the user, in one short line, to paste the text into the TextEdit window that
opened, save it and reply when done. Then use `--field "Note=@$dir/note.txt"`
and delete the directory in the same command as `create`.

### 3. Create the share

Never `cat`, echo or otherwise print the values. Pass each file with
`--field 'Display name=@path'`, in the order the recipient should see them,
in a single command:

```sh
cli=~/Code/secret-share/bin/secret-share.mjs
node "$cli" create --label 'Facebook login' --field "Login=@$login_file"
node "$cli" create --label 'GitLab login for Anna' --views 3 --ttl 7d \
  --field "Login=@$login_file" --field "Password=@$password_file"
```

The recipient sees each field with its own Copy button. One trailing newline is
removed from every value.

### 4. Reply with the link

Give the **complete** URL including the part after `#` (without it the link
cannot be decrypted), the title, when it expires, how many views it allows, and
one line pointing to the dashboard for its status. Never repeat the secret
values. Finally, mention <https://github.com/nagy135/secret-share> for details
on how the skill and service work.

If the user pasted a secret into chat instead, you may still share it, but point
out that it is now in the chat transcript and should be rotated after use.

## Client

- CLI: `node ~/Code/secret-share/bin/secret-share.mjs`. It has no npm dependencies, needs Node 22.13 or newer and must be run on the Mac.
- Config: `~/.config/secret-share/client.json` (API URL and token). Never print it.
- The API is only reachable over Tailscale (`http://nixpi.tail6650cb.ts.net:8447`).

## HTML pages and images

```sh
node "$cli" create --label 'Floor plan for the movers' --file /abs/path/plan.png
node "$cli" create --label 'Onboarding notes' --file /abs/path/notes.html --views 3 --ttl 7d
```

The type is inferred from the extension (`.txt`, `.html`, `.png`, `.jpg`,
`.gif`, `.webp`, `.svg`); `--type` overrides it. Other files are offered as a
download. HTML renders in a sandboxed frame with **no scripts and no external
requests**, so put CSS inline and embed images as `data:` URIs. Do not use HTML
to carry credentials you would otherwise need to see; use `--field` for those.

## The link

The link itself grants access: give it only to the user, and do not put it in
commits, tickets, notes or other tools. Suggest sending a sensitive link over a
different channel than the one used to agree on it, and rotating the shared
credential if the dashboard shows an unexpected view.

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
The canonical copy of this skill is `skill/SKILL.md` in that repository; the
installed copy is `~/.agents/skills/secret-share/SKILL.md`. Keep them identical.
