# wayvnc

Shows the screen of a Wayland compositor that nobody sits at, to someone who can log in to its account over ssh.

## Status: Production

## Inputs

### Required

- **`wayvnc_user`**: the account the compositor runs as. The unit goes into this account's user manager, which has to run with nobody logged in
  (`loginctl enable-linger`). Another account can't open the compositor's socket.
- **`wayvnc_compositor_unit`**: the compositor's user unit. A wrong name isn't an error: wayvnc then starts before the compositor and tries again
  every 5 seconds.

### Optional

- **`wayvnc_environment_file`** (`%t/wayland-session.env`): the file in which the compositor's unit leaves `WAYLAND_DISPLAY`. The default is where the role
  `sway_headless_wayland_session` writes it. Without it wayvnc doesn't start.
- **`wayvnc_unit_name`** (`wayvnc.service`), **`wayvnc_socket_name`** (`wayvnc.sock`).

## Example

```yaml
- name: Show that screen over ssh
  ansible.builtin.import_role:
    name: wayvnc
  vars:
    wayvnc_user: "{{ claude_01_desktop_user }}"
    wayvnc_compositor_unit: sway-headless-wayland.service
```

## Looking at it

The socket is `/run/user/<uid>/wayvnc.sock`. ssh forwards it, and a VNC client opens `localhost:5901`:

    ssh -N -L 5901:/run/user/$(ssh <account>@<host> id -u)/wayvnc.sock <account>@<host>

**Apple's Screen Sharing isn't one that works.** It announces a protocol version of its own (`RFB 003.889`), and wayvnc 0.9.1 answers "Unsupported version". Screens 4
works.

## No port and no password

wayvnc 0.9.1 can't ask for a password alone: that takes a TLS certificate too, and keeps the password in plain text. A socket in the account's runtime
directory needs neither. Only the account and root get to it, so the ssh key is the lock. Whoever has a shell as that account sees the screen and can use it.
