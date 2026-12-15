# 09 — Installation, configuration and deployment guide

> For a developer who has never seen the project: from a clean computer to a running RAGOH, then to a deployed server and an Android APK.
> Evidence labels: **[V]** verified (commands taken from the CI workflows, which run them on every change; the local steps were run while preparing this handover on 15 Dec 2026) · **[I]** inferred · **[C]** needs confirmation.

## 1. Tools and versions [V]

| Tool | Version | Used for |
|---|---|---|
| Git | any recent | source |
| Python | **3.12** (image `python:3.12-slim`; `requires-python >= 3.12`) | API |
| uv | 0.5+ (CI uses `astral-sh/setup-uv@v5`) | Python dependencies (`backend/uv.lock`) |
| Node.js | **22** | web, mobile, packages |
| pnpm | **9.15.0** (`packageManager` in `package.json`) | TypeScript workspace (`pnpm-lock.yaml`) |
| Docker + Compose v2 | Docker 24+, Compose 2.32 on the server | database for tests, server stack |
| PostgreSQL + PostGIS | 16 + 3.4 (`postgis/postgis:16-3.4`) | database |
| Redis | 7 (optional locally) | login limiter (falls back to memory) |
| Terraform | **1.10.5** | infrastructure (run by GitHub Actions) |
| Java + Android SDK | JDK 17, Gradle (via Expo prebuild) | APK build (normally only in GitHub Actions) |
| AWS CLI v2 | — | operations (CloudShell has it) |

Frameworks: FastAPI 0.165, SQLAlchemy 2.0, Alembic, React 19.3, Vite 8, Expo SDK 58 / React Native 0.88. Exact versions: `reference/dependencies.csv`.

## 2. Configuration

### Server environment variables (`RAGOH_*`) [V]
Full list with defaults and comments: `reference/configuration.csv`. The important ones:

| Variable | Default | Production value / source |
|---|---|---|
| `RAGOH_ENV` | local | `staging` |
| `RAGOH_DATABASE_URL` | `postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh` | built from `DB_PASSWORD` (SSM) |
| `RAGOH_REDIS_URL` | `redis://localhost:6379/0` | `redis://redis:6379/0` |
| `RAGOH_JWT_SECRET` | a placeholder (≥ 32 chars) | SSM `JWT_SECRET` (64 chars) — **must be set**; the code does not refuse to start with the placeholder |
| `RAGOH_ACCESS_TOKEN_MINUTES` / `RAGOH_REFRESH_TOKEN_DAYS` | 15 / 30 | defaults |
| `RAGOH_LOGIN_MAX_ATTEMPTS` / `RAGOH_LOGIN_WINDOW_SECONDS` | 5 / 900 | defaults |
| `RAGOH_CORS_ORIGINS` | `["*"]` | default |
| `RAGOH_MEDIA_DIR` | `/tmp/ragoh-media` | `/data/media` (host `/opt/ragoh/data/media`) |
| `RAGOH_OSRM_URL`, `RAGOH_VROOM_URL` | unset (straight-line fallback) | `http://osrm:5000`, `http://vroom:3000` |
| `RAGOH_TILES_DIR`, `RAGOH_TILESET` | `/data/tiles`, `fct` | same |
| `RAGOH_EXPO_PUSH_URL`, `RAGOH_EXPO_ACCESS_TOKEN`, `RAGOH_PUSH_ENABLED` | Expo URL, unset, true | defaults |
| `RAGOH_LOG_JSON`, `RAGOH_SENTRY_DSN` | false, unset | true, SSM `SENTRY_DSN` (optional) |
| `RAGOH_ES_API_KEY`, `RAGOH_DHIS2_PASSWORD`, `RAGOH_DIGIT_PASSWORD`, `RAGOH_WEBHOOK_SECRET`, `RAGOH_DIGIT_CLIENT_AUTH` | unset | SSM (optional, only for integrations) |
| `RAGOH_ADMIN_PASSWORD`, `RAGOH_DEMO_PASSWORD` | — | SSM; read by the seed (first creation only) |
| `RAGOH_SEED_DEMO`, `RAGOH_RUN_MIGRATIONS` | false, true | `true` on staging (demo data!), true |
| `RAGOH_MAX_IMPORT_ROWS`, `RAGOH_MAX_MEDIA_BYTES`, `RAGOH_MAX_PUSH_RECORDS`, `RAGOH_COUNTRY_BBOX`, `RAGOH_ROUTING_TIMEOUT_S` | 50,000 · 5 MB · 2,000 · Nigeria box · 10 s | defaults |

Per-project settings (geofences, rules, tracking…) are **not** environment variables: they live in `campaigns.config` and are edited in **Admin → Projects → Settings**; defaults in `backend/app/core/defaults.py` (`reference/campaign_config_defaults.csv`).

### Build-time variables (mobile, GitHub repository variables) [V]
| Name | Use |
|---|---|
| `RAGOH_API_URL` (var) | Default server address compiled into the APK (`EXPO_PUBLIC_API_URL`); users can change it in the app |
| `EXPO_PROJECT_ID` (var) | Expo project for push notifications |
| `GOOGLE_SERVICES_JSON_B64` (secret) | Firebase `google-services.json`, needed for push notifications on Android; without it, alerts are in-app only [C whether set] |
| `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (secrets) | Release signing; without them the APK is debug-signed |

### Deployment variables (GitHub repository variables) [V]
`AWS_ROLE_ARN`, `AWS_REGION`, `TF_STATE_BUCKET`. Sanitised templates of every configuration file: `config-templates/`.

## 3. Local development environment (step by step)

```bash
# 1. Get the code
git clone https://github.com/Ragojerry/RAGOH.git && cd RAGOH

# 2. Database (and Redis) for development and tests
docker compose up -d db redis          # root docker-compose.yml
#    without Docker: install postgresql-16-postgis-3, then
#    createuser -s ragoh; psql -c "ALTER USER ragoh PASSWORD 'ragoh'"; createdb -O ragoh ragoh_test; createdb -O ragoh ragoh

# 3. Backend
cd backend
uv sync                                 # creates .venv from uv.lock
export RAGOH_DATABASE_URL=postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh
uv run alembic upgrade head             # create the schema
RAGOH_ADMIN_PASSWORD='choose-one' RAGOH_DEMO_PASSWORD='choose-another' uv run python -m app.seed --demo
uv run uvicorn app.main:app --reload --port 8000
#    → http://localhost:8000/docs (needs internet for the docs page assets), http://localhost:8000/health

# 4. Web dashboard (new terminal, repo root)
pnpm install --frozen-lockfile
pnpm --filter @ragoh/web dev            # Vite on http://localhost:5173, proxies /api to :8000
#    sign in as admin / the password chosen above

# 5. Mobile app (optional; needs an Android device or emulator)
pnpm --filter @ragoh/mobile start       # Expo; a development build is required for background location and MapLibre
```

### Tests
```bash
cd backend
export RAGOH_TEST_DATABASE_URL=postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh_test
uv run pytest                 # 166 tests (all passed on 15 Dec 2026)
uv run ruff format --check . && uv run ruff check . && uv run mypy app
cd .. && pnpm --filter @ragoh/web test && pnpm --filter @ragoh/web typecheck
pnpm --filter @ragoh/form-engine --filter @ragoh/sync-core --filter @ragoh/routing --filter @ragoh/mobile test
pnpm --filter @ragoh/form-engine --filter @ragoh/sync-core --filter @ragoh/routing --filter @ragoh/mobile typecheck
```

### Build commands
| Part | Command | Output |
|---|---|---|
| API image | `docker build --build-arg GIT_SHA=$(git rev-parse --short=12 HEAD) -t ragoh-api backend` | Docker image (runs migrations + seed, then uvicorn) |
| Web | `pnpm --filter @ragoh/web build` | `apps/web/dist/` (static files) |
| Android JS bundle check | `cd apps/mobile && npx expo export --platform android --output-dir /tmp/export` | bundle (CI check) |
| Android APK | GitHub Actions **Mobile** workflow (`expo prebuild` + `./gradlew assembleRelease`, JDK 17) | `ragoh-<sha>.apk`, release `android-test` |
| Routing/map data | GitHub Actions **Routing data** workflow | `osrm/`, `tiles/` in the routing bucket |

## 4. Production (staging) deployment
The only supported deployment path is GitHub Actions (CLAUDE.md: never push to `main` directly, no AWS keys).

1. Open a pull request → **CI** runs (backend lint/types/tests + migration check, web types/tests/build, API image build, check that third-party images exist, Terraform fmt/validate). Mobile changes also run the **Mobile** workflow.
2. Merge to `main` → **Deploy** workflow (`.github/workflows/deploy.yml`):
   1. CI again; 2. OIDC sign-in to AWS (`AWS_ROLE_ARN`); 3. `terraform apply` in `infra/terraform/envs/staging` (state in `TF_STATE_BUCKET`); 4. build and push `ragoh-api:<sha12>` to ECR; 5. build the dashboard into `deploy/staging/web`; 6. upload `deploy/staging/` to the deploy bucket; 7. SSM `send-command` to the server: sync the bundle to `/opt/ragoh`, run `deploy.sh <image> <host> <region> <backup bucket> <routing bucket>` — writes `.env` from SSM, logs in to ECR, syncs routing data if changed, `docker compose pull && up -d`, restarts Caddy if the Caddyfile changed, waits for `/health`, (re)writes the cron files; 8. smoke test over HTTPS (`/health`, `/version`, the dashboard page and its script).
3. Manual re-run: Actions → Deploy → Run workflow.
4. Mobile: merging changes under `apps/mobile/**` or `packages/**` builds a new APK and replaces the `android-test` release asset (`versionCode = 100 + run number`).

Database migrations are applied automatically when the new API container starts. Rolling back = revert the commit and merge (migrations would need `alembic downgrade` by hand if a schema change must be undone).

## 5. Third-party service configuration
| Service | Configure |
|---|---|
| Expo push | Works without a token on the free tier; for Android delivery a Firebase project and `GOOGLE_SERVICES_JSON_B64` secret are needed (MOBILE.md); optional `RAGOH_EXPO_ACCESS_TOKEN` |
| Sentry | Put a DSN in SSM `/ragoh/staging/SENTRY_DSN`, redeploy |
| Elasticsearch / DHIS2 / DIGIT | Dashboard → Integrations → Settings (JSON) + secrets in SSM (Document 11, `docs/INTEGRATIONS.md`) |
| Own domain | Terraform `domain_name` + DNS A record |
| APK signing | Keystore secrets (DEPLOYMENT.md "Signing the Android app") |

## 6. From a clean computer to a working deployment — checklist
1. Accounts: GitHub (repo access), AWS account, (optional) Expo/Firebase.
2. AWS bootstrap stack + 3 repository variables (Document 08 §4).
3. Merge any change to `main` or run **Deploy** → server up in 10–15 min; URL in the run summary.
4. Run **Routing data**, then **Deploy** again.
5. Get the admin password from SSM; sign in; configure project, areas, users, teams, forms, points (Document 04 workflow A).
6. Run **Mobile** (or merge a mobile change) → install the APK from the `android-test` release; set the server address if different.
7. Run the regression checklist (Document 12 §6).
