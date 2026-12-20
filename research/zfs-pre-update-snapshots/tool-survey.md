# Existing tools for snapshotting before a container update (2026-10-26)

Does anything already take a ZFS snapshot of a container's data when the container gets a new
image? And would zrepl, which prunes any name pattern on both ends, be better than sanoid and
syncoid for this?

Researched 2026-10-25 and 2026-10-26 from each tool's docs, source and repository. **[I]** marks
inference.

## Bottom line

- **Nothing does this for plain compose on ZFS.** Searches for a ready-made script turned up only
  blog-post sketches of the same wrapper: snapshot, then pull, then `up -d`.
- **Compose's `pre_start` is the native trigger.** The design uses it ([README.md](README.md)).
- **TrueNAS's app system has this exact feature,** for the apps it manages.
- **No daemon takes a snapshot on request through an API** on a plain Linux host.
- **zrepl prunes by name pattern on both ends natively.** Adopting it would replace a working
  replication setup and its offsite orchestration, which isn't worth it for this alone.

## The tools

| Tool | What it does, from its docs | Fit here |
|---|---|---|
| Docker Compose `pre_start` (5.3.0+) | Init steps in their own containers, run after the service container is created and before it starts. A non-zero exit blocks the start, and the steps run again when the service is recreated. | The trigger the design uses |
| TrueNAS apps (25.10 API) | `app.upgrade` option `snapshot_hostpaths`, boolean, default `false`: "Whether to create snapshots of host path volumes before upgrade." On 25.04.1, a user reported that an app update snapshotted the ix-apps datasets but not a host-path dataset (2025-08-27). | Exactly this, for TrueNAS-managed apps only |
| Komodo (komodo_client 2.3.2) | Stack `pre_deploy`: "The optional command to run before the Stack is deployed." `auto_update`: "Whether to automatically redeploy when newer images are found." A third-party PR says the command runs "inside Periphery" and that a failure stops the deploy. It wasn't confirmed that auto-update runs `pre_deploy`. | A hook, but Komodo would replace dcup and the role's deploy |
| cipug | "snapshots the respective service, stops it, replaces the hash-based image-reference, and starts up the service again". It resolves tags with skopeo, and uses snapper on btrfs with a subvolume per service. ZFS isn't mentioned; 7 stars, no releases. | The same pattern, on another filesystem |
| Watchtower | Hooks run "inside every container updated by watchtower", via `sh`. A failing command "will not prevent watchtower from updating the container". Archived 2025-12-17. | None: in-container, can't block, unmaintained |
| What's Up Docker | The `command` trigger runs "whenever container updates are detected". Its examples mount the script into the WUD container [I: it runs there]. The trigger event list includes `pre`, which the pages read don't explain. | Not verified as a pre-update hook |
| dockcheck | The README documents no hook. It runs "`pull` and `up -d` on every container with updates". | None |
| Diun (deployed here, `ansible/roles/docker_compose_diun/`) | Notifies when an image changes. It does not apply updates [I]. | None |
| sanoid script hooks | `pre_snapshot_script` "Will be executed before the snapshot(s) of a single dataset are taken", around sanoid's own scheduled snapshots. | Not a trigger |
| zsnapd | Snapshots on a schedule, or "as soon as a file with name '.trigger' is found in the dataset's mountpoint", checked on a loop (`sleep_time`, 300 s in its sample config). Ages timestamp-named snapshots by GFS buckets. No API; 17 stars. | It gives a caller nothing to wait on |
| zrepl (0.7.0) | Replication daemon with its own snapshotting. `zrepl signal wakeup` is documented as "manually trigger replication + pruning of JOB", not a snapshot. | Not a trigger. As a sanoid and syncoid replacement, see below |
| `docker events` | "Get real time events from the server": notifications that can't hold a container back. | A racing trigger [I] |

## zrepl instead of sanoid and syncoid

### What it would do here

- **Cleanup is built in.**
  - Keep rules "are evaluated on the active side … for both active and passive side", so a push
    job prunes the sender and the receiver from one config.
  - A `last_n` rule with a `regex` keeps the youngest `count` snapshots that match a pattern, so
    pre-update snapshots get a `last_n` on each side.
- **It replicates every snapshot.** "There is currently no way to constrain replication to just
  zrepl-created snapshots."
- **It prunes every snapshot.** "A snapshot that is not kept by any rule is destroyed". Pruning
  "will take all snapshots into consideration by default".
- **Holds protect the chain.** "The replication cursor is a send-side bookmark of the most recent
  successfully replicated snapshot", and the receiver holds that snapshot.
- **Fan-out needs a particular layout.** For one sender and several receivers: "The solution is to
  centralize sender-side snapshot management in a separate `snap` job".
- **It runs only as a daemon.** "All work zrepl does is performed by the zrepl daemon."

### What it would cost here

- **It replaces sanoid and syncoid for these datasets on three hosts.** Today the `sanoid`,
  `syncoid_source` and `syncoid_destination` roles cover them.
- **offsite-nas's orchestration would be rebuilt.**
  - The offsite job is a oneshot unit. Its pre-sync command wakes offsite-nas, and its post-sync
    command signals shutdown_tracker (`ansible/playbook-nas-01.yaml:430-433`).
  - zrepl has no one-shot run.
- **Monitoring would be rebuilt.** The per-dataset healthchecks hang off the syncoid units
  (`ansible/roles/syncoid_source/templates/syncoid-dataset.service.j2`).
- **Every snapshot it can see is destroyed unless a rule keeps it,** on both ends. One wrong rule
  costs backups.
- **The project:**
  - It is "a spare-time project primarily developed by Christian Schwarz". The latest release is
    0.7.0, from 2026-02-15.
  - Until 1.0, its apt repository moves to each new release as soon as it ships, breaking changes
    included. The docs suggest `apt-mark hold zrepl`.

### Decision

**Stay with sanoid and syncoid.** zrepl does the cleanup better, but for this need that is the only
thing it does better. Getting it means replacing replication that works, and rebuilding the
offsite orchestration.

**What would change it:**
- Replication for the docker datasets being built new anyway, on a path that avoids offsite-nas's
  wake-and-sleep cycle.
- zrepl reaching 1.0 with a stable apt channel.

## Sources

- Docker Compose: [services reference, `pre_start`](https://docs.docker.com/reference/compose-file/services/#pre_start)
- TrueNAS: [app.upgrade API (25.10)](https://api.truenas.com/v25.10/api_methods_app.upgrade.html),
  [forum: Hostpath Snapshots on App Update](https://forums.truenas.com/t/hostpath-snapshots-on-app-update/51114)
- Komodo: [StackConfig (komodo_client 2.3.2)](https://docs.rs/komodo_client/latest/komodo_client/entities/stack/struct.StackConfig.html),
  [Docker Compose docs](https://komo.do/docs/deploy/compose),
  [third-party pre-deploy PR](https://github.com/dcvdiego/homelab/pull/20)
- [cipug](https://github.com/schuhumi/cipug)
- Watchtower: [lifecycle hooks](https://containrrr.dev/watchtower/lifecycle-hooks/),
  [repository (archived)](https://github.com/containrrr/watchtower)
- What's Up Docker: [triggers](http://getwud.app/docs/configuration/triggers/),
  [command trigger](http://getwud.app/docs/configuration/triggers/command/)
- [dockcheck README](https://raw.githubusercontent.com/mag37/dockcheck/main/README.md)
- [sanoid README](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/README.md)
- [zsnapd](https://github.com/grantma/zsnapd)
- zrepl: [usage](https://zrepl.github.io/usage.html),
  [pruning](https://zrepl.github.io/configuration/prune.html),
  [snapshotting](https://zrepl.github.io/configuration/snapshotting.html),
  [overview](https://zrepl.github.io/configuration/overview.html),
  [changelog](https://zrepl.github.io/changelog.html),
  [releases](https://github.com/zrepl/zrepl/releases),
  [APT repository](https://zrepl.github.io/installation/apt-repos.html)
- Docker: [docker system events](https://docs.docker.com/reference/cli/docker/system/events/)
