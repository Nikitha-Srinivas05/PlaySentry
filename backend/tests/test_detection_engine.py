from datetime import datetime, timezone

from app.detection.base import AlertData, Rule
from app.detection.engine import run_rules
from app.models import Alert, Event


class AlwaysAlertRule(Rule):
    name = "always_alert"
    severity = "low"

    def evaluate(self, event, db):
        return AlertData(description="test alert", src_ip=event.src_ip, event_ids=[event.id])


class NeverAlertRule(Rule):
    name = "never_alert"
    severity = "low"

    def evaluate(self, event, db):
        return None


class BrokenRule(Rule):
    name = "broken"
    severity = "low"

    def evaluate(self, event, db):
        raise RuntimeError("boom")


def make_event(db):
    event = Event(
        timestamp=datetime.now(timezone.utc),
        source="game_server",
        event_type="login_failed",
        src_ip="203.0.113.5",
        details={},
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def test_matching_rule_creates_alert(db_session):
    event = make_event(db_session)
    run_rules(event, db_session, rules=[AlwaysAlertRule()])
    alert = db_session.query(Alert).one()
    assert alert.rule_name == "always_alert"
    assert alert.severity == "low"
    assert alert.src_ip == "203.0.113.5"
    assert alert.event_ids == [event.id]


def test_non_matching_rule_creates_no_alert(db_session):
    event = make_event(db_session)
    run_rules(event, db_session, rules=[NeverAlertRule()])
    assert db_session.query(Alert).count() == 0


def test_broken_rule_does_not_stop_other_rules(db_session):
    event = make_event(db_session)
    run_rules(event, db_session, rules=[BrokenRule(), AlwaysAlertRule()])
    assert db_session.query(Alert).count() == 1