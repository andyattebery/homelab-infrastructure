#!/usr/bin/env python3
"""Stand-in for pvesh, scoped to the two reads and the one write this role makes.

$STUB_PVESH_DIR holds guests.json and jobs.json, in the shapes `pvesh get` prints. A write is appended
to calls.log and applied to jobs.json as PVE::API2::Backup applies it.
"""

import json
import os
import sys


def main(argv):
    d = os.environ["STUB_PVESH_DIR"]
    jobs_path = os.path.join(d, "jobs.json")
    verb, path, rest = argv[1], argv[2], argv[3:]
    if verb == "get":
        name = {"/cluster/resources": "guests.json", "/cluster/backup": "jobs.json"}[path]
        with open(os.path.join(d, name)) as f:
            print(f.read())
        return 0
    with open(os.path.join(d, "calls.log"), "a") as f:
        f.write(" ".join(argv[1:]) + "\n")
    with open(jobs_path) as f:
        jobs = json.load(f)
    job = next(j for j in jobs if path == "/cluster/backup/" + j["id"])
    if rest[0] == "--exclude" and rest[1]:
        job["exclude"] = rest[1]
        job["all"] = 1
    elif rest == ["--delete", "exclude"]:
        job.pop("exclude", None)
    else:
        sys.exit("unexpected call: " + " ".join(argv[1:]))
    with open(jobs_path, "w") as f:
        json.dump(jobs, f)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
