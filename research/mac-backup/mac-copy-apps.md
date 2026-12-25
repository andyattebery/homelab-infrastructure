# Mac apps that copy files to a NAS: CCC, ChronoSync and SuperDuper!

Researched 2026-12-21, from each maker's guides, manuals and release notes. Nothing was tested. **[I]** marks inference.

**CCC is the fallback if restic doesn't work out.** It checks its own copy, repairs bad files by itself, and is documented for macOS 27. All three copy ordinary files to a share, and ZFS on backup-01 would keep the old versions.

| | CCC 7.2.3 | ChronoSync 12.0.4 | SuperDuper! 4.0.12 |
|---|---|---|---|
| Finding what changed | macOS's list of changed folders | macOS's list of changed folders | rescans everything, every run |
| If a file fails | carries on, and reports it | carries on, and reports it | stops the copy |
| Checking the copy | compares every checksum on a schedule, and replaces bad files | compares every byte on a schedule, and reports | nothing scheduled was found |
| Old versions, by itself | none on a NAS | an archive on the share, with a window | none |
| Ways to reach a server | SMB | SMB, SFTP | SMB, NFS |
| macOS 27 | supported, with known problems listed | bugs fixed in 12.0.3; its site claims macOS 26 | supported |
| Price | $49.99, major versions paid | $49.99, updates free | $43.95 |

**All three makers warn about copying to a share.**
- Bombich recommends a NAS only as a second backup ([NAS backups](https://support.bombich.com/hc/en-us/articles/20686464585239)).
- Shirt Pocket's author wrote in August 2026 that copies of millions of files to a NAS over SMB failed at random ([blog](https://www.shirt-pocket.com/blog/intention_vs_reality_vis_%C3%A0_vis_network_backups)).
- Econ says it avoids file sharing for its own backups ([performance tips](https://www.econtechnologies.com/chronosync/tn-cs-performance-tips.html)).

Here, the first copy is all 1.1 million files. After that, about 8,000 change on an average day.

## CCC

- **Backup Health Check** compares the checksum of every file on both sides, weekly, monthly or quarterly. It replaces a corrupted copy by itself, and never overwrites a good copy with a file it can't read ([verifying](https://support.bombich.com/hc/en-us/articles/20686511433623)). "Reverify files that were copied" reads back each run's files.
- **Quick Update** starts from the folders macOS says changed. On a NAS it assumes nothing else touches the copy ([release notes](https://support.bombich.com/hc/en-us/articles/20686469389719)).
- **On a NAS, by default:** extended attributes aren't kept, so Finder tags are lost ([tags](https://support.bombich.com/hc/en-us/articles/20686389645719)). SafetyNet turns itself on when the destination folder isn't empty ([SafetyNet](https://support.bombich.com/hc/en-us/articles/20686475366935)).
- **Its own snapshots are APFS snapshots,** so they only exist on a disk the Mac formatted. On the Mac's own disk they give a few days of versions to step through ([restoring](https://support.bombich.com/hc/en-us/articles/20686469175575)). They can't exist on backup-01.
- **It reads from a snapshot** of the Mac's disk ([snapshots](https://support.bombich.com/hc/en-us/articles/21385602599191)), mounts the share itself ([network volumes](https://support.bombich.com/hc/en-us/articles/20686420950423)), can run at the next wake ([scheduling](https://support.bombich.com/hc/en-us/articles/20686389397015)), emails results ([email](https://support.bombich.com/hc/en-us/articles/20686461770647)), and can run a script afterwards ([actions](https://support.bombich.com/hc/en-us/articles/20686441421591)).
- **30-day trial** ([trial](https://support.bombich.com/hc/en-us/articles/20686511098519)).

## ChronoSync

- **Its archive** keeps replaced and deleted files on the destination, limited by number or age, with a window to restore them ([manual](https://downloads.econtechnologies.com/manuals/CS_Manual.pdf), pages 33, 54, 55 and 73). It works file by file.
- **SmartScan** uses macOS's list of changed folders, and needs Admin Access ([SmartScan](https://www.econtechnologies.com/chronosync/tn-cs-smartscan.html)).
- **The Validator** compares contents and metadata, and changes nothing ([features](https://www.econtechnologies.com/chronosync/features.html)). So fixing what it finds is manual work.
- **Over SFTP** it keeps only modification dates and permissions ([guide](https://www.econtechnologies.com/chronosync/guide-setting-up-sftp.html)).
- **Its manual is from 2018.** 12.0.4 fixed a hole that let other software read private files during a backup, CVE-2026-107068 ([TidBITS](https://tidbits.com/watchlist/chronosync-12-0-4/)).

## SuperDuper!

From its [user guide](https://www.shirt-pocket.com/guide.php). It rescans everything on each network run, and stops at the first error. For many files it recommends a disk image, which a network failure can corrupt. Copying straight to a share is new in version 4, from August 2026.

## The CCC build, if it's needed

**On backup-01:**
- A dataset, `backups/macbook-pro-01`, with `recordsize=128K`, `atime=off`, `xattr=sa` and `refquota=1T`. Smaller records keep the nightly send from rewriting data on offsite-nas.
- A share on it with an account of its own, closed to guests. The `samba` role needs a `valid users` key, and a variable for `fruit:nfs_aces`, set to `yes` here. The template's `no` drops file permissions.
- 30 daily and 12 monthly ZFS snapshots. Two dailies on offsite-nas, as for PBS.
- An alert when `zfs_dataset_written_bytes` [I: named after the exporter's pattern] stays under 10 MB for 48 hours, and one when the copy shrinks by more than 30%.

**On the Mac:**
- macOS 27.2.1 or later, because 27.2 misreads symbolic links on shares.
- One task, from the home folder to a folder named `home` inside the share.
- SafetyNet off, extended attributes and permissions kept, Quick Update on, "Reverify" on, and a monthly Backup Health Check.
- Email on errors, and a script that pings Healthchecks after a clean run.

**Getting files back:**
- **The latest version:** from the share, in Finder.
- **An older one:** on backup-01, list the file's versions under `.zfs/snapshot/*/home/`. Copy the right one into a `restore` folder on the share, then drag it back. Finder couldn't open `.zfs` on the owner's share, so don't count on it from the Mac. A small playbook would do both steps.
- **A folder as it was on a date:** the same, then point CCC at the copy in `restore`.
- **Proving it:** once by hand after the first copy, checking tags, permissions and creation dates. After that, a weekly job on backup-01 pulls sample files from last week's snapshot, and compares them with checksums recorded when it was taken.

It isn't encrypted, on backup-01 or offsite-nas.
