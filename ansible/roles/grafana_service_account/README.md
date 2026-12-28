# grafana_service_account

Makes a service account in Grafana through its API, gives it rights on folders, and makes one token for it. A new token is
handed to a command of the caller's, which stores it. So an app's token for Grafana comes from the repo, and a Grafana that
is set up again gets a service account and a new token, once its admin login is the one the role is given.

## Status: Production

## Inputs

### Required

- **`grafana_service_account_url`**: Grafana's address as the play's host reaches it, such as `https://grafana.example.com`,
  without a slash at the end. If nothing answers there for two minutes, the role stops.
- **`grafana_service_account_admin_username`**, **`grafana_service_account_admin_password`**: the login of an admin of
  Grafana. If it's wrong, the role stops at its first request and says which status Grafana gave.
- **`grafana_service_account_name`**: the service account's name, of small letters, digits and hyphens. The role finds an
  existing one by it. After a change of the name there are two: the new one, and the old one with its token, which the role
  leaves alone.
- **`grafana_service_account_token_store_command`**: a command, as a list, that runs on the machine that runs Ansible and
  gets a new token on its standard input. If it fails, the role deletes the token again and fails. Its output is never
  shown.

### Optional

- **`grafana_service_account_role`**: `None`, `Viewer`, `Editor` or `Admin`. Default `None`, which is nothing beyond the
  folders below. `Viewer` can already query every data source. Any other word stops the role before it asks Grafana
  anything.
- **`grafana_service_account_folder_permissions`**: a list of `{folder, permission}`, with the title of a folder at the top
  level and `View`, `Edit` or `Admin`. Default: none. A folder that isn't there after two minutes stops the role.
- **`grafana_service_account_token_name`**: the token's name in Grafana. Default: the service account's name. After a change
  of it, the role makes a second token and leaves the first, which goes on working.
- **`grafana_service_account_token_renew`**: `true` deletes the token of that name and makes a new one. Default `false`. It is
  given for one run with `-e`. Left on in a playbook, every run would end the working token and store another.

## Example

From the playbook of the machine that runs Grafana. `<host>` stands for a machine's name there:

```yaml
- role: grafana_service_account
  vars:
    grafana_service_account_url: "https://grafana.{{ domain_name }}"
    grafana_service_account_admin_username: "{{ grafana_admin_username }}"
    grafana_service_account_admin_password: "{{ grafana_admin_password }}"
    grafana_service_account_name: resticbar
    grafana_service_account_folder_permissions:
      - folder: <host> backup
        permission: Edit
    grafana_service_account_token_store_command:
      - "{{ playbook_dir }}/scripts/op-store-field.sh"
      - Home Lab
      - Grafana
      - service account tokens
      - resticbar
  tags: monitoring
```

## A token for silences

Grafana's free edition has no right for "silences only". What comes closest:

- the role `None`, so the token can read nothing: no data source, no dashboard, no other folder;
- `Edit` on the folder that holds the alert rules to silence. `View` can only read silences.

Such a token can make a silence only if one of its matchers is `__alert_rule_uid__ = <the rule's uid>`, for a rule in that
folder. A silence without that matcher is refused with 403, and so is one for a rule in another folder. The right is for the
whole folder, so a rule that needs a token of its own needs a folder of its own.

`Edit` is more than silences. In that folder, and nowhere else, the token can also:

- make dashboards;
- make alert rules of its own, if they need no data source. Grafana accepts such a rule. Seen once by hand on 13.4.1, and not
  in the test: it also evaluates it, and a rule that fires sends messages like any other;
- delete the folder together with its rules, also those that come from a file. Grafana makes the folder and those rules
  again at its next start, with a new uid for the folder, and the role's next run gives the right again.

It can't change a rule that comes from a file. Through Grafana's newer addresses under `/apis/` it sees its own folder's
dashboards and rules, and no contact points.

`tests/grafana-service-account/` shows this section on a real Grafana, 13.4.1, except where it says otherwise. Read in
Grafana's source at v13.4.1 and not tried: that `View` can only read silences, and that `Edit` also lets the token change and
delete dashboards there and rename the folder.

## When a token is made

When the service account has no token of that name, and with `grafana_service_account_token_renew`. Grafana shows a token
only once, in the answer that makes it. The role gives it to the store command at once and keeps it nowhere.

- **To renew:** run the play once with `-e '{"grafana_service_account_token_renew": true}'`. The old token stops working
  before the new one is stored. If storing fails, the service account has no token until the next run.
- **If the stored token is lost,** renew.
- **A run that is stopped between making the token and storing it** leaves a token that only Grafana has, and later runs
  see a token and make none. Renewing repairs that too.

## What it doesn't do

- It never deletes a service account, and never takes a right away. One whose entry leaves the playbook stays in Grafana.
- It doesn't make folders.
- It puts back a role that was changed by hand, and a right that was taken away.

## In this repo

- The admin login is `grafana_admin_username` and `grafana_admin_password`, from 1Password's `Home Lab` item `Grafana`.
  The compose file of the machine that runs Grafana gives Grafana that login at its very first start, so a Grafana that
  starts on an empty data folder has it. A running Grafana keeps the login it has: after a change of its admin password,
  the `Home Lab` item needs the new one, then a fill of the vaults (`scripts/vault-populate-from-op.sh`), or the role gets
  401.
- `scripts/op-store-field.sh` stores the token in the same item. It needs a 1Password that can write to `Home Lab` on the
  machine that runs Ansible.
- **A run that makes a token needs somebody at that machine at its end.** 1Password asks for approval when the store command
  starts. The role is the playbook's last entry, so that is the end of a whole run. An approval that doesn't come in time
  fails the task: the token is deleted again, and the next run makes one.
- After a new token, fill the vault that reads it again (`scripts/vault-populate-from-op.sh`), and run the playbook of the
  machine that uses the token.
