#!/usr/bin/env bash
# The roles that keep the Claude desktop app running where nobody sits: sway_headless_wayland_session without a GPU, wayvnc, firefox and
# claude_desktop, on an Ubuntu 26.04 stand-in with systemd. Nobody signs in. README.md says what each check shows.
#
#   cd ansible
#   tests/claude-desktop/run.sh          # both parts, side by side
#   tests/claude-desktop/run.sh fresh    # one part, with its lines as they come
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
HERE=$PWD/tests/claude-desktop
IMAGE=claude-desktop-test:26.04
REPO=https://downloads.claude.ai/claude-desktop/apt/stable/dists/stable/main
# No vault, and no group_vars, which hold vaulted values: tests/strata-model/run.sh has the reasons.
export ANSIBLE_VAULT_PASSWORD_FILE=$PWD/tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""
mkdir -p "$HERE/out"

if [ $# -ne 1 ]; then
  docker build --quiet --tag "$IMAGE" "$HERE" >/dev/null || exit 1
  bad=0
  for part in fresh upgrade; do "$0" "$part" >"$HERE/out/$part.log" 2>&1 & pids+=("$!:$part"); done
  for p in "${pids[@]}"; do
    if wait "${p%%:*}"; then echo "PASS  ${p#*:}"; else echo "FAIL  ${p#*:}"; bad=1; fi
    grep -E '^(ok|FAIL|note) ' "$HERE/out/${p#*:}.log" | sed 's/^/        /'
  done
  exit "$bad"
fi

M=claude-desktop-test-$1-$$
W=$(mktemp -d)
fails=0
trap 'docker rm --force --volumes "$M" >/dev/null 2>&1; rm -r "$W"' EXIT

ok() { echo "ok    $1 (${SECONDS} s)"; }
fail() { echo "FAIL  $1 (${SECONDS} s)"; fails=$((fails + 1)); }
check() { local name=$1; shift; if "$@" >"$W/check" 2>&1; then ok "$name"; else fail "$name"; sed 's/^/        /' "$W/check" | tail -n 60; fi; }
needed() { local before=$fails; check "$@"; [ "$fails" -eq "$before" ] || exit 1; } # without it, no check after it means anything
not() { ! "$@"; }
is() { echo "is: $1"; echo "wanted: $2"; [ "$1" = "$2" ]; }
has() { echo "$1" | tail -n 5; grep -qF -- "$2" <<<"$1"; }
soon() { local i; for ((i = 0; i < 120; i++)); do "$@" >/dev/null 2>&1 && return 0; sleep 0.5; done; "$@"; }
on() { docker exec "$M" "$@"; }

play() {
  .venv/bin/ansible-playbook -i "$HERE/inventory.ini" -e "ansible_host=$M" "$HERE/role.yml" "$@" >"$W/play.log" 2>&1
  local rc=$?
  cp "$W/play.log" "$HERE/out/play-$M.log"
  echo "note  the roles: rc=$rc $(sed -n 's/^.*\(changed=[0-9]*\).*\(failed=[0-9]*\).*/\1 \2/p' "$W/play.log")"
  [ $rc -eq 0 ] || { grep -E -A3 '^(fatal|\[ERROR\])' "$W/play.log" | cut -c1-400
    on journalctl --no-pager --output cat --lines 5 _SYSTEMD_USER_UNIT=claude-desktop.service + USER_UNIT=claude-desktop.service; }
  return $rc
}
refused() { local why=$1; shift; not "$@" && { grep -F -- "$why" "$W/play.log" | cut -c1-200 | grep .; }; }
unchanged() { grep -E 'changed=' "$W/play.log"; grep -E '^changed:' "$W/play.log" | cut -c1-120; grep -qE 'changed=0 +unreachable=0 +failed=0 ' "$W/play.log"; }

UNITS="sway-headless-wayland.service claude-desktop-keyring.service claude-desktop.service wayvnc.service claude-desktop-upgraded.path"
app() { # as the app's account, with the environment its user manager has
  docker exec --user claude-desktop --workdir /home/claude-desktop --env HOME=/home/claude-desktop --env "XDG_RUNTIME_DIR=/run/user/$uid" \
    --env "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus" "$M" "$@"
}
up() { is "$(app systemctl --user is-active $UNITS | sort | uniq -c | tr -s ' ')" " 5 active"; }
show() { app systemctl --user show "$1" --property "$2" --value; }
locked() { app busctl --user get-property org.freedesktop.secrets /org/freedesktop/secrets/aliases/default org.freedesktop.Secret.Collection Locked; }
runs() { is "$(app cat "/run/user/$uid/claude-desktop.version")" "$1"; }
app_log() { app cat .config/Claude/logs/main.log; }
greeting() { app python3 -c 'import socket
s = socket.create_connection(("127.0.0.1", 5900), 5); print(s.recv(12).decode())'; }
answers() { has "$(greeting)" "RFB 003.008"; }
gets_in() { docker exec --user "$1" "$M" python3 -c 'import socket; socket.create_connection(("127.0.0.1", 5900), 5)'; }
ssh_key() { on sh -c 'ssh-keygen -q -t ed25519 -N "" -f /root/key && install -d -o claude-desktop -g claude-desktop -m 0700 /home/claude-desktop/.ssh &&
  install -o claude-desktop -g claude-desktop -m 0600 /root/key.pub /home/claude-desktop/.ssh/authorized_keys'; }
through_ssh() { # as Screens does it: an ssh login as the account, which opens localhost:5900 on the host
  has "$(on sh -c 'sleep 2 | ssh -i /root/key -o StrictHostKeyChecking=accept-new -W localhost:5900 claude-desktop@localhost | head -c 12' 2>&1)" "RFB 003.008"
}
link() { # opens it with the environment of the app's unit. The app's own can't be read: it writes its name over it.
  app systemd-run --user --quiet --collect --property "EnvironmentFile=/run/user/$uid/wayland-session.env" \
    $(show claude-desktop.service Environment | sed 's/[^ ]*/--setenv=&/g') xdg-open "$1"
}
handed_over() { has "$(app_log)" "second-instance"; }
# The app moves its main process out of its unit when it starts, and what it starts then is outside, too (the role's README, "What the app starts").
slice() { echo "/sys/fs/cgroup/user.slice/user-$uid.slice/user@$uid.service/app.slice"; }
beside_the_app() { # beside_the_app <command>: in the cgroup of the app's main process, where everything is that it starts
  docker exec ${detach:-} "$M" sh -c 'echo $$ >"/sys/fs/cgroup$(cut -d: -f3 "/proc/$0/cgroup")/cgroup.procs" &&
    exec setpriv --reuid claude-desktop --regid claude-desktop --init-groups "$@"' "$(show claude-desktop.service MainPID)" "$@"
}
limited() { # every process of the app is under the slice that has the limit
  local all; all=$(on sh -c 'for p in $(pgrep -f ^/usr/lib/claude-desktop/); do cat "/proc/$p/cgroup"; done')
  sort <<<"$all" | uniq -c
  [ -n "$all" ] && ! grep -qv '/app\.slice/' <<<"$all" && is "$(on cat "$(slice)/memory.max" "$(slice)/memory.swap.max" | paste -sd' ' -)" "$((3 << 30)) 0"
}
back() { is "$(show claude-desktop.service NRestarts)" 1 && up; }

# The volume keeps the packages for the next run. Each part has its own, because apt locks that folder.
docker run --detach --name "$M" --privileged --cgroupns=private --tmpfs /run --tmpfs /run/lock \
  --volume "claude-desktop-test-apt-$1:/var/cache/apt/archives" "$IMAGE" >/dev/null || exit 1
# degraded: a container can't load kernel modules, and systemd counts that as a failed unit.
soon on sh -c 'systemctl is-system-running | grep -qE "running|degraded"'
# The image has no package lists, which would be weeks old by now.
on apt-get update -qq || exit 1

if [ "$1" = upgrade ]; then
  read -r older newest < <(curl -fsS "$REPO/binary-$(on dpkg --print-architecture)/Packages" |
    awk '/^Package: /{p = $2} /^Version: /{if (p == "claude-desktop") print $2}' | sort -V | tail -2 | paste -sd' ' -)
  echo "note  from $older to $newest"
  needed "The version before the newest installs" play -e "{\"claude_desktop_version\": \"$older\"}"
  uid=$(on id -u claude-desktop)
  check "  and runs" soon up
  check "  as that version" runs "$older"
  pid=$(show claude-desktop.service MainPID)
  detach=--detach beside_the_app sleep 3600
  check "Something that the app started runs" soon on pgrep -f "^sleep 3600"
  check "An upgrade that isn't Ansible's" on env DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends "claude-desktop=$newest"
  check "  restarts the app by itself, on the new version" soon runs "$newest"
  check "  as a new process" not is "$(show claude-desktop.service MainPID)" "$pid"
  check "  with nothing of the old one left" not on pgrep -f "^sleep 3600"
  check "  which the journal says" has "$(app journalctl --user --unit claude-desktop-upgraded.service --output cat --no-pager)" "installed: $newest, running: $older. Restarting."
  check "  and it stays up" soon up
  sleep 8
  check "  without a second restart" is "$(app journalctl --user --unit claude-desktop-upgraded.service --output cat --no-pager | grep -c Restarting)" 1
  exit $((fails > 0))
fi

# --- fresh --------------------------------------------------------------------------------------------------------------------------
check "Without a TPM the role stops" refused "can't open /dev/tpmrm0" play -e '{"claude_desktop_require_tpm": true}'
check "  before it installs the app" not on dpkg-query --show claude-desktop
needed "The roles run" play
uid=$(on id -u claude-desktop)
play || fails=$((fails + 1))
check "A second run changes nothing" unchanged
check "The units have no mistakes" is "$(app sh -c 'systemd-analyze --user verify ~/.config/systemd/user/*.service ~/.config/systemd/user/*.path 2>&1')$(on systemd-analyze verify /etc/systemd/system/wayvnc-port.service 2>&1 | grep -i wayvnc)" ""
check "All five units are up" soon up
check "The screen came up without a GPU, at the first try" is "$(on sh -c 'ls /dev/dri 2>/dev/null | wc -l') $(show sway-headless-wayland.service NRestarts)" "0 0"
check "The keyring is open, with nobody logged in" is "$(locked)" "b false"
check "The app writes its log" soon app test -s .config/Claude/logs/main.log
check "The viewer answers its own account" soon answers
check "  on 127.0.0.1 only" is "$(on ss -Htln 'sport = :5900' | awk '{print $4}')" "127.0.0.1:5900"
check "  and refuses root" not gets_in root
check "  and an ordinary account" not gets_in nobody
needed "An ssh key for the account" ssh_key
check "  It answers through ssh as the account" through_ssh
on systemctl restart wayvnc-port.service
check "  The rule holds when it is loaded again" not gets_in nobody
on sh -c 'echo nonsense >>/etc/wayvnc/port.nft; ! systemctl restart wayvnc-port.service 2>/dev/null'
check "  and when its file doesn't load" not gets_in nobody
on sh -c 'sed -i "/^nonsense$/d" /etc/wayvnc/port.nft && nft delete table inet wayvnc'
check "  Without the rule an ordinary account does get in, so it was the rule" gets_in nobody
app systemctl --user restart wayvnc.service >/dev/null 2>&1
sleep 8 # longer than wayvnc takes to open its port, and than one of its retries
check "  and the viewer doesn't start again without it" not answers
on systemctl start wayvnc-port.service
check "  until the rule is back" soon answers
check "The package added no second apt source" not on test -e /etc/apt/sources.list.d/claude-desktop.list
check "Firefox is Mozilla's, not Ubuntu's snap" has "$(on sh -c 'apt-cache policy firefox | sed -n "/\*\*\*/,+1p"')" "packages.mozilla.org"
check "No other account gets a keyring" is "$(on sh -c 'systemctl --global is-enabled gnome-keyring-daemon.service gnome-keyring-daemon.socket' | sort -u)" "disabled"
sleep 20
check "Twenty seconds later the app is still the same process" is "$(show claude-desktop.service NRestarts)" 0
check "  and never said that it can't keep a sign-in" not has "$(app_log)" "session will not persist"

# The two halves of a sign-in: the app opens a web page, and the page hands back through a claude:// link.
pid=$(show claude-desktop.service MainPID)
link "claude://claude.ai/new"
check "A claude:// link reaches the app that runs" soon handed_over
check "  which is still the same process" is "$(show claude-desktop.service MainPID)" "$pid"
link "https://example.com/"
check "A web link opens Firefox" soon on pgrep -f "^firefox https://example.com/"
sleep 8
app sh -c 'set -a; . "$XDG_RUNTIME_DIR/wayland-session.env"; grim -' >"$HERE/out/screen.png"
check "There is a picture of the screen, out/screen.png: look at it" test -s "$HERE/out/screen.png"

check "The memory limit holds for all of the app" limited
# 4 GB and no more: with the limit broken, it would otherwise take all that Docker has.
check "Over it the kernel steps in" not beside_the_app python3 -c "x = [bytearray(100 << 20) for i in range(40)]"
check "  and the app starts again by itself" soon back
check "  and the screen never went away" is "$(show sway-headless-wayland.service NRestarts)" 0

# /dev/null's twin stands in for the TPM, with the group that tpm-udev makes.
tpm='{"claude_desktop_require_tpm": true}'
on sh -c 'groupadd --system tss && mknod -m 0660 /dev/tpmrm0 c 1 3 && chgrp tss /dev/tpmrm0'
check "A TPM that the account may not open stops the role" refused "can't open /dev/tpmrm0" play -e "$tpm"
on usermod --append --groups tss claude-desktop
check "  and still does when its user manager is older than its group" refused "can't open /dev/tpmrm0" play -e "$tpm"
on systemctl restart "user@$uid.service"
check "  With a new user manager all five are up again" soon up
check "  and the role goes on" play -e "$tpm"

docker restart --time 30 "$M" >/dev/null
soon on sh -c 'systemctl is-system-running | grep -qE "running|degraded"'
check "After a reboot all five are up again, with nobody logged in" soon up
check "  and the viewer answers its own account" soon answers
check "  and still refuses an ordinary one" not gets_in nobody
check "  and the keyring is open" is "$(locked)" "b false"

# The control for "never said": without the keyring the app does say it.
app systemctl --user stop claude-desktop.service
app sh -c 'set -a; . "$XDG_RUNTIME_DIR/wayland-session.env"; timeout 25 claude-desktop --password-store=basic --ozone-platform=wayland >/dev/null 2>&1'
check "Without the keyring the app does say that it can't keep a sign-in" has "$(app_log | grep -F 'will not persist')" "session will not persist"
exit $((fails > 0))
