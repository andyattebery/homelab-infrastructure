#!/usr/bin/env python3
"""The data folders of services that run as a user of their own have to be made by the playbook, with that owner.

Docker makes a missing folder of a bind mount as root. A service whose compose file sets `user:` can't write there. Grafana and
Prometheus then don't start, which shows only on a machine that is set up from nothing: on the running one the folders are there.

For every entry of the role docker_compose in the playbooks given, this reads the entry's compose file and looks at each service
with a `user:` that isn't root. Each folder that it mounts from ${DOCKER_DATA_DIRECTORY} has to be in the entry's
docker_compose_data_dirs, with that user as its owner. `owner` left out means the login user, which is ${PUID} in a compose file.
Files that the entry copies there are left out. Folders that it copies there are made for the login user, so a service with another
user may only read them.

Not seen: a service whose image sets the user and whose compose file doesn't (Semaphore's is one), stacks of docker_compose_* roles,
and a compose file that isn't YAML before Ansible has rendered it. The last kind is counted and named.

    check-compose-data-dirs.py <playbook> [<playbook> ...]
"""
import re
import sys
from pathlib import Path

import yaml

DATA = re.compile(r"^\$\{DOCKER_DATA_DIRECTORY\}/([^:]+):")


def entries(playbook):
    """The vars of every docker_compose entry under `roles:`."""
    for play in yaml.safe_load(playbook.read_text()) or []:
        for role in play.get("roles") or []:
            if isinstance(role, dict) and role.get("role") == "docker_compose":
                yield role.get("vars") or {}


def check(playbook, entry):
    """(services with their own user, folders they mount, problems) of one entry; None when its file can't be read as YAML."""
    name = entry["docker_compose_src_file_path"]
    try:
        # BaseLoader keeps every value as text. YAML reads an unquoted `1001:0` as the number 60060.
        services = yaml.load((playbook.parent / name).read_text(), Loader=yaml.BaseLoader)["services"]
    except yaml.YAMLError:
        return None
    files = {f["dst_relative_file_path"] for f in entry.get("docker_compose_src_config_files") or []}
    copied = {d["dst_relative_dir_path"] for d in entry.get("docker_compose_src_config_dirs") or []}
    owners = dict.fromkeys(copied, "${PUID}")
    owners |= {d["dst_relative_dir_path"]: str(d.get("owner", "${PUID}")) for d in entry.get("docker_compose_data_dirs") or []}
    users = folders = 0
    problems = []
    for service, spec in services.items():
        user = str(spec.get("user", "")).split(":")[0]
        if user in ("", "0", "root"):
            continue
        users += 1
        for volume in spec.get("volumes") or []:
            text = volume if isinstance(volume, str) else f"{volume.get('source', '')}:"
            source = DATA.match(text)
            if not source or source[1] in files or (source[1] in copied and text.endswith(":ro")):
                continue
            folders += 1
            if source[1] not in owners:
                problems.append(f"{name}: {service} runs as {user}, and nothing makes its folder {source[1]}")
            elif owners[source[1]] != user:
                problems.append(f"{name}: {service} runs as {user}, and its folder {source[1]} is made for {owners[source[1]]}")
    return users, folders, problems


def main():
    files = users = folders = 0
    problems, unread = [], []
    for playbook in map(Path, sys.argv[1:]):
        for entry in entries(playbook):
            found = check(playbook, entry)
            if found is None:
                unread.append(entry["docker_compose_src_file_path"])
                continue
            files += 1
            users += found[0]
            folders += found[1]
            problems += found[2]
    print(f"read {files} compose files: {users} services with their own user, {folders} data folders")
    for name in unread:
        print(f"not YAML before it is rendered, so not checked: {name}")
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
