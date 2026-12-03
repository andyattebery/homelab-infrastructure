# jetson_nvpmodel

Keeps an NVIDIA Jetson in one power mode: runs `nvpmodel -n <name>` when the board is in another
mode, then checks the mode took.

Manages nothing else about power: `jetson_clocks`, the fan and the config file are left as L4T
ships them.

## Status: Production

## Input

- `jetson_nvpmodel_mode` — required, no default. The mode's POWER_MODEL NAME in
  `/etc/nvpmodel.conf`: on an Orin Nano 8GB with Super firmware, `15W`, `25W` or `MAXN_SUPER`.
  - Empty: the role fails before running anything.
  - Not a mode in the config: the play fails, on nvpmodel's exit status or, if that is 0, on the
    role's check that the mode took.
  - `MAXN_SUPER` exists only after a flash with a Super configuration ("MAXN_SUPER mode is
    available only when flashing with the jetson-orin-nano-devkit-super configurations", Jetson
    Linux r39.2).

## Example

From `playbook-turingpi-jetson.yaml`:

```yaml
- role: jetson_nvpmodel
  vars:
    jetson_nvpmodel_mode: MAXN_SUPER
  tags: nvpmodel
```

## By name

`nvpmodel -m` takes an ID, and IDs differ between configs. On an Orin Nano 8GB, ID 1 is 7W
without Super firmware and 25W with it (Jetson Linux r39.2's mode tables). `nvpmodel -n` takes
the POWER_MODEL NAME string instead, so the role uses that.

## Durability

nvpmodel keeps the last mode it set. It writes the mode to `/var/lib/nvpmodel/status`, and
`nvpmodel.service` runs `nvpmodel -f /etc/nvpmodel.conf` at boot. From NVIDIA: "After you set a
power mode, the module stays in that mode until you change it. … The mode persists across power
cycles and SC7."

The config's `< PM_CONFIG DEFAULT=<n> >` line applies only where no mode was set yet, as on a fresh
image. Running the role again covers that case. Don't edit that line instead: the file belongs to
the `nvidia-l4t-nvpmodel` package.

## Modes that need a reboot

A change between modes with different `TPC_PG_MASK` values applies only after a reboot. nvpmodel
then asks "DO YOU WANT TO REBOOT NOW?". The role answers no on stdin, so the command can't hang,
and fails, so the change is reported rather than passed as done. Reboot, then run the role again.
Whether nvpmodel saves the declined mode for the next boot isn't known.

On an Orin Nano 8GB with Super firmware, 15W, 25W and MAXN_SUPER all use mask 240, so moving
between them needs no reboot.

## jetson_clocks

"After running `jetson_clocks`, you cannot change the nvpmodel power mode" (NVIDIA). On a host
that has run it since boot, the role's change fails until the next reboot.
