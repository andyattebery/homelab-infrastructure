#!/usr/bin/env python3
"""Stands in for proxmox-backup-client, pvesh and pvesm, under each of those names.

The namespaces and storages are lists in namespaces.json and storages.json in $STUB_DIR. Every call's arguments go to calls.log
there. It takes a secret in the ways the real programs do, refuses a wrong one, and refuses a call it doesn't know. It knows
the calls the role made before 2026-12-22 as well, so that the old role fails for what it does.
"""
import json
import os
import sys
from pathlib import Path

TOKEN = "test-token-secret"
PASSWORD = "test-user-password"
REPOSITORY = "automation@pbs!token@backup-01.example.test:zfs_backups_pbs"

state = Path(os.environ["STUB_DIR"])
name, args = Path(sys.argv[0]).name, sys.argv[1:]


def read(what):
    return json.loads((state / f"{what}.json").read_text())


def add(what, entry):
    (state / f"{what}.json").write_text(json.dumps([*read(what), entry]))


def stop(message):
    print(message, file=sys.stderr)
    sys.exit(2)


with (state / "calls.log").open("a") as log:
    log.write(json.dumps([name, *args]) + "\n")

if name == "proxmox-backup-client" and args[-2:] == ["--repository", REPOSITORY]:
    secret = os.environ.get("PBS_PASSWORD")
    if secret is None:
        secret = Path(os.environ["PBS_PASSWORD_FILE"]).read_text().split("\n")[0]
    if secret != TOKEN:
        stop("Error: authentication failed - invalid credentials")
    if args[:-2] == ["namespace", "list"]:
        print("\n".join(read("namespaces")))
    elif args[:2] == ["namespace", "create"] and len(args) == 5:
        add("namespaces", args[2])
    else:
        stop(f"stub: unexpected call: {name} {args}")
elif name == "pvesh" and args == ["get", "/storage", "--type", "pbs", "--output-format", "json"]:
    print(json.dumps([{"storage": storage, "type": "pbs"} for storage in read("storages")]))
elif name == "pvesm" and args == ["status"]:
    print("\n".join(f"{storage} pbs active 0 0 0 0.00%" for storage in read("storages")))
elif name == "pvesm" and args[:2] == ["add", "pbs"] and "--password" in args:
    value = args[args.index("--password") + 1:]
    if (value[0] if value else sys.stdin.readline().rstrip("\n")) != PASSWORD:
        stop("stub: wrong password")
    add("storages", args[2])
else:
    stop(f"stub: unexpected call: {name} {args}")
