#!/bin/sh
set -eu

# Only runs on a new PostgreSQL volume; credentials are never printed.
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 \
  --set app_password="$DB_PASSWORD" --set owner_password="$MIGRATION_PASSWORD" <<'SQL'
CREATE ROLE risklens_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'owner_password';
CREATE ROLE risklens_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD :'app_password';
CREATE ROLE risklens_reader NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE EXTENSION IF NOT EXISTS vector;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO risklens_owner;
GRANT USAGE ON SCHEMA public TO risklens_app, risklens_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE risklens_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO risklens_app;
ALTER DEFAULT PRIVILEGES FOR ROLE risklens_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO risklens_app;
ALTER DEFAULT PRIVILEGES FOR ROLE risklens_owner IN SCHEMA public
  GRANT SELECT ON TABLES TO risklens_reader;
SQL
