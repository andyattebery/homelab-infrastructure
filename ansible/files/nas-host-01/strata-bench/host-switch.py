#!/usr/bin/env python3
"""A host-side switch for playbook-media-01-strata-bench.yaml (arms.yaml, host_switch), on nas-host-01. The playbook runs
it as root through ansible.builtin.script, delegated to nas-host-01.

  host-switch.py <show|set|check|clear> <switch|-> <vmid> <sysfs root> <qemu-server dir>

  show   two lines for the playbook's state reads; production's are
           host VM threads off some CPUs: none
           host scaling_max_freq: cpuinfo_max_freq on all <n> CPUs
  set    applies <switch>, then checks it as check does
  check  one "host: ..." line; exit 1 unless the host is in <switch>'s state, or production's for "-"
  clear  every thread of every running VM back on all online CPUs, and every CPU's scaling_max_freq back to its
         cpuinfo_max_freq. It changes only what differs, prints what it changed, and then checks for production.

<switch>:
  pin         VM <vmid>'s vCPUs 0-12 (Strata's host thread on 0 and its pool on 1-12) one per physical core, dealt
              round-robin over the L3 groups, each on its core's first CPU; every other thread of every running VM on
              the cores left over, both of their CPUs. So no VM thread shares a core with one of the 13.
  clock<MHz>  every online CPU's scaling_max_freq at <MHz> MHz, as clock2800. A probe, never a setting.

Runtime state only, through taskset and sysfs's scaling_max_freq: a reboot undoes both, and a VM's restart its threads'.
io_uring's workers (iou-wrk-*) are created with every CPU allowed whatever their process's mask, so a pin check counts
them apart instead of failing on them. A thread that ends during a run is skipped. Exit 1 on any other failure.
"""
import collections
import os
import re
import subprocess
import sys

PIN = 13
TOLERATED = re.compile(r"iou-wrk-[0-9]+")


def expand(spec):
    out = set()
    for part in spec.strip().split(","):
        if part:
            a, _, b = part.partition("-")
            out.update(range(int(a), int(b or a) + 1))
    return out


def listed(cpus):
    """A CPU list as taskset prints one: a run of three or more as a range, so all 32 CPUs are 0-31."""
    cpus, out, i = sorted(cpus), [], 0
    while i < len(cpus):
        j = i
        while j + 1 < len(cpus) and cpus[j + 1] == cpus[j] + 1:
            j += 1
        out.append(f"{cpus[i]}-{cpus[j]}" if j - i >= 2 else ",".join(str(c) for c in cpus[i:j + 1]))
        i = j + 1
    return ",".join(out)


def read(path):
    with open(path) as f:
        return f.read().strip()


def vm_threads(qd):
    """(vmid, tid, name) for every thread of every running VM."""
    out = []
    for f in sorted(os.listdir(qd)):
        if not f.endswith(".pid"):
            continue
        try:
            pid = read(os.path.join(qd, f))
            tids = os.listdir(f"/proc/{pid}/task")
        except OSError:
            continue
        for tid in sorted(tids, key=int):
            try:
                out.append((f[:-4], tid, read(f"/proc/{pid}/task/{tid}/comm")))
            except OSError:
                pass
    return out


def affinity(tid):
    """The thread's allowed CPUs, or None when it has ended."""
    r = subprocess.run(["taskset", "-pc", tid], capture_output=True, text=True)
    m = re.search(r"current affinity list: (\S+)", r.stdout)
    return expand(m.group(1)) if r.returncode == 0 and m else None


def pin_layout(online, core, l3):
    """vCPU -> its CPU for vCPUs 0..PIN-1, and the CPUs of the cores left over."""
    groups = sorted(set(l3.values()), key=lambda g: min(expand(g)))
    cores = {g: sorted({core[c] for c in online if l3[c] == g}) for g in groups}
    pin = {}
    for v in range(PIN):
        g = groups[v % len(groups)]
        k = v // len(groups)
        if k >= len(cores[g]):
            sys.exit(f"L3 group {g} has no core left for vCPU {v}")
        pin[v] = cores[g][k]
    spare = {c for c in online if core[c] not in pin.values()}
    if not spare:
        sys.exit("no core is left over for the other threads")
    return pin, spare


def main():
    if len(sys.argv) != 6:
        sys.exit("usage: host-switch.py <show|set|check|clear> <switch|-> <vmid> <sysfs root> <qemu-server dir>")
    action, sw, vmid, sysroot, qd = sys.argv[1:]
    if action not in ("show", "set", "check", "clear") or not re.fullmatch(r"-|pin|clock[0-9]{3,4}", sw) \
            or not vmid.isdigit() or (action == "set" and sw == "-"):
        sys.exit("action is show, set, check or clear; switch is -, pin or clock<MHz>, and set needs one; vmid a number")
    cpu = f"{sysroot}/devices/system/cpu"
    online = expand(read(f"{cpu}/online"))
    core = {c: min(expand(read(f"{cpu}/cpu{c}/topology/thread_siblings_list"))) for c in online}
    l3 = {c: read(f"{cpu}/cpu{c}/cache/index3/shared_cpu_list") for c in online}
    freq = lambda c, k: int(read(f"{cpu}/cpu{c}/cpufreq/{k}"))
    pin, spare = pin_layout(online, core, l3)

    def is_pinned_vcpu(v, name):
        m = re.fullmatch(r"CPU ([0-9]+)/KVM", name)
        return int(m.group(1)) if m and v == vmid and int(m.group(1)) < PIN else None

    if action == "show":
        off = collections.Counter()
        for v, tid, name in vm_threads(qd):
            a = affinity(tid)
            if a is not None and a != online:
                off[v] += 1
        print("host VM threads off some CPUs: " + (", ".join(f"VM {v} {n}" for v, n in sorted(off.items())) or "none"))
        capped = [(c, freq(c, "scaling_max_freq")) for c in sorted(online)
                  if freq(c, "scaling_max_freq") != freq(c, "cpuinfo_max_freq")]
        if capped:
            sample = ", ".join(f"{c}={f}" for c, f in capped[:4]) + (", ..." if len(capped) > 4 else "")
            print(f"host scaling_max_freq: below cpuinfo_max_freq on {len(capped)} of {len(online)} CPUs ({sample})")
        else:
            print(f"host scaling_max_freq: cpuinfo_max_freq on all {len(online)} CPUs")
        return

    if action == "set":
        if sw == "pin":
            for v, tid, name in vm_threads(qd):
                k = is_pinned_vcpu(v, name)
                target = {pin[k]} if k is not None else spare
                r = subprocess.run(["taskset", "-pc", listed(target), tid], capture_output=True, text=True)
                if r.returncode != 0 and os.path.exists(f"/proc/{tid}") and k is not None:
                    sys.exit(f"taskset failed on VM {v} {name}: {r.stderr.strip()}")
        else:
            mhz = int(sw[5:])
            for c in sorted(online):
                with open(f"{cpu}/cpu{c}/cpufreq/scaling_max_freq", "w") as f:
                    f.write(f"{mhz * 1000}\n")

    if action == "clear":
        moved = 0
        for v, tid, name in vm_threads(qd):
            a = affinity(tid)
            if a is not None and a != online:
                subprocess.run(["taskset", "-pc", listed(online), tid], capture_output=True, text=True)
                moved += 1
        reset = 0
        for c in sorted(online):
            if freq(c, "scaling_max_freq") != freq(c, "cpuinfo_max_freq"):
                with open(f"{cpu}/cpu{c}/cpufreq/scaling_max_freq", "w") as f:
                    f.write(f"{freq(c, 'cpuinfo_max_freq')}\n")
                reset += 1
        print(f"host clear: {moved} VM threads back on all CPUs, {reset} CPUs back to cpuinfo_max_freq")
        sw = "-"

    # check: the pin part, then the clock part.
    bad, tolerated, others = [], [], 0
    for v, tid, name in vm_threads(qd):
        a = affinity(tid)
        if a is None:
            continue
        k = is_pinned_vcpu(v, name)
        want = online if sw != "pin" else ({pin[k]} if k is not None else spare)
        if k is None and sw == "pin":
            others += 1
        if a != want:
            (tolerated if TOLERATED.fullmatch(name) else bad).append(f"VM {v} {name}={listed(a)}")
    maxes = collections.Counter(freq(c, "scaling_max_freq") for c in online)
    if sw.startswith("clock"):
        want_khz = int(sw[5:]) * 1000
        clock_ok = all(abs(f - want_khz) <= 50000 for f in maxes)
    else:
        clock_ok = all(freq(c, "scaling_max_freq") == freq(c, "cpuinfo_max_freq") for c in online)
    if len(maxes) == 1:
        clock_text = f"{next(iter(maxes))} on all {len(online)} CPUs"
    else:
        clock_text = ", ".join(f"{f} on {n} CPUs" for f, n in sorted(maxes.items()))
    if sw == "pin":
        line = (f"host: pin: VM {vmid} vCPUs 0-{PIN - 1} on CPUs {','.join(str(pin[v]) for v in range(PIN))}; "
                f"{others} other VM threads on {listed(spare)}")
    elif sw.startswith("clock"):
        line = f"host: {sw}: scaling_max_freq {clock_text}"
    else:
        line = f"host: production: no VM thread pinned, scaling_max_freq {clock_text}"
    if tolerated:
        line += f"; {len(tolerated)} io_uring workers on other CPUs"
    print(line)
    if bad or not clock_ok:
        parts = bad[:6] + (["..."] if len(bad) > 6 else []) + ([] if clock_ok else [f"scaling_max_freq {clock_text}"])
        print(f"host: not as {sw} says: " + "; ".join(parts))
        sys.exit(1)


main()
