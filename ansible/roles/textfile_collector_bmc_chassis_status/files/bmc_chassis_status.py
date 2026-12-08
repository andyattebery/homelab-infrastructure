#!/usr/bin/env python3
"""Prometheus textfile metrics for BMC chassis status, read out-of-band over IPMI.

    bmc_chassis_status.py --host <bmc> [--host ...] [--config-dir /etc/bmc-chassis-status]
                          [--state-dir /var/lib/bmc-chassis-status] [--cipher-suite 3]
                          [--privilege USER] [--ipmitool ipmitool] [--timeout 20]

For each BMC, sends Get Chassis Status (netfn 0x00, cmd 0x01):

    ipmitool -I lanplus -H <host> -U <user> -f <passfile> -L <priv> -C <cs> raw 0x00 0x01

<user> is read from <config-dir>/<host>.user, and <passfile> is <config-dir>/<host>.pass. The
password never appears on a command line.

The bytes are decoded with the masks of ipmitool 1.8.19's own `chassis status`
(lib/ipmi_chassis.c):
    byte 0: 0x01 power on, 0x02 power overload, 0x04 power interlock, 0x08 main power fault,
            0x10 power control fault, 0x60 power restore policy
            (0 always-off, 1 previous, 2 always-on, 3 unknown)
    byte 1, the last power event: 0x01 AC failed, 0x02 overload, 0x04 interlock,
            0x08 power fault, 0x10 power on by IPMI command
    byte 2: 0x01 chassis intrusion, 0x02 front-panel lockout, 0x04 drive fault,
            0x08 cooling/fan fault

Prints, in node_exporter textfile format:
    bmc_chassis_status_up{bmc}                 1 when the poll succeeded, else 0
    bmc_chassis_status{bmc,flag}               0|1, byte 0 and byte 2 flags   (when up)
    bmc_chassis_last_power_event{bmc,cause}    0|1, byte 1 bits               (when up)
    bmc_chassis_power_restore_policy{bmc}      0..3                           (when up)

A failed poll is data, not an error: up is 0 and the script still exits 0. Each change in a
BMC's state (its raw bytes, or reachable/unreachable) is written once to stderr, which systemd
keeps in the journal. The last state is kept in <state-dir>/<host>.json. The script exits 1,
printing nothing, only when it cannot do its job, such as a missing credentials file or an
unwritable state directory. Stdlib only.
"""

import argparse
import json
import os
import re
import subprocess
import sys

FLAGS = [("power_on", 0, 0x01), ("power_overload", 0, 0x02), ("power_interlock", 0, 0x04),
         ("main_power_fault", 0, 0x08), ("power_control_fault", 0, 0x10),
         ("chassis_intrusion", 2, 0x01), ("front_panel_lockout", 2, 0x02),
         ("drive_fault", 2, 0x04), ("cooling_fault", 2, 0x08)]
CAUSES = [("ac_failed", 0x01), ("power_overload", 0x02), ("power_interlock", 0x04),
          ("power_fault", 0x08), ("ipmi_command", 0x10)]
POLICIES = ["always-off", "previous", "always-on", "unknown"]
HEX_RE = re.compile(r"^[0-9a-fA-F]{2}$")


def poll(args, host):
    """Returns (bytes, None) on success, (None, reason) on a failed poll."""
    pass_file = os.path.join(args.config_dir, host + ".pass")
    with open(os.path.join(args.config_dir, host + ".user")) as f:
        user = f.readline().strip()
    if not os.path.isfile(pass_file):
        raise OSError("missing password file %s" % pass_file)
    cmd = [args.ipmitool, "-I", "lanplus", "-H", host, "-U", user, "-f", pass_file,
           "-L", args.privilege, "-C", str(args.cipher_suite), "raw", "0x00", "0x01"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout, check=False)
    except subprocess.TimeoutExpired:
        return None, "no answer within %ss" % args.timeout
    if proc.returncode != 0:
        return None, "ipmitool rc=%d: %s" % (proc.returncode, " ".join(proc.stderr.split())[:200])
    tokens = proc.stdout.split()
    if len(tokens) < 3 or not all(HEX_RE.match(t) for t in tokens):
        return None, "unexpected response: %r" % proc.stdout.strip()[:100]
    return [int(t, 16) for t in tokens], None


def describe(data):
    faults = [name for name, byte, mask in FLAGS if name != "power_on" and data[byte] & mask]
    causes = [name for name, mask in CAUSES if data[1] & mask]
    return "power %s; %s; last power event: %s; restore policy %s" % (
        "on" if data[0] & 0x01 else "off",
        ", ".join(faults) if faults else "no fault flags",
        ", ".join(causes) if causes else "none",
        POLICIES[(data[0] & 0x60) >> 5],
    )


def record(args, host, data, reason):
    """Keeps the last state per BMC, and writes one stderr line whenever it changes."""
    path = os.path.join(args.state_dir, host + ".json")
    try:
        with open(path) as f:
            prev = json.load(f)
    except FileNotFoundError:
        prev = None
    except ValueError:
        prev = None
    raw = " ".join("%02x" % b for b in data[:3]) if data else (prev or {}).get("raw")
    cur = {"up": data is not None, "raw": raw}
    if cur == prev:
        return
    if data is not None:
        was = (prev or {}).get("raw") or "none"
        if prev is not None and not prev.get("up"):
            was += " (was unreachable)"
        sys.stderr.write("%s: chassis status %s -> %s: %s\n" % (host, was, raw, describe(data)))
    else:
        sys.stderr.write("%s: Get Chassis Status failed: %s\n" % (host, reason))
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cur, f)
    os.replace(tmp, path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", action="append", required=True)
    parser.add_argument("--config-dir", default="/etc/bmc-chassis-status")
    parser.add_argument("--state-dir", default="/var/lib/bmc-chassis-status")
    parser.add_argument("--cipher-suite", type=int, default=3)
    parser.add_argument("--privilege", default="USER")
    parser.add_argument("--ipmitool", default="ipmitool")
    parser.add_argument("--timeout", type=float, default=20)
    args = parser.parse_args(argv)

    results = []
    try:
        for host in args.host:
            data, reason = poll(args, host)
            record(args, host, data, reason)
            results.append((host, data))
    except OSError as e:
        sys.stderr.write("bmc_chassis_status: %s\n" % e)
        return 1

    lines = ["# HELP bmc_chassis_status_up 1 when Get Chassis Status succeeded on this poll.",
             "# TYPE bmc_chassis_status_up gauge"]
    lines += ['bmc_chassis_status_up{bmc="%s"} %d' % (h, 1 if d else 0) for h, d in results]
    up = [(h, d) for h, d in results if d]
    lines += ["# HELP bmc_chassis_status Chassis status flags from Get Chassis Status, bytes 0 and 2.",
              "# TYPE bmc_chassis_status gauge"]
    lines += ['bmc_chassis_status{bmc="%s",flag="%s"} %d' % (h, name, 1 if d[byte] & mask else 0)
              for h, d in up for name, byte, mask in FLAGS]
    lines += ["# HELP bmc_chassis_last_power_event Last Power Event bits from Get Chassis Status, byte 1.",
              "# TYPE bmc_chassis_last_power_event gauge"]
    lines += ['bmc_chassis_last_power_event{bmc="%s",cause="%s"} %d' % (h, name, 1 if d[1] & mask else 0)
              for h, d in up for name, mask in CAUSES]
    lines += ["# HELP bmc_chassis_power_restore_policy 0 always-off, 1 previous, 2 always-on, 3 unknown.",
              "# TYPE bmc_chassis_power_restore_policy gauge"]
    lines += ['bmc_chassis_power_restore_policy{bmc="%s"} %d' % (h, (d[0] & 0x60) >> 5) for h, d in up]
    sys.stdout.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
