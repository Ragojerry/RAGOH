import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import delete, select

from app.core.deps import DB, ManagerOrAdmin, StaffUser
from app.core.security import hash_password
from app.db.models import (
    AdminArea,
    RefreshToken,
    Role,
    Team,
    TeamMember,
    TeamRole,
    User,
    UserAreaAccess,
)
from app.schemas import PasswordReset, UserCreate, UserOut, UserUpdate
from app.services.audit import audit
from app.services.scope import area_filter, can_see_area, visible_user_ids_condition

router = APIRouter(prefix="/users", tags=["users"])

# Managers may create and edit field staff; only admins manage managers and admins.
MANAGER_CAN_MANAGE = {Role.collector, Role.supervisor}


def _check_manageable(actor: User, role: Role) -> None:
    if actor.role == Role.manager and role not in MANAGER_CAN_MANAGE:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Managers can only manage collectors and supervisors"
        )


def _set_areas(db: DB, actor: User, user: User, area_ids: list[uuid.UUID]) -> None:
    areas = (
        list(db.scalars(select(AdminArea).where(AdminArea.id.in_(area_ids)))) if area_ids else []
    )
    if len(areas) != len(set(area_ids)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "One or more areas not found")
    for a in areas:
        if not can_see_area(db, actor, a):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Area {a.code} is outside your scope")
    db.execute(delete(UserAreaAccess).where(UserAreaAccess.user_id == user.id))
    for a in areas:
        db.add(UserAreaAccess(user_id=user.id, admin_area_id=a.id))


def users_out(db: DB, users: list[User]) -> list[UserOut]:
    """UserOut with the areas each user may see and the teams they are in now."""
    ids = [u.id for u in users]
    areas: dict[uuid.UUID, list[uuid.UUID]] = {}
    teams: dict[uuid.UUID, list[uuid.UUID]] = {}
    if ids:
        for uid, aid in db.execute(
            select(UserAreaAccess.user_id, UserAreaAccess.admin_area_id).where(
                UserAreaAccess.user_id.in_(ids)
            )
        ):
            areas.setdefault(uid, []).append(aid)
        for uid, tid in db.execute(
            select(TeamMember.user_id, TeamMember.team_id).where(
                TeamMember.user_id.in_(ids), TeamMember.active_to.is_(None)
            )
        ):
            teams.setdefault(uid, []).append(tid)
    out = []
    for u in users:
        o = UserOut.model_validate(u)
        o.area_ids = areas.get(u.id, [])
        o.team_ids = teams.get(u.id, [])
        out.append(o)
    return out


def _get_visible(db: DB, actor: User, user_id: uuid.UUID) -> User:
    user = db.scalar(select(User).where(User.id == user_id, visible_user_ids_condition(db, actor)))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


@router.get("", response_model=list[UserOut])
def list_users(db: DB, actor: StaffUser, role: Role | None = None) -> list[UserOut]:
    stmt = select(User).where(visible_user_ids_condition(db, actor)).order_by(User.full_name)
    if role is not None:
        stmt = stmt.where(User.role == role)
    return users_out(db, list(db.scalars(stmt)))


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, db: DB, actor: ManagerOrAdmin) -> UserOut:
    _check_manageable(actor, body.role)
    if db.scalar(select(User.id).where(User.username == body.username)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Username already taken")
    team = None
    if body.team_id is not None:
        team = db.scalar(
            select(Team)
            .join(AdminArea, AdminArea.id == Team.admin_area_id)
            .where(Team.id == body.team_id, area_filter(db, actor, AdminArea.path))
        )
        if team is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Team not found")
        if body.role not in (Role.collector, Role.supervisor):
            raise HTTPException(422, "Only collectors and supervisors can be put in a team")
    user = User(
        organisation_id=actor.organisation_id,
        username=body.username,
        full_name=body.full_name,
        phone=body.phone,
        email=body.email,
        role=body.role,
        language=body.language,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    db.flush()
    _set_areas(db, actor, user, body.area_ids)
    if team is not None:
        db.add(TeamMember(team_id=team.id, user_id=user.id, role_in_team=TeamRole(body.role.value)))
    audit(
        db,
        "user_create",
        actor_id=actor.id,
        entity="user",
        entity_id=user.id,
        details={"role": body.role.value, "team_id": str(team.id) if team else None},
    )
    db.commit()
    return users_out(db, [user])[0]


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: uuid.UUID, db: DB, actor: StaffUser) -> UserOut:
    return users_out(db, [_get_visible(db, actor, user_id)])[0]


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: uuid.UUID, body: UserUpdate, db: DB, actor: ManagerOrAdmin) -> UserOut:
    user = _get_visible(db, actor, user_id)
    _check_manageable(actor, user.role)
    if user.id == actor.id and body.status is not None and body.status.value == "disabled":
        raise HTTPException(422, "You cannot disable your own account")
    data = body.model_dump(exclude_unset=True)
    area_ids = data.pop("area_ids", None)
    for key, value in data.items():
        setattr(user, key, value)
    if area_ids is not None:
        _set_areas(db, actor, user, area_ids)
    if body.status is not None and body.status.value == "disabled":
        db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
    audit(
        db,
        "user_update",
        actor_id=actor.id,
        entity="user",
        entity_id=user.id,
        details={"fields": list(data)},
    )
    db.commit()
    return users_out(db, [user])[0]


@router.post("/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(user_id: uuid.UUID, body: PasswordReset, db: DB, actor: ManagerOrAdmin) -> None:
    user = _get_visible(db, actor, user_id)
    _check_manageable(actor, user.role)  # managers: field staff in their area only
    user.password_hash = hash_password(body.new_password)
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
    audit(db, "password_reset", actor_id=actor.id, entity="user", entity_id=user.id)
    db.commit()
