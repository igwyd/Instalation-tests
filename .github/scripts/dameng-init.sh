#!/usr/bin/env bash
# Prepare a stock Dameng container (onlyoffice/damengdb) for ONLYOFFICE Docs, the same steps as
# tests/damengdb/damengdb.Dockerfile in ONLYOFFICE/Docker-DocumentServer (the stock image has no
# ONLYOFFICE user and no tables): wait until the DB accepts connections, create the user, apply the
# schema createdb.sql taken from the DS image under test, give the user access to the SYSDBA tables
# and verify that the user can read them.
#
# Env:
#   CONTAINER  - Dameng container name (required)
#   DS_IMAGE   - DS image the schema (createdb.sql) is taken from (required)
#   DB_USER    - user to create (required)
#   DB_PWD     - password for DB_USER (required)
#   SYSDBA_PWD - SYSDBA password (default SYSDBA_dm001, as in the stock image)
#   TIMEOUT    - seconds to wait for the DB (default 300)
set -euo pipefail

: "${CONTAINER:?}" "${DS_IMAGE:?}" "${DB_USER:?}" "${DB_PWD:?}"
SYSDBA_PWD="${SYSDBA_PWD:-SYSDBA_dm001}"
TIMEOUT="${TIMEOUT:-300}"
DISQL=/opt/dmdbms/bin/disql
SCHEMA_IN_IMAGE=/var/www/onlyoffice/documentserver/server/schema/dameng/createdb.sql

# run disql as <user> inside the DB container; extra args go to disql (-e "sql" or `file)
disql_as() { # <user> <password> [disql args...]
  local u="$1" p="$2"; shift 2
  docker exec -e LD_LIBRARY_PATH=/opt/dmdbms/bin "$CONTAINER" "$DISQL" "$u/$p@localhost:5236" "$@"
}

# run a script file with disql (backtick = disql "run file"); positional args keep the quoting simple
run_sql_file() { # <name without .sql>
  docker exec -e LD_LIBRARY_PATH=/opt/dmdbms/bin "$CONTAINER" bash -c \
    '"$1" "SYSDBA/$2@localhost:5236" "\`/tmp/$3.sql"' _ "$DISQL" "$SYSDBA_PWD" "$1"
}

echo "Waiting for Dameng in '$CONTAINER' (up to ${TIMEOUT}s)..."
start=$(date +%s)
until disql_as SYSDBA "$SYSDBA_PWD" -e "SELECT 1;" 2>&1 | grep -q "^1$\|1 rows\|已用时间\|Elapsed"; do
  if [ "$(docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null)" != "true" ]; then
    echo "::error::Dameng container '$CONTAINER' is not running"
    docker logs --tail 50 "$CONTAINER" || true
    exit 1
  fi
  if [ $(( $(date +%s) - start )) -ge "$TIMEOUT" ]; then
    echo "::error::Dameng in '$CONTAINER' did not accept connections within ${TIMEOUT}s"
    docker logs --tail 50 "$CONTAINER" || true
    exit 1
  fi
  sleep 5
done
echo "Dameng is up after $(( $(date +%s) - start ))s"

echo "Creating user \"$DB_USER\"..."
disql_as SYSDBA "$SYSDBA_PWD" -e "create user \"${DB_USER}\" identified by \"${DB_PWD}\";"
disql_as SYSDBA "$SYSDBA_PWD" -e "GRANT SELECT ON DBA_TAB_COLUMNS TO ${DB_USER};"

echo "Applying schema from $DS_IMAGE..."
# createdb.sql comes from the DS image under test; EXIT is appended so disql returns after the script
{ docker run --rm --entrypoint cat "$DS_IMAGE" "$SCHEMA_IN_IMAGE"; echo "EXIT"; } \
  | docker exec -i "$CONTAINER" bash -c 'cat > /tmp/createdb.sql'
run_sql_file createdb

echo "Granting $DB_USER access to the SYSDBA tables..."
# the schema is created under SYSDBA, DS connects as $DB_USER and reaches the tables through synonyms
docker exec -i "$CONTAINER" bash -c 'cat > /tmp/permissions.sql' <<SQL
CREATE SYNONYM ${DB_USER}.DOC_CHANGES FOR sysdba.DOC_CHANGES;
CREATE SYNONYM ${DB_USER}.TASK_RESULT FOR sysdba.TASK_RESULT;
GRANT ALL PRIVILEGES ON sysdba.DOC_CHANGES TO ${DB_USER};
GRANT ALL PRIVILEGES ON sysdba.TASK_RESULT TO ${DB_USER};
EXIT
SQL
run_sql_file permissions

echo "Verifying access as \"$DB_USER\"..."
OUT=$(disql_as "$DB_USER" "$DB_PWD" -e "SELECT count(*) FROM ${DB_USER}.DOC_CHANGES;" 2>&1 || true)
echo "$OUT"
if echo "$OUT" | grep -qiE "error|invalid|无效|没有"; then
  echo "::error::User '$DB_USER' cannot read DOC_CHANGES in '$CONTAINER'"
  exit 1
fi
if ! disql_as "$DB_USER" "$DB_PWD" -e "SELECT column_name FROM DBA_TAB_COLUMNS WHERE table_name='DOC_CHANGES';" 2>&1 | grep -q "ID"; then
  echo "::error::User '$DB_USER' cannot read DBA_TAB_COLUMNS (DS getTableColumns would fail)"
  exit 1
fi
echo "Dameng is ready: user '$DB_USER', schema applied"
