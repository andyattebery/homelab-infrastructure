# nvfd

Runs one NVIDIA GPU's fans on a temperature curve with [NVFD](https://github.com/Infinirc/nvfd), a small daemon that talks to the
driver directly, so it needs no X server. For a card whose own fan curve lets it throttle for heat while the fan still has room.

Every fan on that GPU follows the curve. The machine's other GPUs stay with the driver.

## Status: Production

## Inputs

Required. Neither has a default. If one is missing or malformed, the role stops before it installs anything.

- `nvfd_gpu_index` is the GPU's number in `nvfd list`, the same as in `nvidia-smi`. With more than one NVIDIA GPU, look again after
  a change of hardware, because NVIDIA doesn't promise that the order stays the same. **Wrong:** an index that isn't there, or a
  GPU without a fan, stops the role after the install, before it writes the curve or starts NVFD. The index of another GPU puts
  the curve on that one, and nothing says so.
- `nvfd_curve` is a dictionary of 1 to 20 points, each a temperature in whole °C (0-100) to a fan speed in whole % (30-100). NVFD
  draws straight lines between them, holds the first speed below the first point and the last speed above the last one.
  - **The speed may not fall as the temperature rises.** The role refuses such a curve. NVFD would run it.
  - **30% is the floor.** NVFD raises anything lower, and 30% is also the lowest speed the card this was written for reports.
  - **Wrong:** a last point that comes too late changes nothing about throttling. The curve has to reach its top speed well
    before the temperature the driver throttles at, because a GPU under full load can climb the last 15 °C in half a minute. NVFD
    takes up to 5 s of that to look, and the fan another 6-10 s to speed up.

Optional:

- `nvfd_repo`, default `andyattebery/nvfd-deb`: the `owner/repo` to install from. Its newest release has to carry
  `nvfd_amd64.deb` or `nvfd_arm64.deb`, whichever this machine needs. **Wrong:** the role stops before it installs anything.
- `nvfd_release_tag`, default empty, which means the newest: a release of that repo to stay on. Updates stop until it is empty
  again. **Wrong:** with a tag that doesn't exist, the role stops before it installs anything. One older than what is installed
  stops it too ("Going back").

## Example

From the calling playbook:

```yaml
- role: nvfd
  tags: nvfd
```

From that host's `host_vars`:

```yaml
nvfd_gpu_index: 0
nvfd_curve:
  50: 30
  75: 100
```

That is 30% up to 50 °C, 58% at 60 °C, 86% at 70 °C and 100% from 75 °C up.

The driver has to be there already, so `nvidia_driver` comes first.

## Where the package comes from

NVFD's releases have no binaries. `nvfd_repo` builds them: every day it looks at NVFD's newest release, and if that's a new one, it
builds a .deb from it, tests it as a running service, and publishes it if the test passes. The package holds NVFD's own systemd
unit, so the two can't drift apart.

`github_release_install` installs it, and leaves its updater on the host. A topgrade run then updates NVFD between playbook runs.
The package restarts NVFD, and after 12 s the updater checks that it is still up. If not, topgrade shows a failed step. An NVFD
that was stopped on purpose stays stopped. One that had failed for good is started again, in case this is the update that
repairs it.

**Nobody reads NVFD's changes on the way,** and NVFD runs as root. `nvfd_repo`'s test catches a release that is broken, not one
that is malicious.

### Going back

1. Set `nvfd_release_tag` to the release you want.
2. Run `sudo apt remove nvfd`. apt won't replace a package with an older one, and neither will the role.
3. Run the role.

## How it behaves

| When | The fan |
| --- | --- |
| The machine boots | On the card's own curve until everything else in `multi-user.target` has started, then on this one |
| NVFD stops or is removed | Back on the card's own curve |
| NVFD crashes | Back on the card's own curve, and on this one again about 5 s later |
| NVFD fails five times in a minute | On the card's own curve. NVFD stays off until the next boot, the role's next run or `sudo systemctl start nvfd` |

## Traps

- **Nothing reports an NVFD that has died.** The card then throttles as it did without it. `systemctl status nvfd` and
  `journalctl -u nvfd` show why.
- **NVFD's own safeguard may sit above the temperature that matters.** It goes to 100% three degrees below the card's maximum
  operating temperature, which can be higher than the target the driver throttles at. `nvidia-smi -q -d TEMPERATURE` shows both.
- **A speed set with `nvfd` outlives a reboot, but not this role.** `sudo nvfd 0 100` holds 100% until `sudo nvfd 0 curve`, or
  until the role's next run puts the curve back. `sudo nvfd 0 auto` does the same with the card's own curve.
- **Any other tool that sets the fan loses.** NVFD sets it again every 5 s.
- **A driver upgrade can stop NVFD until the reboot it needs.** Until then the new library doesn't match the running driver, and
  an NVFD that restarts can't reach the GPU ("Driver/library version mismatch"). A stop or a restart still gives the fan back
  first. After a crash in that time, nothing can, and the fan stays at its last speed until the reboot.
- **NVFD turns persistence mode on** for every NVIDIA GPU in the machine, so their driver stays loaded while nothing uses them.
- **systemd calls NVFD started before it has set the fan once,** and a running NVFD takes up to 5 s to read a new curve. That's why
  the role waits 12 s after any change and then checks that NVFD is up and hasn't restarted.

## Removing it

Take the role out of the playbook, then run `sudo apt remove nvfd`. That stops NVFD and gives the fan back to the card.
`/etc/nvfd` and `/etc/github-release-install/nvfd.env` stay. The second is harmless, because the updater skips a program that
isn't there.

## Tests

`tests/nvfd/` in this repo's Ansible directory runs the real playbook against a container with systemd, the real package and a
stand-in for NVIDIA's library. Its README lists what each scenario proves.
