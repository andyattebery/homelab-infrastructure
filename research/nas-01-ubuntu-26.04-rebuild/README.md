# nas-01 rebuild on Ubuntu 26.04 (2026-10-22)

nas-01 is VM 200 on nas-host-01. It runs Ubuntu 22.04.5 (`hardware/host-inventory.md:119`). The rebuild:

- reinstalls the root disk from the Ubuntu 26.04 cloud image;
- keeps every data disk;
- provisions the host with `ansible/playbook-nas-01.yaml`, evaluated as if every commented-out role and task
  were uncommented;
- replaces snapper, snapraid-btrfs and snapraid-btrfs-runner with SnapRAID 15.0 and SnapRAID Daemon 2.0,
  both released 2026-10-16.

This folder records the research, your decisions and the live state the plan relies on. The live reads were
read-only and made with your OK. Nothing else touched a host.

## Bottom line

- **The playbook can't rebuild nas-01 as written, and 26.04 isn't the main reason.**
  - Every role runs before `tasks:`, and the storage setup lives in `tasks:`.
  - Nothing imports the pools and nothing mounts the fstab block. `/mnt/docker`, which holds most app state,
    isn't in the block at all.
  - The first run stops at `zed_notifications`. Past that, every Docker role would start on empty state on
    the root disk, and the play would still report success.
  - **Fix:** a storage play goes first. It imports, mounts, and refuses to continue unless all 22 mount points
    are mounted.
- **26.04 changes five things the run depends on.** Each has a fix in the plan.
  - **sudo-rs:** it breaks Ansible's password `become` (LP #2122414). The cloud image avoids this: its
    cloud-init user has NOPASSWD sudo before Ansible connects.
  - **Disk names:** the `scsi-SATA_*` names for the HBA disks are gone (sg3-utils-udev 1.48), while the
    `wwn-0x…` names remain. fstab has no `nofail`, so a stale name blocks the boot.
  - **ZFS module:** the image's `linux-image-virtual` doesn't pull in the ZFS module package. Install
    `linux-image-generic`, as media-01 does.
  - **Guest agent:** the image has no `qemu-guest-agent`, and VM 200 runs with `agent: 1`.
  - **ARC:** ZFS 2.4's default ARC maximum is RAM − 1 GiB, not half of RAM. Cap it at half of RAM, computed on
    each run.
- **SnapRAID 15.0 and Daemon 2.0 replace snapper, snapraid-btrfs and the runner.** 15.0 snapshots btrfs
  itself. The daemon schedules sync and scrub, enforces the delete threshold, and pings Healthchecks.
- **15.0 refuses nas-01's content files, which are format `SNAPCNT2`.**
  - SnapRAID 14.10, run by the existing nightly runner on the old host, rewrites them as `SNAPCNT3`
    (decision 2b).
  - That sync is also snapraid-btrfs's documented exit.
  - No 13.x step is needed.
- **The daemon's API can run `fix` with any arguments.** Since you chose to expose it through Traefik, it
  needs the daemon's own Basic auth (decision 4).
- **DSM 1.3.0 (2026-10-21) turned a blank `HOSTNAME` into a DNS problem.**
  - DSM drops a silent host's services after 1 h, and NIM deletes their DNS rewrites about 3.5 h after that.
  - nas-01's names come back by themselves only if Traefik starts with `HOSTNAME` set, and the first run
    doesn't set it (decision 10).

## Decisions

Each decision gives:
- the question;
- each option, with its case for and against;
- the recommendation;
- what would change it.

"Decided" records your answer, and the plan follows it.

### 1. How 26.04 gets onto the root disk. Decided: the cloud image on a new disk

**(a) Cloud image on a new disk.** `resolute-server-cloudimg-amd64.img` is imported as a new disk, and the old
`scsi0` is detached and kept as an unused disk.
- For:
  - cloud-init's default user has NOPASSWD sudo (cloud-init 26.1 `config/cloud.cfg.tmpl:288`).
  - Today's root is already a cloud image (`LABEL=cloudimg-rootfs`).
  - PVE's `ciupgrade` (default 1) refreshes the package lists and dist-upgrades on first boot
    (`cc_package_update_upgrade_install.py:76-85`).
  - Rollback is reattaching the old disk.
- Against:
  - It needs `linux-image-generic`, `make` and `qemu-guest-agent` added.
  - The PVE steps are manual.

**(b) ISO over `scsi0`, after `qm snapshot`.**
- Against:
  - The first run needs `-K -e ansible_become_exe=sudo.ws`.
  - `qm rollback` would roll back `scsi1` and `scsi2` (one content copy, and `/mnt/docker`) but not the
    passthrough disks, so a rollback lands in a mixed state.

**(c) ISO onto a new disk.**
- The fallback if the image misbehaves. It still needs `sudo.ws` for the first run.

**Settled since you decided:**
- **The new disk is 192 GiB, thin-provisioned.**
  - Fresh Docker 29 installs use the containerd image store, which "stores images in both compressed and
    uncompressed formats" (docs.docker.com/engine/storage/containerd).
  - Today's root uses 70 GiB of 124, and `pve-optane-01` has 345 GiB free.
- **VM 200's existing cloud-init drive (`ide0`) is reused as it is:** `ciuser` (the login user), `sshkeys`,
  `ipconfig0 ip=dhcp`.
- **Its `cipassword` stays.**
  - PVE's user-data writes no `ssh_pwauth` (`qemu-server` `Cloudinit.pm:171-204`).
  - cloud-init then leaves sshd's PasswordAuthentication unchanged (`cc_set_passwords.py:82-85, 255`).
  - The image itself sets `PasswordAuthentication no` (livecd-rootfs `052-ssh_authentication.chroot:6-7`).
  - So the password allows console login only.

### 2. Where the content-format upgrade runs. Decided: the old host

15.0 reads only content formats `SNAPCNT3` and `SNAPCNT4`, so one sync with 14.x must run first.

**(a) On the old host, just before shutdown.**
- For:
  - It is snapraid-btrfs's documented exit path.
  - snapper is still installed there for `delete-config`.
  - 12.2 reads `SNAPCNT3`, so the old root stays bootable.
  - The new host never needs snapper or a 14.x binary.
- Against: the sync adds to the outage. It is incremental since the last nightly sync.

**(b) On the new host.**
- Against: twelve `.snapshots` subvolumes would have to be deleted by path, and a 14.x binary is needed on
  26.04 for a single run.

**Decided: (a), on the old host.** No 13.x step is needed: 13.0 still writes `SNAPCNT2`
([snapraid-15.md](snapraid-15.md)).

**2b. How it runs. Decided: SnapRAID 14.10 through the main playbook, on the running host, first** (you,
2026-11-15).

**The change, in two parts:**
- **Part A, on the running 22.04 host, before the rebuild.**
  - `playbook-nas-01.yaml` installs SnapRAID 14.10 with a plain `github_release_install`, pinned to `v14.10`,
    instead of the new `snapraid` role. With it comes the rest of the converged playbook: the storage play, the
    `wwn-` names, `HOSTNAME` and the restored stacks.
  - snapper, snapraid-btrfs and the runner stay as they are, and the nightly run now uses 14.10.
  - The runner calls `/usr/local/bin/snapraid` (`/etc/snapraid-btrfs-runner.conf`). The `.deb` installs
    `/usr/bin/snapraid`, so the install also links `/usr/local/bin/snapraid` to it. That replaces 12.2's binary,
    through a new `github_release_install_symlink_force` input you suggested; its default stays `false`.
- **Part B, the rebuild.** The `snapraid` role (15.1 and Daemon 2.1) replaces the 14.10 install. Just before
  shutdown, the reinstall playbook's nas-01 play runs:
  - a direct 14.10 sync, snapraid-btrfs's documented exit;
  - `snapper delete-config` for the 12 data configs;
  - the identity save;
  - the pool export.

**Why it works with the current setup** (snapraid-btrfs `6492a45`, the runner `afb83c6`, SnapRAID v12.2 and v14.10;
details in [snapraid-15.md](snapraid-15.md)):
- Neither script checks SnapRAID's version. The runner passes `[snapraid] executable` to snapraid-btrfs as
  `--snapraid-path`.
- 14.10 accepts every line of nas-01's `snapraid.conf`, including `1-parity`, and the same 8 excludes match.
- `diff` exit codes are the same, and snapshot paths give the same "UUID is unsupported" warning, not an error.
- **The content files become `SNAPCNT3` on the first night.** 14.10 always writes `SNAPCNT3`. A night with changes
  writes it through the sync, and a night without changes through the scrub.

**What changes for the runner:** 14.10 reports a moved file as `relocate`, and the runner counts only `add`,
`remove`, `move` and `update` (`runner:319-321`). A night with only moves skips the sync, and moves no longer count
toward the delete threshold of 250. That lasts only until the rebuild.

**Why not the separate pre-rebuild playbook:** its 14.10 run and its content-format work happen during normal
operation instead. What's left of it is the pre-shutdown steps, and those go into the reinstall playbook's nas-01
play.

### 3. Where the snapshots live. Decided: keep the layout and veto `.snapraid`

SnapRAID 15 puts `.snapraid/{scan,pending,stable}` at the root of each data subvolume, which is where snapper's
`.snapshots` sits today.

**(a) Keep the layout.** Rename the per-disk shares' veto (`host_vars/nas-01/vars.yaml:27`) and its fixture.
**(b) Move each disk's data into a subdirectory.** That is a top-level move on twelve disks, and every consumer
path would change.

**Decided: (a).**

**What would change it:** a consumer found walking dot-directories.

### 4. The daemon's UI and API. Decided: through Traefik, with the daemon's Basic auth

**How it is wired:**
- **The router.** nas-01's Traefik gets a file-provider router: `snapraid.<domain>` →
  `http://host.docker.internal:7627`. It uses two existing role inputs,
  `docker_compose_traefik_file_provider_path` and `docker_compose_traefik_enable_host_network`.
- **The listener.**
  - The daemon listens on all IPv4 addresses (`net_port = 7627`). Left unset, it binds loopback only
    (snapraid-daemon v2.0 `daemon/rest.c:3406-3409`).
  - It admits only loopback and Docker's bridges (`net_acl = +127.0.0.1,+172.16.0.0/12`). The last matching
    rule wins, and once any rule is set the default is deny.
  - The Traefik container's address falls in Docker's default 172.17–31 pools [I: the `traefik` network's
    subnet isn't pinned].
- **The UI.** `net_web_root = commander.zip`. The built-in default is empty, which serves no UI
  (`daemon/conf.c:1261`).
- **DNS.**
  - docker-01's DSM Traefik-API source reads nas-01's file-provider routers, and NIM turns them into an AdGuard
    rewrite.
  - Traefik's ACME issues the certificate on the first request, which puts `snapraid.<domain>` in the public
    Certificate Transparency logs.
- **Metrics.** `/metrics` is never authenticated (`rest.c:3147-3155`). No Prometheus job is added (backlog).

**4a. Whether to turn on the daemon's Basic auth.**

Everything below shares one listener (`rest.c:3442-3496`), so anyone who can reach it can run it:
- `POST /snapraid/v1/schedule` runs `sync`, `scrub`, `fix`, `check`, `up`, `down` and more, with any arguments
  and no thresholds (`rest.c:1393-1411, 1494-1508`; `scheduler.c:430-448`).
- `/undelete` runs `fix -m -f`, and `/heal` runs `fix -e`.
- `/maintenance` accepts `ignore_thresholds`.
- `PATCH /snapraid/v2/config` changes settings and rewrites the config file.

A `fix` run while parity is behind the disks puts every file changed since the last sync back to its synced
state.

**(a) The daemon's Basic auth (`net_auth_credential`, argon2id).**
- For:
  - Nobody without the password can do any of the above.
  - It also covers direct connections from any container on a 172.16/12 bridge, which the ACL admits without
    going through Traefik.
- Against:
  - It is a new secret.
  - Only `snapraidd -g USER:PASS` produces the format the daemon accepts (`daemon/daemon.c:21-85`). Other
    tools' argon2id strings are refused, because the daemon wants padded base64 (`rest.c:3278-3326`).
  - The password goes on the command line, so it is generated in a throwaway container (implementation step B3).
  - A local `curl` to 127.0.0.1 must authenticate too. Only `/metrics` and OPTIONS are exempt.

**(b) No auth**, like Traefik's dashboard, Scrutiny and Prometheus on this LAN.
- For: nothing new to store.
- Against: any LAN client can run `fix` or `undelete` against the array.

**Decided: (a)** (you, 2026-11-15). The username and password are `op://Personal/snapraid/username` and
`op://Personal/snapraid/password`.

**How the credential line is made from them.**
- The daemon accepts only the line `snapraidd -g` prints. That is argon2id with a random 16-byte salt, in padded
  base64.
- So the line is generated once from that item, and stored in the same item as a third field,
  `op://Personal/snapraid/net_auth_credential`. The vault template references that field.
- The steps are in implementation step B3.

**Rejected: deriving the line on every playbook run.**
- The controller has no argon2 backend: `passlib` is in the venv, `argon2-cffi` isn't.
- A random salt would also rewrite `/etc/snapraidd.conf` and reload the daemon on every run.
- Staying idempotent would need a new dependency and a deterministic salt computed in a filter plugin, all to
  produce one string that doesn't change.

### 5. Daemon notifications. Decided: Healthchecks only

You confirmed that Healthchecks' alert email includes the ping body, so the daemon's report travels as the body
of the failure ping. The design follows two existing things:
- the house pattern, `healthchecks@.service`, which pings
  `{{ healthchecks_server_url }}/ping/<uuid>/{start,0,255}` (`roles/healthchecks_service/templates/healthchecks@.service.j2:6`);
- the runner's check, `f0c3f38e-6752-40d1-a42c-e23dd82ae967`.

| Setting | Ping | When it fires |
|---|---|---|
| `notify_start`, guarded by `if [ "%h" = maintenance ]` | `/start` | at the start of maintenance only |
| `notify_heartbeat` | `/0` | after a maintenance run that exits 0 at level info or warning (`daemon/notify.c:395-399`) |
| `notify_result`, with `notify_result_level = error` | `/255`, with the report on stdin as the body (`notify.c:199-217`) | any task that ends at error or critical. A sync stopped by the delete threshold ends at error (exit 2; `elem.c:315-324`, `runner.c:414`) |

**Why `notify_start` is guarded.**
- Unguarded, it fires for heal, undelete and refresh as well (`scheduler.c:117-118, 172-173, 340-341,
  417-418`).
- Healthchecks treats a `/start` with no success after it as a failure: "If a job sends a 'start' signal but
  does not send a 'success' signal within its configured grace time, Healthchecks.io will assume the job has
  failed. It will mark the job as 'down' and send out alerts." (healthchecks.io/docs/measuring_script_run_time)
- `%h` is the lowercase task name. Placeholders are replaced as plain text before `/bin/sh -c` runs the command
  (`notify.c:70-110, 178`).

The runner's email path goes, and so do the variables `snapraid_btrfs_runner_{from,to}_email` (backlog: dead
variables).

### 6. sanoid retention. Decided: the live numbers

**What the live host runs:**
- `/etc/sanoid/sanoid.conf` is the role's render of L106-122: a section named `[template]`, and
  `use_template = template`.
- sanoid looks templates up as `template_<name>` (v2.3.0 L988, L1022). It finds none, so tank and sink get its
  `[template_default]`:
  - frequently 0, hourly 48, daily 90, weekly 0, monthly 6, yearly 0;
  - autosnap and autoprune on.
  - Source: `sanoid.defaults.conf` v2.1.0 L47-53 and L64; the values are the same at v2.3.0 L48-54 and L65.
- sanoid also treats `template` as a dataset.
- On the new host the role writes the whole file, because it merges only into an existing one
  (`roles/sanoid/tasks/main.yaml:21-45`).

**(a) The live numbers, set directly on tank and sink, the way backup-01 does it**
(`playbook-backup-01.yaml:103-116`).
- For: the rebuild changes no retention and prunes nothing, and the phantom dataset goes.
- Against: the playbook's 1/30/1 stays unapplied.

**(b) 1/30/1, as the playbook was written.**
- For: it says what the playbook meant.
- Against: the first run prunes about 60 daily and 5 monthly snapshots per pool, which can't be undone. The
  syncoid destinations keep their own copies.

**(c) Leave the template bug.** Retention would keep coming from a bug.

**Decided: (a)** (you, 2026-11-15). Changing retention is its own decision (backlog).

### 7. ZFS ARC cap. Decided: half of RAM, computed on each run

- **RAM is not fixed.** nas-01 has 32 GB now, because an experiment on media-01 needs the memory (you,
  2026-11-15). The staged 80 GiB of 2026-10-22 no longer describes it.
- **ZFS takes only bytes.** `zfs_arc_max` is "Max size of ARC in bytes". It has no percentage form, and 0 means
  "the larger of all_system_memory − 1 GiB and 5/8 × all_system_memory" (zfs(4) at zfs-2.4.1, L831-839).
- **So the playbook computes half of RAM from the host's facts on every run:**
  `zfs_arc_max_gb: "{{ (ansible_facts['memtotal_mb'] / 2048) | int }}"`.
  - Rendered locally with `memtotal_mb: 32093`, that gives the int `15`, and `zfs_conf`'s bytes expression gives
    `16106127360` (ansible-core 2.21.5 keeps the int type).
  - A RAM change is picked up at the next playbook run. `zfs_conf` raises a live cap at once, and a lower cap
    takes effect at the next boot (its `tasks/main.yaml:28-43`).
  - If RAM shrinks and the VM reboots before a run, the old byte value is what loads [I: ZFS ignores a cap above
    physical memory and falls back to its default].
- `zfs_arc_max` is 0 today, which on 2.1 means half of RAM. On 2.4 the default becomes RAM − 1 GiB (zfs(4)
  v2.4, quoted at `roles/zfs_conf/defaults/main.yaml:5-8`).
- `zfs_conf` works unchanged on the dracut-based image:
  - dracut ships `update-initramfs` (dracut 110-11ubuntu0.1 `debian/dracut.install:2`).
  - zfs.ko isn't in the initramfs: zfs-dracut isn't installed, and hostonly mode looks only at the root
    devices.
  - So the cap applies when the module loads at the first reboot (implementation step B6).
- Re-size from measured `memory.peak` after a week, as media-01 did (backlog).

### 8. Tailscale and Beszel identity. Decided: carry both

Your condition was "write out the scripts first; skip it if it is really complex". It is four tasks on the old
host and three on the new one.

**What makes it work:**
- **Tailscale.**
  - `/var/lib/tailscale` holds the node key.
  - artis3n.tailscale 1.2.1 runs `tailscale up` only when the hash in
    `/root/.local/state/artis3n-tailscale/state` changes, or when the node is offline.
  - nas-01's prefs are all at their defaults, so they match the role's argument-less `up`.
- **Beszel.**
  - The agent keeps `fingerprint` in `/var/lib/beszel-agent` (`StateDirectory=`; beszel 0.21.0
    `agent/fingerprint.go`). Without that file it derives a new one from `/etc/machine-id`, which a fresh root
    regenerates.
  - Since 2026-11, nas-01 connects over WebSocket with its own hub token. `beszel_hub_url` has a scheme
    (`group_vars/all/vars.yaml:85`), and `beszel_token` comes from `host_vars/nas-01/vars.yaml`.
  - The hub keeps that system and its history only while the fingerprint matches. A different one fails with
    `fingerprint mismatch` (`roles/beszel_agent/README.md`, Traps).
  - So the carry-over is what keeps the system: without it, the rebuilt agent can't connect.

**Old host:** the `save-identity` step of `playbook-nas-01-reinstall.yaml`'s nas-01 play.
- It stops `tailscaled` and `beszel-agent`.
- It creates `/mnt/depot/.nas-01-rebuild`, root-only (0700).
- It archives these three paths, stored relative to `/`, into `identity.tgz` (0600):
  - `var/lib/tailscale`
  - `var/lib/beszel-agent`
  - `root/.local/state/artis3n-tailscale/state`
- It lists the archive's member names, never their contents.

**New host:** in the storage play, after the mount assert and before either package is installed.

```yaml
# One-time, for the 26.04 rebuild (research/nas-01-ubuntu-26.04-rebuild/README.md, decision 8).
# Remove these three tasks, and identity.tgz, once the rebuilt host is verified.
- name: Check for the rebuild's identity archive
  ansible.builtin.stat:
    path: /mnt/depot/.nas-01-rebuild/identity.tgz
  register: nas_01_identity_archive
- name: Check for an existing Tailscale state
  ansible.builtin.stat:
    path: /var/lib/tailscale/tailscaled.state
  register: nas_01_tailscale_state
- name: Restore the Tailscale and Beszel identity from the old root
  when: nas_01_identity_archive.stat.exists and not nas_01_tailscale_state.stat.exists
  ansible.builtin.unarchive:
    src: /mnt/depot/.nas-01-rebuild/identity.tgz
    dest: /
    remote_src: true
```

- **Ownership needs no handling.** systemd chowns a `StateDirectory=` to the unit's `User=` at start, whenever
  they don't match (systemd.exec(5)).
- **The archive is root-only, on the depot.** The depot isn't snapshotted, so deleting the file removes it for
  good.
- **SSH host keys are not carried,** because Ansible connects before anything could restore them. The Mac's
  `known_hosts` entry is replaced once.

### 9. Which commented-out stacks come back. Decided

| Item | Outcome |
|---|---|
| geerlingguy.docker, artis3n.tailscale.machine, docker_compose_tsdproxy | Back, and required: nothing else installs Docker; the offsite syncoid and Traefik's tailscaled socket need Tailscale; tsdproxy creates the `tsdproxy` network that immich and scrutiny_web declare external |
| configure_server, power_saving, zed_notifications, healthchecks_service, sanoid, mise, diun, manyfold, nextcloud, paperless_ngx | Back |
| docker_compose_scrutiny_web | Back. It is the only hub (decision 11) |
| docker_compose_frigate | Stays commented, with a why-comment. The role is fixed for frigate 0.18 ([config-currency.md](config-currency.md)) |
| shinobi, omnivore, NFS | Deleted: not needed |
| rtsp_recorder | Kept (you, 2026-11-15): the role stays in the repo, and its entry stays commented, with a why-comment like frigate's. It records pi-camera, which isn't in use |
| geerlingguy.postfix | Deleted: the live `relayhost` is empty, so it would be a local-only MTA that nothing reads |
| the ConnectX-4 netplan task and file, `ruby` | Deleted: no NIC is passed through; nothing uses ruby |
| the second `beszel_agent`, with `tags: beszel_agent` | Kept: your edit of 2026-11. configure_server runs the role too, but through an include, so `--tags beszel_agent` reaches only this entry. The role runs twice per full run, and is idempotent |
| snapper, snapraid-btrfs, the runner, ironicbadger.snapraid | Deleted: replaced by the new `snapraid` role |

omnivore's Postgres data lived on the root disk. It stays readable on the detached old root until that disk is
deleted (implementation step B7).

### 10. Where `HOSTNAME` comes from. Decided: a base-role default

**Who uses it, and who sets it:**
- **Consumers:**
  - Traefik's dashboard rule, `traefik.$HOSTNAME.$DOMAIN_NAME` (`docker-compose-traefik.yaml.j2:78`);
  - the DSM provider (`docker-compose-dsm-provider.yaml:11,16`);
  - `hostname:` in diun and in nas-01's compose file;
  - docker-01's dashboards and media-01's compose file.
- **Producer:** only `docker_compose_tsdproxy` (`tasks/main.yaml:8`), which runs only on docker-01. On nas-01
  it runs after Traefik, because it joins Traefik's network.

**Why it matters now.** docker-01 runs DSM 1.3.2 (`provider-latest`, `api-latest`).
- DSM drops a source that has been silent for an hour (StaleProviderTimeout, `ManagerOptions.cs:17`; not
  overridden here).
- NIM deletes the rewrites on the 8th missed 30-minute sync, about T0 + 4.5–5 h
  (`outputs/adguardhome.py:67-70, 190-249`).
- docker-01 reaches nas-01's Traefik API at `traefik.nas-01.<domain>` (`provider-config.yaml.j2:17`). Only DSM
  provides that name, so after a long outage this source can't recover on its own.
- nas-01's own provider can recover it. It posts through a static name, and announces `traefik.nas-01` from
  Traefik's label, but only if `HOSTNAME` was set when Traefik started. If it was, everything returns within
  about an hour of nas-01 coming back.
- On a fresh `.env`, `HOSTNAME` isn't set when Traefik starts:
  - no router answers `traefik.nas-01`;
  - nas-01's default-rule services lose their rewrites until Traefik is recreated.
- docker-01, media-01 and wsl-01 have the same loop for their own Traefik names [I]. media-01, wsl-01 and
  cloud-01 have no `HOSTNAME` at all today.

**(a) A base-role default.** Add `HOSTNAME: "{{ inventory_hostname_short }}"` to the base `docker_compose` role's
default envs (`defaults/main.yaml:16-27`), and remove tsdproxy's duplicate.
- For:
  - Every consumer, on every host, gets the value tsdproxy gives docker-01 today.
  - It closes the loop on media-01, wsl-01 and cloud-01 too.
- Against:
  - Every docker_compose host changes at its next run. Its `.env` gains `HOSTNAME`, and the containers that
    interpolate it are recreated: Traefik, the DSM provider, diun, and media-01's service with `hostname:`.
  - On media-01 and wsl-01 the DSM provider gets a hostname for the first time. It refuses an empty one
    (`ProviderOptionsValidator.cs:38-39`, per the 2026-10-22 app audit), so it may start reporting services,
    and NIM may add rewrites for them.

**(b) An optional extra-envs input on `docker_compose_traefik`, set by nas-01 only.**
- For: no other host changes.
- Against:
  - It adds an input whose only job is to work around the missing default.
  - The other hosts keep the loop.

**(c) Leave it.** The second full run recreates Traefik with the right rule.
- Against:
  - Until that run, nas-01's names can't recover.
  - The idempotency run reports Traefik as changed.

**Decided: (a)** (you, 2026-11-15). It is the version-driven fix for DSM 1.3.

**Not recommended for this rebuild: a static `traefik.nas-01` entry** in
`network-inventory/network_hosts_inventory.yaml.tpl`, after `s3:`.
- With (a) or (b), recovery is automatic. The static entry only saves one NIM cycle.
- It takes effect only from GitHub `main`.
- The same question exists for every Traefik host (backlog).

### 11. Where the Scrutiny hub runs

**The situation:**
- The hub is scrutiny `latest-web` (0.9.5) plus influxdb 2.2, with its data on `/mnt/docker`.
- Six collectors report to it. nas-01, backup-01 and the three PVE nodes post to `https://scrutiny.<domain>`;
  offsite-nas posts through tsdproxy's `scrutiny` node on the tailnet.
- While nas-01 is down, all six lose collection and alerts. No Grafana rule covers SMART.
- docker-01 is the observability host: Prometheus and Grafana, running on vm-host-01 with HA.

**(a) Keep it on nas-01.** Uncomment the role.
- For: no data moves, and the rebuild's scope stays as it is.
- Against: SMART alerting for the other five hosts stops whenever nas-01 is down, including during nas-host-01's
  power-offs.

**(b) Move the hub to docker-01, and keep only the collector here.**
- For: SMART alerting survives nas-01's outages.
- Against:
  - The data has to move (`scrutiny-influxdb/` and `scrutiny.db`, with influx stopped).
  - docker-01's playbook gains a role.
  - offsite-nas's tsdproxy name moves to docker-01's tsdproxy.
  - DNS flips through DSM.
  - Neither placement alerts when a collector stops reporting, so the only gain is the other hosts' disks
    during nas-01's downtime.

**Recommendation: (a) now.** The move is its own change (backlog).

**What would change it:** more nas-host-01 outages, if SMART alerts for the other hosts during them matter.

### 12. How far config currency reaches

You asked that the configs match the versions being installed. The rule this plan applies:
- **In scope:**
  - version-driven changes, meaning anything deprecated, removed, renamed or newly required by the version that
    installs, in files only nas-01 reads and roles only nas-01 runs;
  - shared-role changes that nas-01 needs in order to work (decision 10);
  - shared-role changes you asked for: the `github_release_install` conversions.
- **Backlog:**
  - other shared-role fixes, each listed with the hosts it would touch;
  - pinned major versions (nextcloud 29, mariadb 10, postgres 15/16, influxdb 2.2), which are upgrades with
    their own migrations;
  - cleanups that aren't version-driven.
- **Settings that are now redundant defaults stay explicit.**

[config-currency.md](config-currency.md) lists every item and where it landed.

**Recommendation: this rule.**

**What would change it:** wanting the shared-role fixes now. That means accepting that the other hosts running
those roles pick them up at their next runs. The backlog lines name those hosts.

## Calls made without asking

Override any of these.

- **Daemon settings.** Maintenance runs daily at 04:00. The delete threshold is 250, and there is no update
  threshold. Scrub covers 12% of blocks older than 10 days. There is no touch pass, no spin-down and no update
  check, and SMART probes run every 3 minutes.
  - These are the runner's values.
  - The daemon's built-in defaults differ from its shipped example, so every setting is written explicitly
    ([snapraid-15.md](snapraid-15.md)).
- **UI naming:** the hostname `snapraid.<domain>` and the commander UI.
- **`scrutiny_ignored_devices`:** resolved at deploy time from the three QEMU disks' by-id links.
- **Forgejo's `/etc/timezone` bind is dropped.** 26.04 doesn't ship that file, so Docker would create a
  directory in its place.
- **Disk names:**
  - the 14 HBA disks move to `wwn-0x…`;
  - the depot moves to `nvme-…_1-part1`;
  - `scsi-0QEMU…` stays;
  - the duplicate `ZR5BA9B5` entry in `power_saving_hard_drives` goes;
  - no `nofail` is added.
- **mergerfs options:** `nonempty` and `noforget` are removed (your answer). The rest stay.
- **The root disk is 192 GiB,** and Docker's containerd image store is accepted. Opting out would take
  `{"features": {"containerd-snapshotter": false}}` (moby v29.9.2 `daemon/image_store_choice.go:115-123`).
- **`qemu-guest-agent` is installed by the storage play.**
- **Roles left without a caller are deleted:** shinobi (whose debug task printed the database passwords),
  omnivore, snapraid_btrfs_install and snapraid_btrfs_runner_install. rtsp_recorder stays (you, 2026-11-15).
  - snapper_install stays: `tests/apt-sources/` uses it, and that directory has your uncommitted edits.
- **Galaxy roles:** ironicbadger.snapraid, geerlingguy.postfix and geerlingguy.nfs are removed from
  `requirements.yaml`.
- **`snapraid.conf`:** `1-parity` becomes `parity`. The old name is still accepted but is undocumented.
- **The `github_release_install` updater passes `--force-confdef --force-confold`, as the first install
  already does.** This changes the updater script on every host that has one.
- **Pre-existing issues the rebuild doesn't need go to `tasks/backlog.md`.**

## Live state this plan relies on

Read on 2026-10-22, with your OK.

| What | Value |
|---|---|
| VM 200 | q35, SeaBIOS, 14 cores, `agent: 1`. 32 GB of RAM now (you, 2026-11-15), down from the `memory: 81920` staged on 2026-10-22. `scsihw: virtio-scsi-pci`. On `local-zfs_pve-optane-01`: `scsi0` 128G (`discard=on`, `ssd=1`), `scsi1` 32G, `scsi2` 64G. `ide0` is the cloud-init drive (`ciuser` the login user, `ipconfig0 ip=dhcp`; `sshkeys` and `cipassword` set). `ide2` is an empty CD drive. Boot order `ide2;scsi0;net0` |
| `pve-optane-01` | 345 GiB free |
| Root disk | already a cloud image; 70 GiB of 124 GiB used |
| SnapRAID | `v12.2`; content header `SNAPCNT2` |
| `/mnt/docker` | btrfs on `scsi2` (`scsi-0QEMU_QEMU_HARDDISK_drive-scsi2-part1`), mounted from an fstab line outside the managed block |
| Disk links on jammy | HBA disks have `scsi-SATA_*` and `wwn-0x*`, and no `ata-*`. The depot's `nvme-…_1-part1` exists |
| sanoid | the buggy render; effectively 48/90/6 |
| Login user | nas-01's entry in `host_usernames`, uid and gid 1000; also the only Samba user |
| Tailscale | prefs at defaults; the artis3n state file exists |
| Beszel | agent 0.21.0; the fingerprint file exists |
| Docker | already 29.9.2; no `daemon.json`; 87 volumes, all anonymous; images 42.3 GB. Floating tags are current, because you ran `dc up` |
| ZFS | `zfs_arc_max` 0. backup-01 runs 2.4.4-pve1. offsite-nas was asleep and is not read |
| Mail | postfix with an empty `relayhost` |
| Firewall | ufw enabled but inactive |
| Scrutiny | no uncommented `token:` line in `scrutiny.yaml` |
| Containers | 44. qbittorrent and two filebot watchers come from `homelab-infrastructure-private`'s `playbook-nas-01-downloading.yaml` |
| `qemu-guest-agent` | active |

## Files

| File | What's in it |
|---|---|
| [playbook-evaluation.md](playbook-evaluation.md) | Every role and task of the fully uncommented play, in play order: verdict, evidence, outcome. The cross-cutting findings C1–C11. |
| [snapraid-15.md](snapraid-15.md) | SnapRAID 15.0 and Daemon 2.0: the runner-to-daemon mapping, the content-format catch, the exit from snapraid-btrfs, the install and updater, the network interface and auth, notifications, and nas-01's settings. |
| [ubuntu-26.04.md](ubuntu-26.04.md) | jammy → resolute facts that bear on nas-01: sudo-rs, uutils, the kernel, disk links, dracut, ZFS 2.4, the cloud image and cloud-init, Docker 29, third-party sources. |
| [config-currency.md](config-currency.md) | Every config change for the versions the rebuild installs, and where each one landed. |
