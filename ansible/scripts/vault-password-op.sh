#!/usr/bin/env sh
# ansible.cfg's vault_password_file: prints the Ansible Vault password on stdout.
# The password lives in 1Password, Home Lab > "ansible vault". On the Mac,
# vault-password-to-keychain.sh keeps a copy in the login keychain, so a run needs no
# 1Password prompt. Elsewhere it comes from a kept copy where one exists (claude-01), and
# otherwise from 1Password by vault and item ID, which costs a service account one request
# instead of three.
service="${VAULT_PASSWORD_KEYCHAIN_SERVICE:-homelab-infrastructure-ansible-vault}"
if command -v security >/dev/null 2>&1 \
   && security find-generic-password -a "${USER:-$(id -un)}" -s "$service" -w 2>/dev/null; then
  exit 0
fi
# The kept copy, where a playbook put one (claude-01: docs/claude-01.md). It is as secret as the
# 1Password token kept beside it there, and a run then needs no 1Password call.
kept="${XDG_CONFIG_HOME:-$HOME/.config}/homelab/ansible-vault-password"
if [ -r "$kept" ]; then
  cat "$kept"
  exit 0
fi
exec op read "op://k3l6qbfcfxdvhf476acxuecwlm/ab6bkk7ffvgqk6r2hbr6skg6ia/password"
