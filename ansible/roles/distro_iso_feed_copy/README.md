# distro_iso_feed_copy

Keeps the ISOs of chosen distros on a USB drive current: installs [distro-iso-feed-copy](https://github.com/andyattebery/distro-iso-feed-copy)
from its latest GitHub release, writes its config, and has systemd start a copy when the drive is plugged in and when
distro-iso-feed-downloader has placed a new ISO.

## Status: Production

Debian and Ubuntu only: it installs its packages with apt.

## Required inputs

- `distro_iso_feed_copy_source_directory_path`: the folder that distro-iso-feed-downloader writes to, with its `.state/state.json`. A wrong
  one: every copy fails, and nothing on the drive changes.
- `distro_iso_feed_copy_drive`: the drive's partition, by its name in `/dev/disk/by-id/`, which has the serial number in it. **With a wrong
  one, nothing ever starts, and nothing says so.** `ls /dev/disk/by-id/` on the host shows the right one.
- `distro_iso_feed_copy_distros`: a list of distro-iso-feed names, such as `debian:netinst`. Only names that the downloader on this host
  downloads can be copied: any other makes each copy report a problem. A name taken off the list also takes its ISO off the drive.

## Optional inputs

- `distro_iso_feed_copy_file_system` (default `""`): for `mount -t`. Empty, `mount` finds out by itself. `exfat-fuse` has to be named, because
  `mount` never picks it: without the name, and without the kernel's exFAT driver, every copy fails.
- `distro_iso_feed_copy_packages` (default `[]`): installed on top of `rsync`, `jq`, `curl`, `unzip`, `bzip2` and `xz-utils`, which the script
  needs itself. For a driver such as `exfat-fuse`.
- `distro_iso_feed_copy_folder` (default `distro-iso-feed`): the script's folder on the drive. **rsync deletes everything in it that isn't the
  current ISO of a name on the list.** With another name, the copies start over in the new folder, and the old one stays.
- `distro_iso_feed_copy_request_file_path` (default `""`: nothing is watched): a file that asks for a copy. systemd starts one when it appears,
  and deletes the file. Its folder has to exist and can't be the source folder, which the services can't write to. Emptied again later, the two
  units that watch for it stay on the host.
- `distro_iso_feed_copy_pushover_token` and `distro_iso_feed_copy_pushover_user_key` (default `""`): without both, no message is sent. With a
  wrong one, the ISOs are copied and the service still fails.
- `distro_iso_feed_copy_repo` (default `andyattebery/distro-iso-feed-copy`): `owner/repo`, as `github_release_install` takes it.
- `distro_iso_feed_copy_binary_path` (default `/usr/local/bin/distro-iso-feed-copy`) and `distro_iso_feed_copy_config_file_path` (default
  `/etc/distro-iso-feed-copy.env`). The config is readable by root only, since the token is in it.

## Example

From `playbook-nas-01.yaml`:

```yaml
- role: distro_iso_feed_copy
  vars:
    distro_iso_feed_copy_source_directory_path: /mnt/storage/Software/Linux
    distro_iso_feed_copy_drive: /dev/disk/by-id/usb-SanDisk_Extreme_AA010730141448193321-0:0-part1
    distro_iso_feed_copy_packages: [exfat-fuse]
    distro_iso_feed_copy_file_system: exfat-fuse
    distro_iso_feed_copy_request_file_path: "{{ docker_compose_dst_data_directory_path }}/distro-iso-feed-downloader/hook/request"
    distro_iso_feed_copy_pushover_user_key: "{{ pushover_user_key }}"
    distro_iso_feed_copy_distros:
      - arch:iso
      - debian:netinst
  tags: distro_iso
```

## What starts a copy

| What | Unit | Message |
| --- | --- | --- |
| the drive appears, or the host starts with it | `distro-iso-feed-copy.service`, wanted by the drive's own device unit | yes |
| `sudo systemctl start distro-iso-feed-copy` | the same | yes. Without the drive it only fails, with exit code 3 |
| the request file appears | `distro-iso-feed-copy-after-download.path`, which starts the service of the same name | never |

Both services run the same script, and a lock lets only one work at a time. The role itself never starts a copy.

A copy that a download started fails quietly: it shows in `systemctl --failed`, and `journalctl -u 'distro-iso-feed-copy*'` has the reason.
Without the drive, that one ends well and says nothing.

## Traps

- **The drive must not be mounted by anything else.** The script stops if it is.
- **Another drive:** put its name into `distro_iso_feed_copy_drive` and run the playbook. `systemctl reenable` then takes away the link at the
  former drive's unit. The role looks for the new link itself, since `systemctl is-enabled` already says yes with only the old one.
- **`exfat-fuse` in place of the kernel's driver:** Ubuntu ships that driver in `linux-modules-extra`, and a VM with only the small kernel
  package doesn't have it.
- Between playbook runs, topgrade updates the script (`github_release_install`, "The on-host updater").

## Tests

The script has its own, in its repo. This role's are in `tests/distro-iso-feed-copy/`: the real role on Ubuntu 22.04 with systemd, in a
container.
