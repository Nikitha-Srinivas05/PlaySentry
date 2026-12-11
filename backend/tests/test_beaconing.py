from datetime import datetime, timedelta, timezone

from app.detection.beaconing import BeaconingRule
from app.detection.engine import run_rules
from app.models import Alert, Event


def send_series(db, rule, gaps, dst="c2.example.com", ip="203.0.113.5", event_type="outbound_connection"):
    """Send len(gaps) + 1 events, spaced by the given gaps (in seconds)."""
    ts = datetime.now(timezone.utc) - timedelta(minutes=20)
    times = [ts]
    for gap in gaps:
        ts = ts + timedelta(seconds=gap)
        times.append(ts)

    for t in times:
        event = Event(
            timestamp=t,
            source="agent",
            event_type=event_type,
            src_ip=ip,
            details={"dst_host": dst},
        )
        db.add(event)
        db.commit()
        db.refresh(event)
        run_rules(event, db, rules=[rule])


def test_perfectly_regular_beacon_creates_alert(db_session):
    rule = BeaconingRule(min_events=6)
    send_series(db_session, rule, [60] * 5)
    alert = db_session.query(Alert).one()
    assert alert.rule_name == "beaconing"
    assert alert.severity == "high"
    assert alert.src_ip == "203.0.113.5"
    assert "c2.example.com" in alert.description
    assert len(alert.event_ids) == 6


def test_beacon_with_jitter_still_detected(db_session):
    rule = BeaconingRule(min_events=6)
    send_series(db_session, rule, [58, 63, 57, 61, 64])
    assert db_session.query(Alert).count() == 1


def test_irregular_traffic_is_not_flagged(db_session):
    rule = BeaconingRule(min_events=6)
    send_series(db_session, rule, [5, 120, 17, 300, 9])
    assert db_session.query(Alert).count() == 0


def test_below_min_events_no_alert(db_session):
    rule = BeaconingRule(min_events=6)
    send_series(db_session, rule, [60] * 4)
    assert db_session.query(Alert).count() == 0


def test_continued_beaconing_does_not_duplicate_alert(db_session):
    rule = BeaconingRule(min_events=6)
    send_series(db_session, rule, [60] * 9)
    assert db_session.query(Alert).count() == 1


def test_different_destinations_are_not_combined(db_session):
    rule = BeaconingRule(min_events=6)
    send_series(db_session, rule, [60] * 3, dst="a.example.com")
    send_series(db_session, rule, [60] * 3, dst="b.example.com")
    assert db_session.query(Alert).count() == 0


def test_different_ips_are_not_combined(db_session):
    rule = BeaconingRule(min_events=6)
    send_series(db_session, rule, [60] * 3, ip="203.0.113.1")
    send_series(db_session, rule, [60] * 3, ip="203.0.113.2")
    assert db_session.query(Alert).count() == 0


def test_other_event_types_are_ignored(db_session):
    rule = BeaconingRule(min_events=6)
    send_series(db_session, rule, [60] * 5, event_type="player_move")
    assert db_session.query(Alert).count() == 0