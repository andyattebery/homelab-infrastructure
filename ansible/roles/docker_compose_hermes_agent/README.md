# docker_compose_hermes_agent

Deploys [Hermes Agent](https://github.com/NousResearch/hermes-agent) as a personal assistant behind an egress fence. Its
own Webapp is served through the host's Traefik behind a username and password. Its only model is a self-hosted
OpenAI-compatible server.

## Status: Production

## Required inputs

None has a default. The role's first two tasks check them all before anything is written, and print no values.

| Variable | What it is | If it is wrong |
| --- | --- | --- |
| `hermes_agent_model` | A model id or alias the server lists at `GET /v1/models`. An alias outlives a switch to another model. | Every chat fails at the server. |
| `hermes_agent_model_base_url` | The server's OpenAI base URL, e.g. `http://strata:8080/v1`. | No model. Its host and port also become the proxy's first exception, so this is exactly what Hermes may reach there. |
| `hermes_agent_model_api_key` | The server's key, 16 or more letters and digits. | The server answers 401. Other characters fail the assert, because the value goes into the shared `.env` unquoted. |
| `hermes_agent_searxng_url` | A SearXNG instance with JSON output on. | No web search. Its host and port become the proxy's second exception, which opens everything served behind that host's reverse proxy (see "The fence"). |
| `hermes_agent_sign_in_username` | Letters and digits. | Fails the assert. |
| `hermes_agent_sign_in_password` | 20 or more letters and digits. | Fails the assert. |
| `hermes_agent_sign_in_secret` | 43 or more letters and digits. It signs the sign-in sessions. | Fails the assert. A changed secret signs everyone out. |

## Optional inputs

| Variable | Default | If it is wrong |
| --- | --- | --- |
| `hermes_agent_model_context_length` | unset: Hermes asks the server | Pins Hermes's window, in tokens (see "The window"). Larger than the server's, long chats fail at the server **[I]**. Smaller, Hermes compacts early. Under 64000 fails the assert: Hermes refuses smaller local windows. |
| `hermes_agent_model_supports_vision` | unset: Hermes asks its catalogs | `true` sends pictures to the model as they are (see "Pictures"). If the server can't read them, every message with a picture fails there. Unset, Hermes finds nothing about a self-hosted model in its catalogs, and the model describes each picture in a second call instead. Not a boolean fails the assert: from `-e`, pass it as JSON. |
| `hermes_agent_image_tag` | `stable` | A tag that does not exist fails the pull. Versioned tags carry a `v`: `v0.23.1`. |
| `hermes_agent_squid_image_tag` | `7.2-26.04_edge` | A different Squid major version may reject `templates/squid.conf.j2`, and the proxy then restarts in a loop: Hermes has no way out. |
| `hermes_agent_socat_image_tag` | `latest` | — |
| `hermes_agent_subdomain` | `hermes` | The Webapp is served at `<subdomain>.<domain_name>`, which also becomes the Webapp's `public_url`. A different value is a different certificate. |

## Example

From the calling playbook, with the three sign-in values set in that host's `host_vars`:

```yaml
- role: docker_compose_hermes_agent
  vars:
    hermes_agent_model: strata
    hermes_agent_model_base_url: http://strata:8080/v1
    hermes_agent_model_api_key: "{{ strata_api_key }}"
    hermes_agent_searxng_url: "https://searxng.{{ domain_name }}"
    hermes_agent_model_supports_vision: true
  tags: hermes
```

## The window

Hermes's window is the server's, unless `hermes_agent_model_context_length` pins another.
- **Unpinned, it follows the server.** At each new chat, Hermes reads the model's `context_length` from the server's
  `GET /v1/models` (`agent/model_metadata.py`, in v0.23.1 and v1.0.0). It caches that for up to 5 minutes. So a server
  that loads another model needs no change here.
- **An open chat may keep the window it started with** until Hermes restarts.
- **A chat started while the server is down assumes 256K.** Should that be more than the server takes, the server
  refuses the chat once it is too long. Hermes then summarizes it and tries again.
- **A window under 64,000 tokens stops it.** Hermes then refuses every new chat, whoever set the window.
- **To check,** read the one line Hermes logs when it starts: `Model context warmed: <model> -> <tokens> tokens`.
  `(detected)` after it means the server was asked, and `(config)` that it's pinned. The line is in
  `/opt/data/logs/gateway.log`; `docker logs` gets only warnings and errors.

## Pictures

Hermes sends a picture to its model as it is only when it knows the model reads pictures (`agent/image_routing.py`,
v0.23.6).
- **What tells it:** `hermes_agent_model_supports_vision`, written as `model.supports_vision` in the managed config.
  Without it, Hermes looks the model up in its catalogs, which don't know a self-hosted one.
- **Without it,** a picture goes to `vision_analyze` first. Its auxiliary model, the same model unless one is configured,
  describes the picture, and the answer comes from that description: a second call, and whatever it leaves out is lost.
- **With it, tool results carry pictures too,** such as the browser's screenshots (`tools/vision_tools.py`,
  `_accepts_tool_result_images`). The server has to read pictures in tool messages as well as in user messages.
- **The server must read pictures,** or every message that carries one fails there. Set this together with the server's
  own setting.

## The fence

The agent's `terminal` tool has no URL guard. The local Chromium reaches whatever the terminal reaches. A web page can
talk the agent into running a command. So nothing Hermes itself does keeps it off the LAN, and the fence is Docker's:

```text
 browser ─https─▶ Traefik ─(traefik)─▶ hermes-web (socat :9120) ─(hermes-internal)─▶ hermes :9120
 internet ◀─(traefik)─ hermes-proxy (Squid :3128) ◀─(hermes-internal)─ hermes (HTTP(S)_PROXY, chromium --proxy-server)
```

- **`hermes` is on `hermes-internal` only.** The network is `internal: true`, so it has no route out. A command that
  ignores the proxy reaches nothing. That part is structural.
- **`hermes-proxy` is the only way out.** It runs Squid with this role's own complete `squid.conf`. Its rules, in order:
  1. allow the model server's host:port;
  2. allow SearXNG's host:port;
  3. deny every private, loopback, link-local, CGNAT and reserved address, matched on the resolved address;
  4. deny ports other than 80 and 443;
  5. deny CONNECT to anything but 443;
  6. allow the rest.

  A name that resolves to a LAN address is refused, whatever it is called.
- **`hermes-web` carries Traefik's traffic in**, as plain TCP on 9120. This way the Traefik role needs no change.
- **Squid keeps no pid file** (`pid_filename none`). With one, Squid refuses to start while the file names a running process,
  and a container's `/run` outlives a restart. When the host goes down, the image's supervisor (pebble) can kill Squid before
  it deletes the file. If the number in it is in use at the next start, as one of pebble's own threads can be, Squid never
  comes up, while the container still shows as running.
- **Hermes's own model calls honor the proxy variables**, through its `NO_PROXY` matcher (`agent/proxy_bypass.py`).
  Commands it runs inherit them. Chromium is given `--proxy-server` in the managed config.
- **DNS gives no way out either.** Hermes's docs say an internal network still resolves external names. On the Docker
  engine this role was deployed with, the embedded DNS answers only container names there, so `example.com` does not
  resolve. Either way, a lookup gives no route.
- **The SearXNG exception is wider than one service.** Squid allows `CONNECT <searxng host>:443` and cannot see inside
  the TLS tunnel. Any Host or SNI sent inside it reaches whatever else the reverse proxy on that host serves.
- **This is not Ubuntu's default config, on purpose.** The default `squid.conf` includes `conf.d/`, and the
  `ubuntu/squid` image rewrites `conf.d/debian.conf` to `http_access allow localnet`. Included, that rule would allow
  every private address ahead of the denies.

## The managed config

`templates/hermes-managed-config.yaml.j2` is mounted read-only at `/etc/hermes/config.yaml`.
- **What it pins:** Hermes's managed scope lays these keys over its own `/opt/data/config.yaml`, leaf by leaf. They are
  the model (provider `custom`, id, base URL, key variable, and the window if one is given), the Webapp, the search
  backend, keyless fallback off, and Chromium's proxy flag.
- **What it leaves alone:** everything else stays Hermes's own, including migrations and settings changed in the UI.
  That is why this role does not template `/opt/data/config.yaml`, which Hermes rewrites itself.
- **Changing a pinned key** means changing the role or the playbook and re-running. `hermes config set` refuses, and
  names the managed file.
- **A file that does not parse is ignored as a whole**, with only a warning in Hermes's log. After any change, read the
  values back: `docker exec hermes hermes config get model.base_url`.
- **A change needs a restart.** A bind-mounted file keeps its inode, and Ansible's template writes by rename. The role
  restarts `hermes` when this file or the managed env changes, and `hermes-proxy` when `squid.conf` changes.
- **No secrets in it.** It's 0644. The key and the sign-in values reach the container as environment variables, and the
  key a second time in the managed env (see "Named profiles").

## Named profiles

Every profile runs on the same model server and SearXNG. A new one needs nothing set, in Hermes or in this role.
- **The settings reach it** through the managed config, which applies to every profile.
- **The key, its URL and SearXNG's URL need a file.** One gateway serves every profile, and Hermes gives a named one none
  of these from the container's environment. It reads them from the profile's own `.env` and from the managed env,
  `/etc/hermes/.env`, which wins. So the role mounts `templates/hermes-managed.env.j2` there, read-only, with
  `OPENAI_BASE_URL`, `OPENAI_API_KEY` and `SEARXNG_URL`.
- **Without the key,** a named profile refuses every message: "No API key for the custom endpoint in config.yaml
  (model.key_env): it reads OPENAI_API_KEY, which is not set for this profile".
- **To check one,** send it a message: `docker exec hermes hermes -p <profile> chat -Q -q "Reply with one word: pong"`. It
  runs in the gateway, as the Webapp's chats do.

## Hermes's own config.yaml

- **The trap.** At first boot, Hermes seeds `/opt/data/config.yaml` from its template. The template's `model:` block has
  three real keys, `default`, `provider` and `base_url`, and the managed config pins all three. Hermes v0.23.1's bulk
  save (any settings save from the Webapp, a connector install) drops every managed key, then writes the emptied block
  as a `{}` on its own line at column 0. The file no longer parses, and every later save is refused with "Your settings
  file … has a formatting error". Hermes keeps running on the newest good copy meanwhile, so nothing else shows it.
- **What the role does.** After `up`, the role waits for the boot migration's `_config_version:` stamp. It then runs
  `files/strip_pinned_model_section.py`.
- **What the helper removes.** A block-style `model:` section whose keys are all pinned under `model` in the managed
  file. It reads the pinned keys from that file, so a new pin needs no second edit. The broken `{}` form counts as
  removable.
- **What the helper keeps:**
  - an inline `model: {}`, which Hermes writes back after the next save and which parses;
  - a section holding any unpinned key, which a save cannot empty;
  - any shape it does not recognise.
- **What it preserves:** the file's mode and owner. It reports `changed` only when it removed something.
- **The test:** `cd ansible && .venv/bin/pytest roles/docker_compose_hermes_agent/tests/ -q`.

## Sign-in

- **The Webapp is the only UI.** The dashboard is not enabled, and the OpenAI-compatible API server stays off.
- **The Webapp is a shell.** A signed-in user can run commands in the container as Hermes's user, as the agent can.
- **The username and password** are Hermes's `HERMES_DASHBOARD_BASIC_AUTH_*` provider. The secret keeps sessions across
  restarts.
- **No `dashboard.trusted_proxies` is set.** The Webapp's peer is `hermes-web`, on a subnet Docker assigns.
  - Pinning that address would need a fixed subnet, and the host route it adds could shadow a LAN range.
  - Trusting the `traefik` network would let every container on it supply `X-Forwarded-*`.
  - The cost is that the session cookies are not marked `Secure`, and every client shares one login rate limit:
    10 attempts per minute. Login itself still works, because Hermes's redirects are relative paths **[I]**.

## Secrets

- **These variables are hidden from the agent's tools.** Hermes strips `OPENAI_API_KEY`, `OPENAI_BASE_URL`,
  `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` and `_SECRET` from every `terminal` and `execute_code` subprocess. A variable
  named by the deployment, such as `STRATA_API_KEY`, would not be stripped. That is why the key travels as
  `OPENAI_API_KEY`, bound to its origin by `OPENAI_BASE_URL`.
- **The limit:** a command the agent runs can still read the key from `/etc/hermes/.env`, and the gateway's environment
  from `/proc` **[I]**. The file is 0600, which keeps it from the host's other users, and Hermes's own file tools refuse
  anything named `.env`.
- **Approvals are not part of the fence.** Hermes's default `smart` approvals are judged by the model itself, and the UI
  can turn them off.

## Logs

- `docker logs hermes` and `/opt/data/logs/` hold conversation content. Read specific lines, never the whole log.
- `docker exec hermes-proxy pebble logs squid` shows Squid's `cache.log`. `docker logs hermes-proxy` shows only that it
  started or stopped. The access log is off, because it would hold the agent's browsing history.

## First start and updates

- **The first start** pulls ~1.1 GB. The image then seeds `config.yaml`, `.env` and `SOUL.md` in `/opt/data`, and syncs
  the bundled skills.
- **The image tag floats.** Diun reports new digests, and `dcup` pulls and recreates.
- **New images migrate Hermes's own `config.yaml`,** after taking timestamped backups. The managed file is untouched.

## Tests

- `cd ansible && .venv/bin/pytest roles/docker_compose_hermes_agent/tests/ -q`: the config.yaml helper.
- `tests/test.yml`: the role, with a scratch directory for the host. `ansible/tests/README.md` has the command.

## Not done here

- **No backup of `/opt/data`:** Hermes's memories, sessions and skills. The caller has to provide one.
- No dashboard, no API server, no chat-app platforms, no metrics.
