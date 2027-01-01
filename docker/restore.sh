#!/bin/bash
# Replaces the database and the uploaded files with a backup. Everything newer than the backup is lost.
set -euo pipefail
umask 077
cd "/backups/${1:?Name the backup, for example 2026-01-31-120000}"
sha256sum -c checksums
if [ -e database.dump ]; then
    files=$PWD  # From before backups were encrypted.
elif [ -s /keys/private.asc ]; then
    files=$(mktemp -d)
    export GNUPGHOME=$(mktemp -d)
    trap 'rm -rf "$files" "$GNUPGHOME"' EXIT
    gpg --batch --quiet --import /keys/private.asc
    # Both are opened completely before anything is replaced.
    for name in database.dump media.tar.gz; do
        gpg --batch --quiet --trust-model always --output "$files/$name" --decrypt "$name.gpg"
    done
else
    echo "The files are undamaged. Nothing was changed."
    echo "To open the backup, put the private key in backup-key/private.asc." >&2
    [ "${2:-}" != "--replace" ]
    exit
fi
# The extension belongs to the administrator and is already there.
pg_restore --list "$files/database.dump" | grep -v EXTENSION > /tmp/contents
tar -tzf "$files/media.tar.gz" > /dev/null
if [ "${2:-}" != "--replace" ]; then
    echo "The backup is complete and can be opened. Nothing was changed."
    echo "Add --replace to erase the current data and put this backup in its place."
    exit 0
fi
# Docker knows these names only while the containers run.
for name in server worker interview-worker nightly-backup; do
    if getent hosts "$name" > /dev/null; then
        echo "Nothing was changed. Stop the server, both workers and nightly-backup first." >&2
        exit 1
    fi
done
pg_restore --use-list=/tmp/contents --clean --if-exists --no-owner --single-transaction --exit-on-error \
    --dbname="$PGDATABASE" "$files/database.dump"
find /data/media -mindepth 1 -delete
tar -xzf "$files/media.tar.gz" -C /data/media
echo "Restored backups/$1"
