#!/usr/bin/env bash
# Regenerates the nix secrets from their 1Password templates: secrets.yaml (sops-encrypted) and
# vars.nix in ../secrets, and ssh-keys.nix in ../modules. Each output is written to a temp file
# beside it, which replaces the old file only when its commands succeed, so a failed `op inject`
# keeps the old file. Stops at the first failure, with a non-zero exit status.
#
# Name outputs to write only those: secrets, vars, ssh-keys. With none, all three.
#   vars      on a machine without sops, such as claude-01 (docs/claude-01.md). A deploy needs only
#             vars.nix: the hosts decrypt the committed secrets.yaml themselves.
#   ssh-keys  after a key change, without running sops on secrets.yaml.
set -euo pipefail

usage() {
  echo "Usage: $(basename "$0") [secrets] [vars] [ssh-keys]" >&2
  exit 1
}

write_secrets=false
write_vars=false
write_ssh_keys=false
[[ $# -gt 0 ]] || set -- secrets vars ssh-keys
for name in "$@"; do
  case "$name" in
    secrets) write_secrets=true ;;
    vars) write_vars=true ;;
    ssh-keys) write_ssh_keys=true ;;
    *) echo "Unknown output: $name" >&2; usage ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SECRETS_DIR="$SCRIPT_DIR/../secrets"
MODULES_DIR="$SCRIPT_DIR/../modules"
tmp=""
trap 'rm -f "$tmp"' EXIT

if $write_secrets; then
  tmp="$SECRETS_DIR/secrets.yaml.tmp.$$"
  op inject --in-file "$SECRETS_DIR/secrets.yaml.tpl" \
    | SOPS_AGE_KEY="op://Home Lab/Nix/age/private key" op run -- sops --encrypt \
           --input-type yaml \
           --output-type yaml \
           --config "$SECRETS_DIR/.sops.yaml" \
           /dev/stdin > "$tmp"
  mv "$tmp" "$SECRETS_DIR/secrets.yaml"
  echo "Wrote $SECRETS_DIR/secrets.yaml"
fi

if $write_vars; then
  tmp="$SECRETS_DIR/vars.nix.tmp.$$"
  op inject --in-file "$SECRETS_DIR/vars.nix.tpl" > "$tmp"
  mv "$tmp" "$SECRETS_DIR/vars.nix"
  echo "Wrote $SECRETS_DIR/vars.nix"
fi

if $write_ssh_keys; then
  tmp="$MODULES_DIR/ssh-keys.nix.tmp.$$"
  op inject --in-file "$MODULES_DIR/ssh-keys.nix.tpl" > "$tmp"
  mv "$tmp" "$MODULES_DIR/ssh-keys.nix"
  echo "Wrote $MODULES_DIR/ssh-keys.nix"
fi
