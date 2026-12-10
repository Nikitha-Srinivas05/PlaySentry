from datetime import datetime, timedelta, timezone

from app.detection.engine import run_rules
from app.detection.port_scan import PortScanRule
from app.models import Alert, Event


def add_event(db, rule, port, event_type="connection_attempt", ip="203.0.113.5", seconds_ago=0):
    event = Event(
        timestamp=datetime.now(timezone.utc) - timedelta(seconds=seconds_ago),
        source="agent",
        event_type=event_type,
        src_ip=ip,
        details={"dst_port": port},
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    run_rules(event, db, rules=[rule])


def test_below_threshold_no_alert(db_session):
    rule = PortScanRule(threshold=5)
    for port in range(1000, 1004):
        add_event(db_session, rule, port)
    assert db_session.query(Alert).count() == 0


def test_reaching_threshold_creates_alert(db_session):
    rule = PortScanRule(threshold=5)
    for port in range(1000, 1005):
        add_event(db_session, rule, port)
    alert = db_session.query(Alert).one()
    assert alert.rule_name == "port_scan"
    assert alert.severity == "medium"
    assert alert.src_ip == "203.0.113.5"
    assert len(alert.event_ids) == 5


def test_same_port_repeated_does_not_count(db_session):
    rule = PortScanRule(threshold=5)
    for _ in range(10):
        add_event(db_session, rule, 22)
    assert db_session.query(Alert).count() == 0


def test_continued_scan_does_not_duplicate_alert(db_session):
    rule = PortScanRule(threshold=5)
    for port in range(1000, 1012):
        add_event(db_session, rule, port)
    assert db_session.query(Alert).count() == 1


def test_different_ips_are_not_combined(db_session):
    rule = PortScanRule(threshold=5)
    for i, port in enumerate(range(1000, 1008)):
        add_event(db_session, rule, port, ip=f"203.0.113.{i + 1}")
    assert db_session.query(Alert).count() == 0


def test_old_attempts_outside_window_are_ignored(db_session):
    rule = PortScanRule(threshold=5, window_seconds=60)
    for port in range(1000, 1004):
        add_event(db_session, rule, port, seconds_ago=600)
    add_event(db_session, rule, 1010)
    assert db_session.query(Alert).count() == 0


def test_other_event_types_are_ignored(db_session):
    rule = PortScanRule(threshold=5)
    for port in range(1000, 1010):
        add_event(db_session, rule, port, event_type="player_move")
    assert db_session.query(Alert).count() == 0