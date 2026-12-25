#!/bin/sh
# Runs once, when the production database is created. The app gets a user that owns only its own database.
set -eu
psql -v ON_ERROR_STOP=1 -v password="$APP_DB_PASSWORD" --username "$POSTGRES_USER" --dbname postgres <<'SQL'
CREATE ROLE careerai_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'password';
CREATE DATABASE careerai OWNER careerai_app;
REVOKE ALL ON DATABASE careerai FROM PUBLIC;
REVOKE CONNECT ON DATABASE postgres FROM PUBLIC;
SQL
# Only an administrator may add an extension.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname careerai -c 'CREATE EXTENSION vector'
