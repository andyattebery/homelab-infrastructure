# default-locale harness

Runs the real `playbook-default-locale.yaml`, and with it the role `default_locale`, on containers of every system that the hosts run. Then it
restarts the containers and looks again. Two more containers run the real `configure_server`. It answers what a fixture test can't: is the
default locale still there after a restart, and after an upgrade of the packages that write it?

## Running it

```
cd ansible
tests/default-locale/run.sh
```

It needs Docker running, `community.docker` (in `requirements.yaml`) and the internet, since one container installs the package `locales`. The
first run also builds ten images, which takes a few minutes. `out/` keeps the output of every run of Ansible, and what each changed.

## The containers

`inventory.yaml` says what each starts with. One that has a host's name starts with the locale files that this host had on 2026-12-25.

| Containers | System | What is special |
| --- | --- | --- |
| media-01, claude-01, turingpi-rk1-01 | Ubuntu 26.04 | a wrong default, none at all, and a file with more lines than one |
| docker-01, turingpi-jetson-01 | Ubuntu 24.04 | a right file that a restart replaces, and a locale that isn't on the list in `/etc/locale.gen` |
| nas-01 | Ubuntu 22.04 | the default is still in `/etc/default/locale` |
| backup-01, vdesktop-01 | Debian 13 | the locale isn't generated on the second |
| pi-camera | Debian 12 | the same as on nas-01, with another locale |
| new-machine | Debian 13 | without the package `locales` |
| htpc-01 | Fedora under Bazzite's name | the image brings the locale |
| pikvm, offsite-pikvm | Arch Linux | as the real PiKVMs, and as a new one |
| without-… (three) | Ubuntu 24.04, 26.04, Debian 13 | never get the role: they have what the role before this one left |
| no-locale | Fedora under Bazzite's name | the image doesn't have the locale |
| baseline-… (two) | Ubuntu 26.04, Fedora under Bazzite's name | run `configure_server` |

## What is real and what isn't

- **Real:** the playbook, the role, `configure_server` and `ssh_authorized_keys`, systemd, the packages, and logins through PAM. A restart is
  `docker restart`: systemd starts again as process 1, with its own rules for what happens at a boot.
- **Less real on Arch Linux:** systemd doesn't start in the emulated containers. After their restart, `systemd-tmpfiles --create --boot` does what a boot does to
  `/etc`, and there are no services to look at.
- **Not a host's system:** pi-camera's Raspberry Pi OS is Debian here, Bazzite is Fedora, and the PiKVMs' Arch Linux ARM is Arch Linux for amd64,
  emulated. pi-camera's and htpc-01's files are guesses, since both were off.
- **Stand-ins:** the PiKVMs' `rw` and `ro` only write down that they were called. `stubs/` has an empty role for each of the others that
  `configure_server` runs.

## The checks

| Check | What it catches |
| --- | --- |
| Without the role, a restart takes the locale away | a test whose restart isn't one |
| The first run changes on each host what it should | a task that does something else than expected, or nothing |
| Every login has the locale, and the files are right | a default that names a locale the system doesn't have, and a list with the locale twice or not at all |
| A run after each step changes nothing | a role and a system that undo each other |
| With the role, every login and service still has the locale after a restart | the fault that the role before this one had |
| After upgrades of `locales` and systemd, all is as it was | a locale that isn't on the list, so that the next upgrade deletes it |
| On a PiKVM, `ro` is called after a failure too | a PiKVM that stays writable |
| Without the locale in Fedora's image, the role stops at its check | a check that always passes |
| `configure_server` sets the default locale on Ubuntu and on Fedora Atomic | a baseline that doesn't call the role |

## Seeing a check fail

Break the role, and the check meant for it has to go red. **Do that in a copy, never in `roles/` itself:** another session could deploy the broken
role from this checkout.

```
cd ansible
C=<dir>; mkdir -p $C/tests && cp -R roles ansible.cfg playbook-default-locale.yaml $C/
cp -R tests/default-locale tests/apt-sources $C/tests/ && ln -s "$PWD/.venv" $C/.venv
# break something in $C
cd $C && tests/default-locale/run.sh
```

| Broken | What goes red |
| --- | --- |
| Any task that changes something taken out | and changes on each host what it should |
| "Make /etc/default/locale a link to it" taken out | Every login has the locale, and the files are right (pi-camera's login has its old one) |
| "Keep the locale on the list …" taken out | After upgrades of locales and systemd, all is as it was (turingpi-jetson-01 has lost the locale) |
| "Keep the locale on the list …" before "Generate the locale" | Every login has the locale, and the files are right (the list has it twice) |
| `environment:` in place of `env` in the check | Without the locale in Fedora's image, the role stops at its check |
| The role writes `/etc/default/locale` in place of `/etc/locale.conf` | With it, every login still has the locale |
| `ro` in the playbook's `block` in place of `always` | `ro` is called after `rw` all the same |
| `default_locale` taken out of `configure_server` | and sets the default locale |

## What it can't show

- **Whether a real host's image or its installer does something to these files.** The hosts' own files are what they had, but the containers are the
  distributions' plain images.
- **The two images that couldn't be had:** Bazzite's and PiKVM's own.
