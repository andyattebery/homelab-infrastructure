# pve_cluster_ceph

Creates the cluster-wide Ceph objects on a Proxmox cluster: the RBD pool and the CephFS
filesystem, both registered as Proxmox storages.

## Status: Production

## Inputs

None. The role takes no variables.

## Example

```yaml
- role: pve_cluster_ceph
```

## Runs once per cluster, not once per node

This role creates objects that exist **cluster-wide** — the pool and the filesystem. One that is
there is left alone, so a later run changes nothing. The work still belongs to one host: on a new
cluster, nodes that run it together would all try to create the same pool.

Per-node work — `pveceph init`, monitors, managers, OSDs — is `pve_node_ceph`. Run that on
each node **first**: a pool cannot be created before there are OSDs to place its PGs on.

## PG autoscaling

The pool is created with `--pg_autoscale_mode on`, so Ceph adjusts the placement-group count
as the pool grows rather than leaving it at the initial `--pg_num 32`.

Without it, a pool that starts small and grows ends up with far too few PGs for its data,
which shows up as uneven OSD utilisation — some near full while others are idle — rather
than as an error.

`--pg_num 32` remains the starting point; autoscaling moves it from there. A later run doesn't
set it back, because the role creates the pool only when Ceph doesn't list it.

## Traps

- For a pool that is there, `pveceph pool create` applies its settings again, fails to add the
  storage and still exits 0. Its result can't say whether it made the pool, so the role asks Ceph
  for its pools first.
- If only the Proxmox storage entry was deleted, the role doesn't add it again, for the pool or
  the filesystem. Add that entry by hand.

## Tests

Three cases against stand-ins for `ceph` and `pveceph`: the pool and the filesystem are there, a new
cluster has neither, and another pool's name only contains `pve_pool`. The command is at the top of
`tests/test.yml`.

What they can't show is that the real programs accept the two creations. Only a new cluster runs
those.
