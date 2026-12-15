from datetime import datetime, timedelta, timezone

from app.auth import hash_password
from app.models import Alert, Event, User

PASSWORD = "correct-horse-battery"


def auth_header(client, db, username="alice", role="analyst"):
    db.add(User(username=username, password_hash=hash_password(PASSWORD), role=role))
    db.commit()
    response = client.post("/v1/auth/login", json={"username": username, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def add_events(db, count, hours_ago=0):
    for _ in range(count):
        db.add(
            Event(
                timestamp=datetime.now(timezone.utc) - timedelta(hours=hours_ago),
                source="game_server",
                event_type="player_move",
                src_ip="203.0.113.5",
                details={},
            )
        )
    db.commit()


def add_alerts(db, ip, count):
    for _ in range(count):
        db.add(
            Alert(
                rule_name="brute_force",
                severity="high",
                src_ip=ip,
                description="test",
                event_ids=[],
            )
        )
    db.commit()


def test_stats_require_login(client):
    assert client.get("/v1/stats/events-over-time").status_code == 401
    assert client.get("/v1/stats/top-ips").status_code == 401


def test_events_over_time_fills_empty_hours(client, db_session):
    headers = auth_header(client, db_session)
    data = client.get("/v1/stats/events-over-time", headers=headers).json()
    assert len(data) == 24
    assert all(bucket["count"] == 0 for bucket in data)


def test_events_over_time_counts_recent_events(client, db_session):
    headers = auth_header(client, db_session)
    add_events(db_session, 3)
    data = client.get("/v1/stats/events-over-time", headers=headers).json()
    assert data[-1]["count"] == 3
    assert sum(bucket["count"] for bucket in data) == 3


def test_events_over_time_ignores_old_events(client, db_session):
    headers = auth_header(client, db_session)
    add_events(db_session, 2, hours_ago=100)
    data = client.get("/v1/stats/events-over-time", headers=headers).json()
    assert sum(bucket["count"] for bucket in data) == 0


def test_events_over_time_validates_hours(client, db_session):
    headers = auth_header(client, db_session)
    assert client.get("/v1/stats/events-over-time?hours=0", headers=headers).status_code == 422
    assert client.get("/v1/stats/events-over-time?hours=1000", headers=headers).status_code == 422


def test_top_ips_ranks_by_alert_count(client, db_session):
    headers = auth_header(client, db_session)
    add_alerts(db_session, "203.0.113.1", 3)
    add_alerts(db_session, "203.0.113.2", 1)
    add_alerts(db_session, "203.0.113.3", 2)
    data = client.get("/v1/stats/top-ips", headers=headers).json()
    assert [row["src_ip"] for row in data] == ["203.0.113.1", "203.0.113.3", "203.0.113.2"]
    assert data[0]["alerts"] == 3