# Dell OptiPlex 3070 Micro: what Dell documents

Researched 2026-12-18 (web). **[I]** marks inference.

How the sources were read:
- dell.com refuses automated fetches, so its pages were read in a browser.
- The 2019 Rev. A00 PDFs came from distributor mirrors.
- The service manual is the owner's copy.

## Board, chipset, BIOS

- **Chipset: H370** (Setup and Specifications; Dell spec sheet). The 5070 and 7070 Micro use Q370.
- **Socket:** not stated by Dell. [I] LGA1151, from the 8th- and 9th-gen desktop CPUs it lists.
- **One BIOS** covers the 3070 Micro, SFF and Tower (compatible systems on the 1.35.0 download
  page).
- **Shared regulatory model:** the 3070, 5070 and 7070 Micro are all D10U (service manuals).

## Processors Dell lists for the 3070 Micro

All are 35 W T parts (processor page, Micro column):
- **9th gen:** Celeron G4930T, Pentium G5420T and G5600T, i3-9100T, i3-9300T, i5-9400T, i5-9500T,
  i7-9700T.
- **8th gen:** Celeron G4900T, Pentium G5400T and G5500T, i3-8100T, i3-8300T, i5-8400T, i5-8500T,
  i7-8700T.
- **Not listed:** the i5-9600T, the i9-9900T, and every 65 W part.
- The 2019 Rev. A00 PDF has no Micro mark on the i5-9500T. The current page and the spec sheet
  have one.

Siblings of the same generation:
- **5070 Micro:**
  - T parts only, adding the i5-9600T. No i9.
  - Its Micro adapter is 90 W, specified for a 35 W CPU (spec sheet).
- **7070 Micro:**
  - The 65 W parts, i3-9100 through i9-9900, as well as the T parts, including the i9-9900T.
  - Dell's power page: systems with a 65 W CPU ship with the 130 W adapter, and 35 W systems with
    90 W.

## Memory

- DDR4 runs at 2666 with an i5 or i7, and at 2400 with an i3, Pentium or Celeron (memory page).
- 2 SO-DIMM slots. The documented maximum is 16 GB per slot, 32 GB in all.
- vm-host-02 has run 2 × 32 GB since 2026-12-18 (`tasks/2026-12-18-vm-host-02-ram-match.md`).

## Power adapter

- **Rating:** 65 W, 19.5 V, 3.34 A (power page). The spec sheet pairs it with a 35 W CPU.
- **No other adapter** is documented for the 3070 Micro.
- **Connector size:** not in any 3070 document.
- **Genuine 3070 Micro 65 W adapters,** per a Dell Community regular: G6J41 (Chicony) and MGJN9
  (Lite-On).
- **Adapter detection and its symptoms:** see [65w-cpus-and-power-limits.md](65w-cpus-and-power-limits.md).

## BIOS Setup options

Read from the Rev. A00 PDF (all 36 pages) and every option page of the current dell.com guide.
Both give the same list.

**Performance:**
- Multi Core Support (all cores, or 1, 2 or 3)
- Intel SpeedStep
- C-States Control
- Intel TurboBoost
- Hyper-Thread Control

**Power Management:**
- AC Recovery
- Enable Intel Speed Shift Technology
- Auto On Time
- Deep Sleep Control
- Fan Control Override (off by default; no further description)
- USB Wake Support
- Wake on LAN/WWAN
- Block Sleep

**Other sections:** General, System Configuration, Video, Security, Secure Boot, SGX, POST
Behavior, Manageability, Virtualization, Wireless, Maintenance, System Logs and Advanced
configuration (ASPM). None of them has a CPU power setting.

**There is no PL1, PL2, TDP, cTDP or Thermal Management setting.**
- The 5070 and 7070 Micro guides have the same Performance and Power Management tables.
- The 3080 and 7080 Micro guides have no such setting either.

## Dell Command | Configure

- **`ThermalManagement`** exists in the 5.x reference guide, with values Optimized, Cool, Quiet
  and UltraPerformance.
  - Whether the 3070 supports it: not found.
  - [I] No, since its Setup has no such option.
- **No CPU power-limit attribute.** None of the guide's 757 attribute titles matches power limit,
  PL1, PL2, TDP or watt, apart from one battery setting.
- **The CPU attributes that exist:** `--CpuCore`, `--TurboMode`, `--SpeedShift`, `--CStatesCtrl`,
  `--Speedstep`, `--FanCtrlOvrd`.

## BIOS releases

- **Latest: 1.35.0**, 2025-10-15, rated Critical.
  - It fixes DSA-2025-203 and DSA-2025-237, and adds the 2023 Secure Boot certificates.
  - Dell's catalog had nothing newer on 2026-12-18.
- **History:** 32 releases since 1.0.3 (2019-06-24).
- **Update path:** a BIOS older than 1.3.1 must go to 1.3.1 before 1.5.0 or later.
- **No release note** mentions processor support, microcode, TDP, power limits or thermal changes.
  [I] Every version runs the CPUs Dell lists.
- **vm-host-02's version** isn't recorded in the repo or RackPeek.

## The 35 W / 65 W heatsink note

- **What it says.** The owner's copy of the service manual (Rev. A01, August 2021, 90 pages) says
  on pages 41 and 43 that the heatsink takes four screws with a 35 W CPU and three with a 65 W CPU.
  - The step text reads "four three (M3)", an editing leftover.
  - dell.com's removing-heatsink and installing-heatsink pages carry the same note.
- **Where it comes from:**
  - The same sentence is in the 7070 Micro service manual, and the 7070 Micro did offer 65 W CPUs.
  - The 5070 Micro manual says four M3 screws, with no 65 W note.
  - The 3080, 5080 and 7080 Micro manuals say three screws, with no note.
  - No Dell document lists a 65 W CPU or heatsink for the 3070.
  - [I] The note was carried over from the 7070 Micro manual, which shares regulatory model D10U.
    A forum volunteer reports Dell copying 5060 Micro details into the 3060 manual the same way.
- **What else the manual has:**
  - Disassembly and diagnostics only; no BIOS option list.
  - Its error tables (pages 83–88) have no alert about processor power or the adapter. Their CPU
    entries are a generic CPU-failure LED code and a CPU-fan failure.
  - The processor steps (page 46) call for clean thermal paste before the heatsink goes back on.

## Sources

- OptiPlex 3070 Micro Setup and Specifications (dell.com):
  - [chipset](https://www.dell.com/support/manuals/en-us/optiplex-3070-micro/opti3070_micro_setiup_specs/chipset?guid=guid-f637df88-476e-4fe0-a0c6-8705eb009b88&lang=en-us)
  - [processor](https://www.dell.com/support/manuals/en-us/optiplex-3070-micro/opti3070_micro_setiup_specs/processor?guid=guid-72cc410a-de1d-44be-b12f-78ca48e7182a&lang=en-us)
  - [memory](https://www.dell.com/support/manuals/en-us/optiplex-3070-micro/opti3070_micro_setiup_specs/memory?guid=guid-e34c943c-4023-4f5b-a559-d2b5f4cf7604&lang=en-us)
  - [power](https://www.dell.com/support/manuals/en-us/optiplex-3070-micro/opti3070_micro_setiup_specs/power?guid=guid-d04c98ef-479a-4e48-b275-2ab4db5e6e04&lang=en-us)
  - [performance](https://www.dell.com/support/manuals/en-us/optiplex-3070-micro/opti3070_micro_setiup_specs/performance?guid=guid-6e753dd1-4d62-46a2-a6ce-fc72aaa0196a&lang=en-us)
  - [power management](https://www.dell.com/support/manuals/en-us/optiplex-3070-micro/opti3070_micro_setiup_specs/power-management?guid=guid-07fda33c-09d9-4a21-9de7-aac21764bb70&lang=en-us)
- The 2019 Rev. A00 Setup and Specifications PDFs for the 3070, 5070 and 7070 Micro, via
  distributor mirrors.
- Spec sheets (third-party copies):
  - [3070](https://vallalkozzdigitalisan.mkik.hu/dl/partners/319/dokumentum_4188_1.pdf)
  - [5070](https://storage.mtender.gov.md/get/6597ca5a-f4ac-4ad1-a19e-e6c5c0692c07-1589798998232)
  - [7070](https://redingtongroup.com/india/delltechnologies/files/optiplex_7070_spec_sheet.pdf)
- OptiPlex 7070 Micro Setup and Specifications:
  - [processor](https://www.dell.com/support/manuals/en-us/optiplex-7070-micro/opti7070_micro_setup_specs/processor?guid=guid-b3b806ec-2a86-4886-83e4-67fd488d767f&lang=en-us)
  - [power supply](https://www.dell.com/support/manuals/en-us/optiplex-7070-micro/opti7070_micro_setup_specs/power-supply?guid=guid-475c5c8b-0f34-45e9-a49f-b5ba4c3b27c3&lang=en-us)
- [Dell Command | Configure 5.x, ThermalManagement](https://www.dell.com/support/manuals/en-us/command-configure/dcc_5.x_ref_guide/-thermalmanagement?guid=guid-7605768c-2051-4f32-9ec9-94201b95b8ac&lang=en-us)
- BIOS:
  - [3070 BIOS 1.35.0](https://www.dell.com/support/home/en-us/drivers/driversdetails?driverid=KKWCT)
  - Release history from Dell's driver catalog on downloads.dell.com.
- Service manuals:
  - 3070 Micro: [removing heatsink](https://www.dell.com/support/manuals/en-us/optiplex-3070-micro/opti3070_micro_sm/removing-heatsink?guid=guid-aff2e57e-9682-4656-8efe-d5a7121a6920&lang=en-us)
    and [installing heatsink](https://www.dell.com/support/manuals/en-us/optiplex-3070-micro/opti3070_micro_sm/installing-heatsink?guid=guid-2248c235-e5c2-4121-bba2-f9796c8240ad&lang=en-us)
  - [7070 Micro](https://www.dell.com/support/manuals/en-us/optiplex-7070-micro/Opti7070_Micro_Service_Manual/Working-on-your-computer?guid=guid-7bf19010-aaf7-4a39-894a-646b3e2f0fc2&lang=en-us)
  - [5070 Micro](https://www.dell.com/support/manuals/en-us/optiplex-5070-micro/Opti5070_Micro_SM/Working-on-your-computer?guid=guid-7bf19010-aaf7-4a39-894a-646b3e2f0fc2&lang=en-us)
  - [3080 Micro](https://www.dell.com/support/manuals/en-us/optiplex-3080-micro/optiplex3080_micro_sm/Working-on-your-computer?guid=guid-9ccd6d90-c1d1-427f-9e77-d4f83f3ad2b6&lang=en-us)
  - [5080 Micro](https://www.dell.com/support/manuals/en-us/optiplex-5080-micro/optiplex_5080_micro_sm/Working-on-your-computer?guid=guid-9ccd6d90-c1d1-427f-9e77-d4f83f3ad2b6&lang=en-us)
  - [7080 Micro](https://www.dell.com/support/manuals/en-us/optiplex-7080-micro/optiplex7080_micro_sm/Working-on-your-computer?guid=guid-9ccd6d90-c1d1-427f-9e77-d4f83f3ad2b6&lang=en-us)
- The owner's copy of the OptiPlex 3070 Micro Service Manual: Rev. A01, August 2021, pages 41, 43,
  46 and 83–88.
- [Dell Community: genuine 3070 Micro adapters](https://www.dell.com/community/en/conversations/optiplex-desktops/processor-speed-locked-at-079ghz-same-with-base-speed/68a48e7ab5b9d658a1b26b65)
