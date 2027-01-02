#!/usr/bin/env bash
# The role against a real Audiobookshelf on this machine, from ansible/:  roles/docker_compose_audiobookshelf/tests/live.sh
# Needs Docker, and no container called audiobookshelf and no network called traefik: it makes and removes both.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../../.." && pwd); cd "$root" || exit 1
export ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh
[ -z "$(docker ps --all --quiet --filter name='^audiobookshelf$')$(docker network ls --quiet --filter name='^traefik$')" ] || { echo "already there: audiobookshelf or traefik"; exit 1; }
work=$(mktemp -d); mkdir "$work/inbox" "$work/books"; failed=0
cleanup() { docker rm --force --volumes audiobookshelf; docker network rm traefik; rm -r "$work"; }
trap 'cleanup >/dev/null 2>&1' EXIT
# A book that is there before the library is.
mkdir -p "$work/inbox/An Author/A Title"
python3 -c 'import sys,wave; w=wave.open(sys.argv[1],"wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(bytes(160000)); w.close()' "$work/inbox/An Author/A Title/book.wav"
docker network create traefik >/dev/null
export ABS_TEST_PASSWORD; ABS_TEST_PASSWORD=$(openssl rand -hex 12); right=$ABS_TEST_PASSWORD
run() { .venv/bin/ansible-playbook -i "$here/inventory" "$here/live.yml" --extra-vars "work=$work" > "$work/$1.log" 2>&1; }
check() { if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; failed=1; fi; }
changed() { grep -oE 'changed=[0-9]+' "$work/$1.log" | tail -1; }
run first; check "the first run works" "[ $? -eq 0 ]"
url=http://$(docker inspect --format '{{ (index .NetworkSettings.Networks "traefik").IPAddress }}' audiobookshelf)
login=$(curl -s -H 'content-type: application/json' -H 'x-return-tokens: true' "$url/login" -d "{\"username\":\"root\",\"password\":\"$right\"}")
token=$(jq -r .user.accessToken <<<"$login")
libs() { curl -s -H "Authorization: Bearer $token" "$url/api/libraries"; }
check "the account exists and the setting is on" '[ "$(jq -r .serverSettings.storeMetadataWithItem <<<"$login")" = true ]'
filter='.libraries[] | [.name, .provider, ([.folders[].fullPath] | sort | join("+")), (.settings.autoScanCronExpression | tostring)] | join(" ")'
library=$(libs | jq -r "$filter")
check "one library with both folders, no schedule" '[ "$library" = "Audiobooks audible /audiobooks+/inbox null" ]'
id=$(libs | jq -r '.libraries[0].id')
books() { curl -s -H "Authorization: Bearer $token" "$url/api/libraries/$id/items?limit=5" | jq .total; }
for _ in $(seq 15); do [ "$(books)" = 1 ] && break; sleep 1; done
check "it has the book that was there before the library" '[ "$(books)" = 1 ]'
check "and wrote metadata.json beside it" '[ -f "$work/inbox/An Author/A Title/metadata.json" ]'
run second; check "the second run changes nothing" '[ "$(changed second)" = changed=0 ]'
check "still one library" '[ "$(libs | jq ".libraries | length")" -eq 1 ]'
curl -s -o /dev/null -X PATCH -H "Authorization: Bearer $token" -H 'content-type: application/json' "$url/api/settings" -d '{"storeMetadataWithItem":false}'
run third; check "a setting turned off by hand is turned on again, and only that" '[ "$(changed third)" = changed=1 ]'
ABS_TEST_PASSWORD=wrong-on-purpose; run wrong; check "a wrong password fails" "[ $? -ne 0 ]"
check "and says so" 'grep -q "refused audiobookshelf_admin_username" "$work/wrong.log"'
check "no warnings" '! grep -q "WARNING" "$work/first.log"'
check "no password or token in any output" '! grep -qE "$right|wrong-on-purpose|eyJ[A-Za-z0-9_-]{10}" "$work"/*.log'
[ $failed -eq 0 ] || { grep -hE '^(fatal|ERROR)' "$work"/*.log | cut -c1-400; }
exit $failed
