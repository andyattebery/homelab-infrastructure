#!/bin/sh
# shutdown_tracker's poweroff command on this host. After the night's backups, scrub
# if the last one is a month old. The pause file keeps the watchdog away while it runs.
set -u
run=/run/shutdown_tracker
pool=backups
max_age_days=30

# When the last scrub finished. Empty for anything else (running, paused, cancelled,
# a resilver, never scrubbed), which counts as due. Empty can't go through the age
# check, because `date -d ""` means today.
last=$(zpool status "$pool" | sed -nE 's/^ *scan: scrub repaired .* on (.+)$/\1/p')

if [ -z "$last" ] || [ $(( $(date +%s) - $(date -d "$last" +%s) )) -ge $(( max_age_days * 86400 )) ]; then
    logger -t shutdown_tracker "scrub: starting after backups"
    # This night is finished. Clearing it makes every source pending again, so the
    # watchdog decides from each source's busy check, not from tonight's markers.
    rm -f "$run"/completed/*
    touch "$run/pause"
    zpool scrub "$pool"
    zpool wait -t scrub "$pool"
    rm -f "$run/pause"
    exit 0
fi

systemctl poweroff
