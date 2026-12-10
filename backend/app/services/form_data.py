"""Form data: the questions of a form, its submissions as flat rows, summaries and filters.

Groups are transparent in submission data (answers are keyed by question name); a repeat is a
list of instances. Summaries use the newest version's questions; answers to questions that
were dropped in later versions still appear in the table and exports.
"""

from __future__ import annotations

import statistics
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo

from geoalchemy2.shape import to_shape
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    AdminArea,
    Campaign,
    Form,
    FormVersion,
    Role,
    Submission,
    Team,
    TeamMember,
    User,
    VisitPoint,
)
from app.services.scope import visible_team_ids
from app.services.tracking import DEFAULT_TZ

TZ = ZoneInfo(DEFAULT_TZ)
MAX_ROWS = 200_000
SKIP_TYPES = {"note", "group", "acknowledge"}
NUMERIC = {"integer", "decimal"}

# Columns every submission has, next to the answers. Usable in filters and KPIs.
META_FIELDS: list[dict[str, Any]] = [
    {"name": "_collector", "label": "Collector", "type": "text", "meta": True},
    {"name": "_team", "label": "Team", "type": "text", "meta": True},
    {"name": "_area", "label": "Area (team)", "type": "text", "meta": True},
    {"name": "_date", "label": "Date", "type": "date", "meta": True},
    {"name": "_duration_min", "label": "Duration (minutes)", "type": "decimal", "meta": True},
    {"name": "_point_id", "label": "Visit point ID", "type": "text", "meta": True},
    {"name": "_form_version", "label": "Form version", "type": "text", "meta": True},
]


class Condition(BaseModel):
    """One filter condition on a question or a meta column."""

    field: str = Field(min_length=1, max_length=200)
    op: Literal["eq", "ne", "gt", "gte", "lt", "lte", "in", "contains", "empty", "not_empty"]
    value: Any = None


def own_form(db: Session, actor: User, form_id: uuid.UUID) -> Form:
    from fastapi import HTTPException

    form = db.scalar(
        select(Form)
        .join(Campaign, Campaign.id == Form.campaign_id)
        .where(Form.id == form_id, Campaign.organisation_id == actor.organisation_id)
    )
    if form is None:
        raise HTTPException(404, "Form not found")
    return form


def latest_schema(db: Session, form: Form) -> dict[str, Any]:
    v = db.scalar(
        select(FormVersion)
        .where(FormVersion.form_id == form.id)
        .order_by(FormVersion.published_at.desc())
        .limit(1)
    )
    return v.schema if v else {"fields": []}


def questions(schema: dict[str, Any]) -> list[dict[str, Any]]:
    """Answerable questions in form order (groups flattened; a repeat is one entry)."""
    out: list[dict[str, Any]] = []

    def walk(fields: list[dict[str, Any]], group: str | None) -> None:
        for f in fields:
            t = f.get("type")
            if t == "group":
                walk(f.get("children", []), f.get("label") or f.get("name"))
                continue
            if t in SKIP_TYPES:
                continue
            q = {"name": f["name"], "label": f.get("label") or f["name"], "type": t}
            if group:
                q["group"] = group
            if f.get("choices"):
                q["choices"] = [
                    {"name": c["name"], "label": c.get("label", c["name"])} for c in f["choices"]
                ]
            if t == "repeat":
                q["children"] = [c.get("name") for c in f.get("children", [])]
            out.append(q)

    walk(schema.get("fields", []), None)
    return out


def _visible_user_ids(db: Session, actor: User) -> set[uuid.UUID] | None:
    """None = everyone (admin). Others: anyone who has been in a team they can see."""
    if actor.role == Role.admin:
        return None
    teams = visible_team_ids(db, actor)
    if not teams:
        return set()
    return set(db.scalars(select(TeamMember.user_id).where(TeamMember.team_id.in_(teams))))


@dataclass
class Rows:
    questions: list[dict[str, Any]]
    rows: list[dict[str, Any]] = field(default_factory=list)
    truncated: bool = False


def load_rows(
    db: Session,
    actor: User,
    form: Form,
    date_from: date | None = None,
    date_to: date | None = None,
    team_id: uuid.UUID | None = None,
    collector_id: uuid.UUID | None = None,
    conditions: list[Condition] | None = None,
) -> Rows:
    """Submissions of a form the actor may see, as flat rows (meta + answers)."""
    from fastapi import HTTPException

    qs = questions(latest_schema(db, form))
    stmt = (
        select(Submission, FormVersion.version, User.full_name, VisitPoint.external_id)
        .join(FormVersion, FormVersion.id == Submission.form_version_id)
        .join(User, User.id == Submission.user_id)
        .outerjoin(VisitPoint, VisitPoint.id == Submission.visit_point_id)
        .where(FormVersion.form_id == form.id)
        .order_by(Submission.ended_at.desc())
        .limit(MAX_ROWS + 1)
    )
    if date_from:
        stmt = stmt.where(Submission.ended_at >= _start(date_from))
    if date_to:
        stmt = stmt.where(Submission.ended_at < _start(date_to + timedelta(days=1)))
    visible = _visible_user_ids(db, actor)
    if visible is not None:
        stmt = stmt.where(Submission.user_id.in_(visible or [uuid.uuid4()]))
    if collector_id:
        stmt = stmt.where(Submission.user_id == collector_id)
    team_of = _teams_of_users(db, form.campaign_id)
    if team_id:
        if actor.role != Role.admin and team_id not in visible_team_ids(db, actor):
            raise HTTPException(404, "Team not found")
        members = set(db.scalars(select(TeamMember.user_id).where(TeamMember.team_id == team_id)))
        stmt = stmt.where(Submission.user_id.in_(members or [uuid.uuid4()]))
    result = db.execute(stmt).tuples().all()
    out = Rows(questions=qs, truncated=len(result) > MAX_ROWS)
    for s, version, collector, point_ext in result[:MAX_ROWS]:
        g = to_shape(s.end_geom) if s.end_geom is not None else None
        team, area = team_of.get(s.user_id, (None, None))
        row: dict[str, Any] = {
            "_id": str(s.id),
            "_collector": collector,
            "_collector_id": str(s.user_id),
            "_team": team,
            "_area": area,
            "_date": s.ended_at.astimezone(TZ).date().isoformat(),
            "_ended_at": s.ended_at.astimezone(TZ).isoformat(timespec="seconds"),
            "_duration_min": round(s.duration_s / 60, 1),
            "_point_id": point_ext,
            "_form_version": version,
            "_lat": g.y if g else None,
            "_lon": g.x if g else None,
            "_accuracy_m": s.accuracy_m,
        }
        for k, v in (s.data or {}).items():
            row[k] = len(v) if isinstance(v, list) and v and isinstance(v[0], dict) else v
        out.rows.append(row)
    if conditions:
        out.rows = [r for r in out.rows if all(matches(r, c) for c in conditions)]
    return out


def _start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=TZ)


def _teams_of_users(db: Session, campaign_id: uuid.UUID) -> dict[uuid.UUID, tuple[str, str | None]]:
    """Each user's team in the campaign (current membership first) and the team's area name."""
    out: dict[uuid.UUID, tuple[str, str | None]] = {}
    for uid, tname, aname, active_to in db.execute(
        select(TeamMember.user_id, Team.name, AdminArea.name, TeamMember.active_to)
        .join(Team, Team.id == TeamMember.team_id)
        .outerjoin(AdminArea, AdminArea.id == Team.admin_area_id)
        .where(Team.campaign_id == campaign_id)
        .order_by(TeamMember.active_to.is_(None))  # current membership last → wins
    ):
        out[uid] = (tname, aname)
        _ = active_to
    return out


# --- filters ------------------------------------------------------------------------------
def _num(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _is_empty(v: Any) -> bool:
    return v is None or v == "" or v == []


def _values(v: Any) -> list[str]:
    """select_multiple answers may be a list or a space-separated string."""
    if isinstance(v, list):
        return [str(x) for x in v]
    if isinstance(v, str):
        return v.split()
    return [] if v is None else [str(v)]


def matches(row: dict[str, Any], c: Condition) -> bool:
    v = row.get(c.field)
    if c.op == "empty":
        return _is_empty(v)
    if c.op == "not_empty":
        return not _is_empty(v)
    if _is_empty(v):
        return c.op == "ne"
    target = c.value
    if c.op in ("gt", "gte", "lt", "lte"):
        a, b = _num(v), _num(target)
        if a is None or b is None:  # dates compare as ISO strings
            a2, b2 = str(v), str(target)
            return {"gt": a2 > b2, "gte": a2 >= b2, "lt": a2 < b2, "lte": a2 <= b2}[c.op]
        return {"gt": a > b, "gte": a >= b, "lt": a < b, "lte": a <= b}[c.op]
    if c.op == "contains":
        return str(target).lower() in str(v).lower() or str(target) in _values(v)
    if c.op == "in":
        wanted = {str(x) for x in (target if isinstance(target, list) else str(target).split(","))}
        return bool(wanted & set(_values(v)))
    same = (
        _num(v) == _num(target)
        if _num(v) is not None and _num(target) is not None
        else str(v) == str(target) or str(target) in _values(v) and isinstance(v, list)
    )
    return same if c.op == "eq" else not same


# --- summaries ----------------------------------------------------------------------------
def summarise(rows: list[dict[str, Any]], qs: list[dict[str, Any]]) -> dict[str, Any]:
    by_day = Counter(r["_date"] for r in rows)
    by_collector = Counter(r["_collector"] or "—" for r in rows)
    by_team = Counter(r["_team"] or "No team" for r in rows)
    durations = [r["_duration_min"] for r in rows if r["_duration_min"] is not None]
    out_q = []
    for q in qs:
        vals = [r.get(q["name"]) for r in rows]
        answered = [v for v in vals if not _is_empty(v)]
        item: dict[str, Any] = {
            "name": q["name"], "label": q["label"], "type": q["type"],
            "answered": len(answered), "missing": len(vals) - len(answered),
        }  # fmt: skip
        t = q["type"]
        if t in ("select_one", "select_multiple"):
            c: Counter[str] = Counter()
            for v in answered:
                c.update(_values(v) if t == "select_multiple" else [str(v)])
            labels = {ch["name"]: ch["label"] for ch in q.get("choices", [])}
            order = [ch["name"] for ch in q.get("choices", [])] + [k for k in c if k not in labels]
            item["counts"] = [
                {"value": k, "label": labels.get(k, k), "count": c[k]}
                for k in order
                if k in c or k in labels
            ]  # noqa: E501
        elif t in NUMERIC or t == "calculate" or t == "repeat":
            nums = [n for n in (_num(v) for v in answered) if n is not None]
            if nums:
                item["stats"] = {
                    "min": min(nums), "max": max(nums), "mean": round(statistics.fmean(nums), 2),
                    "median": statistics.median(nums), "sum": round(sum(nums), 2),
                }  # fmt: skip
                item["histogram"] = _histogram(nums)
            elif t == "calculate":
                item["top"] = _top(answered)
        elif t in ("text", "barcode"):
            item["top"] = _top(answered)
        elif t in ("date", "datetime"):
            ds = sorted(str(v)[:10] for v in answered)
            if ds:
                item["range"] = {"first": ds[0], "last": ds[-1]}
        out_q.append(item)
    return {
        "total": len(rows),
        "collectors": len({r["_collector_id"] for r in rows}),
        "first": min(by_day) if by_day else None,
        "last": max(by_day) if by_day else None,
        "median_duration_min": statistics.median(durations) if durations else None,
        "with_location": sum(1 for r in rows if r["_lat"] is not None),
        "by_day": [{"date": d, "count": by_day[d]} for d in sorted(by_day)],
        "by_collector": [{"name": k, "count": v} for k, v in by_collector.most_common(30)],
        "by_team": [{"name": k, "count": v} for k, v in by_team.most_common()],
        "questions": out_q,
    }


def _top(values: list[Any], n: int = 8) -> list[dict[str, Any]]:
    c = Counter(str(v).strip() for v in values)
    return [{"value": k, "count": v} for k, v in c.most_common(n)]


def _histogram(nums: list[float], bins: int = 8) -> list[dict[str, Any]]:
    lo, hi = min(nums), max(nums)
    if lo == hi:
        return [{"from": lo, "to": hi, "count": len(nums)}]
    whole = all(float(n).is_integer() for n in nums)
    if whole and hi - lo + 1 <= 12:
        c = Counter(int(n) for n in nums)
        return [{"from": i, "to": i, "count": c.get(i, 0)} for i in range(int(lo), int(hi) + 1)]
    step = (hi - lo) / bins
    counts = [0] * bins
    for n in nums:
        counts[min(int((n - lo) / step), bins - 1)] += 1
    return [
        {"from": round(lo + i * step, 2), "to": round(lo + (i + 1) * step, 2), "count": counts[i]}
        for i in range(bins)
    ]


# --- KPIs ---------------------------------------------------------------------------------
Agg = Literal["count", "sum", "avg", "min", "max", "median", "distinct", "percent"]
GROUPS = {"team": "_team", "collector": "_collector", "day": "_date", "area": "_area"}


def kpi_value(
    rows: list[dict[str, Any]], agg: str, fld: str | None, numerator: list[Condition]
) -> float | None:
    if agg == "count":
        return float(len(rows))
    if agg == "percent":
        if not rows:
            return None
        hit = sum(1 for r in rows if all(matches(r, c) for c in numerator))
        return round(100 * hit / len(rows), 1)
    vals = [r.get(fld) for r in rows] if fld else []
    if agg == "distinct":
        return float(len({str(v) for v in vals if not _is_empty(v)}))
    nums = [n for n in (_num(v) for v in vals) if n is not None]
    if not nums:
        return None
    fns: dict[str, Callable[[list[float]], float]] = {
        "sum": lambda xs: float(sum(xs)), "avg": statistics.fmean, "min": min, "max": max,
        "median": statistics.median,
    }  # fmt: skip
    return round(float(fns[agg](nums)), 2)


def kpi_breakdown(
    rows: list[dict[str, Any]], agg: str, fld: str | None, numerator: list[Condition], by: str
) -> list[dict[str, Any]]:
    key = GROUPS[by]
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[str(r.get(key) or "—")].append(r)
    items = [
        {"group": g, "value": kpi_value(rs, agg, fld, numerator), "n": len(rs)}
        for g, rs in groups.items()
    ]  # noqa: E501
    return (
        sorted(items, key=lambda x: x["group"])
        if by == "day"
        else sorted(items, key=lambda x: (x["value"] is None, -(x["value"] or 0)))
    )


def flat_columns(rows: Rows) -> list[str]:
    """Answer columns in form order, then any extra keys found in the data."""
    cols = [q["name"] for q in rows.questions]
    seen = set(cols)
    for r in rows.rows:
        for k in r:
            if not k.startswith("_") and k not in seen:
                seen.add(k)
                cols.append(k)
    return cols
