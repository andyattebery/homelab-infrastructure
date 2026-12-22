# power_saving

Lowers a host's idle power: the CPU's frequency driver, the hard drives' idle timers, PCIe link power and SATA link power.

## Status: Production

## Dependencies

The role `kernel_parameters`, for the CPU part.

## Inputs

All optional.

### What to configure

`power_saving_configure_cpu`, `power_saving_configure_hard_drives`, `power_saving_configure_pcie` and `power_saving_configure_sata`, all `true`
by default. Set to `false`, a part is skipped, and what an earlier run wrote for it stays.

### CPU

`power_saving_cpu_kernel_parameters_intel`, `_amd_le_6_0`, `_amd_ge_6_1` and `_amd_ge_6_3`: the kernel parameters for each CPU maker and kernel
version, as `kernel_parameters` takes them. The defaults are the table below.

### Hard drives

- **`power_saving_hard_drives`** (no default, and nothing happens without it): a list of drives.
  - `dev` is the drive, by its `/dev/disk/by-id/` name. An `sdX` name can point at another drive after a reboot.
  - `epc_idle_a`, `epc_idle_b`, `epc_idle_c`, `epc_standby_y` and `epc_standby_z` are the drive's idle states, from light to deep: `enable`, a
    time in milliseconds, or `disable`. `disable` leaves the state as it is on the drive.
- **`power_saving_dir`** (default `/opt/power_saving`): where the script that sets them goes.
- **`openseachest_install`** (default `true`) and **`openseachest_uninstall`** (default `false`): install or remove Seagate's openSeaChest, which the
  script uses.

### PCIe and SATA

- **`power_saving_pcie_runtime_all_devices`** (not set by default): let the kernel put every idle PCI device to sleep. It covers network
  cards too, and it replaces the ASPM setting (see Traps).
- **`power_saving_sata_all_devices`** (not set by default): SATA link power management on every port. Unset, a file that an earlier run
  wrote stays.

## Example

The cluster playbook imports the role as it is, and each node's `host_vars` has:

```yaml
power_saving_sata_all_devices: true
```

A VM leaves its CPU to the host. From `playbook-media-01.yaml`:

```yaml
    - role: power_saving
      vars:
        power_saving_configure_cpu: false
```

## CPU

### CPU Performance Scaling Driver and Power Governor Used

| CPU   | Kernel           | Driver                              | Governor  |
|-------|------------------|-------------------------------------|-----------|
| Intel | any              | [intel_pstate=active][intel_pstate] | powersave |
| AMD   | < 6.1            | default (i.e. acpi-cpufreq)         | schedutil |
| AMD   | >= 6.1 and < 6.3 | [amd_pstate=passive][amd_pstate]    | schedutil |
| AMD   | >= 6.3           | [amd_pstate=active][amd_pstate]     | powersave |

[intel_pstate]: https://www.kernel.org/doc/html/latest/admin-guide/pm/intel_pstate.html
[amd_pstate]: https://www.kernel.org/doc/html/latest/admin-guide/pm/amd-pstate.html

### Intel

The intel_pstate driver was added in 3.8 with support for second generation (Sandy Bridge) Intel CPUs with support for later models added in subsequent versions. In version 5.8, the default driver was set to intel_pstate=passive from what I assume was acpi-cpufreq.

For the intel_pstate "full" active mode to be enabled, the CPU must support HWP/Intel Speed Shift Technology and it must be enabled in the BIOS. Otherwise it will fall back to the "active with no_hwp" mode. Additionally, `intel_pstate=passive` will use the intel_cpufreq driver.

### AMD

For the amd_pstate active mode to be enabled, HWP/Intel Speed Shift Technology must be enabled in the BIOS.

### References

- https://vstinner.github.io/intel-cpus.html
- https://www.reddit.com/r/linux/comments/15p4bfs/amd_pstate_and_amd_pstate_epp_scaling_driver/
- https://wiki.archlinux.org/title/CPU_frequency_scaling

## Hard Drives

The role writes a script and a service, `power-saving-hard-drives.service`, that sets the drives' timers at every boot.

### openSeaChest

```
openSeaChest_PowerControl --device $drive --deviceInfo
openSeaChest_PowerControl --device $drive --checkPowerMode
openSeaChest_PowerControl --device $drive --showEPCSettings
openSeaChest_PowerControl --device $drive --setAPMLevel <1-254>
openSeaChest_PowerControl --device $drive --disableAPM
openSeaChest_PowerControl --device $drive --EPCfeature <enable|disable>
openSeaChest_PowerControl --device $drive --idle_a <enable|disable|timeout_in_milliseconds>
openSeaChest_PowerControl --device $drive --idle_b <enable|disable|timeout_in_milliseconds>
openSeaChest_PowerControl --device $drive --idle_c <enable|disable|timeout_in_milliseconds>
openSeaChest_PowerControl --device $drive --standby_z <enable|disable|timeout_in_milliseconds>
```

## SATA

Active Link Power Management (ALPM), also called Aggressive Link Power Management. With `power_saving_sata_all_devices`, the role writes
`/etc/sysfs.d/power_saving_sata.conf`:

```
class/scsi_host/host*/link_power_management_policy = med_power_with_dipm
```

## PCIe

Active-State Power Management (ASPM). The role writes `/etc/sysfs.d/power_saving_pci.conf`:

```
module/pcie_aspm/parameters/policy = powersave
```

With `power_saving_pcie_runtime_all_devices`, it writes runtime power management instead, to the same file and as a udev rule,
`/etc/udev/rules.d/10-power-saving-pcie.rules`:

```
bus/pci/devices/*/power/control = auto
bus/pci/devices/*/ata*/power/control = auto
```
```
SUBSYSTEM=="pci", ATTR{power/control}="auto"
```

To try the ASPM policy without a reboot:

```
echo powersave | sudo tee /sys/module/pcie_aspm/parameters/policy
```

## Traps

- **The PCIe and SATA settings apply at the next boot.** The service of the package `sysfsutils` writes `/etc/sysfs.d/*.conf` to `/sys` then. A
  run of the role only writes the files.
- **`power_saving_pcie_runtime_all_devices` replaces the ASPM line.** Both are written to one file, one after the other, so with it set
  every run also reports both as changed.
- **A wrong path or attribute fails no run.** The role only writes the files. To see whether a setting took, read it
  back from `/sys` after a boot.
- **PCI IDs in `/sys` start with `0x`.** A udev rule for one device has to match `ATTR{vendor}=="0x1022"`; without the `0x` it never matches.
- **In a Proxmox VM, only the q35 machine type supports PCIe power management.**

## Tests

`tests/service-roles/` runs the PCIe and SATA parts in a container and checks the files. Whether a kernel takes the settings, only a host
shows.

## References

- https://wiki.archlinux.org/title/Power_management

### ALPM
- https://access.redhat.com/documentation/en-us/red_hat_enterprise_linux/6/html/power_saving_guide/alpm
- https://www.thomas-krenn.com/en/wiki/SATA_Link_Power_Management
- https://www.thomas-krenn.com/en/wiki/AMD_EPYC_Server_with_Ubuntu_-_Enable_SATA_Hot-Swap

### ASPM
- https://access.redhat.com/documentation/en-us/red_hat_enterprise_linux/6/html/power_saving_guide/aspm
- http://drvbp1.linux-foundation.org/%7Emcgrof/scripts/enable-aspm
- https://gist.github.com/baybal/b499fc5811a7073df0c03ab8da4be904

### APST
- https://unix.stackexchange.com/questions/612096/clarifying-nvme-apst-problems-for-linux
