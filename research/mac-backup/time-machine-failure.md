# Time Machine: what failed, and what keeping it would take

The December failure and the design for keeping Time Machine come from the Time Machine failure thread, which read the Mac and backup-01 directly on 2026-12-19 and 2026-12-20. The rest was researched on the same days. **[I]** marks inference. Web pages weren't checked word for word.

## The December failure

- **Symptom:** "The backup disk image ... could not be accessed (error 2)". Each attempt ends in `BACKUP_FAILED_DISK_IMAGE_NOT_MOUNTED`.
- **What's missing:** the backup is an encrypted disk image, `/mnt/backups/timemachine/macbook-pro-01.sparsebundle`, stored as 1,813 one-GiB files. Its `token` file, which holds the encryption key's header, and `Info.bckup` are gone. The last writes were on 2026-12-03, and the last backup hadn't ended cleanly.
- **Why it can't be recovered:** the data is encrypted, `token` holds the only copy of the wrapped key ([dmg2john.c](https://raw.githubusercontent.com/openwall/john/bleeding-jumbo/src/dmg2john.c)), and the dataset had no snapshots. The password alone can't rebuild it [I].
- **Why it went unnoticed:** nothing alerted for 16 days.
- **The cause is unknown.** The Mac's log starts on 2026-12-19, and backup-01's Samba log wasn't read.

The owner chose not to start a new Time Machine backup, and to keep the dead one for now.

## Why network Time Machine breaks

- **The backup is one disk image** on the share, edited in place. Before each backup Time Machine checks the image. If the check fails, it offers only to start over ([Eclectic Light](https://eclecticlight.co/2023/02/01/backing-up-to-network-storage-checks-and-balances/)).
- **A dropped connection can damage it** [I]. If the Mac sleeps or undocks mid-backup and stays away longer than Samba holds its files open, the last writes may never arrive. This Mac has been seen sleeping three times in one 35-minute job while docked.
- **Bombich,** the maker of Carbon Copy Cloner, blames most "backup is corrupt" reports on disk images on a NAS ([Bombich](https://support.bombich.com/hc/en-us/articles/20686437551767-Upgrading-your-backup-strategy-from-Time-Machine-to-CCC)).
- **Samba bug 15926:** Time Machine renames a folder while a file in it is open. Fixes shipped in 4.22.6 and later, including backup-01's 4.22.11. It was reopened on 2026-12-12 for newer versions ([bug 15926](https://bugzilla.samba.org/show_bug.cgi?id=15926)).
- **Apple's rules** for Time Machine over SMB date from 2016 ([Apple](https://developer.apple.com/library/archive/releasenotes/NetworkingInternetWeb/Time_Machine_SMB_Spec/)). macOS 26 and 27 changed little beyond dropping AFP.

## Keeping it: the failure thread's design

- **Snapshots:** sanoid on `backups/timemachine`, 7 daily and 4 weekly, taken only while no computer has a file open on the share.
- **An alert** on the age of the image's `SnapshotHistory.plist`.
- **Steps:** remove the old destination on the Mac, delete the dead image (the owner's go-ahead), turn on the snapshots, add the disk again, and check that the new image has `token` and `Info.bckup`.
- **Encryption:** encrypted, `token` stays a single point of failure that only the snapshots cover. Unencrypted, anyone with backup-01's disks can read the backup.
- **No repair exists.** `tmutil` can't fix a broken image. The only recovery is copying one back from a snapshot, which is untested.

**What it costs on ZFS:**
- The image is encrypted, so it doesn't compress.
- Time Machine changes 4 KiB at a time inside 1 MiB ZFS records, so snapshots can keep up to 256 times what changed.
- It grows to the 2 TB quota set on the Mac [I], and snapshots add to that.
- The dataset also holds at least 1.85 TiB of other content, and rolling back would revert that too.

## What replacing it gives up

| Feature | Needed? | With restic |
|---|---|---|
| A full restore with Migration Assistant, or from Recovery | no | gone: reinstall macOS and apps, then restore files |
| Hourly local snapshots on the Mac, kept for a day | not asked for | gone: restores need a network, though the tailnet reaches backup-01 from anywhere [I] |
| Finder's timeline | selective restore: yes | the command line, with a search across every version |
