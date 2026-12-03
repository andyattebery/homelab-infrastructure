# nvidia_container_toolkit

Adds NVIDIA's `libnvidia-container` apt repository, installs `nvidia-container-toolkit`, and
registers the `nvidia` runtime with Docker so containers can request GPUs via
`runtime: nvidia` or `deploy.resources.reservations.devices`. On a fresh host the second works
only after dockerd's next start; see "A device request needs a dockerd start after the first
install". On a Jetson it skips the
repository, takes the toolkit from JetPack's own, and GPU requests need `runtime: nvidia` — see
"On a Jetson".

Does **not** install the NVIDIA driver — see "What this role does not do".

## Status: Production

## Inputs

All optional. The defaults are correct for every caller except a Jetson, which sets
`nvidia_container_toolkit_add_apt_source: false`.

- `nvidia_container_toolkit_add_apt_source` — default `true`. `false` skips `tasks/apt_repo.yaml`
  entirely (the legacy-file cleanup, `python3-debian` and the source), so the install task takes
  the toolkit from whatever source is already configured. Set it `false` on a Jetson, and only
  there.
  - Wrongly `false` on a host where no configured source carries the package: the install task
    fails with `No package matching 'nvidia-container-toolkit'`, or installs whatever older copy
    another source has.
  - Wrongly `true` on a Jetson: the nvidia.github.io source is added next to JetPack's. Apt's pin
    priorities then decide which toolkit installs, not this role.
- `nvidia_container_toolkit_gpgkey_url` — default
  `https://nvidia.github.io/libnvidia-container/gpgkey`. Passed to
  `deb822_repository` as `signed_by`, which downloads it to
  `/etc/apt/keyrings/<name>.asc` and references it from the `.sources` by path.
  A wrong or unreachable URL fails the play at that task; apt would otherwise
  reject the repo as unsigned.
- `nvidia_container_toolkit_apt_source_name` — default
  `nvidia-container-toolkit`. **This is the filename.** `deb822_repository`
  derives both `/etc/apt/sources.list.d/<slug>.sources` and
  `/etc/apt/keyrings/<slug>.asc` from it and offers no separate filename
  parameter. Keep it lowercase with only hyphens and digits: the slug rule
  differs between ansible-core 2.20 and 2.21, and names in that shape are
  identical under both.
- `nvidia_container_toolkit_apt_channel` — default `stable`. Set to
  `experimental` for pre-release toolkit builds. NVIDIA publishes both channels
  under the same layout, so this is a one-word change.
- `nvidia_container_toolkit_arch_map` — default maps `x86_64` → `amd64` and
  `aarch64` → `arm64`. An architecture not in the map falls through to
  `ansible_facts['architecture']` verbatim, which will not match a published
  directory and shows up as a 404 on `apt update`.
- `nvidia_container_toolkit_apt_repo_url` — built from the channel and the mapped
  architecture. Override it whole only to point at a mirror.
- `nvidia_container_toolkit_docker_config_path` — default `/etc/docker/daemon.json`. Must be the
  file `nvidia-ctk runtime configure --runtime=docker` actually writes. If it points somewhere
  else, both checksums come back empty, they compare equal, and Docker is **never** reloaded —
  the runtime silently fails to register on a fresh host.

### Inputs that no longer exist

`nvidia_container_toolkit_keyring_path` and
`nvidia_container_toolkit_apt_sources_list_path` are **gone**.
`deb822_repository` derives both paths from the source name, so they could only
have disagreed with reality. A playbook still setting either will not fail — the
variable is simply ignored — so grep for them when adopting this version.

`nvidia_container_toolkit_apt_repo_url` also changed shape: it used to be a
literal URL ending in `$(ARCH)`, and the previous README told callers to override
it with `experimental/deb/$(ARCH)`. That instruction no longer applies; use
`nvidia_container_toolkit_apt_channel: experimental` instead.

## Example

From `playbook-media-01.yaml`:

```yaml
- role: nvidia_container_toolkit
```

From `playbook-wsl-01.yaml`:

```yaml
- name: Install NVIDIA Container Toolkit
  ansible.builtin.include_role:
    name: nvidia_container_toolkit
```

From `playbook-turingpi-jetson.yaml`:

```yaml
- role: nvidia_container_toolkit
  vars:
    nvidia_container_toolkit_add_apt_source: false
```

All three run it after `geerlingguy.docker`, which is required — the role reloads `docker.service`
and expects the `docker` group and daemon config to exist.

## On a Jetson (JetPack 7.2+)

**The toolkit comes from JetPack's apt repo,** which the L4T image's `nvidia-l4t-apt-source`
configures. It carries `nvidia-container-toolkit` 1.19.1 on R39.2. NVIDIA's Jetson docs install
it from there: "install NVIDIA Container Toolkit (CTK) using the JetPack SDK APT repository"
(AGX Orin devkit user guide, Docker setup). Hence `nvidia_container_toolkit_add_apt_source: false`.

**Never install the `nvidia-container` metapackage** on a host whose Docker this repo manages, even
though NVIDIA's Orin Nano guide says `apt install nvidia-container`. Its only content is a helper
that reinstalls Docker; its dependencies are the four toolkit packages this role installs anyway.
From the 7.2.1-b49 deb, read 2026-11-20:

- Its postinst runs `systemctl start --no-block nv-install-docker`, which goes on in the
  background, outside the play.
- `nv-install-docker.sh` stops Docker and `apt-get remove`s `docker-ce docker-ce-cli
  containerd.io docker-buildx-plugin docker-compose-plugin docker-ce-rootless-extras`.
- It then writes its own `/etc/apt/sources.list.d/docker.list`, signed by
  `/etc/apt/keyrings/docker.gpg`, and reinstalls them.
- On failure it retries every 30 s (`Restart=on-failure`). After a success it deletes itself.
- Next to geerlingguy.docker's deb822 source, its `docker.list` is a second definition of the
  same repository, which is the conflict "What the migration removes" describes below.

**GPU requests: `runtime: nvidia`, and no device request.** On Orin the toolkit runs in CSV mode:

- `--gpus` alone fails there: "invoking the NVIDIA Container Runtime Hook directly (e.g.
  specifying the docker --gpus flag) is not supported" (toolkit v1.19.1).
- A Compose `deploy.resources.reservations.devices` request is the same `--gpus` request.
- With the device request next to `runtime: nvidia`, the first deploy failed outright (2026-11-22,
  Docker 29.10.0): `could not select device driver "nvidia" with capabilities: [[gpu]]`. See
  "A device request needs a dockerd start" below.
- `runtime: nvidia` alone is NVIDIA's documented form, and it needs neither the device driver nor
  the boot-time CDI spec.

## A device request needs a dockerd start after the first install

`runtime: nvidia` works as soon as the reload below registers the runtime. A device request
(`--gpus`, Compose `deploy.resources.reservations.devices`) needs more: dockerd's `nvidia` device
driver.

- dockerd registers that driver once, at start-up, and only if `nvidia-cdi-hook` or
  `nvidia-container-runtime-hook` is on PATH at that moment. See `RegisterGPUDeviceDrivers`,
  `daemon/command/daemon.go:293`, and `daemon/devices_nvidia_linux.go:38-79`, both @docker-v29.10.0.
- On a host where `geerlingguy.docker` and this role run in one play, dockerd started before the
  hooks existed, and this role only reloads it.
- So device requests fail with `could not select device driver "nvidia"` until dockerd's next start,
  whether a restart or a reboot.
- Hosts that already ran under an earlier version of this role, which always restarted, aren't
  affected.

**No `default-runtime`.** NVIDIA's guide also sets `"default-runtime": "nvidia"`. This role
doesn't, so only containers that name the runtime get the GPU.

**The driver is part of L4T.** `roles/nvidia_driver` does not run on a Jetson.

**`ansible/tests/apt-sources/verify-nvidia.yml` doesn't cover the `false` path.** That harness
runs `apt_repo.yaml` directly, and `false` skips exactly that file.

## Reload, not restart

The final task is `systemd: state=reloaded`, deliberately. Docker's `dockerd` reference lists
`runtimes` and `default-runtime` among the options that "can be reconfigured when the daemon is
running without requiring to restart the process" via `SIGHUP`. Registering the runtime
therefore costs no container downtime.

This role previously ended in an unconditional `state: restarted`, which stopped every container
on the host on every play run, whether or not the runtime config had changed.

**Requires `docker.service` to declare `ExecReload`.** The upstream docker-ce unit does
(`ExecReload=/bin/kill -s HUP $MAINPID`); confirm with `systemctl show docker -p CanReload`. A
unit without it makes `systemctl reload` fail, which fails the play.

## Why the change detection is a checksum bracket

`nvidia-ctk runtime configure` rewrites the daemon config in place and is idempotent in effect,
but it is a `command:` — Ansible cannot tell whether it changed anything. It does have a
`--dry-run` flag, but no documented stdout contract, so parsing its output would be a guess
about a format that can change between toolkit releases.

Instead the config file is `stat`-ed before and after and the checksums compared.
`ansible.builtin.stat` returns a sha1 `checksum` by default for regular files and omits the key
entirely when the path does not exist, hence the `| default('')` on both sides: a config that
did not exist before and does after compares unequal, which is the correct answer.

## Not a handler

The reload is an inline task with a `when:`, not a `notify:` + handler. Handlers notified from a
play's `roles` section are flushed at the end of the `tasks` section — after every other role
has run. Callers invoke this role before any `docker_compose_*` role, so a handler would mean a
first provisioning run deploys `runtime: nvidia` containers against a daemon that has not yet
loaded the runtime. Ordering matters more than handler deduplication here.

## What this role does not do

**It does not install or manage the NVIDIA driver**, and it assumes one is already present.
`nvidia.github.io/libnvidia-container` is a *different* apt repository from
`developer.download.nvidia.com/compute/cuda/...`; using the toolkit does not pull the host into
the CUDA repo for drivers.

The driver is `roles/nvidia_driver`, which must run **before** this role. Callers that do not use
it leave the driver to `apt` on the host; either way this role only assumes one is there. See
`docs/media-01-nvidia-driver.md` for the package-set reasoning.

## Why the architecture is resolved by Ansible, not `$(ARCH)`

NVIDIA publishes the repository as `…/stable/deb/$(ARCH)`, and apt expands
`$(ARCH)` in the one-line `.list` format. `sources.list(5)` documents that
substitution for the **suite** field and says nothing about `URIs:` in the deb822
format, so carrying it across would have been a bet on undocumented behaviour
that fails as a 404 on every index.

The architecture is therefore templated here. Both published paths were checked
directly rather than assumed:

    https://nvidia.github.io/libnvidia-container/stable/deb/amd64/InRelease  -> 200
    https://nvidia.github.io/libnvidia-container/stable/deb/arm64/InRelease  -> 200

## What the migration removes from a long-lived host

The file this role used to write is not the file on an existing host. A host set
up by following NVIDIA's install docs by hand carries their **stock** published
`.list`, which enables a second, legacy `stable/ubuntu18.04/$(ARCH)` suite
alongside the current one. Deleting the `.list` removes both.

The signing key also moves out of `/etc/apt/trusted.gpg.d/`, where it was trusted
for **every** repository on the host, into `/etc/apt/keyrings/` where it signs
only this one.

Both removals are mandatory rather than cosmetic: `deb822_repository` writes
`<name>.sources`, so leaving the `.list` in place means two files defining the
same repository — "configured multiple times" on every `apt update`, or a
`Signed-By` conflict.

Verified in `ansible/tests/apt-sources/verify-nvidia.yml`, which seeds NVIDIA's
stock two-line file verbatim before running the role so the cleanup assertions
cannot pass vacuously, and asserts the toolkit actually installs from
`nvidia.github.io` on both amd64 and arm64.
