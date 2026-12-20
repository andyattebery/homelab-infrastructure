# pikvm_tailscale_certificate

Gets a Let's Encrypt certificate for a PiKVM's Tailscale MagicDNS name with `tailscale cert`, has kvmd-nginx serve it,
and renews it from a daily systemd timer without making the root filesystem writable.

## Status: Production

## How it works

- `tailscale-certificate.timer` starts `tailscale-certificate.service`, a oneshot that runs
  `kvmd-pstrun -- tailscale cert --min-validity … --cert-file … --key-file … <domain>` and then
  `systemctl reload kvmd-nginx`. The reload runs only when `tailscale cert` exits 0.
- `kvmd-pstrun` makes PiKVM's persistent storage partition (PST) writable for as long as its command runs. The root
  filesystem stays read-only.
- `tailscale cert` writes `server.crt` and `server.key` into PST. kvmd-nginx reads them through symlinks in its ssl
  directory.
- tailscaled keeps its own cache of every certificate it obtains. The role moves that cache into PST, keeping the ACME
  account key, and leaves a symlink in its place.

## Inputs

All inputs are optional. The defaults match PiKVM OS with the `tailscale-pikvm` package.

### `pikvm_tailscale_certificate_dir_path` (default `/var/lib/kvmd/pst/data/tailscale_certificate`)

Where `tailscale cert` writes `server.crt` and `server.key`. It must be inside PST. Anywhere else the write fails on the
read-only root and every run fails.

### `pikvm_tailscale_certificate_kvmd_ssl_dir` (default `/etc/kvmd/nginx/ssl/`)

Where kvmd-nginx reads `server.crt` and `server.key` (`/etc/kvmd/nginx/ssl.conf`). If it is wrong, nginx keeps serving
the files in its real ssl directory and never sees a renewed certificate.

### `pikvm_tailscale_certificate_timer_on_calendar` (default `*-*-* 00:00:00`)

When the timer fires, as a systemd `OnCalendar` expression. A less frequent schedule leaves fewer retries between a
failed renewal and expiry.

### `pikvm_tailscale_certificate_min_validity` (default `720h`)

Passed to `tailscale cert --min-validity`, which Tailscale's CLI reference describes as "Request a specified minimum
remaining validity on the returned certificate".
- With more time than this left, tailscaled returns the cached certificate and nothing is issued.
- With less, it renews before the command returns, which is what keeps the renewal inside `kvmd-pstrun` (see Traps).
- It must stay below the CA's certificate lifetime (90 days for Let's Encrypt today). The CLI help warns that "the
  maximum allowed min-validity depends on the CA".

### `pikvm_tailscale_certificate_tailscaled_cert_dir` (default `/var/lib/tailscale/certs`)

tailscaled's certificate cache: the `certs` directory next to its `--state` file. If it is wrong, the role moves the
wrong path and the real cache stays on the read-only root.

### `pikvm_tailscale_certificate_tailscaled_cert_pst_dir` (default `/var/lib/kvmd/pst/data/tailscaled-certs`)

Where the cache moves to. It must be inside PST. The name matches PiKVM's documented setup.

The certificate domain is not an input. The role reads it at play time from the hint `tailscale cert` prints when run
without arguments ("For domain, use …") and writes it into the service unit.

## Playbook

`playbook-pikvm.yaml`, inside the play's `rw` … `ro` bracket:

```yaml
    - role: pikvm_tailscale_certificate # Creating cert for tailscale DNS name
      when: inventory_hostname == 'offsite-pikvm'
      tags: tailscale_certificate
```

The role needs the root filesystem writable while it runs, for the unit files, the nginx symlinks and the move of the
cache. The play's `rw` pre-task provides that.

## Traps

- **tailscaled's cache must be in PST.** tailscaled writes every certificate it obtains to its cache before handing it
  to `tailscale cert`. If that write fails, the certificate Let's Encrypt already issued is lost. With the cache on the
  read-only root, every renewal fails that way until the certificate expires. PiKVM's docs describe the same failure:
  "Otherwise tailscaled cannot save a renewed certificate, the renewal order is lost, and each later attempt fails with
  `alreadyReplaced` until the certificate expires."
- **Why `--min-validity`.** Without it, once the certificate is due, `tailscale cert` returns the old certificate and
  tailscaled renews in the background ("starting async renewal"). The background renewal runs after the command has
  exited and `kvmd-pstrun` has made PST read-only again. With the flag, the renewal finishes inside the command, while
  PST is writable. A Tailscale maintainer recommends the flag "in scheduled rotation jobs" (tailscale/tailscale#8725).
- **`alreadyReplaced`.** If the log shows `409 urn:ietf:params:acme:error:alreadyReplaced`, a renewal was issued earlier
  and never saved. Every later order that names the cached certificate as the one it replaces is then refused. PiKVM's
  recovery: delete `<domain>.crt` and `<domain>.key` from the cache inside `kvmd-pstrun`, then start the service again.
- **Let's Encrypt rate limit.** A certificate that is issued and then lost still counts. After 5 for the same name in
  7 days, Let's Encrypt answers `429 … rateLimited` with a retry time.
- **`tailscale serve` with HTTPS.** An HTTPS serve entry starts tailscaled's hourly certificate refresher. The refresher
  renews outside `kvmd-pstrun`, so its renewals are lost and the next timer run hits `alreadyReplaced`. The role assumes
  the host has no HTTPS serve entry.
- **The journal keeps hours, not days.** PiKVM's journald is `Storage=volatile` with `RuntimeMaxUse=100M`. A midnight
  failure's log can be gone by the next afternoon, so read `journalctl -u tailscale-certificate.service` soon after a
  failed run.
- **The domain is captured at play time.** If the node is renamed or the tailnet name changes, the unit keeps requesting
  the old name and fails until the playbook runs again.
- **A playbook run can issue a certificate.** "Enable and start tailscale-certificate.service" starts the oneshot. When
  the certificate has less than the minimum validity left, the run renews it then and there.
