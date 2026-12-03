#!/bin/sh
set -eu

psql -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  -v debezium_user="$DEBEZIUM_USER" \
  -v debezium_password="$DEBEZIUM_PASSWORD" \
  -v database="$POSTGRES_DB" <<'SQL'
SELECT format(
    'CREATE ROLE %I WITH LOGIN REPLICATION PASSWORD %L',
    :'debezium_user',
    :'debezium_password'
) \gexec

GRANT CONNECT ON DATABASE :"database" TO :"debezium_user";
GRANT USAGE ON SCHEMA public TO :"debezium_user";
GRANT SELECT ON ALL TABLES IN SCHEMA public TO :"debezium_user";
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO :"debezium_user";
SQL
