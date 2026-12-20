# Snapshots before a container gets a new image: design (2026-10-26)

Containers here bind-mount ZFS datasets, one per container. sanoid takes policy snapshots, and
syncoid copies them to the backups. This is the design for two things:
- snapshotting an app's datasets just before one of its containers starts a new image;
- cleaning those snapshots up.

It is the starting point for the design work that follows.

Researched 2026-10-25 and 2026-10-26 from the docs and source listed under "Sources", and from
this repo. Nothing was run on any host. **[I]** marks inference.

Related docs:
- [tool-survey.md](tool-survey.md): what exists already, and why none of it fits.
- [sanoid.md](sanoid.md): sanoid and syncoid versions, how they are configured here, keeping
  pre-update snapshots off the backups, and installing 2.3.0.

## Why

- **Some updates are one-way.**
  - Forgejo: "The database version is stored in the database and used to prevent an accidental
    downgrade." A 1.20 instance put back on 1.19 "will refuse to start because it would damage the
    content of the database". The recovery its guide gives is "Restoring the backup done before
    the upgrade".
  - Immich: "Downgrading to an earlier version, even within the same minor version, is not
    supported."
  - For apps like these, going back needs the old image *and* the data from before the new version
    first started.
- **sanoid alone gets close, but not exact.**
  - Its newest snapshot can be up to one interval older than the update, and a rollback loses
    everything written in that gap.
  - Nothing marks which snapshot was the last before the update, or which image its data belongs
    to.

## Requirements

- **Both ways images arrive are covered,** and the role's pull behaviour doesn't change. Images
  arrive through dcup, and through the `docker_compose` role's own pull and `up --detach` on
  playbook runs.
- **The snapshot covers the app,** not just the container being replaced.
- **Which containers make up an app is configurable** across every compose file in the repo, the
  host-level files included. No playbook reads other apps' compose files.
- **Pre-update snapshots are cleaned up,** on the source and on the backups.
- **Packages a host needs over time come from a repo its own apt reads,** set up once. That is the
  route the L4T bootloader package takes
  (`research/turing-pi-cluster/orin-nano-qspi-updates.md:207-211`).
- **Compose is current on the Ansible docker hosts.**
  - It comes from Docker's apt repository through `geerlingguy.docker`
    (`ansible/group_vars/all/vars.yaml:304-306`).
  - 5.6.1 shipped on 2026-10-21, and `pre_start` needs 5.3.0.

## The design

### Overview

1. **Every service of an app with data carries the same `pre_start` step:** a minimal client.
2. **Compose runs the step on every recreate.** Whenever Compose recreates a service, from dcup's
   `dc up -d`, the role's `up --detach`, or `up` by hand, it:
   - stops and removes the old container;
   - creates the new one;
   - runs the step before starting the new container.
3. **The step calls a daemon on the host,** over a unix socket that is mounted into the step only.
4. **The daemon does the work:**
   - verifies its caller;
   - resolves the caller's unit from labels and mounts;
   - takes one `zfs snapshot` over the unit's datasets, named `pre-update_<unit>_<timestamp>`;
   - records the images in a user property on the snapshots;
   - prunes that unit's pre-update snapshots to the newest N;
   - answers.
5. **The step exits with the daemon's answer.** Compose starts the new container only if the step
   exits 0.
6. **syncoid leaves pre-update snapshots on the source,** through `--exclude-snaps`. That flag needs
   syncoid 2.3.0 on the sending host ([sanoid.md](sanoid.md)).

### How images arrive here

- **dcup** (`ansible/roles/docker_compose/files/dcup`):
  - It pulls every service one at a time (lines 5–7), then runs
    `dc up -d --remove-orphans && docker system prune -f` (line 9).
  - The role installs it into `/usr/local/bin` (`ansible/roles/docker_compose/tasks/main.yaml:81-91`).
  - Nothing in the repo schedules it.
- **dc** (`ansible/roles/docker_compose/files/dc`): with no compose file in the current directory,
  it runs every `docker-compose*.y*ml` in `/opt/docker-compose` together, with the shared `.env`
  (lines 3 and 25–34). That makes one Compose project per host.
- **Playbook runs:**
  - The role pulls when `docker_compose_should_pull` is true, which is the default
    (`tasks/main.yaml:92-95`, `defaults/main.yaml:8`).
  - It then runs `up --detach` (`tasks/main.yaml:96-99`, `defaults/main.yaml:14`) on its own
    compose file only (`vars/main.yaml:7`).
  - `tasks/upgrade.yaml` also pulls, runs `up` and prunes, and nothing calls it.
- **Both paths end in a Compose recreate,** which is where `pre_start` runs.

### Compose `pre_start`

- **What it does:**
  - "each `pre_start` step runs in its own ephemeral container, created after the service
    container is created", and "the service container only starts once every step has exited
    `0`."
  - A non-zero exit "aborts startup for the service and anything that depends on it".
- **When it runs:**
  - The services reference: "A step runs again when its definition changes, when the previous run
    did not succeed, or when the service is recreated." The init-containers guide narrows the last
    case to "recreated with `--force-recreate`".
  - Compose's source settles it (`main`, `pkg/compose/reconcile.go`). Steps are planned for any
    container that must be recreated, whether its image or its config changed. They are not
    planned for a container that keeps running, and they don't run on restarts under the
    `restart` policy.
  - [I] By the same code, a stopped container that `up` starts again also runs its steps.
- **The order on a recreate,** from the same source: "CreateContainer(tmpName) → StopContainer →
  RemoveContainer → RenameContainer".
  - The step containers are created after the rename, and the steps run before the new container
    starts.
  - So the step sees the old version's data after that container has stopped, and a failed step
    leaves the service down, because its old container is already gone.
- **What a step can declare:**
  - The reference page documents `command`, `image` (default: the service's image), `user`,
    `privileged`, `working_dir` and `environment`.
  - The compose-spec schema defines a step as a full `container_spec` plus `per_replica`, so
    `volumes` and `networks` are valid on a step too.
  - A step also gets the service's own mounts. Compose's `pre_start.go` adds the service container
    to the step's `VolumesFrom`.
- **Step images** follow the service's `pull_policy`, "when starting services and when running
  `docker compose pull`".

### Units

A unit is the set of containers whose data is snapshotted, and rolled back, together.

**Why it needs config:**
- The replaced container often isn't where its data lives. A migration writes to the database
  container's data, and some app containers have no data mounts at all.
- keep-N counts snapshots, so it needs per-unit snapshots. Snapshotting every app on every update
  would push out the rollback points of the apps that didn't change.

**The rule:**
- A service's unit is its unit label (for example `zfs-snapshot.unit`) if it has one, and
  otherwise its own service name.
- A single-service app needs nothing.
- Labels are already how services here carry metadata for other tools: the compose files hold 111
  `traefik.*` labels, plus `ofelia.*` and `dsm.*` ones.

**What needs a label, from the case set below:**
- **Host-level files:**
  - jellystat-db → `jellystat`, and linkwarden-postgres → `linkwarden`.
  - All four dashboards services → one unit, because the manager writes into dashy's and
    homepage's datasets.
  - On jetson-01, either both services → one unit, or `models` excluded, since it is a model
    cache.
- **Role files, wherever an app's data spans services or an app container has none of its own.**
  That is 14 roles: immich, kohya_ss, manyfold, media_sync_manager, miniflux, nextcloud, omnivore,
  onyx, paperless_ngx, perplexica, scrutiny_web, searxng, shinobi and gpu_encoder_sweep_hub.
- **metrics needs none:** grafana, influxdb and prometheus are separate apps.

**Resolving a unit when the snapshot is taken:**
- **Find the unit's containers.** The daemon reads the calling container's unit label, then asks
  Docker for every container carrying the same unit, in any state. `docker container ls` filters
  on `label=<key>=<value>`, and `--all` covers every state, `created` included.
- **At `pre_start` time** the replaced service's new container already exists, created with its new
  mounts, and its siblings in the unit are running.
- **A unit's datasets are those containers' bind mounts:**
  - Each source maps to the dataset whose mountpoint is its longest prefix in
    `zfs list -H -o name,mountpoint`. The `zfs list` man page documents no path argument, which is
    why the mapping goes through mountpoints.
  - Only datasets under the host's eligible parents are kept. That drops `/etc/localtime`, the
    Docker socket, and media libraries such as `/mnt/storage`.
  - A dataset marked with a ZFS user property is dropped too. zfsprops has user properties so that
    "applications or administrators" can annotate datasets.
- **Nothing reads compose files.** The only config is the labels plus the host's eligible parent
  datasets, N and the socket path.

**Rules** [I]:
- **Snapshot names carry the unit,** so keep-N counts per unit.
- **Two units sharing a dataset is reported, not refused.** Sharing doesn't disturb either unit's
  keep-N. What it couples is rollback: restoring the dashboards manager's snapshot of dashy's
  dataset also restores dashy's data.
- **A unit with no eligible dataset is reported, not skipped quietly.** That is obico here.
- **One snapshot per unit per `up`.** When several of a unit's services are recreated in one run,
  the first call's snapshot holds the pre-update state. By the later calls, the earlier services
  have already started their new versions.

**Where the step goes:**
- On every service of a unit that has eligible datasets, not only on the services that mount them.
  Recreating miniflux's app container is what migrates `miniflux-db`'s data.
- The block is identical everywhere, because the daemon resolves the unit from the caller's labels.
- The role renders every compose file it deploys
  (`ansible/roles/docker_compose/tasks/main.yaml:52-58`), so it could add the block itself [I].
  How is open.

### The daemon

**Form** [I: as a design]:
- systemd socket activation: a `.socket` unit on a unix socket with `Accept=yes`, where "a service
  instance is spawned for each incoming connection and only the connection socket is passed to
  it".
- The handler is a short program, and no process runs between calls.
- The step reaches the socket because the step can declare its own `volumes`, so the socket can be
  mounted into the step alone, without the app container seeing it [I: from the schema and
  Compose's source; not run].

**API:**
- **One operation: snapshot the caller's unit, then prune it.** There is no destroy and no
  rollback.
- **What it snapshots comes from labels and mounts, never from the request.**

**Caller verification:**
- Whoever can call it N times can push out a unit's rollback points, so the caller is checked.
- On a unix socket, `SO_PEERCRED` "returns the credentials of the peer process connected to this
  socket".
- From the caller's PID, the handler finds its container. From that container's labels it confirms
  the caller is a `pre_start` runner (`com.docker.compose.hook`), and reads its unit [I].

**Reach** [I]:
- The Docker API, which is root-equivalent.
- ZFS, bounded by delegation on the eligible parent datasets:
  - `snapshot` and `destroy`, each of which "Must also have the mount ability";
  - `mount`;
  - `userprop`, which "Allows changing any user property", for the image record.

**The snapshot:**
- One command over every dataset of the unit: `zfs snapshot [-r] [-o property=value]…
  dataset@snapname…`. "Snapshots are created atomically."
- It costs nothing at first: snapshots "initially consume no additional space within the pool".

**The image record:**
- **Why it is needed:**
  - dcup ends with `docker system prune -f`, and `docker system prune` removes "dangling images"
    by default.
  - A replaced `:latest` image "isn't tagged, and isn't referenced by any container" once its
    container is gone, so it is deleted.
  - After that, the old version comes back only from the registry, pulled by digest.
- **What is recorded** [I]:
  - The unit's images from before the update come from the daemon's record of its previous call.
  - The new ones come from the created containers' `com.docker.compose.image` labels.
  - The first snapshot of a unit has no earlier record.
- **Where:** a user property on each snapshot.
  - zfsprops allows them on "datasets (file systems, volumes, and snapshots)", and their names must
    contain a colon.
  - A property writes nothing into the apps' data directories.

**Retention:**
- After each snapshot, the daemon keeps the newest N `pre-update_<unit>_…` snapshots on each
  dataset, and never touches `autosnap_*`.
- sanoid can't do this pruning ([sanoid.md](sanoid.md)).

**Failure:**
- By default a failed call fails the step, so the service stays down until it is fixed and `up`
  runs again.
- A step that exits 0 on failure trades that outage for an upgrade with no snapshot.

### Consistency

- **The replaced service is captured after it has stopped.**
- **Its siblings in the unit are still running,** so their datasets are crash-consistent: they hold
  what a restart after a power cut would find.
- **PostgreSQL** says a consistent snapshot "will work even while the database server is running".
  - On start, the server "will think the previous server instance crashed and will replay the WAL
    log. This is not a problem".
  - Its caveat for this case is a database spread across several file systems, which needs
    simultaneous snapshots. The single atomic `zfs snapshot` over the unit provides that.
- **SQLite:** [I] the same holds.

### Restoring

- **`zfs rollback` works on one dataset at a time:** "To completely roll back a recursive snapshot,
  you must roll back the individual child snapshots." That means each of the unit's datasets, with
  the unit stopped.
- **Rolling back past newer snapshots needs `-r`,** which destroys "any snapshots and bookmarks
  more recent than the one specified". The next syncoid run then destroys their copies on the
  backups too ([sanoid.md](sanoid.md)).
- **If anything written after the update matters, copy the data back instead** [I]:
  - Copy it from `.zfs/snapshot/<name>/`. "File system snapshots can be accessed under the
    .zfs/snapshot directory in the root of the file system."
  - Every snapshot survives, on both ends.
- **Then pin each service's image to the recorded digest** in its compose file. Otherwise the next
  dcup pulls the new image again.

### The dcup fallback

**When to use it:** if an outage on a failed snapshot is unacceptable, or if the daemon isn't
wanted.

**How it works:**
- dcup acts after its pulls (lines 5–7) and before `dc up -d` (line 9). A pull only downloads
  images, so in that window the new images are local and no new container has started.
- It compares each running container's image ID with what its tag points to after the pull.
- It resolves the units of the services about to be replaced, by the same lookup.
- It takes one snapshot per unit, records the digests, and prunes to N, the same as the daemon.
- If the snapshot fails, it stops before `dc up -d`, so nothing changes.

**What it needs:**
- **`docker_compose_should_pull: false` as the role's default,** so that new images arrive only
  through dcup. That is a role change.
- **A `zfs allow` delegation for the dcup user.** The syncoid source role already delegates the
  same set, plus `send` and `hold`, to its user
  (`ansible/roles/syncoid_source/tasks/source_dataset.yaml:4`).

**How it differs from the daemon:**
- Its snapshot is crash-consistent for every service, and it misses whatever the replaced app
  writes during its own shutdown.
- A failure leaves everything running.

**What it shares with the daemon:** the unit labels and lookup, the naming, retention, the image
record and the handling of the backups.

### Ruled out

- **sanoid alone:** it leaves the gap described under "Why".
- **`pre_start` with `zfs` in the step:**
  - It puts a privileged container (`privileged: true`, which "Grants access to all host devices")
    with its own ZFS userland into every service of an app with data, kept matched to each host's
    kernel module [I].
  - It can't record images [I].
- **A dcup hook without changing the role:** it misses the role's own pulls.
- **`docker events`:** "Get real time events from the server" is a notification stream. A listener
  reacting to `pull` or `create` races `up -d` [I].
- **Snapshotting every dataset on every run:** it breaks keep-N for the apps that didn't change.
- **The compose file as the unit:** host-level files bundle up to eleven services from many apps,
  and immich and obico each split one app over two files.
- **Inferring the unit from mounts, shared directories, `depends_on` or name prefixes:** each one
  fails on the case set. Examples:
  - miniflux's app container has no mounts;
  - jellystat-db has its own directory;
  - `depends_on` is used zero to two times per host-level file;
  - playwright-chrome has no prefix in common with changedetectionio.
- **A hand-written map in `host_vars`:** a second place to keep in step with the compose files.
- **A map built in the playbook run:**
  - **From every compose file on the host,** one app's deploy would read files it doesn't own, so
    a broken or stale file would fail unrelated deploys.
  - **Per file,** a map can't see across files, so it adds nothing over the lookup at snapshot
    time.
- **Komodo, TrueNAS apps and zrepl:** see [tool-survey.md](tool-survey.md).
- **`--delete-target-snapshots`:** see [sanoid.md](sanoid.md).

### The case set

Read on 2026-10-26 from every compose file in `git ls-files`: the role files, plus the 14
host-level files under `ansible/files/<host>/`.
- **How the host-level files are deployed:**
  - Ten are deployed through the `docker_compose` role by an active `docker_compose_src_file_path`
    entry.
  - Three are referenced only from commented-out entries: docker-01's 3d-printing, finance and
    privacy.
  - `docker-01/docker-compose-certificates.yml` has no services, and nothing references it.
- **Data paths:** 37 roles use `${DOCKER_DATA_DIRECTORY}`, and 1 sets `docker_compose_data_dirs`.

**Host-level files bundle several apps:**

| File | Services → data | Apps |
|---|---|---|
| `docker-01/docker-compose-monitoring.yml` | cup; dockwatch; grafana (plus `grafana-dashboards` and `grafana-provisioning`); healthchecks; influxdb2; prometheus; uptime-kuma; the pve, adguard, ipmi and blackbox exporters | one per service, 11 services |
| `docker-01/docker-compose-media.yml` | jellystat → `jellystat`, jellystat-db → `jellystat-db`; tautulli; trakt-for-appletv | 3; jellystat has two services |
| `docker-01/docker-compose-dashboards.yml` | dashboard-services-manager → `dashboard-services-manager`, `dashy` and `homepage`; its provider → `dashboard-services-manager`; dashy; homepage | the manager writes into dashy's and homepage's directories |
| `docker-01/docker-compose-utilities.yml` | changedetectionio; playwright-chrome (no data) | 1 |
| `docker-01/docker-compose-3d-printing.yml` | octoprint, spoolman | 2 |
| `media-01/docker-compose-media.yml` | audiobookshelf, jellyfin, plex | 3 |
| `media-01/docker-compose-ai.yml` | open-webui; dcgm-exporter (no data) | 2 |
| `nas-01/docker-compose-nas-01.yaml` | forgejo → `/mnt/tank/forgejo`; linkding → `/mnt/tank/linkding/data`; linkwarden → `/mnt/tank/linkwarden/data` and linkwarden-postgres → `/mnt/tank/linkwarden/postgres`; silo → `/mnt/tank/minio`; syncthing → `/mnt/tank/syncthing/…`; resilio-sync → `/mnt/storage` and its own directory; netbootxyz; iperf (no data) | 8, with data at absolute paths on `tank` |
| `jetson-01/docker-compose-home-assistant-wyoming.yml` | faster-whisper and piper-tts, both → `models` | 2, sharing one directory |
| cloud-01, docker-01 finance and privacy, wsl-01 | one service each | 1 each |

**Two roles split one app over two files:**
- immich: `docker-compose-immich.yaml` and `docker-compose-immich-machine-learning.yaml.j2`.
- obico: `docker-compose-obico.yaml` and `docker-compose-obico-ml.yaml.j2`.

**Multi-service role files:**

| Pattern | Apps (services → data) |
|---|---|
| All under `${DOCKER_DATA_DIRECTORY}/<app>` | onyx (8 of 10 services → `onyx`), manyfold (app and db → `manyfold`), media_sync_manager, kohya_ss (kohya-ss and tensorboard → `kohya-ss`, plus a models path variable), gpu_encoder_sweep_hub (hub and redis under one subdirectory) |
| Split across top-level directories | metrics (`grafana`, `influxdb`, `prometheus`), miniflux (app: none; db → `miniflux-db`), scrutiny_web (`scrutiny`, `scrutiny-influxdb`), searxng (`searxng`, `searxng-redis`) |
| Through app-specific variables | immich (`IMMICH_PHOTOS_DIRECTORY`, `IMMICH_DB_DIRECTORY`), nextcloud (`NEXTCLOUD_DATA_DIRECTORY`, plus `/db` and `/redis`), paperless-ngx (`PAPERLESS_DIRECTORY/…`), shinobi (`SHINOBI_DATA_DIRECTORY`, `SHINOBI_DB_DIRECTORY`), omnivore (`OMNIVORE_DATA_DIRECTORY`, built from the compose directory rather than the data directory: `ansible/roles/docker_compose_omnivore/vars/main.yaml:2`) |
| App container with no data mounts | miniflux, omnivore-api and the other omnivore services, perplexica-frontend, immich-redis |
| No data mounts in any service | obico (5 services) |

**What Compose already labels, and why it doesn't identify a unit:**
- Compose labels each container with `com.docker.compose.project`,
  `com.docker.compose.service`, `com.docker.compose.project.config_files`,
  `com.docker.compose.image` and `com.docker.compose.depends_on`. Hook containers also get
  `com.docker.compose.hook` and `com.docker.compose.hook-index`.
- But `dc` merges every compose file on a host into one project
  (`ansible/roles/docker_compose/files/dc:25-34`), while the role's own `up` passes a single
  `--file` (`ansible/roles/docker_compose/vars/main.yaml:7`).
- So `project` is the same for every app on a host, and `config_files` depends on which path
  created the container [I].
- Service names are unique per host, because `dc` merges every file into one project [I: Compose
  merges same-named services across files].

## Not covered

- Which host and pool the docker datasets will live on.
- Creating the per-container datasets and moving the existing data into them.
- Whether Docker can start a container at boot before its dataset is mounted.
- Data in named volumes or inside containers. These snapshots don't contain it.
- The NixOS docker hosts: their own `dcup` (`nix/modules/docker-host.nix:181`), and their Compose
  from nixpkgs.
- Any implementation.

## Open

- **Can a `pre_start` step mount a host socket in the installed Compose?** The compose-spec schema
  on `main` allows `volumes` on a step. A test compose file answers it, and also shows the labels
  Compose puts on its hook containers.
- **Is the re-run behaviour the same in the installed release?** The source read was Compose's
  `main` branch, not a tagged release.
- **How does the step block get into every service?** There are two ways:
  - Edit each compose file to include a shared block.
  - Have the role transform the rendered YAML. That drops comments from the deployed file, and a
    template-then-modify pair reports a change on every run unless it renders straight to the
    final content [I].
- **How does the daemon tell one `up` from the next?** It needs to, to take one snapshot per unit
  per `up` [I].
- **Do registries keep serving an old digest after its tag moves** (Docker Hub, GHCR, others)? A
  rollback that re-pulls the old image depends on it.
- **For the dcup fallback only:** would `dc up --no-start` let dcup snapshot after a clean stop?

## Sources

- [Forgejo upgrade guide](https://forgejo.org/docs/latest/admin/upgrade/)
- [Immich upgrading](https://docs.immich.app/install/upgrading/)
- [PostgreSQL 18: File System Level Backup](https://www.postgresql.org/docs/current/backup-file.html)
- Docker Compose:
  - [services reference, `pre_start`](https://docs.docker.com/reference/compose-file/services/#pre_start)
  - [init containers guide](https://docs.docker.com/compose/how-tos/init-containers/)
  - [releases](https://github.com/docker/compose/releases)
  - source: [pkg/compose/reconcile.go](https://github.com/docker/compose/blob/main/pkg/compose/reconcile.go),
    [pkg/compose/pre_start.go](https://github.com/docker/compose/blob/main/pkg/compose/pre_start.go),
    [pkg/api/labels.go](https://github.com/docker/compose/blob/main/pkg/api/labels.go)
  - [compose-spec schema](https://raw.githubusercontent.com/compose-spec/compose-spec/main/schema/compose-spec.json)
    (`pre_start_hook`, `container_spec`)
- Docker:
  - [docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/)
  - [pruning](https://docs.docker.com/engine/manage-resources/pruning/)
  - [docker system events](https://docs.docker.com/reference/cli/docker/system/events/)
  - [docker run `--privileged`](https://docs.docker.com/reference/cli/docker/container/run/#privileged)
- [geerlingguy.docker defaults](https://raw.githubusercontent.com/geerlingguy/ansible-role-docker/master/defaults/main.yml)
- OpenZFS:
  - [zfs-snapshot(8)](https://openzfs.github.io/openzfs-docs/man/master/8/zfs-snapshot.8.html)
  - [zfs-rollback(8)](https://openzfs.github.io/openzfs-docs/man/master/8/zfs-rollback.8.html)
  - [zfs-list(8)](https://openzfs.github.io/openzfs-docs/man/master/8/zfs-list.8.html)
  - [zfs-allow(8)](https://openzfs.github.io/openzfs-docs/man/master/8/zfs-allow.8.html)
  - [zfsprops(7)](https://openzfs.github.io/openzfs-docs/man/master/7/zfsprops.7.html)
  - [zfsconcepts(7)](https://openzfs.github.io/openzfs-docs/man/master/7/zfsconcepts.7.html)
- systemd and Linux: [systemd.socket(5)](https://man7.org/linux/man-pages/man5/systemd.socket.5.html),
  [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)
- This repo: every `docker-compose*.y*ml` from `git ls-files`, and the playbooks that reference them
