#!/usr/bin/env bash
# The real playbook-traefik-remove-certificates.yaml against throwaway machines, each with a Docker of its own, the Traefik that
# docker_compose_traefik deploys, and made-up certificates. README.md says what each scenario shows.
#
#   cd ansible
#   tests/traefik-certificates/run.sh                      # every scenario, side by side
#   tests/traefik-certificates/run.sh refuse               # one, with its lines as they come
#   TRAEFIK=3.8.3 tests/traefik-certificates/run.sh ...    # with the version your hosts have, not the newest
#   NAMES=<file> tests/traefik-certificates/run.sh ...     # with your own names, not the made-up ones in names.yaml
#   PLAYBOOK=<file> tests/traefik-certificates/run.sh ...  # a changed copy, to see a check fail
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
HERE=$PWD/tests/traefik-certificates
PLAYBOOK=${PLAYBOOK:-$PWD/playbook-traefik-remove-certificates.yaml}
NAMES=${NAMES:-$HERE/names.yaml}
IMAGE=traefik:${TRAEFIK:-3}
ALL="take-out-docker-01 take-out-nas-01 take-out-media-01 refuse rejected incomplete put-back cut-off"
# Each host's Ubuntu release.
release() { case $1 in docker-01) echo 24.04 ;; nas-01) echo 22.04 ;; media-01) echo 26.04 ;; esac; }
# No vault and no group_vars: tests/strata-model/run.sh has the reasons.
export ANSIBLE_VAULT_PASSWORD_FILE=$PWD/tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""

if [ $# -ne 1 ]; then
  mkdir -p "$HERE/out"
  # shellcheck disable=SC2086
  [ $# -gt 0 ] || set -- $ALL
  for r in 22.04 24.04 26.04; do docker build --quiet --build-arg "RELEASE=$r" --tag "traefik-certificates-test:$r" "$HERE" >/dev/null & done; wait
  docker pull --quiet "$IMAGE" >/dev/null || docker image inspect "$IMAGE" >/dev/null || exit 1
  bad=0
  for s in "$@"; do "$0" "$s" >"$HERE/out/$s.log" 2>&1 & pids+=("$!:$s"); done
  for p in "${pids[@]}"; do
    if wait "${p%%:*}"; then echo "PASS  ${p#*:}"; else echo "FAIL  ${p#*:}"; bad=1; fi
    grep -E '^(ok|FAIL|note) ' "$HERE/out/${p#*:}.log" | sed 's/^/        /'
  done
  exit "$bad"
fi

S=$1
case $S in take-out-*) HOST=${S#take-out-} ;; put-back) HOST=nas-01 ;; cut-off) HOST=media-01 ;; *) HOST=docker-01 ;; esac
FOLDER=/mnt/data/traefik/letsencrypt; [ "$HOST" = nas-01 ] && FOLDER=/mnt/docker/traefik/letsencrypt
M=traefik-certificates-$S-$$
W=$(mktemp -d)
fails=0
trap 'docker rm --force --volumes "$M" >/dev/null 2>&1; rm -r "$W"' EXIT

ok() { echo "ok    $1"; }
fail() { echo "FAIL  $1"; fails=$((fails + 1)); }
check() { local name=$1; shift; if "$@"; then ok "$name"; else fail "$name"; fi; }
not() { ! "$@"; }
soon() { local i; for ((i = 0; i < 160; i++)); do "$@" >/dev/null 2>&1 && return 0; sleep 0.25; done; return 1; }
on() { docker exec "$M" "$@"; }

play() { # $1 = the log's name, the rest goes to the playbook
  local log=$W/$1.log; shift
  .venv/bin/ansible-playbook -i "$HERE/inventory.ini" -e "machine=$M" -e "key=$W/key" -e "@$NAMES" --limit "$HOST" "$PLAYBOOK" "$@" >"$log" 2>&1
  local rc=$?
  echo "note  $(basename "$log" .log): rc=$rc $(sed -n 's/^.*\(changed=[0-9]*\).*\(failed=[0-9]*\).*/\1 \2/p' "$log")"
  return $rc
}
remove() { play "$@" -e remove_certificates=true; }
said() { grep -qF -- "$2" "$W/$1.log"; }

# acme.json as one line per certificate, with its names and a checksum of the whole entry, and one line for all the rest.
entries() {
  docker exec --interactive "$M" python3 - "$FOLDER/acme.json" <<'PY'
import hashlib, json, sys
store = json.load(open(sys.argv[1]))
checksum = lambda thing: hashlib.sha256(json.dumps(thing, sort_keys=True).encode()).hexdigest()[:16]
for resolver in store.values():
    for certificate in resolver.pop("Certificates"):
        print("+".join([certificate["domain"]["main"], *certificate["domain"].get("sans", [])]).replace(".example.test", ""), checksum(certificate))
print("the-rest", checksum(store))
PY
}
# All that must be as before unless something was taken out: the file, its owner and mode, what is beside it, and since when Traefik runs.
state() { entries; on stat -c '%U:%G %a' "$FOLDER/acme.json"; on ls -A --quoting-style=c "$FOLDER"; on docker inspect traefik --format '{{.State.Running}} {{.State.StartedAt}}'; }
without_start() { sed '$d'; }
# From outside the script: what curl on the machine makes of a page's certificate. 60 is "not valid".
curl_page() { on curl --silent --output /dev/null --max-time 5 --resolve "$1.example.test:443:127.0.0.1" "https://$1.example.test/"; }
valid() { local p; for p in "$@"; do curl_page "$p" || return 1; done; }
invalid() { curl_page "$1"; [ $? -eq 60 ]; }
api() { on curl --silent --resolve "traefik.$HOST.example.test:443:127.0.0.1" "https://traefik.$HOST.example.test/api/$1?per_page=500"; }
loaded() { api certificates | jq -r '.[] | .sans | sort | join("+")' | sed 's/\.example\.test//g' | sort; }
# Traefik takes up to two seconds to notice a new container.
has_page() { grep -qF "Host(\`$1.example.test\`)" <<<"$(api http/routers)"; }
STAY="page-1 page-2 shared-gone+shared traefik.$HOST unlisted"
stays_only() { [ "$(loaded)" = "$(printf '%s\n' $STAY | sort)" ]; }
page() { # $1 = the container's name, $2 = the page's
  on docker run --detach --name "$1" --network traefik --label traefik.enable=true --label "traefik.http.routers.$1.rule=Host(\`$2.example.test\`)" \
    --label "traefik.http.services.$1.loadbalancer.server.port=80" --entrypoint sleep "$IMAGE" infinity >/dev/null
}
# Something in front of docker, for one run. $1 is a shell fragment that sees the arguments and may exit.
sabotage() { printf '#!/bin/sh\n%s\nexec /usr/bin/docker "$@"\n' "$1" | docker exec --interactive "$M" sh -c 'cat >/usr/local/sbin/docker && chmod 755 /usr/local/sbin/docker; rm -f /tmp/once'; }
first() { echo "[ \"\$1\" = $1 ] && [ ! -e /tmp/once ] && touch /tmp/once &&"; }

# ---------- the machine ----------
docker run --detach --privileged --network none --hostname "$HOST" --name "$M" "traefik-certificates-test:$(release "$HOST")" >/dev/null || exit 1
ssh-keygen -q -t ed25519 -N '' -f "$W/key"
docker exec --interactive "$M" install -D -o services -g services -m 600 /dev/stdin /home/services/.ssh/authorized_keys <"$W/key.pub"
soon on docker info || { fail "the machine's Docker starts"; exit 1; }
.venv/bin/python "$HERE/machine.py" "$HOST" "$NAMES" "${IMAGE#traefik:}" | docker exec --interactive "$M" tar -x -C / || exit 1
[ "$S" = put-back ] && on sh -c "mv $FOLDER /tmp/files && mkdir $FOLDER && mount -t tmpfs -o size=300k tmpfs $FOLDER && cp -a /tmp/files/. $FOLDER/ && chown services:services $FOLDER"
docker save "$IMAGE" | docker exec --interactive "$M" docker load >/dev/null
on update-ca-certificates >/dev/null 2>&1
on docker compose --project-directory /opt/docker-compose --file /opt/docker-compose/docker-compose-traefik.yaml --env-file /opt/docker-compose/.env up --detach >/dev/null 2>&1
on docker compose --file /opt/pages.yaml up --detach >/dev/null 2>&1
soon has_page shared && valid page-1 page-2 shared "traefik.$HOST" || { fail "the made-up pages open"; on docker logs traefik; on docker exec traefik tail /logs/traefik.log; exit 1; }
LISTED=$(.venv/bin/python -c 'import sys, yaml; print(*yaml.safe_load(open(sys.argv[1]))["gone"][sys.argv[2]])' "$NAMES" "$HOST")
N=$(wc -w <<<"$LISTED" | tr -d ' ')
state >"$W/before"
echo "note  $HOST: $(on docker exec traefik traefik version | sed -n 's/^Version: *//p'), $(grep -c . <<<"$(loaded)") certificates, $N of them on the list"

as_before() { state | diff "$W/before" - ; }
gives_reason() { grep -qE "It didn't work: [^']*$2" "$W/$1.log" && said "$1" "Everything was put back. Every page has a valid certificate, as before."; }
put_back() { # $1 = the log, $2 = the reason it gives. As before, but for Traefik's start
  check "$1: the run fails" [ "$rc" -ne 0 ]
  check "$1: it says that everything was put back, and why" gives_reason "$1" "$2"
  check "$1: the file, its owner and mode, and the folder are as before" diff <(without_start <"$W/before") <(state | without_start)
  check "$1: Traefik runs, with every certificate" eval 'valid page-1 page-2 shared "traefik.$HOST" "${LISTED%% *}" && [ "$(loaded | wc -l)" -eq $((N + 5)) ]'
  without_start <"$W/before" >"$W/kept"; { cat "$W/kept"; state | tail -1; } >"$W/before"
}

case $S in
take-out-*)
  play show
  check "without the switch it shows the $N names" said show "On the list and here: $N"
  [ "$HOST" != nas-01 ] || check "and the other file in the folder" said show "Also in the folder: 'acme.json"
  check "and changes nothing" as_before
  # An upload that is still running when Traefik is stopped. Docker must not kill Traefik over it.
  docker exec --detach "$M" python3 -c "
import socket, ssl, time
tls = ssl.create_default_context().wrap_socket(socket.create_connection(('127.0.0.1', 443)), server_hostname='page-1.example.test')
tls.sendall(b'POST / HTTP/1.1\r\nHost: page-1.example.test\r\nContent-Length: 100\r\n\r\nthe start')
time.sleep(60)"
  sleep 1
  remove out
  check "with it, the run succeeds" [ $? -eq 0 ]
  check "Traefik had its 10 seconds for an upload that was still running" eval '[ "$(sed -n "s/.* again after \([0-9]*\) s.*/\1/p" "$W/out.log")" -ge 10 ] && ! grep -q "using the force" <<<"$(docker logs "$M" 2>&1)"'
  state >"$W/after"
  diff <(without_start <"$W/before") <(without_start <"$W/after") >"$W/diff"
  # The other file is all that may differ beside the names, on nas-01 only.
  check "just the listed names are gone, everything else in the file is as it was" \
    [ "$(sed -n 's/^< \([^" ]*\) [0-9a-f]*$/\1/p' "$W/diff" | sort)" = "$(tr ' ' '\n' <<<"$LISTED" | sort)" ]
  check "nothing was added" not grep -q '^>' "$W/diff"
  check "the same owner and mode" [ "$(on stat -c '%U:%G %a' "$FOLDER/acme.json")" = "services:services 600" ]
  check "acme.json is alone in its folder" [ "$(on ls -A "$FOLDER")" = acme.json ]
  check "Traefik has the others, and only those" stays_only
  check "every page has a valid certificate" valid page-1 page-2 shared "traefik.$HOST"
  check "a page that is gone has none" invalid "${LISTED%% *}"
  cp "$W/after" "$W/before"
  # What a run leaves behind if the machine loses its power in the middle.
  on sh -c "cp -p $FOLDER/acme.json $FOLDER/acme.json.old && touch $FOLDER/acme.json.new"
  remove again
  check "a second run succeeds" [ $? -eq 0 ]
  check "and changes nothing, but clears away what an interrupted run left" eval 'as_before && said again "changed=0"'
  # There is no way out to Let's Encrypt here, so Traefik says that it failed.
  page back "${LISTED%% *}"
  check "if such a page comes back, Traefik orders a certificate for it" soon on docker exec traefik grep -q "Unable to obtain ACME certificate for domains.*${LISTED%% *}.example.test" /logs/traefik.log
  ;;

refuse)
  list() { printf '{"gone": {"docker-01": ["%s"]}}' "$1"; }
  play no-names -e '{"gone": {}, "old_files": {}}'
  check "without any names it shows the certificates that no page uses" eval 'said no-names "Without a page and not on the list: " && said no-names "${LISTED%% *}" && said no-names "unlisted" && as_before'
  play false -e remove_certificates=false
  check "the switch set to false removes nothing" eval 'said false "On the list and here: $N" && as_before'
  remove has-a-page -e "$(list "${LISTED%% *}\", \"page-1")"; rc=$?
  check "a name that still has a page stops the run" eval '[ $rc -ne 0 ] && said has-a-page "These still have a page: page-1.example.test"'
  check "and nothing changes" as_before
  remove shares -e "$(list shared-gone)"; rc=$?
  check "a name that shares its certificate with a page stops it" eval '[ $rc -ne 0 ] && said shares "with a name that isn'"'"'t on the list: shared-gone.example.test+shared.example.test"'
  check "and nothing changes" as_before
  remove misspelt -e "$(list misspelt)"; rc=$?
  check "a misspelt name is shown, and nothing changes" eval '[ $rc -eq 0 ] && said misspelt "On the list but not here: misspelt" && as_before'
  page new new
  soon has_page new || fail "Traefik notices the new page"
  on cp -p "$FOLDER/acme.json" "$FOLDER/acme.json.old"
  state >"$W/before"
  remove page-without; rc=$?
  check "a page without a valid certificate stops it" eval '[ $rc -ne 0 ] && said page-without "Something is wrong already: new.example.test: "'
  check "and nothing changes, not even the old file that an interrupted run left" as_before
  ;;

rejected)
  sabotage "$(first start) chmod 644 $FOLDER/acme.json"
  remove readable-by-all; rc=$?
  put_back readable-by-all "certificate verify failed: self-signed certificate"
  ;;

incomplete)
  # Traefik starts and every page is fine, but a certificate that should stay is missing: the one without a page.
  sabotage "$(first start) python3 -c 'import json; path = \"$FOLDER/acme.json\"; store = json.load(open(path)); store[\"cloudflare\"][\"Certificates\"].pop(-2); json.dump(store, open(path, \"w\"))'"
  remove one-too-many; rc=$?
  put_back one-too-many "missing in Traefik, or too many: unlisted.example.test"
  ;;

put-back)
  sabotage "$(first start) { echo 'port is already allocated' >&2; exit 1; }"
  remove does-not-start; rc=$?
  put_back does-not-start "docker start traefik: port is already allocated"
  # Every stop works and reports an error all the same.
  sabotage "[ \"\$1\" = stop ] && { /usr/bin/docker \"\$@\"; echo 'did not receive an exit event' >&2; exit 1; }"
  remove stop-with-an-error; rc=$?
  put_back stop-with-an-error "docker stop traefik: did not receive an exit event"
  sabotage "$(first stop) { /usr/bin/docker \"\$@\"; dd if=/dev/zero of=$FOLDER/full bs=1k 2>/dev/null; exit 0; }
[ \"\$1\" = start ] && rm -f $FOLDER/full"
  remove disk-full; rc=$?
  put_back disk-full "\[Errno 28\] No space left on device"
  # The disk turns read-only at the worst moment, so the old file can't go back. Then at least the pages must.
  sabotage "$(first start) { mount -o remount,ro $FOLDER; echo 'port is already allocated' >&2; exit 1; }"
  remove read-only; rc=$?
  check "read-only: the run fails, and doesn't say that everything was put back" eval '[ $rc -ne 0 ] && said read-only "Putting it back didn" && ! said read-only "Everything was put back"'
  check "read-only: Traefik runs, and every page has a valid certificate" valid page-1 page-2 shared "traefik.$HOST"
  check "read-only: the old file is still there" on test -s "$FOLDER/acme.json.old"
  ;;

cut-off)
  sabotage '[ "$1" = stop ] && { /usr/bin/docker "$@"; touch /tmp/stopped; sleep 12; exit 0; }'
  remove cut-off & pid=$!
  soon on test -e /tmp/stopped || fail "Traefik was stopped"
  # Ansible and its connection die while Traefik is stopped, as when the Mac loses its network.
  pkill -KILL -f "$M"
  wait "$pid"
  check "Ansible is gone while Traefik is stopped" eval 'not pgrep -f "$M" >/dev/null && [ "$(on /usr/bin/docker inspect traefik --format "{{.State.Running}}")" = false ]'
  remove second; rc=$?
  check "a second run doesn't get in the way of the first" eval '[ $rc -ne 0 ] && said second "Nothing was changed. Another run is still at work on this host."'
  check "the host finishes by itself" soon eval '[ "$(on ls -A "$FOLDER")" = acme.json ] && stays_only && valid page-1 page-2 shared "traefik.$HOST"'
  check "just the listed names are gone" [ "$(diff "$W/before" <(state) | sed -n 's/^< \([^" ]*\) [0-9a-f]\{16\}$/\1/p' | sort)" = "$(tr ' ' '\n' <<<"$LISTED" | sort)" ]
  ;;
*) echo "no scenario $S (there are: $ALL)" >&2; exit 2 ;;
esac

if [ "$fails" -gt 0 ]; then for l in "$W"/*.log; do echo "== $l"; grep -vE '^$|^(ok|skipping|included):' "$l" | tail -25; done; fi
echo "fails=$fails"
[ "$fails" -eq 0 ]
