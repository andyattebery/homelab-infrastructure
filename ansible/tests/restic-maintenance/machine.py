"""Stand-ins that run in the harness's container, as `machine.py <what>`:

  pings      takes the pings that Healthchecks would get, and adds each to /run/pings: its path, and its text as one line
  laptop     makes the laptop's files, and its backups of the last year, through the real REST server
  backup     makes one more backup of the home folder now. `backup --without <file>` leaves a file out
  left       says which of the backups on stdin a rule keeps: `left <daily> <monthly>`
"""

import concurrent.futures
import datetime
import http.server
import json
import os
import pathlib
import sqlite3
import subprocess
import sys

HOME = pathlib.Path("/Users/me")
APPS = HOME / "Library/Containers"
DATABASES = [HOME / "Library/Messages/chat.db", HOME / "Library/Application Support/Browser/History", APPS / "browser/Tabs.db"]
CLIENT = dict(os.environ, RESTIC_PASSWORD="not-a-real-password", RESTIC_CACHE_DIR="/root/laptop-cache",
              RESTIC_REPOSITORY="rest:http://laptop:not-a-password@127.0.0.1:8000/laptop/")


class Pings(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        text = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode(errors="replace")
        with open("/run/pings", "a", encoding="utf-8") as log:
            log.write(f"{self.path} {text!r}\n")
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_):
        pass


def restic(*arguments):
    subprocess.run(["/usr/local/bin/restic", "--quiet", *arguments], env=CLIENT, check=True)


def backup(path, when=None, *more):
    apart = [f"--exclude={APPS}"] if path == HOME else []
    restic("backup", "--host=laptop", *apart, *more, *([f"--time={when:%Y-%m-%d %H:%M:%S}"] if when else []), str(path))


def change():
    """New rows in the databases."""
    for file in DATABASES:
        with sqlite3.connect(file) as database:
            database.execute("PRAGMA journal_mode=WAL")
            database.execute("CREATE TABLE IF NOT EXISTS t (words TEXT)")
            database.executemany("INSERT INTO t VALUES (?)", ((os.urandom(200).hex(),) for _ in range(500)))
        database.close()


def history(stream, times):
    """Backups of both folders at these times. A file changes before each, so every backup has something that no later one has."""
    for when in times:
        (HOME / f"changing-{stream}").write_bytes(os.urandom(2_000_000))
        backup(HOME, when)
        backup(APPS, when)


def laptop():
    for file in DATABASES:
        file.parent.mkdir(parents=True)
    (HOME / "notes").mkdir()
    for n in range(200):
        (HOME / f"notes/{n}").write_text(str(n))
    change()
    restic("init")
    # One restic by itself, so that the cache is there before eight use it: several that make a new one at the same moment can fail
    # (https://github.com/restic/restic/issues/21940).
    restic("snapshots")
    now = datetime.datetime.now()
    # One a month for most of a year, then one a day for 45 days, and three today.
    times = [now - datetime.timedelta(days=d) for d in (*range(65, 366, 30), *range(1, 46))]
    times += [now - datetime.timedelta(minutes=m) for m in (3, 2, 1)]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: history(n, times[n::8]), range(8)))


def left(days, months):
    """Works out without restic's forget which backups a rule leaves: the newest of each day and month, and the oldest of all while
    there are fewer days or months than the rule asks for."""
    listed, keep = sorted(json.load(sys.stdin), key=lambda b: b["time"], reverse=True), set()
    for wanted, length in ((days, len("2026-12-24")), (months, len("2026-12"))):
        newest = {}
        for each in listed:
            newest.setdefault(each["time"][:length], each["short_id"])
        keep |= set(list(newest.values())[:wanted])
        if len(newest) < wanted:
            keep.add(listed[-1]["short_id"])
    print(" ".join(sorted(keep)))


what = sys.argv[1]
if what == "pings":
    http.server.HTTPServer(("127.0.0.1", 8001), Pings).serve_forever()
elif what == "laptop":
    laptop()
elif what == "left":
    left(int(sys.argv[2]), int(sys.argv[3]))
else:
    change()
    backup(HOME, None, *(f"--exclude={HOME}/{name}" for name in sys.argv[3:]))
