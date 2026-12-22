#!/usr/bin/env python3
"""Stands in for ceph and pveceph, under each of those names.

pools.json in $STUB_DIR lists the pools. Each call that changes the cluster goes to writes.log there. For a pool or a file system
that is there it answers as Proxmox does (PVE 9.3.1, API2/Ceph/Pool.pm and FS.pm). It refuses a call it doesn't know.
"""
import json
import os
import sys
from pathlib import Path

state = Path(os.environ["STUB_DIR"])
call = [Path(sys.argv[0]).name, *sys.argv[1:]]
pools = json.loads((state / "pools.json").read_text())


def write(*names):
    (state / "pools.json").write_text(json.dumps(pools + [name for name in names if name not in pools]))
    with (state / "writes.log").open("a") as log:
        log.write(json.dumps(call) + "\n")


if call == ["ceph", "osd", "pool", "ls", "--format", "json"]:
    print("\n" + json.dumps(pools))
elif call[:4] == ["pveceph", "pool", "create", "pve_pool"]:
    if "pve_pool" in pools:
        print("adding PVE storage for ceph pool 'pve_pool' failed: storage ID 'pve_pool' already defined", file=sys.stderr)
    write("pve_pool")
elif call == ["pveceph", "fs", "create", "--add-storage"]:
    if "cephfs_data" in pools:
        sys.exit("ceph pools 'cephfs_data' and/or 'cephfs_metadata' already exist")
    write("cephfs_data", "cephfs_metadata")
else:
    sys.exit(f"stub: unexpected call: {call}")
