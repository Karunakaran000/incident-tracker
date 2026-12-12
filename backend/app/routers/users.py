import logging
from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require
from ..errors import ApiError
from ..models import AuthSession, User
from ..permissions import INCIDENT_READ, USER_MANAGE
from ..schemas import AdminUserCreate, AdminUserOut, AdminUserUpdate, PasswordReset, PublicUser
from ..security import hash_password, validate_password
from ..timeutil import utcnow

router = APIRouter(tags=["users"])
audit = logging.getLogger("audit")


def _get(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise ApiError(404, "not_found", "User not found.")
    return user


def _check_password(password: str, user_email: str, user_name: str) -> None:
    try:
        validate_password(password, user_email, user_name)
    except ValueError as exc:
        raise ApiError(422, "weak_password", str(exc)) from None


def _revoke_sessions(db: Session, user_id: int) -> None:
    db.execute(delete(AuthSession).where(AuthSession.user_id == user_id))


# ---- any signed-in user: who can an incident be assigned to? (id + name only) ----
@router.get("/api/users/assignable", response_model=List[PublicUser])
def assignable(_: User = Depends(require(INCIDENT_READ)), db: Session = Depends(get_db)):
    q = select(User).where(User.is_active.is_(True), User.role.in_(["admin", "engineer"])).order_by(User.name)
    return db.scalars(q).all()


# ---- administrators only ----
@router.get("/api/admin/users", response_model=List[AdminUserOut])
def list_users(_: User = Depends(require(USER_MANAGE)), db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.name)).all()


@router.post("/api/admin/users", response_model=AdminUserOut, status_code=201)
def create_user(body: AdminUserCreate, actor: User = Depends(require(USER_MANAGE)), db: Session = Depends(get_db)):
    _check_password(body.password, body.email, body.name)
    if db.scalar(select(User.id).where(User.email == body.email)):
        raise ApiError(409, "email_taken", "A user with this email already exists.")
    user = User(
        name=body.name,
        email=body.email,
        role=body.role,
        password_hash=hash_password(body.password),
        must_change_password=True,  # the admin knows the temporary password; the user must replace it
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "email_taken", "A user with this email already exists.") from None
    audit.info("user created id=%s role=%s by=%s", user.id, user.role, actor.id)
    return user


@router.patch("/api/admin/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: int, body: AdminUserUpdate, actor: User = Depends(require(USER_MANAGE)), db: Session = Depends(get_db)
):
    changes = body.model_dump(exclude_unset=True)
    # Lock every active admin row so two concurrent requests cannot both remove "the other" admin.
    admin_ids = set(db.scalars(select(User.id).where(User.role == "admin", User.is_active.is_(True)).with_for_update()))
    user = _get(db, user_id)

    new_role = changes.get("role", user.role)
    new_active = changes.get("is_active", user.is_active)
    if user.id == actor.id and (new_role != user.role or new_active != user.is_active):
        raise ApiError(409, "self_modification", "You cannot change your own role or deactivate yourself.")
    was_admin = user.id in admin_ids
    will_be_admin = new_role == "admin" and bool(new_active)
    if was_admin and not will_be_admin and not (admin_ids - {user.id}):
        raise ApiError(409, "last_admin", "At least one active administrator is required.")

    for key in ("name", "role"):
        if key in changes and changes[key] is not None:
            setattr(user, key, changes[key])
    if "is_active" in changes and changes["is_active"] is not None:
        user.is_active = changes["is_active"]
        if not user.is_active:
            _revoke_sessions(db, user.id)  # deactivation signs the user out everywhere immediately
    db.commit()
    audit.info("user updated id=%s changes=%s by=%s", user.id, sorted(changes), actor.id)
    return user


@router.post("/api/admin/users/{user_id}/reset-password", response_model=AdminUserOut)
def reset_password(
    user_id: int, body: PasswordReset, actor: User = Depends(require(USER_MANAGE)), db: Session = Depends(get_db)
):
    user = _get(db, user_id)
    _check_password(body.password, user.email, user.name)
    user.password_hash = hash_password(body.password)
    user.must_change_password = True
    user.failed_login_attempts = 0
    user.locked_until = None
    _revoke_sessions(db, user.id)
    db.commit()
    audit.info("password reset user_id=%s by=%s", user.id, actor.id)
    return user


@router.post("/api/admin/users/{user_id}/unlock", response_model=AdminUserOut)
def unlock(user_id: int, actor: User = Depends(require(USER_MANAGE)), db: Session = Depends(get_db)):
    user = _get(db, user_id)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()
    audit.info("account unlocked user_id=%s by=%s", user.id, actor.id)
    return user
