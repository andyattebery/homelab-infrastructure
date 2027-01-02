# Backups

## What is backed up

- **Every VM and container on the three Proxmox nodes, every night,** to Proxmox Backup Server (PBS) on backup-01. A new
  guest is included from its first night, with nothing to set up.
  - Each node has its own job, made in the Proxmox web UI: vm-host-01 at 00:00, vm-host-02 at 00:30, nas-host-01 at 01:00.
- **Templates are left out,** because they are rebuilt, not restored. The role `pve_backup_job_exclude_templates` puts them
  on the jobs' exclude lists whenever `playbook-pve-template-ubuntu-2604.yaml` or `playbook-prod-proxmox-cluster.yaml` runs.
- **PBS keeps** 7 daily, 4 weekly, 12 monthly and 1 yearly backup of each guest.
- **PBS reads new backups back** on Saturdays from 03:00, and each one again every 30 days. A Pushover alert says when that
  didn't confirm a guest's newest backup.
- **Offsite:** backup-01 copies the whole PBS store to offsite-nas every night at 04:00, deletions included.
- **The Mac `macbook-pro-01`, every hour,** with restic, also to backup-01: [mac-backup.md](mac-backup.md).

## When a guest is deleted or moved

PBS files a guest's backups as one set, under the node that made them and the guest's number, such as
`vm-host-01/vm/101`. Nothing tells PBS that a guest is gone. Pruning skips days without a backup, so an old set keeps up to
24 backups for good.

1. **Delete the guest with "Purge from job configurations" ticked,** and leave its backups. They are the way back.
2. **60 days after its last backup, delete the set.** A Pushover alert names the set on that day and repeats every 12 hours
   until it is gone. In the PBS web UI: the datastore's Content tab, the node's folder, the trash icon. Or with
   `playbook-backup-01-delete-old-backups.yaml`. It can't be undone.
3. **A guest that moved to another node starts a new set there,** and the old set gets the same 60 days. Deleting the old
   set loses the guest's history from before the move.
4. **Give a new guest a number that no old set uses.** PBS would add its backups to that set and prune both as one guest.
5. **After making a template by hand, run the template playbook.** Until then it is backed up every night.

The space comes back about four days later: PBS's clean-up takes two nights, and ZFS snapshots hold the data for about two
more days.

## Restores

on backup-01, before a big restore to nas-01:
`sudo ip route add 192.168.1.232/32 dev enp3s0 src 192.168.1.249`
... run the restore (now 10G both directions) ...
`sudo ip route del 192.168.1.232/32 dev enp3s0`