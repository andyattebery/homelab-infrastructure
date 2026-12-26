#!/usr/bin/env bash
# The real role pbs_tailscale_certificate on a Debian 13 stand-in with systemd. README.md says what each check shows.
#
#   cd ansible
#   tests/pbs-tailscale-certificate/run.sh
#   STOP_AT_FIRST=1 tests/pbs-tailscale-certificate/run.sh     # ends at the first check that fails
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
HERE=$PWD/tests/pbs-tailscale-certificate
IMAGE=pbs-tailscale-certificate-test:13
# No vault, and no group_vars, which hold vaulted values: tests/strata-model/run.sh has the reasons.
export ANSIBLE_VAULT_PASSWORD_FILE=$PWD/tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""

M=pbs-tailscale-certificate-test-$$
W=$(mktemp -d)
fails=0
trap 'docker rm --force --volumes "$M" >/dev/null 2>&1; rm -r "$W"' EXIT

ok() { echo "ok    $1 (${SECONDS} s)"; }
fail() { echo "FAIL  $1 (${SECONDS} s)"; fails=$((fails + 1)); }
check() { local name=$1; shift; if "$@" >"$W/check" 2>&1; then ok "$name"; else fail "$name"; sed 's/^/        /' "$W/check" | tail -n 40; [ -z "${STOP_AT_FIRST:-}" ] || exit 1; fi; }
not() { ! "$@"; }
is() { echo "is:     $1"; echo "wanted: $2"; [ "$1" = "$2" ]; }
soon() { local i; for ((i = 0; i < 50; i++)); do "$@" >/dev/null 2>&1 && return 0; sleep 0.2; done; "$@"; }
on() { docker exec "$M" "$@"; }

play() { # the rest goes to it
  .venv/bin/ansible-playbook -i "$HERE/inventory.ini" -e "ansible_host=$M" "$@" "$HERE/role.yml" >"$W/play.log" 2>&1
  local rc=$?
  [ $rc -eq 0 ] || grep -E -A3 '^(fatal|\[ERROR\])' "$W/play.log" | cut -c1-400
  return $rc
}
unchanged() { grep -E 'changed=' "$W/play.log"; grep -qE 'changed=0 ' "$W/play.log"; }
# systemd refuses the sixth start within ten seconds.
fresh() { on systemctl reset-failed pbs-tailscale-certificate.service 2>/dev/null; }
job() { fresh; on systemctl start pbs-tailscale-certificate.service && return; on journalctl --no-pager --output cat --unit pbs-tailscale-certificate.service | tail -n 5; return 1; }
job_fails() { # with this in its log
  local since; fresh; since=$(on date +%s)
  not on systemctl start pbs-tailscale-certificate.service && on journalctl --no-pager --output cat --since "@$since" --unit pbs-tailscale-certificate.service | grep -F -- "$1"
}
# Which certificate PBS's stand-in serves, and which one Tailscale's keeps.
served() { on sh -c 'openssl s_client -connect 127.0.0.1:8007 </dev/null 2>/dev/null | openssl x509 -noout -fingerprint -sha256 2>/dev/null'; }
in_file() { on openssl x509 -in /etc/proxmox-backup/proxy.pem -noout -fingerprint -sha256; }
kept() { on openssl x509 -in /var/lib/tailscale/crt -noout -fingerprint -sha256 2>/dev/null; }
serves() { [ -n "$(served)" ]; }
same() { local s; s=$(served); [ -n "$s" ] && is "$s" "$(kept)"; }
loads() { on sh -c 'journalctl --output cat --unit proxmox-backup-proxy.service | grep -c "certificate loaded"'; }

docker build --quiet --tag "$IMAGE" "$HERE" >/dev/null || exit 1
docker run --detach --name "$M" --privileged --cgroupns=private --tmpfs /run --tmpfs /run/lock "$IMAGE" >/dev/null || exit 1
# degraded: a container can't load kernel modules, and systemd counts that as a failed unit.
soon on sh -c 'systemctl is-system-running | grep -qE "running|degraded"'

check "PBS starts with a certificate of its own" soon serves
check "The role runs" play
check "PBS serves the certificate that Tailscale keeps" same
check "  from files like PBS's own, and nothing else is left there" is "$(on sh -c 'cd /etc/proxmox-backup && stat -c "%n %U:%G %a" $(ls -A)' | paste -sd ' ' -)" "proxy.key root:backup 640 proxy.pem root:backup 640"
check "The units have no mistakes" is "$(on sh -c 'systemd-analyze verify /etc/systemd/system/pbs-tailscale-certificate.service /etc/systemd/system/pbs-tailscale-certificate.timer 2>&1')" ""
check "The timer is on" is "$(on systemctl is-enabled pbs-tailscale-certificate.timer) $(on systemctl is-active pbs-tailscale-certificate.timer)" "enabled active"
check "  and has a next run" on sh -c 'systemctl show --property NextElapseUSecMonotonic --value pbs-tailscale-certificate.timer | grep "[0-9]"'
check "  and then one every hour" on sh -c 'systemctl show --property TimersMonotonic --value pbs-tailscale-certificate.timer | grep "OnUnitActiveUSec=1h "'

first=$(served) before=$(loads)
check "A second run" play
check "  changes nothing" unchanged
check "  and leaves PBS alone" is "$(loads)" "$before"

on tailscale order 20
on touch /run/no-internet
check "With 20 days left and no internet the job fails" job_fails "acme: no such host"
check "  and PBS goes on with what it has" is "$(served)" "$first"
on rm /run/no-internet
check "With the internet back the job renews" job
check "  and PBS serves the new one" soon same
check "  which is good for 80 days or more" on openssl x509 -in /etc/proxmox-backup/proxy.pem -noout -checkend $((80 * 86400))

# A reload would end this one.
on tailscale order 90
on sh -c 'echo "[{\"worker_type\":\"garbage_collection\"}]" >/run/pbs-tasks'
before=$(loads) old=$(served)
check "While a garbage collection is running the job goes through" job
check "  and leaves PBS alone" is "$(loads)" "$before"
check "  with the file that belongs to what PBS serves" is "$(in_file)" "$old"
check "  and says what it waits for" on sh -c 'journalctl --output cat --unit pbs-tailscale-certificate.service | tail -n 5 | grep garbage_collection'
check "A run of the role says so, too" play
check "  in its output" grep -F garbage_collection "$W/play.log"
on rm /run/pbs-tasks
check "Once it is done the job goes on" job
check "  and PBS serves the new one" soon same

# Files that somebody put there. PBS's own commands refuse to talk to it then, so nobody can say what is running.
on tailscale order 90
on sh -c 'cd /etc/proxmox-backup && cat /var/lib/tailscale/key >proxy.key && cat /var/lib/tailscale/crt >proxy.pem'
before=$(loads)
check "With new files that PBS hasn't loaded the job fails" job_fails "PBS doesn't say what is running"
check "  and leaves PBS alone" is "$(loads)" "$before"
on systemctl restart proxmox-backup-proxy.service
check "  until PBS is restarted" soon same
check "  and then all is well" job

on systemctl stop proxmox-backup-proxy.service
on tailscale order 90
check "With PBS stopped by hand the job runs" job
check "  and leaves it stopped" is "$(on systemctl is-active proxmox-backup-proxy.service)" inactive
on systemctl start proxmox-backup-proxy.service
check "  and PBS serves the new one once it is started" soon same

# What a power cut can leave, and what `tailscale cert` into PBS's own folder leaves. systemd gives up on PBS after five tries, and lets it start
# again ten seconds later.
for broken in ': >proxy.key' 'chown root:root proxy.key; chmod 0600 proxy.key'; do
  on sh -c "cd /etc/proxmox-backup; $broken; systemctl restart proxmox-backup-proxy.service" >/dev/null 2>&1
  sleep 12
  check "PBS can't start after $broken" not serves
  check "  and the job repairs it" job
  check "  so that PBS serves again" soon same
done

check "Another machine's name is refused" not play -e domain=pbs-b.tail.test
check "  with Tailscale's reason" grep -F 'must be one of' "$W/play.log"
check "  and PBS keeps its certificate" same
exit $((fails > 0))
