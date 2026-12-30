# Qwen4 on htpc-01 (2026-12-29)

Researched 2026-12-29 against Strata v0.2.46, released that day. **[I]** marks inference. Nothing was run on htpc-01: its
hardware was read, and every speed is someone else's measurement on the same card.

**The questions:**
- Which Qwen4 model and build can htpc-01 run, now that it has 64 GB of RAM, and with which engine?
- What would the Ryzen 5 5600X3D change, in place of the 5600GE?

**Three terms:**
- **Experts** are most of the model: 10,240 blocks, of which each word uses a few. Strata keeps the most-used ones on the card
  and the rest in RAM, where the CPU computes them. More on the card is faster.
- **The n-gram table** is a lookup file that every build needs, 21.8 GB for this one. It can stay on the SSD.
- **A drafter** guesses the next few words so that the model writes several at a time. Strata's default for Qwen4 is MTP. DFlash2
  is another, chosen by name.

## Bottom line

- **The model is Qwen4-35B-A3B.** It is the only Qwen4 with published weights. Qwen4-Max is closed, and no 27B is out.
- **Run ISTA-DASLab's `GSQ-RCO-Q4_K_S` build (20.9 GB) on Strata 0.2.46, with a 1M window.**
  - It scored the same as the full-size model on four benchmarks (79.9 against 79.4).
  - About half of its experts fit on the 9070 XT, and the rest run from RAM.
- **The 1M window is the reason to run Qwen4 at all** (the user, 2026-12-10 and 2026-12-29). Flash-Next stops at 256K. On
  htpc-01 it costs 10.3 GiB of RAM, which is there, and about 1 GiB of the card.
- **64 GB of RAM no longer limits the choice.** Every build up to `UD-Q8_K_XL` (40.5 GB) fits. Speed is what falls with size,
  and past `Q4_K_S` there is little closeness left to gain.
- **The 5600X3D helps prompts, not writing,** and a 1M window makes prompts longer. It moves the 9070 XT from PCIe 3.0 to
  4.0. It costs no VRAM, because the display already runs on the 9070 XT.
- **Strata is the fastest engine with real evidence on this card.** llama.cpp is the least work, at roughly half the writing
  speed.

## The host, read 2026-12-29

| | Today | With the 5600X3D |
| --- | --- | --- |
| CPU | Ryzen 5 5600GE, 6 cores, 35 W | 6 cores, 105 W, 96 MB of L3 cache |
| Link to the 9070 XT | PCIe 3.0 x16: the CPU's port tops out at 8 GT/s | PCIe 4.0 x16. The card and the B550 Taichi both take it |
| RAM Linux sees | 60.7 GiB, 54 available. The integrated graphics hold 2 GiB | about 62.7 GiB [I] |
| Display | on the 9070 XT (DP-1). Nothing is plugged into the board's outputs | the same |
| `gpu-mode` | finds the card by its PCI ID | keeps working |

- With no Steam session running, the 9070 XT has nearly all of its 16 GB free (57 MiB in use, measured 2026-12-04).
- Disk: 719 GB free on the data SSD. Strata needs about 67 GB for this build.

## Which build

"Drift" is how far a build's next-word odds are from the full-size model's (KL, from Strata's catalog; lower is better).
"On the card" is for a 1M window, and worked out [I]: a 9070 XT owner has 9 GiB for experts at 256K ([#12360]), and the index of
a 1M window takes 0.9 GiB of that.

| Build | File | Drift | Benchmarks against full size | Experts on the card |
| --- | ---: | ---: | ---: | ---: |
| Strata Compact | 11.5 GB | 0.213 | | all |
| GSQ-RCO-IQ3_XXS | 15.5 GB | | 100.2% (five tests) | 73% |
| GSQ-RCO-Q3_K | 16.6 GB | 0.050 | 99.8% (four tests) | 67% |
| **GSQ-RCO-Q4_K_S** | **20.9 GB** | **0.021** | **100.6% (four tests)** | **51%** |
| UD-Q4_K_XL (media-01's) | 25.1 GB | 0.015 | | 40% |
| UD-Q6_K_XL | 30.5 GB | 0.012 | | 33% |
| UD-Q8_K_XL | 40.5 GB | 0.012 | | 24% |

- **`Q4_K_S`** has less than half of `Q3_K`'s drift, and is 4 GB smaller than `UD-Q4_K_XL` for nearly the same closeness.
- **`Q3_K` is the one to try if `Q4_K_S` feels slow.** Its makers recommend it, and found no meaningful difference between
  the two.
- **Skip Compact.** It fits the card whole, but picks a different next word than the original 11% of the time.
- **Skip `Q6` and `Q8`.** They gain little, and leave more of the work to the CPU.
- **File sizes** are from the makers' model card and Strata's catalog, which agree to the byte. The table in Strata's
  `QWEN4_35B.md` gives larger ones for the `Q3_K` and `Q4_K_S` family, and is out of date.

## Speed on the same card

All are an RX 9070 XT 16 GB with Qwen4-35B-A3B on Strata. Methods differ, so compare loosely.

| Machine | Build | Drafter | Strata | Writing, tok/s | Reading prompts, tok/s | Source |
| --- | --- | --- | --- | ---: | ---: | --- |
| **PCIe 3.0 x16** (12.6 GB/s), 4-core CPU, Linux container | UD-Q4_K_XL | MTP | 0.2.29 | 90-100 prose, 105-125 code | | [#9923] |
| Ryzen 7 7800X3D, Linux | UD-Q4_K_XL | MTP | engine 0.1.75.1 | 88-113 | 5,250-5,840 | [Linux report] |
| 28 GB/s link, Linux | a Q6_K build | MTP | 0.2.36-0.2.38 | 72-128 | 4,600-4,860 at 116K | [#11588] |
| **14.4 GB/s link**, Ryzen 9 5900X, 64 GB DDR4, Linux | GSQ-RCO-IQ3_S | DFlash2 | 0.2.37, 0.2.45 | 138-144 mixed, 217-223 math | 3,040-3,290 at 125K | [#12265] |
| 96 GB DDR5, Windows | **GSQ-RCO-Q4_K_S** | DFlash2 | 0.2.44 | 139-203 | 4,536 at 163K | [#12360] |
| the same | **GSQ-RCO-Q4_K_S** | DFlash2 | **0.2.46** | 103-191 | 3,155 at 183K | [#12360] |

**Expected on htpc-01 with `Q4_K_S` and a 1M window [I]:**

| | 5600GE | 5600X3D |
| --- | --- | --- |
| Writing, default drafter (MTP) | 90-125 tok/s | about the same |
| Writing, DFlash2 | 100-190 tok/s | about the same |
| Reading a long prompt | at most 3,000 tok/s | 3,000-5,000 tok/s |
| First read of a full 1M tokens | 6 minutes or more | 3.5 to 6 minutes |

- **Where the writing figures come from:** the PCIe 3.0 machine, on December's early engines, had 52% of its experts on the
  card, as htpc-01 would at 1M. The DFlash2 range is [#12360]'s on 0.2.46, at 256K.
- **Why writing barely moves with the CPU:** the 4-core machine on PCIe 3.0 writes as fast as the 7800X3D one, with the same
  build and drafter.
- **Why prompts do:** a prompt copies the missing experts to the card over the link. The two slow-link machines are the ones
  htpc-01 resembles today.
- **Why the prompt range is so wide:** 0.2.46 read 30% slower than 0.2.44 on the one machine that ran this build with both. The
  3,000 for the 5600GE is a ceiling, because it comes from a smaller build with more of its experts on the card.

## Against media-01's Qwen4

media-01 serves Qwen3.8-Flash-Next, with Qwen4 one `strata-model qwen4` away (read 2026-12-29, Strata 0.2.35).

| | media-01, measured 2026-12-10 | htpc-01, expected [I] |
| --- | --- | --- |
| Build | UD-Q4_K_XL | GSQ-RCO-Q4_K_S |
| Drift | 0.015 | 0.021 |
| Window | 1M | 1M |
| Writing | 105-118 tok/s (MTP) | 90-125 tok/s with MTP, 100-190 with DFlash2 |
| Reading prompts | 2,600-2,800 tok/s | up to 3,000, or 3,000-5,000 with the 5600X3D |
| Availability | always on | sleeps, and shares its card |

- **Why the 9070 XT doesn't write much faster, though it is the stronger card:**
  - **Writing hardly uses that strength.** Each word needs only a small part of the model. Most of the time goes to many small
    steps, and to waiting for the CPU to compute the experts that aren't on the card. Both cards have 16 GB, so both wait.
  - **Strata's code for this card is less finished.** Its log says the experts of `UD-Q4_K_XL` run on the "default kernel" there,
    and one owner timed the card's own part as slower than an RTX 3060's ([#9923], open). The faster path is reserved for the
    32 GB R9700. That card has the same chip and holds every expert, and still writes `UD-Q4_K_XL` at only 118-123 tok/s
    (0.2.46 release notes, Windows).
  - **Reading prompts does use it:** 5,250-5,840 tok/s with media-01's build on a 7800X3D machine, against media-01's
    2,600-2,800. htpc-01's PCIe 3.0 link probably holds that back [I], and the 5600X3D would lift it.
  - **DFlash2 on the A4000 is unmeasured,** so media-01 might gain from it too.
- **For Qwen4 alone, media-01 is enough,** with nothing to build.
- **The reason for htpc-01 is both models at once:** Flash-Next on media-01 for Hermes, Qwen4 on htpc-01.

## The CPU swap

- **For:** faster prompts, 2 GiB of RAM back, and PCIe 4.0 for the SK hynix P41 (the games drive) if it sits in the CPU's own
  M.2 slot.
- **Against:** 105 W in place of 35 W, so the cooler and case have to handle it. The board's own video outputs stop working,
  so there is no fallback display if the 9070 XT fails.
- **Order:** it isn't needed first. Qwen4 should run well on the 5600GE, and the swap changes no setting.

## Engines

| Engine | Writing on a 9070 XT with UD-Q4_K_XL | Verdict |
| --- | ---: | --- |
| **Strata** | 88-125 tok/s (December versions up to 0.2.32) | **Use this.** It has a container for this card (`rocm-gfx120x`), and the repo knows it from media-01 |
| RustingStrata, Vulkan | 59-87 tok/s (1.5.0) | Second choice. It is now at 1.9.1, and no newer numbers for this card turned up |
| llama.cpp, ROCm | 51-65 tok/s (b12980), with 9 GiB of experts kept on the card | Least work: htpc-01's llama-swap already runs llama.cpp, on Vulkan. Reads prompts at about 1,700 |
| gojo, Vulkan | none for this card | Rejected: four days old, one developer, and its README labels the license "No Anthropic / No Claude" |

## What to watch for

- **Skip Strata 0.2.45.** On Linux with a 9000-series card it crashed at start ([#12253]) or cut off Qwen4's answers
  ([#12265]). 0.2.46 fixes both, but is hours old.
- **Prompts may read slower on 0.2.45 and 0.2.46.** Two Windows owners of these cards measured 30-49% less than on 0.2.44
  ([#12360], [#12377], both open). Nobody has reported it on Linux. If htpc-01 reads well under 3,000 tok/s, compare it with
  0.2.44.
- **Set the display reserve by hand.** Strata keeps up to 3 GiB of the card free when it drives a desktop. Under `gpu-mode` no
  desktop runs beside it, so 1 to 1.3 GiB is enough, as the 9070 XT owners above use [I].
- **Keep the n-gram table on the SSD** (`ple-io=direct`). On Linux, Strata can abort while reading a prompt when only 10-15 GiB
  of RAM is free ([#12010], open). With the table in RAM, a 1M window would leave htpc-01 about 4 GiB [I].
- **The 1M window:**
  - **RAM:** the conversation takes 10.3 GiB when Strata starts, full or not. About 24 GiB stay free with the n-gram table on
    the SSD [I]. That is more than the 10-15 GiB at which Strata aborts, but it rules the table out of RAM.
  - **A restart loses the conversation,** and so does switching `gpu-mode` to something else. The next message then reads all of
    it again, which takes minutes for a long one.
  - **I found no published prompt near 1M on this card.** The longest is 224K, read at about 4,100 tok/s on Windows ([#9810]).
    A 9070 XT owner on Linux ran a 1M window with 32 GB of RAM, and Strata stalled, probably for lack of RAM ([#11266]).
    0.2.42 fixed how it counts that memory.
  - **Recall at 1M is tested for media-01's build, not this one.** `UD-Q4_K_XL` got 97% there (`qwen4.md`). If `Q4_K_S` misses
    things in long chats, `UD-Q4_K_XL` runs here too, with 40% of its experts on the card.
- **The power profile.** htpc-01 runs `balanced-bazzite`. On the same card, a balanced profile cut llama.cpp's ROCm prompt
  speed to a third in two of three runs. It is untested with Strata.
- **Lost tool calls look fixed.** Qwen4 sometimes writes a tool call inside its thinking, and Strata dropped it. Strata recovers
  those since 0.2.35 ([#10174]), checked on captured text and not with a live model. One report of it is still open ([#8057]).
- **One user of the card at a time.** ComfyUI, llama-swap, Tdarr, the GPU encoder benchmark (`gpu-mode sweep`) and games each
  need the 9070 XT, and htpc-01 sleeps when idle. An always-on assistant belongs on media-01.

## What a deployment would take

- A Podman unit for `ghcr.io/niko1221/strata:0.2.46-rocm-gfx120x`. The existing `docker_compose_strata` role is for Docker and
  NVIDIA, so it can't be reused as it is.
- A new `gpu-mode` choice, so that Strata takes turns with the card's other users.
- A Caddy page and a sleep inhibitor, as ComfyUI has.
- Then Strata's standard benchmark at a 1M window: `Q4_K_S` with DFlash2 and with MTP, and `Q3_K`. One prompt of several
  hundred thousand tokens with a fact to find in it. If the CPU is swapped, both before and after.

## Sources

- Strata v0.2.46: `docs/QWEN4_35B.md`, `AMD_HIP.md`, `DOCKER.md`, `terminal/strata_control/qwen4_family.py` and `qwen4_fit.py`,
  and the release notes 0.2.30-0.2.46.
- Model cards: [ISTA-DASLab's GSQ-RCO builds](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) and
  [Strata's own packs](https://huggingface.co/strata-engine/Qwen4-35B-A3B-Strata).
- llama.cpp and RustingStrata on this card: [OINF](https://oinf.org/notes/running-qwen4-35b-a3b-on-rx-9070-xt), 2026-12-04.
- Which Qwen4 models exist: [heise](https://www.heise.de/en/news/Qwen4-opens-up-Alibaba-releases-model-with-open-weights-11549776.html),
  [Yotta Labs](https://www.yottalabs.ai/post/qwen-4-release-date-what-is-known-how-to-prepare-2026).
- [gojo](https://github.com/wfzyx/gojo).
- media-01's figures: [qwen4.md](qwen4.md).

[#8057]: https://github.com/Niko1221/Strata/issues/8057
[#9810]: https://github.com/Niko1221/Strata/issues/9810
[#9923]: https://github.com/Niko1221/Strata/issues/9923
[#10174]: https://github.com/Niko1221/Strata/issues/10174
[#11266]: https://github.com/Niko1221/Strata/issues/11266
[#11588]: https://github.com/Niko1221/Strata/issues/11588
[#12010]: https://github.com/Niko1221/Strata/issues/12010
[#12253]: https://github.com/Niko1221/Strata/issues/12253
[#12265]: https://github.com/Niko1221/Strata/issues/12265
[#12360]: https://github.com/Niko1221/Strata/issues/12360
[#12377]: https://github.com/Niko1221/Strata/issues/12377
[Linux report]: https://github.com/Niko1221/Strata/tree/main/docs/bench-results/2026-12-05-community-rx-9070-xt-linux-hip
