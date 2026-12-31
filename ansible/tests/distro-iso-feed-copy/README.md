# distro-iso-feed-copy harness

Runs the role `distro_iso_feed_copy` on Ubuntu 22.04 with systemd in a container, with the released script and a drive that doesn't exist. It
answers what a fixture test can't: does systemd start the right service for the drive and for the request file, and does the script accept
the config that the role wrote?

## Running it

```
cd ansible
tests/distro-iso-feed-copy/run.sh setup.yml verify.yml
tests/distro-iso-feed-copy/run.sh teardown.yml
```

It needs Docker running, `community.docker` and the internet, and takes about a minute. `out/first.log` and `out/second.log` hold what the two
runs of the role printed. Each go makes 2 requests to GitHub without a token, of the 60 an hour that this network has.

**Always go through `run.sh`.** It sets the no-vault stub, so there is no 1Password prompt (`tests/apt-sources/README.md`). **Give `setup.yml`
before `verify.yml` every time.** The first run has to meet a host without the role.

## The checks

| Check | What it catches |
| --- | --- |
| The first run works | A role that fails on a new host |
| A second run changes nothing | An install or a link that is made on every run |
| The drive's unit starts the service | A wrong `WantedBy=`, with which plugging the drive in does nothing |
| The request starts the other service, which ends well without a drive and deletes the request | A request that stays, and starts one copy after the other |
| Started by hand without a drive, the copy fails for that reason, and not over its config | A config that the script can't read: that would be exit code 2, and here it has to be 3 |

## Seeing a check fail

Break the role, and the check meant for it has to go red. **Do that in a copy, never in `roles/` itself:** another session could deploy the
broken role from this checkout. `tests/service-roles/README.md` has the commands for such a copy; this harness needs `roles`, `ansible.cfg` and
the two folders `tests/distro-iso-feed-copy` and `tests/apt-sources`.

| Changed | What goes red |
| --- | --- |
| `ExecStartPre=` taken out of `distro-iso-feed-copy.service.j2` | The request starts the other service, … |
| Another unit after `WantedBy=` there | The drive's unit starts the service |

## What it can't show

A copy. There is no drive in the container, and the script's own tests, in its repo, do that on a real exFAT file system.
