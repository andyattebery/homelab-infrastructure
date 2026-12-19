#!/usr/bin/env sh
# ansible.cfg's vault_password_file: prints the Ansible Vault password on stdout.
# The password lives in 1Password, Home Lab > "ansible vault". On the Mac,
# vault-password-to-keychain.sh keeps a copy in the login keychain, so a run needs no
# 1Password prompt. Elsewhere (claude-01, a fresh Mac) it is read from 1Password by vault
# and item ID, which costs a service account one request instead of three.
service="${VAULT_PASSWORD_KEYCHAIN_SERVICE:-homelab-infrastructure-ansible-vault}"
if command -v security >/dev/null 2>&1 \
   && security find-generic-password -a "${USER:-$(id -un)}" -s "$service" -w 2>/dev/null; then
  exit 0
fi
exec op read "op://k3l6qbfcfxdvhf476acxuecwlm/ab6bkk7ffvgqk6r2hbr6skg6ia/password"
