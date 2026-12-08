# vfio_pci_early_bind

Makes `vfio-pci` claim chosen PCI devices at boot, ahead of the host drivers that would
otherwise take them, and can keep idle vfio devices in D0. One file:
`/etc/modprobe.d/vfio-pci-early-bind.conf`.

## Status: Production

## Why

Without it, a passthrough device belongs to its host driver from boot until its VM starts. The
driver can runtime-suspend it in that window, and the device's upstream ports suspend with it.
A device that fails to come back from that is lost to the VM. If the host driver then hangs
while unbinding it, the VM's start hangs too.

Bound to vfio-pci with `disable_idle_d3`, nothing on the host suspends the device. There is also
nothing to unbind when the VM starts.

## Inputs

### `vfio_pci_early_bind_ids`

Default `[]`. A list of `vendor:device` IDs in lowercase hex, as `lspci -nn` prints them in
brackets:
- **Empty:** the role removes its file, which is how a host stops binding early.
- **Malformed** (uppercase, missing colon): the role fails.
- **Well-formed but wrong:** nothing errors. The device stays with its host driver, and the only
  sign is `lspci -nnk` after the next boot.

`ids=` claims **every** device with that ID on the host. That is not a choice of one slot.

### `vfio_pci_early_bind_softdep_drivers`

Default `[]`. Module names that must load after vfio-pci, one `softdep <driver> pre: vfio-pci`
line each. modprobe treats `-` and `_` in a name the same.
- **A driver missing here** can bind the device first whenever it loads before vfio-pci. For a
  GPU, that is its own driver (`xe`, `amdgpu`, `nouveau`) and `snd_hda_intel` for its HDMI
  audio function.
- **An extra driver** only makes vfio-pci load a little earlier. vfio-pci still claims nothing
  but the IDs above.

### `vfio_pci_early_bind_disable_idle_d3`

Default `false`, the kernel's default. `true` adds `disable_idle_d3=1`. `modinfo vfio_pci`
describes it as "Disable using the PCI D3 low power state for idle, unused devices".

With `false`, an early-bound device still runtime-suspends while it waits for its VM. On
`7.0.14-pve`, `vfio_pci_core_register_device()` drops its runtime-PM reference unless the flag
is set. Where the point is keeping a device out of runtime suspend, the flag is the half that
matters; early binding alone changes nothing.

### Paths

`vfio_pci_early_bind_conf_path`, `vfio_pci_early_bind_lsinitramfs` and
`vfio_pci_early_bind_initramfs_path` exist so the test can point the role at a scratch
directory and a stub. Leave them at their defaults on a host.

## Example

From `playbook-prod-proxmox-cluster.yaml`:

```yaml
- name: Bind passthrough devices to vfio-pci at boot
  tags: pci_passthrough
  ansible.builtin.import_role:
    name: vfio_pci_early_bind
```

with the inputs in `host_vars/<host>/vars.yaml`. There the IDs can come from the node's
`pve_pci_mapping_mappings`, so they are not typed twice:

```yaml
vfio_pci_early_bind_ids: "{{ pve_pci_mapping_mappings | selectattr('id', 'in', ['<gpu mapping>', '<gpu audio mapping>']) | map(attribute='pci_id') | list }}"
vfio_pci_early_bind_softdep_drivers: [xe, snd_hda_intel]
vfio_pci_early_bind_disable_idle_d3: true
```

The task is not gated, unlike the passthrough tasks around it. On a node with no IDs the role
runs its remove task, so taking a host off the list deletes the file.

## It takes a reboot

modprobe reads the file when vfio-pci and the ordered drivers load, which is at boot. The role
says so in a `debug` message when the file changes. It never reboots.

While a VM holds a device through vfio-pci the module can't be reloaded. So there is no
apply-now path to add.

## The initramfs precondition

A softdep only orders loads where it is read. If a listed driver were in the initramfs and
vfio-pci were not, that driver could bind the device inside the initramfs, before vfio-pci is
loadable at all.

On every run the role lists the running kernel's initramfs. It fails if a softdep driver's
module is there without `vfio-pci.ko`, and the message says what to add.

Whether a driver is in the initramfs depends on the initramfs-tools `MODULES` setting and the
kernel build, not on anything this role controls. That is why it is checked rather than assumed.

## `disable_idle_d3` is host-wide

The flag is a module parameter, not a per-device one. Every device vfio-pci binds on the host
then stays in D0 while its VM is stopped, instead of runtime-suspending. On a node that passes
several devices through, that is all of them. It costs power only while one of their VMs is off.

## ATS on an AMD IOMMU

A device bound here is one no driver has initialised, and some such devices do not answer the
IOMMU's ATS invalidations. An Arc B580 behind an AMD IOMMU did not: when its VM started, the host
logged `AMD-Vi: Event logged [IOTLB_INV_TIMEOUT device=…]` and `Completion-Wait loop timed out` for
as long as the guest took to boot, and the guest's `xe` then failed to probe (`MMIO unreliable`,
error -110), leaving the guest with no render node.

Booting with `pci=noats` stops it: the IOMMU never enables ATS for any device, so it sends none of
those invalidations. It is host-wide, so check which devices have the capability first:
`sudo lspci -vv` prints an `ATSCtl:` line under each one. On a host where the bound device is the
only one, it costs nothing else.

## Checking a host after the reboot

- `lspci -nnk -d <id>` shows `Kernel driver in use: vfio-pci` before the VM has started.
- `/sys/module/vfio_pci/parameters/disable_idle_d3` reads `Y`.
- `power/runtime_suspended_time` stays at 0 for each bound device and its parent ports, up to
  and including the root port.
- After the VM's first start, `journalctl -k -b | grep -cE 'IOTLB_INV_TIMEOUT|Completion-Wait loop timed out'` reads 0.
- The guest's driver bound the device. Host-side checks alone do not show that.

## Tests

```sh
cd ansible
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/vfio_pci_early_bind/tests/inventory \
  roles/vfio_pci_early_bind/tests/test.yml
```

localhost only, against a throwaway `tempfile` directory and a stub `lsinitramfs`. The real
role runs in every case. Covered:
- A GPU and its audio function (two IDs, two softdep drivers, flag on) render the exact file.
- With `disable_idle_d3` off, the options line drops the flag.
- An initramfs with `snd-hda-intel.ko` and no `vfio-pci.ko` is refused, which also checks the
  `-`/`_` folding.
- The same check passes with `vfio-pci.ko` present.
- An empty list removes the file.
- An uppercase ID is rejected.

The template task sets no owner, so the suite runs unprivileged. On a host, `become` writes it as
root.
