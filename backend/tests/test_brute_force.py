from datetime import datetime, timedelta, timezone

from app.detection.brute_force import BruteForceRule
from app.detection.engine import run_rules
from app.models import Alert, Event


def add_event(db, rule, event_type="login_failed", ip="203.0.113.5", seconds_ago=0):
    event = Event(
        timestamp=datetime.now(timezone.utc) - timedelta(seconds=seconds_ago),
        source="game_server",
        event_type=event_type,
        src_ip=ip,
        details={},
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    run_rules(event, db, rules=[rule])


def test_below_threshold_no_alert(db_session):
    rule = BruteForceRule(threshold=5)
    for _ in range(4):
        add_event(db_session, rule)
    assert db_session.query(Alert).count() == 0


def test_reaching_threshold_creates_alert(db_session):
    rule = BruteForceRule(threshold=5)
    for _ in range(5):
        add_event(db_session, rule)
    alert = db_session.query(Alert).one()
    assert alert.rule_name == "brute_force"
    assert alert.severity == "high"
    assert alert.src_ip == "203.0.113.5"
    assert len(alert.event_ids) == 5


def test_continued_attack_does_not_duplicate_alert(db_session):
    rule = BruteForceRule(threshold=5)
    for _ in range(12):
        add_event(db_session, rule)
    assert db_session.query(Alert).count() == 1


def test_attempts_from_different_ips_are_not_combined(db_session):
    rule = BruteForceRule(threshold=5)
    for i in range(8):
        add_event(db_session, rule, ip=f"203.0.113.{i + 1}")
    assert db_session.query(Alert).count() == 0


def test_old_attempts_outside_window_are_ignored(db_session):
    rule = BruteForceRule(threshold=5, window_seconds=120)
    for _ in range(4):
        add_event(db_session, rule, seconds_ago=600)
    add_event(db_session, rule)
    assert db_session.query(Alert).count() == 0


def test_other_event_types_are_ignored(db_session):
    rule = BruteForceRule(threshold=5)
    for _ in range(10):
        add_event(db_session, rule, event_type="player_move")
    assert db_session.query(Alert).count() == 0