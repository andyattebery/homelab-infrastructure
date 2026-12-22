# pve_backup_job_exclude_templates

Keeps VM and container templates out of a Proxmox cluster's backup jobs.

## Status: Production

## Why

A backup job that covers all guests covers the templates too, and Proxmox has no option to skip them. The one lever is
the job's `exclude` list, by number. This role sets that list to the templates the cluster has when it runs.

## Inputs

### `pve_backup_job_exclude_templates_pvesh_command`

Default `pvesh`. `tests/test.yml` points it at a stub. With a wrong path the first task fails and nothing changes.

## Example

Last in `playbook-pve-template-ubuntu-2604.yaml`, so a new template is left out from its first night:

```yaml
    - name: Keep the templates out of the backup jobs
      ansible.builtin.import_role:
        name: pve_backup_job_exclude_templates
```

It needs root on one node. The jobs and the guest list are the same on every node of a cluster.

## Traps

- **The list is replaced, not added to.** A guest excluded by hand in the web UI is backed up again after the next run. A
  deleted template's number goes too, so a new guest on that number is backed up.
- **A template made by hand is backed up until the next run.**
- **Run it with every node up.** Proxmox doesn't say whether a guest on a node that is down is a template, so such a
  template drops off the list until the next run.
- **Jobs that list their guests, or a pool, are left alone.** Setting `exclude` on a job that lists its guests makes it
  cover all of them.
- **Backups already made stay.** The role only stops new ones.

## Tests

Five cases against a stub `pvesh`; the command is at the top of `tests/test.yml`.
