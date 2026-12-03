# jetson_stats

Installs jtop ([jetson-stats](https://github.com/rbonghi/jetson_stats)) on an NVIDIA Jetson:
- `jtop.service`, run as root from a venv of its own;
- the `jtop` client on the PATH;
- a topgrade entry that updates it.

jtop shows the GPU's load, its share of memory and each process's GPU memory, which NVML tools such as nvtop and
`nvidia-smi` don't on Orin.

## Status: Production

Runs on an Orin Nano with L4T R39.2 (JetPack 7.2) and Ubuntu 24.04's Python 3.12.

## Inputs

### Optional

- **`jetson_stats_requirement`** (default `"jetson-stats>=7.3.0"`): the pip requirement the role installs, and
  the one `jetson-stats-update` upgrades within.
  - 7.3.0 carries the fixes for JetPack 7.2 (L4T R39) on the Orin Nano (jetson_stats PR #944).
  - 7.2.1 fixed GPU load stuck at 0 on JetPack 7.x Orin. A floor below it allows that bug back.
  - An exact pin, such as `jetson-stats==7.3.0`, holds that version, because the update keeps to the requirement.
- **`jetson_stats_venv_path`** (default `/opt/jetson-stats`): the venv jtop runs from.
  - Root runs its code, so it must stay root-owned. It must never sit under a user's home.
  - Changing it builds a new venv and leaves the old one behind.
- **`jetson_stats_users`** (default `[]`): the users who run jtop and topgrade on the host.
  - Each joins the `jtop` group from their next login, and gets `~/.config/topgrade.d/jetson-stats.toml`.
  - A user who isn't listed needs `sudo jtop`, and updates with `sudo jetson-stats-update`.
  - A name with no account on the host creates one, because that's what the `user` module does with an unknown
    name.

## Example

From the calling playbook:

```yaml
- role: jetson_stats
  vars:
    jetson_stats_users: ["{{ ansible_user }}"]
  tags: jtop
```

## Updating

- **`topgrade` updates it.** Its custom-commands step runs `sudo /usr/local/bin/jetson-stats-update` from the
  drop-in. The script upgrades jetson-stats within `jetson_stats_requirement`, wheels only, then restarts
  `jtop.service`.
  - topgrade 16.2.0 and later loads every file in `~/.config/topgrade.d/` and merges it into its config. Since
    17.7.0 topgrade doesn't create that directory itself, so the role does.
  - `[commands]` merge by key, so the entry adds to any `[commands]` in the user's own `topgrade.toml`.
  - topgrade runs a custom command as `$SHELL -c <command>`. So the entry is one command with no shell syntax, and
    works the same under fish or sh.
- **Without topgrade:** `sudo jetson-stats-update`.
- **Nothing updates it between runs.** There's no timer.
- **A symlinked `~/.config/topgrade.d` is refused.** Something else owns it, such as a dotfiles checkout, and the
  role would write into it. Add the entry there by hand.
- **A failed update leaves the installed version running.** That happens when PyPI is unreachable, or a release
  has no wheel.

## Traps

### Never build jetson-stats as root

jetson-stats' `setup.py` hooks `build_py` (`JTOPBuildPy`). Built from its sdist as root outside a container, it runs
`_run_service_install`, which:
- stops and deletes `/etc/systemd/system/jtop.service`;
- installs upstream's unit (`ExecStart=/usr/local/bin/jtop --force`), then enables and starts it;
- writes `/etc/profile.d/jtop_env.sh`;
- runs `groupadd jtop` and adds `$SUDO_USER` to it.

That swaps this role's unit for one aimed at the wrong path. So the role and `jetson-stats-update` both pass
`--only-binary=:all:`. PyPI ships `py3-none-any` wheels for jetson-stats and its three dependencies (`smbus2`,
`distro`, `nvidia-ml-py`).

### Why a venv in /opt

- **Ubuntu 24.04's pip refuses system-wide installs (PEP 668).** Its message offers two routes: a venv for a
  non-Debian package ("create a virtual environment using python3 -m venv path/to/venv"), and pipx for an
  application.
- **pipx doesn't work here.** Ubuntu 24.04 ships 1.4.3, and `community.general.pipx` refuses anything below 1.7.0.
- **jetson-stats' own README installs with `sudo pip3 install --break-system-packages`.** That's PEP 668's escape
  hatch, into the site-packages apt owns.
- **Its uv script puts the venv in the invoking user's home,** which the root service then runs.
- **`uvx` installs nothing.** It runs a tool from a temporary cache, and a root unit needs a fixed path.

### Upgrades restart the service

The client refuses a service of another version: "Mismatch version jtop service: […] and client: […]"
(`jtop/jtop.py`). So the role's handler and `jetson-stats-update` both restart `jtop.service` after an upgrade.

### The jtop group

- **`jtop.service` refuses to start without it.** It owns `/run/jtop.sock` as `root:jtop`, mode 0660
  (`jtop/service.py`).
- **Members can change hardware settings through the root service.** From jtop's CTRL page they can change fan,
  nvpmodel and `jetson_clocks` settings. The service saves them in `/usr/local/jtop/` (`{sys.base_prefix}/local/jtop`)
  and re-applies them whenever it starts.
- **On its own, the service changes no setting.** At its first start it only stores the current clocks, with
  `jetson_clocks --store`.

### The client doesn't install its own unit here

Run as root outside a virtualenv, `jtop` installs and starts a missing `jtop.service` itself (`jtop/__main__.py`).
Run from this venv it doesn't, so the role's unit is the only one.

### A Python minor upgrade breaks the venv

The venv links to `/usr/bin/python3`, so it follows that interpreter's patch releases from apt. A new minor version
leaves the venv's packages behind. On L4T that comes with a new Ubuntu release. Delete `jetson_stats_venv_path`
and re-run the role.
