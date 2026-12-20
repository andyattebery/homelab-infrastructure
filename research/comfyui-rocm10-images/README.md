# ComfyUI ROCm 10 images for htpc-01 (2026-12-01)

htpc-01 runs ComfyUI from `docker.io/yanwk/comfyui-boot:rocm7` as a rootful Podman Quadlet
(`ansible/files/htpc-01/comfyui/comfyui.container`) on an RX 9070 XT (gfx1201, 16 GB) under
Bazzite 45. That tag's 2026-11-19 build is ROCm 7.2.4, PyTorch 2.9.1 and Python 3.12. The
question was which ComfyUI images built on ROCm 10 could replace it. This is research only:
nothing was run on or read from htpc-01.

## Bottom line

- **ROCm 10 exists.** AMD went from 7.14 (2026-07-15) straight to 10.0 (2026-08-26). 10.1
  followed on 2026-10-05, and 10.2, the current release, on 2026-11-18.
- **Five published ComfyUI images run ROCm 10 on RDNA cards; a sixth is gfx906-only.** Two are
  on ROCm 10.2 with PyTorch 2.15.0, the only PyTorch AMD supports on Radeon under Linux with 10.2:
  - `hardandheavy/comfyui-rocm:3.1.0`, released 2026-12-01;
  - `axelnygard90/comfyui-rocm`.

  Census: [candidates.md](candidates.md).
- **Recommendation: `docker.io/hardandheavy/comfyui-rocm:3.1.0`.**
  - It keeps Manager installs across container recreates by design.
  - It has public source, hash-pinned builds and a render test.
  - It pins ComfyUI v0.47.0 by commit.
  - Trial it against the current image with the repo's `benchmark-sdxl.json`, and adopt it on
    the version tag if it matches or beats the current image.
  - The argument is below.

## Settled by the user (2026-12-01)

- **Manager installs must survive a container recreate.** Every `gpu-mode` switch recreates the
  container, and today only the two packages `pre-start.sh` reinstalls come back.
- **The current container doesn't hold a core at 100% after a generation.** The idle-spin fix in
  ROCm 10.1+ is insurance here, not a repair.
- **SageAttention loads at start, but fails for some nodes and models.**
  - The log shows Triton's `TritonAMDGPUStreamPipeline` pass failing on
    `sageattention/attn_qk_int8_per_block.py`, then "Error running sage attention: … using pytorch
    attention instead".
  - So those workloads already run on PyTorch attention.

## What ROCm 10 changes for this card

Detail and sources: [rocm10-on-gfx1201.md](rocm10-on-gfx1201.md).

- **Fixes that touch gfx1201.**
  - 10.1 fixed GPU resets and crashes on the RX 9070 series in PyTorch training. That is
    training, not ComfyUI inference.
  - 10.2 fixed hipBLASLt fp32 GEMMs with large leading dimensions that faulted or returned
    silently wrong results on gfx1201, and sped up its fp8/bf8/int8 GEMMs there.
  - 10.2 also fixed MIOpen's gfx1201 tuning database. ComfyUI turns MIOpen off on this card by
    default, so that one doesn't reach it.
- **The idle CPU spin.**
  - **Symptom:** after the first GPU kernel, a ROCm runtime thread can hold one CPU core at 100%
    until the process restarts. It was reported on an RX 9070 XT running ComfyUI on ROCm 7.14.
  - **Fix:** in the 10.1 and 10.2 release tags.
  - **Still open:** a second spin path specific to ROCm 10, so far reported only under vLLM. It
    is the one new risk this move brings.
  - **Workaround:** `HSA_TOOLS_DISABLE_REGISTER=1` is reported to clear both paths.
- **Speed.** No ROCm 7.2-vs-10 ComfyUI comparison exists for gfx1201.
  - On Strix Halo, ROCm 10 and 7.14 are within about ±8% of each other, with mixed sign.
  - axelnygard90's maintainer reports 3.27 it/s for SDXL 1024², 20 steps, on an RX 9070 XT with
    10.2. That is the workload `benchmark-sdxl.json` runs, and no result for the current image is
    recorded.
- **Attention.**
  - Both 10.2 images ship Triton, so sageattention can be installed into their persistent
    environments.
  - Whether their newer Triton compiles the kernel that fails today is unknown.
  - Without Sage, ComfyUI uses PyTorch SDPA on gfx1201.

## Decision: what replaces yanwk rocm7

**The question.** Which image moves htpc-01's ComfyUI onto ROCm 10? It must:
- run on gfx1201;
- keep Manager installs across the container recreate that every `gpu-mode` switch performs;
- fit a rootful Quadlet that `gpu-mode` stops and starts;
- keep updates cheap.

**A. `axelnygard90/comfyui-rocm`, its `persistent-venv` variant, ROCm 10.2.**
- **For:**
  - It is on 10.2 with PyTorch 2.15.0.
  - Its maintainer runs the same card under rootful Podman Quadlets, so it has the closest thing
    to gfx1201 testing.
  - It rebuilds weekly, with dated tags to roll back to.
  - It is 13.8 GB.
- **Against:**
  - Its Docker Hub account dates from 2026-11-24, and it has one maintainer. There is no public
    source and no issue tracker; the build can only be read back from registry history.
  - ComfyUI is master at build time, never a release.
  - Every build takes the newest pre-release of each Python package except torch, Triton and
    NumPy.
  - Persistence is opt-in: a volume plus `COMFYUI_PERSISTENT_VENV=1`.
  - Its packaged Manager would need `network_mode = personal_cloud` before it installs anything
    through Caddy [I, from B's README].

**B. `hardandheavy/comfyui-rocm:3.1.0`, ROCm 10.2.**
- **For:**
  - It is on 10.2 with PyTorch 2.15.0 `device-all` (gfx1201 included), and ComfyUI v0.47.0 is
    pinned by commit.
  - It has public source. APT is a dated snapshot, Python dependencies are hash-locked, and the
    build imports every module. A test renders an image and fails on a blank one.
  - Manager installs land in an overlay venv on the data volume. The overlay is always on, and
    a pip constraint stops a node from replacing torch.
  - The entrypoint sets the Manager to `personal_cloud`.
  - tini is PID 1, so SIGTERM reaches ComfyUI.
  - It runs as `PUID`/`PGID`, which can be `ansible_user` and so match the CIFS share's uid.
  - Releases go back to 2024, with ~65k pulls.
- **Against:**
  - Its maintainer tests on an RX 7900 XTX, not gfx1201. The torch and ROCm builds are AMD's,
    the same ones A ships, so the gfx1201-specific code is AMD's either way [I].
  - As root, every start runs `chown -R` over `/data/output`. On htpc-01 that is the nas-01 CIFS
    share, so each `gpu-mode` switch pays for walking it [I: cost unmeasured;
    [fit-htpc-01.md](fit-htpc-01.md) has a way around it].
  - Everything lives under one `/data` base, so the volume mapping changes more than with A.
  - It is 22.7 GB.
  - Releases are uneven: 2.12.0 in February, 3.0.x in November, 3.1.0 on 2026-12-01.

**C. Our own build on AMD's `rocm/pytorch:rocm10.2.0_ubuntu24.04_py3.12_pytorch_release_2.15.0`.**
- **For:**
  - It is AMD's supported stack on Python 3.12, as today.
  - It could keep yanwk's bundled dependencies.
  - `tdarr-node-mesa-fresh` is the existing pattern for an htpc-01 image built here.
- **Against:**
  - The persistence that A and B already have would have to be built.
  - ComfyUI ships roughly weekly, so the image is a build to own.
  - yanwk's AMD 7.2.4 wheels (JAX, onnxruntime-migraphx, transformer_engine) need 10.2
    counterparts. That wasn't checked.

**D. Stay on yanwk rocm7.** It fails the persistence requirement. It remains only as the
fallback if a trial fails.

**Recommendation: B, on its version tag.**
- **Steps:**
  - Trial `3.1.0`
    (`sha256:3b565d18cd69ef389d5cadfdc68f9aa9265fef2d4cb6a6e52e404c9ffefe856a`) through the unit.
  - Compare it with the current image on `benchmark-sdxl.json`, then on a real workflow.
  - Adopt it if it matches or beats the current image, the nodes in use load and Manager
    installs survive a `gpu-mode` round trip.
  - Bump the tag per release, after reading that release's CHANGELOG entry.
- **Reasons:**
  - B meets every requirement without an opt-in, on the release and PyTorch AMD supports here.
  - Every input to the build is pinned and reviewable, and each release is tested before it is
    published.
  - A's one real advantage, its maintainer's gfx1201 testing, covers packaging. The GPU code
    under both is the same AMD build [I].
  - A's weaknesses are about trust and churn, and they can only be contained by pinning. B's
    defaults are already pinned.
- **Why a version tag, not `AutoUpdate` on `latest`:** 3.0.0 replaced the image's whole state
  layout. A release like that would break the unit unattended.

**What would change it.**
- **The trial shows black images, page faults or lower it/s on B:** try A, which has the same
  ROCm release and torch version, packaged differently. If both fail, stay on D and look again
  at 10.3.
- **B's per-start ownership walk over the share stays slow after the workaround in
  [fit-htpc-01.md](fit-htpc-01.md):** A.
- **B goes months without a release while ComfyUI moves on:** A.
- **Both fail, or both go stale:** C.

Ruled out, with a line each: [candidates.md](candidates.md#ruled-out). That covers `qinzhen`,
SiLeader, Aberen, `corundex`, AMD's `rocm/comfyui` and the ROCm 6/7 images.

## Open questions

1. **Does Triton 3.9 (ROCm 10.2) compile sageattention's kernel on gfx1201, where today's Triton
   3.5.1 fails for some workloads?** The trial answers it, by installing sageattention into B's
   overlay.
2. **How long does B's first start take on htpc-01 with the output share mounted, and how long
   with the workaround?** The trial answers it.
3. **Does the ROCm-10-only spin (rocm-systems #12431) trigger under ComfyUI?** Unknown. The
   trial's idle CPU after its first generation answers it.
4. **What exit status does the unit see when tini delivers SIGTERM to ComfyUI?** The unit's
   `SuccessExitStatus=137` reasoning is specific to yanwk's entrypoint. Not checked.

## Files

| File | What's in it |
| --- | --- |
| [candidates.md](candidates.md) | the census (method, tables), each option in detail (A–D), the ruled-out list |
| [rocm10-on-gfx1201.md](rocm10-on-gfx1201.md) | release dates, PyTorch support per release, gfx1201 fixes and known issues, the CPU-spin issues and which tags carry the fix, attention backends on Navi48, speed evidence |
| [fit-htpc-01.md](fit-htpc-01.md) | the current unit and what depends on it; what changes per option (paths, user, flags, persistence, stop path, updates, size); B's fit issues on htpc-01; how to measure a trial |
