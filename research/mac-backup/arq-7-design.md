# Design: Arq 7 to backup-01, copied to offsite-nas

**Ruled out** on 2026-12-21, because older backups can only be checked by hand ([README.md](README.md)). It's kept for reference. The numbers here are from 2026-12-20, before the PBS cleanup freed space on both pools. Facts come from this repo and from reads of backup-01, the Mac and offsite-nas's metrics that day. **[I]** marks inference. Sources for Arq's behaviour are in [arq-7.md](arq-7.md).

## What's there now

- **backup-01:** Debian 13, Intel N150, 32 GB. Pool `backups` is 20 TiB, 82% used, with 3.41 TiB available. It holds PBS (6.21 TiB), nas-01's replicas (6.59 TiB) and Time Machine's dataset (3.62 TiB).
- **offsite-nas:** pool of 14.5 TiB, 91% used, 1.26 TiB free. It sleeps between nightly runs.
- **About to change:** cutting back PBS's snapshots should free about 1.3 TB on backup-01 and 1.7 TB on offsite-nas ([../pbs-zfs-snapshots](../pbs-zfs-snapshots/README.md)).
- **The Mac:** 842 GiB used, 43 GiB free. On the tailnet. OrbStack installed.
- **Already here to reuse:**
  - sanoid, and syncoid to offsite-nas at 04:00 (`ansible/playbook-backup-01.yaml`, "Configure sanoid" and "Configure syncoid to offsite-nas")
  - the `textfile_collector` role
  - Grafana's backup alerts (`rules-backup.yaml`)
  - Healthchecks

## backup-01

### The dataset

`backups/arq`, mounted at `/mnt/backups/arq`:
- `recordsize=1M` (inherited), `compression=lz4` (which reclaims the padding in each file's last record), `dedup=off`, `refquota=2T`.
- `atime=off`. Arq reads every file about once a month to check it [I]. With access times on, each read would change metadata that syncoid then sends.
- `refquota`, not `quota`. `quota` counts snapshots, which would eat into Arq's room.

### Snapshots

sanoid keeps 7 daily and 5 weekly, with every other period set to 0. Unset periods would fill in from sanoid's defaults: 48 hourly, 90 daily, 6 monthly. The Mac's SFTP account can't delete ZFS snapshots, so they undo anything it deletes or overwrites.

### The SFTP account

- A user `arq`, confined to `/mnt/backups/arq` (root-owned, mode 755). It writes to `data/` inside.
- An sshd `Match User arq` block: `ChrootDirectory`, `ForceCommand internal-sftp`, key login only, no forwarding. Confirm with `sshd -T -C user=arq,host=mac,addr=<ip>` that it applies only to `arq`, and that `geerlingguy.security`'s sshd edits don't land inside it.
- Arq's public key goes in the `Home Lab` "SSH Public Keys" item with the others.
- A new role holds this, with a README and no host values inside.

### The offsite copy

Add `backups/arq` to the 04:00 syncoid job, with its own Healthchecks check and these options:
- syncoid's own snapshot, plus `--no-stream`. backup-01's snapshots stay on backup-01, and offsite-nas keeps one.
- `--sendoptions=L` from the first send, because it can't be added cleanly later.
- an `--identifier`

On offsite-nas, a sanoid entry that only prunes removes any other snapshot that arrives. offsite-nas needs room for the backup's size after the first run, at most 2 TiB. With PBS's snapshots cut back it should have about 2.8 TiB free, so the full 2 TiB fits but leaves the pool over 90% used.

### Alerts

Grafana rules in `rules-backup.yaml`, next to the ones for PBS and ZFS:
- **No new backup for 48 hours, or the metric is missing.** One `textfile_collector` command publishes the time of the newest `.backuprecord` file under `data/<plan UUID>/backupfolders/`. The rule copies the PBS staleness rule, including its fail-safe for a missing metric. Arq saves no backup when nothing changed, so this also fires if Arq stops seeing changes.
- **The backup shrinks by more than 10%** below its 7-day high, measured without snapshots (`zfs_dataset_used_by_dataset_bytes`).
- **The backup nears the room on offsite-nas,** on the same metric. Steady growth on its own is normal for the first two years, while the 24 monthly backups fill in.
- **A scrub is more than 40 days old.** This rule is already in the backlog for every host (2026-11-06, offsite-nas-scrubs). Finding bad disks depends on it.
  - backup-01 scrubs monthly through Debian's cron job [I: that cron runs there].
  - offsite-nas scrubs after its backups, once the last scrub is 30 days old.

## The Mac

- **Install** Arq 7.54 or later, from Homebrew or Arq's site, with the licence current.
- **Full Disk Access** for `Arq.app`. If "Operation not permitted" errors remain, also for the `ArqAgent.app` inside it. On macOS 27.3, choose full access rather than "Choose Folders" [I].
- **Storage location:** SFTP to backup-01's tailnet name, port 22, user `arq`, path `/data`, with a new ed25519 key. RSA keys probably fail against Debian 13 [I].
- **Backup plan:**
  - the home folder, every hour, encrypted, with the password in a `Home Lab` 1Password item
  - prevent sleep during backup: on. Pause on battery: off.
  - keep hourly for 24 hours, daily for 30 days, weekly for 26 weeks, monthly for 24 months
  - limit storage to 1.8 TB
  - email only on errors, through an SMTP account of the owner's choice. Alert after 2 days without backups.
- **Exclude:**
  - `~/Library/Caches`, `~/Library/CloudStorage`, and `~/Library/Daemon Containers`, which gives errors on recent macOS
  - the browser folders macOS 27 protects, if Full Disk Access doesn't reach them ([mac-file-access.md](mac-file-access.md))
  - OrbStack's VM disk [I: confirm the path]
  - folders that already reach backup-01 through nas-01: iCloud Photos, Syncthing and Nextcloud

## First run

1. **Log in over SFTP** with the key. If key exchange fails, compare the `kexalgorithms` line of `sshd -T` on backup-01 with what Arq offers. The fallback is Tailscale SSH, once its account is confirmed unable to read nas-01's replicas.
2. **Get a backup to finish without errors,** adding exclusions until it does. One exception is an SFTP rename error. In a third-party test, large first uploads hit one and later runs didn't, so just run again.
3. **Check Arq's cache size** against the Mac's free space.
4. **Record the backup's size,** then let syncoid send it to offsite-nas.
5. **Test each alert** by lowering its threshold.
6. **Restore a folder** into a scratch folder, and check that creation dates and tags came back.
7. **Undock during a run.** The next run after wake should finish.
8. **Watch the `backuprecords` folder during a run.** If an unfinished backup also leaves a `.backuprecord` file, the freshness alert has to tell them apart [I].
9. **Practise a rollback** once, after the first offsite copy.
10. **After a month,** check whether Arq ran its own check, how long it took, and where it showed the result. **After five weeks,** check what the snapshots cost: `zfs list -o name,used,usedbysnapshots backups/arq`.

## The quarterly restore drill

By hand on the Mac, 20–40 minutes. A Healthchecks check with a 95-day period alerts if it's skipped. It can't be automated: Arq's command-line tool, `arqc`, has no restore command, and nothing compares an Arq backup with live files. The names below come from Arq's docs; its window wasn't seen [I].

1. **Arq's own check.** Find the last "Back up and Validate" run, and read its log, not just its error count. Since 7.49, missing data is logged but not counted as an error. If none ran in the last 35 days, start one with the Mac docked. It takes about a day per TB [I].
2. **The newest backup against the live files.** Restore a folder you work in, a different one each quarter, into `~/RestoreDrill`. It needs to fit twice in the Mac's free space. Then compare:
   ```bash
   diff -rq ~/RestoreDrill/Documents ~/Documents
   ```
   ```bash
   find ~/Documents -type f -newermt "2027-03-14 15:00"
   ```
   Use the backup's time in the second command. Every difference should be a file it lists, or one deleted since. Anything else is a change Arq missed.
3. **An older version of the same folder,** restored into `~/RestoreDrill/old`. Each quarter uses a different age: a week, a month, six months, then the oldest. Arq checks each piece of data as it decrypts, so damage fails the restore [I].
4. **Once a year, every version's data is present.** Clear Cache for the plan, then back up. Arq rebuilds its database from every stored backup and logs any with data missing. This checks that the data is there, not what's in it.
5. **Finish.** Delete `~/RestoreDrill`, then ping the check: `curl -fsS <ping URL>`.

## Rolling back

Arq trusts its own database. After the dataset is rolled back, or files are copied back from a snapshot or from offsite-nas, that database lists data that's no longer there. Without the last step below, later backups can point at missing data without any error [I].

1. On the Mac, run `arqc pauseBackups <minutes>`, and `arqc stopBackupPlan <plan UUID>` if a backup is running. `arqc` is in `/Applications/Arq.app/Contents/Resources/`.
2. On backup-01, do the rollback with a committed script or play. Going back past the last offsite send means the whole backup gets sent offsite again. Copying files back out of a snapshot avoids that.
3. On the Mac, Clear Cache for the plan, then `arqc resumeBackups` and `arqc startBackupPlan <plan UUID>`.

## Switching over

- The first Arq backup is the only copy until the offsite send finishes. Run it on the wired network, with the Mac awake.
- Time Machine kept failing until its destination was removed, which the owner did on 2026-12-22.
- `backups/timemachine`, with the dead backup and an old machine's Time Machine backup from 2025, is gone. Its share was removed on 2026-12-22, and the owner had deleted the dataset by 2026-12-25. Samba stays on backup-01, with no share.

## Why it's arranged this way

**Arq avoids PBS's waste.** Every PBS cleanup updates the access time of every chunk it keeps, and syncoid sends all those changes. Its snapshots then hold deleted chunks for as long as they exist ([../pbs-zfs-snapshots](../pbs-zfs-snapshots/README.md) has the measurements). Arq writes each file once, never edits or touches it afterwards, and deletes whole files. It can't rearrange live data either, because every reference is a file path and a byte offset. So its snapshots cost only what Arq deletes while they exist.

**Arq wastes some space of its own.** It stores changed files in 40 MB pieces [I], and keeps a pack of small items until nothing in it is needed. The 1.8 TB limit caps both.

**Snapshots stay on backup-01.** Five weeks outlasts Arq's monthly check, so damage it finds can be undone. backup-01 has the room, and offsite-nas doesn't. So a mass deletion reaches offsite-nas the same night. It alerts within hours, though, and backup-01's snapshots still hold the data. A guard on the send would help only if backup-01 also died in the days before someone acted.

**What's guaranteed and what isn't:**
- **Enforced by the setup:** the alerts, the snapshots, the confined account, the size limit, and encryption in transit.
- **Up to the owner:** keeping runs free of errors so cleanup happens, keeping Arq current, Clear Cache after a rollback, and doing the drill carefully. The Healthchecks check only makes sure the drill happens.
