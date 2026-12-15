#!/usr/bin/env bash
# Export every table to CSV (for archiving data outside PostgreSQL). Run ON the server as root.
# Output: /tmp/ragoh-csv-<date>.tar.gz. Geometries are exported as WKT text.
# Secret columns (password/PIN/token hashes, relay keys, push tokens) are left out.
set -euo pipefail
cd /opt/ragoh
OUT=/tmp/ragoh-csv-$(date +%Y%m%d)
mkdir -p "$OUT"
TABLES=$(docker compose exec -T db psql -U ragoh -d ragoh -Atc \
  "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename NOT LIKE 'gps_points_%' AND tablename <> 'spatial_ref_sys' ORDER BY 1")
for t in $TABLES; do
  COLS=$(docker compose exec -T db psql -U ragoh -d ragoh -Atc \
    "SELECT string_agg(CASE WHEN udt_name='geometry' THEN format('ST_AsText(%I) AS %I', column_name, column_name) ELSE quote_ident(column_name) END, ', ' ORDER BY ordinal_position)
     FROM information_schema.columns WHERE table_schema='public' AND table_name='$t'
       AND column_name !~ '(hash|token|relay_key|xlsform)'")
  docker compose exec -T db psql -U ragoh -d ragoh -c "\copy (SELECT $COLS FROM \"$t\") TO STDOUT WITH CSV HEADER" > "$OUT/$t.csv"
done
tar -czf "$OUT.tar.gz" -C /tmp "$(basename "$OUT")" && ls -lh "$OUT.tar.gz"
