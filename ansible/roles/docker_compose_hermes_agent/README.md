# docker_compose_hermes_agent

Deploys [Hermes Agent](https://github.com/NousResearch/hermes-agent) as a personal assistant behind an egress fence. Its
own Webapp is served through the host's Traefik behind a username and password. Its model is a self-hosted
OpenAI-compatible server. A second, faster one can have an agent of its own, to which the others hand easy work.

## Status: Production

## Required inputs

None has a default. The role's first tasks check them all before anything is written, and print no values.

| Variable | What it is | If it is wrong |
| --- | --- | --- |
| `hermes_agent_model` | A model id or alias the server lists at `GET /v1/models`. An alias outlives a switch to another model. | Every chat fails at the server. |
| `hermes_agent_model_base_url` | The server's OpenAI base URL, e.g. `http://strata:8080/v1`. | No model. Its host and port also become the proxy's first exception, so this is exactly what Hermes may reach there. |
| `hermes_agent_model_api_key` | The server's key, 16 or more letters and digits. | The server answers 401. Other characters fail the assert, because `templates/hermes-managed.env.j2` writes the value without quotes. |
| `hermes_agent_searxng_url` | A SearXNG instance with JSON output on. | No web search. Its host and port become the proxy's second exception, which opens everything served behind that host's reverse proxy (see "The fence"). |
| `hermes_agent_sign_in_username` | Letters and digits. | Fails the assert. |
| `hermes_agent_sign_in_password` | 20 or more letters and digits. | Fails the assert. |
| `hermes_agent_sign_in_secret` | 43 or more letters and digits. It signs the sign-in sessions. | Fails the assert. A changed secret signs everyone out. |

## Optional inputs

| Variable | Default | If it is wrong |
| --- | --- | --- |
| `hermes_agent_model_context_length` | unset: Hermes asks the server | Pins Hermes's window, in tokens (see "The window"). Larger than the server's, long chats fail at the server **[I]**. Smaller, Hermes compacts early. Under 64000 fails the assert: Hermes refuses smaller local windows. |
| `hermes_agent_model_supports_vision` | unset: Hermes asks its catalogs | `true` sends pictures to the model as they are (see "Pictures"). If the server can't read them, every message with a picture fails there. Unset, Hermes finds nothing about a self-hosted model in its catalogs, and the model describes each picture in a second call instead. Not a boolean fails the assert: from `-e`, pass it as JSON. |
| `hermes_agent_fast_model`, `hermes_agent_fast_model_base_url`, `hermes_agent_fast_model_api_key` | unset: no fast agent | The second server, with the same rules as the first (see "The fast agent"). One without the others fails the assert. With a wrong one, the main server answers in the fast agent's place, so nothing but the speed shows it. |
| `hermes_agent_fast_model_context_length` | unset: Hermes asks the server | As above. Give it when the server is often off: asked in vain, Hermes takes a window from its own catalog. |
| `hermes_agent_fast_model_supports_vision` | unset: Hermes asks its catalogs | As above. |
| `hermes_agent_fast_agent_name` | `fast` | The fast agent's name in the Webapp, and what the other agents call it. A new name creates a second agent, and the first one stays. |
| `hermes_agent_fast_agent_for` | `[default]` | The agents that may hand work to it. One that doesn't exist fails the run. One taken off the list keeps its setting: `hermes -p <agent> config set delegation.backend default` ends it. |
| `hermes_agent_fast_agent_description`, `hermes_agent_own_route_description` | see `defaults/main.yaml` | What those agents read when they choose between the fast agent and themselves. Too vague, and hard work goes to the smaller model. |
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
    hermes_agent_fast_model: qwen4-35b-a3b
    hermes_agent_fast_model_base_url: "https://fast-model-server.{{ domain_name }}/v1"
    hermes_agent_fast_model_api_key: "{{ fast_model_server_api_key }}"
    hermes_agent_fast_model_context_length: 1048576
    hermes_agent_fast_model_supports_vision: true
    hermes_agent_fast_agent_for: [default, igen, infrastructure]
  tags: hermes
```

## Agents and their models

An agent (Hermes also calls it a profile) has its own chats, memory, `SOUL.md` and `config.yaml`, and one gateway serves them
all.
- **The managed config names the servers,** as `providers.main-server` and `providers.fast-server`: address, key variable,
  window, pictures. It can't say which agent uses which, because what it pins holds for every agent.
- **Neither may be called just `main`.** In v1.0.7, Hermes takes `custom:main` for whichever server is in use, and a fallback to it
  fails with "provider not configured", while `hermes fallback check --live` calls it ready.
- **An agent's own `config.yaml` names its server,** as `model.provider: custom:main-server` with `model.default`. Without
  that, an agent sends the server an empty model name, and every message fails.
- **`tasks/agents.yaml` sets it,** with Hermes's own `config set`, and only where it differs:
  - an agent without a model gets the main one, and so does one with the model of Hermes's template (provider `auto`);
  - an agent on `custom:main-server` gets the current `hermes_agent_model`;
  - an agent that was given another server in the Webapp keeps it.
- **A new agent needs nothing.** Hermes copies the default agent's model into it.
- **To check one,** send it a message: `docker exec hermes hermes -p <agent> chat -Q -q "Reply with one word: pong"`. It
  runs in the gateway, as the Webapp's chats do.

## The fast agent

With the three `hermes_agent_fast_model*` settings, the role creates an agent on the second server. It serves two uses.
- **You pick it in the Webapp** when a quick answer matters more than the better model.
- **Other agents hand it work.** Those in `hermes_agent_fast_agent_for` get Hermes's official `advanced-delegation` plugin and
  the backend `profile_routes`, with two routes: the fast agent, and the agent itself. When such an agent delegates a task, it
  picks one by the two descriptions, and the task runs as that agent, with its model and `SOUL.md`.
- **A delegated task has to name one of the two.** The role sets the routes' `default` to a name that is none of them, and the
  plugin then refuses a task that names nobody, with the list of names. The model sends it again with a name. Without that,
  models forget to choose, and nothing shows it: with no default the plugin runs such a task on the delegating agent's own model,
  and with the fast agent as the default, hard work landed there too.
- **The main server takes over when the fast one doesn't answer** (`fallback_providers`), for a chat and for a task alike:
  about 4 s after the server refused, and about 20 s when no machine answers at its address. The agent has one try before that
  (`agent.api_max_retries: 1`), which is three connections, and Squid gives up a connection after 5 s (`connect_timeout`).
  Without a fallback, Hermes would repeat the request for several minutes.
- **After a chat has outgrown the main server's window,** the main server can't take it over as it is. Hermes then
  summarizes it first **[I]**.
- **Taking the settings out again leaves the agent behind,** without a server. `docker exec hermes hermes profile delete
  <agent> -y` removes it, with its chats and memory.
- **The plugin comes from GitHub,** through the fence, at the version Hermes's catalog names. Hermes updates it by itself.

## Patience

- **Hermes drops a request when the server stays silent for too long.** A server it takes for a local one gets 900 s, any other
  180 s (`agent/chat_completion_helpers.py`, v1.0.7 and v1.1.2). Then it sends the same request a second time.
- **A name with a dot in it isn't local to Hermes,** wherever it leads. A self-hosted model can need longer than 180 s before
  its first word: a long prompt has to be read, or the model loaded.
- **So the compose file sets `HERMES_STREAM_STALE_TIMEOUT` to 900** for every server. The per-server setting,
  `providers.<name>.stale_timeout_seconds`, had no effect on a server with a name of its own in v1.0.7: Hermes looks it up as
  `custom`.
- **What that costs:** when a server's machine dies in the middle of an answer, Hermes notices after 15 minutes. A server that
  is off, or that refuses, is noticed within seconds.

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
- **What tells it:** `hermes_agent_model_supports_vision`, written as `supports_vision` of that model in the managed config.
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
  2. allow the fast model server's, if there is one;
  3. allow SearXNG's host:port;
  4. deny every private, loopback, link-local, CGNAT and reserved address, matched on the resolved address;
  5. deny ports other than 80 and 443;
  6. deny CONNECT to anything but 443;
  7. allow the rest.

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
- **An exception on port 443 is wider than one service.** Squid allows `CONNECT <searxng host>:443` and cannot see inside
  the TLS tunnel. Any Host or SNI sent inside it reaches whatever else the reverse proxy on that host serves. The same goes
  for a fast model server with an https address.
- **This is not Ubuntu's default config, on purpose.** The default `squid.conf` includes `conf.d/`, and the
  `ubuntu/squid` image rewrites `conf.d/debian.conf` to `http_access allow localnet`. Included, that rule would allow
  every private address ahead of the denies.

## The managed config

`templates/hermes-managed-config.yaml.j2` is mounted read-only at `/etc/hermes/config.yaml`.
- **What it pins:** Hermes's managed scope lays these keys over its own `/opt/data/config.yaml`, leaf by leaf. They are
  the model servers (address, key variable, and each model's window and pictures if given), the Webapp, the search
  backend, keyless fallback off, and Chromium's proxy flag.
- **What it leaves alone:** everything else stays Hermes's own, including migrations and settings changed in the UI.
  That is why this role does not template `/opt/data/config.yaml`, which Hermes rewrites itself.
- **Changing a pinned key** means changing the role or the playbook and re-running. `hermes config set` refuses, and
  names the managed file.
- **A file that does not parse is ignored as a whole**, with only a warning in Hermes's log. After any change, read the
  values back: `docker exec hermes hermes config get providers.main-server.base_url`.
- **A change needs a restart.** A bind-mounted file keeps its inode, and Ansible's template writes by rename. The role
  restarts `hermes` when this file or the managed env changes, and `hermes-proxy` when `squid.conf` changes.
- **No secrets in it.** It's 0644. The key and the sign-in values reach the container as environment variables, and the
  key a second time in the managed env (see "The managed env").

## The managed env

- **The keys, the main server's URL and SearXNG's URL need a file.** One gateway serves every agent, and Hermes gives a named
  one none of these from the container's environment. It reads them from the agent's own `.env` and from the managed env,
  `/etc/hermes/.env`, which wins. So the role mounts `templates/hermes-managed.env.j2` there, read-only.
- **Without a key,** a named agent refuses every message, and names the variable it misses.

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
  `HERMES_DASHBOARD_BASIC_AUTH_PASSWORD` and `_SECRET` from every `terminal` and `execute_code` subprocess, and every
  name of the shape `HERMES_CUSTOM_<NAME>_API_KEY`. A variable named by the deployment, such as `STRATA_API_KEY`, would not be
  stripped. That is why the main key travels as `OPENAI_API_KEY`, bound to its origin by `OPENAI_BASE_URL`, and the fast
  server's as `HERMES_CUSTOM_FAST_API_KEY`.
- **The limit:** a command the agent runs can still read the keys from `/etc/hermes/.env`, and the gateway's environment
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

`ansible/tests/README.md` has the commands.
- `tests/test.yml`: what the role renders and refuses, with a scratch directory for the host. It starts nothing.
- `tests/agents.yml`: the whole role with the real Hermes and Squid, and stand-ins for both model servers: which server each
  agent reaches, the hand-over, the keys, a second run, and the fast server being away.

## Not done here

- **No backup of `/opt/data`:** Hermes's memories, sessions and skills. The caller has to provide one.
- No dashboard, no API server, no chat-app platforms, no metrics.
