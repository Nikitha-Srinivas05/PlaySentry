from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.detection.base import AlertData, Rule
from app.models import Alert, Event


class PortScanRule(Rule):
    name = "port_scan"
    severity = "medium"

    def __init__(self, threshold: int = 15, window_seconds: int = 60):
        self.threshold = threshold
        self.window = timedelta(seconds=window_seconds)

    def evaluate(self, event: Event, db: Session) -> AlertData | None:
        if event.event_type != "connection_attempt" or not event.src_ip:
            return None

        rows = db.execute(
            select(Event.id, Event.details).where(
                Event.event_type == "connection_attempt",
                Event.src_ip == event.src_ip,
                Event.timestamp >= event.timestamp - self.window,
                Event.timestamp <= event.timestamp,
            )
        ).all()

        ports = set()
        event_ids = []
        for event_id, details in rows:
            port = (details or {}).get("dst_port")
            if isinstance(port, int):
                ports.add(port)
                event_ids.append(event_id)

        if len(ports) < self.threshold:
            return None

        already_alerted = db.scalar(
            select(Alert.id).where(
                Alert.rule_name == self.name,
                Alert.src_ip == event.src_ip,
                Alert.created_at >= datetime.now(timezone.utc) - self.window,
            )
        )
        if already_alerted:
            return None

        return AlertData(
            description=(
                f"{event.src_ip} tried {len(ports)} different ports "
                f"within {int(self.window.total_seconds())} seconds"
            ),
            src_ip=event.src_ip,
            event_ids=event_ids,
        )