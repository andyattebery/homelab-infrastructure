#!/usr/bin/env bash
# Runs the real playbook-htpc-01.yaml (tag zinc) and playbook-htpc-01-zinc-bench.yaml against containers that stand in for htpc-01, one for each
# case, side by side, and cases.sh for gpu-mode. README.md says what is real in them.
#
#   cd ansible
#   tests/htpc-zinc/run.sh              every case
#   tests/htpc-zinc/run.sh <case...>    only these. PLAYBOOK, BENCH and FILES take a changed copy, to see a case fail
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
playbook=${PLAYBOOK:-playbook-htpc-01.yaml}; bench=${BENCH:-playbook-htpc-01-zinc-bench.yaml}; files=${FILES:-$root/files/htpc-01}
prefix=htpc-zinc-$$
out=$(mktemp -d)
trap 'docker ps --all --quiet --filter "name=$prefix" | xargs docker rm --force --volumes > /dev/null; rm -rf "$out"' EXIT
cd "$root"
docker build --quiet --tag htpc-zinc-test "$here" > /dev/null || exit 1
export ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""
key=fixturekey0123456789

# stand_in: a container named $name with real systemd and Podman's real generator, which makes zinc.service of the unit. The unit runs the real
# llama-swap, and that starts the stand-in for ZINC.
stand_in() {
  docker run --detach --privileged --name "$name" --volume "$here":/test:ro --volume "$files":/files:ro htpc-zinc-test > /dev/null
  docker exec -i "$name" bash -e <<'IN'
until systemctl is-system-running 2> /dev/null | grep -qE 'running|degraded'; do sleep 0.2; done
mkdir -p /state /run/media/system/data /etc/containers/systemd
touch /state/podman /state/images /state/seen; echo right > /state/zinc; echo 1 > /state/loads
mount --bind /run/media/system/data /run/media/system/data
install -m 755 /test/stubs/zinc-podman /usr/bin/podman; install -m 755 /test/stubs/zinc /usr/local/bin/zinc
printf 'model.gguf 90000\nmtp.gguf 3000\ndflash.gguf 2000\nvision.gguf 1000\n' > /state/zinc-files
printf '[Network]\n' > /etc/containers/systemd/caddy.network
printf '[Service]\nExecStart=/usr/bin/sleep infinity\n' > /etc/systemd/system/comfyui.service
systemctl daemon-reload
IN
}
# play <playbook> <extra vars...>: one run, into $output.
play() {
  output=$(timeout 100 .venv/bin/ansible-playbook -i htpc-01, "$1" \
    -e ansible_connection=community.docker.docker -e ansible_host="$name" -e ansible_user=root \
    -e ansible_python_interpreter=/usr/bin/python3.14 -e ansible_become=false -e bench_fetch_to="$out/fetched-$name" \
    -e zinc_api_key=$key -e zinc_models_attributes= \
    -e '{"zinc_model_files": {"model.gguf": 90000, "mtp.gguf": 3000, "dflash.gguf": 2000, "vision.gguf": 1000}}' \
    -e zinc_model_sha256="$(head -c 90000 /dev/zero | shasum -a 256 | cut -d' ' -f1)" "${@:2}" 2>&1); rc=$?
}
deploy() { play "$playbook" --tags zinc "$@"; }
expect() { # <what> <command...>
  if "${@:2}"; then echo "ok    $title: $1"; else echo "FAIL  $title: $1"; cut -c1-300 <<< "$output" | tail -25 | sed 's/^/        /'; fi; }
says()   { grep -qF -- "$1" <<< "$output"; }
hides()  { ! says "$1"; }
inside() { docker exec "$name" bash -c "$1" > /dev/null 2>&1; }
ask()    { docker exec "$name" curl -s --max-time 30 -H "Authorization: Bearer ${2-$key}" -H 'Content-Type: application/json' -o /tmp/said -w '%{http_code}' ${1:+-d "$1"} "http://127.0.0.1:8090${3:-/v1/chat/completions}"; }
is()     { [ "$1" = "$2" ]; }
until_()  { local i; for i in {1..60}; do inside "$1" && return 0; sleep 0.25; done; return 1; }
Z=/run/media/system/data/zinc
image=$(sed -n 's/^ *zinc_image: //p' "$playbook")
hi='{"model":"qwen4-35b-a3b","messages":[{"role":"user","content":"hi"}]'
engine="pgrep -f '^/usr/local/bin/zinc serve '"

install() {
  title="first deploy"; stand_in; inside 'systemctl start comfyui.service'
  deploy
  expect "exits 0" is "$rc" 0
  expect "leaves ComfyUI alone, and ZINC off" inside 'systemctl is-active comfyui.service && ! systemctl is-active zinc.service && systemctl cat zinc.service'
  expect "shows what ZINC says about the card" says "Compute target: gfx1201"
  expect "has the image and the whole model" inside "grep -qxF $image /state/images && [ \$(stat -c %s $Z/models/zinc/models/models/qwen4-35b-a3b-q4k-m/model.gguf) = 90000 ]"
  expect "gives the download no rights" inside "grep 'model pull' /state/podman | grep -- '--cap-drop all' | grep -q -- '--security-opt no-new-privileges'"
  expect "never asks a registry for the image" inside "! grep -q '^pull' /state/podman"
  expect "keeps the key out of the unit, and its file closed" inside "! grep -q $key /etc/containers/systemd/zinc.container && [ \$(stat -c %a $Z/zinc.env) = 600 ]"
  expect "never prints the key" hides "$key"
  title="the same again"
  deploy
  # The playbook mounts the data disk first, and here that is a change every time.
  expect "changes nothing" says "changed=1 "
  expect "builds and downloads once" inside "[ \$(grep -c '^build' /state/podman) = 1 ] && [ \$(grep -c 'model pull' /state/podman) = 1 ]"
  title="pqup"
  output=$(docker exec "$name" env PQUP_WRAPPED=1 pqup 2>&1); rc=$?
  expect "goes through, and doesn't pull ZINC's image" is "$rc" 0
  title="a new version while ZINC runs"
  inside 'systemctl start zinc.service'; until_ "$engine"
  deploy -e zinc_image=localhost/zinc:next
  expect "exits 0" is "$rc" 0
  expect "runs the new image" inside "systemctl is-active zinc.service && grep '^run .*localhost/zinc:next -config' /state/podman"
  expect "deletes the old one" inside "[ \"\$(cat /state/images)\" = localhost/zinc:next ]"
  title="another setting for ZINC while it runs"
  deploy -e zinc_image=localhost/zinc:next -e '{"zinc_env": ["ZINC_DFLASH=off"]}'; until_ "$engine"
  expect "restarts it with that setting" inside "tr '\\0' '\\n' < /proc/\$($engine)/environ | grep -qx ZINC_DFLASH=off"
  title="a new key while ZINC is off"
  inside 'systemctl stop zinc.service'
  deploy -e zinc_image=localhost/zinc:next -e zinc_api_key=anotherkey9876543210
  expect "keeps ZINC off" inside "grep -q anotherkey $Z/zinc.env && ! systemctl is-active zinc.service"
}
unit() {
  title="the unit"; stand_in; deploy; inside 'systemctl start zinc.service'
  line=$(docker exec "$name" grep '^run .*-config' /state/podman)
  for want in '--ulimit memlock=-1:-1' '--publish 127.0.0.1:8090:8080' "--env-file $Z/zinc.env" '--device /dev/kfd' '--device /dev/dri' '--cap-drop all' \
      '--security-opt=no-new-privileges' '--pull never' "-v $Z/models:/cache:ro" "-v $Z/config:/config:ro" '--network systemd-caddy' --init; do
    expect "podman run gets $want" grep -qF -- "$want" <<< "$line"
  done
  for want in OOMPolicy=kill ManagedOOMPreference=omit; do
    expect "the service has $want" inside "systemctl show zinc.service -p ${want%=*} | grep -qx $want"
  done
  expect "systemd takes the network block" inside 'systemctl show zinc.service -p IPAddressDeny | grep -q 0.0.0.0/0 && systemctl show zinc.service -p IPAddressAllow | grep -q 10.89.0.0/16'
  expect "nothing starts it at boot but gpu-mode" inside '[ -z "$(systemctl show zinc.service -p WantedBy --value)" ]'
  expect "a stop is no failure" inside 'systemctl stop zinc.service; ! systemctl is-failed zinc.service'
}
serving() {
  title="a start"; stand_in; deploy; inside "sed -i 's/ttl: 3600/ttl: 5/' $Z/config/llama-swap.yaml; echo 3 > /state/loads"
  busy() { docker exec "$name" bash /files/sleep-inhibitor.d/zinc.sh; }
  state() { docker exec "$name" bash -c "mkdir -p /drm/card1/device; printf 'DRIVER=amdgpu\nPCI_ID=1002:7550\n' > /drm/card1/device/uevent; echo 0 > /drm/card1/device/mem_info_vram_used; echo 1 > /drm/card1/device/mem_info_vram_total
    GPU_MODE_SYSFS_DRM=/drm bash /files/gpu-mode.sh status" | sed -n 's/^Qwen4: *//p'; }
  busy; expect "the sleep check says idle while it is off" is $? 1
  inside 'systemctl start zinc.service'; until_ "$engine"
  expect "loads Qwen4 without a request" inside "$engine"
  expect "gpu-mode says starting" is "$(state)" starting
  busy; expect "the sleep check says busy while it loads" is $? 0
  expect "a request waits for the model, and is answered" is "$(ask "$hi}")" 200
  expect "gpu-mode says loaded" is "$(state)" loaded
  title="a request"
  expect "is refused without a key" is "$(ask "$hi}" "")" 401
  expect "is refused with a wrong key" is "$(ask "$hi}" wrongkey)" 401
  expect "can't unload the model without a key" is "$(ask "" "" /unload)" 401
  last() { docker exec "$name" tail -1 /state/seen; }
  gave() { last | python3 -c 'import json, sys; b = json.load(sys.stdin); sys.exit(any(b.get(k) != v for k, v in json.loads(sys.argv[1]).items()))' "$1"; }
  expect "thinks and samples as Qwen wants it if it doesn't say" gave '{"reasoning_effort": "high", "temperature": 1.0, "top_p": 0.95, "top_k": 20}'
  ask "$hi,\"temperature\":0,\"reasoning_effort\":\"low\"}" > /dev/null
  expect "keeps what it does say, a temperature of 0 too" gave '{"reasoning_effort": "low", "temperature": 0}'
  # Hermes 1.1.2: its main requests, and the one for a chat's title (plugins/model-providers/custom, agent/title_generator.py).
  # Each request is put together first: the Mac's bash 3.2 takes braces with a comma apart inside "$( )".
  body="$hi,\"reasoning_effort\":\"medium\",\"tools\":[{\"type\":\"function\",\"function\":{\"name\":\"x\",\"parameters\":{}}}]}"
  expect "from Hermes is answered" is "$(ask "$body")" 200
  expect "and ZINC gets its tools" gave '{"reasoning_effort": "medium", "temperature": 1.0, "tools": [{"type": "function", "function": {"name": "x", "parameters": {}}}]}'
  body="$hi,\"reasoning_effort\":\"none\",\"max_tokens\":64,\"response_format\":{\"type\":\"json_schema\",\"json_schema\":{}}}"
  expect "from Hermes for a title is answered" is "$(ask "$body")" 200
  expect "and ZINC is told not to think" gave '{"reasoning_effort": "none", "temperature": 1.0, "max_tokens": 64}'
  expect "what ZINC says is in the journal" inside "journalctl -u zinc.service -o cat | grep -q 'a message of its own'"
  title="the name without thinking"
  short=${hi/qwen4-35b-a3b/qwen4-35b-a3b-no-thinking}
  expect "is answered" is "$(ask "$short}")" 200
  expect "tells ZINC so" gave '{"reasoning_effort": "none", "chat_template_kwargs": {"enable_thinking": false}}'
  expect "takes a request that turns thinking off in Qwen's way" is "$(ask "$short,\"enable_thinking\":false}")" 200
  expect "doesn't load the model a second time" inside "[ \$($engine | wc -l) = 1 ]"
  title="an idle hour (5 seconds here)"
  until_ "! $engine"
  expect "ends ZINC, and llama-swap runs on" inside "! $engine && systemctl is-active zinc.service"
  expect "gpu-mode says unloaded" is "$(state)" unloaded
  busy; expect "the sleep check says idle" is $? 1
  expect "the next request loads it again" is "$(ask "$hi}")" 200
  title="ZINC can't load"; inside 'echo crash > /state/zinc; systemctl restart zinc.service; sleep 1'
  code=$(ask "$hi}")
  expect "a request gets an error, soon" test "$code" -ge 500
  expect "llama-swap runs on, and the PC can sleep" inside "systemctl is-active zinc.service && ! bash /files/sleep-inhibitor.d/zinc.sh"
  inside 'echo right > /state/zinc'
  expect "it works again without a restart" is "$(ask "$hi}")" 200
}
download() {
  model=$Z/models/zinc/models/models/qwen4-35b-a3b-q4k-m/model.gguf
  title="a damaged download"; stand_in; inside 'echo broken > /state/zinc-pull'
  deploy
  expect "stops, and says why" says "ChecksumMismatch"
  title="a bit flips on the disk"; inside 'echo flipped > /state/zinc-pull'
  deploy
  expect "stops, and says so" says "is damaged on the disk"
  title="ZINC can't use the card"; inside 'touch /state/zinc-no-card; : > /state/podman'
  deploy
  expect "shows its reason" says "ROCm: too old"
  expect "downloads nothing" inside "! grep -q 'model pull' /state/podman"
  title="the next deploy"; inside 'rm /state/zinc-pull /state/zinc-no-card'
  deploy
  expect "replaces the damaged file" inside "cmp <(head -c 90000 /dev/zero) $model"
}
benchmark() {
  title="the benchmark while ZINC is off"; stand_in; deploy
  play "$bench" -e bench_label=one
  expect "stops, and says how to start it" says "gpu-mode llm"
  title="the benchmark"; inside 'systemctl start zinc.service'
  play "$bench" -e bench_label=one -e '{"bench_parts": ["speed", "needles=5000"]}'
  expect "exits 0" is "$rc" 0
  expect "waits for the model first" says "ready: the first word came after"
  expect "shows the results" says "speed, 16K prompt: reads"
  expect "runs every part" says "needles: found"
  expect "brings the results back" test -s "$out/fetched-$name/one/one.json" -a -s "$out/fetched-$name/one/one.log"
  expect "shows and keeps no key" eval 'hides $key && ! grep -rqF $key "$out/fetched-$name"'
  title="the same label again"
  play "$bench" -e bench_label=one
  expect "refuses it" says "one has been used"
  title="a failing engine"; inside 'echo error > /state/zinc; systemctl restart zinc.service'
  play "$bench" -e bench_label=two
  expect "exits non-zero, and says why" says "the engine stopped"
}
gpu_mode() { docker run --rm --entrypoint bash --volume "$here":/test:ro --volume "$files":/files:ro htpc-zinc-test /test/cases.sh; }

cases=(install unit serving download benchmark gpu_mode)
[ $# -gt 0 ] && cases=("$@")
for c in "${cases[@]}"; do ( name=$prefix-${c//_/-}; "$c" ) > "$out/$c" 2>&1 & done
wait
for c in "${cases[@]}"; do cat "$out/$c"; done
failed=$(cat "${cases[@]/#/$out/}" | grep -c '^FAIL'); passed=$(cat "${cases[@]/#/$out/}" | grep -c '^ok')
echo; if [ "$failed" -eq 0 ] && [ "$passed" -gt 0 ]; then echo "all $passed cases ok"; else echo "$failed cases failed, $passed ok"; exit 1; fi
