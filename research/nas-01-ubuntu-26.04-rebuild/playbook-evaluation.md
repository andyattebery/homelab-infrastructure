# playbook-nas-01.yaml, fully uncommented, on a fresh 26.04 root

Researched 2026-10-22, and re-checked on 2026-11-15 against `2123204` plus the uncommitted edits.
- **[I]** marks inference.
- Bare line numbers (`L…`) refer to `ansible/playbook-nas-01.yaml` at `dde30a6`.
- Items added or changed since then say so.

Severity:

- **BLOCKS:** the run stops.
- **WRONG:** the run finishes, and the host is wrong.
- **COSMETIC:** no effect on the result.

**How this was checked.**

- Every role and task the uncommented play reaches was read in full:
  - 143 repo files and 41 third-party files for the system roles;
  - the base `docker_compose` role's 16 files, and 19 compose files.
- Third-party roles were read from GitHub at the version that would install:
  - geerlingguy.docker 8.0.0
  - geerlingguy.security 3.0.2
  - oefenweb.locales `b23c81c`
  - prometheus.prometheus 0.30.2
  - artis3n.tailscale 1.2.1
  - ironicbadger.snapraid `8b80567`
- Ubuntu's rules and sources were read at the resolute versions shipped on the 20261016 cloud image
  ([ubuntu-26.04.md](ubuntu-26.04.md)).
- Live state came from read-only commands on nas-01 and nas-host-01, run with your OK (README, "Live state").
- media-01's in-place 24.04 → 26.04 upgrade (`tasks/2026-08-23-media-01-26.04-upgrade.md`) is evidence that
  `configure_server` works on 26.04 (`ok=396 changed=31 failed=0`). It is not evidence about a fresh install:
  media-01 kept its sudo setup, its hostid, its `zpool.cache` and initramfs-tools.

## Cross-cutting findings

### C1. Roles run before tasks, and storage lives in tasks (BLOCKS, then WRONG)

- `roles:` run before `tasks:`, as L461 says. All of the storage setup sits in `tasks:`:
  - zfsutils-linux (L277-282)
  - the mount points (L283-334)
  - fstab (L335-338)
  - SnapRAID (L339-382)
- **First stop:** `zed_notifications` (L98).
  - It runs `lineinfile` on `/etc/zfs/zed.d/zed.rc` without `create`
    (`roles/zed_notifications/tasks/main.yaml:2-11`).
  - That file arrives with zfs-zed, which `sanoid` installs eight roles later (L106).
- **Next:** the Docker roles run before any data mount exists.
  - Docker creates a missing bind source as an empty root-owned directory, so each app starts fresh state on
    the root disk.
  - Immich and Paperless run initdb. Forgejo writes a new `app.ini`. Syncthing creates a new device identity.
    Calibre starts an empty library.
  - The gpu-encoder-sweep hub gets an empty `hub.sqlite`. L473-478 calls that store the one part that cannot
    be rebuilt.
- **The play still reports success,** because `up --detach` has no `--wait`
  (`roles/docker_compose/defaults/main.yaml:14`).
- **Fix:** a storage play first. It imports the pools, mounts the fstab block, and asserts every mount before
  any service role runs.

### C2. Nothing imports the pools (BLOCKS)

- No task runs `zpool import`.
- On 26.04, zfsutils-linux's postinst generates a new hostid. Only cleanly exported pools then import without
  `-f`. zpool-import(8) says a pool that wasn't exported "appears as potentially active … the -f option is
  required".
- `community.general.zpool` can't import (its `state` is only present or absent), so the import is a
  `command:` task guarded on `zpool list`.
- **Fix:**
  - Export tank and sink on the old host.
  - Import each by name, with `-d /dev/disk/by-id` and no `-f`. A pool that wasn't exported then stops the run
    instead of being forced.

### C3. The fstab block is never mounted, and `/mnt/docker` isn't in it (WRONG)

- L335-338 is a `blockinfile`. Nothing runs `mount -a`, and nothing reboots before the services start.
- `/mnt/docker` has no line in `files/nas-01/fstab`. It is the 64 GB `scsi2` disk, and
  `docker_compose_dst_data_directory_path` (`host_vars/nas-01/vars.yaml:2`).
- The live host mounts it from a line outside the managed block.
- It holds:
  - Traefik's ACME account;
  - Calibre, manyfold and Scrutiny;
  - tsdproxy's keys;
  - resilio and netbootxyz;
  - the private repo's qbittorrent and filebot;
  - the gpu-encoder-sweep hub.
- **Fix:** add `/dev/disk/by-id/scsi-0QEMU_QEMU_HARDDISK_drive-scsi2-part1 /mnt/docker btrfs defaults 0 0` to
  the block, then mount and assert.

### C4. sudo-rs and password `become` (BLOCKS on an ISO install)

- A fresh 26.04 install makes sudo-rs 0.2.13 the `sudo`, at priority 50 over `sudo.ws`.
- ansible-core 2.21.5 can't match its password prompt, and times out. In LP #2122414, ansible is *In Progress*
  and rust-sudo-rs is *Won't Fix*.
- The play is `become: true`, and NOPASSWD only arrives inside the run (geerlingguy.security,
  `group_vars/all/vars.yaml:320-321`).
- The cloud image avoids this: cloud-init's default user has NOPASSWD sudo (`cloud.cfg.tmpl:288`).
- Passwordless `become` sends no prompt [I]. Implementation step B6 checks `sudo -n true` before any play runs.

### C5. The cloud image's kernel metapackage doesn't carry ZFS (WRONG after the first kernel update)

- ZFS ships in its own package, `linux-main-modules-zfs-<ver>-generic`. Kernel 7.0 has no
  `linux-modules-extra`.
- `linux-image-generic` depends on the ZFS package. `linux-image-virtual`, which the image installs, doesn't
  (resolute-updates Packages, 7.0.0-38.38).
- The image carries the ZFS package for its own kernel, so the first boot works. The first kernel update then
  reboots into a kernel with no `zfs.ko`.
- **Fix:** the storage play installs `linux-image-generic`, as media-01 does (`playbook-media-01.yaml:40-50`).

### C6. ZFS 2.4 changes the ARC default (WRONG, by degree)

- The default goes from half of RAM to about RAM − 1 GiB. nas-01 runs no `zfs_conf`.
- See README decision 7. `zfs_conf` works unchanged on dracut ([ubuntu-26.04.md](ubuntu-26.04.md)).

### C7. State on the root disk that a reinstall loses

| State | Where | Handling |
|---|---|---|
| Tailscale node | `/var/lib/tailscale` | carried (README decision 8) |
| artis3n's args hash | `/root/.local/state/artis3n-tailscale/state` | carried |
| Beszel agent | `/var/lib/beszel-agent` | carried |
| SSH host keys | `/etc/ssh` | not carried; the Mac's `known_hosts` is updated once |
| ZFS hostid | `/etc/hostid` | the pools are exported first (C2) |
| shared `.env` | `/opt/docker-compose/.env` | rebuilt by the roles. The leftovers `MYJDOWNLOADER_*`, `RTORRENT_*`, `OMNIVORE_*` and `SHINOBI_*` drop out; the private repo re-adds its own |
| omnivore's repo and Postgres | `/opt/docker-compose/omnivore` | not carried, because omnivore isn't needed. Readable on the old root until it is deleted |
| immich's valkey, manyfold's redis | anonymous volumes in `/var/lib/docker` | caches [I]; not carried |
| images | `/var/lib/docker`; fresh Docker 29 uses `/var/lib/containerd` | re-pulled at the same floating tags (you ran `dc up`) |
| snapper configs, snapraid-btrfs, runner logs | `/etc/snapper`, `/usr/local/bin`, `/var/log` | retired ([snapraid-15.md](snapraid-15.md)) |

### C8. Crash loops don't fail the play (WRONG, silent; all hosts)

- `docker compose up --detach` without `--wait` returns success while a container restart-loops.
- This is fleet-wide, so it goes to the backlog. Implementation steps A4 and B6 check for restarting containers by hand.

### C9. The HBA disks' by-id names change (BLOCKS at boot)

**What changes:**
- **On jammy:** the 14 HBA disks have `scsi-SATA_<model>_<serial>` and `wwn-0x<naa>` links, and no `ata-*` links.
- **On resolute,** with sg3-utils-udev 1.48-3ubuntu3.2 and systemd 259.5-0ubuntu3.4 (both on the image):
  - `scsi-S*` links are created only when `.SCSI_SYMLINK_SRC` contains `S`, and by default it doesn't
    (`58-scsi-sg3_symlink.rules:30-33`).
  - `wwn-0x<naa>` stays: `55-scsi-sg3_id.rules:85` sets `ID_WWN_WITH_EXTENSION`, and
    `60-persistent-storage.rules:144` links it.
  - The disks gain `scsi-3<naa>`, not `ata-*`.
- **QEMU disks** keep `scsi-0QEMU_QEMU_HARDDISK_drive-scsiN`, now created through systemd's `scsi_id` import
  (`60-persistent-storage.rules:75, 78`). Each logs a harmless "has no device ID" warning.
- **The NVMe's** `nvme-<model>_<serial>_1` link is the namespaced form (`60-persistent-storage.rules:52-53`).

**What it breaks:**
- fstab L2-3, L20-31 and L35-36. They have no `nofail`, so a missing link fails the mount at boot.
- `power_saving_hard_drives` (L8-82).

**Fix:**
- Use the `wwn-` names below, each with its serial in a comment.
- Use `nvme-VK003840KWWFP_KIB4T0001I0204T31_1-part1` for the depot.
- Add two guards:
  - the storage play checks every by-id path in the fstab block before it writes the block;
  - the services play's `pre_tasks` checks every `power_saving_hard_drives` device.

| Disk | Model | Serial | wwn |
|---|---|---|---|
| data01 | WD140EDGZ | 9LH51ZBG | 0x5000cca28fd064ca |
| data02 | WD140EDFZ | QBH1LSAT | 0x5000cca2a3ced245 |
| data03 | ST14000NM000J | ZR516PR9 | 0x5000c500e53e0ec7 |
| data04 | ST18000NM003D | ZVTB4SA5 | 0x5000c500e716efbe |
| data05 | WD180EDGZ | 8LGD8JRK | 0x5000cca2c7c59482 |
| data06 | WD140EDFZ | 9LGA6YWA | 0x5000cca28fc4a5da |
| data07 | WD180EDGZ | 3GKK6M2K | 0x5000cca2aff219a7 |
| data08 | ST14000NM001G | ZL2D3HY7 | 0x5000c500c8923326 |
| data09 | WD140EDFZ | X1GH3GLL | 0x5000cca298c6de98 |
| data10 | ST18000NM000J | ZR5BA9B5 | 0x5000c500e51c0ead |
| data11 | ST18000NM003D | ZVTB4MXV | 0x5000c500e717fc17 |
| data12 | WD180EDGZ | 3LGHSB2U | 0x5000cca2cdc7293f |
| parity01 | ST24000DM001 | ZXA0KZXF | 0x5000c500e8944392 |
| parity02 | ST22000NM000C | ZXA0C5CR | 0x5000c500e856ce9e |

tank's four disks (7HJYJ4YF, 2TKESS1D, 2TGUA9MD, 7JK4JMSC) need no names: ZFS finds them by scanning.

### C10. `HOSTNAME` is blank when Traefik first starts (WRONG; DNS)

- Only tsdproxy writes `HOSTNAME`, and on nas-01 it runs after Traefik.
- On a fresh `.env`, Traefik's dashboard rule renders as `traefik..<domain>`.
- Since DSM 1.3.0, that rule is what lets nas-01's names recover after a long outage. See README decision 10.

### C11. The cloud image has no `qemu-guest-agent` (WRONG)

- It is active on today's nas-01, absent from the 26.04 image manifest, and installed by no role.
- VM 200 runs with `agent: 1`, which PVE uses for guest shutdown and for fs-freeze during backups.
- **Fix:** the storage play installs it.

## Per item, in play order

### Play header and vars

**`power_saving_hard_drives` (L7-82).**
- 15 entries for 14 drives: `ZR5BA9B5` appears at L8 and again at L58.
- Every entry uses a `scsi-SATA_*` name (C9).
- **Fix:** 14 `wwn-` entries.

### Roles

**R1. `ansible_non_become_user_facts` (L85).**
- Works: `id --user` and `id --group` exist in uutils.
- Needs the login user, which cloud-init creates as `services` (uid 1000, as today).

**R2. `configure_server` (L87).** Works on 26.04 (the media-01 run).
- **Nothing blocks with the cloud image:**
  - NOPASSWD sudo exists from the first boot (C4).
  - `ciupgrade` refreshes the package lists before the first apt task, which has no `update_cache`
    (`standard.yaml:24-32`; cloud-init `cc_package_update_upgrade_install.py:76-78`).
- **Beszel:** `beszel_agent` (`standard.yaml:55`) keeps the carried identity (README decision 8).
- **sshd:** geerlingguy.security writes `PasswordAuthentication no` into `sshd_config`. The image's own
  drop-in says the same, and cloud-init leaves it alone (README decision 1).
- **COSMETIC (backlog):**
  - the sudoers `lineinfile` has no `validate`;
  - its `insertafter` doesn't match resolute's file, so the line is appended after `@includedir`, which is
    still valid under sudo-rs;
  - the README is stale;
  - `settings_repo_application_dotfiles` is unused.

**R3. `geerlingguy.docker` (L88).** Required.
- 8.0.0 builds a deb822 source from `distribution_release`, and Docker publishes `resolute` (docker-ce 29.9.2,
  compose 5.6.1).
- `docker_packages` includes `docker-buildx-plugin` (`defaults/main.yml:4-9`), which hardlink-manager's build
  needs.

**R4. `mergerfs_install` (L89-91, tools on).** Moves to the storage play, because mergerfs must be installed
before the pool mounts.
- The 2.42.0 asset, `mergerfs_2.42.0.ubuntu-resolute_amd64.deb`, matches its pattern (`tasks/debian.yaml:8`).
- **BLOCKS on the cloud image:** `tools.yaml` runs `community.general.make`, the image has no `make`, and no
  role installs it.
- **COSMETIC:** `debian.yaml:22` passes the literal string `mergerfs_deb_directory.path`, so the temp dir is
  never removed.
- It downloads from GitHub's API directly, so the on-host updater doesn't know about it.
- It has no README.
- **Outcome:** installed through `github_release_install`; installs `make` for the tools; gains a README.

**R5–R6. `snapper_install`, `snapraid_btrfs_install` (L92-93).** Not needed with SnapRAID 15.
- Both lines are deleted.
- `snapraid_btrfs_install` itself is deleted, because nothing else calls it.
- `snapper_install` stays, because `tests/apt-sources/` uses it.

**R7. `artis3n.tailscale.machine` (L94).** Required: the offsite syncoid (L411, L431) and Traefik's
`tailscaled.sock` need it.
- 1.2.1 builds a deb822 source from `UBUNTU_CODENAME`, and Tailscale publishes `resolute`.
- L94 also holds `geerlingguy.postfix`. The Tailscale role moves to its own line.
- Identity: README decision 8.

**R8. `geerlingguy.postfix` (L94).**
- No postfix variable exists anywhere in the repo, and the live `relayhost` is empty. It would be a local-only
  MTA that nothing reads.
- **Deleted,** with its `requirements.yaml` entry.

**R9. `power_saving` (L95-97, CPU off).**
- **Works:** openSeaChest v26.03.2's `amd64.deb` installs `/usr/local/bin/openSeaChest_PowerControl`, and every
  flag the role uses exists.
- **WRONG:** the device names (C9).
- **It downloads from GitHub's API directly.** Outcome: openSeaChest is installed through
  `github_release_install`. This role also runs on backup-01, media-01 and the PVE nodes, and each picks up the
  change at its next run.
- **[I] A drive error is masked.** `configure_hard_drives.yaml:33-38` uses `state: reloaded` on a oneshot, and
  the script has no `set -e`, so only the last command's result counts. This goes to the backlog, along with:
  - the stale comment at `install_openseachest.yaml:2`;
  - PCIe being on while the README says WIP.

**R10. `zed_notifications` (L98).** BLOCKS as ordered (C1). The storage play fixes it.

**R11. `healthchecks_service` (L99).** Works. Its `healthchecks@.service` is the pattern the daemon's pings copy.

**R12. `scrutiny_collector` (L100-105).**
- Works: smartmontools 7.5, and the collector comes through `github_release_install`.
- **WRONG [I]:** the ignore list is `/dev/sda`, `sdb` and `sdc`, which are the three QEMU disks today. sdX order
  doesn't follow the scsi index (`sdb` is `scsi2` today), and it can change between boots.
- **Fix:** resolve the three `scsi-0QEMU_QEMU_HARDDISK_drive-scsiN` links in `pre_tasks`, and pass the
  resulting devices. A reorder at a later boot still needs a re-run.

**R13. `sanoid` (L106-122).**
- Installs zfsutils-linux.
- **WRONG:** the template bug (README decision 6).
- syncoid 2.3.0 accepts every flag in `syncoid_source/defaults/main.yaml:2`.

**R14. `samba` (L123-145).**
- Works: Samba 4.23.6 accepts every option the template renders.
- Must run after the storage play.
- `tasks/main.yaml:26` hard-codes `smbpasswd -s -a services`. The live host's only Samba user is `services`,
  so it is right here. Backlog: make it use the variable.
- The veto rename: README decision 3.

**R15. `mise` (L146).** Works: the PPA publishes resolute, and the role's `>= 26` branch is proven on media-01.

**R16. `docker_compose_traefik` (L147-159).**
- Works. Needs `/mnt/docker`, and `tailscaled.sock` (R7 runs first).
- Gains `docker_compose_traefik_file_provider_path` and `docker_compose_traefik_enable_host_network: true` for
  the daemon's router (README decision 4).
- The blank `HOSTNAME` on the first run: C10.
- **COSMETIC:** `traefik.yml` is rendered but never mounted (backlog).

**R17. `docker_compose_tsdproxy` (L160).** Required: immich and scrutiny_web declare its `tsdproxy` network
external.
- Its node keys live on `/mnt/docker`.
- Its `HOSTNAME` line moves to the base role (README decision 10).

**R18. `docker_compose_dashboard_services_manager_provider` (L161).** Works.
- It is `restart: unless-stopped`, so it comes back after a reboot.
- It needs `HOSTNAME` (C10).

**R19. `docker_compose_hardlink_manager` (L162).**
- Needs the `/mnt/data` mounts.
- **COSMETIC:** the build context's README mentions `nas-01` (backlog).

**R20–R21. `docker_compose_media_sync_manager`, `docker_compose_distro_iso_feed_downloader` (L165-195).**
- Both need `/mnt/storage`.
- Without it, dockerd creates root-owned paths that the containers can't write to.

**R22. `docker_compose_calibre` (L199-203).**
- Needs `/mnt/docker` and `/mnt/storage`.
- Docker 29 deprecates `seccomp:unconfined` ([config-currency.md](config-currency.md)).

**R23. `docker_compose_diun` (L204).**
- Works. Its data on `/mnt/docker` can be recreated.
- **COSMETIC [I]:** a swarm provider on a host that isn't in a swarm, and a README that says WIP (backlog).

**R24. `docker_compose_frigate` (L205-208).** Stays commented, because it isn't needed.
- Its config is invalid for 0.18.2: no input has the `detect` role, and `record.retain` was removed in 0.17.
- Its Traefik label targets port 5000, which is unauthenticated.
- The role is fixed ([config-currency.md](config-currency.md)).

**R25. `docker_compose_shinobi` (L209-212).** Not needed; deleted. Its first task was a `debug` that printed
`SHINOBI_DB_PASSWORD` and `SHINOBI_DB_ROOT_PASSWORD`.

**R26. `docker_compose_immich` (L213-218).**
- Needs tank and the `tsdproxy` network.
- **COSMETIC (backlog):**
  - `IMMICH_MACHINE_LEARNING_HOST` (`tasks/main.yaml:11`) is read by no compose file; the ML URL lives in
    Immich's database;
  - `vars/main.yaml:2` is dead.
- Watch kernel 7.0's PostgreSQL regression ([ubuntu-26.04.md](ubuntu-26.04.md)).

**R26a. `docker_compose_haproxy`, the Immich ML load balancer (added in `e4a9fd5`, 2026-11-15).**
- It balances Immich's ML requests over turingpi-rk1-01 and -02, and joins the `immich` network, so it runs after
  immich.
- It needs nothing from the storage play.
- No change.

**R27. `docker_compose_manyfold` (L219).** Needs `/mnt/docker`. No README (backlog).

**R28. `docker_compose_nextcloud` (L220-223).**
- Needs tank: its `blockinfile` on `config.php` has no `create` (`tasks/main.yaml:22-47`).
- **COSMETIC [I]:** `TRUSTED_PROXIES` is hard-coded to `172.18.0.0/16`. That matches only while `traefik` is
  the first network Docker creates, which it is on the new host.
- Pinned to 29, which has been EOL since 2025-04 (backlog).

**R29. `docker_compose_omnivore` (L224).** Not needed; deleted.
- Its data lived on the root disk.
- Its `vars/main.yaml:4` set `--build` for every `docker_compose` up in the play.

**R30. `docker_compose_paperless_ngx` (L225-227).**
- Needs tank.
- `latest` is 3.3.3; its config changes are in [config-currency.md](config-currency.md).
- No README; one is added.

**R31. `docker_compose_scrutiny_web` (L229-232).** Comes back (README decision 11).
- Needs `/mnt/docker`. `scrutiny.db` is a file bind (`:27`), so if the mount were missing, dockerd would create
  a directory in its place.
- Needs the `tsdproxy` network.
- Its notify URL comes from `scrutiny_shoutrrr_notify_urls`, which comes back with the uncommented block.
- The live `scrutiny.yaml` has no `token:` line, so re-rendering it is safe.

**R32. `docker_compose`, the nas-01 stack (L233-250).**
- Needs tank, `/mnt/docker` and `/mnt/storage`.
- `files/nas-01/docker-compose-nas-01.yaml:20` binds `/etc/timezone`, which 26.04 doesn't ship. The line goes.

**R33. `docker_compose_forgejo_runner` (L257-262).** Works; it runs after Forgejo.

**R34. `rtsp_recorder` (L263-267).** Kept, and left commented with a why-comment: pi-camera isn't in use.
- WRONG [I]: its recording directory is never created, so the service would restart-loop if it were enabled
  (backlog).

**R35. `beszel_agent` (L268).** Kept, with the `tags: beszel_agent` you added in 2026-11.
- configure_server also runs the role, through an `include_role` loop with no `apply`
  (`roles/configure_server/tasks/standard.yaml:48-56`).
- So `--tags beszel_agent` reaches only this entry. A full run runs the role twice, and the role is idempotent.

**R36. `zfs_exporter` (L269).** Works: v2.5.1, already installed through `github_release_install`.

**R37. `textfile_collector_zpool_scrub` (L270).** Works [I].
- `tasks/main.yaml:20` calls uutils `date -d`, with `|| echo 0` as the fallback, so a parse failure would
  silently publish 0.
- Implementation step B7 checks the metric.

### Tasks

**T1. Netplan `90-connectx-4-lx.yaml` (L272-276).** VM 200 has no NIC passed through
(`hardware/nas-host-01.md:303-312`). Deleted, with its file.

**T2. `ruby`, `zfsutils-linux` (L277-282).**
- `ruby` has no user (`git grep -w ruby` finds only this line). Dropped.
- zfsutils-linux moves to the storage play.

**T3–T8. Mount points and the `data_disks` fact (L283-334).** Move to the storage play unchanged.

**T9. fstab `blockinfile` (L335-338).** Moves to the storage play. The block gains `/mnt/docker` and the C9
names, and is mounted and asserted.

**T10. `ironicbadger.snapraid` (L339-342).** Replaced. It builds the latest upstream release from source, which
is 15.0 today, on top of `SNAPCNT2` content.

**T11. The `snapraid.conf` copy (L343-349).**
- L348 is `   #     group: root`, with three leading spaces. Uncommenting it leaves 7 spaces inside an
  8-space mapping, which is a YAML parse error.
- It moves into the `snapraid` role.

**T12–T16. The snapper template and configs, and the runner (L350-382).** Deleted, with:
- `files/nas-01/snapper_snapraid_data_template`;
- the three runner files;
- `roles/snapraid_btrfs_runner_install/`, which nothing else calls.

**T17. syncoid to backup-01 (L383-401).**
- `zfs allow` needs the pools; the storage play provides them.
- backup-01 runs ZFS 2.4.4. The streams stay plain (no `-L/-c/-e/-w`).
- **COSMETIC:** keyscan failures are masked (`syncoid_source/tasks/main.yaml:68`; backlog).

**T18. The `remote_power_control` client (L402-408).** Works.

**T19. The offsite block (L409-443).** Works once R7 is up. offsite-nas's ZFS version wasn't read, because the
host was asleep. The 03:00 run's Healthchecks check is the test (implementation step B7).

**T20–T21. The gpu-encoder-sweep directory and hub (L452-494).** Need `/mnt/storage` and `/mnt/docker`.

**T22. NFS (L496-503).** Not needed; deleted, with geerlingguy.nfs from `requirements.yaml`.
