#!/usr/bin/env bash
# The real playbook-default-locale.yaml and the real configure_server, on containers of every system that the hosts run, through real
# restarts. README.md says what each check shows.
#
#   cd ansible
#   tests/default-locale/run.sh
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
HERE=$PWD/tests/default-locale
OUT=$HERE/out
export DEFAULT_LOCALE_TEST=default-locale-test-$$ ANSIBLE_FORKS=20
# No vault, and no group_vars, which hold vaulted values: tests/strata-model/run.sh has the reasons.
export ANSIBLE_VAULT_PASSWORD_FILE=$PWD/tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""

# The containers by what they get: the role on Debian's kind of system, the role on all, and never the role.
DEBIAN="media-01 claude-01 turingpi-rk1-01 docker-01 turingpi-jetson-01 nas-01 backup-01 vdesktop-01 pi-camera new-machine"
WITH_ROLE="$DEBIAN htpc-01 pikvm offsite-pikvm"
WITHOUT_ROLE="without-ubuntu-2404 without-ubuntu-2604 without-debian-13"
ALL="$WITH_ROLE $WITHOUT_ROLE no-locale baseline-ubuntu baseline-fedora"

image() { # <container>: the image it runs
  case $1 in
    media-01 | claude-01 | turingpi-rk1-01 | without-ubuntu-2604) echo ubuntu-26.04 ;;
    docker-01 | turingpi-jetson-01 | without-ubuntu-2404) echo ubuntu-24.04 ;;
    nas-01) echo ubuntu-22.04 ;;
    backup-01 | vdesktop-01 | without-debian-13) echo debian-13 ;;
    pi-camera) echo debian-12 ;;
    new-machine) echo debian-13-bare ;;
    htpc-01 | baseline-fedora) echo fedora ;;
    no-locale) echo fedora-bare ;;
    pikvm | offsite-pikvm) echo arch ;;
    baseline-ubuntu) echo ubuntu-26.04-baseline ;;
  esac
}
build() { # <image>
  local image=$1; shift
  case $image in
    arch) set -- --platform linux/amd64 --file "$HERE/Dockerfile.arch" ;;
    fedora) set -- --file "$HERE/Dockerfile.fedora" ;;
    fedora-bare) set -- --file "$HERE/Dockerfile.fedora" --build-arg LANGPACK= ;;
    debian-13-bare) set -- --build-arg IMAGE=debian:13 --build-arg PACKAGES= ;;
    ubuntu-26.04-baseline) set -- --build-arg IMAGE=ubuntu:26.04 --build-arg "PACKAGES=curl git gpg locales mosh sudo tmux tzdata vim" ;;
    *) set -- --build-arg "IMAGE=${image%-*}:${image##*-}" ;;
  esac
  docker build --quiet "$@" --tag "default-locale-test:$image" "$HERE" >/dev/null 2>"$OUT/build-$image.log" && return
  docker image inspect "default-locale-test:$image" >/dev/null 2>&1 && echo "note  $image wasn't built again, its last image is used (out/build-$image.log)" || echo "no image: $image"
}

fails=0
ok() { echo "ok    $1 (${SECONDS} s)"; }
fail() { echo "FAIL  $1 (${SECONDS} s)"; fails=$((fails + 1)); }
check() { local name=$1; shift; if "$@" >"$OUT/check" 2>&1; then ok "$name"; else fail "$name"; sed 's/^/        /' "$OUT/check" | head -n 40; fi; }
is() { [ "$1" = "$2" ] || { diff <(echo "$2") <(echo "$1"); return 1; }; }

on() { local h=$1; shift; docker exec "$DEFAULT_LOCALE_TEST-$h" "$@"; }
each() { # <function> <container>...: for all of them at once
  local f=$1 h pids=""; shift
  for h in "$@"; do "$f" "$h" & pids="$pids $!"; done
  wait $pids
}
# systemd doesn't start in the emulated containers. They only sleep, and get what a boot does to /etc from systemd-tmpfiles alone.
emulated() { [ "$(image "$1")" = arch ]; }
start() {
  local run=(docker run --rm --detach --name "$DEFAULT_LOCALE_TEST-$1" --privileged --cgroupns=private --tmpfs /run --tmpfs /run/lock)
  if emulated "$1"; then run+=(--platform linux/amd64 default-locale-test:arch sleep infinity); else run+=("default-locale-test:$(image "$1")"); fi
  "${run[@]}" >/dev/null && ready "$1"
}
# degraded: a container can't load kernel modules, and systemd counts that as a failed unit.
ready() {
  emulated "$1" && return
  for _ in $(seq 100); do
    case $(on "$1" systemctl is-system-running 2>/dev/null) in running | degraded) return 0 ;; esac
    sleep 0.2
  done
  echo "systemd isn't up in $1"
}
restart() {
  docker restart --timeout 2 "$DEFAULT_LOCALE_TEST-$1" >/dev/null && ready "$1"
  ! emulated "$1" || on "$1" systemd-tmpfiles --create --boot >"$OUT/boot-$1.log" 2>&1
}
stop() { docker kill "$DEFAULT_LOCALE_TEST-$1" >/dev/null 2>&1; }

play() { # <name> <arguments>: one run of Ansible. out/<name>.log is what it printed, out/<name>.changed what it changed
  local name=$1 rc; shift
  .venv/bin/ansible-playbook -i "$HERE/inventory.yaml" "$@" >"$OUT/$name.log" 2>&1
  rc=$?
  awk '/^(TASK|RUNNING HANDLER) \[/ { task = $0; sub(/^[^[]*\[/, "", task); sub(/\][ *]*$/, "", task); sub(/^.* : /, "", task) }
       /^changed: \[/ { host = $2; gsub(/[][]/, "", host); print host ": " task }' "$OUT/$name.log" | sort >"$OUT/$name.changed"
  return $rc
}
role() { # <name>: the playbook, on all that get the role. Its two plays run side by side, which halves the time
  play "$1-pikvms" playbook-default-locale.yaml --limit pikvm,offsite-pikvm & local pikvms=$!
  play "$1" playbook-default-locale.yaml --limit 'with_role:!pikvm:!offsite-pikvm'
  wait $pikvms
  cat "$OUT/$1-pikvms.log" >>"$OUT/$1.log"
  sort -o "$OUT/$1.changed" "$OUT/$1.changed" "$OUT/$1-pikvms.changed"
}
complete() { # <name> <number>: that many containers took part in the run, and nothing failed
  [ "$(grep -cE ' unreachable=0 +failed=0 ' "$OUT/$1.log")" = "$2" ] || { grep -A3 -E '^(fatal|\[ERROR\])' "$OUT/$1.log"; grep -A20 '^PLAY RECAP' "$OUT/$1.log"; return 1; }
}
failed_at() { awk '/^TASK \[/ { task = $0 } /^fatal: / { sub(/^.* : /, "", task); sub(/\][ *]*$/, "", task); print task }' "$OUT/$1.log"; } # <name>: the tasks that failed
unchanged() { complete "$1" "$2" && is "$(cat "$OUT/$1.changed")" ""; }

# What a new login gets, whether the locale is there, the two files, and how often the list has the locale.
state() {
  local look='echo "${LANG:-none}, $(locale -a | grep -cix "en_US.utf-\?8") such locale"' login
  case $(image "$1") in
    fedora* | arch) login=$(on "$1" env -i bash -lc "$look") ;;
    *) login=$(on "$1" su - daemon -s /bin/sh -c "$look") ;;
  esac
  echo "$1: login $login, conf $(on "$1" sh -c 'tr "\n" "|" </etc/locale.conf'), old $(on "$1" readlink /etc/default/locale || echo -), on the list $(on "$1" sh -c 'grep -cE "^en_US.UTF-8 UTF-8" /etc/locale.gen 2>/dev/null')"
}
look() { state "$1" >"$OUT/state-$1"; }
right() { # every container that gets the role
  local h want bad=0
  each look $WITH_ROLE
  for h in $WITH_ROLE; do
    want="$h: login en_US.UTF-8, 1 such locale, conf LANG=en_US.UTF-8|, old"
    case $(image "$h") in fedora) want="$want -, on the list " ;; arch) want="$want -, on the list 1" ;; *) want="$want ../locale.conf, on the list 1" ;; esac
    is "$(cat "$OUT/state-$h")" "$want" || bad=1
  done
  return $bad
}
services() { # what systemd gives to the services of each container
  local h
  for h in "$@"; do echo "$h: $(on "$h" systemctl show-environment | sed -n 's/^LANG=//p')"; done
}
logins() { local h; for h in "$@"; do echo "$h: $(on "$h" su - daemon -s /bin/sh -c 'echo "${LANG:-none}"')"; done; }
upgrade() { # what an upgrade of the packages locales and systemd does
  on "$1" sh -c 'DEBIAN_FRONTEND=noninteractive dpkg-reconfigure locales; systemd-tmpfiles --create' >"$OUT/upgrade-$1.log" 2>&1
}

I="Install the locales package" G="Generate the locale" L="Keep the locale on the list that locale-gen reads"
D="Set the default locale" K="Make /etc/default/locale a link to it"
first() { # what the first run changes
  sort <<EOF
media-01: $D
claude-01: $D
turingpi-rk1-01: $D
docker-01: $D
docker-01: $K
turingpi-jetson-01: $L
turingpi-jetson-01: $D
nas-01: $D
nas-01: $K
backup-01: $D
backup-01: $K
vdesktop-01: $G
vdesktop-01: $D
pi-camera: $G
pi-camera: $D
pi-camera: $K
new-machine: $I
new-machine: $G
new-machine: $D
htpc-01: $D
offsite-pikvm: $G
offsite-pikvm: $L
offsite-pikvm: $D
EOF
}

mkdir -p "$OUT"
trap 'each stop $ALL' EXIT
# shellcheck disable=SC2046 # one word per image
each build $(for h in $ALL; do image "$h"; done | sort -u)
each start $ALL
play seed "$HERE/seed.yml"
check "Every container starts with its host's files" complete seed "$(echo $ALL | wc -w | tr -d ' ')"
check "Without the role, a login has the locale before a restart" is "$(logins $WITHOUT_ROLE)" "$(for h in $WITHOUT_ROLE; do echo "$h: en_US.UTF-8"; done)"

# Beside the others: configure_server, and the machine that can't have the locale.
baseline() { ANSIBLE_ROLES_PATH=$HERE/stubs:$PWD/roles play "$1" "$HERE/baseline.yml"; }
{ baseline baseline-1; baseline baseline-2; } & beside=$!
play no-locale playbook-default-locale.yaml --limit no-locale & no_locale=$!
play failing-pikvm playbook-default-locale.yaml --limit offsite-pikvm -e default_locale_lang=xx_XX.UTF-8
check "On a PiKVM a locale that doesn't exist fails the role" is "$(failed_at failing-pikvm)" "$G"
check "  ro is called after rw all the same" is "$(on offsite-pikvm cat /run/rw-ro)" "$(printf 'rw\nro')"
check "  and the default is as it was" is "$(on offsite-pikvm cat /etc/locale.conf)" "LANG=C.UTF-8"

n=$(echo $WITH_ROLE | wc -w | tr -d ' ')
role first
check "The first run works everywhere" complete first "$n"
check "  and changes on each host what it should" is "$(cat "$OUT/first.changed")" "$(first)"
check "Every login has the locale, and the files are right" right
role second
check "A second run changes nothing" unchanged second "$n"

each restart $WITH_ROLE $WITHOUT_ROLE
check "Without the role, a restart takes the locale away" is "$(logins $WITHOUT_ROLE)" "$(printf 'without-ubuntu-2404: C.UTF-8\nwithout-ubuntu-2604: none\nwithout-debian-13: C')"
check "With it, every login still has the locale" right
check "  and so has every service" is "$(services $DEBIAN htpc-01)" "$(for h in $DEBIAN htpc-01; do echo "$h: en_US.UTF-8"; done)"
role third
check "  and a run changes nothing" unchanged third "$n"

each upgrade $DEBIAN
check "After upgrades of locales and systemd, all is as it was" right
role fourth
check "  and a run changes nothing" unchanged fourth "$n"

wait $no_locale
check "Without the locale in Fedora's image, the role stops at its check" is "$(failed_at no-locale)" "Check that the system has the locale"
check "  and the default is as it was" is "$(on no-locale cat /etc/locale.conf)" "LANG=C.UTF-8"
wait $beside
check "configure_server runs on Ubuntu and on Fedora Atomic" complete baseline-1 2
check "  and sets the default locale" is "$(grep ": $D" "$OUT/baseline-1.changed")" "$(printf 'baseline-fedora: %s\nbaseline-ubuntu: %s' "$D" "$D")"
check "  a second time it changes nothing" unchanged baseline-2 2
exit $((fails > 0))
