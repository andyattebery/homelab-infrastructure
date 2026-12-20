# btrbk

Researched 2026-10-25. Sources are btrbk's own docs (README, btrbk(1), btrbk.conf(5),
ssh_filter_btrbk(1), the FAQ and the ChangeLog, all on the master branch, which carries release
0.32.7), its GitHub issues, and the Debian, Ubuntu and Fedora package and security trackers.
Nothing was run. Quotes are from the man pages unless a source says otherwise, and some are
sentence fragments. **[I]** marks inference.

## Status

- **Latest release: 0.32.7, tagged 2026-07-19.** It fixes CVE-2026-62943 in `ssh_filter_btrbk.sh`
  (see "Privileges" below), plus minor bugfixes.
  - The release before it, 0.32.6, is from 2023-03-25.
  - In 2021–2022 a release came out every one to four months.
  - There are no GitHub release objects: the tags are the releases, and the ChangeLog has no dates.
- **One maintainer.** Almost every commit is by Axel Burri (digint).
  - 2025–2026 saw a handful of commits.
  - Of the 19 newest issues (#640–#658), 18 are open and 9 have no comment.
  - Asked "Is this project dead?" (#614, 2025-04), he answered "No, it's not dead", but said he was
    busy.
- **A single Perl script** (GPL-3.0), dating from 2015. It needs:
  - btrfs-progs ≥ 4.12 and Perl;
  - ssh, for remote hosts;
  - mbuffer ≥ 20180505, for rate limits, buffers and progress.

## Snapshots and retention

- **Location and names:** snapshots go in `snapshot_dir`, which must already exist, as
  `<snapshot_name>.<timestamp>`.
  - `timestamp_format` is `short`, `long` or `long-iso`.
  - The default has been `long` (e.g. `20150825T1531`) since 0.32.0.
- **When:** `snapshot_create always|onchange|ondemand|no`, default `always`. With `ondemand`, a
  snapshot is taken only when a target is reachable.
- **Retention is two settings:**
  - `snapshot_preserve_min all|latest|<N>{h,d,w,m,y}` keeps everything younger than N,
    "regardless of how many there are". **The default is `all`, which never deletes.**
  - `snapshot_preserve no|<policy>`, where `<policy>` is `[<hourly>h] [<daily>d] [<weekly>w]
    [<monthly>m] [<yearly>y]`. Each value says "how many hours/days/… back", and `*` means all.
    The setting "has no effect if 'snapshot_preserve_min' is set to all (the default)".
  - Buckets:
    - hourly: the first snapshot of an hour;
    - daily: the first of a day, starting at `preserve_hour_of_day` (default 0);
    - weekly: the first daily on `preserve_day_of_week` (default sunday);
    - monthly and yearly: the first weekly of the month, the first monthly of the year.
- **Retention counts time, not snapshots** [I]. `30d` keeps daily snapshots reaching 30 days back,
  where sanoid's `daily = 30` keeps 30 of them. The two agree when every run happens and drift
  apart when runs are missed. A request for count-based retention was closed (#388, 2021).

## Replication

- **Targets:** `target [send-receive|raw] <dir>|<url>`, with `ssh://host[:port]/dir`.
  send-receive is "the recommended (standard) target type".
- **Push or pull:**
  - Push: the source's config names an ssh target.
  - Pull: the backup host's config names the source as `volume ssh://host/…` (README,
    "Fileserver-initiated Backups from Several Hosts").
  - "the btrbk package is not required on the remote side, but you will need the `btrfs`
    executable" (README).
  - Both at once: the README's "Multiple btrbk instances" example runs btrbk on the source for its
    snapshots, and on the server with `snapshot_create no` to fetch them.
- **Incrementals:**
  - A run "transfers all missing snapshots needed to satisfy the configured target retention
    policy, incrementally from the latest common parent subvolume found".
  - With no common parent it sends a full backup, unless `incremental strict` forbids that.
  - `incremental_prefs` (0.32.0) orders the candidates, and `incremental_clones` (default yes)
    adds `-c` clone sources.
- **The common base, without bookmarks:**
  - "the latest snapshot/backup pair are always preserved, regardless of the retention policy";
  - "If any target is unreachable or has errors, all snapshots are preserved in order not to break
    the incremental chain."
  - [I] A ZFS bookmark costs no space. A pinned btrfs snapshot holds every block changed since it
    was taken, and during an outage btrbk holds every snapshot.
- **Destination retention:** `target_preserve_min` and `target_preserve`, with the same syntax and
  the same `all` default, are applied in the same run.
- **`archive <source> <target> [--raw]`:**
  - It copies every btrbk subvolume from one backup directory to another, with its own
    `archive_preserve*` retention, "useful for creating extra archive copies".
  - Nested subvolumes on the target must be created by hand.
  - btrbk(1) doesn't say whether either side may be an ssh URL.
- **Raw targets** (experimental): send streams written as files to any filesystem, optionally
  compressed and encrypted (gpg or openssl).
  - "As soon as a single 'incremental' backup file is lost or corrupted, all later incremental
    backups become invalid".
  - There is "no support for rotation of incremental backups".
  - Since 0.32.6, old remote raw backups are no longer deleted (#651, open, no reply).

## Commands, exit codes, scheduling

- **Commands:**
  - `run`, `dryrun`, `snapshot`, `prune`;
  - `resume`: transfer and prune without taking a snapshot;
  - `archive`;
  - `clean`: delete garbled backups;
  - `list snapshots|backups|latest|config|…`, `stats`, `usage`, `diff`, `origin`, `extents`, `ls`,
    `config print`.
- **Exit codes:**
  - 0: no problems;
  - 1: generic error;
  - 2: parse error;
  - 3: lockfile held;
  - 10: "At least one backup task aborted";
  - 255: script error.
- **Output and logging:**
  - `--format raw` prints quoted key=value pairs.
  - `lockfile` takes an flock(2) lock, and `--lockfile` exits if the lock is held.
  - `transaction_log` and `transaction_syslog` record every snapshot, send-receive and delete.
- **Scheduling:**
  - Upstream ships `btrbk.service` (a oneshot running `btrbk run`) and `btrbk.timer` (daily,
    `Persistent=true`).
  - Several configs mean several units, each passing `-c`, or one config with `group`/`noauto`
    sections and filter arguments [I].
- **No hooks** run around snapshots or transfers [I: none among the documented options]. The
  contrib `btrbk-mail` wrapper maps the exit codes to mail.
- **Not built in:** retries (#642) and a check that a target disk is mounted (#520).

## Privileges and `ssh_filter_btrbk.sh`

- **Root:** btrfs snapshot, send, receive and delete need root. There is no equivalent of
  `zfs allow` [I]. `ssh_user` defaults to root.
- **Non-root routes** are set with `backend`:
  - `btrfs-progs-sudo` or `btrfs-progs-doas` (0.32.1) prefix `sudo -n` or `doas -n`, with sudoers
    rules for the btrfs subcommands. The README gives no example rule.
  - `btrfs-progs-btrbk` is digint's btrfs-progs fork, which builds one binary per subcommand with
    file capabilities:
    - `btrfs-receive`: cap_chown, cap_dac_override, cap_dac_read_search, cap_fowner, cap_sys_admin,
      cap_mknod;
    - `btrfs-send`: cap_dac_read_search, cap_fowner, cap_sys_admin.
- **`ssh_filter_btrbk.sh`** is a forced command in `authorized_keys`. It runs
  `SSH_ORIGINAL_COMMAND` only if the command matches an allowlist:
  - `--source` (snapshot + send) and `--target` (receive + mkdir);
  - `--delete`, `--info`;
  - `--restrict-path <path>`, which can't name single subvolumes, because receive takes a
    directory;
  - `--sudo`, `--log`.
  - The README's example: `command="ssh_filter_btrbk.sh -l --target --delete",restrict <pubkey>`.
- **CVE-2026-62943** (GHSA-pf45-7g54-65h5, published 2026-07-19, CVSS 4.0 score 8.7):
  - The flaw: a missing end-of-string anchor lets the key's holder append a pipe and run any
    command as that ssh account.
  - It affects 0.29.0–0.32.6 and is fixed in 0.32.7.
  - "Deployments that do not use ssh_filter_btrbk.sh in authorized_keys are not affected."
  - The advisory's workarounds include running the server as a "fetch-only backup source" instead
    of a "backup target".
  - An earlier bypass was fixed in 0.31.2 (2021).
- **Distro fixes as of 2026-10-25:**
  - Fedora 44 has the fix (0.32.7-1, FEDORA-2026-131c82812a, 2026-07-21).
  - Debian marks bookworm (postponed) and trixie (no DSA) vulnerable, as a minor issue. forky and
    sid are unfixed.
  - Ubuntu marks every release "Needs evaluation".

## Transfer options

- `stream_compress` takes gzip, pigz, bzip2, pbzip2, bzip3, xz, lzo, lz4 or zstd, which must exist
  on both ends. There are options for level, threads, and zstd's `--long` and `--adapt`.
- `stream_buffer`, `stream_buffer_remote`, `rate_limit` and `rate_limit_remote` run through mbuffer.
  `ssh_identity`, `ssh_compression` (default no) and `ssh_cipher_spec` set the ssh options.
- `send_protocol` and `send_compressed_data` (experimental, 0.32.6) add `--proto` and
  `--compressed-data` to the send.
  - btrbk's man page says protocol 2 needs btrfs-progs ≥ 5.19.
  - **btrfs-send's own docs say btrfs-progs 6.0 on both ends and Linux 6.0 on the sender**, and
    that protocol 1 is the default.

## Restore

- "Btrbk does not provide any mechanism to restore your backups". The README's procedure:
  1. `btrfs send` the backup back, incrementally with `-p` where possible, and `btrfs receive` it
     next to the broken subvolume.
  2. Move the broken subvolume aside. Put a **writable snapshot** of the received one in its place
     with `btrfs subvolume snapshot`, without `-r`.
  3. Keep the received snapshot on both sides until btrbk's next backup, "in order to keep the
     incremental chain alive".
- **Never use `btrfs property set` to make a received subvolume read-write.** It "leaves 'Received
  UUID' in a false state which causes btrbk to fail on subsequent incremental backups". btrfs now
  refuses it without force.
- Other contrib tools:
  - `contrib/tools/btrbk_restore_raw.py` restores raw targets.
  - `contrib/cron/btrbk-verify` compares a source with its backup by checksum.

## Pitfalls

- **Nested subvolumes are not in a snapshot.** "a subvolume or a snapshot is effectively a barrier"
  (btrfs docs). Keeping data out of a backup means putting it in its own subvolume. There are no
  exclude patterns (#258, open since 2018).
- **The top-level subvolume:**
  - "Btrbk is designed to operate on the subvolumes *within* a root subvolume" (FAQ).
  - `subvolume .` is discouraged, because the snapshots would land inside the source.
  - A top level made by btrfs-progs older than 4.16 has no UUID, and btrbk aborts on it.
- **UUIDs must be unique.** A `dd` clone of a filesystem duplicates them; `btrfstune -u` fixes
  that. Sending a backup back to the disk it came from is a full send (#658, open).
- **Snapshots pile up on the source** while a target is down (see "Replication").
- **Open bugs worth knowing:**
  - #160: `lremovexattr security.selinux` "Permission denied" (open since 2017).
  - #624: a system slowdown reported since about kernel 6.12 (2025).
  - #196: handling of interrupted backups (open since 2017). `clean` removes the garbled result.

## Packaging

| Release | btrbk | Notes |
|---|---|---|
| Ubuntu 22.04 jammy | 0.31.3-1 | predates `incremental_prefs` and the `long` default (0.32.0), the doas backend (0.32.1) and send protocol 2 (0.32.6) [I] |
| Ubuntu 24.04 noble | 0.32.5-1 | |
| Ubuntu 26.04 resolute | 0.32.6-2 | |
| Debian 13 trixie | 0.32.6-2 | recommends mbuffer and openssh-client |
| Fedora 44 | 0.32.7-1.fc44 (updates) | ships `/usr/share/btrbk/scripts/ssh_filter_btrbk.sh` and the systemd units |

- Every package is architecture-independent (`all` on Debian and Ubuntu, `noarch` on Fedora), so
  arm64 is covered.
- On rpm-ostree systems such as Bazzite, the Fedora package has to be layered. There is no
  Homebrew formula: one has been requested (#653, open) [I]. The repo installs Bazzite tools
  through Homebrew (`ansible/playbook-htpc-01.yaml:357`).

## Ansible

There is no upstream role. Two third-party ones exist; their quality was not assessed:
- `gliech.btrbk`: one release, v1.0.0 (2024-09-01), with 28 downloads.
- The `btrbk` role in the `alphanodes.setup` collection, 1.0.9 (2026-02-08), for Debian and
  Ubuntu.

## Sources

- **btrbk's docs:**
  - [README](https://raw.githubusercontent.com/digint/btrbk/master/README.md)
  - [btrbk(1)](https://raw.githubusercontent.com/digint/btrbk/master/doc/btrbk.1.asciidoc)
  - [btrbk.conf(5)](https://raw.githubusercontent.com/digint/btrbk/master/doc/btrbk.conf.5.asciidoc)
  - [ssh_filter_btrbk(1)](https://raw.githubusercontent.com/digint/btrbk/master/doc/ssh_filter_btrbk.1.asciidoc)
  - [FAQ](https://raw.githubusercontent.com/digint/btrbk/master/doc/FAQ.md)
  - [ChangeLog](https://raw.githubusercontent.com/digint/btrbk/master/ChangeLog)
  - [install.md](https://raw.githubusercontent.com/digint/btrbk/master/doc/install.md)
  - the units: [btrbk.service.in](https://raw.githubusercontent.com/digint/btrbk/master/contrib/systemd/btrbk.service.in), [btrbk.timer.in](https://raw.githubusercontent.com/digint/btrbk/master/contrib/systemd/btrbk.timer.in)
  - [tags](https://github.com/digint/btrbk/tags)
  - [btrfs-progs-btrbk](https://github.com/digint/btrfs-progs-btrbk)
- **Issues:** `https://github.com/digint/btrbk/issues/<n>` for #160, #196, #258, #388, #520, #614,
  #624, #642, #651, #653 and #658.
- **The CVE:**
  - [GHSA-pf45-7g54-65h5](https://github.com/digint/btrbk/security/advisories/GHSA-pf45-7g54-65h5)
  - [Debian tracker](https://security-tracker.debian.org/tracker/CVE-2026-62943)
  - [Ubuntu](https://ubuntu.com/security/CVE-2026-62943)
  - [Fedora advisory](https://linuxsecurity.com/advisories/fedora/fedora-44-btrbk-2026-131c82812a)
- **btrfs:** [btrfs-send](https://btrfs.readthedocs.io/en/latest/btrfs-send.html),
  [Subvolumes](https://btrfs.readthedocs.io/en/latest/Subvolumes.html)
- **Packages:** [Debian](https://packages.debian.org/trixie/btrbk),
  [Launchpad](https://launchpad.net/ubuntu/+source/btrbk),
  [Fedora](https://packages.fedoraproject.org/pkgs/btrbk/btrbk/)
- **Ansible Galaxy:** [roles](https://galaxy.ansible.com/api/v1/roles/?keywords=btrbk),
  [alphanodes.setup 1.0.9](https://galaxy.ansible.com/api/v3/plugin/ansible/content/published/collections/index/alphanodes/setup/versions/1.0.9/)
