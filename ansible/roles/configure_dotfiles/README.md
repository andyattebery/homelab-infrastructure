# configure_dotfiles

Clones [dotfiles](https://github.com/andyattebery/dotfiles) into the connecting account's `~/dotfiles` and runs its
linker, `link_dotfiles.fish`, which links each app's settings into the home folder.

## Status: Production

## Inputs

None. It works on the account Ansible connects as (its tasks run with `become: false`), and the linker picks what to link
from that account's labels file, `~/.config/dotfiles/labels`, if there is one. fish must already be installed:
`configure_server` runs `fish_install` first.

## Example

From `configure_server`'s role loop:

```yaml
- name: Run roles
  ansible.builtin.include_role:
    name: "{{ role_item }}"
  loop:
    - geerlingguy.security
    - fish_install
    - configure_dotfiles
```

## Fetches over https, pushes over ssh

The clone's `origin` fetches from `https://github.com/andyattebery/dotfiles.git`, which needs no key, so a run started
from any machine works. Its `pushurl` is `git@github.com:andyattebery/dotfiles.git`, so a `git push` on the host goes
over ssh with the key the ssh agent forwards.

A clone whose `origin` still fetches over ssh gets the https address at its next run, which reports "Clone dotfiles
repository" changed once.

## A new link can show as `ok`

"Link dotfiles" counts as changed only when the linker's output lacks "already links to". On a host that already has
some links, a run that adds one still prints that phrase for the others, so it reports `ok`.
