#!/usr/bin/env bash
# Where a VM's vCPU threads run on nas-host-01, sampled every ~2 s, for playbook-nas-host-01-vcpu-placement.yaml. The
# playbook runs it as root through ansible.builtin.script. It reads /proc and /sys, and writes only <rundir>.
#   usage: sample.sh <vmid> <seconds> <rundir>
# <rundir>/samples starts with the host's topology and the running VMs' QEMU processes:
#   topo <cpu> <its core's CPUs> <its L3's CPUs>   one line per host CPU, from /sys/devices/system/cpu
#   qemu <vmid> <pid>                              one line per running VM, from /var/run/qemu-server/<vmid>.pid
#   vm <vmid> <pid>                                the VM sampled
# then, every ~2 s until <seconds> have passed:
#   == <UTC time, ms>
#   v <vcpu> <tid> <cpu> <state> <run ns> <wait ns> <timeslices> <involuntary switches> <migrations>
#       one line per vCPU thread of the VM, by its name "CPU <vcpu>/KVM": the last CPU and the state (stat fields 39
#       and 3), then schedstat (time on a CPU, time runnable on a queue, timeslices), status's
#       nonvoluntary_ctxt_switches and sched's se.nr_migrations. The counters are cumulative since the thread started.
#   r <pid> <tid> <cpu> <name>
#       every thread on the host in state R at that moment, running or queued on that CPU, from one ps snapshot;
#       the sampler's own ps and awk left out
#   cpu... the host's /proc/stat cpu lines
# and "== end <UTC time>" when it finishes. Exit 1 if the VM isn't running, has no vCPU threads, or <rundir> exists.
set -euo pipefail
[ "$#" -eq 3 ] || { echo "usage: sample.sh <vmid> <seconds> <rundir>"; exit 1; }
vmid=$1
secs=$2
d=$3
[[ "$vmid" =~ ^[0-9]+$ ]] || { echo "vmid is a number"; exit 1; }
[[ "$secs" =~ ^[0-9]+$ ]] && [ "$secs" -ge 4 ] && [ "$secs" -le 3600 ] || { echo "seconds is 4-3600"; exit 1; }
[[ "$d" =~ ^/[A-Za-z0-9._/-]+$ ]] || { echo "rundir is an absolute path"; exit 1; }
[ ! -e "$d" ] || { echo "refusing: $d exists"; exit 1; }
pidf=/var/run/qemu-server/$vmid.pid
[ -r "$pidf" ] || { echo "VM $vmid is not running: no $pidf"; exit 1; }
read -r pid < "$pidf"
[ -d "/proc/$pid/task" ] || { echo "VM $vmid's QEMU process $pid is gone"; exit 1; }
# The vCPU threads live as long as the VM, so they are listed once.
declare -A tid_of
for t in /proc/"$pid"/task/*; do
  read -r comm < "$t/comm" || continue
  if [[ "$comm" =~ ^CPU\ ([0-9]+)/KVM$ ]]; then tid_of[${BASH_REMATCH[1]}]=${t##*/}; fi
done
[ "${#tid_of[@]}" -gt 0 ] || { echo "VM $vmid has no CPU <n>/KVM threads"; exit 1; }
mapfile -t vcpus < <(printf '%s\n' "${!tid_of[@]}" | sort -n)
mkdir -m 700 "$d"
exec >"$d/samples" </dev/null
for c in /sys/devices/system/cpu/cpu[0-9]*; do
  read -r core < "$c/topology/thread_siblings_list"
  read -r l3 < "$c/cache/index3/shared_cpu_list"
  echo "topo ${c##*cpu} $core $l3"
done
for f in /var/run/qemu-server/*.pid; do
  read -r p < "$f"
  v=${f##*/}
  echo "qemu ${v%.pid} $p"
done
echo "vm $vmid $pid"
end=$((SECONDS + secs))
while [ "$SECONDS" -lt "$end" ]; do
  echo "== $(date -u +%FT%T.%3NZ)"
  for v in "${vcpus[@]}"; do
    t=/proc/$pid/task/${tid_of[$v]}
    read -r st < "$t/stat"
    # After the name, which holds a space: field 3 is index 0, field 39 index 36.
    read -ra f <<<"${st##*) }"
    read -r run wait slices < "$t/schedstat"
    # Each multi-line file in one read: line by line, bash's read seeks back after every line, and a seek makes the
    # kernel rebuild the file with newer counters, so lines can tear (one of 240 did in the first dry run).
    mapfile -t lines < "$t/status"
    inv=-
    for l in "${lines[@]}"; do [[ "$l" != nonvoluntary_ctxt_switches:* ]] || inv=${l##*[[:space:]]}; done
    mapfile -t lines < "$t/sched"
    mig=-
    for l in "${lines[@]}"; do [[ "$l" != se.nr_migrations* ]] || mig=${l##*[[:space:]]}; done
    echo "v $v ${tid_of[$v]} ${f[36]} ${f[0]} $run $wait $slices $inv $mig"
  done
  ps -eLo pid=,tid=,psr=,stat=,comm= \
    | awk '$4 ~ /^R/ && $5 != "ps" && $5 != "awk" { printf "r %s %s %s", $1, $2, $3; for (i = 5; i <= NF; i++) printf " %s", $i; print "" }'
  grep '^cpu' /proc/stat
  sleep 2
done
echo "== end $(date -u +%FT%T.%3NZ)"
