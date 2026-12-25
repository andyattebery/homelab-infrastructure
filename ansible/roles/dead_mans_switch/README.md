# dead_mans_switch

Every 10 minutes, asks the services that send alerts whether they answer. Only when all of them do, it sends a sign of life to a check
outside the house. When that stays away, the check writes to you. This covers the one failure that a machine can't report: its own.

## Status: Production

## Inputs

### Required

- **`dead_mans_switch_pages`**: the addresses that have to answer, a list, best each service's own health page. A service that isn't in
  it can die unnoticed. One that you retire has to leave it, or the alarm stays on.
- **`dead_mans_switch_ping_url`**: where the sign of life goes. If it's wrong, the check outside alerts once its wait is over. A check that
  never got a ping doesn't alert at all.

### Optional

- **`dead_mans_switch_on_calendar`**: when the sign of life goes out, as a systemd calendar expression. Default `*:0/10`, every 10
  minutes. The check outside has a schedule of its own. If the two don't fit, it alerts although all is well.

## Example

From `playbook-docker-01.yaml`, with one page instead of five. The check is in that machine's `host_vars`:

```yaml
- role: healthchecks_checks
  vars:
    healthchecks_checks_url: https://healthchecks.io
    healthchecks_checks_api_key: "{{ healthchecks_io_api_key }}"
    healthchecks_checks: "{{ healthchecks_io_checks }}"
  tags: [dead_mans_switch, healthchecks]
- role: dead_mans_switch
  vars:
    dead_mans_switch_ping_url: "https://hc-ping.com/{{ healthchecks_checks_uuids['docker-01 alerting'] }}"
    dead_mans_switch_pages:
      - "https://grafana.{{ domain_name }}/api/health"
  tags: [dead_mans_switch, healthchecks]
```

## What it covers, and what not

| What happens | Do you hear of it? |
|---|---|
| The machine is off, hangs, or has no network | yes |
| Docker, the reverse proxy, or one of the services in the list is dead | yes |
| DNS, internet or power at home is out for longer than the check waits | yes, with the same message. It can't tell these from a dead machine |
| A restart, or an outage shorter than the wait | no, on purpose |
| A service answers but sends nothing, for example because its key for Pushover is wrong | **no** |
| The check outside stops working | **no.** healthchecks.io's monthly email shows that it still runs, and the playbook stops when it doesn't answer |

## Why the check is on somebody else's machine

If it were on one of your own, the two would have to watch each other. A watcher at home would lose power, internet and DNS together
with what it watches, and stay silent. The way it is, whatever breaks on the way out ends in a message.

## When it goes off

If the machine answers, `systemctl status dead-mans-switch` there shows each page it asked, and which one failed. If it doesn't answer,
see whether anything else at home does.

Before you turn the machine off for longer, pause the check. The next sign of life starts it again.
