#!/usr/bin/env python3
"""Export a Rockchip RK3588's NPU, DDR-clock and dma-buf metrics for node_exporter.

For node_exporter's textfile collector, on Rockchip's vendor kernel. Read once a second, --reads
times, and averaged:

  <npu-debugfs>/load      "NPU load:  Core0:  0%, Core1: 28%, Core2:  0%,": each core's busy
                          share of the driver's last one-second window
  <npu-debugfs>/power     "on" or "off"
  <npu-devfreq>/cur_freq  the NPU clock the driver last set, in Hz
  <dmc-devfreq>/cur_freq  the DDR clock the DMC driver last set, in Hz

Read once, at the end of a run:

  <npu-debugfs>/volt      the NPU regulator's voltage, in microvolts
  <dmabuf>/size, peak     "Total: N KiB" and "Peak: N MiB": Rockchip's dma-buf accounting
  <dmabuf>/dev            one row per dma-buf: pointer, name, exporter, "N KiB", devices

Every read is passive. Three files that look equivalent are not, and are never read:

  <npu-debugfs>/freq      powers the NPU on to read its clock; read once a second, the NPU would
                          never power off (its power-off delay is 3 s)
  devfreq load            the NPU's is a placeholder (always 100); the DDR controller's runs the
                          DMC driver's DFI counter read, which its governor polls every 50 ms
  <dmabuf>/sgt            maps and unmaps buffers when RK_DMABUF_DEBUG_ADVANCED is set

It always exits 0 and prints rockchip_metrics_read_success for every source. The
textfile_collector wrapper replaces the .prom file with whatever this prints, so a failed source
shows as 0 instead of as a missing series.
"""
import argparse
import os
import re
import sys
import time

NPU_CORE = re.compile(r"Core(\d+):\s*(\d+)%")
DMABUF_TOTAL = re.compile(r"^Total:\s*(\d+) KiB$")
DMABUF_PEAK = re.compile(r"^Peak:\s*(\d+) MiB$")
# rk_dmabuf_procfs.c prints "%px %-16.16s %-16.16s %10lu KiB", then " <device>" per attachment.
DMABUF_ROW = re.compile(r"^\S+ (.{16}) (.{16}) +(\d+) KiB")
# A negative errno printed through %lu is far above any regulator voltage.
MAX_MICROVOLTS = 2_000_000

SOURCES = ("npu_load", "npu_power", "npu_frequency", "npu_voltage", "dmc_frequency", "dmabuf")


class ParseError(ValueError):
    """A source file whose text isn't in the expected format."""


def parse_npu_load(text):
    """Map core number to percent from the rknpu load file."""
    loads = {int(core): int(percent) for core, percent in NPU_CORE.findall(text)}
    if not loads:
        raise ParseError("no 'CoreN: X%' fields")
    return loads


def parse_power(text):
    """True for "on", False for "off"."""
    state = text.strip()
    if state not in ("on", "off"):
        raise ParseError(f"power is {state!r}, not on or off")
    return state == "on"


def parse_int(text):
    """One decimal integer, as devfreq cur_freq prints it."""
    try:
        return int(text.strip())
    except ValueError:
        raise ParseError(f"{text.strip()!r} is not an integer") from None


def parse_microvolts(text):
    """The rknpu volt file. Out of range means regulator_get_voltage returned an error."""
    value = parse_int(text)
    if not 0 < value <= MAX_MICROVOLTS:
        raise ParseError(f"voltage {value} uV is out of range")
    return value


def parse_dmabuf_total(text):
    """Bytes from "Total: N KiB"."""
    match = DMABUF_TOTAL.match(text.strip())
    if not match:
        raise ParseError(f"size is {text.strip()!r}")
    return int(match.group(1)) * 1024


def parse_dmabuf_peak(text):
    """Bytes from "Peak: N MiB"."""
    match = DMABUF_PEAK.match(text.strip())
    if not match:
        raise ParseError(f"peak is {text.strip()!r}")
    return int(match.group(1)) * 1024 * 1024


def parse_dmabuf_dev(text):
    """Sum dma-buf bytes by exporter. The header and the blank line after it match no row."""
    by_exporter = {}
    for line in text.splitlines():
        match = DMABUF_ROW.match(line)
        if match:
            exporter = match.group(2).strip() or "(none)"
            by_exporter[exporter] = by_exporter.get(exporter, 0) + int(match.group(3)) * 1024
    return by_exporter


def source_paths(npu_debugfs, npu_devfreq, dmc_devfreq, dmabuf):
    """Every file the collector reads, and nothing else."""
    return {
        "npu_load": os.path.join(npu_debugfs, "load"),
        "npu_power": os.path.join(npu_debugfs, "power"),
        "npu_volt": os.path.join(npu_debugfs, "volt"),
        "npu_cur_freq": os.path.join(npu_devfreq, "cur_freq"),
        "dmc_cur_freq": os.path.join(dmc_devfreq, "cur_freq"),
        "dmabuf_size": os.path.join(dmabuf, "size"),
        "dmabuf_peak": os.path.join(dmabuf, "peak"),
        "dmabuf_dev": os.path.join(dmabuf, "dev"),
    }


def mean(values):
    return sum(values) / len(values) if values else None


def collect(read, paths, reads, period, sleep=time.sleep):
    """Read the per-second sources `reads` times, `period` apart, then the once-a-run sources.

    read(path) returns a file's text or raises OSError. Returns (values, ok), where ok maps every
    name in SOURCES to whether each of its reads parsed.
    """
    ok = dict.fromkeys(SOURCES, reads > 0)

    def attempt(source, path, parse):
        try:
            return parse(read(path))
        except (OSError, ParseError) as exc:
            print(f"rockchip-metrics: {source}: {path}: {exc}", file=sys.stderr)
            ok[source] = False
            return None

    npu_sums, npu_counts, powered, npu_freqs, dmc_freqs = {}, {}, [], [], []
    for i in range(reads):
        if i:
            sleep(period)
        loads = attempt("npu_load", paths["npu_load"], parse_npu_load)
        for core, percent in (loads or {}).items():
            npu_sums[core] = npu_sums.get(core, 0) + percent
            npu_counts[core] = npu_counts.get(core, 0) + 1
        state = attempt("npu_power", paths["npu_power"], parse_power)
        if state is not None:
            powered.append(1 if state else 0)
        freq = attempt("npu_frequency", paths["npu_cur_freq"], parse_int)
        if freq is not None:
            npu_freqs.append(freq)
        freq = attempt("dmc_frequency", paths["dmc_cur_freq"], parse_int)
        if freq is not None:
            dmc_freqs.append(freq)

    ok["npu_voltage"] = ok["dmabuf"] = True
    microvolts = attempt("npu_voltage", paths["npu_volt"], parse_microvolts)
    values = {
        "npu_load": {core: npu_sums[core] / npu_counts[core] / 100 for core in npu_sums},
        "npu_powered": mean(powered),
        "npu_frequency": mean(npu_freqs),
        "dmc_frequency": mean(dmc_freqs),
        "npu_voltage": None if microvolts is None else microvolts / 1e6,
        "dmabuf_total": attempt("dmabuf", paths["dmabuf_size"], parse_dmabuf_total),
        "dmabuf_peak": attempt("dmabuf", paths["dmabuf_peak"], parse_dmabuf_peak),
        "dmabuf_by_exporter": attempt("dmabuf", paths["dmabuf_dev"], parse_dmabuf_dev),
    }
    return values, ok


def escape(value):
    """A label value in Prometheus text format."""
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def number(value):
    """Integers as integers; other floats to six decimals, trailing zeros dropped."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        return f"{value:.6f}".rstrip("0").rstrip(".")
    return str(value)


def gauge(lines, name, help_text, samples):
    """Append HELP, TYPE and each (labels, value) sample; a None value adds no sample."""
    lines += [f"# HELP {name} {help_text}", f"# TYPE {name} gauge"]
    for labels, value in samples:
        if value is None:
            continue
        if labels:
            label_text = ",".join(f'{key}="{escape(val)}"' for key, val in labels)
            lines.append(f"{name}{{{label_text}}} {number(value)}")
        else:
            lines.append(f"{name} {number(value)}")


def render(values, ok):
    """Prometheus text format for every metric, then a success flag per source."""
    lines = []
    npu = values["npu_load"]
    gauge(lines, "rockchip_npu_load_ratio",
          "Mean busy share of each NPU core over the collector's interval.",
          [((("core", str(core)),), npu[core]) for core in sorted(npu)])
    gauge(lines, "rockchip_npu_powered_ratio",
          "Share of the interval's reads that found the NPU powered on.",
          [((), values["npu_powered"])])
    gauge(lines, "rockchip_npu_frequency_hertz",
          "Mean NPU clock over the collector's interval, as devfreq last set it.",
          [((), values["npu_frequency"])])
    gauge(lines, "rockchip_npu_voltage_volts",
          "NPU regulator voltage at the end of the collector's run.",
          [((), values["npu_voltage"])])
    gauge(lines, "rockchip_dmc_frequency_hertz",
          "Mean DDR clock over the collector's interval, as devfreq last set it.",
          [((), values["dmc_frequency"])])
    gauge(lines, "rockchip_dmabuf_bytes",
          "Bytes in all dma-bufs (/proc/rk_dmabuf/size).",
          [((), values["dmabuf_total"])])
    gauge(lines, "rockchip_dmabuf_peak_bytes",
          "Peak of rockchip_dmabuf_bytes since boot or the last reset, to the MiB.",
          [((), values["dmabuf_peak"])])
    exporters = values["dmabuf_by_exporter"] or {}
    gauge(lines, "rockchip_dmabuf_exporter_bytes",
          "Bytes in dma-bufs by exporter (/proc/rk_dmabuf/dev).",
          [((("exporter", name),), exporters[name]) for name in sorted(exporters)])
    gauge(lines, "rockchip_metrics_read_success",
          "1 if every read of the source parsed, else 0.",
          [((("source", source),), 1 if ok[source] else 0) for source in SOURCES])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--npu-debugfs", required=True, help="the rknpu debugfs directory")
    parser.add_argument("--npu-devfreq", required=True, help="the NPU's devfreq directory")
    parser.add_argument("--dmc-devfreq", required=True, help="the DDR controller's devfreq directory")
    parser.add_argument("--dmabuf", required=True, help="Rockchip's dma-buf procfs directory")
    parser.add_argument("--reads", type=int, required=True, help="per-second reads per run")
    parser.add_argument("--period", type=float, default=1.0, help="seconds between reads")
    args = parser.parse_args(argv)
    paths = source_paths(args.npu_debugfs, args.npu_devfreq, args.dmc_devfreq, args.dmabuf)

    def read(path):
        with open(path, encoding="ascii", errors="replace") as handle:
            return handle.read()

    values, ok = collect(read, paths, args.reads, args.period)
    sys.stdout.write(render(values, ok))
    return 0


if __name__ == "__main__":
    sys.exit(main())
