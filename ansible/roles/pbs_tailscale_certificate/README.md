# pbs_tailscale_certificate

Has a Proxmox Backup Server serve the Let's Encrypt certificate for its name on the tailnet, so that `https://<machine>.<tailnet>:8007` opens without a
warning. A job on the machine renews it.

This is for a server that is reached by its tailnet name. One with a name in a domain at Cloudflare gets its certificate from `pbs_acme_certificate`.

## Status: Production

## How it works

- `/usr/local/sbin/pbs-tailscale-certificate` asks Tailscale for the certificate (`tailscale cert`). Tailscale keeps one, and orders a new one when
  less than `pbs_tailscale_certificate_min_validity` is left. If PBS's web server gives out another one, the script puts Tailscale's where PBS reads it,
  reloads PBS, and looks up to 30 times whether the new one is there. If it isn't, it fails.
- **It waits for PBS's tasks.** A reload would end some of them (Traps). So it first asks `proxmox-backup-manager task list`. While anything is running,
  it changes nothing, says what it waits for, and leaves it to a later run.
- A run of the role does that once.
- `pbs-tailscale-certificate.timer` does it five minutes after each boot, and then every hour. So it also renews on a machine that is only on for a few
  hours a night.
- If PBS can't start, the script gives it its files again and starts it. If somebody stopped PBS, it stays stopped, unless a task went on for
  so long that systemd had to kill PBS: that looks the same as a PBS that can't start.
- PBS doesn't know where the certificate comes from. The ACME part of its web page stays empty.

## Inputs

Tailscale has to be up on the machine, so the role comes after the one that installs it. HTTPS certificates have to be turned on for the tailnet.
Where they aren't, Tailscale says `your Tailscale account does not support getting TLS certs`.

### Required

- **`pbs_tailscale_certificate_domain`**: the machine's full name on the tailnet. With another one the run fails, and Tailscale's message has the
  right one.

### Optional

- **`pbs_tailscale_certificate_min_validity`** (default `720h`, 30 days): with less than this left, a new certificate is ordered. It has to stay below a
  certificate's lifetime: 90 days now, 64 from 10 February 2027, and 45 from 16 February 2028. Otherwise every run orders a new one and reloads PBS.

## Example

From `playbook-offsite-nas.yaml`, at its end, so that a certificate that can't be had doesn't stop the rest:

```yaml
    - name: Configure pbs_tailscale_certificate
      ansible.builtin.import_role:
        name: pbs_tailscale_certificate
      vars:
        pbs_tailscale_certificate_domain: "offsite-nas.{{ tailscale_tailnet }}"
```

## Traps

- **It needs a moment when PBS does nothing.** If a nightly job fills the whole time from the boot to the poweroff, it never gets one. Then that job should start
  `pbs-tailscale-certificate.service` first. That takes seconds, or about a minute when a new certificate is due. The alert before the expiry is what tells you otherwise: nothing forces a renewal.
- **Why it waits:** by PBS's source (4.2.16), a reload ends a garbage collection or a verification with `Server shutdown requested - aborting task`. Syncs and prunes
  go on, but a `proxmox-backup-manager` command that waits for a task fails, because it trusts only the certificate that was in `proxy.pem` when it started. A task
  that starts in the second between the question and the reload can still be hit.
- **Don't copy a certificate into `/etc/proxmox-backup` by hand.** Until PBS is restarted, `proxmox-backup-manager` refuses to talk to it, and the next renewal fails with
  `PBS doesn't say what is running`.
- **PBS can't read a key as Tailscale writes it.** `tailscale cert` makes a file that only root can read, and PBS's web server runs as the user `backup`.
  So `tailscale cert` must not write to `/etc/proxmox-backup` itself. The script gives the files the owner and mode that PBS's own have.
- **The name becomes public.** Let's Encrypt's certificates are listed in public logs with their names, for good.
- **A certificate that is uploaded or ordered on PBS's web page is replaced** at the next run.

## When it isn't renewed

PBS goes on with the certificate it has, until that runs out. `sudo systemctl start pbs-tailscale-certificate` tries again, and
`sudo journalctl -u pbs-tailscale-certificate` says why it failed, or which tasks it waits for.

## Tests

`tests/pbs-tailscale-certificate/run.sh` runs the role in a container, with stand-ins for Tailscale and PBS. It can't show that Let's
Encrypt and the real PBS play along. A run of the role on a server does.
