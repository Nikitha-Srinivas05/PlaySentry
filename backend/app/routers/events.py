from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_role
from app.database import get_db
from app.detection.engine import run_rules
from app.models import ApiKey, Event, User
from app.rate_limit import rate_limit
from app.schemas import EventCreate, EventOut, EventRead

router = APIRouter(prefix="/v1", tags=["events"])


@router.post("/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def ingest_event(
    payload: EventCreate,
    db: Session = Depends(get_db),
    api_key: ApiKey = Depends(rate_limit),
):
    event = Event(
        api_key_id=api_key.id,
        timestamp=payload.timestamp,
        source=payload.source,
        event_type=payload.event_type,
        src_ip=str(payload.src_ip) if payload.src_ip else None,
        username=payload.username,
        details=payload.details,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    run_rules(event, db)
    return event


@router.get("/events", response_model=list[EventRead])
def list_events(
    event_type: str | None = Query(None, max_length=50),
    src_ip: str | None = Query(None, max_length=64),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    query = select(Event).order_by(Event.timestamp.desc(), Event.id.desc())
    if event_type:
        query = query.where(Event.event_type == event_type)
    if src_ip:
        query = query.where(Event.src_ip == src_ip)
    return list(db.scalars(query.limit(limit).offset(offset)))