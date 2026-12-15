# 04 — User roles, permissions and workflows

> Evidence labels: **[V]** verified in code · **[I]** inferred · **[C]** needs confirmation.
> Roles are defined in `backend/app/db/models.py` (`Role`), enforced by `backend/app/core/deps.py` (role checks) and `backend/app/services/scope.py` (what data each person may see). Per-endpoint roles: `reference/api_inventory.csv` (column `roles`).

## 1. Roles that exist [V]

There are exactly **four roles**. A user has one role. Team membership (`team_members.role_in_team`: collector or supervisor) decides *which* collectors a supervisor follows.

| Role | Purpose | Data scope (enforced on every query) |
|---|---|---|
| **collector** ("Data collector") | Visits assigned points, fills surveys, records route during shifts | Only their own assignments, submissions, messages, flags shown to them |
| **supervisor** | Watches and follows up a team of collectors in the field and on the web | Collectors in the teams they supervise (current membership) |
| **manager** | Runs one or more areas: users, teams, points, forms, project settings, KPIs | Areas listed in `user_area_access` and everything below them (teams whose area is inside, users in those teams, points in those areas) |
| **admin** | Whole organisation: everything a manager can do everywhere, plus projects, integrations, boundaries | Whole organisation |

Everything is also limited to the user's **organisation** (`organisation_id`). There is one organisation in the demo data.

**Roles in the brief that do not exist:** "Project administrator" (this is what *manager* does) and "Data reviewer" (review is done by supervisors through flags, back-checks and spot checks — there is no approve/reject step on submissions). **Proposed but not implemented:** none in code; `docs/ARCHITECTURE.md` planned a separate `supervisor_team_assignments` table, replaced by `team_members.role_in_team`.

## 2. Role–permission matrix [V]

✓ = allowed · (s) = only within their scope · — = not allowed · "app" = through the phone app

| Capability | Collector | Supervisor | Manager | Admin | Endpoints / notes |
|---|---|---|---|---|---|
| Sign in on the phone app | ✓ | ✓ | ✓ [I] | ✓ [I] | `/auth/login` |
| Sign in on the web dashboard | — (turned away) | ✓ | ✓ | ✓ | UI check in `apps/web` |
| Start/end shift, GPS tracking | ✓ app | ✓ app | — | — | `/sync/push` shifts, gps_points |
| See own assignments, fill surveys, take photos | ✓ app | ✓ app (checklists) | — | — | `/sync/pull`, `/sync/push`, `/submissions/{id}/media` |
| Mark point not found / refused / skipped | ✓ app | — | — | — | `assignment_updates` |
| Messages | ✓ (with their supervisor; in the app through sync) | ✓ (s) | ✓ (s) | ✓ | `/messages`, sync |
| Reply to a flag ("explain") | ✓ app | — | — | — | `flag_replies` |
| Hand data to supervisor by QR | ✓ app | receives ✓ app | — | — | `relays` |
| Live map, team status | — | ✓ (s) | ✓ (s) | ✓ | `/team/live` |
| Route replay (view someone's track) — audited | — | ✓ (s) | ✓ (s) | ✓ | `/collectors/{id}/day` |
| Team overview, coverage, device usage | — | ✓ (s) | ✓ (s) | ✓ | `/analytics/*` |
| Flags: view and act (acknowledge, message, back-check, resolve…) | — | ✓ (s) | ✓ (s) | ✓ | `/flags/*` |
| Spot check (supervision checklist) | — | ✓ app | — | — | form kind supervision |
| Exports (surveys, stops, flags, points, tracks) — audited | — | ✓ (s) | ✓ (s) | ✓ | `/exports/{kind}` |
| Form data: summary, table, downloads | — | ✓ (s) | ✓ (s) | ✓ | `/form-data/*` |
| KPIs: view | — | ✓ (s values) | ✓ (s) | ✓ | `/kpis/values` |
| KPIs: create / edit / delete | — | — | ✓ | ✓ | `/kpis` (403 otherwise) |
| Data tokens for BI (own) | — | ✓ | ✓ | ✓ | `/api-tokens`, `/feeds/*` (token acts with owner's scope) |
| Assign / unassign points, move points | — | ✓ (s) | ✓ (s) | ✓ | `/assignments/*` |
| Draw / upload work areas | — | ✓ (s) | ✓ (s) | ✓ | `/work-areas*` |
| Add / edit / remove visit points; upload points | — | — | ✓ (s, inside their areas) | ✓ | `/visit-points*` |
| Phones: block / unblock / erase — audited | — | ✓ (s) | ✓ (s) | ✓ | `/devices/*` |
| Audit log | — | — | ✓ | ✓ | `/audit-logs` |
| Users: create / edit / reset password / disable | — | — | ✓ (collectors & supervisors in their areas) | ✓ (all) | `/users*` |
| Teams: create / edit / members | — | — | ✓ (s) | ✓ | `/teams*` |
| Forms: upload / publish / switch off | — | — | ✓ | ✓ | `/forms*` |
| Projects: create | — | — | — | ✓ | `POST /campaigns` |
| Projects: edit details (name, dates, hours, active) | — | — | — | ✓ | `PATCH /campaigns/{id}` |
| Projects: edit settings (geofences, rules, tracking…) | — | — | ✓ | ✓ | `PUT /campaigns/{id}/config` |
| Areas: add by hand, import boundaries | — | — | — | ✓ | `/admin-areas` POST/import |
| Integrations: settings, run now | — | — | — | ✓ | `/integrations*` |
| Approve/reject submissions | — | — | — | — | **Not implemented** |

Approval authority: there is no approval workflow. The nearest equivalents are **resolving/dismissing flags** (supervisor and up) and **back-checks**. Administrative privileges: managers (scoped) and admins.

## 3. Workflows

### A. System administrator — initial set-up and running the system
```mermaid
flowchart TD
  A1["Owner: one-time AWS/GitHub set-up<br/>(docs/SETUP.md: CloudFormation bootstrap,<br/>repo variables)"] --> A2["Merge to main → Deploy workflow<br/>creates server, seeds admin"]
  A2 --> A3["Read admin password from<br/>SSM /ragoh/staging/ADMIN_PASSWORD"]
  A3 --> A4["Sign in to dashboard as admin"]
  A4 --> A5["Admin → Projects: create project,<br/>dates, hours, settings"]
  A5 --> A6["Admin → Areas & points:<br/>import boundaries (GeoJSON)"]
  A6 --> A7["Admin → Users: managers<br/>(with areas), supervisors, collectors"]
  A7 --> A8["Admin → Teams"]
  A8 --> A9["Admin → Forms: upload XLSForms,<br/>check, publish"]
  A9 --> A10["Upload visit points / assign"]
  A10 --> A11["Integrations (optional)"]
  A11 --> A12["Monitor: Live map, Flags, Phones,<br/>Audit log, Integrations status"]
```
| Step | Inputs | System actions | Tables / API | Failure scenarios |
|---|---|---|---|---|
| Deploy | Repo variables `AWS_ROLE_ARN`, `AWS_REGION`, `TF_STATE_BUCKET` | Terraform creates server/ECR/S3/SSM; API start runs migrations + seed (admin user from `ADMIN_PASSWORD`) | all tables created | OIDC trust policy mismatch; IAM permission missing (see Document 13) |
| Create project | Name, type, dates, hours, time zone | Insert campaign; settings = defaults until changed | campaigns · `POST /campaigns` | 422 end before start |
| Import boundaries | GeoJSON with code, name, level, parent_code | Validate, upsert by code, rebuild paths | admin_areas · `POST /admin-areas/import` | invalid geometry, missing parent |
| Create users | Username, role, password, areas/team | Argon2 hash; area access; team membership | users, user_area_access, team_members · `POST /users` | 409 username taken |
| Teams | Name, area, members | Insert team and members | teams, team_members | 409 already in team |
| Forms | .xlsx | pyxform compile → JSON schema; store original | forms, form_versions · `POST /forms/check`, `POST /forms` | unsupported XLSForm features |
| Points | CSV/XLSX/GeoJSON or map clicks | Validate coordinates, find area, set geofence, optional assignment | visit_points, assignments · `POST /visit-points/import` | bad rows reported per row |
| Monitor | — | — | `/team/live`, `/flags`, `/devices`, `/audit-logs`, `/integrations` | — |

### B. Manager ("project administrator") — project set-up and monitoring
```mermaid
flowchart LR
  M1["Sign in (web)"] --> M2["Admin → Projects: tune settings<br/>(geofences, rules, hours)"]
  M2 --> M3["Users and Teams in my areas"]
  M3 --> M4["Forms: upload survey and checklists"]
  M4 --> M5["Assignments: upload points,<br/>assign, work areas"]
  M5 --> M6["Form data: KPIs, downloads,<br/>BI token"]
  M6 --> M7["Team overview / Coverage /<br/>Flags escalated to me / Audit log"]
```
Inputs, actions and APIs as in A, restricted to the manager's areas. Exceptions: "That place is outside the areas you manage." (422) when placing points outside scope; managers cannot create projects, change project details (name, dates, hours), add/import areas or change integrations (403).

### C. Field collector — a working day
```mermaid
sequenceDiagram
  autonumber
  actor C as Collector
  participant App as Phone app
  participant API as Server
  C->>App: Unlock with PIN (offline OK)
  App->>API: GET /sync/pull (when online)
  API-->>App: forms, assignments, work area, settings
  C->>App: Start shift (location permission "all the time")
  App->>App: Background GPS every 10–90 s; work-area alerts
  C->>App: My points → plan the day → walking route
  C->>App: At the point: open survey, answer, photo, Finish
  App->>App: Validate (required, constraints); save submission + GPS + timing
  C->>App: or mark Not found / Refused / Skip (reason)
  App->>API: POST /sync/push (batches, gzip) + photos
  API->>API: stops → summary → flags (background)
  API-->>C: Messages / "please explain" (push)
  C->>App: End shift (or auto after 12 h)
  Note over C,App: No network: Hand data to supervisor (QR)
```
| Step | Inputs | System actions | Tables | Exceptions |
|---|---|---|---|---|
| Sign in (first time) | username, password, server address | tokens stored in Keystore; PIN created | users, refresh_tokens, devices | wrong password; blocked phone (423) |
| Accept privacy notice | — | consent stored | consents | refusal → signed out |
| Start shift | location permission | local shift record; tracking service starts | shifts (after sync) | GPS off, permission denied (warnings on Home) |
| Survey | answers, photos | draft autosave; validation; submission queued | submissions, submission_media | constraint errors; photo > 5 MB rejected server-side |
| Sync | — | push batches ≤ 2,000 records; idempotent; photos after | many | rejected items listed in response; retried |
| Flags reply | explanation | queued; supervisor sees it on the flag | flag_actions | — |

### D. Supervisor — monitoring and follow-up (web and phone)
```mermaid
flowchart TD
  S1["Push alert: high flag / collector offline /<br/>outside work area / not started"] --> S2["Open flag (phone or web)"]
  S0["Live map / My team (Needs attention)"] --> S2
  S2 --> S3["Look at evidence → Replay this day"]
  S3 --> S4{"Explained?"}
  S4 -- yes --> S5["Resolve or Dismiss (comment required)"]
  S4 -- no --> S6["Ask collector to explain / Call / Message"]
  S6 --> S7["Request revisit or Back-check<br/>(another collector or self)"]
  S7 --> S8["Back-check submission compared<br/>with the original (match)"]
  S8 --> S5
  S6 --> S9["Escalate to manager"]
  S0 --> S10["Spot check: walk to collector (Go to),<br/>fill supervision checklist"]
  S0 --> S11["Give / move points, draw work area"]
```
| Step | System actions | Tables / API | Exceptions |
|---|---|---|---|
| Alerts | Rules raise flags after each sync; cron `watch` every 10 min sends offline/not-started alerts; heartbeat checks work-area presence | flags, notifications · Expo push | no push token → status `no_device` |
| Act on a flag | Action recorded with comment; flag status updated; message to collector when asked to explain | flag_actions, flags, messages · `POST /flags/{id}/actions` | comment required (422); closed flag (409) |
| Back-check | Creates a back-check assignment for the chosen person and a backcheck record; on completion the answers are compared | backchecks, assignments, submissions | assignee not in the team (422) |
| Spot check | Supervision checklist submission about a collector; counts in Coverage "spot-checked" and rule S1 | submissions | — |
| Reassign | Unstarted points moved to another collector in the team | assignments · `/assignments/reassign` | needs connection |

### E. Review, correction and approval
Not implemented as a separate workflow. Corrections are requested through flag actions (**Ask collector to explain**, **Request revisit**, **Back-check**). Submitted answers cannot be edited on the server or in the dashboard [V] (no update endpoint for submissions).

## 4. Dashboard visibility by role [V]
| Page | Collector | Supervisor | Manager | Admin |
|---|---|---|---|---|
| Live map, Route replay, Team overview, Assignments, Form data, Coverage, Flags, Exports, Phones, Privacy | — | ✓ | ✓ | ✓ |
| Audit log | — | — | ✓ | ✓ |
| Admin (Projects, Users, Teams, Forms, Areas & points) | — | — (redirected, W36) | ✓ | ✓ |
| Integrations | — | — | — | ✓ |
