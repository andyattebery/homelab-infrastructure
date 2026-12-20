# btrfs snapshot and send/receive tools (2026-10-25)

Which tool does for btrfs what sanoid and syncoid do for ZFS here, namely policy snapshots with
pruning plus incremental send/receive to another btrfs filesystem? The data in question is the
btrfs that containers bind-mount: nas-01's `/mnt/docker`, htpc-01's data disk, and the Turing Pi
data disks once they are btrfs. The first idea was a new btrfs destination rather than a ZFS pool;
"Onto ZFS destinations" covers why that changed. This folder covers the tools only.

Researched 2026-10-25 from each project's docs, issue tracker and packages, and from forums.
Nothing was run on any host. **[I]** marks inference.

## Bottom line

**btrbk is the btrfs counterpart, but its replication needs btrfs at the receiving end.**
- It is the only mature tool that does both jobs in one config:
  - policy snapshots on the source, which it can also do alone (`btrbk snapshot`);
  - incremental send/receive over ssh, push or pull;
  - its own retention on the destination;
  - onward copies with `archive`.
- Every release the in-scope hosts run packages it, architecture-independent: Ubuntu 22.04, 24.04
  and 26.04, and Fedora 44. Debian 13 does too.
- Nothing is locked in. The backups are plain read-only subvolumes that stock `btrfs send` and
  `btrfs receive` restore, and btrfs-backup-ng can take over a btrbk setup and continue its
  incrementals.
- Its own risks:
  - a single maintainer;
  - a command-injection bug in `ssh_filter_btrbk.sh`. 0.32.7 fixes it, but so far only Fedora ships
    that version.

**Here the receiving end is ZFS.** backup-01 and offsite-nas hold only ZFS pools, and btrfs can
land on them only through another layer: a btrfs filesystem on a zvol, or btrbk's experimental raw
stream files ("Onto ZFS destinations" below). The owner judged both not worth it (2026-10-25). With
ZFS-only destinations, btrfs data keeps its local snapshots, and the off-host copy comes from a
file-level tool such as restic, reading a read-only snapshot.

**snapper + snbk** has the most active upstream, but it can't be installed where it is needed. No
Debian or Ubuntu release has snbk, and the openSUSE repo builds it for amd64 only. Its destination
either mirrors the source or keeps everything. Separate destination retention is merged, but no
release documents it.

**btrfs-backup-ng** matches sanoid+syncoid best on paper. It is pre-1.0, dates from late 2023, and
only Fedora packages it.

**Everything else** is dormant, does only half the job, or sits next to it: httm browses snapshots
for restores, and btrfsmaintenance runs scrubs. sanoid itself has shelved btrfs.

## From sanoid/syncoid to btrbk

| Here today (ZFS) | btrbk |
|---|---|
| sanoid's policy on the source: a count per period | `snapshot_preserve_min` + `snapshot_preserve`. These count time back, so `30d` means daily snapshots reaching 30 days back, not 30 snapshots |
| syncoid `--no-sync-snap --create-bookmark` (`ansible/roles/syncoid_source/defaults/main.yaml:2`) | sends the snapshots it took. btrfs has no bookmarks: the latest snapshot/backup pair is kept whatever the policy says, and every snapshot is kept while a target is unreachable |
| non-root through `zfs allow` (`ansible/roles/syncoid_source/tasks/source_dataset.yaml:4`, `ansible/roles/syncoid_destination/tasks/main.yaml:43`) | btrfs has no delegation. The choices are root, sudo or doas (`backend btrfs-progs-sudo`/`-doas`), or capability binaries (`btrfs-progs-btrbk`), with `ssh_filter_btrbk.sh` as a forced command restricting the key |
| sanoid on the destination with autosnap off and its own retention (`ansible/roles/syncoid_destination/tasks/main.yaml:59-76`) | `target_preserve_min` + `target_preserve`, applied in the same run |
| offsite as a second syncoid target (`ansible/playbook-nas-01.yaml:424-443`) or a forward from backup-01 (`ansible/playbook-backup-01.yaml:133-148`) | several `target` lines per subvolume, each with its own retention [I]; or `btrbk archive`, which copies a backup directory to a further target with `archive_preserve*` |
| a systemd oneshot per dataset that pings healthchecks through `OnSuccess=`/`OnFailure=` (`ansible/roles/syncoid_source/templates/syncoid-dataset.service.j2:4-6`) | `btrbk.service` is a oneshot. It exits non-zero on an error, on a partly failed run (10) and on a held lock (3) |
| commands run around the sync (`ansible/roles/syncoid_source/templates/syncoid-all.service.j2:7-19`) | btrbk has no hooks; the unit's `ExecStartPre=`/`ExecStopPost=` work as they do now [I] |

## The three candidates

| | btrbk | snapper + snbk | btrfs-backup-ng |
|---|---|---|---|
| Policy snapshots and pruning | yes, by time back | snapper's timeline, by count per period | yes, by time buckets and counts |
| Its own retention on the destination | yes | documented releases: mirror the source or keep all; its own policy is merged, release unconfirmed | yes, per target |
| Incremental send/receive | from the latest common parent | from the nearest snapshot on both sides | yes |
| ssh push / pull | both | push; pull only on master | push; pull not found |
| Onward copy | `archive` | several destinations from the source; no chaining [I] | several targets per volume [I] |
| Without root | sudo, doas or capability binaries | sudo wrapper on the destination; runs as root on the source | a sudoers recipe |
| Units and status | oneshot + daily timer; exit 0/1/2/3/10/255 | one hourly unit for every config, off by default; exit 0/1 | installs its own timers |
| Restore | by hand: send back, then a writable snapshot | `snbk restore` (0.13.1) | built in |
| Ubuntu 22.04 / 24.04 / 26.04 | 0.31.3 / 0.32.5 / 0.32.6 | no snbk (snapper 0.9.0–0.10.6) | none |
| Debian 13 / Fedora 44 | 0.32.6 / 0.32.7 | no snbk / 0.13.0 | none / 0.9.20 |
| arm64 | every package (noarch) | no Debian or Ubuntu build of snbk | Fedora, PyPI [I] |
| Latest release | 0.32.7, 2026-07-19; the one before, 2023-03 | 0.13.2, 2026-09-07 | 0.10.0, 2026-10-25 |
| Upstream | one maintainer, since 2015 | SUSE, active | one developer, since 2023-12, 20 stars |

## Decision: which tool

**The question:** which tool takes the snapshots and sends them to a btrfs destination: btrbk,
snapper with snbk, or btrfs-backup-ng?

**btrbk.**
- **For:**
  - One config and one run do what sanoid and syncoid split today, including retention on the
    destination (`target_preserve`) and an onward copy (`archive`). No other mature tool does all
    three.
  - Its package is architecture-independent and in every release in scope, so the arm64 Turing Pi
    nodes are covered. When btrbk pulls from a backup host, the sources need only btrfs-progs, not
    btrbk.
  - Its exit codes drop into the healthchecks hooks the syncoid units use. A held lock (3) and a
    partly failed run (10) both exit non-zero.
  - It is what people use: it dates from 2015, and it is the one tool recommended across the HN,
    Level1Techs and distro-forum threads read.
  - Nothing is locked in. The backups are plain read-only subvolumes that stock `btrfs send` and
    `btrfs receive` restore. btrfs-backup-ng documents taking over a btrbk config and continuing
    from btrbk's snapshots.
  - It fails safe. It keeps snapshots rather than break the incremental chain, aborts on a wrong
    received UUID, and exits 10 when any one backup fails.
- **Against:**
  - It has one maintainer. The last feature release was 0.32.6 (2023-03), the only release since
    is a security fix, and 18 of the 19 newest issues are open. A bug you hit is likely yours to
    work around.
  - `ssh_filter_btrbk.sh` let whoever held a key run any command (CVE-2026-62943, versions
    0.29.0–0.32.6). Fedora 44 ships the fix. As of 2026-10-25, Debian 13 and every Ubuntu release
    still ship the vulnerable script. Setups that don't use the script aren't affected.
- **Different from sanoid, but not defects:**
  - While the destination is unreachable it keeps every source snapshot, so source space grows for
    as long as the outage lasts.
  - Retention counts time back, not snapshots. The defaults never delete anything until
    `*_preserve_min` is set.
  - Restore is a manual send back, and there are no hooks.
- **True of every btrfs tool, so not counted against it:**
  - a common snapshot on both sides in place of a bookmark;
  - root for send and receive;
  - no resume of an interrupted send.

**snapper + snbk.**
- **For:**
  - It has the most active upstream: SUSE maintains it, with five releases in 2025–2026.
  - snapper's timeline keeps a count per period, hourly to yearly plus quarterly, with a minimum
    age. That is sanoid's model.
  - snbk sends snapper's own snapshots incrementally, and it has had a restore command since
    0.13.1.
- **Against:**
  - It can't be installed where it is needed:
    - Debian 13 and Ubuntu 22.04–26.04 carry snapper 0.9.0–0.10.6, which predates snbk.
    - The openSUSE repo has 0.13.2 for Debian and Ubuntu on amd64 only, so the arm64 Turing Pi
      nodes get nothing.
    - Fedora 44's 0.13.0 predates the restore command, and the fix that lets its unit run `btrfs
      receive` (CAP_MKNOD).
  - In every documented release the destination either mirrors the source's snapshots or keeps
    everything. Separate destination retention was merged on 2026-09-07, and no man page documents
    it. Pull exists only on master.
  - One hourly unit runs every backup config. It has no `OnSuccess=` or `OnFailure=`, and its exit
    code is only ever 0 or 1.
  - The destination needs root, or a sudo wrapper with wildcard rules for receive and delete.

**btrfs-backup-ng.**
- **For:**
  - On paper it is the closest match to sanoid+syncoid:
    - time-bucket and count retention, set separately for the source and for each target;
    - ssh push and raw targets;
    - systemd timers it installs itself;
    - a sudoers recipe limited to btrfs;
    - import of an existing btrbk config.
  - It is actively developed.
- **Against:**
  - It is pre-1.0 with 20 stars, dates from 2023-12, and had nine releases in the eight days to
    2026-10-25. It has no track record, and its config is still changing.
  - Only Fedora packages it, so the Ubuntu hosts would install it from PyPI [I].
  - Pull isn't in the part of its README that was read.

**Recommendation: btrbk.**
- Of the three, only btrbk is mature, installable on every host in scope, and does the snapshots,
  the destination's retention and the onward copy in one tool.
- Until Debian and Ubuntu ship 0.32.7, take `ssh_filter_btrbk.sh` from 0.32.7 wherever it guards a
  key. The advisory also lists pull mode, where the backup host fetches, as a mitigation.
- snbk loses on availability, not on design. There is nothing to install on the arm64 nodes, and
  no release documents destination retention.
- btrbk's send/receive needs a btrfs destination, and the destinations here are ZFS (see "Onto ZFS
  destinations"). It can still run the snapshot policy on its own with `btrbk snapshot`.

**What would change it:**
- A btrfs destination, such as new disks formatted btrfs. Then btrbk's send/receive could make the
  off-host copy in place of a file-level tool.
- snbk shipping separate destination retention in a release, and snapper ≥ 0.13 with snbk reaching
  Debian and Ubuntu on arm64. Then snapper + snbk would win on its more active upstream and its
  sanoid-style counts.
- btrfs-backup-ng reaching 1.0, with Debian and Ubuntu packages and some users on record.
- btrbk leaving a future security issue unfixed.

## Onto ZFS destinations

btrfs send/receive needs a btrfs filesystem at the receiving end, and backup-01 and offsite-nas
hold only ZFS pools. There are two ways to land btrfs backups on them, and each adds a layer:

- **btrfs on a zvol.** btrbk receives into a btrfs filesystem made on a sparse zvol in backup-01's
  pool. syncoid can carry the zvol offsite, because it replicates volumes as well as filesystems:
  it lists children with `-t filesystem,volume`.
  - **Freezing:** device-mapper freezes a filesystem when it snapshots (fsfreeze(8)), but a ZFS
    snapshot doesn't freeze the btrfs inside the zvol [I]. sanoid's `pre_snapshot_script` and
    `post_snapshot_script` could run `fsfreeze -f` and `fsfreeze -u`, which work on btrfs.
  - **A failed pre script:** sanoid skips the snapshot only if `no_inconsistent_snapshot` is set;
    unset, it takes the snapshot anyway [I: from the README's wording]. `script_timeout` defaults
    to 5 s.
  - **History is stored twice:** once in btrbk's retention inside btrfs, and again because each
    zvol snapshot holds every block btrfs has freed since it was taken [I].
  - **Write amplification:** two copy-on-write layers add to it [I].
- **btrbk raw targets.** Send streams are written as files into a ZFS dataset, which syncoid can
  carry offsite. Raw targets are experimental and can't rotate incremental chains. Since 0.32.6,
  old backups are no longer deleted (#651).

**The owner's verdict (2026-10-25):** both add complexity that sanoid and syncoid don't have on
ZFS. With ZFS-only destinations, a file-level tool such as restic is the simpler off-host copy.
The volume disks still need a filesystem with snapshots, for a dataset per container and a
snapshot when a container gets a new image.

Sources:
- [sanoid README](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/README.md), "Sanoid
  script hooks"
- [sanoid.defaults.conf](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/sanoid.defaults.conf)
- [syncoid](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/syncoid)
- [fsfreeze(8)](https://man7.org/linux/man-pages/man8/fsfreeze.8.html)
- raw targets: [btrbk.md](btrbk.md)

## Ruled out

- **sanoid/syncoid:** ZFS only. Its btrfs plans are "shelved unless and until btrfs becomes
  reliable".
- **btrfs-sxbackup and btrfs-backup (bob1de):** the right shape (push and pull, separate
  retention), but neither has had a release since 2017 and 2018 respectively.
- **btrfs-backup (d-e-s-o, Rust):** active, but it has 15 stars, purges by age only, and is on
  crates.io only.
- **snapintime, just-backup-btrfs, snazzer and incrbtrfs:** tiny, local-only
  (just-backup-btrfs) or abandoned.
- **Senders without a snapshot policy** (buttersink, btrsync, btrfs-sync, snap-sync, dsnap-sync):
  dormant or slow, and each needs a second tool to take the snapshots.
- **Local snapshots only** (yabsnap; Timeshift, which also needs an Ubuntu-type `@`/`@home` layout;
  btrfs-auto-snapshot; btrfs-snap).
- **snapborg:** it sends to borg, not to btrfs.
- **snapper for the snapshots plus btrbk for sending:** the two can't share snapshots, so every
  source would carry two sets.
- **Complements, not alternatives:**
  - httm finds a file's versions across snapshots. Debian, Ubuntu and Fedora don't package it.
  - btrfsmaintenance schedules scrub and balance, and is packaged everywhere.

## Not covered

The owner asked for tool research only (2026-10-25). It does not cover:
- which file-level tool makes the off-host copy (restic or another), and how;
- how each host's data is split into subvolumes. btrbk snapshots subvolumes below the top level;
  see [btrbk.md](btrbk.md), "Pitfalls";
- any deployment.

## Open

- **Does snapper 0.13.2 include separate destination retention (#1179)?** It was merged the day
  0.13.2 was published, and no man page documents it. Reading the v0.13.2 source for
  `retention-policy` would settle it.
- **When will Debian and Ubuntu ship btrbk 0.32.7?** Ubuntu marks CVE-2026-62943 "Needs
  evaluation" on every release, and Debian has marked trixie `no-dsa`.
- **What send protocol 2 requires.** btrbk's man page says btrfs-progs ≥ 5.19. btrfs-send's own
  docs say 6.0 on both ends and Linux 6.0 on the sender, and they are the authority [I].
- **Whether btrfs-backup-ng can pull.** It isn't in the part of its README that was read.
- **No Reddit or Arch Wiki evidence.** Both refused automated fetches.

## Files

| File | What's in it |
|---|---|
| [btrbk.md](btrbk.md) | status, retention syntax, push/pull and incrementals, archive and raw targets, commands and exit codes, privileges and the `ssh_filter_btrbk.sh` CVE, restore, pitfalls, packaging, Ansible roles |
| [snapper-snbk.md](snapper-snbk.md) | snapper's timeline policy and quota groups; snbk's config, modes, parent choice, destination retention and units; pitfalls; packaging |
| [other-tools.md](other-tools.md) | sanoid's position on btrfs, every other tool found with its status, what people use, the failure modes all tools share |
