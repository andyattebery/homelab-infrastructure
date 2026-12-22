# pbs_exporter

Installs [natrontech/pbs-exporter](https://github.com/natrontech/pbs-exporter) from its GitHub release and runs it as a systemd
service, exporting datastore, snapshot and node metrics of a Proxmox Backup Server for Prometheus. It runs on the PBS server itself,
and makes its own PBS user and API token there.

## Status: Production

## Inputs

Required: none. All have defaults.

- **`pbs_exporter_username`** (default `pbs_exporter`): the system user the exporter runs as. It can read the token file through its
  group.
- **`pbs_exporter_bin_path`** (default `/usr/local/bin/pbs_exporter`): where the program is installed, and what the unit runs.
- **`pbs_exporter_env_path`** (default `/etc/pbs_exporter.env`): the exporter's settings. It holds the token's path, not the token.
- **`pbs_exporter_listen_address`** (default `:10019`, on all interfaces). With another port, Prometheus scrapes one that nothing
  listens on.
- **`pbs_exporter_endpoint`** (default `https://localhost:8007`): the PBS API. With a wrong one the exporter still starts (see Traps).
- **`pbs_exporter_insecure`** (default `true`): don't check the API's certificate. With `false`, the certificate must name the host in
  `_endpoint` and be trusted by the host, or every scrape fails.
- **`pbs_exporter_pbs_username`** (default `monitoring@pbs`): the PBS user the role creates, without a password.
- **`pbs_exporter_api_token_name`** (default `exporter`): that user's token. To change it, delete the secret file as well: while that is
  there, the role makes no token under the new name.
- **`pbs_exporter_api_token_path`** (default `/etc/pbs_exporter/api_token.secret`): where the token's secret is kept.
- **`pbs_exporter_acl_path`** (default `/`) and **`pbs_exporter_acl_role`** (default `Audit`): what the user and the token may read. With a
  narrower path or role, the metrics outside it are missing.

## Example

From `playbook-backup-01.yaml`:

```yaml
    - name: Configure pbs_exporter
      ansible.builtin.import_role:
        name: pbs_exporter
```

## What it does

1. Installs or updates the program (`github_release_install`). A new one restarts the service, from the playbook and from the on-host
   updater.
2. Creates the system user.
3. Creates the PBS user, its token and their rights with `proxmox-backup-manager`, so it needs root on the PBS server.
4. Writes the settings and the unit, and starts it.

## Traps

- **The token's secret never leaves the server.** PBS shows it once, when it makes the token, and the role writes it straight to the
  secret file. It is in no vault.
- **A lost secret file replaces the token.** PBS can't show an existing secret again, so the role deletes the token and makes a new one.
- **The user and the token both need the role.** A token can do what both its own rights and its user's allow, and a new token has none.
- **Without the secret file the exporter exits at start.** It reads the file once, when it starts.
- **A wrong endpoint, or a login PBS refuses, shows only in the metrics.** The exporter contacts PBS on each scrape, not at start. If that
  fails, it logs the error and answers with `pbs_up 0` (v0.11.0: `main.go`, `Collect`). The scrape itself works, so Prometheus's own `up`
  stays 1. An alert on this has to use `pbs_up`.

## Tests

`tests/service-roles/` runs the role in a container, from an older release to the newest and once more. It leaves out
`tasks/bootstrap.yaml`, which needs a PBS server: a full run of the playbook is the test for that.
