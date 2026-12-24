# claude-01: an always-on Claude Code machine

claude-01 is VM 130 on vm-host-02. It runs Claude Code's Remote Control server, so Claude Code sessions are
started and continued from the Claude app (iPhone), the Mac's Claude app and claude.ai while the Mac is
closed. It is headless: no desktop, and no browser but the Playwright MCP server's. Computer use isn't available on Linux.

- **OS:** Ubuntu 26.04, cloned from template 1002 (`ubuntu-2604-cloudinit-template`).
- **Size:** 4 vCPUs (`cpu: x86-64-v3`), 8 GB ballooning down to 4 GB, a 64 GB disk on `pve_pool`.
- **Address:** 192.168.1.239, `claude-01.<domain_name>`, from the network inventory and its vault MAC.
- **HA:** an HA resource (`vm:130`, rule `ha-group-claude`). It runs on vm-host-02, fails over to
  vm-host-01, and never runs on nas-host-01.
- **Monitoring:** the fleet baseline (`configure_server`): beszel-agent, node_exporter (scraped by
  Prometheus's `node` job), geerlingguy.security, unattended-upgrades.

## How it is built

| Playbook | Tag | What it does |
| --- | --- | --- |
| `playbook-pve-template-ubuntu-2604.yaml` | (none) | Template 1002 from the Ubuntu 26.04 cloud image. Root on vm-host-02 only for the disk import; the rest goes through the PVE API token |
| `playbook-prod-proxmox-cluster.yaml` | `pve_api_role` | The token's PVE role, `Ansible`, including `VM.Clone`, set as root on the designated runner |
| `playbook-prod-proxmox-cluster.yaml` | `ha` | `vm:130` and `ha-group-claude` |
| `playbook-claude-01.yaml` | `vm` | Clone, size, cloud-init, MAC, disk and start, through the token, on whichever node holds the VM |
| `playbook-claude-01.yaml` | `claude` | Claude Code from Anthropic's apt repo, the `claude` account, the Remote Control user unit |
| `playbook-claude-01.yaml` | (none) | Docker and mise, for Claude to run this repo; your shared Claude settings and `CLAUDE.md`; Claude's own mise and git dotfiles. Only a full run applies them |
| `playbook-claude-01.yaml` | `playwright_mcp` | The Playwright MCP server's container, and its entry in Claude's config |
| `playbook-claude-01.yaml` | `baseline` | `configure_server` |
| `playbook-claude-01.yaml` | `rc_restart`, `reboot`, `failover_test`, `failover_away`, `failover_home` | On demand only (`never`); see "Checks" |

Host values live in `ansible/host_vars/claude-01/vars.yaml`. The template's ID and name are in
`group_vars/prod_proxmox_cluster`, because two playbooks read them.

Play 1 runs on vm-host-02, the VM's home, but reads which node holds the VM from the cluster's
resource list and sends its reads and updates there: `qm` reads only its own node's configs, and
community.proxmox sends an update to the node it is given. So it converges claude-01 on vm-host-01
too, while vm-host-02 is in maintenance. With vm-host-02 down, it can't run at all.

## Accounts

- **`services`** (`ansible_user`) is the playbooks' account, with passwordless sudo, as on every
  host.
- **`claude`** is the account Claude Code runs as. It has no password and no sudo, and logs in with the
  keys the fleet trusts (your GitHub keys and the Blink, ideapad_3, ServerCat and Steam Deck keys).
  Packages and system state belong to the playbook. A Claude that could sudo would drift the machine
  by hand.
  - It is in the `docker` group, to run `nix/scripts/nix-shell.sh`. Docker runs as root and does what anyone in
    that group asks, so Claude can take full control of claude-01 through it. Having no sudo keeps ordinary
    commands from changing the machine. It doesn't stop a session that sets out to.
  - Its sessions run under the account's user manager, which keeps the groups it started with. After adding
    `claude` to a group, reboot (`--tags reboot`). A new VM doesn't need that: the playbook adds it to `docker`
    before that manager first starts.

## Remote Control

The server is `claude remote-control`, run by claude's systemd user unit `claude-remote-control.service`
inside the tmux session `claude-rc`, in `~/Projects`. Lingering is on, so it starts at boot with nobody
logged in. It makes outbound HTTPS connections only and listens on no port.

The unit starts tmux; inside it, `/usr/local/bin/claude-rc-loop` restarts the server whenever it
exits. In server mode it exits by itself after about 10 minutes without network, and before a login
it exits at once. The loop's backoff is 5 s, doubling to 300 s, and goes back to 5 s after a run longer
than 10 minutes. Every exit is logged:

    journalctl -t claude-rc

**A restart keeps the sessions.** Running `claude remote-control` again in the same directory brings
back every session it was serving, for about four hours after the stop. That holds for a unit
restart (SIGTERM) and for a reboot as well as for Ctrl+C. Two rules protect it:
- **Always the same directory.** The unit's `-c ~/Projects` is that directory.
- **Never `--no-create-session-in-dir`.** With it, a stop archives the server's sessions.

A restart loses only what was in flight: a running turn, a command Claude had started.

**Where sessions start:**
- **The Claude app:** Code → Devices → claude-01 → a folder.
- **claude.ai/code:** the environment selector, under Remote Control.
- **The Mac's Claude app:** it starts and continues the same sessions as the iPhone. After a reboot of
  claude-01 the iPhone reconnects at once, and the Mac app only after a delay.

**Updates:** `claude-code` comes from Anthropic's stable apt channel. The key's fingerprint,
`31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE`, is asserted before apt trusts it. unattended-upgrades
covers the repo (`origin=Anthropic,codename=stable`). After an upgrade, new sessions start on the new
version without a restart. The server itself moves to it at its next restart.

**Your shared settings and global `CLAUDE.md`** come from the dotfiles repo, under `claude/`. Root has its own clone in
`/opt/dotfiles`, so `claude` can read both and edit neither:
- `/etc/claude-code/managed-settings.json` is a link to the settings. The dotfiles' linker makes it (`--only root`), because
  root has the `workstation` label. Claude Code looks nowhere else for them.
- `~claude/.claude/CLAUDE.md` is a link to yours. That folder is Claude's own, so it could replace the link. A full run puts
  it back.

A change arrives with a push and a full run, or a pull in `/opt/dotfiles`. Claude Code starts without the settings, and
doesn't say so, when it can't read them, so a run fails if `claude` can't read one of the two files. What the settings don't
cover is yours to set in `~claude/.claude/settings.json`.

**Claude's own dotfiles** are its own clone of the dotfiles repo, `~claude/dotfiles`, with only `mise` and `git` linked
from it (`link_dotfiles.fish --apps mise,git`). Its labels, in `~claude/.config/dotfiles/labels`, are `claude` and
`gh-credential`:
- **git:** your `gitconfig`, `gitconfig.user` and `gitignore`, so Claude's commits carry your name and email. Your
  `gitconfig` includes `~/.gitconfig.local` last, and the `gh-credential` label links one that sends github.com to gh's
  sign-in and turns your `store` helper off there. Don't run `gh auth setup-git`: it would write into `~/.gitconfig`, a
  link into the clone.
- **mise:** your base list and Claude's own, `mise/dotfiles.claude/config/mise/conf.d/claude.toml`. That file sends new
  `mise use -g` tools to itself, through the link into the clone, and mise installs them at once. Keeping one is a commit
  and push in `~claude/dotfiles`.

A full run resets the clone to GitHub: a change that isn't committed is discarded, and a commit that isn't pushed stops
the run, because the reset would drop it. The restart loop puts mise's shims first on `PATH`
(`mise activate bash --shims`), so sessions, their commands and MCP servers find the tools. A shim fails in a folder whose
mise config isn't trusted. On a rebuilt VM, nothing in the two lists is installed until `mise install` runs as `claude`.

## The Playwright MCP server

Claude's sessions drive a headless Chromium through it. It is the container `playwright-mcp`, deployed by the
`docker_compose` role from `ansible/files/claude-01/docker-compose-playwright-mcp.yaml`. Claude's user config
(`~claude/.claude.json`) points every session to it, at `http://127.0.0.1:8931/mcp`. A session that was already running
gets it when it is restarted.

- **It has no login.** It listens on loopback only, and anything on claude-01 can use it.
- **It uses the host's network,** so it opens what a session serves on `localhost`, and everything claude-01 reaches on
  the LAN and the tailnet.
- **Each session gets a browser of its own,** with an empty profile: no sign-ins, and nothing kept when it ends.
- **Files** (screenshots, page snapshots, console logs) go to `/opt/docker-compose/playwright-mcp/`, one folder per
  session. Only `claude` and root can read them. Nothing cleans them up. The server sees no other folder of the machine,
  so it can't upload a file from a project unless it is copied there first.
- **Updates:** the image is `latest`, pulled by each run of the tag.

## One-time sign-ins

Each runs in an ssh session as `claude`. Nothing on the machine holds a browser session.

    ssh -t claude@claude-01 claude auth login        # open the URL elsewhere, paste the code back
    ssh -t claude@claude-01 tmux attach -t claude-rc # answer the trust prompt and "Enable Remote Control?"
    ssh -t claude@claude-01 gh auth login            # a one-time code entered at github.com/login/device

Detach from tmux with `Ctrl-b d`. The trust question opens with "No, cancel" selected: move to "Yes, I
trust this folder" before you press Enter.

## Checks

    sudo journalctl -t claude-rc -n 20                                    # restarts and why
    sudo -u claude tmux capture-pane -p -t claude-rc | tail               # the server's own screen
    sudo systemctl --machine=claude@ --user status claude-remote-control  # the unit
    sudo -iu claude claude doctor </dev/null | grep managed-settings.json # "Claude Code still reads it"
    sudo -u claude git -C /home/claude/dotfiles status --short --branch  # Claude's dotfiles: anything not pushed?

`systemctl is-active` alone is not health here: a tmux that started and a server that exited look
alike. Read the pane or the journal.

The on-demand plays:
- **`--tags rc_restart`** restarts the unit, which sends SIGTERM as a shutdown does.
- **`--tags reboot`** reboots claude-01.
- **`--tags failover_test`** puts vm-host-02 into `node-maintenance`, so claude-01 live-migrates to
  vm-host-01, then back. A ticker on claude-01 must keep running with no gap of 30 s or more. Measured
  gap: 2 s. Run it only while claude-01 is vm-host-02's only HA guest.
- **`--tags failover_away`** and **`--tags failover_home`** run its two halves on their own, without the
  ticker, so claude-01 stays on vm-host-01 in between: for example, to run `--tags vm` against it there.

## Traps

Each of these cost a run.

### Bun needs SSE4.2, and PVE's API default CPU lacks it

Claude Code is a Bun binary. On a VM created through the API with no `cpu` setting, it exits 134 with
"this CPU is missing SSE4.2 support, which Bun requires". The VM sets `cpu: x86-64-v3`, the model
docker-01 and homeassistant use while migrating between the same two nodes. Template 1002 sets
`x86-64-v3` too, which every node supports, so clones start with SSE4.2.

A CPU change on a running VM stays pending until the VM restarts. Play 1 reads `qm pending` and, only
when something is pending, restarts through the API with `state: restarted` without `force`. That is
PVE's reboot, which applies pending changes. With `force` it would be a reset, which doesn't.

### `proxmox_kvm` reports "changed" on every `update: true`

community.proxmox 2.0.0 reports `changed=True` on any update, whether or not anything differs. Play 1
reads `qm config` first, on the node that holds the VM, and runs each update only when the live config
lacks a declared line. `net` is one of the options plain `update` refuses, so the vault MAC goes
through `update_unsafe`, and that task is given nothing else.

### A `url` lookup crashes Ansible's worker on macOS

A lookup runs inside Ansible's forked worker on the controller. On macOS, a forked process that reaches
the system's network settings dies, and Ansible reports "A worker was found in a dead state". The
GitHub keys for cloud-init come from the `uri` module instead, which runs in a fresh process.

### Implicit fact gathering reaches the VM on a `--tags vm` run

Implicit fact gathering is tagged `always`. The plays that target claude-01 turn it off and gather facts
with a task tagged `claude` and `baseline`, so creating the VM doesn't need it to be reachable.

### Status 69 right after a restart

The first start after a unit restart can exit at once with status 69, and the next try 5 s later
connects. The loop exists for exactly this; there is nothing to fix.

## Memory and failover

vm-host-02 has 64 GB (about 62.6 GiB usable).
- **At every vm-host-01 reboot**, docker-01, network-01 and homeassistant move here. Their QEMU
  processes hold about 32 GiB, and the node itself about 5.4 GiB. With claude-01 at 8 GB that is about
  73%, under PVE's 80% ballooning target.
- **In the other direction**, claude-01 joins vm-host-01's guests at about 78%.
- **If the HA guests grow** past that line, PVE balloons claude-01 back toward 4 GB.

Live migrations use the Ceph network (`10.1.40.0/24`), not the LAN.
