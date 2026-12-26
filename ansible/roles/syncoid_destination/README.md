# syncoid_destination

Configures host to be used as a syncoid destination.

## Status: Production

## Variables

| Name                         | Default | Notes |
|------------------------------|---------|-------|
| syncoid_destination_dataset  |         |       |
| syncoid_destination_username |         |       |

## Setting up a machine before its pool is attached

The `zfs allow` task fails when `syncoid_destination_dataset` doesn't exist. It is tagged `needs_pool`, so
`--skip-tags needs_pool` sets up everything else. Run the playbook in full once the pool is there: until then
the syncoid user can't receive anything.
