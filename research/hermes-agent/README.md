# Hermes Agent on media-01 (2026-11-15)

Researched 2026-11-15. **[I]** marks inference. **[source]** marks a claim read from code because the docs are silent.

**Versions:**
- Hermes Agent **v0.23.1**, released 2026-11-10. It is the newest stable release; its Docker tag is `v0.23.1`, with the
  `v`.
- Strata **0.2.13**, as deployed on media-01.
- Squid **7.2**, from `ubuntu/squid:7.2-26.04_edge`.
- socat, from `alpine/socat`.

**The question:** how should Hermes Agent run on media-01 to the owner's requirements?
- It is a **personal assistant**: chat, research, reminders and scheduled briefings.
- Strata is its model. Since 2026-12-31 a second agent runs on ZINC (decision 11).
- It is reached only through **Hermes's own web UI**.
- Nothing the agent runs can reach the LAN, except its model servers and the owner's SearXNG.

## Bottom line

- **It fits the house pattern.**
  - The official image `nousresearch/hermes-agent` keeps all state in one directory, `/opt/data` (docker.md:14).
  - It runs `gateway run` under s6 (docker.md:62-83).
  - A new role, `docker_compose_hermes_agent`, deploys it.
- **Strata connects as a `custom` provider, not through the config `strata connect hermes` prints.**
  - That config was tested on Hermes 2026.9.24 (harness.py:248). It uses `provider: lmstudio` with `OPENAI_API_KEY`
    (harness.py:157-159, 249).
  - In v0.23.1 the `lmstudio` provider reads `LM_API_KEY` (environment-variables.md:27). It also takes its context
    length from LM Studio's own API (providers.md:939), which Strata does not serve.
  - The workaround existed only to get under Hermes's 64K floor (harness.py:208-215). At 128K it is not needed.
- **Ansible owns the infrastructure settings through Hermes's managed scope.**
  - This is a read-only `/etc/hermes/config.yaml` that Hermes lays over its own `config.yaml`, key by key.
  - Hermes keeps rewriting its own file (migrations, UI settings), and the two never conflict.
- **The UI is the Webapp alone**, at `hermes.<domain_name>`, behind a username and password.
  - A signed-in user has a real shell in the container: "A signed-in Webapp user can run arbitrary commands as the OS
    account running Hermes" (desktop.md:97-99).
  - So does the agent.
- **Nothing in Hermes keeps the agent off the LAN.**
  - The `terminal` tool has "no URL guard" (security.md:836).
  - The local Chromium "reaches nothing the terminal can't" (browser.md:111-113), so it reaches everything the terminal
    does.
- **The fence therefore comes from Docker.**
  - Hermes sits on an `internal: true` network, with no route out.
  - Its only exit is a Squid proxy that refuses private addresses except Strata and SearXNG.
- **The SearXNG exception reaches all of docker-01's Traefik.** Squid sees only `CONNECT searxng.<domain_name>:443`.
  Inside that tunnel, any Host or SNI gets through. The owner accepted this to keep search self-hosted.
- **Gaps that remain:**
  - Hermes's memories and sessions have no backup.
  - The Webapp's cookies are not `Secure`, and every client shares one login rate limit.
  - The Webapp's WebSocket through Traefik is not yet checked in a browser. Streaming through Squid works (measured
    below).

## The deployment

```text
 browser ─https─▶ Traefik ─(traefik)─▶ hermes-web (socat :9120) ─(hermes-internal)─▶ hermes :9120 (Webapp)
                                                                                        │ HTTP(S)_PROXY, chromium --proxy-server
 internet ◀─(traefik)─ hermes-proxy (Squid :3128) ◀──────────(hermes-internal)──────────┘
   strata:8080 ◀─┘     searxng.<domain_name>:443 ◀─┘     every other private address: refused
```

Three containers, one compose file:
- **`hermes`** is on `hermes-internal` only. `internal: true` gives it no default route, so a command that ignores the
  proxy reaches nothing.
- **`hermes-proxy`** (Squid) is on `hermes-internal` and `traefik`. The `traefik` bridge gives it the internet, and the
  container name `strata`.
- **`hermes-web`** (socat) is on both networks and forwards TCP 9120. Traefik routes `hermes.<domain_name>` to it, so
  the Traefik role changes nothing.

## Hermes in Docker

- **Tags** (docker.md:18-22):
  - `latest` and `stable` are "the image accepted by the stable release gate".
  - `main` is development.
  - Versioned tags are on Docker Hub as `v0.23.1`, with the `v`. The docs say `X.Y.Z`.
  - The amd64 image is ~1.07 GB compressed.
- **State:**
  - `/opt/data` holds `.env`, `config.yaml`, `SOUL.md`, `sessions/`, `memories/`, `skills/`, `home/`, `cron/`, `hooks/`
    and `logs/` (docker.md:282-298).
  - `state.db` uses SQLite WAL. That is a problem only on cross-VM mounts (docker.md:300-311); here it is a native
    filesystem.
  - "Never run two Hermes gateway containers against the same data directory" (docker.md:325-327).
- **Runtime user:**
  - UID 10000 (Dockerfile:178). `HERMES_UID`/`HERMES_GID` remap it to the bind mount's owner (docker.md:973-986).
  - The stage2 hook runs as root at boot (docker.md:653). It chowns the volume, seeds `.env`, `config.yaml` and
    `SOUL.md`, runs config-schema migrations and syncs the bundled skills.
- **The install tree is immutable.** `/opt/hermes` is read-only to the runtime user. The agent's self-improvement is
  scoped to skills, memory, plugins and config under `/opt/data` (docker.md:313-321).
- **`docker exec hermes hermes …`** drops to the runtime user through a shim (docker.md:687-697).
- **Resources:**
  - Minimum 1 GB, recommended 2-4 GB; "Browser automation (Playwright/Chromium) is the most memory-hungry feature"
    (docker.md:585-595).
  - The docs' own compose example limits it to 4G and 2.0 CPUs (docker.md:496-500).
  - Chromium needs `shm_size` 1g (docker.md:1008-1018).
- **Upgrades** are pull and recreate. Migrations rewrite `config.yaml` after timestamped backups (docker.md:712-719).
- **No HEALTHCHECK** in the Dockerfile.

## Connecting to Strata

- **The documented custom endpoint** is `model.default`, `model.provider: custom`, `model.base_url`, and either
  `model.api_key` or `model.key_env` (providers.md:674-683).
- **config.yaml is "the single source of truth"** for the model and endpoint. `LLM_MODEL` is removed, and
  `OPENAI_BASE_URL` is honored only for the `openai-api` provider (providers.md:685-687).
- **The window:**
  - `model.context_length` is a pin that "always wins over provider metadata" (providers.md:1263).
  - Hermes refuses a local window under 64,000 tokens (providers.md:1120-1122).
  - Strata serves 262,144 on Qwen3.8 and 1,048,576 on Qwen4 (`strata_models`, `ansible/playbook-media-01.yaml`). Nothing
    pins Hermes's window any more: it asks Strata (the role's README, "The window").
- **Side tasks** (titles, compaction, approvals) default to the main model (configuration.md:1511). On a `custom`
  provider, the title call is sent only after the reply (configuration.md:1553-1558).
- **Compaction defaults are right as they are.**
  - `threshold: 0.50` gives 65,536 tokens at 128K (configuration.md:1070-1075).
  - Strata's own formula gives 66,428 (harness.py:54-62), so nothing is pinned.
  - Strata's `auxiliary.compression.context_length: 65536` was the 32K workaround. Hermes warns that a summary model with
    a smaller window than the main one drops turns without a summary (configuration.md:1195-1197). It is left unset.
- **By container name:**
  - Strata's DNS-rebinding host check is off when a key is set: "An `api_key` in the config turns the host check off"
    (LLAMA_SWAP.md:53).
  - So `http://strata:8080/v1` works, and `strata_api_key` is reused, because Strata takes one key (DOCKER.md:126,
    159-176).
- **The served model id:** the IQ3_XXS image reports `qwen3.8-flash-next-iq3_xxs` (connect-hermes preview:7). For IQ3_S,
  `/v1/models` on media-01 lists `qwen3.8-flash-next-iq3_s` (read 2026-11-16, before the deploy).
- **Through the proxy:** Hermes's model calls honor `HTTP(S)_PROXY`, through a `NO_PROXY` matcher "shared by the LLM
  transport … and the gateway platform adapters" (agent/proxy_bypass.py:1-10) **[source]**.

## Who owns the config

- **How managed scope works** (managed-scope.md:26-43, 65-91, 98-114):
  - `/etc/hermes/config.yaml` wins over `/opt/data/config.yaml` for the keys it pins, merged leaf by leaf.
  - `hermes config set` refuses a pinned key and names the managed file.
- **What it checks:**
  - It reads `/etc/hermes/config.yaml` whenever `/etc/hermes` is a directory. It does no ownership check
    (managed_scope.py:45-59) **[source]**.
  - Enforcement is "filesystem permissions only" (managed-scope.md:144). Here that means a read-only bind mount.
- **A broken file fails open.** One that does not parse is logged ("IGNORING this managed file") and dropped
  (managed_scope.py:86-93). Verification has to read the pinned values back.
- **It is a single-file mount.** `/etc/hermes` already holds the image's `chromium-executable-path` and its provenance
  stamp (Dockerfile:224-225, 455-456).
- **A change needs a restart.** A bind-mounted file keeps its inode, and Ansible's `template` writes by rename, so the
  container sees the old file until it restarts **[I]**. The role restarts it whenever the file changes.
- **Pinned:**
  - `providers.*`, the model servers (base URL, key variable, and each model's window and whether it reads pictures). Until
    2026-12-31 it was `model.*` (decision 11)
  - `webapp.*`
  - `web.search_backend` and `web.keyless_fallback`
  - `browser.chromium_args`

  Everything else stays Hermes's own.
- **No secrets in it.** The managed layer is world-readable by design (managed-scope.md:146-148).
- **Named profiles need a managed `.env` as well.** Found 2026-12-10, on v0.23.6.
  - One gateway serves every profile. The managed `config.yaml` reaches all of them.
  - A key in the container's environment reaches only the default one. For a named profile, provider keys come from "the
    profile's own `.env`", and are otherwise "never the default profile's value" (multi-profile-gateways.md, "What is
    isolated per profile").
  - So the role also mounts a managed `.env`, 0600, with the key, its URL and SearXNG's. See decision 9.
- **The trap: a seeded section made only of pinned keys.** Found 2026-11-16.
  - The seed's `model:` block holds exactly `default`, `provider` and `base_url` (cli-config.yaml.example:78-117), and
    all three are pinned.
  - A bulk `save_config` drops managed leaves before writing (config.py:2381, 2340-2351). The comment-preserving writer
    then emitted the emptied block as `{}` at column 0, after the block's comments, and the file stopped parsing.
  - Hermes runs on the newest good copy and refuses every later save. Only a save shows it: the first one was a
    connector install from the Webapp.
  - From then until 2026-12-31 the role removed such a block after the boot migration. Since the model isn't pinned any more
    (decision 11), no save empties the block, and the helper is gone.

## The web UI and sign-in

- **The Webapp is "the Desktop workspace"** in a browser: "sessions, profiles, … scheduled jobs, the host file tree, Git
  review, previews and the terminal rail" (desktop.md:37-39). It is new in v0.23.0 (2026-11-05) and off by default.
- **Config** (configuration.md:3304-3321):
  - The keys are `webapp.enabled`, `host`, `port: 9120` and `public_url`.
  - In a container, `host` must be `0.0.0.0`.
  - A non-loopback host, or a `public_url`, turns on sign-in.
- **Username and password** (web-dashboard.md:780-823):
  - It is configured with `HERMES_DASHBOARD_BASIC_AUTH_USERNAME`, `_PASSWORD` and `_SECRET`.
  - Without a secret, "every session is invalidated on restart".
  - Login is limited to 10 attempts per minute per client IP.
  - It covers the Webapp too: "A username and password work on both as they are" (docker.md:261).
- **Without `trusted_proxies`:**
  - The `Secure` cookie flag follows the scheme Hermes sees, and that is HTTP from the proxy (web-dashboard.md:1093).
  - Clients behind the proxy "share its password-login rate limit" (web-dashboard.md:1064-1066).
  - Login itself still works, because the redirects are relative paths **[I]**.
- **The dashboard is not used.** It has its own `config.yaml` and `.env` editors, adds MCP stdio servers ("command +
  args"), and creates shell hooks (web-dashboard.md:229, 258, 353, 418). That is a second full-control surface.

## The fence

- **What Hermes offers does not fence a local-backend gateway.**
  - The SSRF guard covers the web tools only. It does not cover `terminal` or the local Chromium (security.md:797-806,
    823-836).
  - iron-proxy is for the Docker terminal backend only, which needs the Docker socket.
  - The network-isolation page dual-homes the gateway on an egress network (network-isolation.md:88-101). It also says
    "If you use the default local terminal backend, tool commands execute inside the same container"
    (network-isolation.md:186-190).
- **The proxy chain:**
  - Hermes's own clients use the proxy variables.
  - Commands it runs inherit them; curl reads only the lowercase `http_proxy`.
  - Chromium gets `--proxy-server` through `browser.chromium_args` (browser.md:147-149).
  - Anything that ignores the proxy has no route.
- **Squid's config is a complete file.**
  - Ubuntu's default `squid.conf` includes `conf.d/`, and this image rewrites `conf.d/debian.conf` to `http_access allow
    localnet` (squid-rock rockcraft.yaml, 7.2-26.04 branch). Included, that rule would allow every private address
    before the denies.
  - The image runs `squid -f /etc/squid/squid.conf -NYC` as `_daemon_` and tails `/var/log/squid/*.log` to stdout
    (rockcraft.yaml; entrypoint.sh:19-26).
- **Squid's rules, in order:**
  1. Allow the model's host:port.
  2. Allow SearXNG's host:port.
  3. Deny private and reserved destinations by resolved IP: 0/8, 10/8, 100.64/10, 127/8, 169.254/16, 172.16/12,
     192.168/16, 198.18/15, 224/3, plus the IPv6 equivalents.
  4. Deny ports other than 80 and 443.
  5. Deny CONNECT to anything but 443.
  6. Allow the rest.
- **What is structural:**
  - The internal network: no route.
  - Squid's rules: everything that leaves goes through them.
- **DNS:** Hermes's page says the internal network "can still resolve external DNS names" (network-isolation.md:181-184).
  On media-01 it does not. Measured 2026-11-16: `getent hosts example.com` in `hermes` fails, while container names
  resolve. So a lookup does not leak a name either. This is Docker's behaviour on this host; Hermes's page may describe
  an older engine **[I]**.
- **The accepted hole:** `CONNECT searxng.<domain_name>:443` is a TLS tunnel Squid cannot see into. Inside it, any
  Host/SNI reaches whatever docker-01's Traefik serves.

## Search

- **SearXNG is selected by `SEARXNG_URL`** (configuration.md:2940-2948; web-search.md:437-449).
- **A private SearXNG works through the proxy.**
  - Its provider calls `httpx.get` directly, with no SSRF check (plugins/web/searxng/provider.py:24-31;
    plugins/web/_common.py:216-224) **[source]**.
  - httpx reads the proxy variables **[I]**.
- **Extraction:**
  - SearXNG is search-only.
  - With `web.keyless_fallback: false`, the third-party ring and its rescue are off (web-search.md:451-453).
  - `web_extract` then has no backend, and the agent reads pages with its browser.
- **docker-01's instance:**
  - JSON output is on and the limiter is off (roles/docker_compose_searxng/templates/settings.yml.j2:5, 13-15).
  - Its role is commented out, but the stack runs (playbook-docker-01.yaml:61-65).

## Secrets and the agent's shell

- **The scrub list is fixed.** `terminal` and `execute_code` strip a fixed list of Hermes-known names (security.md:643;
  local_env_policy.py:19-52):
  - `OPENAI_API_KEY`, `OPENAI_BASE_URL`
  - `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD`, `_SECRET`

  A name of our own, such as `STRATA_API_KEY`, is not stripped (local_env_policy.py:101-108).
- **The key stays with Strata.** With `OPENAI_BASE_URL` set, `OPENAI_API_KEY` "is sent only to that URL's exact origin"
  (environment-variables.md:24).
- **The limit of the scrub:** a process running as the same user can still read the gateway's environment from `/proc`
  **[I]**. Since 2026-12-10 the key is also in `/etc/hermes/.env`, which a command can simply read. Both values only work
  on the LAN: neither Strata nor the Webapp is reachable from the internet **[I]**.
- **Approvals are a guard that relies on the model, not part of the fence.**
  - The default mode is `smart`, judged by the main model (security.md:47, 58-59; configuration.md:1530).
  - One-shot `hermes chat -q` denies dangerous commands (security.md:51).
  - The UI can turn approvals off.

## What Hermes contacts on its own

| Contact | Default | Off switch |
| --- | --- | --- |
| GitHub update check, once a day (configuration.md:192-203) | on | `updates.check: false` (getting-started/updating.md:116-122) |
| Context-length lookups to OpenRouter, Nous, models.dev (providers.md:1261-1271) | skipped while `model.context_length` is pinned **[I]** | the pin |
| Keyless search ring and rescue (web-search.md:451-453) | on | `web.keyless_fallback: false` (pinned here) |
| Plugin catalog and Skills Hub fetches | when used | none documented |
| Lazy Python installs into `/opt/data/installs` (docker.md:634-642) | on | `security.allow_lazy_installs: false` |

All of these go through Squid. The memory provider is local files by default (`memories/MEMORY.md` and `USER.md`).

## Decisions

**1. Purpose and interface (owner, 2026-11-15).** The owner chose a personal assistant, reached through Hermes's own
web UI. That ruled out chat-app bots, Open WebUI through the API server, and a CLI-only trial.

**2. How far Hermes can reach (owner, 2026-11-15: fenced, plus SearXNG).**
- **The question:** an injected command runs with the agent's shell. What should it reach?
- **Unfenced:** Hermes on the `traefik` network, like Strata, with one container.
  - For: the simplest option, and the house pattern.
  - Against: it reaches the whole LAN and every service on media-01, including unauthenticated APIs such as Tdarr's.
    Only the sign-in and a Strata-judged approval step stand in the way.
- **Fenced:** two small containers and a Squid config, all inside the Hermes role. The Traefik and Strata roles stay
  unchanged.
  - For: private addresses become unreachable by construction.
  - Against: more to maintain, and streaming through Squid was unmeasured when this was decided. It works: see
    "Measured on media-01".
- **Fenced plus SearXNG:** search stays self-hosted.
  - For: no third-party search.
  - Against: it reopens everything behind docker-01's Traefik.
- **My recommendation was fenced, with public search.** The owner chose fenced plus SearXNG.
- **What would change it:** if the docker-01 exposure matters more than self-hosted search, drop the SearXNG URL. The
  fence then needs no second exception.

**3. The Webapp, not the dashboard.** Both give full control; the dashboard adds config and `.env` editors, MCP stdio
servers and hooks. One surface halves what is exposed. The Webapp covers chat, scheduled jobs and settings. This would
change if a dashboard-only feature were needed.

**4. Ansible owns the infrastructure keys through managed scope.**
- **The alternatives:**
  - Templating `/opt/data/config.yaml` fights Hermes, which rewrites that file on every migration and UI change. Every
    run would undo the owner's settings, and the next migration would report a change.
  - Seeding the file once leaves later role changes unapplied.
  - Hermes has no environment variable for any of these keys: `config.yaml` is "the single source of truth".
- **Managed scope** pins only the keys the deployment depends on and leaves everything else to Hermes.
- **What would change it:** Hermes dropping managed scope, which is marked v1.

**5. Strata as a `custom` provider, with the key in `OPENAI_API_KEY`.**
- `custom` is the documented path for a self-hosted server. Strata's `lmstudio` config breaks on v0.23.1 (see above).
- `OPENAI_API_KEY` with `OPENAI_BASE_URL` is a pair Hermes strips from every tool subprocess. Bound together, the key goes
  only to Strata's origin.
- A name of our own would sit in every shell the agent opens.

**6. No `trusted_proxies`.**
- **Its cost:** cookies without `Secure`, and one login rate limit shared by every client.
- **Pinning socat's address** would need a fixed subnet for `hermes-internal`. That adds a host route that could shadow a
  LAN range.
- **Trusting the `traefik` network** would let every container on it supply `X-Forwarded-*`.
- **What would change it:** a dedicated network shared only by Traefik and Hermes, which would mean a Traefik role
  change.

**7. Image tags.**
- **Hermes: `stable`, floating.** It moves "only on a published release". Diun reports new digests, and `dcup` applies
  them.
- **Squid: the `7.2-26.04` track.** It keeps the config's Squid version; Canonical supports it to 05/2031. `latest`
  could jump a major version.
- **socat: `latest`.** Its command line is stable.

**8. Limits: 4 GB of memory, 2 CPUs, 1 GB of shared memory.**
- **Memory protects Strata [I].** Strata's 59 GB is the largest resident process on the host. A runaway Chromium could
  otherwise make the kernel's OOM killer pick Strata. A memory limit keeps an OOM inside Hermes's cgroup.
- **CPUs protect Strata's decode.** It runs a CPU pool on the same 24 vCPUs.
- The values are the docs' own example (docker.md:496-500).

**9. Named profiles get the model key from a managed `.env` (owner, 2026-12-10: "if ansible can configure it, i want it
to").** The owner made a profile, `igen`. It was pinned to Strata but refused every message, having no key.
- **The alternatives:**
  - The profile's own `.env`, where Hermes's error says to put the key. Hermes owns that file, and each new profile would
    need the step again.
  - `model.api_key` in the managed `config.yaml`. That file is 0644, and `hermes config get` would print the key.
- **A managed `.env`** covers every profile with one file. Hermes merges it into each profile's keys, last
  (agent/secret_scope.py, `build_profile_secret_scope`), in v0.23.6 and in v1.0.0 **[source]**. A comment in the image's
  `docker/stage2-hook.sh` says upstream reverted that merge. It's out of date: commit `b543b1053c` restored it on
  2026-09-30.
- **Its cost:** a command the agent runs can read the key from the file. Before, only the gateway's environment held it.
- **What would change it:** Hermes giving named profiles the container's environment.

**10. Pictures go to Strata as they are (owner, 2026-12-11: "enable it", after asking whether Qwen3.8 reads images).** Strata
reads pictures on the CPU since then (`strata_vision: cpu`, `research/strata-host/README.md`, "Pictures").
- **Why Hermes needs telling:** it sends pixels only to a model it knows can see (`agent/image_routing.py`,
  `decide_image_input_mode`, v0.23.6). It asks `model.supports_vision`, then models.dev, the Nous catalog and an Ollama probe,
  and none of those knows `strata`.
- **The alternative, the default:** a picture goes to `vision_analyze`, whose auxiliary model is again Strata. It describes the
  picture, and the answer comes from the description: a second call, and what the description leaves out is lost.
- **What it costs:** tool results carry pictures too, such as the browser's screenshots, since `_accepts_tool_result_images`
  (`tools/vision_tools.py`) falls back on the same key. Strata reads pictures in tool messages (`serve/frontend.py`), each one
  a few seconds on the CPU.
- **How:** `hermes_agent_model_supports_vision: true`, written as `supports_vision` of that model in the managed config.
- **What would change it:** Strata's reader turned off. Every message with a picture would then fail at Strata, so the two
  settings go together, and the playbook's comments say so.

**11. A fast agent on ZINC, picked by the owner or handed work by the others (owner, 2026-12-31: "for when I want a faster
one and for the strata one to use to do easier/faster tasks").** ZINC on htpc-01 writes 217-225 tok/s with Qwen4-35B-A3B, and
Strata here 42-49 with the bigger Qwen3.8-Flash-Next. Measured in a lab with a real Squid and stand-ins for both servers, on v1.0.7, and the role's own test on v1.1.2 as well.
- **The model left the managed config.** A managed pin holds for every agent, so while `model.*` was pinned no agent could have
  another model. The managed config names the servers now, and each agent's own config names its server, set by the role with
  `hermes config set`. This changes decision 4 for one section: the role writes to Hermes's own file, through Hermes.
- **An environment default doesn't do it.** `HERMES_INFERENCE_PROVIDER` gives an agent without a model the server, and an empty
  model name: 404.
- **Handing over is `profile_routes`,** from Hermes's official `advanced-delegation` plugin. The delegating model picks the fast
  agent or itself per task, and has to name one of them (measured below).
  - `delegation.provider` with `delegation.model` needs no plugin, but then every delegated task goes to the smaller model.
  - `model_map`, from the same plugin, names models and not agents, so ZINC would be set up twice.
- **Strata takes over when ZINC is away,** which is whenever htpc-01 sleeps or its card is ComfyUI's or a game's. In the
  lab it took 4 s at a 502, and 16 to 21 s with no machine at the address. With Squid's own `connect_timeout` of a minute, a machine that had just
  gone took over a minute: hence the 5 s in `squid.conf`.
- **Why every delegated task has to name someone.** Measured on media-01, 2026-12-31, with Strata's Qwen3.8-Flash-Next: six small
  jobs to delegate, four easy and two hard, once for each setting of `profile_routes`. It is one run each, so a tendency.

  | `default` | Easy jobs that went to `fast` | Hard jobs kept on Strata |
  | --- | --- | --- |
  | unset: Strata, when nobody is named | 2 of 4 | 2 of 2 |
  | `fast` | 4 of 4 | 0 of 2 |
  | a name that is no route: the plugin refuses, and the model names one | 4 of 4 | 2 of 2 |

  In the third row the model named nobody in four of the six at first. A refusal costs it a few seconds.
- **With the real ZINC,** on the day of the deployment: `fast` did four of five jobs with known answers right, among them one of
  16 file reads in a row (26 s) and the repair of a script with three bugs (21 s). In the fifth it gave `searxng.org` for
  `docs.searxng.org`. Strata's agent got the same four right, in 35-44 s each against 16-26 s. So on short jobs
  `fast` was about twice as fast, not four to five times: a good part of both is the start of Hermes's command line, which a chat
  in the Webapp doesn't have **[I]**. ZINC wrote at 235 tok/s on average, and a task handed over came back after 2-4 s.
- **Four things would have gone wrong without a word:**
  - Hermes drops a request after 180 s of silence, unless the server is local, and a name with dots isn't. ZINC needs about 71 s
    after an unload and 212 s for a full window. `HERMES_STREAM_STALE_TIMEOUT=900` covers it.
  - For this model name, Hermes's catalog has a window of 131,072. The role gives 1,048,576.
  - A key in a variable of our own naming is in the environment of every command the agents run. `HERMES_CUSTOM_<NAME>_API_KEY`
    isn't.
  - A server entry named `main` works as an agent's own server, but not as a fallback: Hermes takes the word for whichever server
    is in use. `hermes fallback check --live` calls such an entry ready.
- **What it costs:** one more exception in the fence. It reaches everything that htpc-01's Caddy serves, which is ComfyUI's page
  and ZINC.

## Ruled out

- **iron-proxy and Hermes's Docker terminal backend:** both drive a Docker daemon, which means the Docker socket and root
  on media-01.
- **Host firewall rules in `DOCKER-USER`:** Hermes would still need the `traefik` network for Strata and the UI, and
  through Traefik it reaches every media-01 service.
- **Strata's `strata connect hermes` config:** see "Connecting to Strata".
- **The API server with Open WebUI, or chat-app bots:** not the owner's interface.
- **The dashboard:** see decision 3.
- **Templating Hermes's own `config.yaml`:** see decision 4.

## Measured on media-01 (2026-11-16)

Hermes v0.23.1 (`stable`), Squid 7.2 (`7.2-26.04_edge`), socat (`latest`), on Strata 0.2.13 serving
`qwen3.8-flash-next-iq3_s` at 131,072 tokens.
- **The deploy:** the first `--tags hermes` run gave `ok=39 changed=7 failed=0`, the second `changed=0`. Strata stayed
  `healthy` with 0 restarts.
- **The managed config:** all eight pinned keys read back through `hermes config get`, among them `model.provider`
  `custom`, `model.base_url` `http://strata:8080/v1`, `model.context_length` `131072` and `web.keyless_fallback`
  `false`.
- **The fence,** from inside `hermes`:

  | Check | Result |
  | --- | --- |
  | `curl --noproxy '*'` to `https://example.com` | exit 6, the name does not resolve |
  | `curl --noproxy '*'` to `https://1.1.1.1` | exit 7, no route |
  | Through Squid: `https://example.com` | 200 |
  | Through Squid: `http://172.17.0.1/` | 403 |
  | Through Squid: `https://open-webui.<domain_name>/` | CONNECT refused, 403 |
  | Through Squid: `http://strata:8080/health` | 200 |
  | Through Squid: SearXNG `/search?format=json` | 200 |

- **The agent,** in one-shot `hermes chat -Q -q` runs:
  - "pong" came back in 22 s, which shows the model path and streaming both work through Squid;
  - `web_search` returned `https://searxng.org/` in 11 s, through SearXNG;
  - "Example Domain" came back in 40 s. The reply described the page's DOM, which fits the browser, but `-Q` does not
    show which tool ran.
- **The route:** `https://hermes.<domain_name>/` answered 302 to sign-in with a valid certificate, through `--resolve`
  to media-01 before NIM's sync.
- **Hermes's own config.yaml (2026-11-16 and 2026-11-20):** the first bulk save broke it, as described in "Who owns the
  config".
  - In a scratch `HERMES_HOME`, `save_config(load_config())` on the last good copy reproduced the break at line 82.
  - The same copy with `model:` removed stayed valid through two saves.
  - Deployed, the helper repaired the live file. Two bulk saves then left it parsing, with `model: {}` inline. The second
    `--tags hermes` run gave `changed=0` ("kept: inline").
  - That run's pull also moved the floating `stable` tag to Hermes v0.23.3.
- **A named profile (2026-12-10, v0.23.6):** one message to `igen`, sent the same way twice. It was refused for want of a
  key before the managed `.env` was mounted, and answered "pong" after.

## Open questions (unmeasured)

- **The Webapp's WebSocket through Traefik.** Traefik v3's 60 s `readTimeout` covers reading a request, and Open WebUI's
  sockets on the same Traefik suggest it does not cut upgraded connections **[I]**.
- **Strata's parallel slots.** Hermes, Claude Code and any other client share them, so delegated subagents may queue.
- **Compaction time.** A summary on Strata, a thinking model, against Hermes's 300 s floor
  (configuration.md:1122, 1182-1185).
- **An anonymous Nous identity.** Whether Hermes creates one, and what it contacts.

## Sources

- **Hermes Agent at tag `v0.23.1`:**
  - Under `website/docs/`: user-guide/docker.md, desktop.md, configuration.md, managed-scope.md, security.md,
    egress/network-isolation.md, features/web-dashboard.md, features/browser.md, features/web-search.md;
    integrations/providers.md; reference/environment-variables.md, reference/cli-commands.md;
    getting-started/updating.md.
  - Source: Dockerfile, docker-compose.yml, hermes_cli/managed_scope.py, tools/environments/local_env_policy.py,
    agent/proxy_bypass.py, plugins/web/searxng/provider.py, plugins/web/_common.py.
  - The release notes for v0.21.6, v0.22.0, v0.23.0 and v0.23.1.
- **Strata at tag `v0.2.13`:** strata_cli/launch/harness.py, docs/DOCKER.md, docs/LLAMA_SWAP.md,
  docs/terminal-previews/launch-monitor-connect-hermes.txt.
- **canonical/squid-rock, branch `7.2-26.04`:** rockcraft.yaml, entrypoint.sh. Also the Docker Hub pages for
  `ubuntu/squid` and `alpine/socat`.
- **This repo:**
  - roles/docker_compose (all 16 files)
  - roles/docker_compose_traefik/templates/docker-compose-traefik.yaml.j2:11-13, 22, 58-61
  - roles/docker_compose_strata
  - files/docker-01/dashboard-services-manager/provider-config.yaml.j2:12-15
  - roles/docker_compose_diun/templates/diun.yml.j2:7, 9
  - research/strata-host/README.md
