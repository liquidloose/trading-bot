#!/bin/sh
set -eu

echo "Waiting for Postgres at ${POSTGRES_HOST:-localhost}:${POSTGRES_PORT:-5432}..."
until python - <<'PY'
import os, sys
import psycopg
host = os.environ.get("POSTGRES_HOST", "localhost")
port = int(os.environ.get("POSTGRES_PORT", "5432"))
user = os.environ.get("POSTGRES_USER", "trading")
password = os.environ.get("POSTGRES_PASSWORD", "trading")
dbname = os.environ.get("POSTGRES_DB", "trading")
try:
    with psycopg.connect(host=host, port=port, user=user, password=password, dbname=dbname, connect_timeout=3):
        pass
except Exception as exc:
    print(exc)
    sys.exit(1)
sys.exit(0)
PY
do
  sleep 2
done

python manage.py migrate --noinput
python manage.py ensure_db_roles || true
python manage.py collectstatic --noinput

exec "$@"
