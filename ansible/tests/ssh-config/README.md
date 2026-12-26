# ssh-config

Checks `files/ssh/homelab_config.j2`, the ssh config of the Mac and claude-01, and the role `ssh_config`, which writes it.

```sh
cd ansible
tests/ssh-config/run.sh
```

`run.sh` runs `test.yml` in a throwaway Ubuntu 26.04 container, in about 15 seconds. The first run builds the container's image. The role
writes the ssh config that a machine is using, so for a test it runs only in this container.

| Checked | How |
| --- | --- |
| Each name gets the right address, port, username, agent forwarding and `StrictHostKeyChecking` | the role writes the real template with made-up values, and `ssh -G` says what ssh would do with 43 names. It connects nowhere |
| The role refuses a file that ssh can't read, an empty file, a link, and a playbook that gives no path | each case has to stop it for its own reason |
| None of that touches the installed file, and neither does the same text again | its checksum and its time stay the same |
| The file gets the owner that the playbook names | the test names a user that isn't the container's own |

**A new host with an address or port of its own** gets an entry in the template, its value in `inventory.ini` and two lines in `expected` in
`test.yml`, for its short and its full name. A username needs none: the template gives every host in `host_usernames` its own.

**It has been seen to fail** (2026-12-24), each time only where it should: full names without `!*.*`, an IPv6 address without `!*:*`, no
`User` line for the hosts without an entry, the template's last block first, `Host` in place of `Match host`, and in the role no
`validate`, a path in `defaults/`, no check for a link, no check for an empty file, no owner.
