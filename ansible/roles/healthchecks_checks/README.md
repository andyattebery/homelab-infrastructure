# healthchecks_checks

Creates and updates checks in a self-hosted Healthchecks, and hands their UUIDs to the jobs that ping them. The repo declares
every check, so nobody adds one by hand or copies a UUID.

## Status: Production

## Inputs

### Required

- **`healthchecks_checks`**: the machine's checks, in its `host_vars`. Each has:
  - `name`, which is how the role finds a check that exists already.
  - `schedule`: when a ping is expected, as a cron line. If it's wrong, Healthchecks refuses it.
  - `grace_hours`: how long after that Healthchecks waits before it alerts. Fractions work.
- **`healthchecks_checks_url`**: the server, such as `https://healthchecks.example.com`, without a slash at the end. The machine
  that runs Ansible has to reach it. In this repo `group_vars/all` sets it.
- **`healthchecks_checks_api_key`**: a read-write API key of the project that the checks are in. Healthchecks shows a key only
  once, when it's made. With a read-only key the role stops: that kind can't change checks and gets no UUIDs. In this repo
  `group_vars/all` sets it.

### Optional

- **`healthchecks_checks_tz`**: the time zone of the schedules. Default `UTC`. If it's wrong, checks alert hours too early or too
  late. In this repo `group_vars/all` sets it.
- **`healthchecks_checks_channels`**: which integrations hear from the checks. Default `"*"`, all the project has when the play
  runs. Otherwise their UUIDs, with commas between.

## What it leaves for later roles

`healthchecks_checks_uuids`, a fact with every check's UUID by its name. The role comes right before the first job that needs
one.

## Example

From `host_vars/macbook-pro-01/vars.yaml`:

```yaml
healthchecks_checks:
  - name: "macbook-pro-01-backup"
    schedule: "0 * * * *"
    grace_hours: 48
```

And from `playbook-macbook-pro-01.yaml`:

```yaml
- name: Configure healthchecks_checks
  ansible.builtin.import_role:
    name: healthchecks_checks
  tags: healthchecks

- name: Configure restic_client_macos
  ansible.builtin.import_role:
    name: restic_client_macos
  vars:
    restic_client_macos_healthchecks_ping_url: "https://healthchecks.{{ tailscale_tailnet }}/ping/{{ healthchecks_checks_uuids['macbook-pro-01-backup'] }}"
```

## A new check

Declare it in the `host_vars` of the machine whose job pings it, and look its UUID up where the job is configured. The machine's
playbook then makes the check right before the job. `playbook-healthchecks.yaml` makes and updates the checks of all machines at
once, and logs in to none of them.

## A check on another server

A second call of the role, with its own `healthchecks_checks_url`, key and list, makes checks there. In this repo that is the one at
healthchecks.io, for `roles/dead_mans_switch`. Only that machine's playbook makes it, `playbook-healthchecks.yaml` doesn't. The UUIDs of
both servers end up in the same fact, so no two checks may share a name.

## What it does to a check that exists

It sets the schedule, the time zone, the grace time and the integrations to what the repo says. The UUID, the pings and
everything else stay. A change made by hand to one of those four lasts until the next run.

- **Renaming:** rename it in Healthchecks and in the repo. After only one of them there are two checks: a new one, and the old
  one, which alerts once nothing pings it.
- **It never deletes.** A check whose declaration is gone stays in Healthchecks, and alerts once its job stops.
  `playbook-healthchecks.yaml` names it, and stops, until it's deleted there or declared again.

## A check without integrations tells nobody

Healthchecks gives a check that was made through its API no integrations. The role always sets them.

## Tags, and a Healthchecks that's down

Give the role the tags of the roles that need its UUIDs, or a run with only those tags finds none. In this repo it also has the
tag `healthchecks`.

A play stops here when Healthchecks doesn't answer within a minute. `--skip-tags healthchecks` skips the role. The jobs are then
configured without their pings, so run the play again once Healthchecks is back.
