# 65 W CPUs in a Dell Micro, and capping them from Linux

Researched 2026-12-18 (web; Linux v7.0 source). **[I]** marks inference. "(snippet)" marks a
claim seen only in search-result text. Reddit, ServeTheHome's forum search and several Dell pages
could not be read.

## Dell's 65 W Micros are different hardware

- **7050 Micro:**
  - Separate boards: D8-MFF-SF (35 W) and D8-MFF-SF65 (65 W).
  - The 65 W board has extra components around the socket, and one fewer cooler screw.
  - Adapters: 65 W with a 35 W CPU, 130 W with a 65 W CPU.
  - (Dell Community, 2018 and 2021.)
- **5060, 7060, 5070 and 7070 Micro:**
  - They share the Pegatron board IPCFL-BS. The 65 W builds use boards labelled IPCFL-BS 65W
    (seller listings).
  - A Win-RAID user who ran a 65 W CPU on a 35 W 7060 board says the 65 W board has heavier VRMs.
- **7070 Micro parts,** per a Dell Community volunteer (not Dell staff), 2024-12-31:

  | | 65 W build | 35 W build |
  |---|---|---|
  | Board | 496JX (sellers: Y3R3K) | XT4CY, 6XMFM |
  | Cooler | 35KV1: copper, 12 V fan, ~14 CFM | 27H4V: aluminium, 5 V fan, ~11 CFM |
  | Adapter | 130 W | 90 W |

- **7060 Micro, factory 65 W i5-8500** (ServeTheHome, 2021-01-30):
  - It has a denser heatsink, and needs the 130 W adapter even to boot.
  - At the wall it drew over 80 W under load and ~18 W idle. ServeTheHome expects ~60 W and
    9–12 W from 35 W units.
  - It ran about 20–25% faster than the i5-8500T average.
- **3060 and 3070 Micro:**
  - Their boards are sold as IPCFL-CG (seller listings).
  - A Win-RAID user understood the 3060 Micro to have no 65 W board.
  - For the 3070: not found.
- **Fan voltage:**
  - 65 W Micro coolers use 12 V fans. The 35 W 27H4V uses 5 V.
  - The volunteer warns against a 12 V fan on a 5 V header.
  - [I] A 65 W cooler on a 3070 board, if it mounted, might get 5 V.

## Field reports

None was found for a 65 W CPU fitted to a 3070, 5070 or 7070 Micro built for 35 W. The nearest,
all impressions without power figures:

| System | CPU | What happened | Date | Source |
|---|---|---|---|---|
| 7060 Micro, 35 W board | 65 W, model not given | Ran, but much warmer. The poster noticed no limit difference between the boards, and advised against it | 2021-02-23 | [Win-RAID](https://winraid.level1techs.com/t/solved-adding-cpu-microcode-to-dell-7060-bios/34937?page=7) |
| 7070 Micro, factory i9-9900 on the 35 W cooler | i9-9900 | Runs very hot | 2024-12-31 | [Dell Community](https://www.dell.com/community/en/conversations/optiplex-desktops/optiplex-7070-micro-i9-9900-65w-cpu-with-impotent-35w-heatsink-and-cooler-how-did-this-happen/6774699c52f02b38f6fb3dca) |
| 7070 Micro, factory | i5-8500 | ~67 °C under 20% load; returned | 2020-07-28 | [Dell Community](https://www.dell.com/community/Optiplex-Desktops/7070-Micro-MFF-normal-working-temperature/m-p/7659039) |
| Inspiron 5477 all-in-one (not a Micro), 35 W board | i7-9700 | Starts, then a protection trips and it powers off. An i7-9700T and an i5-8400T run | 2021-02-23 | [Win-RAID](https://winraid.level1techs.com/t/solved-adding-cpu-microcode-to-dell-7060-bios/34937?page=7) |
| 3040 Micro, 65 W adapter | i7-6700 | Works well, by the owner's account | 2026-03-15 | [Dell Community](https://www.dell.com/community/en/conversations/optiplex-desktops/3040-micro-i5-7600/647f80bff4ccf8a8def727b2) |
| 3020 Micro | i7-4790 | Boots; downclocks under any load | 2022-06-30 | [Dell Community](https://www.dell.com/community/en/conversations/optiplex-desktops/opitplex-3020m-cpu-upgrade/647f9da1f4ccf8a8de201506) |
| 3070 Micro | i9-9900T (35 W) | Works, per two users | 2022-03-08, 2022-04-03 | [Dell Community](https://www.dell.com/community/en/conversations/optiplex-desktops/optiplex-3070-micro-processor-upgrade/647f990bf4ccf8a8dec43ce1) |
| 3060 Micro | i5-8500T → i7-8700T (both 35 W) | Never booted (amber light code); unresolved | 2019-01-30 | [Dell Community](https://www.dell.com/community/Optiplex-Desktops/3060M-CPU-upgrade/td-p/7197422) |

- **Your exact idea has been suggested once:** an i9-9900 in a 3070 Micro with PL1 set to 35 W in
  Intel XTU, under Windows. Nobody tried it ([Dell Community, 2025-02-08](https://www.dell.com/community/en/conversations/optiplex-desktops/upgrading-optiplex-3070-micro-cpu/67a7ca7cac5248133bd33a94)).
- **POST alerts:** no Dell Micro report shows an "unsupported processor" or TDP alert. The only
  alerts reported are about the adapter.
- **Microcode:** [I] it is unlikely to block a non-T part. Win-RAID posters list the i9-9900 and
  i7-9700 on the same R0 stepping (CPUID 906ED) as the i9-9900T.
- **The limits Dell sets** (PL1, PL2, tau) for a non-T CPU in any of these Micros: no measurement
  found.
  - Nearest: Dell's newer Micro Plus 7010, rated for 65 W, with an i7-13700 (notebookcheck, 2023).
    It started at about 155 W and settled near 66 W.
  - [I] Where Dell rates a chassis for 65 W, it runs near Intel's defaults.

## The adapter

- **Detection.** Dell Micros read an ID from the adapter over the barrel's centre pin (Dell
  Community, 7050 Micro, 2019).
- **Symptoms.** An adapter the BIOS can't identify, or judges too small, gives a boot warning, a
  lower-performance mode, or clocks clamped near 0.8 GHz:
  - **3070 Micro, i5-9500T, HP 65 W adapter (2025-08):**
    - Stuck at 0.79 GHz.
    - The BIOS adapter warning, once enabled, showed it.
    - Disabling BD PROCHOT in ThrottleStop changed nothing.
  - **3060 Micros on 65 W bricks:** stuck at 0.79 GHz until genuine 90 W bricks (same thread).
  - **7050 Micro (2019):** clamped at 800 MHz, with a BIOS log entry that the adapter type
    couldn't be determined.
  - **7070 Micro, i5-9500T, 65 W adapter** (ServeTheHome, 2020): a boot warning, then a
    lower-performance mode. No warning on 90 W.
  - **7060 Micro, i5-8500:** capped at 800 MHz without a proper adapter. Genuine 130 W units:
    Delta DA130PE1-00 (FCD8H) and Lite-On LA130PM121 (M1MYR), 4.5 mm.
- **What the lower-performance mode changes** (a power limit, a clock clamp or PROCHOT) has not
  been measured. (snippet) A ThrottleStop forum post says Dell zeroes the turbo power limits
  rather than using PROCHOT; unverified.
- **The 3070's adapter against a 65 W part's default:**
  - Intel's hardware-default PL2 for a 65 W part is 81.25 W (1.25 × PL1, which the BIOS may
    override). That is above the 3070's 65 W adapter before the rest of the machine draws
    anything.
  - [I] A 65 W part on the stock adapter should be expected to be adapter-limited, as on the
    Lenovo M720q below.

## Turbo off is not a TDP cap

- **Why.** Intel defines TDP as the average power at base frequency, with all cores busy on a
  high-complexity workload. An i7-9700 with Turbo Boost off runs at 3.0 GHz and can still draw up
  to about 65 W.
- **Capping by clock instead:**
  - [I] Matching a T part's 35 W by clock needs roughly the T part's base clock: i7-9700T 2.0 GHz,
    i9-9900T 2.1 GHz.
  - That gives away the 65 W part's whole advantage.
  - Power at a given clock also varies with workload (AVX) and silicon, so only a package-power
    reading confirms it.
- **cTDP:** Intel lists cTDP-down (25 W) only for the T parts. The 65 W parts have no
  configurable TDP.

## Linux: RAPL (kernel v7.0 source)

- **Support and zones.** Coffee Lake-S (family 6, model 0x9E) is supported by `intel_rapl_msr`.
  The package zone `intel-rapl:0` has two constraints:
  - `constraint_0` = long_term (PL1)
  - `constraint_1` = short_term (PL2)
- **The lock.** PL1 and PL2 share one lock: bit 63 of `MSR_PKG_POWER_LIMIT` (0x610). With it set:
  - the limits still read;
  - writes fail with "Permission denied" (EACCES);
  - `enabled` reads 0;
  - the BIOS's limits still apply.
- **What gets logged.** When the driver loads, it logs each locked limit at info level. [I]
  Rendered from the source's format string, a line looks like
  `intel_rapl_common: package-0:package:long_term locked by BIOS`.
- **Reading the lock directly.** `turbostat`, run without `--quiet`, prints `MSR_PKG_POWER_LIMIT`
  marked locked or UNlocked.
- **Secure Boot lockdown:**
  - It doesn't block powercap sysfs writes.
  - It blocks raw MSR writes through `/dev/cpu/*/msr` (wrmsr, intel-undervolt), and `/dev/mem`.
  - Raw MSR writes without lockdown taint the kernel.
- **MMIO RAPL (`intel-rapl-mmio`):**
  - It registers only for processor-thermal device IDs flagged for it. Coffee Lake's 0x3E83 isn't
    flagged; Skylake's 0x1903 is.
  - [I] On this desktop part the MMIO interface is absent, unless the BIOS exposes 00:04.0 as
    0x1903.
- **MSR and MMIO together:** users and tool authors report that the lower limit wins. No Intel
  source.
- **Does Dell set the lock on OptiPlex of this era?** Not found. The one Dell report is a
  PowerEdge T630 server (2017) with the bit set.
- **The cap starts late.** [I] Even unlocked, the cap holds only once Linux has applied it.
  - Through POST, the boot loader and early boot, the CPU runs on the BIOS's limits.
  - If whatever sets the cap fails, the CPU stays on the BIOS's limits.

## Linux: frequency caps

They work whatever the BIOS locks, but they cap clocks, not watts (kernel `intel_pstate.rst` and
`intel_powerclamp.rst`; thermald's source):
- **`max_perf_pct`:** a global cap, as a percentage of max turbo. With HWP active it is written
  into the HWP request.
- **`scaling_max_freq`:** per CPU. With Hyper-Threading, a sibling's higher request can lift a
  core past it.
- **`no_turbo`:** base clock at most. See "Turbo off is not a TDP cap".
- **`intel_powerclamp`:** injects idle time, 50% at most by default. [I] On a VM host it takes CPU
  time from the guests.
- **thermald:** drives RAPL, intel_pstate and powerclamp. When RAPL is locked it logs that and
  stops touching it.
- **On a Dell Micro with a 65 W CPU:** no report found of anyone running these.

## The Lenovo analogue

- **ThinkCentre M720q, i7-8700, 65 W adapter, Linux** (gist):
  - Package power stepped down 20 → 15 → 10 → 7 W, ending at 800 MHz.
  - Setting PL1 or PL2 above 35 W gave a ~38 W burst, then 7 W.
  - The working setup: PL1 = PL2 = 35 W through intel-undervolt, with Secure Boot off.
- **A commenter on the same gist** runs an i9-9900T on a 90 W adapter at 45 W limits (2024-04-20).
- **ServeTheHome, M920q:** it ships with 90 W adapters; a 65 W adapter throttles (2020).
- **HP** sells separate 65 W Mini models with their own coolers, for example the EliteDesk 800 G6
  Mini 65W.

## Sources

- Dell Community:
  - [7050 Micro, 35 W vs 65 W boards](https://www.dell.com/community/en/conversations/optiplex-desktops/7050-mff-65w-tdp-cpu/647f7d85f4ccf8a8debf2853)
  - [7050 Micro, 800 MHz](https://www.dell.com/community/Optiplex-Desktops/Low-CPU-Frequency-800MHz/td-p/7371826)
  - [7050 Micro, adapter ID](https://www.dell.com/community/en/conversations/optiplex-desktops/optiplex-7050-mff-power-adapter/647f8598f4ccf8a8de48130b)
  - [7060 Micro, 130 W adapters](https://www.dell.com/community/en/conversations/optiplex-desktops/what-is-the-original-130w-power-adapter-model-for-dell-optiplex-7060-micro/647fa290f4ccf8a8de8204ea)
  - [3070 Micro, 0.79 GHz](https://www.dell.com/community/en/conversations/optiplex-desktops/processor-speed-locked-at-079ghz-same-with-base-speed/68a48e7ab5b9d658a1b26b65)
  - [PowerEdge T630, RAPL locked](https://www.dell.com/community/PowerEdge-Hardware-General/Unlocking-RAPL-in-BIOS-for-Energy-limiting/m-p/5082530)
  - The field-report table links its own threads.
- ServeTheHome:
  - [7060 Micro at 65 W](https://www.servethehome.com/dell-optiplex-7060-micro-tinyminimicro-at-65w-tdp-cpu-overview/) (pages 2–3)
  - [7070 Micro](https://www.servethehome.com/dell-optiplex-7070-micro-project-tinyminimicro-guide-and-review/3/)
  - [3070 Micro](https://www.servethehome.com/project-tinyminimicro-dell-optiplex-3070-micro-review/2/)
  - [M920q](https://www.servethehome.com/lenovo-thinkcentre-m920-and-m920q-tiny-guide-and-review/3/)
  - [HP 800 G6 Mini 65W](https://www.servethehome.com/hp-elitedesk-800-g6-mini-65w-review-tmm-more-power/)
- [notebookcheck, OptiPlex Micro Plus 7010](https://www.notebookcheck.net/Dell-OptiPlex-Micro-Plus-7010-review-Desktop-Core-i7-13700-in-a-mini-PC-package.760579.0.html)
- Intel:
  - [8th/9th-gen desktop datasheet vol. 1, 337344-009](https://cdrdv2-public.intel.com/337344/337344_8th-gen-core-family-datasheet-vol-1_Rev009.pdf), Table 5-7
  - TDP definition: [Intel Community thread quoting ARK](https://community.intel.com/t5/Mobile-and-Desktop-Processors/Core-i-T-processors-real-power-usage-vs-TDP/m-p/298505).
    Intel's [13th/14th-gen datasheet](https://cdrdv2-public.intel.com/743844/743844-015.pdf)
    gives the same definition for Processor Base Power.
- Linux v7.0:
  - [`drivers/powercap/intel_rapl_common.c`](https://github.com/torvalds/linux/blob/v7.0/drivers/powercap/intel_rapl_common.c)
  - `drivers/thermal/intel/int340x_thermal/` (processor thermal device IDs)
  - [`intel_pstate.rst`](https://github.com/torvalds/linux/blob/v7.0/Documentation/admin-guide/pm/intel_pstate.rst)
  - [`intel_powerclamp.rst`](https://github.com/torvalds/linux/blob/v7.0/Documentation/admin-guide/thermal/intel_powerclamp.rst)
- [thermald](https://github.com/intel/thermal_daemon)
- [CoreFreq discussion on MSR vs MMIO limits](https://github.com/cyring/CoreFreq/discussions/423)
- [Lenovo M720q gist](https://gist.github.com/mietzen/1569ed77c2820e7b7b8845375f6f7ed2)
