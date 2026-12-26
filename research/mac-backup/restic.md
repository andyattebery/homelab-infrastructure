# restic: how it behaves

Researched 2026-12-19 to 2026-12-21, for restic 0.20.0 (2026-11-19) and resticprofile 0.35.0 (2026-11-20). **[I]** marks inference. Source code and docs were read at the linked versions; other web pages came through a summarizing tool. What was run on this Mac says so.

## On the Mac

- **What it takes:** restic, resticprofile, a settings file and a password. Keeping its access on a Mac takes more, below.
- **Why resticprofile and not autorestic.** resticprofile had 79 commits from 11 people in 2026, and creates the launchd job itself ([launchd](https://github.com/creativeprojects/resticprofile/blob/v0.35.0/docs/content/schedules/launchd.md)). autorestic's last release was 1.8.3 in August 2024, with one commit in 2026, and it needs something else to call it every few minutes ([cron](https://github.com/cupcakearmy/autorestic/blob/master/docs/pages/location/cron.md)).
- **Full Disk Access is lost at every upgrade,** because neither program carries a developer signature ([Apple forum](https://developer.apple.com/forums/thread/678819), and resticprofile's launchd page). Only the program a job starts needs it: restic inherits it from resticprofile, as tested. So resticprofile signed with your own certificate keeps it through upgrades, as tested on macOS 27.2, and topgrade signs each new version ([mac-file-access.md](mac-file-access.md)).
- **Local Network access:** since macOS 15, a scheduled job can fail with "no route to host" until it's allowed to reach local devices (resticprofile's launchd page). In the signing test, a LAN address needed that again after every upgrade, and a tailnet name never did.
- **Staying awake:** `prevent-sleep` works except on battery or when the lid is closed ([sleep](https://github.com/creativeprojects/resticprofile/blob/v0.35.0/docs/content/configuration/sleep.md)).
- **Failing loudly:** if some files can't be read, restic saves the rest and exits with code 3 ([exit codes](https://github.com/restic/restic/blob/v0.20.0/doc/040_backup.rst)). resticprofile treats that as a failure unless `no-error-on-warning` is set ([warnings](https://github.com/creativeprojects/resticprofile/blob/v0.35.0/docs/content/configuration/warnings.md)), and can report it to Healthchecks. restic ignores files that disappear during a backup, so that isn't a false alarm (changelog, #2165).
- **Files that are only in iCloud** are downloaded during a backup, unless `--exclude-cloud-files` is set. That works on the Mac since 0.19.0 ([changelog](https://github.com/restic/restic/blob/v0.20.0/CHANGELOG.md), #5352), and skips folders that are only in iCloud too (seen on 2026-12-23).
- **Missing for the Mac,** open or declined for years:
  - restores lose creation dates, file flags and ACLs ([#1622](https://github.com/restic/restic/issues/1622)). Seen here on 2026-12-24: the creation date becomes the date of the last change. Finder tags and the other extended attributes come back, macOS's own `com.apple.macl` too
  - no APFS snapshots, so files in use are read as they are
  - no restore window, and mounting doesn't work on macOS 27
- **Large attributes are stored again in every backup.** restic keeps the extended attributes of files and folders in the listing of the folder they're in, and a changed listing is stored whole. For `~/Library/Containers` that's 532 MB a run ([churn.md](churn.md#what-the-backup-measured)), so that folder is backed up by itself, once a day. Attributes can only be left out when restoring ([#21775](https://github.com/restic/restic/issues/21775)).
- **resticprofile bug:** more than 64 KiB of error output can hang a run if its status file is on ([#731](https://github.com/creativeprojects/resticprofile/issues/731)). Its Prometheus settings turn on the same code; its Healthchecks pings don't ([wrapper.go](https://github.com/creativeprojects/resticprofile/blob/v0.35.0/wrapper.go#L542-L552)).
- **Several restic that make a new cache at the same moment can fail,** with `unable to open cache: readVersion` and exit 1 ([#21940](https://github.com/restic/restic/issues/21940), open). An existing cache doesn't have the problem.
- **Scheduling:** resticprofile writes `StartCalendarInterval`, so launchd makes up a run missed during sleep. It makes a new job at every call, which stops a run in progress ([handler_darwin.go](https://github.com/creativeprojects/resticprofile/blob/v0.35.0/schedule/handler_darwin.go#L84-L112)).
- **It copies the `RESTIC_` variables of a profile into the launchd job** ([schedule.go](https://github.com/creativeprojects/resticprofile/blob/v0.35.0/config/schedule.go#L344-L366)), where `launchctl print` shows them. A password for the server belongs in a repository file instead.
- **Its flag filter:** it drops flags that it doesn't know for this restic version and system, without an error. `exclude-cloud-files` is known on the Mac from restic 0.19.0.
- **Backrest,** an alternative with a web interface, skips backups missed during sleep [I: from its code] and once hung for 6 days ([#957](https://github.com/garethgeorge/backrest/issues/957)).

## Over the network

- **It sends packs of about 16 MiB,** not single files. The first backup of this Mac was 1.37 million files, and about 12,000 packs by its size [I].
- **It finds changes on the Mac,** by comparing dates, size and inode with the last backup, so the server isn't scanned.
- **Times on this Mac,** on 2026-12-23: a dry run over the whole home folder took 8 minutes. The first backup, 319 GB, took 1 hour 16 minutes over WireGuard at home. An hourly run took 1.5 to 2 minutes, and under a minute once half the files were left out. What set the first one's pace was backup-01 confirming each write: in half the samples all of restic's connections were waiting for that. `rest.connections`, 5 by default, is the setting for it.
- **Files are written once,** and only cleanup (`prune`) deletes them ([design](https://restic.readthedocs.io/en/stable/100_references.html)).
- **Sleep:** since 0.16, restic checks its lock after waking and carries on ([lock.go](https://github.com/restic/restic/blob/v0.20.0/internal/repository/lock.go#L188-L267)).
- **Network loss:** it retries for 15 minutes, then gives up without saving a backup. The next run reuses most of what was sent. The same goes for the start of a run, so a wake before the network is up is no failure.
- **Power loss on the Mac:** a rerun repeats up to about 10 minutes of uploads.
- **Power loss on the server:** rest-server confirms an upload only once it's safely on disk ([repo.go](https://github.com/restic/rest-server/blob/v0.13.0/repo/repo.go#L524-L653)).
- **Append-only:** rest-server can refuse deletes, so the Mac can't destroy its own backups.

## Checking and restoring

- **`check`** confirms that every backup is complete. It doesn't notice a changed byte in a file's content (tried here). `check --read-data` does, because it reads every stored byte, and `--read-data-subset n/t` spreads that over several runs ([checking](https://github.com/restic/restic/blob/v0.20.0/doc/045_working_with_repos.rst)).
- **None of them compare the backup with the Mac.** They prove that what was stored is intact.
- **`check`, `forget` and `prune` lock the repository** for themselves. A backup or a restore that starts meanwhile fails, unless it's told to wait with `--retry-lock`. It then looks again after 5 seconds, and later once a minute ([lock.go](https://github.com/restic/restic/blob/v0.20.0/internal/repository/lock.go#L36-L39)). `check` also works with `--no-lock`: 22 full checks beside 25 backups gave no false error here.
- **A lock whose restic is gone stays,** and `--retry-lock` waits for it in vain. `unlock` removes it once nobody has renewed it for 30 minutes ([lock_file.go](https://github.com/restic/restic/blob/v0.20.0/internal/repository/lock_file.go)). A backup that was asleep that long goes on if its lock is still there, and fails if it's gone.
- **`forget` keeps the oldest backup too** while there are fewer days or months than its rule asks for ([forget](https://github.com/restic/restic/blob/v0.20.0/doc/060_forget.rst)). Only its ID takes it away.
- **`find`** searches every backup for a file, and `restore` can take one file or folder from any of them ([restoring](https://github.com/restic/restic/blob/v0.20.0/doc/050_restore.rst)). `find` reads the listings of every backup: 100 seconds and 1.9 GB of memory for 14 of them, on this Mac. A restore of one file took 2 to 3 seconds.
- **`restore --verify`** reads the restored files again and compares their checksums with the backup's.
- **Over SFTP, where the files on the server belong to another account,** restic stops with `permission denied`. `-o sftp.command="ssh <host> sudo /usr/lib/openssh/sftp-server"` starts the server's end as root ([restic's docs](https://github.com/restic/restic/blob/v0.20.0/doc/030_preparing_a_new_repo.rst)). With `--no-lock` nothing is written there (both seen here on 2026-12-25).
- **`latest` is the newest backup of all,** whatever it holds. With more than one set, `--path` has to pick one. Without it, a restore of the home folder from the backup of `~/Library/Containers` brings back only that folder, without an error (a dry run here).
- **Names are patterns,** in `find` and in `--include`: `[`, `]`, `*` and `?` don't stand for themselves. `--include "/a [1].txt"` restores nothing, without an error, and `"/a ?1?.txt"` finds the file. Through resticprofile the shell fills them in as well, from the current folder ([arg.go](https://github.com/creativeprojects/resticprofile/blob/v0.35.0/shell/arg.go)). From a folder with two matching files a search found 49 names here, and from `/` it found 123.
- **Its releases for Linux are bare `.bz2` files,** and it has no `--version`, only `version`.
- **`prune`** can repack partly used files, within a limit you set. That rewrites some live data, which ZFS snapshots then keep.
- **Compression** goes up to zstd `max`: about 2.6% smaller and 85% slower on a system drive ([forum](https://forum.restic.net/t/compression-tested-on-windows-excellent-results/5022)).
