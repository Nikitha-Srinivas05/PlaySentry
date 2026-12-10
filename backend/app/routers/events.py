from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.detection.engine import run_rules
from app.models import ApiKey, Event
from app.schemas import EventCreate, EventOut
from app.rate_limit import rate_limit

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