from datetime import datetime, timedelta, timezone
from statistics import mean, pstdev

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.detection.base import AlertData, Rule
from app.models import Alert, Event


def _destination(details: dict | None) -> str | None:
    dst = (details or {}).get("dst_host")
    return dst[:100] if isinstance(dst, str) and dst else None


class BeaconingRule(Rule):
    name = "beaconing"
    severity = "high"

    def __init__(self, min_events: int = 8, max_cv: float = 0.25, lookback_seconds: int = 1800):
        self.min_events = min_events
        self.max_cv = max_cv
        self.lookback = timedelta(seconds=lookback_seconds)

    def evaluate(self, event: Event, db: Session) -> AlertData | None:
        if event.event_type != "outbound_connection" or not event.src_ip:
            return None

        dst = _destination(event.details)
        if not dst:
            return None

        rows = db.execute(
            select(Event.id, Event.timestamp, Event.details)
            .where(
                Event.event_type == "outbound_connection",
                Event.src_ip == event.src_ip,
                Event.timestamp >= event.timestamp - self.lookback,
                Event.timestamp <= event.timestamp,
            )
            .order_by(Event.timestamp)
        ).all()

        matches = [(i, ts) for i, ts, details in rows if _destination(details) == dst]
        if len(matches) < self.min_events:
            return None

        times = [ts for _, ts in matches]
        intervals = [(b - a).total_seconds() for a, b in zip(times, times[1:])]
        avg = mean(intervals)
        if avg <= 0:
            return None

        cv = pstdev(intervals) / avg
        if cv > self.max_cv:
            return None

        already_alerted = db.scalar(
            select(Alert.id).where(
                Alert.rule_name == self.name,
                Alert.src_ip == event.src_ip,
                Alert.description.contains(dst, autoescape=True),
                Alert.created_at >= datetime.now(timezone.utc) - self.lookback,
            )
        )
        if already_alerted:
            return None

        return AlertData(
            description=(
                f"{event.src_ip} contacted {dst} {len(matches)} times at regular "
                f"intervals (about {avg:.0f}s apart)"
            ),
            src_ip=event.src_ip,
            event_ids=[i for i, _ in matches],
        )