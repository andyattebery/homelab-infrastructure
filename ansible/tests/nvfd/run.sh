#!/bin/sh
# Wrapper for the nvfd harness. USE THIS instead of calling ansible directly.
#
#   cd ansible
#   tests/nvfd/run.sh setup.yml verify-curve.yml
#   tests/nvfd/run.sh teardown.yml
#
# Two settings let the REAL playbook-media-01.yaml run against the stand-in container. The verify playbooks run it as a
# command, and it inherits both:
#   ANSIBLE_VAULT_PASSWORD_FILE  the no-vault stub, so there is no 1Password prompt per run (tests/apt-sources/README.md).
#   ANSIBLE_VARS_ENABLED=""      no vars plugin at all, so host_group_vars never reads ansible/group_vars/ or
#                                ansible/host_vars/media-01/, both vaulted, for the stand-in named media-01. In
#                                ansible-core 2.21, vars/plugins.py skips an empty name, and host_group_vars has
#                                REQUIRES_ENABLED = True. run-real.yml passes host_vars/media-01/vars.yaml itself.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../.." && pwd)
export ANSIBLE_VAULT_PASSWORD_FILE="$root/tests/apt-sources/no-vault.sh"
export ANSIBLE_VARS_ENABLED=""

cd "$root"

[ $# -gt 0 ] || { echo "usage: $0 <playbook.yml> [playbook.yml ...]" >&2; exit 2; }

set -- $(for p in "$@"; do printf '%s ' "tests/nvfd/$(basename "$p")"; done)
exec .venv/bin/ansible-playbook -i tests/nvfd/inventory.ini "$@"
