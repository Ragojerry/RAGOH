# 11 — Integrations and external dependencies

> Evidence labels: **[V]** verified in code · **[I]** inferred · **[C]** needs confirmation (e.g. whether an optional service is actually configured on staging).
> Setup details for the three data connectors and the BI feeds: `docs/INTEGRATIONS.md` (still accurate). Complete dependency inventory with versions: `reference/dependencies.csv`.

## 1. External services RAGOH depends on

| Service | Provider | Purpose | Method / endpoint | Authentication (no secrets shown) | Data exchanged | Required? | Cost | Failure → recovery |
|---|---|---|---|---|---|---|---|---|
| AWS (EC2, EBS, EIP, S3, ECR, SSM, IAM, CloudFormation, Budgets) | Amazon Web Services, eu-north-1 | Hosting, secrets, backups, images | AWS APIs; Systems Manager for deploys | GitHub OIDC role (deploy); instance role (server) | Everything | **Yes** (current design) | ~USD 25/month estimate (Document 15) | Re-create with Terraform; restore from backups |
| GitHub | GitHub | Source code, CI/CD (Actions), APK hosting (Releases), container images of OSRM/VROOM (GHCR) | git, Actions, `ghcr.io` | Owner account; OIDC to AWS | Code, build artifacts, APK | **Yes** | Free (public repo) [I] | Mirror the repo (Document 15 archive) |
| Docker Hub | Docker | Images `postgis/postgis:16-3.4`, `redis:7-alpine`, `caddy:2-alpine`, `protomaps/go-pmtiles:latest`, `python:3.12-slim` | `docker pull` | Anonymous | Images | Yes (at deploy) | Free (pull limits apply) | Retry later; pin/mirror images |
| Let's Encrypt | ISRG | TLS certificate | ACME via Caddy | Automatic | Hostname | Yes | Free | Caddy retries; check ports 80/443 and DNS |
| sslip.io | community DNS service | Hostname `<ip>.sslip.io` → IP | DNS | — | — | Yes (until an own domain) | Free | Use own domain (Terraform `domain_name`) |
| Expo push service | Expo (expo.dev) | Push notifications to phones (flags, messages, alerts, assignments) | `POST https://exp.host/--/api/v2/push/send` (`RAGOH_EXPO_PUSH_URL`) | Optional access token `RAGOH_EXPO_ACCESS_TOKEN`; phones need Firebase config (`GOOGLE_SERVICES_JSON_B64`) [C] | Title, body, small data payload (ids) | No (in-app alerts still work) | Free tier [I] | Notifications stored with status `error`/`no_device`; `watch` job resends pending |
| Firebase Cloud Messaging | Google | Delivery channel used by Expo for Android | via Expo | `google-services.json` in the APK build | — | Only for push | Free [I] | As above |
| OpenStreetMap tiles | OpenStreetMap Foundation | Web dashboard base map (and phone fallback) | `https://tile.openstreetmap.org/{z}/{x}/{y}.png` | None; requires a Referer (tile usage policy) | Tile requests | No (maps blank without it) | Free under usage policy | Switch to self-hosted PMTiles / another provider |
| jsDelivr CDN | jsDelivr | Swagger UI / ReDoc assets for `/docs`, `/redoc` | `cdn.jsdelivr.net/npm/swagger-ui-dist@5`, `redoc@2` | None | Scripts/CSS | No | Free | `/openapi.json` still works |
| Geofabrik | Geofabrik GmbH | Nigeria OSM extract for routing (build time) | `https://download.geofabrik.de/africa/nigeria-latest.osm.pbf` | None | Map data download | Only for routing data workflow | Free | Retry workflow; routing falls back to straight lines |
| Protomaps | Protomaps | Daily planet PMTiles build (extract FCT) + basemap fonts/styles (`github.com/protomaps/basemaps-assets`) | `https://build.protomaps.com/<date>.pmtiles` | None | Map data | Only for offline/self-hosted map | Free | Workflow tries recent dates; phone falls back to OSM tiles |
| Sentry | Sentry.io or self-hosted | Error reporting | DSN | DSN in SSM `SENTRY_DSN` | Errors only, scrubbed | No — configured? [C] | Free tier [I] | — |
| Elasticsearch / Kibana | Your organisation | Dashboards (submissions, stops, day summaries, flags) | Bulk API, index templates | API key (SSM `ES_API_KEY`) or username/password | Documents with locations and answers | No (off by default) | Your cluster | Shows error on Integrations page; resumes from cursor |
| DHIS2 | Your DHIS2 instance | Daily aggregates per ward/LGA | `POST /api/dataValueSets` (CREATE_AND_UPDATE, dry-run option) | Username + password (SSM `DHIS2_PASSWORD`) | Indicator values per org unit/day | No (off) | — | Re-sends last `days_back` days each run |
| DIGIT HCM | eGov DIGIT instance | Visit outcomes, supervision/back-check results, closed flags | `POST /user/oauth/token` + configurable event endpoint, batches of 200 | egov-user password grant (SSM `DIGIT_PASSWORD`, `DIGIT_CLIENT_AUTH`) or HMAC (`WEBHOOK_SECRET`) | Events with point `external_id` | No (off) | — | Each event sent once; resumes from cursor |

**Status on staging [V from screenshot W24, demo DB; live state C]:** in the local demo database Elasticsearch was enabled pointing at a test address (`es.example.invalid`) and failing; DHIS2 and DIGIT were off and had no secrets. The live staging settings should be checked on the Integrations page before closure.

## 2. Integration flow
```mermaid
sequenceDiagram
  participant Cron as cron (every 5 min)
  participant Run as app.integrations run
  participant DB as PostgreSQL
  participant X as External system
  Cron->>Run: docker compose exec api python -m app.integrations run
  Run->>DB: read settings (campaign config) + integration_states (cursor, last run)
  alt enabled and due (every_min)
    Run->>DB: read new/changed records since cursor
    Run->>X: send (bulk / dataValueSets / event batch)
    X-->>Run: result
    Run->>DB: save cursor, last_status, last_stats / last_error
  end
```
Admins see status, last error and **Run now** on the Integrations page. Changes to settings and manual runs are audited.

## 3. Libraries and frameworks (purpose of the main ones)

| Ecosystem | Library | Purpose |
|---|---|---|
| Python | FastAPI, Uvicorn | Web API and server |
| | SQLAlchemy 2, GeoAlchemy2, psycopg 3, Alembic | Database access, PostGIS types, migrations |
| | Pydantic 2, pydantic-settings, email-validator | Validation, settings from environment |
| | PyJWT, argon2-cffi, cryptography | Tokens, password hashing, relay decryption (ChaCha20-Poly1305) |
| | pyxform | Compile XLSForms |
| | Shapely, pyproj, pyshp, defusedxml | Geometry, reprojection, shapefiles, safe KML parsing |
| | openpyxl, python-multipart | Excel import/export, file uploads |
| | httpx, redis | Outgoing HTTP (routing, integrations, push), login limiter |
| | sentry-sdk | Optional error reporting |
| | pytest, ruff, mypy | Tests, lint/format, types (dev) |
| Web | React 19, react-router-dom 7 | UI and routing |
| | maplibre-gl 6 | Maps |
| | @tanstack/react-table 8 | Tables |
| | Vite 8, TypeScript 6, Vitest 5, Testing Library, jsdom | Build and tests (dev) |
| Mobile | Expo SDK 58 modules (router, sqlite, location, task-manager, notifications, secure-store, camera, image-picker/manipulator, file-system, battery, device, network, crypto, splash-screen…) | Native capabilities |
| | React Native 0.88, react-native-screens/safe-area/svg | UI |
| | @maplibre/maplibre-react-native 11 | Maps, offline packs |
| Shared | `@ragoh/form-engine`, `@ragoh/sync-core`, `@ragoh/routing` | Internal packages |
| Infrastructure | Terraform 1.10.5 (AWS provider, random provider), Caddy 2, OSRM 5.27.1, VROOM 1.14, go-pmtiles, Docker Compose 2.32.4 | Hosting stack |
| CI | 22 GitHub Actions uses (checkout, setup-node/java/uv/terraform, pnpm, gradle, aws-actions/configure-aws-credentials, upload-artifact, release tooling…) | Pipelines |

Exact versions (71 Python packages incl. transitive, 58 direct JavaScript dependencies across 5 workspace packages, 11 container images, 22 GitHub Action references): `reference/dependencies.csv`. JavaScript transitive versions are pinned in `pnpm-lock.yaml`; Python in `backend/uv.lock`.

## 4. Credentials and ownership to preserve (no values here)
| Credential | Where it lives | Needed for |
|---|---|---|
| AWS account root/admin sign-in | Owner | Everything in AWS |
| GitHub account `Ragojerry` | Owner | Repo, Actions, releases |
| SSM parameters `/ragoh/staging/*` | AWS | Running the server (DB password, JWT secret, admin/demo passwords, optional integration secrets) |
| `ANDROID_KEYSTORE_B64` + password + alias | GitHub secrets (and the original keystore file — owner) [C] | Future app updates installing over the current app |
| `GOOGLE_SERVICES_JSON_B64` / Firebase project | GitHub secret, Firebase console [C] | Push notifications |
| Expo account / `EXPO_PROJECT_ID` | Expo, GitHub variable [C] | Push |
| Integration accounts (ES, DHIS2, DIGIT) | External owners [C] | Connectors |
GitHub secret values cannot be read back once saved — the original files/values must be kept by the owner (Document 15 checklist).
