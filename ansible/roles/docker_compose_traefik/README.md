# docker_compose_traefik

Deploys [Traefik](https://traefik.io/) as the host's reverse proxy, with Let's Encrypt
certificates issued over the Cloudflare DNS-01 challenge and routes discovered from Docker
container labels.

Creates the `traefik` network that every other compose file on the host attaches to, so it
generally runs first in a playbook.

## Status: Production

## Inputs

All optional:

- `docker_compose_traefik_version` — default `3`.
- `docker_compose_traefik_log_level` — default `ERROR`.
- `docker_compose_traefik_enable_dashboard` — default `false`. Serves the dashboard and its API at
  `traefik.<host>.<domain_name>`, without a login. `<host>` is `HOSTNAME` from the shared `.env`, which
  `docker_compose_tsdproxy` writes and this role doesn't. Without it the dashboard has no address.
- `docker_compose_traefik_enable_host_network` — default `false`. Lets Traefik reach services that run on
  the host itself, as `host.docker.internal`. Traefik stays in its own network.
- `docker_compose_traefik_enable_access_log` — default `false`.
- `docker_compose_traefik_enable_tailscale` — default `false`. Adds a second certificate resolver,
  `tailscale`, for `*.ts.net` names. Only a router whose `tls.certresolver` label names it uses it.
  Those certificates are renewed with 14 days left, not 30, so `web-cert-expiring` (below) would fire at
  nearly every renewal.
- `docker_compose_traefik_file_provider_path` — default empty. Path to a dynamic-config
  file for routes that are not Docker containers.
- `docker_compose_traefik_websecure_read_timeout` — default empty, meaning no flag is emitted and
  Traefik's own default stands. See *A long upload dies at 60 seconds* below before setting it.
- `docker_compose_traefik_metrics_port` — default empty, meaning not published. The host port for Traefik's
  metrics (see *Certificates* below). They have no login and name every page and certificate, so leave it
  empty on a host that is on the internet. If the port is taken, `up` fails with the old container already
  gone, so every page on the host is down: check with `ss -ltn` first.

Required, from `group_vars`: `certbot_email` and `cloudflare_api_token`, for Let's Encrypt. With a wrong
token the pages keep the certificates they have, and new pages get none.

## Example

```yaml
- role: docker_compose_traefik
  vars:
    docker_compose_traefik_enable_dashboard: true
    docker_compose_traefik_enable_tailscale: true
    docker_compose_traefik_log_level: ERROR
    docker_compose_traefik_metrics_port: 9982
  tags: traefik
```

Tags in a `roles:` block propagate to every task in the role. On an `include_role` they do
not — that needs `apply: { tags: ... }`.

## A long upload dies at 60 seconds

Traefik v3 defaults `entryPoints.<name>.transport.respondingTimeouts.readTimeout` to **60s**, and the
documentation is explicit that this is *"the maximum duration for reading the entire request, **including
the body**"*. v2 had no limit, so this is a behaviour change that arrives silently on upgrade: anything
that streams a request body for more than a minute is cut off part-way.

It surfaces as a transport error at the client, not as a response from the service behind it, which makes
it easy to misread as the backend failing.

`docker_compose_traefik_websecure_read_timeout` emits the flag for the `websecure` entrypoint;
`"0"` disables the timeout entirely.

**Set it on a host, not on the role.** The timeout is a slowloris protection and it applies to every
router on the entrypoint, so raising it for one service raises it for all of them on that host. Five hosts
run this role and exactly one sets it today — the one serving the gpu-encoder-sweep hub, whose file
exchange is one streamed `PUT` per file and can legitimately run for minutes.

## Traefik logs to a file, not stdout

`docker logs traefik` is empty or near-empty by design. The log goes to a file inside the
container, so debugging means reading that file — not the container's stdout. This has cost
real time during outages; check the file before concluding Traefik is silent:
`docker exec traefik tail /logs/traefik.log`.

## Certificates

Traefik renews a certificate once it has 30 days left. It tries at every start and once a day, for every
certificate it holds, those of pages that are gone too, and it can't drop one.
`playbook-traefik-remove-certificates.yaml` shows which ones no page uses, and takes out those you name.

They are in `traefik/letsencrypt/acme.json` in the host's data directory, each with its private key. A renewal
keeps the key, so an old copy of that file stays dangerous. Don't edit it by hand: Traefik writes the whole file
back from memory. If others can read it, Traefik ignores it, and every page gets a self-signed certificate.

The metric `traefik_tls_certs_not_after` has the end date of each. It is on port 8080 inside the `traefik`
network, and on `docker_compose_traefik_metrics_port` for a Prometheus on another host. Prometheus's `traefik`
job reads it, and Grafana's `web-cert-expiring` rule alerts with 14 days left. To add a host, set its port and
add it to that job. Two traps:

- **After a renewal Traefik goes on reporting the old certificate too,** until it restarts. Only the newest one
  per `sans` counts. A rule without that fires 16 days after every renewal.
- **A page that never got a certificate is missing there.** Traefik serves it a self-signed one, and the
  browser warns.

### When a renewal fails

- **Why:** `docker restart traefik` has it try them all again at once. Then
  `docker exec traefik grep -i acme /logs/traefik.log | tail`.
- **No new line there** means that it worked, or that Traefik couldn't even ask Let's Encrypt (no internet, no
  token). It says the second only with `docker_compose_traefik_log_level: INFO`.
- **Cloudflare refuses the token:** a run of the host's playbook brings the current one.
- **A page that is gone** can be in the alert too. What stops its renewal stops the others' as well.
  `playbook-traefik-remove-certificates.yaml` takes its certificate out.
- **Several pages of a host at once:** the push message shows only the first of them. Its title has the number,
  and Grafana lists them all.

## The ACME propagation check

lego v5 (bundled in Traefik >= 3.7.6) enables a **recursive-nameserver** propagation check
by default, and Traefik only disables it when a `propagation.*` option is set.

That check asks the container's own resolver for the `_acme-challenge` TXT record lego just
created. If that resolver is a local DNS server, it answers `NXDOMAIN` and caches it for the
zone's SOA minimum — which outlives lego's ~2 minute window. Every issue and renewal then
fails, with the cause several layers away from the symptom.

`--certificatesresolvers.*.acme.dnschallenge.propagation.requireallrns=false` turns it off.
The authoritative-nameserver check still runs, and that is the one that actually proves
propagation.

This surfaces on a **Traefik version bump**, not a config change, so it looks like a
spontaneous certificate outage.

## Routing

Containers opt in with `traefik.enable=true`. The hostname comes from the default rule
(built from the compose **service name** plus the domain) unless the container defines an
explicit router rule — so renaming a service renames its URL.

## Tests

Two cases, with the metrics port and without. The command is at the top of `tests/test.yml`. It needs the
`docker` CLI, and starts nothing.

