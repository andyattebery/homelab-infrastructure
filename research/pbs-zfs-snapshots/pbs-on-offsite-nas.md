# Proxmox Backup Server on offsite-nas: what it takes (2026-12-20)

This is Option 2 of [README.md](README.md): offsite-nas runs PBS and pulls backup-01's datastore,
instead of receiving it through syncoid. It is the starting point for that plan, not the plan.

Researched 2026-12-20 from the PBS 4.2.15 docs, both hosts, and this repo. **[I]** marks inference. Answers
dated 2026-12-21 come from PBS's source at 4.2.16-2 and both hosts.

**Since 2026-12-24 offsite-nas runs PBS 4.2.16 on Debian 13,** on a new board (N5095, 16 GB DDR4, 12 SATA
ports), with the same pool and no datastore yet. "The OS" and "The hardware against PBS's guidance" describe
the machine before that.

## Requirements

- The offsite copy keeps a history of its own, without ZFS snapshots of the datastore.
- offsite-nas keeps sleeping between nights, and shutdown_tracker still powers it off.
- nas-01's replicas and offsite-homeassistant's share on offsite-nas keep working as they do now.
- Packages come from a repository that the host's own apt reads.

## The OS

- **PBS 4.x runs on Debian 13.** backup-01 runs 4.2.15 on Debian 13. The docs: "The server part can
  either be installed with a graphical installer or on top of Debian from the provided package
  repository." Ubuntu isn't offered for the server.
- **offsite-nas runs Ubuntu 22.04.5.** Its standard support ends in May 2027, so the OS has to change
  by then regardless.
- **The reinstall is remote.**
  - offsite-pikvm gives the console, and can present an installer image as a USB drive [I: PiKVM's
    mass-storage feature, not checked on this unit].
  - The root disk is a 64 GB mSATA over USB, and the docs ask for "32 GiB, or more".
- **The pool comes across.**
  - `backups` imported on ZFS 2.4.4 on 2026-12-24, without `zpool upgrade`.
  - Leave `zpool upgrade` for later, so the pool still imports on the old OS if the reinstall has to
    be undone [I].
- **The roles carry over.** backup-01 already runs most of offsite-nas's roles on Debian 13:
  configure_server, backup_destination, zfs_exporter, samba, and the Tailscale role.

## The hardware against PBS's guidance

| | PBS's guidance | offsite-nas |
|---|---|---|
| CPU | "Modern AMD or Intel 64-bit based CPU, with at least 4 cores" | Celeron J3455, 4 cores |
| RAM | "minimum 4 GiB for the OS, filesystem cache and Proxmox Backup Server daemons. Add at least another GiB per TiB storage space." | 16 GB DDR3, the board's maximum. Counting the 4.7 TiB datastore, the rule asks for about 9 GiB; counting the whole 14.5 TiB pool, about 18.5 GiB [I: the docs don't say which] |
| Disks | "If HDDs are used: Using a metadata cache is highly recommended, for example, add a ZFS special device mirror." | Four 8 TB HDDs in two mirrors, no special device. The board has no free SATA port for one [I] |

- **backup-01 manages without a special device too:** its pool is two mirrors and nothing else. Its
  GC takes 37 minutes for 2.33M chunks.
- **offsite-nas's GC would be slower** [I: a weaker CPU and less cache]. Weekly GC is enough there.

## Turning the replica into the datastore

- **The replica is backup-01's datastore, about a day behind.** The 04:00 run sends the snapshot taken at 18:00 the evening before,
  and backup-01 backs up the guests between 00:00 and 01:24. sanoid names snapshots in UTC, so the 18:00 one
  is called `autosnap_<next day>_00:00:…_daily`. A pull after 01:24 would bring the same night's backups.
- **PBS can adopt it.** `proxmox-backup-manager datastore create <name> <path>` takes
  `--reuse-datastore`, "Re-use existing datastore directory."
- **The first pull is small.** It should transfer only what is newer than the replica [I]. The docs
  show a sync reporting "sync job found no new data to pull", but don't say how it skips chunks it
  already has.
- **Most groups would be refused at first** (2026-12-21). A sync job only writes to groups that its own user
  owns, and the 16 groups had four different owners. They need one owner before the first pull (API path
  `change-owner`).
- **The chunk files keep their owner** [I]. They belong to `backup`, uid 34 on Debian, and
  `zfs receive` keeps numeric owners.
- **The replica's chunks sit in 128 KiB blocks,** because syncoid sent without `-L`
  (space-findings.md). PBS reads them like any other file. Chunks it writes later get the dataset's
  1 MiB records [I].
- **The order matters:**
  1. Stop backup-01's syncoid job for `backups/pbs` first. A later `zfs receive -F` would roll back
     whatever PBS had written.
  2. Create the datastore with `--reuse-datastore`, give every group the sync job's owner, add backup-01 as a
     remote, and pull.
  3. Set offsite-nas's own prune job and GC.
  4. On offsite-nas, set the `[backups/pbs]` counts to 0 for one sanoid run, so sanoid destroys the
     old snapshots, then remove the section.
  5. On backup-01, set autosnap off and the counts to 0 for `backups/pbs`, for the same reason.

## Pull, not push

- **Pull is PBS's default:** "sync-direction pull|push (default=pull)".
- **With pull, offsite-nas holds the credentials.** It holds a user on backup-01 that can read the
  datastore: "A sync job can only sync backup groups that the configured remote's user/API token can
  read." backup-01 holds nothing that can write to offsite-nas's PBS.
- **The remote's certificate needs an answer** (2026-12-21). backup-01's doesn't cover its tailnet name, and a
  pinned fingerprint would break at each renewal.
- **A pull checks each unencrypted chunk's digest** before it writes the chunk (2026-12-21).
- **`remove-vanished` stays off** ("default=false"). Whatever backup-01 prunes or loses stays offsite
  until offsite-nas's own prune removes it.
- **Push would keep today's shape,** with backup-01 driving the night. But it gives backup-01 write
  access, and the docs warn that push jobs "are not identical in behaviour because of the limited
  access to the target datastore via the remote servers API."

## Running it in offsite-nas's night

- **Today:** nas-01's 03:00 job wakes offsite-nas. backup-01's 04:00 job wakes it too, then runs
  syncoid. Each source signals shutdown_tracker when it is done.
- **With pull:**
  - backup-01's 04:00 job keeps the wake command, so offsite-nas still wakes when nas-01's job doesn't run. It
    also keeps the syncoid copy of `backups/restic`, the Mac's backups, which it sends since 2026-12-25.
  - A oneshot unit on offsite-nas runs after `proxmox-backup-proxy`: the pull, then prune and GC, then
    shutdown_tracker's completion signal for the `backup-01` source, made locally. The pull is a sync job
    without a schedule, started with `sync-job run`, which waits for its task and fails when the task fails
    (2026-12-21). The signal also has to wait for backup-01's copy of `backups/restic`.
  - The `backup-01` busy check becomes the pull's process or PBS's running tasks, instead of
    `zfs [r]eceive`.
  - A job with a schedule would be harder to fit around the poweroff: PBS starts the ones it missed within a
    minute of booting (2026-12-21).
- **Verify weekly, new snapshots only.** Re-verifying everything every 30 days, as backup-01 does,
  reads the whole 4.7 TB each month [I: several hours on these disks].

## The ZFS delegation

- **Today it covers all of `backups`,** `backups/pbs` included, and three hosts' keys log in as the
  syncoid user.
- **For the pull's protection to hold,** it has to move down to the datasets syncoid receives into,
  `backups/tank`, `backups/sink` and `backups/restic`, so that no key can destroy the datastore. Today
  `syncoid_destination` takes one dataset (`ansible/roles/syncoid_destination/tasks/main.yaml:41-45`).
- **The stale delegation for uid 1002 goes too.**

## Monitoring

- **The healthchecks ping moves.** It goes from the syncoid job (`ansible/playbook-backup-01.yaml:213`)
  to the pull unit. offsite-nas can reach the server: it has been on the tailnet since 2026-12-23.
- **The stale-backup alert would need to tell the datastores apart.** pbs_exporter on offsite-nas
  would put the offsite datastore under `pbs-backup-stale` [I].

## Open

- **How long does a night's pull take over the offsite link?** The baseline is syncoid's 2 h 10 min for 49 to
  57 GB a night (2026-12-22 to 24, on the old board).
- **Offsite retention:** the same keep-* as backup-01, or longer?
- **Sets deleted on backup-01:** a PBS datastore on offsite-nas keeps them, since `remove-vanished` is off by default.
  The 60-day rule in `docs/backups.md` has to cover it there too.

## Sources

- PBS 4.2.15 docs: [installation](https://pbs.proxmox.com/docs/installation.html),
  [system requirements](https://pbs.proxmox.com/docs/system-requirements.html),
  [managing remotes and sync](https://pbs.proxmox.com/docs/managing-remotes.html),
  [sync.cfg(5)](https://pbs.proxmox.com/docs/config/sync/man5.html),
  [command syntax](https://pbs.proxmox.com/docs/command-syntax.html),
  [calendar events](https://pbs.proxmox.com/docs/calendarevents.html),
  [storage](https://pbs.proxmox.com/docs/storage.html)
- offsite-nas's hardware in the table: RackPeek's `offsite-nas` entry as it was on 2026-12-20 (ASRock J3455-ITX, 2 × 8 GB DDR3-1600, a
  64 GB mSATA in a USB adapter, four 8 TB WDs, one 1 GbE port)
- This repo: `playbook-offsite-nas.yaml`, `playbook-backup-01.yaml`, `playbook-nas-01.yaml`, and the
  `syncoid_destination`, `syncoid_source` and `shutdown_tracker` roles
