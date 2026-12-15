# 16 — Reconstruction guide and future development roadmap

> For the next developer restarting RAGOH. **Existing** capabilities are in Documents 01–14; this document says how to get going and separates **what exists** from **proposed enhancements**.

## 1. Restart in order
| Step | Do | Reference |
|---|---|---|
| 1 | Get access: GitHub repo (or restore the git bundle into a new repo), AWS account, the encrypted secrets file, the APK keystore | Doc 15 §5 |
| 2 | Development environment: Python 3.12 + uv, Node 22 + pnpm 9.15, Docker; `docker compose up -d db redis`; backend `uv sync`, `alembic upgrade head`, `app.seed --demo`, `uvicorn`; web `pnpm --filter @ragoh/web dev` | Doc 09 §3 |
| 3 | Run all tests (expect 166 backend + 68 TypeScript passing) | Doc 12 §5 |
| 4 | Restore the database locally to look at old data (optional) | Doc 07 §9 |
| 5 | Provision infrastructure: bootstrap stack (update numeric GitHub ids if the repo is new), repo variables, Deploy | Doc 08 §4 |
| 6 | Restore data on the server (if needed); set `RAGOH_SEED_DEMO=false` for real data | Doc 14 §3 |
| 7 | Routing data workflow → Deploy | Doc 08 §4 |
| 8 | APIs: nothing to configure for the core; integrations via the dashboard + SSM | Doc 11 |
| 9 | Restore user access: sign in as admin (SSM `ADMIN_PASSWORD` or restored DB password); reset passwords of returning users in Admin → Users; tell phones the server address if the hostname changed | Doc 04 |
| 10 | Mobile: set `RAGOH_API_URL` repo variable to the new URL, keystore secrets, Firebase file; run **Mobile**; install the APK | Doc 09 §2 |
| 11 | Validate: regression checklist and spatial checks | Doc 12 §6, Doc 05 §13 |
| 12 | Production release: today "staging" is the only environment. For a real campaign: add `infra/terraform/envs/production` (copy of staging with its own state key and SSM prefix), a `production` GitHub environment with required reviewers (already created per `docs/PROGRESS.md` [C]), and trigger it on tags `v*` (the OIDC trust already allows `refs/tags/v*`) | — |

## 2. How the project is developed (conventions to keep)
- Work on a branch, open a PR, CI must be green, merge to `main` deploys staging (CLAUDE.md).
- Every PR updates `docs/PROGRESS.md`; architecture decisions go into `docs/decisions/NNN-title.md` (12 so far).
- All thresholds in config (`backend/app/core/defaults.py` → per-project settings), never hard-coded.
- AWS resources named `ragoh-*`; no secrets in git; no AWS keys (OIDC only).
- Python: ruff (line length 100) + mypy; TypeScript strict; tests with pytest/Vitest.

### Extending modules
| To add… | Touch |
|---|---|
| An API endpoint | `backend/app/api/v1/<module>.py` (router), Pydantic models, `services/` for logic, scope via `services/scope.py`, audit via `services/audit.py`, tests in `backend/tests/` |
| A table/column | `backend/app/db/models.py` + new Alembic migration `0011_…` (CI fails if they drift) |
| A setting | `core/defaults.py` (+ labels in the web Admin → Projects settings editor) |
| A flag rule | `services/flags.py` (function + `DAY_RULES` map + `TITLES`), default params in `core/defaults.py`, test in `test_flags.py` |
| A web page | `apps/web/src/pages/X.tsx`, route + menu entry in `App.tsx` |
| A phone screen | `apps/mobile/src/app/<route>.tsx`, register in `_layout.tsx`, strings via `t()` then `pnpm --filter @ragoh/mobile i18n:extract` |
| A connector | `backend/app/integrations/<name>.py` following `base.py`; settings block in defaults; status on the Integrations page |

## 3. Known technical debt [V]
| Item | Notes |
|---|---|
| Photos on server disk, no backup, no download endpoint | Security S1 |
| Single server, no high availability, nightly dump only | Doc 14 RPO |
| Background processing inside the API process | Fine for pilot; heavy syncs at scale would need a worker/queue |
| Form-data analytics in Python (200,000-row cap) | ADR 012 |
| `docs/ARCHITECTURE.md` out of date | Use Document 01 |
| Demo seed runs on every start on staging | `RAGOH_SEED_DEMO` |
| No end-to-end UI tests; no device tests | Doc 12 |
| No destroy/teardown workflow | Doc 15 |
| Broad deploy role, backups deletable by server | Security S3, S4 |
| `go-pmtiles:latest` unpinned | Security S13 |
| Translations incomplete; light mode only | PROGRESS |

## 4. Outstanding features (from `docs/PROGRESS.md` and this review)
- Field test of tracking/battery on low-end phones (Tecno/Infinix/itel); restart tracking after reboot.
- Photos inside repeat groups; barcode scanning with the camera.
- Official FCT ward boundaries.
- Hausa, Yoruba, Igbo, Pidgin translations; privacy notice translations.
- DIGIT HCM endpoint agreement before switching the connector on.
- Push notification set-up (Firebase/Expo) and APK release signing [C whether done].

## 5. Recommended improvements (proposals — not implemented)
| Priority | Proposal | Why |
|---|---|---|
| High | Store photos in S3 (or nightly sync) + photo viewer in Form data | Data safety, usefulness |
| High | Fix photo `field_name` path handling; least-privilege deploy role; protect backups (versioning/object lock) | Security S2–S4 |
| High | Own domain | Stable hostname across rebuilds |
| Medium | Production environment on tags with approval | Separation from staging |
| Medium | MFA for admins/managers; staff password length 12 | Security S6 |
| Medium | Uptime monitoring + Sentry; CloudWatch log shipping | Operations |
| Medium | Submission review workflow (approve/reject/edit with audit) if programmes need it | The brief's "data reviewer" role does not exist today |
| Medium | Playwright end-to-end tests of key dashboard flows; Maestro tests on Android | Regression safety |
| Low | Managed database (RDS with point-in-time recovery) for larger campaigns | RPO |
| Low | Serve Swagger/ReDoc assets locally | No CDN dependency |
| Low | Dark mode with colour-blind-safe palette | UX |
