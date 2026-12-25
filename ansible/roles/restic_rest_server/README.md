# restic_rest_server

restic's REST server, from Debian's package `restic-rest-server`. restic clients back up to it over HTTP, each user
into a repository of its own, and with append-only on, a client can add backups but never delete or change one. Its
data can have a ZFS dataset of its own. Design: `research/mac-backup/design.md`.

## Status: Production

Deployed for the Mac's backups.

## Inputs

Required: none. With no users, the server refuses every request.

Optional:
- `restic_rest_server_users`, default `[]`. Who can log in, as a list of `{name, password}`. Each becomes a bcrypt
  line in `/etc/restic-rest-server/users.htpasswd`. rest-server ignores a name with anything but letters, digits,
  `@`, `.`, `_` and `-`, with a line in its log. A user taken off the list stays in the file: the role only adds and
  updates.
- `restic_rest_server_data_dir`, default `/srv/restic`. Where the repositories are, one folder per user. With a
  dataset, it has to be where the dataset is mounted, or the role stops.
- `restic_rest_server_zfs_dataset`, default `""`, a plain folder. The dataset for the data, as `pool/name`, created
  if it's missing. A pool's own name would put the properties below on the whole pool.
- `restic_rest_server_zfs_properties`, default `{}`. Properties for the dataset, such as `refquota`. The role sets
  them on a dataset that exists already, too.
- `restic_rest_server_listen`, default `:8000`, every address on port 8000. One address only: rest-server can't
  listen on two.
- `restic_rest_server_append_only`, default `true`. Off, a client can delete its backups, and so can anyone who has
  its password.
- `restic_rest_server_private_repos`, default `true`. Off, every user can read and change every repository.
- `restic_rest_server_systemd_requires`, default `[]`. systemd units the server starts after and stops with, such as
  the network interface it listens on. Wrong or missing, it may start before its address exists, and then retries.

## Example

From `playbook-backup-01.yaml`:

```yaml
- name: Configure restic_rest_server
  ansible.builtin.import_role:
    name: restic_rest_server
  vars:
    restic_rest_server_zfs_dataset: backups/restic
    restic_rest_server_data_dir: /mnt/backups/restic
    restic_rest_server_zfs_properties:
      atime: "off"
      refquota: 2T
    # Tailscale only: the Mac reaches it by backup-01's tailnet name.
    restic_rest_server_listen: "{{ ansible_facts['tailscale0']['ipv4']['address'] }}:8000"
    restic_rest_server_systemd_requires:
      - tailscaled.service
      - sys-subsystem-net-devices-tailscale0.device
    restic_rest_server_users:
      - name: macbook-pro-01
        password: "{{ restic_rest_server_macbook_pro_01_password }}"
```

## Debian's unit

- It doesn't start until `BACKUP_DIR` is set in `/etc/default/restic-rest-server`, which the role writes. Debian
  neither enables nor starts it at install; the role does both.
- It runs as `restic-rest-server`, which the package creates, so the data folder belongs to that user.
- It restarts the server 5 seconds after any failure. rest-server exits when its listen address isn't there yet, as
  Tailscale's isn't for a moment after tailscaled starts, so it comes up once the address does. The role's override
  only orders it after `restic_rest_server_systemd_requires`.

## Append-only

A client can't prune its own repository, or delete or change a backup, so nothing on it can wipe its history. Old
backups are cleared on the server itself: the role `restic_maintenance` does that, and checks what is left.

rest-server writes each repository as its own user: folders 0700, files 0600. Run restic on the server as
`restic-rest-server`. A file that root writes there can't be read or deleted by the server afterwards.

## Clients

With private repos, a client's repository URL ends in its user name:
`rest:http://<user>:<password>@<host>:8000/<user>/`. restic 0.17 and later also take the name and password from
`RESTIC_REST_USERNAME` and `RESTIC_REST_PASSWORD`, which keeps the password out of the URL.

## The password file

rest-server 0.13.0 accepts only bcrypt or SHA lines. The role writes bcrypt with `community.general.htpasswd`, which
needs `python3-passlib` and `python3-bcrypt` on the host. The module's docs say passlib 1.7.x needs bcrypt older than
4.2. Debian 13 has passlib 1.7.4 and bcrypt 4.2.0, and they work together (tested in a Debian 13 container): Debian's
passlib carries a fix for reading bcrypt's version.
