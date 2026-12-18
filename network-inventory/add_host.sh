#!/usr/bin/env bash
set -euo pipefail

# Add or update a host's MAC address in 1Password and the inventory file.
#
# 1Password:
#   - If item exists: adds hardware/mac address field
#   - If item doesn't exist: creates new Server item
#
# Inventory (network_hosts_inventory.yaml.tpl):
#   - If host exists without mac: adds mac line after ip line
#   - If host exists with mac: updates the mac line
#   - If host doesn't exist: adds a new entry with ip and mac after the last host, above the
#     comment and blank lines that introduce the top-level services: key. Without that key it
#     exits 1 before touching 1Password or the file.
#
# Usage: ./add_host.sh <hostname> <ip> <mac> [--dry-run]
#
# Requires: OP_SERVICE_ACCOUNT_TOKEN in environment

VAULT="Home Lab"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INVENTORY="$SCRIPT_DIR/network_hosts_inventory.yaml.tpl"

if [[ $# -lt 3 ]]; then
    echo "Usage: $0 <hostname> <ip> <mac> [--dry-run]" >&2
    exit 1
fi

HOSTNAME="$1"
IP="$2"
MAC="$3"
DRY_RUN=""

if [[ "${4:-}" == "--dry-run" ]]; then
    DRY_RUN="--dry-run"
fi

OP_REF="{{ op://$VAULT/$HOSTNAME/hardware/mac address }}"

if [[ ! -f "$INVENTORY" ]]; then
    echo "Error: inventory file not found at $INVENTORY" >&2
    exit 1
fi

# Checked before 1Password, so a missing anchor leaves no half-made host behind. A new host goes
# after the last entry of homelab_hosts: the first line of the comment/blank run directly above the
# top-level services: key. The anchor used to be a "# Hosts on a different domain" comment; it was
# deleted from the template, and the sed then matched nothing while this script still printed
# "Added new host".
host_exists=false
if grep -q "^  ${HOSTNAME}:" "$INVENTORY"; then
    host_exists=true
else
    services_line=$(grep -n '^services:' "$INVENTORY" | head -n 1 | cut -d: -f1 || true)
    if [[ -z "$services_line" ]]; then
        echo "Error: no top-level 'services:' key in $INVENTORY" >&2
        exit 1
    fi
    insert_line=$services_line
    while (( insert_line > 1 )); do
        prev=$(sed -n "$((insert_line - 1))p" "$INVENTORY")
        if [[ -z "$prev" || "$prev" == \#* ]]; then
            insert_line=$((insert_line - 1))
        else
            break
        fi
    done
fi

# --- 1Password ---
echo "=== 1Password ==="
if op item get "$HOSTNAME" --vault "$VAULT" < /dev/null > /dev/null 2>&1; then
    echo "Item '$HOSTNAME' exists, adding hardware/mac address"
    op item edit "$HOSTNAME" --vault "$VAULT" $DRY_RUN -- "hardware.mac address=$MAC" < /dev/null
else
    echo "Item '$HOSTNAME' does not exist, creating new Server item"
    op item create --category Server --title "$HOSTNAME" --vault "$VAULT" $DRY_RUN -- "hardware.mac address=$MAC" < /dev/null
fi

# --- Inventory file ---
echo ""
echo "=== Inventory ==="

if $host_exists; then
    # host exists — check if it has a mac line (look at all indented lines under it)
    has_mac=false
    while IFS= read -r line; do
        if [[ "$line" =~ ^[[:space:]]+mac: ]]; then
            has_mac=true
            break
        fi
    done < <(sed -n "/^  ${HOSTNAME}:/,/^  [^ ]/p" "$INVENTORY" | tail -n +2)

    if $has_mac; then
        if [[ -n "$DRY_RUN" ]]; then
            echo "Would update mac for existing host '$HOSTNAME'"
        else
            sed -i '' "/^  ${HOSTNAME}:/,/^  [^ ]/{s|^    mac:.*|    mac: $OP_REF|;}" "$INVENTORY"
            echo "Updated mac for '$HOSTNAME'"
        fi
    else
        if [[ -n "$DRY_RUN" ]]; then
            echo "Would add mac to existing host '$HOSTNAME'"
        else
            sed -i '' "/^  ${HOSTNAME}:/{n;s|$|\n    mac: $OP_REF|;}" "$INVENTORY"
            echo "Added mac to '$HOSTNAME'"
        fi
    fi

    # update ip if different
    CURRENT_IP=$(sed -n "/^  ${HOSTNAME}:/,/^  [^ ]/p" "$INVENTORY" | grep "ip:" | sed 's/.*ip: //')
    if [[ "$CURRENT_IP" != "$IP" ]]; then
        if [[ -n "$DRY_RUN" ]]; then
            echo "Would update ip for '$HOSTNAME': $CURRENT_IP → $IP"
        else
            sed -i '' "/^  ${HOSTNAME}:/,/^  [^ ]/{s|^    ip:.*|    ip: $IP|;}" "$INVENTORY"
            echo "Updated ip for '$HOSTNAME': $CURRENT_IP → $IP"
        fi
    fi
else
    # host doesn't exist — add after the last host (insert_line, found above)
    if [[ -n "$DRY_RUN" ]]; then
        echo "Would add new host '$HOSTNAME' (ip: $IP)"
    else
        tmp=$(mktemp)
        awk -v n="$insert_line" -v h="$HOSTNAME" -v ip="$IP" -v ref="$OP_REF" \
            'NR == n { print "  " h ":"; print "    ip: " ip; print "    mac: " ref } { print }' \
            "$INVENTORY" > "$tmp"
        cat "$tmp" > "$INVENTORY"
        rm -f "$tmp"
        if ! grep -q "^  ${HOSTNAME}:" "$INVENTORY"; then
            echo "Error: '$HOSTNAME' was not added to $INVENTORY" >&2
            exit 1
        fi
        echo "Added new host '$HOSTNAME' (ip: $IP)"
    fi
fi
