#!/bin/sh
set -eu

mode="${1:-api}"

case "$mode" in
  api)
    export DATABASE_URL="$(cat /run/secrets/database_url_app)"
    export JWT_SECRET="$(cat /run/secrets/jwt_secret)"
    exec uvicorn ai_company.main:create_app \
      --factory \
      --host 0.0.0.0 \
      --port 8000 \
      --log-config /etc/t3a/uvicorn-logging.json \
      --proxy-headers \
      --forwarded-allow-ips='*'
    ;;
  migrate)
    export DATABASE_URL="$(cat /run/secrets/database_url_migrator)"
    exec alembic -c /app/database/alembic.ini upgrade head
    ;;
  *)
    echo "unsupported T3-A API entrypoint mode: $mode" >&2
    exit 2
    ;;
esac
