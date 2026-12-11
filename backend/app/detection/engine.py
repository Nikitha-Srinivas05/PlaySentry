import logging

from sqlalchemy.orm import Session

from app.detection.base import Rule
from app.detection.beaconing import BeaconingRule
from app.detection.brute_force import BruteForceRule
from app.detection.port_scan import PortScanRule
from app.models import Alert, Event

logger = logging.getLogger(__name__)

RULES: list[Rule] = [BruteForceRule(), PortScanRule(), BeaconingRule()]


def run_rules(event: Event, db: Session, rules: list[Rule] | None = None) -> list[Alert]:
    alerts: list[Alert] = []

    for rule in RULES if rules is None else rules:
        try:
            data = rule.evaluate(event, db)
        except Exception:
            logger.exception("Rule %s failed", rule.name)
            continue

        if data:
            alert = Alert(
                rule_name=rule.name,
                severity=rule.severity,
                src_ip=data.src_ip,
                description=data.description,
                event_ids=data.event_ids,
            )
            db.add(alert)
            alerts.append(alert)

    if alerts:
        db.commit()
    return alerts