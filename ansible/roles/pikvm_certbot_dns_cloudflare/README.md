# pikvm_certbot_dns_cloudflare

Gets a Let's Encrypt certificate for a PiKVM's own DNS name, through certbot's Cloudflare DNS plugin, and has kvmd-nginx serve
it. PiKVM's `kvmd-certbot.timer` renews it from then on.

## Status: Production

## Inputs

### Required, from `group_vars/all` (no defaults in the role)

- **`cloudflare_api_token`**: a token that may edit the domain's DNS records. With a wrong one, "Create certificate" fails.
- **`certbot_email`**: the address of the Let's Encrypt account.

### Optional

- **`pikvm_certbot_dns_cloudflare_cert_domain`** (default `<hostname>.<domain_name>`): the name on the certificate. A browser that
  opens the PiKVM under another name warns.
- **`pikvm_certbot_dns_cloudflare_credentials_path`** (default `/var/lib/kvmd/pst/data/certbot/runroot/cloudflare.ini`): where the
  token is kept, in PiKVM's persistent storage. A new path leaves the old file, with its token, behind.

## Example

From `playbook-pikvm.yaml`, between the play's `rw` and `ro`:

```yaml
    - role: pikvm_certbot_dns_cloudflare # Creating cert for local DNS name
      when: inventory_hostname == 'pikvm'
      vars:
        pikvm_certbot_dns_cloudflare_cert_domain: "{{ inventory_hostname }}.{{ domain_name }}"
```

## Traps

- **A new Cloudflare token doesn't reach it.** The role writes the token's file only when there is none ("Create cloudflare
  credentials file"). Once the old token no longer works, every renewal fails, and the certificate expires.
- **The root filesystem has to be writable while the role runs,** because it installs certbot's plugin with pacman. The play's `rw`
  provides that.
- **What a renewal said** is in `journalctl -u kvmd-certbot.service`.
