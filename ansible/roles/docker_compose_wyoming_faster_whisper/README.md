# docker_compose_wyoming_faster_whisper

Deploys wyoming-faster-whisper, serving speech-to-text over the Wyoming protocol on TCP 10300. Home
Assistant's Assist pipeline is the intended client. One of two images:

- **By default, [faster-whisper-cuda-docker](https://github.com/andyattebery/faster-whisper-cuda-docker),
  on CUDA.** It covers two architectures under one tag: linux/amd64 for a discrete NVIDIA GPU, and
  linux/arm64 for a Jetson Orin on JetPack 7.2+ (see *Two architectures, one tag*). `latest` was
  wyoming-faster-whisper 3.9.1, with CUDA 12.9.2 on amd64 and 13.2.1 on arm64, when the arm64 image
  was added; the tag floats, so check upstream rather than trusting that here.
- **Upstream's own `rhasspy/wyoming-whisper`, on the CPU,** with `wyoming_faster_whisper_image` and
  `wyoming_faster_whisper_nvidia: false`. On an RK1 it runs Parakeet through sherpa-onnx (see *On a
  CPU: the stock image*).

Speech-to-text only. Piper (TTS) and openwakeword are separate services and would be separate
roles.

## Status: Production

## Inputs

All optional — the role deploys a working service with nothing set.

- `wyoming_faster_whisper_image` — default `ghcr.io/andyattebery/faster-whisper-cuda-docker`, without
  its tag. `rhasspy/wyoming-whisper` is upstream's CPU image. A wrong name fails the pull.
- `wyoming_faster_whisper_image_tag` — default `latest`. For the CUDA image, `latest`, `3.9.1` (the
  wyoming-faster-whisper version) and `sha-<short>` cover both architectures, so Docker pulls the
  host's own. `3.9.1-cuda12.9.2` (amd64) and `3.9.1-cuda13.2.1` (arm64) are fully qualified, one
  architecture each: pin one on the wrong host and the pull fails with no matching manifest. The
  stock image's `latest` and `3.9.1` are amd64 + arm64 too.
- `wyoming_faster_whisper_model` — default `turbo`. Becomes `--model`. The backend downloads it into
  `/data` on first start; nothing pre-seeds it.
- `wyoming_faster_whisper_extra_params` — default empty. A **flat string** of extra arguments,
  appended after `--model`. See *`extra_params` is one string* below for what that costs and what
  it does not.
- `wyoming_faster_whisper_port` — default `10300`. Host side only. The container side is fixed;
  see below.
- `wyoming_faster_whisper_nvidia` — default `true`. Renders `runtime: nvidia`, and the device
  request below when that is also `true`. Set `false` for the CPU image.
  - Wrongly `true` on a host without the NVIDIA container toolkit: `up` fails on the unknown runtime.
  - Wrongly `false` with the CUDA image: the container starts without a GPU and fails at the first
    transcription [I].
- `wyoming_faster_whisper_gpu_device_request` — default `true`, read only when
  `wyoming_faster_whisper_nvidia` is `true`. Keeps a GPU device request in the compose file
  (`deploy.resources.reservations.devices`, the same as `--gpus`), next to `runtime: nvidia`. Set
  `false` on a Jetson; see *On a Jetson Orin*.
  - Wrongly `true` on a host where dockerd has no `nvidia` device driver: the container is
    created and never starts, with `could not select device driver "nvidia" with capabilities:
    [[gpu]]`.
  - Wrongly `false` on a discrete-GPU host: `runtime: nvidia` still injects the GPU from the
    image's `NVIDIA_VISIBLE_DEVICES=all` [I]. That isn't tested here, so keep the default there.
- `wyoming_faster_whisper_cpuset` — default empty, for no `cpuset:`. The CPUs the container may run
  on, as Compose's `cpuset` (`"4-7"`). It is rendered into the compose file, not the `.env`. A
  wrong set still works, slower; a CPU that doesn't exist fails `up`.

## Example

On an RTX A4000 shared with other stacks:

```yaml
- role: docker_compose_wyoming_faster_whisper
  vars:
    wyoming_faster_whisper_model: turbo
    wyoming_faster_whisper_extra_params: >-
      --compute-type int8_float16 --language en --beam-size 5 --vad-filter
  tags: whisper
```

On a Jetson Orin Nano. `float16` and no device request there, for the reasons in *On a Jetson
Orin*:

```yaml
- role: docker_compose_wyoming_faster_whisper
  vars:
    wyoming_faster_whisper_model: turbo
    wyoming_faster_whisper_extra_params: >-
      --compute-type float16 --language en --beam-size 5 --vad-filter
    wyoming_faster_whisper_gpu_device_request: false
  tags: whisper
```

On a Turing RK1's CPU: the stock image, with Parakeet through sherpa-onnx, on the RK3588's four
Cortex-A76 cores (see *On a CPU: the stock image*):

```yaml
- name: Deploy wyoming-faster-whisper (Parakeet on the CPU)
  tags: [whisper]
  ansible.builtin.import_role:
    name: docker_compose_wyoming_faster_whisper
  vars:
    wyoming_faster_whisper_image: rhasspy/wyoming-whisper
    wyoming_faster_whisper_image_tag: latest
    wyoming_faster_whisper_nvidia: false
    wyoming_faster_whisper_model: sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8
    wyoming_faster_whisper_extra_params: --stt-library sherpa --language en
    wyoming_faster_whisper_cpuset: "4-7"
```

## The image supplies some arguments

Neither image has a `CMD`, so a compose `command:` is **appended** to the entrypoint's own arguments,
not substituted.

- **The CUDA image's** entrypoint is `bash /run.sh`, which is:

  ```bash
  python3 -m wyoming_faster_whisper \
      --uri 'tcp://0.0.0.0:10300' \
      --data-dir /data \
      --device cuda \
      --download-dir /data "$@"
  ```

- **The stock image's** entrypoint is `bash docker_run.sh`. It passes `--uri 'tcp://0.0.0.0:10300'`,
  `--data-dir /data` and `--device cpu`, each dropped only if its `WYO_WHISPER_*` env var is set. Then
  `"$@"`. With no `--download-dir`, downloads go to the first data dir, `/data`.

Three things follow, for both:

- **The container-side port cannot be changed from this role.** `--uri` is hard-coded, which is
  why `wyoming_faster_whisper_port` only moves the host side of the mapping.
- **Never pass `--data-dir` in `extra_params`.** Upstream declares it `action="append"`, so a
  second one *adds* a directory rather than replacing the first.
- Re-passing an ordinary flag is fine — argparse takes the last one — so `--device cpu` in
  `extra_params` really does override the CUDA image's `--device cuda`.

## `extra_params` is one string, and Compose splits it

Compose interpolates `${WYOMING_FASTER_WHISPER_EXTRA_PARAMS}` into the `command:` line **first**
and splits the resulting string shlex-style **after**. That ordering is not documented, so it was
measured, and it is what `tests/test.yml` pins:

| `extra_params` | resulting argv after `--model turbo` |
| --- | --- |
| empty | *(nothing — no stray empty argument)* |
| `--compute-type int8_float16 --language en --beam-size 5 --vad-filter` | 7 separate arguments |
| `--initial-prompt "a b c" --vad-filter` | `--initial-prompt`, `a b c`, `--vad-filter` — quoted value stays **one** argument |

So a flat string loses nothing versus a list: quote any value containing spaces and it survives.

There is no shell anywhere in this path, so `$VAR` expansion, globbing and `&&` do not work.

## No ` # ` in `extra_params`

The value is written into the host's shared `.env` **unquoted**, and Docker's env-file parser
treats a space-preceded `#` as an inline comment and discards the rest of the line.
`--language en # note` reaches the container as `--language en`, silently.

`tests/test.yml` asserts this, so if Docker ever changes it the test fails and this section comes
out rather than quietly becoming false.

## Five host-global env names

`WYOMING_FASTER_WHISPER_IMAGE`, `_IMAGE_TAG`, `_MODEL`, `_EXTRA_PARAMS`, `_PORT`. The cpuset is not one of
them: it is rendered into the compose file directly, because an empty `cpuset:` would not parse.

There is one `.env` per host, shared by every stack in the compose directory, and it *accumulates*
— see `roles/docker_compose/README.md`. The prefix is what keeps these from colliding with the
other stacks on whichever host runs this one; see the calling playbook for what that is in
practice.

Worth knowing when debugging: an **unset** variable is a *warning* to Compose, not an error — it
substitutes a blank and carries on. Dropping one of these five names would blank it rather than
fail loudly.

## `/data` is root-owned on purpose

The role does **not** pre-create the bind source; Docker does, as root. That is correct here —
neither image sets a `USER`, so the container runs as root and downloads models into `/data` itself.

Do not add the `docker_compose_kohya_ss`-style `file:` task. It is wrong twice: `docker_compose_uid`
is a default of the `docker_compose` role and is undefined in this one, so its `| default('1000')`
would *guess* an owner that the rest of the stack does not use; and kohya_ss only needs a
user-owned directory because its container runs as `${PUID}`.

## Two architectures, one tag

This is about the default, CUDA image. Its repo builds two different images and publishes them under
the same tags:

| Arch | Dockerfile | CUDA | ctranslate2 | Runs on |
| --- | --- | --- | --- | --- |
| linux/amd64 | `docker/cuda/Dockerfile` | 12.9.2 | PyPI's CUDA wheel | a discrete NVIDIA GPU |
| linux/arm64 | `docker/cuda/Dockerfile.arm64` | 13.2.1 | compiled from source for sm_87 | a Jetson Orin on JetPack 7.2+ |

- **The arm64 image is compiled because it has to be.** ctranslate2's aarch64 wheels on PyPI carry
  no CUDA.
- **It is CUDA 13.2 because the Orin is on NVIDIA's SBSA toolkit only from 13.2.** JetPack 7.2 moved
  the Orin onto that driver, which is why an ordinary arm64 CUDA image runs there at all.
- **It is built for sm_87 only,** so it runs on no other arm64 GPU.
- The role does not care which arch it is on: the image name, the `command:` and `/data` are the
  same.

`ansible/files/jetson-01/docker-compose-home-assistant-wyoming.yml` is something else again: a
locally built JetPack 6 Tegra image for the old jetson-01 dev kit (`pull_policy: never`), in no
registry.

## Driver floor, and the CUDA version per arch

- **amd64:**
  - **Driver ≥ 570.124.06.** Stricter than the base image's own `NVIDIA_REQUIRE_CUDA` (≥ 535). An
    older driver starts the container fine and then fails at **inference** with
    `cudaErrorUnsupportedPtxVersion` — so a green `docker ps` proves nothing here.
  - **CUDA 12.x, not 13.** PyPI's ctranslate2 `dlopen`s `libcublas.so.12`; CUDA 13 images ship
    `.so.13`.
  - `nvidia_driver` and `nvidia_container_toolkit` run before this role.
- **arm64 (Jetson Orin):**
  - **JetPack 7.2 or newer, with a driver CUDA of at least the image's 13.2.** JetPack 7.2.x ships
    13.2. A runtime newer than the driver needs forward-compatibility libraries the image doesn't
    ship.
  - The driver is L4T's own. `nvidia_container_toolkit` runs before this role with
    `nvidia_container_toolkit_add_apt_source: false`; see that role's "On a Jetson".
- **Either way, a green `docker ps` doesn't prove CUDA works.** The image's healthcheck only asks
  the server to `describe` itself. A CUDA fault inside ctranslate2 surfaces at the first
  transcription.

## No Traefik

Wyoming is a raw TCP protocol, not HTTP, so Traefik cannot route it. The published port is the
only way in, and clients address the host directly.

## First start downloads the model

Both images ship their own `HEALTHCHECK`. It speaks Wyoming (`{"type":"describe"}` over the port)
rather than just probing the socket, with a start period to cover that download: `--start-period=10m`
on the CUDA image, `5m` on the stock one. Expect `starting`, not `unhealthy`, for the first few minutes.

A sherpa model (the stock image's Parakeet) comes from sherpa-onnx's GitHub releases,
`https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/<id>.tar.bz2`. It is extracted
into `/data/<id>`, and a directory already there counts as downloaded. Parakeet v2 int8 is 482 MB.

`--model turbo` resolves to `mobiuslabsgmbh/faster-whisper-large-v3-turbo`, which Hugging Face now
redirects (307) to `dropbox-dash/faster-whisper-large-v3-turbo` (seen 2026-11-22). The download is
unauthenticated: the container logs a HF Hub warning asking for an `HF_TOKEN`. It is only a rate
limit, and only on a cache miss, so nothing is wired in — but `hugging_face_access_token` exists in
`group_vars/all` if a future host ever hits it.

Once loaded, `turbo` at `int8_float16` sits at roughly 1.2 GB of VRAM.

## GPU contention

`count: all` whenever the device request is on — this role does not reserve a specific device, and
it does not get the card to itself. On a host also running image-generation, transcoding or embedding stacks, the
GPU is shared; check the calling playbook for the neighbours. Whisper `turbo` at `int8_float16` is
small, but "small" is not "free".

## On a Jetson Orin

- **`runtime: nvidia` alone, with `wyoming_faster_whisper_gpu_device_request: false`.**
  - The toolkit runs in CSV mode on Orin, and `runtime: nvidia` is NVIDIA's documented form there.
    The runtime injects the GPU from the image's `NVIDIA_VISIBLE_DEVICES=all`.
  - The device request is off because it failed on the first deploy (2026-11-22, Docker 29.10.0):
    `could not select device driver "nvidia" with capabilities: [[gpu]]`.
  - The cause is in Docker itself. `RegisterGPUDeviceDrivers` runs once, at daemon start
    (`daemon/command/daemon.go:293` @docker-v29.10.0). It registers the `nvidia` driver only if
    `nvidia-cdi-hook` or `nvidia-container-runtime-hook` is on PATH at that moment
    (`daemon/devices_nvidia_linux.go:38-79`). `geerlingguy.docker` starts dockerd before the toolkit
    installs those hooks, and `nvidia_container_toolkit` only reloads it.
  - Even after a restart, the device request would go through the toolkit's CDI hook first. That
    path depends on the CDI spec `nvidia-cdi-refresh` writes at boot, which raced and failed on 11
    of 20 boots in one R39.2 report (NVIDIA forum 377209). `runtime: nvidia` alone avoids both.
- **The arm64 image ships without CUDA forward-compatibility libraries.**
  - With them, JetPack 7.2.1's toolkit (1.19.1-1) fails every container start. Its `nvidia-cdi-hook
    enable-cuda-compat` panics parsing the compat libcuda: `slice bounds out of range [:73] with
    capacity 71` (second deploy, 2026-11-22).
  - The image repo's `Dockerfile.arm64` says why removing them is safe. A different arm64 CUDA image
    run here under `runtime: nvidia` can hit the same panic.
- **The GPU's memory is the system's memory.** The Orin Nano's 8 GB is shared with the OS.
  - Turing Pi measured turbo on this module at 2.98–3.72 GiB process RSS at `float16`, and
    2.61–2.76 GiB at `int8_float16`.
  - JetPack's release notes (issue 5699079): "If excessively large CUDA memory allocation is
    attempted, the device might reboot". NVIDIA's mitigation is a higher OOM score for CUDA
    processes, not a container memory limit. A cgroup limit may not even cap CUDA allocations [I].
- **`float16`, not `int8_float16`, on the Orin.** Turing Pi's medians per clip on an Orin Nano at
  25 W were 1.74 s against 1.96 s, so `int8_float16` is slower there, for about 0.7 GiB less.
  - Source: turingpi.com/whisper-vs-parakeet-jetson-orin-nano-benchmarks, 2026-10-26.
  - Switch to `int8_float16` only if memory runs short.
- **Data:** the calling playbook points `docker_compose_dst_data_directory_path` at the data disk's
  pool (`data_disk_offload_mount_path`), so the model cache lands on the NVMe rather than the
  microSD card.

## On a CPU: the stock image

`rhasspy/wyoming-whisper` is wyoming-faster-whisper's own image. It is CPU-only, amd64 + arm64, with
the `zeroconf`, `transformers`, `sherpa`, `onnx-asr`, `qwen3-asr` and `hass` extras installed (its
`Dockerfile`).

- **Name the library and the model.** With `--language en` and no `--model`, its `auto` mode picks
  Parakeet TDT 0.6B v2 int8 through sherpa-onnx on the CPU. But `--model` alone, without
  `--stt-library sherpa`, resolves to faster-whisper (`models.py`). So the RK1 passes both, and an image
  update can't change the model unseen.
- **Parakeet v2 is English-only.** The multilingual v3 is `sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8`.
- **The cpuset puts it on the fast cores.**
  - The RK3588 has four Cortex-A55 cores (0-3) and four Cortex-A76 (4-7).
  - `--cpu-threads` defaults to 4, and `"4-7"` keeps those threads on the A76s.
  - sherpa-onnx's own RK3588 figures for this model are on the A76s, at a real-time factor of 0.220
    on 1 thread down to 0.088 on 4 (its NeMo transducer models page).
- **No VAD.** `--vad-filter` is faster-whisper only; sherpa transcribes the whole clip.
- **Memory:** about 1.1 GiB resident once loaded. It uses the CPU only while transcribing.
- `--hass-token` and `--zeroconf` load here, because the extras are installed. But `--hass-token`'s
  entity-name biasing is a prompt, and the sherpa backend ignores the prompt (`sherpa_handler.py`
  `transcribe()` uses none of its arguments, v3.9.1). So it does nothing for Parakeet; only
  faster-whisper, transformers and qwen3-asr read it.

## Not usable through `extra_params`

On the CUDA image, `--hass-token` (Home Assistant entity-name biasing) needs the `hass` extra; that
image installs the bare sdist, so passing it raises `ImportError`. Same for `--zeroconf`. The role
does not block them.
