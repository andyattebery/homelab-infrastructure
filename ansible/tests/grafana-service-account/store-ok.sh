#!/usr/bin/env bash
# A store command that works: keeps what it gets in the file it is given, and counts its calls beside it.
cat > "$1" && echo stored >> "$1.calls"
