# claude_desktop

Installs Anthropic's Claude desktop app from its apt repository and keeps it running as one account's service, on a screen nobody has to sit at. While it runs and
is signed in, chats on the phone can use its built-in browser. Linux support is a beta.

## Status: Production

## Inputs

### Required

- **`claude_desktop_user`**: the account the app runs as. It has to exist, with lingering on (`loginctl enable-linger`), and in the TPM's group **before** lingering
  first starts its user manager. The app's browser opens whatever page a chat asks for, with this account's rights, so give it one that holds nothing else.
- **`claude_desktop_compositor_unit`**: the user unit of the Wayland compositor the app draws on. With a wrong name the app doesn't start: "Unit … not found".

### Optional

- **`claude_desktop_environment_file`** (`%t/wayland-session.env`): where the compositor's unit leaves `WAYLAND_DISPLAY`. The default is what the role
  `sway_headless_wayland_session` writes.
- **`claude_desktop_require_tpm`** (`true`): stops the role when the account can't open the TPM. With `false` the app installs, and signs itself out every day or two.
- **`claude_desktop_tpm_device`** (`/dev/tpmrm0`).
- **`claude_desktop_memory_max`** (`3G`): for everything the account's user manager runs, which is the app, all it starts, and the screen. Over it, the kernel ends the
  app and systemd starts it again. Too low, and that happens in the middle of ordinary browsing.
- **`claude_desktop_version`** (empty): installs that version. It isn't a pin: the next `apt upgrade` goes past it. Only the test sets it.
- **`claude_desktop_packages`**, **`claude_desktop_apt_*`**, **`claude_desktop_arch_map`**: see `defaults/main.yaml`.

## Example

```yaml
- name: Run the app
  ansible.builtin.import_role:
    name: claude_desktop
  vars:
    claude_desktop_user: "{{ claude_01_desktop_user }}"
    claude_desktop_compositor_unit: sway-headless-wayland.service
```

It needs a compositor (`sway_headless_wayland_session`), a browser for the sign-in (`firefox`) and, to see the window, a viewer (`wayvnc`).

## Signing in

A person does that once, in the app's window: "Get started", then Google or an email address. What needs a browser opens in the machine's own, which hands back
through a `claude://` link, so the browser has to be on this machine. Firefox asks for its own terms first. No window there? `systemctl --user restart
claude-desktop`, as the account.

The app then opens on its Code tab. **Switch to the chats and open the settings once.** The phone lists the computer only when it is registered with claude.ai, and that came
with this switch, not with the sign-in (seen once). `main.log` then says `device registered`.

## The TPM

claude.ai trusts a computer by a key in its TPM. Without one the app is "keyless": it is signed out every 18 to 48 hours, and some chats refuse to use the computer
("needs a security chip"). Three things have to be right, in this order:
1. The machine has a TPM. For a VM a software one will do: claude.ai accepts it.
2. The account is in the group that may open it (`tss`, from the package `tpm-udev`), since before its user manager started. Joined later, it counts after a reboot.
   The role asks the user manager, not the group file.
3. The sign-in comes last. The app makes the key at a fresh sign-in, and only then.

`~/.config/Claude/logs/main.log` says `device_id keyed` when all is well, `none` while the computer isn't registered yet, and `keyless` when the app can't use the TPM.

## The keyring

The app saves a sign-in only in an unlocked keyring, and nobody is there to unlock one. `claude-desktop-keyring.service` opens it with a password from a file,
which the role makes once. The password protects nothing, since it lies beside the keyring. gnome-keyring makes no keyring without one.
- The app's unit starts only once the keyring is open. Otherwise the app would run, and forget the sign-in at its next start.
- On sway the app doesn't find the keyring by itself: hence `--password-store=gnome-libsecret`.
- gnome-keyring's own units are switched off for the other accounts on the machine, which would each get one.

## What the app starts

`claude-desktop.service` holds only part of the app. When it starts, the app moves its main process into a scope of its own, `app-com.anthropic.Claude-<pid>.scope`.
Everything the main process starts from then on is in there, too: Claude Code, MCP servers, Firefox. Three things follow:
- **The memory limit** is on `app.slice`, which holds the unit and the scope. On the unit it would miss the scope, which has none. The account gets no swap, which the
  app would otherwise fill first.
- **A restart** would leave the old scope behind: 12 processes with 840 MB, in a test with Firefox open. The unit's `ExecStopPost` ends the account's `app-*.scope`.
- **What the app uses** is on the slice: `systemctl --user show app.slice -p MemoryCurrent -p CPUUsageNSec`.

## Updates

The app doesn't update itself on Linux. apt replaces its files while it runs, and `claude-desktop-upgraded.path` then restarts it, whoever ran apt. What the app was
doing is lost. Whether it updates by itself is up to unattended-upgrades, which needs the repository's origin (`origin=Anthropic,codename=stable`).

The package would add its apt source by itself. It doesn't when there is one already, so the role adds its own first.

## What isn't watched

The unit is `active` when the app is signed out, too. Only its window and its log show that.

## Tests

`ansible/tests/claude-desktop/run.sh`: the roles on an Ubuntu 26.04 container with systemd. It can't sign in, and a stand-in takes the TPM's place.
