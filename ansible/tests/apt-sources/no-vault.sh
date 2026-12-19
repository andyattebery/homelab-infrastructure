#!/bin/sh
# Vault password stub for any test that reads no vaulted variable.
#
# ansible.cfg points vault_password_file at scripts/vault-password-op.sh, which
# returns the real vault password: from the login keychain on the Mac, else from
# 1Password. Ansible calls it on essentially every invocation, so an unattended
# test loop either hands every run the real password or, without the keychain
# copy, generates one 1Password prompt per run -- hundreds of them, all needing a
# human. Neither is necessary: nothing under tests/apt-sources/ uses
# a vaulted variable, and neither does tests/test-media-data-disks.yml or
# tests/test-tdarr-node-win-config.yml. It lives here for historical reasons; it
# is not specific to the apt-source harness. Do NOT point it at
# tests/test-network-interface-pinning.yml, which reads real vaulted MACs.
#
# This returns a string that is deliberately NOT a real password. Any playbook
# that genuinely needs a secret fails to decrypt, loudly, instead of silently
# doing the wrong thing. That is the desired behaviour: it means this stub can
# never quietly become the way real secrets are handled.
echo apt-source-tests-no-vault-required
