"""Guards for the weekly test restore of restic_maintenance.

    cd ansible && .venv/bin/pytest roles/restic_maintenance/tests/ -q

Contacts nothing. A stand-in for restic lists made-up backups and hands out their files, which are real SQLite databases. What the
real restic makes of the same calls is for tests/restic-maintenance/.
"""

import datetime
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "files" / "test_restore.py"
HOME, APPS = "/Users/me", "/Users/me/Library/Containers"
CHAT, HISTORY, TABS = "Library/Messages/chat.db", "Library/Application Support/Browser/History", "browser/Tabs.db"
NOW = datetime.datetime(2026, 12, 27, 10, 30, tzinfo=datetime.timezone(datetime.timedelta(hours=-6)))

STUB = r'''#!%s
import json, os, shutil, sys
root, args = os.environ["STUB_BACKUPS"], [a for a in sys.argv[1:] if a not in ("--no-cache", "--no-lock")]
assert len(sys.argv) - 1 - len(args) == 2, "it has to run without a cache and without a lock"
if args[0] == "snapshots":
    print(json.dumps(json.load(open(root + "/list.json"))))  # all of them, whatever --path says
else:
    backup, path = args[1].split(":", 1)
    if os.path.exists(f"{root}/{backup}/fail"):
        sys.exit("Fatal: pack 1234 is damaged")
    for include in (a.split("=", 1)[1] for a in args if a.startswith("--include=")):
        source = f"{root}/{backup}/files{include}"
        if os.path.exists(source):
            target = args[args.index("--target") + 1] + include
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(source, target)
''' % sys.executable


class Backups:
    """Made-up backups in a folder, and a run of the script on them."""

    def __init__(self, root):
        self.root, self.list = root, []
        self.folder = root / "restored"
        self.folder.mkdir()
        self.program = root / "restic"
        self.program.write_text(STUB)
        self.program.chmod(0o755)

    def add(self, days_old, path=HOME, databases=(CHAT, HISTORY), files=1000, changed_days_before=0.5, broken=()):
        """A backup made so many days ago, whose databases had last changed so long before it."""
        number = f"{len(self.list) + 1:064x}"
        when = NOW - datetime.timedelta(days=days_old)
        self.list.append({"id": number, "short_id": number[-8:], "time": when.isoformat().replace("-06:00", ".123456789-06:00"),
                          "paths": [path], "summary": {"total_files_processed": files}})
        (self.root / number / "files").mkdir(parents=True)
        for name in databases:
            file = self.root / number / "files" / name
            make_database(file)
            if name in broken:
                damage(file)
            self.touch(file, when - datetime.timedelta(days=changed_days_before))
        return self.root / number / "files"

    @staticmethod
    def touch(file, when):
        os.utime(file, (when.timestamp(), when.timestamp()))

    def run(self, sets=None):
        (self.root / "list.json").write_text(json.dumps(self.list))
        settings = self.root / "settings.json"
        settings.write_text(json.dumps({"sets": sets or [{"path": HOME, "keep": {"daily": 30}, "test_databases": [CHAT, HISTORY]}]}))
        done = subprocess.run([sys.executable, str(SCRIPT), "--restic", str(self.program), "--settings", str(settings), "--folder", str(self.folder)],
                              capture_output=True, text=True, check=False, env=dict(os.environ, STUB_BACKUPS=str(self.root)))
        assert done.stderr == "", done.stderr
        assert list(self.folder.iterdir()) == [], "restored files were left behind"
        return done.returncode, done.stdout


def make_database(file):
    file.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(file) as database:
        database.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, words TEXT)")
        database.execute("CREATE INDEX i ON t (words)")
        database.executemany("INSERT INTO t (words) VALUES (?)", ((f"word {n * 7919 % 5000}",) for n in range(5000)))
    database.close()


def damage(file):
    """Half-written: two pages in the middle are from another moment."""
    content = bytearray(file.read_bytes())
    middle = len(content) // 2 // 4096 * 4096
    content[middle:middle + 8192] = b"\x5a" * 8192
    file.write_bytes(content)


@pytest.fixture(name="backups")
def _backups(tmp_path):
    return Backups(tmp_path)


def test_good_backups_pass(backups):
    for days in (0, 1, 8, 27, 29, 40):
        backups.add(days)
    code, out = backups.run()
    assert code == 0, out
    assert out.count(", ok") == 4, "two databases from two backups"
    # The one a month old is the first that is 28 days older than the newest.
    assert f"an old backup: {backups.list[4]['short_id']}" in out
    assert out.endswith("Everything came back.\n")


def test_a_young_set_uses_its_oldest_backup(backups):
    for days in (0, 1, 3):
        backups.add(days)
    code, out = backups.run()
    assert code == 0, out
    assert f"an old backup: {backups.list[2]['short_id']}" in out


def test_a_single_backup_is_enough(backups):
    backups.add(0)
    code, out = backups.run()
    assert code == 0, out
    assert "an old backup" not in out


@pytest.mark.parametrize("broken, code", [(1, 0), (2, 0), (3, 1)])
def test_a_half_written_database_counts_from_the_third_in_a_row(backups, broken, code):
    for days in range(5):
        backups.add(days, broken=[HISTORY] if days < broken else [])
    got, out = backups.run()
    assert got == code, out
    assert out.count("BROKEN") == broken
    assert (f"PROBLEM: {HOME}: {HISTORY} is broken in" in out) == bool(code)
    assert "PROBLEM: {HOME}: {CHAT}" not in out


def test_a_broken_database_in_the_old_backup_is_found(backups):
    backups.add(0)
    for days in (30, 31, 32):
        backups.add(days, broken=[CHAT])
    code, out = backups.run()
    assert code == 1
    assert f"{CHAT} is broken in {backups.list[1]['short_id']}" in out


@pytest.mark.parametrize("empty", [False, True])
def test_a_missing_database_counts_at_once(backups, empty):
    newest = backups.add(0)
    backups.add(1)
    (newest / CHAT).unlink()
    if empty:
        (newest / CHAT).touch()
    code, out = backups.run()
    assert code == 1
    assert f"PROBLEM: {HOME}: {CHAT} isn't in {backups.list[0]['short_id']}" in out


def test_something_has_to_have_changed_lately(backups):
    newest = backups.add(0, changed_days_before=8)
    backups.add(1)
    code, out = backups.run()
    assert code == 1
    assert "none of the databases changed in the 7 days before" in out
    # One of them is enough.
    backups.touch(newest / CHAT, NOW - datetime.timedelta(days=6))
    assert backups.run()[0] == 0


def test_a_change_that_is_only_in_the_wal_counts(backups):
    newest = backups.add(0, changed_days_before=30)
    with sqlite3.connect(newest / CHAT) as database:
        database.execute("PRAGMA journal_mode=WAL")
        database.execute("INSERT INTO t (words) VALUES ('new')")
        database.commit()
        shutil.copy(newest / f"{CHAT}-wal", newest / "kept")
    database.close()
    shutil.move(newest / "kept", newest / f"{CHAT}-wal")
    backups.touch(newest / CHAT, NOW - datetime.timedelta(days=30))
    backups.touch(newest / f"{CHAT}-wal", NOW - datetime.timedelta(days=1))
    backups.add(1)
    code, out = backups.run()
    assert code == 0, out


@pytest.mark.parametrize("files, code", [(900, 0), (899, 1), (2000, 0)])
def test_losing_more_than_a_tenth_of_the_files_counts(backups, files, code):
    backups.add(0, files=files)
    backups.add(4, files=1)
    backups.add(6, files=1000)
    got, out = backups.run()
    assert got == code, out
    assert ("more than a tenth are gone" in out) == bool(code)


def test_seven_daily_backups_are_enough_for_the_week(backups):
    """Right after a cleanup that keeps 7 daily ones: the count is compared with the oldest of those, not with the month-old one, or a
    folder that was deleted on purpose would be a problem for weeks."""
    for days in (0, 1, 2, 3, 4, 5, 5.999):
        backups.add(days, files=500)
    backups.add(20, files=1000)
    code, out = backups.run()
    assert code == 0, out
    assert f"against 500 in {backups.list[5]['short_id']}" in out


def test_each_set_is_looked_at_by_itself(backups):
    """Another set's backups are neither compared nor restored, and a set that fails doesn't end the run."""
    backups.add(0, files=1000)
    apps = backups.add(0.1, path=APPS, databases=[TABS], files=10)
    backups.add(8, files=1000)
    backups.add(8, path=APPS, databases=[TABS], files=10)
    both = [{"path": APPS, "test_databases": [TABS]}, {"path": HOME, "test_databases": [CHAT, HISTORY]}]
    code, out = backups.run(both)
    assert code == 0, out
    (apps.parent / "fail").touch()
    code, out = backups.run(both)
    assert code == 1
    assert f"PROBLEM: {APPS}: restic restore failed (1): Fatal: pack 1234 is damaged" in out
    assert f"{HOME}, newest backup" in out and out.endswith("1 problem.\n")


def test_a_set_without_backups_is_a_problem(backups):
    backups.add(0, path=APPS, databases=[TABS])
    code, out = backups.run()
    assert code == 1
    assert f"there is no backup of {HOME}" in out
