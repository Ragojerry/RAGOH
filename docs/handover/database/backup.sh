#!/usr/bin/env bash
# Back up the RAGOH database and photos. Run ON the server (AWS Systems Manager session) as root.
# Read-only for the database (pg_dump); writes the backup files to /tmp and, optionally, S3.
#   sudo bash backup.sh                      -> /tmp/ragoh-<date>.dump and /tmp/ragoh-media-<date>.tar.gz
#   sudo bash backup.sh s3://<bucket>/manual  -> also copies both files to S3
set -euo pipefail
cd /opt/ragoh
STAMP=$(date +%Y%m%d-%H%M)
DUMP=/tmp/ragoh-$STAMP.dump
MEDIA=/tmp/ragoh-media-$STAMP.tar.gz
docker compose exec -T db pg_dump -U ragoh -Fc ragoh > "$DUMP"          # custom format, compressed
docker compose exec -T db pg_dump -U ragoh --schema-only ragoh > "/tmp/ragoh-schema-$STAMP.sql"
tar -czf "$MEDIA" -C /opt/ragoh/data media                              # photos (NOT in the nightly backup)
ls -lh "$DUMP" "$MEDIA" "/tmp/ragoh-schema-$STAMP.sql"
pg_restore --list "$DUMP" >/dev/null 2>&1 || docker run --rm -i postgis/postgis:16-3.4 pg_restore --list < "$DUMP" > /dev/null
echo "Dump is readable."
if [ "${1:-}" != "" ]; then
  aws s3 cp "$DUMP" "$1/" && aws s3 cp "$MEDIA" "$1/" && aws s3 cp "/tmp/ragoh-schema-$STAMP.sql" "$1/"
fi
