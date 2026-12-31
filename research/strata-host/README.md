# Strata on htpc-01 or media-01 (2026-11-14)

Researched 2026-11-14. **[I]** marks inference. Every figure without it is a published measurement or a vendor spec,
cited.

**The questions:**
- What would Strata (Qwen3.8-Flash-Next) do on htpc-01, given 64 GB of RAM and an RX 9070 XT with no other workloads,
  against media-01's RTX A4000 with ~104 GiB? htpc-01's Ryzen 5 5600GE could be swapped for a Ryzen 5 5600X3D.
- What drives Strata's speed, and does an 8-channel CPU help?

## Bottom line

- **On every published run, a 16 GB card decodes IQ3_S / IQ3_XXS at about 45-58 tok/s.** That holds for NVIDIA and
  AMD, with 2- or 4-channel RAM and 6-24 cores (table below).
- **Strata's own profile of one decode step explains why** (QUANTS.md:108-115, R9700 32 GB with an 8-channel EPYC):
  - ~60-65% of the step is fixed per-step latency: the small GPU kernels and the MTP draft, "the same for every model".
  - The CPU's share, read at full RAM bandwidth, is **~1.2 ms of a 34.3 ms step**, run alongside the GPU's work.
- **VRAM is the lever that moves decode.** The same machine with a 32 GB card instead of a 16 GB one decoded 36-48%
  faster (AMD_HIP.md:429-436).
- **Memory channels are not, at these hit rates.**
  - In isolation the CPU pool's kernels reach the RAM bound: six Zen 3 threads saturate dual-channel DDR4
    (QUANTS.md:117-127).
  - Measured on media-01's 16 GB card, the CPU path is **not** hidden: the GPU waits for it in every decode window.
  - The pool is **compute-bound, not bandwidth-bound**: 1.5 GB/s per working thread, 16.7 GB/s in all of the 45.6 GB/s
    media-01 can read, IPC 1.56 (see "The CPU pool" below).
  - An 8-channel CPU would add bandwidth the pool does not use. Faster cores, and enough physical cores for the workers,
    are what speed it up.
- **So htpc-01, with either CPU, and media-01 would decode about the same [I].** This now rests on less.
  - On media-01, with the deployed 12 workers, the CPU and PCIe waits were ~17% and ~9% of a ~37.5 ms window in
    November.
  - Since the x16 move and an engine update they are ~20% and ~21% of a ~48 ms window, and decode is 26% slower ("After the
    move to x16", below).
  - htpc-01's waits are unmeasured.
  - htpc-01's link and RAM match the best 16 GB row: RX 9070 + Ryzen 7 5800X3D, 64 GB dual-channel DDR4-3200, a 14.1 GB/s
    link, 58 tok/s on IQ3_XXS.
- **The 5600X3D is not worth buying for Strata alone [I].**
  - It adds 105 W clocks and PCIe 4.0, the latter only on a B550/X570 board. On media-01's evidence both touch decode:
    the pool is compute-bound and on the critical path, and so is the link. How much they would gain on htpc-01 is
    unmeasured.
  - Without an iGPU, the 9070 XT also has to drive the desktop. Strata then keeps 3 GB of VRAM free, costing "a few %".
  - It is end-of-life and has to be bought.
- **Since then (2026-12-29):** htpc-01 has 64 GB, the user owns a 5600X3D, and the board is a B550 Taichi (PCIe 4.0). The
  display already runs on the 9070 XT, so the swap costs no VRAM. For Qwen4 on htpc-01, see
  [qwen4-htpc-01.md](qwen4-htpc-01.md).
- **The differences that do matter are not speed.**
  - At 64 GB, htpc-01 realistically runs IQ3_XXS: IQ3_S is Strata's "64 GB PC with little else running" case
    (`setup.py:440-441`).
  - media-01 runs IQ3_S, is up 24/7, and needs nothing bought.
- **Recommendation: media-01.** It is deployed there; measured results follow.

## Measured on media-01 (2026-11-15)

The setup was Strata 0.2.13 (engine 0.1.59) in Docker, Qwen3.8-Flash-Next IQ3_S at 128K, `ple-io=direct`, on the RTX
A4000 with 102.2 GiB of RAM. Both runs are Strata's standard benchmark (`strata bench run`, protocol
`strata-qwen38-thinking-v1-draft.1`, corpus `standard-v1`), over loopback, each on a freshly loaded engine. Both are
**complete**, with 12 of 12 sanity checks, all four tool calls among them.
- In run #1, Obico ML still held 1,480 MiB, so the expert cache had 3,785 slots (7.23 GiB).
- In run #2, Strata had the card to itself: 4,553 slots (8.68 GiB).

Each cell is the median of three; time to first token is from run #2.

| Case | Prompt tok/s, #1 → #2 | Decode tok/s, #1 → #2 | Time to first token (#2) |
| --- | ---: | ---: | ---: |
| short (~80 tokens) | n/a | 38.3 → 49.8 | 0.85 s |
| 4K | 1,030 → 1,048 | 44.7 → 47.1 | 3.9 s |
| 16K | 1,428 → 1,646 | 46.4 → 41.1 | 10.0 s |

- **Decode landed in the 16 GB band** predicted above: 41-50 tok/s across both runs. That movement is within the
  10-15% run-to-run spread upstream reports.
- **Prompts read 2-4x faster than every 16 GB community row** (343-833 tok/s on engines 0.1.35-0.1.41). The link is not
  the reason: media-01's A4000 ran these at Gen4 x8, in PCIE2, like the 5060 Ti row's 14.1 GB/s. It has been x16 in
  PCIE4 since 2026-12-07 (`hardware/nas-host-01.md`, "PCIE4"). The newer engine is the likely one **[I]**. The larger
  cache added 15% at 16K.
- From the engine's own log:
  - an expert cache of 3,785 slots in run #1 and 4,553 in run #2, with ~760 MiB of VRAM free with everything loaded
    both times;
  - decode hit rates of 61-87%, with a further 5-17% of routed experts fetched over PCIe;
  - KV streaming with 32,768 of 131,072 cells per layer in VRAM and 1.55 GiB pinned in RAM;
  - "PLE direct read probe: 19405 rows/s (fine)" at the first start. The restart before run #2 measured 6,077 rows/s,
    under Strata's 15K warning line. The probe varies by start; see the recordsize section below.
- RAM: Strata added ~59 GiB to the VM's "used" (9 → 68 GiB of 102), in line with the ~64-66 GB estimate before its
  conversation cache fills.

### The n-gram table's recordsize: 64K, 16K, 4K (2026-11-15)

**Each 4 KiB table read costs a whole 64K record. Making that 4-16x lighter barely moves prompt speed: +1.0-1.3% at 4K,
nothing at 16K.**

**Method.**
- Five standard benchmarks, as above, in the order A, B, A, B, A. Each followed a `docker restart`.
- All five ran the same engine (Strata `d2f09647`, engine 0.1.59), were complete with 12 of 12 sanity checks, and had 4,553
  expert-cache slots.
- **A** is the downloaded file on `data` (64K records).
- **B** is a copy on its own dataset (`data/strata-ngram-16k`, `-4k`), bound read-only over the original's path, so the engine
  sees the same paths. Each run checked the block size the container sees: 65,536, 16,384 or 4,096.
- The runs were switched by `ansible/playbook-media-01-strata-ngram-recordsize-ab.yaml`. The reports are in
  `/mnt/data/strata/bench-recordsize-{a1,b16,a2,b4,a3}` on media-01.

| Run | Records | Probe rows/s | Prompt 4K | Prompt 16K | Decode short / 4K / 16K | Table reads at the vdev | Optane bytes per table read |
| --- | --- | ---: | ---: | ---: | --- | --- | ---: |
| a1 | 64K | 14,776 (slow) | 1,043.3 | 1,647.6 | 45.9 / 39.9 / 39.1 | all 64K (window not separated) | - |
| b16 | 16K | 24,158 | 1,055.6 | 1,628.5 | 42.3 / 37.1 / 41.5 | 114,694 × 16K | 30.6 KiB |
| a2 | 64K | 17,258 | 1,044.6 | 1,616.2 | 43.5 / 46.2 / 43.4 | 117,592 × 64K | 72.8 KiB |
| b4 | 4K | 24,129 | 1,058.8 | 1,617.9 | 42.5 / 38.3 / 36.7 | 124,581 × 4K | 15.8 KiB |
| a3 | 64K | 8,770 (slow) | 1,047.3 | 1,622.0 | 43.9 / 38.7 / 39.8 | 124,611 × 64K | 70.1 KiB |

Prompt and decode are the report's median of three, in tok/s.

The counters run from the report's start to the bench's exit:
- the guest's `zpool iostat -r` sync reads, which is where Strata's direct reads land;
- the host Optane's diskstats.

The bench hashes both shards (83.6 GB) before its start time (`strata_cli/bench_facts.py:535-540`, `bench_standard.py:900`).
a1's counters were taken around the whole bench, so they give only the record size.

- **The 64K records cost each 4 KiB row read a whole record.**
  - The bench's 115-125K table reads all arrive at the vdev at the record size; sync 4K reads under 64K records were ≤ 42.
  - A row costs 64 KiB in the guest and 70-73 KiB from the Optane.
- **The host zvol is a second layer.** VM 201's `scsi1` has 16K volblocks.
  - With 16K records the host reads 1.75x the guest's bytes, 30.6 KiB per table read. Records sit at 4K offsets, so most
    straddle two volblocks **[I]**.
  - A 4K record is exactly one host block (15.8 KiB; host reads ≈ guest reads).
  - 64K records cost 1.06-1.13x their size.
  - The host's ARC is 3.1 GiB and holds little of the table.
- **Prompt speed**, by a rule fixed before the runs: a B arm counts only if it lands above all three A runs.
  - **At 4K:** 16K gives +1.0% and 4K gives +1.3%, against the A mean of 1,045.1. The A runs span 1,043.3-1,047.3 and rose
    0.4% from a1 to a3. Both B arms are above every A run, but each is a single run.
  - **At 16K:** 0.0% and -0.7%, inside the A range of 1,616.2-1,647.6. No effect.
- **Decode** ran 36.7-46.2 tok/s with no pattern by arm.
- **Why so little [I].** The bench's ~120K table reads over 3.5 minutes are a light load: ≤ 9 GB from the Optane. The engine
  also fetches rows ahead of the layers that use them. The read path became 4-16x lighter without prompts getting faster, so
  it was not what bounded them.
- **The probe is noisy.**
  - It reads the same ≤ 4,096 rows at each start and stops at 0.6 s (`src/program/generate.cpp:3059-3085`).
  - On the 64K file it gave 19,405, 6,077, 14,776, 17,258 and 8,770 rows/s across starts. Three of those are under Strata's
    15K warning line, with prompt speed unchanged.
  - Both smaller sizes gave ~24.1K.
- **A copy made with `cp` does not change the records.**
  - On media-01 it block-clones (ZFS 2.4.1, block cloning on). The first 16K copy kept the original's 64K records:
    `bcloneused` 26.8G, pool use unchanged.
  - The copies measured here went through a pipe and were checked by block size.
- **Recommendation: keep the table on `data` at 64K.** A smaller recordsize buys ~1% at 4K and nothing at 16K. The price
  would be a second 26.8 GiB copy, or a re-laid-out model folder.

### Where a decode window goes (2026-11-16)

**Method.**
- Two standard benchmarks with Strata's profiler on: `STRATA_DECODE_TIMING=1 STRATA_VERIFY_PROFILE=1`, set through a
  compose override (`ansible/playbook-media-01-strata-decode-profile.yaml`).
- The profiler prints one line per request: host parts, and GPU stages per window (DETAILS.md:322-333,
  `src/program/generate.cpp:19464-19480`). Both runs were averaged over all 22 requests. The profiler slows decode "a
  little", so these runs' tok/s don't count.
- media-01's own `/proc/stat` was sampled during the second run.
- A sequential DRAM read test ran right after it: 2 GiB, best of 5.

| | Run 1 (2,625 windows) | Run 2 (2,476 windows) |
| --- | ---: | ---: |
| Window, host | 44.2 ms | 43.0 ms |
| GPU, total | 40.3 ms | 39.2 ms |
| GPU waiting for the CPU's experts (`waitCPU`, `verify.cpp:2430-2433`) | **7.3 ms (18%)** | **5.5 ms (14%)** |
| GPU waiting for PCIe-copied experts (`waitB` **[I]**) | **8.9 ms (22%)** | **9.2 ms (24%)** |
| Host running CPU experts | 15.0 ms | 14.9 ms |
| Experts per layer: VRAM / PCIe / CPU | 16.0 / 1.1 / 3.0 | — / — / 3.1 |
| CPU pool rate while computing | 19.5 GB/s | 20.2 GB/s |

The pool rate is ~147 experts per window (×48 layers) at ~2.05 MB each, over the CPU run time. The expert size agrees two
ways: 50.3 GB ÷ 24,576 experts, and 8.68 GiB ÷ 4,553 slots.

- **media-01 reads 43-46 GB/s from DRAM:** 18.9 GB/s on 1 thread, 45.6 on 8, 43.3 on 16, 42.9 on 24. That is about half
  the 85.3 GB/s AMD rates the 7282 for. Not resolved why: mixed 32/16 GB DIMMs, other VMs' traffic, or the simple test
  **[I]**.
- **During the bench, the 24 vCPUs ran 60.6% user, 37.0% idle and 0.3% steal.** The pool is not starved by the host's 40
  vCPUs on 32 threads.
- **The CPU path is partly on the critical path, but not because of bandwidth.**
  - The pool uses ~45% of the bandwidth it has, where QUANTS.md's 96-97% is `kq_cpu_bench`: free-running threads, K-quant
    and Q8_0 pairs, no IQ3_S. That doc's 1.2 ms CPU part is a bound, not a measurement (QUANTS.md:108-113, 117-127).
  - With ~3 IQ3_S experts per layer, each run is too little work to spread over many threads. The perf profile in "The
    CPU pool" below measures this: only about half of the pool's thread-time in a run is work.
- **At 22 workers, PCIe was the larger stall.**
  - ~51 experts (~104 MB) crossed per window, about 11.7 GB/s if that wait is all transfer, near what Gen4 x8 gives in
    practice **[I]**.
  - With the 12 workers deployed since, PcieAuto sends fewer misses over the link, and the wait fell to ~3.3 ms. x16 would
    now be worth ~+4-5% decode **[I]**, not the ~+12% this run suggested.
  - The move came on 2026-12-07, together with an engine update, and decode fell 26%. On November's engine, x16 decodes
    13.6% slower than x8, the opposite of this estimate ("After the move to x16").
- **For an EPYC 7452 swap:** it adds bandwidth the pool doesn't use, and no per-core speed (Zen 2, like the 7282).
  - Its extra physical cores would help a little: about 26 workers instead of 12, ~20% less pool time per expert by the
    sweep's fit, ~6% decode **[I]**.
  - The pool reads ~300 MB of distinct experts per window, far more than either chip's L3.

### The CPU pool: workers and PcieAuto (2026-11-17)

**Method.**
- Standard benchmarks under the profiler, as above, with one recreate per configuration and two benches each.
- Switches went through the container's environment (`ansible/playbook-media-01-strata-decode-profile.yaml`):
  - `STRATA_POOL_CORES` sets the workers;
  - `STRATA_PCIE_FRAC_DEFAULT=old` pins the PCIe share;
  - `STRATA_SET` carries engine flags.
- A `perf` profile of one bench (22 workers) split the pool's time into work, spinning and waiting.

**The pool is compute-bound.**
- In the work symbols IPC is 1.56. Each working thread pulls 1.49 GB/s, against 18.9 GB/s for one thread on this host,
  and the pool 16.7 GB/s in all, against 45.6.
- Only 49% of the pool's thread-time during a run is work. The rest is waiting for the run's last task.

**Worker count, with the PCIe share pinned at 0.37:**

| Workers | 4 | 8 | 12 | 22 (default) |
| --- | ---: | ---: | ---: | ---: |
| ms per window | 42.1 | 39.3 | 39.6 | 41.8 |
| pool ms per expert in a layer | 0.130 | 0.092 | 0.083 | 0.092 |

- A fit over 4-12 workers, 0.050 + 0.40 / (workers + 1) ms per expert, predicts 0.068 at 22.
- 22 measured 0.091-0.093. Past 12 the workers share the 7282's 16 physical cores with each other and with nas-01
  **[I]**.
- The 0.050 floor is 62% of the time at 12 workers, and more workers don't shrink it.

**12 workers with PcieAuto on is the best configuration measured, and is deployed** (`strata_pool_cores: "1-12"`,
`ansible/playbook-media-01.yaml`):

| | 12 workers, PcieAuto | 22 workers, share pinned | 22 workers, PcieAuto |
| --- | ---: | ---: | ---: |
| ms per window | 37.0 / 37.9 | 41.7 / 41.9 | 44.2 / 43.0 |
| PCIe share | 0.20 | 0.37 | 0.35 |
| GPU waiting for PCIe-copied experts | ~3.4 ms | 8.3-9.1 ms | 8.9-9.2 ms |
| GPU waiting for the CPU | 6.1-6.8 ms | 3.9-5.8 ms | 5.5-7.3 ms |
| CPU user | ~22% | ~41% | not sampled the same way |

- **The mechanism:** PcieAuto picks the share of missed experts copied over PCIe from the pool's measured speed
  (`src/program/generate.cpp:12750-12850`).
  - The 12-worker pool takes ~70 µs per missed expert against ~98 µs at 22, so PcieAuto settles at 0.20 instead of 0.35.
  - That moves misses off the x8 link: decode windows are 10-14% shorter at about half the CPU.
- **It needs PcieAuto on.** That means no `--pcie-frac`, no `STRATA_PCIE_FRAC_DEFAULT=old`, and one request slot
  (`generate.cpp:4770`, `:12827`).
- **A faster pool moves decode more than its own wait suggests:** ~44% faster made windows ~14% shorter.

**Tried and not kept:**
- `STRATA_AUX_CPUS=auto` (the engine's other threads on spare CPUs): no effect.
- The adaptive expert tier at `1/80/0.97`, `1/160/0.97` and `--adapt-decay 0.9`: within ±0.7% of the engine's own
  4/96/0.7, with 0.5% drift between the baselines.
- `PARALLEL=1`: Strata already serves one slot.
- `spec_min_p`: no effect on this deployment.
  - The engine drafts with DFlash2 (`--draft dflash2 --spec 6 --draft-conf 0.7`), whose `--draft-conf` sets the window
    and overrides `spec_min_p` (`include/strata/spec/window_rule.hpp:57-71`).
  - Strata picks 0.7 from the card's 4,553 expert slots (`strata_control/drafting.py:259-269`). That's at the top of
    upstream's sweep for this slot count.

**For a CPU upgrade [I]:**
- Per-core speed comes first, then enough physical cores for the workers. Bandwidth doesn't enter.
- A Milan (Zen 3) part at its best worker count is ~12-16% faster decode than today. A 32-core Zen 2 is ~6%.
- A part's single-core boost doesn't apply: during decode, 13 threads are busy, and the 7282 ran the pool's work at
  2.67 GHz, below its 2.8 GHz base.

### After the move to x16: November against now (2026-12-07/08)

**Strata now decodes 26% slower than in November, reads 4K prompts 34% faster, and reads 16K prompts at about the same
speed.** Much more than the slot changed between the two sets, so this is a before/after of all of it, not a measurement
of the link alone. November's engine, run again at x16 (below), splits the decode loss about evenly:
- half came with the move to x16 (the slot, the BIOS, the driver and the kernel);
- half came with the engine update.

| | 2026-11-17 | 2026-12-07/08 |
| --- | --- | --- |
| The A4000's slot | PCIE2, Gen4 x8 | PCIE4, Gen4 x16 |
| The engine's PCIe probe at start | 13.5 GB/s | 26.3 GB/s |
| BIOS | P3.90 | 4.30; ACS, AER Cap and PCIe ARI Enabled |
| Strata / engine | 0.2.13 (`d2f09647`) / 0.1.59 | the 0.2.28 image, built from `main` at `209be8e6` / 0.1.73 |
| NVIDIA driver; guest kernel | 595.91.07; 7.0.0-43 | 595.112.07; 7.0.0-44 |
| Expert cache | 4,553 slots | 4,456 slots |

**The same in both:**
- 12 workers with PcieAuto on;
- the model files (same sha256), the 128K context and the sampling;
- the bench's protocol and corpus.

The cache was already at 4,456 slots at the last engine start before the move.

**Method.**
- Strata's standard bench under the profiler, as in the two sections above. The profiler was switched on and off through
  `ansible/playbook-media-01-strata-decode-profile.yaml`.
- Six runs, against November's six at the deployed configuration. Those are w12pa/pb from "The CPU pool" plus w12t0a/b and
  w12t4a/b, the two baselines of its adaptive-tier test.
- **Each run is the first bench after a fresh engine start.**
  - Strata's conversation cache now keeps prompts in RAM (DETAILS.md:855-880 at `209be8e6`).
  - A second bench on the same engine is served from the first's identical prompts. The bench rejects that as
    nonconforming (`bench_standard.py:950-956`). One run, x16b, was rejected that way.
  - November's six were three fresh and three warm. Comparing only the fresh ones gives the same verdicts.
- Decode throughput is decode tokens ÷ decode time over all 22 requests, from the profiler's per-request lines. It repeats
  more tightly than the report's per-case medians.
- The rule, fixed before the runs: a change counts when its Welch 95% interval excludes zero.
- `nvidia-smi` sampled the link, the temperature and the clock-event reasons every 2 s during the runs.

| | x8, November (6 runs) | x16, December (6 runs) | Change (95% interval) |
| --- | ---: | ---: | --- |
| Decode, all requests (tok/s) | 56.6 (53.7-59.9) | 41.9 (38.8-43.4) | **−26%** (−17.2 to −12.3 tok/s) |
| Prompt 4K (tok/s) | 1,062 (1,048-1,071) | 1,422 (1,407-1,434) | **+34%** (+346 to +373) |
| Prompt 16K (tok/s) | 1,624 (1,589-1,653) | 1,646 (1,615-1,665) | +1.3%, not clear (−8 to +51) |
| ms per window | 37.5 (36.8-38.1) | 48.4 (46.5-51.4) | +29% |
| Tokens per window | 2.12 | 2.02 | −5% |
| PCIe share that PcieAuto settled at | 0.20 in all six | 0.35 (four runs), 0.40, 0.60 | |
| GPU's own compute per window (its total minus its waits) | 23.4-24.5 ms | 24.3-25.3 ms | +2.5% |
| GPU waiting for PCIe-copied experts | 3.1-3.6 ms | 9.0-13.8 ms | ×3 |
| GPU waiting for the CPU | 5.9-7.1 ms | 8.9-10.7 ms | +47% |
| A layer-window's experts found in VRAM | 80.4-81.0% | 73.7-74.0% | −7 points |
| Adaptive-tier swaps per window | 23.1-23.3 | 42.4-44.2 | ×1.9 |

- **The decode loss is in the miss paths, not the GPU.**
  - The GPU's own work per window barely moved, while its waits doubled (9.6-11.0 → 18.8-23.5 ms).
  - More of each window's experts miss VRAM, and PcieAuto now sends more of the misses over the link.
- **With today's engine, the PCIe share isn't the cause.** The 20% test (below) held it at November's 0.20, and decode
  didn't recover.
  - PcieAuto reacted to the faster link:
    - In five starts it settled at 0.35-0.40.
    - In one (x16a) it ran on to 0.60, as the pool's cost per missed expert rose with fewer experts per run (122 µs
      against 69-77), and that start decoded ~9% slower than the others.
  - The lower hit rate and the doubled swaps are the same at either share, and November's engine doesn't show them at x16.
    They come with the engine update.
  - The x16 estimate above (~+4-5% decode) didn't hold. November's engine decodes 13.6% slower at x16 than at x8 (below).
- **Prompts:** 4K is a third faster and 16K unchanged. On November's engine, x16 gives +20% at 4K, and the engine update
  adds 12% more (below).
- **Thermals:**
  - Over all seven benches the A4000 held at its 90 °C target: 87.9-90.0 °C mean per bench, 95 °C peak. x16b's load
    counts here, though the bench rejected its prompts.
  - SW thermal slowdown was active in 52-69% of load samples, 784 s over the ~56 min window by the driver's counter. SW
    power capping ran for 800 s.
  - HW slowdown never fired.
  - The card's own compute per window grew only 2.5%, so the throttling isn't what slowed decode [I].
  - November has no thermal reading to compare (`hardware/nas-host-01.md`, "PCIE4").
- Scripts, logs and the full per-run table are in `tasks/2026-12-07-strata-x16-perf/` (not committed).

**The 20% test (2026-12-08): the same x16 setup, with PcieAuto's share capped at November's 0.20.**

**Method.**
- `STRATA_PCIE_SHARE_MAX=0.20` went into the profile override's environment.
  - It caps PcieAuto's start share and every refinement (`pcie_share_rule.hpp:59-62`, `generate.cpp:3185-3208` at
    `209be8e6`).
  - So PcieAuto otherwise runs as in production, and Strata's preset isn't touched.
- Six runs, each the first bench on a fresh engine. Each checked that the share was 0.20 at its start and its end.

| | x16, PcieAuto (6 runs) | x16, share capped at 0.20 (6 runs) | Change (95% interval) |
| --- | ---: | ---: | --- |
| Decode, all requests (tok/s) | 41.9 (38.8-43.4) | 42.4 (39.9-44.5) | +1.3%, not clear (−1.5 to +2.6 tok/s) |
| Prompt 4K (tok/s) | 1,422 (1,407-1,434) | 1,405 (1,344-1,438) | −1.2%, not clear |
| Prompt 16K (tok/s) | 1,646 (1,615-1,665) | 1,604 (1,416-1,656) | −2.5%, not clear |
| ms per window | 48.4 | 48.5 | +0.3% |
| GPU waiting for PCIe-copied experts | 9.0-13.8 ms | 3.9-4.8 ms | −59% |
| GPU waiting for the CPU | 8.9-10.7 ms | 13.8-15.8 ms | +58% |
| CPU experts per layer-window | 2.7-4.3 | 5.0-5.6 | +34% |
| A layer-window's experts found in VRAM | 73.7-74.0% | 73.2-73.9% | the same |
| Adaptive-tier swaps per window | 42.4-44.2 | 43.0-46.2 | the same |

- **The cap recovers about 4% of the decode loss**, (42.4 − 41.9) ÷ (56.6 − 41.9), which is inside the noise.
  - Against November the capped runs are still −25% on decode (−16.6 to −11.7 tok/s).
  - 4K prompts are +32%, and 16K prompts are unchanged.
- **The waits trade places.** The PCIe wait falls by ~6 ms and the CPU wait rises by ~5.5 ms. Their sum stays at ~19.5 ms
  per window, so the slower decode comes from how many experts miss, not from how the misses are split.
- **One noisy run:** p20b ran the hottest (75% of its load samples throttled) and had the slowest prompts, one 16K request
  at 1,157 tok/s. The cause isn't known. It counts under the rule; without it the capped decode is 42.9, still no clear
  change.
- **Thermals:** the A4000 ran the same here: 89.1-91.5 °C mean per bench, 96 °C peak, SW thermal slowdown in 53-75% of
  load samples, and HW slowdown never.
- The switch is `-e strata_pcie_share_max=0.20` on `ansible/playbook-media-01-strata-decode-profile.yaml`, with
  `-e '{"strata_force_recreate": true}'` for a fresh engine per bench.

**November's engine at x16 (2026-12-08): Strata 0.2.13, engine 0.1.59, on today's x16 setup.**

**Method.**
- The image tag `0.2.13-cuda13` was used. Its config digest is November's image ID (`sha256:255171696992…`), so it is the
  same build.
  - It went in through the profile override (`-e strata_image_tag_override=0.2.13-cuda13`), so `off` returned to today's
    image with nothing pulled.
- November's structure: three engine starts with two benches each. 0.2.13 has no conversation cache, so the warm runs
  count.
- **Strata's state, before and after:**
  - 0.2.13 re-saves the preset with only the fields it knows (`strata_cli/launch/settings.py:155-163` at `v0.2.13`). The
    live preset held values only in fields it knows.
  - Strata's `config/` and `install/` were saved first.
  - Afterwards today's build came back identical: the image, the preset's set keys, the served model and alias, 12
    workers, PcieAuto's start, and 4,456 slots.
- **One run (v13a) had the engine's own start-up request in its bench window.**
  - That is a 1-window, 1-token decode, which every start makes, November's included.
  - It is left out of v13a's numbers, and the run script now waits for it before each bench.

| | x8, November's engine (N) | x16, November's engine (V) | x16, today's engine (X) |
| --- | ---: | ---: | ---: |
| Decode, all requests (tok/s) | 56.6 (53.7-59.9) | 48.9 (45.8-50.4) | 41.9 (38.8-43.4) |
| Prompt 4K (tok/s) | 1,062 | 1,269 (1,253-1,283) | 1,422 |
| Prompt 16K (tok/s) | 1,624 | 1,662 (1,640-1,690) | 1,646 |
| ms per window | 37.5 | 41.7 (41.0-42.8) | 48.4 |
| PCIe share that PcieAuto settled at | 0.20 | 0.40 in all six | 0.35-0.60 |
| GPU's own compute per window | 23.4-24.5 ms | 23.7-24.6 ms | 24.3-25.3 ms |
| GPU waiting for PCIe-copied experts | 3.1-3.6 ms | 5.3-6.3 ms | 9.0-13.8 ms |
| GPU waiting for the CPU | 5.9-7.1 ms | 6.7-8.6 ms | 8.9-10.7 ms |
| PCIe / CPU experts per layer-window | 0.35-0.41 / 3.5-3.7 | 0.94-1.15 / 2.5-2.9 | 1.5-2.9 / 2.7-4.3 |
| A layer-window's experts found in VRAM | 80.4-81.0% | 80.5-81.1% | 73.7-74.0% |
| Adaptive-tier swaps per window | 23.1-23.3 | 22.5-23.3 | 42.4-44.2 |
| Expert-cache slots | 4,553 | 4,553 | 4,456 |

**Changes**, each with its Welch 95% interval:
- **The move, on November's engine (V − N):**
  - decode −13.6% (−10.2 to −5.3 tok/s), slower;
  - 4K prompts +19.6% (+194 to +221), faster;
  - 16K prompts +2.3% (+7 to +67), faster.
- **The engine update at x16 (X − V):**
  - decode −14.3% (−9.1 to −4.9 tok/s), slower;
  - 4K prompts +12.0% (+137 to +167), faster;
  - 16K prompts no clear change (−0.9%).
- **Split of the decode loss:** of the −14.7 tok/s, −7.7 came with the move and −7.0 with the engine. The fresh-only and
  warm-only checks agree.

**Readings:**
- **Half the loss comes with the move itself, on November's engine.**
  - Its hit rate, its swaps and the GPU's own work per window are as at x8. What grows are the waits: 9.6-11.0 →
    13.2-15.2 ms per window.
  - With the link probing at 26.3 GB/s, PcieAuto settles at 0.40 instead of 0.20. So ~2.8× as many experts cross PCIe,
    at 2× the bandwidth.
  - The pool, with fewer experts per run, costs 12% more per expert (79 µs against 70).
  - Not separated here **[I]**: whether that share is the wrong choice at x16, or each PCIe copy got slower with the
    BIOS change (ACS, AER Cap, PCIe ARI) or the driver.
- **The other half is the engine update.** The lower hit rate (81% → 74%) and the doubled swaps appear only with today's
  engine, at either share. Its cache is also 97 slots smaller.
- **Prompts gain from both:** 4K +20% from the move and +12% more from the engine; 16K +2% from the move.
- **Thermals:** as in the other series, the GPU's own work per window matched November's.
  - 87.6-90.4 °C mean per bench, 94 °C peak;
  - SW thermal slowdown in 39-67% of load samples;
  - HW slowdown never fired.

## What matters most for speed, in order

1. **VRAM, i.e. the size of the expert cache.**
   - Same machine (AMD_HIP.md:429-436): an R9700 32 GB holds 12,288 slots and an RX 9070 XT 16 GB holds 4,931. Decode is
     45.5 vs 30.8 tok/s at 4K (+48%) and 48.3 vs 35.4 at 16K (+36%); prompt is +13-26%.
   - Strata's own cross-card estimates scale "the CPU part by how many more experts the card's VRAM holds"
     (DETAILS.md:1458).
   - Both hosts here have 16 GB (A4000 4,686-5,435 slots, 9070 XT 4,931-4,983).
2. **Per-step latency on the GPU side: small kernels and the MTP draft.**
   - "Decode runs at ~35-40% of that bound for every file, IQ3_S included: … the rest is the per-window latency of the
     small kernels and the draft, the same for every model" (QUANTS.md:114-115).
   - The engine is what moves it: the sm_86 kernel set alone gave the A4000 +13% (DETAILS.md:1521).
   - The host thread that drives those kernels plausibly matters too **[I]**.
3. **The quant.** On an RTX 5070: Q2_0 94, IQ3_XXS 62, IQ3_S 53 tok/s (MODELS.md history).
4. **Context length.** IQ3_S drops from 53 to 46 tok/s between a short chat and 128K (RTX 5070).
5. **The CPU pool that computes cache misses.**
   - On media-01 it is compute-bound, not bandwidth-bound (measured above).
   - Its worker count matters: one worker per free physical core.
     - Upstream: 8 workers gave 36 tok/s, 15 gave 40, 24 gave 27 (AMD_HIP.md:522-528).
     - On media-01, 12 beat the default 22.
     - Oversubscription hurts more than a few cores fewer.
   - Through PcieAuto, a faster pool also lowers the share sent over PCIe, so its speed moves decode more than its own
     wait suggests.
6. **Keeping some VRAM free.** One 0 MiB-free run decoded at 13.7 tok/s against 102 (DETAILS.md:1500-1508).
7. **RAM is a cliff, not a slope.**
   - Below the experts + 10 GB, low-RAM mode reads experts from the SSD, "much slower".
   - Above it, extra RAM buys only the n-gram table tier: prompt +9-22% on an R9700, +2-18% on an RTX PRO 5000, decode
     +0.8%.
8. **The GPU's own class matters little for decode:** 448 GB/s NVIDIA and 640 GB/s AMD 16 GB cards cluster at 45-58. For
   **prompts**, GPU compute and PCIe matter more, because experts stream to the card in each 8K chunk.

## Context length: the model's limit and what it costs

**The model was trained on 262,144 positions (256K)** (DETAILS.md:627).
- Past that, Strata extends it with YaRN rope scaling, to 524,288 in its menu (`CONTEXTS`, `setup.py:684`). Engine tests
  have run 786K-1M (DETAILS.md:1494,1507).
- Scaling is **experimental**: "a scaled run is a slightly different model". The quality evidence is text only, and
  setup switches scaling on only past 256K (DETAILS.md:625-640).

**What limits it on media-01:**
1. **RAM, not VRAM.**
   - From 64K, the KV cache streams from RAM at ~13.7 KB per token with 8-bit KV: 1.8 GB at 128K, 3.6 GB at 256K,
     7.2 GB at 512K (`setup.py:6488-6492`). Past 256K, rope tables add ~0.26 KB per token, and q4_0 KV halves the cost.
   - VRAM keeps 32K positions per layer, so it hardly grows: 0.22 GiB from 128K to 256K (measured below). The share of
     KV reads served from VRAM falls with length: 99% at 4K, 95% at 130K on the RX 9070.
   - Strata's own 128K default exists because "a 260K-token context brings a 64 GB PC to its memory limit"
     (DETAILS.md:78-79). At 104 GiB, 256K costs 1.8 GB more than 128K.
2. **Decode slows as the window fills.** IQ3_S went 52-53 → 48.3 (32K) → 45.5 tok/s (128K), and Q2_0 lost 31% by 262K
   (RTX 5070, DETAILS.md:64-70). IQ3_S at 262K is unmeasured.
3. **Fresh-prompt time.** Time to first token is the prompt length divided by prompt speed. Even on the RTX 5070 with
   Q2_0 that is "under 2 minutes at 128K and 4.5 minutes at 262K". On the A4000 it would be longer **[I]**.
   - Agents mostly avoid this, because Strata's prompt cache re-reads only each turn's new tokens.
   - A history rewrite, such as Hermes compacting, is a fresh read of whatever remains **[I]**.
4. **Hermes compacts its own history** at a threshold `strata connect` derives from the window (`harness.py:157-159`).
   A larger window means fewer compactions, but each turn runs closer to full.

**media-01 has run Qwen3.8 at 256K since 2026-12-11** (`strata_models`, `ansible/playbook-media-01.yaml`). What that took,
on Strata 0.2.29:

| | 128K | 256K |
| --- | ---: | ---: |
| RAM pinned for the conversation | 1.55 GiB | 3.09 GiB |
| VRAM free before the expert cache | 9.81 GiB | 9.59 GiB |
| Expert slots | 4,456 | 4,341 (2.6% fewer) |
| VRAM free with everything loaded | 905 MiB | 903 MiB |
| The `--draft-conf` Strata picks | 0.7 | 0.7 |

Its speed past 128K is still unmeasured.

**Setting `CONTEXT` explicitly matters.** Left empty it means "the largest that fits". Setup's RAM rule (arena + KV +
24 GB, `setup.py:6672-6690`) would allow 512K at 104 GiB, which is past 256K and so with YaRN **[I: before the GPU-side
cap it also applies]**.

## Pictures (2026-12-11)

**media-01's Strata reads pictures on the CPU** (`strata_vision: cpu`), for every model. Hermes sends them as pictures
(`research/hermes-agent/README.md`, decision 10).

**Why the CPU reader.** On one NVIDIA card, Strata 0.2.29 runs the GPU reader on demand: the first picture starts it and
2 minutes without one stop it (`serve/server.py`, `apply_vision_defaults`). The price is paid in text speed:
- the expert cache is then built in segments, which upstream measured ~2% slower even with no picture (RTX A6000,
  median ratio 0.978 over 5 pairs, docs/VRAM_ELASTIC.md);
- while the reader runs, it takes ~2 GiB of the cache, about a quarter of what media-01's card holds.

The CPU reader leaves the card alone. What it costs instead:

| | Measured on media-01 |
| --- | --- |
| RAM, held all the time | 1.03 GiB (the `strata-vision` process) |
| A picture's detail | at most 300 tokens (the GPU reader's limit is 1,024) |
| One 640x400 picture with a short question, thinking off | 3.2 s for the whole answer, 293 prompt tokens. The shapes, colours and word were read right |
| Expert slots | 4,339, against 4,341 before: the same |
| Disk | Qwen3.8's reader, 0.9 GB, downloaded at the first start (Qwen4's came with Qwen4) |

**What would change it:** small text in screenshots read wrongly at 300 tokens. The GPU reader is then the way to more
detail, at its cost to text speed.

## Memory bandwidth and channel count

**What Strata measured** (QUANTS.md:93-127). The box was an R9700 32 GB with an EPYC 7452: 8 channels of DDR4-2400, 106
GB/s measured. The model was UD-Q4_K_XL at 2.0 tokens per step.
- A step took 34.3 ms against a ~12.5 ms bandwidth bound.
- The CPU pool's experts took **1.2 ms of it, in parallel with the GPU**.
- The pool's kernels run at 84-97% of RAM bandwidth.
- Pool efficiency at 1 token and at 3 tokens per expert:

| CPU | Threads | 1 token per expert | 3 tokens per expert |
| --- | ---: | ---: | ---: |
| EPYC 7452 | 32 | 96-97% | 80-93% |
| **Ryzen 5600X (6-core Zen 3)** | 6 | **100%** | **85-100%** |
| Xeon E5-2643 v3 | 12 | 94-99% | 36-64% |

**On a 16 GB card [I].**
- The cache holds ~20% of the experts rather than ~50%, so the CPU path does perhaps 2-4x more:
  - ~6-11 ms per step at dual-channel DDR4-3200;
  - ~3-6 ms at media-01's ~72-85 GB/s (its rating; 43-46 GB/s measured since).
- Steps run ~50-60 ms (~50 tok/s at 2.5-3 tokens per step), and the CPU path runs alongside the GPU's work. It stays
  hidden unless it grows longer than the GPU's part.
- **Measured on media-01 since:** the CPU experts take ~15 ms of a ~43 ms window, and the GPU waits 5.5-7.3 ms of it. That
  is more than the estimate above, and not hidden (see "Where a decode window goes").
- The measured rows agree. The quad-channel, 24-core Threadripper with a 9070 XT (IQ3_S 45.2) did not beat the
  dual-channel 8-core boxes: the 5060 Ti + 3700X ran IQ3_S at 47.7-48.2, and the 9070 + 5800X3D ran IQ3_XXS at 58.

**When channels would matter [I]:** when the CPU path becomes the long one. That happens with a much lower hit rate (a
smaller card, or a model whose experts far exceed VRAM), or in the RAM-budget and low-RAM modes.

**media-01's 8 channels are rated ~72-85 GB/s, not 204, and measure 43-46 GB/s.** The EPYC 7282 is capped by its two CCD links: AMD rates it
85.3 GB/s and "optimized for 4 channels" (WikiChip, ServeTheHome). That bandwidth is also shared with nas-01. Measured
from media-01: **43-46 GB/s** of sequential reads (2026-11-16, above).

## Published measurements (Strata, 16 GB cards)

| Card | CPU | RAM | Model, context | Engine | Decode tok/s | Prompt tok/s | Expert cache | Source |
| --- | --- | --- | --- | --- | ---: | ---: | --- | --- |
| RTX A4000 | not stated (slow pool: 97-115 µs per expert) | not stated | IQ3_XXS | 0.1.45.3 | **51.2 → 57.8** (sm_86 switch set) | - | - | DETAILS.md:1520-1521 |
| RTX A4000 | not stated | not stated | IQ3_XXS, 65K | 0.1.45 | 46.0-48.4 | - | 4,686-5,435 slots | DETAILS.md:1453 |
| RTX 5060 Ti 16 GB (448 GB/s, like the A4000), Gen4 x8 at 14.1 GB/s | Ryzen 7 3700X, 8C Zen 2, 2-ch | 78 GiB (WSL2) | IQ3_S, 131K | 0.1.41 | 47.7-48.2 | 343 (4K), 598 (20K) | 3,627 slots | bench/results/2026-10-09-community-rtx-5060ti-wsl2-iq3_s-0141 |
| RX 9070 XT, 28.6 GB/s link | Threadripper 3960X, 24C | 128 GiB, **4-ch** DDR4-3200 | IQ3_S, 65K | 0.1.35 | 45.2 | 370 (4K), 601 (32K) | 4,983 slots | bench/results/2026-10-02-community-rx9070xt-windows |
| **RX 9070 (non-XT), 14.1 GB/s link** | **Ryzen 7 5800X3D, 8C Zen 3** | **64 GB, 2-ch DDR4-3200** | IQ3_XXS, 131K | 0.1.41 | **57.9-58.7** | **586 (4K), 804 (33K), 833 (130K)** | 4,776 slots | bench/results/2026-10-10-community-rx-9070 |
| RX 9070 XT | Ryzen 9 3900X | 47 GB, Linux VM | Coder IQ1_M, 32K | 0.1.30 | 30.8-35.4 | 782 (4K), 1,235 (16K) | 4,931 slots | AMD_HIP.md:429-436 |
| RTX 5070 12 GB | Ryzen 5 7600, 6C Zen 4 | 64 GB DDR5-5200 | IQ3_S / IQ3_XXS, short chat | 0.1.26 | 53 / 62 | - | - | MODELS.md history; DETAILS.md:44 |

10-15% between sessions of the same configuration has been reported (RX 9070 report). Gaps smaller than that across
rows mean nothing.

## How the hosts differ

| | media-01 | htpc-01, 5600GE (today) | htpc-01, 5600X3D |
| --- | --- | --- | --- |
| GPU | RTX A4000 16 GB, 448 GB/s | RX 9070 XT 16 GB, 640 GB/s | same |
| Link to the GPU | PCIe 4.0 **x16** in PCIE4 since 2026-12-07 (`hardware/nas-host-01.md`, "PCIE4"), ~31.5 GB/s. The runs above were at **x8**, set by PCIE2's jumpers, ~15.75 GB/s: experts copied over it cost the GPU ~9% of a decode window with 12 workers (22-24% with 22; measured above). At x16 the engine's probe reads 26.3 GB/s, against 13.5, and with engine 0.1.73 that wait is ~21% of a window ("After the move to x16") | PCIe 3.0 x16 (AMD spec), ≈ the 14.1 GB/s of the best 16 GB row | PCIe 4.0: the board is a B550 Taichi (read 2026-12-29) |
| CPU pool | 12 workers on guest CPUs 1-12 of a 24-vCPU VM, on an EPYC 7282 (Zen 2) shared with nas-01 (40 vCPU on 32 threads); compute-bound | 6C/12T Zen 3 at 35 W: enough threads to saturate its RAM (5600X row above); the 35 W cap's effect on a compute-bound pool and on the host thread is unmeasured | 6C/12T Zen 3 at 105 W, 96 MB L3 |
| Memory bandwidth | 43-46 GB/s measured read (85.3 GB/s AMD rating), shared | 2-channel DDR4-3200, 51.2 GB/s theoretical | same |
| Display | none | the 9070 XT (DP-1, read 2026-12-29), so the same reserve applies as with the 5600X3D; the iGPU could carry it | **the 9070 XT**, so Strata reserves 3,072 MiB: "~2.3 GB less [cache], a few % of speed" (`setup.py:8083-8101`) |
| RAM for Strata | ~104 GiB VM: IQ3_S with ~14 GiB spare over the 22.8 GiB measured peak of everything else | 64 GB minus the iGPU carve-out and the desktop: IQ3_XXS in practice | 64 GB minus the desktop: IQ3_XXS in practice. IQ3_S at ≥ 96 GB (max 128 GB [I: aggregator spec]) |
| n-gram table (28.8 GB of random 90-byte rows) | guest ZFS dataset `data`: 64K records, lz4 (the table is incompressible), `direct=standard`, on a zvol with 16K volblocks on the Optane 905P. Strata reads 4 KiB pages directly, 16 in flight, and each read costs a whole 64K record, 70-73 KiB from the Optane (measured above). Probe: 6,077-19,405 rows/s | SK hynix P41 NVMe, Gen3 lanes | P41 on Gen4 lanes (board permitting) |
| Up | 24/7 VM | HTPC that sleeps (Wake-on-LAN ~12 s) | same |
| Strata path | CUDA; the A4000 is measured by Strata's maintainers | HIP gfx1201; the 9070 XT is maintainer-tested; Linux `rx9070` uses plain hipBLAS | same |
| What it displaces | the A4000's workloads (Immich ML, Obico, Whisper, the Tdarr node, gpu-encoder-sweep, kohya_ss) | the 9070 XT's: llama-swap (local-deep-research's backend), ComfyUI, gaming | same, plus the iGPU's work |
| Cost | none (RAM reallocation) | 32 → 64 GB of DDR4 | the CPU (end-of-life, US-only launch) + RAM |

## Decision: which host

**The question:** run Strata on media-01 or on htpc-01, and is a 5600X3D worth buying for it?

**htpc-01 with the 5600GE.**
- For:
  - the strongest GPU;
  - its link and RAM match the best 16 GB row's;
  - an NVMe drive for the n-gram table;
  - no hypervisor.
- Against:
  - 64 GB means IQ3_XXS;
  - it is the HTPC and sleeps;
  - it displaces llama-swap, ComfyUI and gaming;
  - the RAM must be bought;
  - the 35 W cap and the Podman/SELinux path are untried for Strata.

**htpc-01 with a 5600X3D.**
- For: higher clocks, and PCIe 4.0 on a B550/X570 board. On media-01's evidence both are on decode's critical path.
- Against:
  - the gain on htpc-01 is unmeasured;
  - the 9070 XT then drives the display (a few %);
  - the CPU must be bought, and it is end-of-life.
- Not worth it for Strata alone **[I]**.

**media-01.**
- For:
  - IQ3_S fits with room;
  - it is up 24/7;
  - nothing to buy;
  - the exact card has maintainer measurements;
  - the documented Docker path.
- Against:
  - a weaker GPU on paper (measured above, it decodes in the band and reads prompts faster than any published 16 GB
    row);
  - a host shared with nas-01;
  - a ZFS read path for the table: each 4 KiB read costs a 64K record, but 16K or 4K records moved prompt speed ≤ 1.3%
    (measured above);
  - ~40 GiB of nas-host-01's RAM;
  - it displaces the A4000's workloads.

**Recommendation: media-01.** On the evidence it decodes as fast, it serves the better quant, it is always on, and it
costs nothing.

**What would change it:**
- **htpc-01 at ≥ 96 GB and kept awake.** IQ3_S then fits there too.
- **The owner preferring to keep media-01's A4000 workloads** over htpc-01's llama-swap, ComfyUI and gaming.
- **A measured htpc-01 figure >15% above media-01's** on the same quant.
- **For speed itself, a card with more VRAM**, the one lever that moved decode materially: +36-48% at 32 GB.

## Open questions (unmeasured)

- htpc-01's speed with engine 0.2.13. media-01 is measured above, and every published row is 0.1.26-0.1.45; later
  engines are faster (AMD_HIP.md:438).
- htpc-01: the desktop's RAM use, and whether the 5600GE's 35 W cap slows the host
  thread.
- media-01: `--pool-tasks`, the pool's tasks per phase (automatic: 39 at 12 workers). Half of each pool run is spent
  waiting for its last task, so a finer split might help, by ~1% **[I]**.
- media-01 at x16, the two halves of the 26% decode loss:
  - **The engine update's half.** What lowered the VRAM hit rate (81% → 74%) and doubled the adaptive-tier swaps between
    engines 0.1.59 and 0.1.73? That is upstream's to explain.
  - **The move's half.** On November's engine, is it PcieAuto's 0.40 share at x16, or slower PCIe copies since the BIOS
    change or the driver? November's engine at x16 with the share capped at 0.20 would separate the two **[I]**.

## Files

| File | What it covers |
| --- | --- |
| [iq3_s-variants.md](iq3_s-variants.md) | The IQ3_S variants of Qwen3.8-Flash-Next on Hugging Face, and which of them this deployment's Strata can load (2026-11-30) |
| [qwen4.md](qwen4.md) | Qwen4-35B-A3B on media-01's A4000 against Flash-Next: speed, quality, its 1M window, which build, and how to switch (2026-12-10) |
| [qwen4-htpc-01.md](qwen4-htpc-01.md) | Qwen4-35B-A3B on htpc-01's RX 9070 XT: ZINC, Radiance and Strata measured against each other, which one runs there and how, and what a 5600X3D would change (2026-12-29 to 2026-12-31) |

## Sources

- Strata at commit `baf16363` (`main`, 2026-11-15). Line numbers are from that commit, because `main` moves daily:
  - docs/DOCKER.md, MODELS.md, DETAILS.md, AMD_HIP.md, QUANTS.md (93-127), TROUBLESHOOTING.md, LLAMA_SWAP.md,
    VRAM_ELASTIC.md;
  - `setup.py`: `MODELS` (IQ3_S at 440-441), `CONTEXTS` 684, `ram_gb` 1089-1106, `LOW_RAM_HEADROOM_GB` 6405,
    `low_ram_gpu_gb` 6434-6442, `kv_streaming_ram_gb` 6488-6492, `ctx_ram_need` / `ram_ctx` 6672-6690, display reserves
    8083-8101;
  - `strata_control/setup_config.py:274-290`;
  - the bench/results READMEs named in the table.
- Strata at tag `v0.2.13` (`d2f09647`, the engine media-01 ran in November; image `0.2.13-cuda13`, config digest
  `sha256:255171696992…`, rerun at x16 in "After the move to x16"):
  - `strata_cli/launch/settings.py:155-163`, `from_dict`, keeps only the fields it knows;
  - `docker/entrypoint.sh:243-250`, which re-saves the preset at every start when settings are given.
- The same tag, for the recordsize section:
  - `src/platform/direct_file.cpp:307-320`: `O_DIRECT`, with 16 blocking-pread threads as the queue depth;
  - `src/ngram/ple_reader.cpp:477-479`: one or two 4 KiB pages per row;
  - `src/kernels/ngram.cpp:416-425`: no mapping kept in direct mode;
  - `src/program/generate.cpp:3059-3085`: the probe;
  - `strata_cli/bench_facts.py:535-540` and `strata_cli/bench_standard.py:900`: the bench hashes the model files before its
    start time.
  - For the decode profile: `src/program/generate.cpp:19464-19480`, the timing line; `src/core/verify.cpp:2430-2433`,
    `waitCPU`; docs/DETAILS.md:322-333, profiling; QUANTS.md:108-113,117-127, the bound and `kq_cpu_bench`.
  - For the CPU pool:
    - `src/kernels/cpu/pool.cpp:803-806`, the worker count from `STRATA_POOL_CORES`;
    - `src/program/generate.cpp:3996-4007`, the variable;
    - `include/strata/kernels/cpu/pool_plan.hpp:180-223`, its list syntax;
    - `src/program/generate.cpp:4770-4809`, `:12750-12852`, PcieAuto: when it's on and how it moves the share;
    - `include/strata/spec/window_rule.hpp:57-71`, DFlash2's window;
    - `strata_control/drafting.py:259-269`, `--draft-conf` by expert slots.
- Strata at `main` `209be8e6` (2026-12-05). This is the image media-01 ran on 2026-12-07, labeled 0.2.28, with engine
  0.1.73. Cited for "After the move to x16":
  - docs/DETAILS.md:855-880, the conversation cache;
  - `terminal/strata_cli/bench_standard.py:49-51`, `:565-575` and `:950-956`, the bench's rule against reused payloads;
  - `engine/include/strata/core/pcie_share_rule.hpp:20-32`, the share formula and its pool factor k; `:59-62`,
    `STRATA_PCIE_SHARE_MAX`;
  - `engine/src/program/generate.cpp:3185-3208`, PcieAuto's refinement under the ceiling; `:15451-15460`, its start share.
  - At tag `v0.2.28` (`e654c315`): `engine/src/program/generate.cpp:22496` and `engine/src/core/verify.cpp:1370` read
    the profiler's switches. The `strata decode timing` block is v0.2.13's, unchanged.
- This repo, hardware: `hardware/nas-host-01.md`, "Motherboard Layout" (PCIE2's jumpers, x8), "PCIE4" (the A4000,
  x16 since 2026-12-07) and "Summary" (8 × DDR4-3200).
- Ryzen 5 5600GE, AMD spec via [cpu-monkey](https://www.cpu-monkey.com/en/cpu-amd_ryzen_5_5600ge): PCIe 3.0, 2-channel
  DDR4-3200, 35 W.
- Ryzen 5 5600X3D: [TechSpot](https://www.techspot.com/specs/cpu/282921-amd-ryzen-5-5600x3d.html),
  [KitGuru](https://www.kitguru.net/components/cpu/leo-waldock/amd-ryzen-5-5600x3d-review-a-new-zen-3-cpu-in-2023/all/1/),
  [SHI](https://www.shi.com/product/46460183/AMD-Ryzen-5-5600X3D-3.3-GHz): PCIe 4.0, 105 W, 96 MB L3, no iGPU.
- EPYC 7282 bandwidth: [WikiChip](https://en.wikichip.org/wiki/amd/epyc/7282),
  [ServeTheHome](https://www.servethehome.com/amd-epyc-7002-rome-cpus-with-half-memory-bandwidth/),
  [ahelpme MLC run](https://ahelpme.com/ai/llm-inference-benchmarks-with-llamacpp-and-amd-epyc-7282-cpu/).
- OpenZFS `zfsprops(7)` as installed on media-01 (2.4.1): `direct`, `recordsize` and `overlay`.
- This repo: hardware/host-inventory.md:119-130,163; research/local-llm/docs/README.md:79-86.
