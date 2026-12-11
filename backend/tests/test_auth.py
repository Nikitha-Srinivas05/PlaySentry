from datetime import datetime, timedelta, timezone

import jwt

from app.auth import hash_password
from app.config import settings
from app.models import User

PASSWORD = "correct-horse-battery"


def make_user(db, username="alice", role="analyst", active=True):
    user = User(username=username, password_hash=hash_password(PASSWORD), role=role, is_active=active)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def login(client, username="alice", password=PASSWORD):
    return client.post("/v1/auth/login", json={"username": username, "password": password})


def test_login_success_returns_token(client, db_session):
    make_user(db_session)
    response = login(client)
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_wrong_password_returns_401(client, db_session):
    make_user(db_session)
    assert login(client, password="wrong-password").status_code == 401


def test_unknown_user_returns_401(client):
    assert login(client, username="nobody").status_code == 401


def test_inactive_user_returns_401(client, db_session):
    make_user(db_session, active=False)
    assert login(client).status_code == 401


def test_password_is_stored_hashed(db_session):
    user = make_user(db_session)
    assert user.password_hash != PASSWORD
    assert user.password_hash.startswith("$2")


def test_me_without_token_returns_401(client):
    assert client.get("/v1/auth/me").status_code == 401


def test_me_with_valid_token(client, db_session):
    make_user(db_session, role="admin")
    token = login(client).json()["access_token"]
    response = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["username"] == "alice"
    assert response.json()["role"] == "admin"


def test_me_with_garbage_token_returns_401(client):
    response = client.get("/v1/auth/me", headers={"Authorization": "Bearer not.a.token"})
    assert response.status_code == 401


def test_me_with_expired_token_returns_401(client, db_session):
    user = make_user(db_session)
    expired = jwt.encode(
        {"sub": str(user.id), "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        settings.jwt_secret,
        algorithm="HS256",
    )
    response = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401