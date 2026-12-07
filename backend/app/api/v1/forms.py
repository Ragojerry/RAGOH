import uuid

from fastapi import APIRouter, HTTPException, Response, UploadFile, status
from fastapi import Form as FormField
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import DB, ManagerOrAdmin, StaffUser
from app.db.models import Campaign, Form, FormKind, FormVersion, User
from app.schemas import FormCheckOut, FormOut, FormUpdate, FormVersionOut
from app.services.audit import audit
from app.services.forms import FormCompileError, compile_xlsform

router = APIRouter(prefix="/forms", tags=["forms"])

MAX_XLSFORM_BYTES = 5 * 1024 * 1024


def publish_form(
    db: Session,
    campaign: Campaign,
    kind: FormKind,
    content: bytes,
    filename: str,
    actor: User | None,
) -> tuple[Form, FormVersion, bool]:
    """Compile and store a form version. Returns (form, version, created_new_version)."""
    compiled = compile_xlsform(content, filename)
    form = db.scalar(
        select(Form).where(Form.campaign_id == campaign.id, Form.id_string == compiled.id_string)
    )
    if form is None:
        form = Form(
            campaign_id=campaign.id, id_string=compiled.id_string, name=compiled.title, kind=kind
        )
        db.add(form)
        db.flush()
    elif form.kind != kind:
        raise FormCompileError(
            f"Form '{compiled.id_string}' already exists as a {form.kind.value} form"
        )
    form.name = compiled.title
    existing = db.scalar(
        select(FormVersion).where(
            FormVersion.form_id == form.id, FormVersion.version == compiled.version
        )
    )
    if existing is not None:
        if existing.schema == compiled.schema:
            return form, existing, False
        raise FormCompileError(
            f"Version {compiled.version} already exists with different content — "
            "increase the version in the settings sheet"
        )
    version = FormVersion(
        form_id=form.id,
        version=compiled.version,
        schema=compiled.schema,
        xlsform=content,
        published_by=actor.id if actor else None,
    )
    db.add(version)
    db.flush()
    return form, version, True


def latest_versions(db: Session, campaign_ids: list[uuid.UUID], kinds: set[FormKind] | None = None):  # type: ignore[no-untyped-def]
    """(form, latest version) pairs for active forms in the given campaigns."""
    if not campaign_ids:
        return []
    stmt = (
        select(Form, FormVersion)
        .join(FormVersion, FormVersion.form_id == Form.id)
        .where(Form.campaign_id.in_(campaign_ids), Form.is_active.is_(True))
        .order_by(Form.id, FormVersion.published_at.desc(), FormVersion.version.desc())
        .distinct(Form.id)
    )
    if kinds:
        stmt = stmt.where(Form.kind.in_(kinds))
    return list(db.execute(stmt).tuples().all())


def version_out(form: Form, v: FormVersion, include_schema: bool) -> FormVersionOut:
    return FormVersionOut(
        form_id=form.id,
        version_id=v.id,
        campaign_id=form.campaign_id,
        id_string=form.id_string,
        name=form.name,
        kind=form.kind.value,
        version=v.version,
        published_at=v.published_at,
        schema=v.schema if include_schema else None,
    )


@router.post("", response_model=FormVersionOut, status_code=status.HTTP_201_CREATED)
async def upload_form(
    db: DB,
    user: ManagerOrAdmin,
    file: UploadFile,
    response: Response,
    campaign_id: uuid.UUID = FormField(...),
    kind: FormKind = FormField(FormKind.survey),
) -> FormVersionOut:
    """Upload an XLSForm (.xlsx). Re-uploading with a higher version publishes a new version."""
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or campaign.organisation_id != user.organisation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Campaign not found")
    content = await file.read(MAX_XLSFORM_BYTES + 1)
    if len(content) > MAX_XLSFORM_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Form file larger than 5 MB")
    try:
        form, version, created = publish_form(
            db, campaign, kind, content, file.filename or "form.xlsx", user
        )
    except FormCompileError as exc:
        raise HTTPException(422, str(exc)) from None
    if created:
        audit(
            db,
            "form_publish",
            actor_id=user.id,
            entity="form",
            entity_id=form.id,
            details={"version": version.version},
        )
    else:
        response.status_code = status.HTTP_200_OK
    db.commit()
    return version_out(form, version, include_schema=True)


@router.get("", response_model=list[FormVersionOut])
def list_forms(
    db: DB, user: StaffUser, campaign_id: uuid.UUID | None = None
) -> list[FormVersionOut]:
    stmt = select(Campaign.id).where(Campaign.organisation_id == user.organisation_id)
    if campaign_id:
        stmt = stmt.where(Campaign.id == campaign_id)
    return [
        version_out(f, v, include_schema=False)
        for f, v in latest_versions(db, list(db.scalars(stmt)))
    ]


def _org_form(db: Session, form_id: uuid.UUID, user: User) -> Form:
    form = db.scalar(
        select(Form)
        .join(Campaign, Campaign.id == Form.campaign_id)
        .where(Form.id == form_id, Campaign.organisation_id == user.organisation_id)
    )
    if form is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Form not found")
    return form


@router.get("/all", response_model=list[FormOut])
def list_all_forms(
    db: DB, user: ManagerOrAdmin, campaign_id: uuid.UUID | None = None
) -> list[FormOut]:
    """Every form (active or not) with its version history, for the admin screens."""
    stmt = (
        select(Form)
        .join(Campaign, Campaign.id == Form.campaign_id)
        .where(Campaign.organisation_id == user.organisation_id)
        .order_by(Form.name)
    )
    if campaign_id:
        stmt = stmt.where(Form.campaign_id == campaign_id)
    forms = list(db.scalars(stmt))
    versions: dict[uuid.UUID, list[FormVersion]] = {}
    if forms:
        for v in db.scalars(
            select(FormVersion)
            .where(FormVersion.form_id.in_([f.id for f in forms]))
            .order_by(FormVersion.published_at.desc())
        ):
            versions.setdefault(v.form_id, []).append(v)
    return [
        FormOut(
            form_id=f.id,
            campaign_id=f.campaign_id,
            id_string=f.id_string,
            name=f.name,
            kind=f.kind.value,
            is_active=f.is_active,
            versions=[version_out(f, v, include_schema=False) for v in versions.get(f.id, [])],
        )
        for f in forms
    ]


@router.post("/check", response_model=FormCheckOut)
async def check_form(
    db: DB, user: ManagerOrAdmin, file: UploadFile, campaign_id: uuid.UUID = FormField(...)
) -> FormCheckOut:
    """Compile an XLSForm and show what would be published, without saving anything."""
    campaign = db.get(Campaign, campaign_id)
    if campaign is None or campaign.organisation_id != user.organisation_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Campaign not found")
    content = await file.read(MAX_XLSFORM_BYTES + 1)
    if len(content) > MAX_XLSFORM_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Form file larger than 5 MB")
    try:
        compiled = compile_xlsform(content, file.filename or "form.xlsx")
    except FormCompileError as exc:
        return FormCheckOut(ok=False, error=str(exc))
    form = db.scalar(
        select(Form).where(Form.campaign_id == campaign.id, Form.id_string == compiled.id_string)
    )
    existing = (
        db.scalar(
            select(FormVersion).where(
                FormVersion.form_id == form.id, FormVersion.version == compiled.version
            )
        )
        if form
        else None
    )
    error = None
    if existing is not None and existing.schema != compiled.schema:
        error = (
            f"Version {compiled.version} already exists with different content — "
            "increase the version in the settings sheet"
        )
    return FormCheckOut(
        ok=error is None,
        error=error,
        id_string=compiled.id_string,
        version=compiled.version,
        title=compiled.title,
        exists=form is not None,
        version_exists=existing is not None,
        schema=compiled.schema,
    )


@router.get("/versions/{version_id}", response_model=FormVersionOut)
def get_version(version_id: uuid.UUID, db: DB, user: StaffUser) -> FormVersionOut:
    row = db.execute(
        select(Form, FormVersion)
        .join(FormVersion, FormVersion.form_id == Form.id)
        .join(Campaign, Campaign.id == Form.campaign_id)
        .where(FormVersion.id == version_id, Campaign.organisation_id == user.organisation_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Form version not found")
    return version_out(row[0], row[1], include_schema=True)


@router.patch("/{form_id}", response_model=FormOut)
def update_form(form_id: uuid.UUID, body: FormUpdate, db: DB, user: ManagerOrAdmin) -> FormOut:
    """Switch a form off (phones stop offering it at their next sync) or back on."""
    form = _org_form(db, form_id, user)
    form.is_active = body.is_active
    audit(
        db,
        "form_update",
        actor_id=user.id,
        entity="form",
        entity_id=form.id,
        details={"is_active": body.is_active},
    )
    db.commit()
    return next(f for f in list_all_forms(db, user, form.campaign_id) if f.form_id == form.id)


@router.get("/versions/{version_id}/xlsform")
def download_xlsform(version_id: uuid.UUID, db: DB, user: StaffUser) -> Response:
    row = db.execute(
        select(Form, FormVersion)
        .join(FormVersion, FormVersion.form_id == Form.id)
        .join(Campaign, Campaign.id == Form.campaign_id)
        .where(FormVersion.id == version_id, Campaign.organisation_id == user.organisation_id)
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Form version not found")
    form, version = row
    return Response(
        version.xlsform,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{form.id_string}-{version.version}.xlsx"'
        },
    )
