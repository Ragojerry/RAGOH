# 17 — Traceability matrix

USER SCREEN → FRONTEND COMPONENT → API ENDPOINT → BACKEND SERVICE → DATABASE TABLES → OUTPUT. Built from the code at `b0e7ce4` (web API calls extracted from `apps/web/src`, phone calls from `apps/mobile/src/lib`, server functions from `reference/api_inventory.csv`).

| # | Functionality | User screen | Frontend component | API endpoint(s) | Backend router → service | Tables | Output |
|---|---|---|---|---|---|---|---|
| 1 | Sign in (web) | A1 Sign in | `apps/web/src/pages/Login.tsx`, `lib/api.ts` | `POST /auth/login`, `/auth/refresh` | `auth.py` → `core/security.py`, `services/rate_limit.py` | users, refresh_tokens, audit_logs | Session; Live map |
| 2 | Sign in + PIN (phone) | B1 | `components/AuthScreens.tsx`, `lib/api.ts`, `lib/secure.ts` | `POST /auth/login` | `auth.py` | users, refresh_tokens, devices | Keystore tokens, PIN |
| 3 | Privacy consent | B1, A12 | `components/PrivacyNotice.tsx`, `pages/Privacy.tsx` | `GET /me/privacy`, `POST /me/consent` | `collectors.py` → `core/privacy.py` | consents, audit_logs | Consent recorded |
| 4 | Download work to the phone | B2 Home (sync) | `lib/sync.ts`, `lib/repo.ts` | `GET /sync/pull` | `sync.py` | campaigns, forms, form_versions, assignments, visit_points, work_areas, messages, flags | Local SQLCipher snapshot |
| 5 | Shift + GPS tracking | B2 | `lib/tracking.ts` | `POST /sync/push` (shifts, gps_points, device_events) | `sync.py` → `services/tracking.py` (`ensure_partitions`, `run_processing`), `services/stops.py` | shifts, gps_points, device_events, stops, collector_day_summaries | Stops, day summary |
| 6 | Fill a survey with photo | B5 | `app/form/[versionId].tsx`, `packages/form-engine`, `components/Question.tsx` | `POST /sync/push` (submissions), `POST /submissions/{id}/media` | `sync.py` | submissions, assignments, submission_media (+ file on disk) | Submission stored |
| 7 | Point not found / refused | B4 | `app/point/[id].tsx` | `POST /sync/push` (assignment_updates) | `sync.py` | assignments | Status changed |
| 8 | Walking route / day plan | B3, B4, B16 | `lib/routing.ts`, `packages/routing` | `GET /routes/to`, `/routes/between`, `POST /routes/day-plan` | `routes.py` → `services/routing.py` (OSRM/VROOM) | routes_planned | Route line, order |
| 9 | Offline map | B8 | `lib/offlineMap.ts` | `GET /map/style.json`, `/tiles/*` | `routes.py`; Caddy → go-pmtiles | — (files) | Offline tiles on phone |
| 10 | Work-area alerts | B2 | `lib/workArea.ts`, `lib/areaGeo.ts`, `lib/live.ts` | `POST /heartbeat` | `live.py` → `services/work_areas.py` (`check_presence`), `services/push.py` | heartbeats, work_area_presence, notifications | Phone + supervisor alerts |
| 11 | Hand data to supervisor | B10, B11 | `app/relay/send.tsx`, `relay/scan.tsx`, `packages/sync-core` | `GET /me/relay-key`, `POST /sync/push` (relays) | `live.py`, `sync.py` (ChaCha20-Poly1305) | users.relay_key, all synced tables | Data delivered once |
| 12 | Abnormal-behaviour flags | A8, B14, B17 | `pages/Flags.tsx`, `app/team/flag/[id].tsx` | `GET /flags`, `/flags/{id}`, `POST /flags/{id}/actions` | `flags.py` → `services/flags.py` (rules, risk), `services/push.py` | flags, flag_actions, messages, backchecks, assignments, notifications | Flag follow-up, push |
| 13 | Live map | A2, B13 | `pages/Live.tsx`, `components/MapView.tsx`, `app/team/map.tsx` | `GET /team/live`, `/map/points.geojson`, `/map/areas.geojson` | `live.py`, `analytics.py` → `services/scope.py` | heartbeats, users, team_members, assignments, visit_points, admin_areas | Map + table |
| 14 | Route replay | A3, B18 | `pages/Replay.tsx`, `app/team/replay/[id].tsx` | `GET /collectors/{id}/day`, `/flags`, `/risk` | `collectors.py` → `services/tracking.py` | gps_points, stops, summaries, routes_planned, submissions, audit_logs | Track replay; audit `track_view` |
| 15 | Team overview | A4 | `pages/Team.tsx`, `components/charts.tsx`, `Table.tsx` | `GET /analytics/team` | `analytics.py` | collector_day_summaries, submissions, flags | Tiles, charts, table |
| 16 | Coverage | A7 | `pages/Coverage.tsx` | `GET /analytics/coverage`, `/map/areas.geojson` | `analytics.py` | assignments, visit_points, admin_areas, submissions | Map + table |
| 17 | Assign points | A5, B20, B19 | `pages/Assign.tsx`, `app/team/assign/[id].tsx`, `team/reassign/[id].tsx` | `GET /assignments/overview`, `POST /assignments/bulk|unassign|reassign` | `work_areas.py`, `live.py` → `services/work_areas.py` | assignments, notifications, audit_logs | Points given; push |
| 18 | Add/edit/remove/upload points | A5, A18 | `pages/Assign.tsx`, `pages/admin/Places.tsx` | `POST /visit-points`, `PATCH /visit-points/{id}`, `POST /visit-points/delete|import`, `GET /visit-points/template.xlsx` | `visit_points.py` → `services/imports.py` | visit_points, assignments, admin_areas, audit_logs | Points; import report; Excel template |
| 19 | Work areas | A5, B21 | `pages/Assign.tsx`, `app/team/area/[id].tsx` | `/work-areas*` | `work_areas.py` → `services/work_areas.py` | work_areas, assignments | Areas; phones alert |
| 20 | Form data analysis + downloads | A6 | `pages/Data.tsx` | `/form-data/{id}/summary|submissions|export` | `form_data.py` → `services/form_data.py` | submissions, forms, form_versions, users, teams, audit_logs | Summaries; Excel/CSV/GeoJSON |
| 21 | KPIs | A6 | `pages/Data.tsx` (KpisTab, KpiEditor) | `/kpis`, `/kpis/values`, `/kpis/preview` | `form_data.py` → `services/form_data.py` | kpis, submissions | KPI cards, breakdown |
| 22 | BI feeds | A6 Connect; external tools | `pages/Data.tsx` (ConnectTab) | `/api-tokens`, `/feeds/forms/{id}.csv|.json`, `/feeds/kpis.*` | `form_data.py` (`token_user`) | api_tokens, submissions, kpis | CSV/JSON for Power BI/Excel/Sheets |
| 23 | Exports | A9 | `pages/Exports.tsx` | `GET /exports/{kind}` | `exports.py` | submissions, stops, flags, visit_points, gps_points, audit_logs | XLSX/CSV/GeoJSON file |
| 24 | Phones block/erase | A10, B1 | `pages/Devices.tsx`, `lib/wipe.ts` | `GET /devices`, `POST /devices/{id}/block|unblock`, `POST /devices/status` | `devices.py` | devices, refresh_tokens, audit_logs | Phone signed out/erased |
| 25 | Audit log | A11 | `pages/Audit.tsx` | `GET /audit-logs` | `audit_logs.py` | audit_logs | Log table |
| 26 | Integrations | A13 | `pages/Integrations.tsx` | `/integrations*`, `PUT /campaigns/{id}/config` | `integrations.py` → `integrations/*` (cron `app.integrations run`) | integration_states, campaigns | Data sent to ES/DHIS2/DIGIT |
| 27 | Projects & settings | A14 | `pages/admin/Projects.tsx` | `/campaigns*` | `campaigns.py` → `core/defaults.py` | campaigns, audit_logs | Settings applied to phones/server |
| 28 | Users | A15 | `pages/admin/Users.tsx` | `/users*` | `users.py` → `core/security.py`, `services/scope.py` | users, user_area_access, team_members, refresh_tokens | Accounts |
| 29 | Teams | A16 | `pages/admin/Teams.tsx` | `/teams*` | `teams.py` | teams, team_members | Teams |
| 30 | Forms | A17, B5 | `pages/admin/Forms.tsx` | `/forms*` | `forms.py` → `services/forms.py` (pyxform) | forms, form_versions | Form published to phones |
| 31 | Areas | A18 | `pages/admin/Places.tsx` | `/admin-areas*` | `areas.py` → `services/areas.py` | admin_areas | Area tree, boundaries |
| 32 | Messages | B7, B15, A8 | `app/messages.tsx`, `team/[id].tsx` | `/messages`, sync `messages`/`flag_replies` | `flags.py`, `sync.py` | messages, flag_actions | Messages both ways |
| 33 | Scheduled jobs | — | — | — (cron) | `maintenance.py` (retention, flags, watch), `integrations/__main__.py` | gps_points, device_events, notifications, audit_logs, flags | Clean-up, alerts |
| 34 | Backups | — | — | — (cron) | `pg_dump` | all | S3 dump |
