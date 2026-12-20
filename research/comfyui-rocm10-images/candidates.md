# ComfyUI images on ROCm 10: census and candidates

Researched 2026-12-01. **[I]** marks inference.
- Tags, dates, sizes, digests, labels and build steps were read from the Docker Hub, GHCR and
  registry APIs and from image configs. Single files were read out of image layers.
- READMEs and Dockerfiles were read raw from GitHub. Other web pages came through a summarizing
  fetch tool and were not checked word for word.
- Sizes are compressed linux/amd64 layer totals.

## Method

- **Docker Hub:** search for `comfyui rocm`, `comfyui-rocm`, `comfyui amd` and `comfy rocm`. For
  every ComfyUI repository returned, the newest tag's image config was read for its base image
  and its ROCm and PyTorch strings.
- **GHCR and GitHub:** the images web searches surfaced (SiLeader, genesis-scaffolding, Aberen,
  and HardAndHeavy's source and base images).
- **AMD:** the `rocm/comfyui` and `rocm/pytorch` tags.
- **yanwk:** the repo's image directories, Dockerfiles, recent commits and issues.

## What exists, 2026-12-01

ComfyUI upstream: v0.46.0 is the newest GitHub release (2026-11-18). Patch tags run to v0.46.4
(2026-11-28), and v0.47.0 was tagged 2026-12-01.

ROCm 10 images for RDNA cards:

| Image | ROCm | PyTorch | Python | ComfyUI | Pushed | Size |
| --- | --- | --- | --- | --- | --- | --- |
| B: `docker.io/hardandheavy/comfyui-rocm:3.1.0` | 10.2.0 | 2.15.0 | 3.14 | v0.47.0 (by commit) | 2026-12-01 | 22.7 GB |
| A: `docker.io/axelnygard90/comfyui-rocm:persistent-venv-20261129-026ed50` | 10.2.0 | 2.15.0 (base image's) | 3.14 | master 026ed501 | 2026-11-29 | 13.8 GB |
| `docker.io/qinzhen/comfyui-rocm:0.46.0` | 10.1.0 | 2.14.0 | 3.14 | master at build | 2026-11-26 | 12.7 GB |
| `ghcr.io/sileader/rocm-images/comfyui:v0.43.0-rocm10.1-gfx1201` | 10.1 | 2.14.0 | 26.04 system | v0.43.0 | 2026-11-27 | 4.6 GB |
| `ghcr.io/aberen/comfyui-rocm:latest` | 10.0 (PyTorch wheel) | 2.15.0 | 3.12 | v0.46.4 | 2026-11-30 | 10.3 GB |

`mixa3607/comfyui-gfx906` has a ROCm 10.1 tag too, but it is built for gfx906 only.

The current image and its nearest ROCm 7 relatives:

| Image | ROCm | PyTorch | Python | ComfyUI | Pushed | Size |
| --- | --- | --- | --- | --- | --- | --- |
| D: `docker.io/yanwk/comfyui-boot:rocm7` (htpc-01 now) | 7.2.4 | 2.9.1 | 3.12 | newest tag at build | 2026-11-19 | 14.0 GB |
| `docker.io/yanwk/comfyui-boot:rocm` | 7.2 | 2.13 | 3.13 | newest tag at build | 2026-11-19 | 9.6 GB |
| `docker.io/rocm/comfyui` (AMD) | 7.1.0 / 7.2.0 | — | — | 0.18.2 | 2026-05-05 | 23.1 GB |

## B. `hardandheavy/comfyui-rocm` 3.1.0

- **Provenance.**
  - Source: github.com/HardAndHeavy/comfyui-rocm-docker. 35 stars, Apache-2.0, releases since
    2024-06-26.
  - The image has ~65k pulls. Its Docker Hub description says "Tested on AMD Radeon RX 7900
    XTX".
  - 3.1.0 was published 2026-12-01 at
    `sha256:3b565d18cd69ef389d5cadfdc68f9aa9265fef2d4cb6a6e52e404c9ffefe856a`.
- **Stack.** Each layer is its own repo, and each is pinned by digest:
  - `rocm/dev-ubuntu-26.04:10.2.0-full`;
  - → `transformers-rocm` 3.1.0: `torch[device-all]==2.15.0+rocm10.2.0`,
    `torchvision[device-all]==0.29.2+rocm10.2.0`, `torchaudio==2.11.1+rocm10.2.0`, Transformers
    5.24.1;
  - → `llama-rocm` 3.1.0: llama-cpp-python 0.3.38 on llama.cpp v1.1.0, built for
    `gfx1030;gfx1100;gfx1101;gfx1200;gfx1201`;
  - → this image.

  Triton is 3.9.0+rocm10.2.0, and Python 3.14. The label `ru.hardandheavy.amdgpu-targets`
  reads `gfx1030;gfx1100;gfx1101;gfx1200;gfx1201`. The README requires "an AMD GPU supported by
  ROCm 10.2".
- **ComfyUI:** v0.47.0, fetched by commit 4ff9e843. Manager 4.5, frontend 1.59.15.
- **Releases:** 1.0.0 (2024-06), 2.12.0 (2026-02-06), 3.0.0–3.0.2 (2026-11-07/08), 3.1.0
  (2026-12-01).
  - 3.0.0 replaced the earlier conda mount and seed-file scheme with `/data` and the overlay
    venv.
  - 3.0.2 was ROCm 10.1 with PyTorch 2.13.0.
- **Build discipline.**
  - The APT snapshot is pinned (2026-11-30). Python dependencies come from a hash-pinned lock
    resolved against the base, and `versions.json` is the single source for every pin.
  - The build imports every module ComfyUI and the Manager use, and checks the constraint file
    against what is installed.
  - `make test` renders the pinned checkpoint and fails on a uniform image.
- **Runtime.** `ENTRYPOINT ["/usr/bin/tini","--","/usr/local/bin/comfyui-entrypoint"]`,
  `CMD ["main.py"]`. On every start, the entrypoint:
  1. Creates `/data/{models,custom_nodes,input,output,temp,user,previews,huggingface}` and the
     model subdirectories.
  2. As root, chowns to `PUID`/`PGID` (default 10001): `-R` over `user`, `custom_nodes`, `temp`,
     `input`, `output` and `previews`; `/data`, `models` and `huggingface` themselves; and every
     directory under `models`, but not the model files.
  3. Creates the overlay venv `/data/.venv`. Its `base.pth` points at the image's
     site-packages, and the whole overlay is chowned `-R`.
  4. Writes `use_uv = False` and `network_mode = personal_cloud` into
     `user/__manager/config.ini`. `COMFYUI_NETWORK_MODE` sets the mode.
  5. Execs ComfyUI under `setpriv`, as `PUID`/`PGID` plus the group ids of `/dev/kfd` and
     `/dev/dri`. It runs on the overlay interpreter with `--listen --port --base-directory /data
     --enable-manager` and `COMFYUI_LAUNCH_ARGS`.

  `PIP_CONSTRAINT`/`UV_CONSTRAINT` stop a node from replacing torch. A `HEALTHCHECK` polls
  `/system_stats`.
- **Size:** 22.68 GB.

## A. `axelnygard90/comfyui-rocm`

- **Provenance.**
  - Docker Hub only. The account was created 2026-11-24, and the repo has ~4.5k pulls.
  - There is no GitHub, GitLab or Codeberg user of that name, and no source repo or issue
    tracker is linked. The README says its Docker Hub tags come from a mirror.
  - The build is known only from the image history and from files read out of its layers.
- **Stack.**
  - Base `rocm/pytorch:rocm10.2.0_ubuntu26.04_py3.14_pytorch_release_2.15.0` (AMD).
  - torch is the base image's 2.15.0+rocm10.2.0, asserted with `torch.version.hip` at build.
  - The AI Toolkit variants use the `ubuntu24.04_py3.12` base instead.
- **Build:**
  - apt `git libgl1 libglib2.0-0 ffmpeg tzdata`.
  - ComfyUI is fetched by commit; the label is `comfyui.ref`. In the 2026-11-29 builds that is
    026ed501, master 64 commits past v0.46.0.
  - Then ComfyUI's and the Manager's requirements, plus `extra-requirements.txt`. That file is
    "Empty on main on purpose"; the `custom-node-deps` branch fills it.
  - A built-in auto-unload plugin, which unloads cached models when a job shares none with the
    previous one. `AUTO_UNLOAD_DISABLE=1` turns it off.
  - `MIOPEN_FIND_MODE=FAST`. It runs as root, with `WORKDIR /comfyui`.
- **Default flags** (`COMFYUI_ARGS`, replaced whole when set): `--listen 0.0.0.0
  --enable-manager --use-pytorch-cross-attention --bf16-unet --bf16-vae --reserve-vram 1`.
- **Volumes it documents:** `/comfyui/{models,output,input,custom_nodes,user}`, `/root/.cache`
  and `/root/.config`.
- **Variants:**
  - `latest`;
  - `custom-node-deps`: packages for about 15 popular custom nodes;
  - `ai-toolkit`;
  - `custom-node-deps-ai-toolkit`;
  - `persistent-venv`.

  Each build gets a dated tag, `<variant>-<date>-<ComfyUI sha>`. Release builds add `rocm10.2.0`,
  which moves, and `rocm10.2.0-comfy<version>`, whose suffix comes from master's version file.
  Builds come weekly and on changes.
- **`persistent-venv`** (read from its `/usr/local/bin/comfyui-start`):
  - With `COMFYUI_PERSISTENT_VENV=1` it runs ComfyUI from a venv at `COMFYUI_VENV_DIR` (default
    `/opt/venv`, to be a volume), created with `--system-site-packages`.
  - The image's `PIP_CONSTRAINT`/`UV_CONSTRAINT` (`/etc/comfyui-constraints.txt`) keep torch and
    NumPy at the image's versions.
  - It warns when the image's Python, torch or NumPy changed since the venv was made.
    `COMFYUI_VENV_RESET=1` empties it, and a Python version change recreates it.
  - It ends with `exec "$PY" main.py ${COMFYUI_ARGS:-}`.
- **Torch on rolling tags.** The README says rolling tags switch to AMD's `gfx120X-all` nightly
  when it is newer than the base image's torch. The label `torch.spec` is empty when the torch is
  the base's, and it was empty on every tag read on 2026-12-01.
- **Digests, 2026-12-01:**

  | Tag | Digest |
  | --- | --- |
  | `persistent-venv-20261129-026ed50` | `sha256:b249d75b1ebd4b6d51147ae7d62210d20ae0b5bdc57b4c067989b0753bcb0cf3` |
  | `rocm10.2.0-comfy0.46.0` | `sha256:8d3313de6504b044943220284cb3fba2ce3ab0f9a633b0b5055f5defd6f804b5` |

- **Package policy.** Each build installs the newest (pre-)release of everything except
  torch/Triton/NumPy. The README: "If an update causes black images or GPU faults, revert to the
  previous dated tag."
- **Testing claimed.** "Tested on an RX 9070 XT (RDNA4, gfx1201) on Arch Linux with rootful Podman
  Quadlets." The published Quadlet sets `RunInit=true`.
- **The maintainer's claim about stopping without an init** (not independently verified): without
  one, ComfyUI is PID 1 and ignores SIGTERM. "On RDNA4 that can wedge the GPU's compute scheduler
  (kernel log: `MES failed to respond`, `device wedged`)… Reboot the host to recover."
- **Benchmark** (maintainer; RX 9070 XT, ROCm 10.2, PyTorch 2.15; same seeds and settings):

  | Workload | Conservative flags | Default flags |
  | --- | --- | --- |
  | SDXL 1024×1024, 20 steps | 2.48 it/s | 3.27 it/s |
  | Wan 2.2 14B T2V, 832×480, 33 frames | 12 min 45 s | 4 min 26 s |

  The conservative set is quad attention with forced upcast, and the comfy compiler, dynamic
  VRAM, pinned memory and async offload all disabled.

## C. Our own build on AMD's base

- **The base:** `rocm/pytorch:rocm10.2.0_ubuntu24.04_py3.12_pytorch_release_2.15.0`, pushed
  2026-11-18, 12.52 GB.
  - Build args: `torch[device-all]==2.15.0+rocm10.2.0`, torchvision 0.29.2, torchaudio 2.11.1
    and apex 1.15.0, from AMD's whl-next index.
  - The 10.2 tags with PyTorch 2.13.0 and 2.14.0 exist too, but AMD lists those PyTorch versions
    as Instinct-only on Linux.
- **What yanwk's rocm7 Dockerfile adds** on top of
  `rocm/pytorch:rocm7.2.4_ubuntu24.04_py3.12_pytorch_release_2.9.1`:
  - apt tools;
  - AMD's rocm-rel-7.2.4 wheels for JAX, onnxruntime-migraphx and transformer_engine;
  - a constraints file pinning torch;
  - the pak2/3/5/7 dependency lists, and SAM-2 built without CUDA;
  - the newest ComfyUI tag plus 17 custom nodes and TAESD;
  - the runner scripts.

  Moving to 10.2 means swapping the base and finding 10.2 counterparts for the three AMD wheels,
  which wasn't checked. Persistence for Manager installs would have to be added, for example
  B's overlay scheme.
- **PyTorch's own index.** `download.pytorch.org/whl/rocm10.0` has torch 2.15.0+rocm10.0
  (cp311–cp315). Its `rocm10.1` index has no torch wheels yet. 10.0 lacks the CPU-spin fix.
- **Precedent on htpc-01.** `ghcr.io/andyattebery/tdarr-node-mesa-fresh` is built from a GitHub
  repo and published with channel tags.

## D. yanwk

- **Image directories:**
  - `rocm`: openSUSE Tumbleweed, Python 3.13, PyTorch 2.13 from
    `download.pytorch.org/whl/rocm7.2`;
  - `rocm7`: the current image;
  - `rocm6`;
  - `base-rocm72-pt213`.
- **No ROCm 10 work:** no ROCm 10 directory, commit or issue. The last ROCm-image change was
  "{rocm} Upgrade to PyTorch 2.13", on 2026-07-17.
- **Release tracking:** weekly builds follow ComfyUI.
- **Rolling tags have shipped broken builds before:** issue #187, "rocm7-20260601 ships a
  CUDA-only torch (2.12.0+cu130), won't start on AMD".
- **Runtime packages don't persist.** They install into the image's `/opt/venv` and are lost on
  every recreate. `pre-start.sh` exists to put two of them back.

## Ruled out

- **`qinzhen/comfyui-rocm`** (ROCm 10.1, PyTorch 2.14.0, ComfyUI master snapshots): no build
  recipe is published, and its GitHub repo holds a README and a monitor script. It was tested on
  gfx1151 only. It uses the system Python, so runtime installs don't persist.
- **SiLeader `rocm-images/comfyui`** (ROCm 10.0/10.1, a gfx1201-only build, 4.6 GB): ComfyUI is
  frozen at v0.43.0, and publishing is a manual `workflow_dispatch`. It has no Manager, and its
  venv lives in the image, so nothing installed at runtime survives a recreate.
- **`ghcr.io/aberen/comfyui-rocm`:** created 2026-11-30 as an Unraid template. It uses
  `torch==2.15.0+rocm10.0` from PyTorch's index, and 10.0 has no spin fix. It also calls the
  R9700 gfx1200; it is gfx1201.
- **`corundex/comfyui-rocm`:** its repo (MrUhu/ComfyUI-ROCm) has a ROCm 10.0 Dockerfile, but the
  only published image dates from 2025-06-29 (ROCm 6.4.1, ComfyUI 0.3.43).
- **Foundry81 `comfyui-rocm-n5pro`:** a build recipe on ROCm 10.0, with no published image.
- **`mixa3607/comfyui-gfx906`:** gfx906 only. **kyuz0's Strix Halo toolboxes:** gfx1151 only.
- **`rocm/comfyui` (AMD):** ROCm 7.1/7.2 and ComfyUI 0.18.2, last pushed 2026-05-05.
- **`genesis-scaffolding/comfyui-rocm`:** ROCm 7.14, the release TheRock #9283 reports the
  gfx1201 ComfyUI spin on.
- **Other Docker Hub `comfyui-rocm` repos, all ROCm 6.x–7.14 or abandoned:**
  - 7.2: `selcarpa`, `yuhuotech`;
  - 7.14.x: `naata` (7.14.1), `luktus`, `baramofme`;
  - 7.2.4: `soldemeyer`, `k8bit`, `pjiaquan`;
  - 7.1: `fnxpt`, `yurisasc/comfyui-rocm7.1`;
  - 6.x: `vudanthony` (6.4.1), `psiryan` (6.3.3), `xdien` (6.2.3), `bart2016` (6.2);
  - last pushed in 2024–2025: `aidockorg`, `mlvault`, `dongdong1996`.

## Sources

1. hardandheavy/comfyui-rocm — https://hub.docker.com/r/hardandheavy/comfyui-rocm ; source https://github.com/HardAndHeavy/comfyui-rocm-docker (README.md, Dockerfile, docker/entrypoint.sh, docker/constraints.txt, versions.json, CHANGELOG.md, Makefile)
2. HardAndHeavy base images — https://github.com/HardAndHeavy/transformers-rocm-docker ; https://github.com/HardAndHeavy/llama-rocm-docker
3. axelnygard90/comfyui-rocm (README, tags; image history and layers) — https://hub.docker.com/r/axelnygard90/comfyui-rocm
4. qinzhen/comfyui-rocm — https://hub.docker.com/r/qinzhen/comfyui-rocm ; https://github.com/gexqin/ComfyUI-ROCm-Docker
5. SiLeader rocm-images — https://github.com/SiLeader/rocm-images
6. Aberen/comfyui-rocm — https://github.com/Aberen/comfyui-rocm
7. AMD images — https://hub.docker.com/r/rocm/pytorch/tags ; https://hub.docker.com/r/rocm/comfyui
8. yanwk ComfyUI-Docker — https://github.com/YanWenKun/ComfyUI-Docker (rocm/, rocm7/, base-rocm72-pt213/, issue #187)
9. PyTorch wheel index — https://download.pytorch.org/whl/
10. MrUhu/ComfyUI-ROCm — https://github.com/MrUhu/ComfyUI-ROCm ; corundex/comfyui-rocm — https://hub.docker.com/r/corundex/comfyui-rocm
11. Foundry81 write-up — https://foundry81.com/posts/comfyui-minisforum-n5pro/
12. genesis-scaffolding/comfyui-rocm — https://github.com/genesis-scaffolding/comfyui-rocm
13. ComfyUI releases and tags — https://github.com/Comfy-Org/ComfyUI/releases ; https://github.com/Comfy-Org/ComfyUI/tags
14. Docker Hub search API — https://hub.docker.com/v2/search/repositories/?query=comfyui%20rocm
