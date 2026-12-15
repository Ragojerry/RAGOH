# 03 — User guide, screen by screen

> Evidence labels: **[V]** verified in code or seen in the screenshot · **[I]** inferred · **[C]** needs confirmation.
>
> **Part A — web dashboard:** real screenshots, captured on 15 Dec 2026 from the code at `b0e7ce4` running locally with **demo data only** (`python -m app.seed --demo`, plus a manager `mgr1` created for the role screenshots). No real personal data appears. Map tiles were replaced by a plain grey tile because the capture machine had no internet, so maps show markers and shapes on a blank background. Captions: `screenshots/captions.csv`. How to recapture: `tools/handover/screenshots.py`.
>
> **Part B — Android app:** described from the code; **no screenshots** (by decision of the owner, 15 Dec 2026 — no Android device or emulator was available).
>
> **Part C — API documentation screens:** see Document 06 §2.
>
> Every screen lists: purpose · roles · elements and what they do · inputs and validation · outputs · navigation · API calls · tables · errors · permissions. "Staff" = admin, manager, supervisor.

---

## Part A — Web dashboard

### Common layout (all pages after sign-in)
- **Top bar** (green): RAGOH logo; menu **Live map · Route replay · Team overview · Assignments · Form data · Coverage · Flags · Exports · Phones** (all staff), **Audit log** (managers, admins), **Admin** (managers, admins), **Integrations** (admins); **Privacy** link; the signed-in user's name and role; **Sign out**. [V] `apps/web/src/App.tsx`
- Unknown addresses redirect to **Live map**. Data is loaded with the bearer token; when the 15-minute access token expires the page refreshes it silently with the refresh token; if that fails the user is returned to the sign-in page. [V] `lib/api.ts`
- Errors from the API are shown in red under the relevant control (text of the API's `detail`). [V]

---

### A1. Sign in — `/` (when signed out)
![W01](screenshots/web/W01-login.jpg)
*W01 — Sign-in page (empty).*

![W02](screenshots/web/W02-login-error.jpg)
*W02 — After a wrong password.*

![W03](screenshots/web/W03-collector-on-web.jpg)
*W03 — A collector who signs in on the web is turned away.*

| Item | Detail |
|---|---|
| Purpose | Sign in to the dashboard. No self-registration exists: accounts are created by admins/managers (A15). |
| Roles | Anyone with an account; **collectors are refused by the web page** (W03: "The dashboard is for supervisors, managers and admins") although the API accepts their sign-in (they use the phone app). |
| Elements | Logo; **Username**; **Password**; **Sign in** button. |
| Validation | Both fields required. Server: 5 failed attempts per username + IP within 15 minutes → HTTP 429 "Too many failed attempts. Try again later." |
| Output | Session stored in `sessionStorage` (cleared when the tab closes); goes to **Live map**. |
| API | `POST /api/v1/auth/login` → `{access_token, refresh_token, user}` |
| Tables | users (last_login_at), refresh_tokens, audit_logs (`login`, `login_failed`) |
| Errors | "Wrong username or password" (401), "Account disabled" (403), 429 as above, network error. |

### A2. Live map — `/live`
![W04](screenshots/web/W04-live-map.jpg)
*W04 — Live map (admin, demo data).*

![W05](screenshots/web/W05-live-map-collector.jpg)
*W05 — A collector selected.*

| Item | Detail |
|---|---|
| Purpose | See where each collector is now, whether they are on shift and how their day is going. |
| Roles | Staff (supervisors see their teams; managers their areas; admins all). |
| Elements | **Team** filter ("All my teams" or one team); summary line (collectors, on shift, no signal, last update); table **Collector · Status · Seen · Visits (done/assigned) · Flags** (open flag count, red); map with collector markers (labels), visit points (white = to visit, dark green = done, grey = not found/refused), boundaries; **legend** (Moving, At a point, Idle, No signal, Off shift, Point to visit, Point done, Not found/refused); zoom buttons; scale. Clicking a row or marker opens a card: status, last seen, accuracy, on/off shift, visits, distance, risk, **Replay today** and **Open flags (n)**. |
| Behaviour | Refreshes every 30 s. Status thresholds (offline/idle/at point) come from project settings `live.*`. |
| API | `GET /team/live`, `GET /map/points.geojson`, `GET /map/areas.geojson` |
| Tables | heartbeats, users, team_members, assignments, visit_points, admin_areas, flags, collector_day_summaries |
| Errors | API errors shown at top; empty table "No collectors" when the user has no teams. |

### A3. Route replay — `/replay`
![W06](screenshots/web/W06-replay-empty.jpg)
*W06 — Before choosing a collector.*

![W07](screenshots/web/W07-replay-day.jpg)
*W07 — Collector 1, 8 Dec 2026 (demo). **Note:** in this headless capture the track renders as a filled blue shape; this may be a rendering artefact of the software-only graphics used for the capture — **[C] check in a normal browser** (see Document 12, known issues).*

| Item | Detail |
|---|---|
| Purpose | Replay one collector's day: actual track, planned route, stops, visits and flags. |
| Roles | Staff, for collectors in their scope. Every view is written to the audit log ("Viewed a route"). |
| Elements | **Collector** select; **Date** with ‹ › day buttons; tiles **Distance walked** (vs plan), **Stops** (how many at assigned points), **Time at points**, **Visits done** (done/assigned, surveys), **Flags**, **Risk score** (0–100); **Replay** button, time slider, **Speed** (minutes per second), time range; **Stops** list (time, minutes, matched point or "Somewhere else", surveys); map: actual route (solid blue), planned route (dashed), stops as circles sized by time (green at a point, orange elsewhere, grey home/base), legend. |
| API | `GET /collectors/{id}/day?date=`, `GET /flags?collector_id=&date=`, `GET /risk` |
| Tables | gps_points, stops, collector_day_summaries, routes_planned, submissions, assignments, flags, audit_logs |
| Errors | "Collector not in your teams" (404); "No synced track for this day yet" when empty. |
| Observed in demo data [C] | The stop list in W07 shows pairs of stops with identical times and "Time at points 23 min of 16 min stopped". Possibly an effect of the demo data having two shifts for the same day; to verify against real data (Document 12). |

### A4. Team overview — `/team`
![W08](screenshots/web/W08-team-overview.jpg)
*W08 — Team overview for 9–15 Dec 2026 (no field activity in that week of demo data).*

| Item | Detail |
|---|---|
| Purpose | Compare collectors over a period. |
| Roles | Staff (scoped). |
| Elements | **Team**, **From**, **To** (max 92 days); tiles **Collectors**, **Coverage** (points done / assigned), **Surveys**, **Flags**, **Spot-checked** (collectors with a supervision check); charts **Surveys per day**, **Flags per day** (each with **Table** view); **Collectors** table: Coverage bar, Days, Surveys, Median interview, Avg time at point, Distance, Flags, Flags/100 surveys, Risk (max), Spot checks — sortable; click a row to replay their last day. |
| API | `GET /analytics/team?team_id=&date_from=&date_to=` |
| Tables | collector_day_summaries, submissions, assignments, flags, team_members |
| Errors | "Pick at most 92 days" (422); "date_to is before date_from" (422). |

### A5. Assignments — `/assign`
![W09](screenshots/web/W09-assign-points.jpg)
*W09 — Points tab.*

![W10](screenshots/web/W10-assign-work-areas.jpg)
*W10 — Work areas tab (two demo areas from an earlier test import are shown).*

| Item | Detail |
|---|---|
| Purpose | Give visit points to collectors; manage points (add, edit, remove, upload); set each collector's work area. |
| Roles | Staff. **Add / edit / remove / upload points: managers and admins only** (supervisors see a note). Supervisors manage only their own collectors. |
| Points tab — elements | **Project** (if more than one); **Collector** (with team and open count); tool buttons **Click to pick**, **Lasso**, **All free**, **Clear**, **+ New point**; picked count; **Planned date**; **Take points from other collectors (only ones not started)**; **Assign to …**; **Take back (unassign)**; **Remove picked point(s)**; edit box when exactly one point is picked (name, type, **Move on map**, **Save changes**); **Points list** (search, filter All / Not assigned / This collector's / Picked, tick boxes, click name to zoom); **Upload points** (Excel/CSV/GeoJSON, **Download a template**, **Check file**, **Upload**). Map: points coloured per collector (white free, grey done), picked points highlighted yellow, legend. |
| Work areas tab — elements | **Draw an area for …** (click corners, Undo, Cancel, Name, From/To dates, Replace current area, Give free points inside, **Save work area**); **Upload work areas** (zip shapefile / GeoJSON / KML / KMZ, a `collector` username column or "give every area to …", **Check file**, **Import**); table of areas with **Pick**, **Assign**, **Rename**, **Remove**. |
| Validation | Points: name required; ID unique in project ("A point with ID … already exists" 409); non-admins only inside their areas ("That place is outside the areas you manage." 422). Work areas: valid polygon, lon/lat coordinates, ≤ 20,000 vertices, ≤ 5° across; shapefiles must be zipped with .prj. Started/done points never move; points held by others move only with the tick box. |
| API | `GET /visit-points`, `/assignments/overview`, `/work-areas`, `/users`, `/teams`, `/campaigns`; `POST /assignments/bulk`, `/assignments/unassign`, `/visit-points`, `/visit-points/delete`, `/visit-points/import`, `/work-areas`, `/work-areas/import`, `/work-areas/{id}/assign-points`; `PATCH /visit-points/{id}`, `/work-areas/{id}`; `DELETE /work-areas/{id}`; `GET /visit-points/template.xlsx` |
| Tables | visit_points, assignments, work_areas, admin_areas, audit_logs, notifications |
| Output | Result line, e.g. "3 point(s) now with Collector 2 (1 moved from others)". Collectors get a push notification. |

### A6. Form data — `/data`
![W11](screenshots/web/W11-data-summary.jpg)
*W11 — Summary tab.*

![W12](screenshots/web/W12-data-submissions.jpg)
*W12 — Submissions tab with downloads.*

![W13](screenshots/web/W13-data-submission-detail.jpg)
*W13 — One submission opened.*

![W14](screenshots/web/W14-data-kpis.jpg)
*W14 — KPIs.*

![W15](screenshots/web/W15-data-kpi-editor.jpg)
*W15 — New KPI editor.*

![W16](screenshots/web/W16-data-connect.jpg)
*W16 — Connect BI tools (no token shown).*

| Item | Detail |
|---|---|
| Purpose | Analyse a form's submissions, browse and download them, track custom KPIs, connect BI tools. |
| Roles | Staff (scoped: admins all submissions; others submissions by members of teams they can see). KPIs: create/edit/delete **managers and admins**; everyone sees them. Data tokens: any staff user, for themselves. |
| Filters (all tabs) | **Project**, **Form** (with submission count), **From**, **To**, **Team**, **Collector**, **+ Filter by an answer** (question · condition · value; conditions depend on the question type), **Clear filters**. |
| Summary tab | Tiles (submissions, collectors, median time per form, % with GPS), Submissions per day chart, By team, By collector (top 30), one card per question (counts and % for choices; average/median/min/max/sum and distribution for numbers; most common answers for text; range for dates). |
| Submissions tab | Search, **Show answer labels (not codes)**, **Excel / CSV / GeoJSON (map)** downloads (same filters; audited), paged table (50 per page, **Newer/Older**), click a row → drawer with every answer and meta fields. |
| KPIs tab | Cards (value, target, ✓ on track / ! close / ✕ off track, form); click → breakdown table (team/collector/area/day) with **Edit**, **Delete**; **+ New KPI** drawer: Name, Form, Calculation (count, percent, sum, average, median, min, max, distinct), Question, *Only include … where*, *Count towards the percentage when*, Target, Good when (≥/≤), Unit, Break down by, Description, live **Preview**, **Save KPI**. |
| Connect tab | **Make token** (name; shown once; 1-year expiry), token list (**Switch off**), data links per form and for KPIs (**Copy**), step-by-step boxes for Power BI, Excel, Google Sheets/Looker Studio, Kibana, Tableau/R/Python, DHIS2. |
| Validation | KPI: name; question required except count/percent; percent needs "count when" conditions; filters must be valid. |
| API | `/form-data/forms`, `/form-data/{id}/fields|summary|submissions|export`, `/kpis`, `/kpis/values`, `/kpis/preview`, `/kpis/{id}`, `/api-tokens` |
| Tables | forms, form_versions, submissions, users, teams, team_members, kpis, api_tokens, audit_logs |
| Limits | Newest 200,000 submissions per view (message shown when cut). |

### A7. Coverage — `/coverage`
![W17](screenshots/web/W17-coverage.jpg)
*W17 — Coverage (demo boundaries are approximate rectangles).*

| Item | Detail |
|---|---|
| Purpose | How much of each area has been visited, and which collectors have not had a supervision spot check. |
| Roles | Staff (scoped). |
| Elements | **Areas** level (LGAs/area councils or wards — falls back to LGAs if no wards), **Team**, **From**, **To**; tiles Points visited %, Not found or refused, Still to visit, Collectors spot-checked; map shaded by % visited with legend; **Supervision coverage** per team (who has no spot check yet); table per area: Points, Done, Not found/refused, Not visited, Coverage (sortable, lowest first). |
| API | `GET /analytics/coverage`, `GET /map/areas.geojson` |
| Tables | assignments, visit_points, admin_areas, submissions (supervision), team_members |

### A8. Flags — `/flags` and `/flags/:id`
![W18](screenshots/web/W18-flags-list.jpg)
*W18 — Flags inbox.*

![W19](screenshots/web/W19-flag-detail.jpg)
*W19 — One flag opened.*

| Item | Detail |
|---|---|
| Purpose | Review and follow up flags raised by the rules. |
| Roles | Staff (scoped). |
| List elements | **Status** (Open/All/each status), **Severity**, **Collector**, **Since**; count; table Severity · Date · Collector · What was found (rule id) · Status; sorted high first. |
| Detail drawer | Severity, title, collector, date, rule, status; **Evidence** (rule-specific values) and **Replay this day →**; **Follow up**: comment box, **Acknowledge**, **Ask collector to explain** (shows on their phone), **Send message**, **Add note**, **Log a call**, **Escalate**, **Request revisit**, **Back-check** (assign to self or a team member), **Resolve**, **Dismiss (false alarm)**, **Reopen**; **History** of actions. |
| Validation | A comment is required for note, message, request explanation, revisit, resolve, dismiss, reply ("A comment is required to …" 422). Closed flags must be reopened first (409). Back-check assignee must be in the collector's team. |
| API | `GET /flags`, `GET /flags/{id}`, `POST /flags/{id}/actions` |
| Tables | flags, flag_actions, messages, backchecks, assignments, audit_logs, notifications |

### A9. Exports — `/exports`
![W20](screenshots/web/W20-exports.jpg)
*W20 — Exports.*

| Item | Detail |
|---|---|
| Purpose | Download data for analysis or GIS. |
| Roles | Staff (scoped). |
| Elements | **What**: Surveys and checklists (one row per submission, every answer a column), Stops, Flags, Visit points (with coverage), GPS tracks (one line per collector per day, simplified ~10 m, max 31 days); **Filters**: From, To, Team, Area, Format (Excel .xlsx / CSV; tracks always GeoJSON); **Download**. Warning that exports contain personal data and are logged. |
| API | `GET /exports/{kind}?…` |
| Errors | "Export tracks for at most 31 days at a time", "Tracks export as geojson; other exports as csv or xlsx" (422). |

### A10. Phones — `/phones`
![W21](screenshots/web/W21-phones.jpg)
*W21 — Phones (demo devices include simulator entries).*

| Item | Detail |
|---|---|
| Purpose | See each phone (user, model, Android, app version, last seen, push, crashes in 7 days, state) and block a lost or stolen phone. |
| Roles | Staff (phones of users in scope). |
| Elements | Table; **Block…** (reason, tick **Also erase it**) / **Unblock**; state badge "Blocked · erase pending" / "Active"; battery and data use per shift (from end-of-shift reports). |
| Effect | Blocking revokes the phone's sessions at once; the phone erases its local data the next time it is online if erase was ticked. Audited. |
| API | `GET /devices`, `POST /devices/{id}/block`, `POST /devices/{id}/unblock`, `GET /analytics/device-usage` |
| Tables | devices, refresh_tokens, device_events, audit_logs |

### A11. Audit log — `/audit`
![W22](screenshots/web/W22-audit-log.jpg)
*W22 — Audit log ("Access to personal data" view).*

| Item | Detail |
|---|---|
| Purpose | Who did what: sign-ins, views of people's routes, exports, blocks, changes. |
| Roles | Managers and admins (not in the supervisor menu). |
| Elements | **Show** (Access to personal data / everything), **Action**, **Since**; table When · Who · What · About · Details. |
| API | `GET /audit-logs` |
| Tables | audit_logs, users |
| Retention | 730 days (settings `retention.audit_days`). |

### A12. Privacy — `/privacy`
![W23](screenshots/web/W23-privacy.jpg)
*W23 — Privacy notice.*

Purpose: shows the notice collectors accept (what is recorded, when, why, who can see it, how long it is kept, their rights). Roles: everyone signed in. API: `GET /me/privacy`. Text: `backend/app/core/privacy.py` or project settings `privacy`; raising `notice_version` makes everyone accept again.

### A13. Integrations — `/integrations`
![W24](screenshots/web/W24-integrations.jpg)
*W24 — Integrations (demo: Elasticsearch pointed at a non-existent test address, so it shows an error).*

| Item | Detail |
|---|---|
| Purpose | Switch connectors on/off per project, see their status, run them now, preview DHIS2 values. |
| Roles | **Admins only** ("Only admins can change integrations" 403). |
| Elements | Cards **Elasticsearch / Kibana**, **DHIS2**, **DIGIT HCM**: destination, interval, secret present/missing, last run, last error, **Run now**; **Settings** JSON editor (**Save settings**); **DHIS2 preview** table. |
| API | `GET /integrations`, `POST /integrations/{name}/run`, `GET /integrations/dhis2/preview`, `PUT /campaigns/{id}/config` |
| Tables | integration_states, campaigns.config, audit_logs |
| Errors | "{name} is not enabled for this campaign" (409), "Unknown connector" (404). |

### A14. Admin → Projects — `/admin/projects`
![W25](screenshots/web/W25-admin-projects.jpg)
*W25 — Project details and settings.*

![W26](screenshots/web/W26-admin-projects-detail.jpg)
*W26 — New project form.*

| Item | Detail |
|---|---|
| Purpose | Create projects and tune every server/phone setting per project. |
| Roles | Admins create projects and edit their details; managers and admins edit the settings. |
| Elements | Project list (**+ New project**); **Project details**: Name, Type, Start/End date, Work starts/ends, Time zone, Project is active, **Save details**; **Settings** sections (Visit-point geofence, Phone location tracking, Stop detection, GPS quality, Route suggestions, Risk score, Data retention, Privacy notice, Live map, Alerts, each flag rule) — changed values highlighted with the default shown; **Save settings**, **Reset all to defaults**. |
| Validation | "End date is before start date" (422). |
| API | `GET/POST /campaigns`, `PATCH /campaigns/{id}`, `GET/PUT /campaigns/{id}/config`, `GET /campaigns/config/defaults` |
| Tables | campaigns, audit_logs |

### A15. Admin → Users — `/admin/users`
![W27](screenshots/web/W27-admin-users.jpg)
*W27 — Users list.*

![W28](screenshots/web/W28-admin-users-detail.jpg)
*W28 — New user (the suggested password has been blurred in this image).*

| Item | Detail |
|---|---|
| Purpose | Accounts for collectors, supervisors, managers and admins. |
| Roles | Admins: all users. Managers: collectors and supervisors in their areas. |
| Elements | **Search**, **Role**, **Show disabled**; table Name · Role · Team · Phone · Last login · Status; **+ New user** drawer: Username, Role, Full name, Phone, Email, App language, Team, Password (**New** suggests an easy-to-read one; shown once), areas for managers; edit drawer: details, **Reset password** (signs out everywhere), **Disable**. |
| Validation | Username 3–80 chars `[A-Za-z0-9_.-]`, unique ("Username already taken" 409); password ≥ 8; email format; only collectors/supervisors can be put in a team; "You cannot disable your own account". |
| API | `GET/POST /users`, `GET/PATCH /users/{id}`, `POST /users/{id}/reset-password`, `GET /teams` |
| Tables | users, user_area_access, team_members, refresh_tokens, audit_logs |

### A16. Admin → Teams — `/admin/teams`
![W29](screenshots/web/W29-admin-teams.jpg)
*W29 — Teams.*

![W30](screenshots/web/W30-admin-teams-detail.jpg)
*W30 — New team.*

Purpose: group collectors under a supervisor in an area. Elements: team cards (area, supervisor, collectors); **+ New team** (Team name, Area the team works in, **Create team**); edit: rename, move area, add/remove supervisor and collectors (history kept). Validation: name unique in project; "User is already in this team" (409). API: `GET/POST /teams`, `PATCH /teams/{id}`, `POST /teams/{id}/members`, `DELETE /teams/{id}/members/{user_id}`. Tables: teams, team_members. Roles: managers, admins.

### A17. Admin → Forms — `/admin/forms`
![W31](screenshots/web/W31-admin-forms.jpg)
*W31 — Forms and versions.*

![W32](screenshots/web/W32-admin-forms-detail.jpg)
*W32 — Upload a form.*

| Item | Detail |
|---|---|
| Purpose | Upload XLSForms (Kobo/ODK format) and see what phones receive. |
| Elements | Table Form · Type · Current version · History (each version with its original .xlsx) · Status (**Switch off** / on); **+ Upload form** drawer: What is this form for? (Survey / Supervision checklist / Back-check), XLSForm file; **checked first** — every question (type, required, skip logic, choices) is shown before **Publish to phones**. |
| Validation | File ≤ 5 MB; pyxform compile errors; unsupported features rejected with a message; a new version needs a new `version` in the settings sheet. |
| API | `GET /forms/all`, `POST /forms/check`, `POST /forms`, `GET /forms/versions/{id}`, `GET /forms/versions/{id}/xlsform`, `PATCH /forms/{id}` |
| Tables | forms, form_versions, audit_logs |

### A18. Admin → Areas & points — `/admin/places`
![W33](screenshots/web/W33-admin-places.jpg)
*W33 — Areas tree and visit points.*

![W34](screenshots/web/W34-admin-places-detail.jpg)
*W34 — Same page with the boundary import and point upload boxes.*

| Item | Detail |
|---|---|
| Purpose | The area tree and the visit points. |
| Elements | **Areas** tree (level, code); **Import boundaries (GeoJSON)** — features need `code`, `name`, `level` (and `parent_code` below the top), **Check file**, **Import**; **+ Add one area by hand** (admins); **Visit points**: Area filter, count, map, table (ID, Name, Type, Area); **Upload visit points (CSV, Excel or GeoJSON)** with column help, **Check file**, **Import**. |
| Validation | GeoJSON FeatureCollection; area shapes valid polygons; points: `external_id, name, lat, lon` required, coordinates inside the country box (Nigeria), ≤ 50,000 rows, files ≤ 20 MB. |
| API | `GET /admin-areas`, `POST /admin-areas`, `POST /admin-areas/import`, `GET /visit-points`, `POST /visit-points/import` |
| Tables | admin_areas, visit_points, assignments |

### A19. Role-specific views
![W35](screenshots/web/W35-supervisor-nav.jpg)
*W35 — Supervisor: no Audit log, Admin or Integrations in the menu.*

![W36](screenshots/web/W36-supervisor-admin-redirect.jpg)
*W36 — A supervisor who opens `/admin/users` is sent back to the live map (permission-denied behaviour).*

![W37](screenshots/web/W37-manager-users.jpg)
*W37 — A manager sees only users in their areas (Abuja Municipal).*

### States not captured
| State | Why not captured |
|---|---|
| Loading states | Pages show "Loading…" for a fraction of a second on local data; not meaningful to capture. |
| Offline state (web) | The dashboard has no offline mode; requests fail with a network error message. |
| Successful/failed form submission (web) | Covered by result/error lines described per page (e.g. A5, A17); captured examples: W02 (error). |
| Real map tiles | No internet on the capture machine (see note at top). |

---

## Part B — Android app (described from the code, no screenshots)

Source: `apps/mobile/src/app/*` (screens), `src/components/*`, `src/lib/*`. All strings are translatable (`src/i18n`, English fallback). The app has two modes on one install: **collector** (role collector) and **supervisor** (role supervisor; managers/admins can also sign in and see supervisor screens for their scope [I]).

### B1. Server address, sign-in, PIN (`components/AuthScreens.tsx`)
- **First run:** logo, "Field supervision and surveys. The first sign-in needs an internet connection.", **Username**, **Password**, **Sign in**; **Change server** → **Server address** (must start with `https://`). API `POST /auth/login` (sends the device id). Errors: wrong password, disabled account, blocked phone (423 "This phone has been blocked. Contact your supervisor."), no network.
- **Create a PIN:** 4–6 digits, entered twice ("The PINs didn't match. Try again."). Stored as a hash in the Android Keystore.
- **Unlock:** "Hello, {name}", "Enter your PIN to continue." Wrong PIN: "{n} attempts left"; too many → "Too many wrong attempts. Sign in again." **Sign in as someone else**.
- **Erased:** "This phone was erased by your supervisor. Everything that was on it has been deleted." (after a remote erase, `lib/wipe.ts`, `POST /devices/status`).
- **Privacy notice** (`components/PrivacyNotice.tsx`): must be accepted at first sign-in and after each notice version change: **I have read this and agree** (`POST /me/consent`) or **I don't agree — sign out**.

### B2. Home — `index.tsx` (collector)
Greeting; **Shift** card: Not started / On shift (started at…), **Start shift** / **End shift** (confirm "End shift?"); tracking status ("Location tracking on · {n} points today · last {when}", or warnings "GPS is off", "Location needed", **Allow location all the time**, **Open settings**, **Keep tracking on**); **Work area** card (Inside/Outside, "You get an alert when you enter or leave it"); **Today's visits** (done/assigned) → **My points**; **My day**; **Messages ({n} new)**; **Sync** card (Up to date / waiting count, last successful sync, **Sync now**, "Syncing…"); **No network? Hand data to supervisor**; **Settings**; for supervisors a **Supervision** link → **My team**. Start shift requires location permission ("Start your shift before your first visit."). Data: local DB; sync via `lib/sync.ts`; tracking `lib/tracking.ts`.

### B3. My points — `points.tsx`
Map (`PointsMap`: assigned points coloured by status, the work area outline, my position) and list sorted by the day plan; **plan the day** (online: `POST /routes/day-plan` VROOM; offline: estimated order, labelled as such); "Nothing to plan" when no open points. Tap a point → B4.

### B4. Visit point — `point/[id].tsx`
Name, ID, type, area, note **From your supervisor**; **Where** (distance and direction; "Getting your location…"); **Walking route** (`GET /routes/to`, offline: straight line), **Open in Maps**; **Visit** actions: start the survey (B5), or mark **Not found / Refused / Skip** with a reason ("Reason needed"). Status changes are saved locally and synced (`assignment_updates`). "No survey form available yet. Sync to download forms."

### B5. Survey form — `form/[versionId].tsx`
Renders the published form with `packages/form-engine` and `components/Question.tsx` (text, numbers, single/multiple choice, dates/times, GPS point, photo via camera/gallery, barcode, notes, groups, repeats). **Autosaves a draft on every change**. **Finish and save** validates required/constraints ("Check your answers"), records start/end time, GPS position and accuracy, queues the submission and photos, marks the visit done. Errors: "Form not available", "Could not save". **Remove** a draft (confirm).

### B6. My day — `day.tsx`
Today's surveys (form, point, time); "No surveys yet."

### B7. Messages — `messages.tsx`
Inbox of supervisor questions about flagged work (reply with **Send explanation**) and messages both ways; **Message your supervisor**, **Send**; **Call** the supervisor; "Messages are sent when you have internet." Works offline (queued). API via sync (`messages`, `flag_replies`).

### B8. Settings — `settings.tsx`
Signed in as…; **Language** (English, Hausa, Yoruba, Igbo, Pidgin — "Words not translated yet are shown in English."); **Offline map**: **Download offline map** / **Download again** / **Delete offline map** ("Sync first: the map covers the area around your assigned points."); **Privacy**: **Read the privacy notice**; **Server** address (**Save server address**); **About this phone**; pending records/photos count; **Sign out** ("You will need internet to sign in again.").

### B9. Privacy — `privacy.tsx`
The privacy notice (same text as the web page).

### B10. Hand data to supervisor — `relay/send.tsx` (collector)
"Hand your work to your supervisor": **Show codes** shows animated QR codes containing the unsynced records **sealed with the collector's key** (`GET /me/relay-key`, ChaCha20-Poly1305) — the supervisor's phone can carry but not read or change them; records also stay on this phone until it syncs; **My supervisor has it**, **Cancel**.

### B11. Receive data from a collector — `relay/scan.tsx` (supervisor)
Camera permission ("Camera permission is needed to receive data."); **Start scanning** / **Stop**; progress (Waiting, Received, Sent, Refused, Unreadable data); **Scan another**. The bundle goes to the server with the supervisor's next sync (`relays` in `/sync/push`, max 20 per push).

### B12. My team — `team/index.tsx` (supervisor home)
Team at a glance (refreshes every minute while open): **Needs attention** (offline, idle, high flags), **Collectors** list (status, visits, flags) → B15; buttons **Live map**, **Flags**, **Messages**, **Receive data from a collector**, **Settings**; "No network in the field?" tip. API `GET /team/live`.

### B13. Live map — `team/map.tsx`
Map of collectors (refresh every 30 s), tap → **Details** / **Go to**. API `GET /team/live`.

### B14. Flags — `team/flags.tsx`
Flags for my teams, high first; filters **All open**, **High**, **Not looked at**. API `GET /flags`.

### B15. Collector — `team/[id].tsx`
Where they are, how their day is going; **Call**, **Go to** (B16), **Today's route (replay)** (B18), message box (**Send**, "Message queued … delivered at the next sync", "Too long"), **Spot check** (supervision checklist form), **Move points to another collector** (B19), **Work area** card (**Draw work area** / **Redraw work area** → B21, "No work area yet."), **Give points** (B20).

### B16. Go to collector — `team/go/[id].tsx`
Walking route from my position to their last known position (`GET /routes/between`), **Call**, **Refresh**; "No known position for this collector.", "Turn on GPS to get directions."

### B17. Flag — `team/flag/[id].tsx`
What was detected (evidence), **Their day**, **Go to collector**, and actions: **Acknowledge**, **Call**, **Send message**, **Ask collector to explain**, **Add note**, **Request revisit**, **I'll back-check**, **Spot check**, **Escalate to manager**, **Resolve**, **Dismiss**, **Reopen**; comment box ("needed for messages, notes, resolving"); **History**. API `GET /flags/{id}`, `POST /flags/{id}/actions`.

### B18. Route replay — `team/replay/[id].tsx`
Track on the map, numbered stops with dwell time, **Play/Pause** play head; "No synced track for this day yet." API `GET /collectors/{id}/day`.

### B19. Move points — `team/reassign/[id].tsx`
"Points not yet visited" (tick), **Give them to** (another collector in the same team), reason (optional, e.g. sick, area too large); needs a connection. API `POST /assignments/reassign`.

### B20. Give points — `team/assign/[id].tsx`
Pick **Free** / **With others** / All points (search, **Pick all shown**); moving someone else's points asks first ("Move points?"); started points never move; needs a connection. API `GET /assignments/overview`, `/visit-points`, `POST /assignments/bulk`.

### B21. Work area — `team/area/[id].tsx`
Tap the map at each corner, **Undo**, **Clear**, name, **Replace the current area**, give free points inside, **Save work area** (needs a connection). API `POST /work-areas` (source `phone`).

### Background behaviour (no screen)
- **Tracking** (`lib/tracking.ts`): foreground service with a persistent notification during shifts; interval 10 s moving / 90 s stationary (settings); flags mock locations; records device events (GPS off, permission lost, restarts); stops at **max shift hours** (12 h) automatically.
- **Work-area alerts** (`lib/workArea.ts`): local notifications on entering/leaving, repeat every 10 min while outside; 30 m tolerance band.
- **Heartbeat** every 3 minutes when online (`POST /heartbeat`); push notifications for messages, flags, assignments.
- **Sync** when online and on demand; photos uploaded after their submission.
