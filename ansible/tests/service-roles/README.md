# service-roles harness

A container harness for the roles that a host's baseline installs and keeps running: `node_exporter` with its textfile directory,
`beszel_agent`, `zfs_exporter`, `pbs_exporter`, `scrutiny_collector` and `power_saving`, and for `github_release_install` under four of
them. It answers questions that a fixture test can't:
- does a second run change nothing?
- does a service run the program that was just installed?
- does it stop cleanly?
- does it cope with what it meets on a host: a server that isn't up yet, a root on ZFS?

## Running it

```
cd ansible
tests/service-roles/run.sh setup.yml verify.yml
tests/service-roles/run.sh teardown.yml
```

It needs Docker running, `community.docker` and `prometheus.prometheus` (in `requirements.yaml`) and the internet. It takes about four
minutes. `out/first.log` and `out/second.log` hold what the two runs of the roles printed, and `out/node_exporter/` keeps that download
between runs.

**Always go through `run.sh`.** It sets the no-vault stub, so there is no 1Password prompt (`tests/apt-sources/README.md`).

**Give `setup.yml` before `verify.yml` every time.** The first run has to meet the older releases.

**Each go makes 12 requests to GitHub without a token,** and GitHub allows 60 an hour from this network, which the hosts share. What is
left: `curl -s https://api.github.com/rate_limit`. Asking costs nothing. A request that times out fails a run too: go again before
looking for a fault in the roles.

## What is real and what isn't

- **Real:** the roles, `github_release_install` and its on-host updater, the released programs, and systemd, on Debian 13.
- **Not there:**
  - a PBS server, so `pbs_exporter`'s `bootstrap.yaml` doesn't run, and the exporter gets a stand-in token;
  - a Beszel hub: the agent finds nothing at its address, and listens for one over SSH;
  - Scrutiny: `fake-scrutiny.py` answers 404 as Traefik does, and as Scrutiny once `/run/scrutiny-up` exists;
  - ZFS, so `zfs_exporter` has no pools to report. For Beszel's agent there are the two traces of a pool that it goes by: a mount with
    the pool's name, and that name as a disk's label in udev's database.
- **`group_vars/all` and `host_vars/nas-host-01`:** `roles.yml` reads `node_exporter`'s settings from the first, Beszel's extra ones from
  the second, and nothing else. Their vaulted values are never needed.

## How it works

`setup.yml` starts each of the three services on an older release, leaves two udev rules that `power_saving` used to write and a metric
in the textfile directory, and sets up the pool and Scrutiny's stand-in. `verify.yml` then runs `roles.yml` twice, starts the collector
in between and lets its server come up only after it has been turned away, lets the on-host updater replace `zfs_exporter` once, stops
Beszel's agent, and checks everything at the end in one go, so that one run lists every fault.

## The twelve checks

| Check | What it catches |
| --- | --- |
| The first run works | A role that fails on a host with older releases |
| It installs the three newest releases | A setup that no longer starts from older ones, which would make the next check mean nothing |
| Each service then runs the program that is on disk | A new program that is installed while the old one keeps running |
| A second run changes nothing | Two roles that undo each other, or an install on every run |
| The updater finds zfs_exporter up to date | A version the updater can't read |
| The updater restarts zfs_exporter onto a newer release | An update by topgrade that leaves the old program running |
| The Scrutiny collector waits for its server | A collector that fails after every boot of the machine its server runs on |
| Beszel's agent finds the disk under a root on ZFS | A `FILESYSTEM` in nas-host-01's `host_vars` that the agent no longer understands |
| Beszel's agent stops without an error | A sandbox that keeps the agent from cleaning up |
| power_saving's two dead udev rules are gone | A rule file that stays on the hosts |
| The SATA link setting is still made at boot | A cleanup that removes the setting along with its rule |
| node_exporter still serves what is in the textfile directory | A collector that lost its directory |

## Seeing a check fail

Break a role, and the check meant for it has to go red. **Do that in a copy, never in `roles/` itself:** another session could deploy the
broken role from this checkout.

```
cd ansible
C=<dir>; mkdir -p $C/tests $C/group_vars/all
cp -R roles ansible.cfg $C/ && cp group_vars/all/vars.yaml $C/group_vars/all/
mkdir -p $C/host_vars/nas-host-01 && cp host_vars/nas-host-01/vars.yaml $C/host_vars/nas-host-01/
cp -R tests/service-roles tests/apt-sources $C/tests/ && ln -s "$PWD/.venv" $C/.venv
# break something in $C
cd $C && tests/service-roles/run.sh setup.yml verify.yml
```

| Taken out | What goes red |
| --- | --- |
| `node_exporter_enabled_collectors`, from `group_vars/all/vars.yaml` | node_exporter still serves what is in the textfile directory |
| The first task of `power_saving/tasks/configure_sata.yaml` | The SATA link setting is still made at boot |
| The second `ExecStartPre=` in `scrutiny_collector/templates/scrutiny-collector.service.j2` | The Scrutiny collector waits for its server |
| `beszel_agent_extra_env`, from `host_vars/nas-host-01/vars.yaml` | Beszel's agent finds the disk under a root on ZFS |

## What it can't show

- **Whether a kernel takes the power settings.** The container only has the files.
- **Whether the exporters report the right numbers.** They have nothing to report on here.
