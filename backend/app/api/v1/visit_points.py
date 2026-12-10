import re
import uuid
from datetime import UTC, date, datetime

from fastapi import APIRouter, Form, HTTPException, Query, Response, UploadFile, status
from geoalchemy2.shape import from_shape
from pydantic import BaseModel, Field
from shapely.geometry import Point as ShapelyPoint
from sqlalchemy import func, select

from app.core.deps import DB, CurrentUser, ManagerOrAdmin, StaffUser
from app.db.models import (
    AdminArea,
    Assignment,
    AssignmentStatus,
    Campaign,
    PointType,
    Role,
    User,
    VisitPoint,
)
from app.schemas import AssignmentOut, ImportReport, VisitPointOut, VisitPointPage
from app.services.audit import audit
from app.services.geo import lonlat
from app.services.imports import (
    ImportFileError,
    _smallest_area_containing,
    geofence_for,
    import_visit_points,
    parse_rows,
)
from app.services.scope import allowed_area_paths, area_filter

router = APIRouter(tags=["visit points"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def point_out(p: VisitPoint) -> VisitPointOut:
    lon, lat = lonlat(p.geom)
    return VisitPointOut(
        id=p.id,
        campaign_id=p.campaign_id,
        external_id=p.external_id,
        name=p.name,
        type=p.type,
        admin_area_id=p.admin_area_id,
        lat=lat,
        lon=lon,
        geofence_m=p.geofence_m,
        priority=p.priority,
        window_start=p.window_start,
        window_end=p.window_end,
        attributes=p.attributes or {},
    )


def _scoped_points(db: DB, user: User):  # type: ignore[no-untyped-def]
    """Visit points the user may see. Points with no area are visible to admins only."""
    stmt = select(VisitPoint).where(VisitPoint.deleted_at.is_(None))
    if user.role == Role.admin:
        return stmt
    return stmt.join(AdminArea, AdminArea.id == VisitPoint.admin_area_id).where(
        area_filter(db, user, AdminArea.path)
    )


@router.get("/visit-points", response_model=VisitPointPage)
def list_points(
    db: DB,
    user: StaffUser,
    campaign_id: uuid.UUID | None = None,
    admin_area_id: uuid.UUID | None = None,
    type: PointType | None = None,  # noqa: A002
    bbox: str | None = Query(None, description="minLon,minLat,maxLon,maxLat"),
    limit: int = Query(500, ge=1, le=5000),
    offset: int = Query(0, ge=0),
) -> VisitPointPage:
    stmt = _scoped_points(db, user)
    if campaign_id:
        stmt = stmt.where(VisitPoint.campaign_id == campaign_id)
    if admin_area_id:
        area = db.get(AdminArea, admin_area_id)
        if area is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Area not found")
        sub = select(AdminArea.id).where(AdminArea.path.startswith(area.path, autoescape=True))
        stmt = stmt.where(VisitPoint.admin_area_id.in_(sub))
    if type:
        stmt = stmt.where(VisitPoint.type == type)
    if bbox:
        try:
            minx, miny, maxx, maxy = (float(v) for v in bbox.split(","))
        except ValueError:
            raise HTTPException(422, "bbox must be minLon,minLat,maxLon,maxLat") from None
        stmt = stmt.where(
            VisitPoint.geom.intersects(func.ST_MakeEnvelope(minx, miny, maxx, maxy, 4326))
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(VisitPoint.external_id).limit(limit).offset(offset))
    return VisitPointPage(total=total, items=[point_out(p) for p in rows])


TEMPLATE_COLUMNS = [
    (
        "external_id",
        "Required. Your ID for the point, unique in the project. Same ID again = update.",
    ),
    ("name", "Required. What collectors see, e.g. the household head or place name."),
    ("lat", "Required. Latitude in decimal degrees, e.g. 9.0765"),
    ("lon", "Required. Longitude in decimal degrees, e.g. 7.3986"),
    ("type", "Optional. household, settlement, facility, school or other (default household)."),
    ("collector", "Optional. Username of the collector to give the point to."),
    ("planned_date", "Optional. Day to visit, YYYY-MM-DD."),
    ("priority", "Optional. 0-100, higher is visited first."),
    ("geofence_m", "Optional. How close (metres) the collector must be. Default depends on type."),
    ("admin_area_code", "Optional. Area code; left empty, the area is found from lat/lon."),
]


@router.get("/visit-points/template.xlsx")
def points_template(user: StaffUser) -> Response:
    """An Excel template for uploading visit points."""
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Points"
    ws.append([c for c, _ in TEMPLATE_COLUMNS])
    ws.append(["HH-0001", "Household of Musa Ali", 9.0765, 7.3986, "household", "", "", 0, "", ""])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0F5132")
    for col, width in zip("ABCDEFGHIJ", [14, 30, 11, 11, 12, 14, 13, 9, 11, 16], strict=True):
        ws.column_dimensions[col].width = width
    ws.freeze_panes = "A2"
    help_ws = wb.create_sheet("Help")
    help_ws.append(["Column", "What to put"])
    for c, h in TEMPLATE_COLUMNS:
        help_ws.append([c, h])
    help_ws.append([])
    help_ws.append(["", "Only the first sheet (Points) is read. Delete the example row first."])
    help_ws.column_dimensions["A"].width = 16
    help_ws.column_dimensions["B"].width = 90
    for cell in help_ws[1]:
        cell.font = Font(bold=True)
    buf = io.BytesIO()
    wb.save(buf)
    return Response(
        buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="visit-points-template.xlsx"'},
    )


@router.get("/visit-points/{point_id}", response_model=VisitPointOut)
def get_point(point_id: uuid.UUID, db: DB, user: StaffUser) -> VisitPointOut:
    p = db.scalar(_scoped_points(db, user).where(VisitPoint.id == point_id))
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Visit point not found")
    return point_out(p)


@router.post("/visit-points/import", response_model=ImportReport)
async def import_points(
    db: DB,
    user: ManagerOrAdmin,
    file: UploadFile,
    campaign_id: uuid.UUID = Form(...),
    dry_run: bool = Form(False),
) -> ImportReport:
    """Upload CSV, XLSX or GeoJSON. With dry_run=true nothing is saved; you get the report only."""
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or campaign.organisation_id != user.organisation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Campaign not found")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "File larger than 20 MB")
    try:
        rows = parse_rows(file.filename or "", content)
        report = import_visit_points(db, campaign, rows, user)
    except ImportFileError as exc:
        raise HTTPException(422, str(exc)) from None

    if dry_run:
        db.rollback()
        return report
    audit(
        db,
        "visit_point_import",
        actor_id=user.id,
        entity="campaign",
        entity_id=campaign.id,
        details={
            "file": file.filename,
            **report.model_dump(exclude={"errors"}),
            "errors": len(report.errors),
        },
    )
    db.commit()
    return report


@router.get("/me/assignments", response_model=list[AssignmentOut])
def my_assignments(
    db: DB, user: CurrentUser, planned_date: date | None = None
) -> list[AssignmentOut]:
    stmt = (
        select(Assignment, VisitPoint)
        .join(VisitPoint, VisitPoint.id == Assignment.visit_point_id)
        .where(Assignment.collector_id == user.id, VisitPoint.deleted_at.is_(None))
        .order_by(VisitPoint.priority.desc(), VisitPoint.external_id)
    )
    if planned_date is not None:
        stmt = stmt.where(
            (Assignment.planned_date == planned_date) | Assignment.planned_date.is_(None)
        )
    return [
        AssignmentOut(
            id=a.id,
            collector_id=a.collector_id,
            planned_date=a.planned_date,
            status=a.status,
            visit_point=point_out(p),
        )
        for a, p in db.execute(stmt)
    ]


# --- Add, edit and remove single points (dashboard Assignments page) ----------------------
STARTED = (AssignmentStatus.en_route, AssignmentStatus.arrived, AssignmentStatus.in_progress)


class PointIn(BaseModel):
    campaign_id: uuid.UUID
    name: str = Field(min_length=1, max_length=200)
    external_id: str | None = Field(default=None, max_length=100)
    type: PointType = PointType.household
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    geofence_m: int | None = Field(default=None, ge=5, le=5000)
    priority: int = Field(default=0, ge=0, le=100)
    collector_id: uuid.UUID | None = None
    planned_date: date | None = None


class PointPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    type: PointType | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    geofence_m: int | None = Field(default=None, ge=5, le=5000)
    priority: int | None = Field(default=None, ge=0, le=100)


class PointsDeleteIn(BaseModel):
    visit_point_ids: list[uuid.UUID] = Field(min_length=1, max_length=5000)


class PointsDeleteOut(BaseModel):
    removed: int
    skipped: list[dict[str, str]]


def _area_for(db: DB, user: User, lon: float, lat: float) -> AdminArea | None:
    """The area a point at lon/lat falls in; non-admins may only place points in their areas."""
    area = _smallest_area_containing(db, lon, lat)
    paths = allowed_area_paths(db, user)
    if paths is not None and (area is None or not any(area.path.startswith(p) for p in paths)):
        raise HTTPException(422, "That place is outside the areas you manage.")
    return area


def _next_external_id(db: DB, campaign_id: uuid.UUID) -> str:
    taken = set(
        db.scalars(
            select(VisitPoint.external_id).where(
                VisitPoint.campaign_id == campaign_id, VisitPoint.external_id.like("PT-%")
            )
        )
    )
    nums = [int(m.group(1)) for t in taken if (m := re.fullmatch(r"PT-(\d+)", t))]
    n = max(nums, default=0) + 1
    while f"PT-{n:05d}" in taken:
        n += 1
    return f"PT-{n:05d}"


def _own_campaign(db: DB, user: User, campaign_id: uuid.UUID) -> Campaign:
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or campaign.organisation_id != user.organisation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Campaign not found")
    return campaign


def _editable_point(db: DB, user: User, point_id: uuid.UUID) -> VisitPoint:
    p = db.scalar(_scoped_points(db, user).where(VisitPoint.id == point_id))
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Visit point not found")
    campaign = db.get(Campaign, p.campaign_id)
    if campaign is None or campaign.organisation_id != user.organisation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Visit point not found")
    return p


@router.post("/visit-points", response_model=VisitPointOut, status_code=201)
def create_point(body: PointIn, db: DB, user: ManagerOrAdmin) -> VisitPointOut:
    """Add one visit point (e.g. clicked on the map), optionally giving it to a collector."""
    from app.services.work_areas import assign_points, manageable_collector, notify_assignment

    campaign = _own_campaign(db, user, body.campaign_id)
    area = _area_for(db, user, body.lon, body.lat)
    ext = (body.external_id or "").strip() or _next_external_id(db, campaign.id)
    existing = db.scalar(
        select(VisitPoint).where(
            VisitPoint.campaign_id == campaign.id, VisitPoint.external_id == ext
        )
    )
    if existing is not None and existing.deleted_at is None:
        raise HTTPException(409, f"A point with ID {ext} already exists in this project.")
    p = existing or VisitPoint(campaign_id=campaign.id, external_id=ext, attributes={})
    p.name = body.name.strip()
    p.type = body.type
    p.geom = from_shape(ShapelyPoint(body.lon, body.lat), srid=4326)
    p.admin_area_id = area.id if area else None
    p.geofence_m = body.geofence_m or geofence_for(body.type.value, campaign.config)
    p.priority = body.priority
    p.deleted_at = None
    if existing is None:
        db.add(p)
    db.flush()
    if body.collector_id:
        collector = manageable_collector(db, user, body.collector_id)
        if collector is None:
            raise HTTPException(404, "Collector not found")
        rep = assign_points(db, user, collector, [p], body.planned_date, False)
        notify_assignment(db, user, collector, rep)
    audit(
        db,
        "visit_point_create",
        actor_id=user.id,
        entity="visit_point",
        entity_id=p.id,
        details={
            "external_id": ext,
            "name": p.name,
            "lat": body.lat,
            "lon": body.lon,
            "collector_id": str(body.collector_id) if body.collector_id else None,
        },
    )
    db.commit()
    return point_out(p)


@router.patch("/visit-points/{point_id}", response_model=VisitPointOut)
def update_point(
    point_id: uuid.UUID, body: PointPatch, db: DB, user: ManagerOrAdmin
) -> VisitPointOut:
    p = _editable_point(db, user, point_id)
    changes = body.model_dump(exclude_unset=True)
    if ("lat" in changes) != ("lon" in changes):
        raise HTTPException(422, "Give both lat and lon to move a point.")
    if body.name is not None:
        p.name = body.name.strip()
    if body.type is not None:
        p.type = body.type
    if body.geofence_m is not None:
        p.geofence_m = body.geofence_m
    if body.priority is not None:
        p.priority = body.priority
    if body.lat is not None and body.lon is not None:
        area = _area_for(db, user, body.lon, body.lat)
        p.geom = from_shape(ShapelyPoint(body.lon, body.lat), srid=4326)
        p.admin_area_id = area.id if area else None
    audit(
        db,
        "visit_point_update",
        actor_id=user.id,
        entity="visit_point",
        entity_id=p.id,
        details={k: str(v) for k, v in changes.items()},
    )
    db.commit()
    return point_out(p)


@router.post("/visit-points/delete", response_model=PointsDeleteOut)
def delete_points(body: PointsDeleteIn, db: DB, user: ManagerOrAdmin) -> PointsDeleteOut:
    """Remove points. Points a collector is visiting right now stay. Visits already made are
    kept in the records; open (not started) assignments are cancelled."""
    points = list(
        db.scalars(_scoped_points(db, user).where(VisitPoint.id.in_(body.visit_point_ids)))
    )
    org_campaigns = set(
        db.scalars(select(Campaign.id).where(Campaign.organisation_id == user.organisation_id))
    )
    now = datetime.now(UTC)
    removed, skipped = 0, []
    for p in points:
        if p.campaign_id not in org_campaigns:
            continue
        busy = db.scalar(
            select(func.count())
            .select_from(Assignment)
            .where(Assignment.visit_point_id == p.id, Assignment.status.in_(STARTED))
        )
        if busy:
            skipped.append({"point": p.external_id, "reason": "a collector is visiting it now"})
            continue
        for a in db.scalars(
            select(Assignment).where(
                Assignment.visit_point_id == p.id, Assignment.status == AssignmentStatus.pending
            )
        ):
            db.delete(a)
        p.deleted_at = now
        removed += 1
    found = {p.id for p in points}
    skipped += [
        {"point": str(i), "reason": "not found"} for i in body.visit_point_ids if i not in found
    ]
    if removed:
        audit(
            db,
            "visit_point_delete",
            actor_id=user.id,
            entity="campaign",
            entity_id=points[0].campaign_id,
            details={"removed": removed, "ids": [str(p.id) for p in points if p.deleted_at == now]},
        )
    db.commit()
    return PointsDeleteOut(removed=removed, skipped=skipped)
