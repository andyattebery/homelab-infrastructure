# nvfd harness

A container harness for the `nvfd` role as media-01 gets it. It runs the **real** `playbook-media-01.yaml --tags nvfd`, with the
real `host_vars/media-01/vars.yaml`, against a container that stands in for media-01. Run a changed role or a changed curve here
before it goes to the host.

## Running it

```
cd ansible
tests/nvfd/run-all.sh                             # every scenario, one line per run of the playbook
tests/nvfd/run-all.sh curve                       # one of them
tests/nvfd/run.sh setup.yml verify-curve.yml      # the same, with all of its output
tests/nvfd/run.sh teardown.yml
```

It needs Docker running, `community.docker` (in `requirements.yaml`) and the internet. All four scenarios take about 12 minutes.
Everything the runs print is saved in `out/`: `out/<run>.log` is one run of the playbook, `out/verify-<scenario>.log` a scenario.

**Always go through `run.sh` or `run-all.sh`.** They set the two things that let the real playbook run here:
- `ANSIBLE_VAULT_PASSWORD_FILE`, the no-vault stub, so there is no 1Password prompt (`tests/apt-sources/README.md`);
- `ANSIBLE_VARS_ENABLED=""`. With no vars plugin, the vaulted `group_vars/` and `host_vars/media-01/` are never read for the
  stand-in, which is named `media-01` so that the play targets it unchanged. `run-real.yml` passes `vars.yaml` itself.

Give `setup.yml` before each verify playbook, because every scenario starts from a machine that has never had NVFD.

**Each run of the role asks GitHub for the newest release without a token,** and GitHub allows 60 such requests an hour from this
network. All four scenarios together make 20.

## What is real and what isn't

- **Real:**
  - the playbook, the role, `github_release_install` and its updater;
  - media-01's curve and GPU index;
  - the newest package from the role's `nvfd_repo`, with its systemd unit and that unit's sandbox;
  - systemd, at media-01's Ubuntu release.
- **A stand-in:** NVIDIA's library, built from `test/nvml-stub.c` in the role's `nvfd_repo`. It is one GPU with one fan, kept as
  files in `/dev/shm/nvml-stub`, which is how a scenario sets a temperature, reads what NVFD did, or breaks the GPU.
- **The users:** Ansible logs in as `deploy`, a plain user with sudo, so a task run as the wrong user shows.

## The scenarios

| Playbook | What runs | What must hold |
| --- | --- | --- |
| `verify-curve.yml` | The role on a fresh machine, the same again, then eight temperatures | The first run changes only NVFD's own things and the second changes nothing. The fan is where media-01's curve puts it, and at 100% from 75 °C up |
| `verify-lifecycle.yml` | A reboot, a speed set by hand, four updates, an NVFD that gave up, and the way back to an older release | NVFD starts by itself. The playbook puts the curve back. The updater installs a newer package, says so when NVFD can't run afterwards, also when only its unit changed, brings back an NVFD that had given up, and leaves a stopped one stopped. The playbook brings back one that gave up too. The role won't go back to an older package until the newer one is removed |
| `verify-refuse.yml` | 13 wrong inputs, a release that isn't there, a repo without packages, and a GPU that isn't there, has no fan, doesn't match its driver or refuses a speed. Then nothing wrong, and last a driver that refuses only when the curve comes back | Each stops at its own task, the inputs and releases before anything is installed. With nothing wrong, the run recovers |
| `verify-control.yml` | A curve that only reaches 100% at 95 °C | It deploys, and the check `verify-curve.yml` passes goes red at 85 °C |

`verify-control.yml` is the positive control for `fan-at.yml`, the check all the others use.

## Seeing a check fail

Take a check out of the role, and the scenario meant for it has to go red. **Do that in a copy, never in `roles/nvfd` itself:** another
session could deploy the broken role from this checkout. `NVFD_PLAYBOOK` makes the scenarios run another playbook, and Ansible looks
for roles beside a playbook first:

```
cd ansible
mkdir -p <dir>/roles && cp playbook-media-01.yaml <dir>/ && cp -R roles/nvfd <dir>/roles/
# break <dir>/roles/nvfd/tasks/main.yaml
ANSIBLE_ROLES_PATH="$PWD/roles:$HOME/.ansible/roles" NVFD_PLAYBOOK=<dir>/playbook-media-01.yaml tests/nvfd/run-all.sh refuse
```

| Taken out | What goes red |
| --- | --- |
| "Check that the GPU is there and has a fan" | `refuse`, at `index-not-there` |
| "Check that NVFD stays up" | `refuse`, at `speed-refused` |
| `nvfd_config_file is changed`, from "Give NVFD time to set the fan" | `refuse`, at `speed-refused-later` or at "The role waited for NVFD to read the config", depending on who is first |
| `github_release_install_post_update_command` | `lifecycle`, at "The updater says so" |
| its first line, which starts an NVFD that had failed | `lifecycle`, at "It installed the newest release and NVFD is up again" |
| `github_release_install_binary_path`, set to `/usr/local/bin/nvfd` instead | `lifecycle`, at "The updater says so" |

## What it can't show

- **The real driver inside the unit's sandbox.** Only media-01 has it. The role's last task is the check for that.
- **Whether the curve keeps the card cool.** That takes a real load.
