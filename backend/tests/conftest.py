import os

import pytest

os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test")
os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-production-use-0123456789")
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401
from app import rate_limit as rl
from app.database import Base, get_db
from app.main import app
from app.models import ApiKey
from app.security import generate_api_key, hash_api_key


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(bind=engine, autoflush=False, autocommit=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    rl._hits.clear()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def api_key(db_session):
    raw_key = generate_api_key()
    db_session.add(ApiKey(name="test", key_hash=hash_api_key(raw_key)))
    db_session.commit()
    return raw_key