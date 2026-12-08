#!/usr/bin/env bash
# Tests for ../asrock-bmc-bios-flash.sh, run against a stub curl. The stub records each call's argv
# and stdin, and answers like the BMC for the paths the script uses. No network and no BMC.
#
# Run:  scripts/tests/asrock-bmc-bios-flash.test.sh
set -uo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SCRIPT=$HERE/../asrock-bmc-bios-flash.sh
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/bin"
IMAGE=$WORK/BIOS.ROM
printf 'xxxx@ROMED8-2Txxxx' > "$IMAGE"
CA=$WORK/ca.pem
echo dummy > "$CA"
LOG=$WORK/curl.log
PASS='Zq9-pw"x\y'    # a " and a \, so the escaping is exercised

cat > "$WORK/bin/curl" <<'STUB'
#!/usr/bin/env bash
log=${STUB_LOG:?}
{ echo "=== CALL"; for a in "$@"; do printf 'ARGV %s\n' "$a"; done; } >> "$log"
url=""; out=""; hdr=""; fmt=""; method=GET; readstdin=0
while [ $# -gt 0 ]; do
    case $1 in
        -o) out=$2; shift 2 ;;
        -D) hdr=$2; shift 2 ;;
        -w) fmt=$2; shift 2 ;;
        -X) method=$2; shift 2 ;;
        -K) [ "$2" = "-" ] && readstdin=1; shift 2 ;;
        -H|--cacert|--max-time|--form) shift 2 ;;
        https://*) url=$1; shift ;;
        *) shift ;;
    esac
done
if [ "$readstdin" = 1 ]; then
    while IFS= read -r line; do printf 'STDIN %s\n' "$line" >> "$log"; done
fi
path=/${url#https://*/}
case "$method $path" in
    "GET /redfish/v1/Systems") body='{"Members":[{"@odata.id":"/redfish/v1/Systems/Self"}]}' ;;
    "GET /redfish/v1/Systems/Self") body='{"Manufacturer":"ASRockRack","Model":"ROMED8-2T","PowerState":"On","BiosVersion":"P3.90"}' ;;
    "GET /redfish/v1/UpdateService") body="{\"HttpPushUriTargetsBusy\": ${STUB_BUSY:-false}, \"ServiceEnabled\": true}" ;;
    "POST /redfish/v1/UpdateService/upload")
        printf 'HTTP/1.1 202 Accepted\r\nLocation: /redfish/v1/TaskService/Tasks/7\r\n\r\n' > "$hdr"
        printf '{"@odata.id":"/redfish/v1/TaskService/Tasks/7","TaskState":"New"}' > "$out"
        [ -n "$fmt" ] && printf '202'
        exit 0 ;;
    "GET /redfish/v1/TaskService/Tasks/7") body="{\"TaskState\": \"${STUB_TASK:-Completed}\", \"TaskStatus\": \"OK\", \"PercentComplete\": 100}" ;;
    *) echo "stub curl: unexpected $method $path" >&2; exit 22 ;;
esac
if [ -n "$out" ]; then printf '%s' "$body" > "$out"; else printf '%s' "$body"; fi
STUB
chmod 755 "$WORK/bin/curl"

run() {
    : > "$LOG"
    OUT=$(PATH="$WORK/bin:$PATH" STUB_LOG="$LOG" POLL_SECONDS=0 BMC_USER=tester \
        BMC_PASS="${TEST_PASS-$PASS}" STUB_BUSY="${TEST_BUSY:-false}" STUB_TASK="${TEST_TASK:-Completed}" \
        "$SCRIPT" bmc.example "$IMAGE" --cacert "$CA" "$@" 2>&1)
    RC=$?
}
FAILS=0
check() {
    local name=$1; shift
    if "$@"; then echo "PASS $name"; else echo "FAIL $name"; printf '%s\n' "$OUT" | sed 's/^/    /'; FAILS=$((FAILS + 1)); fi
}
rc_is() { [ "$RC" -eq "$1" ]; }
rc_not_zero() { [ "$RC" -ne 0 ]; }
posted() { grep -qxF 'ARGV https://bmc.example/redfish/v1/UpdateService/upload' "$LOG"; }
not_posted() { ! posted; }
no_curl() { ! [ -s "$LOG" ]; }
has_argv() { grep -qxF "ARGV $1" "$LOG"; }
pass_not_in_argv() { ! grep '^ARGV' "$LOG" | grep -qF 'Zq9-pw'; }

# 1. Dry run: reads, sends nothing.
run --model ROMED8-2T --settings overwrite
check "dry run exits 0" rc_is 0
check "dry run sends no POST" not_posted

# 2. Overwrite with the default power action: the FAQ's request exactly.
run --model ROMED8-2T --settings overwrite --apply
check "apply exits 0 on a completed task" rc_is 0
check "apply sends the POST" posted
check "overwrite is Config 4, shutdown is Action 3" has_argv 'OemParameters={"ImageType":"BIOS", "Config": 4, "Action": 3};type=application/json'
check "UpdateParameters part" has_argv 'UpdateParameters={"Targets":["/redfish/v1/UpdateService/FirmwareInventory/BIOS"]};type=application/json'
check "UpdateFile part" has_argv "UpdateFile=@$IMAGE"
check "If-None-Match header" has_argv 'If-None-Match: W/"1667287258"'
check "Expect header" has_argv 'Expect:'
# 5. Credentials: never on a command line; on stdin, escaped for curl's config syntax.
check "password never in argv" pass_not_in_argv
check "credentials on stdin, escaped" grep -qxF 'STDIN user = "tester:Zq9-pw\"x\\y"' "$LOG"

# 3. Preserve.
run --model ROMED8-2T --settings preserve --apply
check "preserve is Config 2" has_argv 'OemParameters={"ImageType":"BIOS", "Config": 2, "Action": 3};type=application/json'

# 4. The other power actions.
run --model ROMED8-2T --settings overwrite --power on-shutdown --apply
check "on-shutdown is Action 1" has_argv 'OemParameters={"ImageType":"BIOS", "Config": 4, "Action": 1};type=application/json'
run --model ROMED8-2T --settings overwrite --power now --apply
check "now is Action 2" has_argv 'OemParameters={"ImageType":"BIOS", "Config": 4, "Action": 2};type=application/json'

# 6. Refusals, each before any curl call.
run --model ROMED8-2T --apply
check "no --settings is refused" rc_not_zero
check "no --settings: no curl call" no_curl
run --model ROMED8-2T --settings sometimes --apply
check "unknown --settings is refused" rc_not_zero
check "unknown --settings: no curl call" no_curl
run --model OTHERBOARD --settings overwrite --apply
check "a model not in the image is refused" rc_not_zero
check "model mismatch: no curl call" no_curl
TEST_PASS="" run --model ROMED8-2T --settings overwrite --apply
check "an empty BMC_PASS is refused" rc_not_zero
check "empty BMC_PASS: no curl call" no_curl

# 7. A busy update service blocks --apply.
TEST_BUSY=true run --model ROMED8-2T --settings overwrite --apply
check "busy service is refused" rc_not_zero
check "busy service: no POST" not_posted

# 8. A task that fails fails the run.
TEST_TASK=Exception run --model ROMED8-2T --settings overwrite --apply
check "a task Exception exits non-zero" rc_not_zero

if [ "$FAILS" -eq 0 ]; then echo "all passed"; else echo "$FAILS failed"; exit 1; fi
