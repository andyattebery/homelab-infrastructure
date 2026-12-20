#!/usr/bin/env bash
# Strata's production state on media-01, for playbook-media-01-strata-bench.yaml. The playbook reads it before a
# comparison changes anything and again after its restore, and the two reads must match line for line, apart from the
# health line. It runs as root through ansible.builtin.script and changes nothing.
#   usage: production-state.sh <override path> <env names, comma-separated> <expected workers>
# It waits up to 10 min for Strata to report healthy (5 s polls), then prints:
#   - the health line (left out of the comparison), the running image's ID, and whether the compose override exists;
#   - the running containers whose systemd scope has AllowedCPUs set, by name, or "none": a bench fence left behind
#     shows here, and production has none;
#   - the container's environment for the given names only, NAME=VALUE, sorted (unset names are not shown);
#   - the current engine's start-up lines: the CPU pool, its workers, the expert cache, any --pool-cores error, and
#     PcieAuto's start share (its later refinements differ between a long-running engine and a fresh one);
#   - from Strata's saved preset: the names of the keys that hold a value, extra's names, and family, model, context and
#     data_dir.
# It exits 1 when Strata is not healthy after 10 min, or the engine doesn't run the expected workers, or PcieAuto is off,
# as tasks/2026-12-08-strata-speed/deploy-check.sh did. Apart from the AllowedCPUs line, the output lines are those of
# deploy-check.sh and arm-runs.sh's preset read, kept so the two reads compare as they did across ten arm round trips.
# What it reads that is secret: Strata's API key, from /opt/docker-compose/.env, only to drop the lines that hold its
# 10-character prefix; the container's environment, which holds it as API_KEY, of which it prints only the given names;
# and the preset, which holds it too, of which it prints only names and the four values above.
set -euo pipefail
[ "$#" -eq 3 ] || { echo "usage: production-state.sh <override path> <env names, comma-separated> <expected workers>"; exit 1; }
override=$1
names=$2
want=$3
[[ "$override" =~ ^/[A-Za-z0-9._/-]+$ ]] || { echo "the override path is absolute"; exit 1; }
[[ "$names" =~ ^[A-Z][A-Z0-9_]*(,[A-Z][A-Z0-9_]*)*$ ]] || { echo "env names are NAME,NAME,..."; exit 1; }
[[ "$want" =~ ^[0-9]+$ ]] || { echo "expected workers is a number"; exit 1; }
exec </dev/null
elog=/mnt/data/strata/state/strata/launch/docker.engine.log
k=$(sed -n 's/^STRATA_API_KEY=//p' /opt/docker-compose/.env)
p=${k:0:10}
[ "${#p}" -eq 10 ] || { echo "no 10-character key prefix: stopping before any log line is read"; exit 1; }
unset k
drop() { grep -vF -f <(printf '%s\n' "$p") || true; }
for _ in $(seq 120); do
  h=$(docker inspect strata --format '{{.State.Health.Status}}' 2>/dev/null || echo none)
  [ "$h" = healthy ] && break
  sleep 5
done
echo "health $h $(date -u +%FT%TZ); container started $(docker inspect strata --format '{{.State.StartedAt}}')"
[ "$h" = healthy ] || { echo "Strata is not healthy after 10 min: stopping"; exit 1; }
echo "image $(docker inspect strata --format '{{.Image}}')"
if [ -e "$override" ]; then echo "override present"; else echo "override absent"; fi
cs=$(docker ps --no-trunc --format '{{.ID}} {{.Names}}')
fenced=()
while read -r id name <&4; do
  a=$(systemctl show "docker-$id.scope" -p AllowedCPUs --value)
  [ -z "$a" ] || fenced+=("$name=$a")
done 4<<<"$cs"
if [ "${#fenced[@]}" -eq 0 ]; then echo "container scopes with AllowedCPUs set: none"
else echo "container scopes with AllowedCPUs set: $(printf '%s\n' "${fenced[@]}" | sort | paste -sd' ' -)"; fi
echo "== container environment, these names only (unset ones are not shown)"
docker inspect strata --format '{{range .Config.Env}}{{println .}}{{end}}' \
  | { grep -E "^(${names//,/|})=" || true; } | drop | sort
n=$({ grep -n '^strata generate: CPU pool tasks/phase: ' "$elog" || true; } | tail -n 1 | cut -d: -f1)
[ -n "$n" ] || { echo "no CPU pool start line in the engine log: stopping"; exit 1; }
echo "== the current engine's start-up lines"
sed -n "$n,$((n + 4))p" "$elog" \
  | { grep -E '^strata generate: (CPU pool tasks/phase: |CPU pool: [0-9]+ workers by default|[0-9]+ pool workers on logical processors|CPU workers)' || true; } \
  | drop
sed -n "$n,$((n + 30))p" "$elog" \
  | { grep -oE '^strata generate: (expert cache auto: [0-9.]+ GiB free, [0-9]+ MiB reserved|expert cache [0-9]+ slots, [0-9.]+ GiB of VRAM)' || true; } \
  | drop
sed -n "$((n > 60 ? n - 60 : 1)),$((n - 1))p" "$elog" \
  | { grep -oE -- '^strata (cpu pool: --pool-cores: [a-z ,.;:()0-9-]+|generate: --pool-cores: [a-z ,.;:()0-9-]+)' || true; } \
  | drop
tail -n +"$n" "$elog" \
  | { grep -oE '^strata serve: PCIe share: start [0-9.]+ from [0-9]+ pool workers \(assumed [0-9]+ GB/s of expert bytes\)' || true; } \
  | drop
got=$(sed -n "$n,$((n + 4))p" "$elog" | { grep -oE '^strata generate: [0-9]+ pool workers on' || true; } | grep -oE '[0-9]+' || true)
[ "$got" = "$want" ] || { echo "the engine runs '$got' workers, not $want: stopping"; exit 1; }
auto=$(tail -n +"$n" "$elog" | grep -c '^strata serve: PCIe share: start ' || true)
[ "$auto" -ge 1 ] || { echo "PcieAuto is off (no start-share line after the start): stopping"; exit 1; }
echo "OK: $got workers, PcieAuto on"
echo "== the saved preset"
python3 -I -c '
import json, sys
d = json.load(open(sys.argv[1]))
print("preset keys holding a value:", sorted(k for k, v in d.items() if v not in (None, False, "", [], {})))
print("preset extra (names only):", sorted((d.get("extra") or {}).keys()))
print("preset family/model/context/data_dir:", d.get("family"), d.get("model"), d.get("context"), d.get("data_dir"))
' /mnt/data/strata/config/strata/launch-presets/docker.json
