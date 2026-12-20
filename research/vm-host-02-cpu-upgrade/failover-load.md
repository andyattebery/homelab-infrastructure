# vm-host-02's load at a vm-host-01 failover

Measured 2026-12-18 from Prometheus: node_exporter, the PVE exporter and Ceph's mgr exporter.
**[I]** marks inference.

## What could be measured

- **Retention.** Prometheus keeps 15 days; its oldest samples are from 2026-12-03 12:59.
- **No failover in range.**
  - vm-host-01 last booted 2026-11-05 17:56.
  - The HA guests never ran on vm-host-02 in the window.
  - So the failover load is an estimate: the guests' own load on vm-host-01, plus vm-host-02's own
    load, added minute by minute.
- **How busy cores are counted:**
  - **A node:** non-idle, non-iowait CPU time from node_exporter.
  - **A guest:** the PVE exporter's `pve_cpu_usage_ratio` times `pve_cpu_usage_limit` (its vCPU
    count).
  - The ratio is a share of the guest's own vCPUs. Checked on the node entry: it read 0.465 for
    vm-host-01, where node_exporter read 0.473.
- **Statistics:** over 1-minute samples.

## vCPUs (`pve_cpu_usage_limit`)

| Guest | vCPUs | Home node |
|---|---|---|
| docker-01 (102) | 4 | vm-host-01 |
| homeassistant (110) | 4 | vm-host-01 |
| network-01 (103) | 2 | vm-host-01 |
| claude-01 (130) | 4 | vm-host-02 |

A failover puts all 14 on vm-host-02.

## Busy cores

| Load | avg | p50 | p95 | p99 | max | Window |
|---|---|---|---|---|---|---|
| docker-01 | 1.00 | 0.96 | 1.41 | 1.77 | 3.38 | 12-03 to 12-18 15:22 |
| homeassistant | 0.20 | 0.19 | 0.27 | 0.34 | 2.48 | same |
| network-01 | 0.10 | 0.05 | 0.21 | 0.23 | 1.41 | same |
| The three HA guests | 1.29 | 1.27 | 1.78 | 2.20 | 4.03 | same |
| vm-host-01 node (of 6) | 3.16 | 3.44 | 3.93 | 4.37 | 5.94 | same |
| vm-host-02 node before claude-01 (of 4) | 0.23 | 0.22 | 0.24 | 0.39 | 1.15 | 12-04 10:00 to 12-18 10:00 |
| Failover estimate: HA guests + vm-host-02 node | 1.52 | 1.50 | 2.03 | 2.51 | 4.55 | same |
| claude-01 | 0.08 | 0.05 | 0.06 | 0.90 | 1.03 | 12-18 12:39 to 15:22 |

**CPU pressure** is the share of time some task waited for a CPU (`node_pressure_cpu_waiting_seconds_total`):
- **vm-host-01:** avg 0.11, p99 0.25, max 0.59.
- **vm-host-02 before claude-01:** avg 0.01, max 0.04.

## What moves at a failover, and what doesn't

- **The HA guests move:** docker-01, homeassistant and network-01, plus claude-01 staying put.
- **vdesktop-01 doesn't.** It is an LXC (120) on vm-host-01 that averages 1.56 busy cores, and it
  isn't HA-managed, so it stops with vm-host-01. It accounts for most of vm-host-01's load beyond
  its HA guests.
- **vm-host-01's own Ceph and PVE work:** what remains of its average after the guests and
  vdesktop-01 is ~0.3 cores (3.16 − 1.29 − 1.56). vm-host-02's own is 0.23.
- **Ceph's active mgr and MDS (rank 0)** are on vm-host-01, with standbys on vm-host-02 and
  nas-host-01. A failover moves each to one of the standbys. [I] The extra is about 0.1 core: the
  gap between the two nodes' own loads.
- **Not estimated:** Ceph recovery work, if vm-host-01's OSD is marked out while it is down.
- **vm-host-01 by mode** (15-day average): user 2.69 cores, system 0.41. Guest vCPU time is 1.27
  cores of the user figure, matching the three HA guests.

## Queries

Prometheus answers at `https://prometheus.<domain_name>`.
- **Guests:**
  `pve_cpu_usage_ratio{id=~"qemu/(102|103|110)",instance=~"vm-host-01.*"} * pve_cpu_usage_limit{id=~"qemu/(102|103|110)",instance=~"vm-host-01.*"}`
- **A node:**
  `sum(rate(node_cpu_seconds_total{instance=~"vm-host-02.*",mode!~"idle|iowait"}[2m]))`
- **Pressure:**
  `rate(node_pressure_cpu_waiting_seconds_total{instance=~"vm-host-02.*"}[2m])`
- **Statistics:** `avg_over_time`, `quantile_over_time(0.95, …)` and `max_over_time` over
  `[15d:1m]` subqueries.
- **Placement and roles:**
  - `pve_guest_info` (its `node` label)
  - `ceph_mgr_status` (1 = active)
  - `ceph_mds_metadata` (rank 0 = active)
- **After the next vm-host-01 reboot:** the node and pressure queries for vm-host-02 over that
  window give the real failover load.
