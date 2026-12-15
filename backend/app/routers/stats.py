from collections import Counter
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db
from app.models import Alert, Event, User
from app.schemas import TimeBucket, TopIp

router = APIRouter(prefix="/v1/stats", tags=["stats"])


def _hour(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.replace(minute=0, second=0, microsecond=0)


@router.get("/events-over-time", response_model=list[TimeBucket])
def events_over_time(
    hours: int = Query(24, ge=1, le=168),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin", "analyst")),
):
    start = _hour(datetime.now(timezone.utc)) - timedelta(hours=hours - 1)
    timestamps = db.scalars(select(Event.timestamp).where(Event.timestamp >= start))
    counts = Counter(_hour(ts) for ts in timestamps)

    buckets = [start + timedelta(hours=i) for i in range(hours)]
    return [{"hour": b, "count": counts.get(b, 0)} for b in buckets]


@router.get("/top-ips", response_model=list[TopIp])
def top_ips(
    hours: int = Query(24, ge=1, le=168),
    limit: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin", "analyst")),
):
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    rows = db.execute(
        select(Alert.src_ip, func.count(Alert.id).label("alerts"))
        .where(Alert.src_ip.is_not(None), Alert.created_at >= since)
        .group_by(Alert.src_ip)
        .order_by(func.count(Alert.id).desc(), Alert.src_ip)
        .limit(limit)
    ).all()
    return [{"src_ip": ip, "alerts": n} for ip, n in rows]