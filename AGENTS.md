## What this repo is for

The homelab is described here so that the user never has to click it together by hand. The goal: every machine, service,
alert and setting comes from a file in this repo, and can be made again from it. Nothing is a pet.

So a step for the user is the last resort. First look for what does it from here: a role, a config file, the service's own
API. What stays by hand needs the user in person: a new account, a sign-in, a secret that is shown only once, hardware.

Triggered by: a plan, a role, a README or an answer that gives the user something to do in a web page, an app or a shell.
Required artifact: each of those steps with the reason it can't come from the repo, such as "their API can't add an
integration". No reason = automate it.

Honest labelling: the reasons are **structural**: the user reads them before approving. Looking first is **exhortation**.

## This repo is not code. It mutates state.

Everything here changes a real system that people depend on, so the reversibility model of code
is wrong in every case:

- `git revert` reverts the instruction, never the effect. A role you added and removed has
  already run.
- The effect is usually not even on the host. It is in UniFi, AdGuard, Beszel, Prometheus,
  Grafana, 1Password, a CT log — systems this repo cannot edit.
- There is therefore no cheap guess-and-check loop. A wrong run is not a failed test. It is
  damage someone undoes by hand, in each system, if it can be undone at all.

The question before any action is not "is this correct?" but **"what does this change that I
cannot change back?"** If that has no answer, do not run it. The corollary: never add anything
to a playbook that was not asked for, however standard it looks.

Every rule below is a specific case of this one.

## Two machines deploy from this repo

claude-01 and the Mac each have a clone, and Claude edits, deploys, commits and pushes from both. Both deploy before they commit, so what
one of them has deployed and not pushed is invisible to the other, whose next run of the same playbook takes it back out. Push soon
after a deploy.

Triggered by: a run that changes another machine, with `ansible-playbook` (not `--syntax-check` or `--list-*`) or
`nix/scripts/deploy-host.sh` (not `--dry-run`).
Required artifact, right before the run:

    git fetch --quiet origin && git status --short --branch -- ansible nix

With `behind` in the first line, pull first, with `git pull --no-rebase --ff-only`. A plain `git pull` refuses a folder with changes
and suggests a stash. Never stash: the changes can be another session's work. On claude-01, `docs/claude-01.md`, "After a pull", says
what follows it.
No output = don't run it.

Honest labelling: the output is **structural**. Pushing soon after a deploy is **exhortation**.

## Runs that restart a Proxmox node start on the Mac

claude-01 is a VM on that cluster. A run from it that restarts the node it is on, or claude-01 itself, cuts itself off part-way.

Triggered by, on claude-01:
- `playbook-prod-proxmox-cluster-node-rebuild.yaml`;
- `playbook-prod-proxmox-cluster.yaml` on a new or rebuilt node, or after a change to a node's NIC names
  (`pve_pin_network_interface_pins`): it restarts the node then;
- `playbook-claude-01.yaml` with the tag `reboot` or `rc_restart`.

Required artifact: instead of the run, the message that it has to start on the Mac, with the command. No message = not done.

Honest labelling: **exhortation**. Nothing stops such a run.

## Reading files

When told to read a file, read every line. Do not skim, summarize, or skip sections that look "standard." If the task depends on the contents of a file, produce an artifact (checklist, matrix, line-by-line accounting) that proves every item was seen. "I read it" is not evidence.

## Subagent usage

Never use `Explore` — it reads excerpts, not full files. For multi-file research and audits, use `general-purpose`.

## Reviews

Triggered by: "review", "audit", "verify", "is this OK?", "any issues?", "look this over", "check this", or end of any multi-step edit before declaring done.

Required checks:

1. **Coherence**: every part references the correct names, paths, and values from other parts. No stale references after renames or restructuring. No leftovers (commented code, unused vars, stale references).
2. **Consistency**: naming conventions, code style, and patterns are uniform throughout.
3. **Correctness**: all option names, types, and values verified against the actual version in use. All paths resolve. All cross-file references exist.
4. **Operational walkthrough**: for every script and workflow, trace the full execution as a specific user on a specific machine. At each step state: who is the user, what is the working directory, what files are read/written and who owns them, what the previous step left on disk. Flag any step where the user, permissions, or file state differs from what the prior step produced.
5. **Unknowns**: flag anything that requires a runtime value, an external dependency, or a decision not yet made. No deferring to implementation time.
6. **Reads as one doc**: no artifacts from iterative editing. No contradictions between sections. Goal alignment vs original ask.

For role/module audits: `grep` every invocation in the codebase, then check each invocation's inputs against the required-input list.

Required artifact: a checklist or matrix covering all checks. No artifact = not done.

## Bulk renames

For `replace_all` or any cross-file substitution:

1. `grep` old name — read each match for intent.
2. Run replace.
3. `grep` old name — confirm zero remaining.
4. `grep` new name — confirm no accidental new matches.

Each step is a visible tool call.

## No hedging with "optional"

Never label a step as "optional" in a script, plan, or workflow without stating what happens if it's skipped. If skipping it breaks something, it's required — make it part of the script. If skipping it changes nothing, it shouldn't exist — remove it. "Optional" without a consequence analysis is a deferred decision, not a design choice.

## Absence is not evidence

When a config key, flag, or setting is missing from output, do not assume what the default is. Look up the documented default for the specific tool and version. "Not listed" often means "default is active," not "disabled."

## Version-pinned research

When researching changelogs, release notes, or API differences between specific versions, the agent prompt MUST name both versions explicitly (e.g., "changes between release-25.05 and release-25.11"). Never compare against `master` or `unstable` unless the user asked for that. Default to the versions actually used in the codebase.

## Nix

- Nix is installed on neither claude-01 nor the Mac. All nix commands run in Docker via `nix/scripts/nix-shell.sh`.
- `nix/scripts/nix-shell.sh flake check` to validate after changes.
- See `nix/README.md` for full details.
- **Secrets pipeline**: `nix/secrets/` has `.tpl` template files (`vars.nix.tpl`, `secrets.yaml.tpl`) that use `{{ op://... }}` 1Password references. `nix/scripts/populate-secrets-from-op.sh` runs `op inject` to generate the real files (`vars.nix`, `secrets.yaml`). On claude-01 give it `vars`: there is no sops there. Never edit `vars.nix` or `secrets.yaml` directly — edit the `.tpl` files.
- **Verify before asserting**: do not predict what a Nix expression evaluates to, what gets built, or where it gets built. Use `nix eval`, `nix build --dry-run`, or `nix derivation show` to verify. These are safe (read-only). "I think this will..." is not acceptable — show the output.

## Ansible

- ansible directory holds homelab provisioning playbooks/roles.
- ansible runs from `ansible/.venv` (managed by mise).
- `gh` and `yq` are in `$PATH`.

## Nothing ad-hoc on a managed host

Triggered by: needing to change anything on a managed host that `ansible-playbook` does not
already do.

Read-only diagnosis is exempt — `cat`, `lsblk`, `ceph -s`, reading a log. This rule is about
**mutation**.

Two acceptable outcomes, in order:

1. **Fix the role.** If the playbook could do it, it should. A step that must be done by hand
   *between* playbook runs is a role defect, not a procedure. "The role refuses to do X, so do X
   manually first" is the defect stated out loud.
2. **A committed script**, taking the host as an argument, safe to re-run, with destructive
   steps gated behind an explicit flag and identifying hardware by **serial or MAC, never by
   `sdX`/`nicN`** — those move, and a script that resolves them itself cannot be aimed at the
   wrong device by a tired operator.

Required artifact: the role change or the committed script, **before** the command touches a
host. No artifact = do not run it.

A sequence of ad-hoc ssh commands is not a procedure. It cannot be reviewed before it runs,
repeated on the next node, or corrected once it is wrong — and when it fails it leaves nothing
behind but scrollback. Every incident in this repo's task files that begins "I ran X by hand"
ends with a console trip.

Honest labelling: "fix the role first" is **exhortation**. The enforceable part is the artifact —
a diff to a role, or a file in `scripts/`. If neither exists, the work did not happen the right
way, whatever the outcome.

## A script is not "read-only diagnosis"

Triggered by: writing or extending a file outside `scripts/` (in `tasks/`, the scratchpad,
anywhere) that runs commands on an inventory host over ssh (`ssh <host> …`, `ssh <host> 'bash -s'
<<EOF`), or a wrapper that calls such a file.

The read-only exemption above covers a command typed once to look at something. **A file is not
that.** It gets re-run, it grows, and it ends up doing a playbook's job:
- outside the inventory, host_vars and vault;
- where nobody reviews it as a play.

Threads in this repo have built that private remote-execution layer more than once, each step
justified as "just a read" or "just a measurement". In order:
- a benchmark runner that writes its results on the host;
- wrappers that toggle state between its runs;
- a loop over the wrappers.

Required artifact: **the remote part is a playbook**, or a tagged play in the host's playbook. A
local script may run `ansible-playbook` and process what it registers or fetches; it opens no ssh
session of its own.

Check before declaring the task done, on every file the task wrote or changed:

    grep -nE '\bssh\b' <those files>

A hit that reaches an inventory host = not done.

Honest labelling: "don't write the file" is **exhortation**, and a memory note saying the same
did not stop the last thread that did it. The grep is the structural part: its output is visible,
and it can't be produced without looking at the files.

## `ansible-lint` is not a verification step

Do not run it. From its own documentation:

> ansible-lint checks playbooks for practices and behavior that could potentially be improved. As a
> community-backed project ansible-lint supports only the last two major versions of Ansible.

"Could potentially be improved" is the tool describing itself as advisory. It reports `Passed` on
deprecated `ansible_*` fact aliases, on a wrong variable name, on a string where an int is required,
and on any expression that renders to the wrong thing. It is not part of this repo's workflow.

Use the check that answers the actual question:

| question | check |
|---|---|
| does this parse | `python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" <file>` |
| does the play load | `ansible-playbook <play> --syntax-check` |
| does this behave | a case in `tests/`, with a positive control — see below |
| is this current for the version in use | look it up; see "Ansible semantics are looked up, not recalled" |
| did the run complain | read the play output; a `[DEPRECATION WARNING]` is a finding, not noise |

A test that has never been shown to fail is not evidence. Make the change that should break it,
confirm that case goes red, and put it back.

Required artifact: for any claim that something works, name which of the above produced it. "lint
passed" is not an answer to any question worth asking.

## Clean up after a test

What a task makes for its tests goes when the tests are done: containers with their volumes, images, built or pulled, networks, and
VMs, in OrbStack or on Proxmox. The tests in this repo leave their images so that the next run is quick. That is for the runs of one
task. The next task builds or pulls them again.

Triggered by: a test that starts a container, builds or pulls an image, or makes a VM, on any machine.
Required artifact: this list, saved to a file before the first test and to a second one after the clean-up, and the output of
`diff <before> <after> && echo clean`. No output = not done.

    { docker ps --all --format 'container {{.Names}}'
      docker image ls --format 'image {{.Repository}}:{{.Tag}} {{.ID}}'
      docker volume ls --format 'volume {{.Name}}'
      docker network ls --format 'network {{.Name}}'
      ! command -v orbctl >/dev/null || orbctl list --quiet | sed 's/^/vm /'; } | sort

- Remove by name. Never `docker system prune`, `docker volume prune` or `docker image prune`: other sessions use the same Docker. A
  line in the `diff` that isn't this task's stays, and the final message names it.
- An image can declare volumes, and they outlive the container unless the removal says otherwise: `docker rm --force --volumes`,
  `docker compose down --volumes`, and `keep_volumes: false` for `community.docker.docker_container`.
- A built image's layers stay in the build cache, which every project on the machine shares. This cuts it back to about 10 GB:
  `docker builder prune --all --force --max-used-space 10gb`. `--filter until=24h` leaves most of it, however old.
- `nixos/nix`, the `nix-store*` volumes and the OrbStack machine `armbian-build` are for builds, not tests. They stay.
- For a VM on Proxmox, "Deleted guests and templates leave backups behind" applies too.

Honest labelling: the `diff` is **structural**. Saving the first list before the first test is **exhortation**.

## Git

The rule is in the user's global `CLAUDE.md`, "Git". Never commit unasked. When a unit of work is deployed and checked, offer one
commit with its push, and make it on a yes, which is quoted first. The message is one short line in this repo's style, with no body
and no trailers.

Triggered by: staging, committing.
Required artifact: after each `git add`, `git diff --cached --stat` and `git status --short`; before the commit, the domain and
username checks ("This repo is public"); after the push, `git status --short --branch` without `ahead`. No output = not done.

## Roles must not bake in host config

A role is reusable infrastructure. This homelab's specifics belong in the playbook,
`group_vars/`, `host_vars/`, or `ansible/files/<host>/`. Inside `ansible/roles/<name>/`
there must be no hostname, domain, share path, absolute host path, model list, device name,
or credential *as a value*. A host-shaped path is allowed only in `defaults/main.yaml`,
where a caller can override it.

One role deploys one application. A role that builds a second, unrelated service gets split.

Triggered by: adding or editing a role.

Required artifact — both greps, as visible tool calls:

    grep -rn 'nas-01\|media-01\|htpc-01\|docker-01\|wsl-01\|<domain>' ansible/roles/<name>/
    grep -rn '/mnt/\|/run/media' ansible/roles/<name>/ | grep -v '/defaults/main.yaml:'

Hostname or domain hits are a miss anywhere — including a comment that states a real value
rather than an example. Path hits outside `defaults/main.yaml` are a miss. No greps = not
done.

## Every role has a README

Adding or editing a role means adding or updating `ansible/roles/<name>/README.md`. House
style: purpose line, `## Status:`, Required/Optional inputs each with its default and what
happens if it is wrong, a real example lifted from the calling playbook, then narrative
sections for the traps.

Required artifact:

    git status --porcelain --untracked-files=all \
      | grep -oE 'ansible/roles/[a-z_0-9]+' | sort -u \
      | while read -r r; do [ -f "$r/README.md" ] || echo "MISSING: $r"; done

Must print nothing. Re-run it at the end — editing a role's file pulls it into scope, so the
set grows as the work proceeds.

`## Status: WIP` on a role that is deployed is a stale marker, not documentation. Fix it.

## The inventory is RackPeek

What a machine is, what runs on it and its address are looked up through the `rackpeek` MCP
server, not in a doc. `search_resources` finds an entry, `get_resource` shows all of it, and
`get_tree` shows what runs on which hardware. Cores, RAM, operating systems, addresses and web
apps are read from the live systems every hour.

Triggered by: changing hardware or cabling, adding or retiring a physical machine, or adding a
service without a web page.
Required artifact: the call that changed the entry, with its response. `upsert_resources` adds or
edits an entry, `delete_resource` removes one, `add_connection` and `remove_connection` are for
cables, `edit_labels` and `edit_tags` for labels and tags. No response = not done.

## Deleted guests and templates leave backups behind

Nothing tells PBS that a guest was deleted or moved, and the Proxmox backup jobs cover templates too unless they are
excluded. `docs/backups.md` has the rules.

Triggered by: making a template, or deleting or moving a VM or container.
Required artifact, in the final message. No artifact = not done:
- **template:** the run of `pve_backup_job_exclude_templates` that put its number on the jobs' exclude lists;
- **deleted or moved guest:** the set it leaves in PBS (`<node>/vm/<number>`) and the date its 60 days are up.

Honest labelling: the exclude lists and the 60 days are **structural**: a role keeps the lists, and Grafana alerts once a set
has had no new backup for 60 days. The line in the final message is **exhortation**.

## Playbooks: no silent commented-out blocks

A commented-out role or task needs a comment directly above saying why. The only exception
is a reference to a role that is not complete or not working — say that.

Triggered by: any playbook edit that comments something out.
Required artifact: the why-comment, visible in the diff. No comment = uncomment it or delete
it, not both-and-neither.

## Before editing any `docker_compose_*` role

Read `ansible/roles/docker_compose/` in full — every file outside `tests/` — and produce the file-by-file
accounting the Reading-files rule requires. Its behaviour decides things that are invisible
from the calling role:

- the compose file always goes through `ansible.builtin.template`, so it renders Jinja
  whether or not it is named `.j2`
- `docker_compose_dst_file_name` defaults to the source basename, so a `.j2` source deploys
  a `.j2` destination — and `files/dc` globs `docker-compose*.y*ml`, so it will not see it
- `docker_compose_src_config_files` templates; `docker_compose_src_config_dirs` copies and
  never renders Jinja
- `.env` is shared per host and accumulates every role's vars — env names are a host-global
  namespace
- `docker_compose_dst_directory_path` is `set_fact`-ed, so it outranks host_vars and play
  vars for the rest of the play

## Ansible semantics are looked up, not recalled

Variable precedence, where vars are searched from, role search path, tag inheritance,
`apply:`, and `is defined` behaviour are checked, never remembered.

Docs, pinned to the `ansible-core` version from `.venv/bin/ansible --version` — never
`latest`, never `devel`:
`raw.githubusercontent.com/ansible/ansible-documentation/stable-<X.Y>/docs/docsite/rst/…`

Anything testable locally gets tested instead of cited:

    .venv/bin/ansible localhost -c local -m debug -a 'msg={{ … }}' -e '{…}'

Required artifact: the quoted doc line or the command output. Neither = the claim does not
go in.

## This repo is public

`github.com/andyattebery/homelab-infrastructure` is public, and the domain is a secret —
`research/local-llm/bench/harness/test_sweep.py` asserts no literal URL reaches a committed file.

- Anything Ansible renders: `{{ domain_name }}`
- Prose, comments, READMEs, docs: `<domain_name>`
- An `op inject` `.tpl`: `{{ op://Home Lab/Home Lab/domains/internal }}`

A host's username stays out too. Ansible has it as `ansible_user`, and as `host_usernames['<host>']` for another host; Nix has it as
`username`; prose says "the login user".

Triggered by: a commit, once everything for it is staged.
Required artifact — the domain is read from the local, never-committed secrets file rather
than written here, because spelling it out to grep for it would publish it:

    DOMAIN=$(nix/scripts/check-secrets.sh && sed -n 's/.*domainName = "\(.*\)".*/\1/p' nix/secrets/vars.nix)
    test -n "$DOMAIN" && { git grep --cached -Fil -e "$DOMAIN"; echo "exit=$?"; }

It looks through every tracked file as it is staged. `exit=1` is the pass. A file name is a hit. No `exit=` line means that
`vars.nix` holds the committed placeholder, and nothing was checked: populate it first. Per commit, not once per session.

For the usernames, from `ansible/`:

    .venv/bin/python scripts/username-check.py

It prints path and line, never the name. `0 lines` is the pass. It knows the usual shapes, such as `name@host`, `/home/name` and
`user: name`. Most of the names are ordinary words, so it can miss one in a sentence.

## Never read a secret

Reading a credential means I rotate it, and rotation has taken production down here before.

Before running a command, state what will be in its output. Not what you want from it — what will
actually come back. If you can't say, you don't know whether it leaks, and you don't run it.

This is not a rule about which files to avoid. The files that have burned me were a Jinja template
and an ordinary config with one password field; neither looked like a secret. What they had in
common was a command whose output nobody predicted.

Adding a `grep` or a `sed` does not make output safe. It is a guess about a format you have not
checked.

Verify from the service, not the file: `systemctl status`, the unit's log, whether the client at
the far end connected. That is almost always the question you actually had.

Triggered by: wanting to know whether a vault file exists, is encrypted, decrypts, or holds its
template's keys. Required artifact: the output of `.venv/bin/python scripts/vault-check.py [folder]`,
run from `ansible/`. It decrypts in memory and prints paths, OK and the template's key names, never a
value. Never `head`, `cat`, `grep` or `ansible-vault view` a vault file to find out.

If the value itself has to be seen, you don't see it. Say which value and why, and I'll look.

## Homelab secrets live in the `Home Lab` vault

Every 1Password item a template or script here reads is in `Home Lab`. A service account, like
NIM's, cannot open the built-in Private vault, which the CLI calls `Personal`. Personal items stay
out of `Home Lab`: a homelab secret kept in a personal item, such as an account's API token or a
device's public key, gets its own `Home Lab` item holding only what the homelab reads
(`Github - Tokens`, `SSH Public Keys`).

Triggered by: adding or changing an `op://` reference.
Required artifact: this prints nothing but `exit=1`. `research/` is left out: its dated records
keep the references they had.

    git grep --untracked -nE 'op://(Personal|Private|Work)/' -- ':!research'; echo "exit=$?"

Honest labelling: the grep is structural. "Only the homelab's fields go in `Home Lab`" is
exhortation.

## Audit the index, not the working tree

`git grep` and `grep` read the working tree, which for generated and `assume-unchanged`
files is not what is committed. `nix/secrets/vars.nix` is the live example: real values
locally, placeholders in `HEAD`, and `assume-unchanged` set (`git ls-files -v` shows `h`).

Before reporting that something is or is not committed, check it — `git show HEAD:<path>` or
`git diff --cached`. A working-tree grep is not evidence about repository content.
