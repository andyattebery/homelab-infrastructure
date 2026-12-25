#!/usr/bin/env bash
# Runs the real role ssh_config with the real files/ssh/homelab_config.j2 in a throwaway container. The role writes the ssh config that a
# machine is using, so for a test it never runs on this machine or on a host.
#
#   cd ansible
#   tests/ssh-config/run.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
export SSH_CONFIG_TEST_CONTAINER=ssh-config-test-$$
docker build --quiet --tag ssh-config-test:26.04 tests/ssh-config >/dev/null
docker run --detach --rm --name "$SSH_CONFIG_TEST_CONTAINER" ssh-config-test:26.04 sleep 600 >/dev/null
trap 'docker rm --force "$SSH_CONFIG_TEST_CONTAINER" >/dev/null' EXIT
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh ANSIBLE_ROLES_PATH=roles \
  .venv/bin/ansible-playbook -i tests/ssh-config/inventory.ini tests/ssh-config/test.yml
