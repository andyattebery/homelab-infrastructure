# The Mac's backups

`macbook-pro-01` backs up to backup-01 with restic. This is how it runs. The reasons and the details are in
`research/mac-backup/design.md`.

## How a backup gets to where it's safe

1. **ResticBar, a menu bar app, starts restic:** for the home folder at every full hour, and for `~/Library/Containers` every
   day at 12:30. Some things are left out on purpose: `research/mac-backup/design.md`, "Left out because it comes back".
2. **restic sends what changed to its server on backup-01,** over Tailscale. The server takes new backups and refuses to delete
   any, so the Mac can't delete its own.
3. **backup-01 confirms a file only once it is on the disk and its checksum fits.** So a backup that ends well is there, whole.
4. **backup-01 looks after the backups by itself:**
   - Sunday, 08:30: it clears out old ones and checks that the rest are complete. Of the home folder 30 daily and 12 monthly
     ones stay, of `~/Library/Containers` 7 and 3. Of the hourly ones only the last of each day is left.
   - Sunday, 10:30: it restores four databases from the newest backup and from one about a month old, and opens them. The other
     checks would also pass a backup that is whole and useless.
   - The 20th, 09:30: it reads every stored byte.
   - Every evening it takes a ZFS snapshot and keeps it for 14 days. That undoes a bad cleanup, and without a fresh one nothing
     is cleared out.
5. **offsite-nas gets a copy** every night at 04:00.

## What can go wrong, and how you hear of it

| What happens | How you hear of it | After |
|---|---|---|
| No new backups arrive, whatever the cause | Grafana, "No new restic backup seen", and Healthchecks, `macbook-pro-01-backup` or `macbook-pro-01-containers` | 2 days |
| A backup fails, or can't read some files | ResticBar: its icon, a notification, and Pushover | an hour, for `~/Library/Containers` a day |
| Something stored is damaged, or doesn't come back | Healthchecks, the check of the job that found it | a week, or a month for a changed byte inside a file |
| One of backup-01's three jobs doesn't run | Healthchecks | a day after it was due |
| The copy to offsite-nas doesn't arrive | Healthchecks | by noon |
| docker-01 is down, and Grafana and Healthchecks with it | healthchecks.io | 2 hours |

## While the backups are paused in ResticBar

ResticBar runs `~/.local/bin/backup-pause` when a pause starts and when it ends. The playbook writes it, from
`ansible/files/macbook-pro-01/backup-pause.sh.j2`.

- **When a pause starts,** it silences Grafana's alert until 2 hours after the pause, and pauses the Mac's two checks in
  Healthchecks.
- **When it ends,** the silence ends 2 hours later. Each check starts again with the first successful backup that pings it. If
  none succeeds any more, the check stays paused, and Grafana's alert is the one that says so.
- **If the script fails,** ResticBar's menu says "Pause script failed". It isn't tried again.

## When a backup is added, moved or removed in ResticBar

backup-01 doesn't know of it.

- **Its jobs go by the folders in `restic_maintenance_sets`** (`ansible/playbook-backup-01.yaml`). A backup that isn't there keeps
  every hourly copy, and nothing tests it.
- **Grafana watches a new one by itself.** For one that is moved or removed, its rule in
  `ansible/files/docker-01/grafana/provisioning/alerting/rules-backup.yaml` has to change too, or it alerts after 2 days.
- **Healthchecks needs a check for a new one:** an entry in `healthchecks_checks`
  (`ansible/host_vars/macbook-pro-01/vars.yaml`), and its ping URL in `resticbar_ping_urls`
  (`ansible/playbook-macbook-pro-01.yaml`). The pause script takes it from there by itself.

## Getting files back

In ResticBar, "Browse Backups". Without the app, on a new Mac, or from offsite-nas: "Getting files back" in
`research/mac-backup/design.md`.

## Where it is set up

- **The Mac:** `ansible/playbook-macbook-pro-01.yaml`, the role `resticbar`. What is backed up, when, and what is left out:
  `ansible/host_vars/macbook-pro-01/resticbar.yaml`. A change in ResticBar's settings window lasts until the playbook's next run,
  unless `ansible/scripts/resticbar-changes.py` has written it into that file.
- **backup-01:** `ansible/playbook-backup-01.yaml`, the roles `restic_rest_server`, `restic_maintenance` and
  `textfile_collector_restic`, and the entries for `backups/restic` of sanoid and syncoid.
- **The checks in Healthchecks:** `healthchecks_checks` in `ansible/host_vars/backup-01/vars.yaml` and
  `ansible/host_vars/macbook-pro-01/vars.yaml`.
