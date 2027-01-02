# Tests

Nothing here runs automatically — there is no CI. These are run by hand, before
declaring a change done, and they exist because the alternative is finding out on
a production host.

Four patterns live in this repo, in increasing order of cost. **Use the cheapest
one that can actually fail for the right reason.**

| Pattern | Lives in | Contacts | Use it for |
| --- | --- | --- | --- |
| Invariant check | `tests/test-*.yml` | nothing (`connection: local`) | facts that must hold repo-wide — inventory, `host_vars`, vault wiring, and rules about the roles' own source |
| Role fixture test | `roles/<role>/tests/test.yml` | nothing (localhost + tempdir) | a role's decision logic, with its paths pointed at a scratch directory. First look for a path written in a task that the test runs: from here, that task changes this machine's own file |
| Container integration | `tests/<subject>/` | throwaway containers | anything whose result depends on a real distro — apt, packages, service config, services under systemd — and a playbook that changes a live service, run unchanged against a container named as its host, with stubs for the machine's boundaries. Sixteen subjects today: `apt-sources/`, `vdesktop/`, `strata-bench/`, `strata-model/`, `nvfd/`, `service-roles/`, `sync-project-notes/`, `traefik-certificates/`, `restic-maintenance/`, `ssh-config/`, `claude-desktop/`, `default-locale/`, `pbs-tailscale-certificate/`, `grafana-service-account/`, `htpc-strata/` and `distro-iso-feed-copy/` |
| pytest | `roles/<role>/tests/*.py`; `tests/<subject>/` for Python a playbook ships | nothing (I/O injected) | vendored Python that ships inside a role or from `files/` |

## Running them

```
cd ansible

# invariant checks — safe any time, contact no host
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh ANSIBLE_ROLES_PATH=roles \
  .venv/bin/ansible-playbook -i localhost, tests/test-tdarr-node-win-config.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i localhost, tests/test-media-data-disks.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh ANSIBLE_ROLES_PATH=roles \
  .venv/bin/ansible-playbook -i localhost, tests/test-github-release-install-win.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i localhost, tests/test-ceph-osd-config.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i localhost, tests/test-until-waits.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i localhost, tests/test-docker-01-data-dirs.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i localhost, tests/test-github-release-update-reachable.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i localhost, tests/test-ansible-cfg.yml

# this one DOES read the vault — the MACs it checks are vaulted values
.venv/bin/ansible-playbook tests/test-network-interface-pinning.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh ANSIBLE_ROLES_PATH=roles \
  .venv/bin/ansible-playbook -i localhost, tests/test-pci-passthrough.yml

# role fixture tests (the vault variable for the reason under "Fixtures and secrets")
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/e1000e_disable_offloads/tests/inventory \
  roles/e1000e_disable_offloads/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_pin_network_interface/tests/inventory \
  roles/pve_pin_network_interface/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_pci_mapping/tests/inventory \
  roles/pve_pci_mapping/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_vm_hostpci/tests/inventory \
  roles/pve_vm_hostpci/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_vm_usb/tests/inventory \
  roles/pve_vm_usb/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_backup_job_exclude_templates/tests/inventory \
  roles/pve_backup_job_exclude_templates/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_storage_add_backup_01_pbs/tests/inventory \
  roles/pve_storage_add_backup_01_pbs/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_cluster_acme/tests/inventory \
  roles/pve_cluster_acme/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pbs_acme_certificate/tests/inventory \
  roles/pbs_acme_certificate/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pikvm_certbot_dns_cloudflare/tests/inventory \
  roles/pikvm_certbot_dns_cloudflare/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/vfio_pci_early_bind/tests/inventory \
  roles/vfio_pci_early_bind/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_node_ceph/tests/inventory \
  roles/pve_node_ceph/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_cluster_ceph/tests/inventory \
  roles/pve_cluster_ceph/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_ceph_upgrade/tests/inventory \
  roles/pve_ceph_upgrade/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_node_rebuild/tests/inventory \
  roles/pve_node_rebuild/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_cephx_migration/tests/inventory \
  roles/pve_cephx_migration/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/kernel_parameters/tests/inventory \
  roles/kernel_parameters/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/systemd_unit_watchdog/tests/inventory \
  roles/systemd_unit_watchdog/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/systemd_cifs_mount/tests/inventory \
  roles/systemd_cifs_mount/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/github_release_install/tests/inventory \
  roles/github_release_install/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/sway_headless_wayland_session/tests/inventory \
  roles/sway_headless_wayland_session/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/udev_rule/tests/inventory \
  roles/udev_rule/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/udev_shim/tests/inventory \
  roles/udev_shim/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/sunshine/tests/inventory \
  roles/sunshine/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_lxc/tests/inventory \
  roles/pve_lxc/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/docker_compose_podsync/tests/inventory \
  roles/docker_compose_podsync/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/realtek_dkms/tests/inventory \
  roles/realtek_dkms/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/data_disk_offload/tests/inventory \
  roles/data_disk_offload/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/gpu_encoder_sweep_node_win/tests/inventory \
  roles/gpu_encoder_sweep_node_win/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/kernel_module/tests/inventory \
  roles/kernel_module/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/podman_quadlet_gpu_encoder_sweep_node/tests/inventory \
  roles/podman_quadlet_gpu_encoder_sweep_node/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_cluster_ha/tests/inventory \
  roles/pve_cluster_ha/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/pve_vm_disk_options/tests/inventory \
  roles/pve_vm_disk_options/tests/test.yml
# the role that installs the Mac's backup app, against stand-ins for Xcode, codesign, launchd and the app's own helper. It
# starts the real git and nothing else, and case 10 runs the role once more in a command of its own (about 2 minutes in all)
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/resticbar/tests/inventory \
  roles/resticbar/tests/test.yml
# restic_client_macos: the part that makes resticprofile's launchd jobs and takes them away, against stand-ins for launchctl,
# pgrep and the signed copy. About 80 seconds: one case waits for a job that launchd doesn't let go of
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/restic_client_macos/tests/inventory \
  roles/restic_client_macos/tests/test.yml
# healthchecks_checks: against a stand-in for Healthchecks' API on 127.0.0.1, which the test starts and ends
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/healthchecks_checks/tests/inventory \
  roles/healthchecks_checks/tests/test.yml

# these nine fixture tests need the `docker` CLI -- the only ones with an external
# dependency. None needs a daemon: `docker compose config` renders and exits,
# starts nothing.
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_wyoming_faster_whisper/tests/inventory \
    roles/docker_compose_wyoming_faster_whisper/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_calibre/tests/inventory \
    roles/docker_compose_calibre/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_tdarr/tests/inventory \
    roles/docker_compose_tdarr/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_karakeep/tests/inventory \
    roles/docker_compose_karakeep/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_audiobookshelf/tests/inventory \
    roles/docker_compose_audiobookshelf/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/audiobook_organizer/tests/inventory \
    roles/audiobook_organizer/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_gpu_encoder_sweep_hub/tests/inventory \
    roles/docker_compose_gpu_encoder_sweep_hub/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_gpu_encoder_sweep_node/tests/inventory \
    roles/docker_compose_gpu_encoder_sweep_node/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_llama_server/tests/inventory \
    roles/docker_compose_llama_server/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_traefik/tests/inventory \
    roles/docker_compose_traefik/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_syncthing/tests/inventory \
    roles/docker_compose_syncthing/tests/test.yml

# this one needs a running Docker daemon, not just the CLI: it starts a few busybox
# containers in a throwaway Compose project and checks that docker_compose_state:
# absent removes one stack and leaves the other, what `up` reports as a change,
# config files that belong to the app, values that Compose would change on their way
# through the .env, and which container a changed config file restarts
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose/tests/inventory \
    roles/docker_compose/tests/test.yml

# this one needs the daemon and the internet: it runs the real RackPeek and its sync job against a stand-in for
# DSM, Prometheus and DNS (about a minute, and 150 MB of images the first time)
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_rackpeek/tests/inventory \
    roles/docker_compose_rackpeek/tests/test.yml

# these two need the daemon too, but start nothing: the role asks it for a container to restart
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_strata/tests/inventory \
    roles/docker_compose_strata/tests/test.yml
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_hermes_agent/tests/inventory \
    roles/docker_compose_hermes_agent/tests/test.yml

# this one runs the real Hermes and Squid against stand-ins for the two model servers. It needs the daemon, the internet and
# about 5 minutes, and 4 GB of images the first time. It stops if the machine has a container named hermes already
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook \
    -i roles/docker_compose_hermes_agent/tests/inventory \
    roles/docker_compose_hermes_agent/tests/agents.yml

# this one runs in a container with two networks: it needs two network cards whose addresses differ, and macOS
# shows Ansible's Python one and the same address for every card of a Mac
docker network create nic-test-1; docker network create nic-test-2
docker run --rm --network nic-test-1 --network nic-test-2 --volume "$PWD":/ansible:ro --workdir /ansible \
  --env ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  --env CORE="$(.venv/bin/python -c 'import ansible.release as r; print(r.__version__)')" python:3.14-slim sh -c '
    apt-get update -qq && apt-get install -qq --yes iproute2 && pip install --quiet "ansible-core==$CORE" &&
    ansible-playbook -i roles/debian_add_network_interface/tests/inventory \
      roles/debian_add_network_interface/tests/test.yml'
docker network rm nic-test-1 nic-test-2

# container integration — see each harness's own README.md, and use its wrapper
tests/apt-sources/run.sh setup.yml verify-fish.yml
tests/apt-sources/run.sh setup.yml verify-proxmox.yml
tests/vdesktop/run.sh setup.yml verify-sunshine-repo.yml
tests/vdesktop/run.sh setup.yml verify-firefox-repo.yml
tests/vdesktop/run.sh setup.yml verify-wayland-packages.yml
# self-isolating: it removes the group its own control depends on, so it is correct
# run twice without setup.yml in between
tests/vdesktop/run.sh setup.yml verify-udev-rule.yml
tests/vdesktop/run.sh setup.yml repro.yml
# the real playbook-media-01-strata-bench.yaml against a stand-in for media-01
tests/strata-bench/run.sh setup.yml verify-clean.yml
tests/strata-bench/run.sh setup.yml verify-fail.yml
tests/strata-bench/run.sh setup.yml verify-refuse.yml
tests/strata-bench/run.sh setup.yml verify-restore.yml
tests/strata-bench/run.sh setup.yml verify-single.yml
tests/strata-bench/run.sh setup.yml verify-sanity.yml
tests/strata-bench/run.sh setup.yml verify-host.yml
tests/strata-bench/run.sh setup.yml verify-nocheck.yml
# the real playbook-media-01-strata-model.yaml against a stand-in for media-01, all four scenarios
tests/strata-model/run-all.sh
# the real playbook-media-01.yaml --tags nvfd against a stand-in for media-01, all four scenarios. It installs nvfd's newest
# release from GitHub
tests/nvfd/run-all.sh
# the exporters, the Beszel agent, the Scrutiny collector and power_saving on a Debian 13 stand-in, run twice. It installs their newest
# releases from GitHub
tests/service-roles/run.sh setup.yml verify.yml
# the real role distro_iso_feed_copy on an Ubuntu 22.04 stand-in, run twice, with a drive that isn't there. It installs the script's newest
# release from GitHub
tests/distro-iso-feed-copy/run.sh setup.yml verify.yml
# the real playbook-sync-project-notes.yaml against three Syncthings that stand in for the Mac, nas-01 and claude-01
tests/sync-project-notes/run.sh
# the real playbook-traefik-remove-certificates.yaml against machines with a Docker of their own, the role's Traefik and made-up certificates
tests/traefik-certificates/run.sh
# the real role restic_maintenance and playbook-backup-01-forget-restic-backups.yaml on a Debian 13 stand-in, with a year of made-up
# backups. It installs restic's newest release from GitHub
tests/restic-maintenance/run.sh
# the real role ssh_config with the real ssh config of the Mac and claude-01, on an Ubuntu 26.04 stand-in with made-up values
tests/ssh-config/run.sh
# the real playbook-default-locale.yaml and configure_server on every system that the hosts run, through real restarts. The first run builds ten
# images, among them Fedora's and Arch's
tests/default-locale/run.sh
# the real role pbs_tailscale_certificate on a Debian 13 stand-in, with stand-ins for Tailscale and PBS
tests/pbs-tailscale-certificate/run.sh
# the real role grafana_service_account against a throwaway Grafana 13.4.1 (the first run downloads its image), and
# scripts/op-store-field.sh against a stand-in for 1Password's CLI
tests/grafana-service-account/run.sh
# the Mac's pause script (files/macbook-pro-01/backup-pause.sh.j2) against a throwaway Grafana 13.4.1 and a stand-in for Healthchecks.
# On a Mac only: it uses macOS's date
tests/backup-pause/run.sh
# the real roles that keep the Claude desktop app running where nobody sits, on an Ubuntu 26.04 stand-in. The first run downloads the app
# three times (190 MB each). It leaves a picture of the screen to look at
tests/claude-desktop/run.sh
# ZINC on htpc-01: its deploy, unit, gpu-mode and sleep check, and the benchmark, by the real playbooks against stand-ins for htpc-01 with the
# real llama-swap
tests/htpc-zinc/run.sh

# pytest
.venv/bin/pytest roles/docker_compose_certbot_asrock_ipmi/tests/ -q
.venv/bin/pytest roles/docker_compose_certbot_turingpi_bmc/tests/ -q
.venv/bin/pytest roles/docker_compose_rackpeek/tests/ -q
.venv/bin/pytest roles/pve_pci_mapping/tests/ -q
.venv/bin/pytest roles/textfile_collector_pve_pci_mapping/tests/ -q
.venv/bin/pytest roles/textfile_collector_rockchip/tests/ -q
.venv/bin/pytest roles/github_release_install/tests/ -q
.venv/bin/pytest roles/udev_shim/tests/ -q
.venv/bin/pytest roles/pikvm_ch9329_kvm_switch_input/tests/ -q
.venv/bin/pytest roles/docker_compose_strata/tests/ -q
.venv/bin/pytest roles/pcie_aer_cor_mask/tests/ -q
.venv/bin/pytest roles/textfile_collector_bmc_chassis_status/tests/ -q
.venv/bin/pytest roles/textfile_collector_pcie_aer/tests/ -q
.venv/bin/pytest roles/restic_maintenance/tests/ -q
.venv/bin/pytest roles/textfile_collector_restic/tests/ -q
# ComfyUI's local-patches startup hook (files/htpc-01/comfyui/local-patches/); needs `git`
.venv/bin/pytest tests/comfyui_local_patches/ -q
# the client of playbook-htpc-01-zinc-bench.yaml
.venv/bin/pytest tests/htpc-zinc/ -q
# scripts/resticbar-changes.py, against a made-up repo and a stand-in for the app. It also reads the real values file
.venv/bin/pytest tests/resticbar-changes/ -q
```

## Role resolution: the thing that bites first

Ansible resolves roles relative to the **playbook's** directory. A playbook in
`tests/` therefore cannot see `ansible/roles/` and every `include_role` fails with
"the role was not found" — which looks like a role bug and is not one.

Two fixes are in use, both fine:

- `ANSIBLE_ROLES_PATH=roles` on the command line — see
  `tests/test-tdarr-node-win-config.yml`. Good for a single file.
- a `roles -> ../../roles` symlink inside the test directory — see
  `tests/apt-sources/`. Better when several playbooks share a directory, since
  nobody has to remember the variable.

Role fixture tests under `roles/<role>/tests/` use the symlink, and that is what
puts them inside the tree -- being under `roles/` is not enough on its own, because
resolution starts from the *playbook's* directory, which is `tests/`. See
`roles/e1000e_disable_offloads/tests/roles/`, a single
`<role> -> ../../` link.

A role directory that carries both a fixture test and a pytest needs a `conftest.py`
with `collect_ignore = ["roles"]` next to the tests — pytest otherwise recurses through
the `roles/<role> -> ../../` link and collects the same file dozens of times.
`roles/pve_pci_mapping/tests/` is the example.

A role that itself `include_role`s another needs **one link per role**, or the
nested include fails the same way. `roles/docker_compose_wyoming_faster_whisper/tests/roles/`
has two: `docker_compose_wyoming_faster_whisper -> ../../` and
`docker_compose -> ../../../docker_compose`. `roles/docker_compose_calibre/tests/roles/` and
`roles/docker_compose_tdarr/tests/roles/` are the same shape -- every `docker_compose_*` wrapper
role needs both links.

## Where a new test goes

Ask what could actually be wrong, and pick the pattern that can catch it.

- **"the inventory or host_vars must say X"** → `tests/test-<subject>.yml`,
  `connection: local`. `test-network-interface-pinning.yml` is the model: it
  asserts every cluster node declares its NIC pins, without touching a node.
- **"this role decides the wrong thing given input Y"** → a role fixture test.
  Point the role's path variables at a `tempfile` directory and `import_role` the
  **real** role. `roles/e1000e_disable_offloads/tests/test.yml` is the model.
  This is why roles take their paths from `defaults/main.yaml` rather than
  hardcoding them — a role that hardcodes `/etc/...` cannot be tested this way.
  A role whose decisions rest on a CLI's output (`ceph`, `pveceph`,
  `pve-network-interface-pinning`) takes the command path from `defaults/`
  too, and the test drops a stub script there that answers with output
  captured from the real system — `roles/pve_node_ceph/tests/test.yml` and
  `roles/pve_ceph_upgrade/tests/test.yml` are the models; a stub that also
  appends its argv to a log lets a case assert the exact command sequence
  (`roles/pve_node_rebuild/tests/test.yml`). Include only the
  decision task files (`tasks_from:`); the parts that need the real system
  stay out, and the README says so.
- **"this rule must hold everywhere in the roles' own source"** → also
  `tests/test-<subject>.yml`, but reading files rather than variables.
  `test-until-waits.yml` is the model: it shells out to `tests/check-until-waits.py`,
  which parses every task file and playbook and fails on any `until` wait that
  cannot fail. Python and not a Jinja expression on purpose — `block`/`rescue`/`always`
  nesting is arbitrary-depth, and a Jinja flatten has to hard-code how deep to look,
  which is the same vacuous pass the check exists to catch. Assert the case-set size
  before concluding anything from a green run: a glob that matches nothing reports
  itself as a perfect result.
- **"this only breaks on a particular distro/release"** → container integration.
  Expensive, so reserve it for things a fixture genuinely cannot answer: whether
  apt accepts a file, whether a package resolves, whether two releases differ.
- **"this Python script mishandles a response"** → pytest, with the I/O boundaries
  injected so no network or device is needed.

## Rules that came from real failures

Each of these is here because ignoring it produced a green test over a broken
thing.

**Assert non-emptiness before asserting equality.** A check like

```yaml
- _extracted | difference(_expected) | length == 0
```

passes on an empty list. A regex that silently matches nothing then reports
itself as a perfect result. Pair every extraction with `| length > 0`, and print
the extracted values in `success_msg` so a vacuous pass is visible rather than
hidden behind "All assertions passed".

**Run it twice.** The second run against unchanged state is what catches
non-idempotence, and it has caught two real bugs here: a module that refetched a
key through a caching proxy and rewrote it on alternate runs, and a
create-before-delete ordering that broke apt in the window between the two tasks.
A single green run proves much less than it looks like it does.

**Seed realistic fixtures, not placeholders.** Seeding `# stale` proves a file
gets removed; it does not prove the situation that made removal necessary. Five
roles' worth of tests passed while a real ordering bug survived, because the
placeholder never actually conflicted with anything. Seed what the host really
has — a genuine source line, the real published file, the actual key path.

**Prove the defect before fixing it.** If a test cannot reproduce the problem, it
cannot prove the fix either. `tests/apt-sources/repro.yml` is the worked example.
Note the trap: a control that runs the *unmodified role* stops being runnable the
moment that role is fixed. Prefer controls that construct the broken condition
directly and therefore survive the fix.

**Test what the code promises, not more.** An assertion broader than the role's
contract fails on hosts where the role worked correctly. A check that globbed
`shells_fish_release_*.asc` failed on a key for a version the role never managed.
Scope the assertion; report the rest as information.

**A search for secrets needs `ANSIBLE_INJECT_INVOCATION=true`.** Ansible logs a module's
arguments to the host's journal, but ansible-core 2.21 doesn't print them, not even at
`-vvv`. A test that searches a run's output then passes without `no_log`. With the variable
set, the output holds what the journal would get. `roles/pve_cluster_acme/tests/case.yml`
is the example.

## What is durable and what is not

`tests/apt-sources/` is a **permanent** harness: it tests the roles, not any
particular rollout, and it is how those roles get re-checked after an
`ansible-core` bump or an upstream repository change. Keep it.

If you add a container harness for another subject, give it its own directory
alongside `apt-sources/` with its own `README.md` and wrapper script, rather than
extending that one: the containers, the fixtures and the vault stub are all
subject-specific.

## Fixtures and secrets

Test fixtures must not need the vault. `tests/apt-sources/no-vault.sh` returns a
deliberately-wrong password, so anything that genuinely needs a secret fails to
decrypt loudly instead of silently proceeding — and so that a test loop does not
queue hundreds of 1Password prompts. It lives under `apt-sources/` for historical
reasons but serves any test that reads no vaulted variable. Never point a stub at
a play that touches a real host.

**A test that needs no secret still needs that variable.** `ansible.cfg` sets
`vault_password_file = ./scripts/vault-password-op.sh`, and ansible-core reads it
at CLI init on every invocation, not on first decryption — so an invariant check
that opens nothing encrypted still fetches the real vault password: from the login
keychain on the Mac (`scripts/vault-password-to-keychain.sh` keeps a copy there),
else from 1Password, which prompts and *fails outright* if the prompt is dismissed.
`ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh`
is what makes "contacts nothing, needs no secret" actually true at the command
line.

The other half is `-i localhost,`. Ansible loads `group_vars/` from the inventory's
directory and the playbook's directory; a playbook in `tests/` given a comma
inventory sees neither, so `ansible/group_vars/all/vault.yaml` is never opened. Point
the same playbook at `inventory.ini` and it is back to needing a real password.
`tests/test-media-data-disks.yml` pulls in the real `group_vars`/`host_vars` files it
checks with `include_vars` instead — and namespaces `group_vars/all` under a name,
so that nothing else in it reaches the later tasks.
