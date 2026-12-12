from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import engine, get_db
from ..deps import require
from ..models import Incident, User
from ..permissions import DASHBOARD_READ
from ..timeutil import aware, utcnow
from ..workflow import OPEN_STATES

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _duration_seconds():
    if engine.dialect.name == "postgresql":
        return func.extract("epoch", Incident.resolved_at - Incident.created_at)
    return (func.julianday(Incident.resolved_at) - func.julianday(Incident.created_at)) * 86400.0  # sqlite (tests)


@router.get("")
def dashboard(_: User = Depends(require(DASHBOARD_READ)), db: Session = Depends(get_db)):
    I = Incident
    now = utcnow()
    by_status = {s: c for s, c in db.execute(select(I.status, func.count()).group_by(I.status)).all()}
    by_severity = {s: c for s, c in db.execute(select(I.severity, func.count()).group_by(I.severity)).all()}
    open_filter = I.status.in_(OPEN_STATES)
    breached_open = db.scalar(select(func.count()).where(open_filter, I.sla_due_at < now)) or 0
    unassigned_open = db.scalar(select(func.count()).where(open_filter, I.assignee_id.is_(None))) or 0
    mttr = db.scalar(select(func.avg(_duration_seconds())).where(I.resolved_at.is_not(None)))

    # incidents opened per UTC day for the last 7 days (bucketed in Python: portable across databases)
    today = now.date()
    days = [today - timedelta(days=n) for n in range(6, -1, -1)]
    created = db.scalars(select(I.created_at).where(I.created_at >= now - timedelta(days=7))).all()
    counts = {d: 0 for d in days}
    for ts in created:
        d = aware(ts).date()
        if d in counts:
            counts[d] += 1

    return {
        "by_status": by_status,
        "by_severity": by_severity,
        "open_total": sum(by_status.get(s, 0) for s in OPEN_STATES),
        "sla_breached_open": breached_open,
        "unassigned_open": unassigned_open,
        "mttr_minutes": round(float(mttr) / 60, 1) if mttr else None,
        "created_last_7_days": [{"date": d.isoformat(), "count": c} for d, c in counts.items()],
    }
