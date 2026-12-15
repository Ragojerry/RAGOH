# 12 — Testing and quality assurance

> Evidence labels: **[V]** verified — tests **actually run on 15 Dec 2026** in this handover session against the code at `b0e7ce4` · **[I]** inferred · **[C]** needs confirmation.

## 1. Test results (run 15 Dec 2026) [V]

| Suite | Command | Result |
|---|---|---|
| Backend (pytest, real PostgreSQL 16 + PostGIS 3.4) | `cd backend && RAGOH_TEST_DATABASE_URL=… uv run pytest` | **166 passed**, 0 failed |
| Backend lint/format/types | `uv run ruff format --check . && uv run ruff check . && uv run mypy app` | clean (run during the last feature PRs; CI enforces) |
| Web dashboard (Vitest + Testing Library) | `pnpm --filter @ragoh/web test` | **12 passed** |
| Mobile (Vitest, pure logic) | `pnpm --filter @ragoh/mobile test` | **11 passed** |
| Form engine | `pnpm --filter @ragoh/form-engine test` | **20 passed** |
| Sync core | `pnpm --filter @ragoh/sync-core test` | **21 passed** |
| Routing package | `pnpm --filter @ragoh/routing test` | **4 passed** |
| **Total** | | **234 tests, all passed** |

Backend line coverage: see §3 (measured with pytest-cov in this session).

CI (`.github/workflows/ci.yml`, `mobile.yml`) runs the same suites on every pull request plus: migration drift check (models vs migrations), API Docker build, existence check of third-party images, Terraform fmt/validate, TypeScript typechecks, translation-strings check, Android JS bundle, APK build.

## 2. Test inventory [V]

### Backend (`backend/tests/`, 15 files, ~161 test functions → 166 cases with parametrisation)
| File | Tests | Covers |
|---|---|---|
| `test_auth.py` | 8 | Login, refresh rotation and reuse detection, logout, disabled users, limiter |
| `test_scope.py` | 10 | Role and geographic scope: nobody sees outside their scope |
| `test_visit_points.py` | 9 | Point import (CSV/XLSX/GeoJSON), validation, country box, updates |
| `test_point_edit.py` | 5 | Add/edit/move/remove single points, roles, Excel template round-trip |
| `test_admin.py` | 9 | Users, teams, projects, forms and imports from the admin screens |
| `test_sync.py` | 11 | Pull snapshot, push idempotency, rejects, photos, relays |
| `test_tracking.py` | 18 | Stop detection on synthetic tracks (jitter, gaps, slow walking), summaries, partitions |
| `test_routing.py` | 13 | OSRM/VROOM calls (fake servers), fallbacks, day plans |
| `test_flags.py` | 16 | Rules R1–R15, S1, S2 end to end, risk score, follow-up actions |
| `test_live.py` | 16 | Heartbeats, team live view, reassignment, push notifications, alerts |
| `test_dashboard.py` | 10 | Boundaries, map points, team analytics, coverage, exports (CSV/XLSX/GeoJSON) |
| `test_hardening.py` | 10 | Privacy notice/consent, lost-phone block/wipe, audit viewer, retention, gzip |
| `test_integrations.py` | 12 | Elasticsearch, DHIS2, DIGIT connectors against fake servers |
| `test_work_areas.py` | 8 | Work areas draw/upload (shapefile/KML/GeoJSON), assignment, sync, alerts, R11 |
| `test_form_data.py` | 7 | Form data summary, scope, filters, exports, KPIs, data tokens/feeds, log redaction |

### TypeScript
| File | Covers |
|---|---|
| `packages/form-engine/test/engine.test.ts`, `expr.test.ts` (+ fixture forms) | XLSForm logic: relevance, constraints, calculations, XPath functions |
| `packages/sync-core/test/sync.test.ts`, `relay.test.ts` | Outbox batching/retry; relay sealing |
| `packages/routing/test/routing.test.ts` | Offline ordering |
| `apps/mobile/test/geo.test.ts`, `areaGeo.test.ts`, `i18n.test.ts` | Distances, work-area point-in-polygon/hysteresis, translations fallback |
| `apps/web/test/web.test.tsx` | Dashboard components and helpers (lasso point-in-ring, etc.) |

### Other quality checks
| Type | Status |
|---|---|
| API tests | Yes — all backend tests call the HTTP API through FastAPI's TestClient |
| Database tests | Yes — tests run on real PostGIS; migration drift check in CI |
| Spatial validation tests | Yes — tracking, flags, work areas, imports (see above) |
| Frontend UI tests (end-to-end) | **No** automated browser tests; screenshots in this handover were taken with Playwright but are not assertions |
| Mobile UI tests on devices | **No** (Maestro planned, not implemented) |
| Performance tests | Load tool `app/perftest.py` (1,000 collectors; results in `docs/MEASUREMENTS.md`, 27 Nov 2026) — not re-run for this handover |
| Security tests | No dedicated security testing; scope and auth covered by unit/API tests (Document 10) |
| User acceptance testing | **Not documented**; pilot field test on real phones not done per `docs/PROGRESS.md` [C] |

## 3. Coverage
Measured with `pytest --cov=app` on 15 Dec 2026 (pytest-cov added to the local environment only, not to the project):

**Total backend line coverage: 88 %** (7,012 statements, 815 not executed; 166 tests passed in the coverage run).

Lowest-covered modules:

| Module | Coverage | Why |
|---|---|---|
| `app/seed.py` | 0 % | Run at container start, not by tests (tests build their own data) |
| `app/perftest.py` | 0 % | Load-test tool |
| `app/integrations/__main__.py` | 0 % | Cron entry point (the connectors themselves are tested) |
| `app/db/session.py` | 57 % | Production session factory paths |
| `app/services/rate_limit.py` | 67 % | Redis branch (tests use the in-memory limiter) |
| `app/services/geo.py` | 74 % | Polygon repair branches |
| `app/api/v1/areas.py` | 76 % | Area creation edge cases |
| `app/simulator.py` | 77 % | Demo scenarios |
| `app/services/forms.py` | 78 % | Rare XLSForm errors |
| `app/api/v1/form_data.py`, `services/form_data.py`, `services/work_areas.py` | 82–83 % | Error paths, file formats |

All other modules are at 85 % or above.

TypeScript coverage was not measured (no coverage tool configured).

## 4. Known issues, gaps and untested areas

| # | Item | Source | Status |
|---|---|---|---|
| K1 | Route replay map (web) rendered the track as a filled blue shape in the headless screenshot (W07) | Seen 15 Dec 2026 | **[C]** may be a software-rendering artefact; check in a normal browser |
| K2 | Replay stop list showed duplicate stops and "Time at points 23 min of 16 min stopped" for a demo day (W07) | Seen 15 Dec 2026 on demo data | **[C]** may come from overlapping demo/simulated data; verify with real data |
| K3 | Photos are stored on the server disk only, not backed up; no download endpoint | Code | Open (Document 10 S1) |
| K4 | Photos inside repeat groups are not uploaded (top-level photo fields only) | `docs/PROGRESS.md` | Open |
| K5 | Barcode questions are typed by hand (no camera scanning) | PROGRESS | Open |
| K6 | Background tracking, heartbeats, QR hand-over and battery use not field-tested on low-end phones (Tecno/Infinix/itel); tracking does not restart after a phone reboot until the app is opened | PROGRESS | Open |
| K7 | Push notifications need the Firebase/Expo set-up (owner action) | PROGRESS | **[C]** whether done |
| K8 | Release signing key for the APK | PROGRESS | **[C]** whether done |
| K9 | Routing-data workflow (OSRM + offline map) "has not run yet" in PROGRESS; the image fix (#14) suggests it was run later | PROGRESS / history | **[C]** check `/api/v1/map/style.json` on staging |
| K10 | Demo FCT boundaries are approximate rectangles; no wards | Seed | Open |
| K11 | Hausa, Yoruba, Igbo, Pidgin translations incomplete; privacy notice English only | PROGRESS | Open |
| K12 | Dashboard light mode only | PROGRESS | Open |
| K13 | DIGIT HCM receiving endpoint not agreed with the HCM team | PROGRESS | Open |
| K14 | `docs/ARCHITECTURE.md` describes the original plan (Celery, ECS, CloudFront, Nearby Connections) — out of date | This review | Use Document 01 |
| K15 | `/docs` page needs internet access to cdn.jsdelivr.net | This review | Open |
| K16 | No automated end-to-end tests for the web dashboard or the phone UI | This review | Open |

## 5. How to run the tests
```bash
docker compose up -d db                       # or a local PostgreSQL 16 + PostGIS with user/db ragoh/ragoh_test
cd backend && uv sync
RAGOH_TEST_DATABASE_URL=postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh_test uv run pytest
uv run ruff format --check . && uv run ruff check . && uv run mypy app
cd .. && pnpm install --frozen-lockfile
pnpm --filter @ragoh/web test && pnpm --filter @ragoh/web typecheck
pnpm --filter @ragoh/form-engine --filter @ragoh/sync-core --filter @ragoh/routing --filter @ragoh/mobile test
```

## 6. Regression checklist for a future restoration
Tick each after restoring (staging or a new server). Use demo or test accounts only.

| # | Check | Expected |
|---|---|---|
| 1 | All automated suites (§5) | All pass |
| 2 | `GET /health`, `/version` | `{"status":"ok"}`, correct git sha |
| 3 | Dashboard sign-in as admin; wrong password | Live map; "Wrong username or password" |
| 4 | Collector signs in on the web | Turned away (W03) |
| 5 | Admin → Projects: create project, change a setting, reset | Saved; audit entry |
| 6 | Import boundaries (GeoJSON) and points (Excel template) | Areas tree and points on the map in the right area |
| 7 | Create a supervisor and two collectors, a team | Listed; manager sees only their area |
| 8 | Upload and publish an XLSForm (seed forms in `app/seed_forms.py`) | Questions preview; version listed |
| 9 | Assign points (click, lasso), draw a work area, upload a zipped shapefile | Points coloured per collector; area saved |
| 10 | Install the APK, sign in, create PIN, accept privacy notice | Home screen with today's visits |
| 11 | Start shift, walk outside/inside the work area | Tracking status updates; enter/leave notifications |
| 12 | Fill a survey with a photo at a point; mark another point Not found | Submission syncs; photo stored; status updated |
| 13 | Turn off network, fill a survey, hand data to supervisor by QR, supervisor syncs | Submission arrives once |
| 14 | Live map and route replay on the web | Position and track correct; replay audited |
| 15 | Flags appear (e.g. survey far from the point); act on a flag (ask to explain, resolve) | Collector sees the question; history recorded; push received (if configured) |
| 16 | Exports (surveys XLSX, tracks GeoJSON) and Form data download | Files open; audit entries |
| 17 | KPI with target; data token; CSV feed in Excel | Values match; token revocation stops the feed |
| 18 | Phones → block + erase a test phone | Phone signed out and erased at next contact |
| 19 | Routing: `/api/v1/map/style.json` and a walking route on the phone | Style returned; route follows roads (`source: osrm`) |
| 20 | Nightly backup next morning; test restore into a scratch database | Dump in S3; `restore.sh` on a copy succeeds |
| 21 | Integrations (only if used): Run now | Status ok, no errors |
