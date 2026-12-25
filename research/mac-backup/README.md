# Mac backup: replacing Time Machine

December 2026. macbook-pro-01 is a MacBook Pro that lives on a CalDigit dock. It backed up with Time Machine over SMB to backup-01, which runs Debian 13, PBS and ZFS. In December the backup's encrypted disk image lost its key file, so nothing in it can be restored ([time-machine-failure.md](time-machine-failure.md)). The Mac had no working backup from 2026-12-03 to 2026-12-23.

**No option is good.** That's the owner's verdict, and it stands. Each one fails at something that matters here.

**The owner chose restic on 2026-12-21.** [design.md](design.md) is the build. The Mac backs up every hour since 2026-12-23, and backup-01 checks the backups by itself since 2026-12-24. Since that day Grafana also tells the owner when new ones stop coming. The offsite copy isn't built yet.
- **restic** writes reliably over the network, checks every version by itself, and fails loudly. Its flaw is that macOS takes away its Full Disk Access whenever the program changes, so at every upgrade. The build signs every new resticprofile with a certificate of the owner's, through a topgrade hook, and restic inherits the access from it, as tested on macOS 27.2 ([mac-file-access.md](mac-file-access.md)). The cost: its Local Network permission goes at every upgrade too, so every backup goes through WireGuard, even at home. A Mac app of the owner's is to follow.
- **Carbon Copy Cloner (CCC)** is the fallback. It's a real Mac app that keeps its access and checks its own copy. Its flaw is writing one file at a time over SMB, which its own maker warns about. Its build is at the end of [mac-copy-apps.md](mac-copy-apps.md).

**[I]** marks inference, here and in the other documents. Sources are in the topic documents.

## What matters

From the owner, 2026-12-21, most important first. Checking started out third, and moved up once it was clear that it has to run by itself:
1. **Knowing the backups are good, with as little manual work as possible.** Checks have to run by themselves.
2. **Writing reliably to the destination.**
3. **Starting and running reliably on the Mac.**
4. **Failing loudly.** The reason for wanting a real Mac app was macOS's changing security rules and updates. If those cause loud failures, it matters less.
5. **Recovery last,** as long as the process is thought through and proven.

And from the start:
- Store only what changed, and take as little space as possible.
- Restore single files and folders from a point in time. A full Migration Assistant restore isn't needed.
- Go over the network to backup-01, not to a disk on the dock, with a copy on offsite-nas.
- Rest on nothing unproven.
- Leave out one large personal folder. `tasks/2026-12-19-mac-backup-research.md`, which isn't published, names it.

## How the options measure up

| | Proves itself | Writes reliably | Starts and runs | If macOS blocks files | Recovery |
|---|---|---|---|---|---|
| **restic, signed** | every version, plus a weekly test restore | yes | yes, through launchd | the run fails, and it's reported | command line, with search |
| **CCC** | compares every file with the Mac monthly; ZFS checks old versions | weak | yes | reported by email | Finder for the latest version, backup-01 for older ones |
| **Arq 7** | the newest backup only; older ones by hand | yes | yes | reported by email | a window with dates and search |
| **Borg with Vorta** | every version | yes | its scheduler was rewritten in autumn 2026 | counts as a success | a window |
| **ChronoSync** | compares every file, but only reports problems | weak over SMB | its site only claims macOS 26 | reported by email | a window, for its own archive |
| **Time Machine** | by hand | no; that's what failed | yes | nothing for 16 days | the best |

**Why the network splits them.** restic, Borg and Arq send large packs over their own connection. The copy apps send every file separately to a mounted share, and this home folder has 1.4 million ([network-options.md](network-options.md)).

## Decisions

**Which tool?** restic. It writes far more reliably than CCC, and its checks cover every version. CCC is one ordinary Mac app, and the only one of the two that compares the backup with the Mac. What would change it:
- **macOS refusing Full Disk Access to a program with a homemade certificate, or ending inheritance.** Apple documents neither for this use. The backup would then fail loudly.
- **A disk on the dock becoming acceptable** changes everything. CCC would then keep its own versions, with no SMB. The owner has ruled that out, and it gives no offsite copy.

**Which restic wrapper?** resticprofile. It's actively maintained, and one settings file covers the backup, what it leaves out and the Healthchecks pings. autorestic's last release was in August 2024 ([restic.md](restic.md)).

**How do upgrades work?** Homebrew and topgrade upgrade restic and resticprofile as usual. Then topgrade runs a script that signs the new resticprofile into a fixed place, checking the signature first, so macOS keeps the access.

**Where does the Mac's side live?** In this repo, as `ansible/playbook-macbook-pro-01.yaml`, which runs on the Mac itself, as `playbook-surface-duo.yaml` does. The rest of the backup is here too, the domain stays a variable, and the passwords come from the vault. Dotfiles are for general command-line programs.

**How long to keep history?** 30 daily and 12 monthly backups, and 7 and 3 of `~/Library/Containers` (the owner, 2026-12-24). How long matters more than how often, because a deleted file takes up space until the last backup holding it goes ([churn.md](churn.md)). A year would total about 1.1 TB at most, and backup-01 had 4.70 TiB free on 2026-12-20.

**What goes to offsite-nas?** The latest state only, as two daily ZFS snapshots, which is what the nightly send needs. The owner doesn't want long offsite snapshots, after what PBS's cost ([../pbs-zfs-snapshots](../pbs-zfs-snapshots/README.md)). With restic, everything there is encrypted.

**Keep Time Machine as a second backup?** No. It would take up to 2 TB that doesn't compress, and have no offsite copy.

## Ruled out

- **Arq 7:** its older backups can only be checked by restoring them by hand. It also missed changed files twice in 2026 ([arq-7.md](arq-7.md)).
- **Borg with Vorta:** it reports a backup as successful even when macOS blocked some files ([tool-survey.md](tool-survey.md)).
- **ChronoSync and SuperDuper!:** see [mac-copy-apps.md](mac-copy-apps.md).
- **NFS, and SFTP through macFUSE:** see [network-options.md](network-options.md).
- **autorestic and Backrest:** see [restic.md](restic.md).
- **rsync:** a script and a scheduler to look after, and it loses creation dates over SSH.
- **Kopia, Duplicacy, Plakar, Borg 2, Retrospect, Acronis, a PBS client, cloud services:** see [tool-survey.md](tool-survey.md).
- **Third-party Arq checkers:** unproven, or they can't read current backups.

## Found along the way

- **Time Machine's dataset is to be deleted.** `backups/timemachine` (3.62 TiB) has no snapshots and no offsite copy. Besides the dead backup, it holds an old machine's Time Machine backup from 2025, which the owner identified on 2026-12-22 and which can go. Its share on backup-01 was removed that day, and the owner deletes the dataset.
- **Nothing alerted when a pool stopped being scrubbed.** Since 2026-12-22 `zfs-scrub-stale` in `rules-backup.yaml` does, for every host.
- **An unused Samba file,** `ansible/files/backup-01/smb.conf`, which still said nas-01 and 2TB, was deleted on 2026-12-22. Samba still runs on backup-01, with no share.
- **Three traps in the `samba` role,** which keeps its Time Machine part. Shares are open to guests unless they say otherwise. It creates a Unix account only for the Time Machine user, though its README says it does for every share. And its Time Machine block sets `force users`, which isn't in Samba's manual; the setting there is `force user`.

## Files

| File | What's in it |
|---|---|
| [design.md](design.md) | the restic build: the Mac, backup-01, checks, alerts, upgrades, recovery |
| [restic.md](restic.md) | how restic and resticprofile behave, with sources |
| [mac-copy-apps.md](mac-copy-apps.md) | CCC, ChronoSync and SuperDuper!, and the CCC build |
| [mac-file-access.md](mac-file-access.md) | Full Disk Access, signing every version, the launcher app that wasn't built, and what each tool does when macOS blocks a file |
| [network-options.md](network-options.md) | SMB, SFTP, NFS and FUSE, and opening ZFS snapshots from a Mac |
| [churn.md](churn.md) | how much the Mac's data changes, and what history costs |
| [arq-7.md](arq-7.md), [arq-7-design.md](arq-7-design.md) | Arq 7 and its build, ruled out |
| [time-machine-failure.md](time-machine-failure.md) | the December failure, why network Time Machine breaks, and what keeping it would take |
| [tool-survey.md](tool-survey.md) | every other tool considered |
