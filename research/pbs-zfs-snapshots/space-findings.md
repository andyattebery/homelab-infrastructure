# How the PBS datastore and its ZFS snapshots use space (2026-12-20)

The numbers behind [README.md](README.md): where the space on backup-01 and offsite-nas goes, why it
accumulates, where offsite-nas's extra writes come from, what the snapshots protect against, and the
minimum the replication needs.

Researched 2026-12-20. The numbers were read on both hosts that afternoon and evening (read-only),
alongside the PBS 4.2.15 docs, syncoid 2.2.0's source, the OpenZFS source at the two hosts' versions,
and this repo. **[I]** marks inference.

## The data path

- **Backups land on backup-01.** The Proxmox VE nodes back up guests to PBS's datastore
  `zfs_backups_pbs` on backup-01, one namespace per node. It lives at `/mnt/backups/pbs`, on the
  dataset `backups/pbs`.
- **PBS's own housekeeping:**
  - A prune job runs daily, keeping 7 daily, 4 weekly, 12 monthly and 1 yearly snapshot per backup
    group.
  - GC runs daily at 00:00 CST.
  - A verify job runs Saturdays at 03:00. It skips snapshots already verified and re-verifies after
    30 days.
- **sanoid snapshots the dataset at 00:00 UTC, which is 18:00 CST.** Its unit sets `TZ=UTC`, and the
  snapshot names carry UTC dates. It kept 30 daily and 1 monthly until 2026-12-20; now it keeps 2 daily
  and no monthly (`ansible/playbook-backup-01.yaml:103-117`).
- **At 04:00 backup-01's syncoid job copies it offsite** (`ansible/playbook-backup-01.yaml:119-149`).
  It wakes offsite-nas through offsite-pikvm, sends `backups/pbs`, and signals shutdown_tracker. Its
  flags include `--no-sync-snap --create-bookmark` (`ansible/roles/syncoid_source/defaults/main.yaml:2`).
- **offsite-nas kept 7 daily and 2 monthly** of the snapshots it receives until 2026-12-20, and now keeps 2
  daily. It takes none itself (`ansible/files/offsite-nas/sanoid.conf:8-15`).
- **No alert reads these snapshots.** The offsite copy's freshness shows only in two places: the
  syncoid job's healthchecks ping, and the `offsite-nas-no-awake-14d` alert.

## Live numbers

### backup-01 (Debian 13, ZFS 2.4.4, PBS 4.2.15)

- **Pool `backups`** (two mirrors; no special, log or cache device): 20T, 16.5T allocated, 3.53T
  free, 82%.
- **`backups/pbs`:** 6.21T in all, 4.82T live data and 1.38T in snapshots. Compression ratio 1.15x.
- **Snapshots:** 30 dailies from 2026-11-21 to 2026-12-20, plus the 2026-12-01 monthly.
  - Space each one holds alone (`used`): 37.7G for the oldest, 1.2–2.0G for each other daily. The
    exception is 2026-12-01, whose daily and monthly were taken together: each shows 0, because the
    other holds the same blocks.
  - Data written between consecutive snapshots (`written`): 8.5–112G, mostly 40–75G.
- **The last GC:**
  - It took 37 minutes, over 2,332,107 chunks holding 5.17 TB on disk.
  - Those chunks are referenced by 443 index files describing 44.0 TB of guest data, about 8.5×
    deduplication.
  - It removed 53.0 GB (19,849 chunks), and left 31.0 GB pending for the next run.
- **The rest of the pool:** `backups/tank` 4.31T and `backups/sink` 2.28T (nas-01's replicas), and
  `backups/timemachine` 3.62T.

### offsite-nas (Ubuntu 22.04.5, ZFS 2.1.5)

- **Pool `backups`** (two mirrors of 8 TB, ashift 12; no special device): 14.5T, 13.2T allocated,
  1.32T free, 90%. On 2026-11-06 it was at 84%.
- **`backups/pbs`:** 6.58T in all, 4.80T live data and 1.78T in snapshots. Compression ratio 1.07x.
- **Snapshots,** with the space each holds alone:

| Snapshot | Held alone |
|---|---|
| 2026-11-01 monthly | 660G |
| 2026-12-01 monthly | 329G |
| 2026-12-14 daily | 81.6G |
| 2026-12-15 to 2026-12-19 dailies | 50.0–51.0G each |
| 2026-12-20 daily | 0 |

- **The rest of the pool:** `backups/tank` 4.35T, `backups/sink` 2.28T, `backups/offsite-homeassistant`
  97M.

## How the space accumulates

- **Prune frees nothing by itself. GC does.** The docs: "When pruning a snapshot, only the snapshot
  metadata (manifest, indices, blobs, log and notes) is removed." The chunks "have to be removed by a
  garbage collection run".
- **GC deletes a chunk once nothing references it and its access time is past a cutoff.**
  - Phase 1: "All index files are read, and the access time (`atime`) of the referenced chunk files
    is updated."
  - Phase 2's cutoff: "either the oldest backup writer instance, if present, or 24 hours and 5
    minutes".
- **A ZFS snapshot keeps every chunk that existed when it was taken.** A chunk GC deletes frees no
  space until the last snapshot holding it is destroyed.
  - backup-01's last GC removed 53.0 GB. Thirty days at that rate is 1.4–1.6 TB, and the snapshots
    hold 1.38 TB.
  - A monthly snapshot holds every chunk deleted until it expires. On offsite-nas the two monthlies
    hold 989 GB that no other snapshot shares, plus space they share with the dailies.
- **GC rewrites every chunk's metadata daily, and each daily snapshot keeps that day's version** [I].
  - Phase 1 updates the access time of all 2.33M chunks, and on ZFS that rewrites each chunk's dnode.
  - Each daily on backup-01 holds 1.2–2.0 GB alone. That is 0.5–0.9 KB per chunk, about one 512-byte
    dnode.
- **A snapshot also keeps the backups PBS has pruned since.**
  - PBS's policy keeps the last 7 dailies and 4 weeklies. A ZFS daily from 20 days ago still holds
    every daily backup that existed then.
  - So backup-01's 30 dailies work like a `keep-daily 30` that only ZFS knows about. They take about
    the space `keep-daily 30` would take inside PBS [I: the same chunks stay].
  - Restoring one of those backups means mounting a snapshot, or a clone of it, as a second datastore
    [I].
- **A monthly keeps the whole datastore as it stood that day.** That means every daily and weekly then
  present, not one backup per guest as PBS's `keep-monthly` does.

## The extra writes on offsite-nas

### What is measured

- **offsite-nas writes about 48 GB more for each received snapshot than backup-01 wrote for the same
  day.** The figures below are each snapshot's `written` property, the data written since the
  previous snapshot. They come from `zfs list -t snapshot -o name,used,written,refer backups/pbs`
  run on each host, and both hosts take the previous snapshot to be the day before:

| Snapshot | Written on backup-01 | Written on offsite-nas | Difference |
|---|---|---|---|
| 2026-12-15 | 21.2G | 70.0G | 48.8G |
| 2026-12-16 | 38.9G | 87.2G | 48.3G |
| 2026-12-17 | 92.2G | 140G | 47.8G |
| 2026-12-18 | 48.0G | 96.1G | 48.1G |
| 2026-12-19 | 77.1G | 125G | 47.9G |
| 2026-12-20 | 52.8G | 102G | 49.2G |

- **The receiving side adds it.** The 12-19 → 12-20 stream is 65.4 GB before compression
  (`zfs send -nvP` on backup-01), and offsite-nas wrote 102 GB for it.
- **It doesn't track the new data.** It stays at 48–49 GB whether 21 GB or 92 GB of new data arrived.
- **Each night's copy is replaced the next night.** Each offsite daily holds about 50 GB alone, the
  size of the difference.

### Why

Four facts, each checked:

1. **GC changes every chunk's metadata every night,** so every chunk is in every night's stream.
   - Chunk `0000f7bf…` ("chunk A" below) shows an access time of Dec 20 00:20 on backup-01, from
     that night's GC.
   - offsite-nas's copy shows Dec 19 00:42, the GC run captured in the 12-20 snapshot.
2. **syncoid sends without `-L`.** syncoid 2.2.0 adds no flags to `zfs send` unless given
   `--sendoptions`.
   - So the replica stores blocks of at most 128 KiB.
   - On backup-01, a chunk between 128 KiB and 1 MiB is a single block of its own size, rounded to
     512 bytes. Chunk A is 590,512 bytes in one 590,848-byte block.
3. **The sender (OpenZFS 2.4.4, `dump_dnode()` in `dmu_send.c`) frees from the real block size.**
   - Without `-L` it caps the object record's block size:
     `if (!(dscp->dsc_featureflags & DMU_BACKUP_FEATURE_LARGE_BLOCKS) && drro->drr_blksz > SPA_OLD_MAXBLOCKSIZE) drro->drr_blksz = SPA_OLD_MAXBLOCKSIZE;`.
   - Then, under `/* Free anything past the end of the file. */`, it sends a free starting at
     `(dnp->dn_maxblkid + 1) * (dnp->dn_datablkszsec << SPA_MINBLOCKSHIFT)`. That is the uncapped size,
     590,848 for chunk A.
4. **The receiver (OpenZFS 2.1.5, and the same in 2.4.4) rewrites the block the free starts in.**
   - `receive_free()` hands the range to `dmu_free_long_range()` without checking the end of the file.
   - `dnode_free_range()` returns early only when `(off >> blkshift) > dn->dn_maxblkid`. Otherwise it
     zeroes the rest of the partly freed block: `dmu_buf_will_dirty(&db->db, tx); … bzero(data + blkoff, head);`.
   - For chunk A, 590,848 = 4 × 128 KiB + 66,560, inside its fifth block on the replica. The bytes
     zeroed lie past the end of the file and were zero already, but the block is written again [I:
     that they were zero].

**On disk** (`zdb -ddddd` on each host):
- **offsite-nas, chunk A:** its first four blocks were born in txg 5,185,663, its first receive a
  year ago.
  - Its fifth block (68 KiB physical) and its indirect block were born in txg 8,095,349.
  - That is between the 12-19 snapshot (txg 8,092,415) and the 12-20 snapshot (txg 8,097,182), so
    last night's receive rewrote them.
- **offsite-nas, controls:** two chunks were not rewritten.
  - A 4.0 MB chunk: its indirect block and the 17 blocks shown all date from txg 7,435,994. A
    rewritten block would have rewritten the indirect block too. Its free starts on a block boundary.
  - A 333-byte chunk: one block, txg 7,559,778. Its free lies past its only block.
- **backup-01, chunk A:** one 577 KiB block, born in txg 12,778,097 when it was written, untouched.

**The arithmetic.** A sample of 9,083 chunks, `.chunks/00??` (1/256 of the store), scales to 2.33M
chunks and 5.18 TB, matching GC's counts:

| | Sample | ×256 |
|---|---|---|
| Chunks of 128 KiB or less | 424 | |
| Chunks over 128 KiB in one block under 1 MiB | 2,683 | |
| Chunks of 1 MiB or more | 5,976 | |
| Affected: one block under 1 MiB, not a multiple of 128 KiB | 2,675 | 684,800 (29%) |
| Their last blocks, rounded to 4 KiB | 0.18 GB | 45.6 GB |
| Plus one 4 KiB indirect block each | | **48.4 GB a night** |

- That is against 47.8–49.2 GB measured.
- Each night's rewrite frees the previous night's copies, which the previous snapshot keeps. That is
  the 50 GB each offsite daily holds alone.

### What would stop it

- **Option 2.** With no ZFS stream of the datastore, nothing is rewritten.
- **`-L` on backup-01's job,** for chunks written after the switch only.
  - The 2.1.5 receiver accepts `-L` streams onto a replica built without it, and keeps existing
    files' 128 KiB blocks. That is OpenZFS's fix for issue 6224 (pull request 10383): "We keep the
    existing blocksize and contents."
  - The free offset is computed the same way, so chunks already on the replica keep being rewritten
    until GC removes them [I].
  - New chunks arrive as single blocks of their own size, where a free at their end changes nothing
    [I].
  - Once the replica holds a large block, it refuses streams without `-L` [I: 2.1.5 refuses a
    non-`-L` stream onto a dataset whose `large_blocks` feature is active, and writing a block over
    128 KiB activates it].
- **A full re-send with `-L`:** 4.8 TB over the link.

**Consequence:** each daily kept on offsite-nas costs about 100 GB (a day of GC deletions plus the
rewritten blocks), against about 50 GB on backup-01.

## What the change frees

Option 1 with Decision 1 means two dailies of `backups/pbs` on each host, and no monthly.

**How to read `zfs list` for this.**
- `referenced` is the live datastore, and destroying snapshots never changes it.
- `used` minus `referenced` is the space only snapshots hold, which `zfs list -o usedbysnapshots`
  shows directly. Neither dataset has children or a reservation, so nothing else is in `used`.
- Destroying snapshots brings `used` down towards `referenced`.

| | backup-01 | offsite-nas |
|---|---|---|
| `used` | 6.21T | 6.58T |
| `referenced` (unchanged by the change) | 4.82T | 4.80T |
| `used` − `referenced` = `usedbysnapshots` | 1.38T | 1.78T |
| Kept by two dailies [I] | 0.05–0.1T | about 0.1T |
| Freed | about 1.3T | about 1.7T |
| `used` after | about 4.9T | about 4.9T |
| Pool after (allocated / size) | about 15.2T / 20T, 76% | about 11.5T / 14.5T, 79% |
| **Measured after the change** (2026-12-20 night) | 51.8G in snapshots; pool 76%, 4.70T free | 125G in snapshots; pool 79%, 2.98T free |

- **What two dailies keep on backup-01 [I]:**
  - sanoid takes each daily at 18:00 CST (00:00 UTC). GC starts at midnight CST and deletes about half
    an hour in; the last run removed 53.0 GB.
  - From 18:00 until GC deletes, only the older daily holds a day's deletions: about 0.05T.
  - After GC, both hold that night's deletions too: about 0.1T, until the next daily pushes the older
    one out.
  - Plus about 3 GB of chunk metadata.
- **What two dailies keep on offsite-nas [I]:**
  - The newer one is identical to the live data, because nothing changes on offsite-nas between
    receives. Today's newest daily shows `used` 0.
  - The older one holds one day of GC deletions plus the 48 GB of blocks the next receive rewrote,
    about 0.1T.
- **Why the replica holds more in snapshots than the source, for the same data:**
  - Its oldest snapshot is the 2026-11-01 monthly, which alone holds 660G; backup-01's oldest is the
    2026-11-21 daily.
  - Each of its dailies holds the 48 GB of rewritten blocks described above.

## What the snapshots protect against

- **Covered: backups PBS pruned, and damage done to the datastore through PBS, within the window.**
  Damage examples: a wrong prune job, a deleted group or namespace, a PBS bug, or deletions through
  the API by anyone holding an Admin role. One token in the pam realm holds Admin on `/`.
- **Not covered:**
  - **Root on the host.** It destroys the snapshots too.
  - **Loss of the pool or the site.** The snapshots live in the same pool.
- **Already covered by PBS without them: a compromised Proxmox VE node.** Three users in the pbs
  realm hold `DatastoreBackup` on `/datastore`, and nothing else on the datastore. [I] They are the
  three node users in `ansible/host_vars/{nas-host-01,vm-host-01,vm-host-02}/vars.yaml`; the ACL was
  read with the names left out.
  - The docs describe that role as "Can backup and restore owned backups", and `DatastorePowerUser` as
    "Can backup, restore, and prune owned backups".
  - `Datastore.Prune` "allows a user to delete snapshots, but additionally requires backup ownership."
- **On offsite-nas they don't cover a compromised home host either.**
  - The syncoid user holds `destroy`, `rollback`, `receive` and more on `backups` and everything under
    it (`Local+Descendent`, from `ansible/roles/syncoid_destination/tasks/main.yaml:41-44`).
  - Three keys log in as that user: nas-01's, backup-01's and offsite-homeassistant's
    (`ansible/playbook-offsite-nas.yaml:36-39`). They carry no forced command
    (`ansible/roles/syncoid_destination/tasks/main.yaml:25-32`).
  - A second, identical delegation is held by uid 1002, which no longer maps to a user.

## The minimum the replication needs

From syncoid 2.2.0's source, with this repo's flags:
- **The normal send** is `zfs send -I <newest common snapshot> <newest source snapshot>`. The common
  snapshot is matched by name and GUID. If no source snapshot is newer than the last one sent, syncoid
  does nothing ("no snapshots on source newer than … Nothing to do").
- **Bookmarks:**
  - After each successful send, syncoid bookmarks the newest snapshot.
  - When no snapshot is shared, it falls back to a source bookmark whose GUID matches a target
    snapshot, and sends `-i <bookmark>` from it.
  - It never deletes bookmarks.
- **No snapshot and no bookmark in common:** it stops ("CRITICAL ERROR: Target … exists but has no
  snapshots matching") and doesn't fall back to a full send.
- **The receive** is `zfs receive -s -F`.
- **So the replica needs two things:** a new source snapshot every night, and the target's newest
  snapshot kept until the next one arrives.
  - Two dailies on each side give both through the normal path.
  - The bookmark covers missed nights.
  - On offsite-nas, sanoid keeps up to its count, so the newest received snapshot stays put however
    long the host sleeps [I].

## Sources

- PBS 4.2.15 docs: [maintenance](https://pbs.proxmox.com/docs/maintenance.html),
  [user management](https://pbs.proxmox.com/docs/user-management.html),
  [technical overview](https://pbs.proxmox.com/docs/technical-overview.html)
- [syncoid 2.2.0](https://raw.githubusercontent.com/jimsalterjrs/sanoid/v2.2.0/syncoid):
  `syncdataset`, `getmatchingsnapshot`, `getbookmarks`
- OpenZFS source:
  - sender, 2.4.4: [dmu_send.c](https://raw.githubusercontent.com/openzfs/zfs/zfs-2.4.4/module/zfs/dmu_send.c) (`dump_dnode`, `send_cb`)
  - receiver, 2.1.5: [dmu_recv.c](https://raw.githubusercontent.com/openzfs/zfs/zfs-2.1.5/module/zfs/dmu_recv.c)
    (`receive_free`, `receive_object`, `receive_handle_existing_object`, `recv_check_large_blocks`),
    [dnode.c](https://raw.githubusercontent.com/openzfs/zfs/zfs-2.1.5/module/zfs/dnode.c) (`dnode_free_range`)
  - the same functions at 2.4.4, for comparison: [dmu_recv.c](https://raw.githubusercontent.com/openzfs/zfs/zfs-2.4.4/module/zfs/dmu_recv.c),
    [dnode.c](https://raw.githubusercontent.com/openzfs/zfs/zfs-2.4.4/module/zfs/dnode.c)
  - [zfs-send(8), 2.4.4](https://raw.githubusercontent.com/openzfs/zfs/zfs-2.4.4/man/man8/zfs-send.8),
    [issue 6224](https://github.com/openzfs/zfs/issues/6224), [pull request 10383](https://github.com/openzfs/zfs/pull/10383)
- Live reads, 2026-12-20, read-only:
  - backup-01: `zpool list`, `zpool status` (vdev types only), `zfs list` (datasets, snapshots,
    bookmarks), `zfs get` (properties, `createtxg`), `zfs send -nvP -i`, `zdb -ddddd` on one chunk,
    chunk sizes under `.chunks/00??`, and `proxmox-backup-manager` (datastore, prune-job, verify-job,
    sync-job, garbage-collection status, acl list with user names left out).
  - offsite-nas: `zpool list`, `zpool status` (vdev types only), `zdb -C` (ashift), `zfs list`,
    `zfs get` (properties, `createtxg`), `zfs allow`, `/etc/sanoid/sanoid.conf`, and `zdb -ddddd` on
    three chunks under `.chunks/000?`.
