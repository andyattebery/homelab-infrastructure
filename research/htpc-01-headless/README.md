# htpc-01 headless when not gaming (2026-12-04)

Researched 2026-12-04 against Bazzite `main` (htpc-01 runs `bazzite-deck` `stable`
`45.20261203`, the latest release), ChimeraOS `gamescope-session` `main`, gamescope `master`,
systemd `main` and `v262` (the host's), and this repo at `d840365`. Repo line citations are to
that commit, which is before the `gpu-mode` change this research led to. **[I]** marks inference.

The host part, after the owner's 15:00 reboot:
- 15:05–15:06 CST, read-only: sessions, VRAM per DRM client from `/proc/*/fdinfo`, and the cgroups
  of the session's processes.
- Later that afternoon, read-only: display connectors and CEC devices, then the systemd version and
  logind's idle state (15:22).
- After the decisions: the first `gpu-mode comfy` with session control (15:54) settled Open
  questions 1 and 2. The 15:55 boot and `gpu-mode game` (15:57) followed.
- 19:43–19:46 CST, read-only: the journal of boots −3 to 0, which settled Open question 4.

**Question:** can htpc-01 (bazzite-deck, RX 9070 XT, 16 GB) skip starting a desktop or Steam, so
ComfyUI, llama-swap, Tdarr or the sweep agent get that VRAM when nobody is gaming?

**Prompted by** (owner, 2026-12-04): after the latest Bazzite update, the full Plasma desktop was
running instead of Gaming Mode, with one Wayland process holding ~3.5 GB of VRAM. It was killed
before anyone inspected it. After a reboot, Gaming Mode came back.

The journal later showed why. gamescope crashed in a loop when the card ran out of VRAM during a
ComfyUI job, and gamescope-session-plus fell back to the desktop. See "Why Plasma was up after the
update".

## Bottom line

**Yes, with two standard systemd switches. Bazzite has no headless option of its own.**

- **Now, no reboot:** `systemctl stop display-manager.service` ends the autologin session, whether
  it is Gaming Mode or Plasma. `systemctl start display-manager.service` brings it back.
- **At boot:** `systemctl set-default multi-user.target` boots without a display manager.
  `systemctl set-default graphical.target` restores today's boot.

Bazzite's own switches, `ujust set-default-game-mode` and `ujust set-default-desktop`, only pick
*which* session logs in automatically. Both choices are desktop sessions.

**What it frees:**
- Gaming Mode, measured today: about 1.0–1.4 GB. That is Steam's web UI, gamescope with its
  Xwayland servers, the MangoHud overlay, and Steam itself.
- The kernel keeps 57 MiB, which headless does not free.
- Plasma, as the update left it running: one process at ~3.5 GB.

**Decided (owner, 2026-12-04):**
- **The session follows `gpu-mode`.** `game` starts it. `comfy`, `llm`, `tdarr` and `sweep` stop
  it. The choice persists through the default target, the same way the containers' boot state
  persists through their drop-ins.
- **logind suspends the host when idle,** with `IdleAction=suspend` and `IdleActionSec=1h`, the
  owner's Steam timer. It applies from the next boot.

**What else headless means:**
- Steam no longer suspends the host; logind does, per the decision above.
- A short press of the power button does nothing.
- The TV shows a text console.
- Steam comes back only after `gpu-mode game`.

## How the session starts on bazzite-deck

From Bazzite's source, confirmed on the host where noted:

1. `graphical.target` wants `display-manager.service`, which is `sddm.service` on the deck image.
   The default target on the host is `graphical.target`.
   - The deck build installs `sddm`, removes `plasma-login-manager` and enables `sddm.service`
     (`build_files/bazzite-deck/01-configure-desktop.sh`).
   - Non-deck Bazzite 45 moved to Plasma Login Manager (bazzite#6408). The deck image did not.
2. SDDM logs in automatically, with `Relogin=true` and
   `Session=gamescope-session-ogui-steam.desktop` (`/usr/lib/sddm/sddm.conf.d/holo.conf`).
   - At every boot, `bazzite-autologin.service` runs. It is a oneshot,
     `Before=display-manager.service` and `WantedBy=multi-user.target`.
   - It always writes the `User=` override.
   - It writes a `Session=` override only if `zz-holo-autologin.conf` does not exist yet. That
     session is Plasma if `/etc/bazzite/desktop_autologin` exists, otherwise Gaming Mode.
   - steamos-manager changes the session with further files in `/etc/sddm.conf.d/`. The temporary
     one is `zzt-steamos-temp-login.conf` (bazzite#6401).
   - On the host, session 1 is `Service=sddm-autologin`, `Desktop=gamescope`.
3. The session's launcher, `/usr/bin/gamescope-session-plus ogui-steam`, starts the **user unit**
   `gamescope-session-plus@ogui-steam.service` in uid 1000's user manager.
   - It waits on that unit, and traps HUP/INT/TERM to stop it.
   - Bazzite attaches `steamos-powerbuttond` to that unit
     (`build_files/bazzite-deck/04-finalize.sh`).
   - On the host, `gamescope-wl`, `Xwayland`, `steam`, `steamwebhelper` and `mangoapp` all run in
     `user@1000.service/app.slice/app-gamescope\x2dsession\x2dplus.slice/gamescope-session-plus@ogui-steam.service`.
     Only `sddm-helper` is in `session-1.scope`.

What follows:

- **Stop the display manager, not the session.** With `Relogin=true`, SDDM logs straight back in
  when a session ends. bazzite#6401 measured about 0.5 s. Killing Steam, gamescope or kwin just gets
  a fresh session.
- **The session can outlive the display manager.**
  - gamescope and Steam run in the user manager, not in SDDM's session scope (confirmed above).
  - Stopping SDDM ends `session-1.scope`. The launcher's trap is then the only thing that stops
    the user unit.
  - The user manager stays up while uid 1000 has any session open. That includes the ssh session
    that runs `gpu-mode`, because Ansible's user is the autologin user.
  - If the trap does not fire, gamescope and Steam keep their VRAM. On the first stop it did fire
    (Open question 1). gpu-mode keeps an explicit stop for the case where it does not.
- **Bazzite does not reset the boot target.** Bazzite `main` never runs `systemctl set-default`.
  Every `set-default` match is `steamosctl`, `pactl` or `btrfs subvolume`. The default-target
  symlink lives in `/etc`, which rpm-ostree carries across updates **[I]**.
- **A headless boot still prepares the next session start.** `bazzite-autologin.service` is
  `WantedBy=multi-user.target`, so it runs on a headless boot too.
- **A headless boot brings up every workload.** Caddy, the nas-01 CIFS mounts, the sleep-inhibitor
  and the gpu-mode drop-ins are all `WantedBy=multi-user.target`. The mount watchdog is a timer
  under `timers.target`.

## What it frees, in this host's terms

### Measured 2026-12-04 15:05 CST

The host was in Gaming Mode, in `gpu-mode comfy` with ComfyUI idle, with 1,365 MiB in use of
16,304 MiB. Figures are per DRM client, from `drm-resident-vram` and `drm-shared-vram` in
`/proc/*/fdinfo`.

| process | resident MiB | of which shared |
|---|---|---|
| `steamwebhelper` (2 clients) | 565 | 224 |
| `Xwayland` (2 clients) | 363 | 319 |
| `gamescope-wl` | 308 | 295 |
| `mangoapp` (MangoHud overlay) | 122 | 96 |
| `steam` | 29 | 0 |
| `python` (ComfyUI, idle) | 304 | 0 |

A shared buffer appears under every client that holds it, so these figures double-count. The
first stop, at 15:54, gave the real split:
- With the session stopped, the only client left was ComfyUI's `python`, at 5,197 MiB of the
  5,254 MiB in use. The kernel's own share is therefore 57 MiB.
- So at 15:05 the session held 1,365 − 304 − 57 ≈ 1,004 MiB.
- Stopping it at 15:54 freed 1,330 MB (6,584 → 5,254 MB). That figure includes any change in
  ComfyUI's own use during the 60 s settle wait.
- At 15:57, `gpu-mode game` started it on an otherwise empty card: 88 MB in use before, 1,530 MB
  just after Steam came up, so ~1,442 MB.
- Before the stop, I estimated from fdinfo alone that the session held 772–920 MiB and the kernel
  141–289 MiB. That was low. It assumed every shared buffer had two holders among the listed
  clients, which did not hold.

### Earlier whole-device figures

These are from times when the session was up:

| state | in use, whole device | source |
|---|---|---|
| nothing loaded (bench fixture) | 647 MB of 16,304 MB | `research/local-llm/bench/llama-swap/testdata/amd-smi-metric-mem.rocm.txt` |
| `gpu-mode llm`, nothing loaded, 2026-07-31 | 794 MB (15,510 MB free) | `research/local-llm/bench/llama-swap/results.md` |
| "ComfyUI/desktop baseline" | 1,060 MB | `research/local-llm/docs/llm-tuning.md` |
| "desktop and compositor … at idle" | ~1.3 GB | `ansible/files/htpc-01/gpu-mode.sh:43-45` |
| Plasma up after the update | ~3.5 GB, one Wayland process | owner, 2026-12-04 |

### What that buys

- **llama-swap's margin.** The deployment keeps 1.5 GB free.
  - `gemma-4-26b-a4b` at `-c 65536` measured 1,468 MB free, which is under the margin. Source: the
    `llama_swap_models` comments in `ansible/playbook-htpc-01.yaml` at `c8cf98f`, since removed.
  - Qwen3-14B's KV cache costs ~88 MB per 1k of context, and Qwen3-14B caps near 48k.
  - Headless adds the session's ~1.0–1.4 GB to every free figure. For Qwen3-14B that is about
    11–16k more context **[I]**, by arithmetic.
- **The Plasma case.** `gemma-4-12b-it` at `-c 65536` measured 3,489 MB free, over a ~0.8 GB
  baseline.
  - Swap that baseline for Plasma's ~3.5 GB process and about 0.8 GB is left **[I]**. That is under
    the margin.
  - The margin exists because near-zero free VRAM made amdgpu thrash between VRAM and GTT. The
    same prompt took over 900 s instead of 45 s (`gpu-mode.sh:7-10`).
- **gpu-mode's settle check.** `SETTLE_CEILING_MB=2500` (`gpu-mode.sh:43-46`) assumes the idle
  card sits near 1.3 GB.
  - With Plasma up, the card never drops under 2,500 MB.
  - So every mode switch waits out the 60 s timeout, then prints "Something outside gpu-mode holds
    VRAM" (`gpu-mode.sh:183-198`).

## What else changes while headless

1. **Steam's idle suspend stops.**
   - In Gaming Mode, the Steam client tracks inactivity and suspends the host (SteamOS#2619).
     homelab-nix#838 traced it to Steam's Settings → Power → Sleep → When Plugged In. I have not
     seen that UI.
   - Before this change, logind never suspended this host.
     - Bazzite's `deck.conf` sets only `HandlePowerKey=ignore` and `KillUserProcesses=true`.
     - `IdleAction=` appears nowhere in Bazzite, and logind.conf(5) gives its default as `ignore`.
     - At 15:22 the host reported `IdleAction` `"ignore"` and the default 30 min `IdleActionUSec`.
   - Without a replacement, nothing would ask a headless host to suspend. Decision 2 adds one.
   - `llm` with no model loaded counts as idle, so it sleeps after the idle timer: Steam's before
     this change, logind's now. `sleep-inhibitor.d/llama-swap.sh` reports busy only while a model
     is loaded.
2. **Power button.** `deck.conf` sets `HandlePowerKey=ignore`. The button belongs to
   `steamos-powerbuttond`, which runs inside the gamescope session. Headless, a short press does
   nothing.
3. **TV.** With SDDM stopped, the screen falls back to a text console **[I]**.
   `cec-onboot.service` is `WantedBy=multi-user.target`, so a cold boot still turns the TV on, to
   that console. A WoL resume does not (`ansible/files/htpc-01/cec/cec-onboot-wrapper.sh`).
4. **Getting to Steam.** Today the controller works whenever the session is up. Headless, the TV
   shows a console until `gpu-mode game` runs. In a workload mode that was already the right first
   step.
5. **Steam's background work waits for `game`.** That covers game downloads and updates, Remote
   Play from htpc-01, and Gaming Mode's OS updater. bazzite-deck disables `uupd.timer`
   (`04-finalize.sh`). So while headless, the image updates only when someone runs `ujust update`
   **[I]**.

## Decision 1: tie the session to gpu-mode's modes, or a separate switch?

**Decided 2026-12-04: tie it to the modes.**

**Question.** Should the session follow the mode (up in `game`; headless in `comfy`, `llm`, `tdarr`
and `sweep`), or be its own on/off switch?

**Tie it to the modes.**
- For: it is the ask. "When not gaming" is exactly gpu-mode's split.
  - `game` already means "leaving the card to Steam/gamescope" (`gpu-mode.sh:300`).
  - Every other mode hands the card to one workload.
  - One command does both.
- For: it inherits gpu-mode's "the selected mode survives reboots" (`gpu-mode.sh:324-325`), by
  setting the default target alongside the drop-ins.
- Against: the TV can't be used while a workload runs, for media or for non-game apps through
  Gaming Mode.

**A separate switch** (for example a `gpu-mode session on|off` subcommand).
- For: the TV stays usable during a workload.
- Against: it is a second piece of state to remember. Forgetting it is exactly how a session ends
  up holding VRAM under a workload, as with the 3.5 GB surprise.

**Recommendation: tie it to the modes.** It is the literal ask, and nothing has to be remembered.

**What would change it:** using the TV for anything but games while a workload runs.

## Decision 2: what suspends the host while headless?

**Decided 2026-12-04: (b), with `IdleActionSec=1h`, the owner's Steam When Plugged In timer.**

**Question.** Headless leaves nothing to idle-suspend htpc-01. Keep today's "sleep when idle, held
off by the sleep-inhibitor", or let a headless host stay on?

**(a) Nothing; a headless host stays on.**
- For: no new config.
- For: a workload mode stays reachable. Today, `llm` with no model loaded sleeps after Steam's
  timer, and local-deep-research has no model until the host is woken.
- Against: power. In every non-game mode the host stays on indefinitely.

**(b) logind `IdleAction=suspend`, with `IdleActionSec=` equal to Steam's timer,** as an
Ansible-managed `logind.conf.d` drop-in.
- For: today's behaviour carries over. The sleep-inhibitor, the CEC skip-WoL wrapper and the WoL
  wakes were all built around it.
- For: the sleep-inhibitor still holds it off.
  - logind's idle dispatch runs the action with `ignore_inhibited=false`.
  - The action is refused while a `block` lock for it is held.
  - The sleep-inhibitor holds exactly such a lock: `systemd-inhibit --what=sleep --mode=block`
    (`ansible/roles/sleep_inhibitor/files/sleep-inhibitor.sh`).
- For: with nobody logged in, logind counts the system as idle. `manager_get_idle_hint` starts from
  "idle", and only a session or an idle inhibitor can veto that.
- For: it stays out of Gaming Mode.
  - The gamescope session never sets an idle hint, so logind never counts the system idle while
    that session exists.
  - Read on the host at 15:22, 22 minutes after boot: session 1 (`Desktop=gamescope`) had
    `IdleHint=no` and `IdleSinceHint=0`. The session `gpu-mode game` started at 15:57 read the
    same.
  - homelab-nix#838 saw the same on another gamescope host, for a whole session.
  - Over a long idle period it is still unconfirmed here; see Open question 3.
- Against: it applies only from the next boot.
  - In systemd 262 (`src/login/logind.c`), `manager_startup` calls
    `manager_dispatch_idle_action`, which returns without arming a timer while `IdleAction` is
    `ignore`.
  - The SIGHUP reload handler, `manager_dispatch_reload_signal`, re-reads the config but never
    arms one.
  - So a reload is not enough. It needs a restart of logind, or a reboot.
- Against: open ssh sessions affect it **[I]**.
  - An ssh session with a tty counts as idle after `IdleActionSec` without input.
  - One without a tty, such as an Ansible run, holds it off while it is open.

**Recommendation: (b).** The host behaves as it does today; headless only takes the VRAM.

**What would change it:** wanting the workload modes reachable without a wake, such as
local-deep-research at any hour.

## Why Plasma was up after the update

**Found 2026-12-04, in the journal: a gamescope crash loop on VRAM exhaustion, ending in
gamescope-session-plus's fallback to desktop. The update did not cause it.**

In the first boot on `45.20261203` (08:25–15:00):
- **13:29:17:** the kernel could not pin gamescope's scanout buffer in VRAM. It logged
  `amdgpu 0000:03:00.0 … pin failed` and `Failed to pin framebuffer: -ENOMEM`.
  - gamescope logged `drm: flip error: Cannot allocate memory`, then `fatal flip error, aborting`,
    and dumped core.
- **Through 13:30:47:** SDDM's `Relogin=true` started four more sessions. Each died the same way,
  within seconds.
- **13:30:48:** on the fifth session shorter than 60 s, gamescope-session-plus logged "detected
  broken ogui-steam or gamescope failure, will try to reset the session".
- **13:31:01:** it ran `steamosctl switch-to-desktop-mode`, and SDDM started `startplasma-wayland`.
- **15:00:** the owner's reboot came back in Gaming Mode.

What filled the card:
- ComfyUI had work queued. The sleep-inhibitor logged `inhibitor acquired (active: comfyui.sh)` at
  13:17:05.
- The other crashes that day also fell inside ComfyUI's busy periods:
  - 08:34:54: the same pin failure, during 08:30:59–10:10:27.
  - 15:23:03–15:23:20, in the next boot: three aborts during 15:22:23–15:28:24. That is short of
    five, so there was no switch.
- **The previous image did it too.** On 2026-12-02, 21:15–21:16, on `45.20261123.1`, six aborts with
  the same flip error ended in `switch-to-desktop-mode` at 21:16:04.
  - No gpu-mode container had started that boot, and the sleep-inhibitor was idle, so what held the
    VRAM is unknown. A game inside the session is likely **[I]**.
  - bazzite#6487 reports this class on an RX 9070 XT: "GNOME Shell SIGABRT on amdgpu CS -ENOMEM when
    VRAM is full (game holds 99% VRAM, kernel not evicting to GTT)".
- Between the two images, of gamescope, Mesa, libdrm and the kernel, only the kernel changed
  (7.3.5-ogc2.1 → 7.3.6-ogc3.1).

What changes now:
- Under the decisions, `comfy` runs no session, so a ComfyUI job can no longer crash gamescope.
- In `game` the session is up by design. A game that fills the card could still start the loop
  **[I]**.

## Ruled out

- **`ujust set-default-desktop` / `set-default-game-mode`.** They only choose between two
  sessions.
- **Killing Steam, gamescope or kwin.** `Relogin=true` logs straight back in.
- **Turning autologin off.** SDDM's greeter, a graphical session of its own, still runs. Forum
  answers point at a hidden `_toggle-autologin` recipe, which Bazzite `main` no longer has.
- **`systemctl isolate multi-user.target`.** It stops every unit the target does not pull in
  (systemctl(1): "stop all others"), when stopping one unit does the job.
- **`rpm-ostree kargs --append=systemd.unit=multi-user.target`.** It does what `set-default` does,
  at the cost of a new deployment and a reboot per change.
- **Shrinking the session** (a lower gamescope resolution, Steam without GPU acceleration, or no
  MangoHud overlay). It reduces the VRAM held instead of removing it, and it is not the ask.
- **Running the session on the Cezanne iGPU outside `game`.** The owner asked, then dropped it,
  on 2026-12-04.
  - gamescope can only output through the GPU it composites on. `init_drm()` in
    `src/Backends/DRMBackend.cpp` opens the DRM device that belongs to the Vulkan device
    gamescope picked. gamescope-session's `VULKAN_ADAPTER` (`--prefer-vk-device`) is what picks
    that device.
  - The TV is on the 9070 XT's `card1-DP-1`. The iGPU's ports (`card0-HDMI-A-2`, `DP-4`, `DP-5`)
    are empty, so this needs a second cable, plus a TV input change on every mode switch.
  - amdgpu has no HDMI 2.1 on Linux, so the iGPU's HDMI port tops out at about 4K60 **[I]**.
  - Alternatively, keep gamescope on the iGPU all the time and render games on the 9070 XT. That
    hits open gamescope bugs: freezes in some games (#2087), lockups (#1469), and stutter despite a
    high FPS counter (#1220).
  - KWin (Plasma, not Gaming Mode) can render on one GPU and output through another's port, via
    `KWIN_DRM_DEVICES` with the iGPU listed first **[I]**. Not pursued.

## Open questions

1. **Does stopping `display-manager.service` take `gamescope-session-plus@ogui-steam.service` down
   while uid 1000 has an ssh session open?**
   - **Settled 2026-12-04 15:54: yes.** An ssh session of uid 1000 was open.
   - Afterwards, `systemctl --user is-active 'gamescope-session-plus@*.service'` matched no loaded
     unit, and no `gamescope-wl` or `steamwebhelper` was left.
   - `gpu-mode`'s explicit stop of that unit did not fire.
2. **How much VRAM does the card hold with no session?** **Settled 2026-12-04 15:54: 57 MiB.**
   That is the VRAM in use minus the only remaining client.
3. **Is `IdleAction` inert in Gaming Mode here, over a long idle period?**
   - At 15:22 and 15:57 the gamescope session read `IdleHint=no`, `IdleSinceHint=0`.
   - Confirmed when the journal never logs "System idle. Will suspend now." during Gaming Mode.
4. **Why Plasma came up after the update.** **Settled 2026-12-04.** It was a gamescope crash loop on
   VRAM exhaustion, ending in gamescope-session-plus's fallback to desktop. See "Why Plasma was up
   after the update".

## Sources

Bazzite, `ublue-os/bazzite` `main`, read 2026-12-04 (latest release `45.20261203`, which is what
the host runs):
- `build_files/bazzite-deck/{01-configure-desktop,02-install-packages,04-finalize}.sh`
- `system_files/deck/shared/usr/lib/sddm/sddm.conf.d/holo.conf`
- `system_files/deck/shared/usr/lib/systemd/system/bazzite-autologin.service`
- `system_files/deck/shared/usr/libexec/{bazzite-autologin,os-session-select}`
- `system_files/deck/shared/etc/systemd/logind.conf.d/deck.conf`
- `system_files/deck/shared/usr/share/ublue-os/just/95-bazzite-deck-session.just`
- `system_files/desktop/shared/usr/lib/systemd/system/cec-onboot.service`
- issues [#6401](https://github.com/ublue-os/bazzite/issues/6401),
  [#6408](https://github.com/ublue-os/bazzite/issues/6408) and
  [#6487](https://github.com/ublue-os/bazzite/issues/6487) (title only)

[ChimeraOS/gamescope-session](https://github.com/ChimeraOS/gamescope-session) `main`:
- `usr/bin/gamescope-session-plus`
- `usr/lib/systemd/user/gamescope-session-plus@.service`
- Bazzite installs the package from Terra. That it matches upstream is **[I]**. The unit name and
  the cgroup placement were confirmed on the host.

gamescope, `ValveSoftware/gamescope` `master`:
- `src/Backends/DRMBackend.cpp` (`init_drm`)
- `src/rendervulkan.cpp` (`selectPhysDev`)
- issues [#1220](https://github.com/ValveSoftware/gamescope/issues/1220),
  [#1469](https://github.com/ValveSoftware/gamescope/issues/1469) and
  [#2087](https://github.com/ValveSoftware/gamescope/issues/2087)

systemd:
- [logind.conf(5)](https://www.freedesktop.org/software/systemd/man/latest/logind.conf.html),
  `IdleAction=`: "Defaults to "ignore"." and "The system will execute the action after all sessions
  report that they are idle, no idle inhibitor lock is active, and subsequently, the time
  configured with IdleActionSec= (see below) has expired."
- [systemctl(1)](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html):
  - `isolate` and `set-default`
  - `--user --machine=<user>@.host`
  - `is-active` and `stop` taking glob patterns, matched against loaded units
- `main`'s `src/login/logind.c` (`manager_dispatch_idle_action`), `logind-action.c`
  (`handle_action_execute`) and `logind-core.c` (`manager_get_idle_hint`).
- `v262`'s `src/login/logind.c` (`manager_startup`, `manager_dispatch_reload_signal`). v262 is
  the host's version (`262.2-1.fc45`).

Steam's idle suspend:
- [ValveSoftware/SteamOS#2619](https://github.com/ValveSoftware/SteamOS/issues/2619)
- [bcrescimanno/homelab-nix#838](https://github.com/bcrescimanno/homelab-nix/pull/838)

htpc-01, read-only, 2026-12-04:
- 15:05–15:06 CST:
  - `loginctl` sessions, `systemctl get-default`, and `display-manager.service`
  - `gpu-mode status`
  - `drm-resident-vram` and `drm-shared-vram` per client in `/proc/*/fdinfo`
  - `/proc/<pid>/cgroup` of the session's processes
- Later that afternoon:
  - `/sys/class/drm` cards and connector status, and `/sys/class/cec`
  - at 15:22: `systemctl --version`, the session's `IdleHint`, logind's `IdleAction` and
    `IdleActionUSec`, and `systemd-logind.service`'s `CanReload`

htpc-01's journal, read-only, 2026-12-04 19:43–19:46 CST, boots −3 to 0:
- SDDM session starts, and gamescope-session-plus's control and error lines
- kernel amdgpu messages, coredump headers, and the sleep-inhibitor's acquire and release lines
- logind's idle-suspend lines
- `rpm-ostree db diff` between the two deployed images

htpc-01, after the change, 2026-12-04 15:54–15:57 CST:
- the output of `gpu-mode comfy` and `gpu-mode game`
- per-client VRAM from `/proc/*/fdinfo` with the session stopped
- `loginctl`, and logind's `IdleAction` and `IdleActionUSec` after the 15:55 boot

This repo, at `d840365`:
- `ansible/files/htpc-01/gpu-mode.sh`
- `ansible/files/htpc-01/sleep-inhibitor.d/`
- `ansible/roles/sleep_inhibitor/files/sleep-inhibitor.sh`
- `ansible/files/htpc-01/cec/cec-onboot-wrapper.sh`
- `ansible/playbook-htpc-01.yaml`
- `research/local-llm/bench/llama-swap/results.md` and its `testdata/`
- `research/local-llm/docs/llm-tuning.md`
