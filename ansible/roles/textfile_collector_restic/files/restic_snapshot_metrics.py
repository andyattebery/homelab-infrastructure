#!/usr/bin/env python3
"""Prints what restic recorded about each backup in a repository, as Prometheus metrics.

    restic_snapshot_metrics.py <command> [<argument>...]

The command prints the repository's backups as `restic snapshots --json` does. Each backup becomes one series per metric, with the
backup's id, its computer and its paths as labels. If the command fails, nothing is printed, and the reason goes to stderr.
"""

import datetime
import json
import subprocess
import sys


def seconds(time):
    return datetime.datetime.fromisoformat(time).timestamp()


# Name, help, and where the value is. A backup made by restic before 0.17 has no summary, and gets only the first.
METRICS = (
    ("timestamp_seconds", "When the backup started.", lambda b, s: seconds(b["time"])),
    ("duration_seconds", "How long the backup took, with any sleep of the computer in between.",
     lambda b, s: seconds(s["backup_end"]) - seconds(s["backup_start"])),
    ("stored_bytes", "What the backup added to the repository, compressed.", lambda b, s: s["data_added_packed"]),
    ("new_files", "Files that the backup before didn't have.", lambda b, s: s["files_new"]),
    ("changed_files", "Files that had changed since the backup before.", lambda b, s: s["files_changed"]),
    ("files", "All files in the backup.", lambda b, s: s["total_files_processed"]),
    ("size_bytes", "The size of all files in the backup.", lambda b, s: s["total_bytes_processed"]),
)


def label(value):
    return value.replace("\\", r"\\").replace('"', r"\"").replace("\n", r"\n")


def metrics(backups):
    lines = []
    for name, text, value in METRICS:
        lines += [f"# HELP restic_snapshot_{name} {text}", f"# TYPE restic_snapshot_{name} gauge"]
        for backup in backups:
            summary = backup.get("summary")
            if summary is None and name != "timestamp_seconds":
                continue
            labels = {"id": backup["short_id"], "hostname": backup["hostname"], "paths": ",".join(backup["paths"])}
            written = ",".join(f'{key}="{label(each)}"' for key, each in labels.items())
            lines.append(f"restic_snapshot_{name}{{{written}}} {value(backup, summary):.15g}")
    return "\n".join(lines) + "\n"


def main():
    done = subprocess.run(sys.argv[1:], capture_output=True, text=True, check=False)
    if done.returncode != 0:
        sys.exit(f"{sys.argv[1]} failed ({done.returncode}): {done.stderr.strip()[-500:]}")
    # An empty repository may be null.
    print(metrics(json.loads(done.stdout) or []), end="")


if __name__ == "__main__":
    main()
