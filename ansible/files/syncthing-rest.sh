#!/usr/bin/env bash
# Sends one request to the Syncthing on this machine and prints the answer:
#
#   syncthing-rest.sh '<its command line>' <method> <path under /rest/> [<JSON>]
#
# Its command line reads the API key and curl takes it from a pipe, so the key isn't printed and no process list shows it.
set -euo pipefail
cli=$1 method=$2 path=$3 body=${4:-}
curl --fail-with-body --silent --show-error --request "$method" \
  --header @<($cli config gui apikey get | sed 's/^/X-API-Key: /') \
  ${body:+--json "$body"} "http://127.0.0.1:8384/rest/$path"
