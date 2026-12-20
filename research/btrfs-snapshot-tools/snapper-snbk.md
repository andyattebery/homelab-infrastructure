# snapper and snbk

Researched 2026-10-25. Sources:
- snapper's man pages (snapper(8), snapper-configs(5), snbk(8), snapper-backup-configs(5)) at the
  v0.13.0 and v0.13.2 tags and on master;
- its changelog;
- the project blog, read from the `gh-pages` branch because snapper.io's certificate doesn't match
  the site;
- GitHub issues and PRs;
- the package trackers.

Nothing was run. **[I]** marks inference.

## Status

- **Latest release: 0.13.2**, published on GitHub 2026-09-07. Its changelog entry is dated
  2026-06-16. The releases before it:

  | Release | Date |
  |---|---|
  | 0.13.1 | 2026-04-22 |
  | 0.13.0 | 2025-09-09 |
  | 0.12.2 | 2025-04-22 |
  | 0.12.1 | 2025-01-10 |
  | 0.12.0 | 2024-11-11 |

- **Active:** master has 57 commits since 0.13.2.
  - Arvin Schnell (SUSE) writes most of it.
  - One other contributor has written most of the recent snbk work. The changelog credits
    Cheng-Ling Lai with restore and snapper-sync, and most 2026 snbk PRs, retention and ssh-pull
    among them, are by `jameslai-dev` [I: probably the same person].
- **snbk** arrived in 0.12.0, in a `snapper-backup` subpackage. Nothing in its docs marks it
  experimental.

## snapper's snapshot policy (the sanoid half)

- **Timeline:** snapshots are taken hourly (`snapper-timeline.timer`). Cleanup keeps "the youngest"
  N of the first snapshots of each period:

  | Key | Period | Default |
  |---|---|---|
  | `TIMELINE_LIMIT_HOURLY` | hour | 10 |
  | `TIMELINE_LIMIT_DAILY` | day | 10 |
  | `TIMELINE_LIMIT_WEEKLY` | week | 0 |
  | `TIMELINE_LIMIT_MONTHLY` | month | 10 |
  | `TIMELINE_LIMIT_QUARTERLY` (0.11.0) | quarter | 0 |
  | `TIMELINE_LIMIT_YEARLY` | year | 10 |

  Each limit can be a range, such as `10-20`.
- **Other cleanup:** number cleanup (`NUMBER_LIMIT`, default 50) and empty-pre-post cleanup. Each
  algorithm has a minimum age, default 3600 s.
- **Retention is by count, as in sanoid** [I].
- **Space-aware cleanup** (`SPACE_LIMIT`, `FREE_LIMIT`) needs btrfs quota groups.
  - btrfs's own docs say qgroups "can cause a system hang", and "The qgroup mode is considered not
    recommended for daily usage".
  - An openSUSE user reported (2026-08) that hourly qgroup rescans stalled their desktop after the
    cleanup timer moved from daily to hourly.
- **Location:** snapshots live in `<subvolume>/.snapshots/<N>/snapshot`, next to an `info.xml`. A
  nested subvolume is left out and needs its own config [I].
- **Non-root use:** `ALLOW_USERS` and `ALLOW_GROUPS` grant access through snapperd over DBus.
- **Plugins:** scripts in `/usr/lib/snapper/plugins` run around snapshot create, modify and delete.
- **Restore:**
  - `undochange` reverts files between two snapshots.
  - `rollback` switches the default subvolume, and works for the root filesystem only.
  - For other subvolumes there is only a workaround (blog, 2025-05-16).

## snbk (the syncoid half)

- **What it does:** it "transfers and deletes backup snapshots on local and remote btrfs
  filesystems". It sends snapper's existing read-only snapshots and creates none of its own.
- **Config:** one JSON file per backup config in `/etc/snapper/backup-configs/`. A snapper config
  can have several. The keys at 0.13.2:
  - `config`, `source-path`, `target-path`, `automatic`;
  - `target-mode`: `local` or `ssh-push`;
  - `ssh-host`, `ssh-port`, `ssh-user`, `ssh-identity`;
  - `send-compressed-data`, `send-options`, `receive-options`. By default snbk adds `--proto` and
    `--compressed-data` when both ends support them;
  - `target-*-bin`: binary paths, which can point at wrapper scripts.
- **Pull** (`ssh-pull`) was merged on 2026-10-21 (#1206). It is in no release.
- **Incrementals:** since #1080 (2026-01), the send parent is the nearest snapshot present on both
  sides. The search is breadth-first: parents before siblings, newer siblings first. What happens
  when no such snapshot exists isn't documented; [I] presumably a full send.
- **Destination retention:**
  - "The intention is to have the same snapshots on the target as on the source" (maintainer,
    #1105, 2026-03).
  - `transfer-and-delete` mirrors the source; `transfer` alone keeps everything.
  - A `retention-policy`/`retention-config` taking snapper's own cleanup keys was merged on
    2026-09-07 (#1179), the day 0.13.2 was published. No man page documents it, at the tag or on
    master, so whether 0.13.2 includes it is unconfirmed.
- **Commands:** `list-configs`, `list`, `transfer [n]`, `restore [n]` (0.13.1), `delete [n]`,
  `transfer-and-delete`, `visualize` (0.13.1). Output can be `--machine-readable csv|json`. The
  exit code is 0 on success and 1 on error.
- **Units:**
  - `snapper-backup.timer` (hourly) starts `snapper-backup.service`.
  - The service is `Type=simple` and runs `snbk --verbose --automatic transfer-and-delete`, which
    covers every backup config with `"automatic": true`.
  - Neither unit is enabled by default, and the service has no `OnSuccess=` or `OnFailure=`.
- **On the destination:**
  - "Since the target-mode ssh-push needs root permissions on the target … it is recommended to
    use a dedicated machine or container as a target."
  - Without root login (0.12.2+, blog 2025-04-28), the setup is:
    - an ssh user, with `target-btrfs-bin` pointing at a wrapper script;
    - sudoers NOPASSWD rules for `btrfs subvolume list *`, `show *`, `delete *` and
      `btrfs receive *`.
  - snapper itself isn't needed there [I: there is no `target-snapper-bin` key].

## Pitfalls

- **The timer has to be enabled by hand.** Until then, `"automatic": true` does nothing (Fedora
  Discussion, 2026-08).
- **Before 0.13.1, the unit lacked CAP_MKNOD.** `btrfs receive` failed with "mknod … Operation not
  permitted" and left invalid snapshots that broke later runs (#1067).
- **Before 0.13.1, two smaller problems:** one ssh session was opened per snapshot (#1087), and
  binary paths were wrong on Debian (#1027).
- **Invalid destination snapshots are deleted.** When snbk considers one invalid (a wrong received
  UUID, or read-write), it deletes the snapshot and sends it again. One user lost old migrated
  snapshots that way (#1105).
- **"parent subvol is not reachable from inside the root subvol"** on a destination populated by
  hand. The issue was closed as not planned (#1096).

## Packaging

| Release | snapper | snbk |
|---|---|---|
| Ubuntu 22.04 jammy | 0.9.0-1 | no |
| Ubuntu 24.04 noble | 0.10.6-1.1build1 | no |
| Ubuntu 26.04 resolute | 0.10.6-1.3, arm64 too | no |
| Debian 13 trixie | 0.10.6-1.2 | no |
| Fedora 44 | 0.13.0-3 | yes, `snapper-backup`, without the 0.13.1 fixes or restore [I] |
| openSUSE OBS `filesystems:snapper` | 0.13.2 | yes, `snapper-backup`; Debian and Ubuntu builds are **amd64 only** |

The repo's `snapper_install` role installs from that OBS repo, and its README already records the
amd64-only limit (`ansible/roles/snapper_install/README.md`, "amd64 only").

## snapper with btrbk

The two can't share snapshots:
- snapper's maintainer says btrbk "cannot use the snapshots created by snapper", so running both
  means two sets of snapshots (#924, 2024).
- btrbk's maintainer says "btrbk relies on its own naming scheme, and most probably cannot backup
  snapshots from snapper" (btrbk#456).

## Sources

- **Releases:** [releases](https://github.com/openSUSE/snapper/releases),
  [tags](https://github.com/openSUSE/snapper/tags),
  [changelog](https://raw.githubusercontent.com/openSUSE/snapper/master/package/snapper.changes)
- **Man pages:**
  - snbk: [master](https://raw.githubusercontent.com/openSUSE/snapper/master/doc/snbk.xml.in),
    [v0.13.0](https://raw.githubusercontent.com/openSUSE/snapper/v0.13.0/doc/snbk.xml.in)
  - backup configs: [v0.13.2](https://raw.githubusercontent.com/openSUSE/snapper/v0.13.2/doc/snapper-backup-configs.xml.in),
    [master](https://raw.githubusercontent.com/openSUSE/snapper/master/doc/snapper-backup-configs.xml.in)
  - [snapper(8)](https://raw.githubusercontent.com/openSUSE/snapper/master/doc/snapper.xml.in)
  - [snapper-configs(5)](https://raw.githubusercontent.com/openSUSE/snapper/master/doc/snapper-configs.xml.in)
- **Units:** [backup.service](https://raw.githubusercontent.com/openSUSE/snapper/master/data/backup.service),
  [backup.timer](https://raw.githubusercontent.com/openSUSE/snapper/master/data/backup.timer),
  [spec](https://raw.githubusercontent.com/openSUSE/snapper/master/snapper.spec.in)
- **Blog:**
  - [snbk (2024-11-11)](https://raw.githubusercontent.com/openSUSE/snapper/gh-pages/_posts/2024-11-11-snbk.md)
  - [snbk with sudo (2025-04-28)](https://raw.githubusercontent.com/openSUSE/snapper/gh-pages/_posts/2025-04-28-snbk-sudo.md)
  - [rollback of any subvolume (2025-05-16)](https://raw.githubusercontent.com/openSUSE/snapper/gh-pages/_posts/2025-05-16-rollback-any.md)
- **Issues and PRs:** `https://github.com/openSUSE/snapper/issues/<n>` for #924, #1027, #1067,
  #1080, #1087, #1096, #1105, #1179 and #1206; [btrbk#456](https://github.com/digint/btrbk/issues/456)
- **Quotas:** [btrfs-quota](https://btrfs.readthedocs.io/en/latest/btrfs-quota.html),
  [openSUSE forum, 2026-08](https://forums.opensuse.org/t/after-updating-to-opensuse-16-0-snapper-triggers-an-hourly-btrfs-qgroup-rescan-that-severly-slows-down-my-system/195669)
- **Users:** [Fedora Discussion, 2026-08](https://discussion.fedoraproject.org/t/how-i-use-snbk-for-automated-snapper-backups-with-btrfs-send-receive/198841)
- **Packages:**
  - [Debian](https://packages.debian.org/trixie/snapper)
  - [Launchpad](https://launchpad.net/ubuntu/+source/snapper),
    [resolute arm64](https://launchpad.net/ubuntu/resolute/arm64/snapper)
  - [Fedora snapper](https://packages.fedoraproject.org/pkgs/snapper/snapper/),
    [Fedora 44 snapper-backup](https://packages.fedoraproject.org/pkgs/snapper/snapper-backup/fedora-44.html)
  - [OBS repositories](https://build.opensuse.org/project/repositories/filesystems:snapper),
    [OBS downloads](https://download.opensuse.org/repositories/filesystems:/snapper/)
