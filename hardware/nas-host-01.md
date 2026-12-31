# nas-host-01

## Hardware

- Case
    - [Innovision S45624 with the 12G MiniSAS HD Backplane](https://iovstech.com/4u-server-case/s45624.html) [[AliExpress]](https://www.aliexpress.us/item/3256804052792939.html?spm=a2g0o.order_list.order_list_main.11.39d11802Y8aRJw&gatewayAdapt=glo2usa)
- Motherboard
    - [Asrock Rack ROMED8-2T](https://www.asrockrack.com/general/productdetail.asp?Model=ROMED8-2T#Specifications)
- CPU
    - [AMD Epyc Rome 7282 (16 Core)](https://en.wikipedia.org/wiki/Epyc#Second_generation_Epyc_(Rome))
- RAM
    - 4x 16 GB DDR4-3200
    - 4x 32 GB DDR4-3200
- [Broadcom 9305-24i](https://www.broadcom.com/products/storage/host-bus-adapters/sas-9305-24i)
- 2x [Asus Hyper M.2 x16 Gen 4](https://www.asus.com/us/motherboards-components/motherboards/accessories/hyper-m-2-x16-gen-4-card/)
- [Linkreal 4x U.2 to PCIe x16 Adapter](http://www.linkreal.com.cn/en/products/LRNV94NF.html) [[AliExpress]](https://www.aliexpress.us/item/3256803285836696.html?spm=a2g0o.order_list.order_list_main.41.39d11802Y8aRJw&gatewayAdapt=glo2usa)
- [Nvidia RTX A4000](https://www.nvidia.com/en-us/products/workstations/rtx-a4000/)
- [Intel Arc B580](https://www.intel.com/content/www/us/en/products/sku/241598/intel-arc-b580-graphics/specifications.html)
- [Mellenox ConnectX-4 Lx](https://www.nvidia.com/en-in/networking/ethernet/connectx-4-lx/)
- [PCIe X16 To X8+X4+X4 Splitter Card Adaptor with X8 PCIe slot and 2x M.2 Slots](https://www.aliexpress.us/item/3256805673456043.html?spm=a2g0o.order_list.order_list_main.234.24de1802IAFUoi&gatewayAdapt=glo2usa)
- U.2 Drives
    - [Intel Optane 905P - 960 GB](https://www.intel.com/content/www/us/en/products/sku/147529/intel-optane-ssd-905p-series-960gb-2-5in-pcie-x4-3d-xpoint/specifications.html) [[Newegg]](https://www.newegg.com/intel-optane-905p-1-5tb/p/N82E16820167505)
    - [Intel Optane 905P - 1.5 TB](https://www.intel.com/content/www/us/en/products/sku/147526/intel-optane-ssd-905p-series-1-5tb-2-5in-pcie-x4-3d-xpoint/specifications.html) [[Newegg]](https://www.newegg.com/intel-optane-ssd-905p-series-960gb/p/N82E16820167463)
    - [HPE VK003840KWWFP (Rebranded SK Hynix PE6011) - 3.84 TB](https://www.techpowerup.com/ssd-specs/sk-hynix-pe6011-3-8-tb.d1490)
- M.2 Drives
    - 4x [Intel Optane P1600X - 118 GB](https://ark.intel.com/content/www/us/en/ark/products/211867/intel-optane-ssd-p1600x-series-118gb-m-2-80mm-pcie-3-0-x4-3d-xpoint.html) [[Newegg]](https://www.newegg.com/intel-optane-ssd-p1600x-118gb/p/1Z4-009F-00621?Item=1Z4-009F-00621)
    - 2x [Solidigm P44 Pro - 2 TB](https://www.solidigm.com/products/client/pro-series/p44.html#form=M.2%202280&cap=2%20TB)
    - 2x [Samsung 980 Pro - 2 TB](https://semiconductor.samsung.com/consumer-storage/internal-ssd/980pro/)
- Hard Drives — 18 total, in 18 of the 24 bays (6 bays empty)
    - 1x Seagate BarraCuda - 24 TB — `ST24000DM001`
    - 1x Seagate Exos (Refurbished) - 22 TB — `ST22000NM000C`
    - 3x WD Easystore shucked - 18 TB — `WD180EDGZ`
    - 2x Seagate Exos X20 (Refurbished) - 18 TB — `ST18000NM003D`
    - 1x Seagate Exos X18 (Refurbished) - 18 TB — `ST18000NM000J`
    - 3x WD Easystore shucked - 14 TB — `WD140EDFZ`
    - 1x WD Easystore shucked - 14 TB — `WD140EDGZ`
    - 1x Seagate Exos X18 (Refurbished) - 14 TB — `ST14000NM000J`
    - 1x Seagate Exos X16 (Refurbished) - 14 TB — `ST14000NM001G`
    - 2x WD shucked white-label - 8 TB — `WD80EMAZ`
    - 2x WD shucked white-label - 8 TB — `WD80EZAZ`

Model numbers are recorded because the family names alone are ambiguous — `ST18000NM003D`
(X20) and `ST18000NM000J` (X18) are both 18 TB, as are `ST14000NM000J` (X18) and
`ST14000NM001G` (X16) at 14 TB. The 8 TB drives are Easystore/Elements shucks, not retail
WD Red; a genuine 8 TB Red would be `WD80EFAX`/`WD80EFZX` (both CMR — the 2020 SMR
change affected only the 2/3/4/6 TB Reds).

### Motherboard

I initially had a [Supermicro H12SSL-i](https://www.supermicro.com/en/products/motherboard/H12SSL-i). [However, it has exposed surface mount components for the BMC next to the middle PCIe slots that I damaged with a PCIe bracket when inserting a card.](https://forums.servethehome.com/index.php?threads/h12ssl-i-stuck-at-bmc-initiating.38043/) This kills the BMC, and the BIOS by default won’t boot if the BMC isn’t online. **If you do get this motherboard, immediately disable the option in the BIOS to wait for the BMC before booting and be careful when inserting cards.** *Please learn from my mistake.*

**That applies to this board too, not just the one it replaced.** The ROMED8-2T has the same
setting at `Server Mgmt → Wait For BMC`, and the manual documents it as Enabled by default. Leave
it alone. This board's BMC restarts itself every couple of days and hung for a full hour on
2026-09-09, so enabling it would turn each of those into a machine that will not come up. It has
been proposed twice as a fix for the PCI enumeration flip; it is not one, and re-enabling Onboard
LAN solves that properly — see [Why the enumeration changes](#why-the-enumeration-changes).

### CPU

I chose the 7282 because it has a 120 W TDP vs the comparable 16 core 7302P that has a 155W TDP. It achieves this by only having 2 active CCDs vs the 7302P's 4 CCDs. [However this limits it to 4 memory channels vs the full 8 memory channels](https://www.servethehome.com/amd-epyc-7002-rome-cpus-with-half-memory-bandwidth/). I value lower power consumption over raw performance, so the trade-off was worth it. Additionally, I chose DDR4-3200 RAM (the fastest supported) to try to make up some of the performance.

## Cooling

Established 2026-09-04 by measurement, not from vendor docs — most of it is undocumented.

### Fan headers

The ROMED8-2T has **7 fan headers, all 6-pin**, rated 5 A / 60 W each. Each header carries
**two tachometer inputs and one PWM control**:

| pin | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| | GND | FAN_VOLTAGE | FAN_SPEED_SENSOR1 | FAN_SPEED_CONTROL | FAN_SPEED_SENSOR2 | NC |

Pins 1-4 are the standard 4-pin PWM order, so an ordinary fan plugs straight in. That
second tach on pin 5 is why the BMC exposes `FANn` **and** `FANn_2` sensors — 14 sensors
for 7 headers. `FANn_2` is not separately controllable: it reads whatever is wired to pin 5
of header *n*, such as a dual-rotor fan's second rotor or the second fan on a dual-tach
adapter, and it shares header *n*'s PWM.

### Header to fan mapping

Rewired 2026-10-23. On 2026-12-07 the PCIe fan was replaced and moved from FAN5 to FAN4, to make
room for the GPU swap. The old one, a reverse-blade Arctic P12 Pro, caught its blades on the PCIe
cards, which is why FAN5 read no tach. The new one is a regular P12 Pro, mounted with its frame
bracing toward the cards. RPMs read 2026-12-07 with every header in manual at 100% duty. "—" is
the BMC's `No Reading`.

| header | `FANn` RPM | `FANn_2` RPM | fan |
|---|---|---|---|
| FAN1 | 3700 | — | CPU fan |
| FAN2 | 2400 | 2300 | 2x rear 80mm, Noctua NF-A8 PWM, on a dual fan adapter |
| FAN3 | 3100 at 90% duty (2026-12-19) | — | rear PCIe fans on the back of the PCIe slots, on a splitter (since 2026-12-19): a Noctua NF-A6x25 PWM (60mm, rated 3000 RPM ±10%) and a Noctua NF-A8 PWM (80mm, rated 2200 RPM ±10%). The splitter passes one fan's tach, the 60mm's |
| FAN4 | 2200 (2026-12-19, below 100% since 2026-12-14) | — | top PCIe 120mm fan (Arctic P12 Pro, blowing on the PCIe cards) and the HBA fan (Noctua NF-A4x20), on a splitter (since 2026-12-19) |
| FAN5 | — | — | *empty* |
| FAN6 | 1800 | — | front 120mm fan 3, EK-Vardar F4-120ER |
| FAN7 | 1700 | 1800 | front 120mm fans 1 and 2, EK-Vardar F4-120ER, on a dual fan adapter |

Ten fans on six headers. FAN3 and FAN4 were rewired on 2026-12-19. Their RPMs come from the IPMI exporter that day. Each one's splitter passes one tach, so its `FANn_2` reads nothing. The labels in the fan-control script's `LABEL` column come from
`ansible/host_vars/nas-host-01/vars.yaml`.

### Known issues

- **The HBA fan did not respond to PWM on 2026-09-04,** on FAN3 then; it is on FAN4's splitter since 2026-12-19: 4900 RPM at both 35% and 100% duty. That
  usually means a 3-pin fan on a PWM header, seeing a constant 12 V. Not re-tested since the
  rewiring.

### Control

netfn `0x3a`, per ASRock Rack [TSDQA-72](https://download.asrock.com/Rack/TSD/FAQ/TSDQA-72.pdf).
**AST2500-only** — AST2600 boards use entirely different commands and `0x02` for manual mode.

| purpose | command |
|---|---|
| set mode (16 bytes) | `0x3a 0xd8` — `00` auto, `01` manual, `02` custom |
| set duty (16 bytes) | `0x3a 0xd6` — hex of the percentage |
| get mode | `0x3a 0xd9` |
| get saved setpoint | `0x3a 0xd7` |
| get current duty | `0x3a 0xda` |
| reset to defaults | `0x3a 0xd8` with all sixteen bytes `0x00` |

Managed with [ipmitool-asrock-fan-control](https://github.com/andyattebery/ipmitool-asrock-fan-control),
installed by the `ipmitool_asrock_fan_control` role as `sudo ipmitool-asrock-fan-control.sh`
(`playbook-prod-proxmox-cluster.yaml --tags fan_control --limit nas-host-01`).

Things that cost time to work out and are not written down anywhere else:

- **The arrays are always 16 bytes** even though the board has 7 headers. Slot 8 is
  firmware-live but has no physical header; 9-16 are unpopulated. Every write rewrites all
  16 slots — there is no per-slot command — so setting one fan re-applies a duty to every
  fan on the board.
- **Minimum duty is 20%.** The BMC accepts 20 and *rejects* 19 and below outright with
  `rsp=0xcc: Invalid data field in request`, discarding the whole write. It does not clamp.
  Fans cannot be stopped through this interface.
- **`0xd7` is the saved setpoint, `0xda` is the live duty.** They diverge whenever a fan is
  in auto mode. Rebuilding a write from `0xda` overwrites every other fan's stored setpoint
  with a live sample of the BMC curve. TSDQA-72 calls `0xd7` "fan setting mode", which is
  wrong for this board.
- **The BMC sometimes reports failure for a write it applied** — `rsp=0xff` with
  ipmitool's "Received a response with unexpected ID". Verify by reading back; neither
  trusting nor ignoring the exit status is correct.

### Backplane

**The backplane is a black box and the fans are wired direct to the motherboard on
purpose.** Its own fan headers are driven by an onboard temperature controller keyed to
drive temperature, which is the wrong input when the thing overheating is a GPU.

There is no software path to it, confirmed rather than assumed:

- No SES device. The SCSI bus shows only disks and cd/dvd, no `enclosu` type, and
  `/sys/class/enclosure` is empty. Checked independently of the `ses` driver, which is not
  even available in the nas-01 kernel.
- No expander — `sas_expander` count is 0, consistent with 6x SFF-8643 direct-attach into
  a 24-port HBA.
- The `enclosure logical id` the drives report (`0x500062b203e59c80`) is derived from the
  HBA's own SAS address (`...c87`), as are the drive addresses (`0x3000_62b203e59c8X`).
  That is mpt3sas synthesising an enclosure for direct-attach SATA, not a real one.

So no HBA configuration, jumper or cable change would expose SES — there is nothing there
to expose. A genuine Supermicro BPN-SAS-846A carries an MG9072 SES-2 chip; this does not,
which suggests it is a clone rather than a rebadge.

## Motherboard Layout

The PCIE2 Selection Jumpers are set to PE8_SEL = 1_2 and PE16_SEL = 2_3 which configures:

- PCIE2 runs at x8
- M2_1/SATA_4_7 Enabled
- OCU1/OCU2 Disabled

**PCIE5 is bifurcated x8+x4+x4 in BIOS** for the splitter card it holds. The bifurcation setting
belongs to whichever slot the splitter is in — it moved from PCIE4 to PCIE5 with the card.

### M.2 Slots

#### M2_1

- Intel Optane P1600X - 118 GB

#### M2_2

- Intel Optane P1600X - 118 GB

### PCIe Slots

Order is descending from PCIE7 which is closest to the CPU.

#### PCIE7

##### Linkreal 4x U.2 to PCIe x16 Adapter

The end of this had to be trimmed ~0.5 cm to make it fit. I _think_ no traces were cut, but I haven't populated the last U.2 slot to verify...

- Intel Optane 905P - 960 GB
- Intel Optane 905P - 1.5 TB
- HPE VK003840KWWFP (Rebranded SK Hynix PE6011) - 3.84 TB

#### PCIE6

##### Asus Hyper M.2 x16 Gen 4

- 2x Solidigm P44 Pro - 2 TB
- 2x Samsung 980 Pro - 2 TB

Position 4, root port `0000:c0:03.4`, logs corrected PCIe Receiver Errors whatever is fitted. The
drive and the card were both swapped on 2026-09-10, and the errors stayed with the position.
`pcie_aer_cor_mask` masks them at the device: see "Keeping the SEL usable".

#### PCIE5

Bifurcated x8+x4+x4. Uses PCIe X16 To X8+X4+X4 Splitter Card Adaptor with X8 PCIe slot and
2x M.2 Slots with:

##### Mellenox ConnectX-4 Lx

Port 1 is `vmbr0`'s uplink, port 2 is the Ceph cluster network. Both are pinned by
MAC to `cx4p0` and `cx4p1` so a slot change can't rename them — see
`pve_pin_network_interface_pins` in [its host_vars](../ansible/host_vars/nas-host-01/vars.yaml).
That pinning is what let this card move slots without renaming the interfaces.

##### 2x Intel Optane P1600X - 118 GB

#### PCIE4

##### Nvidia RTX A4000

Passed to media-01 — see [media-01 VM Passthrough](#media-01-vm-passthrough). The link trains at
x16 (max 16.0 GT/s x16). At idle the NVIDIA driver drops it to 2.5 GT/s, and the width stays x16.

It moved here from PCIE2 on 2026-12-07 for the bandwidth: Strata on media-01 streams MoE experts
to it over this link (`research/strata-host/README.md`). In PCIE2 the selection jumpers held it at
x8.

**Under Strata's load it trains at Gen4 x16, and on its own fan curve it runs at its 90 °C thermal
target.** Measured on 2026-12-07/08 over seven Strata benches
(`tasks/2026-12-07-strata-x16-perf.md`), sampled every 2 s:
- The link read gen 4, x16 in all 678 samples at ≥ 10% utilization.
- The card averaged 87.9-90.0 °C per bench and peaked at 95 °C. The driver's thresholds: target
  90 °C, max operating 98, slowdown 100, shutdown 103.
- SW thermal slowdown was active in 52-69% of the load samples, 784 s by its counter over ~56 min.
  SW power capping ran for 800 s.
- HW slowdown never fired.
- Nothing was measured in PCIE2 to compare.

This is the media-01 half of the A4000 plan's R3. Its corrected-error half waits for 24 h of uptime
(`tasks/backlog.md`).

**Since 2026-12-17 NVFD runs its fan, and Strata's benches no longer make it throttle.** The card's
own curve stops short: at 93 °C it asked for 85-86%, while the driver slowed the clocks to get back
to 90 °C. The `nvfd` role on media-01 (`ansible/playbook-media-01.yaml --tags nvfd`, the points in
`ansible/host_vars/media-01/vars.yaml`) holds 30% up to 50 °C and then goes in a straight line to
100% at 75 °C. The card sat in PCIE5 from 2026-12-12 to 2026-12-19. Strata's benches, at ≥ 10%
utilization:

| | own curve, PCIE4, 2026-12-07/08 | own curve, PCIE5, 2026-12-12 | NVFD, PCIE5, 2026-12-17 | NVFD, PCIE4, 2026-12-19 |
|---|---|---|---|---|
| benches | 7 | 3 | 3 | 3 |
| SW thermal slowdown | 52-69% of samples | 45-70% | none | none |
| mean | 87.9-90.0 °C | 88.6-90.5 °C | 74.5-76.1 °C | 79.4-80.6 °C |
| peak | 94-95 °C | 94 °C | 80 °C | 86 °C |
| air at the cards (Card Side Temp) | 40.3 °C | 38.7 °C | 34.7 °C | 38.7 °C |

- **Each set differs from the one before in more than one way,** so the table doesn't say what any
  one change is worth. From 2026-12-17 to 2026-12-19: the slot, the fans at the back of the PCIe
  slots (FAN3), Strata's build, and air at the cards 4 °C warmer. In both NVFD sets the card spent
  ~97% of its load at its 140 W power cap.
- **These loads are short,** under three minutes each, with the fan at 100% for most of them. They
  ended at 78-79 °C in PCIE5 and 84-85 °C in PCIE4, still warming by about 1 °C a minute. A long
  load hasn't been measured, and in PCIE4 it may reach the 90 °C target.
- **It follows with a delay.** NVFD looks every 5 s and the fan takes 6-10 s to reach a new speed.
- **At idle** in PCIE5 it sat at 50-51 °C with the fan at 30-32%.
- **If NVFD stops,** the card is back on its own curve.

#### PCIE3

##### Intel Arc B580

Passed to media-01 — see [media-01 VM Passthrough](#media-01-vm-passthrough). The slot link
trains at Gen4 x8.

**`lspci` on the GPU always reads 2.5 GT/s x1 with `EqualizationComplete-`, and that is
normal.** The card has its own PCIe switch between the slot and the GPU. The GPU function
(`8086:e20b`) and the switch's downstream port (`8086:e2f0`) report the switch-to-GPU link,
whose maximum is also 2.5 GT/s x1. The slot link is on the switch's upstream port (`8086:e2ff`),
the bridge directly under the root port. Equalization only runs at 8 GT/s and above, so it never
completes on a 2.5 GT/s link.

**The host must not runtime-suspend the card.** When the host's `xe` and `snd_hda_intel` own it,
they runtime-suspend it within seconds of boot. Its own PCIe switch and its root port (`c0:01.1`)
suspend with it. On some boots the card does not come back:
- `xe` logs `Unable to change power state from D3hot to D0, device inaccessible`, then
  `PL2 disabled for channel 0`, `energy read from pmt failed, ret -19`,
  `Runtime PM usage count underflow!` and `power interval read fail`.
- The whole card, switch included, is off the bus: config reads return `0xffffffff` and the root
  port shows `DLActive-`.
- VM 201's start then hangs in `xe`'s unbind, and so does a host reboot.

It happens across kernels and slots, and with the replacement 8-pin cable.

So both functions are bound to `vfio-pci` at boot with `disable_idle_d3`, by
`vfio_pci_early_bind` (`host_vars/nas-host-01/vars.yaml`). The host's `xe` never loads for the
card, and nothing on the host suspends it. Inside media-01 the guest's `xe` still
runtime-suspends the GPU, and the card survives that: while vfio holds it, the host keeps the
switch and the root port up.

**ATS is off on this host (`pci=noats`).** Bound at boot, the card does not answer the IOMMU's ATS
invalidations when VM 201 starts (`AMD-Vi: Event logged [IOTLB_INV_TIMEOUT device=…]` and
`Completion-Wait loop timed out`, for as long as the guest takes to boot), and the guest's `xe` then
fails to probe: `GT1: Force wake domain 0: wake. MMIO unreliable (forcewake register returns
0xFFFFFFFF)!`, error -110. With ATS off the IOMMU sends the card no invalidations. The card is the
only device here with the capability, so nothing else changes.

**Inside media-01 the card is kept awake, with its display probed.**
- **Sleep saves nothing here.** The guest's `xe` powers a card fully off (D3cold) only when the root port above it can
  cut power (Linux v7.0 `xe_pm_pci_d3cold_capable()`). Behind QEMU's root port the sleeping card sits in D3hot: the host
  reads it as `power_state` `D3hot`. Measured at nas-host-01's metered outlet (Home Assistant,
  `sensor.nas_host_01_outlet_power`), with the display probed, the host drew ~225 W whether the card slept between wakes
  or was held awake. Awake and idle, the card reports ~5 W (`energy1`, card) and ~0.6 W (`energy2`, pkg). Its energy
  counters overstate across sleep, so they don't measure D3hot.
- **Sleep costs a freeze.** Each run-time suspend or resume of the card in the guest froze QEMU for ~380 ms: reads of
  the raw virtual disk in the guest stalled, and reads of its zvol on the host did not. With VM 201's disks on
  iothreads, a card waking every few seconds still cost Strata's decode ~5.5%.
- **The rule:** `ansible/playbook-media-01.yaml` installs `90-b580-runtime-pm-on` (tag `b580-pm`), which sets the
  card's `power/control` to `on`. `xe` sets `auto` while it probes, after the device's add event, so the rule applies
  again on `bind`.
- **The display stays probed.** `xe.probe_display=0` was tried to stop DRM's connector polling, which woke a sleeping
  card every 10.24 s. It skips all of `xe`'s display init and power management (v7.0
  `drivers/gpu/drm/xe/display/xe_display.c`): no DMC firmware (`i915/bmg_dmc.bin`), so the display engine never
  reaches its low-power states. The host drew ~30 W more at the wall, asleep or awake. Tag `b580-display` now only
  keeps that option out of `/etc/modprobe.d/xe.conf`. With the card always awake, the polling wakes nothing.
- **Monitoring reads it.** Beszel and node_exporter read the card's sensors again. An `xe` hwmon read resumes a sleeping
  card (v7.0 `xe_hwmon_read()`), which doesn't matter while it stays awake.
- **Audio:** `snd_hda_intel` binds the card's HDA function through `xe`'s display audio component. With nothing plugged
  in, it finds no codecs.
- **Nothing is plugged into the card:** QSV uses its render node, and media-01's console is QEMU's emulated display
  (`bochs-drm`).

With the 8-pin unplugged the card does not enumerate at all.

#### PCIE2

Configured to be x8 by the selection jumpers above. Empty: the B580 in PCIE3 is dual-slot and
occupies this bracket.

#### PCIE1

##### Broadcom 9305-24i

Connected to the case backplane that all of the hard drives are connected to.

## Summary

- **CPU**: AMD EPYC 7282 — 16 cores / 32 threads
- **RAM**: 192 GB DDR4-3200 as 4× 32 GB + 4× 16 GB, all running at 3200 MT/s
- **BIOS**: 4.30 (2026-12-06). **BMC**: 03.08.00 (2026-12-05)
- **Hypervisor**: PVE 9.2.18, running kernel 7.0.14-15-pve, Ceph 20.2.4 tentacle (2026-09-10)
    - **7.0.14-16-pve is installed and on both ESPs**, so the next boot changes the kernel as
      well as applying the `memmap=` reservations below. Two variables, one reboot.

### VMs (as of 2026-09-10)

| VMID | VM | Status | vCPUs | RAM Allocated | Boot disk |
| --- | --- | --- | --- | --- | --- |
| 200 | nas-01 | running | 14 | 80 GB | 128 GB |
| 201 | media-01 | stopped | 24 | 64 GB | 192 GB (+ 640 GB scsi1) |
| 203 | network-03 | running | 2 | 4 GB | 64 GB (Ceph) |

**Totals when all three run**: 40 vCPUs allocated against 32 threads, 148 GB RAM of 188 GiB
usable.

The vCPU figure is **overcommitted on purpose and temporarily** — media-01 was widened from
16 to 24 for a one-time job and gets narrowed again. Do not treat 40/32 as the steady state.

**The headroom is thin.** 80 + 64 + 4 leaves about 40 GiB for the host. That is enough for PVE
and a healthy `ceph-mon`, but not for a monitor that has grown during a cluster rebuild — one
reached 46 GB on 2026-09-09 and the OOM killer took both guests. Watch monitor memory whenever
the cluster is degraded, and do not raise guest memory further.

## BIOS settings

BIOS 4.30. These are the settings that differ from the BIOS's own defaults: after a BIOS update
that resets to defaults, set them again in setup.
- **Source:** the BIOS's own upload to the BMC (Redfish `Systems/Self/Bios`, 2026-12-07) against
  4.30's attribute registry, which carries the defaults. Of 732 comparable settings, 29 differ:
  the 24 in the two tables (the Slot OpROM row is two) and the 5 under "Not settings".
- **Set them in setup, not on the BMC's BIOS page:** see "The BMC's copy of the BIOS".

### Settings the host depends on

| setting | where | set to | default | why |
| --- | --- | --- | --- | --- |
| IOMMU | AMD CBS → NBIO Common Options | Enabled | Disabled | PCI passthrough to nas-01 and media-01 |
| PCIE5 Link Width | Chipset Configuration | x8x4x4 | x16 | the splitter card |
| PCIE6 Link Width | Chipset Configuration | x4x4x4x4 | x16 | the Hyper M.2 card |
| PCIE7 Link Width | Chipset Configuration | x4x4x4x4 | x16 | the U.2 adapter |
| Ac Loss Control | AMD CBS → FCH Common Options | Always On | Always Off | see AC loss, below |
| Wait For BMC | Server Mgmt | Disabled | Enabled | never enable on this BMC: see "Two settings that must be left as they are" |
| Re-Size BAR Support | PCI settings | Enabled | Disabled | inferred: the Arc B580 |
| Primary Graphic Adapter | Chipset | Onboard | PCI Express | console on the BMC's VGA, not on a passthrough GPU |
| SR-IOV Support | Chipset Configuration | Enabled | Disabled | not recorded; nothing in this repo uses SR-IOV |
| DRAM scrub time | AMD CBS → DF Common Options → Scrubber | 24 hours | Auto | Auto runs a 4 h 35 min pass on this board: see "Keeping the SEL usable". Set in setup on 2026-12-07; staged through the BMC on 3.90, it never applied |
| Enable AER Cap | AMD CBS → NBIO Common Options | Enabled | Auto | ACS needs it: ACS Enable's help reads "AER must be enabled for ACS enable to work" |
| ACS Enable | AMD CBS → NBIO Common Options | Enabled | Auto | one IOMMU group per root port, so a passthrough start takes only its own devices: see "Resource mappings" |
| PCIe ARI Support | AMD CBS → NBIO Common Options | Enabled | Disabled | set together with ACS on 2026-12-07; whether ACS needs it is untested |
| Boot option priorities | Boot | Linux Boot Manager on each rpool ESP, then the two ESPs' fallback `UEFI OS` entries, then the EFI shell; every later option Disabled | — | with the other NVMe drives' options enabled, 4.30 put them first and found no boot device |

**The NBIO rows.**
- On 3.90 the three NBIO settings sat at their defaults, and the IOMMU groups were split anyway.
- On 4.30, Auto left the root ports without AER, and the groups merged.
- A ROMED8-2T Proxmox passthrough guide sets PCIe ARI Support to Disabled. Here passthrough works with it Enabled,
  so it is the first thing to try if a passed-through device misbehaves.

**The boot entries.** The 2026-12 flashes and CMOS clear wiped the Linux Boot Manager entries. The
`UEFI OS` ones came back by themselves, and the host booted from them. `proxmox-boot-tool reinit`
recreates the Linux Boot Manager entries: it runs `bootctl install` on each ESP, which puts its
entry at the top of the boot order.

### Preferences

| setting | where | set to | default | note |
| --- | --- | --- | --- | --- |
| Global C-state Control | AMD CBS → CPU Common Options | Enabled | Auto | power saving |
| DF Cstates | AMD CBS → NBIO Common Options → SMU Common Options | Enabled | Auto | power saving; set 2026-12-07 |
| OC Mode | AMD CBS → CPU Common Options | Customized | Normal Operation | every option under it is at its default |
| Slot OpROM: PCIE1, PCIE5 | CSM / slot OpROM | Disabled | Auto | the HBA and the splitter (ConnectX-4, P1600Xs). The other slots stay at Auto; on 3.90, PCIE2/M2_1, PCIE6 and PCIE7 were Disabled too |
| Boot option filter | CSM | UEFI only | UEFI and Legacy | the host boots UEFI (systemd-boot); set 2026-12-07 |
| Full Screen Logo | Boot | Disabled | Enabled | POST messages shown |
| Super IO serial port | Super IO Configuration | 2F8h/IRQ3 | 3F8h/IRQ4 | serial console; see below |
| Terminal Type | Serial Port Console Redirection | VT100 or VT100+ | VT-UTF8 | serial console; see below |
| Sata1 SGPIO | AMD CBS → FCH | Auto | Disabled | the drives are on the HBA, not onboard SATA |

**The two serial rows.** Nothing in this repo sets up a serial console.
- Neither P3.90's nor 4.30's registry lists 2F8h/IRQ3 for the serial port, only 3F8h/IRQ4 and
  3E8h/IRQ4. 4.30's setup offers it anyway: it was set there on 2026-12-07, after a CMOS clear.
- Terminal Type is VT100 or VT100+. The registry gives both options the value name `TER001VT100`,
  so Redfish cannot tell which is set; setup shows it.

**Not settings.** Five more also differ, and the BIOS and BMC fill them in themselves:
- the Redfish host interface's IP, mask and port (169.254.0.17/16, 443);
- "Combo CBS";
- "Manual setting IPMI LAN", which reads "No change", not one of its options (No, Yes). A reset
  makes it No, which its help text says means the BMC's address follows DHCP. The BMC keeps its
  address either way: the network inventory (`network-inventory/`) gives it a DHCP reservation.

**AC loss.** Three settings touch it:
- **AMD CBS "Ac Loss Control" = Always On** is the one in the table. A reset to defaults turns it
  to Always Off.
- **ASRock's "Restore AC Power Loss"** stays at its default, "No change". By its name, that
  leaves the BMC's own policy as it is.
- **"Restore On AC Power Loss"** stays at its default, Last State.

The BMC's own power restore policy is always-on (`ipmitool chassis status`). It lives in the BMC,
so a BIOS update does not reset it.

**Where.** The 2020 manual documents Chipset Configuration (§3.3.2), Super IO (§3.3.6), Serial
Console (§3.3.7), Server Mgmt (§3.4) and Boot (§3.6). The AMD CBS paths, IOMMU, Re-Size BAR and
Primary Graphic Adapter are not in it; their places come from the setting names. Slot OpROM's
comes from the registry, which lists the slot OpROMs right after CSM.

### Firmware updates

[docs/nas-host-01-firmware-update.md](../docs/nas-host-01-firmware-update.md) is the procedure,
with what went wrong in 2026-12 and what fixed it. In short: update the BMC with Redfish left out
of its preserved configuration, and plan a physical CMOS clear with every BIOS update.

### The BMC's copy of the BIOS

At every POST the BIOS syncs with the BMC over the Redfish host interface, the BMC's virtual USB
NIC (169.254.0.17). It applies settings staged on the BMC, uploads its own settings, its setup
pages and the hardware inventory, and marks the sync complete. The BMC web UI's BIOS settings page
and Redfish `Systems/Self/Bios` show what the last completed sync uploaded.
- **From the BMC 3.08 upgrade (2026-12-05) to 2026-12-07, no sync completed.** The BIOS re-posted
  the whole inventory at every POST, one request every ~5 s, which made POST about 13 minutes. The
  BMC went on showing 3.90's settings, and its BIOS page showed memory channel G disabled, from
  before the 2026-05-11 fix. The DRAM scrub time staged there never applied. The likely cause: the
  upgrade kept 2.02's Redfish data.
- **The fix:** Maintenance → Restore Factory Defaults with every item ticked except Redfish ("The
  following checked configurations will be preserved through the restore operation"). The next
  boot uploaded everything once and reached the boot loader in under 2 minutes.
- Those ticks come from the Preserve Configuration page, which BMC firmware flashes also use.
  Redfish stays unticked there, so a BMC flash starts the Redfish data clean.
- The BMC's event log no longer records the syncs. Its audit log (`Managers/Self/LogServices/AuditLog`)
  does, as `in-band-user` from 169.254.0.18.
- The BMC's BIOS page stages a change for the next POST (not tried since the fix). Before rebooting
  after any change there, compare `Bios/SD` with `Bios`: Auto in one of the NBIO rows above merges
  the IOMMU groups.

## Use

### Host

- Proxmox boot drives - ZFS RAID 1
    - 2x Intel Optane P1600X - 118 GB
- Proxmox storage
    - Intel Optane 905P - 1.5 TB
- Proxmox Ceph storage
    - Intel Optane 905P - 960 GB

### nas-01 VM Passthrough

All conventional PCI passthrough — no `pcie=1`.

| `hostpciN` | Mapping | Device | Serial | Role |
| --- | --- | --- | --- | --- |
| `hostpci0` | `broadcom_9305_24i` (`rombar=0`) | Broadcom/LSI SAS3224 (9305-24i HBA) | — | All SATA HDDs — ZFS tank data + snapraid/mergerfs pool |
| `hostpci1` | `solidigm_p44_pro_1` | Solidigm P44 Pro 2 TB | `SDC1N403710501322` | ZFS sink pool |
| `hostpci2` | `solidigm_p44_pro_2` | Solidigm P44 Pro 2 TB | `SJC1N5037101A1H3A` | ZFS sink pool |
| `hostpci3` | `samsung_980_pro_1` | Samsung 980 Pro 2 TB | `S6B0NU0W402398J` | ZFS sink pool |
| `hostpci4` | `samsung_980_pro_2` | Samsung 980 Pro 2 TB | `S6B0NU0W400960M` | ZFS sink pool |
| `hostpci5` | `skhynix_pe6011` | SK hynix PE6011 / HPE VK003840KWWFP 3.84 TB | `KIB4T0001I0204T31` | Staging/temp |
| `hostpci6` | `intel_p1600x_1` | Intel Optane P1600X 118 GB | `PHOC150200LL118B` | ZFS tank metadata special device |
| `hostpci7` | `intel_p1600x_2` | Intel Optane P1600X 118 GB | `PHOC150201CU118B` | ZFS tank metadata special device |

`rombar=0` hides the HBA's SAS boot BIOS from the guest. nas-01 boots from a virtual
disk, never from the HBA.

`usb0` is `host=0781:5580`: the 64 GB SanDisk Extreme USB drive with Ventoy, by USB ID, so it works in
any port and comes back each time it is plugged in. nas-01 keeps its ISOs current
(`distro_iso_feed_copy`). While nas-01 runs, the host can't use this drive, or another one with the same
ID. `pve_vm_usb` owns the line; the declaration is in `ansible/host_vars/nas-host-01/vars.yaml`, the tag is
`vm_usb`.

- ZFS Mirror Pool (tank) - 16 TB
    - 4x WD shucked white-label 8 TB (`WD80EMAZ` x2, `WD80EZAZ` x2)
    - 2x Intel Optane P1600X - 118 GB as [ZFS mirrored metadata special device](https://forum.level1techs.com/t/zfs-metadata-special-device-z/159954)
- ZFS Mirror Pool (sink) - 4 TB
    - 2x Solidigm P44 Pro - 2 TB
    - 2x Samsung 980 Pro - 2 TB
- Staging/Temp data
    - HPE VK003840KWWFP (Rebranded SK Hynix PE6011) - 3.84 TB
- Snapraid/mergerfs Pool
    - Data Disks — 12
        - 3x WD Easystore shucked - 18 TB
        - 2x Seagate Exos X20 (Refurbished) - 18 TB
        - 1x Seagate Exos X18 (Refurbished) - 18 TB
        - 4x WD Easystore shucked - 14 TB
        - 1x Seagate Exos X18 (Refurbished) - 14 TB
        - 1x Seagate Exos X16 (Refurbished) - 14 TB
    - Parity Disks
        - 1x Seagate BarraCuda - 24 TB
        - 1x Seagate Exos (Refurbished) - 22 TB

### media-01 VM Passthrough

All use `pcie=1` (the VM is `q35`).

| `hostpciN` | Mapping | Device | Role |
| --- | --- | --- | --- |
| `hostpci0` | `nvidia_rtx_a4000` | Nvidia RTX A4000 | Transcoding, AI inference (CUDA) |
| `hostpci1` | `intel_arc_b580` | Intel Arc B580 | Transcoding (QSV/VA-API) |
| `hostpci2` | `intel_arc_b580_audio` | Intel Arc B580 HDA | Rides along with the B580 |

**The A4000 passes as GPU only.** Its mapping is function-scoped rather than function-less, so
the card's HDA on function `.1` is *not* attached and sits unmapped on the host. `lspci` inside
media-01 shows the A4000 with no NVIDIA audio device.

The B580's GPU and HDA sit on different buses with different device IDs and cannot share one
mapping, which is why there are two. Inside media-01 the Arc is `02:00.0`, the address
`playbook-media-01.yaml` names it by (`/dev/dri/by-path/pci-0000:02:00.0-render`).

Both B580 functions are already on `vfio-pci` when VM 201 starts: `vfio_pci_early_bind` binds
them at boot (see [PCIE3](#pcie3)). The A4000 is not in that list.

### Resource mappings

Every passed-through device on this node goes through a named PCI resource mapping
in `/etc/pve/mapping/pci.cfg` rather than a raw `hostpci` address. Naming is
`<manufacturer>_<model>`, lowercased, non-alphanumerics folded to `_`, with a
numeric suffix only where the chassis holds more than one of a model.

A mapping records the device's `id`, `subsystem-id` and `iommugroup` and refuses to
start the VM if any stops matching. A raw address gets no identity check — it fails
only if the address is empty, and otherwise passes whatever now sits there.

| Mapping | Topology | ID | Subsystem-ID | Consumer |
| --- | --- | --- | --- | --- |
| `nvidia_rtx_a4000` | `0000:40/03.1/00.0` | `10de:24b0` | `1028:14ad` | media-01 |
| `intel_arc_b580` | `0000:c0/01.1/00.0/01.0/00.0` | `8086:e20b` | `1849:6021` | media-01 |
| `intel_arc_b580_audio` | `0000:c0/01.1/00.0/02.0/00.0` | `8086:e2f7` | `1849:6021` | media-01 |
| `broadcom_9305_24i` | `0000:80/03.1/00.0` | `1000:00c4` | `1000:31a0` | nas-01 |
| `skhynix_pe6011` | `0000:80/01.4/00.0` | `1c5c:2429` | `1590:02d0` | nas-01 |
| `solidigm_p44_pro_1` | `0000:c0/03.1/00.0` | `025e:f1ac` | `025e:f1ac` | nas-01 |
| `solidigm_p44_pro_2` | `0000:c0/03.2/00.0` | `025e:f1ac` | `025e:f1ac` | nas-01 |
| `samsung_980_pro_1` | `0000:c0/03.3/00.0` | `144d:a80a` | `144d:a801` | nas-01 |
| `samsung_980_pro_2` | `0000:c0/03.4/00.0` | `144d:a80a` | `144d:a801` | nas-01 |
| `intel_p1600x_1` | `0000:00/01.3/00.0` | `8086:2525` | `8086:380a` | nas-01 |
| `intel_p1600x_2` | `0000:00/01.4/00.0` | `8086:2525` | `8086:380a` | nas-01 |

The PCI address and IOMMU group are deliberately not tabulated: they are what changes, and the
`pve_pci_mapping` role writes them from the topology on every run. Read the live values with
`pvesh get /cluster/mapping/pci --output-format json`. "Topology" is the position in the PCIe
tree with bus numbers dropped — `readlink -f /sys/bus/pci/devices/<addr>`, keep the
`device.function` of each hop. Root-port numbers are fixed by the silicon; bus numbers are not.

**Every IOMMU group that holds a passed-through device must hold nothing the host uses.**
- At VM start PVE binds the whole group of each `hostpciN` device to `vfio-pci`, not just the device (qemu-server
  `PCI.pm` → `PVE::SysFSTools::pci_dev_group_bind_to_vfio`). The mapping check doesn't catch a shared group: it only
  compares the group number.
- The groups split per root port only with ACS on (see "BIOS settings").
- On 2026-12-07, BIOS 4.30 at its defaults merged them, and nas-01's start took the host's own devices:
  - both 905Ps went with the PE6011. pve-optane-01 suspended, and osd.2 lost its disk;
  - the ConnectX-4 went with the P1600X, and vmbr0 and the Ceph link went down.
- After any BIOS change, boot with start-at-boot off for 200 and 201. `scripts/pve-offline-node-onboot.sh` sets that
  while the node is down. Then read `/sys/kernel/iommu_groups/*/devices` before starting them.

**A mapping does not establish instance identity for the Optanes.** All four P1600X
report the same `id` and `subsystem-id`; only `iommugroup` differs, and group numbers
are renumbered by any topology change. Two of the four are the host's `rpool` boot mirror in the
onboard M.2 slots, under root ports `00:03.5` and `40:01.1`; the two passed-through ones sit on
the PCIE5 splitter under `00:01.3` and `00:01.4`, so the topology cannot reach an `rpool` drive.
`intel_p1600x_1` is `PHOC150200LL118B` and `intel_p1600x_2` is `PHOC150201CU118B`.

Serials are readable from the host only while the guests are stopped, since the drives are
otherwise bound to `vfio-pci`. With nas-01 running, read them inside the guest and join to host
addresses through the live QEMU command line.

Working with mappings:

- Create via `pvesh create /cluster/mapping/pci` or the GUI, passing `id`,
  `subsystem-id` and `iommugroup` explicitly. `pvesh` does not read them from sysfs
  and they are optional in the schema, so a mapping created without them is accepted
  and then dies at every `qm start` with `missing expected property 'iommugroup'`.
- There is no rename API — renaming means create-new, re-point the VM, delete the old.
- `delete` has no in-use guard; deleting a mapping a VM still references leaves it
  unbootable.

**Mappings and the VMs' `hostpci` lines are managed by Ansible** since 2026-09-09:
`pve_pci_mapping` owns this node's entries in `pci.cfg`, `pve_vm_hostpci` owns the `hostpciN`
lines on VMs 200 and 201, and `textfile_collector_pve_pci_mapping` exports
`pve_pci_mapping_check_ok{mapping}` for Grafana (`rules-pve-pci-mapping.yaml`). The declaration
is in `ansible/host_vars/nas-host-01/vars.yaml`; the playbook is
`playbook-prod-proxmox-cluster.yaml --tags pci_passthrough --limit nas-host-01`. Each role's
README has the traps. The old `broadcom_9305_24e` name was deleted the same day, after VM 200
was re-pointed to `broadcom_9305_24i`.

### Why the enumeration changes

The mechanism, consistent across every boot on record:

> "Onboard LAN1/LAN2 Disabled" is applied at POST on a **cold power-on**, and only if the BMC
> is ready at that moment. On a warm reset the previous hide state persists. A cold power-on
> that starts while the BMC is still initialising leaves the X550 at its hardware default,
> enabled, under root port `40:01.3` at bus 42: every bus below it on root bus 40 shifts by two
> (the Optanes `46/47` → `48/49`, the BMC's VGA lands on `46:00.0`) and every IOMMU group after
> it shifts by three (`nvidia_rtx_a4000` 97 → 100).

On BMC firmware 2.02 the POST-time marker was the BIOS's own SEL entry `System Firmwares |
Unrecoverable video controller failure`: the VGA is inside the same AST2500 as the BMC. It no
longer marks that boot. Since the 3.08 upgrade (2026-12-05) the BIOS logs a pair of them on nearly
every POST, with the BMC ready, and the host boots normally. The kernel-side marker still holds:
`ipmi_si … BMC returned incorrect response` instead of `Found new BMC` at boot; the collector
exports it as `pve_pci_mapping_bmc_kcs_ok`.

What makes that boot happen, in order: a spurious `CPU_THERMTRIP` (asserted 2026-09-09 18:17 with
the CPU at 34 °C by both the BMC and k10temp — a hardware fault on the THERMTRIP path, socket
first suspect given the May-11 contamination) powers the host off; the BMC (fw 2.02) hangs or
restarts — six self-restarts in the twelve days to 09-09 and one hour-long hang; and the BMC's
`always-on` power restore policy powers the host back on the instant the BMC comes up, before
its host interface does. The 2026-08-28 event had the same shape (host off 16:19, BMC reboot
16:26, power-on at BMC boot 16:28, kernel's first IPMI exchange failed).

Open follow-up, not Ansible: reseat/inspect the CPU for the THERMTRIP. The BMC is on 03.08.00
since 2026-12-05. Onboard LAN1/LAN2 are Enabled, the hardware default, so a BIOS that skips the
setting lands on the same enumeration as one that applies it.

A reboot here stalls every Ceph-backed guest unless the cluster has three monitors in quorum, so
check `ceph -s` before taking the host down.

Two settings that must be left as they are:

- **The BMC's power restore policy stays `always-on`.** Last State would stop the BMC's own
  restart from powering the host on, but this host is a NUT client of the rack UPS, so a sustained
  outage ends in a clean shutdown — and Last State would then leave it powered off when mains
  returned, needing a walk to the rack.
- **Do not enable `Server Mgmt → Wait For BMC`.** See the warning under [Motherboard](#motherboard):
  this board's predecessor would not boot at all once its BMC died with that setting on. This
  BMC restarts itself every couple of days, so enabling it would trade a rare enumeration flip
  that one playbook run fixes for a regular hard-down.

**Keeping the SEL usable.** The event log holds 3,639 entries (65,502 bytes). Once it was full,
BMC firmware 2.02 dropped every new event. Firmware 3.08 (since 2026-12-05) has not had a full log
yet.
- It filled on 2026-11-07 and recorded nothing for 20 days, including the 2026-11-26 power-off.
- On 2.02 the web UI's Circular Storage Policy did not change that: once set on the full log, no
  record was added or overwritten.
- So the log is cleared by hand: BMC web UI → Logs & Reports → IPMI Event Log → Clear Event Logs.
- `ipmi-sel-nearly-full` warns at 20 % free. It is in `rules-ipmi.yaml`, fed by the exporter's
  `sel` collector.

What writes it: the BIOS's SMI handler, one entry for every corrected error it handles. It is
firmware-first: `PCI PERR` for PCIe, `Correctable ECC` for memory. POST adds boot markers. Measured
over 2026-09-09 to 11-07, all 3,639 entries:
- 68 % `PCI PERR` from one link, root port `c0:03.4` (see PCIE6);
- 30 % correctable ECC. The patrol scrubber keeps finding the reserved bad blocks (MCA status
  `Scrub`), which `memmap=` cannot stop;
- 49 boot markers;
- nothing else.

`pcie_aer_cor_mask` masks that link's corrected Receiver Errors at the device, from boot, before
the guests start. The firmware no longer sees them.
- BadTLP, BadDLLP, replay and uncorrectable errors on it stay reported.
- Each boot still adds a burst from it, logged during link training before the mask is set.
- `textfile_collector_pcie_aer` exports every device's AER counters and the masked errors, and
  `rules-pcie-aer.yaml` alerts on them.
- What still fills the log is mostly correctable ECC: about 11 a day from the 2026-10-08 boot to
  11-07, and 5–7 a day in November.
- **That ECC is one error per patrol-scrub pass.** With DRAM scrub time on Auto, the pass was
  4 h 35 min 15 s, and each pass logged one corrected error from the reserved DDR4_A1 block at
  page `0x17fcb0`. At 24 hours (see "BIOS settings") that should fall to about one a day. A boot
  also adds 40–200 entries from the masked link's training, which the mask cannot stop, since it
  is set only once the OS is up.

rasdaemon's duplicate OEM record for each AER event is blocked by `rasdaemon_block_ipmitool_sel`,
which sandboxes `ipmitool` away from that one service. A `PATH` override would not do it: it would
break the uncorrectable-error trigger script, which inherits only `PATH`.

Lowering PCIe link speed to stop the errors is available for the A4000's slot, which holds nothing
else, but **not** for the Hyper M.2 slot: all four drives there are sink-pool mirror legs, so
slowing any of them caps the mirror it belongs to.

### Corrected memory errors

`DDR4_A1` and `DDR4_B1` log corrected single-bit ECC errors continuously — a small set of stuck
cells, stable since May and not spreading. There has never been an uncorrected, uncorrectable or
deferred error, and these are **not** the cause of the shutdowns below.

The `Over` flag in `MC17_STATUS[Over|CE|…]` looks like "errors arriving faster than they can be
corrected" and is not: it means the logging undercounts, because firmware reports only every
tenth corrected error (`mce: HEST corrected error threshold limit: 10`). ECC corrects a
single-bit error however fast the next one arrives.

The failing pages are three 32 KiB aligned blocks plus two single pages rather than scattered
cells, so whole blocks are reserved — 104 KiB of 188 GiB:

    memmap=32K$0x17fcb0000 memmap=32K$0xa40fa8000 memmap=32K$0xa6a890000
    memmap=4K$0x6ad451000  memmap=4K$0x2961ceb000

Declared in `ansible/host_vars/nas-host-01/vars.yaml`, written to `/etc/kernel/cmdline` by
`kernel_parameters`, effective at boot.

**Do not replace this with rasdaemon's soft-offline.** The kernel refuses it on this host —
`thp split failed` for pages inside a transparent huge page, `unhandlable page` for others.

Check it with `grep -o 'memmap=' /proc/cmdline | wc -l` = 5 and the ranges absent from
`/proc/iomem` as `System RAM`. Neither `ras-mc-ctl --summary` nor `HardwareCorrupted` reports anything here:
rasdaemon cannot subscribe to `ras:memory_failure_event` on this kernel, and a `memmap=`
reservation is never handed to the allocator so nothing is poisoned.

### Shutdowns

The host cuts its own main power without warning. Recorded: 2026-06-29 23:15, 08-28 16:19,
09-09 18:17, 10-08 15:09 and 11-26 19:52. It also happened before 2026-05-11, which is where the
retained journals and rasdaemon's records begin.

All five: the journal stops mid-stream with no shutdown, and the platform stays latched off until
an AC cycle.

Where it was measured, the same picture each time:
- **10-08 and 11-26:** the host idle, the UPS on line, no other machine affected, the standby
  rails up;
- **09-09, 10-08 and 11-26:** every BMC voltage rail flat to the last sample, and temperatures
  normal.

The BMC itself stayed up and reachable on 10-08 and 11-26. On 08-28 it rebooted, and on 09-09 it
hung for an hour.

On that evidence it is not heat, load, mains or memory. Memory has only ever logged corrected
errors: see "Corrected memory errors".

`THERMTRIP` is not the common cause:
- the BMC logged a `CPU_THERMTRIP` only on 09-09;
- on 10-08 it logged nothing, with the event log at 62 %;
- on 11-26 it could not log, because the log was full;
- the 2026-05-11 CPU reseat did not stop the power-offs.

What has stayed constant since before May:
- the PSU, a Seasonic PRIME TX-850 from March 2020;
- the board: the VRM and the power-fault latch;
- the CPU.

BMC firmware 2.02 was constant through all five; it is 03.08.00 since 2026-12-05, so a power-off
from now on rules out firmware 2.02 as the cause.

A PSU protection latch-off and a board power-fault latch look the same in every durable log. What
separates them is `chassis status` (Main Power Fault, Power Overload, Last Power Event):
- it has to be read out-of-band before AC is removed, because removing AC resets it;
- the BMC user guide's Power Control page lists power actions only, so the web UI probably can't
  show it;
- Prometheus's IPMI exporter keeps only power, drive and cooling state.

So docker-01 reads `chassis status` out-of-band every 30 s (`textfile_collector_bmc_chassis_status`).
- It keeps the result as `bmc_chassis_status*` metrics and as a journal line on every change.
- `bmc-chassis-fault-latched` pages, naming the bit, when a fault bit is set.
- It records only while the BMC itself answers. The BMC did on 10-08 and 11-26, but not on 09-09.
- Whether this BMC sets the fault bits at a power-off at all is unknown until the next one.

A PSU swap is the next test. If the power-offs continue on a different PSU, the PSU itself is
cleared.

## PVE storages

| Name | Type | Backing |
| --- | --- | --- |
| `local` | dir | rpool |
| `local-zfs` | zfspool | rpool |
| `local-zfs_pve-optane-01` | zfspool | `pve-optane-01` — the 1.5 TB 905P. VM root disks for nas-01 and media-01 |
| `pve_pool` | rbd | Ceph, across all three OSDs. network-03 and every vm-host-0x guest |
| `pve_cephfs` | cephfs | Ceph |
| `nas-01_proxmox` | cifs | An SMB share back from nas-01 |
| `backup-01_pbs_nas-host-01` | pbs | backup-01, active |
| `backup-01_pbs_vm-host-01`, `backup-01_pbs_vm-host-02` | pbs | Restricted to their own node via `nodes=`, so `pvesm status` here reports them disabled |
