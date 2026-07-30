from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator

# Must be set before anything imports app.config, which caches Settings and builds
# the engine at import time. Otherwise the suite would run against the real
# data/maintenance.db.
_TEST_DATA_DIR = tempfile.mkdtemp(prefix="maintenance-tracker-tests-")
os.environ["MT_DATA_DIR"] = _TEST_DATA_DIR
os.environ["MT_SECRET_KEY"] = "test-secret-key-not-used-outside-tests"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base, User  # noqa: E402
from app.seed import seed_service_types  # noqa: E402
from app.services import auth as auth_service  # noqa: E402

TEST_USERNAME = "barry"
TEST_PASSWORD = "correct-horse-battery"


@pytest.fixture(autouse=True)
def fresh_database() -> Iterator[None]:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


@pytest.fixture
def service_types(db: Session) -> None:
    seed_service_types(db)


@pytest.fixture
def user(db: Session) -> User:
    return auth_service.create_user(
        db, username=TEST_USERNAME, password=TEST_PASSWORD, display_name="Barry"
    )


@pytest.fixture
def client() -> Iterator[TestClient]:
    # API only. Otherwise these tests would behave differently depending on
    # whether frontend/dist happens to have been built.
    with TestClient(create_app(frontend_dist=None)) as test_client:
        yield test_client


@pytest.fixture
def auth_client(client: TestClient, user: User) -> TestClient:
    response = client.post(
        "/api/auth/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return client
