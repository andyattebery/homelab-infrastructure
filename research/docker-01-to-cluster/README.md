# Moving docker-01 services onto the Talos cluster (2026-09-27)

Which of the containers on docker-01 could run on the Super6C Talos cluster ([talos/README.md](../../talos/README.md))? This is a recommendation; no service has moved.

**Bottom line**
- **Architecture blocks nothing.** Every public image docker-01 runs has a `linux/arm64` build. The exceptions are the private `trakt-for-appletv` image (not checked) and the certbot container's arch-pinned `amd64-latest` tag, whose multi-arch `latest` has arm64.
- **What decides is how tied a service is to docker-01, and what it would cost to lose its data.**
  - A handful of tools exist to watch docker-01's own Docker.
  - The monitoring stack is what alerts on everything else.
  - The cluster is a lab with no backup target yet.
- **The cluster has its own front door:** a LAN address, a Gateway API controller, certificates and DNS, built 2026-10-04 ("How a moved service plugs in" below; the decisions are in [../cluster-ingress/](../cluster-ingress/README.md)).
- **Move in two waves:**
  - First, services with nothing to lose: SearXNG with Local Deep Research, Stirling-PDF.
  - Second, small self-contained apps, once Longhorn backs up to nas-01.
- **Keep on docker-01:** the Docker-watching tools, monitoring, Vaultwarden, and docker-01's own Traefik.
- **Memory is not a reason to move.** docker-01 shows 13.4 GB of 16 GB used, but 7.7 GiB of that is the ZFS ARC (its maximum is 7.8 GiB), which gives memory back under pressure. The containers use about 3.4 GiB in total.

## docker-01 today

x86_64 VM, 4 vCPUs, 16 GB RAM. 37 containers are running. App data lives under `/mnt/data`, a ZFS dataset holding 35 GB of 104 GB, on a disk that is in the nightly Proxmox backups. Sizes below are `du` without sudo, so they are lower bounds.

## Recommendations

### Wave 1: move first (no state worth keeping)

| Service | State | Tied to docker-01 by | RAM now |
|---|---|---|---|
| SearXNG + Valkey | 97 KB config; Valkey is a cache | nothing | 101 + 4 MiB |
| Local Deep Research | 19 MB | reaches SearXNG by container name, so the two move together. Its LLM is llama-swap on htpc-01, reached over HTTPS (`ldr_llm_endpoint_url`). Its added capabilities (CHOWN, DAC_OVERRIDE, FOWNER, SETGID, SETUID) are all allowed at the baseline Pod Security level, which Talos enforces. | 289 MiB |
| Stirling-PDF | 68 MB (configs, OCR data) | nothing. It is crash-looping on docker-01, so deploy it fresh rather than migrate. | — |

### Wave 2: after Longhorn backs up to nas-01 (small state worth keeping)

| Service | State | Notes | RAM now |
|---|---|---|---|
| changedetection.io + sockpuppetbrowser | 2 MB watch list | Move as a pair. The browser adds `SYS_ADMIN`, which baseline forbids, so it needs a privileged namespace. It runs up to 10 Chrome processes (`MAX_CONCURRENT_CHROME_PROCESSES=10`); lower that on 8 GB nodes. | 111 + 30 MiB idle |
| Spoolman | 0.5 MB | — | 106 MiB |
| Wallos | 86 KB | — | 35 MiB |
| Tautulli | 112 MB | talks to Plex over the network | 104 MiB |
| Jellystat + Postgres 15 | 55 MB + a database `du` couldn't read | move as a pair; Postgres on a Longhorn volume | 185 + 187 MiB |

### Later, worth weighing

- **Uptime Kuma** (14 MB, 116 MiB): on the cluster it would watch docker-01 from outside, which it can't do from docker-01 itself. The cost is its docker-socket monitors, which only work on docker-01.
- **Beszel hub** (25 MB, 70 MiB): it reaches its agents over the network, so it could run anywhere. Move it with the rest of monitoring, if monitoring ever moves.

### Keep on docker-01

| Service | Why it stays |
|---|---|
| Traefik | The front door for docker-01's own services, with their certificates. The cluster gets its own ([../cluster-ingress/](../cluster-ingress/README.md)). |
| tsdproxy + Podsync (3.2 GB) | tsdproxy reads the Docker socket, and Tailscale Funnel publishes Podsync through it. The Kubernetes equivalent, the Tailscale operator, isn't worth it for one feed. |
| Dashboard Services Manager (api + provider), Homepage, Dashy | The manager writes Dashy's and Homepage's config files into their bind mounts, and Homepage reads the Docker socket. They move together or not at all, and moving gains nothing. |
| Cup, Dockwatch, Diun | They watch docker-01's own images and containers through the Docker socket. |
| Prometheus (2.3 GB), Grafana, InfluxDB 2 (5.2 GB), Telegraf, the adguard/blackbox/ipmi/pve exporters, Healthchecks | This stack alerts on everything else. It shouldn't live on a cluster that gets rebuilt at will and has no backups. InfluxDB also publishes port 8086 on docker-01's own address for writers outside Docker (a Proxmox token in its settings suggests Proxmox is one [I]), and moving it would mean repointing them. |
| certbot-asrock-ipmi | Uses the amd64-pinned tag, and its probe (`textfile_collector_asrock_ipmi_cert`) runs on docker-01. |
| Vaultwarden | Nothing technical ties it to docker-01. It stays until the cluster has backups and is trusted with passwords. |
| OctoPrint (19 GB) | Too much data to copy for too little gain. No device is mapped into the container, so how it reaches the printer is an open question. |
| Semaphore, trakt-for-appletv | Both are crash-looping; fix or retire them first. trakt-for-appletv also uses host networking and a private image. |

## How a moved service plugs in

The front door is built ([talos/README.md](../../talos/README.md), "Ingress and certificates"; the decisions are in [../cluster-ingress/](../cluster-ingress/README.md)):
- **Routing:** an `HTTPRoute` in the service's own namespace, on the `https` listener of the `pi-cluster` Gateway (namespace `istio-ingress`), with host `<service>.picluster.<domain_name>`. The Gateway's wildcard certificate covers it.
- **DNS:** one wildcard rewrite covers all of `*.picluster.<domain_name>`, so a moved service needs no DNS change.
- **The domain stays out of the repo:** the host names contain `<domain_name>`, so a service's manifests are `.tpl` files rendered with `op inject`.
- **Why not forward through docker-01's Traefik:** that would avoid certificates on the cluster, but every moved service would go down with docker-01.

## Remaining prerequisites

- **Before wave 1: manifests in the repo,** e.g. `talos/apps/<service>/`, applied from `talos/` so mise provides kubectl, helm and the kubeconfig.
- **Before wave 2: a privileged namespace for the headless browser.** Baseline forbids its `SYS_ADMIN`; every other moved service stays at baseline, which Talos enforces by default.
- **Before wave 2: a Longhorn backup target.** nas-01 already serves S3 (the inventory's `s3` entry); add a recurring backup job.

**Capacity is not a constraint:**
- **Memory:** waves 1 and 2 use about 1.1 GiB on docker-01 today, plus Stirling-PDF once it runs. Each node has 6.2–6.8 GiB available (`talosctl memory`).
- **Storage:** Longhorn has about 595 GiB usable at 2 replicas (6 × 198 GiB ÷ 2), and the waves' state is well under 1 GB (Jellystat's database not measured).
- **CPU:** the CM4's cores are slower than docker-01's vCPUs, so expect Stirling-PDF's OCR and the headless browser to run slower [I].

## Open questions

- **Uptime Kuma:** are its docker-socket monitors in use?
- **OctoPrint:** how does it reach the printer?
- **The lab question:** should the cluster stay a lab? Wave 2 puts data you'd miss on it, and that ends "rebuild at will".

## Found on docker-01 along the way

- **Crash-looping on 2026-09-27:** `semaphore`, `stirling-pdf`, `trakt-for-appletv`.
- **Running but commented out in `playbook-docker-01.yaml`,** so a playbook run doesn't manage them: diun, OctoPrint + Spoolman (the 3D-printing compose), Wallos (finance), Vaultwarden (privacy), SearXNG.
- **`/mnt/data` holds directories no running container uses,** about 3 GB (lower bound): sonarr, radarr, obico (plus two `.bak` copies), portainer, prowlarr, jackett, ombi, swarmpit, netbootxyz, calibre, flexget, homebridge, adguardhome, mitmproxy-oldssl, perplexica.
- **The Trakt image name includes the internal domain** (`forgejo.<domain_name>/<account>/trakt-for-appletv`).
