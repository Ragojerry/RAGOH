#!/usr/bin/env bash
# Restore a RAGOH database dump into the running stack. DESTROYS the current database content.
# Run ON the server as root:  sudo bash restore.sh /tmp/ragoh-YYYYMMDD.dump [/tmp/ragoh-media-….tar.gz]
set -euo pipefail
DUMP="$1"; MEDIA="${2:-}"
cd /opt/ragoh
read -r -p "This replaces the database 'ragoh' with $DUMP. Type RESTORE to continue: " ok
[ "$ok" = "RESTORE" ] || exit 1
docker compose stop api                      # nothing writes while restoring
docker compose exec -T db psql -U ragoh -d postgres -c "DROP DATABASE IF EXISTS ragoh WITH (FORCE);"
docker compose exec -T db psql -U ragoh -d postgres -c "CREATE DATABASE ragoh OWNER ragoh;"
docker compose exec -T db pg_restore -U ragoh -d ragoh --no-owner < "$DUMP"
if [ -n "$MEDIA" ]; then tar -xzf "$MEDIA" -C /opt/ragoh/data && chown -R 10001 /opt/ragoh/data/media; fi
docker compose start api                     # runs `alembic upgrade head` if the dump is older
sleep 20; docker compose exec -T api curl -fsS http://localhost:8000/health && echo " restored"
