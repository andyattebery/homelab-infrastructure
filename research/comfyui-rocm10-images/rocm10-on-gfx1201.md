# ROCm 10 on the RX 9070 XT (gfx1201), for ComfyUI

Researched 2026-12-01. **[I]** marks inference.
- Release-note passages in quotes were extracted as text from AMD's pages.
- The validated-OS list, AMD's attention article and the Strix Halo post came through a
  summarizing fetch tool and were not checked word for word.
- Issue texts were read through the GitHub API, and tag containment was checked with its compare
  API.
- Statements about htpc-01's current behaviour are the user's (2026-12-01).

## Releases and support

- **Release dates** (AMD's release history):

  | Release | Date |
  | --- | --- |
  | 7.2.4 | 2026-05-29 |
  | 7.14.0 | 2026-07-15 |
  | 10.0.0 | 2026-08-26 |
  | 7.14.1 | 2026-09-02 |
  | 10.1.0 | 2026-10-05 |
  | 10.2.0 | 2026-11-18 |

  - 7.14 was TheRock's first production release, and 10.0 is built end to end on TheRock.
  - Releases come every six weeks. 10.3.0 builds already appear in nightlies.
- **Hardware.** 10.2 lists the Radeon RX 9070 XT and the Radeon AI PRO R9700 as gfx1201
  (RDNA 4).
- **PyTorch on Linux, per release:**
  - 10.1 supports 2.14.0. 2.13.0 and 2.12.0 are "Instinct GPUs only".
  - 10.2 supports 2.15.0. 2.14.0 and 2.13.0 are "Instinct GPUs only".
- **What 10.2 validates for Radeon:**
  - Ubuntu 24.04.5 (HWE 7.0), Ubuntu 22.04.5 (HWE 6.8), RHEL 10.3 (6.12.0-264) and RHEL 9.9
    (5.14.0-741);
  - amdgpu 31.70.0 and 31.60.0.
- **htpc-01** runs Bazzite 45 on kernel 7.2.9 (tasks/2026-10-23). That is not a validated
  combination, and neither is the current ROCm 7.2.4 image, which works on it. A container
  brings only user space; amdgpu/KFD is the host's [I].

## Fixes and known issues that touch gfx1201

- **10.1, resolved.**
  - "PyTorch training and fine-tuning workloads using Llama-Factory or Unsloth could experience
    GPU resets or application crashes on some AMD Radeon graphics products, such as the Radeon
    RX 9070 Series and Radeon AI PRO R9700" (#7699).
  - That is training.
- **10.2, hipBLASLt.**
  - "Fixed `hipblasLtMatmul` returning `HSA_STATUS_ERROR_MEMORY_FAULT` or silently incorrect
    results for fp32 NN GEMMs with large leading dimensions on gfx1201, caused by the StaggerU
    global-read increment overflowing a signed 32-bit register."
  - "Improved … fp8, bf8, and int8 TN GEMM performance on gfx1201."
- **10.2, MIOpen.**
  - "Fixed invalid Composable Kernel (CK) perf-config entries in the gfx1201 and gfx1100 system
    databases that MIOpen could not resolve, which caused a fallback to untuned defaults."
  - It also fixed ConvHipConv kernels that ran slow under "ROCm 10.1's full AMDGCN link-time
    optimization default".
  - **Neither MIOpen fix reaches a default ComfyUI.** v0.46.0 sets
    `torch.backends.cudnn.enabled = False` on every AMD arch not in its RDNA2-and-older list
    unless `COMFYUI_ENABLE_MIOPEN=1` (`comfy/model_management.py`).
- **ComfyUI known issues.**
  - 10.1: lower performance on the Radeon Pro W7900 than earlier ROCm (#8842).
  - 10.2: with the AOTriton backend, lower performance "on some AMD Radeon GPUs and Ryzen APUs,
    such as AMD Radeon RX 7900 series GPUs and Ryzen AI Max 300 Series (gfx1151) APUs". The
    workaround is `--use-flash-attention` (#10098).
  - gfx1201 is named in neither.

## The idle CPU spin

- **The symptom.**
  - After a process's first GPU kernel, the ROCr thread `rocr::core::Runtime::AsyncEventsLoop`
    spins one core at 100% until the process restarts.
  - TheRock #9283 (opened 2026-08-20, still open) reports it on an RX 9070 XT running ComfyUI in
    Docker, on ROCm 7.14 with PyTorch 2.12.0.
  - A comment reproduces it on the same chip with a single
    `torch.randn(1024,1024, device='cuda')`. Others reproduce it on gfx1151 and gfx1101.
  - A gfx1101 comparison: 100% with torch 2.12.0+rocm7.14.0, 0% with torch 2.9.1+rocm7.10.0.
- **The fix.**
  - rocm-systems PR #7898, "throttle AsyncEventsLoop polling-fallback spin", was merged to
    develop on 2026-08-18.
  - Comparing its merge commit (46558b7a) with the release tags:

    | Tag | Contains #7898 |
    | --- | --- |
    | `therock-10.2` | yes |
    | `therock-10.1` | yes |
    | `therock-10.0` | no |
    | `therock-7.14.1` | no |
    | `therock-7.14` | no |
    | `rocm-7.2.4` | no |

  - On gfx1201 under native Linux, rocm-systems #12431's reporter confirmed it stops the
    AsyncEventsLoop spin, using a nightly `libhsa-runtime64` that has it.
- **A second path, ROCm 10 only.**
  - rocm-systems #12431 (opened 2026-09-29, still open): `rocr::core::InterruptSignal::WaitRelaxed`
    spins at 99.9% on ROCm 10.0 user space on an R9700 (gfx1201).
  - vLLM 0.30's engine init triggers it, and it persists while idle. Plain torch kernels didn't
    reproduce it.
  - Whether ComfyUI triggers it is unknown.
- **The workaround reported for both paths: `HSA_TOOLS_DISABLE_REGISTER=1`.**
  - **Cost:** it skips profiler-tool registration, so `rocprofv3` records nothing while it is set.
  - **#12431:** spin gone, and vLLM throughput unchanged (62.0/65.5/67.5 vs 61.7/65.4/67.5 t/s).
  - **#9283 comments:** 100% → 0% on gfx1151 and gfx1101, and in Comfy Desktop.
  - Variables reported to make no difference: `HSA_ENABLE_SDMA=0`, `GPU_MAX_HW_QUEUES=1`,
    `HSA_ENABLE_INTERRUPT=1`, `AMD_DIRECT_DISPATCH=0`.
- **On htpc-01 today**, the ROCm 7.2.4 container doesn't hold a core after a generation, although
  7.2.4 lacks #7898. That fits the gfx1101 comparison, which puts the regression after 7.10 [I].
  On ROCm 10.2 the AsyncEventsLoop path is fixed, and #12431's path is the one to watch.

## Attention backends on Navi48

AMD's article "Understanding Attention Algorithms and Their Backends for Image and Video
Generation" (2026-07-20) is the reference the 10.2 release notes link. It tested Navi31, Navi48
(the RX 9070 XT's die) and Strix Halo.

- **`--use-pytorch-cross-attention`** is PyTorch SDPA, AOTriton by default. AMD calls it "a
  stable, well-integrated default".
- **`--use-flash-attention`** is DAO-AILab flash-attention, on CK Tile or Triton.
  - It is the fastest family in AMD's tables, and needs the `flash_attn` package.
  - CK SDPA is "not supported for RDNA" officially.
- **`--use-sage-attention`** is SageAttention 1.0.6, on Triton.
  - "Not officially supported on AMD."
  - gfx12xx needs thu-ml/SageAttention#365 because of Triton compilation errors.
  - On Navi48 it "fails with Memory access faults" and "had stability issues". Yet the table
    below has Navi48 Sage results, so it ran in at least those runs.
  - When Sage raises, ComfyUI "logs an error and falls back to attention_pytorch".
  - Where it ran on Navi48, Sage beat default SDPA (AOTriton) but trailed the CK and bumped
    AOTriton paths.
- **Navi48 results** (Wan 2.2, samples/min, warm):

  | Backend | T2V | I2V |
  | --- | --- | --- |
  | SDPA (AOTriton) | 1.35 | 1.41 |
  | SDPA (bumped AOTriton) | 1.49 | 1.66 |
  | SDPA (CK) | 1.65 | 1.70 |
  | DAO Triton | 1.48 | 1.55 |
  | DAO CK | 1.61 | 1.73 |
  | Sage 1.0.6 | 1.54 | 1.66 |

- **ComfyUI's defaults on gfx1201.** v0.46.0 turns PyTorch attention on by default on
  gfx1200/gfx1201 when ROCm ≥ 7.0 and an AOTriton flash kernel runs. It enables fp8 ops there
  when torch ≥ 2.7 and ROCm ≥ 6.4 (`comfy/model_management.py`). The current image meets both,
  so moving to ROCm 10 changes neither.
- **htpc-01 today.**
  - It passes `--use-sage-attention`, and `pre-start.sh` installs `sageattention` on every
    start.
  - Sage loads, but for some nodes and models Triton 3.5.1's `TritonAMDGPUStreamPipeline` pass
    fails on `attn_qk_int8_per_block.py`, and ComfyUI falls back to PyTorch attention. That is
    the gfx12xx compile problem AMD describes.
  - B ships Triton 3.9.0+rocm10.2.0. Whether it compiles that kernel is unknown.

## Speed evidence

- **gfx1201, ROCm 7.2 vs 10.x:** no published ComfyUI comparison.
- **Strix Halo (gfx1151), ROCm 7.14 vs a ROCm 10 nightly** (uncompiled.tools, 2026-09-08):
  - six workloads within about ±8%, with mixed sign;
  - the author calls both "significantly faster" than 7.2, but gives no 7.2 numbers.
- **AMD's launch claim** of 3.3× inference over ROCm 7, as reported by Wccftech, wasn't traced
  to a per-GPU measurement, so it isn't used.
- **RX 9070 XT on ROCm 10.2 with PyTorch 2.15** (axelnygard90): SDXL 1024², 20 steps, at 3.27 it/s
  with its default flags.
  - htpc-01's `benchmark-sdxl.json` runs the same shape: SDXL base 1.0, 1024², 20 steps,
    euler/normal, cfg 7, seed 42.
  - No result for it on the current image is recorded in the repo.

## Sources

1. ROCm 10.2.0 release notes — https://rocm.docs.amd.com/en/latest/about/release-notes.html
2. ROCm 10.1.0 release notes — https://rocm.docs.amd.com/en/docs-10.1.0/about/release-notes.html
3. ROCm 10.0.0 release notes — https://rocm.docs.amd.com/en/docs-10.0.0/about/release-notes.html
4. ROCm release history — https://rocm.docs.amd.com/en/latest/release/versions.html
5. Phoronix, "AMD Jumps From ROCm 7.14 To ROCm 10.0 With ROCm.AI" — https://www.phoronix.com/news/AMD-ROCm-10.0
6. TheRock #9283 — https://github.com/ROCm/TheRock/issues/9283
7. rocm-systems #12431 — https://github.com/ROCm/rocm-systems/issues/12431
8. rocm-systems PR #7898 — https://github.com/ROCm/rocm-systems/pull/7898 ; containment via https://api.github.com/repos/ROCm/rocm-systems/compare/46558b7af4dc79b8b8014619c1afdb82db079a9f...therock-10.2 (and the other tags in the table)
9. AMD, ComfyUI attention backends — https://rocm.blogs.amd.com/software-tools-optimization/comfyui-fa-backends/README.html
10. ComfyUI v0.46.0 `comfy/model_management.py` — https://github.com/Comfy-Org/ComfyUI/blob/v0.46.0/comfy/model_management.py
11. uncompiled.tools, "Using ComfyUI with ROCm 10" — https://uncompiled.tools/posts/using-comfyui-with-rocm-10/
12. Wccftech, ROCm 10 launch — https://wccftech.com/amd-rocm-10-big-ai-updates-performance-gains/
13. TheRock #10098 (10.2 ComfyUI known issue) — https://github.com/ROCm/TheRock/issues/10098
14. HardAndHeavy base constraints (Triton version) — https://github.com/HardAndHeavy/comfyui-rocm-docker/blob/main/docker/base-constraints.txt
