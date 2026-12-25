#!/bin/sh
# Saves the database and the uploaded files in one folder. See "Backups" in docs/deployment.md.
set -eu
umask 077
name=$(date -u +%Y-%m-%d-%H%M%S)
folder=/backups/$name
mkdir -p "$folder.partial"
pg_dump --format=custom --file="$folder.partial/database.dump"
tar -czf "$folder.partial/media.tar.gz" -C /data/media .
(cd "$folder.partial" && sha256sum database.dump media.tar.gz > checksums)
mv "$folder.partial" "$folder"  # A folder without ".partial" is always complete.
echo "Saved backups/$name"
