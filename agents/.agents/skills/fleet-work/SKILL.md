---
name: fleet-work
description: Work across Viktor's Macs, NixOS hosts, the T3OS laptop and Home Assistant using T3 Code, SSH and Git. Use nix-hosts for fleet configuration and deployments. Covers the sensory-minds Mac relay.
---

# Fleet work

## Devices and configuration

Use `nagy135/nix-hosts` on `master` for all five Nix targets. Read its
`AGENTS.md` before editing configuration or deploying. Use `~/Code/nix-hosts`
on either Mac and the root-owned `/etc/nix-hosts` on NixOS. Select the target
explicitly. Leave `/etc/nixos` in place for recovery and runtime files.

| Device | Access from the Mac | Flake target in `nix-hosts` |
| --- | --- | --- |
| Sensory Mac | Local as `Viktor` | `sensory` |
| Personal Mac | Local as `viktornagy` | `personal` |
| Raspberry Pi 5 | `infiniter@nixpi.tail6650cb.ts.net` or `root` for deployment | `nixpi` |
| Raspberry Pi Zero 2 W | `infiniter@nixzero.tail6650cb.ts.net`, then `sudo -i` for deployment | `nixzero` |
| Hetzner | `root@91.99.204.136` | `hetzner` |
| Home Assistant Pi 4 | `ssh -p 22222 root@homeassistant.tail6650cb.ts.net` | Managed separately with Home Assistant OS |
| T3OS laptop `t3os-1` | `ssh t3os-1` or `viktor@t3os-1.tail6650cb.ts.net` | None. Runs T3OS on Ubuntu 26.04 |

The repositories `nagy135/nix-darwin` and `nagy135/nix-server` are deprecated.
Never edit them or deploy from them. The `nix-darwin` framework remains a
dependency of `nix-hosts`. The fleet service map also lives in `nix-hosts`.

T3 Code provides the fleet's agent sessions through its running backends.
Use SSH for remote commands and Git to transfer source changes. A T3 Code
connection does not share files or synchronize repositories; verify which host
and checkout the selected backend is using.

Initiate fleet connections from the Mac. Home Assistant runs the `rpi4-64`
Home Assistant OS image. Its boot configuration is `/mnt/boot/config.txt`.
Use the host shell on port `22222` for this device.

## T3OS laptop

`t3os-1` is a Lenovo IdeaPad 710S-13IKB (4 threads, 8 GB RAM) that runs agents
through Claude Code, Codex and T3 Code. It is not a Nix machine: do not deploy
`nix-hosts` to it, and install missing tools with `sudo apt-get install -y`.
`sudo` needs no password. Read `/etc/t3os/AGENTS.md` on the laptop before
working there and keep repositories in `~/Code`.

- Login works only over SSH with the Sensory Mac's key. The console is locked.
- The BIOS has not detected the built-in Wi-Fi card since the install on
  2026-12-31. The laptop is online through a phone with USB tethering, so an
  unreachable `t3os-1` usually means the phone is disconnected. Ask Viktor to
  check it. Remove this note once a network adapter or the card works.
- Keep `nvme_core.default_ps_max_latency_us=0 pcie_aspm=off` in
  `/etc/default/grub`. The installer found the SSD only after these were added.
- The T3OS files are in `~/t3os` on the Sensory Mac and the settings in
  `~/.config/t3os`. Check the laptop with `~/t3os/bin/t3os-doctor t3os-1` and
  update it as described in `~/t3os/docs/daily-use.md`. Never update with the
  USB stick, because its installer can erase the disk.

## New machines

Every new Linux machine that runs agents gets the same setup as the others by
default: the shared skills, Viktor's global instructions for Claude and Codex,
and audio notifications turned on. Viktor decided this on 2027-01-01. Follow
"New machines" in `~/.dots/AGENTS.md` as part of adding the machine and add it
to the device table above.

## Git under sensory-minds

A worker checkout under `~/services/sensory-minds` uses the Macbook relay
workflow: pushing to its `origin` hands work back toward the Mac, which handles
the external provider. It does not publish directly to that provider.

The physical exchange is a bare `<repo>.git` beside the worker's checkout.
The worker's `origin` points to that bare repository; the Mac has a separate
remote pointing to it over SSH. The Mac's own `origin` remains the external
provider. This lets workers publish results while the Mac is offline, without
copying provider credentials or requiring worker-to-Mac SSH.

- The Mac pushes the starting commit or branch to the exchange remote.
- The worker fetches its `origin`, works, and pushes results there.
- The Mac fetches the worker remote, reviews and integrates the result, then
  publishes to its own `origin` when requested.

Name worker result branches `<device>/<branch>`, adding the device prefix only
once. Keep existing upstreams when transferring a starting branch. Outside
`sensory-minds`, inspect the configured remotes and use direct provider access
when available; do not assume every repository uses the relay.

Before changing a checkout, check the host, working tree, branch, and fetch/push
URLs. Use a separate worktree when another session owns the checkout. Transfer
committed source changes; keep credentials and runtime data on their devices.

## Required delivery for changes on Nix machines

Whenever modifying something on another Nix machine, complete the delivery in
the same task:

1. Commit our changes, integrate them into the repository's intended branch
   (`master` for `nix-hosts`), and push that branch to `origin`. A commit left
   only in a temporary worktree, another branch, or a relay is not delivered;
   complete the Mac relay integration and push to the Mac's `origin` when that
   workflow applies.
2. Pull the published branch on each affected machine. For system changes, follow
   the build and activation instructions in `nix-hosts/AGENTS.md` on the target.
   Keep nixpi as the build worker for nixzero. For other projects, use their
   delivery instructions. Verify static files directly when no build is needed.
3. Verify the target has the published commit and any required build succeeded.
   Remove temporary worktrees and branches created for the task once integrated.

Do not leave our changes uncommitted, confined to a worktree or another branch,
or awaiting a later push, pull, or build. If delivery or the build is blocked,
report the exact blocker and remaining steps rather than claiming completion.
Preserve unrelated uncommitted changes: do not commit, discard, or stash them
as cleanup. Report any such changes still present at the end of the turn.

## Skill copies

Edit `~/.dots/agents/.agents/skills/fleet-work`. Follow `~/.dots/AGENTS.md`
to publish and synchronize the Mac, nixpi and t3os-1. Verify Claude and Codex
resolve the updated skill through `~/.agents/skills/fleet-work` on each host.
