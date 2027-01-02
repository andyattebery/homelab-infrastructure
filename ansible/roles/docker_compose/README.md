# docker_compose

Deploys one Docker Compose stack: renders the compose file, merges the host's shared
`.env`, copies config files and directories, then optionally pulls and brings it up. With
`docker_compose_state: absent` it takes the stack off the host instead (*Removing a stack*).

Almost every other `docker_compose_*` role wraps this one via `include_role`. It does not
manage the Docker daemon, users, or networks — the caller's compose file does that.

## Status: Production

## Required input

| Name | Notes |
| --- | --- |
| `docker_compose_src_file_path` | Path to the compose file, relative to the playbook directory. **Always rendered through `ansible.builtin.template`**, so it renders Jinja whether or not it is named `.j2`. |

## Required globals

From `group_vars/all/vars.yaml`: `timezone`, `domain_name`, `lang_two_letter`,
`language_region_with_underscore`. All four are written into every stack's `.env`.

Optional: `tailscale_tailnet` — when defined it is added as `TAILSCALE_TAILNET`.

## Variables

| Name | Default | Notes |
| --- | --- | --- |
| `docker_compose_state` | `present` | `absent` removes the stack instead of deploying it; see *Removing a stack*. Any other value fails the role's first task. |
| `docker_compose_dst_directory_path` | `/opt/docker-compose` | Where compose files and `.env` are written. Also `set_fact`-ed — see Facts. |
| `docker_compose_dst_data_directory_path` | = `dst_directory_path` | Where config files/dirs and container data live. Exposed to compose as `DOCKER_DATA_DIRECTORY`. Set this per host when data belongs on a different filesystem from the compose files. |
| `docker_compose_dst_file_name` | source basename | **`.j2` is not stripped.** A `.j2` source deploys a `.j2` destination, which `files/dc` then cannot see because it globs `docker-compose*.y*ml`. Set explicitly for any `.j2` source. |
| `docker_compose_uid` / `_gid` | `ansible_non_become_user_id` / `_gid` | Owner of everything written. When those facts are missing the role includes `ansible_non_become_user_facts` to gather them. |
| `docker_compose_should_pull` | `true` | Pulls one service at a time, from `config --services`, to avoid the TLS handshake timeouts a parallel `compose pull` causes on a large stack. Scoped by `--file` to this role's own compose file. Set `false` for stacks whose services are `build:`-only. |
| `docker_compose_should_run_up` | `true` | |
| `docker_compose_should_prune` | `false` | `docker system prune --all --force` after `up`. |
| `docker_compose_copy_scripts` | `true` | Installs the `dc` and `dcup` helpers into `/usr/local/bin`. |
| `docker_compose_up_command` | `<base> up --detach` | Override to add `--build` or `--wait`. Never `--remove-orphans`: with this role's single `--file` it would remove every other stack's containers. The task counts as a change when Compose creates, recreates, starts or removes a container, not when it only waited for one. |
| `docker_compose_envs` | `{}` | Merged over `docker_compose_default_envs` into the shared `.env`. Give each value as it should arrive in the container, without quotes or `$$` of your own: the role quotes what needs it (*The shared `.env`*). |
| `docker_compose_src_config_files` | `[]` | Per file, via `ansible.builtin.template` — **renders Jinja**. Keys: `src_file_path`, `dst_relative_file_path`; optional `mode`, `force`, `service_name_to_restart`, `run_command`, `command_arguments`, `changed_when`. `service_name_to_restart` is the container's exact name (`container_name`), not the service's: when the file changed, that container is restarted if it is running, and nothing happens if there is none. `force` (default `true`): `false` creates the file once and then leaves it alone, for a file the app writes to itself. Without it such a file changes back and forth on every run. |
| `docker_compose_src_config_dirs` | `[]` | Recursive, via `ansible.builtin.copy` — **does not render Jinja**. Use for source trees that must land verbatim. Keys: `src_dir_path`, `dst_relative_dir_path`; optional `mode`, `directory_mode`, `service_name_to_restart`. |
| `docker_compose_data_dirs` | `[]` | Directories created, in list order, before `up` under `docker_compose_dst_data_directory_path` — bind-mount sources, and any parent whose owner/mode must differ (e.g. a root-only `0700` parent that keeps a host user sharing the container's uid out). Keys: `dst_relative_dir_path`; optional `owner` (default `docker_compose_uid`), `group` (default `docker_compose_gid`), `mode` (default `0755`). Exists because Docker creates a missing bind-mount source as **root**, which an image running as some other non-root uid cannot write. **Not recursive** — only the directory itself is chowned/chmodded; existing contents are untouched. A wrong `owner` shows up as the container failing to write its first file. |
| `docker_compose_docker_gid` | discovered | From `getent group docker`; the role asserts the group exists before continuing. |
| `docker_compose_render_gid` | discovered | From `getent group render`, exposed as `RENDER_GID`. **No assert** — `render` only exists on hosts with a DRM device, so it falls back to an empty string. A compose file that does `group_add: ["${RENDER_GID}"]` on a host without the group gets an empty entry and fails at `up`; only reference it where a GPU is present. |

`vars/main.yaml` derives `docker_compose_src_file_name`, `docker_compose_dst_file_path`,
`docker_compose_dst_env_path` and `docker_compose_base_command`. Those are internal — they
sit at a higher precedence than role defaults and are not meant as caller overrides.

## Example

```yaml
- name: Deploy searxng
  vars:
    docker_compose_src_file_path: files/docker-compose-searxng.yml
    docker_compose_envs:
      SEARXNG_DOMAIN_NAME: "searxng.{{ domain_name }}"
    docker_compose_src_config_files:
      - src_file_path: templates/settings.yml.j2
        dst_relative_file_path: searxng/settings.yml
        service_name_to_restart: searxng
  ansible.builtin.include_role:
    name: docker_compose
```

## Facts this role sets

| Fact | Set in | Consequence |
| --- | --- | --- |
| `docker_compose_docker_gid` | `tasks/main.yaml` | Looked up once per host per play. |
| `docker_compose_render_gid` | `tasks/main.yaml` | Looked up once per host per play; empty string when the group does not exist. |
| `docker_compose_dst_directory_path` | `tasks/main.yaml` | Set to itself, which pins it as a **fact** for the rest of the play — above host_vars and play vars. Only role params (`vars:` on the `roles:` entry or `include_role`) and extra vars can override it after that. |
| `docker_compose_existing_envs` | `tasks/copy_env.yaml` | The `.env` as read from disk before merging. |
| `ansible_non_become_user_*` | indirectly | Via `ansible_non_become_user_facts`, when uid/gid are not already resolvable. |

## The shared `.env`

There is **one** `.env` per host, at `<dst_directory_path>/.env`, shared by every compose
file in that directory. `tasks/copy_env.yaml` reads it, merges the new values over it, and
rewrites it.

Two consequences worth knowing before adding variables:

- Env names are a **host-global namespace**. Two roles using the same name on one host must
  agree on its value, because whichever runs last wins for every stack on that host.
- Values **accumulate**. A variable a role stops setting is not removed from `.env`; it
  persists until the file is deleted.

A value is written as it is, unless Compose would change it: one with a `$`, a `#` after a space, spaces at its ends, a quote at
its start or a line break inside. `templates/env.j2` puts such a value in double quotes, with `\` before each `"`, `\` and `$`, and the
container gets it unchanged. What follows:

- A variable inside a value isn't replaced: `a$b` arrives as `a$b`. Put the value together in Ansible.
- A line break at the very end is dropped. Control characters other than tabs and line breaks don't arrive.
- A program that reads the `.env` itself, not through Compose, sees the quotes. Plain letters and digits never get any.

Names that the run doesn't set keep their text as it stands, whoever wrote it. An open `${` in such a line makes Compose refuse the
whole file, and with it every stack of the host. Comments in the file aren't kept.

## Removing a stack

`docker_compose_state: absent` runs `tasks/remove.yaml` and nothing else: no facts, no `.env`,
no pull or `up`. It works from the **deployed** compose file (`docker_compose_dst_file_path`):

1. `<base> config --services` names the file's services, and `<base> ps --all --quiet
   <services>` lists their containers, stopped ones included.
   - By name, because every compose file in the directory belongs to one Compose project, named
     after the directory.
   - Without names, `ps` also lists the other stacks' containers, as orphans of this file.
     Compose v5.5.0 does that by default, and this role's own test caught it.
2. If it lists any, `<base> rm --stop --force <services>` stops and removes them. `rm`, not
   `down`: `down` also removes the project's default network, which the other stacks are
   attached to.
3. `ps` runs again and must list nothing, or the role fails.
4. The compose file is deleted, so `dc` and `dcup` no longer bring the stack up.

A missing compose file means there is nothing to remove: the role changes nothing and doesn't
fail.

Left in place: the shared `.env` (its names are host-global, and another stack may use one),
config files, data directories, images and volumes. Deploying again with `present` picks the data
back up.

To retire a stack, set `docker_compose_state: absent` on its playbook entry and run the play
(the entry's tag is enough). Only then delete the entry. Deleting it first leaves the stack
running, and `dcup` keeps restarting it, because it brings up every `docker-compose*.y*ml` in
the directory.

`tests/test.yml` checks this on real containers, and also what `up` reports as a change, `force: false`, the values that reach a
container through the `.env`, and which container a changed config file restarts. So it needs a running Docker daemon.

## Alternate entrypoint

`tasks/upgrade.yaml` — pull, up, prune, without re-rendering the compose file or config.
Useful for a scheduled image refresh.
