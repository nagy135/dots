---
name: new-secret
description: Add a new secret, password, token or API key to the local Keyfold vault on macOS. Use for requests like "add new secret, ssh → sensory-minds" or when the user invokes new-secret without a path.
---

# Add a Keyfold secret

1. Use the path the user gives. If the path is missing, ask “Where in Keyfold should I save it? For example, ssh → sensory-minds.” Wait for the path before requesting the password. Path labels are visible in Keyfold. Never include a password in a label.
2. Split on `->`, `→` or `/`, trim surrounding spaces and preserve case and internal spaces. A single label creates a root entry. Ask for clarification if a component is empty or the path is ambiguous. Pass each label as a separate, safely shell-quoted argument. The last label is the secret name.
3. On the Mac that owns the vault, run the check below with those labels. The helper requires Swift, the Keyfold checkout at `~/Code/keyfold` and an existing `~/.credentials-v1.json`. If a path is taken or crosses an existing secret, ask for a different path and check again. Never overwrite an entry. For other errors, report the blocker before collecting anything.

   ```sh
   "$HOME/.agents/skills/new-secret/scripts/add" --check 'ssh' 'sensory-minds'
   ```

4. Ask for the password in a private input card, never in chat. Call `request_secret` with `delivery: "file"`, label `Keyfold · <path>` and reason `Enter the single-line password to encrypt in Keyfold on this Mac.` Use one masked input. On cancellation or timeout, stop. Never read the returned file into the conversation, shell variables or command arguments.
5. Immediately pass the **file path** returned by the card to this command with the same labels. Replace the example path and labels using safe shell quoting. Remove only the card's temporary file, even if saving fails.

   ```sh
   (
     secret_file='/path/from/the/private/card'
     trap 'rm -f -- "$secret_file"' EXIT
     "$HOME/.agents/skills/new-secret/scripts/add" --stdin 'ssh' 'sensory-minds' < "$secret_file"
   )
   ```

   If the harness has no private card, run the same helper with `--prompt` and the labels instead of steps 4–5. It opens a masked macOS dialog. Never use a normal chat question for the value or ask the user to paste it into a terminal.

6. Confirm the saved path only after the helper reports success. It checks the encrypted entry and preserves the previous entries without unlocking them. Keyfold refreshes when reopened. Keep the value out of logs, clipboard, notifications and replies.
