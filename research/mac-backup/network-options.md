# Getting from the Mac to backup-01

Researched 2026-12-21, from manuals, release notes and other people's reports. Nothing was tested. **[I]** marks inference.

**The weak point is copying files one by one to a mounted share, not the network itself.** restic, Borg and Arq don't do that. They bundle small files into packs and send them over their own connection, find changes on the Mac, and can't damage older backups if the connection drops. The copy apps and Time Machine depend on a mounted share.

## Ways to mount or reach a share

| | SMB | SFTP, built into ChronoSync | NFS | SFTP through macFUSE |
|---|---|---|---|---|
| Works with | all three copy apps | ChronoSync | SuperDuper!, not CCC | CCC gives it only limited support |
| File permissions | needs a Samba setting changed | yes | yes | yes |
| Finder tags | yes, if the app keeps them | no | in hidden `._` files | in hidden `._` files [I] |
| Creation dates | yes [I] | no | not in version 3, which macOS tries first | no [I] |
| If the server disappears | the run fails | the run fails | the Mac can hang | the Mac can hang [I] |

## SMB

- **macOS 27.2 misreads symbolic links** on shares. 27.2.1 appears to fix it ([CCC's list](https://support.bombich.com/hc/en-us/articles/20686463881367)).
- **"Too many open files" errors,** more often on macOS 27. The fix is a settings file on the Mac, `/etc/nsmb.conf` ([CCC](https://support.bombich.com/hc/en-us/articles/44987454690199)).
- **Names** like `AUX`, and accented names, broke SuperDuper!'s NAS copies on macOS 27 until 4.0.9 ([TidBITS](https://tidbits.com/watchlist/superduper-4-0-9/)).
- **Permissions:** `fruit:nfs_aces` decides whether a Mac can read and set them. Samba's default is yes ([vfs_fruit](https://www.samba.org/samba/docs/current/man-html/vfs_fruit.8.html)), and this repo's template sets no.
- **Linux limits each extended attribute to 64 KiB** ([xattr.c](https://raw.githubusercontent.com/torvalds/linux/v6.12/fs/xattr.c)), so a larger one fails [I].

## NFS

- **CCC doesn't support it** ([requirements](https://support.bombich.com/hc/en-us/articles/20686494824855)).
- **It fixes** permissions and the symbolic link bug.
- **It loses creation dates** with version 3, and keeps extended attributes in a `._` file beside each file. macOS leaves NFSv4's own support for them off by default (`man mount_nfs`).
- **A Mac waits indefinitely** for a server that disappears, unless it's mounted with `soft` or `deadtimeout`. That's a poor match for a laptop.

## SFTP through macFUSE

- macFUSE 5.5.0 works around a data corruption problem in Apple's FSKit on macOS 26 and 27 ([release](https://github.com/macfuse/macfuse/releases/tag/macfuse-5.5.0)). An open report has writes dropping to 0.1 MiB/s after heavy use ([#1246](https://github.com/macfuse/macfuse/issues/1246)).
- SSHFS had mount errors on 27.2 ([#1237](https://github.com/macfuse/macfuse/issues/1237)), and mounted folders sometimes look empty ([#1146](https://github.com/macfuse/macfuse/issues/1146)).

## Opening ZFS snapshots from a Mac

- **`.zfs` is hidden by default.** ZFS leaves it out of every listing unless `snapdir` is set to `visible` ([zfsprops](https://openzfs.github.io/openzfs-docs/man/v2.3/7/zfsprops.7.html)), so Finder's hidden-files setting makes no difference. No role here changes it. It exists only at the top of a dataset.
- **Finder couldn't open it by its path** on the owner's share, on 2026-12-21.
- **Even when it's visible, the list can look empty.** A 2022 report has it with the same three Samba modules this repo uses ([Samba list](https://lists.samba.org/archive/samba-technical/2022-September/137611.html)).
- **On backup-01 itself, snapshots are ordinary folders,** hidden or not. That's the way to rely on.
