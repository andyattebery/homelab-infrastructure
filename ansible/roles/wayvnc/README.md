# wayvnc

Shows the screen of a Wayland compositor that nobody sits at, to someone who can log in to its account over ssh.

## Status: Production

## Inputs

### Required

- **`wayvnc_user`**: the account the compositor runs as. The unit goes into this account's user manager, which has to run with nobody logged in
  (`loginctl enable-linger`). Another account can't open the compositor's socket. One account per machine: the firewall rule's file and unit have fixed names.
- **`wayvnc_compositor_unit`**: the compositor's user unit. A wrong name isn't an error: wayvnc then starts before the compositor and tries again
  every 5 seconds.

### Optional

- **`wayvnc_environment_file`** (`%t/wayland-session.env`): the file in which the compositor's unit leaves `WAYLAND_DISPLAY`. The default is where the role
  `sway_headless_wayland_session` writes it. Without it wayvnc doesn't start.
- **`wayvnc_port`** (`5900`): the port on 127.0.0.1. When something else has it, wayvnc stops and tries again every 5 seconds.
- **`wayvnc_unit_name`** (`wayvnc.service`).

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

A viewer that makes the ssh tunnel itself, such as Screens on an iPhone, logs in to the host as the account and then opens `127.0.0.1`, port 5900, without a VNC
password. With ssh by hand, the viewer opens `localhost:5901`:

    ssh -N -L 5901:127.0.0.1:5900 <account>@<host>

**Apple's Screen Sharing isn't one that works.** It announces a protocol version of its own (`RFB 003.889`), and wayvnc 0.9.1 answers "Unsupported version". Screens 4
works.

## Who can open it

Only the account itself, and whoever can become it, such as root. wayvnc asks for no password, and everything on a machine can reach 127.0.0.1, so a firewall rule refuses
every other account (`/etc/wayvnc/port.nft`, loaded by `wayvnc-port.service`). sshd opens a tunnel as the account that logged in, so the ssh key is the lock. Whoever has a
shell as that account sees the screen and can use it.

wayvnc doesn't start before that unit has loaded the rule. `nft flush ruleset`, which a start of `nftables.service` does too, takes the rule away and leaves the port open:
restart `wayvnc-port.service` after it.

A password in its place needs a viewer that knows one of wayvnc 0.9.1's logins: RSA-AES, TLS or Apple's. For a Linux machine, Screens 4 only has the plain VNC password, which
came with wayvnc 0.10.
