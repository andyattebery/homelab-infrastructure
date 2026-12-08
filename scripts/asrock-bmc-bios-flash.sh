#!/usr/bin/env bash
# Flash a BIOS image into an ASRock Rack board through its BMC's Redfish update service, run FROM
# another machine. It sends the request from ASRock Rack's FAQ on updating BIOS and BMC firmware
# over Redfish:
#   POST /redfish/v1/UpdateService/upload, multipart/form-data:
#     UpdateFile        the image
#     UpdateParameters  {"Targets":["/redfish/v1/UpdateService/FirmwareInventory/BIOS"]}
#     OemParameters     {"ImageType":"BIOS", "Config": <2|4>, "Action": <1|2|3>}
#   with the FAQ's headers  If-None-Match: W/"1667287258"  and  Expect: (empty)
# The FAQ's values:
#   - Config 2 preserves the BIOS settings, and 4 overwrites them.
#   - Action 1 updates when the host next shuts down; 2 updates immediately without changing the
#     host's power state; 3 shuts the host down to update, which ASRock recommends.
#
# Why not the BMC web UI: its BIOS Update page offers a "Preserve BIOS configuration" box, but
# documents only what ticking it does. Here the settings choice is explicit and has no default.
#
# Without --apply it only reads, and is safe to re-run:
#   - it checks the image;
#   - it verifies the BMC's certificate and logs in;
#   - it prints the BMC's view of the system and of its update service;
#   - it prints the request --apply would send.
#
# WHAT --apply CHANGES FOR GOOD:
#   - The board's BIOS flash is rewritten with the image.
#   - --settings overwrite (Config 4): the BIOS settings are replaced by the image's defaults.
#     --settings preserve (Config 2): the current settings are kept.
#   - --power shutdown (Action 3, the default): the BMC powers the host off first. Anything running
#     on it stops without an OS shutdown, so shut the OS down cleanly beforehand.
#
# After --apply it watches until the Task ends or --timeout minutes pass, printing each change:
#   - /redfish/v1/UpdateService, which is where ASRock says to check progress;
#   - the Task the BMC returns, if it returns one.
#
# Credentials come from BMC_USER and BMC_PASS in the environment, normally via `op run`.
#   - They reach curl on stdin (-K -), never on a command line, and nothing here prints them.
#   - curl -v is never used: it would print the Authorization header.
#
# TLS is verified against the BMC's hostname.
#   - ASRock BMCs can serve the leaf certificate alone.
#   - Without --cacert, the chain is completed from each certificate's Authority Information
#     Access "CA Issuers" URL (at most 4 hops), on top of the system trust store.
#   - Those fetches are plain HTTP, which is fine: curl still has to chain them to a root the
#     system trusts.
#
# Usage:
#   asrock-bmc-bios-flash.sh <bmc-host> <image> --model <name> --settings <preserve|overwrite>
#       [--power <shutdown|on-shutdown|now>] [--cacert <file>] [--timeout <minutes>] [--apply]
#
#   <bmc-host>  the name the BMC's certificate is issued for
#   --model     a string the image must contain, such as the board name. It guards against
#               flashing another board's image. The BMC's own Model is printed for comparison.
#
# Example:
#   op run --env-file=<(printf 'BMC_USER=op://<vault>/<item>/username\nBMC_PASS=op://<vault>/<item>/password\n') -- \
#     ./asrock-bmc-bios-flash.sh ipmi.<host>.<domain_name> ~/Downloads/ROMD82T4.30 \
#       --model ROMED8-2T --settings overwrite
#   Then the same command with --apply, to flash.
#
# Environment:
#   POLL_SECONDS  seconds between progress reads (default 15)
#
# Requirements: bash, curl, openssl (only without --cacert), python3, and shasum or sha256sum.

set -euo pipefail

die() { echo "error: $*" >&2; exit 1; }
usage() {
    sed -n '/^# Usage:/,/^# Example:/p' "$0" | sed '$d; s/^# \{0,1\}//' >&2
    exit 1
}

[[ $# -ge 2 ]] || usage
BMC=$1
IMAGE=$2
shift 2
MODEL=""
SETTINGS=""
POWER=shutdown
CACERT=""
TIMEOUT_MIN=30
APPLY=0
while [[ $# -gt 0 ]]; do
    case $1 in
        --model|--settings|--power|--cacert|--timeout)
            [[ $# -ge 2 ]] || usage
            case $1 in
                --model) MODEL=$2 ;;
                --settings) SETTINGS=$2 ;;
                --power) POWER=$2 ;;
                --cacert) CACERT=$2 ;;
                --timeout) TIMEOUT_MIN=$2 ;;
            esac
            shift 2
            ;;
        --apply) APPLY=1; shift ;;
        *) usage ;;
    esac
done

# Every check that can refuse runs before anything touches the network.
[[ $BMC =~ ^[A-Za-z0-9.-]+$ ]] || die "<bmc-host> must be a host name, got '$BMC'"
case $SETTINGS in
    preserve) CONFIG=2 ;;
    overwrite) CONFIG=4 ;;
    "") die "--settings preserve|overwrite is required; there is no default" ;;
    *) die "--settings must be preserve or overwrite, got '$SETTINGS'" ;;
esac
case $POWER in
    on-shutdown) ACTION=1 ;;
    now) ACTION=2 ;;
    shutdown) ACTION=3 ;;
    *) die "--power must be shutdown, on-shutdown or now, got '$POWER'" ;;
esac
[[ -n $MODEL ]] || die "--model is required"
[[ $TIMEOUT_MIN =~ ^[0-9]+$ ]] || die "--timeout takes whole minutes, got '$TIMEOUT_MIN'"
POLL=${POLL_SECONDS:-15}
[[ $POLL =~ ^[0-9]+$ ]] || die "POLL_SECONDS must be whole seconds, got '$POLL'"
[[ -f $IMAGE && -s $IMAGE ]] || die "image not found or empty: $IMAGE"
# curl's -F syntax gives ; , and " meanings inside a file name.
[[ $IMAGE != *[\;,\"]* ]] || die "the image path must not contain ; , or \""
LC_ALL=C grep -q -a -F -- "$MODEL" "$IMAGE" || die "the image does not contain '$MODEL'"
[[ -n ${BMC_USER:-} && -n ${BMC_PASS:-} ]] || die "BMC_USER and BMC_PASS must be set (run under op run)"
[[ -z $CACERT || -s $CACERT ]] || die "--cacert file not found or empty: $CACERT"

if command -v shasum >/dev/null 2>&1; then
    SUM=$(shasum -a 256 "$IMAGE" | cut -d' ' -f1)
else
    SUM=$(sha256sum "$IMAGE" | cut -d' ' -f1)
fi
echo "image: $IMAGE, $(wc -c < "$IMAGE" | tr -d ' ') bytes, sha256 $SUM, contains '$MODEL'"

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# curl reads user = "name:password" from its config on stdin; inside the quotes, \ and " are
# escapes, so both are escaped here.
creds() {
    local u=${BMC_USER//\\/\\\\} p=${BMC_PASS//\\/\\\\}
    u=${u//\"/\\\"}
    p=${p//\"/\\\"}
    printf 'user = "%s:%s"\n' "$u" "$p"
}

# Parses what the BMC returns (untrusted) with an isolated interpreter.
pyjson() {
    python3 -I -c '
import json, re, sys
mode = sys.argv[1]
raw = sys.stdin.read()
try:
    d = json.loads(raw)
except Exception:
    if mode != "task-uri":
        print("unreadable: " + raw[:200].replace("\n", " "))
        sys.exit(0)
    d = {}
if not isinstance(d, dict):
    d = {}
if mode == "first-member":
    m = d.get("Members") or []
    print(m[0].get("@odata.id", "") if m and isinstance(m[0], dict) else "")
elif mode == "system":
    for k in ("Manufacturer", "Model", "PowerState", "BiosVersion"):
        print("system %s: %s" % (k, d.get(k)))
elif mode == "service":
    print(json.dumps({k: v for k, v in d.items() if not k.startswith("@odata")}, sort_keys=True)[:1500])
elif mode == "busy":
    print("yes" if d.get("HttpPushUriTargetsBusy") is True else "no")
elif mode == "task-uri":
    for c in (sys.argv[2], str(d.get("@odata.id", "")), str(d.get("TaskMonitor", ""))):
        m = re.search(r"(/redfish/v1/TaskService/Tasks/[A-Za-z0-9._-]+)", c)
        if m:
            print(m.group(1))
            break
elif mode == "task":
    msgs = d.get("Messages") or []
    last = msgs[-1].get("Message", "") if msgs and isinstance(msgs[-1], dict) else ""
    print("%s|%s|%s|%s" % (d.get("TaskState"), d.get("TaskStatus"), d.get("PercentComplete"), last))
' "$@"
}

if [[ -n $CACERT ]]; then
    CA=$CACERT
    echo "CA bundle: $CACERT (given)"
else
    CA=$TMP/ca.pem
    SYSTEM_BUNDLE=""
    for f in /etc/ssl/cert.pem /etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt; do
        if [[ -s $f ]]; then SYSTEM_BUNDLE=$f; break; fi
    done
    [[ -n $SYSTEM_BUNDLE ]] || die "no system CA bundle found; pass --cacert"
    cat "$SYSTEM_BUNDLE" > "$CA"
    # Read the leaf only to find its issuer's URL. Trust comes later, from curl's verification.
    openssl s_client -connect "$BMC:443" -servername "$BMC" </dev/null 2>/dev/null \
        | openssl x509 -out "$TMP/cert0.pem" 2>/dev/null || die "could not read $BMC's certificate"
    cur=$TMP/cert0.pem
    hops=0
    for i in 1 2 3 4; do
        # The first line by parameter expansion, not head: under pipefail a SIGPIPE to openssl
        # would fail the whole assignment.
        url=$(openssl x509 -in "$cur" -noout -text | sed -n 's/^ *CA Issuers - URI:\(.*\)$/\1/p')
        url=${url%%$'\n'*}
        [[ -n $url ]] || break
        curl -fsS --max-time 20 -o "$TMP/issuer.raw" "$url" || die "could not fetch the issuer certificate from $url"
        openssl x509 -inform DER -in "$TMP/issuer.raw" -out "$TMP/cert$i.pem" 2>/dev/null \
            || openssl x509 -in "$TMP/issuer.raw" -out "$TMP/cert$i.pem" 2>/dev/null \
            || die "not a certificate: $url"
        cat "$TMP/cert$i.pem" >> "$CA"
        cur=$TMP/cert$i.pem
        hops=$i
    done
    echo "CA bundle: $SYSTEM_BUNDLE + $hops issuer certificate(s) from AIA"
fi

get() {
    creds | curl -fsS -K - --cacert "$CA" --max-time 30 -H 'Accept: application/json' "https://$BMC$1"
}

SYS=$(get /redfish/v1/Systems | pyjson first-member) || die "could not read /redfish/v1/Systems"
[[ $SYS =~ ^/redfish/v1/Systems/[A-Za-z0-9._-]+$ ]] || die "unexpected system path from the BMC: '$SYS'"
get "$SYS" | pyjson system || die "could not read $SYS"
echo "model wanted: $MODEL"
US=$(get /redfish/v1/UpdateService) || die "could not read /redfish/v1/UpdateService"
echo "update service: $(printf '%s' "$US" | pyjson service)"
BUSY=$(printf '%s' "$US" | pyjson busy)

UPD='{"Targets":["/redfish/v1/UpdateService/FirmwareInventory/BIOS"]}'
OEM="{\"ImageType\":\"BIOS\", \"Config\": $CONFIG, \"Action\": $ACTION}"
cat <<EOF
request:
  POST https://$BMC/redfish/v1/UpdateService/upload
  UpdateFile=@$IMAGE
  UpdateParameters=$UPD;type=application/json
  OemParameters=$OEM;type=application/json
  If-None-Match: W/"1667287258"
  Expect:
  settings: $SETTINGS (Config $CONFIG); power: $POWER (Action $ACTION)
EOF

if [[ $APPLY -ne 1 ]]; then
    [[ $BUSY == yes ]] && echo "note: the update service reports HttpPushUriTargetsBusy; --apply would refuse"
    echo "dry run: nothing sent. Add --apply to flash."
    exit 0
fi
[[ $BUSY != yes ]] || die "the update service reports HttpPushUriTargetsBusy; another update is running"

echo "$(date +%H:%M:%S) uploading"
CODE=$(creds | curl -sS -K - --cacert "$CA" --max-time 900 -X POST "https://$BMC/redfish/v1/UpdateService/upload" \
    --form "UpdateFile=@$IMAGE" \
    --form "UpdateParameters=$UPD;type=application/json" \
    --form "OemParameters=$OEM;type=application/json" \
    -H 'If-None-Match: W/"1667287258"' -H 'Expect:' \
    -D "$TMP/post.headers" -o "$TMP/post.body" -w '%{http_code}') || die "the upload request failed"
LOC=$(tr -d '\r' < "$TMP/post.headers" | sed -n 's/^[Ll]ocation: *//p')
LOC=${LOC%%$'\n'*}
echo "$(date +%H:%M:%S) upload: HTTP $CODE${LOC:+, Location $LOC}"
echo "upload response: $(head -c 2000 "$TMP/post.body" | tr '\n' ' ')"
[[ $CODE =~ ^2[0-9][0-9]$ ]] || die "the BMC did not accept the upload (HTTP $CODE)"
TASK=$(pyjson task-uri "$LOC" < "$TMP/post.body")
echo "task: ${TASK:-none returned; watching the update service only}"

END=$(( $(date +%s) + TIMEOUT_MIN * 60 ))
PREV_US=""
PREV_TASK=""
while (( $(date +%s) < END )); do
    sleep "$POLL"
    NOW=$(date +%H:%M:%S)
    CUR=$(get /redfish/v1/UpdateService 2>&1 | pyjson service 2>&1 || true)
    if [[ $CUR != "$PREV_US" ]]; then echo "$NOW update service: $CUR"; PREV_US=$CUR; fi
    if [[ -n $TASK ]]; then
        T=$(get "$TASK" 2>&1 | pyjson task 2>&1 || true)
        if [[ $T != "$PREV_TASK" ]]; then echo "$NOW task: $T"; PREV_TASK=$T; fi
        case ${T%%|*} in
            Completed) echo "$NOW the BMC reports the task completed"; exit 0 ;;
            Exception|Killed|Cancelled) die "the task ended as ${T%%|*}: $T" ;;
        esac
    fi
done
echo "$(date +%H:%M:%S) stopped watching after $TIMEOUT_MIN min; check the BMC's BIOS Update page for the result"
