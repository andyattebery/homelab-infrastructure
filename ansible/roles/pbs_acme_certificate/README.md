# pbs_acme_certificate

Gives a Proxmox Backup Server its Let's Encrypt certificate: the ACME account, the DNS plugin that answers Let's Encrypt's check
through Cloudflare, the server's domain, and the first order. PBS renews the certificate by itself from then on.

A server that only has a tailnet name gets its certificate from `pbs_tailscale_certificate`.

## Status: Production

## Inputs

### Required, from `group_vars` (no defaults in the role)

- **`pbs_api_token_name`**, **`pbs_api_token_value`**: an API token, as `<user>@<realm>!<name>`, and its secret. It needs `Sys.Modify`
  on `/system`. With a wrong one the first task fails with PBS's own message.
- **`cloudflare_api_token`**: a token that may edit the domain's DNS records. PBS doesn't check it. With a wrong one, the next order
  or renewal fails.
- **`cloudflare_account_id`**: the Cloudflare account the domain is in. With a wrong one the plugin doesn't find the domain, and the
  same happens.
- **`pve_acme_contact_email`**: the address of the Let's Encrypt account. Read only while PBS has no account called `default`.
- **`domain_name`**: the certificate is for `<hostname>.<domain_name>`. Read only while the server has no domain.

### Optional

- **`pbs_api_base_url`** (default `https://localhost:8007/api2/json`): where the role reaches PBS. The tests point it at a stand-in.
- **`pbs_api_headers`** (default: the login with the API token above).

## Example

From `playbook-backup-01.yaml`:

```yaml
    - name: Configure pbs_acme_certificate
      ansible.builtin.import_role:
        name: pbs_acme_certificate
```

## A changed token

Every run compares what the plugin holds with `cloudflare_account_id` and `cloudflare_api_token`, and writes them when they differ.

## Traps

- **The plugin is called `cloudflare`,** and the server's domain asks for it by that name. A Cloudflare plugin with another name is
  left alone.
- **The plugin's text is replaced as a whole.** A line added to it in the web UI is gone after the next run.
- **Only the first domain is the role's,** and only while there is none. Others, added in the web UI, stay.
- **No task prints what it did.** Every call has `no_log`, through `apply` in `tasks/main.yaml`, because Ansible would log the PBS API
  token to the host's journal with each one. A failed run prints PBS's own message in "Say what failed, without the secrets".
- **What a renewal said:** `proxmox-backup-manager task list --all` lists the tasks, and `proxmox-backup-manager task log <UPID>`
  prints one. `proxmox-backup-manager acme cert order`, which renews by hand, prints nothing itself.

## Tests

Seven cases against a stand-in for PBS's API. The command is at the top of `tests/test.yml`.

What they can't show is that the real PBS stores the text as it was given. On a server, a second run that changes nothing does.
