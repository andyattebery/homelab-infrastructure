#!/usr/bin/env bash
# Runs when a Claude Code session opens in this repo (.claude/settings.json), on the Mac and on claude-01. tasks/, plans/ and Claude's
# memory of this repo are kept the same on both and on nas-01 by Syncthing (docs/claude-01.md, "The notes and Claude's memory"). Claude
# reads what this prints. It prints nothing when all is well.
set -uo pipefail
PATH=$PATH:/opt/homebrew/bin # jq, on the Mac

# The main checkout, also from a worktree: only that one has the notes.
repo=$(dirname "$(git -C "${CLAUDE_PROJECT_DIR:-$PWD}" rev-parse --path-format=absolute --git-common-dir)")
memory=$HOME/.claude/projects/$(printf %s "$repo" | tr -c 'A-Za-z0-9' '-')/memory

copies=$(find "$repo/tasks" "$repo/plans" "$memory" -name '*.sync-conflict-*' 2>/dev/null)
if [ -n "$copies" ]; then
  echo "Two machines changed these notes at the same time. The newer version kept the note's own name; each file below is the older one."
  echo "Merge into the note what only the copy has, then delete the copy:"
  echo "$copies"
fi

# This machine's Syncthing, as in playbook-sync-project-notes.yaml: what its command line runs in, and that command line.
case $(uname) in
  Darwin) run='' cli='/Applications/Syncthing.app/Contents/Resources/syncthing/syncthing cli' ;;
  *) run='docker exec --interactive syncthing' cli='syncthing cli --home=/config' ;;
esac
run=${SYNCTHING_RUN-$run} cli=${SYNCTHING_CLI:-$cli} # set by the tests
rest=$(dirname "$0")/../ansible/files/syncthing-rest.sh
ask() { $run bash -s -- "$cli" GET "$1" <"$rest" 2>/dev/null; }

for name in tasks plans memory; do
  folder=$repo/$name
  [ "$name" = memory ] && folder=$memory
  if [ ! -d "$folder/.stfolder" ]; then
    echo "$folder has stopped syncing: its .stfolder is gone. Don't make a new one, or Syncthing deletes on every machine what is missing" \
      "here. The way back is in docs/claude-01.md, \"The notes and Claude's memory\"."
  else
    # A full disk, for one, or a file this machine can't write.
    ask "db/status?folder=homelab-infrastructure-$name" | jq -r --arg folder "$folder" '
      if .error != "" then "\($folder) has stopped syncing. Syncthing says: \(.error)"
      elif .pullErrors > 0 then "\(.pullErrors) of the changes to \($folder) could not be written on this machine." else empty end'
  fi
done

if shared=$(ask config/folders/homelab-infrastructure-tasks) && connections=$(ask system/connections); then
  jq -e --argjson shared "$shared" \
    '.connections | to_entries | any(.value.connected and (.key as $id | $shared.devices | any(.deviceID == $id)))' \
    <<<"$connections" >/dev/null ||
    echo "Syncthing here isn't connected to any machine that has these notes, so they may be out of date."
else
  echo "Syncthing isn't answering on this machine, so these notes may be out of date, and what is written here stays here."
fi
exit 0
