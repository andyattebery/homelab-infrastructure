# Ubuntu 26.04 facts that bear on nas-01

Researched 2026-10-22. **[I]** marks inference.
- Every comparison is jammy (22.04) against resolute (26.04).
- "On the image" means the 20261016 manifest of `resolute-server-cloudimg-amd64.img`.

Sources:

- the archive team's madison, and the Launchpad API;
- resolute's Packages and Contents indexes;
- git-ubuntu source at the tags cited for each item;
- the 26.04 release notes;
- upstream repositories, cited per item.

## Package versions

| Package | jammy | resolute |
|---|---|---|
| zfsutils-linux, zfs-zed | 2.1.5 | 2.4.1-1ubuntu5.1 |
| sanoid (ships syncoid) | 2.1.0-1 | 2.3.0-1 |
| samba | 4.15.13 | 4.23.6 |
| btrfs-progs | 5.16.2 | 6.17.1 |
| smartmontools | 7.2 | 7.5 |
| snapraid (universe) | 12.1 | 13.0 |
| mergerfs (universe) | 2.33.3 | 2.40.2 (upstream: 2.42.0) |
| snapper (universe) | 0.9.0 | 0.10.6 |
| systemd, udev | 249.11 | 259.5-0ubuntu3.4 on the image; 259.9 in updates |
| sg3-utils-udev | 1.46-1ubuntu0.22.04.2 | 1.48-3ubuntu3.2, on the image |
| cloud-init | — | 26.1-0ubuntu3~26.04.1 on the image; 26.2 in updates since 2026-10-20 |
| initramfs generator | initramfs-tools | dracut 110-11ubuntu0.1, on the image |
| python3 | 3.10 | 3.14, a supported ansible-core 2.21 target |
| openssh-server | 8.9p1 | 10.2p1 |
| apt | 2.4 | 3.x, with no `apt-key` |
| sudo | sudo 1.9.9 | sudo-rs 0.2.13 by default; sudo 1.9.17 as `sudo.ws` |
| time daemon | systemd-timesyncd | chrony |

## sudo-rs

- **The default.** sudo-rs is `sudo` through alternatives, at priority 50. The original stays installed as
  `/usr/bin/sudo.ws`, at priority 40.
- **What it supports.** It reads `/etc/sudoers` and supports `Defaults env_keep += …`. Its `visudo` accepts
  `-cf`, which geerlingguy.security uses to validate.
- **It breaks Ansible's password `become`** in ansible-core 2.21.5 (LP #2122414).
  - Passwordless `become` is unaffected [I].
  - The fallbacks are `-e ansible_become_exe=sudo.ws`, or `update-alternatives --set sudo /usr/bin/sudo.ws`.

## rust-coreutils (uutils)

- **The default on new installs.**
  - `cp`, `mv`, `rm`, `df` and `true` are still GNU.
  - `date`, `sort`, `ls`, `stat`, `chmod`, `chown`, `install`, `ln`, `touch`, `mkdir` and `du` are uutils.
  - The GNU copies remain as `gnudate`, `gnusort` and so on.
- **Open bugs that matter to scripts:**
  - `sort -u` drops lines when `LANG` is unset;
  - `chown user: dir` doesn't set the group;
  - `mkdir` exits 0 when another process won the race;
  - `install -m644 /dev/stdin existing` fails;
  - `date +%s.%N --date="… ago"` is mishandled.
- **nas-01's exposure.** A grep of the 12 nas-01 roles that ship scripts found one sensitive call:
  `date -d` in `textfile_collector_zpool_scrub`.

## Kernel and modules

- **Version.** 7.0.0-38.38 is in updates and security, and it is what the image ships.
- **Packaging.**
  - There is no `linux-modules-extra` for 7.0.
  - `linux-modules-<ver>-generic` contains `mpt3sas`, `nvme` and `btrfs`.
  - ZFS ships separately, in `linux-main-modules-zfs-<ver>-generic`.
- **Which metapackage pulls in ZFS.** `linux-image-generic` depends on it; `linux-image-virtual`, the image's
  metapackage, doesn't.
- **Docker port bindings.** moby#53960 broke host-IP-specific port bindings on 7.0.0-30, and 7.0.0-38 fixes it.
  No nas-01 stack binds a host IP.
- **PostgreSQL.** The 26.04 release notes list a throughput regression on Linux 7.0, with `huge_pages=on` as the
  workaround. Watch Immich, Paperless and Linkwarden.

## Disk links

Git-ubuntu tags: systemd `import/259.5-0ubuntu3.4` (`rules.d/60-persistent-storage.rules.in`); sg3-utils
`applied/1.48-3ubuntu3.2` (`scripts/55-scsi-sg3_id.rules`, `58-scsi-sg3_symlink.rules`).

- **SATA disks behind a SAS HBA.**
  - They lose `scsi-S<vendor>_<model>_<serial>`. Those links are now made only when `.SCSI_SYMLINK_SRC` contains
    `S` (58:30-33), and it doesn't by default.
  - They keep `wwn-0x<naa>`, made by 55:85 and systemd 144, the same rule as jammy's 55:91.
  - They gain `scsi-3<naa>` (55:97-99, systemd 78).
  - They get no `ata-*` link. `ID_BUS=ata` needs a T10 vendor ID that starts with `ATA_` (55:94; `sg_inq.c`:1921-1922),
    and this HBA's SATA translation never sends one. The same rule exists on jammy, which has no `ata-*` links
    either.
- **QEMU virtio-scsi disks** keep `scsi-0QEMU_QEMU_HARDDISK_drive-scsiN`.
  - systemd's `scsi_id` import now makes it (75, 78), because sg3's vendor-ID serial needs
    `.SCSI_ID_SERIAL_SRC` to contain `V` (55:124, 140-142).
  - Each disk logs a "has no device ID" warning (55:150-151). It is noise.
- **NVMe:** `nvme-<model>_<serial>_<nsid>` (52-53). jammy has the same format through an Ubuntu patch.
- **multipath-tools is on the image** with Ubuntu's `find_multipaths on` (`libmultipath/defaults.h`:27), so it
  doesn't claim single-path disks.

## initramfs: dracut

- **dracut is the generator** (manifest L68-71). `initramfs-tools` itself is absent, and only its `-core` and
  `-bin` parts are installed. dracut `Conflicts: initramfs-tools`.
- **Nothing the plan installs switches it.**
  - The kernel image Recommends `dracut | linux-initramfs-tool`, and the microcode packages list dracut first.
  - zfsutils-linux Recommends only `zfs-zed`. `zfs-initramfs | zfs-dracut` is only a Suggests.
- **dracut ships `/usr/sbin/update-initramfs`** (`debian/dracut.install`:2).
  - `-u -k all` runs `dracut --force` once for each kernel that already has an initrd.
  - It prints "update-initramfs: Generating …" to stdout.
  - On stderr, dracut writes only warnings and worse, prefixed `dracut[W]`, `dracut[E]` or `dracut[F]`. So a
    check for "Error" or "FATAL" can't see a dracut failure, and the exit code is the real signal.
- **zfs.ko is not in the initramfs.**
  - zfs-dracut isn't installed.
  - hostonly mode, the default, looks only at the devices behind `/`, `/usr` and `/boot`.
  - Ubuntu's zfs.ko sits under `ubuntu/dkms/zfs/`, which dracut's filesystem glob doesn't match.
- **So the module loads from the root filesystem,** through udev (`90-zfs.rules`) or `zfs-load-module.service`,
  and reads the live `/etc/modprobe.d/zfs.conf`. An ARC cap needs a reboot, not an initramfs rebuild.

## ZFS 2.4.1

- **Import.** A pool created under 2.1 imports, because only *active* features have to be supported. media-01's
  pool did exactly this in August.
- **Do not run `zpool upgrade`.**
  - It enables every feature. `head_errlog` and `vdev_zaps_v2` go active at once, after which 2.1.x can no longer
    import the pool. That ends any rollback to the jammy root.
  - For a later upgrade, set `compatibility=` to a feature set first.
- **Send streams stay plain,** because syncoid passes no `-L/-c/-e/-w` here.
  - backup-01 runs 2.4.4-pve1.
  - offsite-nas's version is unknown.
- **The ARC default** changes from half of RAM to the larger of RAM − 1 GiB and 5/8 of RAM.
- **Renamed tools.** `arc_summary` and `arcstat` are now `zarcsummary` and `zarcstat`. The repo has no callers.

## The cloud image and cloud-init

- **What the image ships:** `linux-image-virtual`, chrony, sudo-rs, uutils, btrfs-progs, dracut, sg3-utils-udev,
  multipath-tools, and the ZFS modules for its own kernel.
- **What it doesn't ship:** `make`, zfsutils-linux, or `qemu-guest-agent`.
- **PVE's user-data** (`qemu-server` `Cloudinit.pm:171-204`) contains:
  - `hostname`, and `user: <ciuser>`;
  - `password:` and the ssh keys;
  - `chpasswd: expire: False`, and `users: [default]`;
  - `package_upgrade: true`, when `ciupgrade` is unset or 1.

  It never sets `ssh_pwauth`.
- **What cloud-init 26.1 does with it** (tag `import/26.1-0ubuntu3_26.04.1`):
  - `package_upgrade` refreshes the package sources first, then runs a dist-upgrade
    (`cc_package_update_upgrade_install.py:76-85`; `package_management/apt.py:88-89`).
  - The default user gets `sudo: ["ALL=(ALL) NOPASSWD:ALL"]`, and the groups adm, cdrom, dip, lxd and sudo
    (`config/cloud.cfg.tmpl:23, 288`).
  - With `ssh_pwauth` absent, cloud-init logs "Leaving SSH config 'PasswordAuthentication' unchanged."
    (`cc_set_passwords.py:82-85, 255`).
  - The image's own build hook already writes `PasswordAuthentication no` (livecd-rootfs 26.04.35
    `052-ssh_authentication.chroot`:6-7).
- **Other changes:**
  - `/tmp` is a tmpfs.
  - cgroup v1 is gone; jammy already used v2, so nothing changes.
  - `/etc/timezone` is no longer shipped (LP #2109511).

## Docker on resolute

- **Packages.** download.docker.com publishes `resolute`: docker-ce 29.9.2 and compose plugin 5.6.1.
- **nas-01 already runs 29.9.2 on jammy,** so Docker 29's own changes are already live there and working: the
  soft open-file limit of 1024, and nftables as opt-in.
- **What a fresh install changes is the image store.**
  - "The containerd image store uses more disk space than the legacy storage drivers for the same images. This
    is because containerd stores images in both compressed and uncompressed formats, while the legacy drivers
    stored only the uncompressed layers." It is "the default storage backend for Docker Engine 29.0 and later on
    fresh installations" (docs.docker.com/engine/storage/containerd).
  - The rule, in moby `docker-v29.9.2` `daemon/image_store_choice.go:105-152`: an explicit feature flag wins.
    Otherwise, an existing graph-driver directory under data-root, or a configured `storage-driver`, selects the
    legacy store.
  - Opting out takes `{"features": {"containerd-snapshotter": false}}` (:115-123) or
    `"storage-driver": "overlay2"` (:136-138). The docs show only `true`.
  - "The `data-root` option does not affect image and container data stored in `/var/lib/containerd`"
    (docs.docker.com/engine/daemon).

## Third-party sources

| Source | resolute support |
|---|---|
| Tailscale | publishes `resolute` (1.104.2) |
| fish PPA, mise PPA | publish resolute |
| mergerfs | 2.42.0 has `ubuntu-resolute_amd64.deb` |
| openSeaChest | v26.03.2 has one `amd64.deb` |
| SnapRAID, SnapRAID Daemon | an `_amd64.deb` on every release; no arm64 |

## Galaxy roles

- **None of them lists resolute in its metadata.** Each builds its source suite from facts, with no allowlist, so
  each should work [I]:
  - geerlingguy.docker 8.0.0
  - geerlingguy.security 3.0.2
  - oefenweb.locales
  - artis3n.tailscale 1.2.1
  - prometheus.prometheus 0.30.2
- **geerlingguy.docker 8.0.0's `docker_packages`** includes `docker-buildx-plugin`. The compose plugin comes
  from `docker_install_compose_plugin: true` (`defaults/main.yml:4-9, 30-31`).
- **geerlingguy.security:** every sshd keyword it writes is valid in OpenSSH 10.2.
