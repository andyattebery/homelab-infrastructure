#!/usr/bin/env python3
"""Stand-in for mise, scoped to `mise exec -- uvx ARGS`: it hands ARGS to the uvx stub, which is not on PATH in the
tests that use this one. Every call is appended to $STUB_DIR/calls as a JSON argv."""

import json
import os
import sys

STUB = os.environ["STUB_DIR"]
ARGS = sys.argv[1:]

with open(os.path.join(STUB, "calls"), "a") as f:
    f.write(json.dumps(["mise", *ARGS]) + "\n")

if ARGS[:3] != ["exec", "--", "uvx"]:
    print("stub mise: not scripted: " + " ".join(ARGS), file=sys.stderr)
    sys.exit(99)

uvx = os.path.join(os.path.dirname(os.path.realpath(__file__)), "stub-uvx.py")
os.execv(sys.executable, [sys.executable, uvx, *ARGS[3:]])
