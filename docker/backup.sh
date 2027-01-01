#!/bin/bash
# Saves the database and the uploaded files, encrypted, in one folder. See "Backups" in docs/deployment.md.
set -euo pipefail
umask 077
days=${BACKUP_DAYS:-14}
if [ ! -s /keys/public.asc ]; then
    echo "Nothing was saved. Make a key first: see \"Backups\" in docs/deployment.md." >&2
    exit 1
fi
if ! [[ $days =~ ^[1-9][0-9]*$ ]]; then
    echo "Nothing was saved. BACKUP_DAYS must be a whole number, 1 or more." >&2
    exit 1
fi
export GNUPGHOME=$(mktemp -d)
lock() { gpg --batch --quiet --trust-model always --compress-algo none --recipient-file /keys/public.asc --encrypt --output "$1"; }

name=$(date -u +%Y-%m-%d-%H%M%S)
folder=/backups/$name
trap 'rm -rf "$GNUPGHOME" "$folder.partial"' EXIT  # A failed backup leaves nothing behind to fill the disk.
mkdir "$folder.partial"
# Encrypted on the way, so the readable data is never written to the disk.
pg_dump --format=custom | lock "$folder.partial/database.dump.gpg"
tar -cz -C /data/media . | lock "$folder.partial/media.tar.gz.gpg"
(cd "$folder.partial" && sha256sum ./*.gpg > checksums)
sync
chown -R --reference=/backups "$folder.partial"
mv "$folder.partial" "$folder"  # A folder without ".partial" is always complete.
echo "Saved backups/$name"

# Only now, so that a backup that fails never costs an old one. Folders with other names are left alone.
oldest=$(date -u -d "$days days ago" +%Y-%m-%d-%H%M%S)
shopt -s nullglob
for old in /backups/20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9]{,.partial}; do
    if [[ $(basename "$old" .partial) < $oldest ]]; then
        rm -rf "$old"
        echo "Deleted backups/$(basename "$old"), which was older than $days days"
    fi
done
