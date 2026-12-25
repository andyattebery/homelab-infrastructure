# restic-maintenance harness

Runs the role `restic_maintenance` on a Debian 13 stand-in with systemd, on a year of made-up backups, and
`playbook-backup-01-forget-restic-backups.yaml` with it. It answers what a test of the scripts alone can't: do the units do what they
say, with the rights they have, on a repository that a REST server goes on using?

## Running it

```
cd ansible
tests/restic-maintenance/run.sh          # both parts, side by side, in about two minutes
tests/restic-maintenance/run.sh jobs     # one part, with its lines as they come
```

It needs Docker running, `community.docker` (in `requirements.yaml`) and the internet: the role installs restic's newest release, with
one request to GitHub for each run of the roles. `out/role.log` and `out/jobs.log` keep what a check that failed printed.

## What is real and what isn't

- **Real:** the roles `restic_maintenance`, `restic_rest_server`, `healthchecks_service` and `github_release_install`, the playbook, restic,
  Debian's REST server, and systemd.
- **Made up:** a computer called laptop. `machine.py` makes its files, with real SQLite databases, and backs them up through the server,
  with dates over the last year.
- **Stand-ins:** `machine.py pings` takes the pings that Healthchecks would get. `zfs` knows one snapshot, as old as the check wants it.
- **Mounts are made shared,** as on a real machine. systemd hands a job its password through a mount, and finds none without that.

## The checks

The part `role`:

| Check | What it catches |
| --- | --- |
| The units have no mistakes | a line that systemd would ignore |
| Each job is on its timer, and none has started by itself | a deploy that deletes something at once |
| A second run changes nothing | an install on every run |
| A new time counts at once | a timer that keeps its old time until a reboot |
| Without the checks' UUIDs, the jobs are written without pings | a play that can't run while Healthchecks is down |
| Refused | input that would keep everything, or test nothing |

The part `jobs`:

| Check | What it catches |
| --- | --- |
| The playbook for single backups only shows them by itself, stops without a ZFS snapshot, and spares a path's last backup | a typo that costs backups |
| Without a recent ZFS snapshot the cleanup fails, and says so in its ping | a cleanup that nothing can undo |
| A test restore waits for a cleanup, and that waits for a running backup | files that vanish while they're read |
| The cleanup leaves what the rule says, worked out without restic | a rule that lost a part on its way into the unit |
| The laptop can go on, and everything comes back through the server | files that the server can't read any more |
| A dead lock stops restic, but not the cleanup | a repository that stays locked for good |
| The two reading jobs leave nothing in the repository | a check that changes what it checks |
| A missing database, and one changed byte, fail their jobs | a check that can't fail |
| Only root can read the password's file | a password that is open to every program |
| Back to before a cleanup, the laptop goes on | a way back that doesn't work |

## Seeing a check fail

Break a role, and the check meant for it has to go red. **Do that in a copy, never in `roles/` itself:** another session could deploy the
broken role from this checkout. `tests/service-roles/README.md` shows how to make one.

| Taken out of `restic_maintenance/templates/job.service.j2` | What goes red |
| --- | --- |
| The line with `require-zfs-snapshot` | Without a ZFS snapshot the cleanup fails |
| `After=` | A test restore waits for a cleanup that is at work |
| `ReadWritePaths=` | Then the cleanup went through |
| The line with `unlock` | A dead lock stops restic, but not the cleanup |
| A period of the rule | and leaves what the rule says |
| The `check` after `prune` | Then the cleanup went through |
| `--no-lock` before `check --read-data` | Every stored byte is read |
| `User=` | All files in the repository are the server's |

| Taken out of the playbook | What goes red |
| --- | --- |
| `that: newer \| length > 0` | It won't forget the last backup of a path |

Some of these make restic try again for up to an hour, since a lock can't be removed or written. `systemctl stop` of that job, in the
container, ends the wait.

## What it can't show

- **ZFS.** Taking the snapshots is sanoid's job, and rolling back is `zfs rollback`.
- **A computer that sleeps.** restic calls a lock dead when its process is gone, or when nobody renewed it for 30 minutes. The harness kills
  the process.
- **How long the jobs take** on a real repository.
