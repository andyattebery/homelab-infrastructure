# The role grafana_service_account, and the script that stores a field in 1Password

`run.sh` runs the real role `grafana_service_account` against a throwaway Grafana in a container, and
`scripts/op-store-field.sh` against a stand-in for 1Password's command line tool. Every value in it is made up. It contacts
Docker Hub for Grafana's image, the first time, and nothing else.

```
cd ansible
tests/grafana-service-account/run.sh                      # grafana/grafana:13.4.1
tests/grafana-service-account/run.sh latest               # another tag of that image
STOP_AT_FIRST=1 tests/grafana-service-account/run.sh      # ends at the first check that fails
```

It needs a running Docker, `jq` and `curl`, and takes under a minute. It ends `all checks passed`, or with the number of
checks that failed.

## What the checks show

- **A rule moves to another folder when its file says so.** Grafana starts with two rules in the folder "Backup", as the real
  one had them. After a restart with the rule's file changed, the one rule is in a folder of its own and the other where it
  was.
- **The role.** A wrong admin password stops it with a message. A first run makes the service account with the role `None`,
  gives it `Edit` on the one folder, and hands one token to the store command. A second run changes nothing.
- **What the token can do.** It makes a silence for the rule in its folder, reads it and ends it. It is refused for a rule
  in "Backup" and for a silence that names no rule. It can't list or query a data source, list users, make a service
  account, or open a dashboard outside its folder, and a search shows it only its folder. It can't delete the rule that
  comes from a file.
- **What it can do besides,** which is what `Edit` on a folder brings: a dashboard and an alert rule of its own in its
  folder, if the rule needs no data source, and neither outside it. Under Grafana's newer addresses, `/apis/`, it sees its
  own folder's rules, no dashboards but its folder's, and no contact points, where the admin sees some. It can delete its
  folder together with the rule that comes from a file. After a restart Grafana has made both again, and the role's next
  run gives the right on the new folder.
- **A second host name,** as a proxy that passes the name on gives it: the token works the same, a logged-in browser may
  change things, and a page of another site may not.
- **What the role puts back:** a role changed by hand, and a right taken away by hand.
- **A token that can't be stored** is deleted again, and the role fails. The next run makes one. Renewing makes another and
  leaves one in Grafana.
- **Every task of the role ran** in one of the runs and wasn't only skipped, and **no run's output holds the admin's
  password or a token**, at `-vvv` with `ANSIBLE_INJECT_INVOCATION`.
- **The store script** adds a section and a field, keeps the item's other fields, replaces a field that exists, never has
  the value on a command line, reads the field back, and stops without a value, when 1Password fails, and when the field
  doesn't hold the value afterwards.

## The `info` lines

They aren't checks. One names the Grafana that ran, by version and commit, and one says how many of the role's tasks ran.

## What it can't show

- The real 1Password. `op-stand-in` answers as `op` does for the three calls the script makes.
- That Grafana evaluates a rule the token made, and what such a rule sends.
- A Grafana that has run for years. This one is new each time.
