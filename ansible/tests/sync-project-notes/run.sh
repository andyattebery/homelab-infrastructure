#!/usr/bin/env bash
# The real playbook-sync-project-notes.yaml against three throwaway Syncthings, in containers that stand in for the Mac, nas-01 and
# claude-01. README.md says what each scenario shows.
#
#   cd ansible
#   tests/sync-project-notes/run.sh                      # every scenario, side by side
#   tests/sync-project-notes/run.sh first-sync           # one, with its lines as they come
#   PLAYBOOK=<file> tests/sync-project-notes/run.sh ...  # a changed copy, to see a check fail
set -uo pipefail
cd "$(dirname "$0")/../.."
HERE=$PWD/tests/sync-project-notes
PLAYBOOK=${PLAYBOOK:-$PWD/playbook-sync-project-notes.yaml}
IMAGE=lscr.io/linuxserver/syncthing:latest
ALL="first-sync both-ways refuse stopped rebuilt"
# No vault and no group_vars: tests/strata-model/run.sh has the reasons.
export ANSIBLE_VAULT_PASSWORD_FILE=$PWD/tests/apt-sources/no-vault.sh ANSIBLE_VARS_ENABLED=""

if [ $# -ne 1 ]; then
  mkdir -p "$HERE/out"
  # shellcheck disable=SC2086
  [ $# -gt 0 ] || set -- $ALL
  docker image inspect "$IMAGE" >/dev/null 2>&1 || docker pull --quiet "$IMAGE" || exit 1
  bad=0
  for s in "$@"; do "$0" "$s" >"$HERE/out/$s.log" 2>&1 & pids+=("$!:$s"); done
  for p in "${pids[@]}"; do
    if wait "${p%%:*}"; then echo "PASS  ${p#*:}"; else echo "FAIL  ${p#*:}"; bad=1; fi
    grep -E '^(ok|FAIL|note) ' "$HERE/out/${p#*:}.log" | sed 's/^/        /'
  done
  exit "$bad"
fi

S=$1
P=notes-test-$S-$$
W=$(cd "$(mktemp -d)" && pwd -P)
# The name matters: the session check knows this repo's folders by it.
NAME=homelab-infrastructure
MAC=$W/mac/home/Projects/$NAME
NAS=$W/nas/data/claude/$NAME
CLAUDE=$W/claude/home/Projects/$NAME
encoded() { printf %s "$1" | tr -c 'A-Za-z0-9' '-'; }
MAC_MEMORY=$W/mac/home/.claude/projects/$(encoded "$MAC")/memory
CLAUDE_MEMORY=$W/claude/home/.claude/projects/$(encoded "$CLAUDE")/memory
fails=0
cleanup() {
  docker rm --force --volumes "$P-mac" "$P-nas" "$P-claude" >/dev/null 2>&1
  docker network rm "$P" >/dev/null 2>&1
  chmod -R u+w "$W" 2>/dev/null
  rm -rf "$W"
}
trap cleanup EXIT

ok() { echo "ok    $1"; }
fail() { echo "FAIL  $1"; fails=$((fails + 1)); }
check() { local name=$1; shift; if "$@"; then ok "$name"; else fail "$name"; fi; }
not() { ! "$@"; }
# Tries for up to a minute: a change needs a moment to reach the others.
soon() { local i; for ((i = 0; i < 120; i++)); do "$@" >/dev/null 2>&1 && return 0; sleep 0.5; done; return 1; }

start() { # $1 = mac, nas or claude; $2 = the scratch folder it gets, unless it is the one of that name
  # Its settings stay in the container. Its folders are at the same path in it as here.
  docker run --detach --name "$P-$1" --hostname "$1" --network "$P" --env PUID="$(id -u)" --env PGID="$(id -g)" \
    --volume "$W/${2:-$1}:$W/$1" "$IMAGE" >/dev/null
}
rest() { docker exec --interactive "$P-$1" bash -s -- 'syncthing cli --home=/config' "${@:2}" <files/syncthing-rest.sh; }
answers() { rest "$1" GET system/ping; }
scan() { rest "$1" POST "db/scan?folder=$NAME-$2"; }
field() { rest "$1" GET "config/folders/$NAME-$2" | jq -r "$3"; }
play() { # $1 = the log's name
  .venv/bin/ansible-playbook -i "$HERE/inventory.ini" -e "@$W/vars.json" "$PLAYBOOK" >"$W/$1.log" 2>&1
  local rc=$?
  echo "note  $1: rc=$rc $(sed -n 's/^\([a-z0-9-]*\) .*changed=\([0-9]*\).*failed=\([0-9]*\).*/\1 changed=\2 failed=\3/p' "$W/$1.log" | tr '\n' ' ')"
  return $rc
}
changed() { grep -qE "^$2 .*changed=$3 " "$W/$1.log"; }
# A task in a loop says "failed:" for the item, any other "fatal:".
stopped_at() { awk '/^TASK/{t=$0} /^(fatal|failed):/{last=t} END{print last}' "$W/$1.log" | grep -qF "$2"; }
same() { # the three folders of one machine are the Mac's
  local d m
  for d in tasks plans; do diff -r --exclude=.stfolder --exclude=.stversions "$MAC/$d" "$1/$d" || return 1; done
  m=$CLAUDE_MEMORY; [ "$1" = "$NAS" ] && m=$NAS/memory
  diff -r --exclude=.stfolder --exclude=.stversions "$MAC_MEMORY" "$m"
}
fingerprint() { (cd "$1" && find . -type f -not -path './.stfolder/*' -exec shasum {} + | sort | shasum); }
# From inside, as on the real machines, where Syncthing and whoever deletes are on one filesystem.
wipe() { docker exec "$P-$1" rm -rf "$2"; }
session_check() { # $1 = the project folder, $2 = its home folder, $3 = its Syncthing
  HOME=$2 CLAUDE_PROJECT_DIR=$1 SYNCTHING_RUN="docker exec --interactive $P-$3" SYNCTHING_CLI='syncthing cli --home=/config' \
    bash ../scripts/notes-sync-check.sh
}

# ---------- three machines, and a project on the Mac ----------
mkdir -p "$MAC/tasks/a folder/deeper" "$MAC/plans" "$MAC_MEMORY" "$W/nas/data" "$W/claude/home/Projects" "$W/claude/home/.claude/projects"
git -C "$MAC" init --quiet
printf '/tasks/\n/plans/\n' >"$MAC/.gitignore"
echo 'the backlog' >"$MAC/tasks/backlog.md"
echo 'deep' >"$MAC/tasks/a folder/deeper/a file.md"
: >"$MAC/tasks/empty"
ln -s backlog.md "$MAC/tasks/link"
echo 'read-only' >"$MAC/tasks/read-only" && chmod 400 "$MAC/tasks/read-only"
for i in $(seq 200); do echo "note $i" >"$MAC/tasks/note-$i.md"; done
echo 'a plan' >"$MAC/plans/plan.md"
echo 'the index' >"$MAC_MEMORY/MEMORY.md"

# --internal: no way out, so none of these announces itself to Syncthing's servers.
docker network create --internal "$P" >/dev/null
for m in mac nas claude; do start $m & done; wait
for m in mac nas claude; do soon answers $m || { fail "$m's Syncthing answers"; exit 1; }; rest $m PATCH config/options '{"reconnectionIntervalS": 5}'; done

# The versioning under test is the playbook's own.
.venv/bin/python - "$PLAYBOOK" "$W/vars.json" <<PY
import json, sys, yaml
play = yaml.safe_load(open(sys.argv[1]))[0]
def machine(name, notes, memory, **more):
    return dict(run=["docker", "exec", "--interactive", "$P-" + name], cli="syncthing cli --home=/config",
                addresses=["tcp://$P-" + name + ":22000"], notes=notes, memory=memory, **more)
json.dump({"project_dir": "$MAC", "ansible_become": False, "machines": {
    "macbook-pro-01": machine("mac", "$MAC", "$MAC_MEMORY"),
    "nas-01": machine("nas", "$NAS", "$NAS/memory", versioning=play["vars"]["machines"]["nas-01"]["versioning"]),
    "claude-01": machine("claude", "$CLAUDE", "$CLAUDE_MEMORY")}}, open(sys.argv[2], "w"))
PY

case $S in
first-sync)
  # Slow enough that a playbook that didn't wait would end before the copies are complete.
  rest mac PATCH config/options '{"maxSendKbps": 4000, "limitBandwidthInLan": true}'
  head -c 24000000 /dev/urandom >"$MAC/tasks/big"
  before=$(fingerprint "$MAC/tasks")
  (while [ ! -e "$W/done" ]; do field mac tasks '.type // empty' 2>/dev/null; sleep 0.3; done | uniq >"$W/types") &
  play first
  check "the first run succeeds" [ $? -eq 0 ]
  touch "$W/done"; wait $!
  check "until then the Mac only sends" [ "$(head -1 "$W/types")" = sendonly ]
  check "it is complete when the run ends: nas-01" same "$NAS"
  check "it is complete when the run ends: claude-01" same "$CLAUDE"
  check "it adds what the plan says: 2, 2 and 3 changes" eval 'changed first nas-01 2 && changed first claude-01 2 && changed first macbook-pro-01 3'
  check "the Mac's files are as they were" [ "$before" = "$(fingerprint "$MAC/tasks")" ]
  for m in mac nas claude; do for f in tasks plans memory; do
    [ "$(field $m $f '"\(.type) \(.maxConflicts) \(.devices | length)"')" = "sendreceive 10 3" ] || fail "$m's $f: both ways, 10 conflict copies, three machines"
  done; done
  check "nas-01 keeps 25 versions for a year" [ "$(field nas tasks '"\(.versioning.type) \(.versioning.params.keep) \(.versioning.params.cleanoutDays)"')" = "simple 25 365" ]
  check "the others keep none" [ "$(field mac tasks .versioning.type)$(field claude tasks .versioning.type)" = "" ]
  play second
  check "the second run changes nothing" eval 'changed second nas-01 0 && changed second claude-01 0 && changed second macbook-pro-01 0'
  check "the session check has nothing to say, on the Mac and on claude-01" [ -z "$(session_check "$MAC" "$W/mac/home" mac)$(git -C "$CLAUDE" init --quiet; session_check "$CLAUDE" "$W/claude/home" claude)" ]
  ;;

both-ways)
  play first || fail "the first run succeeds"
  echo 'from claude-01' >"$CLAUDE/tasks/from-claude.md"; scan claude tasks
  check "a file made on claude-01 reaches the Mac" soon cmp "$CLAUDE/tasks/from-claude.md" "$MAC/tasks/from-claude.md"
  echo 'changed on the Mac' >"$MAC/tasks/backlog.md"; scan mac tasks
  check "a change on the Mac reaches claude-01" soon cmp "$MAC/tasks/backlog.md" "$CLAUDE/tasks/backlog.md"
  rm "$CLAUDE/plans/plan.md"; scan claude plans
  check "a deletion on claude-01 reaches the Mac" soon not test -e "$MAC/plans/plan.md"
  check "nas-01 still has the deleted file" soon eval 'grep -qx "a plan" "$NAS"/plans/.stversions/plan~*.md'

  # What protects the Mac during the first sync, and the same change once it is over.
  rest mac PATCH "config/folders/$NAME-tasks" '{"type": "sendonly"}'
  echo 'changed on nas-01' >"$NAS/tasks/note-1.md"; scan nas tasks
  soon cmp "$NAS/tasks/note-1.md" "$CLAUDE/tasks/note-1.md" || fail "nas-01's change reaches claude-01"
  sleep 3
  check "while the Mac only sends, nas-01's change doesn't reach it" grep -qx 'note 1' "$MAC/tasks/note-1.md"
  rest mac PATCH "config/folders/$NAME-tasks" '{"type": "sendreceive"}'
  check "once it takes changes too, it does" soon grep -qx 'changed on nas-01' "$MAC/tasks/note-1.md"

  # A machine that was off, with old files.
  docker stop "$P-claude" >/dev/null
  echo 'newer, while claude-01 was off' >"$MAC/tasks/note-2.md"; rm "$MAC/tasks/note-3.md"; scan mac tasks
  docker start "$P-claude" >/dev/null; soon answers claude
  check "a machine that was off takes the newer file" soon grep -qx 'newer, while claude-01 was off' "$CLAUDE/tasks/note-2.md"
  check "and the deletion" soon not test -e "$CLAUDE/tasks/note-3.md"
  check "the Mac keeps both" eval 'grep -q newer "$MAC/tasks/note-2.md" && ! test -e "$MAC/tasks/note-3.md"'

  # The same note changed on both while they are apart.
  docker stop "$P-claude" >/dev/null
  echo 'a line from the Mac' >>"$MAC/tasks/backlog.md"; scan mac tasks
  sleep 1.1
  echo 'a line from claude-01' >>"$CLAUDE/tasks/backlog.md"
  docker start "$P-claude" >/dev/null; soon answers claude
  copy() { ls "$1"/tasks/backlog.sync-conflict-*.md; }
  check "a conflict: the copy is on the Mac" soon copy "$MAC"
  check "and on claude-01" soon copy "$CLAUDE"
  check "the newer version kept the name" soon grep -qx 'a line from claude-01' "$MAC/tasks/backlog.md"
  check "the older one is in the copy, whole" grep -qx 'a line from the Mac' "$(copy "$MAC" | head -1)"
  said=$(session_check "$MAC" "$W/mac/home" mac); echo "$said" | sed 's/^/      > /'
  check "the session check names it, and nothing else" eval '[[ $said == *"Merge into the note"*"$(copy "$MAC" | tail -1)" ]] && [[ $said != *stopped* && $said != *answering* ]]'
  ;;

refuse)
  mkdir -p "$CLAUDE/tasks"; echo 'already here' >"$CLAUDE/tasks/backlog.md"
  play not-empty
  check "a new folder with a file in it stops the run" stopped_at not-empty "Stop if a folder that isn't synced yet has something in it"
  check "before anything is paired or shared" [ "$(rest mac GET config/devices | jq length) $(rest mac GET config/folders | jq length)" = "1 0" ]
  check "and the file is as it was" grep -qx 'already here' "$CLAUDE/tasks/backlog.md"
  rm "$CLAUDE/tasks/backlog.md"; printf '/plans/\n' >"$MAC/.gitignore"
  play not-ignored
  check "notes that git doesn't ignore stop the run" stopped_at not-ignored "Stop unless git ignores the notes"
  check "also before anything is paired" [ "$(rest mac GET config/devices | jq length) $(rest nas GET config/devices | jq length)" = "1 1" ]
  ;;

stopped)
  play first || fail "the first run succeeds"
  mac_before=$(fingerprint "$MAC/tasks")
  # As `git clean -fdx` in Claude's clone would.
  wipe claude "$CLAUDE/tasks"; scan claude tasks >/dev/null 2>&1
  soon eval '[ "$(rest claude GET "db/status?folder=$NAME-tasks" | jq -r .state)" = error ]' || fail "claude-01's folder is in error"
  sleep 3
  check "a wiped folder on claude-01 deletes nothing on the Mac" [ "$mac_before" = "$(fingerprint "$MAC/tasks")" ]
  check "nor on nas-01" [ "$mac_before" = "$(cd "$NAS/tasks" && find . -type f -not -path './.st*' -exec shasum {} + | sort | shasum)" ]
  git -C "$CLAUDE" init --quiet
  check "the session check says it has stopped" eval '[[ $(session_check "$CLAUDE" "$W/claude/home" claude) == "$CLAUDE/tasks has stopped syncing"* ]]'
  play meanwhile
  check "the playbook says so too" stopped_at meanwhile "Stop if one of them has stopped"
  rest claude DELETE "config/folders/$NAME-tasks"
  play back-claude
  check "the way back has filled it again when the run ends" same "$CLAUDE"
  check "with the Mac's files as they were" [ "$mac_before" = "$(fingerprint "$MAC/tasks")" ]

  wipe mac "$MAC/tasks"; scan mac tasks >/dev/null 2>&1; sleep 3
  check "a wiped folder on the Mac deletes nothing on claude-01" test -s "$CLAUDE/tasks/backlog.md"
  rest mac DELETE "config/folders/$NAME-tasks"
  play back-mac
  check "the way back works for the Mac" [ "$mac_before" = "$(fingerprint "$MAC/tasks")" ]
  check "and it is on both ways again" [ "$(field mac tasks .type)" = sendreceive ]

  # Why nobody should make a new .stfolder.
  wipe claude "$CLAUDE/plans"; docker exec "$P-claude" mkdir -p "$CLAUDE/plans/.stfolder"; scan claude plans
  check "a .stfolder made by hand does delete everywhere" soon not test -e "$MAC/plans/plan.md"
  check "and nas-01 still has it" soon eval 'grep -qx "a plan" "$NAS"/plans/.stversions/plan~*.md'

  # A disk that is nearly full: with no room for its index Syncthing stops the folder, with too little for a file it leaves out that file.
  says() { scan mac tasks >/dev/null 2>&1; session_check "$MAC" "$W/mac/home" mac | tee "$W/said" | grep -q "$1"; }
  rest mac PATCH config/options '{"minHomeDiskFree": {"value": 100, "unit": "%"}}'
  check "the session check says when it stopped for want of room" soon says "^$MAC/tasks has stopped syncing. Syncthing says: insufficient space"
  sed 's/^/      > /' "$W/said"
  rest mac PATCH config/options '{"minHomeDiskFree": {"value": 1, "unit": "%"}}'
  rest mac PATCH "config/folders/$NAME-tasks" '{"minDiskFree": {"value": 100, "unit": "%"}}'
  echo 'new' >"$CLAUDE/tasks/new.md"; scan claude tasks
  check "and when a change couldn't be written" soon says "^1 of the changes to $MAC/tasks could not be written on this machine"
  sed 's/^/      > /' "$W/said"
  ;;

rebuilt)
  play first || fail "the first run succeeds"
  mac_before=$(fingerprint "$MAC/tasks")
  old_id=$(rest claude GET system/status | jq -r .myID)
  docker rm --force --volumes "$P-claude" >/dev/null
  # A new scratch folder, not the old one emptied: after a folder that a container has watched is deleted and made again, Docker's file sharing
  # on a Mac now and then loses what the next container makes in it ("no such file or directory" for a folder made a moment before).
  mkdir -p "$W/rebuilt/home/Projects" "$W/rebuilt/home/.claude/projects"
  start claude rebuilt; soon answers claude; rest claude PATCH config/options '{"reconnectionIntervalS": 5}'
  CLAUDE=$W/rebuilt${CLAUDE#"$W/claude"} CLAUDE_MEMORY=$W/rebuilt${CLAUDE_MEMORY#"$W/claude"}
  check "a rebuilt claude-01 is another device" [ "$old_id" != "$(rest claude GET system/status | jq -r .myID)" ]
  play again
  check "the run pairs it" [ $? -eq 0 ]
  check "it has every file when the run ends" same "$CLAUDE"
  check "the Mac's files are as they were" [ "$mac_before" = "$(fingerprint "$MAC/tasks")" ]
  play once-more
  check "after that, nothing changes" eval 'changed once-more nas-01 0 && changed once-more claude-01 0 && changed once-more macbook-pro-01 0'
  ;;
*) echo "no scenario $S (there are: $ALL)" >&2; exit 2 ;;
esac

if [ "$fails" -gt 0 ]; then
  for m in mac nas claude; do echo "== $m's Syncthing"; docker logs "$P-$m" 2>&1 | grep -E 'WRN|ERR' | tail -15; done
  for l in "$W"/*.log; do echo "== $l"; grep -vE '^$|^(ok|skipping|included):' "$l" | tail -25; done
fi
echo "fails=$fails"
[ "$fails" -eq 0 ]
