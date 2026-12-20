#!/usr/bin/env python3
"""Stand-in for a VM's QEMU process on nas-host-01, for tests/strata-bench/: a process whose threads carry QEMU's thread
names, "CPU <n>/KVM" for each vCPU and any others given, so that host-switch.py finds them in /proc as on the host.

  fake-qemu.py <vCPUs> [other thread names...]

Each thread names itself through /proc/self/task/<tid>/comm. It sleeps until killed."""
import sys
import threading
import time

names = [f"CPU {i}/KVM" for i in range(int(sys.argv[1]))] + sys.argv[2:]
ready = threading.Barrier(len(names) + 1)


def run(name):
    with open(f"/proc/self/task/{threading.get_native_id()}/comm", "w") as f:
        f.write(name)
    ready.wait()
    while True:
        time.sleep(3600)


for n in names:
    threading.Thread(target=run, args=(n,), daemon=True).start()
ready.wait()
while True:
    time.sleep(3600)
