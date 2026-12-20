# SnapRAID 15 and SnapRAID Daemon on nas-01

Researched 2026-10-22. **[I]** marks inference.

Sources:

- `amadvance/snapraid` at tag `v15.0`, and `amadvance/snapraid-daemon` at `v2.0`:
  - `HISTORY`, `doc/snapraid.txt`, `doc/snapraidd.txt`;
  - the example configs;
  - the source files cited by line. Paths under `cmdline/` are snapraid v15.0, unless a version is given. All
    other `.c` paths are snapraid-daemon v2.0.
- The release `.deb`s, unpacked in memory.
- snapraid#41, the snapraid-btrfs README, and snapper's manual and source.
- For conffile handling: dpkg 1.22.21, apt 3.0.3, and this repo's `roles/github_release_install/`.

## What nas-01 runs today

- **SnapRAID 12.2,** installed by `ironicbadger.snapraid` into `/usr/local/bin`.
- **12 btrfs data disks,** each configured as `data dN /mnt/data/dataNN` on a `subvol=/data` mount
  (`files/nas-01/fstab:20-31`).
- **2 ext4 parity disks.**
- **4 content copies:** on the `scsi1` disk, on the depot, and on the content subvolumes of data03 and data08
  (`files/nas-01/snapraid.conf:8-11`).
- **The nightly run:** `snapraid-btrfs-runner`, at 04:00 ±15 min, drives `snapraid-btrfs`.
  - It snapshots each disk through snapper.
  - It syncs against those snapshots.
  - It then scrubs 12% of the blocks older than 10 days.
  - It uses a delete threshold of 250, sends email on error, and pings Healthchecks check `f0c3f38e…` through
    `healthchecks@.service` units.

## SnapRAID 15.0 (released 2026-10-16)

- **`snapshot`** is a keyword alone on its line (`snapraid.conf.example:73`; `cmdline/state.c:1524-1525`).
  - It applies to btrfs, bcachefs and ZFS data disks on Linux.
  - Parity always uses the live filesystem.
  - It needs root.
- **Three snapshots per data subvolume,** in `.snapraid/` (manual §9):
  - `scan` is taken at the start of a sync;
  - `pending` belongs to an in-progress or interrupted sync;
  - `stable` is the last completed sync.
- **Which commands read them** (§8.1): sync and scrub read the snapshots. check and fix read them for every
  disk except a `-d` target, which uses the live filesystem.
- **No external tools.** Snapshots are made with the `BTRFS_IOC_SNAP_CREATE_V2` and `BTRFS_IOC_SNAP_DESTROY`
  ioctls (`cmdline/unixapp.c:2875, 3009`). Neither btrfs-progs nor snapper is needed.
- **Disk identity stays the filesystem UUID,** read through `BTRFS_IOC_FS_INFO`, so a snapshot counts as its
  source disk (#41).
- **Content files no longer have to live inside a snapshotted subvolume** (#41).
- **A new content format, `SNAPCNT4`,** records deallocated files (`cmdline/state.c:2576-2580`).
- **`1-parity`** is still accepted as an alias of `parity` (`cmdline/state.c:77`), but it is no longer
  documented.
- **`snapraid --version`** prints `SnapRAID CLI v15.0 by Andrea Mazzoleni, https://www.snapraid.it`
  (`cmdline/snapraid.c:19-22`).
- **The `.deb`,** `snapraid_15.0-1_amd64.deb`, installs `/usr/bin/snapraid`. It has no Depends, no conffiles
  and no maintainer scripts. There is no arm64 `.deb`.

## SnapRAID Daemon 2.0 (released 2026-10-16)

- **Dependencies:** `Depends: zlib1g, libzstd1, snapraid (>= 15.0), systemd`.
- **How it runs:** as root. It runs `snapraid` as a child process (`daemon/runner.c:1408`) and parses its
  output. It never reads `snapraid.conf` itself (manual §4).
- **Maintenance** (`maintenance_schedule`): up, then sync with the touch pass and the thresholds, then scrub,
  then a report (`daemon/scheduler.c:86-127`).
- **The schedule:** daily at the given local time, matched to the exact minute, with no random delay. A run
  missed because of a daemon restart, or a clock jump of more than 5 minutes, is not made up
  (`conf.c:203-241`; `scheduler.c:536-548, 571-596, 696`).
- **Health states:** DEGRADED, PREFAIL and FAILING all suspend automatic maintenance (§5). The runner had no
  such guard.
- **`snapraidd --version`** prints `SnapRAID Daemon v2.0 by Andrea Mazzoleni, https://www.snapraid.it`
  (`daemon/daemon.c:91-94`).
- **The `.deb`,** `snapraid-daemon_2.0-1_amd64.deb`, installs:
  - `/usr/bin/snapraidd`;
  - `/etc/snapraidd.conf`, its only conffile, byte-identical to the example;
  - `snapraidd.service` and `snapraidd@.service`;
  - the UI zips.

  Its `postinst` enables and starts the service on a fresh install, and runs `try-restart` on an upgrade.
- **Reload:** `ExecReload=/bin/kill -HUP $MAINPID` (`snapraidd.service.in:16`).
  - The whole reload is rejected if it changes `sys_engine`, `sys_log_*`, `sys_shutdown_on` or
    `sys_smartignore` (`conf.c:802-815, 842-854`).
  - Running tasks keep their old settings.
  - nas-01's config sets no `sys_*` key.
- **Config ownership:** saving settings from the UI or the API rewrites `/etc/snapraidd.conf`, through a temp
  file and a rename, keeping comments (`rest.c:1102`; `conf.c:1130-1225`). The role owns the file, so the next
  playbook run reverts such changes.
- **Defaults:** for a key that is left out, the built-in default differs from the example file's value
  (`conf.c:1267-1281`). See the settings table below.

## Do they replace snapper, snapraid-btrfs and the runner? Yes

| Today | Replacement |
|---|---|
| snapper snapshot of each disk before the sync (snapraid-btrfs) | `snapshot`: scan → pending → stable |
| the runner's `cleanup = true` | automatic: only stable, pending and scan exist |
| timer at 04:00 ±15 min | `maintenance_schedule = 04:00` |
| `deletethreshold = 250` | `sync_threshold_deletes = 250` |
| no update threshold | `sync_threshold_updates = 0` |
| scrub 12% of blocks older than 10 days | `scrub_percentage = 12`, `scrub_older_than = 10` |
| `touch = false` | `touch_zero_subseconds = 0` |
| Healthchecks start, success and failure through `healthchecks@` units | `notify_start` (maintenance only), `notify_heartbeat`, `notify_result` at level error |
| email on error | the failure ping's body (README decision 5) |
| `/var/log/snapraid-btrfs-runner` | the daemon's task logs |
| snapper `ALLOW_USERS` for a non-root runner | not needed: the daemon runs as root |

**Not replaced, and not needed:**
- snapper's timeline snapshots, which the template never turned on
  (`files/nas-01/snapper_snapraid_data_template:44`);
- snapraid-btrfs's `dsync` and `pool`; the runner ran with `pool = false`.

## The content-format catch

- **15.0 refuses the old formats.** It reads only `SNAPCNT3` and `SNAPCNT4`. On `SNAPCNT1` or `SNAPCNT2` it
  exits with "Legacy content format is no longer supported. Run 'snapraid sync' with SnapRAID 14.x to upgrade
  the content file." (`cmdline/state.c` v15.0 `:2582-2590`).
- **nas-01's files are `SNAPCNT2`, confirmed live on 2026-10-22.** That matches the source: 12.2 writes
  `SNAPCNT2` unless a parity level is split or `hashsize` isn't 16 (v12.2 `:2920-2934`), and nas-01's config
  does neither.
- **No 13.x step.**
  - 13.0 still writes `SNAPCNT2` (v13.0 `:3070-3074`).
  - 14.0 is the first version to always write `SNAPCNT3` (v14.0 `:3360`).
  - 13.0, 14.0 and 14.10 all read formats 1 to 3.
  - So the path is 12.2 → one sync under 14.10 → 15.0.
- **Upstream's FAQ says an upgrade is "replace the old SnapRAID executable".** It adds: "The content file is
  updated to the new format the next time it is written, if necessary."
  - Since 14.0, a sync writes the content file only when it has to (HISTORY 14.0).
  - At v14.10 the final save runs only when `need_write` is set or when `--test-force-content-write` is passed
    (`cmdline/sync.c:1336-1338`). The flag means "Force write of the content file even if no modification is
    done" (`cmdline/snapraid.c:756-757`).
  - Under decision 2b the nightly runner's 14.10 runs do the rewrite: the sync on a night with changes, the scrub
    otherwise ("SnapRAID 14.10 under snapraid-btrfs" below). Step A4 checks every header.
- **Rollback.**
  - 12.2 reads formats 1 to 3 (v12.2 `:1793-1795`), so after the 14.10 sync the old root still works.
  - 15.0 writes `SNAPCNT4` only while dealloc records or a rebuild are pending (v15.0 `:4874-4889`).
- **Corrections to `docs/nas-01-snapraid-strategy.md:64-66`:**
  - It says "no resync", but one 14.x sync is required first.
  - It calls the format change backwards-compatible, but 12.2 refuses `SNAPCNT4`.

## The exit from snapraid-btrfs

- **The documented exit.** The snapraid-btrfs README: "Just complete a full sync, invoking SnapRAID directly and
  not via snapraid-btrfs. Then your parity files will be up to date with the live filesystem, and you can
  safely delete all snapshots".
- **That sync is `final-sync` in the reinstall playbook:** 14.10, installed in Part A, run directly as
  `snapraid -c /etc/snapraid.conf sync`. The content is already `SNAPCNT3` by then, so it needs no flag, and the
  task asserts the headers.
- **What a direct 14.10 sync does with the empty UUIDs that snapraid-btrfs recorded.** (Nightly runs through
  snapraid-btrfs skip these disks, because the current UUID on a snapshot path is empty too:
  v14.10 `state.c:1671-1674`.)
  - The disk is marked `had_empty_uuid`. No message is printed, the mapping is updated, and `need_write` is set
    (v14.10 `cmdline/state.c:1676-1696`).
  - `has_different_uuid` drops the inode set for that one scan (v14.10 `cmdline/scan.c:1630-1643`), so files
    moved since the last sync show up as a remove plus an add.
  - No "UUID is changed" warning appears when the previous UUID was empty (v14.10 `cmdline/scan.c:1973`).
  - **So expect no UUID notices,** and expect move detection to be off for this one sync.
- **Retiring snapper.** `snapper -c <cfg> delete-config` for each data disk deletes "a configuration …
  including all snapshots" (snapper(8)). On btrfs it also deletes the `.snapshots` subvolume
  (`snapper/Btrfs.cc:176-198`).
- **The runner timer goes off first** (the `stop` step), so no snapraid-btrfs run overlaps the direct sync or
  follows the snapper retirement.
- **The 14.10 binary** comes from upstream's `snapraid_14.10-1_amd64.deb`
  (sha256 `15f5fd9f639912c94daae9d75d3567b7a3fc0e18475880f972acd8d8e9e0992c`).
  - Part A installs it with `github_release_install`, pinned to `v14.10`, at `/usr/bin/snapraid`, with
    `/usr/local/bin/snapraid` linked to it. The role doesn't check that sha256.
  - It needs glibc ≤ 2.33 and `libblkid.so.1`, so it runs on 22.04.

## Layout on nas-01

- **Where `.snapraid/` lands.** The data directories are subvolume roots, so `.snapraid/` appears inside
  `/mnt/data/dataNN`. It is visible through `/mnt/storage` and the per-disk shares, just as `.snapshots/` is
  today.
- **The per-disk shares veto `/.snapraid/`** (`host_vars/nas-01/vars.yaml:27`), and the fixture in
  `tests/test-media-data-disks.yml` changes with it.
- **No nested mounts.** Snapshot mode doesn't support nested mounts or bind mounts inside a data disk (§16.2),
  and `files/nas-01/fstab` has none.
- **`exclude /.snapshots/` goes** once snapper's subvolumes are deleted. SnapRAID doesn't cross subvolumes
  (§16.1).

## Install on 26.04

- **Not from the archive.** The archive's snapraid 13.0-1 has no snapshot support, and it still writes
  `SNAPCNT2`.
- **Both `.deb`s go through `github_release_install`:**
  - `asset_patterns: {x86_64: "_amd64\\.deb$"}`, `archive_type: deb`;
  - `binary_path: /usr/bin/snapraid` or `/usr/bin/snapraidd`. For a deb the path is only checked, never
    installed to;
  - `version_regex: 'v([0-9]+\.[0-9]+)'`. The default, `([0-9]+\.[0-9]+\.[0-9]+)`, captures nothing from
    `v15.0`, so the role would reinstall on every run (`files/github_release_update.py:255-317`).
- **The first install** uses `ansible.builtin.apt` with `deb:`, which runs
  `dpkg --force-confdef --force-confold -i` (ansible-core 2.21.5 `modules/apt.py:956-962`). A config written
  before the install is kept (dpkg `src/main/configure.c:442-452`).
- **Updates go through the on-host updater,** registered in `/etc/github-release-install/<name>.env`.
  - It is run by hand. There is no timer.
  - It runs `apt-get install -y <deb>` with no `Dpkg::Options` (`files/github_release_update.py:404-424`).
  - If a conffile was changed locally and the new package changes it too, dpkg asks what to do.
    - With no terminal, the update fails with "end of file on stdin at conffile prompt" (dpkg
      `configure.c:176-180`; apt `dpkgpm.cc:1232-1233`).
    - Run by hand, the question is captured and never shown, so the update looks hung (`dpkgpm.cc:2098-2099`).
  - Upstream changed the example config at v1.9, v1.11 and v2.0rc2.
  - **Fix:** the updater passes `-o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold`, as the
    first install does. The new example then lands as `/etc/snapraidd.conf.dpkg-dist`.
- **`ironicbadger.snapraid` is dropped.** It would build 15.0 from source and install it on top of `SNAPCNT2`
  content.
- **smartmontools is required:** `snapraid smart` and the daemon's probes call `smartctl`.
- **`/etc/snapraidd.conf` is written before the daemon is installed.** `postinst` starts the service, and the
  shipped file schedules maintenance at 02:00, spins disks down after 15 minutes, and runs a touch pass.

## The daemon's network interface

- **`net_port`.** `net_port = 7627` listens on all IPv4 addresses (`snapraidd.conf.example:138`;
  `doc/snapraidd.txt:495-496`).
  - Left unset, it binds `[::1]:7627,127.0.0.1:7627` (`rest.c:3406-3409`).
  - The example's comment, which says the default is 127.0.0.1, is out of date.
- **`net_acl`.** A comma-separated list of `[+|-]IP[/MASK]` rules (example:143-149; `civetweb.c:9165-9187`).
  - The last matching rule wins, and once any rule is set the default is deny.
  - `+127.0.0.1,+172.16.0.0/12` is valid. The rule's address must be the network base address.
  - A malformed ACL applied by SIGHUP makes the daemon exit (`civetweb.c:11888`; `daemon.c:427-431, 484-496`).
- **`net_web_root`.** `commander.zip` or `brutale.zip` (both shipped), or an absolute zip or directory path. It
  is empty by default, which serves no UI (example:208-261; `conf.c:1261`).
- **`net_auth_credential`.** Format: `user:$argon2id$v=19$m=65536,t=3,p=1$SALT$HASH`, in padded base64
  (example:268-269; `rest.c:3278-3326`).
  - `snapraidd -g USER:PASS` generates it. It isn't interactive. It prints a header line, the
    `net_auth_credential = …` line and a hint (`daemon.c:21-85`).
  - It applies only to HTTP clients. 127.0.0.1 is not exempt; `/metrics` and OPTIONS requests are
    (`rest.c:3147-3155`).
- **`net_config_full_access`** defaults to 0 (`conf.c:1260`). API writes to `hook_*` and `notify_*` keys are
  then refused (`rest.c:967-1073, 1129-1135`). Reads still return those keys.
- **One listener serves the UI and the API** (`rest.c:3442-3496`).
  - Every POST and PATCH needs `Content-Type: application/json`, even with an empty body (`rest.c:314-354`).

  | Endpoint | Effect |
  |---|---|
  | `POST /snapraid/v1/maintenance` | up, sync, scrub, report. `{"ignore_thresholds":true}` skips the thresholds |
  | `POST /snapraid/v1/heal` / `undelete` | `fix -e` / `fix -m -f` |
  | `POST /snapraid/v1/schedule` | `sync`, `scrub`, `fix`, `check`, `up`, `down` and more, with any arguments and no thresholds |
  | `POST …/refresh`, `suspend_idle`, `stop`, `clear`, `hold_off`, `report` | as named |
  | `PATCH /snapraid/v2/config` | changes settings and rewrites the file |
  | `GET /snapraid/v1/array` | read-only |

## Notifications

- **Each `notify_*` is a shell command,** run by `/bin/sh -c` (`os/unix.c:1486-1488`).
  - Placeholders are substituted as plain text first (`notify.c:70-110, 161-183`), with no escaping and no
    `%%`.
  - `%s` is the subject, `%l` the level, `%n` and `%t` the ntfy priority and tag, `%h` the task name in
    lowercase, and `%c` the exit code (results only).
- **`notify_start`** fires for maintenance (scheduled or manual), heal, undelete and refresh.
  - It does not fire for `suspend_idle`, `/schedule` batches or startup (`scheduler.c:117-118, 172-173,
    340-341, 356-381, 417-418, 430-448`).
  - Its stdin is "SnapRAID <Task> task started."
- **`notify_heartbeat`** fires only after maintenance exits 0 at level info or warning. It gets no stdin
  (`notify.c:255, 395-399`).
- **`notify_result`** fires when a task's level is at least `notify_result_level` (default warning). Its stdin
  carries the report (`notify.c:199-217, 389-390`; `conf.c:1291`).
  - The levels are critical, error, warning, info and debug.
- **A sync stopped by `sync_threshold_deletes` exits 2.**
  - The daemon treats exit 2 as an error; it is a warning only for `diff`.
  - The result is "[ERROR] SnapRAID Maintenance", or CRITICAL if the array's health is bad.
  - No heartbeat is sent.
  - Sources: snapraid `cmdline/snapraid.c:1552-1559`; `elem.c:315-324, 426-429`; `runner.c:414, 567-570`.
- **nas-01's wiring:** README decision 5.

## nas-01's daemon settings

| Setting | nas-01 | Built-in default | Shipped example | Why |
|---|---|---|---|---|
| `maintenance_schedule` | `04:00` | unset (off) | `02:00` | the runner's time; syncoid runs at 02:00 and 03:00 |
| `sync_threshold_deletes` | `250` | `0` (off) | `50` | the runner's `deletethreshold` |
| `sync_threshold_updates` | `0` | `0` | `100` | the runner had none; Tdarr replaces files in bulk |
| `scrub_percentage` / `scrub_older_than` | `12` / `10` | `0` / `0` | `0.7` / `10` | the runner's scrub |
| `touch_zero_subseconds` | `0` | `0` | `1` | the runner's `touch = false` |
| `probe_interval_minutes` | `3` | `0` (off) | `3` | SMART is read only while the disks spin, and the health states need it |
| `spindown_idle_minutes` | `0` | `0` | `15` | `power_saving` sets EPC timers in the drives' firmware |
| `check_updates` | `0` | `0` | `0` | updates come through `github_release_install` |
| `net_port`, `net_acl`, `net_web_root` | `7627`, `+127.0.0.1,+172.16.0.0/12`, `commander.zip` | loopback, none, empty | — | README decision 4 |
| `net_auth_credential` | from vault | none | — | README decision 4a |
| `notify_start`, `notify_heartbeat`, `notify_result`, `notify_result_level` | Healthchecks `f0c3f38e…`; level `error` | none | — | README decision 5 |

The built-in defaults are at `conf.c:1260-1291`, and the example's values at `snapraidd.conf.example:303-413`.

## SnapRAID 15.1 and Daemon 2.1 (released 2026-10-23; checked 2026-11-15)

The install takes the latest release, so it gets these. Nothing above changes:

- **15.1** (`HISTORY`; `compare/v15.0...v15.1` touches only `cmdline/snapraid.c`, `state.c`, `state.h` and
  `unixapp.c`):
  - Synthetic per-boot device IDs from `/sys/block/*/diskseq`, so the daemon can keep history for disks without
    unique hardware IDs (`unixapp.c` `devmap`).
  - `touch`, `scrub`, `rehash` and `rewrite` now fail clearly on an array that has never been synced
    (`state_require_write_ready`). nas-01's array is synced.
  - No change to the content format, the config keywords or the version string, which is
    `SnapRAID CLI v15.1 by Andrea Mazzoleni, …`.
  - The `.deb` still has no Depends, no conffiles and no maintainer scripts.
- **Daemon 2.1** (`HISTORY`; `compare/v2.0...v2.1` touches only `daemon/parser.c`, `daemon/state.h` and both
  UIs' `ui.js`):
  - The spin-down idle timer is no longer reset for disks without unique IDs. nas-01 runs no spin-down.
  - A scrubbed-percentage display fix.
  - `touch_zero_subseconds` now needs 15.1. nas-01 sets it to 0.
  - The `.deb`'s Depends (`snapraid (>= 15.0)`), its conffile, its `postinst` and its unit are unchanged. The
    shipped `/etc/snapraidd.conf` is byte-identical to v2.0's example (sha256 `12851270…98236`).

## SnapRAID 14.10 under snapraid-btrfs (Part A; checked 2026-11-15)

Read at snapraid-btrfs master `6492a45ad55c`, snapraid-btrfs-runner master `afb83c67c61f`, and SnapRAID v12.2 and
v14.10.

- **How SnapRAID is called.**
  - The runner passes its `[snapraid] executable` to snapraid-btrfs as `--snapraid-path` (`runner:42-45, 57`).
  - snapraid-btrfs runs `"$my_snapraid" -c <tempconf> "$@"` (`btrfs:1328`), and its `-x` test follows a symlink
    (`btrfs:1108-1110`).
  - Neither script checks SnapRAID's version (`btrfs:824-826, 1473` read snapper's only).
  - The commands are `diff --quiet`, `sync --quiet`, and `scrub --quiet --plan 12 --older-than 10`. 14.10 accepts
    all their options (`cmdline/snapraid.c:666, 673-674, 699`).
- **What is parsed.**
  - snapraid-btrfs reads only `snapraid.conf` and exit codes.
  - The runner counts the first word of each `diff` line, for `add`, `remove`, `move` and `update`
    (`runner:319-321`).
  - `diff` exits 2 on differences and 0 otherwise, in both versions.
- **Config.**
  - 14.10 accepts `1-parity`, `2-parity`, `content`, `data` and `exclude` (`state.c:65, 70, 828, 901, 1328`).
  - The rewritten exclude matcher matches the same files for all 8 patterns.
- **Snapshot paths.** On Linux the UUID lookup is the same as 12.2's. A snapshot path gives an empty UUID and the
  same "UUID is unsupported" warning, which is not an error (`scan.c:1991-2001`).
- **Content format.**
  - 14.10 always writes `SNAPCNT3` (`state.c:3360`).
  - A night with changes writes it through the sync (`sync.c:1336-1338, 1572-1574`).
  - A night without changes skips the sync (`runner:333-335`). The scrub still runs, and any scrubbed block forces
    a write (`scrub.c:606, 659-660`).
  - 12.2 reads the `SNAPCNT3` header (v12.2 `state.c:1793-1795`).
- **Differences from 12.2:**
  - A file moved with the same name, size and mtime is reported as `relocate` (`scan.c:1092`), and its `remove`
    disappears (`scan.c:1738-1747`). The runner counts neither, so a moves-only night skips the sync, and moves
    don't count toward `deletethreshold`.
  - An interrupted sync now exits non-zero (`snapraid.c:2096-2111`). snapraid-btrfs's interrupt trap already
    handles that.
- **The `.deb`:** no Depends; it needs `libblkid.so.1`, and glibc up to `GLIBC_2.33`. 22.04 ships 2.35.

## First sync under 15.0

- **Before it,** run `snapraid diff` under 15.0. It should show only the changes made since the 14.10 sync. That
  is the positive control that the content and the UUIDs carried over.
- **The sync itself** creates `.snapraid/scan`, then `pending`, then `stable` on each of the 12 disks.
- **Afterwards,** `ls -d /mnt/data/data*/.snapraid/stable` lists 12 paths.
- **Triggering it by hand** needs the credential, because the API checks it on 127.0.0.1 too. The UI's
  Maintenance button is the simplest way. Otherwise the 04:00 schedule runs it.

## Risks and unknowns

- **Both releases are days old.** If 15.0 misbehaves before its first clean sync, 14.10 still reads the content.
- **The `traefik` network's subnet isn't pinned** [I]. If Docker ever hands it a 192.168.x pool, the ACL blocks
  Traefik, and the UI returns an error until the ACL gains that range.
- **Any container on a 172.16/12 bridge can reach :7627 directly,** without going through Traefik. Decision 4a's
  auth covers that.
