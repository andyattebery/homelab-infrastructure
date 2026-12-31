# pve_vm_usb

Owns the `usbN` lines of declared Proxmox VMs: which USB devices of the node a VM gets, by USB ID (`usbN: host=<vendor>:<product>`).

## Status: Production

## Inputs

### `pve_vm_usb_vms` (required, no default)

From `host_vars/nas-host-01/vars.yaml`:

```yaml
pve_vm_usb_vms:
  - vmid: 200   # nas-01
    usb:
      - { index: 0, host: "0781:5580" }
```

| key | meaning | if wrong |
| --- | --- | --- |
| `vmid` | the VM, on this node | `qm config` fails and so does the run |
| `index` | the N in `usbN`, 0–13, unique per VM | validation fails before anything runs |
| `host` | the device's USB ID as `lsusb` prints it, in lowercase and in quotes | not four hex digits, a colon and four hex digits: validation fails before anything runs. An ID that no plugged-in device has: nothing fails, and the VM gets the device once one is plugged in |
| `state` | `present` (default) or `absent`, which removes the line | validation fails before anything runs |

**The desired line is exactly `host=<ID>`.** Any other option on the VM's line, such as `usb3=1`, is a difference and goes. A line without
`host=` means the same as one with it (`qm.conf.5`: it's the default key) and is left alone.

Not defaulted in `defaults/main.yaml` for the reason given in `pve_pci_mapping/README.md`; gate with
`when: pve_vm_usb_vms | default([]) | length > 0`.

### `pve_vm_usb_qm_command`

Default `/usr/sbin/qm`. Overridable for the fixture test.

## What a run does

1. Validates the declaration.
2. Per VM, `qm config <vmid>`, which has pending changes applied, so a change that an earlier run queued compares as current and isn't sent
   again. A `usbN` line that the declaration does not mention **fails the run** before that VM is written. Declare it, with `state: absent`
   if it should go.
3. `qm set <vmid> --usbN host=<ID>` where the line is missing or different; `qm set <vmid> --delete usbN` for `state: absent`.
4. `qm pending <vmid>`: a `new usb…` or `del usb…` line means that the change waits for the next stop and start. Those vmids are collected in
   `pve_vm_usb_restart_required` and reported. **The role never restarts a VM.**

A running VM takes the change at once if its `hotplug` setting has `usb`, as Proxmox's default does. A VM locked by a running backup makes
`qm set` fail; the role reports that and does not retry.

## By USB ID, and what that means

- The device works in every port of the node, and Proxmox gives it to the VM again each time it's plugged in.
- **The ID is the model's, not the one device's.** Another stick of the same model goes to the VM just the same. Each `usbN` line takes one
  device: with two of them plugged in, the VM gets one, and which one isn't defined.
- `qm` runs as root on the node, and not through the API: Proxmox refuses a real USB device from an API token ("only root can set 'usb0' config
  for real devices").

## Sets

### `pve_vm_usb_restart_required`

List of vmids with a pending USB change. Always defined after the role runs (`[]` when none).

## Playbook

From `playbook-prod-proxmox-cluster.yaml`:

```yaml
- name: Configure VM USB lines
  when: pve_vm_usb_vms | default([]) | length > 0
  tags: vm_usb
  ansible.builtin.import_role:
    name: pve_vm_usb
```

## Tests

```sh
cd ansible
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_vm_usb/tests/inventory roles/pve_vm_usb/tests/test.yml
```

Runs the real role against `pve_vm_hostpci`'s stub `qm`. Cases: converge two stopped VMs (add, strip an undeclared option, leave a line without
`host=` alone); a second run writes nothing; another ID replaces the line; a running VM's change that stays pending is written once and reported
each time; `state: absent` deletes; an undeclared line, a bad ID, a bad index and a bad state fail without a write. Localhost only, nothing left
behind. The stub queues every change of a running VM, so the test can't show that a real one takes a device at once.
