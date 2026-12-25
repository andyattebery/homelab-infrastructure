# configure_server

A host's baseline: who may log in over ssh, base packages, locale and timezone, and the roles that
nearly every host needs.

## Status: Production

## What it does

- Runs `ssh_authorized_keys` for `ansible_user`: the keys on one list may log in, the keys on a second list are taken off
- Lets sudo keep the forwarded SSH agent (`SSH_AUTH_SOCK`)
- Installs curl, git, gpg, mosh, tmux, tzdata and vim
- Sets the default locale, with `default_locale`, and the timezone
- Turns off Ubuntu's ads, with `ubuntu_disable_ads`
- Runs `geerlingguy.security`, `fish_install`, `configure_dotfiles`, `beszel_agent`, `topgrade`,
  `prometheus.prometheus.node_exporter` and `textfile_collector_apt_updates`

A host with `rpm-ostree` (Fedora Atomic) gets less: the keys, the sudo setting, the default locale,
the timezone, `geerlingguy.security`, `fish_install` and `configure_dotfiles`.

## Inputs

### Required, from `group_vars/all` (no defaults in the role)

- **`ssh_authorized_keys_present`**: the public keys that may log in as `ansible_user`, which
  `ssh_authorized_keys` requires. Without it the role fails at its first task. Its README has the rest:
  the removal list, and why taking a key off this list doesn't remove it from a host.
- **`ansible_user`**: the account the keys are for.
- **`locale`**, for example `en_US.UTF-8`, and **`timezone`**, for example `Etc/UTC`.

### Optional

- **`configure_server_node_exporter`**: `false` leaves out node_exporter and the apt-updates
  collector. Default `true`.

The roles it runs have inputs of their own, in their READMEs.

## Example

From `group_vars/all/vars.yaml`, shortened. With these in place a playbook needs only
`- role: configure_server`.

```yaml
ssh_authorized_keys_present:
  - "{{ blink_ssh_public_key }}"
  - "{{ macbook_pro_01_ssh_public_key }}"
ssh_authorized_keys_absent:
  - ssh-ed25519 AAAA…
```
