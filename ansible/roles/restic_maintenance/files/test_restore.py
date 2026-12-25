#!/usr/bin/env python3
"""Restores a few databases from a restic repository and looks at them: do they come back, and are they any good?

    test_restore.py --settings <file> --folder <an empty folder> [--restic <restic>]

The settings are JSON, {"sets": [{"path": "/Users/me", "test_databases": ["Library/Messages/chat.db"]}]}. A set is the backups of
one path. Of each it takes the newest backup, and one about a month old:

  * Every database has to come back from both, open, and pass SQLite's integrity check. restic reads files that are in use, so
    now and then it can catch one half-written. A broken one is therefore looked up in the two backups before, and only when
    those are broken too is it a problem. A missing one is a problem at once.
  * In the newest backup, one of the set's databases has to have changed in the 7 days before it. Otherwise restic gets to see
    something old.
  * The newest backup must not have lost more than a tenth of the files that the one about a week before it has.

While a set isn't that old yet, its oldest backup stands in. RESTIC_REPOSITORY and the password come from the environment. Nothing
in the repository is changed or locked. It looks at everything first, and then exits with 1 if there was a problem.
"""

import argparse
import contextlib
import datetime
import json
import os
import shutil
import sqlite3
import subprocess
import sys

LATELY = datetime.timedelta(days=7)
# The age that counts as about a week. Of 7 daily backups the oldest is not quite 6 days older than the newest.
WEEK = datetime.timedelta(days=5)
MONTH = datetime.timedelta(days=28)
TENTH = 0.10
TRIES = 3
# What SQLite keeps beside a database that is in use. The last changes may be only in there.
BESIDE = ("-wal", "-journal")


class Problem(Exception):
    """Something that ends the look at one set."""


class Restic:
    def __init__(self, program, folder):
        self.program = program
        self.folder = folder

    def run(self, *arguments):
        done = subprocess.run([self.program, "--no-cache", "--no-lock", *arguments], capture_output=True, text=True, check=False)
        if done.returncode != 0:
            raise Problem(f"restic {arguments[0]} failed ({done.returncode}): {(done.stderr or done.stdout).strip()[-800:]}")
        return done.stdout

    def backups(self, path):
        """The backups of this path alone, the newest first."""
        found = [b for b in json.loads(self.run("snapshots", "--json", "--path", path)) if b["paths"] == [path]]
        for backup in found:
            backup["when"] = datetime.datetime.fromisoformat(backup["time"])
        if not found:
            raise Problem(f"there is no backup of {path}")
        return sorted(found, key=lambda b: b["when"], reverse=True)

    @contextlib.contextmanager
    def restored(self, backup, path, databases):
        """The databases from one backup, in a folder that is gone afterwards."""
        target = os.path.join(self.folder, backup["short_id"])
        include = [f"--include=/{name}{end}" for name in databases for end in ("", *BESIDE)]
        try:
            # The backed-up computer's own attributes mean nothing here.
            self.run("restore", f"{backup['id']}:{path}", "--target", target, "--verify", "--exclude-xattr=*", *include)
            yield target
        finally:
            shutil.rmtree(target, ignore_errors=True)


def aged(backups, age):
    """The newest backup that is this much older than the newest of all, or else the oldest."""
    return next((i for i, b in enumerate(backups) if backups[0]["when"] - b["when"] >= age), len(backups) - 1)


def name_of(backup):
    return f"{backup['short_id']} of {backup['when'].astimezone():%Y-%m-%d %H:%M}"


def integrity(file):
    try:
        with contextlib.closing(sqlite3.connect(file)) as database:
            return "; ".join(str(row[0]) for row in database.execute("PRAGMA integrity_check(3)"))
    except sqlite3.Error as error:
        return str(error)


def look_at(restic, backups, start, path, databases):
    """Looks at the databases in backups[start], and at broken ones in the backups before it. Returns the problems, and when the
    last of the databases had changed."""
    problems, changes, broken = [], [], list(databases)
    for tried, backup in enumerate(backups[start:start + TRIES]):
        with restic.restored(backup, path, broken) as target:
            for name in list(broken):
                file = os.path.join(target, name)
                if not os.path.isfile(file) or os.path.getsize(file) == 0:
                    problems.append(f"{name} isn't in {name_of(backup)}")
                    broken.remove(name)
                    continue
                # Before it is opened: SQLite then writes to it.
                changed = max(os.path.getmtime(file + end) for end in ("", *BESIDE) if os.path.exists(file + end))
                size = sum(os.path.getsize(file + end) for end in ("", *BESIDE) if os.path.exists(file + end))
                if tried == 0:
                    changes.append(changed)
                verdict = integrity(file)
                print(f"  {name}: {size / 1e6:.1f} MB, last changed {datetime.datetime.fromtimestamp(changed):%Y-%m-%d %H:%M}, "
                      f"{verdict if verdict == 'ok' else 'BROKEN: ' + verdict}{f', in {name_of(backup)}' if tried else ''}", flush=True)
                if verdict == "ok":
                    broken.remove(name)
        if not broken:
            break
    problems += [f"{name} is broken in {name_of(backups[start])} and in what there is of the {TRIES - 1} backups before it" for name in broken]
    return problems, max(changes, default=None)


def look_at_set(restic, path, databases):
    backups = restic.backups(path)
    newest, month_old, week_old = 0, aged(backups, MONTH), aged(backups, WEEK)

    print(f"{path}, newest backup: {name_of(backups[newest])}", flush=True)
    problems, changed = look_at(restic, backups, newest, path, databases)
    if changed is not None and backups[newest]["when"].timestamp() - changed > LATELY.total_seconds():
        problems.append(f"none of the databases changed in the {LATELY.days} days before {name_of(backups[newest])}")

    files, before = (backups[i]["summary"]["total_files_processed"] for i in (newest, week_old))
    print(f"  {files} files, against {before} in {name_of(backups[week_old])}", flush=True)
    if files < before * (1 - TENTH):
        problems.append(f"{name_of(backups[newest])} has {files} files, and {name_of(backups[week_old])} has {before}: more than a tenth are gone")

    if month_old != newest:
        print(f"{path}, an old backup: {name_of(backups[month_old])}", flush=True)
        problems += look_at(restic, backups, month_old, path, databases)[0]
    return [f"{path}: {problem}" for problem in problems]


def main():
    parser = argparse.ArgumentParser(description="Restores a few databases from a restic repository and looks at them.")
    parser.add_argument("--settings", required=True)
    parser.add_argument("--folder", required=True)
    parser.add_argument("--restic", default="restic")
    options = parser.parse_args()
    with open(options.settings, encoding="utf-8") as file:
        sets = json.load(file)["sets"]

    restic, problems = Restic(options.restic, options.folder), []
    for each in sets:
        try:
            problems += look_at_set(restic, each["path"], each["test_databases"])
        except Problem as problem:
            problems.append(f"{each['path']}: {problem}")
    for problem in problems:
        print(f"PROBLEM: {problem}")
    print("Everything came back." if not problems else f"{len(problems)} problem{'s' if len(problems) > 1 else ''}.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
