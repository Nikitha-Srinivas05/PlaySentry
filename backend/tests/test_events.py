from app import rate_limit as rl
from app.models import ApiKey, Event

VALID_EVENT = {
    "timestamp": "2026-12-04T10:30:00Z",
    "source": "game_server",
    "event_type": "login_failed",
    "src_ip": "203.0.113.5",
    "username": "player1",
    "details": {"reason": "bad_password"},
}


def post_event(client, key=None, **overrides):
    headers = {"X-API-Key": key} if key else {}
    return client.post("/v1/events", json={**VALID_EVENT, **overrides}, headers=headers)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_missing_key_returns_401(client):
    assert post_event(client).status_code == 401


def test_wrong_key_returns_401(client, api_key):
    assert post_event(client, key="ps_wrong").status_code == 401


def test_inactive_key_returns_401(client, api_key, db_session):
    db_session.query(ApiKey).update({"is_active": False})
    db_session.commit()
    assert post_event(client, key=api_key).status_code == 401


def test_valid_event_returns_201(client, api_key):
    response = post_event(client, key=api_key)
    assert response.status_code == 201
    assert response.json()["id"] == 1


def test_event_is_saved_and_linked_to_key(client, api_key, db_session):
    post_event(client, key=api_key)
    event = db_session.query(Event).one()
    assert event.event_type == "login_failed"
    assert event.src_ip == "203.0.113.5"
    assert event.api_key_id is not None


def test_invalid_ip_returns_422(client, api_key):
    assert post_event(client, key=api_key, src_ip="not-an-ip").status_code == 422


def test_invalid_source_returns_422(client, api_key):
    assert post_event(client, key=api_key, source="hacker").status_code == 422


def test_oversized_details_returns_422(client, api_key):
    assert post_event(client, key=api_key, details={"x": "a" * 3000}).status_code == 422


def test_rate_limit_returns_429(client, api_key, monkeypatch):
    monkeypatch.setattr(rl, "MAX_REQUESTS", 3)
    codes = [post_event(client, key=api_key).status_code for _ in range(5)]
    assert codes == [201, 201, 201, 429, 429]