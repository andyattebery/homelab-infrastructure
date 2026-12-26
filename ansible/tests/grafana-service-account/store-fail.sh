#!/usr/bin/env bash
# A store command that fails.
cat > /dev/null
echo "a made-up failure" >&2
exit 1
