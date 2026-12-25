# default_locale

Sets a machine's default locale, so that it stays after a restart and after an upgrade of systemd or of the package `locales`.

## Status: Production

## What it does

1. **Makes sure that the system has the locale.** On Debian, Ubuntu and Arch Linux it generates the locale if it is missing, and keeps it on
   the list in `/etc/locale.gen`. Debian and Ubuntu get the package `locales` first. Elsewhere, as on Fedora Atomic, the system has to
   bring it.
2. **Checks that.** If the system doesn't have the locale, the role stops here, and the default stays as it was.
3. **Makes it the default:** `/etc/locale.conf`, one line. On Debian and Ubuntu, `/etc/default/locale` becomes a link to it.

## Inputs

### Required

- **`locale`**: the default locale, by its full name, such as `en_US.UTF-8`. In this repo `group_vars/all` sets it for every host. Without it
  the role fails before it changes anything about the locale.

### Optional

- **`default_locale_lang`**: the locale that this role sets. Default `{{ locale }}`. It has to be a UTF-8 one that the system knows. Anything
  else stops the role before it changes the default.

## Example

From `configure_server`:

```yaml
- name: Set the default locale
  ansible.builtin.include_role:
    name: default_locale
```

## Where it runs

- `configure_server` includes it.
- `playbook-default-locale.yaml` runs it alone, on every Ansible host at once, the PiKVMs between `rw` and `ro`. A change then reaches the
  hosts without each host's other pending changes.
- Some playbooks for hosts that don't run `configure_server` import it themselves. A host whose playbook does neither gets its locale from
  `playbook-default-locale.yaml` alone.

## Traps

- **On newer releases, `/etc/default/locale` isn't where the setting lives.** Since Debian 13 and Ubuntu 24.04, every restart makes it a link
  to `/etc/locale.conf`, whatever was there before (`L+` in `/usr/lib/tmpfiles.d/debian.conf`). An upgrade of systemd does the same. On older
  releases the role makes the link itself, and their own tools read and write through it.
- **The role owns `/etc/locale.conf`.** It removes every other line there, `LC_*` settings too.
- **Logins get a new default at once, services only after the next restart.** systemd reads the file when it starts and when it reloads. The
  role doesn't make it reload, on purpose: that can take the GPU away from running containers ([NVIDIA's
  documentation](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/1.20.1/troubleshooting.html), "Containers losing access to
  GPUs").
- **The list in `/etc/locale.gen` counts even where the locale is there.** An upgrade of the package `locales` deletes the generated locales
  and generates only the listed ones. `community.general.locale_gen` doesn't look at the list if the system has the locale.
- **"Generate the locale" has to come before the task for the list.** If the list has the locale but the system doesn't, `locale_gen` adds a
  second line.
- **The check sets `LC_ALL` with the command `env`, not with `environment:`.** With that, Ansible replaces a locale that it can't load by
  `C.UTF-8`, and the check would always pass.
- **On Fedora Atomic the locale has to be in the image.** A package could only be layered on it, with a restart, so the role installs nothing
  there.

## Test

`tests/default-locale/run.sh` runs the role through restarts in containers of every system named above.
