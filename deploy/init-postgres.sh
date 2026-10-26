#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
    -v app_password="$APP_DB_PASSWORD" -v reader_password="$READONLY_DB_PASSWORD" <<'SQL'
SELECT format('CREATE ROLE ocean_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD %L', :'app_password') \gexec
SELECT format('CREATE ROLE ocean_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD %L', :'reader_password') \gexec
CREATE DATABASE ocean_sentinel OWNER ocean_app;
ALTER ROLE ocean_reader SET default_transaction_read_only = on;
ALTER ROLE ocean_reader SET statement_timeout = '5s';
ALTER ROLE ocean_reader SET idle_in_transaction_session_timeout = '10s';
\connect ocean_sentinel
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO ocean_reader;
SQL
