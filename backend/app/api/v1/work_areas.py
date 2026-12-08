"""Work areas and point assignment.

- GET    /work-areas                     areas of collectors you manage
- POST   /work-areas                     draw an area for a collector (web or supervisor phone)
- PATCH  /work-areas/{id}                rename, reshape, change dates, switch off
- DELETE /work-areas/{id}                switch off (kept for history)
- POST   /work-areas/{id}/assign-points  give the collector every point inside the area
- POST   /work-areas/import               zipped shapefile / GeoJSON / KML, checked first
- GET    /assignments/overview            who has each point (for the assignment map)
- POST   /assignments/bulk                give chosen points to a collector
- POST   /assignments/unassign            take chosen (not started) points back

Admins manage any collector; managers and supervisors the collectors in their teams.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, Form, HTTPException, UploadFile, status
from geoalchemy2.shape import from_shape
from pydantic import BaseModel, Field
from shapely.errors import ShapelyError
from shapely.geometry import mapping, shape
from sqlalchemy import func, select

from app.core.deps import DB, StaffUser
from app.db.models import (
    Assignment,
    AssignmentKind,
    Campaign,
    Role,
    User,
    VisitPoint,
    WorkArea,
)
from app.services.audit import audit
from app.services.scope import visible_team_ids
from app.services.work_areas import (
    AreaFileError,
    area_row,
    assign_points,
    collector_campaign,
    geojson_of,
    manageable_collector,
    notify_assignment,
    parse_area_file,
    points_in_area,
    to_multipolygon,
    unassign_points,
)

router = APIRouter(tags=["work areas"])
COLLECTOR_FIELDS = ("collector", "username", "assigned_to", "collector_username", "user")
NAME_FIELDS = ("name", "area_name", "ward_name", "wardname", "settlement", "title")


class WorkAreaOut(BaseModel):
    id: uuid.UUID
    campaign_id: uuid.UUID
    collector_id: uuid.UUID
    collector_name: str
    name: str
    geometry: dict[str, Any]
    valid_from: date | None
    valid_to: date | None
    is_active: bool
    source: str
    points_inside: int


class WorkAreaIn(BaseModel):
    collector_id: uuid.UUID
    campaign_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=200)
    geometry: dict[str, Any] = Field(description="GeoJSON Polygon or MultiPolygon (lon/lat)")
    valid_from: date | None = None
    valid_to: date | None = None
    source: str = Field(default="drawn", pattern="^(drawn|phone)$")
    replace_existing: bool = Field(
        default=False, description="Switch off this collector's other areas"
    )
    assign_points: bool = Field(default=False, description="Give the collector every point inside")
    move_from_others: bool = False
    planned_date: date | None = None


class WorkAreaPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    geometry: dict[str, Any] | None = None
    valid_from: date | None = None
    valid_to: date | None = None
    is_active: bool | None = None


class AssignResult(BaseModel):
    created: int = 0
    moved: int = 0
    already: int = 0
    skipped: list[dict[str, str]] = []


class WorkAreaSaved(BaseModel):
    area: WorkAreaOut
    assigned: AssignResult | None = None


class AreaPointsIn(BaseModel):
    planned_date: date | None = None
    move_from_others: bool = False


def _geom(gj: dict[str, Any]):  # type: ignore[no-untyped-def]
    try:
        return to_multipolygon(shape(gj))
    except AreaFileError as exc:
        raise HTTPException(422, f"Area shape: {exc}") from None
    except (ShapelyError, ValueError, AttributeError, TypeError, KeyError):
        raise HTTPException(422, "Area shape is not a valid GeoJSON polygon") from None


def _out(db: DB, areas: list[WorkArea]) -> list[WorkAreaOut]:
    if not areas:
        return []
    names = dict(
        db.execute(
            select(User.id, User.full_name).where(User.id.in_({a.collector_id for a in areas}))
        )
        .tuples()
        .all()
    )
    counts = dict(
        db.execute(
            select(WorkArea.id, func.count(VisitPoint.id))
            .join(
                VisitPoint,
                (VisitPoint.campaign_id == WorkArea.campaign_id)
                & VisitPoint.deleted_at.is_(None)
                & func.ST_Within(VisitPoint.geom, WorkArea.geom),
            )
            .where(WorkArea.id.in_([a.id for a in areas]))
            .group_by(WorkArea.id)
        )
        .tuples()
        .all()
    )
    return [
        WorkAreaOut(
            id=a.id,
            campaign_id=a.campaign_id,
            collector_id=a.collector_id,
            collector_name=names.get(a.collector_id, ""),
            name=a.name,
            geometry=geojson_of(a),
            valid_from=a.valid_from,
            valid_to=a.valid_to,
            is_active=a.is_active,
            source=a.source,
            points_inside=counts.get(a.id, 0),
        )
        for a in areas
    ]


def _collector(db: DB, actor: User, collector_id: uuid.UUID) -> User:
    c = manageable_collector(db, actor, collector_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Collector not found in your teams")
    return c


def _area(db: DB, actor: User, area_id: uuid.UUID) -> WorkArea:
    a = db.get(WorkArea, area_id)
    if a is None or manageable_collector(db, actor, a.collector_id) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Work area not found")
    return a


def _campaign_for(db: DB, actor: User, collector: User, campaign_id: uuid.UUID | None) -> uuid.UUID:
    cid = campaign_id or collector_campaign(db, collector.id)
    if cid is None:
        raise HTTPException(422, "The collector is not in a team; choose the project")
    c = db.get(Campaign, cid)
    if c is None or c.organisation_id != actor.organisation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return cid


def _require_planner(actor: User) -> None:
    if actor.role not in (Role.admin, Role.manager, Role.supervisor):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed")


def _visible_points(db: DB, actor: User, ids: list[uuid.UUID]) -> list[VisitPoint]:
    from app.api.v1.visit_points import _scoped_points

    if not ids:
        return []
    return list(db.scalars(_scoped_points(db, actor).where(VisitPoint.id.in_(ids))))


def _count_visible_inside(db: DB, actor: User, geom: Any, campaign_id: uuid.UUID) -> int:
    from app.api.v1.visit_points import _scoped_points

    stmt = _scoped_points(db, actor).where(
        VisitPoint.campaign_id == campaign_id, VisitPoint.geom.ST_Within(geom)
    )
    return db.scalar(select(func.count()).select_from(stmt.subquery())) or 0


def _assign_inside(
    db: DB, actor: User, collector: User, area: WorkArea, body: AreaPointsIn
) -> AssignResult:
    from app.api.v1.visit_points import _scoped_points

    inside = {p.id for p in points_in_area(db, area.geom, area.campaign_id)}
    pts = (
        list(db.scalars(_scoped_points(db, actor).where(VisitPoint.id.in_(inside))))
        if inside
        else []
    )
    rep = assign_points(db, actor, collector, pts, body.planned_date, body.move_from_others)
    notify_assignment(db, actor, collector, rep)
    return AssignResult(
        created=rep.created, moved=rep.moved, already=rep.already, skipped=rep.skipped
    )


# --- Areas ------------------------------------------------------------------------------
@router.get("/work-areas", response_model=list[WorkAreaOut])
def list_areas(
    db: DB,
    actor: StaffUser,
    campaign_id: uuid.UUID | None = None,
    collector_id: uuid.UUID | None = None,
    include_inactive: bool = False,
) -> list[WorkAreaOut]:
    stmt = (
        select(WorkArea)
        .join(Campaign, Campaign.id == WorkArea.campaign_id)
        .where(Campaign.organisation_id == actor.organisation_id)
        .order_by(WorkArea.name)
    )
    if campaign_id:
        stmt = stmt.where(WorkArea.campaign_id == campaign_id)
    if collector_id:
        stmt = stmt.where(WorkArea.collector_id == collector_id)
    if not include_inactive:
        stmt = stmt.where(WorkArea.is_active.is_(True))
    if actor.role != Role.admin:
        from app.db.models import TeamMember

        teams = visible_team_ids(db, actor)
        members = select(TeamMember.user_id).where(
            TeamMember.team_id.in_(teams), TeamMember.active_to.is_(None)
        )
        stmt = stmt.where(WorkArea.collector_id.in_(members))
    return _out(db, list(db.scalars(stmt)))


@router.post("/work-areas", response_model=WorkAreaSaved, status_code=status.HTTP_201_CREATED)
def create_area(body: WorkAreaIn, db: DB, actor: StaffUser) -> WorkAreaSaved:
    _require_planner(actor)
    collector = _collector(db, actor, body.collector_id)
    cid = _campaign_for(db, actor, collector, body.campaign_id)
    if body.valid_from and body.valid_to and body.valid_to < body.valid_from:
        raise HTTPException(422, "End date is before start date")
    mp = _geom(body.geometry)
    if body.replace_existing:
        for old in db.scalars(
            select(WorkArea).where(
                WorkArea.collector_id == collector.id, WorkArea.is_active.is_(True)
            )
        ):
            old.is_active = False
    area = area_row(
        collector.id,
        cid,
        body.name,
        mp,
        valid_from=body.valid_from,
        valid_to=body.valid_to,
        source=body.source,
        created_by=actor.id,
    )
    db.add(area)
    db.flush()
    assigned = None
    if body.assign_points:
        assigned = _assign_inside(
            db,
            actor,
            collector,
            area,
            AreaPointsIn(planned_date=body.planned_date, move_from_others=body.move_from_others),
        )
    audit(
        db,
        "work_area_create",
        actor_id=actor.id,
        entity="work_area",
        entity_id=area.id,
        details={
            "collector_id": str(collector.id),
            "name": area.name,
            "source": body.source,
            "replaced": body.replace_existing,
            "assigned": assigned.model_dump() if assigned else None,
        },
    )
    db.commit()
    return WorkAreaSaved(area=_out(db, [area])[0], assigned=assigned)


@router.patch("/work-areas/{area_id}", response_model=WorkAreaOut)
def update_area(area_id: uuid.UUID, body: WorkAreaPatch, db: DB, actor: StaffUser) -> WorkAreaOut:
    _require_planner(actor)
    a = _area(db, actor, area_id)
    data = body.model_dump(exclude_unset=True)
    if "geometry" in data and data["geometry"] is not None:
        a.geom = from_shape(_geom(data.pop("geometry")), srid=4326)
    else:
        data.pop("geometry", None)
    if data.get("name") is None:
        data.pop("name", None)
    if data.get("is_active") is None:
        data.pop("is_active", None)
    for k, v in data.items():
        setattr(a, k, v)
    if a.valid_from and a.valid_to and a.valid_to < a.valid_from:
        raise HTTPException(422, "End date is before start date")
    audit(
        db,
        "work_area_update",
        actor_id=actor.id,
        entity="work_area",
        entity_id=a.id,
        details={"fields": sorted(body.model_dump(exclude_unset=True))},
    )
    db.commit()
    return _out(db, [a])[0]


@router.delete("/work-areas/{area_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_area(area_id: uuid.UUID, db: DB, actor: StaffUser) -> None:
    _require_planner(actor)
    a = _area(db, actor, area_id)
    a.is_active = False
    audit(
        db,
        "work_area_delete",
        actor_id=actor.id,
        entity="work_area",
        entity_id=a.id,
        details={"name": a.name},
    )
    db.commit()


@router.post("/work-areas/{area_id}/assign-points", response_model=AssignResult)
def assign_area_points(
    area_id: uuid.UUID, body: AreaPointsIn, db: DB, actor: StaffUser
) -> AssignResult:
    _require_planner(actor)
    a = _area(db, actor, area_id)
    collector = _collector(db, actor, a.collector_id)
    res = _assign_inside(db, actor, collector, a, body)
    audit(
        db,
        "points_assigned",
        actor_id=actor.id,
        entity="user",
        entity_id=collector.id,
        details={
            "work_area_id": str(a.id),
            **res.model_dump(exclude={"skipped"}),
            "skipped": len(res.skipped),
        },
    )
    db.commit()
    return res


class ImportRow(BaseModel):
    row: int
    name: str
    collector: str | None
    collector_id: uuid.UUID | None
    points_inside: int
    error: str | None = None
    geometry: dict[str, Any] | None = None


class ImportOut(BaseModel):
    dry_run: bool
    fields: list[str]
    collector_field: str | None
    rows: list[ImportRow]
    created: int
    assigned: AssignResult | None = None


@router.post("/work-areas/import", response_model=ImportOut)
async def import_areas(
    db: DB,
    actor: StaffUser,
    file: UploadFile,
    campaign_id: uuid.UUID = Form(...),
    collector_field: str | None = Form(None),
    name_field: str | None = Form(None),
    collector_id: uuid.UUID | None = Form(None, description="Give every area to this collector"),
    assign_points: bool = Form(False),
    move_from_others: bool = Form(False),
    replace_existing: bool = Form(False),
    dry_run: bool = Form(True),
) -> ImportOut:
    """One work area per polygon feature. Its collector comes from a column (username) or
    from `collector_id` for the whole file. Check first (dry_run=true), then import."""
    _require_planner(actor)
    camp = db.get(Campaign, campaign_id)
    if camp is None or camp.organisation_id != actor.organisation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    content = await file.read()
    try:
        parsed = parse_area_file(content, file.filename or "areas")
    except AreaFileError as exc:
        raise HTTPException(422, str(exc)) from None
    if not parsed:
        raise HTTPException(422, "No polygons found in the file")
    fields = sorted({k for p in parsed for k in p.props})
    lower = {f.lower(): f for f in fields}
    cf = collector_field or next((lower[f] for f in COLLECTOR_FIELDS if f in lower), None)
    nf = name_field or next((lower[f] for f in NAME_FIELDS if f in lower), None)
    by_username = {
        u.username.lower(): u
        for u in db.scalars(
            select(User).where(
                User.organisation_id == actor.organisation_id, User.role == Role.collector
            )
        )
    }
    whole = _collector(db, actor, collector_id) if collector_id else None
    rows: list[ImportRow] = []
    to_create: list[tuple[User, str, Any]] = []
    for p in parsed:
        name = str(p.props.get(nf) or "") if nf else ""
        name = name or f"Area {p.row}"
        who = whole
        err = p.error
        raw = str(p.props.get(cf) or "").strip() if cf else ""
        if err is None and who is None:
            if not raw:
                err = (
                    "no collector (fill the collector column or choose one collector for the file)"
                )
            else:
                u = by_username.get(raw.lower())
                who = manageable_collector(db, actor, u.id) if u else None
                if who is None:
                    err = f"collector '{raw}' not found in your teams"
        inside = 0
        if err is None and p.geom is not None:
            # Count only points the planner can see — the ones an import can assign.
            inside = _count_visible_inside(db, actor, from_shape(p.geom, srid=4326), campaign_id)
            to_create.append((who, name, p.geom))  # type: ignore[arg-type]
        rows.append(
            ImportRow(
                row=p.row,
                name=name,
                collector=(who.username if who else raw or None),
                collector_id=who.id if who else None,
                points_inside=inside,
                error=err,
                geometry=dict(mapping(p.geom)) if p.geom is not None else None,
            )
        )
    if dry_run:
        return ImportOut(dry_run=True, fields=fields, collector_field=cf, rows=rows, created=0)
    if replace_existing:
        for uid in {w.id for w, _, _ in to_create}:
            for old in db.scalars(
                select(WorkArea).where(WorkArea.collector_id == uid, WorkArea.is_active.is_(True))
            ):
                old.is_active = False
    total = AssignResult()
    for who, name, mp in to_create:
        area = area_row(who.id, campaign_id, name, mp, source="upload", created_by=actor.id)
        db.add(area)
        db.flush()
        if assign_points:
            r = _assign_inside(
                db, actor, who, area, AreaPointsIn(move_from_others=move_from_others)
            )
            total.created += r.created
            total.moved += r.moved
            total.already += r.already
            total.skipped.extend(r.skipped)
    audit(
        db,
        "work_area_import",
        actor_id=actor.id,
        details={
            "file": file.filename,
            "areas": len(to_create),
            "errors": sum(1 for r in rows if r.error),
            "assigned": total.model_dump(exclude={"skipped"}) if assign_points else None,
        },
    )
    db.commit()
    return ImportOut(
        dry_run=False,
        fields=fields,
        collector_field=cf,
        rows=rows,
        created=len(to_create),
        assigned=total if assign_points else None,
    )


# --- Point assignment ---------------------------------------------------------------------
class OverviewRow(BaseModel):
    visit_point_id: uuid.UUID
    collector_id: uuid.UUID
    status: str
    planned_date: date | None


@router.get("/assignments/overview", response_model=list[OverviewRow])
def overview(db: DB, actor: StaffUser, campaign_id: uuid.UUID) -> list[OverviewRow]:
    """Who has each visible point (visits only, newest per point)."""
    from app.api.v1.visit_points import _scoped_points

    pts = (
        _scoped_points(db, actor)
        .where(VisitPoint.campaign_id == campaign_id)
        .with_only_columns(VisitPoint.id)
    )
    rows = db.execute(
        select(
            Assignment.visit_point_id,
            Assignment.collector_id,
            Assignment.status,
            Assignment.planned_date,
        )
        .where(Assignment.visit_point_id.in_(pts), Assignment.kind == AssignmentKind.visit)
        .order_by(Assignment.visit_point_id, Assignment.created_at.desc())
        .distinct(Assignment.visit_point_id)
    ).tuples()
    return [
        OverviewRow(visit_point_id=p, collector_id=c, status=s.value, planned_date=d)
        for p, c, s, d in rows
    ]


class BulkAssignIn(BaseModel):
    collector_id: uuid.UUID
    visit_point_ids: list[uuid.UUID] = Field(min_length=1, max_length=5000)
    planned_date: date | None = None
    move_from_others: bool = False
    note: str | None = Field(default=None, max_length=500)


@router.post("/assignments/bulk", response_model=AssignResult)
def bulk_assign(body: BulkAssignIn, db: DB, actor: StaffUser) -> AssignResult:
    _require_planner(actor)
    collector = _collector(db, actor, body.collector_id)
    pts = _visible_points(db, actor, body.visit_point_ids)
    missing = len(set(body.visit_point_ids)) - len(pts)
    rep = assign_points(
        db, actor, collector, pts, body.planned_date, body.move_from_others, body.note
    )
    if missing:
        rep.skipped.append({"point": f"{missing} point(s)", "reason": "not found in your areas"})
    notify_assignment(db, actor, collector, rep)
    res = AssignResult(
        created=rep.created, moved=rep.moved, already=rep.already, skipped=rep.skipped
    )
    audit(
        db,
        "points_assigned",
        actor_id=actor.id,
        entity="user",
        entity_id=collector.id,
        details={
            "points": len(pts),
            **res.model_dump(exclude={"skipped"}),
            "skipped": len(res.skipped),
        },
    )
    db.commit()
    return res


class UnassignIn(BaseModel):
    visit_point_ids: list[uuid.UUID] = Field(min_length=1, max_length=5000)
    collector_id: uuid.UUID | None = None


class UnassignOut(BaseModel):
    removed: int
    skipped: list[dict[str, str]]


@router.post("/assignments/unassign", response_model=UnassignOut)
def bulk_unassign(body: UnassignIn, db: DB, actor: StaffUser) -> UnassignOut:
    _require_planner(actor)
    if body.collector_id is not None:
        _collector(db, actor, body.collector_id)
    pts = _visible_points(db, actor, body.visit_point_ids)
    if actor.role != Role.admin:  # only points whose current holders the actor manages
        # Only points whose current assignee the actor manages.
        ok = []
        for p in pts:
            holders: list[uuid.UUID] = list(
                db.scalars(
                    select(Assignment.collector_id).where(
                        Assignment.visit_point_id == p.id, Assignment.kind == AssignmentKind.visit
                    )
                )
            )
            if all(manageable_collector(db, actor, hid) is not None for hid in holders):
                ok.append(p)
        pts = ok
    removed, skipped = unassign_points(db, pts, body.collector_id)
    audit(
        db, "points_unassigned", actor_id=actor.id, details={"points": len(pts), "removed": removed}
    )
    db.commit()
    return UnassignOut(removed=removed, skipped=skipped)
