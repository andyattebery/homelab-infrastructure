# Other btrfs snapshot and replication tools, and what people use

Researched 2026-10-25. Sources:
- each project's README, releases and repository metadata (GitHub API, PyPI, crates.io, GitLab);
- Repology, for packaging;
- HN, Level1Techs and distro forums.

**Reddit and the Arch Wiki could not be read**, because both refuse automated fetches, so there is
no Reddit evidence here. Forum sources carry their dates. **[I]** marks inference.

## Does sanoid/syncoid do btrfs?

No. The repo's description: "(Btrfs support plans are shelved unless and until btrfs becomes
reliable.)" Its issues hold no request for btrfs support. An AI-generated gist (2025-05) claims
that sanoid brings ZFS-style automation to btrfs. sanoid's own description contradicts it.

## The tools

Status is as of 2026-10-25 [I]:
- active: a commit within about 6 months;
- dormant: none for more than 18 months;
- abandoned: none for about 5 years.

Activity is GitHub's `pushed_at`, which counts pushes to any branch.

### Both halves: snapshots, pruning and send/receive

| Tool | What it does | Latest | Status | Packaged |
|---|---|---|---|---|
| **btrfs-backup-ng** (berrym, Python) | time-bucket and count retention, set separately for the source and each target; ssh push; raw targets; installs systemd timers; a sudoers recipe; imports btrbk configs and snapper snapshots. Pull not found in the README read | 0.10.0, 2026-10-25 (nine releases in eight days) | active, "pre-1.0", 20 stars | Fedora (44: 0.9.20), COPR, PyPI |
| **btrfs-backup** (bob1de, Python) | a snapshot per run; count-only retention on each side; push and pull over ssh; no scheduler or locking | 0.3.1, 2018 | dormant (last push 2021) | PyPI, Void, AUR |
| **btrfs-backup** (d-e-s-o, Rust; unrelated) | snapshots only when there is new data; `purge --keep-for` by age, per destination; `--remote-command` (e.g. ssh) | 0.2.6, 2026-09-27 | active, 15 stars | crates.io |
| **btrfs-sxbackup** (Python) | push and pull over ssh; separate source and destination retention; cron | 0.6.11, 2017 | dormant (last push 2021) | Fedora, EPEL 8, AUR |
| **snazzer** (sh + Perl) | snapshots with checksums and GPG signatures; hourly/daily/monthly/yearly pruning; ssh transport | — | abandoned (2017) | — |
| **dsnap-sync** (sh) | built on snapper; pushes over ssh; creates a snapper config on the target for its own retention; tape support (work in progress) | 0.6.10, 2025-08 | slow | a PKGBUILD in the repo |
| **snapintime** (Python ≥ 3.14) | snapshots, tiered culling, send/receive to a remote btrfs | 3.1.3, 2026-09-20 | active, 8 stars | PyPI |
| **just-backup-btrfs** (PHP) | dated snapshots with hourly/daily/monthly/yearly retention; `send -p` to a second local disk with its own retention; no ssh | — | low activity (2025-05) | — |
| **incrbtrfs** (Go) | snapshots plus send/receive over ssh (README not read) | — | dormant (2021) | — |

### Senders only: they replicate snapshots that already exist

| Tool | What it does | Status |
|---|---|---|
| **buttersink** (Python) | syncs two sets of read-only snapshots; either end can be `ssh://` or `s3://`; must be installed on the remote; needs root | abandoned (0.6.9, 2018) |
| **btrsync** (Python) | replicates subvolumes, keeping their CoW relationships, locally or over ssh | minimal (0.3, 2023; two commits in 2026) |
| **btrfs-sync** (sh) | pushes over ssh with `--keep N`; pairs with btrfs-snp for the snapshots | dormant (2022; btrfs-snp 2020) |
| **snap-sync** (sh) | sends snapper snapshots to an external disk, or pushes over ssh with `--sudo`; prunes nothing on the target | dormant (0.7, 2021) |
| **cvnsnapper-toolbox** | replicates snapper snapshots with their metadata | abandoned (2020) |

### Snapshots only: no send/receive

- **yabsnap** (Python, for Arch):
  - hourly to yearly keep counts, pacman hooks, rollback scripts and an rsync mode;
  - 2.4.5 (2026-10-19), active, packaged in AUR only.
- **Timeshift** (Vala):
  - btrfs mode needs an Ubuntu-type `@`/`@home` layout: "Other layouts are not supported";
  - "It is NOT a backup tool and is not meant to protect user data";
  - 26.09.0 (2026-09-21), packaged in Debian, Ubuntu and Fedora.
- **btrfs-auto-snapshot** (bash):
  - zfs-auto-snapshot's model applied to btrfs, run from cron;
  - packaged in nixpkgs only; last push 2026-06.
- **btrfs-snap:**
  - count-based purging, run from cron;
  - 1.7.3 (2017), packaged in nixpkgs only.

### Next to the job, not doing it

- **httm** (Rust):
  - browses and restores file versions from ZFS, btrfs or nilfs2 snapshots, Time Machine-style;
  - 0.51.1 (2026-10-25);
  - not in Debian, Ubuntu or Fedora; available from AUR, nixpkgs, Homebrew, an upstream PPA and
    upstream .deb and .rpm builds.
- **snapborg:**
  - moves snapper snapshots into borg repositories, not over btrfs send;
  - its README says "0.2-alpha … needs to be tested".
- **Btrfs Assistant:** a Qt GUI over snapper and btrfsmaintenance, with no send/receive.
- **btrfsmaintenance** (kdave):
  - scheduled scrub, balance, trim and defrag;
  - 0.5.2 (2024-07), packaged in Debian 11+, Ubuntu 20.04+, Fedora and openSUSE.
- **Also found:**
  - grub-btrfs: boot entries for snapshots;
  - snap-pac: pacman hooks for snapper;
  - ButterManager: a GUI;
  - btrfsd: a maintenance daemon.

## What people use

- **btrbk, overwhelmingly**, for scheduled snapshots plus incremental send/receive to another
  machine.
  - HN has 56 comments mentioning it (2014–2026).
  - An Arch forum post (2020): "I believe the consensus among BTRFS users is that btrbk is the
    superior tool".
  - None of the other tools above came up as a recommendation in the threads read.
- **Local snapshots plus a separate sender** is the common split:
  - snapper, Timeshift or yabsnap for the policy;
  - btrbk, snbk or snap-sync to send.
  - One user (2023): "snapper does the snapshots, btrbk can send them". The two keep separate
    snapshot sets, though ([snapper-snbk.md](snapper-snbk.md)).
- **borg or restic** alongside btrbk, for encrypted or non-btrfs offsite copies (HN 2024,
  EndeavourOS 2023).

## Failure modes every tool shares

These come from btrfs, so switching tools doesn't avoid them [I].

- **Making a received subvolume read-write.**
  - It breaks the `received_uuid` link that later incrementals depend on (btrfs-subvolume(8);
    btrbk#91).
  - To restore, take a snapshot instead.
- **No common parent means a full send.**
  - `btrfs send -p` needs the parent read-only on both sides.
  - Clone sources must be "exactly in the same state on both sides" (btrfs-send(8)).
  - Snapshots are independent of each other, so deleting any of them is safe; only the common one
    matters (EndeavourOS, 2023).
- **Quota groups.**
  - They "can slow down transaction commits and lead to unacceptable latencies, especially in cases
    where snapshots scale up" (btrfs docs).
  - Timeshift froze until qgroups were turned off (Manjaro, 2020–2022).
  - "With 180 snapshots, my system would freeze for 10-20 seconds constantly", with snapper and
    quotas (Omarchy #4403, 2026).
- **Snapshot buildup.**
  - Snapshots have filled filesystems (HN 2024).
  - One user caps them at 300 with btrbk (HN 2023).
- **No resume.**
  - An interrupted send starts over: btrbk "won't resume a single transfer".
  - For a large first send, people use mbuffer, or send to a file and copy that with
    `rsync --partial` (Level1Techs, 2024).
- **Crash consistency.**
  - A snapshot holds what a power cut would leave.
  - A Level1Techs thread (2025) advises dumping or stopping databases before snapshotting.

## Sources

- **sanoid:**
  - [repo](https://github.com/jimsalterjrs/sanoid)
  - [issue search for btrfs](https://api.github.com/search/issues?q=repo:jimsalterjrs/sanoid+btrfs&per_page=50)
  - [the AI-generated gist](https://gist.github.com/danielrosehill/7fe85e29070a7a9fa0efed15e2fa2ba3)
- **Both halves:**
  - btrfs-backup-ng: [repo](https://github.com/berrym/btrfs-backup-ng),
    [README](https://raw.githubusercontent.com/berrym/btrfs-backup-ng/master/README.md),
    [releases](https://github.com/berrym/btrfs-backup-ng/releases.atom),
    [Repology](https://repology.org/project/btrfs-backup-ng/versions)
  - [btrfs-backup (bob1de)](https://github.com/bob1de/btrfs-backup) and its
    [PyPI](https://pypi.org/pypi/btrfs-backup/json)
  - [btrfs-backup (d-e-s-o)](https://github.com/d-e-s-o/btrfs-backup) and its
    [crate](https://crates.io/api/v1/crates/btrfs-backup)
  - [btrfs-sxbackup](https://github.com/masc3d/btrfs-sxbackup) and its
    [Repology](https://repology.org/project/btrfs-sxbackup/versions)
  - [snazzer](https://github.com/csirac2/snazzer), [dsnap-sync](https://github.com/rzerres/dsnap-sync),
    [snapintime](https://snap-in-time.readthedocs.io/en/latest/),
    [just-backup-btrfs](https://github.com/nazar-pc/just-backup-btrfs),
    [incrbtrfs](https://github.com/drewkett/incrbtrfs)
- **Senders:** [buttersink](https://github.com/AmesCornish/buttersink),
  [btrsync](https://github.com/andreittr/btrsync), [btrfs-sync](https://github.com/nachoparker/btrfs-sync),
  [snap-sync](https://github.com/baodrate/snap-sync),
  [cvnsnapper-toolbox](https://github.com/canvon/cvnsnapper-toolbox)
- **Snapshots only:**
  - [yabsnap](https://github.com/hirak99/yabsnap)
  - Timeshift: [README](https://raw.githubusercontent.com/linuxmint/timeshift/master/README.md),
    [Repology](https://repology.org/project/timeshift/versions)
  - [btrfs-auto-snapshot](https://github.com/hunleyd/btrfs-auto-snapshot),
    [btrfs-snap](https://github.com/jf647/btrfs-snap)
- **Adjacent:**
  - httm: [repo](https://github.com/kimono-koans/httm), [Repology](https://repology.org/project/httm/versions)
  - [snapborg](https://github.com/enzingerm/snapborg)
  - [Btrfs Assistant](https://gitlab.com/btrfs-assistant/btrfs-assistant)
  - btrfsmaintenance: [repo](https://github.com/kdave/btrfsmaintenance),
    [Repology](https://repology.org/project/btrfsmaintenance/versions)
- **Community:**
  - [HN comments on btrbk](https://hn.algolia.com/api/v1/search?query=btrbk&tags=comment&hitsPerPage=40)
  - [Arch BBS, 2020](https://bbs.archlinux.org/viewtopic.php?id=261637)
  - [bees#262, 2023](https://github.com/Zygo/bees/issues/262)
  - [HN, 2024: btrbk plus borg](https://news.ycombinator.com/item?id=41712074)
  - [EndeavourOS, 2023](https://forum.endeavouros.com/t/some-questions-about-btrbk-backup-options-and-restoring/41864)
  - [Level1Techs, 2024](https://forum.level1techs.com/t/what-is-most-reliable-way-to-do-btrfs-send-receive-over-network/219514)
  - [Level1Techs, 2025](https://forum.level1techs.com/t/btrfss-send-receive-vs-borg-and-similar-software-for-backups/232617)
- **Failure modes:**
  - [btrfs-subvolume(8)](https://btrfs.readthedocs.io/en/latest/btrfs-subvolume.html),
    [btrfs-send(8)](https://btrfs.readthedocs.io/en/latest/btrfs-send.html),
    [Qgroups](https://btrfs.readthedocs.io/en/latest/Qgroups.html)
  - [btrbk#91](https://github.com/digint/btrbk/issues/91)
  - [Manjaro](https://forum.manjaro.org/t/freeze-issues-with-btrfs-and-timeshift/22005)
  - [Omarchy #4403](https://github.com/omacom/omarchy/issues/4403)
  - HN [2024](https://news.ycombinator.com/item?id=40369561) and [2023](https://news.ycombinator.com/item?id=36695546)
