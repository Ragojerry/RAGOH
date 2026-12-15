# 01 — System overview and architecture

> Part of the RAGOH handover set (`docs/handover/`). Written 15 Dec 2026 from the code at commit `b0e7ce4` (main).
> **Evidence labels:** **[V]** verified in code or by running it · **[I]** inferred from code, not observed running · **[C]** needs confirmation by the owner (not reachable from the repository, e.g. live AWS state).

## 1. What RAGOH is

| Item | Description |
|---|---|
| Name | **RAGOH** — field supervision, survey and route-tracking system [V] |
| Purpose | Help public health campaigns in Nigeria (pilot: FCT Abuja) check that field collectors actually visit the places they are assigned, fill surveys there, and work as planned — and let supervisors follow up quickly when something looks wrong. [V] (`docs/BUILD_PROMPT.md`, `docs/ARCHITECTURE.md`) |
| Problem solved | Paper or plain-survey tools cannot show *where* and *how* field work was done. RAGOH records the collector's route during shifts, detects stops, links surveys to visit points, raises **flags** for suspicious patterns (survey away from the point, too short, fake GPS, tracking gaps…), and gives supervisors a live map, replay and follow-up workflow. [V] |
| Users | **Collectors** (fill surveys, follow routes), **supervisors** (watch their team, follow up flags, spot checks), **managers** (several teams/areas, set-up), **admins** (whole organisation, integrations). Beneficiaries: campaign programme staff and, indirectly, households reached. [V] |
| Scale it was built for | Pilot: 4–5 collectors, 2 supervisors (demo seed). Designed for up to ~1,000 collectors (load-test tool `app/perftest.py`). [V] |
| Status | Pilot/staging only. **No production environment exists.** The staging server holds demo and test data only (confirmed by the owner, 15 Dec 2026). [V]/[C] |

### Core capabilities (all implemented [V])
- Offline-first Android app: sign-in with PIN unlock, shifts, background GPS tracking, assigned points, XLSForm-based surveys with photos, walking routes (online OSRM/VROOM, offline estimate), offline map, messages, work-area enter/leave alerts, device-to-device data hand-over by QR codes, 5 languages.
- Supervisor mode on the same app: team list, live map, collector detail, route replay, flags with actions, spot-check checklist, give/move points, draw work areas, receive data by QR.
- Web dashboard: live map, route replay, team overview, assignments (points + work areas), form data (summary, table, downloads, KPIs, BI feeds), coverage, flags, exports, phones (block/erase), audit log, privacy, integrations, admin (projects & settings, users, teams, forms, areas & points).
- Server: REST API (108 operations), stop detection, 17 abnormal-behaviour rules (R1–R15, S1, S2) and a risk score, push notifications (Expo), retention clean-up, connectors to Elasticsearch/Kibana, DHIS2 and DIGIT HCM, read-only BI feeds.

### Not implemented (planned in the original design, `docs/ARCHITECTURE.md`) [V]
Celery workers (jobs run as API background tasks and from cron instead), ECS/Fargate/RDS/CloudFront "full mode", a production environment, Android Nearby Connections (replaced by QR-code relay), Maestro UI tests, iOS app, `sync_conflicts`/`sync_logs`/`supervision_visits` tables, presigned S3 photo upload (photos go to the server disk). **`docs/ARCHITECTURE.md` is the original proposal and is out of date where it differs from this document.**

## 2. Major modules

| Module | Where | What it does |
|---|---|---|
| Android app (collector + supervisor) | `apps/mobile` | Expo / React Native app, offline SQLite (SQLCipher) store, background tracking, forms, maps, sync |
| Web dashboard | `apps/web` | React single-page app for supervisors, managers and admins |
| API server | `backend/app` | FastAPI app: auth, admin, sync, tracking, flags, analytics, exports, integrations, form data |
| Database | `backend/alembic`, `backend/app/db/models.py` | PostgreSQL 16 + PostGIS 3.4, 35 tables |
| Shared TypeScript packages | `packages/form-engine`, `packages/sync-core`, `packages/routing` | XLSForm rendering/logic, sync outbox/batching, offline route ordering — used by the app (and tests) |
| Routing & maps | `deploy/staging` (osrm, vroom, tiles), `.github/workflows/routing-data.yml` | Walking routes for FCT, day plans, offline vector map tiles |
| Infrastructure | `infra/` | Terraform (one EC2 server + ECR + S3 + SSM + IAM), CloudFormation bootstrap for GitHub OIDC |
| CI/CD | `.github/workflows` | Tests, deploy to staging, Android APK build, routing/map data build |

## 3. Technology stack [V]

| Layer | Technology (versions from lock files / images) |
|---|---|
| Mobile | Expo SDK 58, React Native 0.88.1, React 19.3, Expo Router, expo-sqlite (SQLCipher), expo-location + expo-task-manager (background GPS), expo-notifications, expo-camera, expo-secure-store, MapLibre React Native 11.5, TypeScript |
| Web | React 19.3, React Router 7, MapLibre GL JS 6.20, TanStack Table 8, Vite 8, TypeScript 6, Vitest 5 |
| API | Python 3.12 (Docker image `python:3.12-slim`), FastAPI 0.165, Uvicorn, SQLAlchemy 2.0 + GeoAlchemy2, Alembic, Pydantic 2, pyxform (XLSForm), Shapely, pyproj, pyshp, openpyxl, argon2-cffi, PyJWT, Redis client, httpx, Sentry SDK (optional) |
| Database | PostgreSQL 16 + PostGIS 3.4 (`postgis/postgis:16-3.4`), Redis 7 (login limiter) |
| Routing | OSRM 5.27.1 (foot profile, FCT extract), VROOM 1.14 |
| Maps | OpenStreetMap raster tiles (web), Protomaps PMTiles served by `go-pmtiles` (phones/offline), MapLibre styles |
| Web server | Caddy 2 (automatic HTTPS, Let's Encrypt) |
| Hosting | AWS eu-north-1: EC2 t3.small, EBS gp3 30 GB, Elastic IP, ECR, S3, SSM Parameter Store, IAM; Terraform 1.10.5 |
| CI/CD | GitHub Actions with GitHub OIDC → AWS role `ragoh-github-deploy` |
| Package managers | pnpm (TypeScript workspace), uv (Python) |

Full list with exact versions: `reference/dependencies.csv`.

## 4. Diagrams

### A. High-level system architecture
```mermaid
flowchart LR
  subgraph Field["Field (Android phones, offline-first)"]
    COL["Collector mode"]
    SUP["Supervisor mode"]
    COL -. "QR-code relay (no network)" .-> SUP
  end
  subgraph Office["Office"]
    WEB["Web dashboard<br/>(browser)"]
    BI["BI tools<br/>Power BI · Excel · Sheets"]
  end
  subgraph AWS["AWS eu-north-1 — one EC2 server"]
    CADDY["Caddy (HTTPS)"]
    API["RAGOH API (FastAPI)"]
    DB[("PostgreSQL + PostGIS")]
    ROUTE["OSRM + VROOM"]
    TILES["Map tiles"]
  end
  EXT["External: Expo push · Elasticsearch/Kibana · DHIS2 · DIGIT HCM"]
  COL & SUP -- "HTTPS sync" --> CADDY
  WEB -- HTTPS --> CADDY
  BI -- "HTTPS feeds (data token)" --> CADDY
  CADDY --> API --> DB
  API --> ROUTE
  CADDY --> TILES
  API --> EXT
```
**Explanation.** Everything the users touch goes through one HTTPS entry point (Caddy) on a single server. Phones work offline and sync when they have a connection; supervisors can carry a collector's sealed data by scanning QR codes. The API is the only component that talks to the database and to external services.

### B. Detailed technical architecture
```mermaid
flowchart TB
  subgraph Phone["Android app (apps/mobile)"]
    UI["Screens (expo-router)<br/>src/app/*"]
    REPO["repo.ts / db.ts<br/>SQLCipher SQLite"]
    OUT["Outbox + sync.ts<br/>(packages/sync-core)"]
    TRK["tracking.ts<br/>background location task"]
    FE["Form engine<br/>(packages/form-engine)"]
    RT["Offline routing<br/>(packages/routing)"]
    SEC["secure.ts<br/>Android Keystore"]
    UI --> REPO & FE & RT
    TRK --> REPO
    REPO --> OUT
    UI --> SEC
  end
  subgraph Browser["Web dashboard (apps/web)"]
    PAGES["Pages src/pages/*"]
    APIC["lib/api.ts<br/>(token in sessionStorage)"]
    MAPW["MapLibre GL"]
    PAGES --> APIC & MAPW
  end
  subgraph Server["EC2 t3.small · Amazon Linux 2023 · docker compose (/opt/ragoh)"]
    CAD["caddy:2-alpine<br/>:80 :443"]
    API2["api (ECR image)<br/>uvicorn 2 workers"]
    PG[("db: postgis 16-3.4<br/>/opt/ragoh/data/postgres")]
    RED[("redis:7")]
    OSRM["osrm 5.27.1<br/>/opt/ragoh/data/osrm"]
    VR["vroom 1.14"]
    PMT["tiles: go-pmtiles<br/>/opt/ragoh/data/tiles"]
    MEDIA[["/opt/ragoh/data/media<br/>(photos)"]]
    CRON["cron: backup · retention · flags · watch · integrations"]
    CAD -->|/api, /docs, /health| API2
    CAD -->|/tiles/*| PMT
    CAD -->|/ (static)| WEBFILES[["/opt/ragoh/web"]]
    API2 --> PG & RED & OSRM & VR & MEDIA
    VR --> OSRM
    CRON --> API2
    CRON --> PG
  end
  subgraph AWSsvc["AWS managed services"]
    ECR["ECR ragoh-api"]
    S3B["S3 backups / deploy / routing / media(unused)"]
    SSM["SSM Parameter Store /ragoh/staging/*"]
  end
  subgraph Ext["External services"]
    EXPO["Expo push service"]
    ES["Elasticsearch"]
    DH["DHIS2"]
    DG["DIGIT HCM"]
    OSM["tile.openstreetmap.org"]
    CDN["cdn.jsdelivr.net (API docs page)"]
    SENTRY["Sentry (optional)"]
  end
  OUT -->|HTTPS| CAD
  APIC -->|HTTPS| CAD
  MAPW --> OSM
  API2 --> EXPO & ES & DH & DG & SENTRY
  CRON -->|pg_dump| S3B
  API2 -. pulls image .- ECR
  SSM -. secrets at deploy .-> API2
```
**Explanation.** The server runs seven containers from `deploy/staging/docker-compose.yml`. Only Caddy publishes ports (80/443). Persistent data lives in host folders under `/opt/ragoh/data/`. Secrets are read from SSM Parameter Store at deploy time into `/opt/ragoh/.env`. Cron jobs on the host call into the API container (`python -m app.maintenance …`, `python -m app.integrations run`) and back up the database to S3. Photos are written to `/opt/ragoh/data/media` on the server disk (the S3 `media` bucket exists but is **not used**).

### C. Component interaction (a survey visit)
```mermaid
sequenceDiagram
  autonumber
  participant C as Collector app
  participant L as Local DB (SQLCipher)
  participant A as API
  participant D as PostgreSQL/PostGIS
  participant S as Supervisor (app or web)
  C->>A: POST /auth/login (first time, online)
  A-->>C: access token (15 min) + refresh token (30 d)
  C->>A: GET /sync/pull
  A-->>C: user, projects, forms, assignments, work areas, team data
  C->>L: store snapshot; start shift; record GPS points
  C->>L: fill form (draft autosaved) → submission + outbox records
  C->>A: POST /sync/push (gzip; shifts, submissions, GPS, events…) — idempotent by client UUID
  A->>D: upsert; recompute stops + day summary; run flag rules
  A-->>S: push notification for high flags (Expo)
  C->>A: POST /submissions/{id}/media (photos)
  S->>A: GET /flags, /collectors/{id}/day …; POST /flags/{id}/actions
  A->>D: record action + audit log
```

### D. Deployment architecture
```mermaid
flowchart LR
  DEV["Pull request"] --> CI["GitHub Actions: CI<br/>(backend tests, web, image build, terraform validate)"]
  CI -->|merge to main| DEP["Deploy workflow"]
  DEP -->|OIDC AssumeRole<br/>ragoh-github-deploy| AWS1["Terraform apply<br/>infra/terraform/envs/staging<br/>state: s3://ragoh-tfstate-…"]
  DEP --> ECR1["docker build + push<br/>ECR ragoh-api:&lt;sha&gt;"]
  DEP --> WEBB["pnpm build apps/web → deploy/staging/web"]
  DEP --> S3D["aws s3 sync deploy/staging → deploy bucket"]
  DEP --> SSMC["SSM send-command → server:<br/>sync bundle, deploy.sh"]
  SSMC --> SRV["Server: .env from SSM, docker compose pull/up,<br/>migrations + seed on API start"]
  DEP --> SMOKE["Smoke test: /health, dashboard served"]
  MOB["Mobile workflow"] --> APK["Android APK → GitHub release 'android-test'"]
  RDW["Routing data workflow (monthly)"] --> S3R["OSRM + PMTiles → routing bucket"]
```

### E. Spatial data flow (collection → reporting)
```mermaid
flowchart LR
  subgraph Collect["Collection (phone)"]
    G["GPS fixes (WGS84)<br/>accuracy, speed, mock flag"]
    F["Form geopoints + submission start/end position"]
    P["Photos"]
  end
  subgraph Validate["Validation"]
    V1["Phone: form constraints/required,<br/>low-accuracy points tagged"]
    V2["Server: lon/lat ranges, country bbox for imports,<br/>polygon checks for work areas"]
  end
  subgraph Store["Storage (PostGIS, SRID 4326)"]
    GP[("gps_points<br/>monthly partitions")]
    SB[("submissions<br/>start/end geom")]
    VP[("visit_points")]
    WA[("work_areas / admin_areas")]
  end
  subgraph Process["Processing"]
    ST["Stop detection → stops"]
    DS["Day summary + risk score"]
    FL["Flag rules R1–R15, S1, S2"]
  end
  subgraph Report["Reporting"]
    R1["Live map · replay · coverage"]
    R2["Form data · KPIs · exports (CSV/XLSX/GeoJSON)"]
    R3["Feeds / Elasticsearch / DHIS2 / DIGIT"]
  end
  G --> V1 --> GP
  F --> V1 --> SB
  P --> MEDIAFS[["server disk"]]
  V2 --> VP & WA
  GP --> ST --> DS --> FL
  VP --> ST
  SB --> FL
  WA --> FL
  ST & DS & FL & SB --> R1 & R2 & R3
```

## 5. Frontend architecture
- **Web** (`apps/web`): Vite-built SPA, React Router routes in `src/App.tsx` (14 top-level pages + `/admin/*` with 5 tabs). Data fetching with a small hook `useData` (`src/lib/hooks.ts`) over `src/lib/api.ts` (fetch wrapper adding the bearer token, refreshing it, and handling downloads/uploads). No global state library; session (tokens + user) in `sessionStorage`. Maps with MapLibre GL (`src/components/MapView.tsx`), charts hand-built in SVG (`src/components/charts.tsx`), tables with TanStack Table (`src/components/Table.tsx`). [V]
- **Mobile** (`apps/mobile`): Expo Router file-based screens in `src/app` (21 screens, see Document 03 Part B). State in an encrypted SQLite database (`src/lib/db.ts`, `repo.ts`) plus small React contexts (`src/lib/session.tsx`). Background location task (`src/lib/tracking.ts`), outbox sync (`src/lib/sync.ts` + `packages/sync-core`), push and heartbeat (`src/lib/live.ts`). [V]

## 6. Backend architecture
- One FastAPI application (`backend/app/main.py`), routers per area in `backend/app/api/v1/*` (prefix `/api/v1`), business logic in `backend/app/services/*`, connectors in `backend/app/integrations/*`, SQLAlchemy models in `backend/app/db/models.py`, migrations in `backend/alembic/versions` (0001–0010). [V]
- Middleware: gzip request bodies (`core/middleware.py`, 25 MB compressed / 60 MB inflated limits), CORS (all origins, no credentials). [V]
- Background work is **not** a separate worker: after a sync push, processing of the affected collector-days (stops → day summary → flag rules → push alerts for new high flags) runs in the API process as a FastAPI background task (`run_processing`, `services/tracking.py`) once the response is sent; scheduled jobs run from host cron (`app/maintenance.py retention|flags|watch`, `app/integrations run`). [V]
- On container start `docker-entrypoint.sh` runs `alembic upgrade head` and the seed (`app/seed.py`, with `--demo` on staging because `RAGOH_SEED_DEMO=true`). [V]

## 7. Database architecture
PostgreSQL 16 with PostGIS 3.4, single database `ragoh`, schema `public`, 35 tables, all geometries in WGS84 (SRID 4326), `gps_points` range-partitioned by month (partitions created by function `ragoh_ensure_gps_partition`). UUID primary keys (created on phones for offline records). Details: Document 07 and `reference/data_dictionary.md`. [V]

## 8. Hosting and infrastructure (summary)
One EC2 `t3.small` (2 vCPU, 2 GB RAM + 2 GB swap) running Amazon Linux 2023 in the default VPC of AWS account `568898409880`, region `eu-north-1`; 30 GB encrypted gp3 root disk; Elastic IP; hostname `<ip-with-dashes>.sslip.io` (currently `51-21-118-177.sslip.io`); security group allows inbound 80/443 only; administration through AWS Systems Manager (no SSH key). Details: Document 08. Values from Terraform [V]; live state [C].

## 9. Third-party services
Expo push service, OpenStreetMap tile servers, jsDelivr CDN (Swagger UI/ReDoc assets for `/docs`), Let's Encrypt (via Caddy), sslip.io (DNS), GitHub (code, Actions, releases, GHCR images), Docker Hub (images), Geofabrik and Protomaps (map/routing data at build time), optional Sentry, optional Elasticsearch/Kibana, DHIS2, DIGIT HCM. Details: Document 11.

## 10. Authentication and authorisation (summary)
Username + password (Argon2) → short-lived JWT access token (HS256, 15 min) + rotating refresh token (30 days, SHA-256 hash stored). Phones add a local PIN unlock and keep tokens in the Android Keystore. Four roles; every query is limited to the caller's organisation and, below admin, to their **scope** (areas they may see and teams they supervise). Failed logins are rate-limited (5 per 15 min per username+IP). BI feeds use separate read-only data tokens. Details: Documents 04 and 10.

## 11. Connectivity and offline behaviour [V]
- First sign-in needs internet; afterwards the app opens with the PIN offline.
- Everything is written to the encrypted local database first (shifts, GPS, drafts, submissions, status changes, messages) and queued in an **outbox**; sync sends batches when online, gzip-compressed, idempotent by client UUID, and retries.
- Offline maps: a downloadable PMTiles area around the collector's points; offline route ordering and straight-line guidance when OSRM is unreachable.
- No network at all: a collector can hand sealed data to a supervisor's phone by QR codes; the supervisor's phone forwards it on its next sync.
- The web dashboard needs a connection.
