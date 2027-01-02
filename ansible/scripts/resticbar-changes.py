"""Writes what was changed in ResticBar's settings window into this repo, so that the next playbook run keeps it.

It asks the installed app what differs from what the last run handed it (`resticbar-helper settings changes`), and puts each change into
host_vars/macbook-pro-01/resticbar.yaml, line by line: comments and the order stay. The same changes give the same file. Then it
renders the role's own templates with the new values, and says whether the next run would still change anything in the app.

The repo can have changes of its own since the last run, also ones that this script wrote. They stay: a backup's title and its schedule are
looked at one by one, and so is each entry of a list.

What it can't carry over it names and leaves alone, and then it exits with 1:
  - a value that differs in all three: in the app, in the repo, and in what the last run handed over;
  - a value the role has no way to say;
  - a password or a key. Those come from 1Password, and it names the item. That alone is no reason for a 1;
  - a backup's ping URL. The playbook has those (resticbar_ping_urls), since whoever knows one can report to its check, and this repo is
    public. It says whose was changed and never shows one. That alone is no reason for a 1 either.

It runs no playbook and commits nothing. It prints no secret: a value from the vault, such as the tailnet's name, is written and shown as
the variable that holds it.

Run it on the Mac, from ansible/:
    .venv/bin/python scripts/resticbar-changes.py [--dry-run]
"""
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml
from ansible import constants as C
from ansible.inventory.manager import InventoryManager
from ansible.parsing.dataloader import DataLoader
from ansible.parsing.vault import get_file_vault_secret
from ansible.plugins.loader import init_plugin_loader
from ansible.template import Templar, trust_as_template
from ansible.vars.manager import VariableManager

ROOT = Path(__file__).resolve().parent.parent
HOST = "macbook-pro-01"
PLAYBOOK = ROOT / "playbook-macbook-pro-01.yaml"
ENTRY = "Configure resticbar"
VALUES = ROOT / "host_vars" / HOST / "resticbar.yaml"
ROLE = ROOT / "roles/resticbar"
ADDED = "# Added in ResticBar's settings window."
# Written as the variable wherever their value stands in one of the app's. The first two and the last are secret, and this repo is public.
VARIABLES = ["restic_excluded_folder", "tailscale_tailnet", "domain_name", "inventory_hostname"]
# The variable that holds what the app has in its keychain, and what else in this repo knows a backup by its folder or its host.
SECRETS = {"repository": "resticbar_repository", "password": "resticbar_password", "pushover-token": "resticbar_pushover_token",
           "pushover-user": "resticbar_pushover_user_key"}
OTHERS = {"playbook-backup-01.yaml": r"^\s+- path: ", PLAYBOOK.name: r"^\s+resticbar_ping_urls:",
          "files/docker-01/grafana/provisioning/alerting/rules-backup.yaml": r'paths="'}


class CannotSay(Exception):
    """The role has no way to say this value."""


# ---------- what the repo says ----------

class Repo:
    def __init__(self, home):
        init_plugin_loader()
        self.loader = DataLoader()
        self.loader.set_basedir(str(ROOT))
        if C.DEFAULT_VAULT_PASSWORD_FILE:
            secret = get_file_vault_secret(filename=C.DEFAULT_VAULT_PASSWORD_FILE, vault_id="default", loader=self.loader)
            secret.load()
            self.loader.set_vault_secrets([("default", secret)])
        inventory = InventoryManager(loader=self.loader, sources=C.DEFAULT_HOST_LIST)
        play = next(p for p in self.read(PLAYBOOK) if p.get("hosts") == HOST)
        entry = next(t for t in play["tasks"] if t.get("name") == ENTRY)
        host = VariableManager(loader=self.loader, inventory=inventory).get_vars(host=inventory.get_host(HOST), include_hostvars=False)
        # From the weakest to the strongest: the role's defaults, the host's, the play's, the role's own, its entry's.
        self.raw = {**self.read(ROLE / "defaults/main.yaml"), **host, **play.get("vars", {}), **self.read(ROLE / "vars/main.yaml"), **entry["vars"],
                    "ansible_facts": {"user_dir": home}}

    def read(self, path):
        return self.loader.load_from_file(str(path), trusted_as_template=True)

    def with_values(self, text):
        """The same with another text in the place of VALUES."""
        other = object.__new__(Repo)
        other.loader = self.loader
        mine = yaml.safe_load(VALUES.read_text())
        other.raw = {k: v for k, v in self.raw.items() if k not in mine}
        defaults = self.read(ROLE / "defaults/main.yaml")
        other.raw.update({k: defaults[k] for k in mine if k in defaults})
        other.raw.update(self.loader.load(trust_as_template(text), file_name=str(VALUES)))
        return other

    def value(self, template, **more):
        return plain(Templar(loader=self.loader, variables={**self.raw, **more}).template(trust_as_template(template)))

    def settings(self):
        text = self.value("{{ lookup('ansible.builtin.template', '%s') }}" % (ROLE / "templates/settings.json.j2"))
        return text if isinstance(text, dict) else json.loads(text)

    def lists(self):
        """The lines of each list as the role writes them."""
        return {name: entries(self.value("{{ lookup('ansible.builtin.template', '%s') }}" % (ROLE / "templates/excludes.j2"), item=name))
                for name in self.value("{{ resticbar_exclude_files | map(attribute='name') | list }}")}


def plain(value):
    """Without Ansible's tags on it."""
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return str(value) if isinstance(value, str) else value


def entries(text):
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


# ---------- what the app says ----------

def without_ping_urls(changes):
    """Takes the ping URLs out of everything the app said, and returns the backups whose URL was changed in the window, by name. The repo's
    side has none: a run looks their checks up in Healthchecks, nobody does here, and the role's template leaves out what isn't known."""
    def take(sets):
        return {one["name"]: one.pop("pingURL", None) for one in sets or []}
    take(changes["saved"]["sets"])
    sets = changes["settings"].get("sets", {})
    was, now = take(sets.get("installer")), take(sets.get("now"))
    return [name for name, url in now.items() if url != was.get(name)]


# ---------- from the app's words to the repo's ----------

class Words:
    def __init__(self, repo, home):
        self.home = home
        self.known = []
        for name in VARIABLES:
            value = repo.value("{{ %s | default('') }}" % name)
            if value:
                self.known.append((value, name))

    def say(self, value):
        """A text as it stands in the repo: with the variables back in it."""
        if any(mark in value for mark in ("{{", "{%", "{#")):
            raise CannotSay("it has a mark in it that Ansible would replace")
        for text, name in self.known:
            value = value.replace(text, "{{ %s }}" % name)
        return value

    def pattern(self, line):
        """An entry of a list. The role puts the home folder in front of each."""
        if line.startswith(self.home + "/"):
            return self.say(line[len(self.home) + 1:])
        if line.startswith("/") or line.startswith("~"):
            raise CannotSay("it is outside the home folder, and the role's lists are below it")
        return self.say("**/" + line)

    def means(self, line):
        """The line that the role would write for an entry: a name that counts wherever it is gets the home folder in front."""
        return line if line.startswith("/") else f"{self.home}/**/{line}"


def scalar(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if not value.isprintable():
        return json.dumps(value)
    if "{{" not in value and re.fullmatch(r"[^\s#&*!|>'\"%@`,\[\]{}?:~-]([^#:\n]|:(?=\S)|(?<=\S)#)*", value) and value == value.strip():
        try:
            if yaml.safe_load(value) == value:
                return value
        except yaml.YAMLError:
            pass
    return json.dumps(value, ensure_ascii=False)


def block(key, value, indent=0):
    """A variable as the repo writes one: short lists of plain values on one line inside others, everything else line by line."""
    pad = "  " * indent
    if isinstance(value, list) and value and (indent == 0 or isinstance(value[0], dict)):
        lines = [f"{pad}{key}:"]
        for item in value:
            if isinstance(item, dict):
                inner = [line for k, v in item.items() for line in block(k, v, indent + 2)]
                lines += [f"{pad}  - {inner[0].strip()}"] + inner[1:]
            else:
                lines.append(f"{pad}  - {scalar(item)}")
        return lines
    if isinstance(value, list):
        return [f"{pad}{key}: [{', '.join(scalar(v) for v in value)}]"]
    return [f"{pad}{key}: {scalar(value)}"]


# ---------- the file, line by line ----------

class Text:
    """VALUES while it is changed. `value` renders what stands on a line."""

    def __init__(self, text, value):
        self.lines = text.splitlines()
        self.value = value
        self.orphans = []

    def span(self, key):
        """The first line of a variable and the one after its last, without the comments that belong to what follows."""
        start = next((i for i, line in enumerate(self.lines) if re.match(rf"{key}:", line)), None)
        if start is None:
            return None
        end = next((i for i in range(start + 1, len(self.lines)) if re.match(r"[A-Za-z_]", self.lines[i])), len(self.lines))
        while end > start + 1 and re.match(r"(#|\s*$)", self.lines[end - 1]):
            end -= 1
        return start, end

    def put(self, key, value):
        """Writes a variable whole, in its place or at the end."""
        new, span = block(key, value), self.span(key)
        if span:
            self.lines[span[0]:span[1]] = new
        else:
            if ADDED not in self.lines:
                self.lines += ["", ADDED]
            self.lines += new

    def drop(self, key):
        if span := self.span(key):
            del self.lines[span[0]:span[1]]

    def change_list(self, start, end, removed, added):
        """Takes lines out of a list of plain values and puts others at its end. `start` and `end` are the list's lines."""
        items = [i for i in range(start, end) if re.match(r"\s*- ", self.lines[i])]
        pad = re.match(r"\s*", self.lines[items[0]]).group() if items else "  "
        found = {i: self.value(str(yaml.safe_load(self.lines[i].strip()[2:]))) for i in items}
        gone = [i for i in items if found[i] in removed]
        missing = [r for r in removed if r not in found.values()]
        if missing:
            raise CannotSay("an entry that was taken off isn't on a line of its own in the repo")
        last = items[-1] if items else start - 1
        if added:
            note = [] if any(line.strip() == ADDED for line in self.lines[start:end]) else [pad + ADDED]
            self.lines[last + 1:last + 1] = note + [f"{pad}- {scalar(a)}" for a in added]
        for i in reversed(gone):
            above, below = self.lines[i - 1].strip(), self.lines[i + 1].strip() if i + 1 < len(self.lines) else ""
            if above.startswith("#") and not below.startswith("- "):
                self.orphans.append(above)
            del self.lines[i]
        if gone and len(gone) == len(items) and not added:
            # A name without anything below it is no list.
            self.lines[start - 1] += " []"

    def change_patterns(self, name, removed, added):
        """One of the lists in resticbar_exclude_files, or the variable that it takes whole."""
        span = self.span("resticbar_exclude_files")
        first = next((i for i in range(*span) if re.match(rf"\s+- name: {re.escape(name)}\s*$", self.lines[i])), None) if span else None
        if first is None:
            raise CannotSay("the repo has no list of this name")
        end = next((i for i in range(first + 1, span[1]) if re.match(r"  (- |#)", self.lines[i])), span[1])
        at = next(i for i in range(first, end) if re.match(r"\s+patterns:", self.lines[i]))
        rest = self.lines[at].split("patterns:", 1)[1].strip()
        if whole := re.fullmatch(r'"\{\{ (\w+) \}\}"', rest):
            other = self.span(whole.group(1))
            if other is None:
                raise CannotSay(f"its entries are in {whole.group(1)}, which isn't in this file")
            if self.lines[other[0]].strip().endswith("[]") and added:
                self.lines[other[0]] = f"{whole.group(1)}:"
            return self.change_list(other[0] + 1, other[1], removed, added)
        if rest == "[]":
            if removed:
                raise CannotSay("an entry that was taken off isn't in the repo")
            if added:
                self.lines[at:at + 1] = ["    patterns:"] + [f"      - {scalar(a)}" for a in added]
            return None
        if rest:
            raise CannotSay("its entries are on one line in the repo")
        return self.change_list(at + 1, end, removed, added)

    def __str__(self):
        return "\n".join(self.lines).rstrip() + "\n"


# ---------- one change after the other ----------

def set_as_the_role_has_it(one, words):
    entry = {"name": one["name"], "title": words.say(one["title"]), "paths": [words.say(p) for p in one["paths"]],
             "exclude_files": [Path(f).name for f in one["excludeFiles"]]}
    if not one["skipCloudOnlyFiles"]:
        entry["skip_cloud_only_files"] = False
    order = ["month", "day", "weekday", "hour", "minute"]
    entry["schedule"] = [{k: e[k] for k in order if k in e} for e in one["schedule"]]
    return entry


def merged(was, repo, now):
    """What the repo has to say, from what the last run handed over, what the repo says today, and what the app has."""
    if now == repo or was == now:
        return repo
    if was == repo:
        return now
    raise CannotSay("it was changed here and in the window since the last playbook run. A run now would put the repo's value over the window's. "
                    "Change it in one of the two by hand: in the repo to what the window has, or in the window to what the repo has")


def merged_sets(was, repo, now):
    """The backups one by one, and of each its title, folders, schedule and lists by themselves."""
    old, here, there = ({s["name"]: s for s in sets} for sets in (was, repo, now))
    result = []
    for name in [*here, *(n for n in there if n not in here)]:
        if name not in there:
            # Taken away in the window, or added in the repo.
            if name not in old:
                result.append(here[name])
            elif old[name] != here[name]:
                merged(old[name], here[name], None)
        elif name not in here:
            # Added in the window, or taken away in the repo.
            if name not in old:
                result.append(there[name])
            elif old[name] != there[name]:
                merged(old[name], None, there[name])
        else:
            base = old.get(name, here[name] if here[name] == there[name] else {})
            result.append({key: merged(base.get(key), here[name][key], there[name][key]) for key in here[name]})
    return result


def apply(changes, repo, words, text, left):
    """Puts every change into the text. What can't be is added to `left`, by name and reason. Returns what the role has to render from the
    new text for each setting and each list that was looked at."""
    before, lists, expected = repo.settings(), repo.lists(), {}

    def put(key, value):
        # A role's default isn't written down.
        if text.span(key) or value != repo.value("{{ %s | default('') }}" % key):
            text.put(key, value)

    def service(name, isOn):
        current = yaml.safe_load(str(text)).get("resticbar_services_off", [])
        wanted = [s for s in current if s != name] if isOn else sorted({*current, name})
        if wanted != current:
            text.put("resticbar_services_off", wanted) if wanted else text.drop("resticbar_services_off")

    def one(key, was, now):
        """Writes one setting, and returns the value it has then."""
        here = before.get(key)
        if key == "repository":
            result = {part: merged(was[part], here[part], now[part]) for part in here}
            put("resticbar_host", words.say(result["host"])) if result["host"] != here["host"] else None
            put("resticbar_lock_wait_minutes", result["lockWaitMinutes"]) if result["lockWaitMinutes"] != here["lockWaitMinutes"] else None
        elif key == "sets":
            if any(not s["schedule"] for s in [*was, *here]):
                raise CannotSay("the repo gives ResticBar no start times at the moment (resticbar_scheduled)")
            result = merged_sets(was, here, now)
            if result == here:
                return result
            new = {Path(f).name for s in result for f in s["excludeFiles"]} - {*lists}
            if new:
                span = text.span("resticbar_exclude_files")
                text.lines[span[1]:span[1]] = [line for n in sorted(new) for line in (f"  - name: {n}", "    patterns: []")]
            text.put("resticbar_sets", [set_as_the_role_has_it(s, words) for s in result])
        else:
            result = merged(was, here, now)
            if result == here:
                return result
            if key == "pauseChoicesDays":
                put("resticbar_pause_choices_days", result)
            elif key == "openAtLogin":
                put("resticbar_open_at_login", result)
            elif key == "pushover":
                service(key, result)
            elif key == "pauseScript":
                put("resticbar_pause_script", words.say(result)) if result else text.drop("resticbar_pause_script")
            else:
                raise CannotSay("the window doesn't change it, and neither does this script")
        return result

    for key, change in sorted(changes["settings"].items()):
        lines = list(text.lines)
        try:
            expected[key] = one(key, change.get("installer"), change.get("now"))
        except CannotSay as why:
            text.lines, expected[key] = lines, before.get(key)
            left.append(f"{key}: {why}.")

    for name, change in sorted(changes["lists"].items()):
        here = {*lists.get(name, [])}
        added, removed = [], [r for r in change["removed"] if r in here]
        for line in change["added"]:
            try:
                pattern = words.pattern(line)
                if words.means(line) not in here:
                    added.append((pattern, words.means(line)))
            except CannotSay as why:
                left.append(f"an entry of the list {name}, {shown(line, words)}: {why}.")
        lines = list(text.lines)
        try:
            if added or removed:
                text.change_patterns(name, [r[len(words.home) + 1:] for r in removed], [pattern for pattern, _ in added])
            here = here - {*removed} | {meaning for _, meaning in added}
        except CannotSay as why:
            text.lines = lines
            left.append(f"the list {name}: {why}.")
        if name in lists or any(re.match(rf"\s+- name: {re.escape(name)}$", line) for line in text.lines):
            expected[f"the list {name}"] = here
    return expected


def list_text(saved, name):
    for one in saved["sets"]:
        for file in one["excludeFiles"]:
            if Path(file).name == name:
                return Path(file).read_text()
    return ""


def shown(value, words):
    """For the screen: with the variables in it, and ~ for the home folder."""
    for text, name in words.known:
        value = value.replace(text, "{{ %s }}" % name)
    return "~" + value[len(words.home):] if value.startswith(words.home + "/") else value


def rendered(repo):
    """What a run hands the app: each setting, and each list as a set of lines."""
    return {**repo.settings(), **{f"the list {name}": {*lines} for name, lines in repo.lists().items()}}


def would_change(changes, wanted, words):
    """What the next run would still change in the app, by name."""
    saved = changes["saved"]
    has = {**saved, **{f"the list {Path(f).name}": {words.means(line) for line in entries(list_text(saved, Path(f).name))} for s in saved["sets"] for f in s["excludeFiles"]}}
    # A list that no backup of the app uses any more is no change to it.
    used = {k for k in wanted if not k.startswith("the list ") or k in has}
    return sorted(k for k in {*has, *used} if wanted.get(k) != has.get(k))


# ---------- what the owner has to know ----------

def item_of(secret, repo):
    """The 1Password reference behind one of the app's secrets, from the template of the vault that has it."""
    todo, seen = [SECRETS[secret]], set()
    found = []
    while todo:
        name = todo.pop(0)
        if name in seen:
            continue
        seen.add(name)
        if name.startswith("vault_"):
            for tpl in sorted(ROOT.rglob("vault.yaml.tpl")):
                if tpl.parent.name in (HOST, "all") and (m := re.search(rf"^{name}:.*?(op://[^}}\"]+?)\s*\}}\}}", tpl.read_text(), re.M)):
                    found.append(m.group(1))
        else:
            todo += re.findall(r"\b(\w+)\b", " ".join(re.findall(r"\{\{(.*?)\}\}", str(repo.raw.get(name, "")))))
    return " and ".join(found) or "no item found"


def new_names(old, new, words):
    """Every value on a line that wasn't in the file before: this repo is public."""
    before = {line.strip() for line in old.splitlines()}
    return [line.strip() for line in new.splitlines() if line.strip() not in before and not line.strip().startswith("#")
            and re.search(r'^(- |\w+: )(?!(\[?[\d, ]+\]?|true|false|\[\])$|$)', line.strip()) and not re.match(r"(- )?(name|exclude_files|patterns): \[?excluded-", line.strip())]


def who_else(changes, repo):
    """The places outside the app that know a backup by its folder or by this Mac's name, if one of those changed."""
    settings = changes["settings"]
    was = {(p, settings["sets"]["installer"][i]["name"]) for i, s in enumerate(settings["sets"].get("installer") or []) for p in s["paths"]} if "sets" in settings else set()
    now = {(p, s["name"]) for s in settings["sets"]["now"] for p in s["paths"]} if "sets" in settings else set()
    host = "repository" in settings and settings["repository"]["installer"]["host"] != settings["repository"]["now"]["host"]
    if {p for p, _ in was} == {p for p, _ in now} and not host:
        return []
    lines = []
    for file, pattern in OTHERS.items():
        path = ROOT / file
        for number, line in enumerate(path.read_text().splitlines() if path.is_file() else [], 1):
            if re.search(pattern, line):
                lines.append(f"  {file}:{number}")
    return lines


def main():
    dry = "--dry-run" in sys.argv[1:]
    if [a for a in sys.argv[1:] if a != "--dry-run"]:
        print(__doc__)
        return 64
    home = str(Path.home())
    repo = Repo(home)
    asked = subprocess.run([repo.value("{{ _resticbar_helper }}"), "settings", "changes"], capture_output=True, text=True)
    if asked.returncode or not asked.stdout.startswith("{"):
        said = asked.stdout.strip() or asked.stderr.strip()
        print(said + (". What the repo says since the last playbook run comes into ResticBar with the next one." if said == "no changes" else ""))
        return asked.returncode
    changes = json.loads(asked.stdout)
    pings = without_ping_urls(changes)
    words, left = Words(repo, home), []
    old = VALUES.read_text()
    text = Text(old, repo.value)
    expected = apply(changes, repo, words, text, left)
    new = str(text) if text.lines != old.splitlines() else old

    try:
        after = rendered(repo.with_values(new))
    except Exception as e:  # the type only: a message of Ansible's can quote a value
        print(f"The new text of {VALUES.name} can't be read ({type(e).__name__}), so nothing was written.")
        return 1
    if wrong := sorted(name for name, value in expected.items() if after.get(name) != value):
        print("Written this way the repo wouldn't say what it has to, so nothing was written: " + ", ".join(wrong))
        return 1
    still = would_change(changes, after, words)

    if new == old:
        print(f"Nothing to write into {VALUES.relative_to(ROOT)}.")
    else:
        diff = difflib.unified_diff(old.splitlines(), new.splitlines(), str(VALUES.relative_to(ROOT)), "with the changes", lineterm="", n=1)
        print("\n".join(diff))
        if not dry:
            VALUES.write_text(new)
        print("\nNot written: --dry-run." if dry else f"\nWritten into {VALUES.relative_to(ROOT)}. Nothing is committed.")
    for comment in text.orphans:
        print(f"The comment above an entry that went is still there: {comment}")
    if public := new_names(old, new, words):
        print("\nWould be public, since this repo is. Whatever shouldn't be goes into the vault:\n" + "\n".join(f"  {name}" for name in public))
    if left:
        print("\nNot carried over:\n" + "\n".join(f"  {line}" for line in left))
    if changes["keys"]:
        print("\nSaved in the window, and put back by the next run unless 1Password and the vault get it too:\n"
              + "\n".join(f"  {name}: {item_of(name, repo)}" for name in changes["keys"]))
    if pings:
        print(f"\nIts ping URL was changed in the window, and the next run puts back what resticbar_ping_urls in {PLAYBOOK.name} says:\n"
              + "\n".join(f"  {name}" for name in pings))
    if others := who_else(changes, repo):
        print("\nA folder, a backup or this Mac's name changed. These know the backups by that, and nothing here changes them:\n" + "\n".join(others))
    if "pushover" in changes["settings"] and not changes["saved"].get("pushover"):
        print("\nSwitched off. After the next run its keys have to be typed again to switch it on in the window: the run takes them away from the "
              "app. In the repo that is resticbar_services_off: pushover")
    rest = still + [f"the key {name}" for name in changes["keys"]] + [f"the ping URL of {name}" for name in pings]
    print("\nThe next run changes nothing in ResticBar." if not rest else "\nThe next run would change in ResticBar: " + ", ".join(rest) + ".")
    if still and not left:
        print("There the repo has changes of its own since the last run, and they stay. An entry or a value that this script wrote here, and that "
              "was taken back in the window before the playbook ran, looks the same: take it out of the repo by hand.")
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
