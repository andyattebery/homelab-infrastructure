# traefik-certificates rehearsal

Runs the **real** `playbook-traefik-remove-certificates.yaml` against throwaway machines that stand in for its three hosts. Run it before the
playbook takes anything out: on the real hosts it stops Traefik and replaces the file with the private key of every page.

## Running it

```
cd ansible
tests/traefik-certificates/run.sh                  # every scenario, side by side, one to two minutes
tests/traefik-certificates/run.sh refuse           # one of them, with its lines as they come
TRAEFIK=3.8.3 tests/traefik-certificates/run.sh    # with the version your hosts have, not the newest
NAMES=<file> tests/traefik-certificates/run.sh     # with your own names, not the made-up ones in names.yaml
```

It needs a Docker daemon that allows `--privileged`, `jq`, and the internet for the images. The machines have no network, so nothing here reaches a
host or Let's Encrypt. Everything the runs print is saved in `out/`.

## What is real and what isn't

- **Real:** the playbook and its script, ssh and sudo, Docker, Traefik, and the compose file that `docker_compose_traefik` writes for that host. Each
  machine has its host's Ubuntu release, because each has another Python and the script has to run on all of them.
- **Made up:** the certificates and the authority that signed them (`machine.py`), the names (`names.yaml`), and the pages, which are one container
  with a router for each. One page's certificate is due, so Traefik also tries to renew one at every start.
- **The faults:** a few lines in front of the machine's `docker` make something go wrong at one of its calls.

## The scenarios

| Scenario | What runs | What must hold |
| --- | --- | --- |
| `take-out-<host>`, for each of the three | The host's names: shown, taken out while an upload is running, and taken out again. Then one of the pages comes back | Showing changes nothing. Then just the listed names are gone, from the file and from Traefik. The rest of the file, its owner and its mode are as before, no other file is left beside it, and every page has a valid certificate. Docker doesn't kill Traefik over the upload. The second run changes nothing. For the page that comes back, Traefik orders a new certificate |
| `refuse` | The switch set to `false`; a name that has a page; one that shares its certificate with a page; a misspelt one; a page without a valid certificate | Nothing changes, and Traefik isn't stopped |
| `rejected` | Traefik comes up without its certificates, because others can read the new file | Everything is put back, the run fails and says why |
| `incomplete` | Every page is fine, but a certificate that should stay is missing | The same |
| `put-back` | Traefik doesn't start; stopping it reports an error though it worked; the disk is full; the disk turns read-only, so that the old file can't go back | The same. In the last case Traefik runs with the new file, the old one stays beside it, and the run says that putting back didn't work |
| `cut-off` | Ansible and its connection die while Traefik is stopped, and somebody starts a second run | The host finishes the first by itself, and the second doesn't get in its way |

## Seeing a check fail

`PLAYBOOK=<file>` runs that file instead of the real playbook: a copy with one thing taken out, which the scenario must notice. The copy needs a
`files` folder beside it with its own `traefik-certificates.py`. A check that hasn't been seen failing isn't evidence.

## What it can't show

- That Let's Encrypt gives a page that comes back its new certificate. Here Traefik only tries.
- That the host goes on by itself after a lost connection if it kills what a login leaves running (`KillUserProcesses` of systemd-logind). The machines
  have no systemd. `busctl get-property org.freedesktop.login1 /org/freedesktop/login1 org.freedesktop.login1.Manager KillUserProcesses` says `b false`
  on a host that doesn't.
