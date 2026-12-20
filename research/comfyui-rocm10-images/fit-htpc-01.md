# Fitting a ROCm 10 image into htpc-01's ComfyUI unit

Researched 2026-12-01. **[I]** marks inference.
- Facts about htpc-01 come from this repo's files, named inline, and from the user's answers on
  2026-12-01. Nothing was read from the host.
- Image facts come from [candidates.md](candidates.md), and A–D are the options there.

## The current unit

- **The unit:** `ansible/files/htpc-01/comfyui/comfyui.container`, deployed rootful by the
  `podman_quadlet` role from `ansible/playbook-htpc-01.yaml`.
  - **Image:** `docker.io/yanwk/comfyui-boot:rocm7` with `AutoUpdate=registry`. pqup pulls
    updates under a sleep hold.
  - **Devices:** `/dev/kfd` and `/dev/dri`, with `SecurityLabelDisable=true`.
  - **Environment:** `HSA_OVERRIDE_GFX_VERSION=12.0.1`, `HSA_ENABLE_SDMA=0`,
    `HIP_VISIBLE_DEVICES=0`, `CLI_ARGS="--use-sage-attention --fp16-vae"`.
  - **Network:** `PublishPort=127.0.0.1:8188:8188` and `Network=caddy.network`.
- **Volumes.** Host paths are under `/run/media/system/data/comfyui/`, except output: that is
  the nas-01 CIFS mount `/run/media/system/nas_01_ai_images`, whose uid is pinned to
  `ansible_user`.

  | Host | Container |
  | --- | --- |
  | `user-scripts` | `/root/user-scripts` |
  | `models` | `/root/ComfyUI/models` |
  | `/run/media/system/nas_01_ai_images` | `/root/ComfyUI/output` |
  | `custom_nodes` | `/root/ComfyUI/custom_nodes` |
  | `input` | `/root/ComfyUI/input` |
  | `user` | `/root/ComfyUI/user` |

  The role chowns every source to `ansible_user`.
- **Stop path.**
  - yanwk's entrypoint runs `python3 ./ComfyUI/main.py --listen --port 8188 ${CLI_ARGS}` as a
    child of bash, without `exec`.
  - SIGTERM never reaches Python, so podman SIGKILLs it after `StopTimeout=10`.
  - `SuccessExitStatus=137` marks that as success. The unit's comment block documents this, and
    notes that `RunInit=true` wouldn't help with this entrypoint.
- **Boot policy.** There is no `[Install]`. `gpu-mode` owns start and stop, handing the 16 GB
  card between ComfyUI, llama-swap, the Tdarr node, the sweep agent and gaming. Each switch
  recreates the container.
- **On every start, yanwk's entrypoint:**
  - Copies the bundled ComfyUI into `/root`.
    - `/root` is an image `VOLUME`. Per the playbook's comment, `main.py` is gone after each
      recreate.
    - The copy is `cp --archive --update=none`, so the bundle's 17 custom nodes land in the
      host's `custom_nodes` without overwriting what is there [I].
  - Sources `pre-start.sh`.
    - It runs `pip install sageattention rotary-embedding-torch` into the image's `/opt/venv`,
      which is lost on the next recreate.
    - Then a `sed` deletes `preferred_blas_library` lines from `main.py`. ComfyUI v0.46.0's
      `main.py` has none, so the `sed` does nothing.
  - So anything else the Manager installs is gone after each `gpu-mode` switch. The user needs
    those installs kept (2026-12-01).
- **The Manager config.** yanwk's bundle writes `user/__manager/config.ini` with `use_uv = False`,
  `security_level = weak` and `downgrade_blacklist = torch, torchvision, torchaudio`. That file is
  in the host's `user` dir [I].
- **What depends on the unit's shape:**
  - `gpu-mode.sh` (`COMFY_UNIT=comfyui.service`);
  - `sleep-inhibitor.d/comfyui.sh`, which reads `http://127.0.0.1:8188/queue`;
  - the Caddy site whose upstream is `comfyui:8188`, which also makes ComfyUI reachable from
    the LAN.

  A replacement keeps the container name, the port and the network.

## What changes, per option

| | D: yanwk `rocm7` (now) | B: hardandheavy 3.1.0 | A: axelnygard90 `persistent-venv` | C: own build |
| --- | --- | --- | --- | --- |
| ROCm / torch / Python | 7.2.4 / 2.9.1 / 3.12 | 10.2.0 / 2.15.0 / 3.14 | 10.2.0 / 2.15.0 / 3.14 | 10.2.0 / 2.15.0 / 3.12 |
| ComfyUI | newest tag | v0.47.0 by commit | master snapshot | chosen |
| Dirs | `/root/ComfyUI/{models,output,input,custom_nodes,user}` | `/data/{same, temp, previews, .venv, huggingface}` | `/comfyui/{same}` plus `/opt/venv`, `/root/.cache`, `/root/.config` | chosen |
| Manager installs survive a recreate | no | yes, always (`/data/.venv`) | yes, with a volume on `/opt/venv` and `COMFYUI_PERSISTENT_VENV=1` | to be built |
| torch protected from node installs | the Manager's `downgrade_blacklist` only [I] | `PIP_CONSTRAINT` | `PIP_CONSTRAINT` | to be built |
| Manager installs via Caddy | legacy node, `security_level = weak` | entrypoint writes `network_mode = personal_cloud` | needs `network_mode = personal_cloud` in the config [I] | chosen |
| Runtime user | root | `PUID`/`PGID` (set to `ansible_user`) | root | chosen |
| PID 1 and SIGTERM | bash; SIGKILL after 10 s | tini, built in | `exec` to python; needs `RunInit=true` | chosen |
| Flags | `CLI_ARGS`, appended | `COMFYUI_LAUNCH_ARGS`, appended (listen, port, base dir and Manager are set) | `COMFYUI_ARGS`, replaces the defaults | chosen |
| Updates | rolling `rocm7` + `AutoUpdate` | version tags, bumped by hand | dated tag or digest, bumped by hand | own CI |
| Compressed size | 14.0 GB | 22.7 GB | 13.8 GB | 12.5 GB base plus additions |

ComfyUI asks the packaged Manager, for each custom-node folder, whether to skip it
(`comfyui_manager.should_be_disabled`, in v0.46.0's `main.py` and `nodes.py`). That is the hook
for the legacy Manager folder left in `custom_nodes` [I: the rule itself wasn't read].

## B on htpc-01

- **The `/data` layout.** B wants one base dir. htpc-01's dirs can map in two ways:
  - **One bind per subdirectory:** `models`, `custom_nodes`, `input`, `user`, the share as
    `output`, plus new host dirs for `.venv`, `temp`, `previews` and `huggingface`.
  - **The host's `comfyui` dir as `/data`, with the share bound over `/data/output`.**

  Either way, the new dirs belong on the data disk next to the others.
- **Ownership.**
  - With `PUID`/`PGID` set to `ansible_user`'s ids, B's chowns agree with what `podman_quadlet`
    sets, and with the share's pinned uid.
  - At the default 10001 they would fight the role on every run.
- **The per-start walk.**
  - As root, every start runs `chown -R` over `/data/output`, which here is the nas-01 share,
    and over `custom_nodes`, `.venv` and `user`. The recursive chowns ignore errors.
  - On the share every file costs a network round trip, and each `gpu-mode` switch is a start
    [I: unmeasured].
  - **Way around it:**
    - Mount the share outside `/data`, say `/mnt/output`.
    - Pass `--output-directory /mnt/output` in `COMFYUI_LAUNCH_ARGS`.
    - `/data/output` then stays a small local dir. B's README forbids only `--base-directory`,
      `--listen` and `--port` there. ComfyUI v0.47.0's help for `--output-directory`: "Set the
      ComfyUI output directory. Overrides --base-directory."
- **Manager reach.**
  - B's README says the packaged Manager refuses installs on a non-loopback listener unless
    `network_mode = personal_cloud`, and B writes that on every start.
  - On htpc-01, Caddy makes ComfyUI LAN-reachable. Keeping `personal_cloud` keeps Manager
    installs working from the LAN, as today.
  - The migrated `config.ini` would still carry yanwk's `security_level = weak`, which B's README
    calls wider than installs need [I].
- **Stop.** tini forwards SIGTERM. The entrypoint `exec`s `setpriv`, which `exec`s python, so
  python is tini's child.

## Flags and environment

- **`HSA_OVERRIDE_GFX_VERSION=12.0.1`** names gfx1201, the card's own target, so it changes
  nothing [I].
- **`HSA_ENABLE_SDMA=0` and `HIP_VISIBLE_DEVICES=0`** carry over as they are: they are the
  working configuration.
  - htpc-01 also has a Cezanne iGPU (`1002:1638`, card0; tasks/2026-09-10-gpu-mode-reads-igpu.md).
  - ComfyUI logs `AMD arch:` at start, and on the new image that line has to read gfx1201.
- **SageAttention.**
  - It fails today for some nodes and models (user, 2026-12-01), and those workloads already
    fall back to PyTorch attention.
  - On B it can go into the overlay with the Manager or `pip`, where it persists, and
    `--use-sage-attention` goes into `COMFYUI_LAUNCH_ARGS`.
  - Whether Triton 3.9 compiles the failing kernel is what the trial finds out.
  - Without the flag, ComfyUI on gfx1201 uses SDPA.
- **`--fp16-vae`** carries over as a launch arg. A's defaults (`--bf16-vae --bf16-unet`) measured
  1.32× faster on SDXL than a conservative set. That set changes more than the VAE dtype, so this
  is a measurement to make.
- **`pre-start.sh`** has no equivalent on B or A, and doesn't need one. Its `sed` does nothing,
  and its two packages become one-time installs into the persistent venv.
- **`HSA_TOOLS_DISABLE_REGISTER=1`** belongs in the unit only if a core spins at idle after a
  generation on ROCm 10 ([rocm10-on-gfx1201.md](rocm10-on-gfx1201.md)).

## The stop path

- **Today,** every `gpu-mode` switch away from ComfyUI waits out `StopTimeout=10`, then SIGKILLs
  python and loses any generation in flight.
- **With an init in front of python** (B's tini, or A with `RunInit=true`), SIGTERM reaches
  python, so the stop doesn't wait out the timeout [I].
  - The unit's stop comment block and `SuccessExitStatus=137` describe yanwk's entrypoint, and
    need re-deriving for the new image.
  - What status a SIGTERM-ended ComfyUI leaves wasn't checked.
- **A's maintainer claims** that a SIGKILL mid-work can wedge RDNA4's MES. That is unverified,
  and no such event is recorded for htpc-01.

## Caches

ComfyUI turns MIOpen off on this card by default, so no MIOpen kernel database is in play.
- **B** keeps Hugging Face downloads in `/data/huggingface` (`HF_HOME`). The Manager's cache under
  `HOME`, `/home/comfyui`, is not on the volume, so it resets on every recreate [I].
- **A** documents `/root/.cache` and `/root/.config` volumes for the same purposes.

## Updates and trust

- **B.**
  - B publishes a version tag and `latest` per release. Releases are pinned and tested before
    they are published.
  - 3.0.0 changed the volume contract, so `AutoUpdate` on `latest` could break the unit
    unattended. A version tag, bumped after reading the CHANGELOG, avoids that at the cost of
    manual bumps.
- **A.**
  - Its rolling tags rebuild weekly from ComfyUI master with the newest packages, and can switch
    to a nightly torch, which the `torch.spec` label shows.
  - An unknown single maintainer with no public source, plus auto-update, means any push runs on
    htpc-01 as root with `/dev/kfd` and `/dev/dri`. Only a digest or dated tag contains that.
- **C** updates as often as its CI runs. `tdarr-node-mesa-fresh` is the existing pattern.

## Measuring a trial

A trial goes through the unit like any other image change (AGENTS.md: nothing ad-hoc on a
managed host). What it measures:

- **Speed.** `ansible/files/htpc-01/comfyui/benchmark-sdxl.json` is SDXL base 1.0, 1024×1024,
  20 steps, euler/normal, cfg 7, seed 42, which is the first row of A's published benchmark. Run
  it:
  - on the current unit as deployed;
  - on B with `--fp16-vae` and no Sage;
  - on B with sageattention installed in the overlay and `--use-sage-attention`.

  For each, record it/s, whether the log shows a Sage fallback, and look at the image.
- **Start time:** from start until ComfyUI answers on `/queue`, with the share inside `/data`
  and outside it.
- **The first-start log:** `AMD arch: gfx1201`, the `ROCm version` line, the torch version, and
  no `IMPORT FAILED` for nodes in use.
- **Persistence:** install a node with the Manager, run a `gpu-mode` round trip, and check that
  it still loads.
- **Idle CPU after the run:** the ComfyUI process's per-thread CPU on B. The current image
  doesn't spin (user, 2026-12-01).
