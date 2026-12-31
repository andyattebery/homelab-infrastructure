#!/bin/sh
# Wrapper for the distro-iso-feed-copy harness. USE THIS instead of calling ansible directly.
#
#   cd ansible
#   tests/distro-iso-feed-copy/run.sh setup.yml verify.yml
#   tests/distro-iso-feed-copy/run.sh teardown.yml
#
# It sets ANSIBLE_VAULT_PASSWORD_FILE to the no-vault stub, so there is no 1Password prompt per run
# (tests/apt-sources/README.md). verify.yml runs the role as a command, which inherits it.
set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../.." && pwd)
export ANSIBLE_VAULT_PASSWORD_FILE="$root/tests/apt-sources/no-vault.sh"

cd "$root"

[ $# -gt 0 ] || { echo "usage: $0 <playbook.yml> [playbook.yml ...]" >&2; exit 2; }

set -- $(for p in "$@"; do printf '%s ' "tests/distro-iso-feed-copy/$(basename "$p")"; done)
exec .venv/bin/ansible-playbook -i tests/distro-iso-feed-copy/inventory.ini "$@"
