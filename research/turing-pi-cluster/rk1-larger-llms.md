# LLMs larger than 4B on a 16 GB RK1

Researched 2026-11-23 and 2026-11-24, for a general-purpose LLM that makes tool calls through an OpenAI-compatible API.

**Labels:** **[I]** marks inference, **[C]** a vendor or project claim, and **U** something unverified. Every other number is a measurement, with who made it.

- **Method:**
  - Two web-research passes:
    - one on happyme531/open_rknpu2_lm_infer, whose source was read at tag `v0.13.0-rc.1` (commit `ebdc096`) and diffed against `v0.12.0`;
    - one on every other backend.
  - Nothing ran on the nodes.
  - The figures the answer rests on were checked against their sources:
    - gpt-oss-20b in gregordinary's `perf/benchmarks.md`;
    - Qwen3-30B-A3B in Mojo24x7/rk-llama.cpp's README;
    - Gemma-4-26B-A4B in the Radxa forum thread;
    - the engine's registry and its MiniCPM-V 4.7 table, in its source.
- **Versions:**
  - **These nodes:** rknpu 0.9.8 and librknnrt 2.5.0 on vendor kernel 6.1.172, the stack the RK1s run ([../../turingpi/nodes.md](../../turingpi/nodes.md)).
  - **RKLLM:** release-v1.3.1, still the latest.
  - **llama.cpp:** b11539 for the RK1 CPU measurements; b12669 is current.
  - **open_rknpu2_lm_infer:** v0.12.0 stable, v0.13.0-rc.1 prerelease.
- **Not covered:**
  - whether an LLM engine and Immich's RKNN can use the NPU at the same moment;
  - quality after quantization, beyond perplexity.

## Answer

**A larger model fits and runs, but only a mixture-of-experts (MoE) model stays above about 5 tokens/s.**
- **Why:** generation on the RK3588 is bound by memory bandwidth.
  - STREAM measures about 21.5 GB/s on the RK1, the same on 8, 16 and 32 GB modules (Turing Pi).
  - So speed follows the bytes of weights read per token, and an MoE reads only its active experts [I].
- **Dense models of 7B to 27B** generate at 1.3 to 5.4 tok/s on every backend (section [Too slow](#too-slow)).

**Four models reach usable speed:**

| Model (total / active parameters) | Route | Size | Generation (tok/s) | Prompt reading (tok/s) | Measured on |
|---|---|---|---|---|---|
| gpt-oss-20b (20.9B / 3.6B) | llama.cpp, CPU | MXFP4, 11.3 GiB | 9.11 | 11.8–12.2; about 16 with repacked weights [I] | Turing RK1 (32 GB), llama.cpp b11539, 4 threads on the A76 cores (gregordinary) |
| Qwen3-30B-A3B-Instruct-2507 (30.5B / 3.3B) | llama.cpp, CPU | Q3_K_M 14.7 GB; UD-IQ3_XXS 12.9 GB | about 7.6 | about 9–15 [I] | ROCK 5B+ 16 GB (Mojo24x7)* |
| Gemma-4-26B-A4B (25.2B / 3.8B) | rk-llama.cpp, experts on the CPU (`--cpu-moe -t 4`) | QAT UD-Q4_K_XL 14.2 GB; UD-Q3_K_XL 12.9 GB fits better | 7.00 | 15.94 | ROCK 5C 32 GB (Radxa forum, 2026-07-25) |
| MiniCPM-V-4.7-35B-A3B, text only (35.2B / about 3B) | open_rknpu2_lm_infer, NPU, experts streamed from the NVMe | 18.3 GiB checkpoint; 5.5–5.9 GiB resident | 4.92–5.74 with its DSpark-3 draft; 7.89–8.02 with lossy expert skipping (+5.65% perplexity) | 34.0–44.4 | the engine's author, on an 8 GB board with PCIe 3.0 ×4 NVMe |

\* Mojo treats any figure whose test harness can't show distinct prompts as an upper bound.

**Prompt reading is where the routes differ.**
- **The CPU reads 10–16 tok/s,** so a cold 4,000-token prompt takes 4–8 minutes [I].
- **The NPU engine reads 34–63 tok/s on the 35B-A3B,** so the same prompt takes 1–2 minutes [I].
- **Both cache the prompt's prefix,** so later turns of a conversation or a tool loop read only what is new.

**MiniCPM-V-4.7 can't be fully resident in 16 GB.**
- Fully resident, it peaks at 19.7–20.1 GiB and generates 8.4–9.3 tok/s.
- A 16 GB board holds a larger expert cache than the 8 GB board measured, so it should land between the streaming and resident figures [I]. Nobody has measured it.

## Against what this homelab already runs

- **Strata on media-01** runs Qwen3.8-Flash-Next IQ3_S on an RTX A4000 16 GB, with a 262,144-token context ([../strata-host/README.md](../strata-host/README.md)).
  - It generates 41–50 tok/s: about 5× the best RK1 figure.
  - It reads prompts at 343–833 tok/s: 20–80× the RK1 CPU's rate.
- **The Hermes agent** uses Strata as its only model and refuses a local context window under 64,000 tokens ([../hermes-agent/README.md](../hermes-agent/README.md)). Reading 64,000 tokens at the RK1 CPU's 10–16 tok/s takes 1–2 hours [I]. None of the RK1 options can serve it.
- **The Jetson** already serves Qwen3.5-4B through llama.cpp, at about twice the RK1's speed for a 4B model.
- **So an RK1 LLM doesn't replace either.** Its use is as a second host: [For a second host](#for-a-second-host-subagents-and-small-tasks).

## For a second host: subagents and small tasks

The goal (the owner, 2026-11-24): "a decently capable other host that could be a subagent or be used for other small tasks". It isn't meant to replace Strata.

**Pick: open_rknpu2_lm_infer with Qwen3.5-4B on `turingpi-rk1-02`.**
- **Speed** (the author's measurements, section [Answer](#answer)): it reads prompts at 153–171 tok/s and generates 10.7–11.5 tok/s with MTP, in about 3.7–3.9 GiB.
  - A cold 5,000-token subagent prompt takes about 30 s to read [I].
  - The prefix cache then reads only new tokens.
- **Capability:** it is the current-generation 4B. Qwen's card gives BFCL v4 50.3, τ² 79.9 and MMLU-Pro 79.1. It scored 81.1 on Home Assistant's assist benchmark (`plans/2026-11-22-ha-voice-llm-jetson.md:402`, local notes). That is enough for titles, summaries, classification and short tool loops, and weak on knowledge [I].
- **What it changes:** delegated subagents and side tasks no longer queue on Strata's parallel slots, an open question in [../hermes-agent/README.md](../hermes-agent/README.md). It doesn't touch the Jetson, whose Qwen3.5-4B serves Home Assistant's voice.
- **The bigger MoE models lose for this role.** They read prompts at 10–16 tok/s, so the same 5,000-token prompt takes 5–8 minutes [I], and they generate no faster (7–9 tok/s).
  - MiniCPM-V-4.7-35B-A3B on the NPU (34–44 tok/s prompt reading, about 5–6 tok/s generation, unmeasured on 16 GB) is the step up for occasional harder tasks.
- **Qwen3.5-9B would be the better fit,** at BFCL v4 66.1, estimated at 5–6 tok/s generation and 80–90 prompt reading [I]. But no checkpoint or Qwen3.5 converter is published. What converting it takes is in [rk1-qwen3.5-9b-conversion.md](rk1-qwen3.5-9b-conversion.md).

**Caveats:**
- **The engine:** 5 weeks old, single-author, "Proudly Vibe Coded", releasing every few days. Pin v0.12.0, the stable release.
- **API gaps that matter for small tasks:** it rejects `response_format` (no JSON mode or structured outputs), `tool_choice: required`, strict schemas and `parallel_tool_calls: false` with HTTP 400.
- **Thinking:** on by default. Quick tasks need `enable_thinking: false` on every request.
- **Concurrency:** one request at a time keeps the prefix cache, with a queue of 4 before it returns 503. `--parallel` (v0.13.0-rc.1) gives up prefix reuse.
- **Host setup:** the README wants the `performance` CPU governor on the big cores and a one-time `tune` run per model.
- **U: sharing the NPU** with Immich's machine learning on the same board. Immich uses it a few minutes a day and unloads after 300 s idle.
- **Hermes:**
  - Its egress proxy allows only Strata and SearXNG, so `turingpi-rk1-02` would need adding.
  - Whether Hermes can send delegated subagents, not only side tasks, to a second model wasn't researched.
  - Compaction should stay on Strata: Hermes warns that a summary model with a smaller window drops turns.

## Quality

These are the vendors' own scores for the BF16 models.

| Model | BFCL | τ² | MMLU-Pro | Source |
|---|---|---|---|---|
| Qwen3.5-4B, the current 4B | v4: 50.3 | 79.9 | 79.1 | Qwen's Qwen3.5-9B card; mode not stated |
| Qwen3.5-35B-A3B | v4: 67.3 | 81.2 | 85.3 | Qwen's card |
| MiniCPM-V-4.7-35B-A3B | v4: 60.06 | 84.65 | 83.45 | OpenBMB, instruct mode |
| Qwen3-4B-Instruct-2507 | v3: 61.9 | Retail: 40.4 | 69.6 | Qwen's card |
| Qwen3-30B-A3B-Instruct-2507 | v3: 65.1 | Retail: 57.0 | 78.4 | Qwen's card |
| gpt-oss-20b | not found | τ-Bench Retail: 47.3 (medium effort) | 74.8 | OpenAI's card (arXiv 2508.10925); MMLU-Pro from Qwen's Qwen3.5-9B card |
| Gemma-4-26B-A4B | not found | 68.2 (mean of three domains) | 82.6 | Google, as cited from the gemma-4-12B card; U |

**Only the Qwen3.5-generation rows share a scale.**
- Qwen3.5-35B-A3B against Qwen3.5-4B, from the same vendor: BFCL v4 67.3 against 50.3, τ² 81.2 against 79.9, and MMLU-Pro 85.3 against 79.1.
- The older candidates were scored on BFCL v3 and τ² Retail. Different evaluators and modes don't compare [I].

**No measurement of tool calling after quantization.**
- None of the published checkpoints measures it.
- ByteShape's aggregate score for Qwen3-30B-A3B-2507 at Q3_K_M is 0.976 of BF16.

## Too slow

Generation under about 5 tok/s, a threshold assumed for interactive chat:

| Option | Generation (tok/s) | Measured on |
|---|---|---|
| Ministral-3-8B Q4_K_M; Qwen3.5-9B Q4_K_M | 4.72; 4.00 | Turing RK1, b11539, 4 threads (gregordinary) |
| Gemma-4-12B Q4_K_M; Phi-4 14B Q4_K_M | 3.05; 2.74 | the same |
| Qwen3.6-27B Q4_K_M | 1.30 | the same |
| RKLLM on the NPU, 6B to 9B | 1.5–5.0. RKLLM supports no MoE | Rockchip's benchmark; rkllm-go on a NanoPi M6 |
| MLC-LLM on the Mali GPU, 7B to 8B | 2.3–2.7 | MLC on an Orange Pi 5 (2024); a Turing RK1 (2024) |
| Two or three boards over 2.5 GbE | 0.5–2.5. Qwen3-30B-A3B drops from 9.6 to 2.5 across three boards, though its prompt reading rises from 21.1 to 26.6 | Mojo, ROCK 5B+ 16 GB |

- **At the threshold:** Qwen2.5-7B Q4_K_M, 5.44 tok/s on an RK1 (Turing Pi).
- **Dense 8B to 9B on open_rknpu2_lm_infer** (Qwen3-8B, Qwen3.5-9B): about 5–6 tok/s [I]. No checkpoint is published for either.

## Ternary models: PrismML's Bonsai 2

Read 2026-11-24 from PrismML's announcements and Hugging Face cards, and from ThakiCloud's independent check.

**The family:** weights in {−1, 0, +1}, about 1.7 bits per weight.
- 2B, 4B and 9B, based on the hybrid Qwen3.5 models.
- 27B, based on Qwen3.8 27B.

**Packs and runtimes:**

| Model | PTQ1_0 (ternary) | PQ2_0 (2-bit slots) | Q2_0 (2-bit) |
|---|---|---|---|
| 9B | 2.00 GB | 2.42 GB | 2.56 GB |
| 27B | 5.95 GB | 7.21 GB | 7.63 GB |

- **Upstream llama.cpp** (b11556 and later) runs only Q2_0.
- **PTQ1_0 and PQ2_0 need PrismML's llama.cpp fork,** which ThakiCloud lists as tested on an NVIDIA GPU.
- **The 27B announcement** names only CUDA and MLX, "through custom low-bit kernels".
- **No ARM CPU kernel support or ARM CPU speed is published** for any pack.

**Quality:** all vendor-measured.
- The 27B scores 77.57 on "τ²-bench, BFCLv3" combined, against its base model's 79.74, in thinking mode.
- The small models keep 90.0–95.5% of the base model's agent and tool-use scores.
- On τ²-bench the 9B scores 85.7 and the 4B 75.8.
- Thinking is on by default; send `chat_template_kwargs: {"enable_thinking": false}` to turn it off.

**On the RK1** [I]: unmeasured; these are estimates from the dense Qwen3.5-9B and Qwen3.6-27B rows above.
- **Generation:** with fewer bytes per token, the 9B's Q2_0 pack could reach about 8–9 tok/s if it is as bandwidth-bound as Q4_K_M, which reads about 5.5 GB per token at 4.0 tok/s. The 27B's 6–7.6 GB caps it near 3–4 tok/s.
- **Prompt reading is compute-bound and doesn't shrink with the bits.** Dense Qwen3.5-9B reads 6.2–7.4 tok/s on the RK1 CPU, and the 27B class about 3. That is slower than the MoE options' 10–16 tok/s, because a dense 9B does about three times the work per token of a 3B-active MoE.
- **The NPU route doesn't apply.** open_rknpu2_lm_infer takes only W4/W8 compressed-tensors checkpoints.
- **The 9B is hybrid,** like Qwen3.5, so llama.cpp issue #24055 applies too.

## open_rknpu2_lm_infer at v0.13.0-rc.1

**Architectures** (`src/model/registry.rs`):

| Type | What it covers |
|---|---|
| `qwen3` | dense Qwen3 |
| `llama` | Llama without RoPE scaling, which excludes Llama 3.1 and later |
| `granite` | dense Granite |
| `qwen3_5` | the hybrid Qwen3.5 models; the parser accepts 0.8B to 27B |
| `qwen3_5_moe` | Qwen3.5- and 3.6-35B-A3B and larger; no checkpoint is published |
| `minicpmv4_7` | MiniCPM-V 4.7 35B-A3B, text only |
| `bailing_hybrid` | Ling-3.0-tiny, in an optional build; its checkpoint is unpublished |

There is no Gemma, no Mistral, and no `qwen3_moe`, which is the architecture of Qwen3-30B-A3B.

**Published checkpoints,** all `happyme531/…-RK3588` on Hugging Face (renamed with that suffix after v0.12.0):

| Model | Size |
|---|---|
| Qwen3-4B | 2.84 GiB |
| Qwen3.5-4B | 4.35 GiB, with MTP |
| MiniCPM5-2B | 2.11 GiB |
| Granite-4.2-3B | 2.92 GiB |
| MiniCPM-V-4.7-35B-A3B | 18.31 GiB |

**Quantizing another model yourself:**
- The converter ships inside the Qwen3-4B checkpoint's repo, not the engine's.
- It handles only dense Llama, Granite and Qwen3. There is no Qwen3.5 or MoE path.
- It needs a CUDA GPU that holds the whole model: about 16 GB of VRAM for an 8B in BF16, or about 33 GB with the rotation recipe [I].

**Memory limits:**
- Weights must fit in at most 16 NPU IOMMU domains of 4 GiB each, and the engine budgets 1–2 GiB per domain.
- The author hit an IOVA allocation failure during MoE work while RAM was still free.

**API:**
- **Tool calls:** `<tool_call>` blocks become OpenAI `tool_calls`, parsed from Qwen3 JSON or Qwen3-Coder XML.
- **Thinking:** on by default. Turn it off per request with `enable_thinking: false`, at the top level or in `chat_template_kwargs`.
- **Rejected:** `tool_choice: required`, strict schemas, `parallel_tool_calls: false` and `response_format`.
- **Prefix caching:** on, except with `--parallel`.

**Releases:**
- v0.12.0 is the stable release, from 2026-11-21. v0.13.0-rc.1, from 2026-11-23, adds continuous batching.
- That makes 12 releases since 2026-10-14, all from a single author. The README is badged "Proudly Vibe Coded".

## Other backends

- **llama.cpp on the CPU:** the route for the first three models in the answer. It serves an OpenAI API with tool calls and prompt caching.
- **rk-llama.cpp forks** (invisiofficial, Mojo24x7 and others) add an NPU backend to llama.cpp.
  - The NPU takes only Q4_0, Q8_0, Q6_K and F16 weights, so it mainly speeds up prompt reading.
  - One fork's author found "three separate bugs produced plausible token rates with wrong output".
  - They were tested on kernel 6.1.84 with librknnrt 2.3.x.
- **RKLLM 1.3.1:** no MoE support, and its demo server returns raw `<tool_call>` text.
  - rkllm-go wraps it and returns OpenAI `tool_calls`.
  - RKLLama runs GGUF on the NPU experimentally, through rk-llama.cpp.
- **ggml-rocket:** needs the mainline `rocket` NPU driver, so it can't run on the vendor kernel.
- **LiteRT-LM:** ships Gemma 4 up to 26B-A4B as `.litertlm` and serves an OpenAI API.
  - Its GPU path needs the mainline panthor driver.
  - RK3588 numbers exist only for the E2B and E4B models.
- **No RK3588 numbers found:** ik_llama.cpp, T-MAC, bitnet.cpp, MNN, distributed-llama, and upstream llama.cpp RPC.

## Running a model on the CPU here

- **Threads:** run 4, pinned to the A76 cores (`taskset -c 4-7`). Eight threads lose 1.3–4.2× in generation (gregordinary).
- **Governors:** set the CPU, DDR and NPU governors to `performance`, which gave +32% (Mojo).
- **Prompt cache:** llama.cpp's defaults to 8 GiB of RAM (`--cache-ram 8192`); cap it on 16 GB [I].
- **KV cache:** don't quantize it to 4-bit. llama.cpp's function-calling doc says `-ctk q4_0` "can substantially degrade" tool calling.
- **Hybrid models:** Qwen3.5 and Qwen3.6 are exposed to open llama.cpp issue #24055, in which prefix checkpoints are invalidated and the whole prompt is read again. At CPU speeds that costs minutes per turn [I].
- **Tool-call parsing:** problems are reported for gpt-oss (#27720: about 4% of multi-turn tool turns fail to parse at temperature 1.0) and for Gemma 4 (#21375, #21384, #22371, #21680).
- **On these nodes:**
  - `turingpi-rk1-02` is the free board: it runs only Immich's machine learning.
  - `turingpi-rk1-01` already pins Parakeet speech-to-text to its A76 cores (`ansible/playbook-turingpi-rk1.yaml`, `cpuset` `4-7`).
  - The RK1s' ZFS ARC has no cap, so a 13–15 GB model read from the NVMe pool competes with it for RAM [I]. `zfs_arc_max_gb` in host_vars sets a cap.

## Open

- **No RK3588 measurement** of Qwen3.5- or 3.6-35B-A3B, or Gemma-4-26B-A4B, at quants of 13 GB or less.
- **MiniCPM-V-4.7 on a 16 GB board:** unmeasured.
- **rk-llama.cpp on kernel 6.1.172 with librknnrt 2.5.0:** untested.

## Sources

- **open_rknpu2_lm_infer:** [happyme531/open_rknpu2_lm_infer](https://github.com/happyme531/open_rknpu2_lm_infer) at `v0.13.0-rc.1`: README (the Qwen3-4B and MiniCPM-V 4.7 tables), `src/model/registry.rs`, and `llm_generated_docs/` (MODELS.md, API.md, the MINICPMV47 benchmarks).
- **RK1 CPU baselines and gpt-oss-20b:** [gregordinary/rockchip-npu-notes `perf/benchmarks.md`](https://github.com/gregordinary/rockchip-npu-notes/blob/main/perf/benchmarks.md).
- **Qwen3-30B-A3B and the multi-board runs:** [Mojo24x7/rk-llama.cpp](https://github.com/Mojo24x7/rk-llama.cpp): README, BENCHMARKS.md, MULTI-BOARD.md.
- **Gemma-4-26B-A4B:** [Radxa forum: Gemma-4-26B-A4B MoE on the ROCK 5C](https://forum.radxa.com/t/gemma-4-26b-a4b-moe-on-radxa-rock-5c/31145).
- **Turing Pi's RK1 measurements:** [RK1 benchmarks](https://turingpi.com/rk1-benchmarks/) (STREAM), and [LLM inference on the RK3588](https://turingpi.com/llm-inference-benchmarks-rk3588-gguf-quantization/).
- **RKLLM:** [airockchip/rknn-llm](https://github.com/airockchip/rknn-llm) release-v1.3.1 and `benchmark.md`; [hanmonic/rkllm-go](https://github.com/hanmonic/rkllm-go) `docs/benchmarks-2026-10-10.md`.
- **llama.cpp:** [#24055](https://github.com/ggml-org/llama.cpp/issues/24055), [#27720](https://github.com/ggml-org/llama.cpp/issues/27720), [#21680](https://github.com/ggml-org/llama.cpp/issues/21680), and [`docs/function-calling.md`](https://github.com/ggml-org/llama.cpp/blob/master/docs/function-calling.md).
- **Model cards:** [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B), [Qwen3.5-35B-A3B](https://huggingface.co/Qwen/Qwen3.5-35B-A3B), [Qwen3-30B-A3B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507), [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507), [gpt-oss](https://arxiv.org/pdf/2508.10925), and the [OpenBMB](https://huggingface.co/openbmb) MiniCPM-V-4.7-35B-A3B card.
