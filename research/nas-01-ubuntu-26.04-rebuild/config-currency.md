# Config currency: what the rebuild changes for the versions it installs

Researched 2026-10-22.
- **The rule** is README decision 12.
- **"This rebuild"** items are in the implementation plan. **"Backlog"** items go to `tasks/backlog.md`, with
  the hosts they would touch.
- **Versions** are what each floating tag resolved to on 2026-10-22. That is also what runs today, because you
  ran `dc up`.

## System

| Component (version) | Finding | Outcome |
|---|---|---|
| SnapRAID 15.0 | the `snapshot` keyword; `1-parity` is an undocumented alias of `parity`; `exclude /.snapshots/` is obsolete once snapper is retired | this rebuild |
| SnapRAID Daemon 2.0 | a new config, with every key explicit ([snapraid-15.md](snapraid-15.md)) | this rebuild |
| mergerfs 2.42.0 | `nonempty` does nothing (`src/config.cpp:269`). `noforget` is deprecated in favour of `never-forget-nodes`, and matters only for NFS exports (`remote_filesystems.md:79-92`). `parallel-direct-writes=true` is now the default (`options.md:205-209`). `dropcacheonclose` matters only with caching on (`options.md:59-63`). `fuse.mergerfs` still works, though upstream's quickstart now shows `mergerfs` (`quickstart.md:84`). `inodecalc=path-hash` is valid | `nonempty` and `noforget` removed (this rebuild); the rest unchanged |
| mergerfs and openSeaChest installs | both are direct GitHub API downloads that the on-host updater doesn't know about | moved to `github_release_install` (this rebuild; see below) |
| sanoid and syncoid 2.3.0 | every flag is valid; the template-name bug | README decision 6 (this rebuild) |
| Samba 4.23.6 | `smb encrypt` is a synonym of `server smb encrypt` (`smbencrypt.xml:6,10`). `server multi channel support = yes` (the default since 4.15) and `fruit:zero_file_id = yes` (since 4.17) are redundant. Pre-existing: `fruit:encoding=native` with `fruit:metadata=stream` is "known to not fully work" (`vfs_fruit.8:285-287`), and mixing fruit and non-fruit shares can disable AAPL globally (`:48-52`) | no change: the role is shared with backup-01 and offsite-nas, and offsite-nas's Samba version is unknown |
| ZED 2.4.1 | nothing to change | — |
| `zfs_conf` on dracut | it works, but its handler's stderr check can't see dracut's `dracut[E]` and `dracut[F]` lines, so only the exit code catches a failure | backlog |
| Scrutiny collector 0.9.5, node_exporter 1.12.1 | nothing to change | — |
| Beszel agent 0.21.x | `PORT` is a legacy fallback for `LISTEN` (`agent/server.go:256-263`). Since 2026-11, `HUB_URL` has a scheme (`group_vars/all/vars.yaml:85`), so agents use WebSocket | `PORT`: backlog (fleet-wide). `HUB_URL`: already done |
| openSeaChest 26.03.2 | every flag is valid. `vars/main.yaml:4`, `files/hard_drive_power_management.sh` and `files/config.json` are stale. The SATA udev rule writes `link_power_saving_policy`, but the attribute is `link_power_management_policy`; it isn't rendered on nas-01 | backlog |
| geerlingguy.security 3.0.2 | writes `ChallengeResponseAuthentication`, a deprecated alias of `KbdInteractiveAuthentication` (sshd_config(5) L977-978) | backlog (an upstream fix) |

## Docker 29.9.2 and Compose 5.6.1

| Finding | Outcome |
|---|---|
| `--security-opt` with a colon is deprecated. calibre uses `seccomp:unconfined` (template :11), and its test asserts it (`tests/test.yml:143`) | `seccomp=unconfined` in both (this rebuild) |
| fresh installs use the containerd image store | accepted, with a 192 GiB root (README decision 1) |
| `links:` in manyfold (`:24`) and nextcloud (`:7`) is still accepted; nextcloud would need `depends_on` in its place | backlog |
| no `version:` keys and no unsupported Swarm keys | — |

## Stacks

| Stack (version) | Finding | Outcome |
|---|---|---|
| DSM 1.3.2 (`provider-latest`) | stale sources are dropped after an hour, so `HOSTNAME` must be set when Traefik starts | README decision 10 (this rebuild) |
| Traefik v3.7.16 (tag `3`) | v3.7.12 and later warn for each entrypoint that has no `aliasHeadersStrategy`; `keep` keeps today's behaviour. `templates/traefik.yml.j2` is rendered, never mounted, and mis-nested | backlog: a shared role on five hosts |
| paperless-ngx 3.3.3 (`latest`) | `docs/migration-v3.md:81` says `PAPERLESS_DBENGINE` is now required for PostgreSQL, but the code still picks PostgreSQL when `PAPERLESS_DBHOST` is set (`src/paperless/settings/custom.py:226-229`), so today's install works. Upstream's reference compose for 3.3.3 pins Gotenberg `8.37` (`docker/compose/docker-compose.postgres-tika.yml:70`); the migration guide doesn't mention Gotenberg, and 7.10 is untested with 3.x. `PAPERLESS_SECRET_KEY` is now mandatory (`:9`), and the role already sets it | `PAPERLESS_DBENGINE: postgresql`, Gotenberg `8.37`, and a README (this rebuild) |
| frigate 0.18.2 (`stable`) | invalid config; the Traefik label targets port 5000 | the role fix below (this rebuild; frigate stays undeployed) |
| Immich v3.3.5 (`release`) | `IMMICH_MACHINE_LEARNING_HOST` and `vars/main.yaml:2` are dead. Upstream pins `IMMICH_VERSION=v3`. Moving the upload mount from `/usr/src/app/upload` to `/data` is a one-way DB path migration, and the old path still works | backlog |
| scrutiny 0.9.5 (`latest-web`) | upstream has used influxdb 2.8 since 0.9.0, and now mounts the config directory instead of two file binds | backlog: a pinned database, and not required by the version |
| nextcloud 29 (pinned) | EOL since 2025-04; the current release is 35.0.2; upgrades go one major version at a time | backlog: its own project |
| manyfold 0.153.0 | `links:`; `?pool=5` [I] | backlog |
| diun 4.33.0 | a swarm provider on hosts that aren't in a swarm [I]; the role is shared | backlog |
| Linkwarden v2.16.3 | `NEXTAUTH_URL` should end in `/api/v1/auth`. Today it is `http://localhost:3000` (compose `:67`), and login works | none: Linkwarden was removed from nas-01 on 2026-12-15 |
| Linkding 1.47 | blocks internal hosts unless `LD_ALLOWED_INTERNAL_HOSTS` is set. That matters only for bookmarking LAN URLs | no change: a behaviour choice |
| Forgejo | binds `/etc/timezone` (compose `:20`), which 26.04 doesn't ship | the bind is dropped (this rebuild) |
| media_sync, distro_iso, gpu hub, forgejo_runner 13.2.0, hardlink_manager, tsdproxy 2.3.4, the DSM provider | nothing to change | — (tsdproxy's admin page is open to RFC1918 [I]: backlog) |

**One live check worth a look (not a rebuild step).** Paperless v3 migrates only from 2.20.15
(`migration-v3.md:5`). Its About page shows the version that is running now.

## The frigate role fix (0.18.2)

- **Config,** `files/nas-01/frigate-config.yml`:
  - each input's `roles` becomes `[detect, record]`, because 0.18 requires a detect input;
  - `record.retain` becomes `record.continuous.days: 7`, which is what the old `mode: all` meant
    (`frigate/config/camera/record.py:113-158`);
  - `tls: {enabled: false}`, so port 8971 serves plain HTTP behind Traefik;
  - `version: 0.18-0`, so frigate doesn't run its config migrations on the file;
  - `detect.enabled` and `record.enabled` stay false, as they are today.
- **Compose,** `roles/docker_compose_frigate/files/docker-compose-frigate.yaml`:
  - the Traefik service port moves from 5000, which is unauthenticated, to 8971, which is authenticated;
  - `shm_size` goes from 64mb to 512mb, and `stop_grace_period: 30s` is added, as in upstream's example;
  - `stable` and `privileged: true` stay, as upstream's example has them.
- **Role:** a README, and asserts on `frigate_config_file_path` and `frigate_storage_directory`.
- **What validates it:** only the 0.18.2 source and docs. frigate stays undeployed, so no run proves the fix.

## GitHub installs through `github_release_install`

| App | Repo | Asset pattern | Type | Binary | Version check |
|---|---|---|---|---|---|
| SnapRAID | amadvance/snapraid | `_amd64\.deb$` | deb | `/usr/bin/snapraid` | regex `v([0-9]+\.[0-9]+)` |
| SnapRAID Daemon | amadvance/snapraid-daemon | `_amd64\.deb$` | deb | `/usr/bin/snapraidd` | regex `v([0-9]+\.[0-9]+)` |
| mergerfs | trapexit/mergerfs | `<distribution>-<release>_amd64\.deb$`, and arm64 likewise | deb | `/usr/bin/mergerfs` | the default; it prints `mergerfs v2.42.0` |
| openSeaChest | Seagate/openSeaChest | `_amd64\.deb$` | deb | `/usr/local/bin/openSeaChest_PowerControl` | command `… --noBanner --version`, regex `Utility Version: ([0-9]+\.[0-9]+\.[0-9]+)` |

- **mergerfs-tools publishes no releases,** so it stays a git clone plus `make install`.
- **The mergerfs deb** also ships `/sbin/mount.mergerfs` and a setuid `mergerfs-fusermount`. It depends on
  `fuse`, which fuse3 provides.
- **The role's call sites go from 9 to 13.** On 2026-11-15 they are:
  - three playbooks: htpc-01, media-01, wsl-01;
  - six roles: beszel_agent, ipmitool_asrock_fan_control, pbs_exporter, scrutiny_collector, topgrade,
    zfs_exporter.

  The updater fix (`--force-confdef --force-confold`) covers every one of them. Today topgrade is the only deb
  caller (`roles/topgrade/tasks/install.yaml:10`; every other caller passes `tarball` or `binary`).
- **If a version regex is wrong,** the role reinstalls on every run. The second full run's `changed=0` check
  catches that.
