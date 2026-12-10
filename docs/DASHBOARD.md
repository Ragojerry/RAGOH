# Supervisor web dashboard

Open the staging address in a browser on a laptop (e.g. `https://13-48-10-20.sslip.io`) and sign in with your RAGOH account. It is for **supervisors, managers and admins** — collectors use the phone app. You see only your own teams (supervisors) or your geography (managers).

You stay signed in until you close the browser tab. The dashboard shows people's locations, so sign out on shared computers.

## Pages
| Page | What it's for |
|---|---|
| **Live map** | Each collector's last position, coloured by status (moving / at a point / idle / no signal / off shift), refreshed every 30 s. Points: white = to visit, dark green = done, gray = not found or refused. Ward/LGA boundaries. Click a collector (map or list) for details, **Replay today**, open flags, call. |
| **Route replay** | Pick a collector and a day. The actual track (solid blue) plays back on a timeline (play/pause, 1–60 minutes per second); the route they planned on the phone is the dashed line. Stops are circles sized by time spent — click one for the time, duration, matched point and any survey filled there. Tiles: distance (vs planned), stops, time at points, visits, flags, risk. |
| **Team overview** | For any date range (up to 3 months): coverage, surveys, flags and spot checks; surveys per day and flags per day (each chart has a **Table** view); a sortable table comparing collectors — coverage, days worked, median interview time, average time at points, distance, flags per 100 surveys, highest risk score, spot checks. Click a row to replay that collector. |
| **Assignments** | Give visit points to collectors and set where each one works. **Points**: points are coloured by who holds them (white = nobody, gray = done); click points (a click within 10 px of a dot counts) or draw a **lasso** to pick them (or **All free**), or tick them in the **Points list** (search by name or ID; filter All / Not assigned / This collector's / Picked), choose a collector and **Assign**; tick *take from other collectors* to move points someone else has not started; **Take back** removes points not started yet. Managers and admins can also **+ New point** (click the map, name it, optionally give it to the chosen collector; the ID is made automatically if left empty), **edit** a single picked point (name, type, **Move on map**), **Remove picked point(s)** (points being visited right now stay; visits already made stay in the records), and **Upload points** from Excel (.xlsx), CSV or GeoJSON — **Download a template**, fill it, **Check file**, then **Upload**. **Work areas**: draw an area for a collector (click each corner) and optionally give them every free point inside; or **upload** a zipped shapefile, GeoJSON or KML with a `collector` (username) column — **Check file** first, then **Import**. The table lists areas with Pick / Assign / Rename / Remove. Collectors' phones alert them when they enter or leave their area, and you are told if they stay outside for 15 minutes. |
| **Coverage** | Visited vs not visited points by ward or LGA (map shaded by % visited, and a table, lowest first), and supervision coverage: which collectors had no spot check in the period. Falls back to LGAs when no ward boundaries are loaded. |
| **Flags** | All flags, high first, filtered by status, severity, collector and date. Click one for the evidence, a link to replay that day, the history, and actions: acknowledge, ask the collector to explain (appears on their phone), message, note, log a call, request a revisit, assign a back-check (to yourself or a team member), escalate, resolve or dismiss (with a comment). |
| **Exports** | Surveys and checklists (one column per answer), stops, flags, visit points (CSV or Excel), and GPS tracks (GeoJSON for QGIS/ArcGIS). Filter by dates, team and area. Every export is recorded in the audit log. |

## Admin (admins and managers)
Everything needed to set up and run a project, without the API page. Every change is recorded in the audit log.

| Tab | What you can do |
|---|---|
| **Projects** | Create a project (admins), edit its name, type, dates, working hours and whether it is active. **Settings**: every tunable the phones and server use — geofence by point type, tracking intervals, stop detection, GPS quality, live-map thresholds, supervisor alerts, risk score, retention, privacy notice version, and each abnormal-behaviour flag (on/off, severity, its thresholds). Changed values are highlighted with the default next to them; only changes are stored, so later improvements to the defaults still reach the project. Integrations stay on their own page. |
| **Users** | Search and filter people; create an account (the app suggests an easy-to-read password and shows it once), put a collector or supervisor straight into a team, choose the app language, set which areas a manager looks after. Edit details, **reset a password** (signs them out everywhere), **disable** an account (keeps their data). Managers can manage collectors and supervisors in their own areas only. |
| **Teams** | Create a team in an area, rename it or move it, add and remove the supervisor and collectors. Removing someone keeps their history. |
| **Forms** | Upload an XLSForm: it is **checked first** and you see every question (types, required, skip logic, choices) before you press **Publish to phones**. Version history with a preview and the original `.xlsx` for each version; switch a form off and phones stop offering it at their next sync. |
| **Areas & points** | The area tree; import official boundaries (GeoJSON) or add an area by hand (admins). Upload visit points (CSV, Excel or GeoJSON): **Check file** shows what would be created, updated and any rows with problems, then **Import**. Points are shown on a map and in a table, filterable by area. |

Order for a new project: Projects → Areas & points (boundaries) → Users → Teams → Forms → Areas & points (visit points).

## For developers
- Code: `apps/web` (React + TypeScript + Vite, MapLibre GL, TanStack Table; charts are small SVG components in `src/components/charts.tsx`).
- Run locally against a local API: `cd backend && uv run uvicorn app.main:app` then `cd apps/web && pnpm dev` (proxies `/api` to `http://localhost:8000`; set `RAGOH_API=https://<host>` to use staging instead).
- Tests: `pnpm --filter @ragoh/web test`; build: `pnpm --filter @ragoh/web build`.
- Hosting: the deploy builds it and Caddy serves it at the site root; `/api`, `/docs`, `/tiles`, `/map-assets` are unchanged (see `deploy/staging/Caddyfile`).
- The base map uses the self-hosted FCT map when the Routing data workflow has run, otherwise OpenStreetMap tiles.
