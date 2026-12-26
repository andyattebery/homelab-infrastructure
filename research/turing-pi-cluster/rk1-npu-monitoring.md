# RK1 NPU monitoring on vendor kernel 6.1.172

Researched 2026-11-22. **[I]** marks inference; **U** means unverified.

- **Method:**
  - **Read-only checks ran on `turingpi-rk1-02`,** on 2026-11-22, as the login user with `sudo`, while the Immich ML container was idle.
  - **`turingpi-rk1-01` was read only to check the collector,** on the same day. It runs the same kernel build ([../../turingpi/nodes.md](../../turingpi/nodes.md)).
  - **Everything else is source, release pages and docs,** read through WebFetch at the versions named. The nodes' boot logs from 2026-11-20 and 2026-11-22 come from the gitignored `tasks/2026-11-20-rk1-armbian-v26.11-apt-updates/`.
  - Nothing was cloned, so source is cited by file and function, not by line.
- **Versions:** nvtop 3.4.0 (3.2.0 for Ubuntu's package), rkmon v0.4.0, rknpu 0.9.8 in armbian/linux-rockchip `rk-6.1-rkr7.2`, running as kernel `6.1.172-vendor-rk35xx`.

The nodes are `turingpi-rk1-01` and `turingpi-rk1-02`, running Immich's machine learning on the NPU:
- **OS:** Armbian minimal on Ubuntu 26.04, with Rockchip's vendor kernel.
- **NPU driver:** the boot logs show `Initialized rknpu 0.9.8 20240828 for fdab0000.npu on minor 1`.
- **GPU driver:** Mali kbase, at DDK `g29p1-11eac0`.

The question is what shows the NPU's load, its memory and each process's use of it.

## Bottom line

- **Pick: rkmon v0.4.0, under `sudo`, for a live view.**
  - It is installed on both RK1s by `ansible/playbook-turingpi-rk1.yaml` (`--tags rkmon`).
  - For the one check the backlog asks for, `watch -n1 sudo cat /sys/kernel/debug/rknpu/load` during a job gives the same per-core numbers ("Which to use").
- **NPU load comes from one root-only file, `/sys/kernel/debug/rknpu/load`.**
  - On rk1-02, with the NPU idle, it read `NPU load:  Core0:  0%, Core1:  0%, Core2:  0%,`.
  - `/sys/kernel/debug` is mode 700, owned by root.
  - nvtop, rkmon and rktop read this file, and sbctop reads rknpu's debugfs too.
- **The no-root figure is stale.** The NPU's devfreq `load` read `100@1000000000Hz`, 100% at 1 GHz, while debugfs read 0% on every core.
  - rkmon's combined figure without root comes from that file.
  - So rkmon needs `sudo` too.
- **nvtop: from 3.3.0, which apt doesn't have.**
  - Ubuntu 26.04 ships nvtop 3.2.0-2. The Rockchip NPU backend arrived in 3.3.0 (2026-01-16).
  - 3.4.0 (2026-11-08) is the first release with an aarch64 AppImage.
  - **What it shows:** one load figure, the average of the three cores, plus the NPU's clock and temperature.
    - The average can't show whether Immich's three contexts keep all three cores busy.
  - **What it doesn't:**
    - Its "memory" for the NPU is the whole system's RAM.
    - It lists no processes.
    - It has no kbase backend, so it doesn't show the GPU.
- **Per-core load: rkmon v0.4.0 under `sudo`,** one arm64 binary.
  - It also shows the GPU, on the `fb000000.gpu` path v0.4.0 added, which the node has. It shows DDR, VPU, RGA, temperatures and CMA as well.
  - As root it isn't read-only ("rkmon v0.4.0", below).
    - It turns on the video driver's load accounting, which has no effect here because no service uses the VPU.
    - Its `p` key pins the governors at `performance`. Only a second `p` or a clean quit undoes that, and an ssh drop leaves them pinned until reboot.
  - rktop and sbctop also show per-core load.
- **NPU memory: no tool shows it, because the driver doesn't count it.**
  - rknpu 0.9.8 has no fdinfo, no debugfs or sysfs entry for its buffers, and no byte counter in its GEM code.
  - Its only memory readouts are for the NPU's on-chip SRAM, which this kernel builds without.
  - Its buffers are system RAM. Contiguous buffers come from CMA [I], which is only 256 MiB here. Non-contiguous ones are shmem pages.
  - Shmem pages are charged to the memory cgroup of the process that allocates them [I].
  - So the nearest figure is the Immich ML container's memory in `docker stats`: 2.86 GiB on rk1-02 on 2026-11-15, with all six model parts loaded.
- **Per-process NPU stats: no tool shows them, because the driver keeps none.**
  - Its load is per core, and it has no fdinfo.
  - nvtop's backend sets its process count to 0. rktop's README calls the missing NPU process mapping a kernel limitation.
  - The closest is DRM's own `clients` table, `/sys/kernel/debug/dri/1/clients` (root). It names each process that holds the NPU open, but not how much it uses.
- **Beszel, already on the nodes, shows neither.**
  - It has no Rockchip collector.
  - Its `beszel` user can't read debugfs.
  - That user isn't in the `docker` group, so it likely charts no containers either [I].
- **Prometheus: three exporters exist, but the RK1s use the repo's own collector, `textfile_collector_rockchip`** ("Prometheus", below).
  - **The three:** rpardini's node_exporter fork (a `rockchip` collector), `yinguobing/rknpu-exporter` and `rktopng`. Each reads the NPU's load once per scrape as root, and each is a young or stale single-maintainer project.
  - **What the collector exports,** through node_exporter's textfile directory and the existing `node` scrape:
    - the NPU's per-core load and powered share, each the mean of a read per second over 15 s;
    - its clock and voltage;
    - the DDR clock;
    - Rockchip's dma-buf totals, overall and by exporter.
  - **No new daemon or port,** and node_exporter stays non-root.
  - **Every read is passive.** It avoids three look-alike files: debugfs `freq`, which powers the NPU on; devfreq `load`, a placeholder for the NPU and a governor-counter read for DDR; and `rk_dmabuf/sgt` ("Other Rockchip metrics").

## What each tool shows

| Tool | NPU load | Per core | Per-process use | NPU memory | Also shows | Runs as; from |
|---|---|---|---|---|---|---|
| `sudo cat /sys/kernel/debug/rknpu/load` | yes | yes | no | no | — | root; the driver |
| `/sys/class/devfreq/fdab0000.npu/load` | stale: 100% at idle | no | no | no | clock | any user; the driver |
| `sudo cat /sys/kernel/debug/dri/1/clients` | no | no | no: which processes hold the NPU open | no | — | root; the DRM core |
| nvtop 3.2.0-2 (Ubuntu 26.04) | no | no | no | no | no Rockchip backend | — |
| **nvtop 3.4.0** | the cores' average | no | no: the count is set to 0 | no: system RAM | NPU clock, NPU temperature | root; AppImage (aarch64) |
| **rkmon v0.4.0** | with root; its no-root figure is the stale devfreq one | with root | no | no | GPU, DDR, VPU, RGA, temperatures, RAM, CMA | `sudo rkmon`; `playbook-turingpi-rk1.yaml` |
| rktop | yes | yes | no: "kernel limitation" | no | GPU, RGA, system memory, processes' CPU% and Mem% | root, or `setcap`; `cargo install` |
| sbctop | yes | yes | no | no | NPU voltage and power state, RGA, GPU, RAM | root; install script |
| rknputop | yes | U | no | U | CPU | `sudo`; Python with plotext and psutil |
| Beszel agent (deployed) | no | no | no | no | — | `beszel`; `configure_server` |
| `docker stats` | no | no | no: memory per container | the container's memory, NPU buffers included [I] | — | the `docker` group |
| `rockchip_npu_load_ratio` in Prometheus (`textfile_collector_rockchip`) | the mean over each 15 s | yes | no | no; `rockchip_dmabuf_exporter_bytes` may show it [U] | NPU power, clock and voltage; DDR clock; dma-buf bytes | a root timer; `playbook-turingpi-rk1.yaml` |

No tool can show per-process use, because the driver keeps none ("Per process", below).

## Which to use

**The question:** which tool to watch the NPU with on these nodes.
- Their one NPU workload is Immich ML, at three contexts.
- The open question about it is whether a job keeps all three cores busy (the backlog line from 2026-11-15).
- So the figure that matters is per-core load during a job.
- No tool shows NPU memory or per-process use, so those don't separate the options.

**The options:**
- **rkmon v0.4.0, under `sudo`.**
  - For: per-core load in a live view, from one static arm64 binary with versioned releases.
  - For: it shows CMA in use, which is one half of the memory check in Open.
  - For: the fix for the g29p1 kbase's devfreq path was merged and released 11 days after it was reported (issue #10, PR #11). That is the nodes' DDK, so the project is tracking this BSP.
  - Against: it is tested on a Rock 5B+, not an RK1. The NPU paths it reads are on the node.
  - Against: it is v0.x and ships as a GitHub tarball, which apt doesn't track. Here the repo's `github_release_install` installs it and keeps it current.
  - Against: its no-root figure is the stale devfreq one, so it has to run under `sudo`. As root it isn't read-only ("rkmon v0.4.0", below).
- **`watch -n1 sudo cat /sys/kernel/debug/rknpu/load`.**
  - For: the same per-core figures, with nothing to install or keep updated.
  - Against: no history, and nothing else on the screen.
- **nvtop 3.4.0.**
  - For: it is the standard tool, and media-01 already installs it for its GPU (`ansible/playbook-media-01.yaml`).
  - Against: it averages the three cores, so it can't answer the question.
  - Against: apt's 3.2.0 has no NPU backend, so on 26.04 it means an AppImage or a source build.
- **rktop.**
  - For: per-core load, plus a process list that puts Immich's CPU use beside the NPU's.
  - Against: there are no release binaries, so it needs a Rust build (`cargo install`).
- **sbctop.**
  - For: per-core sparklines.
  - Against: there are no releases, and its install is a script piped to `sudo bash`.
  - Against: what it adds is the NPU's voltage and power state, which does nothing for Immich.
- **rknputop.**
  - Against: it installs with `sudo pip`, which Ubuntu 26.04's externally managed Python refuses [I].
  - Against: its README doesn't say what it reads.

**Recommendation: rkmon, run with `sudo`,** for a live view. Of the tools that show per-core load, it is the only one with release binaries. If the backlog's single check is all you need, the load file under `watch` gives the same numbers and installs nothing.

**Chosen 2026-11-22.**
- rkmon is installed on both RK1s by the second play in `ansible/playbook-turingpi-rk1.yaml`, through `github_release_install`.
- A newer release installs on the next run of that play, or with `sudo github-release-update --name rkmon`.

**What would change it:**
- **Charts over time,** in Grafana. Those come from `textfile_collector_rockchip`'s metrics in Prometheus ("Prometheus", below), beside rkmon, not instead of it. Beszel still can't chart the NPU.
- **A rule that tools update through apt.** None of the tools that can read the NPU qualifies, which leaves the load file.
- **A move to the mainline kernel (`rocket`).** None of these tools reads it.

## The driver's interface (rknpu 0.9.8)

- **debugfs** (`drivers/rknpu/rknpu_debugger.c`):
  - The directory is `/sys/kernel/debug/rknpu/`. The driver defines `version`, `load`, `power`, `freq`, `volt`, `delayms` and `reset` there.
  - An eighth entry, `mm`, exists only with `CONFIG_ROCKCHIP_RKNPU_SRAM`.
  - The same list also goes to `/proc/rknpu/`, but only with `CONFIG_ROCKCHIP_RKNPU_PROC_FS`.
- **On rk1-02:**
  - **Config:** `/boot/config-6.1.172-vendor-rk35xx` has `CONFIG_DEBUG_FS=y`, `CONFIG_ROCKCHIP_RKNPU_DEBUG_FS=y` and `CONFIG_ROCKCHIP_RKNPU_DRM_GEM=y`. `PROC_FS`, `SRAM` and `FENCE` are not set.
  - **Entries:** the directory holds the seven entries and no `mm`. `/proc/rknpu` doesn't exist.
  - **`version`:** `RKNPU driver: v0.9.8`.
- **`load`** (`rknpu_load_show`):
  - Each core's value is its busy time over the driver's sampling interval, capped at 100%.
  - It prints `NPU load: `, then ` Core%d: ` and `%2.d%%,` for each core.
- **The file is root-only.** `/sys/kernel/debug` is mode 700, owned by root, on rk1-02.
  - rkmon's README marks the file "Root? Yes".
  - sbctop's says "Requires root: the data comes from debugfs/sysfs".
  - rktop's alternative to root is `setcap cap_dac_read_search,cap_sys_ptrace`.
- **devfreq is no substitute.**
  - `/sys/class/devfreq/fdab0000.npu/load` is readable without root, and its governor is `rknpu_ondemand`.
  - On rk1-02 it read `100@1000000000Hz` while debugfs read 0% on every core. Its status callback is a stub, so the 100% is a placeholder [I] ("Other Rockchip metrics").
  - rkmon's README already warns that NPU readings without root can be stale.

## NPU memory

- **There is no count to read.**
  - `rknpu_drv.c` has no `show_fdinfo`, so `/proc/<pid>/fdinfo` carries no `drm-memory-*` keys for it. It defines no sysfs attribute for memory.
  - `rknpu_gem.c` keeps no byte counters.
  - The driver's memory readouts are for SRAM: the `mm` entry, which this kernel doesn't build, and the `RKNPU_GET_FREE_SRAM_SIZE` action.
  - rktop's README: "No NPU process mapping: Cannot show which process uses which NPU core (kernel limitation)."
- **Where the buffers come from** (`rknpu_gem.c`). Each is a shmem-backed GEM object (`drm_gem_object_init`).
  - **Non-contiguous, with the IOMMU on:** shmem pages (`drm_gem_get_pages`). The RK1's DT enables the NPU's IOMMU ([rk1-gpu-npu.md:193](rk1-gpu-npu.md)).
  - **Contiguous:** `dma_alloc_attrs` with `DMA_ATTR_FORCE_CONTIGUOUS`, which takes CMA [I]. If that fails with the IOMMU on, the driver retries the buffer as non-contiguous.
  - **CMA is small here.** `CmaTotal` is 256 MiB, of which 8.7 MiB was in use on rk1-02 at idle.
    - So at most 256 MiB of the 1.91 GB of RKNN weights can be contiguous.
    - The rest goes non-contiguous, which in DRM GEM mode is shmem [I].
  - Which kind `librknnrt` asks for first is U.
- **The nearest figures:**
  - **The container's memory [I].**
    - Shmem pages are charged to the memory cgroup of the process that allocates them, here the Immich ML container's Python. So `docker stats` should count the NPU's buffers.
    - On rk1-02 on 2026-11-15 it read 2.86 GiB, with all six model parts loaded at three contexts ([../media-01-ml-to-turing-pi/README.md](../media-01-ml-to-turing-pi/README.md)). The RKNN weights alone are 1.91 GB ([immich-ml.md](../media-01-ml-to-turing-pi/immich-ml.md), "Memory").
    - The 2026-11-22 read can't confirm the charging, because no model was loaded. The container's `memory.stat` showed 141 MiB `anon`, 33 MiB `file` and `shmem 0`. Open has the check to run during a job.
  - **CMA in use:** `CmaTotal` minus `CmaFree` in `/proc/meminfo`, which rkmon shows. node_exporter already exports it, as `node_memory_CmaTotal_bytes` and `node_memory_CmaFree_bytes`. It counts contiguous NPU buffers along with every other CMA user.
  - **Rockchip's dma-buf table, U.** `/proc/rk_dmabuf/` (`size`, `peak`, `dev`; world-readable) lists every dma-buf with its exporter and size, and `textfile_collector_rockchip` exports it. It was empty at idle on rk1-02. Whether the RKNN runtime's buffers appear there is unknown until a job runs (Open).
  - **nvtop's NPU "memory" is neither.** It is `MemTotal − MemAvailable`, the whole system: 864 MiB of 15.6 GiB on rk1-02 at idle.

## Per process

- **No tool shows per-process NPU use, because the driver keeps none.**
  - `load` sums each core's busy time across all jobs (`rknpu_load_show`).
  - `rknpu_drv.c` has no `show_fdinfo`, which is where DRM drivers publish per-client figures.
  - nvtop's backend sets its process count to 0. rktop's README: "No NPU process mapping: Cannot show which process uses which NPU core (kernel limitation)."
- **Who holds the NPU: DRM's `clients` table.**
  - On rk1-02, DRM minor 1 is the NPU: `/sys/kernel/debug/dri/1/name` reads `rknpu dev=fdab0000.npu unique=fdab0000.npu`.
  - `sudo cat /sys/kernel/debug/dri/1/clients` lists each open with its command, PID and uid. It doesn't show usage.
  - At the read, with no model loaded, the table was empty.
  - The NPU's device nodes are `/dev/dri/card1` and `renderD129` [I: by the device's index]. So `sudo fuser -v /dev/dri/card1 /dev/dri/renderD129` should list the same processes without debugfs [I].
- **Per container:** `docker stats` gives memory per container. That includes the NPU's buffers [I], but no NPU time.

## nvtop

- **Ubuntu 26.04's package predates the backend.**
  - It is nvtop 3.2.0-2, in multiverse, built for arm64 (packages.ubuntu.com).
  - 3.2.0's README names AMD, Apple, Huawei Ascend, Intel, NVIDIA, Qualcomm Adreno and Broadcom VideoCore.
- **The Rockchip NPU backend came in 3.3.0** (2026-01-16; its release notes list "Rockchip NPU").
  - It is `src/extract_npuinfo_rockchip.c` (© 2025 YuLong Yao). Read at 3.4.0:
  - **Enabling:** it turns itself on only if `/sys/kernel/debug/rknpu/load` is readable (`access(…, R_OK)`). So nvtop has to run as root to see the NPU.
  - **Device:** one, `RK-NPU0`.
  - **Load:** the average of the `CoreN: X%` values. One busy core of three reads 33%.
  - **Clock:** `/sys/class/devfreq/fdab0000.npu/cur_freq` and `max_freq`. The node has that devfreq device.
  - **Temperature:** a fixed `/sys/class/thermal/thermal_zone6/temp`. On rk1-02, zone 6 is `npu-thermal`.
  - **Memory:** `MemTotal` and `MemAvailable` from `/proc/meminfo`. Used is total minus available.
  - **Not read:** no processes (the count is set to 0), and no power.
  - **Driver:** it has no `rocket` path, so it covers the vendor driver only.
- **Builds:**
  - `ROCKCHIP_SUPPORT` defaults to on for Linux on armv7 and aarch64 (`CMakeLists.txt`).
  - 3.4.0 ships `nvtop-3.4.0-aarch64.AppImage`; its notes say "add aarch64". 3.3.0–3.3.2 have x86_64 AppImages only.
  - That the aarch64 AppImage keeps the default is [I].
- **No GPU here.**
  - nvtop reads Mali only through panfrost and panthor, its `PANFROST_SUPPORT` and `PANTHOR_SUPPORT` options. Its `src/` at 3.4.0 has no kbase backend.
  - The RK1s run kbase (`/dev/mali0`).

## rkmon v0.4.0

- A TUI by isac322 for RK3588 boards on the vendor 6.1 BSP, tested on a Rock 5B+ with Debian 12. MIT-licensed.
- v0.4.0 (2026-09-10) ships `rkmon_0.4.0_linux_arm64.tar.gz`, with `rkmon` at its root.
- **Installed** on both RK1s as `/usr/local/bin/rkmon`, by `ansible/playbook-turingpi-rk1.yaml` (`--tags rkmon`).
- **What it reads** (README, "Metric coverage"):
  - **NPU, combined:** `/sys/class/devfreq/fdab0000.npu/{load,cur_freq}`, no root needed. On rk1-02 that file read 100% with the NPU idle (above), so this figure isn't usable. Run `sudo rkmon`.
  - **NPU, per core:** `/sys/kernel/debug/rknpu/load`, which needs root.
  - **GPU:** devfreq.
    - v0.4.0 carries PR #11, which adds the `fb000000.gpu` path of the g29p1 kbase (issue #10). The issue's reporter ran the same DDK as the nodes, `g29p1-11eac0`.
    - rk1-02's devfreq has `fb000000.gpu`, so the GPU panel should work [I].
  - **Memory:** RAM, swap and CMA from `/proc/meminfo`. No NPU memory.
  - **Also:** DDR (`dmc`, which rk1-02's devfreq has), VPU, RGA, thermal zones, disks, network, fan and PCIe links.
  - **Not all passive:** its DDR controller figure is devfreq `dmc/load` (README, "Metric coverage"). That read runs the DMC driver's DFI counter read on every refresh ("Other Rockchip metrics").
- **As root it isn't read-only** (`internal/collect/collector.go`, `performance.go` and `cmd/rkmon/main.go` at v0.4.0):
  - **`load_interval`:**
    - Once per run, if `/proc/mpp_service/load_interval` reads 0, rkmon writes `1000` there. Nothing sets it back. It is 0 on rk1-02.
    - In the MPP (video codec) driver, that turns on load accounting (`mpp_dev_load`, `mpp_common.c`).
      - For each VPU task the driver takes a few timestamps, and once a second it computes per-core load.
      - It also sets `timing_en`, which timestamps each stage of a task.
      - No timer is armed. Nothing is logged from it, except a timing dump when a device's `timing_check` threshold is set and exceeded.
    - At 0, `/proc/mpp_service/load` prints only "please set load_interval first!!!", with the `echo 1000` command to run.
    - **Effect here: none in service.** Only VPU tasks do this work, and no service here uses the VPU. The node check's codec test is the one VPU user on record ("Other Rockchip metrics"). The Immich ML container gets only `/dev/dri` (`roles/docker_compose_immich/templates/docker-compose-immich-machine-learning.yaml.j2`).
    - It lasts until reboot, or until `0` is written back.
  - **The `p` key:**
    - **Only the key triggers it** (`internal/ui/model.go`):
      - `p` or `P` in the main view is the only call site of `ToggleMaxPerformance`. In the help screen, `p` changes tabs instead.
      - Nothing calls it at startup or from a flag.
      - The saved preferences hold only panel and tier choices (`preferences.go`).
    - **What it writes:** `performance`, to every `cpufreq/policy*/scaling_governor` and to the GPU, NPU and DDR devfreq `governor`. It saves the old values in memory only.
    - **What it replaces, on rk1-02:**
      - all three CPU policies: `ondemand`;
      - DDR: `dmc_ondemand`, at 528 MHz of 2112 at idle;
      - GPU: `simple_ondemand`, at 300 MHz of 1000;
      - NPU: `rknpu_ondemand`, already at its 1000 MHz.
    - **While on:**
      - DDR and the CPUs stay at their maximum clocks, which means more power and heat. Thermal throttling still applies [I].
      - Anything measured meanwhile, such as Immich's throughput or the per-core check in Open, isn't representative.
    - **Restored** by a second `p`, or by a clean quit, through the deferred `Close()`. A clean quit is `q`, `esc`, ctrl+c at the keyboard (a key in raw mode, not a signal), or SIGTERM, which Bubble Tea v2.0.9 turns into a quit.
    - **Not restored** if:
      - **the ssh session drops or the terminal closes.** Bubble Tea catches only SIGINT and SIGTERM, and Go's default for an unhandled "SIGHUP, SIGINT, or SIGTERM signal causes the program to exit";
      - **SIGINT arrives from outside a TTY.** `Run` returns `ErrProgramKilled`, and `main` calls `os.Exit(1)`, under which "deferred functions are not run";
      - **it is SIGKILLed or crashes.**
    - **A reboot brings them back.**
      - The kernel's default CPU governor is `ondemand` (`CONFIG_CPU_FREQ_DEFAULT_GOV_ONDEMAND=y`).
      - Armbian's cpufrequtils is disabled (`ENABLE=false`, no unit).
      - Each devfreq driver sets its own governor at probe [I].
  - **Config:** panel and tier choices are kept in `~/.config/rkmon/config.json`.
- **`--version`** prints `rkmon <version>+<sha>` and returns before any collector starts (`cmd/rkmon/main.go`).
- **`--once`** prints one snapshot. Under `sudo` it runs the same collector, so it writes `load_interval` too [I].
- A Prometheus exporter and CSV logging are on its roadmap, not in a release.

## rktop, sbctop, rknputop

- **rktop** (ajokela, Rust):
  - Per-core NPU load and clock, from rknpu's debugfs and the `fdab0000.npu` devfreq node.
  - A system memory panel, and a process list with CPU% and Mem%.
  - Runs as `sudo rktop`, or with the `setcap` above.
  - `cargo install rktop`. Its page shows no release binaries.
- **sbctop** (wOvAN, Go):
  - A sparkline per NPU core, with the NPU's clock, voltage and power state.
  - Whether its NPU clock comes from debugfs `rknpu/freq`, which powers the NPU on ("Other Rockchip metrics"), is U.
  - Also RAM, swap, RGA and GPU.
  - Needs root.
  - Installed by its `install.sh` piped to `sudo bash`, or by `make install`. No releases.
- **rknputop** (ramonbroox, Python with plotext and psutil):
  - NPU and CPU plots, run with `sudo`.
  - Its README doesn't say what it reads.

## Beszel (already on the nodes)

- **No Rockchip collector.**
  - Its GPU guide ([beszel.dev/guide/gpu](https://beszel.dev/guide/gpu)) lists these collectors: `nvidia-smi` and NVML, `amd_sysfs` and `rocm-smi`, `intel_sysfs` and `intel_gpu_top`, Jetson `tegrastats`, `macmon` and `powermetrics`, and `nvtop` 3.3.2+ as the multi-vendor option.
  - It doesn't mention Rockchip, Mali or an NPU.
- **The nvtop route can't reach the NPU.**
  - The agent runs as `beszel`, uid 986, in no other group, and `/sys/kernel/debug` is root's, mode 700.
  - Its unit grants `CAP_SYS_RAWIO` and `CAP_SYS_ADMIN` (`beszel-agent.service.j2`). Neither gets past debugfs's permissions [I]; rktop's README names `cap_dac_read_search` for that.
  - So nvtop, run by the agent, would find the load file unreadable and register no NPU.
- **No containers [I].**
  - `beszel` isn't in the `docker` group, and the socket is `660 root docker`. `docker_users` adds only the Ansible user (`ansible/group_vars/all/vars.yaml`).
  - So the agent can't open the Docker socket, and the hub shouldn't chart the Immich ML container.

## Prometheus

**What the RK1s already send.**
- **The exporter:** node_exporter 1.12.1. That is the pinned `prometheus.prometheus` collection's default; the repo pins `>=0.30.1,<0.31.0`, and its defaults were read at 0.30.2.
- **The scrape:** the `node` job, at the global 15 s interval (`ansible/files/prometheus/prometheus.yml:2`, `:23-24`).
- **No NPU collector.** Its README at v1.12.1 lists none named devfreq, rockchip or npu.
- **Already exported, by rk1-02's `:9100` on 2026-11-22:**
  - the NPU's temperature, `node_thermal_zone_temp{type="npu-thermal",zone="6"}` (40.692 °C at the read);
  - CMA, `node_memory_CmaTotal_bytes` and `node_memory_CmaFree_bytes`;
  - the thermal-throttle state of DDR and the GPU, `node_cooling_device_cur_state{type="devfreq-dmc"}` and `{type="devfreq-fb000000.gpu"}`.
- **The textfile collector is on by default** in the collection's node_exporter role, on `/var/lib/node_exporter` (`node_exporter_enabled_collectors`, 0.30.2).

**What one read of the driver gives: one second per core.**
- The driver refreshes each core's busy time every second from a timer that runs from probe (`hrtimer_handler`, `rknpu_drv.c`; `RKNPU_LOAD_INTERVAL`, "sample interval: 1000ms", `include/rknpu_drv.h`). It counts any job still running, and it resets the time at each tick. It exposes no running counter.
- So an exporter that reads at scrape time sees one second in fifteen. A sustained job shows; a two-second Smart Search between scrapes doesn't.
- Only a collector that reads once a second covers the gap.
- No exporter can add NPU memory or per-process use from the driver, because it counts neither ("NPU memory", "Per process").

| Option | Metric | Runs as | Served by | Releases and activity |
|---|---|---|---|---|
| rpardini/node_exporter, `rockchip` collector | `node_rknpu_load_ratio` per core; also `node_rkmpp_load_ratio` and `node_rkmpp_utilization_ratio` | root, with debugfs | a node_exporter fork, `--collector.rockchip`, one read per scrape | container image `ghcr.io/rpardini/node_exporter:1.12.0-rpardini1`, no GitHub releases; created 2026-07-14, pushed 2026-10-08 |
| yinguobing/rknpu-exporter | `rockchip_npu_load{manufacturer,device,id}` | root | its own Rust daemon (Rocket), one read per scrape; address and port in `Rocket.toml` | v0.1.0, 2023-11-08 (`aarch64-unknown-linux-musl`); last commit 2025-09-18; GPL-3.0 |
| shad0w82/rktopng | `rk3588_`-prefixed, NPU load % and clock | root, for debugfs | its own Go daemon on `:9888`, with a web dashboard | Docker image `shad0w82/rktopng`; three commits, 2026-10-03 to 10-04; MIT |
| **`textfile_collector_rockchip`** (this repo; deployed) | `rockchip_npu_load_ratio{core}` and `rockchip_npu_powered_ratio`, each the mean of a read per second over 15 s; NPU clock and voltage; DDR clock; dma-buf bytes; `rockchip_metrics_read_success{source}` | a root oneshot on a systemd timer; node_exporter stays `node-exp` | the existing `node` scrape on `:9100` | in-repo, with a pytest |

**The options:**
- **rpardini/node_exporter's `rockchip` collector.**
  - For: it is a proper node_exporter collector. Its author is Ricardo Pardini, a member of the Armbian organization.
  - For: its README documents the traps: root, the debugfs mount in a container, and the `/proc/mpp_service/load_interval` write.
  - Against: it is a fork, four months old, with no releases. No upstream PR is mentioned. It ships only as a 1.12.0 container image.
  - Against: swapping it in for the RK1s' node_exporter would run every collector as root, on 1.12.0 instead of 1.12.1. So it would be a second, rockchip-only instance (`--collector.disable-defaults --collector.rockchip` [I]), with debugfs mounted, on its own port and scrape job.
  - Against: one read per scrape.
  - Against: by default it writes `load_interval` as rkmon does. `--collector.rockchip.mpp-load-interval=0` stops that.
- **yinguobing/rknpu-exporter.**
  - For: one static aarch64 binary, a sample systemd unit, and a configurable address.
  - Against: its one release is from 2023. It is a root daemon with a web framework for one gauge, on a new port and scrape job.
  - Against: one read per scrape.
- **shad0w82/rktopng.**
  - For: a dashboard, and VPU, RGA and GPU figures besides the NPU.
  - Against: it is two days of commits, written for the CM3588.
  - Against: its CPU, storage and SMART figures duplicate node_exporter's.
  - Against: it is a root daemon on a new port.
- **This repo's `textfile_collector`, through `textfile_collector_rockchip`.**
  - **How it works:** the generic role runs a command as root on a systemd timer, and writes its output atomically, as a temp file then `mv`, to `/var/lib/node_exporter/<name>.prom` (`ansible/roles/textfile_collector/`). It already feeds apt-updates and pve-pci-mapping.
  - For: no new daemon, port, scrape job or third-party code, and node_exporter stays non-root.
  - For: it reads once a second, so each sample covers its interval rather than one second of it.
  - For: it reads only passive files ("Other Rockchip metrics").
  - Against: the repo owns the script, stdlib Python with a pytest.
  - Against: a sample can be up to 15 s old when Prometheus scrapes it.

**Chosen, 2026-11-22: `textfile_collector_rockchip`,** deployed on both RK1s by the third play in `ansible/playbook-turingpi-rk1.yaml` (`--tags rockchip_metrics`). Its metrics, design and traps are in `ansible/roles/textfile_collector_rockchip/README.md`.
- It uses what the RK1s already run: the `node` scrape job, the non-root node_exporter, and a role two collectors already use.
- Only it covers the driver's one-second window more than once per scrape, and only it can leave out the files that aren't passive.
- Grafana charts them in the `turing-pi-rk1` dashboard (`ansible/files/docker-01/grafana/dashboards/turing-pi-rk1.json`).

**What would change it:**
- **Wanting the video (MPP) metrics too.** Then rpardini's collector, as a second rockchip-only instance, is the best-built of the three, though it writes `load_interval`.
- **A cumulative NPU busy-time counter in a later driver.** An exporter could then report true averages through `rate()`, and the averaging here would be redundant.

## Other Rockchip metrics

Read on rk1-02 on 2026-11-22, with the NPU idle. "Exported" says what serves the figure now: node_exporter, or `textfile_collector_rockchip` (`rockchip_*`).

| Subsystem | Source | Root | What it read | Exported | Payoff here |
|---|---|---|---|---|---|
| NPU load per core | debugfs `rknpu/load` | yes | 0% per core | `rockchip_npu_load_ratio` | the figure the backlog asks for |
| NPU power | debugfs `rknpu/power` (`on`/`off`); `delayms` is the power-off delay | yes | `off`; `delayms` 3000 | `rockchip_npu_powered_ratio` | it shows when the NPU runs: on during jobs, and for 3 s after |
| NPU clock | devfreq `cur_freq`, the cached `current_freq` | no | 1000000000 | `rockchip_npu_frequency_hertz` | low: it sits at 1 GHz, and a drop would mean throttling |
| NPU voltage | debugfs `rknpu/volt`, from `regulator_get_voltage` | yes | 837500 µV | `rockchip_npu_voltage_volts` | low, as for the clock |
| NPU temperature | `thermal_zone6`, `npu-thermal` | no | 40.692 °C | node_exporter, `node_thermal_zone_temp` | already there |
| DDR clock (`dmc`) | devfreq `cur_freq`, the cached `dmcfreq->rate`; governor `dmc_ondemand`; steps 528, 1068, 1560 and 2112 MHz | no | 528000000 | `rockchip_dmc_frequency_hertz` | medium: NPU jobs stream their weights from DDR, so a clock that stays low during a job would point at memory bandwidth [I] |
| DDR load | devfreq `load` | no | `3@528000000Hz`, then `0@528000000Hz` | no: not passive (below) | — |
| GPU (Mali-G610, kbase) | devfreq `load`, polled every 100 ms; sysfs `utilisation`, `total_gpu_mem` and `private_gpu_mem`; debugfs `mali0/gpu_memory`, per process | sysfs no; debugfs yes | 0% at 300 MHz; 32768 and 32768 (unit U) | throttle state only, by node_exporter | low: no service here uses the GPU |
| VPU (MPP) | `/proc/mpp_service/load`, only once `load_interval` is set, which is a write; per-device `task_count` | yes | `rkvdec-core0`: 600 tasks, from the node check's codec test | no | low: no service here uses the VPU |
| RGA | debugfs `rkrga/load`, per scheduler | yes | 0% | no | low: no service here uses it |
| dma-bufs | `/proc/rk_dmabuf/` `size`, `peak` and `dev`: every dma-buf, with its exporter, size and attached devices | no | empty | `rockchip_dmabuf_bytes`, `_peak_bytes` and `_exporter_bytes{exporter}` | U: if the RKNN runtime's buffers are dma-bufs, this is the NPU memory the driver doesn't count (Open) |
| CMA | `/proc/meminfo` | no | 256 MiB, 8.7 MiB used | node_exporter, `node_memory_Cma*_bytes` | already there |

**Files that look passive and aren't.** The collector never reads these:
- **debugfs `rknpu/freq`.**
  - `rknpu_freq_show` calls `rknpu_power_get()` before reading the clock, so the read powers the NPU on. It powers off again 3 s after the last user (`delayms`).
  - Read once a second, it would keep the NPU on and make the power metric meaningless.
  - devfreq `cur_freq` returns the same clock from `current_freq` without touching power (`npu_devfreq_get_cur_freq`, `rknpu_devfreq.c`).
- **devfreq `load`.** Its `load_show` runs `devfreq_update_stats()`, which is the driver's `get_dev_status`.
  - For the NPU that is a stub: `npu_devfreq_get_dev_status` fills in nothing, and init sets busy and total time to 1. That is the stale 100% [I].
  - For DDR it is `rockchip_dmcfreq_get_dev_status`, which reads the DFI counters through `devfreq_event_get_event`.
    - The governor polls those every 50 ms (`polling_ms = 50`).
    - The driver warns that "RK3588 platform may crash if the CPU and MCU access the DFI/DMC registers at same time".
    - So DDR load is not exported. The DDR clock is: `rockchip_dmcfreq_get_cur_freq` returns the stored `dmcfreq->rate`.
- **`/proc/rk_dmabuf/sgt`.** With `CONFIG_RK_DMABUF_DEBUG_ADVANCED`, reading it attaches, maps and unmaps buffers that have no sg table (`rk_dmabuf_procfs.c`). `dev`, which the collector reads, takes each buffer's reservation lock and prints a row.
- **The 600 decoder tasks come from the node check.** Its `h264_rkmpp` encode and decode tests ran after rk1-02's last boot (`tasks/2026-11-20-rk1-armbian-v26.11-apt-updates/rk1-02-check-node.txt:37-44`). No service uses the VPU.

## Open

- **During a Smart Search or Face Detection job.** These reads need a job running at the time, and your OK:
  - `sudo cat /sys/kernel/debug/rknpu/load` on each node, or `sudo rkmon`, shows whether all three cores are used. This is the backlog line from 2026-11-15 (rk1-immich-ml-lb).
  - The container's `shmem` in its `memory.stat`, under `/sys/fs/cgroup/system.slice/docker-<id>.scope/`, should rise toward the weights' 1.91 GB if the NPU's buffers are charged to it. `CmaFree` should drop by at most 256 MiB.
  - `sudo cat /sys/kernel/debug/dri/1/clients` should list the Immich ML process.
  - `rockchip_dmabuf_exporter_bytes` in Prometheus, or `cat /proc/rk_dmabuf/dev`, shows whether the NPU's buffers are dma-bufs. If they are, that is the NPU-memory figure the driver doesn't keep.
- **Does the Beszel hub chart containers for the RK1s?** The analysis says it can't [I]. Each node's page in the hub settles it.
- **`turingpi-rk1-01` was read only for the collector check.** It matched rk1-02 except for its NPU voltage, 0.8125 V against 0.8375 V. Nothing else here was checked on it.

Not covered:
- Which allocation kind `librknnrt` asks for first.
- An alert rule for the `rockchip_*` metrics.
- Rockchip's other memory procfs, `rk_cma`, `rk_memblock` and `rk_zoneinfo` (`drivers/soc/rockchip/`), which weren't read.
- The mainline `rocket` driver. None of these tools reads it.

## Sources

- **nvtop** ([github.com/Syllo/nvtop](https://github.com/Syllo/nvtop)):
  - the README at 3.2.0;
  - `src/extract_npuinfo_rockchip.c`, `CMakeLists.txt` and the `src/` listing at 3.4.0;
  - the releases page, and the releases API for the 3.3.0–3.4.0 dates and assets.
- **Ubuntu:** packages.ubuntu.com, resolute, `nvtop`.
- **rknpu 0.9.8** (armbian/linux-rockchip `rk-6.1-rkr7.2`): `drivers/rknpu/rknpu_debugger.c`, `rknpu_drv.c`, `rknpu_gem.c` and `Kconfig`.
- **rkmon** ([github.com/isac322/rkmon](https://github.com/isac322/rkmon)):
  - the README, `.goreleaser.yaml`, `go.mod`, `cmd/rkmon/main.go`, `internal/collect/collector.go` and `performance.go`, and `internal/ui/model.go` and `preferences.go` at v0.4.0;
  - releases v0.3.0–v0.4.0;
  - issue #10 and PR #11.
- **Bubble Tea** v2.0.9, the version rkmon's `go.mod` requires: `tea.go`.
- **Go:** the `os/signal` docs ("Default behavior of signals in Go programs") and `os.Exit`.
- **MPP driver** (armbian/linux-rockchip `rk-6.1-rkr7.2`): `drivers/video/rockchip/mpp/mpp_service.c` and `mpp_common.c`.
- **READMEs:** [rktop](https://github.com/ajokela/rktop), [sbctop](https://github.com/wOvAN/sbctop) and [rknputop](https://github.com/ramonbroox/rknputop).
- **Beszel:** [beszel.dev/guide/gpu](https://beszel.dev/guide/gpu).
- **Prometheus and the other Rockchip metrics:**
  - [rpardini/node_exporter](https://github.com/rpardini/node_exporter): the README (the `rockchip` collector), and the repository's API record (default branch `rockchip-collector`, created and pushed dates);
  - [yinguobing/rknpu-exporter](https://github.com/yinguobing/rknpu-exporter): the README, and its releases and commits;
  - [shad0w82/rktopng](https://github.com/shad0w82/rktopng): the README, and its commits;
  - Ricardo Pardini's GitHub profile (organizations `@armbian` and `@tinkerbell`);
  - node_exporter's README at v1.12.1;
  - prometheus-community/ansible 0.30.2: `roles/node_exporter/defaults/main.yml`;
  - armbian/linux-rockchip `rk-6.1-rkr7.2`:
    - `drivers/rknpu/include/rknpu_drv.h`, and `rknpu_drv.c` (`hrtimer_handler`);
    - `rknpu_debugger.c` (`power`, `freq` and `volt`) and `rknpu_devfreq.c`;
    - `drivers/devfreq/devfreq.c` (`load_show`, `cur_freq_show`) and `rockchip_dmc.c`;
    - `drivers/soc/rockchip/rk_dmabuf_procfs.c` and its `Makefile`;
  - this repo:
    - `ansible/files/prometheus/prometheus.yml`;
    - `ansible/roles/textfile_collector/`, `textfile_collector_apt_updates/` and `textfile_collector_pve_pci_mapping/`;
    - `configure_server/tasks/standard.yaml`.
- **`turingpi-rk1-02`, 2026-11-22.** The first read covered:
  - debugfs's mode, rknpu's debugfs entries, `version` and `load`, and `/proc/rknpu`;
  - the devfreq devices, and the NPU's devfreq `load` and governor;
  - `thermal_zone6`'s type, and the kernel config's RKNPU and `DEBUG_FS` lines;
  - five `/proc/meminfo` fields, `id beszel`, the Docker socket's mode, and the container's `memory.stat`.

  The second read covered `/dev/dri`, and DRM minor 1's `name` and `clients`. The third covered:
  - the cpufreq and devfreq governors and frequencies;
  - `/proc/mpp_service` and its `load_interval`;
  - the thermal zones;
  - the kernel's default cpufreq governor, and `/etc/default/cpufrequtils`.

  Later reads covered:
  - the devfreq `load` lines, polling intervals and frequency steps;
  - rknpu's `freq`, `volt`, `power` and `delayms`;
  - which RGA, Mali, dma-buf and MPP files exist, and their formats;
  - the Mali sysfs attributes;
  - node_exporter's series for CMA, the NPU's temperature and the devfreq cooling devices;
  - after the deploy, the collector check: its timer, `rockchip.prom`, node_exporter's `rockchip_` series and NPU power.
- **`turingpi-rk1-01`, 2026-11-22:** the same collector check.
- **This repo:**
  - `turingpi/nodes.md`;
  - `ansible/roles/beszel_agent/` (`defaults/main.yaml`, `templates/beszel-agent.service.j2`);
  - `ansible/group_vars/all/vars.yaml` (`docker_users`);
  - `ansible/roles/docker_compose_immich/templates/docker-compose-immich-machine-learning.yaml.j2`;
  - [rk1-gpu-npu.md](rk1-gpu-npu.md);
  - `research/media-01-ml-to-turing-pi/README.md` and `immich-ml.md`;
  - the nodes' boot logs, in the gitignored `tasks/2026-11-20-rk1-armbian-v26.11-apt-updates/` (`rk1-01-check-node.txt`, `rk1-02-check-node.txt`).
