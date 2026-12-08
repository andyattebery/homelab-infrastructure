# textfile_collector_bmc_chassis_status

Reads each BMC's chassis status out-of-band over IPMI every 30 s, and exports it to node_exporter's
textfile collector. Every change also goes to the journal. That covers power state, the fault flags
and the last power event, so the state a BMC latches when its host loses power is kept.

## Status: Production

## Why

When a host cuts its own power, the BMC holds the evidence of why in Get Chassis Status:
`Main Power Fault`, `Power Overload`, `Power Control Fault` and `Last Power Event`. They stay set
only until AC is removed, and removing AC is how a latched-off host is recovered.

The BMC web UI probably does not show them: the ASRock Rack BMC guide's Power Control page lists
power actions only. prometheus-community/ipmi_exporter's chassis collector keeps only the power,
drive and cooling bits.

So unless something reads them while the host is still off, the AC cycle erases them. Polling from
another machine reads them as long as the BMC stays up. On the board this was written for, it
stayed up through two of the three power-offs measured; in the third it hung for an hour.

## Inputs

### `textfile_collector_bmc_chassis_status_bmcs`

Default `[]`. A list of `{host, username, password}`.
- **Empty, or an entry missing a field:** the role fails its input check. The check prints the
  hosts only.
- **`host`:** write it exactly as ipmi_exporter's Prometheus target names the same BMC.
  `bmc-chassis-poller-failing` joins the two on it. A different spelling makes that join empty, so
  the rule can never fire.
- **Wrong credentials:** every poll fails, and `bmc_chassis_status_up` is 0.

The username and password are written to `<config_dir>/<host>.user` and `.pass`, 0600 root.

### `textfile_collector_bmc_chassis_status_interval_seconds`

Default `30`. A latched state lasts until AC is removed, typically hours, so 30 s is plenty. Each
poll is one IPMI request.

### `textfile_collector_bmc_chassis_status_cipher_suite`

Default `3`. This is FreeIPMI's default, and so what ipmi_exporter already uses against the same
BMC. ipmitool 1.8.19 defaults to 17. A suite the BMC refuses makes every poll fail.

### `textfile_collector_bmc_chassis_status_privilege`

Default `USER`. ipmi_exporter's chassis collector reads the same command at this level.

### Paths

These are the defaults:
- `textfile_collector_bmc_chassis_status_script_path`: `/usr/local/sbin/bmc-chassis-status`;
- `textfile_collector_bmc_chassis_status_config_dir`: `/etc/bmc-chassis-status`, 0700;
- `textfile_collector_bmc_chassis_status_state_dir`: `/var/lib/bmc-chassis-status`, one `<host>.json`
  per BMC.

## Example

From `playbook-docker-01.yaml`, with the host name replaced by `<host>`:

```yaml
- role: textfile_collector_bmc_chassis_status
  vars:
    textfile_collector_bmc_chassis_status_bmcs:
      - host: "ipmi.<host>.{{ domain_name }}"
        username: "{{ <host>_ipmi_username }}"
        password: "{{ <host>_ipmi_password }}"
  tags: bmc_chassis_status
```

## Metrics

| metric | meaning |
| --- | --- |
| `bmc_chassis_status_up{bmc}` | 1 when this poll's Get Chassis Status succeeded. Always present |
| `bmc_chassis_status{bmc,flag}` | 0/1, when up. Byte 0: `power_on`, `power_overload`, `power_interlock`, `main_power_fault`, `power_control_fault`. Byte 2: `chassis_intrusion`, `front_panel_lockout`, `drive_fault`, `cooling_fault` |
| `bmc_chassis_last_power_event{bmc,cause}` | 0/1, when up. Byte 1: `ac_failed`, `power_overload`, `power_interlock`, `power_fault`, `ipmi_command` |
| `bmc_chassis_power_restore_policy{bmc}` | When up: 0 always-off, 1 previous, 2 always-on, 3 unknown |

The `bmc_chassis_` prefix keeps these apart from ipmi_exporter's `ipmi_chassis_*`.

The journal gets one line per change of a BMC's raw bytes or reachability, for example
`…: chassis status 41 01 00 -> 48 08 00: power off; main_power_fault; last power event: power_fault; restore policy always-on`.
That outlives Prometheus's retention:

    journalctl -u textfile_collector_bmc-chassis-status.service

The alerts are in `rules-bmc-chassis.yaml`, in the monitoring host's Grafana provisioning directory
under `ansible/files/`.

## How it reads the BMC

`ipmitool -I lanplus -H <host> -U <user> -f <host>.pass -L USER -C 3 raw 0x00 0x01`:
- **Raw bytes, not `chassis status` text.** They are decoded with the masks of ipmitool 1.8.19's own
  decoder (`lib/ipmi_chassis.c`), and logged verbatim, so a reading stays checkable later.
- **The password goes in a file** (`-f`), never on a command line. ipmitool reads at most 20 bytes
  of it, up to the first newline.
- **`raw` has a fixed 15 s timeout and no retries.** One lost packet is one failed poll; the next
  is 30 s later.

**A failed poll is data, not an error.** `up` reads 0 and the script exits 0. The failure is
journalled once, on the transition, not every 30 s. The unit fails only when the script cannot run:
a missing credentials file or an unwritable state directory. Then the wrapper writes an empty file,
and `bmc-chassis-poller-failing` catches the missing series.

## What it cannot tell you

Whether a given BMC sets these bits for the failure you care about is known only once it happens.
A latched-off host with every fault flag at 0 and `Last Power Event` saying neither `power_fault`
nor `power_overload` means those bits carry nothing for that failure on that board. If the BMC
itself hangs, nothing is read at all.

## Checking a host

```sh
systemctl status textfile_collector_bmc-chassis-status.timer
cat /var/lib/node_exporter/bmc-chassis-status.prom
journalctl -u textfile_collector_bmc-chassis-status.service -n 5
sudo stat -c '%a %U %n' /etc/bmc-chassis-status/*   # 600 root; never print the files
```

## Tests

```sh
cd ansible
.venv/bin/pytest roles/textfile_collector_bmc_chassis_status/tests/ -q
```

The script takes `ipmitool`, its credentials directory and its state directory as arguments, and
the test injects a stub `ipmitool`. Cases, with bytes from real readings:
- a host on after an AC cycle (`41 01 00 70`);
- off with a main power fault (`48 08 00`);
- overload in both bytes;
- 3-byte and 4-byte responses;
- a failed poll, a hang and a garbage response, each giving up 0 and exit 0, logged once;
- recovery logged;
- an unchanged state not logged;
- argv carrying the session settings and never the password;
- two BMCs independent;
- missing credentials exiting 1 with empty output;
- HELP/TYPE once each.

Shown failing before it was trusted: with main power fault's mask at `0x10`, the off-with-fault case
goes red.
