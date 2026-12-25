# textfile_collector_restic

Exports what restic recorded about each backup in a repository to node_exporter's textfile collector: when it started, how long it
took, what it stored. Prometheus gets the numbers with the node scrape it makes anyway.

## Status: Production

Deployed for the Mac's backups.

## Metrics

Each backup in the repository is one series per metric. The labels are `id`, the short ID that `restic snapshots` shows, `hostname`, the
computer, and `paths`, what was backed up. Two sets of backups differ in `paths`.

| metric | meaning |
| --- | --- |
| `restic_snapshot_timestamp_seconds` | when the backup started |
| `restic_snapshot_duration_seconds` | how long it took, with any sleep of the computer in between |
| `restic_snapshot_stored_bytes` | what it added to the repository, compressed |
| `restic_snapshot_new_files` | files that the backup before didn't have |
| `restic_snapshot_changed_files` | files that had changed since the backup before |
| `restic_snapshot_files` | all files in the backup |
| `restic_snapshot_size_bytes` | their size |

- **A run that failed isn't in there,** unless restic stored a backup all the same, as it does when it couldn't read a file. Healthchecks
  knows every failed run.
- **A backup that `forget` deleted ends here too.** Prometheus still knows it for as long as it keeps its data, so ask for
  `last_over_time(restic_snapshot_stored_bytes[7d])`, and take only those whose start is in the time you mean. Without that, a sum over a week
  gets smaller with every cleanup.
- **The age of the newest backup of each set** is `time() - max by (hostname, paths) (last_over_time(restic_snapshot_timestamp_seconds[1h]))`. The
  hour bridges a run of the collector that failed.
- **How many series:** seven for each backup. With hourly backups, a weekly cleanup and 30 daily ones kept, that's up to 1,600.
- A backup made by restic before 0.17 has only the first metric.

If the command fails, all of these are gone until the next run, and the reason is in
`journalctl -u textfile_collector_restic.service`.

## Inputs

Required:
- `textfile_collector_restic_snapshots_command`. Prints the backups as `restic snapshots --json` does. It goes into a shell script as it is,
  and runs as root. Give restic `--no-lock`, or every run writes a lock into the repository. If it's wrong, there are no metrics.

Optional:
- `textfile_collector_restic_interval_seconds`, default `300`. A backup shows at most this long after it ends. Every run opens the
  repository with its password, which restic makes slow on purpose, so seconds would be wasteful.
- `textfile_collector_restic_script_path`, default `/usr/local/sbin/restic-snapshot-metrics`. Where `files/restic_snapshot_metrics.py` goes.

This role wraps `textfile_collector` (`textfile_collector_name: restic`), which owns the wrapper script, the service, its timer and
`/var/lib/node_exporter/restic.prom`.

## Example

From `playbook-backup-01.yaml`. The command is the one that `restic_maintenance` writes for restic by hand, so that role comes first. It
runs restic as the user the repository belongs to:

```yaml
- name: Configure textfile_collector_restic
  ansible.builtin.import_role:
    name: textfile_collector_restic
  vars:
    textfile_collector_restic_snapshots_command: /usr/local/bin/restic-macbook-pro-01 --no-lock snapshots --json
```

The Grafana dashboard with uid `restic-backups` shows every metric. The alert `restic-backup-stale` takes the first one, and names both sets
by their `hostname` and `paths`. So a set that changes either has to change there too.

## Tests

```sh
cd ansible
.venv/bin/pytest roles/textfile_collector_restic/tests/ -q
```

A stand-in for restic prints made-up backups. The wrapper's service and timer are `textfile_collector`'s, and seen on the host.
