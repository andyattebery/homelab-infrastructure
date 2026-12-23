#!/usr/bin/env python3
"""Stands in for kvmd-pstrun: puts its command line in calls.log in $STUB_DIR, and does what the command would do, but as this user.

A text in the file refuse there is the error it ends with, as when the storage can't be made writable. It refuses a command it doesn't
know. It knows the four the role ran before 2026-12-22 as well, so that the old tasks fail for what they do.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

state = Path(os.environ["STUB_DIR"])
command = sys.argv[2:]


def stop(message):
    print(message, file=sys.stderr)
    sys.exit(1)


with (state / "calls.log").open("a") as log:
    log.write(json.dumps(["kvmd-pstrun", *sys.argv[1:]]) + "\n")

if refusal := (state / "refuse").read_text():
    stop(refusal)
if command[0] == "install" and command[-2] == "/dev/stdin":
    target = Path(command[-1])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    target.touch(mode=int(command[command.index("-m") + 1], 8))
    target.write_text(sys.stdin.read())
elif command[0] in ("mkdir", "bash", "chmod"):
    sys.exit(subprocess.run(command).returncode)
elif command[0] != "chown":  # there is no kvmd-certbot here
    stop(f"stub: unexpected command: {command}")
