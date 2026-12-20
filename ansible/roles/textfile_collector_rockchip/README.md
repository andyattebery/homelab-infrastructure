# textfile_collector_rockchip

Exports a Rockchip RK3588's NPU, DDR-clock and dma-buf figures, on Rockchip's vendor kernel, to
node_exporter's textfile collector. Prometheus gets them through the node scrape it already makes,
with no exporter of its own.

## Status: Production

## Metrics

| metric | meaning |
| --- | --- |
| `rockchip_npu_load_ratio{core="<n>"}` | each NPU core's mean busy share, 0 to 1: one read per second of the driver's one-second window, `interval - 1` reads |
| `rockchip_npu_powered_ratio` | the share of those reads that found the NPU powered on. It powers on for a job and off 3 s after the last one |
| `rockchip_npu_frequency_hertz` | the mean NPU clock over the same reads, from devfreq `cur_freq` |
| `rockchip_npu_voltage_volts` | the NPU regulator's voltage at the end of the run |
| `rockchip_dmc_frequency_hertz` | the mean DDR clock over the same reads, from devfreq `cur_freq` |
| `rockchip_dmabuf_bytes` | the bytes in all dma-bufs, from `/proc/rk_dmabuf/size` |
| `rockchip_dmabuf_peak_bytes` | the peak of that since boot or since the last reset, to the MiB |
| `rockchip_dmabuf_exporter_bytes{exporter="<name>"}` | dma-buf bytes by exporter, from `/proc/rk_dmabuf/dev`. An exporter with no buffers has no series |
| `rockchip_metrics_read_success{source="<s>"}` | `1` when every read of the source parsed; `0` otherwise, with the error in the journal of `textfile_collector_rockchip.service`. The sources are `npu_load`, `npu_power`, `npu_frequency`, `npu_voltage`, `dmc_frequency` and `dmabuf` |

A failed source still writes the file. The `textfile_collector` wrapper replaces the `.prom` file with
whatever the command printed, whatever its exit status (it has `set -u` and no `set -e`). So the
script always exits 0 and reports each source's success. node_exporter's
`node_textfile_mtime_seconds` for `rockchip.prom` shows when it last ran.

## Inputs

| variable | default | notes |
| --- | --- | --- |
| `textfile_collector_rockchip_interval_seconds` | `15` | The timer interval, and the averaging window less one second. At least 2 (asserted). Much longer than the scrape interval, and samples are stale between runs. |
| `textfile_collector_rockchip_npu_debugfs_dir` | `/sys/kernel/debug/rknpu` | `load`, `power` and `volt`. Wrong, and those three sources report 0. |
| `textfile_collector_rockchip_npu_devfreq_dir` | `/sys/class/devfreq/fdab0000.npu` | the NPU's `cur_freq`. Wrong, and `npu_frequency` reports 0. |
| `textfile_collector_rockchip_dmc_devfreq_dir` | `/sys/class/devfreq/dmc` | the DDR controller's `cur_freq`. Wrong, and `dmc_frequency` reports 0. |
| `textfile_collector_rockchip_dmabuf_dir` | `/proc/rk_dmabuf` | `size`, `peak` and `dev` (`CONFIG_RK_DMABUF_PROCFS`). Wrong, and `dmabuf` reports 0. |
| `textfile_collector_rockchip_script_path` | `/usr/local/sbin/rockchip-metrics` | Where `files/rockchip_metrics.py` is deployed, and where the timer runs it from. It must be a path root can write and execute. |

Wraps `textfile_collector` (`textfile_collector_name: rockchip`), which owns the wrapper script, the
root oneshot service and its timer, and the output directory. node_exporter with the textfile
directory is already on every host through `configure_server`.

## Playbook

```yaml
- name: Export Rockchip NPU, DDR-clock and dma-buf metrics for Prometheus
  tags: [rockchip_metrics]
  ansible.builtin.import_role:
    name: textfile_collector_rockchip
```

The Grafana dashboard with uid `turing-pi-rk1` charts every metric. No alert rule is provisioned.

## Why it averages

The NPU driver keeps each core's busy time over a one-second window (`RKNPU_LOAD_INTERVAL`, "sample
interval: 1000ms"). A timer that runs from probe refreshes it, and the driver exposes no running
counter, so one read is one second. An exporter that reads at scrape time sees one second in fifteen
at a 15 s scrape. Reading once a second and exporting the mean covers about fourteen of every fifteen,
so a short Smart Search shows as partial load instead of disappearing. The power state and the two
clocks are read on the same loop, so their means describe the same seconds.

## Files it never reads

Each of these looks like a passive read and isn't:

- **`rknpu/freq` in debugfs.** `rknpu_freq_show` calls `rknpu_power_get()` before it reads the clock.
  Read once a second, the NPU would never power off. devfreq `cur_freq` returns the same clock from
  the driver's `current_freq` without touching power.
- **devfreq `load`.** Reading it runs the driver's `get_dev_status`.
  - For the NPU that is a stub, so the value is a stale 100%.
  - For the DDR controller it reads the DFI counters that the DDR governor polls every 50 ms. The
    driver warns that "RK3588 platform may crash if the CPU and MCU access the DFI/DMC registers at
    same time". So DDR load isn't exported. The DDR clock, a stored value, is.
- **`/proc/rk_dmabuf/sgt`.** With `CONFIG_RK_DMABUF_DEBUG_ADVANCED`, reading it attaches and maps
  buffers. `dev` lists the same buffers without that.

`source_paths()` in the script names every file it reads, and a test checks that none of these is
among them.

## Traps

- **Vendor kernel only.** Mainline's `rocket` NPU driver has neither the debugfs files nor
  `/proc/rk_dmabuf`.
- **Root only for debugfs.** `/sys/kernel/debug` is mode 700. The oneshot runs as root, and
  node_exporter stays its own user.
- **It writes nothing.** In particular it never writes `rk_dmabuf/peak`, where a `0` resets the peak,
  or `/proc/mpp_service/load_interval`, which rkmon and rpardini's node_exporter collector set.

## Tests

```sh
cd ansible
.venv/bin/pytest roles/textfile_collector_rockchip/tests/ -q
```

The script takes its directories as arguments, and the tests inject the reads and the sleep. The
cases are:
- every file as read on an idle RK1;
- the NPU load file at 28, 100 and 5 percent;
- a dma-buf table with rows in the driver's format, including an unnamed buffer;
- a voltage that is an errno printed unsigned;
- a missing source, which fails alone;
- every source missing.

The `textfile_collector` wiring writes to `/usr/local/bin` and `/etc/systemd/system`, so it is
checked on the host, not in a fixture.
