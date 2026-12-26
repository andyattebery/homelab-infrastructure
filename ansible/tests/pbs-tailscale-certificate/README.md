# pbs-tailscale-certificate harness

Runs the role `pbs_tailscale_certificate` on a Debian 13 stand-in with systemd.

## Running it

```
cd ansible
tests/pbs-tailscale-certificate/run.sh      # about a minute
```

It needs Docker running and `community.docker` (in `requirements.yaml`). The first run fetches Debian's image and packages.

## What is real and what isn't

- **Real:** the role with its script and units, and systemd.
- **Stand-ins:**
  - `tailscale` refuses names, keeps a certificate, renews it, and writes its files as Tailscale 1.106.6 does. The certificates are its own, not Let's
    Encrypt's.
  - `proxmox-backup-manager` lists the tasks that `run.sh` makes up. As the real one, it only talks to a PBS that serves the certificate in `proxy.pem`.
  - `proxy.py` is PBS's web server. It runs as the user `backup`, reads the certificate when it starts, starts anew on a reload, and ends if it can't read
    it.

## The checks

| Check | What it catches |
| --- | --- |
| PBS serves the certificate that Tailscale keeps, from files like PBS's own, and nothing else is left in its folder | a key that PBS can't read, or a copy of it that stays behind |
| The units have no mistakes, and the timer is on, has a next run, and then one every hour | a line that systemd would ignore, and a timer that never fires |
| A second run changes nothing and leaves PBS alone | a reload every hour |
| With 20 days left and no internet the job fails, and PBS goes on with what it has | a failed renewal that costs the old certificate |
| With the internet back the job renews | a certificate that runs out |
| While a garbage collection is running, the job leaves PBS and its files alone and says why. Once it is done, the job goes on | a renewal that ends a PBS task, or never comes back to it |
| With new files that PBS hasn't loaded, the job fails and leaves PBS alone | a reload although nobody can say what is running |
| With PBS stopped by hand the job leaves it stopped | a server that comes back while somebody works on it |
| After an empty key, and after a key that only root can read, the job gets PBS going again | a PBS that stays down while the job says that all is well |
| Another machine's name is refused | a run that passes without a certificate |

## Seeing a check fail

Break the role, and the check meant for it has to go red. **Do that in a copy, never in `roles/` itself:** another session could deploy the broken role from
this checkout. `tests/service-roles/README.md` shows how to make one. `STOP_AT_FIRST=1` ends the run at the first check that fails, since a broken script
waits for half a minute each time.

| In `roles/pbs_tailscale_certificate/` | What goes red |
| --- | --- |
| `chmod 0640` becomes `chmod 0600` in the script | The role runs |
| The script's line with `systemctl reload-or-restart` is gone | The role runs |
| The script's `if` that ends with "PBS already serves this certificate." is gone | A second run changes nothing |
| The script's `if` that ends with "PBS was stopped." is gone | With PBS stopped by hand the job leaves it stopped |
| The script's line `trap 'rm -r "$new"' EXIT` is gone | nothing else is left there |
| The script's `if` about `$tasks` is gone | and leaves PBS alone |
| Where PBS doesn't say what is running, the script goes on instead of ending | With new files that PBS hasn't loaded the job fails |
| `OnBootSec=` is gone from the timer | and has a next run |
| `OnUnitActiveSec=` is gone from the timer | and then one every hour |
