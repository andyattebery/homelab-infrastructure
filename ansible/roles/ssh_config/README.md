# ssh_config

Writes one ssh config file from a template. If ssh can't read the new file, or it would be empty, the old one stays.

## Status: Production

## Inputs

Required:
- `ssh_config_src`. The template, a path below the folder of the playbook.
- `ssh_config_path`. Where the file goes. A `~` is the home of the user the task runs as. The role refuses a link: Ansible empties a link's place before it lets ssh
  read the new file, so the old one would be gone. If the folder isn't there, the role makes it. With `become` that folder is root's, and the user's ssh then can't
  store host keys in it, so let an earlier task make a user's `~/.ssh`.

Neither has a default, and without one of them the role stops. A path that is guessed or wrong would replace the ssh config that a machine is using.

Optional:
- `ssh_config_owner`, by default the user the task runs as, or the owner of the file that is there. ssh refuses its config if it belongs neither to root nor to the user
  ssh runs as. So a file that root's ssh reads too, for example through a mount in a container, has to be root's.

The mode is `0644`.

## Example

From `playbook-macbook-pro-01.yaml`:

```yaml
- name: Configure ssh_config
  ansible.builtin.import_role:
    name: ssh_config
  vars:
    ssh_config_src: files/ssh/homelab_config.j2
    ssh_config_path: ~/.ssh/conf.d/homelab_config
```

## Traps

- **ssh takes the first value it finds for each setting.** So a host's own value has to stand above the one for all hosts. The order counts across files too: what stands
  before an `Include` line wins over the included file.
- **`Host` compares the name as it was typed, `Match host` the address after `HostName`.** A `Host web` line does nothing for `ssh web.example.com`.
  `Match host web.*` works for both, if a `HostName` line above it adds the domain.
- **`Host * !*.*` is every name without a dot.** Without `!*.*`, a full name would get the domain a second time from `HostName %h.example.com`. An IPv6 address has no dot
  either, so `!*:*` has to keep the domain off it.
- **No second file in a folder that ssh includes with `*`,** such as `~/.ssh/conf.d/`, not even a backup copy: ssh reads that too.
- **Never run the role on a real machine to test it.** `tests/ssh-config/run.sh` runs it in a Docker container, with the Mac's and claude-01's template and made-up
  values.
