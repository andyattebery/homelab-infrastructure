#!/usr/bin/env python3
"""Keeps RackPeek (github.com/Timmoth/RackPeek) current with what other systems already know.

    rackpeek_sync.py           waits an hour, makes one pass, and so on
    rackpeek_sync.py --once    makes one pass now, prints the report as JSON, and exits 1 if anything failed

One pass reads:
- web apps from DSM (github.com/andyattebery/dashboard-services-manager);
- Proxmox guests and nodes, and each monitored machine's OS, cores and RAM, from Prometheus;
- addresses from DNS, for every RackPeek system with a `host` label.

It sends them to RackPeek as one merge, which leaves alone whatever it doesn't mention: notes, tags, hardware and cabling. Then it
deletes the apps and the guests that their source hasn't listed for a week. It never deletes a machine.

Settings come from the environment: RACKPEEK_API_KEY, DOMAIN_NAME, RACKPEEK_SYNC_DSM_URL, RACKPEEK_SYNC_PROMETHEUS_URL, and
optionally RACKPEEK_SYNC_HEALTHCHECKS_URL, which gets a ping after a pass in which nothing failed. Standard library only.
"""

import collections
import dataclasses
import datetime
import hashlib
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

GIB = 1024**3

# Every pve_* series comes once per scraped node, each describing the whole cluster, hence `max by`.
GUESTS = "max by (id, name, node, type, template) (pve_guest_info)"
GUEST_CORES = "max by (id) (pve_cpu_usage_limit)"
GUEST_RAM = "max by (id) (pve_memory_size_bytes)"
NODES = "max by (name) (pve_node_info)"
NODE_VERSIONS = "max by (instance, version) (pve_version_info)"
# The hosts' queries look 7 days back, so that a machine that sleeps most of the day still counts. An upgraded one then comes with
# its old and its new OS, so this one's value is when each was last seen.
HOST_OS = "max by (instance, pretty_name) (max_over_time(timestamp(node_os_info)[7d:5m]))"
HOST_RAM = "max by (instance) (last_over_time(node_memory_MemTotal_bytes[7d]))"
HOST_CORES = 'count by (instance) (last_over_time(node_cpu_seconds_total{mode="idle"}[7d]))'

GUEST_TYPES = {"qemu": "vm", "lxc": "container"}

KEEP_DAYS = 7
INTERVAL_SECONDS = 3600
TIMEOUT_SECONDS = 30


class SourceError(Exception):
    """A source didn't answer, or answered nothing. Nothing of it may be taken as gone."""


class RackPeekError(Exception):
    """RackPeek didn't answer, or refused."""


@dataclasses.dataclass(frozen=True)
class Guest:
    vmid: str
    name: str
    node: str
    type: str
    cores: int
    ram: float


@dataclasses.dataclass(frozen=True)
class Host:
    os: str
    cores: int
    ram: float


@dataclasses.dataclass(frozen=True)
class App:
    name: str
    host: str
    url: str
    category: str


@dataclasses.dataclass(frozen=True)
class Machines:
    guests: list
    nodes: dict
    hosts: dict


def fetch_json(get, url, source):
    try:
        return json.loads(get(url))
    except (OSError, ValueError) as error:
        raise SourceError(f"{source} didn't answer: {error}") from error


def whole_gib(size):
    """Bytes as whole GiB. A machine under 1 GiB keeps one decimal."""
    gib = size / GIB
    return round(gib) if gib >= 1 else round(gib, 1)


def short_name(instance):
    """server-1 of server-1.example.com:9100."""
    return instance.split(":")[0].split(".")[0]


def read_prometheus(get, base_url):
    def query(promql):
        url = f"{base_url}/api/v1/query?{urllib.parse.urlencode({'query': promql})}"
        answer = fetch_json(get, url, "Prometheus")
        if answer.get("status") != "success":
            raise SourceError(f"Prometheus refused a query: {answer.get('error')}")
        rows = [(row["metric"], float(row["value"][1])) for row in answer["data"]["result"]]
        if not rows:
            raise SourceError(f"Prometheus has no answer for: {promql}")
        return rows

    cores = {labels["id"]: int(value) for labels, value in query(GUEST_CORES)}
    ram = {labels["id"]: whole_gib(value) for labels, value in query(GUEST_RAM)}
    guests = []
    for labels, _ in query(GUESTS):
        if labels.get("template") == "1":
            continue
        kind, vmid = labels["id"].split("/")
        guests.append(
            Guest(vmid, labels["name"], labels["node"], GUEST_TYPES[kind], cores.get(labels["id"]), ram.get(labels["id"]))
        )

    versions = {short_name(labels["instance"]): labels["version"] for labels, _ in query(NODE_VERSIONS)}
    nodes = {labels["name"]: versions.get(labels["name"]) for labels, _ in query(NODES)}

    host_ram = {short_name(labels["instance"]): whole_gib(value) for labels, value in query(HOST_RAM)}
    host_cores = {short_name(labels["instance"]): int(value) for labels, value in query(HOST_CORES)}
    hosts = {}
    # Oldest first, so the newest OS name is the one that stays.
    for labels, _ in sorted(query(HOST_OS), key=lambda row: row[1]):
        name = short_name(labels["instance"])
        hosts[name] = Host(labels["pretty_name"], host_cores.get(name), host_ram.get(name))

    return Machines(sorted(guests, key=lambda guest: int(guest.vmid)), nodes, hosts)


def read_apps(get, base_url):
    apps = {}
    for service in fetch_json(get, f"{base_url}/dashboard-services", "DSM"):
        # By URL: for up to an hour after an app moves, DSM can list it on both hosts.
        apps.setdefault(
            service["url"], App(service["name"], service["hostname"], service["url"], service.get("category"))
        )
    if not apps:
        raise SourceError("DSM lists no apps")
    return list(apps.values())


def discovery_id(scheme, seed):
    """RackPeek's own kind of id for an entry that a program keeps (RackPeek.Domain/Discovery/DiscoveryId.cs, 2.3.0). It matches on
    this before the name, so an entry can be renamed. And only an entry with an id can't replace one of another kind."""
    digest = hashlib.sha256(f"rpk1:{scheme}:{seed}".encode()).hexdigest()
    return f"rpk1:{scheme}:{digest[:16]}"


class Stored:
    """What RackPeek holds now."""

    def __init__(self, document):
        self.resources = document.get("resources") or []
        self.by_id = {entry["discoveryId"]: entry for entry in self.resources if entry.get("discoveryId")}
        self.by_name = {entry["name"].lower(): entry for entry in self.resources}
        # A system's `host` label is its name in DNS and in Prometheus. The entry itself may be called anything.
        self.by_host = {
            entry["labels"]["host"]: entry
            for entry in self.resources
            if entry["kind"] == "System" and (entry.get("labels") or {}).get("host")
        }


def hosts_of(stored, machines):
    """Every DNS name a system has or will have."""
    guests = [guest.name for guest in machines.guests]
    return list(dict.fromkeys([*stored.by_host, *machines.nodes, *guests, *machines.hosts]))


def read_addresses(resolve, hosts):
    addresses = {host: address for host in hosts if (address := resolve(host))}
    if hosts and not addresses:
        raise SourceError(f"DNS knows none of {len(hosts)} names")
    return addresses


def own_entries(stored, machines):
    """{host: its entry}, for every machine that has one. No entry comes twice: RackPeek refuses that.

    By name first: a guest that was rebuilt has a new number, but is still the one the notes are about. Then by id, for one that was
    renamed. Monitored hosts choose last, because Prometheus lists a name for a week after it's gone.
    """
    guests = {guest.name: discovery_id("pve", guest.vmid) for guest in machines.guests}
    nodes = {node: discovery_id("host", node) for node in machines.nodes}
    hosts = {host: discovery_id("host", host) for host in machines.hosts}
    found, taken = {}, set()
    for ids in ({**nodes, **guests}, hosts):
        for find in (lambda host: stored.by_host.get(host), lambda host: stored.by_id.get(ids[host])):
            for host in ids:
                entry = find(host)
                if entry and host not in found and entry["name"] not in taken:
                    found[host] = entry
                    taken.add(entry["name"])
    return found


def plan_systems(stored, machines, addresses):
    """The systems to send: guests, Proxmox nodes and monitored machines, and the address of any other system with a host label."""
    planned = {}
    entries = own_entries(stored, machines)

    def unused_id(scheme, seed, host):
        """The usual id can be in use, by an entry that is another machine's now."""
        entry_id = discovery_id(scheme, seed)
        return entry_id if entry_id not in stored.by_id else discovery_id(scheme, f"{seed} {host}")

    def plan(host, scheme, seed, name, labels=None, **facts):
        known = entries.get(host, {})
        # A renamed machine's entry keeps the name it has in RackPeek, which can be a new machine's name.
        if not known and (stored.by_name.get(name.lower()) or {}).get("discoveryId"):
            name = f"{name} ({seed})"
        planned[host] = {
            "kind": "System",
            "name": known.get("name", name),
            # An entry keeps the id it has. With another one, RackPeek would add a second entry.
            "discoveryId": known.get("discoveryId") or unused_id(scheme, seed, host),
            **{fact: value for fact, value in facts.items() if value is not None},
            **({"labels": labels} if labels else {}),
        }
        return planned[host]["name"]

    def measured(host):
        seen = machines.hosts.get(host)
        return {"os": seen.os, "cores": seen.cores, "ram": seen.ram} if seen else {}

    # Hardware has the plain hostname, so what runs on it needs another one: -pve for Proxmox, -os for the rest.
    runs_on = {}
    for node, version in machines.nodes.items():
        facts = {**measured(node), "type": "hypervisor", "os": f"Proxmox VE {version}" if version else None}
        name = plan(node, "host", node, f"{node}-pve", {"host": node}, **facts)
        # RackPeek's Hardware page looks one level down. With Proxmox alone, the server wouldn't show its guests or their apps.
        runs_on[node] = [name, *(stored.by_name.get(name.lower()) or {}).get("runsOn", [])]

    for guest in machines.guests:
        facts = {**measured(guest.name), "type": guest.type, "cores": guest.cores, "ram": guest.ram}
        labels = {"host": guest.name, "vmid": guest.vmid}
        plan(guest.name, "pve", guest.vmid, guest.name, labels, **facts, runsOn=runs_on.get(guest.node))

    for host in machines.hosts:
        # A host whose entry is another machine's is that machine's old name.
        old_name = host not in entries and (host in stored.by_host or discovery_id("host", host) in stored.by_id)
        if host not in planned and not old_name:
            plan(host, "host", host, f"{host}-os", {"host": host}, **measured(host))

    taken = {entry["name"] for entry in entries.values()}
    for host, entry in stored.by_host.items():
        if entry["name"] not in taken and host in addresses:
            entries[host] = entry
            plan(host, "host", host, entry["name"])

    for host, entry in planned.items():
        if host in addresses:
            entry["ip"] = addresses[host]
    return list(planned.values())


def plan_apps(stored, apps, systems):
    """The web apps to send, as RackPeek services. `systems` is what plan_systems returned."""
    system_of = {host: entry["name"] for host, entry in stored.by_host.items()}
    system_of.update({entry["labels"]["host"]: entry["name"] for entry in systems if "labels" in entry})

    # RackPeek compares names without case.
    machines = {entry["name"].lower() for entry in [*stored.resources, *systems] if entry["kind"] != "Service"}
    kept = {entry["name"].lower() for entry in stored.by_id.values() if entry["kind"] == "Service"}
    listed = collections.Counter(app.name.lower() for app in apps)

    def name_for(app, entry_id):
        if entry_id in stored.by_id:
            return stored.by_id[entry_id]["name"]
        if app.name.lower() in machines:
            return f"{app.name} web"
        if listed[app.name.lower()] > 1 or app.name.lower() in kept:
            return f"{app.name} ({app.host})"
        return app.name

    planned = []
    for app in apps:
        # By URL, so an app that moves to another host stays the same entry.
        entry_id = discovery_id("dsm", app.url)
        url = urllib.parse.urlsplit(app.url)
        planned.append(
            {
                "kind": "Service",
                "name": name_for(app, entry_id),
                "discoveryId": entry_id,
                # No address: without one, RackPeek shows the address of the system it runs on.
                "network": {"url": app.url, "port": url.port or {"http": 80}.get(url.scheme, 443), "protocol": "TCP"},
                **({"labels": {"category": app.category}} if app.category else {}),
                **({"runsOn": [system_of[app.host]]} if app.host in system_of else {}),
            }
        )
    return planned


def track_missing(missing_since, stored, listed, today):
    """Which entries to delete, and since when each of the others has been missing.

    listed: {scheme: the ids its source lists now}, for the sources that answered. Machines (scheme `host`) are never in it, so
    none is ever deleted: one that sleeps or is being rebuilt still exists, and its entry holds what was entered by hand.
    """
    overdue, still_missing = [], {}
    for entry_id, entry in stored.by_id.items():
        scheme = entry_id.split(":")[1]
        if scheme not in listed:
            if entry_id in missing_since:
                still_missing[entry_id] = missing_since[entry_id]
        elif entry_id not in listed[scheme]:
            since = missing_since.get(entry_id, today.isoformat())
            still_missing[entry_id] = since
            if (today - datetime.date.fromisoformat(since)).days >= KEEP_DAYS:
                overdue.append(entry)
    return overdue, still_missing


class RackPeek:
    def __init__(self, get, post, base_url, api_key):
        self._get = get
        self._post = post
        self._base_url = base_url
        self._key = {"X-Api-Key": api_key}

    def stored(self):
        try:
            return Stored(json.loads(self._get(f"{self._base_url}/api/inventory", self._key)))
        except (OSError, ValueError) as error:
            raise RackPeekError(f"RackPeek didn't answer: {error}") from error

    def merge(self, entries):
        """Sends entries, and returns the names RackPeek added and changed. What an entry leaves out stays as it is."""
        answer = self._send("/api/inventory", {"mode": "Merge", "json": {"version": 5, "resources": entries}})
        if answer.get("replaced"):
            raise RackPeekError(f"RackPeek replaced entries of another kind: {', '.join(answer['replaced'])}")
        return {"added": answer["added"], "updated": answer["updated"]}

    def delete(self, name):
        """Over MCP, because the API has no delete. One call needs no session. The answer is a server-sent event."""
        call = {"name": "delete_resource", "arguments": {"name": name}}
        answer = self._send("/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": call})
        result = answer.get("result") or {}
        if "result" not in answer or result.get("isError"):
            text = " ".join(part.get("text", "") for part in result.get("content", []))
            raise RackPeekError(f"RackPeek didn't delete {name}: {text or answer}")

    def _send(self, path, request):
        headers = {**self._key, "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        try:
            status, body = self._post(f"{self._base_url}{path}", json.dumps(request).encode(), headers)
            text = body.decode()
            events = [line[len("data:") :] for line in text.splitlines() if line.startswith("data:")]
            answer = json.loads(events[-1] if events else text)
        except (OSError, ValueError) as error:
            raise RackPeekError(f"RackPeek didn't answer: {error}") from error
        if status != 200:
            raise RackPeekError(f"RackPeek refused ({status}): {answer.get('error', answer)}")
        return answer


@dataclasses.dataclass
class Report:
    added: list = dataclasses.field(default_factory=list)
    updated: list = dataclasses.field(default_factory=list)
    deleted: list = dataclasses.field(default_factory=list)
    missing: dict = dataclasses.field(default_factory=dict)
    without_hardware: list = dataclasses.field(default_factory=list)
    errors: list = dataclasses.field(default_factory=list)


def run_pass(rackpeek, get, resolve, dsm_url, prometheus_url, missing_since, today):
    """One pass. A source that fails is reported, and the others are still used. Returns the report and the new missing dates."""
    report = Report()

    def read(read_source, instead):
        try:
            return read_source(), True
        except SourceError as error:
            report.errors.append(str(error))
            return instead, False

    stored = rackpeek.stored()
    machines, prometheus_answered = read(lambda: read_prometheus(get, prometheus_url), Machines([], {}, {}))
    apps, dsm_answered = read(lambda: read_apps(get, dsm_url), [])
    addresses, _ = read(lambda: read_addresses(resolve, hosts_of(stored, machines)), {})

    systems = plan_systems(stored, machines, addresses)
    services = plan_apps(stored, apps, systems)
    changes = rackpeek.merge([*systems, *services])
    report.added, report.updated = changes["added"], changes["updated"]

    guests = {guest.name for guest in machines.guests}
    report.without_hardware = [
        entry["name"]
        for entry in systems
        if "labels" in entry
        and entry["labels"]["host"] not in guests
        and not (stored.by_name.get(entry["name"].lower()) or {}).get("runsOn")
    ]

    listed = {}
    if dsm_answered:
        listed["dsm"] = {entry["discoveryId"] for entry in services}
    if prometheus_answered:
        # What was sent, not what the numbers say: a rebuilt guest has a new number and its old entry. And a guest that Prometheus still
        # remembers as a host is not gone yet. Deleted now, it would be added again in the next pass, as a machine.
        listed["pve"] = {entry["discoveryId"] for entry in systems if "labels" in entry}
    overdue, still_missing = track_missing(missing_since, stored, listed, today)
    for entry in overdue:
        try:
            rackpeek.delete(entry["name"])
        except RackPeekError as error:
            report.errors.append(str(error))
        else:
            report.deleted.append(entry["name"])
            del still_missing[entry["discoveryId"]]
    report.missing = {stored.by_id[entry_id]["name"]: since for entry_id, since in still_missing.items()}
    return report, still_missing


def http_get(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=TIMEOUT_SECONDS) as answer:
        return answer.read()


def http_post(url, body, headers):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=TIMEOUT_SECONDS) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def look_up(name):
    try:
        return socket.getaddrinfo(name, None, socket.AF_INET)[0][4][0]
    except socket.gaierror:
        return None


def read_state(path):
    try:
        with open(path) as file:
            return json.load(file)
    except FileNotFoundError:
        return {}


def write_state(path, missing_since):
    with open(f"{path}.new", "w") as file:
        json.dump(missing_since, file, indent=1)
    os.replace(f"{path}.new", path)


def main(arguments, environment, get, post, resolve, sleep, today):
    def setting(name):
        if not environment.get(name):
            raise SystemExit(f"{name} is not set")
        return environment[name]

    rackpeek = RackPeek(get, post, environment.get("RACKPEEK_URL", "http://rackpeek:8080"), setting("RACKPEEK_API_KEY"))
    domain = setting("DOMAIN_NAME")
    dsm_url = setting("RACKPEEK_SYNC_DSM_URL")
    prometheus_url = setting("RACKPEEK_SYNC_PROMETHEUS_URL")
    healthchecks_url = environment.get("RACKPEEK_SYNC_HEALTHCHECKS_URL")
    state_file = environment.get("RACKPEEK_SYNC_STATE_FILE", "/sync/state/missing.json")

    def one_pass():
        try:
            report, missing_since = run_pass(
                rackpeek,
                get,
                lambda host: resolve(f"{host}.{domain}"),
                dsm_url,
                prometheus_url,
                read_state(state_file),
                today(),
            )
        except RackPeekError as error:
            return Report(errors=[str(error)])
        write_state(state_file, missing_since)
        if healthchecks_url and not report.errors:
            try:
                answer = get(healthchecks_url).decode()
            except OSError as error:
                report.errors.append(f"Healthchecks didn't answer: {error}")
            else:
                # For a check it doesn't know, it answers 404 or 200, depending on its version.
                if answer.strip() != "OK":
                    report.errors.append(f"Healthchecks didn't take the ping: {answer.strip()[:80]}")
        return report

    if arguments not in ([], ["--once"]):
        raise SystemExit(f"usage: rackpeek_sync.py [--once], not {' '.join(arguments)}")
    if arguments:
        report = one_pass()
        print(json.dumps(dataclasses.asdict(report)))
        return 1 if report.errors else 0

    # Waiting first: a job that crashes is restarted by Docker, and is then tried once an hour instead of in a tight loop.
    while True:
        sleep(INTERVAL_SECONDS)
        report = dataclasses.asdict(one_pass())
        print(time.strftime("%Y-%m-%d %H:%M"), json.dumps({name: value for name, value in report.items() if value}), flush=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ, http_get, http_post, look_up, time.sleep, datetime.date.today))
