# Orin GPU monitoring on L4T R39.2

Researched 2026-11-22. **[I]** marks inference; **U** means unverified. Nothing was installed. One `tegrastats` sample was read on the node, as a non-root user; everything else is from source, docs and issue trackers, at these versions: jetson-stats 7.3.0, tegratop v0.2.2, Beszel v0.21.2, tegra-exporter 260724 (`main` at 2026-11-09), node_exporter 1.12.1.

The node is `turingpi-jetson-01`: an Orin Nano 8 GB on L4T R39.2.x (JetPack 7.2.x) and Ubuntu 24.04, running wyoming-faster-whisper in Docker under `runtime: nvidia`. The question is what shows its GPU load, its GPU memory and each process's GPU use.

## Bottom line

- **NVML reports nothing on this Orin, so every NVML tool is blank.** The data is in nvgpu's sysfs, nvmap and `tegrastats`. jetson-stats' source says so: JetPack 7.x Orin's "nvgpu sysfs interface is fully present even though NVML reports almost nothing (NVMLError_NotSupported for load, clocks, memory, processes)" (`jtop/core/gpu.py:547-550`). The blank tools are nvtop, `nvidia-smi` and `dcgm-exporter`.
- **Per-process GPU memory: only jtop has it.** It reads nvmap's debugfs table, which needs root, through its root `jtop.service`. On the node it lists whisper's `python3` at 2,217,540 kB.
- **GPU load over time: the Beszel agent already on the node should be charting it.** On a Jetson the agent always uses `tegrastats`, and its pattern matches what R39.2 prints. Whether the sandboxed agent runs it here is U.
- **The Orin's GPU memory is shared RAM.**
  - The GPU's share is the total of nvmap's per-process table, which jtop shows as "Shared". R39.2's `/proc/meminfo` has no `NvMapMemUsed`.
  - Beszel's "GPU memory" is the whole system's RAM.
  - node_exporter exports no GPU or nvmap figure.
- **For Grafana: tegra-exporter,** the one `tegrastats` exporter written for R39's line format. It exports load, per-GPC clocks, temperatures and power, but no GPU memory and no processes. The jtop-based exporters were tested on JetPack 6 and older.
- **tegratop** reads the same load file as jtop. It shows no GPU memory and no processes, and its last release predates JetPack 7.2.

## What each tool shows

| Tool | GPU load | GPU memory | Per-process GPU memory | Runs as, installed by | Evidence on R39.2 |
|---|---|---|---|---|---|
| nvtop 3.4.0 | no | no | no | — | NVML only, which is N/A here |
| `nvidia-smi` (driver 595.113) | N/A | N/A | N/A | ships with L4T | read on the node |
| `tegrastats` | `GR3D_FREQ` % | system RAM only | no | any user; GPC clocks and EMC need root | read on the node |
| **jtop** (jetson-stats 7.3.0) | nvgpu sysfs | the nvmap table's total ("Shared") | nvmap debugfs | root `jtop.service`; this repo's `jetson_stats` role | read on the node |
| tegratop v0.2.2 | nvgpu sysfs [I] | no | no | one binary; `sudo` for full stats | released 2025-12-14; U |
| **Beszel agent** v0.21.2 (deployed) | `GR3D_FREQ` % | system RAM | no | user `beszel`, from `configure_server` | parser matches the sample; running U |
| **tegra-exporter** 260724 | `GR3D_FREQ` %, per-GPC clocks | system RAM | no | root (chroot) in Docker, or a binary; `:8888` | explicit L4T 39+ cases |
| jtop-based exporters | through jtop | system RAM (pgodlews) | no | need `jtop.service`; `:9101`, `:9100` | tested on JetPack 6 and older |
| node_exporter 1.12.1 (deployed) | no | no | no | `configure_server` | fixed meminfo fields |

## NVML: why nvtop and `nvidia-smi` are blank

- nvtop reads NVIDIA GPUs only through NVML (`src/extract_gpuinfo_nvidia.c`) and has no Tegra backend. Issues #225 (Orin NX, JetPack 5.1) and #150 (AGX Xavier) reported "No GPU to monitor" and were closed without a fix. Its latest release is 3.4.0, 2026-11-08.
- On the node, 2026-11-22 (driver 595.113, CUDA 13.2): `nvidia-smi --query-compute-apps` returns `[N/A]` for pid, name and memory, and FB memory is `N/A`. [kubernetes-on-vendor-os.md](kubernetes-on-vendor-os.md) found utilization, memory, clocks and power NotSupported on JetPack 7.2.1.
- That is why jetson-stats reads sysfs on every board except Thor (`gpu.py:547-550`).
- Netdata's review rejected `nvidia-smi`'s other modes too: "`soc` is unrecognized and root `dmon` reports an unsupported device" ([netdata#24165](https://github.com/netdata/netdata/issues/24165)).
- **`nvidia-smi pmon -c 1` never returns here.** A 15 s probe on the node, 2026-11-22, printed nothing, and `timeout` ended it (rc 124). Five instances started over ssh the day before were still sleeping 18–20 h later, in `hrtimer_nanosleep`, each holding an nvmap handle. Run it only under `timeout`.

## `tegrastats` on R39.2

- **The node's sample** was taken non-root on 2026-11-22 at 10:54, and cut at 200 characters:

  `RAM 6944/7482MB (lfb 5x1MB) SWAP 242/8192MB (cached 48MB) CPU [2%@729,0%@729,…] GR3D_FREQ 0% soc0@53.562C/53.562C cpu@53.125C/53.125C tj@54.156C/54.156C …`
- **What changed in R39:**
  - Temperatures read `name@current/max`, and power reads `current/average/max` (tegra-exporter, `stats/parse.go:192`, `:207`).
  - GPU load reads `X%`, or `X%@[f,f,…]` with one clock per GPC (`parse.go:536`). The node printed `X%` with no clock.
  - Run as root, `tegrastats` prints the GPC clocks and EMC; run as non-root, it omits them (netdata#24165).
- **What it doesn't show:** no per-process data, and its `RAM` is the whole system's.
- **Never run `tegrastats --stop`:** it stops every running instance (netdata#24165), Beszel's collector included [I].

## jtop (jetson-stats 7.3.0)

- **Releases since JetPack 7.2.** Versions follow JetPack from 7.0.0.
  - **7.2.0** (14 Jul): "Fix static GPU controls on JetPack 7.2 for Orin".
  - **7.2.1** (9 Aug): "Fix GPU usage stuck at 0 on JetPack 7.x Orin (early-boot NVML latch)" and "parse GR3D_FREQ utilization+array form on JetPack 7 Orin".
  - **7.2.2** (1 Oct): introduced [#917](https://github.com/rbonghi/jetson_stats/issues/917), an Orin VIC entry missing its `online` and `cur` keys. It breaks programs that read jtop's data, such as Isaac ROS's stats node, not jtop's own screen.
  - **7.3.0** (14 Nov): fixes #917 (#918). It also carries [PR #944](https://github.com/rbonghi/jetson_stats/pull/944), "Fixes for JetPack 7.2 (L4T R39) on Jetson Orin Nano".
    - Tested on an Orin Nano Super dev kit: JetPack 7.2.1 / L4T 39.2.1, kernel 6.8.12-1021-tegra.
    - Fixes fan control, the engine list, LFB and the MAXN display.
  - L4T 39.2.0–39.2.2 map to JetPack 7.2 (`jtop/core/jetson_variables.py:48-50`).
  - The June forum reports predate 7.2.1: "Jetpack NOT DETECTED", and `jtop.service` and the GPU tab crashing on JetPack 7.2.
- **GPU load:** nvgpu's `device/load` under `/sys/class/devfreq`, divided by 10 (`gpu.py:154-157`). The GPU is found by its device-tree name (`find_igpu`, `gpu.py:177`).
  - If `jtop.service` starts before nvgpu's devfreq node exists, it uses NVML meanwhile and re-probes sysfs on every read (`gpu.py:556`). That is 7.2.1's fix [I].
- **GPU memory:** `NvMapMemUsed` from `/proc/meminfo`, shown as "Shared" (`jtop/core/memory.py:449-451`). R39.2 has no such field, so "Shared" falls back to the per-process table's total (`memory.py:451-454`, fed by `service.py:880-883`).
- **Per-process GPU memory:** nvmap's `/sys/kernel/debug/nvmap/iovmm/maps`, used when the file exists (`jtop/core/processes.py:81-82`, `:157-158`).
  - Each row has the PID, user, CPU, RSS, GPU memory and process name.
  - debugfs needs root, which `jtop.service` has. On the node, whisper's Python process appears under its host PID.
- **Install** (README at 7.3.0). The README lists no apt package.
  - On Ubuntu 24.04: `sudo pip3 install --break-system-packages -U jetson-stats`.
  - Or the uv-based `install_jtop_torun_without_sudo.sh`, piped from GitHub, and upgraded by `upgrade-jtop.sh` the same way. The script also creates a `jtop` group (`scripts/install_jtop_torun_without_sudo.sh:43`).
  - pip writes `/etc/systemd/system/jtop.service` (`setup.py:95-96`), and the script writes its own unit (`:92-107`). Neither unit has a `User=`, so the service runs as root. `jtop` installs the unit itself if it is missing, but only as root outside a virtualenv (`jtop/__main__.py:92-96`).
  - This repo's `jetson_stats` role installs it into a root-owned venv in `/opt`, updated through topgrade (`ansible/roles/jetson_stats/README.md`).

## tegratop v0.2.2

- **One Rust binary,** from a GitHub release, crates.io or the AUR, with no service. Its last release is 2025-12-14, before JetPack 7.2, and nothing found reports it on R39 (U).
- **GPU load and clock:** it takes the first `/sys/class/devfreq` entry whose name contains `gv11b`, `gp10b`, `ga10b` or `gpu` (`src/gpu.rs:29`). It reads that entry's `device/load` divided by 10 (`:41`), and its `cur_freq` and `max_freq` (`:88`, `:98`).
  - That is the file jtop reads, so load should work on R39 [I].
  - A missing file is logged, not fatal (`gpu.rs:139-148`).
- **No GPU memory.** Its memory panel reads `/proc/meminfo` (`src/memory.rs:75`), with no nvmap field, and reads the EMC clock from debugfs (`memory.rs:40-46`).
- **No processes.** Its README: "run `tegratop` with sudo to get full the stats" (`README.md:52`).

## Beszel (already on the node)

- **The node's agent** is the binary from `beszel_agent`, installed by `configure_server` (`ansible/roles/configure_server/tasks/standard.yaml:55`).
  - A daily timer runs `beszel-agent update`, so it follows the latest release, v0.21.2 on 2026-11-22 [I].
  - It runs as `beszel`, sandboxed (`ansible/roles/beszel_agent/templates/beszel-agent.service.j2`).
- **Collector:** with `tegrastats` on the PATH (`agent/gpu.go:541`), "Jetson devices should always use tegrastats (ignore GPU_COLLECTOR)" (`:863`). It samples every 3.7 s (`:865`), and `SKIP_GPU=true` turns it off (`:855`).
  - The docs: "The binary agent should work automatically using `tegrastats`" ([beszel.dev/guide/gpu](https://beszel.dev/guide/gpu)).
- **What it charts** (`getJetsonParser`, `gpu.go:263-270`):
  - **Usage:** `GR3D_FREQ (\d+)%`, which matches both R39 forms.
  - **Memory:** `RAM (\d+)/(\d+)MB`, the whole system's RAM.
  - **Temperature:** the first `tj@` or `GPU@`. On the sample that's `tj@54.156C`, the hottest zone.
  - **Power:** `GPU_SOC` or `CPU_GPU_CV`, else `VDD_SYS_GPU`.
    - On an Orin Nano that's the CPU, GPU and CV rail together: "Orin Nano / NX do not have GPU specific power monitor" (`:268`).
    - Whether this node prints that rail is U: the sample was cut before it.
- **U: whether the agent runs `tegrastats` here.** The sample shows a non-root user gets `GR3D_FREQ`. The unit's sandbox (`ProtectSystem=strict`, `NoNewPrivileges=yes`) is untested against it.
- **No per-process data.**

## Prometheus

- **node_exporter is already scraped** (`ansible/files/prometheus/prometheus.yml:26`). It's 1.12.1, the default of prometheus.prometheus 0.30.2; the repo pins `>=0.30.1,<0.31.0`.
  - Its meminfo collector maps a fixed set of `procfs.Meminfo` fields (`collector/meminfo_linux.go`), so `NvMapMemUsed` isn't exported.
  - It has no GPU collector.
- **[tegra-exporter](https://github.com/lesomnus/tegra-exporter)** (lesomnus, Apache-2.0; tag 260724, `main` at 2026-11-09):
  - **Metrics:** it runs `tegrastats` and exports 31 gauges through OpenTelemetry, served for Prometheus on `:8888`. They cover RAM, swap, CPU, GR3D utilization with each GPC's clock, EMC, the engines, temperatures, and current and average power per rail.
  - **R39:** its parser has the L4T 39+ cases (`stats/parse.go:192`, `:207`, `:536`). Its fixtures are AGX Orin and Thor lines from May to July 2026 (`stats/parse_test.go:42-397`); none is an Orin Nano.
  - **Deploy:** in Docker, `ghcr.io/lesomnus/tegra-exporter:<tag>` with `-v /:/hostfs:ro`. It runs the host's `tegrastats` chrooted, which needs root and `CAP_SYS_CHROOT`. Or as an arm64 release binary.
  - **Not covered:** no GPU memory beyond RAM, and no processes.
- **jtop-based exporters** need `jtop.service`:
  - [pgodlews/jetson-orin-exporter](https://github.com/pgodlews/jetson-orin-exporter): MIT, `:9101`, with its user in the `jtop` group. Tested on JetPack 6.2.3 / L4T 36.5.2 and 4.6.6. Netdata's review: its "GPU memory" is system RAM.
  - [laminair/jetson_stats_node_exporter](https://github.com/laminair/jetson_stats_node_exporter): `:9100`, node_exporter's port; JetPack 6.0.
- **Older `tegrastats` parsers:**
  - [GDWR/jetson_exporter](https://codeberg.org/GDWR/jetson_exporter), last commits 2024-02: "GPU parsing misses modern frequency arrays and frequency-only forms" (netdata#24165).
  - waggle-sensor/jetson-exporter.
  - Ektimo's 2019 exporter and its lipovsek fork.
- **Netdata** is building a native Jetson collector ([netdata#24165](https://github.com/netdata/netdata/issues/24165), open since 2026-10-06). The issue shows no release carrying it.

## Open

- **Is Beszel charting the GPU?** The hub's page for the node shows it. On the node, `ps -o user=,args= -C tegrastats` should print `beszel tegrastats --interval 3700`.

Answered on the node, 2026-11-22, with jtop 7.3.0 installed by the `jetson_stats` role:
- **R39.2 has nvmap's per-process table.** jtop listed whisper's `python3` at 2,217,540 kB of GPU memory.
- **R39.2's `/proc/meminfo` has no `NvMapMemUsed`.** jtop's "Shared" then falls back to the table's total: 2,217,540 kB, the same figure.
