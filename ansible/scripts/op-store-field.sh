#!/usr/bin/env bash
# Writes one concealed field of a 1Password item that exists, with the value read from standard input. The value is never
# on a command line, where other processes could see it. A section or a field that isn't there is added. A field that is
# gets the new value, and 1Password keeps the old one in the item's history.
#
#   printf '%s' "$value" | scripts/op-store-field.sh <vault> <item> <section> <field>
set -euo pipefail
[[ $# -eq 4 ]] || { echo "usage: op-store-field.sh <vault> <item> <section> <field>, with the value on standard input" >&2; exit 64; }
VAULT=$1 ITEM=$2 SECTION=$3 FIELD=$4
VALUE=$(cat)
[[ -n "$VALUE" ]] || { echo "op-store-field.sh: no value on standard input" >&2; exit 65; }

# The item's only read, with its values: `op item edit` replaces the item by what it is given, so what isn't in there is gone.
# They stay in memory, and reach jq and op through pipes.
CURRENT=$(op item get "$ITEM" --vault "$VAULT" --format json --reveal)
TEMPLATE=$(printf '%s' "$CURRENT" | jq --arg section "$SECTION" --arg field "$FIELD" --rawfile value <(printf '%s' "$VALUE") '
  ([(.sections // [])[] | select(.label == $section) | .id] | first) as $have
  | ($have // ($section | gsub("[^A-Za-z0-9]+"; "_"))) as $id
  | .sections = (.sections // []) + (if $have then [] else [{id: $id, label: $section}] end)
  | .fields = [(.fields // [])[] | select((.section.id == $id and .label == $field) | not)]
      + [{section: {id: $id}, type: "CONCEALED", label: $field, value: $value}]')
printf '%s\n' "$TEMPLATE" | op item edit "$ITEM" --vault "$VAULT" >/dev/null
# Read back: an edit that 1Password took without keeping the value would otherwise look like a success.
[[ "$(op read "op://$VAULT/$ITEM/$SECTION/$FIELD")" == "$VALUE" ]] || { echo "op-store-field.sh: after the edit the field doesn't hold the new value" >&2; exit 66; }
