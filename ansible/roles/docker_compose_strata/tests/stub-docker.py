#!/usr/bin/env python3
"""Stand-in for docker, scoped to the three things strata-model runs: inspect, exec (Strata's --plan) and compose up.

$STUB_DIR holds the scripted state:
  pre      one "status health restarts" per line for the inspects before `compose up`; the last line repeats. A line
           "missing" means there is no container, and so does no file.
  post     the same for the inspects after it. Absent means "running healthy 0".
  plan_rc  the exit code of `exec strata strata launch --plan ...` (default 0)
  served   the lines `exec strata .../python3 -c ...` prints, the script's /v1/models read; "fail" makes it exit 1.
           Absent means one model and one alias.
  up_rc    the exit code of `compose ... up ...` (default 0)

Every call is appended to $STUB_DIR/calls as a JSON argv, so a test can assert the exact arguments. `compose` also
copies $DOCKER_COMPOSE_DIR/strata-model.env, as it is at that moment, to $STUB_DIR/env_at_up: what compose would read.
"""

import json
import os
import shutil
import sys

STUB = os.environ["STUB_DIR"]
ARGS = sys.argv[1:]


def read(name, default=None):
    path = os.path.join(STUB, name)
    if not os.path.exists(path):
        return default
    with open(path) as f:
        return f.read()


with open(os.path.join(STUB, "calls"), "a") as f:
    f.write(json.dumps(["docker", *ARGS]) + "\n")

if ARGS[:1] == ["inspect"]:
    name, default = ("post", "running healthy 0") if os.path.exists(os.path.join(STUB, "upped")) else ("pre", "missing")
    lines = [line for line in read(name, default).splitlines() if line.strip()]
    if len(lines) > 1:
        with open(os.path.join(STUB, name), "w") as f:
            f.write("\n".join(lines[1:]) + "\n")
    if lines[0] == "missing":
        print("Error: No such object: strata", file=sys.stderr)
        sys.exit(1)
    print(lines[0])
    sys.exit(0)

if ARGS[:3] == ["exec", "strata", "/opt/strata/terminal/python/bin/python3"]:
    served = read("served", "  qwen3.8-flash-next-iq3_s\n  strata (alias of qwen3.8-flash-next-iq3_s)\n")
    if served.strip() == "fail":
        print("urllib.error.URLError: <urlopen error [Errno 111] Connection refused>", file=sys.stderr)
        sys.exit(1)
    print(served, end="")
    sys.exit(0)

if ARGS[:4] == ["exec", "strata", "strata", "launch"]:
    rc = int(read("plan_rc", "0"))
    if rc == 2:
        print("There is no model called 'IQ3_SS'. Did you mean 'IQ3_S'?", file=sys.stderr)
    else:
        print("[stub] the plan Strata would print")
    sys.exit(rc)

if ARGS[:1] == ["compose"]:
    model_file = os.path.join(os.environ["DOCKER_COMPOSE_DIR"], "strata-model.env")
    if os.path.exists(model_file):
        shutil.copy(model_file, os.path.join(STUB, "env_at_up"))
    rc = int(read("up_rc", "0"))
    if rc == 0:
        open(os.path.join(STUB, "upped"), "w").close()
    sys.exit(rc)

print("stub docker: not scripted: " + " ".join(ARGS), file=sys.stderr)
sys.exit(99)
