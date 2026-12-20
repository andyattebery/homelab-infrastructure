#!/usr/bin/env bash
# The CPU fence of playbook-media-01-strata-bench.yaml (arms.yaml, fence_cpus): sets or clears AllowedCPUs on the systemd
# scope of every running container on media-01 except Strata's. The playbook runs it as root through
# ansible.builtin.script.
#   usage: fence.sh <cpus|->
#     cpus  each such scope gets AllowedCPUs=<cpus>, unless it has that value already
#     -     each such scope with AllowedCPUs set gets it cleared, with an empty AllowedCPUs=
# Only through `systemctl set-property --runtime`, so a value is lost at media-01's next reboot and Docker's own
# configuration of the containers is untouched. Never `systemctl revert`: every container scope carries runc's own
# runtime properties (DeviceAllow and DevicePolicy, and on one container CPUQuota and MemoryMax), and revert would delete
# them too.
# Prints one line per scope it changes, "fenced <name> <cpus>" or "cleared <name> (was <cpus>)", and nothing when it
# changes none. Exit 1 on any failure.
set -euo pipefail
[ "$#" -eq 1 ] || { echo "usage: fence.sh <cpus|->"; exit 1; }
want=$1
[[ "$want" = - || "$want" =~ ^[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*$ ]] || { echo "cpus is - or a CPU list like 13-23"; exit 1; }
[ "$want" != - ] || want=""
exec </dev/null
cs=$(docker ps --no-trunc --format '{{.ID}} {{.Names}}')
while read -r id name <&4; do
  [ "$name" != strata ] || continue
  unit=docker-$id.scope
  have=$(systemctl show "$unit" -p AllowedCPUs --value)
  [ "$have" != "$want" ] || continue
  systemctl set-property --runtime "$unit" "AllowedCPUs=$want"
  if [ -n "$want" ]; then echo "fenced $name $want"; else echo "cleared $name (was $have)"; fi
done 4<<<"$cs"
