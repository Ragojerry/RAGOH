"""Work areas: draw/upload, assign points, sync to phones, supervisor alert, R11."""

import io
import json
import zipfile
from datetime import UTC, datetime, timedelta

import shapefile
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Assignment, Notification, PointType, VisitPoint
from app.services.geo import point_wkt
from tests.conftest import auth

API = "/api/v1"


def box(minx: float, miny: float, maxx: float, maxy: float) -> dict:  # type: ignore[type-arg]
    return {
        "type": "Polygon",
        "coordinates": [[[minx, miny], [maxx, miny], [maxx, maxy], [minx, maxy], [minx, miny]]],
    }


def points(db: Session, world: dict, n: int = 4) -> list[VisitPoint]:  # type: ignore[type-arg]
    out = []
    for i in range(n):  # P0, P1 at lon 7.10/7.11 (west); P2, P3 at 7.30/7.31 (east), all in LGA A
        lon = 7.1 + i / 100 if i < 2 else 7.28 + i / 100
        p = VisitPoint(
            campaign_id=world["campaign"].id, external_id=f"P{i}", name=f"Point {i}",
            type=PointType.household, admin_area_id=world["lga_a"].id,
            geom=point_wkt(lon, 8.2), geofence_m=50,
        )  # fmt: skip
        db.add(p)
        out.append(p)
    db.flush()
    return out


WEST = box(7.05, 8.1, 7.2, 8.3)


def test_supervisor_draws_area_and_assigns_points_inside(
    client: TestClient, world: dict, db: Session
) -> None:
    pts = points(db, world)
    h = auth(client, "sup_a")
    r = client.post(
        f"{API}/work-areas",
        json={"collector_id": str(world["col_a"].id), "name": "West block", "geometry": WEST,
              "source": "phone", "assign_points": True},
        headers=h,
    )  # fmt: skip
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["area"]["points_inside"] == 2 and body["assigned"]["created"] == 2
    held = set(
        db.scalars(
            select(Assignment.visit_point_id).where(Assignment.collector_id == world["col_a"].id)
        )
    )
    assert held == {pts[0].id, pts[1].id}
    # Not for a collector in another team.
    r = client.post(
        f"{API}/work-areas",
        json={"collector_id": str(world["col_b"].id), "name": "X", "geometry": WEST},
        headers=h,
    )
    assert r.status_code == 404
    # The collector sees their area in the sync; the supervisor sees it too.
    snap = client.get(f"{API}/sync/pull", headers=auth(client, "col_a")).json()
    assert [a["name"] for a in snap["work_areas"]] == ["West block"]
    assert snap["work_areas"][0]["geometry"]["type"] == "MultiPolygon"
    snap = client.get(f"{API}/sync/pull", headers=h).json()
    assert "West block" in [a["name"] for a in snap["work_areas"]]


def test_bad_shapes_are_refused(client: TestClient, world: dict) -> None:
    h = auth(client, "manager_a")
    line = {"type": "LineString", "coordinates": [[7.1, 8.1], [7.2, 8.2]]}
    projected = box(330000, 900000, 340000, 910000)
    for g in (line, projected, {"type": "Nonsense"}):
        r = client.post(
            f"{API}/work-areas",
            json={"collector_id": str(world["col_a"].id), "name": "Bad", "geometry": g},
            headers=h,
        )
        assert r.status_code == 422, g


def test_bulk_assign_move_and_unassign(client: TestClient, world: dict, db: Session) -> None:
    pts = points(db, world)
    ids = [str(p.id) for p in pts]
    admin = auth(client, "admin")
    r = client.post(f"{API}/assignments/bulk", json={"collector_id": str(world["col_a"].id), "visit_point_ids": ids[:3], "planned_date": "2026-12-09"}, headers=admin)  # fmt: skip
    assert r.json()["created"] == 3
    # Assigning to someone else without "move" skips points that are already taken…
    r = client.post(f"{API}/assignments/bulk", json={"collector_id": str(world["col_b"].id), "visit_point_ids": ids}, headers=admin)  # fmt: skip
    assert r.json()["created"] == 1 and len(r.json()["skipped"]) == 3
    # …and with "move" they change hands.
    r = client.post(f"{API}/assignments/bulk", json={"collector_id": str(world["col_b"].id), "visit_point_ids": ids[:2], "move_from_others": True}, headers=admin)  # fmt: skip
    assert r.json()["moved"] == 2
    ov = {o["visit_point_id"]: o["collector_id"] for o in client.get(f"{API}/assignments/overview", params={"campaign_id": str(world["campaign"].id)}, headers=admin).json()}  # fmt: skip
    assert ov[ids[0]] == str(world["col_b"].id) and ov[ids[2]] == str(world["col_a"].id)
    notes = db.scalars(
        select(Notification.title).where(Notification.user_id == world["col_a"].id)
    ).all()
    assert "Points moved" in notes
    # Managers cannot take back points held by a collector outside their teams.
    r = client.post(f"{API}/assignments/unassign", json={"visit_point_ids": ids}, headers=auth(client, "manager_a"))  # fmt: skip
    assert r.json()["removed"] == 1  # only P2, held by col_a (Team A)
    r = client.post(f"{API}/assignments/unassign", json={"visit_point_ids": ids}, headers=admin)
    assert r.json()["removed"] == 3


def test_collectors_cannot_plan(client: TestClient, world: dict, db: Session) -> None:
    pts = points(db, world, 1)
    h = auth(client, "col_a")
    r = client.post(f"{API}/assignments/bulk", json={"collector_id": str(world["col_a"].id), "visit_point_ids": [str(pts[0].id)]}, headers=h)  # fmt: skip
    assert r.status_code == 403


def _zip_shapefile() -> bytes:
    shp, shx, dbf = io.BytesIO(), io.BytesIO(), io.BytesIO()
    w = shapefile.Writer(shp=shp, shx=shx, dbf=dbf, shapeType=shapefile.POLYGON)
    w.field("NAME", "C", 40)
    w.field("COLLECTOR", "C", 40)
    # Projected (UTM 32N, metres): a box around lon 7.1, lat 8.2
    w.poly(
        [[(290000, 905000), (300000, 905000), (300000, 912000), (290000, 912000), (290000, 905000)]]
    )
    w.record("West block", "col_a")
    w.poly([[(290000, 905000), (300000, 905000), (300000, 912000), (290000, 905000)]])
    w.record("Somebody else's", "nobody")
    w.close()
    prj = (
        'PROJCS["WGS 84 / UTM zone 32N",GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],'
        'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
        'PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",9],PARAMETER["scale_factor",0.9996],'
        'PARAMETER["false_easting",500000],PARAMETER["false_northing",0],UNIT["metre",1]]'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("areas.shp", shp.getvalue())
        z.writestr("areas.shx", shx.getvalue())
        z.writestr("areas.dbf", dbf.getvalue())
        z.writestr("areas.prj", prj)
    return buf.getvalue()


def test_import_zipped_shapefile_reprojects_and_checks_first(
    client: TestClient, world: dict, db: Session
) -> None:
    points(db, world)
    h = auth(client, "manager_a")
    data = {"campaign_id": str(world["campaign"].id), "assign_points": "true"}
    files = {"file": ("areas.zip", _zip_shapefile())}
    r = client.post(
        f"{API}/work-areas/import", data={**data, "dry_run": "true"}, files=files, headers=h
    )
    assert r.status_code == 200, r.text
    rep = r.json()
    assert rep["collector_field"] == "COLLECTOR"
    ok, bad = rep["rows"]
    assert ok["collector"] == "col_a" and ok["error"] is None and ok["points_inside"] == 2
    x, y = ok["geometry"]["coordinates"][0][0][0]
    assert 7.0 < x < 7.2 and 8.1 < y < 8.3  # reprojected to lon/lat
    assert "not found" in bad["error"]
    assert client.get(f"{API}/work-areas", headers=h).json() == []  # nothing saved yet
    r = client.post(
        f"{API}/work-areas/import", data={**data, "dry_run": "false"}, files=files, headers=h
    )
    assert r.json()["created"] == 1 and r.json()["assigned"]["created"] == 2
    assert [a["source"] for a in client.get(f"{API}/work-areas", headers=h).json()] == ["upload"]


def test_import_geojson_and_kml(client: TestClient, world: dict) -> None:
    h = auth(client, "admin")
    data = {
        "campaign_id": str(world["campaign"].id),
        "collector_id": str(world["col_a"].id),
        "dry_run": "true",
    }
    fc = {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {"ward": "W1"}, "geometry": WEST}],
    }
    r = client.post(f"{API}/work-areas/import", data=data, files={"file": ("a.geojson", json.dumps(fc).encode())}, headers=h)  # fmt: skip
    assert r.status_code == 200 and r.json()["rows"][0]["error"] is None
    kml = b"""<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><Placemark>
      <name>Ward 3</name><Polygon><outerBoundaryIs><LinearRing><coordinates>
      7.05,8.1,0 7.2,8.1,0 7.2,8.3,0 7.05,8.3,0 7.05,8.1,0</coordinates></LinearRing></outerBoundaryIs></Polygon>
      </Placemark></Document></kml>"""
    r = client.post(
        f"{API}/work-areas/import", data=data, files={"file": ("a.kml", kml)}, headers=h
    )
    assert r.status_code == 200 and r.json()["rows"][0]["name"] == "Ward 3"
    r = client.post(
        f"{API}/work-areas/import", data=data, files={"file": ("a.shp", b"x")}, headers=h
    )
    assert r.status_code == 422 and ".zip" in r.json()["detail"]


def test_supervisor_alerted_once_when_collector_stays_outside(
    client: TestClient, world: dict, db: Session
) -> None:
    sup = auth(client, "sup_a")
    client.post(f"{API}/work-areas", json={"collector_id": str(world["col_a"].id), "name": "West block", "geometry": WEST}, headers=sup)  # fmt: skip
    col = auth(client, "col_a")
    t0 = datetime.now(UTC) - timedelta(minutes=40)

    def beat(lon: float, minutes: int) -> None:
        from app.db.models import WorkAreaPresence

        r = client.post(
            f"{API}/heartbeat",
            json={"device_id": "00000000-0000-0000-0000-000000000001", "lat": 8.2, "lon": lon,
                  "shift_active": True, "recorded_at": (t0 + timedelta(minutes=minutes)).isoformat()},
            headers=col,
        )  # fmt: skip
        assert r.status_code == 200, r.text
        row = db.get(WorkAreaPresence, world["col_a"].id)
        if row is not None and minutes:  # pretend the time passed
            db.refresh(row)

    beat(7.1, 0)  # inside
    beat(7.4, 0)  # outside, just now
    sup_alerts = lambda: db.scalars(  # noqa: E731
        select(Notification).where(
            Notification.user_id == world["sup_a"].id, Notification.kind == "alert_outside_area"
        )
    ).all()
    assert sup_alerts() == []
    from app.db.models import WorkAreaPresence

    row = db.get(WorkAreaPresence, world["col_a"].id)
    assert row is not None and row.inside is False
    row.since = datetime.now(UTC) - timedelta(minutes=20)  # outside for 20 min (> 15)
    db.flush()
    beat(7.4, 1)
    beat(7.4, 2)
    assert len(sup_alerts()) == 1  # once per absence
    beat(7.1, 3)  # back inside resets
    assert db.get(WorkAreaPresence, world["col_a"].id).inside is True  # type: ignore[union-attr]


def test_edit_and_switch_off_area(client: TestClient, world: dict) -> None:
    h = auth(client, "manager_a")
    a = client.post(f"{API}/work-areas", json={"collector_id": str(world["col_a"].id), "name": "A", "geometry": WEST}, headers=h).json()["area"]  # fmt: skip
    r = client.patch(f"{API}/work-areas/{a['id']}", json={"name": "B", "valid_from": "2026-12-01", "valid_to": "2026-12-31"}, headers=h)  # fmt: skip
    assert r.status_code == 200 and r.json()["name"] == "B"
    r = client.patch(f"{API}/work-areas/{a['id']}", json={"valid_from": "2027-01-15"}, headers=h)
    assert r.status_code == 422
    assert client.delete(f"{API}/work-areas/{a['id']}", headers=h).status_code == 204
    assert client.get(f"{API}/work-areas", headers=h).json() == []
    # Replacing: a new area with replace_existing switches the others off.
    client.post(f"{API}/work-areas", json={"collector_id": str(world["col_a"].id), "name": "C", "geometry": WEST}, headers=h)  # fmt: skip
    client.post(f"{API}/work-areas", json={"collector_id": str(world["col_a"].id), "name": "D", "geometry": WEST, "replace_existing": True}, headers=h)  # fmt: skip
    assert [x["name"] for x in client.get(f"{API}/work-areas", headers=h).json()] == ["D"]
