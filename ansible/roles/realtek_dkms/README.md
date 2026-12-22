# realtek_dkms

Installs a Realtek DKMS driver (`r8125`, `r8126`, or `r8152`) via the best
available method for the host's distribution and architecture.

## Status: Production

## Required inputs

### `realtek_dkms_driver`

`r8125`, `r8126` or `r8152`. No default; anything else fails the first task.

## Optional inputs

### `realtek_dkms_kernel_metas`

Default `[]`: the role picks the kernel and headers meta packages itself
(Proxmox VE, Raspberry Pi OS, Debian, Ubuntu). Set it where that pick is
wrong, e.g. Ubuntu HWE or cloud kernels:
`[linux-generic-hwe-22.04, linux-headers-generic-hwe-22.04]`. A wrong list
keeps the wrong kernel current, and the build fails on a kernel whose
headers it leaves out.

### `realtek_dkms_pci_vendor`, `realtek_dkms_pci_devices`

Defaults are the chip-level IDs from the awesometic source's PCI tables:
vendor `0x10ec`; `r8125` `0x8125`, `0x8162`, `0x3000`; `r8126` `0x8126`,
`0x5000`. The udev rule matches only these, so a card they miss stays on
`r8169`. Override per host for board-specific subsystem IDs.

### `realtek_dkms_modules_dir`, `realtek_dkms_dkms_command`

Defaults `/lib/modules` and `dkms`. `tests/test.yml` points them at a
scratch directory and a stub. The command is the one the build step runs;
the source build (`install_from_source.yaml`, `dkms-install.sh`) runs
`dkms` from `PATH`. A wrong directory fails the task that finds the newest
kernel, and a wrong command fails the build.

### The apt paths

`realtek_dkms_apt_sources_dir`, `realtek_dkms_apt_sources_list`,
`realtek_dkms_apt_search_paths`, `realtek_dkms_apt_search_patterns`,
`realtek_dkms_apt_dropfile_prefix`, `realtek_dkms_apt_dropfile_path` and
`realtek_dkms_apt_keyring_base` say where the component step looks for apt
sources and where it writes its own. The defaults are Debian's and Ubuntu's.
Wrong ones make it misjudge whether the component is already enabled, and a
second source for it breaks apt on Debian 13. See "Why the component drop-in
is conditional".

## Example

From `playbook-prod-proxmox-cluster.yaml`, for the nodes whose host_vars set
`install_realtek_r8125: true`:

```yaml
    - name: Install r8125 driver (Realtek 2.5 GbE PCIe interface)
      when: install_realtek_r8125 | default(false)
      ansible.builtin.import_role:
        name: realtek_dkms
      vars:
        realtek_dkms_driver: r8125
```

## Strategy

For the chosen `realtek_dkms_driver`:

1. **Official package** — if `<driver>-dkms` is in any enabled apt source
   (e.g. Debian non-free or Ubuntu multiverse), install via apt. For
   `r8125`, the role idempotently enables non-free / multiverse via a
   dedicated deb822 `.sources` file (never touches existing sources).
2. **github_deb** (Debian, amd64) — download `realtek-<driver>-dkms_<tag>_amd64.deb`
   from `awesometic/realtek-<driver>-dkms` releases and `apt install` it.
3. **PPA** (Ubuntu, amd64) — add `ppa:awesometic/ppa` and `apt install
   realtek-<driver>-dkms`.
4. **Source build** (any other arch) — fall back to the awesometic source
   tarball + `dkms-install.sh`.

Before installing, the role:

- Auto-detects the kernel / headers meta packages for the host (Proxmox VE,
  Raspberry Pi OS bookworm+, legacy Pi OS, vanilla Debian, vanilla Ubuntu)
  and bumps them to latest.
- Reboots into the newer kernel if one is installed and the running kernel
  has no driver yet, as on a fresh install. See "Kernel upgrades".
- Installs running-kernel headers as a safety net for vanilla Debian/Ubuntu.

After installing, the role builds the driver for the running kernel and the
newest installed one. For PCIe drivers (`r8125`, `r8126`) it then drops a
udev rule that re-binds matching cards from the kernel's `r8169` to the
DKMS driver and re-triggers udev so the swap takes effect without a manual
reboot.

## Kernel upgrades

- **A host whose running kernel has the driver is not rebooted**, even when a
  newer kernel is installed. A play runs the role on all its hosts at once,
  so a reboot for each new kernel would take a whole cluster down together.
  Reboot into a new kernel yourself, one host at a time.
- **The newer kernel gets the driver without that reboot.** Installing a
  kernel makes DKMS build its modules for it, and the role then runs
  `dkms autoinstall -k` for the running kernel and the newest installed one.
- **A kernel the driver can't be built for stops the run.** Without that
  kernel's headers, `dkms autoinstall` exits 21 ("Your kernel headers for
  kernel … cannot be found"). Booting that kernel is the risk: at every boot
  the udev rule unbinds the card from `r8169` and binds it to the DKMS
  driver, which that kernel doesn't have.
- **The role reboots only when a newer kernel is installed and the running
  kernel has no driver**, as on a fresh install. It looks for
  `<driver>.ko*` in the running kernel's `updates/dkms`, where DKMS installs
  on Debian and Ubuntu. On a fresh install that directory doesn't exist yet,
  and `find` warns that it skipped it.
- **After that reboot the host runs its default kernel**, normally the
  newest. If it boots an older kernel without headers, the build fails, and
  the run stops before the udev swap.

## Caveats

- The `enable_apt_component.yaml` step no longer writes a source
  unconditionally. It writes one **only when no other active apt source already
  enables the component**, and removes its own file when one does. See "Why the
  component drop-in is conditional" below — making it unconditional again breaks
  apt on Debian 13.
- The drop-in is the host's own archive source re-emitted with `Components:`
  swapped, so `URIs:`, `Suites:` and `Signed-By:` are copied rather than
  constructed. A host on a private mirror therefore gets a drop-in pointing at
  **its own mirror**, not at upstream. Only a host with no deb822 archive source
  to copy from falls back to constructed values.
- The `github_deb` and `ppa` paths only support amd64 (awesometic only
  ships an `_amd64.deb` and the PPA is amd64). Non-amd64 hosts fall
  through to the source build.

## Why the component drop-in is conditional

`enable_apt_component.yaml` used to write `realtek-dkms-<component>.sources`
every run, on the stated assumption that apt would deduplicate it against the
host's own sources. It does not, and the consequence depends on the release:

Which symptom you get depends on the keyring the host's own `debian.sources`
names — **not** on the Debian release, which is the trap:

| Host shape | Symptom |
| --- | --- |
| Debian 12, or **Proxmox VE 9** (trixie, but its installer writes `debian-archive-keyring.gpg`) | `Warning: Target Packages (non-free/binary-amd64/Packages) is configured multiple times in debian.sources and realtek-dkms-non-free.sources`. Noise on every apt run; apt still works. This is what the PVE fleet sees. |
| Stock Debian 13 (writes `debian-archive-keyring.pgp`) | `E:Conflicting values set for option Signed-By ... .pgp != .gpg` / `E:The list of sources could not be read`. **`apt-get update` exits 100** and nothing on the host can install a package until the file is removed. |
| Ubuntu | Stock Ubuntu already ships `multiverse` enabled, so the file was always redundant there. |

Both `.gpg` and `.pgp` exist on trixie and hold the same key. apt compares the
**strings**, so a host is fine or fatally broken purely on which spelling its
installer happened to choose.

All three shapes are reproduced in `ansible/tests/apt-sources/repro.yml` — including
an `apt-test-pve9` leg that matches the real fleet — and the fix is verified in both
directions on every leg by `verify-realtek.yml`.

Three values used to be hardcoded and each was wrong somewhere:

- **`Signed-By`** — stock Debian 13 signs with `debian-archive-keyring.pgp`;
  Debian 12 has only `.gpg`; Proxmox VE 9 is trixie but uses `.gpg`. No rule based
  on release gets all three right, which is why the value is copied from the host.
- **`URIs`** — Ubuntu on arm64 serves `ports.ubuntu.com/ubuntu-ports`, not
  `archive.ubuntu.com/ubuntu`, which 404s every index.
- **`Suites`** — differ per release, and security is a separate stanza with its
  own suite list.

Copying the host's stanzas removes all three as a class. The role now touches
apt only when it has something to add, and cleans up after itself when it does
not, so a host where the component is enabled by `debian_extra_components` (as
`playbook-prod-proxmox-cluster.yaml` does) self-heals on the next run.

**Known limitation:** detection is per *file*, not per *stanza*. A sources file
holding several stanzas where only some are `Enabled: no` is judged by the whole
file. No host in this repo is in that shape, and the failure mode is a redundant
drop-in rather than a missing one.

## Tests

`tests/test.yml` runs `kernel_preflight.yaml` and `dkms_autoinstall.yaml`
against a scratch `/lib/modules` and a stub `dkms`. There are four cases,
each run twice:
- a newer kernel that DKMS has built the driver for;
- a newer kernel it hasn't built for yet;
- a fresh install with a newer kernel;
- a fresh install already on the newest kernel.

The command is at the top of the file. The test leaves out what needs a
real host: the meta upgrade, installing the driver and the udev swap.
`ansible/tests/apt-sources/verify-realtek.yml` covers the apt component in
containers.
