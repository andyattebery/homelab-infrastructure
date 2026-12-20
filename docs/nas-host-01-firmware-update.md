# nas-host-01 BMC and BIOS firmware update

Procedure for updating the firmware of nas-host-01's ASRock Rack ROMED8-2T: the AST2500 BMC
(AMI MegaRAC) and the AMI BIOS. It follows the 2026-12-05 to 12-07 run, BMC 02.02.00 → 03.08.00
and BIOS P3.90 → 4.30, and keeps what worked. The working record is
`tasks/2026-12-05-nas-host-01-bmc-bios-upgrade.md`.

The settings to re-apply, and how the BIOS and BMC keep each other's data:
[nas-host-01.md](../hardware/nas-host-01.md), "BIOS settings" and "The BMC's copy of the BIOS".

## What went wrong last time

| update | what happened | what fixed it |
| --- | --- | --- |
| BMC, every configuration item preserved | The flash went fine. From then on the BIOS's Redfish sync with the BMC never completed: every POST took about 13 minutes, the BMC's BIOS page went stale, and settings staged there never applied. | Restore Factory Defaults with only Redfish unticked |
| BIOS, five times: 4.30 from the web UI with "Preserve BIOS configuration" on, then off twice; 3.90 with it off; 4.30 over Redfish with `"Config": 4` ("Overwrite BIOS settings") | Every POST hung: no setup, no network, Ctrl-Alt-Del ignored. A BMC cold reset and an AC cycle changed nothing. | A physical CMOS clear |
| BIOS 4.30 at its defaults, after the clear | The IOMMU groups merged, and nas-01's start took the host's own disks and network | ACS Enable, Enable AER Cap and PCIe ARI Support set to Enabled |

So: update the BMC with Redfish left out of its preserved configuration. Plan a CMOS clear with
every BIOS update: earlier BIOS updates on this board needed one too. Reaching the pad means
pulling the server and most of the PCIe cards.

## Prerequisites

- **The images:** from ASRock Rack's Download Center, the **ROMED8-2T** rows, not ROMED8-2T/BCM.
  Keep the running versions' images for a rollback.
- **The release notes, and reports on the exact BMC/BIOS pair.** In 2026-12, BMC 2.08 was skipped:
  with BIOS 4.x it breaks the BMC's BIOS page (45HomeLab forum, with 45Drives confirming).
- **The BMC admin login:** 1Password "nas-host-01 IPMI".
- **Ceph HEALTH_OK, with all three monitors in quorum.** Otherwise a reboot here stalls every
  Ceph-backed guest.
- **For a BIOS update:**
  - a window of hours with the host down;
  - physical access to the rack;
  - a monitor and a USB keyboard. At defaults the BIOS console is on a PCIe GPU, not the BMC's
    KVM.

## Phase 1: capture the before-state

1. BMC web UI → Maintenance → Backup Configuration → Check All → Download (guide §2.13.1). Keep the
   file private: it holds the account settings.
2. On nas-host-01, read-only:

   ```sh
   for c in "mc info" "sel info" "user list 1" "chassis status" "raw 0x3a 0xd9" "raw 0x3a 0xd7" "raw 0x3a 0xda"; do
     echo "### ipmitool $c"; sudo ipmitool $c
   done
   sudo ipmitool sdr elist | wc -l
   sudo efibootmgr
   sudo grep 'System RAM' /proc/iomem
   ```

   The `0x3a` reads are the fans' mode, saved duty and live duty (hardware doc, "Control").
3. For a BIOS update, also:
   - `ha-manager status` shows no HA guest on nas-host-01. If one is there:
     `ha-manager crm-command node-maintenance enable nas-host-01`.
   - If a newer kernel is installed but not running, reboot into it first. Otherwise a problem
     after the flash can't be pinned on the BIOS.

**Required artifact:** the capture, saved, for the later phases to compare against.

## Phase 2: the BMC (the host stays up)

1. Maintenance → Preserve Configuration (§2.13.10): every item ticked except **Redfish**, then
   Save. It has been set that way since 2026-12-07.
   - Why: in 2026-12 everything was preserved, and 3.08 kept 2.02's Redfish data. The BIOS↔BMC
     sync never completed again.
   - The BIOS rebuilds the Redfish data at the next POST.
2. Maintenance → Firmware Image Location (§2.13.2) reads "Web Upload during flash".
3. Maintenance → Firmware Update → Select Firmware Image → Start Firmware Update (§2.13.3).
   - Leave AC on. The host stays on.
   - The web session drops when the BMC restarts. Log back in once the page returns.
4. Verify against Phase 1:
   - `mc info` reads the new version.
   - These match: `user list 1`, the power restore policy (`always-on`), the fan reads and the
     sensor count.
   - The BMC still serves the Let's Encrypt certificate (`openssl s_client`). If not, restart
     `certbot-asrock-ipmi` on docker-01.
   - Prometheus `ipmi_up` = 1 for every collector, and the docker-01 poller's
     `bmc_chassis_status_up` = 1.
   - Settings → Power Restore Policy reads Always On, and Settings → Log Settings → SEL Log
     Settings Policy reads as before.
5. **The sync, at the next host boot.** POST shows "Configuring firmware is in progress…" and then
   "Clearing … collection" and "Posting … collection". The first boot after the Redfish data is
   reset posts everything once: 36 requests and about 3 minutes on 2026-12-07.
   - **Healthy:** the BMC's audit log (Redfish `Managers/Self/LogServices/AuditLog`) ends the boot
     with "The value of attribute BootComplete at /redfish/v1/Oem/Ami/InventoryData was
     successfully updated from false to true", from `in-band-user` at 169.254.0.18.
   - **Broken:** every POST re-posts the whole inventory (about 150 requests, 12 minutes or more),
     with no BootComplete. Fix it with Maintenance → Restore Factory Defaults (§2.13.12), every
     item ticked except Redfish ("The following checked configurations will be preserved"), then
     reboot once.

## Phase 3: the BIOS (the host goes down)

1. Proxmox UI → VM 200 and VM 201 → Options → Start at boot: off. At the BIOS's defaults the IOMMU
   groups merge, and a start then takes the host's own devices.
2. Proxmox UI → Ceph → OSD → Manage Global Flags → set `noout`.
3. Proxmox UI → nas-host-01 → Shutdown. Wait until the BMC's Power Control shows the host off.
4. Flash over Redfish. The script avoids the web UI's session timeout, which stalled a BIOS upload
   and dropped the KVM viewer on 2026-12-06:

   ```sh
   op run --env-file=<(printf 'BMC_USER=op://Home Lab/nas-host-01 IPMI/username\nBMC_PASS=op://Home Lab/nas-host-01 IPMI/password\n') -- \
     scripts/asrock-bmc-bios-flash.sh ipmi.nas-host-01.<domain_name> <image> --model ROMED8-2T --settings overwrite
   ```

   That is the dry run. Check its output, then run the same with `--apply`, which waits for the
   update task to finish. On 2026-12-06 the BMC powered the host on by itself once the flash
   completed.
5. **The first POST.** Have H5Viewer open, the monitor on a GPU and the keyboard plugged into the
   host. Press Del early and repeatedly. The BMC's "Boot to BIOS" did not reach setup on
   2026-12-07.
   - **Setup appears:**
     1. Exit → Load UEFI Defaults.
     2. Primary Graphic Adapter = Onboard, first.
     3. The hardware doc's two tables, and the date and time.
     4. Exit → Save Changes and Exit (F10).
   - **The host hangs:** no setup, no network, and Ctrl-Alt-Del ignored, well past the first
     POST's memory training. Go to "If POST hangs".
     - A pair of "Unrecoverable video controller failure" entries in the SEL is not the sign.
       Since BMC 3.08 they are logged on POSTs that boot fine too.
6. **When Proxmox is up, before any guest starts:**
   1. Every IOMMU group that holds a passed-through device holds nothing the host uses
      (`/sys/kernel/iommu_groups/*/devices`). If one does, the NBIO rows did not take: go back to
      setup.
   2. `pve_pci_mapping_check_ok` = 1 for every mapping. If not, and the topology moved, run
      `playbook-prod-proxmox-cluster.yaml --tags pci_passthrough --limit nas-host-01`.
   3. The boot entries. If only the `UEFI OS` ones are left, `proxmox-boot-tool reinit` puts the
      Linux Boot Manager entries back, first in the order.
   4. `grep -o 'memmap=' /proc/cmdline | wc -l` = 5, and the System RAM ranges above 4 GiB match
      Phase 1. The `memmap=` reservations are physical addresses.
   5. These hold:
      - the host's NVMe count (`sudo nvme list`) matches;
      - `sudo zpool status -x` is clean;
      - the mask's journal line comes before `pve-guests`.
7. Turn Start at boot back on for 200 and 201, and start them. With them running, the host still
   has both 905Ps on `nvme` and the ConnectX-4 on `mlx5_core`.
8. Clear `noout`. Ceph returns to HEALTH_OK.
9. Once the sync has completed (Phase 2, step 5), compare the BMC's `Systems/Self/Bios` with the
   hardware doc's tables.

**Pages to expect.** Each should clear once its step is done.
- `ipmi-host-unexpectedly-powered-off`: the host has been off 5 min.
- `ceph-health-not-ok`: `noout` is set.
- `dns-node-not-resolving`: network-03 has been down 5 min.
- `pve-pci-mapping-collector-missing`: the host has been down 15 min.

## If POST hangs after a BIOS flash

1. **The IPMI CMOS-clear flag, untested on this board.**
   - What it does: sets a flag the BIOS reads at POST. Some BIOSes ignore it, and it can't help if
     POST hangs before the flag is read.
   - Cost: one power cycle.
   - Run it out-of-band, from a machine with ipmitool (docker-01 has 1.8.19) and the admin login.
     `-E` reads the password from `IPMI_PASSWORD`.

   ```sh
   ipmitool -I lanplus -H ipmi.nas-host-01.<domain_name> -U <admin> -E chassis bootdev none options=clear-cmos
   ipmitool -I lanplus -H ipmi.nas-host-01.<domain_name> -U <admin> -E chassis bootparam get 5
   ```

   The second command shows whether the BMC kept the flag. Then Power Control → Power Off, and
   Power On. Record the outcome in this doc either way.
2. **The physical CMOS clear.** It worked on 2026-12-07.
   1. Power off, pull AC, pull the server, and remove the PCIe cards that block the pad.
   2. Take out the CMOS battery, and short the Clear CMOS Pad, CLRMOS1 (manual p.40). Put the
      battery back and the cards in the same slots, then AC on.
   3. The first POST runs at defaults:
      - the RTC is reset (it read 2026-05-19 after the 12-07 clear);
      - the console is on a PCIe GPU (Primary Graphic Adapter = PCI Express);
      - the boot tries legacy, then PXE (the ConnectX-4's FlexBoot);
      - the BIOS posts its whole inventory to the BMC ("Clearing … collection").
   4. Enter setup with the physical keyboard, and continue at Phase 3 step 5, "Setup appears".

   A card in a different slot moves the PCI topology. Then step 6.2 needs the `pci_passthrough`
   run.

## Reference

- [nas-host-01.md](../hardware/nas-host-01.md): "BIOS settings", "The BMC's copy of the BIOS",
  "Resource mappings", "Keeping the SEL usable".
- `scripts/asrock-bmc-bios-flash.sh`: ASRock's Redfish BIOS update, with a dry run. Its test is
  `scripts/tests/asrock-bmc-bios-flash.test.sh`.
- `scripts/pve-offline-node-onboot.sh`: turns start-at-boot off for VMs on a node that is offline.
- ASRock Rack BMC user guide, Rev 1.06:
  - §2.13.1 Backup Configuration, §2.13.2 Firmware Image Location, §2.13.3 Firmware Update;
  - §2.13.4 BIOS Update, §2.13.10 Preserve Configuration, §2.13.12 Restore Factory Defaults;
  - §2.13.13 Reset.
- The ROMED8-2T manual, p.40: Clear CMOS Pad (CLRMOS1).
- ipmitool 1.8.19: `chassis bootdev <device> options=clear-cmos`, `chassis bootparam get 5`.
