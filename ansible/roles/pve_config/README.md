# pve_config

Leaves Proxmox VE with one apt repository of its own, the one that needs no subscription, in
`/etc/apt/sources.list.d/proxmox.sources`. The Ceph repository belongs to `pve_node_ceph`.

## Status: Production

## Inputs

### `pve_config_remove_files`

Default: the names under which Proxmox VE's installers and older versions of this role left the enterprise repository, which
needs a subscription, and the no-subscription one. The list is in `defaults/main.yaml`.

The files in this list are removed from `/etc/apt/sources.list.d/` on every run. With a name missing, that file stays, and apt
complains on every update (see Traps). A name of another repository's file removes that repository.

## Example

From `playbook-prod-proxmox-cluster.yaml`:

```yaml
    - name: Configure PVE apt sources
      ansible.builtin.import_role:
        name: pve_config
```

It comes before every role that installs a package, because those need working sources. When it changes a source it updates the
apt cache at once, not at the end of the play.

## Traps

- **One repository in two files is trouble.**
  - apt warns `Target Packages … is configured multiple times` on every update.
  - Where both files set `Signed-By` to different values, apt refuses all its sources, Debian's included:
    `Conflicting values set for option Signed-By`.
  - So the old files go before the new one is written.
- **Without a subscription, the enterprise repository answers 401,** and `apt update` fails.
- **The installer's `ceph.sources` points at the enterprise repository too.** This role removes `ceph.sources` and `ceph.list` only
  while they point there. `pve_node_ceph` writes the no-subscription one later in the play, and this role leaves that alone.
- **The suite is the release the host runs** (`ansible_facts['distribution_release']`). After a release upgrade, the next run moves
  the repository along.

## Tests

`tests/apt-sources/verify-proxmox.yml` runs the role in a Debian 13 container, after leaving there what the installers and older
versions of the role leave:

```
cd ansible
tests/apt-sources/run.sh setup.yml verify-proxmox.yml
```
