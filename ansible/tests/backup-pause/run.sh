#!/usr/bin/env bash
# The Mac's pause script, files/macbook-pro-01/backup-pause.sh.j2, against a throwaway Grafana in a container and a stand-in for
# Healthchecks. Runs on a Mac, for its date command. Grafana gets a token with the same rights as the real one: Edit on the folder of
# the one rule.
#
#   cd ansible
#   tests/backup-pause/run.sh            # under a minute, once grafana/grafana:13.4.1 is here
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
HERE=$PWD/tests/backup-pause PY=${PY:-$PWD/.venv/bin}
export ANSIBLE_VAULT_PASSWORD_FILE=$PWD/tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""
G=backup-pause-test-$$ W=$(mktemp -d) ADMIN=made-up-admin-$RANDOM$RANDOM KEY=made-up-key-$RANDOM$RANDOM fails=0
trap 'kill $FAKE; wait $FAKE 2>/dev/null; docker rm --force --volumes "$G" >/dev/null 2>&1; rm -r "$W"' EXIT
ok() { if [ "$2" = "$3" ]; then echo "ok    $1"; else echo "FAIL  $1: is '$2', wanted '$3'"; fails=$((fails + 1)); fi; }

KEY=$KEY "$PY/python" "$HERE/fake-healthchecks.py" "$W/calls" > "$W/port" 2>/dev/null & FAKE=$!
mkdir -p "$W/provisioning/alerting" "$W/provisioning/datasources"; : > "$W/calls"
cp tests/grafana-service-account/testdata.yaml "$W/provisioning/datasources/"
sed 's/FOLDER_OF_THE_MAC_RULE/the Mac/' tests/grafana-service-account/rules.yaml.in > "$W/provisioning/alerting/rules.yaml"
docker create --name "$G" -p 127.0.0.1::3000 -e GF_SECURITY_ADMIN_USER=admin -e "GF_SECURITY_ADMIN_PASSWORD=$ADMIN" grafana/grafana:13.4.1 >/dev/null || exit 1
docker cp "$W/provisioning/." "$G:/etc/grafana/provisioning/" >/dev/null && docker start "$G" >/dev/null || exit 1
URL=http://$(docker port "$G" 3000 | head -1)
admin() { curl -sS --max-time 10 -u "admin:$ADMIN" -H 'Content-Type: application/json' "$@"; }
for _ in $(seq 120); do [ "$(admin "$URL/api/v1/provisioning/alert-rules" 2>/dev/null | jq length 2>/dev/null)" = 2 ] && break; sleep 0.4; done
ID=$(admin -X POST -d '{"name":"resticbar","role":"None"}' "$URL/api/serviceaccounts" | jq .id)
TOKEN=$(admin -X POST -d '{"name":"resticbar"}' "$URL/api/serviceaccounts/$ID/tokens" | jq -r .key)
FOLDER=$(admin "$URL/api/folders" | jq -r '.[] | select(.title == "the Mac") | .uid')
admin -X POST -d '{"permission":"Edit"}' "$URL/api/access-control/folders/$FOLDER/users/$ID" >/dev/null

# One folder for each case: the script, and beside it the two keys.
make() { # case, Grafana's address, Healthchecks' key, the second check's UUID
  mkdir -p "$W/$1"; echo "Authorization: Bearer $TOKEN" > "$W/$1/grafana"; echo "X-Api-Key: $3" > "$W/$1/healthchecks"
  jq -n --arg dir "$W/$1" --arg grafana "$2" --arg hc "http://127.0.0.1:$(cat "$W/port")" --arg second "$4" '{backup_pause_keys_dir: $dir, backup_pause_grafana_url: $grafana,
    backup_pause_grafana_rule: "restic-backup-stale", backup_pause_margin_minutes: 120, backup_pause_healthchecks_url: $hc, backup_pause_checks: {home: "uuid-1", containers: $second}}' > "$W/$1/vars.json"
  "$PY/ansible-playbook" -i localhost, -e "@$W/$1/vars.json" "$HERE/render.yml" > "$W/$1/log" 2>&1 || { tail -20 "$W/$1/log"; exit 1; }
}
jobs=()
make good "$URL" "$KEY" uuid-2 & jobs+=($!)
make gone "$URL" "$KEY" gone & jobs+=($!)
make key "$URL" wrong-key uuid-2 & jobs+=($!)
make down http://127.0.0.1:1 "$KEY" uuid-2 & jobs+=($!)
for job in "${jobs[@]}"; do wait "$job" || exit 1; done

silences() { admin "$URL/api/alertmanager/grafana/api/v2/silences" | jq -c "[.[] | select(.status.state == \"active\")] | $1"; }
at() { date -u -v"+$1" +%Y-%m-%dT%H:%M:%SZ; }
near() { local a b; a=$(date -j -u -f %Y-%m-%dT%H:%M:%S "${1%%.*}" +%s 2>/dev/null) || { echo "no time: $1"; return; }; b=$(date -j -u -f %Y-%m-%dT%H:%M:%SZ "$2" +%s); [ $((a > b ? a - b : b - a)) -le 5 ] && echo yes || echo "$1, not $2"; }

"$W/good/backup-pause" paused "$(at 3d)" > "$W/out" 2>&1; ok "a pause ends well and says nothing" "$? $(cat "$W/out")" "0 "
ok "Grafana has one silence, on the Mac's rule alone" "$(silences '[length, .[0].matchers[0].name, .[0].matchers[0].value, (.[0].matchers | length)]')" '[1,"__alert_rule_uid__","restic-backup-stale",1]'
ok "until two hours after the pause" "$(near "$(silences '.[0].endsAt' | tr -d '"')" "$(at 74H)")" yes
ok "both checks are paused, once each" "$(sort "$W/calls" | paste -sd ' ' -)" "/api/v3/checks/uuid-1/pause /api/v3/checks/uuid-2/pause"
first=$(silences '.[0].id'); : > "$W/calls"
"$W/good/backup-pause" resumed > "$W/out" 2>&1; ok "its end too" "$? $(cat "$W/out")" "0 "
ok "the same silence now ends in two hours" "$(silences '[length, .[0].id]') $(near "$(silences '.[0].endsAt' | tr -d '"')" "$(at 2H)")" "[1,$first] yes"
ok "and no check was touched" "$(cat "$W/calls")" ""
"$W/good/backup-pause" paused "$(at 10d)" > "$W/out" 2>&1; ok "another pause right after moves it again" "$? $(silences '[length, .[0].id]') $(near "$(silences '.[0].endsAt' | tr -d '"')" "$(at 242H)")" "0 [1,$first] yes"
admin -X DELETE "$URL/api/alertmanager/grafana/api/v2/silence/$(tr -d '"' <<<"$first")" >/dev/null; : > "$W/calls"
"$W/good/backup-pause" resumed > "$W/out" 2>&1; ok "an end without a silence makes one for two hours" "$? $(silences length) $(near "$(silences '.[0].endsAt' | tr -d '"')" "$(at 2H)")" "0 1 yes"

# What fails is tried again for a while, so the three run at once. Meanwhile a list of all running programs is taken.
jobs=()
for c in gone key down; do ( s=$SECONDS; "$W/$c/backup-pause" paused "$(at 1d)" > "$W/$c/out" 2>&1; echo "$? $((SECONDS - s))" > "$W/$c/end" ) & jobs+=($!); done
sleep 2; ps -axww -o command > "$W/ps"; wait "${jobs[@]}"
ok "a check that isn't there is named" "$(cut -d' ' -f1 "$W/gone/end") $(cat "$W/gone/out")" "1 containers: The requested URL returned error: 404"
ok "a wrong key too, for both" "$(cut -d' ' -f1 "$W/key/end") $(cat "$W/key/out")" "1 containers: The requested URL returned error: 401; home: The requested URL returned error: 401"
ok "without Grafana the checks are paused all the same" "$(cut -d' ' -f1 "$W/down/end") $(grep -c '^Grafana: ' "$W/down/out") $(grep -c uuid-2 "$W/calls")" "1 1 1"
ok "each in under 60 seconds" "$(cat "$W"/{gone,key,down}/end | awk '$2 >= 60' | wc -l | tr -d ' ')" 0
ok "no key is in the arguments of a running program, curl among them" "$(grep -c -e "$TOKEN" -e "$KEY" "$W/ps") $(grep -q "^curl .*/pause" "$W/ps" && echo curl)" "0 curl"
ok "or in what the script says" "$(cat "$W"/*/out "$W/out" | grep -c -e "$TOKEN" -e "$KEY" -e wrong-key)" 0
for a in "" "paused" "paused tomorrow" "resumed now" "other"; do "$W/good/backup-pause" $a > "$W/out" 2>&1; ok "called with '$a' it does nothing" $? 64; done
[ $fails -eq 0 ] && echo "all ok (${SECONDS} s)" || { echo "$fails failed (${SECONDS} s)"; exit 1; }
