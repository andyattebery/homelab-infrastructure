# pve_storage_add_backup_01_pbs

Adds a Proxmox Backup Server datastore to a Proxmox cluster, as one storage per node. Each node backs up to a namespace of its own.

## Status: Production

## Inputs

### Required

- **`domain_name`**: the PBS server is `backup-01.<domain_name>`, unless `pve_storage_pbs_server` says otherwise.
- **`pbs_api_token_name`**, **`pbs_api_token_value`**: an API token, as `<user>@<realm>!<name>`, and its secret. The role lists and
  creates namespaces with it. With a wrong one the first task fails with PBS's own message.
- **`pbs_backup_01_username`**, **`pbs_backup_01_password`**: the PBS user this node's backups run as, without its realm (`@pbs`),
  and that user's password. Each node has its own. With a wrong one, Proxmox can't log in to PBS for this node's backups.

### Optional

- **`pve_storage_name`** (default `backup-01_pbs_<hostname>`): the storage's name in Proxmox. The backup job names it, so a changed
  name adds a second storage and leaves the job on the first.
- **`pve_storage_pbs_server`** (default `backup-01.<domain_name>`).
- **`pve_storage_pbs_datastore`** (default `zfs_backups_pbs`): with a wrong name, PBS refuses the first task.
- **`pve_storage_pbs_namespace`** (default the hostname): where this node's backups go. Two nodes with one namespace mix their
  backups in it.
- **`pve_storage_pbs_user`**, **`pve_storage_pbs_password`** (default the API token): the login for the namespace tasks.

## Example

From `playbook-prod-proxmox-cluster.yaml`, on every node and after it has joined the cluster:

```yaml
    # Each node backs up to its own namespace on backup-01, so each adds its own storage.
    - name: Add this node's backup-01 PBS storage
      ansible.builtin.import_role:
        name: pve_storage_add_backup_01_pbs
```

## Traps

- **Run it on every node, not on one.** Proxmox's storage list is the cluster's, but each storage here is limited to its own node
  (`--nodes`) and has that node's user.
- **A storage that exists is never changed.** After a changed password or server, set it on a node with `pvesm set`.
- **The token needs the right to create namespaces** on the datastore. Without it, "Create this node's namespace" fails on a new node.
  Nodes that have theirs don't notice.
- **Secrets go in on stdin.** A command line shows in `ps`, and Ansible logs it to the host's journal. `no_log` keeps stdin out of that
  log. It hides failures too, so a failed run prints the program's own message in "Say what failed, without the secrets".
- **Old backups stay on PBS.** Pruning is the PBS server's job (`keep-all=1` here means that Proxmox prunes nothing).

## Tests

Five cases against stand-ins for `proxmox-backup-client`, `pvesh` and `pvesm`. The command is at the top of `tests/test.yml`.

What they can't show is that the real programs accept the two writes, `namespace create` and `pvesm add`. Only a node that joins
the cluster runs those.
