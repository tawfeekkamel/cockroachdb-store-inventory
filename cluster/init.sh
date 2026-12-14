#!/bin/bash
# Initialises the CockroachDB cluster and loads the schema (idempotent).
set -u
HOST=roach1:26257

echo "Waiting for roach1..."
sleep 5

echo "Initialising cluster (ignored if already initialised)..."
/cockroach/cockroach init --insecure --host=roach1:26357 || true

until /cockroach/cockroach sql --insecure --host=$HOST -e "SELECT 1" >/dev/null 2>&1; do
  echo "SQL not ready yet, retrying..."
  sleep 2
done

if /cockroach/cockroach sql --insecure --host=$HOST --format=csv -e "SHOW DATABASES" | grep -qx "store"; then
  echo "Database 'store' already exists - skipping schema load."
else
  echo "Loading schema.sql ..."
  /cockroach/cockroach sql --insecure --host=$HOST -f /schema.sql
  echo "Schema loaded."
fi

/cockroach/cockroach sql --insecure --host=$HOST -d store -e "SHOW TABLES"
echo "Done."
