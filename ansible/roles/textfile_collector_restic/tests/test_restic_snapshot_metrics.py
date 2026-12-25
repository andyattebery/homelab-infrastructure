"""Guards for the collector script behind textfile_collector_restic.

    cd ansible && .venv/bin/pytest roles/textfile_collector_restic/tests/ -q

Contacts nothing. The command it is given is `cat` with a list of backups, in the form that `restic snapshots --json` has at 0.20.0.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "files" / "restic_snapshot_metrics.py"
METRICS = ["timestamp_seconds", "duration_seconds", "stored_bytes", "new_files", "changed_files", "files", "size_bytes"]


def backup(number, paths=("/Users/me",), time="2026-12-24T00:00:07.322530123-06:00", **changes):
    summary = {"backup_start": time, "backup_end": "2026-12-24T00:03:27.067142216-06:00", "files_new": 4188, "files_changed": 11050, "files_unmodified": 666261,
               "dirs_new": 1, "data_added": 708000000, "data_added_packed": 306026878, "total_files_processed": 681499, "total_bytes_processed": 125912616940}
    return {"time": time, "paths": list(paths), "hostname": "laptop", "id": f"{number:064x}", "short_id": f"{number:08x}", "summary": summary, **changes}


def run(*command):
    done = subprocess.run([sys.executable, str(SCRIPT), *command], capture_output=True, text=True, check=False)
    found = {}
    for line in done.stdout.splitlines():
        if not line.startswith("#"):
            name, labels, value = re.fullmatch(r"restic_snapshot_(\w+)\{(.*)\} (\S+)", line).groups()
            found[name, labels] = float(value)
    return done, found


def listed(tmp_path, *backups):
    (tmp_path / "list.json").write_text(json.dumps(backups))
    return run("cat", str(tmp_path / "list.json"))


def test_each_number_is_restics(tmp_path):
    done, found = listed(tmp_path, backup(1))
    assert done.returncode == 0, done.stderr
    labels = 'id="00000001",hostname="laptop",paths="/Users/me"'
    # 2026-12-24 00:00:07 -06:00 is 06:00:07 UTC, and it ended 199.744612 seconds later.
    assert round(found.pop(("timestamp_seconds", labels)), 3) == 1798092007.323
    assert round(found.pop(("duration_seconds", labels)), 3) == 199.745
    assert found == {("stored_bytes", labels): 306026878, ("new_files", labels): 4188, ("changed_files", labels): 11050, ("files", labels): 681499,
                     ("size_bytes", labels): 125912616940}


def test_sets_are_told_apart_by_their_paths(tmp_path):
    _, found = listed(tmp_path, backup(1), backup(2, ["/Users/me/Library/Containers"]), backup(3, ["/a", "/b"]))
    assert len(found) == 3 * len(METRICS)
    assert {labels.split("paths=")[1] for _, labels in found} == {'"/Users/me"', '"/Users/me/Library/Containers"', '"/a,/b"'}


def test_a_path_cannot_break_the_file(tmp_path):
    _, found = listed(tmp_path, backup(1, ['/a "b" \\ c\nd']))
    assert {labels.split("paths=")[1] for _, labels in found} == {r'"/a \"b\" \\ c\nd"'}


def test_a_backup_of_an_old_restic_has_only_its_time(tmp_path):
    old = backup(1)
    del old["summary"]
    _, found = listed(tmp_path, old, backup(2))
    assert [name for name, labels in found if "00000001" in labels] == ["timestamp_seconds"]
    assert len(found) == 1 + len(METRICS)


def test_help_and_type_come_once_each(tmp_path):
    done, _ = listed(tmp_path, backup(1), backup(2))
    for name in METRICS:
        assert len(re.findall(rf"^# HELP restic_snapshot_{name} \S", done.stdout, re.M)) == 1
        assert len(re.findall(rf"^# TYPE restic_snapshot_{name} gauge$", done.stdout, re.M)) == 1


def test_an_empty_repository_is_no_error(tmp_path):
    for empty in ("[]", "null"):
        (tmp_path / "list.json").write_text(empty)
        done, found = run("cat", str(tmp_path / "list.json"))
        assert (done.returncode, found) == (0, {}), done.stderr


def test_a_command_that_fails_gives_no_numbers(tmp_path):
    (tmp_path / "list.json").write_text(json.dumps([backup(1)]))
    done, _ = run("sh", "-c", f"cat {tmp_path}/list.json; echo 'Fatal: wrong password or no key found' >&2; exit 12")
    assert done.returncode == 1 and done.stdout == ""
    assert "failed (12): Fatal: wrong password or no key found" in done.stderr
    done, _ = run("echo", "not json")
    assert done.returncode == 1 and done.stdout == ""
