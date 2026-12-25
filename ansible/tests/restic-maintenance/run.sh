#!/usr/bin/env bash
# The real role restic_maintenance, with restic_rest_server and healthchecks_service, on a Debian 13 stand-in with systemd: its jobs run
# through their units, on a made-up laptop's backups. README.md says what each check shows.
#
#   cd ansible
#   tests/restic-maintenance/run.sh          # both parts, side by side
#   tests/restic-maintenance/run.sh jobs     # one part, with its lines as they come
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
HERE=$PWD/tests/restic-maintenance
IMAGE=restic-maintenance-test:13
# No vault, and no group_vars, which hold vaulted values: tests/strata-model/run.sh has the reasons.
export ANSIBLE_VAULT_PASSWORD_FILE=$PWD/tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""

if [ $# -ne 1 ]; then
  mkdir -p "$HERE/out"
  docker build --quiet --tag "$IMAGE" "$HERE" >/dev/null || exit 1
  bad=0
  for part in role jobs; do "$0" "$part" >"$HERE/out/$part.log" 2>&1 & pids+=("$!:$part"); done
  for p in "${pids[@]}"; do
    if wait "${p%%:*}"; then echo "PASS  ${p#*:}"; else echo "FAIL  ${p#*:}"; bad=1; fi
    grep -E '^(ok|FAIL|note) ' "$HERE/out/${p#*:}.log" | sed 's/^/        /'
  done
  exit "$bad"
fi

M=restic-maintenance-test-$1-$$
W=$(mktemp -d)
fails=0
trap 'docker rm --force --volumes "$M" >/dev/null 2>&1; rm -r "$W"' EXIT

ok() { echo "ok    $1 (${SECONDS} s)"; }
fail() { echo "FAIL  $1 (${SECONDS} s)"; fails=$((fails + 1)); }
check() { local name=$1; shift; if "$@" >"$W/check" 2>&1; then ok "$name"; else fail "$name"; sed 's/^/        /' "$W/check" | tail -n 100; fi; }
not() { ! "$@"; }
is() { echo "is: $1"; echo "wanted: $2"; [ "$1" = "$2" ]; }
count() { echo $(($(wc -w <<<"$1"))); }
has() { echo "$1" | tail -n 5; grep -qF -- "$2" <<<"$1"; }
soon() { local i; for ((i = 0; i < 100; i++)); do "$@" >/dev/null 2>&1 && return 0; sleep 0.2; done; "$@"; }
on() { docker exec "$M" "$@"; }

run() { # a playbook, and the rest goes to it
  .venv/bin/ansible-playbook -i "$HERE/inventory.ini" -e "ansible_host=$M" "$@" >"$W/play.log" 2>&1
  local rc=$?
  echo "note  $(basename "$1" .yml): rc=$rc $(sed -n 's/^.*\(changed=[0-9]*\).*\(failed=[0-9]*\).*/\1 \2/p' "$W/play.log")"
  [ $rc -eq 0 ] || grep -E -A3 '^(fatal|\[ERROR\])' "$W/play.log" | cut -c1-300
  return $rc
}
play() { run "$HERE/role.yml" "$@"; }
refused() { local why=$1; shift; not "$@" && { grep -F -- "$why" "$W/play.log" | cut -c1-200 | grep .; }; }
unchanged() { grep -E 'changed=' "$W/play.log"; grep -qE 'changed=0 ' "$W/play.log"; }

docker run --detach --name "$M" --privileged --cgroupns=private --tmpfs /run --tmpfs /run/lock "$IMAGE" >/dev/null || exit 1
# degraded: a container can't load kernel modules, and systemd counts that as a failed unit.
soon on sh -c 'systemctl is-system-running | grep -qE "running|degraded"'
# systemd hands a job its password through a mount, which takes what a real machine has: mounts that are shared. Docker's aren't.
on mount --make-rshared /
docker cp --quiet "$HERE/machine.py" "$M:/root/machine.py"
on systemd-run --quiet --unit pings python3 /root/machine.py pings
# Stands in for zfs: one snapshot, from when /run/zfs-snapshot says.
on sh -c 'printf "#!/bin/sh\ncat /run/zfs-snapshot 2>/dev/null\n" >/usr/local/sbin/zfs; chmod +x /usr/local/sbin/zfs'
# In the jobs part the cleanup waits seconds for a lock, not hours.
check "The roles run" play $([ "$1" = jobs ] && echo "-e lock_wait=8s")

next_run() { on sh -c "date -d \"\$(systemctl show --property NextElapseUSecRealtime --value restic-laptop-$1.timer)\" '+%a %H:%M'"; }
units() { on sh -c 'cat /etc/systemd/system/restic-laptop-*.service'; }

if [ "$1" = role ]; then
  check "The units have no mistakes" is "$(on sh -c 'systemd-analyze verify /etc/systemd/system/restic-laptop-*.service /etc/systemd/system/restic-laptop-*.timer 2>&1')" ""
  check "Each job is on its timer" is "$(next_run cleanup), $(next_run test-restore), $(on systemctl is-enabled restic-laptop-read-data.timer)" "Sun 08:30, Sun 10:30, enabled"
  check "No job has started by itself" is "$(on sh -c 'cat /run/pings 2>/dev/null')" ""
  play || fails=$((fails + 1))
  check "A second run changes nothing" unchanged
  play -e '{"test_restore_on_calendar": "Mon *-*-* 05:00:00"}' || fails=$((fails + 1))
  check "A new time counts at once" is "$(next_run test-restore)" "Mon 05:00"
  check "Without the checks' UUIDs, the jobs are written without pings" play -e '{"without_checks": true}'
  check "  and none is left in them" not has "$(units)" "healthchecks@"
  for bad in '{"restic_maintenance_sets": [{"path": "/Users/me", "keep": {"daily": 1}}]}' '{"restic_maintenance_sets": [{"path": "/a*", "keep": {"daily": 1}, "test_databases": ["x"]}]}' \
    '{"restic_maintenance_sets": [{"path": "/a", "keep": {"dayly": 1}, "test_databases": ["x"]}]}' '{"restic_maintenance_name": "rest-server"}'; do
    check "Refused: $bad" refused "README, Inputs" play -e "$bad"
  done
  exit $((fails > 0))
fi

# --- jobs ---------------------------------------------------------------------------------------------------------------------------
job() { on systemctl start "restic-laptop-$1.service"; }
log() { on journalctl --no-pager --output cat --unit "restic-laptop-$1.service"; }
pinged() { on grep -F "/ping/uuid-$1/$2 " /run/pings; }
laptop() { on python3 /root/machine.py "$@"; }
hand() { on restic-laptop --no-lock "$@"; }
backups() { hand snapshots --json --path "$1" | python3 -c 'import json, sys; print(" ".join(sorted(b["short_id"] for b in json.load(sys.stdin) if b["paths"] == [sys.argv[1]])))' "$1"; }
rule() { hand snapshots --json --path "$1" | python3 -c 'import json, sys; json.dump([b for b in json.load(sys.stdin) if b["paths"] == [sys.argv[1]]], sys.stdout)' "$1" | docker exec -i "$M" python3 /root/machine.py left "$2" "$3"; }
HOME_SET=/Users/me APPS=/Users/me/Library/Containers
check "The laptop backs up through the server" laptop laptop
all=$(backups $HOME_SET)

# The playbook that forgets single backups: the three oldest of the home folder, and then all of one path.
forget() { local ids=$1; shift; run playbook-backup-01-forget-restic-backups.yaml -e restic=/usr/local/bin/restic-laptop -e "{\"unwanted\": [\"${ids// /\", \"}\"]}" "$@"; }
oldest=$(hand snapshots --json --path $HOME_SET | python3 -c 'import json, sys; print(*[b["id"] for b in sorted(json.load(sys.stdin), key=lambda b: b["time"]) if b["paths"] == ["/Users/me"]][:3])')
only_apps=$(hand snapshots --json --path $APPS | python3 -c 'import json, sys; print(*[b["id"] for b in json.load(sys.stdin)])')
check "By itself, the playbook for single backups only shows them" forget "$oldest"
check "  all three" is "$(grep -cE '"msg": "[0-9a-f]{8}, .*/Users/me, ' "$W/play.log")" 3
check "It won't forget them without a ZFS snapshot" refused "has no ZFS snapshot from the last 48 hours" forget "$oldest" -e '{"forget_backups": true}'
check "  or the last backup of a path" refused "is the last backup of $APPS" forget "$only_apps" -e '{"forget_backups": true}'
check "  and so nothing is gone" is "$(backups $HOME_SET) $(count "$(backups $APPS)")" "$all $(count "$only_apps")"

check "Without a ZFS snapshot the cleanup fails" not job cleanup
check "  and says so in its ping" soon has "$(sleep 2; pinged cleanup 255)" "has no ZFS snapshot from the last 48 hours"
check "  and nothing is gone" is "$(backups $HOME_SET)" "$all"
on sh -c 'date +%s -d "-3 days" >/run/zfs-snapshot'
check "One from three days ago is too old" not job cleanup
on sh -c 'date +%s -d "-1 day" >/run/zfs-snapshot'
check "With one, the playbook forgets the three" forget "$oldest" -e '{"forget_backups": true}'
check "  and no other" is "$(count "$(backups $HOME_SET)")" "$(($(count "$all") - 3))"
check "  and has nothing left to do" forget "$oldest" -e '{"forget_backups": true}'
check "  the second time" unchanged
on cp -a /srv/restic/laptop /root/before

# A backup is running: a large new file at 400 KiB a second, about 7 seconds.
on sh -c 'head -c 3000000 /dev/urandom >/Users/me/new'
on sh -c 'RESTIC_PASSWORD=not-a-real-password RESTIC_CACHE_DIR=/root/laptop-cache restic -r rest:http://laptop:not-a-password@127.0.0.1:8000/laptop/ --limit-upload 400 backup --host laptop --exclude /Users/me/Library/Containers /Users/me >/run/client.log 2>&1; echo "exit $?" >>/run/client.log' &
soon on sh -c '[ -n "$(ls /srv/restic/laptop/locks)" ]'
on systemctl start --no-block restic-laptop-cleanup.service; sleep 1
on systemctl start --no-block restic-laptop-test-restore.service; sleep 1
check "A test restore waits for a cleanup that is at work" has "$(on systemctl list-jobs --no-pager | tr -s ' ')" "restic-laptop-test-restore.service start waiting"
check "  which waits for the laptop's backup" not on grep -q exit /run/client.log
wait
check "  which is stored" has "$(on tail -n 1 /run/client.log)" "exit 0"
expected_home=$(rule $HOME_SET 30 12) expected_apps=$(rule $APPS 7 3)
soon on sh -c '! systemctl is-active --quiet restic-laptop-cleanup.service && ! systemctl list-jobs --no-pager | grep -q restic-laptop'
check "Then the cleanup went through" soon has "$(sleep 1; pinged cleanup 0)" "no errors were found"
check "  and leaves what the rule says of the home folder" is "$(backups $HOME_SET)" "$expected_home"
check "  and of the folder with a rule of its own" is "$(backups $APPS)" "$expected_apps"
check "  and really deleted" has "$(log cleanup)" "total prune:"
check "  and then the test restore did" soon has "$(pinged test-restore 0)" "Everything came back."
check "Nothing it restored is left" not on test -e /run/restic-laptop-test-restore

check "The laptop can go on: another backup" laptop backup
check "  and everything comes back through the server" on sh -c 'RESTIC_PASSWORD=not-a-real-password restic --quiet --no-cache -r rest:http://laptop:not-a-password@127.0.0.1:8000/laptop/ restore latest --path /Users/me --target /root/back && diff -r --exclude Containers /Users/me /root/back/Users/me'

# A lock that nobody will ever remove: the restic of a backup that waits for its input is killed.
on sh -c 'sleep 60 | RESTIC_PASSWORD=not-a-real-password restic --no-cache -r rest:http://laptop:not-a-password@127.0.0.1:8000/laptop/ backup --stdin >/dev/null 2>&1 & p=$!; while [ -z "$(ls /srv/restic/laptop/locks)" ]; do sleep 0.1; done; kill -KILL $p'
check "A dead lock stops restic" not on restic-laptop forget --dry-run --keep-last 1
check "  but not the cleanup, which removes it" job cleanup
check "  after waiting" has "$(log cleanup)" "successfully removed 1 locks"

on touch /run/before
check "Every stored byte is read" job read-data
check "  and its ping says so" soon has "$(sleep 1; pinged read-data 0)" "read all data"
job test-restore
check "Neither of the two reading jobs left anything in the repository" is "$(on find /srv/restic -newer /run/before)" ""

laptop backup --without Library/Messages/chat.db
check "A database that isn't in the newest backup fails the test restore" not job test-restore
check "  and its ping names it" soon has "$(sleep 1; pinged test-restore 255)" "Library/Messages/chat.db isn"

check "All files in the repository are the server's" is "$(on find /srv/restic ! -user restic-rest-server)" ""
check "Only root can read the file with the password" not on setpriv --reuid=restic-rest-server --regid=restic-rest-server --clear-groups cat /etc/restic-maintenance/laptop.password

# What a rollback of the dataset does: the repository is as it was before the cleanup, and the laptop doesn't know.
on systemctl stop restic-rest-server
on sh -c 'mv /srv/restic/laptop /root/after && cp -a /root/before /srv/restic/laptop'
on systemctl start restic-rest-server
check "Back to before the cleanup, the laptop goes on with its next backup" laptop backup
check "  every backup is whole" hand check
check "  and those that were forgotten are there again" test "$(count "$(backups $HOME_SET)")" -gt "$(count "$expected_home")"

on sh -c 'p=$(find /srv/restic/laptop/data -type f -size +1M | head -n 1); chmod u+w "$p"; printf x | dd of="$p" bs=1 seek=100000 conv=notrunc 2>/dev/null'
check "One changed byte in the repository fails the read" not job read-data
check "  and its ping says so" soon has "$(sleep 1; pinged read-data 255)" "repository contains errors"
check "Each job said that it started" is "$(on grep -c '/start ' /run/pings)" "$(on grep -cE '/(0|255) ' /run/pings)"
exit $((fails > 0))
