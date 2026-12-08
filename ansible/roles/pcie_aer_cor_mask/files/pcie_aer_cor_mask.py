#!/usr/bin/env python3
"""Set or clear AER Correctable Error Mask bits on the devices behind PCIe root ports.

    pcie_aer_cor_mask.py --port 0000:c0:03.4 [--port ...] [--bits 0x00000001]
                         [--state masked|unmasked] [--setpci /usr/bin/setpci]
                         [--sysfs /sys/bus/pci/devices]

For every device directly behind each root port (the port's sysfs children that are PCI
addresses; the port's own `:pcieNNN` service devices are skipped), read the AER Correctable
Error Mask register (`ECAP_AER+0x14.L`). If the managed bits are not in the wanted state, write
them with a read-modify-write (`value:mask`), so no other bit changes, then read back and check.

--state masked sets the managed bits; --state unmasked clears them. One line is printed for
each register changed. A device whose config space reads ffffffff is reported and left
alone.

Exits 1 when a port is missing, setpci fails, a read-back does not match, or any device read
ffffffff. Meant to run once at boot from pcie-aer-cor-mask.service. Stdlib only.
"""

import argparse
import os
import re
import subprocess
import sys

BDF_RE = re.compile(r"^[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]$")
COR_MASK = "ECAP_AER+0x14.L"


def setpci(binary, device, expr):
    proc = subprocess.run([binary, "-s", device, expr], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            "setpci -s %s %s failed (rc=%d): %s" % (device, expr, proc.returncode, proc.stderr.strip())
        )
    return proc.stdout.strip()


def read_reg(binary, device):
    return int(setpci(binary, device, COR_MASK), 16)


def children(sysfs, port):
    path = os.path.join(sysfs, port)
    if not os.path.isdir(path):
        raise RuntimeError("root port %s not found under %s" % (port, sysfs))
    return sorted(entry for entry in os.listdir(path) if BDF_RE.match(entry))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", action="append", required=True)
    parser.add_argument("--bits", default="0x00000001")
    parser.add_argument("--state", choices=["masked", "unmasked"], default="masked")
    parser.add_argument("--setpci", default="/usr/bin/setpci")
    parser.add_argument("--sysfs", default="/sys/bus/pci/devices")
    args = parser.parse_args(argv)

    bits = int(args.bits, 16)
    want = bits if args.state == "masked" else 0
    inaccessible = []
    try:
        for port in args.port:
            if not BDF_RE.match(port):
                raise RuntimeError("not a PCI address: %s" % port)
            devices = children(args.sysfs, port)
            if not devices:
                print("warning: no device behind %s; nothing to change" % port)
            for device in devices:
                current = read_reg(args.setpci, device)
                if current == 0xFFFFFFFF:
                    print("warning: %s (behind %s) reads ffffffff, device inaccessible; not written" % (device, port))
                    inaccessible.append(device)
                    continue
                if current & bits == want:
                    continue
                setpci(args.setpci, device, "%s=%08x:%08x" % (COR_MASK, want, bits))
                after = read_reg(args.setpci, device)
                if after & bits != want:
                    raise RuntimeError(
                        "%s: COR_MASK reads %08x after the write; bits %08x should be %08x" % (device, after, bits, want)
                    )
                print("%s (behind %s): COR_MASK %08x -> %08x (%s)" % (device, port, current, after, args.state))
    except (RuntimeError, ValueError) as e:
        sys.stderr.write("pcie_aer_cor_mask: %s\n" % e)
        return 1
    if inaccessible:
        sys.stderr.write("pcie_aer_cor_mask: inaccessible: %s\n" % " ".join(inaccessible))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
