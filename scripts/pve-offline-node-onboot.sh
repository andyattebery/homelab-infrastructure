#!/usr/bin/env bash
# Set `onboot` for VMs of a Proxmox VE node that is OFFLINE, run FROM another host, through a quorate member of the
# same cluster.
#
# A node's VM configs live in the cluster filesystem, /etc/pve/nodes/<node>/qemu-server/<vmid>.conf. The API and
# `qm set` act through the node that owns the VM, so while that node is down its configs can only be changed as files,
# from another member. This changes one thing in each named config: the `onboot` line of its main section, the part
# before the first `[section]`. At boot a node starts only the VMs whose config sets it
# (`next if $autostart && !$conf->{onboot}`, PVE/API2/Nodes.pm). Absent means 0, the schema's default. Snapshot,
# [PENDING] and other sections keep their own `onboot` lines as they are.
#
# Without --apply it only reads. It checks that:
#   - the cluster is quorate, so /etc/pve is writable;
#   - <node> is a member, and offline;
#   - no named VM is HA-managed, because HA, not onboot, decides those starts;
#   - each config holds at most one `onboot` line in its main section, valued 0 or 1.
# Then it prints the current and the wanted value for each VM. It never prints any other line of a config. Every VM is
# checked before anything is written, so one refusal writes nothing. Safe to re-run: a VM already at the value is left
# alone.
#
# WHAT --apply CHANGES FOR GOOD:
#   - the `onboot` line in the main section of each named VM's config on <node>. Setting 1 on a config without the
#     line adds `onboot: 1` at the end of the main section.
#   - so <node> starts (1) or skips (0) those VMs at its next boot.
#   The file is written the way PVE writes /etc/pve files: <file>.tmp.<pid> in the same directory, then renamed over
#   it. Undo: run again with the other value while <node> is still offline. Once it is online, use the UI (Options →
#   Start at boot) or `qm set` on that node. An online node is refused here for that reason.
#
# Usage:
#   ./pve-offline-node-onboot.sh <via-host> <node> <0|1> <vmid>... [--apply]
#
# Example:
#   ./pve-offline-node-onboot.sh vm-host-01 nas-host-01 0 200 201
#   ./pve-offline-node-onboot.sh vm-host-01 nas-host-01 0 200 201 --apply
#
# Defaults:
#   SSH_USER — unset; SSH connects with whatever user your ssh config resolves for the host.
#
# Requirements on <via-host>:
#   - a member of the same cluster as <node>
#   - passwordless sudo for the connecting user
#   - python3 (stdlib only) and pvesh
#
# Test hook: PVE_ROOT (default /etc/pve) is read on the far side. A real run never has it there: ssh does not send it,
# and sudo's env_reset drops it. scripts/tests/pve-offline-node-onboot.test.sh sets it.

set -euo pipefail

USAGE="usage: $0 <via-host> <node> <0|1> <vmid>... [--apply]"
usage() { echo "$USAGE" >&2; exit 1; }

[ $# -ge 4 ] || usage
VIA_HOST=$1
NODE=$2
VALUE=$3
shift 3
APPLY=0
VMIDS=()
while [ $# -gt 0 ]; do
    case $1 in
        --apply) [ $# -eq 1 ] || usage; APPLY=1 ;;
        *)       [[ $1 =~ ^[1-9][0-9]*$ ]] || usage; VMIDS+=("$1") ;;
    esac
    shift
done
[ ${#VMIDS[@]} -gt 0 ] || usage
[[ $VIA_HOST =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ ]] || usage
[[ $NODE =~ ^[A-Za-z0-9][A-Za-z0-9-]*$ ]] || usage
[[ $VALUE =~ ^[01]$ ]] || usage
SSH_TARGET="${SSH_USER:+${SSH_USER}@}${VIA_HOST}"

# Every argument that reaches the far side's shell was checked above against a pattern with no shell syntax in it.
# `-I`: the payload runs as root from the login user's home directory, which must not be on its import path.
ssh -o BatchMode=yes -o ConnectTimeout=10 "$SSH_TARGET" \
    sudo -n python3 -I - "$NODE" "$VALUE" "$APPLY" "${VMIDS[@]}" <<'EOPY'
import json
import os
import re
import subprocess
import sys

PVE_ROOT = os.environ.get("PVE_ROOT", "/etc/pve")
node, want, apply = sys.argv[1], sys.argv[2], sys.argv[3] == "1"
vmids = list(dict.fromkeys(sys.argv[4:]))

SECTION = re.compile(r"^\[")
ONBOOT = re.compile(r"^onboot:\s*(.*?)\s*$")


def refuse(msg):
    sys.stderr.write("refused: %s\n" % msg)
    sys.exit(1)


def fail(msg):
    sys.stderr.write("failed: %s\n" % msg)
    sys.exit(1)


def one_line_change(old, new, kind, idx):
    if kind == "replace":
        return (len(old) == len(new) and old[idx] != new[idx]
                and old[:idx] == new[:idx] and old[idx + 1:] == new[idx + 1:])
    return len(new) == len(old) + 1 and new[:idx] == old[:idx] and new[idx + 1:] == old[idx:]


# 1. The cluster: quorate, and <node> a member that is offline.
try:
    out = subprocess.run(["pvesh", "get", "/cluster/status", "--output-format", "json"],
                         capture_output=True, text=True, check=True).stdout
    status = json.loads(out)
except (OSError, subprocess.CalledProcessError, ValueError) as e:
    refuse("cannot read the cluster status: %s" % e)
if not isinstance(status, list):
    refuse("the cluster status is not a list")
clusters = [e for e in status if isinstance(e, dict) and e.get("type") == "cluster"]
if len(clusters) != 1 or "quorate" not in clusters[0]:
    refuse("expected exactly one cluster entry with a quorate field")
if clusters[0]["quorate"] != 1:
    refuse("the cluster is not quorate, so /etc/pve is read-only")
members = {e.get("name"): e for e in status if isinstance(e, dict) and e.get("type") == "node"}
if node not in members:
    refuse("%s is not a member of this cluster" % node)
if "online" not in members[node]:
    refuse("the cluster status has no online field for %s" % node)
if members[node]["online"] != 0:
    refuse("%s is online: change onboot there, with the UI or qm set" % node)
local = [name for name, e in members.items() if e.get("local") == 1]
print("cluster quorate; %s offline; running on %s" % (node, local[0] if len(local) == 1 else "an unknown member"))

# 2. HA-managed guests: onboot does not decide their start.
ha = set()
ha_path = os.path.join(PVE_ROOT, "ha", "resources.cfg")
if os.path.exists(ha_path):
    with open(ha_path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^vm:\s*(\d+)\s*$", line)
            if m:
                ha.add(m.group(1))

# 3. Check every VM before writing any. Only onboot values are ever printed.
plans = []
for vmid in vmids:
    if vmid in ha:
        refuse("VM %s is HA-managed: HA decides its start, not onboot" % vmid)
    path = os.path.join(PVE_ROOT, "nodes", node, "qemu-server", vmid + ".conf")
    if not os.path.isfile(path):
        refuse("VM %s: no config at %s" % (vmid, path))
    with open(path, "rb") as f:
        lines = f.read().decode("utf-8").splitlines(keepends=True)
    main_end = next((i for i, line in enumerate(lines) if SECTION.match(line)), len(lines))
    main_hits = [i for i in range(main_end) if ONBOOT.match(lines[i])]
    others = sum(1 for i in range(main_end, len(lines)) if ONBOOT.match(lines[i]))
    if len(main_hits) > 1:
        refuse("VM %s: %d onboot lines in the main section" % (vmid, len(main_hits)))
    current = ONBOOT.match(lines[main_hits[0]]).group(1) if main_hits else None
    if current is not None and current not in ("0", "1"):
        refuse("VM %s: its onboot value is not 0 or 1" % vmid)
    shown = current if current is not None else "absent = 0"
    note = "; %d onboot line(s) in other sections, left as they are" % others if others else ""
    if (current or "0") == want:
        print("VM %s: onboot %s, nothing to do%s" % (vmid, shown, note))
        continue
    new = list(lines)
    if main_hits:
        kind, idx = "replace", main_hits[0]
        new[idx] = "onboot: %s%s" % (want, "\n" if lines[idx].endswith("\n") else "")
    else:
        kind, idx = "insert", main_end
        while idx > 0 and lines[idx - 1].strip() == "":
            idx -= 1
        if idx > 0 and not lines[idx - 1].endswith("\n"):
            refuse("VM %s: the main section's last line has no newline" % vmid)
        new.insert(idx, "onboot: %s\n" % want)
    if not one_line_change(lines, new, kind, idx):
        fail("VM %s: the computed change is not a single line" % vmid)
    plans.append((vmid, path, lines, new, kind, idx))
    print("VM %s: onboot %s -> %s%s%s" % (vmid, shown, want, note, "" if apply else " (dry run, not written)"))

if not apply or not plans:
    sys.exit(0)

# 4. Write, the way PVE writes /etc/pve files: a temp file in the same directory, then a rename.
for vmid, path, old, new, kind, idx in plans:
    tmp = "%s.tmp.%d" % (path, os.getpid())
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
        with os.fdopen(fd, "wb") as f:
            f.write("".join(new).encode("utf-8"))
        os.rename(tmp, path)
    except OSError as e:
        if os.path.exists(tmp):
            os.unlink(tmp)
        fail("VM %s: write failed: %s" % (vmid, e))
    with open(path, "rb") as f:
        back = f.read().decode("utf-8").splitlines(keepends=True)
    if back != new or not one_line_change(old, back, kind, idx):
        fail("VM %s: the file does not read back as one changed onboot line" % vmid)
    print("VM %s: written" % vmid)
EOPY
