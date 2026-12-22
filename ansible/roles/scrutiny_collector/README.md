# scrutiny_collector

Reports a host's disks to a [Scrutiny](https://github.com/AnalogJ/scrutiny) server. Installs Scrutiny's metrics collector from its
GitHub releases, and a systemd service that runs it after every boot and once a day.

## Status: Production

## Inputs

### Required

- **`scrutiny_api_url`**: the server's address, with its scheme and without a slash at the end. In this repo it comes from
  `group_vars/all`. With a wrong one, every run waits about an hour and then fails (see "It waits for its server").

### Optional

- **`scrutiny_ignored_devices`** (default `[]`): disks to leave out, as `smartctl --scan` names them (`/dev/sda`, `/dev/nvme0`). The
  collector doesn't recognize any other name for a disk, such as one in `/dev/disk/by-id`, and still reports that disk.
- **`scrutiny_collector_name`** (default the hostname): the host that Scrutiny shows the disks under.
- **`scrutiny_collector_timer_on_calendar`** (default `*-*-* 0:00:00`): when the daily run starts, as a systemd calendar expression.
  With one that systemd can't read, the role fails when it starts the timer.
- **`scrutiny_collector_systemd_after`**, **`scrutiny_collector_systemd_requires`** (default `network-online.target`): the units that
  must be up first. A host that reaches the server over a VPN names the VPN's. With a unit that doesn't exist, the role fails when it
  starts the timer.
- **`scrutiny_dir`** (default `/opt/scrutiny`): where the program and its config go. A new value leaves the old folder behind.

## Examples

From `playbook-prod-proxmox-cluster.yaml`:

```yaml
    - name: Configure Scrutiny collector
      ansible.builtin.import_role:
        name: scrutiny_collector
```

A VM leaves out its virtual disks:

```yaml
    - role: scrutiny_collector
      vars:
        scrutiny_ignored_devices:
          - /dev/sda
          - /dev/sdb
          - /dev/sdc
```

From `playbook-offsite-nas.yaml`, for a host that reaches the server over Tailscale:

```yaml
        scrutiny_collector_systemd_requires: tailscaled.service sys-subsystem-net-devices-tailscale0.device
        scrutiny_collector_systemd_after: tailscaled.service sys-subsystem-net-devices-tailscale0.device
```

## It waits for its server

The collector asks its server once, and exits 1 when nothing answers or something else does. After a boot that is likely. The server
can be a VM on the host that has just booted, and Traefik answers `404 page not found` until Scrutiny's container is up. The
collector then logs `json: cannot unmarshal number into Go value of type models.DeviceWrapper`, because it reads any answer as JSON
(0.11.0: `collector/pkg/collector/base.go:31`).

So after its first minute, the unit asks Scrutiny's own health check (`/api/health`) every 30 seconds, for about an hour, and starts
the collector once it answers. That covers a server that isn't up, a name that doesn't resolve yet and a proxy with nothing behind it.

- **The journal has a line for every try.** `journalctl -u scrutiny-collector` shows what answered.
- **After that hour it gives up.** The unit is then in `systemctl --failed` until the next daily run.
- **A collector that fails for another reason fails at once.** `Restart=on-failure` would try that again too, and run `smartctl` on
  every disk each time.
- **A boot isn't finished until the unit is.** `multi-user.target` waits for it, and `systemctl is-system-running` says `starting`.
  `systemctl show multi-user.target -p Before` lists what starts only after that target.

## Tests

`tests/service-roles/` runs the collector in a container while a stand-in for its server answers 404, then lets the server come up.
