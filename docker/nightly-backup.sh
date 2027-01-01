#!/bin/bash
# Keeps running and makes one backup a day. After a pause or a failure it catches up, because it asks every
# ten minutes whether there is a backup since the last time one was due. "check" says whether all is well.
set -euo pipefail
hour=${BACKUP_HOUR:-21}
if ! [[ $hour =~ ^([0-9]|1[0-9]|2[0-3])$ ]]; then
    echo "BACKUP_HOUR must be a whole number from 0 to 23." >&2
    exit 1
fi

# The start of the newest complete backup in seconds, or 0.
newest() {
    local name
    name=$(find /backups -mindepth 1 -maxdepth 1 -type d -regextype posix-extended \
        -regex '.*/20[0-9]{2}-[0-9]{2}-[0-9]{2}-[0-9]{6}' -printf '%f\n' | sort | tail -n 1)
    [ -n "$name" ] || { echo 0; return; }
    date -u -d "${name:0:10} ${name:11:2}:${name:13:2}:${name:15:2}" +%s
}

if [ "${1:-}" = check ]; then
    [ $(($(date +%s) - $(newest))) -lt $((26 * 3600)) ]
    exit
fi

trap 'exit 0' TERM INT
echo "Saving a backup every day at $hour:00 UTC"
while true; do
    now=$(date +%s)
    due=$((now - (now - hour * 3600) % 86400))
    if [ "$(newest)" -lt "$due" ]; then
        bash /tools/backup.sh || echo "The backup failed. Trying again in ten minutes." >&2
    fi
    sleep 600 & wait $!  # In the background, so that stopping does not have to wait.
done
