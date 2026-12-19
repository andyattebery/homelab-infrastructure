#!/usr/bin/env bash
# Regenerates each *vault.yaml.tpl under the dir given as the first argument (default: the ansible
# dir above this script) into its encrypted vault.yaml. One `op inject` per template, piped
# straight into `ansible-vault encrypt`: one op call is one 1Password authorization. The output
# goes to a temp file that replaces the vault only when both commands succeed, so a failed inject
# keeps the old vault. Exits 1 if any template failed. Run from ansible/, so ansible-vault finds
# ansible.cfg.
set -uo pipefail
target_dir="${1:-"$(dirname "$0")/.."}"
failed=0
tmp=""
trap 'rm -f "$tmp"' EXIT
while IFS= read -r -d '' tpl; do
  out="${tpl%.tpl}"
  tmp="$out.tmp.$$"
  echo "Writing $out..."
  if op inject --in-file "$tpl" | ansible-vault encrypt --output "$tmp" && mv "$tmp" "$out"; then
    continue
  fi
  rm -f "$tmp"
  echo "FAILED: $tpl (kept the old $out)" >&2
  failed=1
done < <(find "$target_dir" -name '*vault.yaml.tpl' -print0)
exit "$failed"
