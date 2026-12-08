#!/usr/bin/env python3
"""Prometheus textfile metrics for PCIe AER errors.

    pcie_aer_metrics.py [--port <root port> ...] [--sysfs /sys/bus/pci/devices]
                        [--setpci /usr/bin/setpci]

Prints, in node_exporter textfile format:

    pcie_aer_correctable_errors_total{device, error}
        The kernel's per-device count of each correctable error type since boot, from
        `aer_dev_correctable`, for every device that has the file. Reading it touches no
        hardware. Errors the firmware reports (firmware-first) are counted here too, so this is
        what the BMC's SEL is filled from, by device.
    pcie_aer_uncorrectable_errors_total{device, severity="nonfatal"|"fatal"}
        TOTAL_ERR_NONFATAL and TOTAL_ERR_FATAL from `aer_dev_nonfatal` / `aer_dev_fatal`.

For the devices directly behind each --port (port-service children like `:pcie001` skipped):

    pcie_aer_cor_mask{device}
        The device's AER Correctable Error Mask register (ECAP_AER+0x14), as a number.
    pcie_aer_masked_errors_latched{device, error}
        One series per set mask bit: 1 when that bit was latched in the Correctable Error Status
        register (ECAP_AER+0x10) since the previous run, else 0. A masked error never reaches
        the firmware or the kernel counters above, and the status bit stays set until cleared.
        So after reading, this run clears exactly the latched masked bits, with a plain write of
        those bits (the register is write-1-to-clear). That write is this script's only change
        to anything. A read-modify-write would also clear unmasked bits the firmware has not
        handled yet.

A masked device whose config space reads ffffffff is reported on stderr and left out.
Exits 1 (printing nothing) when a port is missing or setpci fails. Stdlib only.
"""

import argparse
import os
import re
import subprocess
import sys

BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
COR_STATUS = "ECAP_AER+0x10.L"
COR_MASK = "ECAP_AER+0x14.L"
# Correctable Error Status/Mask bit positions, named as the kernel's aer_dev_correctable names them.
COR_BITS = {0: "RxErr", 6: "BadTLP", 7: "BadDLLP", 8: "Rollover", 12: "Timeout",
            13: "NonFatalErr", 14: "CorrIntErr", 15: "HeaderOF"}


def read_counters(path):
    out = {}
    with open(path) as f:
        for line in f:
            parts = line.split()
            if len(parts) == 2:
                out[parts[0]] = int(parts[1])
    return out


def kernel_counters(sysfs):
    correctable, uncorrectable = [], []
    for device in sorted(e for e in os.listdir(sysfs) if BDF_RE.match(e)):
        base = os.path.join(sysfs, device)
        try:
            cor = read_counters(os.path.join(base, "aer_dev_correctable"))
        except FileNotFoundError:
            continue
        for name, value in cor.items():
            if not name.startswith("TOTAL_"):
                correctable.append((device, name, value))
        for severity, fname, total in (("nonfatal", "aer_dev_nonfatal", "TOTAL_ERR_NONFATAL"),
                                       ("fatal", "aer_dev_fatal", "TOTAL_ERR_FATAL")):
            try:
                counts = read_counters(os.path.join(base, fname))
            except FileNotFoundError:
                continue
            if total in counts:
                uncorrectable.append((device, severity, counts[total]))
    return correctable, uncorrectable


def setpci(binary, device, expr):
    proc = subprocess.run([binary, "-s", device, expr], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            "setpci -s %s %s failed (rc=%d): %s" % (device, expr, proc.returncode, proc.stderr.strip())
        )
    return proc.stdout.strip()


def masked(sysfs, binary, ports):
    masks, latched = [], []
    for port in ports:
        path = os.path.join(sysfs, port)
        if not os.path.isdir(path):
            raise RuntimeError("root port %s not found under %s" % (port, sysfs))
        for device in sorted(e for e in os.listdir(path) if BDF_RE.match(e)):
            mask = int(setpci(binary, device, COR_MASK), 16)
            if mask == 0xFFFFFFFF:
                sys.stderr.write("pcie_aer_metrics: %s reads ffffffff, device inaccessible\n" % device)
                continue
            status = int(setpci(binary, device, COR_STATUS), 16)
            seen = status & mask
            if seen:
                setpci(binary, device, "%s=%08x" % (COR_STATUS, seen))
            masks.append((device, mask))
            for bit in range(32):
                if mask & (1 << bit):
                    latched.append((device, COR_BITS.get(bit, "bit%d" % bit), 1 if seen & (1 << bit) else 0))
    return masks, latched


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", action="append", default=[])
    parser.add_argument("--sysfs", default="/sys/bus/pci/devices")
    parser.add_argument("--setpci", default="/usr/bin/setpci")
    args = parser.parse_args(argv)
    try:
        correctable, uncorrectable = kernel_counters(args.sysfs)
        masks, latched = masked(args.sysfs, args.setpci, args.port)
    except (RuntimeError, OSError, ValueError) as e:
        sys.stderr.write("pcie_aer_metrics: %s\n" % e)
        return 1

    lines = [
        "# HELP pcie_aer_correctable_errors_total Correctable AER errors the kernel counted on this device since boot, by type.",
        "# TYPE pcie_aer_correctable_errors_total counter",
    ]
    lines += ['pcie_aer_correctable_errors_total{device="%s",error="%s"} %d' % row for row in correctable]
    lines += [
        "# HELP pcie_aer_uncorrectable_errors_total Uncorrectable AER errors the kernel counted on this device since boot.",
        "# TYPE pcie_aer_uncorrectable_errors_total counter",
    ]
    lines += ['pcie_aer_uncorrectable_errors_total{device="%s",severity="%s"} %d' % row for row in uncorrectable]
    if args.port:
        lines += [
            "# HELP pcie_aer_cor_mask AER Correctable Error Mask register of a device behind a masked root port.",
            "# TYPE pcie_aer_cor_mask gauge",
        ]
        lines += ['pcie_aer_cor_mask{device="%s"} %d' % row for row in masks]
        lines += [
            "# HELP pcie_aer_masked_errors_latched 1 when a masked correctable error was latched since the previous run.",
            "# TYPE pcie_aer_masked_errors_latched gauge",
        ]
        lines += ['pcie_aer_masked_errors_latched{device="%s",error="%s"} %d' % row for row in latched]
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
