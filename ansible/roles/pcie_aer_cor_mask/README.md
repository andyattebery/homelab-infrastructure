# pcie_aer_cor_mask

Sets AER Correctable Error Mask bits on the devices behind chosen PCIe root ports, once per boot,
before the guests start. It installs one oneshot unit, `pcie-aer-cor-mask.service`, and its script.

## Status: Production

## Why

On a firmware-first platform the BIOS writes a `PCI PERR` entry to the BMC's System Event Log for
every corrected PCIe error it handles. A marginal link that keeps logging corrected Receiver Errors
fills the SEL, and a full SEL records nothing, including the events it exists for.

A masked error is not reported upstream by the device that detects it, so the firmware never sees
it:
- no SEL entry;
- no GHES record in the kernel log;
- no increment of the kernel's `aer_dev_correctable` counter.

Every type not masked stays reported. With the default bits that includes BadTLP, BadDLLP, replay
errors and everything uncorrectable, so a link that is actually failing still shows.

`textfile_collector_pcie_aer` is the companion. It exports the kernel counters, the mask, and the
masked errors that the counters can no longer see.

## Inputs

### `pcie_aer_cor_mask_ports`

Default `[]`. Root ports as lowercase PCI addresses (`0000:c0:03.4`). The mask goes on every device
directly behind each port. The port's own service children (`0000:c0:03.4:pcie001` and the like)
are skipped.
- **Empty:** the role fails its input check. The playbook gates on the list's length, so hosts
  without ports skip the role.
- **A port that does not exist:** the unit exits 1 and shows in `systemctl --failed`.
- **The wrong port:** the wrong link is masked. The unit's journal names the device it changed.

Address the root port, not the device. The device's bus number moves when the BIOS enumerates
differently. On the node this was written for, the endpoint went from `c8:00.0` to `c4:00.0` under
the same port. A root port is part of the CPU and keeps its address.

### `pcie_aer_cor_mask_bits`

Default `"0x00000001"`, Receiver Error. The other correctable bits:
- 6 BadTLP, 7 BadDLLP, 8 Rollover;
- 12 Replay Timer Timeout, 13 Advisory Non-Fatal;
- 14 Corrected Internal, 15 Header Log Overflow.

Each extra bit masked is one less way to see a link degrade. Only bits outside this value are left
as they are: the write is a read-modify-write.

### `pcie_aer_cor_mask_state`

Default `masked`, which sets the bits. `unmasked` clears them, and that is the revert. Anything else
fails the input check.

### `pcie_aer_cor_mask_before_units`

Default `[pve-guests.service]`, the Proxmox unit that starts the VMs. This is ordering only
(`Before=`), not a dependency. See "Why once at boot is enough" for why the order matters.

### `pcie_aer_cor_mask_script_path`

Default `/usr/local/sbin/pcie-aer-cor-mask`.

## Example

From `playbook-prod-proxmox-cluster.yaml`:

```yaml
- name: Mask noisy correctable PCIe errors at boot
  when: pcie_aer_cor_mask_ports | default([]) | length > 0
  tags: pcie_aer_cor_mask
  ansible.builtin.import_role:
    name: pcie_aer_cor_mask
```

With the host var, on the node it was written for:

```yaml
pcie_aer_cor_mask_ports: ["0000:c0:03.4"]
```

## Why once at boot is enough

For a device passed through to a VM, the vfio-pci code in Linux v7.0 decides what survives:
- **When the VM opens the device**, `vfio_pci_core_enable()` resets it with
  `pci_try_reset_function()`. That saves and restores config state around the reset, and
  `pci_save_aer_state()`/`pci_restore_aer_state()` include `PCI_ERR_COR_MASK`. It then snapshots
  the state with `pci_store_saved_state()`.
- **When the VM releases it**, `vfio_pci_core_disable()` loads that snapshot, resets the device
  again, and restores the snapshot.

So a mask set before the VM's first start is carried through every VM stop, start and guest
reboot. The unit is ordered before `pve-guests.service` for that reason.

A mask set while the VM is already running is not in the snapshot, so the VM's next full stop
undoes it. The first deploy on a running host has that gap until the next host boot. The
collector's `pcie_aer_cor_mask` shows it if it happens.

**The boot burst.** Errors during link training at boot come before userspace, so before this unit
can run. Expect a burst on the masked link at every boot, in the kernel counters and the SEL.

## Retiring it

The role has no removal path. Remove the ports and the playbook skips the role, which leaves the
unit enabled with its last settings. To undo the mask:
1. deploy with `pcie_aer_cor_mask_state: unmasked`;
2. check `setpci -s <device> ECAP_AER+0x14.L`;
3. leave the unit in place. At each boot it then finds the bits clear and writes nothing.

## Checking a host

```sh
systemctl status pcie-aer-cor-mask.service    # active (exited); one journal line per register changed
sudo setpci -s <device> ECAP_AER+0x14.L       # the managed bits set; <device> as the unit's journal line names it
```

## Tests

```sh
cd ansible
.venv/bin/pytest roles/pcie_aer_cor_mask/tests/ -q
```

The script takes its sysfs root and its `setpci` as arguments. The test builds a fake sysfs tree:
root port `0000:c0:03.4`, its two port-service children, and the device behind it. It also builds
a stub `setpci` that models the registers.

The cases:
- an unmasked device gets one read-modify-write, and an already masked one gets none;
- a firmware-set bit survives;
- `unmasked` clears only the managed bits;
- a port with only service children makes no calls;
- a missing port, a failing `setpci`, an `ffffffff` read and a read-back mismatch each exit 1.

Shown failing before it was trusted: with the address filter removed, the service-children case
goes red.

The unit itself, its ordering and `systemctl` are checked on the host, not in a fixture.
