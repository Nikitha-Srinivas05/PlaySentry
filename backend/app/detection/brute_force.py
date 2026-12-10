from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.detection.base import AlertData, Rule
from app.models import Alert, Event


class BruteForceRule(Rule):
    name = "brute_force"
    severity = "high"

    def __init__(self, threshold: int = 20, window_seconds: int = 120):
        self.threshold = threshold
        self.window = timedelta(seconds=window_seconds)

    def evaluate(self, event: Event, db: Session) -> AlertData | None:
        if event.event_type != "login_failed" or not event.src_ip:
            return None

        recent_ids = list(
            db.scalars(
                select(Event.id).where(
                    Event.event_type == "login_failed",
                    Event.src_ip == event.src_ip,
                    Event.timestamp >= event.timestamp - self.window,
                    Event.timestamp <= event.timestamp,
                )
            )
        )
        if len(recent_ids) < self.threshold:
            return None

        # Skip if we already raised an alert for this IP during the current window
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
                f"{len(recent_ids)} failed logins from {event.src_ip} "
                f"within {int(self.window.total_seconds())} seconds"
            ),
            src_ip=event.src_ip,
            event_ids=recent_ids,
        )