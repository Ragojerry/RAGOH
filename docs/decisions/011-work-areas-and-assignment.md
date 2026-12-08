# 011 — Work areas and point assignment

**Status:** accepted (8 Dec 2026)

**A work area belongs to one collector.** Each collector can have one or more polygons (`work_areas`, MultiPolygon in WGS84) in a project, optionally limited to dates. Areas per team were rejected: supervisors asked to split a team's ground between people, and the team area already exists (admin areas). Saving a new area can replace the collector's current one (default when drawing); uploads add unless asked to replace.

**Three ways in, one check.** Drawn on the dashboard, drawn on the supervisor's phone, or uploaded as a zipped shapefile (reprojected from its `.prj` with pyproj), GeoJSON or KML/KMZ (parsed with defusedxml). Everything goes through `to_multipolygon`: repaired with `make_valid`, coordinates must be lon/lat, at most 20,000 vertices and 5° across — a file in metres or a whole-country polygon is refused with a plain message rather than stored. Uploads always run as a check first (`dry_run`), showing per row the collector found, points inside and any problem; the collector comes from a `collector`/`username` column or one collector for the whole file.

**Assignment rules are the same everywhere.** `assign_points` is used by the dashboard (picked points, lasso, area), the phone and area saves: started or finished points never move; points open with someone else move only when the planner ticks "take from other collectors"; planners only touch points and collectors inside their own scope. Unassign removes pending assignments only. Every change is audited and the collector is notified.

**Alerts are computed on the phone.** The phone has its areas offline (sync snapshot) and checks each tracking fix: a notification on entering, on leaving, and again every 10 minutes while outside. A 30 m band (`edge_tolerance_m`) stops alerts flickering along the boundary on GPS noise. Working offline matters more than central control here — collectors often have no data. The server repeats the check on heartbeats (`work_area_presences`) and tells supervisors once per absence when a collector has been outside for 15 minutes on shift. All thresholds are in the project config (`work_area`).

**Flag R11 (survey outside area)** now uses the collector's own work area when they have one, and the team's area otherwise.
