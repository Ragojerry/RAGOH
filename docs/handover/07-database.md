# 07 — Database and data dictionary

> Evidence labels: **[V]** verified in code or on a database migrated from the code · **[I]** inferred · **[C]** needs confirmation.
> Generated reference files (from a database built with `alembic upgrade head` on 15 Dec 2026):
> - `reference/data_dictionary.md` / `.csv` — **every table and column** (351 columns): type, required, default, keys/relationships, description, example (examples from the demo database; secret-like columns never sampled)
> - `reference/database_objects.csv` — 67 indexes, 5 GIST indexes, 61 foreign keys, 12 unique constraints, extension and function list
> - `reference/erd.md` — Mermaid entity-relationship diagram (35 tables, 61 relations)
> - `reference/schema.sql` — full schema (`pg_dump --schema-only`) of a fresh database
> - `database/` — `backup.sh`, `restore.sh`, `export_csv.sh`, `sample_queries.sql` (the queries were run successfully against the demo database)

## 1. Technology and connection [V]
| Item | Value |
|---|---|
| Engine | PostgreSQL **16** with PostGIS **3.4** — Docker image `postgis/postgis:16-3.4` on the server (`deploy/staging/docker-compose.yml`, service `db`) |
| Database / user | `ragoh` / `ragoh`; password from SSM `/ragoh/staging/DB_PASSWORD` |
| Connection | `RAGOH_DATABASE_URL=postgresql+psycopg://ragoh:<password>@db:5432/ragoh` (psycopg 3 driver, SQLAlchemy 2) — inside the Docker network only; port 5432 is **not** published on the host |
| Data directory | Host folder `/opt/ragoh/data/postgres` (bind mount) on the encrypted EBS root disk |
| Schema | `public` only. Extensions: `postgis`, `plpgsql` |
| Migrations | Alembic, `backend/alembic/versions/0001…0010`; applied automatically at API start (`docker-entrypoint.sh`); CI checks models and migrations are in sync |
| Seed | `python -m app.seed` (admin user) and `--demo` (demo FCT data) on every API start, idempotent; staging runs with `RAGOH_SEED_DEMO=true` |

## 2. Tables [V]
35 application tables (plus the `gps_points` monthly partitions and PostGIS's `spatial_ref_sys`).

| Group | Tables | Notes |
|---|---|---|
| Organisation & geography | organisations, campaigns, admin_areas | admin_areas has a materialised `path` for scope |
| People & access | users, user_area_access, teams, team_members, devices, consents, refresh_tokens, api_tokens | |
| Work | visit_points, assignments, work_areas, work_area_presence | visit_points soft-deleted (`deleted_at`) |
| Forms & data | forms, form_versions, submissions, submission_media, backchecks, kpis | answers in `submissions.data` (JSONB) |
| Tracking | shifts, gps_points (partitioned), device_events, stops, collector_day_summaries, routes_planned, heartbeats | |
| Supervision | flags, flag_actions, messages, notifications | |
| System | audit_logs, app_config, integration_states | |

Full column-level dictionary: `reference/data_dictionary.md`. Example (excerpt):

| Field | Data type | Required | Description | Example | Relationships |
|---|---|---|---|---|---|
| `visit_points.id` | UUID | yes | Primary key | 704eba28-… | referenced by assignments, stops, submissions, backchecks |
| `visit_points.campaign_id` | UUID | yes | Project | 7163db49-… | → campaigns.id |
| `visit_points.external_id` | VARCHAR(100) | yes | Your ID for the point, unique within the project | NG-FC-AMAC-HH-001 | unique (campaign_id, external_id) |
| `visit_points.geom` | geometry(POINT,4326) | yes | Location, WGS84 | POINT(7.49476 9.021501) | GIST index |
| `visit_points.geofence_m` | INTEGER | yes | How close a collector must be | 50 | — |
| `visit_points.deleted_at` | TIMESTAMPTZ | no | Soft delete | — | — |

## 3. Keys, relationships and constraints [V]
- **Primary keys:** UUID `id` on most tables (client-generated for shifts, submissions, gps_points, device_events so offline records merge safely). Composite keys: `gps_points (id, recorded_at)` (partitioning), `collector_day_summaries (user_id, local_date)`, `user_area_access (user_id, admin_area_id)`, `integration_states (name, campaign_id)`; single-column natural keys: `heartbeats.user_id`, `work_area_presence.user_id`, `app_config.key`.
- **Foreign keys:** 61 (list in `database_objects.csv`). `ON DELETE CASCADE` on: user_area_access, team_members (team), refresh_tokens, form_versions, submission_media, flag_actions, heartbeats, work_area_presence, integration_states, kpis (form), api_tokens. Everything else is RESTRICT (default) — users and points are disabled/soft-deleted rather than deleted.
- **Unique constraints:** organisations.name, admin_areas.code, users.username, teams (campaign_id, name), visit_points (campaign_id, external_id), forms (campaign_id, id_string), form_versions (form_id, version), submission_media (submission_id, field_name), flags (rule_id, collector_id, local_date, subject_type, subject_id), notifications.dedupe_key, refresh_tokens.token_hash, api_tokens.token_hash.
- **Check constraints:** none. Enumerations are PostgreSQL enum types: `user_role`, `user_status`, `area_level`, `point_type`, `assignment_status`, `assignment_kind`, `team_role`, `form_kind`, `severity`, `flag_status`, `backcheck_status`.
- **Indexes:** 67 B-tree (incl. composite read-path indexes from migration 0007: stops (user, date), submissions (user, ended_at), assignments (collector, status), flags (collector, date) and (status, severity), device_events (user, time), audit_logs (action, time), notifications (status); `admin_areas.path` with `text_pattern_ops` for prefix search) and 5 GIST spatial indexes.

### Main relationships
```mermaid
erDiagram
  organisations ||--o{ campaigns : has
  organisations ||--o{ users : has
  campaigns ||--o{ teams : has
  campaigns ||--o{ visit_points : has
  campaigns ||--o{ forms : has
  campaigns ||--o{ work_areas : has
  campaigns ||--o{ kpis : has
  admin_areas ||--o{ admin_areas : parent
  admin_areas ||--o{ teams : "works in"
  admin_areas |o--o{ visit_points : contains
  teams ||--o{ team_members : has
  users ||--o{ team_members : "member of"
  users ||--o{ user_area_access : "may see"
  visit_points ||--o{ assignments : "given as"
  users ||--o{ assignments : collector
  forms ||--o{ form_versions : versions
  form_versions ||--o{ submissions : answered
  users ||--o{ submissions : filled
  assignments |o--o{ submissions : completes
  submissions ||--o{ submission_media : photos
  users ||--o{ shifts : works
  users ||--o{ stops : "stayed at"
  visit_points |o--o{ stops : matched
  users ||--o{ collector_day_summaries : "per day"
  users ||--o{ flags : about
  flags ||--o{ flag_actions : "follow-up"
  flags |o--o{ backchecks : "led to"
  users ||--o{ work_areas : "works in"
  users ||--o{ api_tokens : owns
  forms ||--o{ kpis : "measured on"
```
All 61 relations, with key columns: `reference/erd.md`. (`gps_points`, `device_events.shift_id`, `submissions.shift_id`, `audit_logs.actor_id` and a few others hold ids **without** foreign keys, for write speed or because the row may arrive before its parent.)

### Data flow between the main tables
```mermaid
flowchart LR
  VP[visit_points] --> AS[assignments]
  AS -->|/sync/pull| PHONE((phone))
  PHONE -->|/sync/push| SH[shifts] & GP[gps_points] & SB[submissions] & DE[device_events] & AS
  GP --> ST[stops] --> DS[collector_day_summaries]
  SB --> FL[flags]
  ST --> FL
  DE --> FL
  DS --> FL
  FL --> FA[flag_actions] & MS[messages] & BC[backchecks] & NO[notifications]
  BC --> AS
  SB & DS & FL & ST -->|integrations| EXT((ES / DHIS2 / DIGIT))
```

## 4. Views, stored procedures, triggers [V]
- **Views:** none created by RAGOH (`geometry_columns`, `geography_columns` belong to PostGIS).
- **Functions:** one — `ragoh_ensure_gps_partition(month_start date)` creates the monthly partition `gps_points_YYYY_MM` if missing (migration 0003); called from `services/tracking.py: ensure_partitions` before inserting GPS points. Migration 0003 creates partitions for the months around the migration date plus a **default partition** `gps_points_default`, so inserts never fail.
- **Triggers:** none. `updated_at` is set by SQLAlchemy (`onupdate`), not by a trigger.

## 5. Migrations [V]
| Revision | Adds |
|---|---|
| 0001 initial schema | PostGIS, organisations, campaigns, admin_areas, users, user_area_access, teams, team_members, devices, consents, refresh_tokens, visit_points, assignments, audit_logs, app_config |
| 0002 forms shifts submissions | forms, form_versions, shifts, submissions, submission_media |
| 0003 tracking stops summaries | gps_points (partitioned) + partition function, device_events, stops, collector_day_summaries |
| 0004 routes planned | routes_planned |
| 0005 flags follow-up messages back-checks | flags, flag_actions, messages, backchecks; assignment kind/note; risk columns |
| 0006 heartbeats notifications relay key | heartbeats, notifications, users.relay_key |
| 0007 device wipe and read-path indexes | device block/wipe columns, composite indexes |
| 0008 integration states | integration_states |
| 0009 work areas | work_areas, work_area_presence |
| 0010 KPIs and API tokens | kpis, api_tokens |

Commands: `cd backend && uv run alembic upgrade head` · `uv run alembic history` · `uv run alembic downgrade -1` (each migration has a downgrade).

## 6. Seed data [V]
`backend/app/seed.py`:
- Always: organisation and user `admin` (password from `RAGOH_ADMIN_PASSWORD`; only set when the user is first created).
- `--demo`: FCT country/state and six area councils as **approximate rectangles** (replace with official boundaries), project "FCT Pilot Survey", Team AMAC (sup1, col1, col2) and Team Bwari (sup2, col3, col4) — the demo database also has `col5` — 120 demo households, the three seed forms (`app/seed_forms.py`), passwords from `RAGOH_DEMO_PASSWORD`.
- Staging therefore contains demo accounts with a shared password (see Document 10).

## 7. Audit fields and retention [V]
- `created_at` / `updated_at` on most tables (server time, UTC). Phone-created records also keep `received_at` and the phone's own times (`started_at`, `recorded_at`, `occurred_at`) plus `clock_offset_s`.
- Who-did-what is in `audit_logs` (append-only by convention; no database-level protection) — actions include login, login_failed, logout, refresh_token_reuse, password_reset, track_view, export, device_block/unblock/wiped, consent, campaign_create, team_create, admin_area_import, api_token_create/revoke, KPI and integration changes.
- **Retention** (daily cron 02:45, `python -m app.maintenance retention`, values from the default settings `retention.*`): raw GPS 90 days, device events 180 days, notifications 60 days, audit log 730 days. Stops and day summaries are kept indefinitely. Old empty GPS partitions are dropped [I].

## 8. Sensitive information and protection

| Data | Where | Sensitivity | Protection in place [V] | Recommended |
|---|---|---|---|---|
| Passwords, PIN | users.password_hash (Argon2), pin_hash | Secret | Hashed; never exported | — |
| Refresh tokens, data tokens | refresh_tokens.token_hash, api_tokens.token_hash (SHA-256) | Secret | Hashed | — |
| Relay key | users.relay_key | Secret | Only sent to the user's own phone | Exclude from any data export (the `export_csv.sh` script does) |
| Push tokens | devices.push_token | Secret-like | Not exported | — |
| Names, phone, email | users | Personal | Scope rules; audit of exports | — |
| GPS tracks, stops, positions | gps_points, stops, heartbeats, submissions geom | **Personal, location** (NDPA 2023) | Collected only during shifts; privacy notice + consent; 90-day retention; every view of a track audited | Keep archives encrypted; delete when no longer needed |
| Survey answers and photos | submissions.data, media files | Personal (household data) | Scope rules; exports audited | Same |
| IP addresses | audit_logs.ip | Personal | — | — |
| Original XLSForms | form_versions.xlsform | Business | — | — |

The database disk is encrypted (EBS); backups in S3 use server-side encryption (SSE-S3) and the bucket blocks public access [V]. Database traffic stays inside the Docker network.

## 9. Backup, restore and export procedures

### Current automatic backup [V]
`/etc/cron.d/ragoh-backup` (written by `deploy.sh`): every night at **02:15** (server time, UTC) `pg_dump -Fc` of database `ragoh` → `s3://ragoh-staging-backups-568898409880/postgres/ragoh-YYYYMMDD.dump`; S3 lifecycle deletes after **30 days**. Log: `/var/log/ragoh-backup.log`. **Photos in `/opt/ragoh/data/media` are not backed up.**

### Manual backup, restore, export
Scripts in `database/` (run on the server in a Systems Manager session):
```bash
sudo bash backup.sh s3://ragoh-staging-backups-568898409880/manual   # DB dump + schema + photos tarball
sudo bash restore.sh /tmp/ragoh-20261215-0900.dump /tmp/ragoh-media-20261215-0900.tar.gz
sudo bash export_csv.sh                                              # every table as CSV (no secret columns)
```
Restore into a fresh local PostGIS (developer machine):
```bash
docker run -d --name ragoh-db -e POSTGRES_USER=ragoh -e POSTGRES_PASSWORD=ragoh -e POSTGRES_DB=ragoh -p 5432:5432 postgis/postgis:16-3.4
pg_restore -h localhost -U ragoh -d ragoh --no-owner ragoh-YYYYMMDD.dump
cd backend && RAGOH_DATABASE_URL=postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh uv run alembic upgrade head
```
Download the latest nightly dump (AWS CloudShell, read-only):
```bash
aws s3 ls s3://ragoh-staging-backups-568898409880/postgres/ --region eu-north-1 | tail -3
aws s3 cp s3://ragoh-staging-backups-568898409880/postgres/ragoh-YYYYMMDD.dump . --region eu-north-1
```
The scripts were written for this handover and have **not been run on the live server** [C]; the SQL in `sample_queries.sql` was run against the demo database.

## 10. Sample SQL
See `database/sample_queries.sql` (people by role, team membership, coverage per collector, submissions per form/day, a JSONB answer, open flags by rule, a collector's day summaries, GPS partitions, privacy audit, table sizes) and the spatial queries in Document 05 §12.
