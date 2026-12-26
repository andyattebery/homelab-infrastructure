# ssh_authorized_keys

Who may log in over ssh as one account: adds every key on one list to its `authorized_keys`, and takes every key on a second
list off.

## Status: Production

## Inputs

### Required

- **`ssh_authorized_keys_present`**: the public keys that may log in. No default: without it the role fails at its first
  task. In this repo `group_vars/all` sets it for every host. If the key Ansible logs in with isn't on it, a new host
  doesn't get that key.

### Optional

- **`ssh_authorized_keys_user`**: the account. Default `{{ ansible_user }}`. Set to another account, that account gets the
  keys and `ansible_user` keeps whatever it had.
- **`ssh_authorized_keys_absent`**: public keys to take off the account again. Default `[]`.

## Example

From `group_vars/all/vars.yaml`, shortened:

```yaml
ssh_authorized_keys_present:
  - "{{ blink_ssh_public_key }}"
  - "{{ macbook_pro_01_ssh_public_key }}"
ssh_authorized_keys_absent:
  - ssh-ed25519 AAAA…
```

and from `configure_server`, which gives `ansible_user` those keys on every host it runs on:

```yaml
- name: Authorize the fleet's ssh keys
  ansible.builtin.import_role:
    name: ssh_authorized_keys
```

## Where it runs

- `configure_server` imports it for `ansible_user`.
- `playbook-ssh-authorized-keys.yaml` runs it alone, on every Ansible host but eta at once, the PiKVMs between `rw` and `ro`.
  A key change then reaches the fleet without each host's other pending changes.
- Some playbooks for hosts that don't run `configure_server` import it themselves.
- Where a host's own playbook runs it, either way, the key playbook changes nothing that a full run wouldn't. A host whose
  playbook doesn't run it gets the keys from `playbook-ssh-authorized-keys.yaml` alone.
- A play can import it a second time with `ssh_authorized_keys_user` set, to give another account on the host the same keys, or keys of its own with `ssh_authorized_keys_present` set too.

## Traps

- **Taking a key off the first list doesn't remove it from a host.** The role adds what is listed and leaves other keys
  alone. To remove one, move it to the second list, and keep it there until every host has had a run.
- **The GitHub account's keys aren't used, on purpose.** A key that a program uses for GitHub, such as a push mirror's, would
  then open every host, with full sudo rights.
- **Two imports in one play both run.** `import_role` allows duplicates by default. Each changed line names its account
  (the loop label), since the task names are the same.
