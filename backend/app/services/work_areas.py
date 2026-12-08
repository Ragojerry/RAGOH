"""Collector work areas and point assignment.

- Reading area files: zipped shapefile (.shp/.dbf/.prj, any projection), GeoJSON or KML/KMZ.
- Assigning visit points to a collector (chosen points, or every point inside an area).
- Tracking whether a collector is inside their work area, to alert the supervisor once per
  absence (the phone alerts the collector itself, offline).
"""

from __future__ import annotations

import io
import json
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

import shapefile  # pyshp
from defusedxml import ElementTree as ET
from geoalchemy2.shape import from_shape, to_shape
from pyproj import CRS, Transformer
from shapely import make_valid
from shapely.errors import ShapelyError
from shapely.geometry import MultiPolygon, Point, Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models import (
    Assignment,
    AssignmentKind,
    AssignmentStatus,
    Role,
    Team,
    TeamMember,
    TeamRole,
    User,
    VisitPoint,
    WorkArea,
    WorkAreaPresence,
)
from app.services.push import notify, supervisors_of
from app.services.scope import visible_team_ids

OPEN = (AssignmentStatus.pending, AssignmentStatus.en_route, AssignmentStatus.arrived)
MAX_AREA_FILE_BYTES = 20 * 1024 * 1024
MAX_VERTICES = 20_000


class AreaFileError(ValueError):
    pass


# --- Geometry -------------------------------------------------------------------------
def to_multipolygon(geom: BaseGeometry) -> MultiPolygon:
    """Valid 2-D MultiPolygon in lon/lat, or AreaFileError."""
    if geom.is_empty:
        raise AreaFileError("empty shape")
    if geom.has_z:
        geom = transform(lambda x, y, z=None: (x, y), geom)
    if not geom.is_valid:
        geom = make_valid(geom)
    polys: list[Polygon] = []
    for g in getattr(geom, "geoms", [geom]):
        if isinstance(g, Polygon):
            polys.append(g)
        elif isinstance(g, MultiPolygon):
            polys.extend(g.geoms)
    if not polys:
        raise AreaFileError("not a polygon (points and lines cannot be work areas)")
    mp = MultiPolygon(polys)
    minx, miny, maxx, maxy = mp.bounds
    if not (
        -180 <= minx <= 180 and -90 <= miny <= 90 and -180 <= maxx <= 180 and -90 <= maxy <= 90
    ):
        raise AreaFileError("coordinates are not longitude/latitude (check the projection)")
    if sum(len(p.exterior.coords) for p in mp.geoms) > MAX_VERTICES:
        raise AreaFileError(f"too detailed (more than {MAX_VERTICES} corners) — simplify it first")
    if maxx - minx > 5 or maxy - miny > 5:
        raise AreaFileError("larger than about 500 km across — is this really one work area?")
    return mp


def geojson_of(area: WorkArea) -> dict[str, Any]:
    from shapely.geometry import mapping

    return dict(mapping(to_shape(area.geom)))


# --- Reading files --------------------------------------------------------------------
@dataclass
class ParsedArea:
    row: int
    props: dict[str, Any]
    geom: MultiPolygon | None = None
    error: str | None = None


def _shapefile_zip(content: bytes) -> list[ParsedArea]:
    try:
        z = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        raise AreaFileError("not a valid .zip file") from None
    names = {n.lower(): n for n in z.namelist() if not n.startswith("__MACOSX")}
    shp = next((n for n in names if n.endswith(".shp")), None)
    if shp is None:
        kml = next((n for n in names if n.endswith(".kml")), None)
        if kml:  # a KMZ
            return _kml(z.read(names[kml]))
        raise AreaFileError("the .zip has no .shp file — include the .shp, .shx, .dbf and .prj")
    base = shp[:-4]
    dbf = names.get(base + ".dbf")
    shx = names.get(base + ".shx")
    prj = names.get(base + ".prj")
    if dbf is None:
        raise AreaFileError("the .zip is missing the .dbf file (it holds the attributes)")
    reader = shapefile.Reader(
        shp=io.BytesIO(z.read(names[shp])),
        dbf=io.BytesIO(z.read(dbf)),
        shx=io.BytesIO(z.read(shx)) if shx else None,
    )
    to_lonlat = None
    if prj:
        try:
            crs = CRS.from_wkt(z.read(prj).decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001 - an unreadable .prj is reported, not fatal
            raise AreaFileError("the .prj file (projection) could not be read") from None
        if not crs.equals(CRS.from_epsg(4326), ignore_axis_order=True):
            to_lonlat = Transformer.from_crs(crs, CRS.from_epsg(4326), always_xy=True).transform
    fields = [f[0] for f in reader.fields[1:]]
    out = []
    for i, sr in enumerate(reader.iterShapeRecords(), start=1):
        props = {
            k: (v.strip() if isinstance(v, str) else v)
            for k, v in zip(fields, sr.record, strict=False)
        }
        try:
            g = shape(sr.shape.__geo_interface__)
            if to_lonlat:
                g = transform(to_lonlat, g)
            out.append(ParsedArea(i, props, to_multipolygon(g)))
        except (AreaFileError, ShapelyError, ValueError, AttributeError) as exc:
            out.append(ParsedArea(i, props, error=str(exc) or "unreadable shape"))
    return out


def _geojson(content: bytes) -> list[ParsedArea]:
    try:
        data = json.loads(content)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise AreaFileError("not valid GeoJSON") from None
    if data.get("type") == "Feature":
        feats = [data]
    elif data.get("type") == "FeatureCollection":
        feats = data.get("features") or []
    else:
        feats = [{"type": "Feature", "properties": {}, "geometry": data}]
    out = []
    for i, f in enumerate(feats, start=1):
        props = f.get("properties") or {}
        try:
            out.append(ParsedArea(i, props, to_multipolygon(shape(f.get("geometry")))))
        except (AreaFileError, ShapelyError, ValueError, AttributeError, TypeError) as exc:
            out.append(ParsedArea(i, props, error=str(exc) or "unreadable shape"))
    return out


def _kml(content: bytes) -> list[ParsedArea]:
    try:
        root = ET.fromstring(content)
    except (ET.ParseError, ValueError):
        raise AreaFileError("not valid KML") from None

    def local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1]

    def ring(el: ET.Element) -> list[tuple[float, float]]:
        txt = next((c.text for c in el.iter() if local(c.tag) == "coordinates"), "") or ""
        pts = []
        for tok in txt.split():
            parts = tok.split(",")
            if len(parts) >= 2:
                pts.append((float(parts[0]), float(parts[1])))
        return pts

    out = []
    marks = [el for el in root.iter() if local(el.tag) == "Placemark"]
    for i, pm in enumerate(marks, start=1):
        props: dict[str, Any] = {}
        for el in pm.iter():
            t = local(el.tag)
            if t == "name" and el.text:
                props["name"] = el.text.strip()
            elif t in ("Data", "SimpleData") and el.get("name"):
                val = (
                    el.text
                    if t == "SimpleData"
                    else next((c.text for c in el if local(c.tag) == "value"), None)
                )
                if val is not None:
                    props[el.get("name") or ""] = val.strip()
        polys = []
        for poly in (el for el in pm.iter() if local(el.tag) == "Polygon"):
            outer = next((el for el in poly if local(el.tag) == "outerBoundaryIs"), None)
            if outer is None:
                continue
            holes = [ring(h) for h in poly if local(h.tag) == "innerBoundaryIs"]
            polys.append(Polygon(ring(outer), [h for h in holes if len(h) >= 3]))
        if not polys:
            continue  # points / paths in the same KML are ignored
        try:
            out.append(ParsedArea(i, props, to_multipolygon(MultiPolygon(polys))))
        except (AreaFileError, ShapelyError, ValueError) as exc:
            out.append(ParsedArea(i, props, error=str(exc)))
    return out


def parse_area_file(content: bytes, filename: str) -> list[ParsedArea]:
    name = filename.lower()
    if len(content) > MAX_AREA_FILE_BYTES:
        raise AreaFileError("file larger than 20 MB")
    if name.endswith((".zip", ".kmz")):
        return _shapefile_zip(content)
    if name.endswith((".geojson", ".json")):
        return _geojson(content)
    if name.endswith(".kml"):
        return _kml(content)
    if name.endswith(".shp"):
        raise AreaFileError(
            "upload the shapefile as a .zip containing the .shp, .shx, .dbf and .prj files"
        )
    raise AreaFileError("use a zipped shapefile (.zip), GeoJSON (.geojson) or KML (.kml/.kmz)")


# --- Who may manage whom ----------------------------------------------------------------
def manageable_collector(db: Session, actor: User, collector_id: uuid.UUID) -> User | None:
    """Admins: any collector. Managers and supervisors: collectors in teams they can see."""
    u = db.get(User, collector_id)
    if u is None or u.role != Role.collector or u.organisation_id != actor.organisation_id:
        return None
    if actor.role == Role.admin:
        return u
    if actor.role not in (Role.manager, Role.supervisor):
        return None
    member = db.scalar(
        select(TeamMember.id).where(
            TeamMember.user_id == u.id,
            TeamMember.role_in_team == TeamRole.collector,
            TeamMember.active_to.is_(None),
            TeamMember.team_id.in_(visible_team_ids(db, actor)),
        )
    )
    return u if member else None


def collector_campaign(db: Session, collector_id: uuid.UUID) -> uuid.UUID | None:
    return db.scalar(
        select(Team.campaign_id)
        .join(TeamMember, TeamMember.team_id == Team.id)
        .where(TeamMember.user_id == collector_id, TeamMember.active_to.is_(None))
        .limit(1)
    )


def active_areas(db: Session, collector_id: uuid.UUID, day: date | None = None) -> list[WorkArea]:
    day = day or datetime.now(UTC).date()
    return list(
        db.scalars(
            select(WorkArea)
            .where(
                WorkArea.collector_id == collector_id,
                WorkArea.is_active.is_(True),
                or_(WorkArea.valid_from.is_(None), WorkArea.valid_from <= day),
                or_(WorkArea.valid_to.is_(None), WorkArea.valid_to >= day),
            )
            .order_by(WorkArea.created_at)
        )
    )


# --- Assigning points ----------------------------------------------------------------
@dataclass
class AssignReport:
    created: int = 0
    moved: int = 0
    already: int = 0
    skipped: list[dict[str, str]] = field(default_factory=list)
    moved_from: dict[uuid.UUID, int] = field(default_factory=dict)


def assign_points(
    db: Session,
    actor: User,
    collector: User,
    points: list[VisitPoint],
    planned_date: date | None,
    move_from_others: bool,
    note: str | None = None,
) -> AssignReport:
    """Give each point to `collector`. Points someone has started or finished stay put;
    points open with another collector move only if `move_from_others`."""
    rep = AssignReport()
    if not points:
        return rep
    now = datetime.now(UTC)
    existing: dict[uuid.UUID, list[Assignment]] = {}
    for a in db.scalars(
        select(Assignment).where(
            Assignment.visit_point_id.in_([p.id for p in points]),
            Assignment.kind == AssignmentKind.visit,
        )
    ):
        existing.setdefault(a.visit_point_id, []).append(a)
    names = dict(db.execute(select(User.id, User.full_name)).tuples().all()) if existing else {}
    for p in points:
        rows = existing.get(p.id, [])
        mine = [a for a in rows if a.collector_id == collector.id]
        done = [a for a in rows if a.status not in OPEN]
        open_other = [a for a in rows if a.collector_id != collector.id and a.status in OPEN]
        if any(a.status in OPEN for a in mine):
            if planned_date is not None:
                for a in mine:
                    if a.status in OPEN:
                        a.planned_date = planned_date
            rep.already += 1
        elif done:
            rep.skipped.append(
                {"point": p.external_id, "reason": f"already {done[0].status.value}"}
            )
        elif open_other and not move_from_others:
            who = names.get(open_other[0].collector_id, "another collector")
            rep.skipped.append({"point": p.external_id, "reason": f"assigned to {who}"})
        elif open_other:
            a = open_other[0]
            rep.moved_from[a.collector_id] = rep.moved_from.get(a.collector_id, 0) + 1
            a.collector_id = collector.id
            a.status = AssignmentStatus.pending
            a.status_changed_at = now
            a.status_reason = "Reassigned"
            a.assigned_by = actor.id
            if planned_date is not None:
                a.planned_date = planned_date
            rep.moved += 1
        else:
            db.add(
                Assignment(
                    visit_point_id=p.id,
                    collector_id=collector.id,
                    planned_date=planned_date,
                    assigned_by=actor.id,
                    note=note,
                )
            )
            rep.created += 1
    return rep


def unassign_points(
    db: Session, points: list[VisitPoint], collector_id: uuid.UUID | None
) -> tuple[int, list[dict[str, str]]]:
    """Remove open (not started) assignments of these points. Started/finished ones stay."""
    removed = 0
    skipped: list[dict[str, str]] = []
    if not points:
        return removed, skipped
    by_id = {p.id: p for p in points}
    stmt = select(Assignment).where(
        Assignment.visit_point_id.in_(list(by_id)), Assignment.kind == AssignmentKind.visit
    )
    if collector_id is not None:
        stmt = stmt.where(Assignment.collector_id == collector_id)
    for a in db.scalars(stmt):
        if a.status == AssignmentStatus.pending:
            db.delete(a)
            removed += 1
        elif a.status in OPEN:
            skipped.append(
                {"point": by_id[a.visit_point_id].external_id, "reason": "collector is on the way"}
            )
        else:
            skipped.append(
                {
                    "point": by_id[a.visit_point_id].external_id,
                    "reason": f"already {a.status.value}",
                }
            )
    return removed, skipped


def points_in_area(db: Session, area_geom: Any, campaign_id: uuid.UUID) -> list[VisitPoint]:
    return list(
        db.scalars(
            select(VisitPoint).where(
                VisitPoint.campaign_id == campaign_id,
                VisitPoint.deleted_at.is_(None),
                VisitPoint.geom.ST_Within(area_geom),
            )
        )
    )


def notify_assignment(db: Session, actor: User, collector: User, rep: AssignReport) -> None:
    n = rep.created + rep.moved
    if n:
        notify(
            db,
            collector.id,
            "reassign",
            "New points assigned",
            f"{actor.full_name} gave you {n} point{'s' if n > 1 else ''}. Sync to get them.",
            {"count": n},
        )
    for old, k in rep.moved_from.items():
        notify(
            db,
            old,
            "reassign",
            "Points moved",
            f"{k} of your point{'s' if k > 1 else ''} moved to a colleague.",
            {"count": k},
        )


# --- Presence (supervisor alert) ---------------------------------------------------------
def check_presence(
    db: Session,
    user: User,
    lat: float,
    lon: float,
    shift_active: bool,
    cfg: dict[str, Any],
    now: datetime,
) -> None:
    """Called on each heartbeat. Alerts the supervisor(s) once when a collector on shift has
    been outside all their work areas for `supervisor_after_min` minutes."""
    wa = cfg["work_area"]
    after = int(wa.get("supervisor_after_min") or 0)
    areas = active_areas(db, user.id, now.date())
    row = db.get(WorkAreaPresence, user.id)
    if not areas or not shift_active:
        if row is not None:
            db.delete(row)
        return
    tol_deg = float(wa.get("edge_tolerance_m", 30)) / 111_000
    pt = Point(lon, lat)
    inside = any(to_shape(a.geom).buffer(tol_deg).contains(pt) for a in areas)
    if row is None:
        db.add(WorkAreaPresence(user_id=user.id, inside=inside, since=now))
        return
    if row.inside != inside:
        row.inside, row.since, row.alerted_at = inside, now, None
        return
    if (
        not inside
        and after > 0
        and row.alerted_at is None
        and now - row.since >= timedelta(minutes=after)
    ):
        names = ", ".join(a.name for a in areas)
        mins = int((now - row.since).total_seconds() // 60)
        for sup in supervisors_of(db, user.id):
            notify(
                db,
                sup,
                "alert_outside_area",
                f"{user.full_name} is outside their work area",
                f"Outside {names} for {mins} min. Open RAGOH to see where they are.",
                {"collector_id": str(user.id)},
            )
        row.alerted_at = now


def area_row(
    collector_id: uuid.UUID, campaign_id: uuid.UUID, name: str, mp: MultiPolygon, **kw: Any
) -> WorkArea:
    return WorkArea(
        collector_id=collector_id,
        campaign_id=campaign_id,
        name=name[:200],
        geom=from_shape(mp, srid=4326),
        **kw,
    )
