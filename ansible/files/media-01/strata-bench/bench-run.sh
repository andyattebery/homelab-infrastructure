#!/usr/bin/env bash
# One profiled standard bench of Strata on media-01, for playbook-media-01-strata-bench.yaml. The playbook runs it as root
# through ansible.builtin.script, on the engine its previous task started. The samplers, the gates, the bench and the verdict
# all happen inside this one script, so nothing else reaches media-01 while a bench runs.
#   usage: bench-run.sh <label> <cap|-> <expect> <envs|-> <tailskip on|off|-> <adaptmid on|off|-> <fence|-> <rundir>
#     cap       STRATA_PCIE_SHARE_MAX must be <cap> in the container's environment, PcieAuto must start at it, and the share
#               must still be <cap> when the bench ends. "-": the variable must be unset.
#     expect    <commit>:<engine>, the Strata commit (its first 8 hex digits) and engine version the report must show.
#     envs      NAME=VALUE,...: each pair must be a whole line of the container's environment. "-": none to check.
#     tailskip  on: this engine start's log must show "STRATA_ROUTE_TAIL_SKIP=N is ON"; off: it must not; "-": no check.
#     adaptmid  on: the start must show the "#4870 mid-coverage" line; off: it must not; "-": no check.
#     fence     a CPU list like 13-23: the systemd scope of every running container except Strata's must have exactly
#               these EffectiveCPUs (compared as sets), and Strata's must have no AllowedCPUs. "-": no container's scope
#               may have AllowedCPUs set. Checked once, before the bench.
#     rundir    a directory this script creates for the run's files; it refuses one that exists.
# It writes <rundir>/<label>.log, .cpu.samples, .gpu.samples and .gpuq.samples, in the format
# tasks/2026-12-08-strata-speed/x16-summarize.sh parses, and .threads.samples; and the bench's own output,
# /mnt/data/strata/bench-<label> and its .log, which it refuses to overwrite.
# The samplers: /proc/stat's cpu lines, the total and one per vCPU, every ~2 s; nvidia-smi's link gen and width,
# utilization, temperature and clock event reasons every 2 s; `nvidia-smi -q -d TEMPERATURE,PERFORMANCE` every 60 s;
# and the threads, every ~2 s: first a "c <short ID> <name>" line per running container, then per sample
# "== <UTC time>" and a line for every thread that used CPU since the previous sample,
# "t <tid> <pid> <ticks used> <CPU it last ran on> <its allowed CPUs> <its cgroup> <process>/<thread name>", where the
# cgroup is a container's short ID or the unit's name. The nvidia-smi ones and the thread sampler run on CPU 23, off the
# pool's CPUs 1-12 and the host thread's 0. Each stops within 30 min whatever happens, and all are killed when this script
# exits.
# The block between the two "x16-run.sh" marker lines is tasks/2026-12-08-strata-speed/x16-run.sh lines 86-220 with
# "sudo " removed: the gates that ran ~40 benches. One line changed since: the bench's client starts under
# `taskset -c 13-23`, off the pool's CPUs 1-12 and the host thread's 0. Unpinned it took ~36% of a CPU for the whole bench,
# partly on pool CPUs (tasks/2026-12-08-strata-speed.md, 2026-12-09 19:38).
# What it reads that is secret: Strata's API key, from /opt/docker-compose/.env. It is used only to drop the lines that
# hold its 10-character prefix from everything printed, and to count copies of the key and the prefix in the bench's
# output. Neither the key nor the prefix is printed. It also reads the container's environment, which holds the key as
# API_KEY, only to check the profiling switches, STRATA_PCIE_SHARE_MAX and the env pairs; none of it is printed.
# The log ends with "== verdict: VALID" or "== verdict: INVALID: <reasons>". A stop before the bench's checks finish adds
# "== verdict: INVALID: stopped before a verdict (the line above says why)". Exit 0 when the checks reached a verdict;
# 1 on a stop, including the key or its prefix in the output. Only these go to standard output, a pseudo-terminal under
# ansible.builtin.script: the verdict, switch, fence and sanity lines, and on a stop the log's last line before the
# verdict.
set -euo pipefail
[ "$#" -eq 8 ] || { echo "usage: bench-run.sh <label> <cap|-> <expect> <envs|-> <tailskip> <adaptmid> <fence|-> <rundir>"; exit 1; }
label=$1
cap=$2
expect=$3
envs=$4
tailskip=$5
adaptmid=$6
fence=$7
d=$8
[[ "$label" =~ ^[a-z0-9-]+$ ]] || { echo "label is [a-z0-9-]+"; exit 1; }
[[ "$cap" = - || "$cap" =~ ^[01](\.[0-9]+)?$ ]] || { echo "cap is - or a number like 0.20"; exit 1; }
[[ "$expect" =~ ^[0-9a-f]{8}:[0-9]+(\.[0-9]+)*$ ]] || { echo "expect is <commit>:<engine>, e.g. 209be8e6:0.1.73"; exit 1; }
[[ "$envs" = - || "$envs" =~ ^STRATA_[A-Z0-9_]+=[A-Za-z0-9._-]+(,STRATA_[A-Z0-9_]+=[A-Za-z0-9._-]+)*$ ]] \
  || { echo "envs is - or STRATA_NAME=VALUE,..."; exit 1; }
[[ "$tailskip" =~ ^(on|off|-)$ ]] || { echo "tailskip is on, off or -"; exit 1; }
[[ "$adaptmid" =~ ^(on|off|-)$ ]] || { echo "adaptmid is on, off or -"; exit 1; }
[[ "$fence" = - || "$fence" =~ ^[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*$ ]] || { echo "fence is - or a CPU list like 13-23"; exit 1; }
[[ "$d" =~ ^/[A-Za-z0-9._/-]+$ ]] || { echo "rundir is an absolute path"; exit 1; }
[ ! -e "$d" ] || { echo "refusing: $d exists"; exit 1; }
# The variables the block below expects, as x16-run.sh's remote part set them: no cap is an empty string.
[ "$cap" != "-" ] || cap=""
ecommit=${expect%%:*}
eengine=${expect#*:}
mkdir -m 700 "$d"
log=$d/$label.log
exec 3>&1 >"$log" 2>&1 </dev/null
echo "== start $label $(date -u +%FT%TZ)"
# The samplers don't get fd 3, the pseudo-terminal: one left running would hold the play's task open.
timeout 1800 bash -c 'while :; do echo "== $(date -u +%FT%T.%3NZ)"; grep "^cpu" /proc/stat; sleep 2; done' \
  >"$d/$label.cpu.samples" 2>&1 3>&- &
cpu_sampler=$!
timeout 1800 taskset -c 23 nvidia-smi --query-gpu=timestamp,pcie.link.gen.current,pcie.link.width.current,utilization.gpu,temperature.gpu,clocks_event_reasons.active,clocks_event_reasons.hw_thermal_slowdown,clocks_event_reasons.sw_thermal_slowdown --format=csv,noheader -lms 2000 \
  >"$d/$label.gpu.samples" 2>&1 3>&- &
gpu_sampler=$!
timeout 1800 taskset -c 23 bash -c 'while :; do echo "== $(date -u +%FT%TZ)"; nvidia-smi -q -d TEMPERATURE,PERFORMANCE; sleep 60; done' \
  >"$d/$label.gpuq.samples" 2>&1 3>&- &
gpuq_sampler=$!
# Each /proc file is read whole: read line by line, a seek between lines makes the kernel rebuild it with newer numbers.
timeout 1800 taskset -c 23 python3 -I - >"$d/$label.threads.samples" 2>&1 3>&- <<'PY' &
import datetime, os, re, subprocess, time

def slurp(path):
    with open(path) as f:
        return f.read()

ps = subprocess.run(["docker", "ps", "--no-trunc", "--format", "{{.ID}} {{.Names}}"], capture_output=True, text=True)
for line in ps.stdout.splitlines():
    cid, _, name = line.partition(" ")
    print("c", cid[:12], name, flush=True)
prev, allowed, cgroup, pname = {}, {}, {}, {}
while True:
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    seen, out = {}, []
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            tids = os.listdir(f"/proc/{pid}/task")
        except OSError:
            continue
        for tid in tids:
            try:
                st = slurp(f"/proc/{pid}/task/{tid}/stat")
            except OSError:
                continue
            r = st.rfind(")")
            f = st[r + 2:].split()
            ticks = int(f[11]) + int(f[12])
            key = (pid, tid)
            seen[key] = ticks
            used = ticks - prev.get(key, ticks)
            if used <= 0:
                continue
            try:
                if key not in allowed:
                    allowed[key] = re.search(r"^Cpus_allowed_list:\s*(\S+)", slurp(f"/proc/{pid}/task/{tid}/status"), re.M).group(1)
                if pid not in cgroup:
                    cg = slurp(f"/proc/{pid}/cgroup")
                    m = re.search(r"docker-([0-9a-f]{12})[0-9a-f]*\.scope", cg)
                    cgroup[pid] = m.group(1) if m else (cg.strip().rsplit("/", 1)[-1] or "-")
                    pname[pid] = slurp(f"/proc/{pid}/comm").strip()
            except (OSError, AttributeError):
                continue
            out.append(f"t {tid} {pid} {used} {f[36]} {allowed[key]} {cgroup[pid]} {pname[pid]}/{st[st.find('(') + 1:r]}")
    prev = seen
    print(f"== {now}", *out, sep="\n", flush=True)
    time.sleep(2)
PY
thread_sampler=$!
# At exit, whatever the path: a verdict if none was written, and then the log's last line before it goes to the playbook
# too, since that line is why. Then a few more samples (x16-run.sh waited 3 s too), the samplers stopped (timeout passes
# the signal on to its whole process group), the end line, and the verdict, switch, fence and sanity lines for the
# playbook. Every line in the log is fixed text or passed through drop(), so the last one is safe to send.
finish() {
  local rc=$?
  if ! grep -q '^== verdict:' "$log"; then
    echo "stopped after: $(tail -n 1 "$log")" >&3
    echo "== verdict: INVALID: stopped before a verdict (the line above says why)"
  fi
  sleep 3
  kill "$cpu_sampler" "$gpu_sampler" "$gpuq_sampler" "$thread_sampler" 2>/dev/null || true
  wait "$cpu_sampler" "$gpu_sampler" "$gpuq_sampler" "$thread_sampler" 2>/dev/null || true
  echo "== end $label $(date -u +%FT%TZ)"
  grep -m 1 '^== verdict:' "$log" >&3 || true
  grep -m 1 '^switch lines: ' "$log" >&3 || true
  grep -m 1 '^fence: ' "$log" >&3 || true
  grep -m 1 '^Sanity checks: ' "$log" >&3 || true
  exit "$rc"
}
trap finish EXIT
# The fence check, "fence" above. For a fence arm the playbook set it in the task before this one. EffectiveCPUs is what
# the kernel applies.
cpuset() { tr ',' '\n' <<<"$1" | awk -F- 'NF { for (i = $1; i <= (NF > 1 ? $2 : $1); i++) print i }' | sort -nu | paste -sd, -; }
cs=$(docker ps --no-trunc --format '{{.ID}} {{.Names}}')
bad=""
n_all=0
n_other=0
while read -r id name <&4; do
  n_all=$((n_all + 1))
  if [ "$name" != strata ] && [ "$fence" != - ]; then
    n_other=$((n_other + 1))
    e=$(systemctl show "docker-$id.scope" -p EffectiveCPUs --value)
    [ "$(cpuset "$e")" = "$(cpuset "$fence")" ] || bad="$bad $name EffectiveCPUs=${e:-none};"
  else
    a=$(systemctl show "docker-$id.scope" -p AllowedCPUs --value)
    [ -z "$a" ] || bad="$bad $name AllowedCPUs=$a;"
  fi
done 4<<<"$cs"
[ -z "$bad" ] || { echo "the fence is not as the arm says ($fence):$bad stopping"; exit 1; }
if [ "$fence" != - ]; then echo "fence: $fence, the EffectiveCPUs of all $n_other other containers; Strata's scope unfenced"
else echo "fence: none, AllowedCPUs unset on all $n_all containers"; fi
# ---- x16-run.sh lines 86-220, "sudo " removed: begin
o=/mnt/data/strata/bench-$label
ref=/mnt/data/strata/bench-sweep-w12pa/README.md
elog=/mnt/data/strata/state/strata/launch/docker.engine.log
for f in "$o" "$o.log"; do [ ! -e "$f" ] || { echo "refusing: $f exists"; exit 1; }; done
k=$(sed -n 's/^STRATA_API_KEY=//p' /opt/docker-compose/.env)
p=${k:0:10}
[ "${#p}" -eq 10 ] || { echo "no 10-character key prefix: stopping before any log line is read"; exit 1; }
# Lines holding the key's prefix are dropped from everything printed. grep -v exits 1 when it prints nothing.
drop() { grep -vF -f <(printf '%s\n' "$p") || true; }
echo "load $(cut -d' ' -f1-3 /proc/loadavg)"
for _ in $(seq 120); do
  h=$(docker inspect strata --format '{{.State.Health.Status}}' 2>/dev/null || echo none)
  [ "$h" = healthy ] && break
  sleep 5
done
echo "health $h $(date -u +%FT%TZ)"
echo "container started $(docker inspect strata --format '{{.State.StartedAt}}')"
[ "$h" = healthy ] || { echo "Strata is not healthy after 10 min: stopping"; exit 1; }

# The current engine's start: its last CPU-pool line. Only fixed-format engine lines are printed, prefix lines dropped.
n=$(grep -n '^strata generate: CPU pool tasks/phase: ' "$elog" | tail -n 1 | cut -d: -f1)
[ -n "$n" ] || { echo "no CPU pool start line in the engine log: stopping"; exit 1; }
pv=$(grep -n '^strata generate: CPU pool tasks/phase: ' "$elog" | tail -n 2 | head -n 1 | cut -d: -f1)
echo "== start-up lines (engine log line $n)"
{ sed -n "$n,$((n + 30))p" "$elog" \
  | grep -oE '^strata generate: (CPU pool tasks/phase: [0-9]+ \((automatic|capped by rows)\), participating threads: [0-9]+|CPU pool: [0-9]+ workers by default|[0-9]+ pool workers on logical processors [0-9,]+, the host thread on [0-9]+|expert cache auto: [0-9.]+ GiB free, [0-9]+ MiB reserved|expert cache [0-9]+ slots, [0-9.]+ GiB of VRAM)' \
  | drop; } || true
{ sed -n "$((n > 60 ? n - 60 : 1)),$((n - 1))p" "$elog" | grep -oE -- '^strata (cpu pool: --pool-cores: [a-z ,.;:()0-9-]+|generate: --pool-cores: [a-z ,.;:()0-9-]+)' | drop; } || true
pl=$({ head -n "$n" "$elog" | grep -n '^strata generate: PCIe probe: ' | tail -n 1 | cut -d: -f1; } || true)
if [ -n "$pl" ]; then
  echo "last PCIe probe before it (line $pl): $({ sed -n "${pl}p" "$elog" | grep -oE '^strata generate: PCIe probe: [0-9.]+ GB/s host->device|-> pcie_frac [0-9.]+ \(default [0-9.]+\)|the canonical pack starts at pcie_frac [0-9.]+' | drop | tr '\n' ' '; } || true)"
  [ "$pv" = "$n" ] || [ "$pl" -gt "$pv" ] || echo "WARNING: that probe line comes before the previous start (line $pv)"
else
  echo "last PCIe probe before it: none"
fi
auto=$({ tail -n +"$n" "$elog" | grep -c '^strata serve: PCIe share: '; } || true)
echo "PCIe share lines after it (PcieAuto): $auto"
{ tail -n +"$n" "$elog" | grep -oE '^strata serve: PCIe share: (start [0-9.]+ from [0-9]+ pool workers \(assumed [0-9]+ GB/s of expert bytes\)( and the [0-9.]+ GB/s link)?|the CPU pool takes [0-9]+ us per missed expert \([0-9.]+ GB/s of expert bytes\), the link [0-9.]+ GB/s -> pcie_frac [0-9.]+ \(was [0-9.]+|stage [0-9]+ \(link [0-9.]+ GB/s\) -> pcie_frac [0-9.]+)' | drop; } || true
got=$({ sed -n "$n,$((n + 4))p" "$elog" | grep -oE '^strata generate: [0-9]+ pool workers on' | grep -oE '[0-9]+'; } || true)
[ "$got" = 12 ] || { echo "the engine runs '$got' workers, not 12: stopping"; exit 1; }
[ "$auto" -ge 1 ] || { echo "PcieAuto is off (no share line after the start): stopping"; exit 1; }
prof=$({ docker inspect strata --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -cE '^(STRATA_DECODE_TIMING|STRATA_VERIFY_PROFILE)=1$'; } || true)
[ "$prof" = 2 ] || { echo "the profiling switches are not both in the container's environment: stopping"; exit 1; }
echo "profiling switches: on"
smax=$({ docker inspect strata --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -E '^STRATA_PCIE_SHARE_MAX=' | cut -d= -f2; } || true)
echo "STRATA_PCIE_SHARE_MAX: ${smax:-unset}"
if [ -n "$cap" ]; then
  { [ -n "$smax" ] && awk -v a="$smax" -v b="$cap" 'BEGIN { exit !(a + 0 == b + 0) }'; } || { echo "STRATA_PCIE_SHARE_MAX is '${smax:-unset}', not $cap: stopping"; exit 1; }
  st=$({ tail -n +"$n" "$elog" | grep -oE '^strata serve: PCIe share: start [0-9.]+' | tail -n 1 | grep -oE '[0-9.]+$'; } || true)
  awk -v a="${st:--1}" -v b="$cap" 'BEGIN { exit !(a + 0 == b + 0) }' || { echo "PcieAuto started at '${st:-none}', not the cap $cap: stopping"; exit 1; }
  echo "cap: PcieAuto started at $st"
else
  [ -z "$smax" ] || { echo "STRATA_PCIE_SHARE_MAX is set ($smax) without cap=: stopping"; exit 1; }
fi
if [ "$envs" != "-" ]; then
  cenv=$(docker inspect strata --format '{{range .Config.Env}}{{println .}}{{end}}')
  for pair in $(printf '%s' "$envs" | tr ',' ' '); do
    grep -qxF "$pair" <<<"$cenv" || { echo "the container's environment has no $pair: stopping"; exit 1; }
  done
  unset cenv
  echo "env as expected: $envs"
fi
# The switches' start-up lines, from this start only: from its pool line to its first timing line or the next start's PCIe
# probe. In all 63 starts in the log on 2026-12-08 the line came 25-27 lines after the pool line, before the first timing line
# (tasks/2026-12-08-strata-speed.md). STRATA_PCIE_BALANCE=1 prints no start-up line in serve: env= is its only check.
sw=$({ awk -v e="$n" 'NR > e + 300 { exit } NR >= e { if (NR > e && (/^strata decode timing: / || /^strata generate: PCIe probe: /)) exit; print }' "$elog" \
  | grep -oE '^strata (serve|generate): (STRATA_ROUTE_TAIL_SKIP=[0-9]+ is ON|#4870 mid-coverage expert cache \([0-9]+ of [0-9]+ slots, [0-9.]+%\): adaptive defaults every [0-9]+ -> [0-9]+, swaps [0-9]+ -> [0-9]+, decay [0-9.]+ -> [0-9.]+)' \
  | drop; } || true)
echo "switch lines: $(printf '%s\n' "${sw:-none}" | paste -sd '|' -)"
if [ "$tailskip" = on ]; then grep -q 'STRATA_ROUTE_TAIL_SKIP=[0-9]* is ON' <<<"$sw" || { echo "tail skip is not on: stopping"; exit 1; }; fi
if [ "$tailskip" = off ]; then ! grep -q 'STRATA_ROUTE_TAIL_SKIP=[0-9]* is ON' <<<"$sw" || { echo "tail skip is on: stopping"; exit 1; }; fi
if [ "$adaptmid" = on ]; then grep -q '#4870 mid-coverage' <<<"$sw" || { echo "the #4870 defaults are not on: stopping"; exit 1; }; fi
if [ "$adaptmid" = off ]; then ! grep -q '#4870 mid-coverage' <<<"$sw" || { echo "the #4870 defaults are on: stopping"; exit 1; }; fi
# The engine's own argv: the only process on the A4000 is Strata's engine (pre-flight, 2026-12-07 22:09), so nvidia-smi gives
# its PID.
pid=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | head -n 1 | tr -d ' ')
flags=$(cat "/proc/$pid/cmdline" | tr '\0' '\n' \
  | awk 'f { print prev " " $0; f = 0; next } /^--(adapt-every|adapt-swaps|adapt-decay|draft|draft-conf|draft-costs|spec|spec-min-p|pcie-frac|pool-workers|pool-tasks|ple-io|kv-resident|batch)$/ { prev = $0; f = 1 }' \
  | drop)
echo "engine flags (pid $pid): $(printf '%s\n' "$flags" | tr '\n' ';')"
fv() { printf '%s\n' "$flags" | awk -v k="$1" '$1 == k { print $2; f = 1 } END { if (!f) print "-" }'; }
got_adapt="$(fv --adapt-every)/$(fv --adapt-swaps)/$(fv --adapt-decay)"
[ "$got_adapt" = "-/-/-" ] || { echo "the engine's adapt flags are $got_adapt, not -/-/-: stopping"; exit 1; }
[ "$(fv --pcie-frac)" = "-" ] || { echo "the engine has --pcie-frac, which turns PcieAuto off: stopping"; exit 1; }
# Requests this engine decoded before the bench. Every start makes one of its own, a 1-window, 1-token decode, which can
# come a moment after "healthy" (it fell inside v13a's bench): wait up to 2 min for it, so it lands before the bench
# starts (tasks/2026-12-07-strata-x16-perf.md, v13a). Since 0.1.7x the conversation cache also serves a second bench's
# prompts from the first's, which the bench rejects (x16b).
for _ in $(seq 60); do
  prior=$({ tail -n +"$n" "$elog" | grep -c '^strata decode timing: '; } || true)
  [ "$prior" -ge 1 ] && break
  sleep 2
done
echo "decode timing lines on this engine before the bench: $prior"

off=$(stat -c %s "$elog")
echo "engine log from byte $off"
rc=0
docker exec strata sh -c "taskset -c 13-23 strata bench run --url http://127.0.0.1:8080 --out /data/bench-$label > /data/bench-$label.log 2>&1" || rc=$?
echo "bench exit $rc $(date -u +%FT%TZ)"
# grep -c exits 1 on a zero count, so this pipeline runs without pipefail; the pattern goes in on stdin, not argv.
count() { ( set +o pipefail; printf '%s\n' "$1" | grep -rcF -f /dev/stdin "$o" "$o.log" | awk -F: '{s += $NF} END {print s + 0}' ); }
n_k=$(count "$k")
n_p=$(count "$p")
echo "key copies $n_k, prefix copies $n_p"
[ "$n_k" -eq 0 ] && [ "$n_p" -eq 0 ] || { echo "the key or its prefix is in the output: nothing printed"; echo "== verdict: INVALID: key or prefix in the output"; exit 1; }
rl=$({ grep -E 'Status: |^- (Strata commit|GPU|OS|Model|Files|Sampling): |^- Context |^\| (short|prompt-4k|prompt-16k) \||^Sanity checks:' "$o/README.md" | drop; } 2>/dev/null || true)
if [ -n "$rl" ]; then printf '%s\n' "$rl"; else echo "no bench README lines"; fi
echo "$({ grep -oE 'corpus `[0-9a-f]+\.\.\.`' "$o/README.md" | head -n 1; } 2>/dev/null || true)"
for key in Model Files; do
  a=$({ grep -E "^- $key: " "$o/README.md" | head -n 1; } 2>/dev/null || true)
  b=$({ grep -E "^- $key: " "$ref" | head -n 1; } 2>/dev/null || true)
  if [ -z "$b" ]; then echo "model check, $key: November's w12pa report has no such line"
  elif [ "$a" = "$b" ]; then echo "model check, $key: same as November's w12pa"
  else printf '%s\n' "model check, $key: DIFFERENT; November's w12pa: $b" | drop; fi
done
echo "== engine profile lines from this bench"
{ tail -c +"$((off + 1))" "$elog" | grep -E '^strata decode (timing: |GPU stages \(ms/window\))' | drop; } || true
nt=$({ tail -c +"$((off + 1))" "$elog" | grep -c '^strata decode timing: '; } || true)
echo "decode timing lines: $nt (the bench makes 22)"
echo "PCIe share lines during the bench: $({ tail -c +"$((off + 1))" "$elog" | grep -c '^strata serve: PCIe share: '; } || true)"
{ tail -c +"$((off + 1))" "$elog" | grep -oE '^strata serve: PCIe share: (the CPU pool takes [0-9]+ us per missed expert \([0-9.]+ GB/s of expert bytes\), the link [0-9.]+ GB/s -> pcie_frac [0-9.]+ \(was [0-9.]+|stage [0-9]+ \(link [0-9.]+ GB/s\) -> pcie_frac [0-9.]+)' | drop; } || true
why=""
[ "$rc" -eq 0 ] || why="$why bench exit $rc;"
grep -q 'Status: complete' "$o/README.md" 2>/dev/null || why="$why not complete;"
grep -q '^Sanity checks: \*\*12 of 12\*\*' "$o/README.md" 2>/dev/null || why="$why sanity not 12 of 12;"
[ "$nt" = 22 ] || why="$why $nt timing lines, not 22;"
grep -qE "^- Strata commit: \`${ecommit}[0-9a-f]*\`; engine $(printf '%s' "$eengine" | sed 's/\./\\./g');" "$o/README.md" 2>/dev/null \
  || why="$why not Strata $ecommit with engine $eengine;"
if [ -n "$cap" ]; then
  last=$({ tail -n +"$n" "$elog" | grep -oE '^strata serve: PCIe share: (start [0-9.]+|.*-> pcie_frac [0-9.]+)' | tail -n 1 | grep -oE '[0-9.]+$'; } || true)
  echo "share at the end: ${last:-none}"
  awk -v a="${last:--1}" -v b="$cap" 'BEGIN { exit !(a + 0 == b + 0) }' || why="$why the share ended at ${last:-none}, not the cap $cap;"
fi
if [ -z "$why" ]; then echo "== verdict: VALID"; else echo "== verdict: INVALID:$why"; fi
# ---- x16-run.sh lines 86-220: end
