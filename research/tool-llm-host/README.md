# A host for a tool-calling LLM beyond the Jetson's Qwen3.5-4B (2026-11-24)

The question: which hardware under $500 runs a tool-calling LLM more capable than turingpi-jetson-01's Qwen3.5-4B,
preferably at low power?
- Researched 2026-11-24 from vendor price lists, llama.cpp's benchmark threads, project READMEs, reviews and price
  trackers. Nothing was run on any host.
- **[I]** marks inference. **[C]** marks a vendor's or project's own claim. **U** marks a figure taken from search
  results because the source page refused the fetch.
- Prices are listings or tracker figures on the date read, and they move fast.

**Constraints:**
- **The owner's (2026-11-24):**
  - tool calls;
  - more capable than the Jetson's Qwen3.5-4B;
  - under $500;
  - low power preferred;
  - a Mac mini is already known about.
- **Assumed use:** a general model behind an OpenAI-compatible API, for subagents and small tasks. That is the owner's
  framing in [../turing-pi-cluster/rk1-larger-llms.md](../turing-pi-cluster/rk1-larger-llms.md). Home Assistant voice
  is not the use.
- **"More capable" means a higher tool-calling score on the same vendor's scale.** Qwen's cards give BFCL v4 of:
  - 50.3 for Qwen3.5-4B;
  - 66.1 for Qwen3.5-9B;
  - 67.3 for Qwen3.5-35B-A3B.

  The full table is in that doc's [Quality](../turing-pi-cluster/rk1-larger-llms.md#quality) section.

## Bottom line

**Memory is the cost, and memory prices are up.**
- Qwen3.5-9B needs about 5.5 GB at Q4_K_M, and a 35B-A3B model about 20 GB.
- The Jetson's 8 GB already needed swap for a ~5 GB model.
- New hardware with enough memory now costs more than $500:

  | Hardware | Price now |
  |---|---|
  | Orin NX 16GB | $999 |
  | Radeon 780M mini PC with 32 GB | $649–$950 |
  | Arc Pro B50 16 GB | $639–$770 |

**Best: the Arc B580 the owner already has in media-01, shared with transcoding.**
- It costs $0 and sits in a host that is already on, so there is no second machine to run.
- Against the 1080 Ti it gives 1.2–1.4× the generation and about 2× the prompt reading.
- Transcoding should leave about 9 GB of its 12 [I], which is enough for Qwen3.5-9B. See
  [The B580 already in media-01](#the-b580-already-in-media-01).

**Second: the owner's i7-7700 / Z170 / GTX 1080 Ti box, also $0.**
- **Fits:** its 11 GB of VRAM holds Qwen3.5-9B entirely.
- **Speed:** llama.cpp's table measures the 1080 Ti at 61–62 tok/s generation and 1,084–1,138 tok/s prompt reading on
  Llama 2 7B Q4_0. Scaled to the 9B, that is about 40 and 800 [I].
  - On the same test model, that is 3.3× the Orin NX's generation (18.4) and 2.1× its prompt reading (513).
- **Cost:** power. The card is rated at 250 W, and Pascal runs on its last driver branch (580).

**A 12 GB card is the paid upgrade, at $300–350.**
- Over the 1080 Ti it gives 1.2–1.4× the generation, about 2× the prompt reading, and 1 GB more VRAM.
- That extra gigabyte holds a 27B model at IQ3_XXS. A B580 owner measured one at 18 tok/s.
- In the Z170 box, that means a used RTX 3060. Intel's supported platforms for the Arc B580 start at 10th-gen Core
  with Resizable BAR, and the i7-7700 is 7th gen.

**kindi is worth a trial on the same box, for models that don't fit in 11 GB.**
- It's an engine for older GPUs and supports `tools` and `tool_choice`.
- **Its claim [C]:** on a GTX 1080 8 GB, Nemotron 3.5 Lightning 30B-A3B runs at 89.5 tok/s generation and 687 tok/s
  prompt reading.
- **Caveat:** the comparison it rests on, 4.7 tok/s from llama.cpp on the same card, is unexplained. Its own P100 row
  has llama.cpp at 118.
- **Maturity:** v0.7.1, one author.

**The low-power pick is a used Orin NX 16GB in the Turing Pi.**
- About $280–380 used (one guide, August 2026), and about 26 W.
- The 9B runs at about 12 tok/s generation and 380 tok/s prompt reading [I].
- It takes the same image and Ansible role as the Jetson now [I].

## Options under $500

| Option | Cost | Model | Generation (tok/s) | Prompt reading (tok/s) | Power | Main risk |
|---|---|---|---|---|---|---|
| Arc B580 in media-01, beside transcoding | $0, owned | Qwen3.5-9B Q4_K_M | ~50–60 [I] | ~1,400–1,800 [I] | the host is already on; 190 W card | VRAM and compute shared with Jellyfin and Tdarr |
| 1080 Ti box, llama.cpp | $0, owned | Qwen3.5-9B Q4_K_M, all in VRAM | ~40 [I] | ~800 [I] | 250 W board power | Pascal: driver 580 and a CUDA 12.9 build |
| 1080 Ti box, kindi | $0, owned | Nemotron 3.5 Lightning 30B-A3B; Ternary Bonsai 9B/27B | 89.5 on a GTX 1080 [C] | 687 on a GTX 1080 [C] | as above | v0.7.1, one author, unverified claims |
| Used RTX 3060 12 GB in the Z170 box | $300–350 used | Qwen3.5-9B Q4_K_M | ~50 [I] | ~1,700 [I] | 170 W | a used card |
| Arc B580 in a host with Resizable BAR | about $350 new | Qwen3.5-9B; a 27B at IQ3_XXS | ~50–60 [I]; 18.2 for the 27B | ~1,400–1,800 [I]; 415–479 for the 27B | 190 W | not a supported platform in the Z170 box |
| Used Orin NX 16GB in the Turing Pi | $280–380 used | Qwen3.5-9B Q4_K_M | ~12 [I] | ~380 [I] | ~26 W | finding one used; QSPI reflash |
| Radeon 780M mini PC, 32 GB+ | over $500 new; $367 barebone with RAM you already own | Qwen3.5/3.6-35B-A3B | 15.8–20.5 (Q8_0, measured) | 325–338 (measured) | 6 W idle, 74–89 W loaded | price |
| RK1, owned (NPU engine) | $0 | MiniCPM-V-4.7-35B-A3B | 4.9–5.7 | 34–44 | not measured | slow prompt reading |

## The B580 already in media-01

The owner, 2026-11-24: the B580 sits in nas-host-01 and is passed through to media-01 for transcoding. Its
llama.cpp speeds are in [A 12 GB card instead](#a-12-gb-card-instead-rtx-3060-or-arc-b580).

**What transcoding puts on it:**
- Tdarr's server node runs one GPU transcode worker on the Arc (`ansible/playbook-media-01.yaml:262`).
- Jellyfin adds one session per viewer being transcoded.

**Per-stream VRAM, measured on NVIDIA** (Jellyfin's stress-test thread, jellyfin-meta discussion #163, Nov 2026):
- **RTX 3080 10 GB,** 4K Dolby Vision → 1080p with tone mapping: "about 690 MB" per stream. Twelve streams filled
  9.8–9.9 GB.
- **The same card, tone mapping off:** 803 MB → 9,863 MB over 12 streams, about 750 MB each [I].
  - On this card tone mapping isn't what takes the memory.
- **RTX 2000 Ada 16 GB:** ran out of memory at stream 23 on an HEVC source and at stream 16 on an AV1 source.
  - That is about 550–690 MiB per HEVC stream and 720–850 MiB per AV1 stream, by the poster's estimate.

**Per-stream VRAM on Intel: nothing measured is published.**
- An Arc A380 (6 GB) ran 20–24 tone-mapped 4K AV1 streams before its owner hit "VRAM limitations" (#163, Nov 2026).
  That is about 250–300 MB each [I].
- U: an older Jellyfin forum answer put the A380 at 5–6 tone-mapped streams, and said VRAM matters only for tone
  mapping.

**So [I]:** one Tdarr encode plus two or three 4K streams comes to roughly 1–3 GB, or a bit over 3 GB at the NVIDIA
figures. That leaves about 9 GB of the 12.

**What fits beside it [I]:**
- Qwen3.5-9B Q4_K_M fits with room: about 5.5 GB, plus its KV cache and runtime.
- The 27B IQ3_XXS a B580 owner ran fills the card alone, so it doesn't fit beside transcoding.

**What sharing means [I]:**
- Nothing reserves VRAM between the two. Whichever allocates first keeps it, and a transcode that can't allocate
  fails.
- The video engines are separate from the compute units an LLM uses. But tone mapping runs on the compute units, and
  everything shares memory bandwidth, so an LLM burst can slow a tone-mapped stream.
- Whether Resizable BAR reaches media-01 through the passthrough isn't recorded.

**This house's real number:** the xe driver reports VRAM per process in `/proc/<pid>/fdinfo` as `drm-total-vram0` and
`drm-resident-vram0` (kernel docs). Reading them during the busiest transcode load would give the figure.

## A MoE model instead of the 9B

**On Qwen's own scale the gain is small.**

| Benchmark | Qwen3.5-35B-A3B | Qwen3.5-9B | Qwen3.5-4B |
|---|---|---|---|
| BFCL v4 | 67.3 | 66.1 | 50.3 |
| τ² | 81.2 | 79.1 | 79.9 |
| MMLU-Pro | 85.3 | 82.5 | 79.1 |

- **Sources:**
  - The 35B-A3B column is from its card, via
    [../turing-pi-cluster/rk1-larger-llms.md](../turing-pi-cluster/rk1-larger-llms.md#quality).
  - The 9B and 4B columns are from the Qwen3.5-9B card, read 2026-11-24.
- **Older MoEs lose to the dense 9B at tool calling,** on that same card:

  | Model | BFCL v4 | τ² |
  |---|---|---|
  | Qwen3-30B-A3B-Thinking-2507 | 42.4 | 41.9 |
  | Qwen3-Next-80B-A3B-Thinking | 49.7 | 57.4 |

- **gpt-oss-20b** scores 74.8 on MMLU-Pro there, below the 4B, and has no BFCL or τ² score.

**On the B580 it doesn't fit beside transcoding.**
- Qwen3.5-35B-A3B is about 20 GB at Q4, and the B580 has about 9 GB to spare [I].
- The experts would have to live in media-01's RAM and run on its CPU (llama.cpp `--n-cpu-moe`).
- **That is the resource Strata is already short of** ([../strata-host/README.md](../strata-host/README.md)):
  - Its CPU expert pool is limited by cores, not bandwidth. With 12 workers, the GPU waits on it for about 17% of each
    decode window.
  - media-01 reads 43–46 GB/s from DRAM, and Strata's pool uses 16.7 GB/s of it.
  - Strata takes about 59 GiB of the VM's 102 GiB of RAM.
- A second MoE pool there would take cores from Strata's and slow its decode [I].

**Where a MoE does fit: the 1080 Ti box, which nothing else uses.**
- **kindi:** its pitch is running a MoE on a small card with the experts in host RAM [C]. It lists no Intel GPUs, so it
  isn't an option on the B580.
- **llama.cpp:** `--n-cpu-moe` works there too. Generation is then bound by the Z170's dual-channel DDR4 [I]. The box's
  RAM size isn't known.

**[I] Rule of thumb:**
- A MoE pays where memory is large and bandwidth is low: the RK1, Strix Halo, a Mac.
- A 12 GB GPU is the opposite, fast and small, which suits a dense model that fits whole.

## The 1080 Ti box (i7-7700, Z170, GTX 1080 Ti 11 GB)

### llama.cpp

**Measured (llama.cpp CUDA scoreboard, discussion #15013, Llama 2 7B Q4_0):**

| GPU | pp512 (tok/s) | tg128 (tok/s) |
|---|---|---|
| GTX 1080 Ti | 1,084–1,138 | 61.4–62.5 |
| RTX 2000 Ada (70 W), for comparison | 1,956–2,250 | 50.6–50.7 |

**Qwen3.5-9B Q4_K_M [I]:** about 5.5 GB against the test model's 3.8 GB, and 9B parameters against 6.7B.
- That gives about 40 tok/s generation and about 800 tok/s prompt reading.
- It fits in 11 GB with room for context.
- Qwen3.5 also has MTP heads, which the Jetson already uses with `--spec-type draft-mtp`.

**A 35B-A3B model (about 20 GB at Q4) doesn't fit.**
- llama.cpp can keep the experts in system RAM (`--n-cpu-moe`).
- Generation then follows the Z170's dual-channel DDR4.
- The box's RAM size wasn't given, and nothing here measures that setup.

**Pascal's software support:**
- **Driver:** NVIDIA on branch 580: "This will be the final branch that supports GPUs before CC 7.5", which includes
  Pascal. It is an LTS branch "supported until mid-year 2028".
- **Toolkit:** CUDA 13 can't target Pascal. NVIDIA's advice: "continue using the NVIDIA driver branch 580 and CUDA
  Toolkit 12.9".
- **Builds:** a llama.cpp build for the 1080 Ti has to come from CUDA 12.x, with compute capability 6.1 compiled in
  [I].

### A 12 GB card instead: RTX 3060 or Arc B580

All rows are Llama 2 7B Q4_0 in llama.cpp:

| Card | Price now | pp512 (tok/s) | tg128 (tok/s) | Board power |
|---|---|---|---|---|
| GTX 1080 Ti, owned | $0 | 1,084–1,138 | 61.4–62.5 | 250 W |
| RTX 3060 12 GB, used | $300–350 on eBay; $210–250 U for cards pulled from prebuilt PCs | 2,138–2,408 | 75.6–76.9 | 170 W |
| Arc B580, new | about $350 (Oct 2026; MSRP $249) | 1,806–2,464 | 73.0–88.1 | 190 W |

- **Sources:**
  - The RTX 3060 row is from the CUDA scoreboard.
  - The B580 row is from llama.cpp discussion #23313: non-overclocked runs from three owners, May–Nov 2026, SYCL and
    Vulkan. One flash-attention run read only 893.
- **Qwen3.5-9B on either card [I]:** about 50–60 tok/s generation and 1,400–1,800 tok/s prompt reading.
- **What the extra gigabyte holds:** on 2026-11-10 a B580 owner ran `Swift-1.5-Qwen3.8-27B-GSQ-RCO-IQ3_XXS-mtp`, a
  Qwen3.8-27B-based file at IQ3_XXS with MTP heads:
  - 18.2 tok/s generation;
  - 415–479 tok/s prompt reading.

  A 27B is a step past the 9B, though its quality at IQ3_XXS isn't measured. Whether it fits in the 1080 Ti's 11 GB
  is untested.

**The B580 in the Z170 box:**
- **Not on Intel's list.** Intel's B-Series requirements are a "Full-size PCI Express 3.0 (or newer) x16 slot" with
  "Resizable (Re-Size) BAR enabled".
  - Its supported platforms start at 10th-gen Core on 400-series boards. The i7-7700 is 7th gen on a 100-series
    board.
  - Intel adds that unlisted platforms "with Resizable BAR / Smart Access Memory enabled may also support" the cards.
- **Without Resizable BAR:** Intel's A-Series article says Arc "can still work on a system without Resizable BAR
  enabled", but needs it "for optimal performance". Nobody has measured what that costs in LLM inference.
- **Link speed:** the card is PCIe 4.0 x8, so a Z170 slot runs it at PCIe 3.0 x8.
- **Idle power U:** TechPowerUp reports 34 W without ASPM and 7 W with it, on one monitor.
- **The RTX 3060 has none of these problems.** It needs no Resizable BAR, and its CUDA 13 support also ends the
  Pascal driver question.

So in this box the 3060 is the 12 GB card to buy, and the B580 suits a newer host.

### kindi ([ahtx/kindi](https://github.com/ahtx/kindi))

**What it is:** "a custom inference engine for language models on low-cost GPUs".
- An OpenAI-compatible server on port 8093.
- Supports `tools`, `tool_choice`, streaming, thinking mode, a prompt cache and speculative decoding.
- v0.7.1, 22 commits, one author (Amir Husain), AGPL-3.0.

**Hardware:** it lists Kepler through RTX 50, the Radeon 780M/840M/8060S, and AVX2 CPUs.
- Pascal entries: GTX 1080 and Tesla P100.
- The GTX 1080 Ti isn't named. It has the GTX 1080's compute capability (6.1), and kindi asks for 3.0 or later.
- The stack is CUDA 10.2 with CuPy 9.6, or the provided Docker image.

**Models:**
- Ternary Bonsai 2B to 27B (PrismML);
- Nemotron 3.5 Lightning 30B-A3B;
- AH-Nanbeige4.3-33B IQ3_XXS;
- Qwen3.8-Flash-Next 125B, the model Strata serves on media-01;
- DeepSeek-V4.1-Flash 552B;
- Inkling 2 Mini, experimental.

**Its benchmark rows [C],** "Tokens per second, one stream, greedy":

| Card | Model | Kindi (read / write) | llama.cpp (read / write) |
|---|---|---|---|
| GTX 1080 8 GB | Nemotron 3.5 Lightning, 8K context | 687 / 89.5 | 615 / 4.7 |
| Tesla P100 16 GB | Nemotron 3.5 Lightning, 8K context | 702 / 144.8 | 506 / 118.4 |
| Radeon 8060S | Bonsai 27B, 8K context | 333 / 28.42 | 292 / 24.34 |

- On the GTX 1080 both engines keep some experts in host RAM; llama.cpp ran with `-ncmoe 9`. Nothing explains
  llama.cpp's 4.7 there, against its 118.4 on the P100.
- Other claims [C]:
  - Qwen3.8-Flash-Next at 13.1 tok/s on an 8 GB Quadro M4000;
  - Bonsai 27B at 115.5 tok/s on an RTX 3080 with its DSpine drafter.

**Fits in 11 GB [I]:** PrismML's ternary Bonsai 9B (2.00 GB) and 27B (5.95 GB) fit entirely.
- Upstream llama.cpp can't run those ternary packs; kindi can.
- Vendor scores, from the RK1 doc: Bonsai 9B τ² 85.7; Bonsai 27B 77.57 on τ²-bench and BFCLv3 combined, against
  its base model's 79.74.

**Nemotron 3.5 Lightning 30B-A3B** (NVIDIA; 30B total, 3B active):
- NVIDIA's recipe page gives τ² Telecom 59.65 (BF16) and 60.96 (NVFP4), and no BFCL score.
- That isn't on Qwen's scale, so it doesn't rank against Qwen3.5-4B [I].

**Limits it states:**
- one request at a time;
- at most two GPUs per model;
- the README's Limits section lists a shorter model set than the rest of the page.

**Power:** the owner calls this box "not power efficient". The GTX 1080 Ti is a 250 W card. Its idle draw wasn't
measured here.

## Used Orin NX 16GB (the low-power pick)

- **Price:** NVIDIA's list price is $999 (1KU+), up from the $599 it launched at.
  - A used-market guide (QSCompute, 2026-08-28) observed $280–380 used, "from eBay sold listings, AliExpress and
    Chinese marketplaces".
  - That guide's "new" column ($499) predates the increase.
- **Measured** (llama.cpp discussion #5059, 2025-02-16, MAXN_SUPER, power read by jtop):
  - Llama 2 7B Q4_0: pp512 512.69, tg128 18.41, at about 26 W.
- **Qwen3.5-9B Q4_K_M [I]:** scaled the same way as the 1080 Ti, about 12 tok/s generation and 380 tok/s prompt
  reading.
- **Fit:**
  - Turing Pi's flashing guide covers both the Orin NX and the Orin Nano.
  - The repo records that an Orin module in a Turing Pi 2 slot needs a QSPI reflash
    ([../turing-pi-cluster/hardware-support.md](../turing-pi-cluster/hardware-support.md), lines 97 and 233).
  - Nobody has run an Orin NX on this board.
  - It's sm_87 like the Orin Nano, so the current `llama-cpp-jetson` image and the `docker_compose_llama_server`
    role carry over [I].

## Radeon 780M mini PC

- **Measured** (llama.cpp discussion #27519, 2026-08-30, Minisforum UM790 Pro, build 10687, `-fa 1`):

  | Model | Backend | pp512 (tok/s) | tg128 (tok/s) | At 32K depth (pp / tg) |
  |---|---|---|---|---|
  | Qwen3.6-35B-A3B Q8_0 (34.36 GiB) | ROCm | 338.44 | 15.81 | 176 / 13.2 |
  | Qwen3.6-35B-A3B Q8_0 | Vulkan | 325.12 | 20.48 | 132 / 16.7 |
  | gpt-oss-20b MXFP4 | ROCm | 532.73 | 26.03 | — |
  | gpt-oss-20b MXFP4 | Vulkan | 403.22 | 29.39 | — |

  - A Q4 file (about 20 GB) fits in 32 GB and reads half the bytes per token, so it would generate faster [I].
- **Power** (Notebookcheck, UM790 Pro):
  - idle 6.05 W average;
  - Witcher 3: 73.9 W;
  - Prime95: 89 W.

  LLM load wasn't measured.
- **Price:**
  - UM790 Pro barebone $367; 32 GB/512 GB $815; 32 GB/1 TB $879 (Minisforum store).
  - A tracker shows it rising from $519 to $879 since 2026-06-27.
  - GMKtec K8 Plus with 32 GB: $870–950 on eBay.
  - Under $500 means used, or a barebone filled with DDR5 SO-DIMMs you already own.

## Ruled out, or over budget

- **Hailo-10H** (Raspberry Pi AI HAT+ 2):
  - 2048-token context;
  - its most capable tool model is Qwen3-4B, at 2.07 tok/s ([../hailo-llm/](../hailo-llm/)).
- **Arc Pro B50:** $639 in stock, 83% above its $349 MSRP (GPUPrix, early November). Retail is $649–770.
- **Mac mini:** already known to the owner, and over budget.
- **Above $500, for reference:**
  - **Strix Halo (Ryzen AI Max+ 395, 128 GB):** Qwen3.5-35B-A3B Q4_K_M reads 667–691 tok/s and generates 39–49 on a
    7,624-token prompt (fromthematrix, llama.cpp b8123, Vulkan).
  - **NVIDIA list prices:** AGX Orin dev kit $3,499; Thor dev kit $5,499.

## Not covered

- The 1080 Ti box's RAM size and idle power.
- Any measurement on a 1080 Ti of Qwen3.5-9B, kindi, or expert offload.
- Whether kindi's speedups reproduce. Its GTX 1080 comparison against llama.cpp is unexplained.
- Nemotron 3.5 Lightning's tool calling on a scale shared with Qwen3.5-4B.
- LLM inference on an Arc card without Resizable BAR.
- Whether a 27B at IQ3_XXS fits in the 1080 Ti's 11 GB.
- Measured VRAM per transcode on an Intel Arc, and this house's peak transcode load.
- Whether Resizable BAR reaches media-01 through the passthrough.

## Sources

Hardware and prices:
- [NVIDIA Jetson FAQ](https://developer.nvidia.com/embedded/faq) (price list)
- [QSCompute used Jetson guide](https://qscompute.com/blog/used-refurbished-jetson-orin-market-guide-2026)
- [Minisforum UM790 Pro](https://store.minisforum.com/products/minisforum-um790-pro-mini-pc)
- [Front Desk Review price tracker](https://frontdeskreview.com/product/mini-pcs/minisforum-um790-pro/)
- [GPUPrix Arc Pro B50](https://gpuprix.com/us/gpus/arc-pro-b50)
- [gpusold.com](https://gpusold.com/)
- [gpudojo RTX 3060 12GB](https://gpudojo.com/rtx-3060-12gb)
- [Notebookcheck UM790 Pro review](https://www.notebookcheck.net/Minisforum-Venus-Series-UM790-Pro-review-Better-than-its-competitors-thanks-to-an-AMD-Ryzen-9-7940HS-and-a-Radeon-780M.735424.0.html)
- [Aliteq, Nov 2026](https://aliteq.com/rtx-5050-vs-rtx-3060) (B580 and RTX 3060 prices)
- [Intel Arc desktop quick start guide](https://www.intel.com/content/www/us/en/support/articles/000091128/graphics/intel-arc-dedicated-graphics-family.html)
  (requirements)
- [Intel: Resizable BAR and Arc](https://www.intel.com/content/www/us/en/support/articles/000092416/graphics.html)
- [TechPowerUp Arc B580 review](https://www.techpowerup.com/review/intel-arc-b580/41.html) (U: the page refused the
  fetch)

llama.cpp measurements:
- [CUDA scoreboard #15013](https://github.com/ggml-org/llama.cpp/discussions/15013)
- [SYCL thread #23313](https://github.com/ggml-org/llama.cpp/discussions/23313) (Arc B580)
- [Orin NX #5059](https://github.com/ggml-org/llama.cpp/discussions/5059)
- [780M MoE prefill #27519](https://github.com/ggml-org/llama.cpp/discussions/27519)
- [fromthematrix, Strix Halo](https://fromthematrix.dev/posts/local-llm-speed-benchmark-strix-halo/)

Transcoding VRAM:
- [jellyfin-meta discussion #163](https://github.com/jellyfin/jellyfin-meta/discussions/163) (stress tests)
- [Jellyfin forum: Intel A380 HWA](https://forum.jellyfin.org/t-intel-a380-hwa-other-general-questions-regaridng-jellyfin) (U)
- [Kernel docs: xe DRM client usage stats](https://dri.freedesktop.org/docs/drm/gpu/xe/xe-drm-usage-stats.html)

Model cards:
- [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) (BFCL v4, τ² and MMLU-Pro for the 9B, the 4B and the older MoEs)

Pascal:
- [NVIDIA: GPU architecture support](https://developer.nvidia.com/blog/navigating-gpu-architecture-support-a-guide-for-nvidia-cuda-developers/)

kindi and Nemotron:
- [ahtx/kindi](https://github.com/ahtx/kindi) README
- [Nemotron 3.5 Lightning recipe](https://docs.nvidia.com/nemotron/latest/nemotron/lightning35/README.html)
