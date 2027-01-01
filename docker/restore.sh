#!/bin/sh
# Replaces the database and the uploaded files with a backup. Everything newer than the backup is lost.
set -eu
folder=/backups/${1:?Name the backup, for example 2026-01-31-120000}
cd "$folder"
sha256sum -c checksums
if [ "${2:-}" != "--replace" ]; then
    echo "The backup is complete. Nothing was changed."
    echo "Add --replace to erase the current data and put this backup in its place."
    exit 0
fi
# Docker knows these names only while the containers run.
if getent hosts server || getent hosts worker || getent hosts interview-worker; then
    echo "Nothing was changed. Stop the server and both workers first." >&2
    exit 1
fi
# The extension belongs to the administrator and is already there.
pg_restore --list database.dump | grep -v EXTENSION > /tmp/contents
pg_restore --use-list=/tmp/contents --clean --if-exists --no-owner --single-transaction --exit-on-error \
    --dbname="$PGDATABASE" database.dump
find /data/media -mindepth 1 -delete
tar -xzf media.tar.gz -C /data/media
echo "Restored backups/$1"
