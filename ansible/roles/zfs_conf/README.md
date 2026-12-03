# zfs_conf

Sets the ZFS ARC maximum on a host, or removes the setting so ZFS uses its own default. Writes
`options zfs zfs_arc_max=<bytes>` into `/etc/modprobe.d/zfs.conf`, regenerates the initramfs, and
sets the live value where that is possible.

Manages nothing else about ZFS — the pool, datasets and packages belong to `zfs_install` and to the
roles that own the data.

## Status: Production

## Inputs

- `zfs_arc_max_gb` — default `0`. The cap in GiB. A fraction is fine: `0.25` is 256 MiB.

  **`0` means no cap**, and the role then *removes* its block from `/etc/modprobe.d/zfs.conf` rather
  than writing `zfs_arc_max=0`. Both would work at boot; absence is what "this role does not manage
  the cap" should look like on disk.

  Any value above 0 writes the cap. If it is too low, ZFS ignores it, and the play still reports ok:
  - Below 64 MiB it is never used (`zfs_arc_max` "must be at least 67108864B").
  - At or below the ARC's minimum, which defaults to RAM/32 (234 MiB on an 8 GB Orin Nano), the live
    write succeeds and ZFS keeps its old maximum (`arc.c:7158-7166` at zfs-2.2.2). At the next module
    load the same cap is accepted, and the minimum drops to half the cap (`arc.c:7589-7596`).

  So the cap in force is arcstats' `c_max` (`/proc/spl/kstat/zfs/arcstats`), not what
  `/sys/module/zfs/parameters/zfs_arc_max` reads back.
- `zfs_conf_regenerate_initramfs` — default `true`. Whether a change to `zfs.conf` runs the
  `Regenerate initramfs` handler (`update-initramfs -u -k all`). Set `false` only where no initramfs
  is built from this host's `/etc` and the `zfs` module loads from the root filesystem: a Jetson. See
  *The initramfs handler*.
  - Wrongly `true` on a host without `update-initramfs`, such as a Jetson: the handler fails the play,
    after the file and the live value are already written.
  - Wrongly `false` where the initramfs does carry `/etc/modprobe.d`: that copy keeps the old value
    until something else regenerates it. It only decides the cap if the initramfs loads `zfs` itself.

`vars/main.yaml` derives `zfs_arc_max_bytes` from it. That is internal — it sits above role defaults
in precedence and is not a caller override.

## Example

From `playbook-media-01.yaml`:

```yaml
- role: zfs_conf
  vars:
    zfs_arc_max_gb: 8
```

On the Turing Pi nodes, `playbook-turingpi.yaml` runs the role with no vars, and each node's host_vars
set the values. A Jetson's:

```yaml
zfs_arc_max_gb: 0.25
zfs_conf_regenerate_initramfs: false
```

## The default is not 50% of RAM any more

Worth knowing before setting `0`, because the number it falls back to changed under this repo's feet
when hosts moved to 26.04.

Through OpenZFS **2.2** the man page read *"Under Linux, half of system memory will be used as the
limit"*. From **2.4** the Linux/FreeBSD split is gone and the default is *"the larger of
all_system_memory − 1 GiB and 5/8 × all_system_memory"* — so on anything above ~2.7 GiB of RAM,
effectively **RAM minus 1 GiB**.

On a host that also runs containers, "no cap" on 2.4 means ARC will claim nearly all memory and
release it only under pressure. Check which ZFS the host runs before assuming what `0` gives you.

## Raising or lowering the cap applies immediately; removing it does not

The module reads `/etc/modprobe.d` at load time, so the file only decides the cap after the next
boot. The role's runtime write to `/sys/module/zfs/parameters/zfs_arc_max` is what makes a change
apply now — except that it can't remove a cap.

From the OpenZFS man page, `zfs_arc_max`:

> This value can be changed dynamically, with some caveats. It cannot be set back to **0** while
> running, and reducing it below the current ARC size will not cause the ARC to shrink without
> memory pressure to induce shrinking.

Three consequences:

- **Raising a cap takes effect at once.** No reboot needed.
- **Removing a cap (`0`) needs a reboot.** The role skips the runtime write in that case rather than
  issuing one the kernel rejects. An earlier version of this role always wrote, with
  `failed_when: false` swallowing the rejection — which looked like it had applied and had not.
- **Lowering a cap above the ARC's minimum applies at once too, on zfs-2.2.2.** The live write drops
  the ARC's target to the new cap (`arc.c:7163`, `arc_c = MIN(arc_c, arc_c_max)`). On an Orin Nano,
  a cap lowered from 1 GiB to 256 MiB shrank the ARC from 1,026 to 253 MiB within a minute, with
  1.1 GiB of memory still available, so the man page's caveat didn't show there.

## Removing the block leaves the file

`state: absent` on the `blockinfile` removes the managed block and leaves `/etc/modprobe.d/zfs.conf`
in place, empty. That is deliberate: this role created the file but does not own everything that
might later be written to it, so it removes its own block rather than the file.

An empty file in `modprobe.d` is inert.

## The initramfs handler

Where the initramfs is built by `initramfs-tools`, `/etc/modprobe.d` is copied into it, and a stale
copy there can set the cap before the on-disk file is ever read. Both writing and removing the block
notify `Regenerate initramfs` for that reason. On such a host, if the handler is skipped — a `--tags`
run that excludes it, or a failure after the file is written — the host can boot with the previous
value still in force.

A Jetson has no such initramfs, which is why the handler can be turned off there
(`zfs_conf_regenerate_initramfs: false`). On an Orin Nano with L4T R39.2 (read 2026-11-22):

- `update-initramfs` doesn't exist, and `initramfs-tools` and `zfs-initramfs` aren't installed.
- `extlinux.conf` boots `INITRD /boot/initrd`, NVIDIA's prebuilt image from `nvidia-l4t-initrd`.
  The node's ZFS install didn't touch `/boot`.
- `zfs` loads from the root filesystem, through `zfs.target` and `zfs-load-module.service` (see
  `zfs_install`'s README). So `modprobe` reads the cap from `/etc/modprobe.d/zfs.conf` when it loads
  the module.
