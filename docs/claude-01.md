# claude-01: an always-on Claude Code machine

claude-01 is VM 130 on vm-host-02. It runs Claude Code's Remote Control server, so Claude Code sessions are
started and continued from the Claude app (iPhone), the Mac's Claude app and claude.ai while the Mac is
closed. Nobody sits at it, and it has no monitor. Claude Code's sessions have the Playwright MCP server's browser. The Claude desktop
app runs beside them for the phone's chats, on a screen of its own (The desktop app, below). Computer use isn't available on Linux.

Claude changes, deploys and pushes the homelab from its clone of this repo, as it does from the Mac's (Working from here, below).

- **OS:** Ubuntu 26.04, cloned from template 1002 (`ubuntu-2604-cloudinit-template`).
- **Size:** 4 vCPUs (`cpu: x86-64-v3`), 8 GB ballooning down to 4 GB, a 64 GB disk on `pve_pool`.
- **Address:** 192.168.1.239, `claude-01.<domain_name>`, from the network inventory and its vault MAC; on the tailnet,
  `claude-01.<tailnet>` (Tailscale, below).
- **HA:** an HA resource (`vm:130`, rule `ha-group-claude`). It runs on vm-host-02, fails over to
  vm-host-01, and never runs on nas-host-01.
- **Monitoring:** the fleet baseline (`configure_server`): beszel-agent, node_exporter (scraped by
  Prometheus's `node` job), geerlingguy.security, unattended-upgrades.

## Working from here

You tell Claude what to change, from the phone, claude.ai or the Mac's Claude app, in a session that starts in this repo's folder
(Remote Control, below). It edits the clone, deploys, checks, and offers a commit; your yes also pushes it. The Mac works the same way. What
one of the two has deployed and not pushed, a run from the other would take back out: `AGENTS.md`, "Two machines deploy from this repo".

**What only the Mac can do:**
- **Runs that restart a Proxmox node, or claude-01 itself:** they would cut claude-01 off in the middle.
- **eta,** which doesn't have claude-01's key, by your choice.
- **The Mac itself and what is plugged into it:** `playbook-macbook-pro-01.yaml`, `playbook-surface-duo.yaml` and
  `talos/scripts/flash-sd.sh`.
- **The notes' pairing,** `playbook-sync-project-notes.yaml`: it sets up the Mac's own Syncthing too.
- **What writes to 1Password,** where claude-01's account can only read: `network-inventory/add_host.sh`, `nix/scripts/add-host.sh`
  and `host-age-key.sh`, `ansible/scripts/op_create_wireguard_item.sh`, `talos/scripts/store-secrets.sh`, a new vault password.
- **What needs sops:** a change to `nix/secrets/secrets.yaml.tpl` or `.sops.yaml`.
- **The Talos cluster, the Turing Pi's flashing and Pi images:** the cluster's secrets (`talos/generated/`) and the images are only
  on the Mac, and `nix/scripts/build-image.sh` builds for arm64.
- **Flake updates** (`nix/scripts/update.sh`): on Linux, nix-shell.sh's container leaves root's files in the clone.
- **A new host's first run,** until claude-01's key is on it, and repairs while claude-01 or the cluster under it is down.

**After a pull,** this names what else has to follow, from the clone's root:

    git diff --name-only ORIG_HEAD HEAD -- '*.tpl' 'ansible/requirements.*'

- **`ansible/requirements.yaml`:** from `ansible/`, `.venv/bin/ansible-galaxy install -r requirements.yaml`. For `requirements.txt`,
  `mise run --skip-tools bootstrap` there.
- **A `vault.yaml.tpl`:** fill that folder's vault again and check it (1Password and the vault password, below).
- **`nix/secrets/vars.nix.tpl`:** fill `vars.nix` again (The NixOS hosts, below).

**A rebuilt claude-01** has a clone with Ansible after its full run. Then fill every vault and `vars.nix`, and do the one-time
sign-ins and the desktop app's.

## How it is built

| Playbook | Tag | What it does |
| --- | --- | --- |
| `playbook-pve-template-ubuntu-2604.yaml` | (none) | Template 1002 from the Ubuntu 26.04 cloud image, and every template kept out of the backup jobs. Root on vm-host-02 only for the disk import and the jobs; the rest goes through the PVE API token |
| `playbook-prod-proxmox-cluster.yaml` | `pve_api_role` | The token's PVE role, `Ansible`, including `VM.Clone`, set as root on the designated runner |
| `playbook-prod-proxmox-cluster.yaml` | `ha` | `vm:130` and `ha-group-claude` |
| `playbook-claude-01.yaml` | `vm` | Clone, size, cloud-init, MAC, disk and start, through the token, on whichever node holds the VM |
| `playbook-claude-01.yaml` | `claude` | Claude Code from Anthropic's apt repo, the `claude` account, the Remote Control user unit |
| `playbook-claude-01.yaml` | (none) | Docker and mise, for Claude to run this repo; your shared Claude settings and `CLAUDE.md`; Claude's own mise and git dotfiles, its gh sign-in, its clone of this repo with Ansible set up in it, 1Password's CLI with claude-01's token and the vault password, claude-01's ssh key with Claude's ssh config, RackPeek, Home Assistant and UniFi for Claude, Syncthing for the notes and Claude's memory, Tailscale, and the Claude desktop app in an account of its own. Only a full run applies them |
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

- **The login user** (`ansible_user`, from `host_usernames` in `group_vars/all`) is the playbooks' account, with
  passwordless sudo, as on every host.
- **`claude`** is the account Claude Code runs as. It has no password and no sudo, and logs in with the
  keys the fleet trusts, the same as `ansible_user` on the fleet's hosts: `ssh_authorized_keys_present` in `group_vars/all` (Blink,
  claude-01's own, ideapad_3, the Mac, ServerCat, Steam Deck), through the `ssh_authorized_keys` role, which also takes the
  keys on `ssh_authorized_keys_absent` off.
  Packages and system state belong to the playbook. A Claude that could sudo would drift the machine
  by hand.
  - It is in the `docker` group, to run `nix/scripts/nix-shell.sh`. Docker runs as root and does what anyone in
    that group asks, so Claude can take full control of claude-01 through it. Having no sudo keeps ordinary
    commands from changing the machine. It doesn't stop a session that sets out to.
  - Its sessions run under the account's user manager, which keeps the groups it started with. After adding
    `claude` to a group, reboot (`--tags reboot`). A new VM doesn't need that: the playbook adds it to `docker`
    before that manager first starts.
- **`claude-desktop`** is the account the Claude desktop app runs as. It has no password, no sudo, no Docker and none of Claude's keys,
  because the app's browser opens whatever page a chat asks for. It is in the group `tss`, which may use the TPM. The keys that log in
  to `claude` log in to it, too. So does the key that Screens and ServerBox on your phone use (Home Lab › "SSH Key - Screens"),
  which is on no other account.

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

**Claude Code's sign-in ends 28 days after it was made,** and using it doesn't extend it. Remote Control then stops. To see the date, and
to renew it:

    sudo -iu claude claude auth status --text | grep Sign-in
    ssh -t claude@claude-01 claude auth login        # then, on the Mac: playbook-claude-01.yaml --tags rc_restart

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
cover is yours to set in `~claude/.claude/settings.json`. What only this machine needs is in a file of its own beside your settings
(RackPeek, Home Assistant and UniFi, below).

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
mise config isn't trusted. On a rebuilt VM, only `uv` of the two lists is installed, for UniFi's plugin (below), until `mise install`
runs as `claude`.

**gh** is signed in by the playbook, for git's pushes to GitHub, with a fine-grained token made for claude-01: this repo and the
dotfiles, Contents read and write. It comes from 1Password's Home Lab › `Github - Tokens` › `PAT` › `claude-01`, through
`host_vars/claude-01/vault.yaml`. claude-01 has no credential store, so gh keeps it in `~claude/.config/gh/hosts.yml`. A full run
signs gh in again whenever the vault's token differs from gh's, so a new token is: the 1Password field,
`scripts/vault-populate-from-op.sh host_vars/claude-01` from `ansible/` with `.venv/bin` on `PATH` (the script calls
`ansible-vault` from there), and a full run.

**This repo** is Claude's own clone, `~claude/Projects/homelab-infrastructure`. A session for it starts in that folder, or the
repo's rules don't load.
- A full run clones it once, over https, and never updates it: Claude edits, deploys, commits and pushes there, and work that is
  deployed but not yet committed lives only there.
- Ansible runs from `ansible/` with `.venv/bin/ansible-playbook`, as on the Mac. The run that cloned the repo also ran
  `mise install python` and the repo's setup command, `mise run --skip-tools bootstrap`, which makes `.venv` and puts the
  collections and roles of `requirements.yaml` in `~claude/.ansible`. `ansible/.venv/.bootstrapped` marks that done: delete it,
  and the next full run sets Ansible up again. The collections can be newer than the Mac's, since `requirements.yaml` gives ranges;
  the one version they would bring to a host, node_exporter's, is set in `group_vars/all`. A run also trusts whichever of the repo's three mise configs (`ansible/`,
  `talos/`, `turingpi/`) isn't trusted.
- A playbook run from claude-01 needs claude-01's ssh key on each host, the vault files below, and, for the offsite hosts,
  Tailscale (below). The NixOS hosts deploy with `nix/scripts/deploy-host.sh` instead (The NixOS hosts, below).

**claude-01's ssh key** is `~claude/.ssh/id_ed25519` (0600), Claude's key for `ansible_user` on every Ansible host but eta. It comes
from 1Password's Home Lab › "SSH Key - claude-01", field "indented private key" (the OpenSSH key, every line indented two
spaces, as the vault's YAML needs), through `host_vars/claude-01/vault.yaml`. Its public half is `claude_01_ssh_public_key` in
`group_vars/all`, on the `ssh_authorized_keys_present` list.
- **On the hosts** through the `ssh_authorized_keys` role: `configure_server` runs it on each host's full run, and
  `playbook-ssh-authorized-keys.yaml` runs it alone, on every Ansible host but eta at once, the PiKVMs included.
- **Testing it from the Mac:** `ssh -a claude@claude-01`, with `SSH_AUTH_SOCK` unset and `ANSIBLE_SSH_ARGS="-C -o
  ControlMaster=no"` for Ansible there. The Mac's ssh config forwards its agent to claude-01, and with the agent the Mac's own key
  logs in; Ansible's shared connections (`ControlPersist=60s`) then carry that login into the next runs. On a PiKVM, whose root
  filesystem is read-only, use `-m ansible.builtin.raw`: every other module needs a temp folder there.
- **`~claude/.ssh/config`** is the same file as the Mac's `~/.ssh/conf.d/homelab_config`. The playbooks of both machines write it
  from `ansible/files/ssh/homelab_config.j2`, through the role `ssh_config`.
  - A short name gets the homelab's domain, and a full name stays as it is. The offsite hosts, claude-01, pikvm and homeassistant get
    the tailnet's name instead. Hosts with another address, port or username have an entry, and Ansible fills in the values from its
    variables.
  - ssh stores the host key of a host it hasn't met, because Claude couldn't answer a question about it, and refuses a host whose host
    key has changed. For an IP it does ask, except for ideapad3's, which the inventory has. With another IP, give ssh
    `-o StrictHostKeyChecking=accept-new`.
  - The file is root's, because ssh runs as root in `nix/scripts/nix-shell.sh`'s container, and ssh refuses a config that belongs
    neither to root nor to the user it runs as.
  - To change it: edit `ansible/files/ssh/homelab_config.j2`, run `ansible/tests/ssh-config/run.sh`, then `playbook-claude-01.yaml`,
    and on the Mac `playbook-macbook-pro-01.yaml`.
- **A re-imaged host** has a new host key, so ssh refuses it and prints the `ssh-keygen -R` command that removes the old one. Run that
  command as `claude`, then connect again.
- **A new key:** the 1Password item and its "indented private key" field, `claude_01_ssh_public_key`, the populate of
  `host_vars/claude-01` on the Mac, a full run of this playbook, then `playbook-ssh-authorized-keys.yaml`, with the old public
  key moved to `ssh_authorized_keys_absent`.

**Tailscale.** claude-01 is on the tailnet so that Claude reaches the offsite hosts (`[offsite]`: offsite-nas, offsite-pikvm),
which are only there. A full run joins it as the device `claude-01`, with the role and auth key docker-01, backup-01 and
offsite-nas use: `artis3n.tailscale.machine`, and `tailscale_authkey` in `group_vars/all` (Home Lab › "Tailscale - Tokens" › auth
keys › "ansible artis3n.tailscale.machine"). The role runs `tailscale up` only when its arguments or the key change, or the device
is offline.
- **DNS:** it accepts the tailnet's DNS (`--accept-dns=true`, as backup-01), which is what resolves `<host>.<tailnet>`.
  systemd-resolved sends the tailnet's names to 100.100.100.100 only. The homelab's names go to the LAN's DNS and to
  100.100.100.100 at once, because the tailnet's DNS settings list the homelab domain too, and the first successful answer wins,
  so homelab lookups don't depend on Tailscale alone. Everything else goes to the LAN's DNS, as before: the tailnet doesn't
  override local DNS. `resolvectl status` shows both links.
- **Routes:** none accepted and no exit node (Linux's defaults), so traffic to the LAN and the internet doesn't change.
- **Updates:** the role installs the newest Tailscale at every full run (`state: latest`). unattended-upgrades doesn't cover its
  repo.
- **Key expiry** is off for the device, in the admin console (the machine's menu, "Disable Key Expiry"), so it stays on the
  tailnet. With it on (180 days by default), claude-01 would drop off the tailnet when its key expired, and runs from it to the
  offsite hosts would fail until it signed in again.
- **A rebuilt claude-01** joins as a new device, with key expiry on: turn it off there. Remove the old device in the admin
  console before the rebuild's first full run, or the new one is named `claude-01-1`, and Tailscale keeps that name even after the
  old one goes.
- **Taking it off the tailnet:** `state: absent` on the playbook's import and a full run (the role logs out, then removes the
  package, its repo, `/var/lib/tailscale` and its state file), then remove the device in the admin console, then the import.

**1Password and the vault password.** `op` comes from 1Password's apt repo (role `onepassword_cli`) and signs in as claude-01's
service account, which can read Home Lab and nothing else. Its token comes from Home Lab › "Service Account Auth Token:
claude-01" through `host_vars/claude-01/vault.yaml`, and a full run keeps it in `~claude/.config/homelab/op-service-account-token`
(0600). op takes a token only from `OP_SERVICE_ACCOUNT_TOKEN`, which no session has, so sessions and their MCP servers never
inherit it. A command that needs op loads it for itself:

    OP_SERVICE_ACCOUNT_TOKEN="$(cat ~/.config/homelab/op-service-account-token)" op user get --me

- **The vault password** is kept beside it, in `~claude/.config/homelab/ansible-vault-password` (0600), from the same vault.
  `ansible.cfg`'s script, `scripts/vault-password-op.sh`, reads it before it would call op, so a run here makes no 1Password
  call.
- **The vault files** are gitignored, so the clone has only those Claude writes, after a pull or a template change, as on the
  Mac. From `ansible/`, for one folder or, with none, every template:

      OP_SERVICE_ACCOUNT_TOKEN="$(cat ~/.config/homelab/op-service-account-token)" PATH="$PWD/.venv/bin:$PATH" scripts/vault-populate-from-op.sh <folder>

  It costs little: one template cost one service-account request, and the five group templates (76 items) soon after it none
  more. 1Password Families allows 1,000 requests a day across the account, network-inventory-manager's included, and 1,000
  reads an hour per token. `op inject` warns that four values in `group_vars/all` (indented private keys and a licence) could
  change the output's structure, and writes them unchanged.
- **To check them,** never open them: `.venv/bin/python scripts/vault-check.py <folder>`, from `ansible/`, decrypts each in
  memory and prints its path, OK or what is wrong, and only the template's key names.
- **A new vault password** is a 1Password write, so it starts on the Mac: `scripts/vault-password-to-keychain.sh` and the
  populate there, a full run of this playbook, then the populate here for every vault.
- **A new token** ("Rotate Token" on the service account's page): the populate of `host_vars/claude-01` on the Mac, then a full
  run.

**The NixOS hosts** (`nix/hosts/`: network-01, network-03, pi-meshtastic, pi-rack, pi-turntable) deploy from this clone as from
the Mac: `nix/scripts/deploy-host.sh [--dry-run] <host>` from the clone's root (`nix/README.md`). Their login user takes
claude-01's key from `nix/modules/ssh-keys.nix`, so a deploy of a tree without it takes the key off that host.
- **What a deploy needs here:** Docker (the `docker` group, above), for `nix/scripts/nix-shell.sh`; jq, from Claude's mise list
  (above); and `nix/secrets/vars.nix` populated in this clone. nix-shell.sh mounts `~/.ssh` read-only and no agent, so its ssh logs
  in with claude-01's key and can't record a host's key: before a host's first deploy from here, `ssh <host> true` records it.
  Its Nix store is the Docker volume `nix-store`.
- **`vars.nix`** holds the domain, the NixOS hosts' usernames, AdGuard's password hashes and pi-turntable's Wi-Fi password in plain
  text, as on the Mac. Tell git to ignore its change first, so neither `git status` nor `git diff` shows the values, then populate it,
  from the clone's root:

      git update-index --assume-unchanged nix/secrets/vars.nix
      OP_SERVICE_ACCOUNT_TOKEN="$(cat ~/.config/homelab/op-service-account-token)" nix/scripts/populate-secrets-from-op.sh vars

  `vars` only: a deploy needs nothing else, since the hosts decrypt the committed `secrets.yaml` themselves, and the playbook
  installs no sops here. `nix/scripts/check-secrets.sh` exits 0 when it is populated; populate again when it fails, after a pull
  that adds keys to `vars.nix.tpl`.

**RackPeek, Home Assistant and UniFi.** Claude's sessions here reach all three, in every folder. A full run writes
`claude_01_claude_settings` (`host_vars/claude-01/vars.yaml`) to `/etc/claude-code/managed-settings.d/claude-01.json`, which Claude
Code merges into your shared settings. It is root's: `claude` can read it, not change it. Sessions started after a run have its changes,
without a restart of Remote Control. Claude Code calls what is in it "provided by your organization", and shows the servers' hosts only.
- **RackPeek** is at `https://rackpeek.<domain_name>/mcp`, with the API key docker-01 gives it (Home Lab › RackPeek › config › api key).
- **Home Assistant's** MCP server, HA-MCP, runs inside Home Assistant. claude-01 and the Mac both use its webhook on Home Assistant's
  https port, `https://homeassistant.<domain_name>:8123/api/webhook/…`. That address is the whole credential (Home Lab › Home Assistant ›
  ha-mcp › remote webhook url). In HA-MCP Server's settings it needs `Remote access via webhook` on and `Authentication mode` on `Secret
  webhook URL`: with a sign-in there, claude-01 gets 401. Claude Code takes only https addresses in this file, and only `claude doctor`
  says when it dropped one.
- **UniFi** is the plugin your shared settings turn on, with the gateway's address and the account. Its password is in
  `~claude/.config/homelab/unifi-password` (0600; Home Lab › UniFi › users › claude password). The plugin starts its server with `uvx`, so
  a full run installs `uv` from the base mise list, once. Its create, update and delete options are off, as on the Mac: it only reads.
- **What asks you first,** on Auto too: every Home Assistant tool that changes something, and RackPeek's deletes. An allow rule, such as an
  "always allow" in the app, doesn't override that. RackPeek's other edits, and looking things up, run without asking. The rules name
  kinds of tools, checked against HA-MCP 9.5.0: after an update, a changing tool of a new kind runs on Auto without asking until
  it is added. They cover the tools, not a session that reads a key here and calls the service itself.
- **To check,** as `claude`, with mise's shims on `PATH`: `claude mcp list`. In a folder Claude Code doesn't trust, it skips UniFi, though
  sessions there have it. UniFi's says "Connected" without a login too: ask a session for the gateway's
  version.
- **A new key, address or password:** the 1Password field, the populate of `host_vars/claude-01` on the Mac, a full run. The Mac's own Claude
  settings and UniFi plugin need it as well, and docker-01 for RackPeek's key.
- **Taking one away:** its entry out of `claude_01_claude_settings`, and a full run. UniFi's plugin itself is in your shared settings.

**The notes and Claude's memory.** This repo's `tasks/` and `plans/`, and Claude's memory of it, are the same on the Mac, nas-01
and claude-01. Syncthing keeps them so. Here it runs in Docker as `claude` (role `docker_compose_syncthing`), so Claude can edit
what arrives, and a full run deploys it. `ansible/playbook-sync-project-notes.yaml`, run on the Mac, pairs the three machines and
adds the folders.
- **Where they are:** here and on the Mac, `tasks/` and `plans/` in the clone, and
  `~/.claude/projects/<the clone's path, with hyphens>/memory`. On nas-01, `/mnt/tank/syncthing/data/claude/<project>/`.
- **How fast:** a change or a deletion takes 10 to 20 seconds. The three are paired with each other, so it goes on while the Mac
  is closed or nas-01 is off. Away from home, the Mac connects to the other two directly over the internet, encrypted.
- **Another project:** `ansible/scripts/sync-project-notes.sh ~/Projects/<name>`, on the Mac. git has to ignore its `tasks/` and
  `plans/`. If it is on GitHub, it is cloned here too, which for a private repo needs gh's token to cover it (above).
- **A conflict:** when two machines change a file within those seconds, or while they are apart, the newer version keeps the name.
  The older one is kept beside it, on all three, as `<name>.sync-conflict-<date>-<time>-<device>.md`.
- **Who notices:** Claude, when a session starts in this repo. `scripts/notes-sync-check.sh` (a hook in `.claude/settings.json`)
  lists conflict copies, which Claude merges and deletes, and says when a folder on that machine has stopped, a change couldn't
  be written there, or none of the others is connected. It prints nothing when all is well. Other projects don't have it, and
  nothing alerts your phone.
- **A deletion is a deletion everywhere.** nas-01 keeps the last 25 versions of a file that another machine changed or deleted,
  for a year, in `.stversions` beside the notes; its Syncthing page can restore them. Its snapshots of `tank` have them too.
- **When a folder has stopped:** Syncthing stops one whose `.stfolder` is gone, as after `git clean -fdx` in the clone, and
  deletes nothing elsewhere. **Don't make a new `.stfolder`:** Syncthing would then delete, on every machine, whatever that folder
  is missing. Instead, empty what is left of it, take it out of Syncthing on the machine where it stopped, and run the playbook on
  the Mac. That adds it again, and it fills from the others. To take `tasks/` out, from the clone's root, the first line on
  claude-01 or the second on the Mac (on nas-01, its Syncthing page):

      docker exec -i syncthing bash -s -- 'syncthing cli --home=/config' DELETE config/folders/homelab-infrastructure-tasks < ansible/files/syncthing-rest.sh
      bash ansible/files/syncthing-rest.sh '/Applications/Syncthing.app/Contents/Resources/syncthing/syncthing cli' DELETE config/folders/homelab-infrastructure-tasks

- **A rebuilt claude-01** is a new device to the other two: after its full run, run the playbook on the Mac, and the script for
  each other project. Do it before a session there writes a note: the run stops at a new folder that isn't empty. `tasks/` has
  52,000 files, which take about an hour to arrive. The old device stays in the others' lists, disconnected, until you remove it on
  their Syncthing pages.
- **Its page isn't published.** nas-01's shows how far claude-01 is. From here:
  `docker exec syncthing syncthing cli --home=/config show connections`.
- **Taking it apart:** remove the project's folders in each Syncthing, which leaves the files where they are. Then put
  `docker_compose_state: absent` on this playbook's import, run it in full, and delete the import.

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

## The desktop app

It gives ordinary chats on the phone a browser at home: the app's built-in one, which opens pages from this network's address. In the
chat, pick claude-01 in the devices list, and say "built-in browser", or Claude may take its cloud browser.

Claude Code's sessions don't use it. They run under `claude remote-control`, and have Playwright's browser. The phone's Code tab lists
claude-01 once, as it did before the app.

A full run installs it, with four roles: `sway_headless_wayland_session` (a screen, drawn by the CPU), `wayvnc`, `firefox` (the app's
sign-in opens a browser) and `claude_desktop`. While nobody uses it, all that its account runs takes 2 % of a core and about 650 MB, and
as much again as file cache. Over 3 GB the app is ended, and starts again. To see what it takes, ask the account's slice, because the
app's own unit holds only part of it: `systemctl --user show app.slice -p MemoryCurrent -p CPUUsageNSec`.

**To see its screen:** wayvnc shows it on claude-01's `127.0.0.1:5900`. It asks for no password, and a firewall rule lets only `claude-desktop` open that port, so the
way in is an ssh login as `claude-desktop` (`ansible/roles/wayvnc/README.md`).
- **From the phone, with ServerBox:**
  1. Once: add claude-01 as an SSH server, by its address, as `claude-desktop` with the Screens key. Not through ServerBox's own Tailscale, which times out while
     the Tailscale app uses an exit node.
  2. Once: under Remote desktop, add a VNC profile for it. `127.0.0.1`, port 5900 is filled in, and the password stays empty.
  3. Each time: connect, and tap the mouse icon in the toolbar, "Use direct pointer". ServerBox doesn't save it, and without it taps didn't click.

  Version 1.0.2205 draws the screen piece by piece, and Enter and Backspace on the phone's keyboard do nothing: tap the form's button instead. ServerBox's source has
  both fixed since 2026-12-25, so the first version after 1.0.2209 should, too.
- **From the phone, with Screens 4,** which gets no updates anymore: ssh to claude-01 as `claude-desktop` with the Screens key, then `127.0.0.1`, port 5900, no VNC password.
- **Away from home,** the phone reaches claude-01 through Tailscale.
- **From the Mac.** The first line stays open:

      ssh -N -L 5901:127.0.0.1:5900 claude-desktop@claude-01
      open -a "Screens 4" vnc://localhost:5901

Not with Apple's Screen Sharing: wayvnc refuses its version of the protocol. No Claude window there?
`ssh claude-desktop@claude-01 systemctl --user restart claude-desktop`.

- **Signing in again:** nothing says that the app is signed out, and its unit stays `active`. A chat then can't reach the browser, or
  takes the cloud one. Sign in in its window. If Firefox opens, finish there, and close it. Then switch from the Code tab to the chats
  and open the settings once: only then did the phone list claude-01.
- **The TPM** is a software one (`tpmstate0`, on `pve_pool`), and moves with the VM. claude.ai knows this computer by a key in it.
  Without one it signs the app out every 18 to 48 hours. `~/.config/Claude/logs/main.log` has to say `device_id keyed`.
- **What the browser opened** shows in `in-app-browser.log`, in the same folder, as far as the pages wrote to their console.
- **Updates** come with unattended-upgrades, about every two days. The app then restarts, and what it was doing is lost.
- **After a rebuild** it is a new computer: sign in as above, and remove the old claude-01 from the Claude account's list of devices. Both
  need you, because they happen in your Claude account.

## One-time sign-ins

Each runs in an ssh session as `claude`. Only the desktop app's account holds a browser session (above).

    ssh -t claude@claude-01 claude auth login        # open the URL elsewhere, paste the code back
    ssh -t claude@claude-01 tmux attach -t claude-rc # answer the trust prompt and "Enable Remote Control?"
    ssh -t claude@claude-01 'cd ~/Projects/homelab-infrastructure && claude' # answer the trust prompt, then /exit

Detach from tmux with `Ctrl-b d`. The trust question opens with "No, cancel" selected: move to "Yes, I
trust this folder" before you press Enter.

Claude Code trusts a repository by its own root, so trusting `~/Projects` doesn't cover a clone in it. In a clone it doesn't trust,
sessions from the app run the repo's hooks but ignore its allow rules (`.claude/settings.json`), so they ask you more often.

## Checks

    sudo journalctl -t claude-rc -n 20                                    # restarts and why
    sudo -u claude tmux capture-pane -p -t claude-rc | tail               # the server's own screen
    sudo systemctl --machine=claude@ --user status claude-remote-control  # the unit
    sudo -iu claude claude doctor </dev/null | grep managed-settings.json # "Claude Code still reads it"
    sudo -u claude git -C /home/claude/dotfiles status --short --branch  # Claude's dotfiles: anything not pushed?
    sudo -u claude git -C /home/claude/Projects/homelab-infrastructure status --short --branch  # this repo: anything not pushed?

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
lacks a declared line. `net` is one of the options plain `update` refuses, and so is the TPM.
Each goes through `update_unsafe` in a task of its own, which is given nothing else.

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
