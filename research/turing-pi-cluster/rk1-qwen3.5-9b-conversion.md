# Converting Qwen3.5-9B for open_rknpu2_lm_infer

Researched 2026-11-24. It follows [rk1-larger-llms.md](rk1-larger-llms.md), where Qwen3.5-9B was the better fit for a second host (BFCL v4 66.1, against the 4B's 50.3) but had no checkpoint for the engine.

**Labels:** **[V]** verified in source, **[C]** claimed in docs, cards or release notes, **[I]** inferred.

- **Method:** one research pass, with no weights downloaded and nothing run. It read:
  - the engine at `v0.13.0-rc.1` (`ebdc096`); the files that define the checkpoint format are unchanged from `v0.12.0`;
  - the published converter at commit `fb37e39b` of `happyme531/Qwen3-4B-W4A8-Mixed-QQQ-Rot-RK3588` (`quantization/`);
  - the small files of `happyme531/Qwen3.5-4B-W4A8-Mixed-QQQ-Rot-RK3588` at `1c568f0`;
  - `Qwen/Qwen3.5-9B`'s config at `c202236`;
  - llmcompressor 0.9.0–0.15.0 and compressed-tensors 0.13.0 and 0.20.1.
- **Re-checked against those sources** for this doc:
  - the engine's MTP-adapter, vision and `transform_config` checks;
  - the 9B's config;
  - llmcompressor's transformers pins;
  - the GPTQ hook the converter patches.

## Answer

- **The engine needs no change for text** [I].
  - The `qwen3_5` loader takes the 9B's config.
  - Its NPU Gated-DeltaNet prefill covers the 9B's geometry, 16/32/128/128 with conv 4 [V].
- **Two engine limits hit the 9B** [V]:
  - **No images.** The 9B's vision heads are 72 wide (1152 / 16), and the vision loader requires a multiple of 32 (`src/model/qwen35/vision/load.rs`). Text is unaffected.
  - **No MTP for a rotated checkpoint.** The MTP coordinate adapter accepts only width 2560, the 4B's hidden size (`src/model/qwen35/mtp/adapter.rs`); the 9B's is 4096.
    - An unrotated 9B runs MTP without an adapter.
    - A rotated one needs an engine patch, or runs without MTP.
- **The published converter can't be used as it is** [V]:
  - It pins transformers 4.57.3 and llmcompressor 0.9.0, which caps transformers at 4.57.3. Qwen3.5 needs transformers 5. llmcompressor 0.12.0 is the first release that allows it (≥5.9), and 0.15.0 pins 5.15–5.21.
  - Its QQQ step patches GPTQ's `_maybe_onload_hessian`, which 0.15.0 no longer has.
  - Its rotation handles only `llama`, `granite` and `qwen3`, and assumes plain RMSNorm. Qwen3.5's norms are applied as (1+w).
- **No 9B checkpoint in this format was found,** and no open request for one.
  - The engine's Hugging Face tag lists only the author's five checkpoints.
  - The author's Qwen3.5 tooling is private: `scripts/qwen35/c7_reference.py` imports from a separate `--quant-project`.
  - A user built their own Qwen3.5-4B (issue #11) but published no code.
- **Expected on `turingpi-rk1-02`** [I]:

| Metric | Expected | Derived from |
|---|---|---|
| Checkpoint size | about 8 GB | the 9B's parameter counts, at the 4B's precisions |
| Peak RAM at 4K context | 6.3–7 GiB | the 4B's 3.69 GiB |
| Generation | about 5.0 tok/s; 5.8–6.2 with MTP | the 4B's bytes read per token |
| Prompt reading | 80–90 tok/s | the 4B's 159 tok/s, scaled by the 9B's work per token |

## What the checkpoint must look like

All from `src/model/checkpoint.rs` and `src/model/qwen35/` [V].

**The weight format:** compressed-tensors.
- Weights: `pack-quantized` for W4 or W8, or `int-quantized` for W8 only; symmetric and per channel, with FP32 `[n,1]` scales and a zero point of 0.
- Activations: dynamic, per-token INT8.
- `transform_config` and `sparsity_config` empty, and `kv_cache_scheme` null.

**Explicit, non-overlapping quantization groups.**
- Two schemes that match the same module fail to load with "ambiguous quantization scheme".
- llmcompressor's usual layout trips this: a W4 group targeting `Linear` plus a W8 group listing names.
- The published converter rewrites every group as an explicit list of module names.

**Every large decoder Linear quantized.** An unquantized one loads, but runs on the CPU.
- **The 4B's recipe:** `lm_head`, every `in_proj_a`/`in_proj_b`, and three `down_proj` layers in W8; the rest in W4.
- **Left in BF16:** embeddings, norms, `conv1d`, `A_log`, `dt_bias`, the vision tower and MTP.
- **For the 9B:** the converter's README says which layers go to W8 is specific to each model.

**Rotation, if used, is folded into the weights.**
- No online transforms are allowed.
- Folded norms must be stored as 0, because the engine applies (1+w). The Qwen3 converter writes 1.

**MTP is copied unchanged.** Its 15 tensors stay in BF16, and transformers' Qwen3.5 classes don't load them at all.

## The route

1. **Ask upstream:** an engine issue asking for a Qwen3.5-9B checkpoint, or for the Qwen3.5 quantization project to be published.
   - It costs minutes.
   - The author answered issues #11 and #12 within about 16 hours. Issue #10's model request has had no reply in 15 days.
2. **The conversion host:**
   - Linux x86-64 with CUDA, torch 2.10–2.14.1, transformers 5.15–5.21, llmcompressor 0.15.0, compressed-tensors 0.20.1, Python 3.11 or 3.12.
   - The base model `Qwen/Qwen3.5-9B` is 19.3 GB in BF16.
3. **Smoke test with an 8-bit model.**
   - A data-free W8A8 9B, after llmcompressor's `examples/model_free_ptq/qwen3.5_int8.py`: about 11 GB, about 2.8 tok/s [I].
   - On the board it proves loading, `tune`, MTP and tool calls before any 4-bit work.
4. **Calibration data:** 256 complete no-thinking conversations, the 4B's mix of 128 COIG-CQIA, 64 smoltalk and 64 GSM8K. The 4B's exact rows are unpublished.
5. **Port the converter, unrotated first:**
   - load `Qwen3_5ForConditionalGeneration` on the CPU, onloading one `Qwen3_5DecoderLayer` at a time to the GPU;
   - a W8 round-to-nearest group and a W4 GPTQ group (or a port of QQQ);
   - then normalize the export into the format above.
6. **Run it:** about 15–35 minutes on a 24–48 GB card, or 50–70 on an RTX A4000 [I].
7. **Validate on the GPU:**
   - perplexity against BF16 (the 4B landed at +5.34%);
   - the author's CMMLU and GSM8K subsets.
8. **If perplexity is too high:** move more layers to W8 and run again.
9. **Only if the unrotated model is still too inaccurate,** write the rotation for Qwen3.5:
   - a Sylvester Hadamard of size 4096, with (1+w) folding;
   - no value-head rotation, because of the sigmoid output gate;
   - a rotated vision-merger output.
   - Then patch the engine's MTP adapter, or go without MTP.
10. **On `turingpi-rk1-02`:**
    - copy the ~8 GB checkpoint;
    - run `tune --batches 1,2,4,8,128` with a persistent `--tune-cache`;
    - run `ppl` with a new report path, because it returns an existing report instead of recomputing;
    - run `bench`, MTP with `--stats`, and the engine's `scripts/check_api.py` tool-call check;
    - then a BFCL subset.

## Hardware

- **media-01's RTX A4000 16 GB, with 104 GB of RAM: feasible** [I].
  - The model sits in RAM and one decoder layer at a time goes onto the GPU; that is llmcompressor's sequential onloading.
  - About an hour per run.
  - Strata holds the whole A4000 (media-01 in [RackPeek](../../ansible/roles/docker_compose_rackpeek/README.md)), so Strata and Hermes stop for each run.
- **htpc-01's RX 9070 XT 16 GB: skip it.**
  - ROCm's torch passes the converter's CUDA check, but llmcompressor 0.15 needs torch ≤2.14.1. AMD's Radeon support lists torch 2.15.0 [C].
  - 32 GB of RAM can't hold the FP32 model.
  - AMD's known-issues page warns of PyTorch LLM crashes [C].
- **A rented GPU:** 24–48 GB, with at least 64 GB of RAM and 80 GB of disk.
  - About 3–8 GPU-hours including iterations, roughly $3–10, at November 2026 prices [C prices, I hours].

## Effort and risk [I]

- **The unrotated route:** about 12–20 hours of development, plus 3–6 hours on the board.
- **Rotation** adds about 10–16 hours, including the engine patch.
- **Most likely to fail, in order:**
  1. porting the converter's hooks to llmcompressor 0.15;
  2. the 4-bit accuracy of an unrotated 9B;
  3. MTP for a rotated 9B;
  4. anything on ROCm.

## Recommendation [I]

- **Ask the author first.** It costs minutes, and the author has the Qwen3.5 tooling.
- **To have it sooner,** start the unrotated route in parallel:
  - first the 8-bit smoke test;
  - then the 4-bit conversion, on a rented 48 GB GPU, or on the A4000 with Strata stopped.
- **Do the rotation and the engine patch only if perplexity requires them.**
- **A port to Qwen3.5 is what the author asked for in issue #12,** so it could go upstream.

## Sources

- **The engine:** [happyme531/open_rknpu2_lm_infer](https://github.com/happyme531/open_rknpu2_lm_infer) at `v0.13.0-rc.1`:
  - `src/model/checkpoint.rs`;
  - `src/model/qwen35/` (`config.rs`, `weights.rs`, `load.rs`, `mtp/adapter.rs`, `mtp/load.rs`, `vision/load.rs`);
  - `src/npu/gated_delta.rs`, `src/ppl.rs`, `scripts/check_api.py`;
  - `llm_generated_docs/` (`MODELS.md`, `QWEN35_MTP_RUNTIME.md`, `QWEN35_C7_BOARD_VALIDATION.md`);
  - issues #10–#12.
- **The converter:** [happyme531/Qwen3-4B-W4A8-Mixed-QQQ-Rot-RK3588](https://huggingface.co/happyme531/Qwen3-4B-W4A8-Mixed-QQQ-Rot-RK3588) `quantization/`: `quantize.py`, `qqq.py`, `rotation.py`, `packing.py`, `precision.py` and `requirements.txt`.
- **The 4B checkpoint:** [happyme531/Qwen3.5-4B-W4A8-Mixed-QQQ-Rot-RK3588](https://huggingface.co/happyme531/Qwen3.5-4B-W4A8-Mixed-QQQ-Rot-RK3588): its README, `config.json`, `selection_recipe.json` and `calibration.json`.
- **The base model:** [Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B) `config.json`.
- **llmcompressor:** [vllm-project/llm-compressor](https://github.com/vllm-project/llm-compressor):
  - `setup.py` at 0.9.0–0.15.0;
  - `src/llmcompressor/modifiers/gptq/base.py` at 0.9.0 and 0.15.0;
  - the Qwen3.5 examples and the sequential-onloading guide.
- **compressed-tensors:** [vllm-project/compressed-tensors](https://github.com/vllm-project/compressed-tensors) 0.20.1, `compressors/pack_quantized/helpers.py`.
- **A format-compatible checkpoint:** [RedHatAI/Qwen3.5-9B-quantized.w8a8](https://huggingface.co/RedHatAI/Qwen3.5-9B-quantized.w8a8). It leaves `linear_attn` and `lm_head` in BF16, which would run on the CPU.
