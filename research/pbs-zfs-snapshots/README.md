# ZFS snapshots of the PBS datastore on backup-01 and offsite-nas (2026-12-20)

backup-01 runs Proxmox Backup Server (PBS) with its datastore on the ZFS dataset `backups/pbs`.
sanoid snapshots that dataset, and syncoid copies it every night to offsite-nas, which keeps
snapshots of its own. offsite-nas's pool was 90% full. This doc answers the questions asked on
2026-12-20:
- Is there a better way to handle the PBS snapshots on offsite-nas? The two ideas on the table: no
  snapshots of that dataset, or PBS on offsite-nas as a native sync target.
- Are the snapshots on backup-01 worth the space they take?
- What would the snapshots left after a change cost, and where do offsite-nas's extra writes come
  from?

Researched 2026-12-20 from both hosts (read-only), the PBS 4.2.15 docs (the version backup-01
runs), syncoid 2.2.0's source (the version backup-01 runs), the OpenZFS source for the sender (2.4.4,
backup-01) and the receiver (2.1.5, offsite-nas), and this repo. **[I]** marks inference.

Related docs:
- [space-findings.md](space-findings.md): the live numbers, how the space accumulates, where the
  extra writes come from, what the snapshots protect against, and the minimum the replication needs.
- [pbs-on-offsite-nas.md](pbs-on-offsite-nas.md): what running PBS on offsite-nas takes.

## Bottom line

- **ZFS snapshots of a PBS datastore are a second retention policy, hidden from PBS, on top of its
  own.**
  - PBS keeps 7 daily, 4 weekly, 12 monthly and 1 yearly backup of each guest.
  - A snapshot also keeps every backup PBS prunes while the snapshot exists. backup-01's 30 dailies
    therefore hold 30 days of daily backups where PBS's policy keeps 7.
  - The price is every chunk GC removes while the snapshot exists, about 50 GB a day here. The extra
    backups can only be restored by mounting a snapshot as a second datastore [I].
- **On backup-01, keep only the two dailies the offsite replication uses.**
  - Its `backups/pbs` shows 6.21T used and 4.82T referenced. The 4.82T is the live datastore, which
    destroying snapshots doesn't touch. The difference, 1.38T, is held only by snapshots.
  - Two dailies keep 0.05–0.1 TB of that: one day of GC deletions from 18:00, when sanoid takes its
    daily (it runs in UTC), and two days once GC has run after midnight.
  - So about 1.3 TB comes back, taking the pool from 82% to about 76%.
  - If more daily history is wanted, PBS's own `keep-daily` is the place for it.
- **On offsite-nas, now: two dailies and no monthlies.**
  - Its replica shows 6.58T used and 4.80T referenced. The difference, 1.78T, is held only by
    snapshots.
  - Two dailies keep about 0.1 TB of that: one day of GC deletions, plus the blocks the next receive
    rewrites.
  - So about 1.7 TB comes back, taking the pool from 90% to about 79%. It changes two numbers in each
    of two files.
  - The replica's snapshots hold more than the source's because it still keeps the 2026-11-01
    monthly: the two monthlies alone hold 989 GB that no other snapshot shares. Each of its dailies
    also holds about 48 GB that the next night's receive rewrote.
- **The 48 GB a night is a side effect of syncoid sending without `-L`.** GC changes every chunk's
  metadata nightly, so every chunk travels in the stream with a "free past the end of the file"
  record. For the 685,000 chunks of 128 KiB–1 MiB, that free starts in the middle of the replica's
  last 128 KiB block, and the receiver rewrites the block. Measured on disk and predicted to within
  1 GB (space-findings.md).
- **"No snapshots at all" isn't possible while syncoid replicates the dataset.** syncoid sends
  sanoid's snapshots, so it needs a new one every night and one that both sides share.
- **PBS on offsite-nas is the better design for the offsite copy, but the space doesn't need it.**
  - What it gives: retention of its own without snapshot overhead, backups kept even after they are
    deleted on backup-01, PBS checks of the offsite chunks, restores straight from offsite, and no
    nightly rewrite.
  - What it cost: PBS installs on Debian, and offsite-nas ran Ubuntu 22.04. Since 2026-12-24 it runs PBS on
    Debian 13, on a new board, with no datastore yet.
  - The replica already on offsite-nas can become the offsite datastore in place, with nothing
    sent again.

## Decision 1: snapshots of `backups/pbs` on backup-01

**The question:** sanoid kept 30 daily snapshots and 1 monthly of the datastore on backup-01
(`ansible/playbook-backup-01.yaml:103-117`). They held 1.38 TB. Were they worth it?

**Keep the 30 days.**
- **For:**
  - They hold every daily backup of the last 30 days, where PBS's policy keeps the last 7 dailies and
    4 weeklies.
  - They undo damage done to the datastore through PBS, if it is found within 30 days, without
    fetching anything from offsite. Examples: a prune job with the wrong settings (prune deletes
    index files at once, and GC deletes their chunks a day or two later), a group deleted by mistake,
    a PBS bug.
  - A rollback, or a clone of one snapshot added as a second datastore, recovers the files [I].
  - They would also undo deletions made through the API with an Admin token. One token in the pam
    realm holds Admin on `/` [I: most likely the token Ansible uses, `pbs_api_token_*`].
- **Against:**
  - 1.38 TB, 7% of the pool.
  - The extra dailies are history PBS's own policy chose not to keep. They can't be restored from the
    Proxmox VE UI, only by mounting a snapshot [I].
  - They don't survive the things that usually destroy backups:
    - Root on backup-01 destroys the snapshots as well.
    - Losing the pool, or the site, takes the snapshots with it.
  - A compromised Proxmox VE node can't delete backups even without them. The three PBS users with
    rights on the datastore hold only `DatastoreBackup` [I: the nodes' users; the names weren't
    read], which the PBS docs describe as "Can backup and restore owned backups". Pruning needs
    `DatastorePowerUser`.

**Keep only what replication needs: two dailies, no monthly.**
- **For:**
  - Frees about 1.3 TB (space-findings.md, "What the change frees").
  - The 04:00 job still finds yesterday's snapshot on both sides. A missed night falls back to the
    bookmark syncoid makes after every send (space-findings.md).
- **Against:** damage found more than a day or so later has to be undone from the offsite copy. Under
  Option 1 below, that copy is no older.

**None.** Only possible once syncoid stops replicating the dataset, which is Option 2 below.

**Recommendation: two dailies and no monthly now; none once Option 2 is in place.**
- PBS's policy already says how much history to keep. The snapshots quietly keep more, at about
  50 GB a day, in a form that is awkward to restore from.
- Beyond that history, they cover one narrow kind of failure: damage done through PBS.
- PBS's own permissions already close the usual ransomware path, a compromised hypervisor deleting
  its backups.

**What would change it:**
- **Wanting more daily history than PBS's policy keeps.** Then choose where to keep it:
  - **PBS's `keep-daily`:** restorable from the Proxmox VE UI, at about the same space [I: the same
    chunks stay]. Under Option 1 that space is replicated, so it is paid on offsite-nas's pool as well.
  - **ZFS dailies here:** paid on backup-01's pool only, about 50 GB a day, and restored by mounting
    a snapshot. Seven days is about 0.35 TB.
  - Either way, not ZFS snapshots on offsite-nas, where a day costs about 100 GB (space-findings.md).
- **Admin-token misuse as a threat to cover locally.** Then keep a window here. It helps only if the
  token leaks without shell access to backup-01, since with that the attacker destroys the snapshots
  too.

## Decision 2: the offsite copy

**The question:** offsite-nas kept 7 daily and 2 monthly snapshots of its replica
(`ansible/files/offsite-nas/sanoid.conf:8-15`). They held 1.78 TB of a pool that was 90% full.
Should the replica keep fewer snapshots, or should offsite-nas run PBS and sync from backup-01 the
PBS way?

**Option 1: keep the ZFS replication, with two dailies and no monthly.**
- **For:**
  - Frees about 1.7 TB within a day (space-findings.md, "What the change frees"). Two numbers change
    in each of two files, and the existing playbooks deploy them.
  - Nothing new runs on offsite-nas, and its wake-and-sleep cycle stays as it is.
- **Against:**
  - The offsite copy keeps no history of its own beyond two days. Damage to backup-01's datastore
    reaches it at the next 04:00 run.
  - PBS never checks the copy. The monthly scrub confirms the blocks match what was sent, which is
    enough only while backup-01's verify job passes [I].
  - Every night the receive rewrites about 48 GB, the last block of 685,000 chunks, and each daily
    kept on offsite-nas holds the copy that the next night replaced (space-findings.md).
  - A compromise of nas-01, backup-01 or offsite-homeassistant can still wipe it. All three hosts'
    keys log in as the syncoid user, which can destroy every dataset in the pool. That is true today
    as well.

**Option 2: PBS on offsite-nas, pulling from backup-01.**
- **For:**
  - The offsite copy gets retention of its own, chosen per backup. A PBS monthly keeps one backup per
    guest, where a ZFS monthly keeps the whole datastore as it stood that day [I]. A longer offsite
    history costs no more than its chunks, without the ZFS overhead.
  - Backups deleted or lost on backup-01 stay offsite until offsite-nas's own prune removes them.
    `remove-vanished` is off by default.
  - backup-01 holds no credentials for it. offsite-nas holds a read-only user on backup-01.
  - PBS can verify the offsite chunks.
  - Proxmox VE can restore from it once it is added as a storage, without first copying 4.7 TB
    back. Whether the PVE nodes can reach offsite-nas wasn't checked.
  - Only new chunks cross the link. No ZFS stream means no nightly rewrite.
- **Against:**
  - offsite-nas had to move from Ubuntu 22.04 to Debian 13. That is done (2026-12-24).
  - It falls short of PBS's disk guidance: HDDs with no metadata device. Its RAM, 16 GB, is the
    board's maximum (pbs-on-offsite-nas.md).
  - New work: the datastore, remote, sync, prune, GC and verify on offsite-nas, the shutdown_tracker
    signal, monitoring, and a narrower ZFS delegation for the syncoid user. It is a project, not a fix.
  - It frees no more space than Option 1.

**Recommendation (2026-12-20): Option 1 now; Option 2 when offsite-nas's OS is replaced.**
- The pool is at 90%, and Option 1 fixes that within a day.
- Option 2's biggest cost, replacing the OS remotely, has to be paid before May 2027 anyway. Paying it
  for Debian 13 and PBS, rather than a newer Ubuntu, leaves the PBS setup as the only extra work. Since
  2026-12-24 that cost is paid.
- Option 1 is a step towards Option 2. Under Option 2 the replica becomes the datastore in place,
  and its snapshots go away.

**What would change it:**
- **Needing damage found more than two days later to be recoverable before then.** Keep a window on
  backup-01 (Decision 1), or do Option 2 now.
- **Replacing offsite-nas's hardware rather than just its OS.** Then do Option 2 on the new machine,
  with a metadata special device.
- **Wanting the offsite copy to survive a compromise of nas-01, backup-01 or offsite-homeassistant.**
  Only Option 2, with the narrower delegation, gives that, and only for the PBS data. nas-01's
  replicas would also need their syncoid jobs to pull instead of push.
- **Keeping Option 1 for good.** Then add `-L` to backup-01's syncoid job as well. Chunks written
  after the switch stop being rewritten. Chunks already on offsite-nas keep their 128 KiB blocks and
  keep being rewritten until GC removes them [I]. The switch is one-way: once the replica holds large
  blocks, it refuses streams without `-L` [I] (space-findings.md).

## Ruled out

- **Zero snapshots with ZFS replication.** With `--no-sync-snap`, syncoid sends nothing when no source
  snapshot is newer than the last one sent. Without a snapshot or bookmark in common, it refuses to
  run at all.
- **syncoid's own sync snapshots for this job** (dropping `--no-sync-snap`). One snapshot per side
  instead of two saves about 0.1 TB more. The price is a different command line for one job and no
  bookmark fallback.
- **A full re-send with `-L` to stop the rewrite.** It means 4.8 TB over the link, for a data path
  Option 2 replaces.
- **PBS in a container on Ubuntu.** Proxmox ships the server through its own installer or on top of
  Debian. Container images are third-party, and they update outside apt.
- **The S3 backend on offsite-nas.** It needs an object store on the NAS first, and it keeps a local
  cache as well.
- **Snapshotting only the datastore's metadata,** with `.chunks` in a dataset of its own. A restored
  index file is useless once GC has deleted its chunks.

## Open questions

All for Option 2, in pbs-on-offsite-nas.md:
- how long a night's pull takes over the offsite link;
- how long offsite-nas keeps its backups;
- how the 60-day rule covers sets that were deleted on backup-01.

The first three questions of 2026-12-20 are answered there: what PBS does about missed jobs, whether a sync job waits for its
task, and whether a pull checks the chunks.

## Next

- **Option 1 and Decision 1 are deployed** (2026-12-20, with full runs of both playbooks). backup-01 and
  offsite-nas keep two dailies of `backups/pbs` and no monthlies
  (the `backups/pbs` blocks in `ansible/playbook-backup-01.yaml` and `ansible/files/offsite-nas/sanoid.conf`).
- **Option 2** still needs its own plan, starting from pbs-on-offsite-nas.md. The reinstall it waited for is
  done (2026-12-24).

## Files

| File | Holds |
|---|---|
| `README.md` | this summary and the two decisions |
| `space-findings.md` | live numbers, how the space accumulates, the extra writes, protection, replication's minimum |
| `pbs-on-offsite-nas.md` | Option 2: requirements, hardware, the in-place conversion, how it would run |
| `per-guest-space.md` | which guests' backups fill the datastore, per disk, and what a shorter history would free |

## Sources

- PBS 4.2.15 docs: [maintenance](https://pbs.proxmox.com/docs/maintenance.html) (GC, prune,
  verify), [storage](https://pbs.proxmox.com/docs/storage.html),
  [managing remotes and sync](https://pbs.proxmox.com/docs/managing-remotes.html),
  [sync.cfg(5)](https://pbs.proxmox.com/docs/config/sync/man5.html),
  [command syntax](https://pbs.proxmox.com/docs/command-syntax.html),
  [user management](https://pbs.proxmox.com/docs/user-management.html),
  [installation](https://pbs.proxmox.com/docs/installation.html),
  [system requirements](https://pbs.proxmox.com/docs/system-requirements.html),
  [calendar events](https://pbs.proxmox.com/docs/calendarevents.html)
- [syncoid 2.2.0](https://raw.githubusercontent.com/jimsalterjrs/sanoid/v2.2.0/syncoid)
- OpenZFS source: see space-findings.md
- sanoid's prune behaviour: [../zfs-pre-update-snapshots/sanoid.md](../zfs-pre-update-snapshots/sanoid.md)
- Ubuntu 22.04 support: [AWS's Ubuntu 22.04 FAQ](https://aws.amazon.com/linux/commercial-linux/faqs/ubuntu-22-04-lts/)
  gives 2027-05-31 as the end of standard support
- Live reads of both hosts, 2026-12-20: [space-findings.md](space-findings.md)
