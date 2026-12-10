"""Form data dashboard: summaries, the submissions table, downloads, custom KPIs, and
read-only data feeds (CSV/JSON) for Power BI, Excel, Google Sheets and other tools.

Everything is scoped like the rest of the dashboard: admins see all submissions of their
organisation; managers and supervisors see submissions made by members of the teams they can
see. Feeds act as the token's owner, with the same scope. Downloads and token use are audited.
"""

import base64
import json
import secrets
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select

from app.api.v1.exports import _safe, _table
from app.core.deps import DB, StaffUser
from app.core.security import hash_token
from app.db.models import (
    ApiToken,
    Campaign,
    Form,
    FormVersion,
    Kpi,
    Role,
    Submission,
    User,
    UserStatus,
)
from app.services.audit import audit
from app.services.form_data import (
    GROUPS,
    META_FIELDS,
    Agg,
    Condition,
    Rows,
    flat_columns,
    kpi_breakdown,
    kpi_value,
    latest_schema,
    load_rows,
    own_form,
    questions,
    summarise,
)

router = APIRouter(tags=["form data"])
TOKEN_PREFIX = "rgh_"  # noqa: S105 — marks RAGOH data tokens, not a secret
META_COLS = ["_id", "_ended_at", "_date", "_collector", "_team", "_area", "_point_id",
             "_duration_min", "_lat", "_lon", "_accuracy_m", "_form_version"]  # fmt: skip
META_LABELS = {
    "_id": "submission_id", "_ended_at": "submitted_at", "_date": "date", "_collector": "collector",
    "_team": "team", "_area": "area", "_point_id": "point_id", "_duration_min": "duration_min",
    "_lat": "lat", "_lon": "lon", "_accuracy_m": "accuracy_m", "_form_version": "form_version",
}  # fmt: skip


def _conditions(raw: str | None) -> list[Condition]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
        return [Condition.model_validate(c) for c in data]
    except (ValueError, ValidationError, TypeError):
        raise HTTPException(422, "filters must be a JSON list of {field, op, value}") from None


class Filters(BaseModel):
    date_from: date | None = None
    date_to: date | None = None
    team_id: uuid.UUID | None = None
    collector_id: uuid.UUID | None = None
    filters: str | None = None


def _rows(db: DB, user: User, form: Form, f: Filters) -> Rows:
    return load_rows(
        db, user, form, f.date_from, f.date_to, f.team_id, f.collector_id, _conditions(f.filters)
    )


# --- forms and summaries ------------------------------------------------------------------
class FormItem(BaseModel):
    id: uuid.UUID
    campaign_id: uuid.UUID
    name: str
    kind: str
    is_active: bool
    submissions: int
    last_submission: datetime | None


@router.get("/form-data/forms", response_model=list[FormItem])
def list_forms(db: DB, user: StaffUser, campaign_id: uuid.UUID | None = None) -> list[FormItem]:
    stmt = (
        select(Form, func.count(Submission.id), func.max(Submission.ended_at))
        .join(Campaign, Campaign.id == Form.campaign_id)
        .outerjoin(FormVersion, FormVersion.form_id == Form.id)
        .outerjoin(Submission, Submission.form_version_id == FormVersion.id)
        .where(Campaign.organisation_id == user.organisation_id)
        .group_by(Form.id)
        .order_by(Form.name)
    )
    if campaign_id:
        stmt = stmt.where(Form.campaign_id == campaign_id)
    return [
        FormItem(
            id=f.id,
            campaign_id=f.campaign_id,
            name=f.name,
            kind=f.kind.value,
            is_active=f.is_active,
            submissions=n,
            last_submission=last,
        )  # fmt: skip
        for f, n, last in db.execute(stmt).tuples()
    ]


@router.get("/form-data/{form_id}/fields")
def form_fields(form_id: uuid.UUID, db: DB, user: StaffUser) -> dict[str, Any]:
    form = own_form(db, user, form_id)
    return {"questions": questions(latest_schema(db, form)), "meta": META_FIELDS}


@router.get("/form-data/{form_id}/summary")
def form_summary(
    form_id: uuid.UUID, db: DB, user: StaffUser, f: Annotated[Filters, Depends()]
) -> dict[str, Any]:
    form = own_form(db, user, form_id)
    rows = _rows(db, user, form, f)
    return {**summarise(rows.rows, rows.questions), "truncated": rows.truncated}


@router.get("/form-data/{form_id}/submissions")
def form_submissions(
    form_id: uuid.UUID,
    db: DB,
    user: StaffUser,
    f: Annotated[Filters, Depends()],
    q: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
) -> dict[str, Any]:
    form = own_form(db, user, form_id)
    rows = _rows(db, user, form, f)
    items = rows.rows
    if q:
        needle = q.lower()
        items = [
            r for r in items if any(needle in str(v).lower() for v in r.values() if v is not None)
        ]
    return {
        "total": len(items),
        "columns": flat_columns(rows),
        "items": items[offset : offset + limit],
        "truncated": rows.truncated,
    }


def _labelled(rows: Rows, value: Any, q: dict[str, Any] | None) -> Any:
    """Choice names → labels for select questions (exports with labels=true)."""
    if not q or not q.get("choices") or value in (None, ""):
        return value
    labels = {c["name"]: c["label"] for c in q["choices"]}
    if q["type"] == "select_multiple":
        parts = value if isinstance(value, list) else str(value).split()
        return "; ".join(labels.get(str(p), str(p)) for p in parts)
    return labels.get(str(value), value)


def _export_body(rows: Rows, fmt: str, labels: bool, form: Form) -> tuple[bytes, str, str]:
    cols = flat_columns(rows)
    qmap = {q["name"]: q for q in rows.questions}
    if fmt == "geojson":
        feats = [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [r["_lon"], r["_lat"]]},
                "properties": {
                    **{META_LABELS[c]: r.get(c) for c in META_COLS if c not in ("_lat", "_lon")},
                    **{
                        c: (_labelled(rows, r.get(c), qmap.get(c)) if labels else r.get(c))
                        for c in cols
                    },
                },
            }
            for r in rows.rows
            if r["_lat"] is not None
        ]
        body = json.dumps({"type": "FeatureCollection", "features": feats}, default=str).encode()
        return body, "application/geo+json", "geojson"
    header = [META_LABELS[c] for c in META_COLS] + [
        (qmap[c]["label"] if labels and c in qmap else c) for c in cols
    ]
    data = (
        [r.get(c) for c in META_COLS]
        + [(_labelled(rows, r.get(c), qmap.get(c)) if labels else r.get(c)) for c in cols]
        for r in rows.rows
    )
    return _table(form.id_string[:30] or "submissions", header, data, fmt)


@router.get("/form-data/{form_id}/export")
def export_form(
    form_id: uuid.UUID,
    db: DB,
    user: StaffUser,
    f: Annotated[Filters, Depends()],
    format: Literal["csv", "xlsx", "geojson"] = "xlsx",  # noqa: A002
    labels: bool = False,
) -> Response:
    form = own_form(db, user, form_id)
    rows = _rows(db, user, form, f)
    body, media, ext = _export_body(rows, format, labels, form)
    audit(db, "export", actor_id=user.id, entity="form", entity_id=form.id,
          details={"kind": "form_submissions", "format": format, "rows": len(rows.rows),
                   **f.model_dump(mode="json")})  # fmt: skip
    db.commit()
    name = f"{form.id_string}-{date.today().isoformat()}.{ext}"
    return Response(
        body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'}
    )


# --- KPIs ---------------------------------------------------------------------------------
class KpiIn(BaseModel):
    form_id: uuid.UUID
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)
    agg: Agg
    field: str | None = Field(default=None, max_length=200)
    filters: list[Condition] = []
    numerator: list[Condition] = []
    target: float | None = None
    higher_is_better: bool = True
    unit: str | None = Field(default=None, max_length=20)
    breakdown: Literal["team", "collector", "day", "area"] = "team"
    position: int = 0


class KpiOut(KpiIn):
    id: uuid.UUID
    campaign_id: uuid.UUID
    form_name: str


def _kpi_out(k: Kpi, form_name: str) -> KpiOut:
    return KpiOut(
        id=k.id, campaign_id=k.campaign_id, form_name=form_name, form_id=k.form_id, name=k.name,
        description=k.description, agg=k.agg, field=k.field,  # type: ignore[arg-type]
        filters=[Condition.model_validate(c) for c in k.filters],
        numerator=[Condition.model_validate(c) for c in k.numerator], target=k.target,
        higher_is_better=k.higher_is_better, unit=k.unit, breakdown=k.breakdown,  # type: ignore[arg-type]
        position=k.position,
    )  # fmt: skip


def _check_kpi(body: KpiIn) -> None:
    if body.agg not in ("count", "percent") and not body.field:
        raise HTTPException(422, "Choose the question to calculate on.")
    if body.agg == "percent" and not body.numerator:
        raise HTTPException(422, "Say which submissions count towards the percentage.")


def _require_planner(user: User) -> None:
    if user.role not in (Role.admin, Role.manager):
        raise HTTPException(403, "Only managers and admins can change KPIs.")


def _org_kpis(db: DB, user: User, campaign_id: uuid.UUID | None) -> list[tuple[Kpi, Form]]:
    stmt = (
        select(Kpi, Form)
        .join(Form, Form.id == Kpi.form_id)
        .join(Campaign, Campaign.id == Kpi.campaign_id)
        .where(Campaign.organisation_id == user.organisation_id)
        .order_by(Kpi.position, Kpi.created_at)
    )
    if campaign_id:
        stmt = stmt.where(Kpi.campaign_id == campaign_id)
    return list(db.execute(stmt).tuples())


@router.get("/kpis", response_model=list[KpiOut])
def list_kpis(db: DB, user: StaffUser, campaign_id: uuid.UUID | None = None) -> list[KpiOut]:
    return [_kpi_out(k, f.name) for k, f in _org_kpis(db, user, campaign_id)]


@router.post("/kpis", response_model=KpiOut, status_code=201)
def create_kpi(body: KpiIn, db: DB, user: StaffUser) -> KpiOut:
    _require_planner(user)
    form = own_form(db, user, body.form_id)
    _check_kpi(body)
    k = Kpi(campaign_id=form.campaign_id, created_by=user.id, **_kpi_cols(body))
    db.add(k)
    db.flush()
    audit(
        db, "kpi_create", actor_id=user.id, entity="kpi", entity_id=k.id, details={"name": k.name}
    )
    db.commit()
    return _kpi_out(k, form.name)


def _kpi_cols(body: KpiIn) -> dict[str, Any]:
    d = body.model_dump(mode="json")
    return d


def _own_kpi(db: DB, user: User, kpi_id: uuid.UUID) -> Kpi:
    k = db.scalar(
        select(Kpi).join(Campaign, Campaign.id == Kpi.campaign_id)
        .where(Kpi.id == kpi_id, Campaign.organisation_id == user.organisation_id)
    )  # fmt: skip
    if k is None:
        raise HTTPException(404, "KPI not found")
    return k


@router.put("/kpis/{kpi_id}", response_model=KpiOut)
def update_kpi(kpi_id: uuid.UUID, body: KpiIn, db: DB, user: StaffUser) -> KpiOut:
    _require_planner(user)
    k = _own_kpi(db, user, kpi_id)
    form = own_form(db, user, body.form_id)
    _check_kpi(body)
    for key, v in _kpi_cols(body).items():
        setattr(k, key, v)
    k.campaign_id = form.campaign_id
    audit(
        db, "kpi_update", actor_id=user.id, entity="kpi", entity_id=k.id, details={"name": k.name}
    )
    db.commit()
    return _kpi_out(k, form.name)


@router.delete("/kpis/{kpi_id}", status_code=204)
def delete_kpi(kpi_id: uuid.UUID, db: DB, user: StaffUser) -> Response:
    _require_planner(user)
    k = _own_kpi(db, user, kpi_id)
    audit(
        db, "kpi_delete", actor_id=user.id, entity="kpi", entity_id=k.id, details={"name": k.name}
    )
    db.delete(k)
    db.commit()
    return Response(status_code=204)


def _kpi_values(
    db: DB, user: User, kpis: list[tuple[Kpi, Form]], f: Filters, with_breakdown: bool = True
) -> list[dict[str, Any]]:
    cache: dict[uuid.UUID, Rows] = {}
    out = []
    for k, form in kpis:
        if form.id not in cache:
            cache[form.id] = load_rows(
                db, user, form, f.date_from, f.date_to, f.team_id, f.collector_id
            )
        conds = [Condition.model_validate(c) for c in k.filters]
        from app.services.form_data import matches

        rows = [r for r in cache[form.id].rows if all(matches(r, c) for c in conds)]
        num = [Condition.model_validate(c) for c in k.numerator]
        value = kpi_value(rows, k.agg, k.field, num)
        status_ = None
        if k.target is not None and value is not None:
            ok = value >= k.target if k.higher_is_better else value <= k.target
            near = abs(value - k.target) <= abs(k.target) * 0.1
            status_ = "on_track" if ok else ("close" if near else "off_track")
        item: dict[str, Any] = {
            "id": str(k.id), "name": k.name, "form": form.name, "value": value, "target": k.target,
            "unit": k.unit, "status": status_, "n": len(rows), "breakdown_by": k.breakdown,
            "description": k.description,
        }  # fmt: skip
        if with_breakdown and k.breakdown in GROUPS:
            item["breakdown"] = kpi_breakdown(rows, k.agg, k.field, num, k.breakdown)
        out.append(item)
    return out


@router.get("/kpis/values")
def kpi_values(
    db: DB, user: StaffUser, f: Annotated[Filters, Depends()], campaign_id: uuid.UUID | None = None
) -> list[dict[str, Any]]:
    return _kpi_values(db, user, _org_kpis(db, user, campaign_id), f)


@router.post("/kpis/preview")
def kpi_preview(
    body: KpiIn, db: DB, user: StaffUser, f: Annotated[Filters, Depends()]
) -> dict[str, Any]:
    """Value of a KPI that is not saved yet, while it is being built."""
    form = own_form(db, user, body.form_id)
    _check_kpi(body)
    k = Kpi(campaign_id=form.campaign_id, **_kpi_cols(body))
    k.id = uuid.uuid4()
    return _kpi_values(db, user, [(k, form)], f)[0]


# --- API tokens ---------------------------------------------------------------------------
class TokenIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    expires_days: int | None = Field(default=365, ge=1, le=3650)


class TokenOut(BaseModel):
    id: uuid.UUID
    name: str
    prefix: str
    created_at: datetime
    expires_at: datetime | None
    last_used_at: datetime | None


class TokenCreated(TokenOut):
    token: str


def _token_out(t: ApiToken) -> TokenOut:
    return TokenOut(id=t.id, name=t.name, prefix=t.prefix, created_at=t.created_at,
                    expires_at=t.expires_at, last_used_at=t.last_used_at)  # fmt: skip


@router.get("/api-tokens", response_model=list[TokenOut])
def list_tokens(db: DB, user: StaffUser) -> list[TokenOut]:
    toks = db.scalars(
        select(ApiToken).where(ApiToken.user_id == user.id, ApiToken.revoked_at.is_(None))
        .order_by(ApiToken.created_at.desc())
    )  # fmt: skip
    return [_token_out(t) for t in toks]


@router.post("/api-tokens", response_model=TokenCreated, status_code=201)
def create_token(body: TokenIn, db: DB, user: StaffUser) -> TokenCreated:
    raw = TOKEN_PREFIX + secrets.token_urlsafe(32)
    t = ApiToken(
        user_id=user.id, name=body.name.strip(), prefix=raw[:10], token_hash=hash_token(raw),
        expires_at=(
            datetime.now(UTC) + timedelta(days=body.expires_days) if body.expires_days else None
        ),
    )  # fmt: skip
    db.add(t)
    db.flush()
    db.refresh(t)
    audit(db, "api_token_create", actor_id=user.id, entity="api_token", entity_id=t.id,
          details={"name": t.name})  # fmt: skip
    db.commit()
    return TokenCreated(**_token_out(t).model_dump(), token=raw)


@router.delete("/api-tokens/{token_id}", status_code=204)
def revoke_token(token_id: uuid.UUID, db: DB, user: StaffUser) -> Response:
    t = db.get(ApiToken, token_id)
    if t is None or (t.user_id != user.id and user.role != Role.admin):
        raise HTTPException(404, "Token not found")
    t.revoked_at = datetime.now(UTC)
    audit(db, "api_token_revoke", actor_id=user.id, entity="api_token", entity_id=t.id,
          details={"name": t.name})  # fmt: skip
    db.commit()
    return Response(status_code=204)


def token_user(request: Request, db: DB, token: str | None = None) -> User:
    """Token from ?token=, `Authorization: Bearer rgh_…`, or Basic auth (any username,
    the token as password — what Power BI's Web connector sends)."""
    raw = token
    header = request.headers.get("authorization", "")
    if not raw and header.lower().startswith("bearer "):
        raw = header[7:].strip()
    if not raw and header.lower().startswith("basic "):
        try:
            raw = base64.b64decode(header[6:]).decode().split(":", 1)[1]
        except (ValueError, IndexError):
            raw = None
    denied = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "A valid data token is needed",
        headers={"WWW-Authenticate": 'Basic realm="RAGOH data"'},
    )  # fmt: skip
    if not raw or not raw.startswith(TOKEN_PREFIX):
        raise denied
    t = db.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(raw)))
    now = datetime.now(UTC)
    if t is None or t.revoked_at is not None or (t.expires_at and t.expires_at < now):
        raise denied
    user = db.get(User, t.user_id)
    if user is None or user.status != UserStatus.active or user.role == Role.collector:
        raise denied
    if t.last_used_at is None or now - t.last_used_at > timedelta(minutes=5):
        t.last_used_at = now
        db.commit()
    return user


TokenUser = Annotated[User, Depends(token_user)]


# --- feeds (token auth) -------------------------------------------------------------------
@router.get("/feeds/forms")
def feed_forms(db: DB, user: TokenUser) -> list[dict[str, Any]]:
    """Forms you can pull, with their feed paths."""
    return [
        {
            **f.model_dump(mode="json"),
            "csv": f"/api/v1/feeds/forms/{f.id}.csv",
            "json": f"/api/v1/feeds/forms/{f.id}.json",
        }  # fmt: skip
        for f in list_forms(db, user)
    ]


@router.get("/feeds/forms/{form_id}.csv")
def feed_form_csv(
    form_id: uuid.UUID,
    db: DB,
    user: TokenUser,
    f: Annotated[Filters, Depends()],
    labels: bool = False,
) -> Response:
    form = own_form(db, user, form_id)
    rows = _rows(db, user, form, f)
    body, media, _ = _export_body(rows, "csv", labels, form)
    return Response(body, media_type=media)


@router.get("/feeds/forms/{form_id}.json")
def feed_form_json(
    form_id: uuid.UUID,
    db: DB,
    user: TokenUser,
    f: Annotated[Filters, Depends()],
    labels: bool = False,
) -> list[dict[str, Any]]:
    form = own_form(db, user, form_id)
    rows = _rows(db, user, form, f)
    cols = flat_columns(rows)
    qmap = {q["name"]: q for q in rows.questions}

    def val(r: dict[str, Any], c: str) -> Any:
        return _safe_json(_labelled(rows, r.get(c), qmap.get(c)) if labels else r.get(c))

    return [
        {**{META_LABELS[c]: r.get(c) for c in META_COLS}, **{c: val(r, c) for c in cols}}
        for r in rows.rows
    ]


def _safe_json(v: Any) -> Any:
    return v if isinstance(v, (str, int, float, bool, type(None), list, dict)) else _safe(v)


@router.get("/feeds/kpis.json")
def feed_kpis(
    db: DB, user: TokenUser, f: Annotated[Filters, Depends()], campaign_id: uuid.UUID | None = None
) -> list[dict[str, Any]]:
    return _kpi_values(db, user, _org_kpis(db, user, campaign_id), f)


@router.get("/feeds/kpis.csv")
def feed_kpis_csv(
    db: DB, user: TokenUser, f: Annotated[Filters, Depends()], campaign_id: uuid.UUID | None = None
) -> Response:
    """One row per KPI and group (breakdown), plus an 'All' row per KPI."""
    vals = _kpi_values(db, user, _org_kpis(db, user, campaign_id), f)

    def rows() -> Any:
        for v in vals:
            yield [
                v["name"],
                v["form"],
                "All",
                "",
                v["value"],
                v["target"],
                v["unit"],
                v["status"],
                v["n"],
            ]
            for b in v.get("breakdown", []):
                yield [v["name"], v["form"], v["breakdown_by"], b["group"], b["value"], v["target"],
                       v["unit"], None, b["n"]]  # fmt: skip

    header = ["kpi", "form", "level", "group", "value", "target", "unit", "status", "submissions"]
    body, media, _ = _table("kpis", header, rows(), "csv")
    return Response(body, media_type=media)
