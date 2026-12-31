# Qwen4 on htpc-01 (2026-12-29)

Researched 2026-12-29 for Strata v0.2.46, which was deployed on 2026-12-30. The same day Radiance and ZINC were measured beside it, and **since 2026-12-31 ZINC
serves Qwen4 there** ([the three engines](#the-three-engines-measured-2026-12-30), [what is deployed](#what-is-deployed)). The sections on builds, speed on other
machines, limits and what to watch for are about Strata, as they were written. **[I]** marks inference.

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

- **ZINC 0.7.0 runs it, with the full 1M window.** It writes 225 tok/s in a coding chat, where Radiance wrote 162 and Strata 124. A prompt of 897,215 tokens takes 3 min 34 s, and
  Qwen4 found all three codes hidden in it.
- **What ZINC lacks:** it has no Anthropic API, so Claude Code can't use it, and it ignores `response_format` (an answer in a given JSON form) and stop words without an error. Strata and Radiance have the first two.
- **The model is Qwen4-35B-A3B.** It is the only Qwen4 with published weights. Qwen4-Max is closed, and no 27B is out.
- **The build is ggml-org's Q4_K_M** (32.9 GB), the one that ZINC's catalog names. On a 16 GB card ZINC is only fast with a build whose experts are all in Q4_K, and of six publishers' Q4_K_M files only this one is.
  Builds closer to the original, such as Unsloth's UD-Q4_K_M (KL 0.044 against 0.059 in AtomicChat's test), would run at about 20 tok/s [I].
- **The 1M window is the reason to run Qwen4 at all** (the user, 2026-12-10 and 2026-12-29). Flash-Next stops at 256K. On
  htpc-01 it costs 10.3 GiB of RAM, which is there, and about 1 GiB of the card.
- **For Strata, the card itself was the limit,** not the CPU, the RAM or the link
  ([measured](#what-limits-it-measured-2026-12-30), with its n-gram table compressed). The 5600X3D would speed up reading short prompts, by its PCIe 4.0, and not
  writing. It moves the 9070 XT from PCIe 3.0 to
  4.0. It costs no VRAM, because the display already runs on the 9070 XT. ZINC and Radiance copy experts over the link while they write, so PCIe 4.0 should help them there too: at half the link's speed,
  Radiance wrote a fifth slower. Not measured for ZINC.

## The host, read 2026-12-29

| | Today | With the 5600X3D |
| --- | --- | --- |
| CPU | Ryzen 5 5600GE, 6 cores, 35 W | 6 cores, 105 W, 96 MB of L3 cache |
| Link to the 9070 XT | PCIe 3.0 x16: the CPU's port tops out at 8 GT/s | PCIe 4.0 x16. The card and the B550 Taichi both take it |
| RAM Linux sees | 60.7 GiB, 54 available. The integrated graphics hold 2 GiB | about 62.7 GiB [I] |
| RAM speed | 3200 MT/s until 2026-12-30, then 2133: with XMP it flipped bits, without it a test of 527 GiB found none | the same sticks |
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

## The three engines, measured 2026-12-30

The same requests on the same PC: 5600GE, RAM at 2133 MT/s, PCIe 3.0 x16 (13.3 GB/s), kernel 7.3.9, 1M window, thinking on, Qwen's sampling. `ansible/files/htpc-01/zinc/engine-bench.py` sends them. Single prompts are the middle of nine answers for ZINC, of three for the others.

| | ZINC 0.7.0 | Radiance 2.14.0 | Strata 0.2.46 |
| --- | ---: | ---: | ---: |
| Build | ggml-org Q4_K_M, 32.9 GB | davetha IQ4R-V4, 42.7 GB | GSQ-RCO-Q4_K_S, 20.9 GB |
| Writing, coding chat to 56K tokens | **217-225 tok/s** | 162 | 124 |
| Writing, short / 4K / 16K prompt | **213 / 233 / 219** | 174 / 169 / 185 | 112 / 131 / 129 |
| First word, 4K / 16K prompt | **0.6 / 1.8 s** | 1.3 / 2.5 s | 2.6 / 5.6 s |
| First word, 897,000 tokens | 212-214 s | 214 s | 285 s, see below |
| 40 questions / 2 tool calls | 39 / 2 | 38 / 2 | 40 / 2 |
| 30 minutes of mixed requests | 76, none failed, 225 to 220 tok/s | 75, none failed, 176 to 173 | not run |
| RAM left in the chat | 38 GiB | 25 GiB | 25 GiB |
| JSON forms / Anthropic API / key / idle unload | no / no / no / no | yes / yes / yes / yes | yes / yes / yes / yes |

- **The questions don't rank them.** One or two of 40 is chance.
- **ZINC's two drafters are level here:** 225 tok/s in the chat with DFlash2, its default, and 215 with MTP.
- **Loading ZINC** takes 28 to 40 s while its files are in the RAM, and 59 s when they aren't, as after ComfyUI has used it. The first short answer then takes another 12.5 s, because the n-gram table is still coming from the SATA SSD.
- **A trap for all three: btrfs compression.** The data disk compresses every file. Strata's n-gram table was stored that way at first, which cost it a third of its writing speed and four fifths of its reading speed on fresh text. The numbers here are from after the repair, except the 285 s.
  Everything under "Measured with Strata" below is from before it, so its writing figures are too low, and its conclusion that the card is the limit is less certain. The models folder now has `chattr +C`.
- **Not tested:** Radiance's newer build (StillDeadcode, 2026-12-15) and Strata 0.2.47, both of which might do better; more than 30 minutes of any of them; ZINC over PCIe 4.0, where its author has 217-262 tok/s.

## Measured with Strata (2026-12-30)

Strata 0.2.46 (engine 0.1.98), `GSQ-RCO-Q4_K_S`, 1M window, 5600GE, RAM at 2133 MT/s, kernel 7.3.9. Strata's standard benchmark:
the middle of three requests, with the lowest and the highest.

| | MTP | DFlash2, first run | DFlash2, second run |
| --- | --- | --- | --- |
| Writing, short prompt | **96.9** (86-105) | 93.8 (69-99) | 82.0 (78-83) |
| Writing, 4K prompt | **92.5** (92-107) | 77.6 (58-81) | 72.9 (65-112) |
| Writing, 16K prompt | **102.1** (101-108) | 77.8 (74-80) | 81.4 (65-98) |
| Reading, 4K prompt | 3,322 (1,756-3,350) | 3,375 (1,725-3,382) | 3,384 (1,746-3,391) |
| Reading, 16K prompt | 4,484 (4,388-4,534) | 4,516 (3,249-4,547) | 4,530 (3,247-4,558) |
| Reading, 897,142 tokens | | | 3,150: first word after 284.8 s |
| Sanity checks | 10 of 12 | 11 of 12 | 10 of 12 |

- **MTP stays.** It writes 3-25% faster than the better DFlash2 run, and varies less. That contradicts the owners above, whose
  DFlash2 figures are higher. Theirs are at 256K, with another build or a faster machine.
- **Experts on the card:** 5,960 of 10,240 with MTP (58%), against 51% expected.
- **RAM:** 25-27 GiB stay available while it is loaded, also during the long prompt. That is above the 10-15 GiB at which
  Strata aborted for others.
- **Heat and power** in the second run: the CPU at most 73 °C, the card at most 68 °C, its memory 94 °C. The card has a limit of
  304 W, and jumped to 400-516 W for moments.
- **Not measured:** the RAM at a higher speed, and the 5600X3D.

### What limits it (measured 2026-12-30)

One part at a time was slowed down for a benchmark. What makes Qwen4 slower is what it waits for. MTP, with Strata's own timing
switched on, which costs some speed. Two runs at full speed show how much the figures vary by themselves.

| | Reading 4K, tok/s | Reading 16K, tok/s | Writing, tok/s (nine answers) | Time per step of writing |
| --- | ---: | ---: | ---: | ---: |
| Full speed, twice | 3,255 / 3,315 | 4,494 / 4,471 | 82 / 94 | 24.3 / 23.6 ms |
| CPU at 3.0 GHz, not 4.4 | 3,250 | 4,416 | 83 | 24.3 ms |
| CPU at 2.0 GHz | 3,158 | 4,345 | 89 | 24.0 ms |
| PCIe 2.0, half the speed | **2,194** | **3,910** | 89 | 23.8 ms |
| PCIe 1.0, a quarter | **1,182** | **2,684** | 80 | 27.5 ms |

- **A faster CPU does nothing.** At less than half its clock, Qwen4 writes as fast, and reads 3-5% slower.
- **PCIe 4.0 would help reading, and short prompts most.** From the step between 2.0 and 3.0, it would make a 4K prompt at most 35%
  faster (0.9 s in place of 1.2 s), and a 16K prompt at most 8% [I]. For 900,000 tokens that is about 3% [I]. Writing doesn't change.
- **Faster RAM would do little.** In each step of writing, the card waits 2.3-3.6 of 24 ms for the experts that the CPU computes. That
  is all that RAM could ever shorten, and 3200 MT/s in place of 2133 would shorten it by a third at best: 3-5% [I].
- **The rest is the card's own work,** about 85% of each step. More power doesn't speed it up: while writing, the core already runs at
  3,070 MHz, and the card draws 193 W of its 304. Held at 2,300 MHz, it writes 8% slower and reads 11-13% slower, on 117 W. So a
  quarter less clock costs only a tenth, and a higher one would gain little [I]. The time goes into many small steps in Strata's
  code for this card.
- **On a new topic it starts slower,** at 57-74 tok/s for the first 128 tokens. The steps take as long as later. It gets fewer words
  out of each, because fewer of the drafter's guesses are right.

## Against media-01's Qwen4

media-01 serves Qwen3.8-Flash-Next, with Qwen4 one `strata-model qwen4` away (read 2026-12-29, Strata 0.2.35).

| | media-01, measured 2026-12-10 | htpc-01, measured 2026-12-30 |
| --- | --- | --- |
| Build | UD-Q4_K_XL | GSQ-RCO-Q4_K_S |
| Drift | 0.015 | 0.021 |
| Window | 1M | 1M |
| Writing | 105-118 tok/s (MTP) | 92-102 tok/s (MTP) |
| Reading prompts | 2,600-2,800 tok/s | 3,150-4,480 tok/s |
| Availability | always on | sleeps, and shares its card |

- **Why the 9070 XT doesn't write much faster, though it is the stronger card:**
  - **Writing hardly uses that strength.** Each word needs only a small part of the model. Most of the time goes to many small
    steps. On htpc-01, waiting for the CPU to compute the experts that aren't on the card is only 10-15% of it.
  - **Strata's code for this card is less finished.** Its log says the experts of `UD-Q4_K_XL` run on the "default kernel" there,
    and one owner timed the card's own part as slower than an RTX 3060's ([#9923], open). The faster path is reserved for the
    32 GB R9700. That card has the same chip and holds every expert, and still writes `UD-Q4_K_XL` at only 118-123 tok/s
    (0.2.46 release notes, Windows).
  - **Reading prompts does use it:** 5,250-5,840 tok/s with media-01's build on a 7800X3D machine, against media-01's
    2,600-2,800. htpc-01 reads at up to 4,480. Its PCIe 3.0 link holds back short prompts most ([above](#what-limits-it-measured-2026-12-30)).
  - **DFlash2 on the A4000 is unmeasured,** so media-01 might gain from it too.
- **For Qwen4 alone, media-01 is enough,** with nothing to build.
- **The reason for htpc-01 is both models at once:** Flash-Next on media-01 for Hermes, Qwen4 on htpc-01.

## The CPU swap

Written before the measurements above, which settle it: the only gain for Qwen4 is PCIe 4.0 while it reads.

- **For:** faster prompts, 2 GiB of RAM back, and PCIe 4.0 for the SK hynix P41 (the games drive) if it sits in the CPU's own
  M.2 slot.
- **Against:** 105 W in place of 35 W, so the cooler and case have to handle it. The board's own video outputs stop working,
  so there is no fallback display if the 9070 XT fails.
- **Order:** it isn't needed first. Qwen4 should run well on the 5600GE, and the swap changes no setting.

## Engines

| Engine | Writing on a 9070 XT with UD-Q4_K_XL | Verdict |
| --- | ---: | --- |
| **ZINC**, ROCm | 217-225 tok/s on htpc-01 with ggml-org's Q4_K_M | **Deployed since 2026-12-31.** The fastest here. One developer, and no container of its own |
| **Radiance**, ROCm | 162-185 tok/s on htpc-01 with IQ4R-V4 | Second in speed, and complete: JSON forms, Anthropic API, key, idle unload. One developer under a pseudonym, whose project page is gone. Refuses htpc-01's `amdgpu.cwsr_enable=0` unless told otherwise |
| **Strata** | 112-131 tok/s on htpc-01 | Deployed for a day. The most complete, with the most people behind it, and media-01's engine |
| RustingStrata, Vulkan | 59-87 tok/s (1.5.0) | Second choice. It is now at 1.9.1, and no newer numbers for this card turned up |
| llama.cpp, ROCm | 51-65 tok/s (b12980), with 9 GiB of experts kept on the card | Would have been the least work: htpc-01's llama-swap, gone since, ran llama.cpp on Vulkan. Reads prompts at about 1,700 |
| gojo, Vulkan | none for this card | Rejected: four days old, one developer, and its README labels the license "No Anthropic / No Claude" |

A search of every engine with code for this kind of card (2026-12-30) found 15 that could run Qwen4 with 1M tokens on it. Only ZINC's published numbers matched Radiance's.

## What to watch for with Strata

- **Skip Strata 0.2.45.** On Linux with a 9000-series card it crashed at start ([#12253]) or cut off Qwen4's answers
  ([#12265]). 0.2.46 fixes both, but is hours old.
- **Prompts may read slower on 0.2.45 and 0.2.46.** Two Windows owners of these cards measured 30-49% less than on 0.2.44
  ([#12360], [#12377], both open). htpc-01 doesn't show it: it reads faster than expected.
- **Set the display reserve by hand.** Strata keeps up to 3 GiB of the card free when it drives a desktop. Under `gpu-mode` no
  desktop runs beside it, so 1 to 1.3 GiB is enough, as the 9070 XT owners above use. htpc-01 uses 1 GiB.
- **Keep the n-gram table on the SSD** (`ple-io=direct`). On Linux, Strata can abort while reading a prompt when only 10-15 GiB
  of RAM is free ([#12010], open). With the table in RAM, a 1M window would leave htpc-01 about 4 GiB [I].
- **The 1M window:**
  - **RAM:** the conversation takes 10.3 GiB when Strata starts, full or not. About 24 GiB stay free with the n-gram table on
    the SSD [I]. That is more than the 10-15 GiB at which Strata aborts, but it rules the table out of RAM.
  - **A restart loses the conversation,** and so does switching `gpu-mode` to something else. The next message then reads all of
    it again, which takes minutes for a long one.
  - **I found no published prompt near 1M on this card,** other than htpc-01's own above. The longest is 224K, read at about 4,100 tok/s on Windows ([#9810]).
    A 9070 XT owner on Linux ran a 1M window with 32 GB of RAM, and Strata stalled, probably for lack of RAM ([#11266]).
    0.2.42 fixed how it counts that memory.
  - **Recall at 1M is tested for media-01's build, not this one.** `UD-Q4_K_XL` got 97% there (`qwen4.md`). If `Q4_K_S` misses
    things in long chats, `UD-Q4_K_XL` runs here too, with 40% of its experts on the card.
- **The power profile.** htpc-01 runs `balanced-bazzite`. On the same card, a balanced profile cut llama.cpp's ROCm prompt
  speed to a third in two of three runs. It is untested with Strata.
- **Lost tool calls look fixed.** Qwen4 sometimes writes a tool call inside its thinking, and Strata dropped it. Strata recovers
  those since 0.2.35 ([#10174]), checked on captured text and not with a live model. One report of it is still open ([#8057]).
- **One user of the card at a time.** ComfyUI, Strata, Tdarr, the GPU encoder benchmark (`gpu-mode sweep`) and games each
  need the 9070 XT, and htpc-01 sleeps when idle. An always-on assistant belongs on media-01.

## What is deployed

- **ZINC 0.7.0 behind llama-swap 287, in one container** (`ansible/files/htpc-01/zinc/`), built on htpc-01 because the project publishes none. llama-swap gives it what it lacks: a key, a start on demand, an end after an idle hour, and Qwen's defaults for thinking and sampling.
  ZINC by itself leaves thinking off and always takes the likeliest word.
- **The address** is `llm.htpc-01.<domain_name>`, for programs that speak the OpenAI API. The model is `qwen4-35b-a3b`, or `qwen4-35b-a3b-no-thinking`. The key is the one of media-01's Strata.
- **`gpu-mode llm`** gives it the card and loads Qwen4 at once. An hour after the last request the card and the RAM are free. The PC stays awake while Qwen4 is loaded.
- **It can't reach the internet or the LAN.** It is one developer's program, and it reads every chat.
- **An update** is a change in `files/htpc-01/zinc/Containerfile` and of `zinc_image` in `playbook-htpc-01.yaml`, after reading the release notes. `playbook-htpc-01-zinc-bench.yaml` repeats the measurements above.
- **htpc-01 isn't always on,** and other uses take the card. Hermes stays on media-01.

## Sources

- ZINC v0.7.0: `docs/ROCM.md` ("Qwen4 on 16 GB"), `docs/API.md`, `src/model/catalog.zig`, `src/model/loader_cuda.zig`. llama-swap v287: `docs/config.example.yaml`.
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
