# pve_vm_disk_options

Sets chosen options on the drive lines of declared Proxmox VMs, and their SCSI controller model, and leaves everything else
on those lines as it is. Written for IO Thread, which takes a disk's I/O off QEMU's main loop. A sibling of
`pve_vm_hostpci`, which owns the `hostpciN` lines.

## Status: In use

Its first caller puts a VM's two SCSI disks on iothreads, because QEMU's main loop was where a passed-through GPU's power
changes froze the VM's disk reads. The caller's host_vars say which host and why.

## Inputs

### `pve_vm_disk_options_vms` (required, no default)

```yaml
pve_vm_disk_options_vms:
  - vmid: 201
    scsihw: virtio-scsi-single
    disks:
      scsi0: { iothread: 1 }
      scsi1: { iothread: 1 }
```

| key | meaning | if wrong |
| --- | --- | --- |
| `vmid` | the VM, on this node | `qm config` fails, and so does the run |
| `scsihw` | optional: the SCSI controller model, one of qm.conf's `lsi`, `lsi53c810`, `megasas`, `pvscsi`, `virtio-scsi-pci`, `virtio-scsi-single` | another value fails validation before anything runs |
| `disks` | optional: drive key (`scsiN`, `virtioN`, `sataN`, `ideN`) → the options to set on its line | a drive the VM doesn't have fails the run, naming it, before any write; this role creates no drive |
| option values | letters, digits and `._-` | a comma or `=` would split the line differently from what was declared, so validation refuses it |

At least one of `scsihw` and `disks`. **Only the options named are set**: the volume and every other option on the line
(size, discard, ssd, …) stay as they are and where they are. A named option already on the line has its value replaced in
place; a new one is appended. **Nothing is ever removed**: to undo an option, declare its PVE default (`iothread: 0`).

Not defaulted in `defaults/main.yaml`, for the reason given in `pve_pci_mapping/README.md`. Gate the call with
`when: pve_vm_disk_options_vms | default([]) | length > 0`.

### `pve_vm_disk_options_qm_command`

Default `/usr/sbin/qm`. An input so the fixture test can point it at a stub.

## What a run does

1. Validates the declaration.
2. Per VM, `qm config <vmid>`: PVE's default output, with pending changes applied, so a change an earlier run queued is
   compared as current and not issued again.
3. Fails, before writing, on:
   - a declared drive the VM doesn't have;
   - a drive line that is not `<volume>,<key>=<value>,…`;
   - `iothread` on a SCSI drive of a VM whose controller would not be `virtio-scsi-single`.
4. `qm set <vmid> --scsihw <model>` where it differs, before the drive lines.
5. `qm set <vmid> --<drive> <volume>,<options>` for each drive whose named options differ.
6. `qm pending <vmid>`: a `new` line for `scsihw` or a declared drive means the VM is running, and the change lands at the
   next stop/start. Those vmids go into `pve_vm_disk_options_restart_required`, which is reported. **The role never
   restarts a VM.**

A VM locked by a running backup makes `qm set` fail; the role reports that and doesn't retry.

## Sets

### `pve_vm_disk_options_restart_required`

The vmids with a pending change to a declared key. Always defined after the role runs (`[]` when there are none).

## Playbook

```yaml
- name: Configure VM disk options
  when: pve_vm_disk_options_vms | default([]) | length > 0
  tags: vm_disk_options
  ansible.builtin.import_role:
    name: pve_vm_disk_options
```

## IO Thread needs VirtIO SCSI single

Proxmox (chapter-qm, "IO Thread"): "The IO thread option can only be used when using a disk with one of the following
bus/device controllers: SCSI, if the emulated SCSI controller type is VirtIO SCSI single, or VirtIO Block". With it, "QEMU
creates one I/O thread per storage controller rather than handling all I/O in the main event loop or vCPU threads".
VirtIO SCSI single with IO Thread "is the default for newly created Linux VMs since Proxmox VE 7.3". Older VMs keep what
they were created with.

The role refuses `iothread` on a SCSI drive unless the VM would have `virtio-scsi-single`, declared here or already set. A VM
with no `scsihw` line has qm.conf's default, `lsi`, which is not it.

## The guest sees new controllers

With `virtio-scsi-single` each disk gets its own controller, so the guest enumerates its disks again at the next start.
Anything in the guest that names a disk by `sdX` can find a different one. Check that the guest mounts and imports its
disks by UUID or by-id before the stop/start that applies the change.

## `size=` is re-sent as it is

qm.conf: `size=` is "purely informational and has no effect". The role writes back the value the line already has.

## Tests

```sh
cd ansible
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_vm_disk_options/tests/inventory roles/pve_vm_disk_options/tests/test.yml
```

Runs the real role against `pve_vm_hostpci`'s stub `qm` (`roles/pve_vm_hostpci/tests/stub-qm.py`), which writes to a
per-VM config file, or queues the write as pending when the VM is marked running. Cases:
- a stopped VM goes to `virtio-scsi-single` with `iothread=1` on two disks, `scsihw` first, every other option kept;
- a second run writes nothing;
- a named option already on a line changes in place;
- a running VM's changes are pending and reported, and a re-run writes nothing but still reports it;
- a missing drive, `iothread` on a VM left on `lsi`, and a value with a comma each fail without writing.

Removing the `iothread` guard turns its case red. Localhost only, nothing left behind.
