# docker_compose_syncthing

Deploys [Syncthing](https://syncthing.net), which keeps folders the same on several machines, from LinuxServer's image. It runs behind the
host's Traefik or without it, as the deploy user or as another account.

The role deploys Syncthing and stops there. Which machines it pairs with and which folders it syncs are Syncthing's own settings, made on its web
page or through its API.

## Status: Production

## Required inputs

| Variable | What it is | If it is wrong |
| --- | --- | --- |
| `syncthing_volumes` | What it may sync: a list of `{source, target}`, the folder on the host and its path in the container. Folder paths in Syncthing's settings are the container's. | Empty, or a path that isn't absolute, fails the role's first task. A source that doesn't exist is created by Docker, as root, and Syncthing can't write to it. |

## Optional inputs

| Variable | Default | If it is wrong |
| --- | --- | --- |
| `syncthing_config_directory` | `<data_dir>/syncthing/config` | Syncthing's own folder: its settings, its index, and the key that is its device ID. The role creates it, `0700`. **With an empty folder it starts as a new device** with no folders, and the other machines don't know it. That is also what happens when the filesystem it is on isn't mounted. |
| `syncthing_uid`, `syncthing_gid` | empty: the deploy user | The account it runs as, by number. It owns whatever arrives from the other machines, so it has to be the one that works with those files. Set both or neither, or the first task fails. |
| `syncthing_hostname` | `inventory_hostname` | The name it gives other machines the first time they meet. Changing it later recreates the container and renames nothing. |
| `syncthing_traefik` | `true` | `true` needs the host's `traefik` network, and the page is `https://syncthing.<domain_name>`. `false` leaves the page reachable from the host only, on the container's address. |
| `syncthing_image_tag` | `latest`: the newest stable release | A tag that doesn't exist fails the pull. See "Updates" before going back to an older one. |

## Required globals

Inherited from `docker_compose`: `timezone`, `domain_name`, `lang_two_letter`, `language_region_with_underscore`, and
`docker_compose_dst_data_directory_path` for the default config folder.

## Examples

Behind Traefik, as the deploy user:

```yaml
- role: docker_compose_syncthing
  vars:
    syncthing_config_directory: /srv/syncthing/config
    syncthing_volumes:
      - {source: /srv/syncthing/data, target: /data}
  tags: syncthing
```

For one account's folders, at the same paths in the container as on the host, on a host without Traefik:

```yaml
- name: Run Syncthing for someone
  ansible.builtin.import_role:
    name: docker_compose_syncthing
  vars:
    syncthing_uid: "1001"
    syncthing_gid: "1001"
    syncthing_volumes:
      - {source: /home/someone/notes, target: /home/someone/notes}
    syncthing_traefik: false
```

## The page has no password until you set one

Syncthing listens on every address in the container, and LinuxServer's README asks for a password. Set it on the page, under Actions, Settings.
Whoever reaches a page without one can add their own machine and take a copy of everything.

## Pairing from a container

- **Other machines aren't found by themselves on the LAN.** Syncthing looks for them with broadcasts, which don't get out of Docker's network. Give
  each device an address, `tcp://<host>:22000`, next to `dynamic`.
- **Set a folder up through the API** (`/rest/config/folders`), which fills in what you leave out with Syncthing's defaults. `syncthing cli config
  folders add-json` fills it with zeros instead. `maxConflicts` is then 0, and Syncthing deletes the older version of a file that two machines
  changed, where it would otherwise keep it as a copy.
- **The command line in the container needs its folder named:** `docker exec syncthing syncthing cli --home=/config show connections`.

## Never recreate a missing `.stfolder`

Syncthing puts `.stfolder` in every folder it syncs. When it is gone, Syncthing stops that folder, because the disk may just not be mounted. Put an
empty `.stfolder` back in an emptied folder, and Syncthing takes everything that is missing for deleted, on every machine.

## Updates

`dcup`, or a run of the role, brings the newest image. Syncthing converts its settings and its index when a release changes their format, and keeps
the old settings as `config.xml.v<number>`. An older Syncthing refuses newer settings, so going back over such a release means that file, and
deleting `index-v2` in the config folder: it is rebuilt from the files.

## `.env` names this role claims

None. The compose file uses `docker_compose`'s own `PUID`, `PGID` and `TZ`.

## Tests

`tests/test.yml` runs the role against a scratch directory and renders both forms. It needs the docker CLI, but no daemon.
`ansible/tests/README.md` has the command.

## Not done here

- **No backup.** The caller has to cover `syncthing_config_directory` and what it syncs. Syncing isn't one: a deletion is synced too.
- **No devices and no folders.** See above.
