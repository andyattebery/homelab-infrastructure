#!/usr/bin/env bash
# Regenerates the nix secrets from their 1Password templates: secrets.yaml (sops-encrypted) and
# vars.nix in ../secrets, and ssh-keys.nix in ../modules. Each output is written to a temp file
# beside it, which replaces the old file only when its commands succeed, so a failed `op inject`
# keeps the old file. Stops at the first failure, with a non-zero exit status.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SECRETS_DIR="$SCRIPT_DIR/../secrets"
MODULES_DIR="$SCRIPT_DIR/../modules"
tmp=""
trap 'rm -f "$tmp"' EXIT

tmp="$SECRETS_DIR/secrets.yaml.tmp.$$"
op inject --in-file "$SECRETS_DIR/secrets.yaml.tpl" \
  | SOPS_AGE_KEY="op://Home Lab/Nix/age/private key" op run -- sops --encrypt \
         --input-type yaml \
         --output-type yaml \
         --config "$SECRETS_DIR/.sops.yaml" \
         /dev/stdin > "$tmp"
mv "$tmp" "$SECRETS_DIR/secrets.yaml"
echo "Wrote $SECRETS_DIR/secrets.yaml"

tmp="$SECRETS_DIR/vars.nix.tmp.$$"
op inject --in-file "$SECRETS_DIR/vars.nix.tpl" > "$tmp"
mv "$tmp" "$SECRETS_DIR/vars.nix"
echo "Wrote $SECRETS_DIR/vars.nix"

tmp="$MODULES_DIR/ssh-keys.nix.tmp.$$"
op inject --in-file "$MODULES_DIR/ssh-keys.nix.tpl" > "$tmp"
mv "$tmp" "$MODULES_DIR/ssh-keys.nix"
echo "Wrote $MODULES_DIR/ssh-keys.nix"
