# 06 — API documentation

> Evidence labels: **[V]** verified in code or by calling the API · **[I]** inferred · **[C]** needs confirmation.
> The API is a FastAPI application; its OpenAPI 3.1 description is generated from the code, so the generated reference below is exact for the code at `b0e7ce4`.

## 1. Where everything is

| What | File |
|---|---|
| OpenAPI specification (exported from the app, not hand-written) | `reference/openapi.yaml` |
| Every operation with parameters, request fields (type, required, validation rules), responses and schemas | `reference/api_reference.md` (generated, ~3,600 lines) |
| Inventory table (one row per operation: module, method, path, source file:line, function, summary, authentication, roles, scope notes, parameters, body, response model, success status) | `reference/api_inventory.csv` |
| Screenshots of the API documentation UI | `screenshots/api/` (A01–A21, A90, A91) |
| Live interactive docs on a running server | `https://<host>/docs` (Swagger UI), `https://<host>/redoc` (ReDoc), `https://<host>/openapi.json` |

**108 operations** in 20 groups [V]: auth 4, users 5, admin areas 3, campaigns 6, teams 6, visit points 8, forms 7, sync 3, tracking 4, flags 8, routing 4, live 6, dashboard 5, exports 1, devices 4, audit 1, integrations 3, work areas 9, form data 19, system 2.

> **External dependency:** `/docs` and `/redoc` load their JavaScript and CSS from `cdn.jsdelivr.net` (FastAPI defaults). Without access to that CDN the pages are blank; `/openapi.json` still works. [V]

## 2. API documentation screenshots

| Ref | Screenshot | Shows |
|---|---|---|
| A01 | ![A01](screenshots/api/A01-swagger-overview.jpg) | Swagger UI: all groups and operations (tall image) |
| A02 | [auth](screenshots/api/A02-auth.jpg) | Auth group, login operation expanded |
| A03 | [users](screenshots/api/A03-users.jpg) | Users |
| A04 | [admin areas](screenshots/api/A04-admin-areas.jpg) | Admin areas |
| A05 | [campaigns](screenshots/api/A05-campaigns.jpg) | Campaigns (projects) |
| A06 | [teams](screenshots/api/A06-teams.jpg) | Teams |
| A07 | [visit points](screenshots/api/A07-visit-points.jpg) | Visit points: parameters, response example, 422 |
| A08 | [forms](screenshots/api/A08-forms.jpg) | Forms |
| A09 | [sync](screenshots/api/A09-sync.jpg) | Sync |
| A10 | [tracking](screenshots/api/A10-tracking.jpg) | Tracking (collector day, consent, privacy) |
| A11 | [flags](screenshots/api/A11-flags.jpg) | Flags, messages, back-checks, risk |
| A12 | [routing](screenshots/api/A12-routing.jpg) | Routing, map style |
| A13 | [live](screenshots/api/A13-live.jpg) | Live (heartbeat, team live, reassign) |
| A14 | [dashboard](screenshots/api/A14-dashboard.jpg) | Analytics and map layers |
| A15 | [exports](screenshots/api/A15-exports.jpg) | Exports |
| A16 | [devices](screenshots/api/A16-devices.jpg) | Devices |
| A17 | [audit](screenshots/api/A17-audit.jpg) | Audit log |
| A18 | [integrations](screenshots/api/A18-integrations.jpg) | Integrations |
| A19 | [work areas](screenshots/api/A19-work-areas.jpg) | Work areas and assignments |
| A20 | [form data](screenshots/api/A20-form-data.jpg) | Form data, KPIs, tokens, feeds |
| A21 | [system](screenshots/api/A21-system.jpg) | Health and version |
| A90 | [schemas](screenshots/api/A90-schemas.jpg) | Schemas list |
| A91 | ![A91](screenshots/api/A91-redoc.jpg) | ReDoc view (request/response samples) |

Each group screenshot shows the endpoint list with the first operation expanded (parameters, request body schema, response examples and codes). For the other operations the same information is in `reference/api_reference.md`. A Postman collection does not exist; import `reference/openapi.yaml` into Postman or Insomnia to get one.

## 3. Conventions (apply to every endpoint) [V]

| Topic | Rule |
|---|---|
| Base URL | `https://<host>/api/v1` (staging: `https://51-21-118-177.sslip.io/api/v1`). Health/version at `/health`, `/version`. |
| Format | JSON (UTF-8) unless stated (file uploads are `multipart/form-data`; downloads return files). |
| Request compression | Bodies may be sent with `Content-Encoding: gzip` (phones do): max 25 MB compressed, 60 MB inflated; invalid gzip → 400. |
| Authentication | `Authorization: Bearer <access_token>` (JWT HS256, 15 min). Refresh with `POST /auth/refresh {refresh_token}` → new pair (old refresh token revoked; reuse of a revoked one is refused). `/feeds/*` use a **data token** (`rgh_…`) instead: `?token=`, `Authorization: Bearer rgh_…`, or Basic auth with the token as password. |
| Public endpoints | `POST /auth/login`, `/auth/refresh`, `/auth/logout`, `POST /devices/status`, `GET /map/style.json`, `/health`, `/version`, the docs pages. |
| Roles | 401 "Not authenticated" without/with a bad token; 403 "Not allowed for your role" when the role is not allowed (checked before body validation). Role per operation: `api_inventory.csv`. |
| Scope | Inside the allowed role, results are limited to the organisation and, below admin, to the caller's areas/teams (`services/scope.py`). Objects outside scope return **404** (not 403), so their existence is not revealed. |
| Errors | `{"detail": "message"}`; validation errors (422) list each field: `{"detail":[{"type","loc","msg","input","ctx"}]}`. |
| Status codes used | 200, 201 (created), 204 (no content), 400 (bad gzip), 401, 403, 404, 409 (conflict, e.g. username taken, duplicate point ID, closed flag), 413 (too large), 415 (wrong image type), 422 (validation), 423 (blocked phone at login: "This phone has been blocked. Contact your supervisor." / "This device has been blocked."), 429 (too many failed logins). |
| Pagination | List endpoints with large results take `limit` (and `offset`) — e.g. `/visit-points` limit 1–5,000 (default 500), `/form-data/{id}/submissions` limit 1–500 (default 50) — and return `{"total", "items"}`. |
| Idempotency | Sync uses client-generated UUIDs; re-sending the same record is accepted and not duplicated. |
| Dates/times | ISO 8601; times stored in UTC; "local date" fields use the project's time zone (default Africa/Lagos). |
| CORS | All origins allowed, no credentials (`RAGOH_CORS_ORIGINS`, default `["*"]`). |
| Audit | Sign-ins, failed sign-ins, views of someone's route, exports, blocks, user/project/form/integration changes, token creation/revocation are written to `audit_logs`. |

## 4. Modules — purpose, endpoints, database operations, screens

The table gives, for every group, what it does, the tables it reads (R) or writes (W), and the screens that use it. Field-level details: `reference/api_reference.md`.

| Module | Endpoints | Database operations | Screens (Document 03) |
|---|---|---|---|
| **Authentication** | `POST /auth/login`, `/auth/refresh`, `/auth/logout`, `GET /auth/me` | R users, devices; W refresh_tokens, users.last_login_at, devices, audit_logs | A1, B1 |
| **User management** | `GET/POST /users`, `GET/PATCH /users/{id}`, `POST /users/{id}/reset-password` | W users, user_area_access, team_members, refresh_tokens (revoked on reset), audit_logs | A15 |
| **Projects** | `GET/POST /campaigns`, `PATCH /campaigns/{id}`, `GET/PUT /campaigns/{id}/config`, `GET /campaigns/config/defaults` | W campaigns (config JSONB), audit_logs | A14, A13 |
| **Geographic areas** | `GET/POST /admin-areas`, `POST /admin-areas/import`, `GET /map/areas.geojson` | W admin_areas (path, geom) | A18, A2, A7 |
| **Teams** | `GET/POST /teams`, `GET/PATCH /teams/{id}`, `POST /teams/{id}/members`, `DELETE /teams/{id}/members/{user_id}` | W teams, team_members | A16 |
| **Visit points & assignments** | `GET/POST /visit-points`, `GET/PATCH /visit-points/{id}`, `POST /visit-points/delete`, `/visit-points/import`, `GET /visit-points/template.xlsx`, `GET /me/assignments`, `GET /map/points.geojson`, `POST /assignments/bulk|unassign|reassign`, `GET /assignments/overview`, `GET /team/assignments` | W visit_points (soft delete), assignments, notifications, audit_logs | A5, A18, B3, B4, B19, B20 |
| **Work areas** | `GET/POST /work-areas`, `POST /work-areas/import`, `PATCH/DELETE /work-areas/{id}`, `POST /work-areas/{id}/assign-points` | W work_areas, assignments | A5, B21 |
| **Forms** | `GET /forms`, `GET /forms/all`, `POST /forms/check`, `POST /forms`, `GET /forms/versions/{id}`, `GET /forms/versions/{id}/xlsform`, `PATCH /forms/{id}` | W forms, form_versions (schema JSONB, original xlsx) | A17, B5 |
| **Synchronisation & data collection** | `GET /sync/pull`, `POST /sync/push`, `POST /submissions/{id}/media` | W shifts, submissions, gps_points (partitioned, ON CONFLICT DO NOTHING), device_events, assignments, messages, flag_actions, devices; then background: stops, collector_day_summaries, flags, notifications; media file on disk + submission_media | B2–B11 |
| **Tracking / GPS** | `GET /collectors/{id}/day`, `POST /collectors/{id}/day/recompute`, `POST /me/consent`, `GET /me/privacy` | R gps_points, stops, summaries, submissions, routes_planned; W audit_logs (view), consents | A3, B18, B1 |
| **Live supervision** | `POST /heartbeat`, `GET /team/live`, `POST /devices/push-token`, `GET /me/relay-key` | W heartbeats, work_area_presence, devices, users.relay_key, notifications | A2, B12, B13 |
| **Routing** | `GET /routes/to`, `GET /routes/between`, `POST /routes/day-plan`, `GET /map/style.json` | W routes_planned; calls OSRM/VROOM | B3, B4, B16 |
| **Data validation & review (flags)** | `GET /flags`, `GET /flags/{id}`, `POST /flags/{id}/actions`, `GET /backchecks`, `GET /risk`, `GET/POST /messages`, `POST /messages/{id}/read` | W flags (status), flag_actions, messages, backchecks, assignments (back-check), notifications, audit_logs | A8, B7, B14, B17 |
| **Reporting** | `GET /analytics/team`, `/analytics/coverage`, `/analytics/device-usage`, `GET /exports/{kind}`, `/form-data/*`, `/kpis*` | R many; W audit_logs (exports), kpis | A4, A6, A7, A9, A10 |
| **BI feeds & tokens** | `GET/POST /api-tokens`, `DELETE /api-tokens/{id}`, `GET /feeds/forms`, `/feeds/forms/{id}.csv|.json`, `/feeds/kpis.csv|.json` | W api_tokens (hash, last_used_at), audit_logs | A6 (Connect) |
| **Devices** | `GET /devices`, `POST /devices/{id}/block|unblock`, `POST /devices/status` | W devices, refresh_tokens (revoked), audit_logs | A10, B1 |
| **System administration** | `GET /audit-logs`, `GET /integrations`, `POST /integrations/{name}/run`, `GET /integrations/dhis2/preview`, `GET /health`, `GET /version` | R audit_logs; W integration_states | A11, A13 |
| **File management** | Uploads: forms (.xlsx ≤ 5 MB), points (CSV/XLSX/GeoJSON ≤ 20 MB, ≤ 50,000 rows), boundaries (GeoJSON), work areas (zip/GeoJSON/KML/KMZ), photos (JPEG/PNG/WebP ≤ 5 MB). Downloads: exports, form data export, original XLSForm, Excel template, feeds. **There is no endpoint to download photos** (they are only on the server disk). | | |

## 5. Worked examples (captured from the local demo system, 15 Dec 2026) [V]

Tokens are shortened with "…"; IDs are demo IDs.

**Sign in**
```http
POST /api/v1/auth/login
Content-Type: application/json

{"username": "sup1", "password": "********"}
```
```json
200 OK
{
  "access_token": "eyJhbGciOiJI…", "refresh_token": "yoPowlpKXfeg…", "token_type": "bearer", "expires_in": 900,
  "user": {"id": "03a71dcf-7a06-4e48-ad8a-62f6604072e2", "username": "sup1", "full_name": "Supervisor One (AMAC)",
           "phone": null, "email": null, "role": "supervisor", "status": "active", "language": "en",
           "last_login_at": "2026-12-15T07:49:28.573390Z", "area_ids": [], "team_ids": []}
}
```
Error: `401 {"detail":"Wrong username or password"}` · after 5 failures in 15 min: `429 {"detail":"Too many failed attempts. Try again later."}`

**List visit points (scoped)**
```http
GET /api/v1/visit-points?limit=1
Authorization: Bearer eyJ…
```
```json
200 OK
{"total": 62, "items": [{"id": "704eba28-a0fc-4334-9942-763b39f35a1b", "campaign_id": "7163db49-feea-4849-bc62-a4dd6e5ad5d2",
  "external_id": "NG-FC-AMAC-HH-001", "name": "Household 1 (Team AMAC)", "type": "household",
  "admin_area_id": "40e0d28d-7b67-469e-998e-4723fc48c6a4", "lat": 9.021501, "lon": 7.49476, "geofence_m": 50,
  "priority": 0, "window_start": null, "window_end": null, "attributes": {"demo": true}}]}
```
(The supervisor sees 62 of the 122 demo points — their team's area.)

**Validation error (admin creating a point with bad values)**
```json
422 Unprocessable Entity
{"detail": [
  {"type": "string_too_short", "loc": ["body","name"], "msg": "String should have at least 1 character", "input": "", "ctx": {"min_length": 1}},
  {"type": "less_than_equal", "loc": ["body","lat"], "msg": "Input should be less than or equal to 90", "input": 95, "ctx": {"le": 90.0}}]}
```

**Role not allowed (supervisor creating a point)** → `403 {"detail":"Not allowed for your role"}` · **No token** → `401 {"detail":"Not authenticated"}`

**Sync push (collector phone)**
```http
POST /api/v1/sync/push
Authorization: Bearer eyJ…
Content-Type: application/json   (phones also send Content-Encoding: gzip)

{"device": {"id": "11111111-1111-4111-8111-111111111111", "model": "Example phone", "android_version": "13", "app_version": "0.8.0"},
 "device_time": "2026-12-15T08:00:00Z",
 "device_events": [{"id": "22222222-2222-4222-8222-222222222222", "type": "tracking_started", "occurred_at": "2026-12-15T08:00:00Z", "details": {}}]}
```
```json
200 OK
{"server_time": "2026-12-15T07:49:34.794580Z",
 "accepted": {"shifts": [], "submissions": [], "assignment_updates": [], "gps_points": [],
              "device_events": ["22222222-2222-4222-8222-222222222222"], "messages": [], "flag_replies": [], "relays": []},
 "rejected": []}
```
Rejected records come back as `{"kind", "id", "error"}` items; the phone keeps them for retry or shows the reason. More than 2,000 records in one push → 413.

**Team live view** → `GET /api/v1/team/live` returns `{server_time, local_date, teams:[{id,name,collectors,on_shift,offline,assigned,done,open_flags}], collectors:[{id, username, full_name, team_name, status, last_seen_at, lat, lon, accuracy_m, battery_pct, on_shift, pending_sync, at_point_name, …}]}`.

**Version** → `GET /version` → `{"version": "0.1.0", "git_sha": "<commit>", "env": "staging"}`.

**BI feed with a data token**
```bash
curl "https://<host>/api/v1/feeds/forms/<form_id>.csv?labels=true&token=rgh_…"
curl -u "any:rgh_…" "https://<host>/api/v1/feeds/kpis.json?campaign_id=<id>"
```

## 6. Endpoints consumed by RAGOH (outgoing) [V]

| Service | Endpoint | Called from |
|---|---|---|
| Expo push | `POST https://exp.host/--/api/v2/push/send` (configurable `RAGOH_EXPO_PUSH_URL`) | `services/push.py` |
| OSRM | `GET http://osrm:5000/route/v1/foot/…` (VROOM also calls OSRM for its distance matrix) | `services/routing.py` |
| VROOM | `POST http://vroom:3000/` | `services/routing.py` |
| Elasticsearch | `PUT /_index_template/<prefix>-*`, `POST /_bulk`, `POST /<index>/_delete_by_query` | `integrations/elasticsearch.py` |
| DHIS2 | `POST /api/dataValueSets?importStrategy=CREATE_AND_UPDATE` (dry run option) | `integrations/dhis2.py` |
| DIGIT HCM | `POST /user/oauth/token` (egov-user), configurable event endpoint (e.g. `/ragoh-adapter/v1/events/_create`) | `integrations/digit.py` |
| Sentry | DSN endpoint (optional) | `main.py` |
| Phones → OpenStreetMap tiles / self-hosted tiles | `https://tile.openstreetmap.org/{z}/{x}/{y}.png`, `https://<host>/tiles/…` | apps |

Details and failure handling: Document 11.
