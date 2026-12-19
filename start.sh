#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

export PGDATA="$ROOT/data"
export USER="$(id -un)"

mkdir -p logs postgres
mkdir -p cache/{client_body,proxy,fastcgi,uwsgi,scgi}

NGINX_CMD=(nginx -p "$ROOT/" -c "$ROOT/nginx.conf" -e "$ROOT/logs/error.log")

cleanup() {
    "${NGINX_CMD[@]}" -s quit 2>/dev/null || true
    pg_ctl -D "$PGDATA" -m fast -w stop 2>/dev/null || true
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Initialization of PostgreSQL
if [ ! -f "$PGDATA/PG_VERSION" ]; then
    initdb -D "$PGDATA" --locale=C --encoding=UTF8 --auth=trust

    sed "s|replace_unix_dir|$ROOT/postgres|g" \
        postgresql.conf.tpl > "$PGDATA/postgresql.conf"
fi

# Start PostgreSQL
if ! pg_ctl -D "$PGDATA" status >/dev/null 2>&1; then
    pg_ctl -D "$PGDATA" -l "$ROOT/logs/postgresql.log" -w start
fi

# Create database
if ! psql -h 127.0.0.1 -d postgres -tAc \
    "SELECT 1 FROM pg_database WHERE datname='appdb'" | grep -qx 1; then
    createdb -h 127.0.0.1 appdb
fi

# Check and start NGINX
"${NGINX_CMD[@]}" -t
"${NGINX_CMD[@]}"

echo "NGINX: http://localhost:8080"
echo "Starting Flask with Waitress..."

# Start Flask application
python main.py