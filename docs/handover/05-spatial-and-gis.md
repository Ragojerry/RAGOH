# 05 — Spatial data and GIS functionality

> Evidence labels: **[V]** verified in code · **[I]** inferred · **[C]** needs confirmation.

## 1. Coordinate reference system and coordinates [V]
- **One CRS everywhere: WGS84 longitude/latitude, EPSG:4326.** Every geometry column is declared with SRID 4326 (`backend/app/db/models.py`); GeoJSON in and out of the API is lon/lat (RFC 7946 order: `[lon, lat]`).
- The API and UI also expose plain `lat`/`lon` fields (e.g. visit points). Internally `services/geo.py` converts: `point_wkt(lon, lat)` → `POINT(lon lat)` with SRID 4326; `lonlat(geom)` back.
- **Distances are computed in Python with the haversine formula** (`services/stops.py: haversine_m`, mean Earth radius) — not with PostGIS geography — for stop detection, matching stops to points, base detection, work-area tolerance and flag rules. PostGIS is used for storage, spatial filters and GeoJSON output.
- Shapefile uploads in any projection are **reprojected to EPSG:4326** with pyproj using the `.prj` file (`services/work_areas.py`). Other uploads must already be lon/lat; work-area polygons with coordinates outside ±180/±90 are refused.
- Visit-point imports must fall inside a rough **Nigeria bounding box** (`RAGOH_COUNTRY_BBOX`, default lon 2.6–14.7, lat 4.2–13.9) to catch swapped lat/lon.

## 2. Geometry types and tables [V]

| Table.column | Geometry | Spatial index | Meaning |
|---|---|---|---|
| `admin_areas.geom` | MULTIPOLYGON | GIST | State/LGA/ward/settlement boundary (optional) |
| `visit_points.geom` | POINT | GIST | Place to visit |
| `work_areas.geom` | MULTIPOLYGON | — | Collector's work area |
| `gps_points.geom` | POINT | — (index on user_id, recorded_at) | Raw GPS fix; table partitioned by month |
| `stops.centroid` | POINT | GIST | Centre of a detected stop |
| `submissions.start_geom`, `end_geom` | POINT | GIST on end_geom | Where a form was opened / finished |
| `shifts.start_geom`, `end_geom` | POINT | — | Shift start/end positions |
| `heartbeats.geom` | POINT | — | Latest known position |
| `routes_planned.geometry` | LINESTRING | — | Planned walking route |

Points, lines (planned routes, GPS tracks in exports) and polygons (areas, work areas) are all supported. GeoJSON `geopoint` answers inside forms are stored inside `submissions.data` (JSON), not as geometry columns [I].

## 3. GPS implementation and accuracy handling (phone) [V]
- `apps/mobile/src/lib/tracking.ts`: Expo background location task in an Android **foreground service** (persistent notification) while a shift is active. Interval from project settings: `tracking.moving_interval_s` 10 s, `tracking.stationary_interval_s` 90 s; heartbeat every 180 s; automatic shift end after `tracking.max_shift_hours` 12 h.
- Each fix stores accuracy, altitude, speed, bearing, battery, provider, network type and **`is_mock`** (Android mock-location flag).
- Server side: fixes worse than `gps.max_accuracy_m` (50 m) are **kept but ignored** for stops and distance; jumps implying more than `gps.max_speed_mps` (40 m/s) are ignored for distance and raise rule **R7**; no fixes for `gps.gap_s` (600 s) during a shift = tracking gap (rule **R10** above 1,200 s).
- Mock locations raise rule **R8** (high).
- Phone clock drift is measured at each sync (`clock_offset_s`); more than 300 s raises **R13**.

## 4. Geofencing and spatial validation [V]
| Mechanism | Rule |
|---|---|
| Visit-point geofence | Per point `geofence_m`; default by type from settings: household 50 m, settlement 150 m, facility 100 m, school 100 m, other 75 m |
| Stop at a point | Stop within the point's geofence → `at_assigned_point`; within geofence × `stops.near_factor` (2.0) → `near_assigned_point`; otherwise `unassigned_location`; repeated long stops in the same place (≥ 30 min, ≥ 2 days, 100 m) → `base` (home) |
| Survey location | Rule **R1**: survey finished farther than geofence + `tolerance_m` (20 m) from its point (high) |
| Visit without presence | Rule **R6**: point marked done with no stop near it (high); **R5**: very short stop at a completed point |
| Work area | Phone checks each fix (point-in-polygon with holes, `lib/areaGeo.ts`) with a 30 m tolerance band; alerts on enter/leave; server checks heartbeats (`work_area_presence`) and alerts supervisors after 15 min outside; rule **R11** uses the collector's work area (union of active areas) or, if none, the team's area |
| Working hours | Rule **R12**: activity outside `07:00–18:00` (settings) |
| Uploaded polygons | Repaired with `make_valid`; must be Polygon/MultiPolygon; ≤ 20,000 vertices; ≤ 5° across; lon/lat range checked |

## 5. Spatial search and filtering [V]
| Use | How |
|---|---|
| Points in a map view | `GET /visit-points?bbox=minLon,minLat,maxLon,maxLat` → `ST_MakeEnvelope` filter |
| Area of a new/imported point | Smallest area whose boundary contains it: `ST_Contains(admin_areas.geom, point)` (`services/imports.py`) |
| Points inside a work area / KPI scope | `ST_Within(visit_points.geom, area)` |
| User scope | Not spatial: area **materialised path** prefix match (`admin_areas.path LIKE '/…/%'`) — see ADR 002 |
| Coverage map | Boundaries simplified with `ST_SimplifyPreserveTopology` and returned with `ST_AsGeoJSON` (`/map/areas.geojson`) |

## 6. Map rendering and basemaps [V]
| Where | Library | Basemap |
|---|---|---|
| Web dashboard | MapLibre GL JS 6 (`apps/web/src/components/MapView.tsx`) | OpenStreetMap raster tiles from `tile.openstreetmap.org` (needs internet; requires a Referer, which is why Caddy sends `Referrer-Policy: strict-origin-when-cross-origin`). Label fonts from the self-hosted map assets. |
| Phone | MapLibre React Native 11 (`PointsMap.tsx`, `TeamMap.tsx`) | Self-hosted **Protomaps PMTiles** vector map of FCT served at `/tiles/*` with style `/api/v1/map/style.json`; falls back to OSM tiles if the style is not prepared (404) |
| Offline (phone) | `lib/offlineMap.ts` | Downloads the tile region around the collector's assigned points; **Settings → Offline map** |

Map layers shown: collector positions and status, visit points by status, admin boundaries, coverage shading, work areas, actual track (solid), planned route (dashed), stops sized by dwell time.

## 7. Routing [V]
- **OSRM 5.27.1** with the **foot** profile on an OpenStreetMap extract of Nigeria clipped to FCT (built by `.github/workflows/routing-data.yml` monthly, stored in the S3 routing bucket, synced to `/opt/ragoh/data/osrm` at deploy).
- **VROOM 1.14** orders a day's visits (`POST /routes/day-plan`, service time 600 s, walking speed 4 km/h, priorities).
- Fallback when OSRM/VROOM are missing or time out (10 s): straight-line distances and haversine-based ordering, labelled as estimates. The phone also has an offline ordering (`packages/routing`: nearest neighbour + 2-opt).

## 8. Spatial data import and export formats [V]

| Direction | Data | Formats |
|---|---|---|
| Import | Admin boundaries | GeoJSON FeatureCollection (`code`, `name`, `level`, `parent_code`) |
| Import | Visit points | CSV, Excel (.xlsx), GeoJSON (Point features); Excel template `GET /visit-points/template.xlsx` |
| Import | Work areas | Zipped **Shapefile** (.zip with .shp/.shx/.dbf/.prj, any projection), **GeoJSON**, **KML**, **KMZ** (parsed with defusedxml) |
| Export | GPS tracks | GeoJSON LineString per collector per day, simplified to ~10 m, max 31 days (`/exports/tracks`) |
| Export | Submissions | GeoJSON points (end position) from Form data, plus lat/lon columns in CSV/XLSX |
| Export | Visit points, stops, flags | CSV / XLSX with lat/lon |
| Export | Boundaries, points (map layers) | GeoJSON (`/map/areas.geojson`, `/map/points.geojson`) |
| Push | Elasticsearch | `geo_point` fields in index templates (submissions, stops) |

Not supported: KML/Shapefile export, GPX, WMS/WFS services.

## 9. Spatial database extension [V]
PostGIS **3.4** (image `postgis/postgis:16-3.4`; version 3.4.2 seen in the local rebuild). Extension created by migration 0001. PostGIS adds the system views `geometry_columns` and `geography_columns`. Monthly partitions of `gps_points` are created by the database function `ragoh_ensure_gps_partition` (migration 0003) called from `services/tracking.py: ensure_partitions`.

## 10. Location permission management (phone) [V]
Requests foreground then **background ("Allow all the time")** location; Android permissions declared in `apps/mobile/app.json`: `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_LOCATION` (plus `CAMERA`, `POST_NOTIFICATIONS`; `RECORD_AUDIO` blocked). The Home screen shows a warning and an **Open settings** button when GPS is off or permission is missing; the phone logs `gps_off` / `no_permission` device events, visible to supervisors. Tracking only runs during shifts (privacy notice).

## 11. Lifecycle of a spatial record (example: a household visit) [V]
1. **Import** — the manager uploads `HH-0001, Household of Musa Ali, 9.0765, 7.3986`. Coordinates checked against the country box; `ST_Contains` finds the ward/LGA; geofence 50 m (household). Row in `visit_points` with `geom = POINT(7.3986 9.0765)` SRID 4326; optional assignment.
2. **Sync to phone** — `/sync/pull` sends the point (lat/lon) and the collector's work area (GeoJSON).
3. **Collection** — during the shift the phone stores GPS fixes locally (encrypted), shows the point on the map and a walking route. The survey records start/end time and position with accuracy.
4. **Upload** — `/sync/push` inserts `gps_points` (partition of the month, `ON CONFLICT DO NOTHING`), `submissions` (`start_geom`, `end_geom`), assignment status.
5. **Processing** — stop detection (radius 50 m, ≥ 180 s) on good-quality fixes → `stops` linked to the nearest point within its geofence; day summary (distance, time at points); rules R1, R5, R6, R7, R8, R10, R11… → `flags`.
6. **Review** — live map (latest `heartbeats.geom`), replay (`gps_points` + `stops` + `routes_planned`), coverage (points per area), flags with evidence (distances).
7. **Retrieval / export** — Exports (tracks GeoJSON, stops/points CSV/XLSX), Form data GeoJSON, BI feeds (lat/lon columns), Elasticsearch `geo_point`.
8. **Retention** — raw GPS deleted after 90 days (`retention.raw_gps_days`); stops and day summaries kept.

## 12. Examples from the code

Point validation on import (`backend/app/services/imports.py`):
```python
minx, miny, maxx, maxy = settings.country_bbox
...
def _smallest_area_containing(db, lon, lat):
    pt = func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326)
    areas = db.scalars(select(AdminArea).where(AdminArea.geom.is_not(None), func.ST_Contains(AdminArea.geom, pt))).all()
    return max(areas, key=lambda a: LEVEL_DEPTH[a.level]) if areas else None
```

Polygon normalisation (`backend/app/services/geo.py`):
```python
geom = shape(geometry)
if not geom.is_valid:
    geom = make_valid(geom)
if isinstance(geom, Polygon):
    geom = MultiPolygon([geom])
return WKTElement(geom.wkt, srid=4326)
```

Example SQL (read-only) to check spatial data:
```sql
-- points per area with coordinates
SELECT a.name, v.external_id, ST_Y(v.geom) AS lat, ST_X(v.geom) AS lon
FROM visit_points v LEFT JOIN admin_areas a ON a.id = v.admin_area_id
WHERE v.deleted_at IS NULL LIMIT 20;

-- points inside a collector's work area
SELECT v.external_id FROM visit_points v JOIN work_areas w ON ST_Within(v.geom, w.geom)
WHERE w.collector_id = '<uuid>' AND w.is_active;

-- GPS partitions that exist
SELECT inhrelid::regclass FROM pg_inherits WHERE inhparent = 'gps_points'::regclass;
```

## 13. How to validate spatial functionality after a restore
1. `/map/areas.geojson?level=lga` returns polygons; the Coverage map draws them.
2. Import the Excel template row (Document 03 A5) and check the point appears in the right area.
3. Upload a small zipped shapefile in a projected CRS (e.g. UTM 32N) as a work area and check it lands in FCT.
4. Run the backend tests `tests/test_tracking.py`, `test_flags.py`, `test_work_areas.py` (synthetic tracks with jitter, gaps, mock points).
5. After the routing-data workflow: `/api/v1/map/style.json` returns a style (not 404) and `/routes/to` answers with `"source": "osrm"`.
