#!/usr/bin/env bash
# Tests for ../notes-sync-check.sh, run in a throwaway repo and home folder against a stub for Syncthing's API. No network, and nothing of
# the real notes or the real Syncthing.
#
# Run:  scripts/tests/notes-sync-check.test.sh
set -uo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SCRIPT=${1:-$HERE/../notes-sync-check.sh} # another file, to see a check fail
WORK=$(cd "$(mktemp -d)" && pwd -P)
trap 'rm -rf "$WORK"' EXIT

export HOME=$WORK/home
REPO=$WORK/some.repo
MEMORY=$HOME/.claude/projects/$(printf %s "$REPO" | tr -c 'A-Za-z0-9' '-')/memory

# Stands in for curl, first on PATH, so ansible/files/syncthing-rest.sh itself runs. ME, NAS and OTHER have the notes. PHONE is paired with
# this machine and doesn't.
mkdir "$WORK/bin"
cat > "$WORK/bin/curl" <<'STUB'
#!/usr/bin/env bash
[ -z "${STUB_DOWN:-}" ] || { echo "curl: (7) Failed to connect" >&2; exit 7; }
case "${*: -1}" in
    */rest/config/folders/homelab-infrastructure-tasks) echo '{"devices": [{"deviceID": "ME"}, {"deviceID": "NAS"}, {"deviceID": "OTHER"}]}' ;;
    */rest/db/status\?folder=homelab-infrastructure-*)
        case "${*: -1}" in *-"${STUB_FOLDER:-none}") error=${STUB_ERROR:-} failed=${STUB_FAILED:-0} ;; *) error='' failed=0 ;; esac
        printf '{"state": "idle", "error": "%s", "pullErrors": %s}\n' "$error" "$failed" ;;
    */rest/system/connections) printf '{"connections": {' ; sep=
        for d in NAS OTHER PHONE; do
            case " ${STUB_CONNECTED:-} " in *" $d "*) c=true ;; *) c=false ;; esac
            printf '%s"%s": {"connected": %s}' "$sep" "$d" "$c"; sep=', '
        done; printf '}, "total": {}}\n' ;;
    *) echo "stub curl: unexpected $*" >&2; exit 2 ;;
esac
STUB
chmod 755 "$WORK/bin/curl"

fresh() {
    rm -rf "$REPO" "$HOME" "$WORK/worktree"
    mkdir -p "$HOME" "$REPO/tasks/.stfolder" "$REPO/plans/.stfolder" "$MEMORY/.stfolder"
    git -C "$REPO" init --quiet
    git -C "$REPO" -c user.name=t -c user.email=t@example.com commit --quiet --allow-empty --message first
    echo note > "$REPO/tasks/a.md"
}
fails=0
check() { # $1 = name, $2 = what the output must be ('' = nothing), or a pattern it must match; $3... = the command
    local name=$1 want=$2 out rc
    shift 2
    out=$(PATH=$WORK/bin:$PATH SYNCTHING_RUN='' SYNCTHING_CLI='echo key' "$@" bash "$SCRIPT" 2>&1)
    rc=$?
    if [ "$rc" -eq 0 ] && { [ -z "$want" ] && [ -z "$out" ] || { [ -n "$want" ] && [[ $out == $want ]]; }; }; then
        echo "ok    $name"
    else
        echo "FAIL  $name (rc $rc)"
        printf '%s\n' "$out" | sed 's/^/        /'
        fails=$((fails + 1))
    fi
}

fresh
check "says nothing when all is well" "" env CLAUDE_PROJECT_DIR="$REPO" STUB_CONNECTED="NAS OTHER"
check "one of the two is enough" "" env CLAUDE_PROJECT_DIR="$REPO" STUB_CONNECTED=NAS

echo older > "$REPO/tasks/a.sync-conflict-20261223-101500-ABCDEFG.md"
check "names a conflict copy in tasks/" "*older one.*$REPO/tasks/a.sync-conflict-20261223-101500-ABCDEFG.md" \
    env CLAUDE_PROJECT_DIR="$REPO" STUB_CONNECTED=NAS
fresh
echo older > "$MEMORY/MEMORY.sync-conflict-20261223-101500-ABCDEFG.md"
check "names one in the memory folder" "*$MEMORY/MEMORY.sync-conflict-20261223-101500-ABCDEFG.md" \
    env CLAUDE_PROJECT_DIR="$REPO" STUB_CONNECTED=NAS

fresh
rmdir "$REPO/plans/.stfolder"
check "names the one folder that lost its .stfolder" "$REPO/plans has stopped syncing: its .stfolder is gone.*" \
    env CLAUDE_PROJECT_DIR="$REPO" STUB_CONNECTED=NAS
fresh
check "names a folder that has stopped for another reason, and only that one" "$MEMORY has stopped syncing. Syncthing says: insufficient space" \
    env CLAUDE_PROJECT_DIR="$REPO" STUB_CONNECTED=NAS STUB_FOLDER=memory STUB_ERROR="insufficient space"
check "says when files can't be written here" "3 of the changes to $REPO/tasks could not be written on this machine." \
    env CLAUDE_PROJECT_DIR="$REPO" STUB_CONNECTED=NAS STUB_FOLDER=tasks STUB_FAILED=3

check "says only once when Syncthing doesn't answer" "Syncthing isn't answering*stays here." env CLAUDE_PROJECT_DIR="$REPO" STUB_DOWN=1
check "says when nothing is connected" "Syncthing here isn't connected*" env CLAUDE_PROJECT_DIR="$REPO"
check "a device without the notes doesn't count" "Syncthing here isn't connected*" env CLAUDE_PROJECT_DIR="$REPO" STUB_CONNECTED=PHONE

git -C "$REPO" worktree add --quiet "$WORK/worktree" 2>/dev/null
echo older > "$REPO/tasks/a.sync-conflict-20261223-101500-ABCDEFG.md"
check "looks at the main checkout from a worktree" "*older one.*$REPO/tasks/a.sync-conflict-20261223-101500-ABCDEFG.md" \
    env CLAUDE_PROJECT_DIR="$WORK/worktree" STUB_CONNECTED=NAS

echo "fails=$fails"
[ "$fails" -eq 0 ]
