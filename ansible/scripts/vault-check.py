"""Checks each *vault.yaml.tpl's vault.yaml without printing a value.

For every template under the folder given (default: the ansible folder above this script), the vault.yaml beside it
must exist, start with an Ansible Vault header, decrypt with the vault password Ansible is configured with
(ansible.cfg's vault_password_file, or ANSIBLE_VAULT_PASSWORD_FILE), and hold the template's top-level keys, none of
them empty. The plaintext stays in memory.

Output is one line per template: the vault's path, then OK or what is wrong. Only the template's own key names are
printed, since the template is in the repo anyway; keys the template doesn't have are counted, never named, in case a
broken value became a key. Errors are reported by type, never by message: a YAML error quotes the line it stopped on.
Exits 1 if any vault fails.

Run it from ansible/ with the venv's Python, so Ansible finds ansible.cfg:
    .venv/bin/python scripts/vault-check.py [folder]
"""
import os
import re
import sys
from pathlib import Path

import yaml
from ansible import constants as C
from ansible.parsing.dataloader import DataLoader
from ansible.parsing.vault import VaultLib, get_file_vault_secret

KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):")


def template_keys(tpl):
    return {m.group(1) for line in tpl.read_text().splitlines() if (m := KEY.match(line))}


def check(vault, tpl, lib):
    if not vault.is_file():
        return "MISSING"
    data = vault.read_bytes()
    if not data.startswith(b"$ANSIBLE_VAULT;"):
        return "NOT ENCRYPTED"
    try:
        plaintext = lib.decrypt(data)
    except Exception as e:  # the type only, never the message
        return f"DOES NOT DECRYPT ({type(e).__name__})"
    try:
        values = yaml.safe_load(plaintext)
    except Exception as e:  # the type only: the message quotes the line
        return f"NOT YAML ({type(e).__name__})"
    if not isinstance(values, dict):
        return "NOT A MAPPING"
    want = template_keys(tpl)
    have = {str(k) for k in values}
    problems = []
    if want - have:
        problems.append("missing " + ", ".join(sorted(want - have)))
    if have - want:
        problems.append(f"{len(have - want)} keys not in the template")
    empty = sorted(k for k, v in values.items() if str(k) in want and v in (None, ""))
    if empty:
        problems.append("empty " + ", ".join(str(k) for k in empty))
    return "; ".join(problems) or f"OK, {len(have)} keys"


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    templates = sorted(folder.rglob("*vault.yaml.tpl"))
    if not templates:
        print(f"no *vault.yaml.tpl under {folder}")
        return 1
    if not C.DEFAULT_VAULT_PASSWORD_FILE:
        print("no vault password file: run from ansible/, or set ANSIBLE_VAULT_PASSWORD_FILE")
        return 1
    secret = get_file_vault_secret(filename=C.DEFAULT_VAULT_PASSWORD_FILE, vault_id="default", loader=DataLoader())
    secret.load()
    lib = VaultLib([("default", secret)])
    failed = 0
    for tpl in templates:
        vault = tpl.with_suffix("")
        result = check(vault, tpl, lib)
        print(f"{os.path.relpath(vault)}: {result}")
        failed |= not result.startswith("OK")
    return failed


if __name__ == "__main__":
    sys.exit(main())
