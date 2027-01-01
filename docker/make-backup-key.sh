#!/bin/bash
# Makes the two keys for the backups, once. The public one can only lock them, and only the private one opens them.
set -euo pipefail
umask 077
cd /keys
if [ -e public.asc ] || [ -e private.asc ]; then
    echo "Nothing was changed. The folder backup-key already has a key, and older backups need it." >&2
    exit 1
fi
export GNUPGHOME=$(mktemp -d)
gpg --batch --quiet --passphrase '' --quick-generate-key "CareerAI backups" future-default default never
gpg --batch --armor --export > public.asc
gpg --batch --armor --export-secret-keys > private.asc
chown --reference=. public.asc private.asc
echo "Made backup-key/public.asc and backup-key/private.asc."
echo "Keep private.asc in two safe places away from the server. Without it nobody can open a backup, not even you."
