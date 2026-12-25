# restic_maintenance

Looks after a restic repository on the machine that keeps it. Three jobs run on timers: one clears out old backups and checks the
rest, one restores a few databases and looks at them, and one reads every stored byte. Each pings a Healthchecks check of its own.
Design: `research/mac-backup/design.md`.

## Status: Production

Deployed for the Mac's backups.

## The three jobs

| Job | What it does | What it proves |
|---|---|---|
| `restic-<name>-cleanup` | `forget` by each set's rule, `prune`, `check` | old backups are gone, and every backup that's left is complete |
| `restic-<name>-test-restore` | restores the `test_databases` of the newest backup and of one about a month old, and looks at them | files come back, they are recent, and the databases open |
| `restic-<name>-read-data` | `check --read-data` | every stored byte is intact. A plain `check` doesn't see a changed byte in a file's content |

Start one now with `sudo systemctl start restic-<name>-cleanup`. It returns when the job is done, and fails if the job does.
`journalctl -u restic-<name>-cleanup` has its log. Healthchecks gets its last 50 lines with the ping at the end.

The test restore writes to memory only (`/run`), and systemd deletes that folder when the job ends, however it ends. It prints the
databases' names, sizes and dates, nothing from inside them.

## Inputs

Required:
- `restic_maintenance_name`. Names the jobs, the password's file and the command for restic by hand. Small letters, digits and
  hyphens.
- `restic_maintenance_repository`. The repository's folder on this machine. If it's wrong, every job fails.
- `restic_maintenance_password`. The password that encrypts the backups. It's in a file that only root can read, and systemd gives each
  job a copy while it runs. So whoever is root on this machine can read the backups.
- `restic_maintenance_sets`. The sets of backups in the repository. A set is the backups of one path. Each has:
  - `path`, as `restic snapshots` shows it. With a path that has no backups, the cleanup does nothing for it, and the test restore
    fails.
  - `keep`, how many backups stay, by `last`, `hourly`, `daily`, `weekly`, `monthly` and `yearly`. A path that is in no set keeps all
    its backups.
  - `test_databases`, SQLite databases below `path` that the test restore takes. One of them has to change every week, and none may
    be missing, or the job fails.

Optional:
- `restic_maintenance_cleanup_healthchecks_uuid`, `restic_maintenance_test_restore_healthchecks_uuid` and
  `restic_maintenance_read_data_healthchecks_uuid`, no default. The checks that the jobs ping, through the role
  `healthchecks_service`, which has to come first. Without one, nobody hears that its job failed.
- `restic_maintenance_zfs_dataset`, default `""`. The ZFS dataset the repository is in. The cleanup then deletes nothing unless the
  dataset has a snapshot from the last 48 hours, which is what undoes a bad cleanup (below). Empty, nothing undoes it.
- `restic_maintenance_cleanup_on_calendar`, default `Sun *-*-* 08:30:00`, `restic_maintenance_test_restore_on_calendar`, default
  `Sun *-*-* 10:30:00`, and `restic_maintenance_read_data_on_calendar`, default `*-*-20 09:30:00`. When the jobs run, in systemd's
  form. The checks in Healthchecks have the same times as cron lines, so change both.
- `restic_maintenance_lock_wait`, default `12h`. How long the cleanup waits for a backup that is still running. The grace time of its
  check has to be longer.
- `restic_maintenance_user`, default `restic-rest-server`, Debian's user for the REST server. The user the repository's files belong
  to. With another one, the server can't read what the cleanup writes.
- `restic_maintenance_restic_path`, default `/usr/local/bin/restic`. The role installs the newest restic there, from GitHub.
- `restic_maintenance_config_dir`, default `/etc/restic-maintenance`, for the password and the test restore's settings.
- `restic_maintenance_lib_dir`, default `/usr/local/lib/restic-maintenance`, for the scripts.

## Example

From `playbook-backup-01.yaml`:

```yaml
- name: Configure restic_maintenance
  ansible.builtin.import_role:
    name: restic_maintenance
  vars:
    restic_maintenance_name: macbook-pro-01
    restic_maintenance_repository: /mnt/backups/restic/macbook-pro-01
    restic_maintenance_password: "{{ restic_maintenance_macbook_pro_01_password }}"
    restic_maintenance_zfs_dataset: backups/restic
    restic_maintenance_cleanup_on_calendar: "Sun *-*-* 08:30:00"
    restic_maintenance_test_restore_on_calendar: "Sun *-*-* 10:30:00"
    restic_maintenance_read_data_on_calendar: "*-*-20 09:30:00"
    restic_maintenance_sets:
      - path: /Users/andy
        keep: { daily: 30, monthly: 12 }
        test_databases:
          - Library/Messages/chat.db
          - Library/Safari/History.db
          - Library/Application Support/Chromium/Default/History
      - path: /Users/andy/Library/Containers
        keep: { daily: 7, monthly: 3 }
        test_databases:
          - com.apple.Safari/Data/Library/Safari/CloudTabs.db
    restic_maintenance_cleanup_healthchecks_uuid: "{{ healthchecks_checks_uuids['macbook-pro-01-backup-cleanup'] }}"
    restic_maintenance_test_restore_healthchecks_uuid: "{{ healthchecks_checks_uuids['macbook-pro-01-backup-test-restore'] }}"
    restic_maintenance_read_data_healthchecks_uuid: "{{ healthchecks_checks_uuids['macbook-pro-01-backup-read-data'] }}"
```

## Locks

`forget` and `prune` lock the repository for themselves, for some minutes a week. Meanwhile:
- a backup waits, if it was told to (`--retry-lock`, or resticprofile's `schedule-lock-wait`);
- a restore stops with `repository is already locked exclusively`. With `--retry-lock 1h` it waits.

The other two jobs only read, so they lock nothing, and backups and restores go on beside them. A cleanup that is at work goes
first.

**A computer that falls asleep during a backup leaves its lock behind,** and finishes the backup when it wakes. If the lock is gone
by then, that backup fails. So the cleanup first waits, for `restic_maintenance_lock_wait`. After that it runs `restic unlock`, which
removes only locks that nobody has renewed for 30 minutes, and goes on.

## What `forget` keeps

restic applies a rule to each path and each computer's name by itself. While there are fewer days or months than the rule asks for, it
also keeps the oldest backup. So the first one stays for up to a year with `monthly: 12`, whatever is in it. Only
`forget <ID>` takes it away: `playbook-backup-01-forget-restic-backups.yaml` does that.

## When a job fails

The ping has the end of its log, and `systemctl start` runs it again.

| The log says | What it is | What to do |
|---|---|---|
| `has no ZFS snapshot from the last 48 hours` | sanoid stopped, or the dataset lost its section in `sanoid.conf`. Nothing was deleted | `systemctl status sanoid` |
| `repository is already locked` | a backup or a restore that ran for longer than the wait | nothing, if the next run passes |
| `repository contains errors` | something stored is damaged or missing. The new backups may be fine | restic prints which command repairs it. Read its [guide](https://restic.readthedocs.io/en/stable/077_troubleshooting.html) first, and keep the ZFS snapshots from expiring |
| `isn't in`, or `none of the databases changed` | the backed-up computer no longer gives restic these files, or the program isn't used any more | look at the file on that computer. If it is gone for good, name another one in `test_databases` |
| `is broken in … and in what there is of the 2 backups before it` | the database is damaged on the computer itself, or always being written to | open it there |
| `more than a tenth are gone` | a large folder was deleted or left out, or can't be read any more | nothing, if you did that: next week it is compared with this week |

## restic by hand

`sudo restic-<name> snapshots` runs restic on the repository with its password, as the user its files belong to. A file that root
writes there can't be read by the server afterwards.

## Undoing a cleanup

A cleanup deletes for good, except from the ZFS snapshots. The one from the evening before still has every backup made until then:
- **Files from a backup that is gone:** restic reads the snapshot where it is. Put
  `--no-lock -r <the dataset's folder>/.zfs/snapshot/<snapshot>/<the repository's folder>` after `sudo restic-<name>`, then `snapshots`
  or `restore`.
- **Everything as it was:** stop the REST server, roll the dataset back to that snapshot, and start the server again. The backups made
  since then are gone, and the next one goes on from there.

The space that a cleanup frees comes back once the last ZFS snapshot from before it has expired.

## Tests

```
cd ansible
.venv/bin/pytest roles/restic_maintenance/tests/ -q   # the test restore, on made-up backups
tests/restic-maintenance/run.sh                       # the jobs under systemd, on a Debian 13 stand-in
```
