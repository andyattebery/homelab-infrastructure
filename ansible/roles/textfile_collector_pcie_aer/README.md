# textfile_collector_pcie_aer

Exports a host's PCIe AER error counts to node_exporter's textfile collector. That covers every
device the kernel counts errors for, plus the mask state and the masked errors on chosen root
ports, so an error source shows in Prometheus by device and type.

## Status: Production

## Metrics

| metric | meaning |
| --- | --- |
| `pcie_aer_correctable_errors_total{device,error}` | The kernel's per-device count of each correctable type (`RxErr`, `BadTLP`, `BadDLLP`, `Rollover`, `Timeout`, `NonFatalErr`, `CorrIntErr`, `HeaderOF`) since boot, from `aer_dev_correctable`. One series per type for every device that has the file. On a firmware-first platform these are the same events the BIOS writes to the SEL. |
| `pcie_aer_uncorrectable_errors_total{device,severity}` | `TOTAL_ERR_NONFATAL` and `TOTAL_ERR_FATAL` from `aer_dev_nonfatal` / `aer_dev_fatal`. |
| `pcie_aer_cor_mask{device}` | For devices behind a masked root port: the AER Correctable Error Mask register (`ECAP_AER+0x14`) as a number. 0 means nothing masked. |
| `pcie_aer_masked_errors_latched{device,error}` | One series per set mask bit: 1 when that bit was latched in the Correctable Error Status register (`ECAP_AER+0x10`) since the previous run. |

Reading the kernel counters touches no hardware: they are kernel memory. Only devices behind a
masked port get config-space reads.

## The one write

A masked error never reaches the firmware or the kernel counters. Its status bit is sticky and stays
set until written. To turn that bit into a per-interval signal, each run clears exactly the latched
masked bits with a plain write of those bits, because the register is write-1-to-clear. That is the
only thing this collector changes.

A read-modify-write would write back every set bit, which would also clear unmasked errors the
firmware has not handled yet.

Two limits on what the masked metric means:
- **It counts error-minutes, not errors.** At the default 60 s, a burst inside one interval reads
  as one. `sum_over_time(...[1d])` is the number of minutes in the day with a masked error.
- **A masked error still sets its status bit.** On the node this was written for, a masked RxErr
  latched about 50 minutes after the mask was set. At the same time:
  - the kernel logged no GHES record and its `RxErr` counter stayed flat;
  - the BMC's event log got no entry.

  So masking hides the error from the firmware but not from this metric. If
  `pcie_aer_masked_errors_latched` never reads 1 on a link known to be noisy, that device does not
  latch masked bits, and the metric tells you nothing there.

## Inputs

| variable | default | notes |
| --- | --- | --- |
| `textfile_collector_pcie_aer_masked_ports` | `[]` | Root ports (`0000:c0:03.4`) whose devices have masked bits. Empty exports the kernel counters only. A port that does not exist makes every run fail. The wrapper then writes an empty file, so all of this collector's series go absent, and `pcie-aer-collector-stale` fires. |
| `textfile_collector_pcie_aer_interval_seconds` | `60` | Timer interval, and so the resolution of the masked metric. |
| `textfile_collector_pcie_aer_script_path` | `/usr/local/sbin/pcie-aer-metrics` | Where `files/pcie_aer_metrics.py` is deployed. |

This role wraps `textfile_collector` (`textfile_collector_name: pcie-aer`, output
`/var/lib/node_exporter/pcie-aer.prom`). That role owns the wrapper script, service, timer and
output directory. The wrap is a static `import_role`, so a playbook's `--tags` reaches those tasks,
which a dynamic `include_role` would not do.

## Example

From `playbook-prod-proxmox-cluster.yaml`:

```yaml
- name: Export PCIe AER error counters
  when: install_textfile_collector_pcie_aer | default(false)
  tags: pcie_aer_metrics
  ansible.builtin.import_role:
    name: textfile_collector_pcie_aer
```

The gate is a host var that is in no role's defaults. An imported role's defaults are visible to a
task-level `when`, so gating on this role's own list would never skip.

## Alerts

`rules-pcie-aer.yaml` in the monitoring host's Grafana provisioning directory, under `ansible/files/`:
- **`pcie-aer-correctable-rate-elevated`:** a device's correctable errors rose by more than 20 in
  24 h. Gated to a day after boot, because a masked link still bursts at every boot.
- **`pcie-aer-uncorrectable-error`:** any uncorrectable error.
- **`pcie-aer-collector-stale`:** this collector's file is stale, or holds no series, while the
  host is up and scraped.

All three set `noDataState: OK` and `execErrState: KeepLast`, so a host or Prometheus outage
neither fires nor clears them.

## Tests

```sh
cd ansible
.venv/bin/pytest roles/textfile_collector_pcie_aer/tests/ -q
```

The script takes its sysfs root and its `setpci` as arguments. The fake sysfs tree copies the
formats of a Proxmox node's counter files: 8 correctable types and 23 non-fatal/fatal types, then
the `TOTAL_*` lines. It holds a Samsung endpoint, the root port above it with two service children,
and a host bridge with no AER files. The stub `setpci` models the registers, with RW1C on the status
register.

The cases:
- the counters per type and the severity totals;
- the bridge skipped;
- no setpci calls without ports;
- a latched masked bit reported and cleared with a plain write, while an unmasked latched bit is
  left set;
- 0 and no write when nothing latched;
- an unmasked device reported as mask 0, with no latched series;
- only the endpoint behind the port read;
- an `ffffffff` device left out;
- a missing port and a failing `setpci` each exiting 1 with empty output;
- HELP/TYPE once each.

Shown failing before it was trusted: with the clear as a read-modify-write, the latched case goes
red.

The `textfile_collector` wiring is verified on the host.
