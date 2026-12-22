# beszel_agent

Installs the Beszel agent from its GitHub releases and runs it as a systemd service, updated daily.
The agent connects out to the hub over WebSocket, as the NixOS hosts' agents do
(`nix/modules/base.nix`). Without a WebSocket connection, the hub reaches the agent over SSH on its
port.

## Status: Production

Runs on every host `configure_server` sets up (`roles/configure_server/tasks/standard.yaml`), and on
the hosts whose playbooks call it directly.

## Inputs

### Required, from `group_vars/all` (no defaults in the role)

- **`beszel_hub_url`**: the hub's URL, scheme included.
  - Without the scheme the agent logs `invalid HUB_URL … must include scheme and host`, never dials the
    hub, and only waits on its port for the hub to connect over SSH.
- **`beszel_token`**: the token the agent presents over WebSocket. Here it is the hub's universal
  token (hub `/settings/tokens`), which lets an agent the hub doesn't know register itself.
  - With a wrong token the WebSocket registration fails, and the host shows in the hub only if the hub
    reaches it over SSH.
  - Set in `host_vars` to a system's own token, it keeps that system's hub entry when the host moves
    from SSH to WebSocket (see Traps).
- **`beszel_key`**: the hub's public key, which the agent authenticates the hub with.
  - With a wrong key the agent rejects the hub.

### Optional

- **`beszel_agent_port`** (default `45876`): where the agent's SSH server listens (`LISTEN`). It must
  match the port the hub dials for SSH.
- **`beszel_agent_bin_path`** (default `/usr/local/bin/beszel-agent`).
- **`beszel_agent_username`** (default `beszel`): the system user the agent runs as.
- **`beszel_agent_env_path`** (default `/etc/beszel-agent.env`): the root-only file holding `KEY` and
  `TOKEN`.
- **`beszel_agent_extra_filesystems`** (default `[]`): disks to show besides the root one
  (`EXTRA_FILESYSTEMS`).
  - Each entry is a device, a partition or a mount point, optionally followed by `__<name>` for the
    hub's charts, for example `sdc1__Media`.
  - A mount point works whatever the device is called on each host.
  - Empty, the agent shows only the root disk it finds itself. Btrfs filesystems and ZFS pools show
    regardless, as storage pools (agent 0.21.1: `agent/storage_pool.go`, `agent/btrfs/`), so a host
    whose disks are all btrfs or ZFS needs no entry here. ZFS also needs the agent to be able to open
    `/dev/zfs` (see Traps). Any other filesystem, ext4 or XFS for example, shows only when listed.
- **`beszel_agent_extra_env`** (default `{}`): more agent settings, as environment variables
  (beszel.dev/guide/environment-variables). Each entry becomes an `Environment=` line in the unit.
  - The unit is world-readable, so nothing secret goes here.
  - Quote every value. An unquoted `true` renders as `True`, and the agent's switches compare against the
    string `true`, so `SKIP_GPU: true` does nothing.
  - systemd expands `%` specifiers in `Environment=`, so a literal `%` must be written `%%`.
  - The agent reads only the names it knows, so a misspelled name does nothing. An unknown collector in
    `GPU_COLLECTOR` is logged as `Ignoring unknown GPU collector`; with no valid one left the agent
    reports no GPU.

## Example

`group_vars/all/vars.yaml`, with the values from the vault:

```yaml
beszel_key: "{{ vault_beszel_key }}"
beszel_token: "{{ vault_beszel_universal_token }}"
beszel_hub_url: "https://beszel.{{ domain_name }}"
```

`configure_server` includes the role along with the rest of a host's baseline:

```yaml
- name: Run roles
  ansible.builtin.include_role:
    name: "{{ role_item }}"
  loop:
    - geerlingguy.security
    - fish_install
    - configure_dotfiles
    - beszel_agent
    - topgrade
```

A VM with an NVIDIA card and an Intel Xe card, monitoring only the NVIDIA one, sets in its `host_vars`
(each line is explained in Traps, "A `SENSORS` blacklist still reads the sensors it hides"):

```yaml
beszel_agent_extra_env:
  GPU_COLLECTOR: nvidia-smi
  SENSORS: ""
  FAN_SENSORS: "-xe_*"
```

## What it does

1. Installs or updates the binary from `henrygd/beszel`'s latest release (`github_release_install`).
   It picks the asset by architecture: x86_64, aarch64 or armv7l. A new binary restarts the agent.
2. Installs smartmontools, for the agent's S.M.A.R.T. data.
3. Creates the agent's system user.
4. Writes:
   - the root-only env file (`KEY`, `TOKEN`);
   - the unit (`LISTEN`, `HUB_URL`, `EnvironmentFile`, `EXTRA_FILESYSTEMS` when set, one line per
     `beszel_agent_extra_env` entry, and the group and capabilities smartctl needs);
   - a daily `beszel-agent update` timer.
5. Enables and starts the agent and the timer. A changed env file or unit restarts the agent, as a new
   binary does (step 1).

## Traps

- **Moving a host from SSH to WebSocket can leave a second system in the hub.**
  - With the universal token, the hub looks for the agent's fingerprint only among systems registered
    under that token (hub 0.21.1: `internal/hub/agent_connect.go`). A system added for SSH has its own
    token, so the agent gets a new system.
  - Once connected, the agent stops its SSH server, so the old entry goes down.
  - To keep the entry, set `beszel_token` in `host_vars` to that system's own token (hub
    `/settings/tokens`). If its fingerprint is empty, the hub sets it on first connect and keeps the
    system and its history. A different fingerprint there fails with `fingerprint mismatch`.
  - That still works after the agent has registered a second system. A fingerprint may sit on two
    systems; the only unique index on `fingerprints` is on `system` (hub 0.21.2:
    `internal/migrations/0_collections_snapshot_0_20_0.go:470-471`). So the old entry takes the agent
    back, and the second one can then be deleted.
  - Delete a stale entry in the hub; its history goes with it.
  - Here each system's own token is a field of the 1Password item `Home Lab / Beszel - Tokens`,
    section `hosts`, named as the host is in the inventory. The host's `vault.yaml.tpl` reads it into
    `vault_beszel_token` (`op://Home Lab/Beszel - Tokens/hosts/<host>`), and its `vars.yaml` sets
    `beszel_token` from that.
- **The hub still falls back to SSH.** "By default, the hub tries to reach an agent over SSH whenever
  that agent has no active WebSocket connection" (beszel.dev, hub `DISABLE_SSH`). So a host whose
  WebSocket fails still reports if the hub can reach its port.
- **Two hosts with one machine-id are one system to the hub.**
  - The agent's fingerprint comes from `/etc/machine-id` and is kept in
    `/var/lib/beszel-agent/fingerprint` (agent 0.21.1: `agent/fingerprint.go`). With the universal
    token the hub tells systems apart by fingerprint alone, and a new connection evicts the old one.
  - The agents then evict each other about every 5 seconds, with `Connection closed … code=1000,
    reason=` in the journal: one host's sessions last 5 seconds, the other's under one. One of them
    can drop to SSH and go quiet until that SSH connection dies, so it looks like a host that won't
    use WebSocket.
  - Compare `sha256sum /etc/machine-id` across the hosts. After changing the ID, delete the
    fingerprint file too, or the agent keeps the old one.
- **`KEY` and `TOKEN` are not in the unit.** The unit is world-readable, and `systemctl show` prints
  its `Environment=` lines to any user. They are in the env file instead, which systemd reads as root
  before starting the agent as its user. The task that writes it has `diff: false`, so `--diff`
  doesn't print them.
- **`ProtectClock=yes` denies every device below systemd 252, so the unit doesn't set it.**
  - It implies `DeviceAllow=char-rtc r`, and under `DevicePolicy=auto` any `DeviceAllow=` blocks every
    device not listed, apart from the standard pseudo devices. systemd 252 adds it only when a device
    policy is already set (commit `63857bf4f7`). Ubuntu 22.04 has systemd 249.
  - It looks like two unrelated faults:
    - `zpool` fails with `Failed to initialize the libzfs library`, which the agent logs only at
      Debug, so ZFS pools vanish while btrfs pools, read from sysfs, stay;
    - smartctl fails on every disk, whatever groups the agent has.
  - `systemctl show beszel-agent -p DeviceAllow` prints `char-rtc r` on an affected unit.
  - Beszel's own unit still sets it (`supplemental/scripts/install-agent.sh`), and its guide suggests
    `DeviceAllow=/dev/zfs rw` (beszel.dev/guide/storage-pools). Here that line would leave the disks
    blocked, and on systemd 252 or later it would turn the allow-list on where there is none.
- **Without `PrivateTmp=yes`, every stop ends with exit code 1.** The agent deletes its health file from
  `/dev/shm` and `/tmp` when it stops (agent 0.21.2: `agent/health/health.go`), and
  `ProtectSystem=strict` makes the host's `/tmp` read-only. The journal then says `Failed to start:
  remove /tmp/beszel_health: read-only file system`. Beszel's own unit has `PrivateTmp=yes` too.
- **A root on ZFS needs `FILESYSTEM`.**
  - The agent finds root's disk by its device name, and a ZFS dataset has none. It then takes the disk that is busiest when it
    starts, and logs `Using most active device for root I/O; set FILESYSTEM to override`. The usage is right, but the disk I/O
    is that other disk's.
  - Set it to the pool's name in the host's `host_vars`:

    ```yaml
    beszel_agent_extra_env:
      FILESYSTEM: rpool
    ```

    The agent compares the value with the disks' filesystem labels too, and on a pool's disks that is the pool's name (agent
    0.21.2: `agent/disk.go:472-483`). It logs the disk it found: `Detected disk name=nvme0n1p3 device=rpool … root=true`.
  - On a mirror it follows one of the disks: every write, but only that disk's share of the reads.
  - Other values don't hold. A name like `nvme0n1` can belong to another drive after a boot, `/` gives the usage and no I/O, and
    the agent doesn't resolve links such as those in `/dev/disk/by-id`.
  - With another disk in `beszel_agent_extra_filesystems`, the agent reports no I/O for a root on ZFS
    (`agent/disk.go:604-613,690`).
- **S.M.A.R.T. needs more than smartctl.**
  - The agent runs as its own user, and smartctl inherits its permissions. The unit adds:
    - the `disk` group, which opens the block devices (`/dev/sdX`, `/dev/nvmeXnY`);
    - `CAP_SYS_RAWIO`, which SATA needs for ATA passthrough;
    - `CAP_SYS_ADMIN`, which NVMe needs for admin commands (beszel.dev/guide/smart-data).
  - Without them, smartctl can't open the disks, and the agent logs `smartctl failed` for each one.
  - A VM's virtual disks have no S.M.A.R.T. data, so they log `smartctl failed … no serial number
    (exit status 2)` on every collection whatever the agent can open.
  - The cost: CAP_SYS_ADMIN is close to root, and `disk` can read every disk raw.
  - `NoNewPrivileges=yes` doesn't block the capabilities. It stops privileges being gained from
    setuid or file-capability binaries, and neither the agent nor smartctl is one.
  - NVMe controllers (`/dev/nvme0`) are often `root root 0600`, so `disk` can't open them. The agent
    then reads the namespace (`/dev/nvme0n1`) instead and tries that first from then on (agent
    0.21.1, `agent/smart.go`, `attemptsFor`).
  - eMMC is different: the agent reads its health from sysfs, with no smartctl and no privileges.
    So a host's eMMC root disk can show S.M.A.R.T. data while its NVMe or SATA disks show none.
- **On Debian and Ubuntu, smartmontools also starts smartd.** The package enables and starts
  `smartmontools.service` on a fresh install. Its `ConditionVirtualization=no` skips it in a VM, so it
  runs only on bare metal. It sends no mail without `/usr/bin/mail`: its mail hook
  (`/etc/smartmontools/run.d/10mail`) says so and exits 1.
- **PiKVM's root is read-only.** With `pikvm_os` true, the update service remounts it read-write
  around the update and read-only after.
- **A `SENSORS` blacklist still reads the sensors it hides.**
  - gopsutil reads every `temp*_input` before the agent filters them (agent 0.21.2:
    `agent/sensors.go:96-97`). On an Intel Xe card each read resumes the card (Linux v7.0
    `drivers/gpu/drm/xe/xe_hwmon.c:1376`), so a hidden sensor still keeps an idle card awake.
  - `SKIP_GPU=true` reads no GPU chip at all, but it also stops every GPU collector
    (`agent/gpu.go:855-857`).
  - To leave one card alone and keep the other, as in the Example:
    - `GPU_COLLECTOR` lists only the kept card's collector. Unset, the agent also starts `intel_sysfs`,
      which reads an Intel card's hwmon every 3 s (`agent/gpu_intel_sysfs_linux.go:51`).
    - `SENSORS=""` turns off temperatures, all of them. nvidia-smi still reports the NVIDIA card's
      temperature with its GPU data.
    - `FAN_SENSORS=-<chip>_*` drops that chip's fans before they are read (`agent/fans.go:74-77`).
  - The agent still reads the Intel card's `energy1_input` once at each start, while it looks for
    collectors (`agent/gpu.go:860`, `agent/gpu_intel_sysfs_linux.go:119`).
