#!/usr/bin/env python3
"""Stands in for pvesh and pvenode, under each of those names.

The plugins are a list in plugins.json in $STUB_DIR, their text in the clear, as Proxmox prints it. Every call's arguments go to
calls.log there. A text in the file refuse is the error that every write ends with. It refuses a call it doesn't know. It knows the
write the role made before 2026-12-22 as well, so that the old role fails for what it does.
"""
import base64
import json
import os
import sys
from pathlib import Path

state = Path(os.environ["STUB_DIR"])
call = [Path(sys.argv[0]).name, *sys.argv[1:]]
plugins = json.loads((state / "plugins.json").read_text())


def stop(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def write(text, add):
    if refusal := (state / "refuse").read_text():
        stop(refusal)
    found = [plugin for plugin in plugins if plugin["plugin"] == "cloudflare"]
    if add == bool(found):
        stop(f"ACME plugin ID 'cloudflare' {'already exists' if add else 'does not exist'}")
    if add:
        plugins.append({"plugin": "cloudflare", "type": "dns", "api": "cf", "data": text})
    else:
        found[0]["data"] = text
    (state / "plugins.json").write_text(json.dumps(plugins))


with (state / "calls.log").open("a") as log:
    log.write(json.dumps(call) + "\n")

if call == ["pvenode", "acme", "account", "list"]:
    print("default")
elif call[:3] == ["pvesh", "get", "/cluster/acme/plugins"] and call[-2:] == ["--output-format", "json"]:
    # Without spaces, as the real one: the old role searches this text.
    print(json.dumps([plugin for plugin in plugins if plugin["type"] == "dns"], separators=(",", ":")))
elif call == ["pvenode", "acme", "plugin", "add", "dns", "cloudflare", "--api", "cf", "--data", "/dev/stdin"]:
    write(Path("/dev/stdin").read_text(), add=True)
elif call == ["pvenode", "acme", "plugin", "set", "cloudflare", "--data", "/dev/stdin"]:
    write(Path("/dev/stdin").read_text(), add=False)
elif call[:3] == ["pvesh", "create", "/cluster/acme/plugins"] and call[-2] == "-data":
    write(base64.b64decode(call[-1]).decode(), add=True)
else:
    stop(f"stub: unexpected call: {call}")
