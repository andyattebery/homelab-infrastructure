"""Does a tracked file spell out the username of a host? Prints path and line number of each place, never the name.

The names come from the vault, decrypted in memory: those that host_usernames uses (group_vars/all/vars.yaml), and ACCOUNTS. The files are
read as they are staged. Most of the names are ordinary words too, so a line counts only where an account stands: name@host, /home/name,
user: name, `name` beside a word such as ssh. It misses a name in plain prose ("runs as name"). A name that stands on fewer than ten lines in all
isn't an ordinary word here, so each of those lines counts. root is left out: it is no secret.

Run it from ansible/, after staging. It exits 1 if it finds any:
    .venv/bin/python scripts/username-check.py
"""
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import yaml
from ansible import constants as C
from ansible.parsing.dataloader import DataLoader
from ansible.parsing.vault import VaultLib, get_file_vault_secret

ACCOUNTS = {"vault_eta_service_account_username", "vault_vdesktop_01_desktop_username", "vault_vdesktop_01_sunshine_username"}
WORD = r"(?i:\b\w*(?:users?|usernames?|owners?|groups?|accounts?|logins?|passwd))"


def patterns(name):
    n = re.escape(name)
    start, end, quote = r"(?<![\w.-])", r"(?![\w-])", r"[`'\"*]"
    return [re.compile(p) for p in (
        rf"{start}{n}@",
        rf"(?:/home|[A-Z]:[\\/]+Users)[\\/]+{n}{end}",
        rf"{start}{n}:{n}{end}",
        rf"{WORD}{quote}*(?:[ =:|([]|:-)*{quote}*{n}{end}(?!\.\w)",
        rf"(?:\bas|\bby|\bdefault =) {quote}+{n}{end}(?!\.\w)",
        rf"(?:\s-[uoga]|\bid|\bsu) {n}{end}",
        rf"{start}{n}{quote}*(?:'s)? (?:user|account|login)\b",
        rf"{start}{n}{quote}*, uid\b",
        rf"^\s*- name: {n}\s*$",
        rf"\b(?:users|groups)\.{n}{end}",
        rf"{start}{n}-user\b",
        rf"{start}{n} ALL=|/sudoers\.d/(?:\d+-)?{n}{end}",
        rf"\b(?:useradd|usermod|adduser|chown)\b.* {n}{end}",
        rf"^(?=.*(?i:\b(?:user|account|login|ssh|uid|owner|ansible_user)\b)).*{quote}{n}{quote}",
    )]


def staged_files():
    listing = subprocess.run(["git", "-C", "..", "ls-files", "-s", "-z"], capture_output=True, check=True).stdout.decode()
    entries = [(e.split("\t")[0].split()[1], e.split("\t")[1]) for e in listing.split("\0") if e.startswith("100")]
    out = subprocess.run(["git", "-C", "..", "cat-file", "--batch"], input="".join(sha + "\n" for sha, _ in entries).encode(),
                         capture_output=True, check=True).stdout
    at = 0
    for _, path in entries:
        line_end = out.index(b"\n", at)
        size = int(out[at:line_end].split()[2])
        yield path, out[line_end + 1:line_end + 1 + size]
        at = line_end + size + 2


def places(names, files):
    whole = {n: re.compile(rf"(?<![\w-]){re.escape(n)}(?![\w-])") for n in names}
    shaped, all_lines = defaultdict(set), defaultdict(set)
    for path, blob in files:
        try:
            text = blob.decode()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for n in names:
                if n in line:
                    if whole[n].search(line):
                        all_lines[n].add((path, number))
                    if any(p.search(line) for p in names[n]):
                        shaped[n].add((path, number))
    return set().union(*(all_lines[n] if len(all_lines[n]) < 10 else shaped[n] for n in names))


def main():
    secret = get_file_vault_secret(filename=C.DEFAULT_VAULT_PASSWORD_FILE, vault_id="default", loader=DataLoader())
    secret.load()
    try:
        vault = yaml.safe_load(VaultLib([("default", secret)]).decrypt(Path("group_vars/all/vault.yaml").read_bytes()))
    except Exception as e:  # only its type, because a YAML error quotes the line it stopped at
        return f"group_vars/all/vault.yaml: {type(e).__name__}. scripts/vault-check.py says more."
    used = yaml.safe_load(Path("group_vars/all/vars.yaml").read_text())["host_usernames"].values()
    keys = {re.search(r"vault_\w+", value).group() for value in used} | ACCOUNTS
    names = {n: patterns(n) for n in {str(vault[k]) for k in keys} - {"root"}}
    found = sorted(places(names, staged_files()))
    for path, number in found:
        print(f"{path}:{number}")
    control = sum(any(p.search(f"ssh {n}@host") for p in names[n]) for n in names)
    print(f"{len(found)} lines with a username. {len(names)} names looked for, {control} of them found in a made-up line.")
    return bool(found) or control != len(names)


if __name__ == "__main__":
    sys.exit(main())
