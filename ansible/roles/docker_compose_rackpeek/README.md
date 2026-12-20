# docker_compose_rackpeek

Deploys [RackPeek](https://github.com/Timmoth/RackPeek), an inventory of hardware, systems and services, behind the host's Traefik. Beside
it runs `rackpeek-sync`, a small job that reads what changes often from the systems that already know it.

## Status: Production

## Required inputs

None has a default. The role's first task checks them before anything is written, and prints no values.

| Variable | What it is | If it is wrong |
| --- | --- | --- |
| `rackpeek_api_key` | 32 or more letters and digits. It opens RackPeek's API and its MCP server, deleting included. The job uses it too. | Fails the check. After a change, every MCP client needs the new one. |
| `rackpeek_sync_dsm_url` | The manager API of [DSM](https://github.com/andyattebery/dashboard-services-manager), such as `http://dsm:8080`, with no slash at the end. The job calls it from its container, on the `traefik` network. | The run fails and names DSM. |
| `rackpeek_sync_prometheus_url` | A Prometheus that scrapes node_exporter and [prometheus-pve-exporter](https://github.com/prometheus-pve/prometheus-pve-exporter), written the same way. | The run fails and names Prometheus. |

`domain_name` comes from `group_vars/all`. The job looks up each machine's address as `<host>.<domain_name>`.

## Optional inputs

| Variable | Default | What it is | If it is wrong |
| --- | --- | --- | --- |
| `rackpeek_sync_healthchecks_url` | empty: no pings | The ping URL of a [Healthchecks](https://healthchecks.io) check, called after each pass in which nothing failed, so once an hour. Without it, nothing tells you when the job stops. | The run fails and names Healthchecks. |
| `rackpeek_image_tag` | `latest`, the newest stable release | A tag of `aptacode/rackpeek`, such as `v2.3.0`. | The pull fails. |
| `rackpeek_sync_image_tag` | `3-alpine` | A tag of `python`. The job needs Python and nothing else. | The pull fails. |
| `rackpeek_uid`, `rackpeek_gid` | `1654`, the image's own user | Who owns RackPeek's data directory. | RackPeek can't write its data and never answers, so the run fails at "Wait until RackPeek answers". |

## Example

```yaml
- role: docker_compose_rackpeek
  vars:
    rackpeek_sync_dsm_url: http://dsm:8080
    rackpeek_sync_prometheus_url: http://prometheus:9090
    rackpeek_sync_healthchecks_url: "https://healthchecks.{{ domain_name }}/ping/{{ rackpeek_check_uuid }}"
  tags: rackpeek
```

## Where each fact comes from

| Fact | Source |
| --- | --- |
| Web apps, and which machine each runs on | DSM, hourly |
| Proxmox guests: size, node, new and deleted ones | Prometheus, hourly |
| OS, cores and RAM of each machine with a node_exporter | Prometheus, hourly |
| Addresses | DNS, hourly |
| Everything else: hardware, switches, cabling, purposes, notes, tags, services without a web page | entered in RackPeek, in its web UI, through its API, or over MCP at `/mcp` |

- **The job sends only its own facts.** What else is in an entry stays. A size, OS, address or app that someone changes in RackPeek is
  back within the hour.
- **It deletes apps and guests only,** once their source hasn't listed them for 7 days, with the notes on them. A guest with a node_exporter
  takes a week longer, because Prometheus lists it as a host that long. It never deletes a machine. If a source doesn't answer, or answers
  with nothing, nothing from it counts as gone.
- **Guests run on two things,** the Proxmox system and the server. RackPeek 2.3's Hardware page looks one level down, and would otherwise show
  a server without its guests and their apps.

## The `host` label

A system's `host` label is its name in DNS and in Prometheus. The job sets it on every system it adds. **A system entered by hand needs one
too,** or it gets no address, and a monitored machine gets a second entry.
- It needn't be the entry's name. A BMC can be called `server-bmc` and have the label `host: ipmi.server`.
- Hardware has the plain hostname, so systems on it are called something else: `-pve` for a Proxmox node and `-os` for the rest.

## Names

- **Entries can be renamed.** The job knows them by an id, not by their name.
- **Guests can be rebuilt and renamed.** The entry, with its notes, goes to the guest that has its `host` label as a name, whatever its VM number.
  If there is none, it stays with the VM it had.
- **An app named like a machine gets " web"** (`PiKVM web`), and an app that runs on two hosts gets the host (`Traefik (server-1)`).
- **An app is known by its URL.** One that moves to another host stays the same entry. One with a new URL is a new entry.

## Entering things by hand

- **Give an entry a name nothing else has.** RackPeek compares names without case. An import that names an existing entry but has another
  kind replaces it, notes and cabling included. An app that a machine replaces this way is back after the job's next pass, as `PiKVM web`.
- **An import refused with "Missing 'resources' section."** usually has a misspelled field. `docker logs rackpeek` names it. Import as YAML: a
  JSON import drops unknown fields without a word.
- **Check links and cables yourself.** RackPeek accepts a `runsOn` or a port that doesn't exist.
- **Don't use `rpk` inside the container.** The running server doesn't see its changes, and overwrites them at its next save
  ([#357](https://github.com/Timmoth/RackPeek/issues/357)).

## Reading it over MCP

- **`list_resources` fails in Claude Code** (RackPeek 2.3.0): "Structured content does not match the tool's output schema". The tool's schema
  requires an `ip` in every row, and its answer leaves the field out where there is none, which includes all hardware. A client that checks
  answers against the schema refuses them. `search_resources`, `get_resource`, `get_tree` and `list_connections` work, and so do the tools that
  edit entries. The cause is the C# MCP library RackPeek uses ([csharp-sdk#1915](https://github.com/modelcontextprotocol/csharp-sdk/issues/1915)),
  and RackPeek v2.4.0 has the fix ([#360](https://github.com/Timmoth/RackPeek/issues/360)).
- **`get_tree` starts from hardware.** A system that runs on none, such as a rented server, isn't in it. `search_resources` finds it.

## The job

It waits an hour before its first pass, so that a crashing one is retried hourly. A run of the role makes a pass at the end and prints the
report.
- **A pass right now:** `docker exec rackpeek-sync python /sync/rackpeek_sync.py --once`
- **What it did:** `docker logs rackpeek-sync`, one line per pass.
- **`without_hardware`** in the report names monitored machines that run on nothing yet: their hardware still has to be entered.

## No login

RackPeek has none ([#356](https://github.com/Timmoth/RackPeek/issues/356)). Whoever reaches the page can edit and delete. Only the API and the
MCP server ask for the key.

## Updates

Both images float, and `dcup` or a run of the role brings the newest. RackPeek migrates its data as it starts and keeps a `.bak` beside it. An
older version can't read the newer data, so going back means restoring that file.

## `.env` names this role claims

`RACKPEEK_API_KEY` and `RACKPEEK_SYNC_HEALTHCHECKS_URL`.

## Tests

- `tests/test_rackpeek_sync.py`: the job's logic, with every system faked.
- `tests/test.yml`: the role and the job for real, on this machine's Docker daemon, with one stand-in container for DSM, Prometheus, DNS and
  Healthchecks.

`ansible/tests/README.md` has both commands.

## Not done here

- **No backup.** The caller has to cover `rackpeek/` in the Docker data directory.
- **No Git sync.** RackPeek's own commits only when asked, and takes its whole data directory, session keys included.
- **Switches and cabling aren't read from anywhere.**
