#!/bin/sh
# Every scenario, each on a fresh stand-in, with one line per run of the real playbook. The whole output is in out/.
#   cd ansible && tests/strata-model/run-all.sh [scenario ...]
set -u
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$here/out"
[ $# -gt 0 ] || set -- round-trip again refuse fail
bad=0
for s in "$@"; do
  if "$here/run.sh" setup.yml "verify-$s.yml" >"$here/out/verify-$s.log" 2>&1; then echo "PASS  $s"; else echo "FAIL  $s"; bad=1; fi
  sed -n 's/^    "msg": "exit \(.*\)"$/        exit \1/p' "$here/out/verify-$s.log"
  grep -B1 -A3 '^fatal: ' "$here/out/verify-$s.log" | cut -c1-900
done
exit "$bad"
