# pikvm_certbot_dns_cloudflare

Gets a Let's Encrypt certificate for a PiKVM's own DNS name, through certbot's Cloudflare DNS plugin, and has kvmd-nginx serve
it. PiKVM's `kvmd-certbot.timer` renews it from then on.

## Status: Production

## Inputs

### Required, from `group_vars/all` (no defaults in the role)

- **`cloudflare_api_token`**: a token that may edit the domain's DNS records. With a wrong one, a PiKVM
  without a certificate fails at "Create certificate". One that has a certificate notices at its next renewal.
  `kvmd-certbot renew --dry-run` on it tells in about a minute. Over ssh without a terminal, certbot first waits up to eight.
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

## A changed token

Every run compares the file with `cloudflare_api_token`, and writes it when they differ.

## Traps

- **The token goes in on stdin,** through `kvmd-pstrun`, which makes the persistent storage writable for that one command. A command
  line shows in `ps`, and Ansible logs it to the journal. `no_log` keeps stdin out of that log. It hides failures too, so a failed
  run prints the program's own message in "Say what failed, without the secrets".
- **A run can renew the certificate itself.** "Create certificate" does that once it is due. The role then has kvmd-nginx load it.
- **The root filesystem has to be writable while the role runs,** because it installs certbot's plugin with pacman. The play's `rw`
  provides that.
- **What a renewal said** is in `journalctl -u kvmd-certbot.service`.

## Tests

Four cases for the token's file, against a stand-in for `kvmd-pstrun`. The command is at the top of `tests/test.yml`. The rest of the
role needs a PiKVM.

What they can't show is that the real `install` takes the file from stdin there. A run does, and the dry run after it.
