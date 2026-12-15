#!/bin/sh
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set=test_db="$TEST_DB_NAME" <<'EOSQL'
SELECT format('CREATE DATABASE %I', :'test_db') \gexec
EOSQL
