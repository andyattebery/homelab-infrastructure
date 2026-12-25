#!/usr/bin/env bash
# Keeps another project's notes (tasks/, plans/) and Claude's memory of it the same on this Mac, nas-01 and claude-01:
#
#   ansible/scripts/sync-project-notes.sh ~/Projects/<name>
#
# playbook-sync-project-notes.yaml does the work, and clones the project on claude-01 if it is on GitHub. Safe to run again.
set -euo pipefail
project_dir=$(cd "${1:?usage: sync-project-notes.sh <project folder>}" && pwd -P)
cd "$(dirname "$0")/.."
exec .venv/bin/ansible-playbook playbook-sync-project-notes.yaml -e "$(jq -cn --arg dir "$project_dir" '{project_dir: $dir}')"
