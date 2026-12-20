# sanoid and syncoid: versions, configuration, and pre-update snapshots (2026-10-26)

How sanoid and syncoid are installed and configured here, how they treat snapshots they didn't
take, how to keep pre-update snapshots off the backups, and how to get sanoid 2.3.0 onto a host
whose release doesn't ship it.

Researched 2026-10-25 and 2026-10-26 from sanoid's docs, source and packaging, OpenZFS's source,
and this repo. **[I]** marks inference.

## Bottom line

- **sanoid prunes only `autosnap_*` snapshots.** It never prunes or monitors anything else, so
  whatever takes the pre-update snapshots has to prune them.
- **syncoid copies pre-update snapshots to the backups, and nothing there removes them.** It sends
  every snapshot with `-I`, and the sanoid on the backups skips non-`autosnap` names.
- **Keep them off the backups with `--exclude-snaps`** on the sending host's jobs.
  - That needs syncoid 2.3.0. nas-01 runs Ubuntu 22.04.5, whose package is 2.1.0.
  - Until nas-01 runs Ubuntu 26.04, build the 2.3.0 package once per release and publish it to the
    `homelab` Debian registry on Forgejo, rather than building it inside a role.
- **If copies on the backups are wanted,** prune them in `syncoid_destination`, right after
  sanoid's own prune.

## Versions

- **Hosts:**
  - nas-01 runs Ubuntu 22.04.5 (`hardware/host-inventory.md:119`), with sanoid 2.1.0.
  - backup-01 runs Debian 13 (`hardware/host-inventory.md:147`), with 2.2.0.
  - offsite-nas runs sanoid as well (`hardware/host-inventory.md:174`).
- **Packaged versions:**
  - Ubuntu: 2.1.0 on 22.04, 2.2.0 on 24.04 and 25.10, and 2.3.0 on 26.04 (`2.3.0-1` in resolute).
  - Debian: 2.1.0 on Debian 12, and 2.2.0 on Debian 13.
  - No PPA or backport of 2.3.0 for Ubuntu 22.04 was found.
- **Releases are rare.** There have been three since 2.0.3: 2.1.0, 2.2.0 and 2.3.0.
- **What changed between 2.1.0 and 2.3.0** that matters here, from the CHANGELIST:
  - 2.2.0: "implemented target snapshot deletion" (`--delete-target-snapshots`).
  - 2.2.0: "rollback is now done implicitly instead of explicit". That is the forced receive
    described under "Behaviour that matters".
  - 2.3.0: "add --include-snaps and --exclude-snaps options".
  - 2.3.0: "remove iszfsbusy check to boost performance".
    - Before 2.3.0, sanoid skipped pruning a dataset it found busy. [I] Busy means a `zfs send` or
      `receive` in progress.
    - Its pruning can now run during a syncoid transfer.
    - [I] A snapshot that is being sent can't be destroyed, so the cost should be a failed prune
      that the next run repeats.
  - 2.3.0: "fix debian packaging with debian 12 and ubuntu 24.04".

## How they're configured here

- **Roles:**
  - `sanoid` installs the package and writes `sanoid.conf`.
  - `syncoid_source` runs syncoid on the sending host, one systemd oneshot per dataset, with the
    `pre`/`post` sync commands of each job.
  - `syncoid_destination` sets up the receiving user and the destination's sanoid.
  - `backup_destination` includes `syncoid_destination` on both backup hosts
    (`ansible/roles/backup_destination/tasks/main.yaml`).
- **syncoid's flags:**
  `--no-privilege-elevation --recursive --compress lz4 --no-sync-snap --create-bookmark`
  (`ansible/roles/syncoid_source/defaults/main.yaml:2`).
- **Delegation:**
  - The source user has `mount,send,hold,snapshot,destroy`
    (`ansible/roles/syncoid_source/tasks/source_dataset.yaml:4`).
  - The destination user has a set that includes `destroy`, `receive` and `rollback`
    (`ansible/roles/syncoid_destination/tasks/main.yaml:43`).
- **Topology:**
  - nas-01 pushes `tank` and `sink`, recursively, to backup-01 (`ansible/playbook-nas-01.yaml:383-401`)
    and to offsite-nas (`409-443`).
  - backup-01 forwards `backups/pbs` to offsite-nas (`ansible/playbook-backup-01.yaml:118-147`).
- **Retention on the backups:**
  - backup-01 (`ansible/playbook-backup-01.yaml:69-76`) gets `autosnap: false`, `autoprune: true`,
    30 daily and 6 monthly from `syncoid_destination`
    (`ansible/roles/syncoid_destination/tasks/main.yaml:59-76`).
  - offsite-nas (`ansible/playbook-offsite-nas.yaml:24-33`) uses its own
    `ansible/files/offsite-nas/sanoid.conf`: 30 daily, 12 monthly and 1 yearly for `backups/tank`
    and `backups/sink`.
- **Units:**
  - `sanoid.timer` fires every 15 minutes, with `Persistent=true`.
  - `sanoid-prune.service` runs `sanoid --prune-snapshots` after `sanoid.service`.
  - That is upstream's Debian packaging; [I] the distro packages ship the same units.
- **offsite-nas sleeps between syncs.**
  - The offsite job's pre-sync command wakes it, and its post-sync command signals shutdown_tracker
    (`ansible/playbook-nas-01.yaml:430-433`).
  - Once every expected source has signalled, offsite-nas schedules `systemctl poweroff` after a
    30 s grace by default (`ansible/roles/shutdown_tracker/README.md`).

## Behaviour that matters for pre-update snapshots

- **sanoid counts and prunes only `autosnap` snapshots.**
  - It skips any snapshot whose name doesn't start with `autosnap` and end in `_…ly`. The test in
    the 2.3.0 source is `if ($snapname =~ /^autosnap/)`.
  - A `pre-update_…` snapshot is never pruned, and never monitored.
- **Giving pre-update snapshots sanoid names doesn't work.**
  - sanoid prunes a snapshot once it is older than the type's count times its period, and more
    snapshots of that type remain than the count allows:
    `my $maxage = ( time() - $config{$section}{$type} * $period );`
  - It takes snapshots for every type whose count is above 0.
  - So a snapshot named `autosnap_…_frequently` doesn't survive [I: read from the prune and take
    code]:
    - **With `frequently` at 0,** the next prune run destroys it.
    - **With `frequently` above 0,** sanoid's own frequent snapshots push it out within N periods.
- **syncoid sends every snapshot.** Its incremental send is `-I` unless `--no-stream` is given, and
  it doesn't filter snapshots by who made them.
  - `--no-sync-snap` makes it "restrict itself to existing snapshots".
  - So every pre-update snapshot under a replicated dataset reaches the backups.
- **syncoid has no retention of its own on the destination.**
  - `--delete-target-snapshots`: "snapshots which are missing on the source will be destroyed on
    the target."
  - `--exclude-snaps`: "Exclude specific snapshots that match the given regular expression."
- **syncoid's forced receive.**
  - syncoid passes `-F` to `zfs receive` unless `--no-rollback` is given, and the repo's command
    doesn't give it.
  - A forced incremental receive looks for its starting snapshot anywhere in the target's history,
    and destroys every target snapshot after it. The OpenZFS source (`dmu_recv.c`) says: "Destroy
    any snapshots of drc_tofs (origin_head) after the origin".
  - So after a `zfs rollback -r` on the source, the next sync destroys the backups' copies of the
    snapshots that the rollback destroyed [I: each piece verified, not run end to end].

## Decision: pre-update snapshots on the backups

**The question:** syncoid copies every pre-update snapshot to backup-01 and offsite-nas, and
nothing there removes them. Should they be kept off the backups, or pruned there?

**`--exclude-snaps` on the sending host's jobs, with sanoid 2.3.0 from the `homelab` registry.**
- **For:**
  - Nothing reaches the backups, so nothing needs pruning there, and nothing that can destroy
    snapshots runs on a backup host.
  - The package takes the repo's route for packages a host needs over time. One
    architecture-independent build serves every host.
- **Against:**
  - A package has to be built and published until nas-01 runs Ubuntu 26.04.
  - The upgrade changes sanoid's behaviour on nas-01's existing snapshots (see "Versions").
  - The backups lose the exact pre-update point. The next autosnap carries the same data [I].

**`--delete-target-snapshots`.**
- **For:** syncoid does it.
- **Against:**
  - It also deletes the autosnaps each backup keeps longer than the source does. That collapses
    their own retention to the source's.
  - It needs 2.2.0, which nas-01 doesn't have.

**A prune in `syncoid_destination`, after sanoid's own.**
- **For:**
  - Both backup hosts already get their retention from that role.
  - It runs locally, works with any syncoid version, and covers every source.
- **Against:**
  - A prune has to be deployed to the destinations, and its name prefix has to agree with the
    source's.
  - On offsite-nas it runs only while that host is awake.

**A prune run by the sending host after each sync.**
- **For:** any syncoid version, and it reaches any destination the source pushes to.
- **Against:**
  - It runs `zfs destroy` on a backup host over ssh.
  - Each job needs a post-sync entry, and on the offsite job it must come before the completion
    signal.

**Recommendation: `--exclude-snaps`, with sanoid 2.3.0 from the `homelab` registry wherever the
sending host lacks it.** A rollback happens on the source, which is where the snapshots are, and
the backups keep their autosnaps.

**If copies on the backups are wanted:** use the prune in `syncoid_destination`.

**What would change it:**
- **nas-01 moving to Ubuntu 26.04 soon.** Then no package is needed.
- **The upgrade's behaviour changes being unacceptable on nas-01.** Then use the destination
  prune.
- **A destination outside this repo that should keep copies.** Then use the sending host's
  post-sync prune.

## Configuration the design needs

- **The flag:** `--exclude-snaps` with a pattern for the pre-update prefix, such as `^pre-update_`
  [I: the regex is matched against the snapshot name].
  - It goes into each job that sends the docker datasets, by overriding `syncoid_command`, a role
    default, in the job's include.
  - If the datasets sit under nas-01's `tank` or `sink`, those are the two jobs in
    `ansible/playbook-nas-01.yaml:383-401` and `409-443`.
- **The package:** an apt source for the `homelab` registry on each sending host that lacks 2.3.0,
  set up once.
- **For the destination-prune alternative instead:** `syncoid_destination` installs the prune and
  runs it right after sanoid's own, for example as an `ExecStartPost=` drop-in on
  `sanoid-prune.service`.

## Installing sanoid 2.3.0

### Which hosts need it

- **Only the sending host.** In push mode, syncoid runs there and calls `zfs` and the transport
  tools on the destination over ssh [I]. backup-01 and offsite-nas keep their own packages.
- **A sending host on Ubuntu 26.04** gets 2.3.0 from the archive and needs nothing extra.

### How sanoid's docs install it

`INSTALL.md`, for Debian and Ubuntu:

```bash
apt install debhelper libcapture-tiny-perl libconfig-inifiles-perl pv lzop mbuffer build-essential git
cd /tmp
git clone https://github.com/jimsalterjrs/sanoid.git
cd sanoid
# checkout latest stable release or stay on master for bleeding edge stuff (but expect bugs!)
git checkout $(git tag | grep "^v" | tail -n 1)
ln -s packages/debian .
dpkg-buildpackage -uc -us
sudo apt install ../sanoid_*_all.deb
```

The result, `sanoid_*_all.deb`, is architecture-independent: one build serves amd64 and arm64.

### Why not run that recipe from a role

- **It is the per-release chain this repo avoids.** Packages a host needs over time come from a
  repo its own apt reads, set up once
  (`research/turing-pi-cluster/orin-nano-qspi-updates.md:207-211`).
- **"Latest tag" upgrades a tool that destroys snapshots.** Any playbook run could install a new
  release that nobody has read. `git tag | grep "^v" | tail -n 1` also takes the last tag in git's
  default order, which sorts by name [I].
- **Every host would carry the build tools,** debhelper, build-essential and git, just to build the
  package.

### Publishing it to the registry

- Build the `_all.deb` from a release tag once, in a Forgejo Actions workflow, and publish it to
  the `homelab` org's Debian registry. That is how the L4T bootloader package reaches its host.
- The sending host gets that apt source once, and later releases arrive with `apt upgrade`.

## Constraints on a prune on the backups

These apply only if copies on the backups are wanted.
- **It may destroy only `<dataset>@<prefix>…` names.** Root on the destination, or the syncoid user
  with its delegated `destroy` on the whole backup dataset, can destroy any dataset and its whole
  history. A `zfs destroy` without the `@` would do exactly that [I].
- **Deleting a pre-update snapshot on a destination doesn't break replication** [I].
  - syncoid starts the next incremental from the newest snapshot both sides still have.
  - If the deleted snapshot was newer than every other shared one, `-I` sends it again, once. The
    next autosnap to replicate ends that.
- **offsite-nas is awake only around syncs.** A prune tied to sanoid runs while it is awake, as
  sanoid's own pruning does. `Persistent=true` makes a missed run fire soon after boot [I].
- **Each destination's N is separate from the source's.** N = 0 keeps none on the backups, with the
  same effect as `--exclude-snaps` [I].

## Not covered

- sanoid's own policy for the new docker datasets.
- Which syncoid jobs will carry them. That depends on which host and pool they live on.

## Open

- **Does upstream's Debian packaging for 2.3.0 build on Ubuntu 22.04?** The 2.3.0 notes fix it only
  for Debian 12 and Ubuntu 24.04. A build in a 22.04 container answers it.
- **What exactly did removing `iszfsbusy` change?** The pull request behind that CHANGELIST line
  would say whether pruning a snapshot mid-send fails safely.
- **Only if copies stay on the backups:**
  - Does syncoid carry snapshot user properties with the repo's flags? This matters for the image
    record.
  - Do the distro sanoid packages ship upstream's `sanoid-prune.service`, which the destination
    prune hooks into? `systemctl cat sanoid-prune.service` on each backup host answers it.

## Sources

- sanoid:
  - [README](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/README.md)
  - [sanoid source](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/sanoid)
    (`getsnaps`, `prune_snapshots`, `take_snapshots`)
  - [syncoid source](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/syncoid)
  - [CHANGELIST](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/CHANGELIST)
  - [INSTALL.md](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/INSTALL.md)
  - [releases](https://github.com/jimsalterjrs/sanoid/releases)
  - Debian units: [sanoid.timer](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/packages/debian/sanoid.timer),
    [sanoid-prune.service](https://raw.githubusercontent.com/jimsalterjrs/sanoid/master/packages/debian/sanoid.sanoid-prune.service)
- Packages: [repology](https://repology.org/project/sanoid/versions),
  [Ubuntu resolute](https://packages.ubuntu.com/source/resolute/sanoid)
- OpenZFS: [zfs-receive(8)](https://openzfs.github.io/openzfs-docs/man/master/8/zfs-receive.8.html),
  source [module/zfs/dmu_recv.c](https://raw.githubusercontent.com/openzfs/zfs/master/module/zfs/dmu_recv.c)
- This repo: the `sanoid`, `syncoid_source`, `syncoid_destination`, `backup_destination` and
  `shutdown_tracker` roles; `playbook-nas-01.yaml`, `playbook-backup-01.yaml` and
  `playbook-offsite-nas.yaml`; `files/offsite-nas/sanoid.conf`; `hardware/host-inventory.md`
