from datetime import datetime, timezone

from app.auth import hash_password
from app.models import Alert, Event, User

PASSWORD = "correct-horse-battery"


def auth_header(client, db, username="alice", role="analyst"):
    db.add(User(username=username, password_hash=hash_password(PASSWORD), role=role))
    db.commit()
    response = client.post("/v1/auth/login", json={"username": username, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def make_alert(db, severity="high", status="open"):
    alert = Alert(
        rule_name="brute_force",
        severity=severity,
        src_ip="203.0.113.5",
        description="test alert",
        event_ids=[],
        status=status,
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert


def make_event(db, event_type="login_failed"):
    event = Event(
        timestamp=datetime.now(timezone.utc),
        source="game_server",
        event_type=event_type,
        src_ip="203.0.113.5",
        username="player1",
        details={},
    )
    db.add(event)
    db.commit()
    return event


def test_alerts_require_login(client):
    assert client.get("/v1/alerts").status_code == 401


def test_analyst_can_list_alerts(client, db_session):
    headers = auth_header(client, db_session, role="analyst")
    make_alert(db_session)
    response = client.get("/v1/alerts", headers=headers)
    assert response.status_code == 200
    assert len(response.json()) == 1


def test_admin_can_list_alerts(client, db_session):
    headers = auth_header(client, db_session, username="boss", role="admin")
    make_alert(db_session)
    assert client.get("/v1/alerts", headers=headers).status_code == 200


def test_alerts_filter_by_severity(client, db_session):
    headers = auth_header(client, db_session)
    make_alert(db_session, severity="high")
    make_alert(db_session, severity="low")
    response = client.get("/v1/alerts?severity=low", headers=headers)
    assert [a["severity"] for a in response.json()] == ["low"]


def test_alerts_limit_is_validated(client, db_session):
    headers = auth_header(client, db_session)
    assert client.get("/v1/alerts?limit=1000", headers=headers).status_code == 422


def test_get_single_alert(client, db_session):
    headers = auth_header(client, db_session)
    alert = make_alert(db_session)
    response = client.get(f"/v1/alerts/{alert.id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["rule_name"] == "brute_force"


def test_analyst_can_update_alert_status(client, db_session):
    headers = auth_header(client, db_session)
    alert = make_alert(db_session)
    response = client.patch(f"/v1/alerts/{alert.id}", json={"status": "resolved"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "resolved"


def test_invalid_alert_status_returns_422(client, db_session):
    headers = auth_header(client, db_session)
    alert = make_alert(db_session)
    response = client.patch(f"/v1/alerts/{alert.id}", json={"status": "deleted"}, headers=headers)
    assert response.status_code == 422


def test_unknown_alert_returns_404(client, db_session):
    headers = auth_header(client, db_session)
    assert client.get("/v1/alerts/999", headers=headers).status_code == 404


def test_api_key_cannot_access_alerts(client, api_key):
    assert client.get("/v1/alerts", headers={"X-API-Key": api_key}).status_code == 401


def test_events_require_login(client):
    assert client.get("/v1/events").status_code == 401


def test_analyst_cannot_view_raw_events(client, db_session):
    headers = auth_header(client, db_session, role="analyst")
    make_event(db_session)
    assert client.get("/v1/events", headers=headers).status_code == 403


def test_admin_can_view_raw_events(client, db_session):
    headers = auth_header(client, db_session, username="boss", role="admin")
    make_event(db_session)
    response = client.get("/v1/events", headers=headers)
    assert response.status_code == 200
    assert response.json()[0]["event_type"] == "login_failed"


def test_events_filter_by_type(client, db_session):
    headers = auth_header(client, db_session, username="boss", role="admin")
    make_event(db_session, "login_failed")
    make_event(db_session, "player_move")
    response = client.get("/v1/events?event_type=player_move", headers=headers)
    assert [e["event_type"] for e in response.json()] == ["player_move"]