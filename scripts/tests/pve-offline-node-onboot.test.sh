#!/usr/bin/env bash
# Tests for ../pve-offline-node-onboot.sh, run against stub ssh, sudo and pvesh. The stub ssh runs the far side
# locally, and PVE_ROOT points it at a temp tree instead of /etc/pve. No network and no cluster.
#
# Run:  scripts/tests/pve-offline-node-onboot.test.sh
set -uo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SCRIPT=$HERE/../pve-offline-node-onboot.sh
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/bin"
SSHLOG=$WORK/ssh.log
ALLOUT=$WORK/all.out
: > "$ALLOUT"

cat > "$WORK/bin/ssh" <<'STUB'
#!/usr/bin/env bash
echo "ssh $*" >> "${STUB_SSHLOG:?}"
while [ $# -gt 0 ]; do
    case $1 in
        -o) shift 2 ;;
        -*) shift ;;
        *)  shift; break ;;
    esac
done
exec "$@"
STUB
cat > "$WORK/bin/sudo" <<'STUB'
#!/usr/bin/env bash
[ "${1-}" = "-n" ] && shift
exec "$@"
STUB
cat > "$WORK/bin/pvesh" <<'STUB'
#!/usr/bin/env bash
[ "$*" = "get /cluster/status --output-format json" ] || { echo "stub pvesh: unexpected $*" >&2; exit 2; }
printf '%s' "${STUB_STATUS:?}"
STUB
chmod 755 "$WORK/bin/ssh" "$WORK/bin/sudo" "$WORK/bin/pvesh"

status() {  # $1 = the cluster's quorate, $2 = nas-host-01's online field ("" leaves it out)
    local online=${2:+, \"online\": $2}
    printf '[{"type": "cluster", "name": "lab", "quorate": %s, "nodes": 3},' "$1"
    printf ' {"type": "node", "name": "vm-host-01", "online": 1, "local": 1},'
    printf ' {"type": "node", "name": "vm-host-02", "online": 1, "local": 0},'
    printf ' {"type": "node", "name": "nas-host-01", "local": 0%s}]' "$online"
}
OFFLINE=$(status 1 0)
ONLINE=$(status 1 1)
NOQUORUM=$(status 0 0)
NOONLINE=$(status 1 "")

Q=$WORK/pve/nodes/nas-host-01/qemu-server
O=$WORK/orig/nodes/nas-host-01/qemu-server
fresh() {
    rm -rf "$WORK/pve" "$WORK/orig"
    mkdir -p "$Q" "$WORK/pve/ha"
    printf '%s\n' '#nas-01' 'boot: order=scsi0' 'cipassword: SECRET-hash-200' 'cores: 14' 'onboot: 1' \
        'scsi0: local-zfs:vm-200-disk-0,size=128G' 'vmgenid: 00000000-0000-0000-0000-000000000000' '' \
        '[snap]' 'cores: 14' 'onboot: 1' 'snaptime: 1700000000' > "$Q/200.conf"
    printf '%s\n' 'cores: 24' 'description: SECRET-desc' 'memory: 104' '' '[PENDING]' 'cores: 16' > "$Q/201.conf"
    printf '%s\n' 'cores: 2' 'onboot: 1' 'onboot: 0' > "$Q/202.conf"
    printf '%s\n' 'cores: 2' 'onboot: yes' > "$Q/203.conf"
    printf '%s\n' 'cores: 2' 'onboot: 1' > "$Q/102.conf"
    printf 'vm: 102\n\tstate started\n' > "$WORK/pve/ha/resources.cfg"
    cp -R "$WORK/pve" "$WORK/orig"
}

run() {  # arguments after <via-host>
    : > "$SSHLOG"
    OUT=$(PATH="$WORK/bin:$PATH" STUB_SSHLOG="$SSHLOG" STUB_STATUS="${TEST_STATUS-$OFFLINE}" PVE_ROOT="$WORK/pve" \
        "$SCRIPT" vm-host-01 "$@" 2>&1)
    RC=$?
    printf '%s\n' "$OUT" >> "$ALLOUT"
}
FAILS=0
check() {
    local name=$1; shift
    if "$@"; then echo "PASS $name"; else echo "FAIL $name"; printf '%s\n' "$OUT" | sed 's/^/    /'; FAILS=$((FAILS + 1)); fi
}
rc_is() { [ "$RC" -eq "$1" ]; }
rc_not_zero() { [ "$RC" -ne 0 ]; }
says() { printf '%s\n' "$OUT" | grep -qF -- "$1"; }
unchanged() { diff -r "$WORK/orig" "$WORK/pve" > /dev/null; }
no_ssh() { ! [ -s "$SSHLOG" ]; }
one_ssh() { [ "$(grep -c '^ssh ' "$SSHLOG")" -eq 1 ]; }
diff_is() { [ "$(diff "$O/$1.conf" "$Q/$1.conf")" = "$2" ]; }
no_tmp_left() { ! ls "$Q" | grep -q '\.tmp\.'; }

# 1. Dry run: reads, writes nothing.
fresh
run nas-host-01 0 200 201
check "dry run exits 0" rc_is 0
check "dry run: one ssh, far side runs the payload as root" one_ssh
check "dry run: the far side's command line" grep -qF 'sudo -n python3 -I - nas-host-01 0 0 200 201' "$SSHLOG"
check "dry run: reports the cluster state" says 'cluster quorate; nas-host-01 offline; running on vm-host-01'
check "dry run: reports 200's change" says 'VM 200: onboot 1 -> 0; 1 onboot line(s) in other sections, left as they are (dry run, not written)'
check "dry run: 201 absent counts as 0" says 'VM 201: onboot absent = 0, nothing to do'
check "dry run writes nothing" unchanged

# 2. --apply 0: exactly the main section's line changes.
run nas-host-01 0 200 201 --apply
check "apply exits 0" rc_is 0
check "apply reports the write" says 'VM 200: written'
check "apply: only the main section's onboot line differs" diff_is 200 $'5c5\n< onboot: 1\n---\n> onboot: 0'
check "apply: the snapshot section's onboot is untouched" grep -qx 'onboot: 1' <(sed -n '/^\[snap\]/,$p' "$Q/200.conf")
check "apply: 201 untouched" cmp -s "$O/201.conf" "$Q/201.conf"
check "apply: no temp file left" no_tmp_left

# 3. Again: nothing to do, nothing written.
cp "$Q/200.conf" "$WORK/200.after"
run nas-host-01 0 200 --apply
check "re-run exits 0" rc_is 0
check "re-run: nothing to do" says 'VM 200: onboot 0, nothing to do'
check "re-run writes nothing" cmp -s "$WORK/200.after" "$Q/200.conf"

# 4. --apply 1 on a config without the line: inserted at the end of the main section.
fresh
run nas-host-01 1 201 --apply
check "insert exits 0" rc_is 0
check "insert: before the first section, after the last main line" diff_is 201 $'3a4\n> onboot: 1'
cp "$Q/201.conf" "$WORK/201.after"
run nas-host-01 1 201 --apply
check "insert re-run: nothing to do" says 'VM 201: onboot 1, nothing to do'
check "insert re-run writes nothing" cmp -s "$WORK/201.after" "$Q/201.conf"

# 5. Refusals on the far side, each before any write.
refused_for() {  # $1 = the reason the output must name; the rest = run's arguments
    local why=$1; shift
    fresh
    run "$@"
    check "refused ($why): exit non-zero" rc_not_zero
    check "refused ($why): names the reason" says "$why"
    check "refused ($why): nothing written" unchanged
}
TEST_STATUS=$ONLINE refused_for 'nas-host-01 is online' nas-host-01 0 200 --apply
TEST_STATUS=$NOQUORUM refused_for 'not quorate' nas-host-01 0 200 --apply
TEST_STATUS=$NOONLINE refused_for 'no online field for nas-host-01' nas-host-01 0 200 --apply
refused_for 'other-node is not a member' other-node 0 200 --apply
refused_for 'VM 102 is HA-managed' nas-host-01 0 102 --apply
refused_for 'VM 999: no config' nas-host-01 0 999 --apply
refused_for 'VM 202: 2 onboot lines in the main section' nas-host-01 0 202 --apply
refused_for 'VM 203: its onboot value is not 0 or 1' nas-host-01 0 203 --apply

# 6. Refusals before any ssh.
for args in "nas-host-01 2 200" "nas-host-01 0 0200" "nas-host-01 0 abc" "nas;host 0 200" \
            "nas-host-01 0 200 --apply 201" "nas-host-01 0"; do
    fresh
    # shellcheck disable=SC2086  # word splitting is the point
    run $args
    check "refused before ssh: $args" rc_not_zero
    check "no ssh for: $args" no_ssh
done

# 8. All-or-nothing: a refusal on a later VM writes nothing for an earlier one.
fresh
run nas-host-01 0 200 999 --apply
check "all-or-nothing: exit non-zero" rc_not_zero
check "all-or-nothing: 200 not written" unchanged

# 7. No run printed any other line of a config.
check "no output carries a secret or another config line" \
    bash -c '! grep -qE "SECRET|cores:|vmgenid|scsi0|snaptime|description|boot: order" "$1"' _ "$ALLOUT"

if [ "$FAILS" -eq 0 ]; then echo "all passed"; else echo "$FAILS failed"; exit 1; fi
