# vm-host-02 CPU upgrade research (2026-12-18)

vm-host-02 is a Dell OptiPlex 3070 Micro with an i3-9100T (4 cores, 4 threads, 35 W) and Dell's
65 W adapter. Two questions:
- Can its TDP be set, so that a regular 65 W desktop CPU could replace a T part?
- Which CPUs can it take?

This folder is the record.

## Bottom line

- **The BIOS can't set the TDP.**
  - Dell's 3070 Micro Setup has no PL1, PL2, TDP, cTDP or thermal-mode option.
  - Its only CPU-power settings are Turbo Boost on/off, the number of active cores,
    Hyper-Threading, C-States, SpeedStep and Speed Shift.
- **Don't fit a 65 W CPU.**
  - Linux can write PL1/PL2 through RAPL, unless the BIOS has locked them. Whether Dell locks them
    on this board is unknown.
  - Even unlocked, Linux applies the cap only after boot. [I] Until then the CPU runs on the
    BIOS's limits.
  - Dell lists no 65 W CPU for the 3070 Micro. Its adapter is 65 W, specified for a 35 W CPU,
    while a 65 W part's hardware-default short-term limit (PL2) is 81.25 W.
  - Dell's own 65 W Micros of this family were different hardware: a different board, a copper
    heatsink with a 12 V fan, and a 130 W adapter.
  - No report was found of a 65 W CPU fitted to a 3070, 5070 or 7070 Micro built for 35 W.
- **There's little to save anyway.**
  - At asking prices the i7-9700T overlaps the i7-9700, and the i5-9500T costs a little less
    than the i5-9500.
  - Only the i9 pair differs, by about $50–70. [I] Held to 35 W, an i9-9900 should perform about
    like the i9-9900T, so the saving buys nothing.
- **Pick: an i7-9700T.**
  - Measured, the failover load doesn't need an upgrade. The HA guests plus vm-host-02's own load
    came to 2.5 busy cores at p99 over two weeks (busiest minute 4.6), which six cores carry with
    room.
  - The payoff is claude-01, the everyday job:
    - about 14% more per thread than the i3;
    - a stepping not affected by Meltdown or L1TF ([I] nor MDS), so their kernel mitigations don't
      run.
  - It's on Dell's list, at about $80–150 asking, and its 8 cores leave claude-01 room through a
    failover.
  - **Cheaper, with the same per-thread gain:** an i5-9600T, though Dell doesn't list it for this
    model.
  - **The 8th-gen i7-8700T:** its extra threads would go unused at the measured load.
  - The argument is under "Decision".

## Decision: which CPU

**The question.** Which CPU replaces the i3-9100T?

**What the workload needs.** From Prometheus, read 2026-12-18: busy cores over 1-minute samples.
Detail and queries: [failover-load.md](failover-load.md).

| Load | avg | p95 | p99 | Busiest minute | Window |
|---|---|---|---|---|---|
| The three HA guests, on vm-host-01 | 1.29 | 1.78 | 2.20 | 4.03 | 12-03 to 12-18 |
| vm-host-02's own load, before claude-01 | 0.23 | 0.24 | 0.39 | 1.15 | 12-04 to 12-18 10:00 |
| Failover estimate: the two above, minute by minute | 1.52 | 2.03 | 2.51 | 4.55 | 12-04 to 12-18 10:00 |
| claude-01, since it started | 0.08 | 0.06 | 0.90 | 1.03 | 12-18 12:39 to 15:22 |

- **vCPUs at a failover:** 14 in all.
  - docker-01 4
  - homeassistant 4
  - network-01 2
  - claude-01 4
- **No real failover to measure.**
  - Prometheus keeps 15 days, and vm-host-01 last rebooted on 2026-11-05.
  - The estimate adds the guests' own load on vm-host-01 to vm-host-02's.
- **Left out of the estimate:**
  - **Ceph's active mgr and MDS.** They run on vm-host-01 and move to a standby when it goes down;
    vm-host-02 holds a standby of each. [I] About 0.1 core: vm-host-01's load outside its guests is
    ~0.3 cores, against vm-host-02's 0.23.
  - **Ceph recovery work,** if vm-host-01's OSD is marked out while it is down.
- **The rest of vm-host-01's load is vdesktop-01** (LXC 120, ~1.56 cores on average). It isn't
  HA-managed, so it stops with vm-host-01 rather than moving here.
- **The failover estimate on each CPU:**

  | | p99 | Busiest minute |
  |---|---|---|
  | 4 threads (the i3) | 63% | over capacity |
  | 6 cores | 42% | 76% |
  | 8 cores | 31% | 57% |
- **claude-01 is the everyday load.**
  - It has 4 vCPUs, so it can't use more than 4 cores.
  - [I] Most of what it runs (the agent itself, git, ansible) is single-threaded, so per-thread
    speed is its main lever.
  - Under contention, its `cpuunits: 50` gives the HA guests twice its share.
- **Memory:** any i5, i7 or i9 lets the installed DDR4-2666 run at 2666 instead of 2400 (Dell's
  memory spec).
- [I] The swap doesn't affect the guests or migration:
  - every Core i candidate has the same microarchitecture as both nodes' CPUs today;
  - both nodes already run the guests' `x86-64-v3` CPU model.

**i5-9500T** (6 cores, 6 threads; on Dell's list; ~$35–40 asking)
- **For:**
  - It carries the failover estimate with room: p99 42%, busiest minute 76%.
  - It's vm-host-01's CPU, and the cheapest step.
- **Against:**
  - It's no faster per thread than the i3 (PassMark single-thread 2,107 vs 2,116). claude-01 gains
    freedom from contention with the host, but no speed.
  - Its U0 stepping runs the Meltdown, L1TF and MDS mitigations (see the i7-8700T).

**i5-9600T** (6/6; not on Dell's 3070 list, but on the 5070's; ~$40–125 asking, one sale at $47)
- **For:**
  - It carries the failover estimate like the 9500T.
  - About 14% more single-thread than the i3 or the 9500T (3.9 GHz turbo): claude-01's main lever.
- **Against:**
  - Dell doesn't list it for this model. [I] It is the same U0-stepping die as the 9500T, so the
    risk is small.
  - It's U0, so it runs the same mitigations as the 9500T.
  - Asking prices are spread wide.

**i7-9700T** (8/8; on Dell's list; ~$80–150 asking)
- **For:**
  - About 14% more single-thread than the i3, like the 9600T, and 1.88× its multi-thread.
  - Its R0 stepping is not affected by Meltdown or L1TF (Intel's list). [I] Nor by MDS, if R0 is
    CPUID 906ED, as [cpu-candidates.md](cpu-candidates.md) argues.
  - [I] So none of those kernel mitigations tax claude-01's syscall-heavy work or the Ceph OSD.
  - 8 cores: claude-01 can run flat out through a failover (estimate p99 2.5 + 4 cores) without
    squeezing the guests.
  - Dell lists it for this model, which ships with this heatsink and the 65 W adapter.
- **Against:**
  - $45–110 more than the 9500T, at asking prices.
  - The failover load alone doesn't need its 8 cores.

**i7-8700T** (6 cores, 12 threads; on Dell's list; ~$70–137 asking)
- **For:**
  - 12 threads for the 14 vCPUs a failover puts here.
  - About the same total throughput as the 9700T at 35 W (PassMark multi-thread 10,203 vs 10,587).
- **Against:**
  - The extra threads would rarely be used. The failover estimate's busiest minute needed 4.6
    cores, under its 6.
  - About 5% slower per thread than the 9700T (2,298 vs 2,421; turbo 4.0 vs 4.3 GHz).
  - Its U0 stepping (CPUID 906EA) is affected by Meltdown, L1TF and MDS. Intel's fixes are
    software for Meltdown, and microcode plus software for the other two.
    - On Linux that means page-table isolation, L1D flushes on VM entry, and CPU-buffer clearing.
    - [I] Their cost falls on syscall- and VM-exit-heavy work such as the Ceph OSD. It hasn't
      been measured here.
    - vm-host-01's i5-9500T is the same stepping, so this is no worse than that node today.
  - With Hyper-Threading on, the kernel reports L1TF and MDS as "SMT vulnerable".
    - Its docs say full protection between guests needs SMT off, which would leave 6 cores and 6
      threads.
    - That matters only if a guest is untrusted.

**i9-9900T** (8/16; not on Dell's 3070 list; ~$230–290 asking)
- **For:** about 2.3× the i3's multi-thread, and 16 threads.
- **Against:**
  - Its extra threads help only if claude-01 gets more than 4 vCPUs. The failover load doesn't need
    them.
  - About 23% more multi-thread than the 9700T, for about twice its price (asking midpoints, $260
    vs $115).
  - Two users report it working in a 3070 Micro (2022), but Dell doesn't list it.
  - It's the rarest of these parts. Engineering samples and mislabelled listings are on offer.

**Recommendation: the i7-9700T.**
- **The failover load doesn't need it.** Measured, that load fits 6 cores with room, and fits the
  i3 in most minutes.
- **What it buys is claude-01, the everyday job:**
  - about 14% more per thread;
  - none of the Meltdown or L1TF mitigations to run ([I] nor MDS);
  - room to work flat out through a failover.
- **It's the biggest step on Dell's list** for this model, heatsink and adapter.
- **The i5-9600T** gets the same per-thread gain for less. It goes without the listing, the stepping
  and the extra cores.

**What would change it.**
- **claude-01's speed doesn't matter to you.**
  - Then the measurements don't call for an upgrade: the i3 carries the failover estimate at 63% at
    p99, though its busiest minutes exceed 4 cores.
  - The i5-9500T buys parity with vm-host-01 for ~$35–40.
- **An i5-9600T near its $47 sale.**
  - It gives the same per-thread gain and carries the failover load.
  - You give up Dell's listing, the R0 stepping and two cores.
- **claude-01 given more than 4 vCPUs** for parallel builds. Then the i9-9900T's 16 threads start
  to pay.
- **claude-01's real load.** Under 3 hours of it is in Prometheus. If it runs flat out for long
  stretches, 8 cores matter more.
- **Sold prices far from the asking ranges.** Sold listings weren't readable.

## If you buy one

- **Taking vm-host-02 down:**
  - Do it the way the repo documents: `ha-manager crm-command node-maintenance enable vm-host-02`
    moves claude-01 to vm-host-01 (`ansible/group_vars/prod_proxmox_cluster/vars.yaml`).
    `ha-manager crm-command node-maintenance disable vm-host-02` afterwards lets it fail back.
  - Ceph runs without vm-host-02, as at any reboot.
- **Thermal paste:** fresh, per the service manual's processor steps.
- **BIOS:**
  - No Dell release note adds CPU support. [I] Any version runs the CPUs Dell lists.
  - vm-host-02's version isn't recorded. The latest is 1.35.0.
- **Afterwards:**
  - Memory should come up at 2666. That is Dell's speed with an i5 or i7, and the installed
    modules' rating.
  - Update RackPeek's `vm-host-02`: `cpus`, `ram.mts`, and the RAM note's "2400, the CPU's
    maximum".

## Ruled out

- **A 65 W CPU with a Linux cap, 8th or 9th gen:** see "Bottom line" and
  [65w-cpus-and-power-limits.md](65w-cpus-and-power-limits.md). Dell's 8th-gen list for the Micro
  is T parts only too.
- **Turbo Boost off as a TDP cap:** TDP is defined at base clock with all cores loaded. A 65 W
  part at base clock can still draw up to about 65 W.
- **cTDP:** Intel lists cTDP-down (25 W) for the T parts only, and none for the 65 W parts. This
  BIOS has no cTDP setting anyway.
- **A 65 W heatsink:**
  - The manual's 35 W / 65 W screw note is text shared with the 7070 Micro manual [I].
  - Dell's 65 W Micro boards are different boards.
  - 65 W Micro coolers run 12 V fans, where the 35 W cooler's fan is 5 V (a Dell Community
    volunteer).
- **F-series:**
  - They have no integrated graphics, and Intel says such a CPU won't boot on a board's
    integrated video ports.
  - The Micro has no slot, and every F part is 65 W.
- **Pentium and Celeron:** 2 cores, so downgrades.
- **i3-9300T:** still 4 threads.
- **i5-9400T, i5-8500T:** six cores, but single-thread below the i3's.
- **i5-8600T:** not on Dell's list, and a slower turbo than the 9600T (3.7 vs 3.9 GHz).

## Open questions

- **Whether Dell locks PL1/PL2 on this BIOS.** It matters only if a 65 W CPU is still wanted. A
  read-only check on vm-host-02 settles it, with your OK:
  - `journalctl -k -b | grep -i 'locked by BIOS'` prints RAPL lock lines, or nothing.
  - `ls /sys/class/powercap/` prints zone names. An `intel-rapl:0` zone with no lock lines means
    unlocked.
  - `lspci -nn -s 00:04.0` prints one PCI line or nothing: the processor thermal device that MMIO
    RAPL needs.
  - None of it holds a secret.
- **A real failover's load.** None is in Prometheus's 15 days. The next vm-host-01 reboot will show
  it: run [failover-load.md](failover-load.md)'s queries over that window.
- **claude-01's load:** under 3 hours of data so far.
- **Sold prices:** eBay refuses automated reads. The ranges in [cpu-candidates.md](cpu-candidates.md)
  are asking prices.

## Files

| File | What's in it |
|---|---|
| [dell-3070-micro-platform.md](dell-3070-micro-platform.md) | Dell's documents: chipset, CPU lists for the 3070/5070/7070 Micro, memory, adapter, every BIOS power option, Dell Command \| Configure, BIOS releases, the 35 W / 65 W heatsink note |
| [65w-cpus-and-power-limits.md](65w-cpus-and-power-limits.md) | Dell's 65 W Micro hardware, field reports, adapter detection, why Turbo off isn't a cap, Linux RAPL locking, frequency caps, the Lenovo analogue |
| [cpu-candidates.md](cpu-candidates.md) | ARK specs, PassMark scores, asking prices, steppings and Intel's hardware fixes, Intel's default power limits, buying cautions, F-series, idle power |
| [failover-load.md](failover-load.md) | vm-host-02's measured load at a vm-host-01 failover: vCPU counts, busy-core statistics, CPU pressure, what moves and what doesn't, the PromQL |
