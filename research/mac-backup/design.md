# Design: restic to backup-01, copied to offsite-nas

**The owner chose restic on 2026-12-21. The Mac backs up every hour since 2026-12-23, and backup-01 checks the backups by itself since 2026-12-24. Since that day Grafana also tells the owner when new ones stop coming. Since 2026-12-25 offsite-nas has a copy, renewed every night.** The signing test ran on macOS 27.2 ([mac-file-access.md](mac-file-access.md)), and the build keeps the access the way it showed: every new resticprofile is signed, through a topgrade hook. If restic stops working out, the CCC build is in [mac-copy-apps.md](mac-copy-apps.md). Facts are from this repo and the tools' docs as of 2026-12-21. Sources are in [restic.md](restic.md). **[I]** marks inference.

## What's there now

- **backup-01:** Debian 13, Intel N150. Pool `backups` is 20 TiB, 76% used, with 4.70 TiB free on 2026-12-20.
- **offsite-nas:** pool of 14.5 TiB, 79% used, 2.98 TiB free. It sleeps between nightly runs.
- **The Mac:** 319 GB to back up, in 1.37 million files, by the first backup on 2026-12-23. It took 1 hour 16 minutes and stored 202 GB. Since then more is left out and `~/Library/Containers` is backed up by itself, so an hourly backup is 125 GB in 677,000 files, and the daily one 2.2 GB in 14,210 files. Together the newest take about 71 GB on backup-01, and the whole repository had 77 GB after the first cleanup. The 331 GB in [churn.md](churn.md) was measured on 2026-12-21 with a shorter list of what's left out, by a shell that couldn't read everything.
- **Already here to reuse:** sanoid and the 04:00 syncoid job (`ansible/playbook-backup-01.yaml`, "Configure sanoid" and "Configure syncoid to offsite-nas"), the `textfile_collector` and `github_release_install` roles, Grafana's backup alerts (`rules-backup.yaml`), and Healthchecks.

## The Mac

In this repo: `ansible/playbook-macbook-pro-01.yaml` runs on the Mac itself, as `playbook-surface-duo.yaml` does, through the role `restic_client_macos`.

- **The programs:** restic and resticprofile from Homebrew, upgraded by topgrade like everything else.
- **The certificate:** self-signed, for code signing, in the login keychain, valid for ten years. The role makes it with a script where it's missing. A new certificate means granting the access again [I].
- **The signed copy:** `~/.local/libexec/restic-backup/resticprofile`, resticprofile signed with the certificate under the identifier `local.backup.resticprofile`. It holds the Full Disk Access, and restic inherits it ([mac-file-access.md](mac-file-access.md)). After every topgrade run, a hook signs the new version the same way, and checks it before it replaces the copy.
- **The job:** `local.resticprofile.home.backup`, a launchd agent that starts the signed copy at every full hour. resticprofile makes it, in the login's own domain, `gui/<uid>`. launchd starts a missed run at the next wake (`man launchd.plist`). resticprofile's `prevent-sleep` keeps the Mac awake during a run, except on battery or with the lid closed. A run takes under a minute at home, stores what changed, and is added to `~/Library/Logs/restic-backup.log`.
- **`~/Library/Containers` has a job of its own,** `local.resticprofile.containers.backup`, every day at 12:30, and the hourly one leaves it out. That folder's listing is 532 MB, and restic stores it again at every change ([churn.md](churn.md#what-the-backup-measured)). The apps' data in it, mostly Safari's tabs and website data, can be up to a day old in the backup. Its log is `~/Library/Logs/restic-backup-containers.log`.
- **Access:** Full Disk Access for the signed copy, granted on macOS 27.2. No Local Network access: macOS takes it away at every new version, so the job uses only tailnet names. After the update to 27.3 the access is removed and granted again. Nothing relies on a permission carried over from an older macOS.
- **The repository:** restic's REST server on backup-01, by its tailnet name. Every backup goes through WireGuard, at home too, though backup-01 is on the same 2.5GbE LAN. That shows most on the first backup and on big restores. The owner's own Mac app is to fix it.
- **The passwords:** one encrypts the backups, and one is the login to backup-01. Both come from the vault, in files only the Mac's user can read, and are in a `Home Lab` 1Password item. Without the first, nobody can read the backup. The login is in a file because resticprofile would copy it from the environment into launchd's job ([restic.md](restic.md)). The keychain wouldn't protect it any better from programs running as the same user [I].
- **Reporting:** resticprofile pings Healthchecks after every run, as a success or a failure, at a tailnet name, the way Scrutiny has one, with `ALLOWED_HOSTS` listing it ([docs](https://healthchecks.io/docs/self_hosted_configuration/)). Its LAN address would need the Local Network access that the signed copy loses at every new version. A file it couldn't read counts as a failure, which is the default. Leave `no-error-on-warning` off. Each job has its check, `macbook-pro-01-backup` (`0 * * * *`) and `macbook-pro-01-containers` (`30 12 * * *`), both with 2 days of grace. They are declared in `ansible/host_vars/macbook-pro-01/vars.yaml`, and Ansible makes them (`ansible/roles/healthchecks_checks`). Healthchecks counts the grace from a run's start too, so a shorter one would alert when the Mac falls asleep during a run. A paused check starts again at the next ping.
- **Left out,** in the playbook's list:
  - `~/Library/Caches` and `~/Library/CloudStorage`;
  - OrbStack's data, whose file claims to be 8 TB, and `~/OrbStack`, a network mount of the same data;
  - the personal folder named in the task file. Its name comes from the vault;
  - what already reaches backup-01 through nas-01: the Photos library, since everything in it is in Immich (the owner, 2026-12-22), and `~/Syncthing`. This Mac has no Nextcloud;
  - by the owner's choice on 2026-12-23: macOS's moving wallpapers (36 GB), which it downloads again, and the backup of a device made on this Mac (74 GB), which is nowhere else;
  - also by the owner's choice that day: 188 GB that comes back by itself or can be made again (below);
  - what can't be read, or every run fails: six items that belong to root or that nobody may open, such as Adobe's licences, and macOS's own files that restic can't open, some while the screen is locked and Siri's speech models at any time ([mac-file-access.md](mac-file-access.md)).
- **Files that are only in iCloud:** skip them with `exclude-cloud-files`. Otherwise restic downloads them all ([restic.md](restic.md)). On 2026-12-23 it skipped 2,003 files and 20 folders, and downloaded nothing. They have no backup here.

### Left out because it comes back

72 entries with 677,000 files, half of all the backup had. Each passed three tests:
- the app or macOS makes or downloads it again;
- a source, a mark of macOS or the app, or what's in the folder says so. Where only its name does, it says [I];
- settings and own files are in another folder, which is backed up.

Sizes are as the 11:00 backup of 2026-12-23 counted them.

| What | GB | Why it isn't needed |
|---|---|---|
| A map project's output, `~/Projects/meshtastic-maps/work` | 79.2 | The project's scripts make it again in about 2 hours, from newer map data. |
| LM Studio's models and engines | 36.7 | Downloads. Its chats, presets and plug-ins are backed up. |
| Fusion's `webdeploy` | 18.6 | The program itself, in two versions. Designs that aren't uploaded yet are in `Autodesk Fusion 360`. |
| Claude's virtual machine and program copies | 14.2 | The app downloads them; Anthropic calls the machine's files a ["cached copy"](https://claude.com/docs/third-party/claude-desktop/data-storage.md). `sessiondata.img`, with the tasks' files, is backed up. |
| `~/.cache`, and packages of npm, NuGet and Go | 8.9 | Kept to save downloading them again ([XDG](https://specifications.freedesktop.org/basedir/latest/), [npm](https://docs.npmjs.com/cli/v11/configuring-npm/folders), [NuGet](https://learn.microsoft.com/en-us/nuget/consume-packages/managing-the-global-packages-and-cache-folders), [Go](https://go.dev/ref/mod)). |
| Program copies, downloads, caches and logs of Discord, Slack, VS Code, Steam, Signal and Claude | 8.9 | The apps fetch them again, such as [VS Code's last 20 extension downloads](https://github.com/microsoft/vscode/blob/main/src/vs/platform/extensionManagement/node/extensionDownloader.ts). Their settings, logins and drafts are in other folders. |
| Xcode's `iOS DeviceSupport` | 6.1 | Xcode copies it from a connected iPhone. Apple has told people to [delete it](https://developer.apple.com/documentation/xcode-release-notes/xcode-12_2-release-notes). |
| Caches, temporary files and logs of sandboxed apps | 4.8 | ["Apps should never rely on the existence of cache files"](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/FileSystemProgrammingGuide/MacOSXDirectories/MacOSXDirectories.html). Carbon Copy Cloner [leaves the same caches out](https://bombich.com/kb/ccc6/some-files-and-folders-are-automatically-excluded-from-backup-task). |
| BambuStudio's logs, and plug-ins and profiles it and OrcaSlicer downloaded | 2.8 | It keeps [30 logs](https://github.com/bambulab/BambuStudio/blob/master/src/slic3r/GUI/GUI_App.hpp) of up to [100 MB](https://github.com/bambulab/BambuStudio/blob/master/src/libslic3r/LogSink.cpp). Own presets are in `user`. |
| What macOS works out from other data | 2.7 | macOS marks `Biome`, `PersonalizationPortrait`, `Suggestions`, `Trial` and its hidden library of shared photos. The rest is data for suggestions, a search index and compiled models [I]. Some weeks of app-usage history go with `Biome`. |
| Downloads of Camera Raw, RetroArch, Sikarugir and Teams | 1.8 | Adobe tells people to [delete the AI models](https://community.adobe.com/bug-reports-674/ai-model-downloading-errors-none-of-my-masks-will-update-and-i-keep-getting-a-downloading-error-1656807), RetroArch has an [updater](https://docs.libretro.com/guides/xmb-menu-map/), and Teams marks its folder. |
| Previews of Messages and Safari, older downloaded wallpapers | 1.0 | Caches by their names [I]. |
| iStat's graphs, Syncthing's index, Reeder's articles | 0.9 | Rewritten all the time. iStat marks its folder and [can delete it](https://bjango.com/help/istatmenus7/deletedatabase/). Reeder syncs with FreshRSS (the owner). For Syncthing, see below. |
| Downloaded podcast episodes | 0.8 | Downloaded again, as long as they're offered. |
| Logs outside the sandboxed apps | 0.6 | Nobody needs an old one back. |

**Never restore an old Syncthing index.** When it and the files are from different times, Syncthing may delete files, as [its forum](https://forum.syncthing.net/t/indexdb-can-a-backup-version-be-restored-while-new-files-were-created-deleted/21432) warns. Without an index it reads the folders again.

**Backed up on purpose,** though it looks like something macOS or an app makes again:
- `~/Library/Daemon Containers`, apart from the models, index and caches in it: [Siri's chats](http://www.swiftforensics.com/2026/11/siri-app-conversations.html) are there since macOS 27.
- `~/Library/Containers/com.apple.AMPArtworkAgent`: [covers added by hand](https://kirkville.com/where-the-catalina-music-app-stores-album-artwork/) are among its pictures.
- `~/Library/HTTPStorages`: it can hold the logins of apps [I].
- RetroArch's `shaders`, `cht` and `overlays`: [own ones are saved among the downloaded ones](https://docs.libretro.com/guides/shaders/). The same goes for Sikarugir's `Engines` [I].
- Steam's `appcache`: achievements earned offline may wait there [I].
- The website data of Safari and Chromium: logins and drafts.

The mark is the extended attribute `com.apple.metadata:com_apple_backup_excludeItem`. restic 0.20.0 has no option that follows it, so the list has paths.

## backup-01

- **Dataset:** `backups/restic`, with `atime=off` and `refquota=2T`. restic writes each file once and never touches it again, so none of PBS's snapshot waste applies.
- **Server:** Debian's `restic-rest-server`, listening on the tailnet address, append-only, with a user for this Mac. The Mac can add backups but can't delete them.
- **The newest restic for its own jobs,** through `github_release_install`. Debian's 0.18 is older than the Mac's.
- **The repository password** in a file that only root can read, from the vault. systemd gives each job a copy while it runs. So whoever is root on backup-01 can read the backups.

### What runs by itself

The role `restic_maintenance` sets up the first three, as the user the repository belongs to.

| When | What | What it proves |
|---|---|---|
| Sunday, 08:30 | the cleanup: `forget` by the rules below, then `prune`, then `check` | old backups are cleared, and what's left is complete |
| Sunday, 10:30 | a test restore, below | files come back, and macOS is still letting restic in |
| The 20th, 09:30 | `check --read-data` | every stored byte, of every version, is intact. The weekly `check` doesn't see a changed byte in a file's content |
| Second Sunday, 00:24 | the pool's ZFS scrub | the disks |

Each of the three pings its own Healthchecks check, declared in the `host_vars` of backup-01, so a job that stops running raises an alert too. On their first run, on 2026-12-24, the cleanup took 4½ minutes, the test restore 36 seconds and the full read 7 minutes.

**The home folder and `~/Library/Containers` are two sets,** each with a rule of its own: 30 daily and 12 monthly backups of the home folder stay, and 7 daily and 3 monthly of `~/Library/Containers`. So the hourly ones are there until the next Sunday, and then only the last of each day. Each backup of `~/Library/Containers` has a listing of its own, on backup-01, on offsite-nas and in restic's cache on the Mac: 5 GB, where 30 and 12 would be 22 GB.

**restic also keeps the oldest backup** while there are fewer days or months than the rule asks for, so for up to a year. The first five, from before noon on 2026-12-23, held 131 GB that is left out since. They were forgotten by their IDs on 2026-12-24 (`ansible/playbook-backup-01-forget-restic-backups.yaml`).

**Only the cleanup locks the repository.** The first one held the lock for 4 minutes while it cleared 125 GiB, and a usual week has far less to clear [I]. The Mac's backup waits for it. The other two only read, and backups and restores go on beside them. A Mac that falls asleep during a backup leaves its lock behind and finishes when it wakes, so the cleanup waits up to 12 hours for it. After that it removes the lock, and that one backup fails when the Mac wakes. The next one is fine.

**The cleanup deletes nothing without a ZFS snapshot** from the last 48 hours, since that is what undoes it.

**The test restore** takes the newest backup of each set, and one about a month old. Until a set is that old, its oldest backup stands in. From each it restores databases that macOS protects, into memory, and they are deleted right after: Messages, Safari's and Chromium's history, and from `~/Library/Containers` Safari's list of tabs. It checks that:
- the databases are there, and in the newest backup at least one has changed in the 7 days before it;
- each opens and passes SQLite's `PRAGMA integrity_check`. restic reads files that are in use, so one can be saved half-written. A broken one is looked up in the two backups before, and only when those are broken too does the job fail;
- the newest backup hasn't lost more than a tenth of the files of the one about a week before.

### Snapshots and the offsite copy

- **On backup-01:** 14 daily ZFS snapshots, taken at 18:00 in winter and 19:00 in summer (sanoid works in UTC). They undo a bad cleanup, whose own check comes right after it. What a cleanup frees comes back when the last snapshot from before it is gone, two weeks later.
- **On offsite-nas:** a copy of the dataset, sent every night by backup-01's 04:00 job, right after PBS's (`ansible/playbook-backup-01.yaml`, "Configure syncoid to offsite-nas"). It carries the ZFS snapshot of 18:00 the evening before. Two dailies stay there (`ansible/files/offsite-nas/sanoid.conf`), because the next night needs the last one. The history is restic's. offsite-nas switches itself off once both copies are in. The first copy, on 2026-12-25, was 80 GB in 2 hours 34 minutes. What changed from 24 to 25 December was 2.4 GB.
- **The first ZFS snapshot on backup-01,** from right before the first cleanup, still held the 125 GiB that the cleanup had cleared. The owner deleted it on 2026-12-25, so that it didn't go offsite.

### Alerts in Grafana

Both are in `ansible/files/docker-01/grafana/provisioning/alerting/rules-backup.yaml`.

- **No new backup for 48 hours** (`restic-backup-stale`), for each of the two sets by itself. It takes the time of a set's newest backup from the same numbers as the dashboard. So it goes by what has arrived on backup-01, and neither the Mac nor Healthchecks has to say anything. When backup-01 has reported no backups for a day, the same alert comes with a text that says so. A restart, or an outage of less than a day, is no alarm and doesn't end one.
- **A scrub more than 40 days old** (`zfs-scrub-stale`), for every pool here since 2026-12-22, backup-01's included.

The first was set off on purpose on 2026-12-24, with a limit of 0 hours. Its message and the all-clear reached the owner's phone.

### The dashboard in Grafana

`Restic Backups` (`ansible/files/docker-01/grafana/dashboards/restic-backups.json`) shows for each of the two sets when the last backup was, what each one stored, and its new and changed files. It also shows the space on backup-01, how much the cleanups freed, and whether the jobs ran, as Healthchecks has it.

- **The numbers are restic's own,** from its list of the backups in the repository. The role `textfile_collector_restic` reads that on backup-01 every 5 minutes, and Prometheus collects it.
- **Prometheus keeps 15 days.** So the hourly backups that a cleanup deleted stay in the graphs that long. After that only the ones that were kept are left.
- **It has the panels of [resticprofile's dashboard](https://github.com/creativeprojects/resticprofile/tree/master/contrib/grafana),** which itself would show nothing here. It reads logs from Loki, a log store that isn't here, and looks for text that restic 0.20 doesn't print.
- **resticprofile's own metrics for Prometheus stay off.** With them, more than 64 KiB of errors hangs a run, as with its status file ([restic.md](restic.md)).

## If something goes wrong, you hear about it

| What happens | How | Within |
|---|---|---|
| macOS blocks some files, or drops the access | the run fails, and ResticBar says so on the Mac and through Pushover | an hour or so |
| The Mac can't reach backup-01 | the same | an hour or so, and restic's 15 minutes |
| ResticBar stops, or the keychain doesn't give it its keys | Healthchecks, which gets a ping after each successful run, and Grafana from backup-01's side | 2 days |
| A stored backup is damaged or incomplete | the weekly and monthly checks | a month |
| A database is damaged, or gone from the backup | the test restore, for the four it opens | a week |
| The checks themselves stop | their Healthchecks checks | a day after the run that didn't come |
| The ZFS snapshots stop | the cleanup, which then fails | a week |
| The nightly copy to offsite-nas fails, or doesn't come | its Healthchecks check, `syncoid - backup-01/restic -> offsite-nas/restic` | at once, or by noon |
| backup-01 stops reporting the backups to Grafana | Grafana | a day |

**Healthchecks alerts only when a check changes,** once when it goes down and once when it's up again. While a job's check is down, another failure of that job brings no message, unless its account settings have reminders by email switched on. If the access were lost meanwhile, Sunday's test restore would be the first to notice. So a failure that comes back every hour has to be fixed, even a harmless one.

**When docker-01 itself is down,** Healthchecks and Grafana are gone with it. healthchecks.io, outside the house, then says so after 2 hours, and also when only one of them is dead (`ansible/roles/dead_mans_switch/README.md`).

Away from home, the backup keeps running over the tailnet.

**For a pause of some days there is "Pause For" in ResticBar's menu.** ResticBar then runs `ansible/files/macbook-pro-01/backup-pause.sh.j2`, which silences Grafana's alert until two hours after the pause and pauses the two checks in Healthchecks. When the pause ends, each check starts again with its backup's next ping. If no backup succeeds any more, the checks stay paused, and Grafana's alert is the one that says so.

**If the Mac stays off without a pause, both alert.** Say it goes off on a Friday at 18:00:
- Grafana writes on Sunday at 12:45 and 18:15, then every 12 hours until the Mac is back. That's 11 messages in a week. The Silence link in a message stops them until a chosen day, for the one set that the message is about.
- Healthchecks writes once for each of its two checks, on Sunday at 19:00 and on Monday at 12:30.

The owner chose 48 hours over 72, which would have kept Grafana quiet only on trips of up to three days.

## Getting files back

ResticBar, the owner's Mac app, has made the backups since 2026-12-28, in place of the jobs described [above](#the-mac). Its window has all of them and brings files back: click its icon in the menu bar, then "Backups…". How far back they go is under [What runs by itself](#what-runs-by-itself).

| You need | What you do |
|---|---|
| A file or a folder, and you know where it was | Pick a backup in the sidebar and go to the folder. "On This Mac" says what is `Missing` here now, or `Different`. A click on another backup shows the same folder as it was then. |
| A file, and you know a part of its name | Type that into the search field and press Return. It searches the picked backup, in about 7 seconds. "All Home Backups", in the line that then shows under the toolbar, searches all of them, and the sidebar keeps only the ones with results. For 115 backups that took 3 minutes. |
| An older version of a file | Select the file and click through the backups: each shows the date and size it had then. The space bar shows what is in it. |
| Something in `~/Library/Containers` | The same, in the backups under "Containers". Until 22:25 on 2026-12-23 it's in those of the home folder. |
| Files on a new Mac | [Below](#on-a-new-mac). |
| Files when backup-01 is dead | [From offsite-nas](#from-offsite-nas). It has everything up to 18:00 the evening before its last copy. |

**"Restore…" brings back what is selected,** or the folder that is shown, into a new folder in `~/Restored`, and compares every file with the backup. It never writes over files that are there. To put a file back in its place, drag it there in Finder, which asks before it replaces one. Delete the folder in `~/Restored` afterwards, or the next hourly backup takes it along. On Sundays from 08:30 the cleanup locks the repository for some minutes, and a restore waits for it by itself.

**What restored files lose:** file flags, such as locked and hidden, ACLs, and the creation date, which becomes the date of the last change. Contents, that date, permissions and Finder tags come back, and so do the other extended attributes (seen on 2026-12-24, restic 0.20.0, macOS 27.2). A link gets the time of the restore as its date (seen on 2026-12-29).

### In a terminal

For when the window doesn't open, and for what it doesn't do, such as comparing two backups. A program inside ResticBar runs any restic command with the repository and its password. It reads both from the login keychain. Over ssh that is usually locked, and the program refuses.

```bash
# The backups of the home folder, the newest last. The first column is the ID that the other commands take.
/Applications/ResticBar.app/Contents/MacOS/resticbar-helper restic snapshots --path ~

# Every backup that has a file, the newest first, with the file's size, date and path.
/Applications/ResticBar.app/Contents/MacOS/resticbar-helper restic find --long --ignore-case "*budget*"

# That file from one backup, into a new folder.
/Applications/ResticBar.app/Contents/MacOS/resticbar-helper restic restore "0123abcd:$HOME/Documents" --include "/budget.xlsx" --target ~/Restored/budget

# A whole folder as it was.
/Applications/ResticBar.app/Contents/MacOS/resticbar-helper restic restore "0123abcd:$HOME/Documents" --target ~/Restored/documents

# What is new, changed and gone from one backup to a later one.
/Applications/ResticBar.app/Contents/MacOS/resticbar-helper restic diff 0123abcd 4567cdef
```

- **Restore into a folder that isn't there yet:** restic overwrites files of the same name.
- **`find` reads one backup after the other,** about 6 seconds each, so a quarter of an hour for 150. With `--snapshot 0123abcd` it looks in one.
- **In a name with `[`, `*` or `?`,** type a `\` before each of them. Otherwise restic may bring back other files, or none, and then says only `Restored 0 files/dirs`.
- **On Sundays from 08:30,** during the cleanup, a command stops with `repository is already locked exclusively`. With `--retry-lock 1h` at its end it waits instead, and goes on within a minute of the cleanup being done with it (both seen on 2026-12-24).
- **If this program doesn't run either,** the steps for [a new Mac](#on-a-new-mac) work on this one too.

### On a new Mac

1. Install 1Password, Tailscale and [Homebrew](https://brew.sh), and sign in to the first two. In 1Password, under Settings > Developer, select "Integrate with 1Password CLI" ([its docs](https://developer.1password.com/docs/cli/get-started/)). Then `brew install restic 1password-cli`.
2. Make a file `restic.env` with these lines. No password is in it: `op` gets them from 1Password.
   ```
   RESTIC_REPOSITORY="rest:http://backup-01:8000/macbook-pro-01/"
   RESTIC_REST_USERNAME="macbook-pro-01"
   RESTIC_REST_PASSWORD="op://Home Lab/Restic - macbook-pro-01/rest-server password"
   RESTIC_PASSWORD="op://Home Lab/Restic - macbook-pro-01/password"
   ```
3. `op run --env-file restic.env -- restic snapshots --latest 1` shows the newest backup of both sets, the home folder and `~/Library/Containers`.
4. Restore both, 127 GB together, or only a folder, such as `latest:/Users/andy/Documents`. `--path` picks the set: without it, `latest` is whichever ran last, and the home folder may come back with nothing but `~/Library/Containers` in it.
   ```bash
   op run --env-file restic.env -- caffeinate -i restic restore latest:/Users/andy --path /Users/andy --target ~/Restore
   op run --env-file restic.env -- caffeinate -i restic restore latest:/Users/andy/Library/Containers --path /Users/andy/Library/Containers --target ~/Restore/Library/Containers
   ```

A new Mac first downloads about 0.1 GB of restic's index and listings, and for anything in `~/Library/Containers` another 0.6 GB, nearly all of it that folder's listing. The login keychain won't work there: since macOS 26.4 it can't be unlocked on another Mac.

### From offsite-nas

For when backup-01 is dead. None of this needs backup-01.

1. **Wake offsite-nas.** It is off except at night. With nas-01 still there, this wakes it, and it answers a minute later:
   ```bash
   ssh nas-01 "sudo /usr/local/bin/remote_power_control --profile offsite offsite-nas.<tailnet> pikvm on"
   ```
   Without nas-01, its power button can be pressed from the web page of offsite-pikvm, in the ATX menu. offsite-nas switches itself off 12 hours after it started, also in the middle of a restore. `ssh offsite-nas sudo touch /run/shutdown_tracker/pause` keeps it on until it restarts.
2. **See what's there.** The files belong to an account of backup-01, and a normal login may not read them. So the `sftp.command` starts offsite-nas's SFTP server with sudo. `--no-lock` keeps restic from writing anything there.
   ```bash
   restic -r sftp:offsite-nas:/mnt/backups/restic/macbook-pro-01 -o sftp.command="ssh offsite-nas sudo /usr/lib/openssh/sftp-server" --password-file ~/.config/resticprofile/password --no-lock snapshots --latest 1
   ```
3. **Restore.** Everything before `snapshots` stays the same, and then `restore latest:/Users/andy/Documents --path /Users/andy --target ~/Restore`. `--path` picks the set, as [above](#on-a-new-mac).

**On a new Mac,** leave out `--password-file`. restic then asks for the password, which is in 1Password, in `Restic - macbook-pro-01`. offsite-nas lets in only ssh keys it knows (`ssh_authorized_keys_present` in `ansible/group_vars/all/vars.yaml`), so add the new Mac's to `~/.ssh/authorized_keys` there from a device on that list, such as the phone. The playbook that adds keys can't do it: it needs such a key itself. Put the login's name in front of `offsite-nas`: it's in 1Password too. Not tried.

**When backup-01 is alive but its backups are damaged,** stop its nightly copies first, or the next night brings the damage to offsite-nas: `ssh backup-01 sudo systemctl stop syncoid-offsite-nas-all.timer`. That stops PBS's copy too, and `start` brings both back. offsite-nas has the two evenings before as ZFS snapshots, in `/mnt/backups/restic/.zfs/snapshot/`, and backup-01 has up to 14 of its own.

**Proving it:** in the window, the owner made five restores on 2026-12-30 and 2026-12-31, one of them of a folder with 397 files, and one that was stopped twice and then finished. The four files that were compared have the checksum, size, date and permissions of their originals. They also searched one backup and all of them, and opened a file in Quick Look. Not tried there: something from `~/Library/Containers`. The commands for the terminal were run on 2027-01-01. An older version of a file, a folder of 11 files and a file from `~/Library/Containers` came back byte for byte. The new Mac's steps were done on 2026-12-24 on this one, with an empty cache and only the passwords from 1Password, and every file was the same as its original by checksum. Not tried: a Mac that's really new, and restoring everything at once, except as a dry run. The steps from offsite-nas were done on 2026-12-25, from its first copy: a folder of 228 files and 205 MiB came back in 49 seconds, every file the same by checksum, with an empty cache. This Mac was on the same network as offsite-nas. From elsewhere it depends on the upload at the offsite location, which wasn't measured. The weekly test restore goes on checking backup-01's own repository. The copy on offsite-nas is checked by ZFS alone, as it arrives and at the pool's monthly scrub.

## Order of work

1. The signing test. **Passed on 2026-12-21, on macOS 27.2.**
2. The Mac's side: the certificate, the signed copy of resticprofile and topgrade's hook, from the role and the playbook. **Done on 2026-12-21, on macOS 27.2.**
3. backup-01's side: restic's REST server, its dataset and the repository, in a new role with a README. **Done on 2026-12-22.**
4. Healthchecks by its tailnet name. **Done on 2026-12-22.**
5. The Mac's jobs. **Done on 2026-12-23,** with `~/Library/Containers` in a daily one of its own.
6. The recovery steps by hand, once, except the restore from offsite-nas's copy. **Done on 2026-12-24.**
7. The checks on backup-01: the cleanup, the test restore and the full read, on their timers. **Done on 2026-12-24.**
8. The alert in Grafana, set off once on purpose. The Mac's own Healthchecks check had gone off by itself on 2026-12-23, and both of its messages came. **Done on 2026-12-24.**
   The dashboard in Grafana is up. **Done on 2026-12-24.**
9. The offsite copy, every night, and a restore from it by hand. **Done on 2026-12-25.**
10. Remove Time Machine's destination from the Mac. **Done by the owner on 2026-12-22.** Its share on backup-01 was removed the same day, and the owner had deleted its dataset, `backups/timemachine`, by 2026-12-25.
11. Whenever the Mac moves to macOS 27.3: remove the signed copy's access and grant it again, then the signing tests again. If the fresh grant is refused, the Mac app comes forward.
12. The owner's Mac app, as an Xcode project: over the LAN at home, pausing while they travel, holding its own permissions. restic still writes and checks the backups.
