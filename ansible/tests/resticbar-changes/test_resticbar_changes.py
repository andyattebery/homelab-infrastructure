"""scripts/resticbar-changes.py against a made-up repo, with the real role's templates and a stand-in for the app's helper.

    cd ansible
    .venv/bin/python -m pytest -q -p no:cacheprovider tests/resticbar-changes
"""
import copy
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ANSIBLE = Path(__file__).resolve().parents[2]
SECRETS = {"tail-made-up.example.net": "the tailnet", "secret-folder-7": "the folder's name", "made-up-secret": "a key"}

PLAYBOOK = """
- name: Configure macbook-pro-01
  hosts: macbook-pro-01
  vars:
    mac_backup_repository: "rest:http://alex:{{ rest_password }}@backup-01.{{ tailscale_tailnet }}/"
  tasks:
    - name: Another entry
      ansible.builtin.debug:
    - name: Configure resticbar
      ansible.builtin.import_role:
        name: resticbar
      vars:
        resticbar_scheduled: true
        resticbar_install_dir: "%s"
        resticbar_repository: "{{ mac_backup_repository }}"
        resticbar_password: "{{ restic_password }}"
        resticbar_healthchecks_api_key: "{{ healthchecks_key }}"
        resticbar_pushover_user_key: "{{ pushover_user_key }}"
"""

VARS = """
healthchecks_key: "{{ vault_healthchecks_key }}"
pushover_user_key: "{{ vault_pushover_user_key }}"
tailscale_tailnet: "{{ vault_tailnet }}"
vault_healthchecks_key: made-up-secret-1
vault_pushover_user_key: made-up-secret-2
vault_tailnet: tail-made-up.example.net
"""

HOST_VARS = """
restic_password: "{{ vault_restic_password }}"
rest_password: made-up-secret-3
restic_excluded_folder: "{{ vault_folder }}"
resticbar_grafana_token: "{{ vault_grafana_token }}"
resticbar_pushover_token: made-up-secret-4
vault_restic_password: made-up-secret-5
vault_folder: secret-folder-7
vault_grafana_token: made-up-secret-6
"""

VALUES = """---
# A line about the file.

# What is left out.
mac_backup_excludes:
  - Library/Caches
  # Why these two are left out.
  - Library/Logs
  - "{{ restic_excluded_folder }}"
  # Why this one is.
  - Library/Biome
  - Library/Containers/*/Data/tmp/*

resticbar_exclude_files:
  - name: excludes
    patterns: "{{ mac_backup_excludes }}"
  # What has a backup of its own.
  - name: excludes-separate
    patterns:
      - Library/Containers

resticbar_sets:
  - name: home
    title: Home
    paths: ["~"]
    exclude_files: [excludes, excludes-separate]
    schedule:
      - minute: 0
  - name: containers
    title: Containers
    paths: ["~/Library/Containers"]
    exclude_files: [excludes]
    schedule:
      - hour: 12
        minute: 30

# The server's checks.
resticbar_healthchecks_url: "https://healthchecks.{{ tailscale_tailnet }}"
resticbar_healthchecks_checks:
  - "{{ inventory_hostname }}-cleanup"
  - "{{ inventory_hostname }}-test"

# The alert.
resticbar_grafana_url: "https://grafana.{{ tailscale_tailnet }}"
resticbar_grafana_matchers:
  - name: __alert_rule_uid__
    value: stale
    isRegex: false
    isEqual: true
"""


class Mac:
    """The made-up repo, home folder and app."""

    def __init__(self, tmp):
        self.home, self.repo = tmp / "home", tmp / "repo/ansible"
        self.support = self.home / "Library/Application Support/ResticBar"
        self.support.mkdir(parents=True)
        for folder in ["scripts", "roles", "host_vars/macbook-pro-01", "group_vars/all", "files/docker-01/grafana/provisioning/alerting"]:
            (self.repo / folder).mkdir(parents=True)
        shutil.copytree(ANSIBLE / "roles/resticbar", self.repo / "roles/resticbar", ignore=shutil.ignore_patterns("tests"))
        shutil.copy(ANSIBLE / "scripts/resticbar-changes.py", self.repo / "scripts")
        self.values = self.repo / "host_vars/macbook-pro-01/resticbar.yaml"
        helper = tmp / "Applications/ResticBar.app/Contents/MacOS/resticbar-helper"
        helper.parent.mkdir(parents=True)
        self.answer = tmp / "answer"
        helper.write_text(f'#!/bin/bash\n[ "$*" = "settings changes" ] || exit 64\ncat "{self.answer}"\n')
        helper.chmod(0o755)
        for name, text in {"playbook-macbook-pro-01.yaml": PLAYBOOK % (tmp / "Applications"), "group_vars/all/vars.yaml": VARS, "host_vars/macbook-pro-01/vars.yaml": HOST_VARS,
                           "host_vars/macbook-pro-01/resticbar.yaml": VALUES, "inventory.ini": "macbook-pro-01\n", "ansible.cfg": "[defaults]\ninventory = inventory.ini\n",
                           "group_vars/all/vault.yaml.tpl": 'vault_healthchecks_key: {{ op://Home Lab/Healthchecks/api keys/read only }}\n',
                           "host_vars/macbook-pro-01/vault.yaml.tpl": 'vault_grafana_token: "{{ op://Home Lab/Grafana/tokens/resticbar }}"\n',
                           "playbook-backup-01.yaml": "sets:\n          - path: /Users/alex\n",
                           "files/docker-01/grafana/provisioning/alerting/rules-backup.yaml": 'or x{hostname="macbook-pro-01", paths="/Users/alex"}\n'}.items():
            (self.repo / name).write_text(text)
        self.env = {**os.environ, "HOME": str(self.home), "ANSIBLE_HOME": str(tmp / "ansible-home"), "ANSIBLE_CONFIG": str(self.repo / "ansible.cfg"),
                    "PYTHONDONTWRITEBYTECODE": "1"}
        self.env.pop("ANSIBLE_VAULT_PASSWORD_FILE", None)
        self.install()

    def rendered(self):
        """What a run of the playbook hands the app now: the settings and the lists."""
        code = ("import importlib.util,json,sys\ns=importlib.util.spec_from_file_location('c',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\n"
                "r=m.Repo(sys.argv[2]);print(json.dumps([r.settings(),r.lists()]))")
        out = subprocess.run([sys.executable, "-c", code, str(self.repo / "scripts/resticbar-changes.py"), str(self.home)], capture_output=True, text=True, env=self.env, cwd=self.repo)
        assert out.returncode == 0, out.stderr[-2000:]
        return json.loads(out.stdout.splitlines()[-1])

    def install(self):
        """A run of the playbook."""
        self.installer, lists = self.rendered()
        self.now = copy.deepcopy(self.installer)
        self.lists = {self.support / name: lines for name, lines in lists.items()}
        for file, lines in self.lists.items():
            file.write_text("# Written by Ansible.\n" + "".join(line + "\n" for line in lines))
        self.keys = []
        self.tell()

    def tell(self):
        """What the app would answer."""
        settings = {k: {n: v[k] for n, v in (("installer", self.installer), ("now", self.now)) if k in v} for k in {*self.installer, *self.now} if self.installer.get(k) != self.now.get(k)}
        lists = {}
        for file in {Path(f) for s in self.now["sets"] for f in s["excludeFiles"]}:
            now, was = [x for x in file.read_text().splitlines() if x and not x.startswith("#")], self.lists.get(file, [])
            if now != was:
                lists[file.name] = {"added": [x for x in now if x not in was], "removed": [x for x in was if x not in now]}
        nothing = not settings and not lists and not self.keys
        self.answer.write_text("no changes\n" if nothing else json.dumps({"settings": settings, "lists": lists, "keys": self.keys, "saved": self.now}))

    def edit(self, name, removing=(), adding=()):
        """The sheet "Excluded": entries as the app has them, with the made-up home folder for ~."""
        def full(line):
            return str(self.home) + line[1:] if line.startswith("~") else line
        file = self.support / name
        lines = [x for x in (file.read_text().splitlines() if file.exists() else []) if x not in map(full, removing)]
        file.write_text("".join(x + "\n" for x in lines + [full(a) for a in adding]))

    def run(self, *arguments, code=0):
        self.tell()
        out = subprocess.run([sys.executable, "scripts/resticbar-changes.py", *arguments], capture_output=True, text=True, env=self.env, cwd=self.repo)
        text = self.values.read_text()
        assert out.returncode == code, out.stdout + out.stderr[-3000:]
        for secret, what in SECRETS.items():
            assert secret not in out.stdout + out.stderr, f"{what} is on the screen"
            assert secret not in text, f"{what} is in the file"
        yaml.safe_load(text)
        return out.stdout, text

    def lines(self):
        """The lines that came and went in the file since the start."""
        was, now = VALUES.splitlines(), self.values.read_text().splitlines()
        return [x for x in was if x not in now], [x for x in now if x not in was]


@pytest.fixture
def mac(tmp_path):
    return Mac(tmp_path)


SAME = "The next run changes nothing in ResticBar."
NOTHING = "no changes. What the repo says since the last playbook run comes into ResticBar with the next one.\n"


def test_nothing_changed(mac):
    out, text = mac.run()
    assert out == NOTHING and text == VALUES


def test_single_values(mac):
    mac.now.update(pauseChoicesDays=[1, 2, 7], openAtLogin=False, repository={"host": "other-mac", "lockWaitMinutes": 240})
    out, _ = mac.run()
    assert SAME in out
    assert mac.lines() == ([], ["# Added in ResticBar's settings window.", "resticbar_open_at_login: false", "resticbar_pause_choices_days:", "  - 1", "  - 2", "  - 7",
                               "resticbar_host: other-mac", "resticbar_lock_wait_minutes: 240"])
    # A second time, before the playbook ran: the app still has the old record.
    again, text = mac.run()
    assert "Nothing to write" in again and SAME in again
    mac.install()
    assert mac.run() == (NOTHING, text)
    # And back again.
    mac.now.update(pauseChoicesDays=[1, 3, 7], openAtLogin=True, repository={"host": "macbook-pro-01", "lockWaitMinutes": 360})
    out, text = mac.run()
    assert SAME in out and 'resticbar_host: "{{ inventory_hostname }}"' in text and text.count("# Added in") == 1


def test_a_set_is_changed_added_and_removed(mac):
    home, containers = mac.now["sets"]
    home.update(title="Everything: all", schedule=[{"minute": 5, "hour": h} for h in (1, 13)], skipCloudOnlyFiles=False, paths=["~", "~/secret-folder-7/x"])
    mac.now["sets"] = [home, {**containers, "name": "music", "title": "Music", "paths": ["~/Music"], "excludeFiles": [str(mac.support / "excluded-music")]}]
    mac.edit("excluded-music", adding=["~/Music/tmp"])
    out, text = mac.run()
    assert SAME in out
    read = yaml.safe_load(text)
    assert read["resticbar_sets"] == [
        {"name": "home", "title": "Everything: all", "paths": ["~", "~/{{ restic_excluded_folder }}/x"], "exclude_files": ["excludes", "excludes-separate"], "skip_cloud_only_files": False,
         "schedule": [{"minute": 5, "hour": 1}, {"minute": 5, "hour": 13}]},
        {"name": "music", "title": "Music", "paths": ["~/Music"], "exclude_files": ["excluded-music"], "schedule": [{"minute": 30, "hour": 12}]}]
    assert read["resticbar_exclude_files"][2] == {"name": "excluded-music", "patterns": ["Music/tmp"]}
    assert "- Music/tmp" in out.split("Would be public")[1] and "title: Music" in out.split("Would be public")[1]
    assert "playbook-backup-01.yaml:2" in out and "rules-backup.yaml:1" in out
    mac.install()
    assert mac.run()[0] == NOTHING


def test_an_added_set_with_an_empty_list(mac):
    mac.now["sets"].append({**mac.now["sets"][1], "name": "music", "title": "Music", "paths": ["~/Music"], "excludeFiles": [str(mac.support / "excluded-music")]})
    mac.edit("excluded-music")
    out, text = mac.run()
    assert SAME in out and yaml.safe_load(text)["resticbar_exclude_files"][2] == {"name": "excluded-music", "patterns": []}


def test_a_set_gets_a_list_of_its_own(mac):
    mac.now["sets"][1]["excludeFiles"].append(str(mac.support / "excluded-containers"))
    mac.edit("excluded-containers", adding=["~/Library/Containers/com.example.big"])
    out, text = mac.run()
    read = yaml.safe_load(text)
    assert SAME in out and read["resticbar_sets"][1]["exclude_files"] == ["excludes", "excluded-containers"]
    assert read["resticbar_exclude_files"][2] == {"name": "excluded-containers", "patterns": ["Library/Containers/com.example.big"]}
    assert "- Library/Containers/com.example.big" in out.split("Would be public")[1]
    mac.install()
    assert mac.run()[0] == NOTHING


def test_a_title_is_nobody_elses_business(mac):
    mac.now["sets"][0]["title"] = "All"
    out, _ = mac.run()
    assert mac.lines() == (["    title: Home"], ["    title: All"])
    assert "playbook-backup-01" not in out


def test_entries_of_the_lists(mac):
    mac.edit("excludes", removing=["~/Library/Biome", "~/secret-folder-7"], adding=["~/Library/New one", "node_modules", "~/secret-folder-7/part", "~/a: b #c"])
    mac.edit("excludes-separate", adding=["~/Library/Mail"])
    out, text = mac.run()
    assert SAME in out
    assert mac.lines() == (['  - "{{ restic_excluded_folder }}"', "  - Library/Biome"],
                           ["  # Added in ResticBar's settings window.", "  - Library/New one", '  - "**/node_modules"', '  - "{{ restic_excluded_folder }}/part"', '  - "a: b #c"',
                            "      # Added in ResticBar's settings window.", "      - Library/Mail"])
    # The comments and what is below them stay where they are.
    assert text.index("# Why these two") < text.index("Library/Logs") < text.index("# Why this one is.") < text.index("Library/Containers/*/Data/tmp/*") < text.index("Library/New one")
    # Once more, before the playbook ran.
    again, same = mac.run()
    assert same == text and "Nothing to write" in again and SAME in again
    mac.install()
    mac.edit("excludes", adding=["~/later"])
    out, text = mac.run()
    assert SAME in out and text.count("  # Added in ResticBar's settings window.\n  - Library/New one") == 1 and '#c"\n  - later\n' in text


def test_a_comment_without_its_entry_is_said(mac):
    mac.edit("excludes", removing=["~/Library/Biome", "~/Library/Containers/*/Data/tmp/*"])
    out, _ = mac.run()
    assert "The comment above an entry that went is still there: # Why this one is." in out and SAME in out


def test_an_entry_that_the_role_can_not_say(mac):
    mac.edit("excludes", adding=["/opt/x", "/opt/tail-made-up.example.net", "~/{{ x }}", "~/fine"])
    out, text = mac.run(code=1)
    assert "/opt/x: it is outside the home folder" in out and "Ansible would replace" in out
    assert "  - fine\n" in text and "/opt/x" not in text
    assert "The next run would change in ResticBar: the list excludes." in out


def test_services(mac):
    del mac.now["pushover"], mac.now["grafana"]
    mac.now["healthchecks"] = {"url": "https://checks.tail-made-up.example.net", "checks": ["macbook-pro-01-cleanup", "new-one"]}
    out, text = mac.run()
    read = yaml.safe_load(text)
    assert SAME in out and read["resticbar_services_off"] == ["grafana", "pushover"]
    assert "can't be switched on again in the window alone" in out and out.rstrip().count("grafana, pushover") == 1
    assert read["resticbar_healthchecks_url"] == "https://checks.{{ tailscale_tailnet }}" and read["resticbar_healthchecks_checks"] == ["{{ inventory_hostname }}-cleanup", "new-one"]
    assert "resticbar_grafana_url" in text and "# The alert." in text
    mac.install()
    mac.now["pushover"] = True
    mac.now["grafana"] = {"url": "https://grafana.tail-made-up.example.net", "silenceMarginMinutes": 60,
                          "matchers": [{"name": "__alert_rule_uid__", "value": "stale", "isRegex": False, "isEqual": True}]}
    out, text = mac.run()
    assert SAME in out and "resticbar_services_off" not in text and "resticbar_grafana_silence_margin_minutes: 60" in text


def test_only_what_differs_is_written(mac):
    mac.now["grafana"]["url"] = "https://other.example.com"
    out, _ = mac.run()
    assert SAME in out
    assert mac.lines() == (['resticbar_grafana_url: "https://grafana.{{ tailscale_tailnet }}"'], ["resticbar_grafana_url: https://other.example.com"])


def test_what_changed_in_the_repo_too_stays(mac):
    mac.now["openAtLogin"] = False
    mac.now["sets"][0]["title"] = "All"
    mac.edit("excludes", adding=["~/mine"], removing=["~/Library/Logs"])
    text = VALUES.replace("title: Containers", "title: Other").replace("  - Library/Biome\n", "  - Library/Biome\n  - Library/Elsewhere\n")
    mac.values.write_text(text)
    out, after = mac.run()
    assert "title: All" in after and "title: Other" in after and "- mine" in after and "- Library/Elsewhere" in after and "Library/Logs" not in after
    # What is new in the repo comes into the app with the next run.
    assert "The next run would change in ResticBar: sets, the list excludes." in out


def test_the_same_value_changed_in_both(mac):
    mac.now["openAtLogin"] = False
    mac.now["sets"][0]["title"] = "All"
    mac.now["repository"]["lockWaitMinutes"] = 60
    text = VALUES.replace("title: Home", "title: Other") + "\nresticbar_lock_wait_minutes: 30\n"
    mac.values.write_text(text)
    out, after = mac.run(code=1)
    assert after == text + "\n# Added in ResticBar's settings window.\nresticbar_open_at_login: false\n"
    assert "sets: it was changed here and in the window since the last playbook run." in out and "repository: it was changed" in out
    assert "Run the playbook" not in out and "would put the repo's value over the window's" in out


def test_a_second_change_before_the_playbook_ran(mac):
    mac.now["sets"][0]["title"] = "All"
    mac.edit("excludes", adding=["~/one"])
    assert SAME in mac.run()[0]
    mac.now["sets"][0]["schedule"] = [{"minute": 9}]
    mac.now["sets"][1]["paths"] = ["~/Library/Containers", "~/Music"]
    mac.edit("excludes", adding=["~/two"], removing=["~/Library/Logs"])
    out, text = mac.run()
    assert SAME in out and "title: All" in text and "minute: 9" in text and "~/Music" in text and "- two" in text and "Library/Logs" not in text
    # Taken back in the window: nobody can tell that from an entry of the repo's own.
    mac.edit("excludes", removing=["~/one"])
    out, text = mac.run()
    assert "- one" in text and "change in ResticBar: the list excludes." in out and "take it out of the repo by hand" in out


def test_a_set_that_the_repo_has_changed_or_added(mac):
    del mac.now["sets"][1]
    text = VALUES.replace("title: Containers", "title: Other")
    mac.values.write_text(text)
    out, after = mac.run(code=1)
    assert after == text and "sets: it was changed here and in the window" in out
    mac.values.write_text(VALUES.replace("  - name: containers\n", '  - name: extra\n    title: Extra\n    paths: ["~/Extra"]\n    schedule:\n      - minute: 1\n  - name: containers\n'))
    _, after = mac.run()
    assert [x["name"] for x in yaml.safe_load(after)["resticbar_sets"]] == ["home", "extra"]


def test_the_only_entry_of_a_list(mac):
    mac.edit("excludes-separate", removing=["~/Library/Containers"])
    out, text = mac.run()
    assert SAME in out and yaml.safe_load(text)["resticbar_exclude_files"][1] == {"name": "excludes-separate", "patterns": []}
    mac.install()
    mac.edit("excludes-separate", adding=["~/Library/Mail"])
    out, text = mac.run()
    assert SAME in out and yaml.safe_load(text)["resticbar_exclude_files"][1]["patterns"] == ["Library/Mail"]
    # The list that is a variable of its own, all of it.
    mac.edit("excludes", removing=["~/Library/Caches", "~/Library/Logs", "~/secret-folder-7", "~/Library/Biome", "~/Library/Containers/*/Data/tmp/*"])
    out, text = mac.run()
    assert SAME in out and yaml.safe_load(text)["mac_backup_excludes"] == []
    mac.install()
    mac.edit("excludes", adding=["~/back"])
    out, text = mac.run()
    assert SAME in out and yaml.safe_load(text)["mac_backup_excludes"] == ["back"]


def test_every_new_name_is_listed(mac):
    names = ["1Password Export", "2025 Taxes", "3D Objects/private", "Private Stuff", "true-crime", "2025"]
    mac.edit("excludes", adding=[f"~/{n}" for n in names])
    mac.now["sets"][0]["title"] = "2026 Backups"
    mac.now["pauseChoicesDays"] = [5]
    out, _ = mac.run()
    listed = out.split("Would be public")[1]
    assert all(n in listed for n in [*names, "2026 Backups"]) and "- 5" not in listed.splitlines()


def test_keys_go_into_1password(mac):
    mac.keys = ["grafana-token", "healthchecks-key"]
    out, text = mac.run()
    assert text == VALUES
    assert "grafana-token: op://Home Lab/Grafana/tokens/resticbar" in out and "healthchecks-key: op://Home Lab/Healthchecks/api keys/read only" in out
    assert "The next run would change in ResticBar: the key grafana-token, the key healthchecks-key." in out


def test_dry_run(mac):
    mac.now["openAtLogin"] = False
    out, text = mac.run("--dry-run")
    assert text == VALUES and "+resticbar_open_at_login: false" in out and "Not written: --dry-run." in out


def test_no_start_times(mac):
    playbook = mac.repo / "playbook-macbook-pro-01.yaml"
    playbook.write_text(playbook.read_text().replace("resticbar_scheduled: true", "resticbar_scheduled: false"))
    mac.install()
    mac.now["sets"][0]["title"] = "All"
    out, text = mac.run(code=1)
    assert text == VALUES and "no start times at the moment" in out


def test_the_real_file_is_read():
    """Each list of the real file is one that the script can change: an entry on each line."""
    spec = importlib.util.spec_from_file_location("changes", ANSIBLE / "scripts/resticbar-changes.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    values = script.VALUES.read_text()
    text = script.Text(values, lambda v: v)
    for name in [f["name"] for f in yaml.safe_load(values)["resticbar_exclude_files"]]:
        text.change_patterns(name, [], ["made-up"])
    assert str(text).count("- made-up\n") == len(yaml.safe_load(values)["resticbar_exclude_files"])
    assert len(yaml.safe_load(str(text))["mac_backup_excludes"]) == len(yaml.safe_load(values)["mac_backup_excludes"]) + 1
