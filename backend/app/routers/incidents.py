import logging
from datetime import timedelta
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require
from ..errors import ApiError
from ..models import Incident, IncidentEvent, User
from ..permissions import INCIDENT_READ, INCIDENT_WRITE
from ..schemas import EventOut, IncidentCreate, IncidentOut, IncidentPage, IncidentUpdate, Severity, Status, Transition
from ..timeutil import utcnow
from ..workflow import OPEN_STATES, SLA_MINUTES, TRANSITIONS, can_transition

router = APIRouter(prefix="/api/incidents", tags=["incidents"])
audit = logging.getLogger("audit")


def _log(db: Session, incident_id: int, actor: User, kind: str, detail: str = "") -> None:
    db.add(IncidentEvent(incident_id=incident_id, actor_id=actor.id, kind=kind, detail=detail[:300]))


def _get(db: Session, incident_id: int, lock: bool = False) -> Incident:
    q = select(Incident).where(Incident.id == incident_id)
    if lock:
        q = q.with_for_update(of=Incident)  # serialise concurrent workflow changes
    incident = db.scalar(q)
    if incident is None:
        raise ApiError(404, "not_found", "Incident not found.")
    return incident


def _assignee(db: Session, user_id: Optional[int]) -> Optional[User]:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    if user is None or not user.is_active or user.role not in ("admin", "engineer"):
        raise ApiError(422, "invalid_assignee", "Assignee must be an active administrator or engineer.")
    return user


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("", response_model=IncidentPage)
def list_incidents(
    status: Optional[Status] = None,
    severity: Optional[Severity] = None,
    assignee_id: Optional[int] = Query(None, ge=1),
    unassigned: bool = False,
    active: bool = False,
    breached: bool = False,
    q: Optional[str] = Query(None, max_length=100),
    sort: Literal["newest", "oldest", "sla"] = "newest",
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    _: User = Depends(require(INCIDENT_READ)),
    db: Session = Depends(get_db),
):
    now = utcnow()
    conditions = []
    if status:
        conditions.append(Incident.status == status)
    if severity:
        conditions.append(Incident.severity == severity)
    if assignee_id:
        conditions.append(Incident.assignee_id == assignee_id)
    if unassigned:
        conditions.append(Incident.assignee_id.is_(None))
    if active:
        conditions.append(Incident.status.in_(OPEN_STATES))
    if breached:
        conditions.append(
            or_(
                and_(Incident.resolved_at.is_(None), Incident.status.in_(OPEN_STATES), Incident.sla_due_at < now),
                and_(Incident.resolved_at.is_not(None), Incident.resolved_at > Incident.sla_due_at),
            )
        )
    if q and q.strip():
        conditions.append(Incident.title.ilike(f"%{_escape_like(q.strip())}%", escape="\\"))

    order = {
        "newest": (Incident.created_at.desc(), Incident.id.desc()),
        "oldest": (Incident.created_at.asc(), Incident.id.asc()),
        "sla": (Incident.sla_due_at.asc(), Incident.id.asc()),
    }[sort]
    total = db.scalar(select(func.count()).select_from(Incident).where(*conditions)) or 0
    items = db.scalars(select(Incident).where(*conditions).order_by(*order).limit(limit).offset(offset)).all()
    return IncidentPage(items=items, total=total, limit=limit, offset=offset)


@router.post("", response_model=IncidentOut, status_code=201)
def create_incident(body: IncidentCreate, actor: User = Depends(require(INCIDENT_WRITE)), db: Session = Depends(get_db)):
    assignee = _assignee(db, body.assignee_id)
    now = utcnow()
    incident = Incident(
        title=body.title,
        description=body.description,
        severity=body.severity,
        assignee_id=assignee.id if assignee else None,
        created_by_id=actor.id,
        created_at=now,
        sla_due_at=now + timedelta(minutes=SLA_MINUTES[body.severity]),
    )
    db.add(incident)
    db.flush()
    _log(db, incident.id, actor, "created", f"severity {incident.severity}")
    if assignee:
        _log(db, incident.id, actor, "assigned", f"Unassigned -> {assignee.name}")
    db.commit()
    db.refresh(incident)
    audit.info("incident created id=%s by=%s", incident.id, actor.id)
    return incident


@router.get("/{incident_id}", response_model=IncidentOut)
def get_incident(incident_id: int, _: User = Depends(require(INCIDENT_READ)), db: Session = Depends(get_db)):
    return _get(db, incident_id)


@router.get("/{incident_id}/events", response_model=List[EventOut])
def events(incident_id: int, _: User = Depends(require(INCIDENT_READ)), db: Session = Depends(get_db)):
    _get(db, incident_id)
    q = (
        select(IncidentEvent)
        .where(IncidentEvent.incident_id == incident_id)
        .order_by(IncidentEvent.created_at, IncidentEvent.id)
    )
    return db.scalars(q).all()


@router.patch("/{incident_id}", response_model=IncidentOut)
def update_incident(
    incident_id: int,
    body: IncidentUpdate,
    actor: User = Depends(require(INCIDENT_WRITE)),
    db: Session = Depends(get_db),
):
    incident = _get(db, incident_id, lock=True)
    if incident.status == "closed":
        raise ApiError(409, "incident_closed", "Closed incidents cannot be modified.")
    changes = body.model_dump(exclude_unset=True)
    for field in ("title", "description"):
        if field in changes and changes[field] is None:
            raise ApiError(422, "validation_error", f"{field} cannot be null.")

    if "assignee_id" in changes and changes["assignee_id"] != incident.assignee_id:
        new = _assignee(db, changes["assignee_id"])
        old_name = incident.assignee.name if incident.assignee else "Unassigned"
        incident.assignee_id = new.id if new else None
        _log(db, incident.id, actor, "assigned", f"{old_name} -> {new.name if new else 'Unassigned'}")
    edited = [f for f in ("title", "description") if f in changes and changes[f] != getattr(incident, f)]
    for field in edited:
        setattr(incident, field, changes[field])
    if edited:
        _log(db, incident.id, actor, "edited", ", ".join(edited))
    db.commit()
    db.refresh(incident)
    return incident


@router.post("/{incident_id}/transition", response_model=IncidentOut)
def transition(
    incident_id: int,
    body: Transition,
    actor: User = Depends(require(INCIDENT_WRITE)),
    db: Session = Depends(get_db),
):
    incident = _get(db, incident_id, lock=True)
    if not can_transition(incident.status, body.to):
        allowed = ", ".join(TRANSITIONS[incident.status]) or "none"
        raise ApiError(409, "invalid_transition", f"Cannot move from {incident.status} to {body.to}. Allowed: {allowed}.")
    _log(db, incident.id, actor, "status", f"{incident.status} -> {body.to}")
    incident.status = body.to
    if body.to == "resolved":
        incident.resolved_at = utcnow()
    elif body.to == "in_progress":
        incident.resolved_at = None  # reopened
    db.commit()
    db.refresh(incident)
    audit.info("incident %s -> %s by=%s", incident.id, body.to, actor.id)
    return incident
