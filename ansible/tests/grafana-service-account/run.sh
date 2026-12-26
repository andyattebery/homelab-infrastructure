#!/usr/bin/env bash
# The real role grafana_service_account against a throwaway Grafana, and scripts/op-store-field.sh against a stand-in for
# 1Password's CLI. README.md says what each check shows.
#
#   cd ansible
#   tests/grafana-service-account/run.sh                      # grafana/grafana:13.4.1
#   tests/grafana-service-account/run.sh latest               # another tag of that image
#   STOP_AT_FIRST=1 tests/grafana-service-account/run.sh      # ends at the first check that fails
set -uo pipefail
cd "$(dirname "$0")/../.." || exit 1
HERE=$PWD/tests/grafana-service-account
TAG=${1:-13.4.1}
# No vault, and no group_vars, which hold vaulted values: tests/strata-model/run.sh has the reasons.
export ANSIBLE_VAULT_PASSWORD_FILE=$PWD/tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""
# With this and -vvv, a run's output holds what Ansible would write to a host's journal. The search for secrets needs it.
export ANSIBLE_INJECT_INVOCATION=true

G=grafana-service-account-test-$$
W=$(mktemp -d)
ADMIN=made-up-admin-$RANDOM$RANDOM
PORT=$(.venv/bin/python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
URL=http://127.0.0.1:$PORT
SILENCES=$URL/api/alertmanager/grafana/api/v2
fails=0 plays=0
trap 'docker rm --force --volumes "$G" >/dev/null 2>&1; rm -r "$W"' EXIT

ok() { echo "ok    $1 (${SECONDS} s)"; }
fail() { echo "FAIL  $1 (${SECONDS} s)"; fails=$((fails + 1)); }
check() { local name=$1; shift; if "$@" >"$W/check" 2>&1; then ok "$name"; else fail "$name"; sed 's/^/        /' "$W/check" | tail -n 40; [ -z "${STOP_AT_FIRST:-}" ] || exit 1; fi; }
not() { ! "$@"; }
is() { echo "is:     $1"; echo "wanted: $2"; [ "$1" = "$2" ]; }
soon() { local i; for ((i = 0; i < 150; i++)); do "$@" >/dev/null 2>&1 && return 0; sleep 0.4; done; "$@"; }

# Requests as Grafana's admin, and with the token the role stored. code prints only the status.
admin() { curl -sS --max-time 20 -u "admin:$ADMIN" -H 'Content-Type: application/json' "$@"; }
token() { curl -sS --max-time 20 -H "Authorization: Bearer $(cat "$W/token")" -H 'Content-Type: application/json' "$@"; }
code() { "$@" -o /dev/null -w '%{http_code}'; }
answers() { curl -fsS --max-time 5 "$URL/api/health"; }
folder() { admin "$URL/api/folders?limit=1000" | jq -r --arg t "$1" '.[] | select(.title == $t) | .uid'; }
rule_folder() { admin "$URL/api/v1/provisioning/alert-rules/$1" | jq -r .folderUID; }
in_folder() { local f; f=$(folder "$2"); [ -n "$f" ] && [ "$(rule_folder "$1")" = "$f" ]; }
account() { admin "$URL/api/serviceaccounts/search?query=resticbar" | jq -c "[.serviceAccounts[] | select(.name == \"resticbar\") | $1]"; }
rights() { admin "$URL/api/access-control/folders/$(folder "$1")" | jq -c --argjson id "$ID" '[.[] | select(.userId == $id) | .permission]'; }
tokens() { admin "$URL/api/serviceaccounts/$ID/tokens" | jq length; }
calls() { wc -l < "$W/token.calls" | tr -d ' '; }

# A silence that lasts five minutes, with these matchers.
at() { .venv/bin/python -c 'import sys, datetime as d; print((d.datetime.now(d.timezone.utc) + d.timedelta(minutes=int(sys.argv[1]))).strftime("%Y-%m-%dT%H:%M:%SZ"))' "$1"; }
silence() { printf '{"matchers": [%s], "startsAt": "%s", "endsAt": "%s", "createdBy": "test", "comment": "test"}' "$1" "$(at 0)" "$(at 5)"; }
RULE='{"name": "__alert_rule_uid__", "value": "restic-backup-stale", "isRegex": false, "isEqual": true}'
OTHER='{"name": "__alert_rule_uid__", "value": "other-backup-rule", "isRegex": false, "isEqual": true}'
MADE_UP='{"name": "made_up_label", "value": "1", "isRegex": false, "isEqual": true}'
makes() { is "$(silence "$1" | code token "${@:3}" -X POST --data @- "$SILENCES/silences")" "$2"; }   # matchers, the status wanted, more for curl
gets() { is "$(code token "${@:2}")" "$1"; }

inputs() { # the store command
  jq -n --arg url "$URL" --arg admin "$ADMIN" --arg store "$1" --arg out "$W/token" '{
    grafana_service_account_url: $url, grafana_service_account_admin_username: "admin", grafana_service_account_admin_password: $admin,
    grafana_service_account_name: "resticbar",
    grafana_service_account_folder_permissions: [{folder: "macbook-pro-01 backup", permission: "Edit"}],
    grafana_service_account_token_store_command: [$store, $out]}' > "$W/inputs.json"
}
play() { # the rest goes to ansible-playbook
  plays=$((plays + 1))
  .venv/bin/ansible-playbook -vvv -i localhost, -e "@$W/inputs.json" "$@" "$HERE/role.yml" >"$W/play-$plays.log" 2>&1
  local rc=$?
  [ $rc -eq 0 ] || grep -E -A3 '^(fatal|\[ERROR\])' "$W/play-$plays.log" | cut -c1-400
  return $rc
}
unchanged() { grep -E 'changed=' "$W/play-$plays.log"; grep -qE 'changed=0 ' "$W/play-$plays.log"; }
said() { grep -c -F -- "$1" "$W/play-$plays.log"; }

# --- Grafana, with both rules in the folder Backup, as the real one has them before the change
# latest is pulled every time: an older image of that name may be here already.
{ [ "$TAG" != latest ] && docker image inspect "grafana/grafana:$TAG" >/dev/null 2>&1; } || docker pull --quiet "grafana/grafana:$TAG" >/dev/null || exit 1
mkdir -p "$W/provisioning/alerting" "$W/provisioning/datasources" "$W/bin"
cp "$HERE/testdata.yaml" "$W/provisioning/datasources/"
sed 's/FOLDER_OF_THE_MAC_RULE/Backup/' "$HERE/rules.yaml.in" > "$W/provisioning/alerting/rules.yaml"
docker create --name "$G" --publish "127.0.0.1:$PORT:3000" --env GF_SECURITY_ADMIN_USER=admin --env "GF_SECURITY_ADMIN_PASSWORD=$ADMIN" "grafana/grafana:$TAG" >/dev/null || exit 1
docker cp "$W/provisioning/." "$G:/etc/grafana/provisioning/" >/dev/null && docker start "$G" >/dev/null || exit 1
soon answers
echo "info  Grafana $(answers | jq -r '.version + ", commit " + .commit')"
soon in_folder restic-backup-stale Backup
check "Grafana starts with both rules in the folder Backup" in_folder other-backup-rule Backup
check "  the Mac backup's rule too" in_folder restic-backup-stale Backup

# --- the rule moves, as rules-backup.yaml moves it
sed 's/FOLDER_OF_THE_MAC_RULE/macbook-pro-01 backup/' "$HERE/rules.yaml.in" > "$W/rules.yaml"
docker cp "$W/rules.yaml" "$G:/etc/grafana/provisioning/alerting/rules.yaml" >/dev/null && docker restart "$G" >/dev/null
soon answers
soon in_folder restic-backup-stale "macbook-pro-01 backup"
check "After a restart with the changed file, the Mac backup's rule is in a folder macbook-pro-01 backup" in_folder restic-backup-stale "macbook-pro-01 backup"
check "  the other rule is still in Backup" in_folder other-backup-rule Backup
check "  and Grafana has each rule once" is "$(admin "$URL/api/v1/provisioning/alert-rules" | jq -c '[.[].uid] | sort')" '["other-backup-rule","restic-backup-stale"]'

# --- the role
inputs "$HERE/store-ok.sh"
check "A wrong admin password stops the role" not play -e grafana_service_account_admin_password=wrong
check "  with a message that says so" said "Grafana answered 401 to the admin login"
check "The role runs" play
check "It made the service account, with the role None" is "$(account .role)" '["None"]'
ID=$(account .id | jq '.[0]')
check "  with Edit on the folder macbook-pro-01 backup" is "$(rights "macbook-pro-01 backup")" '["Edit"]'
check "  and no right on Backup" is "$(rights Backup)" '[]'
check "  and stored one token" is "$(cut -c1-5 "$W/token") $(calls)" "glsa_ 1"
check "A second run" play
check "  changes nothing" unchanged
check "  and stores nothing" is "$(calls)" 1

# --- what the token can do
made=$(silence "$RULE, $MADE_UP" | token -X POST --data @- -w '\n%{http_code}' "$SILENCES/silences")
check "The token makes a silence for the Mac backup's rule" is "$(echo "$made" | tail -n 1)" 202
SILENCE=$(echo "$made" | head -n 1 | jq -r .silenceID)
check "  reads it" is "$(token "$SILENCES/silence/$SILENCE" | jq -r .status.state)" active
check "  and ends it" is "$(code token -X DELETE "$SILENCES/silence/$SILENCE") $(token "$SILENCES/silence/$SILENCE" | jq -r .status.state)" "200 expired"
check "It can't silence a rule in Backup" makes "$OTHER, $MADE_UP" 403
check "  or make a silence that names no rule" makes "$MADE_UP" 403
check "  and Grafana has no silence but the one that was ended" is "$(admin "$SILENCES/silences" | jq -c '[.[].status.state]')" '["expired"]'
check "It can't list the data sources" gets 403 "$URL/api/datasources"
check "  or query one" gets 403 -X POST --data '{"queries": [{"refId": "A", "datasource": {"uid": "testdata"}, "scenarioId": "random_walk"}], "from": "now-5m", "to": "now"}' "$URL/api/ds/query"
check "  or list the users" gets 403 "$URL/api/org/users"
check "  or make a service account" gets 403 -X POST --data '{"name": "another"}' "$URL/api/serviceaccounts"
admin -o /dev/null -X POST --data '{"dashboard": {"uid": "madeup", "title": "A made-up dashboard"}, "overwrite": true}' "$URL/api/dashboards/db"
check "A dashboard outside its folder is there" is "$(code admin "$URL/api/dashboards/uid/madeup")" 200
check "  and the token can't open it" gets 403 "$URL/api/dashboards/uid/madeup"
check "  and finds only its folder when it searches" is "$(token "$URL/api/search" | jq -c '[.[].title] | sort')" '["macbook-pro-01 backup"]'
check "It sees the rules of its folder only" is "$(token "$URL/api/ruler/grafana/api/v1/rules" | jq -c keys)" '["macbook-pro-01 backup"]'
check "It can't delete the rule, which comes from a file" gets 400 -X DELETE "$URL/api/ruler/grafana/api/v1/rules/$(folder "macbook-pro-01 backup")/restic"
check "  which is still there" in_folder restic-backup-stale "macbook-pro-01 backup"
check "A wrong token is refused" is "$(curl -sS -o /dev/null -w '%{http_code}' -H 'Authorization: Bearer glsa_made_up' "$SILENCES/silences")" 401

# --- a second host name, as tsdproxy sends the tailnet's
check "By another host name the token works the same" makes "$RULE, $MADE_UP" 202 -H 'Host: grafana.other.test'
curl -sS -o /dev/null -c "$W/cookies" -H 'Content-Type: application/json' -H 'Host: grafana.other.test' -H 'Origin: https://grafana.other.test' \
  --data "{\"user\": \"admin\", \"password\": \"$ADMIN\"}" "$URL/login"
browser() { curl -sS -o /dev/null -w '%{http_code}' -b "$W/cookies" -H 'Host: grafana.other.test' -H "Origin: $1" -X POST "$URL/api/user/using/1"; }
check "  and a logged-in browser may change things there" is "$(browser https://grafana.other.test)" 200
check "  but not from a page of another site" is "$(browser https://elsewhere.test)" 403

# --- what the role puts back
admin -o /dev/null -X PATCH --data '{"role": "Editor"}' "$URL/api/serviceaccounts/$ID"
check "A role changed by hand" is "$(account .role)" '["Editor"]'
check "  is put back by the next run" play
check "  to None" is "$(account .role)" '["None"]'
admin -o /dev/null -X POST --data '{"permission": ""}' "$URL/api/access-control/folders/$(folder "macbook-pro-01 backup")/users/$ID"
check "A right taken away by hand" is "$(rights "macbook-pro-01 backup")" '[]'
check "  is given again by the next run" play
check "  Edit" is "$(rights "macbook-pro-01 backup")" '["Edit"]'

# --- a token that can't be stored, and renewing
cp "$W/token" "$W/token-1"
inputs "$HERE/store-fail.sh"
check "When a new token can't be stored, the role fails" not play -e '{"grafana_service_account_token_renew": true}'
check "  says so" said "so the service account has none now"
check "  and leaves no token in Grafana" is "$(tokens)" 0
inputs "$HERE/store-ok.sh"
check "The next run makes and stores one" play
check "  which works" makes "$RULE, $MADE_UP" 202
check "  while the first is refused" is "$(curl -sS -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $(cat "$W/token-1")" "$SILENCES/silences")" 401
cp "$W/token" "$W/token-2"
check "Renewing" play -e '{"grafana_service_account_token_renew": true}'
check "  stores another token" not cmp -s "$W/token" "$W/token-2"
check "  and Grafana has one" is "$(tokens)" 1

# --- every task ran, and no secret shows
check "Every task of the role ran, and wasn't only skipped, in one of these $plays runs" .venv/bin/python - "$W" <<'P'
import glob, re, sys, yaml
def names(tasks):
    for t in tasks or []:
        if "block" in t:
            for part in ("block", "rescue", "always"):
                yield from names(t.get(part))
        else:
            yield t["name"]
ran = set()
for log in glob.glob(sys.argv[1] + "/play-*.log"):
    for part in re.split(r"^TASK \[", open(log).read(), flags=re.M)[1:]:
        if re.search(r"^(ok|changed|fatal|failed): ", part, flags=re.M):
            ran.add(part.split("]", 1)[0].removeprefix("grafana_service_account : "))
want = list(names(yaml.safe_load(open("roles/grafana_service_account/tasks/main.yaml"))))
never = [n for n in want if n not in ran]
print(f"{len(want)} tasks, never run: {never}")
sys.exit(1 if never or not want else 0)
P
echo "info  $(tail -n 1 "$W/check")"
check "No run's output holds the admin's password or a token" not grep -l -F -e "$ADMIN" -e "$(cat "$W/token")" -e "$(cat "$W/token-1")" -e "$(cat "$W/token-2")" -e glsa_ "$W"/play-*.log
check "  and each of the $plays outputs names the service account, so the search had something to read" is "$(grep -l resticbar "$W"/play-*.log | wc -l | tr -d ' ')" "$plays"

# --- what the token can do besides: a rule of its own that needs no data source, which Grafana accepts
check "It can make an alert rule of its own in its folder" gets 202 -X POST --data '{"name": "made-by-the-token", "interval": "1m", "rules": [{"for": "5m", "grafana_alert": {"title": "Made by the token", "condition": "A", "no_data_state": "OK", "exec_err_state": "KeepLast", "data": [{"refId": "A", "relativeTimeRange": {"from": 0, "to": 0}, "datasourceUid": "__expr__", "model": {"refId": "A", "type": "math", "expression": "1 > 2"}}]}}]}' "$URL/api/ruler/grafana/api/v1/rules/$(folder "macbook-pro-01 backup")"
check "  but none in Backup" gets 403 -X POST --data '{"name": "made-by-the-token", "interval": "1m", "rules": [{"for": "5m", "grafana_alert": {"title": "Made by the token", "condition": "A", "no_data_state": "OK", "exec_err_state": "KeepLast", "data": [{"refId": "A", "relativeTimeRange": {"from": 0, "to": 0}, "datasourceUid": "__expr__", "model": {"refId": "A", "type": "math", "expression": "1 > 2"}}]}}]}' "$URL/api/ruler/grafana/api/v1/rules/$(folder Backup)"
check "Under Grafana's newer addresses it sees the dashboards of its folder only, which are none" is "$(token "$URL/apis/dashboard.grafana.app/v1beta1/namespaces/default/dashboards" | jq -c '[.items[].metadata.name]')" '[]'
check "  of which the admin sees the one outside it" is "$(admin "$URL/apis/dashboard.grafana.app/v1beta1/namespaces/default/dashboards" | jq -c '[.items[].metadata.name]')" '["madeup"]'
check "  its own folder's rules" is "$(token "$URL/apis/rules.alerting.grafana.app/v0alpha1/namespaces/default/alertrules" | jq -c '[.items[].spec.title] | sort')" '["Made by the token","No new restic backup seen"]'
check "  and no contact points" is "$(token "$URL/apis/notifications.alerting.grafana.app/v0alpha1/namespaces/default/receivers" | jq -c '.items | length')" 0
check "  of which the admin sees at least one" is "$(admin "$URL/apis/notifications.alerting.grafana.app/v0alpha1/namespaces/default/receivers" | jq -c '.items | length > 0')" true
check "It can make a dashboard in its folder" gets 200 -X POST --data "{\"dashboard\": {\"uid\": \"bythetoken\", \"title\": \"Made by the token\"}, \"folderUid\": \"$(folder "macbook-pro-01 backup")\", \"overwrite\": true}" "$URL/api/dashboards/db"
check "  but none outside it" gets 403 -X POST --data '{"dashboard": {"uid": "bythetoken2", "title": "Made by the token, outside"}, "overwrite": true}' "$URL/api/dashboards/db"

# --- what the token can do to its own folder: delete it, with the rule that comes from a file
check "It can delete its folder" gets 200 -X DELETE "$URL/api/folders/$(folder "macbook-pro-01 backup")?forceDeleteRules=true"
check "  and the rule from a file is gone with it" is "$(code admin "$URL/api/v1/provisioning/alert-rules/restic-backup-stale")" 404
docker restart "$G" >/dev/null; soon answers; soon in_folder restic-backup-stale "macbook-pro-01 backup"
check "After a restart Grafana has made the folder and the rule again" in_folder restic-backup-stale "macbook-pro-01 backup"
check "  and the service account has no right on the new folder yet" is "$(rights "macbook-pro-01 backup")" '[]'
check "Then the role runs" play
check "  and the service account has Edit on the folder that is there now" is "$(rights "macbook-pro-01 backup")" '["Edit"]'

# --- the script that stores a field in 1Password, against a stand-in for op
cp "$HERE/op-stand-in" "$W/bin/op"
export OP_LOG=$W/op.log OP_OUT=$W/op-out.json OP_ITEM=$HERE/item.json
store() { PATH=$W/bin:$PATH scripts/op-store-field.sh "Home Lab" Grafana "$@"; }
field() { jq -r --arg s "$1" --arg f "$2" '(.sections[] | select(.label == $s) | .id) as $id | [.fields[] | select(.section.id == $id and .label == $f) | .value] | join(",")' "$OP_OUT"; }
without_value() { store "service account tokens" resticbar </dev/null; }
when_op_fails() { printf made-up-4 | OP_FAIL=1 store "service account tokens" resticbar; }
printf made-up-1 | store "service account tokens" resticbar
check "The store script adds a section and a field" is "$(field "service account tokens" resticbar)" made-up-1
check "  keeps the fields that were there" is "$(jq -c '[.fields[] | select(.section == null) | .value]' "$OP_OUT")" '["made-up-user","made-up-password"]'
check "  asks for the item with its values, so that they aren't lost" grep -qx -- 'item get Grafana --vault Home Lab --format json --reveal' "$OP_LOG"
check "  and never has the value on a command line" not grep -q made-up-1 "$OP_LOG"
cp "$OP_OUT" "$W/item-2.json"; OP_ITEM=$W/item-2.json
printf made-up-2 | store "service account tokens" other
check "A second field goes beside the first" is "$(field "service account tokens" resticbar) $(field "service account tokens" other)" "made-up-1 made-up-2"
cp "$OP_OUT" "$W/item-3.json"; OP_ITEM=$W/item-3.json
printf made-up-3 | store "service account tokens" resticbar
check "A field that exists gets the new value, once" is "$(field "service account tokens" resticbar) $(field "service account tokens" other)" "made-up-3 made-up-2"
: > "$OP_LOG"
check "Without a value it stops" not without_value
check "  before it asks 1Password anything" is "$(wc -l < "$OP_LOG" | tr -d ' ')" 0
check "When 1Password fails, it fails" not when_op_fails
check "  and edits nothing" not grep -q 'item edit' "$OP_LOG"
when_the_edit_is_lost() { printf made-up-5 | OP_DROP=1 store "service account tokens" resticbar; }
check "When 1Password takes the edit and doesn't keep the value, it fails" not when_the_edit_is_lost
check "It reads the field back after every edit" grep -qx -- 'read op://Home Lab/Grafana/service account tokens/resticbar' "$OP_LOG"

echo
[ "$fails" -eq 0 ] && echo "all checks passed" || echo "$fails checks FAILED"
exit "$((fails > 0))"
