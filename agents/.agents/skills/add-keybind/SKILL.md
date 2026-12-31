---
name: add-keybind
description: Add or change a global macOS shortcut in Viktor's keybind-launcher config in nix-hosts, then rebuild and switch to it. Use for requests like "set its keybind to cmd+opt+ctrl+d", "add a keybind for Keyfold" or "bind this app in keybind-launcher". Skip for shortcuts inside a single app, such as Claude Code, T3 Code, Rex or Neovim.
---

# Add a keybind

The config is `~/Code/nix-hosts/darwin/home/keybind-launcher.nix` on the `sensory` Mac. The live `~/.config/keybind-launcher/config.toml` is generated from it, so never edit that file. From another machine, use the fleet-work skill to reach the Mac.

## Settle the key and the target

1. Take the target from the request or the conversation, such as the app you just built. Ask if it is unclear.
2. If Viktor didn't give a key, ask for one before editing anything. Suggest one or two free keys that fit the target. Never pick a key yourself.
3. Write the key in the order `ctrl+alt+shift+cmd+<key>`. Option and opt mean `alt`. It needs Command, Option or Control, unless it is a function key.
4. Check that it is free. The list includes Hammerspoon and Raycast shortcuts, in the same order:

   ```sh
   ~/.local/bin/keybind-launcher list | awk -F'\t' -v key='ctrl+alt+cmd+d' '$1 == key'
   ```

   If it is taken, say by what and ask for another key or permission to replace it.

## Edit

Read `AGENTS.md` in nix-hosts, check `git status -sb` and pull with `git pull --ff-only origin master`. Preserve unrelated changes. Add one line to the fitting group, next to its neighbours in the existing order:

- **App:** `(app "ctrl+alt+cmd+d" "Thread Deck")`. Use the installed app name, bundle ID or full path. Pressing the key again returns to the previous app.
- **Command or script:** `{key = "ctrl+alt+cmd+r"; description = "Run a report"; symbol = "terminal"; script = "~/.local/bin/report"; args = [];}`. Use `command` instead of `script` and `args` for a shell command.
- **Key registered by the app itself:** `(ownedShortcut "<bundle id>" "<app>" "<key>" "<label>" "<SF Symbol>")`. This only lists it in the launcher. Set the same key in the app. Use `raycast` the same way for Raycast.
- **Hammerspoon action:** edit `hammerspoon-bindings.nix` beside it. Both Macs share that file.

To change a key, edit the existing entry instead of adding a second one.

## Rebuild and switch

The request covers committing, pushing and switching, so don't ask again. Stop if a check fails or the build changes more than the launcher and shortcut files.

1. In nix-hosts, run these at the same time: `bash scripts/check-hosts.sh`, `nix flake check --all-systems --no-build --no-write-lock-file` and `nh home build -c 'Viktor@sensory' .`.
2. Commit only the binding, for example `feat(darwin): bind Control+Option+Command+D to Thread Deck on sensory`, and push to `master`.
3. Switch with `nh home switch -c 'Viktor@sensory' .`. This is enough for keybinds. A full Darwin switch isn't needed.
4. Run the verification block under “Hammerspoon shortcuts on sensory” in `AGENTS.md`. `reload` reports a key that another app already holds.

## Try it

Press the key and check that it did the right thing. Skip this for actions that send, delete or change something, and say it wasn't pressed.

```sh
hs -t 3 -c 'hs.eventtap.keyStroke({"ctrl","alt","cmd"}, "d", 0)' </dev/null
```

For an app, press it twice: it should open, then return to the previous app. If a press does nothing, check whether the app stays active without a window.

Reply with the key, what it opens and whether the press worked.
