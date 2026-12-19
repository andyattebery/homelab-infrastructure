#!/usr/bin/env bash
# Copies the Ansible Vault password from 1Password (Home Lab > "ansible vault") into the login
# keychain, where vault-password-op.sh reads it. Run it after every rotation of that password.
# The value never reaches a command line or the screen: `security -i` reads it on stdin.
set -euo pipefail
service="${VAULT_PASSWORD_KEYCHAIN_SERVICE:-homelab-infrastructure-ansible-vault}"
account="${USER:-$(id -un)}"
pw=$(op read "op://k3l6qbfcfxdvhf476acxuecwlm/ab6bkk7ffvgqk6r2hbr6skg6ia/password")
case "$pw" in
  '' | *[!A-Za-z0-9]*) echo "refusing: security -i needs a letters-and-digits password" >&2; exit 1 ;;
esac
printf 'add-generic-password -U -a %s -s %s -T /usr/bin/security -w %s\n' \
  "$account" "$service" "$pw" | security -i >/dev/null 2>&1
[ "$(security find-generic-password -a "$account" -s "$service" -w)" = "$pw" ] \
  || { echo "the keychain copy doesn't match" >&2; exit 1; }
echo stored
